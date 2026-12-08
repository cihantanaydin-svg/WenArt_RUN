"""Coordinator grades of the 12 unlabelled items where the session arms disagreed (looked at by the coordinator)."""
import json, subprocess, sys, pathlib
W = pathlib.Path(sys.argv[1])
def pick(field, table, default="wrong"):
    def f(a):
        v = a.get(field)
        if isinstance(v, str):
            for k, verdict in table.items():
                if v.lower().startswith(k.lower()): return verdict
            return default
        return table.get(v, default)
    return f
RULES = {
 "q2-real13-r10": pick("elevation_m", {7.9: "right", None: "partial"}),
 "q5-real11-L-1-dbf390": pick("line_class", {"other": "right", "notation": "partial"}),
 "q5-real14-L0-4d9c79": pick("line_class", {"wall": "right", "double_wall_one": "right"}),
 "q5-real17-L-1-110907": pick("line_class", {"wall": "right", "double_wall_one": "right"}),
 "q6-real14-L1-8ea188": pick("opening_type", {"opening": "right", "door": "partial"}),
 "q6-real17-L4-e04116": pick("opening_type", {"door": "right", "closed_wall": "partial"}),
 "q7-real10-L1-714345": pick("climbs_toward", {"bottom": "right"}),
 "q7-real10-L2-cadf39": pick("climbs_toward", {"bottom": "right"}),
 "q7-real19-L0-6707b1": pick("climbs_toward", {"bottom": "right"}),
 "q8-real11-L-1-8d3153": lambda a: "wrong" if a.get("under") != "terrace_open_to_sky" else {"no_door": "right", "yes": "partial"}.get(a.get("door_steps_onto"), "wrong"),
 "q9-real11-L0-083d5c": pick("room_count", {1: "right", 2: "partial"}),
 "q9-real13-L3-ccc4ca": pick("room_count", {3: "right", 4: "partial"}),
}
arms = sys.argv[2:]
for arm in arms:
    ans = json.load(open(W / f"{arm}.json"))["answers"]
    for iid, rule in RULES.items():
        a = ans.get(iid, {}).get("answer") or {}
        v = rule(a) if a else "wrong"
        subprocess.run([sys.executable, "-m", "wenart.read_bakeoff", "grade", "--out", str(W), "--item", iid, "--arm", arm, "--verdict", v], check=True, capture_output=True)
        print(arm, iid, v)
