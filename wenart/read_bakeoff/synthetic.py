"""Synthetic items with exact truth (Q5, Q6, Q7, Q9) from the seeded fuzz's failing projects.

What: ``python -m wenart.synthetic fuzz --seed 20261207`` draws projects from the matrix of drawing conventions; its stored
result (``results/fuzz/latest.json``) names the failing ones and their failing kinds. Here the first ``MAX_PROJECTS`` of
them are generated again (a pure function of seed and index), read with the reading stage of the regression set, and the
generated truth (``truth/reading_truth.json``: exact walls, openings with their type, stairs with their kind, rooms)
is compared with the reading: every element the reader got wrong is a question (a missed or wrongly typed opening,
a missed or invented wall, a missed or mis-kinded stair, a room missed or merged), and about one control element in three
that the reader got right, so that the rules arm is not measured only on what it fails. Each item's truth is exact.

Why: the real items are mostly unlabelled; these score every arm objectively (docs/roadmap_structure.md phase 0).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from wenart.read_bakeoff import builder as B
from wenart.read_bakeoff import readings as RD
from wenart.read_bakeoff import schemas as S
from wenart.read_bakeoff import selection as SEL

MAX_PROJECTS = 30
QUOTA = {S.Q5: 7, S.Q6: 10, S.Q7: 6, S.Q9: 7}
CONTROL_EVERY = 3                    # one control (reader right) per this many items of a kind
STAIR_KIND = {"u_landing": "U", "u_winder": "winder", "curved": "spiral", "straight": "straight", "l_landing": "L"}
OPEN_KINDS = (("doors", "door"), ("windows", "window"), ("openings", "opening"))
POINT_TOL_M = 0.6


def _stairs_read(r: RD.Reading, level: str) -> list:
    return [f for f in r.of_level("furniture", level) if f.get("type") == "stair" and (f.get("footprint") or {}).get("center")]


def candidates(r: RD.Reading, truth: dict) -> dict:
    """``{kind: [(level, tag, payload, reader_ok)]}`` of one synthetic project: payload = the item's place, answer and
    highlight; ``reader_ok`` whether the reading agrees with the truth there."""
    out: dict = {S.Q5: [], S.Q6: [], S.Q7: [], S.Q9: []}
    for level, per in sorted((truth.get("per_level") or {}).items()):
        walls_read = [w for w in r.of_level("walls", level) if w.get("start") and w.get("end")]
        for key, kind in OPEN_KINDS:
            for e in per.get(key) or []:
                if not e.get("center"):
                    continue
                near = RD.rules_opening(r, level, e["center"], POINT_TOL_M)
                if e.get("absent"):
                    ok = near is None
                    payload = {"place": e["center"], "truth": {}, "truth_not": {"opening_type": [kind]}, "id": e["id"]}
                else:
                    ok = near is not None and near["opening_type"] == kind
                    payload = {"place": e["center"], "truth": {"opening_type": kind}, "truth_not": {}, "id": e["id"]}
                payload["reading"] = near or {"opening_type": "closed_wall", "reason": f"reader: no opening within {POINT_TOL_M} m"}
                out[S.Q6].append((level, e["id"], payload, ok))
        for e in per.get("walls") or []:
            mid = ((e["start"][0] + e["end"][0]) / 2, (e["start"][1] + e["end"][1]) / 2)
            ok = any(RD.dist_to_segment(mid, w["start"], w["end"]) <= 0.3 for w in walls_read)
            out[S.Q5].append((level, e["id"], {"place": mid, "segment": (e["start"], e["end"]), "id": e["id"],
                                               "truth": {"line_class": "wall"}, "truth_not": {},
                                               "reading": RD.rules_line(r, level, mid, None)}, ok))
        for w in walls_read:                                       # a built wall on no truth wall: not a wall
            mid = ((w["start"][0] + w["end"][0]) / 2, (w["start"][1] + w["end"][1]) / 2)
            if not any(RD.dist_to_segment(mid, e["start"], e["end"]) <= 0.3 for e in per.get("walls") or []):
                out[S.Q5].append((level, w["id"], {"place": mid, "segment": (w["start"], w["end"]), "id": w["id"],
                                                   "truth": {}, "truth_not": {"line_class": ["wall"]},
                                                   "reading": {"line_class": "wall", "reason": "reader: a built wall"}},
                                  False))
        for e in per.get("stairs") or []:
            kind = STAIR_KIND.get(str(e.get("kind")))
            if kind is None or not e.get("center"):
                continue
            near = RD.rules_stair(r, level, e["center"], 3.0)
            ok = near is not None and near["stair_kind"] == kind
            out[S.Q7].append((level, e["id"], {"place": e["center"], "id": e["id"], "truth": {"stair_kind": kind},
                                               "truth_not": {}, "reading": near or dict(S.EMPTY_ANSWERS[S.Q7],
                                                                                         reason="reader: no stair within 3 m")}, ok))
        for e in per.get("rooms") or []:
            poly = e.get("polygon")
            if not poly or len(poly) < 3:
                continue
            inside = [x for x in r.of_level("rooms", level) if x.get("polygon") and len(x["polygon"]) >= 3
                      and RD.point_in_polygon(RD.centroid(x["polygon"]), poly)]
            ok = len(inside) == 1 and str(inside[0].get("label") or "").upper() == str(e.get("label") or "").upper()
            names = sorted(str(x.get("label") or "") for x in inside)
            out[S.Q9].append((level, e["id"], {"place": RD.centroid(poly), "polygon": poly, "id": e["id"],
                                               "truth": {"room_count": 1, "room_names": [str(e.get("label") or "")]},
                                               "truth_not": {}, "reading": {"room_count": len(inside), "room_names": names,
                                                                          "reason": "reader: rooms inside the outline"}}, ok))
    return out


def pick(cands: list, n: int) -> list:
    """Of ``(project, level, tag, payload, ok)``: up to ``n``, the failures first and one control (reader right) per
    ``CONTROL_EVERY`` items, a round robin over the projects."""
    bad = SEL.balanced([c for c in cands if not c[4]], n, lambda c: c[0], key=lambda c: (c[1], str(c[2])))
    good = SEL.balanced([c for c in cands if c[4]], n, lambda c: c[0], key=lambda c: (c[1], str(c[2])))
    n_ctrl = min(len(good), n // CONTROL_EVERY)
    n_bad = min(len(bad), n - n_ctrl)
    n_ctrl = min(len(good), n - n_bad)
    return bad[:n_bad] + good[:n_ctrl]


def make_items(items: B.Items, out: Path, *, work: Path, seed: int, n_items: int, latest: Path, log=print) -> None:
    from wenart.reading_check import regress as RG
    from wenart.synthetic import fuzz as FZ

    latest = Path(latest)
    if not latest.exists():
        items.skip("no fuzz result", path=latest.name)
        return
    stored = json.loads(latest.read_text(encoding="utf-8"))
    failing = sorted((n for n, v in stored["projects"].items() if v.get("kinds") and not v.get("error")),
                     key=lambda n: int(n.rsplit("-", 1)[1]))[:MAX_PROJECTS]
    root = Path(work) / "synthetic"
    cands: dict = {k: [] for k in QUOTA}
    readings: dict = {}
    for name in failing:
        k = int(name.rsplit("-", 1)[1])
        sel = FZ.draw(int(stored.get("seed", seed)), k)
        try:
            FZ.generate(sel, root / "projects")
            folder = RG.read_project(sel.name, root / "readings", projects_dir=root / "projects")
            building = json.loads((folder / "building.json").read_text(encoding="utf-8"))
            sheets = json.loads((folder / "sheets.json").read_text(encoding="utf-8"))
            truth = json.loads((root / "projects" / sel.name / "truth" / "reading_truth.json").read_text(encoding="utf-8"))
        except Exception as exc:
            items.skip(f"fuzz project not read: {type(exc).__name__}: {exc}"[:160], project=name)
            continue
        r = RD.Reading(name, building, sheets, origin="synthetic")
        readings[name] = r
        for kind, lst in candidates(r, truth).items():
            cands[kind] += [(name, lv, tag, payload, ok) for lv, tag, payload, ok in lst]
        log(f"  {name}: read ({sum(len(v) for v in cands.values())} candidates so far)")
    scale = n_items / max(1, sum(QUOTA.values()))
    for kind, quota in QUOTA.items():
        chosen = pick(cands[kind], max(1, round(quota * scale)))
        byp: dict = {}
        for name, lv, tag, payload, ok in chosen:
            byp.setdefault(name, []).append((lv, tag, payload, ok))
        for name in sorted(byp):
            r = readings[name]
            job = B.ProjectJob(items, out, r, _resolver(root / "projects" / name), log)
            for lv, tag, payload, ok in byp[name]:
                _item(job, kind, lv, tag, payload, ok)
            job.docs.clear()


def _resolver(folder: Path):
    def f(_file):
        p = Path(folder) / "plan.dxf"
        return p if p.exists() else None
    return f


def _item(job: B.ProjectJob, kind: str, level: str, tag: str, p: dict, reader_ok: bool) -> None:
    truth = {"truth": p["truth"], "truth_not": p["truth_not"], "truth_source": "exact truth of the generated drawing"}
    extra = {"truth_entry": p["id"], "reader_ok": reader_ok}
    tg = SEL.slug(str(tag))
    place = p["place"]
    if kind == S.Q6:
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth, extra=extra)
    elif kind == S.Q7:
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth, extra=extra)
    elif kind == S.Q5:
        length = RD.dist(*p["segment"])
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth,
                 segments_m=[p["segment"]], ring=False, half_m=max(B.WINDOW_M[S.Q5], 0.9 * length), extra=extra)
    else:
        poly = p["polygon"]
        fr = job.r.frame(level)
        if fr is None:
            return
        segs = [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]
        lo = fr.to_dxf((min(q[0] for q in poly), min(q[1] for q in poly)))
        hi = fr.to_dxf((max(q[0] for q in poly), max(q[1] for q in poly)))
        pad = 1.5 / fr.metres_per_unit
        x0, x1 = sorted((lo[0], hi[0]))
        y0, y1 = sorted((lo[1], hi[1]))
        half = max(x1 - x0, y1 - y0) / 2 + pad
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth,
                 segments_m=segs, ring=False, window_dxf=(cx - half, cy - half, cx + half, cy + half), extra=extra)
