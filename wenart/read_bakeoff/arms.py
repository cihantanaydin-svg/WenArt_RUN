"""The arms of the bake-off: ``rules`` (the stored reading), ``pod`` (an open-weight model on a vLLM server) and
``session`` (answers a person or a session reads off the packet's images and imports).

What: every arm writes ``<out>/<arm>.json``::

    {"arm": "pod-qwen", "model": "...", "revision": "...", "wall_s": 123.4,
     "answers": {item_id: {"answer": {...} | null, "errors": [...], "seconds": 1.2, "prompt_tokens": 3100,
                           "completion_tokens": 90, "abstained": false}}}

``summary``, ``review`` and ``grade`` read these files and nothing else, so a new arm is a new file. An answer is
always checked against the item's strict schema before it is stored; an invalid answer is stored as an error and scores
zero in the summary (the arm answered nothing usable), except in the session import where an invalid answer is reported
and skipped.

The pod arm uses ``wenart.agent.model.AgentModel.structured`` (temperature 0, a JSON-schema answer, validated again in our
code, one retry) against the vLLM servers of ``wenart/vision_check/check.yaml`` (``qwen``, ``glm``, ``agent``). No closed
model and no web API is used anywhere: the arms are the rules, open models on the pod, and a session that reads the packet.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Iterable, Optional

from wenart.read_bakeoff import schemas as S

ITEMS, READING = "items.json", "reading.json"
PACKET, IDMAP = "packet.md", "idmap.json"
SESSION_PREFIX = "session_"


def is_session_arm(name: str) -> bool:
    """``session`` or ``session_<who>`` (letters, digits, hyphen, underscore): one arm file per answering model."""
    import re
    return name == "session" or bool(re.fullmatch(r"session_[A-Za-z0-9][A-Za-z0-9_-]*", str(name)))


def session_arm(name: str) -> str:
    """argparse type: the name of a session arm."""
    if not is_session_arm(name):
        import argparse
        raise argparse.ArgumentTypeError(f"{name!r} is not a session arm: use 'session' or 'session_<name>'")
    return name
POD_MAX_TOKENS = 1500
POD_IMAGE_SIDE = 1568


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    return path


def load_items(out: Path, kinds: Optional[Iterable[str]] = None, limit: Optional[int] = None) -> list:
    items = read_json(Path(out) / ITEMS)["items"]
    if kinds:
        keep = set(kinds)
        items = [i for i in items if i["kind"] in keep or i["number"] in keep]
    return items[:limit] if limit else items


def arm_path(out: Path, arm: str) -> Path:
    return Path(out) / f"{arm}.json"


def load_arm(out: Path, arm: str) -> dict:
    p = arm_path(out, arm)
    return read_json(p) if p.exists() else {"arm": arm, "model": None, "revision": None, "wall_s": 0.0, "answers": {}}


def arms_present(out: Path) -> list:
    """The arm files of a folder, rules first, then the others by name."""
    names = []
    for p in sorted(Path(out).glob("*.json")):
        if p.name in (ITEMS, READING, IDMAP, "truth.json", "grades.json"):
            continue
        try:
            d = read_json(p)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get("arm") == p.stem and isinstance(d.get("answers"), dict):
            names.append(p.stem)
    return sorted(names, key=lambda n: (n != "rules", n))


def record(answer, errors: list, *, seconds: Optional[float] = None, prompt_tokens=None, completion_tokens=None,
           abstained: bool = False) -> dict:
    return {"answer": answer, "errors": list(errors), "seconds": seconds, "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens, "abstained": abstained}


# ------------------------------------------------------------------------------------------------------------ rules
def run_rules(out: Path, kinds=None, limit=None) -> dict:
    """The rules arm: what the stored reading answers for every item (``reading.json``, written by ``build``)."""
    out = Path(out)
    items = load_items(out, kinds, limit)
    reading = read_json(out / READING)
    answers: dict = {}
    for it in items:
        r = reading.get(it["id"]) or {"answer": dict(S.EMPTY_ANSWERS[it["kind"]]), "abstained": True}
        errs = S.validate(it["kind"], r["answer"])
        answers[it["id"]] = record(r["answer"] if not errs else None, errs, seconds=0.0, abstained=bool(r.get("abstained")))
    data = {"arm": "rules", "model": "the stored reading (rule reader)", "revision": None, "wall_s": 0.0, "answers": answers}
    write_json(arm_path(out, "rules"), data)
    return data


# ---------------------------------------------------------------------------------------------------------------- pod
def messages_of(item: dict, out: Path, model_module) -> list:
    """The chat message of one item: each image after its caption, then the question text."""
    images = [Path(out) / p for p in item["images"]]
    return [model_module.user_message(item["prompt"], images, labels=item["labels"], max_side=POD_IMAGE_SIDE)]


def ask_items(model, items: list, out: Path, *, arm: str, save: Callable[[dict], None], workers: int = 1,
              redo: bool = False, existing: Optional[dict] = None, deadline: Optional[float] = None) -> dict:
    """Ask every item of ``items`` of ``model`` (an ``AgentModel``); the answers by item id. Skips the items already
    answered in ``existing`` unless ``redo``; calls ``save(answers)`` after every answer (a cut pod keeps what it has)."""
    from wenart.agent import model as AM

    answers = dict(existing or {})
    lock = threading.Lock()
    todo = [i for i in items if redo or i["id"] not in answers or answers[i["id"]].get("answer") is None]

    def one(item):
        if deadline is not None and time.time() > deadline:
            return item["id"], None
        t0 = time.monotonic()
        try:
            reply = model.structured(messages_of(item, out, AM), item["schema"], call_id=item["id"], name=item["kind"],
                                     kind="task", max_tokens=POD_MAX_TOKENS)
            rec = record(reply.data, reply.errors, seconds=reply.seconds or round(time.monotonic() - t0, 3),
                         prompt_tokens=(reply.usage or {}).get("prompt_tokens"),
                         completion_tokens=(reply.usage or {}).get("completion_tokens"))
        except Exception as exc:                                   # a failed call is an error record, never an abort
            rec = record(None, [f"{type(exc).__name__}: {exc}"[:300]], seconds=round(time.monotonic() - t0, 3))
        return item["id"], rec

    def handle(res):
        iid, rec = res
        if rec is None:
            return
        with lock:
            answers[iid] = rec
            save(answers)

    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for res in pool.map(one, todo):
                handle(res)
    else:
        for it in todo:
            handle(one(it))
    return answers


def run_pod(out: Path, key: str, *, server: Optional[str] = None, serve: bool = False, kinds=None, limit=None,
            redo: bool = False, deadline: Optional[float] = None, server_flags: str = "", job_dir: Optional[Path] = None,
            logs_dir: Optional[Path] = None, model=None, log=print) -> dict:
    """The pod arm for ``check.yaml models.<key>``: at ``server`` (a vLLM server someone started) or, with ``serve``,
    on a server this process starts with ``wenart.run.servers``; ``model`` injects a client (the tests)."""
    from wenart.agent import model as AM

    out = Path(out)
    items = load_items(out, kinds, limit)
    name = f"pod-{key}"
    data = load_arm(out, name)
    t0 = time.monotonic()

    def save(answers: dict) -> None:
        data["answers"] = answers
        data["wall_s"] = round(float(data.get("wall_s") or 0.0) + 0.0, 1)
        write_json(arm_path(out, name), data)

    def go(client) -> None:
        data["model"], data["revision"] = client.model, client.revision
        answers = ask_items(client, items, out, arm=name, save=save, workers=getattr(client, "parallel", 1),
                            redo=redo, existing=data["answers"], deadline=deadline)
        data["answers"] = answers
        data["wall_s"] = round(time.monotonic() - t0, 1)
        write_json(arm_path(out, name), data)
        log(f"{name}: {sum(1 for a in answers.values() if a.get('answer') is not None)} of {len(items)} answered, "
            f"{data['wall_s']} s")

    if model is not None:
        go(model)
    elif serve:
        from wenart.run import servers as SV

        mem = _gpu_mem_mib()
        models = SV.check_models()
        seqs = SV.server_seqs(mem, SV.max_seqs_of(models, key))
        kw = {}
        if logs_dir is not None:
            kw["logs_dir"] = Path(logs_dir)
        if job_dir is not None:
            kw["job_dir"] = Path(job_dir)
        stats: list = []
        with SV.server(key, deadline, stats=stats, seqs=seqs, mem_mib=mem, extra_flags=server_flags, **kw) as url:
            data["server"] = dict(stats[-1] if stats else {}, url=url, gpu_mem_mib=mem)
            go(AM.from_check_yaml(url, key, timeout_s=900.0, parallel=seqs))
    elif server:
        go(AM.from_check_yaml(server, key, timeout_s=900.0, parallel=4))
    else:
        raise ValueError("the pod arm needs --server URL or --serve")
    return data


def _gpu_mem_mib() -> Optional[int]:
    import subprocess

    from wenart.run import servers as SV
    try:
        text = subprocess.run(SV.NVIDIA_SMI_QUERY, capture_output=True, text=True, timeout=20).stdout
        return SV.gpu_from_text(text)[1] or None
    except (OSError, subprocess.SubprocessError, AttributeError):
        return None


# ------------------------------------------------------------------------------------------------------------ session
PACKET_HEAD = """# Reading bake-off: the packet for the session arm

Answer every item below from its images alone (the files under `images/`; paths are relative to this folder).
Put the answers in one JSON file, an object from item id to answer object, each answer valid against the item's schema:

    {"p001": {"region_class": "floor_plan", "reason": "..."}, "p002": {...}}

Then `python -m wenart.read_bakeoff import --out <the bake-off folder> --arm session --answers answers.json`.
This folder holds nothing else: no labels, no answers of the reader, no evidence. Do not open the bake-off folder's
`items.json`, `truth.json` or `reading.json` before answering.
"""


def anonymous_ids(items: list) -> dict:
    """``{real id: p001, ...}``: numbered in the order of a hash of the real id, so that neither the number nor the order
    tells the source, the kind or the project of an item; the same items give the same numbers."""
    order = sorted((i["id"] for i in items), key=lambda x: hashlib.sha1(x.encode("utf-8")).hexdigest())
    return {iid: f"p{n + 1:03d}" for n, iid in enumerate(order)}


def export_packet(out: Path, to: Optional[Path] = None, kinds=None, limit=None) -> Path:
    """The blind packet of the session arm in its own folder ``to`` (default ``<out>/packet``): ``packet.md`` (every item
    with its question, its image paths and its strict answer schema) and the images copied under anonymous names
    (``images/p001-1.jpg``). The map from the anonymous ids to the real ones is ``<out>/idmap.json``, not in ``to``; items
    carry no label, no reader answer and no evidence. The packet and the id map do not depend on the arm: every session arm
    (``session``, ``session_<name>``) answers the same packet and imports through the same id map."""
    out = Path(out)
    to = Path(to) if to else out / "packet"
    items = load_items(out)
    ids = anonymous_ids(items)
    chosen = {i["id"] for i in load_items(out, kinds, limit)}
    if (to / "images").exists():
        shutil.rmtree(to / "images")
    (to / "images").mkdir(parents=True, exist_ok=True)
    write_json(out / IDMAP, {pid: iid for iid, pid in ids.items()})
    lines = [PACKET_HEAD]
    for it in sorted((i for i in items if i["id"] in chosen), key=lambda i: ids[i["id"]]):
        pid = ids[it["id"]]
        lines += ["", f"## {pid}  ({it['number']} {it['kind']})", "", it["prompt"], ""]
        for n, (lab, img) in enumerate(zip(it["labels"], it["images"]), 1):
            name = f"images/{pid}-{n}{Path(img).suffix}"
            shutil.copyfile(out / img, to / name)
            lines.append(f"- {lab} `{name}`")
        lines += ["", "Answer schema:", "", "```json", json.dumps(it["schema"], ensure_ascii=False), "```"]
    path = to / PACKET
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def import_answers(out: Path, arm: str, answers_path: Path) -> dict:
    """Load ``{item id: answer}`` into ``<out>/<arm>.json`` (an arm called ``session``): the ids are the packet's anonymous
    ids (``idmap.json``) or real ones; each answer is validated against its item's schema; an invalid one, and an id that
    is no item, is reported and skipped. Returns ``{"stored": n, "invalid": {id: [errors]}, "unknown": [ids]}``."""
    out = Path(out)
    if not is_session_arm(arm):
        raise ValueError(f"{arm!r} is not a session arm: use 'session' or 'session_<name>'")
    raw = read_json(answers_path)
    if isinstance(raw, dict) and isinstance(raw.get("answers"), dict) and "arm" in raw:
        raw = {k: (v.get("answer") if isinstance(v, dict) and "answer" in v else v) for k, v in raw["answers"].items()}
    idmap = read_json(out / IDMAP) if (out / IDMAP).exists() else {}
    items = {i["id"]: i for i in load_items(out)}
    data = load_arm(out, arm)
    data["model"] = data.get("model") or "session (read from the packet's images)"
    report: dict = {"stored": 0, "invalid": {}, "unknown": []}
    for key, ans in sorted(raw.items()):
        iid = idmap.get(key, key)
        item = items.get(iid)
        if item is None:
            report["unknown"].append(key)
            continue
        errs = S.validate(item["kind"], ans)
        if errs:
            report["invalid"][key] = errs
            continue
        data["answers"][iid] = record(ans, [], seconds=None)
        report["stored"] += 1
    write_json(arm_path(out, arm), data)
    return report
