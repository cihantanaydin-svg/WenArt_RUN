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

import functools
import math
import re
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
    # Round G2 (G2-0): one ``wall_part`` decision record per part of a multi-part wall union (the decision log)
    part_decisions: list[dict] = field(default_factory=list)
    # Round W1 (6 Dec 2026): the filled outlines of the parts built (building metres) and the brief answers used per part
    # (``parts_whole``); ``refused_whole`` is set once the refused parts left the level
    built_outlines: list = field(default_factory=list)
    part_answers_used: list = field(default_factory=list)
    refused_whole: bool = False
    moved_places: list = field(default_factory=list)
    frame_shift: Optional[tuple] = None                # round W1: the level's frame moved by minus this (building metres)
    shifted_ids: set = field(default_factory=set)      # the decision records already moved with it
    reviewed: list = field(default_factory=list)       # review reasons judged again after the parts left (old, new or None)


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


# Round G2 (G2-0, 1 Dec 2026; the G1 sealed checkpoint: "a part that repeats the main part's outline but lies next to
# it, as two mirrored flats of one floor do, is a twin flat of the same floor"): the repeat refusal holds only for a part
# that is not next to the building; the main part is the one the other levels stack on
PARTY_JOINT_M = 0.30             # two parts this close are separated only by a party wall's joint (a double wall)
CORE_GAP_MAX_M = 8.0             # a wing separated from the building only by a stair core, a lift or a light well
CORE_TWIN_MAX_M = 12.0           # a twin flat matched face by face across a common core (a floor hall, its lifts and stair)
CORE_FLIGHT_RUN_M = 2.5          # a stair is a core's flight when one flight runs this far along its walking direction ...
CORE_RISERS_MIN = 12             # ... or it climbs this many risers (a storey: 2.4 m at 0.20 m a riser) ...
#                                  ... or walls enclose it (a stair hall); outside steps do none of these (G2 re-review)
CORE_STRIP_MIN_M = 0.5           # the facing sides of two parts share at least this much (else no strip lies between them)
MIRROR_MATCH = 0.6               # a part mirrors its neighbour when this share of its faces' area lands on the neighbour's
MIRROR_FACE_IOU = 0.7            # ... each face on a face of the neighbour with at least this intersection over union
TWIN_FACE_IOU = 0.9              # a twin flat lands face by face this tightly (G2 re-review: a similar grid lands at 0.7)
MIRROR_MARGIN = 0.2              # ... and the mirror fits this share better than the plain shift (a copy beside it)
STACK_MIN_SHARE = 0.5            # the stacked main part lies under or over the other levels for this share of its area
STACK_MARGIN = 1.5               # ... and overlaps them this many times more than any other part (else the largest)
STACK_AREA_SHARE = 0.5           # ... and holds at least this share of the largest part's area (else the largest is main)
PART_TIE_TOL = 1e-4              # two parts whose filled areas agree within this share have one area (a tie, not "largest")
# G3 (the tie rule's review, 2 Dec 2026): the reading's own precision: the wall corners are snapped to 1 mm and a turned
# drawing's rounding moves an outline by a few mm, so the tie tolerance grows with the outline's length (along the mean
# perimeter, a 50th of the parts' mean wall thickness: 5 mm for 25 cm walls, in the drawing's own measure whatever unit
# the scale read) and never reaches 0.5 % of the area: a real 1 % difference is never a tie
PART_TIE_EDGE_SHARE = 0.02
PART_TIE_MAX = 0.005
PART_TIE_SIDE_SHARE = 0.1        # ... and only parts of one outline tie: their outline rectangles' sides within this share
                                 # of the mean wall thickness (2.5 cm for 25 cm walls) plus 0.2 %
TIE_COVER_MARGIN = 0.1           # of tied parts, the other levels' footprints decide only by this share of the area more
TIE_FACE_TOL_M2 = 0.05           # two face areas within this (plus 0.1 % of the face) are one area (the last key)
TIE_TITLE_M = 1.0               # G3 (real16, synthetic-14): of tied parts those within this (or TIE_TITLE_SHARE of the
TIE_TITLE_SHARE = 0.25          # nearest distance) of the nearest one to the level's own title stay at the top
TIE_CENTRE_SHARE = 0.05          # ... and the last: nearer the middle of the tied parts by this share of a part's short side
# G2 review (1 Dec 2026, probes G0-1..G0-3): only a common core separates two parts: a stair hall, a floor hall, a lift
# lobby or a light well named in the strip between their facing sides, or a stair drawn there; an entrance (GİRİŞ,
# ENTRANCE: the outdoor way to one door), a void (GALERİ, BOŞLUK) or a shaft is no core, nor outside steps
CORE_HALL_RE = re.compile(r"(?<![a-z])(?:kat\s*hol|ortak\s*(?:hol|alan|koridor)|merdiven\s*(?:hol|evi|kovan)|"
                          r"asansor\s*(?:hol|onu|lobi)|sahanlik|floor\s*(?:hall|lobby|landing)|"
                          r"stair\s*(?:hall|lobby|core|case|well)|staircase|stairwell|lift\s*(?:hall|lobby|core)|"
                          r"elevator\s*(?:hall|lobby|core)|landing|common\s*(?:hall|area|corridor|core))")
# G2 re-review: the common core's names in German and French too (the label typing reads their void and light-well
# words already: LUFTRAUM, VIDE, LICHTHOF, COURETTE): a stair (TREPPE, TREPPENHAUS, ESCALIER, CAGE D'ESCALIER), a lift
# (AUFZUG, ASCENSEUR), a floor hall or landing (FLUR, PALIER)
CORE_WORDS_RE = (("a lift", re.compile(r"(?<![a-z])(?:aufzug|ascenseur)")),
                 ("a common hall", re.compile(r"(?<![a-z])(?:treppenhaus|cage\s*d.?\s*escalier|palier|flur|"
                                              r"etagenflur|hall\s*d.?\s*entree\s*commun)")),
                 ("a stair", re.compile(r"(?<![a-z])(?:treppe|escalier)")))
CORE_NOT_RE = re.compile(r"(?<![a-z])(?:giris|entrance|entry|antre|ruzgarlik|foyer|dis|outside|outdoor|exterior|"
                         r"external|galeri|bosluk|boslug|void|bahce|garden|teras|terrace|avlu|yard|otopark|parking)")


def _reflect(geom, a, u):
    """``geom`` mirrored across the line through ``a`` with unit direction ``u`` (pure)."""
    from shapely import affinity
    ang = math.degrees(math.atan2(u[1], u[0]))
    g = affinity.rotate(geom, -ang, origin=a)
    g = affinity.scale(g, 1.0, -1.0, origin=a)
    return affinity.rotate(g, ang, origin=a)


def _face_match(faces_a: list, faces_b: list, iou: float = MIRROR_FACE_IOU, count: bool = False) -> float:
    """The share of ``faces_a``'s area (with ``count``: of its faces) that lands on a face of ``faces_b`` with an
    intersection over union of at least ``iou`` (``MIRROR_FACE_IOU``) (pure)."""
    total = float(len(faces_a)) if count else sum(f.area for f in faces_a)
    if total <= 0:
        return 0.0
    hit = 0.0
    boxes = [g.bounds for g in faces_b]
    for f in faces_a:
        fx0, fy0, fx1, fy1 = f.bounds
        for g, (gx0, gy0, gx1, gy1) in zip(faces_b, boxes):
            if gx0 > fx1 or gx1 < fx0 or gy0 > fy1 or gy1 < fy0:
                continue
            inter = f.intersection(g).area
            if inter > 0 and inter / max(f.union(g).area, 1e-9) >= iou:
                hit += 1.0 if count else f.area
                break
    return hit / total


MATCH_SEEDS = 6                  # the part's largest faces whose centres seed the moves tried onto the main part's faces


def _best_onto(faces: list, mine: list, first, iou: float = MIRROR_FACE_IOU, count: bool = False) -> float:
    """The best ``_face_match`` of ``faces`` moved onto ``mine``: the move ``first`` (centre on centre) and every move
    that lays one of the ``MATCH_SEEDS`` largest faces on a main face of about its size (area within 30 %); with
    ``count`` (``tight_share``) each move's share is the larger of its faces' and their area's."""
    from shapely import affinity
    moves = {(round(first[0], 1), round(first[1], 1)): first}
    for f in sorted(faces, key=lambda g: -g.area)[:MATCH_SEEDS]:
        fc = f.centroid
        for g in mine:
            if 0.7 <= f.area / max(g.area, 1e-9) <= 1.0 / 0.7:
                gc = g.centroid
                d = (gc.x - fc.x, gc.y - fc.y)
                moves.setdefault((round(d[0], 1), round(d[1], 1)), d)
    best = 0.0
    for d in moves.values():
        moved = [affinity.translate(f, d[0], d[1]) for f in faces]
        best = max(best, _face_match(moved, mine, iou), _face_match(moved, mine, iou, True) if count else 0.0)
        if best >= 0.999:
            break
    return best


def repeat_scores(main: Polygon, part: Polygon, iou: float = MIRROR_FACE_IOU, count: bool = False) -> dict:
    """How well ``part``'s faces land on ``main``'s faces (``_best_onto``): ``shift`` (moved unturned), ``mirror``
    (reflected across a line along one of the main part's sides, then moved: the twin flats around a core, also when one
    is slid along the other) and ``turned`` (half a turn), each the share of the part's face area matched, every face on
    a face with an intersection over union of at least ``iou`` (with ``count``: the larger of that and the share of its
    faces) (pure); all 0 when either part encloses no face."""
    from shapely import affinity
    fa, fb = Polygon(main.exterior), Polygon(part.exterior)
    ca, cb = fa.centroid, fb.centroid
    mine = [Polygon(r) for r in main.interiors]
    theirs = [Polygon(r) for r in part.interiors]
    if not mine or not theirs:
        return {"shift": 0.0, "mirror": 0.0, "turned": 0.0}
    first = (ca.x - cb.x, ca.y - cb.y)
    centre = (cb.x, cb.y)
    shift = _best_onto(theirs, mine, first, iou, count)
    rect = fa.minimum_rotated_rectangle
    c = list(rect.exterior.coords)[:3] if rect.geom_type == "Polygon" else []
    dirs = []
    for a, b in zip(c, c[1:]):
        n = math.hypot(b[0] - a[0], b[1] - a[1])
        if n > 1e-6:
            dirs.append(((b[0] - a[0]) / n, (b[1] - a[1]) / n))
    mirror = max((_best_onto([_reflect(f, centre, u) for f in theirs], mine, first, iou, count) for u in dirs),
                 default=0.0)
    turned = _best_onto([affinity.rotate(f, 180.0, origin=centre) for f in theirs], mine, first, iou, count)
    return {"shift": shift, "mirror": mirror, "turned": turned}


def mirror_of(main: Polygon, part: Polygon, scores: Optional[dict] = None) -> Optional[str]:
    """How ``part`` repeats ``main`` beside it: ``mirror`` or ``turned`` (``repeat_scores``) when that fit covers
    ``MIRROR_MATCH`` of its face area and fits ``MIRROR_MARGIN`` better than the part merely moved onto it unturned;
    else None (pure). A plain copy shifted beside it (another drawing of the floor) and a plan symmetric in itself
    (mirror and copy alike: it cannot be told) are None."""
    sc = scores if scores is not None else repeat_scores(main, part)
    best, how = max((sc["mirror"], "mirror"), (sc["turned"], "turned"))
    if best >= MIRROR_MATCH and best >= sc["shift"] + MIRROR_MARGIN:
        return how
    return None


def _strip(a: Polygon, b: Polygon, others=(), stairs=()):
    """The strip between two wall parts' facing sides: along the axis of ``a``'s outline (its minimum rotated
    rectangle) that separates them, from one's side to the other's, across the stretch both sides share (at least
    ``CORE_STRIP_MIN_M``), less both filled outlines; None when no axis separates them, they share no stretch, or
    another part lies in it (then they are not separated only by what lies between them), unless that part encloses
    a stair (``stairs``: a walled stair hall, the core itself; G2 re-review) (pure)."""
    fa, fb = Polygon(a.exterior), Polygon(b.exterior)
    rect = fa.minimum_rotated_rectangle
    c = list(rect.exterior.coords)[:3] if rect.geom_type == "Polygon" else []
    dirs = []
    for p0, p1 in zip(c, c[1:]):
        n = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        if n > 1e-6:
            dirs.append(((p1[0] - p0[0]) / n, (p1[1] - p0[1]) / n))

    def span(poly, u):
        vals = [x * u[0] + y * u[1] for x, y in poly.exterior.coords]
        return min(vals), max(vals)

    best = None
    for u in dirs:
        v = (-u[1], u[0])
        pa, pb = span(fa, u), span(fb, u)
        if pa[1] <= pb[0]:
            lo, hi = pa[1], pb[0]
        elif pb[1] <= pa[0]:
            lo, hi = pb[1], pa[0]
        else:
            continue
        qa, qb = span(fa, v), span(fb, v)
        c0, c1 = max(qa[0], qb[0]), min(qa[1], qb[1])
        if c1 - c0 < CORE_STRIP_MIN_M or hi - lo <= 0:
            continue
        if best is None or hi - lo < best[0]:
            pts = [(s * u[0] + t * v[0], s * u[1] + t * v[1]) for s, t in ((lo, c0), (hi, c0), (hi, c1), (lo, c1))]
            best = (hi - lo, Polygon(pts))
    if best is None:
        return None
    region = best[1].difference(fa).difference(fb)
    if region.is_empty:
        return None
    for o in others:
        if o is a or o is b:
            continue
        if Polygon(o.exterior).intersection(region).area > 0.05 * max(region.area, 1e-9) \
                and not any(_enclosed(st, [o]) for st in stairs or ()):
            return None
    return region


def core_label(text: str) -> Optional[str]:
    """What a room label names when it names a common core (a stair or stair hall, a floor hall, a lift or a lift
    lobby, a light well), else None: an entrance, a void, a shaft, a garden or anything outdoor is no core (pure)."""
    from wenart.ingest import completion as CM
    folded = B.fold_ascii(text or "").lower()
    if not folded.strip():
        return None
    if CM.LIGHT_WELL_RE.search(folded):
        return "a light well"
    if CORE_NOT_RE.search(folded):
        return None
    words = set(re.findall(r"[a-z]+", folded))
    if words & B.LIFT_KEYWORDS:
        return "a lift"
    if CORE_HALL_RE.search(folded):
        return "a common hall"
    for what, rx in CORE_WORDS_RE:
        if rx.search(folded):
            return what
    if B.room_type_for(text or "") == "stair":
        return "a stair"
    return None


def _enclosed(st, parts) -> bool:
    """A stair whose centre lies in an enclosed face of one of ``parts`` (walls around it: a stair hall) (pure)."""
    c = getattr(st, "center", None)
    if c is None:
        return False
    pt = ShapelyPoint(c[0], c[1])
    return any(Polygon(r).contains(pt) for p in parts for r in getattr(p, "interiors", ()))


def storey_stair(st, parts=()) -> Optional[str]:
    """Why a drawn stair is a storey's stair (a common core's flight), else None (pure). G2 re-review (probe G0-10: a
    3.0 x 1.2 m flight of outside steps between a house and its annex made a core by its longer side alone): its
    risers (``details["stair"]``: ``risers``, its formula's, or its flights' tread lines) reach ``CORE_RISERS_MIN``,
    one flight runs ``CORE_FLIGHT_RUN_M`` or more from its start to its end (along its walking direction), or walls
    enclose it (``_enclosed``: a stair hall of ``parts``). A stair's size alone says nothing of its walking
    direction."""
    d = ((getattr(st, "details", None) or {}).get("stair") or {}) if isinstance(getattr(st, "details", None),
                                                                                dict) else {}
    flights = [f for f in d.get("flights") or () if isinstance(f, dict)]
    risers = d.get("risers") or (d.get("formula") or {}).get("risers") \
        or (sum(int(f.get("lines") or 0) for f in flights) or None)
    if risers and int(risers) >= CORE_RISERS_MIN:
        return f"a stair of {int(risers)} risers drawn between them"
    runs = [math.dist(f["start"], f["end"]) for f in flights if f.get("start") is not None and f.get("end") is not None]
    if runs and max(runs) >= CORE_FLIGHT_RUN_M:
        return f"a stair flight of {max(runs):.1f} m drawn between them"
    if _enclosed(st, parts):
        return "a stair hall drawn between them"
    return None


def core_between(a: Polygon, b: Polygon, others, labels, anchors, fallbacks, stairs) -> Optional[str]:
    """What separates two wall parts when it is a common core: a storey's stair drawn in the strip between their
    facing sides (``_strip``; ``stairs``: pieces with a ``center``; ``storey_stair``: by its risers, a flight's run or
    the walls around it, never by its size alone: outside steps are no core), or a room label there naming a stair, a
    floor hall, a lift or a light well (``core_label``); None otherwise (pure). G2 review: an entrance label (GİRİŞ,
    ENTRANCE), a void (GALERİ) and a stair beside the strip are no core."""
    region = _strip(a, b, others, stairs)
    if region is None:
        return None
    for st in stairs or ():
        c = getattr(st, "center", None)
        if c is None or not region.contains(ShapelyPoint(c[0], c[1])):
            continue
        what = storey_stair(st, others)
        if what:
            return what
    for k, q in enumerate(anchors):
        f = fallbacks[k] if k < len(fallbacks) else None
        if not any(p is not None and region.contains(ShapelyPoint(p)) for p in (q, f)):
            continue
        text = labels[k].text if k < len(labels) else ""
        what = core_label(text)
        if what:
            return f"{what} between them ('{text}')"
    return None


def wall_band(part: Polygon) -> float:
    """The mean thickness of a part's walls: its material's area over half its rings' length (pure)."""
    rings = part.exterior.length + sum(r.length for r in part.interiors)
    return 2.0 * part.area / rings if rings > 0 else 0.0


def part_tie_tol(a: Polygon, b: Polygon) -> float:
    """How far apart the filled areas of two parts may lie and still be one area (pure): ``PART_TIE_TOL`` of the area or
    ``PART_TIE_EDGE_SHARE`` of their mean wall thickness along their mean outline, whichever is more, never more than
    ``PART_TIE_MAX`` of the area (G3, the tie rule's review: real16 mirrored read its equal blocks 427.5995 and 427.5555
    m2 apart, 1.03e-4; the reviewer's hand-made drawing, its scale misread, 3e-4)."""
    fa, fb = Polygon(a.exterior), Polygon(b.exterior)
    big = max(fa.area, fb.area)
    perimeter = (fa.exterior.length + fb.exterior.length) / 2.0
    edge = PART_TIE_EDGE_SHARE * (wall_band(a) + wall_band(b)) / 2.0
    return min(max(PART_TIE_TOL * big, edge * perimeter), PART_TIE_MAX * big)


def one_outline(a: Polygon, b: Polygon) -> bool:
    """Whether two parts have one outline: the sides of their outline rectangles agree within ``PART_TIE_SIDE_SHARE`` of
    their mean wall thickness plus 0.2 % (pure; turned or mirrored alike). Two flats of different shapes whose areas
    happen to agree are no tie: the larger is the larger."""
    sa, sb = _sides(Polygon(a.exterior)), _sides(Polygon(b.exterior))
    tol = PART_TIE_SIDE_SHARE * (wall_band(a) + wall_band(b)) / 2.0
    return all(abs(x - y) <= tol + 0.002 * max(x, y) for x, y in zip(sa, sb))


def tie_group(parts: list[Polygon]) -> list[int]:
    """The indices of the parts that tie with the largest in area, by single linkage (each within ``part_tie_tol`` of
    the next larger one of the group and of one outline with it, ``one_outline``), largest first (pure; G3: a tie set measured only against the first part changed
    with the order rounding gave two near-equal parts)."""
    if len(parts) < 2:
        return list(range(len(parts)))
    order = sorted(range(len(parts)), key=lambda k: -Polygon(parts[k].exterior).area)
    group = [order[0]]
    for k in order[1:]:
        prev = group[-1]
        if Polygon(parts[prev].exterior).area - Polygon(parts[k].exterior).area <= part_tie_tol(parts[prev], parts[k]) \
                and one_outline(parts[prev], parts[k]):
            group.append(k)
        else:
            break
    return group


def _faces_beat(fa: list, fb: list) -> int:
    """+1 when the face areas ``fa`` (sorted, largest first) beat ``fb`` (the first face area that differs by more than
    ``TIE_FACE_TOL_M2`` and 0.1 % is larger, or more faces), -1 when ``fb`` beats ``fa``, 0 when they are one (pure)."""
    for x, y in zip(fa, fb):
        if abs(x - y) > TIE_FACE_TOL_M2 + 1e-3 * max(x, y):
            return 1 if x > y else -1
    return (len(fa) > len(fb)) - (len(fa) < len(fb))


def _tie_winner(cands: list[int], cover: dict, labs: dict, names: dict, faces: dict, cents: Optional[dict] = None,
                centre=None, short: float = 0.0, tdist: Optional[dict] = None) -> tuple:
    """``(winner, by, margin, decided)`` of tied parts, key by key on the parts the keys before left at the top, each key
    deciding only with a real margin (a winner by margin, never a tolerance comparator, so the answer is the same in
    every order and orientation). Only real evidence decides (``decided`` True): the other levels' footprints
    (``TIE_COVER_MARGIN`` of the area more than every other; the parts within it stay), the level's own title
    (``tdist``, each part's distance to it: the parts within ``TIE_TITLE_M`` or ``TIE_TITLE_SHARE`` of the nearest
    distance of the nearest one stay; a page that holds another drawing beside the level's, real16's ground floors beside
    the normal floors, synthetic-14's plan titled by its elevation under the titled ground floor), the most room labels
    (those holding the most stay). Past them the tie is undecided (``decided`` False, margin 0): a choice by geometry
    alone, the same in every orientation and language, is built and reported as undecided: the part nearest the middle of
    all the tied parts (``centre``, the mean of their centres ``cents``; ``TIE_CENTRE_SHARE`` of the parts' shorter side
    ``short`` nearer than any other), then the face areas (``_faces_beat`` against every other); ``(None, None, 0,
    False)`` when nothing tells them apart (a symmetric row). G3 fix round (F4): the room names never decide (they
    depend on the drawing's language: 'SALON' and 'OTURMA ODASI' are one room). Pure."""
    left = list(cands)
    if any(cover.get(k, 0.0) for k in left):
        best = max(left, key=lambda k: cover[k])
        rest = max((cover[k] for k in left if k != best), default=0.0)
        if cover[best] - rest >= TIE_COVER_MARGIN:
            return best, "other levels", round(cover[best] - rest, 3), True
        left = [k for k in left if cover[best] - cover[k] < TIE_COVER_MARGIN]
    if tdist:
        best = min(left, key=lambda k: tdist[k])
        reach = tdist[best] + max(TIE_TITLE_M, TIE_TITLE_SHARE * tdist[best])
        near = [k for k in left if tdist[k] <= reach]
        if len(near) == 1:
            return best, "the level's title", round(min(tdist[k] for k in left if k != best) - tdist[best], 3), True
        left = near
    top = max(len(labs[k]) for k in left)
    best = [k for k in left if len(labs[k]) == top]
    if len(best) == 1:
        return best[0], "room labels", top - max((len(labs[k]) for k in left if k != best[0]), default=0), True
    left = best
    if centre is not None and len(left) > 1:
        # alike in every key of evidence: the one nearest the middle of the tied parts (real16's four equal blocks), by
        # ``TIE_CENTRE_SHARE`` of a part's shorter side at least; undecided
        dist = {k: math.dist(cents[k], centre) for k in left}
        best = min(left, key=lambda k: dist[k])
        rest = min((dist[k] for k in left if k != best), default=math.inf)
        if rest - dist[best] >= TIE_CENTRE_SHARE * short:
            return best, "the middle of the tied parts", 0, False
    for k in left:
        if all(_faces_beat(faces[k], faces[j]) > 0 for j in left if j != k):
            return k, "the face areas", 0, False
    # G3 second fix round (S5): the last key, the same in every turn and mirror and in every language: the part holding
    # the label read first in the file (G2's last key); undecided
    firsts = {k: min(labs[k]) for k in left if labs[k]}
    if firsts:
        best = min(firsts, key=lambda k: firsts[k])
        return best, "the label read first", 0, False
    return None, None, 0, False


def _tied_parts_order_g2(parts: list[Polygon], ring_labels, stack=None) -> list[Polygon]:
    """The G2 order of tied parts (c618d6ef, G2 re-review), kept for the switch ``g3_tie_rule`` off (G3 fix round, F5:
    a switch off restores the base behaviour exactly): the parts that tie with the largest in area within
    ``PART_TIE_TOL``, the part the other levels' footprints cover more first, then the part holding more room labels,
    then the one holding the label read first."""
    if len(parts) < 2:
        return parts
    a0 = Polygon(parts[0].exterior).area
    tol = PART_TIE_TOL * max(a0, 1e-9)
    tie = [k for k, p in enumerate(parts) if abs(Polygon(p.exterior).area - a0) <= tol]
    if len(tie) < 2:
        return parts
    foot = unary_union([s for s in stack or [] if s is not None and not s.is_empty]) if stack else None
    over = {k: (Polygon(parts[k].exterior).intersection(foot).area if foot is not None and not foot.is_empty else 0.0)
            for k in tie}
    labs = {k: ring_labels(parts[k]) for k in tie}

    def cmp(i, j):
        if abs(over[i] - over[j]) > tol:
            return -1 if over[i] > over[j] else 1
        if len(labs[i]) != len(labs[j]):
            return -1 if len(labs[i]) > len(labs[j]) else 1
        fi, fj = (min(labs[i]) if labs[i] else math.inf), (min(labs[j]) if labs[j] else math.inf)
        if fi != fj:
            return -1 if fi < fj else 1
        return -1 if i < j else (1 if i > j else 0)
    head = sorted(tie, key=functools.cmp_to_key(cmp))
    return [parts[k] for k in head] + [p for k, p in enumerate(parts) if k not in tie]


def tied_parts_order(parts: list[Polygon], ring_labels, stack=None, names_of=None, info: Optional[dict] = None,
                     title=None) -> list[Polygon]:
    """The parts (largest filled outline first) with the parts that tie with the largest in area (``tie_group``: one
    outline drawn twice, or equal blocks) ordered by what the drawing says, not by the rounding of the drawing's angle,
    the order the labels were read or their language (G2 re-review, probe G0-9 turned by 37 degrees; G3, the tie rule's
    review: real16's four equal blocks gave another main block in each orientation): repeatedly the winner by margin of
    the tied parts left (``_tie_winner``: the other levels' footprints ``stack``, the level's title ``title`` (a point in
    the parts' frame, the centre of the title text the sheets stage gave the level's drawing), the room labels; past
    them a choice by geometry alone, undecided).
    ``info`` (a dict) gets ``tied``, ``decided_by`` (None when undecided), ``margin`` (0 when undecided) and ``chosen_by``
    (the geometry key that chose an undecided head, or None): an undecided head is built and recorded undecided (no
    architect question exists for it; a tied part with room labels is listed for review).
    ``ring_labels(part)`` gives the indices of the labels in the part's rings; ``names_of`` is kept for the callers
    (the names no longer decide). With ``g3_tie_rule`` off: the G2 order (``_tied_parts_order_g2``)."""
    from wenart.ingest import rule_guards as RG
    if not RG.active("g3_tie_rule"):
        return _tied_parts_order_g2(parts, ring_labels, stack)
    group = tie_group(parts)
    if len(group) < 2:
        return parts
    foot = unary_union([s for s in stack or [] if s is not None and not s.is_empty]) if stack else None
    cover, labs, names, faces = {}, {}, {}, {}
    for k in group:
        filled = Polygon(parts[k].exterior)
        cover[k] = (filled.intersection(foot).area / max(filled.area, 1e-9)
                    if foot is not None and not foot.is_empty else 0.0)
        labs[k] = ring_labels(parts[k])
        names[k] = ()
        faces[k] = sorted((Polygon(r).area for r in parts[k].interiors), reverse=True)
    cents = {k: (Polygon(parts[k].exterior).centroid.x, Polygon(parts[k].exterior).centroid.y) for k in group}
    centre = (sum(c[0] for c in cents.values()) / len(group), sum(c[1] for c in cents.values()) / len(group))
    short = min(_sides(Polygon(parts[k].exterior))[0] for k in group)
    tdist = None
    if title is not None and RG.active("g3_tie_title"):
        tdist = {k: Polygon(parts[k].exterior).distance(ShapelyPoint(title)) for k in group}
    head: list[int] = []
    left = list(group)
    first = None
    while len(left) > 1:
        win, by, margin, decided = _tie_winner(left, cover, labs, names, faces, cents, centre, short, tdist)
        if first is None:
            first = (by, margin, decided)
        if win is None:
            break
        head.append(win)
        left.remove(win)
    head += left
    if info is not None:
        decided = bool(first and first[2])
        info.update(tied=len(group), decided_by=first[0] if decided else None, margin=first[1] if decided else 0,
                    chosen_by=None if decided or not first else first[0])
    return [parts[k] for k in head] + [p for k, p in enumerate(parts) if k not in group]


def stacked_main(parts: list[Polygon], stack) -> tuple[int, Optional[dict]]:
    """The index of the main part and the evidence: the part the other levels stack on (``stack``: their wall
    footprints in this level's registered frame), when it lies under or over them for ``STACK_MIN_SHARE`` of its area
    and overlaps them ``STACK_MARGIN`` times more than any other part; else the largest (index 0) with the reason. G2
    review (probe G0-5): a stacked part smaller than ``STACK_AREA_SHARE`` of the largest part (a studio over a detached
    garage) is not promoted: the largest stays the main part and ``info["asked"]`` names the stacked one, whose question
    for the architect says the other levels stack on it."""
    if len(parts) < 2 or not stack:
        return 0, None
    foot = unary_union([s for s in stack if s is not None and not s.is_empty])
    if foot.is_empty:
        return 0, None
    over = [Polygon(p.exterior).intersection(foot).area for p in parts]
    order = sorted(range(len(parts)), key=lambda k: -over[k])
    best, second = order[0], order[1]
    share = over[best] / max(Polygon(parts[best].exterior).area, 1e-9)
    info = {"overlap_m2": [round(v, 2) for v in over], "best": best + 1, "share": round(share, 3)}
    if not parts[best].interiors or share < STACK_MIN_SHARE or over[best] < STACK_MARGIN * over[second]:
        info["why"] = (f"no part stacks clearly on the other levels (best part {best + 1}: {share:.0%} of its area, "
                       f"{over[best]:.1f} m2 against {over[second]:.1f} m2): the largest part is the main one")
        info["stacked"] = False
        return 0, info
    size = Polygon(parts[best].exterior).area / max(Polygon(parts[0].exterior).area, 1e-9)
    info["area_share"] = round(size, 3)
    if best and size < STACK_AREA_SHARE:
        info["why"] = (f"part {best + 1} lies under or over the other levels for {share:.0%} of its area but holds only "
                       f"{size:.0%} of the largest part's area: the largest part stays the main one and the architect "
                       f"is asked about part {best + 1}")
        info["stacked"] = False
        info["asked"] = best + 1
        return 0, info
    info["stacked"] = True
    info["why"] = (f"part {best + 1} lies under or over the other levels for {share:.0%} of its area ({over[best]:.1f} "
                   f"m2 against {over[second]:.1f} m2 for the next): the main part")
    return best, info


def _part_record(level_id: str, k: int, part: Polygon, rule: str, answer: str, features: dict,
                 brief: Optional[dict] = None) -> dict:
    """One ``wall_part`` decision record (round G2: R1's decisions in the Milestone 14 decision log). Round W1: a
    part the brief answered (``brief``: the entry of ``wenart.ingest.parts_whole``) keeps the rule's answer and says
    ``final_answer`` = the brief's, ``decided_by: brief`` and the brief's key."""
    from wenart.ingest.generic import decisions as DEC
    x0, y0, x1, y1 = part.bounds
    rec = {"kind": DEC.KIND_PART, "id": f"part_{level_id}_{k}", "level_id": level_id, "rule": rule,
           "rule_answer": answer, "rule_confidence": DEC.rule_confidence(rule), "final_answer": answer,
           "decided_by": DEC.DECIDED_RULE, "features": {key: DEC._num(v) for key, v in features.items()},
           "place": [round((x0 + x1) / 2, 4), round((y0 + y1) / 2, 4)]}
    if brief is not None:
        rec.update(final_answer=brief["answer"], decided_by=DEC.DECIDED_BRIEF, brief_key=brief["key"])
        if brief.get("floor"):
            rec["brief_floor"] = brief["floor"]
    return rec


def _centre(part: Polygon) -> tuple:
    x0, y0, x1, y1 = part.bounds
    return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)


def _part_answer(part_answers, k: int, part: Polygon) -> Optional[dict]:
    """The brief's answer for part ``k`` (``parts_whole.match``; none without answers)."""
    if not part_answers:
        return None
    from wenart.ingest import parts_whole as PW
    return PW.match(list(part_answers), k, part)


def union_parts_wings(parts: list[Polygon], labels, label_points, label_fallback_points, walls, polys,
                      result: "RoomResult", level_id: str, stairs=(), stack=None, title=None, part_answers=()
                      ) -> tuple[list, list[Polygon]]:
    """``(rings, built parts)``: the interior rings that become faces and the parts they belong to.

    The main part: the part the other levels stack on (``stacked_main``, round G2; only when it holds at least half the
    largest part's area, G2 review), else the largest filled outline (of parts with one area, the winner by margin of
    the other levels' footprints, the room labels, the room names and the face areas: ``tied_parts_order``, G2
    re-review and G3; a tie nothing breaks is a question for the architect).
    Another part's rings only when it holds a room label and lies next to the building (the main part and the parts
    already built: a wing of a wing is a wing): within ``max(WING_GAP_MIN_M, WING_GAP_SHARE x the main part's shorter
    side)`` of it, or separated from it only by a common core (``core_between``: a stair, a floor hall, a lift or a
    light well in the strip between their facing sides, within ``CORE_GAP_MAX_M``), and it carries no floor, plan or
    table title of its own (``_title_word``), is no frame of thin lines (every wall <= ``FRAME_WALL_M``) and no grid of
    cells (every face narrower than ``TABLE_CELL_M``) (G1 review).
    A part that repeats the main part (outline sides and area within ``REPEAT_TOL``, or the same room names) is a twin
    flat of the same floor (round G2) when it is separated from its neighbour only by a party wall's joint (within
    ``PARTY_JOINT_M``), lies across a common core from it (within ``CORE_TWIN_MAX_M``) with its faces landing on the
    neighbour's (``repeat_scores``: shifted, mirrored or turned, at least ``MIRROR_MATCH``; G2 review), or mirrors it
    within the wing distance (``mirror_of``: the twin flats around a core); a plain copy shifted beside it with nothing
    between (another drawing of the floor, a variant) and a repeat farther away (another floor or building) are not
    built (G1 review). A part that is not built is a warning and an entry of ``result.unbuilt_parts`` with a question for
    the architect; its walls are not marked exterior. Every decision is a ``wall_part`` record of
    ``result.part_decisions`` (the Milestone 14 decision log).
    Round W1 (6 Dec 2026, "a part not built is not built at all"): ``part_answers`` are the brief's answers
    (``wenart.ingest.parts_whole.answers_for_level``): a part the brief calls ``this_floor`` is built as a wing (rule
    ``r1_brief_this_floor``, decided by the brief); any other answer leaves it unbuilt, recorded with that answer. The
    caller (``pipeline._assemble_level``) then leaves every element of an unbuilt part out of the level."""
    if not parts:
        return [], []
    anchors = list(label_points or [])
    fallbacks = list(label_fallback_points or [None] * len(anchors))

    def labels_in(area_test) -> list[int]:
        out = []
        for k, q in enumerate(anchors):
            f = fallbacks[k] if k < len(fallbacks) else None
            if any(p is not None and area_test(ShapelyPoint(p)) for p in (q, f)):
                out.append(k)                           # each label once (anchor or fallback)
        return out

    def ring_labels(part) -> list[int]:
        own = [Polygon(r) for r in part.interiors]
        return labels_in(lambda pt: any(r.contains(pt) for r in own))
    tie_info: dict = {}
    parts = tied_parts_order(parts, ring_labels, stack,
                             names_of=lambda idx: sorted(_fold_label(labels[k].text) for k in idx if k < len(labels)),
                             info=tie_info, title=title)
    m_idx, stack_info = stacked_main(parts, stack)
    if m_idx and not ring_labels(parts[m_idx]):
        # G2 re-review (probe G0-11): a stacked part with no room label is no building of its own to promote: the
        # largest part stays the main one and the architect is asked about the stacked one
        stack_info.update(stacked=False, asked=m_idx + 1,
                          why=(f"part {m_idx + 1} lies under or over the other levels for {stack_info['share']:.0%} of "
                               f"its area but holds no room label: the largest part stays the main one and the "
                               f"architect is asked about part {m_idx + 1}"))
        stack_info.setdefault("area_share", round(Polygon(parts[m_idx].exterior).area
                                                  / max(Polygon(parts[0].exterior).area, 1e-9), 3))
        m_idx = 0
    # G2 re-review (probe G0-11): a stack decision never drops the largest part: when the stacked part is clearly
    # smaller (not a repeat of it within ``REPEAT_TOL``: equal blocks are one building drawn several times and the
    # stack picks among them), the largest part is built beside it
    keep_largest = bool(m_idx) and stack_info.get("area_share", 1.0) < 1.0 - REPEAT_TOL
    if m_idx:
        parts = [parts[m_idx]] + parts[:m_idx] + parts[m_idx + 1:]
    main = parts[0]
    rings = list(main.interiors)
    built = [main]
    m_short, m_long = _sides(Polygon(main.exterior))
    m_area = Polygon(main.exterior).area
    reach = max(WING_GAP_MIN_M, WING_GAP_SHARE * m_short)
    feats = {"parts": len(parts), "area_m2": m_area, "short_m": m_short, "long_m": m_long}
    if stack_info is not None:
        feats.update(stack_share=stack_info["share"], stack_overlap_m2=stack_info["overlap_m2"][m_idx])
        result.warnings.append(f"{level_id}: main wall part: {stack_info['why']} (rule R1, round G2)")
    tie_open = False
    if tie_info.get("tied") and not (stack_info is not None and stack_info.get("stacked")):
        # G3 (the tie rule's review): parts of one area; the main one by a key with a real margin, else a question
        feats.update(tie_parts=tie_info["tied"], tie_margin=tie_info["margin"],
                     tie_undecided=not tie_info.get("decided_by"))
        if tie_info.get("decided_by"):
            result.warnings.append(f"{level_id}: main wall part: {tie_info['tied']} parts of one area; the main one "
                                   f"decided by {tie_info['decided_by']} (margin {tie_info['margin']}) (rule R1, G3)")
        else:
            tie_open = True
            chosen = (f"the one {tie_info['chosen_by']} chose" if tie_info.get("chosen_by") else
                      "the first as read")
            # G3 second fix round (S4): the warning says what happens: no architect question exists for it; the tied
            # parts not built carry a review entry (needs_review, wall_part_not_built) when they hold room labels
            result.warnings.append(f"{level_id}: main wall part: {tie_info['tied']} parts of one area that no evidence "
                                   f"tells apart (other levels, the level's title, room labels; undecided, margin 0): "
                                   f"{chosen} is built as the main one; the decision record says undecided and a tied "
                                   f"part with room labels is listed for review (rule R1, G3)")
    if len(parts) > 1:
        rule = "r1_main_stacked" if stack_info is not None and stack_info["stacked"] else "r1_main_largest"
        result.part_decisions.append(_part_record(level_id, 1, main, rule, "main", feats))
    if len(parts) == 1:
        return rings, built

    def names(idx) -> list[str]:
        return sorted(_fold_label(labels[k].text) for k in idx if k < len(labels))

    main_rings = [Polygon(r) for r in main.interiors]
    main_names = names(labels_in(lambda pt: any(r.contains(pt) for r in main_rings)))
    pending: dict[int, dict] = {}
    for k, part in enumerate(parts[1:], start=2):
        own = list(part.interiors)
        if not own:
            continue
        own_polys = [Polygon(r) for r in own]
        named_idx = labels_in(lambda pt: any(r.contains(pt) for r in own_polys))
        x0, y0, x1, y1 = part.bounds
        where = f"part {k} of {len(parts)} at ({(x0 + x1) / 2:.2f}, {(y0 + y1) / 2:.2f}) m"
        filled = Polygon(part.exterior)
        p_short, p_long = _sides(filled)
        f = {"faces": len(own), "labels": len(named_idx), "area_m2": filled.area, "short_m": p_short,
             "long_m": p_long, "gap_main_m": part.distance(main), "reach_m": reach}
        if not named_idx and not (keep_largest and k == 2):
            result.warnings.append(f"{level_id}: {where} encloses {len(own)} face(s) with no room label: no room built "
                                   f"there (rule R1, round G1)")
            result.part_decisions.append(_part_record(level_id, k, part, "r1_no_label", "not_built", f))
            continue
        in_part = labels_in(lambda pt: filled.contains(pt))
        titles = [w for w in (_title_word(labels[i].text) for i in in_part if i < len(labels)) if w]
        part_names = names(named_idx)
        member = [i for i, poly in enumerate(polys) if poly.intersects(part)]
        repeat = None
        if (m_area > 0 and abs(filled.area / m_area - 1.0) <= REPEAT_TOL and m_short > 0
                and abs(p_short / m_short - 1.0) <= REPEAT_TOL and abs(p_long / m_long - 1.0) <= REPEAT_TOL):
            repeat = (f"it repeats the main part's outline ({p_short:.1f} x {p_long:.1f} m against {m_short:.1f} x "
                      f"{m_long:.1f} m)")
        elif len(part_names) >= 2 and part_names == main_names:
            repeat = "it repeats the main part's rooms"
        final = None
        if titles:
            final = ("r1_title", f"it carries its own title ('{titles[0]}'): another floor or drawing")
        elif member and all(walls[i].thickness <= FRAME_WALL_M for i in member):
            final = ("r1_frame", f"it is drawn only with lines of {FRAME_WALL_M * 100:.0f} cm or less: a frame, a table "
                                 f"or a title block")
        elif all(_sides(r)[0] < TABLE_CELL_M for r in own_polys):
            final = ("r1_table", f"every face is narrower than {TABLE_CELL_M:.1f} m: a grid of cells (a table)")
        f["repeat"] = repeat is not None
        pending[k] = {"part": part, "own": own, "named": named_idx, "names": part_names, "where": where,
                      "size": (p_short, p_long), "repeat": repeat, "final": final, "features": f}
    # the parts next to the building, nearest first, until none is added (a wing of a wing is a wing)
    decided: dict[int, tuple] = {}
    # Round W1: the brief's answers (a brief input): ``this_floor`` builds the part as a wing, whatever R1 would say;
    # the other answers only say what the part is (it stays unbuilt, and is left out of the level whole)
    for k, e in pending.items():
        e["brief"] = None
        ans = _part_answer(part_answers, k, e["part"])
        if ans is None:
            continue
        e["brief"] = ans
        result.part_answers_used.append({"at": [round(v, 4) for v in Polygon(e["part"].exterior).representative_point().coords[0]],
                                         "answer": ans["answer"],
                                         "floor": ans.get("floor"), "key": ans["key"], "level": level_id})
        if ans["answer"] == "this_floor":
            near = min(built, key=lambda b: e["part"].distance(b))
            gap = e["part"].distance(near)
            e["features"].update(gap_m=gap, core=False, mirror=False)
            decided[k] = ("r1_brief_this_floor", f"{ans['key']}: part {k} is part of this floor", near)
            built.append(e["part"])
    if keep_largest and 2 in pending and pending[2]["final"] is None:
        # G2 re-review (probe G0-11: a garage-studio of 53 % of the house's area 10 m away, the upper level only over
        # it, became the main part and the house was not built)
        decided[2] = ("r1_largest_kept", "the largest wall part, built beside the part the other levels stack on", main)
        pending[2]["features"].update(gap_m=pending[2]["part"].distance(main), core=False, mirror=False)
        built.append(pending[2]["part"])
    while True:
        added = []
        for k in sorted(pending, key=lambda j: min(pending[j]["part"].distance(b) for b in built)):
            if k in decided:
                continue
            e = pending[k]
            if e["final"] is not None:
                decided[k] = (e["final"][0], e["final"][1], None)
                continue
            part = e["part"]
            near = min(built, key=lambda b: part.distance(b))
            gap = part.distance(near)
            limit = CORE_TWIN_MAX_M if e["repeat"] else CORE_GAP_MAX_M
            core = core_between(near, part, parts, labels, anchors, fallbacks, stairs) if gap <= limit else None
            scores = repeat_scores(near, part) if e["repeat"] and (core or gap <= reach) else None
            match = max(scores.values()) if scores else None
            mirror = mirror_of(near, part, scores) if e["repeat"] and gap <= reach else None
            e["features"].update(gap_m=gap, core=core is not None, mirror=mirror is not None)
            if match is not None:
                e["features"]["face_match"] = match
            # G2 re-review (probe G0-9: a first floor of a similar room grid, its partitions 0.3 m off, landed on the
            # ground floor's faces at 0.7 and was built as its twin): a twin lands face by face tightly
            # (``TWIN_FACE_IOU``) or holds the same room names as its neighbour; the share landing tightly is the
            # larger of its faces' and their area's (swiss-b6675's mirrored flats: 6 of 7 faces at 0.99, but the open
            # living room read with the kitchen in one flat and with the balcony in the other, 0.897: 42 % by area)
            tight = same = None
            if e["repeat"] and (core or mirror) and match is not None:
                near_names = names(ring_labels(near))
                same = len(e["names"]) >= 2 and e["names"] == near_names
                tight = max(repeat_scores(near, part, TWIN_FACE_IOU, count=True).values())
                e["features"].update(face_tight=tight, same_rooms=same)
            fit = bool(same) or (tight is not None and tight >= MIRROR_MATCH)
            how_fit = ("holding the same rooms" if same else
                       f"its rooms landing on the neighbour's face by face "
                       f"({(tight or 0.0):.0%} of their faces or of their area)")
            if e["repeat"] is None:
                if gap <= reach:
                    decided[k] = ("r1_wing", f"{gap:.2f} m from the building", near)
                elif core:
                    decided[k] = ("r1_wing_across_core", f"{gap:.2f} m away, {core}", near)
                else:
                    continue
            elif gap <= PARTY_JOINT_M:
                decided[k] = ("r1_twin_flat", f"{e['repeat']}, {gap:.2f} m away: only a party wall's joint between "
                                              f"them", near)
            elif core and fit:
                decided[k] = ("r1_twin_flat", f"{e['repeat']}, {gap:.2f} m away, {core}, {how_fit}", near)
            elif core:                                   # G2 review: a twin across a core matches face by face
                e["core_unmatched"] = (f"{e['repeat']}, {gap:.1f} m away across {core.split(' between')[0]}, but its "
                                       f"rooms do not land on the neighbour's face by face (best {(tight or 0.0):.0%} "
                                       f"of their faces or area at {TWIN_FACE_IOU:.0%} overlap, a twin flat "
                                       f"{MIRROR_MATCH:.0%}) and hold other names: another floor, drawing or variant")
                continue
            elif mirror and fit:
                decided[k] = ("r1_twin_flat", f"{e['repeat']}, {'mirrored' if mirror == 'mirror' else 'turned half a '
                                              f'turn'} {gap:.2f} m beside it, {how_fit}", near)
            elif mirror:
                e["core_unmatched"] = (f"{e['repeat']}, {'mirrored' if mirror == 'mirror' else 'turned'} {gap:.1f} m "
                                       f"beside it, but its rooms do not land on the neighbour's face by face (best "
                                       f"{(tight or 0.0):.0%} of their faces or area at {TWIN_FACE_IOU:.0%} overlap) "
                                       f"and hold other names: another floor, drawing or variant")
                continue
            else:
                continue
            added.append(k)
        for k in added:
            built.append(pending[k]["part"])
        if not added:
            break
    for k, e in sorted(pending.items()):
        part, where, f = e["part"], e["where"], e["features"]
        rule, how, near = decided.get(k, (None, None, None))
        if near is not None:
            rings.extend(e["own"])
            what = {"r1_brief_this_floor": f"{how} (the brief says so)",
                    "r1_wing": "a wing (rule R1, round G1)",
                    "r1_wing_across_core": f"a wing across a core: {how} (rule R1, round G2)",
                    "r1_twin_flat": f"a twin flat of the same floor: {how} (rule R1, round G2)",
                    "r1_largest_kept": f"{how} (rule R1, G2 re-review)"}[rule]
            result.warnings.append(f"{level_id}: the wall union has {len(parts)} separate parts: the {len(e['own'])} "
                                   f"enclosed face(s) of {where} (room labels in them: {len(e['named'])}, "
                                   f"{f['gap_m']:.2f} m from the building) are built as rooms: {what}")
            result.part_decisions.append(_part_record(level_id, k, part, rule, "built", f, brief=e.get("brief")))
            continue
        if rule is None:                                 # not next to the building
            gap = f.get("gap_m", f["gap_main_m"])
            if e.get("core_unmatched"):
                rule = "r1_copy_beside" if gap <= reach else "r1_far_repeat"
                why = e["core_unmatched"]
            elif e["repeat"] is not None and gap <= reach:
                rule, why = "r1_copy_beside", (f"{e['repeat']}, shifted {gap:.1f} m beside it with nothing between "
                                               f"(no mirror, no core, no party wall): another drawing of this floor or "
                                               f"a variant")
            elif e["repeat"] is not None:
                rule, why = "r1_far_repeat", (f"{e['repeat']} {gap:.1f} m away (a twin flat lies within {reach:.1f} m "
                                              f"or across a core): another building, a variant or another floor")
            else:
                rule, why = "r1_far", (f"it lies {gap:.1f} m from the building (a wing lies within {reach:.1f} m or "
                                       f"across a core): another building or drawing")
        else:
            why = how
        if stack_info is not None and stack_info.get("asked") == k:
            f["stacked"] = True                          # G2 review: the small part the other levels stack on
            why = (f"{why}; the other levels stack on it ({stack_info['share']:.0%} of its area) but it holds only "
                   f"{stack_info['area_share']:.0%} of the largest part's area")
        if tie_open and k <= tie_info["tied"]:
            why = (f"{why}; it has the main part's area and no evidence tells the two apart (the main part was chosen "
                   f"by {tie_info.get('chosen_by') or 'the order read'}, undecided: which of them is this floor?)")
        result.warnings.append(f"{level_id}: {where} with {len(e['named'])} room label(s) is not built on this level: "
                               f"{why} (rule R1, G1 review)")
        result.part_decisions.append(_part_record(level_id, k, part, rule, "not_built", f, brief=e.get("brief")))
        x0, y0, x1, y1 = part.bounds
        result.unbuilt_parts.append({
            "level_id": level_id, "part": k, "parts": len(parts),
            "center": [round((x0 + x1) / 2, 3), round((y0 + y1) / 2, 3)],
            "size": [round(e["size"][0], 2), round(e["size"][1], 2)],
            # Round W1: what the part is, for leaving it out whole and keeping it as evidence (``parts_whole``)
            "rule": rule, "repeat": e["repeat"], "gap_m": round(float(f.get("gap_m", f["gap_main_m"])), 3),
            "outline": [[round(px, 4), round(py, 4)] for px, py in list(Polygon(part.exterior).exterior.coords)[:-1]],
            "bounds": [round(v, 3) for v in part.bounds], "brief": e.get("brief"),
            "labels": e["names"][:20], "why": why,
            "question": (f"The drawing of {level_id} holds another wall part, {where} ({len(e['named'])} room labels: "
                         f"{', '.join(e['names'][:6])}), that was not built: {why}. Is it part of this floor, another "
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
                 unlabelled_label: str = UNLABELLED_LABEL, face_type=None, stairs=(), stack=None, title=None,
                 part_answers=()) -> RoomResult:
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

    Round G2 (G2-0): ``stack`` (the other levels' wall footprints in this level's registered frame, or None when the
    levels are not registered to each other) picks the main part of a multi-part wall union (``stacked_main``); the
    stairs also tell a stair core between two parts (``core_between``).

    Round W1: ``part_answers`` (the brief's answers for this level's wall parts, ``parts_whole.match``) answer R1's
    question; ``result.built_outlines`` holds the filled outlines of the parts built.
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
    rings, built = union_parts_wings(parts, labels, label_points, label_fallback_points, walls, polys, result, level_id,
                                     stairs=stairs, stack=stack, title=title, part_answers=part_answers)
    result.built_outlines = [[[round(x, 4), round(y, 4)] for x, y in list(p.exterior.coords)[:-1]] for p in built]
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
