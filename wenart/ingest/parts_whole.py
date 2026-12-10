"""Round W1 (6 Dec 2026): a wall part that is not built is not built at all.

What: rule R1 (``rooms.union_parts_wings``) refuses wall parts that are no wing of the main part (a repeat far away,
another drawing, a frame, a table) and asks the architect. Until this round it refused only their rooms: their walls and
openings stood on the level anyway, unmarked, so the level held bare blocks with no room, no slab and no exterior, the
outer walls "did not close" (4 separate parts) and the structure loop's vision critic counted the rooms of the refused
parts as missing (real16 L0: 271 of 362 walls and 125 of 148 openings stood in three refused parts, 36 ``room_missing``
findings, all inside them). Now a refused part is refused whole:

1. none of its walls, openings, separators, stairs and other furniture, room labels, texts and dimensions enters the
   level (``leave_out``); the level is derived again from what stays, so its outline, closure (RC7), exterior marking,
   slabs and rooms are judged on the built parts only (``pipeline._assemble_level``);
2. the part stays as evidence: ``building["wall_parts"]`` holds one record per refused part (its outline and box, the
   element counts and ids, its labels, why, the plan crop ``reading_check/wall_parts/<level>_part<k>.png``, the question
   and the answer), the decision records that lay inside it move into its record file, ``needs_review`` entry
   ``wall_part_not_built`` carries the same; nothing is lost: a later answer can build the part;
3. the brief answers the question (a brief input, ``truth_role: brief_input``, never truth): ``wall_parts:`` one entry
   per level and part with ``answer`` ``this_floor`` (built whole as a wing, rooms included), ``another_floor`` (with
   ``floor``: the storey's plan, recorded and listed, not built as that level), ``another_building`` (``site.blocks``: outline, position and "same plan as the
   main part" when R1 found it a repeat; nothing of it built here) or ``variant`` (another drawing of this floor:
   nothing built, recorded). No answer: R1's decision as before, now consistent. Every answer is a ``wall_part``
   decision with ``decided_by: brief`` and the brief's key.

Switch: ``rule_guards`` key ``part_refused_whole`` (on; off = the old behaviour: the part's walls stay).

Why: a decision the model makes must hold in the whole model (the user's rule that findings are measured by what is gone,
not by edits accepted): a part the reading itself calls "another building, a variant or another floor" cannot also stand
as 271 walls of this floor. No project or layer name here; geometry only from the drawings.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

RULE = "part_refused_whole"
KEY = "wall_parts"                       # the brief key and the building's top-level list
ANSWERS = ("this_floor", "another_floor", "another_building", "variant")
REACH_M = 0.5                            # a drawn tag or finding this close to a part's outline lies in the part (a door tag
                                         # stands on the wall's edge)
TOL_M = 0.05                             # an element belongs to a part when it lies this close to its filled outline
CROP_DIR = "wall_parts"                  # under reading_check/
CROP_PX = 900
IDS_CAP = 400                            # element ids listed per kind in a record (the counts are exact)
LEVEL_FIELDS = ("walls", "openings", "separators", "stairs", "furniture", "labels", "texts", "dimensions")
# the review reasons the core writes when the building walls fall into separate parts: after the refused parts left the
# level they are judged again on what stays (``fix_review``)
SEPARATE_PARTS_RE = re.compile(r"outer walls do not close \(building walls form \d+ separate parts\)")


def active(building: Optional[dict] = None) -> bool:
    """Whether refused parts are refused whole (``rule_guards`` ``part_refused_whole``; the brief's ``rules_off`` and the
    environment variable ``WENART_RULES_OFF`` switch it off)."""
    from wenart.ingest import rule_guards as RG

    return RG.active("part_refused_whole", building)


# ================================================================================================ the brief
def problem(value) -> Optional[str]:
    """``wall_parts`` of a brief: a list of ``{level, part | at, answer, floor?}`` (a text or None when it is wrong)."""
    if value in (None, []):
        return None
    if not isinstance(value, list):
        return f"expected a list of {{level, part, answer}}, got {value!r}"
    for item in value:
        if not isinstance(item, dict):
            return f"expected {{level, part, answer}}, got {item!r}"
        if not (isinstance(item.get("level"), str) and item["level"].strip()):
            return f"entry {item!r}: level (a level id or label) is missing"
        part, at = item.get("part"), item.get("at")
        if not ((isinstance(part, int) and not isinstance(part, bool) and part >= 1)
                or (isinstance(at, (list, tuple)) and len(at) == 2 and all(isinstance(v, (int, float)) for v in at))):
            return f"entry {item!r}: part (the number in the question) or at ([x, y] metres) is missing"
        answer, _floor = split_answer(item)
        if answer not in ANSWERS:
            return f"entry {item!r}: answer must be one of {', '.join(ANSWERS)}"
        if answer == "another_floor" and not _floor:
            return f"entry {item!r}: another_floor needs floor (the level id or label)"
    return None


def split_answer(item: dict) -> tuple:
    """``(answer, floor)`` of a brief entry: ``answer: another_floor`` with ``floor: L1``, or the one text
    ``answer: "another_floor: L1"``."""
    raw = str(item.get("answer") or "").strip()
    floor = item.get("floor")
    if ":" in raw:
        raw, _, tail = raw.partition(":")
        floor = floor or tail.strip()
        raw = raw.strip()
    return raw, (str(floor).strip() if floor not in (None, "") else None)


def normalise(value) -> list:
    """The valid entries of a brief's ``wall_parts`` as plain dicts ``{level, part, at, answer, floor, key}`` (pure; an
    invalid list gives none: ``wenart.brief`` warns and uses the default)."""
    if problem(value) is not None:
        return []
    out = []
    for i, item in enumerate(value or []):
        answer, floor = split_answer(item)
        out.append({"level": str(item["level"]).strip(), "part": item.get("part"),
                    "at": [float(v) for v in item["at"]] if item.get("at") else None, "answer": answer,
                    "floor": floor, "key": f"brief {KEY}[{i}]"})
    return out


def answers_for_level(entries: list, level_id: str, level_label: Optional[str]) -> list:
    """The entries that name this level (its id or its label, folded)."""
    from wenart.textfold import fold_ascii

    def fold(x):
        return re.sub(r"\s+", " ", fold_ascii(str(x or "")).lower()).strip()

    names = {fold(level_id), fold(level_label)} - {""}
    return [e for e in entries or [] if fold(e["level"]) in names]


def match(answers: list, k: int, part: Polygon) -> Optional[dict]:
    """The brief entry for part ``k`` (the number the question gave) or the part holding its ``at`` place."""
    filled = Polygon(part.exterior)
    for e in answers or []:
        if e.get("at"):
            if filled.buffer(TOL_M).contains(Point(e["at"])):
                return e
        elif e.get("part") == k:
            return e
    return None


# ========================================================================================== what lies in a part
def _filled(outline) -> Polygon:
    return Polygon([tuple(p) for p in outline]).buffer(0)


def _wall_poly(w) -> Polygon:
    line = LineString([tuple(w.start), tuple(w.end)])
    return line.buffer(max(float(w.thickness or 0.1), 0.01) / 2.0, cap_style=2) if line.length > 1e-9 \
        else Point(w.start).buffer(max(float(w.thickness or 0.1), 0.01) / 2.0)


def _centre_of_box(box) -> Optional[tuple]:
    return ((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0) if box and len(box) >= 4 else None


OVERLAP_M2 = 0.01                        # a refused outline overlaps a built part by more than this area


def own_walls(wpolys: list, inside_keep: list, filled) -> list:
    """The indices of the walls of the wall component whose ring is ``filled``'s outline: the walls (none inside a built
    part) that cross the outline's boundary, then every wall that touches one of them, again and again (pure)."""
    ring = filled.exterior.buffer(max(TOL_M, 0.1)) if hasattr(filled, "exterior") else filled.boundary.buffer(0.1)
    chosen = [i for i, wp in enumerate(wpolys) if not inside_keep[i] and wp.intersects(ring)]
    seen = set(chosen)
    queue = list(chosen)
    while queue:
        a = wpolys[queue.pop()]
        for i, wp in enumerate(wpolys):
            if i not in seen and not inside_keep[i] and wp.intersects(a):
                seen.add(i)
                queue.append(i)
    return sorted(seen)


def region_of(rec: dict):
    """The membership region of a part record: its filled outline, or, for a part that enclosed or overlapped a built
    part, the band of its own walls minus the built part (``region``: rings of the polygons) (pure)."""
    polys_in = rec.get("region")
    if polys_in is not None:
        polys = [Polygon([tuple(p) for p in rings[0]], [[tuple(p) for p in h] for h in rings[1:] if len(h) >= 3]).buffer(0)
                 for rings in polys_in if rings and len(rings[0]) >= 3]
        return unary_union(polys) if polys else Polygon()
    return _filled(rec["outline"])


def region_rings(reg) -> list:
    """A region (Polygon or MultiPolygon) as a list of polygons, each ``[exterior ring, hole rings ...]`` (rounded; pure)."""
    geoms = list(getattr(reg, "geoms", [reg]))
    return [[[[round(x, 4), round(y, 4)] for x, y in ring.coords[:-1]] for ring in [g.exterior] + list(g.interiors)]
            for g in geoms if not g.is_empty and g.area > 0]


def members(ex, refused: list, built: list, to_building) -> dict:
    """The indices into ``ex``'s lists of what lies in each refused part (pure): ``{k: {walls: [...], openings,
    separators, furniture, labels, texts, dimensions}}`` for the filled outlines ``refused`` (``{k: Polygon}``) and the
    parts that stay ``built`` (a list of polygons: what touches one of them is never taken away)."""
    keep = unary_union(built) if built else None
    out = {k: {f: [] for f in ("walls", "openings", "separators", "furniture", "labels", "texts", "dimensions")}
           for k in refused}
    wpolys = [_wall_poly(w) for w in ex.walls]
    inside_keep = [keep is not None and wp.intersects(keep.buffer(-TOL_M)) for wp in wpolys]
    # a refused outline that encloses or overlaps a built part (a frame, a title border, a site loop) takes only its own
    # walls (the component its outline's ring runs through) and what lies on them: the region is that wall band, never
    # the filled outline, which would take the building's labels, dimensions and stairs with it
    regions = {}
    for k, filled in refused.items():
        if keep is not None and filled.intersection(keep).area > OVERLAP_M2:
            own = own_walls(wpolys, inside_keep, filled)
            out[k]["walls"] = own
            thick = max([float(ex.walls[i].thickness or 0.1) for i in own] + [0.2])
            band = unary_union([wpolys[i] for i in own]).buffer(thick) if own else Polygon()
            regions[k] = band.difference(keep.buffer(TOL_M))
        else:
            regions[k] = filled
    for k, reg in regions.items():
        out[k]["region"] = reg

    def owner(pt):
        p = Point(pt)
        if keep is not None and keep.buffer(TOL_M).contains(p):
            return None
        for k, reg in regions.items():
            if reg.buffer(TOL_M).contains(p):
                return k
        return None

    taken_walls = {i for k in refused for i in out[k]["walls"]}
    for i, wp in enumerate(wpolys):
        if inside_keep[i] or i in taken_walls:
            continue
        for k, filled in refused.items():
            if regions[k] is not filled:
                continue                                 # an overlapping part took its own walls above
            if filled.buffer(TOL_M).contains(wp.centroid) or (wp.area > 0 and
                                                              wp.intersection(filled).area >= 0.5 * wp.area):
                out[k]["walls"].append(i)
                break
    for field, key in (("openings", "openings"), ("separators", "separators")):
        for i, o in enumerate(getattr(ex, field)):
            pt = o.center if getattr(o, "center", None) is not None else None
            if pt is None and getattr(o, "line", None):
                pt = ((o.line[0][0] + o.line[1][0]) / 2.0, (o.line[0][1] + o.line[1][1]) / 2.0)
            k = owner(pt) if pt is not None else None
            if k is not None:
                out[k][key].append(i)
    for i, f in enumerate(ex.furniture):
        k = owner(f.center)
        if k is not None:
            out[k]["furniture"].append(i)
    tf = getattr(ex, "transform_to_building", None)
    if tf:
        for field in ("labels", "texts"):
            for i, t in enumerate(getattr(ex, field)):
                pts = [t.start] + ([_centre_of_box(t.box)] if _centre_of_box(t.box) else [])
                k = next((q for q in (owner(to_building(ex, p)) for p in pts) if q is not None), None)
                if k is not None:
                    out[k][field].append(i)
    for i, d in enumerate(ex.dimensions):
        k = owner(((d.p1[0] + d.p2[0]) / 2.0, (d.p1[1] + d.p2[1]) / 2.0))
        if k is not None:
            out[k]["dimensions"].append(i)
    return out


def _entity(x) -> str:
    return str(getattr(x, "entity", None) or getattr(x, "element_id", None) or "")


def ids_of(ex, found: dict, stair_ids: set) -> dict:
    """Entity ids of what a part holds (capped at ``IDS_CAP`` per kind; the counts are exact)."""
    walls = [_entity(ex.walls[i]) for i in found["walls"]]
    ops = [_entity(ex.openings[i]) for i in found["openings"]]
    stairs = [_entity(ex.furniture[i]) for i in found["furniture"] if i in stair_ids]
    other = [_entity(ex.furniture[i]) for i in found["furniture"] if i not in stair_ids]
    labels = [str(ex.labels[i].text) for i in found["labels"]]
    return {"walls": walls[:IDS_CAP], "openings": ops[:IDS_CAP], "stairs": stairs[:IDS_CAP],
            "furniture": other[:IDS_CAP], "labels": labels[:IDS_CAP]}


def counts_of(found: dict, stair_ids: set) -> dict:
    n_stairs = sum(1 for i in found["furniture"] if i in stair_ids)
    return {"walls": len(found["walls"]), "openings": len(found["openings"]), "separators": len(found["separators"]),
            "stairs": n_stairs, "furniture": len(found["furniture"]) - n_stairs, "labels": len(found["labels"]),
            "texts": len(found["texts"]), "dimensions": len(found["dimensions"])}


def leave_out(ex, taken: dict) -> None:
    """Remove the members of every refused part from the extraction's lists (in place)."""
    def drop(name: str, field: str) -> None:
        gone = {i for found in taken.values() for i in found[field]}
        if gone:
            setattr(ex, name, [x for i, x in enumerate(getattr(ex, name)) if i not in gone])

    gone_keys = set()
    for found in taken.values():
        for i in found["furniture"]:
            key = (ex.furniture[i].details or {}).get("candidate_key")
            if key:
                gone_keys.add(str(key))
    for name, field in (("walls", "walls"), ("openings", "openings"), ("separators", "separators"),
                        ("furniture", "furniture"), ("labels", "labels"), ("texts", "texts"),
                        ("dimensions", "dimensions")):
        drop(name, field)
    if gone_keys:
        ex.candidates = [c for c in ex.candidates or [] if str(c.get("key")) not in gone_keys]
        rep = ex.report if isinstance(ex.report, dict) else {}
        rep["questions"] = [q for q in rep.get("questions") or [] if str(q.get("key")) not in gone_keys]
        for name in ("pending", "unanswered"):
            if name in rep:
                rep[name] = [k for k in rep[name] if str(k) not in gone_keys]


def places_in(places: list, refused: dict) -> tuple:
    """``(kept, moved)``: the level's reading places (``{at: [x, y]}``) outside and inside the refused parts."""
    kept, moved = [], []
    for p in places or []:
        at = p.get("at")
        inside = bool(at) and any(f.buffer(TOL_M).contains(Point(at)) for f in refused.values())
        (moved if inside else kept).append(p)
    return kept, moved


def split_decisions(records: list, refused: dict) -> tuple:
    """``(kept, {part: moved})``: the reader's decision records that lie outside the refused parts and, per part, those
    inside it (by place, or by every point of its line; never the ``wall_part`` records themselves)."""
    kept, moved = [], {}
    for r in records or []:
        if r.get("kind") == "wall_part":
            kept.append(r)
            continue
        pts = [p for p in ([r.get("place")] + list(r.get("line") or [])) if p and len(p) >= 2]
        home = None
        if pts:
            home = next((k for k, f in refused.items() if all(f.buffer(TOL_M).contains(Point(p)) for p in pts)), None)
        if home is None:
            kept.append(r)
        else:
            moved.setdefault(home, []).append(r)
    return kept, moved


def fix_review(ex, problem_now: Optional[str]) -> list:
    """The core's review reason "outer walls do not close (building walls form N separate parts)" judged again on the
    walls that stay: removed when they now form one loop, else the new reason. In place on ``review`` and
    ``reading_review``; returns what changed as ``[(old, new or None)]``."""
    changed = []
    for name in ("review", "reading_review"):
        out = []
        for text in getattr(ex, name, None) or []:
            m = SEPARATE_PARTS_RE.search(str(text))
            if not m:
                out.append(text)
                continue
            if problem_now is None:
                changed.append((text, None))
                continue
            new = text[:m.start()] + f"outer walls do not close ({problem_now})" + text[m.end():]
            changed.append((text, new))
            out.append(new)
        setattr(ex, name, out)
    return changed


# ============================================================================================== the plan crop
def plan_crop(ex, found: dict, outline, dest: Path, label: str) -> Optional[str]:
    """The drawing region of a refused part as an image (``dest``): its walls (dark), openings (blue ticks), the
    part's outline (red) and its room labels' places; a PNG of at most ``CROP_PX`` pixels. Returns ``dest`` or None."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:                                    # pragma: no cover - Pillow is a requirement
        return None
    pts = [tuple(p) for p in outline]
    if len(pts) < 3:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    pad = max(1.0, 0.03 * max(max(xs) - min(xs), max(ys) - min(ys)))
    x0, y0, x1, y1 = min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad
    scale = CROP_PX / max(x1 - x0, y1 - y0, 1e-6)
    w, h = int((x1 - x0) * scale) + 1, int((y1 - y0) * scale) + 1

    def px(p):
        return ((p[0] - x0) * scale, (y1 - p[1]) * scale)

    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for i in found["walls"]:
        wl = ex.walls[i]
        d.line([px(wl.start), px(wl.end)], fill=(40, 40, 40), width=max(1, int(float(wl.thickness or 0.1) * scale)))
    for i in found["openings"]:
        c = ex.openings[i].center
        q = px(c)
        r = max(2, int(float(ex.openings[i].width or 0.8) * scale / 2))
        d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], outline=(0, 90, 220), width=2)
    tf = getattr(ex, "transform_to_building", None)
    if tf:
        from wenart import geometry as G
        for i in found["labels"]:
            t = ex.labels[i]
            q = px(G.apply_affine(tf, t.start))
            d.rectangle([q[0] - 2, q[1] - 2, q[0] + 2, q[1] + 2], fill=(220, 120, 0))
    d.line([px(p) for p in pts] + [px(pts[0])], fill=(220, 0, 0), width=2)
    d.text((6, 4), label, fill=(0, 0, 0))
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest)
    return str(dest)


# ============================================================================================== the level's frame
SHIFT_MIN_M = 0.0005                     # a frame that moves less than this stays (the core's own rounding)


def frame_delta(ex) -> Optional[tuple]:
    """``(dx, dy)`` building metres: where the min corner of the built walls' outer faces lies in the level's frame, when
    the level is in its own frame (``report["frame_registered"]`` is False: set, and false, by the generic reader, which set
    the origin itself; an extractor that never sets the key is never moved) and the corner
    is not at the origin; else None. The core's own rule (``generic.core``, step 8: the min corner of the bridged union
    of the building walls), applied to the walls that stay, so a page with no refused part gives 0 (round W1: the frame
    is a derivative of the outline, which is judged on the built parts only)."""
    rep = ex.report if isinstance(ex.report, dict) else {}
    tf = getattr(ex, "transform_to_building", None)
    if rep.get("frame_registered") is not False or not ex.walls or not tf or len(tf) < 6 or abs(tf[1]) > 1e-9 or abs(tf[3]) > 1e-9:
        return None
    from wenart.ingest.generic import topology as TP

    bounds = TP.bridged_union(ex.walls).bounds
    if len(bounds) < 4:
        return None
    delta = (round(float(bounds[0]), 4) + 0.0, round(float(bounds[1]), 4) + 0.0)
    return delta if max(abs(delta[0]), abs(delta[1])) > SHIFT_MIN_M else None


def _pt(p, delta) -> list:
    return [round(float(p[0]) - delta[0], 4) + 0.0, round(float(p[1]) - delta[1], 4) + 0.0]


def shift_records(records: list, delta, seen: Optional[set] = None) -> set:
    """Move the decision records (``place``, ``line``, ``at``, ``center``) by ``-delta`` in place, each record once
    (``seen``: the ids of the dicts already moved); returns ``seen``."""
    seen = set() if seen is None else seen
    for rec in records or []:
        if not isinstance(rec, dict) or id(rec) in seen:
            continue
        seen.add(id(rec))
        for key in ("place", "at", "center"):
            if isinstance(rec.get(key), (list, tuple)) and len(rec[key]) >= 2:
                rec[key] = _pt(rec[key], delta)
        if isinstance(rec.get("line"), (list, tuple)) and len(rec["line"]) == 2:
            rec["line"] = [_pt(q, delta) for q in rec["line"]]
    return seen


def shift_part(rec: dict, delta) -> dict:
    """A part record or an unbuilt-part dict (outline, bbox or bounds, center) moved by ``-delta`` (new lists; the
    argument's own lists are not touched, other holders of them stay as they are); returns ``rec``."""
    if rec.get("outline"):
        rec["outline"] = [_pt(q, delta) for q in rec["outline"]]
    for key in ("bbox", "bounds"):
        b = rec.get(key)
        if isinstance(b, (list, tuple)) and len(b) == 4:
            rec[key] = [round(b[0] - delta[0], 4) + 0.0, round(b[1] - delta[1], 4) + 0.0,
                        round(b[2] - delta[0], 4) + 0.0, round(b[3] - delta[1], 4) + 0.0]
    if isinstance(rec.get("center"), (list, tuple)) and len(rec["center"]) >= 2:
        rec["center"] = _pt(rec["center"], delta)
    if rec.get("region"):
        rec["region"] = [[[_pt(q, delta) for q in ring] for ring in poly] for poly in rec["region"]]
    return rec


def rebase_frame(ex, delta, level_id: str = "", why: str = "") -> set:
    """Move the whole extraction of a level by ``-delta``: walls, openings, separators, furniture, site items, symbols,
    the separators' lines, dimensions, reading places, decision records, and the transform to the building (so labels,
    texts and every pixel or entity evidence keep mapping); ``report["origin_m"]`` follows and
    ``report["frame_rebased"]`` says what happened. Returns the ids of the decision records moved."""
    from wenart.ingest.generic import core as GC

    sh = GC._Shift(delta[0], delta[1])
    for w in ex.walls:
        GC._shift_wall(w, sh)
    once = set()
    for o in list(ex.openings) + list(ex.separators):
        if id(o) not in once:
            once.add(id(o))
            GC._shift_opening(o, sh)
    for f in ex.furniture:
        GC._shift_piece(f, sh)
    if isinstance(ex.site, dict):
        GC._shift_site(ex.site, sh)
    for d in ex.dimensions:
        d.p1, d.p2 = sh.p(d.p1), sh.p(d.p2)
    rep = ex.report
    for sym in rep.get("symbols") or []:
        if sym.get("center"):
            sym["center"] = _pt(sym["center"], delta)
    for row in rep.get("separators") or []:
        if row.get("line_building"):
            row["line_building"] = [_pt(q, delta) for q in row["line_building"]]
    shift_records(ex.reading_places, delta)
    shift_records(getattr(ex, "label_outside", None), delta)       # a level built by older code, or by a stage that does not set it, has none
    seen = shift_records(rep.get("decisions") or [], delta)
    tf = list(ex.transform_to_building)
    tf[2], tf[5] = round(tf[2] - delta[0], 6) + 0.0, round(tf[5] - delta[1], 6) + 0.0
    ex.transform_to_building = tf
    old = list(rep.get("origin_m") or [0.0, 0.0])
    new = [round(old[0] + delta[0], 6) + 0.0, round(old[1] + delta[1], 6) + 0.0]
    rep["origin_m"] = new
    rep["frame_rebased"] = {"from": old, "to": new, "shift": [-delta[0], -delta[1]],
                            "why": why or "the refused wall parts left the level: its frame starts at the min corner of "
                                          "the walls that stay",
                            "note": "coordinates quoted as text in notes written before the shift (the gap-rule notes) are "
                                    "in the old frame, offset by `shift`"}
    ex.notes.append(f"{level_id}: the level's frame moved by ({-delta[0]:+.3f}, {-delta[1]:+.3f}) m to the min corner of "
                    f"the walls that stay (rule {RULE}); every element, record and place of the level moved with it "
                    f"(coordinates quoted as text in notes written before the shift, e.g. the gap-rule notes, are in the old "
                    f"frame, offset by that shift)")
    return seen


# ============================================================================================== the whole step
def refuse_whole(level_id: str, ex, result, derive, to_building, *, building: Optional[dict] = None,
                 out_dir: Optional[Path] = None, stair_of=lambda piece: False) -> tuple:
    """Refuse the parts ``result`` did not build whole. ``derive(part_answers)`` derives the level's rooms again from the
    extraction as it is then (the caller rolls its id counter back); ``stair_of(piece)`` tells a stair piece.
    Returns ``(result, records, moved_decisions)``: the result to build from (the first result when nothing is
    refused or the switch is off), one ``wall_parts`` record per refused part, and the decision records that lay in them.
    Nothing is refused whole for a part with no outline."""
    if not result.unbuilt_parts or not active(building):
        return result, [], []
    refused = {up["part"]: _filled(up["outline"]) for up in result.unbuilt_parts if up.get("outline")}
    if not refused:
        return result, [], []
    built = [_filled(o) for o in getattr(result, "built_outlines", None) or []]
    found = members(ex, refused, built, to_building)
    regions = {k: found[k]["region"] for k in refused}
    stair_ids = {i for i, f in enumerate(ex.furniture) if stair_of(f)}
    ups = {up["part"]: up for up in result.unbuilt_parts}
    records = []
    for k in sorted(refused):
        up, taken = ups[k], found[k]
        answer = up.get("brief")
        crop = None
        if out_dir is not None:
            dest = Path(out_dir) / "reading_check" / CROP_DIR / f"{level_id}_part{k}.png"
            crop = plan_crop(ex, taken, up["outline"], dest,
                             f"{level_id} part {k}: {up['why'][:90]}")
            if crop:
                crop = str(Path(crop).relative_to(out_dir))
        records.append({
            "id": f"part_{level_id}_{k}", "level_id": level_id, "part": k, "of": up["parts"], "built": False,
            "rule": up.get("rule"), "why": up["why"], "question": up["question"],
            "answer": answer["answer"] if answer else None, "floor": answer.get("floor") if answer else None,
            "decided_by": "brief" if answer else "rule", "brief_key": answer["key"] if answer else None,
            "outline": up["outline"], "bbox": up["bounds"], "center": up["center"], "size": up["size"],
            "labels": up["labels"], "repeat_of_main": bool(up.get("repeat")), "repeat": up.get("repeat"),
            "gap_m": up.get("gap_m"), "counts": counts_of(taken, stair_ids), "ids": ids_of(ex, taken, stair_ids),
            "crop": crop, **({"overlaps_built": True, "region": region_rings(regions[k])} if regions[k] is not refused[k]
                             else {}),
            "evidence": [{"file": ex.file, "page": ex.page, "method": "vector", "confidence": 0.8,
                          "entity": f"wall_part:{level_id}:{k}", "rule": up.get("rule")}]})
    # the decision records and reading places inside the parts go with them
    moved_places = []
    ex.reading_places, moved_places = places_in(ex.reading_places, regions)
    leave_out(ex, found)
    # the level's frame is a derivative of its outline, which is judged on the walls that stay: a level in its own frame
    # starts again at their min corner (a registered level keeps the sheets stage's frame)
    delta, seen, resolved = frame_delta(ex), set(), _resolved(result)
    if delta is not None:
        seen = rebase_frame(ex, delta, level_id)
        for rec in records:
            shift_part(rec, delta)
        for up in result.unbuilt_parts:
            shift_part(up, delta)
        shift_records(result.part_decisions, delta, seen)
        shift_records(moved_places, delta)
        resolved = [dict(a, at=_pt(a["at"], delta)) if a.get("at") else a for a in resolved]
    # the core's "building walls form N separate parts" is judged again on the walls that stay (RC7 reads it)
    from wenart.ingest.generic import topology as TP
    now = TP.outer_loop_problem(ex.walls, [o for o in ex.openings if not getattr(o, "virtual", False)]) \
        if ex.walls else "no building walls"
    reviewed = fix_review(ex, now)
    before = list(result.warnings)
    again = derive(resolved)
    if again.unbuilt_parts:
        again.warnings.append(f"{level_id}: {len(again.unbuilt_parts)} more wall part(s) not built after the refused "
                              f"parts left the level: their elements stay (rule {RULE})")
    # the parts' records, their warnings and the first pass's decisions stand; the rooms, walls and closure are the new
    keep_w = [w for w in before if "(rule R1" in w or "separate parts" in w]
    new_w = [w for w in again.warnings if "(rule R1" not in w]
    again.warnings = keep_w + new_w
    again.part_decisions = list(result.part_decisions)
    again.unbuilt_parts = list(result.unbuilt_parts)
    again.refused_whole = True
    # what the counts say, in the warnings (nothing changes silently)
    for rec in records:
        c = rec["counts"]
        again.warnings.append(
            f"{level_id}: wall part {rec['part']} of {rec['of']} is not built at all (rule {RULE}): {c['walls']} wall(s), "
            f"{c['openings']} opening(s), {c['stairs']} stair(s), {c['labels']} label(s), {c['dimensions']} dimension(s) "
            f"left out of the level and kept in the part's record" + (f" ({rec['crop']})" if rec["crop"] else ""))
    again.moved_places = moved_places
    again.frame_shift, again.shifted_ids = delta, seen
    again.reviewed = reviewed
    for old_text, new_text in reviewed:
        again.warnings.append(f"{level_id}: review reason judged again without the wall parts not built (rule {RULE}): "
                              f"'{old_text}' " + (f"now '{new_text}'" if new_text else "no longer holds"))
    return again, records, found


def _resolved(result) -> list:
    """The brief answers a first pass used, as places (the parts are numbered again once others left the level)."""
    return [dict(a) for a in getattr(result, "part_answers_used", None) or []]


# ===================================================================== the end of the build: blocks and listing
def finish(building: dict, records: list, log=None) -> None:
    """``building["wall_parts"]`` (every refused part's record) and, for the brief's answers, ``site.blocks``
    (``another_building``); ``another_floor`` is resolved against the levels of the reading and listed (the part is
    that storey's plan: it becomes that level's geometry only when a later run reads it; here it is recorded with
    the level it names and whether that level has a page of its own)."""
    if not records:
        return
    from wenart.textfold import fold_ascii

    def fold(x):
        return re.sub(r"\s+", " ", fold_ascii(str(x or "")).lower()).strip()

    levels = {lv["id"]: lv for lv in building.get("levels") or [] if lv.get("id")}
    with_walls = {w.get("level_id") for w in building.get("walls") or []}
    out = []
    for rec in records:
        rec = dict(rec)
        if rec.get("answer") == "another_floor":
            want = fold(rec.get("floor"))
            target = next((lid for lid, lv in levels.items() if fold(lid) == want or fold(lv.get("label")) == want), None)
            rec["target_level"] = target
            rec["status"] = ("listed: that level has a page of its own" if target in with_walls else
                             "listed: no level of that name in this reading" if target is None else
                             "listed: that level has no page of its own; its geometry is not taken from this part")
        elif rec.get("answer") == "variant":
            rec["status"] = "recorded: another drawing of this floor, nothing built"
        elif rec.get("answer") == "another_building":
            rec["status"] = "recorded in site.blocks, nothing of it built in this building"
        out.append(rec)
    building["wall_parts"] = out
    blocks = [r for r in out if r.get("answer") == "another_building"]
    if blocks:
        site = building.get("site")
        if not isinstance(site, dict):
            site = building["site"] = {}
        site.setdefault("blocks", [])
        for r in blocks:
            main = f"part_{r['level_id']}_1"
            site["blocks"].append({
                "id": f"block_{r['level_id']}_{r['part']}", "level_id": r["level_id"], "source_part": r["id"],
                "outline": r["outline"], "position": r["center"], "size": r["size"], "bbox": r["bbox"],
                "same_plan_as_main": bool(r.get("repeat_of_main")), "main_part": main,
                "labels": r["labels"], "built": False, "answered_by": r.get("brief_key"),
                "evidence": r["evidence"]})


def question_text(up: dict) -> str:
    """The architect's question of an unbuilt part (kept as R1 words it)."""
    return str(up.get("question") or "")


def level_parts(building: dict, level_id: str) -> list:
    """The refused parts of a level as the facts of the critic and the loop use them: ``[{id, part, outline, bbox,
    labels, why, answer, question}]`` (pure)."""
    return [{k: r.get(k) for k in ("id", "part", "outline", "bbox", "labels", "why", "answer", "question", "repeat_of_main")}
            for r in building.get(KEY) or [] if r.get("level_id") == level_id]


def in_refused_part(building: dict, level_id: str, at) -> Optional[str]:
    """The id of the level's refused wall part whose filled outline holds the point ``at`` (building metres), else None
    (pure but for shapely). The checks of the reading that look at the drawing (a door tag with no opening of the model,
    a drawn wall at an angle ...) skip what lies in such a part: the part is not built, so the model owes it nothing
    (round W1, 6 Dec 2026)."""
    if not at or len(at) < 2:
        return None
    from shapely.geometry import Point

    pt = Point(float(at[0]), float(at[1]))
    for r in building.get(KEY) or []:
        if r.get("level_id") == level_id and len(r.get("outline") or []) >= 3 \
                and region_of(r).buffer(TOL_M if r.get("region") is not None else REACH_M).contains(pt):
            return r.get("id")
    return None


def write_json(path: Path, payload) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
