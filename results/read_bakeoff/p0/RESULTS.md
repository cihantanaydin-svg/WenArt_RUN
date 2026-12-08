# Reading bake-off P0: results (8 Dec 2026)

Phase 0 of `docs/roadmap_structure.md`. 92 items, 9 question kinds, 42 with a label (30 synthetic with exact truth,
12 from the user's screenshot revisions). Seven arms, no closed model on the pod and no API key anywhere:

| arm | what | where | time per item |
|---|---|---|---|
| rules | the stored reading's own answer (the rule reader) | CPU | 0 s |
| pod-qwen | Qwen3-VL-8B-Instruct on vLLM | pod nltt20z0qirgzg, RTX PRO 6000, 14 min, $0.64 | 2.7 s |
| pod-glm | GLM-4.6V-Flash on vLLM | same pod | 3.5 s |
| pod-agent | Qwen3.8-27B-FP8 (the agent model) on vLLM | same pod | 4.8 s |
| session_sonnet | Claude Sonnet 5.5, four blind subagents of the Claude Code session | session | - |
| session_opus | Claude Opus 5.5, four blind subagents | session | - |
| session_fable | Claude Fable 5.1, four blind subagents | session | - |

The session arms saw only the anonymised packet (`export --to`, ids p001...; `idmap.json` maps them back): no labels,
no reading, no evidence. The pod answered the committed items of this folder with the same prompts and schemas.

## Accuracy on the 42 labelled items

Synthetic and loop items were drawn from places the reader gets wrong or the loop contests, so the rules arm is
scored on a sample biased against it; the frontier and pod arms are not.

| arm | all 42 | revision (12) | synthetic (30) | wall or notation (10) | opening type (13) | stair (9) | rooms (10) |
|---|---|---|---|---|---|---|---|
| rules | 34% | 45% | 30% | 40% | 46% | 22% | 25% |
| pod-qwen | 48% | 42% | 50% | 50% | 38% | 11% | 90% |
| pod-glm | 58% | 25% | 71% | 70% | 69% | 11% | 72% |
| pod-agent | 58% | 46% | 63% | 40% | 85% | 11% | 85% |
| session_sonnet | 71% | 67% | 73% | 60% | 62% | 78% | 90% |
| session_opus | 81% | 58% | 90% | 50% | 92% | 89% | 90% |
| session_fable | 81% | 75% | 83% | 50% | 92% | 89% | 90% |

## The 50 unlabelled items

44 of them (Q4 stacking is checked apart) have no truth. Where the three session arms agreed (32 items) their
answer is taken as a consensus, not as truth; the table counts how often each arm matches it. The 12 items where
they disagreed were graded by the coordinator (Fable 5.1) from the images (`coordinator_grades.py`, `grades.json`);
that grade shares the coordinator's own biases, so the session_fable column of the graded set is not independent.

| kind | consensus items | rules | qwen | glm | agent | sonnet | opus | fable |
|---|---|---|---|---|---|---|---|---|
| region_class | 12 | 7 | 9 | 9 | 9 | 12 | 12 | 12 |
| storey | 6 | 4 | 5 | 5 | 4 | 6 | 6 | 5 |
| same_or_two | 2 | 2 | 2 | 1 | 2 | 2 | 2 | 2 |
| wall_or_notation | 4 | 2 | 1 | 1 | 1 | 3 | 3 | 3 |
| opening_type | 5 | 3 | 1 | 2 | 1 | 4 | 4 | 5 |
| stair | 4 | 0 | 0 | 1 | 1 | 2 | 4 | 4 |
| completion | 5 | 4 | 2 | 1 | 3 | 4 | 5 | 5 |
| rooms | 5 | 0 | 2 | 2 | 1 | 4 | 5 | 4 |

Graded accuracy on the 12 disputed items: rules 38%, qwen 21%, glm 38%, agent 8%, sonnet 54%, opus 67%, fable 92%
(the last is self-graded, see above).

Q4 stacking anchor check (the share of named anchors that exist in the two plans' texts and block names): rules 17%,
qwen 40%, glm 27%, agent 53%, sonnet 17%, opus 35%, fable 16%. This measures whether an arm names drawn things, not
whether the stacking is right; the frontier arms wrote room names in their own words more often than the pod models.

## What the numbers say

1. A frontier model in the session reads the drawings far better than the rule reader on exactly the decisions the
   reader gets wrong: 81% against 34% on the labelled items; stairs 89% against 22%; rooms 90% against 25%; opening
   types 92% against 46%.
2. The open models on the pod sit in between (48 to 58%) and fail the stair question almost completely (11%): every
   pod model reads the up arrow wrong. They are not good enough to be the reader; they stay the pod's checkers.
3. Opus 5.5 and Fable 5.1 tie on the labelled items (81%); Fable is stronger on the user's revisions (75% vs 58%),
   Opus on the synthetic set (90% vs 83%). Sonnet 5.5 is a clear step down (71%), mainly on opening types (62%).
4. The one weak kind for every arm is wall or notation (50 to 60% for the frontier arms, 40 to 70% for the pod): the
   misses are the synthetic plans' thin single-line partitions, which run along a grid line in the crop, and real
   ramp or shaft edges. An image alone does not settle these; a reader with tools (layer, line weight, the line's
   neighbours) will. This is the phase 2 design, not a model limit.
5. The rule reader's stair arrow is systematically wrong (all three real winder stairs: it says the arrow points up
   the page when the drawn arrow points down). A phase 1 or 2 item.

## Recommendation for phase 2

Use Claude Opus 5.5 as the reasoning reader (the model that proposes region classes, storeys, stacking, wall or
notation, openings, stairs and completions from the drawing, through typed tools, in the Claude Code session before
the pod), with Fable 5.1 as the coordinator and judge of its proposals. Opus is the best independent score on this
set, is available as a subagent model, and leaves Fable free to grade without grading itself. Sonnet 5.5 can run the
cheap bulk questions (region class, storey, rooms: 90 to 100% agreement) when quota matters. The pod keeps the open
models as checkers only; nothing closed runs there.

## Caveats

- 42 labels only; the 12 revision labels are the user's screenshot corrections of earlier readings, so they are the
  hardest real cases. Four to five labelled items per kind for stairs and rooms: a one-item change moves a cell by
  10 points.
- The session arms answered through four subagents each (23 items per agent) with the Read tool's image preview;
  the pod answered through vLLM at 1568 px. Same images, different viewers.
- Two near-duplicate synthetic pairs remain (the `stair` and `upper` bases draw the same ground plan).
