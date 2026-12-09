"""``python -m wenart.reading_agent <cmd>``: the reasoning reader's harness (round R1, phase 2 of docs/roadmap_structure.md).

    packet --project P --out W/P [--round n] [--reading DIR]     the reader's packet (packet.md, images, draft.json, questions.json, tools.md)

The reader (a person or an agent of a Claude Code session) runs outside the pipeline: it reads the packet and writes one
``proposals.json``. No command here calls a model, an HTTP service or needs a key.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.reading_agent", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    pk = sub.add_parser("packet", help="the reader's packet of a project")
    pk.add_argument("--project", required=True)
    pk.add_argument("--out", required=True, help="the packet folder (W/<project>)")
    pk.add_argument("--round", type=int, default=1, dest="round_n", help="the round (2 and later adds feedback.md)")
    pk.add_argument("--reading", default=None, help="a fresh reading folder (building.json, sheets.json) or a corpus folder "
                                                     "(default: the stored reading of results/readings)")
    pk.add_argument("--projects-dir", default=None, help="the folder of the project folders (default: projects/)")
    pk.add_argument("--loop-dir", default=None, help="the structure loop's results (default: results/loop)")
    pk.add_argument("--refresh-check", action="store_true", help="run the self-check again even when the packet has its result")

    args = ap.parse_args(argv)
    if args.cmd == "packet":
        from wenart.reading_agent import packet as PK

        m = PK.make(args.project, Path(args.out), round_n=args.round_n, reading=Path(args.reading) if args.reading else None,
                    projects_dir=Path(args.projects_dir) if args.projects_dir else None,
                    loop_dir=Path(args.loop_dir) if args.loop_dir else None, refresh_check=args.refresh_check)
        print(f"packet {args.out}: {m['counts']}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
