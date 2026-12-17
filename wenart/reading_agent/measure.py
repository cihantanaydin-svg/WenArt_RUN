"""The reader's instrument (command ``measure``): pure code over the drawing and the draft.

What: ``measure(src, what, at, to=None)`` answers one question about drawn things named by id (or by a pixel box on a packet image):

| what | answer |
|---|---|
| ``distance`` | the distance of two things in metres: centres, and the nearest points of their outlines |
| ``area`` | the area of a closed outline in m2 (a room's polygon, a closed polyline of the drawing, a region's box) and the area texts inside it |
| ``text`` | the texts of the drawing at a place or in a region: id, string, layer, height, the elevation mark a text reads |
| ``layers`` | the layers of the entities at a place: name, what the name means, number of entities, entity ids, and the dxf types |
| ``zoom`` | a zoomed crop of a place or a region, written into the packet's ``images/`` (a packet image: a pixel box on it resolves) |
| ``lines`` | the line sets at a place with the draft's roles, deciders and margins, and the walls the reading built there |
| ``elevation`` | round S13: for an elevation id (``es_...``) its numbers, the level marks that print them and their building heights; for a view or a region the view tables; for a pixel box on a view's picture the horizontal drawn lines in it (z printed and building, the mark that prints it); for a level the drawn storey line nearest its floor in every view |

Why: an image is not always enough to decide a wall from a notation or a floor mark from a dimension; the reader asks the drawing.
Pure measurement: nothing here decides, edits or calls a model; the numbers are those the verifier uses.

How: ``Source.resolve`` turns ids into drawn things; distances are in the building's metres where the level has a frame, else in
DXF units times the region's metres per unit; texts, layers and zooms read the drawing's DXF through ``wenart.read_bakeoff.render``.
"""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Optional

from wenart.read_bakeoff import readings as RD
from wenart.read_bakeoff import render as RN
from wenart.reading_agent import images as IM
from wenart.reading_agent import params
from wenart.reading_agent.source import ResolveError, Source, Thing, poly_area, write_json

AREA_TEXT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:m2|m²|M2|M²|sqm)\b")
WHATS = ("distance", "area", "text", "layers", "zoom", "lines", "elevation")


def r3(v):
    return None if v is None else round(float(v), 3)


def thing_box(t: Thing, reach_m: float) -> Optional[tuple]:
    """The DXF box a thing stands for: its own where it has extent, else a square of ``reach_m`` around its place."""
    if t.box and (t.box[2] - t.box[0] > 0 or t.box[3] - t.box[1] > 0):
        return tuple(t.box)
    c = t.centre()
    if c is None:
        return None
    h = reach_m / (t.mpu or 0.01)
    return (c[0] - h, c[1] - h, c[0] + h, c[1] + h)


def _geom(t: Thing):
    from shapely.geometry import LineString, Point, Polygon

    pts = t.bpoints or t.points
    if not pts:
        return None
    if len(pts) == 1:
        return Point(pts[0])
    if t.closed and len(pts) >= 3:
        g = Polygon(pts)
        return g if g.is_valid else g.buffer(0)
    return LineString(pts)


def distance(src: Source, a: Thing, b: Thing) -> dict:
    out = {"what": "distance", "at": a.brief(), "to": b.brief()}
    centre = src.metres_between(a, b)
    if centre is None:
        out["error"] = "the two things are not comparable (no frame in common: different drawings, or a region without a frame)"
        return out
    out["centre_distance_m"] = r3(centre)
    ga, gb = (_geom(a), _geom(b)) if (a.bpoints and b.bpoints) else (None, None)
    if ga is not None and gb is not None:
        out["nearest_m"] = r3(ga.distance(gb))
        out["same_level"] = a.level == b.level
    elif a.points and b.points and a.file == b.file and (a.mpu or b.mpu):
        from shapely.geometry import LineString, Point

        def g(t):
            return Point(t.points[0]) if len(t.points) == 1 else LineString(t.points)
        out["nearest_m"] = r3(g(a).distance(g(b)) * float(a.mpu or b.mpu))
    return out


def area(src: Source, t: Thing, p: dict) -> dict:
    out = {"what": "area", "at": t.brief()}
    if t.kind in ("room", "region", "level", "image_box") or (t.closed and t.points):
        if t.bpoints and t.closed and len(t.bpoints) >= 3:
            out["area_m2"] = r3(poly_area(t.bpoints))
            out["source"] = "the outline in the building's metres"
        elif t.box and t.mpu:
            out["area_m2"] = r3((t.box[2] - t.box[0]) * (t.box[3] - t.box[1]) * t.mpu ** 2)
            out["source"] = "the box of the thing"
        if t.kind == "room":
            out["room_area_m2"] = t.data.get("area_computed")
            out["area_label_m2"] = t.data.get("area_label")
    elif t.kind in ("entity", "text") and t.handles:
        doc = next((d for f, d in src.docs() if f == t.file), None)
        e = doc.doc.entitydb.get(t.handles[0]) if doc else None
        for xs, ys in (RN._polylines_of(e) if e is not None else []):
            if len(xs) >= 4 and math.hypot(xs[0] - xs[-1], ys[0] - ys[-1]) < 1e-6 * max(1.0, abs(xs[0])):
                out["area_m2"] = r3(poly_area(list(zip(xs, ys))) * float(t.mpu or 0) ** 2) if t.mpu else None
                out["source"] = "the closed outline of the entity"
                break
    if "area_m2" not in out:
        out["error"] = f"{t.id} is no closed outline (a room, a region, a closed polyline or a pixel box)"
        return out
    box = thing_box(t, 0.0)
    texts = src.texts_in(t.file, box) if box and t.file else []
    found = []
    for x in texts:
        m = AREA_TEXT_RE.search(x["text"])
        if m:
            found.append({"id": x["id"], "text": x["text"], "value_m2": float(m.group(1).replace(",", "."))})
    out["area_texts"] = found[:p["texts_max"]]
    return out


def text(src: Source, t: Thing, p: dict) -> dict:
    box = thing_box(t, p["reach_m"])
    rows = src.texts_in(t.file, box, limit=p["texts_max"]) if box and t.file else []
    for r in rows:
        mk = RD.mark_of(r["text"])
        if mk is not None:
            r["reads_as_elevation_m"] = mk
    return {"what": "text", "at": t.brief(), "reach_m": p["reach_m"] if not t.box or t.kind not in ("region", "image_box") else 0.0,
            "count": len(rows), "texts": rows}


def layers(src: Source, t: Thing, p: dict) -> dict:
    from wenart.ingest.generic import layer_names as LN

    box = thing_box(t, p["reach_m"])
    doc = src.doc(t.file)
    if doc is None or box is None:
        return {"what": "layers", "at": t.brief(), "error": "no drawing at this place"}
    by: dict = {}
    for e, b in doc.index:
        if not RN.intersects(b, box):
            continue
        try:
            layer = str(e.dxf.layer)
        except Exception:  # noqa: BLE001
            layer = ""
        row = by.setdefault(layer, {"layer": layer, "name_means": LN.name_role(layer), "entities": 0, "types": {}, "ids": []})
        row["entities"] += 1
        row["types"][e.dxftype()] = row["types"].get(e.dxftype(), 0) + 1
        if len(row["ids"]) < 6:
            row["ids"].append(f"{e.dxftype()}:{e.dxf.handle}")
    rows = sorted(by.values(), key=lambda r: (-r["entities"], r["layer"]))
    return {"what": "layers", "at": t.brief(), "layers": rows[:p["things_max"]], "layer_count": len(rows)}


def lines(src: Source, t: Thing, p: dict) -> dict:
    out = {"what": "lines", "at": t.brief()}
    lid = t.level
    if not lid or not t.bpoints:
        out["error"] = f"{t.id} has no level frame: line sets are listed for things of a level"
        return out
    reach = p["line_reach_m"]
    near = src.things_in(t, reach, limit=p["things_max"] * 3)
    ls_rows, wall_rows = [], []
    for n in near:
        if n["kind"] == "line_set":
            ls = next(x for x in src.line_sets(lid) if x["id"] == n["id"])
            ls_rows.append({"id": ls["id"], "layer": ls.get("layer"), "role": ls.get("role"), "rule": ls.get("rule"),
                            "decided_by": ls.get("decided_by"), "margin": r3(ls.get("margin")),
                            "rule_confidence": ls.get("rule_confidence"), "distance_m": n["distance_m"]})
        elif n["kind"] == "wall":
            w = src.walls[n["id"]]
            wall_rows.append({"id": w["id"], "thickness_m": w.get("thickness"), "status": w.get("status"),
                              "inferred": any(e.get("method") == "inferred" for e in w.get("evidence") or []),
                              "distance_m": n["distance_m"]})
    out["line_sets"] = ls_rows[:p["things_max"]]
    out["walls"] = wall_rows[:p["things_max"]]
    if not src.decisions(lid):
        out["note"] = "this reading holds no decisions (a stored reading): the built walls are the draft's roles"
    return out


def zoom(src: Source, t: Thing, to: Optional[Thing], packet: Path, p: dict) -> dict:
    box = thing_box(t, max(p["reach_m"], 2.0))
    if box is None or not t.file:
        return {"what": "zoom", "at": t.brief(), "error": "nothing to draw at this place"}
    if to is not None:
        bb = thing_box(to, max(p["reach_m"], 2.0))
        if bb is not None and to.file == t.file:
            box = (min(box[0], bb[0]), min(box[1], bb[1]), max(box[2], bb[2]), max(box[3], bb[3]))
    if t.kind not in ("region", "image_box"):
        pad = p["zoom_pad_m"] / (t.mpu or 0.01)
        box = (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)
    n = 1 + sum(1 for k in src.images if k.startswith("zoom-"))
    name = f"zoom-{n:03d}"
    im = IM.Imager(src, packet, p)
    im.manifest = dict(src.images)
    c = t.centre()
    rings = [(c[0], c[1], p["ring_m"] / (t.mpu or 0.01))] if c and t.kind not in ("region", "image_box") else []
    e = im.draw(name, t.file, box, text=f"zoom {n}: {t.id}" + (f" and {to.id}" if to else ""), region=t.region, level=t.level,
                handles=t.handles[:40], rings=rings)
    if e is None:
        return {"what": "zoom", "at": t.brief(), "error": "the window could not be drawn"}
    src.images[name] = e
    write_json(Path(packet) / "images.json", src.images)
    return {"what": "zoom", "at": t.brief(), "image": e["path"], "name": name, "size": e["size"],
            "window_m": [r3((box[2] - box[0]) * (t.mpu or 0)), r3((box[3] - box[1]) * (t.mpu or 0))]}


def measure(src: Source, what: str, at: str, to: Optional[str] = None, packet: Optional[Path] = None) -> dict:
    """One measurement (the module docstring); a bad id or an impossible question gives ``{"error": ...}``, never a guess."""
    p = params()
    if what not in WHATS:
        return {"error": f"--what is one of {', '.join(WHATS)}"}
    try:
        a = src.resolve(at)
        b = src.resolve(to) if to else None
    except ResolveError as exc:
        return {"what": what, "error": str(exc)}
    if what == "distance":
        return distance(src, a, b) if b is not None else {"what": what, "error": "distance needs --to"}
    if what == "area":
        return area(src, a, p)
    if what == "text":
        return text(src, a, p)
    if what == "layers":
        return layers(src, a, p)
    if what == "lines":
        return lines(src, a, p)
    if what == "elevation":
        from wenart.reading_agent import shape as SH

        try:
            return SH.measure_elevation(src, a, p)
        except ResolveError as exc:
            return {"what": what, "error": str(exc)}
    return zoom(src, a, b, Path(packet or src.packet or "."), p)
