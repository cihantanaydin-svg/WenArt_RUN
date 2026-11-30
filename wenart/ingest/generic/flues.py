"""Drawn flues and shafts (30 Nov 2026, audit rule R29, round 5c-B, B6; lesson UL591).

What: ``stacks(building, drawn_by_level)`` (pure) finds the flue and shaft stacks a plan set draws: a small box drawn as
four sides with one diagonal (a flue, a vent duct: Turkish 'baca') or both (a shaft), an untyped drawn piece of the
reading, standing at the same place (centre within ``SAME_M``, sizes within ``SIZE_M``) on plans of at least
``DRAWINGS_MIN`` different drawings (a copied storey counts with the drawing it copies). The box holds nothing else
the drawing draws: at most ``INNER_MAX`` straight strokes inside it, every one on its diagonals, and no arc or circle
(the reader's strokes, ``wenart.ingest.drawn_strokes``). The round's review (30 Nov 2026): a box divided into square
cells with a diagonal in each is that many flues side by side (real14's twin 'baca' box, ``cells``); a smaller piece
read inside such a box goes with it; the box's own strokes may lie on no furniture, structure (a column), sanitary,
stair, door or window layer (``NOT_FLUE_ROLES``), and a flue or shaft word must name it: on its layer or written in or
beside it (``FLUE_WORDS``, ``FLUE_TEXT_M``; a box with a diagonal on layer '0' may be a column or a tall unit: left as
read). ``apply(build, works)`` writes them to
``building["flue_stacks"]`` (``{"id", "kind": "flue" | "shaft", "levels", "center", "size", "rotation_deg",
"pieces", "drawings", "method": "vector", "confidence", "rule", "evidence"}``) and records each piece as not
furniture (``not_furniture``, ``build: false``, ``not_built_reason``, ``flue_stack``): no code rule, no size inference
and no AI question types it as furniture again.

Why: a flue or shaft drawn in a room was an untyped box (asked as furniture, or left as an obstacle) and the build knew
no stack there. An earlier try without the diagonal (round 5b) put stacks on real06's toilets and basins and on real02's
columns: a toilet or basin carries a bowl (arcs) or a drain, a hatched column many parallel strokes inside its box,
and a column is drawn on a structure layer; none of them is a box with a diagonal and nothing else.

How: shapely on the building's pieces; the strokes of the level that draws the piece (or of a level of the same
drawing). For the build (round 5c-A or the next round): ``flue_stacks`` gives the drawn stacks through the levels
they are drawn on; the chimney rule (``wenart.blender.chimney.drawn_sources``) can take a ``flue`` stack as a drawn
source at its plan position.
"""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString, Point, Polygon

from wenart import geometry as G

SIDE_M = (0.15, 1.20)        # a box this size each side (a flue 0.2-0.6 m, a shaft up to about 1.2 m)
SAME_M = 0.10                # the same box on another plan: its centre this close ...
SIZE_M = 0.05                # ... and its sides this close
DRAWINGS_MIN = 2             # ... on plans of at least this many drawings
INNER_MAX = 4                # straight strokes inside a cell of the box (its diagonals, maybe each in two pieces)
DIAG_OFF_M = 0.04            # a stroke inside the box lies on one of its diagonals (or a divider) this close
EDGE_IN_M = 0.03             # the box shrunk by this much: what lies inside it
CELLS_MAX = 4                # a box divided into up to this many square cells, a diagonal in each: that many flues
CELL_RATIO_TOL = 0.2         # ... each cell this close to a square (long side / cells / short side - 1)
NOT_BOX_SIGNS = ("drain", "quadrant", "curved", "falls")   # a wet fixture's signs: never a flue
# the round's review (3): the box's own strokes say what it is. A furniture, structure (a column: 'S-COLS', 'KOLON'),
# sanitary, stair, door or window layer is never a flue; a flue or shaft word on the box's layer or written in or
# beside the box (``FLUE_TEXT_M``) on one of its plans is the evidence a stack needs (a box with a diagonal on layer
# '0' may be a column, a tall unit or a shaft: without the word it is left as read)
NOT_FLUE_ROLES = frozenset({"furniture", "structure", "sanitary", "stair", "door", "window", "glass"})
FLUE_WORDS = ("BACA", "BACALAR", "SAFT", "SAFTI", "SHAFT", "SHAFTS", "FLUE", "FLUES", "DUCT", "DUCTS", "KANAL",
              "VENT", "VENTS", "HAVALANDIRMA", "TESISAT", "SCHACHT", "SCHORNSTEIN", "KAMIN", "CHEMINEE", "CONDUIT",
              "GAINE", "RISER", "CHIMNEY", "DAVLUMBAZ")
FLUE_TEXT_M = 0.5
EDGE_RING_M = 0.03           # a stroke along the box's outline this close is one of the box's own strokes
STRUCTURE_WORDS = ("KOLON", "COLUMN", "STRUCT", "BETON", "BETONARME", "PERDE", "STUTZE", "POTEAU")
RULE = "reading.flue_stack"
CONFIDENCE = 0.8


def _box(f: dict) -> Optional[Polygon]:
    fp = f.get("footprint") or {}
    try:
        return Polygon(G.rotated_rectangle(fp["center"], fp["size"], float(fp.get("rotation_deg") or 0.0)))
    except (KeyError, TypeError, ValueError):
        return None


def _words(text) -> set:
    import re
    from wenart.sheets import titles as T
    return set(re.findall(r"[A-Z0-9]+", T.fold(str(text or ""))))


def flue_word(text) -> bool:
    """Whether a text or a layer name names a flue or a shaft (``FLUE_WORDS``, one word of it)."""
    return bool(_words(text) & set(FLUE_WORDS))


def candidate(f: dict) -> bool:
    """An untyped drawn piece of a flue's or shaft's size with none of a wet fixture's signs and no structure layer in
    its evidence (pure); the strokes decide the rest (``layout``)."""
    if f.get("type") != "unknown" or f.get("source") != "from_documents" or f.get("not_furniture"):
        return False
    s = f.get("drawn_signs") or {}
    if any(s.get(k) for k in NOT_BOX_SIGNS):
        return False
    if any((p.get("signs") or {}).get(k) for p in f.get("drawn_parts") or [] if isinstance(p, dict)
           for k in NOT_BOX_SIGNS):
        return False
    try:
        a, b = sorted(float(v) for v in f["footprint"]["size"][:2])
    except (KeyError, TypeError, ValueError):
        return False
    if not (SIDE_M[0] <= a and b <= SIDE_M[1] * CELLS_MAX and b <= CELLS_MAX * a * (1 + CELL_RATIO_TOL)):
        return False
    layers = " ".join(str(e.get("layer") or "") for e in f.get("evidence") or [] if isinstance(e, dict)).upper()
    return not any(w in layers for w in STRUCTURE_WORDS)


def _cells(box: Polygon) -> tuple[list, list]:
    """The square cells of a box along its long side and the dividers between them: ``([cell polygon], [LineString])``
    (one cell for a square box)."""
    pts = list(box.exterior.coords)[:4]
    e0, e1 = math.dist(pts[0], pts[1]), math.dist(pts[1], pts[2])
    if e1 > e0:
        pts = pts[1:] + pts[:1]
        e0, e1 = e1, e0
    n = max(1, int(round(e0 / max(e1, 1e-9))))
    if n > CELLS_MAX or abs(e0 / n / max(e1, 1e-9) - 1.0) > CELL_RATIO_TOL:
        return [], []
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = pts           # a-b the long side, b-c the short one

    def at(k):
        t = k / n
        return (ax + (bx - ax) * t, ay + (by - ay) * t), (dx + (cx - dx) * t, dy + (cy - dy) * t)
    cells, dividers = [], []
    for k in range(n):
        (p0, q0), (p1, q1) = at(k), at(k + 1)
        cells.append(Polygon([p0, p1, q1, q0]))
        if k:
            dividers.append(LineString([p0, q0]))
    return cells, dividers


def layout(f: dict, drawn) -> Optional[dict]:
    """What the drawing draws in and around the piece's box (pure): ``{"cells": n, "cross": bool, "layers": [the box's
    own strokes' layers]}`` when the box (``n`` square cells, ``CELLS_MAX`` at most) holds nothing but a diagonal in
    every cell and the dividers between them (``INNER_MAX`` strokes a cell at most, no arc); False when it draws more
    (a hatched column, a fixture, a unit's door); None without strokes."""
    if drawn is None:
        return None
    box = _box(f)
    if box is None:
        return None
    inner = box.buffer(-EDGE_IN_M, join_style=2)
    if inner.is_empty:
        return False
    cells, dividers = _cells(box)
    if not cells:
        return False
    segs = drawn.segments(inner)
    if not segs or len(segs) > INNER_MAX * len(cells) + 2 * len(dividers):
        return False
    diag_in = [0] * len(cells)
    cross = False
    for s in segs:
        hit = False
        for k, c in enumerate(cells):
            cp = list(c.exterior.coords)[:4]
            ds = (LineString([cp[0], cp[2]]), LineString([cp[1], cp[3]]))
            on = [all(d.distance(Point(q)) <= DIAG_OFF_M for q in (s["a"], s["b"])) for d in ds]
            if any(on):
                diag_in[k] |= 1 if on[0] else 2
                hit = True
                break
        if not hit and not any(all(d.distance(Point(q)) <= DIAG_OFF_M for q in (s["a"], s["b"])) for d in dividers):
            return False
    if not all(diag_in):
        return False
    cross = any(v == 3 for v in diag_in)
    if any(inner.contains(Point(a["center"])) for a in drawn.arcs(inner)):
        return False
    ring = box.buffer(EDGE_RING_M, join_style=2).difference(box.buffer(-EDGE_RING_M, join_style=2))
    layers = sorted({str(s.get("layer") or "") for s in drawn.segments(ring)} |
                    {str(s.get("layer") or "") for s in segs})
    return {"cells": len(cells), "cross": cross, "layers": layers}


def clean_box(f: dict, drawn) -> Optional[bool]:
    """True when the drawing draws nothing inside the piece's box but a diagonal in each of its cells (``layout``),
    False when it draws more, None without strokes."""
    got = layout(f, drawn)
    return None if got is None else bool(got)


def refused_layer(layers) -> Optional[str]:
    """The first of the box's own stroke layers whose role is never a flue's (``NOT_FLUE_ROLES``), or None."""
    from wenart.ingest.generic import layer_names as LN
    for lay in layers or []:
        try:
            roles = LN.layer_roles(str(lay or ""))
        except Exception:  # noqa: BLE001 - an unknown layer name says nothing
            roles = set()
        if roles & NOT_FLUE_ROLES or any(w in str(lay or "").upper() for w in STRUCTURE_WORDS):
            return str(lay)
    return None


def _evidence_word(f: dict, layers, texts) -> Optional[str]:
    """The flue or shaft word that names the box: on one of its own stroke layers, or in a text in it or within
    ``FLUE_TEXT_M`` of it (``texts``: ``[(text, (x, y))]`` of its level), or None."""
    for lay in layers or []:
        if flue_word(lay):
            return f"its layer '{lay}'"
    box = _box(f)
    if box is None:
        return None
    for text, q in texts or []:
        if flue_word(text) and box.distance(Point(q[:2])) <= FLUE_TEXT_M:
            return f"the word {text!r} by it"
    return None


def _region_of(b: dict) -> dict:
    return {p.get("level_id"): p.get("region_id") for d in b.get("documents") or [] for p in d.get("pages") or []
            if p.get("level_id")}


def _same(f: dict, g: dict) -> bool:
    try:
        if math.dist(f["footprint"]["center"][:2], g["footprint"]["center"][:2]) > SAME_M:
            return False
        a, b = sorted(float(v) for v in f["footprint"]["size"][:2]), sorted(float(v) for v in g["footprint"]["size"][:2])
    except (KeyError, TypeError, ValueError):
        return False
    return all(abs(x - y) <= SIZE_M for x, y in zip(a, b))


def stacks(b: dict, drawn_by_level: Optional[dict] = None, region: Optional[dict] = None,
           texts_by_level: Optional[dict] = None) -> list[dict]:
    """The flue and shaft stacks of the building (module docstring; pure). ``region``: ``{level id: the drawing (region)
    its plan comes from}`` (a copied storey shares its drawing's; default: the building's documents);
    ``texts_by_level``: ``{level id: [(text, (x, y))]}`` (building metres) for the flue words written by a box. A piece
    lying inside a bigger candidate box of its level (one cell of a twin flue read on its own) goes with that box."""
    region = region if region is not None else _region_of(b)
    drawn_by_level = drawn_by_level or {}
    texts_by_level = texts_by_level or {}
    elev = {lv.get("id"): float(lv.get("elevation") or 0.0) for lv in b.get("levels") or []}
    cands = [f for f in b.get("furniture") or [] if isinstance(f, dict) and candidate(f)]
    # a candidate inside a bigger one of its level is a part of it
    parts: dict = {}
    boxes = {f["id"]: _box(f) for f in cands}
    tops = []
    for f in sorted(cands, key=lambda x: -(boxes[x["id"]].area if boxes[x["id"]] is not None else 0.0)):
        bf = boxes[f["id"]]
        host = next((h for h in tops if h.get("level_id") == f.get("level_id") and bf is not None
                     and boxes[h["id"]] is not None and boxes[h["id"]].buffer(EDGE_IN_M).contains(bf)), None)
        if host is not None:
            parts.setdefault(host["id"], []).append(f)
        else:
            tops.append(f)
    groups: list[list[dict]] = []
    for f in sorted(tops, key=lambda x: str(x.get("id"))):
        g = next((g for g in groups if any(_same(f, h) for h in g)), None)
        if g is None:
            groups.append([f])
        else:
            g.append(f)
    out = []
    for g in groups:
        drawings = sorted({str(region.get(f.get("level_id")) or f.get("level_id")) for f in g})
        if len(drawings) < DRAWINGS_MIN:
            continue
        # stacked: on storeys of different heights (two plan parts of one storey are not a stack)
        heights = {round(float(elev.get(f.get("level_id"), 0.0)), 2) for f in g}
        if len(heights) < DRAWINGS_MIN:
            continue
        # the drawing must show a box with a diagonal in each cell and nothing else in it, on every drawing that has
        # strokes, never on a furniture, structure or sanitary layer, and a flue word must name it
        verdicts = []
        for f in g:
            v = layout(f, drawn_by_level.get(f.get("level_id")))
            if v is not None:
                verdicts.append(v)
        if not verdicts or not all(verdicts) or len({v["cells"] for v in verdicts}) != 1:
            continue
        layers = sorted({lay for v in verdicts for lay in v["layers"]})
        if refused_layer(layers):
            continue
        word = next((w for w in (_evidence_word(f, layers, texts_by_level.get(f.get("level_id"))) for f in g) if w),
                    None)
        if word is None:
            continue
        cells = verdicts[0]["cells"]
        cross = any(v["cross"] for v in verdicts) or any((f.get("drawn_signs") or {}).get("cross") for f in g)
        a, c = sorted(float(v) for v in g[0]["footprint"]["size"][:2])
        kind = "shaft" if cross or (cells == 1 and c > 0.6) else "flue"
        levels = sorted({f.get("level_id") for f in g}, key=lambda lid: next(
            (k for k, lv in enumerate(b.get("levels") or []) if lv.get("id") == lid), 0))
        cx = sum(float(f["footprint"]["center"][0]) for f in g) / len(g)
        cy = sum(float(f["footprint"]["center"][1]) for f in g) / len(g)
        pieces = sorted({f["id"] for f in g} | {p["id"] for f in g for p in parts.get(f["id"], [])})
        out.append({"id": f"fs_{len(out) + 1:03d}", "kind": kind, "cells": cells, "levels": levels,
                    "center": [round(cx, 4), round(cy, 4)], "size": [round(c, 4), round(a, 4)],
                    "rotation_deg": float(g[0]["footprint"].get("rotation_deg") or 0.0),
                    "pieces": pieces, "drawings": drawings, "named_by": word, "layers": layers, "method": "vector",
                    "confidence": CONFIDENCE, "rule": RULE,
                    "evidence": [dict(e, level_id=f.get("level_id")) for f in g[:4]
                                 for e in (f.get("evidence") or [])[:1] if isinstance(e, dict)]})
    return out


def _regions(works: dict, build) -> dict:
    """``{level id: region id}``: the drawing each level's plan comes from (its work's record; a level no work draws
    takes the level it copies, ``typical_of`` / ``base_level_id``; else the documents' pages; else itself)."""
    out: dict = {}
    for w in list((works or {}).values()) + list(getattr(build, "generic", []) or []):
        ex, rec = getattr(w, "extraction", None), getattr(w, "record", None)
        lid = getattr(ex, "level_id", None) or getattr(rec, "level_id", None)
        rid = getattr(rec, "region_id", None)
        if lid and rid and lid not in out:
            out[lid] = rid
    docs = _region_of(build.building)
    for lv in build.building.get("levels") or []:
        lid = lv.get("id")
        if lid in out:
            continue
        src = lv.get("typical_of") or lv.get("base_level_id")
        out[lid] = out.get(src) or docs.get(lid) or lid
    return out


def _drawn(works: dict, build) -> dict:
    from wenart.ingest.drawn_strokes import Drawn
    out: dict = {}
    seen = set()
    for w in list((works or {}).values()) + list(getattr(build, "generic", []) or []):
        if id(w) in seen:
            continue
        seen.add(id(w))
        ex = getattr(w, "extraction", None)
        lid = getattr(ex, "level_id", None)
        if ex is None or lid is None or lid in out or getattr(ex, "transform_to_building", None) is None:
            continue
        d = Drawn.of(ex)
        if d is not None:
            out[lid] = d
    # a copied storey reads the strokes of a level of its drawing
    region = _regions(works, build)
    by_region: dict = {}
    for lid, d in out.items():
        by_region.setdefault(region.get(lid), d)
    for lv in build.building.get("levels") or []:
        lid = lv.get("id")
        if lid not in out and region.get(lid) in by_region:
            out[lid] = by_region[region.get(lid)]
    return out


def _texts(works: dict, build) -> dict:
    """``{level id: [(text, (x, y))]}``: each level's drawn texts in building metres (a copied storey reads the texts
    of a level of its drawing)."""
    from wenart import geometry as _G
    out: dict = {}
    seen = set()
    for w in list((works or {}).values()) + list(getattr(build, "generic", []) or []):
        if id(w) in seen:
            continue
        seen.add(id(w))
        ex = getattr(w, "extraction", None)
        lid = getattr(ex, "level_id", None)
        m6 = getattr(ex, "transform_to_building", None)
        if ex is None or lid is None or lid in out or m6 is None:
            continue
        rows = []
        for t in getattr(ex, "texts", None) or []:
            if not getattr(t, "text", None):
                continue
            p = _G.box_center(t.box) if getattr(t, "box", None) else getattr(t, "start", None)
            if p is not None:
                rows.append((str(t.text), _G.apply_affine(m6, p)))
        out[lid] = rows
    region = _regions(works, build)
    by_region: dict = {}
    for lid, rows in out.items():
        by_region.setdefault(region.get(lid), rows)
    for lv in build.building.get("levels") or []:
        lid = lv.get("id")
        if lid not in out and region.get(lid) in by_region:
            out[lid] = by_region[region.get(lid)]
    return out


def apply(build, works: dict) -> list[dict]:
    """``stacks`` on the pipeline's building; the pieces recorded as not furniture; logged. Returns the stacks."""
    b = build.building
    try:
        found = stacks(b, _drawn(works, build), _regions(works, build), _texts(works, build))
    except Exception as exc:  # noqa: BLE001 - logged: the pieces stay as read
        build.warn(f"flue stacks not read ({type(exc).__name__}: {exc})")
        return []
    if not found:
        return []
    by_id = {f["id"]: f for f in b.get("furniture") or [] if isinstance(f, dict)}
    for s in found:
        drawn_as = ("its two diagonals" if s["kind"] == "shaft" else
                    f"{s['cells']} square cells, a diagonal in each" if s.get("cells", 1) > 1 else "a diagonal")
        why = (f"a {s['kind']} stack{' of ' + str(s['cells']) + ' flues' if s.get('cells', 1) > 1 else ''}: a "
               f"{s['size'][0]:.2f} x {s['size'][1]:.2f} m box drawn with {drawn_as} and nothing else in it, named "
               f"by {s['named_by']}, at the same place on {len(s['drawings'])} drawings ({', '.join(s['drawings'])}; "
               f"levels {', '.join(s['levels'])}): no furniture ({s['id']}, rule {RULE})")
        for pid in s["pieces"]:
            f = by_id.get(pid)
            if f is None:
                continue
            f.update(not_furniture=True, build=False, not_built_reason=why, flue_stack=s["id"])
        build.warn(f"{s['id']}: {why}; pieces {', '.join(s['pieces'])}")
    b["flue_stacks"] = found
    return found
