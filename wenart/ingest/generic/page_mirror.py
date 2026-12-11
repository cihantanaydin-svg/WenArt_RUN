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
    """Mirror ``page`` in place; False (nothing changed) for a raster page or a kind that is not ``x`` or ``y``."""
    if kind not in KINDS or getattr(page, "wall_mask", None) is not None:
        return False
    for st in page.strokes:
        st.pts = [mirror_point(q, kind) for q in st.pts]
        if st.arc:
            st.arc = mirror_arc(st.arc, kind)
    for t in page.texts:
        t.box = mirror_box(t.box, kind)
    for d in page.dimensions:
        d.p1, d.p2 = mirror_point(d.p1, kind), mirror_point(d.p2, kind)
    page.warnings.append(f"the page is mirrored in {kind} (a storey drawn as the mirror image of the one it stands on, inferred)")
    return True
