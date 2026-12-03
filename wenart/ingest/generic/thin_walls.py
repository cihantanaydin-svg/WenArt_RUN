"""Round G3, part 1 (W7, 2 Dec 2026): thin partitions the wall fill left out are walls.

What: a drawing whose walls are read from their fill (hatches, solid fills, closed outlines) can draw its partitions
as two parallel face lines without any fill (real17 L-1: the wall between the two storerooms 'DEPO a:70.00m2' and
'DEPO a:71.00m2', two lines 0.20 m apart on the wall layer, and the walls of its two WCs, two lines 0.10 m apart on
the wall and wall-cut layers). The face-pair reader (``walls.face_pair_walls``) runs only when the fill closes too few
labels, so such partitions were never read: one storeroom of 148 m2, its WCs from inferred walls or not at all.

``candidates`` finds them by geometry on any layer whose name does not refuse it (``walls.band_layer_refused``, the
notation roles, railing words): two parallel straight lines ``W7_WIDTH_M`` apart with nothing of their layer between
them (the wall-named layers are paired together: a wall's two faces may lie on the wall layer and its cut layer), or one
straight stroke drawn as wide as a wall; the stretch the walls found before do not already cover; not a stair's treads,
edge or flight, not a band of side-by-side strokes (``walls._drop_*``), not standing along other wall material (a
lining), not lying between two jambs on its own line (a threshold, a window frame); and both ends meeting wall material
or another such partition within ``W7_END_M`` (along its axis: it runs on into it; else across: a drafting gap or a cap
line to a wall beside its end, closed by a connector). Strokes inside blocks (unless on a wall layer) and dashed lines
never count.

``judge`` decides on the reading made with them: a candidate is kept only when the faces on its two sides are two
different faces that each hold a room label (``W7_FACE_MIN_M2`` or more): it parts two labelled rooms. Everything else
(a furniture outline, a shelf from wall to wall in one room, a wall of a closet nobody labelled) is left as drawn.

G3 fix round (3 Dec 2026, the review's F1, F2, F7, F8): "a label on each side" is no evidence on its own (a low parapet,
a beam, a railing round a void, a shower screen, a step, a curtain or sliding track, a floor strip, a wide bar and a
partial-height wall all have one). ``evidence`` (``judge_evidence``) asks for evidence a look-alike lacks: the labels'
area texts matching the new faces, a door on the band's own line, two rooms of their own that shared one face, or a wall
layer (``wall_layer_of``); two zones of one open space need the area texts or a door on the line; a void or gallery
side refuses it; a layer named for a
partial-height thing (``PARTIAL_HEIGHT_WORDS``) gives no candidate. A PDF's dash array counts as dashed (``dashed``),
a block holding the plan's wall fill is the plan's (``_skip_ids``), and both width bounds have the same drafting slack
(``_width_in``). ``core._thin_partitions`` pre-judges on the faces of the walls read plus the candidates before any
level read (F9).

Why: the user (2 Dec 2026, G3 queue): "W7 thin partitions are walls"; every rule general (UL600): the layer's name only
refuses, the rooms on both sides decide.

How: pure geometry (shapely), page metres; ``core.extract`` reads the level with the candidates and without them, keeps
the reading with the candidates the judge keeps, and records every candidate (``decisions`` kind ``thin_wall``).
"""
from __future__ import annotations

import dataclasses
import math
import re
from dataclasses import dataclass, field
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points, unary_union
from shapely.strtree import STRtree

RULE = "w7_thin_partition"
W7_WIDTH_M = (0.05, 0.30)       # two face lines this far apart (5 to 30 cm) ...
W7_LINE_WIDTH_M = (0.05, 0.30)  # ... or one straight stroke drawn this wide (a polyline width) ...
W7_SLACK_M = 0.002              # ... with the same drafting slack at both ends (G3 fix round, F8: the bounds were 2 mm
W7_ROUND_M = 1e-4               # wide at 5 cm and 1e-9 at 30 cm), on widths rounded to 0.1 mm (turn-independent)
W7_PIECE_MIN_M = 0.30           # an uncovered stretch of a pair this long or longer is a candidate
W7_MIN_LEN_M = 0.50             # a candidate with its ends joined is at least this long
W7_END_M = 0.20                 # an end meets wall material within this (along its axis or across: a drafting gap)
W7_COVER_SHARE = 0.5            # a stretch this much inside the walls found before is read already
W7_CROSS_SHARE = 0.8            # material met along the axis spans this share of the band's width
W7_ZONE_M = 0.30                # the end zone of a band (for a wall beside its end)
W7_RUNON_M = 0.30               # a face line running on past its partner by up to this carries the band on
W7_DOOR_GAP_M = (0.55, 1.30)    # an end facing wall material this far along its axis, with a door's swing drawn in
W7_DOOR_RADIUS = (0.75, 1.25)    # ... the gap (its radius this share of the gap, hinged at one of its ends): a door jamb
W7_DOOR_HINGE_M = 0.15           # ... the swing's centre this close to the band's end or to the far jamb
W7_SIDE_M = 0.08                # the judge looks this far beyond each long side
W7_FACE_MIN_M2 = 0.5            # each side's face holds a label and is at least this large
W7_SAMPLES = (0.2, 0.35, 0.5, 0.65, 0.8)
W7_CONFIDENCE = 0.75
W7_REFUSED_ROLES = frozenset({"furniture", "sanitary", "stair", "door", "window", "glass", "dimension", "axis",
                              "text", "site", "sill", "section", "finish", "hatch"})   # a hatch's edges are no faces
# W6 (railings and handrails) is the next part's item: a layer named for one is never read here
RAIL_WORDS = frozenset({"KORKULUK", "KUPESTE", "TIRABZAN", "RAILING", "RAILINGS", "HANDRAIL", "HANDRAILS",
                        "BALUSTRADE", "GELAENDER", "GELANDER", "GARDE-CORPS", "GARDECORPS", "BARANDILLA", "RINGHIERA"})
# G3 fix round (F1; the review's look-alikes): a layer named for a thing that is not a full-height wall never gives a
# partition, in the languages of our drawings: beams and lintels, parapets, railings and guards, ceilings and bulkheads,
# curtains and blinds, tracks, floor items (the AIA A-FLOR family: handrails, patterns, toilet cubicles), partial-height
# and overhead (the AIA modifiers PRHT and OVHD), hidden. 'PERDE' (Turkish: curtain, and the shear wall) is no word here:
# a structure layer simply gives no layer evidence (``wall_layer``)
PARTIAL_HEIGHT_WORDS = frozenset({
    "KIRIS", "KIRISLER", "HATIL", "LENTO", "BEAM", "BEAMS", "LINTEL", "LINTELS", "UNTERZUG", "UNTERZUEGE", "STURZ",
    "POUTRE", "POUTRES", "LINTEAU", "VIGA", "VIGAS", "DINTEL", "TRAVE", "TRAVI", "ARCHITRAVE",
    "PARAPET", "PARAPETS", "BRUESTUNG", "BRUSTUNG", "ALLEGE", "ANTEPECHO", "PARAPETTO", "DUVARCIK",
    "PARMAKLIK", "RAIL", "RAILS", "HRAL", "GUARD", "GUARDS", "GUARDRAIL", "GUARDRAILS", "BARRIER",
    "TAVAN", "ASMA", "CEILING", "CEILINGS", "CLNG", "BULKHEAD", "BULKHEADS", "SOFFIT", "DECKE", "ABHANGDECKE",
    "PLAFOND", "FAUX-PLAFOND", "TECHO", "CIELORRASO", "SOFFITTO", "CONTROSOFFITTO",
    "VORHANG", "RIDEAU", "RIDEAUX", "CORTINA", "CORTINAS", "TENDA", "TENDE", "STOR", "JALUZI", "BLIND", "BLINDS",
    "RAY", "RAYLAR", "TRACK", "TRACKS", "SCHIENE", "BINARIO",
    "FLOR", "FLOOR", "ZEMIN", "DOSEME", "PATT", "PATTERN",
    "PRHT", "OVHD", "OVERHEAD", "ABOVE", "UST", "HIDDEN", "GIZLI", "LOW", "HALF",
    # Turkish inflected forms (PERDE RAYI: the curtain's track)
    "KIRISI", "HATILI", "PARAPETI", "PARMAKLIGI", "KORKULUGU", "TAVANI", "RAYI", "STORU"})


@dataclass
class Band:
    """One candidate partition: a straight band in a direction frame (u along, n across; offsets o0 < o1), page
    metres, with the strokes that draw it and the connectors that join its ends to wall material beside them."""
    layer: str
    u: tuple
    n: tuple
    lo: float
    hi: float
    o0: float
    o1: float
    ids: list
    kind: str = "pair"                       # pair | line
    extra: list = field(default_factory=list)
    reason: Optional[str] = None
    ends: dict = field(default_factory=dict)
    run_lo: Optional[float] = None           # how far a face line runs on past the pair's ends
    run_hi: Optional[float] = None
    layers: tuple = ()                       # the layers of its strokes (None: a PDF's)
    wall_layer: bool = False                 # every stroke on a wall or plaster layer (``wall_layer_of``)
    door_gaps: dict = field(default_factory=dict)   # side (lo | hi) -> the door's gap at that end (``_door_end``)

    @property
    def width(self) -> float:
        return self.o1 - self.o0

    @property
    def length(self) -> float:
        return self.hi - self.lo

    def point(self, s: float, o: float) -> tuple:
        return (s * self.u[0] + o * self.n[0], s * self.u[1] + o * self.n[1])

    def rect(self, lo: Optional[float] = None, hi: Optional[float] = None) -> Polygon:
        lo, hi = (self.lo if lo is None else lo), (self.hi if hi is None else hi)
        return Polygon([self.point(lo, self.o0), self.point(hi, self.o0), self.point(hi, self.o1),
                        self.point(lo, self.o1)])

    def polygon(self):
        g = self.rect()
        if self.extra:
            g = unary_union([g] + list(self.extra))
        return g

    def line(self) -> tuple:
        m = (self.o0 + self.o1) / 2.0
        return self.point(self.lo, m), self.point(self.hi, m)


def material_of(prims: list) -> list:
    """The wall material of the primitives found before: each primitive's paths filled even-odd (a hatch with its
    islands, as the wall mask draws it), page metres (pure)."""
    out = []
    for pr in prims:
        area = None
        for poly in pr.polygons:
            g = Polygon(poly).buffer(0)
            if g.is_empty:
                continue
            area = g if area is None else area.symmetric_difference(g)
        if area is not None and not area.is_empty:
            out.extend(q for q in getattr(area, "geoms", [area]) if q.geom_type == "Polygon" and q.area > 1e-8)
    return out


def partial_height_layer(layer: Optional[str]) -> bool:
    """A layer named for a thing that is not a full-height wall (``PARTIAL_HEIGHT_WORDS``, ``RAIL_WORDS``; pure)."""
    from wenart.ingest.generic import layer_names as LN

    words = LN._words(layer or "")
    return bool(words & (PARTIAL_HEIGHT_WORDS | RAIL_WORDS))


def _refused_layer(layer: Optional[str]) -> bool:
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import walls as W

    if layer and layer.upper() in W.NEVER_PLOTTED_LAYERS:
        return True
    return bool(LN.layer_roles(layer) & W7_REFUSED_ROLES) or W.band_layer_refused(layer) or partial_height_layer(layer)


GENERIC_LAYERS = frozenset({"", "0", "-", "DEFPOINTS"})   # a layer that says nothing of what it draws
W7_CONTENT_SHARE = 0.6           # a layer whose strokes are this share of wall-fill strokes ...
W7_CONTENT_MIN = 4               # ... and at least this many draws walls by its content


def wall_layers_by_content(page, prim_ids: set) -> set:
    """The layers (upper case) that draw the plan's walls by what they hold: ``W7_CONTENT_SHARE`` of their strokes are
    strokes of the wall fill found before (at least ``W7_CONTENT_MIN``); a generic layer ("0", none) never (pure)."""
    tot: dict = {}
    hit: dict = {}
    for st in page.strokes:
        key = str(st.layer or "").upper()
        if key in GENERIC_LAYERS:
            continue
        tot[key] = tot.get(key, 0) + 1
        if st.id in prim_ids:
            hit[key] = hit.get(key, 0) + 1
    return {k for k, n in hit.items() if n >= W7_CONTENT_MIN and n >= W7_CONTENT_SHARE * tot[k]}


def wall_layer_of(layers, by_content: set = frozenset()) -> bool:
    """Whether a band is drawn like the plan's walls (G3 fix round, F1 evidence (c)): every stroke on a named layer that
    draws walls (a wall or plaster role by its name, or by its content: ``wall_layers_by_content``), none on a generic
    layer ("0", none: every PDF stroke), on a structure layer (columns and concrete walls are filled) or on a layer named
    for a thing that is not a full-height wall (pure)."""
    from wenart.ingest.generic import layer_names as LN

    if not layers:
        return False
    for layer in layers:
        key = str(layer or "").upper()
        if key in GENERIC_LAYERS or partial_height_layer(layer):
            return False
        role = LN.layer_role(layer)
        if role not in ("wall", "plaster") and key not in by_content:
            return False
    return True


def _width_in(d: float, bounds: tuple) -> bool:
    """``d`` within ``bounds`` with ``W7_SLACK_M`` at both ends, on ``d`` rounded to ``W7_ROUND_M`` (pure)."""
    q = round(d / W7_ROUND_M) * W7_ROUND_M
    return bounds[0] - W7_SLACK_M - 1e-12 <= q <= bounds[1] + W7_SLACK_M + 1e-12


def _pairs(lines: list, layer: str, u: tuple, n: tuple) -> list:
    """``walls._pairs_of`` with this rule's widths: two parallel face lines ``W7_WIDTH_M`` apart, no line of the group
    between them, over their common stretch."""
    from wenart.ingest.generic import walls as W

    out = []
    for i, a in enumerate(lines):
        for j in range(i + 1, len(lines)):
            b = lines[j]
            d = b.off - a.off
            if d > W7_WIDTH_M[1] + W7_SLACK_M + W7_ROUND_M:
                break
            if not _width_in(d, W7_WIDTH_M):
                continue
            lo, hi = max(a.s0, b.s0), min(a.s1, b.s1)
            if hi - lo < W.PAIR_MIN_M:
                continue
            between = [(c.s0, c.s1) for c in lines[i + 1:j]
                       if a.off + W.PAIR_SAME_M < c.off < b.off - W.PAIR_SAME_M and c.s1 > lo and c.s0 < hi]
            for x, y in W._subtract(lo, hi, between):
                if y - x >= W.PAIR_MIN_M:
                    out.append(W._Pair(layer, u, n, x, y, (a, b)))
    return out


def _skip_ids(page, prim_ids: set, dimension_ids) -> set:
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import walls as W

    skip = set(prim_ids)
    # the dimension finder's strokes count only on a dimension layer (as for the face pairs: its "two parallel lines
    # around a number" also takes a wall face beside a stair's tread numbers, real17 L-1)
    dims = set(dimension_ids or ())
    by_layer: dict = {}
    for st in page.strokes:
        by_layer.setdefault(W._layer_key(st), []).append(st.id)
    for ids in by_layer.values():
        hit = dims.intersection(ids)
        if hit and len(hit) >= W.DIMENSION_LAYER_SHARE * len(ids):
            skip |= hit
    # G3 fix round (F7): a stroke inside a block counts when its block instance is the plan's (it holds wall fill: a
    # plan inserted as one block, a bound xref); a furniture or symbol block holds none
    plan_blocks = {W._ring_group(i) for i in prim_ids if "/" in str(i)}
    for st in page.strokes:
        if st.id in skip:
            continue
        in_block = bool(getattr(st, "block", None)) and not LN.draws_walls(st.layer) \
            and W._ring_group(str(st.id)) not in plan_blocks
        if _refused_layer(st.layer) or dashed(st) or in_block or hatch_boundary(st):
            skip.add(st.id)
    return skip


def dashed(st) -> bool:
    """A stroke drawn dashed: a CAD linetype (``walls.dashed_stroke``) or a PDF dash array (``Stroke.dash``, G3 fix round
    F2: a plotter draws a beam or an overhead line dashed by its dash array; pure)."""
    from wenart.ingest.generic import walls as W

    if W.dashed_stroke(st):
        return True
    dash = getattr(st, "dash", None)
    return bool(dash) and any(float(v) > 0 for v in dash)


def hatch_boundary(st) -> bool:
    """A boundary path of a DXF HATCH (the reader ids them ``HATCH:<handle>#<path>``): the edge of a fill, never a face
    line without fill (real13: a threshold's and a floor's hatch outlines, 0.8 m strips across a door and a passage, were
    paired into thin bands); whether that fill is wall material the wall reader has decided."""
    sid = str(getattr(st, "id", "") or "")
    return "#" in sid and sid.split(":", 1)[0].upper() == "HATCH"


def _uncovered(band: Band, material) -> list:
    """The stretches of ``band`` the material does not cover, each a band of its own (``W7_PIECE_MIN_M`` or longer and
    filling its full width)."""
    if material is None or material.is_empty:
        return [band]
    rect = band.rect()
    if not rect.intersects(material):
        return [band]
    rest = rect.difference(material)
    out = []
    for g in getattr(rest, "geoms", [rest]):
        if g.is_empty or g.geom_type != "Polygon":
            continue
        sv = [q[0] * band.u[0] + q[1] * band.u[1] for q in g.exterior.coords]
        a, b = max(min(sv), band.lo), min(max(sv), band.hi)
        if b - a < W7_PIECE_MIN_M or g.area < 0.8 * band.width * (b - a):
            continue
        out.append(dataclasses.replace(band, lo=a, hi=b, extra=[], ends={},
                                       run_lo=band.run_lo if a <= band.lo + 1e-6 else a,
                                       run_hi=band.run_hi if b >= band.hi - 1e-6 else b))
    return out


def candidates(page, units_to_m: float, prims: list, dimension_ids=frozenset(), labels=None) -> tuple[list, list]:
    """``(bands, refused)``: the candidate partitions of a page (the module docstring) and the bands refused with their
    reason (for the record). ``prims``: the wall primitives found before (``walls.wall_primitives``); ``labels``: the
    room-label anchors (page metres; read from the page when None). Pure."""
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import walls as W

    if str(getattr(page, "source_kind", "") or "").startswith("raster") or getattr(page, "wall_mask", None) is not None:
        return [], []
    s = float(units_to_m)
    geoms = material_of(prims)
    if not geoms:
        return [], []                       # no wall found before: nothing a partition could run between
    if labels is None:
        labels = [b.anchor for b in W._labels_m(page, s)]
    if len(labels) < 2:
        return [], []                       # a partition parts labelled rooms: one label parts nothing
    material = unary_union(geoms)
    prim_ids = {i for p in prims for i in p.stroke_ids}
    skip = _skip_ids(page, prim_ids, dimension_ids)
    by_content = wall_layers_by_content(page, prim_ids)
    by_layer = W._straight_pieces(page, s, skip)
    layer_of = {st.id: W._layer_key(st) for st in page.strokes}
    stroke_layer = {st.id: st.layer for st in page.strokes}
    groups: dict = {}
    for layer, pieces in by_layer.items():
        key = "wall layers" if LN.draws_walls(layer) else layer
        groups.setdefault(key, []).extend(pieces)
    tread_like = [(a, b) for pcs in by_layer.values() for _sid, a, b in pcs if 0.1 <= math.dist(a, b) <= 2.0]
    raw: list = []
    for key, pieces in groups.items():
        for u, n, group in W._direction_groups(pieces):
            lines = W._merge_lines(group, u, n)
            found = W._drop_tread_runs(_pairs(lines, key, u, n))
            found = W._drop_wide_bands(found)
            across = [(a, b) for a, b in tread_like
                      if abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) < 0.1 * math.dist(a, b)]
            if any(p.width >= W.FLIGHT_PAIR_MIN_W for p in found):
                found = W._drop_flight_pairs(found, [LineString([a, b]) for a, b in across])
            if any(p.width <= W.STAIR_EDGE_MAX_W for p in found):
                found, _edges = W._drop_stair_edge_pairs(found, across)
            for p in found:
                l0, l1 = p.lines
                run_lo = max(min(l0.s0, l1.s0), p.lo - W7_RUNON_M)
                run_hi = min(max(l0.s1, l1.s1), p.hi + W7_RUNON_M)
                ids = p.ids()
                named = "+".join(sorted({str(layer_of.get(i) or "-") for i in ids})) if key == "wall layers" else key
                lays = tuple(sorted({str(stroke_layer.get(i)) for i in ids if i in stroke_layer}))
                raw.append(Band(named, p.u, p.n, p.lo, p.hi, l0.off, l1.off, ids, run_lo=run_lo, run_hi=run_hi,
                                layers=lays, wall_layer=wall_layer_of([stroke_layer.get(i) for i in ids], by_content)))
    # one straight stroke drawn as wide as a wall (a CAD polyline's width, geometric; a PDF's line width is a pen's)
    cad = str(getattr(page, "source_kind", "") or "").startswith("dxf")
    for st in page.strokes if cad else ():
        if st.id in skip or st.arc is not None or st.fill is not None or len(st.pts) != 2:
            continue
        w = float(getattr(st, "width", 0.0) or 0.0) * s
        if not _width_in(w, W7_LINE_WIDTH_M):
            continue
        (ax, ay), (bx, by) = [(x * s, y * s) for x, y in st.pts]
        L = math.hypot(bx - ax, by - ay)
        if L < W7_PIECE_MIN_M:
            continue
        u = ((bx - ax) / L, (by - ay) / L)
        n = (-u[1], u[0])
        off = ax * n[0] + ay * n[1]
        s0, s1 = sorted((ax * u[0] + ay * u[1], bx * u[0] + by * u[1]))
        raw.append(Band(st.layer or "-", u, n, s0, s1, off - w / 2.0, off + w / 2.0, [st.id], kind="line",
                        layers=(str(st.layer),), wall_layer=wall_layer_of([st.layer], by_content)))
    refused: list = []
    bands: list = []
    for b in raw:
        if b.length < W7_PIECE_MIN_M:
            continue
        if b.rect().intersection(material).area >= W7_COVER_SHARE * b.rect().area:
            continue                        # read already (the faces of a filled wall)
        bands.extend(_uncovered(b, material))
    bands = _dedupe(bands)
    for b in bands:
        why = W.band_not_wall(b.rect(), material, None)
        if why in ("w1_along_material", "w1_between_jambs", "w1_inside_material"):
            b.reason = {"w1_along_material": "w7_along_material", "w1_between_jambs": "w7_between_jambs",
                        "w1_inside_material": "w7_inside_material"}[why]
    refused.extend(b for b in bands if b.reason)
    bands = [b for b in bands if not b.reason]
    arcs = []
    for st in page.strokes:
        if st.arc is not None and st.arc.get("center") is not None and st.arc.get("radius"):
            (cx, cy), r = st.arc["center"], float(st.arc["radius"])
            arcs.append(((float(cx) * s, float(cy) * s), r * s))
    bands, free = _join_ends(bands, material, arcs)
    refused.extend(free)
    for b in bands:
        if b.length < W7_MIN_LEN_M:
            b.reason = "w7_short"
    refused.extend(b for b in bands if b.reason)
    return [b for b in bands if not b.reason], refused


def _dedupe(bands: list) -> list:
    """Of two candidates that lie mostly on each other (the same partition found on two layers), the longer."""
    out: list = []
    for b in sorted(bands, key=lambda q: -q.length * q.width):
        r = b.rect()
        if any(r.intersection(o.rect()).area >= 0.5 * r.area for o in out):
            continue
        out.append(b)
    return out


def _end_hit(b: Band, side: int, others: list, bands: list = ()) -> Optional[tuple]:
    """How the end of ``b`` on ``side`` (-1 lo, +1 hi) meets wall material (``others``: polygons): ``("axis", s)`` it
    runs on to ``s`` along its axis (into material, or to the far face of a perpendicular candidate of ``bands`` whose
    line it meets within ``W7_END_M``: an L corner whose corner square neither pair draws); ``("across", connector)``
    material beside its end within ``W7_END_M``; None."""
    end = b.lo if side < 0 else b.hi
    probe = b.rect(end - W7_END_M, end) if side < 0 else b.rect(end, end + W7_END_M)
    best = None
    for ob in bands:
        if ob is b or abs(b.u[0] * ob.u[0] + b.u[1] * ob.u[1]) > 0.17:
            continue                        # (the corner of two pairs about square to each other)
        cut = probe.intersection(ob.rect(ob.lo - W7_END_M, ob.hi + W7_END_M))
        if cut.is_empty or cut.area < 0.5 * b.width * ob.width:
            continue
        sv = [q[0] * b.u[0] + q[1] * b.u[1] for part in getattr(cut, "geoms", [cut]) if part.geom_type == "Polygon"
              for q in part.exterior.coords]
        if not sv:
            continue
        near, far = (max(sv), min(sv)) if side < 0 else (min(sv), max(sv))
        if best is None or (near > best[0] if side < 0 else near < best[0]):
            best = (near, far)
    for g in others:
        if not g.intersects(probe):
            continue
        cut = g.intersection(probe)
        if cut.is_empty or cut.area <= 1e-6:
            continue
        pts = [q for part in getattr(cut, "geoms", [cut]) if part.geom_type == "Polygon"
               for q in part.exterior.coords]
        if not pts:
            continue
        ov = [q[0] * b.n[0] + q[1] * b.n[1] for q in pts]
        if max(ov) - min(ov) < W7_CROSS_SHARE * b.width:
            continue
        sv = [q[0] * b.u[0] + q[1] * b.u[1] for q in pts]
        near, far = (max(sv), min(sv)) if side < 0 else (min(sv), max(sv))
        # into the material it meets: up to its far side when that lies within the probe (a partition's corner), else
        # 2 cm in (a thick wall)
        inner = end - W7_END_M if side < 0 else end + W7_END_M
        to = far if abs(far - inner) > 1e-6 else near + side * 0.02
        if best is None or (near > best[0] if side < 0 else near < best[0]):
            best = (near, to)
    if best is not None:
        return ("axis", best[1])
    hit = _across(b, side, others, b.lo, b.hi)
    if hit is not None:
        return ("across", hit[1])
    # a face line running on past its partner (a corner or cap drawn by one line, real17 L-1's partition at the lift):
    # the band runs on with it, then meets what lies beside that end
    run = b.run_lo if side < 0 else b.run_hi
    if run is not None and abs(run - end) > 1e-6:
        hit = _across(b, side, others, run if side < 0 else b.lo, b.hi if side < 0 else run)
        if hit is not None:
            return ("runon", (run, hit[1]))
    return None


def _across(b: Band, side: int, others: list, lo_s: float, hi_s: float) -> Optional[tuple]:
    """``(distance, connector or None)``: wall material beside the end zone of ``b`` (spanning ``lo_s``..``hi_s``) on
    ``side`` within ``W7_END_M``, joined by a connector across the gap that spans what the two share; None."""
    zl = min(W7_ZONE_M, (hi_s - lo_s) / 3.0)
    zone = b.rect(lo_s, lo_s + zl) if side < 0 else b.rect(hi_s - zl, hi_s)
    reach = zone.buffer(W7_END_M, join_style=2)
    choice = None
    for g in others:
        if not g.intersects(reach):
            continue
        a, c = nearest_points(zone, g)
        d = a.distance(c)
        if d > W7_END_M:
            continue
        if d <= 1e-6:
            return (0.0, None)
        if choice is None or d < choice[0]:
            choice = (d, (a, c, g))
    if choice is None:
        return None
    a, c, g = choice[1]
    dx, dy = (c.x - a.x) / choice[0], (c.y - a.y) / choice[0]
    px, py = -dy, dx
    za = [q[0] * px + q[1] * py for q in zone.exterior.coords]
    ga = [q[0] * px + q[1] * py for q in (g.exterior.coords if g.geom_type == "Polygon" else
                                          [q for part in getattr(g, "geoms", []) for q in part.exterior.coords])]
    lo, hi = max(min(za), min(ga)), min(max(za), max(ga))
    if hi - lo < 0.5 * min(b.width, max(za) - min(za)):
        return None
    t0 = a.x * dx + a.y * dy - 0.01
    t1 = c.x * dx + c.y * dy + 0.01

    def P(t, q):
        return (t * dx + q * px, t * dy + q * py)
    return (choice[0], Polygon([P(t0, lo), P(t1, lo), P(t1, hi), P(t0, hi)]))


def _door_end(b: Band, side: int, others: list, arcs: list) -> Optional[float]:
    """The door's gap when the end of ``b`` on ``side`` is a door's jamb: wall material (or another candidate) across its
    axis ``W7_DOOR_GAP_M`` along it, and a door's swing drawn in that gap (an arc of ``W7_DOOR_RADIUS`` of the gap, its
    centre within ``W7_DOOR_HINGE_M`` of the band's end or of the far jamb). A partition ending at a door is a wall.
    None otherwise."""
    if not arcs:
        return None
    end = b.lo if side < 0 else b.hi
    far = b.rect(end - W7_DOOR_GAP_M[1], end) if side < 0 else b.rect(end, end + W7_DOOR_GAP_M[1])
    near = None
    for g in others:
        if not g.intersects(far):
            continue
        cut = g.intersection(far)
        pts = [q for part in getattr(cut, "geoms", [cut]) if part.geom_type == "Polygon" for q in part.exterior.coords]
        if not pts:
            continue
        ov = [q[0] * b.n[0] + q[1] * b.n[1] for q in pts]
        if max(ov) - min(ov) < W7_CROSS_SHARE * b.width:
            continue
        sv = [q[0] * b.u[0] + q[1] * b.u[1] for q in pts]
        d = (end - max(sv)) if side < 0 else (min(sv) - end)
        if d >= 0 and (near is None or d < near):
            near = d
    if near is None or not (W7_DOOR_GAP_M[0] <= near <= W7_DOOR_GAP_M[1]):
        return None
    m = (b.o0 + b.o1) / 2.0
    jambs = [b.point(end, m), b.point(end + side * near, m)]
    for (cx, cy), r in arcs:
        if not (W7_DOOR_RADIUS[0] * near <= r <= W7_DOOR_RADIUS[1] * near):
            continue
        if any(math.hypot(cx - jx, cy - jy) <= W7_DOOR_HINGE_M + b.width for jx, jy in jambs):
            return near
    return None


def _join_ends(bands: list, material, arcs: list = ()) -> tuple[list, list]:
    """Every band's two ends met (``_end_hit``) against the walls found before and the other bands still standing, to a
    fixed point: a band with a free end is refused (``w7_free_end``); the others run on to what they meet (or take
    the connector). Returns ``(kept, refused)``."""
    parts = [g for g in getattr(material, "geoms", [material]) if g.geom_type == "Polygon"]
    alive = list(bands)
    refused: list = []
    for _ in range(6):
        polys = [b.rect() for b in alive]
        changed = False
        for k, b in enumerate(alive):
            if b.reason:
                continue
            others = parts + [p for j, p in enumerate(polys) if j != k and not alive[j].reason]
            peers = [q for j, q in enumerate(alive) if j != k and not q.reason]
            for side in (-1, 1):
                if _end_hit(b, side, others, peers) is None and _door_end(b, side, others, arcs) is None:
                    b.reason = "w7_free_end"
                    changed = True
                    break
        if not changed:
            break
        refused.extend(b for b in alive if b.reason)
        alive = [b for b in alive if not b.reason]
    out = []
    polys = [b.rect() for b in alive]
    for k, b in enumerate(alive):
        others = parts + [p for j, p in enumerate(polys) if j != k]
        peers = [q for j, q in enumerate(alive) if j != k]
        lo, hi, extra, ends, gaps = b.lo, b.hi, [], {}, {}
        for side in (-1, 1):
            hit = _end_hit(b, side, others, peers)
            if hit is None:                 # a door's jamb (``_door_end``): the band stops at the door
                ends["lo" if side < 0 else "hi"] = "door"
                gaps["lo" if side < 0 else "hi"] = _door_end(b, side, others, arcs) or W7_DOOR_GAP_M[0]
                continue
            how, val = hit
            ends["lo" if side < 0 else "hi"] = how
            if how == "runon":
                run, val = val
                if side < 0:
                    lo = min(lo, run)
                else:
                    hi = max(hi, run)
            if how == "axis":
                if side < 0:
                    lo = min(lo, val)
                else:
                    hi = max(hi, val)
            elif val is not None:
                extra.append(val)
        out.append(dataclasses.replace(b, lo=lo, hi=hi, extra=extra, ends=ends, door_gaps=gaps))
    return out, refused


def prims_of(bands: list, file_note: str = "") -> list:
    """The candidates as wall primitives (face-pair kind: their faces are snap targets) for the wall mask."""
    from wenart.ingest.generic import walls as W

    out = []
    for b in bands:
        g = b.polygon()
        parts = [q for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" and q.area > 1e-8]
        for q in parts:
            ring = list(q.exterior.coords)
            edges = [(ring[i], ring[i + 1]) for i in range(len(ring) - 1)]
            note = (f"rule W7 (round G3): a thin partition drawn as {'one wide stroke' if b.kind == 'line' else 'two face lines'}"
                    f" {b.width:.2f} m apart on '{b.layer}', not filled, between walls (its ends: "
                    f"{', '.join(f'{k} {v}' for k, v in sorted(b.ends.items())) or '-'}), parting two labelled rooms"
                    + (f"; {file_note}" if file_note else ""))
            out.append(W.WallPrim(kind="face_pair", entity="w7:" + "+".join(b.ids[:6]), stroke_ids=list(b.ids),
                                  method="vector", confidence=W7_CONFIDENCE, polygons=[ring[:-1]], layer=b.layer,
                                  faces=edges, note=note))
    return out


def _rect_item(poly, file_rel: str, page_no, s: float, entity: str, layer: str, note: str, confidence: float):
    """A wall item (page metres; box in page units) between the midpoints of the short sides of a polygon's minimum
    rectangle, as thick as the rectangle is wide; None for a degenerate one."""
    from wenart import building as B
    from wenart.ingest.model import WallItem

    rect = poly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return None
    c = list(rect.exterior.coords)[:4]
    sides = [(c[i], c[(i + 1) % 4]) for i in range(4)]
    k = 0 if math.dist(*sides[0]) <= math.dist(*sides[1]) else 1      # sides k and k + 2 are the short ones
    t = math.dist(*sides[k])
    if t <= 1e-6:
        return None
    mid = [((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0) for a, b in (sides[k], sides[k + 2])]
    xs = [q[0] for q in c]
    ys = [q[1] for q in c]
    box = [round(min(xs) / s, 3), round(min(ys) / s, 3), round(max(xs) / s, 3), round(max(ys) / s, 3)]
    ev = B.evidence(file_rel, "vector", confidence, page=page_no, entity=entity, layer=layer, rule=RULE)
    ev["note"] = note
    return WallItem(start=(round(mid[0][0], 4), round(mid[0][1], 4)), end=(round(mid[1][0], 4), round(mid[1][1], 4)),
                    thickness=round(t, 4), box=box, entity=entity, evidence=ev)


def wall_items(bands: list, file_rel: str, page_no, s: float) -> list:
    """The candidates as wall items of their own (page metres), beside the walls read (which stay as they are): each
    band from end to end with its drawn thickness, and each connector a short wall of the band's thickness."""
    out = []
    for b in bands:
        (ax, ay), (bx, by) = b.line()
        entity = "w7:" + "+".join(b.ids[:6])
        note = (f"rule W7 (round G3): a thin partition drawn as {'one wide stroke' if b.kind == 'line' else 'two face lines'}"
                f" {b.width:.2f} m apart on '{b.layer}', not filled, between walls (its ends: "
                f"{', '.join(f'{k} {v}' for k, v in sorted(b.ends.items())) or '-'}), parting two labelled rooms")
        from wenart import building as B
        from wenart.ingest.model import WallItem
        xs = [q[0] for q in b.rect().exterior.coords]
        ys = [q[1] for q in b.rect().exterior.coords]
        ev = B.evidence(file_rel, "vector", W7_CONFIDENCE, page=page_no, entity=entity, layer=b.layer, rule=RULE)
        ev["note"] = note
        out.append(WallItem(start=(round(ax, 4), round(ay, 4)), end=(round(bx, 4), round(by, 4)),
                            thickness=round(b.width, 4),
                            box=[round(min(xs) / s, 3), round(min(ys) / s, 3), round(max(xs) / s, 3),
                                 round(max(ys) / s, 3)], entity=entity, evidence=ev))
        for q in b.extra:
            w = _rect_item(q, file_rel, page_no, s, entity + ":join", b.layer, note + "; the join to the wall beside its end",
                           W7_CONFIDENCE)
            if w is not None:
                out.append(w)
    return out


def _face_of(pt, faces: list, tree) -> Optional[int]:
    p = Point(pt)
    for k in tree.query(p):
        if faces[int(k)].contains(p):
            return int(k)
    return None


def sides(b: Band, faces: list, anchors: list) -> list:
    """Per sample along ``b``: ``(face on the o0 side, face on the o1 side)`` (indices into ``faces`` or None)."""
    if not faces:
        return []
    tree = STRtree(faces)
    out = []
    for t in W7_SAMPLES:
        sv = b.lo + t * (b.hi - b.lo)
        out.append((_face_of(b.point(sv, b.o0 - W7_SIDE_M), faces, tree),
                    _face_of(b.point(sv, b.o1 + W7_SIDE_M), faces, tree)))
    return out


def judge(bands: list, faces: list, anchors: list) -> tuple[list, list]:
    """``(kept, refused)``: a band is kept when at some sample its two sides lie in two different faces that each hold
    a room label and are ``W7_FACE_MIN_M2`` or larger (the reading made with the bands, ``faces`` its faces, ``anchors``
    the room labels; pure). A refused band gets its reason."""
    labelled: set = set()
    if faces:
        tree = STRtree(faces)
        for a in anchors:
            k = _face_of(a, faces, tree)
            if k is not None:
                labelled.add(k)
    kept, refused = [], []
    for b in bands:
        ok = False
        for f0, f1 in sides(b, faces, anchors):
            if f0 is None or f1 is None or f0 == f1:
                continue
            if f0 in labelled and f1 in labelled and min(faces[f0].area, faces[f1].area) >= W7_FACE_MIN_M2:
                ok = True
                break
        if ok:
            kept.append(b)
        else:
            refused.append(dataclasses.replace(b, reason="w7_no_labelled_rooms_apart"))
    return kept, refused


# G3 fix round (F1, the review's look-alikes: a low parapet, a beam, a railing round a void, a shower screen, a step, a
# curtain or sliding track, a floor strip, a wide bar, a partial-height wall all have "a label on each side"): a band
# that parts two labelled faces is a wall only with evidence a look-alike lacks (``evidence``)
ZONE_TYPES = frozenset({"living", "dining", "kitchen", "hall"})    # zones of one open space
SHOWER_WORDS = frozenset({"dus", "shower"})                          # a shower: a part of its bathroom
ZONE_WORD_STARTS = ("yemek",)    # Turkish 'yemek' (dining: YEMEK ODASI, YEMEK ALANI) is no room keyword of its own
W7_AREA_SHARE = 0.04             # a face matches its label's area text within this share ...
W7_AREA_MIN_M2 = 0.25            # ... or this (drawing rounding)
W7_REACH_M = 0.10                # an opening belongs to a face within this of its edge (beyond its wall's half thickness)
W7_DOOR_ALONG_M = 1.40           # a door on a band's line: within this of its ends along its axis ...
W7_DOOR_ACROSS_M = 0.05          # ... and within the band's half width and this across it


def label_role(block) -> str:
    """``void`` (a void or gallery over the floor below: its edge is a railing), ``zone`` (a zone of one open space:
    living, dining, kitchen, hall, entrance; a shower in its bathroom) or ``room`` (pure)."""
    from wenart import building as B

    name = str(getattr(block, "name", None) or "")
    if B.is_void_label(name):
        return "void"
    turkish, english = B.room_keyword_hits(name)
    words = {k for k, _t in list(turkish) + list(english)}
    if words and words <= SHOWER_WORDS:
        return "zone"
    rt = getattr(block, "room_type", None) or B.room_type_for(name)
    if rt in ZONE_TYPES:
        return "zone"
    folded = B.fold_ascii(name).lower()
    if rt in ("other", "unknown", None) and any(re.search(rf"(?<![a-z]){w}", folded) for w in ZONE_WORD_STARTS):
        return "zone"
    return "room"


def _face_role(blocks: list) -> str:
    """A face's role: ``void`` when it holds a void's label, ``zone`` when it holds the label of a zone of an open space
    (a face holding a living room's or a kitchen's label is part of an open space, whatever else the reading merged
    into it: the style bench's low wall between a living room and a face holding a kitchen, a balcony and a bathroom),
    else ``room`` (pure)."""
    roles = {label_role(b) for b in blocks}
    if "void" in roles:
        return "void"
    return "zone" if "zone" in roles else "room"


def _area_match(area: float, text_m2: Optional[float]) -> bool:
    return text_m2 is not None and abs(area - float(text_m2)) <= max(W7_AREA_SHARE * float(text_m2), W7_AREA_MIN_M2)


def _openings_at(face, openings: list, walls: list, marks: list = ()) -> bool:
    """Whether a door or an opening (a passage, a separator) stands on ``face``'s edge, or one of ``marks`` (the door
    gaps at the bands' jambs, before the gap reader reads them) (pure)."""
    ring = face.exterior
    for o in openings or ():
        if getattr(o, "kind", None) not in ("door", "opening"):
            continue
        if ring.distance(Point(o.center)) <= _host_thickness(o, walls) / 2.0 + W7_REACH_M:
            return True
    return any(ring.distance(Point(m)) <= W7_REACH_M + 0.15 for m in marks)


def _door_on_line(b: Band, openings: list) -> bool:
    """A door read on the band's own line (in a gap of it, or at one of its jambs) (pure)."""
    mid = (b.o0 + b.o1) / 2.0
    for o in openings or ():
        if getattr(o, "kind", None) != "door" or getattr(o, "virtual", False):
            continue
        r = math.radians(float(getattr(o, "rotation_deg", 0.0) or 0.0))
        if abs(math.cos(r) * b.u[0] + math.sin(r) * b.u[1]) < 0.95:
            continue
        cs = o.center[0] * b.u[0] + o.center[1] * b.u[1]
        co = o.center[0] * b.n[0] + o.center[1] * b.n[1]
        if abs(co - mid) <= b.width / 2.0 + W7_DOOR_ACROSS_M and b.lo - W7_DOOR_ALONG_M <= cs <= b.hi + W7_DOOR_ALONG_M:
            return True
    return False


def evidence(b: Band, faces1: list, faces0: list, blocks: list, openings: list, walls: list,
             marks: list = (), prejudge: bool = False) -> tuple[bool, str, dict]:
    """``(keep, reason, features)``: whether a band that parts two labelled faces of the reading with it (``faces1``;
    ``faces0`` the reading without it; ``blocks`` the room labels, ``openings`` and ``walls`` the reading's) is a wall
    (G3 fix round, F1). Refused: a void or gallery on either side (its edge is a railing). Evidence (any of):
    (a) ``area``: each side's area text matches its new face and at least one did not match the face before;
    (d) ``door``: a door on the band's own line (in its gap or at its jamb; ``prejudge``: a door's jamb at its end);
    (e) ``rooms``: both sides rooms of their own (not zones of one open space) whose labels shared one face before;
    (c) ``layer``: drawn like the plan's walls (``wall_layer_of``).
    Two zones of one open space (living, dining, kitchen, hall; a shower in its bathroom) need (a) or (d) (``reach``,
    each new face having its own door or opening, is recorded, not evidence). Pure."""
    feats: dict = {}
    if not faces1:
        return False, "w7_no_labelled_rooms_apart", feats
    tree = STRtree(faces1)
    labels = [k for k in blocks if not getattr(k, "exterior", False)]
    held: dict = {}
    for k in labels:
        f = _face_of(k.anchor, faces1, tree)
        if f is not None:
            held.setdefault(f, []).append(k)
    pick = None
    for t, (f0, f1) in zip(W7_SAMPLES, sides(b, faces1, [])):
        if f0 is None or f1 is None or f0 == f1 or f0 not in held or f1 not in held:
            continue
        if min(faces1[f0].area, faces1[f1].area) >= W7_FACE_MIN_M2:
            pick = (t, f0, f1)
            break
    if pick is None:
        return False, "w7_no_labelled_rooms_apart", feats
    t, f0, f1 = pick
    r0, r1 = _face_role(held[f0]), _face_role(held[f1])
    feats.update(role_a=r0, role_b=r1)
    if "void" in (r0, r1):
        return False, "w7_void_edge", feats
    sv = b.lo + t * (b.hi - b.lo)
    before = None
    if faces0:
        tree0 = STRtree(faces0)
        before = _face_of(b.point(sv, (b.o0 + b.o1) / 2.0), faces0, tree0)
        if before is None:
            before = _face_of(b.point(sv, b.o0 - W7_SIDE_M), faces0, tree0)
    unsplit = faces0[before] if before is not None else None
    # (a) the area texts
    texts = [(faces1[f], [k.area_m2 for k in held[f] if getattr(k, "area_m2", None)]) for f in (f0, f1)]
    e_area = any(a for _f, a in texts) and all(not a or any(_area_match(f.area, x) for x in a) for f, a in texts) \
        and unsplit is not None and any(a and not any(_area_match(unsplit.area, x) for x in a) for _f, a in texts)
    # (d) a door on its line
    e_door = bool(b.door_gaps) if prejudge else _door_on_line(b, openings)
    # (e) two rooms of their own that shared one face before
    e_rooms = r0 == r1 == "room" and unsplit is not None and any(unsplit.contains(Point(k.anchor)) for k in held[f0]) \
        and any(unsplit.contains(Point(k.anchor)) for k in held[f1])
    e_layer = bool(b.wall_layer)
    e_reach = all(_openings_at(faces1[f], openings, walls, marks) for f in (f0, f1))
    zones = r0 == r1 == "zone"
    feats.update(e_area=e_area, e_door=e_door, e_rooms=e_rooms, e_layer=e_layer, e_reach=e_reach, zone_pair=zones)
    if zones:
        # two zones of one open space: only the area texts or a door on the line (a wall layer and a door of each face's
        # own is no evidence there: the bench's low walls drawn on the wall layer, wall to wall across a living room,
        # had both; G3 fix round)
        ok = e_area or e_door
    else:
        ok = e_area or e_door or e_rooms or e_layer
    return ok, (None if ok else "w7_no_evidence"), feats


def judge_evidence(bands: list, faces1: list, faces0: list, blocks: list, openings: list, walls: list,
                   marks: list = (), prejudge: bool = False) -> tuple[list, list]:
    """``(kept, refused)`` by ``evidence``; each band carries its features (``feats``) (pure)."""
    kept, refused = [], []
    for b in bands:
        ok, why, feats = evidence(b, faces1, faces0, blocks, openings, walls, marks, prejudge)
        nb = dataclasses.replace(b, reason=None if ok else why)
        nb.feats = feats
        (kept if ok else refused).append(nb)
    return kept, refused


def door_closers(bands: list, file_rel: str, page_no, s: float) -> tuple[list, list]:
    """``(walls, marks)``: for the pre-judge, a wall item across each door gap at a band's jamb (it stands for the door
    the gap reader reads there) and the gap's centre (pure)."""
    from wenart import building as B
    from wenart.ingest.model import WallItem

    walls, marks = [], []
    m = None
    for b in bands:
        m = (b.o0 + b.o1) / 2.0
        for side, gap in (b.door_gaps or {}).items():
            end, sign = (b.lo, -1.0) if side == "lo" else (b.hi, 1.0)
            a, c = b.point(end, m), b.point(end + sign * float(gap), m)
            marks.append(((a[0] + c[0]) / 2.0, (a[1] + c[1]) / 2.0))
            ev = B.evidence(file_rel, "vector", W7_CONFIDENCE, page=page_no, entity="w7:door", rule=RULE)
            walls.append(WallItem(start=(round(a[0], 4), round(a[1], 4)), end=(round(c[0], 4), round(c[1], 4)),
                                  thickness=round(b.width, 4), box=[0.0, 0.0, 0.0, 0.0], entity="w7:door", evidence=ev))
    return walls, marks


W7_GROUP_M = 0.25                # two bands within this of each other are one group (refused or kept together)


def groups(bands: list) -> list:
    """The bands in connected groups (rectangles within ``W7_GROUP_M``), larger groups first, each in input order
    (pure)."""
    n = len(bands)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    rects = [b.polygon() for b in bands]
    for i in range(n):
        for j in range(i + 1, n):
            if rects[i].distance(rects[j]) <= W7_GROUP_M:
                parent[find(i)] = find(j)
    out: dict = {}
    for i in range(n):
        out.setdefault(find(i), []).append(i)
    return [[bands[i] for i in g] for g in sorted(out.values(), key=lambda g: (-len(g), min(g)))]


def record(decisions, b: Band, answer: str, rule: str, feats: Optional[dict] = None) -> None:
    """One ``thin_wall`` record per candidate considered (the Milestone 14 decision log)."""
    if decisions is None:
        return
    from wenart.ingest.generic import decisions as DEC

    (ax, ay), (bx, by) = b.line()
    c = ((ax + bx) / 2.0, (ay + by) / 2.0)
    f = {"width": b.width, "length": b.length, "kind_line": b.kind == "line", "connectors": len(b.extra)}
    f.update({k: v for k, v in (getattr(b, "feats", None) or {}).items() if isinstance(v, (bool, int, float))})
    f.update(feats or {})
    decisions.add_fill({"kind": DEC.KIND_THIN, "id": "w7:" + "+".join(b.ids[:6]), "layer": b.layer, "rule": rule,
                        "rule_answer": answer, "rule_confidence": DEC.rule_confidence(rule), "final_answer": None,
                        "decided_by": DEC.DECIDED_RULE, "features": {k: DEC._num(v) for k, v in f.items()},
                        "place_page": [round(c[0], 4), round(c[1], 4)],
                        "line_page": [[round(ax, 4), round(ay, 4)], [round(bx, 4), round(by, 4)]]})


W7_OPENING_REACH_M = 0.05        # a candidate within this of the strip an opening's wall draws across its gap ...
W7_OPENING_WALL_M = 0.20         # ... (that wall's thickness; this when no wall read passes the opening's centre)


def _host_thickness(o, walls) -> float:
    """The thickness of the thickest wall read whose centre line passes ``o``'s centre within its half thickness."""
    c = Point(o.center)
    best = 0.0
    for w in walls or ():
        t = float(getattr(w, "thickness", 0.0) or 0.0)
        if t > best and LineString([w.start, w.end]).distance(c) <= t / 2.0 + 0.01:
            best = t
    return best or W7_OPENING_WALL_M


def across_opening(b: Band, openings: list, walls: list = ()) -> Optional[str]:
    """Why ``b`` lies across an opening the reading without the partitions read (a door's or window's frame, sill,
    threshold or leaf lines across its gap: real18's door gaps between two labelled rooms, real13's threshold strip on
    the room side of its wall), or None (pure): parallel to the opening's wall and within ``W7_OPENING_REACH_M`` of the
    strip its wall (``walls``, the walls read) draws across the gap."""
    rect = b.rect()
    for o in openings or ():
        if getattr(o, "virtual", False) or float(getattr(o, "width", 0.0) or 0.0) < 0.4:
            continue
        r = math.radians(float(getattr(o, "rotation_deg", 0.0) or 0.0))
        if abs(math.cos(r) * b.u[0] + math.sin(r) * b.u[1]) < 0.95:
            continue
        half = _host_thickness(o, walls) / 2.0
        if rect.distance(Point(o.center)) <= W7_OPENING_REACH_M + half:
            return (f"it lies across the {o.kind} {float(o.width):.2f} m read at ({o.center[0]:.2f}, {o.center[1]:.2f}): "
                    f"the lines of its frame, sill or leaf")
    return None


W7_ZONE_REACH_M = 0.6            # the reading with the partitions may differ from the one without them only this near them
W7_BEYOND_M2 = 0.02              # ... beyond it the walls' material may differ by at most this (drawing rounding)
W7_OPENING_SAME_M = 0.05         # ... and every opening stays (its kind, its centre within this)


def breaks(faces0: list, faces1: list, anchors: list, problem0, problem1, got0: Optional[dict] = None,
           got1: Optional[dict] = None, bands: list = ()) -> Optional[str]:
    """Why the reading with the partitions (``faces1``, outer-ring ``problem1``; ``got1``) breaks the one without them
    (``faces0``, ``problem0``; ``got0``), else None (pure): a room label leaves every face, the outer walls open, two
    labels of two faces fall into one, fewer faces hold labels, or (``got0``/``got1`` given) anything changes beyond
    the partitions (``W7_ZONE_REACH_M`` around ``bands``): the walls' material by more than ``W7_BEYOND_M2``, an opening
    (its kind and centre), or more of the outer ring closed by inferred walls; and a door or window read without
    them closed anywhere. A partition only ever parts rooms."""
    def where(faces):
        if not faces:
            return [None] * len(anchors)
        tree = STRtree(faces)
        return [_face_of(a, faces, tree) for a in anchors]
    at0, at1 = where(faces0), where(faces1)
    if any(a is not None and b is None for a, b in zip(at0, at1)):
        return "a room label would leave every face"
    if problem0 is None and problem1 is not None:
        return f"the outer walls would open ({problem1})"
    for i in range(len(anchors)):
        for j in range(i + 1, len(anchors)):
            if at0[i] is not None and at0[j] is not None and at0[i] != at0[j] and at1[i] == at1[j]:
                return "two labelled rooms would become one"
    if len({a for a in at1 if a is not None}) < len({a for a in at0 if a is not None}):
        return "fewer faces would hold a room label"
    if got0 is None or got1 is None:
        return None
    from wenart.ingest.generic import topology as TP
    zone = unary_union([b.polygon() for b in bands]).buffer(W7_ZONE_REACH_M) if bands else None

    def material(walls):
        g = unary_union([TP.wall_polygon(w) for w in walls]) if walls else Polygon()
        return g.difference(zone) if zone is not None else g
    m0, m1 = material(got0.get("bwalls") or []), material(got1.get("bwalls") or [])
    diff = m0.symmetric_difference(m1).area
    if diff > W7_BEYOND_M2:
        return f"it would change the walls beyond the partitions ({diff:.2f} m2 of wall material)"

    def outside(ops):
        return [o for o in ops if zone is None or not zone.contains(Point(o.center))]
    def real(ops):
        return [o for o in ops if o.kind in ("door", "window") and not getattr(o, "virtual", False)]
    all1 = got1.get("b_openings") or []
    for o in real(got0.get("b_openings") or []):          # anywhere, also next to the partitions
        if not any(q.kind == o.kind and math.dist(q.center, o.center) <= W7_OPENING_SAME_M for q in all1):
            return (f"it would close the {o.kind} {float(o.width or 0.0):.2f} m read at "
                    f"({o.center[0]:.2f}, {o.center[1]:.2f})")
    o0, o1 = outside(got0.get("b_openings") or []), outside(all1)
    for xs, ys in ((o0, o1), (o1, o0)):
        for o in xs:
            if not any(q.kind == o.kind and math.dist(q.center, o.center) <= W7_OPENING_SAME_M for q in ys):
                return (f"it would change an opening beyond the partitions ({o.kind} {float(o.width or 0.0):.2f} m at "
                        f"({o.center[0]:.2f}, {o.center[1]:.2f}))")

    def inferred_ring(walls):
        return sum(1 for w in walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == "outline_closure")
    if inferred_ring(got1.get("bwalls") or []) > inferred_ring(got0.get("bwalls") or []):
        return "it would need more inferred walls to close the outer ring"
    return None
