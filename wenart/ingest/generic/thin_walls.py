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

from wenart.ingest import rule_guards as RG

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
    "KIRISI", "HATILI", "PARAPETI", "PARMAKLIGI", "KORKULUGU", "TAVANI", "RAYI", "STORU",
    # G3 second fix round (W7P-2): low, half and partial walls in TR/DE/FR/ES/IT; demolition; movable; the AIA status
    # modifiers that are no wall to build (demolish, temporary, future, move, relocate, not in contract, abandoned)
    "ALCAK", "YARIM", "BASIK", "HALBHOHE", "HALBHOCH", "NIEDRIG", "BRUESTUNGSHOHE", "BAS", "BASSE", "MI-HAUTEUR",
    "MIHAUTEUR", "BAJO", "BAJA", "MEDIA", "BASSO", "BASSA", "MEZZA", "PARTIAL", "PART", "LOWWALL",
    "DEMO", "DEMOLITION", "DEMOLISH", "DEMOLISHED", "YIKIM", "YIKILACAK", "SOKULECEK", "ABBRUCH", "ABRISS", "DEMOLIR",
    "DEMOLER", "DEMOLIZIONE", "DEMOLIRE", "TEMP", "TEMPORARY", "GECICI", "FUTR", "FUTURE", "MOVE", "MOVABLE",
    "MOBILE", "MOBIL", "HAREKETLI", "SEYYAR", "RELO", "NICN", "ABND", "SLIDING", "SURGU", "FOLDING", "KATLANIR"})
PARTIAL_COMPOUND_MIN = 5         # a listed word this long counts as the start or the end of a compound token

# Round G4 (3 Dec 2026): thin partitions drawn as two unfilled lines (``g4_thin_*`` in ``rule_guards``)
G4_NARROW_MIN_M = 0.035          # G4-NARROW: face lines this far apart are a band too (glass and board partitions)
G4_DOOR_RADIUS = (0.4, 1.25)     # G4-DOOR: a swing this share of the gap (a leaf of a double door is about half)
G4_PASSAGE_M = (0.6, 1.3)        # G4-PASS: an end facing material this far along its axis is an open passage
G4_WINDOW_M = (0.4, 6.0)         # G4-WINDOW: ... or a window when its frame or glass lines run along the gap ...
G4_WINDOW_ANGLE = 5.0            # ... (within this many degrees of the band's line) ...
G4_WINDOW_COVER = 0.6            # ... over this share of it
G4_FACE_M2 = 1.0                 # G4-DRAFT: each side's room at least this large ...
G4_FACE_WIDTH_M = 0.6            # ... and this wide (twice its inscribed radius)
G4_TEXT_REACH_M = 0.6            # a height text within this of the band is beside it
G4_LOW_M = 1.8                   # ... a height under this is a low wall's (a parapet, a shelf)
G4_ARC_R = (0.45, 1.3)           # a door's swing drawn this large (for a room's own access)
G4_ARC_REACH_M = 0.3             # ... its hinge this near the room's edge
G4_FIXTURE_SHARE = 0.5           # a fixture outline along this share of the band, filling its side's room ...
G4_FIXTURE_FILL = 0.5            # ... (this share of it), is a screen's or a counter's, not a wall's
G4_STAIR_STROKES = 3             # this many stair-layer strokes within G4_STAIR_M of the band: a stair beside it
G4_STAIR_M = 0.3
G4_INSIDE_STROKES = 2            # this many strokes inside the band (posts, balusters) make a railing
G4_COUNTER_ROLES = frozenset({"furniture", "sanitary"})
G4_REFUSED_SIDE_ROLES = frozenset({"void", "stair", "balcony", "sub"})
HEIGHT_TEXT = re.compile(r"(?<![A-Z0-9])(?:H|HT|HGT|Y|YUK|HOHE|HOEHE|ALT|HAUTEUR)\s*[=:]\s*\+?(\d+(?:[.,]\d+)?)")
LOW_TEXT_WORDS = frozenset({"PARAPET", "PARAPETS", "BRUESTUNG", "BRUSTUNG", "ALLEGE", "ANTEPECHO", "PARAPETTO",
                            "DUVARCIK", "PARMAKLIK", "KORKULUK", "RAILING", "BALUSTRADE", "GELAENDER", "GELANDER",
                            "GARDE-CORPS", "BARANDILLA", "RINGHIERA", "LOW", "ALCAK", "YARIM", "HALBHOCH", "HALBHOHE",
                            "MI-HAUTEUR", "BAJO", "BASSO", "BANQUETTE"})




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
    passages: dict = field(default_factory=dict)    # round G4: side -> the open passage's gap at that end (``_passage_end``)
    windows: dict = field(default_factory=dict)     # round G4: side -> the window's gap at that end (``_window_end``)
    counter: Optional[str] = None                   # round G4: the counter-evidence beside it (``counter_evidence``)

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
    vocab = PARTIAL_HEIGHT_WORDS | RAIL_WORDS
    if words & vocab:
        return True
    # compounds (ALCAKDUVAR, HALBHOHEWAND, DUVARYIKIM): a listed word of PARTIAL_COMPOUND_MIN letters or more at the
    # start or the end of a longer token
    return any(len(t) > len(w) and (t.startswith(w) or t.endswith(w)) for t in words for w in vocab
               if len(w) >= PARTIAL_COMPOUND_MIN)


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
        if (key in GENERIC_LAYERS and key not in by_content) or partial_height_layer(layer):
            return False
        role = LN.layer_role(layer)
        if role not in ("wall", "plaster") and key not in by_content:
            return False
    return True


def _width_in(d: float, bounds: tuple) -> bool:
    """``d`` within ``bounds`` with ``W7_SLACK_M`` at both ends, on ``d`` rounded to ``W7_ROUND_M`` (pure)."""
    q = round(d / W7_ROUND_M) * W7_ROUND_M
    return bounds[0] - W7_SLACK_M - 1e-12 <= q <= bounds[1] + W7_SLACK_M + 1e-12


def _pairs(lines: list, layer: str, u: tuple, n: tuple, bounds: tuple = W7_WIDTH_M) -> list:
    """``walls._pairs_of`` with this rule's widths: two parallel face lines ``bounds`` (``W7_WIDTH_M``) apart, no line of
    the group between them, over their common stretch."""
    from wenart.ingest.generic import walls as W

    out = []
    for i, a in enumerate(lines):
        for j in range(i + 1, len(lines)):
            b = lines[j]
            d = b.off - a.off
            if d > bounds[1] + W7_SLACK_M + W7_ROUND_M:
                break
            if not _width_in(d, bounds):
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


DASH_RUN_MIN = 4                 # G3 second fix round (W7P-5): this many collinear pieces ...
DASH_PIECE_MAX_M = 1.5           # ... each this long at most ...
DASH_GAP_M = (0.01, 0.6)         # ... with gaps this wide ...
DASH_GAP_SPREAD = 0.3            # ... all within this share of their median: one dashed line drawn as separate dashes
DASH_ANGLE_DEG = 0.5
DASH_OFFSET_M = 0.003


def dash_runs(page, s: float, skip: set = frozenset()) -> set:
    """The ids of straight strokes that are the dashes of one dashed line drawn as separate pieces (an exploded linetype,
    a plotter's PDF, a PDF converted to DWG): ``DASH_RUN_MIN`` or more collinear pieces of at most ``DASH_PIECE_MAX_M``
    in a row with regular gaps (``DASH_GAP_M``, ``DASH_GAP_SPREAD``). Pure; page metres via ``s``."""
    items = []
    for st in page.strokes:
        if st.id in skip or st.arc is not None or st.fill is not None or len(st.pts) != 2:
            continue
        (ax, ay), (bx, by) = [(x * s, y * s) for x, y in st.pts]
        L = math.hypot(bx - ax, by - ay)
        if L < 1e-4 or L > DASH_PIECE_MAX_M:
            continue
        ang = math.degrees(math.atan2(by - ay, bx - ax)) % 180.0
        items.append((ang, st.id, (ax, ay), (bx, by)))
    items.sort()
    groups, cur = [], []
    for it in items:
        if cur and it[0] - cur[-1][0] > DASH_ANGLE_DEG:
            groups.append(cur)
            cur = []
        cur.append(it)
    if cur:
        groups.append(cur)
    if len(groups) > 1 and groups[0][0][0] < DASH_ANGLE_DEG and groups[-1][-1][0] > 180.0 - DASH_ANGLE_DEG:
        groups[0] = groups.pop() + groups[0]      # the directions near 0 and near 180 degrees are one
    out: set = set()
    for g in groups:
        a = math.radians(g[len(g) // 2][0])
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        rows = sorted(((p[0] * n[0] + p[1] * n[1], min(p[0] * u[0] + p[1] * u[1], q[0] * u[0] + q[1] * u[1]),
                        max(p[0] * u[0] + p[1] * u[1], q[0] * u[0] + q[1] * u[1]), sid) for _a, sid, p, q in g))
        lines, cur2 = [], []
        for r in rows:
            if cur2 and r[0] - cur2[-1][0] > DASH_OFFSET_M:
                lines.append(cur2)
                cur2 = []
            cur2.append(r)
        if cur2:
            lines.append(cur2)
        for ln in lines:
            ln.sort(key=lambda r: r[1])
            run = [ln[0]]
            for r in ln[1:] + [None]:
                gap = (r[1] - run[-1][2]) if r is not None else None
                if r is not None and DASH_GAP_M[0] <= gap <= DASH_GAP_M[1]:
                    run.append(r)
                    continue
                if len(run) >= DASH_RUN_MIN:
                    gaps = sorted(run[k + 1][1] - run[k][2] for k in range(len(run) - 1))
                    med = gaps[len(gaps) // 2]
                    if med > 0 and all(abs(x - med) <= DASH_GAP_SPREAD * med for x in gaps):
                        out.update(x[3] for x in run)
                run = [r] if r is not None else []
    return out


def _skip_ids(page, prim_ids: set, dimension_ids, s: float = 1.0) -> set:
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
    # G3 second fix round (W7P-6): the plan's block holds most of the page's wall fill (half of its primitives' strokes),
    # not one hatched post or stub of a railing or stair block
    counts: dict = {}
    for i in prim_ids:
        if "/" in str(i):
            counts[W._ring_group(str(i))] = counts.get(W._ring_group(str(i)), 0) + 1
    plan_blocks = {g for g, n in counts.items() if n >= PLAN_BLOCK_SHARE * max(len(prim_ids), 1)}
    for st in page.strokes:
        if st.id in skip:
            continue
        in_block = bool(getattr(st, "block", None)) and not LN.draws_walls(st.layer) \
            and W._ring_group(str(st.id)) not in plan_blocks
        if _refused_layer(st.layer) or dashed(st) or in_block or hatch_boundary(st):
            skip.add(st.id)
    return skip | dash_runs(page, s, skip)


PLAN_BLOCK_SHARE = 0.5           # a block instance holding this share of the wall fill's strokes is the plan's


def dashed(st) -> bool:
    """A stroke drawn dashed: a CAD linetype (``walls.dashed_stroke``) or a PDF dash array (``Stroke.dash``, G3 fix round
    F2: a plotter draws a beam or an overhead line dashed by its dash array; pure)."""
    from wenart.ingest.generic import walls as W

    if W.dashed_stroke(st):
        return True
    dash = tuple(float(v) for v in (getattr(st, "dash", None) or ()))
    if len(dash) % 2:
        dash = dash + dash
    return any(dash[i] > 1e-9 for i in range(1, len(dash), 2))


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
    if len(labels) < 2 and not (RG.active("g4_thin_drafted") or RG.active("g4_thin_door") or RG.active("g4_thin_edge")):
        return [], []                       # a partition parts labelled rooms: one label parts nothing (round G4:
        #                                     drafting evidence needs no label)
    material = unary_union(geoms)
    prim_ids = {i for p in prims for i in p.stroke_ids}
    skip = _skip_ids(page, prim_ids, dimension_ids, s)
    by_content = wall_layers_by_content(page, prim_ids)
    if RG.active("sr_residue_pairs"):
        # round A (4 Dec 2026, ``sr_residue_pairs``): on a page whose silent strokes were given roles by their geometry
        # (``stroke_roles``), the strokes of a silent layer left without a role, whose pochés became wall fill, are the
        # plain-line drafting of its walls: its thin pairs are read as drawn like the walls (the room checks decide)
        from wenart.ingest.generic import stroke_roles as SR
        by_content = set(by_content) | SR.residue_wall_layers(page)
    by_layer = W._straight_pieces(page, s, skip)
    layer_of = {st.id: W._layer_key(st) for st in page.strokes}
    stroke_layer = {st.id: st.layer for st in page.strokes}
    groups: dict = {}
    for layer, pieces in by_layer.items():
        key = "wall layers" if LN.draws_walls(layer) else layer
        groups.setdefault(key, []).extend(pieces)
    tread_like = [(a, b) for pcs in by_layer.values() for _sid, a, b in pcs if 0.1 <= math.dist(a, b) <= 2.0]
    widths = (G4_NARROW_MIN_M, W7_WIDTH_M[1]) if RG.active("g4_thin_narrow") else W7_WIDTH_M
    raw: list = []
    for key, pieces in groups.items():
        for u, n, group in W._direction_groups(pieces):
            lines = W._merge_lines(group, u, n)
            found = W._drop_tread_runs(_pairs(lines, key, u, n, widths))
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
    glass = glass_index(page, s, {i for b in bands for i in b.ids}) if RG.active("g4_thin_window") and bands else None
    bands, free = _join_ends(bands, material, arcs, glass)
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
    # round G4 (G4-DOOR): a door of two leaves (each swing about half the gap, hinged at the jambs) is a door too
    lo_r = G4_DOOR_RADIUS[0] if RG.active("g4_thin_door") else W7_DOOR_RADIUS[0]
    for (cx, cy), r in arcs:
        if not (lo_r * near <= r <= W7_DOOR_RADIUS[1] * near):
            continue
        if any(math.hypot(cx - jx, cy - jy) <= W7_DOOR_HINGE_M + b.width for jx, jy in jambs):
            return near
    return None


def _passage_end(b: Band, side: int, others: list) -> Optional[float]:
    """Round G4 (G4-PASS, the review's R2): the open passage's gap when the end of ``b`` on ``side`` faces wall material
    (or another candidate) across its axis ``G4_PASSAGE_M`` along it, with nothing of it nearer: a doorless opening
    between two rooms (a passage, a sliding or pocket door whose leaf the plan does not draw across the gap). The end is
    joined, not free; it is no evidence that the band is a wall. None otherwise."""
    end = b.lo if side < 0 else b.hi
    far = b.rect(end - G4_PASSAGE_M[1], end) if side < 0 else b.rect(end, end + G4_PASSAGE_M[1])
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
        if d >= -1e-6 and (near is None or d < near):
            near = max(d, 0.0)
    if near is None or not (G4_PASSAGE_M[0] <= near <= G4_PASSAGE_M[1]):
        return None
    return near


def _window_end(b: Band, side: int, others: list, glass) -> Optional[float]:
    """Round G4 (G4-WINDOW): the window's gap when the end of ``b`` on ``side`` faces wall material (or another
    candidate) across its axis ``G4_WINDOW_M`` along it and the gap holds the window's frame or glass lines: two or more
    straight strokes along the band's line (within ``G4_WINDOW_ANGLE``), inside its width, that together span
    ``G4_WINDOW_COVER`` of the gap (``glass``: an STRtree of the page's straight strokes, page metres, with ``.geoms``).
    A thin outer wall's window, or a glazed panel of a partition: the end is joined. None otherwise."""
    if glass is None:
        return None
    end = b.lo if side < 0 else b.hi
    far = b.rect(end - G4_WINDOW_M[1], end) if side < 0 else b.rect(end, end + G4_WINDOW_M[1])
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
        if d >= -1e-6 and (near is None or d < near):
            near = max(d, 0.0)
    if near is None or not (G4_WINDOW_M[0] <= near <= G4_WINDOW_M[1]):
        return None
    lo, hi = (end - near, end) if side < 0 else (end, end + near)
    strip = b.rect(lo, hi).buffer(0.02, join_style=2)
    spans, n = [], 0
    for k in glass.query(strip):
        g = glass.geoms[int(k)]
        (ax, ay), (bx, by) = g.coords[0], g.coords[-1]
        L = math.hypot(bx - ax, by - ay)
        if L < 0.05 or abs(((bx - ax) * b.n[0] + (by - ay) * b.n[1]) / L) > math.sin(math.radians(G4_WINDOW_ANGLE)):
            continue
        part = g.intersection(strip)
        if part.is_empty or part.length < 0.8 * min(L, near):
            continue
        sv = [q[0] * b.u[0] + q[1] * b.u[1] for seg in getattr(part, "geoms", [part]) for q in seg.coords]
        spans.append((max(min(sv), lo), min(max(sv), hi)))
        n += 1
    if n < 2:
        return None
    spans.sort()
    cover, cur = 0.0, None
    for a, c in spans:
        if cur is None or a > cur[1]:
            if cur is not None:
                cover += cur[1] - cur[0]
            cur = [a, c]
        else:
            cur[1] = max(cur[1], c)
    cover += (cur[1] - cur[0]) if cur else 0.0
    return near if cover >= G4_WINDOW_COVER * near else None


def glass_index(page, s: float, skip_ids=frozenset()):
    """Round G4: the page's straight strokes (pieces of lines and polylines, page metres) as an STRtree with the
    pieces in ``.geoms`` (for ``_window_end``), or None."""
    segs = []
    for st in page.strokes:
        if st.id in skip_ids or st.arc is not None or st.fill is not None or len(st.pts) < 2 or hatch_boundary(st):
            continue
        pts = [(x * s, y * s) for x, y in st.pts]
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) >= 0.05:
                segs.append(LineString([a, b]))
    if not segs:
        return None
    tree = STRtree(segs)
    tree.geoms = segs
    return tree


def _join_ends(bands: list, material, arcs: list = (), glass=None) -> tuple[list, list]:
    """Every band's two ends met (``_end_hit``) against the walls found before and the other bands still standing, to a
    fixed point: a band with a free end is refused (``w7_free_end``); the others run on to what they meet (or take
    the connector). Returns ``(kept, refused)``."""
    parts = [g for g in getattr(material, "geoms", [material]) if g.geom_type == "Polygon"]
    passage = RG.active("g4_thin_passage")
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
                if _end_hit(b, side, others, peers) is None and _door_end(b, side, others, arcs) is None \
                        and not (passage and _passage_end(b, side, others) is not None) \
                        and not (glass is not None and _window_end(b, side, others, glass) is not None):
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
        lo, hi, extra, ends, gaps, open_, wins = b.lo, b.hi, [], {}, {}, {}, {}
        for side in (-1, 1):
            hit = _end_hit(b, side, others, peers)
            if hit is None:                 # a door's jamb (``_door_end``): the band stops at the door
                door = _door_end(b, side, others, arcs)
                if door is None and glass is not None:      # round G4: a window's jamb (``_window_end``)
                    gap = _window_end(b, side, others, glass)
                    if gap is not None:
                        ends["lo" if side < 0 else "hi"] = "window"
                        wins["lo" if side < 0 else "hi"] = gap
                        continue
                if door is None and passage:    # round G4: an open passage (``_passage_end``)
                    gap = _passage_end(b, side, others)
                    if gap is not None:
                        ends["lo" if side < 0 else "hi"] = "passage"
                        open_["lo" if side < 0 else "hi"] = gap
                        continue
                ends["lo" if side < 0 else "hi"] = "door"
                gaps["lo" if side < 0 else "hi"] = door or W7_DOOR_GAP_M[0]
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
        out.append(dataclasses.replace(b, lo=lo, hi=hi, extra=extra, ends=ends, door_gaps=gaps, passages=open_,
                                       windows=wins))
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


# G3 fix round (F1) and second fix round (W7P-1..W7P-4, 3 Dec 2026): code decides a partition only on strong evidence.
# The candidates with weaker evidence are undecided (Milestone 14 "wall or notation": recorded with their evidence, a
# score and a margin, ``decided_by: undecided``, never built by code alone; the ranker or the vision model on a marked
# candidate image decides them later).
#
# One multilingual vocabulary of the room roles (folded ASCII, upper case, whole words or word starts; Turkish, English,
# German, French, Spanish, Italian). A label is ``room`` (a room of its own: bedroom, bathroom, WC, storeroom, technical
# room, garage), ``zone`` (a zone of an open space: living, dining, kitchen, hall, corridor, entrance, landing, gallery
# floor), ``stair``, ``balcony`` (balcony, terrace, loggia, veranda), ``void`` (a void or gallery over the floor below),
# ``sub`` (a part of a room: a shower or bath in its bathroom, a dressing room or walk-in closet of a bedroom, a study
# corner) or ``unknown`` (any other name: never a room of its own).
ROLE_WORDS = {
    "void": ("GALERI BOSLUGU", "BOSLUK", "BOSLUG", "VOID", "OPEN TO BELOW", "DOUBLE HEIGHT", "LUFTRAUM", "VIDE",
             "VACIO", "DOBLE ALTURA", "VUOTO", "DOPPIA ALTEZZA"),
    "stair": ("MERDIVEN", "MERD", "SAHANLIK", "SAHANLIG", "STAIR", "STAIRS", "STAIRCASE", "STAIRWELL", "LANDING",
              "TREPPE", "TREPPENHAUS", "PODEST", "ESCALIER", "PALIER", "ESCALERA", "RELLANO", "SCALA", "SCALE",
              "PIANEROTTOLO"),
    "balcony": ("BALKON", "TERAS", "BALCONY", "TERRACE", "DECK", "VERANDA", "VERANDAH", "LOGGIA", "TERRASSE",
                "BALCON", "TERRAZA", "BALCONE", "TERRAZZO", "PATIO"),
    "sub": ("DUS", "SHOWER", "DUSCHE", "DOUCHE", "DUCHA", "DOCCIA", "KUVET", "BATHTUB", "TUB", "BADEWANNE", "BAIGNOIRE",
            "BANERA", "VASCA", "GIYINME", "GIYINIK", "GARDIROP", "DRESSING", "WALK-IN", "WALKIN", "CLOSET",
            "ANKLEIDE", "ANKLEIDEZIMMER", "VESTIDOR", "CABINA ARMADIO", "CALISMA KOSESI", "STUDY CORNER", "NISH",
            "NIS", "ALCOVE", "ALKOVEN"),
    "zone": ("SALON", "YASAMA", "OTURMA", "GUNLUK", "MUTFAK", "YEMEK", "HOL", "ANTRE", "KORIDOR", "GIRIS",
             "RUZGARLIK", "LOBI", "DIVAN", "LIVING", "LOUNGE", "FAMILY", "SITTING", "DRAWING", "GREAT ROOM", "DINING",
             "BREAKFAST", "KITCHEN", "KITCHENETTE", "PANTRY", "HALL", "HALLWAY", "LOBBY", "PASSAGE", "CORRIDOR",
             "FOYER", "ENTRANCE", "ENTRY", "DEN", "RECEPTION", "WAITING", "WOHNEN", "WOHNZIMMER", "ESSEN",
             "ESSZIMMER", "KUCHE", "KUECHE", "FLUR", "DIELE", "EINGANG", "WINDFANG", "SEJOUR", "SALLE A MANGER",
             "CUISINE", "ENTREE", "COULOIR", "DEGAGEMENT", "HALL", "COMEDOR", "COCINA", "PASILLO", "RECIBIDOR",
             "VESTIBULO", "ESTAR", "SOGGIORNO", "PRANZO", "CUCINA", "CORRIDOIO", "INGRESSO", "DISIMPEGNO", "OPEN PLAN",
             "OPEN SPACE", "ALANI", "AREA", "BOLUMU", "KOSE"),
    # a lift or service shaft: enclosed by full-height walls by definition (a lift's void is its shaft, not a void)
    "shaft": ("ASANSOR", "KUYU", "SAFT", "TESISAT BOSLUGU", "LIFT", "ELEVATOR", "SHAFT", "DUCT", "RISER",
              "AUFZUG", "SCHACHT", "ASCENSEUR", "GAINE", "ASCENSOR", "ASCENSORE", "CAVEDIO"),
    "room": ("YATAK", "COCUK", "EBEVEYN", "BANYO", "WC", "LAVABO", "TUVALET", "DEPO", "KILER", "SIGINAK", "KAZAN",
             "TESISAT", "HIDROFOR", "GARAJ", "OTOPARK", "BEDROOM", "BED ROOM", "MASTER", "GUEST ROOM", "NURSERY",
             "BATHROOM", "BATH", "TOILET", "W.C", "POWDER", "STORE", "STOREROOM", "STORAGE", "BOX ROOM",
             "BOILER ROOM", "PLANT ROOM", "TECHNICAL ROOM", "GARAGE", "SCHLAFZIMMER", "SCHLAFEN", "KINDERZIMMER",
             "BAD", "BADEZIMMER", "TOILETTE", "ABSTELLRAUM", "KELLER", "HEIZRAUM", "TECHNIKRAUM", "CHAMBRE",
             "SALLE DE BAIN", "SALLE D'EAU", "CELLIER", "RESERVE", "CHAUFFERIE", "DORMITORIO", "HABITACION",
             "BANO", "ASEO", "TRASTERO", "ALMACEN", "CAMERA", "CAMERA DA LETTO", "BAGNO", "RIPOSTIGLIO", "CANTINA",
             "LOCALE TECNICO"),
}
# precedence when a label holds words of several roles: a void, a stair or a balcony is that, whatever room word it
# also holds; a part of a room is a part; then a zone; a room word last (YATAK ODASI is a room, SALON + MUTFAK a zone,
# EBEVEYN BANYOSU a room, DUS/WC a part: a shower)
ROLE_ORDER = ("shaft", "void", "stair", "balcony", "sub", "zone", "room")
SHORT_WHOLE = frozenset({"DEN", "TUB", "NIS", "BAD", "KOSE", "AREA", "DECK", "BATH", "STORE", "HALL"})   # whole words
ZONE_TYPES = frozenset({"living", "dining", "kitchen", "hall"})    # (kept for the readers that import it)
SHOWER_WORDS = frozenset({"dus", "shower"})
W7_AREA_SHARE = 0.04             # a face matches its label's area text within this share ...
W7_AREA_MIN_M2 = 0.25            # ... or this (drawing rounding)
W7_REACH_M = 0.10                # an opening belongs to a face within this of its edge (beyond its wall's half thickness)
W7_SCORE = {"area": 0.9, "door": 0.85, "shaft": 0.85, "rooms": 0.55, "layer": 0.45, "reach": 0.35}   # an undecided band's score
W7_MARGIN_TO_WALL = 0.8          # ... and its margin: how far the score lies below a decision


def _role_words(name: str) -> set:
    from wenart import building as B

    folded = B.fold_ascii(str(name or "")).upper()
    folded = re.sub(r"[^A-Z0-9.'\- ]+", " ", folded)
    out = set()
    for role, words in ROLE_WORDS.items():
        for w in words:
            end = r"(?![A-Z])" if w in SHORT_WHOLE else ""
            if re.search(rf"(?<![A-Z]){re.escape(w)}{end}", folded):
                out.add(role)
                break
    return out


def label_role(block) -> str:
    """The role of a room label by one multilingual vocabulary (``ROLE_WORDS``, precedence ``ROLE_ORDER``):
    ``void``, ``stair``, ``balcony``, ``sub``, ``zone``, ``room`` or ``unknown`` (a name in no list, whatever room type
    the reader gave it: never a room of its own). Pure."""
    roles = _role_words(getattr(block, "name", None) or "")
    for r in ROLE_ORDER:
        if r in roles:
            return r
    return "unknown"


def _face_role(blocks: list) -> str:
    """A face's role: ``room`` only when every label it holds is a room of its own, else the first role of
    ``ROLE_ORDER`` (then ``unknown``) among its labels (pure)."""
    roles = {label_role(b) for b in blocks}
    if roles == {"room"}:
        return "room"
    if roles == {"shaft"}:
        return "shaft"
    for r in ROLE_ORDER:
        if r in roles:
            return r
    return "unknown"


def _area_match(area: float, text_m2: Optional[float]) -> bool:
    return text_m2 is not None and abs(area - float(text_m2)) <= max(W7_AREA_SHARE * float(text_m2), W7_AREA_MIN_M2)


def _openings_at(face, openings: list, walls: list, marks: list = ()) -> bool:
    """Whether a door or an opening (a passage, a separator) stands on ``face``'s edge, or one of ``marks`` (pure)."""
    ring = face.exterior
    for o in openings or ():
        if getattr(o, "kind", None) not in ("door", "opening"):
            continue
        if ring.distance(Point(o.center)) <= _host_thickness(o, walls) / 2.0 + W7_REACH_M:
            return True
    return any(ring.distance(Point(m)) <= W7_REACH_M + 0.15 for m in marks)


def low_height_text(text: str) -> bool:
    """Round G4: a draftsman's note that the line beside it is a low wall: a height under ``G4_LOW_M`` (h=90, h:100,
    H=1.10, Y:90; cm, m or mm by its size) or a parapet or railing word (``LOW_TEXT_WORDS``), any language (pure)."""
    from wenart import building as B

    folded = B.fold_ascii(str(text or "")).upper()
    words = set(re.findall(r"[A-Z][A-Z\-]*", folded))
    if words & LOW_TEXT_WORDS:
        return True
    for m in HEIGHT_TEXT.finditer(folded):
        v = float(m.group(1).replace(",", "."))
        h = v if v < 10.0 else (v / 100.0 if v < 1000.0 else v / 1000.0)
        if 0.0 < h < G4_LOW_M:
            return True
    return False


def counter_evidence(bands: list, page, s: float) -> None:
    """Round G4: the counter-evidence beside each band, set on ``Band.counter`` (None when there is none; pure apart
    from the bands): a low wall's height text within ``G4_TEXT_REACH_M`` (``low_height_text``), a stair drawn beside it
    (``G4_STAIR_STROKES`` strokes of a stair layer within ``G4_STAIR_M``), posts or balusters drawn inside it
    (``G4_INSIDE_STROKES`` short strokes lying in the band away from its ends: a railing). Page metres via ``s``."""
    from wenart.ingest.generic import layer_names as LN

    if not bands:
        return
    if RG.active("g4_thin_multiline"):
        multi_line(bands)
        symbol_block(bands, page, s)
    texts = []
    for t in page.texts or ():
        if low_height_text(t.text):
            x0, y0, x1, y1 = t.box
            texts.append(Point((x0 + x1) / 2.0 * s, (y0 + y1) / 2.0 * s))
    own = {i for b in bands for i in b.ids}
    stair, short = [], []
    for st in page.strokes:
        if st.id in own or len(st.pts) < 2:
            continue
        roles = LN.layer_roles(st.layer)
        if roles & {"dimension", "axis", "text", "hatch"} or hatch_boundary(st):
            continue
        g = LineString([(x * s, y * s) for x, y in st.pts])
        if g.length <= 1e-6:
            continue
        if "stair" in roles:
            stair.append(g)
        short.append(g)
    tree_s = STRtree(stair) if stair else None
    tree_k = STRtree(short) if short else None
    for b in bands:
        if b.counter:
            continue
        r = b.rect()
        zone = r.buffer(G4_TEXT_REACH_M)
        if any(zone.contains(p) for p in texts):
            b.counter = "a low wall's height or parapet text beside it"
            continue
        if tree_s is not None:
            near = r.buffer(G4_STAIR_M)
            if sum(1 for k in tree_s.query(near) if stair[int(k)].intersects(near)) >= G4_STAIR_STROKES:
                b.counter = "a stair drawn beside it"
                continue
        if tree_k is not None and b.length > 0.4:
            inner = b.rect(b.lo + 0.1, b.hi - 0.1).buffer(0.01, join_style=2)
            cap = max(0.4, 4.0 * b.width)
            n_in = 0
            for k in tree_k.query(inner):
                g = short[int(k)]
                if g.length <= cap and g.intersection(inner).length >= 0.7 * g.length:
                    n_in += 1
            if n_in >= G4_INSIDE_STROKES:
                b.counter = "posts or balusters drawn inside it (a railing)"


G4_SIDE_BY_SIDE_M = 0.30         # G4-MULTI: two bands sharing a face line, side by side over this much of their run
G4_SYMBOL_BLOCK_M = 4.0          # G4-MULTI: a block instance this small (its extent) is a symbol, not the plan
G4_ON_WALL_SHARE = 0.2           # G4-MULTI: a band this much inside a wall already read lies on it


def multi_line(bands: list) -> None:
    """Round G4 (G4-MULTI; the review of the regression set: real18's window blocks, three frame and glass lines
    3.75 cm apart read as two bands, and real14 L7's duct, three lines 0.25 m apart): two candidate bands side by side
    that share a face line (three or more parallel lines at a band's pitch) are a multi-line symbol (a window's frame
    and glass, a sill, a track, a duct) or a finish, not a partition: both get the counter-evidence (pure apart from the
    bands). Two pieces of one partition on one line (a T junction's split) share a line end to end, never side by
    side."""
    for i, a in enumerate(bands):
        ia = set(a.ids)
        for b in bands[i + 1:]:
            if not ia.intersection(b.ids) or abs(a.u[0] * b.u[0] + a.u[1] * b.u[1]) < 0.995:
                continue
            ma = (a.o0 + a.o1) / 2.0
            mb_pt = b.point((b.lo + b.hi) / 2.0, (b.o0 + b.o1) / 2.0)
            mb = mb_pt[0] * a.n[0] + mb_pt[1] * a.n[1]
            if abs(ma - mb) < 0.5 * min(a.width, b.width):
                continue                     # on one line: pieces of one band
            sb = sorted(q[0] * a.u[0] + q[1] * a.u[1] for q in (b.point(b.lo, b.o0), b.point(b.hi, b.o0)))
            if min(a.hi, sb[1]) - max(a.lo, sb[0]) < G4_SIDE_BY_SIDE_M:
                continue
            why = "three or more parallel lines at a band's pitch (a window's frame and glass, a sill, a track or a duct)"
            a.counter = a.counter or why
            b.counter = b.counter or why


def symbol_block(bands: list, page, s: float) -> None:
    """Round G4 (G4-MULTI): a band drawn wholly inside one small block instance (its extent at most
    ``G4_SYMBOL_BLOCK_M``: a window, door, fixture or furniture symbol; real18's 'P_X_D_2_15-120') is the symbol's
    lines, not a partition (pure apart from the bands; page metres via ``s``)."""
    from wenart.ingest.generic import walls as W

    ext: dict = {}
    for st in page.strokes:
        sid = str(st.id)
        if "/" not in sid or not st.pts:
            continue
        g = W._ring_group(sid)
        xs = [p[0] * s for p in st.pts]
        ys = [p[1] * s for p in st.pts]
        e = ext.get(g)
        ext[g] = (min(xs), min(ys), max(xs), max(ys)) if e is None else (
            min(e[0], min(xs)), min(e[1], min(ys)), max(e[2], max(xs)), max(e[3], max(ys)))
    for b in bands:
        if b.counter:
            continue
        groups = {W._ring_group(str(i)) for i in b.ids}
        if len(groups) != 1 or not all("/" in str(i) for i in b.ids):
            continue
        e = ext.get(next(iter(groups)))
        if e is not None and math.hypot(e[2] - e[0], e[3] - e[1]) <= G4_SYMBOL_BLOCK_M:
            b.counter = "drawn inside a small block (a window, door, fixture or furniture symbol)"


def on_wall(b: Band, walls: list, own: str = "w7:") -> bool:
    """Round G4 (G4-MULTI): ``b`` lies on a wall read (a built wall's body, parallel within 10 degrees, holds
    ``G4_ON_WALL_SHARE`` of the band): the band is that wall's face lines or its finish (``walls``: WallItems; a W7
    item of ``own`` entity is never its own obstacle; pure)."""
    from wenart.ingest.generic import topology as TP

    r = b.rect()
    for w in walls or ():
        if str(getattr(w, "entity", "") or "").startswith(own):
            continue
        (ax, ay), (bx, by) = w.start, w.end
        L = math.hypot(bx - ax, by - ay)
        if L < 1e-6 or abs(((bx - ax) * b.u[0] + (by - ay) * b.u[1]) / L) < math.cos(math.radians(10.0)):
            continue
        g = TP.wall_polygon(w)
        if g.intersects(r) and g.intersection(r).area >= G4_ON_WALL_SHARE * r.area:
            return True
    return False


def door_arcs(page, s: float) -> list:
    """Round G4: the door swings drawn on the page, ``[(hinge, radius)]`` in page metres (radius in ``G4_ARC_R``;
    pure)."""
    out = []
    for st in page.strokes:
        a = st.arc
        if a is None or a.get("center") is None or not a.get("radius"):
            continue
        r = float(a["radius"]) * s
        if G4_ARC_R[0] <= r <= G4_ARC_R[1]:
            out.append(((float(a["center"][0]) * s, float(a["center"][1]) * s), r))
    return out


def fixture_outlines(page, s: float) -> list:
    """Round G4: the closed outlines on furniture or sanitary layers (a shower tray, a bathtub, a kitchen run), page
    metres (pure)."""
    from wenart.ingest.generic import layer_names as LN

    out = []
    for st in page.strokes:
        if not (LN.layer_roles(st.layer) & G4_COUNTER_ROLES) or len(st.pts) < 3:
            continue
        pts = [(x * s, y * s) for x, y in st.pts]
        if not st.closed and math.dist(pts[0], pts[-1]) > 0.01:
            continue
        g = Polygon(pts).buffer(0)
        if not g.is_empty and g.area >= 0.1:
            out.append(g)
    return out


def _plausible(face) -> bool:
    """A face large and wide enough for a room of its own (``G4_FACE_M2``, ``G4_FACE_WIDTH_M``)."""
    return face.area >= G4_FACE_M2 and not face.buffer(-G4_FACE_WIDTH_M / 2.0).is_empty


def _access(face, openings: list, walls: list, marks: list, arcs: list) -> bool:
    """A face reached through its own door or opening: one read on its edge, a gap at a band's end (``marks``), or a
    door's swing drawn with its hinge on its edge (``arcs``)."""
    if _openings_at(face, openings, walls, marks):
        return True
    ring = face.exterior
    return any(ring.distance(Point(c)) <= G4_ARC_REACH_M for c, _r in arcs)


def _fixture_fills(b: Band, face, fixtures: list) -> bool:
    """A fixture outline inside ``face`` that runs along ``G4_FIXTURE_SHARE`` of the band within 6 cm and fills
    ``G4_FIXTURE_FILL`` of the face: a shower's screen on its tray, a counter's front on its run."""
    strip = b.rect().buffer(0.06, join_style=2)
    for g in fixtures:
        if not face.buffer(0.05).contains(g.representative_point()):
            continue
        along = g.exterior.intersection(strip)
        sv = [q[0] * b.u[0] + q[1] * b.u[1] for part in getattr(along, "geoms", [along]) if not part.is_empty
              for q in getattr(part, "coords", [])]
        if sv and max(sv) - min(sv) >= G4_FIXTURE_SHARE * b.length and g.area >= G4_FIXTURE_FILL * face.area:
            return True
    return False


def drafted(b: Band, f0: int, f1: int, faces1: list, faces0: list, held: dict, openings: list, walls: list,
            marks: list = (), extras: Optional[dict] = None) -> tuple[bool, Optional[str], dict]:
    """Round G4 (G4-DRAFT, G4-DOOR): ``(keep, reason, features)`` of a band between the two faces ``f0`` and ``f1`` of
    the reading with it, by drafting evidence that needs no room label and no language:
    - drawn as the drawing's walls (``Band.wall_layer``: every stroke on a layer that draws walls by its name or by
      what it holds), joined at both ends (every candidate is: ``_join_ends``);
    - G4-DRAFT: the two faces are plausible rooms (``_plausible``), each reached through its own door or opening
      (``_access``);
    - G4-DOOR: or a door hinged at its end or in its own gap (``Band.door_gaps``), both faces plausible;
    - no counter-evidence: a height or parapet text, a stair, posts inside it (``Band.counter``); a void, stair, balcony
      or part of a room (a shower) named on one side; two zones of one open space without a door between; one labelled
      room split without a door between the parts; a fixture filling one side (``_fixture_fills``).
    Labels only refuse. Everything else is undecided (``w7_undecided``: recorded, not built). Pure."""
    extras = extras or {}
    arcs, fixtures = extras.get("arcs") or (), extras.get("fixtures") or ()
    fa, fb = faces1[f0], faces1[f1]
    roles = [_face_role(held[f]) if f in held else None for f in (f0, f1)]
    e_layer = bool(b.wall_layer)
    e_door = bool(b.door_gaps)
    plaus = _plausible(fa) and _plausible(fb)
    access = _access(fa, openings, walls, marks, arcs) and _access(fb, openings, walls, marks, arcs)
    counter = b.counter
    soft = None                     # no decision, not refused either (undecided): two zones of one open space
    if counter is None:
        bad = [r for r in roles if r in G4_REFUSED_SIDE_ROLES]
        if bad:
            counter = f"a {bad[0]} named on one side"
        elif roles[0] == roles[1] == "zone" and not e_door:
            soft = "two zones of one open space with no door between"
        elif (roles[0] is None) != (roles[1] is None) and not e_door and not b.passages and faces0:
            # one labelled room split without a door between the parts: the face before held both sides and no label
            # beyond them, and no door or opening stands on the edge the two parts share
            m = (b.o0 + b.o1) / 2.0
            tree0 = STRtree(faces0)
            k = _face_of(b.point((b.lo + b.hi) / 2.0, m), faces0, tree0)
            labels = [x for v in held.values() for x in v]
            mine = {id(x) for f in (f0, f1) for x in held.get(f, [])}
            if k is not None and faces0[k].contains(fa.representative_point()) \
                    and faces0[k].contains(fb.representative_point()) \
                    and not any(faces0[k].contains(Point(x.anchor)) for x in labels if id(x) not in mine):
                ra, rb = fa.exterior, fb.exterior
                reach = b.width / 2.0 + W7_REACH_M + 0.15
                pts = [Point(o.center) for o in openings or () if getattr(o, "kind", None) in ("door", "opening")]
                pts += [Point(q) for q in marks] + [Point(c) for c, _r in arcs]
                if not any(ra.distance(p) <= reach and rb.distance(p) <= reach for p in pts):
                    counter = "it splits one labelled room with no door between the parts"
        if counter is None and fixtures and (_fixture_fills(b, fa, fixtures) or _fixture_fills(b, fb, fixtures)):
            counter = "a fixture along it fills one side (a screen or a counter front)"
        if counter is None and _area_broken(b, [f0, f1], faces1, faces0, held):
            counter = "it breaks a room whose area text matched without it"
    draft_ok = RG.active("g4_thin_drafted") and e_layer and plaus and access and counter is None and soft is None
    door_ok = RG.active("g4_thin_door") and e_layer and e_door and plaus and counter is None
    feats = {"role_a": roles[0] or "-", "role_b": roles[1] or "-", "e_layer": e_layer, "e_door": e_door,
             "e_plausible": plaus, "e_access": access, "e_counter": counter is not None,
             "e_draft": draft_ok, "e_door_draft": door_ok}
    ok = draft_ok or door_ok
    score = 0.9 if ok else (0.0 if counter else 0.2 + 0.2 * e_layer + 0.15 * plaus + 0.15 * access + 0.1 * e_door)
    feats.update(score=round(score, 3), margin=round(abs(W7_MARGIN_TO_WALL - score), 3))
    if counter or soft:
        feats["counter"] = counter or soft
    return ok, (None if ok else ("g4_counter_evidence" if counter else "w7_undecided")), feats


def _open_side(b: Band, t: float, low: bool, walls: list, extras: Optional[dict]) -> bool:
    """Round G4 (G4-EDGE, review of the regression set: real14 L7, two bands side by side each saw the other as 'no
    face'): the side of ``b`` without a face (the o0 side when ``low``) at sample ``t`` is open space: not inside a wall
    read nor inside another candidate band (pure)."""
    from wenart.ingest.generic import topology as TP

    sv = b.lo + t * (b.hi - b.lo)
    p = Point(b.point(sv, b.o0 - W7_SIDE_M) if low else b.point(sv, b.o1 + W7_SIDE_M))
    for o in (extras or {}).get("bands") or ():
        if o is not b and tuple(o.ids) != tuple(b.ids) and o.rect().buffer(0.02).contains(p):
            return False
    return not any(TP.wall_polygon(w).buffer(0.02).contains(p) for w in walls or ())


def _area_broken(b: Band, new_faces: list, faces1: list, faces0: list, held: dict) -> bool:
    """Round G4 (review of the regression set: real14 L7's machine room, 'ASANSÖR MAKN.DAİRESİ 19.50m2', split by two
    duct bands): a label whose area text matched the face it stood in without the band, and matches no longer the face
    it stands in with it: the band breaks a room the drawing measured whole (pure)."""
    if not faces0:
        return False
    m = (b.o0 + b.o1) / 2.0
    k = _face_of(b.point((b.lo + b.hi) / 2.0, m), faces0, STRtree(faces0))
    if k is None:
        return False
    for f, labels in held.items():
        for x in labels:
            a = getattr(x, "area_m2", None)
            if not a or not faces0[k].contains(Point(x.anchor)):
                continue
            if _area_match(faces0[k].area, a) and not _area_match(faces1[f].area, a):
                return True
    return False


def drafted_edge(b: Band, f: int, faces1: list, held: dict, openings: list, walls: list, marks: list = (),
                 extras: Optional[dict] = None, faces0: list = ()) -> tuple[bool, Optional[str], dict]:
    """Round G4 (G4-EDGE): ``(keep, reason, features)`` of a band with the face ``f`` of the reading with it on one side
    and no face on the other (the outside, or a space the reading leaves open): a thin outer wall or a balcony's
    parapet. Kept when drawn as the drawing's walls (``Band.wall_layer``), joined at both ends, the face a plausible room
    (``_plausible``) with its own access (``_access``), and no counter-evidence (``Band.counter``; a void or stair named
    in the face; a fixture filling it). Labels only refuse. Else undecided (``w7_undecided``). Pure."""
    extras = extras or {}
    arcs, fixtures = extras.get("arcs") or (), extras.get("fixtures") or ()
    face = faces1[f]
    role = _face_role(held[f]) if f in held else None
    e_layer = bool(b.wall_layer)
    plaus = _plausible(face)
    access = _access(face, openings, walls, marks, arcs)
    counter = b.counter
    if counter is None and role in ("void", "stair"):
        counter = f"a {role} named on its side"
    if counter is None and fixtures and _fixture_fills(b, face, fixtures):
        counter = "a fixture along it fills its side"
    if counter is None and _area_broken(b, [f], faces1, faces0, held):
        counter = "it breaks a room whose area text matched without it"
    ok = e_layer and plaus and access and counter is None
    feats = {"role_a": role or "-", "role_b": "outside", "e_layer": e_layer, "e_plausible": plaus, "e_access": access,
             "e_counter": counter is not None, "e_edge": ok}
    score = 0.9 if ok else (0.0 if counter else 0.2 + 0.2 * e_layer + 0.15 * plaus + 0.15 * access)
    feats.update(score=round(score, 3), margin=round(abs(W7_MARGIN_TO_WALL - score), 3))
    if counter:
        feats["counter"] = counter
    return ok, (None if ok else ("g4_counter_evidence" if counter else "w7_undecided")), feats


def evidence(b: Band, faces1: list, faces0: list, blocks: list, openings: list, walls: list,
             marks: list = (), prejudge: bool = False, extras: Optional[dict] = None) -> tuple[bool, str, dict]:
    """``(keep, reason, features)`` of a band that parts two labelled faces of the reading with it (``faces1``;
    ``faces0`` the reading without it; ``blocks`` the room labels, ``openings`` and ``walls`` the reading's).
    G3 second fix round (W7P-1..W7P-4, W7P-7): code builds a partition only between two rooms of their own (``room`` on
    both sides by ``ROLE_WORDS``: never a zone, a stair or landing, a balcony or terrace, a void, a part of a room such as
    a shower in its bathroom or a dressing room of its bedroom, or an unknown name) and only on strong evidence: (a)
    ``area``: each side's area text matches its new face and at least one did not match the face before; or (d)
    ``door``: a door hinged in the band's own gap (``door_gaps``: the door's jamb at the band's end, the swing drawn in
    the gap on its line; one rule for the pre-judge and the judge). A void or gallery side refuses it
    (``w7_void_edge``); everything else with two labelled faces is undecided (``w7_undecided``: recorded with its
    evidence, score and margin, not built). Pure."""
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
    apart = None
    edge = None
    g4 = RG.active("g4_thin_drafted") or RG.active("g4_thin_door")
    for t, (f0, f1) in zip(W7_SAMPLES, sides(b, faces1, [])):
        if (f0 is None) != (f1 is None) and edge is None and _open_side(b, t, f0 is None, walls, extras):
            edge = f0 if f0 is not None else f1
        if f0 is None or f1 is None or f0 == f1:
            continue
        if apart is None:
            apart = (t, f0, f1)
        if f0 not in held or f1 not in held:
            continue
        if min(faces1[f0].area, faces1[f1].area) >= W7_FACE_MIN_M2:
            pick = (t, f0, f1)
            break
    if pick is None:
        if g4 and apart is not None:
            # round G4: two faces apart, not both labelled: drafting evidence decides (``drafted``)
            return drafted(b, apart[1], apart[2], faces1, faces0, held, openings, walls, marks, extras)
        if edge is not None and RG.active("g4_thin_edge"):
            # round G4 (G4-EDGE): a room on one side, the outside on the other (``drafted_edge``)
            return drafted_edge(b, edge, faces1, held, openings, walls, marks, extras, faces0)
        return False, "w7_no_labelled_rooms_apart", feats
    t, f0, f1 = pick
    r0, r1 = _face_role(held[f0]), _face_role(held[f1])
    feats.update(role_a=r0, role_b=r1, rooms_pair=(r0 == r1 == "room"),
                 shaft_side=("shaft" in (r0, r1) and {r0, r1} <= {"room", "shaft"}))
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
    texts = [(faces1[f], [k.area_m2 for k in held[f] if getattr(k, "area_m2", None)]) for f in (f0, f1)]
    e_area = all(a and any(_area_match(f.area, x) for x in a) for f, a in texts) \
        and unsplit is not None and any(not any(_area_match(unsplit.area, x) for x in a) for _f, a in texts)
    e_door = bool(b.door_gaps)
    e_rooms = r0 == r1 == "room" and unsplit is not None \
        and any(unsplit.contains(Point(k.anchor)) for k in held[f0]) \
        and any(unsplit.contains(Point(k.anchor)) for k in held[f1])
    e_layer = bool(b.wall_layer)
    e_reach = all(_openings_at(faces1[f], openings, walls, marks) for f in (f0, f1))
    feats.update(e_area=e_area, e_door=e_door, e_rooms=e_rooms, e_layer=e_layer, e_reach=e_reach)
    # (s) ``shaft``: a lift or service shaft against a room of its own (or another shaft): the shaft's own wall
    e_shaft = bool(feats["shaft_side"])
    feats["e_shaft"] = e_shaft
    ok = (r0 == r1 == "room" and (e_area or e_door)) or e_shaft
    score = max([W7_SCORE[k] for k, v in (("area", e_area), ("door", e_door), ("shaft", e_shaft), ("rooms", e_rooms),
                                          ("layer", e_layer), ("reach", e_reach)) if v] or [0.0])
    if not (r0 == r1 == "room" or e_shaft):
        score = min(score, 0.5)
    feats.update(score=round(score, 3), margin=round(abs(W7_MARGIN_TO_WALL - score), 3))
    if not ok and g4:
        # round G4: the labels gave no strong evidence; drafting evidence may (the labels still refuse)
        ok2, why2, f2 = drafted(b, f0, f1, faces1, faces0, held, openings, walls, marks, extras)
        if ok2 or why2 == "g4_counter_evidence":
            feats.update({k: v for k, v in f2.items() if k not in ("role_a", "role_b")})
            return ok2, why2, feats
        feats.update({k: v for k, v in f2.items() if k.startswith("e_") and k not in feats})
    return ok, (None if ok else "w7_undecided"), feats


def judge_evidence(bands: list, faces1: list, faces0: list, blocks: list, openings: list, walls: list,
                   marks: list = (), prejudge: bool = False, extras: Optional[dict] = None) -> tuple[list, list]:
    """``(kept, refused)`` by ``evidence``; each band carries its features (``feats``) (pure)."""
    kept, refused = [], []
    for b in bands:
        ok, why, feats = evidence(b, faces1, faces0, blocks, openings, walls, marks, prejudge, extras)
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
        # round G4 (G4-PASS, G4-WINDOW): an open passage or a window at a band's end closes the room as a door does (a
        # window is no access: no mark)
        for side, gap, access in [(k, v, True) for k, v in (b.door_gaps or {}).items()] \
                + [(k, v, True) for k, v in (b.passages or {}).items()] \
                + [(k, v, False) for k, v in (b.windows or {}).items()]:
            end, sign = (b.lo, -1.0) if side == "lo" else (b.hi, 1.0)
            a, c = b.point(end, m), b.point(end + sign * float(gap), m)
            if access:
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
    gaps = [max(list((b.door_gaps or {}).values()) + list((b.passages or {}).values())
                + list((b.windows or {}).values()), default=0.0) for b in bands]
    for i in range(n):
        for j in range(i + 1, n):
            # (two spans of one partition across the door hinged in its own gap are one group)
            if rects[i].distance(rects[j]) <= W7_GROUP_M + max(gaps[i], gaps[j]):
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

    undecided = rule == "w7_undecided"
    (ax, ay), (bx, by) = b.line()
    c = ((ax + bx) / 2.0, (ay + by) / 2.0)
    f = {"width": b.width, "length": b.length, "kind_line": b.kind == "line", "connectors": len(b.extra)}
    f.update({k: v for k, v in (getattr(b, "feats", None) or {}).items() if isinstance(v, (bool, int, float))})
    f.update(feats or {})
    decisions.add_fill({"kind": DEC.KIND_THIN, "id": "w7:" + "+".join(b.ids[:6]), "layer": b.layer, "rule": rule,
                        "rule_answer": "undecided" if undecided else answer,
                        "rule_confidence": DEC.rule_confidence(rule), "final_answer": None,
                        "decided_by": "undecided" if undecided else DEC.DECIDED_RULE,
                        "features": {k: DEC._num(v) for k, v in f.items()},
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
G4_BEYOND_M2_PER_M = 0.005       # round G4: ... plus this per metre of partition read (the joins' rounding)
G4_OPENING_MOVE = 0.75           # round G4: a door beside the partitions may move this share of its width
G4_OPENING_NUDGE = 0.1           # round G4: ... and an opening beyond them this share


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
    # round G4 (G4-DRAFT): the joins of many partitions move the walls they meet by drafting rounding; the allowance
    # grows with the partition length read (``G4_BEYOND_M2_PER_M``)
    allow = W7_BEYOND_M2 + (G4_BEYOND_M2_PER_M * sum(b.length for b in bands) if RG.active("g4_thin_drafted") else 0.0)
    if diff > allow:
        return f"it would change the walls beyond the partitions ({diff:.2f} m2 of wall material)"

    def outside(ops):
        return [o for o in ops if zone is None or not zone.contains(Point(o.center))]
    def real(ops):
        return [o for o in ops if o.kind in ("door", "window") and not getattr(o, "virtual", False)]
    all1 = got1.get("b_openings") or []
    g4 = RG.active("g4_thin_drafted") or RG.active("g4_thin_door")
    for o in real(got0.get("b_openings") or []):          # anywhere, also next to the partitions
        # round G4: a door beside the partitions is read again on the gap they now draw: its centre moves by up to
        # ``G4_OPENING_MOVE`` of its width
        w = float(o.width or 0.0)
        same = max(W7_OPENING_SAME_M, G4_OPENING_MOVE * w) if g4 and zone is not None \
            and zone.buffer(w).contains(Point(o.center)) else W7_OPENING_SAME_M
        if not any(q.kind == o.kind and math.dist(q.center, o.center) <= same for q in all1):
            return (f"it would close the {o.kind} {float(o.width or 0.0):.2f} m read at "
                    f"({o.center[0]:.2f}, {o.center[1]:.2f})")
    o0, o1 = outside(got0.get("b_openings") or []), outside(all1)
    for xs, ys in ((o0, o1), (o1, o0)):
        for o in xs:
            # round G4: an opening beyond them may be read a little off where it was (``G4_OPENING_NUDGE``)
            same = max(W7_OPENING_SAME_M, G4_OPENING_NUDGE * float(o.width or 0.0)) if g4 else W7_OPENING_SAME_M
            if not any(q.kind == o.kind and math.dist(q.center, o.center) <= same for q in ys):
                return (f"it would change an opening beyond the partitions ({o.kind} {float(o.width or 0.0):.2f} m at "
                        f"({o.center[0]:.2f}, {o.center[1]:.2f}))")

    def inferred_ring(walls):
        return sum(1 for w in walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == "outline_closure")
    if inferred_ring(got1.get("bwalls") or []) > inferred_ring(got0.get("bwalls") or []):
        return "it would need more inferred walls to close the outer ring"
    return None
