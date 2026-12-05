# Milestone 15: the structure loop (5 Dec 2026, draft for the user)

User, 5 Dec 2026: "Do not focus on limited number of projects. We need bigger general improvements. We can think on a
loop that can run on several projects and visual AI models can find the mistakes and close the loop. We can use the AI
models in the POD."

## 1. What the loop is

One iteration, every time:

| step | where | what | cost |
|---|---|---|---|
| 1 read | CPU, here | every real project read fresh (the 20 of `projects/real*`, the regression set's reader, no AI answers), the reading check and the comparison sheets per level | about 1.5 h machine time, $0 |
| 2 ask | one pod | the vision model (`check.yaml models.agent`, Qwen3.8-27B-FP8, thinking off, temperature 0, strict JSON) answers the **closed** questions of RC15 about every level: the inventory of the plan (rooms, stairs, lifts, balconies, entrance, storey texts), the compare questions at numbered marks (is there a room here, is this a door or a window, is this wall at an angle, is there a balcony in front of this door), the plausibility of each floor's text, a second look at every low-confidence finding, and the judge question on every RC14 / RC17 / RC18 finding of the reading | 45-60 min, about $2.5 (RTX PRO 6000; worst case under $5: no `--over-5-ok`) |
| 3 cluster | CPU | every answer that contradicts the reading becomes a machine finding at a place in building metres, with the check's measured precision as its trust; the findings are clustered by **cause kind** across all projects (the reading's own decision kinds: gap kind, wall or notation, a room merged or split, a level left out or copied, a stair missed or false, an opening closed by the wall's lines ...), each kind with its count per project and its crops: the cause queue | $0 |
| 4 fix | CPU, one builder at a time, a reviewer after it | the top cause gets one general rule (never a project's patch), its test and its synthetic case; gates: the regression set, `score --gate` (the user's corrections and the synthetic truth), the sealed bench (115 real Swiss buildings with exact truth), the reading time | $0 |
| 5 measure | the next pod | the changed places are asked again (and a fixed sample of unchanged ones): a cause is closed when its findings are gone and no new finding of any kind appears at the changed places. "Findings removed" is the measure, never "edits made" (CLAUDE.md) | part of step 2 |

The user's reviews stay in the loop where they count most: a sample of the machine's findings per pod (one page, accept
or reject, as the furniture ranking page) calibrates each check's trust (the R9 ledger); a check above the threshold the
user sets is trusted to put its findings on the cause queue by itself. The vision model never draws geometry and never
edits the model: it finds; code decides, the gates keep.

## 2. Why this and not the open critic

| measured (results/critic) | number |
|---|---|
| the open "where does the model differ" call (6 Nov) | precision 0.08 on 271 findings, 9.8 findings a level, blind to the model image's legend |
| the closed checks (inventory, compare, plausibility, second look; round 2, 20 Nov) | 71 of 74 known errors found (66 of 73 after the C0008 rescoring), 11 false findings against the user's 25 marks |
| the text of the drawing's own items behind each question (21 Nov) | 810 of 1072 compare marks answered by the text alone; measured on a pod as an A/B arm |
| the RL LoRA (22-23 Nov) | did not ship: it learned our synthetic drawings (105 -> 117 of 117 held out, 64 -> 52 of 73 known errors) |

So the loop asks closed questions about marked places, with the drawing's text behind them, and trusts nothing it has
not measured. The gate stays the code truth (synthetic, the sealed bench) and the user's corrections; the vision model
widens the **recall** of what the loop sees on the real projects, where no truth exists.

## 3. What exists and what is missing

Exists: `critic prepare / ask / calibrate / store` with the checks (`critic_checks.py`), the second look, the judge
(`critic_judge.py`), the vector text (`vector_text.py`), the trust file (`models/critic_trust.json`), the pod job
(`scripts/jobs/critic.sh`), Argus' problem log and kinds (`wenart/audit/kinds.py`), the score gate, the regression set,
the sealed bench, the reading sheets, the correction store.

Missing (the first builder round, CPU only):

1. `python -m wenart.reading_check loop prepare --work DIR`: reads every real project (or takes the regress work
   folder), prepares one input set `loop` for all of them with every check on (inventory, compare with the text arm,
   plausibility, second look, judge of the reading's own findings), commits nothing but writes the set under
   `results/critic/inputs/loop/` as the pod needs it; a budget per level so the pod stays under 60 min (the round-2
   numbers: 189 calls in 342 s; about 110 levels x 5 calls, with chunks, fits).
2. `loop ingest --answers FILE`: the pod's answers to machine findings (`results/loop/<date>/findings.json`), each with
   project, level, place, element ids, kind, trust, the crop; stored also as `reading_check/critic.json` of each
   reading (the existing `store`).
3. `loop queue`: the cause clustering: a fixed table from (check, finding kind, the reading's decision record at that
   place) to a cause kind; counts per project; the top causes with 3 crops each; written to `results/loop/<date>/queue.md`
   and `.json`; a diff against the previous iteration (gone, new, still there).
4. The pod job: `scripts/jobs/critic.sh` with `CRITIC_SETS=loop` (no new job script); the runner's purpose line names
   the iteration.
5. Measures in `docs/progress.md` per iteration: findings per cause, per project; findings removed by the round's rule;
   false findings on the user's sample; pod minutes and dollars.

Built (round L1, 5 Dec 2026, `wenart/reading_check/loop.py`): items 1, 2, 3 and the table of item 5 (`loop prepare`,
`loop ingest`, `loop queue`; `docs/progress.md`). Item 4 stays one environment value. The pod run is the next step.

Rules kept: every finding carries evidence and trust; the vision model decides nothing; one builder at a time, a
reviewer after it; the gates of every round as before; no baseline `--update` without the user's acceptance; the
day cap $30 and the $5 action rule (a loop pod is under it).

## 4. Budget

Spent $501.68 of $1000 (5 Dec, 11:30 UTC); $4.05 of today's $30 used. A loop iteration costs about $2.5 of pod time;
two iterations a day fit the day cap with the structure pod the user may ask for renders.
