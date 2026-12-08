"""Scoring, the summary table, the review page and the human grades of the bake-off.

What: ``score_answer`` gives one answer a score in [0, 1] against an item's truth entry (None when the item has no label):

- enums and strings: exact (text compared without case, accents and spacing); ``truth_not``: the answer is not one of the
  forbidden values;
- Q2 storey: the fields the truth holds (name, elevation within 1 cm, repeat number);
- Q4 stacking: the share of the named anchors that exist in the drawing (grid labels and room names are texts of the two
  regions, a stair or a lift shaft is a stair or a lift of both storeys in the stored reading), 0 when none is named,
  averaged with the placement when the truth holds one;
- Q7 stair: kind exact, the side and the storeys by name where the truth holds them;
- Q9 rooms: the count within 1, the names by set overlap (Jaccard).

``summary`` tables per arm and kind: items answered, labelled items and their mean score, the human grades (right 1,
partial 0.5, wrong 0), seconds per item, tokens; and the same by source. An answer that is missing or invalid on a
labelled item scores 0 (the arm gave nothing usable); an arm is compared on the items it was asked.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Optional

from wenart.read_bakeoff import arms as AR
from wenart.read_bakeoff import schemas as S

TRUTH, GRADES = "truth.json", "grades.json"
VERDICTS = {"right": 1.0, "partial": 0.5, "wrong": 0.0}


def norm(text) -> str:
    t = unicodedata.normalize("NFKD", str(text or "")).replace("ı", "i").replace("İ", "I")
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join(t.casefold().split())


def jaccard(a, b) -> float:
    sa, sb = {norm(x) for x in a if norm(x)}, {norm(x) for x in b if norm(x)}
    if not sa and not sb:
        return 1.0
    return len(sa & sb) / len(sa | sb)


def field_score(kind: str, name: str, truth_value, answer_value) -> float:
    if name == "elevation_m":
        if truth_value is None or answer_value is None:
            return 1.0 if truth_value is None and answer_value is None else 0.0
        return 1.0 if abs(float(truth_value) - float(answer_value)) <= 0.011 else 0.0
    if name == "room_count":
        return 1.0 if abs(int(truth_value) - int(answer_value)) <= 1 else 0.0
    if name in ("room_names", "connects"):
        return jaccard(truth_value or [], answer_value or [])
    if isinstance(truth_value, str):
        return 1.0 if norm(truth_value) == norm(answer_value) else 0.0
    return 1.0 if truth_value == answer_value else 0.0


def anchor_share(answer: dict, check: dict) -> float:
    """Q4: the share of the named anchors that exist in the two plans (0 when none is named)."""
    anchors = answer.get("shared_anchors") or []
    if not anchors:
        return 0.0
    texts = [norm(t) for t in check.get("texts") or []]
    rooms = [norm(t) for t in check.get("room_labels") or []]
    ok = 0
    for a in anchors:
        kind, name = a.get("kind"), norm(a.get("name"))
        if kind == "stair":
            ok += 1 if check.get("stair") else 0
        elif kind == "lift_shaft":
            ok += 1 if check.get("lift") else 0
        elif name:
            pool = texts + rooms
            hit = name in pool or (len(name) >= 3 and any(name in t for t in pool if len(t) <= 40))
            ok += 1 if hit else 0
    return ok / len(anchors)


def score_answer(item: dict, entry: Optional[dict], answer: Optional[dict]) -> Optional[float]:
    """Score of ``answer`` on ``item`` against its truth entry; None when the item is not labelled."""
    if not entry:
        return None
    truth, not_in, check = entry.get("truth") or {}, entry.get("truth_not") or {}, entry.get("anchor_check")
    if not truth and not not_in and not check:
        return None
    if answer is None:
        return 0.0
    parts: list = []
    for name, tv in truth.items():
        parts.append(field_score(item["kind"], name, tv, answer.get(name)))
    for name, bad in not_in.items():
        parts.append(0.0 if answer.get(name) in bad else 1.0)
    if check is not None and item["kind"] == S.Q4:
        parts.append(anchor_share(answer, check))
    return sum(parts) / len(parts) if parts else None


# ----------------------------------------------------------------------------------------------------------- tables
def load_grades(out: Path) -> dict:
    p = Path(out) / GRADES
    return AR.read_json(p) if p.exists() else {}


def load_truth(out: Path) -> dict:
    p = Path(out) / TRUTH
    return AR.read_json(p) if p.exists() else {}


def has_label(entry: Optional[dict]) -> bool:
    """A truth entry with a field or a forbidden value (the Q4 anchor check alone is no label of the placement)."""
    return bool(entry and (entry.get("truth") or entry.get("truth_not")))


def mean(values: list) -> Optional[float]:
    return sum(values) / len(values) if values else None


def collect(out: Path) -> dict:
    """Per arm, the rows ``{item, kind, source, score, grade, seconds, prompt, completion, answered, error}``."""
    out = Path(out)
    items = {i["id"]: i for i in AR.load_items(out)}
    truth, grades = load_truth(out), load_grades(out)
    rows: dict = {}
    for arm in AR.arms_present(out):
        data = AR.load_arm(out, arm)
        lst = []
        for iid, rec in sorted(data["answers"].items()):
            it = items.get(iid)
            if it is None:
                continue
            ans = rec.get("answer")
            g = (grades.get(iid) or {}).get(arm)
            lst.append({"item": iid, "kind": it["kind"], "source": it["source"], "answered": ans is not None,
                        "score": score_answer(it, truth.get(iid), ans), "grade": VERDICTS.get(g),
                        "seconds": rec.get("seconds"), "prompt": rec.get("prompt_tokens"),
                        "completion": rec.get("completion_tokens"), "error": bool(rec.get("errors"))})
        rows[arm] = lst
    return rows


def pct(v: Optional[float]) -> str:
    return "-" if v is None else f"{100 * v:.0f}%"


def num(v: Optional[float], nd: int = 1) -> str:
    return "-" if v is None else f"{v:.{nd}f}"


def table_for(rows: dict, group_of, groups: list, title: str) -> list:
    lines = [f"### {title}", "", "| arm | group | asked | labelled | accuracy | graded | graded acc | s/item | tokens in | tokens out |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for arm, lst in rows.items():
        for g in groups:
            sub = [r for r in lst if group_of(r) == g]
            if not sub:
                continue
            lab = [r["score"] for r in sub if r["score"] is not None]
            gr = [r["grade"] for r in sub if r["grade"] is not None]
            secs = [r["seconds"] for r in sub if r["seconds"] is not None]
            pin = [r["prompt"] for r in sub if r["prompt"] is not None]
            pout = [r["completion"] for r in sub if r["completion"] is not None]
            lines.append(f"| {arm} | {g} | {len(sub)} | {len(lab)} | {pct(mean(lab))} | {len(gr)} | {pct(mean(gr))} | "
                         f"{num(mean(secs), 2)} | {sum(pin) if pin else '-'} | {sum(pout) if pout else '-'} |")
    return lines


def summary(out: Path) -> dict:
    """Print and store ``summary.md`` and ``summary.json`` (per arm and question kind, then per source)."""
    out = Path(out)
    rows = collect(out)
    items = AR.load_items(out)
    kinds = [k for k in S.KINDS if any(i["kind"] == k for i in items)]
    sources = sorted({i["source"] for i in items})
    lines = ["# Reading bake-off: summary", "",
             f"{len(items)} items, arms: {', '.join(rows) or 'none yet'}. Accuracy is the mean score on the labelled items "
             "(a missing or invalid answer scores 0); graded = the human grades of `grade` (right 1, partial 0.5, wrong 0). "
             "Synthetic and loop items are drawn from places the reader gets wrong or that the loop contests, so the rules "
             "arm is not scored on a fair sample there; read the per-source table. No cost is shown: there is no paid API "
             "arm (the pod arm's time is the seconds column).", ""]
    lines += table_for(rows, lambda r: r["kind"], kinds, "By question kind")
    lines += [""] + table_for(rows, lambda r: r["source"], sources, "By source")
    lines += [""] + table_for(rows, lambda r: "all", ["all"], "All items")
    text = "\n".join(lines) + "\n"
    (out / "summary.md").write_text(text, encoding="utf-8")
    data = {arm: lst for arm, lst in rows.items()}
    AR.write_json(out / "summary.json", data)
    print(text)
    return data


# ------------------------------------------------------------------------------------------------------------- grade
def grade(out: Path, item: str, arm: str, verdict: str) -> dict:
    out = Path(out)
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {', '.join(VERDICTS)}")
    ids = {i["id"] for i in AR.load_items(out)}
    if item not in ids:
        raise KeyError(f"no item {item}")
    if arm not in AR.arms_present(out):
        raise KeyError(f"no arm {arm} in {out} (arms: {', '.join(AR.arms_present(out))})")
    grades = load_grades(out)
    grades.setdefault(item, {})[arm] = verdict
    AR.write_json(out / GRADES, grades)
    return grades


# ------------------------------------------------------------------------------------------------------------ review
def short_answer(ans: Optional[dict]) -> str:
    if ans is None:
        return "(no answer)"
    body = {k: v for k, v in ans.items() if k != "reason"}
    reason = ans.get("reason")
    s = json.dumps(body, ensure_ascii=False)
    return s + (f" - {reason}" if reason else "")


def review(out: Path, everything: bool = False) -> Path:
    """``review.md``: the unlabelled items (all with ``everything``) by question kind, the images inline and every arm's
    answer side by side, for a person to grade with ``grade``."""
    out = Path(out)
    items = AR.load_items(out)
    truth = load_truth(out)
    grades = load_grades(out)
    arms = AR.arms_present(out)
    data = {a: AR.load_arm(out, a)["answers"] for a in arms}
    lines = ["# Reading bake-off: review page", "",
             "Grade with `python -m wenart.read_bakeoff grade --out <folder> --item ID --arm ARM --verdict right|wrong|partial`.",
             ""]
    for kind in S.KINDS:
        sel = [i for i in items if i["kind"] == kind and (everything or not has_label(truth.get(i["id"])))]
        if not sel:
            continue
        lines += [f"## {S.KIND_NUMBER[kind]} {kind} ({len(sel)} items)", ""]
        for it in sel:
            lines += [f"### {it['id']}", ""]
            for lab, img in zip(it["labels"], it["images"]):
                lines += [f"{lab}", "", f"![{it['id']}]({img})", ""]
            ctx = it["prompt"].split("\n\n")[1] if it["prompt"].count("\n\n") >= 2 else ""
            if ctx:
                lines += [f"_{ctx}_", ""]
            lines += ["| arm | answer | grade |", "|---|---|---|"]
            for a in arms:
                rec = data[a].get(it["id"])
                if rec is None:
                    continue
                g = (grades.get(it["id"]) or {}).get(a, "")
                lines.append(f"| {a} | {short_answer(rec.get('answer')).replace('|', '/')} | {g} |")
            lines.append("")
    path = out / "review.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
