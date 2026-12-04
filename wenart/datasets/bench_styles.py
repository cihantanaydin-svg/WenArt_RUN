"""Drawing-style variants of the bench (3 Dec 2026, queue item #47): the same bench buildings drawn in other drafting
styles, so that rules which depend on how a drawing is drafted can be measured on real building geometry. A measuring
tool, not a reader change.

What: ``python -m wenart.datasets.bench styles <bench_dir> <out_dir> --style <s> [--seed N] [--only a,b]`` (the same as
``python -m wenart.datasets.bench_styles styles ...``) writes a complete bench directory (each project's ``plan.dxf``,
``truth/reading_truth.json``, ``brief.yaml`` and ``ATTRIBUTION.md``; ``manifest.json`` and ``building_floors.json`` when
the source has them) that ``bench run``, ``rescore`` and ``report`` read and score as they read a converted bench, from
the same truth (``style_variant`` in each truth names the style and its seed):

- ``thin_pairs``: every wall whose truth thickness is at most ``THIN_MAX_M`` drawn as two unfilled face lines (LINE
  entities on the wall layer, with the jamb lines at its openings and its free ends; no line where it meets a thicker
  wall, whose outline runs on); thicker walls and the columns as before (outlined and hatched). The thin walls' material
  is listed in the truth (``drawing.unfilled_material``, truth frame) so that the bench scorer's "block on drawn wall
  material" rule (``bench.truth_material``) still sees it;
- ``layer0``: ``thin_pairs`` with every entity, in the model space and in every block, on layer "0" and no other layer
  in the table (blocks kept, not exploded); the truth's ``style.layers`` all "0" (what the drawing has);
- ``mm_turned``: ``thin_pairs`` in millimetres (``$INSUNITS`` 4), mirrored (x -> -x) and turned ``TURN_DEG`` degrees
  (counter-clockwise); texts are moved and turned with the drawing, never mirrored (a mirrored office drawing keeps its
  texts readable); DIMENSION entities rebuilt from their moved points with the same overrides (lengths scaled, the
  measurement factor keeping centimetres). The truth is transformed the same way: every point by the same mirror and
  turn, then moved so that the first level's walls start at the origin again (the reader's frame: the min corner of the
  reference level's walls), the plan origins moved with it (the scorer's drawing-to-truth move stays a translation);
- ``lookalikes``: ``thin_pairs`` plus lines that are no walls, with known answers (``lookalikes`` in the truth, per
  level: kind, layer, lines; none is a wall, so a wall read on one is a false wall), placed only where the truth gives a
  place (``LOOKALIKE_KINDS``): a railing pair along each stair's open long side; a kitchen counter front line in rooms
  the truth names kitchen; a low parapet or shelf pair between two zones of one large room (wall to wall or stopping
  short with a cap); a shower screen line in bathrooms. Each look-alike is drawn on the wall layer, on layer "0" or on
  its own role's layer (stair, furniture, sanitary), chosen by the seed (``LOOKALIKE_LAYERS``), and listed with it.
  A railing round a void is not drawn: the converter's truth already holds a void's railings as parapet walls.

``measure <style_dir> <work_dir> <out.json>`` reads the readings of a style bench (``bench run``): per project the thin
truth walls read (``bench.wall_verdicts`` pairs), the rooms merged, and the look-alikes read as walls and the rooms read
split along them (by kind and layer class); ``compare <base_work> <style_work>... --names ... --out <stem>`` writes the per-style per-kind table of
both measures against the base readings.

Why: the open bench draws every building one way (every wall hatched, its own layer names, the plan's own orientation),
so a rule such as W7 (a thin partition drawn as two unfilled lines is a wall) never fires on it, and its false walls
(parapets, railings, screens, shelves) cannot be counted there (user: "All fixes must be general not just for these
projects, future projects should not be making these mistakes").

How: from the bench directory alone (the drawing and its truth; no dataset file): the wall material is read back from
the drawing's wall hatches (``bench.truth_material``'s frames), split into the thick walls' part (the truth's walls over
``THIN_MAX_M``, regularised by an opening of ``_reg_m``) and the rest (thin walls, their junction fills and stubs, by the
boundary they share), and redrawn; the DXF is edited with ezdxf and saved with fixed metadata (byte-identical on every
run). Pure functions of the source files, the style and the seed; no building id or dataset constant.
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import stat
import sys
from pathlib import Path
from typing import Optional

import ezdxf
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, unary_union

from wenart.synthetic import failure_classes as FC

STYLES = ("thin_pairs", "layer0", "mm_turned", "lookalikes", "layer0_nocolour", "pen_layers", "hatch_lines")
PEN_STEP = 37                 # pen_layers: the k-th layer (sorted) becomes pen number (k * PEN_STEP) % 251 + 1
HATCH_LINE_MAX = 4000         # hatch_lines: at most this many pattern lines per hatch (a denser one stays a hatch)
THIN_MAX_M = 0.12             # a truth wall this thick or thinner is drawn as two unfilled face lines
TURN_DEG = 37.0               # mm_turned: the turn (counter-clockwise, after the mirror x -> -x)
MM_PER_M = 1000.0
UNITS = {"mm": (1000.0, 4), "cm": (100.0, 5), "m": (1.0, 6)}     # a drawing unit: (units per metre, $INSUNITS)
DEFAULT_SEED = 20261203
LOOKALIKE_KINDS = ("railing", "counter", "low_wall", "shower_screen")
LOOKALIKE_LAYERS = ("wall", "wall", "zero", "own")      # drawn with the seed: half on the wall layer
OWN_ROLE = {"railing": "stair", "counter": "furniture", "low_wall": "furniture", "shower_screen": "sanitary"}
OWN_FALLBACK = {"stair": "MERDIVEN", "furniture": "TEFRIS", "sanitary": "VITRIFIYE"}
LAYER_COLOURS = {"stair": 6, "furniture": 9, "sanitary": 9}
RAIL_WIDTHS_M = (0.05, 0.06, 0.08, 0.10)
LOW_WALL_WIDTHS_M = (0.10, 0.12, 0.15, 0.20)
LOW_WALL_MIN_M2 = 20.0
COUNTER_DEPTH_M = 0.60
COUNTER_MAX_M = 3.60
SCREEN_M = 0.90
FIXTURE_M2 = (0.5, 2.2)       # a drawn shower tray or bathtub outline of this area (m2)
MIN_PIECE_M2 = 0.0005        # a thick piece smaller than this (5 cm2) is a rounding crumb, not drawn
MIN_SEG_M = 0.005             # a redrawn line shorter than this is a rounding artefact


# --- frames and material ------------------------------------------------------------------------------------------

def _upm(truth: dict) -> float:
    return float((truth.get("drawing") or {}).get("units_per_metre") or 0.0)


def _frames(truth: dict) -> list:
    """``[(level id, origin_m, box)]``: each plan's level frame in sheet metres (``bench.truth_material``)."""
    out = []
    for pl in (truth.get("drawing") or {}).get("plans") or []:
        for lid in pl.get("levels") or []:
            tl = (truth.get("per_level") or {}).get(lid) or {}
            pts = [q for w in tl.get("walls") or [] for q in (w["start"], w["end"])]
            pts += [q for rm in tl.get("rooms") or [] for q in rm.get("polygon") or []]
            if pts:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                out.append((lid, tuple(pl["origin_m"]), box(min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0,
                                                           max(ys) + 1.0)))
    return out


def _level_of(geom, frames: list) -> Optional[tuple]:
    c = geom.representative_point()
    for lid, (ox, oy), frame in frames:
        if frame.contains(Point(c.x - ox, c.y - oy)):
            return lid, (ox, oy)
    return None


def _hatch_geom(h, upm: float):
    """A hatch's area in drawing metres, its paths read even-odd (a path inside another is a hole, as a CAD program
    fills it), or None. Fix round C1 (3 Dec 2026): the converter writes its hole paths with ezdxf's default flags
    (``BOUNDARY_PATH_EXTERNAL``), so the flag never tells a hole from a shell; read by it, every room closed by a wall
    ring was drawn as wall."""
    from wenart.datasets import bench as BN      # one reading of a hatch for the tool and the scorer: even-odd,
    return BN.hatch_area(h, upm)                 # polyline and edge paths alike (second review, S5)


def _polys(geom) -> list:
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if g.geom_type == "Polygon" and not g.is_empty]


def _sorted_polys(geom) -> list:
    return sorted(_polys(geom), key=lambda q: (round(q.bounds[1], 4), round(q.bounds[0], 4), round(q.area, 6)))


def wall_rect(w: dict):
    """The footprint of a truth wall (its centre line +- half its thickness, flat ends)."""
    t = max(float(w.get("thickness") or 0.0), 0.005)
    return LineString([w["start"][:2], w["end"][:2]]).buffer(t / 2.0, cap_style=2, join_style=2)


def _reg_m(upm: float) -> float:
    """The regularisation radius: drawing rounding (four decimals of the unit) plus 2 mm."""
    return 0.002 + 1e-4 / max(upm, 1e-9)


def split_thin(body, thick_walls: list, thin_walls: list, reg: float) -> tuple:
    """``(thick, thin)``: a wall body (one hatch's area, truth frame) cut into the thick walls' part and the thin
    walls' part (both regularised: an opening of ``reg`` removes rounding slivers and the notches they leave). A piece
    of neither (a junction fill, a stub the truth does not list) goes with the part it shares more boundary with."""
    if not thin_walls:
        return body, Polygon()
    grow = reg
    thick_u = unary_union([wall_rect(w) for w in thick_walls]).buffer(grow, join_style=2) if thick_walls else Polygon()
    thin_u = unary_union([wall_rect(w) for w in thin_walls]).buffer(grow, join_style=2)
    thick0 = body.intersection(thick_u)
    thin0 = body.difference(thick0).intersection(thin_u)
    rest = body.difference(thick0).difference(thin0)
    parts = [thin0]
    for piece in _polys(rest):
        if piece.area < 1e-8:
            continue
        b = piece.boundary
        bt = b.intersection(thin0.buffer(1e-4)).length if not thin0.is_empty else 0.0
        bk = b.intersection(thick0.buffer(1e-4)).length if not thick0.is_empty else 0.0
        if bt > bk:
            parts.append(piece)
    thin = unary_union(parts)
    thick = body.difference(thin)
    thick = thick.buffer(-reg, join_style=2).buffer(reg, join_style=2).intersection(body)   # no notches, no slivers
    thin = body.difference(thick)
    thin = thin.buffer(-reg, join_style=2).buffer(reg, join_style=2).intersection(body)
    thick = body.difference(thin).buffer(0)
    crumbs = [q for q in _polys(thick) if q.area < MIN_PIECE_M2]
    if crumbs or (not thick.is_empty and thick.geom_type not in ("Polygon", "MultiPolygon")):
        kept = [q for q in _polys(thick) if q.area >= MIN_PIECE_M2]       # fix round F2: a crumb (never drawn) is
        thick = unary_union(kept) if kept else Polygon()                   # thin, so it hides no face line
        thin = body.difference(thick)
    return thick.buffer(0), thin.buffer(0)


def face_lines(thin, thick, per_m: float = 1.0) -> list:
    """The unfilled lines of the thin part: its boundary less what it shares with the thick part (the thick outline
    draws that), merged and cut into straight segments ``[(p, q)]``, in the geometry's own unit (``per_m`` units a
    metre: the tolerances follow)."""
    if thin.is_empty:
        return []
    lines = thin.boundary
    if not thick.is_empty:
        lines = lines.difference(thick.buffer(1e-5 * per_m, join_style=2))
    if lines.is_empty:
        return []
    if lines.geom_type == "LineString":
        lines = MultiLineString([lines])
    elif lines.geom_type == "GeometryCollection":
        lines = MultiLineString([g for g in lines.geoms if g.geom_type == "LineString"])
    merged = linemerge(lines)
    chains = [merged] if merged.geom_type == "LineString" else list(getattr(merged, "geoms", []))
    out = []
    for ch in chains:
        kept = _joined_vertices(list(ch.simplify(0.0005 * per_m).coords), MIN_SEG_M * per_m)
        out += [((a[0], a[1]), (b[0], b[1])) for a, b in zip(kept, kept[1:])]
    return sorted(out, key=lambda s: (round(min(s[0][1], s[1][1]), 4), round(min(s[0][0], s[1][0]), 4),
                                      round(max(s[0][1], s[1][1]), 4), round(max(s[0][0], s[1][0]), 4)))


def _joined_vertices(cs: list, min_seg: float = MIN_SEG_M) -> list:
    """A chain's vertices with every vertex closer than ``MIN_SEG_M`` to the one kept before dropped (the last vertex
    kept instead of the one before it), so a short jog never breaks the chain (fix round F2); [] for a chain shorter
    than ``MIN_SEG_M``."""
    if len(cs) < 2:
        return []
    kept = [cs[0]]
    for q in cs[1:-1]:
        if math.dist(kept[-1], q) >= min_seg:
            kept.append(q)
    last = cs[-1]
    if math.dist(kept[-1], last) < min_seg:
        if len(kept) == 1:
            return []
        kept[-1] = last
    else:
        kept.append(last)
    return kept


def _ring_out(ring) -> list:
    return FC._canon(list(ring.coords)[:-1])


def _poly_rec(p) -> dict:
    return {"shell": [FC.rp(q) for q in _ring_out(p.exterior)],
            "holes": [[FC.rp(q) for q in _ring_out(h)] for h in p.interiors]}


def _rec_poly(rec: dict):
    return Polygon(rec["shell"], rec.get("holes") or []).buffer(0)


# --- the styles -------------------------------------------------------------------------------------------------

def _layers(truth: dict) -> dict:
    return (truth.get("style") or {}).get("layers") or {}


def _role_layer(truth: dict, role: str) -> str:
    lay = _layers(truth)
    return lay.get(role) or lay.get("text") or "0"


def _hatch_layer(truth: dict) -> str:
    st = truth.get("style") or {}
    return _role_layer(truth, "wall") if st.get("hatch_on_wall_layer") else _role_layer(truth, "hatch")


def _ensure_layer(doc, name: str, colour: int = 7) -> None:
    if name not in doc.layers:
        doc.layers.add(name, color=colour)


def apply_thin_pairs(doc, truth: dict) -> dict:
    """``thin_pairs`` on a loaded bench drawing and its truth (edited in place); returns counts."""
    upm = _upm(truth)
    reg = _reg_m(upm)
    frames = _frames(truth)
    wall_layer, hatch_layer = _role_layer(truth, "wall"), _hatch_layer(truth)
    msp = doc.modelspace()
    hatches = [h for h in msp.query("HATCH") if h.dxf.layer in {wall_layer, hatch_layer}]
    outlines = [e for e in msp.query("LWPOLYLINE") if e.dxf.layer == wall_layer and e.closed]
    per_level = truth.get("per_level") or {}
    out_thick, out_thin, unfilled = [], [], {}
    counts = {"thin_walls": 0, "thick_walls": 0, "face_lines": 0, "bodies_split": 0}
    for lid, tl in per_level.items():
        for w in tl.get("walls") or []:
            counts["thin_walls" if float(w.get("thickness") or 0) <= THIN_MAX_M + 1e-9 else "thick_walls"] += 1
    redraw = []
    for h in hatches:
        geom = _hatch_geom(h, upm)
        if geom is None:
            continue
        at = _level_of(geom, frames)
        if at is None:
            continue
        lid, (ox, oy) = at
        walls = (per_level.get(lid) or {}).get("walls") or []
        thin_w = [w for w in walls if float(w.get("thickness") or 0) <= THIN_MAX_M + 1e-9]
        thick_w = [w for w in walls if float(w.get("thickness") or 0) > THIN_MAX_M + 1e-9]
        body = affinity.translate(geom, -ox, -oy)
        props = {"layer": h.dxf.layer, "color": h.dxf.color, "solid": bool(h.dxf.solid_fill),
                 "pattern": h.dxf.pattern_name, "scale": float(h.dxf.get("pattern_scale", 1.0) or 1.0),
                 "angle": float(h.dxf.get("pattern_angle", 0.0) or 0.0)}
        for piece in _sorted_polys(body):
            near = piece.buffer(0.05)
            tw = [w for w in thin_w if wall_rect(w).intersects(near)]
            kw = [w for w in thick_w if wall_rect(w).intersects(near)]
            thick, thin = split_thin(piece, kw, tw, reg)
            if not thin.is_empty:
                counts["bodies_split"] += 1
                unfilled.setdefault(lid, []).extend(p for p in _sorted_polys(thin) if p.area >= MIN_PIECE_M2)
            redraw.append((lid, (ox, oy), thick, thin, props))
    for e in hatches + outlines:
        msp.delete_entity(e)
    for lid, (ox, oy), thick, thin, props in redraw:
        # fix round F2: both parts snapped to the drawing's own grid (four decimals of its unit: 5 mm at paper scale)
        # before their lines are taken, so a face line ends exactly on the thick outline it meets
        thick_u, thin_u = (_to_units(g, (ox, oy), upm) for g in (thick, thin))
        thin_u = thin_u.difference(thick_u) if not thick_u.is_empty else thin_u

        def pt(q):
            return (round(q[0], 4), round(q[1], 4))

        for p in _sorted_polys(thick_u):
            if p.area < MIN_PIECE_M2 * upm * upm:
                continue                         # a rounding crumb, no wall
            ext = [pt(q) for q in _ring_out(p.exterior)]
            if len(ext) < 3 or Polygon(ext).buffer(0).area <= 0:
                continue
            holes = [[pt(q) for q in _ring_out(r)] for r in p.interiors]
            holes = [r for r in holes if len(r) >= 3 and Polygon(r).buffer(0).area > 0]
            msp.add_lwpolyline(ext, close=True, dxfattribs={"layer": wall_layer})
            for r in holes:
                msp.add_lwpolyline(r, close=True, dxfattribs={"layer": wall_layer})
            hh = msp.add_hatch(color=props["color"], dxfattribs={"layer": props["layer"]})
            if props["solid"]:
                hh.set_solid_fill(color=props["color"])
            else:
                hh.set_pattern_fill(props["pattern"], scale=props["scale"], angle=props["angle"])
            hh.paths.add_polyline_path(ext, is_closed=True, flags=ezdxf.const.BOUNDARY_PATH_EXTERNAL)
            for r in holes:
                hh.paths.add_polyline_path(r, is_closed=True)
            out_thick.append(p)
        for a, b in face_lines(thin_u, thick_u, upm):
            if pt(a) != pt(b):
                msp.add_line(pt(a), pt(b), dxfattribs={"layer": wall_layer})
                counts["face_lines"] += 1
        out_thin.append(thin)
    drawing = truth.setdefault("drawing", {})
    drawing["unfilled_material"] = {lid: [_poly_rec(p) for p in _sorted_polys(unary_union(ps))]
                                    for lid, ps in sorted(unfilled.items())}
    return counts


def _to_units(geom, origin: tuple, upm: float):
    """A truth-frame geometry on the sheet in drawing units, snapped to the drawing's grid (1e-4 of its unit)."""
    import shapely

    if geom.is_empty:
        return geom
    g = affinity.scale(affinity.translate(geom, origin[0], origin[1]), upm, upm, origin=(0.0, 0.0))
    for cand in (g, g.buffer(0)):
        try:
            return shapely.set_precision(cand, 1e-4)
        except shapely.errors.GEOSException:
            continue
    return shapely.set_precision(g, 1e-4, mode="pointwise").buffer(0)   # rounded vertex by vertex, then repaired


def apply_layer0(doc, truth: dict, keep_colour: bool = True) -> dict:
    """``layer0``: every entity of the model space and of every block on layer "0"; no other layer left ("Defpoints",
    the DXF writer's system layer for dimensions, may stay, empty). ``keep_colour`` (fix round F4): an entity coloured
    by its layer keeps that colour, written on the entity, as a layer flatten or a PDF export keeps it
    (``layer0_nocolour``: colours by layer, so all lost)."""
    colours = {lay.dxf.name: lay.color for lay in doc.layers}
    n = 0

    def relayer(e):
        if keep_colour and e.dxf.get("color", 256) == 256:
            e.dxf.color = abs(int(colours.get(e.dxf.layer, 7))) or 7
        e.dxf.layer = "0"

    for e in doc.modelspace():
        relayer(e)
        n += 1
    for blk in doc.blocks:
        for e in blk:
            relayer(e)
            n += 1
    for name in [lay.dxf.name for lay in doc.layers if lay.dxf.name != "0"]:
        doc.layers.discard(name)
    st = truth.setdefault("style", {})
    st["layers"] = {k: "0" for k in (st.get("layers") or {})}
    return {"entities_relayered": n}


def apply_pen_layers(doc, truth: dict) -> dict:
    """Round A (4 Dec 2026), ``pen_layers``: every layer but "0" renamed to a pen number ("1" .. "251", the k-th name in
    sorted order -> ``(k * PEN_STEP) % 251 + 1``), its colour and linetype kept (colour by layer): names that say
    nothing of what they draw, one layer per kind as before. The truth's ``style.layers`` follow."""
    names = sorted(lay.dxf.name for lay in doc.layers if lay.dxf.name not in ("0", "Defpoints", "DEFPOINTS"))
    pen = {name: str((k * PEN_STEP) % 251 + 1) for k, name in enumerate(names)}
    for name, new_name in pen.items():
        old_layer = doc.layers.get(name)
        lay = doc.layers.add(new_name)
        lay.dxf.color = old_layer.dxf.get("color", 7)
        lay.dxf.linetype = old_layer.dxf.get("linetype", "Continuous")
    n = 0
    for e in list(doc.modelspace()) + [e for blk in doc.blocks for e in blk]:
        if e.dxf.get("layer") in pen:
            e.dxf.layer = pen[e.dxf.layer]
            n += 1
    for name in pen:
        doc.layers.discard(name)
    st = truth.setdefault("style", {})
    st["layers"] = {k: pen.get(v, v) for k, v in (st.get("layers") or {}).items()}
    return {"entities_relayered": n, "layers": len(pen)}


def apply_hatch_lines(doc, truth: dict) -> dict:
    """Round A (4 Dec 2026), ``hatch_lines`` (then every entity on layer 0, colours by layer): every pattern HATCH of the
    model space exploded into its pattern lines
    (LINE entities on the hatch's layer, as a CAD explode leaves them; no boundary), a solid one into its pattern of
    ANSI31 lines at 0.1 of the drawing's metre; at most ``HATCH_LINE_MAX`` lines a hatch (a measuring family of the
    stroke-role pass: combs that are no windows and no treads; the bench scorer's wall-material rule reads no hatch
    here, so compare readings of this family only with each other)."""
    from ezdxf.render import hatching

    upm = _upm(truth)
    msp = doc.modelspace()
    n_h = n_l = 0
    for h in [e for e in msp if e.dxftype() == "HATCH"]:
        try:
            if h.dxf.get("solid_fill", 0):
                h.set_pattern_fill("ANSI31", scale=0.1 * upm / 3.175)
            lines = []
            for ln in hatching.hatch_entity(h):
                lines.append(ln)
                if len(lines) > HATCH_LINE_MAX:
                    break
        except Exception:  # noqa: BLE001 - a hatch the renderer cannot explode stays a hatch
            continue
        if not lines or len(lines) > HATCH_LINE_MAX:
            continue
        for ln in lines:
            msp.add_line((ln[0].x, ln[0].y), (ln[1].x, ln[1].y), dxfattribs={"layer": h.dxf.layer,
                                                                                    "color": h.dxf.get("color", 256)})
        msp.delete_entity(h)
        n_h += 1
        n_l += len(lines)
    return {"hatches_exploded": n_h, "lines": n_l}


def _turn(deg: float, mirror: bool = True):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    m = -1.0 if mirror else 1.0

    def q(p):
        x, y = m * float(p[0]), float(p[1])              # the mirror first, then the turn
        return (c * x - s * y, s * x + c * y)
    return q


def _dir_deg(deg: float, turn: float, mirror: bool = True) -> float:
    """A direction (degrees) after the mirror x -> -x (when ``mirror``) and the turn."""
    return ((180.0 - deg) if mirror else deg) + turn


def apply_turn(doc, truth: dict, turn: float = TURN_DEG) -> dict:
    """``mm_turned`` on a drawing and its truth (in place): millimetres, mirrored, turned (the module docstring)."""
    from ezdxf.entities import DimStyleOverride   # noqa: F401 - the override reader below

    upm0 = _upm(truth)
    f = MM_PER_M / upm0
    q = _turn(turn)
    sheets, offsets = turned_layout(truth, turn)
    cur = {"d": (0.0, 0.0)}

    def P(v):                                            # a drawing point (old units) -> new units, its plan's offset
        x, y = q((float(v[0]) * f, float(v[1]) * f))
        return (round(x + cur["d"][0] * MM_PER_M, 4), round(y + cur["d"][1] * MM_PER_M, 4))

    def plan_offset(v) -> tuple:
        if not sheets:
            return (0.0, 0.0)
        pt = Point(float(v[0]) / upm0, float(v[1]) / upm0)
        k = min(range(len(sheets)), key=lambda i: (sheets[i].distance(pt), i))
        return offsets[k]

    msp = doc.modelspace()
    n = {"entities": 0, "dimensions": 0}
    dims = []
    for e in list(msp):
        t = e.dxftype()
        n["entities"] += 1
        cur["d"] = plan_offset(_rep_point(e))
        if t == "LINE":
            e.dxf.start, e.dxf.end = P(e.dxf.start), P(e.dxf.end)
        elif t == "LWPOLYLINE":
            pts = [(*P((x, y)), sw * f, ew * f, -b) for x, y, sw, ew, b in e.get_points("xyseb")]
            e.set_points(pts, format="xyseb")
            if e.dxf.hasattr("const_width"):
                e.dxf.const_width = e.dxf.const_width * f
        elif t == "CIRCLE":
            e.dxf.center, e.dxf.radius = P(e.dxf.center), round(e.dxf.radius * f, 4)
        elif t == "ARC":
            a0, a1 = float(e.dxf.start_angle), float(e.dxf.end_angle)
            e.dxf.center, e.dxf.radius = P(e.dxf.center), round(e.dxf.radius * f, 4)
            e.dxf.start_angle = round(_dir_deg(a1, turn) % 360.0, 4)      # the mirror reverses the sweep
            e.dxf.end_angle = round(_dir_deg(a0, turn) % 360.0, 4)
        elif t == "TEXT":
            e.dxf.insert = P(e.dxf.insert)
            if e.dxf.hasattr("align_point"):
                e.dxf.align_point = P(e.dxf.align_point)
            e.dxf.height = round(e.dxf.height * f, 4)
            e.dxf.rotation = round((float(e.dxf.get("rotation", 0.0)) + turn) % 360.0, 3)   # readable: turned only
        elif t == "HATCH":
            for path_ in e.paths:
                if not hasattr(path_, "vertices"):
                    raise ValueError("mm_turned: a hatch with edge paths")
                path_.vertices = [(*P((v[0], v[1])), -float(v[2]) if len(v) > 2 else 0.0) for v in path_.vertices]
            if not e.dxf.solid_fill:
                e.set_pattern_scale(float(e.dxf.get("pattern_scale", 1.0)) * f)
                e.set_pattern_angle((float(e.dxf.get("pattern_angle", 0.0)) + turn) % 360.0)
        elif t == "DIMENSION":
            dims.append(e)
        elif t == "POINT":
            e.dxf.location = P(e.dxf.location)
        else:
            raise ValueError(f"mm_turned: entity {t} not handled")
    for d in dims:
        cur["d"] = plan_offset(_rep_point(d))
        ov = DimStyleOverride(d).dimstyle_attribs
        new_ov = {}
        for k, v in ov.items():
            if k in ("dimtxt", "dimasz", "dimtsz", "dimexo", "dimexe", "dimgap", "dimdle", "dimcen", "dimdli"):
                new_ov[k] = round(float(v) * f, 6)
            elif k == "dimlfac":
                new_ov[k] = round(float(v) / f, 9)       # the measurement still in the same text unit
            else:
                new_ov[k] = v
        base, p1, p2 = P(d.dxf.defpoint), P(d.dxf.defpoint2), P(d.dxf.defpoint3)
        ang = _dir_deg(float(d.dxf.get("angle", 0.0)), turn) % 360.0
        layer, style = d.dxf.layer, d.dxf.get("dimstyle", "EZDXF")
        bname = d.dxf.get("geometry")
        text = d.dxf.get("text", "<>") or "<>"
        if text == "<>" and bname and bname in doc.blocks:    # fix round m1: the source's own rendered text (a
            got = [e.plain_text() for e in doc.blocks[bname] if e.dxftype() == "MTEXT"]   # turn never re-rounds it)
            text = got[0] if got else text
        msp.delete_entity(d)
        if bname and bname in doc.blocks:
            doc.blocks.delete_block(bname, safe=False)
        msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=round(ang, 6), text=text, dimstyle=style, override=new_ov,
                           dxfattribs={"layer": layer}).render()
        n["dimensions"] += 1
    doc.header["$INSUNITS"] = 4
    doc.header["$LTSCALE"] = 0.5 * MM_PER_M
    turn_truth(truth, turn, offsets)
    return n


# --- the stress family (robustness round R1, 4 Dec 2026) ------------------------------------------------------------
# Variants that a drafting office or a survey export makes of one drawing and that must never crash the reader: odd
# turns, a mirror, millimetres / centimetres / metres (one with no $INSUNITS), national-grid coordinates far from the
# origin (1e5 to 2.6e6 m), a tiny noise on every drawn vertex (``noise`` times the building frame's diagonal, a few
# hundredths of a millimetre: endpoints that no longer meet exactly) and duplicated entities (``dup`` of the lines,
# polylines, arcs, circles and hatches drawn twice, as a copy-paste leaves them). ``thin``: drawn on ``thin_pairs``
# first. Never in ``STYLES`` (no default report draws them); ``stress_far`` is a pure move (no turn, no mirror, the
# source's own unit and plan layout): its reading must equal the source's after the move back.
STRESS = {
    "stress_t7": {"turn": 7.0, "mirror": False, "unit": "mm", "insunits": True, "shift": (0.0, 0.0), "noise": 0.0,
                  "dup": 0.0, "thin": False},
    "stress_t23": {"turn": 23.0, "mirror": True, "unit": "cm", "insunits": True, "shift": (1.0e5, 2.0e5), "noise": 0.0,
                   "dup": 0.0, "thin": False},
    "stress_t53": {"turn": 53.0, "mirror": False, "unit": "m", "insunits": True, "shift": (0.0, 0.0), "noise": 1e-6,
                   "dup": 0.1, "thin": True},
    "stress_t81": {"turn": 81.0, "mirror": True, "unit": "mm", "insunits": True, "shift": (6.0e5, 4.0e5),
                   "noise": 1e-6, "dup": 0.0, "thin": False},
    "stress_t133": {"turn": 133.0, "mirror": True, "unit": "cm", "insunits": False, "shift": (0.0, 0.0), "noise": 0.0,
                    "dup": 0.1, "thin": True},
    "stress_far": {"turn": 0.0, "mirror": False, "unit": None, "insunits": True, "shift": (2.6e6, 1.2e6),
                   "noise": 0.0, "dup": 0.0, "thin": False},
}
DUP_TYPES = ("LINE", "LWPOLYLINE", "ARC", "CIRCLE", "HATCH")


def apply_stress(doc, truth: dict, spec: dict, seed: int) -> dict:
    """A ``STRESS`` variant on a drawing and its truth (in place; the transform of ``apply_turn`` with the variant's
    turn, mirror, unit and grid shift, then the noise and the duplicates drawn with ``seed``)."""
    from ezdxf.entities import DimStyleOverride   # noqa: F401 - the override reader below

    turn, mirror = float(spec["turn"]), bool(spec["mirror"])
    shift = tuple(float(v) for v in spec["shift"])
    upm0 = _upm(truth)
    unit = spec.get("unit")
    upm = UNITS[unit][0] if unit else upm0
    f = upm / upm0
    q = _turn(turn, mirror)
    relayout = mirror or abs(turn % 360.0) > 1e-9
    sheets, offsets = turned_layout(truth, turn, mirror) if relayout else ([], None)
    rng = random.Random(seed)
    frames = _frames(truth)
    diag = math.hypot(*(lambda b: (b[2] - b[0], b[3] - b[1]))(unary_union([b for _l, _o, b in frames]).bounds)) \
        if frames else 10.0
    amp = float(spec.get("noise") or 0.0) * diag * upm
    cur = {"d": (0.0, 0.0)}

    def P(v, jitter: bool = False):                      # a drawing point (old units) -> new units, moved
        x, y = q((float(v[0]) * f, float(v[1]) * f))
        x, y = x + (cur["d"][0] + shift[0]) * upm, y + (cur["d"][1] + shift[1]) * upm
        if jitter and amp > 0.0:
            x, y = x + rng.uniform(-amp, amp), y + rng.uniform(-amp, amp)
        return (round(x, 6), round(y, 6))

    def plan_offset(v) -> tuple:
        if not sheets:
            return (0.0, 0.0)
        pt = Point(float(v[0]) / upm0, float(v[1]) / upm0)
        k = min(range(len(sheets)), key=lambda i: (sheets[i].distance(pt), i))
        return offsets[k]

    def ang(a: float) -> float:
        return round(_dir_deg(a, turn, mirror) % 360.0, 6)

    sb = -1.0 if mirror else 1.0                         # a bulge's sign flips with the mirror
    msp = doc.modelspace()
    n = {"entities": 0, "dimensions": 0, "duplicates": 0}
    if not relayout and abs(f - 1.0) < 1e-12 and not amp and not spec.get("dup"):
        # a pure move (``stress_far``): every entity moved as it is (a dimension with its own drawn block), nothing
        # redrawn, so that the reading can be compared with the source's
        dx, dy = shift[0] * upm, shift[1] * upm
        moved_blocks = set()
        for e in list(msp):
            n["entities"] += 1
            e.translate(dx, dy, 0.0)
            bname = e.dxf.get("geometry") if e.dxftype() == "DIMENSION" else None
            if bname and bname in doc.blocks and bname not in moved_blocks:
                moved_blocks.add(bname)
                for be in doc.blocks[bname]:
                    be.translate(dx, dy, 0.0)
                n["dimensions"] += 1
        if not spec.get("insunits", True):
            doc.header["$INSUNITS"] = 0
        turn_truth(truth, turn, offsets, mirror, unit, shift)
        return n
    dims = []
    for e in list(msp):
        t = e.dxftype()
        n["entities"] += 1
        cur["d"] = plan_offset(_rep_point(e))
        if t == "LINE":
            e.dxf.start, e.dxf.end = P(e.dxf.start, True), P(e.dxf.end, True)
        elif t == "LWPOLYLINE":
            pts = [(*P((x, y), True), sw * f, ew * f, sb * b) for x, y, sw, ew, b in e.get_points("xyseb")]
            e.set_points(pts, format="xyseb")
            if e.dxf.hasattr("const_width"):
                e.dxf.const_width = e.dxf.const_width * f
        elif t == "CIRCLE":
            e.dxf.center, e.dxf.radius = P(e.dxf.center, True), e.dxf.radius * f
        elif t == "ARC":
            a0, a1 = float(e.dxf.start_angle), float(e.dxf.end_angle)
            e.dxf.center, e.dxf.radius = P(e.dxf.center, True), e.dxf.radius * f
            e.dxf.start_angle, e.dxf.end_angle = (ang(a1), ang(a0)) if mirror else (ang(a0), ang(a1))
        elif t == "TEXT":
            e.dxf.insert = P(e.dxf.insert)
            if e.dxf.hasattr("align_point"):
                e.dxf.align_point = P(e.dxf.align_point)
            e.dxf.height = e.dxf.height * f
            e.dxf.rotation = round((float(e.dxf.get("rotation", 0.0)) + turn) % 360.0, 6)   # readable: turned only
        elif t == "HATCH":
            for path_ in e.paths:
                if not hasattr(path_, "vertices"):
                    raise ValueError("stress: a hatch with edge paths")
                path_.vertices = [(*P((v[0], v[1]), True), sb * float(v[2]) if len(v) > 2 else 0.0)
                                  for v in path_.vertices]
            if not e.dxf.solid_fill:
                e.set_pattern_scale(float(e.dxf.get("pattern_scale", 1.0)) * f)
                e.set_pattern_angle((float(e.dxf.get("pattern_angle", 0.0)) + turn) % 360.0)
        elif t == "DIMENSION":
            dims.append(e)
        elif t == "POINT":
            e.dxf.location = P(e.dxf.location)
        else:
            raise ValueError(f"stress: entity {t} not handled")
    for d in dims:
        cur["d"] = plan_offset(_rep_point(d))
        ov = DimStyleOverride(d).dimstyle_attribs
        new_ov = {}
        for k, v in ov.items():
            if k in ("dimtxt", "dimasz", "dimtsz", "dimexo", "dimexe", "dimgap", "dimdle", "dimcen", "dimdli"):
                new_ov[k] = float(v) * f
            elif k == "dimlfac":
                new_ov[k] = float(v) / f                 # the measurement still in the same text unit
            else:
                new_ov[k] = v
        base, p1, p2 = P(d.dxf.defpoint), P(d.dxf.defpoint2), P(d.dxf.defpoint3)
        layer, style = d.dxf.layer, d.dxf.get("dimstyle", "EZDXF")
        bname = d.dxf.get("geometry")
        text = d.dxf.get("text", "<>") or "<>"
        if text == "<>" and bname and bname in doc.blocks:
            got = [e.plain_text() for e in doc.blocks[bname] if e.dxftype() == "MTEXT"]
            text = got[0] if got else text
        a = ang(float(d.dxf.get("angle", 0.0)))
        msp.delete_entity(d)
        if bname and bname in doc.blocks:
            doc.blocks.delete_block(bname, safe=False)
        msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=a, text=text, dimstyle=style, override=new_ov,
                           dxfattribs={"layer": layer}).render()
        n["dimensions"] += 1
    if spec.get("dup"):
        for e in [e for e in msp if e.dxftype() in DUP_TYPES]:
            if rng.random() < float(spec["dup"]):
                msp.add_entity(e.copy())
                n["duplicates"] += 1
    if unit:
        doc.header["$INSUNITS"] = UNITS[unit][1] if spec.get("insunits", True) else 0
        doc.header["$LTSCALE"] = 0.5 * upm
    elif not spec.get("insunits", True):
        doc.header["$INSUNITS"] = 0
    turn_truth(truth, turn, offsets, mirror, unit, shift)
    if not spec.get("insunits", True):
        truth["drawing"]["insunits"] = 0
        truth.setdefault("style", {})["insunits"] = 0
    return n


PLAN_MARGIN_M = 6.0           # mm_turned: a plan's frame grown by this (its dimensions, axes and title) ...
PLAN_GAP_M = 14.0             # ... and the turned plans laid side by side this far apart (no frame overlaps another)


def _rep_point(e) -> tuple:
    t = e.dxftype()
    if t == "LINE":
        return tuple(e.dxf.start)[:2]
    if t == "LWPOLYLINE":
        return tuple(next(iter(e.get_points("xy")), (0.0, 0.0)))
    if t in ("CIRCLE", "ARC"):
        return tuple(e.dxf.center)[:2]
    if t == "TEXT":
        return tuple(e.dxf.insert)[:2]
    if t == "HATCH":
        for path_ in e.paths:
            if getattr(path_, "vertices", None):
                return tuple(path_.vertices[0])[:2]
        return (0.0, 0.0)
    if t == "DIMENSION":
        return tuple(e.dxf.defpoint2)[:2]
    if t == "POINT":
        return tuple(e.dxf.location)[:2]
    return (0.0, 0.0)


def turned_layout(truth: dict, turn: float = TURN_DEG, mirror: bool = True) -> tuple:
    """``(sheets, offsets)``: each plan's frame on the sheet (drawing metres, before the turn: the building frame, every
    level's ``_frames`` united, at the plan's origin) and the move (new metres) that lays the turned plans side by side, ``PLAN_GAP_M`` apart, from x = 0 in plan
    order (turned in place their frames would overlap, and the scorer finds a hatch's level by its frame)."""
    q = _turn(turn, mirror)
    frames = _frames(truth)
    building = unary_union([b for _lid, _o, b in frames]).envelope if frames else box(-1.0, -1.0, 1.0, 1.0)
    sheets, offsets, cursor = [], [], 0.0
    for pl in (truth.get("drawing") or {}).get("plans") or []:
        o = pl["origin_m"]            # fix round m2: all plans share one building frame (the axis grid spans it)
        sheet = affinity.translate(building, o[0], o[1])
        sheets.append(sheet)
        grown = sheet.buffer(PLAN_MARGIN_M, join_style=2)
        pts = [q(p) for p in grown.exterior.coords]
        x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
        x1 = max(p[0] for p in pts)
        offsets.append((round(cursor - x0, 4), round(-y0, 4)))
        cursor += (x1 - x0) + PLAN_GAP_M
    return sheets, offsets


def _tp(q, c):
    def mv(p):
        x, y = q(p)
        return [FC.r6(x - c[0]), FC.r6(y - c[1])]
    return mv


def turn_truth(truth: dict, turn: float = TURN_DEG, offsets: Optional[list] = None, mirror: bool = True,
               unit: str = "mm", shift: tuple = (0.0, 0.0)) -> None:
    """The truth in the mirrored, turned frame (in place): every point by the mirror and the turn, then moved so that the
    first level's walls start at the origin; the plan origins moved with it and with each plan's own move
    (``offsets``, ``turned_layout``; sheet = truth + origin stays true);
    rooms keep their canonical rings; a stair box becomes the box of its turned corners. ``mirror``, ``unit`` (the
    drawing's new unit, ``UNITS``) and ``shift`` (metres added to every plan origin: a national grid) for the stress
    family (R1, 4 Dec 2026); the defaults are ``mm_turned``'s."""
    q = _turn(turn, mirror)
    levels = truth.get("levels") or []
    per_level = truth.get("per_level") or {}
    first = per_level.get(levels[0]["id"]) if levels else None
    rects = [wall_rect(w) for w in (first or {}).get("walls") or []]
    if not rects:
        rects = [wall_rect(w) for lv in per_level.values() for w in lv.get("walls") or []]
    turned = unary_union([Polygon([q(p) for p in r.exterior.coords]) for r in rects])
    c = (turned.bounds[0], turned.bounds[1]) if not turned.is_empty else (0.0, 0.0)
    mv = _tp(q, c)
    for lv in per_level.values():
        for w in lv.get("walls") or []:
            w["start"], w["end"] = mv(w["start"]), mv(w["end"])
        for kind in ("doors", "windows", "openings"):
            for o in lv.get(kind) or []:
                if o.get("center"):
                    o["center"] = mv(o["center"])
        for rm in lv.get("rooms") or []:
            if rm.get("polygon"):
                rm["polygon"] = [FC.rp(p) for p in FC._canon([tuple(mv(p)) for p in rm["polygon"]])]
            if rm.get("centroid"):
                rm["centroid"] = mv(rm["centroid"])
        for s in lv.get("stairs") or []:
            if s.get("center"):
                s["center"] = mv(s["center"])
            if s.get("box"):
                (x0, y0), (x1, y1) = s["box"]
                pts = [mv(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
                s["corners"] = pts                   # fix round m3: the turned footprint itself ...
                s["box"] = [[min(p[0] for p in pts), min(p[1] for p in pts)],
                            [max(p[0] for p in pts), max(p[1] for p in pts)]]
                s["box_is_envelope"] = True          # ... and box only its envelope
    drawing = truth.setdefault("drawing", {})
    for k, pl in enumerate(drawing.get("plans") or []):
        o = q(pl["origin_m"])
        d = offsets[k] if offsets and k < len(offsets) else (0.0, 0.0)
        pl["origin_m"] = [round(o[0] + c[0] + d[0] + shift[0], 4), round(o[1] + c[1] + d[1] + shift[1], 4)]
    um = drawing.get("unfilled_material") or {}
    for lid, recs in um.items():
        out = []
        for rec in recs:
            shell = [tuple(mv(p)) for p in rec["shell"]]
            holes = [[tuple(mv(p)) for p in h] for h in rec.get("holes") or []]
            out.append(_poly_rec(Polygon(shell, holes)))
        um[lid] = out
    for lid, items in (truth.get("lookalikes") or {}).items():
        for it in items:
            it["lines"] = [[mv(a), mv(b)] for a, b in it["lines"]]
            it["band"]["start"], it["band"]["end"] = mv(it["band"]["start"]), mv(it["band"]["end"])
    if unit is not None:                             # None: the source's own unit (``stress_far``)
        upm, ins = UNITS[unit]
        drawing["units_per_metre"] = upm
        drawing["insunits"] = ins
        st = truth.setdefault("style", {})
        st["unit"], st["insunits"] = unit, ins
    truth["units"] = (f"building metres, {'mirrored (x -> -x) and ' if mirror else ''}turned {turn:g} degrees, the "
                      f"first level's walls from the origin")


# --- look-alikes ----------------------------------------------------------------------------------------------------

def _doors(tl: dict) -> list:
    return [tuple(d["center"]) for d in tl.get("doors") or [] if d.get("center")]


def _near_door(geom, doors: list, reach: float) -> bool:
    return any(geom.distance(Point(p)) < reach for p in doors)


def _walls_u(tl: dict):
    return unary_union([wall_rect(w) for w in tl.get("walls") or []]) if tl.get("walls") else Polygon()


def _pair_lines(a, b, width: float, cap_end: bool = False, cap_start: bool = False) -> list:
    """Two lines ``width`` apart about the centre line a-b (and a cap at a free end)."""
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    nx, ny = -uy * width / 2, ux * width / 2
    l1 = ((a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny))
    l2 = ((a[0] - nx, a[1] - ny), (b[0] - nx, b[1] - ny))
    out = [l1, l2]
    if cap_end:
        out.append((l1[1], l2[1]))
    if cap_start:
        out.append((l1[0], l2[0]))
    return out


def _railings(tl: dict, rng: random.Random) -> list:
    """A railing pair along each stair's open long side (no truth wall along it), inside the stair box."""
    walls, doors = _walls_u(tl), _doors(tl)
    rooms = unary_union([Polygon(r["polygon"]).buffer(0) for r in tl.get("rooms") or [] if len(r.get("polygon") or [])
                         >= 3]) if tl.get("rooms") else Polygon()
    out = []
    for s in tl.get("stairs") or []:
        if not s.get("box"):
            continue
        (x0, y0), (x1, y1) = s["box"]
        w, h = x1 - x0, y1 - y0
        if min(w, h) < 0.5 or max(w, h) / max(min(w, h), 1e-6) < 1.25:
            continue                                 # a near-square box (an L or a landing) has no long side
        if w >= h:
            sides = [((x0, y0), (x1, y0), (0.0, 1.0)), ((x0, y1), (x1, y1), (0.0, -1.0))]
        else:
            sides = [((x0, y0), (x0, y1), (1.0, 0.0)), ((x1, y0), (x1, y1), (-1.0, 0.0))]
        for a, b, (nx, ny) in sides:
            side = LineString([a, b])
            if side.intersection(walls.buffer(0.15)).length >= 0.5 * side.length:
                continue                             # a wall runs along it: no open side
            width = rng.choice(RAIL_WIDTHS_M)
            off = 0.02 + width / 2
            L = side.length
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            ca = (a[0] + ux * 0.03 + nx * off, a[1] + uy * 0.03 + ny * off)
            cb = (b[0] - ux * 0.03 + nx * off, b[1] - uy * 0.03 + ny * off)
            band = LineString([ca, cb]).buffer(width / 2, cap_style=2)
            if band.intersection(walls).area > 0.01 * band.area or _near_door(band, doors, 0.45):
                continue
            if rooms.is_empty or band.intersection(rooms).area < 0.95 * band.area:
                continue
            out.append({"kind": "railing", "band": (ca, cb, width), "lines": _pair_lines(ca, cb, width, True, True)})
    return out


def _is_kitchen(r: dict) -> bool:
    lab = FC_fold(r.get("label") or "")
    return (r.get("room_type") or "") == "kitchen" or "MUTFAK" in lab


def FC_fold(text: str) -> str:
    from wenart.textfold import fold_ascii
    return fold_ascii(text).upper()


def _ring_edges(poly) -> list:
    cs = FC._canon(list(poly.exterior.coords)[:-1])
    return [(cs[i], cs[(i + 1) % len(cs)]) for i in range(len(cs))]


def _counters(tl: dict, rng: random.Random, fixtures: Optional[list] = None) -> list:
    """A kitchen counter front line ``COUNTER_DEPTH_M`` from a free wall of each kitchen: the wall with the most drawn
    kitchen fixtures (furniture outlines, ``drawn_fixtures``) within 1 m when the room has any (fix round F5), else the
    longest."""
    doors = _doors(tl)
    out = []
    for r in tl.get("rooms") or []:
        if not _is_kitchen(r) or len(r.get("polygon") or []) < 3:
            continue
        poly = Polygon(r["polygon"]).buffer(0)
        if poly.geom_type != "Polygon":
            continue
        fx = [f for f in fixtures or [] if poly.contains(f.representative_point())]
        best = None
        for a, b in _ring_edges(poly):
            L = math.dist(a, b)
            if L < 1.5:
                continue
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            nx, ny = -uy, ux                         # the ring is counter-clockwise: the room on the left
            run = min(L, COUNTER_MAX_M) - 0.04
            ca = (a[0] + ux * 0.02 + nx * COUNTER_DEPTH_M, a[1] + uy * 0.02 + ny * COUNTER_DEPTH_M)
            cb = (ca[0] + ux * run, ca[1] + uy * run)
            ln = LineString([ca, cb])
            strip = LineString([(a[0] + ux * 0.02, a[1] + uy * 0.02), (a[0] + ux * (run + 0.02),
                                                                       a[1] + uy * (run + 0.02))])
            if not poly.buffer(0.005).contains(ln) or _near_door(strip, doors, 0.6) or _near_door(ln, doors, 0.9):
                continue
            near = strip.buffer(1.0, cap_style=2)
            on = round(sum(f.intersection(near).area for f in fx), 4)
            if best is None or (on, round(run, 6)) > (best[0], round(best[1], 6)):
                best = (on, run, ca, cb)
        if best:
            out.append({"kind": "counter", "band": (best[2], best[3], 0.0), "lines": [(best[2], best[3])],
                        "by_fixtures": best[0] > 0})
    return out


def _low_walls(tl: dict, rng: random.Random) -> list:
    """A low parapet or shelf pair across the middle of each large room (``LOW_WALL_MIN_M2``), wall to wall or stopping
    short with a cap."""
    doors, walls = _doors(tl), _walls_u(tl)
    out = []
    for r in tl.get("rooms") or []:
        if (r.get("room_type") or "other") in ("balcony", "hall", "stair", "shaft") or len(r.get("polygon") or []) < 3:
            continue
        poly = Polygon(r["polygon"]).buffer(0)
        if poly.geom_type != "Polygon" or poly.area < LOW_WALL_MIN_M2:
            continue
        mrr = poly.minimum_rotated_rectangle
        cs = list(mrr.exterior.coords)
        e0, e1 = (cs[1][0] - cs[0][0], cs[1][1] - cs[0][1]), (cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
        short = e0 if math.hypot(*e0) <= math.hypot(*e1) else e1
        Ls = math.hypot(*short)
        nx, ny = short[0] / Ls, short[1] / Ls
        c = poly.centroid
        if not poly.contains(c):
            continue
        cross = LineString([(c.x - nx * 50, c.y - ny * 50), (c.x + nx * 50, c.y + ny * 50)]).intersection(poly)
        segs = [cross] if cross.geom_type == "LineString" else [g for g in getattr(cross, "geoms", [])
                                                               if g.geom_type == "LineString"]
        seg = next((g for g in segs if g.distance(c) < 1e-6), None)
        if seg is None or seg.length < 2.0:
            continue
        p0, p1 = seg.coords[0], seg.coords[-1]
        width = rng.choice(LOW_WALL_WIDTHS_M)
        full = rng.random() < 0.5
        frac = 1.0 if full else rng.choice((0.5, 0.55, 0.6, 0.65))
        a = p0
        b = (p0[0] + (p1[0] - p0[0]) * frac, p0[1] + (p1[1] - p0[1]) * frac)
        band = LineString([a, b]).buffer(width / 2, cap_style=2)
        if band.difference(poly.buffer(0.01, join_style=2)).area > 0.02 * band.area or _near_door(band, doors, 0.8):
            continue
        if band.intersection(walls).area > 0.01 * band.area:
            continue                                 # fix round m6: never over a truth wall
        if any(band.intersects(box(*s_["box"][0], *s_["box"][1]).buffer(0.3)) for s_ in tl.get("stairs") or []
               if s_.get("box")):
            continue                                 # never across a stair
        out.append({"kind": "low_wall", "band": (a, b, width), "lines": _pair_lines(a, b, width, cap_end=not full),
                    "span": "wall_to_wall" if full else "partial"})
    return out


def _fixture_screen(poly, fixtures: list, doors: list) -> Optional[tuple]:
    """The screen on the open side of a drawn shower tray or bathtub inside the bathroom ``poly`` (a rectangle of
    ``FIXTURE_M2``, sides of 0.6 m or more): along its side farthest from the room's boundary, 2 cm outside it, the
    whole side for a tray (up to 1.2 m), ``SCREEN_M`` for a tub; None when the room has none."""
    best = None
    edge = poly.exterior
    for fx in fixtures:
        if not poly.buffer(0.02).contains(fx) or not FIXTURE_M2[0] <= fx.area <= FIXTURE_M2[1]:
            continue
        mrr = fx.minimum_rotated_rectangle
        if mrr.geom_type != "Polygon" or fx.area < 0.95 * mrr.area:
            continue
        cs = list(mrr.exterior.coords)[:4]
        sides = [(cs[i], cs[(i + 1) % 4]) for i in range(4)]
        if min(math.dist(a, b) for a, b in sides) < 0.6:
            continue
        c = mrr.centroid
        for a, b in sides:
            L = math.dist(a, b)
            mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            free = edge.distance(mid)
            if free < 0.3:
                continue
            ox, oy = mid.x - c.x, mid.y - c.y
            k = math.hypot(ox, oy) or 1.0
            ox, oy = ox / k * 0.02, oy / k * 0.02
            run = min(L, 1.2) if fx.area <= 1.2 else min(L, SCREEN_M)
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            a2 = (a[0] + ox, a[1] + oy)
            b2 = (a2[0] + ux * run, a2[1] + uy * run)
            ln = LineString([a2, b2])
            if not poly.buffer(0.005).contains(ln) or _near_door(ln, doors, 0.6):
                continue
            key = (-free, round(a2[0], 4), round(a2[1], 4))
            if best is None or key < best[0]:
                best = (key, a2, b2)
    return (best[1], best[2]) if best else None


def _screens(tl: dict, rng: random.Random, fixtures: Optional[list] = None) -> list:
    """A shower screen line in each bathroom: on the open side of a drawn tray or tub (``_fixture_screen``), else
    ``SCREEN_M`` from the corner farthest from the doors."""
    doors = _doors(tl)
    out = []
    for r in tl.get("rooms") or []:
        if (r.get("room_type") or "") != "bathroom" or len(r.get("polygon") or []) < 3:
            continue
        poly = Polygon(r["polygon"]).buffer(0)
        if poly.geom_type != "Polygon" or poly.area < 2.5:
            continue
        got = _fixture_screen(poly, fixtures or [], doors)
        if got:
            out.append({"kind": "shower_screen", "band": (got[0], got[1], 0.0), "lines": [got]})
            continue
        cs = FC._canon(list(poly.exterior.coords)[:-1])
        n = len(cs)
        cands = []
        for i in range(n):
            pv, c, nx_ = cs[i - 1], cs[i], cs[(i + 1) % n]
            l1, l2 = math.dist(c, nx_), math.dist(c, pv)
            if l1 < SCREEN_M + 0.1 or l2 < SCREEN_M + 0.1:
                continue
            e1 = ((nx_[0] - c[0]) / l1, (nx_[1] - c[1]) / l1)
            e2 = ((pv[0] - c[0]) / l2, (pv[1] - c[1]) / l2)
            if abs(e1[0] * e2[0] + e1[1] * e2[1]) > 0.05 or e1[0] * e2[1] - e1[1] * e2[0] < 0:
                continue                             # a right-angled convex corner only
            a = (c[0] + e2[0] * SCREEN_M, c[1] + e2[1] * SCREEN_M)
            b = (a[0] + e1[0] * SCREEN_M, a[1] + e1[1] * SCREEN_M)
            ln = LineString([a, b])
            if not poly.buffer(0.005).contains(ln):
                continue
            far = min((ln.distance(Point(p)) for p in doors), default=99.0)
            if far < 0.6:
                continue
            cands.append((-far, i, a, b))
        if cands:
            _f, _i, a, b = min(cands)
            out.append({"kind": "shower_screen", "band": (a, b, 0.0), "lines": [(a, b)]})
    return out


def place_lookalikes(truth: dict, seed: int, fixtures: Optional[dict] = None, kitchen: Optional[dict] = None) -> dict:
    """``{level id: [item]}``: the look-alikes of each level (truth frame), each with its layer class; deterministic in
    the truth, the seed and the drawn fixtures (``{level id: [Polygon]}``, ``drawn_fixtures``: sanitary ones for the
    shower screens, furniture ones for the counters)."""
    out = {}
    fixtures, kitchen = fixtures or {}, kitchen or {}
    name = truth.get("project") or ""
    for lv in truth.get("levels") or []:
        lid = lv["id"]
        tl = (truth.get("per_level") or {}).get(lid) or {}
        rng = random.Random(f"{seed}:{name}:{lid}")
        items = _railings(tl, rng) + _counters(tl, rng, kitchen.get(lid)) + _low_walls(tl, rng) + \
            _screens(tl, rng, fixtures.get(lid))
        recs = []
        for k, it in enumerate(items):
            a, b, width = it["band"]
            rec = {"id": f"la_{lid}_{k + 1:03d}", "kind": it["kind"], "layer_class": rng.choice(LOOKALIKE_LAYERS),
                   "band": {"start": FC.rp(a), "end": FC.rp(b), "width": round(width, 4)},
                   "lines": [[FC.rp(p), FC.rp(q)] for p, q in it["lines"]]}
            for key in ("span", "by_fixtures"):
                if key in it:
                    rec[key] = it[key]
            if rec["kind"] == "low_wall" and rec["layer_class"] != "own":     # fix round F3: the draftsman's cue
                rec["cue"] = random.Random(f"{seed}:{name}:{lid}:cue:{k}").choice(LOW_WALL_CUES)
            recs.append(rec)
        if recs:
            out[lid] = recs
    return out


def drawn_fixtures(doc, truth: dict, role: str = "sanitary") -> dict:
    """``{level id: [Polygon]}``: the closed outlines on the drawing's layer of ``role`` (sanitary: trays, tubs, basins,
    where a shower screen may stand; furniture: the kitchen runs, where a counter front stands), truth frame."""
    lay = _layers(truth).get(role)
    if not lay:
        return {}
    upm, frames = _upm(truth), _frames(truth)
    out: dict = {}
    for e in doc.modelspace().query("LWPOLYLINE"):
        if e.dxf.layer != lay or not e.closed:
            continue
        pts = [(float(x) / upm, float(y) / upm) for x, y in e.get_points("xy")]
        if len(pts) < 3:
            continue
        poly = Polygon(pts).buffer(0)
        at = _level_of(poly, frames) if not poly.is_empty else None
        if at:
            out.setdefault(at[0], []).append(affinity.translate(poly, -at[1][0], -at[1][1]))
    return out


LOW_WALL_CUES = ("h=90", "h=100", "PARAPET h=90", "PARAPET h:100")


def _draw_cue(msp, truth: dict, rec: dict, origin: tuple, upm: float, layer: str) -> None:
    """A low wall's height text (fix round F3), beside the pair at its middle, along it, as a draftsman notes a wall
    that stops short of the ceiling; its place goes in the record (``cue_at``)."""
    from ezdxf.enums import TextEntityAlignment

    a, b, width = rec["band"]["start"], rec["band"]["end"], float(rec["band"]["width"])
    L = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    hh = float(((truth.get("style") or {}).get("heights") or {}).get("door_tag") or 0.09)
    off = width / 2 + 0.06 + hh / 2
    at = ((a[0] + b[0]) / 2 - uy * off, (a[1] + b[1]) / 2 + ux * off)
    ang = math.degrees(math.atan2(uy, ux)) % 180.0
    ang = ang - 180.0 if ang > 90.0 + 1e-9 else ang
    rec["cue_at"] = FC.rp(at)
    e = msp.add_text(rec["cue"], height=round(hh * upm, 4), rotation=round(ang, 3), dxfattribs={"layer": layer})
    e.set_placement((round((origin[0] + at[0]) * upm, 4), round((origin[1] + at[1]) * upm, 4)),
                    align=TextEntityAlignment.MIDDLE_CENTER)


def apply_lookalikes(doc, truth: dict, seed: int) -> dict:
    """``lookalikes``: the look-alikes drawn (LINE entities) and listed in the truth (``lookalikes``)."""
    upm = _upm(truth)
    origin = {lid: pl["origin_m"] for pl in (truth.get("drawing") or {}).get("plans") or []
              for lid in pl.get("levels") or []}
    items = place_lookalikes(truth, seed, drawn_fixtures(doc, truth), drawn_fixtures(doc, truth, "furniture"))
    msp = doc.modelspace()
    counts: dict = {}
    for lid, recs in items.items():
        ox, oy = origin.get(lid, (0.0, 0.0))
        for rec in recs:
            cls = rec["layer_class"]
            if cls == "wall":
                layer = _role_layer(truth, "wall")
            elif cls == "zero":
                layer = "0"
            else:
                role = OWN_ROLE[rec["kind"]]
                layer = _layers(truth).get(role) or OWN_FALLBACK[role]
                _ensure_layer(doc, layer, LAYER_COLOURS.get(role, 7))
            rec["layer"] = layer
            for p, q in rec["lines"]:
                msp.add_line((round((ox + p[0]) * upm, 4), round((oy + p[1]) * upm, 4)),
                             (round((ox + q[0]) * upm, 4), round((oy + q[1]) * upm, 4)), dxfattribs={"layer": layer})
            if rec.get("cue"):
                _draw_cue(msp, truth, rec, (ox, oy), upm, "0" if cls == "zero" else _role_layer(truth, "text"))
            key = f"{rec['kind']}|{cls}"
            counts[key] = counts.get(key, 0) + 1
    truth["lookalikes"] = items
    return counts


# --- one project, one bench -----------------------------------------------------------------------------------------

def _save(doc, path: Path) -> None:
    previous = getattr(ezdxf.options, FC._FIXED_META_OPTION)
    setattr(ezdxf.options, FC._FIXED_META_OPTION, True)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        doc.saveas(path)
    finally:
        setattr(ezdxf.options, FC._FIXED_META_OPTION, previous)


class UnsafeTarget(ValueError):
    """A style run that would write over its own source (fix round M1): nothing is written."""


def _inside(a: Path, b: Path) -> bool:
    """``a`` is ``b`` or lies inside it (resolved paths)."""
    a, b = Path(a).resolve(), Path(b).resolve()
    return a == b or b in a.parents


def check_target(src: Path, dst: Path) -> None:
    """Fix round M1: a project is never written onto its source, into it, or around it (the destination is wiped
    first)."""
    if _inside(dst, src) or _inside(src, dst):
        raise UnsafeTarget(f"refused: {dst} is {src} or holds it or lies inside it")


def _variant_seed(style: str, seed: int) -> Optional[int]:
    return seed if style == "lookalikes" or style in STRESS else None


def previous_output(dst: Path, style: str, seed: int, source: Optional[Path] = None) -> bool:
    """``dst`` is a project this tool wrote before in ``style`` with ``seed`` (its truth's ``style_variant``), from the
    source bench ``source`` when given (third review, F6: compared resolved)."""
    try:
        sv = json.loads((Path(dst) / FC.TRUTH_FILE).read_text(encoding="utf-8")).get("style_variant") or {}
    except (OSError, ValueError):
        return False
    return sv.get("style") == style and sv.get("seed") == _variant_seed(style, seed) and \
        sv.get("tool") == "wenart.datasets.bench_styles" and \
        (source is None or sv.get("source") == str(Path(source).resolve()))


class BadArguments(ValueError):
    """A style run asked for something that is not there (third review, F5): nothing is written."""


LEFTOVER = re.compile(r"^\.(?P<name>.+)\.(?:partial|old)-\d+$")


def bare_file_name(name) -> str:
    """Third review (F3): the truth's ``drawing.file`` is a bare file name (no folder, not absolute, no '..')."""
    if not isinstance(name, str) or not name or name in (".", "..") or "/" in name or "\\" in name or "\0" in name \
            or os.path.isabs(name):
        raise UnsafeTarget(f"refused: the drawing file {name!r} is no bare file name")
    return name


def check_file_target(path: Path, out_dir: Path) -> None:
    """Third review (F1): a file the tool writes is never a symbolic link, a hard-linked file (its other names would
    change with it), anything but a regular file, or a path resolving outside the output folder; ``--overwrite`` lifts
    none of this."""
    path, out_dir = Path(path), Path(out_dir)
    if out_dir.resolve() not in path.parent.resolve().parents and path.parent.resolve() != out_dir.resolve():
        raise UnsafeTarget(f"refused: {path} lies outside the output folder {out_dir}")
    if os.path.lexists(path):
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            raise UnsafeTarget(f"refused: {path} is a symbolic link (it would be written through)")
        if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
            raise UnsafeTarget(f"refused: {path} is not a regular file of one name (hard links: {st.st_nlink})")


def atomic_write(path: Path, data: bytes, out_dir: Path) -> None:
    """Write ``data`` to ``path`` through a temporary file in its folder and ``os.replace`` (a crash leaves the old
    file or the new one, never half of one), after ``check_file_target``."""
    path = Path(path)
    check_file_target(path, out_dir)
    tmp = path.parent / f".{path.name}.tmp-{os.getpid()}"
    if os.path.lexists(tmp):
        check_file_target(tmp, out_dir)
        tmp.unlink()
    with open(tmp, "xb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def read_regular(path: Path) -> Optional[bytes]:
    """The bytes of ``path`` when it is a regular file of one name, else None (never read through a link)."""
    if not os.path.lexists(path):
        return None
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode) or st.st_nlink > 1:
        return None
    return Path(path).read_bytes()


def clean_leftovers(out_dir: Path) -> list:
    """Remove the tool's own leftovers of a crashed run (``.<project>.partial-<pid>`` and ``.<project>.old-<pid>``
    folders, real folders only, never through a link), so a re-run resumes without ``--overwrite``."""
    gone = []
    if not Path(out_dir).is_dir():
        return gone
    for q in sorted(Path(out_dir).iterdir()):
        if LEFTOVER.match(q.name) and not os.path.islink(q) and q.is_dir():
            shutil.rmtree(q)
            gone.append(q.name)
    return gone


def check_destination(dst: Path, out_dir: Path, sources: list, style: str, seed: int, overwrite: bool,
                      source: Optional[Path] = None) -> None:
    """Second review (M1): a project folder is written only where it is safe: never a symlink, never resolving outside
    the output folder, never in or around ANY project of the source bench, and, when it exists, only a previous output
    of the same style and seed (``overwrite`` replaces anything else)."""
    dst, out_dir = Path(dst), Path(out_dir)
    if os.path.islink(dst):
        raise UnsafeTarget(f"refused: {dst} is a symbolic link (it would be written through)")
    if os.path.lexists(dst) and out_dir.resolve() not in dst.resolve().parents:
        raise UnsafeTarget(f"refused: {dst} resolves outside the output folder {out_dir}")
    for q in sources:
        if _inside(dst, q) or _inside(q, dst):
            raise UnsafeTarget(f"refused: {dst} is, holds or lies inside the source project {q}")
    if os.path.lexists(dst) and not overwrite and not previous_output(dst, style, seed, source):
        raise UnsafeTarget(f"refused: {dst} exists and is not an earlier {style} output of seed {seed} from "
                           f"{source or 'this source'} (--overwrite to replace it)")


def _wipe(dst: Path) -> None:
    """Remove an earlier output folder, loudly (never ``ignore_errors``: a folder that cannot be removed stops the
    run); a symbolic link is never followed (refused before, unlinked here if one appeared)."""
    dst = Path(dst)
    if os.path.islink(dst):
        raise UnsafeTarget(f"refused: {dst} is a symbolic link")
    if dst.is_dir():
        shutil.rmtree(dst)
    elif os.path.lexists(dst):
        dst.unlink()


def style_project(src: Path, dst: Path, style: str, seed: int = DEFAULT_SEED, restyle: bool = False,
                  out_dir: Optional[Path] = None, sources: Optional[list] = None, overwrite: bool = False) -> dict:
    """One bench project ``src`` drawn in ``style`` into ``dst`` (``plan.dxf``, the truth, the brief, the attribution);
    returns the counts of what changed. Refused (``UnsafeTarget``, nothing written) when ``dst`` is, holds or lies
    inside ``src``, when the source is already a style variant (its truth has ``style_variant``) unless ``restyle``,
    and by ``check_destination`` (``out_dir`` default ``dst``'s parent, ``sources`` default ``[src]``)."""
    if style not in STYLES and style not in STRESS:
        raise ValueError(f"unknown style {style!r} (one of {', '.join(STYLES + tuple(STRESS))})")
    src, dst = Path(src), Path(dst)
    out_root = Path(out_dir) if out_dir else dst.parent
    check_target(src, dst)
    check_destination(dst, out_root, sources or [src], style, seed, overwrite, src.parent)
    tpath = src / FC.TRUTH_FILE
    truth = json.loads(tpath.read_text(encoding="utf-8"))
    if truth.get("style_variant") and not restyle:
        raise UnsafeTarget(f"refused: {src} is already the style {truth['style_variant'].get('style')!r} "
                           f"(--restyle to draw a style of a style)")
    dfile = bare_file_name((truth.get("drawing") or {}).get("file") or FC.DXF_FILE)
    doc = ezdxf.readfile(str(src / dfile))
    previous = truth.get("style_variant")
    spec = STRESS.get(style)
    counts = {"thin_pairs": apply_thin_pairs(doc, truth)} if spec is None or spec["thin"] else {}
    if spec is not None:
        counts[style] = apply_stress(doc, truth, spec, seed)
        truth["style_variant"] = {"style": style, "seed": seed, "stress": {k: (list(v) if isinstance(v, tuple) else v)
                                                                            for k, v in spec.items()},
                                  "thin_max_m": THIN_MAX_M if spec["thin"] else None, "turn_deg": spec["turn"],
                                  "mirrored": spec["mirror"], "tool": "wenart.datasets.bench_styles",
                                  "source": str(src.parent.resolve())}
    elif style in ("layer0", "layer0_nocolour"):
        counts[style] = apply_layer0(doc, truth, keep_colour=style == "layer0")
    elif style == "lookalikes":
        counts["lookalikes"] = apply_lookalikes(doc, truth, seed)
    elif style == "mm_turned":
        counts["mm_turned"] = apply_turn(doc, truth)
    elif style == "pen_layers":
        counts["pen_layers"] = apply_pen_layers(doc, truth)
    elif style == "hatch_lines":
        counts["hatch_lines"] = apply_hatch_lines(doc, truth)
        counts["layer0"] = apply_layer0(doc, truth, keep_colour=False)     # combs on a layer that says nothing
    if spec is None:
        truth["style_variant"] = {"style": style, "seed": seed if style == "lookalikes" else None,
                                  "thin_max_m": THIN_MAX_M, "turn_deg": TURN_DEG if style == "mm_turned" else None,
                                  "mirrored": style == "mm_turned", "tool": "wenart.datasets.bench_styles",
                                  "source": str(src.parent.resolve())}
    if previous:
        truth["style_variant"]["restyled_from"] = previous
    # third review (F4): drawn into a fresh hidden folder beside it, then swapped in (a crash leaves the tool's own
    # leftovers, which the next run removes, never a half project)
    out_root.mkdir(parents=True, exist_ok=True)
    part = out_root / f".{dst.name}.partial-{os.getpid()}"
    if os.path.lexists(part):
        _wipe(part)
    (part / "truth").mkdir(parents=True)
    _save(doc, part / dfile)
    (part / FC.TRUTH_FILE).write_text(json.dumps(truth, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for extra in ("brief.yaml",):
        if (src / extra).is_file():
            (part / extra).write_bytes((src / extra).read_bytes())
    att = src / "ATTRIBUTION.md"
    if att.is_file():
        text = att.read_text(encoding="utf-8").rstrip("\n")
        if spec is not None:
            text += (f"\n- Stress variant `{style}` (wenart.datasets.bench_styles, seed {seed}): "
                     + ", ".join(f"{k} {v}" for k, v in spec.items()) + ".\n")
        else:
            text += (f"\n- Drawing style variant `{style}` (wenart.datasets.bench_styles): walls of at most "
                     f"{THIN_MAX_M:g} m drawn as two unfilled lines"
                     + {"layer0": ", every entity on layer 0 (colours kept)",
                        "layer0_nocolour": ", every entity on layer 0 (colours by layer, lost)", "mm_turned": f", millimetres, mirrored and turned "
                        f"{TURN_DEG:g} degrees", "lookalikes": f", non-wall look-alike lines added (seed {seed})",
                        "pen_layers": ", every layer renamed to a pen number",
                        "hatch_lines": ", every hatch exploded into its pattern lines, every entity on layer 0"}.get(
                         style, "")
                     + ".\n")
        (part / "ATTRIBUTION.md").write_text(text, encoding="utf-8")
    check_target(src, dst)                           # never a source (checked again just before the swap)
    check_destination(dst, out_root, sources or [src], style, seed, overwrite, src.parent)
    old = out_root / f".{dst.name}.old-{os.getpid()}"
    if os.path.lexists(dst):
        if os.path.lexists(old):
            _wipe(old)
        os.rename(dst, old)
    os.replace(part, dst)
    if os.path.lexists(old):
        _wipe(old)
    return counts


def style_bench(bench_dir: Path, out_dir: Path, style: str, seed: int = DEFAULT_SEED,
                only: Optional[list] = None, restyle: bool = False, overwrite: bool = False) -> dict:
    """Every project of ``bench_dir`` drawn in ``style`` into ``out_dir``, with the manifest (``style_variant`` added;
    with ``only``, an earlier manifest of the same style and seed keeps its other entries) and the floor counts copied;
    returns ``{project: counts}`` (a project that fails is listed with its error). Refused before anything is written
    (``UnsafeTarget``) when ``out_dir`` is, lies in or holds ``bench_dir``, a project of either would land on, in or
    around one of the other, a destination is a symlink or resolves outside ``out_dir`` or into any source project,
    a destination or the manifest holds something else than an earlier output of the same style and seed (unless
    ``overwrite``), or a source is already a style (unless ``restyle``)."""
    bench_dir, out_dir = Path(bench_dir), Path(out_dir)
    if not bench_dir.is_dir():
        raise BadArguments(f"refused: the bench {bench_dir} is no folder")
    if os.path.lexists(out_dir) and not out_dir.is_dir():
        raise UnsafeTarget(f"refused: the output {out_dir} exists and is no folder")
    projects = sorted(q for q in bench_dir.iterdir() if (q / FC.TRUTH_FILE).is_file())
    if _inside(out_dir, bench_dir) or _inside(bench_dir, out_dir):    # second review (M1-bench-level)
        raise UnsafeTarget(f"refused: the output folder {out_dir} is, lies in or holds the bench {bench_dir}")
    unknown = sorted(set(only or []) - {p.name for p in projects})
    if unknown:                                      # third review (F5)
        raise BadArguments(f"refused: --only names no project of the bench: {', '.join(unknown)}")
    todo = [p for p in projects if not only or p.name in only]
    source = bench_dir.resolve()
    for p in projects:
        check_target(p, out_dir / p.name)
        if _inside(out_dir, p):
            raise UnsafeTarget(f"refused: the output folder lies inside the project {p}")
    for p in todo:
        check_destination(out_dir / p.name, out_dir, projects, style, seed, overwrite, source)
        bare_file_name((json.loads((p / FC.TRUTH_FILE).read_text(encoding="utf-8")).get("drawing") or {}).get("file")
                       or FC.DXF_FILE)
        if not restyle:
            sv = json.loads((p / FC.TRUTH_FILE).read_text(encoding="utf-8")).get("style_variant")
            if sv:
                raise UnsafeTarget(f"refused: {p} is already the style {sv.get('style')!r} (--restyle to draw a style "
                                   f"of a style)")
    old_man = out_dir / "manifest.json"
    for f, src_f in ((old_man, bench_dir / "manifest.json"), (out_dir / "building_floors.json",
                                                              bench_dir / "building_floors.json")):
        check_file_target(f, out_dir)                # third review (F1): no link, no hard link, never outside
        if os.path.lexists(f) and os.path.lexists(src_f) and os.path.samefile(f, src_f):
            raise UnsafeTarget(f"refused: {f} is the source's own {src_f.name}")
    earlier: dict = {}
    if os.path.lexists(old_man):
        raw = read_regular(old_man)
        try:
            earlier = json.loads(raw.decode("utf-8")) if raw is not None else {}
        except (UnicodeDecodeError, ValueError):
            earlier = {}
        sv = earlier.get("style_variant") or {}
        same = sv.get("style") == style and sv.get("seed") == _variant_seed(style, seed) and \
            sv.get("source") == str(source)          # third review (F6, F7): one seed rule, the resolved source
        if not same and not overwrite:
            raise UnsafeTarget(f"refused: {old_man} belongs to another bench, source, style or seed "
                               f"(--overwrite to replace it)")
        if not same:
            earlier = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    clean_leftovers(out_dir)
    done = {}
    for p in todo:
        try:
            done[p.name] = style_project(p, out_dir / p.name, style, seed, restyle, out_dir, projects, overwrite)
        except UnsafeTarget:
            raise
        except Exception as exc:                     # noqa: BLE001 - one bad project never stops the bench
            done[p.name] = {"error": f"{type(exc).__name__}: {exc}"}
        print(f"{p.name}: {json.dumps(done[p.name], sort_keys=True)}", flush=True)
    man = bench_dir / "manifest.json"
    if man.is_file():
        m = json.loads(man.read_text(encoding="utf-8"))
        counts = dict(((earlier.get("style_variant") or {}).get("counts") or {}) if only else {})
        counts.update(done)                          # second review: --only keeps the other projects' entries
        m["style_variant"] = {"style": style, "seed": _variant_seed(style, seed), "source": str(source),
                              "counts": counts}
        m["projects"] = [e for e in m.get("projects") or [] if e.get("project") in counts]
        atomic_write(out_dir / "manifest.json", (json.dumps(m, ensure_ascii=False, indent=1) + "\n").encode("utf-8"),
                     out_dir)
    ff = bench_dir / "building_floors.json"
    if ff.is_file():
        atomic_write(out_dir / "building_floors.json", ff.read_bytes(), out_dir)
    return done


# --- measuring a style bench ----------------------------------------------------------------------------------------

def _read_aligned(project_dir: Path, read_dir: Path) -> Optional[tuple]:
    from wenart.datasets import bench as BN
    from wenart.reading_check import truth as TR

    bpath = Path(read_dir) / "building.json"
    if not bpath.is_file():
        return None
    name = Path(project_dir).name
    tpath = Path(project_dir) / FC.TRUTH_FILE
    truth = TR.synthetic_truth(name, tpath)
    meta = json.loads(tpath.read_text(encoding="utf-8"))
    truth["dataset"], truth["style"], truth["drawing"] = (meta.get("dataset") or {}, meta.get("style") or {},
                                                          meta.get("drawing") or {})
    b = json.loads(bpath.read_text(encoding="utf-8"))
    read, moves = BN.align(truth, TR.extract(b, project=name), b)
    return truth, meta, read, b, moves


def lookalike_hits(items: list, rr: list) -> list:
    """The read walls lying on each look-alike: a read wall within 5 degrees of it, at least half of its length (and
    0.3 m) inside the look-alike's band grown by 0.08 m across."""
    out = []
    for it in items:
        a, b = it["band"]["start"], it["band"]["end"]
        L = math.dist(a, b)
        if L < 1e-6:
            out.append([])
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        zone = LineString([a, b]).buffer(float(it["band"]["width"]) / 2 + 0.08, cap_style=2)
        hits = []
        for j, r in enumerate(rr):
            if not r.get("start") or not r.get("end"):
                continue
            lr = math.dist(r["start"], r["end"])
            if lr < 1e-6:
                continue
            vx, vy = (r["end"][0] - r["start"][0]) / lr, (r["end"][1] - r["start"][1]) / lr
            if abs(ux * vy - uy * vx) > math.sin(math.radians(5.0)):
                continue
            inside = LineString([r["start"], r["end"]]).intersection(zone).length
            if inside >= 0.3 and inside >= 0.5 * lr:
                hits.append(j)
        out.append(hits)
    return out


def measure_project(project_dir: Path, read_dir: Path) -> Optional[dict]:
    """One style project's extra numbers: thin truth walls read (bench pairs), rooms merged (bench errors), look-alikes
    read as walls (by ``kind|span|layer_class``; span ``-`` for a kind without one)."""
    from wenart.datasets import bench as BN
    from wenart.reading_check import truth as TR

    got = _read_aligned(project_dir, read_dir)
    if got is None:
        return None
    truth, meta, read, _b, moves = got
    material = BN.truth_material(Path(project_dir), truth)
    _stats, verdicts = BN.bench_wall_stats(truth, read, material)
    thin = {"truth": 0, "read": 0, "skipped": 0}
    for lid, v in verdicts.items():
        tt = TR.positives(((truth.get("per_level") or {}).get(lid) or {}).get("walls") or [])
        paired = {i for i, _ in v["pairs"]}
        for i, t in enumerate(tt):
            if float(t.get("thickness") or 0) > THIN_MAX_M + 1e-9:
                continue
            if i in v["truth_skip"]:
                thin["skipped"] += 1
                continue
            thin["truth"] += 1
            thin["read"] += i in paired
    la: dict = {}
    for lid, items in (meta.get("lookalikes") or {}).items():
        rl = (read.get("per_level") or {}).get(lid) or {}
        rr = rl.get("walls") or []
        troom = [Polygon(r["polygon"]).buffer(0) for r in ((truth.get("per_level") or {}).get(lid) or {}).get("rooms")
                 or [] if len(r.get("polygon") or []) >= 3]
        rroom = [Polygon(r["polygon"]).buffer(0) for r in rl.get("rooms") or [] if len(r.get("polygon") or []) >= 3]
        for it, hits in zip(items, lookalike_hits(items, rr)):
            key = f"{it['kind']}|{it.get('span') or '-'}|{it['layer_class']}"     # fix round m6: by span too
            rec = la.setdefault(key, {"drawn": 0, "read_as_wall": 0, "walls": 0, "room_split": 0})
            rec["drawn"] += 1
            rec["read_as_wall"] += bool(hits)
            rec["walls"] += len(hits)
            rec["room_split"] += room_split_at(it, troom, rroom)
    return {"thin_walls": thin, "lookalikes": la, "w7": w7_decisions(Path(read_dir), truth, meta, moves)}


def _move(p, mv: Optional[dict]) -> list:
    """A reading point moved onto the truth frame as ``bench.align`` moved its level (turn, then shift)."""
    if not mv:
        return [float(p[0]), float(p[1])]
    c, s_ = math.cos(math.radians(mv["rot_deg"])), math.sin(math.radians(mv["rot_deg"]))
    dx, dy = mv["shift_m"]
    return [c * p[0] - s_ * p[1] - dx, s_ * p[0] + c * p[1] - dy]


def _on_truth_wall(seg: dict, tt: list) -> bool:
    """A segment (a W7 wall, truth frame) lies on a truth wall: within 3 degrees, its centre line within the truth
    wall's half thickness plus 0.05 m, over half its length."""
    from wenart.datasets import bench as BN
    L = math.dist(seg["start"], seg["end"])
    if L < 1e-6:
        return False
    for t in tt:
        lent = dict(seg, thickness=t.get("thickness"))
        if BN.covered_length(lent, [t]) >= 0.5 * L:
            return True
    return False


def w7_decisions(read_dir: Path, truth: dict, meta: dict, moves: dict) -> dict:
    """W7's own record (``decisions_<level>.json``, kind ``thin_wall``) of a reading: candidates by rule and answer, and
    each kept one (answer ``wall``) moved onto the truth frame and judged: on a truth wall (a gain), on a look-alike (a
    false wall of a known kind), or on neither (a false wall). Empty for a reader without W7."""
    from wenart.reading_check import truth as TR

    out = {"candidates": 0, "kept": 0, "kept_on_truth": 0, "kept_on_lookalike": 0, "kept_other": 0,
           "kept_on_lookalike_by_kind": {}, "by_rule": {}}
    for f in sorted((Path(read_dir) / "reading_check").glob("decisions_*.json")):
        try:
            recs = json.loads(f.read_text(encoding="utf-8")).get("records") or []
        except (OSError, ValueError):
            continue
        for r in recs:
            if r.get("kind") != "thin_wall":
                continue
            out["candidates"] += 1
            key = f"{r.get('rule')}|{r.get('final_answer')}"
            out["by_rule"][key] = out["by_rule"].get(key, 0) + 1
            if r.get("final_answer") != "wall" or not r.get("line"):
                continue
            out["kept"] += 1
            lid = r.get("level_id")
            mv = (moves or {}).get(lid)
            a, b = _move(r["line"][0], mv), _move(r["line"][1], mv)
            seg = {"start": a, "end": b, "thickness": float((r.get("features") or {}).get("width") or 0.1)}
            tt = TR.positives(((truth.get("per_level") or {}).get(lid) or {}).get("walls") or [])
            items = (meta.get("lookalikes") or {}).get(lid) or []
            if _on_truth_wall(seg, tt):
                out["kept_on_truth"] += 1
            elif items and any(lookalike_hits(items, [seg])[k] for k in range(len(items))):
                out["kept_on_lookalike"] += 1
                kinds = [it["kind"] for it, h in zip(items, lookalike_hits(items, [seg])) if h]
                out["kept_on_lookalike_by_kind"][kinds[0]] = out["kept_on_lookalike_by_kind"].get(kinds[0], 0) + 1
            else:
                out["kept_other"] += 1
    return out


def room_split_at(item: dict, truth_rooms: list, read_rooms: list) -> bool:
    """The truth room holding a look-alike is read as two or more rooms (each covering a fifth of it or more) whose
    shared edge runs along the look-alike (within 0.25 m)."""
    a, b = item["band"]["start"], item["band"]["end"]
    mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    tp = next((t for t in truth_rooms if t.buffer(0.02).contains(mid)), None)
    if tp is None or tp.area <= 0:
        return False
    parts = [r for r in read_rooms if r.intersects(tp) and r.intersection(tp).area >= 0.2 * tp.area]
    if len(parts) < 2:
        return False
    zone = LineString([a, b]).buffer(float(item["band"]["width"]) / 2 + 0.25, cap_style=2)
    for i in range(len(parts)):
        for j in range(i + 1, len(parts)):
            edge = parts[i].boundary.intersection(parts[j].buffer(max(0.05, float(item["band"]["width"]) + 0.05)))
            inside = edge.intersection(zone).length
            if edge.length > 0 and inside >= 0.3 and inside >= 0.5 * edge.length:
                return True
    return False


def measure(style_dir: Path, work: Path) -> dict:
    """``measure_project`` over a style bench's readings, with the totals and the merged-room counts of the scores."""
    per, tot_thin = {}, {"truth": 0, "read": 0, "skipped": 0}
    tot_w7: dict = {}
    tot_la: dict = {}
    merged = {"all": 0, "drawn": 0}
    for p in sorted(Path(work).iterdir()):
        f = p / "bench_score.json"
        if not f.is_file():
            continue
        res = json.loads(f.read_text(encoding="utf-8"))
        m = measure_project(Path(style_dir) / p.name, p) if "error" not in res else None
        if m is None:
            continue
        left = set((res.get("drawn") or {}).get("left_out_levels") or [])
        for e in res.get("errors") or []:
            if e["class"].startswith("rooms merged"):
                merged["all"] += 1
                merged["drawn"] += e.get("level") not in left
        per[p.name] = m
        for k in tot_thin:
            tot_thin[k] += m["thin_walls"][k]
        for k, v in (m.get("w7") or {}).items():
            if isinstance(v, dict):
                d = tot_w7.setdefault(k, {})
                for k2, v2 in v.items():
                    d[k2] = d.get(k2, 0) + v2
            else:
                tot_w7[k] = tot_w7.get(k, 0) + v
        for key, rec in m["lookalikes"].items():
            t = tot_la.setdefault(key, {"drawn": 0, "read_as_wall": 0, "walls": 0, "room_split": 0})
            for k in t:
                t[k] += rec[k]
    tot_thin["recall"] = round(tot_thin["read"] / tot_thin["truth"], 4) if tot_thin["truth"] else None
    return {"projects": len(per), "thin_walls": tot_thin, "rooms_merged": merged, "lookalikes": dict(sorted(
        tot_la.items())), "w7": tot_w7, "per_project": per}


def compare(works: list, names: list, out_stem: Path) -> dict:
    """The per-kind table (recall, precision, F1; both measures) of several bench readings side by side (the first is
    the base): ``<out_stem>.json`` and ``.md``."""
    from wenart.datasets import bench as BN

    blocks = {}
    have = [{p.name for p in Path(w).iterdir() if (p / "bench_score.json").is_file()
             and "error" not in json.loads((p / "bench_score.json").read_text(encoding="utf-8"))} for w in works]
    common = set.intersection(*have) if have else set()     # the projects every reading read (a fair table)
    failed = sorted(set.union(*have) - common) if have else []
    for name, work in zip(names, works):
        results = {n: json.loads((Path(work) / n / "bench_score.json").read_text(encoding="utf-8"))
                   for n in sorted(common)}
        blocks[name] = {m: BN.aggregate(results, m) for m in BN.MEASURES}
    lines = [f"{len(common)} projects read in every one of: {', '.join(names)}"
             + (f" (left out, not read or failed in one of them: {', '.join(failed)})" if 0 < len(failed) <= 10 else
                f" ({len(failed)} left out, not read or failed in one of them)" if failed else "") + ".", "",
             "| style | measure | mean total | " + " | ".join(f"{k} R / P / F1" for k in BN.KINDS) + " |",
             "|---|---|---|" + "---|" * len(BN.KINDS)]
    for name in names:
        for m in BN.MEASURES:
            a = blocks[name][m]
            cells = []
            for k in BN.KINDS:
                s = a["per_kind"][k]
                cells.append(f"{s['recall']:.3f} / {s['precision']:.3f} / {s['f1']:.3f}")
            lines.append(f"| {name} | {BN.MEASURE_NAMES[m]} | {a['mean_total']} | " + " | ".join(cells) + " |")
    # fix round m4: the failures of each reading, and its mean with a failure counted as 0 (a crash a style causes is a
    # loss), over the projects every reading attempted
    tried = [{p.name for p in Path(w).iterdir() if (p / "bench_score.json").is_file()} for w in works]
    attempted = sorted(set.intersection(*tried)) if tried else []
    fails = {}
    lines += ["", f"Failures ({len(attempted)} projects every reading attempted; a failure counted as 0 in the second "
              "mean):", "", "| style | failures | mean total, failures as 0 (all-in / drawn levels) |", "|---|---|---|"]
    for name, work in zip(names, works):
        res = {n: json.loads((Path(work) / n / "bench_score.json").read_text(encoding="utf-8")) for n in attempted}
        bad = [n for n, r in res.items() if "error" in r]
        fails[name] = bad
        m0 = [0.0 if "error" in r else float(r.get("total") or 0.0) for r in res.values()]
        m1 = [0.0 if "error" in r else float((BN.measured(r, "drawn") or {}).get("total") or 0.0) for r in res.values()]
        mean = (lambda v: round(sum(v) / len(v), 2) if v else None)
        lines.append(f"| {name} | {len(bad)}{' (' + ', '.join(bad) + ')' if 0 < len(bad) <= 6 else ''} | "
                     f"{mean(m0)} / {mean(m1)} |")
        fails[name] = {"failed": bad, "mean_total_fail0": mean(m0), "mean_total_drawn_fail0": mean(m1)}
    base = names[0]
    lines += ["", "F1 change against the base (" + base + "):", "",
              "| style | measure | mean total | " + " | ".join(BN.KINDS) + " |", "|---|---|---|" + "---|" * len(BN.KINDS)]
    for name in names[1:]:
        for m in BN.MEASURES:
            a, b0 = blocks[name][m], blocks[base][m]
            cells = [f"{a['per_kind'][k]['f1'] - b0['per_kind'][k]['f1']:+.3f}" for k in BN.KINDS]
            dt = (a["mean_total"] or 0) - (b0["mean_total"] or 0)
            lines.append(f"| {name} | {BN.MEASURE_NAMES[m]} | {dt:+.2f} | " + " | ".join(cells) + " |")
    out = {"projects": sorted(common), "left_out": failed, "attempted": attempted, "failures": fails}
    out.update({n: {m: {"mean_total": blocks[n][m]["mean_total"], "scored": blocks[n][m]["scored"],
                   "per_kind": {k: blocks[n][m]["per_kind"][k] for k in BN.KINDS},
                   "error_classes": blocks[n][m]["error_classes"][:30]} for m in BN.MEASURES} for n in names})
    out_stem = Path(out_stem)
    out_stem.parent.mkdir(parents=True, exist_ok=True)
    out_stem.with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    out_stem.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def _arg(argv: list, flag: str, default=None):
    return argv[argv.index(flag) + 1] if flag in argv else default


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("styles", "measure", "compare"):
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "styles":
        import argparse
        ap = argparse.ArgumentParser(prog="python -m wenart.datasets.bench styles", allow_abbrev=False)
        ap.add_argument("bench_dir", type=Path)
        ap.add_argument("out_dir", type=Path)
        ap.add_argument("--style", required=True, choices=STYLES + tuple(STRESS))
        ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
        ap.add_argument("--only", default=None)
        ap.add_argument("--restyle", action="store_true")
        ap.add_argument("--overwrite", action="store_true")
        try:
            a = ap.parse_args(argv[1:])              # third review (F8): exactly two folders, known flags only
        except SystemExit as exc:
            return int(exc.code or 0) if exc.code else 0
        style, seed = a.style, a.seed
        only = [n for n in (a.only or "").split(",") if n] if a.only is not None else None
        try:
            done = style_bench(a.bench_dir, a.out_dir, style, seed, only, restyle=a.restyle, overwrite=a.overwrite)
        except (UnsafeTarget, BadArguments, OSError) as exc:
            print(exc)
            return 2
        bad = [n for n, c in done.items() if "error" in c]
        print(f"{len(done) - len(bad)} projects drawn in {style}, {len(bad)} failed {bad}")
        return 1 if bad else 0
    if cmd == "measure":
        out = measure(Path(argv[1]), Path(argv[2]))
        Path(argv[3]).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in out.items() if k != "per_project"}, indent=1))
        return 0
    names = _arg(argv, "--names").split(",")
    works = [a for a in argv[1:] if not a.startswith("--") and a not in (_arg(argv, "--names"), _arg(argv, "--out"))]
    compare([Path(w) for w in works], names, Path(_arg(argv, "--out")))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
