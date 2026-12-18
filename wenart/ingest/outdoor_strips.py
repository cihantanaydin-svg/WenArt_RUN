"""An unlabelled strip outside a glazing wall, between it and a continuous drawn outer line, holding outdoor furniture (round S21, 18 Dec 2026).

Why: real02's ground floor draws four 1.5 m deep bays between its glazing wall and one continuous outer line, garden chairs and a table in
them, no label. Nothing built them: the glazing wall stood at the edge of the slab, the bay walls ended in the air, ``site.outdoor_spaces``
was empty, RC17 ``slab_beyond_walls`` fired four times. The labelled readers (``levels.outdoor.drawn_rectangle``) need a label (and a printed
area for the rectangle); a drawing that draws a loggia or balcony without naming it never reaches them.

Rule (every project; pure, page metres, any direction of the glazing wall): a wall whose windows cover ``strip_glazing_share_min`` of the
stretch in question is a glazing wall. On either side of it, a drawn line parallel to it, ``strip_depth_min_m`` to ``strip_depth_max_m`` from
its face, is the outer line when its pieces plus the cross walls standing in its gaps cover ``strip_outer_cover_min`` of its stretch; the strip
between the glazing wall and the outer line is closed at both ends (a cross wall or a drawn line over ``strip_end_cover_min`` of the depth) and
no wall that is not a cross wall cuts into it. A second line parallel to the outer line within ``strip_double_gap_m`` makes it a double line (a
parapet), else it is a single line (a railing). The strip is divided into bays by its cross walls (a wall touching the glazing wall and the outer
line). The strip is an outdoor space when it holds at least ``strip_furniture_min`` outdoor furniture symbols (decor typed ``furniture`` or
``planter`` by ``levels.outdoor.decor_word``; a typed piece of ``blender.outdoor.OUTDOOR_FURNITURE_TYPES``) and no indoor piece; a bay with a
room label in it is a room and is left out; a bay with no symbol of its own is a bay of the same strip (the same glazing wall, the same outer
line). A strip with no furniture and no label is not built: it is listed (``listed``) for the reasoning reader. The storey above decides
loggia or balcony later (``levels.outdoor``: the levels are unknown on the page).

Every record carries the evidence (the lines, the symbols, the windows) and the reason; none is silent. The record is a contract
(``contracts.check_unlabelled_strip``).
"""
from __future__ import annotations

import copy
import math
from typing import Optional, Sequence

RULE = "unlabelled_strip"
# the keys ``strip_params`` returns (``levels.rules.BUILTIN_PARAMS`` = defaults.yaml ``levels:``)
KEYS = ("strip_depth_min_m", "strip_depth_max_m", "strip_glazing_share_min", "strip_outer_cover_min", "strip_end_cover_min",
        "strip_double_gap_m", "strip_double_gap_min_m", "strip_line_snap_m", "strip_axis_tol", "strip_line_min_m",
        "strip_furniture_min", "strip_above_cover_min", "strip_cell_min_m", "strip_cell_min_m2", "strip_cell_max_m2",
        "strip_span_tol_m", "strip_obstacle_m2", "strip_parapet_m", "strip_parapet_t_min_m", "strip_room_share_max",
        "strip_wall_min_m", "strip_wall_t_m", "strip_wall_t_min_m", "strip_window_tol_m", "strip_cross_axis_tol", "strip_outer_min_m", "strip_inset_m", "strip_partner_cover_min", "strip_confidence")
# the decor kinds (``levels.outdoor.DECOR_WORDS`` values) that are outdoor furniture
OUTDOOR_DECOR = ("furniture", "planter")
# 18 Dec 2026 (review pass 1, R1): the outer line of a strip is a wall or outline line, never a stair, a piece of furniture, sanitary ware, a door or
# window symbol or an annotation: a stroke whose layer has one of these roles (``generic.layer_names``, any language of the table) forms no line
NOT_AN_OUTER_LINE_ROLES = ("stair", "furniture", "sanitary", "door", "window", "glass", "sill", "finish")


def outline_stroke(st) -> bool:
    """True when the stroke may form the outer line or an end line of a strip: its layer has no role of a stair, furniture, sanitary ware, a door or
    window symbol (``NOT_AN_OUTER_LINE_ROLES``) and is no annotation layer (``layer_names.is_annotation``). Pure."""
    from wenart.ingest.generic import layer_names as LN

    layer = getattr(st, "layer", None)
    if layer is None:
        return True
    return not (LN.is_annotation(layer) or LN.layer_roles(layer) & set(NOT_AN_OUTER_LINE_ROLES))


def strip_params(params: Optional[dict] = None) -> dict:
    """The strip thresholds: ONE accessor for the module, the levels stage and the reader. They come from the defaults file's ``levels:`` block
    (``levels.rules._default_params``: the built-in copy under the file's values), never from a brief (the reading runs before it)."""
    if params is None:
        from wenart.levels.rules import _default_params
        params = _default_params()
    return {k: params[k] for k in KEYS}


def _outdoor_types() -> tuple:
    from wenart.blender.outdoor import OUTDOOR_FURNITURE_TYPES
    return tuple(OUTDOOR_FURNITURE_TYPES)


def guard_kind(outer_line: dict) -> str:
    """A double outer line is a parapet, a single one a railing (pure)."""
    return "parapet" if (outer_line or {}).get("kind") == "double" else "railing"


# ---------------------------------------------------------------------------------------------------------------- geometry
def _frame(w):
    (x0, y0), (x1, y1) = w.start, w.end
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1e-6:
        return None
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    return (x0, y0), (ux, uy), (-uy, ux), length


def _union(spans: list) -> list:
    out: list = []
    for a, b in sorted((min(a, b), max(a, b)) for a, b in spans):
        if out and a <= out[-1][1] + 1e-9:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _covered(spans: list, lo: float, hi: float) -> float:
    return sum(max(0.0, min(b, hi) - max(a, lo)) for a, b in _union(spans))


def _wall_poly(w, P):
    from shapely.geometry import LineString
    return LineString([tuple(w.start), tuple(w.end)]).buffer(max(float(w.thickness or P["strip_wall_t_m"]), P["strip_wall_t_min_m"]) / 2.0,
                                                             cap_style=2)


def _ents(item) -> list:
    ev = getattr(item, "evidence", None)
    ent = getattr(item, "entity", None) or (ev.get("entity") if isinstance(ev, dict) else None)
    return [x for x in str(ent or "").split(",") if x][:6]


def _decor_ents(d: dict) -> list:
    out: list = []
    for ev in d.get("evidence") or []:
        if isinstance(ev, dict):
            out += [x for x in str(ev.get("entity") or "").split(",") if x]
    return out[:6]


def _furniture_in(rect, decor: Sequence[dict], pieces: Sequence) -> tuple:
    """``(outdoor symbols, indoor pieces)`` whose centres lie in ``rect`` (a shapely polygon, page metres)."""
    from shapely.geometry import Point

    from wenart.levels import outdoor as OD

    types = _outdoor_types()
    sym, indoor = [], []
    for d in decor or ():
        c = d.get("center")
        if not c or not rect.contains(Point(c[0], c[1])):
            continue
        what = OD.decor_word(d)
        if what is not None and what[0] in OUTDOOR_DECOR:
            sym.append({"id": d.get("id"), "center": [round(float(c[0]), 4), round(float(c[1]), 4)], "as": what[0],
                        "name": what[1], "entities": _decor_ents(d)})
    for p in pieces or ():
        c = getattr(p, "center", None)
        if c is None or not rect.contains(Point(c[0], c[1])):
            continue
        t = getattr(p, "type", None)
        if t in types:
            sym.append({"id": getattr(p, "element_id", None), "center": [round(float(c[0]), 4), round(float(c[1]), 4)],
                        "as": t, "name": getattr(p, "type_raw", None), "entities": _ents(p)})
        elif t not in (None, "unknown", "stair") and not str(t).startswith("not_"):
            indoor.append({"type": t, "center": [round(float(c[0]), 4), round(float(c[1]), 4)]})
    return sym, indoor


# ---------------------------------------------------------------------------------------------------------------- the reader
def read_strips(walls: Sequence, openings: Sequence, strokes: Sequence, decor: Sequence[dict] = (), pieces: Sequence = (),
                blocks: Sequence = (), params: Optional[dict] = None, rooms: Sequence = ()) -> dict:
    """``{"strips": [...], "listed": [...], "notes": [...]}`` of one page (module docstring; pure apart from shapely).

    ``walls``: ``WallItem``s; ``openings``: ``OpeningItem``s; ``strokes``: the drawn strokes that are no wall (``generic.model.Stroke``);
    ``decor``: the site symbols (``{center, size, evidence}``); ``pieces``: the furniture pieces; ``blocks``: the label blocks (``anchor``).
    ``rooms``: the closed faces of the walls (shapely polygons, page metres): a bay that lies inside one is a room, not a strip (review pass 1, R1).
    Only strokes of ``outline_stroke`` layers form a line. A ``strips`` row is one bay: ``{id, polygon, area_m2, glazing, outer_line, furniture, strip_furniture, cell, cells, guard_kind, reason,
    evidence}``; a ``listed`` row has the same shape and ``why_not``. Page metres."""
    from shapely.geometry import Point, Polygon, box

    P = strip_params(params)
    res: dict = {"strips": [], "listed": [], "notes": []}
    strokes = [st for st in strokes or () if outline_stroke(st)]
    from shapely.ops import unary_union
    room_union = unary_union([r for r in rooms or () if r is not None and not r.is_empty]) if rooms else None
    wall_list = [w for w in walls if w.start is not None and w.end is not None]
    polys = [_wall_poly(w, P) for w in wall_list]
    seq = 0
    for wi, W in enumerate(wall_list):
        fr = _frame(W)
        if fr is None or fr[3] < P["strip_wall_min_m"]:
            continue
        o, u, n, L = fr
        h = float(W.thickness or P["strip_wall_t_m"]) / 2.0
        wins = []
        for op in openings or ():
            if getattr(op, "kind", None) != "window" or getattr(op, "virtual", False):
                continue
            cx, cy = op.center
            ou = (cx - o[0]) * u[0] + (cy - o[1]) * u[1]
            ov = (cx - o[0]) * n[0] + (cy - o[1]) * n[1]
            if abs(ov) <= h + P["strip_window_tol_m"] and -P["strip_window_tol_m"] <= ou <= L + P["strip_window_tol_m"]:
                wins.append((ou - float(op.width) / 2.0, ou + float(op.width) / 2.0, op))
        if not wins:
            continue
        for sig in (1.0, -1.0):
            def loc(p, sig=sig):
                dx, dy = p[0] - o[0], p[1] - o[1]
                return dx * u[0] + dy * u[1], sig * (dx * n[0] + dy * n[1])

            def glob(a, b, sig=sig):
                return (o[0] + a * u[0] + sig * b * n[0], o[1] + a * u[1] + sig * b * n[1])

            # the segments parallel to the wall, in its frame, on this side, at a depth a strip can have
            segs = []
            for st in strokes or ():
                pts = [tuple(p) for p in (st.pts or [])]
                if len(pts) < 2:
                    continue
                pairs = list(zip(pts, pts[1:])) + ([(pts[-1], pts[0])] if st.closed and len(pts) > 2 else [])
                for a, b in pairs:
                    (a0, a1), (b0, b1) = loc(a), loc(b)
                    run = abs(b0 - a0)
                    if run < P["strip_line_min_m"] or abs(b1 - a1) > P["strip_axis_tol"] * run:
                        continue
                    v = (a1 + b1) / 2.0
                    if not (h + P["strip_depth_min_m"] - 1e-9 <= v <= h + P["strip_depth_max_m"] + P["strip_double_gap_m"] + 1e-9):
                        continue
                    segs.append({"v": v, "span": (min(a0, b0), max(a0, b0)), "id": st.id, "layer": st.layer})
            if not segs:
                continue
            clusters: list = []
            for s in sorted(segs, key=lambda s: s["v"]):
                if clusters and s["v"] - clusters[-1]["v_hi"] <= P["strip_line_snap_m"]:
                    clusters[-1]["segs"].append(s)
                    clusters[-1]["v_hi"] = s["v"]
                else:
                    clusters.append({"segs": [s], "v_lo": s["v"], "v_hi": s["v"]})
            for c in clusters:
                c["v"] = sum(s["v"] for s in c["segs"]) / len(c["segs"])
            # the cross walls: perpendicular walls that touch the glazing wall
            cross = []
            for wj, X in enumerate(wall_list):
                if wj == wi:
                    continue
                fx = _frame(X)
                if fx is None:
                    continue
                if abs(fx[1][0] * u[0] + fx[1][1] * u[1]) > P["strip_cross_axis_tol"]:
                    continue
                (s0, s1), (e0, e1) = loc(X.start), loc(X.end)
                cross.append({"u": (s0 + e0) / 2.0, "t": float(X.thickness or P["strip_wall_t_m"]), "vlo": min(s1, e1), "vhi": max(s1, e1),
                              "wall": X, "j": wj})
            tol = P["strip_span_tol_m"]
            for ci, c in enumerate(clusters):
                if not (h + P["strip_depth_min_m"] - 1e-9 <= c["v"] <= h + P["strip_depth_max_m"] + 1e-9):
                    continue
                vo = c["v"]
                spans = [s["span"] for s in c["segs"]]
                lo, hi = min(a for a, _ in spans), max(b for _, b in spans)
                lo, hi = max(lo, 0.0), min(hi, L)
                if hi - lo < max(P["strip_outer_min_m"], P["strip_cell_min_m"]):
                    continue
                span_walls = [x for x in cross if x["vlo"] <= h + tol and x["vhi"] >= vo - tol]
                cover = (_covered(spans + [(x["u"] - x["t"] / 2.0, x["u"] + x["t"] / 2.0) for x in span_walls], lo, hi)
                         / (hi - lo))
                if cover < P["strip_outer_cover_min"]:
                    continue
                glaz = sum(max(0.0, min(b, hi) - max(a, lo)) for a, b, _ in wins) / (hi - lo)
                if glaz < P["strip_glazing_share_min"]:
                    res["notes"].append(f"outdoor strip: a line {vo - h:.2f} m from the wall at ({o[0]:.2f}, {o[1]:.2f}) is continuous but "
                                        f"the wall is glazed over {glaz * 100:.0f} % of it, under {P['strip_glazing_share_min'] * 100:.0f} %: not a strip")
                    continue
                # the ends: a cross wall at each end, or a drawn line across it
                ends_ok, ends = True, []
                for e_name, e_u in (("start", lo), ("end", hi)):
                    wall_end = next((x for x in span_walls if abs(x["u"] - e_u) <= x["t"] / 2.0 + tol), None)
                    if wall_end is not None:
                        ends.append({"end": e_name, "by": "wall", "entities": _ents(wall_end["wall"])})
                        continue
                    line = None
                    for st in strokes or ():
                        pts = [tuple(p) for p in (st.pts or [])]
                        for a, b in zip(pts, pts[1:]):
                            (a0, a1), (b0, b1) = loc(a), loc(b)
                            if abs(a0 - e_u) <= tol and abs(b0 - e_u) <= tol:
                                reach = max(0.0, min(max(a1, b1), vo) - max(min(a1, b1), h))
                                if reach >= P["strip_end_cover_min"] * (vo - h):
                                    line = st
                    if line is None:
                        ends_ok = False
                        break
                    ends.append({"end": e_name, "by": "line", "entities": [line.id]})
                if not ends_ok:
                    res["notes"].append(f"outdoor strip near ({o[0]:.2f}, {o[1]:.2f}): a continuous line {vo - h:.2f} m from the glazing wall but "
                                        f"the strip is open at an end (no cross wall or drawn line closes it): not a strip")
                    continue
                inner = [x for x in cross if x["vlo"] <= h + tol and x["vhi"] >= vo - tol and lo - 1e-6 <= x["u"] <= hi + 1e-6]
                rect_local = box(lo, h + P["strip_inset_m"], hi, vo - P["strip_inset_m"])
                world = Polygon([glob(a, b) for a, b in rect_local.exterior.coords[:-1]])
                span_ids = {x["j"] for x in span_walls}
                obstacle = None
                for wj, X in enumerate(wall_list):
                    if wj == wi or wj in span_ids:
                        continue
                    cut = polys[wj].intersection(world).area
                    if cut >= P["strip_obstacle_m2"]:
                        obstacle = (X, cut)
                        break
                if obstacle is not None:
                    res["notes"].append(f"outdoor strip near ({o[0]:.2f}, {o[1]:.2f}): a wall ({', '.join(_ents(obstacle[0])) or '?'}) cuts "
                                        f"{obstacle[1]:.2f} m2 out of it and is no cross wall: not a strip")
                    continue
                # double or single: a second line parallel within strip_double_gap_m on the outside of the first
                partner = next((d for d in clusters[ci + 1:] if P["strip_double_gap_min_m"] <= d["v"] - c["v_hi"] <= P["strip_double_gap_m"]
                                and _covered([s["span"] for s in d["segs"]], lo, hi) / (hi - lo) >= P["strip_partner_cover_min"]), None)
                outer = {"kind": "double" if partner else "single", "entities": sorted({s["id"] for s in c["segs"]})[:12],
                         "layers": sorted({str(s["layer"]) for s in c["segs"] if s["layer"] is not None}),
                         "line": [[round(v, 4) for v in glob(lo, vo)], [round(v, 4) for v in glob(hi, vo)]],
                         "cover": round(cover, 3), "gap_m": round(partner["v"] - c["v"], 3) if partner else None,
                         "bridged_by": sorted({e for x in span_walls for e in _ents(x["wall"])})[:8]}
                if partner:
                    outer["partner_entities"] = sorted({s["id"] for s in partner["segs"]})[:12]
                glazing = {"wall": _ents(W) or [f"wall({W.start[0]:.3f},{W.start[1]:.3f})-({W.end[0]:.3f},{W.end[1]:.3f})"], "line": [[round(v, 4) for v in glob(lo, 0.0)], [round(v, 4) for v in glob(hi, 0.0)]],
                           "window_share": round(glaz, 3),
                           "windows": sorted({e for a, b, op in wins if b > lo and a < hi for e in _ents(op)})[:12]}
                sym, indoor = _furniture_in(world, decor, pieces)
                cuts = sorted({round(x["u"], 4): x for x in inner}.values(), key=lambda x: x["u"])
                bounds = [lo]
                for x in cuts:
                    bounds += [x["u"] - x["t"] / 2.0, x["u"] + x["t"] / 2.0]
                bounds.append(hi)
                cells = [(a, b) for a, b in zip(bounds[0::2], bounds[1::2]) if b - a >= P["strip_cell_min_m"]]
                if not cells:
                    continue
                base = {"glazing": glazing, "outer_line": outer, "ends": ends, "depth_m": round(vo - h, 3),
                        "strip_furniture": sym, "guard_kind": guard_kind(outer)}
                if indoor:
                    res["notes"].append(f"outdoor strip near ({o[0]:.2f}, {o[1]:.2f}) holds indoor piece(s) "
                                        f"({', '.join(sorted({i['type'] for i in indoor}))}): it is a room, not an outdoor strip")
                    continue
                keep = len(sym) >= P["strip_furniture_min"]
                for k, (a, b) in enumerate(cells):
                    cell_local = box(a, h, b, vo)
                    cell = Polygon([glob(x, y) for x, y in cell_local.exterior.coords[:-1]])
                    area = cell.area
                    if not (P["strip_cell_min_m2"] <= area <= P["strip_cell_max_m2"]):
                        continue
                    if room_union is not None and cell.intersection(room_union).area > P["strip_room_share_max"] * area:
                        res["notes"].append(f"outdoor strip bay {k + 1} of {len(cells)} near ({o[0]:.2f}, {o[1]:.2f}) lies inside a room of its "
                                            f"level ({cell.intersection(room_union).area / area * 100:.0f} % of {area:.2f} m2): not a strip")
                        continue
                    labels = [getattr(bl, "name", None) or "?" for bl in blocks or ()
                              if getattr(bl, "anchor", None) is not None and cell.contains(Point(bl.anchor))]
                    if labels:
                        res["notes"].append(f"outdoor strip bay {k + 1} of {len(cells)} near ({o[0]:.2f}, {o[1]:.2f}) holds the label "
                                            f"{', '.join(repr(t) for t in labels)}: a labelled space, left to its own reading")
                        continue
                    own = [s for s in sym if cell.contains(Point(s["center"]))]
                    seq += 1
                    poly = [[round(p[0], 4), round(p[1], 4)] for p in list(cell.exterior.coords)[:-1]]
                    # review pass 2, R4: every bay owns its records (a record shared by the bays of a strip, or by ``furniture`` and
                    # ``strip_furniture``, would be moved once per owner when the page is shifted into the building frame)
                    rec = dict(copy.deepcopy(base), id=f"ss_{seq:03d}", polygon=poly, area_m2=round(area, 3), cell=k + 1, cells=len(cells),
                               furniture=copy.deepcopy(own), evidence=[{"method": "vector", "confidence": P["strip_confidence"], "rule": RULE,
                                                         "entity": ",".join(outer["entities"][:4] + glazing["wall"][:2]),
                                                         "text": "the glazing wall, the outer line and the furniture symbols"}])
                    if keep:
                        rec["reason"] = (f"bay {k + 1} of {len(cells)} of a strip {rec['depth_m']:.2f} m deep between the glazing wall "
                                         f"({glazing['window_share'] * 100:.0f} % windows) and a continuous {outer['kind']} outer line "
                                         f"({outer['cover'] * 100:.0f} % drawn or bridged by walls), closed at both ends; "
                                         f"{len(sym)} outdoor furniture symbol(s) in the strip ({len(own)} in this bay), no label: an outdoor space "
                                         f"(inferred; the {guard_kind(outer)} stands on the outer line)")
                        res["strips"].append(rec)
                    else:
                        rec["why_not"] = (f"the strip holds no outdoor furniture symbol and no label: nothing says it is outdoor "
                                          f"(listed for the reasoning reader, not built)")
                        res["listed"].append(rec)
                break                      # the innermost outer line that holds is the strip's edge (a second line is its double, never a second strip)
    # review pass 1, R2: a bay found twice (the glazing wall drawn or read as two walls) stays once, in the built rows and in the listed rows
    for key in ("strips", "listed"):
        kept = duplicates_dropped(res[key])
        if len(kept) < len(res[key]):
            gone = [r["id"] for r in res[key] if r not in kept]
            res["notes"].append(f"outdoor strip: {len(gone)} bay(s) found twice ({', '.join(gone)}) of the {key} dropped, the first of each stays")
        res[key] = kept
    return res


def duplicates_dropped(rows: list) -> list:
    """The rows of one page with a bay found twice (the glazing wall read as two walls) dropped (the first stays); pure. Two bays are one when
    their overlap is over half of the smaller."""
    from shapely.geometry import Polygon

    out: list = []
    polys: list = []
    for r in rows:
        p = Polygon(r["polygon"])
        if any(p.intersection(q).area > 0.5 * min(p.area, q.area) for q in polys):
            continue
        out.append(r)
        polys.append(p)
    return out
