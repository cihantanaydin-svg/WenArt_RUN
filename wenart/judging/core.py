"""Blind A/B judging: prepare presentations (both orders, different batches, neutral names)
and tally the unblinded votes. Only Pillow, numpy-free stdlib."""
from __future__ import annotations

import hashlib
import io
import json
import os
import random
import re
import secrets
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

KINDS = ("looks", "fidelity")
FIXED_MTIME = 1700000000  # every written file gets this time: no order hint
ASPECT_CUES = {  # docs/milestone7.md section 8.2
    "materials": "surface texture, reflections, wear, believable material scale",
    "lighting": "light falloff, soft shadows, window light, no flat fill",
    "furniture": "proportions, contact with the floor, soft goods, believable detail",
    "photo": "the image as a whole: camera, exposure, colour, absence of render artefacts",
}
ASPECT_NAME = {"photo": "overall photographic quality"}
Q_LOOKS = ("Look at the two images (A and B). Both show the same view from the same camera.\n"
           "Question: which image looks more like a real photograph? Judge the image as a whole: materials, light, "
           "furniture and plants, camera and exposure, and the absence of render artefacts.\n"
           "Answer A or B. Answer tie only if you truly cannot tell.")
Q_ASPECT = ("Look at the two images. Both show the same view from the same camera.\n"
            "Question: which image looks more like a real photograph in its {aspect_name}? Compare A with B.\n"
            "Judge only {aspect_name}: {aspect_cues}\n"
            "Answer with the image whose {aspect_name} is more photographic. Answer tie only if you truly cannot tell.")
Q_FIDELITY = ("The first image is the architect's drawing of a building. A and B are two images of the building.\n"
              "Question: which of A and B matches the drawing better? Check the number of storeys, the layout, the "
              "positions of walls, doors and windows, the proportions and the built shapes.\n"
              "Judge only how faithful the image is to the drawing, not which one looks more real or prettier. "
              "Answer A or B. Answer tie only if you truly cannot tell.")
ANSWER_FORMAT = {"task": "<task id>", "winner": "A | B | tie", "confidence": "low | medium | high",
                 "reason": "<one or two sentences>", "artefacts_A": ["<visible defect in A>"],
                 "artefacts_B": ["<visible defect in B>"]}

BRIEF = """# Blind judging brief

You are a judge. You see pairs of images and say which one is better for one question. You do not know where
the images come from, and nothing in a file name or a file's data tells you; do not try to guess it.

How to work:
1. Read `tasks.json` in this folder. It is a list of tasks. Each task has `image_A`, `image_B`, sometimes a `drawing`,
   a `question` and sometimes a `note`.
2. For EVERY task, open (Read) every image of it: `drawing` (if given), `image_A` and `image_B`. Look at the whole image,
   then at details. Never answer from the file names.
3. Answer the `question` of the task. `tie` only when you truly cannot tell.
4. List the visible defects you saw in each image (`artefacts_A`, `artefacts_B`; an empty list if none).

Your answer is ONLY a JSON list, one object per task, nothing else (no file to write, no text around it, no
questions). Format of one object:

```json
{answer_format}
```

`winner` is `"A"`, `"B"` or `"tie"`. `confidence` is `"low"`, `"medium"` or `"high"`. Keep every `reason` short.
Answer all {n} tasks of this batch.
"""


class SpecError(ValueError):
    pass


# ---------------------------------------------------------------- pairs
def _load_spec(path) -> dict:
    spec = json.loads(Path(path).read_text())
    if spec.get("question_kind") not in KINDS:
        raise SpecError(f"question_kind must be one of {KINDS}")
    comps = spec.get("comparisons")
    if not comps:
        raise SpecError("no comparisons")
    seen = set()
    for c in comps:
        for k in ("id", "x", "y"):
            if not c.get(k):
                raise SpecError(f"comparison without '{k}': {c}")
        if c["id"] in seen:
            raise SpecError(f"duplicate id {c['id']}")
        seen.add(c["id"])
        for k in ("x", "y", "drawing"):
            if c.get(k) and not Path(c[k]).is_file():
                raise SpecError(f"{c['id']}: {k} not found: {c[k]}")
        if spec["question_kind"] == "fidelity" and not c.get("drawing"):
            raise SpecError(f"{c['id']}: fidelity needs a drawing")
        if c.get("aspects"):
            if spec["question_kind"] != "looks":
                raise SpecError(f"{c['id']}: aspects only for looks")
            bad = [a for a in c["aspects"] if a not in ASPECT_CUES]
            if bad:
                raise SpecError(f"{c['id']}: unknown aspects {bad}; use {list(ASPECT_CUES)}")
    return spec


def _open_rgb(path, max_side: int) -> Image.Image:
    im = Image.open(path)
    im.load()
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.getchannel("A"))
        im = bg
    else:
        im = im.convert("RGB")
    if max_side and max(im.size) > max_side:
        s = max_side / max(im.size)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    return im


def _jpg_bytes(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92, subsampling=0)  # no exif, icc, comment passed: nothing carried over
    return buf.getvalue()


def _write(path: Path, data: bytes) -> str:
    path.write_bytes(data)
    os.utime(path, (FIXED_MTIME, FIXED_MTIME))
    return str(path.resolve())


def make_pairs(spec_path, out, seed=None, batch_size: int = 8, max_side: int = 1600) -> dict:
    spec = _load_spec(spec_path)
    kind = spec["question_kind"]
    seed = secrets.randbits(32) if seed is None else int(seed)
    rng = random.Random(seed)
    out = Path(out)
    if (out / "public").exists() or (out / "private").exists():
        raise SpecError(f"{out} already holds a judging set; use a new --out")
    comps = list(spec["comparisons"])

    # 1. encode each image once (same bytes in both orders); y gets x's pixel size
    enc = {}
    for c in comps:
        x = _open_rgb(c["x"], max_side)
        y = _open_rgb(c["y"], max_side)
        if y.size != x.size:
            y = y.resize(x.size, Image.LANCZOS)
        enc[c["id"]] = {"x": _jpg_bytes(x), "y": _jpg_bytes(y),
                        "drawing": _jpg_bytes(_open_rgb(c["drawing"], max_side)) if c.get("drawing") else None}

    # 2. presentations: (comparison, order); the two orders of one comparison go to different batches
    n_pres = 2 * len(comps)
    n_batches = max(2, -(-n_pres // max(1, batch_size)))
    order = list(comps)
    rng.shuffle(order)
    slots = [[] for _ in range(n_batches)]
    load = [0] * n_batches
    for c in order:
        a_batch = min(range(n_batches), key=lambda b: (load[b], rng.random()))
        load[a_batch] += 1
        b_batch = min((b for b in range(n_batches) if b != a_batch), key=lambda b: (load[b], rng.random()))
        load[b_batch] += 1
        first = rng.choice(["xy", "yx"])  # which order goes to the first chosen batch
        second = "yx" if first == "xy" else "xy"
        slots[a_batch].append((c, first))
        slots[b_batch].append((c, second))

    # 3. write batches
    names = set()

    def neutral() -> str:
        while True:
            n = f"{rng.getrandbits(48):012x}"
            if n not in names:
                names.add(n)
                return n

    key = {"seed": seed, "question_kind": kind, "tasks": {}}
    n_tasks = 0
    for k, items in enumerate(slots, 1):
        rng.shuffle(items)
        bdir = out / "public" / f"batch_{k}"
        bdir.mkdir(parents=True)
        tasks = []
        for c, od in items:
            sides = {"A": od[0], "B": od[1]}  # od "xy": x is A
            paths = {s: _write(bdir / f"{neutral()}.jpg", enc[c["id"]][sides[s]]) for s in "AB"}
            drawing = _write(bdir / f"{neutral()}.jpg", enc[c["id"]]["drawing"]) if enc[c["id"]]["drawing"] else None
            asps = c.get("aspects") if kind == "looks" else None
            for asp in (asps or [None]):
                if kind == "fidelity":
                    q = Q_FIDELITY
                elif asp:
                    q = Q_ASPECT.format(aspect_name=ASPECT_NAME.get(asp, asp), aspect_cues=ASPECT_CUES[asp])
                else:
                    q = Q_LOOKS
                tid = "t" + neutral()
                tasks.append({"task": tid, "image_A": paths["A"], "image_B": paths["B"], "drawing": drawing,
                              "question": q, "note": c.get("note") or "", "answer_format": ANSWER_FORMAT})
                key["tasks"][tid] = {"comparison": c["id"], "aspect": asp, "order": od, "A": sides["A"],
                                     "batch": f"batch_{k}"}
                n_tasks += 1
        rng.shuffle(tasks)
        _write(bdir / "tasks.json", json.dumps(tasks, indent=1).encode())
        _write(bdir / "brief.md", BRIEF.format(answer_format=json.dumps(ANSWER_FORMAT, indent=1), n=len(tasks)).encode())
    priv = out / "private"
    priv.mkdir(parents=True)
    key["comparisons"] = {c["id"]: {"x": str(c["x"]), "y": str(c["y"])} for c in comps}
    key["x_sha"] = {c["id"]: hashlib.sha256(enc[c["id"]]["x"]).hexdigest()[:12] for c in comps}
    (priv / "key.json").write_text(json.dumps(key, indent=1))
    return {"tasks": n_tasks, "batches": n_batches, "seed": seed}


# ---------------------------------------------------------------- tally
def parse_answer_text(text: str):
    """The judge's JSON list, tolerant of a code fence or text around it. Raises ValueError."""
    text = text.strip()
    cands = [text] + [m.group(1).strip() for m in re.finditer(r"```(?:json|JSON)?\s*(.*?)```", text, re.S)]
    dec = json.JSONDecoder()
    for t in cands:
        found = []
        try:
            found.append(json.loads(t))
        except ValueError:
            for i, ch in enumerate(t):
                if ch == "[":
                    try:
                        found.append(dec.raw_decode(t[i:])[0])
                        break
                    except ValueError:
                        continue
        for v in found:
            if isinstance(v, dict):
                v = v["answers"] if isinstance(v.get("answers"), list) else ([v] if "task" in v else None)
            if isinstance(v, list):
                return v
    raise ValueError("no JSON list found")


def _norm_winner(w):
    s = str(w).strip().strip('."\'').lower()
    return {"a": "A", "b": "B", "tie": "tie", "image a": "A", "image b": "B"}.get(s)


def _short(s, n=160):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 1] + "…"


def _as_list(v):
    if v is None:
        return []
    return [str(i) for i in v] if isinstance(v, list) else [str(v)]


def tally(dir_, answers_dir, out) -> dict:
    key = json.loads((Path(dir_) / "private" / "key.json").read_text())
    ktasks = key["tasks"]
    rejected, votes = [], []  # votes: dict(task, judge, batch, winner_xy)
    seen = set()
    files = sorted(Path(answers_dir).glob("*.json"))
    for f in files:
        batch, _, judge = f.stem.partition("__")
        if not judge:
            rejected.append({"file": f.name, "reason": "file name is not <batch>__<judge>.json"})
            continue
        try:
            items = parse_answer_text(f.read_text())
        except ValueError as e:
            rejected.append({"file": f.name, "reason": str(e)})
            continue
        for it in items:
            tid = it.get("task") if isinstance(it, dict) else None
            if tid not in ktasks:
                rejected.append({"file": f.name, "task": tid, "reason": "unknown task"})
                continue
            if ktasks[tid]["batch"] != batch:
                rejected.append({"file": f.name, "task": tid, "reason": "task is not in this batch"})
                continue
            w = _norm_winner(it.get("winner"))
            if w is None:
                rejected.append({"file": f.name, "task": tid, "reason": f"bad winner {it.get('winner')!r}"})
                continue
            if (tid, judge) in seen:
                rejected.append({"file": f.name, "task": tid, "reason": "second answer of this judge"})
                continue
            seen.add((tid, judge))
            kt = ktasks[tid]
            xy = "tie" if w == "tie" else (kt["A"] if w == "A" else ("y" if kt["A"] == "x" else "x"))
            votes.append({"task": tid, "judge": judge, "batch": batch, "presented_as": w, "vote": xy,
                          "confidence": it.get("confidence"), "reason": it.get("reason", ""),
                          "arte": {kt["A"]: _as_list(it.get("artefacts_A")), ("y" if kt["A"] == "x" else "x"):
                                   _as_list(it.get("artefacts_B"))}, "order": kt["order"], "_w": w})
    judges = sorted({v["judge"] for v in votes})
    expected = 2 * len(judges)  # every judge sees both orders (in different batches)

    # one unit per (comparison, aspect)
    units = defaultdict(list)
    for v in votes:
        kt = ktasks[v["task"]]
        units[(kt["comparison"], kt["aspect"])].append(v)
    all_units = sorted({(t["comparison"], t["aspect"]) for t in ktasks.values()}, key=lambda u: (u[0], u[1] or ""))
    comps = []
    summary = Counter()
    for u in all_units:
        vs = units.get(u, [])
        cnt = Counter(v["vote"] for v in vs)
        verdict = "x" if cnt["x"] >= 3 else "y" if cnt["y"] >= 3 else "tie"
        summary[verdict] += 1
        arte = {"x": [], "y": []}
        for v in vs:
            for s in "xy":
                for a in v["arte"].get(s, []):
                    if a not in arte[s]:
                        arte[s].append(a)
        comps.append({"id": u[0], "aspect": u[1], "votes": {"x": cnt["x"], "y": cnt["y"], "tie": cnt["tie"]},
                      "n_votes": len(vs), "expected_votes": expected, "missing_votes": max(0, expected - len(vs)),
                      "verdict": verdict,
                      "reasons": [{"judge": v["judge"], "order": v["order"], "vote": v["vote"],
                                   "confidence": v["confidence"], "reason": _short(v["reason"])} for v in vs],
                      "artefacts": arte})
    nontie = [v for v in votes if v["_w"] != "tie"]
    share_a = (sum(1 for v in nontie if v["_w"] == "A") / len(nontie)) if nontie else None
    # judge agreement: same task answered by two judges, same winner
    by_task = defaultdict(list)
    for v in votes:
        by_task[v["task"]].append(v["_w"])
    agree = tot = 0
    for ws in by_task.values():
        for i in range(len(ws)):
            for j in range(i + 1, len(ws)):
                tot += 1
                agree += ws[i] == ws[j]
    res = {"question_kind": key["question_kind"], "judges": judges, "votes_total": len(votes),
           "expected_votes_per_item": expected, "summary": {k: summary[k] for k in ("x", "y", "tie")},
           "position_bias": {"share_A_among_non_tie": share_a, "non_tie_votes": len(nontie)},
           "judge_agreement": {"pairs": tot, "agree": agree, "share": (agree / tot) if tot else None},
           "comparisons": comps, "rejected": rejected}
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    (outp / "results.json").write_text(json.dumps(res, indent=1))
    (outp / "results.md").write_text(_md(res))
    return res


def _md(r) -> str:
    pb, ja = r["position_bias"], r["judge_agreement"]
    f = lambda v: "n/a" if v is None else f"{v:.0%}"  # noqa: E731
    L = [f"# Blind judging results ({r['question_kind']})", "",
         f"Judges: {', '.join(r['judges']) or 'none'}; votes: {r['votes_total']}; "
         f"expected per item: {r['expected_votes_per_item']}.", "",
         f"Verdicts: x wins {r['summary']['x']}, y wins {r['summary']['y']}, tie {r['summary']['tie']} "
         "(a side needs at least 3 votes).", "",
         f"Position bias (share of A among non-tie votes): {f(pb['share_A_among_non_tie'])} "
         f"({pb['non_tie_votes']} votes; 50% is none).",
         f"Judge agreement: {f(ja['share'])} ({ja['agree']} of {ja['pairs']} pairs of answers).", "",
         "| item | x | y | tie | verdict | reasons | artefacts x | artefacts y |", "|---|---|---|---|---|---|---|---|"]
    esc = lambda s: str(s).replace("|", "/")  # noqa: E731
    for c in r["comparisons"]:
        name = c["id"] + (f" [{c['aspect']}]" if c["aspect"] else "")
        miss = f" (missing {c['missing_votes']} votes)" if c["missing_votes"] else ""
        reasons = "; ".join(f"{x['vote']}: {x['reason']}" for x in c["reasons"] if x["reason"])
        L.append(f"| {esc(name)} | {c['votes']['x']} | {c['votes']['y']} | {c['votes']['tie']} | "
                 f"{c['verdict']}{miss} | {esc(reasons)} | {esc('; '.join(c['artefacts']['x']))} | "
                 f"{esc('; '.join(c['artefacts']['y']))} |")
    if r["rejected"]:
        L += ["", "## Rejected answers", ""] + [f"- {x['file']} {x.get('task') or ''}: {x['reason']}" for x in r["rejected"]]
    return "\n".join(L) + "\n"
