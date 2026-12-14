"""The stage table of a full project run (docs/milestone6.md §2.2, docs/milestone7.md §9.1) and the A/B stages.

What: per stage its number, the GPU holder it needs (``cpu``, ``vlm``,
``blender``, ``gate``, ``diffusion``), its reuse rule, the status a failed
command gives (``failed`` stops the project, ``warning`` lets it go on), the
code files whose hash goes into the fingerprint, the outputs (relative to
the project's out folder) and the exact command lines of the existing CLIs.

Why: the command lines are written once, here; the scheduler only decides
when to run them, and the CPU tests compare them with golden lists.

How: the builders are pure functions of ``Tools`` (interpreters, assets
folder, render samples, profile) and a ``ProjectRef``; every path is passed
as ``views.repo_path_text`` (repo-relative inside the repo, else absolute),
because every CLI runs with cwd = repo root (§1.1). Reuse rules:

- ``fingerprint``: skipped (``reused``) when ``state.reusable`` holds;
- ``photos``: skipped when ``style_photos/passes.json`` already holds a valid
  answer of both check.yaml model ids for every current photo (§2.2 row 2);
- ``always``: deterministic and cheap, always run;
- ``own``: always invoked, the CLI reuses its own work (build ``--reuse``,
  render ``render_key``, polish ``attempt_key``, check answers by call key,
  recognize answers by key and input hash, detect by detection key).

Milestone 7 (§9.1): ``recognize`` (the two VLM passes over the pipeline's
recognition questions, GLM in phase 2 and Qwen in phase 3, seeded from the
committed ``results/recognition/<p>/``), ``pipeline_final`` (the pipeline
again with ``--answers``; ``--no-ai`` when an answer is missing, so it never
exits 4; an exit 4 with complete answers, i.e. new second-round questions,
runs it once more with ``--no-ai`` and is a ``warning``) and ``detect``
(OWLv2 on the Cycles and the polished images, phase 6). The A/B uses the
realism v2 commands (``realism2-*``, M7 §8.2): the control sets from the
control project's M6 ``ab/`` renders (rendered again only when they are
missing), ``look_alt`` from the main renders of the A/B projects, rendered
with ``--alt-look None`` (``ALT_LOOK``).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Sequence

from wenart.run.projects import PRIVATE_ROOT, ProjectRef

M5_LOOK_COMMIT = "a2adcef58ede7e4f9e92dd6a847e1e4692075131"
CATALOG = "wenart/furniture/catalog.json"
# The Objaverse library (docs/milestone7.md §6.6, §7): merged by catalog.load() after catalog.json; committed
# between the prep pod and the full runs (absent until then: a missing input hashes to None).
CATALOG_OBJAVERSE = "wenart/furniture/catalog_objaverse.json"
# Milestone 8 (docs/milestone8.md §2): the one library catalogue of every source; catalog.load() merges it instead of
# catalog_objaverse.json when it is committed (both are fit and refit inputs; FIT_CODE's catalog*.json covers both).
CATALOG_LIBRARY = "wenart/furniture/catalog_library.json"
CHECK_YAML = "wenart/vision_check/check.yaml"
RECOGNITION_DIR = "recognition"            # <out>/recognition: requests.json, answers_<slug>.json, crops/
# Milestone 10 (§1.6b row 9): an alternative's sub-output outputs/<p>/variants/<variant id>/ (a project output's
# layout; the downstream CLIs run on it with --project-out).
VARIANTS_DIR = "variants"
BASE_VARIANT = "base"
SHEETS_DIR = "sheets"                      # <out>/sheets: the sheet_region questions in the same format (M10 §1.6a)
QUESTION_DIRS = (SHEETS_DIR, RECOGNITION_DIR)   # every folder of AI questions the recognition sessions answer
EXIT_QUESTIONS = 4                         # wenart.ingest.pipeline: questions written, answers missing (§1.4)
# pipeline_final exited 4 although its answers were complete (the answers opened new questions, e.g. a raster
# page's second-round symbol questions): it runs once more with --no-ai and the stage is a warning, never failed.
SECOND_ROUND_NOTE = "second-round questions left unanswered (no-ai)"
RECOGNITION_SEEDS = "results/recognition"  # committed answers of earlier runs (--seed-answers <seeds>/<p>/)
STYLE_TEST_PHOTO = "tests/fixtures/style_photo_synthetic-03_salon.jpg"
RENDER_RES = "1920x1080"
SMOKE_RES = "480x270"
SMOKE_SAMPLES = 16
SMOKE_CONTROL_VIEWS = 2          # control renders of the controls stage in the smoke profile
SMOKE_AB_CAMERAS = 2             # A/B cameras in the smoke profile (§2.5: "AB on synthetic-01 (2 cameras)")
PREVIEW_SAMPLES = 32
SMOKE_PREVIEW_SAMPLES = 4        # the builds' top-down previews on the CPU (§2.5; 32 samples took 55 of 66 s)
ALT_LOOK = "None"                # M7 §6.1: the default look is AgX - Punchy, the A/B alternative is look None
PREVIEW_QUALITY = 85             # the committed M5 previews (§5 row 11)
CONTROL_VIEWS = 8                # §6.2
LOOK_ALT = "look_alt"
REALISM_SETS_FLAG = "--sets"     # realism2 CLI: the pair sets to ask
REALISM2_CALLS_PER_PAIR = 8      # 4 aspects x 2 orders (M7 §8.2)
NULL_IDENTICAL = "null_identical"   # asked with one call at a time (check.yaml realism2.null_identical_workers)
CHECK_KINDS = "cycles,polished,controls"   # M7 §8.1: the insertion controls are asked in every full run
CUDA_ALLOC = {"PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"}
# §6.2 control renders: set -> (own scene folder under ab/ or None for ab/scene, extra render flags).
CONTROL_RENDERS = {
    "ctl_flat": ("ctl_flat", []),
    "ctl_proxy": ("ctl_proxy", []),
    "ctl_direct": (None, ["--max-bounces", "0"]),
    "ctl_lowspp": (None, ["--no-denoise"]),
    "nuisance_ev": (None, ["--ev-offset", "0.3"]),
}
CONTROL_BUILD_FLAGS = {"ctl_flat": "--no-textures", "ctl_proxy": "--proxies"}
LOWSPP_SAMPLES = 4

# Code lists (§1.2): the files whose hash goes into a stage's fingerprint. For a stage that is reused by its
# fingerprint (and the gate calibration) the list covers the whole wenart import closure of the stage's CLI,
# function-level imports included (tests/test_run_stages.py computes it with ast), plus the data files it
# reads; the package __init__.py files of every listed module count too (state.code_hash).
# Milestone 10: build --brief reads the brief (wenart/brief.py, defaults.yaml) and the exterior looks
# (wenart/style/**); the site and roof use wenart/geometry.py.
BLENDER_CODE = ("wenart/blender/**", "wenart/canonical.py", "wenart/views.py", "wenart/brief.py",
                "wenart/defaults.yaml", "wenart/style/**", "wenart/geometry.py", "wenart/__init__.py", "wenart/drawn.py",
                "wenart/schema/contracts.py",
                "wenart/textfold.py", "wenart/ingest/rule_guards.py",    # 8 Dec 2026 (F1): wenart/blender/complete reads both
                "wenart/reading_check/structure.py")                     # ... and landings.py reads the reading check's rule 1
# Milestone 12 (track L): the level inference (wenart.levels.model) runs in the pipeline and reaches the site,
# shell and geometry helpers of wenart.blender (function-level imports), and through them the catalogue and the
# size table: every stage whose closure reaches wenart.levels lists all of it.
LEVELS_CODE = ("wenart/levels/**", "wenart/blender/**", "wenart/canonical.py", "wenart/views.py", "wenart/style/**",
               "wenart/furniture/catalog.py", "wenart/furniture/sizes.py", CATALOG, "wenart/furniture/catalog*.json",
               "wenart/furniture/model_title.py",     # 28 Oct 2026: catalog.usable reads the model rules
               "results/library/user_rejected.json",  # 29 Oct 2026: ... and the models the user rejected
               "wenart/furniture/user_ranks.py", "results/library/user_ranks.json",   # 31 Oct 2026: ... ranked (UL217)
               "wenart/furniture/photo_cards.py", "results/library/photo_cards.json",  # 1 Nov 2026 (UL237)
               "wenart/furniture/decor.py",           # 30 Oct 2026: the build modules reach the decor's type lists
               "wenart/furniture/mugs.py",            # ... and the decor its mugs (UL213)
               "wenart/furniture/room_schemes.py",    # 31 Oct 2026: feature_walls reads its PANEL_FEATURES
               "wenart/furniture/small_items.py",     # 31 Oct 2026 (UL228): the build reads the small items' picks
               "wenart/drawn.py",                     # 7 Dec 2026 (round D1): keep_drawn, used by every stage that edits a piece
               "wenart/schema/contracts.py")          # 7 Dec 2026 (round P2): building.save checks the record contracts
# Milestone 12 (track G): the groups (groups.yaml), the group checks, the room program and the solver; plausibility
# runs the group checks, so every stage that scores a room reaches them.
# Integration of the fix round after P4b (17 Oct 2026): program.duplicate_anchor reads edit_ops.family_host_of (a
# corner sofa's seat segment drawn as a sofa), and edit_ops reaches the fit, the layout, the completion and the
# assets (function-level imports): every stage that reaches the program lists them.
GROUPS_CODE = ("wenart/furniture/groups.py", "wenart/furniture/groups.yaml", "wenart/furniture/group_checks.py",
               "wenart/furniture/program.py", "wenart/furniture/solver.py",
               "wenart/furniture/edit_ops.py", "wenart/furniture/fit.py", "wenart/furniture/layout.py",
               "wenart/furniture/complete.py", "wenart/furniture/locked.py", "wenart/furniture/prompts.py",
               "wenart/assets/**", "wenart/furniture/taste.py",    # 25 Oct 2026: fit.py's room set
               "wenart/furniture/names.py",     # 26 Oct 2026: the furniture name texts (infer, the reading)
               "wenart/furniture/handover.py",  # 29 Oct 2026: the solver hands a re-placed piece's decor over
               # 29 Oct 2026: the TV (media_wall), the fuller rooms (room_fill, its density in the program) and their
               # review (room_use, M21)
               "wenart/furniture/media_wall.py", "wenart/furniture/room_fill.py", "wenart/furniture/room_use.py",
               # 29 Oct 2026 (UL114, UL123, UL124): the bathroom's looks (layout) and accessories (decor)
               "wenart/furniture/bath_details.py")
# catalog*.json: catalog.json and, once committed, catalog_objaverse.json (catalog.load merges it).
FIT_CODE = ("wenart/furniture/fit.py", "wenart/furniture/fixture_seat.py", "wenart/furniture/fixture_use.py", "wenart/furniture/catalog.py", CATALOG, "wenart/furniture/catalog*.json",
            "wenart/furniture/model_title.py",       # 28 Oct 2026: catalog.usable reads the model rules
            "results/library/user_rejected.json",    # 29 Oct 2026: ... and the models the user rejected (UL94)
            "wenart/furniture/user_ranks.py", "results/library/user_ranks.json",   # 31 Oct 2026: ... ranked (UL217)
            "wenart/furniture/photo_cards.py", "results/library/photo_cards.json",  # 1 Nov 2026 (UL237)
            "wenart/furniture/small_items.py",       # 31 Oct 2026 (UL228): library first for the small items
            "wenart/blender/parametric.py", "wenart/blender/proxies.py", "wenart/blender/geom2d.py",
            "wenart/blender/detail_parts.py",        # 29 Oct 2026: the reference details' parts (parametric)
            "wenart/blender/salon_parts.py",         # 30 Oct 2026 (UL153): detail_parts -> the P16 forms and parts
            # 30 Oct 2026: detail_parts / parametric / bath_parts -> the books (UL154), the holdall (UL160), the desk's
            # stationery (UL164), the bathroom's objects (UL166)
            "wenart/blender/book_parts.py", "wenart/blender/holdall.py", "wenart/blender/desk_parts.py",
            "wenart/blender/small_parts.py",      # 30 Oct 2026 (UL183, UL184, UL186): the small objects
            "wenart/blender/print_labels.py",     # 30 Oct 2026 (UL199): printed titles and labels
            "assets/print/print_atlas.png",       # ... and their atlas
            "wenart/blender/bath_objects.py",
            "wenart/blender/shower_parts.py",     # 1 Nov 2026 (UL243): bath_parts -> the shower's fittings
            "wenart/blender/common.py", "wenart/assets/**", "wenart/style/**", "wenart/building.py", "wenart/textfold.py", "wenart/units.py",
            "wenart/geometry.py", "wenart/schema/**",
            # Milestone 10 (track F): the looks of the design fallback and the refit's locked check.
            "wenart/blender/looks.py", "wenart/furniture/locked.py", "wenart/furniture/placer.py", "wenart/furniture/doorway.py",
            "wenart/furniture/schemas.py", "wenart/synthetic/**",
            # Milestone 12 (track S, D23): fit and refit read the real sizes from one table.
            "wenart/furniture/sizes.py", "wenart/recognition/size_table.yaml",
            # Milestone 12 (track G): the fit reads the groups (built pieces, group tags); groups reach the group
            # checks, plausibility, the inference and through it the ingest, the sheets and the levels.
            "wenart/furniture/infer.py", "wenart/furniture/plausibility.py", "wenart/ingest/**", "wenart/reading_agent/**", "results/reading_agent/**", "wenart/sheets/**",
            "wenart/recognition/**", "wenart/brief.py", "wenart/defaults.yaml",
            "wenart/furniture/taste.py", "wenart/blender/outdoor.py",
            # 28 Oct 2026: the fit plans the kitchen runs, their hoods and the wall runs with the module builders
            "wenart/blender/modules.py") + GROUPS_CODE + LEVELS_CODE   # 25 Oct 2026
# The pipeline (and pipeline_final): the vector, DXF/DWG and generic cores, the recognition questions and answers
# (crops, size table, the two-pass rule, check.yaml's model ids and slugs) and the room-type table.
PIPELINE_CODE = ("wenart/ingest/**", "wenart/reading_agent/**", "results/reading_agent/**", "wenart/sheets/**", "wenart/synthetic/**", "wenart/building.py", "wenart/textfold.py", "wenart/units.py",
                 "wenart/furniture/fixture_seat.py", "wenart/furniture/fixture_use.py",            # 27 Oct 2026: the reading seats a drawn fixture
                 "wenart/geometry.py", "wenart/schema/**", "wenart/recognition/**", "wenart/furniture/__init__.py",
                 "wenart/furniture/schemas.py", "wenart/brief.py", "wenart/defaults.yaml", CHECK_YAML,
                 # Milestone 11 (track B): the pipeline infers untyped pieces (infer.py) with the placer and the
                 # plausibility rules.
                 "wenart/furniture/infer.py", "wenart/furniture/placer.py", "wenart/furniture/doorway.py", "wenart/furniture/plausibility.py") \
    + LEVELS_CODE + GROUPS_CODE
# Milestone 10 (docs/milestone10.md §3.1): the sheet analysis reads the documents and the brief (failed_levels).
SHEETS_CODE = PIPELINE_CODE
# wenart/furniture/decor.py: its DECOR_TYPES are the vision check's decor categories (Milestone 8: rug, wall_art).
VISION_CODE = ("wenart/vision_check/**", "wenart/views.py", "wenart/recognition/vlm_client.py",
               "wenart/gate/detect.py", "wenart/furniture/decor.py")
# gate calibrate (polish venv) + validate: the gate package (thresholds.yaml, models.yaml, validation.yaml
# included) and what it imports for the views, the expected objects and the scene geometry.
GATE_CODE = ("wenart/gate/**", "wenart/drawn.py", "wenart/schema/contracts.py", "wenart/vision_check/expected.py", "wenart/views.py", "wenart/canonical.py",
             "wenart/building.py", "wenart/textfold.py", "wenart/units.py",   # 27 Oct 2026: wenart.levels.outdoor (architect cover_space)
             "wenart/blender/door_spacing.py", "wenart/furniture/fixture_seat.py", "wenart/furniture/fixture_use.py",   # 27 Oct 2026: M12, the seat rule
             # 29 Oct 2026 (UL116-UL127): the doors' states and the see-through wardrobes (camsearch, looks, openings);
             # the dressing words of groups.yaml are read as data
             "wenart/blender/door_states.py", "wenart/blender/wardrobe_fronts.py", "wenart/furniture/groups.yaml",
             "wenart/furniture/placer.py", "wenart/furniture/doorway.py",   # 2 Nov 2026: the one doorway measure (F2)
             "wenart/hfcache.py", "wenart/brief.py", "wenart/geometry.py", "wenart/style/**",
             "wenart/blender/cameras.py", "wenart/blender/camsearch.py", "wenart/blender/common.py",
             "wenart/blender/geom2d.py", "wenart/blender/lighting.py", "wenart/blender/materials.py",
             "wenart/blender/parametric.py", "wenart/blender/proxies.py", "wenart/blender/shell.py",
             # Milestone 10 (track H): the exterior scope of the expected views reads the roof and the site.
             "wenart/vision_check/exterior.py", "wenart/blender/roof.py", "wenart/blender/site.py",
             "wenart/blender/looks.py",                  # track F: shell's looks
             # 29 Oct 2026: shell's feature panels and parquet (UL106), the door models (UL89)
             "wenart/blender/feature_walls.py", "wenart/blender/parquet.py", "wenart/blender/opening_models.py",
             "wenart/furniture/room_schemes.py",         # 31 Oct 2026: feature_walls reads its PANEL_FEATURES
             "wenart/blender/dormers.py",                # 31 Oct 2026 (UL225): shell, roof and doors read the dormers
             "wenart/blender/overrides.py",              # real03: lighting reads the agent's set_lighting
             "wenart/levels/**",                         # M12: the site reads the terrain (track L)
             # Milestone 13 (T5, 15 Oct 2026): the gate's closure reaches the building copies (site -> copies ->
             # furniture -> modules / rest / textiles and the catalogue); tests/test_run_stages.py computes it.
             "wenart/blender/copies.py", "wenart/blender/furniture.py", "wenart/blender/modules.py",
             "wenart/blender/rest.py", "wenart/blender/textiles.py", "wenart/furniture/__init__.py",
             "wenart/blender/seat_throw.py",             # 31 Oct 2026: rest -> a sofa's folded throw
             "wenart/blender/bedding_parts.py",          # ... -> the bed's head wall, the scheme's cushion colours
             "wenart/furniture/catalog.py", "wenart/furniture/sizes.py", "wenart/recognition/size_table.yaml",
             "wenart/furniture/model_title.py",          # 28 Oct 2026: catalog.usable reads the model rules
             "wenart/furniture/user_ranks.py",           # 31 Oct 2026 (UL217): ... and the user's ranks
             "wenart/furniture/photo_cards.py",          # 1 Nov 2026 (UL237): ... and the photo cards
             "wenart/furniture/small_items.py",          # 31 Oct 2026 (UL228): ... and the small items' picks
             # T5 review (15 Oct 2026): site.py and sheets/exterior.py import T6's new vegetation module.
             "wenart/blender/vegetation.py",
             # Round 2 (15 Oct 2026): site.site_kind reads the scene-manifest schema's kinds (WHOLE_BUILDING_KINDS).
             "wenart/blender/schemas.py",
             # 24 Oct 2026: shell's library openings, site's library cars and the facade scheme
             "wenart/blender/facade.py", "wenart/blender/opening_build.py", "wenart/blender/site_models.py",
             "wenart/blender/architect.py",              # 25 Oct 2026: site.railing_runs reads its step gap
             "wenart/blender/architect_actions.py", "wenart/blender/architect_rules.py",   # ... and its rules
             "wenart/blender/clashes.py", "wenart/blender/parametric.py",    # F5: clashes, L-sofa parts
             # 25 Oct 2026: the balustrades, the coping and the stair details; the architect's terrace and detail
             # questions (the outdoor grade of the fit)
             "wenart/blender/details.py", "wenart/blender/architect_details.py", "wenart/furniture/fit.py",
             "wenart/blender/architect_lessons.py", "wenart/blender/architect_lessons.json",
             "wenart/furniture/taste.py", "wenart/blender/outdoor.py",
             # 27 Oct 2026: the stairs' walk check and underside (shell -> stair_access -> the fixed equipment types)
             "wenart/blender/stair_access.py", "wenart/furniture/schemas.py", "wenart/synthetic/__init__.py",
             "wenart/synthetic/blocks.py",
             # 28 Oct 2026: catalog.usable reads the model rules (model_title -> the audit's title words, whose
             # package init imports the asset fetchers; ambientcg reaches the exterior looks)
             "wenart/assets/__init__.py", "wenart/assets/ambientcg.py", "wenart/assets/fetch.py",
             "wenart/assets/polyhaven.py", "wenart/assets/web.py", "wenart/assets/audit/__init__.py",
             "wenart/assets/audit/keywords.py", "wenart/blender/exterior.py",
             "wenart/blender/grading.py",                # 28 Oct 2026: site and architect grade the garden
             "wenart/blender/stair_rails.py",            # 28 Oct 2026: the stairs' balustrade (the architect's K rules)
             "wenart/blender/bath_parts.py",             # 29 Oct 2026 (UL114): the bathroom's parts (parametric, looks)
             "wenart/blender/towel_parts.py",            # 30 Oct 2026 (UL138): bath_parts -> the towels' cloth
             "wenart/blender/kitchen_details.py",        # 29 Oct 2026: modules / furniture -> the kitchen details
             "wenart/blender/fridge_rule.py",            # 31 Oct 2026: modules / fit -> the fridge rule
             "wenart/blender/detail_parts.py",           # 29 Oct 2026: parametric's reference-detail parts (UL119)
             "wenart/blender/bedding_parts.py",          # 29 Oct 2026: detail_parts -> the nightstand set (UL121)
             "wenart/blender/soft_sets.py",              # 1 Nov 2026: textiles / detail_parts -> the sets (UL236, UL238)
             "wenart/blender/wardrobe_contents.py",      # 30 Oct 2026: modules -> the wardrobe's contents (UL135)
             "wenart/blender/salon_parts.py",            # 30 Oct 2026: detail_parts -> the P16 salon parts (UL153)
             # 30 Oct 2026: the books (UL154), the holdall (UL160), the desk's stationery (UL164), the bathroom's
             # objects (UL166)
             "wenart/blender/book_parts.py", "wenart/blender/holdall.py", "wenart/blender/desk_parts.py",
             "wenart/blender/small_parts.py",     # 30 Oct 2026 (UL183, UL184, UL186): the small objects
             "wenart/blender/print_labels.py",    # 30 Oct 2026 (UL199): printed titles and labels
             "assets/print/print_atlas.png",      # ... and their atlas
             "wenart/blender/bath_objects.py",
             "wenart/blender/shower_parts.py",    # 1 Nov 2026 (UL243): bath_parts -> the shower's fittings
             # 30 Oct 2026 (UL129, UL141-UL144): the grading review's site sense and the pools' ladder and seats
             "wenart/blender/site_sense.py", "wenart/blender/pool_extras.py",
             # 31 Oct 2026: the outdoor walk (G15) and the architect's A6 fixes
             "wenart/blender/site_walk.py", "wenart/blender/architect_walk.py",
             # 1 Nov 2026 (UL248, UL249): the landscape (planted banks, beds, edges, planters, lights; G16)
             "wenart/blender/landscape.py",
             # 30 Oct 2026 (UL131, UL140): the soft seats' grade (fit), fabric slots and parts (furniture), the names
             "wenart/blender/soft_seats.py", "wenart/assets/material_names.py",
             # 30 Oct 2026: the wall plates (UL112), the windows' facade order (UL210, UL211), the appliances and the
             # mugs (UL212, UL213)
             "wenart/blender/wall_plates.py", "wenart/blender/window_order.py", "wenart/blender/appliance_parts.py",
             "wenart/blender/mug_parts.py")


# The decor stages (Milestone 9): the rules and the AI decorator (its slots read the placer, the wall art height
# parametric.piece_bbox, its question the layout's style text).
DECOR_CODE = ("wenart/furniture/decor.py", "wenart/furniture/mugs.py", "wenart/furniture/fixture_seat.py", "wenart/furniture/fixture_use.py", "wenart/furniture/decor_ai.py", "wenart/furniture/placer.py", "wenart/furniture/doorway.py",
              "wenart/furniture/schemas.py", "wenart/furniture/layout.py", "wenart/furniture/prompts.py",
              "wenart/furniture/complete.py", "wenart/furniture/locked.py", "wenart/brief.py",
              "wenart/synthetic/**", "wenart/building.py", "wenart/textfold.py", "wenart/units.py", "wenart/geometry.py",
              "wenart/schema/**", "wenart/style/**", "wenart/recognition/**", "wenart/blender/**",
              "wenart/views.py",                         # M10: render.twin_rooms through views.brief_value
              "wenart/ingest/**", "wenart/reading_agent/**", "results/reading_agent/**", "wenart/sheets/**",    # M10: complete.py's size-table check (as the layout's)
              "wenart/furniture/infer.py", "wenart/furniture/plausibility.py",
              "wenart/furniture/outdoor_sets.py",
              "wenart/furniture/tabletop.py", "wenart/furniture/ceiling_lights.py",
              "wenart/furniture/dressing.py",
              # 29 Oct 2026 (UL113, UL115, UL119): the rooms' schemes and the reference photos' details
              "wenart/furniture/room_schemes.py", "wenart/furniture/room_details.py",
              # 29 Oct 2026 (UL121): the beds' family sets, the drum nightstands' decor set
              "wenart/furniture/bedding.py",
              # 30 Oct 2026 (UL153, photo P16): the living-dining room's details by family
              "wenart/furniture/salon_details.py",
              # 1 Nov 2026 (UL238): the seats' cushion sets
              "wenart/furniture/seat_cushions.py") \
    + LEVELS_CODE + GROUPS_CODE                  # M11: infer/plausibility; M12: levels (ingest), groups (G); 28 Oct
#                                                  2026: the set tables and styled tops, the ceiling lights
DECOR_ANSWERS = "decor_ai_answers.json"


@dataclass(frozen=True)
class Stage:
    number: Optional[int]           # 0..23 for project stages (M7 §9.1, M10 §1.5), None for A/B stages
    name: str
    holder: str                     # cpu | vlm | blender | gate | diffusion
    reuse: str                      # fingerprint | photos | always | own
    on_failure: str                 # failed | warning
    code: tuple = ()
    outputs: tuple = ()             # relative to out_dir; "{name}" = the project name
    version: str = "1"
    heavy: bool = False             # starts only when now + estimate < deadline (§2.3)


STAGE_LIST = (
    Stage(0, "intake", "cpu", "fingerprint", "failed", ("wenart/intake.py", "wenart/run/projects.py"),
          ("input/{name}", "intake_manifest.json")),
    # Milestone 10 (docs/milestone10.md §1.5, §3.1): every sheet split into drawing regions and classified before
    # any wall is read; its sheet_region questions ride in the recognition sessions (<out>/sheets/requests.json).
    Stage(1, "sheets", "cpu", "fingerprint", "failed", SHEETS_CODE, ("sheets.json", "sheets_report.md")),
    Stage(2, "pipeline", "cpu", "fingerprint", "failed", PIPELINE_CODE, ("building.json", "report.md")),
    Stage(3, "recognize", "vlm", "own", "warning", ("wenart/recognition/**", "wenart/sheets/**", CHECK_YAML), (),
          heavy=True),
    Stage(4, "pipeline_final", "cpu", "fingerprint", "failed", PIPELINE_CODE,
          ("sheets.json", "building.json", "report.md")),
    Stage(5, "photos", "vlm", "photos", "warning",
          ("wenart/style/photos.py", "wenart/style/vocabulary.py", "wenart/recognition/vlm_client.py"),
          ("style_photos/passes.json", "style_photos/terms.json"), heavy=True),
    Stage(6, "style", "cpu", "always", "failed", ("wenart/style/**", "wenart/brief.py", "wenart/defaults.yaml"),
          ("style.json",)),
    Stage(7, "assets", "cpu", "always", "warning", ("wenart/assets/**",)),
    Stage(8, "fit", "cpu", "fingerprint", "failed", FIT_CODE, ("building_fitted.json",)),
    Stage(9, "layout", "vlm", "fingerprint", "failed",
          ("wenart/furniture/layout.py", "wenart/furniture/fixture_seat.py", "wenart/furniture/fixture_use.py", "wenart/furniture/placer.py", "wenart/furniture/doorway.py", "wenart/furniture/prompts.py",
           "wenart/furniture/schemas.py", "wenart/furniture/complete.py", "wenart/furniture/locked.py",
           "wenart/recognition/**", "wenart/style/**", "wenart/building.py", "wenart/textfold.py", "wenart/brief.py", "wenart/defaults.yaml",
           "wenart/units.py", "wenart/geometry.py", "wenart/synthetic/blocks.py", "wenart/schema/**",
           "wenart/blender/**",
           # M10 review fix #20: a type proposal must fit its drawn footprint (recognition.symbols' size table; its
           # answers module reaches the sheet questions, so the sheets and ingest packages are in the closure).
           "wenart/ingest/**", "wenart/reading_agent/**", "results/reading_agent/**", "wenart/sheets/**", "wenart/synthetic/**",
           # Milestone 11 (track B): the ingest closure now reaches the inference and plausibility rules.
           "wenart/furniture/infer.py", "wenart/furniture/plausibility.py") + LEVELS_CODE + GROUPS_CODE,
          ("building_furnished.json", "layout.json", "completion.json", "completion_report.md"), heavy=True),
    # Milestone 9 (docs/milestone9.md §4): the AI decor's two passes per room, asked in the layout's Qwen session
    # (answers stored by key in decor_ai_answers.json); a failure is a warning: the decor stage then falls back to
    # the rules for the rooms without both answers.
    Stage(10, "decor_ask", "vlm", "fingerprint", "warning", DECOR_CODE + ("wenart/recognition/vlm_client.py",),
          ("decor_ai_answers.json",), heavy=True),
    Stage(11, "decor", "cpu", "fingerprint", "failed", DECOR_CODE, ("building_decor.json",)),
    Stage(12, "refit", "cpu", "fingerprint", "failed", FIT_CODE, ("building_final.json",)),
    Stage(13, "build", "blender", "own", "failed", BLENDER_CODE, ("scene/scene.blend", "scene/scene_manifest.json"),
          heavy=True),
    Stage(14, "render", "blender", "own", "failed", BLENDER_CODE, ("renders/render_manifest.json",), heavy=True),
    # Milestone 9 (user request of 4 Oct 2026): the 3D files that open in Blender (a packed .blend and a .glb).
    Stage(15, "export", "blender", "own", "warning", BLENDER_CODE, ("export/export_manifest.json",), heavy=True),
    Stage(16, "controls", "blender", "own", "warning", BLENDER_CODE + VISION_CODE, ("check/controls.json",),
          heavy=True),
    Stage(17, "gate", "gate", "own", "warning", GATE_CODE,
          ("gate/gate_calibration.json", "gate/gate_validation.json"), heavy=True),
    Stage(18, "polish", "diffusion", "own", "warning", ("wenart/polish/**",), ("polish/polish_manifest.json",),
          heavy=True),
    Stage(19, "detect", "gate", "own", "warning", GATE_CODE + ("wenart/schema/building.schema.json",),
          ("detect/detect_manifest.json",), heavy=True),
    Stage(20, "expected", "cpu", "always", "failed", VISION_CODE, ("check/expected_views.json",)),
    Stage(21, "check", "vlm", "own", "failed", VISION_CODE, (), heavy=True),
    Stage(22, "combine", "cpu", "always", "failed", VISION_CODE, ("check/check_manifest.json",)),
    Stage(23, "report", "cpu", "always", "failed", ("wenart/report/**",),
          ("final/final_report.md", "final/final_manifest.json")),
    # A/B stages (M6 §6.3, realism v2 of M7 §8.2; records under out/run/ab_*.json; they count for the exit code).
    # ab_prepare, ab_m5, ab_render and ab_controls run only for the control project whose control renders are
    # missing on the volume (they are the M6 control renders otherwise).
    Stage(None, "ab_prepare", "cpu", "always", "failed"),
    Stage(None, "ab_m5", "cpu", "always", "failed", ("wenart/run/ab.py",),
          ("ab/m5/building_final.json", "ab/m5/scene_manifest.json", "ab/m5/render_manifest.json",
           "ab/building_m5.json")),
    Stage(None, "ab_render", "blender", "own", "failed", BLENDER_CODE,
          ("ab/renders/render_manifest.json", "ab/cameras_check.json"), heavy=True),
    Stage(None, "ab_controls", "blender", "own", "failed", BLENDER_CODE, (), heavy=True),
    Stage(None, "ab_pairs", "cpu", "always", "failed", VISION_CODE, ("ab/pairs_v2.json",)),
    Stage(None, "ab_realism", "vlm", "own", "failed", VISION_CODE, (), heavy=True),
    Stage(None, "ab_combine", "cpu", "always", "failed", VISION_CODE, ("check/realism/realism2_ab.json",)),
)
# Milestone 11 (docs/milestone11.md §2, §8, §17.3): the orchestrator's stages. Only orchestrated runs (the default of
# ``python -m wenart.run pod``) record them; the M10 chain (``--no-orchestrator``, STAGE_LIST) is unchanged. They
# never decide a project's state (not in PROJECT_STAGES): a failed agent leaves the M10 result.
# - agent_apply: ``python -m wenart.agent apply <out>`` (overrides.json replayed on building_decor.json ->
#   building_agent.json, which refit then reads); the code list is the import closure of ``python -m wenart.agent``
#   with the packages the edit validators of track B and the exterior checks of track C may import;
# - agent_previews: the round previews (960x540, 32 samples) of the views a round changed, in agent/previews;
# - agent: the critic and planner rounds (wenart.agent.loop) on the agent model's server session.
AGENT_DIR = "orchestrator"
AGENT_BUILDING = "building_agent.json"
DECOR_BUILDING = "building_decor.json"
PREVIEW_DIR = "agent/previews"
AGENT_PREVIEW_RES = "960x540"
AGENT_PREVIEW_SAMPLES = 32
AGENT_KEY = "agent"                  # check.yaml models.agent (Qwen/Qwen3.8-27B-FP8); agent_fast = the fallback
AGENT_CODE = ("wenart/agent/**", "wenart/furniture/**", "wenart/blender/**", "wenart/style/**", "wenart/recognition/**",
              "wenart/levels/**",                                  # M12: level checks and level edits (track L)
              "wenart/assets/**",                                  # M13 (T4): retype_piece refits through fit -> assets
              "wenart/audit/**",                                   # 26 Oct 2026: Argus, the auditor ...
              "wenart/vision_check/**", "wenart/report/__init__.py",  # ... its documents-vs-model line draws the plans
              "wenart/report/topdown_labels.py", "wenart/run/__init__.py",
              "wenart/synthetic/**", "wenart/ingest/**", "wenart/reading_agent/**", "results/reading_agent/**", "wenart/sheets/**", "wenart/schema/**", "wenart/building.py",
              "wenart/textfold.py",
              "wenart/geometry.py", "wenart/units.py", "wenart/brief.py", "wenart/defaults.yaml", "wenart/views.py",
              "wenart/canonical.py", "wenart/run/servers.py", "wenart/__init__.py", CHECK_YAML)
AGENT_STAGE_LIST = (
    Stage(None, "agent_apply", "cpu", "fingerprint", "failed", AGENT_CODE, (AGENT_BUILDING,)),
    Stage(None, "agent_previews", "blender", "own", "warning", BLENDER_CODE, (f"{PREVIEW_DIR}/render_manifest.json",),
          heavy=True),
    Stage(None, "agent", "vlm", "own", "warning", AGENT_CODE,
          (f"{AGENT_DIR}/log.json", f"{AGENT_DIR}/log.md", f"{AGENT_DIR}/overrides.json", f"{AGENT_DIR}/memory.json",
           f"{AGENT_DIR}/metrics.json"), heavy=True),
)
AGENT_STAGES = tuple(s.name for s in AGENT_STAGE_LIST)
STAGES = {s.name: s for s in STAGE_LIST + AGENT_STAGE_LIST}
PROJECT_STAGES = tuple(s.name for s in STAGE_LIST if s.number is not None)
AB_STAGES = tuple(s.name for s in STAGE_LIST if s.number is None)
STAGE_VERSION = {s.name: s.version for s in STAGE_LIST + AGENT_STAGE_LIST}
# A/B stages that never count for the exit code: none in M7 (look_alt is the decided set of realism v2, §8.2; in
# M6 the ab_look_alt stage was not counted).
AB_NOT_COUNTED: tuple = ()
# Stages that download the fitted models (``fit --assets``): a failed download is a parametric fallback with
# exit 0, recorded as a warning and never reused (§2.2 rows 5 and 8).
DOWNLOAD_STAGES = ("fit", "refit")
DOWNLOAD_FALLBACK_PREFIX = "download of "     # wenart.furniture.fit.download_fitted's fallback_reason


def outputs_of(stage: str, name: str) -> list[str]:
    return [o.format(name=name) for o in STAGES[stage].outputs]


# --------------------------------------------------------------------------
# Command builders
# --------------------------------------------------------------------------

def t(path) -> str:
    """How a path is passed to a CLI: repo-relative inside the repo, else absolute (§1.1)."""
    from wenart.views import repo_path_text   # lazy: wenart.views imports numpy
    return repo_path_text(path)


@dataclass(frozen=True)
class Tools:
    py: str                                    # /workspace/venv/bin/python
    polish_py: str                             # /opt/wenart/venv-polish/bin/python
    assets: Path                               # /workspace/assets
    render_samples: int = 128
    smoke: bool = False                        # --profile smoke (§2.5)
    check_models: dict = field(default_factory=dict)   # check.yaml models: key -> {id, revision, slug, ...}
    private_root: Path = PRIVATE_ROOT          # uploads of private projects

    def model_id(self, key: str) -> str:
        return str((self.check_models.get(key) or {}).get("id") or "")

    def model_revision(self, key: str) -> str:
        return str((self.check_models.get(key) or {}).get("revision") or "")

    def model_slug(self, key: str) -> str:
        return str((self.check_models.get(key) or {}).get("slug") or key)


def _out(ref: ProjectRef, rel: str = "") -> str:
    return t(ref.out_dir / rel) if rel else t(ref.out_dir)


def intake(tools: Tools, ref: ProjectRef) -> list[str]:
    cmd = [tools.py, "-m", "wenart.intake", "stage", ref.name, "--out", t(ref.out_dir / "input" / ref.name)]
    if Path(tools.private_root) != PRIVATE_ROOT:
        cmd += ["--root", t(tools.private_root)]
    return cmd


def sheets(tools: Tools, ref: ProjectRef, answers: bool = False, no_ai: bool = False) -> list[str]:
    """The sheet analysis (M10 §1.6a): exit 0 done, 4 sheet_region questions written and answers missing, 1 needs
    review (no readable plan region or no unit agreement), 2 usage error. ``answers``: the answers of
    ``<out>/sheets`` (pipeline_final); ``no_ai``: decide without AI answers (title text and geometry only)."""
    cmd = [tools.py, "-m", "wenart.sheets", t(ref.project_dir), "--out", _out(ref)]
    if answers:
        cmd += ["--answers", _out(ref, SHEETS_DIR)]
    return cmd + (["--no-ai"] if no_ai else [])


def pipeline(tools: Tools, ref: ProjectRef) -> list[str]:
    """The first pipeline run: exit 0 ok, 1 needs_review, 4 recognition questions written (M7 §1.4)."""
    return [tools.py, "-m", "wenart.ingest.pipeline", t(ref.project_dir), "--out", _out(ref)]


def site_platforms(tools: Tools, ref: ProjectRef) -> list[str]:
    """Milestone 13 (T6, docs/milestone13.md §13.3): ``site.platforms`` (one level per terrace / pool / parking,
    ``wenart.blender.site.platforms`` on the levels stage's ground model) written into ``building.json`` as the
    last step of the pipeline_final stage (``python -m wenart.blender.site platforms``, CPU, in place). The sheets
    stage's ``site.hedges`` need no hook: ``wenart.sheets.to_building.site_block`` copies them and every later
    stage keeps the site dict as it is."""
    return [tools.py, "-m", "wenart.blender.site", "platforms", _out(ref, "building.json")]


def pipeline_final(tools: Tools, ref: ProjectRef, answers: bool = True, no_ai: bool = False) -> list[str]:
    """The pipeline again with the answers of ``<out>/recognition`` (M7 §9.1); ``no_ai`` when an answer is missing
    (the unanswered pieces stay unknown/unverified, so it never exits 4). The smoke profile passes no answers and
    ``--no-ai`` (the fake server's answers would agree)."""
    cmd = [tools.py, "-m", "wenart.ingest.pipeline", t(ref.project_dir), "--out", _out(ref)]
    if answers:
        cmd += ["--answers", _out(ref, RECOGNITION_DIR)]
    return cmd + (["--no-ai"] if no_ai else [])


def recognition_seeds(ref: ProjectRef, repo_root: Optional[Path] = None, qdir: str = RECOGNITION_DIR) -> Optional[Path]:
    """``results/recognition/<p>/`` (the committed answers of earlier runs) of a public project; None for a
    private one (its answers are never committed). M10: the sheet_region answers are committed in
    ``results/recognition/<p>/sheets/``."""
    if ref.private:
        return None
    from wenart.run.projects import REPO_ROOT
    root = Path(repo_root or REPO_ROOT) / RECOGNITION_SEEDS / ref.name
    return root if qdir == RECOGNITION_DIR else root / qdir


def recognize(tools: Tools, ref: ProjectRef, key: str, url: Optional[str] = None, seqs: Optional[int] = None,
              seeds: Optional[Path] = None, qdir: str = RECOGNITION_DIR) -> list[str]:
    """``wenart.recognition.answers ask`` for one model (M7 §1.4). Without ``url`` the command only copies the
    stored answers of ``seeds`` (it asks no server when they complete the set: exit 0); the deadline comes from
    ``WENART_DEADLINE`` in the environment. ``qdir`` (M10): the question folder, ``recognition`` (the pipeline's
    questions) or ``sheets`` (the sheet_region questions)."""
    cmd = [tools.py, "-m", "wenart.recognition.answers", "ask", _out(ref, qdir), "--model-key", key]
    if url is not None:
        cmd += ["--server", url, "--workers", str(int(seqs or 1))]
    return cmd + (["--seed-answers", t(seeds)] if seeds is not None else [])


def photos_read(tools: Tools, ref: ProjectRef, key: str, url: str, photos: Sequence[Path]) -> list[str]:
    return ([tools.py, "-m", "wenart.style.photos", "read"] + [t(p) for p in photos]
            + ["--model-key", key, "--server", url, "--out", _out(ref, "style_photos/passes.json")])


def photos_combine(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.style.photos", "combine", _out(ref, "style_photos/passes.json"),
            "--out", _out(ref, "style_photos/terms.json")]


def style(tools: Tools, ref: ProjectRef, terms: bool = False) -> list[str]:
    cmd = [tools.py, "-m", "wenart.style", t(ref.project_dir), "--out", _out(ref, "style.json")]
    if terms:
        cmd += ["--photo-terms", _out(ref, "style_photos/terms.json")]
    return cmd


def assets(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.assets", "fetch", "--style", _out(ref, "style.json"), "--assets",
            t(tools.assets), "--size", "2k"]


def fit(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.furniture.fit", _out(ref, "building.json"), "--catalog", CATALOG,
            "--out", _out(ref, "building_fitted.json"), "--assets", t(tools.assets)]


def layout(tools: Tools, ref: ProjectRef, url: str, key: str = "qwen") -> list[str]:
    """The empty-room layout (M4) and the completion of furnished rooms (M10 §2) in one run; ``--project-dir``: the
    brief keys furnished_rooms, furnished_rooms_keep(_size), render.twin_rooms (its brief.yaml is in the
    fingerprint through the project folder). ``key``: the model (M12: the agent model in an orchestrated run)."""
    return [tools.py, "-m", "wenart.furniture.layout", _out(ref, "building_fitted.json"), "--style",
            _out(ref, "style.json"), "--server", url, "--model", tools.model_id(key), "--out",
            _out(ref, "building_furnished.json"), "--debug", _out(ref, "layout_debug"), "--passes", "2",
            "--project-dir", t(ref.project_dir)]


def decor_ask(tools: Tools, ref: ProjectRef, furnished: bool, url: str, key: str = "qwen") -> list[str]:
    """The AI decor's two passes per room (Milestone 9, docs/milestone9.md §4), stored by key in the answers file."""
    src = "building_furnished.json" if furnished else "building_fitted.json"
    return [tools.py, "-m", "wenart.furniture.decor_ai", "ask", _out(ref, src), "--style", _out(ref, "style.json"),
            "--server", url, "--model", tools.model_id(key), "--answers", _out(ref, DECOR_ANSWERS)]


REFERENCES_ENV = "WENART_REFERENCES"          # 27 Oct 2026 (UL42): the reference photo sets on the volume
REFERENCES_ROOT = "/workspace/references"


def recipes(tools: Tools, ref: ProjectRef, furnished: bool, url: Optional[str] = None, key: str = "agent") -> list[str]:
    """27 Oct 2026 (lesson UL42, docs/style_references.md): the project's ``recipes.json`` (what good photos of each
    of its spaces in its style show) from the reference sets on the volume, read with the decor's server (``url``)
    where not cached; without a server or a set: the built-in recipes."""
    src = "building_furnished.json" if furnished else "building_fitted.json"
    cmd = [tools.py, "-m", "wenart.style.recipe_read", "build", _out(ref, src), "--style", _out(ref, "style.json"),
           "--out", _out(ref, "recipes.json"), "--root", os.environ.get(REFERENCES_ENV, REFERENCES_ROOT)]
    return cmd + (["--server", url, "--key", key] if url else [])


def decor(tools: Tools, ref: ProjectRef, furnished: bool) -> list[str]:
    """Milestone 9: the AI decor's agreement and checks (``decor_ai apply``), the rules per room where it does not
    apply (no answers: no server, ``brief.decor: rules``)."""
    src = "building_furnished.json" if furnished else "building_fitted.json"
    return [tools.py, "-m", "wenart.furniture.decor_ai", "apply", _out(ref, src), "--style", _out(ref, "style.json"),
            "--answers", _out(ref, DECOR_ANSWERS), "--out", _out(ref, "building_decor.json"), "--debug",
            _out(ref, "decor_debug")]


def refit(tools: Tools, ref: ProjectRef, completion: bool = False, source: str = DECOR_BUILDING) -> list[str]:
    """The fit after layout and decor, with the project's final style (``--style``: the library style filter,
    M7 §6.3; ``fit`` stays style-free). Milestone 10 (§2.7, §1.6b row 16): ``--source building.json`` runs the
    locked check of the drawn furniture (exit 1 on a violation); ``completion``: the layout ran in this run, so its
    ``completion.json`` gives the check's mode and kept rooms (without it: mode ``complete``). Milestone 11
    (§17.3): ``source`` = ``building_agent.json`` in an orchestrated run once ``agent_apply`` wrote it."""
    cmd = [tools.py, "-m", "wenart.furniture.fit", _out(ref, source), "--catalog", CATALOG,
           "--out", _out(ref, "building_final.json"), "--assets", t(tools.assets), "--style",
           _out(ref, "style.json"), "--source", _out(ref, "building.json")]
    return cmd + (["--completion", _out(ref, "completion.json")] if completion else [])


def preview_samples(tools: Tools) -> str:
    return str(SMOKE_PREVIEW_SAMPLES if tools.smoke else PREVIEW_SAMPLES)


CAMERAS_FROM_ENV = "WENART_CAMERAS_FROM"      # Milestone 13 (K8): the camera file of the build, {name} = the project
CAMERAS_EXTRA_ENV = "WENART_CAMERAS_EXTRA"
WHITE_BALANCE = "project"                      # Milestone 13 (K5): one whitepoint per project (render.py)


def white_balance_of(brief: Optional[dict], given: Optional[str] = None) -> str:
    """The ``--white-balance`` of the final render (pure; Milestone 13 K5): ``given`` (the pod flag, any value
    render.py takes), else ``kelvin:K`` when the brief carries ``render.white_balance_k`` (an optional Kelvin value,
    1800-100000 K as ``render.parse_white_balance``; ``wenart.brief.value``), else ``project`` (one metered
    whitepoint per project, ``WHITE_BALANCE``)."""
    if given:
        return str(given)
    from wenart.brief import value
    k = value(brief, "render.white_balance_k", None)
    if isinstance(k, bool) or not isinstance(k, (int, float)):
        return WHITE_BALANCE
    if not (KELVIN_RANGE[0] <= float(k) <= KELVIN_RANGE[1]):
        return WHITE_BALANCE
    return f"kelvin:{float(k):g}"


KELVIN_RANGE = (1800.0, 100000.0)              # render.parse_white_balance: Blender's colour temperature range


def cameras_from_env(name: str, env: Optional[dict] = None) -> Optional[str]:
    """The camera file of a project from the environment (pure; Milestone 13 K8): ``WENART_CAMERAS_FROM`` with
    ``{name}`` replaced by the project name (``results/renders/{name}/scene_manifest.json`` for the P4 runs of
    real02 and real03), None when unset. ``wenart/blender/build.py`` reads the same variable itself, so the
    orchestrated run needs no new flag through ``wenart.blender.cli``; this helper is for the job scripts, the
    plan and the tests."""
    import os
    text = (os.environ if env is None else env).get(CAMERAS_FROM_ENV)
    if not text:
        return None
    return str(text).replace("{name}", name)


def cameras_extra_env(env: Optional[dict] = None) -> bool:
    """``WENART_CAMERAS_EXTRA`` in ``1 / true / yes / on`` (pure; Milestone 13 K8)."""
    import os
    text = str((os.environ if env is None else env).get(CAMERAS_EXTRA_ENV) or "").strip().lower()
    return text in ("1", "true", "yes", "on")


def build(tools: Tools, ref: ProjectRef, force: bool = False, lens_mm: Optional[float] = None,
          variant: str = BASE_VARIANT, base_out: Optional[Path] = None, cameras_from: Optional[str] = None,
          cameras_extra: bool = False) -> list[str]:
    """``lens_mm``: the brief's ``render.lens_mm`` (Milestone 8; ``wenart.brief.lens_mm``), None for the automatic
    18 / 16 mm rule of the camera search. ``variant`` (Milestone 10, §1.6b row 9): an alternative builds the base
    project's ``building_final.json`` and ``style.json`` (in ``base_out``) into its own output ``ref``
    (``outputs/<p>/variants/<id>``) with ``--variant <id>``.

    Milestone 13 (K8): ``cameras_from`` (a scene manifest whose cameras the build replays, ``source: replayed``)
    and ``cameras_extra`` (the searched set as well) go to the build as ``--cameras-from`` / ``--cameras-extra``
    (``wenart.blender.cli build`` passes them on to ``build.py`` since round 2); None / False add nothing, and the
    build then reads ``WENART_CAMERAS_FROM`` / ``WENART_CAMERAS_EXTRA`` from its environment (the pod jobs export
    them), so an orchestrated run replays without a command change."""
    src = Path(base_out) if variant != BASE_VARIANT and base_out is not None else ref.out_dir
    cmd = [tools.py, "-m", "wenart.blender.cli", "build", "--building", t(src / "building_final.json"),
           "--style", t(src / "style.json"), "--assets", t(tools.assets), "--out", _out(ref, "scene"),
           "--preview-samples", preview_samples(tools), "--camera-policy", "search", "--brief", t(ref.project_dir)]
    if variant != BASE_VARIANT:
        cmd += ["--variant", variant]
    if lens_mm is not None:
        cmd += ["--lens-mm", f"{float(lens_mm):g}"]
    if cameras_from:
        cmd += ["--cameras-from", t(cameras_from)]
        if cameras_extra:
            cmd.append("--cameras-extra")
    return cmd if force else cmd + ["--reuse"]


def render_quality(tools: Tools, samples: Optional[int] = None) -> list[str]:
    """``--samples N --res WxH`` (+ ``--device cpu`` in the smoke profile)."""
    if tools.smoke:
        return ["--samples", str(samples if samples is not None else SMOKE_SAMPLES), "--res", SMOKE_RES,
                "--device", "cpu"]
    return ["--samples", str(samples if samples is not None else tools.render_samples), "--res", RENDER_RES]


def render(tools: Tools, ref: ProjectRef, force: bool = False, alt_look: bool = False,
           cameras: Optional[Sequence[str]] = None, white_balance: str = WHITE_BALANCE) -> list[str]:
    """``alt_look``: a project of the realism A/B also saves ``<cam>_alt_preview.jpg`` with ``ALT_LOOK`` from the
    same render result (the look_alt pairs of M7 §8.2). ``cameras`` (Milestone 11, the final critical round): only
    these views (the render merges them into its manifest). ``white_balance`` (Milestone 13, K5): ``project`` =
    one whitepoint for every view of the project (``render.py --white-balance project``; the Milestone 5-12 runs
    metered every view on its own, ``auto``)."""
    cmd = [tools.py, "-m", "wenart.blender.cli", "render", "--scene", _out(ref, "scene/scene.blend"), "--out",
           _out(ref, "renders"), "--cameras", ",".join(cameras) if cameras else "all"] + render_quality(tools)[:4] + [
           "--exposure", "auto", "--white-balance", str(white_balance)] + render_quality(tools)[4:]
    if alt_look:
        cmd += ["--alt-look", ALT_LOOK]
    return cmd + (["--force"] if force else [])


def topdown(tools: Tools, ref: ProjectRef) -> list[str]:
    """26 Oct 2026 (user: "reviewing the 3d model itself could be better"): the model's labelled top-down views of the
    final scene (``wenart.blender.cli topdown``) for the AI inspector's look at every room before the final round."""
    return [tools.py, "-m", "wenart.blender.cli", "topdown", "--scene", _out(ref, "scene/scene.blend"),
            "--out", _out(ref, "topdown"), "--building", _out(ref, "scene/building_built.json"),
            "--labels-out", _out(ref, "renders"), "--architect", _out(ref, "scene/architect.json"),
            "--samples", "32", "--device", "GPU"]


def agent_apply(tools: Tools, ref: ProjectRef) -> list[str]:
    """Milestone 11 (§17.3): ``orchestrator/overrides.json`` replayed on ``building_decor.json`` ->
    ``building_agent.json`` (``python -m wenart.agent apply``)."""
    return [tools.py, "-m", "wenart.agent", "apply", _out(ref)]


def agent_previews(tools: Tools, ref: ProjectRef, cameras: Optional[Sequence[str]] = None) -> list[str]:
    """Milestone 11 (§8): the round previews, 960x540 at 32 samples (smoke: the smoke size on the CPU), of
    ``cameras`` (all for None) into ``agent/previews`` (the final renders in ``renders/`` stay untouched)."""
    if tools.smoke:
        quality = ["--samples", str(SMOKE_PREVIEW_SAMPLES), "--res", SMOKE_RES]
    else:
        quality = ["--samples", str(AGENT_PREVIEW_SAMPLES), "--res", AGENT_PREVIEW_RES]
    cmd = [tools.py, "-m", "wenart.blender.cli", "render", "--scene", _out(ref, "scene/scene.blend"), "--out",
           _out(ref, PREVIEW_DIR), "--cameras", ",".join(cameras) if cameras else "all"] + quality + [
           "--exposure", "auto", "--white-balance", "auto"]
    return cmd + (["--device", "cpu"] if tools.smoke else [])


def export(tools: Tools, ref: ProjectRef, variant: str = BASE_VARIANT) -> list[str]:
    """The 3D files of the final scene (Milestone 9): ``<p>.blend`` (textures packed, cameras with their metered
    exposure) and ``<p>.glb`` in ``<out>/export``; an alternative (Milestone 10): ``<p>-<variant id>.blend/.glb``
    in its own ``export`` folder."""
    cmd = [tools.py, "-m", "wenart.blender.cli", "export", "--scene", _out(ref, "scene/scene.blend"), "--renders",
           _out(ref, "renders/render_manifest.json"), "--out", _out(ref, "export"), "--name", ref.name]
    return cmd + (["--variant", variant] if variant != BASE_VARIANT else [])


def select_controls(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "select-controls", "--project-out", _out(ref)]


def control_render(tools: Tools, ref: ProjectRef, hide_sets: str) -> list[str]:
    """The hidden renders of the controls stage (polish.sh: same --hide-sets string, the normal renders' look)."""
    return [tools.py, "-m", "wenart.blender.cli", "render", "--scene", _out(ref, "scene/scene.blend"), "--out",
            _out(ref, "controls"), "--hide-sets", hide_sets, "--look-from",
            _out(ref, "renders/render_manifest.json")] + render_quality(tools)


def limit_hide_sets(hide_sets: str, n: Optional[int]) -> str:
    """The first ``n`` entries of a ``cam:id;cam:id+plug`` string (all for None)."""
    entries = [e for e in str(hide_sets or "").split(";") if e.strip()]
    return ";".join(entries if n is None else entries[:n])


def gate_calibrate(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.polish_py, "-m", "wenart.gate", "calibrate", "--project-out", _out(ref)]


def gate_validate(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.gate", "validate", "--project-out", _out(ref)]


def polish(tools: Tools, ref: ProjectRef, force: bool = False) -> list[str]:
    cmd = [tools.polish_py, "-m", "wenart.polish", "run", "--project-out", _out(ref)]
    return cmd + (["--force"] if force else [])


def detect(tools: Tools, ref: ProjectRef, force: bool = False) -> list[str]:
    """OWLv2 boxes of the Cycles and the chosen polished image of every polished view and of the control renders
    (``wenart.gate detect``, M7 §8.1; venv-polish; the deadline from ``WENART_DEADLINE``)."""
    cmd = [tools.polish_py, "-m", "wenart.gate", "detect", _out(ref), "--manifest",
           _out(ref, "polish/polish_manifest.json"), "--out", _out(ref, "detect")]
    return cmd + (["--force"] if force else [])


def expected(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "expected", "--project-out", _out(ref)]


def plan_crops(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "plan-crops", "--project-out", _out(ref)]


def check_run(tools: Tools, ref: ProjectRef, key: str, url: str, seqs: int) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "run", "--project-out", _out(ref), "--model-key", key,
            "--server", url, "--kinds", CHECK_KINDS, "--workers", str(seqs)]


def preference(tools: Tools, ref: ProjectRef, key: str, url: str, seqs: int) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "preference", "--project-out", _out(ref), "--model-key", key,
            "--server", url, "--kinds", "polished", "--workers", str(seqs)]


def style_photo_test(tools: Tools, ref: ProjectRef, key: str, url: str) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "style-photo", "--project-out", _out(ref), "--model-key", key,
            "--server", url, "--photo", STYLE_TEST_PHOTO, "--out", _out(ref, "check/style_photo_test.json")]


def combine(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "combine", "--project-out", _out(ref)]


def calibrate(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "calibrate", "--project-out", _out(ref)]


def report(tools: Tools, ref: ProjectRef) -> list[str]:
    """``--private`` for a private project: plan crops and debug images are named, never copied (§7.4); the
    report also detects it from the output folder, the flag makes it explicit."""
    cmd = [tools.py, "-m", "wenart.report", "final", "--project-out", _out(ref)]
    return cmd + (["--private"] if ref.private else [])


# --- A/B (§6.3) -----------------------------------------------------------

def ab_m5(tools: Tools, ref: ProjectRef, commit: str = M5_LOOK_COMMIT) -> list[str]:
    """AB prepare part 2: the M5 files of ``commit`` into out/ab/m5/ (``python -m wenart.run ab-m5``)."""
    return [tools.py, "-m", "wenart.run", "ab-m5", "--project", ref.name, "--project-out", _out(ref),
            "--commit", commit]


def ab_build(tools: Tools, ref: ProjectRef, variant: Optional[str] = None) -> list[str]:
    """The M5 building with the M6 look and the M5 cameras: ``out/ab/scene`` or ``out/ab/<ctl>/scene``."""
    scene = "ab/scene" if variant is None else f"ab/{variant}/scene"
    cmd = [tools.py, "-m", "wenart.blender.cli", "build", "--building", _out(ref, "ab/building_m5.json"),
           "--style", _out(ref, "style.json"), "--assets", t(tools.assets), "--out", _out(ref, scene),
           "--preview-samples", preview_samples(tools), "--camera-policy", "m5"]
    if variant is not None:
        cmd.append(CONTROL_BUILD_FLAGS[variant])
    return cmd + ["--reuse"]


def ab_render(tools: Tools, ref: ProjectRef, cameras: Optional[Sequence[str]] = None) -> list[str]:
    q = render_quality(tools)
    return ([tools.py, "-m", "wenart.blender.cli", "render", "--scene", _out(ref, "ab/scene/scene.blend"), "--out",
             _out(ref, "ab/renders"), "--cameras", ",".join(cameras) if cameras else "all"] + q[:4]
            + ["--exposure", "auto", "--white-balance", "auto"] + q[4:]
            + ["--alt-look", ALT_LOOK, "--preview-quality", str(PREVIEW_QUALITY)])


def ab_control_render(tools: Tools, ref: ProjectRef, set_name: str, cameras: Sequence[str]) -> list[str]:
    own_scene, extra = CONTROL_RENDERS[set_name]
    scene = f"ab/{own_scene}/scene/scene.blend" if own_scene else "ab/scene/scene.blend"
    samples = LOWSPP_SAMPLES if set_name == "ctl_lowspp" else None
    return ([tools.py, "-m", "wenart.blender.cli", "render", "--scene", _out(ref, scene), "--out",
             _out(ref, f"ab/{set_name}/renders"), "--cameras", ",".join(cameras)] + render_quality(tools, samples)
            + ["--look-from", _out(ref, "ab/renders/render_manifest.json"), "--preview-quality",
               str(PREVIEW_QUALITY)] + list(extra))


def realism2_pairs(tools: Tools, ref: ProjectRef, controls: bool = False,
                   ab_outs: Sequence[Path] = ()) -> list[str]:
    """``ab/pairs_v2.json`` (M7 §8.2): ``--controls`` for the control project (its M6 ``ab/`` renders);
    ``--project-outs`` = the outputs of every look_alt project of the run (the same list for every project, so
    each takes its share of the same 32-camera selection)."""
    cmd = [tools.py, "-m", "wenart.vision_check", "realism2-pairs", "--project-out", _out(ref)]
    if controls:
        cmd.append("--controls")
    if ab_outs:
        cmd += ["--project-outs"] + [t(o) for o in ab_outs]
    return cmd


def realism2(tools: Tools, ref: ProjectRef, key: str, url: str, seqs: int,
             sets: Optional[Sequence[str]] = None) -> list[str]:
    """Every pair of ``ab/pairs_v2.json`` (or ``sets``), 8 calls per pair, into
    ``check/realism/answers_realism2_<slug>.json``."""
    cmd = [tools.py, "-m", "wenart.vision_check", "realism2", "--project-out", _out(ref), "--model-key", key,
           "--server", url, "--workers", str(seqs)]
    if sets is not None:
        cmd += [REALISM_SETS_FLAG, ",".join(sets)]
    return cmd


def realism2_combine(tools: Tools, ref: ProjectRef) -> list[str]:
    return [tools.py, "-m", "wenart.vision_check", "realism2-combine", "--project-out", _out(ref)]


def realism2_summary(tools: Tools, refs: Sequence[ProjectRef], controls_out: Optional[Path],
                     out_dir: Path) -> list[str]:
    """``$RESULTS/realism/realism2_summary.json``: the look_alt decision over ``refs`` with the control project's
    output folder (None: no control project, the summary has no signal)."""
    cmd = ([tools.py, "-m", "wenart.vision_check", "realism2-summary", "--project-outs"]
           + [_out(r) for r in refs])
    if controls_out is not None:
        cmd += ["--controls-project", t(controls_out)]
    return cmd + ["--out", t(out_dir)]


# --------------------------------------------------------------------------
# Deadline estimates (§2.3, measured in M5 on the RTX PRO 4500; the scheduler divides every estimate by the pod's
# GPU speed, wenart.run.plan.GPU_SPEED, M7 §9.3)
# --------------------------------------------------------------------------

EST_BUILD_S = 60.0
EST_EXPORT_S = 120.0                  # Milestone 9: open the scene, pack the textures, save the .blend, write the .glb
EST_RENDER_PER_VIEW_S = 8.0
EST_WINDOW_PULL_PER_VIEW_S = 1.0      # M7 §9.3: the window pull of each view (+ its alt look)
EST_RENDER_FIXED_S = 60.0
EST_CONTROL_PER_VIEW_S = 8.0
EST_GATE_S = 150.0
EST_POLISH_PER_VIEW_S = 20.0
# ``EST_POLISH_PER_VIEW_S`` was set for the Milestone 13 ladder (1 to 3 forwards per attempt).
# Phase 3 (round P1, review passes 2 and 3): every exterior view first makes one presumed-bad polish (strength 0.75, 6
# forwards: the cost of rung 1) and one gate comparison, so an exterior view costs one generation more than
# ``EST_POLISH_PER_VIEW_S``. The only measured polish cost is docs/milestone5.md line 739: about 35 s per attempt at 1 to 3
# forwards (diffusion 6 to 24 s, gate 2 to 53 s; 2.0 to 3.8 s per forward); 6 forwards plus the gate are about 40 to 50 s.
EST_PROBE_PER_VIEW_S = 45.0
# The detector (M7 §8.1) is not timed by the prep pod: model load plus about two images per view, generous.
EST_DETECT_FIXED_S = 60.0
EST_DETECT_PER_VIEW_S = 3.0
EST_SERVER_START_S = {"qwen": 300.0, "glm": 150.0}
EST_VLM_CALL_S = 4.4                 # per call, divided by the server's sequences


def est_render(views: int) -> float:
    return (EST_RENDER_PER_VIEW_S + EST_WINDOW_PULL_PER_VIEW_S) * max(0, views) + EST_RENDER_FIXED_S


def est_detect(views: int) -> float:
    return EST_DETECT_FIXED_S + EST_DETECT_PER_VIEW_S * max(0, views)


def est_realism2(pairs: int, null_pairs: int, seqs: int) -> float:
    """8 calls per pair at ``seqs`` calls at once; the ``null_identical`` pairs one call at a time (M7 §9.1)."""
    other = max(0, pairs - null_pairs)
    return (est_calls(REALISM2_CALLS_PER_PAIR * other, seqs)
            + est_calls(REALISM2_CALLS_PER_PAIR * max(0, null_pairs), 1))


def est_controls(views: int) -> float:
    return EST_CONTROL_PER_VIEW_S * max(0, views)


def est_polish(views: int, probe_views: int = 0) -> float:
    """Seconds of the polish stage: ``EST_POLISH_PER_VIEW_S`` a view, and ``EST_PROBE_PER_VIEW_S`` more for each of the
    ``probe_views`` exterior views that make the phase-3 presumed-bad probe."""
    return EST_POLISH_PER_VIEW_S * max(0, views) + EST_PROBE_PER_VIEW_S * max(0, probe_views)


def est_server(key: str) -> float:
    return EST_SERVER_START_S.get(key, max(EST_SERVER_START_S.values()))


def est_calls(calls: int, seqs: int) -> float:
    return EST_VLM_CALL_S * max(0, calls) / max(1, seqs)


# Milestone 11 (docs/milestone11.md §8, §12; estimates until pod G1 measures them): a preview is a quarter of the
# pixels at a quarter of the samples of a final view; a final check call of the agent model is a vision call of
# ~6-10 s (§11), about 6 element checks per view; the report ~60 s.
EST_PREVIEW_PER_VIEW_S = 2.5
EST_AGENT_SERVER_START_S = 420.0
EST_AGENT_CHECK_CALL_S = 8.0
EST_CHECK_CALLS_PER_VIEW = 6
EST_REPORT_S = 60.0
# Pod G2 (real02, 9 Oct 2026, RTX PRO 6000): the final stages took ≈ 3,600 s where est_final gave 1,650 s (6000
# scale): build 442 s, controls 211 s, gate 963 s and polish 1,125 s were far above their per-stage estimates.
EST_FINAL_FACTOR = 2.2
# real03 run 2 (10 Oct 2026, RTX PRO 6000, polish off, 84 views): the final stages took 1,998 s where the unscaled
# estimate gave 1,302 s (x 1.53); with 2.2 the agent got no round at all. Without polish the factor is this.
EST_FINAL_FACTOR_NO_POLISH = 1.6


def est_previews(views: int) -> float:
    return EST_RENDER_FIXED_S + EST_PREVIEW_PER_VIEW_S * max(0, views)


# Milestone 12 (docs/milestone12.md §5.4 "time budget", bug B6): the final stages from what round 0 measured on this
# pod. Calibrated on real03 run 3 (RTX PRO 6000, 83 views, polish off): round-0 previews ≈ 290 s (the agent_previews
# record: 480 s for round 0 + a 5-view re-run of ≈ 190 s), final render 663 s (x 2.3), export 76 s, controls 83 s,
# expected 56 s, the agent's check 309 s, combine 55 s; the other M11 runs (real01 18 views, synthetic-01 29,
# real02 41): controls 56-96 s, check 124-192 s (≈ 75 s + 2.9 s per view at 4 sequences), expected and combine
# ≈ 0.5-2.2 and 0.6-0.8 s per view. Flagged: the ratio is re-measured on every pod (metrics, the run log).
FINAL_RENDER_PER_PREVIEW = 2.3
EST_CONTROLS_MEASURED_S = 100.0
EST_CHECK_FIXED_S = 75.0
EST_CHECK_PER_VIEW_S = 2.9
EST_CHECK_CALL_S_M11 = 5.6           # the mean vision call of real03 run 3: the check scales with this pod's calls
EST_EXPECTED_FIXED_S = 10.0
EST_EXPECTED_PER_VIEW_S = 1.0
EST_COMBINE_FIXED_S = 5.0
EST_COMBINE_PER_VIEW_S = 0.7


def est_final_measured(views: int, previews_s: float, preview_views: int, *, seqs: int = 4, polish: bool = False,
                       gpu_speed: float = 1.0, critic_call_s: Optional[float] = None) -> float:
    """Seconds of the final stages (render, export, controls, gate/polish/detect when on, expected, the agent's check,
    combine, report) from round 0 on this pod: the final render = the measured preview seconds per view x views x
    ``FINAL_RENDER_PER_PREVIEW``; the check scales with the measured vision call seconds and the server's sequences;
    the polish part keeps the M11 factor (it has no round-0 measurement)."""
    per_view = float(previews_s) / max(1, int(preview_views))
    render = per_view * max(0, views) * FINAL_RENDER_PER_PREVIEW
    blender = render + EST_EXPORT_S / max(gpu_speed, 1e-6) + EST_CONTROLS_MEASURED_S
    call = float(critic_call_s) if critic_call_s else EST_CHECK_CALL_S_M11
    check = (EST_CHECK_FIXED_S + EST_CHECK_PER_VIEW_S * max(0, views)) * (4.0 / max(1, seqs)) * (
        call / EST_CHECK_CALL_S_M11)
    cpu = (EST_EXPECTED_FIXED_S + EST_EXPECTED_PER_VIEW_S * views + EST_COMBINE_FIXED_S
           + EST_COMBINE_PER_VIEW_S * views + EST_REPORT_S)
    polish_s = ((EST_GATE_S + est_polish(views) + est_detect(views)) * EST_FINAL_FACTOR / max(gpu_speed, 1e-6)
                if polish else 0.0)
    return blender + check + cpu + polish_s


def est_final(views: int, seqs: int = 4, polish: bool = True) -> float:
    """The final stages of an orchestrated project (§8 "final"): build, full renders, export, controls, gate,
    polish, detect, the agent's check (one pass) and the report, in seconds on the RTX PRO 4500 scale."""
    total = EST_BUILD_S + est_render(views) + EST_EXPORT_S + est_controls(min(views, CONTROL_VIEWS))
    if polish:
        total += EST_GATE_S + est_polish(views) + est_detect(views)
    total += EST_AGENT_CHECK_CALL_S * EST_CHECK_CALLS_PER_VIEW * max(0, views) / max(1, seqs)
    return (total + EST_REPORT_S) * (EST_FINAL_FACTOR if polish else EST_FINAL_FACTOR_NO_POLISH)
