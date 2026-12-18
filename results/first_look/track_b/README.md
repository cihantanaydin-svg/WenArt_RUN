# First look 1B: the AI reviews the built 3D model (18 Dec 2026, in progress)

CPU only, in the Claude Code session. One inspector per storey and per facade compares the built model with the drawing and
writes typed edits; a building-level inspector settles contradictions; code verifies and applies; blind judges keep or undo.

| folder | what |
|---|---|
| `real19/views/` | the built model beside the drawings: `storey_L*_side_by_side.jpg` (left the model cut 1.2 m over the floor, right the drawn plan, same scale), `facade_*_side_by_side.jpg` (real19 has no drawn elevation: the model alone with the floor lines), `birdseye_*.jpg`, `storey_L1_context.jpg` (the plate below in orange) |
| `real19/report.md` | every difference the inspectors found, the edits, what code did with them, the judges |
| `real13/views/` | the same for real13 (8 storeys, 4 facades beside their drawn elevations, 1 section, 2 bird's-eye views), before any edit |
| `missing_edit_kinds.md` | differences the inspectors saw but could not write as an edit with the existing 19 kinds |

State: real19 is through the whole round (result: no visible change, see its report). real13 has 38 edits after the
building-level pass; its verify, apply, rebuild, judges and before/after sheets are still to come.
