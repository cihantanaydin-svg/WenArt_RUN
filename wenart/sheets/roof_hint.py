"""What the drawings' texts say about the roof where no roof plan was split out (round S8, review 1: B1a, M5, S9a).

What: ``build(regions, docs)`` -> ``{"regions": [{"region_id", "cls", "words": {class: [texts]}}], "pitch_pct", "pitch_text",
"pitch_evidence", "roof_plan_words", "blocks": dwg_blocks.roof_read result or None}`` (pure apart from reading a DXF's block
definitions). Every region's texts are read for the roof words of ``titles.roof_words`` (a roof-plan title, a ridge mark, a roof
slope text, a lift or stair housing, a parapet, a vault word) whatever the region's class says: a roof plan drawn inside
another region (a section's) or titled like an attic floor is still a roof drawing. The pitch is the first roof slope text
(``titles.slope_reading``) in a region that also holds a roof-plan or ridge word, else the first anywhere.

Why: real11's 'ÇATI KAT PLANI' (a roof plan) prints 'MAHYA +26.56' and 'ÇATI EĞİMİ %35' and was read as a site plan: the default
roof then used the convention's 30 % and its reason said nothing was drawn; real13's roof plan sits unsplit in the section's
region and its decision said 'no roof plan'.

How: no word list of its own (``titles.ROOF_WORDS``); the building carries the record as ``roof_hint`` (read by
``blender.complete.roofs.default_roof``, the vault decision and the self-check); it never draws or moves geometry.
"""
from __future__ import annotations

from typing import Optional

from wenart.sheets import titles as T

KEEP_TEXTS = 4                      # texts per word class kept in the record


def build(regions: list, docs: Optional[list] = None) -> dict:
    out_regions, pitch = [], None
    for r in regions or []:
        words: dict = {}
        slope = None
        for t in getattr(r, "texts", None) or []:
            for w in T.roof_words(t.text):
                bucket = words.setdefault(w["class"], [])
                if len(bucket) < KEEP_TEXTS and " ".join(t.text.split())[:60] not in bucket:
                    bucket.append(" ".join(t.text.split())[:60])
                if w["class"] == "roof_slope" and slope is None:
                    rd = T.slope_reading(t.text)
                    if rd is not None:
                        slope = {"pct": rd["pct"], "text": " ".join(t.text.split())[:60], "id": t.id, "region_id": r.id}
        if not words:
            continue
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
