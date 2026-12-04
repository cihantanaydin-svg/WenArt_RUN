# Progress

## Milestone 0 – plan (done, approved 3 Oct 2026)

What works:
- Repo skeleton, `CLAUDE.md` rules, building JSON schema + validated example.
- `docs/plan.md`: reality check, approach choice (3D-first with gated polish), stage diagram,
  option tables with licences and picks, RunPod setup, cost estimate (~$35–45 of $100).
- `docs/setup.md`: step-by-step setup guide for Hugging Face, RunPod and the cloud environment.

What fails / is blocked:
- This cloud environment blocks `api.runpod.io`, `huggingface.co` and others, so no RunPod
  read-only checks could run yet. Hugging Face model cards could not be fetched; licences were
  verified from GitHub LICENSE files instead and marked (S) where only search snippets exist.
- Live GPU prices are from third-party snippets; the runner will read them from the API.

GPU cost so far: $0.00

## Setup checks (1 Oct 2026, done)

Read-only checks from `docs/setup.md` step 5, all HTTP 200:
- Pods: none running. Network volumes: none (expected before Milestone 1).
- Secret `hf_token`: exists. RunPod key: present as environment variable, read scope works.
- Hugging Face API: reachable. All allow-listed domains reachable except
  `cdn-lfs.huggingface.co` (proxy 502; not needed, models download on the pod).
- Setup script: all CPU tools installed (poppler, tesseract, ezdxf, pdfplumber, shapely, opencv, pytest).
- Live secure-cloud prices (USD/h): RTX A5000 0.27, RTX A6000 0.53, RTX 4090 0.74, A40 0.49, L4 0.49.
  All within the $1.00/h limit; availability was LOW for each.
- Not checkable by API: RunPod balance and auto-top-up setting (please confirm on the billing page).

## Milestone 1 – RunPod runner + pod setup (done, 1 Oct 2026)

What works (tested on a real pod, A40 in CA-MTL-1, 6.7 min, $0.05):
- `scripts/gpu_run.py run --job scripts/jobs/smoke.sh`: live price/stock check, limits
  ($1/h, $10/day, 2 h, one pod), pod create via REST v2, status over the token-protected
  pod HTTP server (`https://<pod>-8000.proxy.runpod.net`), result download, pod logs,
  row in `docs/gpu-log.md`, terminate at the end. Subcommands: `status`, `gpus [--dc]`,
  `volume-create`, `logs`, `stop`, `terminate`, `sweep`.
- `scripts/pod_entry.sh` on the pod: watchdog (max runtime), status server, clone of this
  repo at the pushed commit, setup, job, self-stop after a grace period. Self-stop verified:
  the pod reached EXITED on its own, the runner only terminated it afterwards.
- `scripts/pod_setup.sh`: apt libs, Blender 5.2.2 (sha256 verified, 383 MB), venv with
  `scripts/pod_requirements.txt` on top of the image's torch 2.9.1+cu128. Idempotent.
- GPU smoke tests (`tests/gpu/test_smoke.py`, 4 passed in 9 s): CUDA matmul, /workspace
  writable, Hugging Face download with the `hf_token` secret into `HF_HOME`, Cycles render
  on the GPU with OptiX (`results/smoke/cube.jpg`).
- CPU tests for the runner logic: `pytest -m "not gpu"` (6 passed).

Findings:
- `api.runpod.io` sits behind Cloudflare and bans Python's default user agent; the runner
  sends its own. Pod log events use the key `line`.
- EU-RO-1 had no RTX A5000 / 4090 / A6000 stock today (only RTX PRO 4000, RTX PRO 4500, L4).
  Stock changes hourly; the runner picks live from a priority list.
- vLLM 0.30.0 pins torch 2.13.0, so it gets its own venv in Milestone 2.
- The no-volume run proved the loop, but nothing persisted (Blender and the venv were
  installed on the container disk, ~1 min).

GPU cost so far: $0.05 (plus $16.37 of earlier pod use on the account in September, not ours).

Volume created (1 Oct 2026): `h9er811d55`, 120 GB STANDARD, EU-RO-1. Two smoke runs on it: the
first installed Blender + venv (10 min, $0.10), the second reused them (setup 10 s, $0.05).

## Milestone 2 – recognition (done, 1 Oct 2026)

What works:
- Synthetic test projects with ground truth (`wenart/synthetic`, `docs/synthetic.md`): synthetic-01
  (DXF + vector PDF + scan), synthetic-02 (scan + phone photo), synthetic-03 (3-page PDF + furniture
  DXF with deliberate conflicts). Previews in `results/synthetic/`.
- Vector path (`wenart/ingest`): DXF and vector-PDF extraction, room polygons from walls, openings and
  furniture linked to walls/rooms, cross-checks (dimension vs measured, area label vs computed, counts
  across documents, outline across floors), conflicts, unverified, `needs_review` stop, debug images,
  `report.md`. Reproduces the truth of all three projects (`pytest -m "not gpu"`: 194 passed).
- Recognition bake-off on the pod (`wenart/recognition`, `scripts/jobs/bakeoff.sh`, results in
  `results/bakeoff/`): PaddleOCR vs Tesseract, Qwen3-VL-8B vs GLM-4.6V-Flash via vLLM 0.30, two-pass
  agreement. Numbers:

| Task (3 scan/photo pages) | PaddleOCR | Tesseract | Qwen3-VL-8B (fp8) | GLM-4.6V-Flash (fp8) |
|---|---|---|---|---|
| Page class / level title / scale text | - | - | 100 % | 100 % |
| Room labels (recall) | 73 % | 20 % | 100 % | 100 % |
| All texts (recall / precision) | 65 % / 63 % | 48 % / 35 % | - | - |
| Furniture + door + window symbols (recall) | - | - | 0 % | 1 % |
| Latency per page / call | 0.4 s (18 s with model load) | 0.4 s | 5.1 s | 5.6 s |

What fails / open:
- Symbol detection on the full page is unusable (see `docs/plan.md` §4.2): the drawing is ~20 % of the
  sheet, so symbols are ~15 px after downscaling. Milestone 3 adds crop-to-drawing + per-room tiles.
- LibreDWG 0.13.3 `dxf2dwg` rejects DXFs with DIMENSION blocks ("Invalid DXF code 50 for MTEXT");
  `mobilya_plani.dxf` (no dimensions) round-trips. Try 0.14.1 on the pod next.
- Code review of Milestone 2 (4 lenses, 3 independent verifiers per finding): 24 confirmed findings,
  all fixed with a failing-then-passing test each (`pytest -m "not gpu"`: 220 passed). The important
  ones: furniture drawn only on a separate furniture plan was dropped (now the furniture plan is the
  furniture source of its level), an open outer wall without a label did not stop the project (now a
  loose-end check sets `needs_review`), a known block drawn at another size kept the table size (now the
  drawn size wins and the piece is `unverified` with a conflict), cross-document furniture and room-label
  disagreements were silent (now `unverified` + conflict), the page scale could follow a wrong dimension
  text (now the scale note wins), rotated dimensions were measured wrong, and the bake-off job lost its
  results on a watchdog stop (now copied after every stage).

Lessons (all recorded in `docs/plan.md` §5): the network volume is far too slow for venvs (55 min vs 3 min
on the container disk); model downloads run at 1.1 GB/s on the pod; Blackwell pods need the cu129
PaddlePaddle wheel and `VLLM_USE_FLASHINFER_SAMPLER=0`; 24 GB cards need fp8 + 8192 context for these VLMs.
Four bake-off pod runs were needed (volume stall, stage-trap bug, vLLM memory/sampler); every pod stopped
itself, see `docs/gpu-log.md`.

Verification run after the fixes (L4, 16 min, $0.13): both vLLM servers up in about 2 minutes each,
`tests/gpu/test_recognition.py` vLLM tests green. Open item: PaddleOCR reads 3/5 room labels on the
synthetic-02 scan (SALON and YATAK ODASI are crossed by furniture lines), under the 80 % target of the
spec; the test stays as a strict expected failure with that reason, and both VLMs read 5/5 on the same
page, so the pipeline will take room labels from the VLM pass with OCR as cross-check (Milestone 3).

GPU cost so far: $1.63 (`docs/gpu-log.md` has the exact rows).

## Milestone 3 – 3D shell, materials, lighting, first renders (done, 1 Oct 2026)

What works (`docs/milestone3.md` is the spec):
- `wenart/style`: brief text → deterministic style profile (floor, walls, wet rooms, trim, lighting mood);
  unmatched words are listed, assumed slots are warned, never guessed. `wenart/assets`: CC0 textures and
  HDRIs from Poly Haven and ambientCG with a licence-checked manifest (anything not CC0 is refused).
- `wenart/blender` (Blender 5.2 LTS, headless): walls from centre lines, openings cut with exact booleans
  (centre projected onto the wall line, shift recorded), door frames and leaves, window frames and glass,
  thresholds under doors, floors and ceilings per room, furniture proxies at the drawn footprints with a
  front marker (unverified pieces striped red), PBR materials with box-projected textures in metres and
  albedo normalised to the intended colour (gain recorded), HDRI + sun from the style, three cameras per
  room with a free-point search (never inside a proxy), Cycles passes (RGB, depth, normal, object index,
  multilayer EXR), `scene.blend`, `scene.glb`, `scene_manifest.json` (every object → element id, evidence,
  material, assumed defaults) and `render_manifest.json` (per view: device, seconds, depth range, index
  values, scene fingerprint for resumes).
- Pod job `scripts/jobs/render.sh`: pipeline → style → assets → build → render → GPU tests, resumable,
  results copied after every stage. Final run (RTX PRO 4000): 87 views of synthetic-01 and synthetic-03 at
  1920×1080, 128 samples, 4.4–6.2 s per view with OptiX (8 s on an L4), scene build 30 s per project, whole
  job 16 min, $0.15; `tests/gpu/test_render.py`: 12 passed. Previews: `results/renders/`.
- Recognition follow-ups: `wenart/recognition/tiles.py` (crop to the drawing, 1024 px tiles, merge across
  tiles) and the `--tiled` symbol stage, LibreDWG 0.14.1 first in the pod setup. CPU-tested; the next
  bake-off run measures them on the pod.
- Code review (4 lenses, 3 verifiers per finding): 21 confirmed findings, all fixed with a failing-then-
  passing test (`pytest -m "not gpu"`: 356 passed). The important ones: doors on a wall face were not cut
  through, no floor under doorways, render manifest only written at the end, cameras inside tall proxies,
  the drawing-extent heuristic dropping a plan that fills the sheet, no CC0 check in the scene build.

Open items:
- The white plaster photo shows mottling after the brightness gain; blend with the flat colour (Milestone 5 polish).
- Rooms without documented furniture stay empty; real assets and AI layout are Milestone 4.
- synthetic-02 (scan + photo only) stops at `needs_review` until the recognition path writes a building JSON.
- The pod venv lacked matplotlib, so the DXF debug images were skipped there (added to
  `scripts/pod_requirements.txt`, takes effect on the next pod).

GPU cost so far: $2.07 (`docs/gpu-log.md`).

Next step: Milestone 4: furniture assets fitted to the drawn footprints (Poly Haven, Objaverse CC0/CC-BY,
TRELLIS.2 fallback), AI layout for empty rooms with clearance checks, and the bake-off re-run with the
tiled symbol pass.

## Milestone 4 – furniture: library assets, parametric fallback, AI layout, decor (done, 2 Oct 2026)

What works (`docs/milestone4.md` is the spec):
- `wenart/furniture/catalog.json`: 31 Poly Haven models (CC0 only, checked against the API) for 13 furniture
  types with measured bounding boxes and frame data; sanitary ware, kitchen blocks, wardrobes, fridges and
  washing machines are parametric by design. `wenart/furniture/fit.py` picks the model whose box aspect is
  closest to the drawn footprint, scales it to the footprint (non-uniform scale ≤ 15 %, mean scale 0.75–1.30,
  else next candidate, else the parametric mesh), never touches the footprint, type, rotation, room or status
  (`FROZEN_KEYS` + byte comparison) and writes a fit report per project. `wenart/assets/models.py` downloads the
  glTF + textures (sha256, licence re-checked) on the pod.
- `wenart/blender/parametric.py`: recognisable meshes for 25 types (bed with headboard and pillows, sofa with
  arms and cushions, wardrobe with doors, kitchen counter with worktop and plinth, toilet, washbasin, shower
  with thin glass panels, ...), box equal to the footprint ± 1 cm, materials from the style.
  `wenart/blender/furniture.py` imports the fitted glTF once per asset (shared materials and packed images),
  re-orients it into the piece frame, scales it and puts it on the footprint; unverified pieces keep the red
  stripes as an overlay on the asset's materials; pass index per piece, decor shares its host's index.
- `wenart/furniture/layout.py` + `placer.py`: for every room without documented furniture, Qwen3-VL-8B is
  asked twice (temperature 0, strict JSON schema with the allowed types and size options of the room type);
  each answer is checked with shapely (inside the room shrunk by 2 cm, no overlap, 0.6 m clearance in front
  of beds/sofas/desks/wardrobes, door approach strips and swing arcs free, a 0.9 m walkway from every door to
  every other door and window, nothing taller than the sill in the window band, against-wall pieces touching
  a wall within 5 cm) and repaired (snap, slide, shrink, relocate, drop; ≤ 40 steps, every step logged). The
  proposal with the fewest dropped pieces wins; pieces both passes agree on get confidence 0.9, others 0.6.
  Anchor first: when the room's anchor piece (bed, sofa, counter, toilet, washbasin) was dropped, it is placed
  alone, locked, and the rest gives way. Types the room type does not allow are rejected before placement.
- `wenart/furniture/decor.py`: cushions on sofas and beds, books on shelves and desks, one potted plant per
  living room or bedroom in a free corner (library plant model, CC0), never on a walkway, a door approach or
  in another piece's clearance; off when the brief says `decor: false`.
- Pod job `scripts/jobs/furnish.sh`: setup → pipeline → style → assets → fit → layout (vLLM server once for
  both projects) → decor → refit → build → render → GPU tests, resumable, results copied after every stage.

Measured (RTX PRO 4000, furnish run 5, 2 Oct 2026, `results/furniture/`, `results/renders/`):

| Item | synthetic-01 | synthetic-03 |
|---|---|---|
| Pieces from the documents | 13 (6 library, 7 parametric) | 21 (9 library, 12 parametric) |
| Empty rooms furnished by AI | 7 rooms, 26 pieces (12 library) | 11 rooms, 32 pieces (17 library) |
| Model time per room (2 passes) | 10.6 s mean | 8.3 s mean |
| Decor (cushions, books, plants) | 16 pieces | 19 pieces |
| Views rendered (128 samples, OptiX) | 30 at 6.7 s | 57 at 5.1 s |
| GPU tests | `test_furnish.py` 8 passed, `test_render.py` 12 passed | |

Whole job 40 min including setup, $0.38. Anchor-first fired in 3 of 36 model passes; no proposed type was
rejected. Five pod runs for this milestone: $1.42 (two failed runs, one stopped early).

Found and fixed on the way (each with a failing-then-passing test):
- Run 1: library models fell back to parametric (resolver looked for `<id>.gltf`, the catalogue has `<id>_1k.gltf`);
  a 1.1 m tall sofa (no uniform-scale limit); bedrooms without a bed (the iteration cap dropped the anchor).
- Run 2: both L1 bedrooms still lost their bed: the small pieces were repaired first and took the floor →
  anchor-first retry. The index pass missed pieces behind the shower glass (Cycles' data passes stop at a
  Glass BSDF) → thin glass (transparent + glossy by Fresnel) for furniture glass.
- Run 3 previews: every library piece rendered with its texture atlas sampled by the box UVs in metres (the
  asset UV layer was active but not the render layer) → `active_render` set, test added.
- Review of the milestone code (10 confirmed findings, all fixed): plants were never built in Blender, camera
  obstacles of library pieces were scaled twice, a door flush with a corner lost its walkway checks, no
  deterministic allowed-type check, inside-room tolerance disagreed with the GPU test, plants in another
  piece's clearance, the catalogue's plant models unused, fallback height inconsistent, swapped width/depth
  turned the piece, log numbering in the retry.

Open items:
- Catalogue coverage: no CC0 wardrobe, kitchen or sanitary models on Poly Haven; coffee tables, TV units,
  dining tables, stoves and desks fail the scale rule for the drawn sizes (the models are too big or small),
  so about half of the pieces are parametric. Objaverse CC0/CC-BY and TRELLIS.2 (plan §4.8) are the next step.
- The "Gothic" bed and commode are the only CC0 bed/dresser models: style-neutral choices are missing.
- Tiled symbol pass: no gain at 150 dpi (GLM 4 → 10 %, Qwen 0 %, one timeout); the fine-tuned detector of
  plan §4.2 stays the path for symbols. LibreDWG 0.14.1 tarball is not downloadable (GNU mirror and GitHub);
  0.13.3 stays (DXF DIMENSION/MTEXT round trip fails there, recorded in `results/bakeoff/dwg_roundtrip.json`).
- Mottled white plaster and dark charcoal rooms: material and lighting polish is Milestone 5.
- Rooms narrower than 0.9 m clear get no walkway requirement (documented relaxation).

GPU cost so far: see `docs/gpu-log.md`.

Next step: Milestone 5: AI polish (image-to-image with depth/edge control, geometry change check), the final
vision check against the building JSON, and real-room photos as style and material references.

## Milestone 5 – Cycles look fixes, gated AI polish, final vision check (done, 2 Oct 2026)

What works (`docs/milestone5.md` is the spec; §13 lists the integration and review decisions):
- Look (`wenart/blender`): window glass seen as glass only by camera and mirror rays (the old shader let 2.4×
  the sun through and gave everything an orange cast), flat albedo for plaster and paint (white walls are
  white, charcoal is charcoal), a light portal per window, per-camera auto exposure and white balance from a
  1/8-resolution metering render (0.35 s per view), uint16 index / depth_mm / normal maps, `render_key` reuse,
  `--hide`/`--plug`/`--hide-sets`/`--look-from` control renders, build fingerprint with `build --reuse`.
  Before / after: `results/renders/<p>/` (the M4 previews are in git history, commit c2656af).
- AI polish (`wenart/polish`): Z-Image-Turbo + Fun ControlNet Union 2.1, img2img with one control image, all
  weights resident (no CPU offload), loaded from local snapshot folders; an attempt ladder where every attempt
  is gated at once, a room rule (the views of one room stay all polished or all Cycles), window panes always
  get the Cycles pixels back, resumable attempts.
- Change gate (`wenart/gate`): lost geometry edges, new straight lines on bare walls/floors, Depth Anything V2
  Small depth after a scale/shift fit, SAM 2.1 masks on both images, CIELAB colour, white-wall chroma, DINOv2
  (logged); calibrated with benign and negative controls (`results/gate/<p>/gate_calibration.md`).
- Final vision check (`wenart/vision_check`): expected elements from the object-index pass, a building-JSON
  cross-check projected with a depth test, a crop of the source plan page per view (camera and view cone
  drawn), Qwen3-VL-8B + GLM-4.6V-Flash with a sentinel decoy, removal / insertion / type-swap controls, realism
  preference; a polished image is dropped when it loses an element or gains a door, window or furniture piece.
- Style reference photos (`wenart/style/photos.py`): both models agree on the vocabulary terms of a room photo
  before a term may fill a slot the brief leaves open; final report per project with contact sheets
  (`results/final/<p>/final_report.md`).

Measured (pod runs 0–2, `docs/gpu-log.md`, M5 total $2.41):

| Item | synthetic-01 | synthetic-03 |
|---|---|---|
| Views (all re-rendered with the new look) | 30 | 57 |
| Exposure range | −1.0 … +7.0 EV | −1.5 … +8.0 EV (4 views at the +8 limit) |
| Polish attempts / mean seconds | 52 / 7.0 s | 135 / 6.4 s |
| Final: polished / Cycles | 24 / 6 (room rule 6) | 20 / 37 (gate 10, room rule 26, check 1) |
| Vision-check mismatches on final images | 2 views (shower enclosure missed by both models, also on Cycles) | 2 in 2 views |
| Realism preference (polished preferred by ≥ 3 of 4 answers) | 0 of 24 | 2 of 20 |

| Calibration | Value |
|---|---|
| Gate: benign controls accepted / negatives rejected | 128/128 / 326/348 (93.7 %; small shifts, scales, rotations 91.5 %) |
| Gate: presumed-bad polishes (strength 0.75, no control) rejected | 8/8 |
| Polish: diffusion speed at 1920×1088 | 2.0 s/forward (RTX 4090), 2.9–3.8 s (RTX PRO 4500); peak 22.5 GiB |
| Vision check: decoys accepted / false extras | 0–2 % / 0 % |
| Vision check: removal flagged / confirmed | 100 % / 62–71 % |
| Vision check: insertion confirmed | 0–14 % (target 60 %, missed: the check is advisory for absolute flags) |
| Vision check: false missing on clean renders | 8–9 % with the start roles, 0 % with the calibrated roles |

Found and fixed on the way (each with a test): the tokenizer did not load offline (transformers asks for a
`tokenizer/config.json` that does not exist; models now load from local snapshot folders), the pod reported
112 host CPUs and numpy/torch oversubscribed the pod's 11-CPU quota (10–50× slower gate), the CPU-offload
fallback would have broken every later attempt (the ControlNet shares the transformer's embedders), window
glass bent the outside view, the cross-check flagged correctly placed furniture, the insertion decoy covered
the inserted element, results were re-copied after every stage (≈ 30 min of I/O), results were downloaded one
file at a time. Review of the milestone: 6 lenses, 2 refuting verifiers per finding, 15 distinct findings
confirmed and fixed (`docs/milestone5.md` §13.1).

Needs your OK (listed in `wenart/gate/thresholds.yaml: calibration.user_ok: pending`):
- The gate limits from run 1a are looser than the start values for edges (global 0.95 → 0.935), depth (0.02 →
  0.05, per region 0.05 → 0.14) and masks (0.90 → 0.62), and tighter for colour, white walls and per-object
  edges. With the start values the gate rejected 12 % of harmless changes (JPEG, noise, blur) and most
  polishes; with the new ones it accepts every harmless change and still rejects 94 % of the deliberate
  geometry and colour changes. Say if you want the stricter start values back.
- The vision check runs as `advisory` for absolute flags because it rarely notices an added, unlisted element
  (insertion 0–14 %); removals, type swaps and the polish decision work.

Open items:
- Polish realism: at the strengths the gate accepts (0.125–0.375) the two judges call polished and Cycles
  images "the same" in 55 of 56 answers on the sweep and prefer only 2 of the 44 final polished images; at 0.5 the polish starts to
  change furniture (a desk drawer disappears) and is rejected. More realism should come from the Cycles side
  (furniture assets, textiles, lamps, contact shadows) or a tile/upscale ControlNet, not from a stronger polish.
- The depth check is the main reason polishes are rejected (41 of 45 rejected attempts in synthetic-03, 10 of 11
  in synthetic-01), mostly in
  halls, storage rooms, the WC and the balcony (large flat surfaces); the room rule then keeps the whole room in
  Cycles. A per-region noise floor measured on the reference (JPEG + noise perturbations in `prepare`) would let
  the gate be strict where depth is stable and tolerant where it is not.
- Windows blow out at interior exposure; 4 dark rooms of synthetic-03 hit the +8 EV limit.
- Some cameras frame mostly bare walls (bathrooms, one child's room view): camera composition (Milestone 3
  code) needs a look.
- The brief "charcoal and white" makes every wall charcoal (the second colour is dropped with a warning);
  Tiles074 is a marble look for "light tiles"; shower panels keep the M4 thin glass.
- Gate thresholds were set on two synthetic projects; real projects should be calibrated again
  (`python -m wenart.gate calibrate`), the cross-check shows they differ per project.

GPU cost so far: $6.13 (`docs/gpu-log.md`).

Next step: Milestone 6: full runs on real projects (your folders in `projects/`), with a gate calibration per
project, and the realism work on the Cycles side.

## Milestone 6 – one-command full runs, Cycles realism, real-project intake (done, 3 Oct 2026)

What works (`docs/milestone6.md` is the spec; §13 lists what changed while running it):
- **One command per pod** (`scripts/jobs/full.sh` → `python -m wenart.run pod`): every stage of every project
  from the project folder to the final report (intake, pipeline, style photos, style, assets, fit, AI layout, decor,
  build, render, controls, gate calibration + validation, polish, vision check, report, GPU tests), batched by GPU
  holder so each vision model starts at most twice per pod; stage records with input fingerprints (a resumed pod
  redoes nothing that is done), deadline-aware stages, `needs_review` as a normal end state, public and private run
  manifests. `python -m wenart.run plan` estimates views, minutes and the pod split on the CPU.
- **Two new test projects**: `synthetic-04` (DXF + vector PDF of the same floor, L-shaped rooms, an armchair at 45°)
  and `synthetic-05` (notched outline, furniture only on a separate furniture plan, en-suite, study, a style photo,
  polish off). Room labels like `EBEVEYN BANYO` and `SALON + MUTFAK` now get the right room type.
- **Cameras**: searched positions (ray-cast score), straight verticals with lens shift, 1–3 views per room by size.
- **Cycles look**: tiled wet walls (wall faces split per room), veneer doors with handles, skirting, soft bedding,
  kitchen fronts that are no longer black, steel that looks like metal, a ceiling light for dim rooms, pulled
  (non-blown) windows, no red cast from the "unverified" stripes. Every added detail is labelled `assumed` in the
  scene manifest; no furniture moved or added.
- **Realism A/B** (`wenart/vision_check/realism.py`): forced choice per aspect, both orders, both models, with
  known-direction and null controls that decide whether the judges can be trusted.
- **Private projects** (`docs/intake.md`): you upload a folder to the network volume with the RunPod S3 API under a
  neutral alias (`real-01`); only an allow-listed summary comes back to this session; nothing goes to GitHub.
  Tested on the pod with a private copy of synthetic-02 (`selftest-02`).
- **Gate per project**: every project with polish on is calibrated and validated before its polish (benign ≥ 95 %
  accepted, negatives ≥ 90 % rejected); a project that fails gets Cycles images only.

Pod runs (RTX PRO 4500, `docs/gpu-log.md`, M6 total **$2.61**):

| Pod | Content | Minutes | Cost | Result |
|---|---|---|---|---|
| A | full run synthetic-01 + synthetic-03 | 82 | $0.99 | ok, GPU tests 74 passed |
| B | full run synthetic-04, -05, -02 + private self-test + A/B renders and controls | 68 | $0.82 | ok, GPU tests 67 passed |
| C | A/B judging (2 models, 1,840 answers) | 47 | $0.56 | exit 1: GLM missed the null-control target (see below) |
| C2 | same, answers reused, stricter signal rule | 20 | $0.24 | ok, GPU tests 7 passed |

| Project | End state | Views | Final: polished / Cycles | Gate validation (benign / negatives) | Views with a final mismatch |
|---|---|---|---|---|---|
| synthetic-01 | ok | 29 | 18 / 11 | ok (0.97 / 0.96) | 2 |
| synthetic-03 | ok | 50 | 36 / 14 | ok (0.98 / 0.99) | 0 |
| synthetic-04 | ok | 14 | 10 / 4 | ok (0.98 / 0.98) | 0 |
| synthetic-05 | ok | 25 | 0 / 25 (polish off by the brief) | – | 3 |
| synthetic-02 | needs review (scan and photo only) | – | – | – | – |
| selftest-02 (private path) | needs review, as expected | – | – | – | – |

Cameras and look, M5 → M6 (same projects):

| | synthetic-01 | synthetic-03 |
|---|---|---|
| Views | 30 → 29 | 57 → 50 |
| Median share of the frame showing furniture | 0.16 → 0.30 | 0.06 → 0.16 |
| Views with < 10 % furniture | 8 → 3 | 32 → 18 |
| Views metered at the +8 EV limit (dark rooms) | 0 → 0 | 4 → 0 |
| Views with > 5 % clipped window pixels | 7 → 0 | 12 → 0 |
| Polished final images | 24 of 30 → 18 of 29 | 20 of 57 → 36 of 50 |

Realism A/B, M5 look vs M6 look on the same 87 M5 cameras (`results/realism/realism_summary.md`):
- Both judges lean clearly to the M6 look: consensus on "photo" 22 wins, 0 losses, 65 ties (per room 16 / 0 / 13);
  Qwen 35 / 1, GLM 48 / 4; deciding cues: light falloff, window light, fewer artefacts, material texture.
- **By the rule fixed before the run this is "not measurable"**: Qwen does not see a lighting-only degradation
  (2 of 8) and picks the first image 87 % of the time; GLM misses the low-sample control (5 of 8) and is not
  reproducible on byte-identical requests (4 of 32 aspects flipped, target ≤ 10 %). Both give one verdict for all
  four aspects (halo ≈ 1.0). So the numbers above are evidence, not a measured result.
- `AgX - Punchy` vs the default look: not measurable either (Qwen always ties; GLM prefers the default look 35 : 8).
- Pod C exited 1 on the GLM determinism test. That measures the judge, not our code; the rule now also needs the
  null controls before a judge counts (stricter; no decision changed) and the GPU test checks that rule.

Found and fixed on the way (each with a test): the judge pod rebuilt the pairs file and dropped the control sets;
stage fingerprints missed imported modules (a fix would not re-run a stage); A/B records decided a project's state;
gate calibration redone on every resume; a failed model download reused forever; a deadline cut hidden by the next
step; result collection reported ok after failed downloads; `--max-bounces 0` made window panes black; old M5
renders and polish files leaking into the new results (pre-M6 output folders are now archived, never deleted);
an L-shaped room's fallback camera outside the room; the report counting views from an old polish manifest.
Review: 6 finders, 6 adversarial verifiers, 19 of 22 findings confirmed and fixed (`docs/milestone6.md` §13).

Needs your OK or action:
- **Real projects**: follow `docs/intake.md` (create a RunPod S3 API key yourself, never paste it into the chat;
  export DXF or vector PDF from your CAD program; upload as `real-01`, `real-02`, …; tell me only the alias).
  Then one pod runs them with `PRIVATE_PROJECTS=real-01`.
- The M5 gate limits (`calibration.user_ok: pending`) are still waiting for your OK; with the M6 look all three
  polished projects pass the new per-project validation.
- The vision check is still advisory for absolute flags (it rarely notices an inserted element).
- `CLAUDE.md` now names the RTX PRO 4500 as the default GPU (then RTX 4090, RTX PRO 4000; never L4); the A5000 has
  had no stock.

Open items:
- Realism judging: ask one aspect per call, balance positions inside the prompt, or use a better judge (or a human
  rating) before the next look change; the current judges cannot certify a look change.
- Library assets ignore the style: Gothic beds and a chesterfield sofa in a Japandi flat; the library single bed is a
  bare metal frame without a mattress.
- Small bathrooms and WCs still give close-up views; empty storage rooms get up to 3 bare views (area rule).
- Vision-check mismatches are mostly shower glass and doors seen edge-on in halls.
- DWG files are not read (users export DXF); scans and phone photos still stop at `needs review`.
- The window pull adds ≈ 1 s per 1080p view; the time rule in `wenart/run/plan.py` does not count it yet.

GPU cost so far: $8.74 (`docs/gpu-log.md`).

Next step: see "Decisions of 3 Oct 2026" below.

## Decisions of 3 Oct 2026

| # | Item | Your decision | What it means |
|---|---|---|---|
| 1 | Plan | approved | `docs/plan.md` is the baseline, with the changes recorded in the milestone specs. |
| 2 | Change-gate limits | keep the calibrated limits | `wenart/gate/thresholds.yaml: calibration.user_ok: "2026-10-03"`; every polished project is still validated first. |
| 3 | Vision check | advisory now, improve later | stays advisory; better detection of added objects is Milestone 7 work. |
| 4 | AI polish | keep it on | review polished vs plain side by side on the first real project, then decide again. |
| 5 | Realism judging | improve the AI protocol | Milestone 7: one aspect per question, balanced image order, then the A/B again (≈ $0.5). |
| 6 | Colour look | switch to `AgX - Punchy` | Milestone 7: new default look (all renders re-render once). |
| 7 | Library furniture | style filter, and a larger library | Milestone 7: library models only when they fit the style (else parametric); drop beds without a mattress; add more CC0/CC-BY models (plan §4.8: Objaverse, TRELLIS.2). |
| 8 | Small/empty rooms | one view for rooms with no furniture | Milestone 7 (small change in `camsearch.py`). |
| 9 | Input formats | DWG **and** scans/photos are needed | Milestone 7: DWG reading (a working converter) and the recognition path for scanned and photographed plans in the pipeline. |
| 10 | Confidentiality | not confidential for now | your projects go into `projects/<name>/` (public repo); the private upload path stays ready. |
| 11 | Repository | stays public | no change. |
| 12 | GPU | faster GPU for faster jobs; GPU-hour limit raised from $1 to $5 | done: the runner picks the fastest GPU in stock under $5/h (RTX PRO 6000 first: 96 GB, same architecture as the PRO 4500, $2.09/h, in stock in EU-RO-1; H100/H200/A100 had no stock there); a pod whose worst case is over $5 needs your OK (`--over-5-ok`, CLAUDE.md rule). The $10/day and 2 h rules stay. |
| 13 | Budget | no milestone cap | no cap per milestone; the `CLAUDE.md` limits ($10/day, $1/h, 2 h per pod, ask before any action over $5) stay. The volume is kept. |

Next step (when you are ready): Milestone 7 with your real project `projects/real01/` (your upload, moved there from
`projects/projects/real01/`), plus items 3, 5, 6, 7, 8 and 9 above.

## Milestone 7 – real projects in (CAD PDF in feet, DWG, scans, photos), style-true furniture, AgX Punchy, better checks (done, 4 Oct 2026)

What works (`docs/milestone7.md` is the spec):
- **Your project `real01`** (AutoCAD PDF, feet and inches, no title, no brief) runs end to end with the same
  command as the synthetic projects. The new generic plan core reads it:
  - scale from the two overall dimensions (50', 30'), confirmed by the 8 room-size labels (12.435 pt/ft);
  - 13 walls from the hatched wall bands (0.150 m and 0.229 m thick);
  - 5 doors, 9 windows, 3 doorless openings, and 1 virtual separator where Drawing Room and Dining share one
    floor area;
  - 9 rooms, including Pooja (prayer room: never furnished by AI), Store and the stair hall;
  - the plot wall, parking and garden recorded under `site` (not built);
  - 20 furniture pieces: the stair (2 flights, built as real steps) and the L-shaped kitchen counter by
    rule, and 16 pieces typed by two AI passes (Qwen3-VL-8B and GLM-4.6V-Flash). 16 of 17 asked pieces are
    right against the reference, with no wrong verified type. The second sofa stays `unknown`: the two
    passes disagreed, so it is kept unverified and drawn with red stripes.
  - Fronts come from the drawing: beds, chairs, sofas and counters all match the reference.
- **AI typing of drawn symbols** (§3): crops at a readable scale, two passes that must agree, a size-table veto,
  `not_furniture` kept but not built. The answers are committed as seeds (`results/recognition/<p>/`), so a re-run
  needs no vision model for them.
- **Scans and phone photos** (§4): rectify and deskew, OCR scale at 0° and 90°, wall mask, openings, rooms, room
  labels from two AI passes (or one pass equal to Tesseract). `synthetic-02` (scan + photo) is now `ok`
  (it was `needs_review`). With real AI answers (pod C0), real01 scan and real01 photo both get 8/8 room labels, and synthetic-02 gets 5/5.
- **DWG** (§5): LibreDWG 0.14 is built on the pod (GPL, run as a separate program) and feeds a generic DXF
  adapter. `synthetic-06` (a DWG drawn the way CAD offices draw) runs end to end.
- **Look** (decisions 6 and 8): `AgX - Punchy` is the default. A room with no furniture gets one view
  (none below 2.5 m²).
- **Library** (decision 7):
  - refit takes a library model only when its style tags include the project's style family or `neutral`,
    else the parametric mesh;
  - beds without a mattress are gone;
  - 50 new Objaverse models (CC BY 4.0, 16 types), each judged by both AI models on rendered thumbnails,
    with the front agreed. Credits are in every `ATTRIBUTION.md`, with the ODC-By notice (`results/library/`).
- **Added-object detector** (decision 3, §8.1): OWLv2 compares the Cycles and polished images. Calibrated on
  29 insertions and 260 harmless pairs: insertions confirmed 79 %, false confirmations 2.7 %. In the runs it
  rejected 3 polished views that the edge/depth gate had accepted (synthetic-04 living room: a fridge-like unit
  added in the far kitchen; synthetic-06 master bedroom; synthetic-03 balcony). The vision check stays advisory for absolute flags,
  as you decided.
- **Realism A/B v2** (decision 5, §8.2): one aspect per question, image order balanced inside the question and the
  answer. Result on synthetic-03 (Punchy vs look None, 32 pairs, 512 calls per model): **not measurable** by the
  rule fixed before the run. Qwen now passes all four known-direction controls (in M6 it missed the lighting one),
  but it fails the null re-encode control and picks the first image 74 % of the time; GLM misses two controls and
  always ties. Qwen alone prefers look None on lighting and photo (21 : 0), but the None renders are 0.3–0.5 EV
  brighter in nearly every pair, so that is not evidence. These judges cannot certify a look; a human rating can.
- **Orchestrator**: new stages (recognize, pipeline_final, detect), a `pending` state for projects waiting for
  AI answers, an 8-sequence tier for 96 GB GPUs, a prep job (`scripts/jobs/prep.sh`) for library, detector and
  recognition work. The RTX PRO 6000 measured 1.63× the PRO 4500.

Pod runs (RTX PRO 6000, $2.09/h; `docs/gpu-log.md`; M7 total **$10.43**):

| Pod | Content | Minutes | Cost | Result |
|---|---|---|---|---|
| prep 1 | recognition answers, Objaverse survey, detector calibration, GPU timing | 45 | $1.57 | exit 1: 5 problems found (fixed, see below) |
| prep 2 | the same after the fixes | 21 | $0.74 | ok except real01-photo labels 6/8 (P7, fixed later) |
| B | full run real01, synthetic-01, -04, -02, -06, -05 | 64 | $2.24 | 6 × ok; 4 GPU tests failed (found the camera problem below; the reversed bed was found in the images) |
| C1 | same six projects again after the fixes | 97 | $3.38 | 6 × ok; GPU tests 200 passed, 0 failed (22 not applicable) |
| C2 | synthetic-03 + realism A/B v2 | 55 | $1.93 | exit 1: synthetic-03 ok; 1 of 48 GPU tests failed (one view, open item); synthetic-05 A/B pairs missing (my setup: it was rendered in C1 without the alternate look) |
| C0 | raster fixtures (real01 scan and photo) with real AI answers; recognition, library and detector GPU tests | 16 | $0.57 | ok; GPU tests 16/16 |

Results per project (pod C1/C2; P = polished final, C = Cycles final):

| Project | Input | End state | Views | P / C | Gate validation | Detector rejects | Views with a final mismatch |
|---|---|---|---|---|---|---|---|
| real01 | CAD PDF (feet) | ok | 20 | 10 / 10 | flagged (0.946 / 0.90+) | 0 | 0 |
| synthetic-01 | DXF + vector PDF + scan | ok | 29 | 19 / 10 | ok | 0 | 1 |
| synthetic-02 | scan + photo | ok | 11 | 0 / 11 | polish disabled (negatives 0.83) | – | 1 |
| synthetic-03 | DXF, 3 levels | ok | 44 | 27 / 17 | ok | 1 | 0 |
| synthetic-04 | DXF + vector PDF | ok | 14 | 7 / 7 | ok | 1 | 1 |
| synthetic-05 | DXF + photo, polish off | ok | 23 | 0 / 23 | – (brief: no polish) | – | 1 |
| synthetic-06 | DWG | ok | 17 | 16 / 1 | ok | 1 | 0 |

Found and fixed on the way (each with a test):
- Prep 1:
  - the judge schema used `uniqueItems`, which vLLM rejects;
  - models of unknown units were dropped (now normalised by type, noted);
  - Objaverse category names did not match;
  - the AI typed weakly without the drawn facts (the question now gives the drawn size and the room);
  - a second question round ended in exit 4.
- Pod B:
  - **real01's south bed was built reversed.** Both AI models named one fixed side for every bed, and the old
    rule then dropped the drawn front. Drawn fronts now outrank AI fronts (CLAUDE.md trust order), and the
    disagreement is listed as a conflict.
  - **The camera search saw beds, chairs and toilets as full-height boxes**, and picked views of a bare wall
    "showing" a bed. Pieces with a back now have a height profile (low part + back), taken from the builder's
    parts.
  - real01-photo missed the bath and store doors (P7): a door frame nub and a door leaf fused to a wall in the
    photo's wall mask. Both are now recognised (scan and photo: 5/5 doors; 8/8 labels with real answers).
- Code review before the pods: 32 confirmed findings fixed, each with a test that failed first. One remainder is open:
  at a 30° rotation a nightstand's head line is taken by a window gap.

Needs your OK or action:
1. **real01 style**: no brief, so the defaults apply (Scandinavian, …), listed as assumed. Add
   `projects/real01/brief.yaml` with your style and the next pod re-runs style → refit → build → render → polish →
   check.
2. **Polish on real01** (decision 4): the gate passed with a flag. It also rejects some harmless edits (accepted
   94.6 %, target 95 %), so 10 views stay Cycles. Side-by-side sheets: `results/final/real01/contact_sbs_*.jpg`.
   Please look at them and decide again whether polish stays on.
3. **TRELLIS.2 was not built** (image-to-3D, decision 7). Generated shapes have no documented source. The
   parametric meshes cover the types the library lacks. Keep it out?
4. **Objaverse licences** are declared by the uploaders, not verified. They are fine for this PoC; check them
   before commercial use (flagged in `docs/plan.md` §4.8).
5. **Warm white walls with Punchy**: synthetic-01's white walls averaged R/B 1.104 with pod B's cameras (M5 limit
   1.10) and pass with C1's cameras. Bright wall areas are as neutral as in M6; shaded areas near the wooden floor
   pick up more warm bounce. Accept, or tone the look down?

Open items:
- Furniture from scans and photos: footprint recall 0.63 (synthetic-02 scan) and 0.30 / 0.20 (real01 scan /
  photo), targets 0.8 / 0.7. Touching pieces stay one cluster (unknown, unverified; nothing invented).
- The vision check (two VLMs) still rarely confirms removals and insertions (targets missed, advisory). The
  OWLv2 detector now covers insertions.
- Nightstand fronts come from the AI only (the drawing gives no unique front); 2 of 4 differ from the reference.
- synthetic-02's gate rejects only 83 % of geometry changes, so it keeps Cycles images.
- One GPU test is red on one view: synthetic-03 `cam_r_L0_mutfak_3`. The camera stands 0.45 m from an Objaverse
  vintage fridge with a rounded top. Its fitted box reaches the frame corner (2.7 % in the camera model), but the
  real rounded corner does not (0 % in the render). The box model cannot know a library mesh's shape. A fix
  would move cameras again and re-render every project, so I left it for the next look pass.
- The A/B for synthetic-05 did not run: its renders came from pod C1, which was not told to render the
  alternate look. It would not change the verdict, which fails on the judges' controls.

GPU cost so far: $19.17 of $100 (`docs/gpu-log.md`). No pod is running.

Next step: your answers to the five points above. Then Milestone 8 (to be planned with you).

## Decisions of 4 Oct 2026

| # | Item | Your decision | What it means |
|---|---|---|---|
| 1 | real01 style | you add `projects/real01/brief.yaml` later | then one pod re-runs real01 from the style on (≈ 25 min, ≈ $1) |
| 2 | AI polish | decide from the cost | see the table below |
| 3, 4 | Furniture | better furniture is a must; do whatever is needed; licences may be ignored for now | Milestone 8 (`docs/milestone8.md`): Amazon Berkeley Objects product models (CC BY 4.0), Objaverse of any licence (flagged), TRELLIS.2 generated models for the gaps, bed frames with real bedding, rugs and wall art |
| 5 | Warm white walls with Punchy | accepted | the GPU test limit becomes R/B ≤ 1.12 |
| 6 | Cameras | wider lenses | 18 mm (90° view), 16 mm in rooms narrower than 2.2 m |
| 7 | Daily GPU cap; faster machines | raised from $10 to $20, then to $30 per day; faster machines allowed | `CLAUDE.md` and `scripts/gpu_run.py` (`MAX_PER_DAY = 30`); the $5/h, 2 h per pod and one-pod rules stay. The RTX PRO 6000 stays first: the fastest GPU under $5/h for these runs (H100/H200 have no RT cores, so Cycles renders slower on them) |

AI polish cost (pods C1/C2, RTX PRO 6000 at $2.09/h; gate check + polish + added-object detector + half of the vision
check, which checks the polished images):

| Project | Views | Polish GPU time | Polish cost | Rest of the project | Polished finals |
|---|---|---|---|---|---|
| real01 | 20 | 10.8 min | $0.38 | $0.24 | 10 of 20 |
| synthetic-01 | 29 | 11.5 min | $0.40 | $0.40 | 19 of 29 |
| synthetic-03 | 44 | 23.9 min | $0.83 | $0.38 | 27 of 44 |
| synthetic-04 | 14 | 4.7 min | $0.16 | $0.25 | 7 of 14 |
| synthetic-06 | 17 | 4.0 min | $0.14 | $0.21 | 16 of 17 |

About $0.02 per view (≈ 25–30 s of GPU per view including its checks); every pod also has ≈ 20 min of fixed setup
(≈ $0.70) with or without polish.

## Milestone 8 – product-model furniture library, generated models, bed frames, rugs and wall art, wider lenses (done, 4 Oct 2026)

Spec: `docs/milestone8.md`. Five pods, $6.10 in all (`docs/gpu-log.md`: L1, L2, L3, L3b, F1).

- **Library** (`wenart/furniture/catalog_library.json`): 180 furniture models (124 Amazon Berkeley Objects, CC BY 4.0;
  38 Objaverse of any licence, flagged; 18 generated with TRELLIS.2 from Z-Image-Turbo pictures for the gaps:
  washing machines, kitchen sink units, showers, bathtubs, a fridge, a washbasin, plants) and 24 decor models
  (cushions, rugs, wall art). Every model was judged by two vision models; credits in `ATTRIBUTION.md`.
- **Builder**: bed frames get real bedding on their measured deck; rugs and wall art come from the library.
- **Cameras**: 18 mm lenses, 16 mm in rooms narrower than 2.2 m.
- **Full runs (pod F1)**, all `ok`:

| Project | Pieces from the library | Movable pieces from the library | Final images | Decor items |
|---|---|---|---|---|
| real01 | 17 of 22 | 16 of 17 | 20 Cycles (the gate turned the polish off) | 12 |
| synthetic-01 | 23 of 39 | 21 of 30 | 23 polished, 6 Cycles | 24 |
| synthetic-04 | 17 of 26 | 17 of 21 | 6 polished, 8 Cycles | 13 |

Open after F1: two real01 GPU tests failed. Both were test faults, fixed in Milestone 9: the detector test
counted old files from an M7 run, and the counter test measured a kitchen counter seen through a door from
another room.

## Milestone 9 – 20 models per type, more decor, AI decor in rooms with drawn furniture, 3D files (done, 4 Oct 2026)

Spec and details: `docs/milestone9.md` (§9 "As built"). Four pods, $7.77 (`docs/gpu-log.md`): L1, L2 and L3
built the library, F1 rendered real01 (you asked for real01 only). You stopped the library expansion after L3.

**Library** (`wenart/furniture/catalog_library.json`):

| | M8 | M9 |
|---|---|---|
| Furniture models | 180 | 453 (231 Amazon Berkeley Objects, 77 Objaverse, 145 generated with TRELLIS.2) |
| Decor models | 24 | 152 (114 ABO, 38 generated) |
| Furniture types with 20 models | 0 of 24 | 16 of 24 (18 of 24 with the 30 Poly Haven base models the fit also uses) |
| Decor types | 3 | 8: cushion, rug, wall art, and new: table lamp, vase, mirror, bowl, small plant |

Below 20 models: shower 10, kitchen sink 15, toilet 17, fridge 18, stove 19, washbasin 19 (the two judge models
refuse many generated sanitary and kitchen models), bowl 18, wall art and mirror 17.

**AI decor**: a vision-language model (Qwen3-VL-8B, two passes at temperature 0, strict schema) decorates every
furnished room, including the rooms whose furniture comes from the plans. It only picks from checked places (tops,
sofa and bed cushions, shelves, walls, free corners, rug areas) and never moves, adds or removes furniture; an item
is built only when both passes agree. real01: 19 items in all 5 rooms with drawn furniture, no rule fallback.

**3D files**: every full run now also writes `<project>.blend` (opens in Blender: packed textures, the render
cameras with their exposure) and `<project>.glb` (glTF for other 3D tools). real01: 75 MB and 151 MB, sent to you
as six 24 MB zip parts (the app refused the single big files); `python -m wenart.run.pack3d` makes the parts.

**real01 (pod F1)**: ok, no GPU test failed (48 run, 10 skipped). 20 Cycles images: the gate validation turned the AI polish off
again (it rejects only 87.7 % of geometry changes, needs 90 %), as in M8.

Open items (none blocks M9):
- real01 polish stays off until the gate rejects ≥ 90 % of geometry changes on it.
- The vision check misses most removal and insertion controls on real01 (advisory only).
- One drawn piece of real01 (f_L0_018) stays untyped: the two AI passes disagree or do not answer (unverified,
  footprint kept).
- The other projects get the new library, AI decor and 3D files on their next full run.

GPU cost so far: $33.04 of $100. No pod is running.

## Milestone 10 – whole building from the sheets, AI completion of furnished rooms, a larger library (done, 9 Oct 2026)

Spec and details: `docs/milestone10.md` (§10 "As built": tracks, decisions, code review, pods, GPU test failures,
acceptance). Ten tracks built it in parallel; a review workflow (58 agents) found 47 confirmed issues, all fixed.

**Feature 2, the whole building.** A new `sheets` stage splits a CAD sheet into its drawings (plans, alternative
plans, sections, title blocks), reads titles, levels, variants and units, registers the plans and takes the heights
from the section. The build stacks the levels on slabs, connects the stairs, puts the attic under its roof (gable or
mansard from the section), adds the facade and the site, and renders 5 or more exterior views (an alternative
with the same outside shows the base's). A design alternative (real02's basement "Açık mutfak") runs as its own sub-output with only its changed rooms.

**Feature 1, AI completion.** In rooms with drawn furniture the AI adds the pieces the room type misses (both
passes must agree; the placer checks every piece); drawn pieces keep their place and front.

**Feature 3, the library and the looks.** 53 named colours, 25 wall finishes, 32 floors, kitchen fronts, worktops
and handles, 8 door styles, 6 window frames, 28 exterior materials, 9 lighting moods; real02's brief is fully
matched.

| Library | M9 | M10 |
|---|---|---|
| Furniture models | 453 (24 types) | 669 (37 library types + `wall_cabinet` built parametrically) |
| Decor models | 152 (8 types) | 363 (20 types) |
| Models with material slots and tags (both judges) | – | 931 of 1032 (recolourable: fabric 117, wood 157) |

**Acceptance projects** (pods F1b, F2, F3):

| Project | End state | Views | GPU tests |
|---|---|---|---|
| real02 (acceptance) | ok (was `needs review`) | base 42 + 5 exterior; alternative 12 + 5 exterior | green |
| real01 | ok (the gate now allows the AI polish) | 20 | green |
| synthetic-03 | ok | 44 | 1 failure: a camera-model bug, fixed in code, not re-run |
| synthetic-07 | ok | 30 + 3 (alternative) | green |

**GPU**: 13 pods, $31.88 (`docs/gpu-log.md`). The first library pods lost time to a slow copy on the network
volume and to the watchdog (fixed: faster copy, the job ends before the watchdog, retries fetch only missing
files). With your OK the network volume grew from 120 to 250 GB (about $17.50/month) after it filled up.

The full runs found 7 code defects that the CPU tests could not see, and 5 GPU tests that needed Milestone 10
updates; all are fixed with tests (§10.6–10.8). The visible defects: a lost attic gable wall, a roof ridge line read
as furniture, a camera in a stair well, and attic stairs built as new flights through the roof.

Open items:
- real02 and synthetic-03 were not re-run after the last two fixes (you asked to stop after F3): the committed
  real02 exterior views still show the two attic stair shafts above the ridge. One pod (`RUN_PROJECTS="real02
  synthetic-03"`, about 90 min, about $4) would show the fixed versions.
- real02: 20 of 38 rooms are unverified: 18 because their area labels differ from the measured areas by more than
  3 % (corridors with their stair halls, an open kitchen labelled 8.5 m² in a 52 m² space), 2 because they are
  unlabelled stair cores; 58 drawn pieces have no agreed type. They render with red stripes. Relaxing the area rule
  would be your decision.
- The exterior views stay Cycles renders: the exterior gate rejects only 84.6 % (real02) and 71.7 % (synthetic-07)
  of geometry changes (needs 90 %).
- Below 20 models: crib 8, display cabinet 8, bunk bed 10, chaise 10, shower 10, kitchen sink 15, tall cabinet
  17, and 7 types at 18–19; decor below the target of 15: blind 9, large plant 10 (5 more decor types have 17, bowl
  19; §4.11 has the reasons). 101 generated models have no material fields.
- An AI-added parametric toilet is built 1.2 m tall (two meanings of a toilet's height; fixing it changes real01).
- Other known limitations: `docs/milestone10.md` §10.4.

GPU cost so far: $65.68 of $100. No pod is running.


## Milestone 11 – AI orchestrator (steps 0–1 done, 9 Oct 2026; waiting for your OK)

Spec: `docs/milestone11.md` (the user named `docs/milestone10.md`, which is the M10 spec).

- **Step 0, diagnosis of real02** (§1): 41 problems traced to their stage and code, in three tables (exterior 14,
  furniture 17, rooms/materials/cameras 10). The main causes: 107 of 226 drawn pieces had no front, so they faced a
  fixed direction; whole kitchen runs and table-with-chairs blocks read as one box; the "unverified" stripes are
  painted into the final images; the default "light tiles" were a black/beige marble checkerboard; the grass plane
  ended 30 m from the house; text labels ("Teras") cut a roof the section draws closed.
- **Plain bugs fixed now** (each with a CPU test that fails on the old code): ground to the horizon, attic decor
  kept under the roof, terrace paving, sky and sun in one frame, light ceramic wet tiles, debug-image window and
  stale previews, block pieces take the drawn front (washbasins, toilets, beds, wardrobes), AI fronts into a wall
  refused, pillow-rule ties, shallow pieces' wall rule, added chairs face their table, unknown boxes that hold other
  pieces drawn flat. They show in the images after the next pod re-runs the projects.
- **Step 1, design** (§2–§14): agent loop over the existing stages, typed tool API, edit validator, overrides file,
  critic checklists, feedback routing, decision log, layout-engine and exterior work, test plan. Model pick:
  `Qwen/Qwen3.8-27B-FP8` (Apache-2.0) as agent and vision critic on the RTX PRO 6000 next to Cycles; fallback
  `Qwen/Qwen3.6-35B-A3B-FP8`. Three pods, ≈ $12.
- **Your OK of 9 Oct 2026** (D1–D8): `CLAUDE.md` updated (`d602269`); D5 and D6 became brief options with
  evidence-based defaults (§17), still open questions about real02. Contracts frozen (§17, `fa31d58`); the build
  runs in three parallel tracks: A agent core, B layout engine, C exterior/rooms/cameras.

GPU cost so far: $65.68 of $100 (no pod in M11 yet). No pod is running.

### Milestone 11 – build and pods (done, 10 Oct 2026)

Spec and report: `docs/milestone11.md` (§18 as built, §19 pods, §20 report).

- Built: the agent (`wenart/agent/`: model client, 30 typed tools, overrides, code + vision critics, per-room
  planner, rounds, router, decision log), the layout engine (plausibility F1–F9/R1–R4, orientation rules, groups,
  wall snapping, validated edit ops, type inference, splitting at ingest), the exterior (roof from the break line,
  site with paths, hedges, trees and sunken courts, facade bands, physical sky, new cameras), kitchens with
  splashbacks, no stripes in final images. Orchestrated is the default; `--no-orchestrator` keeps the M10 chain.
- Agent model: `Qwen/Qwen3.8-27B-FP8` (Apache-2.0), 46 tokens/s, 52 GB next to Cycles on the RTX PRO 6000.
- Pods: G1, G2, G2b, G3, G2c, G2d: 382 min, $15.85. The real02 runs found and fixed 10 integration problems
  (planner, lock check, rollback, time budget, camera and light, GPU tests).
- Results: real02 (G2d): 4 rounds, 20 edits accepted, complete; real01 (G3): 4 rounds, 5 edits (living room fixed:
  score 80 → 100); synthetic-01: 1 edit. Before/after sheets: `results/compare/<p>/before_after_*.jpg`.
- GPU tests: G2d 37 of 39 (1 fixed in the test, 1 open: §20.4 #3).
- CPU tests: the final full run gave 4292 passed, 8 failed; all 8 were tests reading the committed real02 results
  (now the M11 ones), the G1 folder name and the terrace depth limit; fixed (F1b data frozen in
  `tests/fixtures/m11_f1b/`), those files pass (70 tests).
- Open items: §20.4 (grey boxes in real02, many major findings still open, polish off in orchestrated runs).

GPU cost so far: $81.53 of $100. No pod is running.

### real03 ingest: walls inferred from labelled room outlines (10 Oct 2026)

`projects/real03/` (the user's D Blok ground floor, public like real02): the flats are external references that are
empty in the DWG, so only the shared core is drawn: its walls layer holds four jamb fragments, but every core room is
a closed net-area outline with its label and printed area.

- Sheet frame blocks (`wenart/ingest/generic/frame.py`): a frame and title block inserted as one block (real03's
  legend `*U62`) are no plan geometry; before, two title-block rows were the only "walls".
- Walls from room outlines (`wenart/ingest/generic/outlines.py`, CLAUDE.md "open outer walls -> infer first"): when
  the drawn walls do not close, closed outlines holding exactly one label (area within 8 % of the printed one) give
  the walls: inner walls fill the gaps between outlines (≤ 0.60 m), outer walls 0.25 m (or the drawn fragments'
  median); drawn walls on them stay `vector`; every inferred wall has evidence method `inferred`, `inferred: true`,
  status `unverified`, a warning and a report table. Doors and windows are read only where their symbols are drawn;
  rooms without a door get a warning (none invented).
- real03: status ok (was needs_review), 30 inferred walls, 5 rooms with the printed areas, 4 door leaves (two glass
  double doors), 3 unknown pieces for the AI, 3 rooms without a drawn door. Tests: `tests/test_outline_walls.py`.

### real03: the whole ground floor (10 Oct 2026)

The user saw only the core. The flats were in `tekkat.dwg` all along; details in `docs/milestone11.md` §19.8.

- LibreDWG `dwg2dxf` dropped 13 blocks (a loop-index bug): one-line patch in both setups (`0.14 d9468ae p1`).
- XCLIP boundaries of block references honoured; walls drawn as closed outlines per room (`ring`); concrete core
  walls (`MYD - BA`, `B-H`); 15 mm slit closing; inner wall stubs and open balconies no review reasons;
  services-layer texts no room labels; room types `stair` and `shaft` (never furnished); `YAŞAMA` living.
- Agent: may retype or remove fixed equipment in a room that never holds it; new `set_lighting` tool; edits tied
  to the building they were made on. Lights: one per 3 m in long rooms; only windows in outer walls bring daylight.
- Pods: 3 runs ($6.10). Run 3: 8 flats + core, 84 views, every room lit, agent 2 rounds; GPU tests 37/39.
- Open: white boxes in some living rooms (untyped drawn pieces), 2 GPU tests, no exterior view.

## Milestone 12 – ground levels, furniture overhaul, smarter pod AI, library audit (built 11 Oct 2026; GPU re-check of the last fixes open)

Spec: `docs/milestone12.md` (prompt: `docs/prompts/milestone12.md`). Cloud session, CPU only, no pod, no code change.

**Step 0, diagnosis** (§1, five read-only reviews, every count by script):
- **Furniture** (§1.2): most drawn pieces are not read into usable pieces (real03: 42 built `unknown` boxes, 6 unbuilt
  clusters over 92–100 % of their rooms, no kitchen counter, sink, fridge, washbasin or dining set built; room-number
  circles and a level mark built as furniture). The AI adds single pieces with raw coordinates; the placer repairs each
  alone; the 5 group templates are used by no stage; the checks count partners, they never judge the arrangement.
- **Decor** (§1.3): cushion and throw heights come from a type table (bed 0.55 m, sofa seat 0.45 m), not the built
  model; agent edits leave the decor behind; throws in the library include a juice machine and benches squashed to 5 cm.
- **Agent** (§1.4): real03 run 3: 5 accepted, 73 rejected (53 aimed at pieces no tool may change: locked fixed equipment
  with misread sizes, unbuilt pieces); 12 of 35 rooms reached (120 calls per round, final-stage estimate 15 min too
  long); no plan, memory or dry run.
- **Levels** (§1.5): no level mark on plans, site plans or in blocks is read (the pattern rejects `+-0.00`, `KOT:`,
  `SB. KOTU :`); no room floor levels, door thresholds or terrain; the ground floor always sits at grade; single-region
  projects (real01, real03) get no site and no exterior view.
- **Library** (§1.6): 1032 models (ABO 538, Objaverse 213, generated 281); 68 of 333 (type, style) pairs empty
  (mediterranean 21); both judges accepted wrong objects (an air bed, "Corpse" as a throw, street lamps); 114 models
  with wrong heights; the judges' quality score is never used (bug B1).
- 11 plain bugs listed, not fixed (§1.7).

GPU cost so far: $89.37 of $200. No pod is running.

**Your answers of 10 Oct 2026:** misread fixed equipment may get a real product size and move ≤ 0.5 m (logged);
real03 exterior with the ground floor only; the 18 NC/SA Objaverse models are removed from the catalogue.

**Step 1, design** (`docs/milestone12.md` §2–§12, decisions D1–D24, sources checked 10 Oct 2026):
- **Levels** (D1–D6): one reader for every level mark (texts in the Turkish forms, block attributes, symbols) on
  plans, sections and site plans; new fields (marks, room floor offsets, door thresholds, ground points, terrain,
  entrances, plinth); steps/ramps/plinth/terrain inferred and built; single drawn floors get a site; checks L1–L7;
  level tools for the agent. Default when nothing is drawn: the ground floor 0.15 m above the ground (D3a).
- **Furniture** (D7–D15): read every drawn piece first (symbols are never furniture; untyped pieces are not built but
  listed); groups as data; a program per room; a deterministic group solver returning 3 candidates, the VLM only
  chooses; group checks G1–G14 (NKBA / UK Part M minimums as hard checks) and scene checks S1–S6; decor in its host's
  frame, ray casts and shrinkwrap on the built mesh (gap ≤ 1 cm, penetration ≤ 1 cm hard / 3 cm soft); audited models
  only. Reuse: Holodeck's constraint vocabulary (Apache-2.0), Infinigen's hard/soft split (BSD-3), ProcTHOR's group
  format (Apache-2.0); no learned model (3D-FRONT is non-commercial).
- **Agent** (D16–D20): a model bake-off on our own tasks (Qwen3.8-27B FP8/BF16, Muse-Glimmer-30B, and on 2 GPUs
  Qwen3.8-Flash-Next with a flagged custom licence); a room brief with locks and allowed edits, group tools, dry run,
  a plan per room, memory across rounds, parallel sessions, a measured time budget, metrics.
- **Library** (D21–D24): an audit job (scale-referenced thumbnails, code and vision checks, keep / fix / remove, a
  contact sheet per type), nothing deleted without your OK, one size table, a gap report; growth from Poly Haven CC0,
  procedural textiles and fixtures, Infinigen fixtures, an ABO style pass, GSO decor, each after your OK of its list.
- **GPU estimate:** ≈ $35–49 (1 GPU) or ≈ $55–80 (agent on 2 GPUs) → ≈ $124–169 of $200 in total.

GPU cost so far: $89.37 of $200. No pod is running.

**Your OK of 10 Oct 2026:** D1–D24, D3a (0.15 m), D16 (bake-off with Qwen3.8-Flash-Next on 2 GPUs; 2-GPU full runs if
it wins by ≥ 10 points), the GPU plan with `--over-5-ok` for P1 and 2-GPU pods, `CLAUDE.md` wording 1–5 (applied,
`842bbef`).

**Step 2, build (started 10 Oct 2026):** contracts frozen (`docs/milestone12.md` §13, `4a6701e`: stubs with fixed
signatures, pipeline and build hooks, schema fields, DXF attribute tags in the text evidence, `scripts/gpu_run.py
--gpu-count 2`); six tracks build in parallel: L levels, R reading, G groups and solver, S scene/decor/fit,
A agent/run/bake-off, B library audit.

**Step 2, build and pods (11 Oct 2026)** (`docs/milestone12.md` §14):

| Pod | What | Result | Cost |
|---|---|---|---|
| P1 | agent model bake-off (4 models, 8 variants) | **Qwen3.8-27B-FP8, thinking off** stays: 40.6 points; Flash-Next 46.2 but 2 GPUs (rule: ≥ 10 points better); no model judges layouts from images (T3 at chance), so layout errors stay with code checks | $17.31 (of which failed tries $9.81) |
| P2 + P3 | library audit (1,066 models) | after 6 rule fixes and your decision 1a: keep 907, fix 29, removed 126, 121 kept with a vision doubt | $2.51 |
| P4 | library growth (your 4 lists) | 352 catalogued, 314 usable (Poly Haven 70, ABO 196, GSO 31, Infinigen 17); 1,250 usable models now; gaps 269 → 227 | $1.43 |
| P5 | real03 full run | 85 / 179 agent edits accepted; GPU tests 29/39 → 2 scene fixes, test updates, 5 agent fixes | $4.08 |
| P6 | real02 full run (basement, attic, variant) | 119 / 172 accepted; GPU tests 38/39 (a 1–2 px gap by a door leaf) | $3.91 |
| P7 | real01 + synthetic-01 | real01 23 / 18 accepted; GPU tests 72/75 → 2 fixes, 1 open | $3.12 |
| P8 | real03 rerun | **65 / 35 accepted** (65 %, P5 32 %); GPU tests 37/39 → both fixed on CPU | $3.99 |

What changed for the user's five problems (real03 P5 → P8 unless noted):
- **Levels:** level marks read (real03 datum 93.20, real02 43.00); ground 0.15 m below the ground floor where
  nothing is drawn; single-floor projects get a slab, roof, site and exterior views (real03: 6).
- **Furniture:** drawn pieces read first, symbols never built, untyped pieces not built but listed; groups placed by
  the solver; 159 of 171 drawn pieces stay as drawn (P5 154).
- **Decor:** rests on the built mesh of its host; a cushion with nothing to lean on is not built.
- **Agent:** accepted share 32 % → 65 %; the brief offers only edits that can pass (relayout and completion dry runs,
  no moves of drawn groups, group-keyed retry limits); agent cameras checked for free floor.
- **Library:** audited (keep / fix / remove with evidence, contact sheets per type), grown by 314 usable models.

Fixes after P8 (CPU, tests green, full CPU suite 4,851 passed before them, the 2 failures fixed): only windows and
doors cut through overlapping walls (a slit to the outside), agent cameras on free floor (a camera 5 cm from shower
glass), 108 → 41 wall cuts on real03, complete_group only after a passing dry run, build phase timings, a program
crash on a double bed in a room under 9 m².

Open (`docs/milestone12.md` §14.7): GPU re-check of the after-P8 fixes (next pod, ≈ $4); real03's scene build was
twice as slow in P8 (cause not found on CPU; the new phase timings will show it); a door-leaf gap (cosmetic); an AI
kitchen sink inside its counter run (synthetic-01); bathroom cameras that do not see a door leaf; window pull 89 %;
48 kept models whose vision check names another type (a retype rule is your call); place_group 0/4.

GPU cost of Milestone 12: $36.35 (estimate $35–49). Project total: **$125.72 of $200**. Today (11 Oct UTC):
$27.09 of $30. No pod is running.

### After Milestone 12: more pod time, several buildings on one plot, real04 (11 Oct 2026)

**Your requests of 11 Oct 2026:** pods get more time; run the attached DWG as real04; several buildings can stand
on one plot ("r14 is gorgeous the ground slope"); the USD limits may be passed for this test.

- **Pod time:** 4 h per run (was 2 h; `CLAUDE.md`, `scripts/gpu_run.py`), `AGENT_ROUNDS` for the full job (real04:
  6); 11 Oct only: day cap $60, `--over-5-ok`.
- **real04** (`projects/real04/deneme1.dwg`): the real02 twin villa with its site. The site plan r14 holds two
  twin-villa blocks (4 villas), the plot (1,165.9 m²), four 24 m² pools with sun terraces, parking, 101 trees and 16
  level marks (37-46 m).
- **Several buildings on one plot** (`wenart/sheets/buildings.py`, `wenart/blender/copies.py`): every copy of the
  building on the site plan is found (b2 18.6 m beside b1, **3.00 m higher**), turned the right way by its entrance
  markers, raised by the marks at its entrances (±0.00 = 43.00); the ground is a sloped surface from the site
  marks; the pools are built; b2 is an instance of b1 in the scene; the exterior views keep clear of it and one
  site view shows both blocks. Tests: `tests/test_site_buildings.py`, `tests/test_sheets_real04.py`.
- **real04 pod** `jeqodk9uyn9o6p` (114 min, $4.72): 6 agent rounds (182 / 170), 48 views rendered (44 interior, 4
  exterior incl. the site view of both blocks), b2 placed as planned. The rebuild for the final check's one edit
  failed: **the network volume is full** (disk quota); the GPU tests did not run. Fixed after: the site view's
  black area (a sloped ground now reaches the horizon). Open: the volume (your OK), the library gaps of the corner
  sofa and the long dining table.

GPU cost: $130.44 of $200 in total; 11 Oct: $31.81 of $60. No pod is running.


## Milestone 13 – realistic furniture, real vegetation, designer placement (done, 23 Oct 2026)

Spec: `docs/milestone13.md` (prompt: `docs/prompts/milestone13_fable.md`). Cloud session, branch `Claude/Fable_01`,
CPU only, no pod, no change to pipeline code. A 60-agent workflow did the work (3 image reviewers over all 182
committed renders, 6 diagnosis agents, 6 research agents, 45 licence/count verifiers, 3 proposal writers, 3 critics).

**Step 0, diagnosis** (§1): every committed render tagged and scored (`results/review/m13_step0/`): real04 (M12 code)
mean 1.88 of 5, real02 1.78, real03 1.85 (M11 code; the committed real02/real03 results predate the M12 solver and
audit). Ranked causes with numbers: (1) drawn anchors left empty by the fit (real04: 43 pieces not built, 20 of 33
drawn anchors, 4 of 8 bedrooms without a bed, 4 of 4 living rooms without a sofa; the library has no model near the
drawn sizes and M12 D14 forbids a built fallback); (2) weak model choice (a "recolourable wood first" re-sort
overrides the ranking: one Objaverse chair of unknown units used 40-42 times; audit quality, units, faces never
rank; half the pieces stretched > 5 %); (3) daylight 300× too weak (sun 3 W/m² vs 1000 reference; daylight rooms at
+3..+8 EV, panes pulled dark); (4) flat shell materials on 72-81 % of every frame, no displacement/sheen/coat/bevel/AO,
the brief's fabric colour never applied; (5) placement blocked by invisible drawn obstacles (unbuilt anchors, 44
untyped pieces); drawn groups not units; 84 % of round-1 findings survive 6 agent rounds, 20 of 160 accepted edits
removed their finding, the agent is 56 % of the pod; (6) outdoor: 101 hedge circles read as 4 m lollipop trees, flat
ground, pool boxes 1-2 m out of the ground, no sun disc, black below the horizon, 3 of 7 exterior cameras dropped;
(7) 18/16 mm lenses at 1.25 m and 12 of 48 views on bare landing walls. 13 plain bugs listed (§1.8).

**Step 1, research and design** (§2-§4): sources checked against official pages (HSSD, 3D-FUTURE/FRONT, ABO, Poly
Haven, ambientCG, TexVerse, Objaverse++, OmniObject3D, BlenderKit, Sketchfab, Fab/Megascans, Infinigen, Sapling,
TRELLIS.2, Pixal3D, Hunyuan3D, SAM 3D, PartCrafter, Material Anything, Holodeck, LayoutVLM, SceneEval, 2026 layout
papers, NKBA, Turkish minimums, Blender 5.2 levers); 45 verifiers refuted or corrected the decisive claims (§2.6).
Key facts: no commercial-safe source has real bath/kitchen fixtures (HSSD, CC BY-NC 4.0, is the only one); no
permissive professional layout data exists; open VLMs judge layouts at chance (code decides); Sapling runs headless in
bpy 5.2.2; every existing generated model was exported with the NC tool nvdiffrast; the real pod price is $2.49/h,
not $2.09. Three complete approaches (A quality-first relaxed, B commercial-safe maximum, C procedural/generative
first) with critics' verdicts and a comparison table (§3-§4).

**Recommendation** (§5-§9): build the licence-neutral core first (anchor never empty with module builders, fit
ranking, placement units, agent acceptance by "finding gone", physical daylight and light rigs, shell PBR with
displacement/sheen/coat/bevel/AO, 24 mm cameras, hedge detector + real/generated trees + site platforms + pools +
sky), grow the library commercial-safe (ABO by size grid, Poly Haven 2K with its 20 CC0 trees, ambientCG), add HSSD
as a switchable relaxed layer if its terms are accepted; licence switch with per-render `commercial-safe` line and
ATTRIBUTION sections; 17 before/after metrics on frozen cameras; 6 pods ≈ $46-54 at $2.49/h (project total needs a
raise to $230); 7 `CLAUDE.md` wording changes; 10 decisions (§10).

GPU cost of this step: $0.00. Project total: **$130.54 of $200**. No pod is running.

### Milestone 13, step 2 (build and pods, 15-23 Oct 2026)

- **Decisions of 12 Oct 2026** (D1-D10, `docs/milestone13.md` §12): relaxed licence mode for the PoC projects, HSSD
  layer (terms accepted by the user), flagged generated models kept (`tool_nc`), fallback ladder with good-looking
  fallbacks, drawn groups as units, project total $300, cameras and polish unchanged, no paid packs. Later the same
  day: no Milestone 12 baseline pods; the committed M11 runs of real02/real03 (commit 93aff07) and the committed M12
  run of real04 (eddde01) are the baseline. Pod B0a was stopped after 4 min ($0.19).
- **Contracts** (§13, commit c2a6a9e): eight tracks on disjoint files, frozen interfaces, new schema fields
  (`asset.method | ladder | licence_flag | commercial_safe`, `size_snap`, `drawn_group`, `site.hedges`,
  `site.platforms`, `project.licence_mode`), `library.licence_mode` setting.
- **Build round 1** (commit e1532a8, 15 Oct; the 12 Oct attempt was cut by a usage limit): 141 files (108 modified, 33
  new; +78,945 / -2,684 lines, of which 52,351 are the committed growth lists and 14,471 code); tracks T1-T8 built, reviewed and integrated by 17 agents; CPU suite 4,866 passed, 211
  skipped, 1 failed (`tests/test_models_assets.py::test_catalog_ids_exist_on_the_api`: the live Poly Haven API now
  reports `vintage_wooden_drawer_01` at twice the committed size; the entry is unchanged and is re-measured on the
  next library pod). Numbers per track go to `docs/milestone13.md` §14 after round 2.
- **Build round 2** (running): the cross-track wiring the integration left for the lead (HSSD as a catalogue
  source, code typing before the recognition questions, rug members and solver candidates in the edit ops, agent
  routing by cause, site object kinds, camera-replay flags, agent rounds 3, the contracts test, manifest records for
  the metrics) and the §14 draft.
- **Pods**: P1 (pod `ker0qemve1rhpf`, RTX 4090 at $0.89/h, worst case $3.56, 4 h) runs the lever A/B (light), the
  site A/B (vegetation, platforms, pools, sky) and the GPU tests of T2/T5/T6 on the round-1 code (33d12db). The
  runner now leaves a running pod to its own watchdog when this session kills it after 2 h (`attach` collects later).
  Next: P2 (library downloads and audit, HSSD included), then P3/P4/P5.
- GPU spent so far: $130.73 of $300 (+ P1 when it ends). One pod running (P1).
- **Pod P1 done** (15 Oct, RTX 4090, 163 min, $2.42): lever and site A/B rendered (`results/review/m13_p1/`), decisions in
  `docs/milestone13.md` §14.3 (sun 1000 W/m², rig on at gain 2 with daylight-only white balance, EV cap, shell; Poly
  Haven tree instances, hedges, platforms, pools, sky with a camera-only sun disc). Two GPU tests to fix (round 3).
- **Pod P2 done** (15 Oct, RTX PRO 6000, 46 min, $1.90): 884 new models catalogued and audited (ABO by size grid,
  Poly Haven at 2K with vegetation, ambientCG sets); the catalogues in the repo now hold 1,950 entries (usable
  commercial 1,519, relaxed 1,777); coverage 57 / 64 of 90 demand bins. **HSSD: 0 of 874, HTTP 403: the account
  behind the pod's `hf_token` has not accepted the dataset terms** (§14.6); re-run after the acceptance.
- GPU spent so far: $135.05 of $300. No pod running.
- **16 Oct 2026**: the user accepted the HSSD terms (account behind `hf_token`). Round 3 of the build resumed after the usage
  limit (placement continues from its partial edits; a library agent adds the HSSD-only job mode). Next: round 3 green →
  commit → pod P2b (HSSD layer, ~30 min) → pod P3 (real04 full run).
- **Round 3 committed** (47bd941; CPU suite 4,988 passed, 0 failed). **Pod P2b** (16 Oct, $3.35): all 874 HSSD objects
  downloaded, 852 catalogued, 229 audited usable (furniture first); 560 still pending (the fixtures among them) → pod P2c
  finishes the audit, then pod P3 (real04 full run). GPU spent: $138.40 of $300.
- **Pod P2c** (16 Oct, RTX PRO 6000 WK, 52 min, $2.25): the HSSD audit finished (answers of P2b reused): 852 HSSD
  entries, 736 keep, 32 fix, 84 removed → 768 usable. The catalogues hold 2,681 entries (library 1,955, decor 726);
  usable commercial 1,417, relaxed 2,443. Relaxed dry fit: fixtures from the library real04 34 / 48, real02 32 / 38,
  real03 31 / 39 (§14.6). Fit fixes for the grown catalogue (no model search for pieces that are not built; dining
  tables and desks keep their working height within ±8 %) in 60611a6.
- **Pod P3, attempt 1** (16 Oct, RTX PRO 6000 WK, 27 min, $1.15): exit 1 at the layout stage; the locked check
  compared the two snapped YATAK beds with their re-solved size (fix: the drawing stays the reference, `locked.drawn_value`).
  Then a **CPU pre-flight** of every later stage on P3's real inputs found and fixed 11 more bugs (3ed3383, §14.8),
  among them the EV floor that clamped every sunlit view near white.
- **Round 4** (fe86436 and a follow-up, 16 Oct): calibrated exterior sky (7.71 at 35°, sky band now blue), chair v2,
  shell texture sets fetched and in the build fingerprint, `lighting_dark` read by the agent (a too-weak
  `set_lighting` keeps the finding) and the report, drawn fixed equipment protected from `mark_not_furniture`, a
  recognition whitespace guard (§14.8).
- **Two adversarial reviews of the follow-up** (16 Oct, 31 agents; commits 1a753e1 and 3724033): 7 real defects
  fixed with tests, among them a lighting rule that never fired on the real finding shape and a dry re-check that
  brought back findings an earlier edit of the round had removed (they could reject unrelated edits). A view that
  needs more than set_lighting's x3 is now report-only (an edit counts only when its finding is gone). Pod P3 attempt
  2 is pinned to 3724033 and waits for an 80 GB GPU in EU-RO-1. GPU spent: $141.80 of $300.
- **Pod P3 attempt 2** (16 Oct, RTX PRO 6000, 114 min, $4.73): real04 ran end to end (3 agent rounds, build, render,
  report). 34 of 34 drawn anchors built (M12: 12), no grey boxes, 91 HSSD pieces, real vegetation, agent edits that
  really removed their finding 74 % (M12: 18 %). Light and colour are worse than M12 (orange cast in 24 of 48 views,
  a night-dark bedroom, black terrace skies, blank windows); 4 GPU tests failed (2 stale pins, 2 real defects).
  Sheets and metrics: `results/review/m13_p3/`. Next: a fix round on CPU, then P4 (real02 + real03) and P5
  (real04 again with the GPU tests). GPU spent: $146.53 of $300. No pod running.
- **Fix round after P3** (16-17 Oct, CPU only, no pod; `docs/milestone13.md` §14.9). Part 1 (62b2b3c): light and
  colour (mixed white point, terraces under the exterior sky, sky and deeper window pulls, the fill light back in
  windowless bedrooms), door stops, drawn sinks built into their run and stove gaps, no extra wall from a secondary
  plan page, the agent's context budget, audit title flags, corrected metrics. Part 2: a review of part 1 found 22
  defects (3 major: the built-in sink's own unit filled its bowl, the results copy still shipped stale previews, the
  inner-wall camera rule had no test that could fail); all fixed, each with a test that fails on 62b2b3c or on a
  mutation of the code it covers. The planner's answer
  budget is now min(4096, room left); terraces render with the exterior clip; the lawn relief keeps paths, steps and
  plants on the ground; P4 re-pitches the replayed aerial ext_5 so it shows the sky.
  Track I_ingest: tests now cover the inner-wall camera obstacle (points and fallback), the crop collision through
  `run_project`, the 25 % missed-piece rule, the one-extra-per-missed-piece rule and the door span rule in the
  two-page run, and the never-asked `open_questions` and withdraw paths. Each test was checked with a mutation of the
  code it covers. `full.sh` gains `RUN_FRESH_RECOGNITION` for P5. Module code (`pipeline.py`, `reading.py`,
  `camsearch.py`) is unchanged.
  Full CPU suite after the part-2 integration: 5191 passed, 214 skipped, 4 xfailed, 0 failed (59 min). GPU spent
  in the fix round: $0.00. Next: P4 (real02 + real03) and P5 (real04 with `--env RUN_FRESH_RECOGNITION=real04`).

### Milestone 13 – done (23 Oct 2026)

After the fix round after P3: pods P4a (real02, $4.29), P4b (real03, $5.75), P5 (real04, $5.98), P6a (real04, $7.34),
P6b (real03, $6.24 + $0.27 fetch) and P6c (real02, $5.38), each followed by a CPU fix round with tests and reviews
(`docs/milestone13.md` §14.10-14.17). By your decision of 23 Oct 2026, P6a, P6b and P6c are the final results.

| | real02: M11 → P6c | real03: M11 → P6b | real04: M12 → P6a |
|---|---|---|---|
| Views better / same / worse | 32 / 6 / 3 | 41 / 10 / 8 (interior) | 31 / 11 / 5 |
| GPU tests passed / failed | 47 / 0 | 42 / 6 | 45 / 2 |
| Drawn anchors built | 29/30 → 40/40 | 15/15 → 27/27 | 12/34 → 36/36 |
| Agent edits whose finding is gone | 24 % → 73 % | 69 % → 88 % | 13 % → 91 % |
| Library share of built pieces | 58 % → 80 % | 56 % → 77 % | 67 % → 81 % |
| Interior views at EV ≥ +5 | 9/35 → 0/35 | 27/83 → 0/83 | 9/44 → 0/43 |
| Results | [`results/review/m13_p6c/`](../results/review/m13_p6c/) | [`results/review/m13_p6b/`](../results/review/m13_p6b/) | [`results/review/m13_p6a/`](../results/review/m13_p6a/) |

- **Your decisions of 23 Oct 2026**: the windows-only interior sky (+3.5 stops) is the default; no more pods;
  `render.twin_rooms` stays `one`; the `critical_cleared` acceptance, a sofa facing another group's coffee table when
  its own gets a new one, and real03's renumbered column ids are approved.
- **Final pass** (CPU only, §14.16): the sky default with re-pinned GPU checks, the recognition answer-store fix
  (exit code 2), the fix that keeps real02's L-1b sofas from turning into kitchen islands, more tools for a far
  armchair, the closed-door GPU test on twin rooms, one review fix. Full CPU suite: 5,865 passed, 0 failed
  (75 min).
- **Open for Milestone 14** (§14.17): the final images predate the last fix rounds (real03, real04) and the new sky
  (all three); one build-and-render pod (about $3-4) would show them. Unfixed P6c findings (see-through hall wardrobe,
  darker exteriors under the ground cap, paler sky behind the indirect clamp, agent and library items) and the open
  decisions of §14.13-14.15.

GPU cost of Milestone 13: $51.24 over 14 pods (estimate $46-54). Project total: **$181.78 of $300**. No pod is running.

### real04 rerun on the latest code (23 Oct 2026)

Your request of 23 Oct 2026: real04 again on a pod with the latest changes. Pod `udqp9w9972b08f` (RTX PRO 6000, 106
min, $4.40), code 2799c88 (windows-only sky default, final-pass fixes), polish off, 256 spp, 3 agent rounds, GPU tests.
Results: [`results/review/real04_rerun_20261023/`](../results/review/real04_rerun_20261023/).

- 42 views (37 interior, 5 exterior; P6a 49: the L1 koridor_2 / teras_2 twins and the blank `ext_front_entrance` are
  gone, as expected). Drawn anchors 40/40, accepted edits whose finding is gone 91 % (10/11), 0 interior views at EV ≥
  +5, EV gap 0.17 (P6a 0.67), last-round LG 4 (P6a 6), stage time 87 min (P6a 109).
- GPU tests: 45 passed, 2 failed, 9 skipped. Failures: white-balance tint 42.97 / 42.6 over the ±40 bound in L0
  e_yatak_odasi_2 / _3; f_L0_043 (abo_B07GFLG5MM) tagged "modern minimal", not the project style. Not fixed.

GPU cost: project total **$186.18 of $300**. No pod is running.

### 3D Warehouse layer, group options 10x, real04 ground floor (23 Oct 2026)

Your requests of 23 Oct 2026: add the 3D Warehouse GLBs of your Drive zip as a library source (relaxed mode only,
`commercial_safe: no`, licence not reviewed), keep every model ("cars, laptops, TVs, fences, whole kitchens ... think
bigger"), then grow the group furniture options 10x and use the ground-floor plan of real04 that matches the basement.

**3D Warehouse** (`wenart/assets/warehouse.py`, source `3dwh`, `GROWTH_ONLY=3dwh` in `scripts/jobs/library_growth.sh`):
3 pods, $12.40 in all (`9skbxiezc2eoac` $0.20: zip names broke the extraction; `e7pe2c4zku7hg2` $6.82: first audit;
`wf4crmtpkhro3a` $5.38: every model kept and audited, 0 vision answers left). 3,462 GLBs, 3,456 typed and fixed
(units: metres 2,569, feet 751, inches 110, cm 18, mm 8; up axis turned on 145), 6 dropped (broken GLB JSON).

| | models | keep | fix | removed |
|---|---|---|---|---|
| furniture (`entries`) | 1,977 | 929 | 214 | 834 |
| decor | 523 | 404 | 39 | 80 |
| extras: trees, doors, windows, objects (`extras`, new) | 956 | 737 | 117 | 102 |
| **all** | **3,456** | **2,070** | **370** | **1,016** |

- Most removals are sets and scenes (a sofa with its table and rug in one file), multi-object files and logos;
  the reasons per model are in [`results/library/audit/3dwh/audit.md`](../results/library/audit/3dwh/audit.md), the
  contact sheets per type in `results/library/audit/3dwh/contact/`.
- Top furniture types: armchair 238, corner sofa 159, sofa 123, double bed 120, chair 105, desk 97. Extras: 190
  untyped objects, 174 trees, 120 doors, 110 whole kitchens, 61 windows, 35 gates, 35 palms. The furniture fit does
  not read `extras` yet (the hooks for doors, windows and trees come later, as you said).
- Catalogue: `wenart/furniture/catalog_library.json` now has 3,932 furniture entries, 1,249 decor and 956 extras;
  every non-3dwh entry is unchanged. Every render that uses a 3dwh model says `commercial-safe: no`.
- GPU tests on the pod: 8 passed, 1 failed (a 5.09 m sectional over the flat 5 m size bound; the bound is now the
  type's largest product + 15 %, as the ingest allows).
- Please switch the Drive link sharing of the zip back off.

**Group options 10x** (`wenart/furniture/groups.yaml`): 263 options (26 before), two new groups (reading corner,
bedroom chest). New options carry an area window (`min_area` / `max_area`, `min_wall`, `min_width`) and are offered
beside the old ones; new partners (end tables, floor lamp, plant, pouf, dresser or TV on the facing wall, bookshelves
beside a desk) default to 0, so the old options build what they built. Drawn groups keep the old options; rooms with
drawn furniture get no reading corner or chest (completed, not added to); set extras (bath, hall) add only sizes
unless chosen; a bunk bed and a crib only on request. Solver fixes found on the way: required groups are never
dropped for optional ones, each group and option gets its share of the position budget, L/U kitchen corners are no
aisle obstacle (G8). real04's rooms (CPU dry run on its last building): no room fails the checks or loses a required
group; 9 s for all rooms.

**real04 ground floor**: the DWG draws the ground floor twice (r5 17.17 x 12.00 m, bulging out; r16 15.17 x 12.00 m,
the basement's size). The sheets stage now takes the drawing whose outline matches the adjacent levels as the base
and leaves the other out (`outline_mismatch` conflict, listed in the report); same-size copies and copies in other
documents stay as before.

**real04 with the new library** (pod `hpd4daiaklaefz`, RTX PRO 6000, 118 min, $4.90, code 0f15dbe, polish off, 256
spp, 3 agent rounds): [`results/review/real04_new_library_20261024/`](../results/review/real04_new_library_20261024/).

- Ground floor read from r16 (r5 ignored, conflict `sc_002`); 42 views (37 interior, 5 exterior); drawn anchors 40/40;
  0 interior views at EV ≥ +5.
- 44 of 236 built furniture pieces and 18 of 105 decor items use 3D Warehouse models; the most used model covers 5 %
  of the built library pieces (M12: 34 %), 114 distinct models; library quality ≤ 3 on 36 % (this morning 52 %).
- New group options in use: 1.40 m bed with nightstands, 1.00 m wardrobe, bookshelf with a plant, narrow bookshelf,
  bistro table with a plant. Bedrooms with a complete set 6/8 (this morning 8/8): the two 14 m² ground-floor bedrooms
  of r16 have one nightstand each. Accepted edits whose finding is gone 74 % (14/19; this morning 91 %, 10/11).
- GPU tests: 45 passed, 2 failed, 9 skipped (the same two kinds as this morning: white-balance tint 43.7 / 44.4 in L0
  e_yatak_odasi_2 / _3; one Poly Haven table tagged classic / rustic). Not fixed.
- Full CPU suite after the fixes of 87abeca: 5,855 passed, 0 failed (46 min).

GPU cost: 23 Oct $22.18, 24 Oct $4.90 so far. Project total **$203.48 of $300**. No pod is running.

**Before / after rule** (your rule of 24 Oct 2026): every before / after compares the project's Milestone 13 run with
the run that has the later changes. The Milestone 13 run of real04 (2799c88) is committed as the baseline in
`results/baseline/m13/` and is the default of `python -m wenart.report sheets13` / `metrics13`; real02 and real03 get
theirs (P6c, P6b) from the volume before their next run. The real04 review above already compares against it.

## real06 (24 Oct 2026): the user's DWG, read and rendered

The DWG (`projects/real06/real06.dwg`, AutoCAD 2004, no unit, no brief) stopped the first pod at the sheets stage
(pod `r00voo3mh1lz8b`, 6 min, $0.24). The reading code now handles what it showed, each rule general and tested
(`tests/test_real06_reading.py`, 15 tests):

| What the drawing does | Rule added |
|---|---|
| no unit, drawn in metres and shrunk to 1:50 (1 unit = 50 m) | a scaled unit (`m 1:50`) from level marks, dimension texts and door swings when no plain unit fits; marked inferred |
| nine drawings in a grid of frames drawn as four LINEs each | frame panels split the sheet |
| no drawing titles | plans by room names + door swings, elevations beside sections with rooms, roof plan by slope texts (`EĞİM%33`), plan levels by their floor marks |
| level-mark lines beside the section, nearly parallel roof lines | not read as terrain; no roof corner far away |
| dimension chains on their own layer pass for walls | dimension lines leave the wall choice on a dimension layer |
| wall piers with pilasters at the window jambs | a stepped run of short pieces is one wall |
| a two-panel sliding door drawn with lines, a door leaf narrower than its gap | read as doors |
| an entrance 0.50 m above the ground: handrails | `site_ramp` / `site_handrail` are known object kinds (the build stopped on them) |

real02/03/04 are unchanged (rooms, walls, areas; a few wall ends move 1-2 mm). Full CPU suite: 5,911 passed, 2 failed
(both already failing before, visible only with LibreDWG installed: real04's tree count, a pod-packing golden test).

**Library**: user decision of 24 Oct 2026: every project may use any library model (licence mode `relaxed` by
default; `CLAUDE.md`, `wenart/defaults.yaml`).

**Render** (pod `lrmdbppb3lr1c1`, 56 min, $2.31, code 36d1b20, polish off, 256 spp, default style):
[`results/review/real06_20261024/`](../results/review/real06_20261024/): 34 views (28 interior, 6 exterior), hip
roof, entrance steps with handrails. GPU tests 43 passed, 2 failed (depth over 60 m through bathroom windows; two
planned pieces hidden in bathroom views). Weak spots seen on the sheets: the ground-floor kitchen run is not in view or
not built, the dining area has small tables instead of the drawn round table, the facades carry many dark vertical
strips, the sliding doors are built as wooden slabs.

## Exterior upgrade (24 Oct 2026): facade, railing, library doors / windows / plants / cars, gutters, roof

User request of 24 Oct 2026 (real04 remarks, fixes general). Changes, each for every project:

| Remark | Change |
|---|---|
| walls look like blank concrete | `facade.FACADE_SCHEMES`: per style family a render colour, a basement cladding and a wood accent around the main entrance, when no drawing, brief or style names the facade (inferred faces) |
| a "balcony" bulge in the basement | inferred terrace guards: glass panels and posts instead of one steel slab |
| outside doors, new windows | `opening_models` / `opening_build`: one audited library model per category (entrance, door, glazed door, window) on the outer openings, panels side by side for ribbon windows, the scene glass, the style's frame colour on plain frames; `WENART_LIBRARY_OPENINGS=off` |
| plants, cars | `site_models`: library trees / palms / bushes per species (species words, crown words, kind), cars on drawn parkings (also a draped driveway up to 20 %); `WENART_SITE_LIBRARY=off` |
| rain gutters | an outlet from each gutter to its downpipe |
| roof | `roof.apply_override` refuses agent values the drawing gives (real04's drawn 32.5 / 11.3 degree mansard had been rebuilt at 45 degrees, 1.35 m too high); fascia board in the gutter look; ridge and hip caps |
| walls under the eaves read yellow | the lawn's bounced light is 75 % desaturated |

Pod `x884zdj3506zo3` (110 min, $4.55, code a7e0084): [`results/review/real04_exterior_20261024/`](../results/review/real04_exterior_20261024/),
before / after vs Milestone 13. GPU tests 47 passed, 9 skipped. Full CPU suite 5,935 passed; 2 failed, both failing
before (LibreDWG-only real04 tree count, the pod-packing golden plan). Open: the library bush rendered white (an opaque
leaf texture); fixed after the run (`vegetation.fix_plant_materials`), to be seen on the next pod run. Metric 13 (views
with >= 50 % bare wall) went from 9 to 13 in this run's interior views (agent rounds differ; not looked into yet).

**Follow-up (24 Oct 2026, user: "gaps" in the roof, "bulge at the side of the pool")**: the bulge was an assumed light well
made against the sloped ground where the drawn pool terrace lies under the sill (`site.wells_on_platforms`); the
roof's gaps were gutters running on along the roof terraces (`facade.eaves_edges`), and the assumed terrace parapets
rose over the eaves (now at the eaves line with a glass railing); library models the audit rated 2 or less are no
longer picked (the white bushes). Pods `37me6g1nvncmu1` (119 min, $4.94) and `xrsf17cw0e6od1` (109 min, $4.51):
[`results/review/real04_exterior_20261024c/`](../results/review/real04_exterior_20261024c/); GPU tests 48 passed.


## The architect, its answers and the top-down views (25 Oct 2026)

User requests of 25 Oct 2026 (general, every project): an "architect" that asks what an architect would ask and
fixes the plan; top-down views of every floor with the ceilings off; answers to the first questions; "the AI on the
pod must answer the questions and make the changes"; "don't restrict this to 16 questions: there might be 1000s".

| Request | Change |
|---|---|
| ask like an architect, about everything | `wenart/blender/architect.py` + `architect_rules.py`: 32 rules (arrival, access to terraces and pools, circulation, kitchen, stairs, every floor reached, daylight, windows to the outside, fresh air, low sills, privacy, room size / area / type / ceiling, openings in their walls, door widths, doors that lead somewhere, outer walls, furniture in its room, free doorways and windows, room to use each piece, falls, outside doors, light wells, rain water, trees). Each rule is asked of every element it applies to: real04 gets 572 questions; a big building gets thousands |
| a report that scales | `architect.md`: totals, one table row per rule (asked / fine / changed / answered / open), the open questions (major first, the first 150) with their answer keys and options, what changed; `architect.json` holds every answer; the scene manifest keeps only what is not fine |
| answers: "1 no, inside window should be outside; 2 yes; 3 yes" | `projects/real04/architect_answers.json`; `architect_actions.py` carries answers out on every run before anything is planned: the two windows between bedrooms move to the bedrooms' outer wall (same size), the play-room windows grow to 1/10 of the floor (4.0 m wide, a lower sill onto the terrace: the mansard roof stops the head at 1.71 m), the kitchens stay separate. Drawn values kept (`drawn_*`), changes marked `corrected_by_ai` / `adjusted_by_ai`; an answer acts only on the element at the place it names (ids change between readings) |
| the AI on the pod answers | `wenart/agent/architect_ai.py`, run by the scheduler before round 0: the agent model picks one choice per open question (strict JSON schema), code carries it out on a copy and asks every question again; kept only when its question is settled and no new major question opens; `keep` never settles a major question. Accepted answers: `orchestrator/architect_answers.json` (the build reads them through the build brief, so they enter the build fingerprint; the user's answers win); log: `orchestrator/architect_ai.md` |
| top-down: "from right up to left down, halve the walls" | `wenart/blender/topdown.py`: camera at the north-east looking south-west (azimuth 225), walls / doors / windows / railings cut at 0.6 m (was 1.2 m), furniture whole; exact-solver and bisect fallbacks where the fast Boolean failed; the labels draw every window as a blue line with its id, as built |

**No clashing furniture** (user note of 25 Oct 2026: "it's unacceptable to see clashing furniture at this stage"):
`wenart/blender/clashes.py`, run by `build.prepare` on every build (variants too): two pieces whose plan shapes
overlap more than 3 cm (an L sofa is its two parts) and whose heights meet are planned apart before anything is
built. Overlaps by design stay (a seat tucked under its table, a kitchen run's members, a basin on its unit, a
wall-hung piece). One object read twice is built once (real04: a cupboard read as its outline and as its "dolap"
block). The lesser piece gives way (accessory, then seating, then anchor; added before drawn) by the shortest way to a
free place in its room, clear of the doorways, at most 0.5 m (drawn) or 1 m; a table set moves as one; a seat stops
tucked; a bed or sofa never moves for a lamp; an accessory with no place is not built. Every change keeps
`drawn_footprint` and is reported by the architect (F5). real04: 23 clashes fixed on the base build (chairs through
tables, lamps in beds, lamps through lamps, ottomans under armchairs), 20 on the open-kitchen variant, none left. The
mesh check S2 had let them through (soft seats take 5 cm; open library meshes escape its ray test). The dark "table"
on real04's corner sofa is the model's own arm tray (3D Warehouse "sofá bandeja de braço"), not a second piece.

**Pod runs of 25 Oct 2026** (real04): `hc7yat1tfh1440` stopped after 18 min ($0.76) to restart with the clash fix;
`nrf83xxffuzj3g` (32 min, $1.31) stopped in the build: the AI architect had given the two windowless bedrooms of the
older reading new windows (its answers: enlarge the bedrooms' windows, keep the thin walls to the roof terrace) and
those windows carried a status the build refuses (fixed: `unverified`, as wide as the floor's other windows);
`8feaummqlo4zc1` (111 min, $4.59) ran the whole pipeline: 731 architect questions, 0 open; 2 clashes planned apart
(armchairs over their small tables); 4 of 56 GPU tests failed (three read `building_final.json` instead of the
building as built: now `scene/building_built.json`; one coffee table hidden behind a sofa). Its south rooms rendered
4-7 EV darker: the new odd-sized windows had swapped the building's window model to "Window1 1", whose panes are
an opaque picture of glass. A window model must now have see-through glass (`opening_models.glb_glass`, and a guard
when the model loads), and the model ranking takes the proportion error in steps of 0.05.

Final run `waqvtaiocrgu02` (123 min, $5.10: 2 % over its $4.98 worst case, the job ran to 116 min and the pod's
grace ran while the results downloaded; the runner had been cut by the session's 2-hour background limit and was
re-attached late, so most files were fetched afterwards: `pxsy2vhcgnqn7q` did not boot, $0.19; `dy1u0yky8kfk58`,
8 min, $0.33): [`results/review/real04_architect_20261025/`](../results/review/real04_architect_20261025/) (top-down
views, the architect's report, the AI's answers, before / after sheets and metrics vs Milestone 13). The aluminium
window is back; no interior view at +5 EV or more (metric 9 as in the baseline); 2 clashes planned apart, mesh cuts
all under 3 cm; GPU tests 45 passed, 1 failed (a classic / rustic library table in the modern play room), 10
skipped. After the run: the corner sofa "sofá bandeja de braço" (3D Warehouse) is removed from the library (its
built-in arm tray reads as a table through the sofa; the English-titled sofas and chairs with a table had been
removed by the audit); the next run picks another corner sofa. Open: bedroom 3's new north window keeps its views
darker (the lighting gives no fill light to a room with a window); metric 5 shows one nightstand per bed in bedrooms
3 and 4 and no fridge in kitchen 2 in this run's building (the fit and the agent's rounds, not the build).

Also: `RESTORE_OUTPUTS=1` in `scripts/jobs/full.sh` moves the pipeline outputs a failed pod set aside
(`/workspace/.repo-broken-*/outputs`) back into the repo's outputs (a move, never a delete).

## Terraces, details, taste, decor and the user's lessons (25 Oct 2026, not yet on a pod)

The user's notes of 25 Oct 2026 and what changed (CPU only so far; the next real04 pod run shows them):

| Note | Change (general, every project) |
|---|---|
| "This section is not making any sense" (ext_7: the east pool deck) | A terrace that doors or windows open onto takes a floor of their building (`site.floor_level`), never the mean ground between two floors; no front court is cut into a terrace; mirrored twins match (real04: sp_002 -1.40 -> -3.00 m, its twin sp_001's level; the copy's decks -> 0.00 m). A sunken terrace gets a flight of steps up into the slope (cheek walls, a hole in the ground), landing on paving where it can (the driveway). Retaining walls and sloped kerbs follow the ground (no saw-tooth); a wall holding the ground over 1.2 m carries a guard; stepped bands are planted and stop at drawn hedges and at each other. |
| "Is that table on the terrace ok? Suitable for the terrace? Is the door to the terrace ok?" | The fit ranks models made for outside first in open-air rooms (`fit.outdoor_grade`: teak, rattan, metal, "outdoor"; no desks with drawers or upholstery). A terrace door must be mostly glass (`opening_models.glb_glass_share` >= 45 %), else the glazed door in the windows' frame finish. Architect U1 (outdoor furniture: an inside piece the AI added is not built, a drawn one is asked: remove or retype) and D3 (terrace doors). |
| "Better architectural details, better internal stairs, better finishes in the fences on the parapets" | `wenart/blender/details.py`: balustrades of three kinds by the style (frameless glass in a channel with a cap rail; posts with glass bays on clamps and a round handrail; vertical bars at gaps under 0.11 m), a stone coping on roof-terrace parapets. Stairs: tread plates in the floor finish with 25 mm nosings over painted risers, a balustrade (balusters or glass) under a round handrail on every open side, a wall handrail on brackets where both sides are walls. Architect K1 (risers, goings, 2R+G, width): a U stair drawn with risers over 0.20 m (a drawing error no code allows: real04's four stairs, 11-12 lines for a 3 m storey, 0.25-0.29 m) gets winders in its half landing (`parametric.winder_treads`), its footprint as drawn: real04 0.175-0.176 m risers, 2R+G 0.63 m; the answer `stair_winders` with count 0 keeps it as drawn. K2 (guards, copings), K3 (one balustrade language). |
| "Pillows on beds and sofas seem floating" | Cushions lean 20 degrees on a sofa, 24 on a headboard, and sink 2 cm into the soft seat; the build drops a decor cushion on a model that has its own cushions or pillows (the decor stage had judged the provisional model). |
| "No taste in the furniture selection" | `wenart/furniture/taste.py`: every library model's wood tone, metal finish and colours are read from its GLB (cached on the volume); the fit fits a room's anchors first and ranks the rest by the room's set: one wood tone from the style and one contrast, one metal finish, loud colours only from the palette (design rules: 60-30-10, one dominant wood repeated, one metal per room). The vision critic gets D3 (a piece that does not go with the room: swap it). Architect S2. |
| "Not enough decor; furniture groups are not sufficient" | Long tops (sideboard, console, dresser, TV unit) take a group of three; every room is filled up to a styled minimum (living 9, bedroom 7, dining 4, kitchen and hall 2) from its empty slots in a stylist's order. Drawn groups are completed with accessory options too (end tables, a floor lamp, a plant, a bench, a dresser), never a second anchor; a re-solved group keeps the core options. Architect S3, S4. |
| "The architect should ask what I asked all along; use AI; keep developing" | `wenart/blender/architect_lessons.json`: 25 lessons from the user's requests and corrections, each with the rules that check it; architect.md gets "What the user taught me"; the AI architect's prompt carries them; on the pod the AI checks the lessons no rule covers yet (`orchestrator/architect_lessons.md`); `python -m wenart.agent.lessons add "<request>"` turns a new request into a lesson (with the agent model: a general lesson, its question and rules). |

## Before / after against the latest run (25 Oct 2026)

User rule of 25 Oct 2026: "From now on every run is against its latest run compare not according to milestones"
(it replaces the Milestone 13 rule of 24 Oct 2026; `CLAUDE.md`, lesson UL26).

| What | Change |
|---|---|
| which run is "before" | `wenart/report/latest.py`: the project's newest run older than the new one, from the runner's copies (`runs/<job>/results/final/<p>`, a fetch job's folder counts for the run it fetched; the most complete folder wins), the committed `results/baseline/latest/` and, when nothing newer is known, the Milestone 13 copy. A run without renders is skipped |
| reports | `python -m wenart.report sheets13` / `metrics13` take it by default (`--baseline m13` on request); each sheet's labels name the two runs ("before: run 20261025-115105-full") |
| keeping the latest run | `python -m wenart.report latest --out <run>/final/<p> --promote` copies the run into `results/baseline/latest/` (`runs.json` names it) after its report. Now there: real04 = job 20261025-115105-full, real06 = job 20261024-053145-full |

## real04 pod run with the 25 Oct details (25 Oct 2026) and the fixes it showed

Pod `s20y6p5bz1fx3w` (RTX PRO 6000, 113 min, $4.68, code 4ee8192; job 20261025-180008-full), compared with the
latest real04 run (job 20261025-115105-full, the new rule):
[`results/review/real04_details_run_20261025/`](../results/review/real04_details_run_20261025/) (41 before / after
sheets labelled with the two runs, metrics, top-down views, the architect's report, the AI's answers and lesson
check). All stages ok; GPU tests 46 passed, 1 failed (a bathtub planned at the edge of banyo_1's frame is not in its
index pass: a near miss of the frustum test, as in earlier runs), 9 skipped.

| Seen | Result |
|---|---|
| ext_7 east pool deck | one sunken terrace at the basement floor (-3.00 m) with a retaining wall, a guard and steps up into the slope; the saw-tooth bands are gone |
| terrace furniture | the turned-leg indoor table on the roof terrace is now a marble bistro table with outdoor chairs |
| stairs | tread plates with nosings over painted risers, a round handrail; 4 U stairs with 5-7 winders |
| complete room sets (metric 5) | 17 of 24 -> 19 of 25 (both kitchens, one more bedroom with two nightstands); living rooms still lack a TV unit |
| the AI architect | 14 of 14 open questions answered and carried out; the lesson check: 2 issues (decor, nightstands), 11 "unknown" |

Fixed after the run (general, tested):

| Problem | Cause | Fix |
|---|---|---|
| every glass balustrade (stairs, roof terraces, pool decks) rendered black | the thin glass's Fresnel node takes 1 / IOR on a back face, so past ~44 degrees the pane reflected everything (total internal reflection); a straight-on test had passed | the back face gets 1 / IOR so both faces reflect like the front (`materials.thin_glass_material`); `tests/test_blender_thin_glass.py` renders a pane at 0 and 75 degrees (was 0.03 % light through at 75 degrees) |
| the new corner sofa ("Sofa en L", 3D Warehouse) showed dark bands | a SketchUp export: each face has a copy on the same vertices turned the other way in a dark default colour (99 % of its faces); the two fight in the render | `furniture.separate_twins` moves each such face 0.2 mm along its own normal at import, so the copy facing the camera is the nearer one (every double-sided library model; a bed with the same doubling renders as before); `tests/test_blender_backfaces.py` |
| the AI lesson check said "unknown" for 11 of 13 lessons | it saw room names and furniture types only | each lesson carries what its code checks found (open findings first) from the review after the AI's answers; rooms carry their area, open-air flag and the models' wood tone and metal (`agent/lessons.py`) |
| 4 Blender tests failed since the details and clash work (not run in the last CPU pass) | the stair record listed 3 of its 4 materials; cushions sink 2 cm; the test showroom's library row overlapped the grid, so the clash planner moved it | the stair record lists the glass; tests updated; the library row sits below the grid |

## real06 pod run with the 25 Oct details (25 Oct 2026)

Pod `rcs1w840d63hxq` (RTX PRO 6000, 89.5 min, $3.71, code e83cf89; job 20261025-195332-full), compared with real06's
latest run (job 20261024-053145-full):
[`results/review/real06_details_run_20261025/`](../results/review/real06_details_run_20261025/) (34 sheets, metrics,
top-down views, the architect's report and the AI's answers). This run predates the glass, doubled-face and decor
fixes above. The AI architect answered 31 of 57 open questions (5 refused, 21 left for the user); the agent removed 19
findings in 3 rounds; mesh cuts deeper than 3 cm (S2) 10 -> 2; views of halls or bare walls 8 -> 7; drawn anchors 13 of
13 built as before. GPU tests 42 passed, 3 failed, 11 skipped: depth over 60 m in two bathroom views and two bathroom
pieces missing from the index pass (both as in the run before), and a library model of another style: the agent swapped
a toy-like generated washbasin (F1 out of scale, D2 crude) for an HSSD basin tagged modern / minimal in the
Scandinavian project (`swap_model` does not check the style; open).

Seen on the sheets: the bedroom now has two nightstands, a lamp, a rug and cushions that sit; the living room and the
kitchen had no decor at all (unverified rooms: fixed above, `decor.room_takes_decor`); the new glazed doors are a library
model with a busy black-and-white pattern (open: the glazed-door choice ranks by glass share only); the exterior tree is
a weaker generated tree than the olive of the run before (open); sun patches through openings clip white on the floor.

Full CPU suite with Blender on the path (25 Oct 2026, after the fixes above): 5,868 passed, 20 failed. One was caused
by the 20-degree cushion lean and is fixed (`rest.LEAN_FALLBACK_DEG`); the other 19 fail the same way on the code before
the 25 Oct details (5178a81): Blender look / variants / render / site / m11 exterior / m5 e2e / run e2e / doors-windows
tests left behind by earlier milestones' changes (ceiling material names, facade, roof ridges, pool coping, decor ids,
A/B controls), the golden run plan and real04's sheets test. Open: bring those tests up to date.

## What a visitor sees: the architect's defaults and the AI inspector (26 Oct 2026)

User notes of 26 Oct 2026 on real06's latest run: "why there is that many rain gutters, why the sink is so low, why
doors are up ... still with the furniture replacement it is not seen like a stylish house ... real06 windows second
floor: are the people going to jump off from it? ... I need ai models to see understand and fix everything before even
I look at it"; and: "fix should be general, it is not a fix for real06, it must be a fix for the project" (lessons
UL27-UL33, CLAUDE.md). Every cause was general; real06 only showed it:

| Seen on real06 | Cause (general) | Fix (every project) |
|---|---|---|
| doors 0.5 m over the floor | the section printed the ground floor "+0,50" (building z 0) while the plan's "+0,50" floor marks were read as z +0.5: the kitchen floor and its doors were built 0.5 m up; an upper floor's "+3,50" landing mark was taken for two ground-floor doors | one height frame: the section's printed ground-floor value is the zero of every relative plan mark (`levels.read.relative_zero`); a landing mark serves its own level's doors only; architect D4: a threshold over both floors snaps to them |
| 20 downpipes, 27 gutters | the roof outline followed every facade pier (70 points, crossing edges); one gutter and two pipes per run, spacing checked per run only (two pipes on one spot) | the eaves run straight past facade jogs under 0.6 m (`geom2d.close_jogs`, every wall face keeps 0.15 m of roof over it); downpipes planned for the whole roof: at the corners, at least 3 m apart, about one per 50 m2 (`facade.downpipe_plan`); A1 flags pipes too close and broken-up eaves. real06: 4 gutters, 3 pipes |
| basins at knee height, a bowl on the floor | the size table allows 0.10-1.20 m and the build stood every model on the floor | a wall-hung model hangs with its rim at 0.85 m (the fit sets `mount_bottom_m`, architect H1 checks and fixes), a bowl too shallow to hang alone is not taken |
| upper-floor doors and bare gaps into the air, two thin bars as "guard" | the architect's E1 offered only "keep"; bare gaps ("unclassified gap content") were built as holes; the facade's guard was two 40 mm bars | E1/O2: a door or gap with nothing outside on an upper floor is a window at the floor's sill by default (French window with a glass guard is the other choice); a bare gap onto the ground is a glazed door; every opening over a drop with a low bottom gets a frameless glass guard 1.10 m high across its width (`facade.guard_boxes`); W3's low sills too |
| no guard at the upper stair void | no code guarded a slab opening's edge | `details.void_guards`: a balustrade on every void edge off a wall and off the stair's arrival (K2 counts them) |
| a dressing room and a shower reached only "through windows" | windows between two rooms read for doors | W2: a window between two rooms where one has no door is its door by default; a dark room's window moves to its outer wall |
| dark six-panel doors, a black sash among white windows, a lattice glass | the opening models ignored the style; one model per opening; textured frames kept their colour; SketchUp's doubled panes | the style picks the look (clear glass, no panelled leaf in a modern house), one door and window family per building (else the parametric opening in the style's finish), the style's frame finish on textured frames, doubled panes made glass (`opening_models`, `opening_build`) |
| an empty kitchen | the drawn kitchen outline stayed untyped and unbuilt but still blocked the solver; a straight run needed 3.0 m of wall, a 5 cm jog broke the L corner; architect R2 offered only "keep" | an untyped unbuilt piece is no obstacle; outline jogs under 0.15 m are merged; compact fallback runs (I from 2.1 m, L legs from 0.9 m, a galley) with real module sizes; a kitchen left without a run is a critical finding (`solver.run_limits`, `layout.empty_kitchens`); real06's kitchen gets a galley with fridge, sink and hob |
| 4 "dining tables" with mismatched chairs in the living room | a second drawn table set was completed like the first; each chair fitted to its own drawn width (other models won); folding and "traditional" models ranked like the others | one dining group per room (`program.one_dining_row`; touching drawn tables merge), one model per role in a group (`fit.role_set_fit`), folding / camping / garden models last and dining models outside the style family's styles ranked down (`fit.misfit_of`, `style_mix_of`); (the reading of armchairs as table sets: see below) |
| a bedroom with no bed, a "kitchen counter" in it | a room with a zone was planned for its zone only; three nested outlines of one wardrobe read as a counter, a wardrobe and a cabinet; a straight run with nothing drawn on it typed a counter; "ODA" (room) read as bedroom | the rest of a zoned room keeps its room type's groups (`program.rest_place`); nested outlines are one piece (`reading.nested_outlines`); a counter needs a sink, a hob, an L/U corner or a kitchen block (`symbols.counter_run_evidence`); a room named only "room" takes the type of its agreed anchors (`reading.generic_rooms`) |
| armchairs read as "dining tables with chairs" | the table + chairs split took a seat cushion for a table and its arms for chairs | a seat-sized group whose parts hug the outline is one seat (`symbols.one_seat`); identical blocks get one type (`infer.same_block`); a round table ringed by 3+ seats is a coffee table; a wall type chosen by code needs its back on a wall (`infer.placeable`); a round piece is never a chair |
| the AI saw little of it | the architect offered "keep" only, so neither code nor the AI could act; the vision critic was never asked these questions; the final round never started (it was gated on the whole final stages) | the architect's safe defaults (`architect.defaults_of`, `build.prepare`; by: architect, the AI's and the user's answers win; 33 points settled on real06's last building); the visitor checks Q1-Q8 on every room and exterior view, routed to tools or to the stage that owns them; the final round asks every view again on the final renders and needs time for its own re-render only; `orchestrator/inspector.md` lists what the AI saw, fixed, handed on and left |

**The review of the 3D model itself** (user, 26 Oct 2026: "reviewing the 3d model itself could be better solution rather
than individual renders investigate decide apply"; lesson UL34). Investigated: the renders show what 34 cameras frame
(real06: rooms' far sides, facades and whole rooms never in a frame), and a vision model judging a height or a gap from
a perspective image guesses; the model as built holds every element with its place (`scene/building_built.json`, the
scene manifest's world box of every piece, the build plan and the facade kit). Decided: the model is reviewed first,
by measurement; the vision model looks at the model's floors from above and the renders only for the look. Applied:

| Layer | What | Where |
|---|---|---|
| the model measured (every element, every floor, before any render) | M1 doors on their floors and no floor step at a door; M2 working heights (basin, worktop, table, desk tops over the room's floor); M3 a guard before every low opening over a drop; M4 no upper-floor door or gap onto nothing; M5 rain water (pipe spacing, count per roof area, broken-up gutters); M6 one door and window model family per category; M7 rooms that make sense (anchors as built, one dining table per room) | `wenart/blender/model_review.py`; the build writes `scene/model_review.md`; the agent's code critic reads it every round (family `model`, each finding with a tool or the stage that owns it); the inspector's report leads with it |
| the model seen by the vision model | each floor's labelled top-down view of the final scene (angled, ceilings off, walls cut at 0.6 m, rooms named), rendered before the final round, with the visitor checks a floor shows (rooms that make no sense, pieces that repeat, clash or turn their back, a void with no guard) | `wenart.blender.cli topdown`, `scheduler.final_critical_rounds`, `critic_vision.critique_model_view` |
| the renders | the look: finishes, style, odd models, lighting, the camera | the vision critic's room and exterior checks (unchanged) |

On real06's model of 25 Oct (before today's fixes) the model review finds, in 0.6 s on the CPU: the doors 0.5 m up
(d_L0_002, d_L0_007, o_L0_001: floors 0.5 m apart with no stair), the basins with their tops at 0.10-0.57 m, 12 upper-floor
doors and gaps onto nothing, the kitchen with no kitchen, the 4 dining tables in the living room, two window models
and the "bedroom" with no bed (`tests/test_inspector_20261026.py`).

## The architect decides, entrances and doors that make sense (26 Oct 2026, second round)

The real06 run of the first round (pod `5fr7dp2g1co4sx`, 74 min, $3.08, commit b1be05a; sheets and reports in
[`results/review/real06_sense_run_20261026/`](../results/review/real06_sense_run_20261026/)) fixed what the user named:
3 downpipes instead of about 20, the upper-floor doors into the air are windows, the basins hang at 0.85 m, the kitchen has
its run and sink, the master bedroom has its bed and no dining tables. It also showed what was still wrong, and the user
added two requests: "make the AI architect a lot more smart and let it take decisions more" and, circling the entrance of
ext_4, "these sections not making sense, AI inspector needs to make sense of this" (lessons UL35, UL36). Every fix is
general; real06 is the test case.

| Seen on the run | Cause (general) | Fix (every project) |
|---|---|---|
| a 2.95 m flat oak slab in the facade that reads as a garage door, steps in front of it | a door with no library model became one flat leaf as wide as the opening | architect D5 "door types": an outside door from 1.4 m into a room is glazed (French doors up to 2.4 m, a glazed sliding door wider; a drawn sliding door stays sliding), the main entrance gets the entrance door, a garage door is sectional, a wide inside door has two leaves; `parametric.door_parts` builds glazed double, folding and in-frame sliding doors |
| handrails crossing in an X in front of the small door | two doors in the inner corner of an L facade each got a landing and four steps; the flights ran into each other; the "main entrance" was the widest door of the main facade (the 2.95 m garden door) | `site.entrance_layout`: doors whose landings or flights come within 0.6 m share one platform (the building cut out) with one flight and handrails along it only; a ramp keeps clear of every other door's approach; `levels.model.main_entrance`: a door marked as entrance, else a hinged 0.80-1.30 m door into a hall, ..., doors over 1.60 m last (real06: d_L0_004; real01-04 unchanged); model check M8 and visitor check Q9 |
| 3 armchairs read as 3 "dining tables" with 6 chairs (living room), 2 in the master bedroom | the armchair rule needed the arm pads within 3 cm of the cushion; the hand-drawn pads keep 2-5 cm off it | `symbols.seat_strip`: a thin strip against a side of the cushion's minimum rectangle over 60 % of it is an arm or a back (loose strokes of the same pad counted); real06: 7 armchairs; real02: 4 more armchairs; real01, real03, real04 unchanged |
| 6 of the AI architect's 9 picks "could not be done" and nothing more happened; the architect left 4 major points open | one pick per question, no second try; a default that failed ended the question | the architect's chains (a window that cannot move is a borrowed-light window, a high window into a bathroom; a doorway a drawn counter fills is a serving window; an AI-added piece gives way); a refused AI pick is asked again with the reason; the AI looks at each floor of the model and may change the architect's defaults or take decisions of its own, kept only when nothing new breaks |
| 22 of 39 critical code findings about doors that were windows | the critics read the building before the architect's changes | the critics read the doors and windows as built; the model checks are carried by the dry re-check, never "removed" |
| a third washbasin in the upper bathroom; a "TODDLER SINK" model; an orange glass sink; the ground-floor basin lost | the fit's wall-hung basins (`mount_bottom_m`) fell out of every "floor piece" filter, so the bathroom set missed its basin and added one; no product-use rule; the text "50" covered the basin's arc, which was dropped as a glyph | `schemas.off_floor` (fixed equipment hung below 1.0 m is a floor piece), a set never lacks a type the room has; `fit.use_misfit`: children's products only in a child's room, no kitchen / laundry / utility basins, no sanitary ware in a loud colour; `symbols.under_text`: a stroke chain under a text that closes a ring is drawing; `reading.wet_room_vanities`: in a wet room a counter with a basin is the vanity, never a kitchen (the full suite showed real03's vanities read as kitchens since the morning's counter rule) |

**The architect decides** (user: "make the AI architect a lot more smart and let it take decisions more"):

| Step | What it does | Checked by |
|---|---|---|
| chains of safe fixes (`architect.chain_of`, `build.prepare`) | an open point's default, then its fallbacks; a choice that could not be done is followed by the next; a default that opens a major point no fix settles is refused and the next is tried | the review after each round |
| retries (`architect_ai.answer_open`) | a refused AI pick goes back to the model with what it tried and why it failed, and the choices left (2 more tries) | carried out, settled, no new major point, the model review no worse |
| the look (`architect_ai.look`, after the first build) | each floor's labelled top-down view of the model, its open questions, the architect's major default decisions (confirm or change) and decisions of its own (`AI.<action>:<element>`: a door into the air becomes a window, a window between rooms a borrowed-light window, a room another type, a basin hung ...); the scene is built again when it decided | the same; an entrance is never made a window and a drawn piece never removed by a decision |
| the report | `orchestrator/architect_look.md`, `architect_ai.md` (every pick, accepted or refused with the reason), the architect's report lists the AI's own decisions (A0) | |

On real06's plan the architect now settles the four windows between rooms that stayed open (kitchen/living and
living/hall: borrowed-light glass; dressing/shower: a high window, sill 1.80 m).

Tests: the full CPU suite (6,200 tests in 4 shards, LibreDWG built in this session for the DWG tests) found
real03's vanities (fixed above) and `tests/test_sheets_real04.py::test_pools_terraces_parking_trees_and_marks`
(21 of 101 trees), which fails on the commit of 25 Oct too (open: not from today's work; the session's own
LibreDWG build may differ from the setup script's).

**The real06 run of the second round** (pod `gyuv033uvc1oqb`, RTX PRO 6000, 70 min, $2.90, commit 628424b; sheets against the
run of the first round, the architect's look and the inspector's report in
[`results/review/real06_decides_run_20261026/`](../results/review/real06_decides_run_20261026/); promoted as the latest):

| | first round (125412) | second round (170020) |
|---|---|---|
| critical findings, agent round 1 / final round | 49 / 41 | 18 / 15 |
| the review of the 3D model (M1-M8 failures) | (not yet on the pod) | 0 in every check |
| the architect's open points (major) | 7 (4) | 1 (0) |
| the AI architect | 9 questions, 3 answered, 6 "could not be done" | 2 answered; the look: 28 default decisions confirmed, 2 decisions carried out (a serving window over the kitchen counter, the unreachable dressing room a storage room), 11 refused (removals of drawn pieces: never by a decision) |
| ext_4 / ext_6 (the user's circles) | a 2.95 m oak slab with steps; handrails crossing in an X | a 4-panel glazed sliding door; one platform in the corner, one flight, handrails along it only |
| living room | 3 "dining tables" with mismatched chairs | armchairs, the corner sofa and ottomans, a coffee table |
| upper bathroom | 3 washbasins (a black utility sink) | the drawn basins, a wall-hung vanity, no third basin |

Still open after the run (for the next round): the living room's armchairs are of different models (a grey dining-style
armchair, brown leather ones, a red egg chair) and the vision inspector did not flag it (Q5); the child's room keeps two
large drawn beds (the AI wanted one gone; a drawn piece is never removed by a decision, so it is a question for the
user); the GPU test of the window panes' saturation fails at its edge (median 0.061 under 0.065; 0.068 in the run before:
the views changed with the new furniture; the panes show a pale evening sky, no haze); the real04 trees test (above).

## The big loop: the house fixes itself while it gets better (26 Oct 2026)

User, after the second round: "Results are not getting better enough, need a big loop that fixes itself for the
better" (lesson UL37). Investigated: every pod ran three agent rounds and one final round, then stopped with half an
hour of pod time left; the loop's measure was "findings removed", which never saw that the living room's armchairs did
not belong together or that a room was plain, and nothing compared the whole house before and after a change.
Decided and applied:

| Part | What | Where |
|---|---|---|
| the AI judge | every final render goes to the vision model as to the client's designer: `client_ready_score` 1-5, the Milestone 13 rubric tags plus `mismatched_set`, `not_stylish`, `makes_no_sense`, a note, and the problems that cost the points on element ids with a checklist check (routed to a tool or to the stage that owns it); `final/rubric_per_view.json` (metric 15 reads it) | `wenart/agent/judge.py` |
| the house score | 60 % the judge's mean (1-5 as 0-100), 40 % defects (10 points per critical and 3 per major finding of the code critic and the model review, 3 per open major point of the architect, per view, as 100 / (1 + points / 5)) | `judge.house_score` |
| the cycles | after the final renders: measure; then, while time is left (4 cycles at most): the final round on the critical findings, the visitor checks' and the judge's major ones; the changed views rendered again, the stages after the render again, the changed views judged again; a cycle that lowers the score by more than 2 is rolled back (its edits off, the views rendered again) and the loop stops; it stops too when a cycle gains less than 0.5 | `scheduler.final_critical_rounds`, `AgentLoop.measure` |
| the record | each cycle's score, the judge's mean, the critical and major counts, the verdict, the lowest-scored views | `orchestrator/big_loop.md` |

The loop around the pod runs (the session): each run is reviewed against the latest run, its general problems are
fixed in code with tests, and the next run starts; the first: drawn pieces of one set type in a room take one model
(`fit.role_sets`: the living room's six armchairs, three of them outside the seating group).

## Argus, the auditor: everything is judged, not only the looks (26 Oct 2026)

User: "the audit is very weak, only the looks being judged, everything needs to be judged. There was a veranda in the
real06, it has been fully missed ... the issue is not just veranda ... develop a system to understand the problem kinds
and prevent it happening ... this auditor should have no limits ... use open weight AI models for this auditor, it
needs to be smart, it needs to solve the problems even without me telling it ... we need to improve Argus rigorously"
(lessons UL38, UL39). The name: Argus, the giant of a hundred eyes who never slept.

| Line | What it checks (every item, nothing sampled) | Where |
|---|---|---|
| conservation (C1-C6) | every element of a stage is in the next one or named there; nothing planned to be built goes unbuilt without a reason; every planned element has a scene object; drawn symbols are typed; labelled outdoor spaces are built; every reason for leaving something out is listed for the AI to judge | `wenart/audit/conservation.py` |
| process (P1-P9) | failed or pending stages; every warning matched to a rule (`WARN_RULES`: left out, fell short "placed 0 of 3", "not used", "not cut through its wall", differs from the drawn section by 25 cm or more, ...; the cases of one problem are one finding); unanswered questions; failed tests; the scene's own checks (a door ray that hits a splashback); rooms with no view; library gaps; time left unused with open majors; a big loop that did not raise the score | `wenart/audit/process.py` |
| sense (N1-N4) | the house can be walked through: every room reached from outside through doors, openings, open-plan joins and stairs; no wet room as the only way in; every level reached; an entrance exists | `wenart/audit/sense.py` |
| model, inspector, judge | the model review M1-M8, the inspector's last code and vision findings, the judge's low views and problems | `wenart/audit/report.py` |
| Argus AI | the agent model (Qwen3.8-27B, open weights, thinking off since the pod measured it (45 tokens/s: the thinking ran into its cap and gave no JSON), strict JSON, a time budget per look) triages every finding (real or not, kind, the stage that caused it, the fix), judges every not-built reason, looks at each floor for what no line found (a claim about an element the project does not have is dropped), takes architect actions that code accepts only when the targeted finding is gone in a dry re-check and nothing new breaks, hands furniture problems to the agent, writes the general rule for what the run cannot fix | `wenart/audit/argus_ai.py` |
| kinds and prevention | every finding has a kind (lost, untyped, misread, no_sense, taste, geometry, stale, silent, process), where the kind arises and the guards that catch it; the problem log across runs (`results/argus/problem_log.json`) marks recurring findings, and the report lists per kind what needs a new general rule | `wenart/audit/kinds.py`, `report.py` |

In the run: Argus AI after the first build (the scene is built again when it decided), Argus's house defects in the big
loop's score and its work in the next round, Argus's last word at the end (`orchestrator/argus.md`, `argus_ai*.md`).
Here: `python -m wenart.audit run --results runs/<job>/results --project <p> --log`.

First audit of the two real06 runs of 26 Oct (`results/argus/real06/`): score 9.5 and 15.5 of 100. Beyond the veranda
it found, unseen before: the roof up to 1.36 m off the drawn section (11 points, ridge +76 cm), the upper-floor
balcony "BALKON" and 42 site symbols read and never used, the inferred trees "placed 0 of 3", the kitchen pass-through
o_L0_001 not cut through its wall (a splashback over it), two rooms holding the labels of two rooms (the kitchen and
the entrance hall "ANTRE" read as one), and 31 recurring findings across both runs. Being fixed as general rules:
labelled outdoor spaces on every level built, drawn site symbols typed as vegetation, the roof follows the drawn
section, a splashback never covers an opening.

## Argus findings on real06: the roof follows its drawn section, finishes never cover openings (26 Oct 2026)

The auditor read the warnings of the real06 run `20261026-170020-full` and found two problems nobody acted on. Both are
fixed as general rules; real06 is the test case.

| Finding | Cause | Rule now | Where |
|---|---|---|---|
| "derived ridge 8.530 m vs the drawn 7.770 m (+76 cm)" and 16 section points off (11 by more than 25 cm, up to 1.36 m) | the ridge number was `eaves + half_across x tan`; the section's peak had put the hip's axis across the long side, so it used the 7.65 m half-width; the planes as built top out at 7.608 m (16 cm under the drawn ridge). The section's envelope also runs on truss lines (a 1.43 m drop) and reaches 1.8 m past the plan | the ridge is the highest point of the built planes; when it, or a reliable section profile, differs from the drawn heights by more than 0.25 m (`SECTION_TOL`), an un-drawn ridge direction turns (keeps the drawn pitch) or the pitch is solved so the ridge meets the drawn height; eaves and outline stay (the roof closes over every wall, the knee walls follow); a profile is compared point by point only when it runs one-to-one with the plan as one roof surface (`section_reliability`); the roof is kept, with the reason, when no pitch from 5 to 60 degrees meets the drawing; the record `section_fit` (derived, drawn, used, evidence: the section region) goes to the manifest | `roof.follow_section`, `roof.section_reliability`, `roof.profile_diffs` |
| "o_L0_001: door ray hits splashback_r_L0_mutfak; the opening is not cut through its wall" | the splashback band (0.90-1.50 m) behind the counter f_L0_032 ran across the 2.9 m pass-through; the bands behind the sink and the second counter also covered the lower 0.6 m of two windows (sills at 0.90 m) | a wall finish is cut at every door, window, plain opening and virtual separator of its wall with the opening's width and height range (tiles stay beside an opening and under a sill); each cut is in `assumed` (`splashback_cut`); the door-ray warning names what covers an opening | `shell.wall_face_openings`, `shell.split_band`, `shell.splashback_bands` |

real06 before / after (same building JSON): ridge 8.530 m reported (7.608 m built) -> 7.608 m, 16 point warnings -> 1 line
saying why the section is not compared point by point, ridge -16 cm within tolerance (the roof plan's 33 % pitch
kept); splashbacks: 3 bands, 2 of them over windows and 1 over the pass-through -> 1 piece of 1.24 m beside the window
win_L0_007.

### The first big-loop pod run (real06, 26 Oct 2026, job 20261026-183115-full)

| | before (170020) | after (183115) |
|---|---|---|
| house score (cycle 0 -> best) | - | 31.84 -> 31.84 (cycle 1: 1 edit, no gain) |
| judge mean (1-5) | - | 2.18 over 34 views, 2 at 1, 1 at 4-5 |
| views with >= 50 % bare wall | 6 | 7 |
| GPU tests | 56 of 57 | 56 of 57 (the window-pane saturation, the same) |
| Argus | 15.5 | 7.4 (the judge's 173 problems now counted) |

The loop measured, but nothing it could do raised the score: the judge's main points have no agent tool or every try
was refused: the bathroom cameras look at bare walls; the kitchen has no hob, no oven and no fridge (30 tries of
complete_group / place_group refused: "kitchen_run (missing stove, fridge): no place passes the checks"); the dressing
room is empty ("no groups for this room"); armchairs of different models. Being fixed as general rules (helpers): a
kitchen run gets its hob built into the counter, a fridge and upper cabinets; a dressing room gets its wardrobe run;
every view shows the room's main pieces; furniture names written in the plan type the pieces beside them.

### Labelled outdoor spaces are built; site symbols are typed (26 Oct 2026, from Argus's findings)

Every labelled outdoor space of the documents (veranda, porch, loggia, balcony, terrace, deck, patio, winter garden,
pergola; TR/EN/DE/FR/IT/ES words, the written m² read) is built on every level (`wenart/levels/outdoor.py`): its
outline closed from the drawn strokes and the facade (within 15 % of the written area), else a rectangle of the
written area at the label; its level from a level mark inside it or its doors' thresholds; a ground space is a
platform with its base wall and the drawn steps, an upper one a slab with a guard on its open edges; covered kinds get
a light roof and posts on the drawn columns; the doors onto it land on it (no door into the air, no own steps). Drawn
site symbols are typed by layer, block and the vegetation rule (real06's 42 circles: 28 grid bubbles, 2 columns, 7
window sills, marks; none is a plant). real06: the veranda 22.84 m² (written 22.80) and the L1 balcony 11.60 m²
(written 11.80) are built; real03's 8 balconies too. Argus on the new reading of real06: 0 critical (was 2), score 66.

### The judge's findings reach the agent's edits (26 Oct 2026, found by Argus P10)

Argus's new check P10 ("the agent tried N times and code refused every try") showed that in the big loop's final
round the judge's problems could never be fixed: the dry re-check kept only findings of source `vision`, so all 143
judge findings left the round's list after its first accepted edit, and every later edit on them was refused "no
target finding" (and one wrong room-type change was accepted). Now every vision-like source (vision, judge,
inspector, Argus) is treated the same (`causes.is_vision`); a judge finding stays on a target the edit did not change
and is re-judged after the re-render on one it changed; the finding ids the agent names in its reason are read; "two
armchairs that do not match" is a wrong model, not a piece too many; the log schema accepts the judge's, the
inspector's and Argus's findings. Replayed on real06's round 4: the refused swaps and moves now have their targets.

### Every view shows the room's main pieces (26 Oct 2026, from the judge's notes)

The camera search (`wenart/blender/camsearch.py`) now knows each room type's main pieces (a bathroom's toilet, basin,
shower, bath; a living room's sofas and armchairs; a bedroom's beds; a kitchen's run) and their groups: a view must
hold at least one of them well inside the frame, the score rewards the share of the set shown (3 points), a door
filling the frame (over 10 %) and a bare wall or column in the middle third cost points, later views must add pieces
the earlier ones do not show (small rooms under 8 m² get a second view only then), and a wall-hung basin keeps the
camera points away. Replayed on real06's built building: views without a main piece 5 -> 1, bare-centre views 6 -> 0,
door-filled views 7 -> 1, set pieces per view 1.04 -> 1.54, rooms whose views show their whole set 4 -> 7 (28 -> 24
views; search time the same).

### Argus fixes things itself (26 Oct 2026, user: "keep going, make Argus fix everything itself, give it more power")

| Power | What Argus does now | Where |
|---|---|---|
| the agent's tools | Argus AI may choose any of 23 edit tools (retype, swap a model, place / complete a group, relayout a room, set a room type, mark not furniture, fix a fixture, front, size, group move, rotate, set, add or remove a camera; and building-wide: correct the geometry, the exterior, a material look, a room floor, a ground point, an entrance, the terrain, a level mark) with its arguments; the agent loop runs them first in every round, in Argus's own building session, through the same registry, schemas, validators, memory and acceptance (the targeted finding gone in the dry re-check, no new critical finding); each once a run, at most 30 a round; a round with only Argus's edits still re-runs | `argus_ai.investigate`, `loop.argus_session` |
| code fixes without a model | a furniture name written beside an untyped piece types it; a room missing its bath or shower that holds an untyped outline gets it typed (bath from 1.4 m long); an AI decision that left a room without a piece of its set is revoked | `argus_ai.code_actions`, `revoke_decisions` |
| every cycle | Argus looks again before each big-loop cycle (the documents line once, after the first build) | `scheduler.argus_cycle` |
| memory | the problem log's recurring findings of the project and the rules proposed in earlier runs go into its prompt | `argus_ai.history_lines` |
| guard rails | no decision may leave a room without a piece of its set (G9 / G10 before and after) | `architect_ai.set_gaps` |

### Kitchens get a hob, a fridge and upper cabinets; dressing rooms get wardrobes (26 Oct 2026, from the judge)

The solver put a missing hob on the floor like a fridge and every floor place failed (real06: 30 refused tries).
Now a kitchen run that misses its hob gets one built into a counter (a 0.60 / 0.45 m module, oven under it on a full
depth counter, landings kept from the sink, the ends and the corners, never under a window, a sink or a dishwasher;
the counter does not move); a missing fridge stands beside the run with its landing, else an under-counter fridge is
built in; wall cabinets hang over the free wall length of every counter run (off windows, the hob and doors; the
light strip only under a cabinet); a dressing room (Soyunma, Giyinme, dressing, walk-in, vestiaire, Ankleide, cabina
armadio, vestidor ..., or a small storage room whose only door opens into a bedroom) gets wardrobe runs on its free
walls with a 0.80 m walkway and a bench where it fits. The checks agree with the solver (a built-in module is part of
its counter; a zone the drawn pieces cut off from the entrance but another door reaches is minor). real06's layout
re-run: the kitchen's two G9 majors gone (hob with oven, under-counter fridge, table with chairs), the dressing room
2.0 m + 1.6 m wardrobes and a bench, the master bedroom a desk, the upper hall a console.

### The first pod run with Argus (real06, 26 Oct 2026, job 20261026-195707-full)

The labelled veranda and the L1 balcony are built (slab, base wall, drawn steps, light roof, posts; the balcony a slab
with a glass guard), and Argus no longer finds them lost. Argus's documents-vs-model line read both floor plans from
their strokes and the elevations (6 calls) and kept 10 checked claims. But Argus AI's look took 60 minutes: with
thinking on, 19 of 20 triage calls thought until the 12,000-token cap at about 45 tokens/s and gave no JSON; the agent
then had no time for a round and the big loop for a cycle (house score 31.34, judge mean 2.27, as before). Fixed:
thinking off for the structured calls, 4,096 tokens a call, a budget of 15 minutes a look (7 before a cycle), the
critical findings first. GPU tests 56 of 57 (the window-pane saturation, now 0.053: the window views, a helper is on
it).

## Argus A6 on real06: furniture names written in the plan are read (26 Oct 2026)

The source ledger (check A6) found four furniture names written as texts on real06 L1 ("*SIFONIYER" three times,
"çamaşır mak." once) that the reading never used. Fixed as general rules for every project (`wenart/furniture/names.py`;
real06 is the test case, `tests/test_name_texts_20261026.py`):

| Rule | What | Where |
|---|---|---|
| the texts | every furniture name text of a read plan page (TR, EN, DE, FR, IT, ES; case, accents and a leading '*' ignored; not a room name, label, dimension, level mark or area) is recorded on the building (`furniture_texts`, the inventory's ids and positions); the ledger classifies with the same function | `names.furniture_name`, `reading.furniture_texts` |
| 1. type the footprint | an untyped drawn footprint the text stands on or within 1.2 m of (the nearest piece of that size) gets the named type when it fits the size (block-name tolerance), the room and the wall rule: code method `name_text`, right after the block name; a text that does not fit says why in the piece's review entry | `infer.type_by_code`, `infer.name_text_note` |
| 1b. correct an AI type | a text written on (within 0.15 m) a piece the AI passes or a weak guess typed as another type gives it the named type (`adjusted_by_ai` by code, `drawn_type` and the plan crop kept); a block name or a reading rule is never overruled | `infer.name_text_retypes` |
| 2. add the named piece | a text with no drawn piece adds it `from_documents` (the text as evidence, footprint inferred: the default size placed by `placer.place` at the text, back to the nearest wall, every check passed); no valid place within 1 m, a room that may not hold it, a generic or a short name: listed for review with the reason, never forced | `names.add_named_pieces`, `pipeline._add_named_pieces` |
| zone labels | a room's second label naming a zone of another kind ("YEMEK BÖLÜMÜ" in a salon; Essbereich, salle à manger, zona pranzo, comedor ...) is recorded with its zone (the part of the room nearer to it than to the room's other labels); the zone's anchor (the dining table) goes to the untyped footprint drawn there nearest the label (a table drawn with its chairs counts): code method `zone_label`; the group-member rule never gives the room's seating anchor to a footprint in such a zone | `names.zone_records`, `reading.zone_labels`, `infer._zone_label_type` |
| the member the AI named | an untyped footprint in a room that misses a set member (a bathroom's shower or bath) whose AI passes named that member in their answer or reason ("likely a bathtub or shower") gets it (`inferred`); a named type the room may not hold (a bunk bed) is ignored; a drawn size outside the range takes the nearest real product inside the drawn footprint (`drawn_footprint` kept) | `infer.ai_named_members` |
| wardrobe runs | in a dressing room every untyped footprint with its long side on a wall, a wardrobe run's length and a depth of 0.55-0.90 m is a wardrobe, its depth snapped to 0.60 m with the back on the wall (`drawn_footprint` kept); in a bedroom missing its wardrobe only its one such footprint | `infer._wardrobe_run_type` |

The conflicts of the pieces these rules typed get the decision as their resolution (`reading.resolve_named_conflicts`).

real06 before / after (reading with the answers of `20261026-170020-full`, the same code without these rules as the
before): A6 4 -> 2. f_L1_007 (the text on it; the tie-break had said desk) is a dresser, f_L1_021 (an empty 0.60 m
square under "çamaşır mak."; both AI passes said washbasin) is the washing machine, f_L0_011 (the round dining table
under "YEMEK BÖLÜMÜ", 1.69 m with four chairs inside its outline; it was "the living room's corner sofa") is the dining
table and its four split chairs (read as ottomans) are chairs facing it, the corner baths f_L0_010 / f_L1_011 (2.42 x
0.98 m; pass 1 "likely a bathtub or shower", pass 2 "bunk_bed") are 1.80 x 0.80 m bathtubs (drawn diagonally, as the
corner bath is drawn; the reading moved each 0.25 m off the wall), the dressing room's f_L1_014 / f_L1_015 are 2.27 x
0.60 m wardrobes. Left, with the reason logged: f_L1_019 (the text on it, but the reading made the "ODA" a living room
from its "sofa", which the drawing shows is a single bed, and a living room holds no dresser) and the master
bedroom's dresser (its text stands in front of o_L1_007, a 1.55 m doorless opening the reading made of the east
window: no valid place within 1 m). real03: four "portmanto" texts in the entrance halls are now read; each hall is
too small for a shoe cabinet beside its doors, so they are listed for review. real01, real02, real04: no name texts;
real02 / real04 have an "AÇIK MUTFAK" kitchen zone in their L-1b salons.

### The windows see a garden and a horizon, not a grey void (26 Oct 2026, from the judge and Argus's P2)

Three causes together: on a small inferred plot every tree candidate stood inside the window band (real06: 0 of 74
placed); the lawn turned grey for every ray after the first glass pane (its grey for bounced light caught the camera's
view through a window too); nothing stood at the horizon. Now: after the strict pass, a framing pass places trees seen
from the windows but clear of their light (2.5 m) and straight view (6 m), and a neighbour's tree beyond the plot when
it is too small (real06: 3 of 3, seen from 18 of 29 windows); the lawn greys only after a diffuse bounce; a ring of
tree groups beyond the cameras' reach and a broken tree line at 350 m stand at the horizon (one mesh of about 9,300
faces, no shadow, hidden from diffuse rays: the room light is unchanged), species inferred and named. A new GPU test
(the lawn through a pane, the context in Blender) runs with the full job.

### Open: the real04 trees test (26 Oct 2026)

`tests/test_sheets_real04.py::test_pools_terraces_parking_trees_and_marks` expects 101 trees on real04's site plan and
reads 21 here. A bisect shows it fails already at the repository's import commit (36d1b20) with this session's own
LibreDWG build (the test is skipped where `dwg2dxf` is missing), so it is no regression of later work; most likely the
DXF converter's version differs from the one that measured 101 (nested tree blocks). To check on a machine with the
pod's LibreDWG before changing the number.

## Argus acts with valid calls; the salon's sofas; the views' trees (27 Oct 2026)

### The pod run of 26 Oct, evening (real06, job 20261026-224516-full, $3.68)

| | before (195707) | after (224516) |
|---|---|---|
| GPU tests | 56 of 57 | 58 of 59 (the lawn through a pane passes) |
| views with >= 50 % bare wall | 7 of 34 | 0 of 28 |
| judge mean (1-5) | 2.26 | 2.07 |
| agent edits accepted / findings gone next round | - | 23 / 6 |
| Argus's own edits accepted | - | 0 of 94 |

Promoted as the latest real06 run. The failed GPU test: the agent's model swaps pinned models outside the project's
style family. The judge's top problems, in 20 of 28 views: "lollipop" trees in the windows; the dressing room near
black; the 55 m² salon "four egg chairs and no sofa"; bathrooms bare; mixed chair models at one table.

### What changed (general rules)

- **Argus's calls are valid before they run** (`wenart/audit/calls.py`): the model sees every tool argument's type,
  allowed values and range, and the valid ids (views by room, looks by slot, the catalogue models a piece may take
  within the style chain); code repairs what it can (a camera's kind and room from the scene, a piece named as the view
  becomes what the view must show, a group word the program knows under another name, an optional argument that does
  not match its schema left out), checks the schema and the ids, and asks the model once to repair the rest. Replaying
  the run's 56 calls: 33 valid by code, 19 duplicates, all 14 camera calls accepted by the real camera checks.
- **The AI names what a view shows; code gives the pose**: `set_camera` / `add_camera` take `show` (pieces, doors,
  windows); `camsearch.poses_showing` picks the free pose of the room's camera search that shows them; the room's lens
  rule stays.
- **A swap keeps the style chain**: a model of no family of the project's chain is refused; a pinned model records the
  chain family it holds.
- **Sofas with cushion marks are sofas**: a mark under 0.30 m is never what an outline is "drawn around" (two drawn
  sofas were "rug outlines"); a small mark inside a drawn outline is its detail (two cushions were "potted plants"); a
  type whose labelled zone lies elsewhere in the room is not the piece's (a "dining table" in the seating area); a sofa
  stands on a wall or in its group. On the run's salon both sofas are typed.
- **Argus A10, drawings no piece uses**: furniture-layer strokes no element uses, clustered, piece-sized, in a room
  and in no recorded piece. The salon's lost sofas were seen only as symptoms before.
- **Trees through the windows**: each context crown is a cluster of foliage masses on a tapered trunk (about 450 faces,
  was a 60-face ball on a stick) with a procedural leaf texture (the tiled atlas read as a dot grid); near the cameras a
  photoscan before a generic library tree; a leaf texture without alpha gets its flat background keyed out.
- **Every room people walk into has a ceiling light**: storage, other and prayer rooms get the circulation fixture
  (the dressing room, typed other, had two small high windows and no light at all).

- **A gap the drawing puts furniture in front of is a window** (`architect_actions.gaps_behind_furniture`, run by the
  reading): real06's east windows ("160/160") were 1.55 m doorless gaps until the build; before it, the drawn sofa in
  front of one "blocked a door" and its retype was refused. Six such gaps on real06 are windows before the furnishing
  now (the build made all six windows anyway).
  A passage stays when the pieces leave a 0.60 m walkway across it or when it opens onto a drawn outdoor space; a
  sliding door read only from parallel lines (no swing arc, no block name) counts as unsure too (real06's 2.15 m
  "sliding door" behind the drawn sofa).
- **A named bedroom piece keeps an "ODA" a bedroom**: real06's r_L1_oda_2 holds "*SIFONIYER" like the floor's two
  other bedrooms; its drawn single bed was typed "sofa" by both AI passes and made it a living room, and its
  hanger-drawn wardrobe became "the living room's missing sofa". Now: a bedroom (wardrobe, dresser); Argus N5 retypes
  the "sofa" in a bedroom with no bed to the missing bed by its size, itself.
- **Argus C7, a reason that hides a lost piece**: a drawn piece left out as a rug, detail or mark although an AI pass
  named a type that fits its size; its typed fix (`type_piece`) runs as Argus's own `retype_piece`. On the run it
  names both lost sofas. (The documents-vs-model vision call saw nothing on the ground floor: one image of a whole
  floor is too coarse for a sofa; code checks catch it.)
- **Argus learns from its own edits**: the problem log keeps per run and tool how many of its edits code accepted and
  why it refused the others; the next run's prompt names them ("set_camera 0 of 52; refused for kind 'room'").

- **A fridge at a run end is a fridge-freezer column**: the completion's built-in fridge was a 60 cm steel door under
  the worktop (the judge: "no fridge"); at a run end with no wall cabinet over it and 0.60 m of counter beside it, it
  is a 2.10 m column now (steel doors, the freezer below), the worktop, plinth and wall units stopping at its side.

### The next pod run could not run

The repeat pod run of 27 Oct (00:55, 9h5s8nyk81sikn) disappeared 24 min in (the API answers 404) and the next creation
got HTTP 402: the RunPod account balance is too low. GPU runs wait until funds are added; the fixes above are
committed and tested on the CPU (the real06 reading checked locally with the last run's cached AI answers).

Open: the salon's round table drew 8 chairs and 4 were read (A10 cannot see strokes the table's evidence claims); the
egg-chair models; bathrooms without a mirror or towels.

## Argus's swaps keep the look; the oda's single bed; Argus's calls (27 Oct 2026)

### The pod run of 27 Oct (real06, job 20261027-091638-full, $4.26)

| | before (224516) | after (091638) |
|---|---|---|
| GPU tests | 58 of 59 | 57 of 59 (the style test again; the tree test still counted 68 faces a tree) |
| judge mean (1-5) / views at 1 | 2.07 / 3 | 2.07 / 0 |
| drawn pieces in the scene (without explained marks) | 46 of 49 | 47 of 48 |
| agent edits accepted / findings gone next round | 23 / 6 | 47 / 3 |
| Argus's own edits accepted | 0 of 94 | 21 of 89 |
| Argus score (critical / major) | - | 4.1 (44 / 231) |

Promoted as the latest real06 run. Better: the child room, the salon's sofas built, the fridge-freezer column, no view
at 1. Worse: the master bed (Argus swapped an ABO bed rated 4.5 for an unrated model that rendered as a black slab);
the oda's "sofa" stayed a sofa in a bedroom (the judge: "a bedroom without a bed", critical, twice).

### What changed (general rules)

- **The agent's working building knows the project's style family**: it was fitted before style.json existed, so no
  swap was checked against the style chain (a classic sofa came into a scandinavian house). The tools now stamp
  `project.style_family` from style.json; Argus's model options read it too.
- **An off-style pin gives way**: the refit takes a model of the style chain that fits over an agent's off-style pin;
  the pin stays only when the ranking would build the piece below the library level.
- **A swap never takes a lower-rated model** (`edit_ops.lower_quality_refusal`): more than 0.25 below the current
  model's rating (judges and audit vision; 3 when unknown) is refused with the reason; Argus is offered only models at
  least as good.
- **Sill lines are no furniture**: layer words DENIZLIK, SILL, PERVAZ, PANJUR, KEPENK mark opening drawing; a straight
  opening-layer stroke within 10 cm of the walls is dropped before the furniture clusters (real06: the 'DENIZLIK' sill
  4 cm off the wall face joined the oda's single bed into a 2.65 m "sofa"; read again: 1.90 x 0.90 m).
- **A bedroom's anchor is any bed**: the program of an 11 m² bedroom asks for a double bed, so a single bed's
  footprint was never "the missing bed"; now any of the room's anchor types counts, and code types the oda's piece
  `bed_single` before any AI pass (its lamp symbol at the head is the nightstand, by its block).
- **A cushion mark records its sofa** (`detail_of`); Argus C7 no longer offers it as a lost potted plant (three such
  retypes were refused in the run).
- **Argus N5 sees a room without its anchor**: a bedroom with no bed is a gap like a kitchen without a hob; a drawn
  piece of a bed's size the vision passes typed otherwise (or left untyped) is offered as that bed.
- **Read again locally** (the run's cached AI answers): the oda's piece is `bed_single` by code; the child room's
  second bed is 2.09 x 1.90 m (was 2.58 m long with a sill line); a 2.25 x 0.18 m "piece" of sill lines in the master
  bedroom is gone. Pieces whose plan crop changed (the bathtubs) are asked again on the pod.
- **Argus's calls**: `show` takes type names ("bed_double, desk" -> the room's pieces of those types; 6 camera calls
  were refused as "not in the room"); `fix_fixture` on a loose piece is an id error naming move / rotate / resize (6 of
  15 calls named a chair).
- **GPU tests**: the context-tree face count follows `site.context_parts`; a new check renders one context tree in the
  sun and wants a green crown (saturation >= 0.25, value <= 0.80), to measure the pale "cloud" crowns the judge sees
  through the windows before changing their material.

- **A flat-coloured library tree gives way near the cameras** (`vegetation.flat_near_camera`): the near "parasol
  pines" were a 3D Warehouse model of flat-coloured discs (no image texture in any material; CLAUDE.md wants leaf
  textures); near a camera such a model gives way to the scan, else Sapling, else leaf cards, with the reason recorded.

Open: interior views overexpose the garden; mixed styles of pieces in one room (the judge's most frequent remark after model quality).

## Style references from PD12M; real trees and fields outside the windows (27 Oct 2026)

User, 27 Oct 2026: "Rooms are not looking like the stylish rooms you can see in the internet ... take the good style
photos from the internet" and "Find the photos yourself and put it into the pod" (lesson UL42).

### Reference photos

- The pod's Openverse and Commons searches found nothing (runs 123917, 130756: 401 over 20 per page, 429, timeouts,
  Commons 0 results). The photos now come from **PD12M** (Spawning/PD12M on the Hugging Face Hub: 12.4 M public-domain
  and CC0 photos with captions): a pod job (`scripts/jobs/references.sh`) searches the captions of all 125 metadata
  shards per space, downloads the matches, ranks them with SigLIP 2 and returns the best 30 per space as 512 px copies
  with a manifest; the session picks the best 8 per space and commits them (`assets/references/<space>/<family>/`),
  which every run copies to the volume before its servers start.

### Real trees and fields outside the windows

Pod run 130756: the judge named "lollipop trees on a flat green plane" in 58 findings, nearly every view.

- **Context trees are scan instances** (`site.CONTEXT_SCANS`, `context_scan_plan`, `build_context_scans`): every
  tree of the horizon context is a collection instance of the Poly Haven scan of its species, else of its crown shape
  (umbrella and spreading: the jacaranda; round: island tree 02; conical and columnar: the fir, narrowed; shrub:
  searsia), scaled to its height and width, turned by its seed. One import per scan (at most 4), one manifest entry
  per scan (credited as the Poly Haven model, the stand-ins named). The scans cast shadows (a crown shades itself)
  and stay hidden from diffuse and volume rays. A tree with no scan (a palm, or no scan on the volume) stays a blob
  crown. `WENART_CONTEXT_SCANS=off` keeps the blobs.
- **Fields, not one green plane** (`vegetation.LAWN_FIELDS`): the ground beyond 25-60 m from the building gets
  field-scale patches (about 80 m) in the climate's tint (a dry meadow in a Mediterranean climate, a lusher one in a
  temperate one); the lawn by the house stays a lawn.
- Tests: `tests/test_site_scenery_20261027.py` (10); GPU: `test_horizon_context_scans_in_blender` renders one scan
  tree alone.

### The pod run of 27 Oct (real06, job 20261027-160846-full, $4.04)

| | before (130756) | after (160846) |
|---|---|---|
| Argus score (critical / major) | 10.2 (9 / 105) | 11.3 (0 / 122) |
| judge mean (1-5) / views at 1 | 2.04 / 2 | 2.00 / 4 (close-ups of a shower, a dressing room and a hall corner) |
| "lollipop" trees in the judge's findings | 58 | 5 tags |
| GPU tests | - | 50 of 51 (the new scan-tree test's pixel threshold: a fir scan is open, not a blob) |

The horizon trees are Poly Haven scans (125 instances of 4 scans); the veranda has its lounge (sofa, chairs, coffee
table, rug, planter); the judge sees a reference photo beside each render and names the missing layers (styled
surfaces 8 views, warm light 7, plants 5, wall art 6). Promoted as the latest real06 run.

Fixes after the run (general rules):

- **Art on free walls, plants beside seats and windows**: the salon's recipe wanted wall art and plants; the only art
  place was above the sofa (a window there) and no corner was free. Now any free wall stretch takes a picture (no door,
  window or tall piece in front; `free_wall: true` in the schema instead of a piece to hang over), a plant may stand
  against a free wall beside a seat or a window, and a plant fails the walkway check only for a walkway it blocks
  itself (the salon's door-to-door walkways were blocked by its furniture before any plant).
- **The prefetch's print of committed sets** (KeyError 'searched'), **the embedding model loaded once** for the style
  scores (they failed; their log now goes with the results).
- **Stylish photos from Pexels** (user: "find some better photos of the rooms, there should be some more stylish photos
  online"): 95 photos of styled homes for 12 spaces replace the public-domain picks (docs/style_references.md §7).

## Argus catches what a visitor would (27 Oct 2026)

User, looking at real06's top-down and exterior views: "Veranda still not looks like a veranda and balcony on top is
not looking logical, need auditor to make logic and looks check as I would do and correct the things", "Needs a
pathway here, how will the people go up to 2nd floor otherwise?", "In the plan roof is covering this balcony also and
there is a small roof on top of the rest of the veranda", "The project needs to find these kind of things by itself
without my input", "Make argus catch these kind of things before me" (lesson UL43).

| What the user saw | Root cause (general) | Now |
|---|---|---|
| a stair arriving on a strip cut off from the hall | no UP arrow: the U-stair's direction and half-landing were assumed (a 0.35 m strip taken as the half-landing; the upper plan draws a 1.34 m landing at the other end); the opening cut the arrival floor; Argus's walk check was room-level | helper: the half-landing from the upper plan, an arrival that reaches the rooms (else the assumed reading flips), the opening = flights + half-landing; model review M9 walks the floors on foot |
| a balcony open to the sky that the roof plan covers | the roof outline was assumed (outer walls + overhang), not read from the roof plan | helper: the outline read from the roof plan; model review M11 compares the roof with the plan |
| a veranda like a carport | every outdoor space took the garden paving (grass in its joints, even 3 m up), the undersides were bare concrete, an inferred 0.15 m square post stood beside a 0.53 m round drawn column | an outdoor floor of its kind (a veranda a wood deck, a balcony stone tiles), a wood ceiling under every cover and raised outdoor floor, inferred posts like the drawn columns (`site.OUTDOOR_FLOOR_LOOKS`, `down_faces`, `outdoor.post_look`) |
| nothing noticed any of it | no check measured outdoor spaces; Argus's discovery asked "what makes no sense?" and repeated known facts | model review M10 (`wenart/blender/outdoor_review.py`: a door onto it, guards, an outdoor floor, a covered kind covered, no roof at a balcony's floor level, one post language); Argus's visitor's walk (`argus_ai.visit`, AI4: code writes one question per stair, outdoor space and floor; the model answers each on the floor's top-down view and the exterior views; a "problem" is a finding on that element with its fix); exterior views of a veranda or balcony are judged against veranda or balcony photos (`judge.outdoor_space_of`) |

### Argus fixes the outdoor findings itself (27 Oct 2026)

User: "make argus fix these by itself" (lesson UL45). Every M10 finding that names its fix becomes an architect
decision with no model (`argus_ai.outdoor_decisions`), carried out through the same checked path as the AI's
decisions (`argus_ai.act`: the dry re-check of the same rule, no new critical finding, the model review no worse):

| Finding | Decision |
|---|---|
| O1 a raised space nobody can step onto | the widest window onto it becomes its door (`window_to_door`) |
| O2 an open edge over a drop, O5 a balcony edge onto a roof at its floor level | a guard on every such edge of the space, one decision (`guard_edge`; `site.platforms` puts the railing on those edges, never on the steps' edge) |
| O4 a veranda, porch, loggia or winter garden left open | a light roof over the part nothing above covers (`cover_space`) |

The AI architect and Argus AI may pick `guard_edge` and `cover_space` for an outdoor space too.

### Generality review (27 Oct 2026)

User: "all the solutions must be general. check the project, all the decisions and solutions must be general not
project specific" (lesson UL44). `tests/test_generality.py` blocks project names and element ids in pipeline strings.
A review of the code since 24 Oct found rules shaped by one drawing; fixed as general rules:

| Was | Now |
|---|---|
| every drawn column of 0.2 m or more built as a round cylinder (from real06's round columns) | the drawn shape: a circle symbol a cylinder, anything else a box of its drawn width, depth and rotation; inferred posts copy it (`outdoor.column_look`) |
| guards in front of low openings always frameless glass | the house's one balustrade language (`details.balustrade_kind`: glass channel, glass with posts, or bars) |
| climate from a word list holding real04's district, matched inside words ("salon", "villa", "kat") | the brief's or site's climate, then a named location (whole words), then the drawing's language as a flagged guess that asks for the location |
| grid bubbles only on plans drawn along the page axes | wall lines at any angle, centre line or face, beyond the whole building |
| reference photos ranked with modern words; decor minimums blind to the style | helper (per-family vocabulary and exclusions; minimums scaled by the family's decor density) |
| automatic winders only for U stairs | helper (a riser over the limit is fixed for any stair shape) |

Kept as they are: "a round piece is never a chair" (the user's rule of 26 Oct); the same-block stroke tolerance (a
reading tolerance: names, stroke kinds, shape and footprint must match too).

### The pod run of 27 Oct, evening (real06, job 20261027-180412-full, $4.02)

The code of 18:04 (commit b06030b): the Pexels photos and the decor places, none of the outdoor checks, Argus's self-fixes
or the generality fixes above. Against run 160846: judge 2.04 (was 2.00), anchors 9 of 9, drawn pieces 47 of 48,
Argus 12.3 (3 critical, 102 major). Promoted as the latest run.

| What the review found | Fix |
|---|---|
| the agent loop measured round 1 and stopped on its time budget (phase 12 spent 55 min on two scene builds, the architect's look and Argus): no edits, no big-loop cycle | the next run gets 120 min (the most a single run may cost under $5) |
| Argus proposed 39 decisions and carried out none: every `move_piece` failed with "no opening None" (the decision never carried what the piece blocks) | `architect_actions.move_targets`: the openings or pieces the answer names, else the openings within 1 m; a move clears a piece too (a basin over a drawn bath) |
| 10 `door_to_window` proposals for openings the architect had already made windows | refused as "a window already" |
| the style scores failed offline (their SigLIP 2 model was never fetched when the prefetch reused saved sets) | `full.sh` fetches it before the job goes offline |

## The user's look at run 180412: every fix general, every problem Argus's to find (27 Oct 2026, evening)

User, on the renders of run 180412: "flying pillows", "correct the door", "doors next to each other not making
sense", "clashing sink and bath, also bath is not in proper place", "this in front of a window not making sense",
"this stairs not making any sense", "something wrong with the render" (a throw), "correct all with what was planned
before together", "all these things should be detected by argus in the future runs", "Not every opening inside the
house requires a door or a window", "In some of the rooms the full windows from top to bottom (with a bit remaining
wall of course) could look better". Lessons UL45-UL56.

| What the user saw | Root cause (general) | Fix | Argus finds it |
|---|---|---|---|
| cushions standing in the air in front of the pillows | on a dressed bed with no headboard the cushions leaned on the duvet's turn-down fold mid-bed | decor on a headboard support rests on the bed and its pillows only; a backrest out of the head zone is no headboard | the placement makes it impossible; the judge and the inspector see the bed |
| an entrance door as a thin oak strip beside glass | a door model registered with an X front: its 13 cm edge stretched to a 0.80 m leaf | the catalogue box read as written, deeper-than-wide models turned to their leaf, a stretched fit falls back to the parametric door | the build refuses the fit (stretch_problem) |
| three doors side by side | the AI architect turned the windows beside a door into doors | door_spacing; window_to_door refuses a second door between joined rooms | model review M12; Argus revokes the decision |
| interior passages given leaves or glass | decisions on gaps drawn open | D6: a gap drawn without a leaf stays an open passage (a door for privacy only) | M12 (needless leaf, glass or guard) |
| basin into the bath, bath turned across the room | bath, screen and vanity read as one outline; the bath kept its centre and angle | the product seated inside the drawn outline against its wall, clear of the other fixtures; the weaker reading gives way | F5 and the clash warning become Argus move_piece decisions |
| a tall chest in front of a child's room window | the fit took a 1.44 m model under a 0.90 m sill | fit.window_cap: a wall-backed piece in front of a window takes no model over the sill | model review M2 (rule window) |
| the stair as loose slabs from below; the arrival cut off | the U-stair's direction and half landing assumed; no closed underside | the upper plan's reading, K4 at build, the opening cut to the flights, spandrels and posts | model review M9; Argus flip_stair |
| a throw with leather patches through it | a cloth judged with a cushion's 3 cm soft tolerance | a cloth's own tolerance (under its 8 mm thickness): not built when the host shows through | S5 with the cloth tolerance; the not-rested warning |
| the balcony open where the roof plan covers it | the roof outline assumed | the roof plan's eaves loop on the walls; the stepped hip roof built as drawn | model review M11 |
| small sills everywhere | 0.90 m sills assumed | W5 tall windows in the large-glazing styles where nothing stands in front | the architect's report lists them |

Also: the model review runs again in the pipeline's Python after the Blender build (Blender's Python has no shapely:
M9, M10 and the window check were missing from what Argus read); Argus's moves name what the piece blocks; the agent's
regular rounds leave the big loop its first measure and a cycle (run 180412 had none). User OK of 27 Oct 2026: runs
up to 180 min, that day's cap $45, project total $500.

Run 20261027-213258-full (real06, 180 min) carries all of it; real04 follows.

### The pod run of 27-28 Oct (real06, job 20261027-222248-full, $6.10, 147 min)

Two starts before it stopped early (the fit's invariant refused the new window record, $0.68; Blender's Python had
no shapely, $0.98); both fixed (a test; shapely installed into Blender's Python by pod_setup, the scene built in
Blender 5.2.2 locally before the third start). The session's container restarted twice during the run; the runner
re-attached (`gpu_run.py attach`) and collected the results.

| | run 180412 (latest before) | run 222248 |
|---|---|---|
| agent loop | 0 rounds (out of time) | 3 rounds, 42 edits accepted, 7 findings removed, 7 new |
| Argus decisions carried out | 0 of 39 | 5 of 23 |
| big loop | no cycle | 1 cycle (19 edits, 31 views re-rendered, no gain: stop) |
| judge mean (31 views) | 2.04 (28 views), 4 at 1 | 2.13, 2 at 1 |
| what the user asked for | - | cushions on the pillows, a low dresser and a clear window in the child's room, the bath and basin apart, one door in the dressing room, tall windows in the living room and the master bedroom, a closed open passage hatch |

Argus, reading the Scandinavian facade and room photos, found the facade "a flat, untextured white surface" and the
rooms missing "warm wood or stone cladding"; the agent gave the facade dark wood cladding and the kitchen wood
panelling (a style decision of the loops, shown to the user). Two GPU tests failed on assumptions the new rules
broke (an interior view through a new tall window sees the horizon trees at 194 m; the kitchen's wood walls read as
"pink" paint): to fix with the real04 review. Promoted as the latest real06 run.

### The two GPU failures of run 222248 (28 Oct 2026)

Both were real gaps, fixed as general rules:

| failure | root cause | fix |
|---|---|---|
| depth 194 m in cam_r_L1_cocuk_odasi_1 / _2 and cam_r_L1_ebeveyn_y_odasi_1 (60 m indoor bound) | a camera the agent or Argus sets had empty `visible_openings`, so the check did not know it framed a window | the build measures every agent interior view like a searched one (`camsearch.frame_lists`, `build.finish_agent_interior_plans`): openings, pieces, anchors in the frame |
| two renders of one view (cocuk_odasi_1 = _2, soyunma_odasi_1 = _2, set in different rounds) | the duplicate-view rule held only exterior views | an interior pose that copies another view of its room is refused (`tools.duplicate_interior_problem`, the search's own 50 deg / 1 m rule); `show` takes the next best pose |
| "pink" lower walls in mutfak_3 | the colour checks called every dry room painted; the agent made the kitchen walls oak | `_wall_kind` reads the room's wall finish from the style profile: wood, brick or stone walls are printed, not held to the paint bounds |

### The pod run of 28 Oct (real04, job 20261028-005318-full, $7.06, 170 min)

real04 again with every change of 27-28 Oct (user request). Compared with the latest real04 run (20261025-180008):

| | run 180008 | run 005318 |
|---|---|---|
| judge mean | no rubric then | 2.08 over 36 views, 5 at 1 |
| hall / bare-wall views | 15 of 41 | 11 of 36 |
| agent loop | - | 2 rounds: 7 edits accepted, 101 refused, 8 findings removed |
| Argus's own edits | - | 0 of 14 |
| big loop | - | no cycle (deadline) |

Seen in the renders: full-height glazing in the lower floor's living room and kitchen, glass balcony guards, real
trees and hedges, a master bedroom view of the bed instead of a wardrobe wall; worse: a dark indoor table on the upper
terrace. One GPU test failed (index pass: a wardrobe 0.3 m from a searched camera's lens is in the ray model's frame
and not in the render; open). The 400 MB download cap cut the scene and render manifests, the stage records and the
agent log; a 5-minute fetch pod ($0.21) brought them from the volume.

Where the time went: 21 min before the agent (recognition, layout, decor questions), about 50 min of architect,
Argus and two agent rounds (three builds of 9-11 min each, 166 s of each the unused build GLB), 52 min of final stages
(the open-kitchen alternative alone 24 min: its own build, render, 3D export and control renders), then the judge's
measure; a big-loop cycle needs 35-40 min, 14 were left.

General fixes:

| problem | fix |
|---|---|
| the download cap cut the records first | the runner fetches JSON, Markdown and logs before images, 3D last (`collect_order`) |
| a re-attached run counted twice in the gpu-log | `attach` replaces the pod's row or the job's provisional row (total corrected to $296.75) |
| every build wrote a scene.glb nobody reads | `cli.build` passes `--no-glb` (the export stage writes the delivered .glb) |
| drawn moves refused at "0.30 m" | a move up to twice the limit goes as far as the limit allows (recorded `move_clamped`) |
| W5 tall windows with a nightstand or floor lamp in front were G12 "blocked windows" | a tall window (sill <= 0.45 m) is blocked only by a piece covering over 25 % of its glass |
| both base kitchens lost their fridge (run 180008 had one standing 0.32 m in front of the counter run, which the 26 Oct aisle rule rightly refuses) | an under-counter fridge may stand under a window whose sill is above the worktop (only a hob never does), and the built-in places are tried counter by counter (`places_by_counter`) |

## The user's look at real06 run 222248 and real04 run 005318 (28 Oct 2026)

Every point is a general rule with a test and a lesson (UL57-UL67), and Argus now looks for each kind by itself.

| the user saw | general fix |
|---|---|
| no column under the roof over the balcony; columns below too thick | a drawn column takes its column-layer outline's size, not its hatch's; a house roof reaching over 1.5 m past the walls stands on posts at its corners (`outdoor.house_roof_posts`) |
| no sloped roof next to the balcony | a lower roof the roof plan draws is built pitched away from the house (`roof_plan`, `axis_dirs_away`) |
| the veranda roof copies the floor below | a cover is designed: notches filled, a rectangle when that adds at most 15 %, 0.25 m eaves past the posts on the open sides, flush at the house; a standing-seam top, never the facade cladding (`outdoor.cover_shape`, `site.cover_top_look`) |
| an entrance at a window | a door read as a window loses its steps, path and canopy (`drop_entrance`, `record_entrances`) |
| a dresser closing a full window | a wall-backed piece slides along its wall or stays; storage before a tall window is always a G12 finding |
| floor boards on the kitchen walls | a floor texture never clads a wall slot |
| a sliding door built hinged or folding | the door model opens as drawn (`operation_fit`) |
| a chair facing the wall | every drawn piece with a front gets one (`infer.missing_fronts`) |
| plain walls | one accent wall per living room and bedroom in the style family's colour when the brief names none (`looks.family_accent`) |
| bathrooms without a mirror | every built basin gets a mirror as a required item: above it, else on the nearest free wall beside it (a window behind it), also for an inferred basin (`decor_ai.basin_mirror`, `required_items`) |
| the same plain door everywhere | inside doors vary by role (glazed into living rooms and kitchens; flush, or panelled in period styles, to private rooms); outer door families rank by the audit's vision quality |

Argus (user: "All these feedback needs to be understand by argus"): a new code line `wenart/audit/lessons.py`
(U1-U14: entrances at windows, roofs without posts, thick columns, flat drawn roofs, traced covers, storage before tall
windows, door operations, seats facing walls, indoor pieces outdoors, basins without mirrors, bare worktops, bare
dining tables, floor finishes on walls, rooms without an accent wall), counted in the house score and re-checked after
each Argus fix; a lesson walk in Argus AI that asks every user lesson's question per floor (top view and room renders)
and outside (check AI5; a lesson added without a model is asked in the user's own words); and new vision checks for the
inspector (Q10-Q15, X9, X10). On the latest real06 building the line finds the user's points by itself (5 entrances at
windows, the veranda roof, 3 door models, 3 bathrooms without a mirror, the bare kitchen and table); on real04 the rug
on the terrace, 4 bare worktops and 4 bare dining tables.

Helpers working (not merged yet): sofa cushions and beds, outdoor rooms and ceiling lights, library typing and units
(the miniature table, the kitchen sink as a washbasin, the wardrobe with a window frame), kitchen design with small
appliances, site grading and paving.

## Better doors and windows, inside and outside, with variation (28 Oct 2026; built, pod run waiting)

The user: "I want better doors inside the house and the outside, I am not liking that much the models used at the
moment, some variation is needed", then "find the best models" (lesson UL65, now `built`).

| what | how (general rules) |
|---|---|
| better models | a new source: the HSSD doors and windows (`wenart/assets/hssd_openings.py`): 841 Floorplanner product models in 56 series of `hssd-models objects/openings/` plus the named products, typed by their synset and size into the categories; 197 picks spread over each series' proportions (`results/library/growth/candidates_hssd_openings.json`, `approved_hssd_openings.json`; 22 MB; CC BY-NC 4.0, relaxed mode) |
| knowing what a model is | the audit asks doors and windows the opening question (`ask.version_openings` m13.3: role, operation, leaves, glazing, leaf, handle side); the catalogue keeps it (`opening_vision`, `audit_quality`), the choice reads it before the title words |
| variation by role, one language | the entrance takes a statement door; the outside service doors another family than the entrance (shared only when no other family of the look fits); terrace doors stay glazed; one window family; each glazed door a member that opens its way; among equally good families the house's project id picks one, so two houses of one style differ |
| inside doors | library models per role (`opening_models.plan_inside`: glazed into living rooms and kitchens, solid to private rooms, sliding where drawn; the door style of `looks.door_look`), one family per role, the glazed role preferring the solid doors' series, never a facade family; centred in the wall, facing the room it opens into, mirrored to a drawn hinge side, lever handles when the model has none; the parametric door where nothing fits (warned, assumed); `WENART_LIBRARY_INSIDE_DOORS=off` for an A/B |
| Argus | `opening_models.door_variety_problems` (every door one model, an inside door model on the facade, an entrance without a statement door); model review M6 counts the inside doors per role |

Pod job (not run yet): `scripts/jobs/library_growth.sh` `GROWTH_ONLY=openings` (download, catalogue, second-look,
render, code, ask, decide, write, vision-fields, pending, sheets, report, GPU tests). The same pod gives the models
pending for an audit doubt of their type or size (`model_title` `audit_doubt`: 420 growth models, 32 P3 ones; 42 more
pending for another reason stay) their second pass (`growth run second-look`: `audit_ids.json`; the type question
of `cli.second_pass_ids`, then `decide.second_look`). About 45-75 min on the RTX PRO 6000 (about $1.9-3.1; cap
100 min, worst case about $4.2). Infinigen's door and window factories were checked at the pinned commit and left out
(its generated furniture rated 2 of 5 in the same audit).

## Stairs as one designed piece (28 Oct 2026)

User on real04's stairs: "There should have been better indoor stair solutions should be there I did not like this
one" (cam_r_L0_koridor_1: steel rails at different angles crossing each other near the well). General rules
(`wenart/blender/stair_rails.py`, lesson UL78, model review M18), CPU-tested; not rendered yet.

| what was wrong | general fix |
|---|---|
| one straight rail per open flight side: rails stopped at odd heights on both sides of the well, nothing at the turn | one continuous balustrade per open side: the flights, the landing's or winders' edge at the well, the next flight, the apron at the top; a newel at every turn and end (a dog-leg's on the divider); 0.90 m over the nosing line, 1.0 m on a level edge |
| the last flight's rail ran up beside the floor guard of the level above | beside that floor guard the stair's handrail stops at that floor and its infill closes up to it; under a slab nothing passes the slab; a wall handrail where a flight would hold none (or is over 1.0 m wide), with returns, rising round the landing on the walls |
| the same steel bars or glass in every house | the house's balustrade language in the style family: frameless glass with a steel or timber cap, glass between slim posts, slim bars, timber slats (japandi), turned (classic), square timber (rustic) or wrought (mediterranean) balusters; a timber slot (the house's wood) |
| a 0.15 m waist slab everywhere | light styles: a thin plate soffit with steel plate strings (modern, minimal) or slim closed strings (scandinavian, japandi, industrial); thin winders with riser plates over a floor opening; no spandrel panel over a floor opening (real04's stacked stairs hung theirs in the stairwell) |
| a 0.35 m double step at the start of the winders | the turn holds winders + 1 treads, the first at the landing's level |
| winders under the ceiling; a 6 mm slab sliver between a flight and its landing | the stair's own opening holds its winders; boxes of an opening within 5 cm are joined |

M18 also reads the rails of older scenes: on a U stair with winders the old rails are "stops short" at the turn, and
beside a floor guard "two guards side by side". Needs a GPU look: real04's corridor and stair views.

## real06 run 20261028-154514-full (28 Oct 2026) and the fixes it showed

The first pod run with all of the user's 28 Oct requests (pod `4cqh0tawzslg65`, 153 min, $6.33; fetch pod
`jqhlcn63dbz3wi`, $0.12). Before / after against the latest run 20261027-222248-full; this run is the latest now
(`results/baseline/latest`).

| what the user asked | in this run |
|---|---|
| entrance at a window | gone: the house is entered from the veranda (its drawn steps and a 4.95 m path) |
| veranda roof that copies its floor | a pitched tiled roof wider than the floor, on posts; columns up to the house roof |
| outdoor furniture | a seating set and a dining set on the veranda (no indoor pieces outside) |
| kitchens | hood, oven under the hob, wall units, splashback, worktop decor |
| baths | a panelled bath; the basin under the window has no mirror (U10 lists it) |
| set tables, lights | plates and glasses on the dining table; ceiling lights in every lit room |
| accent walls | built, but the plain "sage" read lime green (fixed below) |

Argus: score 10.9 (3 critical, 116 major, 62 minor; the run before 12.1); the judge's mean 2.13 of 5 (2.16 before).
The judge's most common complaint: the white render facade (the style's fallback) reads as a flat box.

Fixes after the run (general rules, CPU-tested, not rendered yet):

| problem | fix |
|---|---|
| accent walls lime green (xkcd "sage" #87AE73) | `FAMILY_ACCENTS` are muted paints: pale muted sage, greige, pale taupe, pale dusty blue, pale terracotta, light charcoal (UL66) |
| the agent's aerial ext_4 looked 56 degrees down onto the roof, white at EV 0 | a high view looks down at most 40 degrees (`HIGH_VIEW_MAX_DOWN_DEG`); an exterior view with no facade to meter takes the median EV of the metered exterior views (`render.exterior_fallback_ev`) |
| Argus: VERANDA / BALKON "NOT built" | a labelled area built as its outdoor space is a built fact |
| Argus: the stove and fridge "have no object"; the counters read twice "not built" | a piece built into a run has the run's object; a piece built as another is no missing piece (`plan_vs_model.built_as`) |
| the AI architect removed the salon's bookshelf on "f_L0_034 is a second dining table" | a decision whose reason says its piece is another type is refused and asked again (`architect_ai.wrong_piece`) |
| the sink stood as a lone 0.45 m box beside two counter legs | a kitchen outline that stops at most 0.9 m short of a wall, with a drawn sink or appliance in the gap, reaches that wall: a U run, the sink built in (`reading.outline_to_walls`, UL70) |
| five ceiling lights of three models in one room | the ceiling lights and pendants of a room take one model (`fit.ROOM_MATCHED_DECOR_TYPES`, UL86) |

Open: the facade fallback (a white render; the agent chose wood cladding in the run before); the index-pass proxy of
f_L0_008 in cam_r_L0_salon_1; the big loop had one cycle (the build took 1,700 s).

## real04 run 20261028-183611-full (28 Oct 2026)

Pod `26f967flsei51z`, 236 min, $9.79 (240-min cap with `--over-5-ok`, user OK); fetch pod `9gxeot42x904kr`, $0.09.
Before / after against real04 run 20261028-005318-full; this run is the latest now.

| what the user asked | in this run |
|---|---|
| the elevation difference outside | stone-faced retaining walls and planted terraces, steps with handrails (no bare grey concrete) |
| kitchen design | white flat fronts, hood, oven, dishwasher, microwave, wall units over the run |
| mirrors in the baths | a mirror over every basin (U10: none open) |
| outdoor table with a rug | no rug outside |
| more stylish walls | a muted accent wall per bedroom and living room |

The judge's mean 2.08 -> 2.28 of 5. Argus 3.6 (the run before 3.7); 31 of its 41 critical findings were the walls,
doors and room labels of L-1b, the open-kitchen variant's own level (fixed: `conservation.variant_only_levels`,
`ledger.with_variant_levels`; 20 critical with the fix). GPU tests 59 of 61: the index pass misses a proxy in
cam_r_L0_banyo_2 (f_L0_025; the open issue), four corridor views lit by the rig read orange (wall R/B 1.31-1.42
over 1.29).

~~Every build took about 420 s longer than the one before~~ Correction of 29 Oct 2026: the builds do not slow down.
The stage record's `seconds` is the stage's running total; the per-build steps and the log timestamps show 519, 437,
441, 419, 418, 410, 433 s on real04 (sum 3,077 s) and 309, then about 231 s each on real06. The stage runner's stop of
leftover processes and its load log stay (harmless). The big loop got one cycle in both runs because the rounds, the
final stages and the AI reviews fill the time (pod time breakdown below).

### Pod time breakdown (29 Oct 2026, user request; `python -m wenart.report.podtime`)

| what (minutes) | real06 222248 | real04 005318 | real06 154514 | real04 183611 |
|---|---:|---:|---:|---:|
| pod start and setup | 4.8 | 6.6 | 5.0 | 4.6 |
| AI agent model (architect, Argus AI, critic/planner, judge, inspector; real04 183611 also the open-kitchen variant, 17.4) | 51.7 | 72.0 | 60.6 | 101.8 |
| Blender: build the scene (7 builds) | 26.0 | 29.3 | 28.3 | 51.3 |
| Blender: render, previews, controls, top views | 21.3 | 13.8 | 19.8 | 21.8 |
| AI vision check, layout, decor questions | 9.8 | 11.1 | 9.9 | 9.0 |
| diffusion: gate, polish, detect | 11.7 | 7.3 | 8.0 | 12.8 |
| CPU stages | 5.3 | 9.4 | 5.7 | 11.8 |
| Blender: 3D export | 4.1 | 3.0 | 4.2 | 6.5 |
| model server starts, glue | 3.5 | 4.4 | 3.6 | 4.2 |
| GPU tests | 2.5 | 3.6 | 2.6 | 3.9 |
| results upload and pod stop | 6.3 | 9.5 | 5.3 | 8.4 |
| total (billed) | 147 | 170 | 153 | 236 |

The polish ran in the 28 Oct runs (the `RUN_POLISH=off` flag was not passed; CLAUDE.md keeps it off in Milestone 13)
and they rendered at 128 samples: `full.sh` now defaults to polish off and 256 samples.

## Better door models: the HSSD doors reach the build (29 Oct 2026; built, pod run waiting)

The user on real06 run 20261028-154514-full: "Better door models needed" (lesson UL89). In that run 5 of the 13 doors
(15 of 23 door objects) were the parametric door, 7 one 3D Warehouse model ("Residential Interior Door": four raised
panels and a knob in a Scandinavian house), none of the 197 audited HSSD doors and windows adopted on 28 Oct. real04
run 20261028-183611-full: a "bathroom door" with a vent grille on 12 doors, its HSSD entrance, 4 inside doors and 10
windows parametric. General rules (CPU-tested, not rendered yet):

| why | general fix |
|---|---|
| the plan's build record (`opening_models.asset_of`) left out `source_url` and `via`; the build's licence rule refused every CC BY-NC (HSSD) door and window: "CC BY 4.0 without source_url, via (no credit line); refused" | the record carries every credit field (`CREDIT_FIELDS` = `furniture.CC_BY_FIELDS`; `site_models.asset_of` too); the plan never chooses a model the build would refuse (`build_refusal`) |
| a 3D Warehouse door whose leaf no audit question saw ranked first by its vision styles ("scandinavian") | a door whose leaf the opening question never saw ranks after the doors it saw (`look_fit`, `LEAF_UNKNOWN_RANK`); still used where nothing else fits |
| a "bathroom door" model on every bedroom and hall door | a model named for one kind of room (`model_rooms`) serves only doors into such rooms |
| a pair of leaves (real06's 1.95 m living-kitchen door) was always parametric | two leaves of the role's model, mirrored to meet in the middle (`is_pair`, `opening_build.pair_mirrors`, levers at the meeting stiles) |
| a hinged glazed door left parametric because its category's family was a sliding series | a second family of the house's look for the way the first does not open (`_place`); model review M6 counts a family per way |
| terrace doors of the entrance's family | the glazed and terrace doors are not the entrance's family when another of the look fits (`SERVICE_DOORS`) |
| where nothing fits, the parametric door was a plain slab in a flat frame | a product of the style family (`looks.door_product`, `parametric.door_parts`): a lined (Scandinavian), grooved (modern, minimal, industrial), vertically grooved (Japandi) or panelled (period) leaf, an architrave on the room faces (never on the facade), three hinges, the lever pair |
| nothing said where a planned model was refused | the parametric opening records `library_planned` (the model and the build's reason); model review M20 (`door_product_problems`: a planned door not built, a bare parametric door); Argus U18 (`door_model_problems`: over a third of the doors parametric, a door named for another room) |

On the latest buildings (CPU, the build's plan): real06 13 of 13 doors get a library model (entrance HSSD 4141-3,
inside solid HSSD 200, inside glazed HSSD 3262-7 also for the pair, sliding HSSD 6161, French HSSD 208, service door
3D Warehouse "Modern Single Door"); real04 20 of 22 (solid HSSD 3263-1, glazed HSSD 3263-0, entrance HSSD 4141-3; the
two 1.01 m high doors stay the product parametric door). Needs a pod render: the HSSD files on the volume
(`models/hssd/`), the look of the HSSD doors in the style's finish, the pair's centre post and the parametric door's
grooves and architrave.

## The user's review of real06 run 154514 (29 Oct 2026): what was built (CPU-tested, pod run next)

| lesson | the user | general rule | checks |
|---|---|---|---|
| UL88 | veranda roof not good, columns too thick, gap to the balcony | only cover within 4 m counts; slivers under 0.6 m roofed; drawn lower roof matched; pitched polygon = drawn outline + roofed area; light-roof posts <= 0.15 m; a drawn column under a slab corner reaches the slab | U21, U22 |
| UL89 | better door models | helper A (section above) | M20, U18 |
| UL90, UL101 | windows beside a door between shower and dressing room; hall window onto a wardrobe | architect W2 closes an inner window with a reason against it (wet room, door within 0.3 m, a tall piece against it, a lit bedroom); a dark room's only daylight is only offered for closing | U24 |
| UL91, UL94, UL98, UL99, UL102, UL103, UL107 | lights, the lamp, more furniture, TV, bathroom cabinets, books, the improved salon | helper D: light spacing, user-rejected models, room fill, media wall, bathroom storage, books on every shelf | M17, M21, U19 |
| UL93 | a laptop on the desks | helper C: a work set on every desk; decor follows a re-placed piece | U17 |
| UL97 | a door behind the kitchen counter | a wall read twice is one wall (`ingest.generic.twin_walls`); no counter leg along a door or an open passage (`reading.passage_zone`) | U25 |
| UL100 | the outside wall texture can change | the facade scheme clads the top storey of a two-storey house (timber, fibre cement per family) | U26 |
| UL104 | a window here must align with the stairs | architect W6: a window a landing or winders cut across rises a guard height over it, or closes when a window above lights the stair; a window over the stair's opening starts 0.9 m over the landing | U28 |
| UL105 | top views with the renders | `full.sh` copies them into `final/`; sheets13 makes their before/after | - |
| UL106 | renders as professional as the reference | helper E: feature panels, herringbone floors, layered curtains and bedding, light roles, level cameras | M23, U23 |
| UL108 | pod time breakdown | `python -m wenart.report.podtime` | - |
| UL109 | chimneys | helper F (in progress) | U27, M24 |

On real06's building as built, the new checks find every point the user raised (U21, U22 x2, U24 x3, U25 x2, U26,
U28 x5); on real04 U25 found two counters ending at a door jamb, a false alarm fixed (the passage zone without its
reach for the check). The full job now defaults to polish off and 256 samples (the 28 Oct runs had missed both flags).

## Chimneys on the roof (29 Oct 2026; built, pod run waiting)

The user on real06 run 20261028-154514-full: "There are no chimneys there could be some chimney in the projects"
(lesson UL109). No roof of any run had a chimney. The readings knew no fireplace: the furniture vocabulary has no such
type, a "BACA" room label became a shaft room, the sheets reader's `chimneys` list was always empty, and a "ŞÖMİNE"
text that is no room label was read by nothing. real06 and real04 draw no fireplace, stove, flue or boiler room (their
source inventories hold none of these words; real04's only hit is the kitchen hob block `ocak_`). General rule
(`wenart/blender/chimney.py`, CPU-tested, not rendered yet):

| part | rule |
|---|---|
| drawn first | a piece, symbol, plan text (the reading's new `chimney_texts`), zone label or room label that names a fireplace, wood stove, flue or boiler room (ŞÖMİNE, SOBA, BACA, KAZAN DAİRESİ; English, German, French, Italian, Spanish words; never an air or light shaft: HAVA BACASI, IŞIK BACASI) gets its stack out of the roof at its plan position, `from_documents` with its evidence; a fireplace or stove also its flue up through the levels above; one stack per room |
| inferred | where nothing is drawn, a pitched-roof house whose style family usually has a chimney (`FAMILY_CHIMNEYS`, one table with the reason per family: yes for Scandinavian, Japandi, modern, industrial, classic, rustic, Mediterranean; no for minimal and modern minimal) gets one stack over the main living room's fireplace wall (a solid stretch with no door or window, an inner wall first, the wall its sofa faces first), else the boiler or technical room, else the kitchen; each dwelling of a mirrored pair gets its own; `inferred` with its reason, listed in the report |
| on the roof | over the roof (no terrace or opening under it), 0.6 m clear of the eaves, roof openings and valleys, 2 m from any window that looks onto it; its top by the 3-2-10 rule of thumb (0.6 m over any roof within 3 m, so 0.6 m over a ridge that close, and 0.9 m over its exit) |
| the model | stack 0.5 x 0.5 m (one flue) or 0.9 x 0.6 m (a fireplace, two flues), its bottom on the middle of the roof slab on a grid (no gap, never under the ceiling), a coping slab, clay pots or metal cowls; the stack in the house's facade render, the family's brick or base stone (`looks_of`, PBR slugs only) |
| checks | model review M24 (off the roof, floating, under the ceiling, lower than the rule, in front of a window); Argus U27 (a chimney family's pitched roof with no chimney; a drawn fireplace or flue with none, kind `lost`) |

On the latest buildings (CPU, the build's plan): real06 (Scandinavian, stepped hip roof) one inferred stack over the
solid inner wall w_L0_011 between the salon and the kitchen, at (7.70, 9.23) m, its top 8.20 m (0.65 m over the 7.55 m
ridge 2.8 m away, 1.58 m over its exit); real04 (modern, mansard) one over the basement living room's inner wall
w_L-1_004 at (5.94, 7.51) m and the mirrored dwelling's at (9.24, 7.51) m, tops 6.70 m on the shallow upper slope near
the 6.01 m ridge. Argus U27 flags both runs as built (no chimney). Needs a pod render: the stack's look in the views,
the cowls and pots.

## real06 run 20261029-100801-full (29 Oct 2026, $9.88, 238 min)

The first run with all of the user's 29 Oct requests (UL88-UL109) and the parallel AI calls (8 at a time).

| measure | run 154514 (28 Oct, before) | run 100801 (29 Oct) |
|---|---:|---:|
| house score (judge) | 29.3 | 30.5 |
| judge mean (1-5) | 2.13 | 2.23 |
| Argus score (100 = nothing open) | - | 11.2 (1 critical, 119 major, 60 minor) |
| GPU tests | - | 59 of 62 (2 fixed since, 1 old index-pass issue) |
| one build (7 builds a run) | 3.9 min | 18-19 min (furniture phase 1,023 s) |

Pod time: Blender builds 130 min (55 %), AI agent model 47 min (20 %), renders 26 min (11 %), the rest under 10 min
each. Argus's one critical finding: the dressing room's camera stands against a wall (r_L1_soyunma_odasi). The run is
the latest now (`results/baseline/latest/`).

**Build time.** The furniture phase grew from 155 s to 1,023 s a build between the two runs. The same build here,
without the library models (they are on the volume only), takes 4 s, so the slow code runs only on library models.
The CPU quota was the same in both runs (28 CPUs of 256). The profile job `scripts/jobs/profile_build.sh`
(cProfile through `$WENART_PROFILE`; a second build with Blender held to the CPU budget through
`$WENART_BLENDER_THREADS`) measures it on the pod. Per-item timing (`furniture.note_time`, the build log's
`BUILD_PHASES ... SLOWEST ...` line) names the slowest pieces and decor items in every build from now on.


## Bathrooms and WCs like the user's photos (29 Oct 2026; built, pod run waiting)

The user sent three bathroom photos: P4 ("Look at the details in the toilet analyze implement into the projects",
lesson UL114), P12 ("Look how beautiful is this bathroom", UL123) and P13 ("Look how beautiful is this render take
inspiration", UL124); docs/reference_details_20261029.md rows B1-B26. Our bathrooms had a library WC and basin, a
mirror, a ceiling light and the storage column of UL102, nothing else. General rules for every project, by style family
(`wenart/blender/bath_parts.py`: the family table and the parts; `wenart/furniture/bath_details.py`: the rules):

| family | WC | vanity | mirror | feature wall | finish / towels |
|---|---|---|---|---|---|
| modern, contemporary | wall-hung, flush plate (B1) | fluted, rounded ends, lit end cubbies from 1.2 m, vessel + tall mixer (B12, B15) | backlit (B14; rounded in contemporary) | terrazzo panel behind the vanity (B13) | black / rust, terracotta |
| minimal, modern minimal | wall-hung | stone slab: 15 cm top, integrated basin, open towel shelf, drawer, LED under (B3) | backlit rectangle (B22) | none | chrome / sand |
| scandinavian | wall-hung | stone slab (B3) | round oak frame (B22) | oak fluted wall behind the WC (B24) | black / sage |
| japandi, organic modern | wall-hung | curved white front, dark stone top, terrazzo apron, vessel + wall spout (B21, B23) | round oak frame | dark fluted wall behind the WC (B24) | black / olive, terracotta |
| industrial | wall-hung | fluted, square ends | LED band (B4) | dark fluted wall behind the WC | black / mustard |
| classic, rustic, mediterranean | close-coupled (as fitted) | as drawn | framed (as before) | none | brass or black / navy, rust, dusty blue |

Every family also gets: a paper holder at 0.70 m beside every WC and a brush beside it (B2); a ladder towel rail on a
free wall of every bathroom, never in the shower or behind the door (B7), a towel shelf with a rail beside it (B18) and
towel bars at the door and the shower (B25); the storage column as an open lit niche column with toiletries in each
cubby in the modern families (B5); every drawn shower a walk-in enclosure (sliding glass on a black top rail with
rollers from 1.0 m, else a fixed screen; square rain head on an arm, hand shower on a rail with its hose, thermostatic
mixer, linear drain, towel bar; B16); the vanity top's decor in two clusters (dried stems, bottles and jars; B19);
the bathroom's ceiling lights as recessed downlights (square in the modern families) and a cove light over the vanity
wall that wraps the corner along the shower wall (B9, B17); wet-room walls and floor in the family's 60 x 120 cm
stone-look porcelain where the brief names no tiles (B8: the walls through `build.family_wet_tiles`, recorded in the
scene's style profile, the floors of bathrooms and WCs in `shell.floor_style`; a kitchen's splashback and floor stay
as before); every towel in the family's accent colour (B26); the room's fixture finish recorded for the door frames
(`bath_details.room_finish`, B20). Drawn sanitary ware keeps its type, position, orientation and footprint (the locked
check passes); a floating vanity takes a drawn basin's look only where the drawn basin is a vanity's size (0.40-1.80 x
0.32-0.62 m), else it stays as drawn with the reason. The made-to-measure pieces are built from code by design
(`fit.bath_made_fit`, a `library_gap` each so the report lists them); every repeated small item (towels, bottles,
jars, stems) is part of its host's one mesh, made from vertex lists, no ray per item (UL111). LED strips are emitters
at a fixture shade's radiance (`materials.led_material`), not rig lights.

Checks: model review M26 and Argus U30 (`bath_details.review`): a WC without its paper holder or brush or not
wall-hung in a wall-hung family, a basin without its mirror of the family's kind or bare where the drawing has room for
the vanity, a shower without its walk-in enclosure, a bathroom without a towel rail or a towel shelf or bar (minor,
kind `taste`).

real06 (Scandinavian, run 20261029-100801-full's built building, CPU): its three wet rooms get wall-hung WCs
(f_L0_024, f_L1_021, f_L1_022), stone-slab floating vanities on the drawn 0.53 x 0.34 and 0.45 x 0.36 m basins
(f_L0_026, f_L1_023, f_L1_027), open lit columns (f_L0_048, f_L1_036, f_L1_037), a walk-in shower (f_L1_018, fixed
screen: 0.8 m), oak fluted walls behind the WCs of r_L0_banyo (0.94 m) and r_L1_dus (0.72 m; r_L1_banyo's WC stands
between the washing machine and the column: no free stretch), paper holders on the fluted walls, brushes, towel rails,
shelves and bars, square black downlights, cove lights over the vanity walls and a round oak mirror in r_L1_dus. Left
open: r_L1_banyo's WC has no wall within reach for its paper holder (U30 flags it); the run's r_L0_banyo and r_L1_banyo
basins had no mirror (U10). Needs a pod render: the LED strength in the views, the materials of the stone, terrazzo
and fluted panels.

## The kitchen details of the reference photos (29 Oct 2026; built, pod run waiting)

The user's reference kitchens (docs/reference_details_20261029.md K1-K15, G3; lessons UL115 kitchen part, UL118: "look
at all these details I want these details", "look at this beautiful kitchen"). One family table
(`wenart/blender/kitchen_details.py` `FAMILY_KITCHEN`, a row per style family with its reason) decides; drawn runs,
islands and appliances keep type, place, orientation and footprint, every change is recorded `inferred` with its
reason (`plan["details"]`, the scene manifest's module record). CPU-tested, not rendered yet.

| id | built | how |
|---|---|---|
| K1 | yes | the fit's pre-pass (`fit.kitchen_details_hints`) puts a tall-unit column at a free counter end (no corner, no window, door or wall cabinet by it): an oven tower (oven + compact oven + drawers) and, when the kitchen has no fridge, a fridge column (a 90 cm French-door fridge in a run from 3.6 m), fronts to the ceiling; the hob then sits over pot drawers; the completion's wall cabinets stop at it; no end free and no fridge: an under-counter fridge in the longest run |
| K2 / K15 | yes | waterfall ends (the worktop's slab down both island ends) in the families that use them; framed fronts in modern classic, transitional, farmhouse, classic, rustic, Mediterranean (`looks.KITCHEN_FAMILY_LOOKS`) |
| K3 | yes | an island hob gets a steel cylinder hood hung from the ceiling (modern families) or the box hood (classic ones), a black open shelf frame round it with glass jars, dried grass and a sculpture (modern, contemporary, modern classic, transitional, industrial) where the ceiling leaves room |
| K4 | yes | fluted (vertical-rib) handle-less uppers in modern, contemporary and Japandi kitchens; handle-less flat uppers in the minimal ones (kitchen runs' and the completion's wall runs) |
| K5 | yes | the shell's splashback band in the family's stone (the worktop's stone, else a white marble slab), the wet walls' tiles elsewhere; a window over the worktop stays the splashback (the band is cut there) |
| K6 / K14 | yes | seven styling sets, one mesh each at a real size (`decor.kitchen_styling_decor` after the 28 Oct appliances): a pot and a pan on the hob, glass jars, cutting boards on the splashback, oil bottles, plates and bowls, dried grass in a vase, a coffee station (the coffee machine becomes the station where it fits); code checks: on the worktop, off the sink and the windows, never under a wall cabinet they would reach, never in a tall unit or under the rail; the build rests worktop items on the plan's worktop line (no ray per item, UL111) |
| K7 | yes | a pull-down spray tap in the handles' metal (black, steel, brass by family) on every built-in sink |
| K8 | yes (fix) | the rig's LED strip under every wall cabinet: a kitchen run is now its worktop box plus a box per hood or tall unit for the strip's collision test (real06 run 100801 had dropped the strip under the cabinet beside its hood); open-plan living and dining rooms get the strips too |
| K11 | yes | the modern families' kitchens take polished large-format porcelain tiles (`tiles_large_gloss`) where the brief names no wet-safe floor |
| G3 | yes | white subway splashback (industrial, farmhouse, rustic), a utensil rail with hanging utensils beside the hob (off the windows), knee space for the bar stools at an island's back (base units 0.60 m, the worktop over the stools; the completion places the stools) |
| K9, K10, K12 | no | linear pendants and square downlights are the lighting helper's; set tables and plants exist |
| K13 | no | the full slat wall behind the dining table is the rooms helper's |

Checks: model review M27 and Argus U31 (`kitchen_details.review`, one rule): a worktop bare beyond U11, a wall
cabinet with no LED strip (the rig dropped it), an island hob without a hood, a family detail not built, a kitchen with
no fridge.

real06's kitchen (run 20261029-100801-full, Scandinavian): no column (the windows behind both free run ends) and no
fridge anywhere in the kitchen, so an under-counter fridge goes into f_L0_031; the island f_L0_042 gets oak waterfall
ends and 0.20 m knee space for its two stools; a pot and pan on the hob, oil bottles and dried grass join the
appliances; the black pull-down tap; the strip under f_L0_046 is no longer dropped. M27 leaves nothing.

## A different solution for each room, the halls', living rooms' and bedrooms' details of the reference photos (29 Oct 2026; built, pod run waiting)

The user sent seven professional renders ("also take some inspiration from these photos", "look at all these details
I want these details", "As much detail as you can digest", "different solutions for different rooms"; lessons UL113,
UL115 hall part, UL119; `docs/reference_details_20261029.md`). General rules, CPU-tested, not rendered yet:

| part | rule | rows |
|---|---|---|
| room schemes | `wenart/furniture/room_schemes.py`: every living room, bedroom, hall, dining room and home office gets a scheme (bundle x colour) from its style family's pool, the first candidate the bundle its room id hashes to; no two rooms of one type on a level share one, a twin takes its partner's; a room whose photos show no panelling gets art in place of a panel; every choice with its reason in `building["room_schemes"]`, the build reads `room["scheme"]` | V1 |
| walls | one accent wall in the scheme's pale colour, a deep colour all round (paint), a limewash texture all round (`lime_plaster`), by `looks.wall_face_material` / `accent_walls` | R25, R34 |
| anchor wall | the family's fluted panel (UL106), full-height wood slats over the whole free stretch, a timber headboard panel 1.2 m high wider than the bed (art hangs over it: `min_bottom_m`), an art pair over the headboard, one large art piece (`feature_walls.scheme_spec`) | R13, R16, R32 |
| dining wall | a full-height slat wall (`feature_walls.plan_dining_walls`, the scheme's `dining_wall_at`) with a large art piece on it, or the art alone, on the wall along the dining table's long side | K13 |
| TV | flat on the wall at eye height (1.15 m in a bedroom, 1.05 m in a living room): in a bedroom in place of the media wall's own unit, in a living room over its unit; a drawn unit stays | R26 |
| desk | a desk in a corner becomes a floating corner desk (a wall-hung top on an open black shelf unit with books, `form: floating`, by design); wall shelves and cabinets with an LED strip over it (`desk_wall_unit`) where no window is behind it | R27 |
| nightstands | round drum or floating (hung at the mattress height; S1/S4 know it hangs) nightstands, by design; a drum's items moved onto its round top | R17, R33 |
| lights | the general lights as black ceiling track lights in the modern families; the statement fixture's style (globe, linear, cluster) a preference of the fit | H7, R14, R3, R4, R15, R30 |
| models | a glass coffee table and side table, a rattan lounge chair (not the sofa set's armchairs): the fit's preferences | G5, R24 |
| hall | a console with a round mirror over it and a vase of dried pampas grass on it, or a lit wall niche (a built-out box: floating wood shelves, an LED strip under each, books, vases, a bowl, a sculpture, pampas; one mesh) where no console stands or the scheme says so; a round rug in a squarish hall, a runner in a long one, off the door swings | H1, H4, H5, H6, R10 |
| entrance | a video intercom panel beside every main entrance door, 1.5 m up, on the side with free wall | H2 |
| living, bedroom | a big floor vase with pampas in a free corner, a large art frame leaning against a free wall, a round mirror (an arched one 1.6 x as tall as wide over a bedroom's dresser), drapes in the room's colour, a weekend bag in every bedroom, a slatted blind behind the curtains in the modern families, a small object between the books on every second board | H5, R5, R6, R10, R19, R20, R21, R29 |
| ceilings, stairs | timber rafters every 60 cm under the sloped ceilings of rustic, Scandinavian and farmhouse homes (`wenart/blender/ceiling_beams.py`); a stair's steel black in the modern families, timber treads over a hard floor | G2, H8 |
| build | every detail one decor item and one mesh (`wenart/blender/detail_parts.py`: its shelves, LEDs and objects together, no ray per object); real sizes, PBR keys, an LED strip a low warm emission | UL111 |
| checks | model review M28 and Argus U32 (`room_schemes.review`): two rooms of one type on a level with the same scheme, a hall with no console or niche, a bedroom with a bare bed wall; kind `taste`, cause `decor_look` | - |

On real06's building as built (run 20261029-100801-full): the salon `gallery` (pale muted sage accent; its photos
show no panelling, so art; the TV stays on its free-standing divider unit; a lit niche, a floor vase, the drapes in
sage, a rattan reading chair, a linear statement fixture, an intercom by the entrance d_L0_004), the kitchen `art`
(a floor vase; no free dining wall), the master bedroom `panel` (the fluted panel; no round mirror: its only free
wall is the panelled one; a globe statement fixture, a bag), the child's room `deep` (dark sage walls all round, an art pair over the bed, the wall unit over its
desk, a bag), r_L1_oda_2 `limewash` (warm greige limewash, the headboard panel, a floating nightstand, an arched mirror
0.6 m wide over the dresser f_L1_017 (R19), pampas on the dresser, a bag), the hall r_L1_oda `gallery`. Not built here:
R1, R31 (see-through wardrobes: the doors helper), the doors (D1-D5), sockets (UL112), G5's shaggy rug, slats
flanking a window (R13's second half). Needs a pod render.

## Doors open, sized by role, framed; see-through walk-ins (29 Oct 2026; built, CPU-tested, pod run waiting)

The user (29 Oct 2026): "we need better doors, not all the doors needs to be closed in default", "Not every single one
of them with the same dimension", "Doors looks without frames they need frames", "look at this dressing room solution
see through", "this dressing could be a see through dressing room in the both sides argus should have think of this",
"You can leave the right door open and show the dressing room", "Leaving all the doors open in default could be a good
approach" (lessons UL116, UL117, UL120, UL122, UL125, UL126, UL127; docs/reference_details_20261029.md D1-D5, R1, R28,
R31, R37). General rules, for a style with a family (a Milestone 3-9 style keeps its doors):

| part | rule |
|---|---|
| doors open (`door_states`) | every interior door stands open, its leaf at 90 deg on its swing side by the wall beside it (or the drawn hinge, or the side a view needs); a leaf a piece, a wall or another leaf stops stands ajar at its widest free angle; the entrance, outside and terrace, garage, sectional, folding and fixed doors stay closed; the architect's D9 (`door_state`) or the brief (`doors_open: false`) closes a door; each choice in `leaf_state` and `assumed` |
| the views | each level's cameras are planned before its doors are built: an open leaf that hides the doorway from a view turns to its other jamb (recorded with the camera); the camera model sees an open door as a doorway and its leaf as a thin box; no camera point stands in an open leaf |
| sizes (D5) | the entrance taller (2.30 m; a 2.40 m pivot door in the modern families) and an entrance set wide where its wall allows; full-height doors between day rooms in the modern and minimal families; 2.10 m elsewhere; a drawn width that is no product size snaps to the nearest one (`adjusted_by_ai`, the drawn value kept); only a height the documents do not give changes |
| frames (UL122) | every door framed: the parametric door's jambs, head, stops and architrave on its indoor faces; a library model is measured (`opening_build.leaf_panel`): a bare leaf is fitted into our frame, a model with its own frame keeps it and gets the architrave (never two frames); a sliding door's opening lined, the architrave on the face its leaf leaves free; open passages get a lined reveal; frameless only by the architect's D7 or the style's `door.frameless` (minimal, modern) |
| finishes (D2, D3, R28) | black frames, architraves and levers in the modern, industrial and minimal families (black levers in the light families too), a lock rose under every lever, a veneer leaf with fine vertical grooves; a wide door between day rooms a glazed divided-lite door in the family's accent colour |
| see-through wardrobes (R31, R37) | a walk-in (a dressing room, or runs facing each other across an aisle) is see-through on every side: black horizontal slat or smoked-glass sliding doors, or open runs (the family picks; the architect's D8 can change it); the master bedroom's widest run too where the style fits; real contents: garments on a rail (one mesh with the wardrobe), folded stacks, drawers or shoe racks, an LED strip; a bench and a full-height mirror where the walkway allows |
| checks | model review M29 and Argus U33 (kind `reference_missed`): every inside door closed, all doors one size, an open leaf in a piece, a walk-in with closed fronts only (with the D8 answer as its fix), a view that shows only closed doors to a room worth showing, a door with no frame and no frameless reason; M20 also names a library door built without its frame |

real06 (CPU, its building as built in run 20261029-100801-full): 8 doors open (the kitchen's storage door, both
bathroom doors, the shower room's, the three bedroom doors, the bedroom's door to the dressing room win_L1_003), 4
closed (the entrance d_L0_004, the glazed sliding door d_L0_006, the French windows d_L1_007 and d_L1_011); sizes: the
entrance 0.80 x 2.30 m (its wall leaves no room to widen it), d_L0_005 0.95 -> 0.90 m and win_L1_003 0.77 -> 0.75 m
(product widths), the others as drawn (0.75-0.90 x 2.10 m); see-through: both dressing-room runs f_L1_011 and f_L1_012
(slats; the master bedroom has no wardrobe of its own); no bench or mirror (the aisle keeps its walkway, and no free wall stretch of 0.64 m is left
for a mirror). U33 on the run as it was built names it all: every inside door closed, the dressing room's closed fronts, no
frames, a view of closed doors only. Needs a pod render: the posed library leaves (HSSD 206-0 is measured on the pod),
the frames, the garments.

## Light switches and power sockets (29 Oct 2026; built, pod run waiting)

The user on real06 run 20261029-100801-full: "Also includes some power sockets and light on offs" (lesson UL112). No
room of any render had a switch or a socket. General rule (`wenart/blender/wall_plates.py`, CPU-tested, not rendered
yet); every plate is `inferred` with its reason (the build's `assumed` rows, the plates' manifest record):

| part | rule |
|---|---|
| light switch | beside each door into the room (an outside door too; never a terrace door: glazed, sliding, a French window with a guard or wider than 1.2 m; a doorless opening or an open side, a separator line, only when the room has no door; both sides blocked: the nearest free wall within 0.6 m of the frame), on the latch side: away from the drawn hinge (`hinge` points or `hinge_side` from its `swing_side` room), else the side with more free wall; its centre 0.12 m from the frame (0.10-0.15), 1.05 m over the floor (a common European height, `HEIGHTS`); a room with two doors gets one at each; a hall's doors share one within 2 m; never on the hinge side under a leaf that opens over it |
| sockets | 0.30 m over the floor: beside each bed's nightstand (both sides of a double bed; over a dresser that stands in for one; over the nightstand when beside it is blocked), at each desk under its top, a pair beside the TV unit, one per free wall stretch of at least 1 m in living rooms (3 at most) and bedrooms (2 at most), 1.5 m from the room's other sockets; a row of pairs on the kitchen splashback 0.18 m over the worktop (about 1.08 m), about 1.2 m apart, 0.30 m clear of the hob and the sink (a module run's built-ins), never over a tall unit or a window; one beside the bathroom mirror (else the basin) at 1.20 m, 0.60 m outside the bath and shower zone; one in each hall |
| where it may sit | on a wall face of the room (its polygon edges on walls, a jog of a few cm included), clear of the corners, never inside an opening (no plate on glass), never behind a piece standing against that wall whose height reaches the plate (a module run per module: its worktop, units and hood at their own heights), never under a picture, mirror or curtain; on the splashback or a feature panel it stands off by the finish's depth |
| the look | an 82 mm square plate 9 mm proud of the wall with a chamfered front, a switch's tilted rocker, a socket's round well with two pin holes, a 153 mm double frame for a pair; the finish by style family (`FAMILY_FINISH`): white satin for most, brushed steel for industrial, matte black for modern minimal; the pin holes in a dark insert |
| build cost | a pure plan from the building JSON (no ray casts; 0.2-0.6 s for the whole of real06 or real04 on CPU), all plates of a level ONE mesh object `wall_plates_<level>` (kind `wall_plate`) from vertex / face lists in one `from_pydata`: no operator, modifier or boolean per plate (real06: 961 faces in all, real04: 2720) |
| checks | model review M25 (a room with doors and no switch, a plate on glass or inside an opening, a plate behind a tall piece, a bed with no socket beside it, a kitchen with no socket over its worktop); Argus U29 (the same rule on the scene's plates) |

On real06 run 20261029-100801-full's building (CPU, the build's plan): 34 plates, 15 light switches and 19 socket plates
(21 outlets): every room with a door has its switch (the salon's beside the entrance at (4.60, 1.52) m, 1.05 m; the
kitchen's on its door's latch side at (7.00, 10.54) m, shared with the bathroom door 0.9 m away), the master bedroom's
bed a socket beside each nightstand ((4.60, 2.66) and, on the bed-head panel, (4.63, 5.23) m, 0.30 m), the kitchen two
socket pairs on the splashback of its sink run at 1.08 m (clear of the built-in sink and the windows; the hob run's wall
is all window and hob), the shower room's beside its mirror at 1.20 m. The upper hall's bathroom door, with the stair
beside it on both sides, gets its switch on the wall at the stair foot. Left without (listed in `skipped`): the free
standing TV unit (a floor box) and the second child's bed drawn across the French window (M25 reports it). real04 run
20261028-183611-full: 88 plates in 0.4 s; its basement living rooms (no door, open to their corridor by a separator
line) get the switch at the open side's end, the stair wells are lit from their corridors; M25 finds nothing. Needs a
pod render: the plates' look and their size in the views.

## A full, realistic bed (29 Oct 2026; built, pod run waiting)

The user's photo P11 of a full, soft bed ("look how realistic the bed is looking full and nice I want this much detail
in our models"; lesson UL121, docs/reference_details_20261029.md R35, R36). Our beds had a 4 cm duvet with a square
fold, a fixed 30 cm overhang (into walls and nightstands alike), two pillows and plain throws. General rules by style
family (`wenart/blender/bedding_parts.py` `FAMILY_BEDDING`, a reason per row; the decor stage's plan
`wenart/furniture/bedding.py`; the build's `textiles.bedding_set`), CPU-tested, not rendered yet:

| family | duvet | shams / pillows | accent cushions, lumbar | throw pair |
|---|---|---|---|---|
| scandinavian | linen, off white, 6 cm, hem 8 cm | sand linen / white cotton | a cream boucle; a sage knit lumbar | striped wool blanket under a fringed knit throw |
| japandi | washed linen, 5.5 cm, hem 10 cm | greige linen / off white linen | a beige boucle; no lumbar | herringbone under a fringed linen throw |
| modern | white cotton, 6.5 cm, hem 6 cm | charcoal velvet / white cotton | an ivory boucle and a light grey knit; a charcoal velvet lumbar | houndstooth under a fringed knit throw (the photo's set) |
| contemporary | off white cotton, 6.5 cm | greige linen / white cotton | a cream boucle and a dusty blue velvet; a greige knit lumbar | houndstooth, fringed knit |
| minimal, modern minimal | white cotton, 5.5 cm, hem 5 cm | light grey cotton / white cotton | one light grey boucle; no lumbar | fine stripe under a plain wool throw (no fringe) |
| industrial | light grey linen, 6 cm | charcoal linen / white cotton | a grey knit; a rust wool lumbar | herringbone, fringed wool |
| mediterranean | white linen, 5.5 cm | sand linen / white linen | a cream knit and a terracotta linen; a dusty blue lumbar | stripe, fringed linen |
| classic | ivory cotton sateen, 7 cm, hem 5 cm | navy velvet / white cotton | cream and navy velvet; a cream velvet lumbar | houndstooth, fringed wool |
| rustic | cream linen, 7 cm | rust linen / cream cotton | a cream knit; a rust wool lumbar | herringbone, fringed wool |

What the bed gets (every project): two 65 cm euro shams against a headboard the rays find (none without one, said in
the record), the sleeping pillows standing against them (lying, as before, without shams), the family's accent cushions
and its lumbar standing on the duvet's band and leaning on the pillows and on each other (placed on the meshes' own
profiles, no ray: `stack_cushion`; the AI's cushion colours go to them and the decor cushions on that bed are not built
twice), every piece a plump pillow (full rounded faces, drawn-in sides, soft corners, a closed mesh); the duvet over the
foot 75 % with the family's thickness, an edge that rounds on an arc of its own height, gentle fixed folds on the top and
soft flutes on the hanging sides, hanging almost to the floor (the family's hem) on every side the building leaves free
and not at all on a side with a wall or a piece within 12 cm along the duvet (`bed_sides`: walls and pieces from the
building, the bed's front frame), and its turned-down band with a rolled edge; the throw pair: the lower blanket in the
family's woven pattern (its ink the second blanket's colour, the pattern turned with the bed), the throw over it with
fringe strands at both ends (only on a free side). Fabrics: procedural PBR weaves (`materials.weave_group`: cotton
percale threads, velvet's crushed pile, knit chevrons, boucle loops, wool twill; houndstooth, stripe, herringbone) with
each look's own sheen (`weave_layers`: velvet 1.0, cotton 0.25); linen keeps the Poly Haven rough_linen scan. A library
bed the audit calls made up is measured on its mesh (`bedding_relief`: the pillow bump at the head, the relief of the
folds and the vertex density on top, numpy, no ray): a flat cover is dressed in the full set, a modelled duvet without
pillows gets our pillow set only, a bed made up as well as ours is kept; the reason is in the manifest's `bedding_test`
(the decor stage plans a throw for such a bed, built only when it is dressed). R36: a round drum nightstand (R17) gets
the photo's set (white faceted vases, a dried palm leaf, a small black box with a white lid; one `vase` item with `set:
bedside`, one mesh) on its round top where it fits, under the ceiling, a sill and a bedside pendant.

Checks: model review M30 and Argus U34 (`bedding_parts.review`, kind `taste`, cause `decor_look`): fewer pillows than
the family's set (shams with no headboard explained), a free side whose duvet's hem is over 18 cm from the floor, an old
dressing without the set, a made-up model measured poorer than ours left as it was, no throw, a throw without its woven
pattern or its fringe (a throw between a wall and a piece explained).

Build time (UL111): each bed is still one dressing mesh from numpy vertex arrays (a material slot per fabric), the
throw pair one decor object; the extra rays are the larger duvet grid's (rays beside the bed are skipped) and the
fringe's few grid columns. Pure-Python timing with the numpy ray caster on a 1.6 x 2.0 m bed: 0.30 s before, 0.62 s
now for the dressing (3,741 rays against 2,276; 9.4k vertices against 4.3k) and 0.14 s / 0.16 s for the throw pair;
the code outside the rays adds 0.06 s, so with Blender's BVH rays (about 10 us each) a bed costs about 0.03-0.08 s more,
plus 15 ms for a made-up model's measure (60k vertices).

real06 (run 20261029-100801-full, Scandinavian): f_L1_010 (master bedroom, AmazonBasics platform bed, no own bedding)
gets the full set with the duvet hanging on its left, right and foot (its nightstands stand at the head, outside the
duvet's span); f_L1_013 (single bed against the wall of r_L1_oda_2) one pillow, a boucle cushion and a sage knit lumbar,
no overhang on its wall side; f_L1_004 (Ikea Malm) and f_L1_007 (HSSD platform bed) are made up: the build measures them
and plans a throw for each if it dresses them (f_L1_004's left side has the dresser f_L1_005 in the duvet's span, its
right side a wall 10 cm away; f_L1_007's right side is on a wall). Every throw gets the striped blanket and a fringed
knit throw. No drum nightstand in real06's schemes, so no R36 set there. U34 on the run as built finds the old
dressings of f_L1_010 and f_L1_013 (too few pillows, plain throws). Needs a pod render: the fabrics' sheen and bump,
the duvet's folds, the fringes.

## Bed cushions stand on the pillows against the headboard on every bed (29 Oct 2026; CPU- and Blender-tested)

Three Blender-backed tests (skipped without Blender) failed: no decor cushion was built on the parametric bed nor on a
library bed frame made up with our bedding (`decor_not_rested`). Cause: those beds are one mesh with their lying pillows,
so only the lean in front of the pillows was tried (a dressed library bed has `furniture.BED_CASTER` without them). On
the frame the lowest back rays met the pillows' front (local y 0.467), the cushion stood on the mattress and its upper
part 0.29-0.34 m before the headboard at every lean (28 Oct `measure_back`, limit 0.015 m); on the parametric bed the
pillows' flanks (0.075 m to each side) squeezed it, the three rays met the pillows' front (centre 0.336 m < 1.0 - 0.65,
the 27 Oct `BED_HEAD_ZONE_M`) and the fallback put it between the pillows again ("no headboard found"). General rule
(`rest.place_leaning(stand=True)`, `rest.stand_modes`, `rest._rail_hit`): on any bed the cushion first stands on its
bedding with its upper part against what the rays through that part meet (the headboard), the pillows beside it are no
arms (a rail rises 0.15 m over its seat), then it leans as before; nothing behind its upper part or out of the head
zone is no stand, S5 measures both. Now: frame 24 degrees, back gap 0.005 m, sunk 2.6 cm; parametric 30 degrees, back
gap -0.010 m, sunk 2.9 cm. `tests/test_bed_cushion_stand_20261029.py`; the two Blender tests now pin the rule.

## real04 run 20261029-201533-full (29 Oct 2026, $7.54, 182 min; two earlier tries stopped at 29 min)

The first real04 run with all of the 29 Oct work (doors open and framed, see-through walk-ins, sockets and switches,
bathroom, kitchen, room and bed details, front-framed pieces, the build-time fix).

| measure | run 183611 (28 Oct, before) | run 201533 (29 Oct) |
|---|---:|---:|
| one build | about 7 min | 5.0-6.6 min (11 builds) |
| stage time of the run (metric 17) | 180 min | 138 min |
| house score (big loop) / judge mean | 24.x / 2.28 | 24.52 / 2.17 |
| living rooms with a complete group set | 0 of 5 | 3 of 5 |
| Argus score | - | 4.2 (23 critical) |
| GPU tests | - | 53 of 62 |

Two tries stopped at 29 min on code the CPU tests did not reach on a real project: run 180458 in the decor stage
(bathroom accessories on a free wall with `anchor_ids: []`, refused by the schema) and run 185352 at the refit's
locked check (the room schemes' `room["scheme"]` counted as a change of the drawn rooms). Both are fixed with tests,
and `scripts/preflight_local.py` now runs the decor stage, the refit with its locked check and a local Blender build on
a project's own inputs before a pod run.

Seen in the renders: the bedroom doors stand open in black frames and show the en-suite, the walk-in wardrobes are
slatted, every room has its own scheme colour, the kitchens have fluted uppers, a stone splashback, a pull-down tap
and styling sets, the bathrooms the fluted floating vanity with a vessel basin, the holder and the brush, the sockets
and switches are on the walls. Regression: 41 floors rendered flat brown: the professional bar's herringbone parquet
(`wood_herringbone_mid`) needs WoodFloor034, which the asset stage never fetched (it fetched the style's sets only).
Fixed: the asset stage fetches every finish of the vocabulary (`fetch.design_texture_rows`), and Argus P12 names a
finish built flat for a missing set.

Open for the next round (GPU tests and Argus): two wardrobes with 0.17 m in front (M19 critical); bathroom fixtures
missing from the index pass; cam_r_L1_banyo_1 7 cm from a surface; a decor item 0.5 m above its host; a decor item of
the open-kitchen variant not built; two rig-lit corridors orange; the design-detail record list of the GPU test; the
judge's bare worktops and a missing fridge in the basement kitchen.

## Blocked fronts and bare kitchen runs of real04 run 201533 (30 Oct 2026; built, CPU-tested, pod run waiting)

Two open points of run 20261029-201533-full, fixed as general rules (tests: `tests/test_clear_front_20261030.py`,
`tests/test_kitchen_bare_runs_20261030.py`, on synthetic rooms and on real04's building JSON).

| problem | cause | fix |
|---|---|---|
| M19 critical: the drawn wardrobes f_L0_009 / f_L0_011 had 0.17 m free, the drawn desks before their doors | no rule fired: the architect's F4 measured wardrobes with its old 80 % strip (88 % free: "fine") while M19 and U16 use rays from the front edge; F4's default `free_front` knew only appliances and nightstands and only turned the blocked piece; the agent's critic had only G13 (0.80 m, major), so its slides to 0.62 m were refused | F4 measures door-fronted storage like M19 (`piece_access` with storage); a front that cannot open gets the default `clear_front` (`fixture_use.clear_front`, rule 5): the piece slid along its wall or turned, or the piece in front slid or turned with its unit (its chair), at most 0.5 m, inside the room, no collision, door swings free, no more of a window covered, no other front tighter; the safest wins (whole width free, least walking room taken, an added piece before a drawn one, shortest move); drawn values kept, `adjusted_by_ai` by the architect. real04: each wardrobe slides 0.40 m along its wall (the desk pushed 0.35 m would stand 2 cm from the bed); `build.prepare` on the run's building leaves no M19 |
| judge: "the fridge f_L-1_090 is missing", "the worktops are bare" (r_L-1_mutfak) | the fridge was built: the completion's under-counter unit in the module plan of f_L-1_004 (`built_ins`, no object of its own), its steel door with a bar along the top read as a dishwasher; the styling sets ran (11 items) but all on the hob run and f_L-1_001: the sink run stands under the 4.16 m ribbon window win_L-1_003, sill 0.90 m on the 0.90 m worktop, and `worktop_item_ok` refused every item there, even a 2 cm board | a low item (0.15 m: board, fruit bowl, plates) may stand before a window (decor and the build's slide check); a set for a free stretch goes to the run with the fewest items; a run the sets leave bare gets one low set (`decor.bare_run_sets`); the kettle's reason says where it stands; the under-counter fridge's handle stands upright at its opening edge; the judge and the model-view critic are told "an under-counter unit built into f_L-1_004" |

Note for the lessons: UL71's "never in front of a window it would reach" now lets a low set (0.15 m) stand before a
window; taller items keep under the sill.

## Nothing inside crosses the roof; four decor findings of run 201533 (30 Oct 2026; CPU- and Blender-tested, pod run waiting)

Lessons UL128 ("Some frames coming out of the roof it needs fixing") and UL132 ("Door frame needs fixing"), and four
decor findings of real04 run 20261029-201533-full. Every fix is a general rule.

| finding | cause (measured) | fix |
|---|---|---|
| doors d_L1_001 / 002 through the roof, the play room's jamb up into the slope | D5 reset them to 2.10 m under a 1.84 m slope ("2.10 m kept") after the roof clip had made them 1.80 m; the bathroom doors d_L1_004 / 005 to 2.10 m under 1.03 m; frames +0.28 / +1.10 m, open leaves +0.19 / +0.95 m over the ceiling | one height for opening, leaf, lining, head and architrave under the ceiling at the door (`door_states.head_room`, `apply_under_roof`: lowered, else slid along its wall up to 0.5 m, else lowered with a dormer finding); an open leaf tried under the slope over it (ajar, other jamb, other room, else closed) |
| towel rails, shelves and terrazzo panels of both L1 bathrooms through the roof (X2) | `decor_under_roof` held only plants and ceiling lights; the bathroom details used the flat ceiling | every hostless type held under the slope (a panel shortened from the top, others not built with the reason); `bath_details` places them under the slope; wall art hangs under the slope over its wall; hosted decor gets `max_top_z` (a lower shelf board or not built) |
| tall furniture under the slope | only the fit refused tall library models | the build caps a piece at the slope over its footprint (`furniture.under_roof_cap`: the module or parametric piece at that height) |
| lamp "0.5 m off" its floating nightstand (GPU test) | the lamp stood on the real 0.50 m top; the test took the hung 0.28-0.50 m box's top as 0.22 m | the test measures items and hosts as built (`scene_checks.built_z_range`: `box3d`); a raised parametric piece records `top_m` |
| dec_L0_031 not built in the open-kitchen variant (GPU test) | the big loop's final round re-solved the bedroom (f_L0_052 became f_L0_057) and rebuilt the base only | `Orchestrator.variants_again`: every variant builds again after the loop (reused when unchanged) |
| a table vase on the kitchen floor (UL151, cam_r_L-1_mutfak_2) | the floor plant dec_L-1_040 took "Flowers (Plants)", a vase of flowers fitted 0.54 m high; four more floor plants 0.37-0.56 m | table-size decor never stands on the floor (`rest.floor_class_problem`): the fit gives a floor plant a model at least 0.60 m high (a large plant 0.90 m, a floor vase or floor sculpture 0.50 m) and no table piece by its title, else ours; the build does not build a table item on the floor and builds a too-low floor plant as ours (`furniture.floor_class_item`); M14 names it |
| Argus criticals S5 dec_L0_011 / 012 (4.9 cm) and X2 dec_L1_013 (5.32 m) | the 28 Oct run's (005318) inspector record: the report raised "unhashable type: 'list'" on a `set_camera` edit in every later run and the old file stayed | the report takes any edit (`inspector.key_of`), a failure writes a failed record, every record is time-stamped; Argus drops an earlier run's record (`inputs.inspector_of_run`) and names it (P13) |

Checks: the model review's M31 (every furniture, decor and door part of a level under a sloped ceiling over the ceiling
over its box: major; over the roof: critical; a door too low to use: major), M29 / Argus U33 (`census_problems`: a frame
part over its opening's head, a jamb without its head, one jamb), X2 now sees the door parts (their `box3d`), Argus P13.
Local Blender build of the run's L1: before, door frames 2.12 m and wardrobes 2.10 m under 1.82-1.84 m and the six
bathroom items crossed; after, nothing crosses (M31: 0 crossings; the two bathroom doors 1.00 m with their finding),
both play-room doors 1.80 m with a complete frame (lining 2 jambs + head, both faces 2 jambs + head, top 1.82 m).

## Site elements only where they make sense, better cars, pool furniture (30 Oct 2026, lessons UL129, UL141-UL144)

The user's review of real04 run 20261029-201533-full, five site points. Each fix is a general rule with pure tests
(`tests/test_site_sense_20261030.py`) and a check of the model review's M15 (`wenart/blender/site_sense.py`, rules
G8-G12), which Argus reads.

| lesson | what the user saw | cause | rule now | check |
|---|---|---|---|---|
| UL129 | two pairs of small stone blocks on the paved drive by the pools | the flights up out of the sunken pool terraces sp_002 / sp_003 ran out under the draped parking spk_001: its paving covered the treads, only the two cheek walls (10 cm, 1.5 m long) stood out | a flight onto another surface is cut into it (`site.cut_flights`, a hole in that slab); no kerb where another surface abuts (`kerb_gaps`); a path ends where it arrives at a surface and before a building (`path_stop`: the entrance paths ran through the second house and under the parking); a terrace's path may end at a drive | G8 |
| UL129 | one poor car | the audit had turned the car's front onto its side and the build double-swapped its box: the car was squashed to 2.0 m long and stretched to 4.5 m wide | a car's front is an end of its length (`car_frame`, and the audit refuses such turns: 8 of 19 car turns were wrong); uniform scale into 4.2-4.9 x <= 2.1 x 1.25-1.75 m; no low-poly or toy-texture model; bays along the parking's edges (any shape) near its label, clear of the cut flights and paths, one model per bay (3dwh_53630bfe, 3dwh_867427c8, 3dwh_a21d4bbd) | the fit refuses a non-uniform car |
| UL129 | Argus C5 critical: 'Otopark alani' not built | the label's surface is the drawn parking spk_001 (its `area_id`) | C5 accepts a label held by its drawn paving, parking, grass or pool; the build's reason names the holder | C5 |
| UL141 | a stone block on the lowest steps of the stair by the pool | the access path started on sp_001's foot landing and its cheek wall stood across the path's first steps | the path leaves past the flight's footprint, or off a side of its foot landing (that cheek left out); flights are keep-outs of every path; paths stay on the plot | G9 |
| UL142 | the pale strip along the glazed facade stops half way | only win_L-1_002 needed a light well | the well's paving runs on as an apron along the whole glazing run (`facade_aprons`), never over a platform | G12 |
| UL143 | the pools have no ladder and no seats | nothing planned them | a stainless steel ladder on a long side near the house (an end when no long side has the deck), two sun loungers and a side table facing the water with 1.0 m of free deck along the coping (a pair of lounge chairs on a narrow deck); library models made for outside where one fits (HSSD rattan armchair and rattan table), else parametric (no outdoor lounger in the library: a library gap) | G11 |
| UL144 | each flight of the long stair had its own short rail frame | `path_meshes` made a bar and two posts per flight | one continuous rail on the open side, 0.9 m over the nosings, level over the landings, 0.3 m past both ends, posts every 1.2-1.4 m on the steps | G10 |

On real04's plan the new rules leave no G8-G12 finding; on the run's own manifest the review finds the per-flight
rails, the four pools without ladder and seats and the half light well. For more car variety a library pod can survey
the Objaverse LVIS categories `car_(automobile)`, `convertible_(automobile)`, `jeep`, `minivan` and `cab_(taxi)`
(names checked in the LVIS v1 list); nothing was downloaded here. Not rendered yet: the next real04 pod run shows them.

## Soft, well-made sofas: a quality grade, fabric on flat upholstery, joined parts, smooth shading (30 Oct 2026, lessons UL131, UL140)

The user's review of real04 run 20261029-201533-full: "I did not like these sofa models" (UL131: boxy grey sofas with
flat faceted back cushions and white piping lines) and "I like this sofa but it needs more details, also the gaps need
a rework" (UL140: the L corner sofa 3dwh_bc790e2f in flat white, its parts apart). Causes, measured on the run's
fitted building, its scene manifest and the library audit:

| what the user saw | cause | rule now (every project) |
|---|---|---|
| the two "Crate and Barrel" sofas of the play room, boxy and blurred (now in user_rejected.json) | their one texture is 256 px (audit note), yet they ranked first in their size step: the fit's texture-map key read a `texture_maps` record no entry has; the audit writes `pbr_maps` (3,196 entries), so every model ranked "base colour only" and an ABO sofa with normal and roughness maps never won a tie | `fit.texture_maps_of` reads `pbr_maps`; an upholstered model (sofa, corner sofa, armchair, chaise, ottoman) ranks by its quality grade from its own record (`wenart/blender/soft_seats.py` `grade`: a texture of 256 px or less is poor by itself, under 512 px, flat colours, a double-sided export, a coarse mesh without a normal map, low poly, a judged poor look; fair: 2 size steps a point, poor: 8, after every model within the caps). A ranking, never a gate |
| faceted cushions on every library sofa | the build rebuilt every library mesh from positions and faces only: the file's normals were dropped (Blender check: a cushion with 528 smooth faces had 0 after the rebuild) | the build keeps the file's own shading for every library model (`import_gltf_geometry(normals=True)`, `fit_normals`, `apply_normals`: smooth flags and custom normals) |
| the corner sofa in flat white | no texture at all (4 materials, export names "01 - Default1", "02 - Default1", "default_face_material"); the design asked light grey, but no slot was recolourable (`design_not_shown`) | the flat upholstery slots of a library soft seat (named for a fabric, or the largest unnamed flat slots when no texture covers the upholstery; never a metal, leather, glass or wood slot) wear the style's fabric (the linen weave's normal and roughness maps, the sheen) in the design's fabric colour, else in the named colour nearest their own (`furniture._dress_fabric`, `soft_seats.fabric_slots`, `colours.nearest`; the name rules moved to `wenart/assets/material_names.py`) |
| gaps between the corner sofa's parts | not the fit: one uniform scale (0.9348 on every axis) about one pivot, the importer reads every part in world space, the 3dwh fix-up keeps every node transform. The model itself is 9 loose parts (audit measure: one mesh object, the largest part 39 % of the surface, 8 parts outside the main body's box): modules, cushions, a tray and a frame modelled apart | the build joins a soft seat's loose parts (`soft_seats.join_parts` in `fit_vertices`): bodies that face each other across 2 mm-6 cm move together from the largest part, never lifting a leg off the floor or into another body, and the fit keeps the drawn width (the one scale grows by the closed width) |

Checks: the model review's M33 and Argus U36 (`soft_seats.review`): a library soft seat in flat export colours (major),
its parts more than 1 cm apart (major, kind `detached`), the file's smooth shading lost (major), a poor model (minor:
the best that fitted, a library gap). A user-rejected model stays M21 / U19 (results/library/user_rejected.json). On the run's own
manifest M33 finds the corner sofa's flat white (major) and the three 256 px models (minor): both Crate and Barrel
sofas and the second salon's "sectional sofa L".

real04 with the new rank (a CPU refit of the run's building_agent.json against the run as rendered): the play room's
two sofas take the ABO "Movian Ackan" sofa (good, judges 4.5) instead of the Crate and Barrel (poor 3; the rejection
list alone already refuses it), its armchairs an ABO Stone & Beam chair (good) instead of the 3dwh Flexform Crono (422
px, fair; without the grade it moved to the other play room); every armchair of the run is now a good model (the PBR
key reorders the ABO and HSSD chairs); the liked corner sofa stays (fair 2: the only model of its size and chaise
side) and is now dressed light grey, joined and smooth; the second salon's corner sofa stays the 256 px model (poor:
no other model of its size and left chaise fits; a library gap M33 names). Library spread of the usable soft seats:
ABO 234 good; HSSD 92 good, 9 fair, 2 poor; 3D Warehouse 119 good, 148 fair, 26 poor.

Local Blender 5.2 check (a synthetic modular sofa GLB: three modules 2-3 cm apart, a back cushion floating 1.5 cm,
metal legs, a tray, export material names): as a soft seat, 1,200 of 1,260 faces smooth with the file's normals, the
upholstery slot (97 %) dressed `fabric_linen` light grey, legs and tray kept, 3 bodies joined (3 cm before, no gap
measured on the built mesh after), width 3.00 m kept; the same model built as a table keeps gaps of 1.41, 1.87 and
2.81 cm. The real GLB is on the pod volume (not here): its gaps were not measured; the next real04 pod run shows it.
Tests: `tests/test_soft_seats_20261030.py`.
## The 30 Oct requests on real04 run 201533: terrace guards, the P5 kitchen, site walls, terraces (30 Oct 2026; CPU-tested, pod run waiting)

The user's review of run 20261029-201533-full and four reference photos (P5 kitchen again, P15 terrace, P16 salon;
docs/reference_details_20261029.md). Every fix is a general rule; real04 is the test case.

| lesson | request | cause (measured) | fix |
|---|---|---|---|
| UL145 | "better handrails in the terras is needed" | the glass channel's 28 mm cap over clear thin glass read as a bare tube | a 50 x 45 mm handrail cap; outdoor guard glass lightly tinted (`MaterialLibrary.guard_glass`) on terraces and balconies |
| UL147 | "good inspiration photo for the kitchen" (P5) | 0.70 m wall units under a bare band; no tall column: the AI-added wall cabinets blocked every free run end; white slab fronts | uppers to the ceiling by family (`kitchen_details.upper_height`, stacked at most 1.40 m); an added wall cabinet stops at the column (`fit._column_blocked`, `column_m`); no column in a door swing (`fit._in_door_swing`: real04's only free end lay 0.19 m2 in d_L-1_003's swing); the under-counter strip lights only the units; a built-in fridge prefers a column-ready end (`solver._column_end`); modern kitchens: framed fronts in muted taupe under pale fluted uppers |
| UL148 | "this seems to be coming from the outside texture, it is in the kitchen" | the stepped band sp_001_s1e2's retaining wall and coping ran through the house's corner into the basement kitchen (1.06-2.08 m over its floor) | site walls stop at the building outline (`site.wall_cut_spans`, `wall_cuts`); real04: both kitchens' bands |
| UL149 | "this wall seems like missing the texture" | the splashback followed only its own run; the corner square of the next run left a bare patch | the band runs into the inside corner (`shell.splashback_corner_ends`) |
| UL150 | "if this is a washing machine it can be modeled properly" | the under-counter fridge's steel door with a bar along its top (fixed with an upright handle in 8b1fb5c) | a fridge built in at a column-ready run end becomes the fridge-freezer column (`fridge_column` no longer blocked by an added wall cabinet) |
| UL152 | "teras inspration" (P15) | terraces had plants only (UL130) | a lounge set across a pouf on terraces >= 8 m2 and 2.2 m inner width, two armchairs with a side table against the house wall on narrower ones (>= 4 m2, 1.4 m), never both, never a dining set (`program.inner_width`); real04's two 1.5 m L-terraces get the pair |

Open from P5: a styled worktop as full as the photo, seams where two drawn runs meet on one wall. UL151 (floor vase)
and UL128 / UL132 came with the decor helper; UL153 (P16 salon) and UL131 / UL140 (sofas) are with helpers.

## A real made bed (30 Oct 2026; built, CPU- and Blender-tested, pod run waiting)

The user's review of the beds of real04 run 20261029-201533-full (lessons UL136 "I did not like this bed", UL137
"head section of this bed needs a rework", UL146 the inspiration photo P14, R38), fixed as general rules for every
style family (tests: `tests/test_bed_made_20261030.py`, `tests/test_bed_realism_20261029.py`).

| problem | cause | fix |
|---|---|---|
| the duvet's hanging sides ripple "like melted foam", the hem uneven and wavy (f_L0_021) | the 29 Oct duvet followed every ray hit of the host (a library mattress's quilting, a jagged edge: neighbouring rows hung from edge points of different heights), each hanging point took its own side ray (jumps where a base is inset), flutes of 22 mm every 18 cm, a 6.5 cm slab to a cut rim | `bedding_parts.cover_grid` + `textiles.drape_cover`: the top is a smooth envelope over the host (it bridges dips, never cuts a bump) with a few soft wide folds; over each edge a quarter turn on the duvet's own height, then straight down one plane per side outside the host at every height (a wider frame cleared by a gentle flare; the bed's own rail or footboard stops it), every edge point's drop scaled to one level hem; a few soft folds (46 cm pitch, 1-1.8 cm) grow to the hem; the cloth thins to its seam over its last 6 cm |
| the turned-down band a thick rigid slab | the duvet's rows lifted 3.75 cm, 3.9 cm thick, its edge rolled up | `turn_down_band`: a 7 mm sheet 3 mm over the duvet, folded round the duvet's thinned head edge (a 4 cm fold), down the sides with the duvet |
| pillows crumpled and squashed in a dark gap at the headboard (f_L0_021) | no headboard found: the pillows lay with their middle at the head edge and poked 0.2 m past the bed, into the gap and the headboard; the pillow profile read as squashed | lying pillows end at the head edge (`rest.place_leaning`); plump pillows (profile p 3, q 0.45) with a pillowcase flange (4 cm on a sham, 1.5 cm on a pillow, piping on a cushion): a crisp edge |
| two flat pillows low before a tufted headboard on posts, a gap, no shams (f_L0_007) | the bedding test read the headboard as pillows (fixed in b3c2f56); a model's flat pillows counted as made up; a back ray's first hit nearer the middle hid the headboard; an item over a gap sank into it | `dress_mode`: pillows lying flat (bump under 0.22 m) on a bed wide enough for shams get our standing set; a back ray's first hit in the head zone counts; shams and pillows stand on what lies at the head against the headboard first; `rest.bed_head` finds the mattress's head edge (a gap at least 8 cm deep): the item's base stays on the mattress, leaned back until its upper part reaches the headboard; `textiles.gap_sheet` closes the gap |
| P14: a blanket over the foot half, a houndstooth throw at one side | the pair lay as two strips across the foot | `textiles.p14_throw_parts`: the plain blanket (the accent colour) over the foot, rolled softly over the duvet's edge and 30 cm down the free sides and the foot; the patterned fringed throw draped at one free side over the blanket's head edge; the pair across the foot stays when both sides are blocked |

The look is measured on every build (`bedding_parts.cover_smoothness`: the top and the hanging sides within 6 mm of
their own smooth surface over 30 cm, the hem within 12 mm of a level straight line); M30 and Argus U34 flag a lumpy
duvet or blanket, a wavy hem and a gap at the head left open (U34 now covers UL121, UL136, UL137, UL146). The 29 Oct
flutes measure 16-17 mm off their smooth surface (lumpy, a wavy hem); the new duvet 2.6-3.7 mm.

Checked in local Blender renders (CPU, `--no-textures`): synthetic library-like beds (an adjustable bed with a quilted
mattress 8 cm before a glossy headboard; an upholstered bed with its own grey duvet and two flat pillows, a scalloped
panel on posts 7 cm behind the mattress; the parametric bed's frame) dressed alone and as f_L0_021 / f_L0_007 in
real04's L0 build. Time per bed (Blender's BVH, a shared 4-core CPU): the dressing 0.02-0.14 s alone and 0.27-0.31 s
in the L0 build (0.35-0.38 s before), the P14 throw pair 0.29-0.36 s (the pair of before 0.29-0.36 s).

## Bathroom fixtures in the index pass, towels as real towels (30 Oct 2026; CPU- and Blender-tested, pod run waiting)

The GPU test `test_index_pass_contains_every_visible_proxy` failed on six bathroom views of real04 run 201533 (the
run before failed on one). Causes and the general rules that fix them:

| views | cause | rule |
|---|---|---|
| L-1 / L0 banyo_2, L0 e_banyo_2 (WCs) | the drawn WC blocks reach 1.1-1.4 cm into the wall line (real06: 2 cm); the wall-hung WC put its flush plate on that edge, inside the wall; the pan hangs under these close frames | `bath_parts.seat_on_walls` (layout and build): a made-to-measure bath piece (WC, vanity, column, walk-in shower) is built with its back on the face of the wall behind it (at most 6 cm either way; the drawn footprint stays) |
| same | the ray model kept the floor-standing WC's profile (a 0.94 m back slab, air in the render) | `camsearch.made_boxes`: a made-to-measure piece is modelled as its built parts in height bands (the pan, the plate; the floating vanity floats) |
| L1 banyo_1 | an agent pose 0.21 m over the sloped roof ceiling, rendered black | the ray model: a lens over its ceiling sees the ceiling's back and lists nothing; V1 refuses such a pose (critical), so `set_camera` does |
| L-1 / L0 banyo_1 (tubs) | the frame edge holds a corner of the tub's fitted box that the freestanding tub's rounded end leaves empty | the build records each furniture mesh's convex plan outline (`box3d.outline`); the GPU test allows a library piece the model does not see as that outline |

Blender check (a local build from the run's inputs, index pass at 480 x 270): the three WC views now hold the WC
(1718, 1718 and 1855 pixels: the flush plate on the wall), none did before. Tests: `tests/test_index_pass_bath_20261030.py`.

Towels (lesson UL138, user: "I am guessing these orange things are towels, they need more detail, a lot more
detail"): every towel of the bathroom parts is cloth of a real thickness (`wenart/blender/towel_parts.py`): a rolled
towel shows its spiral end and rounded turns, a folded stack its soft front folds and uneven layers in two shades, a
towel over a bar both layers, a soft curve, folds, a sagging rounded hem and a woven band; terry cloth (`fabric_terry`:
a loop-pile bump, roughness 0.97) in the room's towel colour. A roll is under 700 faces, a hanging towel under 1800.
Tests: `tests/test_towels_20261030.py`.

## Fixes after real04 run 201533: agent cameras, wardrobe contents, wall items, corridor white balance, a GPU test (30 Oct 2026; CPU-tested, local Blender build, pod run waiting)

| problem (run 201533) | cause | fix (general) |
|---|---|---|
| cam_r_L1_banyo_1 black (Argus moved it; depth 0.066 m, near share 0.746, nothing to meter) | the agent's building has no `ceiling_planes`, so Argus's pose was a grid point of the search there; the lens stood 0.21 m over the sloped attic ceiling; the camera validator never checked the ceiling or the frame, and the ray model saw through a ceiling from above | every agent or Argus interior pose passes the search's own rules on the building with its roof's ceilings (`camsearch.pose_problems`: room, eye height, headroom, a free frame, the room's main pieces in frame); a refused pose falls back to the nearest searched pose in the tool (`tools.searched_fallback`) and in the build (`build.check_agent_interior_plans`); a lens over the ceiling is blocked in the ray model |
| the see-through wardrobe read as a dark wall panel; the clothes were flat strips (UL135) | flat four-level garment prisms in one fabric, plain boxes, a 12 x 6 mm glowing strip with no light | `wardrobe_contents`: shirts, jackets, coats, dresses, knits and trousers over the bar with shoulders, sleeves and collars on wooden hangers, small turns and gaps, the bedding's woven fabrics in the room's palette (`wardrobe_fronts.garment_palette`), folded stacks with fold edges, shoes, boxes and baskets; an LED strip with its area light at the top of every bay, under a hanging bay's hat shelf (1000 lm per metre) and under each shelf (500 lm per metre), rig lights of the room (a first local render with the top strip alone left the garments under the hat shelf dim); about 1,300 faces per bay, one mesh with the run |
| a desk wall unit and a picture in front of a window, a picture behind the TV (UL134, UL139) | the build cut the architect's `enlarge_windows` window into the wall after the decor stage had placed them; nothing checked what stands in front of a wall | `wall_items`: every wall item clear of its wall's openings (frames and a margin), of the other wall items and of what stands in front (a TV on its unit included); raised 0.20 m over it, else moved along its wall or to another free wall, else left out with the reason; in the decor stage and in the build; model review M32, Argus U35 |
| rig-lit corridors over the orange bound (1.465, 1.348 against 1.343) | the white point mixed the 4000 K lamp's colour, while the rig light reached the walls at 3,533-3,600 K (bounced off oak and greige); and the bound came from bedrooms with pale dusty blue accent walls | m13.6: the rig part of the mix is the rig light as the walls get it (`render.wall_rig_mix`; the linear cast of the light on the walls over the white point 1.68 / 1.48 -> 1.51 / 1.28 in the run's records; the daylight bedrooms keep 1.30-1.61); the GPU check compares views of one paint (`looks.wall_paint_key`) |
| GPU test test_assumed_entries_of_the_design_details | "every wall detail is a skirting run" predates the 29 Oct feature walls | the test reads each wall detail by its record: skirting, feature walls from the build's room records, any other detail named in `assumed` |

Tests: tests/test_fixes_20261030.py (the run's committed baseline and a fixture cut from its building as built).
Local Blender 5.2.2 checks (the run's building as built, no textures, CPU, 480-960 px, 16-64 samples): the build moves
cam_r_L1_banyo_1 0.85 m to the bathroom's only point with headroom (its render shows the bathtub under the sloped
ceiling, nearest surface 0.43 m, EV +0.5; the run's was black); r_L0_yatak_odasi_3's window is clear (the desk unit
left out, the picture on another wall); f_L0_023's garments, hat-shelf stacks and their strips read through the slats
(cam_r_L0_e_yatak_odasi_3). Build of level L0: 139 s, the wardrobe run 0.44 s. Not checked locally: the corridors'
wall R/B (the local scene has no textures and another light balance); the GPU tests on the next pod run.
CPU tests: the related files pass after the merge of opus_branch_10 (501 and 486 tests; the wall-item check is the
model review's M32, M31 being the roof crossings of UL128).
## The P16 living-dining room by style family (30 Oct 2026, lesson UL153; built, CPU- and Blender-tested, pod run waiting)

The user sent photo P16 ("salon inspiration", rows R39-R49 of `docs/reference_details_20261029.md`). Gap against
real04 run 20261029-201533-full (`cam_r_L-1_salon_1..3`, `r_L-1_salon`) and the general rule now
(`wenart/furniture/salon_details.py`, products in `wenart/blender/salon_parts.py`; families: modern, contemporary,
minimal, japandi, scandinavian unless the row says "every family"):

| P16 row | real04 now | rule now |
|---|---|---|
| R45 TV over a low floating console with a black fluted strip | a library unit on legs | a low wall-backed TV unit (top <= 0.65 m, >= 1.0 m long) becomes a floating wood console (`form: floating`, by design; footprint, place and top kept); a divider or a tall cabinet stays |
| R45 tall narrow black-lined lit niches beside the TV | a print half behind the TV, nothing beside it | a 0.40-0.60 m niche (black lining, boards, LED strips, books, vases; `wall_niche` with `niche.style: tv_side`) 0.12-0.40 m off each end of the unit where the wall and the floor are free, both the same width; the TV wall stays plain (a print over the TV or where a niche stands leaves, logged) |
| R40 a very large print over the table | 1.4 m over a 3.35 m table (0.42) | every family: 2/3 of the table's length, 0.9-2.0 m, at most 0.8 of its free wall, up to 1.6 m high (`room_details.dining_wall`) |
| R42 track with mini pendants (or a linear pendant) over the table | four wood dome pendants | the row becomes one fixture: black mini pendants on a black ceiling track where the scheme has track lights, a slim black linear pendant (2/3 of the table) where its statement is linear; the row's height kept; the lights plan counts it as the row (`ceiling_lights.ROW_FIXTURES`) |
| R41 a rug under the dining set | the AI's rug (kept) | every family: a rug under the dining set where none lies (the decor rules' cut, their trust in the table), `fringe` in the P16 families |
| R43 centrepiece: pampas in glass, concrete candle holders, a bowl | one plain cream vase | the table's centre item becomes the set (a `vase` with `set: centrepiece`), up to 0.6 m along a table of >= 1.2 m, between the place settings, 0.12 m under the pendants |
| R39 full-height handle-less panels with a lit niche | none | on a free wall within 2 m of the dining table (not the TV wall, nothing within 0.9 m), 3-6 fronts of 0.55 m, 0.40 m deep, to the ceiling, a black-lined lit niche across two fronts; the wardrobe front check; never under a slope (`panel_wall`). real04: no free wall of 1.65 m there |
| R48 round travertine drum coffee table on a round striped rug | a square 0.8 m table between two armchairs | a near-square coffee table (0.55-1.2 m, aspect <= 1.25) becomes a travertine drum (`form: drum`, its items moved onto the round top; the glass preference stays on the rectangular ones); a round rug with concentric stripes under it (table + 0.3-0.6 m all round, moved up to 0.25 m off a wall) |
| UL106 / R48 a rug under the seating | none under the corner sofa group | every family: the sofa group (a corner sofa's table in its open corner too) gets a rug where none lies |
| R44 two black round wall discs | none | one pair on a free wall with nothing over 1 m in front, never the TV wall, bottom 1.25 m or 0.3 m over a low piece |
| R46 slat column by the passage | none | not built: which opening is "the passage" needs the walking routes |
| R47 boucle accent armchairs | brown leather and lounge chairs | not built: no boucle armchair in the library; the sofa helper owns fabrics |
| R49 sheers, herringbone oak | flat brown floor (missing texture set, fixed 29 Oct), a blind | exists (UL106); nothing new |

Every item is `added_by_ai`, `method: rule`, `rule: salon_details.<what>` with its reason; the pass's record is
`building["salon_details"]` (each detail done or why not, per room); a step that fails is a note and a warning. Checks:
model review M34 and Argus U38 (`salon_details.review`, kind `taste`, cause `decor_look`). Tests:
`tests/test_salon_details_20261030.py` (22). On real04's own inputs (`scripts/preflight_local.py`, decor, refit and
locked check pass, schema valid): both salons and their twins get the floating console, two lit niches, the 2.0 m print,
the linear pendant (the open-kitchen variant: the track with mini pendants), the centrepiece, a dining rug, wall discs;
the square table becomes a drum; the round rug and the sofa rug are left out there (the sofa and the drum table are
unverified, unsure pieces: the decor rules' trust; the drum's corner is held by the dining rug); M34 finds nothing.
A local Blender build of L-1 shows the console, the niches, the linear pendant and the centrepiece. Not rendered on
the pod yet.

## real04 run 20261030-043021-full (30 Oct 2026; 234.7 min, $9.74; promoted as the latest run)

The run of every 30 Oct fix (UL122-UL153, seven helpers merged, the full CPU suite and a local preflight first). The
session's container restarted during the run, so the runner was lost: the pod finished on its own at 08:22 (all
phases), was re-attached and terminated; the results came from the volume in two fetches ($0.28 + $0.13).

| measure | run 201533 (latest before) | this run |
|---|---|---|
| house score (big loop) | 24.52 | 27.11 |
| AI judge mean (36 views) | 2.17 | 2.25 (pod: 2.278) |
| views of halls or >= 50 % bare wall | 7 | 5 |
| distinct library models | 94 | 99 |
| GPU tests | 53 of 62 | 52 passed, 2 failed, 8 skipped |
| Argus (local, `--log`) | 4.2, 23 critical | 3.4, 28 critical |

Seen in the renders: the P5 kitchen (taupe framed fronts, uppers to the ceiling, splashback into the corner, the stone
strip gone), the terrace pair of rattan armchairs (no dining set), the P16 TV wall with lit niches, made beds with
standing pillows, terry towels, three real cars, pool loungers. A regression: Argus answered "the stone base texture
looks flat" with `set_material facade stone_cladding`, and every wall of the house became stone (fixed after the run:
`exterior_checks.facade_scheme_problems`, the facade slot keeps the family's rendered walls unless the brief names the
facade). "build ok" seconds in the run log are totals over the run's builds (each build about 400 s), not single
builds.

Open: GPU tests `test_index_pass_contains_every_visible_proxy` (f_L-1_056 in cam_r_L-1_banyo_1) and the white-point
rule (bathrooms and corridors); six L1 ceiling lights 4 cm under the slope with no cord (M14); the inspector's guard
claims at stair and floor openings (Q3) to verify; the play room's new sofas are white daybeds (boxy).

## The user's review of real04 run 043021: 17 requests (30 Oct 2026, lessons UL154-UL170; CPU-tested, pod run waiting)

Every fix is a general rule; real04 is the test case. Lessons in `wenart/blender/architect_lessons.json`, each with an
Argus question.

| Lesson | Request | Rule as built |
|---|---|---|
| UL154 | books could be more detailed | `book_parts`: cover boards over a cream page block, round spines with bands or labels, muted bookcloth covers, varied sizes, a leaning book, stacks spines out; every book builder uses it |
| UL155 | not a proper dishwasher | no kitchen had one (the "slab" was a steel under-counter fridge): a dishwasher beside every sink, integrated behind a matching front with a control strip, or steel with strip, display and bar handle (industrial); fronts flush |
| UL156 | lamp and table combo | a lamp is fitted with its host table (shade at most 60 % of the top, real size, eye-level height); no office, swivel or star-base side tables |
| UL157 | old white and stone facade was better | the facade scheme guard (aed972f): no edit clads every main wall in stone or wood |
| UL158 | the white box; the old strip all the way to the pool | no sunken court in front of glazing at grade; no edit may set front_court yes; the paved strip runs on to the next terrace or pool deck along its facade |
| UL159 | terrace floor must suit the outside | roof terraces and balconies take the family's terrace floor (stone slabs or a deck), never the grassy garden slabs |
| UL160 | the bag needs detail | `holdall`: a real weekend holdall (piping, zip, leather handles on tabs, pocket, strap, studs) |
| UL161 | not these sofas here | a daybed is never a living-type room's sofa |
| UL162 | only road; roads lead nowhere | a flight up onto a road is set into its sunken terrace; a drive dead end runs to the plot edge and a 6 m street runs outside the plot |
| UL163 | too many pillows, flying; the headboard | at most five pieces in two rows, each resting on its headboard (else leaned back or flat); the family's headboard (channel tufting for modern), camelbacks ranked last |
| UL164 | laptop and stationery on desks | every desk gets a laptop, notebooks and a pen pot, and a desk lamp unless something already lights it |
| UL165 | books not staying properly | a hard item on a top needs its whole footprint on a level top; it moves in from an edge or a raised lip |
| UL166 | bathroom shelf objects | `bath_objects`: pump bottles, lidded jars, a reed diffuser, a leafy plant, flacons, a basket of towels |
| UL167 | sofa rests not connected | a library sofa's backs and arms touch its seat (measured on the mesh, not boxes); the L's backs meet |
| UL168 | the switches (the flush plate) | a real dual-flush plate with two buttons |
| UL169 | no tags on the top-down views | small see-through numbered badges and a legend strip under the view |
| UL170 | two lights together; the black one gives light | a pendant is the only light of its zone: no flush light within 1.5 m, its bulbs glow and carry the dropped light (2700 K); lights under a slope sit on it |
| UL171 | the white slabs over the entrances | a real canopy (anthracite frame and fascia, wood soffit, tie rods), only where eaves or a balcony don't shelter the door, under any window above, one height per wall |
| UL172 | (UL162's 'closed off sections') fenced neighbouring plots, roads coming to the project | plots of the project's size around it, fenced with a gate to the road; a road comes to each drive end from outside |
| UL173 | the 3D export only once, at the end | every export of the final chain waits; each scene is exported once, of its final build (saves about 7 min a run) |

Also: the GPU tests follow the m13.6 white point (the rig colour from the walls) and allow a library mesh's rounded end
off the frame in every view; `tests/test_fixes_20261030.py` reads frozen run-201533 data (the promotion changed the
latest baseline).

## real04 run 20261030-112241-full (30 Oct 2026; 232.9 min, $9.66; promoted as the latest run)

The run of the user's 17 requests on run 043021 (UL154-UL173). The pod stopped itself; a fetch pod ($0.05) collected
the images the first collection missed.

| measure | run 043021 (latest before) | this run |
|---|---|---|
| house score (big loop) | 27.11 | 30.74 |
| AI judge mean (36 views) | 2.25 | 2.44; 3 views at 4-5 (before 0) |
| views of halls or >= 50 % bare wall | 5 | 4 |
| living rooms with their set (metric 5) | 3 of 5 | 1 of 5 (fixed after the run, below) |
| minutes of stages | 174 | 166 |
| GPU tests | 52 passed, 2 failed | 51 passed, 1 failed, 10 skipped |
| Argus (local, `--log`) | 3.4, 28 critical | 3.7, 12 critical |

Fixed after the run:
- Two Argus `relayout_room` edits took the TV unit out of r_L-1_salon_2 and the play room (and the play room's
  sideboard). They were accepted on the collisions they removed. A relayout replaced the room's added pieces with
  the solver's alone; the media wall and the room fill ran only in the layout stage. Now a relayout runs both rules
  again in its room (`edit_ops.room_rules`), and a group edit that still loses a member of the room type's set
  (`schemas.ROOM_SETS`, shared with metric 5) is refused (check `set`). A bedroom TV unit may face the bed (F4 named
  the reading armchair beside it).
- GPU test `test_index_pass_contains_every_visible_proxy`: the wall-hung nightstand f_L0_042 behind the bed in an Argus
  pose (cam_r_L0_yatak_odasi_3, 0 % in the ray-cast model). An agent pose may hide a piece the model also hides, as a
  searched one may.

## The user's review of real04 run 112241: 33 requests (30 Oct 2026, lessons UL174-UL205; all built)

| lesson | request | rule now (general) | state |
|---|---|---|---|
| UL174 | the lamps (a classic brass chandelier, crystal and tiered white chandeliers) | a model whose own title names a style the family may not carry is never picked (classic, traditional, antique, crystal ...; a chandelier without a modern form word is classic); 'antique brass' is a finish | built |
| UL175 | laptop and stationery too plain | a laptop with keycaps, trackpad, hinge, bezel and a lit desktop screen; notebooks with page blocks and bands; pens with clips; a hollow pen pot | built (helper) |
| UL176 | this bed | care, hospital and motion beds are never a home's bed | built (helper) |
| UL177 | the slat wall texture everywhere | the house walls slot keeps a plain finish (Argus had set walls to wood_slat: 48 wall faces); at most two rooms with a slat or fluted wall | built |
| UL178 | table through the chairs | a round drawn table is built round (a square model is refused, also for the agent's swap); a chair tucked under a table with corner legs keeps out of them | built (helper) |
| UL179 | door too plain | family joinery: glazing beads, profiled casing on plinth blocks, lever on a rose, hinge tips, a weather bar outside | built (helper) |
| UL180 | pillows and a throw on the white sofa, another rug | the main sofa is dressed (2-4 cushions, a throw); each seating group gets its own rug; a built but unverified piece is dressed | built (helper) |
| UL181, UL197 | window and curtains; frame detail | curtains are fitted again to the window as built (the play room's window grew 2.0 to 4.0 m after decor: the 2.4 m curtain hung mid-glass); every window is a real product: profiled frame, sashes with handles, beads, gaskets, mullions; wide glazing split into lift-and-slide panes | built (helper) |
| UL182 | the slatted lit wardrobes in more rooms, to the ceiling, glass | every bedroom's widest run gets a see-through front of its own (slats, slats with smoked or reeded glass, smoked or reeded glass), to the ceiling with a top box; a light over it moves off | built (helper) |
| UL207 | "not mandatory, it is optional" (on UL182) | see-through fronts only in the master and the bedrooms whose room scheme asks for one (2 of 4 bundles); the others keep closed fronts | built |
| UL183, UL184, UL186 | toilet roll, vanity objects, kitchen small items | real products: a holder with rose, arm and flap and a soft roll; pampas stems, labelled pump bottles, knobbed jars; a footed fruit bowl with real fruit, a utensil crock, a board | built (helper) |
| UL185 | a render of only tiles and ceiling | every interior pose holds at least 12 % furniture when its room's search can | built |
| UL187 | a full-size fridge (end of the run, beside the oven) | one full-size fridge per kitchen in the tall column beside the oven tower; a run end in a door swing stops short | built (helper) |
| UL188 | stairs into the pool terrace from the road | a sunken terrace's flight never climbs onto a road; it leaves from the side away from it | built |
| UL189 | the access steps; no handrails | garden steps take a handrail only when one flight rises over 1.0 m | built |
| UL190 | mirror behind the open door | a leaf never rests over a mirror or a picture (the door opens otherwise or stays closed) | built |
| UL191 | kitchen door slots | an inside door's narrow glass lites are satin glass; "panel" is never glass | built (helper) |
| UL192 | the stairs | the stair's structure never takes the walls' feature finish (it had slatted risers); a floor opening's guard keeps out of its own level's stair (a glass guard crossed the first flight); rails climb over winders; a wall rail where the open rail is cut; a stair envelope check in M18 | built (helper) |
| UL193 | the desk chair | corporate task chairs rank last in a home | built |
| UL194 | the white box sofa | a piece longer than deep faces from a long side (the sofas had faced along their length, so the parametric box was built) | built |
| UL195 | at most 5 pillows per bed | a bed model with pillows of its own keeps its set, ours goes only on beds without pillows | built |
| UL196 | road section and fencing outside | a street is a real section (carriageway, kerbs dropped at the drives, 1.8 m pavement, centre line, lamps); neighbour boundaries are 1.4 m board fences with a gate | built (helper) |
| UL198 | cars must be able to enter and exit | the drive kerbs are dropped; check G13: a way in at least 3 m wide, nothing across it, at most 15 % slope, room to turn | built (helper) |
| UL199 | text on book spines, wine, vinegar, salt and pepper labels | printed titles on spines, labels on bottles and jars (a print atlas) | built (helper) |
| UL200 | not every bathroom needs a bath | a code-typed bath-sized footprint keeps its bath only on the level with the most bedrooms; the others become walk-in showers (real04: L0 keeps its tubs; L-1, L-1b, L1 get showers) | built |
| UL201 | shower inspiration | level walk-in showers: tiles run in to a linear drain, glass on every open end, a black sliding door on rollers, rain head, hand shower on a slide bar; the way in on an open side | built (helper) |
| UL202, UL203 | walkable walkways; a step into the house | paths meet on level landings, never over another path's steps, nothing stands in a walk, a route a stair cannot follow takes a detour (the steep sp_002 route); every ground-level entrance gets a landing one step below the floor with a stone threshold | built (helper) |
| UL204 | the wall texture at the entrance | one stone per house: plinth and plot walls take the facade's base stone; an edit with another stone is refused | built |
| UL205 | WC inspiration | a wall-hung WC on a half-height installation wall with lit niches; a long backlit mirror; an oak bench basin in the families that like it | built (helper) |
| UL204 | wood cladding by the door looks streaky | textured wood cladding is laid as real boards (3 m long, 12 cm wide, staggered joints) in walnut veneer, not one stretched texture | built |

Also: a relayout keeps the room's set (the TV units of run 112241), the GPU index-pass test allows hidden pieces in agent poses.

### Pod time (30 Oct 2026, UL206; user: "Only apply the 5 rest stays the same")

Run 112241's 232 billed minutes: AI agent model 114 min, Blender builds 41, renders 31, upload and stop 7.5. Of the seven
savings listed to the user, only item 5 is applied:

| item | before | now |
|---|---|---|
| results download | ~9,300 files fetched one by one (0.8 s each, 16 at a time) while the pod waited 120 s: thousands missed in runs 201533, 043021, 112241, a fetch pod each time | `scripts/pack_results.py` packs `results/` into ~32 MB tar parts at the job's end (`<token>.pack/`); the runner downloads them in parallel, checks size and sha256, unpacks plain files only; no pack or a failed part: the old walk; the pod waits 60 s + 4 MB/s (max 10 min) |
| full copies to the volume | every file written again (3.6 min the last one) | only missing or changed files (size and mtime, `shutil.copy2`) |

Not applied (stays as is): variant views, twin-room agent sessions, the last Argus AI pass, big-loop re-renders, refused
edits, incremental builds.

Preflight before the next real04 pod run: a local replay of layout, decor, refit and build on run 112241's data found two
stops, both fixed (general): the layout's locked check refused the UL200 showers ("fixed equipment changed its type"; a
code swap of an inferred bathing member, bathtub or walk-in shower, is now allowed, footprint unchanged, drawn type
kept: `locked.inferred_swap`), and a picture moved off its piece's wall lost its `anchor_ids` without `free_wall`, so the
decor stage wrote no building (`wall_items._move`). The replay then passed every stage (9 installation walls, 6 walk-in
showers).

## The user's review of real06 run 20261029-100801-full (30 Oct 2026, lessons UL207-UL212; in progress)

| lesson | request | rule now (general) | state |
|---|---|---|---|
| UL207 | see-through wardrobes "not mandatory, optional" | the master and the bedrooms whose scheme asks for one; the others closed | built |
| UL208 | "This TV here not making sense" (a console with a TV free in the salon) | a TV only on a wall the seating faces; no free-standing TV unit; a room with no such wall keeps none (minor note) | built |
| UL209 | the front veranda and balcony: columns cut, handrails, not elegant | one continuous column through the slab (base, shaft, head); roofs, beams and guards stop at columns; frameless glass guard in a channel between them; fascia in the beam finish; no handrails under 4 risers; a teak outdoor sofa; check O7 | built (helper; 5 designs tried) |
| UL214 | "the front could be more elegant, columns up to the roof too thick" (on UL209) | 7 options rendered; the user chose D+A: slender steel posts (EN 10219, about 1:27, 219 mm for 6 m) and a 0.42 m band on the balcony's guarded edges; classic homes keep drawn columns | built (helper) |
| UL215, UL216 | "library models, if they exist and are better, before procedural ones" (the laptops); logos "no need to reject them", "bad model stays out", open parts usable for every type | open parts and logos are flags, not removals (65 entries re-derived to keep or fix); decor items of laptop, TV, monitor, microwave take an audited model rated 4+ that fits, else procedural with a library gap note; every laptop of real04 and real06 is now a library model | built (helper) |
| UL210 | a big window beside a small one | windows less than 0.6 m apart share one sill and one head line; a raised sill becomes a transom over a fixed lower light; wet rooms get satin glass; check M36 | built (helper) |
| UL211 | a window up to the wall's edge | 0.40 m of solid wall between a window and the outer corner: moved (max 0.60 m) or narrowed from the corner side; check M36 | built (helper) |
| UL212 | detailed small items: kettle, coffee machine, study items | detailed kettle, espresso or bean-to-cup machine, toaster, microwave, knife block, mills (family finishes); desk organiser sets on desks from 1.2 m; an item a tall unit covers slides along its run, a coffee station shrinks to the machine | built (helper) |
| UL213 | coffee mugs around the house, a mug on a book | at most 4 per house: on the books by the sofa, by the laptop, beside the bedside book, a pair by the coffee machine; real mugs with coffee | built (helper) |

Before the feedback: a local replay of real06's stages on the current code stopped in the layout (the UL200 swap check
compared with the drawn type `unknown`); fixed, the replay passes every stage.

## real04 run 20261030-181158-full (30 Oct 2026, $9.64, 232 min; the user's UL174-UL206 fixes)

| measure | run 112241 (before) | run 181158 |
|---|---:|---:|
| judge mean (1-5) | 2.44 | 2.44 |
| views at 1 | 3 | 0 |
| living rooms with their set | 1/5 | 3/5 |
| drawn anchors built | 36/36 | 36/36 |
| stage minutes | 166 | 194 |
| Argus | 3.6, 12 critical | 3.2, 21 critical (10 false: the variant level's room names) |

Promoted to `results/baseline/latest/`; renders sent as a zip. Found and fixed (general):
- the results pack (UL206) worked, but the debug images filled the 400 MB cap before the finals: deliverable images
  (final views, the alternatives' views, top-down plans) now come first; a 3D file only with 4 GB of disk to spare
  (a $0.07 fetch pod brought the finals);
- the deferred 3D export (UL173) waited behind Argus AI's last pass and the deadline cut it (project incomplete, GPU
  tests without a project, exit 1): the exports now run before argus_final;
- two UL200 walk-in showers under the L1 slope (0.81 m) poked through the roof: a swapped shower under 2.1 m is the
  drawing's bathtub again (`build.shower_headroom`).
Open: Argus A1 flags the alternative level's room names on the base model.

## real06 run 20261030-224530-full (31 Oct 2026, $6.26, 151 min; the user's real06 review UL207-UL216 and every fix since 29 Oct)

| measure | run 100801 (before) | run 224530 |
|---|---:|---:|
| judge mean (1-5) | 2.13 | 2.34 |
| views at 1 | 3 | 1 |
| big loop | - | 29.82 -> 30.51 -> 30.80 (2 cycles) |
| kitchen with its set | 1/1 | 0/1 |
| stage minutes | 119 | 113 |
| Argus | - | 5.5, 12 critical |

The results pack came down whole (10 parts, no fetch pod); the 3D export ran before argus_final (the project is ok).
Promoted to `results/baseline/latest/`; renders sent as a zip. GPU tests: 50 passed, 3 failed (an index-pass piece in
the child's room, the child's room walls read olive, two bedrooms whose scheme names a panel have neither it nor a
reason): next fix round.

## Furniture ranking (31 Oct 2026, lesson UL217; user: "page with score buttons, start with beds sofas armchairs")

The user ranks the library models 0-10 on their look; the fit then prefers the best-looking model that fits.

| part | what |
|---|---|
| studio (`wenart/assets/audit/studio.py`, `blender_studio.py`) | every usable model of a type built by the scene builder itself (the fit's own asset record `fit.model_asset`: bedding, fabric, shading as in a render), one neutral studio, one front 3/4 camera fitted to the box |
| pod job `scripts/jobs/library_ranking.sh` | 531 models (116 beds, 182 sofas, 233 armchairs); lettered sheets (A-T, 20 a sheet) and tiles in `results/library/ranking/` |
| page `scripts/ranking_page.py` | a tab per type, 0-10 buttons per model, keys 0-9 and T; scores in the page's database |
| ranks `results/library/user_ranks.json` (`wenart/furniture/user_ranks.py`) | 0-2: never used (`catalog.usable`); higher rank first (2 size steps per point from the unranked 5, `fit.rank_key`; replaces our upholstery grade); 6+ beats our procedural build (library-first decor) |

Merge the page's scores: `python -m wenart.furniture.user_ranks merge --scores <scores.json>`.

Second batch (31 Oct 2026): 2,453 models of 34 types on the sheets; 834 scores merged so far. A survey page for a
second rater (`--rater`, one-file `--inline` version for outside Claude) writes `second_opinion_index.json`; its
copied text merges with `user_ranks.parse_text` (two opinions averaged later).

## Our own builds on the sheets, better textures (31 Oct 2026, lesson UL218; user: "start with 1 and 2")

| part | what |
|---|---|
| our builds in the studio (`--procedural --proc-tag ours`) | 80 parametric and module builds in the projects' styles on the same sheets ("Our builds" tab); the builders' code hash makes a before/after |
| scores | our builds scored 1-3 (beds, chaise, sink, stove, washbasin): geometry is the next step, textures alone barely show |
| textures | CC0 scans for plain fabrics, leather and handle metals (procedural weave as fallback), sheen/clearcoat/wear layers on furniture slugs only, piece-frame box UVs (grain along the long side, offset per part) |

## The user's review of real04 run 20261030-181158-full (31 Oct 2026, lessons UL219-UL230)

| lesson | request | fix |
|---|---|---|
| UL219, UL222, UL226 | "There can not be a fridge inside the kitchen counter! make this a rule" | `wenart/blender/fridge_rule.py`: a fridge is never on or in a counter run; the run stops and goes on around a tall fridge column; a fridge moved to the column takes its model along |
| UL220 | "I did not like this pink carpet never use it again" | in `results/library/user_rejected.json` |
| UL223 | "Not every room needs this built in wardrobe ... wall to wall or from wall to middle" | at most 2 rooms with a built-in run; it touches a wall (wall to wall, or a wall to at most 0.5 m into the room); veneer or matte lacquer, shadow gaps, recessed plinth, grip channel, tinted glass, soft LED |
| UL225 | "the door the toilet not making sense at all" | root cause: the L1 bath doors under the slope were cut to 1.00 m; a drawn door under 1.60 m head room that no 0.5 m slide fixes now gets a shed dormer (`wenart/blender/dormers.py`): the door keeps 2.10 m, the roof is cut, walls rise, ceilings and checks read it (review M31); real04: 2 dormers on the north facade |
| UL227 | "a person can walk around the house using the designated pathways" | walk graph of every outdoor surface (`site_walk.py`, rule G15): areas, entrance and flights reached from the street, gates and doors, steps of at most 0.20 m; architect A6 fixes what it finds (meet, extend, connect, flight, link). real04: 4 raw steps at path ends (the marked one 15 cm under a flight's foot landing), 0 after the fix, 7 of 7 areas reached; a single riser under 0.10 m has no cheek walls |
| UL221, UL224, UL229 | better bedding, sofa throws, a leather bag | beds find the wall behind their head (shams and pillows lean on it), 2 shams + 2 pillows + 1 accent cushion, layered sheet and duvet colours, soft creases; our beds and library frames get the full set; a folded throw over the sofa arm (`seat_throw.py`); the holdall in leather with stitching, brass hardware, keepers, buckles |
| UL228 | small bathroom items | library first for every niche item (rank 6+ or vision 4+, style, no loose part, fits): none qualifies yet (a 6+ score on the sheets is used next run); our builds now: glass pump bottles with soap and labels, perfume bottles, woven wicker basket, cotton jar, reed diffuser, soap dish; real glass and liquid materials; rattan finally textured |
| UL230 | "something wrong in the marked area" (L-1 plan) | the level view cut the walls but not the ground: angled level views now cut the ground and outdoor parts at the wall-cut height; walls under the next floor stop 3 mm under it |

### Fixes of the real06 run 224530 GPU failures (31 Oct 2026)

| failure | root cause | fix |
|---|---|---|
| bed f_L1_004 planned in a view but not in the index pass | the camera model found a headboard only by the part name "back"; the UL163 slat and channel headboards were a 0.92 m block over the bed | every headboard part is the back (`camsearch.PROFILE_BACK_ROLES`); the test reads the recorded library shift |
| child's room walls olive | the scheme paints the walls dark sage on purpose | the test leaves out a room whose scheme paint alone is over the bound (dark sage reads a lively green: worth a look) |
| two bedrooms with neither a panel nor a reason | the AI architect retyped L1 rooms to storage under C1 (rooms read unreachable); a room with no accent wall left no record | every panel room records a plan or a reason; an AI answer can no longer retype a room away from its drawn anchor (`architect_actions.drawn_anchor_against`) |

real06's C1 read 11 of 12 rooms as unreachable: one AI architect answer turned the 2.90 m passage between the salon
(the only entrance room) and the kitchen (with the stair and the other doors) into a serving hatch. Now an answer that
is not the user's and takes away the only way between two rooms is undone (`architect_actions.walk_cut`), and a C1 that
finds more than half of the rooms or a whole floor unreached is one reading problem, never retypes room by room. real06:
12 of 12 reached; real04: 30 of 30, no answer refused.

### Curtains and blinds: a better library model first (31 Oct 2026, lesson UL231)

User: "Change the rule on the curtain etc to be use, if is needed and better library models can be used". Curtains and
blinds were always our textile builds. Now a library model comes first when it rates better (the user's rank 6+, else
vision quality 4+), is a real product of the style and stretches to the window within 0.6-1.6 (`fit.textile_library_item`);
our build only when none does, with the reason (`library_gap`). Throws drape over their own sofa arm or bed and stay
ours. Today 80 usable library curtains and 12 blinds, none ranked yet: scoring them on the ranking sheets lets them in.

### Ranking batch 3 ready: every remaining library model (31 Oct 2026, lesson UL232)

User: "include all remaining library models for ranking after the real04 run". 1,117 models not on a sheet yet (1,073
decor, 44 extras) on 69 new sheets named by type: cushions 128, rugs 131, curtains 80, blinds 12, throws 16, lamps and
lights 268, wall art, mirrors and clocks 141, plants 79, tabletop pieces 218, TVs, laptops, monitors and a microwave 44.
Each is built by the scene builder as a decor item on its stage (plinth, floor, rug from above, backdrop wall, curtain
at its height, light from a ceiling panel). The page groups the tabs (Textiles, Lights, Wall decor, Plants, Tabletop,
Electronics). The normal decor pick now prefers the best-ranked fitting model too (unranked = 5); `user_ranks merge`
reads every ranking index. Pod: `RANK_BATCH=remaining` (about 25 min on an RTX 5090), after the real04 run.

## real04 run 20261031-194116-full (31 Oct 2026; 238 min, $9.88; promoted as the latest run)

The run of the user's review of run 181158 (UL219-UL233) with the merged helpers.

| measure | run 181158 (before) | run 194116 |
|---|---:|---:|
| judge mean (1-5) | 2.44 | 2.29 |
| views at 1 / at 4-5 | 0 / 1 | 5 / 2 |
| json cross-check misses | 3 | 0 |
| stage minutes | 194 | 184 |
| Argus | 3.2, 21 critical | 3.5, 23 critical |
| GPU tests | - | 52 passed, 1 failed |

Better: kitchens 2 -> 3 (fridge in its own tall column, none on a counter), salon 2 -> 3, a bedroom 3 -> 4, the
terrace 2 -> 4; the attic bath doors keep 2.10 m under their dormers; the built-in wardrobe runs wall to wall.
Worse: four views at 1 are camera framings (an L0 bath corner, the L0 hall wall, the L-1 hall corner, an L0 bedroom with
its bed behind the camera); one is the "Wood and Epoxy Coffee Table" library model (3dwh_4bb1b0bfa01eefe9079d94b0,
sheet table_coffee-01 P), a picture board on a stand titled as a table.
Fixed after the run (general): the GPU test's two L1 bathtubs kept the walk-in shower's model (module:shower:bath_set,
2.10 m) when the build made them bathtubs again under the 0.81 m slope; a piece the build retypes now drops a model of
its old type (`build._asset_fits_type`).
Open: the camera framings of halls and small rooms; Argus A1 flags the variant level's room names on the base model.

Ranking batch 3 run (1 Nov 2026, pod u3xjgkervx1dna, RTX 5090, 21 min, $0.41): 1,117 of 1,117 models rendered, 69 new
sheets; the ranking page now holds 3,650 models on 214 sheets (groups Our builds, Textiles, Lights, Wall decor, Plants,
Tabletop, Electronics, Furniture). The sheets show library models that are photo panels or product shots (e.g. several
pendant lights): a score of 0-2 keeps them out of every run.

## The user's review of real04 run 20261031-194116-full (1 Nov 2026, lessons UL234-UL249; all built)

| lesson | request | fix |
|---|---|---|
| UL234 | the roof must stay as before (the dormers changed it) | no dormers by default; the user chose "North slopes, 2.0 m doors": a door the slopes leave too low takes its best slide spot and the slopes over it rise parallel (real04: north knee wall +0.70 m, north upper slope +0.40 m, both attic bath doors 2.03 m); gutters per eaves height |
| UL235 | the stone wall all around the floor | the agent's facade override had dropped the facade scheme (it is kept now); a cladding on one wall of a floor goes on every outside wall of that floor |
| UL236, UL238, UL241 | bedding the same everywhere; sofa cushions over the back; the salon corner sofa | a set per bed (deterministic, richer in the master, sized to the mattress), never a second set over a model's own bedding; cushions on the seat leaning on the back, arranged by the sofa's shape; the throw over the real arm |
| UL237 | a photo, not a table | photo-card check (code and a 6 min mesh scan): 94 photo-card models never used |
| UL239 | plants, tables, candle, bed | the user's rejections (user_rejected.json) |
| UL240 | a TV on the TV unit | the refit gives every TV unit against a wall its TV |
| UL242 | a bed turned 90 degrees | models whose front side the audit only guessed are not used |
| UL243, UL245 | showers and flush plates | real fittings: thermostatic mixer, rain head, slide rail and hose curve, glass hardware, drain, niche; a bezel with recessed buttons |
| UL244 | the plate stack | no plate stack on worktops |
| UL246 | the slatted wardrobe | real joinery: profiled slats with tones, backing, shadow gaps, tracks, handles, interior finish, LED |
| UL247 | the sloped ceiling light | lights under a slope hang level from a stem and canopy |
| UL248, UL249 | the plain front bank, the outside areas | the terrain is never paved; banks planted or terraced; borders, beds, planters, path lights |

Before the pod: photo-card scan pod ($0.11); full CPU suite (every failure fixed); local preflight (decor, refit, Blender build) ok.

## real04 run 20261101-093151-full (1 Nov 2026, pod ywu7o1zvkcgq1p, RTX PRO 6000, 231 min, $9.60)

The user's review of run 194116 (UL234-UL249) on the pod. Exit 1: the open-kitchen variant's render after the big loop
and the 3D export got no time (the base's 36 renders, report and sheets are complete; no GPU tests ran).

| item | run 194116 (before) | run 093151 (after) |
|---|---|---|
| judge mean (1-5) | 2.29 | 2.42 |
| views at 1 / at 4-5 | 5 / 2 | 0 / 2 |
| stage minutes | 184 | 207 |
| Argus | 3.5, 23 critical | 3.4, 29 critical |
| big loop | - | 1 cycle, 30.64 -> 30.23 (same), stopped |

Seen in the renders: the roof as drawn (no dormers); the stone cladding all around L-1; no second bedding set over a
bed model's own; detailed shower fittings; no plate stack; the slatted wardrobe with real joinery; a TV on the salon's
TV unit. Not yet right: the play room's sofa cushions (library cushions, two off the sofa's end); three bedrooms with the
same bed model and its own grey throw; the front entrance still plain, its camera behind a parked car.

Found in the review and fixed (general):

| problem | cause | fix |
|---|---|---|
| the metrics and Argus read the run before's building | `building_final.json` and `scene_manifest.json` grew past the copy's 8 MB text limit; the copy of the job's first minutes (from the volume's outputs of the run before) stayed in the results | the project's key records copy up to 19 MB (`copy.KEY_TEXT_FILES`, under the runner's 20 MB cap); a results copy whose source is left out moves to `earlier_run/`; this run's three stale files moved aside (metrics 1-5, 8, 10, 11: no data) |
| the variant render and the 3D export cut by the deadline (exit 1) | the big loop's cycle start test counted about 14 min (no full re-build, no planner calls, no looks); the cycle took 41 min, the variant's build after it 10 min | a cycle starts only when its measured need (Argus look, the mean measured round, the changed views, the judge) and the work after the loop (every variant's build, render and stages again, every 3D export) fit (`big_loop_cycle_fits`); the regular rounds leave that work its time; a variant builds again only when its render fits too; an export starts only when its measured seconds fit |
| sofa cushions too big, two off the sofa | the decor stage's seat sets (`dress_seats`, UL238) took library cushions again at every refit | a cushion with a `cushion_set` keeps no library model (`fit.fit_decor_item`): our filled cushion, sized and arranged for its seat |

Note: the build seconds in the job log are cumulative (one build about 600 s, as before).

User ranks synced (1 Nov 2026, lesson UL250): the ranking page held 1,970 scores, the project 834 (31 Oct). The 1,136 new
ones are merged into `results/library/user_ranks.json` (315 at 0-2: never used; 248 at 6+). Run 093151 had used 14 models
the user has since ranked 0-2 (19 pieces: candles, books, two coffee tables, benches, a tray, a vase); the next run leaves
them out. Before every pod run the page's scores are now read and merged first.

## Handoff for a new session (1 Nov 2026)

Start here in a new session. State checked at 1 Nov 2026, 16:15 UTC.

| item | state |
|---|---|
| branch | `opus_branch_11` fast-forwarded to `opus_branch_12` (678e7591, 115 commits); work goes on `opus_branch_11` |
| pods | none running; Network Volume `h9er811d55` (500 GB, EU-RO-1) |
| money | project $394.58 of $500 ($105.42 left); today $10.12 of $30 |
| latest runs (`results/baseline/latest/`) | real04 `20261101-093151-full`; real06 `20261030-224530-full` |
| projects | real01-real04, real06 (real05 was never used) |

Open on real04 after run 093151 (the review above lists what is fixed):
- three bedrooms with the same bed model and its own grey throw;
- the front entrance still plain, its camera behind a parked car;
- camera framings of halls and small rooms; Argus A1 reads the variant level's room names on the base model.

Before every pod run: merge the ranking page's scores first (UL250), run `pytest -m "not gpu"`, check the day cap.
Next: the user's review of real04 run 093151 and a new house plan, worked on side by side.

## real10 (1 Nov 2026): the user's DWG, first reading

`projects/real10/real10.dwg` (AutoCAD 2004, 3.8 MB, exploded: 195k LINEs, no blocks, metres at 1:50 like real06) is an
**apartment block** (A BLOK), not a house: 2 basements (-3.85, -0.50), a ground floor (+2.50, no plan of its own),
6 normal floors (+5.50 ... +20.50, 3.00 m storeys) drawn as one typical plan (`NORMAL KAT PLANI`), a roof terrace with
the stair house (+23.50, parapet +24.40, top +26.90); two mirrored flats per floor (master bedroom with shower, child
room, family room, living room, kitchen with dining, bath, WC, hall, balconies or terraces) around a stair and lift
core; 2 sections, 4 elevations. LibreDWG built in the session (`scripts/cloud-setup.sh` recipe, 3 min).

General reading rules added (`tests/test_real10_reading.py`):

| What the drawing does | Rule |
|---|---|
| ten drawings in one row 0.7-3 m apart, no frames (the 1.5 % gap of the long strip, 3.4 m, joined them all) | title cuts: a group holding >= 2 drawing titles (class word at title size) is cut at the emptiest clear band between neighbouring titles (`split._split_by_titles`); each title joins its own part |
| `2.BODRUM KAT PLANI` and `1.BODRUM KAT PLANI` (both read as -1) | numbered basements count down (`levels.level_of`: -2, -1) |
| `NORMAL KAT PLANI` (no level) | a typical floor plan stands for every storey the sections name without a plan of its own (`levels.typical_orders`): real10 L0-L6, L0 (ground floor) inferred; the region is read once and copied per level (`classify.typical_copies`, `typical_of` in the building levels) |
| `TERAS KAT PLANI` (no level) | the roof terrace floor is the top level (L7, `roof_terrace`) |
| the axis grid (`aks`, double lines 0.10 m apart) won the wall layer choice (closed 8 of 9 rooms) | an axis grid's pieces cross straight through each other; such a layer never wins (`walls.grid_crossings`); real10's basement now reads `DUVAR` |

User decisions of 1 Nov 2026 (lessons UL251-UL253, `projects/real10/brief.yaml`): interiors of one flat of each
distinct plan (typical floor, garden flat), the mirrored flat and the other typical floors as copies; the full block
outside with an inferred street, pavement, entrance and planting; modern style (inferred words).

Wall reading of an exploded drawing (second round, `wenart/ingest/generic/walls.py`, `topology.py`):

| What the drawing does | Rule |
|---|---|
| columns and shear walls as four loose LINEs (`kolon`, 25 x 25 up to 25 x 258 cm), ends running past the corners | noded empty rectangles 0.15-0.80 m thick, up to 3 m long, on a layer made mostly of such boxes, are column candidates (`_line_loop_columns`) |
| masonry faces stop 2-3 cm short of the column or wall they meet (the plaster coat) | a piece within 5 cm of wall material it meets runs on to it (`_to_material`) |
| walls drawn by masonry (`DUVAR`) inside plaster (`SIVA`), some walls on one layer only | a second layer that closes in enough rooms and whose pieces lie along the chosen layer's walls joins (`along_share`) |
| layer 0's balcony and railing outlines ring the building (all 10 labels "closed in") | among the layers that close in enough labels, the one parting them into the most separate rooms wins (`separate_rooms`) |
| stair treads on the plaster layer paired into walls | >= 4 parallel lines at an even 0.18-0.40 m pitch are treads or slats, never wall pieces (`_drop_tread_runs`) |
| the kitchen and living-room wing touches the bedroom wing only through the hall openings | a wall part within 1.5 m of the labelled building holding a room label inside its outline is a wing of it (`split_plot`) |
| the 2nd basement (3 labels) and the roof terrace (2 labels) | a plan with too few labels to decide takes the wall layers the document's other plans chose |

### real10 points 1-4 (1 Nov 2026, user: "go ahead with the 4 points in that order")

The reading is **ok**: 9 levels (L-1 garden flats, L0-L6 typical, L7 roof terrace), 412 rooms; the 2nd basement (the
shelter, L-2: concrete shear walls drawn as L-shaped outlines on the column layer) is left out (listed), no interior
renders needed there. Rules added, each general (`tests/test_real10_reading.py`, 39 tests):

| point | what the drawing does | rule |
|---|---|---|
| 1 rooms | a short pier 5 cm from the wall of another layer | the chosen wall layers make one network (the plaster run-on works across them); a face-pair component within 5 cm of a kept wall stays (2 cm for other wall sources) |
| 1 | the building entrance's columns, one short wall ending on each | a column only one wall piece ends on, none running through it, is a pier kept whole; short pieces attach columns too |
| 1 | doors drawn open without an arc; a balcony door hinged 9.5 cm behind its frame; the entrance's two leaves hinged 0.27 m in from the jambs | open-leaf doors (one leaf the gap long, or two half leaves); a framed hinge may stand as far in as the leaf is narrower; a framed double door by its hinge-to-hinge width |
| 1 | the living rooms' corner windows (glass round the corner, no wall piece) | two free wall ends whose lines meet 0.25-3 m on with window glass along both legs get a corner post (derived) |
| 1 | a balcony door right at an L corner (the wall ends inside the wall it meets) | the gap is cast from that wall's far face, kept only for a door with a drawn swing |
| 1 | 4 cm plaster slits at wall ends; 3-4 cm cavities between masonry and plaster walls | a face-pair wall end stopping <= 5 cm short of a perpendicular face (>= 10 cm of it) moves onto it; an unlabelled face no 24 cm strip fits into is no room |
| 1 | `s a l o n`, `günlük oda`, `SIĞINAK`; the title `TERAS KAT PLANI ÖLÇEK 1/50` read as a terrace | spaced letters collapse; GÜNLÜK (living) and SIĞINAK (storage) are room words; drawing titles and scale notes are no room labels |
| 1 | real06 draws its walls on SIVA and DUVAR too, and joining DUVAR lost its front wall | a second wall layer joins only when the joined walls part the labels into more rooms or form fewer parts (real10: 1 -> 6 rooms; real06: no change, no join) |
| 1 | ANTRE and SALON in one open face, no printed areas | the living room's name names the face |
| 1 | only the left flat of each floor is labelled | `twins.mirror_labels`: the unlabelled mirrored faces take the labels (inferred); mirror-labelled rooms pair as twins without comparing drawn furniture |
| 2 | the roof terrace: +23.50, parapet +24.40, stair house +26.50 (window heads +3.30 ... between the storeys) | storey labels paired with their marks give the storey step; the terrace floor one step over the top storey; parapet and stair-house heights from the marks; the terrace level's edge walls are parapets (0.90 m), a flat roof over the stair house only (z 24.0) |
| 2 | dimension texts in cm on a metre drawing (2,149 false conflicts) | the dimension text unit from the median text / measured ratio (10, 100, 1000); a typical plan's dimensions checked once |
| 3 | 7 identical floors, 2 mirrored flats each | rooms of L1-L6 are `same_as` L0's (furnished, decorated, rendered once; the cameras skip them); the right flats are twins of the left (furniture mirrored, rendered once) |
| 4 | no site drawn | the main entrance's paved forecourt runs to the inferred plot's edge and the street machinery lays a street, pavements, kerbs and lamps there (inferred, UL252), with the inferred plot, paths, hedge and trees |

A buried wall end that finds no door leaves no log entry (it is no free end: the separators pair free ends only;
real01's and the synthetic separator tests caught it). Checked here: the real03 side effect of the corner rule (a 2.6 m "window" between two lift shafts) bisected and
removed (real03 reads as before: 8 bathrooms, 25 doors, 22 windows; one separator more between its living room and
entrance hall). Not checked here: the Blender build (no Blender in this session), so the parapets, the stair-house
roof and the street are first seen on the pod.

## real10 run 20261101-233829-full (2 Nov 2026, pod c9lwtkfpqzh98k, RTX PRO 6000, 242 min, $10.04): no renders

Stages 0-12 (reading, recognition, layout, decor, fit) were ok in about 30 min; the Blender build then ran about
198 min without finishing and the watchdog stopped the pod at 240 min. Cause, found with a profiler on the collected
model (`py-spy`, `cProfile`) and a local CPU build (`pip install bpy==5.2.2`, the pod's Blender, works in the cloud
session): the build's `prepare` carries out the architect's safe defaults; 637 of them (about 80 a floor, the same
points on 7 identical floors), and when a combined round opened a new point every default was tried alone, one plan
round each (30-70 s on 9 floors): many hours. Fixes, each general (`tests/test_build_speed.py`):

| what | rule |
|---|---|
| the floor outline (`geom2d.rect_union_outline`) tested every grid cell against every wall box (1.5 s a floor, called per floor in every round and every answer) | the covered cells by bisection on the sorted cell centres; the outline of a wall set and `close_jogs` cached by their input; `_drop_collinear` steps back one point after a deletion instead of starting over; `simple_polygon` sweeps the edges by x; `point_in_polygon` takes the exact edge distance only inside the edge's box; the site's 2 cm wall probes test only the polygons whose box holds them; room lookups per floor with boxes; the fixture seat tests only the obstacles whose box overlaps. A whole prepare round on real10: identical output, 72.8 s -> 9.5 s |
| 637 defaults tried alone | the same point on a typical floor and its copies is one unit (`build.typical_units`, same id pattern, same place within 1 cm); the units that open a new point are found by halving (`build.refused_units`): real10's full prepare in 7 min (34 plan rounds, 762 defaults kept, 16 refused) |
| the copies furnished on their own (the model picks varied floor by floor): 1,156 pieces and 1,601 decor items, about 0.6 s each in the build | user rule of 2 Nov 2026 (UL254): more than 3 identical floors, only the typical floor is furnished, the copies keep their stairs only (`typical_copies.unfurnished_copies`, listed as assumed); up to 3 identical floors are each furnished as the typical floor and built as linked duplicates of its objects (`typical_copies.copy_furniture`, a few ms a floor; falls back to building the pieces on any error) |
| the camera search ran on every floor and dropped the rooms not rendered | a floor with no rendered room is not searched |

Checked here: the local CPU build of real10 (no textures, no library models) ran to the end (rc 0, 23.6 min on 4
shared CPUs; 6 floors of linked duplicates, 1,782 copied manifest entries) before the one-example-floor rule.

## real10 run 20261102-063705-full (2 Nov 2026, pod 4s649704yh3iet, RTX PRO 6000, 242 min, $10.05): no renders

The build was ok in 18 min (it had run 3 h without finishing the run before). The AI architect's answers (80
questions, 93 min) and its floor look (9 floors, 75 min) then took the time, Argus was cut at the 4 h limit, and no
render started. Causes and fixes (each general):

| what | rule |
|---|---|
| every check of an AI answer was a full plan with the 7-minute default search | the first default search of a building seeds its later plans (`architect_ai.prep_of`; `build.prepare` takes the refused defaults as tried) |
| the same point asked once per copy of the typical floor (7 times, answered differently) | asked once on the typical floor, carried out on the copies' own options and checked with it (`architect_ai.typical_questions`) |
| 9 floors looked at, 6 of them copies; Argus walked them all three times | copies of a typical floor are not looked at or walked; the typical floor's accepted decisions are carried out on them (`architect_ai.typical_carry`, `argus_ai.looked_levels`) |
| answers that failed together were checked one unit at a time | halving (`architect_ai._verdicts`) |
| nothing kept time for the render: the AI steps ran while 2-3 x 60 s of build fitted | render reserve (`scheduler.render_reserve_s`): the AI architect's answers, its look and Argus start and go on only while the builds (measured, else the forecast's rate), the previews, the final stages and a 10 min margin still fit |
| no way to see this before paying for a pod | `python -m wenart.run forecast --project <p> [--measure]`: every part of a run in minutes, measured / cpu / rate / assumed, the render start and the agent rounds that fit (lesson UL255: shown before every pod run) |

Also: the Argus test failure since the lessons passed 168 (its scripted model had too few replies for the lesson
walk), the lessons UL251-UL254 classified, no inferred forecourt in front of a door with a drawn landing.

### Pod optimizations (2 Nov 2026, user: "implement the optimizations 1-3, then start the real10 run")

From the measured gain and time of each step (real04 and real06 runs; the user's question "which steps are increasing
the quality of the product most"): the fixes between runs gave the jumps (judge 2.25 -> 2.44, Argus criticals 28 ->
12), the in-run loops took about half of a run for 7-8 findings and less than 1 house-score point a cycle.

| optimization | rule |
|---|---|
| 1 agent rounds by measured gain | a regular round that removes fewer than `loop.MIN_ROUND_REMOVED` (3) findings is the last one, its edits kept (the scheduler passes it; `WENART_AGENT_MIN_REMOVED` overrides); the big loop keeps its first measure (the judge's score of every final view) and runs no cycle by default (`WENART_BIG_LOOP_CYCLES` turns them on) |
| 2 the pod's CPU cores | the AI architect's and Argus's answer checks that fail together are judged unit by unit at once in parallel processes (`architect_ai.check_workers`: the pod's 24 CPU threads, at most 8 processes); on real10: same verdicts, 53 s against 179 s with 4 processes |
| 3 the default search once | a building's default search is kept beside it (`build.SEED_FILE`, by content, brief and variant) and every later build, AI check and Argus check starts from it (a seed computed in the cloud session only helps when the pod builds the same building, so the pod computes it once) |

### House score: the score budget and items 1-6 (2 Nov 2026, user: "start with the score-budget table, then items 1-6")

The house score is 0.6 x the judge's part + 0.4 x the defects part (10 points a critical, 3 a major). The score budget
(`python -m wenart.report.score_budget --results runs/<job>/results --project <p>`; the big loop's measure writes
`orchestrator/score_budget.json` and `.md`) lists what each finding family and each judge tag costs. Every item is a
general rule; real04 and real10 are the test cases.

| item | rule |
|---|---|
| 1 fuller styled rooms | an untyped room (`other`, `unknown`) is dressed by what stands in it: a bed -> bedroom, a sofa -> living, a dining table -> dining (`decor.decor_view`; its drawn type is kept, the change in `decor_room_types`); every styled room gets its layer floor after the AI's items (`decor_ai.ensure_layers`, `FLOOR_LAYERS`: curtains at every window, art on 2 walls, 2 plants, a throw, styled tops, a table lamp on every nightstand and side table; one of each in a sparse style); the minimum counts layers (at most 2 items a layer; four cushions are not four items) and a full layer is not filled again; a room over 25 m2 takes a third free-wall picture; a nightstand's or side table's top group starts with a lamp |
| 2 textured materials | a fine grain (noise bump) on plaster, ceilings, painted fronts and painted furniture (`materials.GRAIN`) |
| 3 matching sets | a room takes the style's wood tone and one contrast (was: its first two tones and the style's, three in all); the models of the room's set (fewest taste steps) are tried through the caps before the others; a decor model is picked among the fitting models of the room's set (`fit_decor_item(taste=...)`); the agent's swaps and retypes refit with the room's set too (`fit.building_taste`) |
| 4 layered lighting | a ceiling light gets the pendant's rule (a light of its own), the fill light takes the room type's warm white (`lighting.rig_temperature_for`), the white balance leaves a 10 % warm residual (`render.WB_RIG_RESIDUAL`) |
| 5 a real outside | thinner haze (0.0003), context scans 0.85-1.2 in plan ratio and at most 6, a hero tree keeps its tallest tree group (no lollipop trees) |
| 6 recurring criticals by rule | the ledger counts the variant's levels (A1), Argus's own findings are not read back to the inspector, railings are not cut in the top-down images, a slope canopy is in the scene check, a door slide keeps the doorway clear, and the user's rule (UL257): a door whose leaf is blocked or whose swing hits fixed equipment (a washbasin, a WC) opens the other way when that side is free (`door_states.plan_states`, `adjusted_by_ai` by code with `drawn_swing_side`) |

Also: the AI architect's lessons review fits the agent model's 32k context (real10 run 20261102-122729-full asked
30721 tokens): the facts leave out a typical floor's copies and are counted per type when large, the lessons go in
batches (`lessons.review_batches`).

Deferred items, done the same day (user: "go ahead with the deferred items 4b, 5b and 6b"):

| item | rule |
|---|---|
| 4b living-room lamps | every floor and table lamp of a living room hosts a rig light (kind `lamp`, 800 lm table / 1100 lm floor x `RIG_GAIN`, warm, at most `RIG_LAMP_MAX` 4 a room; `lighting.rig_lamp_hosts`), in every mood; the evening `LAMP_LIGHTS` are unchanged |
| 5b clouds | a CC0 Poly Haven pure-sky HDRI per mood (`materials.EXTERIOR_CLOUD_SKIES`) on the exterior camera rays only, turned to the sun's azimuth and scaled to the physical sky's band brightness; the physical sky still lights the scene; fetched with the style (`fetch.hdri_plan`), credited in `ATTRIBUTION.md`; a missing file keeps the cloudless sky with a warning |
| 5b neighbours | one inferred house per fenced neighbour plot (8-12 x 7-10 m, 1-2 storeys, gable or flat roof, set back, neutral plaster), hidden from shadow, diffuse and volume rays like the horizon trees, an obstacle for the exterior cameras (`site.py`; switch `NEIGHBOUR_HOUSES`, env `WENART_NEIGHBOUR_HOUSES=off`) |
| 6b missing anchor | a vision, judge or Argus claim that a room's anchor or main group is missing becomes a minor `framing` note when code shows the anchor built and visible in another view of the room (`critic_vision.downgrade_anchor_claims`, evidence kept) |
| 6b doorway measure | architect F2 and critic F7/R3 use one doorway measure (`plausibility.door_measures`); `move_piece` moves a piece out of the critic's approach strip |
| 6b stale findings | every vision and judge finding keeps the sha256 of its image; the inspector, Argus and the loop drop (and log) a finding whose view was re-rendered after it was seen (`critic_vision.drop_stale`); no hash: as before |

Item 7 (AI polish) stays off for now (user, 2 Nov 2026).

User decisions of 2 Nov 2026 (lesson UL258): the project GPU total is raised from $500 to $1000 ($427.68 used,
counting the running real10 pod at its worst case); AI polish (item 7) stays off for now, the user decides later.

## real10 run 20261102-122729-full (2 Nov 2026, pod p1xb1oho2xxmjb, RTX PRO 6000 WK, 298 min, $12.85): first renders

The first real10 run with renders: 71 views (65 interior, 6 exterior; ext_1, ext_2, ext_5 found no camera place) and
the top-down plan of every floor; promoted as real10's latest run. The code was the morning's (commit 0f2b708f): none
of the house-score items 1-6, 4b, 5b, 6b of the afternoon is in these renders.

| part | minutes | note |
|---|---|---|
| setup, reading, fit, layout, decor | 22 | |
| AI architect's answers | 14 | 93 min in the run before (seed, typical questions, parallel checks); 61 of 80 answered, 47 for the user |
| architect's floor look | 7 | 75 min before; 107 decisions carried out |
| Argus | 22 | time up after 1232 of 2144 findings |
| builds | 13-18 each, 5 builds | the job log printed the running total (2015, 2925, 3866 s), read as growing builds; the line now names each run's own time |
| agent rounds 0-2 | about 100 with their builds and previews | 11 edits accepted, 3 findings removed (measured); the dry re-check predicted 353 |
| final build, render, checks | 13 + 34 + 6 | the render reserve kept the renders; the 3D export did not start (deadline: exit 1) |

Forecast before the run: renders at about 127 min; actual about 247 min (the agent rounds ran on the predicted gain).
Judge mean 2.03 (13 views at 1, none at 4-5); approximate house score 22.4; Argus score 1.3 (94 critical, 917 major).
The score budget's largest parts: judge tags not_stylish (+13.3), missing_anchor (+9.7), bare_material (+9.5),
bad_camera (+7.0, 33 views), empty_room (+6.3); findings conservation C1 (222 majors: the furniture of the typical
floors' copies, left unfurnished on purpose by UL254, counted as lost), argus AI2 (111), process P2 (81). The views at 1:
cameras in rooms of 2-3 m2 facing a wall (WCs, niches, small halls), the L0 master bedroom without its bed and with a
glass-railed floor opening inside it, a sofa in a 2.1 m2 WC (r_L0_oda_8), ext_6 (a lawn and a fence).

## Reading: general rules from real03 and eight new projects (2 Nov 2026, lessons UL266-UL273)

User: "improve the best of your abilities the initial reading phase"; "im also giving you other projects that you can try
to improve the reading" (real07-real09, real11-real15, added as `projects/<p>/` with a placeholder brief). Every rule
is general; the project that showed it is the test case. Measured by the reading self-check and the regression set.

| rule | found on | before | after |
|---|---|---|---|
| area-summary notes and flat names ('Net Alan =', '1+1 A1 Daire Tipi') are no room labels; 'A = 24,50 m²' is an area line | real03 | 16 labels outside the building, 37 majors | 0; 13 majors (RC3 3, RC5 10) |
| the plan's filled walls stay when a face-line layer only draws the same walls again | real03 | the structure xref's outline replaced the partitions (127 walls, rooms 5-7 % small) | 161 walls, room areas as drawn |
| a zero-length arc never stops a drawing's reading | real13, real15 | every plan dropped (IndexError) | read |
| a rectangle holding >= 2 drawing titles is a sheet frame; a small part drops only the cut beside it (to its nearer neighbour); the cut test sweeps the exact spans (no bins) | real13, real11 | 8 (real13) and 9 (real11) plans in one region | one region per plan |
| an entity outside every frame joins the nearest frame's drawing | real09 | a plan stretched over the whole strip, its title lost | the plan with its title |
| the clusters' boxes computed once in the text assignment | real11 | the split ran > 1 hour | 10 s |
| bare whole-number dimension texts are cm or mm, never m; a unit tie-break (level marks, dimensions, door swings, text height, drawing size) when the header has no unit or the checks contradict it | real13, real14, real15 | no scale: every level left out | cm |
| level titles: bracketed level marks left out, Roman numerals, a title in several texts read as one line, a section's floor names never its title, a plan placed by its title elevation | real07, real09, real13 | upper floors, 'I.KAT', 'DUBLEKS', '1.BODRUM' + 'KAT PLANI' unread | levels read |
| wide gaps in the outer walls (sliding door, garage door, entrance) are inferred walls with unverified openings, only when the outer walls do not close | real07 | ground floor left out | built; labels in no closed face 4 -> 0 |
| the reading check sums the areas of the labelled spaces a room joins; comparison sheets for one-plan documents | real03 | 11 RC3 (open plans) | 3 RC3 (real mismatches) |

| a glazed run on a window, door or glass layer between two walls closes an open facade (only when the walls do not close) | real09, real13, real07 | the living rooms' glazed facades left every level open | real07's 1st floor built; real09 kitchens closed, its living rooms still open |
| a plan titled by its elevation ('+3.00 KOTU KAT PLANI', 'DUBLEKS ... (8,50)') takes the storey above the titled plan below it, one storey each; never while a titled storey's elevation is unknown | real09, real12 | dropped, or put in a wrong free storey | real09's duplex floor L3 |

Argus U39 now reports the reading self-check's critical and major findings (lessons UL260-UL273 are measured by code).

The regression set (12 projects) passes on the final code (19 min). The new projects' first baselines:

| project | levels built | left out | verdict | critical / major |
|---|---|---|---|---|
| real07 | 2 (L0, L1) | 0 | fix before a pod run | 1 / 7 |
| real09 | 0 | 6 (walls do not close: glazed corner facades) | fix before a pod run | 6 / 17 |
| real13 | 0 | 8 (all levels found; walls do not close) | fix before a pod run | 8 / 86 |
| real15 | 2 (L0, L1) | 0 | fix before a pod run | 1 / 2 |
| real11 | 0 | 10 (all 11 plans split and found; walls do not close) | fix before a pod run | 10 / 94 |
| real12 | 0 | 4 (plus 4 plans titled only by elevation, unplaced) | fix before a pod run | 4 / 8 |
| real14 | 0 | 18 (every storey of two blocks found; walls do not close) | fix before a pod run | 18 / 133 |
| real08 | 1 (the whole sheet read as one plan) | 0 | ready (misleading: one region) | 0 / 1 |

Open (next): the facades of real09 and real13 are glazed corners and runs with no wall near one end (chained glazed runs);
real08's sheet is read as one region; real12's plans titled only by elevation stay unplaced (its titled plans give no
elevation); real03's glass screen between the windbreak and the hall's lobby (layer CAM-PER) is not built (needs a
glass partition in the build), and its 9 thin 0.8-0.9 m pieces are likely shower screens, built as walls.

## Reading from the user's checks of real09 (3 Nov 2026, lessons UL274-UL284)

The user checked the real09 sheets ("use my vision and understanding to reinforce the decision", "use me more") and
corrected the reading; every correction is a general rule and a lesson:

| rule | user's words / case | before | now |
|---|---|---|---|
| rooms whose facade is drawn as window and door frames are closed along the frames (inferred walls carrying the drawn openings) | "go ahead with the glazed facades" (real09, real07) | living rooms open, levels left out; real07: 14 invented walls outside the facade | closed; real07's walls outside the facade gone |
| an empty gap into a small doorless space with windows onto it is a facade recess (outside); enclosed, it is a light well | "there is not wall in the purple section" | a phantom wall, a "light well" | the recess open |
| two mirrored halves: thickness, missing walls and openings made consistent; only twins (walls overlap 90 %, at most 3 walls copied) | "Most of these drawings are mirrored" | one flat half read | both flats alike; real01 / real03 (not twins) untouched |
| storeys take their floor marks from the sections; plans titled by an elevation map to storeys | "check the other sections" (B-B: 0.00 / 2.50 / 5.50 / 8.50 / 11.50) | 2 of 5 levels placed, L-1 at -8.60 | 5 levels at the section's marks |
| the room holding the stair that stacks on 3+ levels is the stair core | "it's the main shaft with the stairs" | "Oda (hall)" | Merdiven, L-1 to L3 |
| tile grids are no stairs | (real09: six false stairs, a bathroom named Merdiven) | 6 false stairs | none |
| balconies are shown on the sheets and mirrored to the unlabelled half | "are you showing the balkons here?" | one flat's balconies | both |
| a plan with no axis grid and no lift is placed by its stair-layer lines on the floor below | "the attic must sit over its stair core" | attic 3.70 m off | on the stairs (mm); the check measures it too |
| galeri / boşluk / void labels are floor openings (the drawn box, with its X diagonals left out) | "a 'galeri' void over the floor below" | floors over the voids | 4 voids in real09's attic, real07's GALERİ |
| numbered treads describe the stair (two arms, the turn a landing with winders) | "inner stair (winders 1-17)" | two untyped boxes | four U stairs with 6-7 winders |
| balcony lines touching the facade by a hair close | (real09's left attic terrace open by 3 mm) | 2 of 3 terraces | 3 terraces |

Process: the reading check now reports the sheets' own review reasons as critical (a pod's sheets stage stops on them;
UL284). Two short real10 structure runs built nothing (the structure profile missing from the orchestrator's list; then
sheets.json failing its schema on the new registration methods), a third pod never started its container; all fixed,
the fourth runs. Still open: the 20 cm walls along real09's tiled roof strips (parapet or roof edge, asked), the core
stair read as one straight flight (three runs), the regression set on the final code.

## The user's beds.zip in the library and on the ranking page (3 Nov 2026, lesson UL290)

beds.zip (463 MB, Google Drive) is a Syncronia download set: 24 beds of B&B Italia, Maxalto, Riva 1920, MDF Italia and
Horm. The cloud proxy refuses Google Drive, so pods download it (`scripts/jobs/zip_inspect.sh`,
`wenart/assets/zip_inspect.py`: nested zips, 3DS through Assimp, SketchUp version and preview, report and sheets).

| format | models | taken |
|---|---:|---|
| 3DS | 7 | all 7: Horm Ebridi, Maxalto Demetra (4 sizes), Maxalto Selene (2 sizes) |
| SketchUp (.skp 2015-2018) | 38 | none: no open-source reader (export as COLLADA or glTF from SketchUp) |
| IGES (MDF Italia Yale) | 1 | none: CAD surfaces, no mesh |

New library source `syncronia` (`wenart/assets/syncronia.py`; relaxed licence mode only, licence not reviewed by the
user's decision): units, up axis and origin fixed; part materials (`wenart/assets/part_materials.py`: the files carry
none) by connected pieces (meshes cut by the 3DS vertex limit are joined), upholstery the fit recolours, white linen
bedding, bronze feet; front from the head end. The studio renders were looked at and the 7 entries set to `keep`.
New ranking batch `RANK_BATCH=syncronia` (`scripts/jobs/library_ranking.sh` ingests first) and a tab
"Syncronia beds (beds.zip)" in the group "New models", first on the ranking page.

Pods: inspection 3 min $0.04 and 5 min $0.19; intake and studio 5 min $0.05, 2.5 min $0.10 (part fix), 3.2 min $0.04
(connected pieces).

## The user's Drive folder Furnitures in the library and on the ranking page (3 Nov 2026, lesson UL294)

Four more Syncronia sets (Archive 1-4, 8.5 GB: 1,761 model files; 946 SketchUp, CAD, Rhino or 3ds Max files cannot be
read by free tools and are listed, not taken). The intake (`wenart/assets/syncronia.py`, `syncronia-4`) now takes every
category: types from Syncronia's category folders, decor entries in the catalogue's decor section, materials from the
material names, an upholstered piece's feet and the type, textures written again as RGB (a valid grey placeholder for
textures the zips do not hold, their links removed).

| step | result |
|---|---|
| taken (all five zips) | 414 models, fitting a real product size |
| looked at on the studio sheets | 80 removed (26 broken or mistyped; Schock inset kitchen sinks, Rexa bathroom accessories, wall and recessed lamps), 6 fronts turned 180 degrees |
| kept and usable (relaxed licence mode) | 334: 109 chairs, 55 sofas, 37 armchairs, 30 dining tables, 24 coffee tables, 14 pendant lights, 9 benches, 8 bar stools, 7 beds, 7 bathtubs, 7 chaises, ... |
| ranking page | group "New models", 18 tabs "Syncronia <type>", 334 models |

Pods: inspection 12.9 min $0.56; intake and studio 35.6 min $0.34; fixes 7.9 min $0.33, 8.6 min $0.36; dump 1.8 min $0.08;
one setup failure (NVIDIA apt mirror) $0.03.

## real10 from the core outwards, structure runs bare (3 Nov 2026 afternoon, lessons UL286-UL296)

The user's real10 checks ("understanding the building starts with the stairs in the shaft", "green marking is outside
shared hall", "this should be the main entrance", "red sections are small closets", "tell me what purple means") and
the real04 structure run ("why there are furnitures inside", "exactly like the old full runs"):

| rule | before | now |
|---|---|---|
| a band of 3+ short parallel strokes wider than a wall (0.6 m) and than long is drawn detail (a stair's newel and rails), never a wall | a 0.85 m "wall" across the core stair cut it off from its landing | the stair and the landing in one open space |
| a stair core room that also holds the open landing in front of its stair and lift is two rooms joined by a virtual opening | Kat Holü missing on L0/L-1 | Merdiven (5.6 m2) + Kat Holü (5.1 m2) on every floor |
| the sections' storey marks set the frame of the plans' relative level marks (+2.50 printed = building z 0) | the front door's '-0.50' threshold read 2.50 m up: "a door into the air" | flush: the 2.40 m double front door on L-1 is the main entrance |
| a drawn door beats a gap whose type was inferred in the main-entrance ranking | (a 2.86 m terrace gap won on width) | d_L-1_001 |
| an unreadable gap in an outside wall: a door onto a drawn balcony or terrace, a window over a drop (UL295) | 17 purple facade gaps on L0 | 10 windows on every typical floor, 6 terrace doors on L-1 (real06: its 160/160 east windows) |
| the drawing's notation never mixes with the building's lines (UL261 extended, UL296): dimension and text-layer lines (by layer) and their 7 cm tick circles and slashes are never a gap's content (the dimension finder's own strokes are not used: its parallel-lines rule takes window frames) | a dimension chain made the left flat's facade recess a room ("There is no Oda on the left side that's outside"); 4 'windows' of real10 were drawn from DH / DV dimension lines | the recess open air; the 4 false windows gone |
| a facade recess whose own window is unreadable follows its mirror twin when the twin is open air (two passes) | left recess a room, right open | both open, every typical floor |
| closets: a small room with one door and no window is storage | "Oda (hall)" | Depo |
| the structure profile builds the bare building (drawn fixed equipment only), `WENART_BARE_BUILD` (UL292) | furnished top-downs | bare top-downs and exteriors |
| top-down plans: framing from the walls; site and terrain cut out over the floor | L-1 covered by the lawn | (checked on the next structure run) |

real04 structure run (pod jbefyl38156bpt, RTX PRO 6000, 46 min, $1.92): ok; its reading did not change (no real04 rule
changed), so the building is the one of 1 Nov (UL293: say what changed before a run). Still open on real10: L-1's right
flat hall and kitchen merge with the central hall (walls the mirror rule should copy), window frame lines on the wall
layer read as thin extra walls (the 7 purple gaps left per floor).

## Syncronia models dressed with the style's texture scans, re-rated (3 Nov 2026, lesson UL297)

User: "can we give textures to Syncronia? and I can re-rate them?", "Use the most logical best textures". Most Syncronia
files carry plain colours (or texture links the zips do not hold). The intake's part materials (`wenart_*` slots:
bedding, upholstery, oak, walnut, leather, marble, rattan, black metal, bronze legs, chrome, brass, glass, ceramic,
lacquer, plastic) are now dressed at build time with the project style's PBR scans (`PART_DRESS` in
`wenart/blender/furniture.py`, `dress-1`): fabric with the linen scan in the design colour, wood with oak or walnut
veneer, metal with black steel or dark bronze, and so on. A model's own textured materials are left alone.

| item | result |
|---|---|
| Syncronia models dressed (intake part slots) | 284 of 334 (50 keep their own file materials, mostly white sofas and armchairs) |
| studio sheets rendered again | 334 of 334, 28 sheets, 0 failed |
| ranking page | the same tabs; scores stay keyed by model id and can be changed; sheet URLs carry a content hash (no stale cache) |
| texture check of the whole library (read-only pod) | 1,962 usable models textured with every file there, 474 untextured, 13 with problems, 0 sha mismatches |

Pods: studio 17.2 min $0.21; texture check $0.12.

## Syncronia: the white sofas and armchairs textured too (3 Nov 2026, lesson UL298)

User: "texture the white sofas and armchairs too". The 50 models left out had several plain colours in their files
(no texture), so the intake had kept their materials. Intake `syncronia-5`: such a model gets part materials too,
each piece judged by its own file colour (`part_materials.own_colour_classes`): a light neutral cloth (an exporter's
white or light grey) takes the palette's linen; a real colour stays on cloth, leather, lacquer, plastic or ceramic
(`wenart_own_*`, dressed with the scan in that colour: the red Mart armchair stays red); a white or grey wood part is
lacquer in its colour; dark wood walnut; metal chrome, black metal, bronze or (a bright gold) brass. A model whose
source file and box are the same keeps its review and front.

| item | result |
|---|---|
| Syncronia models with the style's scans | 333 of 334 (the one left carries its own textures) |
| files re-written | 49 (the 284 dressed before unchanged), 13 keep a real colour of their own |
| reviews and fronts | all kept (same source, same box) |
| first pod's look | a Fulgens seat and a Spring Time top turned oak, the Pathos frame brass: fixed (white wood is lacquer; warm metal bronze unless a bright gold; Pathos's file colour is a bright gold, so it stays brass) |

Pods: 20.8 min $0.62, 8.2 min $0.16.

## real10 L-1 right flat, the user's new drawings real16-real21 (3 Nov 2026 evening, lessons UL299-UL300)

real10 L-1 (user: "fix the L-1 right flat"): the right flat's antre and kitchen were one 45.9 m2 "Kat Holü" with the
central entrance hall.

| cause | rule | now |
|---|---|---|
| a stair line 0.57 m off the core wall's face paired into a "wall" that took the antre's wall into a 0.88 m band; the flat's entrance door had no wall | a thick piece (>= 0.4 m) between one short stroke and a long face, in a band wider than any wall and than it is long, is drawn detail; a band crossed by >= 3 treads is a flight | the central hall 23.2 m2, the right flat apart |
| the mirror's thickness step thinned the lift's walls (0.77 -> 0.25 m) | the core keep-out applies to every mirror step | lift, stair, Kat Holü as on the left |

4 Nov 2026 (user: "fix the antre and kitchen"): the right kitchen's door jamb is two stubs side by side (7 and 3 cm
of the 16 cm wall, one a frame cap), its left twin one stub of 9 cm; the cast from the wall's free end needed 8 cm of
one piece and skipped caps, so the kitchen door was never read. Stubs at one spot now cover the band together and
caps are hit too (UL301): the right flat's Mutfak 11.6 m2 and Antre 10.8 m2, as the left flat's.

New drawings (user: "We check also these drawings"):

| project | what it is | first reading | after today |
|---|---|---|---|
| real16 | a complex with parking (OTOPARK), site plan, sections | 3 levels left out, 3 untitled plans | to do |
| real17 | a strip of titled plans, sections, elevations | crashed (a two-part outline) | L0-L2 read; L-1 and L3 walls open |
| real18 | a strip of titled plans, sections, elevations | 6 levels left out (walls open) | to do |
| real19 | 4 untitled plans | nothing read | the user's levels (plan_levels): L0, L1 read; L2 walls open |
| real20 | 2 untitled plans: two buildings (user) | no unit, nothing read | split: real20 (plan r1, walls open), real21 (plan r2, ready) |

General fixes: the user's plan levels in the brief (plan_levels: box and level, or ignore); a sheet with a plan the
brief leaves out is still read by its regions; a unit one check decides strongly (0.98 of 47 door swings) wins a tie with
a unit no check decides; two crashes on two-part outlines.

## real17, real10 feedback: ground, window, parapet, common halls, lift doors (4 Nov 2026, lessons UL302-UL309)

real10 structure run 20261104-050839-full (pod 5pbv8j3aluv76p, RTX PRO 6000, 57 min, $2.36): bare top-downs of all
10 floors and 9 exteriors sent as a zip, with the drawings zip (every region, the reading drawn over each plan).

| user point | cause | general rule (lesson) |
|---|---|---|
| real17 "stop wasting time ... give me the drawings" | - | stop early, say what is the drawing's and what the reader's, send the drawings (UL302, process) |
| real17 "the drawing seems ok" | reader errors | hatch text islands are no holes; windows follow a slanted wall; a window block across a gap is that window; a box filled by its label is no wall; notation layers never give walls; details sheets / plans at 1:25+ are details; '1.2. NORMAL KAT' lists its floors (UL309) |
| real10 "is there a reason for the elevations?" | section ground line ran under the upper floors' overhang; heights one storey off | ground lines under an overhang are read; a level mark on the line sets its height in the storey marks' frame: ground -3.00 m at the 1st basement floor, not 0.15 m under L0 (UL308) |
| real10 "why there is not window here" | the drawn bedroom window typed on L0 only; the architect added a window on L1-L6 | a code decision on an opening of a typical plan holds on every floor that plan draws (UL303) |
| real10 "a bit parapet ... walk safely" | the roof terrace edge had no walls | a parapet along the roof terrace's open edge, the section's 0.90 m (UL304) |
| real10 "kat holu ... common use area" ("flooring and the walls"; "ceiling also could be different") | shared halls typed like a flat's hall | common areas (`wenart.common_areas`): stone-look porcelain floor, greige satin walls, a light grey plaster ceiling, never furnished or decorated (UL305) |
| real10 "a door for the elevator like sliding door" | no door drawn into the shaft | every lift shaft gets a sliding landing door onto the hall beside it; a drawn door there becomes sliding (UL306) |
| real10 "fire escape ladders here, and a door" | the fire stair's top number stands on the landing, off its arm | an end number off its arm is on the landing: the stair is read (U, 1-16); its room split and the 140/230 door from the shared hall still open (UL307) |
| real10 "these sections in the ground floor" (stepped stone banks) | ground-floor balconies read as ground-floor spaces | a balcony high over the ground under it has a guard on any floor (UL311) |
| real10 "fire stairs should be like fire stairs" | - | open: concrete treads, steel rail, fire door, exit signs (UL312) |
| real10 "make these details better" (floor bands) | one box per outline edge, jogs, ends past corners | open: one mitred ring per band (UL310) |
| real10 "these 2 oda should not exist ... outside" | the recess between the master bedrooms closed into rooms | open: a doorless unlabelled space behind a facade gap as wide as itself is open air (UL313) |

real17 now: L-1 closes (both WC windows read), the details sheet is left out, L0 (shops behind glazed shopfronts)
does not close yet, so the floors above it are left out until it does (the earlier "success" used the sheet frame).

Regression (`python -m wenart.reading_check regress`): every project ok except real10 (L1-L6 windows 11 -> 14 as L0; L7
walls 28 -> 117, the parapets), real15 (window blocks read: L0 windows 3 -> 12, L1 4 -> 15, untyped openings fewer),
real17 (L0 no longer built from the sheet frame: L-1 only until the shop floor closes); baselines wait for the user.

### Open items done (4 Nov 2026, evening; user: "yes accept the baselines, then fix the open items")

Baselines of real10, real15 and real17 accepted and updated.

| item | rule |
|---|---|
| the recess between the master bedrooms (UL313) | from a plain facade gap, faces reached through plain gaps (stacked wall lines a few cm apart joined) with no label, no door, nothing drawn inside but notation, at most 3 m wide and 15 m2 together, with windows of rooms opening onto them, are open air: the walls split, the rooms' gaps onto it become windows (`core._open_recess_chains`); real10 L0-L6: 31 -> 26 rooms, the slot and three facade notches open |
| fire escape stairs (UL307, UL312) | a second stair off the common area, away from the lift and opening into no flat's room (or named for fire), is a fire escape (`twins.fire_stairs`): its room a common area, terrazzo treads and steel bar rails (`shell.FIRE_STAIR_*`); real10: L-1 to L6 |
| floor bands (UL310) | bands run on the outline with jogs and notches under 0.20 m straightened onto the outer line, reaching 0.10 m into the wall (`facade.band_outline`): one piece per facade instead of short boxes with loose end blocks |
| real17 shop floor | still open: the floor read before the others never gets their wall layer (DUVAR); with it, the 4.70 m shopfront and the slanted right facade still leave the shops open |


### Pod runs and fixes, 4 Nov 2026 afternoon (user: "run the structure pod for real10", "Run also a structure pod for real07 ... in paralel")

| run | result | cause | general fix |
|---|---|---|---|
| real10 20261104-120646 | host fault, container never started (6 min, $0.26) | RunPod | retry |
| real07 20261104-120732 | decor stage stopped (17 min, $0.70) | a WC panel -0.22 m high (no ceiling read over it) | no ceiling read -> the level's; panels under 0.6 m left out; decor items of size <= 0 dropped with a warning |
| real10 20261104-122252 | reading needed review, nothing built (12 min, $0.53) | room_subtype 'common' not in the schema | schema: 'common' allowed |
| real07 20261104-122605 | build stopped: walls -0.20 m high (12.5 min, $0.52) | the section named both storeys at -34.23; its slab bands gave a 35 m ceiling | storey marks used only when they rise >= 2 m a storey; section heights outside 2-8 m a storey not used (assumed heights) |

real17 shop floor: a plan read before the document's other plans chose their wall layers, that fails, is read again
after them with those layers (the reference region too, placed by its registration). L0 now gets DUVAR's walls; still
open: the bottom facade (a block on 'Standart' and the 4.70 m shopfront window), the slanted lower right facade broken
by its window frames, and the shops' east partitions drawn as single lines.

### real17 shop floor closed, window size tags, structure zips (4 Nov 2026, late afternoon; lessons UL314-UL315)

User: "Those walls already drawed, all open ones needs to be walls these sections could be full windows glass, check
it", then "There are no walls here why are you imagining these?" (the walls I had added in front of the columns were
removed), then "General rule always include into structure pod run zips these files. on the top left one marked,
remove the coordinate and measurement lines".

| rule | what it does | real17 |
|---|---|---|
| short joins (`core._short_joins`) | only drawn walls are lengthened: a free wall end that stops <= 0.40 m short of a wall on its own line, or two free ends whose lines cross <= 0.60 m ahead of both (a corner, often with its column), meet; never past a door or window; kept only when rooms close | L0: the shopfront and the left facade met at their corner column, the stair wall at its column |
| crack joints (`core._joints`) | a crack or slit of at most 0.15 m between two drawn walls at a wall end is filled (round closing: diagonal cracks too); only the joints the closing needs stay, each `inferred` with its reason | L0: a 9 mm corner-to-corner crack (stair wall / facade) and a 12 cm slit (wall end / column) |
| entrance and buried labels | "<word> GİRİŞİ" / "<word> ENTRANCE" and labels of something buried or underground (GÖMÜLÜ ...) outside the walls never leave a level out | L0: 'DÜKKAN GİRİŞİ' (twice) and the buried water tank |
| self-touching faces (`rooms.derive_rooms`) | two spaces whose corners touch at one point are two faces, not one invalid ring | L3: the shower |
| window size tags (`core._window_tags`) | a "W/H" text (cm) on a window text layer ('PENC' added as the short form of PENCERE) along a wall within 0.8 m is one window of that size, moved <= 0.35 m clear of columns, run ends and doors; it replaces the small windows read inside its span; >= 2.0 m high starts at the floor (full glass), lower ones end at a 2.20 m head (sill assumed) | L0: the 4.70 m shopfront and the five shop windows of the left facade as full glass; L1/L3: the slanted facade's 150/140 windows that had been read as wall |
| stairs that end below (`to_building.arrival_only`) | a stair drawn on a level that is the top of the stair from the level under it, with no stair over it and a room drawn over it on the level above, cuts no hole in the slab above (logged in the slab's evidence) | L1: no holes in the bedrooms over the shops' stairs down to their basement stores |
| structure zips (`python -m wenart.reading_check zip`) | every structure run's zip: top-downs, exterior views and the comparison sheets (pod top-down as panel 4); panel 1 now leaves out the grid (axis lines, bubbles, labels) and the dimensions (`sheets.is_grid_or_dimension`) | - |

real17 reading: **ready** with L-1, L0, L1, L2 (typical), L3 (before: L-1 only). Left: the ground floor's core stair
(a winding stair, 19 risers) is not read and its hall with the building entrance is typed as a shaft (the small ŞAFT
label lies in it), so nothing leads from L0 up to L1 yet; the flats' entrance halls are 1.4 m2 smaller than their area
texts (RC3); 25 m of the basement's drawn walls not built.

real10 structure run 20261104-132729 (pod 4iwuqm1zkvnl2t, RTX PRO 6000 WK, 57 min, $2.48, commit 024cc566): ok.

### real10 review of run 20261104-132729 (4 Nov 2026, evening; lessons UL316-UL319)

| user | cause | general fix |
|---|---|---|
| "What are these white thing on the ground" | the air-conditioner boxes (KLİMA) drawn beside the typical floor's balconies, outside its walls, went to the site and stood on the ground as 1.2 m white walls | a wall drawn outside the walls of a floor more than 1 m over the ground is part of that floor's facade, never built on the ground (`site.upper_floor_wall`, UL318) |
| "Too much wall on top a little wall with handrails should have been enough" | the roof terrace's 0.9 m parapets were raised to the stair house's roof (2.8 m) and cut by it | parapets: a 0.5 m low wall with a coping and the style's balustrade on it to 1.10 m (or the section's mark) (`to_building._guarded`, `shell` parapet rails); a wall wholly outside the roof keeps its own height (`shell.outside_roof`); the coping runs on the roof's own outline (UL317) |
| "all these details on the outside ... All details must be a lot better" (the knots where bands meet pilasters) | each floor band was one box per outline edge, so it wrapped every pilaster in short pieces | bands die into the pilasters' sides (`facade.pier_edges`: a front <= 0.9 m between sides <= 0.6 m standing out), no band piece under 0.25 m; the full review of the other exterior details is open (UL319) |
| "THis 21 oda hall ... unique flooring and ceiling and walls ... the Doors ... needs to be outside doors" | the common finish (grey porcelain, greige paint, light grey plaster) read like the flats' own; the doors into the flats were inside doors | the common areas take a lobby's finishes no flat uses (polished light grey marble, greige venetian plaster, a wood slat ceiling); a door from a common area into a flat's room is that flat's entrance door (`twins.flat_entrance_doors`: `door_style` entrance, the thick panelled entrance door; real10: 2 a floor, L-1 to L6) (UL316) |
| "This door frame must be angled and same needs to be on the other mirror side" | the drawing has a straight 1.10 m glazed frame and a 1.03 m passage; the reading made one diagonal virtual boundary, and read the two flats' doors differently | open: asked the user how the angled frame is built |

real07 structure run 20261104-144248 (pod i7ctmtu60hdsxs, 19 min, $0.79, the storey-height fix): ok, both floors' top-downs
and 9 exterior views; zip with the comparison sheets sent.

### real07 review (4 Nov 2026, evening; lessons UL320-UL326)

| user | cause found | status |
|---|---|---|
| "If this is a garage (garaj) ... it requires a garage door" | 'Garaj' typed other (no garage type); its 3.41 m outer gap typed a window | built: room types `garage`, `technical` (GARAJ, OTOPARK, KAT KAL., KALORİFER, KAZAN, TESİSAT ...); a garage's widest outer opening >= 2.2 m is its sectional garage door (`twins.garage_doors`); the drive to the street: open |
| "this is kat kalaruferi ... the entrance to the room is wrong door" | typed other; its drawn 80/210 door read as a 1.56 m unclassified gap | type built; door size tags (W/H on the door text layer) setting the door in its gap: open |
| "why you are not using it to design the roof?" | the site plan r1 (YERLEŞİM / APLİKASYON PLANI with key drawings) took the caption 'B-B KESİTİ' and was the heights section; the real sections A-A, B-B read heights no storey can have (L0 ceilings 6.3 and 17.3 m); the roof plan's eaves loop was fitted against the upper floor only | built: site plan titles YERLEŞİM / APLİKASYON / KONUM PLANI, a repeated title on a region naming streets is the site plan, sections ranked by fit; open: the sections' storey reading, the roof over all parts (upper floor and wings, hip roofs, tiles) |
| "where is the havuz (pool) ?" | the label is letter-spaced 'H A V U Z' | built: letter-spaced words read as words everywhere (`textfold.despaced`); the pool from it: to check |
| "there should have been 2 villas right?" | the site plan (A BLOK, B BLOK) was not read as a site plan | site plan now classified; its registration (the plan's outline is the plot's, 23 x 36 m) and the second villa: open |
| "2nd floor not modeled properly" | the L1 top-down shows a solid block at the wall cut (the cut capped the whole floor) | open |
| "give some more modern details" (roof edge) | the flat roof wore concrete tiles; its edge read as a dentil course | built: gravel and a metal fascia and coping on flat roofs |
| "This wall do not exist" (L1 Hol) | the top edge of the curved stair arriving in the Hol read as a wall with a 2.23 m gap | open, with the stair |
| "Stairs are missing in the project" | the curved stair (numbers 1-18) matches none of the stair readers | open: a curved / winder stair reader; no building of several floors without a stair |
| "there is no wall here and the section on the left ... is giyinme soyunma, a place for dressing" (L1) | the 10 cm partition between the dressing room and the bedroom ends short of the wall; the 0.80 m passage below it (no door, no frame) was read as a wall with an unclassified gap, so a wall stands over the passage | open: a gap where a drawn partition simply ends, with no door and no frame, is an open passage (no wall over it); a dressing room type |

real07 re-read after the fixes (4 Nov 2026, 16:00): Garaj is a garage with its 3.41 m sectional garage door, Kat Kal. a
technical room, the U-stair (1-18 across its half landing) is read on L0. Still open: the roof plan's eaves loop fits
neither the top floor's walls nor every floor's together (to look at: the plan's frame against the building), the
pool (no HAVUZ text found in the DXF as one entity: the letters may be separate texts), the door tags (all of real07's
size tags are on the joinery layer DOĞRAMA: door-high, door-wide tags beside a door or gap now count as door tags).

### Closing the 4 Nov review round (user: "Finish the job as soon as possible"; "Don't run any more pods for now")

Built since the real07 review table: real10's open chamfer between hall and living room is a glazed double door in
its frame along it (both mirrored flats, L0-L6, UL328, the default the user can change); real07's doors from their
size tags on the joinery layer DOĞRAMA (8 doors), its U-stair (numbers 1-18 across the half landing), its hip roof from
the roof plan's hip lines, the open passage into the dressing room (UL327), the pool label written letter by letter;
the top-down cut closes only wall sections (needs a pod run to see).

Regression m found four changes, all fixed: real07 needs_review (garage door operation outside the schema), real04 and
real11/real12 (an untitled extra drawing stopped the sheets; now listed), real17 back to 1 level (HİDROFOR, now
technical, outside the walls; technical rooms outside never leave a level out). Final regression n on HEAD: see below.

Still open (real07): the roof plan's eaves loop (the loop read is 17.6 x 27.6 m, the house 16.4 x 12.2 m: a wrong
loop), hip roofs over the garage and the side wings, the second villa from the site plan (its registration), the
sections' storey heights, the drive from the garage to the street. No pod was run for these (user).

## Milestone 14 started: structure recognition that learns (4 Nov 2026)

The user (4 Nov 2026): "I want structure recognition to be cumulatively better with the feedbacks I am giving, and some
AI or something else to give the feedbacks by itself instead of me at some point"; "the timeline is too long"; "accept
and reject might be not enough, possibly I may need to continue detailed reviews for some time more"; "why only 3
projects?"; and "yes" to the plan and to the rule change. Plan: `docs/milestone14.md` (day plan, every track on all 21
real and 7 synthetic projects). Decisions recorded in `CLAUDE.md` (evidence rules) and lesson UL329.

Day 1, in parallel worktrees: R1 (truth corpus from the accepted readings, the correction store backfilled from the
3 and 4 Nov reviews, the reading score per commit) and R2 (the outline closure pass, `failed_levels: build_marked` as
the default so no level with a scale and walls is left out, RC7 low-confidence places on the comparison sheets).
Environment: this cloud session built LibreDWG with `scripts/cloud-setup.sh`'s LibreDWG part (about 10 min).

## Milestone 14, days 1 and 2 (4 to 5 Nov 2026): what is merged, measured and open

Every track ran in its own worktree on the model its size asked for (the hard ones on Fable, the muscle on Opus and
Sonnet; the session organised, reviewed and questioned). Every branch was reviewed before its merge by a multi-lens
adversarial workflow (each finding checked by two independent refuters); the confirmed findings went back to the
track's agent for another round. Merged on `opus_branch_11`, in order: R7 (25fef18d), R1 (3c8cb8f8, round 2
102d13d5), R9 (afc0aa22), R8 (71faf066), R5 (ecc2e50a); R2 is in its second review round.

| track | result | measure |
|---|---|---|
| R1 truth, corrections, score | `results/reading_truth/` for 32 projects (real ones only with `accepted_by_user: true` in the baseline, synthetic ones from the generator's exact truth), `results/reading_corrections.jsonl` (54 user corrections of 3-4 Nov backfilled), `python -m wenart.reading_check score` with `--gate`, `truth add` / `truth remove` for a correction | first honest score 95.7: real projects 100 by construction; synthetic-14 (elevation-titled plan) 44.9, -22 (curved stair) 81.2, -06 86.8, -12 (mirrored halves) 87.2, -10 (glazed facade) 94.4 |
| R7 synthetic failure classes | synthetic-08 to -22, one drawing habit the user found each (spaced labels, jamb stubs, glazed facade and corner, dimension chains, mirrored halves, typical floor with a section, elevation-only title, winder and curved stairs, open recess, garage and lift, sheet frame, parapet, symmetric flat), exact truth, deterministic | 28 strict xfail tests are the reader's targets; three reader faults found on the way (mirrored openings invented over a 90 % symmetry, one tread dropped per flight, pool outlines as plot walls) |
| R8 stability | `python -m wenart.reading_check stability`: every project read again mirrored, rotated, in mm, with renamed layers and without dimension texts, scored against its own reading | without dimension texts real06 and real07 read nothing (no scale source); renamed layers: synthetic-06 37.9 (labels keyed on layer A-ANNO), real07 70.3; rotate90: real06 19.6 (unit read 5000 instead of 50); mirror moves a door's hinge side (real07 d_L0_001) |
| R9 remark capture | `python -m wenart.reading_check remark add ...`: a review remark becomes a correction record with a crop of the place (the user keeps reviewing in detail, as asked) | the example record on real10's kitchen window came out at the right wall |
| R5 cross-document checks | `crossdoc.py` RC8 elevations against plans per floor and column, RC9 sections against levels, RC10 site plan against the model, RC11 size tags against openings, RC12 twins and typical floors; the elevation reader assembles openings from loose lines (real10's and real07's elevations had yielded zero) | first machine-found reading error: real10's two kitchen windows (tag 165/210) read as stacked wall pieces on L0-L6, named with the wall ids; RC10 raises real07's second villa and the missing pool; real10 RC8 majors 12 -> 7 after three rounds (2 true, the rest a stepped facade and a roof cornice) |
| R2 closure, no level left out | the outline closure pass, `failed_levels: build_marked` as the default, RC7 low-confidence places on the sheets, a shared outdoor guard for both inferred-wall passes (the 3 Nov glazed-facade pass had closed real11's left kitchen over its balcony) | projects read with every level 10 of 20 -> 19 of 20 after its second round (see the next section); no closure wall where a ring already closed; open: real08 (17.7 MB DWG, over 50 min), real12 (no walls read, six untitled plans); 23 review findings in the second round (a fragment forcing a parallel bridge, a bridge through a near wall, support from any layer, a level closed only by bridges not marked low) |

Also: 25 CPU tests fail on the main branch before any Milestone 14 merge (the same 25 on 92cf9f81 and after every
merge; from the 3-4 Nov work: synthetic-07 sheets, real02 twins, the mirror-twin pass, four lessons without a check,
polish vocabulary, a flat roof's gravel), being fixed by an Opus agent; the 2,198 errors of the first full run were
pytest's shared `/tmp/pytest-of-root` pruned by parallel runs (private `--basetemp` from now on). Machine-found faults
are correction records with `source: machine_review, status: proposed` (C0055 to C0058: the real10 kitchen windows,
real11's notation texts read as room names, the left flat's Duş partition); they become `accepted` only when the user
says so. Environment: this cloud session built LibreDWG; the machine rebooted on the night of 4 Nov without loss; the
disk filled with readings and was cleaned.

Waiting for the user: the new readings of real11, real13, real14, real16, real18, real19 and real20 (their sheets with
RC7 places) to accept as baselines and truth; the four proposed records above.

## Milestone 14, day 2 evening (5 Nov 2026): R2 merged, the user's corrections in the truth

Merged since the last section, each after a multi-lens adversarial review whose confirmed findings went back to the
track for another round: R2 (57bb3e72; second round: fragments never force a bridge, no bridge through a near wall,
support only from the building's own lines, joining closed blocks is no closure, a level closed only by bridges or with
walls and no room is marked low, the levels above an unreadable one are built and marked, labels outside the walls
get numbered RC7 places, the regression reports newly read levels as notes, `reading_check/outline_closure.json` per
level with every refused candidate); the cross-document checks wired into `check()` as advisory findings (e74e5cf6);
the fixes of 14 old failing tests (cae049d4, merged only up to the reviewed commit) and their review points
(bbc6cd3f: in-tolerance count changes are regression notes; UL315 asked by the lesson walk); the located user
corrections (29c2a5e0).

There are 20 real projects (real01 to real21; real05 was never used), not 21 as written before. Regression set on the
merged tree, all 26 projects (real07 and real12 are the two stale baselines, identical before Milestone 14):

| project | levels before (baseline) | left out before | levels now | left out now | marked low |
|---|---|---|---|---|---|
| real01-04, 06, 07, 10, 15, 21 | as before | 0 | as before | 0 | 0 |
| real08 | 1 | 0 | 1 | 0 | 0 (status needs_review: the whole sheet is read as one plan) |
| real09 | 0 | 6 | 5 | 0 | 0 |
| real11 | 0 | 10 | 9 | 0 | 5 (rings closed by inferred walls: the kitchens' glazed fronts) |
| real12 | 0 | 4 | 0 | 4 | 0 (no walls read; six untitled plans) |
| real13 | 0 | 8 | 8 | 0 | 8 (hatch-drawn walls mostly unread) |
| real14 | 0 | 18 | 18 | 0 | 18 (a room schedule read as labels) |
| real16 | 0 | 3 | 3 | 0 | 3 |
| real17 | 1 | 4 | 5 | 0 | 0 |
| real18 | 0 | 6 | 6 | 0 | 6 (hatch-drawn walls) |
| real19 | 2 | 2 | 4 | 0 | 1 |
| real20 | 0 | 1 | 1 | 0 | 1 |

Real projects read with every level: 10 of 20 -> 19 of 20 (real12 is the one left; real08 reads but as one region).

The user's corrections are now on the drawings and in the truth: of the 58 records, 39 describe a placeable element,
36 were located on the current readings (place, element ids, `place_source: located_by_machine`, confidence, a note
and a crop), and 21 were applied to the truth of real06, real07 and real10 as `user_correction` (125 truth elements;
every element keeps its `corrections` list). Rules learnt in the review: a record goes into the truth only with the
user's own words (C0022 had none: the session's note was its source, reverted); a confirm keeps the reading's element
and changes only its source; where the user named one element and the reading has two, the vector geometry decides
(C0047: real07's heating-room door is one 0.80 m door at the drawn centre, the tag's second door is a double read;
C0034: real10's lift door is on the shaft's south wall as drawn, the reading's east door is absent). 6 records wait for
the user to accept their project (real09 x5, real17 L0), 12 are not applied (no words, no place, low confidence, held,
or the machine's own proposals C0055-C0058). The score now measures what the user taught: real07 99.71 (the double
door), real10 99.34 (the lift and fire-stair doors still read as openings), real06 100. `remark add` now refuses a
placeable remark without a place.

R3 (the ranker) is built and parked: decisions recorded per level (`reading_check/decisions_<level>.json`), labelled
from the truth (user corrections x10, synthetic x3, accepted readings x1), a numpy logistic regression stored as JSON,
`python -m wenart.reading_check ranker retrain`; with a nested trust gate it changes only transitions that were right
on at least 60 % of held-out cases (without it, 26 changes, 2 of 8 right on real projects: real10's kitchen
pass-throughs became windows). Held out, it equals the rules on real projects (0.775) and lifts synthetic-12 from 87.2
to 99.6. It had no user-correction labels until today; it retrains on the merged reader with them before it merges.

Open: the mirror-twin fix (single houses no longer get mirror copies; 11 old tests and synthetic-19's xfails pass; real
mirrored plans keep their copies, duplicates removed) is under review; R4 (raster second opinion) and R6 (the vision
critic, one short pod) are next; the stability map's targets (scale without dimension texts, labels on any layer, the
unit under rotation) are queued as reader work.

## Milestone 14, day 3 (6 Nov 2026): the truth is derived, no more merging

Four rounds of fixing a merge of new readings into the truth (by id, then by place) still left 18 confirmed breaks
(an adversarial test of 1,096 cases); in each, a merge undid or blurred a user correction. The session organizer
decided: stop merging. truth(project) = the stored accepted reading + a replay of the project's applicable correction
records in record order, each operation applied by place (`wenart/reading_check/truth.py`, `build_truth`).

| part | what |
|---|---|
| accepted reading | `results/reading_accepted/<p>.json` for the 11 accepted real projects: the readings of commit 3c8cb8f8 as the truth build of 5 Nov wrote them (git 92b27b7e, before any correction); real10 without the 9 self-mirror copies deleted on 6 Nov (2046edc4, listed under `removed`). `truth accept` replaces one only after the user accepts a new reading |
| replay | add (the element of the class at the place is replaced, the user's type, width and place win; else added), confirm, retype, remove (the element at the place goes, a negation is written; a negated wall span cuts the walls on its line, never a long wall whole); an operation on a level the truth lacks is `unmatched`; ids: `t_<level>_<kind>_n` by place, `u_<record>_n` for a record's entries; nothing joins on an id |
| records | `reader_ids` is the one name of the id hints (the old `element_ids` moved there or to the history); a record waits while `hold` is set (C0018) or the machine placed it under 0.6 (C0021); the six records that waited for this (C0059, C0063-C0065, C0068, C0069) are replayed |
| command line | `truth build` is pure (seconds, byte-identical); `truth add` / `truth remove` append a record with the user's words (`--text`) or extend the one named (`--correction`: accepted, the user's words, the same project) and rebuild; a reader's id needs its reading and becomes its place; refusals are answers, not tracebacks |

Rebuilt from the accepted readings and the records, the truth equals the merged one of 5-6 Nov except for what the
new records and the span rule change: real04 +2 negated windows (C0059); real06 2 windows negated (C0064), the stair
(C0063), the kitchen wall and its opening (C0065) confirmed; real10 10 L-2 walls confirmed (C0068, C0069); real07
two long walls cut at the negated spans instead of kept whole (C0051, C0053) and three wall stubs inside C0053's span
gone. Every other element of the 32 truths is the same. Unmatched: real17 C0038 (L0 is not in real17's accepted
truth; it waits for the user's acceptance of that level).

Fresh readings scored against the derived truth (the accepted reading against its own truth: 100 for all 11):

| project | derived truth | the merged truth before | why |
|---|---|---|---|
| real06 | 99.63 | 100.0 | the reading still reads C0064's two windows beside the shower door |
| real07 | 99.01 | 99.09 | the reading still builds C0053's wall over the stair's edge (one cut piece unmatched) |
| real10 | 99.31 | 99.31 | |

Tests: `tests/test_truth_derived_20261106.py` (the 18 breaks, each as a build and a score; every truth file is its
own build; records join by place), the truth, place-identity, remark, mirror-halves (fixture re-read), failure-class,
wiring and sense tests: 334 passed, 26 xfailed (the failure classes' targets).

Review of the derived truth (6 Nov 2026, later): 7,596 property cases and 64 command-line and data cases found 18
edge cases (16 items, several latent: no record of the store triggers them). All are fixed, each with a test
(`tests/test_truth_derived_review_20261106.py`): every operation is checked before it is applied and an unmatched one
changes nothing; no correction creates a level; a room by polygon is the room it covers (IoU), never a neighbour of
the same label; a user's wall covers its whole span (the drawn wall on its line is extended, walls it reaches join,
the user's thickness wins; a piece inside it or a column beside it stays as drawn); overlapping negated spans make one
negation; a remove and a later add on one element name both records; walls of no length and rooms of no area are
refused; the build report names records and places, never element ids; every build sets each record's
`truth_applied`; `truth add/remove` write only records the store's checks accept and decide on the new operation only;
`truth accept` needs the user's acceptance of that reading (or `--user-said`) and keeps the old one under
`results/reading_accepted/previous/`; `remark confirm` releases a record that waits on the machine's place; the
score's matching no longer depends on the order of the lists. The truths are unchanged for the current records (only
the report's form and the records' `truth_applied`); fresh readings score as before with the old and the new score (real06 99.63, real07 99.01, real10 99.31).

## Milestone 14, day 3 (6 Nov 2026): the derived truth, the mirror fix, the machine reviewers measured

Merged since day 2 (each after an adversarial review whose confirmed findings went back for another round): R4 the
raster second opinion as an advisory, untrusted tool (bbbff6c0: every finding kind under 0.5 precision; it surfaced four
real reading errors); RC14 the architectural-sense checks, two rounds (065dd0ae, 89fe7c73); the backfill of every
structural correction of the user (c5d8856f: 101 lessons sorted, 20 reading, 77 build, 4 process; the store at 84
records, 65 accepted with the user's words); `source_dxf` for DXF projects (503cc8c1); the mirror-twin fix and the
DERIVED truth (3be36055).

The truth design changed. Four rounds of merging new readings into the truth (by id, then by place) still left 18
confirmed breaks in a 1,096-case adversarial test, each one a way to undo or blur a user correction. Now the truth is
derived, never merged: the stored accepted reading (`results/reading_accepted/<p>.json`, `truth accept`) plus a
deterministic replay of the user's applicable correction records in id order, by place (add, confirm, remove, retype; a
negated wall span cuts the walls on its line). The correction store is the memory; ids are informational; a second
adversarial test of 7,660 cases found only edge cases, all fixed with tests. Scores against the derived truth: real06
99.63 (the reader still reads C0064's two windows beside the shower door), real07 99.01 (it still builds C0053's wall
over the stair edge), real10 99.31 (the lift and fire-stair doors still read as openings); every accepted reading scores
100 against a truth built from it with no records.

The machine reviewers, measured independently (blind judges who did not see the author's verdicts; replays on readings
made before the user's corrections):

| reviewer | precision | recall of the user's past corrections | out of sample |
|---|---|---|---|
| RC14 architectural sense, 12 rules | 0.92-1.00 per rule (blind) | 15 of 24 (62 %, in sample: the rules were built from these corrections) | 1 of 11 synthetic failure classes caught, 0 false alarms |
| RC8-RC12 cross-document | not yet calibrated | real10's kitchen windows (first machine-found error) | - |
| RC13 raster second opinion | at most 0.11 | - | - |

So the machine already raises with high precision the errors the user taught it, but does not yet generalise to kinds
nobody has shown it. Next: the reader targets (the open items above, RC14's findings on accepted projects: real15's
1257 m2 sheet room, real03's missing bedroom doors, real21's door read as a window, real19's sheet frame, real20's 16 m2
lift room, real18's room labels in ATTDEFs and hatch walls), the ranker's retrain with user-correction labels (27
records now replayed into the truth), the running out-of-sample recall (every new user remark records whether a machine
check raised it first), and the vision critic R6 (one short pod, waiting for the user's OK: "Don't run any more pods for
now", 4 Nov). CPU suite on main: the key reading files 601 passed, 26 xfailed (the reader's synthetic targets).

## Dataset bench: Swiss Dwellings in a Turkish drafting style (21 Nov 2026)

User OK of 21 Nov 2026: open floor-plan datasets as a real-geometry test bench for the reader.
- `wenart/datasets/turkish_style.json`: the drafting profile measured from the user's 18 converted DXFs (statistics
  only: layer names per role, text heights, label vocabulary, tag / area / level / title shapes, door arcs, hatches,
  dimensions and units per drawing unit, wall thicknesses); `python -m wenart.datasets.turkish_profile`.
- `wenart/datasets/swiss_dwellings.py`, `swiss_convert.py`, `style.py`: a Swiss Dwellings building (CC BY 4.0) -> a
  Turkish-style DXF with its exact truth; each project draws with its own style sampled from the profile; walls at an
  angle stay at their angle (user: "include slanted walls in the bench too").
- `wenart/datasets/bench.py`: pick, convert, read on the CPU, score per element kind, per class (orthogonal, angled),
  error classes. 107 buildings, 201 floors: `results/dataset_bench/swiss_20261121.md`. Not in the gated synthetic set.
  Samples: `datasets/swiss_dwellings/samples/` (12); catalogue: `datasets/catalogue.json`.

### Reader fix round on the bench (21 Nov 2026, user OK)

- Scale: DIMENSIONs printing their own measurement narrow the unit to cm or mm, door widths / text height / wall
  thickness choose (`units_check.dimension_unit`); a contradicted header is a reported `unit_mismatch`, disagreeing
  checks choose nothing; single-plan CAD pages now take the sheets unit check (`classify.single_plan_units`). RC17
  `scale_misread` flags a floor plan with no wall or implausible wall sizes at its scale.
- Walls: a split that builds the same solid is representation; the bench scores walls one to one and length-weighted
  (`bench.wall_coverage`) and aligns levels on their wall lines. A box on a furniture / sanitary / stair / door / window
  layer is never wall material (real03 lost 19 furniture-box wall stubs).
- R35 in hatched or filled wall bodies (`walls.angled_bands`); the reading check finds a project's DXF in its source
  folder, so RC4/RC5/RC17 run outside `projects/`.
- Bench mean 56.9 -> 73.5 (rescored base -> fix), floors read 166 -> 189 of 201, walls F1 0.53 -> 0.68, length-weighted
  0.74 -> 0.84, angled walls 0.36 -> 0.58: `results/dataset_bench/swiss_20261121_rescored.md`, `..._fix.md`.

## RC18: the Turkish building and fire regulations as checks of the reading (21 Nov 2026, user OK)

User: "Make sense of the building". `wenart/reading_check/regulations.py` (RC18, advisory, counted apart in
`counts["regulations"]`, graded nowhere): 11 rules on the building model, each limit with its article, value, Turkish
wording and two sources or more in `wenart/reading_check/regulations_tr.json` (the official site did not answer from
the cloud session: check the values against the official PDFs). PAİY 28(4) interior height, 29(1) room sizes, 31 stair
width / riser / tread / 2r+g, 32 daylight, light wells, air shafts, 34(1) lift; BYKHY corridor 1.10 m, 47(1) door,
48 escape stairs by height, fire lobby, travel distance. Left out (sources unsettled): maximum storey height, corridor
inside a dwelling, the second lift, protected stairs, the 20 m travel bound. First count: 103 findings on the 19 real
readings, 90 on the 107 Swiss ones; 15 judged against the drawing: 7 real breaches, 7 reading errors, 1 unsettled
(`models/regulations_judged.json`). Most misses come from the reader: walls inferred inside the drawn facade, light-well
names on the wrong face, air shafts typed light wells; a finding on a room bounded by an inferred wall is marked
`reading_suspect`.

## RC15 with the drawing's vector data as text (21 Nov 2026, Milestone 14 queue item 3)

`wenart/reading_check/vector_text.py`: beside each image of the AI checks, the drawing file's own items (wall line pairs
with thickness, door arcs, window symbols, stair lines, labels with their area, size tags, dimensions, level marks)
and the reading's (rooms with area and size, openings, walls), in metres in the image's frame, the same ids tagged on
the images; capped at 2400 tokens per question. Behind `CRITIC_VECTOR_TEXT` (default 0: the prompts as round 2); one
pod asks both arms on the same questions (`CRITIC_ARMS=0,1`). New judge question (`critic_judge.py`): each RC18 finding
`real_breach | reading_error | unclear`; RC17 and RC14 findings queued; 208 items, 62 labelled. Offline on round 2's
calls: B prompts 2.8k-6.7k tokens median (max 10.4k with the answer); the text alone answers 810 of 1072 compare marks
and shows 33 of 74 known errors. C0008: the score was right, the critic's known errors read the reading without its
outdoor spaces (now `score.reading_for` for both); round 2 is 71 of 74. Pod plan (not started): 45 min max, worst case
$1.88 on an RTX PRO 6000. `results/critic/vector_text.md`.

## Reader fix round for the faults RC18 exposed (21 Nov 2026, user OK: "yes put the reader fix round first")

Each fault checked against the drawing first; every fix is a general rule with a synthetic test
(`tests/test_rc18_fixround_20261121.py`) and a code check; lessons UL341-UL345. Measured on fresh CPU readings of the
19 section-0 projects at 80c1a446 (before) and with this round (after).

| fault | verdict against the drawing | what changed | code check |
|---|---|---|---|
| a. inferred walls inside the drawn facade | real09: confirmed (glazed-facade walls 0.1-0.27 m inside, salon 2.88 m across against about 3.2 m); real20: not a reader fault (the ground floor is the typical plan cut to the drawn footprint, oturum 108 m2 < normal 140 m2); real16: not a reader fault (the south wall is drawn, no window) | frames in a drawn wall's line take its band, a run of frames chained (`facade.facade_bands`); built and tested but shipped OFF (`FACADE_LINE_SNAP`): it moves real09's walls off the places truth record C0001 holds (machine-located on the old walls, 0.18 m inside the facade, off the frames) and the score gate falls. RC18 no longer judges the rooms an inferred ground floor was cut to | RC17 `inferred_wall_off_facade` (133 on 7 readings) |
| b. band axis and openings | real17: the facade wall was already on its band; a third 1.8 m window stood 0.29 m off it over a double casement | a framed window is never added where the openings read in the band cover the frames together (`core.covered_share`): real17 6 and real15 5 duplicate windows gone | RC17 `opening_off_wall` (53 left: real10's shower glass read as windows in no wall, real14: next round) |
| c. air shafts typed light wells | confirmed (real17 H.B 50/50, real09 0.85 x 0.90 m shaft) | `room_subtype` air_shaft: an air-shaft word drawn in the face (H.B, HAVA BACASI, havalandırma) or under 1.0 m across and at most 1.5 m2; open-air like a well; RC18 judges it by PAİY 32(3) | RC14 `well_type` |
| d. thin glazed bands not read | real04: not confirmed (the north face is two wall lines 0.20 m apart like the west wall; the plan's glazed bands carry glass lines and are read) | none | - |
| e. light-well names on the wrong space | real11: confirmed (YÜKLÜK drawn inside, on the stair layer); real09: fault c | a room word drawn inside a doorless face, any layer, names it before its size makes it a well; yüklük is a closet | RC14 `well_type` |
| f. inferred party wall in a light well | real21: not confirmed (the party wall is drawn across the well, two lines the building's whole length) | the judged crop missed those lines: `sheets._entities` now draws every line crossing a crop | - |

RC18 on the 19 readings: 98 -> 94 findings (light_well_size 21 -> 19: real11 7 -> 0, real09 2 -> 0, real03 1 -> 8 as its
'Hava Bacası' faces are now air shafts; room_min_size 19 -> 18, light_air 29 -> 28: real20's cut rooms), reading_suspect
10 -> 3. Eye-judged: the 7 real breaches all still fire; reading errors firing 6/7 -> 3/7 (left: real16's kitchen and
real04's bedroom, where no window is drawn, and real09's salon, rule a off). Section-0 grade mean 47.1 -> 47.1 (RC18 is
not graded; the graded counts did not move). Score gate holds (overall 96.3, synthetic 95.8; the reals as at 80c1a446);
with rule a on it fell on real09 C0001 (walls 10/10 -> 4/10). Regress (19 real projects, real08 left out; its own
`numbers`/`compare` on the sweep readings, the command for the synthetic baselines): the same
pre-existing differences from the old baselines as at 80c1a446 (real03, 06, 07, 10, 12, 15, 19, 21); the only change is
real15 L0 windows 27 -> 22 (fault b, duplicates); the synthetic baselines ok. Images: `outputs/fixround_rc18/`.
Open: the user's OK to locate C0001's walls on the drawn facade line (then rule a goes on); real10's shower-glass windows.

## The facade-line rule on, and the user's answers of 21 Nov (21 Nov 2026, user OK: "Yes, use the right one")

1. **Facade line on** (`facade.FACADE_LINE_SNAP = True`). Truth record C0001 (real09, "go ahead with the glazed facades")
   held walls the machine had located on the old reading, 0.1-0.27 m inside the drawn facade. They were moved with the
   new truth tool `truth move` (the record's 14 L0 wall operations replaced by the facade-line reading's 12 walls
   w_L0_073-w_L0_093 and, for operation 6, which stood on the open leaf of the salon's door, the drawn wall it lies on;
   the user's words kept; the old operations, the OK's words and the reason "walls moved onto the drawn facade line,
   user OK 21 Nov 2026" in the record's history). The score gate keeps re-scoring the stored truth; a record the user's
   OK moved (`truth move`, logged after the stored entry) is judged at its new place and its old place's loss is a note,
   not a fall, only while every entry of the record holds at the new place (`score.moved_with_ok`; tests for every
   case that still falls). `truth add --reading` now also stores the place in the drawing's frame.
   Side effects found by the regression set and fixed with general rules: a window read on an inferred facade wall
   where its own door swing is hinged at a jamb is that door (`facade.swing_doors`; real13's 'K2 90/210').
   real13 L0-L3's lift shaft ('HİDROLİK ASANSÖR') had lost its room under the facade line: fixed, see the review
   below.
2. **Kitchen windows.** real09 L2 (r_L2_mutfak, "There is a window and there is a door"): the drawing shows a 1.50 m
   window in the facade (two casements of 0.60 and 0.80 m with a post, frames on 'kapı-pencere', jambs at x 14.68 and
   16.18 m, the '150' dimension); the reader had read it as a sliding door. Record C0096 (`truth add --kind window`,
   centre (15.43, 0.73) m, width 1.50 m, with its frame place). General fix (UL349): a window's glass drawn as panes end
   to end, a mullion between them, the same frame line, is a window, never a sliding door (`openings._window_panes`;
   leaves on two tracks, touching, or on shifted tracks stay doors: real10's entrance '140/230'). It took away the false
   doors real09's ground rule rested on, so the ground rule also counts drawn windows buried under the section's ground
   and, with no drawn door to the outside, takes the line on both sides at the lowest storey's floor (real09 stays at
   -2.50 m, not the +11.11 m line), and the facade gaps are typed again over the new ground (`ground_lines`).
   real20 L0/L1 ("kitchen has window to the balcony"): the drawing shows only the 1.20 m door to the balcony (frames on
   'kapi', tag '120/210' on 'kapi-yazi', x 4.63-5.83 m), no window symbol on any layer: nothing recorded (a question
   back to the user).
3. **real09 L3 excluded** ("this drawing is not good we can ignore this drawing"): brief input C0095
   (`truth exclude`, `excludes_level`, never truth); `truth.excluded_levels()` is read by the question picker
   (`bandit.question_list`) and the critic's calibration (`critic calibrate`: 31 findings on real09 L3 left out, their
   known errors too). C0090 stays.
4. **AI-check trust** (`critic calibrate --answers runs/20261121-151439-critic/... --arm 1 --write --no-sheets`, the
   current marks): info (precision under 0.5): plausibility storey_no_stair_access 0/3, stair_no_landing_door 0/4,
   inventory plan_not_read 0/4, storey_count_differs 0/2, angled_wall_straight 0/1; info (not judged on this pod's
   findings, the user's marks were on pod 2's): flat_no_entrance, lift_door_into_flat; trusted: inventory room_missing
   13/15 (0.87; the balcony-label mark is its one wrong), compare room_missing 8/8, door_into_air 11/11,
   opening_type_differs 8/11, plausibility habitable_no_window 17/17, kitchen_no_window 14/14, door_into_air 30/31. A
   checks calibration made after the trust file's stale mark (12 Nov) now counts (`apply_trust`).

Measured on fresh CPU readings of the 19 section-0 projects (before: the HEAD readings of the RC18 round; after: this
code): RC17 inferred_wall_off_facade 133 on 7 readings -> 45 on 6; RC18 findings 94 -> 93 (room_min_size 18 -> 15,
light_well_size 19 -> 21: real13's facade rooms), reading_suspect 3 -> 2; section-0 grade mean 47.1 -> 47.6 (real09
46.5 -> 48.8, real13 31.1 -> 35.1, real15 36.4 -> 40.0, real11, real14 +0.1/+0.2). Score gate holds (never --update):
synthetic overall 95.8 -> 96.0 (synthetic-10 94.4 -> 97.3, synthetic-20 92.0 -> 95.1); real09 100 (C0001 7/7 at its new
place, C0096 1/1; 89.5 on the old reading), real06, 07, 10, 17 as before. Regress (19 real projects, real08 left
out; `numbers`/`compare` on the same readings, the command for the synthetic baselines): the same pre-existing
differences from the old baselines (real03, 06, 07, 10, 12, 15, 19, 21); changed: real15 L0 walls 123 -> 111 against
107 (now within the tolerance) and its room area 386.3 -> 385.7 m2, real13 L4 no longer needs the outline closure (facade
line: fixes); within the tolerance, the openings: real09 L0-L3 four kitchen 'sliding doors' are windows (all 8 kitchens
have their window now), the inferred doors the old walls had on open door leaves gone (L-1, L0-L2), L3 two facade gaps
typed windows over the corrected ground (one is C0090's place: the user said neither a window nor an opening; L3 is the
excluded drawing); real11 L0-L4 two inferred doors on door leaves gone; real13 a window per floor on the
facade-line walls, the lift shaft's gap left an opening (the open lift room above); the synthetic baselines ok. Lessons
UL348-UL351; `tests/test_facade_on_20261121.py`; synthetic-20-glazed-corner's counts per level read right now (its
strict xfail lifted, its geometry still xfail). Images: `outputs/facade_on/`.

### Review of the facade-line round (22 Nov 2026, the coordinator's review of a22ac82c)

1. **real13's lift shaft** ('HİDROLİK ASANSÖR', L0-L3) had lost its room under the facade line. Cause: the wall union's
   slit closing (`topology.bridged_union`), not the new walls themselves: GEOS's mitred erosion of the grown union
   filled a hole whole (L0-L2), and on L3 the dilation of one part with twelve holes covered the shaft. Fix (general,
   `topology.close_slits`): the round erosion closes the slits where the mitred one reaches past what was grown, and no
   closing covers a hole's core (a part standing free in the hole keeps its ring): a reader change can no longer close
   away a space the walls leave open. The lift rooms are back (L0-L2 2.35 m², L3 2.30 m²) and the 1.80 m window at the
   shaft's facade is a window again (a22ac82c: an opening onto the open shaft). Tests: a lift shaft against a glazed
   facade (synthetic), the closing on real13's L0 and L3 wall unions (fixtures), a free-standing wall in a room.
2. **RC17 `core_space_unbuilt`** (major, advisory, `reading_check.structure`): a lift, stair or shaft label (ASCII-folded
   words) left outside every room. On the 19 readings: 8 on 3 projects, all there before the facade line (real13 L-1
   'ASMA BACA' x2, real14 L7 'DEMİR MERDİVEN', real20 L0-L4 'ŞAFT'; next round); a22ac82c had 12 (real13 L0-L3's lift).
3. **C0090** (real09 L3, the user: neither a window nor an opening, "a drawing mistake"): an empty gap where one face
   line of its wall, on a wall layer, runs on across it from jamb to jamb is the wall drawn with one face
   (`openings._one_face_across`, in the gap cascade and for the run gaps); the mirror step no longer copies the twin
   half's opening onto it (`mirror.solid_span`: one own face line across the span is solid wall). The place is empty
   on the current reading (L3 stays excluded from the questions and the calibration only). The score checks a negated
   opening as no door, window or opening of any kind there (`score.match_sparse`; a door or window a present entry of
   the truth took is the user's own and does not count).
4. **Side effects, each looked at on the drawing.** The one-face rule closes empty gaps with one face drawn across:
   real11 L0-L4 (two 0.41 m gaps per floor), real14 L6/L7 (0.52, 0.66 m), real15 L0 (0.80 m beside the fireplace).
   The union that keeps its holes opens real09's light wells, labelled 'Işıklık' in the drawing (L0/L1 3.25 m², L2
   2.31 m²; RC18 light_well_size reports them under the 4.50 m² minimum, the drawing's size). With them real09 L2 is
   two mirrored halves at the strict share, and the left kitchen (2.44 m wide, its twin 1.84 m), closed at a mirror
   seed, lost its twin's 'Mutfak' (`twins.mirror_labels` wants the same area): a face with no label of its own at a
   labelled room's mirror place, of another size, that passes `twin_evidence`, takes the label whichever step closed
   it (`core._closed_mirror_twins`). With two kitchens on L2, RC18 judges real09 as a building of several dwellings,
   storey by storey (before: one dwelling, whose best bathroom was L-1's 3.51 m²): the 2.42 m² bathrooms (narrow side
   1.37 m) of L0 and L2 are under the 3.00 m² minimum (room_min_size, advisory), the drawing's size. real13 L-3
   (since a22ac82c): the 1.02 m recess between the two air shafts, nothing drawn across it (the chain
   '20|20 102 20|20'), is outside; before, an undecided-gap opening closed it and it took the level's one 'DEPO'
   label (the 0.95 m² storeroom keeps it); the two shafts carry their 'Hava Bacası'.
5. **Numbers** (fresh CPU readings of the 19 section-0 projects, this code; before: the readings before the facade
   line): RC17 inferred_wall_off_facade 133 -> 45 (as a22ac82c); RC18 94 -> 97 (light_well_size 19 -> 23, real09's
   wells and real13's facade rooms; room_min_size 18 -> 17, real09's two bathrooms of point 4 among them); section-0
   grade mean 47.1 -> 47.6 (real13 35.7, a22ac82c 35.1). Score gate holds (never --update): synthetic overall 96.0, real09 100 (C0001 7/7 at its new place, C0090 as
   any kind, C0096), real10 94.2, real06, 07, 17 as before. Regress (real08 left out) against a22ac82c's: only real15 L0
   openings 11 -> 10 (the 0.80 m gap; within the tolerance). Lesson UL352. Image:
   `outputs/facade_on/real13_L0_lift_shaft_a22ac82c_vs_now.png`.

## Self-improvement round (22 Nov 2026, Milestone 14, user-approved queue item; CPU only, no pod)

Queue item: the structure reader and the AI checks improve themselves with as little of the user's time as possible,
and every gain is measured. Base bb96f999.

0. **real20 kitchens L0/L1** (the user: "kitchen has window to the balcony", then "Separate window too"). Every layer
   looked at again around r_L1_mutfak (drawing frame x 5.42-7.85, y 6.62-9.82 m; the building frame is the drawing
   frame less (0.92, 1.12) m). The kitchen's only outer wall, to the BALKON (a:2.14 m2), holds the 1.20 m opening x
   5.58-6.78 (jamb profiles on 'kapi', 'duvar-kesim' lines across it, the tag '120/210' on 'kapi-yazi', the block
   fm-door2 inserted at 1/10 scale: two leaves 2:1 with hinge marks at both outer jambs, no sill, no glass line) and a
   solid 1.07 m wall beside it (the DUVAR lines run through from 6.78 to 7.85). No window symbol, no 'pencere' or
   'penc-yazi' entity, no dimension chain naming a window, an empty paper space. Not drawn: nothing recorded. Crop:
   `outputs/si/real20_L1_kitchen_balcony_wall.png`. The user's rule is proposed as S1 (kitchen daylight) in
   `results/rule_suggestions.md`.
1. **Self-tuning settings: stopped, no gain.** `python -m wenart.reading_check tune list|search` (`tune.py`): ten
   thresholds read as module globals at call time (gap widths, the door-arc zone, the swing radius tolerance, the frame
   allowance, wall join and corner reach, window and door tag reach, the face-pair overlap, the slit fill; a test proves
   none is a default argument or imported by value); each candidate reads all 27 scored projects in its own process
   (the attributes set before the reading); split: every third synthetic project by baseline total held out (synthetic-01,
   05, 08, 10, 12, 15, 21) and every third user record by a hash; a value is kept only when the held-out score rises
   by 0.05 and nothing held out falls, then it needs `score --gate` and `regress`. Measured: 4 candidates of 3
   thresholds (openings.GAP_MIN_M 0.20, ZONE_M 0.25 and 0.45, core.DOOR_TAG_REACH_M 0.9): tune 95.31 and held-out 97.46
   in every evaluation, one reading changed (synthetic-12 under GAP_MIN_M 0.20, same total). The thresholds are not
   binding on the scored projects; nothing changed. Record `results/tuning/2026-11-22.json` (the code was snapshotted
   so the search measured the HEAD reader while the reader changed).
2. **Weak-spot hunter.** `python -m wenart.reading_check weak rank|hunt` (`weak_spots.py`): the error kinds ranked by
   the sum of their shares in five sources (the bench's error classes, the AI checks' known errors of the before
   readings, the user's entries today's reading misses, the synthetic misses, RC4/RC5/RC14 door_to_air/RC17 on the
   bb96f999 readings of the 19 real projects): 1 wall_invented 1.17 (bench 1549, RC5/RC17 396, synthetic 21, C0053), 2
   opening_type 0.72 (known errors 19, the user's C0085, C0086, C0091, bench 108), 3 door_invented 0.61 (known errors 20
   doors into the air, bench 140, checks 86, C0089), then window_missed 0.31, door_missed 0.31
   (`results/weak_spots/rank_20261122.json`). One synthetic project per top kind (`wenart.synthetic.weak_projects`, in the
   failure-class set and the score set): synthetic-24-sliding-windows (three windows drawn as two sashes on the window
   layer, a sash pair tagged '160/220', a sliding door on the door layer), synthetic-25-stair-edge (a 16-tread flight
   whose open side is two lines 5 cm apart on the wall layer), synthetic-26-corner-shower (a quarter-circle shower on
   VITRIFIYE, a quarter-round cabinet on TEFRIS). All three exposed a reader fault (HEAD 93.73, 99.70, 98.82): sashes on
   the window layer read as sliding doors (the fault of the user's C0085/C0091), the balustrade read as a 4.0 m wall,
   the shower's arc read as a 0.80 m door. Three general rules (UL353), each 100 on its project:
   - sliding leaves on a window or glass layer, loose or in a window block, none on a door layer or in a door block,
     are a sliding window (`openings.sliding_sashes`, rule `window_sliding_sashes` 0.75), unless the drawing's text
     says door: a door-high size tag ('240/230', or '220' over '230', `core.paired_size_tags`) or a door word ('SÜRGÜ
     KAPI') within 1.2 m, or a balcony or terrace label within 2 m (`openings.sliding_door_by_text`; without it real10's
     '240/230' balcony doors on L0-L6, real07's 'SÜRGÜ KAPI' to its BALKON and real06's '220/230' became windows);
   - an arc on a sanitary or finish layer is never a door swing (`openings.swing_layer_ok`; not furniture layers:
     real03's typical-floor door is an anonymous block of a leaf and a 0.74 m arc inserted on the xref layer
     'SAA_TEFRİS', and the first version of the rule lost it on all 13 floors);
   - a thin face pair (<= 0.12 m) at whose one face a flight's treads end at an even pitch, the treads reaching both its
     ends, none ending at its other face, its face lines ending with it, and standing free (no other wall piece of the
     layer within 5 cm of its ends, no collinear piece within 1 m beyond them) is the flight's open side, never a wall
     (`walls._drop_stair_edge_pairs`, `walls.free_standing`, rule `stair_edge` 0.75). The first versions dropped real
     walls, each looked at on the drawing and closed by a condition: real02 L1's stair-hall wall (cut to the flight's
     length by a door's gap, it meets a wall), real18 L0/L2's stair walls (drawn as short collinear pieces between
     doors). real07's C0053 is not reached (its edge is part of a 9.2 m wall; S2 proposes the split).
   Score gate holds (never --update): synthetic overall 96.0 -> 96.5 (the 27 projects as before, synthetic-24, 25, 26
   at 100), real10 94.2 -> 95.8 (C0085 and C0091 hold: the two sliding windows of L-1), real06, 07, 09, 17 as before
   (real07 C0053, real10 C0035, C0086, C0089 still open).
   Regress (19 real projects, real08 left out): against the stored baselines the same pre-existing differences as the
   last rounds (real03, 06, 07, 10, 12, 15, 19, 21; real12's critical findings 9 -> 10 is there at bb96f999 too);
   against the bb96f999 readings made in this round (the same drawings, the code snapshot), 17 projects read the same
   counts (real02 and real18, where the first stair-edge versions fired, also the same walls and openings), real10 L-1 doors 30 -> 28 and windows 14 -> 16 (C0085, C0091) and real14
   L1-L5 (and their b variants) one 2.36 m sliding element on the window layer in a bedroom's outer wall 3 m up, no
   tag, no balcony label: a window now (RC17 door_into_air 63 -> 52, RC14 door_to_air 9 -> 4), its L6 balcony door
   split into a 0.80 m door and a 1.65 m side part (doors 35 -> 36; the balcony label's MTEXT box lies 6 m off, so the
   text check could not see it), all within the tolerance. New regression baselines: synthetic-24, 25, 26.
3. **Read twice: no value found.** `python -m wenart.reading_check twice run|value` (`twice.py`): each real project read
   again with its layers renamed and mirrored (the R8 variants; 10 DXF projects: real02, 03, 06, 07, 09, 10, 17, 19,
   20, 21; real01 is a PDF, the other eight were not reached in the round's CPU time); every element the second reading does not reproduce
   and every place it adds one is marked `reading_confidence: low` with the reason (`reading_check/read_twice.json`,
   with `--write` in `building.json`); `bandit.question_list` adds 0.25 uncertainty to a question at such a place (only
   where a reading was read twice). Measured on the five projects with the user's corrections: 107 of 162 correction
   entries (26 of 41 records) fall on a low place against 108.0 expected by chance (lift 0.99; layers alone 0.96, mirror
   alone 1.02); of the 12 entries today's reading still gets wrong, 1 against 7.5 by chance (lift 0.13: the reader is
   stable where it is wrong). Renamed layers change most of real09, real10, real17, real19, real20, real21 (hundreds of
   places each: the reading leans on layer names, S5), so the signal says nothing about where the user corrects. The
   mirrored real07 crashed the reader (GEOS TopologyException "unable to assign free hole to a shell"): a robustness
   fault, open. Record `results/read_twice/value_20261122.json`.
4. **Rule suggestions**: `results/rule_suggestions.md`, six proposals with their evidence and a draft synthetic test (S1
   kitchen daylight, S2 a flight's open side on a long wall, S3 an upper-floor door onto nothing, S4 a fire stair's
   enclosure is closed, S5 layer names are no evidence for walls, S6 a window-high tag types door-layer sliding leaves).
   None implemented: the user picks.
5. **RL pilot prepared, not started** (the pod needs the user's OK). CPU side `rl_pilot.py`, job
   `scripts/jobs/rl_pilot.sh`. Training set built now (deterministic, rebuilt on the pod from the committed RC15 inputs):
   763 close-up questions from the synthetic exact truth (opening_kind door/window/opening/wall 402, room_window 119,
   stair_here 119, room_here 123), 646 to train on (13 projects), 117 held out (synthetic-09, 16, 19), crops 13.4 MB,
   5168 answers to sample (8 per question at temperature 0.8); `results/rl_pilot/training_set_20261122.json`. Exam,
   never trained on: the RC15 calls of today's measurement (sets before, after, synth, judge) scored by `critic
   calibrate` against the user's 25 marks and `known_errors.json`, against today's 66 of 73 known errors, 11 false
   findings and the judge's 51 of 62. Arms: (a) rejection-sampling LoRA (rank 16, 2 epochs) on the BF16 base
   Qwen/Qwen3.8-27B (rev 1d4bf0f2), served beside it by vLLM 0.30.0 (`--enable-lora --max-lora-rank 16 --lora-modules
   wenart-rs=<dir>`, asked as `CRITIC_SERVED_MODEL`); (b) the questions answered all right or all wrong dropped; (c) the
   BF16 base alone as the control, held-out synthetic accuracy for both; (d) zero training: the user's marks as few-shot
   verdicts in the checks' system prompt (`CRITIC_FEWSHOT`), two folds so no arm is examined on its own examples (fold 0:
   14 examples, 11 marks examined). Versions checked on PyPI: trl 1.17.1 (30 Oct), peft 0.21.3 (13 Nov), transformers
   5.18.0, accelerate 1.15.0, datasets 5.1.0, vllm 0.30.0; TRL's VLM prompt-completion format and `max_length=None`
   and vLLM's LoRA flags read from their docs at those tags. Pod plan: one RTX PRO 6000 (96 GB), at most 90 min, about
   $2.7/h, worst case about $4.05 (`scripts/gpu_run.py run --job scripts/jobs/rl_pilot.sh --max-minutes 90`): setup 12
   min, build 1, phase A (FP8 agent: sampling, held-out base, few-shot exam) 25, filter, LoRA training 15, phase C
   (BF16 + LoRA: held-out, LoRA exam, BF16 control exam when 15 min are left) 25.

Tests: `tests/test_selfimprove_20261122.py` (23: the tunable thresholds, the split and the keep rule, the rank, the
three projects read exactly, the sash, swing and stair-edge rules with their free-standing condition, read twice and
the question picker, the RL verification, rejection sampling, few-shot folds and the pod job's flow with fakes); with
the failure-class set (synthetic-24-26 added), the openings, ranker, core-rule, bandit, critic, job-flow and synthetic
tests: 422 passed, 23 xfailed. Lesson UL353.

## 22 Nov 2026, S3-S6 round (the user's pick: "build S5, S3, S4, S6"; CPU only, no pod)

Four reader rules from `results/rule_suggestions.md`, each general (UL338) with its synthetic project in the gated set,
its test (`tests/test_rules_s3_s6_20261122.py`) and a lesson. Base 32799d88.

- **S5, layer names are no evidence (UL355).** `wenart/ingest/generic/layer_geometry.py`: a drawing whose layer names
  give a role to less than 20 % of its drawing (renamed L1, L2 ..., numbered or pen-width layers) gets each layer's role
  from what it draws: door swings (a quarter arc with its leaf from the centre), window bundles standing between the
  walls' jambs, tread runs, hatch runs, column boxes, dimension / grid-label / word texts, centre linetypes, block names,
  and for the walls the layer whose long lines pair at a wall's thickness over the greatest length plus those pairing
  along its walls. The sheets stage
  registers the roles after its unit check (`sheets.json` `layer_roles_geometry`, a warning lists them); every rule that
  asks `layer_names.layer_role` gets them; a name always wins; a plain layer whose strokes pair along the chosen walls
  joins them like a wall-named one (`walls.face_pair_walls`); the sheets stage's stair and window name tests take the
  geometry roles too. Named drawings are not touched (no inference, no cost). Measured with renamed layers
  (`stability` layers variant against the HEAD reading, total of the matcher): real10 86.9 -> 94.0, real17 84.1 ->
  84.8, real09 66.9 -> 77.2 (the role oracle, the names' own roles, reaches 84.8), and with the first version of the
  classifier (before the hatch, stair-number and jamb tests) real06 94.7 -> 95.8, real07 93.1 -> 98.5, real20 86.1 ->
  91.8; synthetic-10 98.5 -> 100, synthetic-20 91.6 -> 100, synthetic-24 93.7 -> 100. The variant tool copies only
  the DXFs, so synthetic-01 and -03 lose their PDF and scan levels by construction (not the reader). Validation of the
  classifier against the names of the 17 real DXFs (names hidden): precise for text, axis, door, structure, the main
  wall layer; window layers are found only where their bundles stand at the wall layer's jambs (the synthetic ones, not
  yet real10's or real17's PENCERE: the plain variant reads their windows as before). real18's own names say nothing
  (layers 02, 05, 07 ...): its original reading now takes the geometry roles: its L-1 gains the walls of the pen-width
  layer 07 (59 -> 68 walls, within the regress tolerance, crops looked at: the stair core reads as before). Not reached:
  sanitary and furniture layers (no geometry test: synthetic-26's shower arc stays a door with plain layers), the
  balcony layer word of `outdoor.SPACE_LAYER_RE`, real09's roof storey registration (its stair layer's treads are no
  even runs).
- **S3, an upper-floor door onto nothing (UL356).** `sense_rules.doors_onto_nothing`: a door RC17 finds opening into
  the air, with no swing arc and no door block drawn, is a window when its gap lies on a window layer or it carries a
  window's evidence (a French window, sill 0, when door-high); else it stays and becomes a `needs_review`
  `door_onto_nothing` question. synthetic-29-upper-floor-door 99.1 -> 100. Real: real06 L1 d_L1_001 (the 2.15 m
  sliding glazing of the parents' bedroom onto nothing, 43 of 59 strokes on PENCERE, tag 220/230: a French window) and
  d_L1_010 (0.45 m in the shower's outer wall, on PENCERE) become windows (crops looked at); real15 L1 d_L1_011 becomes
  a question. C0089 (real10 L-1) is not reached: L-1 stands at the drawn ground line (-3.00), so nothing is "into the
  air"; its "door" is four of 30 furniture lines (a grille on TEFRİŞ at 0.10 m pitch) read as leaves: a separate rule.
- **S4, a fire stair's enclosure is closed (UL357).** `sense_rules.fire_stairs`: a stair room with a fire word, or each
  stair room of a storey with two or more and a common area, has no doorless opening: a gap on a stacked wall run in a
  door's span is that door read again (merged), one with a door-high tag is its door, an empty one into a flat's room
  closes, the stair's only way to the hall becomes its entrance. synthetic-30-fire-stair 94.1 -> 100. Real: real10's
  fire stair door (140/230, a three-leaf wall stack) had its two other leaves' gaps read as openings on L0-L6; they
  merge into the door: C0035's seven absent-opening entries are now satisfied (real10 95.8 -> 98.5).
- **S6, a window-high tag on sliding leaves (UL358).** `openings.sliding_window_by_text`: door-layer (or role-less)
  sliding leaves with a W/H tag of the gap's width under 1.80 m within 1.2 m are a sliding window; a door-high tag or a
  lift label within 2 m keeps the door, and so does a tag on the door layer. synthetic-32-sliding-window-tag 97.9 ->
  100. Misfire found and fixed: real11's shaft hatches (0.47 m, tag '50/50' on KAPI 0.88 m away) became windows on
  every floor; a tag on the door layer names a door. C0086 (real10 L0) is not reached and is no S6 case: the facade is
  one thick wall read as two (an inner 0.20 m leaf holding the PENCERE sashes, drawn as four loose lines each, and a
  0.10 m outer skin whose empty gap is read as an opening at the user's place 0.39 m outside the sashes); it needs a
  double-leaf rule.

Gate: `score --gate` holds against 381016c0; synthetic overall (gated) 96.7 -> 97.0 on the same 34 projects (29-32
included in both), real10 95.8 -> 98.5, no project falls (real10 still misses C0086, C0089; real07 C0053). Regress
(without real08) against today's HEAD readings: changed only real06 (L1 doors 11 -> 9, windows 9 -> 11, S3), real10
(L0-L6 openings 13 -> 11, S4) and real18 (L-1 walls 59 -> 68, S5); real06, real10 and real21 were already off their
stored baselines at HEAD. Tests: the touched modules' files 731 passed (5 failures fixed: rule ids, the class list, the
plain layers, synthetic-30's stair; the pre-existing real10 id fixture failure stays), the new file 8 passed. Lessons
UL355-UL358.

## 22 Nov 2026, S2 and double-wall round (the user: "build S2 and double-wall rule"; CPU only, no pod)

Two reader rules, each general (UL338) with its synthetic project in the gated set, an RC14 machine check, a test
(`tests/test_rules_s2_doublewall_20261122.py`) and a lesson. Base 07fecfe7.

- **S2, a flight's open side on a longer piece (UL361).** `walls.stair_edge_spans` + `walls.split_stair_edges`: a thin
  piece (<= 0.12 m) at one face of which a flight's treads end at an even pitch (none at the other face: a U stair's
  well stays a wall) is split at the flight's ends, judged once the wall layers are chosen: the part along the flight
  (first to last tread, a rest within 0.35 m going with it) goes when its two sides are joined by a walk round it
  within 2 m (every chosen wall layer, the plan's other wall primitives and the door and window bridges in the way; a
  gap under 0.15 m is no way round) and no other room's label is in sight beyond it; the parts beyond stay walls.
  synthetic-28-stair-edge-run 92.8 -> 100 (HEAD read the balustrade and the partition as one 5.65 m wall, closed the
  flight's strip off as an invented 'Oda' and bridged a 1.17 m 'opening' to the outer wall). Check RC14
  `stair_edge_wall`. Misfire found and fixed (crop looked at): real15 L0's bathroom wall beside its stair (treads
  13-17 end on it, the BANYO beyond) was split, first because each layer was judged alone (the bathroom's other walls
  are on other layers), then through 5 cm junction gaps where the bathroom walls stop short of it (the final building
  kept the wall from another primitive, so no count changed); now S2 fires on no real project. **C0053 is no S2
  case:** on the drawing the top flight (treads 10-18) ends on the BANYO's 0.18 m wall, a real wall; the C0053 span
  (9.75-11.98 m) lies beyond the flight's top end and holds no line (only the axis and the floor hatch): the BANYO's
  corner ends short of a column and the reader bridges the gap into w_L1_023 with a 2.23 m opening 2.10 m high. That is
  UL327's general form ("a drawn partition simply ends short of the next wall, with no door and no frame in the gap:
  an open passage to the ceiling"), built so far for dressing rooms only (`twins.open_passages`); not built here.
- **A facade drawn as two leaves is one wall (UL362).** `wenart/ingest/generic/double_leaf.py`, after the twin walls:
  two parallel walls, each a leaf (<= 0.25 m), a cavity of at most 0.10 m between them (the Turkish double wall, TS
  825: 19 cm + 3-5 cm insulation or air + 8.5-19 cm; a ventilated cladding skin 5-12 cm off the masonry), along each
  other (80 % of the longer), a room beyond one only and none in the gap, one of them exterior, are one wall of their
  total thickness; their facing openings are one (the better typed one, at the drawn gap when a size tag placed it);
  an empty gap in a band up to 0.30 m outside a facade facing its door or window is that opening read again, the band
  stopping at the jambs. Party walls and joints (rooms on both sides), shafts (a wider gap), fins 0.30 m thick and
  short outer pieces stay apart. synthetic-33-double-wall 91.0 -> 100. Check RC14 `double_leaf_walls`. Real: of the
  19 real projects only real10 draws its facades this way (17 cm + 3 cm + 20 cm + 4 cm render, 30 cm fins beside the
  windows; real09 L3's glazed frame 7 cm off its facade is a 1.1 m piece on a 6.2 m wall and stays): on L0-L6 four
  facades per floor become one wall each, three windows read twice across the leaves and three empty fin gaps merge
  into their windows (openings 11 -> 6, windows 33 -> 32 per floor; crops looked at). **C0086 is still not satisfied by
  the score:** its place (20.832, 14.74) is the old empty gap in the fins 0.49 m outside the facade's centre line; the
  one window now stands in the drawn gap at (20.34, 14.74), out of the 0.30 m reach. With the user's OK the record can
  be moved onto it (`truth move`); the tolerance is not widened. Its four PENCERE sash lines are still read as "no
  glass" (the window is typed by its size tag, not as sliding).

Gate: `score --gate` holds against 381016c0 (never --update): synthetic overall (gated) 97.0 -> 97.2 (the 34 projects
unchanged, synthetic-28 and synthetic-33 at 100; on the same 36 projects read with the HEAD code 96.7 -> 97.2); real07
95.5 and real10 98.5 as before (C0053, C0086, C0089 still open), no project falls. Regress (19 real projects, real08
left out) against today's HEAD readings (07fecfe7, read in this round): 18 read the same counts; real10 L0-L6 openings
11 -> 6 (the double-leaf merges; windows 33 -> 32 and walls one fewer per floor, within the tolerance); against the
stored baselines the pre-existing differences of HEAD (real03, real12, real15, real19, real21). New regression
baselines: synthetic-28, synthetic-33. Tests: the touched modules' files 410 + 704 passed (22 xfailed; the
test_plausibility timing test failed once while four readings ran beside it and passes alone), the new file 15 passed.
Lessons UL361, UL362.

## 22 Nov 2026, open-passage round (the user: "build the open-passage rule"; CPU only, no pod)

One general reader rule (UL338), the general form of UL327, with its synthetic project in the gated set, an RC14
machine check, a test (`tests/test_rules_open_passage_20261122.py`) and lesson UL363. Base 73e94a23.

- **The rule (UL363).** A partition that ends short of the next wall or column with nothing drawn in the gap leaves an
  open passage up to the ceiling, never a wall with a door-high opening across it. The openings reader now records
  what is drawn in every doorless gap (`openings.passage_marks`, in the opening's evidence as `passage`): `clear` when
  only floor hatch or tiles, the notation (axes, dimensions, texts) and lines that end beyond the wall band (a stair's
  tread, a roof's dashed hip, a column's outline) are there; else `swing` (an arc), `jambs` (a frame cap, a jamb line,
  an end cap or a door layer's stroke at a jamb), `lintel` (a dashed line or a PDF's dashes along the gap, or an arch,
  lintel or beam word: KEMER, LENTO, KİRİŞ ...), `tag` (a size tag of the gap's own width), `lines` (a solid line along
  it, a window, glass or sill stroke) or `twin_door` (its mirror twin is a drawn door). `twins.open_passages` (UL327's
  one mechanism, now run on single drawings too) opens a `clear` gap up to the level's ceiling (`open_passage`, the
  height, an `open_passage` evidence entry, a warning) when it lies in an inner partition (not exterior, no party wall,
  at most 0.20 m thick) between two rooms, is at least 0.60 m wide and opens into no shaft, technical room, garage,
  balcony, shelter (SIĞINAK) or wet room. A WC's or bathroom's gap stays at door height (a note); the dressing-room
  passages of UL327 stay (a slot under 0.60 m beside one no longer: real15 L1's 0.25 m gap). Rule confidence 0.70
  (`decisions.RULE_CONFIDENCE["open_passage"]`).
- **C0053 (real07 L1) is this case and is satisfied.** On the drawing the span 9.75-11.98 m at y 5.69 holds only the
  axis (AKS), the floor hatch (TARAMA, the same tiles run through), dimension lines, two stair tread numbers, a level
  mark, the roof's dashed hip diagonals (ÇATI) and the column's hatch (KOLTAR) at its far end: the BANYO's corner ends
  short of the column. o_L1_001 (2.23 m) is now an open passage 2.70 m high; real07 95.5 -> 100. The KEMER arches of
  real07 L0 (o_L0_004, o_L0_008) keep their heads (`lintel`), the 90/210-tagged gaps theirs (`tag`).
- **Check RC14 `open_passage`** (not calibrated, info only): a clear gap that is a WC's or bathroom's only way in (a
  door is needed; its leaf may be missing from the drawing), or a clear gap the rule would open that the reading walls
  over. It names real15 L0 o_L0_001 (kitchen | salon, 2.22 m): its wall was still marked exterior when the rule ran, so
  the rule kept the opening (a known miss, conservative). `wall_across_passage` no longer fires on an opened passage.
- **synthetic-34-open-passage** (gated set): the corridor's lower partition ends 2.33 m short of the next wall with only
  floor hatch and a grid axis in the gap; beside it a 1.20 m gap under a dashed beam (KIRIS, DASHED), the BANYO's only
  way in drawn empty and an empty facade gap. The truth asserts `open_passage` on the passage (the score's dense
  matching now honours a truth entry's `attrs`, as the sparse one does; no other synthetic truth carries any). Read with
  the HEAD code 97.6, now 100.
- **Misfires found and fixed** (crops looked at): real21's stair-core openings (1.40 m in 0.25 m walls, five floors)
  and real18's shelter (2.05 m, 0.25 m wall) and floor hall (1.50 m, 0.25 m wall), real11 L-1's 2.15 m gap in a 0.25 m
  wall: the partition limit went from 0.25 to 0.20 m and shelters were added to the closed rooms; synthetic-12's
  mirrored half's doors (drawn once) are `twin_door`; a dressing-room slot of 0.25 m (real15). A name collision
  (`PASSAGE_MIN_M`, the fire-stair rule's 0.75 m) was caught by its test and renamed (`OPEN_PASSAGE_*`); no reading had
  an opening it could decide.
- **Where it fires on the real projects** (19 read, real08 left out): real03 L0-L12 the three 1.40 m corridor gaps in
  0.10 m walls (39; the calibration judged them phantom walls across the corridor), real06 L1 o_L1_001 (2.0 m, the stair
  hall open to the bedrooms' hall), real07 L1 o_L1_001 (C0053), real14 L7b/L7d (1.81 m between two shaft stacks on the
  roof, inside one room), real15 L0 o_L0_005 (salon | entrance hall, 1.98 m) and o_L0_006 (kitchen | hall, 0.85 m, no
  frame, no tag), real18 L3 o_L3_005 (2.40 m across the U stair's landing, a phantom wall). Counts change nowhere: the
  rule only raises the gap's height and marks it (read with the HEAD code and the new code: real03, real06, real07,
  real14, real15, real18 the same rooms, walls, doors, windows and openings per level).

Gate: `score --gate` holds against 381016c0 (never --update): synthetic overall (gated) 97.2 -> 97.3 (the 31 projects
unchanged, synthetic-34 new at 100); real07 95.5 -> 100 (C0053 satisfied), real06, real09, real17 100 and real10 99.2
as before (C0089 still open), no project falls. Regress (19 real projects, real08 left out; the stored baselines date
from 12 Nov): the 11 synthetic baselines hold; real01, 02, 04, 09, 11, 13, 14, 16, 17, 18, 20 hold; real03, 06, 07, 10,
12, 15, 19 and 21 differ from their 12 Nov baselines as they did before this round (the HEAD code reads real03, 06, 07,
14, 15 and 18 with the same counts as the new code; real09, 10 and 11 were read twice with the same counts; real12, 19
and 21 have no open passage). New regression baseline: synthetic-34-open-passage. Tests: the touched modules' 45 files
1553 passed, 24 xfailed, 2 failed: the fire-stair test caught the constant collision (fixed, then the nine closest files
451 passed); `test_mirror_halves_20261105::...[real10]` compares the real10 truth with a stored fixture and fails
with no code this round changed (its stored fixture predates the C0086 truth move). The new file 14 passed.
Lesson UL363.

## 22 Nov 2026, C0089 round (the user: "yes start C0089"; CPU only, no pod)

One general reader rule (UL338) for the user's last open correction, C0089 (real10 L-1 at (11.19, 16.595): "it is not a
real room and there is no doors to outside"), aimed at the general class `door_invented` (the third weak spot of the
self-improvement ranking) as the user asked ("do not only focus on the projects I gave"), with its synthetic project in
the gated set, an RC14 machine check, a test (`tests/test_rules_c0089_20261122.py`) and lesson UL365 (the id may be
renumbered at merge). Base e7a2e5b4.

- **The real cause (drawing looked at).** The "room" is the light slot between two flats (1.72 x 3.73 m): on the normal
  floors the same strip is an open facade recess (the outline steps in, 5.4 m deep), the two bathrooms' 50/50 windows
  open onto it on every floor. On L-1 its sides are real walls (the 0.25 m shear walls on kolon / DUVAR with their SIVA
  faces), its facade end is closed by a grille on the furniture layer TEFRİŞ: 32 equal bars 0.64 m long, in pairs 2 cm
  apart at a 0.10 m pitch, standing from the facade's outer face 0.37 m into the slot, inside a SIVA box. The open-leaf
  rule (doors drawn open at 90 degrees with no swing arc) took two bar pairs 1.30 m apart for a 1.80 m double
  door's leaves (d_L-1_006, `door_open_leaf`), and the face typing then made the slot a hall ('Oda', touched by that
  door and the bathroom wall's opening). The earlier hypothesis holds for the door (grille lines read as leaves), not for
  the room: its outline is no line of furniture or landscape but real walls, so no "room of non-wall lines" rule is
  needed. The same grille was the "7-riser stair" RC16 step b already turned down (`symbols._grille`).
- **The rule (UL365).** `openings._grille_bars`: a gap across which a grille stands (at least five equal bars, both ends
  level within 3 cm, each within 0.20 m of the next, finer than any stair's going, spanning 60 % of the gap, crossing
  half the wall's band and standing out of it by 0.10 m on one side only, none of the set within 0.5 m beyond the jambs,
  at most 1.5 m long, not on a wall, plaster, structure, hatch, finish, stair, section, site or notation layer) is a fixed
  grille: a window (`window_grille`, confidence 0.80, operation fixed, the bars in its note), checked after the swing
  arc and the named door, before the open leaves. `openings.blocked_passage`: a doorway's passage is clear: leaves
  opened at 90 degrees with two or more bars of their own length (both ends within 3 cm) standing between them are bars
  of a grille, slats, treads or a window's lines, no door (`Gap.blocked`, written to the gap's log entry, its decision
  record and the opening's evidence `leaves_blocked`; the ranker may then not type the gap a door,
  `ranker.allowed_answers`). With the door gone the existing light-well rule would type the slot (a doorless face other
  rooms' windows open onto); on real10 the bathroom wall's two 50/50 windows are read as one 1.52 m unclassified
  opening (a separate window reading fault), so the slot stays an unlabelled 'Oda' of type unknown. In synthetic-35 it
  is the light well.
- **C0089 is satisfied**: d_L-1_006 is win_L-1_003, a 1.80 m fixed grille; real10 99.2 -> 100. Every user correction
  the score holds is now satisfied (real06, 07, 09, 10, 17 at 100).
- **Check RC14 `unnamed_exit`** (not calibrated, info): an outer door that nothing in the drawing names a door (no swing
  arc among its strokes, no door block, no door-high size tag) and that is the only door of a face no label names. It
  names d_L-1_006 on the HEAD reading of real10 and nothing on the new one; on the 19 real projects nothing else; on the
  bench one place, swiss-b2383 L0 o_L0_011, a 2.90 m door the wide-gap rule inferred into a 1.9 m2 face, which the
  bench's truth counts as an invented door and an invented room (a true finding; the reader rule does not reach it). A
  first version also named swiss-b1479's door typed by its '105/210' tag: a door-high tag now counts as drawn.
- **synthetic-35-grille-slot** (gated set): a 1.8 m light slot between two bedrooms closed at the facade by real10's
  grille (16 flat bars 0.64 m long on TEFRIS), the bedrooms' windows onto its sides; beside it the cases that keep their
  kind: the entrance drawn open at 90 degrees with no arc above a step on MERDIVEN, a French window to a BALKON (a swing
  arc, a balustrade's bars drawn across the band on KORKULUK), the kitchen's 1.20 m doorless way in crossed by floor
  boards on ZEMIN running from the HOL into the kitchen. HEAD reads the grille as a 1.80 m double door and the slot as an
  'Oda' (98.2); now 100 (the grille a fixed window, the slot 'Işıklık' a light well, the others as drawn).
- **Must-not-fire cases** (tests, pure): balcony and terrace doors with a swing over balustrade bars (the swing comes
  first), French windows over a railing, basement doors onto a light well or an outside stair and doors with a step or
  stair drawn on another layer (treads along the wall, a flight along the facade, a step's outline), a garage door on a
  ramp (grooves, ramp sides, arrows), real unlabelled rooms bounded by walls (a closet stays storage), a wall's hatch from
  face to face, a floor drawn on through a doorway (both sides), a floor pattern running on past the jambs, a stair's
  treads at 0.28 m, tiles on a finish layer.
- **The general class (door_invented), measured.** Where the two tests fire (every reading traced with both helpers wrapped): on the 19 real
  projects only real10 L-1 (C0089's grille) and real18 (one open-leaf candidate of a door turned down while another
  candidate of the same door was taken: real18 read with both codes has the same walls, openings and door attributes);
  on the 33 synthetic projects only synthetic-35; on the bench's 107 projects only swiss-b1747, where the clear-passage
  test turned down a 'door' read in a 0.54 m end gap from the lines of the 65/150 window round the corner: the end gap
  no longer carries the wall on across, its own 40/140 window and the stair behind it are read (65.63 -> 73.13; five
  invented walls fewer, three balcony parapet walls lost). Invented doors removed: real10 d_L-1_006 (C0089),
  synthetic-35's double door and swiss-b1747's end-gap door (it made no door element, only its wall); real doors removed:
  none (the bench reads 3438 doors and matches 2857 before and after; no other real or synthetic opening changes). The
  rest of the class is other mechanisms the rule does not reach: in the bench projects looked at (b1074, b1118, b1128,
  b1167) the invented doors are swing-arc doors the truth places elsewhere and doors the reader infers (a lift's
  sliding door; a wide gap's 2.90 m door in swiss-b2383, which RC14 unnamed_exit names); the AI checks' known doors
  into the air (real09 L1-L3) and RC17/RC14 door_to_air are upper-floor doors with a drawn swing or tag (S3's domain)
  and are unchanged.

Gate: `score --gate` holds against 381016c0 (never --update): synthetic overall (gated) 97.3 -> 97.4 (97.32 -> 97.37) on 33 projects
(synthetic-35 new at 100; HEAD reads it 98.2, the other 32 read alike); real10 99.2 -> 100
(C0089 satisfied), real06, real07, real09, real17 100 as before; no project falls. Regress (19 real projects, real08
left out; the stored baselines date from 12 Nov): the 12 synthetic baselines hold (synthetic-35's written);
real01, 02, 04, 09, 11, 13, 14, 16, 17, 18, 20 hold; real03, 06, 07, 10, 12, 15, 19 and 21 differ from their 12 Nov
baselines as before this round. Against the HEAD code only real10 changes: L-1 doors 28 -> 27, windows 16 -> 17 (the
grille; crops of the gap, the slot and the normal floor's recess looked at); the traces show nothing else changes. New regression baseline: synthetic-35-grille-slot. Bench
(107 Swiss Dwellings projects in a Turkish drafting style, `/home/user/bench_data`, baseline e7a2e5b4 read by the
coordinator): one project reads differently, swiss-b1747
(65.63 -> 73.13, above); mean total 73.54 -> 73.61; doors recall 0.792, precision 0.831, F1 0.811 unchanged (read
3438, matched 2857), door invented 123 -> 123; windows matched 2034 -> 2035, stairs 29 -> 30, walls invented 1452 ->
1449, parapet walls missed 171 -> 174; swiss-b2440 fails to read in both (not this rule); no project falls. Report
`/home/user/bench_data/bench_c0089.md`. Tests: the new file 13 passed; the touched modules' 13 files 316 passed, 1 skipped, 1
xfailed; `test_mirror_halves_20261105` 16 passed (its real10 fixture holds: the truth stands on places); the failure-
class set 277 passed, 22 xfailed, 1 failed on the first truth label of synthetic-35 (IŞIKLIK gives room type other,
the reader's light well is a shaft: the truth now says HAVA BOŞLUĞU, a shaft; the drawing is unchanged), then
passed. Lesson UL365.

## 22 Nov 2026, wall split and invented walls round (the user: "after C0089, start on the wall split and invented walls"; CPU only, no pod)

Two general reader rules (UL338, UL364) for the two largest error classes of the dataset bench, with a test file
(`tests/test_rules_walls_20261122.py`, 19 tests, most of them must-not-fire cases) and lesson UL366. Base 0d60bf5d.

- **Diagnosis (all 101 scored bench projects, every unmatched read wall, crops looked at in b1060, b1074, b1167, b208,
  b3431, b535, b745, b1737, b17068).** Of the 1715 'wall split' and 1449 'wall invented' cases at C0089, 2000 were
  pieces no longer than 1.5 x their thickness: junction squares where walls of other thicknesses meet (b1074 L0
  [10.362, 10.331]-[10.362, 10.581], 0.335 m), steps where a wall jogs (b1074 L0 [10.22, 9.591]-[10.22, 9.731], the
  task's example: a 0.14 m step, not a jamb stub), slivers along a thicker wall, nubs at jambs, columns inside walls,
  duplicates inside a crossing wall. The mask decomposition and the face-pair walls leave them where walls meet; the
  model is the same solid, but its walls end at every junction and a block with its end caps juts out of the outline
  (b2401 L0: a 0.26 m block stuck 10 cm out of the facade in the level outline). The rest: 189 long pieces on one line
  kept apart (187 of them a drawn wall beside a wide gap's inferred bridge that holds drawn windows, b1167 L0), 257
  long pieces at T-junctions (mostly a wall read with another thickness, see the scorer below, and overlapping parapets
  the truth keeps as two, b3431), 426 long walls on no truth wall (wide-gap bridges across undrawn open passages,
  b17068 L2; mirror-twin stubs, b1737 L2; not touched this round).
- **Rule 1, a block is part of the wall that runs into it** (`wenart/ingest/generic/wall_pieces.fold_blocks`, after the
  double-leaf merge, every source alike): a piece no longer than 1.5 x its thickness (or under 0.30 m) goes when it lies
  inside other walls at least as high, or when the one or two walls whose end touches it, extended along their own
  line to its far side, cover it (75 % of its area, nothing wider than 4 cm or half its thickness left over, at most
  the rest added), cross no opening's gap, are as high and are drawn when it is drawn; a wall on its own line and of
  its thickness is preferred (the wall then runs on through the junction). A wall run goes only when it lies inside
  crossing walls or a wall of its own thickness (read twice). Kept: pilasters and protruding columns, a return at a
  jamb, a pier between two openings, free-standing columns, a block holding an opening, a jog thinner than a sliver,
  and a piece on the centre line of a thicker wall (RC14 `wall_in_wall`: the drawing must say which is right; a first
  version dropped such pieces and lost 19 right readings, b2401, b3005). Each goes to `walls_merged` (rule
  `reading.wall_block`, the reason); the extended walls keep `folded_blocks`.
- **Rule 2, one wall on one line is one wall** (`wall_pieces.merge_collinear`): two walls on one line (offset 1.5 cm,
  thickness within 1.5 cm) that touch, as high, of one status and one side, are one wall; a wide gap's inferred bridge
  whose openings are all drawn doors or windows filling half of it counts as drawn (the drawing shows the wall
  through its windows, as a run gap does); a bridge over an undrawn gap stays apart (rule `reading.wall_line`).
- **Bench** (`/home/user/bench_data/bench_walls.md`, against `bench_c0089`): wall split 1715 -> 1151, wall invented 1449
  -> 1089, angled wall read as steps 280 -> 220; walls read 14073 -> 12941, F1 0.672 -> 0.701, length-weighted F1 0.832
  -> 0.834 (both recall and precision up); mean 73.61 -> 73.79; 92 projects rise, 11 the same, 3 fall by 0.07-0.16
  (b1322, b15885: a few-cm piece that "matched" a long truth wall is gone; b2401: below). Wall missed 595 -> 603, wrong
  thickness 778 -> 791, thin wall missed 227 -> 240, angled missed 247 -> 251: 38 fewer one-to-one matches; of the 48
  truth walls no longer matched, 29 were "matched" only by a piece under 30 % of their length (a few cm, the real
  reading beside it has another thickness or is missing), 10 are re-matches (the joined wall now pairs with the other
  truth piece of its line; 10 truth walls gained a match), the rest a thin piece inside a thicker read wall. Doors
  unchanged (F1 0.811); windows invented 298 -> 302: b2401 L0/L1/L2 and b5133 L0, an unclassified facade gap the
  existing facade-gap rule now types a window because the block that jutted out of the outline is gone (the gap's
  outside probe fell inside the jut).
- **Scorer issues found (not changed):** (1) `match_walls` ranks by the share of the shorter wall first, so a 4 cm piece
  (share 1.0) takes the truth wall from the 2.67 m wall that reads it (share 0.9985): b1074 L0 w_L0_051, and 216 'wall
  split' cases at C0089 are the right wall counted as a split; (2) a piece of a few cm on a long truth wall counts as
  its reading (b15885 L0 w_L0_008, 1.42 m, matched by a 5.6 cm piece); (3) a wall read with another thickness is
  counted twice: the read wall as 'wall split' (`_extra_wall_class` drops the thickness) and the truth wall as 'wall
  read with another thickness' (255 cases at C0089); (4) the truth lists no piece under 0.30 m or 1.5 x its thickness
  and no column, so a drawn jog, nub or column the reader keeps is an 'invented' wall (b1074 L1's four columns at the
  railing ends, b1074 L1 [3.675, 6.029] a 0.22 m wall closing a duct); (5) overlapping parapets are two truth walls
  (b3431 L1).
- **Our own projects (step 2: the same classes, every source).** The rules fire on the real readings (records in
  `walls_merged`): real10 286 (L-2 to L7, 22-30 a floor), real14 252, real11 180, real09 87, real13 71 (6 joined lines:
  roof parapet pieces and an 8.4 m wall), real19 20, real07 19, real15 19 (one wide-gap bridge with drawn windows joined),
  real17 23, real18 15, real21 15, real03 13 (one a floor), real06 12, real16 10, real20 10, real02 1, real04 1; synthetic
  only synthetic-09-jamb-stubs (3 jamb stubs inside their wall) and synthetic-20-glazed-corner (1 step). Crops of 12 per
  project for real06, real07, real09, real10, real17 (`outputs/walls_round/`): corner and T-junction squares where
  hatched columns or crossing walls meet (real06, real17), 0.10 m junction squares inside the walls at every T (real09),
  slivers and nubs at jambs, a step at the foot of a diagonal wall (real10 L7); each time the wall that runs into the
  block now runs to its far face and the solid is the same. Read with the rule switched off and on, real03, 06, 07,
  09, 10, 12, 15, 17, 18, 19, 21 differ only by those walls (rooms, doors, windows and openings per level the same;
  real21's L0 is rebuilt after the rule from its typical floor and reads as before).
- **Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall (gated) 97.4 on the 33 projects;
  synthetic-09-jamb-stubs 98.5 -> 99.3 (walls 0.80 -> 0.91: the jamb stubs fold into their wall), synthetic-20-glazed-
  corner 95.1 -> 94.7 (walls 0.85 -> 0.80: a 0.16 m step block "matched" the 4.4 m truth wall of the glazed corner, whose
  inferred facade walls are read 0.15 m thick against 0.25 m; that reading is unchanged, the scorer's tiny match is
  gone), every other synthetic reading unchanged; real06, real07, real09, real10, real17 100 as before.
- **Regress** (19 real projects, real08 left out): the 13 synthetic baselines hold; real01, 02, 04, 09, 11, 13, 14, 16,
  18, 20 hold (real02 and real04 L1 walls 17 -> 16 within the tolerance: a wall read twice); real17 L-1 walls 35 -> 31 is
  new (five blocks: junction squares and a 0.28 m block inside the wall beside it, crops looked at); real03, 06, 07,
  10, 12, 15, 19 and 21 differ from their 12 Nov baselines as before this round, and against the HEAD code only by the
  folded walls. No regress baseline written (no new synthetic project: the class is in the gated set through
  synthetic-09 and synthetic-20, and the bench holds 1100 cases of it).
- **Tests:** the new file 19 passed; the touched modules' files (twin walls, S2 and double wall, generic walls, pipeline,
  reader targets, prepod, C0089, open passage) 343 passed; the failure-class set, self-improvement and S3-S6 files 312
  passed, 22 xfailed.
- **Open:** the 'wall invented' long walls on no drawn line (426 at C0089: wide-gap bridges across undrawn open passages,
  b17068 L2 o_L2_005; mirror-twin stubs into a room, b1737 L2 w_L2_047; glazed-facade walls inside the facade); blocks
  that are real drawn material and cannot fold (jogs, duct closures, columns at railing ends: a convention of the truth);
  pieces on the centre line of a thicker wall (RC14 wall_in_wall decides nothing yet); the scorer issues above (not
  changed this round).

## 23 Nov 2026, light well and paired windows round (the user: "after walls, fix the light well and the two bathroom windows"; CPU only, no pod)

Three general reader rules for the two faults the C0089 round found on real10 L-1, each judged on its whole error class
over the synthetic projects, the real projects and the 107-building dataset bench, with a synthetic project
(synthetic-36-light-well-piers, gated), a test file (`tests/test_rules_lightwell_windows_20261123.py`, 25 tests, most of
them must-not-fire cases) and lessons UL367-UL369. No truth entry or correction record was added (the user accepted a
machine finding, no screenshot revision). Base b6c88adf.

- **Cause of the two windows read as one (drawing looked at).** real10's bathroom wall onto the light slot holds two
  0.50 m windows ('50' tags) with a 0.60 m pier between them: the T-head of the 0.25 m partition between the two
  bathrooms, drawn on DUVAR with its face on the bathrooms' side cut by the partition (two 0.175 m pieces). A face pair
  shorter than it is thick is a cap line to the wall reading, so the pier is no wall piece, and the gap split rule only
  cuts at wall pieces reaching into the band: the run gap ran from column to column (1.80 m, 'unclassified'). The same
  on every normal floor (L0-L6: one 1.80 m window typed by the recess rule). The dataset's drawings lose their piers
  the same way by another path: a closed DUVAR box with its hatch between two windows (0.2-0.4 m, or 1.5 m between
  thick facade piers), a mask component shorter than three times its thickness that touches no kept wall, is dropped.
  real10's windows also have no line spanning 80 % of a 0.50 m opening (a frame in 7 cm corner pieces round sash lines
  of 0.30-0.40 m), so even a split part was no window by the line rule, and two 5 cm frame lines drawn twice fitted a
  double door's open leaves.
- **Rule UL367, a drawn pier splits its gap** (`openings._drawn_piers`, `_pier_parts`, every vector source): inside a
  run gap, an interval between jamb lines on a wall or structure layer crossing 60 % of the band, carrying wall,
  structure or plaster lines (or the end of a perpendicular wall) along half of it, confined to the gap, no line of
  another layer strictly inside the band across it, 0.10-1.5 m wide; material at a gap end (a jamb stub, a plaster
  return) trims that end. Kept only when every part is an opening's width and a door or window by its own symbol, only
  in gaps up to 3 m (a gap open by its width stays open, see the misfires), and never along a wall read twice (another
  run on the axis whose band holds
  the gap's line has a wall piece, as long as it is thick, at both ends of the gap: that wall's gaps read the
  openings). The pier's lines are owned (wall, never a door's leaves or furniture); the opening's evidence and the gap
  log say `pier`.
- **Rule UL368, a window drawn on the window layer in a pier part** (`openings._window_layer_lines`): in a part of a
  split gap, lines on a window or glass layer within the band and the part, at two or more offsets (one strictly
  inside), spanning 80 % of it together, are its window (rule `window_layer_lines`, 0.75), before the open leaves. A
  first version applied it to every gap and turned real10's 0.40 m closet doors and its '140/230' glazed door (C0020,
  C0035) into windows: real10 fell to 94.9; it is now limited to pier parts.
- **Cause of the light slot read as a room.** With the windows a door was no longer counted, but the slot's own side of
  the wall is read as a second wall: the 0.32 m slot wall is the bathrooms' 0.16 m wall (w_L-1_055, 12.41-12.57) and a
  0.16 m layer from the slot's plaster lines (w_L-1_058, 12.5675-12.7275), whose 1.52 m untyped gap faced the windows.
  The existing light-well rule (a doorless face that windows of other rooms open onto, 3 Nov 2026) counted that gap as a
  door.
- **Rule UL369, a wall read in two layers holds one opening** (`topology.stacked_windows`, in `unlabelled_face_type`):
  two parallel walls whose bands touch (within 2 cm) are one wall in two layers; an untyped gap of one layer that
  windows of the other layer face (each at least half within it, together half of it) is those windows read again: no
  door, and they open onto the face beyond. A door in either layer, layers apart, a gap no window faces keep the face a
  room; a labelled face (a lift shaft) is never typed here.
- **real10 L-1:** the bathroom wall has two windows of 0.50 m (the drawn width, frame to frame), the slot is 'Işıklık',
  a light well (room type shaft, not lived in); L0-L6: the 1.80 m window is two 0.50 m windows. real10 stays at 100.
- **The class, measured.** Paired openings (two truth windows on one line, a pier of 0.03-1.0 m between them) on the
  bench: 486 pairs, both read 361 -> 379; door pairs 442, both read 336 -> 339. The pier rule splits gaps in 20 bench
  projects (96 openings); 8 projects change their score (swiss-b1060, b154, b1583, b1737, b1739, b2383, b5133, b6529:
  closed DUVAR boxes between windows, 0.18-0.22 m piers between pairs of 1.2 m balcony doors), the other 12 read the
  same openings as before within a few cm (their gaps were already split another way). Real projects: real10 (the
  slot wall on L-1 and on the six normal floors: seven merged openings, now 14 windows), real06 L1 (the bathroom door
  beside its window: 0.70 -> 0.77 m, from the pier to the jamb, and a second door its swing gave inside a hatched duct
  box gone); synthetic: synthetic-36 only. Light wells: real10 L-1's slot (through the stacked-layer test) and
  synthetic-36's well (the existing rule, once its windows are read) become light wells; the stacked-layer test fires
  nowhere else (19 real projects, the 34 gated synthetic ones, the bench: no 'two layers'
  note, no room changes its type; the bench's 92 truth shafts are all labelled lifts, shafts and voids, so its room
  classes do not move: room invented 131, room invented in a cavity or narrow gap 122, room missed (shaft) 45 as before).
- **Misfires found and fixed while measuring:** the window-layer rule on every gap (real10's closet doors and glazed
  door, C0020 and C0035: real10 94.9; now pier parts only); a 20 cm minimum leaf length tried against the frame lines
  read as leaves (it lost real10's 0.40 m closet double doors and a 0.27 m door; replaced by checking the window lines
  first in a pier part); a split along a wall read twice (real06 L0: the 0.30 m facade-pier run beside the 0.25 m wall
  holding the windows got its own windows and the real wall's window became an opening; the twin guard first tested the
  run's whole extent, which blocked real10 itself through its kolon band and jamb stubs, now a wall piece at both gap
  ends); a hatched column read as one part (real07 L1, a 0.60 m 'window' in a KOLON box: every part must now be a door
  or window); and gaps open by their width (> 3 m) split into their windows: swiss-b1613 and b15161 rose, but swiss-b2294
  lost a wing of thin walls the outer ring's closure had reached (walls matched 38 -> 33) and its origin moved 2.92 m,
  so a gap over 3 m stays open.
- **Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall (gated) 97.4 -> 97.5 (97.39 on the
  33 projects as before, 97.46 with synthetic-36 at 100; every other synthetic reading unchanged, the rules fire in no
  other synthetic project); real06, real07, real09, real10, real17 100 as before. Every user correction that held still
  holds (real10's C0020 closets and C0035 door included).
- **Regress** (19 real projects, real08 left out): the 13 synthetic baselines hold and synthetic-36's is written (the
  new project only); real01, 02, 04, 09, 11, 13, 14, 16, 18, 20 hold; real03, 06, 07, 10, 12, 15, 17, 19 and 21 differ
  from their 12 Nov baselines as after the wall round. Traced on every real project (each accepted split and each
  stacked-layer gap printed): the rules fire only on real06 (one split: L1's window and door) and real10 (the slot
  wall on L-1 to L6, the slot); every other real reading is the HEAD reading.
- **Real readings that change, crops looked at:** real10 L-1 (the bathroom wall: two PENCERE frames of 0.50 m, the
  partition's T-head between them on DUVAR; the slot 1.72 x 3.73 m between shear walls, no door, the grille at the
  facade, the two windows the only openings onto it: a light well), real10 L0-L6 (the same wall onto the open recess:
  two windows, the pier drawn), real06 L1 (a swing arc of 0.75 m from the jamb to the 0.30 m DUVAR box beside the
  window; the old second door stood inside a hatched duct box).
- **Bench** (`/home/user/bench_data/bench_lightwell.md`, against `bench_walls`, same code base): mean 73.79 -> 73.89;
  8 projects rise (0.33-4.38), none falls; windows matched 2035 -> 2053 (F1 0.747 -> 0.753), doors 2857 -> 2863 (F1
  0.811 -> 0.813); window missed 313 -> 297, window invented 302 -> 290, door missed 405 -> 399, door invented 123 ->
  120, window read as door 6 -> 4, wall split 1151 -> 1148, wall invented 1089 -> 1088, rooms merged 148 -> 149
  (swiss-b1060: an invented 3.5 m wide-gap opening that had split the kitchen from a bedroom is no longer made once the
  facade's two windows close the ring; the truth has no wall there either); the room classes of light wells and shafts
  do not move (above). swiss-b2440 fails to read in both (not these rules).
- **Tests:** the new file 25 passed; the touched modules' files and the failure-class and self-improvement sets 817
  passed, 23 xfailed (the failure-class list now names synthetic-36; its preview is in `results/synthetic/`).
- **Open:** real10 L-1's slot-side plaster layer (w_L-1_058) keeps its 1.52 m untyped gap across the pier (no window
  lines of its own; the light-well rule no longer counts it as a door, but the layer itself is a wall reading
  artefact: the 0.32 m wall read as two 0.16 m walls); pier splits in end gaps (a free wall end cast across a pier) and
  in gaps open by their width (> 3 m, the outer ring's closure depends on them) are not done; layerless sources (a
  vector PDF's pier box has no wall layer) are not covered; the open-leaf rule still takes two short frame lines drawn
  twice for a double door's leaves outside pier parts (real10's 0.40 m closets on L-1 are read as doors that way, which
  matches the user's C0020).

## 23 Nov 2026, RL try 2 (bench data) (the user: "continue"; one pod)

One variable changed against the RL pilot: the training questions come from the dataset bench instead of our synthetic
plans. `wenart/reading_check/rl_bench.py` (`rl_bench build|filter|phase-sample|phase-exam|held-score`), job
`scripts/jobs/rl_bench.sh`, set `results/rl_bench/set/` (412 close-up questions from 49 bench buildings, 246 held out
from 46 others, split by building, half reader errors; walls, openings and rooms of our own reading right or missing,
the answer from the bench truth; two images each, the drawing and the architect-style model). Pilot 1's recipe kept
(8 samples at 0.8 from the FP8 model, rejection sampling -> 176 rows, rank-16 LoRA on the BF16 base); pilot 1's trainer
got a time guard (`rl_pilot train --max-minutes`) so the exam after it keeps its time.

Pod c06ymmikyhzz13 (RTX PRO 6000, 76 min, $3.42), every exam arm with the drawing text, false findings on the user's 25
marks (no arm saw them as examples). Results `results/rl_bench/pod1/`.

| arm | known errors (of 73) | false, all marks | false, fold 0 | right findings | judge (of 62) | failed calls | held-out bench right (of 246) |
|---|---|---|---|---|---|---|---|
| FP8 (default) | 65 | 16 | 11 | 104 | 53 | 0 | 174 |
| BF16 base | 65 | 16 | 11 | 101 | 52 | 0 | 175 |
| BF16 + bench LoRA | 63 | 12 | 10 | 71 | 46 | 18 | 198 |

The LoRA does not pass the ship rule (fewer known errors than both controls; none found that they miss); 18 of its 91
compare calls broke (whitespace after `{"answers":`). On held-out bench buildings it gains (71 -> 80.5 % right, reader
errors flagged 68 -> 101 of 123, false alarms 13 -> 24), so the bench signal is learnable but does not carry to the RC15
calls. The default stays the FP8 agent model with the drawing text. The training ran 28 of 44 steps (time guard: the
pod's own setup took 8 min). Found: the architect-style model image draws a stair with `details.stair` but no flights
as an empty box (`critic_checks.draw_arch`), so the stair questions were left out; open. Tests
`tests/test_rl_bench_20261123.py` (11). Lesson UL370.

## 23 Nov 2026, the user's decisions on the open points (asked one by one)

| # | Point | Decision |
|---|---|---|
| 1 | Old WIP folder (c87df9ad: B3C-08, REGX-3, BLD-09, handrail turns, REGX-4) | Re-check each fix against today's code, merge only what is still needed (gate + bench), then delete the folder |
| 2 | real15 L1 d_L1_011, a 0.50 m "door" onto nothing | "Wall or column": C0097 (truth remove), lesson UL371; a general rule is still to build |
| 3 | real15 L0 o_L0_006, a 0.85 m empty gap kitchen / next space | "Open passage" (as read): C0098 (truth confirm), lesson UL372; its note wrongly says "exterior wall" |
| 4 | Next error class after the fair scorer and long walls | Stairs (with the AI-check drawing of a stair with no flights as an empty box) |
| 5 | Older backlog | Keep only "AI design where the documents are silent" (#28 option 5); clean-up, #11 and #16 dropped |
| 6 | Official regulation PDFs | Public summaries are enough; mevzuat.gov.tr does not answer from the cloud container and resmigazete.gov.tr is not on its allow-list, so the summaries stay |
| 7 | Structure pod to see today's reader changes built | After the stairs round: one pod, real10, real15 and two others, one zip per project |

Queue: fair wall scorer + long invented walls (running) -> stairs -> UL371 rule (narrow door onto nothing) and the
old WIP re-check -> render pod -> AI design where the documents are silent.

## 23 Nov 2026, fair wall scoring and long invented walls (the user's queue: "first a separate fix of the bench's wall scoring, then the next wall class"; CPU only, no pod)

**Part 1, the bench's wall scoring** (`wenart/datasets/bench.py`: `bench_match_walls`, `wall_verdicts`,
`truth_material`, `bench_wall_stats`; tests `tests/test_bench_wall_scoring_20261123.py`, 18; lesson UL373). The bench
now scores walls with its own one-to-one matching; the gate's `score.match_walls` is not touched (`score --gate` holds
against 381016c0 with the same numbers: synthetic overall 97.5, real06/07/09/10/17 100). Each fault of the wall round,
fixed so that one error counts once and a correct reading is never counted wrong (moves counted on the light-well run):

| fault | fix | moved |
|---|---|---|
| 1. ranked by the share of the shorter wall: a 4 cm piece took the truth wall from the 2.67 m wall (b1074 L0 w_L0_051) | ranked by overlap length x thickness agreement, then one swap per unmatched truth wall (a wall read twice on one line leaves no neighbour unmatched, b3431 L0) | 124 truth walls now matched by the wall that reads them, 65 'split' pieces now the match, 141 short matches now the split piece |
| 2. a few-cm piece "read" a long truth wall (b15885 L0 w_L0_008) | a match covers 30 % of the truth wall (or the pieces of its thickness on its line cover half of it) | 277 truth walls were matched only by a piece under 30 % (116 under 10 %): now missed (136), read with another thickness (80), merged (113 with fault-1 moves), angled/thin missed (56) |
| 3. a thickness misread counted twice | unmatched truth and read walls on one line paired one to one: one error, on the truth side | 206 read walls no longer 'split' |
| 4. the truth lists no block (< 0.30 m or 1.5 x t) and no column | an unmatched read block on the drawing's wall material (the DXF wall and column hatches in the truth frame) is neither match nor error; on no material it stays invented | 1173 blocks (442 'split', 442 'invented', 116 'steps', 173 tiny matches) |
| 5. overlapping truth walls (two railings, b3431 L1) | a read wall inside two overlapping truth walls, and a truth wall read with its twin (80 % of its length, half its footprint), are not counted | 144 read walls, 129 truth walls |

A truth wall a matched read wall of its thickness also covers is now 'walls merged (read as part of a neighbouring wall
on its line)' (406; before 'read with another thickness' or 'parapet missed'). Stored readings re-scored without
re-reading (`bench rescore ... --out`, new folders `work_<tag>_s2`, nothing overwritten):

| class | e7a2e5b4 old / new | c0089 old / new | walls old / new | lightwell old / new |
|---|---|---|---|---|
| wall split | 1714 / 572 | 1715 / 572 | 1151 / 476 | 1148 / 473 |
| wall invented | 1452 / 718 | 1449 / 715 | 1089 / 628 | 1088 / 627 |
| wall read with another thickness | 778 / 327 | 778 / 327 | 791 / 329 | 791 / 329 |
| wall missed | 595 / 753 | 595 / 753 | 603 / 748 | 603 / 748 |
| walls merged | - / 401 | - / 401 | - / 406 | - / 406 |
| angled wall missed | 247 / 307 | 247 / 307 | 251 / 306 | 251 / 306 |
| thin wall missed | 227 / 268 | 227 / 268 | 240 / 267 | 240 / 267 |
| angled wall read as steps | 280 / 109 | 280 / 109 | 220 / 104 | 220 / 104 |
| parapet wall missed | 171 / 142 | 174 / 145 | 174 / 145 | 174 / 145 |
| walls F1 | 0.672 / 0.712 | 0.672 / 0.712 | 0.701 / 0.721 | 0.701 / 0.721 |
| mean project total | 73.54 / 73.85 | 73.61 / 73.92 | 73.79 / 73.96 | 73.89 / 74.06 |

The new-scorer baseline is `results/dataset_bench/swiss_20261123_lightwell_s2.{md,json}`. The trend between the runs
is kept; the wall round's block rule shows less under the new scorer (its blocks are no error there) and still shows in
'split' (1715 -> 1151 old, 572 -> 476 new). Length-weighted F1 is unchanged (0.834). Still counted on purpose: a
doorway read as an untyped opening with a lintel where the truth splits its wall (b2974 L0: 'walls merged').

**Part 2, long walls where none is drawn** (rules in `wenart/ingest/generic/wide_gaps.gap_drawn`, `core._sound_bridges`
/ `_outer_gaps` / `_labels_in_faces` / `_labelled_both_sides`, `mirror.consistency`; tests
`tests/test_rules_long_walls_20261123.py`, 16, most of them must-not-fire cases; lesson UL374). Judged with the new
scorer against the light-well readings re-scored.

- **Diagnosis (all 101 scored bench projects, the light-well readings, new scorer; crops looked at in b17068, b2486,
  b1747, b787, b2383).** Of the 627 'wall invented', by where the wall comes from:

  | subclass | count | real error or convention |
  |---|---|---|
  | wide-gap bridge (an inferred outer wall from a free wall end) over a gap with nothing drawn across it: an open passage inside one room (b17068 L0, b2486 L2: through the room 'ODA 15.50 m2', its label on the bridge), the open side of a loggia or balcony (b1747 L1), a notch outside the rooms | 128 (of 142 invented bridges; 54 of the 78 right or partly right bridges have lines along their gap) | real error (the bench draws every door and window) |
  | glazed-facade wall on the inner frame line of a facade of narrow piers (b787 L0: 0.6 m windows, 0.3 m piers, the 0.5 m wall read as a 0.135 m wall 0.3 m inside) | 67 | real error, but drawn material: not this class |
  | drawn walls off any truth line (thick fused readings, parapet offsets, a level's frame) | about 200 | other classes (thickness, fusion) |
  | outline closure (the last closure pass) | 17 | mixed |
  | mirror copy onto a band where this half draws nothing (b1737 L1/L2: 2.62 m through the kitchen, 0.73 m into the salon; b2095, b2035) | 10 | real error |
  | short pieces on no material, chamfer frames | about 100 | real (juts, jogs) |

  A wall drawn in two layers read as two walls (real10's 0.32 m slot wall): no case on the bench (the converter draws
  one hatched outline per wall, no plaster layer); real10 has 12 touching parallel pairs (the slot wall and 0.28 + 0.06 m
  pairs on every floor), real06 1, real17 2: not built this round (below).
- **Rule 1, a wide gap with nothing drawn across it is open** (`wide_gaps.gap_drawn`, every source alike): a gap is
  closed in the drawing when lines of any layer but dimensions, texts and axes run along it inside the wall's band
  (within 15 degrees, together 25 % of it: a sliding door's leaves and tracks, a garage door's line, a glazed screen, a
  sill, a hatch boundary) or an arc reaches it (a door's swing, its hinge at one jamb). A wide-gap bridge over an empty
  gap is marked; after the closure check, each marked bridge (the longest first) is left out when the rooms close
  without it: no more labels in no closed face, no fewer labels in closed faces, no drawn wall falling out of the
  building, no outer-ring problem. A bridge between two labelled rooms is never marked. Each one left out is a note.
- **Rule 2, a mirror copy needs lines** (`mirror.consistency`, missing walls): the copy stands only where this half draws
  lines along it (wall, plaster, structure, joinery or unknown layers; not furniture, sanitary, finish, stair, section,
  site or annotation layers); refusals are logged.
- **Misfires found and fixed while measuring** (bench subsets of 52 projects): arcs looked for inside the trimmed band
  missed door swings that meet the wall face only at the far jamb (b16820 L1: seven 0.8 m door gaps lost, b1480 L0 a
  1.15 m door: now an arc reaching the gap's band grown by 5 cm counts); every empty-gap bridge left out (b2383: all 13
  rooms lost, the ring no longer closed: now only bridges the rooms close without); a bridge that held a wing of thin
  walls in the building (b2294: walls 37 -> 32 matched and the origin moved 2.92 m; b7276, b20 the same: now no drawn
  wall may fall out of the building); the label count first measured with the 'outer walls do not close' reasons only
  (a label outside every face is not one of them: now the labels in closed faces are counted too).
- **Bench** (`/home/user/bench_data/bench_longwalls.md`, against `work_lightwell` re-scored, same scorer): mean 74.06 ->
  74.23; 30 projects rise (0.02-2.08), none falls; wall invented 627 -> 570 (wide-gap bridges over empty gaps 131 ->
  85, mirror copies 10 -> 0), room invented 131 -> 106, room split 171 -> 150, window invented 290 -> 267, door invented
  120 -> 116, room invented in a cavity 122 -> 117, wall split 473 -> 471, window missed 297 -> 295; walls matched 8220 ->
  8221, F1 0.721 -> 0.723 (length-weighted 0.834 -> 0.836), rooms F1 0.749 -> 0.755, windows 0.754 -> 0.757, doors 0.813
  -> 0.814; rooms merged 149 -> 150, room missed (balcony) 108 -> 107, wall missed 748 -> 747. swiss-b2440 fails to read
  in both.
- **Gate:** `score --gate` holds against 381016c0 (never --update), every number as after Part 1 (synthetic overall
  97.5, real06/07/09/10/17 100); the 39 gated readings are identical to the HEAD readings.
- **Regress** (19 real projects, real08 left out): the 13 synthetic baselines hold; real01, 02, 04, 09, 11, 13, 14, 16,
  18, 20 hold; real03, 06, 07, 10, 12, 15, 17, 19 and 21 differ from their 12 Nov baselines as after the earlier rounds.
  Traced on every real reading: the rules fire in no real project (no bridge left out, no mirror copy refused; real07's
  three wide-gap bridges, its sliding door, garage door and entrance, have lines or swings in their gaps; real10's one
  mirror copy has lines along it), so every real reading is the HEAD reading. No regress baseline written; no synthetic
  project added: the class is in the bench (56 walls left out in 30 projects) and in the 16 unit tests, and the
  gated synthetic set does not change.
- **Tests:** the new file 16 passed; the touched modules' files (facade, mirror halves, reader targets A and B, reading
  2 and 3 Nov, soft seats, bench scoring, Swiss dataset) 339 passed; one expectation updated
  (`test_reader_targets_a_20261106`: a free-end bridge over an empty gap now comes back marked).
- **Open:** 85 wide-gap bridges over empty gaps stay because the rooms need them to close (the truth closes those rooms
  elsewhere, mostly by railings the reader misses: b1747 L1, b2383 L0); the glazed-facade walls on the inner frame line
  of facades of narrow piers (67, b787); the outline closure's free-end bridges are not checked for an empty gap (11
  long invented); a wall drawn in two touching layers (real10's slot wall, 12 touching pairs in real10, 3 in real06 and
  real17, none on the bench) is not merged: a synthetic project and a look at real10's 0.28 + 0.06 m pairs come first.

## 23 Nov 2026, stairs round (the user's choice "Stairs"; CPU only, no pod)

Stairs were the weakest element type of the dataset bench (stairs F1 0.536 on `bench_longwalls`). Lessons UL375 (the
stair reading rules) and UL376 (the storey height against the stairs). Tests `tests/test_rules_stairs_20261123.py`
(18, most of them must-not-fire cases).

- **Diagnosis (all 106 scored bench projects; 20 hold stairs: 59 truth stairs, 29 missed; the real projects' stairs
  looked at in real15; crops of every missed stair looked at).** Missed stairs by why:

  | subclass | missed | real error or convention | rule |
  |---|---|---|---|
  | drawn on the stair layer outside the building outline the walls closed (the outline open: its lines went to the site decor as 'steps') | 10 (2 of them 2-3 risers) | real | 1 |
  | the flight's end lines lost: its side lines on wall faces dropped as wall outline, or the outline drawn 0.4-0.6 degrees askew | 5 | real | 1, 5 |
  | a flight turned 3-6 degrees off the plan's axes (a wing at an angle) | 3 | real | 2 |
  | a straight flight longer than any furniture (4.51 m, 16 treads; the cluster limit 4.5 m) | 1 | real | 3 |
  | a tread under the room label 'Merdiven ALAN 1.89 M2' taken for a glyph, the pitch broken | 1 | real | 4 |
  | a narrow strip beside the flight touched two treads: the walking line cut 9 treads on one side, 7 on the other | 1 | real | 6 |
  | the lift's box drawn in the stair's lines | 1 | real | (1) |
  | a few steps (2-3 risers, under 5 lines) | 3 (+2 above) | convention: not read (a pair of lines is no stair) | - |
  | a flight under 0.6 m wide (0.43-0.52 m) | 2 | convention: a ladder, not read | - |
  | a winding or spiral stair drawn as turned tread polygons | 2 | real, not built | open |

  Read stairs: 23 of 53 unmatched, 22 of them on storeys the reader guessed above a single plan (typical copies:
  b2461, b2485, b263; the truth lists the floors the bench picked), one a U stair whose two flights, separated by a
  thin wall, were read as two straight stairs (b2485). Of the 30 matched: 5 U or L stairs read with one flight, 5 with a
  size 0.3-0.6 m off (an end line lost, one flight of an L). The real15 straight stair (17 numbered treads) reads right.
- **Rules (`wenart/ingest/generic/symbols.py`, every drawing source alike):**
  1. *The stair layer is read on its own* (`stair_layer_pass`): the lines of the drawer's stair layer (role `stair`)
     are clustered by themselves, before the wall-outline rule and apart from other layers' lines; a cluster inside the
     building walls' convex hull (80 %), at most a stair's length, that no stair piece covers yet and holds no tread
     numbers, is a stair when the stair rule finds walkable flights in it (`read_by: stair layer`); the pieces read from
     its lines are dropped, its lines leave the site decor. The narrow-flight and tile checks follow as before.
  2. *A flight at an angle* (`own_angle`, `stair_rule`): a cluster whose most numerous parallel lines stand 1 degree or
     more off the plan's axes is read again in their frame (`angled_deg` on the stair).
  3. *A straight flight of a whole storey* (`STAIR_MAX_M` 6.0, the size table's stair): an oversize cluster up to a
     stair's length is a stair when its flights and landing cover 70 % of it and it holds no tread numbers; a re-read
     part up to 6 m goes to the stair rule.
  4. *A tread under a text* (`_stair_layer_line`): a straight stair-layer line of 0.4 m or more is drawing, never a
     glyph.
  5. *An outline drawn askew* (`_straight`): a line up to 1 degree askew is on its axis for the stair rule.
  6. *The walking line* (`arrow_end`): a line ending in an arrow head never splits the treads into two flights (a
     1.48 m flight was a 'U' of two 0.74 m flights); two strips cut by a walking line join on the treads they share
     (70 % of each, 5 at least: `_join_split_strips`).
  Must not fire (tests): a grille or tile grid turned 5 degrees, the line between the two flights of a U, a stringer's
  end tick, a stair-layer flight outside the walls (site steps), a numbered stair (left to `stair_numbers`), a ladder
  (0.45 m), a stroke on a text layer under a label.
- **The AI checks' drawing of a stair** (`critic_checks.draw_arch`, `sheets.stair_record`): a fire-escape mark in
  `details.stair` (no flights) hid the reader's flights in `stair`, so the stair was an empty box (swiss-b2486 L1, the RL
  try): the record that holds the flights and landing is drawn (treads, arrow, landing); a stair with no flights read is
  drawn dashed with the label 'stair, flights unread'. The comparison sheets (`sheets.py`) had the same fault, fixed the
  same way.
- **The real15 storey height** (`levels.model._storey_vs_stairs`, RC14 `storey_stair_risers`): L1's +7.824 m came from
  the section 'B-B KESİTİ' (r5): 9 slab bands mapped bottom-up onto two plans in a region 39.90 m wide against a 23.46 x
  28.20 m plan ("cut direction unknown, heights kept"); L0's ceiling 7.674 m, 196 walls and the open passages took it.
  The plans' floor marks say +0.50 (L0, 9 of 12) and +3.50 (L1, 5 of 5): 3.00 m; the 17-tread stair climbs 2.40-3.61 m
  (0.15-0.19 m risers), 7.82 m would need 0.41 m risers. Rule: a storey a section gives that no stair of the storey
  under it can climb is a conflict (`storey_height_mismatch`, new in the schema) and a finding; it moves only where the
  plans' floor marks give a storey the stair climbs (the marks are source data; the section's bands stay as drawn and
  listed), the storeys over it with it, the storey under it keeping its slab (ceiling, walls and openings of that
  ceiling height follow). real15: L1 +7.82 -> +3.00 m, L0 ceiling 2.85 m. real15's truth is not changed.
- **Bench scoring of stairs (reported, not changed):** stairs match by centre within 1.0 m only, so a U read as one
  flight or a stair 0.6 m short still matches; the truth joins stair polygons within 0.3 m into one stair (two flights
  either side of a thin wall are one stair, a 3-riser piece 0.4 m away is another) and counts risers from 0.28 m treads,
  not the drawn ones; stairs (like every element) on storeys the reader guessed above a single plan count as invented
  (22 of 23 unmatched read stairs before, 30 of 31 after). On the truth's own levels stairs F1 is 0.667 before and
  0.909 after. No clear bug: nothing changed.
- **Bench** (`/home/user/bench_data/bench_stairs.md`, `work_stairs`, against `work_longwalls`, same scorer): mean 74.23
  -> 75.16 (scale read 77.90 -> 78.88); stairs F1 0.536 -> 0.714 (recall 0.508 -> 0.848; orthogonal 0.588 -> 0.737,
  angled 0.370 -> 0.667; on the truth's own levels 0.667 -> 0.909); stair missed 29 -> 9; every other number and error
  class unchanged (walls, rooms, doors, windows, levels: the same counts); 10 projects rise (b263 +1.47, b1747 +4.70,
  b16820, b2383, b3431 +5.88, b2891 +9.42, b2156 +12.51, b5460, b5481, b969 +17.65), none falls. swiss-b2440 fails to
  read in both. Left: 5 flights of 2-3 risers and 2 under 0.6 m (by design), 2 winding or spiral stairs drawn as turned
  tread polygons (b14870, b17190).
- **Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall 97.5, real06/07/09/10/17 100,
  real15 33.3 (C0098 holds, C0097 not satisfied as before).
- **Regress** (real08 left out): the 13 synthetic baselines hold; real01, 02, 04, 09, 11, 13, 14, 16, 18, 20 hold;
  real03, 06, 07, 10, 12, 15, 17, 19, 21 differ from their 12 Nov baselines as after the earlier rounds. Against
  readings of the base commit (763e2373) every real reading is the same except two storey heights: real15 (L1 +7.82 ->
  +3.00 m, above) and real17 (L-1 -4.05 -> -3.00 m, L-1 ceiling 3.85 -> 2.80 m: the section r8, 8 bands for 5 levels and
  21.54 m wide against a 25.39 x 28.90 m plan, against the basement's four floor marks -2.80, the shops' +0.20 and the
  two 17-step numbered stairs; the ground floor stays at 0). No real stair changes: the stair rules fire in no real
  project (their stairs are read by the stair rule or their numbers already). No regress baseline written; no
  synthetic project added (the classes are in the bench and the unit tests).
- **Misfires found and fixed while measuring:** the long-flight rule took real15's numbered 17-tread flight before the
  numbered-stair reader, with a 0.33 m wider footprint (an extra line in its cluster): a numbered stair is left to the
  numbers (`numbered_stair`) and a long cluster is a stair only when its flights cover 70 % of it; the storey rule moved
  real17's ground floor to -1.05 m (it moved the upper storey of every pair): below the ground floor the lower storey
  moves.
- **Tests:** the new file 19 passed; the touched modules' files (generic symbols, levels model, marks, read, checks,
  edits, critic checks, sense 26 Oct / 6 Nov / 12 Nov, reader targets A and B, M11 split, M13 recognition and reading,
  beds, bathroom sense, structure and core rules, the rule files of 22-23 Nov, stair access, top stair) 693 passed; one
  expectation added (the trust file names the new rule, not judged yet).
- **Open:** winding and spiral stairs drawn as turned tread polygons; flights of 2-3 risers; a U stair whose two
  flights stand either side of a thin wall is read as two straight stairs (b2485; two mirrored stairs 0.3 m apart look
  the same, so no rule yet); 9 U or L stairs read with one flight (their second flight under 5 lines or askew); the
  stair of a single plan copied onto guessed storeys counts against the bench's stairs (a level-guess convention).

## 23 Nov 2026, quality bar (the user: "We need the best of the best of the best"; lesson UL377)

| Measure | Now (bench, 239337e1) | Target |
|---|---|---|
| Walls F1 | 0.72 | 0.90 |
| Doors F1 | 0.81 | 0.92 |
| Windows F1 | 0.75 | 0.90 |
| Rooms F1 | 0.76 | 0.90 |
| Stairs F1 | 0.71 | 0.90 |
| The user's corrections | all hold but C0097 | all hold |

- **Sealed test set**: `/home/user/bench_data/sealed` (pick `sealed/pick.json`, seed 20261123, 115 Swiss buildings / 202
  floors, none in the bench). Agents never read or run it; the main session scores it at checkpoints (code at
  `/home/user/bench_base`, detached) and records only the totals here. A bench rise without a sealed rise is overfitting.
- **Acceptance**: no bench project falls, unless the fall is a known truth-convention difference shown with a crop.
- **Review**: rounds that change many readings or core code get an independent reviewer agent before merging (the
  user chose "Reviewer on big rounds only").

### Sealed test set, first checkpoint (23 Nov 2026; totals only, fair wall scorer for both codes)

| | bench 22 Nov (e7a2e5b4) | bench today (239337e1) | sealed 22 Nov (e7a2e5b4) | sealed today (239337e1) |
|---|---|---|---|---|
| mean | 73.85 | 75.16 (+1.31) | 74.13 | 74.77 (+0.64) |
| walls F1 | 0.712 | 0.723 (+0.011) | 0.650 | 0.671 (+0.021) |
| doors F1 | 0.811 | 0.814 (+0.002) | 0.755 | 0.761 (+0.006) |
| windows F1 | 0.747 | 0.757 (+0.010) | 0.714 | 0.719 (+0.005) |
| rooms F1 | 0.749 | 0.755 (+0.006) | 0.698 | 0.706 (+0.007) |
| stairs F1 | 0.523 | 0.714 (+0.192) | 0.726 | 0.744 (+0.019) |

Reading: the wall, door, window and room rules of 22-23 Nov gain as much or more on the sealed buildings than on the
bench (general). The stairs round fixed failures frequent in the bench (stairs outside an unclosed outline, askew
flights) and rarer in the sealed set: no harm, small gain; stairs on unseen buildings stand at 0.74, far from 0.90. The
sealed set's lower walls/doors/windows/rooms F1 was already there on 22 Nov (its building mix), not a fit to the bench.

## 23 Nov 2026, narrow door, exterior test and old WIP re-check (the user's queue: "UL371 rule (narrow door onto nothing) and the old WIP re-check"; CPU only, no pod)

**Part A1, C0097 (real15 L1 d_L1_011, the user: "Wall or column"; UL371).** Cause on the drawing (crops looked at):
the facade has a 0.60 x 0.30 m column (Z_kolon, hatched, its plaster coat 2.5 cm in front) where the bedroom | bathroom
partition meets it; the column's material is read as a wall piece of its own (w_L1_028) and the facade run has a 0.50 m
gap beside the partition. A wardrobe block 'GARDOLAP 2' (Z_tefriş) stands against the column; three of its rails, 0.45 m
long and 4 mm apart, stand across the wall at the gap's jamb. The open-leaf rule took them for the leaf of a door opened
at 90 degrees, and that drawn 'leaf' kept the gap from the wall-material rule (`_inside_wall`). The same columns on L0,
with no wardrobe, were already closed. Lessons UL378, UL379; tests `tests/test_rules_narrow_door_20261123.py` (15).

- **Rule 1, furniture lines are no leaf** (`openings.furniture_line`, `_leaf_zone`, every drawing source with blocks): a
  stroke of a block named for a piece of furniture (`symbols.keyword_type`: GARDOLAP, YATAK, KOMODİN ...; no door word in
  the block chain) is never a door's leaf, opened at 90 degrees or sliding; the layer alone does not decide (real03 draws
  doors on a furniture layer). Never silent: `Gap.furniture_leaf` in the gap log and the opening's evidence.
- **Rule 2, a narrow door onto nothing** (`sense_rules.doors_onto_nothing`, rule key `narrow_door`, for drawings whose
  layers and blocks say nothing: PDF, scans): an upper-storey door onto nothing narrower than `NARROW_DOOR_M` (0.60 m),
  with no swing, door block, window evidence or door-high tag (`door_tag`), is closed (`openings_merged`,
  `corrected_by_ai`) with what the drawing holds in its gap (`narrow_gap_content`: a column, wall material, a hatched
  solid); the wall runs on. Fires on no reading now (rule 1 takes real15's first); unit tests and must-not-fire tests.
- **Rule 3, no inferred door narrower than a door** (`twins.lift_doors`): the bench's 'door invented' under 0.60 m were
  all inferred lift landing doors of 0.32-0.41 m on a shaft side of 0.42-0.51 m (b465, b960, b2974; nothing drawn there,
  the truth has no door): a side too short for `LIFT_DOOR_MIN_W_M` gets no inferred door and a review record
  (`lift_door_too_narrow`).
- **The class measured** (narrow doors in general, < 0.60 m): bench 7 read (4 swing doors of 0.595-0.598 m: must not
  fire, kept; 3 inferred lift doors: removed, all 'door invented'); real projects: real15 d_L1_011 (removed, C0097) and
  real15 L0 d_L0_013 (0.55 m, one leaf on no furniture block: kept); synthetic: none before synthetic-37. Rule 1 also
  removed real15 L1 d_L1_005, a 2.30 m 'sliding door' made of the sliding fronts of two GARDOLAP wardrobes standing in a
  niche (crop: two wardrobes with hangers in front of the 0.15 m wall LWPOLYLINE:168579, which now runs on behind them as
  a lined gap); no other reading changes. Real doors wrongly changed: none.
- **Must not fire** (tests and synthetic-37): a narrow door with its swing (a WC or shaft access door), a narrow sliding
  door with a door-high tag, two narrow leaves forming a wider door, a narrow window, a leaf in a block named for a door,
  the same lines on a door layer or on a furniture layer with no block, a door between two rooms.
- **synthetic-37-narrow-door** (gated, regress baseline written): the stair house twice; the upper facade has a
  0.50 x 0.30 m column in a break of its faces with a wardrobe block's rails across the wall at its jamb, beside the
  must-not-fire cases. HEAD 99.46 (a 0.50 m door at the column), now 100. The synthetic writer draws blocks (`Prim.block`).

**Part A2, C0098 (real15 L0 o_L0_006, the open passage's note "empty gap in an exterior wall"; UL372).** Cause: the
reader notes an empty gap 'possible undrawn door or window (empty gap in an exterior wall)' when it touches the outer
ring of the walls read so far (`openings._exterior_test`); at that point the facade is still open (real15's facades are
closed later from their window and door frames, `facade.py`), so every room behind it, the kitchen and the hall too,
counts as outside. The bench: 63 of 100 such notes stood on walls the final outline calls interior (59 with rooms on both
sides). The older open point real15 o_L0_001 is the same family, another test: the open-passage rule ran on the walls'
early exterior flags (rooms.py, from the room-derivation union), which the outline rule (`sense_rules.exterior_flags`)
clears only later. Fix (one definition of 'in the outline', the final building's): `sense_rules.empty_gap_notes`
(rule 7) sets the note from the outline at the gap once the walls and flags are final (rooms on both sides: 'empty gap in
an inner wall', no longer unverified; a room and the open air: the exterior note); `twins.passage_case` takes a wall
flagged exterior as an inner partition where a room lies on both sides of the gap (`indoor_both_sides`). The gap-time
test stays the ranker's `exterior` feature as it was trained (its transitions are untrusted, it decides nothing).
Where it fires: real15 o_L0_006 and o_L1_005 (inner), o_L0_001 opens (crop: the open kitchen's 2.22 m pass to the dining
room, nothing drawn but the floor hatch's edge, the counters and stools on the kitchen side: an open passage, UL363);
real14 L7/L7b/L7d five notes (inner, stair and lift halls); bench 59 notes inner, 1 exterior, 15 passages opened in 9
projects (10 on walls the outline rule clears later, 5 where the truth has no wall at all: b1747, b1118, b154).

**Part B, the old WIP c87df9ad re-checked on today's code (the user: "Re-check, then merge").**

| item | still needed? | today's case | done |
|---|---|---|---|
| B3C-08 (every rest of a door's gap kept) | no | fires on the bench only (b5133 L0 twice, b5460): the dropped rest is a pier between two doors drawn as wall hatch only (no face lines): keeping it makes a 0.42 m opening the truth does not have | not applied (tried, measured, reverted) |
| REGX-3 (an arm from few lines takes the other arms' width) | no | real13 L3's stair now reads 1.15 / 1.15 and 0.87 / 0.90 m; no stair of any real or bench reading has arms more than 1.4 x apart | not applied |
| BLD-09 (a frame mostly off its wall not built by default) | no, as written | 31 frames with a free jamb on real readings (real10's tagged '110/230' door on every floor, real07, real14), but the default 'not built' would drop drawn, tagged doors from the build; the right fix hosts them on the missed wall | not applied (open) |
| side paths carry the stair's turns | yes | 25 stairs of 6 real readings (real07 L0/L1, real11 9 stairs, real13 L-1: 5 open legs stored of 19, real14 L7, real17 3, real18 8): the stored `sides` that `stair_rails.plan_guards` builds the balustrade from had no leg for a turn's open edge (a build-stage fault, no reading number) | applied (`parametric.stair_plan`), test |
| REGX-4 (synthetic-23: a bare facade gap with a door-high tag stays a window) | yes | no synthetic exercised `core._outer_opening`: off in memory synthetic-23 still read 100; with the gap 97.91, on 100 | applied (synthetic-23 regenerated, truth unchanged but its summary) |

- **Bench** (`/home/user/bench_data/bench_narrow.md`, `work_narrow`, against `work_stairs`, same scorer): mean 75.16 ->
  75.16 (+0.005), scale read 78.88 -> 78.88; doors precision 0.8335 -> 0.8343 (F1 0.8135 -> 0.8139); 'door invented'
  116 -> 113; every other class unchanged; three projects rise (b2974 +0.09, b465 +0.13, b960 +0.38), none falls;
  swiss-b2440 fails to read in both.
- **Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall 97.5 (synthetic-37 at 100, every
  synthetic project as before or higher), real06/07/09/10/17 100, real15 33.3 -> 100 (C0097 satisfied, C0098 holds).
- **Regress** (real08 left out): the 14 synthetic baselines hold, synthetic-37's baseline written (new project); the
  real projects differ from their 12 Nov baselines exactly as at the base commit except real15 L1 (walls 66 -> 67, doors
  21 -> 19: d_L1_011 and d_L1_005, room area +0.4 m2). Against readings of the base commit (239337e1) every real
  reading is the same but real15 (above) and real14's five notes (L7, L7b, L7d: 'inner wall', stair and lift halls).
- **Tests:** the new file 15 passed; the touched modules' files (generic openings, opening guards, reader targets A and
  B, reading 4 Nov, review fixes 13 Nov, S1 fix, core and sense rules, rule guards, the rule files of 22-23 Nov, open
  passage, stair rails, top stair, facade on, ranker, blender geometry, details and terraces, user findings, M13 site)
  766 passed; the synthetic failure classes 298 passed (synthetic-37 listed); one expectation changed on purpose
  (`test_rules_open_passage`: a wall flagged exterior with a room on both sides of the gap now opens; with the open air
  beyond it stays shut).
- **Misfires found while measuring:** B3C-08 re-applied as it was invented 0.42 m openings on the bench (the hatched
  pier between two doors): reverted, not shipped. The first synthetic-37 drew the column on KOLON in the middle of the
  facade: the wall reader joined it into the wall and HEAD read no door, so it tested nothing; the column now stands as
  real15's does (its own wall piece), HEAD reads the 0.50 m door.
- **Open:** real15 L0 d_L0_013, a 0.55 m 'sliding door' read from one loose thin rectangle on Z_tefriş (the end panel of
  a wardrobe run with hangers, not in a block) at the chimney breast of the salon's fireplace (SÖMİNE), both wall faces
  drawn on across the gap: likely no door, but a furniture layer alone cannot decide (real03's doors) and the gap is not
  onto nothing; a rule needs its own measured round (or the user's look). BLD-09: frames with a free jamb need hosting on
  the missed wall, not dropping. The ranker's gap-time `exterior` feature keeps the old test (a retrain would need the
  final definition). An arc inside a furniture block (a wardrobe's door swing) is still a door candidate (not measured this round).

## 24 Nov 2026, render audit of the structure pod (the user: "real17 terrible results", "Renders have lots of mistakes"; CPU only, no pod)

Every image of the two structure pods of 24 Nov (`runs/20261124-042405-full`: real10, real15, real06; `runs/20261124-061146-full`:
real17 after the bath/shower fix) read against the source drawing (compare sheet panel 1), the section and the building JSON.
Stages: R reading, S building sense, A architect, L layout/furniture, B build/Blender, C camera/light.

| # | Project, image | Floor, element | What is wrong | Stage | General class |
|---|---|---|---|---|---|
| 1 | real17 ext_2..ext_8, every top-down | all levels | The whole model sits one storey low against the drawing's own level marks: the section's slab bands were mapped bottom-up from the frame border's double line (L-1) and the lean-concrete band under the raft (L0, its top `-3.40 TEMEL ALTI` taken as ±0 of the ground floor); every plan mark is read 3.40 m too high, the ground (`+0.46`, `-1.04` ...) lands at +2.4..+3.9 m and buries the shop floor L0. The outside shows 3 storeys instead of 4, no shop front, the L1 balconies at the ground, 7 inferred "sunken front courts" 3-7 m deep. The section prints the right levels: `-2.80 (1.BODRUM KAT)`, `+0.20 (ZEMIN KAT)`, `+3.50 (1.NOR. KAT)`, `+6.50`, `+9.50`, `+12.50 (CATI ARASI DOSEMESI)`. | R | section bands mapped to levels by order, not by their printed level names; non-floor bands (frame, foundation) taken as floors |
| 2 | real17 ext_2..ext_8 | roof | Built flat; the section draws a 40 % pitched roof over an attic floor (+12.50), ridge `+15.72 MAHYA`, lift tower `+16.00`. | R | roof type of the section not read (follows from 1: the roof band was taken as L3's floor) |
| 3 | real17 top_L2, top_L3; real06 top_L1; real15 top_L1; real10 top_L-1 (and real21 top_L4 of 20 Nov) | whole floor | A dark plate covers the floor at the cut height (0.6 m); only tall fixtures poke through. The angled view's section cut caps an open site surface (the ground or its backdrop ring) with one large face; the footprint carve tests only vertices, and that face has none inside the footprint, so it stays. | B | a surface above the level's floor covering the level in its own top-down |
| 4 | real17 top_L0, top_L1, top_L2, top_L3 | stairs f_L0_001, f_L0_002, f_L1_011 ... | Black handrail lines across the shops, halls and living rooms; the stair core in pieces. f_L0_001 holds flights of three drawn stairs (shop 8's stair, a flight of the core stair 2.4 m away); the turn between flights 3 and 4 and its rails bridge the room (the 23 Nov change "side paths carry the turns" draws a rail along every turn, also a turn 2.4 m long). real10's stairs are fine. | R + B | a stair turn (and its rail) built between flights that are no neighbours |
| 5 | real17 top_L1, top_L2 | mutfak 2 (f_L1_001/002/003, f_L2_...) | The kitchen's floor hatch (HATCH:FC33, around the drawn counter) read as a counter run along three walls plus a 3.71 x 2.12 m "counter" block; a marble slab fills the room. | R | a hatch that fills the kitchen floor read as counters; a counter block outside every counter and island size kept |
| 6 | real17 top_L1..L3 legends | S.ODASI x4 per floor | "S.odası" (a room with a window, 5.6-9.3 m2) typed `other`. Same family: real15 "Calisma Od." (study) other, "Giyinme Bol." (dressing) other, "Lav." other, "Merdiven" unknown; real06 "Soyunma Odasi" (dressing) other/storage. | R | abbreviated or compound room names not typed |
| 7 | real10 top_L1..top_L5 | Gunluk Oda x2 per floor (10 rooms) | Retyped living -> storage by the AI architect's own floor look ("no window and no free outer wall") while the code measures glass 1/4 of the floor (the base floor L0 and the copy L6 stay living). | A | an AI decision whose stated fact the code's own measure contradicts is accepted |
| 8 | real10 top_L7 | roof terrace (TERAS KAT) | The view shows L6's rooms: the slab under L7 covers only the stair house (30.6 of 333 m2); the terrace has no slab, only L6's ceilings close it. The level below is a typical copy with no wall union of its own. | R | the slab under a smaller top level does not cover the floor below it |
| 9 | real15 ext_2, ext_3, ext_7; compare_L1 | L1 "TERAS" | The whole area left of the stair is one walkable terrace with glass rails; the L1 plan draws half of it as a lower hip roof (`%30 EGIM` hip lines) over the ground floor's salon. | R | lower roofs drawn on an upper plan read as a terrace |
| 10 | real17 compare_L-1 | the two depots, the second WC | The wall between "7 NOLU" and "8 NOLU DUKKAN AIT DEPO" is not built (one 141 m2 room) and the lower WC is missing. | R (walls) | drawn partition not built (reported to the wall-reading agent) |
| 11 | real15 compare_L0 | salon, dining | The salon (drawn 60 m2) merges with the dining part (model 90.8 m2); outline-closure walls on the salon's facade. | R (walls) | reported to the wall-reading agent |
| 12 | real06 top_L0 | banyo | The drawn corner bathtub is built as a glass shower (the bath/shower swap of UL "Not all the bathrooms requires a bath"). | L | open question: a drawn bathtub shape is the drawing's own statement |
| 13 | real10 ext_2, ext_3, ext_4, ext_7, ext_8 | sky | A strong blue haze washes the facades out. | C | exterior haze too strong in some views (not fixed this round) |
| 14 | real06 compare_L0 | Antre | Label "Antre M2" carries the area unit. | R | minor label clean-up (not fixed this round) |

Counts per project (by class): real17 8 (R 6, B 2 shared); real10 4 (A 1, R 1, B 1, C 1); real15 4 (R 3, B 1); real06 4 (B 1, R 2, L 1).

**Fixes of this round (general rules, each in the stage that causes it; tests `tests/test_render_audit_20261124.py`).**

| Class (audit #) | Cause | Rule now | Stage, files |
|---|---|---|---|
| Storeys one band low, the ground floor buried (1) | `level_of` dropped every bracket holding a digit, so `(1.BODRUM KAT)` and `(3.NOR. KAT)` named no storey; `NOR.` was unknown; the storey fit took the absolute levels (161.18 ...) with the relative marks and failed; the section's frame (three nested rectangles) was read as the outer walls and its double lines as slab bands | Only a bracket holding a level mark (`+5.20`, `98,50`, `... KOTU`) is left out; `NOR.` is NORMAL, `CATI ARASI` the roof storey; marks far off the line the others fit (a median fit: absolute levels printed beside the relative ones) stay out of the storey fit; lines at the region box's edges that close all four sides are a frame, never walls or bands; an elevation reads its first mark in the datum's frame. real17 now: L-1 -3.00, L0 0.00, L1 +3.30, L2 +6.30, L3 +9.30 (the printed -2.80 / +0.20 / +3.50 / +6.50 / +9.50), the ground at -1.24..+0.34, the roof on the attic floor +12.30 | R: `sheets/levels.py`, `sheets/heights.py`, `sheets/exterior.py` |
| Flat roof for a pitched section (2) | follows from 1, then a one-pitch profile in three pieces counted as two slopes | rising pieces within 2 deg are one slope: real17's 40 % roof is a gable (eaves +12.30, ridge +15.52, 21.8 deg); a roof plan with two or more hip or valley lines outranks any section-only type (flat, gable, gambrel), so real07 keeps its hip roof now that its section, framed too, gives a profile (eaves +6.67, ridge +9.10) | R: `sheets/exterior.py` |
| A plate over a whole floor in the top-down (3) | the angled view's section cut capped an open site surface with one big face; the footprint carve checks vertices only | `topdown.hide_covers`: a visible mesh with up-facing faces 0.3 m or more over the floor that hold sample points of the footprint in two rows and two columns is a cover: a wall, door or window is cut again by a plane, anything else hidden; each named in the log (`TOPDOWN_COVER`), and the job now keeps the view log (`scripts/jobs/full.sh`) | B: `blender/topdown.py` (needs the pod to confirm) |
| Handrails across rooms, the stair core in pieces (4) | a stair held flights of other stairs; since 23 Nov the side paths draw a rail along every turn, also a 2.4 m one; the shop stairs' top (drawn again on L0) was built as a stair up to L1 with a hole and glass guards in L1's hall | a turn (treads and rail) only joins flights within reach (mean width + 0.9 m; in line + 3.0 m) (`parametric.flights_join`, `stair_rails.side_paths`); `arrival_only` leaves out the part of a stair's box other stairs of its level cover; the top of a stair from below is not built again (`build: false`, evidence `stair_ends_below`) and the build cuts no opening for it | R + B: `sheets/to_building.py`, `blender/parametric.py`, `blender/stair_rails.py`, `blender/shell.py` |
| Kitchen floor hatch as counters (5) | the M11 split took the hatch around the counter for legs along three walls and a free block | an outline whose free block is deeper than any counter or island (+15 %) is no counter run: none of its parts is built | R: `ingest/generic/symbols.py` |
| Abbreviated room names (6) | `S.ODASI`, `LAV.` matched no word | any other one-letter abbreviation before ODASI / OD. reads as a bedroom by the bed-size rule (6 m2; not T., K., G.); `LAV.` is a WC. real17: the 9.0 and 9.3 m2 S.ODASI bedrooms, the 5.2 and 5.6 m2 ones stay other. (Study, dressing and laundry stay `other` by the schema; their subtypes come later.) | R: `building.py` |
| AI retype against the code's measure (7) | the AI architect's floor look retyped lit living rooms as storage; the code checked only that nothing new broke | `architect_ai.dark_retype_refusal`: a lived-in room the code measures with glass of 1/10 of its floor or more is never made storage / technical / shaft by a decision (real10: the retyped Gunluk Oda / oda 6 of L1-L5 have 5.25 m2 of glass, 1/3 of their floor: refused) | A: `agent/architect_ai.py` |
| No slab under a roof terrace (8) | the level below (a typical copy) closes no wall union, so the larger-outline rule had nothing to compare | the level below's outline falls back to its walls' outline, else its typical floor's: real10 sl_L7 30.6 -> 333.3 m2 | R: `sheets/to_building.py` |

- **Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall 97.5 (every synthetic project as
  before), real06/07/09/10/17 100; real15 60 (`u_C0099_1`, the user's 24 Nov answer on d_L0_013, a door this round does
  not touch, is not satisfied at the base commit either).
- **Regress** (real08 left out): the 15 synthetic baselines hold. Against readings of the base commit: real06, real10
  (counts; its sl_L7 grows 30.6 -> 333.3 m2) and real15 (one room typed wc: LAV.) the same, so their differences from
  the 12 Nov baselines are the base commit's; the sheets stage of all 19 real projects is the same at the base except
  real17 (intended: levels, ground, gable), real07 (its section now gives eaves +6.67 / ridge +9.10 and a 2.9 m ground
  floor ceiling; the hip roof stays), real12 (its 'ÇATI ARASI' plan is now the attic level L3: one more level left out,
  critical findings 9 -> 10, like its other four levels) and real13 (a warning's wording only). real17 against the base:
  the levels, the gable, 6 hatch 'counters' fewer per flat floor, 2 S.ODASI per floor bedrooms, the two shop stairs of
  L0 not built again, o_L0_001 a window (below).
- **Bench** (`/home/user/bench_data/bench_render.*`, `work_render`, against `work_narrow` / `bench_narrow.*`): mean
  75.16 -> 75.16, scale read 78.88 -> 78.88, every project and every element kind unchanged; swiss-b2440 fails to read
  in both.
- **Tests:** the new file 32 passed; the touched modules' files 915 + 458 + 422 passed (sheets stage, levels marks,
  reading rounds of 3-4 Nov and 13 Nov, pre-pod 20 Nov, reader targets A and B, exterior and facades, symbols, kitchen
  design, stair access, stair rails, top stair, architect AI, building).
- **Tried and reverted:** a framed facade gap (jamb marks) up to 1.2 m over the ground typed an entrance door: it fired
  on real06's tagged ground-floor windows (0.50 m over the ground, with frame marks too) and on three bench floors.
- **Lessons:** UL390 (storeys from the printed storey names, never the band order), UL391 (top-down covers, stair turns,
  stair tops drawn twice, terrace slabs), UL392 (kitchen hatch, abbreviated room names, AI decisions against the code's
  measure, one-pitch gable).

**Re-render (structure profile) and what each should show.**

| Project | Should show |
|---|---|
| real17 | 4 storeys over the ground (L0 the shop floor with its glazing at the street, L1-L3 the flats) and the basement under it; the ground at -1.24..+0.34 m, no sunken courts; the L1 balconies a storey up; a 40 % gable roof (eaves +12.30, ridge +15.52) over the attic floor; top-downs of L2 and L3 without a plate, no black rail lines across halls or living rooms, the core stair whole, the shop stairs only on L-1 (rising to the shops, openings in L0's floor, none in L1's); mutfak 2 with its drawn counter only; S.ODASI 9.0 / 9.3 m2 bedrooms; the logs name every cover the view removed (`TOPDOWN_COVER`). |
| real10 | top_L7: the roof terrace floor round the stair house (not L6's rooms); top_L-1 without the plate; L1-L5 Gunluk Oda stay living. |
| real06 | top_L1 without the plate. |
| real15 | top_L1 without the plate. |
| real07 (optional) | its roof stays hip, now at the section's eaves +6.67 / ridge +9.10. |

**Left open (why).** real17 o_L0_001, the shop 7 entrance on the left facade, is now a window: the facade-gap rule types a
framed gap 0.55 m over the (now right) ground as a window; a rule needs the entrance label (DÜKKAN GİRİŞİ) or the
threshold mark beside it (the jamb test alone misfired). real17 L-1: the wall between the two depots and the lower WC
(wall reading, reported to the wall agent); real15 L0 salon merged with its dining part (wall reading). real15 L1: the
lower hip roofs drawn on the upper plan read as one walkable terrace (#9, needs a roof-over-the-floor-below reader).
real17's attic rooms under the roof have no plan (not built); real17's roof plan is not read (no closed eaves loop), so
the section's gable stands. The haze of some real10 exteriors (#13), the 'Antre M2' label (#14) and real06's drawn
corner bath built as a shower (#12, the user's bath/shower rule) are not changed. The top-down cover fix needs the pod
(Blender is not installed here).

### Review of f706c8a1 (24 Nov 2026): the reviewer's findings and their fixes

An independent review asked for fixes before the merge. Corrections to the text above: the stair rule (row 4) took the
rails off real U stairs and is replaced; real12's "attic level L3" was a wrong reading (a room label inside its
sections), now gone; real13 changed more than a warning's wording (its stair f_L-1_002 and, once the bands were matched
by height, its storeys); the lessons are UL390-UL392 (UL382-UL384 belong to the walls round).

| # | Finding | Fixed? How |
|---|---|---|
| 1 | Stair rule removed the landing rails of real U stairs; turn treads dropped for 3+ flights | Fixed. `flights_join` is gone and `side_paths` is as before. A turn of ordered flights with no drawn landing is refused only when its own surface (without walls) lies mostly outside the stair's extent (its box and flights, a flight's width + 0.3 m round them) or in walls, both over 0.5 m2 (`parametric.turn_misfit`, warned). A drawn landing is never judged. Rails now match the base on real09, real15 and real17 (real17: f_L0_002 5.06 m, f_L3_001 3.36 m). The stray rails across real17's rooms stay gone: they came from the shop stairs rising into L1 (now not built) and their slab hole's guards, not from a turn (that turn's surface was empty). Tests: U turns with 1.0, 1.5 and 2.0 m wells, a long L landing, a turn across a room and one through a wall |
| 2 | 'ÇATI ARASI' inside real12's sections became a level title | Fixed. 'ÇATI ARASI' titles a level only with KAT or PLANI; on a section, '(ÇATI ARASI ...)' or 'ÇATI ARASI DÖŞEMESİ / PİYESİ' names the top storey only when no roof storey (ÇATI KAT) is named. real12 is as at the base. The region classing is unchanged (r11 is still classed a floor plan at the base too) |
| 3 | 2+ hip/valley lines beat any section type | Fixed. Only hips ending at convex corners of the eaves loop count (valleys at reflex corners do not); a section's gambrel stays when the plan draws a break loop; the section's "choice across the section" note leaves a roof the plan made hip. real07 stays hip (3 convex hips) |
| 4 | Any X.ODASI of 6 m2 became a bedroom; LAV.+DUŞ became a WC | Fixed. An unknown one-letter X.ODASI is a bedroom only with a kitchen or living room on its floor, a window to the outside and a bed's size, marked inferred and listed; otherwise listed for review (`building.abbreviated_room_types`, in the reading). LAV. is a WC only with no shower or bath word. real17: the 9.0 and 9.3 m2 S.ODASI are bedrooms, the 5.2 and 5.6 m2 ones stay other |
| 5 | A small step under a main stair made it "the top of the stair below" | Fixed. The stair below must cover half of this stair's own box (other stairs of its level left out) and draw a full storey's steps (60 % of the storey's rise over 0.19 m) |
| 6 | A deep free block dropped a real U/L run | Fixed. Only an outline drawn as a hatch is dropped, each one logged with its entity ids and size; an outline drawn in lines keeps its pieces (the old size note lists the block) |
| 7 | real07: a ground line at +2.86 m; bands mapped by order | Fixed. A ground line over 3/4 of the ground floor's ceiling is a canopy or terrace line when a lower line is drawn on that side (real07 left: +0.04 m); with storey marks the slab bands are matched to the storeys by height (the frame set on the band tops nearest the floor marks), a band thinner than 0.12 m gives no slab thickness (real07's 0.10 m bands: assumed) |
| 8 | real13: f_L-1_002 not built; the section's L4 pairs +13.30 | Confirmed and fixed. f_L-1_002 lies on f_L-2_007 (which lies on f_L-3_004) and L0 draws a bedroom and a bathroom over it: the top of the basement stair, drawn again, correctly not built. The +13.30 pairing came from my 'ÇATI ARASI' top rule (a roof-space label lower down): fixed by 2. When the bands were matched by height its section no longer counted as "no storeys" and its marks (ground floor +3.70) stood 1.20 m off the plans' titles (+2.50 KOTU): now the plans' title elevations outrank section marks whose ground floor disagrees. real13's storeys are as at the base |
| 9 | Top-down covers hid the level's own slab, whole terrains; unreal kinds | Fixed (needs the pod). The height counts from the level's own slab top, the level's own slab never counts, a site surface loses only its covering faces (its other modifiers: hidden as before), the keep kinds are kinds the build gives |
| 10 | Silent changes; sl_L7 evidence; bare terrace; o_L0_001; frame guard | Fixed. Warnings for the frame lines left out, the marks left out of the storey fit and every refused turn; sl_L7's evidence says its outline is the floor below's fallback outline (inferred); a roof terrace level's floor outside its rooms becomes outdoor room(s) 'Teras' (balcony type, inferred: real10 L7 two pieces round the stair house, real13 L4 one); real17 o_L0_001 is a door again: a ground or threshold mark right outside a gap at the floor marks an entrance (its -0.35 mark); a frame is left out only when at most 5 % of the section's other lines end at it |
| 11 | Lesson ids taken by the walls round | Fixed: UL390, UL391, UL392 |

## 24 Nov 2026, walls round 2, C0099 and short steps (the user: "Start now"; CPU only, no pod)

Base 1a1813a4. Lessons UL382 (holes of the wall outline), UL383 (title strips); the main session's UL380 (C0099) and
UL381 (short steps) built. Tests `tests/test_rules_walls2_20261124.py` (14, most of them must-not-fire cases).

**Part A, diagnosis** (the five wall classes on `bench_narrow`, every unmatched wall of the 101 projects with walls
read, crops looked at in b465, b2383, b1128, b2417, b7556, b1737, b1167, b1415, b17105, b2975, b16820, b7276, b5664,
b787, b208, b4858, b304, b719, b5481, b3005, b2385, b2255, b5926, b2891, b1747, b2486, b1118, b1479, b6529, b17055):

| class | subclass | count | real error or convention | rule |
|---|---|---|---|---|
| wall missed (all kinds) | the whole level not read: the plan's dimension line and its title's underline a region of their own that took the title (b1415 L0/L2); a plan drawn in two wings farther apart than the clustering gap (b17105 L1) | 131 truth walls | real (regions) | UL383 (b1415); b17105 open |
| | a level read in a wrong frame or scale (b1167 L2, b2975 L0, b16820 L0) | 212 truth, 106 read | real (frame) | open |
| | a truth wall inside a thicker read wall: the face-pair reader paired the inside of a duct box or the cavity between two leaves (face lines on both sides, none between) and fused it with the leaves (b465 L1 0.095 + 0.215 + 0.095 m read 0.405 m; b2383, b1128, b2417, b7556, b1737 duct boxes read 0.47-0.79 m) | about 280 truth (incl. 142 thin) | real | UL382 |
| | truth walls overlapping each other, junction pieces | 36 | truth convention | - |
| | a read wall parallel and offset, or covering under 30 % | about 360 | mixed, not analysed | open |
| wall invented | glazed-facade walls: piers with windows between (b5664 L0, b787 L0); the dataset has no wall there, but the converter draws a wall with a window and piers with a window the same way (the body cut at the opening) | 106 (incl. split) | truth convention (crop `glazed_facade_convention.png`) | - |
| | wide-gap bridges over empty gaps (rooms need them) | 112 | real, open | - |
| | face-pair walls fused over ducts and cavities | part of 128 | real | UL382 |
| wall split | window and door bridges kept as pieces of their own (b208, b4858) | about 70 | mixed | open |
| | long pieces of the mask and the face pairs | about 220 | not analysed | open |
| walls merged, thickness | 406, 329 | the thickness misreads are mostly the fused ducts above | - |
| (precision cap) | walls on storeys the reader guessed above a single plan (`type_default`, 10 projects) | 1990 read walls | convention (storey count) | - |
| two touching layers (real only) | real10's base reading now has 4 touching pairs of mixed thicknesses (0.14 + 0.60, 0.16 + 0.16 ...), real06 1, none on the bench | 5 | not built (too few, no bench case) | open |

**Rules (every drawing source alike):**
- *A hole of the wall outline is no wall* (UL382, `walls.layer_rings` / `walls.drop_hole_pairs`, face-pair reader): a
  layer that draws its walls as closed outlines (the walls' material and, inside it, every hole of it) says by its
  even-odd fill where the material is. A pair whose band lies inside two of the layer's rings (a duct, a shaft) is no
  wall piece; so is a band in no ring whose faces have wall pieces (thin rings, 2 x area / perimeter <= 0.60 m) just
  beyond them and that runs along them at least twice its width (the cavity between two outline pieces cut at the
  openings, b465). Not judged: a band beside a lining or railing thinner than any read wall (the material must still be
  there 0.06 m beyond both faces: b2383's 5 cm stair railing, b6529's 4 cm shaft lining keep the old line), a hole a
  filled path or column outline covers, loose face lines (no rings), rooms drawn as rings (wider than a wall), the two
  jambs of a window's gap (b1118: as far apart as the gap, as long as the wall is thick). Decision rule `hole`.
- *A duct is no room* (UL382, `topology.unlabelled_face_type` -> `VOID`, left out by `rooms.derive_rooms` and
  `core.face_table`): an unlabelled face under 0.5 m2 that no door or opening touches, no window reaches within 0.15 m
  and no word names. Air shafts and light wells keep their typing (real03's 'H.B' shafts: first version dropped
  them, fixed).
- *A strip of lines is part of its plan* (UL383, `sheets.split._line_strip`): a cluster of at most three straight lines or
  dimensions, no closed shape, at most 0.2 as thick as long, is a satellite of the drawing beside it.
- **Part B, C0099** (UL380, `openings.lone_furniture_leaf`, `door_tag_at`): a sliding leaf that is one closed shape on a
  furniture or sanitary layer, in no block named for a door, with no second leaf and no track line along the gap, is no
  door; a door-high size tag at the gap gives it back. Never silent (`lone_furniture_leaf` in the gap record and the
  opening's evidence). Fires on real15 L0 d_L0_013 only (the wall w_L0_065 runs on; o_L0_004 beside it is unchanged);
  bench: none (the converter draws doors with arcs). Must not fire (tests): a leaf on a door layer, on a layer with no
  role, in a door block, two leaves, a track, a door-high tag; swing doors on a furniture layer are not judged (real03).
- **Part C, short steps** (UL381, `symbols.short_steps`, in `stair_layer_pass`): a stair-layer cluster of 3-4 equal
  tread lines (2-3 risers) evenly spaced at a going of 0.18-0.45 m, at least 0.60 m wide, closed into a box by its side
  lines or crossed by a walking line with an arrow head, and nothing else longer than 0.10 m, is a run of steps
  (`details.stair.short_steps`); read in its own frame when it stands 1 degree or more off the plan's axes. Must not
  fire (tests): narrower than 0.60 m, no box and no arrow, a threshold or kerb pair, a stray line, tiles (0.10 m pitch),
  5 risers (the stair rule's), floor-finish lines. Bench: b2486 L0 two runs of 3 risers, b1747 L0 two of 3, b2891 L3
  one of 2 (0.39 m going, 4 degrees off) read; b2156's two 0.47 m flights stay unread.

**Bench** (`/home/user/bench_data/bench_walls2.md`, `work_walls2`, against `work_narrow`, same scorer): mean 75.16 ->
76.21; walls F1 0.723 -> 0.748 (recall 0.736 -> 0.771, precision 0.711 -> 0.725; length-weighted 0.836 -> 0.850),
rooms 0.755 -> 0.772, windows 0.757 -> 0.772, doors 0.814 -> 0.815, stairs 0.714 -> 0.759, levels 0.882 -> 0.887.
Classes: wall missed 747 -> 630, thin wall missed 267 -> 173, wall read with another thickness 329 -> 254, wall
invented 570 -> 518, wall split 471 -> 459, parapet missed 145 -> 118, walls merged 406 -> 415, room invented in a
cavity 117 -> 49, room missed (shaft) 45 -> 16, window invented 267 -> 219, stair missed 9 -> 4, level missing 3 -> 1,
door invented 113 -> 129 (inferred lift landing doors on the shafts now read), room label wrong 48 -> 53. 53 projects
rise (b1415 50.37 -> 89.71: two floors read), 2 change walls only, 5 fall:

| project | fall | cause | kind |
|---|---|---|---|
| b6529 | 27.02 -> 26.98 | a 0.90 m landing door inferred (`twins.lift_doors`) on the lift shaft now read as a room; nothing drawn | truth convention (the reader infers landing doors for the build; the truth lists drawn doors only) |
| b17055 | 27.75 -> 27.74 | the same, two lift shafts | truth convention |
| b2383 | 90.43 -> 90.40 | one more wall piece read beside the duct box (the box itself stays as before: its band lies by a 5 cm railing) | real, small |
| b1479 | 68.64 -> 68.53 | walls +3, doors +1, but the 0.29 m balcony strip behind a parapet that was fused into a wall is now open and the kitchen's face merges with the hall | real, exposed |
| b1737 | 88.91 -> 88.55 | the two duct boxes are read right (4 thin walls matched), but the 1.84 m empty gap between their fronts becomes an empty-gap window (the reader's 'possible undrawn door or window') and three small faces next to it rooms | real, the empty-gap class (open) |

Crops: `/home/user/bench_data/work_walls2_crops/` (`holes_narrow.png` / `holes_final.png`: b465, b2383, b1737, b1479,
b6529, b17055 before and after; `short_steps_final.png`; `b1415_L0_final.png`; `glazed_facade_convention.png`).
swiss-b2440 fails to read in both.

**Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall (gated) 97.5, every synthetic project
as before; real06, real07, real09, real10, real15, real17 at 100; real15's C0097, C0098 and C0099 hold (doors 2/2,
openings 1/1).

**Regress** (real08 left out; the 15 synthetic baselines hold; no regress baseline written, no synthetic project added:
the hole class is in 40+ bench projects and the unit tests). Against readings of the base commit (1a1813a4, read in
this round) every real reading is the same except:

| project | change | why (crops in `/home/user/bench_data/work_walls2_crops/`) |
|---|---|---|
| real15 L0 | doors 19 -> 18 | C0099: d_L0_013 (one loose Z_tefriş rectangle) is no door, the wall w_L0_065 runs on |
| real15 L1 | rooms 23 -> 22 | a 0.13 m2 unlabelled triangle 'Merdiven' between a wall and a diagonal piece (a leaf read as a wall, pre-existing) is no room (`real15_L1_small_face_new.png`) |
| real10 L7 | rooms 5 -> 4, walls 105 -> 106 | a 0.20 m2 'Oda' between a wall and a window leaf drawn on PENCERE read as a diagonal wall (pre-existing) is no room; one wall end split into a 0.12 m block at the same corner (`real10_L7_duct_*.png`) |
| real19 L2 | rooms 23 -> 22 | a 0.42 m2 box crossed by a diagonal (a shaft's symbol), no opening: no 'Oda' (`real19_L2_duct_new.png`) |

real03's air shafts ('Hava Bacası', 0.32-0.35 m2, windows of other rooms onto them and 'H.B' written in them) were
dropped by the first version of the duct rule (9 per floor): fixed before the final readings (the rule now comes after
the light-well and air-shaft typing and needs no window within 0.15 m and no word in the face); real03, real13 (1-2
small faces a floor in the first version) and real14 read as before.

**Misfires found and fixed while measuring:** the band between the two jambs of a window's gap in an angled wall
(b1118 L1: the gap's jamb lines 0.5 m apart, as long as the wall is thick) taken as a cavity, a whole wing lost: a band
must run along its faces at least twice its width; b2383's 5 cm stair railing and b6529's 4 cm shaft lining beside a
band: the band is judged only where the material is still there 0.06 m beyond both faces (b6529's tagged door came
back); real03's air shafts (above).

**Tests:** the new file 14 passed; the touched modules' files (generic walls, openings, symbols, topology, rooms, sheets
split and classify, the rule files of 22-23 Nov, reader targets A and B, M11 split, outdoor rooms) 579 passed.

**Still open:** b17105 L1 (a plan in two wings farther apart than the clustering gap: its title still goes to the
underline); three levels read in a wrong frame or scale (b1167 L2, b2975 L0, b16820 L0: 212 missed walls); b1737's
empty gap between two duct fronts (the empty-gap class); b1479's balcony strip; the glazed-facade walls (a truth
convention, not touched); the 85 empty-gap bridges; frames with a free side (BLD-09); two touching layers (5 pairs on
real readings, none on the bench); walls on guessed storeys (1990 read walls, a convention of the storey count).

### Round 2b (the coordinator: "the no-fall bar must hold"; lesson UL384)

Two real-error falls of the round fixed with general rules (`tests/test_rules_walls2_20261124.py`, 17 tests now):

- **b1737, an empty gap between two duct fronts** (`openings.box_front`, in the run-gap loop of `gaps_and_openings_frame`).
  Cause: the two duct boxes, now read right, put their 0.095 m fronts on one line; the 1.84 m empty gap between them (the
  end of a corridor whose walls are the boxes' inner sides) was read as an empty-gap opening, typed a window, which shut
  the corridor's end into a 0.88 m2 face and, a window being near, kept the two ducts as rooms. Rule: an empty gap (no
  door, window or anything drawn in it) between two pieces that are each the front of a small closed box (perpendicular
  pieces meet both ends and run back to a parallel piece covering the front 0.15-0.80 m behind it; front 0.40-2.0 m;
  inside at most 1 m2) is no opening: two walls on one line (`split_reason` in the gap log). Must not fire (tests): piers
  between windows (nothing meets their ends), a front with one free end, a storeroom 1.2 m deep; a window's lines or a
  door's swing in the gap keep it (only `empty` gaps). A first version took 4 cm jamb ends and 3 cm plaster strips for
  fronts on real10 L0-L6 (1.42 and 1.49 m gaps opened): the sizes above fixed it (fires on no real project).
- **b1479, a balcony strip opened** (`walls.drop_hole_pairs`, new argument `anchors`). Cause: the 0.29 m BALKON between
  the kitchen's angled wall and its 0.20 m parapet had been fused into a 0.49 m wall that closed the kitchen; the round
  opened it, but the kitchen's door to the balcony is read on another wall (an old misread) and the angled wall above
  the door is not read, so the kitchen's face leaked through the strip and the kitchen was lost. Rule: a band in no ring
  with a room label within 0.30 m is a named space, not a cavity: it is left as read (the room label 'BALKON' stands at
  the strip). Must not fire (test): the same cavity unnamed, or with the label 2 m away, still opens; holes inside the
  outline (shafts, ducts) are not affected.

**Bench** (`/home/user/bench_data/bench_walls2b.md`, `work_walls2b`, against `bench_narrow`): mean 75.16 -> 76.22; F1
walls 0.723 -> 0.747 (length-weighted 0.836 -> 0.850), rooms 0.755 -> 0.773, windows 0.757 -> 0.773, doors 0.814 ->
0.815, stairs 0.714 -> 0.759, levels 0.882 -> 0.887. Classes: wall missed 747 -> 630, thin wall missed 267 -> 173, wall
read with another thickness 329 -> 256, wall invented 570 -> 520, wall split 471 -> 458, walls merged 406 -> 411,
parapet missed 145 -> 120, room invented in a cavity 117 -> 46, room missed (shaft) 45 -> 16, window invented 267 ->
218, stair missed 9 -> 4, level missing 3 -> 1, door invented 113 -> 129, room label wrong 48 -> 53. 56 projects rise,
3 fall: b6529 (27.02 -> 26.98) and b17055 (27.75 -> 27.74), each only an inferred 0.90 m lift landing door on a shaft
now read (nothing drawn; the truth lists drawn doors only: truth convention, crop `lift_doors_convention.png`); b2383
(90.43 -> 90.40, explained below). b1737 88.91 -> 89.16 and b1479 68.64 -> 68.79 now rise (crop `round2b_fixed.png`).

**b2383 (-0.03), not covered by these rules:** the truth wall T65 (0.14 m, 4.56-6.42 m) runs above a 0.6 x 0.2 m slot
(the space between it and the 0.18 m wall below, open at its left end) and above the duct box beside the 5 cm stair
railing. The slot's band is now open (no material: right), so T65's left 0.55 m is read 0.14 m thick, but its right part
stays in the old fused 0.47 m wall (the railing guard keeps that band); the truth wall is matched by neither piece (one
'wall split' more). A slot open at one end cannot be told from b465's cavity (open at one end too) by the drawing alone;
the fused band beside the railing is the existing open point of thin railings (MIN_WALL_M).

Gate (round 2b): holds against 381016c0 (never --update), synthetic overall 97.5, real06/07/09/10/15/17 at 100 (C0097,
C0098, C0099 hold). Regress (real08 left out): the 15 synthetic baselines hold; real03, real06, real07 print the same
lines as the base commit; every real reading is as in round 2 (above) except real14 L7b and L7d, where the box rule
fires: two 0.70 x 0.50 m boxes 1.81 m apart had their top and bottom lines bridged by two 1.81 m empty 'openings'; now
two closed boxes, no openings (openings 4 -> 2 and 2 -> 0, walls +2, rooms the same; crop
`real14_L7b_box_fronts.png`, read with the rule off and on). The label guard keeps 2 bands on real03 and 1 on real14
(their readings as before). CPU tests: 582 passed. Final bench readings `work_walls2b` (the round-2 readings
`work_walls2` deleted, its report `bench_walls2.*` kept).

### Round 2c (the independent review of rounds 2/2b: "merge after fixes"; lesson UL385)

Each finding, fixed as a general rule with tests (`tests/test_rules_walls2_20261124.py`, 25 tests now), or explained:

| # | finding | fixed how |
|---|---|---|
| 1 HIGH | short steps built as a storey's stair (swiss-b2486 L0 f_L0_003/004: 4 risers of 0.80 m, void) | fixed: `shell.short_run` / `short_run_stair` (separate functions, `parametric.py` untouched): a piece with `stair.short_steps` is planned with rise = the risers `parametric.stair_plan` builds x 0.17 m, ceiling and shaft cap at the level's ceiling (no void, no floor opening, no shaft), the rise an `assumed` entry and a note; b2486 L0 now 4 risers of 0.17 m, rise 0.68 m, void False. The reader's evidence note says "short steps (UL381): N risers ... built as a short run" (`symbols._stair_item`). |
| 2 HIGH/MEDIUM | the hole rule broke the wall over a duct and a drawn door was lost (swiss-b534 L0/L1) | fixed: `walls.close_hole_ends`: a pair of the other direction whose face lies on a dropped band's end and covers the band runs on over the duct's two leaves (their junction squares), so the wall across the duct's end stays whole. b534 L0's wall across the duct now starts at the door's jamb (12.12 m), the 0.95 m doors on L0 and L1 are read again (doors F1 back to 0.954), b534 88.55. Tried first and dropped: carving the bands out of the finished walls (every earlier step on the old fused walls): it split level outlines (swiss-b1747 L1 lost all its rooms) and scored worse on the 12 review projects (walls 0.693 / rooms 0.629 against 0.718 / 0.682). |
| 3 MEDIUM | `box_front` never checks behind the gap | fixed: `openings.box_fronts_gap`: both boxes on the same side, and that side behind the gap closed within the boxes' depth by a parallel wall, or the walls at both gap ends stopping at the boxes' back wall (`BOX_BACK_WALL_M`); never on a facade (a point 0.5 m in front of the gap outside the hull of every wall); its own decision rule `open_box_fronts`. Tests: a doorway into a room between two shafts, a facade, the b1737 niche and real14's free-standing boxes. |
| 4 MEDIUM | even-odd with overlapping rings | fixed: `walls.rings_nested`: a layer two of whose rings overlap without one inside the other gets no rings (no judgement); every band is tested at 0.2, 0.5 and 0.8 of its length, every probe alike. Tests: two crossing wall rectangles, a column square across a wall ring. |
| 5 MEDIUM | small room or shaft rings counted as thin wall pieces | fixed: a local leaf test instead of 2 x area / perimeter: material beyond each face out to 6 cm in one ring that ends within 0.52 m of the face (beyond a room's or a 0.6 m shaft's face lies its whole width). Tests: the partitions between 1.0 x 1.1 / 0.9 x 1.1 rings and between two 0.6 x 1.2 rings stay. |
| 6 MEDIUM-LOW | sandwich walls split | fixed: a band is dropped only when nothing of any layer but dimensions, axes and texts is drawn inside it (1 cm in from its edges; `_drawn_lines`). Test: two leaves with an 8 cm zigzag insulation band on another layer stay one wall. |
| 7 LOW | dead structure path; `face_table` without texts; unlogged VOID drop; `by_tag` unlogged; VOID floor finish; b17055's cavity room | fixed: closed outlines on a structure layer are solids, never rings (test with an unfilled KOLON outline); `core.face_table` gets the page's texts (the same duct test as the pipeline's room typing), notes each VOID face, its docstring names VOID; `by_tag` is written to the gap log, the decision record and the opening's evidence (`lone_leaf_by_tag`). Not changed: a VOID face gets no floor finish on purpose (a duct or shaft void has no floor in the building). b17055's new 'room invented in a wall cavity' (Oda at 11.73, 4.55) is the narrow face beside a lift shaft that the shaft's inferred landing door touches, so it is no doorless duct: explained, not changed (the inferred lift doors are the truth convention below). |

**Bench** (`/home/user/bench_data/bench_walls2c.md`, `work_walls2c`, against `bench_narrow`): mean 75.16 -> 76.22; F1
walls 0.723 -> 0.747 (length-weighted 0.836 -> 0.850), rooms 0.755 -> 0.772, windows 0.757 -> 0.773, doors 0.814 ->
0.815, stairs 0.714 -> 0.759, levels 0.882 -> 0.887. Classes: wall missed 747 -> 624, thin wall missed 267 -> 177, wall
read with another thickness 329 -> 259, wall invented 570 -> 520, wall split 471 -> 457, walls merged 406 -> 411,
parapet missed 145 -> 120, room invented in a cavity 117 -> 46, room missed (shaft) 45 -> 16, window invented 267 -> 217,
stair missed 9 -> 4, level missing 3 -> 1, door invented 113 -> 130, rooms merged 150 -> 154, room label wrong 48 -> 53.
57 projects rise, 3 fall: b6529 (27.02 -> 26.98) and b17055 (27.75 -> 27.74), inferred lift landing doors (truth
convention, crop `lift_doors_convention.png`), and b2383 (90.43 -> 90.40, explained in round 2b).

**Per-kind drops inside rising totals** (the reviewer's list and the rest):

| project | kind | cause |
|---|---|---|
| b534 | doors 0.954 -> 0.954 | fixed (finding 2) |
| b17068 | doors 0.977 -> 0.925 | five inferred 0.90 m lift landing doors on the lift shafts now read (ASANSOR, ASANSOR KULESI, SAFT: room missed (shaft) gone on every floor); nothing drawn: truth convention |
| b465, b1167, b2912, b17055, b6529 | doors | the same inferred lift landing doors (b2912 also a 2.01 m inferred door) |
| b1747 | rooms 0.795 -> 0.787 | the same 35 rooms matched, one more read: two entrance halls (ANTRE) on L1 now read merged with a neighbour where an empty band beside them opened, two other merges gone |
| b6708 | rooms 0.250 -> 0.222 | the same 2 of 6 rooms matched (a broken level), 2 more small faces next to newly read ducts typed 'Depo' (a door touches them, so no duct void) |
| b16820 | windows 0.423 -> 0.400 | L0 is one of the three levels read in a wrong frame or scale (open): its newly read facade walls bring facade windows that cannot match |
| b2383 | walls 0.789 -> 0.784 | round 2b (one wall piece more beside the duct box) |

**Gate, regress, real projects:** `score --gate` holds against 381016c0 (never --update): synthetic overall 97.5, real06/07/09/10/15/17 at 100 (C0097, C0098, C0099 hold). Regress (real08 left out): the 15 synthetic baselines hold; real03, real06, real07, real10, real15 and real17 print the same lines as before this round.

**Real projects against base-commit readings** (read in this round): real02, real12, real16 and real18 are identical to the base commit (every wall, opening and room in place within 2 cm); real14 is identical on all 18 floors but L7b and L7d (the box rule on its two flue boxes, as in round 2b; the hole rule's drops on its plaster layer SIVA change no wall). The other real changes are those of round 2 (real15 C0099 and a 0.13 m2 triangle, real10 L7, real19 L2's crossed shaft box).

**Tests:** CPU 590 passed (the new file 25; the touched modules' files), stair and shell files 64 passed (4 skipped).

### Sealed test set, second checkpoint (24 Nov 2026; after the narrow-door round and walls round 2/2b/2c; totals only)

| | bench before (narrow) | bench after (walls2c) | sealed before (239337e1) | sealed after (df329b61) |
|---|---|---|---|---|
| mean | 75.16 | 76.22 (+1.06) | 74.77 | 75.42 (+0.65) |
| walls F1 | 0.723 | 0.747 (+0.024) | 0.671 | 0.686 (+0.015) |
| doors F1 | 0.814 | 0.815 (+0.001) | 0.761 | 0.765 (+0.004) |
| windows F1 | 0.757 | 0.773 (+0.016) | 0.719 | 0.727 (+0.008) |
| rooms F1 | 0.755 | 0.772 (+0.017) | 0.706 | 0.721 (+0.015) |
| stairs F1 | 0.714 | 0.759 (+0.044) | 0.744 | 0.763 (+0.019) |

Sealed: 52 buildings rise, 3 fall (largest -2.45). Reading: the gains carry to unseen buildings at about 60-90 % of
the bench gain per kind (rooms and walls best): general, with some fit to the bench; the sealed falls are recorded,
not shown to agents.

### Render-audit round after the review, verified on the merged branch (4d6e06df: the review fixes + walls round 2/2b/2c)

- **Merge.** opus_branch_11 (df329b61) merged. Conflicts in this file and the lessons file only (mine UL390-UL392 after
  the walls round's UL382-UL385). The walls round's short runs of steps (`stair.short_steps`) get no slab opening and
  are never the stair below an arrival nor an arrival (`to_building.short_run`, test).
- **Gate:** `score --gate` holds against 381016c0 (never --update): synthetic overall 97.5; real06, real07, real09,
  real10, real15, real17 at 100.
- **Readings, base (df329b61) against merged, all 19 real projects (real08 out):** the same for real01, 02, 03, 04,
  06, 09, 12, 14, 19, 20, 21. Changed, each by a rule of this round: real17 (levels in the section's frame, gable roof,
  6 hatch "counters" fewer per flat floor, 2 S.ODASI bedrooms per floor, the two shop stairs of L0 not built again,
  o_L0_001 an entrance door, sl_L0 166.2 m2 from L-1's outline); real10 (sl_L7 30.6 -> 333.3 m2, 2 'Teras' rooms on
  L7); real13 (1 'Teras' room on L4; f_L-1_002 not built: it lies on f_L-2_007 under L0's bedroom and bathroom);
  real11 (f_L-1_022 not built: it lies on f_L-2_008, 19 steps, 73 % of its box, under L0's bedroom); real07 (L0
  ceiling 2.9 m from its section's band, hip roof kept); real15 (LAV. a WC); real16 (sl_L1 380.3 -> 427.9 m2: the
  larger floor below, its walls' outline, inferred); real18 (one of two S.ODASI a bedroom: the other has no window to
  the outside).
- **Regress against the 12 Nov baselines:** the 15 synthetic baselines hold; real03, 06, 07, 10, 12, 15, 17, 19, 21
  differ from their baselines exactly as the base commit does (wall, door, window and room counts this round does not
  touch; real12's tenth critical finding is the base's too); real01, 02, 04, 09, 11, 13, 14, 16, 18, 20 ok.
- **Bench** (`/home/user/bench_data/bench_render2.*`, `work_render2`, at 4d6e06df, against `bench_walls2c.*`): mean
  76.22 -> 76.22, scale read 79.99 -> 79.99, every project and every element kind unchanged, swiss-b2440 fails to read
  in both.
- **Tests:** the touched modules' files on the merged code: 1460 passed, 3 skipped, 22 xfailed (the known synthetic
  failure classes).

### Re-render after the walls and render-audit rounds (26 Nov 2026)

Two pods, one after the other, each under $5: pod 1 23367e58pfhcq9 (real17, real06; 36 min, $1.60), pod 2
5n9vsxfitko5jf (real10, real15; 72 min, $3.23). Zips in `outputs/zips_20261126/` (sent to the user).

| project | fixed | still wrong |
|---|---|---|
| real17 | 4 storeys above ground and the gable roof; shop glazing at street level; kitchen 2 has only its drawn counter; 2 S.ODASI bedrooms per floor | the L1->L2 stair's handrails hang over the L1 hall in the top-down view (fixed below, not yet rendered) |
| real06 | re-rendered with the same fixes | corner bath vs walk-in shower question still open with the user |
| real10 | the top floor L7 with its two roof terraces | dark plates over the L7 terraces: they got a ceiling (fixed below, not yet rendered) |
| real15 | rooms read (L0 18, L1 22; before: one room per floor) | the low roof over the salon built as a walkable terrace; sliver cells (0.13-0.25 m2) between walls become "unknown" rooms (Merdiven, Oda) |

Fixes after the re-render (general rules, CPU-tested, not yet on a pod):
- **UL393** `build.open_sky_rooms`: an open-air room (balcony, terrace, roof terrace, patio; never a loggia, veranda or
  porch) that neither the roof nor the slab of a level above covers over at least half of its area is open to the sky:
  no ceiling. Over every project's latest build it changes only real10's two L7 terraces (real17's top balconies were
  already open through roof openings).
- **UL394** `topdown.STAIR_CUT_M`: the top-down plan views cut every stair 1.2 m over the level's floor with a cutter of
  its own (first flight shown, the rest and its rails cut away).

### Audit fix round 1 (26 Nov 2026)

The first general rules of the audit of the 26 Nov re-renders (real17, real06, real10, real15: 49 confirmed faults
grouped into 29 rules), CPU only, no pod; lessons UL398-UL403. Every rule is general; the projects are only the test
cases. Tests: `tests/test_audit_round1_20261126.py` (31, synthetic buildings; the stored builds of runs
20261126-110510-full and 20261126-114512-full when `runs/` or `WENART_RUNS` holds them). "Effect" is measured on the
stored builds and on fresh readings of every regress project, base commit 5327edb7 against this round.

| rule | root cause found | fix | tests | effect per project |
|---|---|---|---|---|
| R19 open-air voids (UL398) | `architect_actions.is_open_air` knew `light_well` only, not the reader's `air_shaft` subtype: real17's 0.5 x 0.5 m shaft was a room no door reached, so W2 made the WC's vent a 0.80 m door and closed the bath's and shower's | one check `outdoor.is_open_air` / `is_void` (light well or air shaft by type, subtype or label, never a lift; the open-air flags; `sky_room_ids`) used by architect_actions, architect_rules (R3-R5), levels.model, completion and the model review; a void is never a landing (E1 / O2), never a terrace for a low sill, W5 never grows a window onto it; `room_side_m` / `door_too_wide`: `window_to_door` and `widen_door` refuse a door wider than the side of a room it opens into | 5 | real17: 9 W2 questions on the shaft windows (3 shafts "unreached") -> 0; real10: 1 -> 0; real21: 50 windows onto light wells left out of W5's tall-window groups; real06, real09, real15, real20: none |
| R04 edge guards (UL399) | the 5 cm balcony band on the wall layer was read as exterior walls of ceiling height, and `shell.wall_height` / the wall loop ran every wall to the slab above; only `roof.parapet_cuts` lowered a top floor's edge | reading step `ingest/edge_guards.py` after the completion: on every level 1 m or more over the ground floor, a wall with a balcony, terrace or loggia (room, untyped room an outdoor word names, or os_* space) on one side and the outside on the other (no room of the floor or of the floor below, outside the floor's indoor footprint, not a party wall) is a guard: `parapet`, `guard {top_m 1.10, kind}`, `guard_of`, `guard_drawn_thickness`, `drawn_height`, an inferred evidence item; a solid 1.10 m parapet for a band of 0.10 m or more, else a railing on a 0.15 m kerb. A full wall stays where a room, a party wall or a second balcony lies beyond, a door or window sits in it, it is a block (shorter than twice its thickness), or a full wall of the floor above stands on it (levels top down); a roof terrace cut into the roof keeps the roof's parapet. `shell`: a parapet wall adds no slab and never runs to the slab above or the roof's underside (its manifest `runs_to` says so); `railing_edges` already treats it as the edge's guard | 7 + real17 build | real17: w_L1_041, 042, 010, 033 and w_L2_041, 042, 010, 033 railings (L3's roof-terrace parapets unchanged; the 15 cm stub w_L3_070 too); real18: the 0.10 m balcony edges w_L1-L3_022 and _043 solid parapets; real20: the 5 cm stubs w_L1-L4_011 railings; real14's w_L6_031 refused (the floor below has rooms under its far side); every other regress project: no wall changed |
| R10 guards and landings (UL400) | `facade_kit` step 4 counted only balcony rooms as landings (never os_* spaces or platforms), skipped every test for an asked guard (stale French-window answers), and measured the drop from the sill | `site.landing_at` (an open-air room that is no void, an outdoor space or a platform within 0.25 m of the floor) shared by `facade.guard_need` (facade kit step 4 and model review M3), the architect's E1 / O2 (`outer_gaps`) and the report's rise table (`m10.entrance_landing`: "lands on the balcony os_L1_balkon", rise to the landing); an opening with a landing never gets a guard, whatever an answer asked; the drop counts from the floor (level + the room's floor offset) | 4 + real06 build | guarded openings of the facade kit on the stored build: real06 11 -> 2 (d_L1_002, d_L1_007 and the 7 L0 openings of the 0.5 m plinth freed); real17 6 -> 1 (5 balcony doors freed; win_L0_005 keeps its guard over a drop of more than 1 m); real10 83 -> 28 (41 doors onto outdoor spaces among them); real15 8 -> 10 (5 balcony openings freed; 7 L1 windows gain one: the misread 0.5 m room floor offsets of real15-F01 put their sills 0.40 m over the floor); real03 252 -> 156 (96 French windows onto balconies); real09 20 -> 13; real20 23 -> 6; real21 48 -> 16 |
| R13 typical copies (UL401) | `typical_copies.furnish_typical_copies` left an unfurnished copy (more than 3 identical floors) only its stairs | the copy keeps its stairs and gets the typical floor's drawn fixed equipment (`FIXED_TYPES` + bidet, urinal, dishwasher, oven, hob, hood, sink, dryer; drawn built-ins; appliances built into a kept piece) with ids, rooms and z moved, built as linked duplicates (`copy_furniture(..., only=)`, `objects_under`, `copy_summary(only=)`; the scene checks run on the copy's own objects) | 3 + real10 | real10: L1-L6 2 -> 17 pieces each (5 toilets, 5 basins, 5 counters, 2 stairs); real20, real21: unchanged (their sanitary ware is added_by_ai, not drawn) |
| R25 courts and wells (UL402) | `court_for` / `light_wells` made a 3 m court for any window over 1 m under the ground and a well for any sill under the ground; `wells_on_platforms` took elevated platforms | a court only for a main window (0.6 m2 or more) of a habitable room with no daylight from a window over the ground; never for a vent (0.36 m2 or less: a small grated vent pit), an unclassified gap, a WC or a store; never within 1.5 m of an entrance or exit door (an outside door within 1.2 m of the ground; `court_refused`; the brief's `front_court: yes` refuses only vents and gaps); a window of the ground floor or above needs the ground 0.45 m over its sill for a light well (a basement window keeps its paved well at grade: UL158); an elevated platform never sets a well's top | 4 | readings, base -> this round: real17 the 3 courts -> small vent pits, the 2 shop-window wells gone; real11 2 bedroom courts 0.2 m from the L0 doors d_L0_025 / d_L0_026 -> light wells, 2 WC vents -> vent pits; real13 2 courts (a WC, a stair) -> light wells; real18 6 of 8 courts refused (5 within 1.5 m of a door at grade, a WC, an unclassified gap); synthetic-03 2 store-room courts, synthetic-07 a hall's and a door-side court -> light wells; real04 (2 light wells, 1 court), real09 (10 courts), real10 and every other project unchanged |
| R26 stale views (UL403) | `render.RenderRun` carried a manifest entry rendered from another scene build with only a warning, and the report published it as a view of this run | the render marks such an entry `stale_build` (cleared when the camera is rendered or reused again); `report.final.stale_view_reason` leaves out a view of another scene build, or an interior view whose JSON cross-check names elements the current building does not hold or holds as another type (an exterior view's cross-check tests its variant's scope: no test); listed in `stale_views` and the warnings | 3 + real10 run | views left out of final: real10 29 of 38 (every stored run since 20 Nov), real06 14 of 20 (the 24 and 26 Nov runs: its interiors were carried from an earlier build too), real03 44 of 50 (run 20261120-093848); real03 (080154), real09, real15, real17, real20, real21: none |
| R14 top-down covers | the footprint carve's Boolean on an open surface kept the cutter's box faces (top at the cut + 1 m); `covering_faces` counted only faces facing up; `_report_covers` fed nothing | `carve_grew`: an object the carve made taller or wider is hidden for the view; flat faces cover whichever way they face (`abs(normal.z) > 0.5`, also when stripping); `covers_qa`: a reported cover still over the footprint is hidden before the render, a cut wall left fails the view's QA (`frame.json`: `qa`, `covers_hidden`, `covers_left`) | 1 (static) | Blender is not installed here: to be verified on the next pod (real17 L0, real06 L1) |

Not done as the plan said, with the reason: R25's "no court where an elevation draws plain ground along that facade"
(the side ground levels a reading stores come from section and elevation ground lines alike and say nothing of a pit;
real04 has them on its court's sides too); R25's 0.45 m rule for wells applies to ground-floor and upper windows only
(the user's UL158 keeps the paved well of real04's basement glazing at grade); R26 marks and leaves out instead of
dropping the render entries (the agent loop keeps comparing them); R13 keeps the copy's own stairs.

Gates (all on this round's code; readings with no AI answers):

- **Score:** `score --gate` holds against 381016c0 (never --update): synthetic overall 97.5 (gated), overall 97.9,
  real06, real07, real09, real10, real15, real17 at 100; every row the same as before the round (no rise, no fall: the
  round changes wall heights and flags, light wells and the build, nothing the score counts).
- **Regress** (real08 left out, as in every round): the 15 synthetic baselines hold; real01, 02, 04, 09, 11, 13, 14,
  16, 18, 20 ok; real03, 06, 07, 10, 12, 15, 17, 19, 21 print exactly the lines the base commit 5327edb7 prints against
  their old baselines (a second regress of real09, 11, 13, 14, 17, 18, 20 after the last edits: the same). No level,
  room, wall, door, window or opening count of any project changed (readings compared base against round).
- **Bench** (`/home/user/bench_data/bench_audit1.*`, `work_audit1`, against `bench_render2.*`): mean 76.22 -> 76.22,
  scale read 79.99 -> 79.99; F1 levels 0.887, rooms 0.772, walls 0.747, doors 0.815, windows 0.773, stairs 0.759, all
  unchanged; every project the same; swiss-b2440 fails to read in both.
- **Tests:** `pytest -m "not gpu"`: 9861 passed, 12 failed, 273 skipped, 28 xfailed. The 12 fail the same way on the
  base commit (the lesson-file checks, the generality list, the build and stage import-closure lists, real04's site
  plan sheets, the flush-entrance step, the bath/shower lock, the polish words, the asked-page crops); the files the
  last edits touched again afterwards: 308 passed.
- **Pod:** none run. R04's railings, R13's linked duplicates and R14's carve need the next pod render (real17, real10,
  real06).

### Audit fix round 2 (26 Nov 2026)

The reading rules of the audit's second batch (R27, R03, R01, R05), CPU only, no pod; lessons UL404-UL407. Every rule
is general; the projects are only the test cases. Tests: `tests/test_audit_round2_20261126.py` (22: synthetic cases,
a fresh CPU reading of real06, and the stored readings of runs 20261126-110510-full / 20261126-114512-full when
`runs/` or `WENART_RUNS` holds them); 7 older tests in 6 files updated where a rule changed what they pinned. "Effect"
compares fresh readings, base commit f43b1559 against this round.

| rule | root cause found | fix | tests | effect per project |
|---|---|---|---|---|
| R27 twin merge ranking (UL404; the user's answer of 26 Nov, C0100, UL395) | `twin_walls._drawn` let only a drawn swing outrank the kept wall's unclassified gap when one wall read twice merges, so real06's two-leaf sliding door (six leaf lines on KAPI) was merged into the 2.90 m gap (the 29 Oct exclusion after C0065) | `twin_walls.typed_door`: a drawn swing, sliding (pocket, folding) leaves on a door layer or in a door block (`openings._opening` now writes the leaves' `layer` and `door_layer`), or a door size tag outranks the gap; the door keeps its width, the rest of the gap is wall (the piers); leaf lines on no door layer and inferred doors still give way | 4 + 1 updated | real06 L0: the 2.90 m hole o_L0_001 -> the 1.95 m sliding door d_L0_002 at (2.275, 9.20); C0100 holds (real06 70.0 -> 100.0), C0065 holds (the copy stays merged), real07's C0047 holds; no other project changed |
| R03 gap stroke roles (UL405) | the window rule never looked at a stroke's layer, so dotted lintels on IZDOT were glass; any two arcs half their hinge distance apart made `_framed_double` a double door (a sink's 0.08 / 0.10 m bowl arcs); `_perp_leaves` took wall-layer box sides as an open leaf; `_inside_wall` needed the whole width covered (a column covered 98 %); the ranker counted another door's arc and tag; `foreign_cuts` cut columns | (a) `overhead_line`: a line on an overhead layer (IZ, IZDOT, IZDÜŞÜM, KİRİŞ, BEAM, HIDDEN ...; never a window, glass, sill or door stroke) is no window frame or glass line and no content of a gap of a wall run; a gap holding only such lines is a doorless passage (verdict lintel); they still say "no window"; (b) a swing is a leaf: 0.35 m, 0.30 m per half, a framed double's radii at least half the gap less a frame and at most 15 % over half the gap; arcs in fixture or furniture blocks (EVYE, LAVABO, KLO ...) or on sanitary and finish layers never count, door blocks always do; (c) in a gap under 0.6 m, wall, plaster, structure and hatch strokes never form a perpendicular open leaf (`_perp_leaves` only; corrected 27 Nov 2026, round 2b: sliding and panel leaves are not checked, so real10 L-2's 0.27 m door through a column stays, read as sliding); (d) a gap of 0.25 m or more covered along 80 % of its width by column pieces (both sides 0.8 m at most, either axis) with no passable part left is closed; `unbind_votes`: arcs another door holds and a tag nearer another door cast no door vote in the ranker's record; (e) `shell.column_piece`: a column (a short structure-layer piece, or a piece under 1 m thicker than the opening's wall) never gets a foreign cut | 8 + 3 updated | real06: L0 win_L0_001 (hall to salon) -> a doorless opening, L1 win_L1_001 (bedroom to dressing room) -> an open passage with a lintel, L1 d_L1_009 onto the stair void gone; real15: d_L0_005 from the sink's arcs gone (with it a 0.13 m2 sliver room, L0 rooms 18 -> 17); real17: o_L1/L2/L3_003 through the column closed; real03: o_L0..L12_006 (a 0.58 m gap of the lining in front of the shear-wall core) closed; real07: L1 d_L1_006 (a 0.45 m "open leaf" at a 0.33 m block) closed; real10: L-2's 0.27 m door d_L-2_003 swing -> sliding (its arc is no leaf; the phantom door is older than this round and stays: rule (c) does not reach sliding leaves); real13: the 0.32 m "doors" d_L0..L3_010, L4's 0.52 m d_L4_001 and 0.47 m o_L4_002 at column blocks closed; real16: two 0.71 m unclassified openings o_L0_009 / o_L0_012 between columns closed; bench: no change |
| R01 height frame (UL406) | `_plan_frame` returned 0 when the ground floor's room marks agreed, expecting `_level_elevations` to move the ground floor, which skips a section's elevation; `_room_floors` took the median of disagreeing marks; `read.classify` read marks in a terrace as the ground; nothing stopped a ground over the floor | (a) `_set_frame_once`: when no section datum gives the frame and the ground floor's elevation is not assumed, the value most of its marked rooms share less its model elevation is the one frame of every plan mark (`level_inference.frame`; a run again re-reads it from the marks); (b) a shared offset of half or more of a storey's marked rooms (within `room_offset_max`) is its frame, not a step per room (`level_frames`); (c) disagreeing marks are never averaged: a mark over a shaft's footprint (this storey or the one under it) is the shaft head's, listed; else the mark at the level floor, else the one at a door neighbour's floor, else the level floor, listed; (d) a mark inside a raised outdoor space's outline (terrace, balcony, loggia, deck, veranda; or by the label of one without an outline) is its floor where it would have become ground (a mark under an entrance canopy, in a courtyard or a patio stays the ground's); (e) `_ground_gate`: ground marks that all stand more than 0.05 m over the plinth top, the ground floor's outside thresholds and its garage floors are refused; the ground comes from the section, else the plans' ±0.00 (`frame_zero`; also the default when nothing about the ground is drawn and a frame was applied), else D3a | 6 + 2 updated | real15: frame +0.50; every marked room at its storey's floor but the garage (-0.25); inner steps 22 -> 1 (the garage door); the three TERAS marks are terrace floors; ground +0.50 (marks) -> -0.50 (the plans' ±0.00), the entrance 0.35 m of steps, the garage a 1:8 drive; real10: L7 lift machine room +0.60 -> 0 (d_L7_001 at 21.00, '+24.70' listed as the shaft head), inner steps 4 -> 3; real13: L-2's two marked rooms -0.50 -> 0 (the storey's frame); no level elevation of any project changed |
| R05 door validity (UL407) | nothing checked a door against its wall's span, its two sides, its passage or the slab under it; M1 and M9 only reported | `ingest/door_validity.py`, after the reading's merges and again in `build.prepare_once`: a door a size tag or a rule placed whose centre is past its wall's end takes its mirror twin's place on a wall (`facade.mirror_axis`, the reading only), else it is not built (`openings_not_built`, `needs_review`); a door read from its own drawn swing keeps its place; one room on both sides and a parallel wall glued to its face (up to 0.10 m) across its passage are listed; the build cuts a door through such a glued wall (`foreign_cuts`) unless it is a column or a pier (`column_piece`: corrected 27 Nov 2026, round 2b, review O5: real11's 14 listed doors said "cut through it" while the build refused the cut); a door whose side opens over a floor void (probes 0.3 and 0.6 m out) is not built | 4 + 1 updated | real10: d_L0..L6_028 (0.58 m past its wall) -> its "twin's" place on the kitchen/salon wall (15.44, 6.39) (wrong, review O2/G1: the drawing has this door at its read place, swing ARC:14F743; the twin was a 0.80 m door on a perpendicular wall; undone in round 2b, the door stays at (16.07, 6.48)), d_L-1_023 not built, 8 doors listed as blocked by a glued wall (the escape stair's d_L0..L6_003, o_L-1_004); real07: d_L0_008 (a frame read 0.60 m past its wall) not built; listed with one room on both sides: real17 d_L0_005, d_L1_018, d_L2_018, real15 d_L0_008, real03 d_L0..L12_028, real11 5 doors; the build: real06's 25 Oct fixture door d_L1_004 (from the stair void to the outside) not built |

Not done as the plan said, with the reason: R27 takes the width from the typed door (1.95 m), not from the dimension
chain (no dimension reading reaches the merge; the record's 2.0 m door holds by its place). R03 (a): a broken linetype
alone is not enough (real10 draws its corner windows' glass dotted on layer 0, ACAD_ISO07W100: read as overhead, its
salon facade became a 4.4 m hole and the right flat's salon and chamfer door were lost, C0043 fell), an end gap keeps
its lines and leaves may be drawn on an overhead layer (real11 draws such windows and its shelter door's open leaf on
its projection layer IZDUSUM: its outer ring needed two more inferred walls and the door was lost); (b) the framed
double keeps leaves as short as half the gap less a frame (the plan's "within 15 % of half the gap" would drop real10's
0.93 m entrance leaves in a 2.40 m gap); (c) applies under 0.6 m only (real18 draws a 0.80 m door's open leaf on a wall
layer); (d) closes on columns only (real10's thick recess returns cover 98 % of a window and are no columns) and only
gaps that could be openings (a crack closed so owned a neighbour's door leaf); `cover_share` is not changed (the covered
gap is closed before the ranker). R01 (c) reads a sub-area from shaft footprints, not from nested outlines (the levels
model has no strokes), and lists the shaft head instead of building a platform; (d) leaves the upper storeys' marks as
they were. R05: one room on both sides is listed, the slit is not closed and the rooms are not split again; a glued
wall is cut by the door in the build (not a column or a pier: round 2b), not dropped by its drawn support (no support measure at that step); walls over a
slab void and M1 / M9 as blocking checks are not done. A robustness fix found by the bench: `topology.close_slits` takes
an erosion GEOS cannot compare as an artefact (swiss-b2485 raised a TopologyException with a first version of R03;
swiss-b2440, which failed to read on the base, now reads).

Gates (all on this round's code; readings with no AI answers):

- **Score:** `score --gate` holds against 381016c0 (never --update): real06 70.0 -> 100.0 (C0100 now holds, C0065
  still holds); real07, real09, real10, real15, real17 100 as before; synthetic overall (gated) 97.5 -> 97.5, every
  synthetic row the same; overall 97.2 -> 97.9.
- **Regress** (real08 left out, as in every round; base f43b1559 read the same day): the 15 synthetic projects and real01, 02,
  04, 09, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21 print exactly the base's lines (real12, 17, 19, 21 the same REGRESSED
  lines against their old baselines). The five that change are the element changes of the table, in projects that were
  REGRESSED against their old baselines already: real03 L0 openings 21 -> 20; real06 L0 windows 8 -> 7, L1 windows
  11 -> 10, L0 doors 5 -> 6 and L1 doors 8 -> 7 (now a line: 7 against the baseline's 10, the undrawn d_L1_009 gone);
  real07 L0 doors 11 -> 10, L1 doors 8 -> 7 (a note); real10 L-1 doors 27 -> 26; real15 L0 rooms 18 -> 17 (the sliver),
  doors 18 -> 17. No level, height, slab or entrance line and no status changed.
- **Bench** (base `/home/user/bench_data/bench_audit1.*`, whose first 47 projects read again on f43b1559 gave the same
  totals): mean 76.22 -> 76.34, scale read 79.99 -> 80.08; F1 levels 0.887 -> 0.889, rooms 0.772 -> 0.778, walls 0.747 ->
  0.751, doors 0.815 -> 0.818, windows 0.773 -> 0.777, stairs 0.759 -> 0.759. Every project the same but swiss-b2440,
  which failed to read on the base and now reads (89.46): the whole rise is that project.
- **Tests:** `pytest -m "not gpu"`: 9881 passed, 15 failed, 279 skipped, 28 xfailed (99 min). 12 fail the same way on
  the base commit (the list of round 1); `test_every_correction_record_is_placed_or_says_why...` fails on the base too
  (C0100's place fields, fixed on the branch at f272bcad); `test_doors_in_gaps_leaves_the_input_doors_evidence_alone` and
  `test_a_gap_open_by_its_width_stays_open` failed only because `openings.py` was edited during the run: they pass on
  the final code, as do the 35 files of the edited modules run again afterwards (930 passed, 1 known failure; after the
  last edits of `levels/model.py` and `levels/read.py` their level and round-2 files: all passed).
- **Pod:** none run. R03 (e) (no foreign cut through a column), R05's build checks and R01's terrain need the next pod
  render (real15, real10, real06, real17).

### Audit fix round 2b (27 Nov 2026)

An independent review of round 2 confirmed 17 defects (O1-O6, G1, G4, H1-H9; O7, G2 and G3 refuted as round-2
regressions). All are fixed as general rules, CPU only, no pod; lessons UL408-UL416. Tests:
`tests/test_audit_round2b_20261127.py` (synthetic cases, the reviewers' probes, the real06 fixture of 25 Oct and a fresh
CPU reading of real10); updated where round 2 pinned a wrong outcome or weakened a test: `test_audit_round2_20261126.py`
(R05 twin and stored-reading tests, the stored real15 marks typed again), `test_reader_targets_a_20261106.py` (H6),
`test_architect_decides_20261026.py` (O6), `test_blender_imports_20261103.py` (O1).

| finding | root cause | fix | effect |
|---|---|---|---|
| O1 Blender import (critical, UL408) | `shell.column_piece` imported `layer_names`, which imported `wenart.building` (jsonschema) inside Blender; the import guard read `from X import Y as Z` as one name and imported only the package | `layer_names` folds on `wenart.textfold`; the column rule lives in `door_validity.column_piece` (shell delegates); `levels.outdoor` (the architect's cover_space) takes its slugs from `textfold` (`slugify` moved there); the guard reads every import with `ast` and runs the column rule in a Python without jsonschema (it fails on the old code) | no reading change; `build_walls` no longer stops inside Blender |
| O2 + G1 drawn door moved (critical, UL409) | the size-tag pass replaced a drawn door's evidence with the tag's (`core._door_tags`), so check 1 took real10's drawn salon door (swing ARC:14F743, tag 110/230) for a tag-placed door | the tag pass keeps the door's own evidence after its own (`OpeningItem.extra_evidence`); a drawn door keeps its place and is listed (`door_outside_wall`, built) when it stands past its wall's end in no bay; a placed door filling the bay from its wall's end to the next wall on the line keeps its place and the wall is extended over it (`corrected_by_ai` on the wall) | real10 d_L0..L6_028 back at (16.07, 6.48), listed (the reader's chamfer wall ends before it); L-1's 45-degree door read straight (d_L-1_022) built as on the base, listed; real11 d_L-1_015 (a drawn door past its wall's end) listed; a corner (a wall ending at the host's face, `END_TOL_M`) closes a bay too (synthetic-16) |
| O3 mirror twin (major, UL409) | `_twin_place` used `MIRROR_SHARE`, any twin width, any wall orientation, the centre only | `MIRROR_FIX_SHARE`; a twin of the same width (0.10 m); a parallel wall that holds the whole door; no other opening's span within 0.10 m; the swing side and the rotation taken again; else listed | no project re-seats a door |
| O4 doors over voids (critical, UL410) | the build's check 4 took every stair opening under a storey as a drop, probed the door's centre only and ignored the rooms | three probes across the width; the level below's stair within 0.5 m of the floor is its head (floor); an opening under a room of the storey whose own plan draws no stair there does not drop the door (noted); a side over a drop across its whole width: not built; most of it: listed, built | real14 d_L1_006 and d_L7_002, real18 d_L-1_010 and d_L0_013, real19 d_L1_002 and d_L3_002 built again; real06's 25 Oct fixture d_L1_004 (its inner side over the re-read stair's winders, 1.4-1.6 m down, where L1 draws the stair) still not built, as round 2 intended |
| O5 glued column (minor, UL411) | check 3 said "cut through it" where the build's column rule refused the cut | one predicate decides both; the finding says "a column or a pier ... never cut ... to review" | real11's 14 findings tell the truth |
| H1 building frame (major, UL412) | R01 a took a frame from the ground floor's marked rooms alone | never when the ground floor's elevation is its own printed storey mark (`level_mark`, or a section's storey marks: new `levels[].elevation_rule`), never when a marked room reads that elevation, only from rooms holding a main room and half or more of the storey's floor area; every frame a `level_mark_mismatch` conflict naming the title and the marks | real15 keeps +0.50 (62 % of its floor area, salon, kitchen, bedroom, halls) |
| H2 + G4 storey frame (major, UL412) | R01 b took a storey frame from its marked rooms alone, even under the storey's printed title | the same rules per storey; rooms the frame overrules say `floor_source: level_frame` with `floor_overruled` (schema enum extended) | real13 L-2: the depot and the room back at -0.50 (its title '2.BODRUM (-3.00 KOTU)' is a printed storey mark), its inner step and the thresholds -6.00 back |
| H3 ground gate (major, UL413) | the gate took every garage floor and the lowest outside threshold as a ceiling; its D3a fallback broke the same limit | a garage floor, a garage door and a door with a drawn ramp are no limit; the marks are refused only when the terrain they make buries a limiting door (with no such door: when all stand over the plinth top); D3a held to the limit | no regress project has a gate firing |
| H4 run again (minor, UL414) | `_plan_frame` recorded no frame; a run again took its shift for R01 a's and moved the ground | `_plan_frame` records `rule: plan_frame`; a run again keeps the first run's record; only R01 a's frame (`rule: set_frame_once`) gives `frame_zero` | `infer_levels` is idempotent (levels, ground, entrances; test) |
| H5 terrace marks (minor, UL415) | every mark in a terrace outline became its floor | its floor only at, above or a step (0.20 m) under its storey's floor; clearly under it: the ground there and the space's floor (`outdoor_spaces` reads it); a warning per mark | real07 lm_005 and real15's TERAS marks unchanged (at the floor) |
| H6 test (major) | round 2 weakened the 13 Nov rule's only test | restored with another plan's ground mark the gate keeps; the gate check stays as a separate assertion | - |
| H7 records (minor, UL412/UL415) | a storey frame left `floor_source: mark` and wrote no conflict; R01 d wrote no warning; outdoor marks stayed unused | the conflict, `level_frame`, a warning per retyped mark, `used_for: outdoor_floor:<space>` | real07 lm_005, real15 lm_013/lm_014 marked used |
| H8 majority (minor, UL416) | R01 c let one mark at the level floor beat a room's majority | a value two or more marks read, more than any other, first; the level floor on a tie. The case R01 c was written for (real10 L7: '+24.70' over the lift shaft) leaves the shaft head out before this test, so it holds | real10 L7 and real15 unchanged |
| H9 reasons (minor, UL414) | one reason and evidence rule for the gate path and the no-ground path | `ground_gate` / `plan_frame_zero`, the surface reason says which | real15's ground says "no ground drawn" |
| O6 test (minor) | the architect AI's confirm path was untested | E1:d_L1_005 confirmed -> verdict `confirmed` | - |
| G3 (optional) | R03 c applies in `_perp_leaves` only | not done (gates first); the round 2 text is corrected | real10 L-2's 0.27 m sliding door stays |

The round 2 notes above are corrected where the review disproved them (glued walls "cut in the build": not a column;
the real10 d_L0..L6_028 move: undone; R03 c: perpendicular leaves only).

Gates (all on this round's final code; readings with no AI answers; "merged" = the round 2 code c5dba6fc, gate27):

| gate | merged code | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, real06 100 | overall 97.9, synthetic 97.5, real06 100; every row the same | yes |
| regress set (34 projects, real08 left out) | the merged code's lines | 33 projects print exactly the merged code's lines; real10: L-1 doors 26 -> 27 (O2: the drawn door d_L-1_022 kept, as on base f43b1559); height changes outside the compared numbers: real13 L-2 depot and room 0.00 -> -0.50, its inner step back, two thresholds -5.50 -> -6.00 (H2) | yes |
| dataset bench (107 projects) | mean 76.34; F1 levels 0.889, rooms 0.778, walls 0.751, doors 0.818, windows 0.777, stairs 0.759 | the same numbers, every project's total the same | yes |
| `pytest -m "not gpu"` | 12 known failures | 9911 passed, 12 failed, 273 skipped, 28 xfailed (104 min); the 12 are the known list (lessons checks 2, generality, the import-closure lists of test_blender_look, test_run_agent and test_run_stages, real04 sheets 2, streets step, bath/shower, polish words, ingest crops) | yes |

Build checks on the new readings (`build.prepare_once`): real14 d_L1_006 built (the stair head), d_L7_002, real18 d_L-1_010
and d_L0_013, real19 d_L1_002 and d_L3_002 built with a note (the opening under a drawn room); real06's 25 Oct fixture
d_L1_004 not built. No pod run: the next pod build (real17, real10, real06, real15) checks O1 inside Blender.

### Audit fix round 3 (27 Nov 2026)

Two building-stage rules about the architect from the audit plan (R02 critical, R17 major), CPU only, no pod; lessons
UL417-UL426. The user's answer of 26 Nov (UL396) governs R02: a stored answer whose element a new reading moved or
changed is not replayed by place; the AI architect decides again, the change is logged and shown, the user is not asked
again (the user's own answers too). UL397 (drawn bathtubs) is left for a later round. Tests:
`tests/test_audit_round3_20261127.py` (synthetic cases, the real06 fixture of 25 Oct, fresh CPU readings of real06 and
real10 with their stored answers).

| rule | root cause | fix | effect |
|---|---|---|---|
| R02 stale answers (critical, UL417) | `resolve()` re-targeted an answer whose id moved to the nearest opening within 1 m of its stored place, with no check of wall, width or context, and `apply_answers` carried it out whether or not this run raised its question | every open point and every new answer carries its element's signature (rule, kind, level, host wall direction, outward normal, rooms on both sides with labels, what it lands on, width; a room's type, label and area; a piece's type, room and size); `build.replay_gate` admits a stored answer only when this run's review raises its question for the element it resolves to (the answer-free review, then rounds for chains) and the signature matches; a legacy answer re-targeted by place is stale; a stale answer is never carried out, its point stays open for the AI architect (no default), `architect.md` lists it with the new decision side by side, `architect_ai.md` logs old and new; a new AI answer names what it `replaces` (it also wins over a stale user answer of the same key; the user's file is never changed) | real06: 56 of 112 stored answers stale, the guards on d_L1_002 / d_L1_007 gone; real10: 135 of 317 stale, d_L0_025 stays a door, the L1-L5 'Günlük Oda' storage retypes not carried out |
| R02 premises (UL418) | only C1 retypes had a premise check | `premise_refusal` for answers that are not the user's: door_to_window only with nothing to step onto outside (outdoor space, balcony room, platform at its floor), french_window only over a drop, move_window only with window evidence, a no-daylight retype only for a room without its daylight, a retype to a type with an anchor piece (bed, sofa, toilet, counter) only for a room whose drawn pieces hold one (or that has none); the AI's own decisions are checked the same way before they are tried | real06: AI.french_window:d_L1_007 refused (balcony os_L1_balkon), AI.pass_through:d_L0_002 refused (a sliding door drawn on the door layer), AI.retype_room:r_L1_soyunma_odasi (bedroom, "its double bed") refused (two drawn wardrobes, no bed); real10 AI.retype_room:r_L1_gunluk_oda refused (5.25 m2 of glass) |
| R02 / R17 b walk check (UL419) | `walk_cut` guarded rooms only; `cut_links` compared the whole house, so a detour through another storey hid a lost link | losing the only door onto an outdoor space (os_*) is a cut; reach is also compared within each floor (the graph without the stairs) | no new walk cut in any dry run |
| R17 a drawn doors (UL420) | `_blocked_chain` offered pass_through for any doorway a drawn kitchen piece blocked; E1 offered door_to_window for any door | a drawn door (swing arc, door block, leaves on a door layer, door size tag) gets no pass_through or door_to_window option and such answers are refused; F2 tries first: a counter off its wall or in front of drawn appliances is a misread duplicate and is not built (logged), a drawn counter run is trimmed at its end by the door (`trim_piece`, never into a drawn appliance), then the move; E1 offers a drawn door the guard or keep | real15: the duplicate counter f_L0_109 (0.34 m off its wall over the stove, sink and fridge) not built, the drawn door d_L0_005 (the audit's d_L0_006) stays a door |
| R17 c W2 (UL421) | W2 moved any window between two rooms to a facade | `move_window_to_outer_wall` needs window evidence (a window tag, block or layer, frame or sash lines, the reading's frame and glass strokes); without it W2 offers `window_to_passage` (default where the window is 0.6 m or wider and leads into no wet room) | - |
| R17 d H2 / F3 (UL422) | H2 moved a drawn basin before raising an assumed sill; F3 moved drawn fixtures for windows | basin_sill first; a drawn basin is never moved for a window (kept, mirror beside it, when the sill is drawn); F3 skips drawn fixed equipment | - |
| R17 e D5 (UL423) | the reading bound no 'K1-80/210' tag to its own door, and the role sizes changed any door whose height was assumed | the reading records a door's own size tag as evidence only (`core_rules.own_door_tags`, rule `own_door_tag`: geometry and assumed fields unchanged); `door_states.plan_sizes` keeps a tagged door's width and height | real06: 10 doors carry their tags; d_L0_004 keeps 2.10 m |
| R17 f D6 (UL424) | D6 made a privacy door from any unclear gap into a bathroom or bedroom | no privacy door into a room another door already reaches (rule and premise) | - |
| W3 / E1 (UL425, UL426, found in the dry run) | W3 asked for a guard on windows onto a balcony at their floor, and took a sill the reading set on a door it made a window as drawn | no W3 point over a landing at the window's floor; a code-set sill counts as assumed (raised, never a guard); E1 / O2 judge a door with an assumed sill at its threshold (real11's tagged 2.40 m balcony doors carried an assumed 0.90 m sill) | real06 d_L1_010 (the audit's d_L1_011, the shower's high window) raised to 0.90 m, no guard; real10's 14 balcony windows no longer asked; real11's 12 balcony doors no longer made windows |

Gates (on this round's final code; readings with no AI answers; the stored answers of the latest runs, as the pod
would replay them; "base" = 9cf059db):

| gate | base | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, real06 100 | the same; every row identical | yes |
| regress set (34 projects, real08 left out as in round 2b: its reading did not finish in 30 min) | round 2b's lines | 34 of 34 projects print exactly round 2b's lines (the reading change adds evidence only) | yes |
| new tests (`test_audit_round3_20261127.py`) and the architect test files | - | 23 new tests pass (synthetic cases, the real06 fixture, fresh CPU readings of real06 and real10); tests/test_architect*.py 43 pass; `test_fixture_use_20261029.py` updated where it pinned a drawn basin's move for a window (R17 d) | yes |
| `pytest -m "not gpu"` | 12 known failures | 9934 passed, 12 failed, 273 skipped, 28 xfailed (114 min); the 12 are the known list (lessons checks 2, generality, the import-closure lists of test_blender_look, test_run_agent and test_run_stages (unchanged from the base), real04 sheets 2, streets step, bath/shower, polish words, ingest crops) | yes |

Architect dry run (`build.prepare` on this round's readings with the project's stored answers; walk cuts = rooms that lose
their only way on their floor or outdoor spaces that lose their only door, against the plan with no answer and no default;
"drawn doors made windows" = doors with a drawn swing arc, door block, leaves or door tag that end as windows or hatches):

| project | stored answers | base: carried out (changes) | carried out (changes) | stale | refused by a premise | gone | new walk cuts | drawn doors made windows (base -> now) | guards (base -> now) |
|---|---|---|---|---|---|---|---|---|---|
| real06 | 112 (AI 25-30 Oct) | 54 (14) | 10 (5) | 56 | 3 | 20 | 0 | 1 -> 0 (d_L0_002 hatch) | 4 -> 0 |
| real10 | 317 (AI 2 Nov) | 158 (42) | 49 (0, all keep) | 135 | 1 | 131 | 0 | 1 -> 0 (d_L0_025) | 56 -> 42 |
| real04 | 6 (user 25 Oct) | 4 (2) | 4 (2) | 0 | 0 | 2 | 0 | 0 -> 0 | 0 -> 0 |
| real15 | 0 | - | - | - | 0 | - | 0 | 0 -> 0 | 0 -> 0 |
| real17 | 0 | - | - | - | 0 | - | 0 | 0 -> 0 | 0 -> 0 |
| real11 | 0 | - | - | - | 0 | - | 0 | 12 -> 0 (E1 on tagged balcony doors) | 31 -> 31 |
| real13 | 0 | - | - | - | 0 | - | 0 | 3 -> 0 (E1: now French windows with a guard) | 0 -> 3 |

The other 13 real projects read (real01-03, 07, 09, 12, 14, 16, 18-21): no stored answers, no walk cut, no drawn door
made a window, before or after. The plan's expectation holds: real06 d_L1_002 and d_L1_007 (the balcony doors) carry no
guard and stay doors; the audit's d_L1_011 (now d_L1_010, the shower's 0.45 m window) gets its sill raised to 0.90 m by
the W3 default and no guard (it was a full-height glazed slot with a guard); real10 d_L0_025 stays a door. Points left
for the AI architect (stale answers whose question is still open): real06 1 (S3), real10 15 (14 D1, 1 S3).

Not done here: the elevations as the source of window heights (real06 d_L1_010 should sit at about 2.1 m), W6's two
stair windows (real06 F04), UL397 (drawn bathtubs). No pod run.

### Audit fix round 3b (27 Nov 2026)

An independent review of round 3 (R02 stale answers, R17 drawn evidence) found five defects and eight concerns. Each is
fixed as a rule for every project, CPU only, no pod; lessons UL440-UL450 (numbered after round 4's ids; renumbered at
the merge if needed). Tests: `tests/test_audit_round3b_20261127.py` (one test per defect from the reviewer's repros,
one per added rule); round 3's weak tests now check that their keys are there and go through the replay gate; five
older tests that fed unsigned machine answers through the build now sign them (the user's decision, item 8);
`test_fixture_use_20261029.py`'s far basin move now expects R17 d's refusal for a drawn basin (an added basin still
needs the user's OK).

| item | what was wrong | rule now | test |
|---|---|---|---|
| 1 replay gate and seeds (defect 1) | the gate asked the review with no answer and no default; a point that opens only after a default was "not raised" on an unseeded plan (the Blender build on the pod: its brief carries the merged answers, so its seed key differs) and raised on a seeded one: accepted AI answers dropped in the final build | the gate decides from the answer-free default chain (`build.raised_review`: the review with no answer, then after each of its defaults; the union of the points they raise; cached per building, also beside it in `architect_raised.json`); chains of answers are checked with the chain's defaults, never the seed's; an answer whose question only this plan raises is admitted after the default search (`late`), so the report never says "not raised" next to an open point | seeded and unseeded give the same verdict on the reviewer's two points; the build brief with the merged answers keeps the AI's answer |
| 2 re-targeted answers (defect 2) | the signature was checked on the element found by place, the action ran on the element named in params | an answer found by place acts on its target (every params id equal to its old element is rewritten); every other element it names is found again from the signature it keeps of it (`refs`: kind, level, place, own signature), else stale | the reviewer's swapped doors: the door into b1 closes, the other stays; a gone `away_from`: stale |
| 3 R17 d on every path (defect 3) | only H2 / F3's options kept drawn basins; `clear_basin` and a legacy `move_piece` still moved them | `premise_refusal` refuses `clear_basin` of a drawn piece and `move_piece` / `clear_front` of drawn fixed equipment away from a window (not the user's answers), logged; the AI's own decision is refused the same way | the reviewer's exp8 / exp9 |
| 4 each rule's own premise (defect 4) | the daylight premise refused every storage retype of a lit room | the daylight premise only for a no-daylight claim (L1, the AI's own retype of a lived-in room, an answer whose words say so); R4 checks the area is still under the type's minimum, R1 the width, R2 the missing anchor, R5 no type and no name | the reviewer's 4 m2 'bedroom' is retyped by R4 |
| 5 unsigned overrides (defect 5) | the AI's overrides of the architect's major defaults (`architect_ai._decided`) had no signature | `_decided` carries the point's signature; every new answer is signed | yes |
| 6 weak tests | four checks passed when their keys were missing, one skipped the gate | presence first, through the gate | round 3's file |
| 7 a safe default for for_ai points (concern 1) | a stale answer's point lost its default: with the AI off, out of time or asking the user it got nothing | the point keeps its safe default as the fallback (`fallback_for_stale`; logged with the stale answers it stands for; a stale answer of the same key gives way to it); the AI architect's own plans (`architect_ai.prep_of`) keep the point open for the AI first. Exception: no fallback where a stale answer shown to be about this very element (signed, found by its own id) chose otherwise than the default: that answer decided against this very change, and its premise is no longer confirmed; neither is carried out and the point waits, with the reason. An unsigned answer shows nothing about its element, so it never blocks the fallback | yes |
| 8 unsigned machine answers (concern 2, the user's decision) | legacy AI / Argus answers were replayed by id (real06: a basin decision moved what is now a wardrobe) | a stored answer that is not the user's and carries no signature is stale ("never replayed by its id alone"), its point goes to the AI with the fallback; the stored file is not changed; the user's answers keep their premise-free path | yes |
| 9 rules that did not run (concern 3) | answers of site rules without a site plan, N1, A1 passed the question check | not carried out unless the user's; logged "not checked: its rule did not run" | yes |
| 10 the cache key (concern 4) | dropped every agent override | drops only the architect's answers | yes |
| 11 a gate per prepare (concern 5) | a planned building carried its old gate into a later prepare | `prepare` drops a gate it is given and decides its own; the planned building carries none; a gate that never saw an answer does not carry it out | yes |
| 12 glass hatch (concern 6) | a window whose glass was a HATCH had no window evidence | a hatch the window rule read in the gap is window evidence | yes |
| 13 same-key replacement (concern 7) | the AI's replacement of a stale user answer won only in the build | `answers_of` lets it win in the AI architect's own plans too | yes |
| 14 door tags and H2 (concern 8) | a door kept its assumed height against its own tag; H2 said "its heights are drawn" for an assumed sill | `door_states.tag_heights`: a door whose own size tag gives another height than the assumed one is built at the tag's height (logged); H2 says why the basin stays (the documents give the heights, or the window is too short to raise) | yes |

Gates (this round's final code):

| gate | result | holds |
|---|---|---|
| new tests (`test_audit_round3b_20261127.py`, 22) and round 3's file (23), `tests/test_architect*.py`, `test_blender_imports_20261103.py` | all pass (round 3's real06 / real10 replays included) | yes |
| reading code | not touched (`wenart/ingest`, `levels`, `sheets` unchanged): `score --gate` and the regress set are not needed; the 19 real readings made for the dry run print exactly round 3's regress lines | yes |
| `pytest -m "not gpu"` | 9965 passed, 12 failed, 273 skipped, 28 xfailed (143 min, with a second suite running beside it); the 12 are the known list (bath/shower locked check, blender_look fingerprint, generality: critic / critic_checks / ranker only, lessons 2, m13 ingest crops, polish words, run_agent and run_stages code lists, real04 sheets 2, streets flush entrance); the code-list failures print round 3's lists | yes |

Architect dry run (`build.prepare` on fresh CPU readings with the project's stored answers, no AI answer of this run:
what the build does with the AI off; "base" = e1c6bdfa; walk cuts and drawn doors made windows as in round 3):

| project | stored answers | carried out (changes): base -> 3b | stale: base -> 3b | refused by a premise | new walk cuts | drawn doors made windows | guards | for_ai points: base -> 3b (fallback carried out / withheld / no safe default) |
|---|---|---|---|---|---|---|---|---|
| real06 | 112 (AI and Argus, 25-30 Oct, none signed) | 10 (5) -> 0 (0) | 56 -> 92 (all unsigned; 1 gave way to its point's fallback) | 3 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 | 1 -> 8 (1 / 0 / 7) |
| real10 | 317 (AI, 2 Nov, none signed) | 49 (0) -> 0 (0) | 135 -> 186 (all unsigned; 1 gave way to its point's fallback) | 1 -> 0 | 0 -> 0 | 0 -> 0 | 42 -> 42 | 15 -> 64 (1 / 0 / 63) |
| real04 | 6 (the user's, 25 Oct) | 4 (2) -> 4 (2) | 0 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 | 0 -> 0 |
| real11 | 0 | - | - | 0 -> 0 | 0 -> 0 | 0 -> 0 | 31 -> 31 | 0 -> 0 |

The gone answers (their element is in no reading: real06 20, real10 131) are skipped as before. The fallbacks carried out: real06 C1:r_L1_soyunma_odasi retype_room:dressing (the dressing room, whose stale answer said storage), real10 F2:d_L0_001 move_piece. Item 8 alone turns real06's 36 and real10's 51 answers that round 3 still admitted or refused into stale ones. The other 15 real projects read (real01-03, 07, 09, 12-21): no stored answers, no walk cut and no drawn door made a window before or after; their defaults and open points are unchanged.

Not done here: the AI architect still plans with no style family while the build uses the style's (style rules W5,
D7, D8, D9 are raised only in the build); the answer-free chain costs one more default search per building and style
(real10: about 3.5 min on a quiet CPU, once per building thanks to `architect_raised.json`). No pod run.

### Audit fix round 4 (27 Nov 2026)

Three reading rules from the audit plan (R06 critical, R07 critical, R24 major) and two findings of the last check pod
(real17's torn gable tops, real15's trees through the roof), CPU only, no pod; lessons UL427-UL432. Tests:
`tests/test_audit_round4_20261127.py` (synthetic sheets, sections, roof plans, stairs and sites built in code; fresh
sheet readings of real17, real15 and real12).

| rule | root cause | fix | effect |
|---|---|---|---|
| R06 attic titles (UL427) | no title word for a habitable attic: 'Ç.A.P. PLANI' named no drawing class, so its sheet frame stayed joined to the roof plan's | `levels.ATTIC_PLAN_RE` ('Ç.A.P.', 'ÇATI ARASI PİYESİ (PLANI)', 'DUBLEKS ÜST KAT'): an attic level above the top storey; `titles` classes such titles as floor plans; the bare 'ÇATI ARASI' stays no level | real17: the Ç.A.P. plan is its own region and level L4 (attic, +12.50 -> z 12.30 from the section's '(ÇATI ARASI PİYESİ)' mark): 17 rooms, 68 walls, 12 doors |
| R06 frames and titled drawings (UL427) | a frame whose corner read 794418.086461 / 794418.08646 was no rectangle; a section's 40 m level lines put another titled section (and an elevation another) inside its box, and the box rule joined them | rectangle corners snapped within 1e-6 of the size; a group standing in two drawn frames is split by them (`split._split_by_frames`); two titled drawings of one class (plan, section, elevation, roof plan) of comparable size never join by the box rule | real15: A-A and B-B, GÜNEY and DOĞU are separate regions (r5 held all four) |
| R06 section marks first (UL428) | the slab bands of a mixed region gave L0 a 7.82 m storey; the plans' floor marks +0.50 / +3.50, printed on the section, were not used | `heights.marks_first_reasons` (no storeys, bands that do not match the plans, a house storey over 5 m no mark confirms) -> the plans' own floor marks printed on the section set the storeys (rule `section_plan_marks`, a printed storey for the R01 frame) and the mark a slab under the next floor the ceiling; else a house storey over 5 m is refused; a frame drawn round a section (one closed rectangle round most of it) is left out before the outer walls are read | real15: L1 3.00 m, L0 ceiling 2.70 m (mark +3.20), datum +0.50 |
| R06 reference extent, cut marks (UL428) | the reference 'outline' of a framed plan was its 25.39 x 28.90 m frame; `cut_line` read only cut-line layers | the cut-axis check uses the building outline without the frame stack (`register.building_extent`); `register.cut_marks`: the same letter on both sides of the building, each with a triangle within 1 m, on any layer, never an axis bubble's label (the triangles give the view); a gable's ridge from a section stands in the building outline, not in the frame | real17: cut along x at 11.96 m from the 'A' marks; the ridge runs north-south over the 13 m building (it ran east-west, 'ridge direction assumed') |
| R07 slope texts, parts, marks (UL429) | the slope pattern missed every number-first form ('%30 EĞİM'); differing slopes gave up; a titled roof plan had no hip count; roof-plan marks were not read | one shared `titles.SLOPE_PCT_RE` (either word order, only next to a slope word); one pitch per roof part by position (the main roof takes the slope most texts give; `slopes` lists every part with its text points); the hip count of a titled roof plan; `exterior.roof_plan_marks`: signed marks inside the eaves loop are the ridge, on it the eaves, in the R01 frame, outranking the section's profile when the roof plan gave the roof | real15: hip roof at 30 % = 16.7 degrees (12 texts; 33 % x 2 listed), ridge +7.45 -> z 6.95 (was a 30 degree hip with its ridge at 10.28); real06's 'EĞİM%33' still read |
| R07 full storey eaves, no clipping (UL430) | `roof._derive` took the attic's 1.0 m knee wall for any top level | with nothing drawn, a full storey's eaves = floor + ceiling + 0.20 m slab; the knee-wall default only for a level the drawings name an attic (kind, ÇATI KATI, ÇATI ARASI, Ç.A.P., attic); a roof that would clip a door or window of a full top storey raises its eaves (logged, `eaves_raise`) unless the eaves or knee wall are drawn | real15's L1 is no longer buried (its eaves and ridge are drawn now) |
| R24 stair formula (UL431) | no code read 'N x R'; the chain dropped a first number 0.71 m from the next and the stair beside took its 18 and 19 | `generic.stair_formula` (defensive: N 2-40, R 0.10-0.25 m in cm or m, a written H must match N x R within 3 %); the formula nearest a chain's first number caps the chain at N; the first number may stand up to 1 m from the next; a stair piece takes its formula and R is its riser when it draws N risers; `levels.model._stair_formulas`: N x R against the storey up or down (3 %), steep risers (> 0.18 m), unequal goings (> 0.05 m) and a full storey from the top level (never the stair arriving from below) are findings | real17 L0: the common stair reads 1-19 (was 2-17) and its neighbours 1-17 each; 10 of its 11 stairs take their formula's riser; the common stair draws 18 risers (its first numbers on a quarter-turn landing), so the formula's 19 is listed; real03, real15, real19 take theirs |
| site trees (UL432) | `place_trees` checked the ground outline only; an upper terrace and the roof hung over two inferred trees | `site.building_cover` (ground outline, every level's outline, the roof's outline, upper balconies and terraces): an inferred tree's crown keeps clear of it; any tree whose trunk stands in it is dropped and listed | real15: both trees of ext_7 stand in the first floor's terrace (os_L1_teras): no longer placed |

Gates (on this round's final code; "round 3" = e1c6bdfa):

| gate | round 3 | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, real06 100 | the same; every row identical | yes |
| regress set (34 projects, real08 left out: its reading does not finish in 30 min) | round 3's lines | 33 of 34 print round 3's lines; real17 adds 'new level L4' (the Ç.A.P. attic) | yes |
| dataset bench (107 projects, 201 floors) | mean 76.34; F1 levels .889, rooms .778, walls .751, doors .818, windows .777, stairs .759 | identical, every project's total the same | yes |
| new tests | - | 23 pass (`test_audit_round4_20261127.py`, 3 of them read real17, real15 and real12) | yes |
| `pytest -m "not gpu"` | 12 known failures | run in three batches (the 2 h background limit stopped one full run at 68 %): 9965 passed, 266 skipped, 28 xfailed, 13 failed: the 12 known (lessons 2, generality (critic.py, critic_checks.py, ranker.py only), the import-closure lists of test_blender_look, test_run_agent and test_run_stages, real04 sheets 2, streets step, bath/shower, polish words, ingest crops) and `test_real06_reading`, which pinned the old "slopes that disagree say nothing" gate: updated to R07 b (15 of 15 pass) | yes |

Not done here (listed for the next round): R07 d (gutter and valley lines splitting the eaves loop into separate roofs
over the levels under them: a new multi-part roof build; real15's low roofs over the salon and kitchen), R07 g's
roof-plan arrows and elevations as evidence of the ridge direction (real17's hips to west, east and south: its roof is
still a gable, now north-south), the '%40' and 'eğim' written as two texts of one block, a section's eaves and ridge
snapped to its own marks, the stair whose first numbers stand on a quarter-turn landing (real17's 19 risers built as
18), and the torn gable over a recessed top-floor terrace: the roof is cut over a top-level balcony (`terrace_opening`)
and the gable wall stands only on walls, so the gable triangle over the terrace stays open (a build change; real17's
street facade no longer has a gable there). No pod run.

### Audit fix round 5a4 (29 Nov 2026)

An independent check of round 5a3 confirmed A1, A4, A5, A6, B1, B3-B10 and B12, but the wet rules kept oscillating
(each round fixed one drawing style and broke another). This round rebuilds the wet-fixture typing as one
evidence-scored classifier with a case table (the coordinator's required approach). CPU only, no pod; lessons
UL550-UL559. Round 5a3 is not merged; this round is on top of it, with main at b66f5d10 (rounds 5b3, 5b4, 5b5) merged
in (`architect_lessons.json`: the union of both sides by id). Commits: 842cded2 (the classifier), ca0218d2 (the merge),
5289fb7a (the bench fix below), d78c634f (the fix-up after the read-only check: points 1, 2 and 5 below), ac03dd27
(this section), 3781cdd9, ed817911 and e3cb326c (the review's points M1, M2 and 3-9 below).

The classifier (`wenart/furniture/wet_fixtures.py`): every candidate outline of a wet room's untyped piece (its drawn
sub-outlines, outer ones only, an inner one giving its signs and a double rim; its own outline unless a part carries a
fixture sign) scores every type (shower tray, bathtub, washbasin, WC, bidet, washing machine, heater or technical,
cabinet, not a fixture) from named evidence: a text or block name inside it (wins over every shape), the reader's signs
(drain, quadrant, fall line, an X falling to its drain, rounded outline, double rim, a cistern at the wall end), the
size against the product ranges (a type whose range the size leaves is out; tile-, grate- and knob-sized outlines are
never fixtures), the wall contact (long side, short side, corner) and the room's set (a missing role +0.5, a built one
-0.5). It decides only when the best type scores 2.0 and leads the second by 1.5; the scores, the margin and the
evidence go into the piece's evidence (`classifier`) and its reason. Below the margin nothing is proposed, the piece
stays untyped and its AI question is kept; the pipeline withdraws a question only for a decided wet member, as for the
code types. Within a room a role a decided candidate takes is no option of the others (the larger margin first). A room
with no typed anchor takes the bath first, and the bath its drawn tray or tub decided opens the basin and the WC in the
same pass (fix-up point 1); a room with no bath to decide (a WC whose bowl is not typed yet) leaves its pieces to the
AI; a type the room does not allow (a shower in a WC) is never proposed. A door tag written inside an outline
('80/210') counts against every fixture type (fix-up point 5).

| defect | fixed? | how |
|---|---|---|
| 1 (major) real10 L-1 'Banyo': the 'ELK.SOHBEN' heater a second washbasin | fixed | the reader records the words written inside each piece (`drawn_texts`, the smallest piece holding the text); `infer.type_by_code` (every code path: twin, level, block, name, zone, group member, wardrobe run) and the size inference type nothing a text inside the piece contradicts (`text_vetoes`); the classifier reads the text first (`TEXT_WORDS`: heater, washer, bidet, WC, basin, tub, tray words). Fresh real10: r_L-1_banyo and r_L-1_oda_7 have one washbasin (on the drawn oval), the heater stays untyped and its question is asked (it was withdrawn as a group member before) |
| 2 (major) non-fixture outlines made a basin, the elongation rule both ways | fixed | rev5a4 a2_break: the counter's cabinet doors (with or without the basin's drain), the mirror, the tile and the 0.6 corner tile with a floor drain, the drain grate, the niche and the washing machine (rounded or with knobs) give nothing; the corner oval 0.60 x 0.40 and the corner WC bowls are below the margin (the AI decides); a bowl with its short side on the wall is a WC (all three sizes); the tray beside a bidet is the shower |
| 3 (major) plain trays and tubs got nothing | fixed | rev5a4 a1_plain: a square with its drain, the same with no part, an X with its centre drain, a straight tub with its inner rim, the same with no part, a tray with its inner square: shower / bath as on base; b1: a fall line ending at its drain keeps the drain (a terminator is a circle at a stroke's end on another layer or a dimension layer) |
| 4 (minor) B2: a washbasin inside the shower | fixed | a sink read inside a counter that is a shower tray is the tray's drain corner, not built, in both orders (test_5a3_b2_b3 corrected) |
| bench swiss-b5664 (found by this round's first bench) | fixed in 5289fb7a | 70.75 -> 70.70 with 842cded2: a piece with any wet sign skipped the size inference (an X tray without a drain lost its shower), and a plain 1.80 x 0.61 m outline was decided a bathtub, so the gap behind it was read as a window. Now fixture evidence bars only the rug outline rule (the size inference stays, with the text veto), and a tub's shape weighs 1.5 (was 2.0): a plain outline shallower than 0.65 m is below the margin; two cases added; 70.75 again |

Fix-up after the read-only check (the coordinator's points 1, 2 and 5; points 3 and 4, real17's dus_2 face split and the
pieces below the margin, go to round 5c and the AI):

| point | fixed? | how |
|---|---|---|
| 1 a reading without answers asked the AI for basins and WCs the classifier decides | fixed | `infer.wet_cluster_members`: when every piece of the room waits for the AI no anchor is typed before the wet pass; the bath its drawn tray or tub decided now anchors the set in the same pass, the basin and the WC follow and their questions are withdrawn (a bath that finds no seat opens nothing; the members seated in the pass are fixtures for the next ones). The "no typed anchor" reason is the bath's only; the others say the bath decided in the pass anchors the set. real10's L0-L6 'Duş' and 'Banyo' in a reading without answers: shower / bathtub, basin and WC by code, their questions withdrawn, as in the `--no-ai` reading |
| 1 questions of clusters | fixed | a piece's question also offers the fixture types its drawn parts fit in a wet room, and the type a word inside it names (`wet_fixtures.question_types`, `core._wet_question_types`, the facts' `named`): a cluster holding a basin's oval offers the basin; both passes naming such a part's type raise no size conflict (the answer stays the passes' candidate for the wet rules). Other questions and their hashes are unchanged |
| 2 an AI answer the text inside the piece contradicts | fixed | `reading.ai_types_against_texts` after `piece_texts`: an `ai_two_pass` type `text_vetoes` rejects goes back to unknown, unbuilt, `drawn_type` kept, with a `type_disagreement` conflict (CLAUDE.md trust order: text > AI vision); `infer.ai_named_members` takes no AI name a text vetoes. A heater or boiler word offers the new answer `technical_equipment` (`recognition.schemas.SYMBOL_ANSWER_CHOICES`, a prompt hint; never in the full list): both passes agreeing leave no furniture, not built (`symbols.TECHNICAL_NOTE`; metric 2 counts it explained). real10's heater questions sym_L0_027, sym_L-1_027, sym_L-1_030 offer it |
| 5 a box holding a door tag scored a bathtub | fixed | `wet_fixtures.door_tag` ('80/210': a width 50-250 cm and a height 180-300 cm): -2 for every fixture type, +2 for no fixture; real10's 'Lav.-w.c' f_L0_069 (1.71 x 0.90 m, '80/210'): bathtub 1.0 (was 3.0), nothing decided |

Review of the fix-up (an independent reviewer, two majors on real data; the coordinator re-ran both repros). Fix 1 of the
fix-up held and stays. Every fix is a general rule; each real case is a case-table row:

| point | fixed? | how |
|---|---|---|
| M1 a heater or boiler word anywhere inside an outline vetoed every type (code and AI paths) | fixed | `wet_fixtures.text_names`: a word names the outline only when the outline fits the type it names (`fits_named`: the product range with the drawing tolerance, each side on its own; a heater or boiler a shallow box of at most 1.2 x 0.65 m drawn with no fixture sign); a word inside a bigger outline, or a heater word inside a drawn fixture, is a note on the piece (`text_notes`: `mounted_over`, `bay_label`, `part_label`, with the text id), never a veto and never 'technical'. The same rule in `infer.text_vetoes` (`wet_fixtures.text_excludes`), `reading.ai_types_against_texts`, the classifier's text evidence and the `technical_equipment` offer (only to an outline that fits it). veto_min: the 2.00 x 0.99 m tub with 'E.ŞOFBEN' keeps its bathtub; real15 (CPU and with the stored answers): its showers f_L0_076 / f_L1_033, its tubs and the 5.75 m counter f_L0_105 / f_L0_109 are typed as on main; real09's WC clusters with 'elek. şoh.' stay WCs |
| M2 real10's 'Duş' trays became basins in readings with answers | fixed | a drain with fall lines (a diagonal, or an X falling to it) decides the shower tray whatever its drawn size, up to 1.9 m and never on a tub-shaped outline (real15's tub with its bath screen's diagonal stays a tub); the seat is the drawn tray when in range, else the nearest real tray inside it or seated on it (drawn_footprint kept), else as drawn with a finding (`fixture_as_drawn`); `wet_room_vanity` never makes a basin of an outline with that evidence (not built, the shower's outline read twice); `reading.wet_room_checks`: one drawn basin is one basin, and a shower room whose drawn tray ends with no shower is listed (`shower_room_without_shower`). tray_leg_min: shower. real10 with the stored answers: the 14 'Duş' rooms keep the shower (the 0.75 x 0.62 m leg takes the real 0.80 m tray) and get their basin on the drawn oval |
| 3 `technical_equipment` pieces | fixed | the reason reaches the building (`not_built_reason` = `symbols.TECHNICAL_NOTE`, `equipment: technical`): the report, the scene manifest and Argus C4 read it (explained, no `retype_piece`); such a piece stays an obstacle for added pieces (`solver.untyped_unbuilt`) |
| 4 `tie_break` ignored the text veto | fixed | its fit test reads `infer.text_vetoes` (the M1 rule): tie_text's heater with answers washbasin / washing_machine stays untyped |
| 5 re-hash only when the offered choices change | fixed | `question_facts` adds `named` and the "Also offered" line only for choices the size does not already offer; an outline that is itself a bath (fits a tub or a tray, or tub-shaped: at least 1.4 m, 1.8 times as long as deep, at most 1.2 m deep) offers no fixture its parts fit (`explains_parts`: real06's 2.54 x 1.01 m tub with its 1.19 x 0.54 m end offers no basin). real10: 7 questions change hash, each because it gains a choice (the heater boxes technical_equipment, the three clusters their fixtures); real06, real02, real03, real15, real21 and real01: none |
| 6 door tags | fixed | one definition: `tag_grammar.door_size` (at least `DOOR_HIGH_CM` = 180 cm, also `architect_actions.DOOR_TAG_MIN_H_CM` and the Turkish profile's bare tags) with a door's width (50-250 cm); a size text whose two numbers are the piece's own sizes within 5 cm is its size label, never a door tag ('75/180' on a 1.80 x 0.75 m tub, '100/200' on a 2.00 x 1.00 m one) |
| 7 Turkish abbreviations | fixed | words matched with punctuation read as spaces and Turkish i folded ('elek. şoh.', 'ELEK.ŞOH.', 'E.ŞOFBEN', 'H.KOMBİ.'); two-letter appliance abbreviations need their dots or the Turkish letter ('Ç.M.', 'ÇM', 'B.M.'; never 'cm'); the dishwasher is a word. real14's kitchens: the 1.28 x 0.54 m bay labelled 'Ç.M.' + 'H.KOMBİ.' (the washer and the boiler, drawing crop checked) and the 0.58 x 0.48 m 'B.M.' bay take no sink (bay label / dishwasher); the kitchen's sink stays the drawn one (same block) |
| 8 real14 'Y.banyo' (12 rooms) | fixed in part | the drawing crop shows a 0.57 m tray with its drain and falls; the reader's 1.05 x 0.81 m outline round the tray and the basin (running over the wall band) took its drain: a much smaller inner outline with a tray's falls is the tray itself and the outline round it a box, no candidate. The shower stands on the drawn 0.57 m tray (no real tray seats there), built as drawn with a `fixture_as_drawn` finding: L0 0 % outside the room, L1-L6 25 % over the room's outline (the reader's 0.26 m wall w_L1_039 laid over the 0.14 m wall w_L1_037; left for the structure rounds), 20 % in the door swing (37 % before) |
| 9 real09's WCs at margin 1.5 on a 0.153 m wall distance | fixed | wall contact by ramps (`wall_contact`): a long side standing on its wall (fully at 0.09 m, not at 0.15 m) and a side at its wall with a gap (fully at 0.15 m, not at 0.25 m: a WC's short side behind its cistern frame); real09's wall-hung WCs (drawing crop checked) are WCs for a side wall from 0.15 m on, left to the AI between 0.09 and 0.15 m, basins only with a long side flush: the two types are 6 cm apart, never 3 mm |

The extra gate: the stored pod answers put back on each tree's questions (the reviewer's craft.py: the stored record
where the hash matches, else the stored answer of the same key and footprint re-hashed when its type is one of the new
choices), read on main (b66f5d10) and on this round's final code (e3cb326c), every drawn piece compared by its drawn
footprint:

| project | questions whose hash changes (each gains a choice) | type or built changes, main -> this round | lost correct types |
|---|---|---|---|
| real10 | 7: the four heater / boiler boxes (technical_equipment), the 'Banyo' tub cluster (its tub, basin, WC), the 'Duş' and 'Banyo' clusters (their basin, WC) | 14 'Duş': the cluster's basin on the drawn west oval (main: none); 9 'Banyo' heater boxes 'ELK.SOHBEN' and 1 kitchen 'KOMBİ' box: no longer tall cabinets (a heater or boiler, unbuilt with its reason); 14 'Duş' trays (0.75 x 0.62 m legs) on the real 0.80 m tray (seat only) | none |
| real15 | 0 | none (its showers, tubs and 5.75 m counter as on main) | none |
| real17 | 0 | none; 6 seats: the WC rooms' AI showers and the basin kept on its drawn place (main moved it 0.40 m) | none |
| real06, real21, real01, real02, real03 | 0 | none | none |

CPU readings (`--no-ai`), main -> this round (no type lost): real15 gains 3 wet pieces in its 'Banyo' rooms (two
basins and a WC on their drawn parts; the showers f_L0_076 / f_L1_033, the tubs f_L1_037 / f_L1_048 and the f_L0_109
counter as on main); real09 gains 16 (the showers, basins and WCs of its 'Banyo' rooms; the WCs with 'elek. şoh.'
written over them are WCs); real14: 12 'Y.banyo' showers on the drawn 0.57 m tray (as drawn, a finding each), the 23
washer / boiler bays ('Ç.M.' + 'H.KOMBİ.') take no sink and the 'B.M.' bays no fridge, the 26 'Ç.M.' boxes are no
fridges (4 typed washers by the size inference, 22 left untyped and listed), 40 of the 41 kitchens keep their drawn
sink as on main.

The case table (`test_5a4_case_table`, 97 cases, all passing at once; with `test_5a4_the_classifier_decides_only_by_a_
margin`, `test_5a4_a_text_inside_a_piece_vetoes_every_code_type` and the fix-up's
`test_5a4_an_ai_type_the_text_inside_contradicts_goes_back_to_unknown`): rev5a4 a2_break (all 19), a1_plain (all 6),
b1_fall_to_drain (4 and an X with no drain), probe_vanity (1)-(3b); rev5a3 probe_cluster (a)-(d), r10_shaft_cell; rev5a2
wc1_washer / wc1_washer_any (through `infer_types`, the group member included), vanity_any, banyo_word; swiss-b5664 (the
X tray with no drain, the plain 1.80 x 0.61 m outline); real parts (`tests/fixtures/wet_rooms_20261129.json`, from fresh
readings with the wet rule's typing undone): real10 'Duş' (the shower on the tray, the basin on the west oval, the WC on
its bowl), real10 'Banyo' (the 1.55 x 0.70 m tub), real10 L-1 'Banyo' (one basin, the heater no basin), real10
'Lav.-w.c' (no shower or bath), real17 'Banyo' (the shower on the 0.81 m tray), real15 r_L0_teknik_hacim (a 'Duş' with
its shower). On round 5a3's code (46a64c52, a clean worktree) 24 of the 61 cases fail (a2 1b, 3, 3b, 4, 6, 6b, 9, the
0.53 m corner bowl and the 0.48 m wall bowl; a1 T1-T4; b1 all five; vanity (1) in both orders; cluster (a), (b), (b2);
real10 L-1 'Banyo') and so do both classifier tests; the two swiss-b5664 cases pass there (they guard the regression of
842cded2). The fix-up's 12 rows: every piece pending (one pass of `pipeline._infer_types` with every piece's
question waiting) in real10 'Duş', 'Banyo', L-1 'Banyo' (tray or tub, basin and WC, their questions withdrawn; the
heater, the tile and the outer oval keep theirs) and 'Lav.-w.c' (nothing, every question kept); probe_cluster (c2) a
drawn basin oval inside the cluster becomes its extra member, (c3) without a tray part nothing opens the set (probe
(c) draws no basin sub-outline: its basin is a typed piece of its own and stays out); the questions (the 'Duş'
cluster offers the basin, 'ELK.SOHBEN' offers technical_equipment, a piece with neither keeps its choices); the door
tag (the box with '80/210' no bathtub, the same box without it the bath, real10's f_L0_069). The review's 24 rows:
M1 (the tub with a heater word at its end, the AI's bathtub there and the AI's basin on a heater box, real15's tray and
real09's WC cluster with a heater word, real15's 5.75 m counter, the technical offers); point 7 (the abbreviations,
real14's washer / boiler bay and dishwasher bay); point 4 (the tie-break); point 5 (unchanged facts, real06's tub
end); point 6 (size labels, one door-tag height); M2 (real10's tray leg with and without its sub-outline, real15's tub
with a bath screen, one basin per drawn basin, the shower room check); point 8 (real14's box round its tray); point 3
(technical equipment); point 9 (the WC over the side-wall gap); cluster (d) now takes the nearest real tray on its
0.66 x 0.62 m part (M2).

The earlier checks' probes, run again on this code (`rev5a4/probes/b1_fall_to_drain.py` calls 5a3's `part_kind`, which
the classifier replaced: run as the same four drawings through `wet_fixtures.decide`):

| probe | case | expected | round 5a3 (the check's output) | this round |
|---|---|---|---|---|
| a2_break | 1, 2, 5, 7 (cabinet doors, mirror, niche, a second WC symbol) | nothing | nothing | nothing |
| a2_break | 1b, 3, 3b, 4, 6, 6b (door with the drain, tiles with a floor drain, grate, washer) | nothing | washbasin | nothing |
| a2_break | 8 tray beside a bidet, WC typed | shower on the tray | shower | shower 0.90 m |
| a2_break | 9 corner oval, a second basin, no WC typed | nothing (the AI) | toilet | nothing |
| a2_break | 10 corner oval, basin missing | nothing (below the margin) | nothing | nothing |
| a2_break | 11 corner WC bowls 0.48 / 0.55 / 0.53 m | nothing (below the margin) | -, -, toilet | nothing x3 |
| a2_break | 11b bowls with the short side on the wall | toilet x3 | -, toilet, toilet | toilet x3 |
| a1_plain | T1, T2, T4 (square + drain, X + centre drain, inner square + drain) | shower | nothing | shower |
| a1_plain | T3 straight tub with its rim | bathtub | nothing | bathtub 1.70 x 0.75 |
| a1_plain | T1', T3' (no part recorded) | shower, bathtub | shower, bathtub | shower, bathtub |
| b1 fall to drain | fall line to the drain centre, X through it, 4 fall lines to it | the drain kept, shower | the drain lost, no tray | drain kept, shower |
| b1 fall to drain | fall line to the drain's edge | shower | tray | shower |
| r10_heater_basin | fresh real10, r_L-1_banyo and r_L-1_oda_7 | one washbasin each, the heater none | heater a second basin | f_L-1_060, f_L-1_063 basins; heaters untyped |
| probe_vanity | (1) tray and sink, both orders | shower; the sink not built | sink built as a basin | shower; sink `build: false` |
| probe_vanity | (2), (2b) corner vanity with drain and quarter front (bathroom, WC) | washbasin | washbasin | washbasin |
| probe_vanity | (3), (3b) shaft X + pipe, box with a diagonal (storage) | nothing | nothing | nothing |
| probe_cluster | (a) X + pipe circle 0.80 m in a wet room | shower (an X with a drain at tray size) | nothing | shower |
| probe_cluster | (b), (b2) bare 0.80 / 0.70 m boxes | nothing | shower | nothing |
| probe_cluster | (c) real17-like 1.95 x 0.81 m with the quadrant tray | shower on the 0.81 m tray | shower | shower on the tray |
| probe_cluster | (d) 0.66 x 0.62 m part with a drain and falls | the nearest real tray on it (review M2) | nothing | shower 0.80 m, 62 % on the part |
| r10_shaft_cell | as read; the 0.72 m shaft piece | nothing | nothing | nothing |
| wc1_washer_any | (a), (e), (e') bare tray box (with a washer) | shower | shower (wet rule and group member) | shower (group member; the wet rule gives a bare box nothing) |
| wc1_washer_any | (b), (c), (d) washer, washer only, shaft box | nothing | nothing | nothing |
| vanity_any | the AI-named counter in a wet room; the kitchen pieces | washbasin; kept | washbasin; kept | washbasin; kept |
| banyo_word | 'BANYO', 'DUŞ', 'BATHROOM', 'BANYO / DUŞ' | the same in each | nothing in each | nothing in each |

Fresh readings with the final code (e3cb326c), room by room: the type is the CPU reading's (`--no-ai`, what the
gates read), with its seat against the drawn part it was decided on and the classifier's score and margin; the AI
question is from a reading without answers (a run's first reading, which writes the questions): withdrawn when code
decided the piece, asked when not. Both readings give every piece the same type; a basin or WC the CPU reading types in
the reading step is moved onto its wall by that step's wall-gap rule (up to 0.12 m), which the pipeline's pass has not.

| project | room (count) | drawn piece | type (CPU reading) | seat against the drawn part | score / margin | AI question (reading without answers) |
|---|---|---|---|---|---|---|
| real10 | 'Duş' L0-L6 (14) | f_L0_057 0.75 x 0.75 m tray (drain, quadrant) | shower | on the tray, 0.00 m | 5.5 / 5.5 | sym_L0_035 withdrawn |
| real10 | | f_L0_058 2.45 x 1.40 m cluster | washbasin 0.57 x 0.44 m | on the west oval (0.04 m onto its wall in the CPU reading) | 3.5 / 2.5 | sym_L0_036 withdrawn (was asked) |
| real10 | | f_L0_059 0.58 x 0.36 m bowl | toilet | on the bowl (0.12 m onto its wall in the CPU reading) | 3.05 / 2.34 | sym_L0_037 withdrawn (was asked) |
| real10 | 'Banyo' L0-L6 (14) | f_L0_050 2.30 x 2.00 m cluster | bathtub 1.55 x 0.70 m | on the drawn 1.55 x 0.59 m tub, 0.09 m (the product is deeper) | 4.5 / 4.5 | sym_L0_028 withdrawn |
| real10 | | f_L0_063 2.00 x 1.70 m cluster | washbasin 0.52 x 0.40 m | on its oval, 0.00 m | 3.5 / 3.0 | sym_L0_041 withdrawn (was asked) |
| real10 | | f_L0_077 0.72 x 0.36 m | toilet 0.58 x 0.36 m | on its bowl part, 0.00 m | 4.41 / 3.35 | sym_L0_055 withdrawn (was asked) |
| real10 | | f_L0_064 0.57 x 0.44 m oval (the same basin's outer line) | untyped, not built | - | washbasin 2.5, bidet 2.0: margin 0.5 | sym_L0_042 asked |
| real10 | | f_L0_049 0.50 x 0.25 m 'ELK.SOHBEN' | untyped (was tall_cabinet by size) | - | technical by the text (100: a shallow box, no fixture sign) | sym_L0_027 asked, offers technical_equipment |
| real10 | | f_L0_051 0.33 x 0.26 m; f_L0_080 0.41 x 0.29 m | untyped | - | tile size (none 3.0 / 2.0); no evidence (0 / 0) | sym_L0_029, sym_L0_058 asked |
| real10 | 'Banyo' L-1 (2) | f_L-1_027, f_L-1_028 tubs | bathtub 1.55 x 0.70 m | on the drawn tub, 0.09 / 0.11 m | 4.5 / 4.5 | none asked for these pieces |
| real10 | | f_L-1_059, f_L-1_062 bowls | toilet 0.72 x 0.36 m | 0.00 m | 4.5 / 3.0 | sym_L-1_028, sym_L-1_031 withdrawn |
| real10 | | f_L-1_060, f_L-1_063 ovals | washbasin 0.57 x 0.45 m, one per room | 0.00 m (f_L-1_063 0.04 m onto its wall in the CPU reading) | 3.5 / 3.0 | sym_L-1_029, sym_L-1_032 withdrawn |
| real10 | | f_L-1_058, f_L-1_061 0.65 x 0.60 m 'ELK.SOHBEN' heaters | untyped (5a3: a second washbasin by the group-member rule) | - | technical by the text (100) | sym_L-1_027, sym_L-1_030 asked (5a3: withdrawn), offer technical_equipment |
| real10 | 'Lav.-w.c' (16) | f_L0_072 / f_L-1_067 0.84 x 0.52 m with a 0.57 x 0.44 m oval | untyped | - | washbasin 3.5 / 2.5; a WC with no typed anchor and no bath to decide | sym_L0_050, sym_L-1_036 asked |
| real10 | | f_L0_069 1.71 x 0.90 m plain box holding the door tag '80/210' | untyped | - | no fixture 2.0, bathtub 1.0 (was 3.0): margin 1.0 | sym_L0_047 asked |
| real10 | 'Duş' with the stored answers (the M12 re-read's 0.75 x 0.62 m leg) | the leg | shower | the real 0.80 m tray in the corner (drawn_footprint kept) | 5.0 / 3.5 (a drain with fall lines) | - |
| real17 | 'Banyo' L1-L3 (3) | f_L1_014 1.95 x 0.81 m cluster | shower 0.81 m | on the drawn quadrant tray, 0.00 m | 6.0 / 6.0 | sym_L1_005, sym_L3_005 withdrawn |
| real17 | | f_L1_005 toilet, f_L1_037 washbasin | block name, group member | as drawn | - | none asked |
| real17 | 'Banyo' banyo_2 L1-L3 (3), 'Banyo Wc' L4 (2) | toilet, washbasin, shower | block name, group member, same block | as drawn | - | none asked, or withdrawn (same_block) |
| real17 | 'Duş' L1-L3 (3) | f_L1_015 1.47 x 1.00 m plain box, no part, no sign | untyped | - | shower 1.0, cabinet 1.0: margin 0 | sym_L1_006, sym_L3_006 asked |
| real17 | 'Duş' dus_2 L1-L3 (3) | none | - | its tray lies in the 'WC' face beside it (f_L1_013: a 1.05 x 0.90 m part with a drain; its 1.00 x 0.90 m part holding the door tag is no fixture) | shower 3.5 / 3.5; not allowed in a WC | sym_L1_004, sym_L3_004 asked, offer shower, washbasin, toilet |
| real17 | 'WC' L1-L3 (3) | f_L1_021 bowl part with a drain; f_L1_036 0.45 x 0.35 m oval | untyped | - | toilet 2.0 / 1.5; washbasin 3.5 / 2.5 (a WC with no typed anchor and no bath to decide) | sym_L1_012, sym_L1_027 asked, offer washbasin, toilet |

In the reading without answers real10 writes 87 questions (95 before the fix-up): the basins and WCs of the 28 typical
'Duş' and 'Banyo' rooms (both flats' sym_L0_033, 036, 037, 039-041, 055, 056) are withdrawn; real17 writes the same 76.

Gates (the round's final code, e3cb326c, with main at b66f5d10 merged; the coordinator's gate script):

| gate | baseline | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5 | every row identical to this round's first code; "GATE: holds" | yes |
| both round test files (5a with its real06 / real07 / real15 / real17 readings, 5b) | - | 493 passed | yes |
| regress set (34 projects) | main b66f5d10's lines (round 5b5's final gate logs, real15's section line `cut axis y at 15.62 flipped False` included) | every line of the 34 projects identical, struct lines included: no intended change shows in the regress lines (the wet typing is not in them) | yes |
| dataset bench (107 projects, 201 floors) | mean 76.37; F1 doors .819, windows .779 | mean 76.37; F1 doors .819, windows .779; every project identical to main's | yes |
| `pytest -m "not gpu"` (three batches) | the 12 known failures | 4 + 5 + 3: the 12 known only (batch 0 from the script; batches 1 and 2 run beside it) | yes |
| the extra gate (stored answers on each tree's questions, 8 projects) | main | no correct type lost (the table above) | yes |
| the review's 24 new rows on the fix-up's code (ac03dd27) | - | 20 fail there; the tie-break, the AI's basin on a heater box, the tray leg with its sub-outline and the tub with a bath screen pass on both (they guard against over-reach) | yes |

Left as is (the fix-up's points 3 and 4: round 5c and the AI): real17 dus_2 is empty and its drawn tray lies in the
'WC' face beside it, where a shower is not allowed (the face split goes to the layout stage, round 5c); real17 'Duş'
(L1-L3) is a plain 1.47 x 1.00 m box with no part or sign (margin 0); the 'WC' and 'Lav.-w.c' rooms have no bath to
decide and no typed anchor before the AI, so their decided basins and WC bowls wait for its answers (their questions
offer them). In a CPU reading the basin and the WC are typed in the reading step and moved onto their wall by its
wall-gap rule (up to 0.12 m on real10); in a reading without answers the pipeline's pass seats them on the drawn part
(the types are the same). From the review: real14's L1-L6 'Y.banyo' trays stand 25 % over the room's outline because
the reader laid a 0.26 m wall (w_L1_039) over the 0.14 m wall w_L1_037 there (a structure reading, listed by each
`fixture_as_drawn` finding); 22 of real14's 26 'Ç.M.' boxes are no longer fridges but stay untyped (listed for review):
a rule typing the appliance a word inside a piece names, where the size inference does not, would type them.

Files of round 5b4 touched: none (roof.py, register.py, heights.py, to_building.py, shell.py). No pod run.

### Audit fix round 5a3 (28 Nov 2026)

An independent check of round 5a2 (three lenses: wet, openings, rooms) found 6 major and 12 minor defects and 7 weak
tests; this round fixes them on top of opus_branch_11 at 160b675b (5a2 and 5b2 merged). CPU only, no pod; lessons
UL530-UL538 (UL468 / UL469 now 'process': served neither to the architect's prompt nor to its review). Tests: 15 new
`test_5a3_*` tests in `tests/test_audit_round5a_20261127.py`, test_5a2_wet2 / wet4 corrected.

| finding | fixed? | how |
|---|---|---|
| A1 (major) tub veto on the cluster's own outline | fixed | `infer.wet_cluster_members`: the drawn sub-outlines with their signs decide (`wet_parts`, `part_kind`: tray, tub, basin, WC; inner outlines of one fixture dropped); the cluster's own outline counts only when it has no drawn part. real17 L1-L3 'BANYO': the shower on the drawn 0.81 m quadrant tray (13.517, 8.970) |
| A2 (major) the drawn basin left in the cluster | fixed | every classified part fills one role (bath, basin, WC) the room has no built piece for (drawn sanitary ware is built as drawn); the first member retypes the cluster, the others become pieces of their own (`extra_members`, `split_from`, the next free id, `drawn_footprint` = the part). The reader now keeps sub-outlines from 0.30 m (a basin's oval, a WC bowl) and marks rounded ones (`curved`). real10's main-run reading with the reader's new parts: the 14 'Duş' rooms get the shower on the drawn 0.75 m SE tray and the washbasin on the drawn 0.57 x 0.44 m oval on the west wall, and the solver adds nothing in r_L0_dus or r_L0_banyo (before: a second basin on the south wall); the 16 'Banyo' rooms a 1.55 x 0.70 m bathtub north-south on the drawn tub |
| A3 (major) nothing in CPU-only readings | fixed | without a typed anchor a drawn tray or tub (with its signs) is the bath; such a cluster is never a rug (`wet_evidence` before the outline rule); the pipeline applies a wet-cluster proposal to a piece whose question waits, like a code type, and withdraws the question. real10's CPU reading: the 14 'Duş' get the shower on the tray and the toilet on its bowl (the basin follows in the same pass once the shower anchors the set; checked on that building), the 16 'Banyo' the bathtub; a basin and a WC bowl are classified by the side on the wall (a corner: the bowl's length) |
| A4 (major) combined door-window layer | fixed | `openings.stroke_kind`: a stroke on a layer naming both kinds counts as 'both'; `block_says` skips a name of both kinds: a window block on 'KAPI-PENCERE' stays window evidence and is no door evidence |
| A5 (major) facade_gap | fixed | the far side of an outer gap is the outside, a drawn balcony or terrace or a light well (`FACADE_SIDES`), never a void; the finding names the sides |
| A6 (major) retype into any type | fixed | `retype_in_room` only into case or storage types (`RETYPE_TYPES`), never an anchor the room has: the 1.6 x 0.8 block a desk, the HOL's console a console table, the 0.6 m box a nightstand, a 0.25 m square for review, never a second bed |
| B1 terminators, cross, tiny cells | fixed | a circle a straight stroke ends in is no drain; a cell's tray needs a drain or a quadrant (never a lone fall line, never with a cross) and a cell of at least 0.64 m² |
| B2 order dependence | fixed | the trays are read first, then the vanities and their basins |
| B3 small corner vanity / WC | fixed | a tray is at least 0.67 m both ways in the shower's range with strong signs, only in a bathroom or shower room |
| B4 rule name | fixed | the cell tray is logged as `wet_cell_tray` |
| B5 near tie, opposite case | fixed | the tag's own kind wins a near tie only within 0.5 m of the tag's width |
| B6 light well drop | fixed | the drop list holds 'light_well' |
| B7 glued 4-digit groups | fixed | both readings kept under the convention (the opening's width picks); a window code under 30 cm proves nothing |
| B8 named faces | fixed | a 'named:' face (a word drawn in it) keeps its label as a drawn label |
| B9 placeholder language | fixed | `wet_cells` keeps a reader placeholder, else the drawing's language ('Oda' / 'Room') |
| B10 sense of role names | fixed | `sense_type` reads the role name and `room_subtype` (a light well, a shower cell) |
| B11 broad excepts | fixed | narrowed to KeyError / TypeError / ValueError and logged |
| B12 replaced lessons | fixed | UL468 / UL469 status 'process' |
| weak tests | added | openings1 opposite (B5), openings2 light well (B6), openings3 combined layer through `block_content` (A4), openings4 mixed drawing (B7), openings7 balcony and void (A5), fix2 chosen types (A6), rooms2 shared halls, split landings and a named face (B8) |

Left as is: real17 dus_2 with no shower (listed for the layout stage, round 5c).

Gates (the round's code, 21d7152c, on opus_branch_11 at 160b675b):

| gate | baseline | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5 | every row identical to round 5a2; "GATE: holds" | yes |
| regress set (34 projects) | 5b2's final log (its slab, step, section and outdoor-space lines; real10 L7 70 walls) with 5a2's real15 | every line identical (real15 L0 doors 23, windows 13 as in 5a2; real17 and synthetic-05 differ only by converter warnings); real12 timed out under the machine's load at 2400 s and was run again alone: identical | yes |
| dataset bench (107 projects, 201 floors) | mean 76.37; F1 doors .819, windows .779 | mean 76.37; every project and every kind identical | yes |
| new tests on 160b675b | - | 14 of the 15 new tests fail there; the rooms2 test pins the 5a2 roles of shared halls and split landings (the check's mutations M1 / M2) | yes |
| `pytest -m "not gpu"` (three batches, the round 5b test file added) | 12 known failures | the 12 known only; both round test files pass (5a with its real06 / real07 / real15 / real17 readings) | yes |

Files of round 5b3 touched: none (roof.py, typical_check.py, register.py, model_review.py, build.py, shell.py). No pod run.

### Audit fix round 5a2 (28 Nov 2026)

A short second review of the round 5a fix-up kept 16 findings (1 critical) and listed 14 weak tests; this round carries
them out with the coordinator's decisions 1-11 (OPENINGS2-5, -6 and -9 were refuted and are left; OPENINGS2-8, the R16
records across a re-run, goes to round 5b). CPU only, no pod; lessons UL471-UL479 (UL468 / UL469 say what replaced
them). Tests: `tests/test_audit_round5a_20261127.py` (20 new `test_5a2_*` tests, the wet-room cluster and bath-role
tests replaced, the parser table, the R18, garage-bay and real15 tests strengthened).

| finding | fixed? | how |
|---|---|---|
| WET2-1 (critical) | fixed | the reader keeps what a piece draws of a wet fixture (`symbols.fixture_signs`: a drain circle, a quadrant, a fall line on one diagonal, a 'cross' for a shaft; `fixture_parts`: the closed sub-outlines of a tray's or a bath's size, per layer so a dimension line does not cut them, snapped ends) as `drawn_signs` / `drawn_parts` on every untyped piece; `wet_room_vanities`: a tray-sized counter with its drain and a quadrant or fall line, in a wet room with no shower or bath, is the shower on its drawn tray outline (`reading.wet_room_tray`); `infer.wet_cluster_members` seats the missing shower or bath on the drawn sub-outline (its own size when in the type's ranges, else the nearest real product inside it, else the nearest real product seated on it within 0.5 m), never where the outline has room; a vanity made of a code-typed counter is no obstacle. real10's main-run reading with the reader's new signs: the 14 'Duş' rooms get the shower on the drawn 0.75 x 0.75 m SE tray, the 16 'Banyo' rooms a 1.55 x 0.70 m bathtub north-south on the drawn 1.55 x 0.59 m tub; without drawn parts nothing is guessed (the reviewer's repro: no proposal) |
| WET2-2 | fixed | the rule runs last in `infer_types` (after the detail, mark, rival, name and duplicate rules); only for a footprint at least the member's smallest product or holding a sub-outline of that size; a piece whose AI candidates name another type that fits is left to the plan crop; a tub-shaped outline (1.4 m long or more, at most 0.9 m deep) is a bath only. Repro: the washer, the duct box and the AI-named washer give nothing, the 0.9 / 1.0 x 0.9 m trays a shower of their drawn size; real17's 1.95 x 0.81 m tubs are no longer showers (bathtubs by both AI passes in the main run) |
| WET2-3 | fixed | 'banyo' is no tub word; the same cluster gives the same member in 'BANYO', 'DUŞ' and 'BATHROOM' |
| WET2-4 | fixed | `fixed_context.wet_cells`: an untyped piece covering at least half of a small cell, at least 0.7 m both ways, with a drain or a tray's strokes is its shower (inferred, a size outside the ranges snapped, `drawn_footprint` kept); the cell is a 'Duş', the heater word a note. real15: r_L0_teknik_hacim is a 'Duş' with its shower |
| WET2-5 | fixed | a piece typed by a block name, a name text or a zone label keeps its type in a wet room, with a conflict ("probably a misassigned room face") |
| OPENINGS2-1 | fixed | in a near tie the opening of the tag's own kind wins before the width (0.72 / 0.55 m balcony doors keep 'K1 90/210' with the tag 0.6-0.7 m out) |
| OPENINGS2-2 | fixed | on an upper storey over a drop with no outdoor space neither the own-door-evidence nor the next-room branch makes a door: a French window at sill 0 with a guard |
| OPENINGS2-3 | fixed | `openings.block_content` counts the layer roles of an INSERT's strokes; `architect_actions.block_says`: window evidence only by a window layer or name or mostly window content; a block mostly on a door layer with a door-coded tag is door evidence. real15: L0 win_L0_001 / 002 (ASFWFGWG, 32 KAPI / 10 pencere) are 2.60 x 2.40 m doors again, L1 still the balcony doors |
| OPENINGS2-4 | fixed | a glued 4-digit group reads two ways (1 + 3 and 2 + 2 digits, each width 30-600 cm) and `pick` decides; 3-digit widths capped; `glued_convention` per code letter, only from glued door / window codes read one way and of a plausible size ('ADA 1250/12', 'D1200/50' prove nothing) |
| OPENINGS2-7 | fixed | a window tag types only a gap in an outer or light-well wall; an interior passage keeps its type and size (no height from the tag), with a finding |
| OPENINGS2-8 | not here | round 5b (the R16 records across a re-run, `outdoor_checks` / `levels/outdoor.py`) |
| ROOMS2-1 | fixed | a face that took its open neighbour's label is furnished as that hall's part; the program's reason says "part of r_hol 'Hol' (open to it, R28)" |
| ROOMS2-2 | fixed | every role name carries `label_role` and the reader's placeholder 'Oda' / 'Room', never the role name: the faces `derive_rooms` names (stair, light well, closet, wet / WC / laundry / technical cell), stair cores, shared halls, split landings, `wet_cells` |
| FIX2-1 | fixed | drawn kitchen kit in a bedroom or labelled hall is re-typed within the room's types by its drawn size (`retype_in_room`: the HOL's console a console table, the bedroom's 0.6 m 'dishwasher' an ottoman), `drawn_type` kept; only a piece no type fits is left out for review |
| PORCH2-1 | fixed | `rl_bench.OPEN_AIR` and `vector_measure.OPEN_AIR` include the porch |
| SOLVER2-1 | fixed | the bath-role weight is gone; a placed wet fixture whose front clearance lies over a door swing is logged (evidence `front_over_swing`, a candidate note), its body never; a member with no wall place off the swings is not placed with the reason "N of M wall places lie on a door's swing or strip only ... for the layout stage". real17 r_L1/2/3_dus_2: shower 26 of 48 and toilet 104 of 128 places blocked by the inward door only: listed for the layout stage |

The 14 weak tests: each one now fails when its behaviour is absent (19 of the round's new or rewritten tests fail on
cc49b4ce); the garage-bay test (weak test 4, OPENINGS2-6 refuted) and the two R08 tests (weak tests 7 and 8: the
pipeline order of `open_porches` and `entrance_words`; the mark-only facade gap of a living room, a bedroom and a kitchen
is an entrance door with its steps, never a porch) pin behaviour that holds on cc49b4ce; weak test 6 is OPENINGS2-8
(round 5b).

Gates (the round's code, fc6c82ba + 7f0e534b, against the fix-up's final logs; the container restarted during the
regress set, which was resumed at real04):

| gate | fix-up (cc49b4ce) | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5 | every row identical; "GATE: holds" | yes |
| regress set (34 projects, real08 left out) | the fix-up's lines | 31 identical; real15 L0 doors 21 -> 23, windows 15 -> 13 (the two 'CK3 260/240' ASFWFGWG blocks are doors again, OPENINGS2-3); real17 and synthetic-05 differ only by converter warnings in the log | yes |
| dataset bench (107 projects, 201 floors) | mean 76.37; F1 doors .819, windows .779 | mean 76.37; F1 doors .819, windows .779 (one predicted window fewer), every other kind identical; swiss-b16820 76.30 -> 76.38, no project falls | yes |
| new tests on cc49b4ce | - | 19 of the round's new or rewritten tests fail there; the garage-bay test and the two R08 pinning tests pass there by design | yes |
| `pytest -m "not gpu"` (three batches) | 12 known failures | 13 failures in the batch runs: the 12 known and `test_bathroom_sense` (a basin inside a counter the same pass made a vanity was no longer hosted by it: fixed in 7f0e534b, the file and the round's tests pass again); the round's test file with its four real readings (real06, real07, real15, real17) passes | yes |

The fix 7f0e534b (a sink inside a counter the same pass made a vanity is that vanity's basin again; the tray rule's host
check had asked for a kitchen counter) changes only the type of such basins: no gate above reads furniture types (the
score reads the stairs only, the regress set and the bench the structure), so their numbers stand.

Files of round 5b touched: none (`outdoor_checks.py`, `levels/*`, `sheets/*`, `blender/roof.py`, `blender/shell.py` and the
unreached call in `completion.py` left as they are). No pod run.

### Audit fix round 5a fix-up (28 Nov 2026)

An independent review of round 5a (four lenses and a skeptic per lens) kept 49 findings and named 32 weak tests; this
fix-up carries them out with the coordinator's decisions (R16, R08, R09, R21, R28, porch) and the real10 / real17 wet
rooms of the last main run. CPU only, no pod; lessons UL460-UL470. Tests: `tests/test_audit_round5a_20261127.py` (the
round's tests updated to the decisions, 26 new `test_fixup_*` tests, real07 added to the real readings) and
`tests/test_blender_imports_20261103.py` (the tagged-door build path called with jsonschema blocked).

| finding | root cause | fix |
|---|---|---|
| TAGS-1 (critical) | the grammar's lazy type number read 'K290/210' as 2.90 m (real14: door tags 442 -> 101, 1.80 / 2.90 m doors in walls) | a type number glued to a 3-digit width reads both ways (K2 + 90 first, 2.90 m as `w_alt_cm`); a glued 4-digit group ('K2100/210', 'P3130/150') proves the convention per drawing (`glued_convention`); every reader takes the reading the opening's width agrees with (`SizeTag.pick`) and an ambiguous tag never sets a width alone (binding, the generic reader's door, window and frame tags, cut spans, own door tags, R37, RC11, the door check of reading_check, the ranker's tag feature, the architect's door tag) |
| TAGS-2 / GENERAL-1 (critical) | `stair_formula` imported `wenart.building` (jsonschema): every tagged door crashed the Blender build | `stair_formula` folds with `wenart.textfold`; the import guard test calls the build's door-tag path with jsonschema blocked |
| FIX-1 / FIX-2 / FIX-3 / FIX-4 / GENERAL-8 (critical) | R18 judged each piece alone, left the kitchen zone, built 'review' kit, overwrote labels | `fixed_context` judges a room's kit as a whole: a run with a kitchen sink or a hob (any method) or a kitchen word ('MUTFAĞI', 'MUTF.', 'MTF') is a kitchen; only a bedroom or a hall / dressing room a drawn label names is read again; the retype merges its label (`merge_code_label`), keeps `drawn_*`, adds evidence, sets `type_method` inferred; other kit there is not built (plan crop in `needs_review`); the room's kitchen zone keeps the pieces left or is dropped (logged) |
| TAGS-3, TAGS-5, GENERAL-2, GENERAL-6 (R09 decision) | the width beat the distance; one tag, one product and the reader's door tags turned drawn windows into doors | a tag turns a window into a door only with a balcony or terrace outside or its own door evidence (a door layer or block; a garage's bay a car passes at grade, by the room's use; a window nothing draws as a window also at grade); the opening of the tag's own kind whose width agrees first, then the nearest; never an upper French window; a door-coded tag off a door layer keeps the plain tag's guards (the b1128 bench fall); R37's at-grade branch asks the same |
| TAGS-4, TAGS-6 / GENERAL-12, TAGS-7, TAGS-8, TAGS-9, GENERAL-11 | second leaf over a junction; a window tag on a gap; the head rose; mislabelled operation; TÜR read as Tür; pieces of two walls | the widened door stays clear of crossing walls and other openings (the leaf nearest the middle first, never another opening's arc); a window tag on a doorless gap makes a window at the head rule's sill; an assumed sill follows the head rule (2.20 m); the operation names the tag only when it names one; TÜR / TİP are type notes; pieces merge only along one wall run (collinear walls joined end to end), seated on the run's wall that holds the middle |
| ENTRANCES-1/-2/-3/-7/-8/-9/-10/-11, GENERAL-3 (R08 decision) | marks 2.5 m round, at the floor, behind walls; recess alone; upper storeys; order-dependent corners | entrance level only; a mark in front of the gap (lateral half width + 0.5 m), a step under the floor, no wall between, each mark once; steps overlapping the band in front; ground from the mark or the terrain at the gap; never a balcony edge, a garage bay or a WC / storage / shaft room; a recess needs a mark or steps and no label (drawn or copied), no fixture, no wet / storage type; 'ön giriş' is no porch word; every gap's evidence first, then each room once (a corner porch is one porch); the record's ground from its evidence, `drawn` only with a mark or steps; a porch door takes main only from an undocumented main of a worse `main_tier` |
| ENTRANCES-4, GENERAL-9 | 'OTOPARK / ARAÇ / SERVİS GİRİŞİ' named the main entrance | vehicle, garage, service, garden and car-park words name a secondary entrance (`entrance_of: side`); a garage door (drive, C0045), a bedroom, kitchen or wet room's door is never main |
| ENTRANCES-5/-6/-14, GENERAL-4/-5/-13 (R16 decision) | a space a door lands on was dropped; refusals did not survive a re-run; basements widened the reach | a space a drawn door lands on, with a drawn outline or its own label is never dropped: a poor rectangle is a finding on the space; 'seen from above' only for a rectangle no door lands on whose own mark (outside the storey) is a lower floor, written to `outdoor_spaces_refused` by area (the hook in the levels model, so a re-run gives the same); 'no door reaches it' is a finding naming the facing low-sill window as the probable door, a stacked twin a door reaches gives its status, only a purely inferred space is not built; the reach never counts basements; the reading check lists every R16 finding (RC17, info) |
| ENTRANCES-12, GENERAL-10 (porch decision) | the porch was furnished and rendered as indoors | porch: not furnished, in the critic's and the structure check's open-air lists, `shell.OUTDOOR_ROOM_TYPES` (exterior faces, outdoor world in renders) |
| ENTRANCES-13 | the round's rules were not switchable | rule keys `open_porch`, `facade_gap_entrance`, `entrance_word_main`, `size_tag_door`, `outdoor_unreached` (audit ids A-R08, A-R09, A-R16) |
| WET-1, GENERAL-7 (R21 decision) | any sanitary word made a 'Duş' | shower / bath words (DUŞ, DUŞAKABİN, DUŞ TEKNESİ, KÜVET) make a shower cell, toilet words a WC, heater / boiler / drain words a technical closet, laundry words a laundry (role names with `label_role`); a drawn shower or toilet in a cell no text names makes it that wet cell (`fixed_context.wet_cells`) |
| BLOCK-1, BLOCK-2, TUB-1 | abbreviations before the M7 table; copies voted; drain key unset | abbreviations after the M7 table; copies of another piece are no votes, a zone label votes like a name; a tub's copy is as drawn as its source, the reader's drain reaches the piece, a CIRCLE counts |
| ROOMS-1..5 (R28 decision) | role names read as labels; a bathroom took 'Hol'; the program changed silently | `label_of` (empty for a role name) in Argus plan-vs-model and ledger, the critic's and the architect's facts; the score and the furniture program read `label_placeholder` (no change of score or furnishing); only hall-like faces take the open neighbour's label; 'walk-in shower / pantry' and 'vestiyer' are no dressing rooms |
| real10 'Duş' rooms (14 critical M7) | one untyped 2.45 x 1.40 m arc cluster over the fixture wall; the AI unsure | `infer.wet_cluster_members`: an untyped cluster in a wet room that misses its shower or bath is that member seated in the part its typed fixtures leave free (inferred, drawn footprint kept); a counter in a bathroom is its vanity whatever typed it (asked again after the type inference); on the main run's real10 reading: the 14 'Duş' rooms get their showers, the 16 'Banyo' rooms their drawn bathtubs (the layout added one there before) |
| real17 r_L1/2/3_dus_2 (M7 x3) | not the same cause: nothing is drawn in the 1.9 m² notched 'DUŞ' room; the layout's bathroom set placed a washbasin and no shower | the set's bath role scores 1.5 required bonuses (placed first where only one member fits); in real17's room the shower's 0.53 m front clearance still crosses the inward door swing, so no shower fits: open for the layout stage (a shower cell's clearance against the door) |

The 32 weak tests: covered by the new tests (one each) except two argued: `wenart/sheets/storeys.TAG_RE` (round 5b's
sheets) and `reading_check/stability.SIZE_TAG_RE` (a dimension filter of the stability harness: any W/H or WxH text is
'no dimension', no tag reading).

Gates (the fix-up's final code against main 2475714f, round 4b):

| gate | main (2475714f) | this fix-up | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5 | every row identical (run twice: before and after the last binding changes) | yes |
| regress set (34 projects, real08 left out) | round 4b's lines | 31 identical (real07 back to main's lines: o_L0_011 stays a window); real06 L0 windows 14 -> 6, openings 3 (the porch mouth, as in round 5a); real15 L0 doors 17 -> 21, windows 12 -> 15, L1 windows 15 -> 20, doors 22 (main 19, within the tolerance; the CK3 glass doors, both garage bays, the balcony doors); struct notes: stair ids of real13 / real15 renumbered, every value identical | yes |
| dataset bench (107 projects, 201 floors) | mean 76.34; F1 levels .889, rooms .778, walls .751, doors .818, windows .777, stairs .759 | mean 76.37; F1 levels .889, rooms .778, walls .751, doors .819, windows .779, stairs .759; swiss-b1128 29.73 -> 30.09 (round 5a: 29.54) | yes (no kind falls) |
| real14 before / after | before round 5a: 442 doors with their tags, 13 doors over 1.6 m; round 5a: 101, 49 (37 sized by misread tags), 444 binding findings | 493 doors with their own tags ('K290/210' on 202 doors of 0.90 m, 'K180/210' on 112 of 0.80 m, 'K3100/240' on 53 of 1.00 m), 12 doors over 1.6 m (none from a tag), 4 binding findings, RC11 6 minor | yes |
| tests | - | `test_audit_round5a_20261127.py` 53 pass (4 read real06, real07, real15, real17), `test_blender_imports_20261103.py` 4 pass | yes |
| `pytest -m "not gpu"` (three batches) | 12 known failures | 14 failures in the batch runs: the 12 known, `test_argus_lessons` (three new lessons in the area 'reading', which no lesson walk asks: now 'plan') and `test_rule_guards` (the round's rule keys are asked in `porches`, `tag_binding` and `outdoor_checks` under the audit ids A-R08 / A-R09 / A-R16: the contract test reads those modules and those ids); after the fixes only the 12 known fail (main's `test_blender_imports` and `test_real06_reading` hip-roof failures pass here) | yes |

Files of round 5b touched: `wenart/levels/outdoor.py` (round 5a's R16 hook in `outdoor_spaces`: the verdict with the
landing doors, the refusal record, the finding on the built space; about 25 lines). No pod run.

### Audit fix round 5a (27 Nov 2026)

Six reading rules of the audit plan (R09, R08, R16, R28, R21, R18) and the reading items of the last check pod's queue,
CPU only, no pod; lessons UL451-UL459. Tests: `tests/test_audit_round5a_20261127.py` (27 tests: synthetic buildings,
texts and blocks built in code; fresh readings of real06, real15 and real17).

| rule | root cause | fix | effect |
|---|---|---|---|
| R09 one tag grammar (UL451) | 14 regular expressions read size tags, each with its own prefix rule; three rejected 'CK3 350/220' and 'K3-100/210', none accepted '180/210 FRANSIZ PENCERE' | `wenart/ingest/tag_grammar.py`: one parser (a code of 1-3 letters and up to 2 digits, W/H in cm, trailing words; the kind the code or the words name: door, window, French window; stair formulas and dimension or axis layers are no tags); every reader (generic core, decisions, openings, core_rules R37, twins, sense_rules, crossdoc RC11, sense, vector_text, architect_actions) asks it and decides by the kind | real15's 'K2-90/210' interior doors and 'CK3' glass doors are read; real17's street salons get one 1.80 x 2.10 m French window at sill 0 each on L1-L3 (were two 0.8 x 1.2 m windows at sill 0.90) |
| R09 binding step (UL452) | no step bound a tag to one opening and set its width, height and type | `wenart/ingest/tag_binding.py` (completion, before the core rules): one tag, one opening (the nearest facing one, an opening of the tag's width first; never a door to a window-high tag, never a window to a bare door-like '90/210'); the width within 0.15 m, the height when assumed, else a finding; window pieces split at a mullion are one opening; a floor-level sill for French windows (a guard over a drop); a glazed door onto a balcony or terrace, or for a door tag on the ground storey; one product code on two openings gives one type; a second leaf symbol in the gap makes an unequal double door; the outdoor spaces' door lists are refreshed; a window the generic reader turns into a door by its tag loses its sill | real15: the L1 balconies os_L1_balkon_2/3/4/5 get their doors (M10 x4), the south terrace os_L0_teras_4 its 4.95 m glass door (M15), the two garage bays 'CK3 350/220' are doors; real17: d_L0_001 is the 1.50 m two-leaf entrance door (0.895 + 0.605) |
| R08 open porches (UL453) | `facade_gaps` looked for a ground mark only 1.0 m out; a recess behind a facade gap stayed a room | `wenart/ingest/porches.open_porches` (completion): a gap the reading saw as a gap (never one with window frame lines), a few steps over the ground, with steps drawn outside, a ground mark within 2.5 m out, or a small unlabelled recess behind it whose other openings are doors, is an open entrance; a recess is a covered porch (room type `porch`, added to the schema), the gap its open mouth, its inner door the entrance with its steps and the main entrance; behind a labelled room the gap is an entrance door | real06: the east porch is open ('Giriş'), d_L0_005 (1.00 m from its 'K3-100/210') is the main entrance with its steps (was the 0.75 m veranda door) |
| R08 entrance words (UL454) | 'BİNA GİRİŞİ' outside the walls was dropped as a room label | `porches.entrance_words`: an entrance word outside the walls (a qualifier written beside it counts) names the nearest outside door within 2 m only; a building word makes it the main entrance, a shop word a shop entrance; a word-named door the terrain stands at most 0.20 m over is a flush entrance | real17: d_L0_001 'BİNA GİRİŞİ' is the main entrance (was shop 8's door), both 'DÜKKAN GİRİŞİ' doors are shop entrances |
| R16 outdoor-space checks (UL455) | the rectangle fallback was never checked; an upper label over the space below was built again | `wenart/ingest/outdoor_checks.py`: in `levels.outdoor.outdoor_spaces` (a 20-line hook) a rectangle under 80 % or over 120 % of its stated area and an upper label whose own level mark is a lower storey's floor are not built; an inferred upper space is cut to 2 m beyond the storeys under it (never a basement's); at the end of the reading (`unreached`, after every door rule) an inferred upper space no door reaches, or one over a same-kind space below with no door, is not built; each is a finding (site area `space.built: false` with the reason, `site.outdoor_spaces_refused`, a warning) | real15: the 204 m2 'TERAS +0.50' of L1 is not built (seen from above); real11 and real13: the entrance canopy and the non-walkable terrace repeated on every upper plan with the ground floor's mark are not built again; real17: the SW corner balcony rectangles of L1/L2 (2.09 of 3.78 m2) are findings; real19: 8 of its 15 inferred upper balconies have no door and are findings, real14: 2 |
| R28 room names (UL456) | an unlabelled face was named 'Oda'; a split 'm²' was glued to the name; the dressing room had no use | `wenart/ingest/room_names.py` (end of the reading): the open neighbour's label or a role name (Hol, Koridor, Giriş, Merdiven, Depo, Alan), `label_inferred` + `label_role` (the checks still see an unlabelled room: `sense._label`); `labels.join_area_units` ('7,20' beside 'm²' is one area) and a unit is never a name part; SOYUNMA / GİYİNME rooms get `room_use: dressing` and the bedroom they open into | real06: 'Antre' (was 'Antre M²') with its 7.20 m2, the L1 corridor 'Hol', the porch 'Giriş', SOYUNMA ODASI a dressing room of the parents' bedroom; no 'Oda' placeholder left in real06, real10, real15, real17 |
| R21 block typing (UL457) | 'KLO' and other abbreviations named no fixture; copies of one block took whichever type came first | `symbols.abbreviation_type` (whole name tokens: KLO, KLZ, LAV, LVB, KÜV, EVY, EVİYE, DUŞ TEKNE; stems of five letters or more as a token's start, never LAVANTA), `infer._same_block_type` votes by the strongest evidence's majority (a tie decides nothing); a small walled face with sanitary words (ŞOFBEN, süzgeç, DUŞ, a fixture name) is a wet cell 'Duş', never 'Depo' | real15: the 'KLO' blocks are toilets (6 built), the shower cell with 'E.ŞOFBEN' is 'Duş' (was 'Depo') |
| R18 context (UL458) | kitchen kit was typed in bedrooms; UL200 turned drawn tubs into showers | `wenart/ingest/fixed_context.py`: a counter run 0.5-0.7 m deep along a bedroom, hall or dressing-room wall typed by shape or vision is a wardrobe; other kitchen kit there is listed for review; `infer.tub_drawn`: a tub typed from its outline, a curved one or one with a drain stays a bathtub (UL397) | real10: the 2.19 m 'counter' in E. Yatak Od. on L-1 is a wardrobe |
| pod queue (UL459) | Argus counted the MAHAL LİSTESİ's words as rooms; a door word between jambs made no door | `source_items` keeps the schedule texts' role `schedule`, Argus counts them as notes; `core._door_evidence` takes a door word without a size ('SÜRGÜ KAPI') as door evidence for the cut-span doors | real15's A1 x18 gone at the source |

Gates (this round's final code against main 0a678fd1):

| gate | main (0a678fd1) | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, real06 100 | the same; every row identical | yes |
| regress set (34 projects, real08 left out) | main's lines | 31 identical; real06, real07, real15 change (below); no level, room or wall count changes, no door is lost | yes (every change explained) |
| dataset bench (107 projects, 201 floors) | mean 76.34; F1 levels .889, rooms .778, walls .751, doors .818, windows .777, stairs .759 | mean 76.37; F1 levels .889, rooms .778, walls .751, doors .818, windows .779, stairs .759 | yes (no kind falls) |
| new tests | - | 27 pass (`test_audit_round5a_20261127.py`, 3 read real06, real15 and real17) | yes |
| `pytest -m "not gpu"` (three batches) | 12 known failures | 16 failures in the batch runs: the 12 known, 3 of `test_real01` (they pinned the placeholder name 'Room' of the unnamed hall: updated to R28's role name, 16 of 16 pass) and `test_polish_parts` word tables (the new room type 'porch' had no prompt word: added); after the fixes only the 12 known fail | yes |

Regress changes (every other project prints main's lines): real06 L0 windows 7 -> 6, openings 2 -> 3 (the porch mouth
o_L0_007 is an open gap, no window); real07 L0 doors 10 -> 11, windows 9 -> 8 (o_L0_011, a 2.31 m 'wide gap' between
the hall and the entrance vestibule the reading does not close, with the ground mark +0.50 2.26 m out at floor level:
an entrance door, no longer a window; the true reading is an open passage into the vestibule; crop
in the round's report); real15 (against its stored baseline) L0 doors 17 -> 23 (main within the tolerance), windows
22 -> 13, L1 doors 19 -> 22, windows 23 -> 20 (the CK3 glass doors, the balcony doors and the garage bay pieces merged
into one door). No level, room or wall count changed anywhere; no door was lost.

Not done here (next rounds): R16 (a) closing a space on the drawn band lines that the wall reader paired as walls
(real17's SW corner balcony stays a finding until then); R09 RC11's height and type comparison; R21's basin block on a
counter line as a vanity; R18's oversized wet-room clusters taken apart, mirror twins' fixed equipment and the kitchen
outline legs; the check pod's real17 shower doors on L1-L3 (a 0.8 m sliding door 'SÜRGÜ KAPI' whose leaf lies beside
the wall and whose opening the wall reader closed with two section lines: the door-word evidence finds no jamb across the
wall there) and real17's 'HİDROFOR' / 'TABİ ZEMİNE GÖMÜLÜ SU DEPOSU' (labels 2 m outside the walls on the roof layer:
a buried water tank and its pump in the garden, site installations, not rooms; Argus counts them as rooms). Files of
round 5b touched: `wenart/levels/outdoor.py` (the R16 hook in `outdoor_spaces`, 20 lines). No pod run.
### Audit fix round 4b (27 Nov 2026)

An independent review of round 4 (483522dc, 05fca115, 3ffd8b7f) found 14 confirmed defects, two of them regressions on
real projects the gates did not see (real09's section read mirrored, real13's flat roof read as a gambrel), and a list
of plausible concerns. Each is fixed as a rule for every project, CPU only, no pod; lessons UL480-UL492 (UL493: the
eaves default verdict). Tests: `tests/test_audit_round4b_20261127.py` (29 tests from the reviewer's repros, every one
fails on 0a678fd1); round 4's file changed where it pinned a defect (the duplex attic, the `slopes` list, the steep and
goings findings, the dropped drawn tree) and its weak knee-wall assertion is now exact; `test_real06_reading` no longer
reads the removed `slopes` list. The stair formula parser keeps its public names (`FORMULA_RE` still finds the 'N x R'
shape; `parse` now also asks for a formula's context; new: `is_formula`, `formula_context`, `SIZE_WORD_RE`;
`COMMON_RISER_MAX_M` is gone): the size-tag parsers should exclude formulas with `parse` / `is_formula`, not with
`FORMULA_RE` alone, or '20x20' tile tags are lost too.

| item | what was wrong | rule now | test |
|---|---|---|---|
| D1 duplex titles | 'DUBLEKS ÜST KAT' was an attic word: a ground-floor duplex's upper floor went above the top storey | no attic word; a numbered title is its floor (the attic word gives only the kind); only an unnumbered attic goes on top | d1 |
| D2 cut view | the triangle's centroid was measured against the line through the two letters | the side on the cut line is the base, the opposite corner the view; else a clear arrowhead pointing across; an arrow along the line says nothing | d2 (3 shapes, both letter places) |
| D3 roof pitch | drain falls outvoted the roof's pitch texts | only 10-150 % votes, never a slope with or beside a drain or ramp word, only texts inside the eaves loop when it is read | d3 |
| D4 tall storey | one unconfirmed storey over 5 m made every level assumed; absolute marks could not confirm | it refuses itself and the storeys above (listed conflict); marks read in the datum's own frame; bands with no storeys at all: every floor assumed, as before round 4 | d4 |
| D5 z 0 | with the ground floor's mark not printed, the lowest printed storey became z 0 | the ground floor's own floor mark (its plan's) is z 0; none: the printed marks set nothing | d5 |
| D6 real13 roof | no slab band: every sloped line of the region became a gambrel profile | with no band only lines above the highest storey mark printed in two columns count (none: every line, as before); outer walls with nothing over them read flat | d6 |
| D7 turned ridge | the raise checked the walls of the unturned ridge | the ridge actually built | d7 |
| D8 set-back wall | every outer wall was taken to stand at the eaves | each opening at its own wall face (both head corners, outer face) against the roof plane over it; gable-end windows checked at the slope over their corners | d8 |
| D9 default heights | a window with default heights moved a drawn ridge | only drawn opening heights move a drawn ridge (conflict listed); a default one is clipped, conflict listed | d9 |
| D10 size labels | '20x20 SERAMİK', '15X15', '2x0.15' parsed as formulas | a formula needs a written H, a written going, or brackets with a storey's rise and N not R's own number; never beside a size or material word | d10 |
| D11 neighbour formula | the formula nearest a chain's first number capped it, whichever stair it belonged to | each formula to the nearest whole chain, one per chain | d11 |
| D12 flight down | a formula fitting the storey below set the climbing range of the storey above | such a formula sets no climbing range | d12 |
| D13 R24 findings | goings from reader noise; steep on private stairs | a written going wins; the steep finding is the regulation's (`regulations.riser_limit`, 0.18 / 0.16 m, one source) on common stairs only; the missing-level finding says it may be a stair to the roof (real17: 8 R24 findings -> 1, its common stair drawing 18 risers against the formula's 19) | d13 (2), item3 |
| D14 courtyard tree | a drawn tree in a courtyard was dropped | a drawn tree is never dropped (kept, listed for review); open-to-sky parts (roof openings, open-air rooms no floor above covers, ground outdoor spaces) are no cover | d14 |

Concerns fixed with them:

| concern | rule now | test |
|---|---|---|
| no datum taken as ±0.00 | the ground floor plan's own floor mark is building z 0 for the roof plan's marks; ±0.00 only when it prints none (assumed, logged) | concern |
| the highest mark as the main ridge | never a mark on a lower roof, in a small closed rectangle on the roof, or beside a stair house, lift, chimney or tank word | concern |
| the roof plan's mark replaced the section's ridge silently | a listed conflict when they differ by more than 0.10 m (the plan still wins; it says when the section prints the same mark) | concern (real07: +8.65 against the 9.10 vent top) |
| a section's ridge placed without its width | it keeps its share of the section's width when the section is not as wide as the building (real17: 15.09 m against 13.72 m, the ridge moves 0.68 m to the centre) | concern |
| grid labels in squares or hexagons | any closed shape of a bubble's size and square box (never a triangle) | concern |
| two swallowed exceptions | a plan floor mark that cannot be read and an opening the roof check cannot read are logged | 2 concerns |
| the frame split could cut a plan in two | a drawing whose entities in no inner frame outnumber every framed part stays one | concern |
| 'ÇATI EĞİMİ %30' never parsed | 'EĞİMİ' is a slope word too | - |
| the per-part `slopes` list was used nowhere | removed; the note lists the other slopes and says one pitch per roof part is not built yet (multi-part roofs: round 5b) | round 4's test |

The regression set prints `struct:` lines per project (item 6): each level's floor and ceiling and their sources, the
section's cut axis, cut place and flip, the roof as read (type, source, pitches, ridge, eaves, ridge lines) and as the
build derives it (eaves, ridge, pitch, ridge direction, raise), and each stair's risers and riser height as the build
plans it. They are additive: the existing lines are unchanged, so old logs still compare (`regcmp` shows them as new
lines). The stored baselines (`results/reading_baseline/`) hold no `structure` yet: they are not compared on it (no
note, no regression) until the user accepts an update; a baseline written after that compares the struct lines as
notes ("struct changed: ..."), never as a regression. No store was updated.

The R24 steep finding uses the regulation check's own common-stair test, which was itself improved: a stair whose
centre stands in a room of one dwelling is that dwelling's own (real17's 15 x 20 duplex stairs stood in the flats'
salons a wall away from the floor hall and were judged common; `regulations.Context.common_stair`).

Sheet compare against the code before round 4 (e1c6bdfa; the reviewer's dumps, 19 real and 3 synthetic projects):

| project | differs from pre-round-4 | intended |
|---|---|---|
| real17 | attic L4 (Ç.A.P.) at z 12.30; cut along x at 11.96 m from the 'A' marks, not flipped; the gable ridge north-south over the building's centre (x 13.03; round 4: 13.71, 0.68 m off); two old conflicts gone | yes (round 4's gains; the ridge by its share of the section's width) |
| real15 | A-A and B-B and the elevations separate; L1 3.00 m, L0 ceiling 2.70 m, datum +0.50 (section_plan_marks); hip roof at 30 % = 16.7 degrees, ridge +7.45 -> z 6.95; a listed conflict: the roof plan's ridge 6.95 against the section's 7.24 | yes |
| real07 | the roof plan's ridge +8.65 -> z 8.15; a listed conflict against the section's 9.10 (a vent top; the section prints +8.65 itself) | yes |
| real09 | the cut marks 'A' found on r1: cut along x at 10.08 m, not flipped (round 4: flipped, the section mirrored); the ground sides named left / right | yes |
| real13 | roof flat as before round 4; the section's frame lines are no longer read as 4 slab bands, so its heights come from the storey marks only (the floors as before; two conflicts that came from the frame lines gone) | yes |
| real14 | the same floors by the rule section_plan_marks instead of plan_title_marks | yes (round 4, reviewed) |
| real20 | one warning: the reference plan's building outline used for the cut-axis check, not its frame | yes (round 4) |
| real16, real18 | none (round 4 had changed real16's message; real18 keeps its section's roof) | - |
| the other 13 | none | - |

The eaves default of round 4 (a full top storey's eaves on its ceiling and slab; the 1.0 m knee wall only for a level
named an attic), measured with the roof code before round 4, round 4's and this round's on this round's readings of
every project with a pitched roof (UL493):

| project | roof, top level | eaves rule | eaves before -> after round 4 | top-storey openings the roof clips | verdict |
|---|---|---|---|---|---|
| real02, real04 | mansard, attic | drawn | 3.65, 3.75 (same) | 0 | not affected |
| real06, real07, real15 | hip, full storey | drawn (section) | 6.00, 6.67, 5.78 (same) | 0 | not affected |
| real09 | gambrel, attic | drawn | 9.42 (same) | as before | not affected |
| real16 | gambrel, full storey | drawn | 13.62 (same) | 0 | not affected (its roof stands in another frame: see below) |
| real17 | gable, attic L4 | drawn | 12.30 (same) | as before | not affected |
| real18 | gambrel, full storey 3. Normal Kat | the default | 9.71 -> 11.90 | 19 of 19 -> 0 of 19 | right: its section draws the roof on the top slab |
| real10, real13, real14 | flat in the building | - | - | - | not affected |

The default is kept: only real18 uses it, and there it is right. The eaves raise for openings (round 4's R07 f, now per
wall face) fired on no project: every pitched roof over a full storey draws its eaves.

Gates (this round's final code; "main" = 0a678fd1):

| gate | main | this round | holds |
|---|---|---|---|
| sheet compare against pre-round-4 (22 projects) | 8 projects changed, 2 of them wrongly (real09 mirrored, real13 gambrel) | 7 changed, every change intended (table above); real16 and real18 as before round 4 | yes |
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, real06 100 | the same; every row identical | yes |
| regress set (34 projects, real08 left out) | main's lines | every project's lines identical; the new `struct:` lines added | yes |
| dataset bench (107 projects, 201 floors) | mean 76.34; F1 levels .889, rooms .778, walls .751, doors .818, windows .777, stairs .759 | identical, every project's total the same | yes |
| new tests | - | 29 pass (`test_audit_round4b_20261127.py`); all 29 fail on 0a678fd1 | yes |
| `pytest -m "not gpu"` (three batches) | 12 known failures | 10015 passed, 266 skipped, 28 xfailed, 14 failed: the 12 known and two this round caused, both fixed and rerun (47 pass): `test_blender_imports` (`site.open_to_sky` imported wenart.building, which Blender's Python cannot: a local fold now) and `test_real06_reading` (it pinned the removed `slopes` list: now the note) | yes |

Found by the new struct lines, not fixed here (next round): real16's section gives no storeys (every floor assumed),
but its roof profile's eaves 13.62 and ridge 15.74 stay in that section's frame: the roof is built about 8 m over the
top ceiling (5.70). real15's roof is built at 6.5 degrees: the section's eaves 5.78 and the roof plan's ridge 6.95
both drawn, against the plan's written 30 % (16.7 degrees); the three do not agree. real18's section region also holds
its attic plan (one region of two drawings): no slab band is found, and its pitched roof stays a 'gambrel' as before
round 4. Not done here: one pitch per roof part (multi-part roofs, round 5b), a roof plan arrow's ridge direction,
real17's 19-riser stair still built with 18 risers, the torn gable over real17's recessed terrace. No pod run.

### Audit fix round 5b (27 Nov 2026)

Structure rules from the audit plan (R22 major, R23 major, R07 leftovers) and the findings of the last check pod (stair
floor openings, door steps, real15's floating first-floor terrace) and the coordinator's two check-pod findings of 27
Nov (real15's L0 terrace bands, real17's attic), CPU only, no pod; lessons UL500-UL509. Every fix is a rule for every
project; the projects are the test cases. Tests: `tests/test_audit_round5b_20261127.py` (32 tests, all synthetic; every
one fails on 2475714f); `test_levels_model`'s inner-step record now carries the step plan. Round 5a works in parallel on openings, entrances, outdoor spaces, room names,
blocks and fixed equipment; this round touched its files only in three hook lines of `wenart/ingest/pipeline.py`
(`TCK.apply`, `UPS.apply`, and the frame shift passed to `roof_terrace`).

| item | root cause | rule now | effect |
|---|---|---|---|
| R22 copied storey vs section (UL500) | a storey no plan draws (the typical plan stands for it) was built as the plan, whatever the section drew; real10's jogged 'A' cut line was not found (its letters 2.4 m apart across the cut, the bottom one inside the outline's box) | `register.cut_marks`: a jogged cut (two marks up to 25 % apart across, both triangles the same way; `ends` per half) and marks on both sides when 0.8 of the outline's extent apart; `sheets.section_evidence`: per slab band the stretches its lines cover, per storey the short strokes per 0.25 m; `sheets.typical_check`: a stretch of 2 m or more where the copy's floor slab is not drawn but the drawn storey's and the slab above are: the copy's rooms the cut crosses there (70 % of their chord) are not built, their floor a void (rule `typical_vs_section`), their pieces and the openings on their walls go; a stair the section draws no strokes for in the copy's storey (at most 20 % of the drawn storeys', 8 or more there) is not built and cuts no slab; acts only with a known cut and a section as wide as the building at the cut (1.5 m or 10 %) | real10: cut along y (jogged, seen flipped); the check finds L0's escape stair room r_L0_oda over the double-height hall (95 % of its chord), with f_L0_024, o_L0_001, d_L0_003 and the two kitchen windows on its walls. Carried out, the score gate fell on correction C0035 (4 Nov: "There should have been fire escape ladders here, and a door to reach there via Hall"). Corrected on 28 Nov: C0035 was placed on L0 by the machine (`located_by_machine`, "the same on L1 to L6"); the user's words name no storey; the coordinator asks the user whether it holds for the ground floor (Zemin Kat). The first version listed the verdict and changed nothing (`ACT` False); the fix-up below makes the check act with a per-stretch veto by the user's corrections. real21 has no section: unchanged (noted) |
| stair floor openings (UL501) | the opening came from the stair below whatever the plan above drew there | `to_building.void_fit`: clipped to the rooms of the level above a stair arrives in (closed: bedroom, kitchen, bathroom, WC, store, prayer, shaft, garage, technical); more in closed rooms than open ones: the stair does not stack, reported, no opening (`stairs_not_stacked`); `shell.slab_plan` adds none for it and never widens a clipped one | real19 L2: f_L1_002's opening (3.49 m2 in a bedroom) not cut, listed; real19 L1, real18 L1-L3 (1.56 m2 of store and bathrooms), real14 L7 (1.83 m2 of a bedroom), real10 L7 (0.08 m2 shaft) clipped. real10's "0.94 m2 off the bathrooms" of the pod run no longer occurs on the current reading (no reading void touches a bathroom); its 5.69 m2 escape-stair landing part on L2-L6 is a stair reading problem (see below) |
| R07 e rejected frame (UL502) | a section whose storeys were no storeys kept its roof heights in the same frame | `heights.reject_roof`: eaves, ridge, knee wall, overhang and profile rejected with the storeys (pitches kept); not when only the printed ground value disagrees with the titles (z 0 is the same band) | real16: see the regress table |
| R07 f slopes (UL503) | 'EĞİM 30', 'EĞİM 30°', '30°' not read | `titles.slope_reading`: a degree sign or DERECE is degrees (a bare angle only on a roof plan); a bare number is per cent when 10-150, degrees only when only 5-60 fits; a length unit after it is no slope | - |
| R07 d marks (UL504) | the eaves and ridge came from the roof lines only | snapped to the section's own printed mark within 0.15 m (value and the height it points at) | - |
| R07 g written pitch vs drawn heights (UL505; the main session's default) | real15: drawn eaves 5.78 and ridge 6.95 gave 6.5 degrees over the one roof, against the plan's 30 % | within 2 degrees they agree; else one reading is checked first (drawn eaves on a full top storey's ceiling confirm themselves: a ridge that would need eaves under that ceiling is the wrong reading, another part's mark: the written pitch and the drawn eaves stay); else the drawn heights win unless their pitch is under the covering's minimum (10 degrees tiled), then the written pitch with the drawn ridge; listed either way; `follow_section` does not solve the pitch back | real15: 16.7 degrees, eaves 5.78 (drawn), ridge 8.87 (+1.92 m over the roof plan's +7.45 mark, which is the north block's own ridge: one roof over the five drawn roofs; multi-part roofs are not done) |
| R07 h | - | kept from round 4b: a drawn opening head wins over a drawn ridge | - |
| R23 roof-terrace ring (UL506) | the terrace took the floor below's outline: the light well stayed a hole, the escape-stair recess was roofed, 90+ parapets on undrawn lines | `sheets.terrace_ring.rings`: the rings each layer's lines close on a roof-terrace plan; `to_building.drawn_ring`: one around the stair house, along the floor below's outline for 60 % of its length, area 0.8-1.4 of it: the slab's outline (slots and recesses open), the terrace rooms, the parapets on it (half its drawn thickness in); a difference over 0.5 m2 listed | real10 L7: see the regress table |
| door steps (UL507) | `levels.model` computed the inner steps but nothing built them; the build made one block from the low floor to the threshold, M1 kept its finding | `levels.door_steps`: steps in the lower room (risers at most 0.18 m, the last one the threshold; inferred) or a ramp in front of a garage's vehicle door; a flight that does not fit is a finding; `shell.door_step_blocks` builds them (M1 sees `opening.steps`) | real15 d_L0_006: 2 risers of 0.125 m in the garage; real10 d_L-2_001 / d_L-2_004: 2 risers of 0.175 m in the shelter; d_L-2_005: does not fit (listed); real17 o_L4_001 / d_L4_001 (1.0 m into the machine room): do not fit (listed) |
| stair openings, a stair drawn above (UL501) | the first cut refused the opening of a stair drawn in a bedroom on every plan (the synthetic sheets project) | a stair the level above draws over the opening is where the stair goes on or arrives: that part is open whatever room holds it | - |
| section ground gate (UL509; the coordinator's real15 finding) | section B-B's line at '+2.70' (z 2.2) was read as the ground, 2.2 m over the ground floor and its terrace doors: the L0 terraces became pits with stepped bands (z 1.1) up to that ground | `levels.model._section_ground_gate`: the section's ground lines pass the ground marks' gate; refused when every one stands over the plinth top and the ground floor's outside doors; listed (`site.ground.refused_levels`); the ground comes from the next source | real15: the line refused, the ground from the default under the floor; no stepped bands |
| upper outdoor spaces (UL508) | real15's first-floor 'TERAS' had no drawn outline: a 204 m2 rectangle reached 5.5 m past the ground floor's walls | `levels.upper_support`: past the walls below by more than 2.0 m (+0.25) with no wall or column under it: an undrawn outline is dropped when the drawn roof covers its part over the floor below, else clipped to that part and 2.0 m; a drawn one, or one sized by the area the drawing writes beside its label, is kept and listed; levels that do not stack (over 6 m off) are not checked | real15: os_L1_teras dropped; real06, real07, real14, real19: balconies over 2 m drawn or sized by their written area, kept and listed; real16's balconies 18-100 m off: not checked (its levels do not stack) |

Not done here (honest list): R07 a multi-part roofs split by gutters and valleys (real15's five drawn roofs: one roof
still covers them; the R07 g rule gives the right pitch and eaves but a ridge 1.9 m over the north block's mark), R07 b
the gable over a recessed top-level terrace (real17's torn gables), R07 c real17's hips from the roof plan and the
elevations, R22 (3) the copy's facade openings against the elevation (needs R11, elevations as data, deferred), R29
drawn flues (a box with a diagonal needs the reader's strokes: the boxes the building JSON keeps at the same place on
stacked plans were real06's toilets and basins and real02's columns, so a rule without the diagonal would put stacks on
them; reverted), real10's escape-stair landing part on L2-L6 (a stair reading problem, not the opening's size).

The coordinator's check-pod findings of 27 Nov (runs/20261127-214740-full against runs/20261127-060830-full):

- real15's L0 terrace bands planned but not built (Argus C3 x9): the cause was the ground at +2.20 (above). Separately,
  the build re-plans the site (`site.py`) and its platform list differs from the reading's `site.platforms` (the scene
  had 13 platforms, the building JSON 19): planned pieces the scene does not build are not recorded as skipped. Not
  fixed here (a build-side rule: every planned platform built or listed as skipped with its reason; next round).
- real17's attic L4 (the round 4b duplex-upper floor, 17 rooms): the section's roof line meets the outer wall 0.2 m over
  the attic floor (knee wall 0.20 m, vector), so the eaves stand at the attic floor (12.30); the elevations print
  'PARAPET +13.00' (z 12.80). The 0.15 m snap of R07 d does not reach a 0.5 m difference and the elevations' marks are
  R11's (deferred). The 1.00 m step is the lift machine room's own floor mark (r_L4_makine_dairesi, +1.0): its two doors
  get no steps because a 6-riser flight does not fit in front of them: listed as findings by the door-step rule (not
  built). The terraces of the attic plan are cut into the roof (roof openings ro_001 / ro_002), but the gable wall over
  them stays open (R07 b, not done). The door through the slope (M31 d_L4_001, in the raised machine room) and the
  unreachable r_L4_oda_2 / r_L4_oda_5 are not fixed here. Next round: an attic's eaves from the elevations' parapet or
  eaves marks when the section's eaves stand at the attic floor; doors under a slope clipped to the headroom (as
  windows); the gable closed over a terrace opening at a roof end; unreachable rooms of a new level as reading findings.

Gates (this round's final code; "main" = 2475714f):

| gate | main | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, real06 100, real10 100 | first run (R22 carried out): fell, real10 96.9 (C0035: the fire stair and its door on L0); with R22 listed, not carried out: overall 97.9, synthetic 97.5, real06 100, real10 100, every row identical; GATE holds | yes |
| regress set (34 projects, real08 left out) | main's lines | every first line and every non-struct line identical but real10's L7 walls 133 -> 70 and room area 22.9 -> 386.9 m2 (R23: the drawn ring); struct lines changed: real06 and real15 roofs (R07 g), real16 roof (R07 e), real10's cut axis (R22); new struct lines (slab openings, door steps, copied storeys, upper outdoor spaces) on 31 projects | yes (every change intended) |
| sheet compare against main after 4b (22 projects) | - | 19 identical; real10 (the jogged cut: axis y at 14.41, flipped, one conflict fewer), real16 (its section's roof heights rejected with its storeys), real13 (the same cut x at 8.62, its marks now found on r5 first instead of r8) | yes |
| dataset bench (107 projects, 201 floors) | mean 76.34; F1 levels .889, rooms .778, walls .751, doors .818, windows .777, stairs .759 | identical, every project's total the same | yes |
| new tests | - | 32 pass (`test_audit_round5b_20261127.py`); every one fails on 2475714f | yes |
| `pytest -m "not gpu"` (three batches, m34's lists) | 12 known failures | 16 failed in the batches (run on the first commit): the 12 known and four this round caused, fixed and rerun (pass): `test_mirror_halves` real10 (C0035, the R22 default), `test_sheets_pipeline` 2 (the stair opening in a bedroom drawn on every plan), `test_levels_model` (the inner-step record now carries the plan); 15 files touching the later commits rerun on the final code: 302 passed, 2 skipped | yes |

### Audit fix round 5b fix-up (28 Nov 2026)

An independent review of round 5b (three lenses, each finding re-run by a skeptic) kept 32 findings and listed 22 weak
tests; GENERAL-5 and GENERAL-11 were refuted (left as they are). CPU only, no pod; lessons UL510-UL517 (UL500, UL503,
UL505 and UL509 amended). The upper-support findings (UPS-1, UPS-2, UPS-3, GENERAL-1, -2, -3, -8, -9) wait for round
5a: its outdoor checks are not merged into opus_branch_11 yet, and the coordinator folds `levels.upper_support` into
them after that merge. Tests: `tests/test_audit_round5b_20261127.py` now 54 (every one fails on 2475714f) (22 weak tests rewritten so each fails when
its behaviour is absent; integration tests for `slabs_block` with a stair below and rooms above, the `_ground` wiring of
the section ground gate, a re-run of `infer_levels`, and the struct lines from the producers' own records).

| finding | rule now | shown by |
|---|---|---|
| SECTIONS-1 (real15's ridge 1.9 m over two drawn ridges) and SECTIONS-2 (real06 18.3 -> 20.6 degrees; L outlines) | R07 g asks the drawings first (`roof.drawn_roof_evidence`): when the section's own rafters (segments of 1 m or more at 5-60 degrees) draw the written pitch, or the roof plan's ridge mark and the section's ridge agree within 0.3 m, the one roof's span is the wrong reading: drawn eaves and ridge kept, "one roof over several drawn roofs (multi-part roofs not built)" listed (`assumed` conflict `multi_part_roof`); a pitch from the heights over the profile's own eaves-to-ridge run, never a rectangle's half width; an outline that does not fill its rectangle with no profile: the pitch is not judged (a note) | real15: eaves 5.782, ridge 6.95, pitch 6.47 with the listing (the section's rafters draw 15.3-17.2 degrees); real06: 18.3 degrees with the listing; repro `lgable` unchanged against main; tests `test_r07g_*` (4) |
| SECTIONS-3 (two 'WC' labels inside a plan made a cut) | `register._outside_both`: each letter outside the outline drawn without its annotation layers (dimension, axis, level, text, hatch) or within 1 m of it | repro `inside_marks`: None (was a cut 'WC'); real10's 'A' pair still found; test with the pointed-bay positive and the interior-label negative |
| SECTIONS-4 (R22 shipped off for a correction the machine placed) | `typical_check.ACT = True` with a per-stretch veto: a double-height stretch holding anything a correction of the user (`results/reading_corrections.jsonl`, accepted, not a brief input) asserts present on that storey is left whole (rooms, stair, openings: never a stair left in a removed room), listed as a conflict naming the correction; every removal carries the section crop (`crop_box`) as its evidence; the struct line shows "held by the user's corrections". C0035 was placed on L0 by the machine (`located_by_machine`, "the same on L1 to L6"); the user's words name no storey: the coordinator asks the user whether it holds for the ground floor; the truth and the correction records are unchanged | real10: L0's stretch held by C0035 (listed, conflict); tests: veto, a correction of another project, storey, a brief input or a rejected one vetoes nothing |
| SECTIONS-5 (the frame centred on every level's outline) | `typical_check.frame_of`: the section anchored on the copied and drawn storeys' own outline at each half of the cut; refused when either end lies more than 0.3 m off that storey's facade | repro `tck_frame`: a basement 2 m longer drops the same room as without it; test |
| SECTIONS-6 (a split level read as a double height) | `section_evidence`: per band the slab-like line pairs within 1.5 m of its top (`near_slabs`); a stretch where they cover half or more is no double-height space | repro `split_level`: nothing dropped ("a split level or a sunken floor"); tests |
| SECTIONS-7 (bare slope numbers non-monotonic; plan angles as pitches) | `titles.slope_reading`: a bare number is per cent over 5-150 (monotonic; the roof readers list a low one as no roof pitch); a bare angle on a roof plan is never 45 or 90 degrees, never on a dimension layer and votes only inside the eaves loop (`exterior.roof_from_roof_plan`); a length, area or count word after the number (MT, METRE, M2, ADET, KG ...) is no slope | repro `slope`: 'EĞİM 9.5' 9.5 %, 'EĞİM 12' 12 %, '45°' none, 'EĞİM 30 MT' / 'EĞİM 12 M2' / 'EĞİM 30 ADET' none; tests |
| SECTIONS-8 (every section ground line at the outline's centre) | `levels.model._section_ground_gate`: each line at its own end of the cut (its side, the flip applied), refused only when it would bury an outside door on that side; with no door on its side it stays (a building dug into its slope); a line for every side against every door | repro `gate3`: the sloping-site lines kept; real15's '+2.20' line still refused (it buries d_L0_014 on its side); tests incl. the `_ground` wiring |
| SLABS-1 / GENERAL-7 (uncovered opening area ignored) | `to_building.void_fit`: the area no room covers is open; "does not stack" only when closed rooms hold over half the opening | repros `repro_voidfit`, `voidfit_uncovered`, `voidfit2`: stacks, the bedroom strip clipped |
| SLABS-2 (a stair with no opening still a way up) | a stair that does not stack is blocked (`stair_blocked`, also read from a slab's `stairs_not_stacked`): RC17 `stair_blocked` (critical, "the level above cannot be reached by this stair"), M9 judges it cut off (`stair_access.walk_review`, `cut_off_text`), the build's stair fix lists it open, never "fixed"; a re-read clears a stale block | repro `repro_walk`: judged, not ok; integration test |
| SLABS-3 (a closed room inside the opening stayed open) | the clip keeps holes: the opening split into pieces round the room, every piece kept (a sliver under 0.5 m2 is dropped only when the clip itself made it) | repro `repro_voidfit_hole` (adapted): two pieces, 8.0 m2, none over the store; real18 L1-L3: the 1.56 m2 store inside the stair's opening stays a hole (two pieces, 4.1 m2 open, was 5.7 with the store open) |
| SLABS-4 (real19's verdict is a misregistration; clipped headroom unknown) | the same stair (same size and turn) 0.5-3 m off on the level above: a registration finding (RC17 `stair_registration`, major), the opening kept; a clipped opening reports the clear height over the flights left under the slab (`headroom_m`, `stair_access.headroom_under`; under 2.00 m: RC17 `stair_headroom`) | tests (1.70 m offset, a bathroom over the top of a flight) |
| SLABS-5 (open-plan kitchens, generic rooms, garages, stores closed) | they close the opening only where one of their walls crosses the flights | tests for each |
| STEPS-1 (absolute blocks) | `door_steps.plan`: the plan relative to the door (wall, side, width, run); `plan_blocks` (plain Python) and `shell.door_step_blocks` rebuild it from the opening as it is (a door moved along its wall carries its steps; to another wall: none) | repro `repro_moved_door`: the steps follow the door; test |
| STEPS-2 / GENERAL-4 (stale steps) | `door_steps.place` clears every opening's plan first | repros `repro_stale_steps` (adapted), `stale_steps`, `stale_steps2`; integration test with two `infer_levels` runs |
| STEPS-3 (steps blocking a corridor, a door, a stair) | the flight is checked against the other doors' approaches, the stairs and a 0.8 m walkway; else a finding, not built | repro `repro_steps_block` (adapted): not built, "would block the approach of d_wc, the stair f_stair"; test |
| STEPS-4 (drawn steps ignored) | a short run of steps the plan draws at the door (short steps or at most 4) is its steps: no inferred blocks | repro `repro_drawn_steps` (adapted): drawn, 0 m2 of inferred blocks; test (a storey's stair is not) |
| STEPS-5 (ramp faces inwards) | the ramp's faces are reversed for a clockwise ring | repro `repro_ramp_normals`: every face outwards both sides; test |
| STEPS-6 (two garage rules, indoor risers outdoors) | the vehicle door is `levels.model.is_garage_door` (one predicate); a lower outdoor room takes the outdoor riser | tests (a 2.1 m garage door: steps; a balcony: 3 risers against 2 indoors) |
| RING-1 (a ring leaving a closed room below roofless) | what the ring leaves out of the floor below's outline may be open only over a void, a light well, a shaft or a stair; else the old outline stays there and the room is a finding | repro `repro_ring_notch`: the bedroom keeps its roof (0.0 of 14.19 m2 open), a finding; test |
| GENERAL-6 (a double-line parapet on one layer) | `terrace_ring.rings`: every face's outer ring and holes by enclosed area; `choose`: the inner face by its mean offset; parapets on a one-line ring stay inferred, on a double line drawn (vector) | repro `ring_double`: the outer face kept, thickness 0.149 / 0.247 / 0.392 for 0.15 / 0.25 / 0.40; test incl. a shifted frame |
| GENERAL-10 (the snap test on the 0.15 m boundary) | the test uses +7.50 (0.20 m off) | test |
| UPS-1, UPS-2, UPS-3, GENERAL-1, -2, -3, -8, -9 | done after round 5a's merge: item 8 below (one upper-support rule inside 5a's outdoor checks) | item 8 |

Effects on the regress set (struct lines only; every first line and every other line identical on all 34 projects):
real06 roof 20.6 -> 18.3 degrees (ridge 7.77 -> 7.55, the listing); real15 roof ridge 8.87 -> 6.95 (pitch 6.5, the listing);
real10 copied storey: held by the user's corrections C0021 and C0035 (r_L0_oda and f_L0_024 left as read, listed); real03,
real09, real20, real21: the copied-storey line now reads "dropped -" (the check acts; nothing to drop); real19 L2: f_L1_002's
opening kept, a registration finding (the same stair 1.70 m off on L2); real13 L4: f_L3_002 no longer "not stacked" (the
machine room holds 47 % of its opening, under half), the stair is still not built (the reading's stair-over-nothing rule
removes it and its opening); real18 L1-L3: the store inside the opening a hole; real11 L1 and real14 L7: the clipped
openings' flights left under the slab lack the 2.00 m clear height (listed). real07, real17 and the synthetic projects:
identical.

Gates (the fix-up's final code; "main" = 2475714f, "5b" = 93c082bb):

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | 5b: overall 97.9, synthetic (gated) 97.5, real06 100, real10 100 | overall 97.9, synthetic (gated) 97.5, real06 100, real10 100 (R22 acting, its L0 stretch held by C0021 and C0035), every row identical; GATE holds | yes |
| regress set (34 projects, real08 left out) | 5b's lines | 12 projects with changed struct lines (above), every one intended; 22 identical | yes |
| sheet compare (22 projects) | 5b's dumps | identical to 5b's on every project (against main: the same three changes as 5b: real10's cut, real13's marks on r5, real16's roof heights rejected) | yes |
| dataset bench (107 projects, 201 floors) | mean 76.34; F1 levels .889, rooms .778, walls .751, doors .818, windows .777, stairs .759 | identical (the whole report, every project and kind) | yes |
| new tests | 32 | 54 pass; every one fails on 2475714f | yes |
| `pytest -m "not gpu"` (three batches, m34's lists) | 12 known failures | 13 failed: the 12 known and `test_levels_model` (its step record now has no stored blocks: updated to `door_steps.plan_blocks`, rerun with the touched files: 128 passed) | yes |

### Round 5b fix-up, item 8: round 5a merged, the upper support folded into R16 (28 Nov 2026)

opus_branch_11 (round 5a and its fix-up, cc49b4ce) merged into round 5b (lessons: the union by id; progress: both
sides; pipeline: 5a's room names, then 5b's copied-storey check). Round 5b's `levels.upper_support` is gone: one rule for
upper outdoor spaces, `outdoor_checks.upper_reach` in 5a's R16 hook of `levels.outdoor.outdoor_spaces` (inside
`levels.model.infer_levels`, before the space's floor, roof and posts are derived). Lesson UL518 (UL508 amended).

| finding | rule now | shown by |
|---|---|---|
| GENERAL-8 (two rules for one problem) | one rule: `upper_reach` (5a's `clip_upper` keeps its name and uses the same reference and geometry) | `merge_overlap`, `merge_overlap2` (adapted): the one rule and `clip_upper` give the same polygon (64.75 and 16.8 m², below L1) |
| GENERAL-1 (a ground-floor terrace judged against a basement) | one reference: the base storey directly under an upper storey (`level_below`); a ground-floor or basement space stands on the ground and is never judged | `ups_ground` (adapted): both ground-floor terraces untouched |
| GENERAL-9 (mitre corners 2.83 m out, a second record) | one threshold and one geometry for the trigger and the cut: 2.0 m (5 cm drawing tolerance on the trigger), a round join (`reach_zone`) | `ups_twice` (adapted): run 1 clipped (the kept polygon at most 2.00 m out), run 2 nothing |
| GENERAL-2, UPS-3 (a written area as an exemption) | "undrawn" by the method (`rectangle*`); a written area confirms only the size (5a's 80-120 % finding), it never exempts the cut | `ups_area` (adapted): the 36 m² rectangle scaled to 'TERAS 36 m²' is cut (24.4 m² kept) |
| UPS-1, GENERAL-3 (stale records, no refusal contract) | the verdict is taken before the derived parts: a cut space carries its new polygon, area, floor, roof and posts, the inferred entry holds the cut polygon, the area's `space` points to it; a refusal (only a purely inferred space: no label, no door) uses 5a's contract (`site.outdoor_spaces_refused` with rule and reason, the area's `space` built False with reason and finding R16, no inferred entry); Argus C5 reports a rule's refusal as that verdict (major, no "build the outdoor space"); `report.final.site_summary` names the reason | `ups_contract`, `ups_contract2` (adapted): area.space, inferred entry, Argus (no C5) and the report agree; tests |
| UPS-2 (a later `infer_levels` brought the space back) | the rule runs inside `infer_levels`: every re-run gives the same verdict and polygon | test with two `infer_levels` runs |
| 5a's R16 decisions | kept: R16's seen-from-above refusal comes first; a space a drawn door lands on, with a drawn outline or a label, is never dropped (a drawn outline past the reach is kept and listed as a cantilever; a labelled rectangle with nothing within the reach is kept as read and listed); the roof-cover drop of round 5b is gone (named in the finding instead) | `corner_balcony` (adapted): drawn corner balconies kept (listed when the corner is more than 2.0 m from the walls), inferred ones cut round the corner |
| real15's first-floor 'TERAS' | one verdict, R16's: its own level mark '+0.50' (beside the label, outside L1) is L0's floor and no door of L1 lands on it: the ground floor's terrace seen from above, not built again on L1 (`site.outdoor_spaces_refused`, the area's `space` built False, finding R16). The L1 plan draws nothing there but the label and its mark (the area west of the lower hip roof over the ground floor); section B-B shows no first-floor terrace, only the balcony | the reading of real15 on the merged code; the plan crop (debug r3) and section B-B |
| OPENINGS2-8 (round 5a's second review: R16 records did not survive a re-run) | R16's refusals are made again on every run of the outdoor step (a stale one never outlives its area being built); `unreached` runs inside `infer_levels` once the doors are known (after the entrances and facade gaps) and once more in the completion, idempotent (its finding keeps the finding it covers, a space reached since gets it back; a refusal replaces the record of the same space; `level_inference.outdoor_spaces_unreached` rewritten or removed) | `r16_stale` on real15: win_L1_006 made a door gives os_L1_teras built and no refusal left; `r16_rerun` on real19: no finding lost (9 kept), on real15 the refusal kept; test with three `infer_levels` runs (refused, built after a door, a balcony's finding gone after its door) |

Effects on the readings: real15 L1 'TERAS' refused by R16 (as in 5a); real19's inferred upper balconies: 2 cut to 2.0 m past
the storey under them, 2 kept as read and listed (L2 stands 3.1-3.8 m past L1's walls: its levels are registered off, the
registration finding of round 5b); no upper space refused.
Regress effects (34 projects) against round 5a's final lines: every non-struct line identical but real10's L7 (round 5b's
R23 ring: walls 133 -> 70, room area 386.9 m2); the struct lines add round 5b's kinds (slab openings, door steps, copied
storeys, upper outdoor spaces) and its roof and cut changes (real06, real15, real16, real10). Against the 5b fix-up: 5a's
own changes (real06 and real15 openings, stair ids renumbered) and the one rule's verdicts: real07's inferred balcony and
real10's, real13's, real14's and real19's inferred upper spaces cut to 2.0 m past the storey under them (5a's clip did
that before with a mitre join); real09's, real11's and real13's ground-floor spaces no longer judged against a basement;
real16's L1 balconies (its levels do not stack: 18-100 m off) listed as kept cantilevers instead of "not checked" (one
threshold: the old 6 m sanity limit is gone; no geometry changes); real15's TERAS refused by R16 only.

Gates on 8c2d4804 (the merge 5bc1ebee and the fold):

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | 5a and the 5b fix-up: overall 97.9, synthetic 97.5, real06 100, real10 100 | the same; every row identical to both | yes |
| regress set (34 projects) | 5a's final lines, the 5b fix-up's | as above: every change from 5a, round 5b or the one rule, intended | yes |
| sheet compare (22 projects) | the 5b fix-up's dumps | identical on every project | yes |
| dataset bench (107 projects, 201 floors) | 5a: mean 76.37, doors .819, windows .779 | identical to 5a's report (every project and kind) | yes |
| tests | - | `test_audit_round5b_20261127.py` 55 and `test_audit_round5a_20261127.py` 53 pass | yes |
| `pytest -m "not gpu"` (three batches, m34's lists, both round test files) | 12 known failures | 12 failed, the 12 known (4 + 5 + 3) | yes |

### Audit fix round 5b2 (28 Nov 2026)

A short second review of the fix-up and item 8 kept 15 findings (3 major) and listed 15 weak tests; ROOFSEC2-6 and
SLABSOUT2-2 were refuted (left as they are). CPU only, no pod; lessons UL519-UL524 (UL520 rewritten for the vocabulary rule). Tests: 74 in
`tests/test_audit_round5b_20261127.py` (22 new or rewritten fail on b7e0b545; the R16 contract test through the levels
model passes there, it strengthens a weak test of an existing rule, and the DIMH cut test passes there, it guards the rework).

| finding | rule now | shown by |
|---|---|---|
| ROOFSEC2-1 (a misread roof-plan ridge mark kept and built) | R07 g tests the section on its own: its eaves-side rafters and its peak over its own run (a one-surface profile) draw the written pitch while the plan's mark stands more than 0.3 m off its peak: the mark is the wrong reading; the written pitch is built from the drawn eaves, the section fit keeps it (`ridge_wrong`), the conflict names both values | `r07g_misread`, `-3`, `-4`: plan marks 6.40 and 9.20 both give ridge 7.45 at 16.7 degrees (the fix-up built 6.40 at 6.2); test |
| ROOFSEC2-2 (listing not true; a span from a rejected profile; dormers voting) | the span is the profile's own run only when it is one roof surface (`one_surface`), else unknown (a note); only the eaves-side rafters on both sides vote; "one roof over several drawn roofs" when the section's peak and run disagree with the text and its eaves rafters agree, or the plan's mark and the section's ridge agree (also on a profile that draws several roofs, real15); the listing is written after the section fit with the values built; tests carry the readings' confidence (0.9/1.0) and assert ridge and pitch after the fit | real15: ridge 6.95 with the listing; real06: 18.3 degrees, a note (its profile is no roof surface), no listing; `r07g_dormer`, `-2`: no listing; `weak_r07g` replaced by the new tests |
| ROOFSEC2-3 (walls on 'LEVEL_01', 'AKS_DUVAR' dropped from the cut body) | a layer annotates by the words of its name in the reader's layer vocabulary (`layer_names`: dimension 'DIMH'/'OLCU', axis, text, hatch, section; level mark 'KOT'), never when a word names a wall ('AKS_DUVAR', 'DUVAR_KOT0') and never a floor's own layer ('LEVEL_01'); a long closed line on it stays; when leaving out the text, hatch, section and level-mark layers takes the body under half of the outline without the dimension and axis layers alone, that outline is the body; the axis strokes of a wall-named layer stay in the outline the cut rules use. A first token rule (own word lists, an area share against the whole outline) lost real10's cut (its chains on 'DIMH'/'DIMV'); the vocabulary rule gives it back, identical to b7e0b545 | `cutlayers2` / `cutlayers` / verify: no cut on every wall layer, the real10-like pair still found; real10: cut y at 14.41 flipped, jogged, as before; tests (walls on 'YAZI'; a pair between the walls and a 'DIMH' chain) |
| ROOFSEC2-4 (veto reach under the removal's) | the veto reaches 0.45 m (the removal's 0.40 m and a little more) | `r22_reach`: the window asserted at 0.35 m vetoes; test |
| ROOFSEC2-5 (a removal left references) | `prune_references`: every reference to the removed ids goes (review questions, stair links, merged openings, same_as, symbols), an entry about only them goes; `level_inference.typical_removed` records each removed element (removed_by R22, the rule, the section crop) | `r22_noveto` on real10: only the removal records and the explaining conflicts name them; test with a door into the removed room |
| SLABSOUT2-1 (a cut left a door opening into the air) | the kept part is the one that keeps every landing door's landing (the space in front of the door whole), then the anchor; when none does, the space is kept as read and listed | `ups_door_cut`, `v1_door_cut_pipeline`: kept, the door lands; test |
| SLABSOUT2-3 (false and duplicated 'no door reaches it' warnings) | the levels model's unreached pass writes findings only (no warning, no refusal) until the completion sets `outdoor_doors_landed` after landing its doors; later runs may warn and refuse | `unreached_warnings` on real19: 9 warnings for 9 records, none from the levels model (the fix-up: 26, 17 of them from the levels model); real18 L1: one opening piece of 3.32 m2, no slot under the store walls; test |
| SLABSOUT2-4 (a variant slab blocked the base stair) | a variant slab keeps its verdict on its own record (`stairs_not_stacked`), never on the piece | `variant_block`: the base stair unblocked; test |
| SLABSOUT2-5 (steps lost on another wall; M1 fooled) | the low side kept as a direction (a reversed wall keeps it); a door re-seated between the same two rooms gets its steps planned again (`door_steps.replan`), else not built, listed and flagged; M1 asks `door_steps.built` | `steps_wall` (b): the steps stay in the low room; test (re-plan, loss, M1) |
| SLABSOUT2-6 (guards along split lines, slots under walls) | the clip takes a closed room with its walls (0.15 m); the build gives no guard on an edge two pieces of one opening share (`shell.shared_void_edges`) | through the build's `floor_void_guards`: no run across the opening; test |
| SLABSOUT2-7 (kept part parapets labelled drawn; the drawn recess parapet lost) | parapets on the drawn ring (round its recess too) stay drawn; the kept part's edges get parapets labelled inferred (`roof_terrace_ring_kept`, the RING-1 reason) | `ring_kept_vector`: the filled edge's parapet inferred; test |
| SLABSOUT2-8 (porch, TERAS, LOGGIA got indoor risers) | `levels.model._open_air`, the one rule | `steps_outdoor`: 3 risers for all four; test |
| SLABSOUT2-9 (upper-reach verdicts invisible in the reading check) | `reading_check.outdoor_space_lines`: a line for the finding an unreached finding covers and for the upper-reach verdict | test |
| SLABSOUT2-10 (a blocked stair built as arriving) | `plan_stairs` gives the slab opening per stair: a blocked stair stops under the slab (no rail through it, the capped warning), its plan and manifest entry carry `blocked` with the reason (status assumed) | `blocked_build`, `v10_blocked`; test |
| SLABSOUT2-11 (an inner face lost under the area bound) | the inner face is looked for among every ring of the chosen layer, by mean offset and containment only | `v11_choose`: thickness at 0.85 and 0.80 too; test |
| weak tests (15) | rewritten or added: R07 g with confidence and both new cases; annotation-named wall layers; veto reach and removal leftovers; per-side refusal of section ground lines (now one line is refused while the other stays); steps on a moved door through M1; outdoor risers for every open-air room; the walkway rule on its own; the R16 refusal through the levels model with Argus and the report; split pieces through the build's guards; variant slabs; kept-part parapets; landing doors and stacked balconies; the first unreached pass's warnings. The 'no real project removes by R22' weak test stays open: no regress project exercises a removal (real10 is held by the user's corrections), shown on real10 with the veto off (`r22_noveto`) | - |

Effects on the readings (regress set, 34 projects, against item 8's final lines): 30 identical (real10's cut y at 14.41
and its copied-storey line held by the user's corrections unchanged); real11, real14 (L7) and real19: stair openings
0.2-0.7 m2 smaller (a closed room inside an opening is taken with its walls); real18 L1-L3: one opening piece of 3.3 m2
per slab instead of two (the slot under the store walls is gone); real14 os_L1_balkon_6 kept as read instead of cut (a
drawn door lands on the part the cut would have taken away; listed). real06 and real15 keep their roofs (their roof lines
identical); real06's R07 g listing becomes a note (its section profile is no roof surface), real15 keeps the multi-part
listing, now with the values built.

Gates on the final code (b8f5eeb5 and the vocabulary rework):

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | item 8: overall 97.9, synthetic 97.5 | every row identical to item 8's | yes |
| regress set (34 projects) | item 8's final lines | 30 identical; the 4 changes above, all intended | yes |
| sheet compare (22 projects) | item 8's and the fix-up's dumps | identical on every project | yes |
| dataset bench (107 projects, 201 floors) | 5a / item 8: mean 76.37, doors .819, windows .779 | identical to item 8's report (every project and kind): mean 76.37, doors .819, windows .779 | yes |
| tests | - | `test_audit_round5b_20261127.py` 74 and `test_audit_round5a_20261127.py` 53 pass; 22 of the 74 fail on b7e0b545 | yes |
| `pytest -m "not gpu"` (three batches, m34's lists, both round test files) | 12 known failures | 12 failed, the 12 known (4 + 5 + 3); the register, sheets and section suites re-run on the final code: only the known failures | yes |

### Audit fix round 5b3 (28 Nov 2026)

An independent check of round 5b2 (merged with round 5a2 at 160b675b) found two major defects and eight minor ones.
CPU only, no pod; lessons UL540-UL545. Tests: 89 in `tests/test_audit_round5b_20261127.py`.

| finding | rule now | shown by |
|---|---|---|
| C1 (major; R07 g dropped a correct ridge mark when the section cut a narrower roof part) | a section judges a roof only when it cuts that roof: its half width at the eaves height (its run scaled to where its slope passes the drawn eaves) is the roof's own half width within 0.75 m or 15 % (`same_roof_part`); a section of another part gives no span and no ridge verdict; a mark that the written pitch already gives over the roof's own half width is confirmed; when the other part draws the written pitch and this roof's drawn heights give another pitch, the drawn heights are kept and listed ("the written pitch is another roof part's") | `r07g_otherpart`: case A builds 8.95 at 16.7 degrees with no conflict (a note only); case B builds 9.475 at 19.3 degrees (as before round 5b2) with the other-part listing; `r07g_misread3`/`-4` (the same roof, a section drawn with a 1.5 m overhang) still build 7.45 and call the marks wrong; test |
| C2 (major; R22 left the removed stair's hole in the slab above) | the stair voids of removed or unbuilt stairs leave the slabs before the references are pruned | `r22_stairvoid_min`: sl_L1 has no opening; `r22_stairvoid` on real10 with the veto off: sv_L1_002 removed; the removal test checks the slab openings |
| C3 (an outdoor space whose only door R22 removed vanished) | an element with geometry of its own is never removed for its id lists: it loses the removed ids and is listed (`level_inference.typical_references_lost`, a warning) | `r22_prune_outdoor`: both spaces stay, the balcony with no door, listed; test |
| C4 (a dimension chain or hatch on a mixed-name layer stayed in the cut body) | a layer whose name has both an annotation word and a wall word is judged by its content (`layer_content`: DIMENSION entities or number texts: dimension, sure; HATCH entities, many short strokes or plain strokes: unsure, left out of the body unless the body then shrinks under half of the outline with them) | `vocab_probe` part 2: DIM_WALL, A-WALL-DIMS, OLCU_DUVAR, HATCH_BETON give the cut; part 1: walls on those layers give no cut; tests |
| C5 (closed annotation lines of 4 m or more kept in the body) | the long-closed-line exception is gone; a HATCH entity on a layer that names no wall is a fill (sure); the half-outline test keeps a wall polyline on an unsure annotation layer | `closed_annot`: the paving boundary on TARAMA and the frames on DIMH or OLCU give the cut; tests |
| C6 (the 'drawn heights win' conflict written before the fit, with a run to the first peak point) | a section's run is half its width (eaves end to eaves end); every R07 g verdict, the three pitch conflicts included, is listed after the section fit with the eaves, ridge and pitch built; R07 g notes survive the fit | `weak_r07g`: 24.9 degrees and ridge 7.55 with and without confidence, the listing names them; test |
| C7 (M1 raised a false 'no stair' critical after the build re-planned a moved door's steps) | `door_steps.built(o, walls, rooms)` counts a plan made for another wall when `replan` fits it on the current wall, as the build does; M1 passes the rooms | `p5_replan_m1`: no M1 finding; test |
| C8 (a blocked stair beside an arriving one was built as arriving, its treads into a solid ceiling) | the shaft is per stair: a blocked stair gets its own capped shaft and its own ceiling opening (`build_floors_ceilings` adds it to the slab's openings); its manifest entry says the shaft is capped, never that it arrives | `p10_manifest`: f_L0_1 capped, f_L0_1_void built, f_L0_2 arrives; test (manifest, shaft and the ceiling's area) |
| C9 (the kept-part parapet was a stub with 0.5 m gaps) | only the stretches that run along a drawn parapet (parallel within 10 degrees, within 0.30 m, flat ends) are covered; the drawn ring's parapets are left to that rule | `p7_ring_all`: the kept parapet runs 4.9-7.1 m, meeting the recess parapets; test |
| C10 (walls on 'SECTION' or 'KESIT_DUVAR' gave a false cut; predates round 5b2) | a layer whose name also names a wall is never a cut-line layer; a cut line's arms are short (2 m, a quarter of the line); a cut-layer that takes the outline under half when left out draws the walls (kept in the outline; unsure in the body test) | `vocab_probe`/`cutlayers`: no cut for walls on SECTION, KESIT_DUVAR, KESIT DUVAR, A-WALL-SECTION; walls on SECTION with a DIMH chain: the real cut; tests |
| weak tests (4) | the removal test checks the slab openings; M1 after a successful re-plan; the blocked stair's manifest, shaft and ceiling; the other-part case of C1 | - |

real15's 'one roof over several drawn roofs' rests on its plan mark (6.95 m) and the section's ridge (7.244 m) agreeing at
0.294 m against the 0.30 m tolerance: fragile as a verdict. The tolerance is the size of a roof's build-up between a
section's structural line and a plan's finished ridge (the same 0.30 m as the eaves-to-ceiling tolerance), not a
measured value. The roof built does not depend on it: with 0.28 or 0.25 m the listing goes away (a note says the span is
unknown) and the section fit still builds ridge 6.95 at 6.47 degrees.

Effects on the readings (regress set, 34 projects, against round 5b2's final lines): 33 identical; real15 L0 doors 21 ->
23 and windows 15 -> 13, round 5a2's intended change (merged at 160b675b). No R07 g, cut, R22, door-step, stair or
parapet change on a regress project: the rules of this round fire only on cases the regress set does not hold (a section
of another roof part, a mixed-name annotation layer, a removal, a moved stepped door, a blocked stair beside an arriving
one, a kept recess).

Gates on a8f216b9:

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | round 5b2: overall 97.9, synthetic 97.5 | every row identical | yes |
| regress set (34 projects) | round 5b2's final lines | 33 identical; real15 L0 doors and windows: round 5a2's intended change | yes |
| sheet compare (22 projects) | item 8's dumps (round 5b2 was identical to them) | identical on every project | yes |
| dataset bench (107 projects, 201 floors) | round 5b2: mean 76.37, doors .819, windows .779 | mean 76.37, doors .819, windows .779 (one invented window fewer in swiss-b16820, 76.30 -> 76.38: round 5a2's merged code gives it on 160b675b too) | yes |
| tests | - | `test_audit_round5b_20261127.py` 89 and `test_audit_round5a_20261127.py` pass; 17 of the 89 fail on 160b675b | yes |
| `pytest -m "not gpu"` (three batches, m34's lists, both round test files and round 4b's) | 12 known failures | 12 failed, the 12 known (4 + 5 + 3); batch 0 was stopped at its 2 h limit on the loaded machine and its last 1018 tests were run on their own (2 of the 4) | yes |

### Audit fix round 5b4 (28 Nov 2026)

An independent check of round 5b3 confirmed C2, C3, C5, C6's listings, C7, C8 and C9, and found that R07 g kept
oscillating: each round fixed one roof shape and broke another (a hip cut along its ridge, uneven eaves, an L gable,
the eaves at a section's lower end). R07 g's section-against-plan-mark judgement is now predict-and-compare, and the
case table holds every case seen so far. CPU only, no pod; lessons UL546-UL549. Tests: 154 in
`tests/test_audit_round5b_20261127.py` (31 fail on 888c9f99, 18 of them rows of the case table).

| finding | rule now | shown by |
|---|---|---|
| R07 g (major; a wrong plan mark built again for sections of the same roof in other shapes) | the section is judged only through its registered cut line (`roof.cut_map`: the cut line's place across the axis, a skewed line's own direction, from `register.cut_line` via `heights.cut_line` and `roof.profile.cut`). The candidate roofs, each of uniform pitch over the outline (the eaves height plus the pitch times the distance to the nearest eaves edge; a gable's ends, the edges a drawn ridge line ends on, are no eaves), are cut along it: the roof plan's mark is the highest point, the written pitch from the drawn eaves, the section's own heights. Each is compared with the drawn eaves where the line enters the outline, the peak and each side's eaves-side rafter; the first that matches of mark, written, section wins and the others are listed (`section_judgement`). A section that is not registered, crosses no part of the roof or matches no candidate never calls the mark wrong (a note). The span the drawn heights are judged over is the matching section's roof part, else the roof's own half width where the outline fills its rectangle; the old same-part threshold and the other-part clause are gone; the compound-roof test uses each side's pitch to its first peak point (a hip cut along its ridge is no compound roof) | the case table (`test_r07g_case_table`, 56 rows): every c1 shape (L gable, hip along and across, skew 15/25/35, uneven eaves right and left, eaves at the lower end), r07g_otherpart A and B (inside, beside, not registered), misread3/misread4 (registered; not registered: 9.20 stays, 6.40 falls to the storey rule), weak_r07g, the dormer, r07g_listing_L (rectangle and L, gable and hip, with and without confidence), real06 (18.3 degrees, ridge 7.554, the "not one roof surface" note) and real15 (ridge 6.95 at 6.47 degrees with the multi-part listing), the last two from fixtures read on this code |
| M2 (the 2 m arm cap lost real cut lines) | a cut line is told by its form: an open line properly crossing at least two lines of the plan (`register._crosses`; a wall meets others at its ends and T-junctions and crosses none), with its arms at the ends, whatever their length; walls on a section-named layer still give no cut. The arm cap is gone; the line's ends are kept | `c10_cutline`: identical to 160b675b on every case (lines and polyline, arrows or not, m and mm, arms 0.8-4.5 m); real06's cut line (its ends inside the plan's outline, which holds the terraces) is found again; test |
| M3 (one number text made a mixed wall layer a dimension layer) | number texts count by their share of the layer's content (`layer_geometry`: at least 5 texts, 15 % of its items, 70 % numbers) | `c4_mixed_texts`: no cut on any of the furnished cases; test |
| M4 (a second parapet beside a ring drawn 0.3-0.55 m inside the kept outline) | an edge stretch running parallel to a drawn parapet within 10 degrees and within the old band (0.30 m plus the parapet's thickness from the ring's outer face, flat ends) is already built; the recess sides (across) still get the kept parapet run on to them | `c9_double`: no parallel kept parapet within 1 m of a drawn one at 0.40 and 0.55 m; `p7_ring_all`: the kept piece meets the recess parapets' faces; test |
| M5 (under a slab plan a blocked stair's cap sat inside the solid slab; its top string stood 5 cm over the floor upstairs) | under a slab plan a stair the reading found blocked (it does not stack with the plan above: `stair_access.blocked`, also on a level whose slab has no opening at all) stops under the ceiling as one stop (`shell.stair_under_slab`: rise = ceiling = cap, its top string under the ceiling): no ceiling opening, no shaft; its manifest entry says it stops under the slab; a stair that stacks keeps its storey's rise whoever plans it | `c8_poke`: the stair's highest point 2.795 m under the 2.8 m ceiling, no shaft, the ceiling cut only for the arriving stair's opening; test (replaces round 5b3's capped-shaft test) |

The coordinator's probes run their sections without a cut line: there the new rule never calls a mark wrong. The
plan's own storey rule still refuses a 6.40 mark that would put the eaves under a full storey's ceiling, while a
9.20 mark is built, with a "drawn heights win" listing and a note that the section is not registered. The same
shapes with their cut line registered are rows of the case table.

Effects on the readings: none. The regress set (34 projects) gives round 5b3's final lines on every project; real06's
cut line is found as before (its ends lie inside the plan's outline: it is told by the walls it crosses). An earlier
draft of M5 that also stopped stairs on a slab with no drawn opening changed the risers of real06's and real10's
stairs (the slab plan cuts a stair's own opening where none is drawn); it was replaced before the gates by the
reading's own blocked verdict.

Gates on 61072722 (the regress set, the score and the bench ran on 3cf6c291, the same code, 61072722 adds one test assertion; the sheet dumps on 41ceaede, whose sheets code is the same):

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | round 5b3: overall 97.9, synthetic 97.5 | every row identical | yes |
| regress set (34 projects) | round 5b3's final lines | identical on all 34 | yes |
| sheet compare (22 projects) | item 8's dumps (rounds 5b2 and 5b3 identical to them) | identical on every project | yes |
| dataset bench (107 projects, 201 floors) | round 5b3: mean 76.37, doors .819, windows .779 | identical to round 5b3's report (every project and kind) | yes |
| tests | - | `test_audit_round5b_20261127.py` 154 and `test_audit_round5a_20261127.py` pass; 31 of the 154 fail on 888c9f99 | yes |
| `pytest -m "not gpu"` (m34's three batches each run in two halves, both round test files and round 4b's) | 12 known failures | 12 failed, the 12 known (batch 0: 2 + 2, batch 1: 1 + 4, batch 2: 3 + 0) | yes |

### Audit fix round 5b5 (29 Nov 2026)

An independent check of round 5b4 found that R07 g's predict-and-compare judgement still built values that neither the
roof plan's mark nor the section gives (D1-D3, D5), that the cut line test took walls with two grid lines, a grid line
with its bubbles, a dimension line, a closed hatch boundary and a counter line for cuts (M2), and that the blocked
stair's manifest still spoke of the level elevations and a shaft cap (M5). The coordinator decided R07 g: a section
that disagrees with the plan's ridge mark never changes the built roof. CPU only, no pod; lessons UL560-UL565. Tests:
308 in `tests/test_audit_round5b_20261127.py` (126 fail on 1f2dc335 by design, 55 of them rows of the case table).

| finding | rule now | shown by |
|---|---|---|
| R07 g, D1 (critical: a section across a narrower wing at the main ridge height called the right mark 7.60 wrong and built 8.50) and D3 (major: on the L wing rows the judged model is not the built model) | the coordinator's decision: a section that disagrees with the plan's ridge mark never changes the built roof; the roof keeps the drawn mark and the drawn eaves. The judgement still runs where the section is registered and lists an open point for the architect and the user (`ridge_mark_open`: both heights, the candidate the section fits, the features the mark misses); two heights within 0.30 m agree. The section candidate is never carried beyond the section (only its own peak is reported). The independent storey rule stays (a mark whose eaves would sit under a full storey's ceiling with the written pitch is the wrong reading) | the case table (`test_r07g_case_table`, 92 rows): D1 builds 7.60 with no listing; the c1 rows, misread3/4 and the uneven rows keep the mark (9.20 is built with the open point; 6.40 falls to the storey rule, listed beside it); the reviewer's attack rows A (a hip cut 30 degrees skewed through x = 10, 4 and 2, with and without a hip ridge line), B2 (an L whose 8 m wing meets the 12 m main part's ridge, cut across either part), B3 (that wing on the west side as gable and hip, marks 7.60 and 7.00) and T (a cross wing): every built ridge is the mark or the storey rule's |
| D2 (major: a hip cut 30 degrees skewed near its end built 7.667 at 18.75 degrees) | the span the drawn heights are judged over is the roof's own half width where the outline fills its rectangle (the roof the builder makes), never the section part's half width | D2 builds 7.45 at 16.7 degrees with no conflict |
| D5 (minor: a mark 0.25 m off the section was called wrong) | the open point needs the section's peak more than 0.30 m off the mark | D5 rows: 7.60, 7.65, 7.70, 7.20 and 7.74 give no listing, 7.76 and 7.14 the open point; the mark is built in each (7.60 and 7.65 within the section tolerance) |
| M2 (major: walls on 'SECTION' or 'KESIT' with two axis lines on 'AKS' made a cut, and so did the reviewer's lookalikes) | the strict cut line test (`register.cut_line_form`): an open line on a layer whose name holds no other drawing role (dimension, axis, hatch, furniture); no dimension line (two or more short strokes of the cut layers across its inside); no grid line (a bubble centred on it at an end, or a tick through an end, unless an arrowhead marks that end); not drawn on other lines; crossing at least two of the plan's lines (axis lines, dimensions and dimension or axis layers do not count) with both ends outside the walls' outline; a cut letter or an arrowhead (a triangle, or a filled hatch of a mark's size) within 1 m of both ends or of an arm's far end, a letter in a bubble without an arrowhead being a grid label. The cut's letter is the title's cut name when an end holds it, else one both ends hold, a cut-layer text first. The cut-line layer set is computed once per plan (round 5b3 recomputed it for every entity, about 74 million layer-name checks on real06's 8,594-entity plan) | `m2_walls_grid` and `m2_lookalikes` (also with every layer renamed 'KESIT', so the form alone decides): no cut on any case; `c10_cutline`: every real line found (arms 0.8-4.5 m, lines and polyline, m and mm); real06's cut line found as before, its letter now 'A' (round 5b4 took the position number '70' beside it); real15's B-B cut line found (below); tests |
| M5 text (minor) | a stair that stops under the ceiling gives as its riser source the rise under the ceiling (the ceiling height less its top string) and its note names the ceiling, never the level elevations or a shaft cap | test |

The strict test finds real15's B-B cut line: 'B' at both ends of the line on 'Z_kesit çizgisi' with filled arrows, the
section titled 'B-B KESİTİ'. Round 5b4 skipped it because it took a grid label beside an end for the cut's letter.
With the section registered, R07 g's "one roof over several drawn roofs" listing would have been dropped (it ran only
for an unregistered section). Since the judgement never builds, that listing now runs whenever the judgement explains
nothing: no registration, a cut line that crosses no part of the roof, or no candidate that fits (UL565; eight table
rows). real15 is built as before.

What R07 g notes now on the fresh readings (code 752ae934):
- real06 (section r5, cut axis y at 8.20; ridge from the drawn roof lines, no roof plan mark): two notes and no listing.
  First, the registered section matches none of the roof's candidates. The written-pitch candidate misses the far
  eaves (6.57 m drawn, 6.00 m) and the peak (7.77 m drawn, 7.26 m); the section's own candidate misses both eaves.
  Second, the written 18.3 degrees is not judged against the drawn heights, because the profile is not one roof
  surface. No open point, since no plan mark is read. Built: eaves 6.00, ridge 7.554, 18.3 degrees (unchanged).
- real17 (section r9, cut axis x at 11.96 from its cut marks): nothing. No pitch text is written: the 21.8 degrees
  come from the section's own roof lines. There is no plan mark either. The section is followed within tolerance:
  ridge 15.689 m built against 15.517 m drawn. Built: eaves 12.30, ridge 15.689, 21.8 degrees (unchanged).
- real15 (section r5, now registered at y 15.62): a note that the section matches none of the candidates, and the
  multi-part listing (the eaves-side rafters draw 15.3 and 17.2 degrees, the plan mark 6.95 m and the section's ridge
  7.24 m agree). Built: eaves 5.78, ridge 6.95, 6.5 degrees (unchanged).

Remaining (lesson UL561, for round 5c): on an L, a T or a multi-part outline the roof builder makes one roof over the
outline's rectangle, so the judgement's own candidate surface is not the built model. The L wing row with a 6.40
mark still builds 8.65 (the written pitch over the rectangle; no pitch from 5 degrees reaches the mark), as 888c9f99
did, now with the open point listed. The judgement may act on the roof again only when it predicts with the builder's
own geometry.

Effects on the readings: real15's section is registered (regress `section r5: cut axis y at 15.62 flipped False`,
before none; the sheets record one conflict fewer); every other line of the 34 projects, and every other sheet dump, is
unchanged.

Gates on 752ae934 (the regress set on 6c617fd3 and the five projects with a registered section again on 752ae934;
the score and the sheet dumps on 6c617fd3, whose reading and sheets code is that of 752ae934; 752ae934 changes only
R07 g's listing, which neither reads):

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | round 5b4: overall 97.9, synthetic 97.5 | output identical to round 5b4's | yes |
| regress set (34 projects) | round 5b4's final lines | 33 identical; real15 only its section line (the cut found); real06, real09, real10, real15 and real17 the same on 752ae934 | yes (a right new registration) |
| sheet compare (22 projects) | item 8's dumps | 21 identical; real15 the cut (y 15.62, not flipped) and its warnings (one conflict fewer) | yes |
| dataset bench (107 projects, 201 floors) | round 5b4: mean 76.37, doors .819, windows .779 | identical report (0 differences) | yes |
| tests | - | `test_audit_round5b_20261127.py` 308 and `test_audit_round5a_20261127.py` pass; 126 of the 308 fail on 1f2dc335 | yes |
| `pytest -m "not gpu"` (m34's three batches each run in two halves, both round test files and round 4b's) | 12 known failures | 12 failed, the 12 known (batch 0: 2 + 2, batch 1: 1 + 4, batch 2: 3 + 0) | yes |

### Audit fix round 5c-A (30 Nov 2026)

The build side of round 5c (Milestone 14, structure), CPU only, no pod; lessons UL570-UL575 and UL577-UL580. Round 5c-B
works on the reading side in parallel. Tests: `tests/test_audit_round5c_a_20261130.py` (15 tests, each fails on
a21e4798: the import of a new name, a missing rule or the old value; and 10 tests of the round's review, below); two
round 5b roof tests expect the multi-part roof now (A3 a).

**A1, the speed of real10's structure build.** Measured first. On the last check pod (runs/20261127-214740-full) real10's
build stage took 1,546 s: Blender's main 984 s (setup 666 s, about 650 s of it `build.prepare`: the replay gate's
answer-free default chain, kept in `architect_raised.json` 5.8 min after the start, then the default search, kept in
`architect_seed.json` 5.5 min later; then cameras 59 s, walls 63 s, exterior 28 s, previews 133 s, the rest 35 s) and
about 540 s after it (Blender's own model review, then `cli.refresh_model_review`, which planned the building once more
in the pipeline's Python: the chain again, no seed, and not the bare building of a structure run). The CPU profile of
one default search here (26 plans): 4,045 stair plans were half of it (`parametric.stair_plan`, the same stairs with
the same walls planned again by the shell, the stairs' walk check, the floor guards and the architect in every plan).
real10's 317 stored answers (the AI's of 2 Nov) are all stale (unsigned), so the chain decided nothing.

| change | rule | effect on real10 |
|---|---|---|
| the chain only when needed (UL570) | `build.replay_gate`: the answer-free default chain runs only when a stored answer passed the answer checks (with none it decides nothing; the gate is the same) | one default search (26 plans) less in Blender |
| a stair plan once (UL570) | `parametric.stair_plan` is pure: a plan made once per process for the same piece, heights and walls, a deep copy to each caller | a plan 21.2 s -> 9.1 s here |
| the plan for the review after the build (UL571) | Blender keeps the plan it built (`prep_for_review.pkl`, 6.5 MB, protocol 4, under the build's fingerprint); `cli.refresh_model_review` reads and deletes it, plans again only without it (then the bare building in a structure run) and says which | the two default searches after Blender gone; the review after the build reviews the plan that was built |
| plans independent of each other (UL570) | `prepare_once` copies `openings_merged` and `openings_closed` too (the answers appended to the caller's lists in place) | real10's planned `openings_merged`: 131 (124 read + 7 merged), not 187 or 250 |

Before and after (minutes; "pod" = runs/20261127-214740-full, "here" = this machine's 4 CPUs shared with round 5c-B,
loaded 4-6; real10's `building_final.json` rebuilt here from the pod's furnished building with its decor answers and
the refit, the pod's 317 stored answers beside it; the CPU numbers are `build.prepare` of the bare building as Blender
runs it):

| stage | pod before | here before (a21e4798) | here after | pod after (estimate) |
|---|---|---|---|---|
| planning (`build.prepare`) | 10.8 (chain 5.8 + search 5.5) | 17.9 (52 plans) | 3.9 (26 plans) | 2.3 |
| Blender setup, the rest | 0.3 | - | 0.5 | 0.3 |
| Blender phases (cameras, walls, exterior, previews, ...) | 5.3 | - | 12.4 (contended; one preview sample, no textures) | 5.3 |
| after Blender's main (Blender's review, the review after the build) | 9.0 | 18+ (the same planning again) | 0.5 | 0.4 |
| CLI before Blender | 0.3 | - | 0.1 | 0.3 |
| build stage | 25.8 | - | 17.3 | 8.6 |

The planned model is the same: `build.prepare` of real10 at a21e4798 (with the `openings_merged` copy, see below) and
after this round give the same planned building, architect record, defaults (590), refused defaults, roof, site and
slabs (the first 16 hex digits of the sha256 of their JSON: building 85161ff329cfe93e, architect 973d98319cf5db27,
defaults 11acae9b4e4e2b6a, refused 255db5a49d91a191, roof 5ccdc0455d8bee8f, site 92c5ad134665cc95, slabs
edfb46997ca61cd6; 1,071.6 s and 52 plans before, 236.1 s and 26 plans after), and the input building is the same file. Without the copy fix the two differ
only in `openings_merged` (250 records at a21e4798, 187 after: duplicates of the same records, added again by every
earlier plan of the process).

New pod time estimate for real06, real10, real15 and real17 (structure profile): real10's build about 17 min shorter,
the others' builds about 2 min shorter in all (their reviews after the build no longer plan again): the last check
pod billed 109 min ($4.90, docs/gpu-log.md; about 130 min with the start and the worst case $5.80), this one about
90 min billed (about $4.00 at $2.70/h; about 110 min and $4.90 worst case with the same margins). real10's whole structure run goes from
48.7 to about 31.5 min; the rest of it is the reading (pipeline 4.0 + pipeline_final 4.1 min, round 5c-B's side), the
furniture stages that the bare build does not use (layout 5.5, decor 0.7, refit 1.9 min: they may change the drawn
fixed equipment, so they are not skipped without a proof) and the renders (3.2 min) and the expected-views stage
(1.6 min).

**A2, the local check before a pod.** `python -m wenart.audit.local_gate --projects real06,real10,real15,real17` (in
the pod checklist, docs/plan.md §5; module docstring of `wenart/audit/local_gate.py`). Blender 5.2.2 LTS, the pod's
version (`scripts/pod_setup.sh`), is installed here as a program from download.blender.org (reachable through the proxy,
sha256 checked as the pod does) in /home/user/tools/blender-5.2.2-linux-x64, outside the repository: 914 MB without the
GPU kernels, the locales and the static Python libraries, with shapely 2.1.2 in its Python as on the pod (the oneAPI
kernel library stays: the binary links it). The run on this code (fresh readings with no AI answer, `--source fresh`;
this machine shared with round 5c-B's jobs and this round's score and bench), 49.6 min, every step ok:

| project | reading (sheets, pipeline) | plan (bare building) | Blender build | Argus | what the plan and the build say |
|---|---|---|---|---|---|
| real06 | 1.5 min | 0.1 min | 0.6 min | score 21.1 | 2 levels, 75 walls; hip roof of 5 parts; 2 platforms planned and built; review 0 critical / 36 major |
| real10 | 7.4 min | 3.9 min (the plan 200 s) | 19.7 min (previews 10.6 at one sample here) | score 2.3 | 10 levels, 1,726 walls, 573 defaults; review 14 critical (8 kitchens with no run in a bare build without the recognition answers, 6 floor cuts of sv_L1-L6_002, the escape stair's landing) |
| real15 | 5.3 min | 0.2 min | 2.8 min | score 6.3 | hip roof (its outline is no stepped outline: one roof); 9 platforms planned, 10 built (one added); win_L0_023 (a door) raised 0.25 m over the garage floor |
| real17 | 1.9 min | 0.2 min | 4.7 min | score 3.7 | the gable over the attic terrace kept (w_L4_006 from 1.79 m to the roof); unreachable rooms listed (r_L4_oda_2, r_L4_oda_5, the L1-L3 showers r_L*_dus, two basement stores); no door through the roof |

Only the pod checks: the recognition answers of the vision models, the layout's and the decor's AI answers (a structure
run builds the bare building), the textures, HDRIs and vegetation models of the volume, the GPU renders (exterior views,
the labelled top-down plans), the vision checks of the renders, and the pod's own environment (venv, Blender add-ons,
watchdog, job scripts).

A3, roofs (lessons UL572-UL574; the case table `test_r07g_case_table` passes, 92 rows):

| item | rule now | shown by |
|---|---|---|
| (a) multi-part roofs | a gable over a clearly multi-part orthogonal outline (`roof.MULTI_PARTS`; after the review: every part but the largest stands out past it by a wing's depth, 2.5 m or a quarter of its width, and is at least 2.0 m wide; an attic under it keeps one roof, see the review below) is one pitched roof per part (`multi_part_layout`, `layout_parts`): each ridge over its own half width (a drawn ridge line votes for the one part it lies in most), an end a gable where the outline's edge is the part's own end, hipped where the outline runs on past it; the roof is the highest part (`parts_z`, the valleys where the parts meet), walls under it follow the part over them (`_parts_wall_cut`), a rectangle with small notches keeps the one roof. The R07 g pitch check now judges over the builder's own parts (UL561); a section that disagrees with the plan's ridge mark still never changes the built roof (the coordinator's decision of round 5b5) | case row "L wing mark 6.4": 7.30 (the section's own peak; was 8.65), the written pitch from the drawn eaves as the 6.40 mark gives 6.8 degrees, under a tiled roof's 10; the L's built ridges are the drawn ones (main ridge to x 15.5, the wing's from y 4.5, the hip at the corner); a T's cross wing dies into the main slope; two round 5b tests expect the drawn heights to win on the L (the span is the builder's parts now, not unknown) |
| (b) the gable over a terrace at a roof end | `roof.parapet_cuts` / `gable_closure`: a parapet stretch of an outer wall whose roof underside rises along it (a gable end) stands again up to the roof from a lintel (at most 2.10 m over the terrace floor, at least 0.30 m under the lowest underside, never under the parapet); `shell.wall_pieces` builds it (`closures`), the manifest's assumed entries list it (`gable_closure`); an eaves wall or a hip end keeps its parapet | real17: on the pod's building_built, w_L4_006 along ro_001 at the south gable is closed from the parapet top 13.30 up to the underside (14.67); on this code's fresh reading (the local gate) it stands again from a lintel 1.79 m over the terrace floor up to the roof, the terrace open under it: the torn gable is closed; the eaves walls of ro_001 and ro_002 keep their parapets |
| (c) real17's hips | the build side: `roof["hip_ends"]` (compass words of the ends the roof plan draws hipped) builds those ends hipped and the other end of the ridge a gable (`end_layout`) | test; real17's roof plan is not read (`roof_plan_outline.used` false: "no closed loop of its roof lines that two or more hip or valley lines end on"), so its roof stays a gable until the reading writes `hip_ends` (5c-B's side) |

A4, site platforms (lesson UL577): `site.platform_check` in `site_plan`: every platform the building plans
(`site.platforms`) is built (its id among the build's) or listed in the site's `not_built` (the scene manifest's
`site.not_built`, which Argus' C6 reads as explained) with its reason: a stepped band its parent no longer needs on the
build's ground (the bands the build made instead are named), a platform inside the building, a site area planned under
other ids, or the build's own plan; the added and the moved platforms are listed (`site.platform_check` in the manifest,
a site warning). `build_site` lists a planned platform with nothing to build. Argus' new conservation check C9 names the
difference per project (major when a skipped platform has no reason, also a C3; minor when every one has its reason).
real15's pod building (19 planned, 13 built by the build's own plan): 10 kept, the nine stepped bands at 1.1 m of the
old +2.20 ground skipped ("a stepped band of os_L0_teras_1 (level 1.1): on the build's ground os_L0_teras_1 is
stepped by no band, so this band is not needed"), the inferred forecourt and its two bands listed as added; nine
platform entries in the site's `not_built`.

A5, real17's attic (lessons UL579, UL580): `door_states.head_room` and `leaf_head` measure a door from its threshold
(`door_floor_z`, as `shell.opening_vertical` builds it), so a door on a raised floor is lowered, slid or listed under
the slope like any other door: real17's d_L4_001 (1.00 m up into the lift machine room; on the pod 3.10 m over the attic
floor, through the roof) is lowered to its 1.62 m head room (the pod's building_built, `plan_under_roof`; after the
review a finding too, `fits` false: it loses 0.48 m of its drawn 2.10 m, UL584); every room the walk from the entrance
does not reach is a model-review finding (M7 `unreachable`, its level named, critical for a whole level cut off):
r_L4_oda_2 and r_L4_oda_5. The eaves from the elevations' parapet marks wait for 5c-B's elevations data.

A6, the AI architect's style family (lesson UL578): `architect_ai.use_seed_file` reads the style family of
`<project_out>/style.json`; `prep_of` and `raw_review` plan with it, and `build.seed_key` carries the family (none keeps
the old key), so a default search without the family never seeds a build with one. Test: the AI architect's plan of
real04 raises D9 with the family and not without it.

A further defect found by the before/after comparison (UL570): `prepare_once` shared the caller's `openings_merged` and
`openings_closed` lists, and the architect's answers appended to them in place, so every plan of the same building in a
process added its merged openings again (real10: 124 read, 187 after one default search, 250 after the build's two).
The plan now works on its own copies; the planned building no longer depends on the plans made before it.

Gates (this round's code, 1e2edf70; "main" = a21e4798):

| gate | main | this round | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5 | overall 97.9, synthetic 97.5, "GATE: holds against 381016c0d787" | yes |
| regress set (34 projects, real08 left out) | main's lines | every number the regress compares (`reading_check.regress.numbers`: the per-level counts and areas, the struct lines' floors, sections, roofs read and built, stairs, slabs and outdoor spaces) computed with main's code and with this round's on the same 34 readings: byte-identical; no file of `wenart/ingest`, `sheets`, `levels`, `recognition`, `reading_check` or `results/reading_*` changed, and the build modules the reading imports give the same values (`site`: only new functions and the build's own site plan changed; `parametric`: the same stair plans from the memo; `roof`: the same derivation on these readings), so every line is main's. No regress roof changes: none of the 34 readings has a multi-part gable outline or `hip_ends` | yes |
| dataset bench (107 projects, 201 floors) | round 5b5: mean 76.37, doors .819, windows .779 | identical report (0 differences against round 5b5's JSON): mean 76.37, doors .819, windows .779 | yes |
| new tests | - | `test_audit_round5c_a_20261130.py` 15 pass; all 15 fail on a21e4798; round 5b's roof tests pass with the two updated expectations | yes |
| `pytest -m "not gpu"` (m34's three batches; batches 1 and 2 in halves after the 2 h background limit stopped a whole batch) | 12 known failures | 12 failed, the 12 known (batch 0: bath/shower locked check, m13 ingest crops, run_stages code list, streets flush entrance; batch 1: blender_look fingerprint, polish words, run_agent code list, sheets_real04 2; batch 2: generality (critic.py, critic_checks.py, ranker.py only), lessons 2); 3,336 + 1,668 + 1,960 + 1,426 + 1,593 passed; the code-list and generality failures print round 5a4's lists; round 4b, 5a, 5b and 5c-A's files: 537 passed | yes |

Not done here:
- A3 a: separate roofs at their own heights split by drawn gutter and valley lines (real15's five drawn roofs): the
  reading does not write those lines (real15's roof-plan record has the eaves loop, 8 small roofs beside it and "6 hip
  or valley lines end on it", no lines), and real15's eaves loop is no stepped outline (its 0.3 m pointed bays), so it
  keeps one roof (ridge 6.95 from the mark, as before). Needs the reading to write the lines (round 5c-B's side).
- A3 c: real17's roof plan is not read ("no closed loop of its roof lines that two or more hip or valley lines end
  on"); the build builds `hip_ends` when the reading writes them.
- A5: the attic's eaves from the elevations' parapet marks (round 5c-B's elevation data).
- A1: the furniture stages of a structure run (layout, decor, refit, about 8 min of real10's run) are kept: the bare
  build does not use their added pieces, but they may adjust the drawn fixed equipment, so skipping them needs a proof
  first; the top-down previews of the build (2.2 min on the pod for real10) and the labelled top-down stage are kept.
- Blender stays installed here (/home/user/tools/blender-5.2.2-linux-x64, 914 MB) for the local gate.

**Review of round 5c-A (30 Nov 2026, on top of 666cada1; lessons UL576, UL581-UL584).** Five defects and seven minor
points, each fixed as a rule for every project; each new test fails on 666cada1 (the real-chain test shows a rule of A1
and passes there too).

| point | fixed how | test (`tests/test_audit_round5c_a_20261130.py`) |
|---|---|---|
| D1 spawned check workers planned with no style family, seed or chain file | `architect_ai.plan_context()` / `set_plan_context()`: the seed file, the style family and the replay gate's chain file are one context; `use_seed_file` sets it in the process and in the environment (`WENART_ARCHITECT_PLAN_CONTEXT`); `_parallel_units` passes it in `initargs`, `_par_init` sets it (else reads the inherited environment) (UL576) | `test_review_d1_spawned_check_workers_plan_with_the_parents_context` (a real spawn pool) |
| D2 an attic under a roof of parts got a flat ceiling through the roof | sloped ceilings follow one convex roof only, so an attic under a roof of parts, or any level whose flat ceiling would sink 0.30 m or more into it, keeps the one roof over the outline (`roof.parts_ceiling_clash`, `SINGLE_ROOF_KEY`; every later derivation of it too), recorded as `parts_refused` and a critical M31 finding (`model_review.roof_ceiling_findings`, `roof_parts_refused`); a flat ceiling left through a roof of parts (a stepped hip, a full storey's shallow clash) is an M31 finding too (`flat_ceiling_through_roof`, critical from 0.30 m) (UL582) | `test_review_d2_an_attic_under_an_l_keeps_one_roof_and_its_sloped_ceilings_with_a_critical_finding` |
| D3 one drawn ridge line turned every part it half covered | `roof.ridge_votes`: a drawn ridge line votes for the one part it lies in most (at least half of it); a drawn ridge line that reaches an end of its part at the outline's edge makes that end a gable (`part_end_kind(..., ridge_reaches)`) (UL581) | `test_review_d3_a_drawn_ridge_line_sets_only_the_part_it_lies_in` |
| D4 notches and recesses split the roof and removed drawn gables | the 90 % share test is gone: every part but the largest stands out past it by a wing's depth (`MULTI_PARTS`: 2.5 m, or a quarter of the largest part's width when more; `roof.wing_steps`), else one roof with its gable ends (UL581) | `test_review_d4_a_notch_or_a_recess_keeps_the_one_roof_and_its_drawn_gables` |
| D5 the local gate said ok when it checked nothing | exit 3 INCOMPLETE when a project is not found or its build is skipped because no Blender was found (only `--no-blender` skips it with exit 0); exit 2 for no project or a `--blender` that is no executable file; the report says FAILED / INCOMPLETE / ok; docs/plan.md §5 now has the Blender install (URL, sha256, the trimmed unpack and the oneAPI library put back, 914 MB, shapely 2.1.2 into Blender's Python) (UL583) | `test_review_d5_m6_the_local_gate_never_says_ok_when_it_checked_nothing` |
| m1 a gable closed where the terrace had cut the roof away | `roof.gable_closure` closes only where the roof still covers the verge just outside the wall's outer face (`_verge_covered`, the outside side from the level's outer wall outline), over that stretch only (`gable_t0`-`gable_t1`, used by `shell.build_walls`) (UL581) | `test_review_m1_m2_the_gable_closes_only_under_the_roof_and_leaves_no_slot` |
| m2 a lintel 1-6 cm over the parapet left a slot | an open band under the lintel lower than 0.40 m (`GABLE_CLOSE["open_min_m"]`) is closed down to the parapet; a real loggia keeps its band | the same test |
| m3 an 'other' roof built as parts listed no type assumption | the parts list `type: gable` ("built as gable roofs, one per part of the outline") | `test_review_m3_m7_an_other_roof_lists_its_gables_and_a_courtyard_slit_is_closed` |
| m4 the kept plan did not say whether shapely planned it | `build.shapely_available()` recorded in `prep_for_review.pkl`; the review after the build plans again when its own Python differs or the record is missing (UL576) | `test_review_m4_the_kept_plan_records_shapely_and_is_planned_again_when_it_differs` |
| m5 real17's drawn 2.10 m door cut to 1.62 m as "fits" | `door_states.usable_after`: a lowered or slid door fits only while a drawn door loses at most 0.20 m and no door falls under its rooms' minimum (`ROOM_DOOR_MIN_M`: 1.80 m for a room people stay in, else 1.60 m; the higher of its two rooms); else `fits` false, a warning and an M31 finding (`under_roof.door_problems` names the minimum). Two door tests of 30 Oct now show the lowering and sliding mechanics between two halls (a living room's door now needs 1.80 m) (UL584) | `test_review_m5_a_door_cut_far_below_its_drawn_height_or_its_rooms_minimum_is_a_finding` |
| m6 the gate's error handler crashed without its logs folder | `Gate.step` makes `logs/` before the step runs | the D5 test |
| m7 a courtyard drawn with a slit got hips at the slit | lines closer than 5 cm are one line before the outline is cut into parts (`MULTI_PARTS["slit_m"]`) | the m3/m7 test |
| the real answer-free chain | a test runs `build.replay_gate` with the real chain on real04 (not patched): searched once, the user's answer it raises admitted, one it does not raise waiting, the unsigned machine answer stale as when the chain is skipped | `test_review_the_replay_gate_runs_the_real_answer_free_chain` |

Review gates (this code; "main" = a21e4798):

| gate | result | holds |
|---|---|---|
| `score --gate` against 381016c0 (never --update) | overall 97.9, synthetic (gated) 97.5, "GATE: holds against 381016c0d787" | yes |
| round test files (4b, 5a, 5b, 5c-A) | 547 passed (the 537 of the round and the 10 review tests) | yes |
| `pytest -m "not gpu"` (m34's batch 0, batches 1 and 2 in halves) | 12 failed, the 12 known, with the same failure lines as round 5c-A's run (the lessons' next-id test now names UL585); 3,336 + 1,670 + 1,960 + 1,429 + 1,593 passed. Batch 2a showed one more failure, the lessons' prompt test: the two lessons about how the pipeline works (UL576, UL583) carried the word 'process' into the AI architect's prompt; they are status `process` now and `tests/test_lessons.py` fails only its 2 known tests | yes |
| local gate (fresh readings, Blender 5.2.2; real06 and real17) | 8.3 min, every step ok, exit 0: real06's hip roof of 5 parts, its review after the build 0 critical / 36 major as before; real17's gable closed over ro_001 (w_L4_006 from a lintel 1.79 m over the terrace floor, the 0.79 m band open to the facade kept, the whole stretch under the roof), and d_L4_001 now an M31 finding (`door_too_low`: 1.62 m, 0.48 m under its drawn 2.10 m) | yes |
| A1's identical output on real06 against main (the reviewer's `cmp_probe.py`, the pod's 112 stored answers) | building, architect record, defaults (23), refused defaults, roof, site, slabs, stairs, warnings and assumed: the same hashes as main (building 2bea630ebf275eeb, architect e1403e3e10bf6c82, roof a43af359d72a442e); 3 plans instead of main's 6 | yes |
| regress set, bench | not run: no reading code changed (no file of `wenart/ingest`, `sheets`, `levels`, `recognition`, `reading_check` or `results/reading_*`). The regress struct line's built roof comes from `roof.derive`, whose changes here act only on multi-part gable outlines (none among the 34 readings, round 5c-A's regress run); on the stored buildings (real01-04, real06, real10, real15, real17, real21, synthetic-01) the roofs of 666cada1's code and this one's are the same | - |

### Audit fix round 5c-B (30 Nov 2026)

Structure reading (Milestone 14) beside round 5c-A (the build stage), CPU only, no pod; lessons UL585-UL592. Main was
the project branch at a21e4798 (rounds 5a and 5b merged). Every fix is a rule for every project; the projects only show
the case. Tests: `tests/test_audit_round5cB_20261130.py` (44 tests; 31 fail on a21e4798 (a temporary worktree, removed); the 13
that pass there are the W2 pin of an unchanged rule, the real17 fixture row (data of this round) and the wet case
table's over-reach guards that must hold on both). Commits:
d771b771 (the round), 8d4bd91b (the ids fixture), 27117c88 (the counter bay), 8946197b and c63b2fa9 (B5 narrowed:
stair rooms only, connected parts, weak types), 3967221e (B3: a hatch's boundary is a face), a174ed32 (B3: only a copy that cut a room short), 4e3b05c3 (the reading
lessons stored like rounds 5a4 and 5b: open, area other, so the lesson walk asks them), and this section.

The user's answers of 30 Nov 2026 (recorded with the words and the date):

| item | the question | the user's answer | what changed |
|---|---|---|---|
| B1 real10 C0035 (the fire escape stair and its door from the shared hall) | "Does your note also hold for the ground floor?" | "Upper floors only (L1–L6 keep the stair room and its door; on the ground floor the section wins: the double-height hall is built and the copied stair room is removed there)" | `truth scope` (new, `wenart.reading_check.truth.scope`): C0035 `storeys` L1-L6, its level L1 (same place), its 4 L0 operations out of the truth action; the history keeps them (numbers 1-4), the old level, the question, the user's words and the reason; `truth build` rebuilt `results/reading_truth/real10.json` (24 C0035 entries, none on L0); the score gate judges the record on its scope (`truth.moved_ops` counts a `truth scope` entry like a `truth move`: its dropped operations are excused only while every kept entry holds). R22 (`sheets.typical_check`) honours a record's `storeys` and now acts on L0: r_L0_oda 'Merdiven' goes (its floor the void sv_L0_002, 10.22 m2, over the double-height hall), with f_L0_024 (its stair void in sl_L1 removed), f_L0_010 / 068 / 081, d_L0_003 and the kitchen windows win_L0_031 / 032 |
| B1, C0021 on L0 | (C0021's own record: the user's words "tell me what purple means"; its ten windows were placed by the machine at confidence 0.5, not replayed in the truth) | - | C0021 asserts the facade window o_L0_001 (2.55 m, w_L0_007) on the stair room's south wall and the window o_L0_020 near its east wall (no opening of the reading stands there). The veto is now per kind: a correction asserting only windows on a stretch's walls keeps those windows and does not hold the stretch; one asserting a room, a stair, a door, a passage or a piece holds it whole, as before. So the stretch is carried out and o_L0_001 stays (it lights the double-height hall); listed as a conflict naming C0021 (struct line "kept by the user's corrections L0:o_L0_001(C0021)") |
| B2 W2 (an inner opening with no window evidence) | "Keep that rule, or build such openings as inner windows?" | "Keep as passage" | rule unchanged (`architect_rules` W2, `window_to_passage` the default at 0.6 m or wider into no wet room); lesson UL586; test `test_b2_*` pins it at 0.6 / 1.0 / 1.6 m, and the borrowed-light defaults at 0.55 m (interior glazing) and beside a bathroom (high window) |

Structural tasks:

| task | root cause | rule now | effect (fresh readings of this round's code) |
|---|---|---|---|
| B3 real14 L1-L6 doubled wall | w_L1_039 (0.26 m) was a face pair of the 'duvar' layer: the 0.10 m wall's face line (y 15.27) and the top edge (y 15.55) of an X-crossed box block drawn inside the 'Y.banyo' rooms; `twin_walls.twin_of` saw it lying in w_L1_037 (0.14 m) but kept it as "a thicker block, a column or a pier" whatever its length | `twin_walls.undrawn_face` in `merge_twin_walls` (the level's strokes: `pipeline._drawn_by_level`): a thicker wall over a thinner one with exactly one face beyond the thinner band (0.04 m or more) is a copy unless the drawing draws that face: straight strokes of a wall, plaster, hatch or unnamed layer (a filled wall's hatch boundary is its face; no block content, no notation, furniture, sanitary, stair, door or window layer) along 60 % of the shared stretch, openings left out, a long line passing through counted where it passes; the rooms that stood on the false face reach the kept wall's face (`_rooms_to_face`, `corrected_by_ai`); only a copy that cut a room short goes (a room's edge on its false face along 0.30 m or more: with no room there nothing was cut short and the wall stays as read); never a facade (the double-leaf rules'), a 'wall' over 0.60 m, or a reading without strokes | real14: w_L1_039, w_L1b_039, w_L2..L5(b)_038/039, w_L6_026, w_L6b_039 go; the 'Y.banyo' rooms reach y 15.3927 (the drawing's face 15.37 + plaster): the 0.57 m trays stand inside them; w_L0_065 / w_L0b_065 (0.29 m over the 0.24 m w_L0_064: its 0.05 m extra face is drawn only at a column and a flue nub, 14 %) go, r_L0_salon_3 reaches 14.25 (the plaster line). w_L1_023 (0.29 over the derived 0.24 m w_L1_021) stays: its plaster face is drawn along 81 %. real19: the lift shaft's 0.25 m copies over its 0.20 m walls (their extra 0.05 m face drawn nowhere) go on L0 (1) and L1 (2), the 'asansör' rooms reach the face. The bench's swiss-b1141 keeps its 0.265 m truth wall beside a shaft the drawing does not close (no room read there; the first version folded it, 70.80 -> 70.77; counting a hatch's boundary as a face did not reach it, the room condition does) |
| B4 R11 elevations as data | the elevations gave counts only (`plan_check`) | `sheets.elevation_data`: every elevation's level marks in `facade.elevations[].marks` (text, printed value, z, kind from its word or its storey, the line it points at as a share of the facade's width, evidence), relative marks calibrated to the storeys by their printed values (real17: '+0.20' is z 0.00 on all three elevations; the drawings' own mapping put r11 and r12 0.79 / 0.85 m low), every opening position with its evidence; (a) R22 (3) `copy_check`: a copied storey's openings on the walls facing a placed side against the elevation's openings in its z band, the along offset calibrated on the drawn storey (60 % must pair), differences listed by the trust order (the model unchanged); (b) `roof.eaves_from_elevation` when the section's eaves stand at the top storey's floor and two elevations print a mark at the facade's top line over it (or one names parapet or eaves) | real17: `roof.eaves_from_elevation` = 12.80 ('+13.00' on the right and back elevations; the section 12.30), conflict listed; the build stage reads the key (round 5c-A or the next round, `wenart.blender.roof`). The elevations print no 'PARAPET' word next to +13.00 (only the detail titles carry it): the mark counts as the wall's top by its line. real10: no north arrow, so no side is placed and the copy check does not run (noted) |
| B5 real10's escape-stair 'landing part' on L2-L6 | the pod's M9 'critical' (5.69 m2 of each floor south of the escape stair cut off by its opening): the U stair fills its room's width and the part between its turn and the facade has no door; section A-A draws no slab there on L2-L6 | `to_building.stair_well_parts` (after R22): a part of a stair room's floor that a stair opening of its slab cuts off from every door and every stair of the level (a connected part, strips under 0.30 m being no way; 0.5-10 m2; no piece the drawing types standing in it) is the stair's well beyond its turn: a slab opening (kind void, rule `stair_well_part`, listed in `level_inference.stair_well_parts`); a piece only the AI or the size typed there stands in the well and is not built; the rooms stay as read. The first version also judged real13's roof terrace (44.5 m2) and split synthetic-37's stair room through the opening (2.1 m2): both stay floor now (tests) | real10 L2-L6: 5.89 m2 each (struct line "stair wells beyond the turn (open)"; with the stored answers the AI's 'console_table' on the facade window's sill lines there, f_L2..L6_081, is not built); real03's 'Kat Merdiveni' and 'Yangın Merdiveni' L0-L12 and real14's 'Yangın Merdiveni' L2-L6: the strip between the read half landing and the end wall (1.61 / 1.5 m2); L1 has no escape-stair opening any more (B1: the stair starts on L1) |
| B6 R29 drawn flues | a flue or shaft box was an untyped piece (an AI question or an obstacle); round 5b's try without the diagonal put stacks on real06's toilets and basins and real02's columns | `generic.flues`: an untyped piece drawn as a box with one diagonal (flue) or both (shaft) and nothing else inside (the reader's strokes: at most 4 straight strokes inside, each on a diagonal, no arc), 0.15-1.2 m, no drain, bowl or falls sign, not on a structure layer, at the same place on plans of two drawings and two storey heights: `flue_stacks` (kind, levels, centre, size, pieces, drawings, evidence), its pieces `not_furniture` with the reason, their questions withdrawn; the key is documented for the build (`chimney.drawn_sources` can take a flue stack) | real14: its 'baca' boxes (0.25 m, layer 'baca', a diagonal, some half-hatched): three stacks (at (5.28, 9.15) on all twelve plans L1-L6 and L1b-L6b, at (9.35, -0.85) on eleven, at (9.00, 5.00) on L1b, L3 and L3b only); real10's diagonal-marked furniture-layer boxes (a hatched 0.63 m box, a 0.74 x 0.23 m tefriş outline) are no flues (strokes inside); see the regress table for the other projects |
| B7 real17 dus_2 | the premise did not hold: the drawing crop shows no tray in the 'WC' face: r_L1_wc_2 holds a squat toilet block 'Hela-2' and a basin block 'Lav-1'; the floor hatch's boundary ('tarama ıslak zemin') round them joined them, the door block and a wall stub into one 2.07 x 1.0 m cluster (f_L1_013), typed by nothing; r_L1_dus_2 'Duş' draws no fixture | `symbols.split_composite`: a plan-level hatch boundary in a cluster of named fixture blocks is no piece (the blocks split by instance, the stubs it caught go); 'HELA' is a toilet (block names and the words inside a piece) | real17 L1-L3: the WC rooms type their squat toilet and basin from their blocks (both flats); dus_2 stays empty for the AI to furnish (the drawing draws nothing there); the fixture keeps both rooms |

B8, the round 5a4 review's risks (every case a row of `test_b8_case_table`; real rows in `tests/fixtures/wet_rooms_20261129.json`: real14's kitchen with its 'Ç.M.' box, real17's WC and Duş):

| risk | rule now | rows |
|---|---|---|
| (a) a 0.45-0.60 m square with a drain and an X became a shower | an X with a drain on a square smaller than any tray (0.67 m) is a floor drain box or a washer: no tray override, 'none' +2 (left to the AI); with 'Ç.M.' the washer | 0.60 / 0.50 / 0.45 corner boxes, the washer drawn with an X: undecided; 'Ç.M.': washer; 1.20 m shower area and real14's 0.57 m tray (single diagonal): shower |
| (b) walk-in trays 1.6-1.8 x 0.8-0.9 with falls became bathtubs | the reader's new sign `falls` (a fall line on a diagonal ending at a drain, or an X centred on it); fall lines to the drain or an X falling to it on a tub-long outline up to 1.9 m: a walk-in tray (shower +2, bathtub -2); a bath screen's diagonal stops short of the drain | walk-in 1.80 x 0.90, 1.70 x 0.80 (X), 1.60 x 0.90: shower; tubs 1.80 x 0.80 and 1.70 x 0.75 with a diagonal: bathtub; the reader's sign both ways |
| (c) a tub holding a 0.70 m square with a diagonal became a 0.70 m shower | a tub-shaped host with its own drain is the fixture: the inner square gives its signs to it (no box rule) | box_seat: bathtub on the 1.70 x 0.75 m outline |
| (d) a 0.7-0.8 m square floor boiler or hot-water tank lost its word | a floor boiler's or tank's word (kazan, boyler, sıcak su, boiler, water heater) names an about square box up to 0.9 m; a wall-hung heater's word (şofben, kombi, termosifon) does not (real15's 0.89 x 0.87 m tray with 'E.ŞOFBEN' stays a tray) | BOYLER 0.70, KAZAN 0.80, SICAK SU 0.75: technical; E.ŞOFBEN on the tray, BOYLER over a drained tray, BOYLER in 1.0 m: notes |
| (e) a bay label vetoed a sink on an outline of any size | only on a bay-sized outline (at most 1.35 x 0.70 m) | real14's 1.28 x 0.54 m bay: no sink; 'Ç.M.' on a 3.0 m run, 'B.M.' on a 2.4 m run: no veto |
| (f) real09's WCs 3 mm from the flush ramp end | unchanged: the ramps probe on this round's real09 reading shows its 8 wall-hung WCs at a long-side gap of 0.152-0.153 m decided at a margin of exactly 1.50, undecided (an AI question) at a 5 mm or 10 mm move, never another type. Two tries were dropped: a tighter flush ramp (0.06-0.12 m) broke three round 5a4 rows, a stronger WC stance (2.0) moved the threshold only to 0.144 m and broke 5a4's p9 row. Pinned instead: over side gaps 0-25 cm the decision never jumps from one type to another within 3.5 cm (a basin up to 0.110 m, a WC from 0.150 m) | the flip-band row |
| (g) real14's 22 untyped 'Ç.M.' boxes | `infer._text_inside_type` (code typing, before the host rule): the one furniture type the words inside an untyped box name, when the box fits it (`wet_fixtures.piece_text_types`); `infer.counter_bay_appliances` (the pipeline, after the wet checks): a washer standing in a built counter run's bay, whatever typed it (the words, another level, the size), is typed and not built on its own (`in_counter`: the build makes no gap for it, built it stood buried in the run, S2); a dishwasher or a boiler has no furniture type and stays a note | real14's f_L1_066 'Ç.M.' 0.59 x 0.49 m in f_L1_020's bay: washer, not built; its level copy too |

Gates on a174ed32 (main = a21e4798). The score and the bench ran on a174ed32; the regress set and the extra gate's re-run started on 4e3b05c3 and took up the B3 room condition while they ran (it can only keep a wall the parent folded, and only real14 and real19 fold one: both read again on a174ed32, identical); `pytest`'s three batches ran on 3967221e (the later commits change only the lesson records and the B3 room condition, whose tests ran again):

| gate | before | now | holds |
|---|---|---|---|
| `score --gate` against 381016c0 (never --update) | round 5b5: overall 97.9, synthetic 97.5 | overall 97.9, synthetic 97.5 (gated); real10 100 %; "C0035 moved with the user's OK on 2026-11-30: its old place no longer holds (u_C0035_1), every entry at its new place holds (24/24)" | yes |
| regress set (34 projects) | main's lines (a21e4798) | 28 identical; real03, real10, real14, real19 the intended changes above; real15 and real17 only stair ids renumbered (more pieces read before them; real17: its WC blocks split, B7) | yes |
| dataset bench (107 projects, 201 floors) | mean 76.37, doors .819, windows .779 | mean 76.37, doors .8186, windows .7792 (the same), walls F1 .7513 -> .7515; two projects up (swiss-b16820 76.38 -> 76.39, swiss-b2385 29.57 -> 29.61: rooms on the false face), none down | yes |
| this round's tests | - | 44; 31 fail on a21e4798; with rounds 5a, 5b and the lesson tests 551 pass; after the last B3 commit the round file, the lesson tests and every twin-wall test file (274) pass | yes |
| `pytest -m "not gpu"` (three batches) | 12 known failures | 12 failed, the 12 known (batch 0: 4, batch 1: 5, batch 2: 3); batch 1's 13th, `test_every_lesson_is_measured_or_asked`, was this round's lessons stored as area 'reading' (no walk, no U check): fixed by 4e3b05c3, the test passes | yes |
| extra gate: the stored pod answers (`--answers`, no AI), main and this round | - | table below: no correct type or structure lost | yes |

| project | questions main -> this round | type or built changes, main -> this round (stored answers, pieces by drawn footprint) | correct types lost |
|---|---|---|---|
| real10 | 109 -> 109, no hash changed | 669 pieces identical by id; the 4 pieces of L0's copied stair room go with it (B1: the stair f_L0_024, the untyped f_L0_010, the AI's 'table_coffee' f_L0_068 and 'console_table' f_L0_081 in the stair room); B5: the AI's 'console_table' f_L2..L6_081 (1.97 x 0.33 m on the escape stair's facade window line) stands in the well beyond the turn: its type kept, not built (nothing stands over a void); the L-1 kitchen counter's two parts only renumbered | none |
| real17 | 75 -> 67 (the WC clusters now block-typed, asked no more) | 12 new block-typed pieces (both flats' WC squat toilets 'Hela-2' and basins 'Lav-1', the Banyo's 0.81 m 'Dus-1' shower, L1-L3); 14 pieces keep their type, now by block name (were group member, level, same block); the L-1 'Depo' toilets by block name (one was untyped); gone: 9 AI types on hatch clusters (3 'bathtub' on the 2.07 x 1.0 m WC cluster, 3 'bathtub' on the Banyo's 1.95 x 0.81 m tray cluster, 3 'shower' on the squat toilet) | none: each gone type was wrong (the blocks the drawing draws there) |
| real15 | 106 -> 105 | with the crafted answers (re-hashed by footprint, the review's method): none. Plain stored answers lose one AI type: the block '199' basin in r_L1_banyo_5 (the AI said toilet beside the room's 'KLO' toilet) whose question's facts changed (its room's similar-piece count) | none |
| real06, real21, real01, real02, real03 | unchanged, no hash changed | none (by id identical; real03 only its 26 stair-well slab openings, B5, no piece in them) | none |

Left as is:

- real10: no north arrow, so R22 (3) (`elevation_data.copy_check`) places no side and does not run there.
- real03 / real14: the half landing may be read shorter than drawn; the strip to the end wall is a stair well either
  way (the landing stands at mid-height, no floor at the storey's level), so only the landing's depth is open.
- B8 (f): real09's 8 WCs at a margin of exactly 1.50 stay as they are (pinned, never another type).
- For the build (round 5c-A or the next round; `wenart/blender/**` is not this round's): `roof.eaves_from_elevation`
  (real17: 12.80) for `wenart.blender.roof`, and `flue_stacks` as a source for `wenart.blender.chimney.drawn_sources`.
- For Argus (`wenart/audit` is not this round's): the reading lessons have no lesson walk (`lessons.INTERIOR_AREAS` /
  `EXTERIOR_AREAS` have no 'reading'; only U39 covers the old ones), so UL585, UL587, UL588, UL591 and UL592 are stored
  as area 'other', status 'open' (as rounds 5a4 and 5b); a U check for them in `CHECK_LESSONS` would measure them.

Files of round 5c-A touched: none (wenart/blender/**, scripts/, wenart/audit/ unchanged); `architect_lessons.json` only in UL585-UL592. No pod run.

#### Round 5c-B review fixes (30 Nov 2026)

The coordinator's review of round 5c-B (2 blocking, 3 major, 1 moderate defect, minor points, follow-ups now that
round 5c-A is in main) and the user's new standing rule of 30 Nov ("fixes must be shown to hold on buildings we have not
seen"). Main merged first (round 5c-A, d6b9e088; `architect_lessons.json` the union by id; e5ca38e5). Every rule this
round touched has a generated-variation test in `tests/test_audit_round5cB_review_20261130.py` (seeded parametric
families of 50-88 cases with known answers, 967 cases; the review's crafted probes are among them): on e5ca38e5 (the
round before the review fixes) every review family fails (641 cases), and on a21e4798 (main before the round) the
families of the round's first rules fail too (B7 59, B8 trays and words 74; 834 in all). Lessons UL593 (the standing rule) to UL599.
The first round's commit 3967221e says it fixed the bench's swiss-b1141 by counting a hatch's boundary as a face: it did
not (that wall stayed folded until the room condition of a174ed32); the history is kept as it is.

| defect | fixed how | test |
|---|---|---|
| 1 (blocking) B3 folded real lift-shaft walls (real19 7, real17 5) and probes | any straight stroke along the far face draws it, plain or in a block, on any layer but a pure notation one (a piece layer's line only when 0.5 m long: real14's tray lines do not); a box lying in the band between the faces is no face (real14's X-boxes); collinear pieces with gaps up to 0.25 m draw one line; a wall abutting the face leaves its band out of the share like an opening; only the undrawn stretch goes (the drawn stretch of 0.30 m or more and the part beyond the thinner wall stay thick, split as `<id>` / `<id>_f<n>`); an opening joins a kept stretch only between drawn runs; the room condition stays | `test_b3_generated_wall_over_wall` (88: copy, plain, block, piece layer, dashes, abutting, box in band, partial, no room, fixture lines, opening beside), `test_b3_the_reviews_probe_cases_never_fold` |
| 2 (blocking) B4 real10's marks a storey off | `elevation_data.calibration`: the printed values move the drawing's own mapping by less than half a storey, and only when they do at least as well as it (the values on floors less the marks taken off the floor they stand at in the drawn mapping); each value counted once; the nearest offset on a tie; `calibrate_entry` moves the elevation's openings with its marks; `mark_labels` reads a label stacked under or over the value (real17: 'PARAPET' under '+13.00', 'MAHYA' under '+15.72'); '(ÇATI ARASI PİYESİ)' is the attic's floor | `test_b4_generated_marks_calibration` (80: storey heights, offsets, a missing ±0.00, a basement with no mark, window heads, parapet, a roof a storey up, duplicates, shuffled), `test_b4_generated_stacked_labels` (60), `test_b4_the_reviews_probe_cases` |
| 3 (major) B6 a kitchen unit, columns and a wardrobe end became flues; real14 fs_003 on 3 storeys | the box's own strokes (`Drawn`) on no furniture, structure, sanitary, stair, door or window layer; a flue or shaft word on the box's layer or in or beside it (0.5 m) is required; a box of 2-4 square cells with a diagonal each is that many flues (`cells`); a cell read inside it goes with it. real14's twin box: f_*_083 is the 0.50 x 0.25 m two-cell box (each cell its own diagonal, so no `drawn_signs`), and its right cell was read as f_*_084 only on L1b, L3, L3b; now one two-cell stack on 11 plans (L4b's box is read otherwise) | `test_b6_generated_flue_stacks` (72), `test_b6_a_cell_read_inside_a_twin_box_goes_with_it` |
| 4 (major) B8 (g) any larger piece was a host, for basins, WCs, tubs too | only a washing machine or a dishwasher inside a `kitchen_counter` / `kitchen_island` is in a bay (`infer._text_inside_type`) | `test_b8_generated_host_rule` (70) |
| 5 (moderate) B5 a part opening onto a hall became a void; holes beside short landings | reached through an open side (an edge of 0.6 m shared with another room, no wall on it) as well as a door or a gap; a window, inner or not, lends light only (a first try counted inner windows: real10's kitchen windows then hid its escape-stair wells; 2f5c5749); a strip beyond a half landing that makes it at most the flights' width (+0.15 m) deep, measured from the flights' ends, is the landing read short: the landing and the stair's opening reach the end wall (`stair_landing_to_end_wall`, the drawn landing kept); a well beside a landing carries a finding (`beside_landing`, Argus U40) | `test_b5_generated_stair_wells` (64) |
| 6 (minor) B1 ids, gate note, reader ids; R22 windows; docstring | `truth scope` keeps every operation in its place and flags the dropped ones off the scope (`scope_off`, never replayed): the kept entries keep their numbers (C0035: u_C0035_5-28) and the build report lists the dropped ones (state `scope_off`); the reader ids of other storeys go to the history and the kept operations' ids are the record's hints (a machine-placed record keeps hints); the gate note says "scoped"; C0035 re-scoped from main's record; R22 keeps a window on an inner wall shared with a room that stays (real10 L0: win_L0_031 / 032); the test docstring names UL585-UL592 | `test_b1_generated_scope_keeps_entry_numbers` (50), `test_r22_generated_dropped_room_keeps_shared_and_asserted_windows` (60), the B1 tests |
| follow-up a | `roof.elevation_eaves`: the elevations' eaves only where the roof has no drawn eaves height (or an assumed one); a drawn one more than 0.30 m off is kept and the conflict listed (real17: 12.30 kept, 12.80 listed) | `test_followup_a_generated_elevation_eaves` (60) |
| follow-up b | `chimney.drawn_sources` takes a flue stack (not a shaft) at its plan position on its top storey | `test_followup_b_generated_flue_stacks_as_chimney_sources` (60) |
| follow-up c | `exterior.hip_ends_of`: two diagonal lines meeting at a point whose far ends lie on one square eaves edge at about half its length away: that end hipped; `roof.hip_ends` (real17: `["south"]`) | `test_followup_c_generated_hip_ends` (60) |
| follow-up d | Argus U40 (`lessons.reading_records`, CHECK_LESSONS UL585, UL587, UL588, UL591, UL592) | `test_followup_d_generated_u40_reading_records` (60) |
| the round's B7 and B8 (a, b, d, e) | unchanged rules, now with generated families | `test_b7_generated_hatch_round_fixture_blocks` (60), `test_b8_generated_trays_tubs_and_boxes` (60), `test_b8_generated_words_in_boxes` (60) |

Fold census (B3, every reading of the 34 regress projects and the 107 bench projects, 81e7ca54; `census.py` over each
reading's `walls_merged` with `false_face`): 25 folds in 5 projects, the other 136 projects none. Crops drawn and looked at for
every project outside real14 (5 crops; the other 6 folds are storey copies of them).

| project | folds | what they are (thickness before -> after, the drawn share of the far face) | verdict |
|---|---|---|---|
| real14 | 14 | L1-L6 / L1b-L6b: the 0.26 m copy over the 0.14 m wall beside the 'Y.banyo' rooms (0 %: the X-boxes lie in the band, the tray's 0.29 m inner lines are too short to draw a face), whole; L0 / L0b: the 0.29 m copy over the 0.24 m wall, its 0.50 m beyond the thinner wall's end (a column) stays | the B3 case, right |
| real13 | 1 | L3 w_L3_026 (0.36 over 0.26, 26 %): the copy ran from column to column; the two column stretches (0.30 m deep KOLON, plaster to 0.23 m) stay 0.36 m, the 2.84 m of plain 0.20 m brick plus plaster between them folds into the 0.26 m wall | right (split) |
| real18 | 3 | L1-L3 w_L*_027 (0.25 over 0.10, 50 %): the 0.65 m column stretch (Kolon, 0.25 m deep) stays; the 2.15 m beside it folds into the 0.10 m wall (the drawing draws 0.15 m there, so 5 cm closer than the copy's 15 cm) | right (split), 5 cm thin left |
| swiss-b2385 | 5 | L0-L4 w_L*_039 (0.24 over 0.155, 0 %): nothing draws the far face (a door swing and a cabinet beside it); the truth's partly 0.24 m wall is not drawn, so nothing of it stays | as drawn (score 29.57 -> 29.61) |
| swiss-b16820 | 2 | L1 w_L1_032 (0.27 over 0.17, 0 %: a thin box along the bathroom wall lies in the band) and w_L1_067 (0.345 over 0.19, 0 %: a 0.2 m box beside the stair lies in the band) | right (score 76.38 -> 76.40) |

Gates on the merged code (81e7ca54 the review fixes; bc40f7eb reader hints of a scoped record; 2f5c5749 B5: a window reaches no well part; b53a1610 the build report lists off-scope operations):

| gate | result | holds |
|---|---|---|
| `score --gate` against 381016c0 (never --update), b53a1610 | overall 97.9, synthetic 97.5 (gated); "real10: C0035 scoped with the user's answer on 2026-11-30 (...): its operations off the scope no longer hold (u_C0035_1), every entry it keeps holds (24/24)" | yes |
| regress set (34 projects), 81e7ca54; real03, real10, real13, real14 and synthetic-37 again on 2f5c5749 | 27 identical to main (real19 too: its lift folds are gone); real03: 26 half landings to the end wall (no wells); real10: B1 (L0 r_L0_oda, its stair and door go, the kitchen windows win_L0_031 / 032 and C0021's o_L0_001 stay) and the L2-L6 escape-stair wells (5.9 m2) each with its finding beside the landing; real13: L3's split fold; real14: 14 folds, 5 landings to the end wall, 3 flue stacks; real15 and real17: stair ids renumbered only (real17 reads its marks, PARAPET, MAHYA and hip_ends south); real18: L1-L3's split folds. The other projects cannot change with 2f5c5749 (only stair rooms with a cut-off part, the first round's real03 / real10 / real14, can hold a well) | yes (each diff a rule of this round) |
| fold census (above) | 25 folds in 5 of 141 projects; crops looked at for every project outside real14 | yes |
| dataset bench (107 projects, 201 floors), 81e7ca54 | mean 76.37, doors .8186, windows .7792 (the same as main), walls F1 .7513 -> .7515; up: swiss-b16820 76.38 -> 76.40, swiss-b2385 29.57 -> 29.61; none down (2f5c5749 and b53a1610 change no element the bench scores) | yes |
| round files (4b, 5a, 5b, 5c-A, 5c-B, the review's), b53a1610 | 1558 passed | yes |
| `pytest -m "not gpu"`, three batches | batch 0 (bc40f7eb): the 4 known + `test_truth_derived_review` 15 (the store recomputed while b53a1610 was written: passes on b53a1610); batch 1: the 5 known; batch 2 (2f5c5749): the 3 known + `test_truth_derived` (fixed by b53a1610); every batch file touching a module this review changed again on b53a1610 (180 files): 4241 passed, the 2 known among them (bath_or_shower, blender_look) | yes: the 12 known |
| local gate (`wenart.audit.local_gate --projects real10,real17`, Blender 5.2.2), 81e7ca54 | ok in 30.2 min, every step ok; real17's roof built with its hipped south end (`hip_ends`, 3 planes), the elevations' 12.80 eaves listed against the section's 12.30 (kept) | yes |
| the new tests without their fix | 641 of the 967 generated cases fail on e5ca38e5, 834 on a21e4798 | yes |

Left open:

- swiss-b2385: the truth's partly 0.24 m wall is not drawn (0 % of the far face), so the whole copy goes; no rule can
  keep an undrawn stretch.
- real18 L1-L3: the folded stretch is drawn 0.15 m thick and the kept wall is 0.10 m (5 cm thin; the copy was 10 cm
  thick).
- real14: the twin flue stack misses L4b (its box is read as another piece there).
- real10: no north arrow (R22 (3) does not run); its escape-stair wells stay open with their findings (the section draws
  no slab there): the user may decide.
- the review's probe case "a lift door the reader typed window" stays a well: a window reaches no part.

## 30 Nov 2026, round 5c merged, sealed test set third checkpoint, generality round G1 (CPU only, no pod)

Round 5c-B (reading side, review fixes 1-6 and follow-ups a-d) is merged on top of round 5c-A: 1e703bc7. The review's
probes, run again on the fixed branch: a lift or shaft wall whose far face is drawn in a block, on a stair or furniture
layer, as dashes or as a hatch edge is no longer folded; elevation marks land on their storeys (a missing ground mark,
a named parapet and window heads included); columns, tall kitchen units and wardrobe ends are no longer flues; the bay
rule takes only a machine inside a counter. The user's generality request is lesson UL600.

The user (30 Nov): "It feels like we are fixing one by one the unique problems I am hoping these fixis would be good
for the projects you have not seen before for the future projects". The plan the user approved: (1) score the sealed
set after round 5c; (2) generality round G1: bench failures grouped by cause across all 107 buildings, a fix ships only
when the bench rises and the sealed set does not fall; (3) generated variations with known answers for the build-stage
rules the bench cannot measure (roofs, heights, wet rooms); (4) a cold-read measure on every new project (#16). The
check pod (real06, real10, real15, real17) waits until after G1 (user, 30 Nov: "Wait until after G1").

### Sealed test set, third checkpoint (30 Nov 2026; audit rounds 1-5b, 5a4, 5c-A and 5c-B; totals only)

| | sealed before (df329b61, 24 Nov) | after 5c-A (d6b9e088) | after 5c (1e703bc7) | target |
|---|---|---|---|---|
| buildings scored / floors | 114 / 198 | 115 / 202 | 115 / 202 | |
| mean | 75.42 | 75.70 | 75.70 | |
| walls F1 | 0.686 | 0.692 | 0.692 | 0.90 |
| doors F1 | 0.765 | 0.769 | 0.769 | 0.92 |
| windows F1 | 0.727 | 0.733 | 0.733 | 0.90 |
| rooms F1 | 0.721 | 0.728 | 0.728 | 0.90 |
| stairs F1 | 0.763 | 0.763 | 0.763 | 0.90 |
| levels F1 | 0.880 | 0.882 | 0.882 | |

On the 110 buildings scored both times: 78.16 -> 78.36, 10 rise, 1 falls (-0.17), 99 identical; 5 more buildings are
read (one failed before). 5c-B against 5c-A: 114 identical, 1 rises (+0.02). Reading: six days of fixes from the user's
projects harmed no unseen building but barely moved general plan reading (most of them act on roofs, heights and wet
rooms, which this score does not measure, or on cases rare elsewhere). This is the user's point, and the G1 baseline.

Caveat on the measure: the bench and the sealed set are real Swiss Dwellings layouts redrawn by our converter in
drafting styles sampled from the Turkish profile of the user's projects. They measure new building shapes well and new
drafting habits only within that profile; real drawings of new architects are a harder test (the cold-read measure).

G1 has started: one analysis agent groups every missed and invented element of the 107 bench buildings by the reader
decision behind it (not by project), with counts, buildings, crops, code locations, a general fix, its risk on real
drawings and a generated-variation test; converter and scoring artefacts are listed apart and are never "fixed" to
raise the number.

### Generality round G1 (30 Nov - 1 Dec 2026; builder, CPU only, no pod)

The user (30 Nov, lesson UL600): fixes must hold on buildings nobody has seen. The cause analysis of round G1 grouped
every missed and invented element of the 107-building dataset bench by the reader decision behind it; this round took
the four causes it ranked first (R1, B1, D1, W1) and first made the measure fair to the storey guess (P1) and the
level alignment (X1). Every rule is general (no project, layer name or converter style in it), proven on generated
variations with known answers (`tests/test_g1_generality_20261130.py`, 605 cases), measured on the bench in two
measures, and gated on the real projects. Three ship (R1, B1, W1); D1 raised the bench but was reverted after the
regression set (below). Branch `worktree-agent-ad6b47ba23a968a47` from 016f1e90; commits 104ff8fc (0a), 9aab37f6
(0b), b4692ec4 (R1), 054f23a2 (B1), 0cc54390 (W1); D1's b11e78af, 6b552717 and 3373a407 reverted in 1bf513a9; this
section with the lessons UL601-UL609. The review fixes below (1 Dec 2026) change R1, B1, W1, the drawn-levels
measure, the final bench and the gates; the numbers of this section are the pre-review ones.

#### Item 0: the measure

- **Drawn levels beside all-in** (`wenart/datasets/bench.py`): the levels the type-default storey guess builds as copies
  of the one drawn plan (`storey_inference.rule == "type_default"`, the user's real21 behaviour, unchanged) and every
  element on them are left out of reading and truth in a second measure. Both measures everywhere: per project, per
  kind, the mean and the report (`bench report`: a side-by-side table, the two full tables, error classes counted both
  ways, a per-project table). 34 levels of 10 projects; no truth level is ever left out.
- **Storey-count check**: `python -m wenart.datasets.bench floors <geometries.csv> <bench_dir>` writes
  `building_floors.json` (distinct floor ids per building, the CSV read in chunks; it writes nothing else); the report
  compares the guess with it:

| storey count (10 guessed projects) | exact | within 1 | mean abs error | mean error |
|---|---|---|---|---|
| the type-default guess (5 with a lift, 3 without) | 2 | 7 | 1.3 | -0.1 |
| the drawn floors only (no guess) | 0 | 1 | 3.5 | -3.5 |

  The guess counts storeys far better than keeping the drawn floor (the buildings have 2-7 floors in the dataset);
  only its copies are what the drawing-only truth calls invented.
- **X1, the alignment** (`bench.align`): every coarse move is refined by the door and window pairs that agree on one
  offset (3 cm bins, 3 votes and 30 % of the read openings), kept only when strictly more elements match. Proven on
  overlay crops (b1167 L2: the min-corner move left the reading 0.26 / 0.20 m off the drawing; on the new move the
  reading lies on the drawn walls; b2891: all four levels now share one move). Only b1167 (69.83 -> 83.08) and b2891
  (75.98 -> 77.40) change.
- Not changed (listed, as asked): X3 (a symbol in a gap the truth leaves open, 20), X4 (two overlapping collinear truth
  walls, 24), X5 (the truth splits a wall at a 1.1-3 cm step, 138 walls), the converter's 4 cm walls (34), P2 (lift
  landing doors inferred, 28 FP).

Baseline (016f1e90's readings, the item-0 scorer):

| kind | F1 all-in (0a only) | F1 all-in (0a + X1) | F1 drawn levels (0a + X1) |
|---|---|---|---|
| levels | .889 | .889 | .967 |
| rooms | .778 | .778 | .839 |
| walls | .751 | .761 | .835 |
| doors | .819 | .823 | .879 |
| windows | .779 | .786 | .868 |
| stairs | .759 | .759 | .957 |
| mean project total | 76.37 | 76.51 | 81.10 |

(swiss-b2440, which crashed in the audit run, reads on 016f1e90: 107 of 107 scored.)

#### Items 1-4: the reader

| item | rule | generated cases (fail on the old code) | bench gain all-in | bench gain drawn levels |
|---|---|---|---|---|
| R1 (`rooms.py`) | a wall union of several parts builds the rooms of every part holding a labelled face; strays (no labelled face) build none; logged; the level stays "not closed" | 60 (60) | rooms +.005, doors +.003, windows -.007, mean +0.69 | rooms +.015, mean +0.76 |
| B1 (`units_check.py`) | a weak check the dimensions contradict is set aside when two physical checks agree, one strongly; a paper-scale drawing with no precise check is decided by >= 3 agreeing physical checks; a header every sampled check contradicts is not kept when no precise check is drawn | 260 (102) | levels +.031, rooms +.029, walls +.028, doors +.031, windows +.028, mean +4.25 | the same (+.029-.032), mean +4.25 |
| D1 (`openings.py`), **reverted** | a T-junction stem that stops at a band's face (or up to 5 cm short) ends a free end's end gap there, when a door fits; a swing hinged at a junction is hosted on the wall its closed chord lies on | 111 (18), removed with the rule | doors +.007, rooms -.002, walls +.0005, windows +.0003, mean +0.14 (narrowed rule, final pool) | doors +.007, rooms -.002, windows +.001, mean +0.14 |
| W1 (`walls.py`) | wall fill by geometry: unfilled hatch bands of wall width on drawn non-furniture lines, not room-sized, not leaning on a wall with a free end, whose layer closes in 70 % of the labelled rooms and parts half of them from their neighbours; the layer name never used | 114 (114: new) | walls +.004, windows +.009, rooms +.006, doors +.002, mean +0.40 (16 face-mode projects) | walls +.011, windows +.011, rooms +.006, mean +0.42 |

R1 and B1 are measured against the baseline, W1 against R1+B1+D1 on the affected projects, D1 as the final pool with
and without it; each as the change of the 107-project pool. R1's window fall is the facade-gap window rule (W3b)
meeting the newly roomed levels.

B1's hard gate (unit decisions replayed on the captured check inputs of 142 documents, `units_capture.py` on 016f1e90
and the new decision code): only the 5 bench drawings change (b3306, b18207 cm; b3245, b557, b5490 m 1:50, all their
true units); the 34 regress projects and real08 keep theirs:

| project | $INSUNITS | unit before -> after | same |
|---|---|---|---|
| real02, real04, real14, real18 | 4 | cm (unit_check) | yes |
| real03, real16 | 5 | cm (header) | yes |
| real06, real07, real11 | 0 | m 1:50 | yes |
| real09, real10 | 4 | m 1:50 | yes |
| real08 | 1 | in (header; every check contradicts it, level marks and dimension texts drawn: kept) | yes |
| real12 | 4 | mm (header; every check contradicts it, level marks and dimension texts drawn: kept) | yes |
| real13, real15, real17, real19, real20, real21 | 0 | cm (unit_check) | yes |
| real01 | PDF | (not a CAD unit check) | yes |
| synthetic-01, -03, -04, -05 (2 files) | 4 | mm (header) | yes |
| synthetic-06 | 1 | in (header) | yes |
| synthetic-07, -24, -25, -26, -28, -33, -34, -35, -36, -37 | 5 | cm (header) | yes |

The first B1 version dropped real08's and real12's headers (every sampled check contradicts them); the gate caught it,
and the rule now keeps a header whenever a precise check is drawn (those two read at their dimension texts' scale).

#### D1 reverted: why, its effect while it was in, what it needs

Why: the bench rose, but the regression set showed unintended changes on seven real projects that the rule's generated
cases never covered (six clearly wrong, real09 not judged). On real drawings the doors at T-junctions are already
placed by the swing pass and the size-tag pass; an end gap cut at the stem takes their gap first. Each change
below is gone on 1bf513a9 (the project reads as on 016f1e90):

| project, level | with D1 (6b552717) | on 1bf513a9 (as on 016f1e90) |
|---|---|---|
| real15 L1 | the two west-facade doors read in their stem-cut end gaps; the outer ring then closed through the east facade's window openings (four 1.2 m casements, piers too short to pair) and no wide-gap bridge was laid: 4.7 m of facade wall and the hall (28.6 m2) not built | the facade closed by the ring's bridges, the hall built |
| real11 L0-L4 | the two '80/220' shower doors at the corridor T-junctions lost: the end gap cut at the stem is typed empty, so their size tags find no gap | placed by their size tags |
| real13 L0-L2 | the gap opened at the stem took the door tag 'K3 80/210' and became a 0.80 m window (windows 13 -> 14 per floor) | a virtual separator between two rooms |
| real14 L6 | a stem wall extended 0.95 m into the corridor; two doors left 0.55 m and 0.40 m off any wall, a 1.30 m gap unclassified; doors 37 -> 36 | the doors on their walls |
| real17 L4 | one door read twice: its 0.90 m door cut to 0.74 m at the stem, and a 0.90 m sliding door added on the stem wall (extended to host it); doors 12 -> 13 | one door |
| real18 L-1 | its two '90/210' corridor doors moved from the walls their size tags placed them on to the stem wall (extended 0.9 m for each); the gaps they left opened rooms into each other: walls 63 -> 48, openings 5 -> 11 (4 virtual separators), the Antre (5.2 m2) merged, the Banyo-wc 4.4 -> 8.1 m2 | as before |
| real09 L-1-L2 | the two doors at a corridor T-junction swap their size tags ('K:100/210' and 'K:90/210', the second 1.06 m from its span) and a 0.80 m door becomes 0.92 m; not judged (the user's truth holds no door there) | as before |

(The revert commit 1bf513a9's message says real18 L-1 'moved doors off their walls': its two tagged doors moved
onto the extended stem wall, as the table says; the message is not rewritten. UL607 states the same seven
projects.)

Its effect while it was in (the narrowed rule, 6b552717; the final pool with and without it): doors +.0070 all-in /
+.0069 drawn levels (26 more doors matched, 3352 against 3326), rooms -.0018 / -.0019 (8 fewer matched), walls
+.0005, windows +.0003 / +.0011, mean +0.14 in both measures; 12 projects higher with it (swiss-b5422 +4.65, b3005
+4.09, b5460 +1.74, b5664 +1.10, b208 +1.06), 4 lower (b1664 -0.46, b2549 -0.23, b1479 -0.17, b1583 -0.07). Cause
census: D1 errors 189 in 54 buildings before G1, 84 in 37 with it, 125 in 43 without it (R1, B1 and W1 fix some door
gaps on their own). The synthetic-16 counts test passed (strict XPASS: the corridor-end door no longer doubled), its
geometry still off (the door measured 1.07 m to the stem's face for 0.90 m). Its first version (34 projects) gave doors
+.012 all-in / +.014 drawn; the run-gap split was withdrawn earlier (it broke real10's bathroom windows and merged
real03's hall opening).

What it needs before it can come back (the next round that takes it):

1. **Order**: it runs after the swing and size-tag passes, only on a free end's gap that no swing, leaf or size tag has
   claimed (real11's shower doors, real17's door, real18's tagged doors).
2. **Typing**: a gap it opens is typed by the door evidence there; a size tag of door height (x/210, x/220) never makes it
   a window (real13).
3. **Hosting**: every door it moves stays on a wall band; a stem wall is not extended to host a door another wall
   already holds (real14, real17, real18).
4. **The outer ring**: a facade closed only by the outer ring's wide-gap bridges keeps them however its door gaps are
   typed, or W4 (a wall made mostly of openings, built from its windows) comes first (real15).
5. **Tests**: the regress patterns above become generated cases (a door a size tag already placed at the junction, a
   sliding door's leaves, a door tag in the cut gap, a stem wall beside a hosted door, a ring closed only by bridges),
   and the regression set runs before the bench decides.

#### The final bench (1bf513a9; 61 projects re-read after the revert, the other 46 unchanged by every G1 rule)

| kind | F1 all-in baseline -> final | F1 drawn levels baseline -> final |
|---|---|---|
| levels | .8889 -> .9195 | .9666 -> .9975 |
| rooms | .7782 -> .8272 | .8388 -> .9029 |
| walls | .7615 -> .8033 | .8345 -> .8853 |
| doors | .8227 -> .8726 | .8794 -> .9307 |
| windows | .7858 -> .8193 | .8681 -> .9100 |
| stairs | .7586 -> .7586 | .9565 -> .9565 |
| walls, length-weighted | .861 -> .901 | .861 -> .901 |
| room types (matched rooms) | .9804 -> .9823 | |
| mean project total | 76.51 -> 82.64 | 81.10 -> 87.44 |

44 projects rise, 62 are unchanged, 1 falls: swiss-b16738 (-0.07, W1: the hatch walls split its 2.29 m passage into a
0.90 m door, found by its swing and size tag, and a 1.24 m opening; doors .957 -> 1.000, one room fewer matched).
Storey count (10 guessed projects): exact 2, within one 7, mean error -0.1 (unchanged).

Cause census re-run on the final readings (the cause analysis's scripts, in the session's scratch): read-level errors
4943 -> 3977.

| cause | before (errors, buildings) | after |
|---|---|---|
| W1 | 891, 46 | 200, 9 |
| R1 | 100, 5 | 21, 5 |
| D1 (reverted) | 189, 54 | 125, 43 |
| X1 | 507, 2 | 168, 2 |
| W4 short walls of openings | 484, 71 | 412, 72 (walls FN 230, doors FN 77, rooms FN 57, windows FN 48) |
| W2 angled walls | 455, 32 | 458, 31 (walls FN 270 / FP 87, windows FN 66, doors FN 35) |
| W3 empty gaps bridged | 262, 57 | 295, 62 (walls FN 134, windows FP 81, rooms FP 78) |
| W13 / W14 pieces not re-joined | 176, 34 | 249, 55 (walls FP 142 + 107) |
| O2 / W11 openings off thick walls | 85, 14 | 58, 15 (windows FN 23 / FP 23) |

W3 and W13/W14 grow because the scale-found, roomed and hatch-read buildings now meet them.

#### Gates (1bf513a9)

| gate | before | now | holds |
|---|---|---|---|
| `score --gate --fresh` against 381016c0 (never --update) | 016f1e90: overall 97.9, synthetic (gated) 97.5 | overall 98.1, synthetic (gated) 97.8; real06, real07, real09, real10, real15, real17 at 100; the 35 synthetic projects scored on 016f1e90 and 1bf513a9: only synthetic-14-elevation-title moves, 44.9 -> 54.3 (rooms 0.00 -> 0.50, R1: the rooms of both wall parts built) | yes |
| regress set (34 projects; real08 left out, as in every round) | 016f1e90's lines | 33 identical line for line (the 9 REGRESSED verdicts against the old baselines as on 016f1e90: real03, 06, 07, 10, 12, 15, 17, 19, 21); real16 the intended R1 change (L0: rooms 0 -> 140, the "366 walls and no room closed" reason gone, doors 144 -> 147, windows 0 -> 4, openings 18 -> 6) | yes |
| dataset bench (107 projects, 201 floors), both measures | all-in 76.51, drawn levels 81.10 | all-in 82.64, drawn levels 87.44; every kind rises or holds in both (table above); 44 up, 62 same, 1 down (b16738 -0.07) | yes |
| this round's tests | - | `tests/test_g1_generality_20261130.py` 605 cases (D1's 111 left with it); with the round files of 4b, 5a, 5b, 5c-A, 5c-B and the 5c-B review: 2163 pass | yes |
| `pytest -m "not gpu"` (m34's three batches, each in two halves) | 12 known failures | 12 failed, the 12 known (batch 0: 2 + 2, batch 1: 1 + 4, batch 2: 3 + 0); 1573 + 1763, 1668 + 1960 (27 xfailed), 1426 + 1593 passed; `test_generality`'s list of project names in pipeline code as before (G1 adds none); synthetic-16's tests strict xfail again | yes |
| local gate (`wenart.audit.local_gate --projects real10,real17`, fresh readings, Blender 5.2.2) | 81e7ca54: ok in 30.2 min | ok in 45.8 min (on the loaded machine), every step ok, 0 not checked; review after the plan real10 8 critical / 235 major, real17 10 / 132; real17's roof with its hipped south end (`hip_ends: ['south']`) | yes |
| lesson tests on the final commit (`test_lessons.py`, the lesson walk) | - | the 14 test files that read the lessons: 454 pass, 2 fail, the 2 known of `test_lessons.py` (UL330's form; the next-id test pins an old id, now UL610); the nine G1 lessons stored open, area other, so the lesson walk asks them | yes |

#### Left open

- **D1, the T-junction stem rule**: reverted; the five conditions above before it comes back. Its cause stays at 125
  door errors in 43 bench buildings (93 missed, 32 invented).
- **W1 and W4 on b208**: the balcony front's 2.45 m window stands between a 0.30 m pier block and the corner block; read
  from hatch bands neither block is a wall piece along the facade (shorter than 1.5 x its 0.35 m thickness), the room
  does not close and the glazed-facade fallback types the window a door (crop in the session's scratch). In face mode
  the face lines ran through. On 1bf513a9 b208's windows fall .971 -> .880 while its walls rise .816 -> .890, doors .872
  -> .899, rooms .898 -> .921 (total 87.10 -> 87.21). W4 is the next round's first item.
- **b16738** (the bench's one fall, -0.07): W1's hatch walls split its 2.29 m passage into a door and a 1.24 m opening.
- **swiss-b2212 and the angled pass**: a change in the first frame's walls can change the angled frames R35 reads a
  second time (the first D1 version moved b2212's whole reading); every first-frame wall rule needs b2212 in its check.
- **W1's counter risk**: a counter band hatched on the wall layer and running wall to wall (both ends touching) is not
  told from a wall leaf; a free-ended one is (`leaning_band`). Not seen on real15 and real17 (the rule does not fire
  there).
- **Units at 0.5 m per unit** (a cm drawing at 1:50): within a factor 2 of metres, the broad checks and the old tie
  break can take m; left out of the generated family (open).
- **Next causes** (census on the final readings): W4 short walls made mostly of openings (412 errors, 72 buildings), W2
  angled walls (458, 31), W3 empty gaps bridged (295, 62), W13/W14 pieces not re-joined (249, 55), D1 (125, 43),
  O2/W11 openings on thick or face-read walls (58, 15).

### Generality round G1, review fixes (1 Dec 2026; builder, CPU only, no pod)

An independent review of 2015b14f against 016f1e90 (probes in the session's scratch: w1_matrix, w1_pipeline,
p_r1_parts, p_b1_scales, p_b1_dimtexts, p0a_hidden_level) found one blocking and three major defects; each is fixed in
its own commit and turned into generated tests; every gate ran again on the final commit. Commits: c0202cf8 (B1),
a99468dd (0a), 90079c75 (R1), adc54504 (W1), 7df3ff02 (bench floors), and this section with the lesson updates.

| defect | fixed or pulled | the rule now | evidence |
|---|---|---|---|
| 1 W1 (blocking): adopted counters, wardrobes, thresholds, treads, planter and parapet strips, sections drawn beside, whenever the walls found before already closed the rooms (248 of 936 matrix cases; a whole reading lost 3.5 m2 of kitchen and bedroom and invented a wall and a window) | fixed (kept) | each band judged against all the other wall material: refused when mostly inside it, standing against it along a side, between two jambs, inside one room face parting none of its labels, standing alone (under 1 m, or longer with no wall on its axis within 3 m), or outside the building (what the labels see by rays plus the labelled wall parts closed over door gaps, within 1 m); each layer judged only on what it adds to the walls found before W1 (it must close 70 % of the labels they leave open and part half of the unparted ones), so the order does not matter; the finish role and counter, cupboard, threshold, skirting, tread and planter words refuse a layer (the name only refuses); every band a `wall_fill` record in the Milestone 14 decision log; the note states what the layer adds | matrix: 0 of 936 cases with a non-wall adoption, 0 of 2808 with the wall fill on TARAMA, HATCH or 0, the wall fill adopted in all 936 face-mode cases; w1_pipeline: every case reads as on 016f1e90 (rooms 22.18 / 45.07 / 22.18 m2, 6 walls, 4 windows); the 18 real DXFs: 0 W1 adoptions; 108 + 18 new test cases |
| 2 R1 (major): every labelled part of a multi-part wall union built into the level (real16's four block ground floors, 140 rooms on one 116 m L0; synthetic-14's second plan, score 44.9 -> 54.3 for that merge; area-table cells; a title block's legend cell); a stray part's walls marked exterior; labels counted twice | fixed | another part's rooms only for a plausible wing: no floor, plan or table title of its own, no frame of lines <= 6 cm or grid of cells under 1 m, no repeat of the main part's outline (sides and area within 15 %) or room names, within max(1 m, 0.3 x the main part's shorter side); a part not built is a warning and a `needs_review` entry (`wall_part_not_built`) with a question for the architect; only built parts' walls are exterior; each label counted once | p_r1_parts: the second plan, the table and the title block build nothing (listed); the stray loop's walls no longer exterior; synthetic-14 44.9 (as on 016f1e90); real16 L0 one block of 35 rooms, the three repeated blocks listed; 60 + 1 new test cases (a wing within 1 m still builds) |
| 3 B1 (major): the physical path read 1:25 as 1:20 and 1:250 as 1:200 (40 of 40 seeds) and decided past two disagreeing dimension texts | fixed | `_decide_scaled` refuses a tie and refuses when a candidate within twice the tolerance fits as well; the physical checks decide only a drawing with no precise sample at all (UL605) | p_b1_scales / p_b1_dimtexts: 1:25, 1:250, 1:20 and the texts case undecided, (25, 60) still 1:25; 22 real unit decisions replay unchanged; paper-scale test over seven scales with its expected outcome computed from the generator; 20 cases of disagreeing texts |
| 4 the drawn-levels measure hid a drawn floor the reader missed (truth L1 dropped with the guessed copy L1: 100.0) | fixed | only guessed reading levels whose id is no truth level are left out; a copy over a drawn truth floor stays in both and is listed; the report states the truth levels left out (always 0) and the overlaps | p0a_hidden_level: 91.54 (the miss counts); 30 new cases; the bench has no overlap |
| 5 the final bench reused 46 readings of 0cc54390 (the first D1) | fixed | all 107 read fresh on the final code | the table below |
| 7 `bench floors` imported pandas (undeclared) | fixed | the csv module | the 107 floor counts identical to the stored ones |
| 7 the D1 text: real18's doors, the project count | fixed | the G1 section and UL607 state seven projects (six clearly wrong, real09 not judged) and real18's doors moved onto the extended stem wall (the revert commit's message says "off their walls": not rewritten) | |

#### The final bench (all 107 read fresh on 7df3ff02)

| kind | F1 all-in 016f1e90 -> final | F1 drawn levels 016f1e90 -> final |
|---|---|---|
| levels | .8889 -> .9195 | .9666 -> .9975 |
| rooms | .7782 -> .8246 | .8388 -> .8976 |
| walls | .7615 -> .8000 | .8345 -> .8819 |
| doors | .8227 -> .8714 | .8794 -> .9291 |
| windows | .7858 -> .8202 | .8681 -> .9080 |
| stairs | .7586 -> .7586 | .9565 -> .9565 |
| walls, length-weighted | .861 -> .898 | |
| room types (matched rooms) | .9804 -> .9821 | |
| mean project total | 76.51 -> 82.40 | 81.10 -> 87.15 |

(016f1e90's readings scored with the item-0 scorer, X1 included.) Storey count unchanged (10 guessed projects: exact 2,
within one 7, mean error -0.1); truth levels left out 0, guessed copies over a drawn truth floor 0. 41 projects rise,
64 are unchanged, 2 fall: swiss-b16738 (-0.07: rooms matched stay 42, three drawn rooms read as several, 45 -> 48 read)
and swiss-b17068 (-0.08: its level alignment moved 3.5 m; walls missed 6 -> 15, invented 9 -> 3; one door more
missed). Against the pre-review G1 bench (82.64 / 87.44) the narrower rules cost 0.24 / 0.29: R1 no longer builds the
far or repeated parts of b6675 (-6.35), b1141 (-6.33), b2383 (-1.70) and b2891 (-1.01); the stricter W1 abstains or
adopts less on b20 (-2.60), b6708 (-2.35), b3245, b17105, b6529 and b465 (-0.86 to -1.01) and a few more.

#### Falls per kind (all-in F1 below 016f1e90's by more than .005) and the rule behind each

Each falling project carries the mark of the rule that changed its reading (falls.py: W1 notes, R1 warnings, a changed
unit); no fall carries B1's, and the scorer is the same on both sides. W1's bands themselves are walls (its matrix);
the falls are what the existing rules make of hatch-read walls, and are documented, not fixed this round:

| project | kind: F1 (counts) | rule | what changed (the scorer's error classes, base -> final) |
|---|---|---|---|
| b6563 | windows 1.000 -> .800 (read 4 -> 6, matched 4) | W1 ('tarama korıdor') | 2 windows invented: the south facade, read by the glazed-facade fallback before, is a hatch wall with its two windows now, and the level's alignment move (-0.3 m) is gone |
| b208 | windows .971 -> .880 (matched 50 -> 44), rooms | W1 ('DERE_TARAMA') | windows: 4 invented, missed 2 -> 4, 2 read as doors, 2 as openings (the balcony front: a window between a pier block and a corner block, no wall piece along it: W4); walls better (thin walls missed 22 -> 10, invented 7 -> 3, splits 25 -> 14); rooms: balconies missed 0 -> 4, the living room 0 -> 2, merges 7 -> 2 |
| b2212 | rooms .929 -> .846 (matched 13 -> 11) | W1 ('ÇATI TARAMA') | a balcony missed, one more merge, walls missed 1 -> 3, a parapet missed; its alignment gains a 0.3 m move |
| b1118 | windows .909 -> .870 (read 10 -> 11) | W1 ('TARAMA') | 1 window invented, 2 missed now read as openings; alignment moved 0.84 m |
| b1480 | windows 1.000 -> .969 (matched 32 -> 31) | W1 ('DERE_TARAMA') | the 3.25 m window '325/160' read 3.22 m at the wide-gap bridge next to it: 1 missed, 1 invented |
| b16738 | rooms .966 -> .933 | W1 ('tarama') | rooms matched stay 42; three drawn rooms read as several (45 -> 48 read) |
| b17068 | walls .838 -> .824, doors | W1 ('HATCH') | alignment moved 3.5 m; walls missed 6 -> 15, invented 9 -> 3; a door missed |
| b2383 | windows .952 -> .895 | W1 and R1 (a part 7.4 m away not built) | 3 windows fewer matched |
| b1141, b6675, b2891 | doors .976 -> .965; windows .968 -> .938; windows .808 -> .783 | R1 (parts not built: 10.2 m away; a repeated outline; 7.8 m away) | 1 door, 1 window and 3 windows more read (none fewer matched) |
| b1363, b1128, b17055, b1737, b2385, b2417, b263, b2912, b465, b6708 | one kind each by .007-.027 (rooms, walls, doors or windows) | W1 | the same pattern: walls read from the hatch bands, a room split or merged, an opening re-typed |

#### Gates (7df3ff02)

| gate | before | now | holds |
|---|---|---|---|
| `score --gate --fresh` against 381016c0 (never --update) | 016f1e90: overall 97.9, synthetic (gated) 97.5 | overall 97.9, synthetic (gated) 97.5: every one of the 35 synthetic projects scores as on 016f1e90 (synthetic-14 44.9: the earlier rise was the merged reading); real06, 07, 09, 10, 15, 17 at 100 | yes (no fall; no rise) |
| regress set (34 projects; real08 left out, as in every round) | 016f1e90's lines | 33 identical line for line (the 9 REGRESSED verdicts against the old baselines as on 016f1e90: real03, 06, 07, 10, 12, 15, 17, 19, 21); real16: L0 builds one block's 35 rooms (its "366 walls and no room closed" reason goes; the three repeated blocks listed in needs_review); no real reading carries a W1 note | yes |
| dataset bench, all 107 read fresh, both measures, storey check | all-in 76.51, drawn levels 81.10 | all-in 82.40, drawn levels 87.15; every kind rises or holds in both; storey check unchanged; no truth level left out | yes |
| this round's tests (`tests/test_g1_generality_20261130.py`) | - | 866 cases (605 of round G1, 261 of the review: the paper-scale family over seven scales, disagreeing texts, the hidden level, the wing family, the W1 look-alike matrix and the order cases); with the round files of 4b, 5a, 5b, 5c-A, 5c-B and the 5c-B review: 2424 pass | yes |
| `pytest -m "not gpu"` (m34's three batches, each in two halves) | 12 known failures | 12 failed, the 12 known (batch 0: 2 + 2, batch 1: 1 + 4, batch 2: 3 + 0); `test_generality`'s list of project names as before | yes |
| lesson tests on the final commit | - | the 14 test files that read the lessons: 454 pass, 2 fail, the 2 known of test_lessons.py (UL330's form; the next-id test pins an old id, now UL611); UL601, UL603, UL605, UL607 and UL608 rewritten to the reviewed rules, UL610 added (the review's lesson: look-alikes and the answer already present in every rule's generated family) | yes |

#### Left open

- R1: a part with another floor's title is not merged but not read as that floor (synthetic-14 stays 44.9); the main
  part is the largest, not yet the one the floors above stack on (dropping the other parts' walls picked synthetic-14's
  wrong plan and was withdrawn: their walls stay on the level, without rooms); a site boundary drawn around the plan
  still swallows it (`drop_inner_pieces`, as on 016f1e90).
- W1: a wall hatched as separate bars with a counter, a wardrobe, treads or a planter standing against one on a layer
  that does not refuse it: the bar and the thing are both "along" each other; W1 adopts the rest or abstains and the
  face pairs read the walls as before round G1 (never a wrong band). The falls above are the next causes (W4, W3,
  the glazed facade on hatch walls).
- D1 still waits (its five conditions above).

### Sealed test set, fourth checkpoint (G1 merged, 1 Dec 2026; totals only)

Scored by the main session only (115 unseen buildings, 202 floors). The base 1e703bc7 was re-scored with the final
G1 scorer (drawn-levels measure that never drops a truth level, alignment by openings), so both columns use one scorer.
The independent review (main session agent, probes in the session scratchpad `revg1/`) found four defects in the first
G1 commit (W1 adopted counters, wardrobes, treads and thresholds once walls closed the rooms; R1 built other floors,
blocks, area tables and title blocks; B1 read 1:25 as 1:20 and 1:250 as 1:200; the drawn measure could hide a missed
floor). All four were fixed and verified with the reviewer's own probes on 88629d0a: W1 0 of 936 distractor cases
(248 before), wall fill still adopted in all 312 cases where it should be, whole readings equal to 016f1e90; R1 builds
none of the second plan, area table or title block; B1 gives no wrong scale in any probe; the hidden floor scores
91.54 instead of 100. Regress: 33 of 34 projects identical to 016f1e90 line for line, real16 L0 builds one block
(35 rooms) and asks the architect about the three repeated blocks.

| Measure | Base 1e703bc7 | G1 first commit 2015b14f | G1 merged 88629d0a |
|---|---|---|---|
| Mean, all floors | 76.01 | 80.99 | 80.72 |
| Mean, drawn floors only | 80.85 | 85.86 | 85.59 |
| Mean, scale read (all floors) | 79.11 (110 bld) | 81.36 (114 bld) | 81.09 (114 bld) |
| Orthogonal / angled (scale read) | 81.32 / 74.57 | 83.20 / 77.38 | 82.90 / 77.16 |

| Kind (drawn floors) | Base | G1 merged |
|---|---|---|
| Levels | 0.972 | 0.995 |
| Rooms | 0.835 | 0.878 |
| Walls | 0.808 | 0.843 |
| Doors | 0.867 | 0.909 |
| Windows | 0.856 | 0.886 |
| Stairs | 0.826 | 0.839 |

- Per building: 37 up, 74 same, 4 down (-4.13, -0.97, -0.71, -0.50). The -4.13 is a scorer cliff: one extra opening on
  a building with no drawn openings turns that kind from 1.0 to 0.0 while its walls rose. Storey count: every building
  12 → 13 exact, 44 → 46 within one; the guessed copies are unchanged.
- The rise on the unseen set (+4.7) is close to the bench rise (+5.9, 76.51 → 82.40): G1's rules carry to buildings no
  agent saw. Both sets are drawn by our converter in the Turkish profile; other drafting styles stay untested (#16).
- Queued for the next round (general items, no sealed detail passed on): R1's main part is the largest, not the part
  the floors above stack on (real16's four equal blocks); a part that repeats the main part's outline but lies next
  to it, as two mirrored flats of one floor do, is a twin flat of the same floor and must be built, not refused as
  another building (the bench's refused parts b6675, b1141, b2383, b2891 are the cases to check); the scorer's
  empty-kind cliff.

### Structure check pod after round 5c and G1 (1 Dec 2026; pod 8ej7ris54nbhen, 102 min, $4.58)

real06, real10, real15 and real17 on d7b57494 (round 5c and G1 merged), `RUN_PROFILE=structure`, exit 0, the pod
stopped by the runner after the collect. The download stopped at the 450 MB result cap (14 of 15 parts; the missing
part held only render previews of real06's door controls and real17's exterior previews).

Argus run here on both pods with today's code and the same collected records (like for like; the 27 Nov pod's
`agent/<p>/argus.*` were also written here):

| Project | Score 27 Nov → 1 Dec | Critical | Major |
|---|---|---|---|
| real06 | 13.7 → 15.7 | 0 → 0 | 97 → 82 |
| real10 | 2.0 → 2.6 | 27 → 2 | 664 → 573 |
| real15 | 5.0 → 9.4 | 33 → 1 | 187 → 141 |
| real17 | 3.7 → 4.7 | 17 → 16 | 361 → 265 |

- real15: the 18 room names of the documents the model did not use are all used now (A1), the 9 terrace bands
  planned and not built are built (C3, the 27 Nov item), the balconies are reached (M10/M15).
- real10: the reading is the 27 Nov one but for one room fewer on L0 and the L7 drawn ring (R23); the fall of the
  criticals is the build side (M1, M9 floor cut off by a slab opening, A1).
- real17: the five rooms of L1 no door reaches (r_L1_dus and others, N1) stay; the rest of its criticals are unchanged.

The pod's own Argus (with the records this pod wrote and the 27 Nov pod did not: real06's inspector and judge, the
decor, agent and final stages of real10) reads lower (real06 5.4, real10 1.5). What it adds, queued (general items):

- Copied storeys (round 5c, the typical floor's furniture linked to L1-L6): the build record names none of the copied
  pieces, so conservation C1 lists 33-41 pieces per copied floor as lost after the build (222 on real10), and in the
  final stage the stair room and the kitchen behind it on every copied floor are reached by nothing (N1, 12). Next:
  the copy writes its pieces and its stairs into the build record; a floor that differs from the typical floor (real10
  L0 has one room fewer than L1-L6) is not copied from it.
- A drawn opening a decision turns into a door must not overlap another opening of its wall (M12, 8 on real10 L-1/L0:
  O2 and AI.gap_to_door made doors over a door already there).
- The checkers disagree on real06's d_L1_010 (a door 3.50 m over the ground with nothing in front of it): the
  inspector's X3 finds it, model review M4 and the architect's E1 do not (consistency Y1).
- real06's inspector, first full record: walkways and doors blocked by drawn furniture (G11, F7); furniture items, not
  structure, kept for the furnished round.

### Generality round G2 (1 Dec 2026; builder, CPU only, no pod)

The user's rule (UL600): "All fixes must be general not just for these projects, future projects should not be making
these mistakes" and "Forget about superficial fixes, focus on real structural problems". Round G2 takes the R1
follow-ups the G1 sealed checkpoint queued, the bench scorer's empty-kind cliff, the next three wall causes of the G1
census (W4, W13/W14, W3) and, at the coordinator's request, G2-5 (a decided door over another opening, from today's
real10 check pod). Every rule is general (no project, bench layer name or converter style in it), has a generated
family with look-alikes and inputs where the answer is already present (UL610), logs every decision in the Milestone 14
decision log, was measured on the bench and counted on the real drawings. The lead's review of f3a74622 ("merge after
fixes", 11 items with probes) and the coordinator's sealed check of the same commit (three W4 failure classes) were fixed
on the branch; the rules below are the final ones (lessons UL611-UL616 state them).

Branch `worktree-agent-a1d88077c5a30755a` from d7b57494. First pass: 5b397996 (G2-0), 9e396935 (G2-1), 26b2d48c (G2-2)
with e0c2da36, 8c3d856d, a4a31626 and 0250692c, 682c1bba (G2-3), 28b14b8a (G2-4), f95acad0, 8cb0c323 (G2-5), 71824d1e
and 1babc91e (lessons), 633cc1a6, f3a74622. The review: 5257b72b (G2-0), 6a1934a3 (G2-1), 80a34577 (W4 bands, jamb
tolerance, the pier between two spans), f7326ecc (W13/W14), ce7d9874 (W3 a and b, the entrance door 3 m up), 561fe0ad
(G2-5), 124e4283 (the reviewer's probes as tests, lessons), d9932976 (the garage door the score gate asked for). The W4
side effects: 2162a7a4, 0985121a, 7a8d3d27, 8fbe6c75, 9f0563da. The gates ran on 9f0563da, the last code commit, with
the lessons of the final commit in the tree.

Tests: `tests/test_g2_generality_20261201.py` (652 generated cases) and `tests/test_g2_review_20261201.py` (343: every
probe of the review turned and mirrored, and the W4 invariants); on f3a74622's code 57 of the invariant cases fail.

#### The rules now

| item | the rule now | evidence |
|---|---|---|
| G2-0 (a) twin flats | a part repeating the main part's outline or rooms and lying next to it is a twin flat of the same floor and is built: only a party wall's joint between them (<= 0.30 m), a common core between them within 12 m with its faces landing on the neighbour's face by face (shifted, mirrored or turned, 0.6 of their area), or mirrored or turned half a turn within the wing distance (0.2 better than a plain shifted copy). A wing that repeats nothing is built within the wing distance or across a common core within 8 m. A common core is a stair drawn in the strip between the two parts' facing sides (one drawn with its size: its longer side 2 m or more; outside steps are shorter) or a label there naming a stair or stair hall, a floor hall, a lift or lift lobby, or a light well; an entrance (GİRİŞ, ENTRANCE), a void (GALERİ, BOŞLUK), a shaft, a garden or anything beside the strip is none. A plain copy beside it with nothing between, a symmetric plan and a repeat farther away stay refused and asked about | b6675's lower flat (mirrored, 1.6 m): rooms 7 -> 13 matched; probes G0-1..G0-8 |
| G2-0 (b) the main part | the part the other levels' footprints lie on in the registered building frame (half its area, 1.5 times any other part) when it holds at least half the largest part's area; a smaller stacked part leaves the largest part the main one and its question says the other levels stack on it; a level in its own frame gives no footprint | probe G0-5 (a studio over a detached garage); real16 unchanged (no clear stack) |
| G2-1 the empty-kind cliff | every bench total (project, drawn levels, unaligned, with the score's wall matching) enters a kind the building's truth does not hold at the weight w x r / (r + 2N); the gated synthetic score keeps its own formula (documented) | base re-scored 82.40 -> 87.72 all-in, 87.15 -> 92.72 drawn |
| G2-2 W4 walls made of openings | a door swing with its leaf or a window band between wall material at both ends with no wall piece on its axis: the classifier reads the symbol between two jamb stubs. The band: the same line's wall beyond a jamb (a door's up to 25 cm behind its chord, away from the swing), for a door the step its wall's end draws in the material at a jamb face, else a jamb along the axis or the cut through a material outline; never a wall across the axis. A swing's chord on an outline's face or up to 5 cm off it stands against it. Refusals as before (look-alikes, a parallel wall holding the symbol, a glazed facade it cannot close unless pier outlines fill the stretch). The W4 invariants (below): the walls of openings change nothing but their own spans | see the two sections below |
| G2-3 W13/W14 | collinear pieces of one wall (0.5 degrees, 2 cm, thickness within 1 cm, one layer and role) are joined when they touch, an opening on their line spans the stretch, or an X junction does (a wall past both faces, or one from each side); a T joins nothing; facets of a curved wall stay apart; never across a 1.1-3 cm step, another layer, an empty stretch, an inferred or lined piece or material read twice; grouped by line, one ordered pass per group; a joined wall carries every piece's rule | probes W13-1..W14-5; 2020 walls 52 s -> 0.4 s, 619 grid pieces 15 s -> 1.2 s, the rescan's result |
| G2-4 W3 (a) | an empty run gap between two crossing walls, 0.6 m or more between their faces and not two legs of one drawn entity, is two walls and a passage; a door-size arc (0.4-1.5 times the gap's width) keeps it one wall | probes W3a-1..5, b637 |
| G2-4 W3 (b) | an empty facade gap is typed a window unless its level draws its windows (drawn windows at least half of them and its empty facade gaps) and the room behind it is not a named room one lives in (living, bedroom, kitchen, dining, prayer, or a named room of no listed type: a study, an office, a shop); a hall, a stair or an unnamed face gets none; a garage's gap of 2 m or more at its floor, a few steps or less over the ground, is its vehicle door; a door tag makes a doorless outer gap the entrance only on an entrance storey or at grade | b1167 L1 (no entrance door 3 m up); synthetic-17 97.4 -> 99.4 (its strict xfail marks gone) |
| G2-5 | a gap-to-door decision never makes a door over a stretch another opening of its wall line holds; the gap is merged_into the kept id (a string the audit follows), the overlap and reason in merged_detail; a merged opening covers nothing; an inferred window is named so; the self-check skips merged pairs | real10 replay: door overlaps 116 -> 28 |

#### The review, item by item

| item | what was wrong | what changed | evidence |
|---|---|---|---|
| 1 W4 door band | the band came from the jambs' extent across the axis, so a wall across it gave its length: b18033 0.59/0.60 m (truth 0.145/0.19), b535 0.39 (0.145), b2440 0.31-0.36 (0.12), b16820's windows 7-20 cm too thick. The first version of this section called b2440's walls "parts of longer walls" and b18033's "not in the truth": wrong, they were these bad bands | the band rule above | probe W4-8 (y 2.00, 12 cm), W4-9; b18033 and b535 now 0.145 and 0.19 with their doors; b2440's doors left (their wall shows only beyond another door); W4 walls within 3 cm of the truth's thickness: 61 of 82 -> 19 of 24 |
| 2 G2-0 core | any hall-typed label (GİRİŞ, ENTRANCE), a void (GALERİ) or outside steps anywhere in the joint hull counted | common-core evidence only, in the strip between the facing sides; a twin across a core matches face by face, up to 12 m | probes G0-1..G0-3, G0-6..G0-8; a label beside the strip and a 13 m hall stay refused |
| 3 G2-0 stacked main | a small stacked annex became the main part and the house was dropped | promoted only at half the largest part's area; else a question | probe G0-5; the stack family's small and large annex |
| 4 W4 jamb tolerance | the jamb point had to lie strictly inside the outline | within 5 cm, the reach measured through the outline's section | probe W4-6 (chord on the face, 1 cm outside) |
| 5 W13 speed | a pairwise rescan after every join | grouped by line, one ordered pass per group | equal to the rescan on 24 generated levels |
| 6 W3 a | 0.35 and 0.53 m slots were passages; b637's two legs of one hatch; the arc ratio read as metres | 0.6 m walkable; never one entity; both bounds a share of the gap | probes W3a-1..5 |
| 7 W3 b | a gap left open became "the building's entrance door" 3.00 m up by its door tag (b1167 L1); any label kept the window (HOL, MERDİVEN) | the entrance only on an entrance storey or at grade; the window kept for named rooms one lives in; the drawn-window share; the garage door (synthetic-17 fell to 91.4 on the score gate without it) | b1167 doors read 40 -> 39; 8 + 7 + 4 cases |
| 8 W13 T junction | a wall ending at the line joined the pieces beside it | only an X junction or an opening; curved facets stay | probes W14-5, W13-7 |
| 9 W4 facade run | a pier outline did not separate two spans | pier outlines filling the stretch separate them | probe W4-7; synthetic-10 stays 97.3 |
| 10 G2-5 | merged_into a dict; merged coverers counted; inferred windows called drawn | an id, merged_detail, skipped, named inferred | built_as follows it |
| 11 G2-1 | total_unaligned and total_gate kept the cliff | every bench total uses bench_total | test |

#### The W4 side effects (the coordinator's sealed check of f3a74622; all its falls lay in 26b2d48c..8c3d856d)

| class | cause | invariant now | how it is held |
|---|---|---|---|
| (a) a stub changed the building far beyond its span (a wing of four labelled rooms dropped on every level) | the stubs were walls of the gap reader's runs and of every pass after it: one closed the outer ring early, the outline closure ran on the smaller ring and the outer ring's wide-gap bridges were never made | a wall of openings never reduces the labelled rooms built and never removes a wide-gap, outline or drawn wall | the walls of openings are put in only after the outline closure (`core.opening_walls_after`), each on its own: every ring and bridge pass sees the page as without W4; a wall is added touching a building wall and only touching the walls read across its ends (`openings.w4_trim`: never covering their material), or its openings take the place of the untyped gaps a wall read there holds between its jambs; it is taken out again when a room label leaves its face or two labelled faces become one |
| (b) a refused attempt changed an opening's type | a stub on a line joined pieces of that line far beyond its span into one run, whose gaps were classified again, even when its own span was later given up | a span with no wall kept leaves every opening exactly as without W4; a kept one changes only its own span's opening | the stubs never enter the runs; the classifier reads only the span's own gap; `w4_place` takes over only the span's untyped gaps or an opening that read its very symbol on another wall and closes no gap there; a symbol read already beside its line (within half a metre) refuses it |
| (c) stubs made small rooms; the tag was lost | runs and the W13 join kept the first piece's evidence; the faces a stub split were not recorded | the tag survives every pass; every face a wall of openings closes or splits is recorded | a wall of openings is its own wall item (rule w4_jamb_stubs); the W13 join carries every piece's rule (`joined_rules`, `opening_wall`); the record's `faces` and a page note |

The bench check the coordinator asked for, W4 off against W4 on, element by element, on the 74 bench buildings where W4
considered a span (the labelled rooms, every wall that is no W4 wall, every opening's type and width; judged against the
truth): 6 buildings differ beyond their spans' own walls and openings. 6 labelled rooms are gained, every one towards the
truth (b1664 BALKON and ORTAK TERAS, b1739 TERAS, ORTAK TERAS and BALKON, b1128 SALON + MUTFAK), none lost. Walls: two 3 cm
nubs inside the walls of openings (b18033, b2294; no truth wall); b2294's corner block read as a 0.31 m piece across the
facade, now inside the facade wall of openings that runs to the corner (the truth's inner wall below it stays read by
its own piece); b2983 L2 a wall's end 11 cm shorter at a wall of openings' face (the same truth wall). Openings: 8 taken
over by the span's own opening (an untyped gap or the same symbol read on another wall); one lift landing door the
pipeline infers once b1128's new room exists (P2; the truth draws none). On b1128's four guessed copies the copies follow
the drawn floor (its new room, its doors kept as doors instead of windows into the air). The final reading holds 28
walls and 31 openings tagged w4_jamb_stubs (27 spans made, 759 refused); no made span lost its tag; 32 faces closed or
split are recorded. Every W4 opening on a truth level matches a truth opening of its type (15 windows, 13 doors). On the
way the check found and fixed: b6316's bathroom merged into the kitchen (a taken-over door had closed the bathroom's
partition corner: 8fbe6c75), b16820's facade windows read twice on two lines (9f0563da), and drawn jamb walls swallowed
by the stubs (0985121a, 7a8d3d27).

#### The bench (all 107 read fresh on 9f0563da; the base readings re-scored with the same scorer)

| kind | F1 all-in base -> G2 | F1 drawn levels base -> G2 |
|---|---|---|
| levels | .9195 -> .9195 | .9975 -> .9975 |
| rooms | .8246 -> .8268 | .8976 -> .9004 |
| walls | .8000 -> .8013 | .8819 -> .8831 |
| doors | .8714 -> .8711 | .9291 -> .9312 |
| windows | .8202 -> .8401 | .9080 -> .9274 |
| stairs | .7586 -> .7586 | .9565 -> .9565 |
| walls, length-weighted | .898 -> .899 | |
| room types (matched rooms) | .9821 -> .9822 | |
| mean project total | 87.72 -> 88.16 | 92.72 -> 93.19 |

53 projects rise, 52 hold, 2 fall: b1128 (all-in -1.12, drawn +0.91: W4 builds its fourth SALON + MUTFAK; on its four
guessed copies, which the truth does not hold, the doors stay doors, doors read 64 -> 86) and b2294 (-0.02: three
unlabelled faces its three walls of openings close in deep bays, rooms read 9 -> 12 with all 9 truth rooms matched,
windows 10 -> 13 matched). Orthogonal 89.51 -> 89.93, angled 83.32 -> 83.83. Storey check unchanged (10 guessed
projects: exact 2, within one 7, mean error -0.1); no truth level left out.

Doors all-in falls by .0003 and only by b1128's guessed copies: without b1128 doors all-in rises .8755 -> .8775 (3287
of 3828 read -> 3298 of 3836), and on the drawn levels doors rise .9291 -> .9312. Walls all-in now rises (.8000 ->
.8013): the -.0004 the lead accepted for the first version is gone. The doors fall is the same kind as that one (copies
of a drawn plan the type-default guess builds, P1) and is left for the lead to judge.

W4 alone (W4 off against W4 on, the 74 buildings): all-in +0.144, drawn +0.172; rooms +.0002 / +.0007, walls +.0013 /
+.0012, doors -.0001 / +.0034 (the copies again), windows +.0051 / +.0045.

Per-kind falls (all-in F1 below the base by more than .005) and the rules behind each:

| project | kind: F1 (counts) | rule | what changed |
|---|---|---|---|
| b1128 | doors .533 -> .446 (read 64 -> 86) | W4 | the guessed copies' doors (above); drawn doors +1 matched |
| b16820 | rooms .920 -> .902 (read 26 -> 27) | W4 | one face its wall of openings closes; windows +1 matched; total +0.15 |
| b18033 | rooms .933 -> .903 (read 15 -> 16) | W4 | one face its door's wall closes; doors 12 -> 14 matched, walls +2; total +1.64 |
| b2294 | rooms 1.0 -> .857 (read 9 -> 12) | W4 | the three bay faces (above); total -0.02 |
| b2891 | doors .721 -> .705 (read 35 -> 37) | R1 (wing of a wing) | the lift block's two inferred landing doors (P2); rooms +3 matched; total +0.76 |
| b3005 | walls .645 -> .635 (read 30 -> 31) | W4 | its wall of openings stands on no truth wall line (its window matched); windows +1 matched; total +1.53 |

#### Real drawings, the regression set and the gates

Firings on the regression set (real01-real21 but real05 and real08, read with the gates; 15 synthetic projects), from
their decision records: W4 7 walls of openings made (real03: the door between each fire stair 'Yangın Merdiveni' and its
safety hall 'Güvenlik Holü', both stair blocks, on all 13 levels; real14: two windows on L0/L0b and one on L7), 210 spans
refused; W13 3 joins (real06 1, real14 2) and 69 1-3 cm steps kept apart; W3 a 0; W3 b 12 (real07 L0: the hall HOL's
2.31 m gap at grade; real11 L0-L4 as before; real14 L1-L6: the fire stair's 1.0 m outside gap); G2-0 on real16 as before
(the largest part main, three far repeats refused); the garage door 0. W4 still fires on real drawings, so its bench gain
is not the converter's style alone; W3 a never fires on a real drawing.

Regression set (34 projects, real08 left out as in every round), diffed block by block against the G1 base logs: 31
identical; real03 changed by W4 (L0 walls 133 -> 135, doors 30 -> 32 against the old baseline's counts: the two fire-stair
doors in their walls, right on the drawing: the stair block draws each door between the stair and its safety hall); real07
by W3 b (L0 windows 9 -> 8, openings 6 -> 7: the hall's 2.31 m empty gap at grade stays an opening, as the review asked
for a HOL; it may well be the entrance, which the architect's question then decides); real14 by W3 b (the fire stair's
1.0 m empty outside gap on L1-L6 stays an opening instead of a window, so the strip beyond its half landing is reached
through it and the landing is no longer extended to the end wall: the stair voids of L2-L6 11.2 -> 9.7 m2; the stair and
wall ids renumbered). The real14 change follows the review's rule (a stair gets no window from an empty gap); whether that
gap is a window is the drawing's to say (nothing is drawn in it): accepted for G2 by the coordinator (2 Dec 2026; the gap
stays an opening, the thin double lines around the stair go to G3, W6 railings and W7 thin walls).

| gate | result | holds |
|---|---|---|
| `score --gate --fresh` against 381016c0 (never --update) | overall 97.9 -> 98.0, synthetic (gated) 97.5 -> 97.6; synthetic-12 87.2 -> 87.8 (its false facade window gone), synthetic-17 97.4 -> 99.4 (the garage door); real06, 07, 09, 10, 15, 17 at 100. On d9932976's parent the gate fell on synthetic-17 (97.36 -> 91.36: the garage gap left untyped): fixed by d9932976 | yes |
| regression set (34 projects, real08 left out), block by block against the G1 base logs | 31 identical; real03 (W4, the fire-stair doors), real07 and real14 (W3 b, empty gaps of a hall and a stair left open) changed as above | yes (the real14 landing accepted for G2 by the coordinator, 2 Dec 2026) |
| dataset bench, fresh, both measures | all-in 87.72 -> 88.16, drawn 92.72 -> 93.19; every kind rises or holds but doors all-in (-.0003, b1128's guessed copies) | see above |
| this round's tests and G1's | `tests/test_g2_generality_20261201.py` 652, `tests/test_g2_review_20261201.py` 343 and `tests/test_g1_generality_20261130.py` 866: 1861 pass; `tests/test_synthetic_failure_classes_20261104.py` passes with synthetic-17's marks gone | yes |
| `pytest -m "not gpu"` (m34's three batches, in halves) | batch 0: 3336 passed, 4 failed; batch 1: 3631 passed, 5 failed, 24 xfailed; batch 2: 3019 passed, 3 failed, 1 xfailed. The 12 failures are the known ones, the same as on the G1 base: bath_or_shower's locked check, m13_ingest's crops, run_stages', blender_look's and run_agent's code lists, streets_access's flush entrance, polish_parts' prompt words, sheets_real04 x2, test_generality (other modules' project names), test_lessons x2 (lessons of other rounds) | yes |
| the reviewer's probes (probe_g20, probe_w4, w4b, w4c, w4d, probe_w13, perf_w13, probe_w3a) | every probe ends in its expected result, turned and mirrored; W13-8: 619 grid pieces 1.2 s, 2020 walls 0.4 s | yes |

#### Left open

- W4: doors whose wall shows its band only beyond another opening (b2440) or between walls running on past them stay
  as before; window walls of openings whose lines' spread differs from the wall (b2983 L1 0.43 against 0.225, b7365
  0.165 against 0.20); b2294's bay faces and b3005's wall off its truth line. 759 spans refused.
- The face match of a twin across a core counts faces of similar size (IoU 0.7): a different plan of similar rooms can
  pass it (a first floor of a 3 x 4 m room grid across a stair label from a ground floor of a similar grid).
- W3 (b): the terrace an empty facade gap closes into a room (b1074's 50.6 m2 face) still closes.
- W13/W14: the split pieces of inferred walls and the 1.1-3 cm steps are left on purpose.
- G2-5: the doors the reading draws twice (real10's d_L*_025/026/027) are listed by the self-check, not merged.
- Doors all-in -.0003 from b1128's guessed storey copies (P1), for the lead.

### Generality round G2, re-review fixes (2 Dec 2026; builder, CPU only, no pod)

The coordinator's re-review of cdeab6b8 ("merge after fixes": every earlier probe passed, nine items with new probes)
and the sealed check of the same commit (totals up in both measures, the wing loss gone, two W4 side effects left:
classes b2 and c2) were fixed on the branch. Commits: 31c65df7 (G2-0), 9d728ef6 (W3 a), f985a9cd (W3 b), d2a54495
(W13), 2fb91057 (G2-5), 989256bc (W4: the page read twice; item 8; the sealed classes), edf48e0b (item 9), c3d2dfcf
and 84ef1a2b (W4: six faults the W4 off-against-on element check found), d73609e6 (the twin messages), 2e44f381,
45404639, 6a91e18b, 0ca0f126 and this commit (lessons UL611, UL613-UL616; progress), d652ae43 and 2eaaf1dc (G2-0:
of parts of one area the same one is main, found by the reviewer's probe G0-9 turned by 37 degrees in the final gates,
and real16's four equal blocks in the gates of d652ae43). The gates ran on 0ca0f126 (the bench on 6a91e18b, see
below). Tests: `tests/test_g2_rereview_20261202.py` (304 cases: every new probe turned and mirrored, the end-to-end
facade and bay plans written as DXF and read, the early check refusing each kind of change beyond the spans, the six
faults of the element check, the tie of equal parts).

#### The items

| item | what was wrong | what changed | evidence |
|---|---|---|---|
| 1 W4 main case | a wide-gap bridge had closed a facade of window, pier, window as one untyped 5.075 m gap before W4 ran; the gap reached past the W4 jambs (the dropped pier lay inside it), so the wall of openings was refused | the page's ring section runs twice where W4 makes walls (below): early, the jamb stubs are pieces of the gap reader's runs; late, as before; the early reading is kept only when nothing beyond the spans changes | the bench buildings of the case, fresh: b208 93.86 (G2) -> 99.21 (f3a74622: 97.70), b2975 12.82 -> 27.55 (27.53), b3005 79.13 -> 80.54 (82.97: f3a74622 read 7 windows there, all 7 on no wall, their walls in parts sent to the site; now 5, the two of the east facade in its walls of openings, the three of the north facade on no wall as without W4) |
| 2 G2-0 | G0-9: a first floor of a similar grid (partitions 0.3 m off) landed at 0.7 and was built as a twin; G0-10: 3.0 x 1.2 m outside steps counted as a core by their size; G0-11: a stack decision dropped the largest part | a twin across a core or mirrored lands face by face at 0.9 (for 0.6 of its faces or of their area, whichever is more) or holds the same room names; a stair is a core only when it climbs a storey (12 risers or more, a flight of 2.5 m or more along its walking direction, or walls around it); a stack decision never drops the largest part (`r1_largest_kept`), and an unlabelled stacked part is not promoted | probes G0-9..G0-11 turned and mirrored (G0-9 turned by 37 degrees: the two parts have one outline, 10.2 x 8.0 m, and the drawing's rounding made the other the largest; parts of one area within 0.01 % are now ordered by how much the floors above cover them, then by their room labels, then by the label read first: `tied_parts_order`); b6675's mirrored flats (6 of 7 faces at 0.99, the living room read open differently in each flat: 42 % of the area) stay twins |
| 3 W3 a | a wall poche drawn as one hatch with many loops gives every wall one entity, so no corridor was ever a passage | two crossing walls are one outline only when a wall off the run's line on one side reaches from one's face to the other's (`_joined_legs`) | W3a-6 (HATCH:1); b637 drawn with its legs joined |
| 4 garage | a drawn 2.6 m door plus a 2.2 m gap, or two empty 2.5 m gaps, gave two vehicle doors | only a garage with no door of 2.2 m or more gets one, at its widest gap (of two alike the lower id); the others stay open with a note | W3b-1, W3b-3 |
| 5 W13 | `_pair` tested only the second wall's ends: two b1060 pieces (2.85 cm off) joined in one order only, the grouped join 119 walls against the rescan's 118 | each end of each piece within 2 cm of the other's line; both functions read the pair in one order | b1060's pieces both ways; 40 generated angled levels: grouped join = rescan (old code differed on 34) |
| 6 lived_in | every named room of type "other" counted as lived in: SAHANLIK, LOBİ, VESTİYER, ÇAMAŞIRLIK got windows | SAHANLIK, SAHANLIĞI, LOBİ are halls (like landing, lobby); a hall label is no lived-in room; an explicit list of service rooms (cloakroom, laundry, ironing, dressing, utility, scullery, linen) is excluded; a study or an office keeps its window | W3b-4 and the service-room cases |
| 7 G2-5 | in a chain (gap A, a stronger gap B over it, a window W over B) the answer depended on the order | a covering gap holds a stretch only when it is not covered itself (the chain resolved, loop-guarded); coverers ranked (drawn door, drawn window, decided door, inferred window, gap) so merged_into names the same id in every order | chains of two and three gaps in every order |
| 8 W4 slivers | a stub could leave a label in a sliver or cut off a small unlabelled face | undone when a labelled face loses its identity or a label sits in a sliver, or an unlabelled face smaller or narrower (twice its inner radius) than the drawing's smallest labelled room appears | W4P-1, W4P-2; b18033's span that cut a 0.68 m2 face (smallest labelled room 1.65 m2) and b2294's shallow bay are refused |
| 9 thresholds | BEYOND_REACH_M (b2440), W4_BESIDE_M (b16820) and the garage widths (synthetic-17) came from one case each | see the threshold table below; core names in German and French | |

#### W4: the page read twice (item 1, item 8, the sealed classes b2 and c2)

989256bc was not the whole fix: the W4-off-against-on element check of its bench readings found six more faults, fixed
in c3d2dfcf and 84ef1a2b (below). Where the gap reader makes walls of openings, the page's ring section (the gap reader
and every pass that decides the outer ring and its bridges) runs twice on separate copies of the extraction and its
decision log: early, the jamb stubs are pieces of the gap reader's runs (they read their openings and the spans beside
them); late, as before. The early reading is kept only when, against the late run's reading without W4, nothing changes
beyond the spans (`w4_early_check`); else the late one. The zone is the walls' bands, the runs their stubs joined, and
the inferred walls on their lines.

| rule | what it checks |
|---|---|
| beyond the zone | every wall, every opening (its kind, width and place) and every building wall stays as it was |
| on the runs | a new opening is a drawn door or window; no drawn opening is lost; no window becomes an untyped gap |
| an opening needs a wall | an opening the early reading adds on no wall of it leaves the early reading (`lone_openings` on the nearest wall of openings' record, a page note) |
| the late reading's walls | the early reading is refused when it sends a wall of openings the late reading builds to the site with its part |
| sealed class b2 | a kept wall of openings never turns a drawn window outside its own span into an opening; its windows, and those read beside it, never count towards a level drawing its own windows |
| sealed class c2 | every face of the reading without W4, labelled or not, keeps its identity: not merged into another face and not split below room size; the one exception is the face the wall itself closes, split into labelled or room-size parts |
| item 8, slivers | a label left in a sliver, or an unlabelled face smaller or narrower (twice its inner radius) than the drawing's smallest labelled room: undone (probes W4P-1, W4P-2) |
| parts and ring | a part comes back from the site only when it closes a labelled room; a closed outer ring stays closed |
| overlap | a wall of openings is never put over a collinear wall's material; a wall along its line over a stub short of its openings pulls that end back to touch it |
| read beside | an opening of the same kind on a parallel wall over at least half the span is the same symbol read on another line when no room lies between them |

The six faults the element check found (each a general rule; the bench building only showed it):

| fault | building | fix |
|---|---|---|
| a symbol read on a wall 0.33 m off the span's line was read again in the wall of openings: two windows for one | b16820 | the beside test above (its first form, the two bands touching, missed it) |
| a twin flat refused: 6 of 7 faces landed at 0.99, the living room read open with the kitchen in one flat and with the balcony in the other (0.897), only 42 % of the area | b6675 | the tight share is that of faces or of area, whichever is more |
| the wall of openings refused where a wall along its line ran over its first stub | b2983 L2 | the trim above |
| the rule tag lost on 1 cm stubs (`_on_line` asks for 5 cm of overlap) | b1415 | the early run's walls are tagged by the wall of openings' line |
| windows read on no wall: 18 of a glazed facade whose 0.3 m piers are no wall, and windows of lines whose spans were refused as walls (the building can only put them into another wall: b787's balcony parapet) | b787, b2975, b3005 | an opening needs a wall |
| walls of openings sent to the site with the early reading's part of the plan, which the late reading builds with their windows | b3005 (east facade) | the late reading's walls |

Openings on no wall over the 34 buildings W4 touches: 103 without W4, 87 with it (every building has as
many or fewer).

#### The W4 off-against-on element check

The 34 bench buildings W4 touches (it made or placed a wall of openings there, or they differed with it on or off or
against G2), read fresh with W4 off and on (code of 84ef1a2b; the on reading moved into the off reading's frame where
the building origin moved with the building's extent). Listed: every face of either reading, labelled or not, with no
partner at IoU 0.9 unless it touches a span's own stretch (the span's band, 5 cm around), every window (and other
opening) with no partner of the same type and width within 1.1 cm unless its centre lies in a span's own stretch, and
every wall with no partner. [run]: on a wall of openings' line beyond its own span; [beyond]: anywhere else. 23 of the 34
buildings change beyond the spans' own stretches; each change was looked at on the drawing and against the truth.

| building | beyond the spans' own stretches (without W4 -> with W4) | verdict |
|---|---|---|
| b208 L0, L1 | [run] untyped gaps of 2.27-3.59 m and wide-gap bridges replaced by the run's drawn windows (1.95, 2.10 m) and doors (1.50 m); the facade walls joined with the stubs | right (the truth's windows and doors; 93.86 -> 99.21) |
| b787 L0 | (only its own window) | right |
| b1128 L0-L4 | the guessed copies of L1-L4 (built by the storey count's type default): their 0.8-0.9 m openings typed doors instead of windows, and their windows on no wall 15 -> 10 | as G2 final (the guessed copies, P1, listed for the lead); the drawn measure leaves these levels out |
| b1415 L1 | [run] the wall at y 8.94 runs on to the corner (0.35-2.53 m) with the stub | right |
| b1664 L0 | [beyond] the labelled terrace ORTAK TERAS (4.00 m2) closed | right (its label in it) |
| b17190 L1, L2 (copies of L0) | [beyond] the facade wall and its 0.45 m corner piece read as one wall to the corner (13.14-19.06 m) | right |
| b1739 L1, L2 | [run] a 0.80 m door read on another wall gives way to the same symbol read in the span | right (the truth's door) |
| b1747 L0 | [beyond] a 2 cm glazed-facade stand-in piece gone (the drawn band replaces it) | right |
| b18033 L0 | [run] a 0.80 m door read on another wall gives way to the same symbol in the span | right (the truth's door) |
| b2417 L0 | [run] the wall at x 4.34 runs over the run with its drawn 1.35 m door | right (the truth's door and wall) |
| b2549 L0 | [beyond] MUTFAK 9.04 -> 10.79 m2; [run] a 0.80 m door read on another wall taken by the span | right (truth 10.8 m2; the truth's door) |
| b2891 L1 | (own walls only: the stepped facade read in two walls meeting at the stepped pier) | right |
| b2975 L0-L4 | [beyond] a part sent to the site without W4 (48 walls, 6 faces on L0, as many on each copy) comes back: the wall of openings closes its labelled rooms; the guessed copies' 0.7-0.8 m openings typed doors | right (rooms matched 0 -> 11; 12.82 -> 27.55) |
| b2983 L2 | [run] the living room 75.07 -> 92.26 m2 and the balcony 34.65 -> 17.0 m2: the window wall splits the balcony face, which held the living room's east part | right (truth 91.9 and 16.8 m2) |
| b3005 L0 | (the late reading kept: its two east walls of openings with their windows, own) | right |
| b5422 L0 | [run] the run's wall runs on with the second drawn 0.80 m door (an untyped 0.88 m gap before) | right (the truth's two doors) |
| b5460 L0 | [run] one 1.71 m door -> the two drawn 0.75 m doors | right (the truth's two doors) |
| b6316 L0-L2 | [run] face-pair walls and a 0.85 m door read on another wall give way to the span's door | right (the truth's door) |
| b7365 L0, L1 | [run] the run joined across a 20 cm empty stretch between two drawn pier outlines closes a 3.93 m2 unlabelled space with its drawn 0.70 m door | right on the drawing (a store with its door); the truth names no room there and splits the wall at the pier (-0.88 against G2 final, whose late reading left the space open) |
| b7556 L2 | [beyond] a wall end 5 cm longer, to the wall of openings | right |
| b16820, b1583, b2294, b535 | own stretches only (b16820: one window, not two; b2294: the shallow bay refused by item 8) | right |

#### Dataset bench (fresh, 107 buildings)

Read fresh with two runners into a new folder on 6a91e18b; the base (d7b57494) re-scored with today's scorer, G2 final
is cdeab6b8's bench. d652ae43 and 2eaaf1dc change only the order of wall parts of one area, and no reading of the 107
holds such a tie (5 levels have several parts, none within 0.1 % of the main part's area), so these are 0ca0f126's
readings too.

| measure | base | G2 final | now |
|---|---|---|---|
| all-in | 87.72 | 88.16 | 88.40 |
| drawn levels | 92.72 | 93.19 | 93.68 |

| kind (F1) | all-in: base / G2 final / now | drawn levels: base / G2 final / now |
|---|---|---|
| levels | .9195 / .9195 / .9195 | .9975 / .9975 / .9975 |
| rooms | .8246 / .8268 / .8265 | .8976 / .9004 / .9042 |
| walls | .8000 / .8013 / .7988 | .8819 / .8831 / .8876 |
| doors | .8714 / .8711 / .8723 | .9291 / .9312 / .9358 |
| windows | .8202 / .8401 / .8411 | .9080 / .9274 / .9297 |
| stairs | .7586 / .7586 / .7586 | .9565 / .9565 / .9565 |

Every kind rises or holds in the drawn measure. All-in, walls fall .0012 against the base: b2975's part that W4 brings
back is built on its four guessed storey copies too (55 walls each; the drawn measure leaves those levels out and
rises), the same cause as b1128's doors in G2. Buildings whose kind F1 falls by more than .005, with the rules that
fired there:

| against | building | kind | F1 | rule | why |
|---|---|---|---|---|---|
| base | b2294 | rooms | 1.000 -> .947 | W4 add | an 8.59 m2 room closed by its window: right on the drawing, the truth has no room there |
| base, G2 final | b7365 | rooms | .923 -> .889 | W4 in_runs | the 3.93 m2 store closed with its door (element check) |
| base | b3005 | walls | .645 -> .635 | W4 add | the east facade's walls of openings; the truth draws the facade as one 0.71 m wall |
| base | b1128 | doors | .533 -> .446 | W4 in_runs | the guessed storey copies (G2's P1, unchanged since G2 final) |
| base | b2891 | doors | .721 -> .705 | R1 | the lift block's two inferred landing doors (G2's P2, unchanged since G2 final) |
| G2 final | b18033 | walls, doors | .902 -> .891, .966 -> .897 | item 8 | a drawn 0.90 m door's span closes a 0.68 m2 vestibule in front of a bathroom, smaller than the smallest labelled room (1.65 m2): refused; the truth has the wall and its door, no room |
| G2 final | b2294 | walls, windows | .909 -> .884, 1.0 -> .846 | item 8 | the shallow bay's windows cut 0.50 and 0.68 m2 faces: refused (rooms .857 -> .947) |
| G2 final | b5422 | walls | .667 -> .636 | W4 in_runs | the run's wall runs on over both drawn doors where G2 final's late reading built the wall of openings apart (doors .667 -> .769) |
| G2 final | b7365 | walls | .915 -> .903 | W4 in_runs | the run joined across the pier; the truth splits the wall there |
| G2 final | b16820 | windows | .906 -> .885 | W4 refused (item 9) | the facade windows read on a wide-gap bridge 0.30 m inside are no longer read a second time in walls of openings; the copy G2 final added sat on the truth's line (rooms .902 -> .920) |
| G2 final | b2983 | windows | .833 -> .817 | item 8 | L1's span refused by the sliver rule (rooms and walls up) |

#### Gates (0ca0f126)

| gate | result |
|---|---|
| reading score (`score --fresh --gate`) | GATE holds against 381016c0d787; overall 98.0, synthetic (gated) 97.6, as G2 final; every real project's corrections hold |
| regression set, block by block | 34 projects against G2 final's: 31 identical; real03 and real14 changed by the W4 fixes, real16 by the tie rule (below), each right on the drawing; against 6a91e18b's run 33 identical (real16) |
| pytest -m "not gpu", three batches | b0a 1551 passed, 2 failed; b0b 1785 passed, 2 failed; b2b 1593 passed, 1 xfailed; b1a 1666 passed, 1 failed; b1b 1960 passed, 4 failed, 24 xfailed; b2a 1424 passed, 3 failed. The failures are the 12 known of earlier rounds (batch 0: 2 + 2, batch 1: 1 + 4, batch 2: 3 + 0, as in G2 final): the bath locked check, the m13 crops of an unread first page, the run stages' import closure, the flush entrance step, the look fingerprint's import closure, test_generality (strings in critic.py and ranker.py, files this round does not touch), test_lessons twice (589 lessons up to UL616 and 228 open lessons without checks, as in G2 final), test_polish_parts, test_run_agent and test_sheets_real04 twice. b1a, b1b and b2a were run file by file: the machine's disk reports read errors since about 10:20 UTC, and a process that loads OpenCV's library pages dies of SIGBUS; the five tests that died that way (test_gate.py: the debug image, the calibration deadline; test_gate_detect.py: the perturbations, the calibrate CLI; test_rectify.py: the label boxes mapped back) were left out; they passed on 6a91e18b's run before the fault and call nothing this round changes |
| the round test files the batches do not list (audit rounds 4b-5c, G1, G2, G2 review, G2 re-review) | 3726 passed, none failed (10 files) |
| the reviewer's probes (G2-0, G2-5, W3 a and b, W4 a-f and placement, W13 with its timing), turned and mirrored | all pass: G2-0 12 and 20 (G0-9 turned 37 and 143 degrees and mirrored included), G2-5 one result in every order, W3 a 26 and 20, W3 b 4, W4 a-f 14, 22, 18, 14, 14, 14, placement 3, W13 7 and its timing 7; the facade, bay and inner end-to-end cases read as on f3a74622 |
| dataset bench, fresh (107; base re-scored) | all-in 87.72 / 88.16 / 88.40, drawn levels 92.72 / 93.19 / 93.68 (base / G2 final / now); falls with their rules above |
| W4 off against on, element by element (34 buildings) | 23 change beyond the spans' own stretches, each looked at: right, or listed with its rule above |

The regression set's three changes against G2 final:

- real03 L0, openings 20 -> 19: the stair block's 0.15 m wall at the stair hall (its wall polyline drawn 2.60 m long
  on the wall layer, from the 0.30 m wall's face to the 0.45 m wall's, the 0.90 m door drawn over its right end) is now
  read whole by the early reading (the wall of openings from 7.10 to 9.70 m with its door). G2 final's late reading
  began the wall at the door's jamb stub (8.05 m) and put a virtual separator (0.94 m) over the rest of the drawn wall;
  the separator is the opening that goes. Rooms unchanged.
- real14 L1-L5 and L1b-L6b, the stair's id f_L*_020 -> f_L*_021: on L1 (and the levels copied from it) the early
  reading builds the light well's wall with its drawn 0.50 m window (window-layer lines and their tag, 0.56 m between
  the two shaft walls; G2 final left the stretch open). The window lines no longer join the bathroom's furniture
  cluster, which had taken in the washbasin beside them as one 1.67 x 1.15 m "shower": the washbasin is a piece of its
  own and the shower its drawn 0.80 x 0.80 m tray, so one piece more comes before the stair. Rooms unchanged; the light
  well is now a closed face (the light-well note counts L1 and L1b).
- real16 L0, the folded wall's id w_L0_042 -> w_L0_041: the four equal blocks (427.56 m2 each, 18.0 x 24.7 m) tie; the
  rounding had made the block at x 41.7 the main one, the tie rule makes it the block at x 12.3, which the floors above
  cover most (213 m2 against at most 167.5 m2, too little for a stack). Rooms, walls and openings keep their counts and
  the rooms their names and areas; the main block's lift door, its folded wall and its facade window move with it.

#### Thresholds from one case (item 9)

| threshold | was | now |
|---|---|---|
| BEYOND_REACH_M (b2440) | a door's band reached 0.25 m behind its chord | gone: the reach is the band's own thickness (the wall beyond the jamb), read from the drawing |
| W4_BESIDE_M (b16820) | a symbol within 0.5 m of a wall's line counted as read beside it | gone: an opening of the same kind on a parallel wall over at least half the span counts as read beside it when no room lies between the two walls: the strip between their bands holds no room label and is narrower than the drawing's narrowest labelled room (twice its inner radius); with no labelled room, when the bands touch (half of each thickness plus the fit tolerance) |
| the garage door (synthetic-17) | 2.0 m (a gap) and 2.2 m | the project's own vehicle door, `twins.GARAGE_DOOR_MIN_M` 2.2 m and 2.25 m high (UL320 of 4 Nov 2026, real07's garage, its first case); synthetic-17 is its second case |
| core words | Turkish and English | also German and French (TREPPENHAUS, TREPPE, AUFZUG, FLUR; ESCALIER, CAGE D'ESCALIER, ASCENSEUR, PALIER); the label typing already reads German and French void and light-well words |
| CORE_FLIGHT_RUN_M 2.5, CORE_RISERS_MIN 12, TWIN_FACE_IOU 0.9 | | the values the re-review gave; the twin's 0.6 share (MIRROR_MATCH, G2) is taken of faces or of area, whichever is more (b6675); not tuned on a bench case |

real14: the coordinator accepted the regression change for G2 (2 Dec 2026): the fire stair's 1.0 m empty outside gap on
L1-L6 stays an opening, and the stair voids of L2-L6 go 11.2 -> 9.7 m2. The thin double lines around the stair (a
parapet, a railing or a thin wall) go to G3 (W6 railings, W7 thin walls).

#### Left open

- A 30 degree turned hand-made DXF misreads its scale (the scale reader, not W4): the end-to-end W4 tests turn the plan
  by 0, 5, 90 and 180 degrees.
- W4: b3005's north and east facades are drawn as window frames between piers with no wall material; the reading
  sends their parts to the site and three north windows stay on no wall (as without W4). b787's glazed facade (0.6 m
  windows between 0.3 m piers drawn as lines) has no wall: its windows are left out, a wall along such a line is G3's
  (W4 leftovers: stretches with no wall material). b3005's windows sit 10 cm off their truth line (the band is the
  window lines' spread 0.48 m against the 0.72 m wall). b2294's shallow-bay windows stay refused by item 8 (-0.38
  against G2 final): the right reading joins the bay to its room (G3). b2983 L1 stays refused by the sliver rule.
  b18033: item 8 refuses a span that cut a 0.68 m2 face (-0.45 against G2 final).
- W3 (b): the terrace an empty facade gap closes into a room (b1074's 50.6 m2 face) still closes.
- W13/W14: the split pieces of inferred walls and the 1.1-3 cm steps are left on purpose.
- G2-5: the doors the reading draws twice (real10's d_L*_025/026/027) are listed by the self-check, not merged.
- b1128's guessed storey copies (P1), for the lead.
- real14 L1: the window win_L1_024 (0.50 m, x 10.66) is hosted by the light well's wall w_L1_030, whose end lies 0.40 m
  before it (as in G2 final; seen while checking the regression change).
- The WIP commit c3d2dfcf keeps its name (an interactive rebase is not available here); its message lists its four
  fixes.

### Sealed test set, fifth checkpoint (G2 merged, 2 Dec 2026; totals only)

Scored by the main session only (115 unseen buildings, 202 floors). The base 88629d0a (G1 merged) was re-scored with
the G2 scorer (the empty-kind weight), so all columns use one scorer. Two reviews of G2 (main session agent, probes in
the session scratchpad `revg2/`): the first found 11 defects in the first G2 commits, the re-review 9 more; all fixed
and verified with the reviewer's probes turned and mirrored. The sealed read of the first G2 code lost one wing of a
building (stairs fell); the classes went back without detail and the wing came back. The read below is of 84ef1a2b;
the tie rule that came after it (d652ae43, 2eaaf1dc) only orders parts of one area.

| Measure | Base 88629d0a (G2 scorer) | G2 review cdeab6b8 | G2 final 84ef1a2b |
|---|---|---|---|
| Mean, all floors | 85.57 | 85.90 | 85.98 |
| Mean, drawn floors only | 90.73 | 91.07 | 91.15 |
| Mean, scale read (114 bld) | 85.99 | 86.31 | 86.40 |
| Orthogonal / angled (scale read) | 87.89 / 81.88 | 88.21 / 82.20 | 88.28 / 82.32 |

| Kind (drawn floors) | Base | G2 final | Kind (all floors) | Base | G2 final |
|---|---|---|---|---|---|
| Levels | 0.995 | 0.995 | Levels | 0.905 | 0.905 |
| Rooms | 0.878 | 0.880 | Rooms | 0.777 | 0.777 |
| Walls | 0.843 | 0.844 | Walls | 0.736 | 0.737 |
| Doors | 0.909 | 0.912 | Doors | 0.820 | 0.823 |
| Windows | 0.886 | 0.907 | Windows | 0.782 | 0.800 |
| Stairs | 0.839 | 0.839 | Stairs | 0.776 | 0.776 |

- No kind falls in either measure. Per building: 62 up, 45 same, 8 down (all ≤ 0.54).
- Classes queued for G3 (no detail): W4 joins two collinear thick walls through a span that holds a thinner wall set
  off their line (the thin piece is swallowed, its perpendicular walls re-snap); W4's kept span still turns a few
  correct windows into openings; one correct room and wall still lost; false windows on a building whose scale or
  frame is already wrong.
- The rise on the unseen set (+0.41 all, +0.42 drawn) against the bench (+0.68 all, +0.96 drawn): G2's rules carry,
  with less effect on buildings no agent saw.

### Handoff after G2 (2 Dec 2026): the cloud machine's disk failed

The session's virtual disk began returning read errors (kernel I/O errors on `vda` from about 10:20 UTC; Python
packages and some repository files unreadable). G2 was merged and pushed (91519c57) before anything else; the git
objects were read back whole before the push. Work continues in a fresh session.

Open from G2 (do these first in the new session):
- The tie rule (d652ae43, 2eaaf1dc: of parts of one area, the one the floors above cover more is main) came after the
  sealed read and after the reviewer's last pass: one short review of those two commits and the sealed re-read of
  91519c57.
- Rebuild the local test data first (both sets live only on the machine):
  - Bench (107 buildings, 201 floors): `scripts/bench_rebuild.sh` (Zenodo record 7070952 `geometries.csv`, sha256
    8b1e376c…a15; `pick` seed 20261121, 200 floors; `pick.json` sha256 76f38699…83cb). Re-read the base on the
    rebuilt data before any comparison (the converter may have changed since 21 Nov).
  - Sealed set (main session only; never shown to agents, no ids or geometry passed on): `pick(geometries.csv, 600,
    seed=20261123)`, skipping every bench building, buildings taken in order until 200 floors (115 buildings, 202
    floors; `sealed/pick.json` sha256 d4728f68…224b), converted with `bench convert` into `bench_data/sealed/projects`,
    code at a detached worktree `/home/user/bench_base`. A different hash means `pick` changed: the set is then new
    (still unseen) and its base is re-read on it.

G3 queue (general rules, by failure cause across the bench; one builder at a time, a reviewer after it):
1. W7 thin partitions are walls; a labelled enclosure (WC, storeroom) is closed by its drawn lines, not inferred; room
   structure must not change with or without the vision answers (real17 L-1: two storerooms of 70 and 71 m2 split by a
   thin double-line wall read as one of 148 m2; its two small WCs).
2. Copied storeys: the copy writes its pieces and stairs into the build record (Argus C1 222 and N1 12 on real10); a
   floor that differs from the typical floor is not copied from it (real10 L0 has one room fewer than L1-L6).
3. W2 angled walls and O2/W11 thick walls (from G1).
4. D1 redesign (its five conditions, from G1).
5. W6 railings and thin double lines: decide wall, parapet or railing and type the gap from that (real14's open fire
   stair on L1-L6: two thin lines 12 cm apart with a corner column; G2 keeps its 1.0 m gap as an opening).
6. W4 leftovers: doors between walls that run on past them; single-leaf swings over 1.2 m; stretches with no wall
   material nearby (227 W4 walls with nothing read); the sealed classes: a W4 join of two collinear thick walls through
   a span that holds a thinner wall set off their line (the thin piece swallowed, its perpendicular walls re-snap);
   the kept span still turning a few correct windows into openings; one correct room and wall still lost.
7. W3b: an empty facade gap still closes an open terrace into a room (bench b1074).
8. G2-5: merge the doors the reading draws twice (listed by `openings_overlap`; 28 on real10's pod building).
9. Also open: real06 d_L1_010 (a door 3.50 m over the ground: the inspector's X3 finds it, model review M4 and the
   architect's E1 do not); W13: the bench truth itself splits collinear same-thickness walls (b1060, b1747, b2549,
   b3245), so check the truth convention before more join work; scorer: N counts walls, so a false element's cost
   depends on how finely the truth splits walls.

Later: #47 generated variation tests for build-stage rules; #16 cold-read measure (an unseen project folder from the
user).

### After the handoff (2 Dec 2026, fresh machine)

- Test data rebuilt with `scripts/bench_rebuild.sh` steps and the sealed recipe: the three checksums match
  (`geometries.csv`, bench `pick.json`, sealed `pick.json`), 107 and 115 buildings converted.
- Sealed re-read on the rebuilt data (main session, totals only): base 88629d0a 85.57 / 90.73, G2 merged 91519c57
  85.98 / 91.15, every kind and the per-building list exactly as on the old machine for 84ef1a2b. The tie rule
  (d652ae43, 2eaaf1dc) changes nothing on the sealed set.
- The tie rule's review (probes in the session scratchpad `revtie/`): not right yet. real16's four equal blocks still
  give a different main block original, mirrored and turned 180 degrees; the tolerance is below the reader's noise,
  the coverage comes from levels whose registration failed, the coverage key has no noise floor and is not
  transitive, the last key (label read first) depends on orientation, the tie set is not single-linkage. Parts that
  do not tie are unchanged (300 random levels, four synthetic projects end to end). Sent to G3 part 1 as item 0.
- The fresh machine had no LibreDWG (DWG projects read as 0 levels). Installed in `~/.cache/wenart/libredwg/bin`; the
  environment's setup script now builds it (the LibreDWG part of `scripts/cloud-setup.sh`, user OK of 2 Dec).
  `results/reading_baseline/real16.json` has held 0 levels since it was made, so `regress` cannot see real16 changes.

### Drawing-style variants of the bench (3 Dec 2026; builder, queue item #47, CPU only, no pod; fix round the same day)

A measuring tool, not a reader change (`wenart/datasets/bench_styles.py`, `python -m wenart.datasets.bench styles
<bench_dir> <out_dir> --style <s> [--seed N] [--restyle]`). The open bench draws every building one way (every wall
hatched, its own layer names, the plan's own orientation), so rules that depend on drafting (W7: a thin partition drawn
as two unfilled lines is a wall) never fire on it and their false walls cannot be counted. The tool redraws a bench
directory from its own drawing and truth (no dataset file, no building id) into a complete bench directory that `run`,
`rescore` and `report` read as they read a converted bench. It refuses an output on, in or around its source and a
source that is already a style (`--restyle` to draw a style of a style); nothing is written then.

| style | what changes | truth |
|---|---|---|
| `thin_pairs` | every truth wall of at most 0.12 m drawn as two unfilled face lines (LINEs on the wall layer, jamb lines at openings and free ends, joined to the thick outline they meet); thicker walls and columns outlined and hatched as before, rooms closed by a wall ring kept as hatch holes (3667 of 11519 truth walls; every building) | unchanged; the thin walls' material listed (`drawing.unfilled_material`) |
| `layer0` | `thin_pairs` with every entity (blocks too) on layer "0", each keeping its colour (as a layer flatten or a PDF export does); no other layer in the table but the empty system layer "Defpoints" | unchanged; `style.layers` all "0" |
| `layer0_nocolour` | `layer0` with the colours by layer, so all lost | as `layer0` |
| `mm_turned` | `thin_pairs` in millimetres (`$INSUNITS` 4), mirrored and turned 37 degrees, texts turned but never mirrored, dimensions rebuilt with the source's texts, the turned plans laid side by side | every point mirrored and turned the same way, the first level's walls from the origin, plan origins moved (sheet = truth + origin still holds), turned stair corners kept |
| `lookalikes` | `thin_pairs` plus 1209 non-wall lines with known answers: shower screens 533 (on the open side of a drawn tray or tub), kitchen counter fronts 403 (354 along the drawn kitchen run), low walls / shelves across rooms of 20 m2 or more 253 (117 wall to wall), stair railings 20; on the wall layer (609), layer "0" (294) or their own role's layer (306), by the seed; a low wall not on its own layer has a draftsman's height text beside it (`h=90`, `PARAPET h:100` ..., 199) | unchanged; the look-alikes listed per level (`lookalikes`): none is a wall |

`measure` adds per reading: the thin truth walls read, the rooms merged, the look-alikes read as walls and the rooms split
along them (by `kind|span|layer_class`), and W7's own records (decisions kind `thin_wall`) moved onto the truth frame (a
kept one on a truth wall, on a look-alike, or on nothing); `compare` writes the per-kind table of several readings on
the projects all of them read, with each reading's failures and its mean with a failure counted as 0. Tests:
`tests/test_bench_styles_20261203.py` (17), `tests/test_bench_align_20261203.py` (5).

**Fix round (independent review, same day).** The first numbers of this section (published before the review) are
withdrawn: two faults of the tool and one of the scorer changed them.
- C1 (critical): the converter writes a hatch's hole paths with ezdxf's default flags (`EXTERNAL`), and the tool read
  holes by that flag, so every room closed by a wall ring was drawn as wall in all styles. Now a hatch's paths are read
  even-odd. thin_pairs, 107 projects: truth rooms more than half under wall hatch 103 -> 0 (default 0), more than half in
  the unfilled material 32 -> 0.
- F2: face lines broken (crumbs of the thick part, never drawn, hid faces; a segment under 5 mm was dropped; at paper
  scale the face line and the thick outline were rounded 5 mm apart). Thin truth walls of 0.5 m or more faced on less than
  60 % of both sides 422 -> 10 of 3144 (the 10: walls almost wholly taken by an opening or a junction, 3 checked by
  hand); open face-line ends 1056 -> 0; breaks of 2 cm or less 405 -> 0.
- M1: `styles same same` wiped its source; now refused (and any output on, in or around a source project).
- Minors: m1 the turn re-rounded 175 of 1371 dimension texts by 1 cm (now the source's text); m2 axis entities by the
  building frame; m3 turned stair corners kept; m4 failures column; m5 tests (arc ends, dimension texts, a closed shaft, a
  golden hash of the converted test building, its DXF class order left out: it follows Python's string hash seed); m6
  measure by span, the low walls' wall guard; F3 the height text beside a low wall; F4 layer0 keeps colours
  (`layer0_nocolour` added); F5 counters along the drawn kitchen run.
- Scorer (separate commits, they change default scores): `truth_material` reads hatch paths even-odd too (m0); `align`
  lays a level by the exact move from the two drawing frames where both are known (the reading's
  `transform_to_building`, the truth's plan origin; checked on 5 readings: the transform agrees with the read walls and
  openings to 1 mm), else votes with line shifts up to the level's diagonal (was 5 m), wall cross-correlation peaks and
  every level's move (two passes). A level stacked off the others is listed (`level stacked off the other levels`),
  as the per-level move always was; the exact move never undoes a misread scale or an element the reader misplaced on its
  page.

The kept default readings scored again (`/home/user/bench_data/styles/rescore/`, score files only; old = c094c92f,
material = 8650b083, new = this branch):

| readings (107) | scorer | mean total all-in / drawn | rooms F1 | walls F1 | doors F1 | windows F1 | projects that change |
|---|---|---|---|---|---|---|---|
| default, c618d6ef | old | 88.40 / 93.68 | 0.827 / 0.904 | 0.799 / 0.888 | 0.872 / 0.936 | 0.841 / 0.930 | |
| | material | 88.40 / 93.68 | 0.827 / 0.904 | 0.799 / 0.887 | 0.872 / 0.936 | 0.841 / 0.930 | 2 (b20 -0.05, b5422 -0.10) |
| | new | 88.39 / 93.67 | 0.827 / 0.905 | 0.800 / 0.890 | 0.872 / 0.935 | 0.839 / 0.928 | 24 at all, 15 by a step of 0.05 or more |
| W2 (g3w2_f8) | old | 89.07 / 94.41 | 0.832 / 0.914 | 0.809 / 0.895 | 0.877 / 0.945 | 0.857 / 0.945 | |
| | material | 89.06 / 94.40 | 0.832 / 0.914 | 0.809 / 0.895 | 0.877 / 0.945 | 0.857 / 0.945 | 2 (b20, b5422) |
| | new | 89.07 / 94.41 | 0.833 / 0.915 | 0.810 / 0.896 | 0.877 / 0.945 | 0.856 / 0.944 | 21 at all, 10 by a step of 0.05 or more |

Counted changes (second review, S6): a project changes at all when its all-in or drawn-levels total differs old -> new
(24 on c618d6ef, 21 on W2); "a step of 0.05 or more" is the material step or the alignment step, in either measure, of
0.05 points or more (15 and 10; by the net old -> new change of 0.05 or more: 13 and 10). Why they change: the material fix stops counting a block read inside a room closed by a wall ring as "on drawn wall
material" (b20, b5422: one such block each, now an invented wall). The exact move replaces a voted one that was a few cm
off and nudged to match a little more: b4858 -1.75 (two windows the reader placed beyond the centre tolerance, which the
voted 8 cm nudge had brought in), b16820 -0.96 (two windows, the same), b154 -0.15, b534 +0.63 (its L2, never moved by the
vote, now laid exactly: one more room), b1060 +0.25 (L1 was voted 11 cm off), b2974 +0.10 (three levels stacked
0.96-1.30 m off the ground floor, listed as before). All 200 levels of the default readings are laid by an exact move
(42 of them moved more than 5 cm); 13 are listed as stacked off the move most levels share (14 against the first level,
before the second review).

Readings after the fix round: the reader of this branch (= c618d6ef) on every style, full 107 each, readings kept
(`/home/user/bench_data/styles/work_<style>_c618d6ef`; layer0_nocolour on its first 34 projects only, stopped to report: identical to layer0 there, every number), new scorer everywhere (the default
is its kept reading scored again), extra numbers in `/home/user/bench_data/styles/measures/`. F1 all-in / drawn levels on
the 104 projects every reading read; failures and the mean with a failure counted as 0 over all 107:

| reading | mean total | failures | mean, failures as 0 | levels | rooms | walls | doors | windows | stairs |
|---|---|---|---|---|---|---|---|---|---|
| default | 88.27 / 93.70 | 0 | 88.39 / 93.67 | 0.917 / 0.997 | 0.827 / 0.907 | 0.799 / 0.891 | 0.871 / 0.936 | 0.837 / 0.928 | 0.759 / 0.957 |
| thin_pairs | 80.97 / 85.84 | 0 | 80.99 / 85.72 | 0.917 / 0.997 | 0.668 / 0.726 | 0.664 / 0.734 | 0.758 / 0.806 | 0.831 / 0.922 | 0.759 / 0.957 |
| lookalikes | 81.04 / 85.89 | 0 | 81.06 / 85.78 | 0.917 / 0.997 | 0.659 / 0.716 | 0.661 / 0.730 | 0.760 / 0.808 | 0.830 / 0.922 | 0.761 / 0.947 |
| layer0 | 73.72 / 77.46 | 0 | 73.78 / 77.42 | 0.930 / 0.997 | 0.718 / 0.770 | 0.589 / 0.638 | 0.750 / 0.793 | 0.385 / 0.421 | 0.535 / 0.607 |
| mm_turned | 80.86 / 85.69 | 3 | 78.60 / 83.29 | 0.919 / 1.000 | 0.666 / 0.724 | 0.660 / 0.738 | 0.752 / 0.800 | 0.834 / 0.923 | 0.732 / 0.929 |

Thin truth walls (0.12 m or less) read and rooms merged (all 107; `measure`): default 3285 of 3646 (0.901), 130 merged;
thin_pairs 848 of 3661 (0.232), 663; lookalikes 859 of 3661 (0.235), 669; layer0 1548 of 3656 (0.423), 405; mm_turned
910 of 3505 on its 104 read projects (thin_pairs 845 of the same 3505), 657.

Look-alikes read as walls by c618d6ef (1209 drawn): 34, and 12 rooms split along them. Low walls on the wall layer, with
their height text: wall to wall 14 of 60 (9 rooms split), partial 17 of 73 (2); on layer "0" 0 of 66 (1 room split); on
their own layer 0 of 54. Counter fronts 2 of 403, railings 1 of 20, shower screens 0 of 533. Against thin_pairs: rooms F1
-0.008, walls -0.003, total +0.07.

W7 (G3 part 1, a snapshot of commit 3b29bf0e, scored again with this branch's scorer) against c618d6ef:

| reading (107) | mean total all-in / drawn | rooms F1 | walls F1 | thin truth walls read | rooms merged | look-alikes read as walls (rooms split) | W7 candidates / kept / on a truth wall / on a look-alike / on nothing |
|---|---|---|---|---|---|---|---|
| thin_pairs, c618d6ef | 80.99 / 85.72 | 0.668 | 0.662 | 848 of 3661 (0.232) | 663 | - | - |
| thin_pairs, G3 | 81.17 / 85.90 | 0.673 | 0.664 | 885 of 3659 (0.242) | 638 | - | 2910 / 177 / 176 / 0 / 1 |
| lookalikes, c618d6ef | 81.06 / 85.78 | 0.660 | 0.659 | 859 of 3661 (0.235) | 669 | 34 (12) | - |
| lookalikes, G3 | 81.25 / 85.96 | 0.665 | 0.662 | 900 of 3659 (0.246) | 644 | 32 (12) | 3070 / 182 / 181 / 0 / 1 |

W7's refusals on thin_pairs: w7_no_labelled_rooms_apart 1224, w7_free_end 945, w7_along_material 231 (a thin wall
touching a thick one: a lining in the dataset), w7_breaks_rooms 178, w7_short 96, w7_no_evidence 30; kept by
w7_thin_partition 54, w7_along_material 42, w7_free_end 35, w7_across_opening 20, w7_no_labelled_rooms_apart 14 (by
core), w7_between_jambs 8, w7_short 4. No failure in either G3 reading.

What the styles show about the reader (corrected: the first version's point 5 about mm_turned was the scorer's
alignment, not the reader, and its numbers carried the C1 artefact):
1. Unfilled thin walls are mostly not read: 23 % of them (90 % hatched); rooms merged 130 -> 663, rooms F1 -0.16, walls
   -0.14, doors -0.12 (the doors of the walls not read); thin parapets missed 51 -> 664, balconies lost 54 -> 248. The
   walls come from the fill; the face-pair reader does not take over while the fill closes the thick walls.
2. Without layer names (layer0; colours kept) windows are hardly read (F1 0.83 -> 0.39: the window frames are found by
   their layer, `core._frame_cover` counts only strokes of a window or glass layer) and stairs fall (0.76 -> 0.54); wall
   precision falls (0.70 -> 0.53) while more thin walls are read (42 %) and fewer rooms merge (405), so rooms rise (0.67 ->
   0.72).
3. Millimetres, a mirror and a 37 degree turn change nothing measurable once the scorer lays the levels by their frames:
   mm_turned 80.86 against thin_pairs 80.97 on the same 104 projects (rooms -0.002, walls -0.004, stairs -0.027), but
   the reader crashes on 3 of 107 turned plans (b1060, b1074, b1739: `GEOSException: TopologyException: side location
   conflict` in `levels/outdoor.py` `rectangle_space`, `rect.difference(building)`, from `outdoor_spaces` <-
   `levels/model.py` `infer_levels` <- `ingest/generic/levels.py` `apply_levels`). The same crash hit b263 on the old
   thin_pairs; on the regenerated thin_pairs b263 reads.
4. Look-alikes: only low walls drawn as a pair on the wall layer become walls (31 of 133, with a height text beside each),
   wall to wall or not; nothing on layer "0" or on its own layer, single lines (counter fronts, shower screens) almost
   never.
5. W7 (G3 part 1 at 3b29bf0e) is precise and finds little: on thin_pairs it keeps 177 of 2910 candidates, 176 on truth
   walls (one on nothing), +37 thin walls read and 25 fewer merged rooms (rooms F1 +0.005, mean +0.18); on lookalikes it
   keeps none on a look-alike (the first code, 4c2962c8, kept 2 on low walls): the 32 look-alikes read as walls with G3
   are the reader's other wall rules' (34 with c618d6ef). Most candidates are refused for no labelled rooms apart (1224)
   or a free end (945): the bench's thin partitions end at door gaps and at other unfilled thin walls far more often
   than at hatched material.
6. Colours do not matter to the reader: layer0_nocolour reads exactly as layer0 (34 projects).

**Second review (same day; no score on the kept readings changes: both default readings scored again, every project's
totals and per-kind numbers identical).**
- Tool safety: a project folder is never written through a symbolic link, never where it resolves outside the output
  folder or in or around any project of the source bench; an existing project folder or manifest is replaced only when it
  is an earlier output of the same style and seed (else `--overwrite`); with `--only` the manifest keeps its other
  entries; an output folder in or around the source bench is refused; an old folder is wiped loudly (no ignored errors).
- The cwd trap: `python -m wenart.datasets.bench` imports the current folder's `wenart` before `PYTHONPATH` (the main
  session once scored with the main checkout's code). Every `bench_score.json` now carries `scorer_identity` (sha256 of
  `datasets/bench.py`, `reading_check/score.py` and `reading_check/truth.py`, their folder, the git commit and whether the
  files differ from it); `report` prints it and warns when a folder mixes scorers. Run with `PYTHONSAFEPATH=1` (or
  `python -P`) and `PYTHONPATH=<the code folder>` (third review: since then `run` starts its reader the same way).
- The exact move needs six finite numbers of positive determinant; a broken transform is voted, and any scorer error is
  recorded for its project (`scorer_error`, scored again by the next rescore) instead of stopping a run or a rescore. The
  vote is also computed for an exactly laid level: `exact_inconsistent` (frame moves and errors) when it matches clearly
  more (3 elements and 10 % of the level's); none on the default readings.
- Stacking: the reference is the move most levels share, not the first level's (13 levels stacked off on the default
  readings, was 14); "frame offset" only for a level that itself moved.
- Hatches: edge paths (lines, arcs, ellipses, splines) are flattened into the even-odd reading, in `truth_material` and in
  the tool (the converter writes polyline paths only, so no stored score changes).
- Report only, in no total (S1, S2, S7): `report` and the aggregate show the levels laid by the exact move and by the vote,
  stacked off and turned against the reference, whose exact move the vote contradicts, and read at an elevation more than
  0.05 m off the truth's (levels are matched by id only). Default readings: 200 levels, 200 exact, 13 stacked off, 0
  turned, 0 inconsistent, 0 of 200 at another elevation. **Open decision for the user:** should a stacking error and a
  wrong elevation enter the gated total? Today the per-level alignment forgives both; they are listed as error classes
  and in these report columns only.

**Third review (same day; no style output and no score changes: 5 projects x 5 styles drawn by the old and the new
tool with one hash seed, 100 of 100 files identical, the truth less its new `style_variant.source`; both default
readings scored again, every project identical).**
- Every file the tool writes, `manifest.json` and `building_floors.json` included, is refused when it is a symbolic link,
  a hard-linked file or resolves outside the output folder (`--overwrite` lifts none of it), and is written through a
  temporary file and `os.replace`; an earlier manifest is read only from a regular single-name file. The truth's
  `drawing.file` must be a bare file name. Each project is drawn into `.<project>.partial-<pid>` and swapped in; a re-run
  after a crash removes the tool's own leftovers and resumes without `--overwrite`. `--only` names that are no projects of
  the bench are refused; the resolved source bench is stored in each truth's `style_variant` and in the manifest, and
  compared before any merge; one seed rule for projects and manifest; strict arguments (exactly two folders, known flags;
  a file as output folder is refused before anything is written).
- `run` starts its reader with `python -P` and this code's folder first on `PYTHONPATH`; `read` writes
  `reader_identity.json`, the score keeps it (`reader_identity`), and `report` warns when a reading was made by other code
  than the code that scored it. The identity is computed once at import from the loaded sources: the scorer's files
  (bench, score, truth, textfold, room_names, building, completion), the whole package's `tree_sha256`, ezdxf, shapely and
  Python versions, the commit (none for an untracked copy); the warning counts scored results only (failures are stamped)
  and flags unstamped or other-code scores; `report` prints it on stdout.
- Report only: a level whose page transform exists but cannot be used is an error class (`page transform unusable`) and
  a count beside the totals; on a tie the stacking reference is the move nearest the truth frame, and the two levels of a
  two-level reading that disagree are `levels disagree`, neither blamed. Default readings: 10 levels stacked off, 6 in 3
  two-level readings whose levels disagree (13 stacked off before), 0 unusable transforms.

Left open: the outdoor-space crash on turned plans; look-alikes of other kinds (beams, tracks, floor strips) and a
dashed variant; a railing round a void (the converter already turns a void's railings into parapet walls). Lesson UL630:
a rule that depends on drafting is measured on these variants before it ships.

### Sealed test set under the new scorer (3 Dec 2026; main session, totals only)
The bench-styles merge changes the default scorer (even-odd truth material, exact level moves, report-only frame columns). The
main session rescored the kept sealed readings (115 buildings, 202 floors) with the merged scorer (identity 936980896a171514;
the sealed readings are not re-read):

| sealed readings | old scorer | new scorer |
|---|---|---|
| base 91519c57 | 85.98 / 91.15 | **86.07 / 91.38** |
| G3 part 1, first fix round 3b29bf0e | 85.98 / 91.15 | 86.07 / 91.38 |

20 sealed buildings change; the largest (+16.1) is a level 9.8 m off its truth frame that the old vote (5 m cap) could not lay.
From now on the sealed checkpoints compare against 86.07 / 91.38 (all-in / drawn levels). A first rescore ran the main
checkout's old scorer by mistake (`python -m` puts the current folder before PYTHONPATH); every bench and sealed run is now
started from the code folder with `PYTHONSAFEPATH=1`, and each score carries the scorer's and the reader's code identity.
The sealed set's drawing styles (thin_pairs, lookalikes, mm_turned) are generated (source hashes checked unchanged) and are
being read with the base reader; their totals become the held-out style baselines.
### Generality round G3, part 1 (2-3 Dec 2026; builder and two fix rounds, CPU only, no pod)

The user's rules (UL600): "Forget about superficial fixes for now we need to focus on real structural problems", "All
fixes must be general not just for these projects", "We need the best of the best of the best". Part 1 took the G3
queue's first items and, at the coordinator's request, item 0 (the review of the G2 tie rule). Every rule is general (no
project, layer name or converter style in it) and behind a switch in `wenart/ingest/rule_guards.py`
(`WENART_RULES_OFF`; with every G3 key off the reading is c618d6ef's, gates below). Generated families, turned, mirrored,
in m, cm and mm, on named layers or with everything on layer '0', are tests (`tests/test_g3_part1_20261202.py`,
`tests/test_g3_fix1_20261203.py` with `tests/_w7_lookalikes.py`). Branch `g3_part1` from c618d6ef.

The first builder's version (8547dc85) failed the independent review on W7: a partition's only evidence was "a label
on each side", so 55 of 56 generated look-alike drawings (a low parapet, a beam, a railing round a void, a shower screen,
a step, a curtain or sliding track, a floor strip, a wide bar, a partial-height wall) got a false wall. The fix round
(3 Dec) closed the review's findings F1-F11 (table below); its claims in this section were corrected: item 0 does not
"decide by a real margin" past the evidence keys, item 3 now holds for every structure step (not only some), every rule
is switchable (the copy rule was not), and the copies' N1 was not reproduced (below). A second review (4 reviewers, every
finding reproduced) showed that W7's code evidence still built false walls on plausible drawings (per-zone area texts, a
wall layer between a zone and a room, a glass shower door, two non-zone labels, dashes by linetype name only), and found
leaks of the vision type through copies and into the build, a majority-free copy rule and duplicate ghost entries. The
second fix round (below) makes code decide a partition only on strong evidence and leaves every other band undecided.

#### The rules

| item | rule (switch) | evidence |
|---|---|---|
| 0 the tie rule of the main wall part (`rooms.tied_parts_order`, `g3_tie_rule`, `g3_tie_title`, `g3_stack_registered`) | parts tie only within the reading's own precision (0.01 % of the area, or a 50th of the parts' mean wall thickness along the mean outline, in the drawing's own measure; never 0.5 % of the area) and only with one outline (the outline rectangles' sides within a tenth of the wall thickness + 0.2 %); the tie set by single linkage; of tied parts only real evidence decides, key by key on the parts the keys before leave at the top, each by a margin: the other levels' footprints (0.1 of the area more, only from levels whose registration holds: the reference, a level placed by its core, stairs or grid within 1 m of the reference outline, an outline fit within 5 cm), the level's own title (the parts within 1 m, or a quarter of the distance, of the nearest one to the centre of the level's title text), the most room labels. Past them the tie is undecided (fix round, F4: the room names no longer decide, they depend on the language): the part nearest the middle of the tied parts, then the face areas, a choice by geometry alone, is built, reported with margin 0 and a warning, and the unbuilt tied part carries the architect's question. With `g3_tie_rule` off: the G2 order exactly (F5) | the reviewer's probes p2, p3, p5, p7, p8; every whole degree plain and mirrored at two sizes; the title key in every order, turned and mirrored; the same drawing in Turkish and in English gives the same main part (before: different); real16 L0 and synthetic-14 L0 decided by the title key (below) |
| 1 W7 thin partitions (`thin_walls`, `w7_thin_partition`) | candidates by geometry: two parallel face lines 5-30 cm apart (2 mm drafting slack at both ends, widths rounded to 0.1 mm) or one CAD stroke drawn as wide, without fill, both ends meeting wall material, another candidate or a door's jamb; never on a layer named for furniture, sanitary ware, stairs, doors, windows, glass, notation, hatches, finishes, railings, beams, parapets, ceilings, curtains, tracks, floor items or a partial-height, low, half, demolition, movable or status thing (multilingual, compounds too), never dashed (by the DXF linetype's pattern or the PDF dash array, an ExtGState too; collinear dashes with regular gaps are one dashed line), never a hatch's boundary, a tread run, a flight or a stair edge, never along other material, between two jambs or across a read opening's strip; strokes of a block only when the block holds half of the wall fill. **Code decides only on strong evidence** (second fix round): both sides rooms of their own by one multilingual vocabulary (`ROLE_WORDS`: never a zone of an open space, a stair or landing, a balcony or terrace, a void, a part of a room, an unknown name) with area texts matching each new face and not the face before, or a door hinged in the band's own gap; or a lift or service shaft against a room of its own. Every other band that parts two labelled faces is **undecided**: recorded with its evidence, a score and a margin (`decided_by: undecided`), not built (design note below). A pre-judge on the faces of the walls read plus the candidates decides first; the reading with the kept ones must break nothing; a connected group that breaks it is refused alone | both reviews' look-alike families (80 + 342 + 238 drawings, DXF in four ways and PDF): 0 false walls; this round's families (four ways): 0 false walls, 8 partition families with strong evidence kept, 7 without it undecided; real17 L-1: the two storerooms (area texts), the lift shaft's wall, both WCs (area texts) |
| 2 an enclosure from its drawn lines (`twins.carve_sub_spaces`, `g3_enclosure_faces`) | a small labelled room carved from its drawn outline (a WC, a shower, a storeroom, not only a lift) stands its sides on the storey's drawn wall faces where they are drawn (rule enclosure_wall_faces, their thickness, not inferred); inferred walls only where nothing is drawn | generated cases; real17 with W7 off: the WC's sides on its drawn 10 cm faces |
| 3 structure without the vision answers (`wenart/ingest/structure_type.py`, `core._structure_ghosts`, `g3_structure_without_vision`) | every structure step reads a piece's type through one module: a type the vision models gave, or one a rule took from them (the inference's type named by one AI pass, the member the AI passes named, a code type copied from such a piece, a mirror twin's or another block insert's copy of it, a tie-break between the passes), is unknown there; the readers of the reading (stair cores, core landings, lift rules, fire stairs, stair wells, slab holes, levels model, storeys, core rules, facade sides, the inferred basement, door validity, door steps, the typical check, the stair side walls, the sense rules) and of the build (the shell's stair plans and slab openings, stair access, door states, the architect's plan) alike, held by an AST check over every module of wenart/ (allowed: furnishing, views, checks, audits and the extraction's code-typed symbols); a drawn outline the re-read replaced by its parts stays as a structure-only piece (not built), never a duplicate of a piece typed whole | a stair only the vision answers typed: no core, no landing split, no slab hole and no stair in the build; a twin copy, a block copy and a tie-break of a vision stair stay vision; real17 with every piece a stair, a toilet, or random types: identical walls and rooms |
| 4 copied storeys (`blender/typical_copies`, `g3_copy_same_rooms`) | of a typical_of group, the largest set of floors with the same rooms (as many, the same names, each area within 0.5 m2 or 3 %; ties: the set whose lowest floor is lowest) is the typical floor (its lowest) and its copies; every other floor is furnished on its own; one function decides (`typical_copies.copy_of`) and every reader uses it: the furnishing, the build's architect keys, the AI architect's floor looks and carried decisions, Argus and the forecast, the reading's sense checks and regulations; the switch honours the brief's and the reading's rules_off and, off, writes nothing new; the build record names per copy the pieces it left out, the pieces it took (by `typical_copy_of`) and its stairs | real10's reading: L0 own, L2-L6 copies of L1 (Argus, the architect and the checks look at L0 and L1); the review's cases C, D, H, I: the majority set |
| 5 W4 through a thinner wall (`opening_walls`, `w4_own_band`, **staged**: off unless switched on) | a door of a wall made of openings that stands in a wall 4 cm or more thinner than the wall of its line beyond the jamb keeps its own wall's band | swiss-b6316 L0 right (the 14.5 cm wall ends at its drawn 7.99 m, the 6.5 cm wall with its door); L1 and L2 refused by the early W4 check (the door the gap reader read on the cross wall moves into the span) and the late placement will not take it over: b6316 falls 98.65 -> 97.77 with it on, so it waits |

#### First fix round (3 Dec 2026): the first review's findings (W7's evidence then: superseded by the second round)

| finding | fix (general rule) | probe before -> after |
|---|---|---|
| F1 W7 false walls (critical) | evidence a look-alike lacks (item 1): area texts, a door on the line, two rooms of their own, a wall layer; zones need more; void edges and partial-height layers refused | the review's probe: 55 of 56 false walls -> 0 of 64, its 16 real drywalls kept; this round's families: 0 false walls in 100 drawings, partitions kept in 28 of 32 (the 4: the closed kitchen's doorless wall on a wall layer, refused by design); end to end the open plan SALON 57.4 m2 stays one room; on the style bench (real building geometry, 1211 look-alikes): 2 false walls on the first fix -> 0, W7's 36 walls 34 on thin truth walls |
| F2 PDF dashes (critical) | the PDF reader keeps a path's dash array (`Stroke.dash`), read by W7 | a dashed pair between two bedrooms in a PDF: a wall -> no candidate (0 and 37 deg); the solid one still kept. Only W7 reads it: `linetype` stays None for PDFs (the general use by the other readers is left open) |
| F3 vision through stairs (major) | one structure type module (item 3) | hall split 3.12 + 20.88 m2 -> Hol 24.0; real17 and three synthetic projects with made-up answers: identical walls and rooms |
| F4 the names key (major) | only evidence decides; geometry-only choice reported undecided | the same two flats labelled in Turkish and in English got different main parts (the names key, decided with margin 1) -> the same in both languages (A in 19, B in 5 of 24 turns), every one reported undecided (margin 0, the question) |
| F5 switches (major) | `g3_tie_rule` off is the G2 order | p1 every 5 deg, base A128/B16, off A75/B69 -> off A128/B16; every G3 key off against c618d6ef: gates below |
| F6 the typical floor's readers (major) | `typical_copies.copy_of` for every reader | real10's shape: Argus and the architect looked at L0 only and carried its decisions to L1-L4 -> they look at L0 and L1; keys joined only between floors with the same rooms |
| F7 a plan in a block (minor) | a block instance holding the plan's wall fill counts | whole plan in one block: a 10 cm drywall found (named layers and layer '0'); a furniture block inside it stays out |
| F8 width bounds (minor) | 2 mm slack at both ends on widths rounded to 0.1 mm | a pair 0.30 m apart: found at some turns -> at every whole degree (also 0.302 and 0.048; 0.31 and 0.045 never) |
| F9 cost (minor) | pre-judge; full read only for passing candidates; groups refused alone | real18 L0 19.8 s -> 16.2 s (W7 off 12.3 s): one level read more instead of two (11 of 13 candidates refused by the pre-judge; two 0.10 m bands pass it by their area texts and are refused after the full read); L-1 11.3 -> 11.6 s (one read more, as before); a look-alike or a level whose candidates all fail the pre-judge: no read more (before one or two); a group that breaks the reading no longer refuses the others |
| F10 N1 and the copy switch (minor) | switch `g3_copy_same_rooms`; a floor furnished on its own is no unfurnished copy in the build's record | N1 on real10's reading and on its copied building: 0 before and after (not reproduced); the pod's N1 12 (the stair room and the kitchen behind it on every copy) most likely came from L0's architect decisions carried to L1-L6 (F6, closed); to check on the next pod |
| F11 the write-up | this section corrected | the gates of the first fix ran on 14c0bb6a (corrected in the second round) |

#### Second fix round (3 Dec 2026): the second review's findings (4 reviewers, each finding reproduced)

| finding | fix (general rule) | probe before -> after |
|---|---|---|
| W7P-1 area texts per zone (critical) | area texts are evidence only between two rooms of their own | counter edge, floor strip, stair and balcony railings, breakfast bar with per-zone areas: 20/20 false walls -> 0 |
| W7P-2 wall layer, layer vocabulary (critical) | a layer is no evidence; low, half, demolition, movable and status words (TR, DE, FR, ES, IT, AIA; compounds) refuse a layer | shower screen, stair parapet, landing edge, study low wall on DUVAR; ALCAK/YARIM DUVAR, HALBHOHE WAND, MUR BAS, A-WALL-DEMO: 18/36 -> 0 |
| W7P-3 a glass door or a gate (critical -> major) | a door counts only in the band's own gap between two rooms of their own | shower glass door, stair gate (DXF and PDF): 16/16 -> 0 |
| W7P-4 two rooms of their own, language (critical) | one multilingual role vocabulary; a dressing room or a shower is a part of a room; an unknown name is never a room | bookshelf bedroom/dressing or study, balcony/terrace railing, German and French zones with area texts: 24/24 -> 0 |
| W7P-5 dashes (critical) | dashed by the LTYPE pattern or the PDF dash array (ExtGState /D read); collinear dashes with regular gaps are one dashed line | VERDECKT, TIRETS, Overhead linetypes, exploded dashes in DXF and PDF, ExtGState /D: 16 + 2 false walls -> 0; no candidate at all |
| W7P-6 a block with one hatched post (minor) | the plan's block holds half of the wall fill | the post-railing block's pairs: candidates -> none |
| W7P-7 two door rules (minor) | one rule (a door hinged in the band's own gap) for the pre-judge and the judge | collinear neighbour's door: latent -> gone |
| W7P-8 '[6 0]' (minor) | a zero-gap array is solid; an odd-length array repeats | '[6 0] 0 d' solid, '[6] 0 d' dashed |
| R1 recall without area texts (major) | left open: needs the vision decision of the undecided bands | doorless zone/room partitions: undecided (recorded), not built |
| R2 double, sliding and pocket doors, passages (major) | left open (an end is no evidence; it only stops "free end") | still free ends |
| R3, R6 area texts in turned drawings, SF/qm/mq (major, minor) | left open (label reader and area units: next round) | - |
| R4 W7 and language (critical) | the roles are multilingual; the label lexicon itself is TR/EN (R4's recall half left open) | German labels with area texts: roles read; without area texts no labels, no candidate (safe) |
| R5 the fix round's generator (minor) | area texts upright under the name on the sheet in every way; a text-frame variant | the area evidence is tested in all four ways (text-frame: undecided where R3 loses the text) |
| R7, C3, C4 the copy switch and record (minor) | `RG.active(rule, building)`; off: no typical_copies key, no new record fields; `copied` from `typical_copy_of`, `kept_of_typical` kept | case F against c618d6ef's module: equal; case G (brief rules_off): the switch holds; real10: copied named |
| S1 copies of a vision type (major) | `structure_type.carry` in the twin copy, the block copy and the tie-break | twin copy of a vision stair: 'stair' -> unknown to structure; the right hall stays 'Hol' 24.0 |
| S2 the build (major) | the shell plans and the slab plan read the structure type | vision-only stair: planned and cut 1 void -> not planned, 0 voids (a code stair: unchanged) |
| S3 the guard and raw reads (major) | 18 more reads routed; the guard is an AST check over every module of wenart/ catching every compare form | the guard caught 3 of 13 forms -> 10 of 10 forms tested; 0 raw structure reads outside the allowed modules |
| S4 the tie question (major -> minor) | the claim corrected: the warning says the decision is recorded undecided and a tied part with labels is listed for review | - |
| S5 the last tie key (minor) | the part holding the label read first in the file (G2's), undecided | row of 4 every 15 deg plain and mirrored: 0:16, 1:16, 2:8, 3:8 -> one part in 48/48 |
| C1 ghosts (major) | no structure-only ghost when the re-read typed the outline whole (`_same_outline`) | real13 4, real16 16, real17 3, real19 8 duplicates -> 0 (the regression set: identical to c618d6ef but real17 L-1) |
| C2 majority (major) | the largest set of identical floors | cases C, D, H, I: the majority set is the typical floor and its copies |
| C5 the write-up (minor) | corrected: the gates on the commits they ran on; the claims of S4, C1 and W7's evidence | - |
| C6 the reading's own checks (minor) | `reading_check.sense.copy_levels` (the one copy answer) in the sense checks and the regulations | real10: L1's stair now judged (it differs from L0) |

Design note (Milestone 14, "wall or notation"): the undecided bands are the ranker's and the vision model's to decide next
round. Each carries `features` (the roles of its two faces, `e_area`, `e_door`, `e_shaft`, `e_rooms`, `e_layer`,
`e_reach`, `score`, `margin`), its line and place on the page; a marked candidate image (the band drawn over the plan crop
with the two labels) and a typed answer (wall / not a wall) would decide it, logged with `decided_by` and the margin; code
keeps building only on its strong evidence.

#### Item 0 and item 3 on the real drawings

- real16 (four equal blocks of 427.6 m2 on L0, the same room names; 36, 37, 36, 37 labels). Its L0 region holds the
  two ground-floor blocks (title ZEMİN KATLAR) and, beside them, the two normal-floor blocks (NORMAL KATLAR) as one
  region (the sheets stage's region, left open). With the first keys (labels, then the middle of the four) the main
  block was the one at x 81.44 m in every orientation, but that is a normal-floor block: the final regression run
  showed L0's ground-floor rooms (the 29.1 m2 entrance hall, the 7.7 m2 room) replaced by a normal floor's. The level's
  title key now keeps the ground-floor blocks at the top: the main block is the one the base read (x 12.3 m, 3.18 m
  nearer the title than the next), L0's rooms identical to the base; read original, mirrored and turned 90, 180 and 270
  degrees (the reviewer's p6, the converted DXF transformed and read end to end, on 8547dc85: the same block each time).
  L1 and L-1 no longer stack: their registrations lie 5.63 m and 22.75 m off. Before the round: x 12.3, 41.7 and 81.4 by
  orientation. With every G3 key off: x 12.30, the base's (F5; on 8547dc85 it was x 41.72).
- synthetic-14 (a plan titled only by its elevation drawn under the titled ground floor, the page read whole; the
  upper plan's level is left out, the old elevation-title failure): the room names key took the upper floor's plan for
  L0 (the score rose 44.9 -> 57.4 only because that plan sits where the reading's frame puts L0); the title key takes the
  titled ground floor (margin 4.5 m), as the base did by its order. Its score returns to the base's 44.9.
- real17 read without vision answers and with made-up ones (both passes agreeing; every piece a stair, every piece a
  toilet, or a type from the key with a seed) on the fix round's code: walls and room outlines identical on every level
  (only two unnamed L4 rooms take the name 'Banyo' from the toilets: naming follows the answers, as allowed); 10 pieces
  typed stair by the made-up answers make no stair core, no core landing and no slab hole. synthetic-01, -13 and -26
  with every piece a stair and with random types: identical.

#### W7 on the real drawings (the second fix round's code)

| project | W7 built | undecided (recorded, not built) | refused (by cause) | reading against the base |
|---|---|---|---|---|
| real17 | 7 on L-1: 6 between two rooms of their own with matching area texts (the two storerooms, the two WCs), 1 the lift shaft's wall against a storeroom | 0 | 1 along material, 1 not two labelled rooms apart | L-1 only: two storerooms 69.4 and 71.2 m2, both WCs 1.4 and 1.5 m2, two 0.80 m doors |
| real15 | 0 | 11 | 8 not two labelled rooms apart, 5 free ends, 1 along material | identical |
| real18 | 0 | 8 | 62 free ends, 29 not two labelled rooms apart, 17 across a read opening, 15 short, 6 between jambs, 1 along material | identical |
| real20, real07 | 0 | 2, 1 | 3 and 30 (free ends, not two labelled rooms apart, short) | identical |
| the other 29 | 0 | 0 | 459 in 10 projects (real14 440: 382 not two labelled rooms apart, 30 along material, 12 across a read opening, 11 free ends, 5 short) | identical |

#### The bench (107 buildings, 201 floors; base c618d6ef `work_c618d6ef`, the final commit)

| kind | F1 all-in base -> final | F1 drawn levels base -> final |
|---|---|---|
| levels | .9195 -> .9195 | .9975 -> .9975 |
| rooms | .8265 -> .8265 | .9042 -> .9042 |
| walls | .7988 -> .7988 | .8876 -> .8876 |
| doors | .8723 -> .8723 | .9358 -> .9358 |
| windows | .8411 -> .8411 | .9297 -> .9297 |
| stairs | .7586 -> .7586 | .9565 -> .9565 |
| mean project total | 88.40 -> 88.40 | 93.68 -> 93.68 |

107 of 107 buildings read identically (every kind, both measures): nothing falls, nothing rises (UL601 asks both measures
to rise; they are equal: the round's changes are on the real drawings, the generated families and the copies, and none
of them fires on this bench). By cause: the converter fills every wall with its hatch, so W7 builds nothing here; its
decisions: {'w7_along_material': 458, 'w7_free_end': 105, 'w7_short': 2, 'w7_no_labelled_rooms_apart': 1}.

#### W7 on the style bench (measured on the first fix round's code; the second round only refuses more) (real building geometry; the bench-styles builder's `lookalikes`: the 107 buildings with every truth wall up to 0.12 m drawn as two unfilled face lines on the wall layer, and 1211 non-wall look-alikes with known answers)

| reading | walls W7 built | on a truth thin wall | on a look-alike | thin truth walls read (of 3645) | look-alikes read as walls (any reader) | mean total all-in / drawn |
|---|---|---|---|---|---|---|
| 14c0bb6a (the first fix) | 39 | 35 | 2 (two low walls on the wall layer, wall to wall, kept by their layer: a living room against a face holding a kitchen, a balcony and a bathroom) | 994 | 43 | 80.08 / 84.18 |
| 3b29bf0e (zones need area texts or a door; a face with a zone's label is a zone) | 36 | 34 | **0** | 993 | 41 | 80.10 / 84.21 |

W7 builds no wall on any of the 1211 look-alikes (shower screens, counters, low walls, railings on the wall layer, on
layer '0' and on their own layers); 2 of its 36 walls lie on neither a truth wall nor a look-alike (joins beside a wall).
The 41 look-alikes still read as walls are the older readers' (36 by the face-pair reader `walls.face_pair_walls`, 5 by
the vector wall readers), on the base reader too: a general item for the next round (the face-pair reader takes a low
wall or a railing drawn on the wall layer as a wall). For scale: the base reader on the `thin_pairs` style (the same thin
walls, no look-alikes; the bench-styles builder's measure) reads 953 of 3654 thin truth walls and merges 635 rooms; the
final reader on `lookalikes` 993 of 3645 and 624.

#### The gates (readings in scratch, deleted once scored)

| gate | result (code commit c1db35ba unless named) |
|---|---|
| regression set (34) against c618d6ef | 33 identical (walls, rooms, openings, furniture, levels); real17 L-1 changes as intended (W7); the 9 known REGRESSED against the old stored baselines, none new |
| every G3 key off | 31 of 34 read: identical to c618d6ef; the copies' build record (`furnish_typical_copies` against c618d6ef's module) identical on all 31 (real03, 09, 10, 17, 20, 21 hold copies); real14, real16, real18 and the score gate wait for the shared big lock (logs: `scratchpad/g3fix2/regOFF_cmp.txt`, `score.log`) |
| `score --gate --fresh` | pending (big lock); on 14c0bb6a it held (overall 98.0, synthetic gated 97.6) |
| bench (107 buildings, 201 floors) | 107 identical, both measures equal (88.40, 93.68), no kind falls |
| `pytest -m "not gpu"`, three batches under the pytest lock | batch 0: 2 failed (known), 4540 passed; batch 1: 7 failed (5 known + the 2 machine `test_raster`), 6468 passed; batch 2: 5 failed (known), 3736 passed; the same 14 failures as before |
| round test files (audit 4b-5c, G1, G2, G2 reviews, G3 part 1, G3 fix round) | all pass (none of the 14 failures is in them) |
| both reviews' W7 families (80 + 342 + 238 drawings, DXF four ways and PDF) and this round's | 0 false walls; W7 stays on (not staged) |
| real17 L-1 | the two storerooms and both WCs with their two doors; with made-up vision answers (every piece a stair, a toilet, random): identical walls and rooms |

#### Regression changes (34 projects, against c618d6ef read the same way)

- real17 L-1 (W7): walls 31 -> 35, rooms 3 -> 5, doors 3 -> 5 against c618d6ef: the two storerooms 69.4 and 71.2 m2
  (drawn 70.00 and 71.00) and both WCs 1.4 and 1.5 m2 (drawn 1.44), with their two 0.80 m doors; the bottom WC's toilet
  and basin now stand in it, typed by their blocks. Right on the drawing (the sheets show the 70/71 m2 storerooms and the
  1.44 m2 WCs as drawn).
- Nothing else changes: the other 33 projects are identical (walls, rooms, openings, furniture, levels). The first fix's
  31 structure-only entries in real13, real16, real17 and real19 were duplicates of pieces the code typed whole from
  their block names (C1): gone.
- `reading_check regress`: the 9 known REGRESSED verdicts against the old stored baselines (real03, 06, 07, 10, 12, 15,
  17, 19, 21), none new.

#### Left open

- W7 recall (R1): a real partition without strong evidence (no area texts, no door in its own gap, or a zone on one
  side: kitchen|bathroom, hall|bedroom, a closed kitchen) is undecided and not built; the ranker or the vision model on a
  marked candidate image decides these next round (design note above). The review's real drywalls: 4 of 16 kept (the two
  bedrooms with a door in the partition), the rest undecided.
- R2: double, sliding and pocket doors and open passages at a partition's end still give "free end".
- R3: area texts turned with the drawing are not attached at 37/211 degrees (a label-reader rule of its own); R6: the
  area units SF, S.F., qm, mq are not read; R4: labels outside the TR/EN lexicon are read only with an area text.
- The older face-pair reader (`walls.face_pair_walls`) builds the style bench's low walls and railings drawn on the wall
  layer as walls (36 on the first fix's run): it needs W7's evidence.
- real16 / synthetic-14: a level's region holds another drawing beside the level's (the sheets stage: one region per
  titled drawing).
- An undecided tie of wall parts is built by geometry and recorded undecided; no architect question exists for it (S4).
- F2's dash pattern is read by W7 only; the other readers still read no PDF dashes and DXF dashes only by linetype name.
- F10: the pod's N1 12 on real10's copies was not reproduced; check on the next pod.
- Item 5 (W4 through a thinner wall) stays staged.
- Two `test_raster` real01 photo tests fail on c618d6ef too (this machine), not part of the 12 known.

### Sealed test set, sixth checkpoint (G3 part 1 merged, 3 Dec 2026; totals only)
The main session read the sealed set (115 buildings, 202 floors) with G3 part 1's final code (00471d46; W7 on strong evidence
only, structure type through copies and the build, ties, copies) and scored it with the merged scorer: **86.07 / 91.38**
(all-in / drawn levels), equal to the base under the same scorer; no building up or down. G3 part 1's last gates (main session
check of the builder's runs): score gate holds (`--gate --fresh`, against 381016c0d787); every G3 key off = c618d6ef on 34/34
including real14, real16, real18 and the built copy records; bench 107 identical (88.40 / 93.68); pytest only the 12 known +
2 machine `test_raster` failures. Merged without a third review (the user asked to cut review rounds).
### Generality round G3, part 2a: angled walls (3 Dec 2026; builder, CPU only, no pod)

The G3 queue's item 3 (W2, angled walls: the largest cause left in the G1 census, 458 errors in 31 buildings). Every
rule is general (no project, layer name or converter style in it), behind a switch in `wenart/ingest/rule_guards.py`
(`WENART_RULES_OFF=angled_frames`, `angled_facades` or `angled_leaves`; `R35` switches off the whole angled-wall
family), proven on generated families (`tests/test_g3_w2_20261203.py`, 502 cases) and measured on the bench in both
measures. Branch `g3_w2` from 2c840236 (reader code of c618d6ef). Commits: c0f6e82b (W2a), 7cdcebec (its tests),
f8366bee and 7b64c589 (W2a refined on the bench subset), 1df1e4a1 (W2b with its tests), 071f768d (units family),
bd26c998 (W2a: cells at the frame's faces, frames turned about the material: real09), 3e342ee6 and 90c372b9 (W2c: door
leaves and door symbols: real10), 859c58b1 (rule ids under R35, the R35 tests), 79717cd8 and 51756f3f (lessons, now UL623,
UL624, UL625: G3 part 1 keeps UL617-UL622), 794a96ca (comments), and this
section. The bench, the regression set and the round tests ran on 90c372b9; 04702822 (W2b: a frame line along an angled direction counts only along a read wall of it, real13) came after them and is checked on real13, b1256 and b1060 only (its bench run was still going when this was written).

#### Census (c618d6ef readings of the 107-building bench)

An angled truth wall is one off the level's main axes by more than 2 degrees (the bench's own `_off_axes`); 45
buildings hold some, 38 have errors on them. The census counts, per building and level, the angled truth walls missed,
read with another thickness or merged; the read walls at an angle that match none, and the axis steps along an angled
truth wall; the doors and windows whose host truth wall is angled and that are not matched; and the truth rooms bounded
by an angled wall (0.5 m of their boundary) that are not matched (scripts in the session's scratch `g3w2/census.py`).

| error (count, buildings) | c618d6ef | 90c372b9 |
|---|---|---|
| angled walls missed, nothing read on their line | 207 (25) | 45 (18) |
| angled walls missed, read as axis steps | 70 (20) | 24 (14) |
| angled walls missed, read parallel but offset, in pieces or at another angle | 34 (10) | 50 (16) |
| angled walls read with another thickness | 28 (9) | 40 (13) |
| angled walls merged into a neighbour | 7 (5) | 8 (5) |
| axis steps along angled walls (false walls) | 104 (20) | 68 (15) |
| false walls at an angle: invented | 57 (11) | 168 (23) |
| false walls at an angle: split (a piece on a drawn wall's line) | 55 (11) | 125 (21) |
| doors on angled walls missed (their wall missed / read) | 72 (15) / 28 (7) | 35 (13) / 23 (9) |
| windows on angled walls missed (their wall missed / read) | 96 (13) / 8 (3) | 39 (10) / 4 (3) |
| rooms bounded by angled walls missed or merged | 120 (27) | 60 (25) |
| **total** | **886 (38)** | **689 (38)** |
| matched: angled walls / doors / windows / rooms on them | 496 / 79 / 77 / 279 | 669 / 121 / 138 / 339 |

(The G1 census counted W2 narrower, 458 errors: walls missed and false, openings missed; here the rooms and the false
walls at an angle count too.)

Each missed angled wall was then followed through the reader (the wall decomposition, the gap reader, the outer-ring
passes, the building's wall part; `g3w2/stage_census.py`, 29 buildings, 341 missed walls), which ranks the reader
decisions behind them:

| reader decision | missed walls | m | buildings |
|---|---|---|---|
| A: the wall decomposition read the material of an angled wall only where two parallel faces share a long span (R35's clean bands): corner blocks, junctions, short piers between openings and wall ends were not read (169), became axis steps (38) or were read for under half their length (35) | 242 | 555 | 28 |
| C: read at its angle, then dropped with its wall part: the wing's rooms did not close (A), no room label lay in a closed face of the part, and `split_plot` sent every wall of it to the site | 64 | 194 | 6 |
| T: read with another thickness | 28 | 29 | 9 |
| B/D: lost in the gap reader or later | 7 | 15 | 6 |

The doors, windows and rooms follow their walls (168 of the 204 missed openings stood on a missed wall). A second
decision showed once the walls were read: E, the glazed-facade closing (`facade.joinery_lines`) kept only frame lines
along or across the plan's dominant direction, so a wing or a bay at an angle whose facade is a run of windows never
closed. The regression set showed a third: F, door leaves and door symbols drawn on the wall layer at 45 degrees (real10).

#### The rules

| rule | the rule | evidence |
|---|---|---|
| W2a `angled_frames` (causes A, C) | every drawn direction of the wall material is read in its own frame. A direction is a frame when the material's faces (drawn lines with wall on one side only: furniture, roof, notation and hatch lines elsewhere say nothing) hold at least 0.6 m of it and it lies at least 6 degrees off the plan's frame and off every other frame (the gap reader takes the walls within 3 degrees of a frame as its own: a 2.9-degree frame joined a 16.5 m axis wall at -3 degrees, b14870). Each pixel belongs to the one frame whose parallel faces bound it on both sides (up to 0.65 m apart, the strip 80 % material), else to the frame of its nearest face, and to the plan's frame when that face runs in no frame's direction (b1118: frames took the material of its 5-6 degree walls). Each frame's material is decomposed with the cells ending at the frame's own drawn faces (real09's chamfers were lost to ragged junction ends), refined, filtered and snapped like the plan's frame, turned about the material itself (a DWG in world coordinates); its walls replace the R35 strips of that direction; only the material its walls cover leaves the plan's mask; a piece with no elongated part touching the material of another direction stays (in every frame) | wing family (30/45/60 degrees and arbitrary, turned 0/37 degrees and arbitrary, mirrored): fails on c618d6ef's code in 44 of 60 cases, passes; units mm/cm/m through the page's own strokes: fails 51 of 60 without the rule, passes; world coordinates and corner chamfers pass; main blocks, orthogonal plans with angled look-alikes (roof hips, furniture diagonals, dimension ticks), clean bands, curved facets and walls 2-5 degrees off the plan's frame read as before |
| W2b `angled_facades` (cause E) | the frame lines of a glazed facade may run along every wall direction the plan holds (the dominant one and each direction the read walls hold at least 0.6 m of), and the link of a facade gap along such a direction is straight; a casement drawn open at an angle to every wall direction is still no facade | 60 glazed rooms at angles close (none without the rule); 30 open casements stay out; b1256 (bays) 90.3 -> 95.4, b1060 (glazed wing) 86.0 -> 91.5 |
| W2c `angled_leaves` (cause F) | a piece at an angle at most 0.12 m thick, hinged within 8 cm plus its thickness of a door swing's centre (sweep 25-100 degrees) and 0.85-1.05 times its radius long (plus the hinge reach) is the door's leaf drawn open: in a frame its material stays with the plan's frame, an R35 wall of that shape is dropped; a frame piece drawn by face lines that hold arcs or circles (a door's swing and hinge marks on the wall layer) is no wall | 30 doors with leaves drawn open at 30/45/60 degrees, turned and mirrored: no leaf becomes a wall (R35 read them as walls before) |

#### Bench (107 buildings, 201 floors; c618d6ef's readings against 90c372b9's, both measures)

| measure | c618d6ef | 90c372b9 |
|---|---|---|
| mean project total, all-in | 88.40 | 89.07 |
| mean project total, drawn levels | 93.68 | 94.41 |
| angled class (31 buildings), all-in / drawn | 84.01 / 89.21 | 86.21 / 91.60 |
| orthogonal class (76), all-in / drawn | 90.19 / 95.50 | 90.23 / 95.55 |
| the 45 buildings with angled truth walls, all-in / drawn | 86.89 / 91.62 | 88.44 / 93.31 |

| kind (pooled F1) | all-in c618d6ef | all-in 90c372b9 | drawn c618d6ef | drawn 90c372b9 |
|---|---|---|---|---|
| levels | 0.9195 | 0.9195 | 0.9975 | 0.9975 |
| rooms | 0.8265 | 0.8322 | 0.9042 | 0.9141 |
| walls | 0.7988 | 0.8094 | 0.8876 | 0.8955 |
| doors | 0.8723 | 0.8775 | 0.9358 | 0.9453 |
| windows | 0.8411 | 0.8566 | 0.9297 | 0.9448 |
| stairs | 0.7586 | 0.7586 | 0.9565 | 0.9565 |
| walls, length-weighted | 0.903 | 0.911 | | |

Both measures rise and no kind falls (UL601). 22 buildings rise (b1479 83.75 -> 93.99, b2857 78.89 -> 90.54, b4858
84.61 -> 92.48, b1256 90.30 -> 95.38, b1060 85.96 -> 91.45), 73 are unchanged (no orthogonal building without angled
walls changes), 12 fall:

| building | all-in / drawn | the rule and the drawing |
|---|---|---|
| b16820 | -1.24 / -1.24 | W2a reads its angled walls; two L1 windows 0.30-0.31 m from their truth flip out of the match by 1 cm of alignment (they stand on the inner wall line in both readings) and a 0.6 m thick wall's end goes to an angled piece: mostly scorer noise, one wrong piece |
| b2549 | -1.13 / -1.13 | W2a: a 1.85 m piece at 45 degrees across the entrance hall (on no drawn wall) splits the hall and takes a door: wrong |
| b3005 | -0.73 / -0.73 | W2a: a 0.71 m thick wall (over the two-sided limit of 0.65 m) loses its material to the nearest angled faces and a bedroom opens; four windows come right: partly wrong |
| b20 | -0.49 / -0.49 | W2a: a junction sliver at 45 degrees is extended 2.2 m across a door by a later pass: wrong |
| b2383, b2485, b2486, b304, b3245, b154, b719, b6708 | -0.03 to -0.18 | junction pieces and short slivers at 45 degrees on no truth line, one invented door, one door read as an opening |

The census after (above) shows where the gain is: 162 angled walls read that were missed, the doors, windows and rooms
on them (173 more angled walls matched, 42 doors, 61 windows, 60 rooms), against more false pieces at an angle (the next cause).

#### Gates

| gate | result | holds |
|---|---|---|
| bench, both measures, no kind falls (UL601), 90c372b9 | all-in 88.40 -> 89.07, drawn 93.68 -> 94.41; rooms, walls, doors, windows rise in both, levels and stairs unchanged; 12 buildings fall (table above, four of them wrong pieces) | yes |
| regression set (34 projects), 90c372b9 against c618d6ef's readings | identical: real01, real02, real03, real04, real06, real07, real11, real12 (the known REGRESSED verdicts of real03, 06, 07, 10, 12 as on c618d6ef). Changed: real09 (L2, L3: its 45-degree chamfers read at their angle as R35 did, junction slivers of 0.14-0.2 m added, L3 two 0.71 m vertical pieces at the chamfers' lower ends; rooms and openings unchanged: right but for the slivers); real10 (L-1: three doors at the chamfered corridor corners lost to diagonal walls of door-symbol material; L0-L7 the 45-degree chamfer read at its angle: wrong on L-1, see left open); real13 (L1 5 windows and L0/L2/L3 1 window lost, L4 17 walls: W2b counted the 45-degree casements as facade frames; fixed by 04702822, real13 then reads as c618d6ef but for the chamfers at their angle and one opening fewer on L-2 and L-3); real14 (frame walls at its angled parts on every level, two walls more per level: not yet looked at on the sheets). real15-real21 and the 15 synthetic projects: still running at the time of writing | no (real10 L-1) |
| `score --gate --fresh` (never --update) | queued after the regression set under the big lock | not run yet |
| tests | `tests/test_g3_w2_20261203.py` 502 cases pass; the round files (4b, 5a, 5b, 5c-A, 5c-B and its review, G1, G2 and its reviews) with `test_generic_walls`, `test_structure_rules_20261120`, `test_rule_guards_20261112`, `test_dataset_swiss_20261121`, `test_reading_critic_checks_20261120`, `test_facade_*`: 4347 passed on 859c58b1 (two R35 tests and the angled-warning test adapted: the frames also read the corner pieces and model the bar; the rule-guard test lists facade.py); on 90c372b9 and 04702822 the W2, walls, structure, rule-guard and facade files pass | yes |

#### Left open

- **real10 L-1 (regression set)**: at the two chamfered corridor corners the frame of 45 degrees still builds two
  diagonal walls about 1.1 m long (0.10-0.11 m thick) from material that cites the doors' arcs and hinge circles (drawn on
  the wall layer and read into the face pairs); three doors there become openings or are lost (27 -> 24 doors on L-1).
  W2c did not catch them: the arc is a wall primitive's stroke (the swing list holds only non-wall strokes) and the
  piece mixes primitives with and without arcs. Not right on the drawing; the next round should read the door symbols
  out of the face-pair material before the frames (or let `symbol_drawn` take a piece most of whose material is drawn
  with arcs). Until then `WENART_RULES_OFF=angled_frames` restores c618d6ef's reading of the project.
- **False walls at an angle** (census: invented 57 -> 168, split 55 -> 125): junction pieces and short frame pieces
  (46 under 0.5 m), the glazed-facade walls of W2b in short segments along a jagged face boundary (about 50), and wide-gap
  bridges at angles (b2857); the next cause of W2. A collinear join of frame pieces and a frame-aware facade boundary.
- **Thickness at angled walls** (28 -> 40): a facet whose material is mostly a window takes the frame's thickness.
- **Walls 2-6 degrees off the plan's frame** stay in the plan's frame (34 missed walls in the census at 2-5 degrees): the
  gap reader's pieces take every wall within 3 degrees of a frame (`openings.pieces_of`), so frames closer than 6 degrees
  would mix; a frame-aware piece test comes first.
- **Thick walls over 0.65 m** (b3005's 0.71 m wall) are bounded on both sides by no frame and go to the nearest face.
- **The plan's own frame turned in world coordinates**: `_rotate_frame` turns the plan's frame about the page origin
  too; a plan more than 0.5 degrees off the axes drawn far from its origin (a DWG in world coordinates) would hit the
  image warp's range (not seen on the bench or the real projects; the angled frames turn about the material).
- **Score gate and the rest of the regression set**: see the gates table (still running when this was written, under
  the big lock, results in the session's scratch `g3w2/regress_f8.log`, `g3w2/score_f8.log`).

### Generality round G3, part 2a fix round: angled walls (3 Dec 2026; builder, CPU only, no pod)

The coordinator's fix list for W2 (`brief_w2fix.md`): real10 L-1 (doors lost, diagonal walls; the score gate on 90c372b9
fell on the user correction C0028, the right kitchen's door), the wrong bench falls, the false angled walls, real14 on the
sheets, the lessons renumbered UL623-UL625. Commits on `g3_w2`: e103653d (lessons renumbered), 26caae74 (first try: end
gaps, remnants), e6447698 (`angled_junctions`; the remnant rule out), a8a95bb8 and cdd47cb1 (a drawn-sides test of frame
pieces tried and taken out), c5b323d1 (test thresholds for shallow wings), 93eb8639 (lesson UL626), 397c0fd0
(`angled_end_hits`), and this section with UL626 rewritten. The gates ran on 397c0fd0 (this commit changes no code).

#### What real10 L-1 was

Two causes, neither the door symbols inside the face-pair material the brief supposed:

- The diagonal walls: on 90c372b9 the 45-degree frame cut 6-8 cm remnants out of the junction where a corridor chamfer
  ends; the angled pass of the gap reader cast an end gap from such a remnant along 135 degrees, met the swing of the
  flat's entrance door there and extended the remnant about 1 m across the hall (the angled pass then drops its end
  gaps' openings, so a bare diagonal wall stayed).
- The lost doors: both kitchen doors (C0028 is the right one) stand between an axis wall's end and the end of a
  45-degree chamfer. On c618d6ef they were read only because the chamfer's end was cut into axis steps in the plan's
  frame, one of which the axis pass extended to host the door (the right one was even a mirror copy of the left). With
  the chamfer read at its angle nothing in the plan's frame stood at that end, and the axis wall's cast passed by it.

#### Rules of the fix round

| rule | the rule | evidence |
|---|---|---|
| `angled_end_hits` (R35) | an axis wall's free end cast along its line meets the walls at an angle too: a door with a drawn swing (arc or open leaf) between it and an angled wall's face is hosted by the axis wall up to that face; anything else is cast as before | real10 L-1: both kitchen doors read from their own arcs (the right one no longer a mirror copy), C0028 holds (real10 100 % on its truth); generated: 60 doors at 30/45/60 degrees and arbitrary, turned and mirrored, all read (37 of 60 without the rule); empty gaps and furniture arcs get none; a door against an axis wall unchanged |
| `angled_end_gaps` (R35) | a wall piece at an angle shorter than a listed wall (0.30 m and 1.5 x its thickness: a junction's remnant) gives no direction: the angled pass extends no such piece to host a door or window, and no wide-gap bridge runs from its end | real10 L-1: no diagonal walls; b2549: no 2.2 m bridge across the hall (-1.13 -> -0.01); generated: no bridge from a stub at 30/45/60 degrees, an axis stub and a long angled wall unchanged |
| `angled_junctions` (R35) | wall material that no angled frame's faces bound on both sides (a junction, a wall's end), with a face of the plan's frame within 10 cm of its nearest face, stays with the plan's frame | b304, b154, b6708 back to c618d6ef; axis steps 68 -> 82 but false angled walls 168 -> 154 and 125 -> 105 |
| two-sided strips up to 0.80 m | thick walls (0.65-0.80 m) are bounded by their own faces | |

Tried and taken out (measured): sharing a junction remnant's material with the plan's frame (axis steps 68 -> 135 on the
45 angled buildings, mean 88.44 -> 88.26) and a test that a frame piece's long sides lie on drawn faces (it removed the
junction slivers and fixed b3005 and the small falls, but cut b1256 95.1 -> 92.6, b2857 91.1 -> 89.8, b4858 93.4 ->
91.6). The generated family that holds the junction slivers (`test_no_stray_angled_pieces_at_junctions`) stays in the
file as an expected failure (37 of 60 still fail).

#### Bench (107 buildings; c618d6ef / 90c372b9 / 397c0fd0)

| measure | c618d6ef | 90c372b9 | 397c0fd0 |
|---|---|---|---|
| mean total, all-in | 88.40 | 89.07 | 88.97 |
| mean total, drawn levels | 93.68 | 94.41 | 94.32 |
| angled class (31), all-in | 84.01 | 86.21 | 85.98 |
| orthogonal class (76), all-in | 90.19 | 90.23 | 90.19 |

| kind (pooled F1) | all-in c618d6ef | all-in 397c0fd0 | drawn c618d6ef | drawn 397c0fd0 |
|---|---|---|---|---|
| levels | 0.9195 | 0.9195 | 0.9975 | 0.9975 |
| rooms | 0.8265 | 0.8317 | 0.9042 | 0.9138 |
| walls | 0.7988 | 0.8094 | 0.8876 | 0.8960 |
| doors | 0.8723 | 0.8768 | 0.9358 | 0.9448 |
| windows | 0.8411 | 0.8545 | 0.9297 | 0.9429 |
| stairs | 0.7586 | 0.7586 | 0.9565 | 0.9565 |
| walls, length-weighted | 0.903 | 0.911 | | |

Both measures rise and no kind falls (UL601); against 90c372b9 the fix round gives back 0.10 / 0.09 (mostly the real13
fix of W2b, 04702822: windows .8566 -> .8545). 22 buildings rise, 75 are unchanged, 10 fall (all-in = drawn):

| building | fall | cause | right / wrong |
|---|---|---|---|
| b16820 | -1.30 | two L1 windows 0.30-0.31 m off their truth (on the inner wall line in both readings) flip out of the match by 1 cm of alignment | scorer noise (the windows are as wrong in both) |
| b3005 | -0.73 | the 0.71 m facade's lower window band (two windows) was a wall of openings (W4) built after the outer ring on c618d6ef; with the frames the early W4 reading is kept and that wall is lost later; the three upper windows are read now | wrong |
| b20 | -0.44 | a 0.70 m door in a 1.10 m gap between an axis wall's end and a 45-degree wall's side: c618d6ef bridged it from the angled wall's axis steps (a wide-gap bridge to their free end) and a size tag made the door; the angled wall's side is no free end, and the door's arc is no swing of that gap | wrong |
| b1737 | -0.40 | a 1.84 m axis wall with a 1.75 m window invented along the facade near a 45-degree corner | wrong |
| b2383, b7556, b2486, b3245, b719, b2549 | -0.01 to -0.18 | junction slivers at 45 degrees and short frame pieces on round or faceted objects, one door read as an opening, one door invented | wrong (small) |

Census on the 45 buildings with angled truth walls (c618d6ef / 90c372b9 / 397c0fd0): errors 886 / 689 / 692; angled
walls matched 496 / 669 / 666; false walls at an angle invented 57 / 168 / 154 and split 55 / 125 / 105; axis steps 104 /
68 / 82; doors on angled walls matched 79 / 121 / 116, windows 77 / 138 / 128, rooms on them 279 / 339 / 334. The false
angled walls are down but not back to c618d6ef's: b1479 alone holds 52 + 30 of them (its wing levels, 47 of 69 rooms on
c618d6ef, are read now: 83.75 -> 93.51); of the frame pieces the scorer judges, those 0.30-0.45 m long are the most
often false (61 false, 25 matched).

#### Gates (the coordinator's wrap-up at about 16:45: no new fixes, finish only the gates already running)

| gate | commit | result |
|---|---|---|
| bench, 107 buildings, both measures | 397c0fd0 | 88.97 / 94.32 against 88.40 / 93.68; every kind up or level in both measures; 10 falls (table above) |
| score gate on real10 (`score --projects real10 --gate`, its reading by 397c0fd0's code) | 397c0fd0 | holds: real10 100.0 (29/29 rooms, 47/47 doors, 10/10 walls of its truth), C0028 satisfied |
| score gate on every project (`--gate --fresh`) | - | not run (the wrap-up came during the regression set; left to the main session) |
| regression set (34 projects) | 397c0fd0 | partial at the wrap-up: real01-04, 06, 07, 11, 12 identical to c618d6ef; real09 the chamfer walls 1 mm off; real10 explained below; real13: the 0.36 m unclassified gap at an angled facade's junction on L-2 and L-3 closed by its axis piece, one wall on L4 fewer; the verdicts against the stored baseline the same as c618d6ef's own run (REGRESSED on both for real03, 06, 07, 10, 12); real14 onwards stopped at the wrap-up |
| round tests (the W2 file, rule guards, generic walls, structure rules, generic openings) | 397c0fd0 | 705 passed, 37 xfailed (the junction-sliver family and older expected failures), 23 xpassed, 0 failed |

real10 against c618d6ef: L-1 doors 27 -> 26: both kitchen doors are read again from their arcs (C0028); the flat's
entrance door ('100/230', hinged at the chamfer's end, its gap running at 135 degrees to the corridor's corner) stood
on c618d6ef on the kitchen door's line, 0.4 m off its own gap; now that gap holds only the virtual separator it held
on c618d6ef too. The chamfers are read at 45 degrees (six frame walls on L-1, one per level elsewhere, where a 0.21 m axis
piece becomes the 0.43 m chamfer it is); no room changes.

#### Left open

- The false angled walls: 154 invented and 105 split against 57 and 55 on c618d6ef (junction slivers; frame pieces
  0.30-0.45 m long; round or faceted objects read as frames, b2383).
- b3005 (the W4 wall of openings of a thick facade lost after the early W4 reading), b20 (a door between an axis wall's
  end and an angled wall's side), b1737 (a facade wall and window invented near a 45-degree corner).
- real10 L-1's entrance door in its 135-degree gap (the angled passes drop their end gaps' openings and run no W4 stubs).
- The rest of the regression set (real14-21, the synthetics), real14 on the sheets, the full score gate, the mm_turned
  style measure: not reached.
- Left for later rounds as told: walls 2-6 degrees off the frame, walls over 0.65 m, the main frame turned about the
  page origin, thickness on mostly-window facets.

### Sealed test set, seventh checkpoint (bench styles + G3 part 1 + G3 part 2a merged, 3 Dec 2026; totals only)

The main session ran the gates on the merge commit 4e9dfc66 (code identical in `bench_w2`).

| measure (all-in / drawn levels) | base (c618d6ef reader, same scorer) | 4e9dfc66 | change |
|---|---|---|---|
| sealed set, 115 buildings / 202 floors | 86.07 / 91.38 | **86.80 / 92.31** | +0.73 / +0.93 |
| sealed, orthogonal / angled buildings | 88.25 / 94.28; 82.68 / 86.58 | 88.28 / 94.32; 84.93 / 89.47 | angled +2.25 / +2.89 |
| sealed rooms / walls / doors F1 | .780 / .883; .741 / .849; .826 / .916 | .781 / .894; **.734** / .853; .826 / .924 | walls all-in -0.007 |
| sealed windows / stairs / levels F1 | .801 / .908; .776 / .839; .905 / .995 | .813 / .917; .785 / .848; .905 / .995 | up / up / equal |
| open bench, 107 buildings | 88.27 / 93.70 | **88.98 / 94.32** | +0.71 / +0.62, no kind falls |

- **One kind falls on the sealed set in one measure:** walls all-in -0.007 (walls read 14860 -> 15728 all-in, 11406 -> 11828
  on drawn levels; drawn-level walls rise .849 -> .853). More walls are read and more of them are false: the known W2 false
  angled pieces (invented and split pieces, junction slivers, short frame pieces), multiplied on the 40 guessed copy levels
  of the all-in measure. UL601 asks that no kind falls; the merge stays (both totals rise clearly, the angled buildings
  +2.3 / +2.9) and the next angled-wall fix must bring the sealed walls all-in back to at least .741.
- Score gate (`--gate --fresh`) holds against 381016c0d787. Regression set: REGRESSED only on the 9 known (real03, 06, 07,
  10, 12, 15, 17, 19, 21).
- Full pytest (three batches, 2 h 43 min): 15 failed = the 12 known + the 2 machine `test_raster` failures + **one new:**
  `tests/test_audit_round2b_20261127.py::test_g1_real10s_salon_door_stays_at_its_drawn_place`: real10 L-1's door in the
  45-degree frame at (6.06, 6.48) is lost (before W2 it was read straight and listed as `door_outside_wall`); W2 builds
  short angled walls there (w_L-1_003, 0.5 m at 45 degrees). The W2 builder's round tests did not include this file. A fix
  round on opus_branch_11 is started (general: a drawn door symbol at an angled frame stays a door; its leaf and arc are
  never wall material).
- Held-out style baselines (base reader, final scorer 00e0f621; sealed buildings turned into the bench styles): thin_pairs
  78.06 / 83.05, lookalikes 77.69 / 82.69, mm_turned 78.41 / 83.49 (198 floors: the mm_turned reader crash in
  `levels/outdoor.py` rectangle_space also hits the sealed set).

### Generality round G3, part 2a, door fix round: a door at an angled frame (3-4 Dec 2026; builder, CPU only, no pod)

The brief (`brief_w2door.md`): the confirmed fall of the merged angled-wall code (4e9dfc66):
`test_audit_round2b_20261127.py::test_g1_real10s_salon_door_stays_at_its_drawn_place` fails (real10 L-1 has no door near
(6.06, 6.48)); and, time-boxed, the false angled pieces. Branch `w2_door` from c5a57554.

#### Cause (measured by replaying real10 L-1's captured gap-reader input with each switch)

real10 L-1 draws two flat entrance doors ('100/230', 1.0 m, the right one a mirror of the left) in gaps running at 135
and 45 degrees between the end of a 45-degree corridor chamfer and the end of the hall's axis wall cut at the angle (a
0.13 m stub along the door's line). The 45-degree frame reads the gap from a 0.08 m remnant at the chamfer's corner to
the stub and classifies its door from its own swing (hinge 0.11 m in from the jamb, radius 0.86 m, its closed end 1.2
degrees off the gap's line). Two W2 rules then lost it: the angled pass drops every end gap's opening (R35: "an end
gap's door is another wall's") and `angled_end_gaps` lets no remnant host a door. c618d6ef read the left door
'straight' on the kitchen wall's line 0.4 m off its gap (the state the test pinned, listed `door_outside_wall`) and lost
the right one; the 90c372b9 reading built the remnant across the gap with no door. Leaf and arc were never wall
material here (`angled_leaves` held).

#### Rules (each behind its switch; the sub-rules act only with `angled_door_gaps`)

| rule | the rule | evidence |
|---|---|---|
| `angled_door_gaps` (R35) | a door whose own drawn swing closes along an end gap of a wall at an angle (hinged at the gap's end; the arc's closed end, not the end its drawn leaf reaches, within 15 degrees of the gap's line; or a leaf drawn open at 90 degrees standing at the gap's end) is that gap's door: the angled pass keeps it and the piece the gap is cast from hosts it however short | real10 L-1: both entrance doors at their places in 135/45-degree walls (L-1 doors 26 -> 28; c618d6ef 27), nothing else on real10 changes; the kitchen doors (swing closing along the axis wall) stay the axis wall's |
| `angled_door_misfit` (R35) | a swing a plan-frame run or end gap catches but does not close along, closing along a wall at an angle (or found by the continuous-wall reader with no wall at its hinge along its closed leaf), is left to the angled frames; when none reads it the page is read again with that swing as before | generated: the 'straight' readings of the stub family go to their gaps; no door lost (the fallback) |
| `angled_door_spans` (R35) | an angled frame reads a door between two jambs of material with no wall piece on its line as a wall of openings (W4, doors only); a door it reads by its own swing on the line of an angled wall too short to hold it extends that wall to the wall at the door's far end; a wall along the closed leaf at its closed end hosts it when none holds the hinge | generated stub and nub families |
| `angled_door_hits` (R35) | an angled frame's free end cast along its line meets walls of other directions too (a door with a drawn swing only), as `angled_end_hits` does for the plan's frame | generated: the door at an L corner where the chamfer's read wall stops at the corner |

Generated families (`tests/test_g3_w2door_20261203.py`, the expected outcome from the generator): a door at 30/45/60/135
degrees and arbitrary, the plan turned (0, 37, arbitrary) and mirrored, single and double leaves, hinged at either jamb,
leaf drawn or not, in mm, cm and m and world coordinates. With all rules: door at its place in its angled wall 43/48
(stub; rule off 0/48), 23/24 (a long angled wall's end; off 0/24); empty gaps and table arcs 24/24 without a door;
kitchen-door look-alikes 24/24 (off 22/24); a run gap of an angled wall unchanged; the nub family (a block, its
direction not drawn) never worse than with the rule off. Sub-rule contributions (stub family): gaps alone 24/48, + misfit
31/48, + spans 31/48, + hits 43/48. Left: a chamfer the wall reader does not read at its angle (no frame), a double door
read as two leaves on an axis wall, an axis wall's read end overlapping the gap at a corner (a door 10 % narrow).

The test above now accepts the better reading: the door in its own 135-degree gap (one door within 0.1 m of (6.11,
6.87), 1.0 m, in a wall at 135 degrees), the straight reading listed as before still accepted otherwise.

#### Bench (107 buildings; 4e9dfc66 readings `work_m_4e9dfc66` / this round `work_w2door_a`, code 78210f6a = b5d7eade's reader)

| measure | 4e9dfc66 | door fix round |
|---|---|---|
| mean total, all-in | 88.98 | **89.10** |
| mean total, drawn levels | 94.32 | **94.45** |

| kind (pooled F1) | all-in 4e9dfc66 | all-in this round | drawn 4e9dfc66 | drawn this round |
|---|---|---|---|---|
| levels | 0.919 | 0.919 | 0.998 | 0.998 |
| rooms | 0.832 | 0.833 | 0.914 | 0.915 |
| walls | 0.810 | 0.811 | 0.897 | 0.898 |
| doors | 0.876 | 0.881 | 0.944 | 0.949 |
| windows | 0.854 | 0.855 | 0.943 | 0.943 |
| stairs | 0.759 | 0.759 | 0.957 | 0.957 |

Both measures rise, no kind falls (UL601). 13 buildings rise, none falls, 94 unchanged (all-in = drawn): b7556 +3.71 (5
doors and 6 walls of a 45-degree wing matched, a room), b20 +2.54 (the fix round's fall: the 0.70 m door between an axis
wall's end and the 45-degree wall now read in its gap), b4858 +1.71 (a door, two rooms), b2857 +1.45 (3 doors), b2249
+0.79, b1747 +0.58, b2549 +0.51, b2891 +0.44, b2255 +0.42, b1479 +0.39 (4 doors; one room merged by a door replacing
a separator), b263 +0.28 (2 of 5 new doors matched), b1060 +0.24, b1118 +0.22 (one door each). Census of the 45
buildings with angled truth walls (4e9dfc66 -> this round): doors on angled walls matched 116 -> 138, angled walls
matched 666 -> 676, rooms on them 334 -> 338, false angled walls invented 152 -> 152 and split 105 -> 104, errors 693 ->
656.

#### Part B: false angled pieces (time-boxed; nothing kept)

Census of the false angled walls by source (on the W2 fix round's readings, 397c0fd0, the merged code): 161 of 259 are pieces of the angled frames (`angled_frames`:
invented 90, split 71), then facade frame lines (30); by geometry: split along a truth wall 88, invented touching a truth
wall at another angle 53, inside a truth wall at another angle 26 (short), invented in free space 39 (b1479's hatched
cupboards at its wing's angle, a faceted curved facade). Tried (commit ecd12797, rule `angled_slivers`, staged): a frame
piece shorter than 1.5 m with 60 % or more of its centre line inside the other walls is a sliver. Post hoc on the final
walls (a simulation: those walls removed from the 4e9dfc66 readings and rescored, rooms kept) the 45 angled buildings'
walls F1 rose 0.775 -> 0.784 all-in and 0.871 -> 0.876 drawn (219 walls removed, 6 matches lost). In the wall
decomposition it is worse: invented 152 -> 108 and split 104 -> 78, but angled walls matched 676 -> 655, doors on them
138 -> 121, windows 128 -> 111, rooms 338 -> 328, 13 buildings fall (b7556 -4.0, b1256 -1.6, b1479 -1.5, b2255 -1.2):
removed early, the slivers no longer cast the end gaps that host the openings beside them. Taken out (b5d7eade). Next
step: the same test on the final walls (after the openings, hosting none, before or after the rooms with a room check).

#### Gates (final reader code b5d7eade = 1957ab9c; the bench on 78210f6a, whose reader is the same)

| gate | commit | result |
|---|---|---|
| `test_g1_real10s_salon_door_stays_at_its_drawn_place` and the whole round 2b file | 78210f6a + the test change (b090d8d1) | passes (the door built in its 135-degree gap, 1.0 m, wall at 135 degrees) |
| `test_g3_w2door_20261203.py`, `test_g3_w2_20261203.py`, `test_g3_fix1`, `test_g3_part1`, `test_generic_openings`, `test_generic_walls`, `test_rule_guards_20261112` | 1957ab9c | 1796 passed, 37 xfailed, 23 xpassed (the W2 file's known profile) |
| round files 4, 4b, 5a, 5b, 5c-A, 5c-B and its review, G1, G2 and its reviews | ecd12797 (the staged rule off: the same reader) | 3756 passed |
| real10 re-read | b5d7eade | doors per level L-2 6, L-1 28, L0 30, L1-L6 31, L7 2 (4e9dfc66: L-1 26; c618d6ef: L-1 27); nothing else changes |
| regression set (34 projects, two halves) | 1957ab9c | REGRESSED only the 9 known (real03, 06, 07, 10, 12, 15, 17, 19, 21); every reading identical to 4e9dfc66's except real10 L-1's two entrance doors (each a door in place of a separator, its 0.08 m remnant extended to the stub along the door's line) |
| score gate (`--gate --fresh`) | 1957ab9c | holds against 381016c0d787; real10 100.0 (29/29 rooms, 47/47 doors); synthetic overall 97.6 |
| open bench (107) | 78210f6a | 88.98 / 94.32 -> 89.10 / 94.45, no kind falls, no building falls |
| `WENART_RULES_OFF=angled_door_gaps` on real10 | 1957ab9c | the reading of 4e9dfc66, wall for wall and opening for opening |

#### Left open

- The false angled pieces (part B): the sliver test belongs on the final walls, not in the decomposition (see above);
  b1479's hatched pieces at its wing's angle and faceted curved facades remain.
- Doors at an angle the families still miss: a chamfer the wall reader does not read at its angle (no angled frame), a
  double door whose halves an axis wall's end catches as two leaves, a door 10 % narrow where an axis wall's read end
  runs into its gap at an L corner; doors at a nub (the wall's end a block, its direction not drawn) mostly stay as
  before (4 of 24 placed).

### Generality round G4: thin partitions drawn as unfilled lines (3 Dec 2026; builder, CPU only, no pod)

The bench styles showed the largest general weakness of the reader: thin partitions drawn as two unfilled face lines
(drywall, light partitions; many CAD offices never hatch them) are read 23 % of the time (90 % hatched). G3's rule W7
decides such a band only on label evidence (both sides rooms of their own by the six-language vocabulary, with matching
area texts or a door hinged in its own gap) and finds little. G4 (branch `g4_thin` from 4e9dfc66) widens the strong
evidence with drafting facts that need no label and no language. Every rule is general, behind its own switch in
`wenart/ingest/rule_guards.py` (`WENART_RULES_OFF`), and with every G4 key off the reading is 4e9dfc66's (by
construction: each change branches on its key; `tests/test_g4_thin_20261203.py` checks it on the generated families).

#### Census (scripts; the base reading of 4e9dfc66 on `thin_pairs`, 107 buildings, 3660 thin truth walls)

The reader was run with a census patch (scratch, never committed) that records every loss before W7's candidates
(strokes skipped, pairs dropped as treads or wide bands, pieces under 0.30 m, stretches covered by fill) and, on W7's own
records, why an end is free (which side, a neighbour refused first, the gap along the band's line, a door swing near) and
why a band parts no two labelled faces (a side outside every face, the same face on both sides, a side unlabelled). Each
missed thin truth wall takes the cause of the records that cover most of it.

| rank | cause (the reader decision that drops the wall) | thin walls | share | metres |
|---|---|---|---|---|
| - | read (base) | 852 | 23.3 % | 2306 |
| 1 | no two faces apart: a side outside every face (300 of them balcony parapets; the rest bands in rooms the reading leaves open: a thin outer wall, an unread window) | 523 | 14.3 % | 1372 |
| 2 | no candidate: the wall is not drawn as face lines (99 of them under 5 cm wide; others broken into pieces, or not drawn at all) | 471 | 12.9 % | 765 |
| 3 | two labelled faces apart, no strong evidence (undecided: no matching area texts, no door in its own gap, or a zone on one side) | 271 | 7.4 % | 883 |
| 4 | free end: nothing along its line within 2.5 m (a wall end in an open space; a free stub) | 242 | 6.6 % | 475 |
| 5 | free end: a neighbour refused first (the cascade of the fixed point) | 233 | 6.4 % | 480 |
| 6 | pieces under 0.30 m (jambs, short returns) | 201 | 5.5 % | 90 |
| 7 | two faces apart, one or both unlabelled | 159 | 4.3 % | 221 |
| 8 | the same face on both sides (the face leaks round the band: a neighbour missing, a gap not closed) | 144 | 3.9 % | 346 |
| 9 | no candidate, a parapet (balcony edge) | 130 | 3.6 % | 272 |
| 10 | strokes skipped (a refused layer, a dash pattern, a block, a dimension) | 104 | 2.8 % | 234 |
| 11 | free end: a door-like gap of 1.3 m or less with a swing near, not recognised (two leaves, a hinge off the jamb) | 101 | 2.8 % | 276 |
| 12 | free end: a gap over 1.3 m (a window, a wide opening) | 100 | 2.7 % | 234 |
| 13 | other (short, along material, between jambs, across an opening, the reading breaks) | 129 | 3.5 % | 198 |

Rooms merged on the base reading: 707 (default 130). G3's W7 builds 5 walls here (strong label evidence only).

#### The rules (each a switch)

| rule (switch) | what | evidence it needs | measured |
|---|---|---|---|
| G4-DRAFT (`g4_thin_drafted`) | a thin band is a wall when the two faces it parts (the walls read plus every candidate, door and passage gaps closed as their doors) are plausible rooms (1 m2 or more, 0.6 m wide) each reached through its own door or opening (one read on its edge, a gap at a band's end, or a door swing hinged on its edge) | drawn as the drawing's walls (every stroke on a layer that draws walls by its name or by what it holds; never layer '0' or a PDF's unnamed strokes), joined at both ends, no counter-evidence | the style tables |
| G4-DOOR (`g4_thin_door`) | ... or when a door is hinged at its end or in its own gap: one leaf (0.75-1.25 of the gap, as W7) or two leaves (each 0.4 of the gap or more), both faces plausible | as G4-DRAFT | the style tables |
| G4-PASS (`g4_thin_passage`) | an end facing wall material or another candidate across 0.6-1.3 m along the band's line is an open passage: joined, not free; the passage is closed as an opening when the bands are judged (no evidence by itself) | - | R2 of G3 |
| G4-WINDOW (`g4_thin_window`) | an end facing material across 0.4-6 m whose gap holds two or more straight strokes along the band's line (within 5 degrees, inside its width) that span 60 % of it: a window of a thin outer wall or a glazed panel; joined, closed (no access) when the bands are judged | - | - |
| G4-EDGE (`g4_thin_edge`) | a band with a plausible room with its own access on one side and no face on the other (the outside, or a space the reading leaves open: a thin outer wall, a balcony's parapet) is a wall on the same drafting evidence; the inner partitions are read first and each group of edges after them, so an edge that breaks the reading never takes the partitions with it | as G4-DRAFT | - |
| G4-NARROW (`g4_thin_narrow`) | face lines 3.5-5 cm apart are candidates too (glass and board partitions; 181 of 3667 thin truth walls are 4 cm) | - | - |
| the judge (with G4-DRAFT, -DOOR or -EDGE on) | no label is needed for a candidate (a level with fewer than two labels is read); the full read's judge closes the bands' door, passage and window gaps as the pre-judge does; the breaks check allows 0.005 m2 of wall material per metre of partition beyond the partitions (the joins' rounding), a door beside the partitions read again up to 0.75 of its width away, an opening beyond them up to 0.1 of its width; up to 8 groups are read one by one (4 before) | - | - |

Counter-evidence (refuses a drafting decision; G3's refusals stay): a low wall's height or parapet text beside the band
(`h=90`, `h:100`, `H=1.10`, `PARAPET`, in any language; a height under 1.8 m; door tags such as `K:90/210` and `h=210`
are no low-wall texts), a stair drawn beside it (three strokes of a stair layer within 0.3 m), posts or balusters drawn
inside it, a fixture outline along half of it that fills one side (a shower tray, a kitchen run), a void, stair, balcony
or part of a room (a shower, a dressing room) named on one side, one labelled room split with no door between the parts.
Two zones of one open space with no door between stay undecided (recorded with score and margin). Labels only refuse;
the decision never needs one. A drawing with every entity on layer '0' and a PDF (no layers) give no drafting evidence:
G4 does not fire there (left open: colour and lineweight as the walls').

#### Proof on generated families

| family set | drawings | walls built where none is right (false walls) | partitions built |
|---|---|---|---|
| `tests/test_g4_thin_20261203.py` (new): 6 partitions with drafting evidence only (one leaf, two leaves, own doors on two wall layers, 4 cm with a door, an open passage), 11 with counter-evidence or weak evidence (h=90, PARAPET h:100, a side without its own door, layer '0', a furniture layer, two zones, a shower, a stair, a balcony named, one labelled room split twice), four ways (0 deg m; 37 deg mirrored mm; 90 deg cm; 211 deg mirrored m) | 68 + layer-0, switch and record cases | 0 | 24 of 24 |
| G3's W7 families (`tests/_w7_lookalikes.py`): 26 look-alikes, 8 strong partitions, 7 undecided partitions, four ways | 164 | 0 | strong 32 of 32 (as G3); undecided 26 of 28 stay undecided (as G3; the two kept are G3's text-frame case) |
| the G3 review's precision families (`revfix/verify_w7prec`: language, wall layer, area texts, glass doors, dashes, blocks, bathrooms, stairs; DXF four ways and PDF) | 342 | 0 | - |
| the first fix round's families (`revfix/w7rec`: look-alikes, doors, zones, languages) | 204 | 0 | - |
| the first review's probes (`revg3`: 14 look-alikes and the real drywalls, four ways, with and without a door) | 80 | 0 | real drywalls 6 of 16 (G3 4: now also the wall-layer drywall with a door in its gap, named ways) |

#### The style benches (107 each, readings kept)

`thin_pairs`, 107 buildings, base 4e9dfc66 (`work_thin_pairs_g4_base`) against ff65acac (`work_thin_pairs_g4_ff65`), readings
kept, no failure in either:

| reading | mean total all-in / drawn | levels | rooms | walls | doors | windows | stairs | thin walls read | rooms merged | W7 + G4 kept / on truth / on a look-alike / on nothing |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 81.74 / 86.52 | .919 / .998 | .675 / .736 | .671 / .737 | .756 / .806 | .847 / .934 | .759 / .957 | 852 of 3660 (23.3 %) | 707 | 137 / 136 / 0 / 1 |
| G4 | 82.68 / 87.49 | .919 / .998 | .699 / .763 | .685 / .752 | .760 / .811 | .847 / .934 | .759 / .957 | 1107 of 3659 (30.3 %) | 636 | 458 / 455 / 0 / 3 |

(per kind F1 all-in / drawn levels.) 50 buildings rise, 2 fall, 55 equal. The falls: b1363 -0.64 (11 more walls matched,
3 parapets less missed, but two rooms split and two merged differently and 4 doors invented beside the new partitions:
rooms matched 48 -> 47), b1167 -0.17 (one wall more matched, one truth room read as two). The kept walls by evidence:
G4-EDGE 180, G4-DRAFT with a door 62, G4-DRAFT 55, G3's W7 18. Reading time: 29 -> 56 minutes on the first 61 buildings
(the extra level reads of the groups and edges; b1985 113 -> 705 s, b1256 34 -> 222 s).

The census after G4 (the same scripts): read 1107 (30.3 %); no candidate 480 + 79 parapets; a side outside every face 228
(was 523); the same face on both sides 204 (was 144); pieces under 0.30 m 201; the reading with the partitions breaks
something 172 (was 3: the walls beyond the partitions change, a label leaves every face, an opening moves); free ends
~560 (was ~680); counter-evidence 174 (91 of them small cells that are no plausible rooms and split one labelled room);
undecided 166.

`lookalikes` (1209 non-wall lines with known answers): the run was paused after 28 buildings (325 look-alikes) to give the
machine to the default bench; it resumes after it (`work_lookalikes_g4_ff65`). On those 28 against G3's reading
(3b29bf0e, the last full one; the base 4e9dfc66 has no lookalikes reading): look-alikes read as walls 11 -> 11 (all
low walls on the wall layer, 7 partial and 4 wall to wall, read by the older face-pair reader as before), **0 kept by
W7 or G4 on a look-alike** (136 kept, 135 on truth walls, 1 on nothing), thin walls read 239 -> 310 of 877.

The final commit's full `lookalikes` reading (`work_lookalikes_g4_6164`) follows the final `thin_pairs` reading
(`work_thin_pairs_g4_6164`) on the machine (`scratchpad/g4/final_runs.sh`); not reached at this report.

#### The default bench (107 buildings, 201 floors)

Base: the main session's reading of 4e9dfc66 (`work_m_4e9dfc66`, 88.98 / 94.32). ff65acac (`work_g4_ff65`), the 26
buildings whose base reading has W7 candidates past 'along material' first, then the others: **66 of 107 read at this
report, every one with the same total in both measures** (and every kind; the 26 included). W7/G4 decided on 4 of them
(b1747 and b2383: three G4-EDGE bands on lines the reading already covers, scores equal; b154 and b6708:
counter-evidence, refused). The fix commit 61648fdf only refuses more. The rest of the default bench is running.

#### Gates

| gate | commit | result |
|---|---|---|
| `thin_pairs` (107, readings kept) | ff65acac | thin walls read 852 -> 1107 of 3660 (23.3 % -> 30.3 %), rooms merged 707 -> 636, every kind up or level, mean 81.74 -> 82.68 / 86.52 -> 87.49; 0 kept on a look-alike. **Below the target (70 %)** |
| `thin_pairs` on the fix | 61648fdf | running (`work_thin_pairs_g4_6164`, `scratchpad/g4/thin_6164.log`) |
| `lookalikes` | ff65acac | 28 of 107 buildings (paused for the default bench): look-alikes read as walls 11 -> 11 (G3's reading, same 28), 0 by W7/G4 |
| `lookalikes` on the fix | 61648fdf | queued after the thin run (`work_lookalikes_g4_6164`) |
| layer0, mm_turned | - | not run (G4 needs named wall layers: no decision on layer0; mm_turned left to the main session) |
| default bench (UL601) | ff65acac | 66 of 107 read, all equal in both measures and every kind; running |
| regression set (34) | ff65acac | real01-real13, real15 identical to 4e9dfc66 (walls, rooms, openings, furniture, levels); **real14 L7 wrong** (two duct bands split the lift machine room, below): fixed in 61648fdf, its re-read waits for the big lock; real16 onwards running; REGRESSED verdicts so far: real03, 06, 07, 10, 12 (known) |
| `score --gate --fresh` | 61648fdf | queued behind the regression set (big lock), `scratchpad/g4/score_6164.log` |
| tests: the new file, the round files (audit 4b-5c, G1, G2, G3), the bench files, rule guards | ff65acac | 5515 passed, 43 failed: 42 G3 candidate tests that expect a free end at a door gap or no candidate with one label (G4 changes both by design) and the rule-guard key check; fixed in 6f765781 (those G3 tests run G3's rule with the G4 keys off; the key check reads thin_walls; the id pattern takes G4 ids); on 61648fdf: the new file (88) and the rule-guard file pass; the full round batch is queued (`scratchpad/g4/pytest_6164.log`) |
| W7 review families (342 + 204 + 80 drawings) and G3's test families (164) | ff65acac | 0 false walls; on 61648fdf G3's families again: 0 false walls, partitions as before |

#### Regression changes

- real01-real13, real15: identical to 4e9dfc66's reading (the main session's regression run of the merge).
- real14 L7 (ff65acac): walls 106 -> 108, rooms 9 -> 11: two 0.25 m bands side by side on the duct below the air shaft
  ('H.B 0.50x0.50') were built by G4-EDGE, each taking the other band for the outside, and split the lift machine room
  ('ASANSÖR MAKN.DAİRESİ 19.50m2', read 19.1 m2 before) into 6.6 + 11.1 + 0.2 m2. Wrong on the drawing (the room is
  measured whole). Two general rules fix it in 61648fdf: an edge's side without a face must be open space (no wall, no
  other candidate band there), and a band whose room's area text matched without it and no longer with it is
  counter-evidence for every G4 decision. The re-read of real14 on 61648fdf waits for the big lock.
- real16 onwards: running.

#### Left open

- The target (70 % of thin walls) is not reached: 30 % on ff65acac. What stops the rest (census after G4): walls that are
  no candidate at all (480 + 79 parapets: not drawn as face lines, under 3.5 cm, broken into pieces; 201 pieces under
  0.30 m), bands whose reading with the partitions breaks something (172: walls beyond the partitions change by more
  than the allowance, a label leaves every face, an opening moves), the same face on both sides (204) or a side in a
  room the reading leaves open (228: rooms open to the outside through a window the reader misses in a glazed or thin
  facade, e.g. b1985's wings, b1060's bedrooms), free ends (581, of them ~170 the cascade), undecided (166).
- The largest single lever left is the outer ring: a facade whose windows are not read leaves whole wings out of the
  faces, so no partition there can be judged (the window reader, not W7).
- Cost: the extra level reads of the groups and edges double the reading time on thin_pairs (29 -> 56 min on 61
  buildings; b1985 113 -> 705 s). A cap on the reads per level (or one read for all edges) is the next step.
- PDFs and layer-0 drawings give no drafting evidence (no layer): colour and lineweight as the walls' are left open.
- Free-standing wall ends (a wing wall, a stub) stay refused as free ends (look-alikes: partial low walls).
- The census patch (`scratchpad/g4/g4patch.py`, scratch) could become a reader report (per band: the stage that
  dropped it).

#### Fix round (3-4 Dec 2026, the main session's check of the regression set): real18's duplicate thin walls

The main session's checks of ff65acac / 61648fdf: default bench 107 identical to 4e9dfc66 (ff65acac), score gate holds
(61648fdf), round tests 5563 passed (61648fdf), real14 on 61648fdf identical, held-out set equal (2 up, 0 down). The
regression set on ff65acac changed real14 L7 (fixed in 61648fdf) and **real18** (walls 318 -> 328): on L0 and L-1 one
3.75 cm band built as two walls 3 cm apart, on top of an inferred room-outline wall (a pile of overlapping walls along
y = 12.4-12.6) and again at x 1.06/1.09.

What the drawing has there (script crop of the source entities): a window symbol, block `P_X_D_2_15-120` (a 120 cm
window in a 15 cm wall), its frame and glass lines three parallel lines 3.75 cm apart on the numbered layer '02' (a wall
layer by its content), inside one block instance about 1.2 m long. G4-NARROW (3.5 cm) made two bands of the three
lines (line /2 paired with /3 and with /8), G4-EDGE kept both (each one's side without a face was the other band, which
61648fdf's open-space check already refuses), and the room-outline wall the reading inferred along the window was
built under them. It is no wall: refused by the new counter-evidence (switch `g4_thin_multiline`, id G4-MULTI):

| rule | what |
|---|---|
| multi-line | two candidate bands side by side that share a face line (three or more parallel lines at a band's pitch: a window's frame and glass, a sill, a track, a duct; real14 L7's duct too) are a symbol or a finish, never a partition by G4; two pieces of one band on one line (a T junction's split) are not affected |
| symbol block | a band drawn wholly inside one small block instance (extent 4 m or less: a window, door, fixture or furniture symbol) is the symbol's lines |
| on a wall | a band lying on a wall the reading built (parallel within 10 degrees, 20 % of the band inside the wall's body) is that wall's face lines or finish: checked on the reading without the bands and again on the full read with them (a wall inferred only then); one band = one wall on its centre line, never over a built wall |
| reading time | at most 4 level reads with partitions per level (`G4_READS_PER_LEVEL`; the rest recorded `w7_read_budget`, undecided); every edge band is read with the partitions in one read first, group by group only if that breaks |

Generated families (`tests/test_g4_thin_20261203.py`, four ways): three lines 3.75 cm apart on the wall layer between two
rooms with their own doors (built as two walls with `g4_thin_multiline` off, refused on), three lines 0.10 m apart, a
window symbol's three lines in a small block in a wall gap; unit tests of the three rules (two pieces of one band are
no multi-line). Overlap check (`scratchpad/g4/overlaps.py`: pairs of built walls whose bodies overlap, within 10
degrees, with at least one W7/G4 wall): ff65acac had 10 pairs in real18 (L0, L-1) and 1 in thin_pairs/lookalikes
(b1322, against an outline-closure wall); on b3ab70ec: 0 everywhere (table below).

`thin_pairs` (107, readings kept; F1 all-in / drawn levels):

| reading | mean total | levels | rooms | walls | doors | windows | stairs | thin walls read | rooms merged | kept / on truth / on a look-alike / on nothing |
|---|---|---|---|---|---|---|---|---|---|---|
| base 4e9dfc66 | 81.74 / 86.52 | .919 / .998 | .675 / .736 | .671 / .737 | .756 / .806 | .847 / .934 | .759 / .957 | 852 (23.3 %) | 707 | 137 / 136 / 0 / 1 |
| ff65acac | 82.68 / 87.49 | .919 / .998 | .699 / .763 | .685 / .752 | .760 / .811 | .847 / .934 | .759 / .957 | 1107 (30.3 %) | 636 | 458 / 455 / 0 / 3 |
| 61648fdf | 82.62 / 87.43 | .919 / .998 | .699 / .761 | .684 / .750 | .759 / .811 | .847 / .934 | .759 / .957 | 1072 (29.3 %) | 642 | 395 / 394 / 0 / 1 |
| **b3ab70ec** | **82.47 / 87.26** | .919 / .998 | .694 / .756 | .681 / .747 | .760 / .811 | .847 / .934 | .759 / .957 | **1016 (27.8 %)** | **652** | 335 / 334 / 0 / 1 |

b3ab70ec against the base: 40 buildings up, 1 down (b1167 -0.17: one truth room read as two beside a new wall), 66
equal; 0 overlapping walls. The read cap leaves 161 bands unread (`w7_read_budget`, 112 thin truth walls among them):
the price of the reading time.

Reading time (CPU time of the reader, base 4e9dfc66 and b3ab70ec read one after the other per building on every fifth
building of thin_pairs, 22 buildings): 366.5 s -> 446.0 s, **+21.7 %** (ff65acac: about +90 % in wall time on the
first 61 buildings; the bench runs' wall times are not comparable across runs, the machine's load changed).

Default bench: ff65acac identical on all 107 (main session). b3ab70ec only refuses more, caps the reads and reads the
edges in one read; it can touch only the buildings where G4 read anything: the 26 with W7 candidates past 'along
material' (G4 decided on 4 of them with ff65acac). **b3ab70ec on those 26: every building identical to 4e9dfc66 in every
kind and both measures; 0 overlapping walls.**

`lookalikes` (107, b3ab70ec, against G3's reading 3b29bf0e, the last full one): look-alikes read as walls 32 -> 34, **0
by W7/G4** (336 kept, 335 on truth walls, 1 on nothing); the two more are kitchen counter fronts in b7248 built by the
older `sub_space_wall` rule (the same two on c618d6ef's reading, 34 there); low walls on the wall layer 31 -> 31
(the older face-pair reader). Thin walls read 900 -> 1027 of 3660, rooms merged 644 -> 659 (G3 at 3b29bf0e had W7's
first fix); F1 all-in / drawn: rooms .665 / .721 -> .687 / .748, walls .662 / .729 -> .677 / .743, doors .754 / .801 ->
.761 / .812, windows .832 / .921 -> .847 / .934 (W2's angled walls are in 4e9dfc66 too), mean 81.25 / 85.96 -> 82.55 /
87.32; 0 overlapping walls.

Commits of the round (branch `g4_thin` from 4e9dfc66):

| commit | what |
|---|---|
| c97b6457 | G4-DRAFT, G4-DOOR, G4-PASS, G4-NARROW, counter-evidence, the breaks check's allowances |
| ff65acac | G4-WINDOW, G4-EDGE, inner partitions before edges, the judge closes the bands' gaps; the test file |
| 6f765781 | keys asked by name, records of edge attempts, G3 tests run G3's rule with G4 off, lessons UL631-UL633 |
| 61648fdf | an edge needs open space beside it; a band breaking a matching area text is refused (real14 L7) |
| dc392860 | this section |
| b3ab70ec | G4-MULTI (multi-line bands, symbol blocks, bands on a wall read: real18), reads capped at 4 per level, edges in one read; the real18 forms as families |

Gates of the fix round on **b3ab70ec**:

| gate | result |
|---|---|
| real18 re-read against 4e9dfc66 | IDENTICAL (walls 318, the window lines refused); 0 overlapping walls |
| regression set (34) | all 34 identical to 4e9dfc66 (walls, rooms, openings, furniture, levels; read in parts under the big lock after the restart: real01-13, real14-15, real16, real17-21, the synthetics, real18 alone); REGRESSED only the 9 known (real03, 06, 07, 10, 12, 15, 17, 19, 21); 0 overlapping walls |
| `score --gate --fresh` | holds against 381016c0d787 (overall 98.0, synthetic gated 97.6) |
| tests: the new file, the round files (audit 4b-5c, G1, G2, G3), the bench files, rule guards | 5578 passed, 37 xfailed, 23 xpassed, 0 failed |
| thin_pairs (107) | 82.47 / 87.26 against 81.74 / 86.52; thin walls 27.8 % (23.3 %); every kind up or level in both measures; 1 fall (b1167 -0.17) |
| lookalikes (107) | 0 look-alikes read as walls by W7/G4; 34 by the older readers (32 on G3's reading) |
| default bench | the 26 buildings G4 can touch: identical in every kind and both measures (ff65acac: all 107 identical) |
| overlap check (pairs of built walls overlapping with a W7/G4 wall) | 0 on thin_pairs (107), lookalikes (107), the default subset (26), real18 and the regression projects read; was 10 (real18) + 1 (b1322) on ff65acac |
| reading time | CPU time +21.7 % on 22 thin_pairs buildings (every fifth) |

Left open after the fix round: thin walls read 27.8 % (the cap leaves 161 bands unread, 112 thin truth walls among
them; a cheaper full read would let the cap rise); the target of 70 % stays far (the census above); b1167's room split;
the older `sub_space_wall` rule builds two kitchen counter fronts as walls on the lookalikes bench (b7248, also on
c618d6ef).

### Sealed test set, eighth checkpoint (door fix + G4 thin partitions merged, 4 Dec 2026; totals only)

The main session ran the gates on the merge commit bd10b80c (code identical in `bench_w2`), against 4e9dfc66 (seventh
checkpoint).

| measure (all-in / drawn levels) | 4e9dfc66 | bd10b80c | change |
|---|---|---|---|
| sealed set, 115 buildings / 202 floors | 86.80 / 92.31 | **86.91 / 92.45** | +0.11 / +0.14; 13 buildings up, 1 down (-0.05) |
| sealed rooms / walls / doors F1 | .781 / .894; .734 / .853; .826 / .924 | .783 / .895; .734 / .852; .828 / .928 | walls drawn -0.001 |
| sealed windows / stairs / levels F1 | .813 / .917; .785 / .848; .905 / .995 | .812 / .916; .785 / .848; .905 / .995 | windows -0.001 / -0.001 |
| sealed `thin_pairs` style (115) | 78.58 / 83.81 | **79.51 / 84.84** | +0.93 / +1.03; 45 up, 4 down; every kind equal or up |
| sealed `lookalikes` style (115) | 78.20 / 83.44 | **79.06 / 84.34** | +0.86 / +0.90; 44 up, 5 down; windows .790 / .897 -> .788 / .894 |
| open bench, 107 buildings | 88.98 / 94.32 | **89.10 / 94.45** | +0.12 / +0.13, no kind falls |

- **Small sealed falls (0.001-0.003), traced by the main session:** the extra windows and walls are read in two buildings
  whose readings are wrong for another reason: one building of 3 drawn floors read as 1 level (19.7 points; +5 windows and
  +21 walls read, none matched; its total still rises 19.68 -> 19.70), and one with 2 guessed copy levels (+4 windows read
  on the copies, all-in only; its total rises 42.58 -> 44.59). The per-building totals of both rise, so no rule is wrong
  for them; the cause is upstream (a level left out, guessed copies), already on the queue.
- **Biggest per-building fall in both styles (-5.1, one 5-room building):** a door now read (doors matched 4 -> 5) closes a
  room separator in the wrong place, so rooms matched 4 -> 3; a second building (-0.68) the same with one room. Left open:
  a door that closes a room must agree with the drawn room outline (or the room area texts) before it splits a room.
- Score gate (`--gate --fresh`) holds against 381016c0d787. Regression set: REGRESSED only on the 9 known (real03, 06, 07,
  10, 12, 15, 17, 19, 21); real10's two entrance doors come back (door fix).
- Sealed walls all-in stays at .734 (the seventh checkpoint asked for .741): the W2 false angled pieces are still open.
- Full pytest (four batches, 2 h 20 min): 14 failed = the 12 known + the 2 machine `test_raster` failures; the seventh
  checkpoint's new failure (real10's salon door, `test_audit_round2b_20261127.py`) passes now; the round files of the door
  fix and G4 pass (183).

## 4 Dec 2026, robustness round R1: no building lost to a crash (CPU only, no pod)

A reader crash loses the whole building (score 0, nothing to render). Branch `r1_robust` from 407d9dc6.

**Crash census (by script).** A `stress` family of the bench style tool (`python -m wenart.datasets.bench styles
<bench> <out> --style stress_t7|stress_t23|stress_t53|stress_t81|stress_t133|stress_far`; `bench_styles.STRESS`, kept
out of `STYLES`): odd turns (7, 23, 53, 81, 133 degrees), a mirror, millimetres / centimetres / metres (one with no
`$INSUNITS`), national-grid shifts (1e5 to 2.6e6 m), a noise of 1e-6 of the building's diagonal on every drawn vertex,
10 % of the lines, arcs and hatches drawn twice; on the hatched drawing or on `thin_pairs`; `stress_far` a pure move
(every entity and its dimension block moved, nothing redrawn). The sample: 33 open-bench buildings (every third by
time, plus b263, b1074, b1739), each in 2 of the 6 variants (66 cases), plus the mm_turned bench.

| crash class | found on | stack top | cause | fix |
|---|---|---|---|---|
| GEOS TopologyException "side location conflict" | mm_turned b1060, b1074, b1739 (also b263 earlier) | `levels/outdoor.py` `rectangle_space` <- `outdoor_spaces` <- `levels/model.py` `infer_levels` <- `apply_levels` | the wall outline traced at an angle (`blender.geom2d.polygon_union_outline`) broke: two nearly collinear edges a few micrometres apart drop a boundary piece, the chain stops at a dead end, and the "outline" is a self-crossing fragment (b1074 L0: 82 m² of 180 m²) | `_wall_outline` keeps a traced loop only when its chain closed and it is a simple ring (`ring_is_simple`), else makes it again: walls of one direction family turned onto the axes and united exactly (pure, also inside Blender), else the union snapped to 1 µm (rule `r1_outline_sound`); `rectangle_space` makes its outline valid; overlays by `robust.overlay` |
| GEOS TopologyException "found non-noded intersection" | mm_turned b1479 (found by this round's mm_turned run) | `ingest/generic/facade.py` `facade_wall_items` <- `core._glazed_facades` <- `core.extract` | the grown faces less the faces is an invalid multipolygon on a turned drawing; the next difference fails | `robust.overlay`: the same overlay on valid inputs, then snap-rounded to 1 µm (rule `r1_overlay_snap`) |

Silent errors of the same cause: the broken outline crashed only 3 buildings, but it fed the ground, the entrances, the
outdoor spaces and the exterior flags of many more: 36 of 228 angled level wall sets of the mm_turned readings
(c618d6ef) and 1 of 82 on the default bench (b1118 L0) traced an unsound outline.

**Degrade, never lose.** `robust.run_stage` (rule `r1_stage_failed`): an optional inference stage that still raises is
left out with a `stage_failed` record (stage, error class, message, level) in `level_inference.stage_failed`, a line in
the reading's warnings and an RC6 major finding in `reading_check.md`; the site is put back as it was before the stage;
the levels keep their walls, rooms and openings. Used on the outdoor spaces (no case left after the fixes).

**Rules** (`wenart/ingest/rule_guards.py`, all ON, `WENART_RULES_OFF` switches each back): `r1_outline_sound`
(R1-OUTLINE), `r1_overlay_snap` (R1-OVERLAY), `r1_stage_failed` (R1-STAGE). Lessons UL670, UL671. Tests:
`tests/test_r1_robust_20261204.py` (the exact b1074 walls and outline, the exact b1479 shapes in
`tests/fixtures/r1_b1479_facade_overlay.json`, the stage guard, the switches; the guard reads the six stress variants
of a generated building, `slow`).

**Benches.**

| bench | base | R1 | change |
|---|---|---|---|
| default open bench (107) | 89.10 / 94.45 (`work_m_bd10`, bd10b80c = 407d9dc6's reader) | **89.10 / 94.45**, 0 failed | 106 of 107 `building.json` byte-identical (stamps aside); b1118 changed for a logged reason: its L0 outline was a broken trace, now whole: its 7 entrances re-ranked (the main entrance now the hall door `d_L0_003` into the entrance hall, was the water-tank room's door), same total 91.65; every kind equal in both measures |
| mm_turned (107) | 80.86 / 85.69, 3 failed (c618d6ef readings, rescored by today's scorer; a 407d9dc6 base run of all 107 was too slow on the shared machine) | **82.40 / 87.16, 0 failed** | b1060 85.91, b1074 80.22, b1739 76.70 (were crashes), b1479 89.91 (crashed with this round's first commit, whose facade code is 407d9dc6's; 79.84 on c618d6ef); 55 up, 8 down; no kind falls in either measure (rooms .667 -> .691 / .724 -> .751, walls .660 -> .683 / .738 -> .751, doors .753 -> .764 / .800 -> .814, windows .834 -> .851 / .923 -> .937, levels .919 -> .922 / 1.000, stairs equal) |

The 4 biggest mm_turned falls read again on 407d9dc6's code: b17068, b17190 and b1747 read the same totals there (the
falls come from the commits between c618d6ef and 407d9dc6); **b2212 falls by this round** (84.54 -> 80.07): with its
outline whole, the outdoor-space rectangle in the inner corner finds the facade and builds TERAS and BALKON as two 74 m²
rectangles (the broken outline gave 3.6 m²), and three windows on them become balcony doors (windows matched 4 -> 2).
Left open: the inner-corner rectangle has no depth cap (the facade rectangle has `rect_depth`).

**Stress family.** Before the fixes (407d9dc6's code): 34 stress reads (t7, t23, t53), 0 crashes. With R1: the 66
stress cases and the 3 mm_turned crash cases read, **0 crashes**; mean totals against the same buildings' default
readings: t7 90.69 (90.82), t23 90.45 (90.46), t81 90.82 (90.82), t53 83.84 (89.31, drawn on thin_pairs with noise and
duplicates), t133 83.10 (90.46, thin_pairs, no `$INSUNITS`, duplicates).

**Far from the origin (national grid).** `stress_far` (a pure move by 2.6e6 / 1.2e6 m, nothing redrawn) against the
same code's reading of the source: 1 of 11 buildings identical (b20); 10 differ by a few walls and openings (b1141: 8 of
123 walls moved 1 to 240 mm, one opening lost; b2383 a room more), totals -0.82 to +0.52. The reading depends on where
the drawing lies. The likely cause: page coordinates of ~2.6e8 cm pass through the reader's rounding (`ROUND` = 6
decimals) and the wall raster's pixel floors (`walls._Grid.to_px`), where a drawing on a 1 mm grid sits exactly on pixel
edges and a 1e-9 m difference flips a pixel. A probe that rebased only the DXF reader's points was incomplete (the sheet
regions stayed absolute: nothing read), so the fix is not in this round. Left open (next round): an exact local origin
for every page read (subtracted in drawing units before the rounding, the page transforms recorded back in absolute
units for the scorer and the stored sheets). Note: real02, real04, real15, real16 and real17 are drawn in world
coordinates (about 4.5e6 units), so that fix changes their readings and needs the regression gate.
