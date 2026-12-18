"""``python -m wenart.review3d round`` and ``settle``: the proposals of the inspectors become edits of the reading, are
judged blind in the views they touch, and are kept or undone.

``run_round`` (one round of ``<work>/<p>/round<n>/``):
  1. ``reading_agent verify`` then ``apply --no-rerun`` (``accepted.json`` holds the project's standing decisions and the new
     ones; ``apply``'s own re-run is not used: the model is rebuilt by the pre-flight's path below, which runs the same ingest);
  2. the model is rebuilt from the reading with ``accepted.json`` as the project's pins (``WENART_READING_AGENT_DIR``: the
     pipeline reads ``<dir>/<p>/accepted.json`` before ``results/reading_agent``) in ``<out>/after_work`` (pre-flight reading,
     cpu stages, stair walk, build);
  3. the views an accepted proposal came from, and the storey views of the levels its ids name, are rendered again
     (``views --only``) into ``<out>/after_work/<p>/review3d``;
  4. ``<out>/judging_spec.json`` (for ``python -m wenart.judging pairs``, question kind fidelity): one comparison per accepted
     proposal per view it shows in: x = the before picture of the model, y = the after picture, drawing = the drawing of the view,
     note = the storey or side name only; the three are cropped to the same window (metres) round the edit when its ids have a
     place, else the whole view. When several accepted proposals touch one view each keeps its own comparison; ``round.json`` says
     which comparisons could not be separated from another edit (``entangled_with``: the after picture shows every edit).
``settle`` (module bottom): the keep / undo rule, ``accepted_kept.json``, the rebuild with the kept set, sheets, ``edits.md``.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from wenart.review3d import sheet as SH
from wenart.review3d import views as V

PIN_ENV = "WENART_READING_AGENT_DIR"
WINDOW_PAD_M = 2.5
MIN_WINDOW_PX = 320
ACCEPTED = ("accepted_from_documents", "accepted_inferred")


@contextmanager
def pins_env(folder: Path):
    """The pipeline reads ``<folder>/<project>/accepted.json`` as the project's pins while this is active."""
    old = os.environ.get(PIN_ENV)
    os.environ[PIN_ENV] = str(folder)
    try:
        yield
    finally:
        if old is None:
            os.environ.pop(PIN_ENV, None)
        else:
            os.environ[PIN_ENV] = old


def read(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, doc) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------------------------------------------- pure helpers
def touched_views(verdict: dict, sourced: list, level_ids: list, view_ids: list) -> list:
    """The view ids an accepted proposal shows in: the views it came from and the storey views of the levels its ids, answer and
    effect name (pure; only views in ``view_ids``)."""
    text = json.dumps([verdict.get("points_at"), verdict.get("answer"), verdict.get("effect")], ensure_ascii=False, default=str)
    out = list(sourced)
    for lid in level_ids:
        if re.search(rf"(?<![A-Za-z0-9]){re.escape(lid)}(?![A-Za-z0-9])", text) and f"storey_{lid}" not in out:
            out.append(f"storey_{lid}")
    return [v for v in out if v in view_ids]


def window_m(view: dict, building: dict, draft: dict, points_at: list) -> Optional[list]:
    """``[a0, b0, a1, b1]`` in the view's own metres (storey: x, y of the plan; facade or section: u, z) round the places of the
    proposal's ids, or None when none has a place (pure)."""
    pts: list = []
    kind = view["kind"]
    fr = view.get("frame") or {}
    rooms = {r["id"]: r for r in building.get("rooms") or []}
    openings = {o["id"]: o for o in building.get("openings") or []}
    spaces = {s.get("id"): s for s in (building.get("site") or {}).get("outdoor_spaces") or []}
    stairs = {s["id"]: s for s in draft.get("stairs") or []}
    per = (draft.get("per_level") or {}).get(view.get("level")) or {}
    gaps = {g["id"]: g for g in per.get("gaps_low") or []}
    lsets = {r["id"]: r for r in (per.get("line_sets") or {}).get("line_sets") or []}
    uz = fr.get("openings_uz") or {}
    for i in points_at:
        if kind == "storey":
            if i in rooms or i in spaces:
                poly = (rooms.get(i) or spaces.get(i)).get("polygon") or []
                pts += [tuple(p[:2]) for p in poly]
            elif i in openings and openings[i].get("center"):
                pts.append(tuple(openings[i]["center"][:2]))
            elif i in stairs and stairs[i].get("center"):
                pts.append(tuple(stairs[i]["center"][:2]))
            elif i in gaps and gaps[i].get("place"):
                pts.append(tuple(gaps[i]["place"][:2]))
            elif i in lsets and lsets[i].get("place"):
                pts.append(tuple(lsets[i]["place"][:2]))
        elif i in uz:
            pts.append((uz[i][0], uz[i][1] + 0.6))
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return [min(xs) - WINDOW_PAD_M, min(ys) - WINDOW_PAD_M, max(xs) + WINDOW_PAD_M, max(ys) + WINDOW_PAD_M]


def pixel_box(view: dict, win: list, size: tuple) -> list:
    """The pixel box ``(left, top, right, bottom)`` of a metre window on the pictures of ``view`` (clipped to ``size``; at least
    ``MIN_WINDOW_PX`` wide and high where the picture allows) (pure)."""
    fr, ppm = view["frame"], view["px_per_m"]
    if view["kind"] == "storey":
        x0, y1 = fr["frame_m"][0], fr["frame_m"][3]
        l, r = (win[0] - x0) * ppm, (win[2] - x0) * ppm
        t, b = (y1 - win[3]) * ppm, (y1 - win[1]) * ppm
    else:
        pad = V.pad_px()
        l, r = pad + (win[0] - fr["u_range"][0]) * ppm, pad + (win[2] - fr["u_range"][0]) * ppm
        t, b = pad + (fr["z_range"][1] - win[3]) * ppm, pad + (fr["z_range"][1] - win[1]) * ppm
    w, h = size
    out = []
    for lo, hi, n in ((l, r, w), (t, b, h)):
        lo, hi = max(0.0, lo), min(float(n), hi)
        if hi - lo < MIN_WINDOW_PX:
            mid = (lo + hi) / 2.0
            lo, hi = max(0.0, mid - MIN_WINDOW_PX / 2), min(float(n), mid + MIN_WINDOW_PX / 2)
        out.append((int(lo), int(hi)))
    return [out[0][0], out[1][0], out[0][1], out[1][1]]


def keep_rule(verdicts: list) -> tuple:
    """``(kept, why)`` for the verdicts (``x`` the before picture won, ``y`` the after picture won, ``tie``) of ONE edit's
    comparisons: kept when the after picture won at least one and the before picture none; undone when it was not judged, the
    before picture won one, or all were ties (pure). The 3-of-4 rule is the tally's (``wenart.judging``: a side needs 3 votes)."""
    if not verdicts:
        return False, "not judged: no comparison"
    if "x" in verdicts:
        return False, "the old model won a comparison"
    if "y" in verdicts:
        return True, f"the edited model won {verdicts.count('y')} of {len(verdicts)} comparison(s), none lost"
    return False, "only ties: no gain shown"


def kept_accepted(doc: dict, kept: set) -> dict:
    """``accepted.json`` of ``apply`` with the undone new decisions removed (inherited standing decisions stay); counts made again (pure)."""
    rows = [d for d in doc["decisions"] if d.get("inherited") or d["id"] in kept]
    out = dict(doc, decisions=rows)
    c = dict(doc.get("counts") or {})
    c.update(accepted=len(rows), from_documents=sum(1 for r in rows if r["label"] == "from_documents"),
             inferred=sum(1 for r in rows if r["label"] == "inferred"), inherited=sum(1 for r in rows if r.get("inherited")),
             changes_draft=sum(1 for r in rows if r.get("changes_draft")))
    out["counts"] = c
    return out


# ------------------------------------------------------------------------------------------------------ the round
def run_round(project: str, work, proposals, round_n: int, out, blender: Optional[str] = None, log=print) -> dict:
    from wenart.reading_agent.__main__ import main as RA
    from wenart.review3d import build as RB

    from PIL import Image

    t0 = time.monotonic()
    work, out, proposals = Path(work), Path(out), Path(proposals)
    out.mkdir(parents=True, exist_ok=True)
    pk = work / project
    rdir = pk / f"round{round_n}"
    sources = read(str(proposals) + ".sources.json") if Path(str(proposals) + ".sources.json").is_file() else {}
    secs: dict = {}
    # 1. verify and apply
    rc = RA(["verify", "--project", project, "--packet", str(pk), "--proposals", str(proposals), "--out", str(rdir)])
    if rc != 0:
        raise RuntimeError("verify refused the proposals file (see its message above)")
    rc = RA(["apply", "--project", project, "--packet", str(pk), "--verdicts", str(rdir / "verdicts.json"), "--out", str(rdir / "apply"),
             "--no-rerun"])
    if rc != 0:
        raise RuntimeError("apply refused the verdicts")
    verdicts = read(rdir / "verdicts.json")["verdicts"]
    accepted_doc = read(rdir / "apply" / "accepted.json")
    new = [v for v in verdicts if v.get("verdict") in ACCEPTED and not v.get("inherited")]
    rejected = [v for v in verdicts if v.get("verdict") == "rejected" and not v.get("inherited")]
    shutil.copy2(rdir / "apply" / "accepted.json", out / "accepted.json")
    secs["verify_apply"] = round(time.monotonic() - t0, 1)
    before = read(work / project / "review3d" / "views.json")
    bviews = {v["id"]: v for v in before["views"]}
    levels = [lv["id"] for lv in read(before["building"]).get("levels") or []]
    touched = {v["id"]: touched_views(v, (sources.get(v["id"]) or {}).get("views") or [], levels, list(bviews)) for v in new}
    record = {"project": project, "round": round_n, "work": str(work), "proposals": str(proposals),
              "made": len(verdicts) - sum(1 for v in verdicts if v.get("inherited")),
              "rejected": [{"id": v["id"], "kind": v["kind"], "reason": v.get("message"), "views": (sources.get(v["id"]) or {}).get("views"),
                            "difference": (sources.get(v["id"]) or {}).get("difference")} for v in rejected],
              "accepted": [], "seconds": secs, "after_work": str(out / "after_work")}
    only = sorted({vid for vs in touched.values() for vid in vs})
    if not new or not only:
        record["note"] = "no accepted proposal changes a view: nothing to rebuild or judge"
        write(out / "round.json", record)
        return record
    # 2-3. the model again with the pins, the views again
    pins = out / "pins"
    (pins / project).mkdir(parents=True, exist_ok=True)
    shutil.copy2(rdir / "apply" / "accepted.json", pins / project / "accepted.json")
    t1 = time.monotonic()
    after_work = out / "after_work"
    with pins_env(pins):
        RB.run_preflight_path(project, after_work, blender, fresh=True)
        secs["rebuild"] = round(time.monotonic() - t1, 1)
        t2 = time.monotonic()
        after = V.make_views(project, after_work, blender, only=set(only), log=log)
    secs["views"] = round(time.monotonic() - t2, 1)
    aviews = {v["id"]: v for v in after["views"]}
    draft = read(pk / "draft.json")
    bbuilding = read(before["building"])
    # 4. the judging spec
    crops = out / "judge_inputs"
    crops.mkdir(exist_ok=True)
    comps, windows = [], {}
    for v in new:
        pid = v["id"]
        row = {"id": pid, "kind": v["kind"], "label": v["label"], "message": v.get("message"), "views": touched[pid],
               "difference": (sources.get(pid) or {}).get("difference"), "comparisons": [], "entangled_with": [], "unseen_in": []}
        for vid in touched[pid]:
            b, a = bviews.get(vid), aviews.get(vid)
            if not (b and a and b["images"].get("model") and a["images"].get("model") and b["images"].get("drawing")):
                row["unseen_in"].append(vid)
                continue
            win = window_m(b, bbuilding, draft, v.get("points_at") or [])
            windows[(pid, vid)] = win
            imgs = {k: Image.open(p).convert("RGB") for k, p in (("x", b["images"]["model"]), ("y", a["images"]["model"]),
                                                                 ("drawing", b["images"]["drawing"]))}
            paths = {}
            for k, im in imgs.items():
                src_view = a if k == "y" else b
                if win is not None:
                    box = pixel_box(src_view, win, im.size)
                    im = im.crop(tuple(box))
                paths[k] = str(crops / f"{pid}__{vid}__{k}.jpg")
                im.save(paths[k], quality=92)
            side = (b.get("side") + " facade") if b["kind"] != "storey" else f"storey {b['level']}"
            cid = f"{pid}__{vid}"
            comps.append({"id": cid, "x": paths["x"], "y": paths["y"], "drawing": paths["drawing"], "note": side})
            row["comparisons"].append({"id": cid, "view": vid, "window_m": win, "cropped": win is not None})
        record["accepted"].append(row)
    for row in record["accepted"]:
        for other in record["accepted"]:
            if other is row:
                continue
            shared = set(c["view"] for c in row["comparisons"]) & set(c["view"] for c in other["comparisons"])
            if shared:
                row["entangled_with"].append({"proposal": other["id"], "views": sorted(shared),
                                              "note": "the after picture shows this edit too; the crop does not separate them" if any(
                                                  windows.get((row["id"], s)) is None or windows.get((other["id"], s)) is None for s in shared)
                                              else "same view, own window"})
    write(out / "judging_spec.json", {"question_kind": "fidelity", "comparisons": comps})
    secs["total"] = round(time.monotonic() - t0, 1)
    record["comparisons"] = len(comps)
    write(out / "round.json", record)
    log(f"round {round_n}: {len(new)} accepted, {len(rejected)} rejected, {len(comps)} comparison(s), {secs}")
    return record


# ------------------------------------------------------------------------------------------------------ settle
def settle(project: str, work, round_dir, tally_path, blender: Optional[str] = None, log=print) -> dict:
    from wenart.schema import contracts as C

    from wenart.review3d import build as RB

    work, R = Path(work), Path(round_dir)
    rec = read(R / "round.json")
    tally = read(tally_path)
    by_id = {c["id"]: c for c in tally.get("comparisons") or []}
    doc = read(R / "accepted.json")
    rows, kept = [], set()
    for a in rec["accepted"]:
        cs = [by_id[c["id"]] for c in a["comparisons"] if c["id"] in by_id]
        ok, why = keep_rule([c["verdict"] for c in cs])
        if ok:
            kept.add(a["id"])
        rows.append({"edit": a["id"], "kind": a["kind"], "difference": a.get("difference"), "views": a["views"], "kept": ok, "why": why,
                     "votes": {c["id"]: c["votes"] for c in cs},
                     "reasons": [f"{c['id']} {r['vote']}: {r['reason']}" for c in cs for r in c.get("reasons") or [] if r.get("reason")],
                     "entangled_with": a.get("entangled_with"), "unseen_in": a.get("unseen_in")})
    final = kept_accepted(doc, kept)
    bad = C.check_accepted(final)
    if bad:
        raise ValueError("accepted_kept.json breaks its contract: " + "; ".join(bad[:3]))
    write(R / "accepted_kept.json", final)
    out = {"project": project, "kept": sorted(kept), "undone": sorted({r["edit"] for r in rows} - kept), "edits": rows, "sheets": [],
           "accepted_kept": str(R / "accepted_kept.json")}
    all_new = {a["id"] for a in rec["accepted"]}
    only = sorted({v for r in rows if r["kept"] for v in r["views"]})
    if kept and kept == all_new:
        final_work = Path(rec["after_work"])          # every edit kept: the model of the round is the final model
        out["final_model"] = "the round's own model (every edit kept)"
    elif kept:
        pins = R / "kept_pins"
        (pins / project).mkdir(parents=True, exist_ok=True)
        write(pins / project / "accepted.json", final)
        final_work = R / "final_work"
        with pins_env(pins):
            RB.run_preflight_path(project, final_work, blender, fresh=True)
            V.make_views(project, final_work, blender, only=set(only), log=log)
        out["final_model"] = "rebuilt once with the kept edits only"
    else:
        final_work = None
        out["final_model"] = "no edit kept: the model stays as before"
    if final_work is not None:
        out["sheets"] = SH.make_sheets(project, work, final_work, R / "sheets")
    write(R / "edits.json", out)
    (R / "edits.md").write_text(edits_md(out, R), encoding="utf-8")
    log(f"settle: {len(kept)} kept, {len(out['undone'])} undone; {R / 'edits.md'}")
    return out


def edits_md(out: dict, R: Path) -> str:
    esc = lambda s: str(s if s is not None else "").replace("|", "/").replace("\n", " ")  # noqa: E731
    L = [f"# Review edits of {out['project']}", "", f"{len(out['kept'])} kept, {len(out['undone'])} undone. {out['final_model']}.", "",
         "| edit | kind | difference | view | result | votes | judges' reasons |", "|---|---|---|---|---|---|---|"]
    for r in out["edits"]:
        votes = "; ".join(f"{k.split('__')[-1]}: x {v['x']} y {v['y']} tie {v['tie']}" for k, v in r["votes"].items()) or "none"
        L.append(f"| {r['edit']} | {r['kind']} | {esc(r['difference'])} | {esc(', '.join(r['views']))} | "
                 f"{'KEPT' if r['kept'] else 'undone'}: {esc(r['why'])} | {esc(votes)} | {esc(' / '.join(r['reasons'])[:400])} |")
    L += ["", "## Publishing the kept edits", "",
          f"`{out['accepted_kept']}` is `accepted.json` with the undone edits removed (the standing decisions stay). It is not written to "
          f"`results/reading_agent/{out['project']}/accepted.json` here. To publish: copy it to `<work>/{out['project']}/round<n>/apply/accepted.json`, "
          "run `python -m wenart.reading_agent gate --work <work> --projects " + out["project"] + " --round <n>`, then `publish`.", ""]
    ent = [r for r in out["edits"] if r.get("entangled_with")]
    if ent:
        L += ["## Edits that could not be separated in the pictures", ""]
        L += [f"- {r['edit']} with {', '.join(e['proposal'] for e in r['entangled_with'])}" for r in ent] + [""]
    return "\n".join(L) + "\n"
