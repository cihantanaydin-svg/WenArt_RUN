"""python -m wenart.judging pairs|tally  (see core.py)."""
from __future__ import annotations

import argparse
import sys

from . import core


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.judging", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pairs", help="prepare blind judge batches from a spec")
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--max-side", type=int, default=1600)
    t = sub.add_parser("tally", help="unblind the judges' answers and count the votes")
    t.add_argument("--dir", required=True)
    t.add_argument("--answers", required=True)
    t.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "pairs":
        r = core.make_pairs(a.spec, a.out, seed=a.seed, batch_size=a.batch_size, max_side=a.max_side)
        print(f"{r['tasks']} tasks in {r['batches']} batches -> {a.out}/public (key: {a.out}/private/key.json)")
    else:
        r = core.tally(a.dir, a.answers, a.out)
        print(f"{len(r['comparisons'])} items: x {r['summary']['x']}, y {r['summary']['y']}, tie "
              f"{r['summary']['tie']}; {len(r['rejected'])} answers rejected -> {a.out}/results.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
