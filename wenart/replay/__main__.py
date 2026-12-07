"""``python -m wenart.replay run | corpus`` (module docstring of ``wenart.replay``)."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from wenart.replay import corpus as C


def cmd_corpus(args) -> int:
    work = Path(args.work)
    found = C.collect(work)
    if not found:
        print(f"no building.json under {work}/outputs/<project>/")
        return 2
    corpus = Path(args.corpus)
    res = C.compare(found, corpus)
    print(f"corpus {corpus}: {len(res['same'])} same, {len(res['differs'])} differ, {len(res['new'])} new, "
          f"{len(res['missing'])} not in the work folder")
    for key in ("differs", "new"):
        for n in res[key]:
            print(f"  {key}: {n}")
    if args.update:
        from wenart.preflight.__main__ import left_out

        index = C.update(found, corpus, left_out=left_out(), note=args.note or "")
        print(f"corpus rewritten: {len(found)} project(s), {C.total_bytes(corpus) / 1e6:.2f} MB, "
              f"repo commit {index['repo_commit']}, readings made at {', '.join(index['pipeline_commits'])}")
        return 0
    if res["differs"] or res["new"]:
        print("nothing written (give --update to rewrite the corpus files and index.json)")
        return 1
    return 0


def cmd_run(args) -> int:
    from wenart.replay import run as R

    projects = [p for p in (args.projects or "").replace(" ", "").split(",") if p] or None
    jobs = args.jobs if args.jobs else min(4, os.cpu_count() or 1)
    res = R.run(projects, Path(args.work) if args.work else None, Path(args.corpus), jobs=jobs, deep=args.deep,
                bare=args.bare)
    print()
    print(res["summary"])
    print(f"reports: {res['work']}/replay/<project>/replay.md and summary.md")
    over = res["seconds"] > R.BUDGET_S and not projects
    if over:
        print(f"over the budget: {res['seconds']:.0f} s > {R.BUDGET_S:.0f} s for the whole corpus")
    return 1 if (res["failed"] or res["stale"]) else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m wenart.replay", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("corpus", help="collect the readings of a pre-flight work folder; report what differs, "
                                      "rewrite with --update")
    c.add_argument("--work", required=True, help="a pre-flight work folder (W/outputs/<p>/building.json)")
    c.add_argument("--corpus", default=str(C.CORPUS_DIR))
    c.add_argument("--update", action="store_true", help="rewrite the committed files and index.json")
    c.add_argument("--note", default="", help="a line for index.json (where the readings come from)")
    c.set_defaults(fn=cmd_corpus)
    r = sub.add_parser("run", help="replay every consumer over the corpus (exit 1 on a failure)")
    r.add_argument("--projects", default="", help="comma-separated corpus projects (default: all)")
    r.add_argument("--work", default="", help="work folder (default: under the scratch area or outputs/replay/)")
    r.add_argument("--corpus", default=str(C.CORPUS_DIR))
    r.add_argument("--jobs", type=int, default=0, help="projects in parallel, one process each (default min(4, cores))")
    r.add_argument("--deep", action="store_true",
                   help="also run prepare (the architect's default search; minutes on a big project)")
    r.add_argument("--bare", action="store_true",
                   help="also plan the structure profile's bare building (prepare_once; the site plan costs 8 to 30 s a "
                        "project; the bare building is always checked against the schema and the contracts)")
    r.set_defaults(fn=cmd_run)
    args = p.parse_args(argv)
    return int(args.fn(args) or 0)


if __name__ == "__main__":
    sys.exit(main())
