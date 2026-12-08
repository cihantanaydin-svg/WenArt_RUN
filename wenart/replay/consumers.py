"""The consumers of the replay (module ``wenart.replay``): one function per consumer, each calls the pod's own function
(the orchestrator's stage, ``stair_access.fix_arrivals``, the pure readers of ``wenart/blender/build.py``); nothing here
is a second pipeline. A consumer returns a ``Result``; an exception it raises is a failure with the record it was reading
(``wenart.replay.crash``).

``STEPS`` is the order; a step names the steps it needs (``needs``): it is skipped, with the reason, when one of them
failed or was skipped. A step that makes several rows (the orchestrator's ``phase4``: assets, decor, refit) returns a
list of ``(name, Result)``.
"""
from __future__ import annotations

import copy
import json
import os
import time
from pathlib import Path
from typing import Callable, Optional

from wenart.replay import (BAD, FAILED, KNOWN, OK, SKIPPED, STOPPING, WARNING, InProcessRunner, Result, crash,
                           tail_of)

OFFLINE_ENV = {"WENART_ASSETS_OFFLINE": "1", "HF_HUB_OFFLINE": "1"}
POD_STAGES = ("style", "fit", "assets", "decor", "refit")


class Ctx:
    """One project's replay: the stored reading, the work folder, the orchestrator and what the consumers share."""

    def __init__(self, project: str, work: Path, repo: Path, reading: dict, sheets: Optional[dict], deep: bool = False,
                 corpus: Optional[Path] = None, bare: bool = False):
        from wenart import preflight as PF

        self.project, self.work, self.repo, self.deep, self.bare = project, Path(work), Path(repo), deep, bare
        self.reading, self.sheets = reading, sheets
        self.out = self.work / "outputs" / project
        self.pf = PF.Context(project=project, work=self.work)
        self.runner = InProcessRunner()
        self.data: dict = {}                      # what the consumers share (the planned building, the style ...)
        self.rows: list = []                      # the result rows, in order
        self.corpus = corpus

    # -- the files of the work folder
    def read(self, name: str) -> Optional[dict]:
        try:
            data = json.loads((self.out / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None

    def final(self) -> dict:
        data = self.read("building_final.json")
        if data is None:
            raise FileNotFoundError("building_final.json was not written")
        return data

    def status_of(self, name: str) -> Optional[str]:
        return next((r["status"] for r in self.rows if r["name"] == name), None)


# ------------------------------------------------------------------------------------------------ 1: the reading
def reading_contract(ctx: Ctx) -> Result:
    """The stored reading against the building schema, the record contracts and (when stored) the sheets schema; then
    the orchestrator is made and the reading is put where the pod's fit finds it. Needed by every later consumer; a
    reading whose status is not ``ok`` stops the pod here (``Orchestrator``: the build refuses it), so the later
    consumers are skipped with that reason."""
    from wenart import building as B
    from wenart.preflight import stages as PS

    orch, pr = PS.orchestrator(ctx.pf, runner=ctx.runner)      # before the files: a work folder with outputs is archived
    ctx.out.mkdir(parents=True, exist_ok=True)
    (ctx.out / "building.json").write_text(json.dumps(ctx.reading, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if ctx.sheets is not None:
        (ctx.out / "sheets.json").write_text(json.dumps(ctx.sheets, ensure_ascii=False, indent=1) + "\n",
                                             encoding="utf-8")
    schema_errors = B.validation_errors(ctx.reading)
    problems = [f"building schema: {e}" for e in schema_errors]
    problems += [f"contract: {p}" for p in B.contract_errors(ctx.reading, schema_errors)]
    if ctx.sheets is not None:
        import jsonschema
        schema = json.loads((ctx.repo / "wenart" / "schema" / "sheets.schema.json").read_text(encoding="utf-8"))
        problems += [f"sheets schema: {'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
                     for e in sorted(jsonschema.Draft202012Validator(schema).iter_errors(ctx.sheets),
                                     key=lambda e: list(e.absolute_path))]
    status = ctx.reading.get("status")
    ctx.data["stop"] = None if status == "ok" else f"the reading's status is {status!r}: the pod stops at a reading " \
                                                  f"that needs review, nothing after it runs"
    counts = {"levels": len(ctx.reading.get("levels") or []), "walls": len(ctx.reading.get("walls") or []),
              "rooms": len(ctx.reading.get("rooms") or []), "furniture": len(ctx.reading.get("furniture") or [])}
    if problems:
        return Result(FAILED, f"{len(problems)} problem(s): {problems[0]}"[:400], counts, problems)
    return Result(OK, f"status {status}" + (" (stops the pod)" if ctx.data["stop"] else ""), counts)


# ------------------------------------------------------------------------------------------------ 2-4: the pod stages
def result_of_record(ctx: Ctx, pr, stage: str) -> Result:
    """The ``Result`` of one orchestrator stage record: ok / reused, warning, else a failure with the log's tail, the
    locked-check lines as problems and the crash (traceback and record) when the in-process runner caught one."""
    from wenart.run import state as ST

    rec = pr.records.get(stage)
    if rec is None:
        return Result(SKIPPED, f"{stage}: no record (a stage before it did not finish)")
    secs = {"record_seconds": float(rec.seconds or 0.0)}
    if rec.status in ("ok", "reused"):
        return Result(OK, rec.note or "", secs)
    if rec.status == "warning":
        return Result(WARNING, rec.note or "", secs)
    log = ST.log_path(pr.out, stage)
    tail = tail_of(log, 40)
    err = next((e for p, e in ctx.runner.errors.items() if p == str(log)), None)
    res = crash(err[0]) if err else Result(FAILED, "")
    lines = tail.splitlines()
    mark = max((i for i, ln in enumerate(lines) if ln.startswith("locked check:")), default=None)
    if mark is not None:
        res.problems = [ln.strip() for ln in lines[mark + 1:] if ln.startswith("  ") and ln.strip()]
    last = next((ln.strip() for ln in reversed(lines) if ln.strip() and not ln.startswith("===")), "")
    res.counts = dict(secs)
    res.status = FAILED
    res.note = (f"{stage}: {rec.status} ({rec.note})" + (f"; {res.note}" if res.note else (f"; {last}" if last else "")))[:400]
    if res.error is None:
        res.error = {"type": "StageFailed", "message": res.note, "traceback": tail, "record": None}
    return res


def style_stage(ctx: Ctx) -> Result:
    from wenart.preflight import stages as PS

    orch, pr = PS.orchestrator(ctx.pf, runner=ctx.runner)
    orch.stage_style(pr, terms=False)
    return result_of_record(ctx, pr, "style")


def fit_stage(ctx: Ctx) -> Result:
    from wenart.preflight import stages as PS

    orch, pr = PS.orchestrator(ctx.pf, runner=ctx.runner)
    orch.stage_fit(pr)
    return result_of_record(ctx, pr, "fit")


def phase4_stage(ctx: Ctx) -> list:
    """The orchestrator's ``phase4`` after the layout is skipped (the structure profile, no vision server): the assets
    stage (offline here), the decor (the rules) and the refit with its locked check."""
    from wenart.preflight import stages as PS

    orch, pr = PS.orchestrator(ctx.pf, runner=ctx.runner)
    orch.skip(pr, "layout", "structure profile")
    orch.skip(pr, "decor_ask", "structure profile")
    orch.phase4()
    rows = []
    for stage in ("assets", "decor", "refit"):
        rows.append((stage, result_of_record(ctx, pr, stage)))
    return rows


# ------------------------------------------------------------------------------------------------ 5: the outputs
def output_contracts(ctx: Ctx) -> Result:
    """Every stage's output file (the fit, the decor, the refit) against the building schema and the record contracts."""
    from wenart import building as B

    problems: list = []
    for name in ("building_fitted.json", "building_decor.json", "building_final.json"):
        data = ctx.read(name)
        if data is None:
            problems.append(f"{name}: not written")
            continue
        schema_errors = B.validation_errors(data)
        problems += [f"{name}: building schema: {e}" for e in schema_errors]
        problems += [f"{name}: contract: {p}" for p in B.contract_errors(data, schema_errors)]
    if problems:
        return Result(FAILED, f"{len(problems)} problem(s): {problems[0]}"[:400], problems=problems)
    return Result(OK, "building_fitted, building_decor, building_final")


# ------------------------------------------------------------------------------------------------ 6, 7
def stair_walk(ctx: Ctx) -> Result:
    """``stair_access.fix_arrivals`` on a copy of the final building (the build's first planning step), the rows against
    their contract and then through the build's reader (``build._stair_access_rows``: a row it cannot read is a
    warning it makes; the contract is what the writer owes it)."""
    from wenart.blender import build as BB
    from wenart.blender import stair_access as SA
    from wenart.schema import contracts as K

    res = SA.fix_arrivals(copy.deepcopy(ctx.final()))
    problems = K.check_stair_access(res)
    out = {"stair_access": res, "warnings": [], "assumed": []}
    BB._stair_access_rows(out)
    by: dict = {}
    for row in res.get("stairs") or []:
        by[row.get("status")] = by.get(row.get("status"), 0) + 1
    counts = {"stairs": len(res.get("stairs") or []), **{f"stairs_{k}": n for k, n in by.items()}}
    note = f"{counts['stairs']} stair(s)" + ("".join(f", {n} {k}" for k, n in sorted(by.items(), key=str)))
    if problems:
        return Result(FAILED, f"{len(problems)} problem(s): {problems[0]}"[:400], counts, problems)
    return Result(OK, note, counts)


def rc17(ctx: Ctx) -> Result:
    """The structural checks (RC17) on the final building: they read every wall, opening, room and level."""
    from wenart.reading_check import structure as RS

    finds = RS.findings(ctx.final())
    sev: dict = {}
    for f in finds:
        sev[f["severity"]] = sev.get(f["severity"], 0) + 1
    return Result(OK, ", ".join(f"{n} {k}" for k, n in sorted(sev.items())) or "no finding", dict(sev))


# ------------------------------------------------------------------------------------------------ 8: the build's readers
def _style_family(ctx: Ctx):
    from wenart.blender import build as BB

    return BB.style_family_of(str(ctx.out / "style.json"))


def bare_building(ctx: Ctx) -> Result:
    """The structure profile's bare building (``WENART_BARE_BUILD``): the furniture and decor left out but the drawn
    fixed equipment."""
    from wenart.blender import build as BB

    from wenart import building as B

    bare, left_out, kept = BB.bare_building(copy.deepcopy(ctx.final()))
    ctx.data["bare"] = bare
    schema_errors = B.validation_errors(bare)       # the building the structure profile builds: the schema and the contracts
    problems = [f"bare building schema: {e}" for e in schema_errors]
    problems += [f"bare building contract: {p}" for p in B.contract_errors(bare, schema_errors)]
    counts = {"left_out": left_out, "kept": kept}
    if problems:
        return Result(FAILED, f"{len(problems)} problem(s): {problems[0]}"[:400], counts, problems)
    return Result(OK, f"{left_out} piece(s) left out, {kept} kept", counts)


def _prepare_once(ctx: Ctx, source: dict, variant: str, key: str) -> Result:
    from wenart.blender import build as BB

    t0 = time.time()
    prep = BB.prepare_once(copy.deepcopy(source), variant, None, style_family=_style_family(ctx))
    ctx.data[key] = prep
    sa = prep.get("stair_access") or {}
    note = f"{len(prep['building'].get('levels') or [])} level(s), {len(prep.get('warnings') or [])} warning(s), " \
           f"{len(sa.get('stairs') or [])} stair row(s)"
    if sa.get("error"):
        return Result(FAILED, f"stair_access: {sa['error']}", problems=[f"stair_access: {sa['error']}"])
    # round F1 (8 Dec 2026): the completions against their contract, and the completeness of the planned building
    from wenart.preflight import stages as PS
    from wenart.schema import contracts as K

    problems = [f"completions: {p}" for p in K.check_completions(prep["building"])]
    gaps, made = PS.completeness(prep["building"])
    problems += [f"slab: {g['room_id']} on {g['level_id']} has {g['off_m2']} m2 off every slab piece" for g in gaps]
    counts = {"seconds": round(time.time() - t0, 1), "completions": made, "slabs_missing": len(gaps)}
    if problems:
        return Result(FAILED, f"{len(problems)} problem(s): {problems[0]}"[:400], counts, problems)
    return Result(OK, note + f", {made} completion(s)", counts)


def prepare_bare(ctx: Ctx) -> Result:
    return _prepare_once(ctx, ctx.data["bare"], "base", "prep_bare")


def prepare_full(ctx: Ctx) -> Result:
    return _prepare_once(ctx, ctx.final(), "base", "prep")


def prepare_variants(ctx: Ctx) -> Result:
    """``prepare_once`` of every variant of the building the pod's build may be asked for (the base is ``prepare_full``)."""
    from wenart import views as V

    ids = [v["id"] for v in V.building_variants(ctx.final()) if not v.get("base")]
    for vid in ids:
        res = _prepare_once(ctx, ctx.final(), vid, f"prep_{vid}")
        if res.status == FAILED:
            res.note = f"variant {vid}: {res.note}"
            return res
    return Result(OK, f"{len(ids)} variant(s) besides the base" + (": " + ", ".join(ids) if ids else ""))


def prepare_deep(ctx: Ctx) -> Result:
    """``--deep``: ``prepare``, the planning with the architect's default search (the build's first planning call)."""
    from wenart.blender import build as BB

    prep = BB.prepare(copy.deepcopy(ctx.data.get("bare") or ctx.final()), "base", None, style_family=_style_family(ctx))
    return Result(OK, f"{len(prep.get('architect_defaults') or {})} default(s)")


def _planned(ctx: Ctx) -> dict:
    """The planned building as the build uses it (``prep["building"]``), one copy per replay, mutated in place by the
    readers in the order ``main`` calls them."""
    if "planned" not in ctx.data:
        ctx.data["planned"] = ctx.data["prep"]["building"]
    return ctx.data["planned"]


def load_style(ctx: Ctx) -> Result:
    from wenart.blender import build as BB

    warnings: list = []
    assumed: list = []
    style, path = BB.load_style(str(ctx.out / "style.json"), warnings, assumed)
    ctx.data["style"] = style
    return Result(OK, f"{len(warnings)} warning(s)")


def doors_as_designed(ctx: Ctx) -> Result:
    from wenart.blender import build as BB

    out = BB.doors_as_designed(_planned(ctx), ctx.data.get("style"), [])
    return Result(OK, f"{len(out['assumed'])} assumed, {len(out['warnings'])} warning(s)")


def seat_on_walls(ctx: Ctx) -> Result:
    from wenart.blender import bath_parts as BT

    return Result(OK, f"{len(BT.seat_on_walls(_planned(ctx)))} bath piece(s) seated")


def clear_wall_items(ctx: Ctx) -> Result:
    from wenart.blender import build as BB

    warnings: list = []
    info = BB.clear_wall_items(_planned(ctx), [], warnings)
    if info.get("error"):                       # the build turns it into a warning; the replay names it
        return Result(FAILED, f"wall items: {info['error']}", problems=[f"wall items: {info['error']}"])
    return Result(OK, f"{len(info.get('raised') or [])} raised, {len(info.get('moved') or [])} moved, "
                      f"{len(info.get('dropped') or [])} left out")


def parquet_annotate(ctx: Ctx) -> Result:
    from wenart.blender import parquet as PQ

    return Result(OK, f"{len(PQ.annotate(_planned(ctx), ctx.data.get('style')))} room(s) annotated")


def furniture_building(ctx: Ctx) -> Result:
    from wenart.blender import build as BB

    b = BB.furniture_building(_planned(ctx))
    return Result(OK, f"{len(b.get('furniture') or [])} loose piece(s)")


def referenced_assets(ctx: Ctx) -> Result:
    from wenart.blender import build as BB

    return Result(OK, f"{len(BB.referenced_asset_ids(_planned(ctx), ctx.data.get('style') or {}))} asset id(s)")


def summaries(ctx: Ctx) -> Result:
    """The pure summaries the manifest carries: the site, the unverified items, the shower headroom, the open-sky rooms,
    the variants, the camera building."""
    from wenart.blender import build as BB

    b, prep = _planned(ctx), ctx.data["prep"]
    BB.site_summary(b)
    unverified = BB.unverified_items(b)
    BB.shower_headroom(b)
    BB.open_sky_rooms(b, prep.get("roof"), prep.get("slabs"))
    BB.variants_summary(ctx.final())
    BB.camera_building(b, [])
    BB.ceiling_voids(prep.get("slabs"))
    return Result(OK, f"{len(unverified)} unverified item(s)")


def _levels(ctx: Ctx) -> list:
    return list(_planned(ctx).get("levels") or [])


def level_stairs(ctx: Ctx) -> Result:
    from wenart.blender import shell

    n = 0
    slabs = (ctx.data["prep"].get("slabs") or {}).get("by_level") or {}
    for level in _levels(ctx):
        above = (slabs.get(level["id"]) or {}).get("above")
        n += len(shell.plan_stairs(_planned(ctx), level, slab_void=bool(above and above.get("voids"))))
    return Result(OK, f"{n} stair(s) planned", {"stairs": n})


def level_roof(ctx: Ctx) -> Result:
    """The roof cut of every level under the roof and the two roof checks that read the openings and the pieces."""
    from wenart.blender import build as BB
    from wenart.blender import roof as R

    b, prep = _planned(ctx), ctx.data["prep"]
    roof, n = prep.get("roof"), 0
    for level in _levels(ctx):
        cut = None
        if roof and roof.get("over_level_id") == level["id"]:
            cut = R.wall_cut(roof, [w for w in b["walls"] if w["level_id"] == level["id"]])
            if cut is not None:
                cut["parapets"] = R.parapet_cuts(roof, b, level)
        n += len(BB.openings_through_roof(b, level, cut)) + len(BB.pieces_above_ceiling(b, level))
        if level.get("ceiling_planes"):
            BB.decor_under_roof(BB.furniture_building(b), level)
    return Result(OK, f"{n} roof warning(s)")


def wall_plates(ctx: Ctx) -> Result:
    from wenart.blender import wall_plates as WP

    n = 0
    for level in _levels(ctx):
        n += len(WP.plan_level(_planned(ctx), level, ctx.data.get("style"), decor=_planned(ctx).get("decor")) or {})
    return Result(OK, f"{len(_levels(ctx))} level(s) planned")


def looks(ctx: Ctx) -> Result:
    from wenart.blender import build as BB
    from wenart.blender import exterior as E

    b = _planned(ctx)
    if not BB.is_whole_building(b):
        return Result(OK, "not a whole building: the build resolves no exterior looks")
    got = E.resolve_looks(b, ctx.data.get("style") or {}, None)
    return Result(OK, f"{len(got or {})} look slot(s)")


# ------------------------------------------------------------------------------------------------ the order
class Step:
    def __init__(self, names, fn: Callable, needs=(), opt: str = ""):
        self.names = (names,) if isinstance(names, str) else tuple(names)
        self.fn, self.needs, self.opt = fn, tuple(needs), opt     # opt: "" always, else the option that turns it on

    @property
    def name(self) -> str:
        return self.names[0]


STEPS = [
    Step("reading_contract", reading_contract),
    Step("style", style_stage, needs=("reading_contract",)),
    Step("fit", fit_stage, needs=("style",)),
    Step(("assets", "decor", "refit"), phase4_stage, needs=("fit",)),
    Step("output_contracts", output_contracts, needs=("refit",)),
    Step("stair_walk", stair_walk, needs=("refit",)),
    Step("rc17", rc17, needs=("refit",)),
    Step("build.bare_building", bare_building, needs=("refit",)),
    Step("build.prepare_once.bare", prepare_bare, needs=("build.bare_building",), opt="bare"),
    Step("build.prepare_once.full", prepare_full, needs=("refit",)),
    Step("build.prepare_once.variants", prepare_variants, needs=("build.prepare_once.full",)),
    Step("build.load_style", load_style, needs=("build.prepare_once.full",)),
    Step("build.doors_as_designed", doors_as_designed, needs=("build.load_style",)),
    Step("build.seat_on_walls", seat_on_walls, needs=("build.doors_as_designed",)),
    Step("build.clear_wall_items", clear_wall_items, needs=("build.seat_on_walls",)),
    Step("build.parquet", parquet_annotate, needs=("build.clear_wall_items",)),
    Step("build.furniture_building", furniture_building, needs=("build.parquet",)),
    Step("build.referenced_assets", referenced_assets, needs=("build.parquet",)),
    Step("build.summaries", summaries, needs=("build.parquet",)),
    Step("build.level_stairs", level_stairs, needs=("build.parquet",)),
    Step("build.level_roof", level_roof, needs=("build.parquet",)),
    Step("build.wall_plates", wall_plates, needs=("build.parquet",)),
    Step("build.looks", looks, needs=("build.parquet",)),
    Step("build.prepare_deep", prepare_deep, needs=("build.bare_building",), opt="deep"),
]
# ``Step.names`` of a step that makes several rows lists them; ``needs`` names a row.
