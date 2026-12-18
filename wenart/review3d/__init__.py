"""The built 3D model next to the drawings (Milestone 16, first look 1B; 18 Dec 2026).

What: ``python -m wenart.review3d views --project P --work W [--blender PATH] [--building FILE] [--project-out DIR]
[--fresh]`` takes the project's built model (the pre-flight's CPU path up to the bare Blender build, reused when
``W/outputs/P/scene`` is finished; or a build of ``--building``, a ``building_final.json``-like file, e.g. after typed
edits) and writes ``W/P/review3d/views.json`` and the pictures in ``W/P/review3d/img/``. An AI inspector that can only read
images and JSON files compares the built model with the drawings with them.

| view kind | model | drawing, at the same scale |
|---|---|---|
| ``storey`` (per level) | Cycles on the CPU straight from above, walls cut 1.2 m over the floor, frame = the drawn plan's | the drawn plan (``plan_vs_model.plan_image``, plan up = north); side by side and an overlay |
| ``facade`` (per side of RC19 ``axes``) | orthographic, straight on | the drawn elevation of that side, levels aligned on the datum (``elevation.resolve_datum``) |
| ``section`` (per drawn section) | orthographic, cut through the building's middle (no cut line is known to the reading) | the drawn section |
| ``birdseye`` (two) | orthographic, 40 deg from above, from opposite corners | none |

``python -m wenart.review3d sheet --work W --project P --before W1 --after W2 --out DIR`` pairs the same view ids of two
builds (the views of ``W1`` and ``W2``) into before/after sheets with the drawing beside them.

This only looks at the model: no reading, structure or look rule is here (``wenart/blender/topdown.py`` gained the
frame and cutaway options of ``render_level`` the plan views use).
"""
