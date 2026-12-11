"""A page drawn as the mirror image of the storey it stands on (round R5, cause 2 of phase 2).

What: ``mirror_page(page, kind)`` mirrors a vector ``GenericPage`` in place about the drawing's own origin: ``kind`` ``x`` is ``x -> -x`` (a vertical
axis), ``y`` is ``y -> -y``. Every stroke point, arc (its centre and its start and end angles, the arc keeps its counter-clockwise sense), text
box and dimension point is mirrored; the content of a text is never mirrored (it reads as drawn, only its place moves), the heights, widths,
layers, ids and blocks stay.

Why: two stacking anchors of one pair of storeys can demand a reflection (``register.anchor_flip``): a storey whose plan is drawn mirrored
(a lift east of the stair on one floor and west on the next) never stacks by a shift or a turn. The ingest reads a page in a frame of scale and
shift only (``pipeline._region_origin``), so the reflection is made on the page first; the core then reads a page that is not mirrored, with the
registered origin, and every item it makes (walls, openings, hinge sides, swings, rooms, stairs) is in the building frame the storey below
stands in. The sheets stage keeps the drawing-to-building affine (determinant under zero) for everything that maps a drawn place.

How: pure arithmetic on the page's own lists; a raster page (a wall mask) is not mirrored (returns False, the caller leaves the level in its own
frame and says why).
"""
from __future__ import annotations

import dataclasses
from typing import Optional

KINDS = ("x", "y")


def mirror_point(p, kind: str) -> tuple:
    return (-p[0], p[1]) if kind == "x" else (p[0], -p[1])


def mirror_box(b, kind: str) -> tuple:
    """A box ``(x0, y0, x1, y1)`` mirrored (still min first)."""
    if kind == "x":
        return (-b[2], b[1], -b[0], b[3])
    return (b[0], -b[3], b[2], -b[1])


def mirror_arc(arc: dict, kind: str) -> dict:
    """An arc record ``{"center", "radius", "start_deg", "end_deg"}`` mirrored: the centre moves, a direction at ``t`` degrees goes to ``180 - t``
    (x) or ``-t`` (y), and start and end swap so the arc still runs counter-clockwise from its start."""
    out = dict(arc)
    if arc.get("center") is not None:
        out["center"] = mirror_point(arc["center"], kind)
    s, e = arc.get("start_deg"), arc.get("end_deg")
    if s is not None and e is not None:
        f = (lambda t: (180.0 - float(t)) % 360.0) if kind == "x" else (lambda t: (-float(t)) % 360.0)
        out["start_deg"], out["end_deg"] = f(e), f(s)
    return out


def mirror_page(page, kind: str) -> bool:
    """Mirror ``page`` (its own lists) in place; False (nothing changed) for a raster page or a kind that is not ``x`` or ``y``.

    Round R6 (cause 1): the strokes, texts and dimensions of a page are SHARED with the page cache of ``dxf_generic.read_page_info`` (a copy of a page
    keeps its objects, "never changed by the readers"). A mirror that changed them in place changed the cached drawing too: every later read of that
    file in the same process (the reading check after the ingest, the next region) saw the mirrored drawing, a fresh process (the pre-flight, a pod)
    the drawing as drawn, and the one project gave two readings. The mirror therefore makes new objects; the page's lists hold them and the shared
    ones are never touched."""
    if kind not in KINDS or getattr(page, "wall_mask", None) is not None:
        return False
    strokes = []
    for st in page.strokes:
        strokes.append(dataclasses.replace(st, pts=[mirror_point(q, kind) for q in st.pts], arc=mirror_arc(st.arc, kind) if st.arc else st.arc))
    page.strokes = strokes
    page.texts = [dataclasses.replace(t, box=mirror_box(t.box, kind)) for t in page.texts]
    page.dimensions = [dataclasses.replace(d, p1=mirror_point(d.p1, kind), p2=mirror_point(d.p2, kind)) for d in page.dimensions]
    page.warnings.append(f"the page is mirrored in {kind} (a storey drawn as the mirror image of the one it stands on, inferred)")
    return True


def kind_of(tf) -> Optional[str]:
    """``"x"`` or ``"y"`` when the affine ``tf`` ``[a, b, c, d, e, f]`` is a reflection about an axis of the drawing (a scale of one sign in x and the
    other in y, no turn or skew), else None. The one rule of the ingest (``pipeline._region_mirror``) and of every reader that lays the source
    drawing on the building the ingest made."""
    if not tf or abs(tf[1]) > 1e-12 or abs(tf[3]) > 1e-12:
        return None
    if tf[0] < 0 < tf[4]:
        return "x"
    if tf[4] < 0 < tf[0]:
        return "y"
    return None


def as_built(page, mirrored: Optional[str]):
    """The source page as the ingest read it for a page record whose ``mirrored`` is ``x`` or ``y`` (the record carries its frame): ``page`` itself
    when it is not mirrored, else ``page`` mirrored by ``mirror_page`` (a raster page stays as it is)."""
    if mirrored in KINDS and page is not None:
        mirror_page(page, mirrored)
    return page
