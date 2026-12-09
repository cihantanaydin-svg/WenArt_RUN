"""The AI architect on the pod (user request of 25 Oct 2026: "ai on the pod needs to be clever and able to answer
the questions and make modifications accordingly").

What: ``answer_open(project_out, model)`` asks the architect's questions about the building the build will make
(``building_final.json``; ``build.prepare`` asks them, ``wenart/blender/architect.py``), sends the open ones the
user has not answered to the agent model in batches (``BATCH``; the major ones first, at most ``MAX_QUESTIONS``) and
lets it pick one choice of each question's options, or ``ask_user`` (strict JSON schema, temperature 0, the facts of
the element in the prompt). Code carries the picks out on a copy of the building and asks every question again (the
dry re-check): a pick is accepted only when its question is settled (no longer open, its action carried out) and no
major question opened that was not open before. ``keep`` settles a minor question only: a major one needs a change
or the user. The accepted answers go to ``orchestrator/architect_answers.json`` (``by: ai``, the model, the reason);
the build reads them beside the building (``architect_actions.answers_for_build``, through the build brief, so they
enter the build fingerprint) and carries them out; the user's answers always win. Every pick, accepted or refused
with the reason, is logged in ``orchestrator/architect_ai.json`` and ``architect_ai.md``.

Why: CLAUDE.md: the AI never edits geometry by hand; it chooses, code carries out, and "findings removed" (here:
questions settled) is the measure, checked by code. The user answers the questions the AI leaves open.

26 Oct 2026 (user: "make the AI architect a lot more smart and let it take decisions more"):

- **Retries with the reason**: a pick code refuses (it could not be done, it left the question open, it opened a
  major question) is put to the model again with what it tried and why it failed, and the choices left
  (``RETRIES`` more times); the architect's own chains (``architect.chain_of``) settle what it still leaves open.
- **It looks at the model** (``look``): after the first build, each floor's labelled top-down view of the 3D model
  (``renders/top_<level>_plan.jpg``, ceilings off) goes to the model with the floor's rooms, openings and pieces, its
  open questions, the architect's major default decisions (the AI may choose another option of that question; its
  answer wins over the default), and the typed actions it may take on any element of the floor (``LOOK_ACTIONS``:
  a door into the air becomes a window, a window between rooms a borrowed-light window, a wrong room type ...).
  A decision of its own is ``AI.<action>:<element>``; code carries it out like an answer.
- **Nothing new breaks**: every pick and decision is accepted only when it was carried out, its question (if any)
  is settled, no major question opened that was not open, and the review of the 3D model
  (``wenart.blender.model_review``) finds no more failures in any check than before (``_verdicts``).
"""
from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Callable, Optional

from wenart.agent import log as LG
from wenart.blender import architect_actions as AA

BATCH = 12
MAX_QUESTIONS = 80
RETRIES = 2                     # a refused pick is asked again this many times, with the reason and the choices left
LOOK_MAX_ITEMS = 60             # questions and decisions per floor put to the model in the look
LOOK_LINES = 90                 # facts lines per floor (rooms, openings, pieces)
AI_RULE = "AI"                  # the key prefix of the AI's own decisions: ``AI.<action>:<element>``
# The actions the AI may take on an element of its own (``look``): element kind -> actions. Never on a drawn piece's
# existence (CLAUDE.md: a drawn piece is removed only when clearly not furniture: the agent's tools judge that).
LOOK_ACTIONS = {
    "opening": ("door_to_window", "french_window", "door_landing", "raise_sill", "widen_door", "interior_glazing", "high_window",
                "pass_through", "gap_to_door", "window_to_door", "snap_threshold",
                # 29 Oct 2026: a bathroom window over a basin (H2)
                "basin_sill",
                # 27 Nov 2026 (R17 c): a window between two rooms with no window evidence read again as a passage
                "window_to_passage"),
    "room": ("retype_room", "enlarge_windows"),
    "piece": ("move_piece", "mount_fixture", "remove_piece",
              # 27 Oct 2026: a stair whose assumed reading is cut off from its floor is read the other way
              "flip_stair",
              # 29 Oct 2026: a blocked door front turned to its free side (F4); a basin to a solid wall (H2)
              "free_front", "clear_front", "clear_basin"),
    # 27 Oct 2026: an outdoor space (site.outdoor_spaces): a guard on an open edge, a roof over a covered kind
    "space": ("guard_edge", "cover_space"),
}
TOPDOWN = "renders/top_{level}_plan.jpg"
LOOK_JSON = "architect_look.json"
LOOK_MD = "architect_look.md"
ASK_USER = "ask_user"
FINAL_BUILDING = "building_final.json"
ANSWERS_JSON = "architect_answers.json"
LOG_JSON = "architect_ai.json"
LOG_MD = "architect_ai.md"
SYSTEM = (
    "You are the architect of this house, reviewing its plan before it is built and rendered. Each question names "
    "one element (a room, a window, a door, a wall, a piece of furniture, a tree, a terrace), what the code found, "
    "and the choices that would settle it; code carries your choice out and checks it.\n"
    "Rules:\n"
    "- Choose exactly one of the question's choices, or \"ask_user\" when the facts do not show which is right.\n"
    "- A major question is settled only by a change; never answer it with a keep choice.\n"
    "- Choose a keep choice for a minor question when the drawing is plausible as it is (a separate kitchen, a "
    "thin wall onto a roof terrace, a planter on a terrace).\n"
    "- A window that sits between two rooms is almost always a reading error when the darker room has no other "
    "window: move it to that room's outer wall; when it cannot move, keep it as a borrowed-light window (clear glass "
    "between dry rooms, a high window into a bathroom). A habitable room with too little glass gets larger windows.\n"
    "- Not every opening inside the house needs a door or a window: a passage drawn with no leaf and no swing arc "
    "stays open (a door only into a bathroom, a WC or a bedroom); never a second door beside the door that already "
    "joins two rooms; a guard only over a drop.\n"
    "- Base every choice on the facts given, never on a guess; the reason is one sentence naming the deciding fact.")


def system_prompt() -> str:
    """``SYSTEM`` and what the user taught us (``architect_lessons.prompt_text``; 25 Oct 2026)."""
    from wenart.blender import architect_lessons as LS

    extra = LS.prompt_text()
    return SYSTEM + ("\n" + extra if extra else "")


def schema(keys: list[str], choices: list[str]) -> dict:
    return {"type": "object", "additionalProperties": False, "required": ["answers"],
            "properties": {"answers": {"type": "array", "items": {
                "type": "object", "additionalProperties": False, "required": ["key", "choice", "reason"],
                "properties": {"key": {"type": "string", "enum": keys},
                               "choice": {"type": "string", "enum": sorted(set(choices) | {ASK_USER})},
                               "reason": {"type": "string", "minLength": 3}}}}}}


def facts(building: dict, plan: AA.Plan, element: str) -> dict:
    """What the model needs to know about an element (pure): its kind, size and neighbours."""
    if element in plan.room:
        r = plan.room[element]
        glass, wins = AA.outside_glass(plan, element)
        from wenart.ingest import room_names as RN    # 28 Nov 2026 (ROOMS-2): a role name is no label of the plan
        return {"kind": "room", "type": r.get("room_type"), "label": RN.label_of(r) or r.get("name"),
                **({"role_name": r.get("label")} if r.get("label_role") else {}),
                "level": r.get("level_id"), "area_m2": round(AA.room_area(r), 1),
                "ceiling_m": round(plan.ceiling(r.get("level_id")), 2), "outside_glass_m2": round(glass, 2),
                "outside_windows": [w["id"] for w in wins]}
    if element in plan.openings:
        o = plan.openings[element]
        sides = AA.window_sides(plan, o)
        w = plan.walls.get(o.get("wall_id")) or {}
        return {"kind": o.get("type"), "level": o.get("level_id"), "width_m": o.get("width"),
                "height_m": o.get("height"), "sill_m": o.get("sill_height"), "wall": w.get("id"),
                "wall_thickness_m": w.get("thickness"),
                "sides": [{"room": r["id"], "type": r.get("room_type")} if r else "outside" for r in sides]}
    if element in plan.walls:
        w = plan.walls[element]
        return {"kind": "wall", "level": w.get("level_id"), "thickness_m": w.get("thickness"),
                "length_m": round(plan.axis(w)[2], 2), "flagged_exterior_in_drawing": w.get("exterior")}
    piece = next((f for f in building.get("furniture") or [] if f.get("id") == element), None)
    if piece is not None:
        return {"kind": "furniture", "type": piece.get("type"), "room": piece.get("room_id"),
                "size_m": (piece.get("footprint") or {}).get("size"), "source": piece.get("source")}
    return {"kind": "other", "id": element}


def open_questions(record: dict, answered: set) -> list[dict]:
    """The open points of a review record the user and the AI have not answered, major first, as
    ``{"key", "rule", "severity", "found", "ask", "why", "options", "where"}``."""
    out = []
    for q in record.get("questions") or []:
        for a in q["answers"]:
            key = f"{q['id']}:{a['element']}"
            # 31 Oct 2026: a reading problem (C1: more than half of the rooms unreached, ``architect.circulation``) is
            # logged for the reading and the user, never closed by a pick
            # 27 Nov 2026 (R02, UL396): a point whose earlier answer is stale (``for_ai``) is asked again
            if not a.get("open") or (key in answered and not a.get("for_ai")) or not a.get("options") \
                    or a.get("reading_problem"):
                continue
            out.append({"key": key, "rule": q["id"], "topic": q["topic"], "severity": q.get("severity", "minor"),
                        "found": a["found"], "ask": a.get("ask"), "why": q.get("why"), "element": a["element"],
                        "options": a["options"], "where": a.get("where"),
                        **({"signature": a["signature"]} if a.get("signature") else {}),
                        **({"stale_answers": list(a["stale_answers"])} if a.get("stale_answers") else {})})
    out.sort(key=lambda x: (x["severity"] != "major", x["rule"], str(x["element"])))
    return out


def prompt(batch: list[dict], building: dict, plan: AA.Plan, tried: Optional[dict] = None) -> str:
    """The questions of a batch with their choices and the element's facts; ``tried`` (``{key: [(choice, why)]}``,
    26 Oct 2026): the picks code refused, with the reason, left out of the choices."""
    tried = tried or {}
    items = []
    for q in batch:
        gone = {c for c, _why in tried.get(q["key"], [])}
        item = {"key": q["key"], "severity": q["severity"], "topic": q["topic"], "found": q["found"],
                "question": q["ask"], "why_it_matters": q["why"],
                "choices": [{"choice": o["choice"], "means": o["label"]} for o in q["options"]
                            if not (q["severity"] == "major" and o["id"] == "keep") and o["choice"] not in gone],
                "facts": facts(building, plan, q["element"])}
        if tried.get(q["key"]):
            item["tried_and_refused"] = [{"choice": c, "why": why} for c, why in tried[q["key"]]]
        if q.get("stale_answers"):
            item["earlier_answer_stale"] = stale_facts(q)
        items.append(item)
    head = "Answer each question with one of its choices (or \"ask_user\")"
    if tried:
        head += ("; a question with \"tried_and_refused\" was answered before and code could not carry that out or "
                 "it broke something (the reason is given): choose another of its choices")
    if any(q.get("stale_answers") for q in batch):
        head += ("; a question with \"earlier_answer_stale\" had an answer on an earlier reading of the plan that no "
                 "longer fits this element (the reason is given): decide again from the facts of this reading")
    return head + ":\n" + json.dumps(items, indent=1, ensure_ascii=False)


SEEDS_MAX = 8                   # buildings whose first default search is kept (prep_of)
_SEEDS: dict = {}


SEED_PATH: Optional[Path] = None   # the project's seed file (build.SEED_FILE), set by answer_open / look / Argus
# 30 Nov 2026 (round 5c-A, A6, lesson UL578): the style family the project's builds use (``build.style_family_of`` of
# ``<project_out>/style.json``, set with the seed file): the AI architect plans with it, so the style rules W5, D7, D8
# and D9 are raised in its plans as in the build and the build no longer raises what the plan could have avoided
STYLE_FAMILY: Optional[str] = None


def use_seed_file(project_out) -> None:
    """2 Nov 2026: the default searches of ``project_out``'s building are read from and kept in its seed file (the
    builds use the same file)."""
    from wenart.blender import build as BU

    set_plan_context({"seed_path": str(Path(project_out) / BU.SEED_FILE),
                      "style_family": BU.style_family_of(Path(project_out) / "style.json"),
                      # 27 Nov 2026 (round 3b, item 1): the answer-free default chains of the replay gate, beside the
                      # building too
                      "raised_path": str(Path(project_out) / BU.RAISED_FILE)})


# 30 Nov 2026 (round 5c-A review, D1, lesson UL576; the reviewer's spawn probe: the parent planned with "modern" and its
# seed, a spawned check worker with no family and another seed key): what a plan of the AI architect depends on beyond
# its arguments (the seed file, the style family, the replay gate's chain file) is one context; ``use_seed_file`` sets it
# in this process and in the environment (``PLAN_CONTEXT_ENV``, inherited by every process this one starts), and the
# parallel checks pass it to their spawned workers (``_par_init``), so a worker plans exactly as its parent.
PLAN_CONTEXT_ENV = "WENART_ARCHITECT_PLAN_CONTEXT"


def plan_context() -> dict:
    """The plan context of this process: ``{"seed_path", "style_family", "raised_path"}`` (strings or None)."""
    from wenart.blender import build as BU

    return {"seed_path": str(SEED_PATH) if SEED_PATH is not None else None, "style_family": STYLE_FAMILY,
            "raised_path": str(BU.RAISED_PATH) if BU.RAISED_PATH is not None else None}


def set_plan_context(ctx: Optional[dict]) -> None:
    """Sets the plan context (``plan_context``) in this process and in the environment its children inherit."""
    import os

    global SEED_PATH, STYLE_FAMILY
    from wenart.blender import build as BU

    ctx = dict(ctx or {})
    SEED_PATH = Path(ctx["seed_path"]) if ctx.get("seed_path") else None
    STYLE_FAMILY = ctx.get("style_family") or None
    BU.RAISED_PATH = Path(ctx["raised_path"]) if ctx.get("raised_path") else None
    os.environ[PLAN_CONTEXT_ENV] = json.dumps(plan_context())


def _context_from_env() -> Optional[dict]:
    import os

    try:
        ctx = json.loads(os.environ.get(PLAN_CONTEXT_ENV) or "null")
    except ValueError:
        return None
    return ctx if isinstance(ctx, dict) else None


def _seed_key(building: dict, brief: Optional[dict]) -> str:
    from wenart.blender import build as BU

    return BU.seed_key(building, brief, "base", STYLE_FAMILY)


def prep_of(building: dict, brief: Optional[dict], ai_answers: dict) -> dict:
    """``build.prepare`` of ``building`` with the AI's answers in (``agent_overrides.architect``; the user's answers
    come in through the brief or the project file and win). Pure.

    2 Nov 2026 (real10 run 20261102-063705-full: the answers' checks and the floor looks took 168 min, each check a
    full default search of 7 min): the first default search of a building (its defaults and the refused ones) is kept
    and seeds the later plans of the same building with other answers (``architect_defaults`` /
    ``architect_refused_defaults``: ``build.prepare`` then only looks for the defaults those answers open)."""
    from wenart.blender import build as BU

    trial = copy.deepcopy(building)
    trial.setdefault("agent_overrides", {})
    trial["agent_overrides"] = dict(trial["agent_overrides"] or {}, architect=dict(ai_answers))
    # 27 Nov 2026 (round 3b, item 7): the AI architect's own plan: a stale answer's point waits for the AI (the build
    # falls back to its safe default when the AI does not decide it)
    trial[BU.AI_SESSION_KEY] = True
    key = _seed_key(building, brief)
    seed = _SEEDS.get(key)
    if seed is None and SEED_PATH is not None:
        disk = BU.load_seed(SEED_PATH, key)
        if disk is not None:
            seed = _SEEDS[key] = {"defaults": disk["defaults"], "refused": disk.get("refused") or {}}
    if seed is not None and not trial.get("architect_defaults"):
        trial["architect_defaults"] = copy.deepcopy(seed["defaults"])
        trial["architect_refused_defaults"] = copy.deepcopy(seed["refused"])
    prep = BU.prepare(trial, "base", brief, style_family=STYLE_FAMILY)
    if seed is None:
        if len(_SEEDS) >= SEEDS_MAX:
            _SEEDS.pop(next(iter(_SEEDS)))
        _SEEDS[key] = {"defaults": copy.deepcopy(prep.get("architect_defaults") or {}),
                       "refused": copy.deepcopy(prep.get("architect_refused_defaults") or {})}
        if SEED_PATH is not None:
            BU.save_seed(SEED_PATH, key, _SEEDS[key]["defaults"], _SEEDS[key]["refused"])
    return prep


def review_of(building: dict, brief: Optional[dict], ai_answers: dict) -> dict:
    """The architect's review of ``building`` with the AI's answers in (``prep_of``). Pure."""
    return prep_of(building, brief, ai_answers)["architect"]


def model_counts(prep: dict) -> dict:
    """26 Oct 2026: the failures per check of the review of the model the plan would build
    (``model_review.review`` on ``prep["building"]``; the checks that need the scene are left out). Never raises."""
    try:
        from wenart.blender import model_review as MR

        rec = MR.review(prep["building"], None, prep)
    except Exception:  # noqa: BLE001 - no measure: nothing is refused for it
        return {}
    return {k: int(v.get("failed") or 0) for k, v in (rec.get("checks") or {}).items() if v.get("status") == "ok"}


def _worse(before: dict, after: dict) -> list[str]:
    return [f"{k} {before[k]} -> {after[k]}" for k in sorted(after) if k in before and after[k] > before[k]]


def set_gaps(prep: dict) -> set:
    """26 Oct 2026: ``{(room id, message)}`` of the rooms that miss a piece of their set on the plan the build would
    make (the group checks' completeness findings: G9 a kitchen without its sink / hob / fridge, G10 a bathroom without
    its toilet, basin, shower or bath; ``furniture.group_checks``). Never raises (an empty set when it cannot tell)."""
    try:
        from wenart.furniture import group_checks as GC

        res = GC.check_building(prep["building"])
    except Exception:  # noqa: BLE001 - no measure: nothing is refused for it
        return set()
    return {(v["room_id"], v["message"]) for vs in res["rooms"].values() for v in vs
            if v.get("check") in SET_CHECKS and v.get("target") == v.get("room_id")
            and (v.get("metrics") or {}).get("missing")}


SET_CHECKS = ("G9", "G10")


def _verdicts(building: dict, brief: Optional[dict], accepted: dict, candidates: dict, base_prep: dict,
              groups: Optional[list] = None) -> dict:
    """``{key: (ok, why)}`` for ``candidates`` on top of ``accepted`` (module docstring "nothing new breaks"): carried
    out (and its question settled), no major question opened, the model review no worse, and (26 Oct 2026, real06:
    the AI removed the main bathroom's only shower, "the bathroom already has a shower" being the shower room's) no
    room loses a piece of its set (``set_gaps``). When the candidates together break something, each is checked on its
    own; ``groups`` (2 Nov 2026): lists of keys checked together then (a typical floor's answer with its copies)."""
    before = (_open_keys(base_prep["architect"], "major"), model_counts(base_prep), set_gaps(base_prep))

    def judge(prep: dict, keys) -> dict:
        return _judge(prep, keys, before)

    together = judge(prep_of(building, brief, dict(accepted, **candidates)), candidates)
    if len(candidates) == 1 or all(ok for ok, _why in together.values()) or \
            not any(why.startswith(("opened", "the model review", "a room loses")) for _ok, why in together.values()):
        return together
    out = {}
    grouped = [[k for k in g if k in candidates] for g in groups or []]
    seen = {k for g in grouped for k in g}
    units = [g for g in grouped if g] + [[k] for k in candidates if k not in seen]
    workers = check_workers()
    if workers >= 3 and len(units) > 1:
        # 2 Nov 2026 (user OK: "implement the optimizations 1-3"): on the pod (24 CPU threads, the checks single-
        # threaded) every unit is judged on its own at once in parallel processes; halving below when that fails
        try:
            return _parallel_units(units, building, brief, accepted, candidates, before, workers)
        except Exception:  # noqa: BLE001 - any process error: the halving judges them here
            out = {}

    # 2 Nov 2026 (real10: one plan and model review a unit, 12 and more a batch): the units are judged in halves; a
    # half whose candidates hold together (or fail only on their own settling) is taken as judged, else split again
    def visit(part: list) -> None:
        if not part:
            return
        keys = [k for u in part for k in u]
        res = judge(prep_of(building, brief, dict(accepted, **{k: candidates[k] for k in keys})), keys)
        cross = any(why.startswith(("opened", "the model review", "a room loses")) for _ok, why in res.values())
        if len(part) == 1 or not cross:
            out.update(res)
            return
        mid = len(part) // 2
        visit(part[:mid])
        visit(part[mid:])

    mid = len(units) // 2
    visit(units[:mid])
    visit(units[mid:])
    return out


def _judge(prep: dict, keys, before: tuple) -> dict:
    """``{key: (ok, why)}`` of ``keys`` on ``prep`` against ``before`` (the open majors, the model review's counts and
    the set gaps of the plan before; ``_verdicts``)."""
    majors_before, counts_before, gaps_before = before
    out = {}
    new_majors = _open_keys(prep["architect"], "major") - majors_before - set(keys)
    worse = _worse(counts_before, model_counts(prep)) if counts_before else []
    new_gaps = sorted(set_gaps(prep) - gaps_before)
    for key in keys:
        ok, why = settled(prep["architect"], key)
        if ok and new_majors:
            ok, why = False, f"opened {', '.join(sorted(new_majors))}"
        elif ok and worse:
            ok, why = False, f"the model review finds more: {'; '.join(worse)}"
        elif ok and new_gaps:
            ok, why = False, "a room loses a piece of its set: " + "; ".join(f"{r}: {m}" for r, m in new_gaps)
        out[key] = (ok, why)
    return out


CHECK_WORKERS_MAX = 8           # parallel check processes at most (each holds a copy of the building and its plans)
_PAR: dict = {}


def check_workers() -> int:
    """The parallel processes for the checks (2 Nov 2026): ``WENART_CHECK_WORKERS``, else the pod's CPU thread budget
    (``WENART_CPU_THREADS``, exported by ``scripts/jobs/full.sh``), at most ``CHECK_WORKERS_MAX``; 1 (no processes)
    without either (this session, the tests)."""
    import os

    for name in ("WENART_CHECK_WORKERS", "WENART_CPU_THREADS"):
        try:
            n = int(os.environ.get(name) or 0)
        except ValueError:
            n = 0
        if n > 0:
            return max(1, min(n, CHECK_WORKERS_MAX))
    return 1


def _par_init(building: dict, brief, accepted: dict, candidates: dict, before: tuple, seeds: dict,
              raised: Optional[dict] = None, context: Optional[dict] = None) -> None:
    # round 5c-A review (D1): the parent's plan context (seed file, style family, chain file), else the one the parent
    # left in the environment the spawned worker inherited
    ctx = context if context is not None else _context_from_env()
    if ctx is not None:
        set_plan_context(ctx)
    _PAR.update(building=building, brief=brief, accepted=accepted, candidates=candidates, before=before)
    _SEEDS.update(seeds)
    if raised:                                   # 27 Nov 2026 (R02): the answer-free reviews (build.raised_review)
        from wenart.blender import build as BU
        BU._RAISED.update(raised)


def _par_unit(keys: list) -> dict:
    b = _PAR
    prep = prep_of(b["building"], b["brief"], dict(b["accepted"], **{k: b["candidates"][k] for k in keys}))
    return _judge(prep, keys, b["before"])


def _parallel_units(units: list, building: dict, brief, accepted: dict, candidates: dict, before: tuple,
                    workers: int) -> dict:
    """Every unit judged on its own (``_judge``), ``workers`` processes at once (spawned: no fork of a process with
    threads; each gets the building, the answers and this building's default-search seed once)."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor

    from wenart.blender import build as BU

    seeds = {k: v for k, v in _SEEDS.items() if k == _seed_key(building, brief)}
    out: dict = {}
    with ProcessPoolExecutor(max_workers=min(workers, len(units)), mp_context=mp.get_context("spawn"),
                             initializer=_par_init,
                             initargs=(building, brief, accepted, candidates, before, seeds,
                                       dict(BU._RAISED), plan_context())) as ex:
        for res in ex.map(_par_unit, units):
            out.update(res)
    return out


def _open_keys(record: dict, severity: Optional[str] = None) -> set:
    return {f"{q['id']}:{a['element']}" for q in record.get("questions") or [] for a in q["answers"]
            if a.get("open") and (severity is None or q.get("severity") == severity)}


def settled(record: dict, key: str) -> tuple[bool, str]:
    """Whether the answer ``key`` was carried out and its question is no longer open (an AI decision of its own,
    ``AI.<action>:<element>``, has no question: it must have changed something)."""
    rec = next((r for r in record.get("applied") or [] if r["key"] == key), None)
    if rec is None:
        return False, "the answer was not carried out"
    if not rec.get("ok"):
        return False, f"could not be done: {rec.get('change')}"
    if key.startswith(AI_RULE + ".") and not rec.get("change"):
        return False, "it changed nothing"
    if key in _open_keys(record):
        return False, "the question is still open after the change"
    return True, rec.get("change") or "settled"


def answer_open(project_out, model, *, brief: Optional[dict] = None, building_name: str = FINAL_BUILDING,
                max_questions: int = MAX_QUESTIONS, batch: int = BATCH, time_ok: Callable[[], bool] = lambda: True,
                out: Callable[[str], None] = print, retries: int = RETRIES) -> dict:
    """Answer the open architect questions of ``project_out``'s building (module docstring). Returns the log record
    ``{"asked", "accepted", "refused", "ask_user", "entries", "seconds"}``; writes the answers and the logs. A refused
    pick is asked again ``retries`` times with the reason (26 Oct 2026)."""
    t0 = time.time()
    project_out = Path(project_out)
    use_seed_file(project_out)
    building = json.loads((project_out / building_name).read_text(encoding="utf-8"))
    odir = LG.orchestrator_dir(project_out)
    accepted = dict(_saved_answers(odir))
    base_prep = prep_of(building, brief, accepted)
    base = base_prep["architect"]
    stale_before = stale_records(base)
    user_keys = {r["key"] for r in base.get("applied") or [] if r.get("by", "user") == "user" and not r.get("stale")}
    answered = (set(accepted) | user_keys) - for_ai_keys(base) - {r["key"] for r in stale_before}
    todo, copies = typical_questions(building, open_questions(base, answered))
    todo = todo[:max_questions]
    plan = AA.Plan(copy.deepcopy(building))
    entries: dict = {}
    model_name = getattr(model, "model", "")
    for k in range(0, len(todo), batch):
        part = todo[k:k + batch]
        tried: dict = {}
        pending = list(part)
        for attempt in range(1 + max(0, int(retries))):
            if not pending:
                break
            if not time_ok():
                out(f"architect AI: time is up after {k} of {len(todo)} question(s)")
                break
            base_prep = _ask_round(model, pending, building, brief, plan, accepted, base_prep, entries, tried,
                                   call_id=f"architect_{k // batch + 1}" + (f"_retry{attempt}" if attempt else ""),
                                   model_name=model_name, copies=copies)
            pending = _retry_list(pending, entries, tried, base_prep["architect"])
        out(f"architect AI: batch {k // batch + 1}: {sum(1 for q in part if entries.get(q['key'], {}).get('verdict') == 'accepted')} "
            f"of {len(part)} answer(s) accepted")
    rows = list(entries.values())
    rec = {"asked": len(todo), "copies": sum(len(v) for v in copies.values()),
           "accepted": sum(1 for e in rows if e["verdict"] == "accepted"),
           "refused": sum(1 for e in rows if e["verdict"] == "refused"),
           "ask_user": sum(1 for e in rows if e["verdict"] in ("ask_user", "no_answer")),
           "retried": sum(1 for e in rows if len(e.get("attempts") or []) > 1),
           "open_after": base_prep["architect"].get("open"), "model": model_name, "entries": rows,
           "stale": stale_log(stale_before, accepted, base_prep["architect"]),
           "seconds": round(time.time() - t0, 1)}
    _save_answers(odir, accepted)
    LG.write_json_atomic(odir / LOG_JSON, rec)
    (odir / LOG_MD).write_text(report_md(rec), encoding="utf-8")
    rec["review"] = base_prep["architect"]  # not logged: the architect's review after the answers (lessons check)
    return rec


def _saved_answers(odir: Path) -> dict:
    if (odir / ANSWERS_JSON).is_file():
        return (json.loads((odir / ANSWERS_JSON).read_text(encoding="utf-8")) or {}).get("answers") or {}
    return {}


def _save_answers(odir: Path, accepted: dict) -> None:
    LG.write_json_atomic(odir / ANSWERS_JSON, {"_note": "the AI architect's accepted answers (wenart/agent/"
                                               "architect_ai.py); the user's answers in the project folder win",
                                               "answers": accepted})


def _answer(opt: dict, reason: str, model_name: str, where, q: Optional[dict] = None) -> dict:
    """An accepted pick as an answer; 27 Nov 2026 (R02): with the signature of its element (``q["signature"]``) and the
    stale answers of its point it replaces (``replaces``: their summaries, so the report shows old and new)."""
    out = {"option": opt["id"], "params": dict(opt.get("params") or {}), "choice": opt["choice"], "answer": reason,
           "reason": reason, "by": "ai", "model": model_name, "where": where,
           "date": time.strftime("%Y-%m-%d", time.gmtime())}
    if q and q.get("signature"):
        out["signature"] = q["signature"]
    if q and q.get("stale_answers"):
        out["replaces"] = [dict(x) for x in q["stale_answers"]]
    return out


def stale_facts(q: dict) -> list[dict]:
    """What the model is told of a point's stale answers (R02): the old choice, by whom, when and why it is stale."""
    return [{"choice": x.get("choice") or x.get("option"), "by": x.get("by"), "date": x.get("date"),
             "why_stale": x.get("why")} for x in q.get("stale_answers") or []]


def for_ai_keys(record: dict) -> set:
    """The keys of the open points whose earlier answer is stale (``architect.mark_stale``; R02)."""
    return {f"{q['id']}:{a['element']}" for q in record.get("questions") or [] for a in q.get("answers") or []
            if a.get("open") and a.get("for_ai")}


def stale_records(record: dict) -> list[dict]:
    """The stale answers of a review (``applied`` records with ``stale``; R02)."""
    return [r for r in record.get("applied") or [] if r.get("stale")]


def drop_replaced(accepted: dict, answer: dict) -> list[str]:
    """The stale answers ``answer`` replaces leave ``accepted`` (in place; R02): their summaries stay in its
    ``replaces``. Returns the keys dropped (a stale user answer stays in the user's file; the new answer wins over it,
    ``architect_actions.answers_for_build``)."""
    gone = []
    for old in answer.get("replaces") or []:
        k = old.get("key")
        if k and k in accepted and accepted[k] is not answer \
                and AA.answer_id(AA.normalise(k, accepted[k])) == old.get("id"):
            accepted.pop(k)
            gone.append(k)
    return gone


def stale_log(stale_before: list[dict], accepted: dict, record: dict) -> list[dict]:
    """The stale answers of the run with their new decision, old and new side by side (R02, UL396): ``{"key", "by",
    "old", "date", "why", "element", "new", "new_key"}``; ``new`` is the accepted answer that replaces it, else the
    point still open for the AI (time ran out, every pick refused, ask_user) or not raised in this reading."""
    waiting = {}
    for q in record.get("questions") or []:
        for a in q.get("answers") or []:
            for old in a.get("stale_answers") or []:
                waiting.setdefault(str(old.get("id")), f"{q['id']}:{a['element']}")
    out = []
    for r in stale_before:
        old = r.get("old") or {}
        new_key = next((k for k, v in accepted.items() if str(old.get("id")) in
                        {str(x.get("id")) for x in v.get("replaces") or [] if isinstance(x, dict)}), None)
        if new_key is not None:
            new = accepted[new_key].get("choice") or accepted[new_key].get("option")
        elif str(old.get("id")) in waiting:
            new = f"open: not decided yet ({waiting[str(old.get('id'))]})"
        elif str(r.get("rule") or "").startswith(AI_RULE + "."):
            new = "an own decision: the look at this reading decides again"
        else:
            new = "not raised in this reading"
        out.append({"key": r["key"], "by": old.get("by") or r.get("by"), "old": old.get("choice") or r.get("option"),
                    "date": old.get("date"), "why": old.get("why"), "element": r.get("element"), "new": new,
                    "new_key": new_key})
    return out


def stale_md(rows: list[dict]) -> list[str]:
    """The log's section of the stale answers, old and new choice side by side (R02, UL396)."""
    if not rows:
        return []
    lines = ["## Stale answers decided again", "",
             f"{len(rows)} answer(s) of an earlier reading no longer fit their element in this reading (not carried "
             "out); the AI architect decided again where the question is still open (lesson UL396).", "",
             "| answer | by | date | old choice | why it is stale | new key | new choice |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| `{r['key']}` | {r.get('by') or '-'} | {r.get('date') or '-'} | {r.get('old')} | "
                     f"{str(r.get('why') or '').replace('|', '/')[:240]} | {r.get('new_key') or '-'} | {r.get('new')} |")
    lines.append("")
    return lines


def typical_questions(building: dict, questions: list[dict]) -> tuple[list[dict], dict]:
    """``(asked, copies)``: the questions to put to the model and ``{asked key: [the same question on the typical
    floor's copies]}`` (pure; 2 Nov 2026, real10 run 20261102-063705-full: the same point was asked once per copy of
    the typical floor, 7 times, and answered differently floor by floor). The same point of a typical floor and its
    copies (``build.typical_units``) is asked once, on the typical floor; its answer is carried out on the copies too
    (``_ask_round``), so the identical floors stay identical."""
    from wenart.blender import build as BU

    by_key = {q["key"]: q for q in questions}
    units = BU.typical_units(building, list(by_key))
    first = {}
    copies: dict = {}
    for unit, keys in units.items():
        rep = unit if unit in by_key else keys[0]
        first[rep] = True
        others = [by_key[k] for k in keys if k != rep]
        if others:
            copies[rep] = others
    return [q for q in questions if q["key"] in first], copies


def _copy_candidates(key: str, pick: dict, copies: dict, entries: dict, model_name: str) -> dict:
    """The answers of the copies of question ``key`` (``typical_questions``): the copy question's own option of the
    same choice (its own elements and parameters), the reason naming the typical floor's answer."""
    out = {}
    for q in copies.get(key) or []:
        opt = next((o for o in q["options"] if o["choice"] == pick["choice"]), None)
        e = entries.setdefault(q["key"], {"key": q["key"], "severity": q["severity"], "found": q["found"],
                                          "choice": None, "reason": None, "verdict": None, "why": None,
                                          "attempts": [], "copy_of": key})
        reason = f"as {key} on the typical floor: {pick['reason']}"
        e["attempts"].append({"choice": pick["choice"], "reason": reason})
        e.update(choice=pick["choice"], reason=reason)
        if pick["choice"] == ASK_USER:
            e.update(verdict="ask_user", why="left for the user (as the typical floor's question)")
        elif opt is None:
            e.update(verdict="refused", why=f"{pick['choice']!r} is not a choice of this copy's question")
        else:
            out[q["key"]] = _answer(opt, reason, model_name, q.get("where"), q)
    return out


def _ask_round(model, pending: list[dict], building: dict, brief, plan, accepted: dict, base_prep: dict,
               entries: dict, tried: dict, *, call_id: str, model_name: str, copies: Optional[dict] = None) -> dict:
    """One call for the ``pending`` questions; the picks code accepts go into ``accepted`` (in place); every pick
    is logged in ``entries``; a refused pick goes into ``tried`` with the reason. Returns the plan after. ``copies``
    (2 Nov 2026): a pick is carried out on the same question of the typical floor's copies as well, checked with it
    (``typical_questions``)."""
    keys = [q["key"] for q in pending]
    choices = [o["choice"] for q in pending for o in q["options"]
               if o["choice"] not in {c for c, _w in tried.get(q["key"], [])}]
    reply = model.structured([{"role": "system", "content": system_prompt()},
                              {"role": "user", "content": prompt(pending, building, plan, tried)}],
                             schema(keys, choices), call_id=call_id, name="architect", kind="task")
    picks = {}
    for a in (reply.data or {}).get("answers") or []:
        if a.get("key") in keys and a["key"] not in picks:
            picks[a["key"]] = a
    candidates = {}
    for q in pending:
        e = entries.setdefault(q["key"], {"key": q["key"], "severity": q["severity"], "found": q["found"],
                                          "choice": None, "reason": None, "verdict": None, "why": None,
                                          "attempts": []})
        a = picks.get(q["key"])
        if a is None:
            if e["verdict"] is None:
                e.update(verdict="no_answer", why=f"the model gave no answer ({'; '.join(reply.errors[:2])})"
                         if reply.errors else "the model gave no answer")
            continue
        e["attempts"].append({"choice": a["choice"], "reason": a["reason"]})
        e.update(choice=a["choice"], reason=a["reason"])
        if a["choice"] == ASK_USER:
            e.update(verdict="ask_user", why="left for the user")
            _copy_candidates(q["key"], a, copies or {}, entries, model_name)
            continue
        opt = next((o for o in q["options"] if o["choice"] == a["choice"]), None)
        if opt is None:
            e.update(verdict="refused", why=f"{a['choice']!r} is not a choice of this question")
        elif opt["id"] == "keep" and q["severity"] == "major":
            e.update(verdict="refused", why="a major question is settled only by a change or by the user")
        else:
            candidates[q["key"]] = _answer(opt, a["reason"], model_name, q.get("where"), q)
            candidates.update(_copy_candidates(q["key"], a, copies or {}, entries, model_name))
            continue
        tried.setdefault(q["key"], []).append((a["choice"], e["why"]))
    if not candidates:
        return base_prep
    groups = [[q["key"]] + [c["key"] for c in (copies or {}).get(q["key"]) or []] for q in pending
              if q["key"] in candidates and (copies or {}).get(q["key"])]
    for key, (ok, why) in _verdicts(building, brief, accepted, candidates, base_prep, groups).items():
        entries[key].update(verdict="accepted" if ok else "refused", why=why)
        entries[key]["attempts"][-1].update(verdict=entries[key]["verdict"], why=why)
        if ok:
            accepted[key] = candidates[key]
            drop_replaced(accepted, candidates[key])          # 27 Nov 2026 (R02)
        else:
            tried.setdefault(key, []).append((candidates[key]["choice"], why))
    return prep_of(building, brief, accepted)


def _retry_list(pending: list[dict], entries: dict, tried: dict, record: dict) -> list[dict]:
    """The refused questions still open with a choice left to try (26 Oct 2026)."""
    still = _open_keys(record)
    out = []
    for q in pending:
        e = entries.get(q["key"]) or {}
        gone = {c for c, _w in tried.get(q["key"], [])}
        left = [o for o in q["options"] if o["choice"] not in gone and not (q["severity"] == "major" and o["id"] == "keep")]
        if e.get("verdict") == "refused" and q["key"] in still and left:
            out.append(q)
    return out


# --------------------------------------------------------------------------
# 26 Oct 2026: the AI architect looks at the model (module docstring)
# --------------------------------------------------------------------------

LOOK_SYSTEM = (
    "You are the architect of this house. You look at one floor of its 3D model from above, before anyone sees the "
    "renders, and you decide what this floor needs to make sense and to read as a well-designed, stylish home: doors "
    "that lead somewhere, windows that look outside or bring borrowed light on purpose, rooms of the right type, "
    "fixtures at their working height, pieces clear of doorways and windows.\n"
    "Rules:\n"
    "- Part A (questions): answer each with one of its choices, or \"ask_user\" when the facts and the image do not "
    "show which is right. A major question is settled only by a change.\n"
    "- Part B (the architect's default decisions): answer \"confirm\" to keep the decision, or choose another of its "
    "choices when the image shows it is wrong.\n"
    "- Part C (your own decisions): list only clear cases the image and the facts show, each one action from the "
    "allowed list on one element of this floor (use its id), with value = the room type for retype_room, else \"\". "
    "Code carries every decision out and refuses one that breaks something; a refused decision is reported.\n"
    "- Every reason is one sentence naming the deciding fact.")


def look_schema(keys: list[str], choices: list[str], actions: list[str]) -> dict:
    return {"type": "object", "additionalProperties": False, "required": ["answers", "decisions"],
            "properties": {
                "answers": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["key", "choice", "reason"],
                    "properties": {"key": {"type": "string", "enum": keys or ["none"]},
                                   "choice": {"type": "string",
                                              "enum": sorted(set(choices) | {ASK_USER, "confirm"})},
                                   "reason": {"type": "string", "minLength": 3}}}},
                "decisions": {"type": "array", "maxItems": 20, "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["action", "element", "value", "reason"],
                    "properties": {"action": {"type": "string", "enum": actions},
                                   "element": {"type": "string", "minLength": 2},
                                   "value": {"type": "string"},
                                   "reason": {"type": "string", "minLength": 3}}}}}}


def _level_of(plan: AA.Plan, building: dict, element: str) -> Optional[str]:
    if element in plan.room:
        return plan.room[element].get("level_id")
    if element in plan.openings:
        return plan.openings[element].get("level_id")
    piece = next((f for f in building.get("furniture") or [] if f.get("id") == element), None)
    if piece is None:                              # 27 Oct 2026: an outdoor space's level
        space = next((s for s in (building.get("site") or {}).get("outdoor_spaces") or [] if s.get("id") == element),
                     None)
        if space is not None:
            return space.get("level_id")
    return (piece or {}).get("level_id") or (plan.room.get((piece or {}).get("room_id")) or {}).get("level_id")


def floor_facts(built: dict, plan: AA.Plan, level_id: str, limit: int = LOOK_LINES) -> list[str]:
    """The rooms, openings and built pieces of one floor, one line each (pure)."""
    lines = []
    for r in built.get("rooms") or []:
        if r.get("level_id") != level_id:
            continue
        glass, _wins = AA.outside_glass(plan, r["id"]) if r["id"] in plan.room else (0.0, [])
        lines.append(f"- room {r['id']} ({r.get('label') or r.get('name') or ''}): {r.get('room_type')}, "
                     f"{AA.room_area(r):.1f} m2, {glass:.1f} m2 of glass to the outside")
    for o in built.get("openings") or []:
        if o.get("level_id") != level_id:
            continue
        sides = [("outside" if (r is None or AA.Plan.is_outside(r)) else f"{r['id']} ({r.get('room_type')})")
                 for r in AA.window_sides(plan, o)] if o["id"] in plan.openings else []
        sill = o.get("sill_height")
        lines.append(f"- {o['id']} {o.get('type')}: {float(o.get('width') or 0):.2f} m wide"
                     + (f", sill {float(sill):.2f} m" if sill is not None and o.get("type") == "window" else "")
                     + (f", between {' and '.join(sides)}" if sides else ""))
    for f in built.get("furniture") or []:
        room = plan.room.get(f.get("room_id")) or {}
        if room.get("level_id") != level_id or f.get("build") is False:
            continue
        size = (f.get("footprint") or {}).get("size") or [0, 0]
        lines.append(f"- {f['id']} {f.get('type')} {float(size[0]):.2f} x {float(size[1]):.2f} m in {f.get('room_id')}"
                     f" ({f.get('source') or 'from_documents'})")
    return lines[:limit]


def raw_review(building: dict, brief: Optional[dict], ai_answers: dict, gate: Optional[dict] = None) -> dict:
    """The architect's review before its own defaults are carried out (``build.prepare_once``): the questions the
    defaults answered, with their options. ``gate`` (27 Nov 2026, R02): the replay gate of the plan it compares with
    (``build.replay_gate``), so a stale answer is not carried out here either. Pure."""
    from wenart.blender import build as BU

    trial = copy.deepcopy(building)
    trial["agent_overrides"] = dict(trial.get("agent_overrides") or {}, architect=dict(ai_answers))
    trial[BU.AI_SESSION_KEY] = True                       # round 3b (item 7): as the AI architect's own plans
    if gate is not None:
        trial["architect_replay"] = gate
    return BU.prepare_once(trial, "base", brief, STYLE_FAMILY)["architect"]


def _decided(raw: dict, defaults: dict, answered: set) -> list[dict]:
    """The architect's default decisions on major questions (part B of the look), with the options of the question
    before the default was carried out (``raw_review``): ``{"key", "element", "found", "decided", "options", "where",
    "severity", "rule", "topic"}``."""
    out = []
    for q in raw.get("questions") or []:
        if q.get("severity") != "major":
            continue
        for a in q.get("answers") or []:
            key = f"{q['id']}:{a['element']}"
            d = defaults.get(key)
            if d is None or key in answered or not a.get("open") or not a.get("options"):
                continue
            # 27 Nov 2026 (round 3b, item 5): with its element's signature, so an AI answer that overrides the default
            # carries it (``_answer``) and a later reading replays it only on the same element
            sig = a.get("signature") or d.get("signature")
            out.append({"key": key, "rule": q["id"], "topic": q["topic"], "severity": "major", "element": a["element"],
                        "found": a.get("found"), "decided": d.get("choice") or d.get("option"),
                        "options": a["options"], "where": a.get("where") or d.get("where"),
                        **({"signature": sig} if isinstance(sig, dict) else {})})
    return out


def _where_of(plan: AA.Plan, building: dict, element: str, level_id: str) -> dict:
    if element in plan.openings:
        c = plan.openings[element].get("center") or (0, 0)
        kind = plan.openings[element].get("type") or "opening"
    elif element in plan.room:
        from wenart import geometry as G
        poly = plan.room[element].get("polygon") or [(0, 0)]
        c = G.polygon_centroid(poly) if len(poly) >= 3 else poly[0]
        kind = "room"
    else:
        piece = next((f for f in building.get("furniture") or [] if f.get("id") == element), {})
        c = (piece.get("footprint") or {}).get("center") or (0, 0)
        kind = "furniture"
        space = None if piece else next((s for s in (building.get("site") or {}).get("outdoor_spaces") or []
                                         if s.get("id") == element), None)
        if space is not None and len(space.get("polygon") or []) >= 3:      # 27 Oct 2026: an outdoor space
            from wenart import geometry as G
            c = G.polygon_centroid(space["polygon"])
            kind = "space"
    return {"kind": kind, "level_id": level_id, "centre": [round(float(c[0]), 3), round(float(c[1]), 3)]}


def _type_phrases(ftype: str) -> tuple[str, ...]:
    """The words a reason names a furniture type by (pure): ``table_dining`` -> "table dining", "dining table"."""
    words = str(ftype).split("_")
    out = {" ".join(words)}
    if len(words) == 2:
        out.add(f"{words[1]} {words[0]}")
    return tuple(sorted(out))


def wrong_piece(element: str, ftype: str, reason: str) -> Optional[str]:
    """The furniture type a decision's reason says ``element`` is when that is not its type (pure; 28 Oct 2026, real06
    run 154514: "f_L0_034 is a second dining table in the kitchen" removed the salon's bookshelf f_L0_034): the
    reason must describe the piece it names. Only "<id> is / was a ... <type>" counts (at most three words between);
    None when it says nothing of the kind or names the piece's own type."""
    import re

    from wenart.recognition.schemas import FURNITURE_TYPES

    m = re.search(rf"\b{re.escape(element.lower())}\b\s*(?:\(|,)?\s*(?:is|was)?\s*(?:a|an|the)\s+((?:[\w-]+\s+){{0,4}}[\w-]+)",
                  str(reason or "").lower())
    if not m:
        return None
    said = " " + m.group(1).replace("-", " ") + " "
    if any(f" {w} " in said for w in _type_phrases(ftype)):
        return None
    for t in FURNITURE_TYPES:
        if t in ("unknown", ftype):
            continue
        if any(f" {w} " in said for w in _type_phrases(t)):
            return t
    return None


# 24 Nov 2026 (real10 structure pod: the AI architect's own floor look retyped the 'Günlük Oda' of L1-L5 (living, 17.2
# m2) as storage, "no window and no free outer wall", while the code measured glass of 1/4 of its floor; the base floor
# and the top copy stayed living): a decision that makes a lived-in room a room that needs no daylight is refused while
# the code's own measure gives that room its daylight (glass to the outside of at least DAYLIGHT_RATIO of its floor)
LIVED_IN_TYPES = ("living", "bedroom", "kitchen", "dining")
NO_DAYLIGHT_TYPES = ("storage", "technical", "shaft")


def dark_retype_refusal(plan: AA.Plan, element: str, value: str) -> str:
    """Why the retype of ``element`` to ``value`` is refused (the comment above), or "" when it may go on."""
    room = plan.room.get(element) or {}
    if str(room.get("room_type") or "") not in LIVED_IN_TYPES or value not in NO_DAYLIGHT_TYPES:
        return ""
    area = AA.room_area(room)
    have, _wins = AA.outside_glass(plan, element)
    if area <= 0 or have + 1e-6 < AA.DAYLIGHT_RATIO * area:
        return ""
    return (f"{element} has {have:.2f} m2 of glass to the outside (1/{area / max(have, 1e-6):.0f} of its "
            f"{area:.1f} m2 floor): a lived-in room with its daylight is never made a {value} by a decision")


def _decision(d: dict, plan: AA.Plan, built: dict, level_id: str) -> tuple[Optional[str], Optional[dict], str]:
    """``(key, answer, why_not)`` of one of the AI's own decisions (``AI.<action>:<element>``), or a reason it is
    not a valid one (the element is not on this floor, the action does not fit it, a drawn piece is never removed)."""
    action, element, value = d.get("action"), str(d.get("element") or ""), str(d.get("value") or "")
    if element in plan.openings:
        kind = "opening"
    elif element in plan.room:
        kind = "room"
    elif any(f.get("id") == element for f in built.get("furniture") or []):
        kind = "piece"
    elif any(s.get("id") == element for s in (built.get("site") or {}).get("outdoor_spaces") or []):
        kind = "space"
    else:
        return None, None, f"{element} is no element of the plan"
    if action not in LOOK_ACTIONS[kind]:
        return None, None, f"{action} does not fit a {kind}"
    if _level_of(plan, built, element) != level_id:
        return None, None, f"{element} is not on {level_id}"
    if kind == "piece":
        ftype = next(str(f.get("type")) for f in built.get("furniture") or [] if f.get("id") == element)
        other = wrong_piece(element, ftype, f"{d.get('reason') or ''} {d.get('what') or ''}")
        if other:
            return None, None, (f"{element} is a {ftype}, not a {other}: the reason describes another piece (name the id "
                                f"of the piece it means)")
    params: dict = {}
    if action == "retype_room":
        if value not in AA.ROOM_TYPES:
            return None, None, f"{value!r} is no room type ({', '.join(AA.ROOM_TYPES)})"
        if str(plan.room[element].get("room_type") or "") == value:
            return None, None, f"{element} is a {value} already"
        dark = dark_retype_refusal(plan, element, value)
        if dark:
            return None, None, dark
        params["room_type"] = value
    if action == "door_to_window" and kind == "opening" and plan.openings[element].get("type") == "window":
        return None, None, f"{element} is a window already"
    if action == "move_piece":                     # 27 Oct 2026: what it moves away from (AA.move_targets)
        away = AA.move_targets(plan, element, f"{value} {d.get('reason') or ''}")
        if not away:
            return None, None, (f"move_piece needs what {element} blocks (an opening or a piece id in the value); "
                                f"nothing is named and no opening is within {AA.MOVE_NEAR_M:.1f} m of it")
        params["away_from"] = ",".join(away)
    if action == "door_to_window" and kind == "opening":
        o = plan.openings[element]
        outside = any(r is None or AA.Plan.is_outside(r) for r in AA.window_sides(plan, o))
        lowest = min((float(lv.get("elevation") or 0.0) for lv in plan.levels.values()), default=0.0)
        here = float((plan.levels.get(o.get("level_id")) or {}).get("elevation") or 0.0)
        if outside and here <= lowest + 0.5:
            return None, None, (f"{element} is a ground-floor door to the outside: an entrance is never made a window "
                                f"by a decision")
    if action == "guard_edge":
        try:
            edges = AA.guard_segments(json.loads(value)) if value else []
        except ValueError:
            edges = []
        if not edges:
            return None, None, (f"guard_edge needs value [[x0, y0], [x1, y1]] (the edge) or a list of edges, "
                                f"got {value!r}")
        params["edges"] = edges
    if action == "remove_piece":
        piece = next(f for f in built.get("furniture") or [] if f.get("id") == element)
        if piece.get("source") in (None, "from_documents"):
            return None, None, f"{element} is drawn: a drawn piece is never removed by a decision (CLAUDE.md)"
    key = f"{AI_RULE}.{action}:{element}"
    opt = {"id": action, "choice": action if not value or action != "retype_room" else f"{action}:{value}",
           "params": params}
    # 27 Nov 2026 (R02 / R17): the premise checks of the build refuse it here already, and it carries its element's
    # signature (a later reading carries it out only on the same element)
    why = AA.premise_refusal(plan, f"{AI_RULE}.{action}", action, element, params,
                             {"by": "ai", "answer": d.get("reason") or "", "reason": d.get("reason") or ""})
    if why:
        return None, None, why
    try:
        sig = AA.element_signature(plan, f"{AI_RULE}.{action}", element, key)
        refs = AA.option_refs(plan, f"{AI_RULE}.{action}", element, [params])     # round 3b (item 2)
        if refs:
            sig["refs"] = refs
    except Exception:  # noqa: BLE001 - an element the signature cannot read: the decision goes without one
        sig = None
    return key, {"opt": opt, "where": _where_of(plan, built, element, level_id), "signature": sig}, ""


def look(project_out, model, *, brief: Optional[dict] = None, building_name: str = FINAL_BUILDING,
         time_ok: Callable[[], bool] = lambda: True, out: Callable[[str], None] = print,
         retries: int = 1, max_items: int = LOOK_MAX_ITEMS) -> dict:
    """The AI architect looks at each floor of the model and decides (module docstring). Returns ``{"levels",
    "asked", "accepted", "refused", "decisions", "entries", "seconds"}``; the accepted answers and decisions join
    ``orchestrator/architect_answers.json`` (the next build carries them out); logs ``architect_look.json`` / ``.md``."""
    t0 = time.time()
    project_out = Path(project_out)
    use_seed_file(project_out)
    building = json.loads((project_out / building_name).read_text(encoding="utf-8"))
    odir = LG.orchestrator_dir(project_out)
    accepted = dict(_saved_answers(odir))
    model_name = getattr(model, "model", "")
    base_prep = prep_of(building, brief, accepted)
    entries: list[dict] = []
    levels = [lv.get("id") for lv in base_prep["building"].get("levels") or []]
    # 2 Nov 2026 (real10 run 20261102-063705-full: 9 floor looks, 75 min, 6 of them copies of the typical floor): a
    # copy of a typical floor is not looked at; the typical floor's accepted answers and decisions are carried out on
    # its copies (``typical_carry``), checked like every answer
    # G3 fix round (F6): the copies of the one answer (``typical_copies.copy_of``: the same rooms as their typical
    # floor), never ``typical_of`` alone (real10's L0, one room fewer, had its decisions carried to L1-L6)
    from wenart.blender import typical_copies as TC
    copy_of = {c: base for c, base in TC.copy_of(base_prep["building"]).items() if c in levels and base in levels}
    skipped: list[str] = []
    for lv in levels:
        if lv in copy_of:
            skipped.append(lv)
            continue
        if not time_ok():
            out(f"architect look: time is up before {lv}")
            break
        before = set(accepted)
        built = base_prep["building"]
        plan = AA.Plan(copy.deepcopy(built))
        record = base_prep["architect"]
        user_keys = {r["key"] for r in record.get("applied") or [] if r.get("by", "user") == "user"
                     and not r.get("stale")}
        # 27 Nov 2026 (R02): the points of stale answers are asked again
        answered = (set(accepted) | user_keys) - for_ai_keys(record) - {r["key"] for r in stale_records(record)}
        qs = [q for q in open_questions(record, answered) if (q.get("where") or {}).get("level_id") == lv
              or _level_of(plan, built, q["element"]) == lv]
        decided = [d for d in _decided(raw_review(building, brief, accepted, base_prep.get("architect_replay")),
                                       base_prep.get("architect_defaults") or {}, answered)
                   if (d.get("where") or {}).get("level_id") == lv or _level_of(plan, built, d["element"]) == lv]
        # the major questions, then the architect's major decisions, then the minor questions
        items = ([q for q in qs if q["severity"] == "major"] + decided
                 + [q for q in qs if q["severity"] != "major"])[:max_items]
        image = project_out / TOPDOWN.format(level=lv)
        actions = sorted({a for acts in LOOK_ACTIONS.values() for a in acts})
        tried: dict = {}
        refused_decisions: list[str] = []
        for attempt in range(1 + max(0, int(retries))):
            text = _look_prompt(lv, items, built, plan, tried, refused_decisions, image.is_file())
            content = text
            if image.is_file():
                from wenart.agent.model import user_message
                msg = user_message(text, [image], [f"Image 1: the model of level {lv} from above"])
            else:
                msg = {"role": "user", "content": content}
            keys = [q["key"] for q in items]
            choices = [o["choice"] for q in items for o in q["options"]]
            reply = model.structured([{"role": "system", "content": LOOK_SYSTEM + _lessons()}, msg],
                                     look_schema(keys, choices, actions), call_id=f"architect_look_{lv}"
                                     + (f"_retry{attempt}" if attempt else ""), name="architect_look", kind="task")
            data = reply.data or {}
            candidates, meta = {}, {}
            by_key = {q["key"]: q for q in items}
            for a in data.get("answers") or []:
                q = by_key.get(a.get("key"))
                if q is None or a["key"] in candidates or a["key"] in meta:
                    continue
                e = {"level": lv, "kind": "decided" if "decided" in q else "question", "key": a["key"],
                     "choice": a["choice"], "reason": a["reason"], "verdict": None, "why": None}
                meta[a["key"]] = e
                entries.append(e)
                if a["choice"] == "confirm":
                    e.update(verdict="confirmed" if "decided" in q else "refused",
                             why="the default decision stands" if "decided" in q else "confirm is no answer")
                    continue
                if a["choice"] == ASK_USER:
                    e.update(verdict="ask_user", why="left for the user")
                    continue
                opt = next((o for o in q["options"] if o["choice"] == a["choice"]), None)
                if opt is None or (opt["id"] == "keep" and q["severity"] == "major") or \
                        a["choice"] in {c for c, _w in tried.get(a["key"], [])}:
                    e.update(verdict="refused", why="not a choice of this question" if opt is None else
                             "a major question is settled only by a change" if opt["id"] == "keep" else "tried before")
                    continue
                if q.get("decided") == a["choice"]:
                    e.update(verdict="confirmed", why="the same as the default decision")
                    continue
                candidates[a["key"]] = _answer(opt, a["reason"], model_name, q.get("where"), q)
            for d in data.get("decisions") or []:
                key, ans, why_not = _decision(d, plan, built, lv)
                e = {"level": lv, "kind": "own", "key": key or f"{AI_RULE}.{d.get('action')}:{d.get('element')}",
                     "choice": d.get("action"), "value": d.get("value"), "reason": d.get("reason"), "verdict": None,
                     "why": None}
                entries.append(e)
                if key is None:
                    e.update(verdict="refused", why=why_not)
                    refused_decisions.append(f"{e['key']}: {why_not}")
                    continue
                if key in accepted or key in candidates:
                    e.update(verdict="refused", why="decided already")
                    continue
                meta[key] = e
                candidates[key] = dict(_answer(ans["opt"], d.get("reason") or "", model_name, ans["where"],
                                               {"signature": ans.get("signature")}), own=True)
            if candidates:
                for key, (ok, why) in _verdicts(building, brief, accepted, candidates, base_prep).items():
                    meta[key].update(verdict="accepted" if ok else "refused", why=why)
                    if ok:
                        accepted[key] = candidates[key]
                        drop_replaced(accepted, candidates[key])          # 27 Nov 2026 (R02)
                    elif key in by_key:
                        tried.setdefault(key, []).append((candidates[key]["choice"], why))
                    else:
                        refused_decisions.append(f"{key}: {why}")
                base_prep = prep_of(building, brief, accepted)
            items = [q for q in items if q["key"] in tried and q["key"] in _open_keys(base_prep["architect"])]
            if not items and not refused_decisions:
                break
            if attempt >= retries:
                break
        new_keys = [k for k in accepted if k not in before]
        targets = [c for c, b in copy_of.items() if b == lv]
        if new_keys and targets and time_ok():
            base_prep = typical_carry(building, brief, accepted, base_prep, new_keys, lv, targets, entries)
        _save_answers(odir, accepted)
    rec = {"levels": levels, "skipped_copies": skipped, "asked": sum(1 for e in entries if e["kind"] not in
                                                                     ("own", "copy")),
           "decisions": sum(1 for e in entries if e["kind"] == "own"),
           "accepted": sum(1 for e in entries if e["verdict"] == "accepted"),
           "confirmed": sum(1 for e in entries if e["verdict"] == "confirmed"),
           "refused": sum(1 for e in entries if e["verdict"] == "refused"),
           "model": model_name, "entries": entries, "open_after": base_prep["architect"].get("open"),
           "seconds": round(time.time() - t0, 1)}
    LG.write_json_atomic(odir / LOOK_JSON, rec)
    (odir / LOOK_MD).write_text(look_md(rec), encoding="utf-8")
    return rec


def typical_carry(building: dict, brief: Optional[dict], accepted: dict, base_prep: dict, keys: list, base: str,
                  copies: list, entries: list) -> dict:
    """The answers and decisions ``keys`` accepted on the typical floor ``base`` carried out on its ``copies`` (2 Nov
    2026, real10): each key and its parameters with the level token moved (``_<base>_`` read as ``_<copy>_``), when the
    copy has that open question or that element; checked together per key (``_verdicts``), accepted ones join
    ``accepted`` (in place); logged as ``kind: copy``. Returns the plan after."""
    from wenart.blender.typical_copies import _renamed

    open_now = _open_keys(base_prep["architect"])
    ids = {e["id"] for v in building.values() if isinstance(v, list) for e in v
           if isinstance(e, dict) and isinstance(e.get("id"), str)}
    candidates, groups, meta = {}, [], {}
    for key in keys:
        group = []
        for c in copies:
            tag, new_tag = f"_{base}_", f"_{c}_"
            ck = key.replace(tag, new_tag)
            if ck == key or ck in accepted:
                continue
            element = ck.split(":", 1)[1] if ":" in ck else ""
            if ck not in open_now and not (key.startswith(AI_RULE + ".") and element in ids):
                continue
            ans = _renamed(copy.deepcopy(accepted[key]), {}, tag, new_tag)
            ans["reason"] = ans["answer"] = f"as {key} on the typical floor {base}: {accepted[key].get('reason')}"
            # 27 Nov 2026 (R02): its place and signature name the copy's level (the base floor's element is another one)
            for part, field in (("where", "level_id"), ("signature", "level")):
                if isinstance(ans.get(part), dict) and ans[part].get(field) == base:
                    ans[part][field] = c
            # round 3b (item 2): the other elements it names, on the copy's level too
            sig = ans.get("signature")
            if isinstance(sig, dict) and isinstance(sig.get("refs"), dict):
                sig["refs"] = {k.replace(tag, new_tag): dict(v, **({"level": c} if v.get("level") == base else {}))
                               for k, v in sig["refs"].items() if isinstance(v, dict)}
            candidates[ck] = ans
            group.append(ck)
            e = {"level": c, "kind": "copy", "key": ck, "choice": ans.get("choice"), "reason": ans["reason"],
                 "verdict": None, "why": None, "copy_of": key}
            entries.append(e)
            meta[ck] = e
        if group:
            groups.append(group)
    if not candidates:
        return base_prep
    for k, (ok, why) in _verdicts(building, brief, accepted, candidates, base_prep, groups).items():
        meta[k].update(verdict="accepted" if ok else "refused", why=why)
        if ok:
            accepted[k] = candidates[k]
    return prep_of(building, brief, accepted)


def _lessons() -> str:
    from wenart.blender import architect_lessons as LS

    extra = LS.prompt_text()
    return ("\n" + extra) if extra else ""


def _look_prompt(level_id: str, items: list[dict], built: dict, plan: AA.Plan, tried: dict, refused: list[str],
                 with_image: bool) -> str:
    qa, qb = [], []
    for q in items:
        gone = {c for c, _w in tried.get(q["key"], [])}
        item = {"key": q["key"], "topic": q["topic"], "found": q["found"],
                "choices": [{"choice": o["choice"], "means": o["label"]} for o in q["options"]
                            if not (q["severity"] == "major" and o["id"] == "keep") and o["choice"] not in gone]}
        if tried.get(q["key"]):
            item["tried_and_refused"] = [{"choice": c, "why": why} for c, why in tried[q["key"]]]
        if "decided" in q:
            item["decided"] = q["decided"]
            qb.append(item)
        else:
            item["question"] = q.get("ask")
            qa.append(item)
    acts = "; ".join(f"{a} ({AA.ACTIONS[a]})" for kind, acts_ in LOOK_ACTIONS.items() for a in acts_
                     if a in AA.ACTIONS)
    parts = [(f"Image 1 is the 3D model of level {level_id} seen from above at an angle: ceilings off, walls cut, "
              "rooms named, windows are blue lines with their ids." if with_image else
              f"Level {level_id} (no image of it: decide from the facts)."),
             "", f"The floor (rooms, doors and windows, pieces):", *floor_facts(built, plan, level_id),
             "", "Part A, questions:", json.dumps(qa, indent=1, ensure_ascii=False) if qa else "none",
             "", "Part B, the architect's default decisions (confirm or change):",
             json.dumps(qb, indent=1, ensure_ascii=False) if qb else "none",
             "", "Part C, your own decisions: allowed actions by element (opening / room / piece): " + acts]
    if refused:
        parts += ["", "Decisions of yours code refused before (do not repeat them): " + "; ".join(refused[:20])]
    return "\n".join(parts)


def look_md(rec: dict) -> str:
    lines = ["# The AI architect looks at the model", "",
             f"{rec['asked']} question(s) and default decision(s) put to {rec.get('model') or 'the agent model'} with "
             f"each floor's view of the model, {rec['decisions']} decision(s) of its own: {rec['accepted']} carried "
             f"out (checked by code: settled, no new major point, the model review no worse), {rec['confirmed']} "
             f"default(s) confirmed, {rec['refused']} refused; {rec.get('open_after')} open point(s) after "
             f"({rec['seconds']:.0f} s)." + (f" Copies of a typical floor not looked at (its accepted answers and "
                                              f"decisions carried out on them, kind copy): "
                                              f"{', '.join(rec['skipped_copies'])}." if rec.get('skipped_copies')
                                              else ""), "",
             "| level | kind | key | choice | verdict | why | the model's reason |", "|---|---|---|---|---|---|---|"]
    for e in rec["entries"]:
        choice = e.get("choice") or ""
        if e.get("value"):
            choice += f" ({e['value']})"
        lines.append(f"| {e['level']} | {e['kind']} | `{e['key']}` | {choice} | {e['verdict']} | "
                     f"{str(e.get('why') or '').replace('|', '/')} | {str(e.get('reason') or '').replace('|', '/')} |")
    lines.append("")
    return "\n".join(lines)


def report_md(rec: dict) -> str:
    lines = ["# The AI architect's answers", "",
             f"{rec['asked']} open question(s) put to {rec.get('model') or 'the agent model'}: {rec['accepted']} "
             f"answered and carried out (checked by code), {rec['refused']} refused, {rec['ask_user']} left for you; "
             f"{rec.get('open_after')} open point(s) after ({rec['seconds']:.0f} s).", "",
             "| key | severity | choice | verdict | why | the model's reason |", "|---|---|---|---|---|---|"]
    for e in rec["entries"]:
        lines.append(f"| `{e['key']}` | {e['severity']} | {e.get('choice') or ''} | {e['verdict']} | "
                     f"{(e.get('why') or '').replace('|', '/')} | {(e.get('reason') or '').replace('|', '/')} |")
    lines.append("")
    lines += stale_md(rec.get("stale") or [])
    return "\n".join(lines)
