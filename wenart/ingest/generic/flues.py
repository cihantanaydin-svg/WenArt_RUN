"""Drawn flues and shafts (30 Nov 2026, audit rule R29, round 5c-B, B6; lesson UL591).

What: ``stacks(building, drawn_by_level)`` (pure) finds the flue and shaft stacks a plan set draws: a small box drawn as
four sides with one diagonal (a flue, a vent duct: Turkish 'baca') or both (a shaft), an untyped drawn piece of the
reading, standing at the same place (centre within ``SAME_M``, sizes within ``SIZE_M``) on plans of at least
``DRAWINGS_MIN`` different drawings (a copied storey counts with the drawing it copies). The box holds nothing else
the drawing draws: at most ``INNER_MAX`` straight strokes inside it, every one on its diagonals, and no arc or circle
(the reader's strokes, ``wenart.ingest.drawn_strokes``). ``apply(build, works)`` writes them to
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
INNER_MAX = 4                # straight strokes inside the box (its diagonals, maybe each in two pieces)
DIAG_OFF_M = 0.04            # a stroke inside the box lies on one of its diagonals this close (both ends)
EDGE_IN_M = 0.03             # the box shrunk by this much: what lies inside it
NOT_BOX_SIGNS = ("drain", "quadrant", "curved", "falls")   # a wet fixture's signs: never a flue
STRUCTURE_WORDS = ("KOLON", "COLUMN", "STRUCT", "BETON", "BETONARME", "PERDE", "STUTZE", "POTEAU")
RULE = "reading.flue_stack"
CONFIDENCE = 0.8


def _box(f: dict) -> Optional[Polygon]:
    fp = f.get("footprint") or {}
    try:
        return Polygon(G.rotated_rectangle(fp["center"], fp["size"], float(fp.get("rotation_deg") or 0.0)))
    except (KeyError, TypeError, ValueError):
        return None


def candidate(f: dict) -> bool:
    """An untyped drawn piece drawn as a box with a diagonal (``drawn_signs``: one diagonal or a cross) and none of a
    wet fixture's signs, of a flue's or shaft's size (pure)."""
    if f.get("type") != "unknown" or f.get("source") != "from_documents" or f.get("not_furniture"):
        return False
    s = f.get("drawn_signs") or {}
    if not (s.get("diagonal") or s.get("cross")) or any(s.get(k) for k in NOT_BOX_SIGNS):
        return False
    if any((p.get("signs") or {}).get(k) for p in f.get("drawn_parts") or [] if isinstance(p, dict)
           for k in NOT_BOX_SIGNS):
        return False
    try:
        a, b = sorted(float(v) for v in f["footprint"]["size"][:2])
    except (KeyError, TypeError, ValueError):
        return False
    if not (SIDE_M[0] <= a and b <= SIDE_M[1]):
        return False
    layers = " ".join(str(e.get("layer") or "") for e in f.get("evidence") or [] if isinstance(e, dict)).upper()
    return not any(w in layers for w in STRUCTURE_WORDS)


def clean_box(f: dict, drawn) -> Optional[bool]:
    """True when the drawing draws nothing inside the piece's box but its diagonals (``INNER_MAX`` straight strokes at
    most, each on a diagonal; no arc), False when it draws more (a hatched column, a fixture), None without strokes."""
    if drawn is None:
        return None
    box = _box(f)
    if box is None:
        return None
    inner = box.buffer(-EDGE_IN_M, join_style=2)
    if inner.is_empty:
        return False
    corners = list(box.exterior.coords)[:4]
    diagonals = (LineString([corners[0], corners[2]]), LineString([corners[1], corners[3]]))
    segs = [s for s in drawn.segments(inner)]
    if len(segs) > INNER_MAX:
        return False
    for s in segs:
        if not any(all(d.distance(Point(q)) <= DIAG_OFF_M for q in (s["a"], s["b"])) for d in diagonals):
            return False
    if any(inner.contains(Point(a["center"])) for a in drawn.arcs(inner)):
        return False
    return bool(segs)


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


def stacks(b: dict, drawn_by_level: Optional[dict] = None, region: Optional[dict] = None) -> list[dict]:
    """The flue and shaft stacks of the building (module docstring; pure). ``region``: ``{level id: the drawing (region)
    its plan comes from}`` (a copied storey shares its drawing's; default: the building's documents)."""
    region = region if region is not None else _region_of(b)
    drawn_by_level = drawn_by_level or {}
    elev = {lv.get("id"): float(lv.get("elevation") or 0.0) for lv in b.get("levels") or []}
    cands = [f for f in b.get("furniture") or [] if isinstance(f, dict) and candidate(f)]
    groups: list[list[dict]] = []
    for f in sorted(cands, key=lambda x: str(x.get("id"))):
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
        # the drawing must show a box with its diagonal and nothing else in it, on every drawing that has strokes
        verdicts = []
        for f in g:
            v = clean_box(f, drawn_by_level.get(f.get("level_id")))
            if v is not None:
                verdicts.append(v)
        if not verdicts or not all(verdicts):
            continue
        cross = any((f.get("drawn_signs") or {}).get("cross") for f in g)
        a, c = sorted(float(v) for v in g[0]["footprint"]["size"][:2])
        kind = "shaft" if cross or c > 0.6 else "flue"
        levels = sorted({f.get("level_id") for f in g}, key=lambda lid: next(
            (k for k, lv in enumerate(b.get("levels") or []) if lv.get("id") == lid), 0))
        cx = sum(float(f["footprint"]["center"][0]) for f in g) / len(g)
        cy = sum(float(f["footprint"]["center"][1]) for f in g) / len(g)
        out.append({"id": f"fs_{len(out) + 1:03d}", "kind": kind, "levels": levels,
                    "center": [round(cx, 4), round(cy, 4)], "size": [round(c, 4), round(a, 4)],
                    "rotation_deg": float(g[0]["footprint"].get("rotation_deg") or 0.0),
                    "pieces": sorted(f["id"] for f in g), "drawings": drawings, "method": "vector",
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


def apply(build, works: dict) -> list[dict]:
    """``stacks`` on the pipeline's building; the pieces recorded as not furniture; logged. Returns the stacks."""
    b = build.building
    try:
        found = stacks(b, _drawn(works, build), _regions(works, build))
    except Exception as exc:  # noqa: BLE001 - logged: the pieces stay as read
        build.warn(f"flue stacks not read ({type(exc).__name__}: {exc})")
        return []
    if not found:
        return []
    by_id = {f["id"]: f for f in b.get("furniture") or [] if isinstance(f, dict)}
    for s in found:
        why = (f"a {s['kind']} stack: a {s['size'][0]:.2f} x {s['size'][1]:.2f} m box drawn with "
               f"{'its two diagonals' if s['kind'] == 'shaft' and any((by_id[p].get('drawn_signs') or {}).get('cross') for p in s['pieces']) else 'a diagonal'} "
               f"and nothing else in it, at the same place on {len(s['drawings'])} drawings "
               f"({', '.join(s['drawings'])}; levels {', '.join(s['levels'])}): no furniture ({s['id']}, rule {RULE})")
        for pid in s["pieces"]:
            f = by_id.get(pid)
            if f is None:
                continue
            f.update(not_furniture=True, build=False, not_built_reason=why, flue_stack=s["id"])
        build.warn(f"{s['id']}: {why}; pieces {', '.join(s['pieces'])}")
    b["flue_stacks"] = found
    return found
