# Road plan: from an exact reader to a reasoning reader (8 Dec 2026)

User, 8 Dec 2026: "Think bigger, we need a major change on the solution of the problem, maybe we need to change the
initial rules we put into this project. We spend almost 3 months and structure renders are still terrible. Initially
we put the rule that no hallucination, but it might be time to allow some. I am not seeing any other way, investigate
deeply and come out with a road plan."

This is the coordinator's investigation and road plan. It replaces the narrower proposal of `docs/reading_alternative.md`
(which becomes one track of this plan, §5 phase 4). Nothing is built yet.

## 1. Where the project stands (measured 8 Dec 2026)

| fact | value |
|---|---|
| time and spend | 1 Oct to 8 Dec 2026; about $505 of GPU of the $1000; 430 commits; `docs/progress.md` 11,200 lines |
| real projects | 21 (20 DWG, 1 vector PDF); 12 pass the CPU pre-flight, 8 are "fix before a pod run" |
| what the vision loop finds against the current models (6 Dec, 17 real projects) | 1,472 contradictions, 918 open: slab 275, stair 207, opening type 84, rooms merged 72, no sense to a visitor 62, room missing 47, wall missing 43, opening missing 39, opening extra 35, wall extra 21, level missing 13 |
| the reader | 107,000 lines, 1,358 tuned thresholds, 96 rule switches, 18 reading rounds since 2 Nov; independent Swiss bench walls F1 0.75, unmoved over four checkpoints; stripped of layer names the real drawings read at 33 to 77 |
| the renders themselves | Cycles, PBR, library furniture: the look is acceptable (real10 interiors, real26 exterior). The renders are honest pictures of wrong models. |

What I looked at today with my own eyes:

- **real26** (the newest project, three fix rounds last week): the ground floor matches the drawing in the main, the
  first floor top-down is a credible flat; the faults are the stairs, the slabs and a few walls on no drawn line.
- **real14** (9 storeys, the sheet drawn twice): the sheets stage reads all 36 regions right (plans, sections,
  elevations, details, the duplicate set). What breaks is the two terrace floors: the +21.50 plan is a penthouse flat
  with a 125 m² common terrace, skylights and a wooden roof over the wings; the +24.00 plan is the roof terrace above
  it. The reader asked "two storeys or one drawn twice" (its rule answered right with a thin margin), placed the +21.50
  floor 3.92 m off (its anchors are arc sets; the plan has few arcs, but it shares the grid axes C, D, E, H with every
  floor below) and left 64 m of drawn wall unbuilt on the roof. I read the two plan images once and had both answers
  in seconds: two different levels, stacked by the shared grid and the shared stair.
- **the loop's crops**: a stair with its arrow misread (real14), a room without a slab, a door into the air. Each is a
  thing an architect completes without thinking.

The pattern across three months: the reader gets 85 to 95 percent of every project right, and the remaining 5 to 15
percent is what the user sees, because the pipeline refuses to guess the rest. A building with one floor 4 m off,
four open stairs and no slab under the terrace is not 90 percent good, it is wrong.

## 2. The founding rules, and which ones now hurt

| rule (CLAUDE.md, Oct 2026) | what it bought | what it costs now | verdict |
|---|---|---|---|
| **No hallucination: geometry only from the drawing; the AI never draws a wall, never gives coordinates; "needs review" where the sources are silent** | traceability, no invented rooms | the pipeline builds holes where a human would complete: open stairs (207 findings), missing slabs (275), unclosed outer walls, floors dropped or shifted; the critique loop can only remove, never add | **change**: hallucination allowed as a hypothesis (checked by code) and as a completion (labelled `inferred`), never as an override of a confirmed drawn line |
| **Open-weight models only** | licence safety, no vendor | the open VLMs on the pod are measured weak at plan reading (RC15 missing-wall precision 0.21; Qwen3-VL-8B 0.39 exact counts vs 0.51 frontier; ArchSIBench best open 62.5 vs 77.9 frontier, humans 85 to 89); the single biggest capability lever available is forbidden | **change for the reading and the judging**: a frontier model may read and decide; the renders, the furniture and the library stay open-source |
| **Deterministic code decides; rules per convention** | reproducible, testable | 107,000 lines that do not generalise (§1); every new drawing a new round | **change**: code measures and verifies; a model decides; rules remain as the draft and the fallback |
| **3D-first, exact geometry, AI polish off, polish may not change geometry** | measurable, consistent views | nothing looks good until everything is right; no graceful degradation | **relax**: polish on with a gate on walls and openings only; image-first as an A/B for interiors (user judges) |
| **Structure independent of vision (`g3_structure_without_vision`)** | no vision noise in walls | the model may not even say "this ring is a frame" | **drop** |
| **Two passes must agree / critique loop / every edit checked by code** | safety | none; this is what makes hallucination safe | **keep**, it is the verification half of the new principle |
| **Evidence per element, everything logged, user corrections become truth** | the user's review loop | none | **keep**, with new labels `hypothesis`, `completed_by_ai` |

## 3. The new principle: hypothesise, then verify

Today: *derive from the drawing by rules; where the rules fail, stop or leave a hole.*

Proposed: *a model reads the drawing like an architect and proposes the building (storeys, their stacking, which lines
are walls, where the stairs go, what is missing); code measures every proposal against the drawing's own geometry and
texts; what the drawing confirms is `from_documents`, what the drawing does not contradict is `inferred` and built,
what the drawing contradicts is rejected and the model is told why.* Nothing silent: every item still carries its
evidence, its label and the model that proposed it. The user's corrections keep their place as truth.

Hallucination, precisely: the model may **propose** anything; it may **complete** where the drawing is silent (a slab
under a room, a stair continuing to the storey its texts name, a roof, an outer wall closed along the drawn hull, a
storey from the section when its plan is missing); it may **not** move or delete a drawn line that the checks confirm.

The survey of 8 Dec 2026 (`docs/reading_alternative.md` §2) says what models can carry this: vision models, frontier
ones in particular, are good at what a sheet means (layout, titles, which region is which storey, what a symbol is)
and bad at coordinates. So the model decides and the code measures; the model never types coordinates, it points at
drawn things ("the walls of region r9 inside the grid C to H", "the stair at axes D/5") and code resolves them.

## 4. The options, compared

| option | what changes | expected effect on the 918 open findings | cost | time | rule changes |
|---|---|---|---|---|---|
| **A. Complete, don't refuse** (typed completions by code and the architect agent: slabs, stairs through their storeys, roofs, closed hulls, storeys from the section, levels never dropped, all `inferred`) | the end of the pipeline | slab 275 and stair 207 largely gone; levels 13; the buildings become walkable | CPU; 1 pod to look (≈ $4) | 1 to 2 weeks | no-hallucination rule |
| **B. The reasoning reader** (a strong VLM agent with tools reads every sheet: region class, storey, stacking, repeats, wall or notation, stair kind; the rule reader's output is its draft; code verifies) | the decisions of the sheets stage and the structure | the sheet-level classes (real11, 12, 13, 14, 19, 26) and the opening-type, room-merged and wall-missing classes; the biggest lever | API: about $2 to $4 per full read of a project at Opus 5.5 prices ($4 / $20 per million tokens; a project is 30 to 60 region images plus zooms); open-weight fallback on the pod | 2 to 4 weeks | no-hallucination, open-weight-only, structure-without-vision |
| **C. Looks: polish on, image-first A/B** | the renders | none on the structure; large on how the renders feel | 2 to 3 pods (≈ $12) | 1 to 2 weeks | polish off, geometry gate |
| **D. A review step before the pod** (the reader's questions to the user, with images; 5 minutes per project) | the workflow | the last percent: whatever the model and the code still get wrong | none | 1 week | none (it exists in part: screenshot corrections) |
| **E. The learned labeller** (`docs/reading_alternative.md`) | the wall and opening reading | wall missing/extra, opening type; long-term replacement of the thresholds | 3 to 4 pods (≈ $35) | 2 to 3 weeks of rounds, plus data | structure-without-vision |
| **F. Keep writing rules** | nothing | one class per round; the independent bench did not move in four checkpoints | pods per round | open-ended | none |

A, B and D together are the major change. C is cheap and the user has been waiting for better-looking renders. E stays
as the long-term track, fed by the readings the reasoning reader accepts. F is what we stop doing.

## 5. The road plan

**Phase 0, this week: decisions and the bake-off.**
The user decides §7. Then one measured test before building anything: the 8 "fix" projects' open questions and the
loop's top finding classes (about 60 questions with their plan images, the rule reader's answer and the user's
corrections where they exist) are answered by (a) the rules as they are, (b) the open models on the pod (Qwen3-VL-8B,
GLM-4.6V, the 27B agent model), (c) a frontier model through its API. Scored by the user's corrections and by eye.
Cost: one pod (≈ $4), API about $20. Gate: the model to use in phase 2 is the one that wins; if no model beats the rules,
phase 2 is not started and the plan is A, C, D and E.

**Phase 1, weeks 1 to 2: complete, don't refuse (option A).**
General rules of the pipeline, built by the builder and reviewer loop as before: a slab under every room, balcony and
terrace; a stair that the texts or the storeys need continues through every storey it serves (its geometry from the
drawn flight, its arrival inferred); a roof over the top storey; the outer hull closed along the drawn lines where a
gap is unexplained; a storey missing from the plans built from the section or the typical floor; no level ever dropped
(already the rule, but now with a built floor); a door above the ground gets what it steps onto. Each item
`inferred` with its reason and the model or rule that completed it. Gate: the pre-flight builds 20 of 20 with 0 open
stairs and 0 missing slabs, no project worse; one structure pod to look.

**Phase 2, weeks 2 to 4: the reasoning reader (option B).**
An agent session per project with typed tools: see the sheet, zoom a region, list and render layers, read the rule
reader's draft (regions, levels, walls, stairs), measure (distance, area, text at a place), propose (region class,
storey name and elevation, "repeat of region k", stacking anchor, "this line set is a wall / a notation / a frame",
stair from storey to storey, a completion). Code verifies each proposal against the drawing and the self-check (units,
titles, area texts, closure, stacking) and tells the agent what failed. The agent's accepted reading replaces the rule
reader's decisions; the rule reader stays as the draft and as the measuring instrument. The frontier model if the user
allows it and the bake-off confirms it, else the best open model. Gate: the loop's open findings per project fall by
more than half; the 8 fix projects are ready; no project's reading worse on the regress set and the user's corrections.

**Phase 3, weeks 4 to 6: the looks (option C).**
AI polish on with a gate on walls and openings only (furniture may drift within its footprint); an image-first A/B on
two projects' interiors for the user to judge against Cycles; exterior completion (roof, site, terrain) by the same
completion rules. Two or three pods.

**Phase 4, from week 2, ongoing: the review step and the learned track (options D and E).**
The reasoning reader writes its questions to the user as a short page with images before every pod run; the user's
answers are corrections (truth) as today. The accepted readings feed the labeller's training set; the labeller is
trained when the set is large enough to beat the rules on the sealed Swiss set (`docs/reading_alternative.md` §4).

**Budget for the whole plan:** pods about $60; frontier API about $150 to $250 for the rest of the PoC (about 60 full
reads at $2 to $4 each plus the bake-off); within the $495 left if the API is paid from the same budget, which the user
decides.

## 6. Risks

- **Plausible but wrong.** A completed slab or a hypothesised storey can be wrong in a way the drawing did not forbid.
  Mitigation: every completion is labelled and listed in the report and on the review page; the user's corrections
  keep their weight; the structure-only pod stays the place to look before full renders.
- **A closed model in the loop.** The drawings go to a third party's API: the user decides whether the clients'
  drawings may be sent. Keep the open-weight path on the pod as the fallback, measured in the bake-off, so the pipeline
  never depends on one vendor. Verify model ids and prices against the price list when the key is set up; the key goes
  into the environment's secrets (never the chat, never the repo), and the API host must be on the proxy allow-list
  (`docs/setup.md` 4.1; the reachability was not tested in this session).
- **Cost per project.** $2 to $4 per read is small against a pod hour, but an agent that loops can spend more: a token
  budget per session and a cap per project.
- **Three months of rules.** They are not wasted: they are the draft the agent corrects and the instrument that
  measures its proposals. Nothing is deleted; the rule-only path stays behind a switch.

## 7. Decisions asked of the user

1. **Hallucination**: allow the model to hypothesise (checked by code) and to complete where the drawing is silent
   (labelled `inferred`), never to override a confirmed drawn line. Yes / no.
2. **A frontier model for the reading and the judging** (not for renders, furniture or the library), with the
   clients' drawings sent to its API. Yes / no / only after the bake-off.
3. **The order**: phase 0 bake-off, then phase 1 (complete) and phase 2 (reasoning reader) in parallel, phase 3 (looks)
   after; or looks first.
4. **Budget**: API spend from the project's $1000, about $150 to $250 for the rest of the PoC.

If 1 is yes and 2 is no, the plan is still worth doing with the open models: phases 1, 3 and 4 do not need the frontier
model, and phase 2 runs on the pod's 27B agent and Qwen3-VL with lower expectations, measured in the bake-off.
