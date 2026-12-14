"""What the drawings' texts say about the roof where no roof plan was split out (round S8, review 1: B1a, M5, S9a).

What: ``build(regions, docs)`` -> ``{"regions": [{"region_id", "cls", "words": {class: [texts]}}], "pitch_pct", "pitch_text",
"pitch_evidence", "roof_plan_words", "blocks": dwg_blocks.roof_read result or None}`` (pure apart from reading a DXF's block
definitions). Every region's texts are read for the roof words of ``titles.roof_words`` (a roof-plan title, a ridge mark, a roof
slope text, a lift or stair housing, a parapet, a vault word) whatever the region's class says: a roof plan drawn inside
another region (a section's) or titled like an attic floor is still a roof drawing. The pitch is the first roof slope text
(``titles.slope_reading``) in a region that also holds a roof-plan or ridge word, else the first anywhere.

Why: a roof plan (a Turkish 'ÇATI KAT PLANI') that prints a ridge mark ('MAHYA +26.56') and a slope text ('ÇATI EĞİMİ %35') may be
read as a site plan: the default roof then used the convention's 30 % and its reason said nothing was drawn; a roof plan that sits
unsplit in the section's region made the decision say 'no roof plan'. (The test cases were two real projects.)

How: no word list of its own (``titles.ROOF_WORDS``); the building carries the record as ``roof_hint`` (read by
``blender.complete.roofs.default_roof``, the vault decision and the self-check); it never draws or moves geometry.
"""
from __future__ import annotations

import math
from typing import Optional

from wenart.sheets import titles as T

KEEP_TEXTS = 4                      # texts per word class kept in the record

# A copy of the ``roof:`` block's key of defaults.yaml (a test pins it).
HINT_BUILTIN = {
    "roof_words_language_min": 2,     # a language is the drawing's when this many of its room words (blender.site.LANGUAGE_WORDS) are in its texts (the roof words are read in it)
    "roof_slope_join_heights": 6.0,   # a slope word and the number text next to it are one slope text when their boxes lie within this many text heights
}

# The steps of the roof decision, in order (round S8 pass 2, S6): ``roof.decision.order``; ``chosen`` names the one that decided.
DECISION_ORDER = ["brief", "roof_plan", "section", "elevation", "roof_words", "block_definitions", "terrace_plan",
                  "parapet_evidence", "storey_limit", "region_default"]


def params() -> dict:
    """``HINT_BUILTIN`` over the ``roof:`` block of ``defaults.yaml`` where PyYAML and the file are there."""
    out = dict(HINT_BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        block = (yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("roof") or {}
        out.update({k: type(HINT_BUILTIN[k])(v) for k, v in block.items() if k in HINT_BUILTIN})
    except (ImportError, OSError, ValueError, TypeError):
        pass
    return out


def _gap_heights(a, b) -> float:
    """The gap between the boxes of two texts, in text heights (pure)."""
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = a.box, b.box
    dx = max(bx0 - ax1, ax0 - bx1, 0.0)
    dy = max(by0 - ay1, ay0 - by1, 0.0)
    h = max(float(a.height or 0.0), float(b.height or 0.0), 1e-9)
    return math.hypot(dx, dy) / h


def joined_slope(texts, max_heights: float) -> Optional[dict]:
    """The slope two neighbouring texts give together (pure): a text with a slope word and no number ('EĞİMİ') and the number text
    next to it ('%%% 35' for '% 35') within ``max_heights`` text heights; the nearest pair that reads, as
    ``{"pct", "text", "id", "ids"}``, else None."""
    words = [t for t in texts if T.has_slope_word(t.text) and T.slope_reading(t.text) is None]
    numbers = [t for t in texts if T.is_slope_number(t.text)]
    best = None
    for w in words:
        for n in numbers:
            gap = _gap_heights(w, n)
            if gap > max_heights:
                continue
            first, second = (w, n) if w.point[0] <= n.point[0] + 1e-9 else (n, w)
            both = f"{w.text} {n.text}"
            rd = T.slope_reading(both) or T.slope_reading(f"{first.text} {second.text}")
            if rd is not None and (best is None or gap < best[0]):
                best = (gap, rd, w, n, both)
    if best is None:
        return None
    _gap, rd, w, n, both = best
    return {"pct": rd["pct"], "text": " ".join(T.unescape_dxf(both).split())[:60], "id": f"{w.id}+{n.id}", "ids": [w.id, n.id]}


def build(regions: list, docs: Optional[list] = None) -> dict:
    out_regions, pitch = [], None
    # the roof words are read in the drawing's own language (pass 3, S2): the German ridge word FIRST is no word of an English drawing
    languages = T.drawing_languages([t.text for r in regions or [] for t in getattr(r, "texts", None) or []], int(params()["roof_words_language_min"]))
    for r in regions or []:
        words: dict = {}
        slope = None
        for t in getattr(r, "texts", None) or []:
            for w in T.roof_words(t.text, languages):
                bucket = words.setdefault(w["class"], [])
                if len(bucket) < KEEP_TEXTS and " ".join(t.text.split())[:60] not in bucket:
                    bucket.append(" ".join(t.text.split())[:60])
                if w["class"] == "roof_slope" and slope is None:
                    rd = T.slope_reading(t.text)
                    if rd is not None:
                        slope = {"pct": rd["pct"], "text": " ".join(t.text.split())[:60], "id": t.id, "region_id": r.id}
        if not words:
            continue
        if slope is None and {"roof_plan_title", "ridge_mark"} & set(words):
            # a roof plan prints its slope as two texts ('EĞİMİ' and '%%% 35'): the pair is the slope text of this region
            jn = joined_slope(getattr(r, "texts", None) or [], params()["roof_slope_join_heights"])
            if jn is not None:
                slope = {"pct": jn["pct"], "text": jn["text"], "id": jn["id"], "region_id": r.id, "joined": jn["ids"]}
                words.setdefault("roof_slope", []).append(jn["text"])
        rec = {"region_id": r.id, "cls": getattr(r, "cls", None), "words": words}
        if slope is not None:
            rec["slope"] = slope
        out_regions.append(rec)
    with_roof_word = [x for x in out_regions if x.get("slope") and ({"roof_plan_title", "ridge_mark"} & set(x["words"]))]
    pick = (with_roof_word or [x for x in out_regions if x.get("slope")] or [None])[0]
    if pick is not None:
        pitch = pick["slope"]
    blocks = None
    for d in docs or []:
        if getattr(d, "format", None) not in ("dwg", "dxf"):
            continue
        try:
            from wenart.sheets import dwg_blocks as DB

            blocks = DB.roof_read(d.path)
        except Exception:  # noqa: BLE001 - a damaged file gives no hint
            blocks = None
        if blocks is not None:
            break
    return {"regions": out_regions,
            "pitch_pct": pitch["pct"] if pitch else None, "pitch_text": pitch["text"] if pitch else None,
            "pitch_evidence": ({"region_id": pitch["region_id"], "entity": pitch["id"], "text": pitch["text"]} if pitch else None),
            "roof_plan_words": [x["region_id"] for x in out_regions if "roof_plan_title" in x["words"] or "ridge_mark" in x["words"]],
            "blocks": blocks}
