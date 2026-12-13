"""Region classes (docs/milestone10.md §3.1 item 2): the title first, then geometry; AI only proposes.

What: ``by_title(region)`` (the region's own title through ``titles``), ``features(region, mpu)`` (what the
geometry shows) and ``by_geometry(region, features, frames)``; ``use_of(region)`` says what the pipeline does with
a region (``read`` a plan, ``heights`` from a section, ``exterior`` evidence, ``ignored``).

Why: trust order: the title text decides; geometry decides untitled regions; AI never makes a plan.

How (geometry rules, first that holds):
- ``title_block``: a lone rectangle with texts (a title box: real02's ``PLANLAR``), or a region at the frame edge
  with >= 4 short texts and no room names;
- ``floor_plan`` (real06, 24 Oct 2026: untitled plans whose full-width outer walls look like slab bands): >= 2 room
  names, >= 2 door swings and a wall structure;
- ``section``: >= 2 slab bands across the building width and a roof line or a level mark (``heights.read_section``);
- ``elevation``: no slab bands, a ground line and >= 3 window-like rectangles in rows;
- ``site_plan``: a north arrow or street words with a closed outline inside a larger one;
- ``floor_plan``: >= 2 room names and a wall structure (M7's cheap wall test, or >= 4 wall face pairs
  0.05-0.6 m apart);
- ``roof_plan``: no room names, an enclosing outline or >= 2 slope texts (``EĞİM %33``), and >= 2 hip lines;
- otherwise no class (``other``, ``class_method none``, unverified).

After the rules, ``outside_views`` (real06): a section by slab bands with no room name, on a document where other
sections by slab bands show their rooms, is an elevation (its slab bands are siding or floor lines seen from
outside; its windows drawn as lines give no window rows).
"""
from __future__ import annotations

import dataclasses
import math
import re
from typing import Optional

from wenart import building as B
from wenart.ingest.generic import labels as GL
from wenart.ingest.generic import layer_names as LN
from wenart.ingest.generic.model import TextRun
from wenart.sheets import heights as H
from wenart.sheets import titles as T
from wenart.sheets import units_check as UC
from wenart.sheets.model import Region

PLAN_CLASSES = ("floor_plan", "alternative_floor_plan", "furniture_plan")
TITLE_CONFIDENCE = 0.99
LEVEL_ONLY_CONFIDENCE = 0.7
GEOMETRY_CONFIDENCE = {"title_block": 0.9, "section": 0.85, "elevation": 0.7, "site_plan": 0.7, "floor_plan": 0.7,
                       "roof_plan": 0.6}
# 27 Nov 2026 (audit fix round 4, R07 a): one shared slope pattern, the number before or after the word
SLOPE_TEXT = T.SLOPE_PCT_RE
STREET_WORDS = re.compile(r"\b(SOKAK|SOK|CADDE|CAD|BULVAR|YOL|PARSEL|ADA|STREET|ROAD|AVENUE|STRASSE|RUE|AVENUE)\b")
# 11 Oct 2026 (real04): words only a site plan carries: the plot line, the building setback line, the site plan's
# own name; with them one area label (GÜNEŞLENME ALANI, a pool) does not make the region a floor plan.
SITE_WORDS = re.compile(r"\bPARSEL SINIRI\b|\bYAPI YAKLASMA\b|\bVAZIYET\b|\bIMAR HATTI\b|\bPLOT BOUNDARY\b"
                        r"|\bPROPERTY LINE\b|\bSETBACK\b|\bGRUNDSTUECKSGRENZE\b|\bBAUGRENZE\b")
WINDOW_M = ((0.4, 3.0), (0.4, 2.6))
EDGE_GAPS = 2.0
IGNORED_REASON = {"title_block": "title block", "legend": "legend", "detail": "detail drawing", "3d_view": "3D view",
                  "other": "no class", "schedule": "schedule of areas (a table: never a level, never the registration reference)"}


def text_runs(region: Region) -> list[TextRun]:
    return [TextRun(id=t.id, text=t.text, box=t.box, height=t.height, rotation_deg=t.rotation_deg,
                    evidence=[dict(t.evidence)] if t.evidence else []) for t in region.texts]


def by_title(region: Region) -> bool:
    """Class from the region's own title (``title`` keywords); True when a title decided. A keyword text inside a
    region at label size counts only for a drawing (not for a lone box or a text block)."""
    t = T.pick_title(region.texts, region.geometry_box, fallback=region.kind == "drawing")
    if t is None:
        return False
    hit = T.class_of(t.text)
    level = T.level_of(t.text)
    language = hit[2] if hit else (level.language if level else None)
    words = hit[1] if hit else ([level.word] if level else [])
    alt = T.alternative_of(t.text)
    if alt and alt[1] == "bracket":
        words = words + [f"({alt[0]})"]
    region.title = {"text": t.text, "entity": t.id, "box": [round(v, 3) for v in t.box], "language": language,
                    "keywords": words}
    region.title_txt = t
    ev = {"file": region.file, "page": region.sheet.page, "layer": t.layer, "entity": t.id}
    ev.update({k: v for k, v in t.evidence.items() if k not in ("text", "confidence")})
    ev.update({"method": ev.get("method") or "vector", "confidence": 1.0, "rule": "title_keyword", "text": t.text})
    region.evidence.append(ev)
    if hit:
        region.cls, region.class_confidence = hit[0], TITLE_CONFIDENCE
    else:
        region.cls, region.class_confidence = "floor_plan", LEVEL_ONLY_CONFIDENCE     # a level word alone
    region.class_method, region.status = "title", "verified"
    return True


def _wall_test(region: Region) -> Optional[str]:
    from wenart.ingest.classify import wall_structure

    page = region.sheet.generic_page
    if page is None:
        return None
    b = region.geometry_box
    sub = dataclasses.replace(page, strokes=region.strokes(), texts=[], dimensions=[],
                              size=(b[2] - b[0], b[3] - b[1]))
    try:
        return wall_structure(sub)
    except Exception:  # noqa: BLE001 - a failed cheap test is no wall evidence
        return None


def features(region: Region, mpu: Optional[float]) -> dict:
    """Geometry evidence of a region (``features`` of ``sheets.json``)."""
    f: dict = {"entities": len(region.ents), "texts": len(region.texts)}
    if region.kind == "box":
        f["title_box"] = True
        if region.texts and region.title is None:
            t = max(region.texts, key=lambda t: (t.height, -t.point[1]))
            region.title = {"text": t.text, "entity": t.id, "box": [round(v, 3) for v in t.box],
                            "language": T.language_of(t.text), "keywords": []}
            region.title_txt = t
        return f
    if region.kind == "text":
        f["texts_only"] = True
        return f
    runs = text_runs(region)
    f["room_labels"] = len(GL.room_name_runs(runs))
    if f["room_labels"] >= 2:
        f["wall_test"] = _wall_test(region)
        f["door_swings"] = len(UC.door_arcs(region.strokes()))
    f["area_labels"] = len(UC.area_label_texts(region.texts))
    sec = H.read_section(region, mpu)
    if region.cls not in PLAN_CLASSES or region.class_method != "title":
        f.update(sec.features())                         # section evidence (not reported for titled plans)
    region._section = sec                                # reused by the heights
    b = region.geometry_box
    diag = ((b[2] - b[0]) ** 2 + (b[3] - b[1]) ** 2) ** 0.5
    pairs = UC.face_pair_distances(region.strokes(), diag)
    if mpu:
        f["wall_pairs"] = sum(1 for d in pairs if 0.05 <= d * mpu <= 0.6)
    f["closed_rectangles"] = sum(1 for e in region.ents if e.rect is not None)
    # Round R26-B (7 Dec 2026, rule ``sheet_frame``): a frame drawn as free strokes round the whole drawing is recorded here
    # (never a wall, never a room boundary: ``generic.core.extract`` drops it); the region's box may use it
    from wenart.ingest.generic import frame as GF
    frame = GF.frame_strokes(region.strokes())
    if frame:
        f["frame_layer"] = frame[0]["layer"]
        f["frame_box"] = frame[0]["box"]
        if mpu:
            f["frame_size_m"] = [round((frame[0]["box"][2] - frame[0]["box"][0]) * mpu, 3),
                                 round((frame[0]["box"][3] - frame[0]["box"][1]) * mpu, 3)]
    if region.cls not in PLAN_CLASSES or region.class_method != "title":
        f["window_rows"] = _window_rows(region, mpu)
    big = largest_polyline(region, mpu)
    if big is not None:
        f["largest_polyline"] = big
    words = " ".join(T.fold(t.text) for t in region.texts)
    f["site_words"] = bool(SITE_WORDS.search(words))
    plan_shown = f["room_labels"] >= 2 and f.get("door_swings", 0) >= 2 and not f["site_words"]
    street, excluded = street_word_texts(region, plan_shown)
    f["street_words"] = bool(STREET_WORDS.search(" ".join(T.fold(t.text) for t in street)))
    if excluded:
        f["street_words_excluded"] = excluded             # 6 Dec 2026 (R26-A): logged, never silent
    f["north_arrow"] = any(T.fold(t.text) in ("N", "K", "KUZEY", "NORTH", "NORD") for t in region.texts)
    f["stairs"] = len(stairs_of(region))
    f["columns"] = len(columns_of(region, mpu))
    if not f["room_labels"] and region.class_method != "title":
        from wenart.sheets import register as RG
        f["roof_outline"] = bool(RG.enclosing_outlines(region, mpu))
        f["slope_texts"] = sum(1 for t in region.texts if T.slope_pct(t.text) is not None)
        f["hip_lines"] = hip_line_count(region)
    return f


SHEET_TEXT_REGIONS = 3        # a text that this many regions of one sheet carry is sheet text (an address, a street)


def _sheet_key(region: Region) -> tuple:
    return (region.file, region.sheet.id)


def mark_sheet_texts(regions: list[Region]) -> None:
    """6 Dec 2026 (round R26-A, real26: the street 'ÇIKMAZ SOKAK' is written on six plans of one sheet at their
    entrance): counts, per sheet, in how many regions each text stands (``sheet._text_regions``: ``{folded text: number
    of regions}``); ``street_word_texts`` leaves out the texts that ``SHEET_TEXT_REGIONS`` regions or more carry (call it
    once per document after the split)."""
    from collections import Counter

    per: dict[tuple, Counter] = {}
    sheets = {}
    for r in regions:
        if r.kind != "drawing":
            continue
        sheets[_sheet_key(r)] = r.sheet
        per.setdefault(_sheet_key(r), Counter()).update({T.fold(t.text) for t in r.texts})
    for key, sheet in sheets.items():
        sheet._text_regions = dict(per[key])


def street_text_place(region: Region, text, plan_features: bool = True) -> str:
    """Where one text stands for the street rule (pure; review pass 3 of L3, S1: the one verdict that the reader and the
    completion share): ``"outside_outline"`` (outside the drawing's own outline, ``geometry_box``: its frame, a caption
    beside it, a legend), ``"sheet_text"`` (a text that ``SHEET_TEXT_REGIONS`` regions of the sheet carry, only for a
    region that shows plan features) or ``"keep"``."""
    shared = (getattr(getattr(region, "sheet", None), "_text_regions", None) or {}) if plan_features else {}
    b = getattr(region, "geometry_box", None)
    px, py = text.point
    if b is not None and not (b[0] <= px <= b[2] and b[1] <= py <= b[3]):
        return "outside_outline"
    if shared.get(T.fold(text.text), 0) >= SHEET_TEXT_REGIONS:
        return "sheet_text"
    return "keep"

# 13 Dec 2026 (looks round L3, decision of the coordinator after review pass 3): the street names of real19 stand beside the plan of
# each of three storeys (a plan that repeats its site context), so "the same text in SHEET_TEXT_REGIONS regions" alone cannot mean
# sheet text. A text of that count is sheet text when it stands at the same place in the SHEET frame in those regions (a title
# block, a legend, an address stamp: the same sheet point, the regions overlap or share the stamp); it is a repeated site
# annotation when it stands at the same place in the BUILDING frame (each region's own transform: a mirrored plan too) while its
# sheet points differ. ``spread_m``: how far apart the building-frame points of one text may lie (a label typed again a little
# off on each floor); ``sheet_same_m``: how far apart the sheet points may lie to count as one place; ``reach_m``: how far from
# the building's outline such a text may lie to be a street beside the plot (the caller measures it); ``min_regions``: how many
# PLAN regions must show it (the count rule has met ``SHEET_TEXT_REGIONS`` carriers of any kind, a section or an elevation too).
# ``SITE_NOTE`` is BUILTIN: the ``site_note:`` block of wenart/defaults.yaml is its copy (merge round M2, a test pins the two).
SITE_NOTE = {"min_regions": 2, "spread_m": 2.0, "sheet_same_m": 0.5, "reach_m": 15.0}


def site_note_verdict(rows: list) -> Optional[dict]:
    """Where the regions of one sheet carry one text (pure): ``rows`` ``[{"region", "point" (sheet units), "at" (building frame,
    metres), "scale" (metres per sheet unit)}]``, one per plan region that shows it. None when fewer than
    ``SITE_NOTE["min_regions"]`` plan regions do (one place says nothing about a repeat); else ``{"verdict": "sheet_text" | "site_note", "regions": n, "spread_m": the widest
    building-frame distance between two of them, "sheet_spread_m": the same in the sheet frame}``: ``site_note`` when the
    building-frame points agree within ``SITE_NOTE["spread_m"]`` and the sheet points do not agree within ``sheet_same_m``."""
    by_region = {}
    for r in rows:
        by_region.setdefault(r["region"], r)
    pts = list(by_region.values())
    if len(pts) < SITE_NOTE["min_regions"]:
        return None

    def widest(key, scale=False):
        w = 0.0
        for i, a in enumerate(pts):
            for c in pts[i + 1:]:
                d = math.dist(a[key], c[key])
                w = max(w, d * (max(a.get("scale") or 0.0, c.get("scale") or 0.0) if scale else 1.0))
        return round(w, 3)
    spread, sheet = widest("at"), widest("point", scale=True)
    site = spread <= SITE_NOTE["spread_m"] and sheet > SITE_NOTE["sheet_same_m"]
    return {"verdict": "site_note" if site else "sheet_text", "regions": len(pts), "spread_m": spread, "sheet_spread_m": sheet}



def plan_shown(region: Region) -> bool:
    """The region shows plan features (two room labels, two door swings, no site words) as its features recorded them."""
    f = getattr(region, "features", None) or {}
    return f.get("room_labels", 0) >= 2 and f.get("door_swings", 0) >= 2 and not f.get("site_words")


def street_word_texts(region: Region, plan_features: bool = True) -> tuple[list, dict]:
    """(the texts that count as street words of the region, what was left out): a street word counts when it lies inside
    the drawing's own outline (``geometry_box``: not in its frame, not in a caption outside it) and is no sheet text
    (a text that ``SHEET_TEXT_REGIONS`` regions of the sheet carry). The sheet-text rule applies only to a region that
    shows plan features (``plan_features``: two room labels, two door swings, no site words): a key drawing and two copies of
    a site plan carry one text three times and it stays evidence (7 Dec 2026, review of R26-A). ``excluded`` is ``{}`` or
    ``{"outside_outline": [texts], "sheet_text": [texts]}``. The place verdict is ``street_text_place``."""
    keep, outside, sheet_text = [], [], []
    for t in region.texts:
        if not STREET_WORDS.search(T.fold(t.text)):
            continue
        place = street_text_place(region, t, plan_features)
        if place == "outside_outline":
            outside.append(t.text)
        elif place == "sheet_text":
            sheet_text.append(t.text)
        else:
            keep.append(t)
    excluded = {}
    if outside:
        excluded["outside_outline"] = outside[:5]
    if sheet_text:
        excluded["sheet_text"] = sheet_text[:5]
    return keep, excluded


def hip_line_count(region: Region) -> int:
    """The region's diagonal lines (20-70 degrees) at least a tenth of its box's longer side long: a roof plan's hips
    and valleys (pure)."""
    return sum(1 for a, b, _ in UC.segments(region.strokes())
               if 20.0 <= abs(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) % 90.0 <= 70.0
               and math.dist(a, b) >= 0.1 * max(b_ - a_ for a_, b_ in zip(region.geometry_box[:2],
                                                                           region.geometry_box[2:])))


def _window_rows(region: Region, mpu: Optional[float]) -> int:
    """Rows of >= 3 window-sized closed rectangles at the same height (elevations)."""
    if not mpu:
        return 0
    rects = []
    for e in region.ents:
        for st in e.strokes:
            box = st.bbox()
            w, h = (box[2] - box[0]) * mpu, (box[3] - box[1]) * mpu
            if st.closed and len(st.pts) == 4 and WINDOW_M[0][0] <= w <= WINDOW_M[0][1] \
                    and WINDOW_M[1][0] <= h <= WINDOW_M[1][1]:
                rects.append(box)
    rows: dict[tuple, int] = {}
    for b in rects:
        rows[(round(b[1] * mpu, 1), round(b[3] * mpu, 1))] = rows.get((round(b[1] * mpu, 1), round(b[3] * mpu, 1)),
                                                                       0) + 1
    return sum(1 for n in rows.values() if n >= 3)


def largest_polyline(region: Region, mpu: Optional[float]) -> Optional[dict]:
    """The polyline with the largest box (>= 4 vertices; the drawn outline of a dwelling on real02), as
    ``{entity, layer, size_m, closed, ends_m}``; reported, never used to change anything."""
    best = None
    for e in region.ents:
        if len(e.strokes) != 1 or e.kind not in ("LWPOLYLINE", "POLYLINE", "path") or len(e.strokes[0].pts) < 4:
            continue
        b = e.box
        area = (b[2] - b[0]) * (b[3] - b[1])
        if (b[2] - b[0]) >= 0.98 * (region.geometry_box[2] - region.geometry_box[0]) and e.rect is not None:
            continue                                     # the region's own border (roof outline)
        if best is None or area > best[0]:
            best = (area, e)
    if best is None:
        return None
    e = best[1]
    st = e.strokes[0]
    s = mpu or 1.0
    return {"entity": e.id, "layer": e.layer, "size_m" if mpu else "size_units":
            [round((e.box[2] - e.box[0]) * s, 3), round((e.box[3] - e.box[1]) * s, 3)], "closed": bool(st.closed),
            "ends_m" if mpu else "ends_units": round(((st.pts[0][0] - st.pts[-1][0]) ** 2 +
                                                      (st.pts[0][1] - st.pts[-1][1]) ** 2) ** 0.5 * s, 3)}


STAIR_RE = re.compile(r"MERDIVEN|STAIR|TREPPE|ESCALIER|BASAMAK")


def stairs_of(region: Region) -> list:
    """Boxes of the stairs drawn as blocks or on stair layers (``merdiven``, ``stair``, ``treppe``, ``escalier``)."""
    out = []
    for e in region.ents:
        name = T.fold(" ".join(x for x in (e.block or "", e.layer or "") if x))
        if STAIR_RE.search(name) or LN.geometry_role(e.layer) == "stair":      # 22 Nov 2026 (S5)
            out.append(e.box)
    return out


def columns_of(region: Region, mpu: Optional[float]) -> list[tuple[float, float]]:
    """Centres of the columns: closed squares 0.15-0.8 m (sides within 10 % of each other)."""
    if not mpu:
        return []
    out = []
    for e in region.ents:
        if e.rect is None:
            continue
        w, h = (e.rect[2] - e.rect[0]) * mpu, (e.rect[3] - e.rect[1]) * mpu
        if 0.15 <= w <= 0.8 and 0.15 <= h <= 0.8 and abs(w - h) <= 0.1 * max(w, h):
            out.append(e.centre)
    return out


def is_title_block(region: Region, mpu: Optional[float], frames: list, gap: float) -> bool:
    """A title block, decided before any title is read (docs/milestone10.md §3.1 item 1): a lone rectangle with its
    texts, or a frame-edge block of short texts whose keyword text (``PAFTA: ZEMİN KAT PLANI``) is a field inside it
    and that no drawing rule claims. Its keyword text never makes it a plan."""
    if region.kind == "box":
        return True
    if region.kind != "drawing" or not _frame_edge_texts(region, frames, gap):
        return False
    b = region.geometry_box
    fields = [t for t in region.texts if (T.class_of(t.text) or T.level_of(t.text))
              and b[0] <= t.point[0] <= b[2] and b[1] <= t.point[1] <= b[3]]
    if not fields:
        return False                         # a drawing's own title sits outside it: the title decides
    return geometry_rule(region, features(region, mpu), frames, gap)[0] == "title_block"


def _frame_edge_texts(region: Region, frames: list, gap: float) -> bool:
    return _at_frame_edge(region, frames, gap) and len(region.texts) >= 4 \
        and all(len(t.text.split()) <= 4 for t in region.texts)


def geometry_rule(region: Region, f: dict, frames: list, gap: float) -> tuple[Optional[str], Optional[str]]:
    """(class, rule) from geometry, or (None, None). A lone rectangle is a title block first; the drawing rules
    (section, elevation, site plan, floor plan, roof plan) come before the frame-edge title-block rule, which only
    takes a region no drawing rule claims and that shows no drawing evidence."""
    if f.get("title_box"):
        return "title_block", "lone_rectangle_with_texts" if region.texts else "lone_rectangle"
    if f.get("room_labels", 0) >= 2 and f.get("door_swings", 0) >= 2 \
            and (f.get("wall_test") or f.get("wall_pairs", 0) >= 4):
        return "floor_plan", "room_labels_door_swings_and_walls"
    if f.get("slab_bands", 0) >= 2 and (f.get("roof_lines", 0) >= 1 or f.get("level_marks", 0) >= 1):
        return "section", "slab_bands"
    if not f.get("slab_bands") and f.get("ground_lines") and f.get("window_rows", 0) >= 1:
        return "elevation", "window_rows"
    if (f.get("north_arrow") or f.get("street_words")) and f.get("closed_rectangles", 0) >= 2 \
            and not f.get("room_labels"):
        return "site_plan", "north_arrow_or_street_words"
    if f.get("site_words") and f.get("closed_rectangles", 0) >= 2 and f.get("room_labels", 0) <= 1 \
            and not f.get("slab_bands"):
        return "site_plan", "site_words"
    if f.get("room_labels", 0) >= 2 and (f.get("wall_test") or f.get("wall_pairs", 0) >= 4):
        return "floor_plan", "room_labels_and_walls"
    if not f.get("room_labels") and f.get("roof_outline") and f.get("hip_lines", 0) >= 2:
        return "roof_plan", "outline_with_hip_lines"
    if not f.get("room_labels") and f.get("slope_texts", 0) >= 2 and f.get("hip_lines", 0) >= 2:
        return "roof_plan", "slope_texts_with_hip_lines"
    drawn = f.get("slab_bands") or f.get("window_rows") or f.get("wall_pairs", 0) >= 4 or f.get("roof_outline")
    if _frame_edge_texts(region, frames, gap) and not f.get("room_labels") and not drawn:
        return "title_block", "frame_edge_short_texts"
    return None, None


def by_geometry(region: Region, f: dict, frames: list, gap: float) -> bool:
    """Class from geometry for an untitled region; True when a rule decided."""
    cls, rule = geometry_rule(region, f, frames, gap)
    if cls is None:
        return False
    region.cls, region.class_method, region.status = cls, "geometry", "verified"
    region.class_confidence = GEOMETRY_CONFIDENCE.get(cls, 0.6)
    region.evidence.append({"file": region.file, "page": region.sheet.page, "layer": None,
                            "entity": region.ents[0].id if region.ents else None, "method": "vector",
                            "confidence": region.class_confidence, "rule": rule,
                            "text": ", ".join(f"{k} {v}" for k, v in f.items() if v and k not in
                                              ("entities", "texts"))})
    return True


def outside_views(regions: list[Region]) -> list[Region]:
    """Sections by slab bands without a room name become elevations when sections by slab bands of the same
    document show their rooms (real06: four elevations drawn with siding lines and line-drawn windows next to two
    sections with room names). Returns the regions changed."""
    by_bands = [r for r in regions if r.cls == "section" and r.class_method == "geometry"]
    inside = [r for r in by_bands if r.features.get("room_labels", 0) >= 1]
    if not inside:
        return []
    changed = []
    for r in by_bands:
        if r.features.get("room_labels", 0) >= 1:
            continue
        r.cls, r.class_confidence = "elevation", GEOMETRY_CONFIDENCE["elevation"]
        ev = r.evidence[-1] if r.evidence and r.evidence[-1].get("rule") == "slab_bands" else None
        if ev is not None:
            ev.update({"rule": "outside_view_beside_sections", "confidence": r.class_confidence,
                       "text": f"slab bands without a room name; {', '.join(x.id for x in inside)} are the sections "
                               f"with rooms; " + (ev.get("text") or "")})
        changed.append(r)
    return changed


SCHEDULE_MIN_AREAS = 4            # a schedule of areas lists at least this many area texts
SCHEDULE_CONFIDENCE = 0.7
SCHEDULE_PAIRS_PER_100M2 = 2.0    # a sheet with no sibling plan: fewer wall pairs per 100 m2 of its box than this


def site_evidence(f: dict, cls: Optional[str] = None) -> list[str]:
    """The site-plan features of a region: street words inside its own outline that no sheet text explains, site words
    (the plot line, the setback line), and a north arrow on a plan-titled drawing (``cls`` in ``PLAN_CLASSES``) with fewer
    than two room labels (a plan carries a north arrow too: real14's terrace plans; a section's grid letter 'N' or a roof
    plan's north arrow is none: 7 Dec 2026, review of R26-A)."""
    f = f or {}
    out = [k for k in ("site_words", "street_words") if f.get(k)]
    if f.get("north_arrow") and f.get("room_labels", 0) < 2 and cls in PLAN_CLASSES:
        out.append("north_arrow")
    return out


def _size_m(region: Region) -> Optional[tuple[float, float]]:
    b, mpu = region.geometry_box, region.metres_per_unit
    if not mpu or b is None:
        return None
    return ((b[2] - b[0]) * mpu, (b[3] - b[1]) * mpu)


def _median(values: list[float]) -> float:
    s = sorted(values)
    n = len(s)
    return float(s[n // 2]) if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def matches_sibling_plans(region: Region, siblings: list[Region]) -> tuple[bool, str]:
    """6 Dec 2026 (round R26-A, real26): does a region look like the other plans of its sheet? (``True``, why) when its box
    is within ``variants.SAME_SIZE_M`` of a sibling plan's (each side, turned or not), its wall pairs are of the order of
    the siblings' (a third to three times their median) and it has door swings when the siblings' median has (>= 2)."""
    from wenart.sheets.variants import SAME_SIZE_M

    size = _size_m(region)
    f = region.features or {}
    if size is None or not siblings:
        return False, "no sibling plan to compare with"
    gap = _size_gap(region, siblings)
    if gap is None or gap > SAME_SIZE_M:
        return False, f"its box {size[0]:.1f} x {size[1]:.1f} m is not the size of the sibling plans"
    pairs = [int((s.features or {}).get("wall_pairs") or 0) for s in siblings]
    doors = [int((s.features or {}).get("door_swings") or 0) for s in siblings]
    wp, med = int(f.get("wall_pairs") or 0), _median(pairs)
    if med > 0 and not (med / 3.0 <= wp <= med * 3.0):
        return False, f"{wp} wall pairs against {med:.0f} on the sibling plans"
    if _median(doors) >= 2 and not f.get("door_swings"):
        return False, f"no door swing against {_median(doors):.0f} on the sibling plans"
    return True, (f"box {size[0]:.1f} x {size[1]:.1f} m within {SAME_SIZE_M:.2f} m of a sibling plan, {wp} wall pairs "
                  f"(siblings {med:.0f}), {int(f.get('door_swings') or 0)} door swings (siblings {_median(doors):.0f})")


def _size_gap(region: Region, siblings: list[Region]) -> Optional[float]:
    """The smallest difference of box sides (each side, turned or not) between a region and the siblings, in metres."""
    size = _size_m(region)
    if size is None:
        return None
    gaps = []
    for s in siblings:
        o = _size_m(s)
        if o is not None:
            gaps.append(min(max(abs(size[0] - o[0]), abs(size[1] - o[1])), max(abs(size[0] - o[1]),
                                                                              abs(size[1] - o[0]))))
    return min(gaps) if gaps else None


def _schedule_shape(region: Region) -> Optional[str]:
    """No wall test, no door swing and more area texts than room labels (at least ``SCHEDULE_MIN_AREAS``): the shape of a
    table of areas. Needs the wall test and the door count, which the features measure from two room labels on."""
    f = region.features or {}
    if region.kind != "drawing" or "wall_test" not in f or f.get("wall_test") or f.get("door_swings"):
        return None
    areas, rooms = int(f.get("area_labels") or 0), int(f.get("room_labels") or 0)
    if areas < SCHEDULE_MIN_AREAS or areas <= rooms:
        return None
    return f"no wall test, no door swing, {areas} area texts against {rooms} room labels"


def schedule_reason(region: Region, plans: Optional[list[Region]] = None) -> Optional[str]:
    """6 Dec 2026 (round R26-A, real26 r17: a 123 x 44 m table of 70 area texts under the caption 'ZEMİN KAT PLANI'): why
    a titled plan region is a schedule (a table of areas, a room schedule), or None: it has the shape of a table of areas
    (``_schedule_shape``) and it is no plan by size and walls: not within ``SAME_SIZE_M`` of a sibling plan of its sheet
    (``plans``: the plan regions to compare with, the schedule-shaped ones left out) and its wall pairs below a third of
    the sibling plans' median; with no sibling plan below ``SCHEDULE_PAIRS_PER_100M2`` wall pairs per 100 m2 of its box.
    7 Dec 2026 (review): a plan whose wall test and door detectors both fail (synthetic-07, real13) keeps its level."""
    from wenart.sheets.variants import SAME_SIZE_M

    shape = _schedule_shape(region)
    if shape is None:
        return None
    f = region.features or {}
    sibs = [s for s in (plans or []) if s is not region and s.cls in PLAN_CLASSES and s.kind == "drawing"
            and (s.file, s.sheet.id) == (region.file, region.sheet.id) and _schedule_shape(s) is None]
    pairs = int(f.get("wall_pairs") or 0)
    gap = _size_gap(region, sibs)
    if gap is not None:
        med = _median([int((s.features or {}).get("wall_pairs") or 0) for s in sibs])
        if gap <= SAME_SIZE_M or pairs >= med / 3.0:
            return None                                   # the size of a sibling plan, or walls like theirs: a plan
        return f"{shape}; {pairs} wall pairs against {med:.0f} on the sheet's plans, its box is not their size"
    size = _size_m(region)
    if size is not None and pairs >= SCHEDULE_PAIRS_PER_100M2 * size[0] * size[1] / 100.0:
        return None
    return f"{shape}; {pairs} wall pairs"


def _same_drawing_twice(members: list[Region]) -> bool:
    """The regions of one title are one drawing drawn more than once: their boxes agree within ``SAME_SIZE_M`` (each
    side). A group of different drawings under one title is what ``repeated_titles`` judges."""
    from wenart.sheets.variants import SAME_SIZE_M

    sizes = [_size_m(r) for r in members]
    if any(s is None for s in sizes):
        return False
    return all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) <= SAME_SIZE_M for a in sizes for b in sizes)


def repeated_titles(regions: list[Region]) -> dict:
    """6 Dec 2026 (round R26-A, real26: 'ZEMİN KAT PLANI' is written under the real ground floor and again over a table of
    areas; the street 'ÇIKMAZ SOKAK' stands on every plan of the sheet): the regions whose title text another region also
    carries, decided by what they show, never by the title alone.

    - the site plan among them is the region with site-plan evidence (``site_evidence``: site words, street words, a north
      arrow on a drawing without rooms; street words inside its own outline, no sheet text) that does not look like the sheet's other plans
      (``matches_sibling_plans``); it is reclassified (``class_method geometry``, rule ``repeated_title_site_evidence``);
    - a region with site evidence that matches the sibling plans stays a plan (listed in ``kept``);
    - when no region of the group carries site evidence nothing is demoted: the regions stay plans, and when one of them
      shows the drawing's own plan features and another does not, a ``repeated_title`` conflict says so
      (``conflicts``), the other gets ``features.plan_like = False`` (the level's base is the plan-like one, ``variants``);
    - a plan-titled region that is a schedule (``schedule_reason``) becomes class ``schedule``.

    Returns ``{"site_plans": [regions], "schedules": [regions], "kept": [(region, why)], "conflicts": [(ids, text, resolution)]}``;
    every change is on the region's evidence and features (nothing silent)."""
    from collections import Counter

    out: dict = {"site_plans": [], "schedules": [], "kept": [], "conflicts": []}
    titled = [r for r in regions if r.class_method == "title" and r.title and r.cls != "site_plan"]
    count = Counter(T.fold(r.title.get("text") or "") for r in titled)
    plans = [r for r in regions if r.kind == "drawing" and r.cls in PLAN_CLASSES]
    by_key: dict[str, list[Region]] = {}
    for r in titled:
        by_key.setdefault(T.fold(r.title.get("text") or ""), []).append(r)
    for r in titled:
        key = T.fold(r.title.get("text") or "")
        if count[key] < 2:
            continue
        if _same_drawing_twice(by_key[key]):
            continue                      # a drawing drawn more than once (a storey, a section, a roof): copies, judged by ``variants``
        f = r.features or {}
        sibs = [s for s in titled if s is not r and s.cls in PLAN_CLASSES and (s.file, s.sheet.id) == (r.file, r.sheet.id)
                and count[T.fold(s.title.get("text") or "")] < 2 and schedule_reason(s, plans) is None]
        match, why = matches_sibling_plans(r, sibs)
        r.features["repeated_title"] = {"title": r.title.get("text"), "regions": count[key], "site_evidence":
                                        site_evidence(f, r.cls), "siblings": len(sibs), "matches_sibling_plans": match, "why": why}
        ev = site_evidence(f, r.cls)
        if ev and not match:
            r.features["repeated_title"]["decided"] = "site_plan"
            r.cls, r.class_method, r.status = "site_plan", "geometry", "verified"
            r.class_confidence = GEOMETRY_CONFIDENCE["site_plan"]
            r.evidence.append({"file": r.file, "page": r.sheet.page, "layer": None,
                               "entity": r.ents[0].id if r.ents else None, "method": "vector",
                               "confidence": r.class_confidence, "rule": "repeated_title_site_evidence",
                               "text": f"its title '{r.title.get('text')}' titles {count[key] - 1} other drawing(s) too; "
                                       f"site evidence {', '.join(ev)}; not like the sheet's plans ({why})"})
            out["site_plans"].append(r)
        elif ev:
            r.features["repeated_title"]["decided"] = "plan_kept"
            out["kept"].append((r, f"{', '.join(ev)} but {why}"))
    # a plan-titled region that is a table of areas is a schedule (also when its title is written once)
    for r in titled:
        why = schedule_reason(r, plans) if r.cls in PLAN_CLASSES else None
        if why is None:
            continue
        areas = UC.area_label_texts(r.texts)
        r.features["schedule"] = {"caption": r.title.get("text"), "area_labels": len(areas),
                                  "area_sum_m2": round(sum(a for _, a in areas), 1), "reason": why}
        r.cls, r.class_method, r.status = "schedule", "geometry", "verified"
        r.class_confidence = SCHEDULE_CONFIDENCE
        r.evidence.append({"file": r.file, "page": r.sheet.page, "layer": None,
                           "entity": r.ents[0].id if r.ents else None, "method": "vector",
                           "confidence": r.class_confidence, "rule": "area_schedule",
                           "text": f"its title '{r.title.get('text')}' is the caption of a table of areas: {why}"})
        out["schedules"].append(r)
    # the group of one title: who is the plan, who is not (a conflict, the plan-like one is the level's base)
    groups: dict[str, list[Region]] = {}
    for r in titled:
        key = T.fold(r.title.get("text") or "")
        if count[key] >= 2 and "repeated_title" in r.features:
            groups.setdefault(key, []).append(r)
    for everyone in groups.values():
        members = [r for r in everyone if r.cls in PLAN_CLASSES + ("schedule",)]
        if not members or _same_drawing_twice(everyone):
            continue                      # twins (a storey drawn twice): the copies of ``variants`` judge them, not this
        plans = [r for r in members if r.cls in PLAN_CLASSES]
        judged = [r for r in plans if r.features["repeated_title"]["siblings"]]    # plans with sibling plans to compare
        like = [r for r in judged if r.features["repeated_title"]["matches_sibling_plans"]]
        unlike = [r for r in judged if r not in like]
        sched = [r for r in members if r.cls == "schedule"]
        if not (unlike or sched):
            continue
        for r in unlike:
            r.features["plan_like"] = False
        others = unlike + sched
        out["conflicts"].append((
            [r.id for r in everyone],
            f"the title '{members[0].title.get('text')}' stands on {', '.join(r.id for r in everyone)}; "
            + (f"plan features of the drawing itself: {', '.join(r.id for r in like)} ({like[0].features["repeated_title"]["why"]}); "
               if like else "none of them looks like the sheet's other plans; ")
            + f"not: {', '.join(r.id for r in others)}"
            + (f" ({', '.join(r.id for r in sched)} a schedule of areas)" if sched else "")
            + (f"; {', '.join(r.id for r in everyone if r.cls == 'site_plan')} the site plan" if any(r.cls == "site_plan" for r in everyone) else ""),
            (f"plan and level base: {', '.join(r.id for r in like)}; " if like else "")
            + (f"{', '.join(r.id for r in sched)} class schedule (never a level); " if sched else "")
            + (f"{', '.join(r.id for r in unlike)} stay plans, ranked after the level's other plans (a plan under "
               f"a repeated title that does not look like the sheet's plans is not the level's base while another "
               f"plan of the level is)" if unlike else "")))
    return out


def _at_frame_edge(region: Region, frames: list, gap: float) -> bool:
    b = region.geometry_box
    for fr in frames:
        fb = fr["box"]
        if any(abs(v) <= EDGE_GAPS * gap for v in (b[0] - fb[0], fb[2] - b[2], b[1] - fb[1], fb[3] - b[3])):
            return True
    return False


def use_of(region: Region) -> None:
    """``use`` and ``ignored_reason`` from the class and how it was decided."""
    if region.class_method == "ai":
        region.use = "ignored"
        region.ignored_reason = "AI-only class: unverified, never read as a drawing (AI proposes, title and geometry " \
                                "decide)"
        return
    if region.class_method == "none":
        region.use = "ignored"
        region.ignored_reason = "no title and no geometry rule gives a class"
        return
    if region.cls in PLAN_CLASSES:
        region.use, region.ignored_reason = "read", None
    elif region.cls == "section":
        region.use, region.ignored_reason = "heights", None
    elif region.cls in ("elevation", "roof_plan", "site_plan"):
        region.use, region.ignored_reason = "exterior", None
    else:
        region.use, region.ignored_reason = "ignored", IGNORED_REASON.get(region.cls, region.cls.replace("_", " "))


def room_subtype(label: str) -> Optional[str]:
    """``child`` for a child's room (Çocuk, child, kid, nursery, bebek); None otherwise."""
    folded = B.fold_ascii(label).lower()
    if re.search(r"\b(cocuk|child|children|kid|kids|nursery|bebek|baby)\b", folded):
        return "child"
    return None
