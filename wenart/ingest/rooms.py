"""Rooms from walls: shapely union of the wall rectangles -> interior faces.

Each interior ring of the union is a room polygon. A room label (TEXT inside
the face) names it; the label's area suffix becomes ``area_label``. Faces
without a label, with several labels, or labels outside every face are
reported, never fixed silently. The exterior ring tells which walls are
exterior and whether the outer walls close; if they do not, the pipeline
stops the project with ``needs_review``.

Closure check: the union must be one polygon with at least one hole, and no
wall may end in the open. A wall end (the short side of its rectangle) that
lies on the exterior ring but is touched by no other wall is a loose end:
when an outer wall segment is missing, the neighbouring walls end exactly
there, while the remaining enclosed rooms still show up as holes (so the
ring count alone would say "closed"). Free-standing partitions inside a room
end on an interior ring, not the exterior one, and are not loose ends.

Coordinates are snapped to 1 mm and the union is closed by a 2 mm
morphological pass so that sub-millimetre gaps between touching rectangles
(PDF coordinate rounding) do not merge two rooms.

Generic core pages (docs/milestone7.md §2.7) pass more: ``union`` is the
ready wall union with every opening and virtual separator bridged (the
loose-end test is not needed then: gaps are bridged by their openings),
``separators`` adds separator lines to the plain wall union otherwise (pass
them with a ready ``union`` too: the faces are snapped onto them), and
labels that carry a ``block`` (``generic.labels.LabelBlock``) are named,
typed and size-checked from it: Turkish or plain casing by the page
language, the room type from the name and the face (``hall`` alone becomes
``living`` in a large, compact face), the printed size against the face's
clear size (``label_size``, §2.7.3), area labels in m² or sq ft. A face
named only by exterior labels (Parking, Garden) is no room (``site`` holds
it); an unlabelled face gets ``unlabelled_label`` (``Oda`` / ``Room``),
``label_raw`` None, a type from ``face_type`` (``hall`` or ``unknown``) and
is always ``unverified``. A face holding several room names keeps the
first, is ``unverified`` and is listed in ``multi_labels`` (the pipeline
makes it a conflict). A generic label outside the building outline is a
warning (``topology.split_plot`` reports it), not a sign of open walls.

Virtual separators split a face as a strip 4 mm wide (``topology.
separator_polygon``); the face vertices on the strip's edges are moved back
onto the separator line, so the two rooms share the line exactly and their
floors and ceilings meet there (docs/milestone7.md §6.4; review2
dwgblender-1: the strip left a 4 mm slit through floor and ceiling).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from shapely.geometry import LineString, Point as ShapelyPoint, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from wenart import building as B
from wenart import geometry as G
from wenart.ingest.model import TextItem, WallItem

SNAP_M = 0.001          # wall corner snapping (metres)
CLOSE_M = 0.002         # gap closing radius (metres)
TOUCH_M = 0.001         # "touches" tolerance for wall <-> ring tests
END_TOUCH_M = 2 * CLOSE_M  # a wall end this close to another wall is supported, not loose

UNLABELLED_LABEL = "Oda"   # Turkish "room", used for faces with no label text


@dataclass
class RoomResult:
    rooms: list[dict] = field(default_factory=list)       # schema-shaped room dicts
    room_walls: dict = field(default_factory=dict)        # room id -> wall indices touching it
    closed: bool = True
    exterior_walls: list[int] = field(default_factory=list)
    unplaced_labels: list[TextItem] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    # Generic core pages: faces naming two rooms (room id, kept label, other labels) and failed size checks
    # (room id, label_size dict).
    multi_labels: list[tuple[str, str, list[str]]] = field(default_factory=list)
    label_size_conflicts: list[tuple[str, dict]] = field(default_factory=list)
    # 6 Nov 2026 (reader target 5): small labels that named only their own sub-space of a larger face
    sub_space_labels: list[dict] = field(default_factory=list)
    # G1 review (1 Dec 2026, R1): the parts of a multi-part wall union not built (no wing of the main part)
    unbuilt_parts: list[dict] = field(default_factory=list)


def wall_polygons(walls: list[WallItem]) -> list[Polygon]:
    polys = []
    for wall in walls:
        corners = [G.snap_point(c, 3) for c in G.centerline_to_rectangle(wall.start, wall.end, wall.thickness)]
        polys.append(Polygon(corners))
    return polys


def wall_union(walls: list[WallItem]):
    """Union of all wall rectangles, with tiny gaps closed."""
    union = unary_union(wall_polygons(walls))
    if union.is_empty:
        return union
    return union.buffer(CLOSE_M, join_style="mitre").buffer(-CLOSE_M, join_style="mitre")


def _wall_end_edges(wall: WallItem) -> list[LineString]:
    """The two short sides of the wall rectangle (at ``start`` and at ``end``)."""
    c = [G.snap_point(p, 3) for p in G.centerline_to_rectangle(wall.start, wall.end, wall.thickness)]
    return [LineString([c[3], c[0]]), LineString([c[1], c[2]])]


def loose_wall_ends(walls: list[WallItem], polys: list[Polygon], exterior) -> list[tuple[int, str]]:
    """``(wall index, "start" | "end")`` for every wall end that lies on the
    exterior ring and touches no other wall: the outer loop is open there."""
    loose = []
    for i, wall in enumerate(walls):
        for which, edge in zip(("start", "end"), _wall_end_edges(wall)):
            if edge.length < 1e-9 or edge.distance(exterior) >= TOUCH_M:
                continue
            supported = any(j != i and poly.distance(edge) <= END_TOUCH_M for j, poly in enumerate(polys))
            if not supported:
                loose.append((i, which))
    return loose


def drop_inner_pieces(union):
    """The wall union without free-standing pieces that lie inside another part's filled outline (real03, 10 Oct
    2026: a 0.75 m stub inside a flat made the level "not closed"); one part left -> that Polygon."""
    if union.is_empty or union.geom_type != "MultiPolygon":
        return union
    parts = list(union.geoms)
    filled = [Polygon(p.exterior) for p in parts]
    keep = [p for k, p in enumerate(parts)
            if not any(j != k and filled[j].contains(p.representative_point()) for j in range(len(parts)))]
    return keep[0] if len(keep) == 1 else unary_union(keep)


def union_parts(union) -> list[Polygon]:
    """The polygons of a wall union, largest filled outline first (one polygon: itself)."""
    if union is None or union.is_empty:
        return []
    parts = [g for g in getattr(union, "geoms", [union]) if g.geom_type == "Polygon" and not g.is_empty]
    return sorted(parts, key=lambda p: -Polygon(p.exterior).area)


# G1 review (1 Dec 2026, R1: the other parts of a wall union were built into the level whatever they were: real16's
# four repeated block ground floors on one 116 m level, synthetic-14's second floor plan, an area table's cells, a title
# block's legend cell): another part's rooms are built only when it is a plausible wing of the main part
WING_GAP_MIN_M = 1.0             # a wing lies within this of the main part ...
WING_GAP_SHARE = 0.3             # ... or within this share of the main part's shorter side
REPEAT_TOL = 0.15                # a part whose outline sides and area are within 15 % of the main part's repeats it
FRAME_WALL_M = 0.06              # a part drawn only with lines this thin is a frame, a table or a title block
TABLE_CELL_M = 1.0               # a part whose every face is narrower than this is a grid of cells (a table)
TABLE_WORDS = ("TABLO", "TABLOSU", "TABLE", "CETVEL", "CETVELI", "ANTET", "PAFTA", "PROJE", "PROJESI", "LEJANT",
               "LEGEND")


def _sides(poly) -> tuple[float, float]:
    """(shorter, longer) side of a polygon's minimum rotated rectangle."""
    rect = poly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return 0.0, 0.0
    c = list(rect.exterior.coords)[:4]
    a, b = LineString([c[0], c[1]]).length, LineString([c[1], c[2]]).length
    return (min(a, b), max(a, b))


def _title_word(text: str) -> Optional[str]:
    """The floor, plan or table word a label carries (a part titled by it is another drawing), or None."""
    from wenart.sheets import titles as TT
    if not text:
        return None
    level = TT.level_of(text)
    if level is not None:
        return level.word
    cls = TT.class_of(text)
    if cls is not None:
        return cls[1][0] if cls[1] else cls[0]
    words = set(TT.fold(text).replace(".", " ").split())
    hit = [w for w in TABLE_WORDS if w in words]
    return hit[0] if hit else None


def _fold_label(text: str) -> str:
    return " ".join(B.fold_ascii(text or "").upper().split())


def union_parts_wings(parts: list[Polygon], labels, label_points, label_fallback_points, walls, polys,
                      result: "RoomResult", level_id: str) -> tuple[list, list[Polygon]]:
    """``(rings, built parts)``: the interior rings that become faces and the parts they belong to. Every ring of the
    main part (the largest filled outline); another part's rings only when it holds a room label and is a plausible
    wing (G1 review): it carries no floor, plan or table title of its own (``_title_word``), is no frame of thin lines
    (every wall <= ``FRAME_WALL_M``) and no grid of cells (every face narrower than ``TABLE_CELL_M``), does not repeat
    the main part (outline sides and area within ``REPEAT_TOL``, or the same room names) and lies within
    ``max(WING_GAP_MIN_M, WING_GAP_SHARE x the main part's shorter side)`` of it. A part that is not built is a warning
    and an entry of ``result.unbuilt_parts`` with a question for the architect (another building, a variant, another
    floor, a table); its walls are not marked exterior. A labelled part that is a wing is built (round G1, R1)."""
    if not parts:
        return [], []
    main = parts[0]
    rings = list(main.interiors)
    built = [main]
    if len(parts) == 1:
        return rings, built
    anchors = list(label_points or [])
    fallbacks = list(label_fallback_points or [None] * len(anchors))

    def labels_in(area_test) -> list[int]:
        out = []
        for k, q in enumerate(anchors):
            f = fallbacks[k] if k < len(fallbacks) else None
            if any(p is not None and area_test(ShapelyPoint(p)) for p in (q, f)):
                out.append(k)                           # each label once (anchor or fallback)
        return out

    def names(idx) -> list[str]:
        return sorted(_fold_label(labels[k].text) for k in idx if k < len(labels))

    main_rings = [Polygon(r) for r in main.interiors]
    main_names = names(labels_in(lambda pt: any(r.contains(pt) for r in main_rings)))
    m_short, m_long = _sides(Polygon(main.exterior))
    m_area = Polygon(main.exterior).area
    reach = max(WING_GAP_MIN_M, WING_GAP_SHARE * m_short)
    for k, part in enumerate(parts[1:], start=2):
        own = list(part.interiors)
        if not own:
            continue
        own_polys = [Polygon(r) for r in own]
        named_idx = labels_in(lambda pt: any(r.contains(pt) for r in own_polys))
        x0, y0, x1, y1 = part.bounds
        where = f"part {k} of {len(parts)} at ({(x0 + x1) / 2:.2f}, {(y0 + y1) / 2:.2f}) m"
        if not named_idx:
            result.warnings.append(f"{level_id}: {where} encloses {len(own)} face(s) with no room label: no room built "
                                   f"there (rule R1, round G1)")
            continue
        filled = Polygon(part.exterior)
        in_part = labels_in(lambda pt: filled.contains(pt))
        why = None
        gap = part.distance(main)
        p_short, p_long = _sides(filled)
        titles = [w for w in (_title_word(labels[i].text) for i in in_part if i < len(labels)) if w]
        part_names = names(named_idx)
        member = [i for i, poly in enumerate(polys) if poly.intersects(part)]
        if titles:
            why = f"it carries its own title ('{titles[0]}'): another floor or drawing"
        elif member and all(walls[i].thickness <= FRAME_WALL_M for i in member):
            why = f"it is drawn only with lines of {FRAME_WALL_M * 100:.0f} cm or less: a frame, a table or a title block"
        elif all(_sides(r)[0] < TABLE_CELL_M for r in own_polys):
            why = f"every face is narrower than {TABLE_CELL_M:.1f} m: a grid of cells (a table)"
        elif (m_area > 0 and abs(filled.area / m_area - 1.0) <= REPEAT_TOL and m_short > 0
              and abs(p_short / m_short - 1.0) <= REPEAT_TOL and abs(p_long / m_long - 1.0) <= REPEAT_TOL):
            why = (f"it repeats the main part's outline ({p_short:.1f} x {p_long:.1f} m against {m_short:.1f} x "
                   f"{m_long:.1f} m): another building, a variant or another floor")
        elif len(part_names) >= 2 and part_names == main_names:
            why = "it repeats the main part's rooms: another building, a variant or another floor"
        elif gap > reach:
            why = (f"it lies {gap:.1f} m from the main part (a wing lies within {reach:.1f} m): another building or "
                   f"drawing")
        if why is None:
            rings.extend(own)
            built.append(part)
            result.warnings.append(f"{level_id}: the wall union has {len(parts)} separate parts: the {len(own)} "
                                   f"enclosed face(s) of {where} (room labels in them: {len(named_idx)}, "
                                   f"{gap:.2f} m from the main part) are built as rooms: a wing (rule R1, round G1)")
            continue
        result.warnings.append(f"{level_id}: {where} with {len(named_idx)} room label(s) is not built on this level: "
                               f"{why} (rule R1, G1 review)")
        result.unbuilt_parts.append({
            "level_id": level_id, "part": k, "parts": len(parts),
            "center": [round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3)], "size": [round(p_short, 2), round(p_long, 2)],
            "labels": part_names[:20], "why": why,
            "question": (f"The drawing of {level_id} holds another wall part, {where} ({len(named_idx)} room labels: "
                         f"{', '.join(part_names[:6])}), that was not built: {why}. Is it part of this floor, another "
                         f"floor, another building or a variant?")})
    return rings, built


def closure_problem(walls: list[WallItem], union=None) -> Optional[str]:
    """Why the outer walls do not form one closed loop, or None when they do."""
    if not walls:
        return "no walls"
    union = drop_inner_pieces(wall_union(walls) if union is None else union)
    if union.geom_type != "Polygon":
        parts = getattr(union, "geoms", [])
        return f"outer walls do not form one closed loop ({union.geom_type}, {len(parts)} parts)"
    if len(union.interiors) == 0:
        return "walls form no enclosed room"
    loose = loose_wall_ends(walls, wall_polygons(walls), union.exterior)
    if loose:
        where = ", ".join(f"{walls[i].entity} ({which} at {G.snap_point(getattr(walls[i], which), 3)})" for i, which in loose)
        return f"outer walls do not form a closed loop: wall ends open to the outside at {where}"
    return None


def outer_walls_closed(walls: list[WallItem]) -> bool:
    return closure_problem(walls) is None


def ring_to_polygon(ring) -> list[tuple[float, float]]:
    """Ring -> CCW vertex list without the closing point, collinear points
    removed, starting at the minimum (x, y) vertex (same convention as the truth)."""
    poly = orient(Polygon(ring), sign=1.0)
    coords = [G.snap_point(c, 4) for c in poly.exterior.coords[:-1]]
    cleaned: list[tuple[float, float]] = []
    n = len(coords)
    for i in range(n):
        prev, cur, nxt = coords[i - 1], coords[i], coords[(i + 1) % n]
        cross = (cur[0] - prev[0]) * (nxt[1] - cur[1]) - (cur[1] - prev[1]) * (nxt[0] - cur[0])
        if abs(cross) > 1e-9:
            cleaned.append(cur)
    if not cleaned:
        return coords
    start = cleaned.index(min(cleaned))
    return cleaned[start:] + cleaned[:start]


def _separator_lines(separators) -> list:
    lines = []
    for sep in separators or ():
        line = sep.line if hasattr(sep, "line") else sep
        if line:
            lines.append((tuple(line[0]), tuple(line[1])))
    return lines


def snap_to_separators(face: list[tuple[float, float]], lines: list) -> list[tuple[float, float]]:
    """``face`` (a ``ring_to_polygon`` vertex list) with every vertex that lies on the edge of a separator strip -
    within the strip half-width (2 mm) plus 0.5 mm of a separator line, along it or up to 2.5 mm past its ends -
    projected onto that line; the result is cleaned like ``ring_to_polygon``. Faces that do not touch a separator
    come back unchanged."""
    reach = CLOSE_M + 0.0005
    out = []
    moved = False
    for p in face:
        q = p
        for a, b in lines:
            length = G.distance(a, b)
            if length <= 0:
                continue
            ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
            t = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
            d = abs(-(p[0] - a[0]) * uy + (p[1] - a[1]) * ux)
            if d <= reach and -reach <= t <= length + reach:
                q = G.snap_point((a[0] + ux * t, a[1] + uy * t), 4)
                break
        moved = moved or q != p
        out.append(q)
    if not moved:
        return face
    snapped = Polygon(out)
    if not snapped.is_valid or snapped.area <= 0:
        return face
    return ring_to_polygon(snapped.exterior)


def _separator_strips(separators) -> list[Polygon]:
    from wenart.ingest.generic.topology import separator_polygon
    strips = []
    for sep in separators or ():
        line = sep.line if hasattr(sep, "line") else sep
        if line:
            strips.append(separator_polygon(line))
    return strips


def _face_size(face: Polygon) -> tuple[float, float]:
    """(area, aspect = long / short side of the minimum-area rectangle)."""
    from wenart.ingest.generic.labels import clear_size
    a, b, _ = clear_size(face)
    short = min(a, b)
    return face.area, (max(a, b) / short if short > 0 else float("inf"))



CAVITY_WIDTH_M = 0.24     # real10: an unlabelled face no 24 cm strip fits into is no room (a wall cavity)


def _sub_space(labels: list, indices: list, shp: Polygon, stairs) -> Optional[dict]:
    """6 Nov 2026 (reader target 5): a label of a small type (a lift, a shaft, a WC, a closet: ``labels.SUB_SPACE_TYPES``)
    in a face at least ``labels.SUB_SPACE_FACTOR`` times that type's largest area (``labels.AREA_RANGES``) that also
    holds a stair or the label of another kind of room names only its own sub-space (its walls are not read).
    12 Nov 2026 (round-2 review, CODE-A3): every such small label of the face counts, whatever the reading order (two
    lifts, a lift and a WC), each its own sub-space; the face is named by its first label of another kind.
    ``{"subs": [{"small", "max_m2", "label", "index"}], "keep", "stair"}`` with ``keep`` the label indices that name the
    face ([] when it stays unnamed); None when the rule does not apply."""
    from wenart.ingest.generic import labels as LB

    if not indices or any(getattr(labels[k], "block", None) is None for k in indices[:1]):
        return None
    face_area, aspect = _face_size(shp)

    def kind(k: int) -> Optional[str]:
        blk = getattr(labels[k], "block", None)
        name = blk.name if blk is not None else labels[k].text
        return LB.sub_space_type(name, LB.room_type_for(name, face_area, aspect)[0])

    kinds = {k: kind(k) for k in indices}
    subs = [k for k in indices if kinds[k] is not None and face_area >= LB.SUB_SPACE_FACTOR * LB.AREA_RANGES[kinds[k]][1]]
    if not subs:
        return None
    others = [k for k in indices if kinds[k] is None]
    stair = any(shp.contains(ShapelyPoint(s.center if hasattr(s, "center") else s["center"])) for s in stairs or ())
    if not others and not stair and len({kinds[k] for k in subs}) < 2:
        return None
    keep = [others[0]] + [k for k in others[1:]] if others else []
    keep += [k for k in indices if kinds[k] is not None and k not in subs]   # small labels the face may still be
    out = []
    for k in subs:
        blk = getattr(labels[k], "block", None)
        out.append({"small": kinds[k], "max_m2": LB.AREA_RANGES[kinds[k]][1],
                    "label": blk.name if blk is not None else labels[k].text, "index": k})
    return {"subs": out, "keep": keep, "stair": stair}


def _area_min(kind: str) -> float:
    """The smallest area of a small type (``labels.AREA_RANGES``)."""
    from wenart.ingest.generic import labels as LB

    return float(LB.AREA_RANGES[kind][0])


def derive_rooms(level_id: str, walls: list[WallItem], labels: list[TextItem], label_points: list[tuple[float, float]],
                 label_fallback_points: Optional[list[tuple[float, float]]] = None,
                 file_rel: str = "", ids: Optional[B.IdCounter] = None, union=None, separators=(),
                 unlabelled_label: str = UNLABELLED_LABEL, face_type=None, stairs=()) -> RoomResult:
    """Rooms of one level.

    ``label_points[i]`` is the anchor of ``labels[i]`` in building metres (the
    text insert point); ``label_fallback_points[i]`` (e.g. the box centre) is
    tried when the anchor is in no face. Returns schema-shaped room dicts
    (without ``has_documented_furniture`` decided: it starts ``False``).

    Generic core pages: ``union`` (the bridged wall union), ``separators``,
    ``unlabelled_label``, ``face_type(polygon) -> (room_type, reason[, label])`` (Milestone 11: a label for the
    unlabelled face, e.g. "Merdiven" for a stair core) and
    labels with a ``block`` (see the module docstring).

    6 Nov 2026 (Milestone 14 reader target 5): ``stairs`` (pieces with a ``center`` in building metres) let a small
    room's label give up a much larger face (``_sub_space``).
    """
    result = RoomResult()
    ids = ids or B.IdCounter()
    if not walls:
        result.closed = False
        result.warnings.append(f"{level_id}: no walls")
        return result
    if union is not None:
        union = drop_inner_pieces(union)
    if union is None:
        union = wall_union(walls)
        strips = _separator_strips(separators)
        if strips:
            union = unary_union([union] + strips).buffer(CLOSE_M, join_style="mitre").buffer(-CLOSE_M,
                                                                                            join_style="mitre")
        union = drop_inner_pieces(union)
        problem = closure_problem(walls, union)
    elif union.geom_type != "Polygon":
        parts = len(getattr(union, "geoms", []))
        problem = f"outer walls do not form one closed loop ({union.geom_type}, {parts} parts)"
    elif len(union.interiors) == 0:
        problem = "walls form no enclosed room"
    else:
        problem = None
    union = drop_inner_pieces(union)
    # Round G1 (R1, 30 Nov 2026; the bench: two blocks on one sheet, a detached wing, built no room at all): a wall union
    # of several parts builds the rooms of every part, never none; the level stays "not closed" (the warning above)
    parts = union_parts(union)
    if problem is not None:
        result.closed = False
        result.warnings.append(f"{level_id}: {problem}")
        if not any(len(p.interiors) for p in parts):
            return result
        # Loose ends: the rooms that are still enclosed are derived below so
        # the review report can show them; the level stays "not closed".

    polys = wall_polygons(walls)
    rings, built = union_parts_wings(parts, labels, label_points, label_fallback_points, walls, polys, result, level_id)
    exteriors = [p.exterior for p in built]          # G1 review: only the parts built (never an unbuilt part's walls)
    for i, poly in enumerate(polys):
        if any(poly.distance(ext) < TOUCH_M for ext in exteriors):
            walls[i].exterior = True
            result.exterior_walls.append(i)

    faces = []
    for ring in rings:
        face = ring_to_polygon(ring)
        if Polygon(face).is_valid:
            faces.append(face)
            continue
        # 4 Nov 2026 (real17 L3's shower): two spaces whose corners touch at one point make one self-touching ring
        # (after rounding to 0.1 mm); each is its own face
        fixed = Polygon(face).buffer(0)
        faces.extend(ring_to_polygon(g.exterior) for g in getattr(fixed, "geoms", [fixed])
                     if g.geom_type == "Polygon" and g.area > 1e-4)
    lines = _separator_lines(separators)
    if lines:
        faces = [snap_to_separators(face, lines) for face in faces]
    fallbacks = label_fallback_points or [None] * len(labels)
    # real10 (1 Nov 2026): a face no ``CAVITY_WIDTH_M`` strip fits into and that holds no label is a cavity between two
    # walls (the 3-4 cm slits between a masonry wall and the plaster wall drawn beside it), never a room.
    pts = [ShapelyPoint(q) for q in list(label_points) + [f for f in fallbacks if f is not None] if q is not None]
    faces = [f for f in faces if not (Polygon(f).buffer(-CAVITY_WIDTH_M / 2.0, join_style=2).is_empty
                                      and not any(Polygon(f).contains(q) for q in pts))]
    faces.sort(key=lambda poly: (poly[0][1], poly[0][0]))
    outline = unary_union([Polygon(ext) for ext in exteriors])

    def face_index_of(point) -> Optional[int]:
        if point is None:
            return None
        for j, face in enumerate(faces):
            if Polygon(face).contains(ShapelyPoint(point)):
                return j
        return None

    label_faces: dict[int, list[int]] = {}
    for i, label in enumerate(labels):
        j = face_index_of(label_points[i])
        if j is None:
            j = face_index_of(fallbacks[i])
        if j is None:
            block = getattr(label, "block", None)
            if block is not None and (block.exterior or not outline.contains(ShapelyPoint(label_points[i]))):
                continue              # a site label, or a room name outside the building: split_plot reports it
            result.unplaced_labels.append(label)
            result.warnings.append(f"{level_id}: label '{label.text}' ({label.entity}) is outside every room")
            continue
        label_faces.setdefault(j, []).append(i)

    for j, face in enumerate(faces):
        shp = Polygon(face)
        area = round(shp.area, 3)
        indices = label_faces.get(j, [])
        generic = [k for k in indices if getattr(labels[k], "block", None) is not None]
        if generic:
            indoor = [k for k in generic if not labels[k].block.exterior]
            if not indoor:
                continue              # named only by exterior labels: a site area, not a room (§2.5)
            indices = indoor + [k for k in indices if k not in generic]
        if len(indices) > 1 and getattr(labels[indices[0]], "block", None) is not None:
            # Several names in one face (an entrance hall open to the living room, real03): the name of the
            # largest printed net area names the face; without printed areas the first one stays.
            def printed(k: int) -> float:
                blk = getattr(labels[k], "block", None)
                return blk.area_m2 if blk is not None and blk.area_m2 is not None else -1.0
            best = max(indices, key=printed)
            if printed(best) > 0:
                indices = [best] + [k for k in indices if k != best]
            else:
                # real10 (1 Nov 2026): no printed areas: an entrance hall open to the living room (ANTRE and SALON
                # in one face) is the living room
                from wenart.ingest.generic.labels import room_type_for as _rtf
                kinds = {k: _rtf(labels[k].block.name)[0] if getattr(labels[k], "block", None) else None
                         for k in indices}
                living = [k for k in indices if kinds[k] == "living"]
                if living and all(kinds[k] in ("living", "hall") for k in indices):
                    indices = [living[0]] + [k for k in indices if k != living[0]]
        sub = _sub_space(labels, indices, shp, stairs)
        pendings = []
        if sub is not None:
            # 6 Nov 2026 (reader target 5): a small room's label names only its own sub-space of a much larger face
            other = (f"the label '{labels[sub['keep'][0]].text}' names the face" if sub["keep"] else
                     "the face is left unnamed")
            other += " (the small room is kept as a sub-space to read: twins, else RC14)"
            for sp in sub["subs"]:
                k0 = sp["index"]
                anchor = label_points[k0] if k0 < len(label_points) and label_points[k0] is not None else None
                # 12 Nov 2026 (review, real11 A2 / A-L1): the small label is kept on the face as a sub-space still to
                # read (``sub_spaces``: its text, type and anchor); a later split gives it its own part (``twins``),
                # else RC14 names it (the small room is not built)
                pending = {"label": sp["label"], "type": sp["small"], "max_m2": sp["max_m2"],
                           "min_m2": _area_min(sp["small"]),
                           "anchor": [round(float(anchor[0]), 4), round(float(anchor[1]), 4)] if anchor else None,
                           "entity": labels[k0].entity, "face_m2": area}
                pendings.append(pending)
                result.sub_space_labels.append({"label": sp["label"], "type": sp["small"], "face_m2": area,
                                                "max_m2": sp["max_m2"], "stair": sub["stair"],
                                                "anchor": pending["anchor"],
                                                "kept": labels[sub["keep"][0]].text if sub["keep"] else None})
                result.warnings.append(f"{level_id}: '{sp['label']}' names a {sp['small']} (at most "
                                       f"{sp['max_m2']:g} m²) inside a {area:.1f} m² face that also holds "
                                       + ("the stair" if sub["stair"] else "another room's label")
                                       + f": it names only its own sub-space (walls not read); {other}")
            indices = sub["keep"]
        status = "verified"
        evidence = []
        label_size = None
        size_conflict = None
        role_label = False
        if not indices:
            label, area_label, label_raw = unlabelled_label, None, None
            room_type = "unknown"
            if face_type is not None:
                typed = face_type(shp)
                room_type, reason = typed[0], typed[1]
                if room_type == "void":
                    # 24 Nov 2026: a duct or shaft in the walls (``topology.unlabelled_face_type``), never a room
                    result.warnings.append(f"{level_id}: face at {face[0]} ({area:.2f} m²) is no room: {reason}")
                    continue
                if len(typed) > 2 and typed[2]:
                    # Milestone 11 (M8): a face the stair fills is named for it ("Merdiven"), not "Oda".
                    label = typed[2]
                    # 5a3 (B8): a name read from a word drawn inside the face ('named:' faces, topology.named_face_label)
                    # is a text of the plan; only a name given by the face's role is a role name
                    role_label = not str(reason or "").startswith("named:")
                result.warnings.append(f"{level_id}: room at {face[0]} ({area:.2f} m²) has no label: {reason}")
            else:
                result.warnings.append(f"{level_id}: room at {face[0]} ({area:.2f} m²) has no label")
            status = "unverified"
        elif getattr(labels[indices[0]], "block", None) is not None:
            first = labels[indices[0]]
            block = first.block
            label, _, _ = B.normalise_room_label(block.name, turkish=first.turkish)
            from wenart.ingest.generic.labels import check_label_size, room_type_for
            face_area, aspect = _face_size(shp)
            room_type = room_type_for(block.name, face_area, aspect)[0]
            area_label = round(block.area_m2, 3) if block.area_m2 is not None else None
            label_raw = block.name
            for k in indices:
                evidence.extend(labels[k].block.evidence if getattr(labels[k], "block", None) is not None
                                else [labels[k].evidence])
            check = check_label_size(block, shp)
            if check is not None:
                label_size = {key: check[key] for key in ("text", "width_m", "length_m", "measured", "status")}
                if "off_pct" in check:
                    label_size["off_pct"] = check["off_pct"]
                if check.get("unverified"):
                    status = "unverified"
                if check["status"] == "conflict":
                    size_conflict = check
            if len(indices) > 1:
                status = "unverified"
                extra = [labels[k].text for k in indices[1:]]
                result.warnings.append(f"{level_id}: room '{label}' has more labels: {', '.join(extra)}; the label "
                                       f"with the largest printed area (else the first) kept")
        else:
            first = labels[indices[0]]
            label, room_type, area_label = B.normalise_room_label(first.text)
            label_raw = first.text
            for k in indices:
                evidence.append(labels[k].evidence or B.evidence(file_rel, "vector", 1.0, entity=labels[k].entity,
                                                                 text=labels[k].text))
            if len(indices) > 1:
                status = "unverified"
                extra = ", ".join(labels[k].text for k in indices[1:])
                result.warnings.append(f"{level_id}: room '{label}' has more labels: {extra}; first label kept")
        room_id = ids.room(level_id, label)
        if generic and len(indices) > 1:
            result.multi_labels.append((room_id, label, [labels[k].text for k in indices[1:]]))
        if size_conflict is not None:
            result.label_size_conflicts.append((room_id, size_conflict))
        touching = [i for i, poly in enumerate(polys) if poly.distance(shp) < TOUCH_M]
        result.room_walls[room_id] = touching
        room = {
            "id": room_id, "level_id": level_id, "label": label, "label_raw": label_raw, "room_type": room_type,
            "polygon": [list(p) for p in face], "area_computed": area, "area_label": area_label,
            "has_documented_furniture": False, "style_override": None, "status": status, "evidence": evidence,
        }
        if label_size is not None:
            room["label_size"] = label_size
        if role_label:
            # 28 Nov 2026 (round 5a fix-up, ROOMS-3; 5a2 ROOMS2-2): a name the reader gives by the face's role (a
            # stair, a light well, a closet, a wet / WC / laundry / technical cell) is no text of the plan:
            # ``label_role`` (R28), the placeholder the reader's own ('Oda' / 'Room'), never the role name
            room["label_role"] = True
            room["label_placeholder"] = unlabelled_label
        if pendings:
            room["sub_spaces"] = pendings
            for rec in result.sub_space_labels[-len(pendings):]:
                rec["room_id"] = room_id
        result.rooms.append(room)
    return result


def room_containing(rooms: list[dict], point) -> Optional[dict]:
    """The room whose polygon contains ``point`` (boundary counts as inside), or None."""
    for room in rooms:
        if G.point_in_polygon(point, room["polygon"]):
            return room
    return None
