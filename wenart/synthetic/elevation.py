"""A synthetic elevation (structure round S13, 17 Dec 2026): a DXF of one building facade with a known shape.

``draw_elevation(path, spec)`` writes one model space, drawing units metres: the title ``<TITLE> Ö: 1/50`` under the view, a level
mark (triangle and text) at each floor in two columns (left and right of the body), the body's two vertical edges, a slab line
at each floor and at the top, a ground line wider than the body, a parapet (a flat roof) or a pitched roof (two sloped lines),
balconies (a railing line over a floor line), and window rectangles. ``spec`` keys (all optional):

``title`` (default ``GÜNEY CEPHESİ``), ``x0`` (the body's left edge, 6.0), ``width`` (12.0), ``floors`` (the printed floor
levels, ``[0.0, 3.0, 6.0, 9.0]``), ``top`` (the printed level of the flat roof's slab or the eaves, 12.0), ``parapet``
(height of a parapet over the top, metres, 0 = none), ``roof`` (``"flat"`` or ``"pitched"``), ``ridge`` (the printed ridge level of a
pitched roof), ``balconies`` (``[(storey index, x from the body's left, width)]``), ``windows`` (per storey, ``[(x from the body's
left, width)]``), ``marks`` (False: no level marks, the frame then is unreadable), ``title_text`` (False: no title), ``cornice``
(``(projection, height)``: a band over the top level, its two edge lines ``projection`` metres wider than the body at each side and a level
mark at its upper edge).
The expected values are the spec's: the tests compare what the reader finds with them.
"""
from __future__ import annotations

from pathlib import Path

DEFAULT = {"title": "GÜNEY CEPHESİ", "x0": 6.0, "width": 12.0, "floors": [0.0, 3.0, 6.0, 9.0], "top": 12.0, "parapet": 0.0,
           "roof": "flat", "ridge": None, "balconies": [], "windows": None, "marks": True, "title_text": True,
           "slab_overhang": 0.0, "ground": -0.0, "cornice": None}


def draw_elevation(path, spec: dict | None = None) -> Path:
    import ezdxf

    s = dict(DEFAULT, **(spec or {}))
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 6
    msp = doc.modelspace()
    x0, w = float(s["x0"]), float(s["width"])
    x1 = x0 + w
    floors = [float(f) for f in s["floors"]]
    top = float(s["top"])
    ov = float(s["slab_overhang"])
    ground = float(s["ground"])
    base = min(floors + [ground])
    msp.add_line((x0, base), (x0, top + float(s["parapet"])))
    msp.add_line((x1, base), (x1, top + float(s["parapet"])))
    msp.add_line((x0 - 5.0, ground), (x1 + 5.0, ground))                         # the ground line: wider than the body by 5 m
    for f in floors[1:] + [top]:
        msp.add_line((x0 - ov, f), (x1 + ov, f))
    msp.add_line((x0, base), (x1, base))
    if s["roof"] == "pitched" and s["ridge"] is not None:
        ridge = float(s["ridge"])
        mid = 0.5 * (x0 + x1)
        msp.add_line((x0, top), (mid, ridge))
        msp.add_line((mid, ridge), (x1, top))
    elif float(s["parapet"]) > 0:
        msp.add_line((x0, top + float(s["parapet"])), (x1, top + float(s["parapet"])))
    for k, bx, bw in s["balconies"]:
        f = floors[k]
        msp.add_line((x0 + bx, f + 1.05), (x0 + bx + bw, f + 1.05))               # the railing's top rail, 1.05 m over the floor
    corn = s["cornice"]
    if corn:
        for dz in (0.0, float(corn[1])):
            msp.add_line((x0 - float(corn[0]), top + dz), (x1 + float(corn[0]), top + dz))
    wins = s["windows"]
    if wins is None:
        wins = [[(1.5, 1.2), (5.0, 1.2), (8.5, 1.2)] for _ in floors]
    for k, row in enumerate(wins):
        f = floors[k]
        for wx, ww in row:
            a, b = x0 + wx, x0 + wx + ww
            for d in (0.0, 0.06):                                                  # a frame and its glazing line: a window is framed
                for p, q in (((a + d, f + 0.9 + d), (b - d, f + 0.9 + d)), ((b - d, f + 0.9 + d), (b - d, f + 2.1 - d)),
                             ((b - d, f + 2.1 - d), (a + d, f + 2.1 - d)), ((a + d, f + 2.1 - d), (a + d, f + 0.9 + d))):
                    msp.add_line(p, q)
    if s["marks"]:
        h = 0.25
        for col, xm in (("l", x0 - 3.0), ("r", x1 + 3.0)):
            for f in floors + [top] + ([top + float(corn[1])] if corn else []):
                msp.add_line((xm, f), (xm - 0.3, f + 0.3))                         # the mark's triangle: two sloped strokes meeting at the point
                msp.add_line((xm, f), (xm + 0.3, f + 0.3))
                msp.add_line((xm - 0.5, f + 0.3), (xm + 0.5, f + 0.3))
                msp.add_text(f"{f:+.2f}" if f else "±0.00", height=h, dxfattribs={"insert": (xm - 0.5, f + 0.4)})
    if s["title_text"]:
        msp.add_text(f"{s['title']} Ö: 1/50", height=0.4, dxfattribs={"insert": (x0 + w / 2 - 2.0, base - 1.5)})
    path = Path(path)
    doc.saveas(str(path))
    return path
