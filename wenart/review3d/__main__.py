"""``python -m wenart.review3d views | sheet`` (module docstring of ``wenart.review3d``)."""
from __future__ import annotations

import argparse
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.review3d", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("views", help="the model and the drawings side by side: storeys, facades, sections, bird's-eye views")
    v.add_argument("--project", required=True)
    v.add_argument("--work", required=True)
    v.add_argument("--blender", default=None, help="the Blender 5.2.2 binary (default $WENART_BLENDER, /home/user/tools/blender/blender)")
    v.add_argument("--building", default=None, help="build this building JSON (a building_final.json-like file) instead of the pre-flight path")
    v.add_argument("--project-out", default=None, help="the project's output for the drawings (default <work>/outputs/<project>)")
    v.add_argument("--only", default=None, help="comma separated view kinds (storey, facade, section, birdseye) or view ids (storey_L1)")
    v.add_argument("--packet", action="store_true", help="also make the reading-agent packet and add its ids (gaps, line sets, walls) to the storey views")
    v.add_argument("--reuse-renders", action="store_true", help="make the pictures again from the model renders already in --work (same model only)")
    v.add_argument("--fresh", action="store_true", help="build again even when a finished build is in --work")
    s = sub.add_parser("sheet", help="before/after sheets of two views runs")
    s.add_argument("--project", required=True)
    s.add_argument("--work", required=True, help="(not used to read: --before and --after name the two work folders)")
    s.add_argument("--before", required=True)
    s.add_argument("--after", required=True)
    s.add_argument("--out", required=True)
    ip = sub.add_parser("inspect-pack", help="a fresh packet and one folder per view for the inspector subagents")
    ip.add_argument("--project", required=True)
    ip.add_argument("--work", required=True)
    ip.add_argument("--out", required=True)
    ip.add_argument("--round", type=int, default=1, dest="round_n")
    ip.add_argument("--blender", default=None)
    ip.add_argument("--reuse-packet", action="store_true", help="keep the packet already in <work>/<project> (same commit only)")
    ip.add_argument("--reuse-renders", action="store_true", help="keep the model renders already in <work> (same model only)")
    co = sub.add_parser("collect", help="the inspectors' answer files (<view id>.json) -> one strict proposals file for reading_agent verify")
    co.add_argument("--project", required=True)
    co.add_argument("--work", required=True)
    co.add_argument("--answers", required=True)
    co.add_argument("--out", required=True)
    co.add_argument("--model", default="Claude inspector", help="the model name written into the proposals file")
    co.add_argument("--round", type=int, default=1, dest="round_n")
    rd = sub.add_parser("round", help="verify, apply, rebuild with the accepted edits, render the touched views, write the judging spec")
    rd.add_argument("--project", required=True)
    rd.add_argument("--work", required=True)
    rd.add_argument("--proposals", required=True)
    rd.add_argument("--round", type=int, required=True, dest="round_n")
    rd.add_argument("--out", required=True)
    rd.add_argument("--blender", default=None)
    st = sub.add_parser("settle", help="keep the edits the judges favoured, undo the rest, rebuild once, sheets and edits.md")
    st.add_argument("--project", required=True)
    st.add_argument("--work", required=True)
    st.add_argument("--round-dir", required=True)
    st.add_argument("--tally", required=True, help="results.json of `python -m wenart.judging tally`")
    st.add_argument("--blender", default=None)
    a = ap.parse_args(argv)
    if a.cmd == "inspect-pack":
        from wenart.review3d import inspectpack as IP

        IP.inspect_pack(a.project, a.work, a.out, a.round_n, a.blender, a.reuse_packet, a.reuse_renders, log=lambda m: print(m, flush=True))
        return 0
    if a.cmd == "collect":
        from wenart.review3d import collect as CO

        res = CO.collect(a.project, a.work, a.answers, a.out, a.model, a.round_n)
        print(res)
        return 1 if res["format_problems"] else 0
    if a.cmd == "round":
        from wenart.review3d import rounds as RD

        RD.run_round(a.project, a.work, a.proposals, a.round_n, a.out, a.blender, log=lambda m: print(m, flush=True))
        return 0
    if a.cmd == "settle":
        from wenart.review3d import rounds as RD

        RD.settle(a.project, a.work, a.round_dir, a.tally, a.blender, log=lambda m: print(m, flush=True))
        return 0
    if a.cmd == "views":
        from wenart.review3d import views as V

        V.make_views(a.project, a.work, a.blender, building=a.building, fresh=a.fresh, project_out=a.project_out,
                     packet=a.packet, reuse_renders=a.reuse_renders, only={x for x in (a.only or "").split(",") if x} or None, log=lambda m: print(m, flush=True))
        return 0
    from wenart.review3d import sheet as SH

    paths = SH.make_sheets(a.project, a.before, a.after, a.out)
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
