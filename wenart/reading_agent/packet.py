"""The reader's packet (command ``packet``).

What: ``make(project, out, ...)`` writes the folder a reader (a person, or an agent of a Claude Code session that reads files
and images and writes one JSON file) works from:

| file | what it holds |
|---|---|
| ``packet.md`` | what the reader is asked, the drawn things it may point at, the rules of the answer, the proposals' format |
| ``images/`` | every sheet at a readable size with its regions boxed and named; every region cropped with its id, title, class and level in a banner; a crop per stair (the draft's direction drawn); a crop per question |
| ``images.json`` | where each image lies in the drawing: a pixel box on a named image resolves to drawn things (``Source.image_box``) |
| ``draft.json`` | the rule reader's reading by id: regions, levels, walls and line sets with their decisions and margins, openings, stairs, rooms, level marks, the self-check's findings, the loop's open findings, the completions |
| ``draft_pages/`` | the line sets a level of the findings lists past the draft's own list (`per_level.<L>.line_sets.pages` names the files), so none is only counted |
| ``standing.json`` | the decisions of the project's published ``accepted.json`` (round R4, cause 8): they stand unless the reader vetoes one (`standing_veto`); code carries every other one into the round's ``accepted.json`` |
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
from wenart.reading_agent import ident as IDENT
from wenart.reading_agent import images as IM
from wenart.reading_agent import questions as QS
from wenart.reading_agent import standing as ST
from wenart.blender import architect_lessons as LS
from wenart.reading_agent.schemas import FORMAT_MD
from wenart.reading_agent.source import REPO, Source, copy_reading, read_json, write_json

SKIP_CROP_CLASSES = ("title_block",)


def git_head() -> Optional[str]:
    from wenart.replay.corpus import git_head as gh
    return gh(REPO)


def materialise_reading(project: str, out: Path, reading: Optional[Path], *, stored: bool = False, work: Optional[Path] = None,
                        round_n: int = 1, projects_dir: Optional[Path] = None, log=print, ingest=None) -> tuple:
    """``(folder, kind, how)``: the packet's ``reading/`` and what it is. Round R3 (item 1): by default the packet runs on a FRESH reading
    (``fresh.fresh_reading``: the project's own ingest at the current commit, the pre-flight's reading stage, into ``work``/``outputs``;
    a ``work`` folder that already holds this project's reading at this commit is reused); ``reading`` names a folder (a fresh output or a
    corpus) instead; ``stored`` takes the stored reading of ``results/readings`` (no line sets, no gap decisions). A later round
    (``round_n`` > 1) reads the same ``reading/`` again. ``kind`` is ``fresh`` or ``stored``; ``how`` says where it came from."""
    dest = out / "reading"
    if (dest / "building.json").is_file() and reading is None and not stored and work is None and round_n > 1:
        return dest, ("fresh" if any((dest / "reading_check").glob("decisions_*.json")) else "stored"), "kept (the same reading as round 1)"
    if reading is not None:
        folder = Path(reading)
        how = f"named by --reading ({folder})"
    elif stored:
        folder = REPO / "results" / "readings"
        how = "the stored reading of results/readings (--stored)"
    else:
        from wenart.reading_agent import fresh as FR

        work_dir = Path(work) if work else out / "work"
        folder, ran = FR.fresh_reading(project, work_dir, projects_dir, log=log, ingest=ingest)
        shutil.rmtree(dest, ignore_errors=True)
        copy_reading(folder, dest)
        return dest, "fresh", f"the project's own ingest at commit {FR.reading_commit(folder)} ({ran}, work folder {work_dir})"
    if (folder / "building.json").is_file():
        shutil.rmtree(dest, ignore_errors=True)
        copy_reading(folder, dest)
        fresh = any((dest / "reading_check").glob("decisions_*.json"))
        return dest, ("fresh" if fresh else "stored"), how
    src = Source.open(project, folder)
    write_json(dest / "building.json", src.building)
    write_json(dest / "sheets.json", src.sheets)
    return dest, "stored", how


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


def elevation_images(src: Source, im: IM.Imager, p: dict) -> dict:
    """Round S13: the pictures of every drawn elevation or section view (at most ``elevation_views_max``): ``view`` (the whole body at a readable
    size, the region itself may hold four views side by side), ``roof`` (a window of ``elevation_zoom_m`` m round the ridge and eaves), ``ground``
    (the base) and ``storeys`` (a tall strip at the body's left edge with every storey line and level mark). ``{view id: {name: image name}}``."""
    out: dict = {}
    for rec in list(src.elevations().values())[:p["elevation_views_max"]]:
        mpu, off = rec["mpu"], rec["frame"]["offset"]
        y = lambda z: (z - off) / mpu
        bx0, bx1 = rec["body"]["x0_units"], rec["body"]["x1_units"]
        zs = [s["z"] for s in rec["storey_lines"]] + [m["value"] for m in rec.get("marks") or [] if m.get("value") is not None]
        top = max(zs + [rec["roof"].get("ridge_z") or 0.0])
        bottom = min(zs) if zs else 0.0
        pad = p["elevation_picture_pad_m"] / mpu
        names = {}
        win = (bx0 - pad, y(bottom) - pad, bx1 + pad, y(top) + pad)
        e = im.draw(f"elev-{rec['id']}", rec.get("file"), win, text=f"{rec['id']} | {rec['class']} {rec.get('side')} | {(rec.get('title') or {}).get('text')}"[:200],
                    region=rec["region"], long_side=p["elevation_image_px"])
        if e:
            names["view"] = e["name"]
        h = p["elevation_zoom_m"] / mpu
        r0 = rec["roof"].get("eaves_z") if rec["roof"].get("eaves_z") is not None else top
        win = (bx0 - pad, y(r0) - h / 2, bx1 + pad, y(max(top, r0)) + h / 2)
        e = im.draw(f"elev-{rec['id']}-roof", rec.get("file"), win, text=f"{rec['id']} roof: {rec['roof'].get('type')}", region=rec["region"],
                    long_side=p["elevation_image_px"])
        if e:
            names["roof"] = e["name"]
        g = (rec.get("ground") or {}).get("z", bottom)
        win = (bx0 - pad, y(g) - h, bx1 + pad, y(g) + h)
        e = im.draw(f"elev-{rec['id']}-ground", rec.get("file"), win, text=f"{rec['id']} ground line at printed z {g}", region=rec["region"],
                    long_side=p["elevation_image_px"])
        if e:
            names["ground"] = e["name"]
        win = (bx0 - pad, y(bottom) - pad, bx0 + p["elevation_strip_width_m"] / mpu, y(top) + pad)
        e = im.draw(f"elev-{rec['id']}-storeys", rec.get("file"), win, text=f"{rec['id']} storey lines and level marks (left edge)", region=rec["region"],
                    long_side=p["elevation_image_px"])
        if e:
            names["storeys"] = e["name"]
        out[rec["id"]] = names
    return out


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


def question_images(src: Source, im: IM.Imager, qs: list, regions: dict, stairs: dict, p: dict, elevs: Optional[dict] = None) -> int:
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
        if q["kind"] == "elevation_view":
            name = (elevs.get(q["points_at"][0]) or {}).get("view") if elevs else None
        if name is None:
            rid = q.get("region")
            name = regions.get(rid or "")
        q["image"] = f"images/{name}.jpg" if name else None
        q.pop("segments", None)
    return drawn


# ------------------------------------------------------------------------------------------------------ the text


def paged_line_sets(draft: dict) -> tuple:
    """``(files, rows)``: the line-set pages the draft names (``per_level.<L>.line_sets.pages``, written under ``draft_pages/``) and the
    line sets they hold (review S9: the packet's text and its manifest count them, so the reader is told they exist)."""
    pages = [pg for per in (draft.get("per_level") or {}).values() for pg in ((per.get("line_sets") or {}).get("pages") or [])]
    return len(pages), sum(int(pg.get("rows") or 0) for pg in pages)


def packet_md(project: str, draft: dict, qs: list, manifest: dict, round_n: int, regions: dict, standing: Optional[dict] = None) -> str:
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
             f"- project `{project}`, reading `{draft.get('reading_commit')}` ({draft['source']}: {draft.get('reading_how') or '-'}), "
             f"status `{draft.get('status')}`",
             *([] if draft["source"] == "fresh" else
               ["- **a STORED reading**: it holds no line sets (`ls_...`), no gap decisions (`gp_...`) and no pair records; a `line_role`, "
                "an `opening_type` on a gap and an `opening_add` cannot be answered on it. Make the packet again without `--stored`."]),
             IDENT.line_md(IDENT.identity(draft, qs), git_head()),
             f"- {len(draft['regions'])} regions, {len(draft['levels'])} levels, {len(draft['stairs'])} stairs, "
             f"{sum(per['walls']['count'] for per in draft['per_level'].values())} walls",
             f"- self-check: verdict `{draft['self_check'].get('verdict')}`, {len(draft['self_check']['findings'])} findings"
             + (f" (the check could not run: {draft['self_check']['error']})" if draft['self_check'].get('error') else ""),
             f"- the structure loop's open findings of this project: {draft['loop_findings']['open']} "
             f"(date {draft['loop_findings'].get('date')}; the gate counts these)"
             + (f", and {draft['loop_findings']['open_judge']} open opinions of the judge, listed in `lf_` rows, not counted"
                if draft['loop_findings'].get('open_judge') else ""),
             f"- completions the build would make: {len(draft['completions'])}",
             *(ST.md(standing) if standing is not None else []),
             *([f"- **`draft_pages/`**: {paged_line_sets(draft)[1]} more line sets in {paged_line_sets(draft)[0]} file(s), the ones past the "
                f"draft's own list of a level you are asked about (`draft.json` `per_level.<L>.line_sets.pages` names each file); a line set "
                f"listed there is as much yours to judge as one in `draft.json`"] if paged_line_sets(draft)[0] else []),
             f"- {len(qs)} questions: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())), "",
             "A `loop_finding`'s point is the vision model's own, not the drawing's. When code finds it more than "
             f"{params()['loop_place_reach_m']} m off the level's plan ({params()['loop_balcony_depth_m']} m for a balcony: it is drawn outside the walls; `place_check.state` `off_plan`) the question has no place "
             "and no ring (the old point is `place_stored`); trust such a finding by its words and the region image, not by its point. "
             f"A point within {params()['loop_title_reach_m']} m of the plan (`place_check.state` `off_plan` with `title_area` true) lies on the plan's title area: its place and ring stay "
             "and the reach test of a verdict on it is waived as for any `off_plan` point. "
             "A `region_split` question names a region that holds two drawings (its two title texts): it is recorded, no proposal "
             "kind answers it; `question_answer` with `as: keep` records that you saw it.", "",
             *LS.reading_md(limit=params()["reading_lessons_limit"], chars=params()["reading_lesson_chars"]),
             "## The ids you may point at", "",
             "| id | what | where it is described |", "|---|---|---|",
             "| `r<n>` | a region of a sheet | `draft.json` `regions` |",
             "| `L<n>` | a level | `draft.json` `levels` |",
             "| wall ids, opening ids, room ids, stair ids | the reading's own elements | `draft.json` `per_level`, `stairs` |",
             "| `ls_<level>_<n>` | a line set the rule reader decided wall or notation (a fresh reading only) | `draft.json` `per_level` `line_sets` |",
             "| `gp_<level>_<n>` | a gap decision (door, window, opening, closed) | `questions.json` |",
             "| `lm_<n>` | a level mark (an elevation text) | `draft.json` `level_marks` |",
             "| `es_<region>_<side>[_storey_<nnn>\\|_ground_001\\|_roof_001\\|_parapet_001\\|_balcony_<nnn>\\|_sil_<nnn>\\|_band_<nnn>]` | a drawn elevation or section view, "
             "or a line or band of it (round S13) | `draft.json` `elevations`, the table below |",
             "| `sc<nnn>`, `lf_<nnn>`, `q<nnn>` | a finding of the self-check, a finding of the structure loop (its own id holds `/ # |` and is "
             "never written), the question that asks about either: what a `finding_verdict` names | `draft.json` `self_check`, `loop_findings`; "
             "`questions.json` |",
             "| `TEXT:<handle>`, `MTEXT:<handle>`, `<handle>` | a text or an entity of the drawing | `measure --what text` lists them with their ids |",
             "| `image:<name>:x0,y0,x1,y1` | a pixel box on a packet image (pixels from the image's top-left corner, the banner "
             "strip included) | `images.json` |", "",
             FORMAT_MD, "",
             "## Regions of the draft", "", "| id | class (method) | level | title | crop |", "|---|---|---|---|---|"]
    for r in draft["regions"]:
        lines.append(f"| {r['id']} | {r.get('class')} ({r.get('class_method')}) | {r.get('level') or '-'} | "
                     f"{(r.get('title') or '')[:60]} | {('images/' + regions[r['id']] + '.jpg') if r['id'] in regions else '-'} |")
    if draft.get("elevations"):
        lines += ["", "## Drawn elevations and sections (round S13)", "",
                  "A region of elevations holds several views side by side; each has its own table and pictures. Point an `elevation_feature` at "
                  "the ids below (`storey_line`: the line that is the floor of the level you name, optionally with the level mark text that prints "
                  "its height; `ground_line`; `roof_line` with `roof_type`; `parapet`; `balcony`; `setback`; `band`), or at a box on a picture "
                  "when the rule reader found nothing there. Heights are building metres (the printed height less the view's datum).", "",
                  "| view | side | class | width m | datum | floors (id: z) | ground | roof | bands | balconies | pictures |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for v in draft["elevations"]:
            fl = ", ".join(f"{s['id'].split('_storey_')[1]}: {s['z']}" for s in v["storey_lines"] if s["floor"])
            ims = (draft.get("elevation_images") or {}).get(v["id"]) or {}
            lines.append(f"| `{v['id']}` | {v.get('side')} | {v.get('class')} | {v['width_m']} | {v['datum']} | {fl} | "
                         f"{(v.get('ground') or {}).get('id') or '-'} {(v.get('ground') or {}).get('z')} | {v['roof'].get('type')} "
                         f"({v['roof'].get('eaves_z')}/{v['roof'].get('ridge_z')}) | {', '.join(b['id'].split('_band_')[1] + ' ' + str(b['z0']) + '-' + str(b['z1']) for b in v.get('bands') or []) or '-'} | "
                         f"{len(v.get('balconies') or [])} | {', '.join('images/' + n + '.jpg' for n in ims.values()) or '-'} |")
    bl = draft.get("blocks")
    if isinstance(bl, dict) and bl.get("blocks"):
        lines += ["", "## Blocks of the project (a region matches a block by its outline area against this table)", "",
                  "| block | table (ground / typical m2) | plans | built |", "|---|---|---|---|"]
        for b in bl["blocks"]:
            tb = b.get("table") or {}
            lines.append(f"| {b['tag']} | {tb.get('ground')} / {tb.get('typical')} | {', '.join(b.get('plans') or [])} | "
                         f"{'yes' if b['tag'] == bl.get('built') else 'no (listed)'} |")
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
    lines += ST.table_md(standing or {})
    return "\n".join(lines) + "\n"


def tools_md(project: str, packet: Path) -> str:
    p = f"python -m wenart.reading_agent measure --project {project} --packet {packet}"
    return f"""# The measuring commands

Run from the repository root. Every command prints JSON (the thing's `id`, its place in the building's metres where the level has
a frame, the numbers). `--at` and `--to` take any id of the packet (`draft.json`, and the line sets paged under `draft_pages/`) or a pixel box
`image:<name>:x0,y0,x1,y1`.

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

After `apply`: `python -m wenart.reading_agent gate --work <W> --projects {project} --round <n> [--out <folder of its own>] [--results-dir results/reading_agent]`
writes the record `<W>/{project}/round<n>/gate.json` (what `publish` reads) and, in `--out`, `gate.md` and `gate_summary.json`; never give a round folder as
`--out`. Then `publish --work <W> --project {project} --round <n> [--results-dir results/reading_agent]`: `--results-dir` is the published folder ITSELF
(`results/reading_agent`, the folder that holds `<project>/accepted.json`), not `results/`; give the same one to `gate` and `publish`. The gate of a big
project runs more than an hour (the fresh-process reading is a rule of the gate and cannot be skipped); it prints a timestamped line per phase on stderr.
"""


def make(project: str, out, *, round_n: int = 1, reading: Optional[Path] = None, projects_dir: Optional[Path] = None,
         loop_dir: Optional[Path] = None, refresh_check: bool = False, log=print, stored: bool = False,
         work: Optional[Path] = None, ingest=None) -> dict:
    """Write the packet of ``project`` into ``out`` (the module docstring); returns its manifest. The reading is a fresh one by default
    (``materialise_reading``); ``reading`` names one, ``stored`` takes the stored reading of ``results/readings``, ``work`` is the
    pre-flight work folder to reuse (and to write the fresh reading into)."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    p = params()
    rdir, kind, how = materialise_reading(project, out, reading, stored=stored, work=work, round_n=round_n, projects_dir=projects_dir,
                                          log=log, ingest=ingest)
    src = Source.open(project, rdir, projects_dir)
    log(f"{project}: reading {len(src.walls)} walls, {len(src.openings)} openings, {len(src.regions)} regions ({kind}: {how})")
    missing = src.ensure_converted()
    if missing:
        log(f"{project}: no drawing for {', '.join(missing)} (the packet has no images of them)")
    check = DR.self_check(rdir, refresh=refresh_check)
    log(f"{project}: self-check {check.get('verdict')}, {len(check.get('findings') or [])} findings"
        + (f" ({check['error']})" if check.get("error") else ""))
    loop, loop_date, _ld = DR.latest_loop_findings(project, loop_dir)
    comps, note = DR.completions_of(src.building)
    draft = DR.build(src, check, loop, comps, p, loop_date, note, kind)
    draft["reading_how"] = how
    pages = draft.pop("_pages", None) or {}              # round R4 (cause 7): the line sets past the draft's own list, paged per level
    qs = QS.build(src, draft, p)
    (out / "images").mkdir(exist_ok=True)
    for old in (out / "images").glob("*.jpg"):
        old.unlink()
    im = IM.Imager(src, out, p)
    sheets = sheet_images(src, im, p)
    regions = region_images(src, im, p)
    stairs = stair_images(src, im, draft, p)
    elevs = elevation_images(src, im, p)
    n_q = question_images(src, im, qs, regions, stairs, p, elevs)
    log(f"{project}: {len(sheets)} sheet, {len(regions)} region, {len(stairs)} stair, {sum(len(v) for v in elevs.values())} elevation "
        f"({len(elevs)} views) and {n_q} question images, {len(qs)} questions")
    draft["elevation_images"] = elevs
    qs = [dict({"id": q.pop("id")}, **q) for q in qs]
    feedback = None
    if round_n > 1:
        prev = out / f"round{round_n - 1}" / "feedback.md"
        if prev.is_file():
            shutil.copy2(prev, out / "feedback.md")
            feedback = "feedback.md"
        else:
            log(f"{project}: round {round_n} but {prev} does not exist: no feedback.md")
    (out / "packet.json").unlink(missing_ok=True)       # B2': a packet half made has no manifest, never the last one's
    write_json(out / "images.json", im.manifest)
    shutil.rmtree(out / "draft_pages", ignore_errors=True)
    for name, body in pages.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        write_json(out / name, body)
    write_json(out / "draft.json", draft)
    write_json(out / "questions.json", {"version": 1, "project": project, "questions": qs})
    standing = ST.write(out, project)                  # round R4 (cause 8): the published decisions stand unless the reader vetoes one
    (out / "packet.md").write_text(packet_md(project, draft, qs, {}, round_n, regions, standing), encoding="utf-8")
    (out / "tools.md").write_text(tools_md(project, out), encoding="utf-8")
    manifest = {"version": PACKET_VERSION, "project": project, "round": round_n, "source": kind, "reading_kind": kind,
                "reading_how": how, "code_commit": git_head(), "reading_commit": draft.get("reading_commit"),
                "counts": {"regions": len(draft["regions"]), "levels": len(draft["levels"]), "stairs": len(draft["stairs"]),
                           "questions": len(qs), "images": len(im.manifest), "completions": len(comps),
                           "standing": len(standing["standing"]), "reading_lessons": len(LS.reading_lessons(limit=params()["reading_lessons_limit"])), "draft_pages": paged_line_sets(draft)[0], "line_sets_paged": paged_line_sets(draft)[1],
                           "self_check_findings": len(draft["self_check"]["findings"]),
                           "loop_findings_open": draft["loop_findings"]["open"]},
                "feedback": feedback}
    ident = IDENT.identity(draft, qs)                  # review of 10 Dec 2026 (B4): what ties a proposals file to this packet
    manifest.update(fingerprint=ident["fingerprint"], question_prints=ident["question_prints"], finding_prints=ident["finding_prints"])
    write_json(out / "packet.json", manifest)
    return manifest
