"""Pure-Python geometry for the Blender scene: boxes, wedges, polygon faces,
box-projected UVs, free-area search and camera frustum tests.

No ``bpy``, no shapely, no numpy: this module runs inside Blender (whose
Python has no shapely) and in the CPU tests outside Blender. Vertices are
``(x, y, z)`` tuples in world metres; faces are index lists wound
counter-clockwise seen from outside, which is what Blender expects for
outward normals.

Milestone 7 (docs/milestone7.md §6.4): ``extrude_profile`` and
``convex_solid`` (the steps of a stair: a convex (s, z) profile pushed across
the flight width), ``rect_union_outline`` (the stair void = the last flight
plus the landing, an L-shaped outline) and ``polygon_faces`` (a ceiling with
the void cut out: trapezoids of "inside the outer polygon and outside every
hole", since a Blender n-gon has no holes).
"""
from __future__ import annotations

import bisect
import math
from typing import Iterable, Optional, Sequence

from wenart import geometry as G

Vec3 = tuple[float, float, float]


# --------------------------------------------------------------------------
# Solid primitives
# --------------------------------------------------------------------------

def box(center: Sequence[float], size: Sequence[float], rotation_deg: float = 0.0
        ) -> tuple[list[Vec3], list[list[int]]]:
    """Axis box of ``size = (w, d, h)`` centred at ``center = (x, y, z)``,
    rotated by ``rotation_deg`` around +Z through its centre.

    Faces are wound so the normals point outwards (checked in the tests).
    """
    w, d, h = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    local = [(-w, -d, -h), (w, -d, -h), (w, d, -h), (-w, d, -h),
             (-w, -d, h), (w, -d, h), (w, d, h), (-w, d, h)]
    verts = [_place(p, center, rotation_deg) for p in local]
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    return verts, faces


def wedge(center: Sequence[float], width: float, depth: float, height: float,
          rotation_deg: float = 0.0) -> tuple[list[Vec3], list[list[int]]]:
    """Triangular prism whose base edge (``width`` long) lies on the local
    y = 0 line and whose apex points to local -Y by ``depth``; ``height`` along
    Z. Used as the "front" marker on furniture proxies.
    """
    hw, hh = width / 2.0, height / 2.0
    local = [(-hw, 0.0, -hh), (hw, 0.0, -hh), (0.0, -depth, -hh),
             (-hw, 0.0, hh), (hw, 0.0, hh), (0.0, -depth, hh)]
    verts = [_place(p, center, rotation_deg) for p in local]
    faces = [[0, 1, 2], [3, 5, 4], [0, 3, 4, 1], [1, 4, 5, 2], [2, 5, 3, 0]]
    return verts, faces


def _place(p: Vec3, center: Sequence[float], rotation_deg: float) -> Vec3:
    x, y = G.rotate_point((p[0], p[1]), rotation_deg)
    return (x + center[0], y + center[1], p[2] + center[2])


def merge(parts: Iterable[tuple[list[Vec3], list[list[int]]]]) -> tuple[list[Vec3], list[list[int]]]:
    """Concatenate several (verts, faces) pieces into one mesh description."""
    verts: list[Vec3] = []
    faces: list[list[int]] = []
    for pv, pf in parts:
        offset = len(verts)
        verts.extend(pv)
        faces.extend([[i + offset for i in f] for f in pf])
    return verts, faces


def oriented_box(points: Iterable[Sequence[float]], rotation_deg: float = 0.0) -> dict:
    """The box of world points in a frame turned by ``rotation_deg`` about +Z.

    Returns ``{"center": [x, y, z], "size": [w, d, h], "rotation_deg": r}``:
    the points are turned by ``-r`` into the piece frame, boxed there
    (w along the piece X, d along the piece Y) and the box centre is turned
    back into the world. This is the ``box3d`` convention of the scene
    manifest (docs/milestone5.md §2.7): a box with these fields, drawn with
    ``box(center, size, rotation_deg)``, encloses the points."""
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in points]
    if not pts:
        raise ValueError("oriented_box needs at least one point")
    rot = float(rotation_deg)
    local = [(*G.rotate_point((x, y), -rot), z) for x, y, z in pts]
    xs = [p[0] for p in local]
    ys = [p[1] for p in local]
    zs = [p[2] for p in local]
    lx, ly = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    cx, cy = G.rotate_point((lx, ly), rot)
    return {"center": [round(cx, 4), round(cy, 4), round((min(zs) + max(zs)) / 2.0, 4)],
            "size": [round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4), round(max(zs) - min(zs), 4)],
            "rotation_deg": rot}


OUTLINE_DIRECTIONS = 32      # the support lines of ``plan_outline`` (every 11.25 degrees: a circle's outline 0.5 % wider)


def plan_outline(points, rotation_deg: float = 0.0, center: Sequence[float] = (0.0, 0.0),
                 n: int = OUTLINE_DIRECTIONS) -> list[list[float]]:
    """The convex plan outline of points (x, y[, z]) in a frame turned by ``rotation_deg`` about ``center`` (30 Oct
    2026, ``box3d["outline"]`` of the scene manifest): the polygon cut out by ``n`` support lines at even directions,
    counter-clockwise, in that frame relative to ``center``, rounded outwards to the millimetre. It holds the points'
    convex hull (an outer bound: a sliver it leaves out is no part of the mesh) and has at most ``n`` corners: a
    freestanding tub's rounded ends, a chair's tapered back stay off its box's corners. [] without points."""
    import numpy as np

    pts = np.asarray([(float(p[0]), float(p[1])) for p in points], dtype=float)
    if not len(pts):
        return []
    r = math.radians(float(rotation_deg))
    c, s = math.cos(r), math.sin(r)
    dx, dy = pts[:, 0] - float(center[0]), pts[:, 1] - float(center[1])
    local = np.stack([c * dx + s * dy, -s * dx + c * dy], axis=1)       # turned by -rotation into the frame
    ang = 2.0 * math.pi * np.arange(n) / n
    dirs = np.stack([np.cos(ang), np.sin(ang)], axis=1)
    support = (local @ dirs.T).max(axis=0) + 0.0005                     # out by half a millimetre (the rounding)
    out = []
    for k in range(n):
        j = (k + 1) % n
        a = np.array([dirs[k], dirs[j]])
        x, y = np.linalg.solve(a, np.array([support[k], support[j]]))
        out.append([round(float(x), 3), round(float(y), 3)])
    return out


def polygon_face(polygon: Sequence[Sequence[float]], z: float, facing_up: bool = True
                 ) -> tuple[list[Vec3], list[list[int]]]:
    """One n-gon face from a 2D polygon at height ``z``. Counter-clockwise
    vertex order gives an upward normal; reversed for ceilings."""
    pts = [tuple(p[:2]) for p in polygon]
    if len(pts) > 1 and G.distance(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    if G.polygon_signed_area(pts) < 0:
        pts = pts[::-1]
    if not facing_up:
        pts = pts[::-1]
    verts = [(float(x), float(y), float(z)) for x, y in pts]
    return verts, [list(range(len(verts)))]


def face_normal(verts: Sequence[Vec3], face: Sequence[int]) -> Vec3:
    """Unit normal of a planar face (Newell's method, works for n-gons)."""
    nx = ny = nz = 0.0
    n = len(face)
    for i in range(n):
        x0, y0, z0 = verts[face[i]]
        x1, y1, z1 = verts[face[(i + 1) % n]]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def face_center(verts: Sequence[Vec3], face: Sequence[int]) -> Vec3:
    xs = [verts[i] for i in face]
    n = float(len(xs))
    return (sum(p[0] for p in xs) / n, sum(p[1] for p in xs) / n, sum(p[2] for p in xs) / n)


# --------------------------------------------------------------------------
# Milestone 7: convex solids, rectangle unions, polygons with holes
# --------------------------------------------------------------------------

def convex_solid(verts: Sequence[Vec3], faces: Sequence[Sequence[int]]) -> tuple[list[Vec3], list[list[int]]]:
    """The faces of a convex solid wound outwards: a face whose normal points
    towards the centroid of the vertices is reversed (valid only for convex
    solids, where every face sees the centroid on its inner side)."""
    verts = [tuple(float(c) for c in v) for v in verts]
    n = float(len(verts))
    centre = (sum(v[0] for v in verts) / n, sum(v[1] for v in verts) / n, sum(v[2] for v in verts) / n)
    out = []
    for f in faces:
        nrm = face_normal(verts, f)
        c = face_center(verts, f)
        if _dot(nrm, (c[0] - centre[0], c[1] - centre[1], c[2] - centre[2])) < 0:
            f = list(reversed(f))
        out.append(list(f))
    return verts, out


def extrude_profile(profile: Sequence[Sequence[float]], origin: Sequence[float], along: Sequence[float],
                    width: float) -> tuple[list[Vec3], list[list[int]]]:
    """A convex profile ``[(s, z), ...]`` (in the vertical plane through
    ``origin`` along the horizontal unit vector ``along``) pushed sideways
    by ``width`` (centred on the plane): two end caps and one quad per
    profile edge, wound outwards. ``origin`` = ``(x, y)``; z is absolute."""
    ux, uy = float(along[0]), float(along[1])
    px, py = -uy, ux                                   # left of ``along``
    h = float(width) / 2.0
    ox, oy = float(origin[0]), float(origin[1])
    k = len(profile)
    verts = []
    for q in (-h, h):
        for s, z in profile:
            verts.append((ox + ux * s + px * q, oy + uy * s + py * q, float(z)))
    faces = [list(range(k)), list(range(k, 2 * k))]
    for j in range(k):
        a, b = j, (j + 1) % k
        faces.append([a, b, k + b, k + a])
    return convex_solid(verts, faces)


def prism(polygon: Sequence[Sequence[float]], z0: float, z1: float) -> tuple[list[Vec3], list[list[int]]]:
    """Vertical prism of a simple 2D polygon from ``z0`` to ``z1``, wound outwards. 13 Nov 2026 (review B3C-03: the
    turns of a stair are often not convex, and the centroid test of ``convex_solid`` wound a side face of a staggered
    U's turn inwards): the faces are wound from the ring's own orientation, which holds for any simple polygon (and
    gives the same faces as ``convex_solid`` for a convex one)."""
    pts = [tuple(p[:2]) for p in polygon]
    if len(pts) > 1 and G.distance(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    k = len(pts)
    verts = [(float(x), float(y), float(z0)) for x, y in pts] + [(float(x), float(y), float(z1)) for x, y in pts]
    if k < 3 or abs(G.polygon_signed_area(pts)) < 1e-15:
        faces = [list(range(k)), list(range(k, 2 * k))]
        for j in range(k):
            a, b = j, (j + 1) % k
            faces.append([a, b, k + b, k + a])
        return convex_solid(verts, faces)
    ccw_ring = G.polygon_signed_area(pts) > 0
    faces = [list(reversed(range(k))), list(range(k, 2 * k))] if ccw_ring else \
        [list(range(k)), list(reversed(range(k, 2 * k)))]
    for j in range(k):
        a, b = j, (j + 1) % k
        faces.append([a, b, k + b, k + a] if ccw_ring else [b, a, k + a, k + b])
    return verts, faces


def rect_union_outline(rects: Sequence[Sequence[float]], tol: float = 1e-7) -> list[list[tuple[float, float]]]:
    """Outline loops of the union of axis-aligned rectangles ``(x0, y0, x1,
    y1)``: counter-clockwise outer loops, clockwise holes, collinear points
    removed. Grid method: the cells between the distinct edge coordinates
    are covered or not; the boundary is every cell side with an uncovered
    neighbour, chained into loops (covered cell on the left)."""
    boxes = [(min(r[0], r[2]), min(r[1], r[3]), max(r[0], r[2]), max(r[1], r[3])) for r in rects]
    boxes = [b for b in boxes if b[2] - b[0] > tol and b[3] - b[1] > tol]
    if not boxes:
        return []

    def uniq(values):
        out = []
        for v in sorted(values):
            if not out or v - out[-1] > tol:
                out.append(v)
        return out

    xs = uniq([b[0] for b in boxes] + [b[2] for b in boxes])
    ys = uniq([b[1] for b in boxes] + [b[3] for b in boxes])
    nx, ny = len(xs) - 1, len(ys) - 1

    # 2 Nov 2026 (real10 run 20261101-233829-full: a 9-floor block, 234 walls a floor; the test of every grid cell
    # against every box took minutes a call and the build several hours): each box marks the cells whose centre lies
    # strictly inside it (the same rule, found by bisection on the sorted cell centres), so the work follows the
    # covered cells instead of cells x boxes
    cxs = [(xs[i] + xs[i + 1]) / 2.0 for i in range(nx)]
    cys = [(ys[j] + ys[j + 1]) / 2.0 for j in range(ny)]
    cells: set[tuple[int, int]] = set()
    for b in boxes:
        i0, i1 = bisect.bisect_right(cxs, b[0]), bisect.bisect_left(cxs, b[2])
        j0, j1 = bisect.bisect_right(cys, b[1]), bisect.bisect_left(cys, b[3])
        for i in range(i0, i1):
            cells.update((i, j) for j in range(j0, j1))
    edges: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for i, j in sorted(cells):
        if (i, j - 1) not in cells:
            edges.setdefault((i, j), []).append((i + 1, j))          # bottom, left to right
        if (i + 1, j) not in cells:
            edges.setdefault((i + 1, j), []).append((i + 1, j + 1))  # right, upwards
        if (i, j + 1) not in cells:
            edges.setdefault((i + 1, j + 1), []).append((i, j + 1))  # top, right to left
        if (i - 1, j) not in cells:
            edges.setdefault((i, j + 1), []).append((i, j))          # left, downwards
    loops = []
    while edges:
        start = min(edges)
        loop = [start]
        cur = start
        while True:
            nxt = edges[cur].pop(0)
            if not edges[cur]:
                del edges[cur]
            if nxt == start:
                break
            loop.append(nxt)
            cur = nxt
            if cur not in edges:      # broken chain (cannot happen for a cell boundary); stop safely
                break
        pts = [(xs[i], ys[j]) for i, j in loop]
        loops.append(_drop_collinear(pts))
    return [lp for lp in loops if len(lp) >= 3]


def _drop_collinear(pts: list[tuple[float, float]], tol: float = 1e-9) -> list[tuple[float, float]]:
    """The points without the ones collinear with their neighbours (order kept): the first such point is deleted, then
    the scan starts again. 2 Nov 2026 (real10): a deletion only changes its two neighbours' test, so the scan goes on
    from the point before it (from the first point when the last one went: the first point's neighbour changed)
    instead of from the start; the same points go in the same order (a wall union outline holds thousands of grid
    points, and the restart from the start made this quadratic)."""
    out = list(pts)
    k = 0
    while len(out) > 3 and k < len(out):
        a, b, c = out[k - 1], out[k], out[(k + 1) % len(out)]
        if abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) <= tol:
            del out[k]
            k = 0 if k >= len(out) else max(k - 1, 0)
        else:
            k += 1
    return out


def polygon_faces(outer: Sequence[Sequence[float]], holes: Sequence[Sequence[Sequence[float]]], z: float,
                  facing_up: bool = True, tol: float = 1e-9) -> tuple[list[Vec3], list[list[int]]]:
    """Faces covering the region inside ``outer`` and outside every polygon
    of ``holes`` (holes may reach beyond ``outer``), at height ``z``.

    Trapezoidal decomposition in horizontal bands: the band edges are every
    vertex y and every y where an edge of one polygon crosses an edge of
    another, so no two edges cross inside a band; in each band the edges
    are sorted along x and the even-odd parity of the outer polygon and of
    the holes says which intervals are inside the region; each interval is a
    trapezoid (or a triangle) between its two bounding edges. Faces are
    counter-clockwise seen from above (``facing_up``) or reversed; vertices
    on the band lines are shared."""
    def clean(poly):
        pts = [(float(p[0]), float(p[1])) for p in poly]
        if len(pts) > 1 and G.distance(pts[0], pts[-1]) < tol:
            pts = pts[:-1]
        return pts

    polys = [clean(outer)] + [clean(h) for h in holes if len(h) >= 3]
    edges = []                                    # (x0, y0, x1, y1, polygon index); non-horizontal only
    for k, poly in enumerate(polys):
        n = len(poly)
        for i in range(n):
            (ax, ay), (bx, by) = poly[i], poly[(i + 1) % n]
            if abs(ay - by) > tol:
                edges.append((ax, ay, bx, by, k))
    ys = {p[1] for poly in polys for p in poly}
    for i, e in enumerate(edges):
        for f in edges[i + 1:]:
            if e[4] == f[4]:
                continue
            y = _edge_crossing_y(e, f, tol)
            if y is not None:
                ys.add(y)
    bands = []
    for y in sorted(ys):
        if not bands or y - bands[-1] > tol:
            bands.append(y)
    verts: list[Vec3] = []
    index: dict[tuple[float, float], int] = {}

    def vid(x: float, y: float) -> int:
        key = (round(x, 9), round(y, 9))
        if key not in index:
            index[key] = len(verts)
            verts.append((x, y, float(z)))
        return index[key]

    faces: list[list[int]] = []
    for y0, y1 in zip(bands, bands[1:]):
        ym = (y0 + y1) / 2.0
        hits = []
        for ax, ay, bx, by, k in edges:
            if min(ay, by) < ym < max(ay, by):
                def x_at(y, ax=ax, ay=ay, bx=bx, by=by):
                    return ax + (bx - ax) * (y - ay) / (by - ay)
                hits.append((x_at(ym), x_at(y0), x_at(y1), k))
        hits.sort(key=lambda h: h[0])
        parity = [False] * len(polys)
        left = None
        for xm, x0, x1, k in hits:
            was = parity[0] and not any(parity[1:])
            parity[k] = not parity[k]
            now = parity[0] and not any(parity[1:])
            if now and not was:
                left = (x0, x1)
            elif was and not now and left is not None:
                lx0, lx1 = left
                bottom = x0 - lx0 > tol
                top = x1 - lx1 > tol
                if bottom and top:
                    face = [vid(lx0, y0), vid(x0, y0), vid(x1, y1), vid(lx1, y1)]
                elif bottom:
                    face = [vid(lx0, y0), vid(x0, y0), vid(lx1, y1)]
                elif top:
                    face = [vid(lx0, y0), vid(x1, y1), vid(lx1, y1)]
                else:
                    face = None
                if face is not None:
                    faces.append(face if facing_up else list(reversed(face)))
                left = None
    return verts, faces


def _edge_crossing_y(e, f, tol: float) -> float | None:
    """y of the proper crossing of two segments (None when parallel or not crossing)."""
    ax, ay, bx, by = e[:4]
    cx, cy, dx, dy = f[:4]
    rx, ry = bx - ax, by - ay
    sx, sy = dx - cx, dy - cy
    den = rx * sy - ry * sx
    if abs(den) < 1e-15:
        return None
    t = ((cx - ax) * sy - (cy - ay) * sx) / den
    u = ((cx - ax) * ry - (cy - ay) * rx) / den
    if -tol <= t <= 1 + tol and -tol <= u <= 1 + tol:
        return ay + t * ry
    return None


def faces_area(verts: Sequence[Vec3], faces: Sequence[Sequence[int]]) -> float:
    """Total area of planar faces projected on the XY plane (absolute)."""
    total = 0.0
    for f in faces:
        total += abs(G.polygon_signed_area([verts[i][:2] for i in f]))
    return total


# --------------------------------------------------------------------------
# Box projection UVs (metres)
# --------------------------------------------------------------------------

def box_uv(point: Vec3, normal: Vec3) -> tuple[float, float]:
    """UV in metres for a point on a face with the given normal: the two world
    axes that are not the dominant normal axis. A texture with a real-world
    size of ``size_m`` then tiles correctly after dividing by that size."""
    ax, ay, az = abs(normal[0]), abs(normal[1]), abs(normal[2])
    x, y, z = point
    if az >= ax and az >= ay:
        return (x, y)
    if ax >= ay:
        return (y, z)
    return (x, z)


LONG_SIDE_RATIO = 1.5       # a vertical face this much longer than tall runs its grain along its length


def oriented_box_uv(point: Vec3, normal: Vec3, extent: Vec3, offset: tuple[float, float] = (0.0, 0.0)
                    ) -> tuple[float, float]:
    """31 Oct 2026 (the user: "better textures"): the box UV in metres of a point on one of our own pieces, in the
    piece's frame: like ``box_uv``, but ``v`` (the image height: a veneer's grain) runs along the face's longer side on
    a horizontal face (a table top's grain follows its length) and along a vertical face's length when it is
    ``LONG_SIDE_RATIO`` longer than tall (a plinth, a drawer front, a rail; else up, like a door), plus ``offset``."""
    ax, ay, az = abs(normal[0]), abs(normal[1]), abs(normal[2])
    x, y, z = point
    ex, ey, ez = (abs(float(e)) for e in extent)
    if az >= ax and az >= ay:
        u, v = (y, x) if ex >= ey else (x, y)
    elif ax >= ay:
        u, v = (z, y) if ey > LONG_SIDE_RATIO * ez else (y, z)
    else:
        u, v = (z, x) if ex > LONG_SIDE_RATIO * ez else (x, z)
    return (u + offset[0], v + offset[1])


def part_uv_offset(normal: Vec3, lo: Vec3, hi: Vec3, span_m: float = 1.0) -> tuple[float, float]:
    """A stable offset in ``[0, span_m)`` metres for one face of a part (pure): a hash of the face's dominant axis and
    its box rounded to the millimetre, so the same part gets the same patch on every build and its neighbours others."""
    import hashlib
    axis = max(range(3), key=lambda k: abs(normal[k]))
    key = f"{axis}:{round(float(lo[axis]) if normal[axis] < 0 else float(hi[axis]), 3)}:" + ":".join(
        f"{round(float(lo[k]), 3)},{round(float(hi[k]), 3)}" for k in range(3) if k != axis)
    h = hashlib.sha256(key.encode("ascii")).digest()
    return (round(int.from_bytes(h[:4], "big") / 2 ** 32 * span_m, 4),
            round(int.from_bytes(h[4:8], "big") / 2 ** 32 * span_m, 4))


# --------------------------------------------------------------------------
# 2D helpers for placement (rooms, proxies, free area)
# --------------------------------------------------------------------------

def distance_to_polygon_edges(p: Sequence[float], polygon: Sequence[Sequence[float]]) -> float:
    """Shortest distance from a point to any edge of a polygon."""
    n = len(polygon)
    return min(G.point_segment_distance(p, polygon[i], polygon[(i + 1) % n]) for i in range(n))


def distance_to_rect(p: Sequence[float], center: Sequence[float], size: Sequence[float],
                     rotation_deg: float) -> float:
    """Distance from a point to a rotated rectangle (0 when inside)."""
    lx, ly = G.rotate_point(p, -rotation_deg, center)
    dx = max(abs(lx - center[0]) - size[0] / 2.0, 0.0)
    dy = max(abs(ly - center[1]) - size[1] / 2.0, 0.0)
    return math.hypot(dx, dy)


def point_is_free(p: Sequence[float], polygon: Sequence[Sequence[float]], obstacles: Sequence[dict],
                  wall_clearance: float = 0.5, obstacle_clearance: float = 0.3) -> bool:
    """True when ``p`` lies inside the room polygon shrunk by ``wall_clearance``
    and outside every obstacle footprint grown by ``obstacle_clearance``.

    ``obstacles`` are dicts with ``center``, ``size`` and ``rotation_deg`` (the
    furniture footprint shape of the building JSON).
    """
    if not G.point_in_polygon(p, polygon):
        return False
    if distance_to_polygon_edges(p, polygon) < wall_clearance - 1e-9:
        return False
    for ob in obstacles:
        if distance_to_rect(p, ob["center"], ob["size"], ob["rotation_deg"]) < obstacle_clearance - 1e-9:
            return False
    return True


def free_points(polygon: Sequence[Sequence[float]], obstacles: Sequence[dict], step: float = 0.1,
                wall_clearance: float = 0.5, obstacle_clearance: float = 0.3) -> list[tuple[float, float]]:
    """Grid sample of the free area of a room (see ``point_is_free``)."""
    x0, y0, x1, y1 = G.bbox(polygon)
    out = []
    nx = int((x1 - x0) / step) + 1
    ny = int((y1 - y0) / step) + 1
    for i in range(nx):
        for j in range(ny):
            p = (x0 + i * step, y0 + j * step)
            if point_is_free(p, polygon, obstacles, wall_clearance, obstacle_clearance):
                out.append(p)
    return out


def inward_normal(a: Sequence[float], b: Sequence[float], polygon: Sequence[Sequence[float]]) -> tuple[float, float]:
    """Unit normal of the edge a-b that points into the polygon."""
    nx, ny = G.unit_normal_left(a, b)
    mid = G.segment_midpoint(a, b)
    probe = (mid[0] + nx * 0.05, mid[1] + ny * 0.05)
    if G.point_in_polygon(probe, polygon):
        return (nx, ny)
    return (-nx, -ny)


def longest_edge(polygon: Sequence[Sequence[float]]) -> tuple[tuple[float, float], tuple[float, float]]:
    """End points of the longest edge of a polygon."""
    n = len(polygon)
    best = None
    for i in range(n):
        a, b = polygon[i], polygon[(i + 1) % n]
        length = G.distance(a, b)
        if best is None or length > best[0]:
            best = (length, (tuple(a[:2]), tuple(b[:2])))
    return best[1]


def nearest_edge(p: Sequence[float], polygon: Sequence[Sequence[float]]
                 ) -> tuple[float, tuple[tuple[float, float], tuple[float, float]]]:
    """Distance and end points of the polygon edge closest to ``p``."""
    n = len(polygon)
    best = None
    for i in range(n):
        a, b = polygon[i], polygon[(i + 1) % n]
        d = G.point_segment_distance(p, a, b)
        if best is None or d < best[0]:
            best = (d, (tuple(a[:2]), tuple(b[:2])))
    return best


# --------------------------------------------------------------------------
# Camera frustum (the camera's lens on a 36 mm sensor, landscape)
# --------------------------------------------------------------------------

def frustum_tangents(lens_mm: float, sensor_mm: float, resolution: Sequence[int]) -> tuple[float, float]:
    """``(tan(h_fov/2), tan(v_fov/2))`` for a landscape camera with the sensor
    width mapped to the image width (Blender sensor_fit AUTO / HORIZONTAL).
    The lens shift does not change them; it moves the frustum (see
    ``point_in_frustum``)."""
    th = (sensor_mm / 2.0) / lens_mm
    tv = th * resolution[1] / resolution[0]
    return th, tv


def camera_basis(position: Sequence[float], target: Sequence[float]) -> tuple[Vec3, Vec3, Vec3]:
    """Forward, right and up unit vectors of a camera looking from
    ``position`` at ``target`` with world +Z up."""
    f = _normalise((target[0] - position[0], target[1] - position[1], target[2] - position[2]))
    r = _normalise(_cross(f, (0.0, 0.0, 1.0)))
    if r == (0.0, 0.0, 0.0):  # looking straight down: pick +X as right
        r = (1.0, 0.0, 0.0)
    u = _cross(r, f)
    return f, r, u


def point_in_frustum(point: Sequence[float], position: Sequence[float], target: Sequence[float],
                     tangents: tuple[float, float], near: float = 0.05, shift_x: float = 0.0,
                     shift_y: float = 0.0) -> bool:
    """True when the 3D point is in front of the camera and inside its field of view.

    ``shift_x``/``shift_y``: Blender's lens shift in units of the image
    width (docs/milestone6.md §1.3). With slopes ``a = (v.r)/(v.f)`` and
    ``b = (v.u)/(v.f)`` the frame is ``|a - 2 th shift_x| <= th`` and
    ``|b - 2 th shift_y| <= tv`` (``th, tv = tangents``; ``2 th`` = W / f):
    a negative ``shift_y`` moves the frame down, a positive ``shift_x`` to the
    right. Shift 0 is the plain frustum."""
    f, r, u = camera_basis(position, target)
    v = (point[0] - position[0], point[1] - position[1], point[2] - position[2])
    z = _dot(v, f)
    if z <= near:
        return False
    ca = 2.0 * tangents[0] * float(shift_x)
    cb = 2.0 * tangents[0] * float(shift_y)
    return abs(_dot(v, r) - ca * z) <= tangents[0] * z and abs(_dot(v, u) - cb * z) <= tangents[1] * z


# --------------------------------------------------------------------------
# Milestone 10 (docs/milestone10.md §3.2): outlines, half-plane clipping, convex pieces
# --------------------------------------------------------------------------

def clean_polygon(polygon: Sequence[Sequence[float]], tol: float = 1e-9) -> list[tuple[float, float]]:
    """``(x, y)`` points without the closing duplicate and without repeated points."""
    out: list[tuple[float, float]] = []
    for p in polygon:
        q = (float(p[0]), float(p[1]))
        if not out or G.distance(out[-1], q) > tol:
            out.append(q)
    if len(out) > 1 and G.distance(out[0], out[-1]) <= tol:
        out.pop()
    return out


def ccw(polygon: Sequence[Sequence[float]]) -> list[tuple[float, float]]:
    """The polygon counter-clockwise (positive signed area)."""
    pts = clean_polygon(polygon)
    return pts if G.polygon_signed_area(pts) >= 0 else pts[::-1]


def convex_hull(points: Iterable[Sequence[float]]) -> list[tuple[float, float]]:
    """Counter-clockwise convex hull (Andrew's monotone chain), collinear points dropped. 13 Nov 2026 (review BLD-06:
    two x values one ULP apart broke the sort order and a true corner was popped): the points are snapped to 1e-9 m
    first."""
    pts = sorted({(round(float(p[0]), 9), round(float(p[1]), 9)) for p in points})
    if len(pts) <= 2:
        return pts

    def half(seq):
        out: list[tuple[float, float]] = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 1e-12:
                out.pop()
            out.append(p)
        return out

    lower, upper = half(pts), half(reversed(pts))
    return lower[:-1] + upper[:-1]


def clip_half_plane(polygon: Sequence[Sequence[float]], a: float, b: float, c: float,
                    tol: float = 1e-12) -> list[tuple[float, float]]:
    """The part of a polygon where ``a x + b y + c <= 0`` (Sutherland-Hodgman against one half-plane;
    exact for convex polygons, area-correct for concave ones)."""
    pts = [(float(p[0]), float(p[1])) for p in polygon]
    if not pts:
        return []
    out: list[tuple[float, float]] = []
    n = len(pts)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        dp, dq = a * p[0] + b * p[1] + c, a * q[0] + b * q[1] + c
        if dp <= tol:
            out.append(p)
        if (dp < -tol and dq > tol) or (dp > tol and dq < -tol):
            t = dp / (dp - dq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return clean_polygon(out, 1e-9) if len(out) >= 3 else []


def convex_pieces(outer: Sequence[Sequence[float]], holes: Sequence[Sequence[Sequence[float]]] = ()
                  ) -> list[list[tuple[float, float]]]:
    """The region inside ``outer`` and outside every hole as convex pieces (the trapezoids of
    ``polygon_faces``), each counter-clockwise."""
    verts, faces = polygon_faces(outer, [h for h in holes if len(h) >= 3], 0.0, facing_up=True)
    return [[(verts[i][0], verts[i][1]) for i in f] for f in faces]


def _segment_cut_params(p, q, a, b, tol: float = 1e-9) -> list[float]:
    """Parameters on ``p``-``q`` (0..1) where the segment ``a``-``b`` crosses or touches it (collinear
    overlaps give the projected ends of ``a``-``b``)."""
    rx, ry = q[0] - p[0], q[1] - p[1]
    sx, sy = b[0] - a[0], b[1] - a[1]
    den = rx * sy - ry * sx
    rr = rx * rx + ry * ry
    if rr < tol:
        return []
    if abs(den) < tol * math.sqrt(rr * (sx * sx + sy * sy) + 1e-30):
        if abs((a[0] - p[0]) * ry - (a[1] - p[1]) * rx) > 1e-7 * math.sqrt(rr):
            return []                                       # parallel, apart
        return [t for t in (((a[0] - p[0]) * rx + (a[1] - p[1]) * ry) / rr, ((b[0] - p[0]) * rx + (b[1] - p[1]) * ry) / rr)
                if 0.0 < t < 1.0]
    t = ((a[0] - p[0]) * sy - (a[1] - p[1]) * sx) / den
    u = ((a[0] - p[0]) * ry - (a[1] - p[1]) * rx) / den
    return [t] if 0.0 < t < 1.0 and -1e-9 <= u <= 1.0 + 1e-9 else []


def polygon_union_outline(polys: Sequence[Sequence[Sequence[float]]], eps: float = 1e-5
                          ) -> list[list[tuple[float, float]]]:
    """The boundary loops of the union of convex polygons at any angle (pure; review #24): every edge cut where
    another polygon's edge meets it, the pieces kept that have a polygon on their left and none on their right,
    joined into loops (counter-clockwise outer loops, clockwise holes)."""
    return [lp for lp, _closed in _union_loops(polys, eps)]


def _union_loops(polys: Sequence[Sequence[Sequence[float]]], eps: float = 1e-5
                 ) -> list[tuple[list[tuple[float, float]], bool]]:
    """``polygon_union_outline``'s loops, each with whether its chain came back to its start (R1, 4 Dec 2026: a chain
    that stops at a dead end is no closed loop; two nearly collinear edges a few micrometres apart, as a turned drawing
    leaves them, drop a boundary piece and break the chain)."""
    rings = [ccw(p) for p in polys if len(p) >= 3]
    edges = [(r[i], r[(i + 1) % len(r)]) for r in rings for i in range(len(r))]

    def inside_any(pt) -> bool:
        return any(G.point_in_polygon(pt, r) and distance_to_polygon_edges(pt, r) > eps / 10.0 for r in rings)

    pieces: dict = {}
    for k, (p, q) in enumerate(edges):
        ts = sorted({0.0, 1.0, *(t for j, (a, b) in enumerate(edges) if j != k for t in _segment_cut_params(p, q, a, b))})
        length = G.distance(p, q)
        if length < 1e-9:
            continue
        nx, ny = G.unit_normal_left(p, q)
        for t0, t1 in zip(ts, ts[1:]):
            if (t1 - t0) * length < 1e-7:
                continue
            a = (p[0] + (q[0] - p[0]) * t0, p[1] + (q[1] - p[1]) * t0)
            b = (p[0] + (q[0] - p[0]) * t1, p[1] + (q[1] - p[1]) * t1)
            m = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            if inside_any((m[0] - nx * eps, m[1] - ny * eps)):
                continue                                   # something on its outside: not a boundary piece
            ka = (round(a[0], 6), round(a[1], 6))
            pieces.setdefault(ka, []).append((round(b[0], 6), round(b[1], 6)))
    loops = []
    while pieces:
        start = next(iter(pieces))
        loop, cur, closed = [start], start, False
        while True:
            nxt = pieces.get(cur)
            if not nxt:
                break
            cur2 = nxt.pop()
            if not nxt:
                del pieces[cur]
            if cur2 == start:
                closed = True
                break
            loop.append(cur2)
            cur = cur2
        if len(loop) >= 3:
            loops.append((_drop_collinear(loop, 1e-7) if len(loop) > 3 else loop, closed))
    return loops


def _orient(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _segments_meet(a, b, c, d, tol: float) -> bool:
    """Segments ``a``-``b`` and ``c``-``d`` cross or touch (within ``tol`` metres)."""
    def on(p, q, r) -> bool:                      # r on p-q (r collinear within tol)
        return min(p[0], q[0]) - tol <= r[0] <= max(p[0], q[0]) + tol and \
            min(p[1], q[1]) - tol <= r[1] <= max(p[1], q[1]) + tol
    lab, lcd = max(G.distance(a, b), 1e-12), max(G.distance(c, d), 1e-12)
    o1, o2 = _orient(a, b, c) / lab, _orient(a, b, d) / lab
    o3, o4 = _orient(c, d, a) / lcd, _orient(c, d, b) / lcd
    if ((o1 > tol and o2 < -tol) or (o1 < -tol and o2 > tol)) and ((o3 > tol and o4 < -tol) or (o3 < -tol and o4 > tol)):
        return True
    return (abs(o1) <= tol and on(a, b, c)) or (abs(o2) <= tol and on(a, b, d)) or \
        (abs(o3) <= tol and on(c, d, a)) or (abs(o4) <= tol and on(c, d, b))


def ring_is_simple(ring: Sequence[Sequence[float]], tol: float = 1e-9) -> bool:
    """The closed ring ``ring`` (no repeated last point) has no two edges that cross or touch apart from neighbours at
    their shared corner, and no corner folds back onto its edge (pure; R1, 4 Dec 2026). Edges are swept by x."""
    pts = []
    for p in ring:
        if not pts or G.distance(pts[-1], p) > tol:
            pts.append((float(p[0]), float(p[1])))
    if len(pts) > 1 and G.distance(pts[0], pts[-1]) <= tol:
        pts.pop()
    n = len(pts)
    if n < 3:
        return False
    segs = sorted((min(pts[i][0], pts[(i + 1) % n][0]), max(pts[i][0], pts[(i + 1) % n][0]), i) for i in range(n))
    active: list = []
    for x0, x1, i in segs:
        active = [s for s in active if s[1] >= x0 - tol]
        a, b = pts[i], pts[(i + 1) % n]
        for _x0, _x1, j in active:
            c, d = pts[j], pts[(j + 1) % n]
            if (j - i) % n == 1 or (i - j) % n == 1:
                v, p, q = (b, a, d) if (j - i) % n == 1 else (a, b, c)     # the shared corner and the far ends
                cross = (p[0] - v[0]) * (q[1] - v[1]) - (p[1] - v[1]) * (q[0] - v[0])
                dot = (p[0] - v[0]) * (q[0] - v[0]) + (p[1] - v[1]) * (q[1] - v[1])
                if abs(cross) <= tol * max(G.distance(v, p) * G.distance(v, q), 1e-12) ** 0.5 and dot > 0.0:
                    return False                  # folds back along its own edge
                continue
            if _segments_meet(a, b, c, d, tol):
                return False
        active.append((x0, x1, i))
    return True


def _family_angle(dirs: Sequence[tuple[float, float]], tol_deg: float) -> Optional[float]:
    """The one direction (degrees, modulo 90) that every ``(angle, length)`` lies within ``tol_deg`` of (the
    length-weighted circular mean, period 90), or None (walls at several angles)."""
    cx = sum(ln * math.cos(math.radians(4.0 * a)) for a, ln in dirs)
    cy = sum(ln * math.sin(math.radians(4.0 * a)) for a, ln in dirs)
    if math.hypot(cx, cy) < 1e-12:
        return None
    theta = (math.degrees(math.atan2(cy, cx)) / 4.0) % 90.0
    for a, _ln in dirs:
        d = (a - theta) % 90.0
        if min(d, 90.0 - d) > tol_deg:
            return None
    return theta


def _turned_rect_outline(quads: Sequence[Sequence[Sequence[float]]], theta: float) -> list[tuple[float, float]]:
    """The outer loop of the union of ``quads`` whose sides all run at ``theta`` (modulo 90): turned by -``theta`` they
    are axis-parallel, their exact grid union (``rect_union_outline``) turned back; [] when none."""
    c, s = math.cos(math.radians(theta)), math.sin(math.radians(theta))
    rects = []
    for q in quads:
        pts = [(c * p[0] + s * p[1], -s * p[0] + c * p[1]) for p in q]
        rects.append((min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
    outer = [lp for lp in rect_union_outline(rects) if G.polygon_signed_area(lp) > 0]
    if not outer:
        return []
    best = max(outer, key=G.polygon_area)
    return [(round(c * x - s * y, 6), round(s * x + c * y, 6)) for x, y in best]


def _snapped_union_outline(quads: Sequence[Sequence[Sequence[float]]], grid: float = 1e-6
                           ) -> list[tuple[float, float]]:
    """The largest outer ring of the union of ``quads`` by GEOS overlay snap-rounded to ``grid`` metres (robust to
    nearly collinear edges); [] where shapely is missing (inside Blender) or nothing is left."""
    try:
        import shapely
        from shapely.geometry import Polygon
    except ImportError:
        return []
    polys = [Polygon([(float(p[0]), float(p[1])) for p in q]) for q in quads if len(q) >= 3]
    polys = [p if p.is_valid else p.buffer(0) for p in polys]
    polys = [p for p in polys if not p.is_empty]
    if not polys:
        return []
    u = shapely.union_all(polys, grid_size=grid)
    parts = [g for g in getattr(u, "geoms", [u]) if g.geom_type == "Polygon" and not g.is_empty]
    if not parts:
        return []
    best = max(parts, key=lambda g: Polygon(g.exterior).area)
    ring = [(round(x, 6), round(y, 6)) for x, y in list(best.exterior.coords)[:-1]]
    ring = ring if G.polygon_signed_area(ring) > 0 else ring[::-1]
    return _drop_collinear(ring, 1e-7) if len(ring) > 3 else ring


WALL_OUTLINE_CACHE_MAX = 512               # outlines kept (one per distinct wall set; a build asks each many times)
_WALL_OUTLINE_CACHE: dict = {}


def wall_outline(walls: Sequence[dict], tol_deg: float = 0.5) -> tuple[list[tuple[float, float]], str]:
    """``(outline, method)``: the outer outline of the union of the wall rectangles (centre line,
    thickness), counter-clockwise: the outer face of the outer walls. Axis-parallel walls (within
    ``tol_deg``) give the exact union (``rect_union_outline``, method ``wall_union``); walls at other angles the
    exact union of their quads (``polygon_union_outline``, method ``wall_union``; review #24); the convex hull of
    every wall corner (method ``convex_hull``, an approximation the callers record as assumed) only when that
    fails.
    2 Nov 2026 (real10 run 20261101-233829-full): the outline of a wall set is cached by its centre lines and
    thicknesses (the architect's rounds and the build ask for the same floor's outline many times); a copy is
    returned, so a caller may change it."""
    try:
        key = (round(float(tol_deg), 6), tuple((tuple(map(float, w["start"])), tuple(map(float, w["end"])),
                                              float(w["thickness"])) for w in walls))
    except (KeyError, TypeError, ValueError):
        key = None
    hit = _WALL_OUTLINE_CACHE.get(key) if key is not None else None
    if hit is not None:
        return list(hit[0]), hit[1]
    loop, method = _wall_outline(walls, tol_deg)
    if key is not None:
        if len(_WALL_OUTLINE_CACHE) >= WALL_OUTLINE_CACHE_MAX:
            _WALL_OUTLINE_CACHE.pop(next(iter(_WALL_OUTLINE_CACHE)))
        _WALL_OUTLINE_CACHE[key] = (tuple(loop), method)
    return list(loop), method


def _outline_sound_on() -> bool:
    try:
        from wenart.ingest import rule_guards as RG
    except ImportError:                              # pragma: no cover - a stripped copy of the package
        return True
    return RG.active("r1_outline_sound")


def _wall_outline(walls: Sequence[dict], tol_deg: float) -> tuple[list[tuple[float, float]], str]:
    """``wall_outline`` without the cache. R1 (4 Dec 2026; rule ``r1_outline_sound``): the loop traced at any angle is
    kept only when its chain closed and it is a simple ring; else (a turned drawing's nearly collinear edges a few
    micrometres apart drop a boundary piece: swiss-b1074 turned 37 degrees lost half its outline, and the self-crossing
    ring crashed the outdoor spaces) the outline is made again: walls of one direction family turned onto the axes and
    united exactly (``_turned_rect_outline``, pure), else the union snapped to 1 µm (``_snapped_union_outline``, where
    shapely is present), else the convex hull (method ``convex_hull``, recorded as assumed by the callers)."""
    rects, corners, axis, quads, dirs = [], [], True, [], []
    for w in walls:
        length = G.distance(w["start"], w["end"])
        if length < 1e-9:
            continue
        # Square end caps (half the thickness past each end): two walls meeting at their centre-line
        # corner leave the outer corner square open otherwise.
        half = float(w["thickness"]) / 2.0
        s = G.point_at_distance(w["start"], w["end"], -half)
        e = G.point_at_distance(w["start"], w["end"], length + half)
        quad = G.centerline_to_rectangle(s, e, float(w["thickness"]))
        corners.extend(quad)
        quads.append(quad)
        ang = G.segment_angle_deg(w["start"], w["end"]) % 90.0
        dirs.append((ang, length))
        if min(ang, 90.0 - ang) > tol_deg:
            axis = False
        xs, ys = [p[0] for p in quad], [p[1] for p in quad]
        rects.append((min(xs), min(ys), max(xs), max(ys)))
    if not rects:
        return [], "none"
    if axis:
        loops = [(lp, True) for lp in rect_union_outline(rects)]
    else:
        loops = _union_loops(quads)
    outer = [(lp, closed) for lp, closed in loops if G.polygon_signed_area(lp) > 0]
    best = max(outer, key=lambda x: G.polygon_area(x[0])) if outer else None
    if best is not None and (axis or not _outline_sound_on() or (best[1] and ring_is_simple(best[0]))):
        return best[0], "wall_union"
    if not axis and _outline_sound_on() and (best is not None or any(not closed for _lp, closed in loops)):
        theta = _family_angle(dirs, tol_deg)
        again = _turned_rect_outline(quads, theta) if theta is not None else _snapped_union_outline(quads)
        if len(again) >= 3:
            return again, "wall_union"
    return convex_hull(corners), "convex_hull"


def oriented_rectangle(polygon: Sequence[Sequence[float]]) -> dict:
    """The smallest rectangle around a polygon (rotating the convex hull's edge directions):
    ``{"center", "u", "v", "half": (A, B), "fill"}`` with ``u`` along the longer side (A >= B), ``v`` = ``u``
    turned 90 degrees counter-clockwise, and ``fill`` = polygon area / rectangle area (1 for a rectangle)."""
    hull = convex_hull(polygon)
    best = None
    n = len(hull)
    for i in range(n):
        p, q = hull[i], hull[(i + 1) % n]
        length = G.distance(p, q)
        if length < 1e-9:
            continue
        u = ((q[0] - p[0]) / length, (q[1] - p[1]) / length)
        v = (-u[1], u[0])
        s = [x * u[0] + y * u[1] for x, y in hull]
        t = [x * v[0] + y * v[1] for x, y in hull]
        area = (max(s) - min(s)) * (max(t) - min(t))
        if best is None or area < best[0] - 1e-9:
            best = (area, u, v, (min(s), max(s)), (min(t), max(t)))
    if best is None:
        raise ValueError("oriented_rectangle needs a polygon with area")
    area, u, v, (s0, s1), (t0, t1) = best
    sc, tc = (s0 + s1) / 2.0, (t0 + t1) / 2.0
    centre = (u[0] * sc + v[0] * tc, u[1] * sc + v[1] * tc)
    a, b = (s1 - s0) / 2.0, (t1 - t0) / 2.0
    if a < b - 1e-9:
        u, a, b = v, b, a
    u = _axis_tidy(u)
    v = (-u[1], u[0])
    fill = G.polygon_area(clean_polygon(polygon)) / area if area > 0 else 0.0
    return {"center": centre, "u": u, "v": v, "half": (a, b), "fill": fill}


def _axis_tidy(u: tuple[float, float]) -> tuple[float, float]:
    """A direction within 1e-9 of an axis snapped onto it, pointing to +X (or +Y for a vertical one)."""
    x, y = u
    if abs(x) < 1e-9:
        x = 0.0
    if abs(y) < 1e-9:
        y = 0.0
    if x < 0 or (x == 0 and y < 0):
        x, y = -x, -y
    n = math.hypot(x, y)
    return (x / n, y / n)


JOG_PARALLEL_DEG = 10.0         # two edges this close in direction are one facade line with a jog between them


def _line_project(pt, a, b) -> tuple[float, float]:
    """``pt`` projected square onto the line through ``a`` and ``b``."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    den = dx * dx + dy * dy
    if den < 1e-18:
        return (float(a[0]), float(a[1]))
    t = ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / den
    return (a[0] + dx * t, a[1] + dy * t)


SIMPLE_BOX_M = 1e-2            # simple_polygon: the edge box margin (far above the tests' 1e-9 tolerance)
SIMPLE_SHORT_M = 1e-6          # simple_polygon: an edge this short is tested against every edge


def simple_polygon(polygon: Sequence[Sequence[float]], tol: float = 1e-9) -> bool:
    """True when no two non-adjacent edges of the polygon cross or touch (pure)."""
    pts = list(polygon)
    n = len(pts)
    if n < 3:
        return False

    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return 0 if abs(v) <= tol else (1 if v > 0 else -1)

    def on_seg(a, b, c):
        return min(a[0], b[0]) - tol <= c[0] <= max(a[0], b[0]) + tol and \
            min(a[1], b[1]) - tol <= c[1] <= max(a[1], b[1]) + tol

    def meets(i: int, j: int) -> bool:
        a, b = pts[i], pts[(i + 1) % n]
        c, d = pts[j], pts[(j + 1) % n]
        o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
        if o1 != o2 and o3 != o4:
            return True
        return (o1 == 0 and on_seg(a, b, c)) or (o2 == 0 and on_seg(a, b, d)) or \
            (o3 == 0 and on_seg(c, d, a)) or (o4 == 0 and on_seg(c, d, b))

    # 2 Nov 2026 (real10 run 20261101-233829-full: 188-point outlines, 23 million orientation tests a prepare round):
    # two edges whose boxes lie apart by more than SIMPLE_BOX_M can neither cross nor touch (a crossing point lies in
    # both boxes; the tolerance of the tests is far smaller), so only edges whose x ranges meet are tested, swept in
    # the order of their left ends; an edge shorter than SIMPLE_SHORT_M is tested against every other edge
    boxes = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        boxes.append((min(a[0], b[0]) - SIMPLE_BOX_M, min(a[1], b[1]) - SIMPLE_BOX_M,
                      max(a[0], b[0]) + SIMPLE_BOX_M, max(a[1], b[1]) + SIMPLE_BOX_M))
    short = [i for i in range(n) if math.hypot(pts[(i + 1) % n][0] - pts[i][0],
                                                pts[(i + 1) % n][1] - pts[i][1]) < SIMPLE_SHORT_M]

    def adjacent(i: int, j: int) -> bool:
        return i == j or (j + 1) % n == i or (i + 1) % n == j

    for i in short:
        for j in range(n):
            if not adjacent(i, j) and meets(min(i, j), max(i, j)):
                return False
    order = sorted(range(n), key=lambda k: boxes[k][0])
    for p_, i in enumerate(order):
        bi = boxes[i]
        for j in order[p_ + 1:]:
            bj = boxes[j]
            if bj[0] > bi[2]:
                break
            if bj[1] > bi[3] or bi[1] > bj[3] or adjacent(i, j):
                continue
            if meets(min(i, j), max(i, j)):
                return False
    return True


CLOSE_JOGS_CACHE_MAX = 512
_CLOSE_JOGS_CACHE: dict = {}


def close_jogs(polygon: Sequence[Sequence[float]], jog_max: float, inward_max: Optional[float] = None
               ) -> tuple[list[tuple[float, float]], int]:
    """``(outline, closed)``: a building outline with its shallow jogs closed (pure; 26 Oct 2026). A jog is an edge
    shorter than ``jog_max`` between two edges of the same direction (a wall pier, a pilaster, a shallow recess): the
    shorter of the two is moved onto the line of the longer, unless that moves it inward by more than ``inward_max``
    (then the inner one moves out onto the outer line). ``closed`` counts the jogs closed. Why: real06's facade has
    piers 0.33 m deep every few metres; the roof's eaves followed each one, so every pier got its own gutter and two
    downpipes (40 pipe boxes). An eaves line runs straight past such jogs: the overhang covers them.
    2 Nov 2026 (real10 run 20261101-233829-full): cached by the outline and the limits (the architect's answers ask for
    every floor's facade lines again after each window they move); a copy is returned."""
    try:
        key = (tuple((float(p[0]), float(p[1])) for p in polygon), float(jog_max),
               None if inward_max is None else float(inward_max))
    except (TypeError, ValueError, IndexError):
        key = None
    hit = _CLOSE_JOGS_CACHE.get(key) if key is not None else None
    if hit is not None:
        return list(hit[0]), hit[1]
    pts, closed = _close_jogs(polygon, jog_max, inward_max)
    if key is not None:
        if len(_CLOSE_JOGS_CACHE) >= CLOSE_JOGS_CACHE_MAX:
            _CLOSE_JOGS_CACHE.pop(next(iter(_CLOSE_JOGS_CACHE)))
        _CLOSE_JOGS_CACHE[key] = (tuple(pts), closed)
    return list(pts), closed


def _close_jogs(polygon: Sequence[Sequence[float]], jog_max: float, inward_max: Optional[float]
                ) -> tuple[list[tuple[float, float]], int]:
    """``close_jogs`` without the cache."""
    pts = clean_polygon(ccw(polygon))
    closed = 0
    guard = 0
    cos_par = math.cos(math.radians(JOG_PARALLEL_DEG))
    while len(pts) >= 5 and guard < 500:
        guard += 1
        n = len(pts)
        best = None
        for i in range(n):
            a, b, c, d = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
            jog = G.distance(b, c)
            if jog >= jog_max or jog < 1e-9:
                continue
            la, lc = G.distance(a, b), G.distance(c, d)
            if la < 1e-9 or lc < 1e-9:
                continue
            ua = ((b[0] - a[0]) / la, (b[1] - a[1]) / la)
            uc = ((d[0] - c[0]) / lc, (d[1] - c[1]) / lc)
            if ua[0] * uc[0] + ua[1] * uc[1] < cos_par:
                continue                                    # not one facade line on both sides of the edge
            if best is None or jog < best[0]:
                best = (jog, i, la, lc)
        if best is None:
            break
        jog, i, la, lc = best
        a, b, c, d = pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        # the edge before (a-b) and after (c-d): which lies outside? ccw: the left normal points inside
        nx, ny = G.unit_normal_left(a, b)
        depth = (c[0] - b[0]) * nx + (c[1] - b[1]) * ny     # > 0: c-d lies further in than a-b
        move_cd = la >= lc
        if inward_max is not None:
            moves_in = depth < 0 if move_cd else depth > 0  # the moved edge goes inward (the other line is inside)
            if moves_in and abs(depth) > inward_max + 1e-9:
                move_cd = depth > 0                          # move the inner one out onto the outer line
        new = list(pts)
        if move_cd:
            new[(i + 1) % n] = _line_project(c, a, b)
            new[(i + 2) % n] = _line_project(d, a, b)
        else:
            new[i - 1] = _line_project(a, c, d)
            new[i] = _line_project(b, c, d)
        new = _drop_collinear(clean_polygon(new, 1e-7), 1e-7)
        if len(new) < 3 or not simple_polygon(new) or G.polygon_signed_area(new) <= 0:
            break
        pts = new
        closed += 1
    return pts, closed


def offset_polygon(polygon: Sequence[Sequence[float]], inset: float) -> list[tuple[float, float]]:
    """The polygon moved ``inset`` metres inwards (negative: outwards): every edge line moved square to
    itself, consecutive lines intersected (collinear neighbours keep the moved corner). For the small
    insets of the scene (1-2 cm) on building outlines; a corner where the moved lines are parallel keeps the
    moved point."""
    pts = ccw(polygon)
    n = len(pts)
    if n < 3:
        return pts
    lines = []
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        nx, ny = G.unit_normal_left(p, q)                 # counter-clockwise: left is inside
        lines.append(((p[0] + nx * inset, p[1] + ny * inset), (q[0] + nx * inset, q[1] + ny * inset)))
    out = []
    for i in range(n):
        (a, b), (c, d) = lines[i - 1], lines[i]
        rx, ry, sx, sy = b[0] - a[0], b[1] - a[1], d[0] - c[0], d[1] - c[1]
        den = rx * sy - ry * sx
        if abs(den) < 1e-12:
            out.append(c)
            continue
        t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den
        out.append((a[0] + t * rx, a[1] + t * ry))
    return out


# --------------------------------------------------------------------------
# Milestone 10: surfaces made of the lowest of several planes (roofs, sloped ceilings, slabs)
# --------------------------------------------------------------------------
# A plane is ``(a, b, c)`` for ``z = a x + b y + c``. The roofs of wenart/blender/roof.py are convex, so their
# surface is the lowest plane at every point, and the region where one plane is the lowest is convex.

PLANE_TOL = 1e-6
MIN_PIECE_AREA = 1e-5


def plane_z(plane: Sequence[float], x: float, y: float) -> float:
    return plane[0] * x + plane[1] * y + plane[2]


def surface_z(planes: Sequence[Sequence[float]], x: float, y: float) -> float:
    """The lowest of ``planes`` at ``(x, y)``."""
    return min(plane_z(p, x, y) for p in planes)


def raised_surface_z(planes: Sequence[Sequence[float]], x: float, y: float, raises=()) -> float:
    """``surface_z`` of ``planes`` at ``(x, y)``, raised inside every ``raises`` region (``[{"polygon", "planes"}]``:
    the lowest of its own planes there, where that is higher). 31 Oct 2026 (user on real04 run 20261030-181158-full:
    "the door the toilet not making sense at all"): a dormer raises the sloped ceiling over a drawn door
    (``dormers.py``; a level's ``ceiling_dormers``), so the door, its leaf, the furniture caps and the checks under the
    roof read the dormer's ceiling there instead of the old slope. Pure."""
    z = surface_z(planes, x, y)
    for r in raises or ():
        poly = r.get("polygon") if isinstance(r, dict) else None
        own = r.get("planes") if isinstance(r, dict) else None
        if poly and own and len(poly) >= 3 and G.point_in_polygon((x, y), poly):
            z = max(z, surface_z(own, x, y))
    return z


def level_ceiling_z(level: dict, x: float, y: float) -> float:
    """The ceiling over ``(x, y)`` of a level under the roof (world z): its ``ceiling_planes`` raised by its
    ``ceiling_dormers`` (``raised_surface_z``); the level's flat ceiling on a level without sloped planes (pure)."""
    planes = level.get("ceiling_planes")
    if not planes:
        return float(level.get("elevation") or 0.0) + float(level.get("ceiling_height") or 2.7)
    return raised_surface_z(planes, x, y, level.get("ceiling_dormers"))


def clip_convex(polygon: Sequence[Sequence[float]], convex: Sequence[Sequence[float]]) -> list[tuple[float, float]]:
    """``polygon`` clipped to the convex polygon ``convex`` (Sutherland-Hodgman, one half-plane per edge of
    ``convex``; pure). A convex ``polygon`` gives the exact intersection; a concave one its outline with the clipped
    stretches joined along ``convex``'s edges (the right vertices and area). [] when nothing is left."""
    out = [(float(p[0]), float(p[1])) for p in polygon]
    win = ccw(convex)
    n = len(win)
    for i in range(n):
        if len(out) < 3:
            return []
        (px, py), (qx, qy) = win[i], win[(i + 1) % n]
        # keep the left of p -> q: (qy - py) x - (qx - px) y + c <= 0
        a, b = qy - py, -(qx - px)
        out = clip_half_plane(out, a, b, -(a * px + b * py))
    return out if len(out) >= 3 else []


def tilt_onto_plane(verts: Sequence[Sequence[float]], pivot: Sequence[float], a: float, b: float) -> list:
    """28 Oct 2026 (user: "More lights from the ceiling needed"; a ceiling light under a sloped ceiling is mounted on
    the slope): ``verts`` turned about ``pivot`` so their up axis (+Z) becomes the normal of the plane ``z = a x + b y
    + c`` (pointing down from it: the fixture hangs under the plane, its top face in it). Pure (Rodrigues' rotation);
    the verts unchanged under a flat plane."""
    n = (-float(a), -float(b), 1.0)
    length = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    n = (n[0] / length, n[1] / length, n[2] / length)
    kx, ky = -n[1], n[0]                            # the axis: z x n (in the plan)
    s = math.hypot(kx, ky)
    if s < 1e-12:
        return [tuple(float(c) for c in v) for v in verts]
    kx, ky = kx / s, ky / s
    cos_t, sin_t = n[2], s
    px, py, pz = (float(c) for c in pivot)
    out = []
    for v in verts:
        x, y, z = float(v[0]) - px, float(v[1]) - py, float(v[2]) - pz
        dot = kx * x + ky * y
        cx, cy, cz = ky * z, -kx * z, kx * y - ky * x       # k x v with k = (kx, ky, 0)
        out.append((px + x * cos_t + cx * sin_t + kx * dot * (1 - cos_t),
                    py + y * cos_t + cy * sin_t + ky * dot * (1 - cos_t),
                    pz + z * cos_t + cz * sin_t))
    return out


def plane_regions(planes: Sequence[Sequence[float]], piece: Sequence[Sequence[float]]) -> list[tuple[int, list]]:
    """``[(plane index, polygon)]``: where in the convex ``piece`` each plane is the lowest one (ties go to the
    lower index)."""
    out = []
    for i, pi in enumerate(planes):
        poly = [(float(p[0]), float(p[1])) for p in piece]
        for j, pj in enumerate(planes):
            if j == i or not poly:
                continue
            # plane_i <= plane_j  <=>  (a_i - a_j) x + (b_i - b_j) y + (c_i - c_j) <= 0
            poly = clip_half_plane(poly, pi[0] - pj[0], pi[1] - pj[1], pi[2] - pj[2] - (1e-9 if j < i else 0.0))
        if len(poly) >= 3 and G.polygon_area(poly) > MIN_PIECE_AREA:
            out.append((i, poly))
    return out


def surface_pieces(outer, holes, planes: Sequence[Sequence[float]]) -> list[tuple[int, list]]:
    """``[(plane index, polygon)]``: the region inside ``outer`` and outside ``holes`` split where each plane
    is the lowest (convex pieces)."""
    out = []
    for piece in convex_pieces(outer, holes):
        out.extend(plane_regions(planes, piece))
    return out


def lift(polygon, plane: Sequence[float], facing_up: bool) -> list[tuple[float, float, float]]:
    """A 2D polygon on a plane, counter-clockwise seen from above (``facing_up``) or reversed."""
    pts = ccw(polygon)
    if not facing_up:
        pts = pts[::-1]
    return [(x, y, plane_z(plane, x, y)) for x, y in pts]


def edge_breaks(p, q, planes: Sequence[Sequence[float]]) -> list[float]:
    """Parameters 0..1 along ``p``-``q`` where the lowest of ``planes`` may change (every pairwise crossing)."""
    ts = {0.0, 1.0}
    zs = [(plane_z(e, *p), plane_z(e, *q)) for e in planes]
    for i in range(len(zs)):
        for j in range(i + 1, len(zs)):
            d0, d1 = zs[i][0] - zs[j][0], zs[i][1] - zs[j][1]
            if (d0 < -PLANE_TOL and d1 > PLANE_TOL) or (d0 > PLANE_TOL and d1 < -PLANE_TOL):
                ts.add(d0 / (d0 - d1))
    return sorted(ts)


def segment_side_faces(p, q, top: Sequence[Sequence[float]], bottom: Sequence[Sequence[float]]
                       ) -> list[list[tuple[float, float, float]]]:
    """Vertical quads between the ``bottom`` and ``top`` surfaces along one boundary edge ``p``-``q`` (the
    solid on its left: the quads face right), split where the lowest plane changes."""
    faces = []
    ts = sorted(set(edge_breaks(p, q, top)) | set(edge_breaks(p, q, bottom)))
    for t0, t1 in zip(ts, ts[1:]):
        if t1 - t0 < 1e-9:
            continue
        a = (p[0] + (q[0] - p[0]) * t0, p[1] + (q[1] - p[1]) * t0)
        b = (p[0] + (q[0] - p[0]) * t1, p[1] + (q[1] - p[1]) * t1)
        faces.append([(a[0], a[1], surface_z(bottom, *a)), (b[0], b[1], surface_z(bottom, *b)),
                      (b[0], b[1], surface_z(top, *b)), (a[0], a[1], surface_z(top, *a))])
    return faces


def side_faces(loop, top: Sequence[Sequence[float]], bottom: Sequence[Sequence[float]]
               ) -> list[list[tuple[float, float, float]]]:
    """Vertical quads closing a solid between the ``bottom`` and ``top`` surfaces along a boundary loop
    (counter-clockwise for the outer boundary, clockwise for a hole: the quads face away from the solid)."""
    faces = []
    n = len(loop)
    for i in range(n):
        faces += segment_side_faces(loop[i], loop[(i + 1) % n], top, bottom)
    return faces


def region_boundary(outer, holes, nudge: float = 1e-4) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """The boundary edges of the region inside ``outer`` and outside every hole (holes may reach over the outer
    edge, as roof terraces cut to the eaves), each with the region on its left: the outer loop's edges and the
    holes' edges cut where they cross, a piece kept when the point ``nudge`` to its left lies in the region."""
    outer = ccw(outer)
    loops = [outer] + [ccw(h)[::-1] for h in holes if len(h) >= 3]
    edges = []
    for loop in loops:
        n = len(loop)
        edges += [(loop[i], loop[(i + 1) % n]) for i in range(n)]

    def inside(pt) -> bool:
        if not G.point_in_polygon(pt, outer):
            return False
        return not any(G.point_in_polygon(pt, h) for h in holes if len(h) >= 3)

    out = []
    for p, q in edges:
        ts = {0.0, 1.0}
        for e, f in edges:
            t = _segment_param(p, q, e, f)
            if t is not None:
                ts.add(t)
            for v in (e, f):                               # a vertex of another edge on this one
                length2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2
                if length2 < 1e-18:
                    continue
                t = ((v[0] - p[0]) * (q[0] - p[0]) + (v[1] - p[1]) * (q[1] - p[1])) / length2
                if 1e-9 < t < 1 - 1e-9 and G.point_segment_distance(v, p, q) < 1e-7:
                    ts.add(t)
        ts = sorted(ts)
        nx, ny = G.unit_normal_left(p, q)
        for t0, t1 in zip(ts, ts[1:]):
            if t1 - t0 < 1e-9:
                continue
            a = (p[0] + (q[0] - p[0]) * t0, p[1] + (q[1] - p[1]) * t0)
            b = (p[0] + (q[0] - p[0]) * t1, p[1] + (q[1] - p[1]) * t1)
            m = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
            if inside((m[0] + nx * nudge, m[1] + ny * nudge)) and not inside((m[0] - nx * nudge, m[1] - ny * nudge)):
                out.append((a, b))
    return out


def _segment_param(p, q, e, f) -> float | None:
    """Parameter along ``p``-``q`` where it properly crosses ``e``-``f`` (None when parallel or not)."""
    rx, ry = q[0] - p[0], q[1] - p[1]
    sx, sy = f[0] - e[0], f[1] - e[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-15:
        return None
    t = ((e[0] - p[0]) * sy - (e[1] - p[1]) * sx) / den
    u = ((e[0] - p[0]) * ry - (e[1] - p[1]) * rx) / den
    if 1e-9 < t < 1 - 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return t
    return None


def mesh_from_faces(face_lists: Iterable[tuple[list, int]]) -> tuple[list, list, list[int]]:
    """``(verts, faces, slots)`` from ``[(face points, slot)]``, vertices shared by position (0.1 mm)."""
    verts: list[Vec3] = []
    index: dict[tuple, int] = {}
    faces, slots = [], []
    for pts, slot in face_lists:
        f = []
        for p in pts:
            key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
            if key not in index:
                index[key] = len(verts)
                verts.append((float(p[0]), float(p[1]), float(p[2])))
            if not f or f[-1] != index[key]:
                f.append(index[key])
        if len(f) > 1 and f[0] == f[-1]:
            f.pop()
        if len(set(f)) >= 3:
            faces.append(f)
            slots.append(slot)
    return verts, faces, slots


def sloped_faces(polygon, holes, planes: Sequence[Sequence[float]], facing_up: bool = False) -> tuple[list, list]:
    """``(verts, faces)`` of a region (``polygon`` minus ``holes``) on the lowest of ``planes`` (a ceiling
    under a roof: facing down)."""
    verts, faces, _ = mesh_from_faces((lift(poly, planes[i], facing_up), 0)
                                      for i, poly in surface_pieces(polygon, holes, planes))
    return verts, faces


def clip_solid_below(verts: Sequence[Sequence[float]], faces: Sequence[Sequence[int]],
                     planes: Sequence[Sequence[float]]) -> tuple[list, list]:
    """The part of a convex solid below every plane (``z <= a x + b y + c``), closed by a cap face per
    cutting plane (the wall boxes under a roof: knee walls, gable ends). Faces stay wound outwards."""
    polys = [[tuple(float(c) for c in verts[i]) for i in f] for f in faces]
    for plane in planes:
        a, b, c = plane

        def d(p, a=a, b=b, c=c):
            return p[2] - (a * p[0] + b * p[1] + c)

        if not any(d(p) > PLANE_TOL for poly in polys for p in poly):
            continue                       # the plane is above the whole solid
        new_polys, cut_pts = [], []
        for poly in polys:
            out = []
            n = len(poly)
            for i in range(n):
                p, q = poly[i], poly[(i + 1) % n]
                dp, dq = d(p), d(q)
                if dp <= PLANE_TOL:
                    out.append(p)
                if (dp < -PLANE_TOL and dq > PLANE_TOL) or (dp > PLANE_TOL and dq < -PLANE_TOL):
                    t = dp / (dp - dq)
                    x = tuple(p[k] + t * (q[k] - p[k]) for k in range(3))
                    out.append(x)
                    cut_pts.append(x)
                elif abs(dp) <= PLANE_TOL:
                    cut_pts.append(p)
            if len(out) >= 3:
                new_polys.append(out)
        cap = _cap_polygon(cut_pts, plane)
        polys = new_polys + ([cap] if cap else [])
    verts_out, faces_out, _ = mesh_from_faces((poly, 0) for poly in polys)
    return verts_out, faces_out


def _cap_polygon(points, plane: Sequence[float]) -> list:
    """The convex cap of a cut: the cut points counter-clockwise seen from above (normal up)."""
    uniq: list[tuple] = []
    for p in points:
        if not any(math.dist(p, q) < 1e-7 for q in uniq):
            uniq.append(p)
    if len(uniq) < 3:
        return []
    hull2 = convex_hull([(p[0], p[1]) for p in uniq])
    if len(hull2) < 3:
        return []
    return [(x, y, plane_z(plane, x, y)) for x, y in hull2]


def rectangle_corners(rect: dict, grow: float = 0.0) -> list[tuple[float, float]]:
    """The counter-clockwise corners of an ``oriented_rectangle`` grown by ``grow`` on every side."""
    (cx, cy), (ux, uy), (vx, vy) = rect["center"], rect["u"], rect["v"]
    a, b = rect["half"][0] + grow, rect["half"][1] + grow
    return [(cx - ux * a - vx * b, cy - uy * a - vy * b), (cx + ux * a - vx * b, cy + uy * a - vy * b),
            (cx + ux * a + vx * b, cy + uy * a + vy * b), (cx - ux * a + vx * b, cy - uy * a + vy * b)]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a: Sequence[float], b: Sequence[float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normalise(v: Vec3) -> Vec3:
    length = math.sqrt(_dot(v, v))
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (v[0] / length, v[1] / length, v[2] / length)
