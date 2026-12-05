"""``python -m wenart.reading_check check --out <pipeline output> [--sheets]`` (the reading self-check, its comparison
sheets), ``python -m wenart.reading_check regress [--projects ...] [--update]`` (the reading regression set),
``python -m wenart.reading_check zip --out <reading> --results <run results> --project <p> --dest <zip>`` (a structure
run's zip: renders and comparison sheets together, ``pack``), ``python -m wenart.reading_check truth accept
--projects ... [--work DIR] [--fresh] [--allow-drift]`` (store the reading the user accepted), ``truth build
[--projects ...]`` (derive the truth: the accepted reading plus a replay of the user's correction records by place;
6 Nov 2026), ``truth add`` / ``truth remove`` (record a user correction and rebuild, ``truth``) and
``python -m wenart.reading_check score [--projects ...] [--work DIR] [--fresh] [--update] [--gate]`` (the reading
score against the truth, ``score``; Milestone 14 R1, 4 Nov 2026). ``--fresh`` reads a project again even when
``--work`` already holds its reading. 5 Nov 2026: ``remark add|list|show|redo`` (a user's review remark as a
correction record with a crop), ``stability`` (the reading under mirror, rotation, unit and layer changes) and
``crossdoc`` (the cross-document checks RC8-RC12) are reachable here as well, each with its own parser
(``python -m wenart.reading_check crossdoc --help``); and ``raster`` (5 Nov 2026, Milestone 14 R4: the raster second
opinion RC13, ``raster check|calibrate|projects``); ``sense`` (6 Nov 2026, Milestone 14 R6: the architectural-sense
checks RC14, ``sense check|trust``); ``ranker retrain|train|evaluate|explain|label`` (Milestone 14 R3, the ranker of
the reader's decisions); and ``loop prepare|ingest|queue`` (5 Dec 2026, Milestone 15 round L1: the structure loop's CPU
side, ``wenart.reading_check.loop``)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


# 5 Nov 2026 (Milestone 14): the modules with a command line of their own, reachable here as subcommands too
# (``python -m wenart.reading_check remark add ...``); each keeps its own parser.
DELEGATED = {"remark": ("wenart.reading_check.remark", "main"), "stability": ("wenart.reading_check.stability", "main"),
             "crossdoc": ("wenart.reading_check.crossdoc", "_main"),
             "raster": ("wenart.reading_check.raster_opinion", "main"),
             "sense": ("wenart.reading_check.sense", "main"),
             # 6 Nov 2026 (Milestone 14 R6): the vision critic RC15 (``critic prepare|ask|calibrate|store|questions``)
             "critic": ("wenart.reading_check.critic", "main"),
             # 13 Nov 2026: the stair integrity check RC16 (``stairs --out DIR``)
             "stairs": ("wenart.reading_check.stairs", "main"),
             # 21 Nov 2026: the Turkish building and fire regulations RC18 (``regulations --out DIR``)
             "regulations": ("wenart.reading_check.regulations", "main"),
             # 5 Nov 2026 (Milestone 14 R3): the ranker of the reader's decisions (retrain, train, evaluate, explain,
             # label; ``evaluate`` because the sandbox refuses the word eval)
             "ranker": ("wenart.reading_check.ranker", "main"),
             # 20 Nov 2026: loops A and B (labels from agreement, questions, the ranker as a contextual bandit)
             "bandit": ("wenart.reading_check.bandit", "main"),
             # 22 Nov 2026: the self-tuning of the reader's thresholds (``tune list|search|read``)
             "tune": ("wenart.reading_check.tune", "main"),
             # 22 Nov 2026: read twice (a harmless change of the drawing; what differs is low confidence)
             "twice": ("wenart.reading_check.twice", "main"),
             # 22 Nov 2026: the RL pilot's CPU side (``rl_pilot build|filter|fewshot``; ``sample|train`` on the pod)
             "rl_pilot": ("wenart.reading_check.rl_pilot", "main"),
             # 23 Nov 2026: RL try 2, the training questions from the dataset bench (``rl_bench build|filter|...``)
             "rl_bench": ("wenart.reading_check.rl_bench", "main"),
             # 22 Nov 2026: the weak-spot hunter (``weak rank|hunt``)
             "weak": ("wenart.reading_check.weak_spots", "main"),
             # 5 Dec 2026 (round L1, Milestone 15): the structure loop's CPU side (``loop prepare|ingest|queue``)
             "loop": ("wenart.reading_check.loop", "main")}


def main(argv=None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    if args_in and args_in[0] in DELEGATED:
        import importlib
        module, fn = DELEGATED[args_in[0]]
        return int(getattr(importlib.import_module(module), fn)(args_in[1:]) or 0)
    ap = argparse.ArgumentParser(prog="python -m wenart.reading_check")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check a pipeline output against its drawing")
    c.add_argument("--out", required=True, help="the pipeline output folder (building.json, sheets.json, converted/)")
    c.add_argument("--sheets", action="store_true", help="also draw the comparison sheets (a few minutes)")
    r = sub.add_parser("regress", help="read the regression projects and compare their key numbers with the baseline")
    r.add_argument("--projects", default=None, help="comma separated (default: every baseline)")
    r.add_argument("--update", action="store_true", help="write the new numbers as the baseline")
    r.add_argument("--work", default=None, help="work folder for the readings (default: a temporary folder)")
    z = sub.add_parser("zip", help="a structure run's zip: the pod's renders with the comparison sheets")
    z.add_argument("--out", required=True, help="the local reading of the run's commit (building.json, converted/)")
    z.add_argument("--results", required=True, help="the run's collected results folder (runs/<job>/results)")
    z.add_argument("--project", required=True)
    z.add_argument("--dest", required=True, help="the zip to write")
    t = sub.add_parser("truth", help="the truth: `truth build` derives results/reading_truth/<project>.json: a real "
                                     "project's from the user's correction records only (sparse, 6 Nov 2026), a "
                                     "synthetic project's from its exact truth and the records (a replay by place); "
                                     "`truth accept` stores a reading the user explicitly accepted after looking at it "
                                     "(results/reading_accepted/; none now); `truth add` / `truth remove` record a "
                                     "user correction and rebuild; `truth move --correction C --reading DIR --id a,b "
                                     "--text ... --why ...` moves a record's machine-located geometry with the user's "
                                     "OK (logged in the record); `truth scope --project p --correction C --levels "
                                     "L1,L2 --question ... --text ... --why ...` narrows a record to the storeys the "
                                     "user's answer names (30 Nov 2026; logged in the record); `truth exclude "
                                     "--project p --level L --text ...` keeps the user's word that a level's drawing "
                                     "is ignored (a brief input)")
    t.add_argument("action", choices=["accept", "build", "add", "remove", "move", "scope", "exclude"])
    t.add_argument("--projects", default=None, help="accept/build: comma separated (build's default: every synthetic "
                                                    "project with a truth, every real project with an applicable "
                                                    "correction record; the full build also removes a real truth "
                                                    "whose records are gone)")
    t.add_argument("--work", default=None, help="accept: work folder for the readings (a reading there is used again)")
    t.add_argument("--fresh", action="store_true", help="accept: read again even when --work holds a reading")
    t.add_argument("--allow-drift", action="store_true",
                   help="accept: store a reading that drifted from the accepted baseline, marked status drifted")
    t.add_argument("--user-said", dest="user_said", default=None,
                   help="accept: the user's own words accepting this reading (needed when the baseline's accepted_on "
                        "is older than the reading's commit; stored in the accepted file)")
    t.add_argument("--project", default=None, help="add/remove: the project")
    t.add_argument("--level", default=None, help="add/remove: the level id (L0, L-1 ...)")
    t.add_argument("--kind", default=None, choices=["room", "door", "window", "opening", "wall", "stair", "level"],
                   help="add/remove: the element kind")
    t.add_argument("--source", default=None, choices=["user_correction"],
                   help="add/remove: the element's source (only user_correction)")
    t.add_argument("--correction", default=None, help="add/remove: the record the operation joins (C0012: accepted, "
                                                      "with the user's words, of the same project)")
    t.add_argument("--text", default=None, help="add/remove without --correction: the user's own words (a new record); "
                                                "move: the user's words of the OK; exclude: the user's words")
    t.add_argument("--lesson", default=None, help="add/remove with --text: the lesson id the record states")
    t.add_argument("--reader-answer", dest="reader_answer", default=None, help="add/remove with --text")
    t.add_argument("--right-answer", dest="right_answer", default=None, help="add/remove with --text")
    t.add_argument("--confirm", action="store_true", help="add: confirm the element at the place as it is")
    t.add_argument("--retype", action="store_true", help="add: change the type (label) of the element at the place, "
                                                         "keeping its geometry")
    t.add_argument("--date", default=None, help="add/remove: the date of the correction (default today)")
    t.add_argument("--id", default=None, help="add/remove: an element by id, turned into its place: the reader's id "
                                             "in --reading, or a truth id of the current truth file; move: the "
                                             "reading's element ids at the new place, comma separated")
    t.add_argument("--reading", default=None, help="add/remove/move: the reading (folder or building.json) --id is "
                                                   "from; the place is also stored in the drawing's frame from it")
    t.add_argument("--center", default=None, help="x,y in building metres (door, window, opening, stair, room)")
    t.add_argument("--width", default=None, help="door / window / opening width in metres")
    t.add_argument("--wall-id", dest="wall_id", default=None)
    t.add_argument("--label", default=None, help="room label (or the level's label with --kind level)")
    t.add_argument("--room-type", dest="room_type", default=None)
    t.add_argument("--area", default=None, help="room area in m2")
    t.add_argument("--polygon", default=None, help="room polygon 'x,y;x,y;...' in building metres")
    t.add_argument("--start", default=None, help="wall start x,y")
    t.add_argument("--end", default=None, help="wall end x,y")
    t.add_argument("--thickness", default=None, help="wall thickness in metres")
    t.add_argument("--size", default=None, help="stair footprint 'w,d' in metres")
    t.add_argument("--turn", default=None, help="stair turn: straight, U, other")
    t.add_argument("--elevation", default=None, help="level elevation (with --kind level)")
    t.add_argument("--order", default=None, help="level order (with --kind level)")
    t.add_argument("--why", default=None, help="move: the reason logged in the record; exclude: the brief input's "
                                               "reason")
    t.add_argument("--ops", default=None, help="move: the record's operation numbers to move (default: every "
                                               "operation of --kind on --level)")
    t.add_argument("--levels", default=None, help="scope: the storeys the record holds on (comma separated)")
    t.add_argument("--question", default=None, help="scope: the question the user answered")
    s = sub.add_parser("score", help="score the readings against the truth (results/reading_truth/)")
    s.add_argument("--projects", default=None, help="comma separated (default: every project with a truth file)")
    s.add_argument("--work", default=None, help="work folder for the readings (a reading already there is used again)")
    s.add_argument("--fresh", action="store_true", help="read again even when --work holds a reading")
    s.add_argument("--update", action="store_true", help="append the entry to results/reading_scores.json")
    s.add_argument("--gate", action="store_true", help="exit 1 when the score fell against the last stored entry")
    args = ap.parse_args(argv)
    import wenart.reading_check as RC
    if args.cmd == "truth":
        from wenart.reading_check import truth as TR
        return TR.main(args)
    if args.cmd == "score":
        from wenart.reading_check import score as SC
        return SC.main(args)
    if args.cmd == "zip":
        from wenart.reading_check import pack as PK
        print(PK.pack(args.out, args.results, args.project, args.dest))
        return 0
    if args.cmd == "check":
        res = RC.check(args.out)
        d = RC.write(args.out, res)
        if args.sheets:
            from wenart.reading_check import sheets as SH
            SH.draw(args.out, res)
        print(f"reading check {res.get('project')}: {res['verdict']} ({res['counts']}) -> {d}")
        return 0 if res["verdict"] == "ready" else 1
    from wenart.reading_check import regress as RG
    return RG.main(args)


if __name__ == "__main__":
    sys.exit(main())
