"""Synthetic items with exact truth (Q5, Q6, Q7, Q9) from the seeded fuzz's failing projects.

What: ``python -m wenart.synthetic fuzz --seed 20261207`` draws projects from the matrix of drawing conventions; its stored
result (``results/fuzz/latest.json``) names the failing ones and their failing kinds. Here the first ``MAX_PROJECTS`` of
them are generated again (a pure function of seed and index), read with the reading stage of the regression set, and the
generated truth (``truth/reading_truth.json``: exact walls, openings with their type, stairs with their kind, rooms)
is compared with the reading: every element the reader got wrong is a question (a missed or wrongly typed opening,
a missed or invented wall, a missed or mis-kinded stair, a room missed or merged), and about one control element in three
that the reader got right, so that the rules arm is not measured only on what it fails. Each item's truth is exact. The
generated truth is in the plan's own metres: an item is placed on the drawing with the generator's own units and plan
origin (``truth_frames``), never with the reader's transform, and the reader's answers are looked up where the truth
element is in the reader's frame. The same element of one base plan under several conventions is one item
(``pick`` de-duplicates by base plan, level and element).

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
from wenart.read_bakeoff.score import norm

MAX_PROJECTS = 30
QUOTA = {S.Q5: 7, S.Q6: 10, S.Q7: 6, S.Q9: 7}
CONTROL_EVERY = 3                    # one control (reader right) per this many items of a kind
# A curved stair reads as a spiral or a winder; a door drawn as a window set (a balcony door) as a door or a balcony door.
STAIR_KIND = {"u_landing": "U", "u_winder": "winder", "curved": ["spiral", "winder"], "straight": "straight",
              "l_landing": "L"}
DOOR_ACCEPTED = ["door", "balcony_door"]
OPEN_KINDS = (("doors", "door"), ("windows", "window"), ("openings", "opening"))
POINT_TOL_M = 0.6


def truth_frames(truth: dict) -> dict:
    """``{level: Frame}`` from the plan's own metres (truth coordinates) to the DXF: ``x_dxf = (origin + x) * units``. The
    frame's transform goes the other way (DXF to metres), so ``to_dxf`` of a truth point is its place on the drawing."""
    d = truth.get("drawing") or {}
    upm = float(d.get("units_per_metre") or 0.0)
    out: dict = {}
    if upm <= 0:
        return out
    for plan in d.get("plans") or []:
        ox, oy = (plan.get("origin_m") or [0.0, 0.0])[:2]
        for lv in plan.get("levels") or []:
            out[lv] = RD.Frame(lv, None, d.get("file"), [1.0 / upm, 0.0, -float(ox), 0.0, 1.0 / upm, -float(oy)])
    return out


def _mappers(r: RD.Reading, truth: dict, level: str) -> tuple:
    """``(to_reader, to_truth)``: truth metres to the reader's building metres of ``level`` and back, through the DXF."""
    tf, rf = truth_frames(truth).get(level), r.frame(level)
    if tf is None or rf is None:
        return (lambda p: (p[0], p[1])), (lambda p: (p[0], p[1]))

    def to_reader(p):
        return rf.to_building(tf.to_dxf(p))

    def to_truth(p):
        return tf.to_building(rf.to_dxf(p))
    return to_reader, to_truth


def candidates(r: RD.Reading, truth: dict) -> dict:
    """``{kind: [(level, tag, payload, reader_ok)]}`` of one synthetic project: payload = the item's place, answer and
    highlight; ``reader_ok`` whether the reading agrees with the truth there."""
    out: dict = {S.Q5: [], S.Q6: [], S.Q7: [], S.Q9: []}
    base = str((truth.get("fuzz") or {}).get("base") or truth.get("project") or "")
    for level, per in sorted((truth.get("per_level") or {}).items()):
        to_r, to_t = _mappers(r, truth, level)
        walls_read = [w for w in r.of_level("walls", level) if w.get("start") and w.get("end")]
        for key_, kind in OPEN_KINDS:
            for e in per.get(key_) or []:
                if not e.get("center"):
                    continue
                near = RD.rules_opening(r, level, to_r(e["center"]), POINT_TOL_M)
                key = f"{base}:{level}:{key_}:{e['id']}"
                if e.get("absent"):
                    ok = near is None
                    payload = {"place": e["center"], "truth": {}, "truth_not": {"opening_type": [kind]}, "id": e["id"],
                               "key": key}
                else:
                    accepted = DOOR_ACCEPTED if kind == "door" else kind
                    ok = near is not None and norm(near["opening_type"]) in {norm(v) for v in
                                                                           (accepted if isinstance(accepted, list) else [accepted])}
                    payload = {"place": e["center"], "truth": {"opening_type": accepted}, "truth_not": {}, "id": e["id"],
                               "key": key}
                payload["reading"] = near or {"opening_type": "closed_wall", "reason": f"reader: no opening within {POINT_TOL_M} m"}
                out[S.Q6].append((level, e["id"], payload, ok))
        truth_walls_r = [(to_r(e["start"]), to_r(e["end"])) for e in per.get("walls") or []]
        for e in per.get("walls") or []:
            mid = ((e["start"][0] + e["end"][0]) / 2, (e["start"][1] + e["end"][1]) / 2)
            mid_r = to_r(mid)
            ok = any(RD.dist_to_segment(mid_r, w["start"], w["end"]) <= 0.3 for w in walls_read)
            out[S.Q5].append((level, e["id"], {"place": mid, "segment": (e["start"], e["end"]), "id": e["id"],
                                               "key": f"{base}:{level}:wall:{e['id']}",
                                               "truth": {"line_class": "wall"}, "truth_not": {},
                                               "reading": RD.rules_line(r, level, mid_r, None)}, ok))
        for w in walls_read:                                       # a built wall on no truth wall: not a wall
            mid_r = ((w["start"][0] + w["end"][0]) / 2, (w["start"][1] + w["end"][1]) / 2)
            if not any(RD.dist_to_segment(mid_r, a, b) <= 0.3 for a, b in truth_walls_r):
                mid = to_t(mid_r)
                out[S.Q5].append((level, w["id"], {"place": mid, "segment": (to_t(w["start"]), to_t(w["end"])), "id": w["id"],
                                                   "key": f"{base}:{level}:invented:{round(mid[0], 1)},{round(mid[1], 1)}",
                                                   "truth": {}, "truth_not": {"line_class": ["wall"]},
                                                   "reading": {"line_class": "wall", "reason": "reader: a built wall"}},
                                  False))
        for e in per.get("stairs") or []:
            kind = STAIR_KIND.get(str(e.get("kind")))
            if kind is None or not e.get("center"):
                continue
            near = RD.rules_stair(r, level, to_r(e["center"]), 3.0)
            accepted = {norm(v) for v in (kind if isinstance(kind, list) else [kind])}
            ok = near is not None and norm(near["stair_kind"]) in accepted
            out[S.Q7].append((level, e["id"], {"place": e["center"], "id": e["id"], "key": f"{base}:{level}:stair:{e['id']}",
                                               "truth": {"stair_kind": kind},
                                               "truth_not": {}, "reading": near or dict(S.EMPTY_ANSWERS[S.Q7],
                                                                                         reason="reader: no stair within 3 m")}, ok))
        for e in per.get("rooms") or []:
            poly = e.get("polygon")
            if not poly or len(poly) < 3:
                continue
            poly_r = [to_r(q) for q in poly]
            inside = [x for x in r.of_level("rooms", level) if x.get("polygon") and len(x["polygon"]) >= 3
                      and RD.point_in_polygon(RD.centroid(x["polygon"]), poly_r)]
            ok = len(inside) == 1 and norm(inside[0].get("label")) == norm(e.get("label"))
            names = sorted(str(x.get("label") or "") for x in inside)
            out[S.Q9].append((level, e["id"], {"place": RD.centroid(poly), "polygon": poly, "id": e["id"],
                                               "key": f"{base}:{level}:room:{e['id']}",
                                               "truth": {"room_count": 1, "room_names": [str(e.get("label") or "")]},
                                               "truth_not": {}, "reading": {"room_count": len(inside), "room_names": names,
                                                                          "reason": "reader: rooms inside the outline"}}, ok))
    return out


def _index(name: str) -> int:
    tail = str(name).rsplit("-", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def pick(cands: list, n: int) -> list:
    """Of ``(project, level, tag, payload, ok)``: up to ``n``, the failures first and one control (reader right) per
    ``CONTROL_EVERY`` items, a round robin over the projects; the same element of one base plan (``payload['key']``) under
    several conventions is taken once (the failing variant first)."""
    seen: set = set()

    def fresh(lst: list) -> list:
        out = []
        for c in sorted(lst, key=lambda c: (_index(c[0]), c[1], str(c[2]))):
            k = c[3].get("key") or (c[0], c[1], str(c[2]))
            if k not in seen:
                seen.add(k)
                out.append(c)
        return out
    bad_all = fresh([c for c in cands if not c[4]])
    good_all = fresh([c for c in cands if c[4]])
    bad = SEL.balanced(bad_all, n, lambda c: c[0], key=lambda c: (c[1], str(c[2])))
    good = SEL.balanced(good_all, n, lambda c: c[0], key=lambda c: (c[1], str(c[2])))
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
    truths: dict = {}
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
        truths[name] = truth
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
            job = B.ProjectJob(items, out, r, _resolver(root / "projects" / name), log, work=work,
                               frames=truth_frames(truths[name]))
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
    private = {"truth_entry": p["id"], "reader_ok": reader_ok}
    tg = SEL.slug(str(tag))
    place = p["place"]
    if kind == S.Q6:
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth, private=private)
    elif kind == S.Q7:
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth, private=private)
    elif kind == S.Q5:
        length = RD.dist(*p["segment"])
        job.crop(kind=kind, tag=tg, level=level, place=place, source="synthetic", reading=p["reading"], truth=truth,
                 segments_m=[p["segment"]], ring=False, half_m=max(B.WINDOW_M[S.Q5], 0.9 * length), private=private)
    else:
        poly = p["polygon"]
        fr = job.frame(level)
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
                 segments_m=segs, ring=False, window_dxf=(cx - half, cy - half, cx + half, cy + half), private=private)
