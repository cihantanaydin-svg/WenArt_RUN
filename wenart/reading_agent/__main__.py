"""``python -m wenart.reading_agent <cmd>``: the reasoning reader's harness (round R1, phase 2 of docs/roadmap_structure.md).

    packet --project P --out W/P [--round n] [--reading DIR | --stored] [--work W]   the reader's packet (packet.md, images, draft.json,
                                                                  questions.json, tools.md) on a FRESH reading of the project by default
    verify --project P --packet W/P --proposals F --out W/P/round<n>/   measure every proposal: verdicts.json, feedback.md, log
    apply --project P --packet W/P --verdicts V --out W/P/round<n>/apply [--no-rerun]   pin the accepted ones, run the stages again
    gate --work W [--projects a,b] [--round n] [--out D]         what the decisions did: loop findings, self-check, the user's corrections (gate.md, gate_summary.json; per project round<n>/gate.json)
    publish --work W --project P [--round n] [--results-dir R]  copy accepted.json to results/reading_agent/ (R = that folder itself, not results/) only when that round's gate holds
    check --proposals F                                          read a proposals file: ok, or the lines of its faults (nothing is written)
    measure --project P --packet W/P --what distance|area|text|layers|zoom|lines --at ID [--to ID]   the reader's instrument (JSON)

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
    pk.add_argument("--reading", default=None, help="a reading folder (building.json, sheets.json) or a corpus folder "
                                                     "(default: a fresh reading: the project's own ingest at this commit)")
    pk.add_argument("--stored", action="store_true", help="use the stored reading of results/readings (no line sets, no gap decisions)")
    pk.add_argument("--work", default=None, help="the pre-flight's work folder: the fresh reading is read from W/outputs/<project> when it "
                                                 "holds one at this commit, else made there (default: <out>/work)")
    pk.add_argument("--projects-dir", default=None, help="the folder of the project folders (default: projects/)")
    pk.add_argument("--loop-dir", default=None, help="the structure loop's results (default: results/loop)")
    pk.add_argument("--refresh-check", action="store_true", help="run the self-check again even when the packet has its result")

    ms = sub.add_parser("measure", help="measure one thing of the drawing (JSON out)")
    ms.add_argument("--project", required=True)
    ms.add_argument("--packet", required=True, help="the packet folder (W/<project>)")
    ms.add_argument("--what", required=True, choices=["distance", "area", "text", "layers", "zoom", "lines", "elevation"])
    ms.add_argument("--at", required=True, help="an id of the draft, a handle, or image:<name>:x0,y0,x1,y1")
    ms.add_argument("--to", default=None, help="the second id (distance; a zoom that holds both)")
    ms.add_argument("--projects-dir", default=None)

    vf = sub.add_parser("verify", help="measure every proposal against the drawing")
    vf.add_argument("--project", required=True)
    vf.add_argument("--packet", required=True)
    vf.add_argument("--proposals", required=True)
    vf.add_argument("--out", required=True, help="the round folder (W/<project>/round<n>/)")
    vf.add_argument("--reader-packet", default=None, help="the packet folder the reader looked at, when it is not this one: the question and "
                    "finding ids of the file are mapped to this packet by their text (a file written for another packet is refused without it)")
    vf.add_argument("--allow-unnamed-packet", action="store_true", help="take a file with no \"packet\" field as it stands (its ids are taken for this "
                    "packet's, or for --reader-packet's); without it such a file is refused")
    vf.add_argument("--allow-commit-mismatch", action="store_true", help="verify a packet that was made at another commit than this code (its "
                    "baseline cannot be made; the published anchors then stand unmeasured and are labelled inferred; logged)")
    vf.add_argument("--projects-dir", default=None)

    ap_ = sub.add_parser("apply", help="pin the accepted proposals and run the stages again with them")
    ap_.add_argument("--project", required=True)
    ap_.add_argument("--packet", required=True)
    ap_.add_argument("--verdicts", required=True, help="verdicts.json of verify")
    ap_.add_argument("--out", required=True, help="the apply folder (accepted.json, apply.md, rerun/)")
    ap_.add_argument("--no-rerun", action="store_true", help="write accepted.json only; do not run the ingest again")
    ap_.add_argument("--projects-dir", default=None)

    gt = sub.add_parser("gate", help="what the accepted decisions did to each project (loop findings, self-check, user corrections)")
    gt.add_argument("--work", required=True, help="the work folder: W/<project>/ (packet) and W/<project>/round<n>/apply/")
    gt.add_argument("--projects", default=None, help="comma list (default: every project of the work folder)")
    gt.add_argument("--round", type=int, default=None, dest="round_n")
    gt.add_argument("--loop-dir", default=None, help="the structure loop's results (default: results/loop)")
    gt.add_argument("--out", default=None, help="where gate.md and the summary (gate_summary.json, and gate.json unless that is a round's record) go "
                    "(default: the work folder); the per-project record is always W/<project>/round<n>/gate.json")
    gt.add_argument("--results-dir", default=None, help="the PUBLISHED folder itself, results/reading_agent (holding <project>/accepted.json); "
                    "the same one `publish` gets (default: results/reading_agent)")
    gt.add_argument("--projects-dir", default=None, help="the folder of the project folders (default: projects/)")

    pb = sub.add_parser("publish", help="copy accepted.json to results/reading_agent/<project>/ (only after the gate of the round holds)")
    pb.add_argument("--work", required=True)
    pb.add_argument("--project", required=True)
    pb.add_argument("--round", type=int, default=None, dest="round_n")
    pb.add_argument("--results-dir", default=None, help="the PUBLISHED folder itself, results/reading_agent (it holds <project>/accepted.json), not results/ "
                    "(a folder that holds reading_agent/ is resolved to it, logged); give the same one to `gate`")

    ck = sub.add_parser("check", help="check a proposals file against the strict format")
    ck.add_argument("--proposals", required=True)

    args = ap.parse_args(argv)
    if args.cmd == "verify":
        from wenart.reading_agent import fresh as FR
        from wenart.reading_agent import verify as VF
        from wenart.reading_agent.source import read_json_or_none

        pc = (read_json_or_none(Path(args.packet) / "draft.json") or {}).get("reading_commit")
        mismatch = None
        if not FR.same_commit(pc, FR.head()):       # review pass 1 of round R6 (finding 3): a packet of another commit is no ground for a measure
            if not args.allow_commit_mismatch:
                print(f"verify refused: the packet's reading is of commit {pc or 'unknown'}, this code is {FR.head() or 'unknown'}: make the packet "
                      "again at this commit (or pass --allow-commit-mismatch: the published anchors then stand unmeasured and are labelled inferred)")
                return 1
            print(f"verify: --allow-commit-mismatch: the packet is of commit {pc or 'unknown'}, this code is {FR.head() or 'unknown'} (logged)")
            mismatch = {"packet_commit": pc, "code_commit": FR.head()}
        res = VF.verify(args.project, Path(args.packet), Path(args.proposals), Path(args.out),
                        Path(args.projects_dir) if args.projects_dir else None,
                        reader_packet=Path(args.reader_packet) if args.reader_packet else None,
                        allow_unnamed_packet=args.allow_unnamed_packet, commit_mismatch=mismatch)
        if res["rejected_whole"]:
            print("the file is rejected whole:\n" + "\n".join(res["rejected_whole"]))
            return 1
        print(f"verify {args.project}: {res['counts']} -> {args.out}")
        return 0
    if args.cmd == "apply":
        from wenart.reading_agent import apply as AP

        try:
            res = AP.apply(args.project, Path(args.packet), Path(args.verdicts), Path(args.out),
                           Path(args.projects_dir) if args.projects_dir else None, do_rerun=not args.no_rerun)
        except ValueError as exc:
            print(f"apply refused: {exc}")
            return 1
        print(f"apply {args.project}: {res['counts']} -> {args.out}"
              + (f"; outcomes {res['rerun']['counts']}" if res.get("rerun") else ""))
        return 0
    if args.cmd == "publish":
        from wenart.reading_agent import apply as AP

        try:
            res = AP.publish(Path(args.work), args.project, args.round_n, Path(args.results_dir) if args.results_dir else None)
        except ValueError as exc:
            print(f"publish refused: {exc}")
            return 1
        if res.get("resolved"):
            print(res["resolved"])
        print(f"published {args.project} round {res['round']} -> {res['published']}")
        return 0
    if args.cmd == "gate":
        from wenart.reading_agent import gate as GT

        doc = GT.gate(Path(args.work), [p for p in (args.projects or "").split(",") if p] or None, args.round_n, args.loop_dir, None, args.out,
                      args.projects_dir, args.results_dir)
        print((Path(args.out) if args.out else Path(args.work)).joinpath("gate.md").read_text(encoding="utf-8"))
        return 1 if doc["falls"] else 0
    if args.cmd == "check":
        from wenart.reading_agent import schemas as SC

        try:
            doc = SC.load(args.proposals)
        except SC.Rejected as exc:
            print("\n".join(exc.problems))
            return 1
        print(f"ok: {len(doc['proposals'])} proposals")
        return 0
    if args.cmd == "measure":
        import json

        from wenart.reading_agent import measure as MS
        from wenart.reading_agent.source import Source

        src = Source.from_packet(Path(args.packet), Path(args.projects_dir) if args.projects_dir else None)
        res = MS.measure(src, args.what, args.at, args.to, packet=Path(args.packet))
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return 1 if "error" in res else 0
    if args.cmd == "packet":
        from wenart.reading_agent import packet as PK

        if args.stored and args.reading:
            print("--stored and --reading name two readings: use one")
            return 2
        m = PK.make(args.project, Path(args.out), round_n=args.round_n, reading=Path(args.reading) if args.reading else None,
                    projects_dir=Path(args.projects_dir) if args.projects_dir else None,
                    loop_dir=Path(args.loop_dir) if args.loop_dir else None, refresh_check=args.refresh_check,
                    stored=args.stored, work=Path(args.work) if args.work else None)
        print(f"packet {args.out}: {m['counts']}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
