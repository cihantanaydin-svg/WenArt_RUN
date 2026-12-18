"""``python -m wenart.review3d inspect-pack``: one folder per view for an inspector (a vision-model subagent that can only Read
files and answers with one JSON text).

``<out>/<view id>/`` holds the view's pictures (``side_by_side.jpg``, ``overlay.jpg``, ``labelled.jpg``, ``model.jpg``,
``drawing.jpg``; a facade with no drawn elevation gets ``drawings/plan_<level>.jpg``, the drawn plan of every level),
``view.json`` (the ids an edit may point at, each with a short description of its place and, where known, its pixel on
``labelled.jpg``), ``kinds.md`` (the proposal kinds, made from ``reading_agent.schemas``: ``FORMAT_MD`` and ``EXAMPLES``, no
second copy) and ``brief.md``. ``<out>/index.json`` lists the folders and names the packet identity. The packet is made FIRST,
fresh (``reading_agent packet --work``, never ``--stored``): the inspector needs the line sets and gaps of a fresh reading.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

SIDE_NAMES = ("east", "north", "west", "south")


# ---------------------------------------------------------------------------------------------------------- places
def inside(poly, x: float, y: float) -> bool:
    n, ins = len(poly), False
    for k in range(n):
        (x0, y0), (x1, y1) = poly[k][:2], poly[(k + 1) % n][:2]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / ((y1 - y0) or 1e-12):
            ins = not ins
    return ins


def room_at(building: dict, level_id: str, x: float, y: float) -> Optional[dict]:
    return next((r for r in building.get("rooms") or [] if r.get("level_id") == level_id and r.get("polygon") and inside(r["polygon"], x, y)), None)


def room_name(r: Optional[dict]) -> str:
    return "outside" if r is None else f"{r.get('label') or r.get('room_type') or 'room'} ({r['id']})"


def side_of_normal(nx: float, ny: float) -> str:
    """The compass side of an outward normal (plan up = north)."""
    import math

    deg = math.degrees(math.atan2(ny, nx)) % 360.0
    return SIDE_NAMES[int(((deg + 45.0) % 360.0) // 90.0)]


def opening_place(building: dict, o: dict) -> str:
    """``door between Salon (r_L0_salon) and Antre (r_L0_antre) on L0`` or ``window in the north facade of Oda (...) on L1`` (pure)."""
    wall = next((w for w in building.get("walls") or [] if w.get("id") == o.get("wall_id")), None)
    c = o.get("center")
    kind, lid = o.get("type") or "opening", o.get("level_id")
    if not (wall and c):
        return f"{kind} on {lid}"
    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    ln = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 or 1.0
    nx, ny = -(y1 - y0) / ln, (x1 - x0) / ln
    a, b = room_at(building, lid, c[0] + nx * 0.5, c[1] + ny * 0.5), room_at(building, lid, c[0] - nx * 0.5, c[1] - ny * 0.5)
    if a is not None and b is not None:
        return f"{kind} between {room_name(a)} and {room_name(b)} on {lid}"
    inner, out_n = (a, (-nx, -ny)) if a is not None else (b, (nx, ny))
    return f"{kind} in the {side_of_normal(*out_n)} facade of {room_name(inner)} on {lid}"


def px_of(view: dict, x: float, y: float) -> Optional[list]:
    """The pixel of a plan point (metres) on a storey view's pictures (None for another kind of view)."""
    fr = (view.get("frame") or {}).get("frame_m")
    ppm = view.get("px_per_m")
    if view.get("kind") != "storey" or not fr or not ppm:
        return None
    return [round((x - fr[0]) * ppm), round((fr[3] - y) * ppm)]


def px_uz(view: dict, u: float, z: float) -> Optional[list]:
    """The pixel of a facade or section point (``u`` and height in metres) on the view's pictures."""
    from wenart.review3d import views as V

    fr = view.get("frame") or {}
    if view.get("kind") not in ("facade", "section") or not fr.get("u_range") or not view.get("px_per_m"):
        return None
    pad = V.pad_px()
    return [round(pad + (u - fr["u_range"][0]) * view["px_per_m"]), round(pad + (fr["z_range"][1] - z) * view["px_per_m"])]


def view_ids(view: dict, building: dict, draft: dict) -> dict:
    """``{kind of id: [{"id", "place", "px"?}]}`` of a view (pure): ``view["ids"]`` made richer with places."""
    kind, lid = view["kind"], view.get("level")
    ids = view.get("ids") or {}
    out: dict = {}
    levels = {lv["id"]: lv for lv in building.get("levels") or []}
    out["levels"] = [{"id": i, "place": f"{levels.get(i, {}).get('label') or ''} floor at {levels.get(i, {}).get('elevation')} m".strip()} for i in ids.get("levels", [])]
    rooms = {r["id"]: r for r in building.get("rooms") or []}
    openings = {o["id"]: o for o in building.get("openings") or []}
    rows = []
    for i in ids.get("rooms", []):
        r = rooms.get(i, {})
        c = None
        if r.get("polygon"):
            xs, ys = [p[0] for p in r["polygon"]], [p[1] for p in r["polygon"]]
            c = (sum(xs) / len(xs), sum(ys) / len(ys))
        rows.append({"id": i, "place": f"{r.get('label') or r.get('room_type')} on {r.get('level_id')}, {r.get('area_computed')} m2", "px": px_of(view, *c) if c else None})
    out["rooms"] = rows
    rows = []
    uz = (view.get("frame") or {}).get("openings_uz") or {}
    for i in ids.get("openings", []):
        o = openings.get(i, {})
        row = {"id": i, "place": opening_place(building, o) if o else i}
        if o.get("center"):
            row["px"] = px_of(view, *o["center"][:2])
        if i in uz:
            row["place"] += f" (facade position u {uz[i][0]} m, sill {uz[i][1]} m)"
            row["px"] = px_uz(view, uz[i][0], uz[i][1] + 0.6)
        rows.append(row)
    out["openings"] = rows
    stairs = {s["id"]: s for s in (draft.get("stairs") or [])}
    out["stairs"] = [{"id": i, "place": f"stair on {stairs.get(i, {}).get('level') or ''} to {stairs.get(i, {}).get('to')}, {stairs.get(i, {}).get('kind') or ''}"
                      + (f" climbs {stairs[i]['climbs_toward']}" if i in stairs else ""),
                      "px": px_of(view, *stairs[i]["center"][:2]) if i in stairs and stairs[i].get("center") else None} for i in ids.get("stairs", [])]
    spaces = {s.get("id"): s for s in (building.get("site") or {}).get("outdoor_spaces") or []}
    rows = []
    for i in ids.get("outdoor_spaces", []):
        s = spaces.get(i, {})
        poly = s.get("polygon") or []
        c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)) if poly else None
        rows.append({"id": i, "place": f"{s.get('kind') or 'outdoor space'} {s.get('label') or ''} on {s.get('level_id')}".strip(), "px": px_of(view, *c) if c else None})
    out["outdoor_spaces"] = rows
    out["slabs"] = [{"id": i, "place": "slab"} for i in ids.get("slabs", [])]
    out["site_areas"] = [{"id": i, "place": "site area on " + str(lid)} for i in ids.get("site_areas", [])]
    feats = (view.get("frame") or {}).get("drawn_features") or []
    out["elevation_features"] = [{"id": f["id"], "place": f["what"]} for f in feats]
    # the reading agent's draft: gaps, line sets, regions of this level
    if kind == "storey":
        per = (draft.get("per_level") or {}).get(lid) or {}
        out["gaps"] = [{"id": g["id"], "place": f"gap of width {g.get('width')} m, the rule says {g.get('rule_answer')} ({g.get('rule')}), built as {g.get('final_answer')}",
                        "px": px_of(view, *g["place"][:2]) if g.get("place") else None} for g in per.get("gaps_low") or []]
        out["line_sets"] = [{"id": r["id"], "place": f"{r.get('role')} line set on layer {r.get('layer')} ({r.get('rule')}), {r.get('length_m')} m",
                             "px": px_of(view, *r["place"][:2]) if r.get("place") else None}
                            for r in (per.get("line_sets") or {}).get("line_sets") or []]
        regs = {r["id"]: r for r in draft.get("regions") or []}
        ra = view.get("reading_agent") or {}
        out["regions"] = [{"id": i, "place": f"region class {regs.get(i, {}).get('class')} of level {regs.get(i, {}).get('level')}"} for i in ra.get("regions", [])]
        comps = [c for c in draft.get("completions") or [] if c.get("level") == lid]
    else:
        regs = {r["id"]: r for r in draft.get("regions") or []}
        out["regions"] = [{"id": view["region_id"], "place": f"the drawn view region, class {regs.get(view['region_id'], {}).get('class')}"}] if view.get("region_id") else []
        comps = list(draft.get("completions") or [])
    out["completions"] = [{"id": c["id"], "place": f"the build made a {c.get('kind')} on {c.get('level')}: {str(c.get('reason'))[:140]}"} for c in comps]
    return {k: v for k, v in out.items() if v}


# ---------------------------------------------------------------------------------------------------------- the texts
def kinds_md() -> str:
    """The proposal kinds (``FORMAT_MD`` of the reading agent's schemas) and one valid example per kind, made from the schemas."""
    from wenart.reading_agent import schemas as SC

    parts = [SC.FORMAT_MD, "## One valid proposal per kind", ""]
    for k in SC.KINDS:
        parts += [f"### `{k}`", "", "```json", json.dumps(SC.EXAMPLES[k], ensure_ascii=False, indent=1), "```", ""]
    parts += ["(Generated from `wenart/reading_agent/schemas.py`. Use only kinds and answer values listed here; the ids you point at must be "
              "ids of `view.json` of your folder.)"]
    return "\n".join(parts) + "\n"


BRIEF = """# Inspector brief: {view}

You compare a BUILT 3D model with the architect's DRAWINGS of {where}. You can only Read files. Your whole answer is ONE JSON text
(no file to write, no questions, nothing around it). The orchestrator saves it as `{view}.json`.

## What to read, in this order
{files}
2. `view.json`: every id an edit may point at, with a short description of its place and (where known) its pixel on `labelled.jpg`.
3. `kinds.md`: the proposal kinds (what each points at, the answer keys and values, one example each).

## What to do
Look at the drawing first. Then look at the model. List the differences a CLIENT would notice, worst first: a missing or extra
storey, stacking of storeys, overhangs and set-backs, the roof, slabs, the outer walls, openings on the facade, balconies, shopfronts,
stairs, facade materials. A window 20 cm off is not worth an edit. A difference that only comes from the picture (a cut at 1.2 m, a
light, a hedge in front) is not a difference.

At most 6 edits for this view. Each edit is ONE proposal in the reading agent's strict format: `id`, `kind`, `points_at`, `answer`,
`reason`, `confidence`, and no other key. `points_at` holds only ids that stand in `view.json` (or a pixel box
`image:<name>:x0,y0,x1,y1` only where `kinds.md` allows it). You never type a coordinate or a number in an answer. The `reason` says
what the drawing shows at that place (at most 300 characters). A difference that no kind and no id can express goes to `no_edit` with
the reason and the kind it would need. Give each proposal an id of your own (`i1`, `i2`, ...); code renames them.

## The answer (one JSON object)
```json
{{"view": "{view}",
 "differences": [{{"rank": 1, "what": "<the difference, one sentence>", "where": "<room, level or facade side>",
                  "severity": "breaker|major|minor", "proposal_ids": ["i1"]}}],
 "proposals": [{{"id": "i1", "kind": "...", "points_at": ["..."], "answer": {{}}, "reason": "...", "confidence": 0.7}}],
 "no_edit": [{{"what": "<difference>", "reason": "<why no id or kind fits>", "kind_needed": "<the kind it would need>"}}]}}
```
`breaker`: a client sees at once that the building is wrong. `major`: a client notices it. `minor`: only a careful look finds it.
"""


def brief_for(view: dict, files: list) -> str:
    where = {"storey": f"storey {view.get('level')}", "facade": f"the {view.get('side')} facade", "section": "a section"}[view["kind"]]
    names = ", ".join(f"`{f}`" for f in files)
    first = f"1. the pictures, in this order: {names}"
    return BRIEF.format(view=view["id"], where=where, files=first)


# ------------------------------------------------------------------------------------------------------------ the pack
def pack_view(view: dict, out: Path, building: dict, draft: dict, all_views: dict) -> dict:
    """``<out>/<view id>/`` (the module docstring); returns the index row."""
    d = Path(out) / view["id"]
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    names = {"drawing": "drawing.jpg", "side_by_side": "side_by_side.jpg", "overlay": "overlay.jpg", "labelled": "labelled.jpg", "model": "model.jpg"}
    files = []
    for key, name in names.items():
        src = view["images"].get(key)
        if src and Path(src).is_file():
            shutil.copy2(src, d / name)
            files.append(name)
    if view["kind"] == "facade" and "drawing" not in view["images"]:
        (d / "drawings").mkdir()
        for v in all_views.values():
            if v["kind"] == "storey" and v["images"].get("drawing"):
                shutil.copy2(v["images"]["drawing"], d / "drawings" / f"plan_{v['level']}.jpg")
                files.append(f"drawings/plan_{v['level']}.jpg")
    rec = {k: view[k] for k in ("id", "kind", "level", "side", "region_id", "source", "px_per_m", "m_per_px", "notes") if k in view}
    rec["images"] = files
    rec["ids"] = view_ids(view, building, draft)
    rec["labelled_image_note"] = "px is [column, row] on labelled.jpg (and on model.jpg, drawing.jpg and overlay.jpg of a storey: same scale and frame)"
    (d / "view.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False), encoding="utf-8")
    (d / "kinds.md").write_text(kinds_md(), encoding="utf-8")
    (d / "brief.md").write_text(brief_for(view, files), encoding="utf-8")
    return {"view": view["id"], "folder": str(d), "answer_file": f"{view['id']}.json", "ids": {k: len(v) for k, v in rec["ids"].items()}}


def inspect_pack(project: str, work, out, round_n: int = 1, blender: Optional[str] = None, reuse_packet: bool = False,
                 reuse_renders: bool = False, log=print) -> dict:
    """The packet (fresh), the views, one folder per storey, facade and aligned section; returns the index."""
    from wenart.review3d import views as V

    work, out = Path(work), Path(out)
    pk = work / project
    if not (reuse_packet and (pk / "packet.json").is_file()):
        got = V.make_packet(project, work, round_n, log)
        if got is None:
            raise RuntimeError("the fresh reading-agent packet could not be made")
    doc = V.make_views(project, work, blender, reuse_renders=reuse_renders, log=log)
    draft = json.loads((pk / "draft.json").read_text(encoding="utf-8"))
    for v in doc["views"]:
        if v["kind"] == "storey":
            v["reading_agent"] = V.draft_ids(draft, v["level"])
    building = json.loads(Path(doc["building"]).read_text(encoding="utf-8"))
    views = {v["id"]: v for v in doc["views"]}
    rows = []
    for v in doc["views"]:
        if v["kind"] in ("storey", "facade") or (v["kind"] == "section" and (v.get("source") or {}).get("datum") is not None):
            if v["images"].get("side_by_side"):
                rows.append(pack_view(v, out, building, draft, views))
    packet = json.loads((pk / "packet.json").read_text(encoding="utf-8"))
    index = {"project": project, "round": round_n, "work": str(work), "packet": str(pk),
             "packet_identity": {"fingerprint": packet.get("fingerprint"), "commit": packet.get("code_commit")},
             "views": rows, "skipped": [v["id"] for v in doc["views"] if v["id"] not in {r["view"] for r in rows}]}
    (out / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
    log(f"inspect-pack: {len(rows)} folder(s) in {out}")
    return index
