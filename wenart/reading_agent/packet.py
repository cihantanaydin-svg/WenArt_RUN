"""The reader's packet (command ``packet``).

What: ``make(project, out, ...)`` writes the folder a reader (a person, or an agent of a Claude Code session that reads files
and images and writes one JSON file) works from:

| file | what it holds |
|---|---|
| ``packet.md`` | what the reader is asked, the drawn things it may point at, the rules of the answer, the proposals' format |
| ``images/`` | every sheet at a readable size with its regions boxed and named; every region cropped with its id, title, class and level in a banner; a crop per stair (the draft's direction drawn); a crop per question |
| ``images.json`` | where each image lies in the drawing: a pixel box on a named image resolves to drawn things (``Source.image_box``) |
| ``draft.json`` | the rule reader's reading by id: regions, levels, walls and line sets with their decisions and margins, openings, stairs, rooms, level marks, the self-check's findings, the loop's open findings, the completions |
| ``questions.json`` | one entry per thing the pipeline is unsure of, with the draft's answer and a crop |
| ``tools.md`` | the measuring commands |
| ``feedback.md`` | (round 2 and later) what the last verify rejected and why, and what the self-check still finds |
| ``reading/`` | the reading the packet is made from (``building.json``, ``sheets.json``, the converted drawings, ``reading_check/``): the later commands read it, not the repository's stored readings |

Why: the reasoning reader sees what an architect sees (the sheets, the regions, the stairs), the rule reader's answer and where
it is unsure, and answers by id. It never types a coordinate.

How: pure CPU; the drawings are drawn with ``wenart.read_bakeoff.render`` (ezdxf and matplotlib). No model API, no HTTP, no key.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

from wenart.reading_agent import PACKET_VERSION, params
from wenart.reading_agent import draft as DR
from wenart.reading_agent import images as IM
from wenart.reading_agent import questions as QS
from wenart.reading_agent.source import REPO, Source, copy_reading, read_json, write_json

SKIP_CROP_CLASSES = ("title_block",)


def git_head() -> Optional[str]:
    from wenart.replay.corpus import git_head as gh
    return gh(REPO)


def materialise_reading(project: str, out: Path, reading: Optional[Path]) -> Path:
    """The packet's ``reading/``: copied from a fresh output folder, or written from the stored reading (the corpus of
    ``results/readings``); an existing ``reading/`` is kept (round 2 reads the same reading again)."""
    dest = out / "reading"
    if (dest / "building.json").is_file() and reading is None:
        return dest
    folder = Path(reading) if reading else REPO / "results" / "readings"
    if (folder / "building.json").is_file():
        shutil.rmtree(dest, ignore_errors=True)
        copy_reading(folder, dest)
        return dest
    src = Source.open(project, folder)
    write_json(dest / "building.json", src.building)
    write_json(dest / "sheets.json", src.sheets)
    return dest


# ------------------------------------------------------------------------------------------------------ images
def sheet_images(src: Source, im: IM.Imager, p: dict) -> list:
    out = []
    for d in src.sheets.get("documents") or []:
        for sh in d.get("sheets") or []:
            box = sh.get("box")
            if not box or box[2] - box[0] <= 0 or box[3] - box[1] <= 0:
                continue
            regs = [(r["box"], r["id"] + (" " + str(r.get("class")) if r.get("class") else "")
                     + (" " + r["level"]["id"] if (r.get("level") or {}).get("id") else ""))
                    for r in src.regions.values() if r.get("file") == d["file"] and r.get("sheet") == sh["id"] and r.get("box")]
            for rb, _lab in regs:                  # the sheet's box is the frames'; a region may lie beyond it
                box = [min(box[0], rb[0]), min(box[1], rb[1]), max(box[2], rb[2]), max(box[3], rb[3])]
            name = f"sheet-{Path(d['file']).stem}-{sh['id']}"
            e = im.draw(name, d["file"], box, text=f"sheet {sh['id']} of {d['file']}: {len(regs)} region(s), boxed and named",
                        boxes=regs, long_side=p["sheet_px"])
            if e:
                out.append(e)
    return out


def region_text(r: dict) -> str:
    lv = r.get("level") or {}
    title = ((r.get("title") or {}).get("text")) or ""
    return (f"{r['id']} | class {r.get('class')} ({r.get('class_method')}) | level {lv.get('id') or '-'} "
            f"{lv.get('label') or ''} | {title}")


def region_images(src: Source, im: IM.Imager, p: dict) -> dict:
    """``{region id: image name}`` for the regions drawn (plans first, then the rest by id, at most ``region_crop_max``)."""
    order = sorted((r for r in src.regions.values() if r.get("box") and r.get("class") not in SKIP_CROP_CLASSES),
                   key=lambda r: (r.get("class") not in ("floor_plan", "alternative_floor_plan"), r["id"]))
    made = {}
    for r in order[:p["region_crop_max"]]:
        from wenart.read_bakeoff.render import pad_window
        e = im.draw(f"region-{r['id']}", r.get("file"), pad_window(r["box"]), text=region_text(r), region=r["id"],
                    level=(r.get("level") or {}).get("id"))
        if e:
            made[r["id"]] = e["name"]
    return made


def stair_images(src: Source, im: IM.Imager, draft: dict, p: dict) -> dict:
    made = {}
    for st in draft["stairs"]:
        t = src.resolve(st["id"])
        if not t.box or not t.mpu or not st.get("level"):
            continue
        pad = p["stair_pad_m"] / t.mpu
        win = (t.box[0] - pad, t.box[1] - pad, t.box[2] + pad, t.box[3] + pad)
        segs = []
        c, d = st.get("center"), st.get("direction")
        if c and d:
            a = src.to_dxf(st["level"], c)
            b = src.to_dxf(st["level"], (c[0] + d[0] * 1.2, c[1] + d[1] * 1.2))
            if a and b:
                segs.append((a, b))
        text = (f"{st['id']} | {st['kind']} stair | from {st['from']} to {st['to']} | draft: first flight climbs toward "
                f"{st['climbs_toward'] or '?'} (the red line){' (assumed)' if st.get('direction_assumed') else ''}")
        e = im.draw(f"stair-{st['id']}", t.file, win, text=text, region=t.region, level=st["level"], handles=t.handles,
                    segments=segs)
        if e:
            made[st["id"]] = e["name"]
    return made


def question_images(src: Source, im: IM.Imager, qs: list, regions: dict, stairs: dict, p: dict) -> int:
    """Draw the crop of each question (the first ``max_question_images``); a question with no place of its own shows the image of
    its stair or its region."""
    drawn = 0
    for q in qs:
        name = None
        stair = next((i for i in q["points_at"] if i in stairs), None)
        if q["kind"] == "stair" and stair:
            name = stairs[stair]
        elif q.get("place") and q.get("level") and drawn < p["max_question_images"]:
            lid = q["level"]
            fr = src.frame(lid)
            c = src.to_dxf(lid, q["place"]) if fr else None
            if c and fr:
                mpu = fr.metres_per_unit
                handles: list = []
                for i in q["points_at"][:4]:
                    try:
                        handles += src.resolve(i).handles
                    except Exception:  # noqa: BLE001
                        pass
                segs = []
                for a, b in q.get("segments") or []:
                    pa, pb = src.to_dxf(lid, a), src.to_dxf(lid, b)
                    if pa and pb:
                        segs.append((pa, pb))
                e = im.draw(f"q{q['id'][1:]}", fr.file, im.window_around(c, p["question_window_m"], mpu),
                            text=f"{q['id']} | {q['kind']} | {lid} | {q['why']}"[:200], region=fr.region_id, level=lid,
                            handles=handles[:40], rings=[(c[0], c[1], p["ring_m"] / mpu)], segments=segs)
                if e:
                    name = e["name"]
                    drawn += 1
        if name is None:
            rid = q.get("region")
            name = regions.get(rid or "")
        q["image"] = f"images/{name}.jpg" if name else None
        q.pop("segments", None)
    return drawn


# ------------------------------------------------------------------------------------------------------ the text
FORMAT_MD = """\
## The proposals file

Write ONE json file, `proposals.json`:

```json
{"model": "<your model name, free text>", "round": 1, "project": "<project>",
 "proposals": [
  {"id": "p001", "kind": "region_class", "points_at": ["r4"], "answer": {"class": "floor_plan"},
   "reason": "the title '2. KAT PLANI' and 40 room labels", "confidence": 0.9}
 ]}
```

Every proposal has `id` (unique in the file), `kind`, `points_at` (a non-empty list of ids of this packet, or pixel boxes
`image:<image name>:x0,y0,x1,y1` on a packet image), `answer` (an object of text: NO numbers, NO coordinates), `reason` (one
sentence, at most 300 characters) and `confidence` (0 to 1). A file with an unknown kind, a missing id, a number in an answer
or a coordinate anywhere is rejected whole, with the line. You never type a coordinate: you point at ids; code resolves them.

| kind | points_at | answer |
|---|---|---|
| `region_class` | a region id | `{"class": "floor_plan\\|section\\|elevation\\|site_plan\\|roof_plan\\|detail\\|title_block\\|legend\\|table\\|other\\|furniture_plan\\|alternative_floor_plan\\|3d_view\\|schedule"}` |
| `storey` | the plan region's id | `{"level_name": "2. Kat", "elevation": {"from_text": "<text id>"}}` (or `{"from_mark": "<level mark id>"}`, or `{"same_as": "<level id>"}`; the key `elevation` is optional) |
| `repeat_of` | a region id | `{"repeat_of": "<region id>"}` |
| `stacking_anchor` | two drawn ids that are the same place (stairs, grid texts, columns) | `{"levels": ["L1", "L2"]}` (the level of each id, in order) |
| `line_role` | a line-set id (`ls_...`) or a wall id | `{"role": "wall\\|notation\\|frame\\|stair_edge\\|furniture"}` |
| `opening_type` | an opening id or a gap id (`gp_...`) | `{"type": "door\\|window\\|opening\\|closed"}` |
| `stair_route` | a stair id | `{"from": "L0", "to": "L1", "direction": "up\\|down\\|left\\|right"}` (the way the first numbered flight climbs on the page) |
| `completion` | a room, level or region id | `{"completion": "slab\\|stair_continues\\|stair_landing\\|stair_passage\\|roof_flat\\|hull_wall\\|door_landing\\|none"}` (`none`: no completion here; the reason says why) |
| `storey_from_section` | the section region id and the level texts or marks it reads | `{"level_name": "3. Kat", "repeat_plan": "<plan region id>"}` |
| `question_answer` | the question's own ids | `{"question": "q012", "as": "<one of the kinds above, or keep>", "answer": {...that kind's answer...}}` (`keep`: the draft is right) |

What code does with a proposal: `accepted_from_documents` (the drawing's geometry and texts confirm it), `accepted_inferred`
(nothing contradicts it: it is built, labelled `inferred`, with your model, the round and your reason) or `rejected` (a
measurement contradicts it; the next round's `feedback.md` says which). A proposal never moves or deletes a drawn line the checks
confirm: a wall that bounds a room, lies on a wall layer and is drawn by the document stays a wall.
"""


def packet_md(project: str, draft: dict, qs: list, manifest: dict, round_n: int, regions: dict) -> str:
    kinds: dict = {}
    for q in qs:
        kinds[q["kind"]] = kinds.get(q["kind"], 0) + 1
    lines = [f"# Reading packet: {project} (round {round_n})", "",
             "You read the drawings of this project like an architect and correct the rule reader's draft. The rule reader is "
             "right on most of a project and unsure on the rest; `questions.json` lists what it is unsure of. You do not "
             "draw anything and you never type a coordinate: you point at ids (listed in `draft.json`) or at a pixel box on a "
             "packet image, and you write proposals. Code measures every proposal against the drawing and tells you what "
             "it accepted and what it rejected (`feedback.md` of the next round).", "",
             "Nothing here calls a model: this packet is files in, one file out. Look at the images (the sheets first, then "
             "the regions, the stairs and the question crops), read `draft.json`, use the measuring commands of `tools.md` "
             "where an image is not enough (a distance, an area, the texts and the layers at a place, a zoom), and write "
             "`proposals.json`.", "",
             "## Where to start", "",
             "1. The sheets (`images/sheet-*.jpg`): which region is a plan, a section, an elevation, a site plan, a detail; "
             "which storey each plan is; which regions repeat one another; which plans stack on which.",
             "2. The levels (`draft.json` `levels`): the name, the elevation and its source, the registration. A level with "
             "`reading_confidence: low` carries its reasons.",
             "3. The stairs (`images/stair-*.jpg`): from which storey to which, and which way the first numbered flight "
             "climbs on the page (the red line is the draft's).",
             "4. The questions (`questions.json`, in the order of the reader's attention), each with its crop.",
             "5. Anything else you see in the images that the draft got wrong: a line set that is a wall or a notation, an "
             "opening of another type, a completion the building needs.", "",
             "## What is in this packet", "",
             f"- project `{project}`, reading `{draft.get('reading_commit')}` ({draft['source']}), status `{draft.get('status')}`",
             f"- {len(draft['regions'])} regions, {len(draft['levels'])} levels, {len(draft['stairs'])} stairs, "
             f"{sum(per['walls']['count'] for per in draft['per_level'].values())} walls",
             f"- self-check: verdict `{draft['self_check'].get('verdict')}`, {len(draft['self_check']['findings'])} findings"
             + (f" (the check could not run: {draft['self_check']['error']})" if draft['self_check'].get('error') else ""),
             f"- the structure loop's open findings of this project: {draft['loop_findings']['open']} "
             f"(date {draft['loop_findings'].get('date')})",
             f"- completions the build would make: {len(draft['completions'])}",
             f"- {len(qs)} questions: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())), "",
             "## The ids you may point at", "",
             "| id | what | where it is described |", "|---|---|---|",
             "| `r<n>` | a region of a sheet | `draft.json` `regions` |",
             "| `L<n>` | a level | `draft.json` `levels` |",
             "| wall ids, opening ids, room ids, stair ids | the reading's own elements | `draft.json` `per_level`, `stairs` |",
             "| `ls_<level>_<n>` | a line set the rule reader decided wall or notation (a fresh reading only) | `draft.json` `per_level` `line_sets` |",
             "| `gp_<level>_<n>` | a gap decision (door, window, opening, closed) | `questions.json` |",
             "| `lm_<n>` | a level mark (an elevation text) | `draft.json` `level_marks` |",
             "| `TEXT:<handle>`, `MTEXT:<handle>`, `<handle>` | a text or an entity of the drawing | `measure --what text` lists them with their ids |",
             "| `image:<name>:x0,y0,x1,y1` | a pixel box on a packet image (pixels from the image's top-left corner, the banner "
             "strip included) | `images.json` |", "",
             FORMAT_MD, "",
             "## Regions of the draft", "", "| id | class (method) | level | title | crop |", "|---|---|---|---|---|"]
    for r in draft["regions"]:
        lines.append(f"| {r['id']} | {r.get('class')} ({r.get('class_method')}) | {r.get('level') or '-'} | "
                     f"{(r.get('title') or '')[:60]} | {('images/' + regions[r['id']] + '.jpg') if r['id'] in regions else '-'} |")
    lines += ["", "## Levels of the draft", "", "| id | label | elevation (source) | region | confidence |", "|---|---|---|---|---|"]
    for lv in draft["levels"]:
        lines.append(f"| {lv['id']} | {lv.get('label')} | {lv.get('elevation')} ({lv.get('elevation_source')}) | "
                     f"{lv.get('region')} | {lv.get('reading_confidence') or '-'} |")
    lines += ["", "## The first questions", "", "| id | kind | level | why | image |", "|---|---|---|---|---|"]
    for q in qs[:25]:
        lines.append(f"| {q['id']} | {q['kind']} | {q.get('level') or '-'} | {str(q['why'])[:110].replace('|', '/')} | "
                     f"{q.get('image') or '-'} |")
    if len(qs) > 25:
        lines.append(f"| ... | | | {len(qs) - 25} more in `questions.json` | |")
    return "\n".join(lines) + "\n"


def tools_md(project: str, packet: Path) -> str:
    p = f"python -m wenart.reading_agent measure --project {project} --packet {packet}"
    return f"""# The measuring commands

Run from the repository root. Every command prints JSON (the thing's `id`, its place in the building's metres where the level has
a frame, the numbers). `--at` and `--to` take any id of the packet (`draft.json`) or a pixel box `image:<name>:x0,y0,x1,y1`.

| command | what it answers |
|---|---|
| `{p} --what distance --at <id> --to <id>` | the distance of two drawn things in metres (centres; the nearest points too, for lines) |
| `{p} --what area --at <room id | closed outline id>` | the area of a closed outline in m2 (a room's polygon, a closed polyline of the drawing), and the area text inside it |
| `{p} --what text --at <id>` | the texts of the drawing at a place or in a region (their ids `TEXT:<handle>`, the string, the layer) |
| `{p} --what layers --at <id>` | the layers of the drawing's entities at a place, what each layer's name means, how many entities and which |
| `{p} --what zoom --at <id> [--to <id>]` | a zoomed crop of a region or a place (the image's path is returned; it is a packet image, so a pixel box on it resolves) |
| `{p} --what lines --at <id>` | the line sets at a place with the draft's roles, margins and deciders; the built walls there |

Verify a proposals file (round `n`) with `python -m wenart.reading_agent verify --project {project} --packet {packet} --proposals
<file> --out {packet}/round<n>/`; it writes `verdicts.json` and `feedback.md`, which the next `packet --round n+1` copies in.
"""


def make(project: str, out, *, round_n: int = 1, reading: Optional[Path] = None, projects_dir: Optional[Path] = None,
         loop_dir: Optional[Path] = None, refresh_check: bool = False, log=print) -> dict:
    """Write the packet of ``project`` into ``out`` (the module docstring); returns its manifest."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    p = params()
    rdir = materialise_reading(project, out, reading)
    src = Source.open(project, rdir, projects_dir)
    kind = "fresh" if (reading and (Path(reading) / "building.json").is_file()) else \
        ("fresh" if (rdir / "reading_check").is_dir() and any((rdir / "reading_check").glob("decisions_*.json")) else "stored")
    log(f"{project}: reading {len(src.walls)} walls, {len(src.openings)} openings, {len(src.regions)} regions ({kind})")
    missing = src.ensure_converted()
    if missing:
        log(f"{project}: no drawing for {', '.join(missing)} (the packet has no images of them)")
    check = DR.self_check(rdir, refresh=refresh_check)
    log(f"{project}: self-check {check.get('verdict')}, {len(check.get('findings') or [])} findings"
        + (f" ({check['error']})" if check.get("error") else ""))
    loop, loop_date, _ld = DR.latest_loop_findings(project, loop_dir)
    comps, note = DR.completions_of(src.building)
    draft = DR.build(src, check, loop, comps, p, loop_date, note, kind)
    qs = QS.build(src, draft, p)
    (out / "images").mkdir(exist_ok=True)
    for old in (out / "images").glob("*.jpg"):
        old.unlink()
    im = IM.Imager(src, out, p)
    sheets = sheet_images(src, im, p)
    regions = region_images(src, im, p)
    stairs = stair_images(src, im, draft, p)
    n_q = question_images(src, im, qs, regions, stairs, p)
    log(f"{project}: {len(sheets)} sheet, {len(regions)} region, {len(stairs)} stair and {n_q} question images, {len(qs)} questions")
    qs = [dict({"id": q.pop("id")}, **q) for q in qs]
    feedback = None
    if round_n > 1:
        prev = out / f"round{round_n - 1}" / "feedback.md"
        if prev.is_file():
            shutil.copy2(prev, out / "feedback.md")
            feedback = "feedback.md"
        else:
            log(f"{project}: round {round_n} but {prev} does not exist: no feedback.md")
    write_json(out / "images.json", im.manifest)
    write_json(out / "draft.json", draft)
    write_json(out / "questions.json", {"version": 1, "project": project, "questions": qs})
    (out / "packet.md").write_text(packet_md(project, draft, qs, {}, round_n, regions), encoding="utf-8")
    (out / "tools.md").write_text(tools_md(project, out), encoding="utf-8")
    manifest = {"version": PACKET_VERSION, "project": project, "round": round_n, "source": kind,
                "code_commit": git_head(), "reading_commit": draft.get("reading_commit"),
                "counts": {"regions": len(draft["regions"]), "levels": len(draft["levels"]), "stairs": len(draft["stairs"]),
                           "questions": len(qs), "images": len(im.manifest), "completions": len(comps),
                           "self_check_findings": len(draft["self_check"]["findings"]),
                           "loop_findings_open": draft["loop_findings"]["open"]},
                "feedback": feedback}
    write_json(out / "packet.json", manifest)
    return manifest
