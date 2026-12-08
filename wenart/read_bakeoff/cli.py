"""The command line of the reading bake-off (round P0, phase 0 of docs/roadmap_structure.md).

    python -m wenart.read_bakeoff build --out W                 # CPU, deterministic: items.json, truth.json, reading.json, images/
    python -m wenart.read_bakeoff run --arm rules --out W
    python -m wenart.read_bakeoff run --arm pod --key qwen|glm|agent --server http://host:port --out W   # or --serve on the pod
    python -m wenart.read_bakeoff export --out W --arm session [--to DIR]   # DIR: only packet.md and the images, anonymous ids
    python -m wenart.read_bakeoff import --out W --arm session --answers answers.json    # the ids of the packet (or real ones)
    python -m wenart.read_bakeoff summary --out W               # per arm, per question kind, per source
    python -m wenart.read_bakeoff review --out W                # review.md: images and every arm's answer side by side
    python -m wenart.read_bakeoff grade --out W --item ID --arm ARM --verdict right|wrong|partial

Arms: ``rules`` (the stored reading), ``pod`` (open-weight models on the pod's vLLM servers), ``session`` (answers read off
the packet's images and imported). No closed model and no web API is called by any command.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from wenart.read_bakeoff import arms as AR
from wenart.read_bakeoff import schemas as S


def _kinds(text):
    return [t.strip() for t in text.split(",") if t.strip()] if text else None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m wenart.read_bakeoff", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="items.json, truth.json, reading.json and images/ (CPU, deterministic)")
    b.add_argument("--out", required=True)
    b.add_argument("--work", default=None, help="DXF conversions and the fuzz projects (default <out>/_work)")
    b.add_argument("--only", default=None, help="comma list: only these real projects")
    b.add_argument("--no-synthetic", action="store_true")
    b.add_argument("--fuzz-items", type=int, default=30)

    r = sub.add_parser("run", help="one arm answers the items")
    r.add_argument("--arm", required=True, choices=("rules", "pod"))
    r.add_argument("--out", required=True)
    r.add_argument("--key", default=None, help="pod: check.yaml models key (qwen, glm, agent)")
    r.add_argument("--server", default=None, help="pod: base URL of a running vLLM server")
    r.add_argument("--serve", action="store_true", help="pod: start the vLLM server of --key here (the pod job)")
    r.add_argument("--server-flags", default="", help="pod --serve: appended to vllm serve")
    r.add_argument("--job-dir", default=None)
    r.add_argument("--logs-dir", default=None)
    r.add_argument("--deadline", type=float, default=None, help="epoch seconds: nothing new is sent after it")
    r.add_argument("--kinds", default=None, help="comma list of kinds or numbers (region_class,Q5,...)")
    r.add_argument("--limit", type=int, default=None)
    r.add_argument("--redo", action="store_true", help="ask again the items already answered")

    e = sub.add_parser("export", help="packet.md of the session arm")
    e.add_argument("--out", required=True)
    e.add_argument("--arm", default="session", type=AR.session_arm, help="session or session_<name>")
    e.add_argument("--to", default=None, help="the packet folder (default <out>/packet): packet.md and images only")
    e.add_argument("--kinds", default=None)
    e.add_argument("--limit", type=int, default=None)

    i = sub.add_parser("import", help="load answers.json into an arm (session)")
    i.add_argument("--out", required=True)
    i.add_argument("--arm", default="session", type=AR.session_arm, help="session or session_<name>")
    i.add_argument("--answers", required=True)

    s = sub.add_parser("summary", help="per arm and kind: accuracy on labelled items, grades, seconds, tokens")
    s.add_argument("--out", required=True)

    v = sub.add_parser("review", help="review.md for the items without a label")
    v.add_argument("--out", required=True)
    v.add_argument("--all", action="store_true", help="every item, labelled ones too")

    g = sub.add_parser("grade", help="record a human grade")
    g.add_argument("--out", required=True)
    g.add_argument("--item", required=True)
    g.add_argument("--arm", required=True)
    g.add_argument("--verdict", required=True, choices=("right", "wrong", "partial"))

    a = p.parse_args(argv)
    out = Path(a.out)
    if a.cmd == "build":
        from wenart.read_bakeoff import build as BD
        work = Path(a.work) if a.work else out / "_work"
        BD.build(out, work=work, only=_kinds(a.only), synthetic=not a.no_synthetic, fuzz_items=a.fuzz_items)
        return 0
    from wenart.read_bakeoff import score as SC
    if a.cmd == "run":
        if a.arm == "rules":
            d = AR.run_rules(out, _kinds(a.kinds), a.limit)
            print(f"rules: {len(d['answers'])} items answered from the stored reading, "
                  f"{sum(1 for x in d['answers'].values() if x['abstained'])} with no reading at the place")
            return 0
        if not a.key:
            print("run --arm pod needs --key qwen|glm|agent", file=sys.stderr)
            return 2
        if not (a.server or a.serve):
            print("run --arm pod needs --server URL or --serve", file=sys.stderr)
            return 2
        AR.run_pod(out, a.key, server=a.server, serve=a.serve, kinds=_kinds(a.kinds), limit=a.limit, redo=a.redo,
                   deadline=a.deadline, server_flags=a.server_flags,
                   job_dir=Path(a.job_dir) if a.job_dir else None, logs_dir=Path(a.logs_dir) if a.logs_dir else None)
        return 0
    if a.cmd == "export":
        path = AR.export_packet(out, a.to, _kinds(a.kinds), a.limit)
        print(f"packet: {path} ({len(AR.load_items(out, _kinds(a.kinds), a.limit))} items; the id map is {out / AR.IDMAP})")
        return 0
    if a.cmd == "import":
        rep = AR.import_answers(out, a.arm, Path(a.answers))
        print(f"{a.arm}: {rep['stored']} answers stored; {len(rep['invalid'])} invalid skipped; "
              f"{len(rep['unknown'])} unknown ids skipped")
        for iid, errs in rep["invalid"].items():
            print(f"  invalid {iid}: {'; '.join(errs[:3])}")
        for iid in rep["unknown"]:
            print(f"  unknown {iid}")
        return 0
    if a.cmd == "summary":
        SC.summary(out)
        return 0
    if a.cmd == "review":
        print(SC.review(out, a.all))
        return 0
    if a.cmd == "grade":
        SC.grade(out, a.item, a.arm, a.verdict)
        print(f"graded {a.item} / {a.arm}: {a.verdict}")
        return 0
    return 2
