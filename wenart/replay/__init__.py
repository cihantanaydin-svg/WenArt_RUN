"""The stage consumers replayed over every stored reading (round P2, 7 Dec 2026; lesson UL710 measure 2; user: "We are
encountering too many mistakes in every brand new project. This is not acceptable find a way to fix").

Why: round P1's pre-flight runs a whole project through the CPU part of the structure pod (5 to 80 minutes a project, hours
for the set). The crashes it found (R26-C: a stair row without a reason killed the build; D1: a drawn value left as None
refused the building) are reader crashes: a later stage reads a record an earlier stage wrote in a shape it did not
expect. Those show in seconds when every consumer runs over every stored reading.

What: ``python -m wenart.replay run [--projects a,b] [--work W] [--jobs N] [--deep]`` takes every project of the corpus
(``results/readings/<p>.json.gz``, the reading stage's ``building.json`` of the regression set and the synthetic projects)
through, in one process and with no Blender:

| # | consumer | what runs |
|---|---|---|
| 1 | ``reading_contract`` | the building schema, the record contracts (``wenart/schema/contracts.py``), the sheets schema |
| 2 | ``style`` | ``Orchestrator.stage_style`` (the pod's own stage function and command) |
| 3 | ``fit`` | ``Orchestrator.stage_fit`` |
| 4 | ``assets``, ``decor``, ``refit`` | ``Orchestrator.phase4``: the assets stage offline, the rules decor (AI off), the refit and its locked check |
| 5 | ``output_contracts`` | the schema and the record contracts on every stage's output file |
| 6 | ``stair_walk`` | ``stair_access.fix_arrivals`` and the build's reader of its rows (``build._stair_access_rows``) |
| 7 | ``rc17`` | the structural checks on the final building |
| 8 | ``build.*`` | every pure reader of ``wenart/blender/build.py`` that needs no ``bpy``: ``bare_building`` (its output against the schema and the contracts), ``prepare_once`` (the full building and every variant: the variant, the door checks, the roof, the slabs, the stair walk, the site; ``--bare`` adds the structure profile's bare building, the site plan costs 8 to 30 s a project), ``doors_as_designed``, ``seat_on_walls``, ``clear_wall_items``, the parquet and the wall plates, the planners of every level (stairs, the roof cut, the sloped ceilings, the decor under the roof), the manifest's summaries; ``--deep`` adds ``prepare`` (the architect's default search, minutes for a big project) |

The stage commands are the orchestrator's own (``wenart.run.stages.fit(...)`` etc.); only the runner is changed: the
orchestrator's ``runner`` hook runs ``python -m <module> <args>`` as ``<module>.main(<args>)`` in this process (the
replay's runner, ``InProcessRunner``), so the fingerprints, records, logs and arguments are the pod's.

Output: ``<work>/replay/<p>/replay.json|md`` (per consumer ok / warning / known / failed / skipped, the traceback and the
record that caused a crash), ``<work>/replay/summary.md|json``; exit 1 on a failure and on a known finding that no longer
shows (``results/readings/known.json``: stale). A project over the budget is listed in the summary, it is not exit 1.
A stored reading that needs review (status not ``ok``) gets its own verdict, ``stops at review``: neither ok nor failed
(the pod stops there and nothing after it runs), the exit code stays as it is. Findings the corpus holds today are listed
in ``known.json`` with their reason: a known finding is never silent (it is in every summary), it only does not fail the
run.

What only the pre-flight covers (``wenart.preflight``): the Blender build and its geometry, the top-downs, the scene
checks, a reading read fresh from the drawings, the vision servers (layout, AI decor), everything after the build.
"""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import os
import runpy
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

REPO = Path(__file__).resolve().parents[2]

OK, WARNING, KNOWN, FAILED, SKIPPED = "ok", "warning", "known", "failed", "skipped"
STOPS_AT_REVIEW = "stops at review"      # a project verdict (not a consumer status): the reading needs review, the pod stops
BAD = (FAILED,)                                   # the statuses that fail the run
STOPPING = (FAILED, SKIPPED)                      # a consumer that needs one of these does not run
BUDGET_S = 600.0                                  # the target for the whole corpus (measured, reported)
RECORD_NAMES = ("piece", "row", "item", "stair", "opening", "room", "wall", "door", "window", "decor", "level", "lv",
                "lvl", "rec", "record", "entry", "plan", "o", "w", "r", "p", "d", "f", "x")
KNOWN_FILE = "known.json"


# ------------------------------------------------------------------------------------------------ the runner
class InProcessRunner:
    """The orchestrator's ``runner(cmd, env, cwd, timeout, log_path) -> rc`` for ``python -m <module> <args>``: the
    module's ``main(args)`` (else its ``__main__``) runs in this process with stdout and stderr appended to the log, as
    the subprocess runner appends them. A ``SystemExit`` is its exit code, any other exception rc 1 with the traceback in
    the log and in ``errors`` (``{log path: (exception, traceback text)}``). The timeout is not enforced."""

    def __init__(self) -> None:
        self.errors: dict = {}
        self.commands: list = []

    def __call__(self, cmd, env, cwd, timeout, log) -> int:
        cmd = [str(c) for c in cmd]
        if len(cmd) < 3 or cmd[1] != "-m":
            raise ValueError(f"the replay runs python -m <module> commands only, not {cmd[:3]}")
        module, args = cmd[2], cmd[3:]
        log = Path(log)
        log.parent.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        rc = 0
        cwd_before, argv_before = os.getcwd(), sys.argv
        t0 = time.time()
        self.commands.append(module)
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                os.chdir(str(cwd))
                rc = self.run_module(module, args)
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
            except Exception as exc:  # noqa: BLE001 - the crash is the finding: traceback to the log and to ``errors``
                text = traceback.format_exc()
                print(text, file=sys.stderr)
                self.errors[str(log)] = (exc, text)
                rc = 1
            finally:
                os.chdir(cwd_before)
                sys.argv = argv_before
        with open(log, "ab") as fh:
            fh.write(f"=== replay {module} {' '.join(args)}\n".encode("utf-8"))
            fh.write(buf.getvalue().encode("utf-8"))
            fh.write(f"=== exit {rc} in {time.time() - t0:.1f} s\n".encode("utf-8"))
        return int(rc or 0)

    @staticmethod
    def run_module(module: str, args: list) -> int:
        mod = importlib.import_module(module)
        main = getattr(mod, "main", None)
        if main is None and hasattr(mod, "__path__"):                # a package: python -m runs its __main__
            main = getattr(importlib.import_module(module + ".__main__"), "main", None)
        if main is not None:
            return main(list(args)) or 0
        sys.argv = [module] + list(args)
        runpy.run_module(module, run_name="__main__", alter_sys=True)
        return 0


# ------------------------------------------------------------------------------------------------ the records
@dataclass
class Result:
    """What a consumer returns."""
    status: str = OK
    note: str = ""
    counts: dict = field(default_factory=dict)
    problems: list = field(default_factory=list)       # one line per record and key (a contract failure)
    error: Optional[dict] = None                       # {"type", "message", "traceback", "record"} of a crash


def record_of(tb) -> Optional[dict]:
    """The record a crash was reading: the innermost frame of the repository that holds a dict variable named like a
    record (``piece``, ``row``, ``opening`` ...) with an id; ``{"frame", "variable", "id", "record"}`` or None."""
    frames = list(traceback.walk_tb(tb))
    for frame, lineno in reversed(frames):
        if "wenart" not in frame.f_code.co_filename:
            continue
        local = frame.f_locals
        for name in RECORD_NAMES:
            value = local.get(name)
            if isinstance(value, dict) and any(k in value for k in ("id", "stair", "level_id", "type")):
                ident = value.get("id") or value.get("stair") or value.get("level_id")
                try:
                    text = json.dumps(value, ensure_ascii=False, default=str)
                except (TypeError, ValueError):
                    text = repr(value)
                return {"frame": f"{Path(frame.f_code.co_filename).name}:{lineno} {frame.f_code.co_name}",
                        "variable": name, "id": ident, "record": text[:500]}
    return None


def crash(exc: BaseException) -> Result:
    text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    rec = record_of(exc.__traceback__)
    where = f" (record {rec['id']} in {rec['frame']})" if rec and rec.get("id") else ""
    return Result(FAILED, f"{type(exc).__name__}: {exc}{where}"[:400],
                  error={"type": type(exc).__name__, "message": str(exc)[:600], "traceback": text[-6000:],
                         "record": rec})


def tail_of(path, lines: int = 25) -> str:
    try:
        return "\n".join(Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except OSError:
        return ""


# ------------------------------------------------------------------------------------------------ known findings
def known_findings(corpus: Optional[Path] = None) -> list:
    """``results/readings/known.json``: ``[{"project", "consumer", "match", "reason", "since"}]`` (a failed consumer of
    that project whose note or problems contain ``match`` is a known finding: listed, not failing)."""
    from wenart.replay import corpus as C

    path = Path(corpus or C.CORPUS_DIR) / KNOWN_FILE
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [d for d in data.get("findings", []) if isinstance(d, dict)]


def apply_known(project: str, rows: list, known: list) -> list:
    """Mark the failed rows a known finding explains (status ``known``, the reason in the note); returns the known
    entries that matched. A row with several problems is known only when every problem matches an entry."""
    used: list = []
    mine = [k for k in known if k.get("project") == project]
    for row in rows:
        if row["status"] != FAILED:
            continue
        texts = list(row.get("problems") or []) or [row.get("note") or ""]
        hits = []
        for text in texts:
            hit = next((k for k in mine if k.get("consumer") == row["name"] and k.get("match") and k["match"] in text),
                       None)
            if hit is None:
                break
            hits.append(hit)
        else:
            row["status"] = KNOWN
            row["note"] = f"known finding: {hits[0].get('reason')} | {row['note']}"[:600]
            used.extend(hits)
    return used
