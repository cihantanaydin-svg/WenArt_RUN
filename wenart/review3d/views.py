"""The views of ``python -m wenart.review3d views`` (module docstring of ``wenart.review3d``).

Geometry rule of every pair: the model and the drawing are drawn at the same pixels per metre with the same frame, so
a point of the drawing and the same point of the model lie on the same pixel of the two pictures. A plan pair shares
the building frame (plan up = north), a facade or section pair shares ``u`` (the viewer's right, ``(-n_y, n_x)``) and the
height, shifted by the drawing's datum (``resolve_datum`` of RC19: printed z = built z + datum).
"""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from wenart.review3d import build as RB

REPO = Path(__file__).resolve().parents[2]
MAX_SIDE = 1600
SAMPLES = 16
CUT_M = 1.2               # a plan is cut 1.2 m over the floor (through the window openings, over the sills)
SIDES = ("north", "east", "south", "west")
BIRD_AZIMUTHS = (45.0, 225.0)
ROOF_ALLOW_M = 4.0
LABEL_RGB = (200, 30, 120)
LEVEL_RGB = (0, 140, 200)


# ----------------------------------------------------------------------------------------------- pure: the records
def level_of(building: dict, level_id: str) -> dict:
    return next((lv for lv in building.get("levels") or [] if lv.get("id") == level_id), {})


def centroid(poly) -> Optional[tuple]:
    pts = [p for p in poly or [] if p is not None and len(p) >= 2]
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None


def stairs_of(building: dict, level_id: Optional[str] = None) -> list:
    """The built stairs: furniture pieces of type ``stair`` (``{"id", "level_id", "at": [x, y]}``)."""
    out = []
    for f in building.get("furniture") or []:
        if str(f.get("type")) in ("stair", "stairs") and (level_id is None or f.get("level_id") == level_id):
            c = (f.get("footprint") or {}).get("center")
            out.append({"id": f.get("id"), "level_id": f.get("level_id"), "at": list(c) if c else None})
    return out


def visible_ids(building: dict, kind: str, level_id: Optional[str] = None, facade: Optional[dict] = None,
                drawn: Optional[dict] = None) -> dict:
    """The ids of the reading an edit could point at, that a view shows (pure). A storey view: its level, rooms,
    openings, stairs, slab, outdoor spaces and site areas. A facade or section view: the levels, the openings and
    balconies of ``facade`` (RC19 ``project_built``) and the ids of the drawn elevation record ``drawn``
    (``es_*``: storey lines, silhouette, openings, balconies, roof, parapet, ground)."""
    ids: dict = {}
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    if kind == "storey":
        ids["levels"] = [level_id]
        ids["rooms"] = [r["id"] for r in building.get("rooms") or [] if r.get("level_id") == level_id]
        ids["openings"] = [o["id"] for o in building.get("openings") or [] if o.get("level_id") == level_id]
        ids["stairs"] = [s["id"] for s in stairs_of(building, level_id)]
        ids["slabs"] = [s["id"] for s in building.get("slabs") or [] if s.get("above_level_id") == level_id]
        ids["outdoor_spaces"] = [s.get("id") for s in site.get("outdoor_spaces") or [] if s.get("level_id") == level_id]
        ids["site_areas"] = [a.get("id") for a in site.get("areas") or [] if a.get("level_id") == level_id]
    elif kind in ("facade", "section"):
        ids["levels"] = [r["level"] for r in (facade or {}).get("rows") or []] or [lv["id"] for lv in building.get("levels") or []]
        ids["openings"] = [o["id"] for o in (facade or {}).get("openings") or []]
        ids["outdoor_spaces"] = [b["id"] for b in (facade or {}).get("balconies") or [] if b.get("id")]
        if kind == "section":
            ids["stairs"] = [s["id"] for s in stairs_of(building)]
        if drawn:
            feats = [r["id"] for k in ("storey_lines", "silhouette", "openings", "balconies") for r in drawn.get(k) or []
                     if isinstance(r, dict) and r.get("id")]
            feats += [drawn[k]["id"] for k in ("roof", "parapet", "ground") if isinstance(drawn.get(k), dict) and drawn[k].get("id")]
            ids["elevation_features"] = feats
    else:
        ids["levels"] = [lv["id"] for lv in building.get("levels") or []]
    return {k: [x for x in v if x] for k, v in ids.items()}


def draft_ids(draft: dict, level_id: str, images: Optional[dict] = None, packet: Optional[Path] = None) -> dict:
    """The reading-agent packet's ids of a level (``draft.json``, pure): its base region, line sets (``ls_*``), the gaps
    typed with low margin (``gp_*``), the draft's stairs and walls, and the packet's crop image of the region (``images.json``)."""
    lv = next((x for x in draft.get("levels") or [] if x.get("id") == level_id), {})
    per = (draft.get("per_level") or {}).get(level_id) or {}
    ls = per.get("line_sets") or {}
    region = lv.get("base_region") or lv.get("region")
    out = {"regions": [region] if region else [],
           "line_sets": [r["id"] for r in (ls.get("line_sets") or []) if isinstance(r, dict) and r.get("id")] if isinstance(ls, dict) else [],
           "gaps": [g.get("id") for g in per.get("gaps_low") or [] if isinstance(g, dict) and g.get("id")],
           "stairs_draft": [s.get("id") for s in draft.get("stairs") or [] if s.get("level") == level_id or s.get("from") == level_id],
           "walls": [w[0] for w in (per.get("walls") or {}).get("walls") or []]}
    img = (images or {}).get(f"region-{region}") if region else None
    if img and packet is not None:
        out["packet_region_image"] = str(Path(packet) / img["path"])
    return out


def view_record(vid: str, kind: str, images: dict, px_per_m: Optional[float], ids: dict, *, level: Optional[str] = None,
                side: Optional[str] = None, region_id: Optional[str] = None, source: Optional[dict] = None,
                frame: Optional[dict] = None, notes=()) -> dict:
    """One record of ``views.json`` (pure). ``images`` maps a name (``model``, ``drawing``, ``side_by_side``,
    ``overlay``, ``labelled``) to a path; ``px_per_m`` the pictures' scale (the model's and the drawing's are the same)."""
    rec = {"id": vid, "kind": kind, "level": level, "side": side, "images": {k: v for k, v in images.items() if v},
           "px_per_m": None if px_per_m is None else round(float(px_per_m), 3),
           "m_per_px": None if not px_per_m else round(1.0 / float(px_per_m), 5),
           "region_id": region_id, "source": source or {}, "frame": frame or {}, "ids": ids, "notes": list(notes)}
    return rec


# ---------------------------------------------------------------------------------------------- the drawings (CPU)
def font(size: int, bold: bool = False):
    from wenart.audit import plan_vs_model as PV

    return PV._font(size, bold)


def save_jpg(img, path: Path, quality: int = 88) -> str:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(path, quality=quality)
    return str(path)


def caption(img, text: str, sub: str = ""):
    """``img`` with a dark strip on top: a title and a second line."""
    from PIL import Image, ImageDraw

    h = 44 if sub else 28
    out = Image.new("RGB", (img.width, img.height + h), (30, 30, 30))
    out.paste(img.convert("RGB"), (0, h))
    dr = ImageDraw.Draw(out)
    dr.text((8, 4), text, font=font(17, True), fill=(255, 255, 255))
    if sub:
        dr.text((8, 26), sub[:200], font=font(12), fill=(225, 225, 225))
    return out


SHEET_MAX_W = 2200         # a side-by-side picture is at most this wide (a vision model reads about 1500 px): the model, drawing
                           # and overlay pictures of a view are kept at full size beside it


def side_by_side(left, right, gap: int = 12):
    from PIL import Image

    h = max(left.height, right.height)
    out = Image.new("RGB", (left.width + right.width + gap, h), (255, 255, 255))
    out.paste(left, (0, 0))
    out.paste(right, (left.width + gap, 0))
    if out.width > SHEET_MAX_W:
        out = out.resize((SHEET_MAX_W, int(out.height * SHEET_MAX_W / out.width)), Image.LANCZOS)
    return out


def scale_bar(img, px_per_m: float, at=None):
    """A scale bar (a round number of metres) in the lower left corner of ``img`` (in place)."""
    from PIL import ImageDraw

    dr = ImageDraw.Draw(img)
    metres = next((m for m in (1, 2, 5, 10, 20, 50, 100) if m * px_per_m >= 80), 100)
    x0, y = (at or (20, img.height - 24))
    dr.rectangle((x0 - 4, y - 18, x0 + metres * px_per_m + 4, y + 8), fill=(255, 255, 255))
    dr.line((x0, y, x0 + metres * px_per_m, y), fill=(0, 0, 0), width=3)
    dr.text((x0, y - 16), f"{metres} m", font=font(13, True), fill=(0, 0, 0))


def overlay(model, plan, px_per_m: Optional[float] = None):
    """The drawing's dark lines over the model (grey), in one colour."""
    from PIL import Image, ImageEnhance

    plan = plan.convert("L").resize(model.size)
    base = ImageEnhance.Brightness(model.convert("L").convert("RGB")).enhance(1.15)
    ink = plan.point(lambda v: 255 if v < 150 else 0)
    out = Image.composite(Image.new("RGB", model.size, LABEL_RGB), base, ink.point(lambda v: int(v * 0.85)))
    return out


def label_plan(model, building: dict, level_id: str, frame_expanded, px_per_m: float):
    """A copy of the model's plan with the ids an edit could point at: rooms, openings, stairs, outdoor spaces."""
    from PIL import ImageDraw

    img = model.convert("RGB").copy()
    dr = ImageDraw.Draw(img)
    x0, _y0, _x1, y1 = frame_expanded

    def px(p):
        return ((p[0] - x0) * px_per_m, (y1 - p[1]) * px_per_m)

    def tag(p, text, size, rgb):
        dr.text(px(p), text, font=font(size, True), fill=rgb, anchor="mm", stroke_width=2, stroke_fill=(255, 255, 255))

    for r in building.get("rooms") or []:
        c = centroid(r.get("polygon"))
        if r.get("level_id") == level_id and c:
            tag(c, str(r["id"]), 11, LABEL_RGB)
    for o in building.get("openings") or []:
        if o.get("level_id") == level_id and o.get("center"):
            tag(o["center"], str(o["id"]), 9, (0, 90, 200))
    for s in stairs_of(building, level_id):
        if s["at"]:
            tag(s["at"], str(s["id"]), 12, (0, 130, 60))
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    for s in site.get("outdoor_spaces") or []:
        c = centroid(s.get("polygon"))
        if s.get("level_id") == level_id and c:
            tag(c, str(s.get("id")), 12, (150, 90, 0))
    dr.text((10, 8), f"{level_id}  {level_of(building, level_id).get('label') or ''}", font=font(20, True),
            fill=(0, 0, 0), stroke_width=3, stroke_fill=(255, 255, 255))
    return img


def level_lines(img, built_levels: list, z_hi: float, px_per_m: float, pad: int, *, x_from: int = 0, rgb=LEVEL_RGB):
    """Horizontal lines at each level's floor on a facade or section picture (in place): ``built_levels`` rows of
    ``{"id", "floor"}``; the picture's top row is at ``z_hi``."""
    from PIL import ImageDraw

    dr = ImageDraw.Draw(img)
    for lv in built_levels:
        y = pad + (z_hi - lv["floor"]) * px_per_m
        if 0 <= y < img.height:
            dr.line((x_from, y, img.width, y), fill=rgb, width=1)
            dr.text((x_from + 6, y - 14), f"{lv['id']} {lv['floor']:.2f}", font=font(12, True), fill=rgb,
                    stroke_width=2, stroke_fill=(255, 255, 255))


# ------------------------------------------------------------------------------------------------ the drawing pages
class Drawings:
    """The source drawings of a project output (plan pages, elevation and section regions), read once."""

    def __init__(self, project_out: Path, building: dict):
        from wenart.audit import plan_vs_model as PV

        self.out, self.building = Path(project_out), building
        self.sheets = PV.load_sheets(self.out) or {}
        self.pages: dict = {}
        self.notes: list = []

    def region(self, region_id: str) -> Optional[dict]:
        return next((r for r in self.sheets.get("regions") or [] if r.get("id") == region_id), None)

    def page(self, region_id: str):
        """``(gp, region)`` of an elevation or section region (the page's strokes and texts), cached."""
        from wenart.audit import plan_vs_model as PV

        if region_id not in self.pages:
            region = self.region(region_id)
            gp = None
            if region and region.get("box"):
                doc = next((d for d in self.sheets.get("documents") or [] if d.get("file") == region.get("file")), None) \
                    or {"file": region.get("file"), "format": Path(str(region.get("file"))).suffix.lstrip(".").lower()}
                try:
                    path = PV._source_path(doc, {"page": region.get("page"), "region_box": region["box"], "kind": "vector"},
                                           self.building, self.out)
                    gp = PV._read_vector_page(doc, {"page": region.get("page")}, path, region_box=region["box"]) if path else None
                except Exception as exc:  # noqa: BLE001
                    self.notes.append(f"region {region_id} not read: {type(exc).__name__}: {str(exc)[:100]}")
            self.pages[region_id] = (gp, region)
        return self.pages[region_id]

    def crop(self, region_id: str, frame_r, max_side: int):
        """The drawn region ``region_id`` in ``frame_r`` ``(x0, y0, x1, y1)`` metres of the region's own frame (origin at
        the lower left of its box): ``(image, px_per_m)`` or ``(None, None)``."""
        from wenart.audit import plan_vs_model as PV

        gp, region = self.page(region_id)
        if gp is None:
            return None, None
        mpu = float(region.get("metres_per_unit") or 1.0)
        box = region["box"]
        to_m = [mpu, 0.0, -mpu * float(box[0]), 0.0, mpu, -mpu * float(box[1])]
        img, _placed = PV.render_drawing(gp.strokes, gp.texts, to_m, frame_r, title=(), max_side=max_side,
                                         skip=PV.dimension_strokes(gp))
        du = frame_r[2] - frame_r[0]
        return img, (img.width - 2 * PV.PAD_PX) / du


def drawn_features(rec: Optional[dict]) -> list:
    """The drawn elevation record's items an edit can point at, each with a short description (pure)."""
    if not rec:
        return []
    out = [{"id": r["id"], "what": f"storey line at printed z {r['z']}" + (" (ground)" if r.get("ground") else "")}
           for r in rec.get("storey_lines") or []]
    for k in ("roof", "parapet", "ground"):
        r = rec.get(k)
        if isinstance(r, dict) and r.get("id"):
            out.append({"id": r["id"], "what": f"{k}" + (f" {r.get('type')}" if r.get("type") else "")})
    out += [{"id": r["id"], "what": f"drawn {r.get('kind') or 'opening'} at x {r.get('x')} m, sill {r.get('sill')}, head {r.get('head')} (printed z)"}
            for r in rec.get("openings") or []]
    out += [{"id": r["id"], "what": "drawn balcony band"} for r in rec.get("balconies") or []]
    out += [{"id": r["id"], "what": f"silhouette band z {r.get('z0')} to {r.get('z1')}"} for r in rec.get("silhouette") or []]
    return out


def pad_px() -> int:
    from wenart.audit import plan_vs_model as PV

    return PV.PAD_PX


# -------------------------------------------------------------------------------------------------- planning the views
def planned_views(building: dict, drawings: Drawings, notes: list) -> dict:
    """``{"storeys": [...], "facades": [...], "sections": [...]}``: what each picture needs (frames, drawn images),
    before Blender runs. Pure of Blender."""
    from wenart.audit import plan_vs_model as PV
    from wenart.reading_check import elevation as EL
    from wenart.sheets import elevation_shape as ES

    out = {"storeys": [], "facades": [], "sections": []}
    pad = PV.PAD_PX
    img_dir = drawings.img_dir
    for lv in sorted(building.get("levels") or [], key=lambda l: l.get("elevation") or 0.0):
        lid = lv["id"]
        rec = PV.plan_image(drawings.out, lid, building=building, out_path=img_dir / f"drawn_plan_{lid}.png",
                            orient="plan", max_side=MAX_SIDE)
        frame = rec.get("frame_m") or PV.level_frame(building, lid)
        if not frame:
            notes.append(f"storey {lid}: no walls, rooms or site areas to frame: no view")
            continue
        item = {"level": lid, "plan": rec, "notes": []}
        if rec.get("method") == "strokes":
            from PIL import Image

            im = Image.open(rec["path"])
            w, h = im.width, im.height - PV.TITLE_H
            s = (w - 2 * pad) / (frame[2] - frame[0])
            item["drawn"] = im.crop((0, PV.TITLE_H, w, im.height)).convert("RGB")
        else:
            w = MAX_SIDE if frame[2] - frame[0] >= frame[3] - frame[1] else int(MAX_SIDE * (frame[2] - frame[0]) / (frame[3] - frame[1]))
            s = (min(w, MAX_SIDE) - 2 * pad) / (frame[2] - frame[0])
            w, h = int(round((frame[2] - frame[0]) * s + 2 * pad)), int(round((frame[3] - frame[1]) * s + 2 * pad))
            item["drawn"] = None
            item["notes"].append(f"the drawn plan could not be drawn in the building frame ({rec.get('note')}): model view only")
            if rec.get("path"):
                item["notes"].append(f"a fallback image of the drawing is in the record, NOT at the model's scale ({rec.get('method')})")
        item.update(px_per_m=s, size=(w, h), frame_expanded=[frame[0] - pad / s, frame[1] - pad / s, frame[2] + pad / s, frame[3] + pad / s])
        out["storeys"].append(item)
    north = (building.get("site") or {}).get("north_deg")
    p = EL.params()
    recs = EL.drawn_records(drawings.out, building, drawings.sheets, notes, p)
    by_side: dict = {}
    for r in recs:
        if r.get("class") == "elevation" and r.get("side") in SIDES:
            by_side.setdefault(r["side"], r)
    for side in SIDES:
        built = EL.project_built(building, side, north, p)
        if built is None or not built["rows"]:
            continue
        out["facades"].append(facade_item(building, drawings, built, by_side.get(side), side, sheets=drawings.sheets, p=p,
                                          north=north))
    read = {r["region"] for r in recs}
    for r in recs:
        if r.get("class") == "section":
            sec = section_item(building, drawings, r, p)
            if sec:
                out["sections"].append(sec)
    for reg in drawings.sheets.get("regions") or []:
        title = (reg.get("title") or {}).get("text") if isinstance(reg.get("title"), dict) else None
        if reg.get("class") == "section" and not reg.get("ignored_reason") and reg["id"] not in read and reg.get("box") \
                and reg.get("metres_per_unit") and not ES.is_detail(title):
            sec = section_item(building, drawings, None, p, region=reg)
            if sec:
                out["sections"].append(sec)
    out["recs"] = recs
    return out


def built_extent(building: dict) -> dict:
    pts = [q[:2] for w in building.get("walls") or [] for q in (w.get("start"), w.get("end")) if q]
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return {"x": (min(xs), max(xs)), "y": (min(ys), max(ys)), "centre": ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)}


def frame_for(built: dict, rec: Optional[dict], datum: Optional[float], u_extent, drawings: Drawings, *, margin: float = 1.5):
    """The shared frame of a facade or section pair: ``(u_range, z_range, drawn_frame_r, px_per_m, size)``."""
    from wenart.audit import plan_vs_model as PV

    rows = built["rows"]
    z_lo = min(r["floor"] for r in rows) - 1.0
    z_hi = max([built.get("top") or 0.0] + [r["ceiling"] for r in rows]) + 1.0
    roof = built.get("roof") or {}
    if roof.get("type") not in (None, "flat") and not isinstance(roof.get("ridge_height"), (dict, int, float)):
        z_hi += ROOF_ALLOW_M          # a pitched roof whose ridge the reading does not give: room for it over the top ceiling
    u0, u1 = u_extent
    cu = (u0 + u1) / 2.0
    width = (u1 - u0)
    region = drawings.region(rec["region"]) if rec else None
    if rec and region and datum is not None:
        width = max(width, float(rec["body"]["width_m"]))
        z_lo = min(z_lo, min(s["z"] for s in rec["storey_lines"]) - datum - 0.5 if rec["storey_lines"] else z_lo)
        z_hi = max(z_hi, (rec.get("roof") or {}).get("ridge_z", z_hi + datum) - datum + 0.5)
    width += 2 * margin
    return (cu - width / 2.0, cu + width / 2.0), (z_lo, z_hi)


def facade_item(building: dict, drawings: Drawings, built: dict, rec: Optional[dict], side: str, *, sheets: dict, p: dict,
                north) -> dict:
    from wenart.audit import plan_vs_model as PV
    from wenart.reading_check import elevation as EL

    pad = PV.PAD_PX
    rows = built["rows"]
    us = [r["u0"] for r in rows] + [r["u1"] for r in rows] + [r[k] for r in rows for k in ("slab_u0", "slab_u1") if r[k] is not None]
    u_ext = (min(us), max(us))
    item = {"side": side, "built": built, "rec": rec, "notes": [], "north_assumed": north is None}
    if north is None:
        item["notes"].append("no north arrow in the reading: plan up is taken as north (RC19 does the same)")
    datum, how = (None, "no drawn elevation")
    if rec:
        datum, how = EL.resolve_datum(rec, building, sheets, p)
        if datum is None:
            floors = [s["z"] for s in rec["storey_lines"] if s["id"] in rec["floors"]] or [s["z"] for s in rec["storey_lines"]]
            if floors:
                datum = min(floors) - min(r["floor"] for r in rows)
                how = f"assumed: the drawn lowest storey line is the lowest built floor ({how})"
    item.update(datum=datum, datum_how=how)
    u_rng, z_rng = frame_for(built, rec, datum, u_ext, drawings)
    item.update(u_range=u_rng, z_range=z_rng)
    drawn = None
    px = None
    if rec and datum is not None and drawings.region(rec["region"]):
        region = drawings.region(rec["region"])
        mpu, box = float(rec["mpu"]), region["box"]
        cx = (rec["body"]["x0_units"] - box[0]) * mpu + rec["body"]["width_m"] / 2.0
        y_of = lambda z: (z + datum) - rec["frame"]["offset"] - box[1] * mpu
        w = u_rng[1] - u_rng[0]
        frame_r = (cx - w / 2.0, y_of(z_rng[0]), cx + w / 2.0, y_of(z_rng[1]))
        drawn, px = drawings.crop(rec["region"], frame_r, MAX_SIDE)
        if drawn is None:
            item["notes"].append(f"the drawn region {rec['region']} could not be read: model view only")
        elif abs(rec["body"]["width_m"] - (u_ext[1] - u_ext[0])) > 2.0:
            item["notes"].append(f"drawn body {rec['body']['width_m']:.1f} m wide, built {u_ext[1] - u_ext[0]:.1f} m: the pictures are "
                                 "centred on each other")
    if px is None:
        w, h = u_rng[1] - u_rng[0], z_rng[1] - z_rng[0]
        px = min((MAX_SIDE - 2 * pad) / w, (MAX_SIDE - 2 * pad) / h)
    h_px = int(round((z_rng[1] - z_rng[0]) * px + 2 * pad))
    w_px = int(round((u_rng[1] - u_rng[0]) * px + 2 * pad))
    if drawn is not None:
        w_px, h_px = drawn.size
    item.update(drawn=drawn, px_per_m=px, size=(w_px, h_px), pad=pad,
                u_frame=(u_rng[0] - pad / px, u_rng[1] + pad / px), z_frame=(z_rng[0] - pad / px, z_rng[1] + pad / px))
    return item


def section_item(building: dict, drawings: Drawings, rec: Optional[dict], p: dict, region: Optional[dict] = None) -> Optional[dict]:
    """A drawn section as a facade-like pair: the model cut through the building's middle, looking along the axis whose
    extent is nearest to the drawn section's width (the reading knows no cut line: said in the item). A section RC19
    could not read (``rec`` None, ``region`` the sheets' region): the whole drawn region at its own scale, the model at the
    same scale centred on it (not aligned on a datum), looking along the building's longer axis."""
    from wenart.reading_check import elevation as EL

    ext = built_extent(building)
    ex, ey = ext["x"][1] - ext["x"][0], ext["y"][1] - ext["y"][0]
    wd = float(rec["body"]["width_m"]) if rec else max(ex, ey)
    if abs(wd - ex) <= abs(wd - ey):
        n, axis, built_w = (0.0, -1.0), "looking north (the cut shows the x extent)", ex
        side = "south"
    else:
        n, axis, built_w = (1.0, 0.0), "looking west (the cut shows the y extent)", ey
        side = "east"
    built = EL.project_built(building, side, None, p)
    if built is None or not built["rows"]:
        return None
    if rec is None:
        return unread_section(building, drawings, built, region, side, n, axis, ext, ex, ey)
    item = facade_item(building, drawings, built, rec, side, sheets=drawings.sheets, p=p, north=None)
    item["notes"] = [f"section: no cut line is known to the reading: cut through the building's middle, {axis} "
                     f"(drawn body {wd:.1f} m, built x {ex:.1f} m, y {ey:.1f} m)"] + [x for x in item["notes"] if "north" not in x]
    cx, cy = ext["centre"]
    item["clip_d"] = cx * n[0] + cy * n[1]
    item["cut_source"] = "building middle"
    item["view_axis"] = axis
    return item


def unread_section(building, drawings, built, region, side, n, axis, ext, ex, ey) -> dict:
    """The pair of a drawn section no drawn-elevation record exists for (RC19's ``read_view`` gave none): see ``section_item``."""
    from wenart.audit import plan_vs_model as PV

    pad = PV.PAD_PX
    mpu, box = float(region["metres_per_unit"]), region["box"]
    wm, hm = (box[2] - box[0]) * mpu, (box[3] - box[1]) * mpu
    drawn, px = drawings.crop(region["id"], (0.0, 0.0, wm, hm), MAX_SIDE)
    rows = built["rows"]
    z_lo = min(r["floor"] for r in rows) - 3.0
    item = {"side": side, "built": built, "rec": None, "region": region, "drawn": drawn, "notes": [
        f"section {region['id']}: RC19 read no record of it (no level frame or a body wider than its limit): the whole drawn "
        f"region and the model cut through the building's middle {axis}, at the same scale, centred on each other and NOT "
        "aligned on a datum (the drawn lowest floor and the built z of the pictures are unknown)"], "datum": None,
        "datum_how": "not aligned", "cut_source": "building middle", "view_axis": axis, "pad": pad}
    cx, cy = ext["centre"]
    cu = (cx * built["u"][0] + cy * built["u"][1])
    item["clip_d"] = cx * n[0] + cy * n[1]
    if drawn is None:
        item["notes"].append(f"the drawn region {region['id']} could not be read: model view only")
        px = min((MAX_SIDE - 2 * pad) / (ex if n[0] == 0 else ey), 40.0)
        wm = (ex if n[0] == 0 else ey) + 4.0
        hm = max(r["ceiling"] for r in rows) - z_lo + 2.0
    size = drawn.size if drawn is not None else (int(wm * px + 2 * pad), int(hm * px + 2 * pad))
    item.update(px_per_m=px, size=size, u_range=(cu - wm / 2.0, cu + wm / 2.0), z_range=(z_lo, z_lo + hm),
                u_frame=(cu - wm / 2.0 - pad / px, cu + wm / 2.0 + pad / px), z_frame=(z_lo - pad / px, z_lo + hm + pad / px))
    return item


# -------------------------------------------------------------------------------------------------------- run Blender
def run_blender(exe: str, scene: Path, jobs: list, work_dir: Path, name: str) -> float:
    """Run the Blender jobs (a list) in one Blender process; returns the seconds. The log is ``<name>.log``."""
    if not jobs:
        return 0.0
    jf = work_dir / f"{name}_jobs.json"
    jf.write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    t0 = time.monotonic()
    cmd = [exe, "-b", str(scene), "-P", str(Path(__file__).with_name("blender_views.py")), "--", "--jobs", str(jf),
           "--samples", str(SAMPLES)]
    with open(work_dir / f"{name}.log", "wb") as fh:
        subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, cwd=str(REPO),
                       env={**os.environ, "PYTHONPATH": str(REPO)}, timeout=3 * 3600)
    return round(time.monotonic() - t0, 1)


def wanted(only, kind: str, vid: str) -> bool:
    """``only`` (None: everything): a set of view kinds (``storey``) or view ids (``storey_L1``)."""
    return not only or kind in only or vid in only


def make_packet(project: str, work, round_n: int = 1, log=print) -> Optional[Path]:
    """A FRESH reading-agent packet of the project (``python -m wenart.reading_agent packet --out <work>/<p> --work <work>``, never
    ``--stored``): its draft gives the ids of walls, line sets (``ls_*``) and gaps (``gp_*``) the views cannot show. The reading
    is the work folder's own when it is of this commit. None when it fails."""
    out = Path(work) / project
    cmd = [sys.executable, "-m", "wenart.reading_agent", "packet", "--project", project, "--out", str(out), "--work", str(work),
           "--round", str(round_n)]
    rc = subprocess.run(cmd, cwd=str(REPO), env={**os.environ, "PYTHONPATH": str(REPO)}, capture_output=True, text=True)
    if rc.returncode != 0 or not (out / "draft.json").is_file():
        log(f"packet failed: {rc.stderr[-300:]}")
        return None
    return out


def make_views(project: str, work, blender: Optional[str] = None, building=None, fresh: bool = False, project_out=None,
               only=None, packet: bool = False, reuse_renders: bool = False, log=print) -> dict:
    """Everything of ``views``: the build, the drawings, the renders, the pictures, ``views.json``; returns the document."""
    from PIL import Image

    from wenart.audit import plan_vs_model as PV

    work = Path(work)
    t_all = time.monotonic()
    pk = make_packet(project, work, 1, log) if packet else None      # first: it reads the project again at this commit
    b = RB.ensure_build(project, work, blender, building=building, fresh=fresh, project_out=project_out)
    log(f"build: {'reused' if b['reused'] else b['seconds']}")
    rdir = RB.review_dir(work, project)
    img = rdir / "img"
    img.mkdir(parents=True, exist_ok=True)
    built_b = json.loads(Path(b["built"]).read_text(encoding="utf-8"))
    drawings = Drawings(b["project_out"], built_b)
    drawings.img_dir = img
    notes: list = []
    t0 = time.monotonic()
    plan = planned_views(built_b, drawings, notes)
    t_draw = round(time.monotonic() - t0, 1)
    plan["storeys"] = [i for i in plan["storeys"] if wanted(only, "storey", f"storey_{i['level']}")]
    plan["facades"] = [i for i in plan["facades"] if wanted(only, "facade", f"facade_{i['side']}")]
    plan["sections"] = [i for i in plan["sections"] if wanted(only, "section", f"section_{i['rec']['id'] if i['rec'] else i['region']['id']}")]
    log(f"drawings: {t_draw} s, {len(plan['storeys'])} storey(s), {len(plan['facades'])} facade(s), {len(plan['sections'])} section(s)")
    pad = PV.PAD_PX
    # --- the Blender jobs
    plan_jobs, ext_jobs = [], []
    for it in plan["storeys"]:
        it["out"] = str(img / f"model_storey_{it['level']}.png")
        plan_jobs.append({"kind": "plan", "id": f"storey_{it['level']}", "level_id": it["level"], "frame_m": it["frame_expanded"],
                          "res_xy": list(it["size"]), "cut_m": CUT_M, "out": it["out"]})
    for kind, items in (("facade", plan["facades"]), ("section", plan["sections"])):
        for it in items:
            it["id"] = f"{kind}_{it['side']}" if kind == "facade" else \
                f"section_{it['rec']['id'] if it['rec'] else it['region']['id']}"
            it["out"] = str(img / f"model_{it['id']}.png")
            n = it["built"]["n"]
            job = {"kind": "ortho", "id": it["id"], "n": list(n), "u_range": list(it["u_frame"]), "z_range": list(it["z_frame"]), "res_xy": list(it["size"]), "out": it["out"]}
            if kind == "section":
                job["clip_d"] = it["clip_d"]
            ext_jobs.append(job)
    birds = [az for az in BIRD_AZIMUTHS if wanted(only, "birdseye", f"birdseye_{int(az)}")]
    for az in birds:
        ext_jobs.append({"kind": "bird", "id": f"birdseye_{int(az)}", "azimuth": az, "tilt": 40.0, "res": MAX_SIDE,
                         "out": str(img / f"model_birdseye_{int(az)}.png")})
    if reuse_renders:         # the pictures again from the renders already made (the same model; never after a rebuild)
        plan_jobs = [j for j in plan_jobs if not Path(j["out"]).is_file()]
        ext_jobs = [j for j in ext_jobs if not Path(j["out"]).is_file()]
    secs = {"plans": run_blender(b["blender"], b["scene"], plan_jobs, rdir, "blender_plans"),
            "exterior": run_blender(b["blender"], b["scene"], ext_jobs, rdir, "blender_exterior")}
    log(f"blender: {secs}")
    # --- the pictures and the records
    views: list = []
    for it in plan["storeys"]:
        views.append(storey_pictures(it, built_b, img, notes))
    for it in plan["facades"]:
        views.append(facade_pictures(it, "facade", built_b, img))
    for it in plan["sections"]:
        views.append(facade_pictures(it, "section", built_b, img))
    for az in birds:
        views.append(bird_picture(az, built_b, img))
    old = rdir / "views.json"
    if only and old.is_file():        # a partial run keeps the records of the views it did not make again
        kept = {v["id"]: v for v in json.loads(old.read_text(encoding="utf-8")).get("views") or []}
        kept.update({v["id"]: v for v in views})
        views = list(kept.values())
    if packet:
        if pk is not None:
            draft = json.loads((pk / "draft.json").read_text(encoding="utf-8"))
            imgs = json.loads((pk / "images.json").read_text(encoding="utf-8")) if (pk / "images.json").is_file() else {}
            for v in views:
                if v["kind"] == "storey":
                    v["reading_agent"] = draft_ids(draft, v["level"], imgs, pk)
            for v in views:
                if v["kind"] in ("facade", "section") and v.get("region_id"):
                    v["reading_agent"] = {"regions": [v["region_id"]], "elevation_rows": [e.get("id") for e in draft.get("elevations") or []
                                                                                          if e.get("region") == v["region_id"]]}
    doc = {"project": project, "work": str(work), "building": str(b["built"]), "scene": str(b["scene"]),
           "project_out": str(b["project_out"]), "built_with": "building json" if building else "pre-flight path",
           "seconds": {**b["seconds"], "drawings": t_draw, **{f"blender_{k}": v for k, v in secs.items()},
                       "total": round(time.monotonic() - t_all, 1)},
           "settings": {"samples": SAMPLES, "max_side": MAX_SIDE, "plan_cut_m": CUT_M, "device": "CPU"},
           "views": views, "notes": notes + drawings.notes}
    (rdir / "views.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    log(f"views.json: {len(views)} view(s) in {rdir}")
    return doc


def model_image(path: str):
    from PIL import Image

    return Image.open(path).convert("RGB") if Path(path).is_file() else None


def storey_pictures(it: dict, building: dict, img: Path, notes: list) -> dict:
    lid = it["level"]
    vid = f"storey_{lid}"
    model = model_image(it["out"])
    images: dict = {}
    nts = list(it["notes"])
    s = it["px_per_m"]
    if model is None:
        nts.append("the model view failed (see blender_plans.log)")
    else:
        lab = label_plan(model, building, lid, it["frame_expanded"], s)
        images["model"] = save_jpg(model, img / f"{vid}_model.jpg")
        images["labelled"] = save_jpg(lab, img / f"{vid}_labelled.jpg")
        if it["drawn"] is not None:
            drawn = it["drawn"]
            images["drawing"] = save_jpg(drawn, img / f"{vid}_drawing.jpg")
            m2 = model.copy()
            d2 = drawn.copy()
            scale_bar(m2, s)
            scale_bar(d2, s)
            title = f"{vid}  {level_of(building, lid).get('label') or ''}"
            sub = f"left: the built model cut {CUT_M} m over the floor; right: the drawing; both {s:.2f} px/m, plan up = north"
            images["side_by_side"] = save_jpg(caption(side_by_side(m2, d2), title, sub), img / f"{vid}_side_by_side.jpg")
            images["overlay"] = save_jpg(caption(overlay(model, drawn), title + "  overlay",
                                                 "the drawing's dark lines (magenta) over the model"), img / f"{vid}_overlay.jpg")
        else:
            m2 = model.copy()
            scale_bar(m2, s)
            images["side_by_side"] = save_jpg(caption(m2, vid, "the model alone (no drawn plan at this scale)"),
                                              img / f"{vid}_side_by_side.jpg")
    rec = it["plan"]
    return view_record(vid, "storey", images, s, visible_ids(building, "storey", lid), level=lid,
                       region_id=rec.get("region_id"), source={"file": rec.get("file"), "page": rec.get("page"),
                                                              "method": rec.get("method")},
                       frame={"frame_m": it["frame_expanded"], "size_px": list(it["size"]), "cut_m": CUT_M}, notes=nts)


def facade_pictures(it: dict, kind: str, building: dict, img: Path) -> dict:
    vid = it["id"]
    model = model_image(it["out"])
    images: dict = {}
    nts = list(it["notes"])
    s, pad = it["px_per_m"], it["pad"]
    rec, built = it["rec"], it["built"]
    region_id = rec["region"] if rec else (it.get("region") or {}).get("id")
    levels = [{"id": r["level"], "floor": r["floor"]} for r in built["rows"]]
    if model is None:
        nts.append("the model view failed (see blender_exterior.log)")
    else:
        z_hi = it["z_range"][1]
        lab = model.copy()
        level_lines(lab, levels, z_hi, s, pad)
        from PIL import ImageDraw

        dr = ImageDraw.Draw(lab)
        for o in built["openings"]:
            x = pad + (o["u"] - it["u_range"][0]) * s
            y = pad + (z_hi - (o["sill"] + 0.6)) * s
            dr.text((x, y), o["id"], font=font(10, True), fill=(0, 90, 200), anchor="mm",
                    stroke_width=2, stroke_fill=(255, 255, 255))
        images["model"] = save_jpg(model, img / f"{vid}_model.jpg")
        images["labelled"] = save_jpg(lab, img / f"{vid}_labelled.jpg")
        m2 = model.copy()
        level_lines(m2, levels, z_hi, s, pad)
        scale_bar(m2, s)
        title = f"{vid}  {it['side']} side" + ("" if kind == "facade" else "  (section)")
        if it["drawn"] is not None:
            d2 = it["drawn"].copy()
            if it["datum"] is not None:
                level_lines(d2, levels, z_hi, s, pad)
            scale_bar(d2, s)
            images["drawing"] = save_jpg(it["drawn"], img / f"{vid}_drawing.jpg")
            aligned = (f"levels aligned on the datum ({it['datum_how']}; printed z = built z + {it['datum']:.2f})"
                       if it["datum"] is not None else "NOT aligned on a datum")
            sub = f"left: the built model; right: the drawing {region_id}; both {s:.2f} px/m, {aligned}; blue lines: the built floors"
            images["side_by_side"] = save_jpg(caption(side_by_side(m2, d2), title, sub), img / f"{vid}_side_by_side.jpg")
        else:
            sub = "the model alone (no drawn elevation of this side); blue lines: the built floors with their level ids"
            images["side_by_side"] = save_jpg(caption(m2, title, sub), img / f"{vid}_side_by_side.jpg")
    src = {}
    if region_id:
        src = {"region_id": region_id, "drawn_view": rec.get("id") if rec else None, "datum": it.get("datum"),
               "datum_how": it.get("datum_how")}
    extra = {"u_range": [round(v, 3) for v in it["u_range"]], "z_range": [round(v, 3) for v in it["z_range"]],
             "size_px": list(it["size"]), "n": list(built["n"]), "u": list(built["u"]), "drawn_features": drawn_features(rec),
             "levels_z": {r["level"]: round(r["floor"], 3) for r in built["rows"]},
             "openings_uz": {o["id"]: [round(o["u"], 3), round(o["sill"], 3), round(o["width"], 3)] for o in built["openings"]}}
    if kind == "section":
        extra.update(clip_d=round(it["clip_d"], 3), cut_source=it["cut_source"], view_axis=it["view_axis"])
    return view_record(vid, kind, images, s, visible_ids(building, kind, facade=built, drawn=rec), side=it["side"],
                       region_id=region_id, source=src, frame=extra, notes=nts)


def bird_picture(az: float, building: dict, img: Path) -> dict:
    vid = f"birdseye_{int(az)}"
    out = img / f"model_{vid}.png"
    model = model_image(str(out))
    images, nts, ppm = {}, [], None
    fr = Path(str(out) + ".frame.json")
    if model is None:
        nts.append("the model view failed (see blender_exterior.log)")
    else:
        info = json.loads(fr.read_text(encoding="utf-8"))
        ppm = 1.0 / info["m_per_px"]
        m2 = model.copy()
        scale_bar(m2, ppm)
        images["model"] = save_jpg(caption(m2, vid, f"the built model from the corner seen from {az:.0f} deg (compass), 40 deg from above"),
                                   img / f"{vid}.jpg")
    return view_record(vid, "birdseye", images, ppm, visible_ids(building, "birdseye"), notes=nts,
                       frame={"azimuth_deg": az, "tilt_deg": 40.0})
