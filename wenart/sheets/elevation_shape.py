"""The shape a section or an elevation draws (structure round S13, 17 Dec 2026; user: "focus on structure shape").

What: ``read_views(region, mpu, ...)`` reads one section or elevation region into ``drawn_elevation`` records, one per drawn
view (a region may hold four elevations side by side, each with its own title: real13's r2 holds the east, west, south and
north facades). A record holds, in the drawing's printed level frame (``z`` = the printed value, ``datum_printed`` says which
printed value is the building's z 0) and in metres along the view (``x`` from the body's left edge): the ground line, the
storey lines (long horizontal lines), the silhouette per storey band, the top and the roof (flat, pitched, curved: eaves,
ridge), the parapet, the balcony bands, the openings per storey and the level marks with what they mark. Every item has an id
(``es_<view>_<kind>_<nnn>``) and the entities it stands on. ``classify_region(...)`` recognises a view of class ``other`` (no
title, or a title no word table knows): storey lines at a storey pitch across the region, a ground line, level marks at the
left or right edge, no room labels.

Why: the reader took heights and a roof type from a section and facade hatches from an elevation; the elevation's shape
(storeys, total height, parapet, balconies, set-backs, openings per storey) was never compared with the built model, so a wrong
shape was never found by code (``wenart.reading_check.elevation`` is the comparison).

How: pure geometry on the region's entities (``wenart.sheets.model``) and the level marks (``roof_curve.mark_frame``: every
mark votes for ``value - y x mpu``, the largest cluster is the frame). No AI, no word of a language or a project: the title's
facade side is ``exterior.side_of`` (the shared word table), the class is ``titles.class_of``. Thresholds are the ``elevation:``
block of ``wenart/defaults.yaml`` (``params()``, ``BUILTIN`` is its copy, pinned by a test).
"""
from __future__ import annotations

import copy
import math
import re
from types import SimpleNamespace
from typing import Optional

from wenart.sheets import titles as T
from wenart.sheets import units_check as UC

ELEVATION_CLASSES = ("section", "elevation")
RULE = "elevation_shape_reader"
RECORD_VERSION = 1

BUILTIN = {
    "horizontal_tol_deg": 0.5,        # a straight piece within this of the horizontal (or vertical) is horizontal (vertical)
    "merge_gap_m": 0.15,              # collinear horizontal pieces this close are one line
    "line_z_cluster_m": 0.05,         # horizontal lines this close in z are one height
    "stroke_min_m": 0.8,              # a piece shorter than this does not shape the silhouette (marks, leaves, window bars)
    "body_width_max_m": 60.0,         # a body wider than this is a sheet or a frame, no building view
    "view_gap_m": 3.0,                # views of one region: at least this far apart (else one view)
    "body_edge_min_m": 3.0,           # a vertical line of the body's edge is at least this long ...
    "body_edge_total_m": 6.0,         # ... and the lines of that x add up to this much
    "body_edge_cluster_m": 0.10,      # vertical lines this close in x are one edge
    "frame_height_share": 0.97,       # a vertical line longer than this share of the marks' z range plus the margin is a drawing frame
    "frame_margin_m": 2.0,
    "storey_line_share": 0.7,         # a horizontal line is a storey line when it covers this share of the body's width
    "storey_pitch_m": [2.2, 4.5],     # storeys of a chain stand this far apart
    "storey_chain_min": 3,            # a chain of storey lines has at least this many lines
    "projection_max_m": 3.0,          # strokes this far outside the body still count to its silhouette (balconies, eaves)
    "ground_span_share": 1.05,        # a ground line is a horizontal line this wide (of the body) or wider
    "balcony_len_m": [0.8, 8.0],      # a balcony band's length
    "balcony_band_m": [0.08, 0.40],   # its two lines are this far apart (the slab's thickness on the drawing)
    "balcony_floor_tol_m": 0.45,      # a band stands within this under a storey's line
    "balcony_overlap_share": 0.7,     # the two lines of a band overlap along x by this share
    "railing_panel_min_m": 1.0,       # a horizontal line this long (and shorter than railing_len_min_m) at a railing's height is a railing panel: no balcony by itself, but a drawn 0 balconies there is not sure (review S13 A1)
    "railing_len_min_m": 2.5,         # a railing: a horizontal line this long ...
    "railing_height_m": [0.85, 1.30], # ... this far over a storey line (a window's sill line is shorter)
    "balcony_merge_m": 0.3,           # bands of one storey this close along x are one balcony
    "column_m": 0.25,                 # the top profile's column width
    "top_run_share": 0.2,             # the top edge is at least this share of the body wide (a chimney is no top)
    "roof_rise_min_m": 0.30,          # a top edge this much above the eaves is a roof, below it flat
    "roof_line_share": 0.25,          # a roof line spans at least this share of the body's width
    "roof_seed_m": 0.30,              # a roof line reaches the ridge within this (the lines of a roof's thickness differ by it)
    "roof_join_m": 0.05,              # roof lines whose ends meet within this are one roof line
    "roof_slope_max_deg": 60.0,       # a line steeper than this is no roof line
    "roof_curve_share": 0.62,         # a roof whose quarter points stand above this share of the rise is curved
    "parapet_m": [0.30, 1.50],        # a flat roof's parapet: its top this far over the last storey line
    "opening_x_tol_m": 0.35,          # an opening of the plan and one of the elevation this close along the facade are one
    "mark_reach_m": 0.5,              # a level mark's word is searched this far (of its text height x 12)
    "classify_storey_lines_min": 3,   # an untitled region with this many storey lines at a storey pitch ...
    "classify_marks_min": 3,          # ... and this many level marks ...
    "classify_room_labels_max": 0,    # ... and at most this many room labels is an elevation (or a section)
    "classify_edge_share": 0.25,      # a level mark counts when it stands in this share of the width at the left or right edge
    "classify_confidence": 0.7,
    "mark_word_dy_text_h": 1.8,       # the word of a level mark ("OKOK", "ground") stands within this many text heights of it vertically ...
    "mark_word_dx_text_h": 14.0,      # ... and within this many text heights horizontally
    "site_area_classes_min": 2,       # a sheet whose texts hold this many word classes of the block-area table ...
    "site_area_texts_min": 2,         # ... and this many area texts is a site sheet (round S13, review D20: real19 r1, r2)
    "pitch_min_floors": 3,            # floors a drawn elevation must give for a storey pitch ...
    "pitch_spread_m": 0.15,           # ... whose steps differ by at most this from their median
    "levels_tol_m": 0.15,             # a drawn storey line this close to a built floor is that floor
    "datum_votes_min": 2,             # printed marks of the drawing matching built floors needed to find the datum
    "band_height_m": [0.30, 1.60],    # a cornice band (or string course): its two edges are this far apart (round S13, R6)
    "band_projection_min_m": 0.30,    # ... a line of the lower edge this far outside the body at one side makes it a projecting band
    "band_zone_m": 1.00,              # ... and its lower edge is within this under the top storey line or above it
}


def params() -> dict:
    """The thresholds (``BUILTIN`` over ``defaults.yaml``'s ``elevation:`` block where PyYAML and the file are there)."""
    out = copy.deepcopy(BUILTIN)
    try:
        import yaml
        from wenart.brief import DEFAULTS_PATH

        data = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}
        out.update(copy.deepcopy(data.get("elevation") or {}))
    except (ImportError, OSError):
        pass
    return out


# ---------------------------------------------------------------------------------------------------------- geometry
def _is_h(a, b, tol_deg: float) -> bool:
    dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
    return dx > 0 and dy <= math.tan(math.radians(tol_deg)) * dx


def _is_v(a, b, tol_deg: float) -> bool:
    dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
    return dy > 0 and dx <= math.tan(math.radians(tol_deg)) * dy


def horizontal_lines(segs, mpu: float, p: dict) -> list:
    """Merged horizontal lines ``{y, x0, x1, ids}`` (page units) of the straight pieces ``segs``: pieces within
    ``line_z_cluster_m`` in height are one height; pieces of one height that overlap or are within ``merge_gap_m`` are one line."""
    hs = [(0.5 * (a[1] + b[1]), min(a[0], b[0]), max(a[0], b[0]), st) for a, b, st in segs if _is_h(a, b, p["horizontal_tol_deg"])]
    hs.sort(key=lambda h: h[0])
    tol_y, gap = p["line_z_cluster_m"] / mpu, p["merge_gap_m"] / mpu
    out = []
    i = 0
    while i < len(hs):
        j = i
        while j + 1 < len(hs) and hs[j + 1][0] - hs[j][0] <= tol_y:
            j += 1
        grp = sorted(hs[i:j + 1], key=lambda h: h[1])
        cur = None
        for y, x0, x1, st in grp:
            if cur is not None and x0 <= cur["x1"] + gap:
                cur["x1"] = max(cur["x1"], x1)
                cur["ys"].append(y)
                cur["ids"].append(st.id)
            else:
                if cur is not None:
                    out.append(cur)
                cur = {"x0": x0, "x1": x1, "ys": [y], "ids": [st.id]}
        if cur is not None:
            out.append(cur)
        i = j + 1
    for ln in out:
        ln["y"] = sum(ln["ys"]) / len(ln["ys"])
        del ln["ys"]
        ln["ids"] = sorted(set(ln["ids"]))
    return out


def vertical_lines(segs, mpu: float, p: dict) -> list:
    """Merged vertical lines ``{x, y0, y1, ids}`` at least ``body_edge_min_m`` long: pieces within ``body_edge_cluster_m`` in x are
    one x; pieces of one x that overlap or are within ``merge_gap_m`` are one line."""
    vs = sorted(((0.5 * (a[0] + b[0]), min(a[1], b[1]), max(a[1], b[1]), st.id) for a, b, st in segs
                 if _is_v(a, b, p["horizontal_tol_deg"])), key=lambda v: v[0])
    tol_x, gap = p["body_edge_cluster_m"] / mpu, p["merge_gap_m"] / mpu
    out = []
    i = 0
    while i < len(vs):
        j = i
        while j + 1 < len(vs) and vs[j + 1][0] - vs[j][0] <= tol_x:
            j += 1
        cur = None
        for x, y0, y1, sid in sorted(vs[i:j + 1], key=lambda v: v[1]):
            if cur is not None and y0 <= cur["y1"] + gap:
                cur["y1"] = max(cur["y1"], y1)
                cur["xs"].append(x)
                cur["ids"].append(sid)
            else:
                if cur is not None:
                    out.append(cur)
                cur = {"y0": y0, "y1": y1, "xs": [x], "ids": [sid]}
        if cur is not None:
            out.append(cur)
        i = j + 1
    res = []
    for v in out:
        if (v["y1"] - v["y0"]) * mpu >= p["body_edge_min_m"]:
            res.append({"x": sum(v["xs"]) / len(v["xs"]), "y0": v["y0"], "y1": v["y1"], "id": v["ids"][0]})
    return res


# ---------------------------------------------------------------------------------------------------------- the view
def _norm_texts(texts) -> list:
    """Texts as objects with ``id, text, box, height, point``."""
    out = []
    for t in texts:
        pt = getattr(t, "point", None)
        if pt is None:
            b = t.box
            pt = ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
        out.append(SimpleNamespace(id=t.id, text=t.text, box=tuple(t.box), height=float(t.height), point=pt))
    return out


def scale_of(title: Optional[str]) -> Optional[int]:
    """The denominator of the scale a title prints (``Ö: 1/50`` -> 50), or None."""
    m = T._SCALE_RE.search(T.fold(title or ""))
    return int(m.group(1)) if m else None


def is_detail(title: Optional[str]) -> bool:
    """A title at a detail scale (1:25 and larger, ``titles.DETAIL_SCALE_MAX``): no building view."""
    sc = scale_of(title)
    return sc is not None and sc <= T.DETAIL_SCALE_MAX


def title_texts(texts) -> list:
    """The texts that title a view: a class word of a section or an elevation (``titles.class_of``), or a side word with a
    scale ``1/50`` in the same text (a title no class table knows). ``[(text, class, side)]``."""
    from wenart.sheets import exterior as EX

    out = []
    for t in texts:
        cls = T.class_of(t.text)
        if cls is not None and cls[0] in ("section", "elevation") and not is_detail(t.text):
            out.append((t, cls[0], EX.side_of(t.text)))
    return out


def split_views(ents, texts, titles: list, mpu: float, p: dict) -> list:
    """The views of a region: ``[{"id", "title", "class", "side", "x0", "x1", "strokes", "texts"}]``. One title: the whole region.
    Several titles: the page is cut between neighbouring titles at the middle of the biggest gap in the stroke x-coverage between
    them (a gap of at least ``view_gap_m``), else at the middle."""
    strokes = [st for e in ents for st in e.strokes]
    allx = [pt[0] for st in strokes for pt in st.pts] or [0.0, 1.0]
    lo, hi = min(allx), max(allx)
    ts = sorted(titles, key=lambda t: t[0].point[0])
    if len(ts) <= 1:
        cuts = [lo - 1.0, hi + 1.0]
    else:
        cuts = [lo - 1.0]
        for a, b in zip(ts, ts[1:]):
            xa, xb = a[0].point[0], b[0].point[0]
            xs = sorted({round(0.5 * (min(q[0] for q in st.pts) + max(q[0] for q in st.pts)) / (0.25 / mpu)) for st in strokes
                         if xa <= 0.5 * (min(q[0] for q in st.pts) + max(q[0] for q in st.pts)) <= xb})
            gap, at = 0.0, 0.5 * (xa + xb)
            for u, v in zip(xs, xs[1:]):
                if (v - u) * 0.25 > gap and (v - u) * 0.25 >= p["view_gap_m"]:
                    gap, at = (v - u) * 0.25, 0.5 * (u + v) * (0.25 / mpu)
            cuts.append(at)
        cuts.append(hi + 1.0)
    views = []
    for i, (t, cls, side) in enumerate(ts or [(None, None, None)]):
        x0, x1 = cuts[i], cuts[i + 1]
        vs = [st for st in strokes if x0 <= 0.5 * (min(q[0] for q in st.pts) + max(q[0] for q in st.pts)) < x1]
        vt = [q for q in texts if x0 <= q.point[0] < x1]
        views.append({"title": t, "class": cls, "side": side, "x0": x0, "x1": x1, "strokes": vs, "texts": vt})
    return views


def frame_of(view_strokes, view_texts, mpu: float, p: Optional[dict] = None) -> Optional[dict]:
    """The printed level frame of a view: ``roof_curve.mark_frame`` on its strokes and texts (``z_printed = y x mpu + offset``)."""
    from wenart.sheets import roof_curve as RC

    reg = SimpleNamespace(strokes=lambda: view_strokes, texts=view_texts)
    rp = RC.params()
    return RC.mark_frame(reg, mpu, rp)


def mark_rows(view_texts, view_strokes, frame: Optional[dict], mpu: float) -> list:
    """The level marks of the view: ``[{id, text, value, y, z, kind, word}]`` with what each marks (``elevation_data.mark_kind``)."""
    from wenart.sheets import elevation_data as ED

    segs = UC.segments(view_strokes)
    q_ = params()
    rows = []
    for t, rec in UC.mark_records(view_texts):
        mp = UC.mark_point(t, segs)
        if mp is None:
            continue
        near = [q for q in view_texts if q is not t and abs(q.point[1] - t.point[1]) <= q_["mark_word_dy_text_h"] * max(t.height, 1e-9)
                and abs(q.point[0] - t.point[0]) <= q_["mark_word_dx_text_h"] * max(t.height, 1e-9)]
        kw = ED.mark_kind([q.text for q in near])
        rows.append({"id": t.id, "text": t.text, "value": float(rec["value"]), "relative": bool(rec.get("relative")), "y": mp[1],
                     "x": mp[0], "kind": kw[0] if kw else None, "word": kw[1] if kw else None})
    return rows


def body_range(strokes, mpu: float, z_span_m: float, p: dict) -> Optional[tuple]:
    """``(x0, x1)`` page units of the building's body: the leftmost and rightmost x holding long vertical lines (a vertical line
    longer than the frame limit is a drawing frame and left out)."""
    segs = UC.segments(strokes)
    vs = [v for v in vertical_lines(segs, mpu, p)
          if (v["y1"] - v["y0"]) * mpu <= p["frame_height_share"] * (z_span_m + p["frame_margin_m"])]
    if not vs:
        return None
    vs.sort(key=lambda v: v["x"])
    tol = p["body_edge_cluster_m"] / mpu
    groups = []
    for v in vs:
        if groups and v["x"] - groups[-1][-1]["x"] <= tol:
            groups[-1].append(v)
        else:
            groups.append([v])
    good = [g for g in groups if sum((v["y1"] - v["y0"]) * mpu for v in g) >= p["body_edge_total_m"]]
    if len(good) < 2:
        return None
    return (sum(v["x"] for v in good[0]) / len(good[0]), sum(v["x"] for v in good[-1]) / len(good[-1]))


def storey_chain(zs: list, p: dict) -> list:
    """The longest chain of heights (sorted) whose steps are within ``storey_pitch_m`` (ties: the most even steps): the floors."""
    lo, hi = p["storey_pitch_m"]
    zs = sorted(zs)
    best: dict = {}
    for i, z in enumerate(zs):
        best[i] = (1, 0.0, [i])
        for j in range(i):
            if lo <= z - zs[j] <= hi:
                n, var, path = best[j]
                steps = [zs[b] - zs[a] for a, b in zip(path, path[1:])] + [z - zs[j]]
                mean = sum(steps) / len(steps)
                v = sum((s - mean) ** 2 for s in steps)
                cand = (n + 1, -v, path + [i])
                if (cand[0], cand[1]) > (best[i][0], best[i][1]):
                    best[i] = cand
    if not best:
        return []
    top = max(best.values(), key=lambda b: (b[0], b[1]))
    return [zs[i] for i in top[2]] if top[0] >= 2 else []


def top_profile(strokes, bx0: float, bx1: float, mpu: float, p: dict) -> list:
    """Per column of the body (``column_m`` wide) the highest drawn point (page y): ``[(x_centre, y_top)]``."""
    col = p["column_m"] / mpu
    n = max(1, int(math.ceil((bx1 - bx0) / col)))
    tops = [None] * n
    for st in strokes:
        if len(st.pts) < 2:
            continue
        length = sum(math.dist(a, b) for a, b in zip(st.pts, st.pts[1:])) * mpu
        if length < p["stroke_min_m"]:
            continue
        reach = p["projection_max_m"] / mpu
        if min(q[0] for q in st.pts) < bx0 - reach or max(q[0] for q in st.pts) > bx1 + reach:
            continue                                  # a frame, a ground line or a tree beside the body
        for a, b in zip(st.pts, st.pts[1:]):
            for q in _sample(a, b, col):
                k = int((q[0] - bx0) / col)
                if 0 <= k < n and (tops[k] is None or q[1] > tops[k]):
                    tops[k] = q[1]
    return [(bx0 + (k + 0.5) * col, tops[k]) for k in range(n) if tops[k] is not None]


def _sample(a, b, step: float):
    n = max(1, int(math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / max(step, 1e-9))))
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


def roof_of(profile: list, mpu: float, offset: float, p: dict, strokes=(), bx0: float = 0.0, bx1: float = 0.0) -> dict:
    """The roof the top profile draws: ``{type, eaves_z, ridge_z, rise_m}`` (printed z). The ridge is the best level a run of
    ``top_run_share`` of the columns stands at or above (a chimney is no top). The eaves are the lowest end of the roof lines:
    the drawn lines that reach the ridge and span ``roof_line_share`` of the body's width (a vault's arc, a gable's slope, a
    flat roof's top edge); a flat roof's eaves are its ridge."""
    if not profile:
        return {"type": "none", "eaves_z": None, "ridge_z": None}
    ys = [q[1] for q in profile]
    n = len(ys)
    w = max(1, int(round(p["top_run_share"] * n)))
    ridge = max(min(ys[i:i + w]) for i in range(0, max(1, n - w + 1)))
    z = lambda y: y * mpu + offset
    reach = p["projection_max_m"] / mpu
    join = p["roof_join_m"] / mpu
    cand = []
    for st in strokes:
        if len(st.pts) < 2:
            continue
        lo, hi = min(q[0] for q in st.pts), max(q[0] for q in st.pts)
        dy = max(q[1] for q in st.pts) - min(q[1] for q in st.pts)
        if lo < bx0 - reach or hi > bx1 + reach or (hi - lo) <= 0 or dy > math.tan(math.radians(p["roof_slope_max_deg"])) * (hi - lo):
            continue                                 # outside the body, or steeper than a roof: a wall, a post
        if sum(math.dist(a, b) for a, b in zip(st.pts, st.pts[1:])) * mpu < p["stroke_min_m"]:
            continue
        cand.append(st)
    chain = [st for st in cand if max(q[1] for q in st.pts) >= ridge - p["roof_seed_m"] / mpu]
    grown = True
    while grown:
        grown = False
        pts = [q for st in chain for q in (st.pts[0], st.pts[-1])]
        for st in cand:
            if st in chain:
                continue
            if any(math.dist(e, q) <= join for e in (st.pts[0], st.pts[-1]) for q in pts):
                chain.append(st)
                grown = True
    if chain:
        span = max(q[0] for st in chain for q in st.pts) - min(q[0] for st in chain for q in st.pts)
        if span < p["roof_line_share"] * (bx1 - bx0):
            chain = []
    ends = [min(st.pts[0][1], st.pts[-1][1]) for st in chain]
    wide = [st for st in chain if max(q[0] for q in st.pts) - min(q[0] for q in st.pts) >= p["roof_line_share"] * (bx1 - bx0)]
    if wide:
        ridge = max(max(q[1] for q in st.pts) for st in wide)       # a gable's apex is narrower than a run of columns
    eaves = min(ends) if ends else ridge
    rise = (ridge - eaves) * mpu
    if rise < p["roof_rise_min_m"]:
        return {"type": "flat", "eaves_z": round(z(ridge), 3), "ridge_z": round(z(ridge), 3), "rise_m": round(max(rise, 0.0), 3)}
    quarter = [ys[max(0, min(n - 1, int(n * f)))] for f in (0.25, 0.75)]
    share = sum((q - eaves) / max(ridge - eaves, 1e-9) for q in quarter) / 2.0
    return {"type": "curved" if share >= p["roof_curve_share"] else "pitched", "eaves_z": round(z(eaves), 3),
            "ridge_z": round(z(ridge), 3), "rise_m": round(rise, 3), "quarter_share": round(share, 3)}


def read_view(view: dict, region_id: str, file: Optional[str], mpu: float, p: Optional[dict] = None, index: int = 0,
              ents_of_view=None, facade_fn=None, zmap=None) -> Optional[dict]:
    """One view's ``drawn_elevation`` record (the module docstring), or None without a level frame (no marks) or a body."""
    from wenart.sheets import exterior as EX

    p = p or params()
    strokes = view["strokes"]
    texts = _norm_texts(view["texts"])
    frame = frame_of(strokes, texts, mpu)
    side = view["side"] or ("cut" if view["class"] == "section" else None)
    vid = f"{region_id}_{side or 'view'}" if index == 0 and view["side"] is None else f"{region_id}_{side or 'view'}{'' if index == 0 else index}"
    if frame is None:
        return None
    offset = frame["offset"]
    marks = mark_rows(texts, strokes, frame, mpu)
    zs_m = [m["value"] for m in marks]
    span = (max(zs_m) - min(zs_m)) if zs_m else 30.0
    body = body_range(strokes, mpu, span, p)
    if body is None:
        return None
    bx0, bx1 = body
    width = (bx1 - bx0) * mpu
    if width > p["body_width_max_m"]:
        return None
    segs = UC.segments(strokes)
    lines = horizontal_lines(segs, mpu, p)
    z = lambda y: y * mpu + offset
    ev = lambda ids: [{"entity": i, "region_id": region_id, "method": "vector", "rule": RULE} for i in ids[:6]]
    wide = [ln for ln in lines if (ln["x1"] - ln["x0"]) * mpu >= p["storey_line_share"] * width
            and ln["x0"] <= bx1 and ln["x1"] >= bx0]
    reach = p["projection_max_m"] / mpu
    spans = [ln for ln in wide if (ln["x1"] - ln["x0"]) * mpu >= p["ground_span_share"] * width
             and (ln["x0"] < bx0 - reach or ln["x1"] > bx1 + reach)]
    inside = [ln for ln in wide if ln not in spans and ln["x0"] >= bx0 - reach and ln["x1"] <= bx1 + reach]
    storey_lines = [{"id": f"es_{vid}_storey_{i + 1:03d}", "z": round(z(ln["y"]), 3), "x0": round((ln["x0"] - bx0) * mpu, 3),
                     "x1": round((ln["x1"] - bx0) * mpu, 3), "evidence": ev(ln["ids"])}
                    for i, ln in enumerate(sorted(inside, key=lambda l: l["y"]))]
    ground = None
    gl = sorted(spans, key=lambda l: l["y"])
    floors_z = [s["z"] for s in storey_lines]
    base = min(floors_z) if floors_z else None
    if gl:
        cand = [g for g in gl if base is None or z(g["y"]) >= base - 0.01] or gl
        g = cand[0]
        ground = {"id": f"es_{vid}_ground_001", "z": round(z(g["y"]), 3), "evidence": ev(g["ids"]),
                  "profile_z": sorted({round(z(q["y"]), 2) for q in cand})[:6]}       # the heights of the long ground lines (a ramp or a step shows as more than one)
    for m in marks:
        if m["kind"] == "ground":
            ground = ground or {"id": f"es_{vid}_ground_001", "z": round(m["value"], 3), "evidence": [{"entity": m["id"], "method": "vector",
                                                                                                         "rule": "ground_mark", "region_id": region_id}]}
    if ground is not None and all(abs(ground["z"] - q) > p["line_z_cluster_m"] for q in floors_z):
        storey_lines.insert(0, {"id": f"es_{vid}_storey_000", "z": ground["z"], "x0": 0.0, "x1": round(width, 3),
                                "evidence": ground["evidence"], "ground": True})
        floors_z = [q["z"] for q in storey_lines]
    chain = storey_chain(floors_z, p)
    floors = [s for s in storey_lines if s["z"] in chain]
    prof = top_profile(strokes, bx0, bx1, mpu, p)
    roof = roof_of(prof, mpu, offset, p, strokes, bx0, bx1)
    top_z = roof.get("ridge_z")
    # silhouette per band between the storey lines of the chain
    sil = []
    edges = sorted(set(chain) | ({round(top_z, 3)} if top_z is not None else set()))
    bands_z = list(zip(edges, edges[1:]))
    lim0, lim1 = bx0 - p["projection_max_m"] / mpu, bx1 + p["projection_max_m"] / mpu
    for za, zb in bands_z:
        xs = []
        for st in strokes:
            if len(st.pts) < 2:
                continue
            x_lo, x_hi = min(q[0] for q in st.pts), max(q[0] for q in st.pts)
            if x_lo < lim0 or x_hi > lim1:
                continue
            ln = sum(math.dist(a, b) for a, b in zip(st.pts, st.pts[1:])) * mpu
            if ln < p["stroke_min_m"]:
                continue
            for a, b in zip(st.pts, st.pts[1:]):
                if min(z(a[1]), z(b[1])) <= zb + 0.02 and max(z(a[1]), z(b[1])) >= za - 0.02:
                    xs += [a[0], b[0]]
        if xs:
            sil.append({"id": f"es_{vid}_sil_{len(sil) + 1:03d}", "z0": za, "z1": zb, "x0": round((min(xs) - bx0) * mpu, 3),
                        "x1": round((max(xs) - bx0) * mpu, 3)})
    # parapet: a flat roof's top over the last storey line
    parapet = None
    if roof["type"] == "flat" and chain:
        h = roof["ridge_z"] - chain[-1]
        if p["parapet_m"][0] <= h <= p["parapet_m"][1]:
            parapet = {"id": f"es_{vid}_parapet_001", "top_z": roof["ridge_z"], "height_m": round(h, 3), "evidence": []}
    for m in marks:
        if m["kind"] == "parapet" and parapet is None:
            parapet = {"id": f"es_{vid}_parapet_001", "top_z": round(m["value"], 3),
                       "height_m": round(m["value"] - chain[-1], 3) if chain else None,
                       "evidence": [{"entity": m["id"], "method": "vector", "rule": "parapet_mark", "region_id": region_id, "text": m["text"]}]}
    balconies = balcony_bands(lines, chain, bx0, bx1, mpu, offset, vid, region_id, p, ev)
    panels = railing_panels(lines, chain, bx0, bx1, mpu, offset, p)
    roof["id"] = f"es_{vid}_roof_001"
    bands = band_rows(lines, marks, chain, roof, bx0, bx1, mpu, offset, vid, region_id, p, ev)
    openings = []
    if facade_fn is not None:
        zm = zmap or {"y_ref": 0.0, "z_ref": offset, "method": "vector", "evidence": []}
        for o in facade_fn(zm):
            openings.append(o)
    rec = {"version": RECORD_VERSION, "id": f"es_{vid}", "region": region_id, "file": file, "class": view["class"] or "elevation",
           "side": side, "title": ({"text": view["title"].text, "entity": view["title"].id} if view["title"] is not None else None),
           "scale": scale_of(view["title"].text if view["title"] is not None else None),
           "mpu": mpu, "frame": {"offset": round(offset, 4), "marks": len(frame["marks"]), "method": "mark_frame"},
           "body": {"x0_units": round(bx0, 3), "x1_units": round(bx1, 3), "width_m": round(width, 3),
                    "y0_units": round(min((q[1] for st in strokes for q in st.pts), default=0.0), 3),
                    "y1_units": round(max((q[1] for st in strokes for q in st.pts), default=0.0), 3)},
           "ground": ground, "storey_lines": storey_lines, "floors": [s["id"] for s in floors], "silhouette": sil,
           "roof": roof, "top_z": top_z, "parapet": parapet, "balconies": balconies, "railing_panels": panels, "bands": bands, "openings": openings,
           "marks": [{k: m[k] for k in ("id", "text", "value", "kind", "word")} for m in marks],
           "method": "rule_reader", "evidence": [{"entity": s["evidence"][0]["entity"], "rule": RULE, "region_id": region_id}
                                                  for s in storey_lines[:1] if s["evidence"]]}
    return rec


def band_rows(lines, marks, chain, roof, bx0, bx1, mpu, offset, vid, region_id, p, ev) -> list:
    """The projecting bands at the top of the body (round S13, review D20 R6: real13's cornice, +13.30 to +14.20, 0.6 m beyond the walls):
    a horizontal line at the foot of the top zone (within ``band_zone_m`` of the last storey line or above it, under the roof's ridge)
    that stands ``band_projection_min_m`` or more outside the body at a side, and the next drawn height above it (another line or a level
    mark) ``band_height_m`` higher. ``{id, kind: cornice, z0, z1, left_m, right_m, evidence}`` (projection per side)."""
    if not chain or roof.get("ridge_z") is None:
        return []
    top = chain[-1]
    z = lambda y: y * mpu + offset
    width = (bx1 - bx0) * mpu
    above = sorted({round(z(ln["y"]), 3) for ln in lines if (ln["x1"] - ln["x0"]) * mpu >= p["storey_line_share"] * width}
                   | {round(m["value"], 3) for m in marks})
    out = []
    for ln in sorted(lines, key=lambda l: l["y"]):
        z0 = z(ln["y"])
        left, right = (bx0 - ln["x0"]) * mpu, (ln["x1"] - bx1) * mpu
        if z0 < top - p["band_zone_m"] or z0 > top + p["line_z_cluster_m"] or max(left, right) < p["band_projection_min_m"]:
            continue
        if (ln["x1"] - ln["x0"]) * mpu < p["storey_line_share"] * width:
            continue
        nxt = [v for v in above if p["band_height_m"][0] <= v - z0 <= p["band_height_m"][1]]
        if not nxt:
            continue
        if out and abs(out[-1]["z0"] - z0) <= p["line_z_cluster_m"]:
            continue
        out.append({"id": f"es_{vid}_band_{len(out) + 1:03d}", "kind": "cornice", "z0": round(z0, 3), "z1": nxt[0],
                    "left_m": round(max(left, 0.0), 3), "right_m": round(max(right, 0.0), 3), "evidence": ev(ln["ids"])})
    merged = []
    for b in out:                    # bands that touch (the lines of one cornice's mouldings) are one band
        if merged and abs(merged[-1]["z1"] - b["z0"]) <= p["line_z_cluster_m"]:
            m = merged[-1]
            m.update(z1=b["z1"], left_m=max(m["left_m"], b["left_m"]), right_m=max(m["right_m"], b["right_m"]),
                     evidence=(m["evidence"] + b["evidence"])[:6])
        else:
            merged.append(b)
    for i, b in enumerate(merged):
        b["id"] = f"es_{vid}_band_{i + 1:03d}"
    return merged


def railing_panels(lines, chain, bx0, bx1, mpu, offset, p) -> list:
    """The horizontal lines at a railing's height over a storey line that are shorter than a railing (``railing_len_min_m``) but at least
    ``railing_panel_min_m``: ``[{"storey_z", "x0", "x1", "width_m", "ids"}]`` (building-independent, in the drawing's x units). A glass railing
    of a narrow balcony is drawn so; a window sill line looks the same, so a panel is never a balcony, only a doubt on the count of drawn 0."""
    z = lambda y: y * mpu + offset
    rl, rh = p["railing_height_m"]
    out = []
    for ln in lines:
        length = (ln["x1"] - ln["x0"]) * mpu
        if not p["railing_panel_min_m"] <= length < p["railing_len_min_m"] or ln["x0"] < bx0 - p["projection_max_m"] / mpu \
                or ln["x1"] > bx1 + p["projection_max_m"] / mpu:
            continue
        storey = next((c for c in chain if rl <= z(ln["y"]) - c <= rh), None)
        if storey is not None:
            out.append({"storey_z": storey, "x0": round((ln["x0"] - bx0) * mpu, 3), "x1": round((ln["x1"] - bx0) * mpu, 3),
                        "width_m": round(length, 3), "ids": ln["ids"][:2]})
    return out


def balcony_bands(lines, chain, bx0, bx1, mpu, offset, vid, region_id, p, ev) -> list:
    """Balcony slab bands: two short horizontal lines ``balcony_band_m`` apart, overlapping along x, the upper one at or just
    under a storey line of ``chain`` (within ``balcony_floor_tol_m``), shorter than a storey line, inside the body
    plus its projection. Bands of one storey that touch (``balcony_merge_m``) are one balcony."""
    if not chain:
        return []
    z = lambda y: y * mpu + offset
    lo, hi = p["balcony_len_m"]
    bl, bh = p["balcony_band_m"]
    short = [ln for ln in lines if lo <= (ln["x1"] - ln["x0"]) * mpu <= hi and ln["x0"] >= bx0 - p["projection_max_m"] / mpu
             and ln["x1"] <= bx1 + p["projection_max_m"] / mpu]
    found = []
    for a in short:
        for b in short:
            d = z(a["y"]) - z(b["y"])
            if not (bl <= d <= bh):
                continue
            ov = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
            if ov < p["balcony_overlap_share"] * min(a["x1"] - a["x0"], b["x1"] - b["x0"]):
                continue
            storey = next((c for c in chain if -p["balcony_floor_tol_m"] <= c - z(a["y"]) <= 0.05 or abs(c - z(a["y"])) <= 0.05), None)
            if storey is None:
                continue
            found.append({"z": round(z(a["y"]), 3), "storey_z": storey, "x0": min(a["x0"], b["x0"]), "x1": max(a["x1"], b["x1"]),
                          "ids": a["ids"] + b["ids"], "thickness_m": round(d, 3), "kind": "slab_band"})
    rl, rh = p["railing_height_m"]
    for ln in lines:
        length = (ln["x1"] - ln["x0"]) * mpu
        if length < p["railing_len_min_m"] or length > hi or ln["x0"] < bx0 - p["projection_max_m"] / mpu \
                or ln["x1"] > bx1 + p["projection_max_m"] / mpu:
            continue
        storey = next((c for c in chain if rl <= z(ln["y"]) - c <= rh), None)
        if storey is not None:
            found.append({"z": round(storey, 3), "storey_z": storey, "x0": ln["x0"], "x1": ln["x1"], "ids": ln["ids"],
                          "thickness_m": None, "kind": "railing"})
    found.sort(key=lambda f: (f["storey_z"], f["x0"]))
    merged = []
    for f in found:
        if merged and merged[-1]["storey_z"] == f["storey_z"] and f["x0"] <= merged[-1]["x1"] + p["balcony_merge_m"] / mpu:
            m = merged[-1]
            m["x1"] = max(m["x1"], f["x1"])
            m["ids"] = m["ids"] + f["ids"]
        else:
            merged.append(dict(f))
    out = []
    for i, m in enumerate(merged):
        out.append({"id": f"es_{vid}_balcony_{i + 1:03d}", "storey_z": m["storey_z"], "z": m["z"],
                    "x0": round((m["x0"] - bx0) * mpu, 3), "x1": round((m["x1"] - bx0) * mpu, 3),
                    "width_m": round((m["x1"] - m["x0"]) * mpu, 3), "thickness_m": m["thickness_m"], "depth_m": None, "kind": m["kind"],
                    "evidence": ev(sorted(set(m["ids"])))})
    return out


# -------------------------------------------------------------------------------------------- classify an untitled region
def classify_region(ents, texts, mpu: float, room_labels: int = 0, p: Optional[dict] = None) -> Optional[dict]:
    """Is a region of class ``other`` a section or an elevation? Storey lines (long horizontal lines) at a storey pitch across
    the region, a ground line under them, level marks at the left or right edge and no room labels. Returns
    ``{"class", "confidence", "reasons", "evidence"}`` or None."""
    p = p or params()
    strokes = [st for e in ents for st in e.strokes]
    if not strokes or not mpu:
        return None
    site = T.site_area_sheet(texts, p["site_area_classes_min"], p["site_area_texts_min"])
    if site:                          # round S13 (review D20): a zoning sheet's block-area table is a site sheet, whatever its lines look like
        return {"class": "site_plan", "confidence": p["classify_confidence"],
                "reasons": [f"block-area table words {', '.join(site['classes'])} and {site['areas']} area texts"], "evidence": []}
    nt = _norm_texts(texts)
    frame = frame_of(strokes, nt, mpu)
    if frame is None or room_labels > p["classify_room_labels_max"]:
        return None
    marks = mark_rows(nt, strokes, frame, mpu)
    xs = [q[0] for st in strokes for q in st.pts]
    x0, x1 = min(xs), max(xs)
    edge = p["classify_edge_share"] * (x1 - x0)
    at_edge = [m for m in marks if m["x"] - x0 <= edge or x1 - m["x"] <= edge]
    span = (max(m["value"] for m in marks) - min(m["value"] for m in marks)) if marks else 30.0
    body = body_range(strokes, mpu, span, p)
    if body is None or len(at_edge) < p["classify_marks_min"]:
        return None
    width = (body[1] - body[0]) * mpu
    lines = horizontal_lines(UC.segments(strokes), mpu, p)
    z = lambda y: y * mpu + frame["offset"]
    zs = [z(ln["y"]) for ln in lines if (ln["x1"] - ln["x0"]) * mpu >= p["storey_line_share"] * width
          and ln["x0"] <= body[1] and ln["x1"] >= body[0]]
    chain = storey_chain(zs, p)
    if len(chain) < p["classify_storey_lines_min"]:
        return None
    ground = [ln for ln in lines if (ln["x1"] - ln["x0"]) * mpu >= p["ground_span_share"] * width]
    if not ground:
        return None
    return {"class": "elevation", "confidence": p["classify_confidence"],
            "reasons": [f"{len(chain)} storey lines at a storey pitch across the region", f"{len(at_edge)} level marks at the edges",
                        "a ground line under them", "no room labels"],
            "evidence": [{"entity": i, "rule": "classify_elevation", "method": "vector"} for i in ground[0]["ids"][:2]]}


# ---------------------------------------------------------------------------------------------------- the region reader
def read_region(region, p: Optional[dict] = None, north_deg: Optional[float] = None) -> list:
    """The ``drawn_elevation`` records of a ``sheets.model.Region`` (``ents``, ``texts``, ``metres_per_unit``) of class section or
    elevation, or ``other`` when ``classify_region`` recognises one. A region whose title is missing is read as one view."""
    p = p or params()
    mpu = region.metres_per_unit
    if not mpu:
        return []
    titles = title_texts(region.texts)
    cls = region.cls
    if not titles and cls not in ("section", "elevation"):
        c = classify_region(region.ents, region.texts, mpu, int(region.features.get("room_labels") or 0), p)
        if c is None or c["class"] not in ELEVATION_CLASSES:
            return []
        cls = c["class"]
    views = split_views(region.ents, region.texts, titles, mpu, p)
    out = []
    for i, v in enumerate(views):
        v["class"] = v["class"] or (cls if cls in ("section", "elevation") else "elevation")
        rec = read_view(v, region.id, region.file, mpu, p, i, facade_fn=None)
        if rec is None:
            continue
        rec["openings"] = view_openings(region, v, rec, mpu, p)
        if region.cls not in ("section", "elevation"):
            rec["inferred_class"] = True
        out.append(rec)
    return out


def view_openings(region, view: dict, rec: dict, mpu: float, p: dict) -> list:
    """The openings of a view: ``exterior.facade_of`` on the view's entities (assembled window and door rectangles), in the
    view's frame (``x`` metres from the body's left edge, ``sill``/``head`` printed z)."""
    import dataclasses

    from wenart.sheets import exterior as EX

    ents = [e for e in region.ents if e.strokes and view["x0"] <= 0.5 * (e.box[0] + e.box[2]) < view["x1"]]
    if not ents:
        return []
    boxes = [e.box for e in ents]
    gb = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    sub = dataclasses.replace(region, ents=ents, texts=list(view["texts"]), geometry_box=gb, box=gb,
                              title=({"text": view["title"].text} if view["title"] is not None else None))
    zmap = {"y_ref": 0.0, "z_ref": rec["frame"]["offset"], "method": "vector", "evidence": []}
    try:
        _entries, seen = EX.facade_of(sub, zmap, None, None)
    except Exception as exc:  # noqa: BLE001 - a view whose facade the exterior reader cannot assemble: no openings, said in the record
        rec.setdefault("notes", []).append(f"openings not read: {type(exc).__name__}: {str(exc)[:120]}")
        return []
    out = []
    bx0 = rec["body"]["x0_units"]
    by_id = {st.id: st for st in view["strokes"]}

    def x_of(sid, which):
        st = by_id.get(sid) if sid else None
        return None if st is None else (min(q[0] for q in st.pts) if which == "min" else max(q[0] for q in st.pts))

    for i, o in enumerate(seen.get("positions_m") or []):
        sides = o.get("sides") or {}
        lx, rx = x_of(sides.get("left"), "min"), x_of(sides.get("right"), "max")
        if lx is None or rx is None:
            ex = by_id.get(o.get("entity"))
            if ex is not None:
                lx, rx = min(q[0] for q in ex.pts), max(q[0] for q in ex.pts)
        if lx is not None and rx is not None and rx > lx:
            x_left, width = (lx - bx0) * mpu, (rx - lx) * mpu
            x_centre = x_left + width / 2.0
        else:
            x_left, width, x_centre = o.get("x_left"), o.get("width"), o.get("x")
        out.append({"id": f"{rec['id']}_opening_{i + 1:03d}", "kind": o.get("kind"), "x": round(x_centre, 3), "x_left": round(x_left, 3),
                    "width": round(width, 3), "sill": o.get("sill"), "head": o.get("head"), "evidence": o.get("evidence") or [],
                    "entity": o.get("entity")})
    return out


def plain_sheet(file_rel: str, page: int = 1):
    """A stand-in of the sheet a region stands on (its evidence reads ``file`` and ``page``)."""
    return SimpleNamespace(id="s1", space="model", file=file_rel, page=page)


def region_from_dxf(path, file_rel: str, region_id: str = "r1", box=None, mpu: Optional[float] = None, cls: str = "elevation",
                    features: Optional[dict] = None):
    """A ``sheets.model.Region`` of a DXF (the whole model space, or the part inside ``box``) for ``read_region``: the entities
    and texts as the sheets reader groups them. ``mpu`` None: the file's own units (``$INSUNITS``)."""
    from wenart.ingest import dxf_generic
    from wenart.sheets import model as M

    gp = dxf_generic.read_page(str(path), file_rel, region_box=tuple(box) if box else None, units_to_m_override=mpu)
    ents, texts = M.entities_from_page(gp, file_rel)
    boxes = [e.box for e in ents]
    gb = M.box_union(boxes) or (0.0, 0.0, 1.0, 1.0)
    return M.Region(id=region_id, file=file_rel, sheet=plain_sheet(file_rel), box=tuple(box) if box else gb, geometry_box=gb, ents=ents, texts=texts,
                    cls=cls, metres_per_unit=mpu if mpu else gp.units_to_m, features=dict(features or {}))


RULE_PITCH = "elevation_storey_lines"


def storey_pitch(records: list, p: Optional[dict] = None) -> Optional[dict]:
    """The storey pitch the drawn floors give: the median step of the floors of the view with the most floors (at least
    ``pitch_min_floors`` floors, every step within ``pitch_spread_m`` of the median), with the evidence; None otherwise."""
    p = p or params()
    best = None
    for rec in records:
        zs = sorted(s["z"] for s in rec.get("storey_lines") or [] if s["id"] in (rec.get("floors") or []))
        if len(zs) < p["pitch_min_floors"]:
            continue
        steps = [b - a for a, b in zip(zs, zs[1:])]
        med = sorted(steps)[len(steps) // 2]
        if max(abs(s - med) for s in steps) > p["pitch_spread_m"]:
            continue
        if best is None or len(zs) > best["floors"]:
            best = {"pitch_m": round(med, 3), "floors": len(zs), "view": rec["id"], "region": rec["region"], "rule": RULE_PITCH,
                    "evidence": [e for s in rec["storey_lines"] if s["id"] in rec["floors"] for e in s.get("evidence") or []][:8]}
    return best


def pitch_from_regions(regions, p: Optional[dict] = None) -> Optional[dict]:
    """``storey_pitch`` over the elevation regions (``sheets.model.Region``) of a project (read here, each in a few seconds)."""
    p = p or params()
    recs = []
    for r in regions:
        if r.cls == "elevation":
            recs += read_region(r, p)
    return storey_pitch(recs, p)
