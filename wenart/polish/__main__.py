"""CLI of the AI polish (docs/milestone5.md §3.6).

    python -m wenart.polish run   --project-out outputs/<p> [--views all|cam,...] [--out DIR] [--force] [--deadline S]
    python -m wenart.polish sweep --project-out outputs/<p> [--views auto|cam,...] [--grid sweep|<file>] ...
    python -m wenart.polish smoke --project-out outputs/<p> [--views auto|cam,...] [--grid smoke|<file>] ...
    python -m wenart.polish report <polish_manifest.json> [--out polish_report.md]
    python -m wenart.polish sheets <polish_manifest.json> [--out DIR]      # A/B sheets: Cycles | polished | gate overlay
    python -m wenart.polish first_look [--view-list "real13:ext_1,ext_2 real19:ext_1"] [--ladder first_look] [--rungs 1,2]
                                       [--extra-rung] [--outputs outputs] [--out DIR] [--inventory-only]   # first look 1A
    python -m wenart.polish first_look_sheets --results <results dir or first_look dir> --out DIR          # CPU: one sheet a view

``run`` writes into ``outputs/<p>/polish/`` (``<cam>_a<k>.png``,
``<cam>_control_<type>.png``, ``<cam>_a<k>_preview.jpg`` of the final
attempts, ``<cam>_a<k>_gate.jpg``, ``polish_manifest.json`` rewritten after
every attempt, ``polish_report.md``, ``determinism.json``); ``sweep`` into
``polish/sweep/`` and ``smoke`` into ``polish/smoke/`` (previews of every
attempt at 960 px; ``--previews final|all|none`` changes that).
``--deadline`` defaults to the environment variable ``WENART_DEADLINE``
(epoch seconds; set by ``scripts/pod_entry.sh``): after it no new attempt
starts and the manifest says ``"incomplete": true`` (exit 0).

Exit codes: 0 done (also when the deadline cut the run short), 1 when an
attempt or a gate reference failed (the view keeps the Cycles render and the
manifest says why), 2 for bad inputs (no M5 views, unknown camera or grid).

Round P1 (phase 3 of docs/roadmap_structure.md): ``run`` uses the phase-3 ladder 0.75 / 0.6 / 0.5 and the walls-and-openings
gate by default (``polish.yaml phase3.enabled``); ``--phase3 off`` (or ``WENART_POLISH_PHASE3=off``) gives the Milestone 13
ladder and the whole-image gate back. ``--all-rungs`` makes and gates every rung of the ladder (no early stop; the final
image is still the first accepted rung), for the polish A/B; ``sheets`` writes ``<cam>_ab_preview.jpg`` per view.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

from wenart.polish.runner import Deps, PolishError, run_polish


def env_deadline(environ=None) -> Optional[float]:
    """``WENART_DEADLINE`` as epoch seconds, None when unset or empty (ValueError when not a number)."""
    value = (os.environ if environ is None else environ).get("WENART_DEADLINE", "").strip()
    return float(value) if value else None


def summary(m: dict) -> str:
    """One line for the job log."""
    views = m.get("views") or []
    attempts = [a for v in views for a in v.get("attempts") or []]
    text = f"{m.get('kind')} {m.get('project')}: {len(views)} views, {len(attempts)} attempts"
    if m.get("kind") == "run":
        finals = Counter(v.get("final") for v in views)
        reasons = Counter(v.get("reason") for v in views if v.get("final") == "cycles")
        text += f", {finals.get('polished', 0)} polished, {finals.get('cycles', 0)} cycles"
        if reasons:
            text += " (" + ", ".join(f"{r} {n}" for r, n in sorted(reasons.items(), key=lambda x: str(x[0]))) + ")"
    else:
        ok = sum(1 for a in attempts if (a.get("gate") or {}).get("decision") == "accept" and not a.get("error"))
        text += f", {ok} accepted by the gate"
    if m.get("incomplete"):
        text += "; INCOMPLETE (deadline)"
    return text


def has_errors(m: dict) -> bool:
    """True when any attempt failed or a view could not be gated."""
    for v in m.get("views") or []:
        if v.get("error") or v.get("reason") == "error":
            return True
        if any(a.get("error") for a in v.get("attempts") or []):
            return True
    return False


def run_first_look(args, deps=None) -> int:
    """The ``first_look`` command (see ``wenart.polish.first_look``)."""
    from wenart.polish import first_look as FL
    from wenart.polish.config import load_config
    try:
        deadline = args.deadline if args.deadline is not None else env_deadline()
    except ValueError:
        print("ERROR WENART_DEADLINE is not a number", file=sys.stderr)
        return 2
    env = os.environ
    try:
        cfg = load_config(args.config)
        if args.inventory_only:
            out = Path(args.out) if args.out else Path(args.outputs) / "_first_look" / "first_look"
            out.mkdir(parents=True, exist_ok=True)
            inv = FL.inventory(args.outputs)
            FL._write_json(out / FL.INVENTORY_NAME, inv)
            print(f"inventory -> {out / FL.INVENTORY_NAME}: {len(inv['projects'])} project folders")
            return 0
        specs = FL.parse_view_list(args.view_list or env.get("POLISH_VIEW_LIST", "").strip() or FL.DEFAULT_VIEW_LIST)
        ladder = (args.ladder or env.get("WENART_POLISH_LADDER", "").strip() or FL.PC.FIRST_LOOK)
        extra = args.extra_rung or env.get("POLISH_EXTRA_RUNG", "").strip() in ("1", "true", "yes", "on")
        run = FL.FirstLookRun(specs, outputs_root=args.outputs, out_dir=args.out, cfg=cfg, ladder=ladder, extra_rung=extra,
                              rungs=args.rungs or env.get("POLISH_RUNGS", "").strip() or None, device=args.device,
                              deadline=deadline, deps=deps,
                              copy_passes=not (args.no_copy_passes or env.get("POLISH_COPY_PASSES", "1").strip() == "0"))
    except (ValueError, FL.FirstLookError) as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    m = run.execute()
    print(FL.summary(m))
    return 1 if FL.has_errors(m) else 0


def main(argv=None, deps: Optional[Deps] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m wenart.polish",
                                     description="AI polish of the Cycles renders (Z-Image-Turbo + ControlNet, gated)")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, views_default, help_text in (
            ("run", "all", "the attempt ladder on every view (the milestone result)"),
            ("sweep", "auto", "every setting of a grid on the sweep views, each gated, no early stop"),
            ("smoke", "auto", "4 settings on a few views, with timings (pod run 0)")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("--project-out", required=True, help="outputs/<project> (scene/, renders/ inside)")
        p.add_argument("--views", default=views_default,
                       help=f"cameras: {'all' if name == 'run' else 'auto'}"
                            + (", exterior (the exterior cameras)" if name == "run" else "")
                            + f" or a comma list (default {views_default})")
        p.add_argument("--out", default=None, help="output folder (default outputs/<p>/polish"
                       + ("" if name == "run" else f"/{name}") + ")")
        p.add_argument("--force", action="store_true", help="ignore the previous manifest (no reuse)")
        p.add_argument("--deadline", type=float, default=None,
                       help="epoch seconds after which no new attempt starts (default: $WENART_DEADLINE)")
        p.add_argument("--device", default="cuda", help="torch device (default cuda)")
        p.add_argument("--config", default=None, help="polish.yaml to use (default: wenart/polish/polish.yaml)")
        p.add_argument("--previews", choices=("final", "all", "none"), default=None,
                       help="preview JPEGs: final attempts (run default), all attempts at 960 px "
                            "(sweep/smoke default) or none")
        p.add_argument("--phase3", choices=("on", "off"), default=None,
                       help="phase-3 ladder and building-shell gate (default: polish.yaml phase3.enabled and "
                            "$WENART_POLISH_PHASE3 for run; for sweep and smoke the grid decides: grid phase3 is on)")
        if name == "run":
            p.add_argument("--all-rungs", action="store_true",
                           help="make and gate every rung of the ladder (no early stop), for the polish A/B")
        if name != "run":
            p.add_argument("--grid", default=name,
                           help=f"grid name of polish.yaml or a YAML/JSON file (default {name})")
    rp = sub.add_parser("report", help="rewrite polish_report.md from a manifest")
    rp.add_argument("manifest", help="polish_manifest.json")
    rp.add_argument("--out", default=None, help="report path (default: polish_report.md next to the manifest)")
    sp = sub.add_parser("sheets", help="A/B sheets of a run: Cycles | polished | gate overlay, one JPEG per view")
    sp.add_argument("manifest", help="polish_manifest.json of a run")
    sp.add_argument("--out", default=None, help="folder for <cam>_ab_preview.jpg (default: next to the manifest)")
    fp = sub.add_parser("first_look", help="first look 1A: named views repainted at full strength, measured only (no decision)")
    fp.add_argument("--view-list", default=None,
                    help="project:cam,cam project:cam ... (default $POLISH_VIEW_LIST, else the first-look default list)")
    fp.add_argument("--outputs", default="outputs", help="the volume's outputs/ folder (default outputs)")
    fp.add_argument("--out", default=None, help="output folder (default <outputs>/_first_look/first_look)")
    fp.add_argument("--ladder", default=None, help="named ladder of polish.yaml (default $WENART_POLISH_LADDER, else first_look)")
    fp.add_argument("--rungs", default=None, help="only these rungs, 1-based: 1,2,5 (default $POLISH_RUNGS, else all)")
    fp.add_argument("--extra-rung", action="store_true",
                    help="add the optional rung strength 1.0, depth, 1536x864 (default $POLISH_EXTRA_RUNG=1)")
    fp.add_argument("--no-copy-passes", action="store_true",
                    help="do not copy the passes views' PNG, passes and scene manifest to <out>/<p>/passes/ "
                         "(default: copy; env POLISH_COPY_PASSES=0 does the same)")
    fp.add_argument("--inventory-only", action="store_true", help="write inventory.json of the volume and stop")
    fp.add_argument("--deadline", type=float, default=None, help="epoch seconds (default: $WENART_DEADLINE)")
    fp.add_argument("--device", default="cuda", help="torch device (default cuda)")
    fp.add_argument("--config", default=None, help="polish.yaml to use")
    fs = sub.add_parser("first_look_sheets", help="one JPEG sheet per view of a first-look run (CPU only)")
    fs.add_argument("--results", required=True, help="a job's results folder, or the first_look folder itself")
    fs.add_argument("--out", required=True, help="folder for <project>__<cam>_first_look.jpg")
    args = parser.parse_args(argv)

    if args.command == "first_look_sheets":
        from wenart.polish.first_look_sheets import write_first_look_sheets
        written = write_first_look_sheets(Path(args.results), Path(args.out))
        print(f"first_look sheets -> {len(written)} written: " + ", ".join(p.name for p in written))
        return 0 if written else 2

    if args.command == "first_look":
        return run_first_look(args, deps if hasattr(deps, "gates_factory") else None)

    if args.command == "sheets":
        from wenart.polish.sheets import write_sheets
        mpath = Path(args.manifest)
        written = write_sheets(mpath, Path(args.out) if args.out else mpath.parent)
        print(f"sheets -> {len(written)} written: " + ", ".join(p.name for p in written))
        return 0

    if args.command == "report":
        from wenart.polish.report import write_report
        mpath = Path(args.manifest)
        m = json.loads(mpath.read_text(encoding="utf-8"))
        out = write_report(m, Path(args.out) if args.out else mpath.with_name("polish_report.md"))
        print(f"report -> {out}")
        return 0

    try:
        deadline = args.deadline if args.deadline is not None else env_deadline()
    except ValueError:
        print("ERROR WENART_DEADLINE is not a number", file=sys.stderr)
        return 2
    try:
        from wenart.polish.config import load_config
        cfg = load_config(args.config)
        m = run_polish(args.project_out, args.command, views=args.views, out_dir=args.out, force=args.force,
                       deadline=deadline, grid_name=getattr(args, "grid", None), cfg=cfg, device=args.device,
                       deps=deps, previews=args.previews,
                       phase3=None if args.phase3 is None else args.phase3 == "on",
                       **({"all_rungs": args.all_rungs} if args.command == "run" else {}))
    except PolishError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2
    print(summary(m))
    return 1 if has_errors(m) else 0


if __name__ == "__main__":
    raise SystemExit(main())
