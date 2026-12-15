"""Walls of the generic plan core (docs/milestone7.md §2.4): primitives -> wall mask -> rectangles -> snapped faces.

Real plans draw walls as hatch patterns, dark fills, closed outlines or wall-layer hatches, not as the 0.5 pt
rectangles of the synthetic PDFs. This module turns any of these into ``WallItem`` rectangles in three steps:

1. ``wall_primitives``: the drawn things that are wall material, each with its evidence:
   - *hatch groups*: >= ``HATCH_MIN_LINES`` straight strokes of one colour and direction (+- 1 deg), each <= 0.8 m,
     spatially connected, whose perpendicular offsets form a regular comb (median step <= 25 mm) -> vector 0.95,
     entity ``hatch:<n>``;
   - *dark fills*: filled closed strokes with luminance <= 0.35 **and** chroma (max - min RGB) <= 0.10 -> 0.9 (so
     real01's dark-green plants and red arrowheads are not walls);
   - *outline walls*: closed stroked polygons of 4-12 vertices, minimum width 0.05-0.60 m, length >= 0.4 m, with no
     other stroke inside -> 0.8;
   - *DXF hatches/solids* on wall-hint layers -> 0.95 (the paths of one entity are filled even-odd);
   - a raster page's own mask -> ``raster`` 0.85;
   - Milestone 10, only when the primitives above close in fewer than 70 % of the room labels: *face pairs*, walls
     drawn as one line per face (real02), of the layer chosen by the labels -> 0.8, ``rule`` ``face_pairs``, the
     choice and the runner-up in the evidence note (section 1b below). Their face-pair walls snap to their own
     edges, and an end that stops short of a perpendicular wall's face by <= 1.5 mask pixels is moved onto it.
2. ``wall_mask``: everything rasterised at 10 mm/px in page metres (polygons even-odd per primitive; hatch lines 1 px
   wide, then a 3 x 3 closing and a 1 px erosion); components < 0.02 m² are dropped. The result is a ``WallMask``
   (a ``MaskLayer`` that also remembers which primitive drew each pixel, for the evidence).
3. ``walls_from_mask``: the mask is decomposed into axis rectangles in the dominant orientation pair (from the outline
   strokes, else from the mask's own edges): the mask's edge positions become grid lines (non-maximum suppression
   within 2 px, so the 1-2 px jaggedness of a rasterised hatch does not matter), every grid cell that is at least half
   wall goes to the direction of its longer run of wall cells (the longer wall keeps an L or T junction square;
   ``openings`` merges the pieces of a through-wall and trims the other wall back to its face), and cells of one
   direction merge into maximal strips of constant cross-section; each face then moves to the mask edge (<= 3 px).
   Components with no elongated rectangle (length >= 3 x thickness) drawn by a main-style primitive are dropped
   unless they touch a kept wall; rectangles thinner than ``MIN_WALL_M`` are not walls. Each rectangle face then snaps
   to a parallel outline stroke within 20 mm along >= 50 % of the face; the thickness is the distance between the
   snapped faces rounded to 5 mm. Without outline strokes the eroded mask decides.

Everything here is in page metres (page units x ``units_to_m``, y up, no offset). ``WallItem.box`` is in page units
when ``units_to_m`` is given (the debug image draws page units), else in page metres.

Notes from real01 (docs/milestone7.md research notes): the wall hatch is 21,308 black lines at 135 deg with a 3 mm
comb; lines clipped at a wall corner are short and, on the PDF's 0.12 pt grid, up to 18 deg off, so short lines join
a group within max(1 deg, atan(2 step / L)). The coffee table's thick frame, the round piece's annulus and the two
telephone keypads are also "solid" combs, of 0/90 deg lines: they pass the hatch rule, but that style holds < 25 % of
the main direction's lines, so it only counts where it touches a main-style wall; they are dropped and their strokes
go back to the furniture strokes (``info["dropped_strokes"]``).
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Optional

import cv2
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

from wenart import building as B
from wenart.ingest.generic.model import GenericPage, MaskLayer, Stroke
from wenart.ingest.model import WallItem

# Primitives (§2.4.1)
HATCH_MIN_LINES = 20
HATCH_ANGLE_TOL_DEG = 1.0
HATCH_MAX_LINE_M = 0.8
HATCH_MAX_STEP_M = 0.025
HATCH_CONFIDENCE = 0.95
FILL_MAX_LUMINANCE = 0.35
FILL_MAX_CHROMA = 0.10
FILL_CONFIDENCE = 0.9
OUTLINE_MIN_VERTICES, OUTLINE_MAX_VERTICES = 4, 12
OUTLINE_WIDTH_M = (0.05, 0.60)
OUTLINE_MIN_LENGTH_M = 0.4
OUTLINE_NOT_WALL_ROLES = frozenset({"furniture", "sanitary", "stair", "door", "window", "glass", "dimension", "axis",
                                    "text", "site", "sill", "section"})   # 21 Nov 2026: a box on such a layer is no wall
OUTLINE_CONFIDENCE = 0.8
THIN_CONFLICT_ROLES = frozenset({"furniture", "sanitary"})   # the roles whose layers log the thin-polygon conflict
THIN_POLYGON_LENGTH_FACTOR = 3.0   # round R26-B: a closed thin polygon is at least this many times longer than wide
TEXT_FRAME_SHARE = 0.4         # 4 Nov 2026 (real17): a thin closed outline whose text fills this share of it frames it
DXF_HATCH_CONFIDENCE = 0.95
RASTER_CONFIDENCE = 0.85

# Mask (§2.4.2)
MASK_PX_M = 0.01
MIN_COMPONENT_M2 = 0.02
MIN_ELONGATION = 3.0
TOUCH_M = 0.02                 # a dropped-looking component this close to a kept wall is kept
TOUCH_FACE_M = 0.05            # real10: 5 cm for a face-pair component (a pier stopping at the plaster coat of the
                               # column beside it)

# Decomposition and faces (§2.4.3-5)
MIN_WALL_M = 0.05              # thinner "walls" are drawn details (outline walls use the same lower bound)
MIN_IOU = 0.97
SNAP_M = 0.02                  # a face snaps to an outline stroke this close ...
SNAP_COVER = 0.5               # ... running along this share of the face
THICKNESS_ROUND_M = 0.005
THICKNESS_CLASS_M = 0.015
ANGLED_DEG = 3.0               # a wall this far off the plan's axes is always built at its drawn angle ...
ANGLED_MIN_OFF_DEG = 0.5       # S2 (13 Dec 2026): ... a wall less than this far off is snapped to the axis; between the two
ANGLED_DRIFT_SHARE = 0.5       # ... it is built at its angle when its axis rectangle would drift over its length by more than
                               # this share of its thickness (a 2.2 deg facade of 12.5 m drifts 0.49 m: one angled wall, not
                               # eight axis stubs with 3-5 cm steps). The one test of every wall kind (face pair, filled band)
ANGLED_JOIN_ANGLE_DEG = 0.5    # S2: pieces of one drawn line (angles within this) ...
ANGLED_JOIN_OFF_M = 0.02       # ... whose centre lines lie this near each other ...
ANGLED_JOIN_OVERLAP_M = 0.02   # S2: a near-axis wall (within ANGLED_DEG of the axes) runs on this far into the face it meets
                               # (a 2 deg facade leaves a wedge of 3-7 mm to a wall across it: the rooms close with an overlap)
ANGLED_JOIN_SLACK_M = 0.05     # S2 review: two near-axis walls that already stop at each other's faces meet at an L corner when the
                               # other's centre line lies within this much past its end cap (the caps then touch at a point)
ANGLED_JOIN_GAP_M = 0.60       # ... and that overlap or stop at most this far apart along the line with wall material of another
                               # piece across the gap (a crossing wall's thickness, ``PAIR_WIDTH_M``: a face pair is cut there) are one wall
ANGLED_JOIN_TOUCH_M = 0.05     # ... any pieces that touch or stop this near each other (a step, a duplicate) are one wall (walls only)
ANGLED_LINE_GAP_M = 3.0        # S2 review: one drawn line is decided as a whole across gaps up to this (the openings reader's
                               # largest gap, ``openings.GAP_MAX_M``: a window or a door in the line): every piece of it is
                               # built at the line's angle or on the axis, never piece by piece. The gap stays a gap
# R26-D (15 Dec 2026): the thresholds of the angled rebuild's page-level guard (defaults.yaml ``angled_rebuild:`` over this BUILTIN,
# read through ``rebuild_params()``; tests/test_structure_r26d_20261215.py pins the copies)
REBUILD_BUILTIN = {
    "cover_dilate_m": 0.03,                    # only the mask pixels inside an angled wall's own footprint (its centre line, half its
                                               # thickness, this much more, at most its thickness) leave the axis mask
    "end_reach_m": 0.60,                       # an angled wall's end that stops short of a wall it meets runs on to it within this
    "angled_rebuild_max_loss_share": 0.02,     # a page whose drawn wall length falls by more than this share against the axis-only
                                               # walls, or whose closed faces fall, keeps the axis-only walls (logged, decided by code)
    "remnant_min_m": 0.25,                     # a remnant of the mask touching an angled wall stays as a wall of its own when this long
    "remnant_covered_share": 0.9,              # a dropped remnant with this share of its pixels inside the walls built is covered, not lost
    "face_close_m": 0.03,                      # closed faces are counted with each wall grown by this (a near-axis wedge is no gap)
    "face_min_m2": 0.5,                        # ... a closed face smaller than this is no room
    "whole_open_max_share": 0.5,               # core._fewer_open: where a plan has no labelled building, a closure pass counts only when
                                               # at most this share of the open labels stay open (one room closed is no reading)
    "run_on_ink_share": 0.8,                   # a run-on beyond ANGLED_JOIN_M needs drawn wall material (mask ink) along this share of
                                               # the extra run, and no door arc over it; else the end stops at the old reach
}
SEGMENT_ANGLE_TOL_DEG = 1.0

# Walls drawn as face lines (docs/milestone10.md §3.1 item 11, found on real02)
PAIR_WIDTH_M = (0.05, 0.60)    # two parallel faces of one layer this far apart ...
PAIR_OVERLAP_M = 0.4           # ... overlapping this much make a wall piece on their own (a primary pair)
PAIR_MIN_M = 0.02              # shorter overlaps are noise; a secondary pair (< 0.4 m) must touch the wall network
PAIR_ANGLE_DEG = 1.0
NOTATION_ROLES = ("text", "dimension", "axis")   # layers whose lines are the drawing's notation, never a wall's faces
PAIR_SAME_M = 0.001            # face pieces of one line closer than this are one face (duplicates, split lines)
PAIR_TOUCH_M = 0.01
PAIR_EXTEND_M = 0.6            # a face running on past its partner fills the band up to wall material this far
PAIR_CONFIDENCE = 0.8
CLOSED_ENDS_M = 0.001          # a polyline whose ends meet this close counts as closed
COLUMN_SIDE_M = (0.15, 0.80)
COLUMN_RECT_SHARE = 0.95       # a column outline fills >= 95 % of its minimum rectangle
COLUMN_BAND_SHARE = 0.8        # ... and a wall piece ends on it across >= 80 % of its thickness
COLUMN_LOOP_LONG_M = 3.0       # real10: four LINEs closing an empty rectangle 0.15-0.80 m thick and up to 3 m long
COLUMN_LOOP_SNAP_M = 0.002     # ... (an exploded drawing's column or shear wall; corners meet within 2 mm)
COLUMN_LOOP_INNER_M = 0.15     # ... with no stroke of this length lying wholly inside it
COLUMN_LAYER_SHARE = 0.5       # ... on a layer at least half of whose short strokes are the edges of such boxes
TREAD_MIN = 4                  # real10: >= 4 parallel lines at an even pitch of 0.18-0.40 m (each step within 15 % of
TREAD_PITCH_M = (0.18, 0.40)   # the first, overlapping >= 50 %) are stair treads or slats, never wall faces
TREAD_EVEN = 0.15
TREAD_OVERLAP = 0.5
WIDE_BAND_LINES = 3             # 3 Nov 2026: >= 3 short parallel strokes side by side, wider than 0.6 m and than long,
WIDE_BAND_END_M = 0.05          # ... each ending with its pair within 5 cm, are drawn detail (a stair's newel and rails)
WIDE_BAND_STUB_M = 0.4          # ... and so is a piece this thick between one such stroke and a long face, in such a band
ALONG_SHARE = 0.5              # real10: a second wall layer's pieces lie >= 50 % within 5 cm of the chosen layer's
OWN_PAIR_SHARE = 0.7           # 2 Nov 2026: a thinly labelled plan's own best layer joins the document's at this pair share
ALONG_M = 0.05                 # walls (the same walls drawn twice: masonry inside plaster)
COLUMN_GAP_M = 0.05            # real10: a wall's masonry faces stop up to 5 cm short of the column or wall they meet
LAYER_EXPLAINS = 0.70          # the wall layer must close around >= 70 % of the labelled rooms
RAY_COUNT = 32                 # a label is closed in when >= 75 % of 32 rays from it hit wall within 30 m
RAY_HIT_SHARE = 0.75
RAY_REACH_M = 30.0
BRIDGE_M = 3.0                 # ... and a ray through a door or window gap (<= 3 m, openings.GAP_MAX_M) in a band hits
NEVER_PLOTTED_LAYERS = ("DEFPOINTS",)
FACE_KINDS = ("face_pair", "face_join", "column")
DIMENSION_LAYER_SHARE = 0.2    # a layer this share of whose straight strokes draw dimensions is a dimension layer
GRID_CROSS_MIN = 6             # real10 (1 Nov 2026): a layer whose wall pieces cross straight through each other at
GRID_CROSS_SHARE = 0.5         # >= 6 places and in >= 50 % of the places they meet is an axis grid, never the walls
GRID_END_M = 0.5               # ... (a crossing lies >= 0.5 m plus the other piece's width from both pieces' ends)


@dataclass
class WallPrim:
    """One drawn thing that is wall material, in page metres."""
    kind: str                                   # hatch | fill | outline | dxf_hatch | raster
    entity: str                                 # "hatch:3", the stroke id, or "raster:mask"
    stroke_ids: list[str]
    method: str                                 # vector | raster
    confidence: float
    polygons: list[list[tuple[float, float]]] = field(default_factory=list)   # filled even-odd (one primitive)
    lines: list[tuple[tuple[float, float], tuple[float, float]]] = field(default_factory=list)  # hatch lines
    mask: Optional[MaskLayer] = None            # raster: the page's own mask, page metres
    direction_deg: Optional[float] = None       # hatch direction
    step_m: Optional[float] = None              # hatch comb step
    layer: Optional[str] = None                 # face pairs: the wall layer chosen by evidence
    faces: list = field(default_factory=list)   # face pairs: the edges of the piece (snap targets), page metres
    note: Optional[str] = None                  # face pairs: the layer choice (and the runner-up)

    def describe(self) -> dict:
        out = {"entity": self.entity, "kind": self.kind, "method": self.method, "confidence": self.confidence,
               "strokes": len(self.stroke_ids)}
        if self.direction_deg is not None:
            out["direction_deg"] = round(self.direction_deg, 1)
            out["step_mm"] = round(self.step_m * 1000.0, 1)
        if self.layer is not None:
            out["layer"] = self.layer
        return out


@dataclass
class WallMask(MaskLayer):
    """The wall mask plus where its pixels came from (``prim_index`` = 1 + index into ``prims``, 0 = none)."""
    prim_index: object = None
    prims: list = field(default_factory=list)
    dropped_strokes: set = field(default_factory=set)   # primitive strokes whose component was dropped
    notes: list = field(default_factory=list)


# --------------------------------------------------------------------------
# Small geometry helpers
# --------------------------------------------------------------------------

def _scale_pts(pts, s: float) -> list[tuple[float, float]]:
    return [(float(x) * s, float(y) * s) for x, y in pts]


def _luminance(rgb) -> float:
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _chroma(rgb) -> float:
    return max(rgb) - min(rgb)


def _angle_mod180(a, b) -> float:
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0


def _angle_diff180(a: float, b: float) -> float:
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _is_straight(st: Stroke) -> bool:
    if st.kind == "line":
        return True
    if st.closed or len(st.pts) != 2:
        return False
    return st.kind in ("polyline", "curve") and st.arc is None


def segments_of(st: Stroke) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Straight pieces of a stroke (closing edge included for closed strokes); flattened arcs give their chords."""
    pts = list(st.pts)
    if st.closed and len(pts) > 2:
        pts = pts + [pts[0]]
    return [(pts[i], pts[i + 1]) for i in range(len(pts) - 1) if pts[i] != pts[i + 1]]


def fill_polygons(st: Stroke, s: float = 1.0) -> list[list[tuple[float, float]]]:
    """Polygons a filled stroke covers (page units x s)."""
    pts = _scale_pts(st.pts, s)
    if len(pts) >= 3:
        return [pts]
    return []


# --------------------------------------------------------------------------
# 1. Primitives
# --------------------------------------------------------------------------

def wall_primitives(page: GenericPage, units_to_m: float, dimension_ids: frozenset = frozenset(),
                    decisions=None) -> list[WallPrim]:
    """All wall primitives of a page, in page metres (see the module docstring for the rules). ``dimension_ids``:
    the strokes that draw dimension lines and their end marks (``scale.find_dimensions``), never wall faces.
    ``decisions`` (5 Nov 2026, Milestone 14 R3): the level's ``decisions.DecisionLog``; every face-line pair the
    face-pair reader considers becomes a ``wall_or_notation`` record in it."""
    s = float(units_to_m)
    prims: list[WallPrim] = []
    if page.wall_mask is not None:
        m = page.wall_mask
        mask_m = MaskLayer(mask=m.mask, origin=(m.origin[0] * s, m.origin[1] * s), px=m.px * s)
        prims.append(WallPrim(kind="raster", entity="raster:mask", stroke_ids=[], method="raster",
                              confidence=RASTER_CONFIDENCE, mask=mask_m))
    used: set[str] = set()
    owners: dict = {}
    prims.extend(_dxf_hatches(page, s, used, owners))
    prims.extend(band_hatches(page, s, used, prims, decisions=decisions))
    prims.extend(_ring_walls(page, s, used))
    prims.extend(_hatch_groups(page, s, used))
    prims.extend(_dark_fills(page, s, used, owners))
    prims.extend(_outline_walls(page, s, used))
    if page.wall_mask is None and not page.source_kind.startswith("raster"):
        prims, choice = face_pair_walls(page, s, prims, dimension_ids, decisions)
        page.wall_notes.extend(_vote_notes(choice))
    return prims


def _vote_notes(choice: dict) -> list[str]:
    """The decisions of the wall-layer vote that no wall carries (a frame kept, a frame left out, a paper-room revote that
    stood), as evidence notes for the reading (round R26-B review: they were lost with the choice dict)."""
    out = []
    kept = choice.get("frames_kept")
    if kept:
        out.append("sheet frame kept as a wall candidate (rule sheet_frame): layer(s) "
                   + ", ".join(repr(f["layer"]) for f in kept["frames"]) + f"; {kept['reason']}")
    if choice.get("frame_confirmed"):
        out.append(f"sheet frame (rule sheet_frame): {choice['frame_confirmed']}")
    rv = choice.get("wall_layer_revote")
    if rv:
        out.append(f"wall_layer_revote: {rv['reason']} (room {rv['room_m2']:.0f} m2, labelled rooms {rv['labelled_m2']:.0f} m2); "
                   f"result: {rv['result']}")
    return out


def _entity_base(stroke_id: str) -> str:
    """Paths of one DXF HATCH share the id before '#' (``ent:1A2B#0``, ``ent:1A2B#1``)."""
    return stroke_id.split("#", 1)[0]


def _dxf_hatches(page: GenericPage, s: float, used: set, owners: Optional[dict] = None) -> list[WallPrim]:
    if not page.wall_hint_layers:
        return []
    hint = {name.upper() for name in page.wall_hint_layers}
    groups: dict[str, list[Stroke]] = {}
    for st in page.strokes:
        if st.layer and st.layer.upper() in hint and st.fill is not None and len(st.pts) >= 3:
            groups.setdefault(_entity_base(st.id), []).append(st)
    out = []
    for base, strokes in groups.items():
        # 19 Nov 2026 (review A3, OA3-04: real13's section arrows, solid 50 x 25 cm triangles on KOLON, were walls).
        # Review A4 (A4FC-2: real14's flues, a half hatch in each 25 x 25 cm square drawn on 'baca', were dropped): a
        # fill inside a drawn square or a closed wall outline belongs to that outline (``symbol_owned``)
        polys = [p for st in strokes for p in fill_polygons(st, s)
                 if not symbol_fill(p) or symbol_owned(p, page, s, owners)]
        if not polys:
            used.update(st.id for st in strokes)        # 19 Nov 2026 (A4C-06): a symbol makes no other primitive
            continue
        used.update(st.id for st in strokes)
        out.append(WallPrim(kind="dxf_hatch", entity=base, stroke_ids=[st.id for st in strokes], method="vector",
                            confidence=DXF_HATCH_CONFIDENCE, polygons=polys))
    return out


# Round G1 (W1, 30 Nov 2026; the bench: 49 drawings put the wall hatch on a layer whose name says nothing of walls -
# 'TARAMA', 'HATCH', a floor-hatch name - so the walls were rebuilt from face-line pairs, worse: walls .82 vs .88, doors
# .87 vs .94): a DXF hatch is wall fill by its geometry when its layer's name says nothing against it.
# G1 review (1 Dec 2026, W1: with the walls already found, a counter, a wardrobe in a niche, door thresholds, stair
# treads, a planter strip and a section drawn beside the plan were taken as walls, because a layer was judged on the walls
# found before it plus its own bands, in the order of the band counts): each band is judged against all the other
# material (``band_not_wall``) and each layer only on what it adds to the walls found before W1 (``band_hatches``).
BAND_WIDTH_M = (0.05, 0.60)      # a wall-fill band: its mean width (area / half its boundary) is a wall's ...
BAND_ROOM_ERODE_M = 0.30         # ... eroded by half the widest wall, (almost) nothing of it is left: no room-sized area
BAND_ROOM_SHARE = 0.05           # ... (at most this share of its area: a wet floor, a floor or roof pattern, a terrace)
BAND_FACE_M = 0.02               # ... this share of its boundary runs within this of drawn lines (the wall faces) ...
BAND_FACE_SHARE = 0.6
BAND_NOT_ROLES = frozenset({"furniture", "sanitary", "stair", "door", "window", "glass", "dimension", "axis", "text",
                            "site", "sill", "section", "finish"})   # ... and its layer names none of these roles ...
BAND_NOT_WORDS = frozenset({     # ... nor a counter, a cupboard, a threshold, a skirting, a tread or a planter
    "TEZGAH", "TEZGAHLAR", "DOLAP", "DOLAPLAR", "GARDROP", "VESTIYER", "ESIK", "ESIKLER", "SUPURGELIK", "BASAMAK",
    "RIHTIM", "SAKSI", "CICEKLIK", "COUNTER", "COUNTERS", "COUNTERTOP", "WORKTOP", "CABINET", "CABINETS", "CUPBOARD",
    "WARDROBE", "CLOSET", "THRESHOLD", "THRESHOLDS", "SKIRTING", "TREAD", "TREADS", "PLANTER", "PLANTERS"})
BAND_CONFIDENCE = 0.9
BAND_APART_SHARE = 0.5           # ... and part this share of the labelled rooms from their nearest labelled neighbour
BAND_ALONG_M = 0.03              # a bar touches other material within this ...
BAND_ALONG_SHARE = 0.5           # ... along this share of a long side: it stands against a wall (a counter, a cupboard,
#                                  a planter on a facade, treads side by side): no wall
BAND_INSIDE_SHARE = 0.5          # a band this much inside other material (insulation in a wall, a column on it): no wall
BAND_JAMB_FREE = 0.2             # a bar whose long sides touch at most this share, and whose two ends run on into
BAND_JAMB_PROBE_M = 0.5          # ... material along its axis for at least this (or 3 x its width): it fills the gap
#                                  between two jambs (a threshold, a door's marble strip): no wall
BAND_FACE_INSIDE_SHARE = 0.9     # a bar this much inside one face of the other material that parts none of the face's
#                                  labels from another runs wall to wall inside one room (a tread, a shelf): no wall
BAND_OUTSIDE_SHARE = 0.5         # a band this much outside the building (the labelled parts of the walls): no wall
BAND_COPY_SHARE = 0.1            # two bands differing by at most this share of their area are copies of one hatch
BAND_ISOLATED_MAX_M = 1.0        # a piece shorter than this both ways touching no other material: a column, a stub
BAND_OPENING_MAX_M = 3.0         # a longer one touching nothing needs wall material on its axis within this of an end
BAND_RULES = ("w1_wall_fill", "w1_inside_material", "w1_along_material", "w1_between_jambs", "w1_inside_one_room",
              "w1_outside_outline", "w1_layer_adds_too_little", "w1_isolated_piece")


def parted_flags(anchors: list, geoms: list) -> list[bool]:
    """Per label anchor: parted from its nearest other anchor by wall material (the straight line between them crosses
    one of ``geoms``). Pure."""
    from shapely.geometry import LineString

    if len(anchors) < 2 or not geoms:
        return [False] * len(anchors)
    tree = STRtree(geoms)
    out = []
    for i, a in enumerate(anchors):
        j = min((k for k in range(len(anchors)) if k != i), key=lambda k: math.dist(a, anchors[k]))
        seg = LineString([a, anchors[j]])
        out.append(any(geoms[int(k)].intersects(seg) for k in tree.query(seg)))
    return out


def rooms_apart(anchors: list, geoms: list) -> int:
    """How many label anchors are parted from their nearest other anchor by wall material (``parted_flags``): the
    partitions are drawn. Pure."""
    return sum(parted_flags(anchors, geoms))


def _bar(poly):
    """``(centre, axis unit, length, width, long sides, short-side midpoints)`` of a bar-shaped band (it fills >= 80 %
    of its minimum rotated rectangle), or None (a corner, a T, a network of walls)."""
    from shapely.geometry import LineString

    rect = poly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon" or poly.area < 0.8 * rect.area:
        return None
    c = list(rect.exterior.coords)[:4]
    sides = sorted(((c[i], c[(i + 1) % 4]) for i in range(4)), key=lambda e: math.dist(*e))
    width, length = math.dist(*sides[0]), math.dist(*sides[-1])
    if length <= 1e-9 or width <= 1e-9:
        return None
    a, b = sides[-1]
    axis = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
    cen = rect.centroid
    mids = [((e[0][0] + e[1][0]) / 2.0, (e[0][1] + e[1][1]) / 2.0) for e in sides[:2]]
    return (cen.x, cen.y), axis, length, width, [LineString(e) for e in sides[2:]], mids


def band_not_wall(poly, others, labels: Optional[list] = None) -> Optional[str]:
    """Why a band is no wall against ``others`` (the union of all the other wall material: the walls found before and
    every other candidate band of any layer), or None. Pure. ``labels``: the label anchors (page metres), for the
    one-room test. In order: inside other material (``BAND_INSIDE_SHARE``); a bar standing against other material
    along a long side (``BAND_ALONG_SHARE`` within ``BAND_ALONG_M``: a counter, a cupboard, a planter on a facade, treads
    side by side; a wall's leaf beside another too); a bar whose long sides are free and whose two ends run on into
    material along its axis (``BAND_JAMB_PROBE_M``: a threshold between two jambs); a bar lying inside one face of the
    other material that parts no two of the face's labels (a tread or a shelf from wall to wall in one room)."""
    if poly is None or poly.is_empty or others is None or others.is_empty:
        return None
    if poly.intersection(others).area >= BAND_INSIDE_SHARE * poly.area:
        return "w1_inside_material"
    bar = _bar(poly)
    if bar is None:
        return None
    (cx, cy), axis, length, width, longs, mids = bar
    if poly.distance(others) > BAND_ALONG_M:
        if length < BAND_ISOLATED_MAX_M:
            return "w1_isolated_piece"                 # a column or a stub standing alone, in a room or an opening
        # a longer bar touching nothing is a pier between two openings only when wall material lies on its axis beyond
        # an end within an opening's width; else it stands free (a parapet or planter strip, a garden wall)
        from shapely.geometry import LineString
        ends_in_line = 0
        for mx, my in mids:
            d = math.hypot(mx - cx, my - cy)
            if d > 1e-9:
                ux, uy = (mx - cx) / d, (my - cy) / d
                if LineString([(mx, my), (mx + ux * BAND_OPENING_MAX_M, my + uy * BAND_OPENING_MAX_M)]).intersects(
                        others):
                    ends_in_line += 1
        if ends_in_line == 0:
            return "w1_isolated_piece"
    near = others.buffer(BAND_ALONG_M)
    along = max(side.intersection(near).length / side.length for side in longs if side.length > 0)
    if along >= BAND_ALONG_SHARE:
        return "w1_along_material"
    if along <= BAND_JAMB_FREE:
        reach = max(BAND_JAMB_PROBE_M, 3.0 * width)
        ends = 0
        for mx, my in mids:
            d = math.hypot(mx - cx, my - cy)
            if d <= 1e-9:
                continue
            ux, uy = (mx - cx) / d, (my - cy) / d
            if all(others.distance(Point(mx + ux * t, my + uy * t)) <= 0.01 for t in (0.5 * width, reach)):
                ends += 1
        if ends == 2:
            return "w1_between_jambs"
    if labels:
        for g in getattr(others, "geoms", [others]):
            if g.geom_type != "Polygon":
                continue
            for ring in g.interiors:
                face = Polygon(ring)
                if poly.intersection(face).area < BAND_FACE_INSIDE_SHARE * poly.area:
                    continue
                inside = [Point(p) for p in labels if face.contains(Point(p))]
                pieces = face.difference(poly.buffer(0.01))
                holders = [q for q in getattr(pieces, "geoms", [pieces]) if any(q.contains(p) for p in inside)]
                if len(holders) < 2:
                    return "w1_inside_one_room"
    return None


SEEN_RAYS = 72                   # the area the labels see: this many rays from each label to the first wall material
SEEN_SMOOTH = 1                  # ... each ray no longer than the shortest of its neighbours on either side (5 deg)


def seen_area(anchors: list, geoms: list, rays: int = SEEN_RAYS, reach: float = RAY_REACH_M):
    """The area the label anchors see of ``geoms`` (G1 review, W1): from each anchor, ``rays`` rays to the first piece
    of material within ``reach``; a ray that hits nothing (an opening) takes its neighbours' distance, so the area
    closes across doors and windows; a label inside material or seeing nothing adds nothing. Pure."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    solid = [g for g in geoms if g is not None and not g.is_empty]
    if not solid or not anchors:
        return Polygon()
    tree = STRtree(solid)
    polys = []
    for x, y in anchors:
        origin = Point(x, y)
        if any(solid[int(k)].contains(origin) for k in tree.query(origin)):
            continue
        dists: list[Optional[float]] = []
        for k in range(rays):
            t = 2.0 * math.pi * (k + 0.5) / rays
            ray = LineString([(x, y), (x + reach * math.cos(t), y + reach * math.sin(t))])
            best = None
            for j in tree.query(ray):
                hit = solid[int(j)].intersection(ray)
                if not hit.is_empty:
                    d = origin.distance(hit)
                    best = d if best is None or d < best else best
            dists.append(best)
        known = [k for k, d in enumerate(dists) if d is not None]
        if len(known) < 3:
            continue
        full = []
        for k in range(rays):
            d = dists[k]
            if d is None:                               # an opening: its nearest neighbours' distance
                d = min(dists[j] for j in known if min(abs(j - k), rays - abs(j - k))
                        == min(min(abs(i - k), rays - abs(i - k)) for i in known))
            full.append(d)
        pts = []
        for k in range(rays):                           # a narrow spike through an opening is cut back (the least of
            d = min(full[(k + j) % rays] for j in range(-SEEN_SMOOTH, SEEN_SMOOTH + 1))   # its neighbours)
            t = 2.0 * math.pi * (k + 0.5) / rays
            pts.append((x + d * math.cos(t), y + d * math.sin(t)))
        poly = Polygon(pts).buffer(0)
        if not poly.is_empty:
            polys.append(poly)
    return unary_union(polys) if polys else Polygon()


BUILDING_CLOSE_M = 0.5           # the walls' own enclosure: gaps up to twice this (doors) bridged
BUILDING_MARGIN_M = 1.0          # a band is in the building within this of what the labels see (walls up to 0.6 m thick
#                                  behind it, a room corner the seen area cuts)


def building_area(anchors: list, geoms: list):
    """The building as far as the walls and the labels tell (G1 review, W1): what the labels see (``seen_area``) and the
    filled outline of every part of the walls (gaps up to 2 x ``BUILDING_CLOSE_M`` bridged) that holds a label (an
    unlabelled room inside it too; a section or a roof plan drawn beside holds none). Pure."""
    from shapely.ops import unary_union

    solid = [g for g in geoms if g is not None and not g.is_empty]
    if not solid:
        return Polygon()
    pieces = [seen_area(anchors, solid)]
    closed = unary_union(solid).buffer(BUILDING_CLOSE_M, join_style=2).buffer(-BUILDING_CLOSE_M, join_style=2)
    for g in getattr(closed, "geoms", [closed]):
        if g.geom_type != "Polygon" or g.is_empty:
            continue
        filled = Polygon(g.exterior)
        if any(filled.contains(Point(p)) for p in anchors):
            pieces.append(filled)
    return unary_union([p for p in pieces if not p.is_empty])


def _hatch_path(st: Stroke) -> bool:
    """A boundary path of a DXF HATCH (the reader ids them '<entity>#<path>'), not filled by the reader (its layer names
    no wall and it is no solid fill)."""
    return "#" in st.id and st.fill is None and st.closed and len(st.pts) >= 3 and st.arc is None


def band_polygon(strokes: list[Stroke], s: float):
    """The area one hatch fills: its paths even-odd (an outer path less the islands inside it), metres."""
    from shapely.ops import unary_union

    polys = []
    for st in strokes:
        try:
            p = Polygon(_scale_pts(st.pts, s)).buffer(0)
        except (ValueError, TypeError):
            continue
        if not p.is_empty and p.area > 0:
            polys.append(p)
    if not polys:
        return None
    area = polys[0]
    for p in polys[1:]:
        area = area.symmetric_difference(p)
    return unary_union([area]).buffer(0)


def band_like(poly) -> Optional[str]:
    """Why a hatch's area is no wall band (None: it is one): a mean width outside ``BAND_WIDTH_M`` or parts wider than
    the widest wall (``BAND_ROOM_ERODE_M``: a room-sized area). Pure."""
    if poly is None or poly.is_empty or poly.area <= 0:
        return "empty"
    boundary = poly.boundary.length
    width = poly.area / (boundary / 2.0) if boundary > 0 else 0.0
    if not BAND_WIDTH_M[0] <= width <= BAND_WIDTH_M[1]:
        return f"mean width {width:.2f} m"
    core = poly.buffer(-BAND_ROOM_ERODE_M, join_style=2)
    if not core.is_empty and core.area > BAND_ROOM_SHARE * poly.area:
        return f"room-sized ({core.area:.2f} m2 wider than {2 * BAND_ROOM_ERODE_M:.2f} m)"
    return None


def band_layer_refused(layer: Optional[str]) -> bool:
    """A layer whose name says it is no wall fill (``BAND_NOT_ROLES``, ``BAND_NOT_WORDS``): its hatches are never read
    as walls. The name is used only this way (to refuse), never to adopt a layer."""
    from wenart.ingest.generic import layer_names as LN

    return bool(LN.layer_roles(layer) & BAND_NOT_ROLES) or bool(LN._words(layer or "") & BAND_NOT_WORDS)


def _record_band(decisions, layer: str, base: str, poly, rule: str, answer: str, features: dict) -> None:
    """One ``wall_fill`` record per band considered (G1 review: W1's decisions in the Milestone 14 decision log)."""
    if decisions is None or poly is None or poly.is_empty:
        return
    from wenart.ingest.generic import decisions as DEC

    bar = _bar(poly)
    c = poly.representative_point()
    if bar is not None:
        (cx, cy), (ux, uy), length, _w, _l, _m = bar
        line = [[cx - ux * length / 2, cy - uy * length / 2], [cx + ux * length / 2, cy + uy * length / 2]]
    else:
        line = [[c.x, c.y], [c.x, c.y]]
    decisions.add_fill({"kind": DEC.KIND_FILL, "id": base, "layer": layer, "rule": rule, "rule_answer": answer,
                        "rule_confidence": DEC.rule_confidence(rule), "final_answer": None,
                        "decided_by": DEC.DECIDED_RULE, "features": {k: DEC._num(v) for k, v in features.items()},
                        "place_page": [round(c.x, 4), round(c.y, 4)], "line_page": line})


def band_hatches(page: GenericPage, s: float, used: set, prims: list, decisions=None) -> list[WallPrim]:
    """Round G1 (W1, 30 Nov 2026), G1 review (1 Dec 2026): wall fill recognised by geometry. The hatches of a DXF page
    that the reader did not fill, on a layer whose name says nothing against it (``band_layer_refused``: the name only
    refuses), are candidate bands when each is of wall width (``band_like``: no room-sized area) and its boundary runs
    on drawn lines (``BAND_FACE_SHARE`` within ``BAND_FACE_M``: the wall faces; lines on refused layers do not count).
    Each band is then judged against all the other material (``band_not_wall``: inside it, standing against it, between
    two jambs, inside one room) and against the building (``BAND_OUTSIDE_SHARE`` outside the labelled parts of the walls
    found before and its layer's bands: a section or a roof plan drawn beside, a parapet or a planter strip outside).
    Each layer is judged only on what it adds to the wall primitives found before W1 (``prims``), never on another
    layer's bands, so the order does not matter: it must close in ``LAYER_EXPLAINS`` of the labelled rooms those
    walls leave open and of all the labelled rooms with them, and part ``BAND_APART_SHARE`` of the rooms those walls
    leave unparted (and of all with them; an outer ring alone, insulation hatched in the outer walls, parts none).
    With the walls already found closing every label in, a layer adds nothing and is not read. Every band considered is
    a ``wall_fill`` decision record (``decisions``); each adopted layer is logged (``WallPrim.note``)."""
    if not str(getattr(page, "source_kind", "") or "").startswith("dxf"):
        return []
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    from wenart.ingest.generic import layer_names as LN

    hint = {name.upper() for name in page.wall_hint_layers}
    groups: dict[tuple, list[Stroke]] = {}
    for st in page.strokes:
        if st.id in used or not _hatch_path(st) or not st.layer or st.layer.upper() in hint:
            continue
        if band_layer_refused(st.layer):
            continue
        groups.setdefault((st.layer, _entity_base(st.id)), []).append(st)
    if not groups:
        return []
    labels = _labels_m(page, s)
    if not labels:
        return []
    lines = []
    for st in page.strokes:
        if "#" in st.id or len(st.pts) < 2 or LN.layer_roles(st.layer) & set(NOTATION_ROLES) \
                or band_layer_refused(st.layer):
            continue
        pts = _scale_pts(st.pts, s)
        if st.closed:
            pts = pts + [pts[0]]
        lines.extend(LineString([a, b]) for a, b in zip(pts, pts[1:]) if a != b)
    tree = STRtree(lines) if lines else None
    cands: list[tuple] = []                              # (layer, base, strokes, polys, poly)
    for (layer, base), strokes in groups.items():
        poly = band_polygon(strokes, s)
        if band_like(poly) is not None or tree is None:
            continue
        near = [lines[int(k)] for k in tree.query(poly.buffer(BAND_FACE_M))]
        if not near:
            continue
        faces = unary_union([ln.buffer(BAND_FACE_M, cap_style=2) for ln in near])
        edge = poly.boundary
        if edge.length <= 0 or edge.intersection(faces).length < BAND_FACE_SHARE * edge.length:
            continue
        polys = [q for st in strokes for q in fill_polygons(st, s)]      # its paths, filled even-odd (as a hatch)
        cands.append((layer, base, strokes, polys, poly))
    if not cands:
        return []
    anchors = [b.anchor for b in labels]
    if len(anchors) < 2:
        return []                                       # one label parts nothing: the face pairs decide
    need = LAYER_EXPLAINS * len(labels)
    base_geoms = _prim_geoms(prims)
    base_solid = [g for g in base_geoms if g.geom_type == "Polygon"]
    base_closed = closed_in(anchors, base_geoms)
    base_parted = parted_flags(anchors, base_geoms)
    open_before = sum(1 for c in base_closed if not c)
    unparted_before = sum(1 for p in base_parted if not p)
    # each band against all the other material (the walls found before and every other candidate, any layer; a copy of
    # the same hatch on another layer is no other material)
    verdict: dict[int, Optional[str]] = {}
    for k, cand in enumerate(cands):
        poly = cand[4]
        rest = [c[4] for j, c in enumerate(cands)
                if j != k and c[4].symmetric_difference(poly).area > BAND_COPY_SHARE * max(poly.area, c[4].area)]
        verdict[k] = band_not_wall(poly, unary_union(base_solid + rest), anchors)
    by_layer: dict[str, list[int]] = {}
    for k, cand in enumerate(cands):
        by_layer.setdefault(cand[0], []).append(k)
    out = []
    for layer in sorted(by_layer):
        idx = [k for k in by_layer[layer] if verdict[k] is None]
        if idx:                                          # the building: what the labels see of the walls with the layer
            outline = building_area(anchors, base_solid + [cands[k][4] for k in idx])
            if not outline.is_empty:
                outline = outline.buffer(BUILDING_MARGIN_M, join_style=2)
                for k in idx:
                    if cands[k][4].difference(outline).area >= BAND_OUTSIDE_SHARE * cands[k][4].area:
                        verdict[k] = "w1_outside_outline"
            idx = [k for k in idx if verdict[k] is None]
        geoms = base_geoms + [cands[k][4] for k in idx]
        closed = closed_in(anchors, geoms) if idx else base_closed
        parted = parted_flags(anchors, geoms) if idx else base_parted
        added_closed = sum(1 for c, b in zip(closed, base_closed) if c and not b)
        added_parted = sum(1 for c, b in zip(parted, base_parted) if c and not b)
        ok = (bool(idx) and open_before > 0 and added_closed >= LAYER_EXPLAINS * open_before
              and sum(closed) >= need
              and (unparted_before == 0 or added_parted >= BAND_APART_SHARE * unparted_before)
              and sum(parted) >= BAND_APART_SHARE * len(anchors))
        feats = {"labels": len(anchors), "closed_before": len(anchors) - open_before, "closed_with": sum(closed),
                 "added_closed": added_closed, "parted_before": len(anchors) - unparted_before,
                 "parted_with": sum(parted), "added_parted": added_parted, "layer_bands": len(by_layer[layer])}
        for k in by_layer[layer]:
            lyr, base, _st, _pl, poly = cands[k]
            rule = verdict[k] or ("w1_wall_fill" if ok else "w1_layer_adds_too_little")
            width = poly.area / (poly.boundary.length / 2.0) if poly.boundary.length > 0 else 0.0
            _record_band(decisions, lyr, base, poly, rule, "wall" if rule == "w1_wall_fill" else "notation",
                         dict(feats, width=width, area=poly.area))
        if not ok:
            continue
        widths = sorted({round(cands[k][4].area / (cands[k][4].boundary.length / 2.0), 2) for k in idx})
        refused = sum(1 for k in by_layer[layer] if verdict[k] is not None)
        note = (f"wall fill recognised by its geometry on layer '{layer}' (rule W1, round G1; G1 review): {len(idx)} "
                f"hatch band(s) of wall width (mean widths {', '.join(f'{w:.2f}' for w in widths[:6])} m) on the drawn "
                f"wall faces, closing in {added_closed} labelled room(s) the walls found before it left open ({sum(closed)} "
                f"of {len(labels)} with them) and parting {added_parted} more from their nearest neighbour; {refused} "
                f"band(s) of the layer refused (inside or along other wall material, between jambs, inside one room, "
                f"outside the building); the layer's name was only checked for words that refuse it")
        for k in idx:
            _lyr, base, strokes, polys, _poly = cands[k]
            used.update(st.id for st in strokes)
            out.append(WallPrim(kind="dxf_hatch", entity=base, stroke_ids=[st.id for st in strokes], method="vector",
                                confidence=BAND_CONFIDENCE, polygons=polys, layer=layer, note=note))
    return out


SYMBOL_FILL_MAX_M2 = 0.30        # 19 Nov 2026 (review A3, OA3-04): a filled path this small ...
SYMBOL_FILL_MAX_VERTICES = 8     # ... with this few corners, one of them off a right or straight angle ...
SYMBOL_FILL_ANGLE_DEG = 15.0     # ... by more than this (or a triangle), is a symbol (a section arrow, a level mark)
SYMBOL_FILL_EVEN_DEG = 15.0      # 19 Nov 2026 (review A4, A4C-06): a convex polygon whose corners differ by at most this
#                                  is a column (an octagon, a hexagon) ...
SYMBOL_FILL_BAND = 0.6           # ... and a piece whose short side is at most this share of its long side ...
SYMBOL_FILL_BAND_FULL = 0.7      # ... filling this share of its box is a wall piece (a mitred end, a pier, a skew wall)
OWNER_MAX_M2 = 1.0               # 19 Nov 2026 (review A4, A4FC-2): a drawn square or closed outline this small on any
#                                  layer (any size on a wall layer) ...
OWNER_MIN_RATIO = 1.3            # ... at least this much bigger than a fill it holds owns that fill (a flue's half hatch)


def symbol_fill(poly) -> bool:
    """19 Nov 2026 (review A3, OA3-04): a filled path that is a drawing symbol, never a wall: under
    ``SYMBOL_FILL_MAX_M2``, a triangle or a polygon of at most ``SYMBOL_FILL_MAX_VERTICES`` corners with one corner off a
    right or straight angle by more than ``SYMBOL_FILL_ANGLE_DEG``. Column rectangles and orthogonal pieces, and round
    columns (many corners), stay walls (pure). ``poly``: a shapely polygon or a point list (metres)."""
    if isinstance(poly, (list, tuple)):
        if len(poly) < 3:
            return False
        try:
            poly = Polygon(poly).buffer(0)
        except (ValueError, TypeError):
            return False
    if poly is None or poly.is_empty or poly.geom_type != "Polygon" or poly.area > SYMBOL_FILL_MAX_M2:
        return False
    ring = list(poly.simplify(0.005).exterior.coords)[:-1]
    if len(ring) <= 3:
        return True
    if len(ring) > SYMBOL_FILL_MAX_VERTICES:
        return False
    angles = []
    for i in range(len(ring)):
        a, b, c = ring[i - 1], ring[i], ring[(i + 1) % len(ring)]
        v1, v2 = (a[0] - b[0], a[1] - b[1]), (c[0] - b[0], c[1] - b[1])
        n = math.hypot(*v1) * math.hypot(*v2)
        if n <= 1e-12:
            continue
        angles.append(math.degrees(math.acos(max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / n)))))
    if all(min(abs(ang - 90.0), abs(ang - 180.0)) <= SYMBOL_FILL_ANGLE_DEG for ang in angles):
        return False
    # 19 Nov 2026 (review A4, A4C-06: octagonal and hexagonal columns and mitred wall pieces were dropped): a convex
    # polygon of even corners is a column; a band (two long sides at wall spacing) is a wall piece
    if angles and len(ring) >= 5 and poly.convex_hull.area <= 1.02 * poly.area \
            and max(angles) - min(angles) <= SYMBOL_FILL_EVEN_DEG:
        return False
    rect = poly.minimum_rotated_rectangle
    short, long_ = sorted(_rect_sides(rect))
    if long_ > 0 and short <= SYMBOL_FILL_BAND * long_ and poly.area >= SYMBOL_FILL_BAND_FULL * rect.area:
        return False
    return True


def _fill_owners(page: GenericPage, s: float) -> tuple:
    """The drawn outlines a fill may belong to (``symbol_owned``), page metres: closed strokes, and open polylines
    drawing the four sides of their box (a flue's square with its diagonal), ``OWNER_MAX_M2`` at most or on a wall
    layer: ``(STRtree, [(polygon, on a wall layer)])``."""
    hint = {name.upper() for name in page.wall_hint_layers or ()}
    out = []
    for st in page.strokes:
        if st.fill is not None or st.arc is not None or len(st.pts) < 3:
            continue
        pts = _scale_pts(st.pts, s)
        wall = bool(st.layer and st.layer.upper() in hint)
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        bw, bh = max(xs) - min(xs), max(ys) - min(ys)
        if not wall and bw * bh > OWNER_MAX_M2:
            continue
        closed = st.closed or math.dist(pts[0], pts[-1]) <= 0.005
        poly = None
        if closed and len(pts) >= 3:
            try:
                poly = Polygon(pts).buffer(0)
            except (ValueError, TypeError):
                poly = None
        elif len(pts) >= 4 and bw > 0.02 and bh > 0.02:
            box = Polygon([(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))])
            edge = box.exterior.buffer(0.01)
            on = sum(LineString([a, b]).intersection(edge).length for a, b in zip(pts, pts[1:]))
            if on >= 0.75 * box.exterior.length:
                poly = box
        if poly is not None and poly.geom_type == "Polygon" and poly.area > 0:
            out.append((poly, wall))
    return (STRtree([p for p, _w in out]) if out else None), out


def symbol_owned(poly, page: GenericPage, s: float, owners: Optional[dict] = None) -> bool:
    """19 Nov 2026 (review A4, A4FC-2: real14's flues, two 25 x 25 cm squares on 'baca' each half hatched on the wall
    layer, lost their wall mass and became tall cabinets): a filled path ``symbol_fill`` calls a symbol belongs to a
    drawn square or a closed outline that holds it and is at least ``OWNER_MIN_RATIO`` times its area (the square of a
    flue, a wall's closed outline): it is part of that outline, no symbol. ``owners``: a cache dict for the page's
    outlines (``_fill_owners``)."""
    if isinstance(poly, (list, tuple)):
        if len(poly) < 3:
            return False
        try:
            poly = Polygon(poly).buffer(0)
        except (ValueError, TypeError):
            return False
    if poly is None or poly.is_empty:
        return False
    cache = owners if owners is not None else {}
    if "tree" not in cache:
        cache["tree"], cache["items"] = _fill_owners(page, s)
    tree, items = cache["tree"], cache["items"]
    if tree is None:
        return False
    for i in tree.query(poly):
        o, _wall = items[int(i)]
        if o.area >= OWNER_MIN_RATIO * poly.area and o.buffer(0.01).contains(poly):
            return True
    return False


# 20 Nov 2026 (pre-pod check, R03-03: real03's entrance lobby was sealed off from the Kat Holü by a wall built from a
# HIDDEN2 overhead beam outline on 'MYD - IZ-1'): a stroke on a hidden or dashed linetype (its resolved name, an xref's
# 'X$0$' prefix left out) draws what lies above or behind the cut (a beam, a soffit, a door's swing path): never a
# wall's face or outline, never a bridge across a gap
DASHED_LINETYPE_WORDS = ("HIDDEN", "DASH", "DOT", "CENTER", "PHANTOM", "DIVIDE", "BORDER", "ACAD_ISO", "GIZLI",
                         "KESIK", "NOKTA", "EKSEN")


def dashed_stroke(st) -> bool:
    """A stroke drawn on a hidden or dashed linetype (``DASHED_LINETYPE_WORDS`` in its resolved name) (pure)."""
    lt = getattr(st, "linetype", None)
    if not lt:
        return False
    name = str(lt).split("$")[-1].upper()
    return any(w in name for w in DASHED_LINETYPE_WORDS)


def _ring_group(stroke_id: str) -> str:
    """The block instance a DXF stroke was drawn in: ``INSERT:4B/3/7`` -> ``INSERT:4B/3``; a model-space entity is
    its own group."""
    return stroke_id.rsplit("/", 1)[0] if "/" in stroke_id else stroke_id


def _ring_walls(page: GenericPage, s: float, used: set) -> list[WallPrim]:
    """Walls drawn as closed outlines on a wall layer (real03, 10 Oct 2026): per block instance, one outline around
    the whole unit and one outline per room inside it, so the wall material is what lies between them. The closed
    wall-layer outlines of one block instance are filled even-odd as one primitive when some outline holds another
    and the filled area is a band of wall thickness (area / half its boundary length within ``OUTLINE_WIDTH_M``)."""
    if not page.wall_hint_layers:
        return []
    hint = {name.upper() for name in page.wall_hint_layers}
    groups: dict[str, list[tuple[Stroke, Polygon]]] = {}
    for st in page.strokes:
        if (st.id in used or not st.closed or st.fill is not None or st.arc is not None or len(st.pts) < 3
                or not st.layer or st.layer.upper() not in hint):
            continue
        poly = Polygon(_scale_pts(st.pts, s))
        if not poly.is_valid or poly.area <= 0:
            continue
        groups.setdefault(_ring_group(st.id), []).append((st, poly))
    out = []
    for key, members in groups.items():
        if len(members) < 2:
            continue
        polys = [p for _, p in members]
        if not any(a is not b and a.contains(b) for a in polys for b in polys):
            continue
        filled = polys[0]
        for p in polys[1:]:
            filled = filled.symmetric_difference(p)
        boundary = sum(p.length for p in polys)
        mean_width = filled.area / (boundary / 2.0) if boundary > 0 else 0.0
        if not OUTLINE_WIDTH_M[0] <= mean_width <= OUTLINE_WIDTH_M[1]:
            continue
        used.update(st.id for st, _ in members)
        out.append(WallPrim(kind="ring", entity=f"ring:{key}", stroke_ids=[st.id for st, _ in members],
                            method="vector", confidence=OUTLINE_CONFIDENCE,
                            polygons=[list(p.exterior.coords)[:-1] for p in polys], layer=members[0][0].layer,
                            note=(f"walls drawn as closed outlines on layer '{members[0][0].layer}': {len(polys)} "
                                  f"outlines of one block filled even-odd (mean wall {mean_width:.2f} m)")))
    return out


def _hatch_groups(page: GenericPage, s: float, used: set) -> list[WallPrim]:
    """Regular combs of short parallel strokes of one colour (§2.4.1)."""
    cands: dict[tuple, list[tuple[Stroke, float, tuple, tuple]]] = {}
    for st in page.strokes:
        if st.id in used or st.fill is not None or not _is_straight(st):
            continue
        a, b = _scale_pts([st.pts[0], st.pts[-1]], s)
        length = math.dist(a, b)
        if length <= 1e-9 or length > HATCH_MAX_LINE_M:
            continue
        colour = tuple(round(c, 2) for c in st.colour) if st.colour is not None else None
        cands.setdefault(colour, []).append((st, _angle_mod180(a, b), a, b))
    prims: list[WallPrim] = []
    for colour, items in cands.items():
        first = len(prims)
        remaining = items
        while len(remaining) >= HATCH_MIN_LINES:
            peak = _angle_peak([it[1] for it in remaining])
            if peak is None:
                break
            near = [it for it in remaining if _angle_diff180(it[1], peak) <= 1.5]
            centre = _circular_median180([it[1] for it in near])
            group = [it for it in remaining if _angle_diff180(it[1], centre) <= HATCH_ANGLE_TOL_DEG]
            if len(group) < HATCH_MIN_LINES:
                break
            ids = {id(it[0]) for it in group}
            remaining = [it for it in remaining if id(it[0]) not in ids]
            for comp in _spatial_groups(group):
                if len(comp) < HATCH_MIN_LINES:
                    continue
                step = _comb_step(comp, centre)
                if step is None or step > HATCH_MAX_STEP_M:
                    continue
                n = len(prims)
                prims.append(WallPrim(kind="hatch", entity=f"hatch:{n}", stroke_ids=[it[0].id for it in comp],
                                      method="vector", confidence=HATCH_CONFIDENCE,
                                      lines=[(it[2], it[3]) for it in comp], direction_deg=centre, step_m=step))
                used.update(it[0].id for it in comp)
        _attach_short_lines(prims[first:], items, used)            # same colour only
    return prims


def _attach_short_lines(prims: list[WallPrim], items, used: set, px: float = 0.01) -> None:
    """Hatch lines clipped at a wall corner are short, and on a quantised page their direction is noisy (real01:
    0.12 pt grid). With both ends off by up to about one comb step, a line of length L cannot show its direction
    better than atan(2 step / L), so a leftover line of the group's colour joins a group when its angle is within
    max(1 deg, atan(2 step / L)) of the group's and its midpoint touches the group's lines (2 px at 10 mm/px)."""
    if not prims:
        return
    xs = [p[0] for pr in prims for ln in pr.lines for p in ln]
    ys = [p[1] for pr in prims for ln in pr.lines for p in ln]
    x0, y0 = min(xs) - 3 * px, min(ys) - 3 * px
    px = _fit_px(px, max(xs) - x0, max(ys) - y0)
    w = int((max(xs) - x0) / px) + 4
    h = int((max(ys) - y0) / px) + 4
    labels = np.zeros((h, w), np.uint16)
    for k, pr in enumerate(prims):
        lines = [np.array([[int((a[0] - x0) / px), int((a[1] - y0) / px)],
                           [int((b[0] - x0) / px), int((b[1] - y0) / px)]], np.int32) for a, b in pr.lines]
        cv2.polylines(labels, lines, False, k + 1, 1, cv2.LINE_8)
    labels = cv2.dilate(labels, np.ones((5, 5), np.uint8))
    for st, ang, a, b in items:
        if st.id in used:
            continue
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        c, r = int((mid[0] - x0) / px), int((mid[1] - y0) / px)
        if not (0 <= r < h and 0 <= c < w) or labels[r, c] == 0:
            continue
        pr = prims[int(labels[r, c]) - 1]
        length = math.dist(a, b)
        tol = max(HATCH_ANGLE_TOL_DEG, math.degrees(math.atan2(2.0 * pr.step_m, length)))
        if _angle_diff180(ang, pr.direction_deg) <= tol:
            pr.lines.append((a, b))
            pr.stroke_ids.append(st.id)
            used.add(st.id)


def _angle_peak(angles: list[float]) -> Optional[float]:
    """Centre of the fullest 0.5 deg bin (mod 180), or None when no bin holds HATCH_MIN_LINES."""
    hist = np.zeros(360, dtype=np.int64)
    for a in angles:
        hist[int(a * 2.0) % 360] += 1
    # A peak may straddle two bins: use the sum over 3 neighbouring bins.
    wide = hist + np.roll(hist, 1) + np.roll(hist, -1)
    k = int(np.argmax(wide))
    if wide[k] < HATCH_MIN_LINES:
        return None
    return (k + 0.5) / 2.0


def _circular_median180(angles: list[float]) -> float:
    ref = angles[0]
    unwrapped = [ref + ((a - ref + 90.0) % 180.0 - 90.0) for a in angles]
    return statistics.median(unwrapped) % 180.0


def _spatial_groups(items, px: float = 0.01) -> list[list]:
    """Connected groups of lines (drawn 1 px wide at ``px``, 8-connected); hatch lines of one wall system touch."""
    xs = [p[0] for it in items for p in (it[2], it[3])]
    ys = [p[1] for it in items for p in (it[2], it[3])]
    x0, y0 = min(xs) - 2 * px, min(ys) - 2 * px
    px = _fit_px(px, max(xs) - x0, max(ys) - y0)
    w = int((max(xs) - x0) / px) + 3
    h = int((max(ys) - y0) / px) + 3
    img = np.zeros((h, w), np.uint8)
    lines = [np.array([[int((it[2][0] - x0) / px), int((it[2][1] - y0) / px)],
                       [int((it[3][0] - x0) / px), int((it[3][1] - y0) / px)]], np.int32) for it in items]
    cv2.polylines(img, lines, False, 255, 1, cv2.LINE_8)
    n, lab = cv2.connectedComponents(img, connectivity=8)
    groups: dict[int, list] = {}
    for it, ln in zip(items, lines):
        c, r = ln[0]
        groups.setdefault(int(lab[r, c]), []).append(it)
    return list(groups.values())


def _fit_px(px: float, width: float, height: float, max_pixels: float = 6e7) -> float:
    """Coarsen ``px`` so a canvas of width x height stays below ``max_pixels`` (huge DXF model spaces)."""
    while (width / px) * (height / px) > max_pixels:
        px *= 2.0
    return px


def _comb_step(items, direction_deg: float) -> Optional[float]:
    """Median distance between neighbouring distinct offsets perpendicular to the lines."""
    th = math.radians(direction_deg)
    nx, ny = -math.sin(th), math.cos(th)
    offs = sorted(nx * (it[2][0] + it[3][0]) / 2 + ny * (it[2][1] + it[3][1]) / 2 for it in items)
    uniq = [offs[0]]
    for o in offs[1:]:
        if o - uniq[-1] > 0.0005:
            uniq.append(o)
    if len(uniq) < 3:
        return None
    return float(statistics.median(np.diff(uniq)))


def _dark_fills(page: GenericPage, s: float, used: set, owners: Optional[dict] = None) -> list[WallPrim]:
    out = []
    for st in page.strokes:
        if st.id in used or st.fill is None or len(st.pts) < 3:
            continue
        if _luminance(st.fill) > FILL_MAX_LUMINANCE or _chroma(st.fill) > FILL_MAX_CHROMA:
            continue
        used.add(st.id)
        # 19 Nov 2026 (review A4, A4C-06: a black arrow dropped by ``_dxf_hatches`` came back here): the same symbol test
        if all(symbol_fill(p) and not symbol_owned(p, page, s, owners) for p in fill_polygons(st, s)):
            continue
        out.append(WallPrim(kind="fill", entity=st.id, stroke_ids=[st.id], method="vector",
                            confidence=FILL_CONFIDENCE, polygons=fill_polygons(st, s)))
    return out


def _outline_walls(page: GenericPage, s: float, used: set) -> list[WallPrim]:
    """Closed stroked thin polygons with nothing drawn inside them."""
    from wenart.ingest.generic import layer_names as LN

    cands = []
    conflicts: dict[str, list] = {}
    for st in page.strokes:
        if st.id in used or not st.closed or st.fill is not None or st.arc is not None or dashed_stroke(st):
            continue
        if not OUTLINE_MIN_VERTICES <= len(st.pts) <= OUTLINE_MAX_VERTICES:
            continue
        roles = LN.layer_roles(getattr(st, "layer", None))
        if roles & OUTLINE_NOT_WALL_ROLES and not roles & set(LN.WALL_ROLES):
            named = sorted(roles & THIN_CONFLICT_ROLES)
            # 21 Nov 2026 (dataset bench, 'wall read with another thickness': a 0.58 m wardrobe box on 'A-TEFRIS' beside a
            # wall read as one 0.77 m wall): a box on a layer whose name says furniture, sanitary ware, a stair, a door
            # or a window is that thing, never wall material
            # Round R26-B (7 Dec 2026): a closed polygon of a wall's size (0.05-0.60 m wide, >= 3 x longer) on such a layer is a
            # conflict of the layer's name with its geometry: logged, never silently dropped
            thin = Polygon(_scale_pts(st.pts, s)) if named else None
            if thin is not None and thin.is_valid and thin.area > 0:
                lo, hi = sorted(_rect_sides(thin.minimum_rotated_rectangle))
                if OUTLINE_WIDTH_M[0] <= lo <= OUTLINE_WIDTH_M[1] and hi >= THIN_POLYGON_LENGTH_FACTOR * lo \
                        and hi >= OUTLINE_MIN_LENGTH_M:
                    conflicts.setdefault((getattr(st, "layer", None) or "-", tuple(named)), []).append(st.id)
            continue
        poly = Polygon(_scale_pts(st.pts, s))
        if not poly.is_valid or poly.area <= 0:
            continue
        rect = poly.minimum_rotated_rectangle
        sides = _rect_sides(rect)
        if not (OUTLINE_WIDTH_M[0] <= min(sides) <= OUTLINE_WIDTH_M[1] and max(sides) >= OUTLINE_MIN_LENGTH_M):
            continue
        cands.append((st, poly))
    for (layer, named), ids in conflicts.items():
        what = " and ".join("sanitary ware" if r == "sanitary" else r for r in named)
        page.wall_records.append({"kind": "thin_polygon_layer", "layer": layer, "roles": list(named), "count": len(ids),
                                  "stroke_ids": list(ids)})
        page.warnings.append(f"conflict (rule thin_polygon_layer): {len(ids)} closed polygon(s) of a wall's size (0.05-0.60 m "
                             f"wide, >= {THIN_POLYGON_LENGTH_FACTOR:g} x longer) lie on layer '{layer}', whose name says "
                             f"{what}: read as that, not as walls ({', '.join(ids[:3])}{' ...' if len(ids) > 3 else ''}; "
                             f"every id in the report's wall_records)")
    if not cands:
        return []
    others = [st for st in page.strokes if st.pts]
    probes = []
    for st in others:                                   # one probe per stroke: the centre of its box
        x0, y0, x1, y1 = st.bbox()
        probes.append(Point((x0 + x1) / 2.0 * s, (y0 + y1) / 2.0 * s))
    tree = STRtree(probes)
    # 4 Nov 2026 (real17 L-1: the "8 NOLU DÜKKAN AİT DEPO" label boxes read as 2.83 m walls, their text filling 56 % of
    # them): a text inside the outline whose box fills >= ``TEXT_FRAME_SHARE`` of its area is framed by it, not written
    # in a wall or on a fixture (a "25" thickness text in a wall outline fills 4 %, real03's labelled 60 x 30 cm shafts
    # 15-17 %).
    texts = [(Point((tx.box[0] + tx.box[2]) / 2.0 * s, (tx.box[1] + tx.box[3]) / 2.0 * s),
              (tx.box[2] - tx.box[0]) * (tx.box[3] - tx.box[1]) * s * s) for tx in (page.texts or []) if tx.text.strip()]
    text_tree = STRtree([pt for pt, _ in texts]) if texts else None
    out = []
    for st, poly in cands:
        inner = poly.buffer(-0.002)
        if inner.is_empty:
            continue
        hit = any(others[int(j)] is not st for j in tree.query(inner, predicate="contains"))
        if hit:
            continue
        if text_tree is not None and any(texts[int(j)][1] >= TEXT_FRAME_SHARE * poly.area
                                         for j in text_tree.query(inner, predicate="contains")):
            continue
        used.add(st.id)
        out.append(WallPrim(kind="outline", entity=st.id, stroke_ids=[st.id], method="vector",
                            confidence=OUTLINE_CONFIDENCE, polygons=[list(poly.exterior.coords)[:-1]]))
    return out


def _rect_sides(rect) -> tuple[float, float]:
    if rect.geom_type != "Polygon":
        return (0.0, 0.0)
    c = list(rect.exterior.coords)
    return (math.dist(c[0], c[1]), math.dist(c[1], c[2]))


# --------------------------------------------------------------------------
# 1b. Walls drawn as face lines (docs/milestone10.md §3.1 item 11)
# --------------------------------------------------------------------------
#
# real02 draws every wall face as its own open line on one layer (``DBM_w_sld``: inner walls 10 cm, outer 15-20 cm),
# the columns as closed 40 cm squares on another (``A-BA``), and no hatch, fill or closed wall outline: none of the
# primitives above fires. Here the straight strokes of each layer are paired: two parallel face lines 0.05-0.60 m
# apart with nothing of their layer between them are a wall piece where they overlap (>= 0.4 m alone; a shorter
# piece only when it touches the wall network: the stub beside a door). A face that runs on past its partner fills
# the band up to the next wall material within 0.6 m (corners, T-junctions, a face hidden behind a wardrobe), never
# across a wider opening: door and window gaps stay gaps for ``openings``. Columns are small closed rectangles or
# fills of any layer (0.15-0.80 m) on which a wall piece ends.
#
# The wall layer is chosen by evidence, never by its name: per layer the pieces are built and the room labels are
# tested (32 rays from each label; a label is closed in when >= 75 % of them hit the layer's walls within 30 m and
# it does not lie in wall material; a gap of <= 3 m between two pieces of one wall band counts as a hit: drawn doors
# and windows do not let the rays out). The layer closing in the most labels wins when that is >= 70 % of the labelled
# rooms; ties go to the larger share of long strokes that pair. Floor tiles fill their rooms (a label inside), stair
# treads and furniture close in no room, so such layers never win. The primitive only runs when the primitives above
# close in fewer than 70 % of the labels (real01 and the synthetic pages are unchanged), and a page without room
# labels gives no evidence for a layer: no face pairs. The chosen layer, its numbers and the runner-up go into every
# primitive's ``note`` (the wall evidence) and ``face_pair_choice`` (the report). On a dimension layer (>=
# ``DIMENSION_LAYER_SHARE`` of its straight strokes are dimension lines or marks, ``dimension_ids``) the dimension
# lines take no part: real06's dimension chains, two parallel lines 0.30 m apart on their own layer crossing the
# building, closed in every labelled room and won over the plaster lines of the walls. On any other layer a stroke
# the dimension finder took (a wall face next to a ``20``) stays.

@dataclass
class _Line:
    """One face line of a layer in a direction frame: offset across, extent [s0, s1] along, the stroke ids."""
    off: float
    s0: float
    s1: float
    ids: list[str]


@dataclass
class _Pair:
    """Two face lines of one layer that bound a wall piece over [lo, hi] (direction frame, offsets o0 < o1)."""
    layer: str
    u: tuple[float, float]
    n: tuple[float, float]
    lo: float
    hi: float
    lines: tuple[_Line, _Line]
    run: float = 0.0          # the length of the stepped run it belongs to (``stepped_runs``), 0 = none

    @property
    def width(self) -> float:
        return self.lines[1].off - self.lines[0].off

    @property
    def primary(self) -> bool:
        return max(self.hi - self.lo, self.run) >= PAIR_OVERLAP_M - 1e-9

    def point(self, s: float, o: float) -> tuple[float, float]:
        return (s * self.u[0] + o * self.n[0], s * self.u[1] + o * self.n[1])

    def polygon(self, lo: Optional[float] = None, hi: Optional[float] = None) -> Polygon:
        lo, hi = (self.lo if lo is None else lo), (self.hi if hi is None else hi)
        o0, o1 = self.lines[0].off, self.lines[1].off
        return Polygon([self.point(lo, o0), self.point(hi, o0), self.point(hi, o1), self.point(lo, o1)])

    def ids(self) -> list[str]:
        return sorted(set(self.lines[0].ids) | set(self.lines[1].ids))


@dataclass
class _Element:
    """A piece of the face-pair wall network: a pair, a column or a join (a face running on to wall material)."""
    kind: str                       # face_pair | column | face_join
    polygon: Polygon
    ids: list[str]
    left_out: float = 0.0           # columns: the area outside the wall bands (m²), not modelled


def ends_meet(st: Stroke, units_to_m: float = 1.0) -> bool:
    """A stroke drawn closed, or an open polyline whose ends meet within ``CLOSED_ENDS_M`` (real02's outlines)."""
    if st.closed:
        return True
    return len(st.pts) > 3 and math.dist(st.pts[0], st.pts[-1]) * units_to_m <= CLOSED_ENDS_M


def _layer_key(st: Stroke) -> str:
    """DXF layer; PDF strokes have none, their drawing style stands in for it."""
    if st.layer:
        return st.layer
    colour = tuple(round(c, 2) for c in st.colour) if st.colour is not None else None
    return f"style {colour} {round(st.width, 3)}"


def _straight_pieces(page: GenericPage, s: float, skip: set = frozenset()) -> dict[str, list]:
    """Straight pieces (page metres) of every unfilled, non-curved stroke per layer, except the strokes of other
    primitives (``skip``: hatch lines are no faces); layers that never plot are left out. A polyline whose ends meet
    gets its closing piece."""
    out: dict[str, list] = {}
    for st in page.strokes:
        if st.fill is not None or st.arc is not None or st.kind not in ("line", "polyline") or len(st.pts) < 2:
            continue
        if st.id in skip:
            continue
        if st.layer and st.layer.upper() in NEVER_PLOTTED_LAYERS:
            continue
        pts = _scale_pts(st.pts, s)
        if (st.closed or ends_meet(st, s)) and len(pts) > 2:
            pts = pts + [pts[0]]
        key = _layer_key(st)
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) >= PAIR_MIN_M:
                out.setdefault(key, []).append((st.id, a, b))
    return out


def _direction_groups(pieces: list) -> list[tuple[tuple, tuple, list]]:
    """Pieces grouped by direction (mod 180 deg, within ``PAIR_ANGLE_DEG``): ``[(u, n, pieces)]``."""
    items = sorted(((_angle_mod180(a, b), sid, a, b) for sid, a, b in pieces), key=lambda it: it[0])
    groups: list[list] = []
    for it in items:
        if groups and it[0] - groups[-1][-1][0] <= PAIR_ANGLE_DEG / 2.0:
            groups[-1].append(it)
        else:
            groups.append([it])
    if len(groups) > 1 and groups[0][0][0] + 180.0 - groups[-1][-1][0] <= PAIR_ANGLE_DEG / 2.0:
        groups[0] = [(ang - 180.0, sid, a, b) for ang, sid, a, b in groups.pop()] + groups[0]
    out = []
    for g in groups:
        total = sum(math.dist(a, b) for _, _, a, b in g)
        ang = math.radians(sum(it[0] * math.dist(it[2], it[3]) for it in g) / total)
        u = (math.cos(ang), math.sin(ang))
        out.append((u, (-u[1], u[0]), [(sid, a, b) for _, sid, a, b in g]))
    return out


def _merge_lines(pieces: list, u: tuple, n: tuple) -> list[_Line]:
    """Collinear pieces (offsets within 1 mm) that overlap or touch are one face line; sorted by offset."""
    rows = []
    for sid, a, b in pieces:
        off = (a[0] + b[0]) / 2.0 * n[0] + (a[1] + b[1]) / 2.0 * n[1]
        s0, s1 = sorted((a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]))
        rows.append((off, s0, s1, sid))
    rows.sort()
    lines: list[_Line] = []
    band: list = []

    def flush():
        band.sort(key=lambda r: r[1])
        off = sum(r[0] for r in band) / len(band)
        cur = None
        for r in band:
            if cur is not None and r[1] <= cur.s1 + PAIR_SAME_M:
                cur.s1 = max(cur.s1, r[2])
                if r[3] not in cur.ids:
                    cur.ids.append(r[3])
            else:
                cur = _Line(off, r[1], r[2], [r[3]])
                lines.append(cur)

    for r in rows:
        if band and r[0] - band[0][0] > PAIR_SAME_M:
            flush()
            band = []
        band.append(r)
    if band:
        flush()
    lines.sort(key=lambda ln: (ln.off, ln.s0))
    return lines


def _subtract(lo: float, hi: float, spans: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = [(lo, hi)]
    for a, b in sorted(spans):
        nxt = []
        for x, y in out:
            if b <= x or a >= y:
                nxt.append((x, y))
                continue
            if a > x:
                nxt.append((x, a))
            if b < y:
                nxt.append((b, y))
        out = nxt
    return out


def _pairs_of(lines: list[_Line], layer: str, u: tuple, n: tuple) -> list[_Pair]:
    """Wall pieces between parallel face lines 0.05-0.60 m apart with no line of the layer between them."""
    out = []
    for i, a in enumerate(lines):
        for j in range(i + 1, len(lines)):
            b = lines[j]
            d = b.off - a.off
            if d > PAIR_WIDTH_M[1] + 1e-9:
                break
            if d < PAIR_WIDTH_M[0] - 1e-9:
                continue
            lo, hi = max(a.s0, b.s0), min(a.s1, b.s1)
            if hi - lo < PAIR_MIN_M:
                continue
            between = [(c.s0, c.s1) for c in lines[i + 1:j]
                       if a.off + PAIR_SAME_M < c.off < b.off - PAIR_SAME_M and c.s1 > lo and c.s0 < hi]
            for x, y in _subtract(lo, hi, between):
                if y - x >= PAIR_MIN_M:
                    out.append(_Pair(layer, u, n, x, y, (a, b)))
    return out


def _drop_tread_runs(pairs: list[_Pair]) -> list[_Pair]:
    """real10 (1 Nov 2026): stair treads drawn on the plaster layer paired into walls, a band of 'walls' over the
    stair. Four or more parallel lines at an even pitch (``TREAD_PITCH_M``, each step within ``TREAD_EVEN`` of the
    run's median) side by side over the same stretch are treads, slats or a hatch: none of their pairs is a wall
    piece. A wall drawn with plaster and masonry lines on one layer has uneven steps (2 cm, 20 cm, 2 cm)."""
    if len(pairs) < TREAD_MIN - 1:
        return pairs
    nxt: dict[int, list[_Pair]] = {}
    for p in pairs:
        if TREAD_PITCH_M[0] <= p.width <= TREAD_PITCH_M[1]:
            nxt.setdefault(id(p.lines[0]), []).append(p)
    drop: set[int] = set()
    for p in pairs:
        if id(p) in drop or not (TREAD_PITCH_M[0] <= p.width <= TREAD_PITCH_M[1]):
            continue
        run = [p]
        while True:
            last = run[-1]
            cand = [q for q in nxt.get(id(last.lines[1]), [])
                    if abs(q.width - p.width) <= TREAD_EVEN * p.width and min(q.hi, last.hi) - max(q.lo, last.lo)
                    >= TREAD_OVERLAP * min(q.hi - q.lo, last.hi - last.lo)]
            if not cand:
                break
            run.append(cand[0])
        if len(run) + 1 >= TREAD_MIN:
            drop.update(id(q) for q in run)
    return [p for p in pairs if id(p) not in drop]


def _drop_wide_bands(pairs: list[_Pair]) -> list[_Pair]:
    """3 Nov 2026 (real10: the stair's middle wall and its rails, four parallel lines 0.6, 0.4 and 0.6 m apart and
    0.85 m long on the plaster layer, paired into three 'wall pieces' side by side; the band they filled, 1.6 m wide
    and 0.85 m long, became one wall 0.85 m thick across the stair that cut the stair off from its landing). Pairs side
    by side (the far face of one is the near face of the next over the same stretch) make one band. A pair in a band of
    three or more short strokes (each line ends with its pair, within ``WIDE_BAND_END_M``) that is wider than any wall
    (``PAIR_WIDTH_M``) and wider than the pair is long is drawn detail (a newel, rails, balusters, slats), never a wall
    piece; a wall's long face lines, split into short pieces at the lines crossing them, keep their pairs."""
    if len(pairs) < 2:
        return pairs
    by_near: dict[int, list[_Pair]] = {}
    by_far: dict[int, list[_Pair]] = {}
    for p in pairs:
        by_near.setdefault(id(p.lines[0]), []).append(p)
        by_far.setdefault(id(p.lines[1]), []).append(p)

    def ends_with(ln: _Line, a: _Pair) -> bool:
        return ln.s1 - ln.s0 <= a.hi - a.lo + WIDE_BAND_END_M

    def short(a: _Pair) -> bool:
        return all(ends_with(ln, a) for ln in a.lines)

    def stub(a: _Pair) -> bool:
        # 3 Nov 2026 (real10 L-1: a stair line 0.57 m off the core wall's long face, beside the 0.31 m antre wall):
        # a thick piece between one short stroke and a long face
        return a.width >= WIDE_BAND_STUB_M and any(ends_with(ln, a) for ln in a.lines)

    def overlaps(a: _Pair, b: _Pair) -> bool:
        # (the band is walked from a short piece or a stub, ``p`` below, through any pair beside it over its stretch)
        return min(a.hi, b.hi) - max(a.lo, b.lo) >= TREAD_OVERLAP * min(a.hi - a.lo, b.hi - b.lo)

    drop = set()
    for p in pairs:
        if not (short(p) or stub(p)):
            continue
        # walk to the far side through pairs whose near face is p's far face, and back through pairs whose far face is
        # p's near face; count the lines of the band
        lines, cur, seen = 2, p, {id(p)}
        far = p.lines[1].off
        while True:
            nxt = [q for q in by_near.get(id(cur.lines[1]), []) if id(q) not in seen and overlaps(q, p)]
            if not nxt:
                break
            cur = nxt[0]
            seen.add(id(cur))
            far, lines = cur.lines[1].off, lines + 1
        near, cur = p.lines[0].off, p
        while True:
            nxt = [q for q in by_far.get(id(cur.lines[0]), []) if id(q) not in seen and overlaps(q, p)]
            if not nxt:
                break
            cur = nxt[0]
            seen.add(id(cur))
            near, lines = cur.lines[0].off, lines + 1
        band = far - near
        if lines >= WIDE_BAND_LINES and band > PAIR_WIDTH_M[1] + 1e-9 and max(p.hi - p.lo, p.run) < band:
            drop.add(id(p))
    return [p for p in pairs if id(p) not in drop]


FLIGHT_MIN_TREADS = 3            # 3 Nov 2026: a pair band crossed by >= 3 treads at an even pitch is a stair flight
FLIGHT_CROSS_SHARE = 0.9        # ... a tread crosses at least this share of the band's width ...
FLIGHT_PAIR_MIN_W = 0.3         # ... only bands this wide are checked (a flight's half is 0.45-0.65 m)


def _drop_flight_pairs(pairs: list[_Pair], cross: list) -> list[_Pair]:
    """3 Nov 2026 (real10 L-1, user: "fix the L-1 right flat"): the half of a stair flight between the core wall's face
    and the flight's walking line (0.57 m) paired into a 'wall' that took the right flat's antre wall into a 0.88 m band
    and left the flat's entrance door without a wall, so the antre and the kitchen merged with the hall. A pair whose
    band is crossed from face to face (``FLIGHT_CROSS_SHARE``) by ``FLIGHT_MIN_TREADS`` or more lines of the other
    direction at an even tread pitch (``TREAD_PITCH_M``, each step within ``TREAD_EVEN`` of their median) is a stair
    flight, never a wall piece (a wall's band is crossed by at most the two jambs of an opening). ``cross``: shapely
    lines of the layer's directions across the pair's (at about 90 degrees)."""
    if not cross or not pairs:
        return pairs
    from shapely.strtree import STRtree

    tree = STRtree(cross)
    out = []
    for p in pairs:
        if p.width < FLIGHT_PAIR_MIN_W:
            out.append(p)
            continue
        band = p.polygon()
        ts = []
        for j in tree.query(band):
            inter = band.intersection(cross[int(j)])
            if inter.is_empty or inter.length < FLIGHT_CROSS_SHARE * p.width:
                continue
            c = inter.centroid
            ts.append(c.x * p.u[0] + c.y * p.u[1])
        ts = sorted(ts)
        uniq = [t for k, t in enumerate(ts) if k == 0 or t - ts[k - 1] > 0.02]
        steps = [b - a for a, b in zip(uniq, uniq[1:])]
        run = best = 0
        for k, d in enumerate(steps):
            if TREAD_PITCH_M[0] <= d <= TREAD_PITCH_M[1] and (run == 0 or abs(d - steps[k - 1]) <= TREAD_EVEN * d):
                run += 1
            else:
                run = 1 if TREAD_PITCH_M[0] <= d <= TREAD_PITCH_M[1] else 0
            best = max(best, run)
        if best + 1 >= FLIGHT_MIN_TREADS:
            continue
        out.append(p)
    return out


HOLE_RING_MIN_M2 = 0.02          # 24 Nov 2026: closed rings of a layer this big or bigger take part in its even-odd fill
HOLE_SOLID_SHARE = 0.5           # ... a band this much covered by a filled path or a column outline stays material
HOLE_SOLID_ROLES = ("structure",)  # ... the layers whose closed outlines are solid (columns, concrete)
HOLE_FLANK_M = 0.02              # ... the material just beyond a face is looked for this far out
HOLE_LEAF_MIN_M = MIN_WALL_M + 0.01   # ... and still this far beyond both faces (walls the reader reads: a 4-5 cm railing
#                                         or shaft lining beside it keeps the band, swiss-b2383, swiss-b6529)
HOLE_LABEL_REACH_M = 0.30        # ... a room label this near a band in no ring keeps it (a named strip: a balcony)
HOLE_ALONG_RATIO = 2.0           # ... along a band at least this many times its width (a gap's jambs are no faces)
HOLE_PIECE_HALF_M = 0.26         # ... a wall leaf beside the band ends within twice this of its face (a room's or a
#                                  shaft's ring, 0.6 m wide or more, does not)
HOLE_PROBES = (0.2, 0.5, 0.8)    # ... the band is tested at these shares of its length, every one alike
HOLE_INSIDE_M = 0.01             # ... and nothing of any layer drawn inside it, this far in from its edges
HOLE_OVERLAP_M2 = 1e-4           # ... a layer two of whose rings overlap (neither inside the other) by more than this has
#                                  no reliable even-odd fill: none of its bands is judged
HOLE_NOTATION_ROLES = ("dimension", "axis", "text")   # lines that cross a cavity without being in it


def layer_rings(page: GenericPage, s: float) -> tuple[dict, list]:
    """24 Nov 2026 (dataset bench, 'wall missed' / 'wall invented': a duct box of thin walls beside a wall and the empty
    cavity between two thin leaves read as one wall 0.4-0.8 m thick): ``({layer key: [Polygon]}, solids)``, the closed
    rings each layer draws (a closed stroke, or one whose ends meet, ``HOLE_RING_MIN_M2`` or more, the same ring drawn
    twice counted once: a hatch's boundary path over the wall outline) and the solid material of any layer (filled
    paths, closed outlines on a structure layer) in page metres. A layer whose rings overlap without one lying inside
    the other (two wall rectangles crossing, a column square across a wall's outline; review of the walls round) gets
    no rings: its even-odd fill says nothing (``rings_nested``)."""
    rings: dict[str, list] = {}
    seen: set = set()
    solids = []
    from wenart.ingest.generic import layer_names as LN

    for st in page.strokes:
        if st.arc is not None or len(st.pts) < 4 or not ends_meet(st, s):
            continue
        poly = Polygon(_scale_pts(st.pts, s))
        if not poly.is_valid or poly.area < HOLE_RING_MIN_M2:
            continue
        if st.fill is not None or LN.layer_role(getattr(st, "layer", None)) in HOLE_SOLID_ROLES:
            solids.append(poly)
            continue                       # a solid is never a hole's ring
        if st.kind not in ("line", "polyline"):
            continue
        key = _layer_key(st)
        sig = (key, round(poly.area, 3), tuple(round(v, 2) for v in poly.bounds))
        if sig in seen:
            continue
        seen.add(sig)
        rings.setdefault(key, []).append(poly)
    return {k: v for k, v in rings.items() if rings_nested(v)}, solids


def rings_nested(rings: list) -> bool:
    """Whether every two of a layer's rings are apart, touch, or one lies inside the other (pure): only then does the
    layer's even-odd fill say where its material is."""
    from shapely.strtree import STRtree

    tree = STRtree(rings)
    for i, a in enumerate(rings):
        for j in tree.query(a):
            j = int(j)
            if j <= i:
                continue
            b = rings[j]
            inter = a.intersection(b).area
            if inter <= HOLE_OVERLAP_M2:
                continue
            if inter < min(a.area, b.area) - HOLE_OVERLAP_M2:
                return False               # overlapping, neither inside the other
    return True


def _drawn_lines(page: GenericPage, s: float) -> tuple:
    """The page's strokes as lines in page metres (notation layers left out) and their tree, for ``drop_hole_pairs``'s
    'nothing drawn inside the band' test."""
    from shapely.strtree import STRtree
    from wenart.ingest.generic import layer_names as LN

    geoms = []
    for st in page.strokes:
        if len(st.pts) < 2 or LN.layer_role(getattr(st, "layer", None)) in HOLE_NOTATION_ROLES:
            continue
        pts = _scale_pts(st.pts, s)
        if (st.closed or ends_meet(st, s)) and len(pts) > 2:
            pts = pts + [pts[0]]
        geoms.append(LineString(pts))
    return geoms, (STRtree(geoms) if geoms else None)


def drop_hole_pairs(pairs: list[_Pair], rings: list, solids: list, anchors: list = (), page=None, s: float = 1.0,
                    drawn=None) -> tuple[list[_Pair], list[_Pair]]:
    """24 Nov 2026 (dataset bench, swiss-b465 L1: two 0.095 m bathroom leaves with a 0.215 m empty cavity between them,
    their four face lines on one layer, read as one 0.405 m wall; swiss-b2383 L0: a 1.8 x 0.2 m duct box of thin walls
    beside a wall read as one 0.47 m wall): ``(kept, dropped)``. A layer that draws its walls as closed outlines (the
    outline of the walls' material and, inside it, the outline of every hole in it; its rings apart or nested,
    ``layer_rings``) says by its even-odd fill where the material is. The band is tested at ``HOLE_PROBES`` along it, every
    probe alike, and only when nothing of any layer but notation is drawn inside it (``HOLE_INSIDE_M``: a sandwich
    wall's insulation drawn between its leaves keeps the wall whole):

    - inside two (or four) rings, with the material still there ``HOLE_FLANK_M`` and ``HOLE_LEAF_MIN_M`` beyond both
      faces: a hole of the material (a cavity, a duct, a shaft), unless a filled path or a structure outline covers it
      (``HOLE_SOLID_SHARE``); beside a leaf thinner than any wall the reader reads (a 4 cm shaft lining, swiss-b6529)
      it is not judged;
    - in no ring, with a wall leaf just beyond both faces (material out to ``HOLE_LEAF_MIN_M`` in a ring that ends
      within twice ``HOLE_PIECE_HALF_M`` of the face: beyond a room's or a shaft's ring face lies its whole width),
      running along them at least ``HOLE_ALONG_RATIO`` times its width (a window gap's two jambs are no such faces,
      swiss-b1118 L1) and no room label within ``HOLE_LABEL_REACH_M`` (a strip the drawing names is a space: swiss-b1479
      L2's BALKON, left as read): the empty strip between two pieces of the walls' outline (swiss-b465's cavity);
    - inside one ring (a wall's own outline) or loose lines: not judged.

    The wall across a dropped band's end runs on over its leaves (``close_hole_ends``)."""
    if not rings or not pairs:
        return pairs, []
    from shapely.strtree import STRtree

    tree = STRtree(rings)
    stree = STRtree(solids) if solids else None
    if drawn is None and page is not None:
        drawn = _drawn_lines(page, s)
    lines, ltree = drawn if drawn else ([], None)

    def depth(pt) -> int:
        return sum(1 for j in tree.query(pt) if rings[int(j)].contains(pt))

    def leaf(t: float, off: float, out: int) -> bool:
        """Material just beyond the face at ``off`` (``out`` = -1 below the near face, +1 above the far face) out to
        ``HOLE_LEAF_MIN_M``, in one ring that ends within twice ``HOLE_PIECE_HALF_M`` of the face (a wall leaf, not a
        room's or a shaft's ring)."""
        near = [Point(p.point(t, off + out * d)) for d in (HOLE_FLANK_M, HOLE_LEAF_MIN_M)]
        far = Point(p.point(t, off + out * 2.0 * HOLE_PIECE_HALF_M))
        return any(all(rings[int(j)].contains(q) for q in near) and not rings[int(j)].contains(far)
                   for j in tree.query(near[0]))

    kept, dropped = [], []
    for p in pairs:
        stations = [p.lo + f * (p.hi - p.lo) for f in HOLE_PROBES]
        mid_off = (p.lines[0].off + p.lines[1].off) / 2.0
        depths = {depth(Point(p.point(t, mid_off))) for t in stations}
        flank = [(t, o) for t in stations for d in (HOLE_FLANK_M, HOLE_LEAF_MIN_M)
                 for o in (p.lines[0].off - d, p.lines[1].off + d)]
        n = depths.pop() if len(depths) == 1 else -1
        if n == 0:
            ok = p.hi - p.lo >= HOLE_ALONG_RATIO * p.width and \
                all(leaf(t, p.lines[0].off, -1) and leaf(t, p.lines[1].off, 1) for t in stations) and \
                not any(p.polygon().distance(Point(a)) <= HOLE_LABEL_REACH_M for a in anchors)
        else:
            ok = n >= 2 and n % 2 == 0 and all(depth(Point(p.point(t, o))) % 2 for t, o in flank)
        if not ok:
            kept.append(p)
            continue
        band = p.polygon()
        if stree is not None:
            cover = sum(band.intersection(solids[int(j)]).area for j in stree.query(band))
            if band.area > 0 and cover >= HOLE_SOLID_SHARE * band.area:
                kept.append(p)
                continue
        inner = band.buffer(-HOLE_INSIDE_M, join_style=2)
        if ltree is not None and not inner.is_empty and \
                any(lines[int(j)].intersects(inner) for j in ltree.query(inner)):
            kept.append(p)                 # something is drawn inside the band: insulation, a symbol, a pipe
            continue
        dropped.append(p)
    return kept, dropped


HOLE_END_TOL_M = 0.02            # 24 Nov 2026: a pair across a dropped band's end meets it within this


def close_hole_ends(pairs: list[_Pair], holes: list[_Pair]) -> list[_Pair]:
    """24 Nov 2026 (review of the walls round, swiss-b534 L0/L1: once a duct's band was dropped, the 0.31 m wall across
    the duct's end was paired only over the duct (its face there is the duct ring's edge) and not over the duct's two
    leaves, where the leaves' faces run into it; its junction squares stayed empty, the wall started 1.6 m late and the
    drawn 0.95 m door beside it lost its jamb): a pair of the other direction whose face lies on a dropped band's end
    (``HOLE_END_TOL_M``) and covers the band's width runs on over the leaves beside the band (the pairs along it that
    end at the same end), so the wall across stays whole (pure). The ring's edge on that wall's face stays its face."""
    if not holes:
        return pairs
    out = list(pairs)
    for h in holes:
        o0, o1 = h.lines[0].off, h.lines[1].off
        leaves = [q for q in pairs if q.u == h.u and min(q.hi, h.hi) - max(q.lo, h.lo) > 0.5 * (h.hi - h.lo)
                  and (abs(q.lines[1].off - o0) <= HOLE_END_TOL_M or abs(q.lines[0].off - o1) <= HOLE_END_TOL_M)]
        for end in (h.lo, h.hi):
            for k, p in enumerate(out):
                if p.u == h.u or not any(abs(ln.off - _along(h, end, p)) <= HOLE_END_TOL_M for ln in p.lines):
                    continue
                c0, c1 = _cross_span(h, p)
                if c0 is None or p.lo > c0 + HOLE_END_TOL_M or p.hi < c1 - HOLE_END_TOL_M:
                    continue
                lo, hi = p.lo, p.hi
                for q in leaves:
                    if not (abs(q.lo - end) <= HOLE_END_TOL_M or abs(q.hi - end) <= HOLE_END_TOL_M):
                        continue
                    q0, q1 = _cross_span(q, p)
                    if q0 is not None:
                        lo, hi = min(lo, q0), max(hi, q1)
                if (lo, hi) != (p.lo, p.hi):
                    out[k] = _Pair(p.layer, p.u, p.n, lo, hi, p.lines, p.run)
    return out


def _along(h: _Pair, s: float, p: _Pair) -> float:
    """The offset, in ``p``'s frame, of the line across ``h`` at its along-position ``s`` (``p`` perpendicular to
    ``h``)."""
    x, y = h.point(s, (h.lines[0].off + h.lines[1].off) / 2.0)
    return x * p.n[0] + y * p.n[1]


def _cross_span(h: _Pair, p: _Pair) -> tuple:
    """``h``'s band across, as an interval along ``p`` (``p`` perpendicular to ``h``), or ``(None, None)``."""
    pts = [h.point(h.lo, h.lines[0].off), h.point(h.lo, h.lines[1].off)]
    vals = sorted(x * p.u[0] + y * p.u[1] for x, y in pts)
    return (vals[0], vals[1]) if vals[1] - vals[0] > 1e-9 else (None, None)


STAIR_EDGE_MAX_W = 0.12          # 22 Nov 2026: a pair this thin or thinner ...
STAIR_EDGE_END_M = 0.03          # ... at whose one face >= FLIGHT_MIN_TREADS treads end (within this) at an even pitch,
STAIR_EDGE_REACH_M = 0.35        # ... the treads reaching both its ends (within this), none ending at its other face,
                                 # is the open side of a flight (its stringer and balustrade), never a wall


def _tread_run(ts: list) -> int:
    """The longest run of steps at an even tread pitch (``TREAD_PITCH_M``, each within ``TREAD_EVEN``) among the
    along-positions ``ts`` (pure; positions within 2 cm are one)."""
    ts = sorted(ts)
    uniq = [t for k, t in enumerate(ts) if k == 0 or t - ts[k - 1] > 0.02]
    steps = [b - a for a, b in zip(uniq, uniq[1:])]
    run = best = 0
    for k, d in enumerate(steps):
        if TREAD_PITCH_M[0] <= d <= TREAD_PITCH_M[1] and (run == 0 or abs(d - steps[k - 1]) <= TREAD_EVEN * d):
            run += 1
        else:
            run = 1 if TREAD_PITCH_M[0] <= d <= TREAD_PITCH_M[1] else 0
        best = max(best, run)
    return best


def _tread_run_span(ts: list) -> tuple[int, float, float]:
    """``(steps, lo, hi)`` of the longest run of steps at an even tread pitch among the along-positions ``ts`` (pure;
    as ``_tread_run``; ``(0, 0, 0)`` without one)."""
    ts = sorted(ts)
    uniq = [t for k, t in enumerate(ts) if k == 0 or t - ts[k - 1] > 0.02]
    steps = [b - a for a, b in zip(uniq, uniq[1:])]
    run = 0
    best = (0, 0.0, 0.0)
    start = 0
    for k, d in enumerate(steps):
        if TREAD_PITCH_M[0] <= d <= TREAD_PITCH_M[1] and (run == 0 or abs(d - steps[k - 1]) <= TREAD_EVEN * d):
            if run == 0:
                start = k
            run += 1
        elif TREAD_PITCH_M[0] <= d <= TREAD_PITCH_M[1]:
            run, start = 1, k
        else:
            run = 0
        if run > best[0]:
            best = (run, uniq[start], uniq[k + 1])
    return best


def _tread_sides(p: _Pair, treads: list) -> dict:
    """``{0: [t ...], 1: [t ...]}``: the along-positions of the tread lines (``treads``: (a, b) pieces across the
    pair's direction) that end at the pair's face 0 or 1 (one end within ``STAIR_EDGE_END_M`` of that face, the other
    away from the band on that side), within the pair's extent (pure)."""
    o0, o1 = p.lines[0].off, p.lines[1].off
    sides: dict = {0: [], 1: []}
    for a, b in treads:
        ta, tb = a[0] * p.u[0] + a[1] * p.u[1], b[0] * p.u[0] + b[1] * p.u[1]
        if abs(ta - tb) > 0.1 * math.dist(a, b):
            continue
        t = (ta + tb) / 2.0
        if not p.lo - STAIR_EDGE_END_M <= t <= p.hi + STAIR_EDGE_END_M:
            continue
        oa, ob = a[0] * p.n[0] + a[1] * p.n[1], b[0] * p.n[0] + b[1] * p.n[1]
        near, far = (oa, ob) if min(abs(oa - o0), abs(oa - o1)) <= min(abs(ob - o0), abs(ob - o1)) else (ob, oa)
        if abs(near - o0) <= STAIR_EDGE_END_M and far < o0 - STAIR_EDGE_END_M:
            sides[0].append(t)
        elif abs(near - o1) <= STAIR_EDGE_END_M and far > o1 + STAIR_EDGE_END_M:
            sides[1].append(t)
    return sides


def _drop_stair_edge_pairs(pairs: list[_Pair], treads: list) -> tuple[list[_Pair], list[_Pair]]:
    """22 Nov 2026 (the user's C0053 on real07, "no wall: the stair's edge"; synthetic-25-stair-edge): a thin pair
    (<= ``STAIR_EDGE_MAX_W``) at one of whose faces the treads of a flight end (>= ``FLIGHT_MIN_TREADS`` lines across
    it, each with one end within ``STAIR_EDGE_END_M`` of that face and the other end away from the band, at an even
    pitch), the treads reaching both of its ends (within ``STAIR_EDGE_REACH_M``) and none ending at its other face, is
    the open side of the flight: its stringer and balustrade, never a wall. A wall beside a flight runs on past it (a
    landing, the enclosure; its face lines run on past the piece by more than ``STAIR_EDGE_REACH_M``, as real18's stair
    walls cut into pieces by doors), and a U stair's well has treads at both faces: both stay walls. ``treads``: (a, b) pieces
    across the pairs' direction. Returns (kept, dropped)."""
    if not treads or not pairs:
        return pairs, []
    keep, drop = [], []
    for p in pairs:
        if p.width > STAIR_EDGE_MAX_W + 1e-9 or any(ln.s0 < p.lo - STAIR_EDGE_REACH_M or ln.s1 > p.hi + STAIR_EDGE_REACH_M
                                                     for ln in p.lines):
            keep.append(p)               # too thick, or a face line runs on past the piece: a wall's face (real18)
            continue
        sides = _tread_sides(p, treads)
        edge = False
        for side, other in ((0, 1), (1, 0)):
            ts = sides[side]
            if len(sides[other]) >= 2 or _tread_run(ts) + 1 < FLIGHT_MIN_TREADS:
                continue
            if min(ts) <= p.lo + STAIR_EDGE_REACH_M and max(ts) >= p.hi - STAIR_EDGE_REACH_M:
                edge = True
        (drop if edge else keep).append(p)
    return keep, drop


STAIR_EDGE_FREE_M = 0.05         # 22 Nov 2026: a stair-edge pair's end this close to another wall piece is joined
STAIR_EDGE_RUN_M = 1.0           # ... and a wall piece on its line this far beyond either end makes it part of a run


def free_standing(cands: list[_Pair], pairs: list[_Pair]) -> list[_Pair]:
    """The candidates of ``_drop_stair_edge_pairs`` that stand free (pure): neither end touches another wall piece of
    the layer (``STAIR_EDGE_FREE_M``; real02 L1's stair-hall wall, cut to the flight's length by a door's gap, meets a
    wall at its other end) and no wall piece lies on its line within ``STAIR_EDGE_RUN_M`` beyond either end (real18's
    stair walls, drawn as short collinear pieces between doors). A balustrade stands free."""
    out = []
    for c in cands:
        others = [q.polygon() for q in pairs if q is not c]
        o0, o1 = c.lines[0].off, c.lines[1].off
        caps = [LineString([c.point(s_, o0), c.point(s_, o1)]) for s_ in (c.lo, c.hi)]
        om = (o0 + o1) / 2.0
        runs = [LineString([c.point(c.lo - STAIR_EDGE_RUN_M, om), c.point(c.lo - STAIR_EDGE_FREE_M, om)]),
                LineString([c.point(c.hi + STAIR_EDGE_FREE_M, om), c.point(c.hi + STAIR_EDGE_RUN_M, om)])]
        touch = any(cap.distance(g) <= STAIR_EDGE_FREE_M for cap in caps for g in others)
        along = [q.polygon() for q in pairs if q is not c and abs(q.u[0] * c.u[0] + q.u[1] * c.u[1]) > 0.999]
        run = any(r.intersects(g) for r in runs for g in along)        # collinear pieces only, never a cross wall
        if not touch and not run:
            out.append(c)
    return out


# S2 (22 Nov 2026, the user's "build S2"; results/rule_suggestions.md S2): a flight's open side drawn as part of a
# longer wall piece. A thin pair (<= STAIR_EDGE_MAX_W) at one face of which the treads of a flight end at an even pitch
# (>= FLIGHT_MIN_TREADS lines, fewer than two ending at its other face: a U stair's well has treads at both faces)
# carries the flight's open side over the flight's span (its first to its last tread; a rest of the piece within
# STAIR_EDGE_REACH_M of the span goes with it). That part is the stringer and balustrade, never a wall, when it parts
# nothing: (1) the probe points STAIR_EDGE_PROBE_M off its two faces at its middle are joined round it within
# STAIR_EDGE_AROUND_M (a walk round the piece's free end or the flight's ends, the part, every other wall piece of the
# chosen wall layers, the plan's other wall primitives and the door and window bridges standing in the way:
# ``locally_joined``; judged once the wall layers are chosen, in ``face_pair_walls``), and (2) the room labels in sight from
# the two probes (``label_in_sight``, the part in the way too) are not two different rooms, at least one of them in
# sight. A stair-hall wall whose other face bounds a room (a room label beyond it, a door in it, or the room outline
# needing it to close) joins nothing round it, or sees another room's label beyond, and stays, whatever the treads; so do
# real02 L1's and real18's stair walls (see ``free_standing``). The piece is split at the flight's ends: the parts
# beyond it stay wall pieces. The tread test works per straight piece across a straight pair: a curved flight's treads
# are radial and end on a curved stringer (no straight pair), so it does not fire there; real07's C0053 span lies
# beyond its flight's top end (no tread ends on it): no S2 case.
STAIR_EDGE_PROBE_M = 0.15
STAIR_EDGE_SIGHT_M = 15.0
STAIR_EDGE_AROUND_M = 2.0
STAIR_EDGE_PX_M = 0.02
STAIR_EDGE_LEAK_M = 0.15         # a gap narrower than this between wall pieces is no way round (a drawing's junction gap:
                                 # real15 L0's bathroom walls stop 5 cm short of its stair wall)


def stair_edge_spans(pairs: list[_Pair], treads: list) -> list[tuple[_Pair, float, float]]:
    """S2 candidates (pure): ``(pair, lo, hi)`` for each thin pair at one face of which a flight's treads end at an even
    pitch (none of the old rule's conditions on the face lines' extent or the piece's ends), ``lo``-``hi`` the flight's
    span along the pair (its longest even run of treads)."""
    out = []
    for p in pairs:
        if p.width > STAIR_EDGE_MAX_W + 1e-9:
            continue
        sides = _tread_sides(p, treads)
        for side, other in ((0, 1), (1, 0)):
            steps, lo, hi = _tread_run_span(sides[side])
            if len(sides[other]) >= 2 or steps + 1 < FLIGHT_MIN_TREADS:
                continue
            out.append((p, lo, hi))
            break
    return out


def label_in_sight(pt: tuple, anchors: list, obstacles: list, reach: float = STAIR_EDGE_SIGHT_M) -> Optional[int]:
    """The index of the nearest room-label anchor within ``reach`` of ``pt`` whose line of sight crosses none of the
    ``obstacles`` (shapely geometries), or None (pure)."""
    tree = STRtree(obstacles) if obstacles else None
    for k in sorted(range(len(anchors)), key=lambda i: math.dist(pt, anchors[i])):
        if math.dist(pt, anchors[k]) > reach:
            return None
        sight = LineString([pt, anchors[k]])
        if tree is None or not any(obstacles[int(j)].intersects(sight) for j in tree.query(sight)):
            return k
    return None


def locally_joined(pa: tuple, pb: tuple, obstacles: list, box: tuple, px: float = STAIR_EDGE_PX_M) -> bool:
    """Whether ``pa`` and ``pb`` are joined by a walk inside ``box`` (x0, y0, x1, y1) that crosses none of the
    ``obstacles`` (pure; a raster of ``px`` cells, the obstacles grown by half ``STAIR_EDGE_LEAK_M`` so that a gap
    narrower than that is closed, 4-connected; what lies outside the box is no way round)."""
    x0, y0, x1, y1 = box
    w, h = int(math.ceil((x1 - x0) / px)) + 1, int(math.ceil((y1 - y0) / px)) + 1
    img = np.zeros((h, w), np.uint8)

    def cells(ring):
        return np.array([[int(round((x - x0) / px)), int(round((y - y0) / px))] for x, y in ring], np.int32)
    for g in obstacles:
        for part in getattr(g, "geoms", [g]):
            if part.is_empty:
                continue
            if part.geom_type == "LineString":
                cv2.polylines(img, [cells(part.coords)], False, 255, thickness=2)
                continue
            if part.geom_type != "Polygon":
                continue
            cv2.fillPoly(img, [cells(part.exterior.coords)], 255)
            for hole in part.interiors:
                cv2.fillPoly(img, [cells(hole.coords)], 0)
    r = max(1, int(math.ceil(STAIR_EDGE_LEAK_M / 2.0 / px)))
    img = cv2.dilate(img, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
    (ax, ay), (bx, by) = [(int(round((x - x0) / px)), int(round((y - y0) / px))) for x, y in (pa, pb)]
    if not (0 <= ax < w and 0 <= ay < h and 0 <= bx < w and 0 <= by < h) or img[ay, ax] or img[by, bx]:
        return False
    _n, lab = cv2.connectedComponents((img == 0).astype(np.uint8), connectivity=4)
    return bool(lab[ay, ax] == lab[by, bx])


def split_stair_edges(spans: list, pairs: list[_Pair], columns: list, anchors: list, extra: list = ()
                      ) -> tuple[list[_Pair], list[tuple[_Pair, list[_Pair]]]]:
    """S2 (see the comment above): ``(pairs, split)``, the wall layers' pairs with each stair-edge part taken out of its
    piece (the parts beyond the flight kept as pairs of their own) and ``[(original, kept parts)]``. ``spans``:
    ``stair_edge_spans`` of the layers; ``anchors``: the room-label anchors (none: nothing is split); ``extra``: the
    plan's other wall primitives (shapely geometries), in the way too."""
    if not spans or not anchors:
        return pairs, []
    import dataclasses

    out = list(pairs)
    split = []
    for p, t0, t1 in spans:
        if not any(q is p for q in out):
            continue
        a = p.lo if t0 - p.lo <= STAIR_EDGE_REACH_M else t0
        b = p.hi if p.hi - t1 <= STAIR_EDGE_REACH_M else t1
        if b - a < PAIR_OVERLAP_M:
            continue
        parts = []
        if a - p.lo > STAIR_EDGE_REACH_M:
            parts.append(dataclasses.replace(p, hi=a, run=0.0))
        if p.hi - b > STAIR_EDGE_REACH_M:
            parts.append(dataclasses.replace(p, lo=b, run=0.0))
        part = dataclasses.replace(p, lo=a, hi=b, run=0.0)
        rest = [q for q in out if q is not p] + parts
        obstacles = [e.polygon for e in _network(rest, columns)] + _gap_bridges(rest + [part]) + [part.polygon()] \
            + list(extra)
        tm = (a + b) / 2.0
        o0, o1 = p.lines[0].off, p.lines[1].off
        pa, pb = p.point(tm, o0 - STAIR_EDGE_PROBE_M), p.point(tm, o1 + STAIR_EDGE_PROBE_M)
        bx0, by0, bx1, by1 = part.polygon().bounds
        box = (bx0 - STAIR_EDGE_AROUND_M, by0 - STAIR_EDGE_AROUND_M, bx1 + STAIR_EDGE_AROUND_M,
               by1 + STAIR_EDGE_AROUND_M)
        if not locally_joined(pa, pb, obstacles, box):
            continue                     # nothing joins round it: it parts two spaces, a wall
        seen = [label_in_sight(pa, anchors, obstacles), label_in_sight(pb, anchors, obstacles)]
        if seen == [None, None] or (None not in seen and seen[0] != seen[1]):
            continue                     # no room in sight, or another room's label beyond it: a wall
        k = next(i for i, q in enumerate(out) if q is p)
        out[k:k + 1] = parts
        split.append((p, parts))
    return out, split


def stepped_runs(pairs: list[_Pair]) -> None:
    """A wall pier whose other face steps (real06: a 0.85 m pier between two windows, drawn as a 0.35 m piece of the
    25 cm wall between two 0.25 m pieces 45 cm thick, the pilasters at the jambs) is one wall piece: pairs that share
    a face line on the same side and follow each other without a gap make a run; each pair gets the run's length
    (``_Pair.run``), so a run of >= ``PAIR_OVERLAP_M`` makes all its pieces primary. A cap line paired with the face
    of the wall it meets lies on the other side of that face and never joins the wall's own run."""
    groups: dict[tuple[int, int], list[_Pair]] = {}
    for p in pairs:
        for side in (0, 1):
            groups.setdefault((id(p.lines[side]), side), []).append(p)
    for items in groups.values():
        if len(items) < 2:
            continue
        items.sort(key=lambda p: p.lo)
        run = [items[0]]
        for p in items[1:] + [None]:
            if p is not None and p.lo <= max(q.hi for q in run) + PAIR_SAME_M:
                run.append(p)
                continue
            if len(run) >= 2:
                length = max(q.hi for q in run) - run[0].lo
                for q in run:
                    q.run = max(q.run, length)
            run = [p]


def _column_candidates(page: GenericPage, s: float) -> list[tuple[Polygon, str]]:
    """Small closed rectangles (or ends that meet) and fills of any layer, 0.15-0.80 m on both sides."""
    out = []
    for st in page.strokes:
        if st.arc is not None or len(st.pts) < 3 or not (ends_meet(st, s) or st.fill is not None):
            continue
        if st.layer and st.layer.upper() in NEVER_PLOTTED_LAYERS:
            continue
        try:
            poly = Polygon(_scale_pts(st.pts, s))
        except ValueError:
            continue
        if not poly.is_valid or poly.area <= 0:
            continue
        rect = poly.minimum_rotated_rectangle
        sides = _rect_sides(rect)
        if not all(COLUMN_SIDE_M[0] - 1e-9 <= v <= COLUMN_SIDE_M[1] + 1e-9 for v in sides):
            continue
        if poly.area < COLUMN_RECT_SHARE * rect.area:
            continue
        out.append((poly, st.id))
    return out + _line_loop_columns(page, s)


def _line_loop_columns(page: GenericPage, s: float) -> list[tuple[Polygon, str]]:
    """real10 (1 Nov 2026): an exploded drawing draws its columns and shear walls (25 x 25 cm up to 25 x 258 cm on
    ``kolon``) as four separate LINEs, their ends running a little past each other at the corners. The straight
    strokes of one layer (each up to ``COLUMN_LOOP_LONG_M``), noded, that close a rectangle 0.15-0.80 m thick and up
    to ``COLUMN_LOOP_LONG_M`` long with no piece of a drawing inside it (a stroke of >= ``COLUMN_LOOP_INNER_M`` lying
    wholly inside: a wardrobe's hangers, a bed's pillows; axis lines and dimension ticks crossing a column do not
    count), on a layer at least ``COLUMN_LAYER_SHARE`` of whose short strokes are the edges of such boxes, are column
    candidates; like any column one joins the walls only where a wall piece ends on it."""
    from shapely.geometry import LineString
    from shapely.ops import polygonize

    by_layer: dict[str, list] = {}
    for st in page.strokes:
        if st.kind != "line" or st.arc is not None or st.fill is not None or len(st.pts) != 2:
            continue
        if st.layer and st.layer.upper() in NEVER_PLOTTED_LAYERS:
            continue
        a, b = _scale_pts(st.pts, s)
        if 0.0 < math.dist(a, b) <= COLUMN_LOOP_LONG_M + 0.01:
            by_layer.setdefault(_layer_key(st), []).append((LineString([a, b]), st.id))
    out = []
    inner_tree = None
    inner_lines: list = []
    for layer, items in by_layer.items():
        if len(items) < 4:
            continue
        lines = [ln for ln, _ in items]
        line_tree = STRtree(lines)
        found = []
        for poly in polygonize(unary_union(lines)):
            poly = poly.simplify(COLUMN_LOOP_SNAP_M)
            if not poly.is_valid or poly.area <= 0:
                continue
            rect = poly.minimum_rotated_rectangle
            sides = sorted(_rect_sides(rect))
            if not (COLUMN_SIDE_M[0] - 1e-9 <= sides[0] <= COLUMN_SIDE_M[1] + 1e-9
                    and sides[1] <= COLUMN_LOOP_LONG_M + 1e-9) or poly.area < COLUMN_RECT_SHARE * rect.area:
                continue
            if inner_tree is None:
                for st in page.strokes:
                    if len(st.pts) < 2 or st.arc is not None:
                        continue
                    pts = _scale_pts(st.pts, s)
                    if sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) >= COLUMN_LOOP_INNER_M:
                        inner_lines.append(LineString(pts))
                inner_tree = STRtree(inner_lines) if inner_lines else None
            inside = poly.buffer(-COLUMN_LOOP_SNAP_M)
            if inside.is_empty or (inner_tree is not None and any(
                    inside.contains(inner_lines[int(i)]) for i in inner_tree.query(inside))):
                continue
            ring = poly.exterior.buffer(COLUMN_LOOP_SNAP_M)
            edge = [int(i) for i in line_tree.query(ring) if ring.contains(lines[int(i)].interpolate(0.5, normalized=True))]
            found.append((poly, edge))
        # A column layer draws mostly columns (real10's kolon); on a wall, furniture or fixture layer a stray empty
        # box (a shelf, a wall end) is no column.
        on_loops = {i for _, edge in found for i in edge}
        if len(on_loops) >= COLUMN_LAYER_SHARE * len(items):
            out.extend((poly, min(items[i][1] for i in edge) if edge else f"loop:{layer}") for poly, edge in found)
    return out


def _mid(pts: list[tuple[float, float]]) -> tuple[float, float]:
    a, b = pts[0], pts[1]
    return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)


def _ends_on(pair: _Pair, column: Polygon) -> bool:
    """Whether a wall piece ends on a column: the piece's band, run on by ``PAIR_TOUCH_M`` past either end, enters
    the column across >= 80 % of the piece's thickness (a nightstand beside a wall face does not)."""
    for lo, hi in ((pair.lo - PAIR_TOUCH_M, pair.lo + PAIR_TOUCH_M), (pair.hi - PAIR_TOUCH_M, pair.hi + PAIR_TOUCH_M)):
        cut = pair.polygon(lo, hi).intersection(column)
        if cut.is_empty or cut.area <= 0:
            continue
        o = [p[0] * pair.n[0] + p[1] * pair.n[1] for p in cut.exterior.coords] if cut.geom_type == "Polygon" else []
        if o and max(o) - min(o) >= COLUMN_BAND_SHARE * pair.width:
            return True
    return False


def _runs_through(pair: _Pair, column: Polygon) -> bool:
    """Whether a wall piece runs through a column: across its whole thickness and along the column's whole extent
    (real02: the party wall through the columns of both dwellings)."""
    cut = pair.polygon().intersection(column)
    if cut.is_empty or cut.area <= 0:
        return False
    pts = _coords(cut) or []
    col = list(column.exterior.coords)
    s_cut = [q[0] * pair.u[0] + q[1] * pair.u[1] for q in pts]
    o_cut = [q[0] * pair.n[0] + q[1] * pair.n[1] for q in pts]
    s_col = [q[0] * pair.u[0] + q[1] * pair.u[1] for q in col]
    return (max(o_cut) - min(o_cut) >= COLUMN_BAND_SHARE * pair.width and
            max(s_cut) - min(s_cut) >= COLUMN_BAND_SHARE * (max(s_col) - min(s_col)))


def _network(pairs: list[_Pair], columns: list[tuple[Polygon, str]],
             accepted_out: Optional[set] = None) -> list[_Element]:
    """The wall network of one layer: primary pairs, the columns they end on, secondary pairs touching the network
    and the joins where a face of a primary pair runs on to wall material (see the section comment). ``accepted_out``
    (6 Nov 2026, Milestone 14 R3 review): filled with the ids of the input pairs the network takes as wall pieces (the
    decision records state the network's answer, not a guess).

    A column joins the network only inside the bands of the wall pieces that end on it, run on through it (the
    corner, T or cross it makes), or that run through it; what stands out of the walls into a room (real02: 40 cm
    columns in 20 cm outer walls) is no wall piece of its own, or ``openings`` would chain the column stubs along a
    wall into a second, thicker wall across the windows. A column ``_Element`` keeps that left-out area in
    ``left_out``."""
    # Plaster coats (real10): a piece stopping a few cm short of a column or of another wall piece runs on to it.
    material = [poly for poly, _ in columns] + [p.polygon() for p in pairs if p.primary]
    tree0 = STRtree(material) if material else None

    def piece(p: _Pair) -> bool:                  # a primary pair or a short piece at least as long as it is thick
        return p.primary or p.hi - p.lo >= p.width - 1e-9

    originals = list(pairs)
    pairs = [_to_material(p, material, tree0) if piece(p) else p for p in pairs]
    prim_pairs = [p for p in pairs if p.primary]
    elems = [_Element("face_pair", p.polygon(), p.ids()) for p in prim_pairs]
    # A column a short piece ends on is a candidate too (real10: the entrance columns beside the kitchen's corner
    # block); like any it joins only through the pieces of the network that end on it (below).
    cols = [(poly, sid) for poly, sid in columns
            if any(_ends_on(p, poly) or _runs_through(p, poly) for p in prim_pairs)
            or any(_ends_on(p, poly) for p in pairs if not p.primary and piece(p))]
    # A short piece shorter than it is thick is a wall end's cap line paired with the face of the wall it meets
    # (real02: the cap of a stub beside a door and the corridor wall's face), not a wall piece; a piece of a stepped
    # run is primary (``stepped_runs``).
    rest = [p for p in pairs if not p.primary and p.hi - p.lo >= p.width - 1e-9]
    while rest and elems:
        tree = STRtree([e.polygon for e in elems] + [c for c, _ in cols])
        keep = [p for p in rest if len(tree.query(p.polygon().buffer(PAIR_TOUCH_M, join_style=2),
                                                  predicate="intersects"))]
        if not keep:
            break
        elems.extend(_Element("face_pair", p.polygon(), p.ids()) for p in keep)
        rest = [p for p in rest if p not in keep]
    accepted = prim_pairs + [p for p in pairs if not p.primary and p.hi - p.lo >= p.width - 1e-9 and p not in rest]
    if accepted_out is not None:
        taken = {id(p) for p in accepted}
        accepted_out.update(id(o) for o, p in zip(originals, pairs) if id(p) in taken)
    # Joins first, against the whole columns (a face hidden behind a wardrobe runs on to a column's side) ...
    work = elems + [_Element("column", poly, [sid]) for poly, sid in cols]
    seen: set = set()
    joins: list[tuple[_Element, _Pair]] = []
    for _ in range(2):
        new = []
        tree = STRtree([e.polygon for e in work])
        for p in prim_pairs:
            for line in p.lines:
                for side in (-1, 1):
                    j = _join(p, line, side, work, tree)
                    key = tuple(round(v, 4) for v in j[0].polygon.bounds) if j is not None else None
                    if j is not None and key not in seen:
                        seen.add(key)
                        new.append(j)
        if not new:
            break
        joins.extend(new)
        work.extend(e for e, _ in new)
    elems.extend(e for e, _ in joins)
    # ... then each column cut to the bands of the pieces and joins that end on it.
    ending = accepted + [jp for _, jp in joins]
    for poly, sid in cols:
        reach = math.dist(poly.bounds[:2], poly.bounds[2:])
        enders = [p for p in ending if _ends_on(p, poly)]
        through = [p for p in accepted if _runs_through(p, poly)]
        if len(enders) == 1 and not through:
            # real10 (1 Nov 2026): a column only one wall piece ends on, with no wall running through it, stands
            # free at a wall end: a pier or a jamb (the building entrance's two columns), kept whole.
            elems.append(_Element("column", poly, [sid]))
            continue
        bands = [p.polygon(p.lo - reach, p.hi + reach) for p in enders]
        bands += [p.polygon() for p in through]
        part = poly.intersection(unary_union(bands)) if bands else Polygon()
        left = poly.area - part.area
        for g in (getattr(part, "geoms", [part]) if not part.is_empty else []):
            if g.geom_type == "Polygon" and g.area > 1e-8:
                elems.append(_Element("column", g, [sid], left_out=left))
                left = 0.0
    return elems


def _to_material(p: _Pair, material: list[Polygon], tree) -> _Pair:
    """real10 (1 Nov 2026): the masonry faces of a wall stop 2-3 cm short of the column or the wall they meet (the
    plaster coat fills the gap), so the piece is cut off from the wall network. A piece whose end lies within
    ``COLUMN_GAP_M`` of wall material (a column, another piece) that it meets across >= 80 % of its thickness runs on to
    that material's near side (a piece parallel to it, in line with it, is not met this way)."""
    import dataclasses

    if tree is None:
        return p
    own = p.polygon()
    lo, hi = p.lo, p.hi
    for a, b, low in ((p.lo - COLUMN_GAP_M, p.lo, True), (p.hi, p.hi + COLUMN_GAP_M, False)):
        probe = p.polygon(a, b)
        best = None
        for i in tree.query(probe):
            poly = material[int(i)]
            if poly.equals(own):
                continue
            cut = probe.intersection(poly)
            if cut.is_empty or cut.area <= 0:
                continue
            cut = max(getattr(cut, "geoms", [cut]), key=lambda g: g.area)
            if cut.geom_type != "Polygon":
                continue
            ring = list(cut.exterior.coords)
            o = [q[0] * p.n[0] + q[1] * p.n[1] for q in ring]
            if max(o) - min(o) < COLUMN_BAND_SHARE * p.width:
                continue
            sv = [q[0] * p.u[0] + q[1] * p.u[1] for q in ring]
            near = max(sv) if low else min(sv)
            if best is None or (near > best if low else near < best):
                best = near
        if best is None:
            continue
        if low and best < p.lo - 1e-9:
            lo = best - PAIR_TOUCH_M / 2.0
        elif not low and best > p.hi + 1e-9:
            hi = best + PAIR_TOUCH_M / 2.0
    if lo == p.lo and hi == p.hi:
        return p
    return dataclasses.replace(p, lo=lo, hi=hi)


def _join(p: _Pair, line: _Line, side: int, elems: list[_Element], tree) -> Optional[tuple[_Element, _Pair]]:
    """The band of ``p`` where ``line`` runs on past the pair end on ``side`` (-1: below lo, +1: above hi): up to the
    first wall material inside the band within ``PAIR_EXTEND_M``, or, when no material is in the band, the whole
    run-on when the face ends within ``PAIR_EXTEND_M`` and the run-on touches other wall material (a corner, a
    column). Returns the join and its band as a pair (columns are cut to the bands that end on them)."""
    start = p.lo if side < 0 else p.hi
    run = (start - line.s0) if side < 0 else (line.s1 - start)
    if run < PAIR_MIN_M:
        return None
    reach = min(run, PAIR_EXTEND_M)
    a, b = (start - reach, start) if side < 0 else (start, start + reach)
    probe = p.polygon(a, b)
    own = p.polygon()
    near = None
    touched = False
    for k in tree.query(probe.buffer(PAIR_TOUCH_M, join_style=2), predicate="intersects"):
        e = elems[int(k)].polygon
        if e.equals(own):
            continue
        cut = e.intersection(probe)
        if not cut.is_empty and cut.area > 1e-8:
            s_vals = [q[0] * p.u[0] + q[1] * p.u[1] for q in _coords(cut)]
            first = max(s_vals) if side < 0 else min(s_vals)
            if near is None or (first > near if side < 0 else first < near):
                near = first
        else:
            touched = True
    if near is not None:
        a, b = (near, start) if side < 0 else (start, near)
        if b - a < PAIR_MIN_M / 2.0:
            return None
    elif not (touched and run <= PAIR_EXTEND_M + 1e-9):
        return None
    return (_Element("face_join", p.polygon(a, b), list(line.ids)),
            _Pair(p.layer, p.u, p.n, a, b, p.lines))


def along_share(elems: list[_Element], base: list[_Element]) -> float:
    """The share of a layer's wall-piece area within ``ALONG_M`` of another layer's walls."""
    pieces = [e.polygon for e in elems if e.kind == "face_pair"]
    if not pieces or not base:
        return 0.0
    mine = unary_union(pieces)
    near = unary_union([e.polygon for e in base]).buffer(ALONG_M, join_style=2)
    return float(mine.intersection(near).area / max(mine.area, 1e-12))


EXISTING_ALONG = 0.6            # filled walls covering this share of a face-line layer's walls ...
EXISTING_AREA = 0.8             # ... with at least this share of their area keep the plan's filled walls (real03)


def _existing_covers(prims: list[WallPrim], elems: list[_Element]) -> Optional[tuple[float, float]]:
    """``(share, area ratio)`` when the filled wall material among ``prims`` covers the face-pair walls ``elems``
    (``EXISTING_ALONG``, ``EXISTING_AREA``), else None."""
    filled = [g for g in _prim_geoms(prims) if g.geom_type == "Polygon"]
    pieces = [e.polygon for e in elems if e.kind == "face_pair"]
    if not filled or not pieces:
        return None
    ex = unary_union(filled)
    mine = unary_union(pieces)
    if mine.area <= 0:
        return None
    share = float(mine.intersection(ex.buffer(ALONG_M, join_style=2)).area / mine.area)
    ratio = float(ex.area / mine.area)
    return (share, ratio) if share >= EXISTING_ALONG and ratio >= EXISTING_AREA else None


def face_stats(anchors: list[tuple[float, float]], geoms: list) -> tuple[list[int], list]:
    """``(held, holes)`` of a layer's walls (and their door and window bridges): the faces (holes of the union) and, per
    face that holds a label, how many labels it holds. One pass for ``counted_rooms``, ``encloses_all_labels`` and the
    paper-room test (round R26-B review: they each rebuilt the faces)."""
    polys = [g.buffer(PAIR_TOUCH_M / 2.0, join_style=2) for g in geoms if g is not None and not g.is_empty]
    if not polys:
        return [], []
    u = unary_union(polys)
    holes = [Polygon(r) for part in getattr(u, "geoms", [u]) if part.geom_type == "Polygon" for r in part.interiors]
    if not holes or not anchors:
        return [], holes
    tree = STRtree(holes)
    held: dict[int, int] = {}
    for a in anchors:
        pt = Point(a)
        for i in tree.query(pt):
            if holes[int(i)].contains(pt):
                held[int(i)] = held.get(int(i), 0) + 1
                break
    return list(held.values()), holes


def rooms_of(held: list[int], n_labels: int) -> int:
    """The rooms of ``face_stats``' ``held`` counts: one face that holds every label of a plan of two labels or more (a
    ring round the whole plan: a balcony outline, a sheet frame) puts none of them apart and counts for nothing."""
    if len(held) == 1 and n_labels >= 2 and held[0] >= n_labels:
        return 0
    return len(held)


def one_face_of(held: list[int], n_labels: int) -> bool:
    """True when one face holds every label (>= 2) of the plan (see ``rooms_of``)."""
    return len(held) == 1 and n_labels >= 2 and held[0] >= n_labels


def separate_rooms(anchors: list[tuple[float, float]], geoms: list) -> int:
    """How many separate faces of a layer's walls (and their door and window bridges) hold a room label: the walls of a
    plan part its labels into rooms; an outline around the building (balconies, railings) holds them all in one."""
    return len(face_stats(anchors, geoms)[0])


def counted_rooms(anchors: list[tuple[float, float]], geoms: list) -> int:
    """``separate_rooms`` for the wall-layer vote (round R26-B, 7 Dec 2026): rooms count when they are separated from one
    another; one face that holds every label counts for nothing (``rooms_of``; the evidence note says so)."""
    return rooms_of(face_stats(anchors, geoms)[0], len(anchors))


def encloses_all_labels(anchors: list[tuple[float, float]], geoms: list) -> bool:
    """True when one face of the layer's walls holds every label (>= 2) of the plan (see ``counted_rooms``)."""
    return one_face_of(face_stats(anchors, geoms)[0], len(anchors))


FRAME_LABEL_OUT_SHARE = 0.25   # ... and this share of the labels inside the frame (one outdoor label of many is no evidence)
FRAME_LABEL_TOL_M = 0.5        # a label this far outside the chosen walls' box (the frame's plan has none)
FRAME_WALL_MARGIN_M = 1.0      # round R26-B: the walls of a frame's plan lie at least this far inside it, on every side


def _walls_box(elems: list) -> Optional[tuple]:
    polys = [e.polygon for e in elems]
    return unary_union(polys).bounds if polys else None


def _frame_margin_m(elems: list, frame: dict, s: float) -> Optional[float]:
    """How far (m) the chosen walls' box lies inside the frame's box: the smallest gap on any side."""
    box = _walls_box(elems)
    if box is None:
        return None
    b = [v * s for v in frame["box"]]
    return min(box[0] - b[0], box[1] - b[1], b[2] - box[2], b[3] - box[3])


def _frame_hugs_walls(elems: list, frames: list, s: float, anchors=()) -> Optional[str]:
    """Why a frame is no frame (a reason), or None: the chosen walls' box lies less than ``FRAME_WALL_MARGIN_M`` inside the
    frame's box on some side (the frame is the building's own outline), or ``FRAME_LABEL_OUT_SHARE`` of the room labels inside the frame lie outside
    the chosen walls' box by more than ``FRAME_LABEL_TOL_M`` (a sheet frame bounds no labelled room: the rectangle is the
    building's wall ring and the walls found are only a part of the plan)."""
    box = _walls_box(elems)
    if box is None:
        return None
    for f in frames:
        gap = _frame_margin_m(elems, f, s)
        if gap < FRAME_WALL_MARGIN_M:
            return (f"the chosen walls lie {gap:.2f} m inside the rectangle on layer '{f['layer']}' (under "
                    f"{FRAME_WALL_MARGIN_M:g} m): it is the building's outline, not a sheet frame")
        b = [v * s for v in f["box"]]
        inside = [a for a in anchors if b[0] <= a[0] <= b[2] and b[1] <= a[1] <= b[3]]
        tol = FRAME_LABEL_TOL_M
        out = [a for a in inside if not (box[0] - tol <= a[0] <= box[2] + tol and box[1] - tol <= a[1] <= box[3] + tol)]
        if inside and len(out) >= FRAME_LABEL_OUT_SHARE * len(inside):
            return (f"{len(out)} of the {len(inside)} room labels inside the rectangle on layer '{f['layer']}' lie outside "
                    f"the chosen walls' box by more than {tol:g} m (the walls lie {gap:.2f} m inside it): a sheet frame "
                    f"bounds no labelled room, it is the building's outline")
    return None


PAPER_FACTOR = 2.0             # round R26-B: a room larger than this times the labelled rooms together is paper
PAPER_MIN_M2 = 20.0            # ... and larger than this


def _paper_room(labels: list, anchors: list, holes: list) -> Optional[tuple[float, float]]:
    """``(room m2, labelled m2)`` when a face (``face_stats`` holes) holds a label and is larger than ``PAPER_FACTOR``
    times the plan's labelled rooms together (the area texts of the labels; labels without one count as the mean of those
    with one; needs an area text on at least half of the labels), else None."""
    known = [b.area_m2 for b in labels if getattr(b, "area_m2", None)]
    if not known or len(known) * 2 < len(labels):
        return None
    labelled = sum(known) * len(labels) / len(known)
    best = 0.0
    for h in holes:
        if any(h.contains(Point(a)) for a in anchors):
            best = max(best, h.area)
    if best > max(PAPER_FACTOR * labelled, PAPER_MIN_M2):
        return round(best, 1), round(labelled, 1)
    return None


def _parts_count(elems: list[_Element]) -> int:
    """The separate parts of a wall network (its pieces touching within ``PAIR_TOUCH_M``)."""
    if not elems:
        return 0
    u = unary_union([e.polygon.buffer(PAIR_TOUCH_M / 2.0, join_style=2) for e in elems])
    return len(getattr(u, "geoms", [u]))


def grid_crossings(pairs: list[_Pair]) -> tuple[int, int]:
    """``(through, meet)`` of a layer's primary wall pieces: the places where two pieces of different directions meet
    (their centre lines within half the other's width), and those where both run on past the meeting point by
    ``GRID_END_M`` plus the other's width (a + crossing: axis lines; walls meet at T and L joints, a drawn wall's faces
    stop at the wall they meet)."""
    prim = [p for p in pairs if p.primary]
    if len(prim) < 2:
        return 0, 0
    from shapely.geometry import LineString

    lines = []
    for p in prim:
        mid = (p.lines[0].off + p.lines[1].off) / 2.0
        lines.append(LineString([p.point(p.lo, mid), p.point(p.hi, mid)]))
    tree = STRtree(lines)
    through = meet = 0
    for i, (p, li) in enumerate(zip(prim, lines)):
        for j in tree.query(li.buffer(p.width / 2.0 + PAIR_TOUCH_M)):
            j = int(j)
            if j <= i:
                continue
            q = prim[j]
            if abs(p.u[0] * q.u[0] + p.u[1] * q.u[1]) > math.cos(math.radians(30.0)):
                continue                                  # (nearly) parallel: no meeting of two directions
            if li.distance(lines[j]) > (p.width + q.width) / 2.0 + PAIR_TOUCH_M:
                continue
            meet += 1
            x = li.intersection(lines[j])
            if x.is_empty or x.geom_type != "Point":
                continue
            s_p = x.x * p.u[0] + x.y * p.u[1]
            s_q = x.x * q.u[0] + x.y * q.u[1]
            if min(s_p - p.lo, p.hi - s_p) >= GRID_END_M + q.width and \
                    min(s_q - q.lo, q.hi - s_q) >= GRID_END_M + p.width:
                through += 1
    return through, meet


def _gap_bridges(pairs: list[_Pair]) -> list[Polygon]:
    """For the label test only: the gaps (<= ``BRIDGE_M``) between wall pieces of one band (the same direction and
    faces within 1 cm), where doors and windows are drawn (synthetic-07's basement: seven window gaps let the rays
    out of the Salon). The walls themselves keep their gaps: ``openings`` reads them."""
    bands: dict[tuple, list[_Pair]] = {}
    for p in pairs:
        key = (round(_angle_mod180((0.0, 0.0), p.u), 0), round(p.lines[0].off, 2), round(p.lines[1].off, 2))
        bands.setdefault(key, []).append(p)
    out = []
    for items in bands.values():
        items.sort(key=lambda p: p.lo)
        reach = items[0].hi
        for a, b in zip(items, items[1:]):
            reach = max(reach, a.hi)
            if 0.0 < b.lo - reach <= BRIDGE_M:
                out.append(a.polygon(reach, b.lo))
    return out


def _coords(geom) -> list:
    if geom.geom_type == "Polygon":
        return list(geom.exterior.coords)
    return [q for g in getattr(geom, "geoms", []) for q in _coords(g)]


def _labels_m(page: GenericPage, s: float) -> list:
    """Indoor room-label anchors (page metres) by the generic label blocks."""
    from wenart.ingest.generic import labels as LB
    from wenart.ingest.generic.model import TextRun

    texts = [TextRun(id=t.id, text=t.text, box=tuple(v * s for v in t.box), height=t.height * s,
                     rotation_deg=t.rotation_deg, source=t.source) for t in page.texts]
    # 12 Nov 2026 (round-2 review, A2-FC7): a label named only by the generic '<word> ODASI' does not vote here (the
    # label vocabulary names rooms; it must not flip a plan's wall layers)
    from wenart import building as B

    return [b for b in LB.merge_label_blocks(texts) if not b.exterior and not B.generic_odasi_only(b.name)]


def closed_in(anchors: list[tuple[float, float]], geoms: list) -> list[bool]:
    """Per anchor: not inside wall material and >= ``RAY_HIT_SHARE`` of ``RAY_COUNT`` rays hit ``geoms`` within
    ``RAY_REACH_M`` (door gaps let a few rays through, an open-ended layer most)."""
    if not geoms or not anchors:
        return [False] * len(anchors)
    from shapely.geometry import LineString

    tree = STRtree(geoms)
    out = []
    for x, y in anchors:
        pt = Point(x, y)
        inside = [k for k in tree.query(pt, predicate="intersects") if geoms[int(k)].geom_type == "Polygon"]
        if inside:
            out.append(False)
            continue
        rays = []
        for k in range(RAY_COUNT):
            t = 2.0 * math.pi * (k + 0.5) / RAY_COUNT
            rays.append(LineString([(x, y), (x + RAY_REACH_M * math.cos(t), y + RAY_REACH_M * math.sin(t))]))
        hit_ray, _ = tree.query(rays, predicate="intersects")
        out.append(len(set(hit_ray.tolist())) >= RAY_HIT_SHARE * RAY_COUNT)
    return out


def _prim_geoms(prims: list[WallPrim]) -> list:
    from shapely.geometry import LineString

    out = []
    for p in prims:
        for poly in p.polygons:
            g = Polygon(poly)
            if g.is_valid and g.area > 0:
                out.append(g)
        out.extend(LineString([a, b]) for a, b in p.lines if a != b)
    return out


def face_pair_walls(page: GenericPage, units_to_m: float, prims: list[WallPrim],
                    dimension_ids: frozenset = frozenset(), decisions=None,
                    exclude_layers: frozenset = frozenset(), keep_frames: bool = False) -> tuple[list[WallPrim], dict]:
    """``(prims, choice)``: the page's primitives with the face-pair walls of the layer chosen by evidence added
    (the other primitives kept only where they touch them), or unchanged; ``choice`` says why (see the section
    comment above). ``decisions`` (5 Nov 2026, Milestone 14 R3): every pair considered, kept or dropped, becomes a
    ``wall_or_notation`` record (``_record_pair_decisions``); recording changes nothing here. ``exclude_layers``
    (round R26-B, the paper-room revote): layers the vote leaves out; ``keep_frames``: the sheet frames are not left out
    (the vote without them decided nothing, or the walls it chose hug the frame: the frame is the building's outline)."""
    s = float(units_to_m)
    labels = _labels_m(page, s)
    choice: dict = {"used": False, "labels": len(labels), "layers": []}
    # real10 (1 Nov 2026): the 2nd basement (3 labels) and the roof terrace (2 labels) of a document whose other plans
    # chose their wall layers by evidence: a plan with too little evidence of its own takes those layers.
    document = tuple(getattr(page, "document_wall_layers", ()) or ())
    if not labels and not document:
        choice["reason"] = "no room labels: no evidence to choose a wall layer"
        return prims, choice
    anchors = [b.anchor for b in labels]
    need = LAYER_EXPLAINS * len(labels)
    existing = sum(closed_in(anchors, _prim_geoms(prims))) if prims and labels else 0
    choice["existing_closed_in"] = existing
    if labels and existing >= need:
        choice["reason"] = f"the other wall primitives close in {existing} of {len(labels)} labels"
        return prims, choice
    columns = _column_candidates(page, s)
    rows = []
    skip = {i for p in prims for i in p.stroke_ids}
    # round A (4 Dec 2026, staged ``sr_name_conflict``): a window bundle, a door leaf or a tread run drawn on a wall layer
    # (its geometry against its name, ``stroke_roles``) never makes wall faces
    from wenart.ingest.generic import stroke_roles as _SRL
    skip |= _SRL.face_pair_skip(page)
    # Round R26-B (7 Dec 2026, rule ``sheet_frame``, real26's basement): a rectangle round the whole plan closes in every
    # label trivially and won the vote over the drawn walls. A sheet frame (``frame.frame_strokes``) is left out of the vote
    # (never a wall layer's face line, never a room boundary) when the vote decides without it and the walls lie well inside
    # it; else it stays (an outer wall drawn as one closed rectangle is no frame): the vote runs again with it, logged.
    from wenart.ingest.generic import frame as _FRM
    found_frames = [] if keep_frames else _FRM.frame_strokes([st for st in page.strokes if st.id not in skip])
    skip |= {i for f in found_frames for i in f["stroke_ids"]}
    if found_frames:
        choice["frames"] = [{k: v for k, v in f.items() if k != "stroke_ids"} for f in found_frames]

    def rerun() -> tuple:
        return face_pair_walls(page, units_to_m, prims, dimension_ids, decisions, exclude_layers=exclude_layers,
                               keep_frames=True)

    def with_frames(why: str, out: Optional[tuple] = None) -> tuple:
        out = out or rerun()
        out[1]["frames_kept"] = {"frames": choice["frames"], "reason": why}
        return out
    by_layer = _straight_pieces(page, s, skip)
    # 3 Nov 2026: every layer's straight pieces 0.1-2 m long (a stair's treads are often on its own layer), for the
    # flight test of the pairs (``_drop_flight_pairs``)
    tread_like = [(a, b) for pcs in by_layer.values() for _sid, a, b in pcs if 0.1 <= math.dist(a, b) <= 2.0]
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import stroke_roles as SR
    rings_by_layer, solids = layer_rings(page, s)       # 24 Nov 2026: the layers' even-odd fill (``drop_hole_pairs``)
    hole_bands: dict[str, list] = {}                    # ... the bands found empty (their pairs), per layer
    drawn = _drawn_lines(page, s) if rings_by_layer else None
    cands: list[dict] = []          # 5 Nov 2026 (R3): every pair considered per layer, with the drop that took it
    for layer, pieces in by_layer.items():
        if layer in exclude_layers:
            continue
        if LN.layer_role(layer) in NOTATION_ROLES:
            # 4 Nov 2026 (real17 L0, user: "the drawing seems ok"): the sheet's double frame on the text layer YAZILAR
            # closed in every label and was chosen as the walls; notation layers never draw walls (UL296)
            if decisions is not None:            # paired for the record only: the layer never draws a wall
                cands.append(_candidate_pairs(layer, pieces, notation=True))
            continue
        if SR.pseudo_role(layer) in SR.NON_WALL_ROLES:
            # Round A (4 Dec 2026, lesson: a recognised window, door, stair or fixture stroke never makes a wall face):
            # a silent layer's strokes the stroke-role pass gave such a role are paired for the record only
            if decisions is not None:
                cands.append(_candidate_pairs(layer, pieces, notation=True))
            continue
        ids = {sid for sid, _, _ in pieces}
        dims = ids & set(dimension_ids)
        if dims and len(dims) >= DIMENSION_LAYER_SHARE * len(ids):
            pieces = [pc for pc in pieces if pc[0] not in dims]
        pairs: list[_Pair] = []
        long_lines = paired = 0
        groups = [(u, n, _merge_lines(group, u, n)) for u, n, group in _direction_groups(pieces)]
        considered: list[_Pair] = []
        dropped: dict[int, str] = {}
        edge_cands: list[_Pair] = []
        edge_spans: list = []
        all_lines: list[_Line] = []
        for u, n, lines in groups:
            all_lines.extend(lines)
            paired_all = _pairs_of(lines, layer, u, n)
            considered.extend(paired_all)
            found = _drop_tread_runs(paired_all)
            dropped.update({id(p): "tread_run" for p in paired_all if id(p) not in {id(q) for q in found}})
            stepped_runs(found)
            before = found
            found = _drop_wide_bands(found)
            dropped.update({id(p): "wide_band" for p in before if id(p) not in {id(q) for q in found}})
            found, holes = drop_hole_pairs(found, rings_by_layer.get(layer) or [], solids, anchors, drawn=drawn)
            dropped.update({id(p): "hole" for p in holes})
            hole_bands.setdefault(layer, []).extend(holes)
            # the pieces of any layer across these (about 90 degrees): the treads of a flight crossing a pair's band
            if any(p.width >= FLIGHT_PAIR_MIN_W for p in found):
                cross = [LineString([a, b]) for a, b in tread_like
                         if abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) < 0.1 * math.dist(a, b)]
                before = found
                found = _drop_flight_pairs(found, cross)
                dropped.update({id(p): "flight" for p in before if id(p) not in {id(q) for q in found}})
            # 22 Nov 2026: a thin pair at whose one face a flight's treads end, as long as the flight (its open side);
            # dropped below, once every direction's pairs are known (its two ends must touch no other wall piece)
            if any(p.width <= STAIR_EDGE_MAX_W for p in found):
                across = [(a, b) for a, b in tread_like
                          if abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) < 0.1 * math.dist(a, b)]
                edge_cands.extend(_drop_stair_edge_pairs(found, across)[1])
                edge_spans.extend(stair_edge_spans(found, across))       # S2: the open side on a longer piece
            pairs.extend(found)
            in_pairs = {id(ln) for p in found if p.primary for ln in p.lines}
            for ln in lines:
                if ln.s1 - ln.s0 >= PAIR_OVERLAP_M:
                    long_lines += 1
                    paired += id(ln) in in_pairs
        # 24 Nov 2026 (review of the walls round, swiss-b534 L0/L1): the wall across a duct's end runs on over the
        # duct's two leaves (``close_hole_ends``), so dropping the duct's band leaves no gap at its junction squares
        pairs = close_hole_ends(pairs, hole_bands.get(layer) or [])
        edges = free_standing(edge_cands, pairs)
        if edges:
            pairs = [p for p in pairs if id(p) not in {id(e) for e in edges}]
            dropped.update({id(p): "stair_edge" for p in edges})
        cand = {"layer": layer, "pairs": considered, "dropped": dropped, "lines": all_lines, "notation": False,
                "dimension_pieces": len(dims)}
        if decisions is not None:
            cands.append(cand)
        if not any(p.primary for p in pairs):
            continue
        elems = _network(pairs, columns)
        geoms = [e.polygon for e in elems] + _gap_bridges(pairs)
        hits = closed_in(anchors, geoms)
        held, holes = face_stats(anchors, geoms)
        rooms = rooms_of(held, len(anchors))
        one_face = one_face_of(held, len(anchors))
        widths = sorted({round(p.width, 3) for p in pairs if p.primary})
        through, meet = grid_crossings(pairs)
        grid = through >= GRID_CROSS_MIN and through >= GRID_CROSS_SHARE * max(meet, 1)
        rows.append({"layer": layer, "closed_in": sum(hits), "pair_share": round(paired / max(long_lines, 1), 3),
                     "pairs": sum(1 for p in pairs if p.primary), "widths_m": widths[:8],
                     "crossings": [through, meet], "grid": grid, "rooms": rooms, "one_face": one_face, "_elems": elems, "_holes": holes,
                     "_pairs": pairs, "_spans": [sp for sp in edge_spans if id(sp[0]) not in dropped],
                     "_cand": cand})
    # An axis grid closes in the rooms too (real10's double-line axes, 0.10 m apart, closed in 8 of 9 labels and beat
    # the walls): it never wins, whatever it closes in.
    # real10 (1 Nov 2026): the typical floor's layer 0 closed in all 10 labels only because its balcony and railing
    # outlines ring the building; the walls (DUVAR, 8 of 10) part the labels into their rooms. Among the layers that
    # close in enough labels, the one parting them into the most separate rooms wins.
    rows.sort(key=lambda r: (r["grid"], r["closed_in"] < need, -r["rooms"], -r["closed_in"], -r["pair_share"],
                             -r["pairs"], r["layer"]))
    choice["layers"] = [{k: v for k, v in r.items() if k not in ("_elems", "_spans", "_cand", "_holes")} for r in rows]
    decided = bool(rows) and labels and not rows[0]["grid"] and rows[0]["closed_in"] >= need
    if decided and document and rows[0]["layer"] not in document \
            and rows[0]["closed_in"] - 1 < LAYER_EXPLAINS * (len(labels) - 1):
        # 12 Nov 2026 (round-2 review, A2-FC7: one more label, 'ELK. PANO ODASI', let real10's basement decide on its
        # own 3 of 4 and drop the document's masonry layer, whose lines then read as two windows): a plan whose own best
        # layer would no longer decide with one of its closed-in labels fewer keeps the document's layers
        choice["fragile"] = {"layer": rows[0]["layer"], "closed_in": rows[0]["closed_in"], "labels": len(labels)}
        decided = False
    picked = [r for r in rows if r["layer"] in document and not r["grid"]] if document and not decided else []
    # 2 Nov 2026 (real10's 2nd basement, user: "2nd basement is fully underground and fully walled around"; its
    # reinforced-concrete outer walls are drawn on the column layer 'kolon', which ranked first on the plan's own
    # evidence, while the document's plaster and masonry layers left the outer ring open and the level out): a plan
    # with too few labels to decide takes the document's layers and its own best layer when that layer is no grid,
    # closes in at least as many labels as the document's best and pairs well (``OWN_PAIR_SHARE``)
    if picked and rows and rows[0] not in picked and not rows[0]["grid"] \
            and rows[0]["closed_in"] >= max(1, max(r["closed_in"] for r in picked)) \
            and rows[0]["pair_share"] >= OWN_PAIR_SHARE:
        picked = [rows[0]] + picked
    if not decided and not picked and found_frames:
        # No layer closes in the labels without the frame. The frame is still no wall when the best other wall layer lies
        # well inside it and the frame layer, voting with it, is only a ring that parts no labels (one face holds all of
        # them): the vote then decides nothing, as it would without the frame, and the frame goes (confirmed). Else it stays.
        best = rows[0] if rows and not rows[0]["grid"] else None
        if best is None:
            return with_frames("no other layer has face pairs: the frame stays the walls' candidate")
        hugged = _frame_hugs_walls(best["_elems"], found_frames, s, anchors)
        if hugged:
            return with_frames(hugged)
        out = rerun()
        top = (out[1].get("layers") or [None])[0]
        if not (out[1].get("used") and top and top["layer"] in {f["layer"] for f in found_frames} and top.get("one_face")):
            return with_frames("the frame layer parts the labels into rooms: it is not a ring round the plan", out)
        page.frames_confirmed = [dict(f, margin_m=round(_frame_margin_m(best["_elems"], f, s), 2)) for f in found_frames]
        choice["frame_confirmed"] = (f"no layer closes in >= {LAYER_EXPLAINS:.0%} of the labels without the frame, but the "
                                     f"frame layer '{top['layer']}' is a ring that holds all {len(labels)} labels in one face "
                                     f"and the best other wall layer '{best['layer']}' ({best['closed_in']}) lies well "
                                     f"inside it: left out")
    if not decided and not picked:
        _record_pair_decisions(decisions, page, s, cands, rows, set(), decided=False, dimension_ids=dimension_ids)
        if rows and rows[0]["grid"]:
            choice["reason"] = (f"only axis grids close in the labels: "
                                f"{', '.join(repr(r['layer']) for r in rows if r['grid'])} (their pieces cross "
                                f"straight through each other)")
            return prims, choice
        best = rows[0] if rows else None
        choice["reason"] = (f"no layer's face pairs close in >= {LAYER_EXPLAINS:.0%} of the {len(labels)} labels"
                            + (f" (best: '{best['layer']}' {best['closed_in']})" if best else ""))
        return prims, choice
    win = rows[0] if decided else picked[0]
    runner = (rows[1] if len(rows) > 1 else None) if decided else None
    if found_frames:
        hugged = _frame_hugs_walls(win["_elems"], found_frames, s, anchors)
        if hugged:
            return with_frames(hugged)
    # 2 Nov 2026 (real03): the structure drawing's outline layer ('D BLOK_STA_NK$0$MYD - IZ-1', 0.30-0.35 m concrete
    # walls only) closed in 54 of 66 labels and replaced the plan's own filled walls (123 pieces with every partition):
    # the rooms came out merged and 5-7 % small. Filled wall material that already covers the chosen layer's walls
    # (``EXISTING_ALONG`` of their area within ``ALONG_M``) and is at least ``EXISTING_AREA`` of their area is the
    # better evidence: the layer only draws the same walls again, so the filled walls are kept.
    kept = _existing_covers(prims, win["_elems"])
    if kept is not None:
        # (the layer draws the filled walls again: its pairs are walls, the filled material builds them)
        _record_pair_decisions(decisions, page, s, cands, rows, {win["layer"]}, decided=decided,
                               dimension_ids=dimension_ids, columns=columns)
        choice["reason"] = (f"the plan's filled wall material covers {kept[0]:.0%} of layer '{win['layer']}''s walls "
                            f"and is {kept[1]:.1f} times their area: the layer draws the same walls again; the filled "
                            f"walls are kept")
        choice["existing_covers"] = {"layer": win["layer"], "share": round(kept[0], 3), "area_ratio": round(kept[1], 2)}
        return prims, choice
    # Round R26-B (7 Dec 2026): the chosen layer builds a room larger than the plan's labelled rooms together (a paper
    # room: a ring that is no wall, a frame the frame rule missed): the vote runs again without that layer, logged
    paper = _paper_room(labels, anchors, win["_holes"])
    if paper is not None and win["layer"] not in exclude_layers:
        revote = {"layer": win["layer"], "room_m2": paper[0], "labelled_m2": paper[1],
                  "reason": f"layer '{win['layer']}' builds a room of {paper[0]:.0f} m2 round the labels; the plan's "
                            f"labelled rooms together are {paper[1]:.0f} m2: a room of paper"}
        # probed without the decision log: when nothing else decides, this call goes on and records once
        prims2, choice2 = face_pair_walls(page, units_to_m, prims, dimension_ids, None,
                                          exclude_layers=frozenset(exclude_layers) | {win["layer"]},
                                          keep_frames=keep_frames)
        if choice2.get("used"):
            if decisions is not None:
                prims2, choice2 = face_pair_walls(page, units_to_m, prims, dimension_ids, decisions,
                                                  exclude_layers=frozenset(exclude_layers) | {win["layer"]},
                                                  keep_frames=keep_frames)
            choice2["wall_layer_revote"] = dict(revote, result=f"layer '{choice2['layers'][0]['layer']}' chosen without it")
            return prims2, choice2
        choice["wall_layer_revote"] = dict(revote, result="no other layer decides: the vote stands")
    note = (f"walls drawn as face lines: layer '{win['layer']}' chosen by evidence (closes in {win['closed_in']} of "
            f"{len(labels)} labelled rooms, {win['pair_share']:.0%} of its long strokes pair, widths "
            f"{', '.join(f'{w:.2f}' for w in win['widths_m'])} m); runner-up "
            + (f"'{runner['layer']}' ({runner['closed_in']} of {len(labels)})" if runner else "none"))
    grids = [r["layer"] for r in rows if r["grid"]]
    if grids:
        note += (f"; axis grid layer(s) {', '.join(repr(g) for g in grids)} never chosen (their pieces cross straight "
                 f"through each other)")
    if found_frames:
        note += ("; sheet frame left out (never a wall, never a room boundary; the walls lie "
                 + ", ".join(f"{_frame_margin_m(win['_elems'], f, s):.1f} m" for f in found_frames) + " inside it): "
                 + ", ".join(f"layer {f['layer']!r} box {f['box']}" for f in found_frames))
    one = [r["layer"] for r in rows if r.get("one_face")]
    if one:
        note += (f"; layer(s) {', '.join(repr(x) for x in one)}: one face holds all {len(labels)} labels, not counted "
                 f"as separate rooms")
    if exclude_layers:
        note += (f"; wall_layer_revote: the layer(s) {', '.join(repr(x) for x in sorted(exclude_layers))} built a room of "
                 f"paper and are left out")
    # real10 (1 Nov 2026): a wall drawn by two layers together (masonry DUVAR inside plaster SIVA; some walls on one
    # of them only) left the kitchens and the entrance cut off when only the best layer was read. Another layer that
    # closes in enough labelled rooms on its own and whose wall pieces mostly lie along the chosen layer's walls
    # (``ALONG_SHARE``: the same walls; balcony railings and furniture lie elsewhere) joins when the joined walls do
    # better (``helps``).
    def helps(r: dict) -> bool:
        # The joined walls must do better than the chosen layer alone: part the labels into more rooms or form fewer
        # separate parts (real10: 1 -> 6 rooms; real06's DUVAR adds nothing to its SIVA walls and stays out).
        joined = _network(win["_pairs"] + r["_pairs"], columns)
        geoms = [e.polygon for e in joined] + _gap_bridges(win["_pairs"] + r["_pairs"])
        return counted_rooms(anchors, geoms) > win["rooms"] or _parts_count(joined) < _parts_count(win["_elems"])

    also = [r for r in rows[1:] if not r["grid"] and r["closed_in"] >= need
            and along_share(r["_elems"], win["_elems"]) >= ALONG_SHARE and helps(r)] if decided else picked[1:]
    if not decided:
        note = (f"walls drawn as face lines: layer(s) {', '.join(repr(r['layer']) for r in picked)} as the document's "
                f"other plans chose (this plan's {len(labels)} label(s) close in too few rooms to decide: best "
                f"'{rows[0]['layer']}' {rows[0]['closed_in']})")
    # 2 Nov 2026 (real10, user: "kolon, SIVA and DUVAR are the Turkish words translate into English and it will make
    # sense"): a layer whose name means wall, plaster or column / concrete structure (``layer_names``) draws the
    # building's walls: it joins when its strokes pair into wall pieces and it is no axis grid
    from wenart.ingest.generic import layer_names as LN
    # The name makes the layer a candidate without the label evidence of its own; it joins when the joined walls do
    # better (``helps``: fewer separate parts or the labels parted into more rooms). real06's masonry DUVAR inside
    # its plaster SIVA faces adds nothing and stays out (two offset bands would cut the rooms); real02's column layer
    # A-BA adds nothing (its columns already join as columns); real10's concrete walls on 'kolon' close the ring.
    chosen = {win["layer"]} | {r["layer"] for r in also}
    base_pairs = [pr for r in [win] + list(also) for pr in r["_pairs"]]
    base_elems = _network(base_pairs, columns) if also else win["_elems"]
    base_rooms = counted_rooms(anchors, [e.polygon for e in base_elems] + _gap_bridges(base_pairs)) if anchors else 0
    named = []
    silent = LN.names_silent()
    for r in rows:
        if r["layer"] in chosen or r["grid"]:
            continue
        # 22 Nov 2026 (S5): in a drawing whose layer names say nothing (``layer_names.names_silent``) a layer whose role
        # nothing gave, whose strokes pair as wall faces (``OWN_PAIR_SHARE``) and whose walls lie along the chosen
        # ones (``ALONG_SHARE``: the plaster faces of the same walls) is a candidate as a wall-named layer is
        if not LN.draws_walls(r["layer"]) and not (
                silent and LN.layer_role(r["layer"]) is None and r["pair_share"] >= OWN_PAIR_SHARE
                and along_share(r["_elems"], base_elems) >= ALONG_SHARE):
            continue
        joined = _network(base_pairs + r["_pairs"], columns)
        connects = _parts_count(joined) < _parts_count(base_elems)
        rooms = counted_rooms(anchors, [e.polygon for e in joined] + _gap_bridges(base_pairs + r["_pairs"])) \
            if anchors else 0
        if connects or rooms > base_rooms:
            named.append(r)
            base_pairs = base_pairs + r["_pairs"]
            base_elems = joined
            base_rooms = max(base_rooms, rooms)
    if named:
        also = list(also) + named
        by_name = [r for r in named if LN.name_role(r["layer"])]
        by_geo = [r for r in named if not LN.name_role(r["layer"])]
        if by_name:
            note += "; " + ", ".join(f"'{r['layer']}' ({LN.layer_role(r['layer'])})" for r in by_name) + \
                " join(s) by the name (a wall, plaster or column layer whose walls join the others or part more rooms)"
        if by_geo:
            note += "; " + ", ".join(f"'{r['layer']}' ({LN.layer_role(r['layer']) or 'faces along the walls'})"
                                     for r in by_geo) + \
                " join(s) by the geometry (the layer names say nothing: its strokes pair as walls along the others)"
    layers = [win["layer"]] + [r["layer"] for r in also]
    # S2 (22 Nov 2026): a flight's open side on a longer piece is split off once every wall layer is known, judged
    # against all of them and the plan's other wall primitives (one layer alone leaves a room open: real15 L0's bathroom
    # wall beside its stair, whose other faces are drawn on other layers)
    split = split_stair_edges([sp for r in [win] + list(also) for sp in r.get("_spans") or []],
                              [pr for r in [win] + list(also) for pr in r["_pairs"]], columns, anchors,
                              extra=_prim_geoms(prims))[1]
    if split:
        parts_of = {id(orig): parts for orig, parts in split}
        for r in [win] + list(also):
            if any(id(p) in parts_of for p in r["_pairs"]):
                r["_pairs"] = [q for p in r["_pairs"] for q in (parts_of.get(id(p), [p]))]
                r["_elems"] = _network(r["_pairs"], columns)
                cand = r.get("_cand") or {}
                for p in [p for p in cand.get("pairs") or [] if id(p) in parts_of]:
                    cand["dropped"][id(p)] = "stair_edge_part"
                    cand["pairs"].extend(parts_of[id(p)])
        choice["stair_edges_split"] = len(split)
    elems = list(win["_elems"])
    if also:
        # One network of all the layers drawing the walls: a piece of one layer stopping at the plaster of another
        # (real10: a 20 x 95 cm masonry pier 5 cm short of a plaster-drawn wall) runs on to it (``_to_material``).
        elems = _network([pr for r in [win] + also for pr in r["_pairs"]], columns)
    if also and decided:
        note += (f"; {', '.join(repr(r['layer']) for r in also)} also draw(s) these walls (closes in "
                 f"{', '.join(str(r['closed_in']) for r in also)} of {len(labels)} on its own, its pieces along "
                 f"'{win['layer']}''s walls; the walls of both form {_parts_count(elems)} part(s), "
                 f"{_parts_count(win['_elems'])} with '{win['layer']}' alone)")
    cols = [e for e in elems if e.kind == "column"]
    if cols:
        left = sum(e.left_out for e in cols)
        note += (f"; {len({e.ids[0] for e in cols})} columns join the walls ({left:.2f} m² of them standing out of "
                 f"the wall bands not modelled)")
    if found_frames:
        page.frames_confirmed = [dict(f, margin_m=round(_frame_margin_m(win["_elems"], f, s), 2)) for f in found_frames]
    choice.update(used=True, layer=win["layer"], runner_up=runner["layer"] if runner else None, note=note,
                  reason="face pairs close in the labelled rooms" if decided else "the document's other plans",
                  also=[r["layer"] for r in also])
    face = []
    stroke_layer = {st.id: _layer_key(st) for st in page.strokes}
    layer_of_elem = {id(e): next((stroke_layer[i] for i in e.ids if stroke_layer.get(i) in layers), win["layer"])
                     for e in elems}
    for k, e in enumerate(elems):
        entity = "+".join(e.ids) if e.kind == "face_pair" else (e.ids[0] if e.kind == "column" else
                                                              f"join:{'+'.join(e.ids)}")
        ring = list(e.polygon.exterior.coords)
        # Every edge of the network is a snap target (a T-junction's end face lies on a column edge, not a line).
        edges = [(ring[i], ring[i + 1]) for i in range(len(ring) - 1)]
        face.append(WallPrim(kind=e.kind, entity=entity, stroke_ids=list(e.ids), method="vector",
                             confidence=PAIR_CONFIDENCE, polygons=[ring[:-1]], layer=layer_of_elem[id(e)],
                             faces=edges, note=note))
    # The other primitives closed in too few rooms: only those drawn on the chosen layer (or a wall-layer hatch) stay;
    # the rest (furniture outlines, the column squares the outline rule took) go back to the ordinary strokes.
    layer_of = {st.id: _layer_key(st) for st in page.strokes}
    kept = [p for p in prims if p.kind in ("dxf_hatch", "ring") or
            (p.stroke_ids and all(layer_of.get(i) in layers for i in p.stroke_ids))]
    if len(kept) < len(prims):
        choice["released"] = len(prims) - len(kept)
        for p in face:
            p.note += f"; {len(prims) - len(kept)} other wall primitives off that layer left out"
        choice["note"] = face[0].note if face else note
    _record_pair_decisions(decisions, page, s, cands, rows, set(layers), decided=decided, dimension_ids=dimension_ids,
                           columns=columns)
    return kept + face, choice


PAIR_RECORD_CAP = 300           # 5 Nov 2026 (R3): at most this many records per notation layer (the longest pairs) ...
PAIR_RECORD_PIECES = 1500       # ... and a notation layer with more straight pieces is not paired for the record
TEXT_NEAR_M = 0.3               # a text this close to a pair's centre (a dimension value, a tag, a label)
COLLINEAR_M = 0.01              # lines of one direction at the same offset within this are collinear neighbours


def _candidate_pairs(layer: str, pieces: list, notation: bool) -> dict:
    """The pairs of a notation layer, for the record only (5 Nov 2026, R3): the same pairing as the wall layers get
    (``_direction_groups``, ``_merge_lines``, ``_pairs_of``), skipped when the layer is too big (``PAIR_RECORD_PIECES``)."""
    considered: list[_Pair] = []
    all_lines: list[_Line] = []
    if len(pieces) <= PAIR_RECORD_PIECES:
        for u, n, group in _direction_groups(pieces):
            lines = _merge_lines(group, u, n)
            all_lines.extend(lines)
            considered.extend(_pairs_of(lines, layer, u, n))
    return {"layer": layer, "pairs": considered, "dropped": {}, "lines": all_lines, "notation": notation,
            "dimension_pieces": 0, "skipped": len(pieces) > PAIR_RECORD_PIECES}


def _record_pair_decisions(decisions, page: GenericPage, s: float, cands: list[dict], rows: list[dict],
                           chosen: set, decided: bool, dimension_ids: frozenset = frozenset(),
                           columns: Optional[list] = None) -> None:
    """One ``wall_or_notation`` record per pair considered (5 Nov 2026, Milestone 14 R3; user: "I want structure
    recognition to be cumulatively better with the feedbacks I am giving"): the pair's length, width, layer role,
    neighbours and surroundings as features, the rule that kept or dropped it with the table's confidence
    (``decisions.RULE_CONFIDENCE``) and its answer (``wall`` | ``notation``); the final answer is read off the built
    walls later (``DecisionLog.finalize``). Pure apart from appending to the log; nothing when there is no log."""
    if decisions is None or not cands:
        return
    from wenart.ingest.generic import layer_names as LN

    n_labels = max(1, len(_labels_m(page, s)))
    row_of = {r["layer"]: r for r in rows}
    # 6 Nov 2026 (review): a short pair on a chosen layer is a wall only when the chosen layers' network takes it (at
    # least as long as it is thick and touching a wall piece, ``_network``); the record states that answer
    taken: set = set()
    chosen_pairs = [pr for r in rows if r["layer"] in chosen for pr in r["_pairs"]]
    if chosen_pairs:
        _network(chosen_pairs, columns or [], accepted_out=taken)
    stroke_of = {st.id: st for st in page.strokes}
    texts = [(((t.box[0] + t.box[2]) / 2.0) * s, ((t.box[1] + t.box[3]) / 2.0) * s) for t in page.texts
             if (t.text or "").strip()]
    tx = np.array([p[0] for p in texts]) if texts else None
    ty = np.array([p[1] for p in texts]) if texts else None
    dim_ids = set(dimension_ids)
    for cand in cands:
        layer = cand["layer"]
        role = LN.layer_role(layer) or "none"
        row = row_of.get(layer)
        grid = bool(row and row.get("grid"))
        offsets = sorted(ln.off for ln in cand["lines"])
        # the rule per pair, then at most PAIR_RECORD_CAP records per rule and layer (the longest pairs; a stair's
        # treads give thousands of equal tread-run pairs); what is left out is counted, never silent
        ruled: dict[str, list] = {}
        for p in cand["pairs"]:
            if cand["notation"]:
                rule = "notation_layer"
            elif id(p) in cand["dropped"]:
                rule = cand["dropped"][id(p)]
            elif grid:
                rule = "axis_grid"
            elif layer in chosen and p.primary:
                rule = "wall_chosen_layer" if decided else "wall_document_layer"
            elif layer in chosen:
                rule = "secondary_pair" if id(p) in taken else "secondary_cap"
            else:
                rule = "layer_not_chosen" if decided else "layer_not_chosen_undecided"
            ruled.setdefault(rule, []).append(p)
        for rule, pairs in ruled.items():
            decisions.count_wall(layer, rule, len(pairs), max(0, len(pairs) - PAIR_RECORD_CAP))
            if len(pairs) > PAIR_RECORD_CAP:
                ruled[rule] = sorted(pairs, key=lambda q: -(q.hi - q.lo))[:PAIR_RECORD_CAP]
        for rule, pairs in ruled.items():
            answer = "wall" if rule in ("wall_chosen_layer", "wall_document_layer", "secondary_pair") else "notation"
            for p in pairs:
                _record_pair(decisions, p, layer, role, rule, answer, row, grid, chosen, decided, offsets, stroke_of,
                             dim_ids, tx, ty, n_labels, cand)


def _record_pair(decisions, p: _Pair, layer: str, role: str, rule: str, answer: str, row, grid: bool, chosen: set,
                 decided: bool, offsets: list, stroke_of: dict, dim_ids: set, tx, ty, n_labels: int,
                 cand: dict) -> None:
    """One pair's record (``_record_pair_decisions``): its features, the rule and its answer, its place and centre
    line in page metres (``DecisionLog.finalize`` shifts them to building metres and reads the final answer)."""
    import bisect

    from wenart.ingest.generic import axes as AX
    from wenart.ingest.generic import decisions as DEC

    length = p.hi - p.lo
    ids = p.ids()
    strokes = [stroke_of[i] for i in ids if i in stroke_of]
    mid_off = (p.lines[0].off + p.lines[1].off) / 2.0
    centre = p.point((p.lo + p.hi) / 2.0, mid_off)
    near_text = 0
    if tx is not None:
        near_text = int((np.hypot(tx - centre[0], ty - centre[1]) <= TEXT_NEAR_M).sum())
    collinear = 0
    for ln in p.lines:
        lo_i = bisect.bisect_left(offsets, ln.off - COLLINEAR_M)
        hi_i = bisect.bisect_right(offsets, ln.off + COLLINEAR_M)
        collinear += max(0, hi_i - lo_i - 1)
    f = {"length": length, "width": p.width, "primary": bool(p.primary), "run_length": p.run,
         "aspect": length / p.width if p.width > 0 else 0.0,
         "line_length_max": max(ln.s1 - ln.s0 for ln in p.lines),
         "line_length_min": min(ln.s1 - ln.s0 for ln in p.lines),
         "linetype_axis": any(AX.is_axis_style(st.layer, st.linetype) for st in strokes),
         "in_dimension_chain": any(i in dim_ids for i in ids),
         "in_axis_grid": grid, "inside_block": any(getattr(st, "block", None) for st in strokes),
         "text_within_0_3m": near_text, "collinear_neighbours": collinear,
         "layer_chosen": layer in chosen, "layer_decided": bool(decided),
         "layer_closed_in_share": (row["closed_in"] / n_labels) if row else 0.0,
         "layer_pair_share": row["pair_share"] if row else 0.0,
         "layer_rooms": row["rooms"] if row else 0, "layer_pairs": row["pairs"] if row else 0,
         "layer_dimension_pieces": cand.get("dimension_pieces", 0)}
    for r in ("wall", "plaster", "structure", "door", "window", "glass", "furniture", "text", "dimension", "axis",
              "stair", "finish", "hatch", "none"):
        f[f"role_{r}"] = role == r
    f["role_other"] = f"role_{role}" not in f
    rec = {"kind": DEC.KIND_WALL, "id": "+".join(ids[:4]), "layer": layer,
           "features": {k: DEC._num(v) for k, v in f.items()}, "rule": rule, "rule_answer": answer,
           "rule_confidence": DEC.rule_confidence(rule), "final_answer": None, "decided_by": DEC.DECIDED_RULE,
           "place_page": [round(centre[0], 4), round(centre[1], 4)],
           "axis": round(math.degrees(math.atan2(p.u[1], p.u[0])) % 180.0, 2),
           "line_page": [list(p.point(p.lo, mid_off)), list(p.point(p.hi, mid_off))]}
    decisions.add_wall(rec)


# --------------------------------------------------------------------------
# 2. Mask
# --------------------------------------------------------------------------

class _Grid:
    """Page metres <-> pixel indices of a mask (row 0 at the top, y up in metres)."""

    def __init__(self, x0: float, y1: float, px: float, rows: int, cols: int):
        self.x0, self.y1, self.px, self.rows, self.cols = x0, y1, px, rows, cols

    def to_px(self, p) -> tuple[int, int]:
        return (int(math.floor((p[0] - self.x0) / self.px)), int(math.floor((self.y1 - p[1]) / self.px)))

    def to_px_f(self, p) -> tuple[float, float]:
        return ((p[0] - self.x0) / self.px, (self.y1 - p[1]) / self.px)

    def col_x(self, c: float) -> float:
        return self.x0 + c * self.px

    def row_y(self, r: float) -> float:
        return self.y1 - r * self.px


def _prim_bounds(prims: list[WallPrim]) -> Optional[tuple[float, float, float, float]]:
    xs, ys = [], []
    for p in prims:
        for poly in p.polygons:
            xs.extend(q[0] for q in poly)
            ys.extend(q[1] for q in poly)
        for a, b in p.lines:
            xs.extend((a[0], b[0]))
            ys.extend((a[1], b[1]))
        if p.mask is not None:
            rows, cols = np.asarray(p.mask.mask).shape
            xs.extend((p.mask.origin[0], p.mask.origin[0] + cols * p.mask.px))
            ys.extend((p.mask.origin[1], p.mask.origin[1] - rows * p.mask.px))
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def wall_mask(page: GenericPage, prims: list[WallPrim], units_to_m: float, px_m: float = MASK_PX_M) -> WallMask:
    """Rasterise the primitives into one wall mask in page metres (``px_m`` per pixel)."""
    bounds = _prim_bounds(prims)
    if bounds is None:
        return WallMask(mask=np.zeros((1, 1), bool), origin=(0.0, 0.0), px=px_m, prim_index=np.zeros((1, 1), np.int32),
                        prims=list(prims))
    margin = 5 * px_m
    x0, y0, x1, y1 = bounds[0] - margin, bounds[1] - margin, bounds[2] + margin, bounds[3] + margin
    px = _fit_px(px_m, x1 - x0, y1 - y0)
    cols = int(math.ceil((x1 - x0) / px)) + 1
    rows = int(math.ceil((y1 - y0) / px)) + 1
    grid = _Grid(x0, y1, px, rows, cols)
    mask = np.zeros((rows, cols), np.uint8)
    index = np.zeros((rows, cols), np.int32)
    for k, prim in enumerate(prims):
        layer = _draw_prim(prim, grid)
        mask |= layer
        index[(layer > 0) & (index == 0)] = k + 1
    out = WallMask(mask=mask > 0, origin=(x0, y1), px=px, prim_index=index, prims=list(prims))
    _drop_small_components(out)
    return out


def _draw_prim(prim: WallPrim, grid: _Grid) -> np.ndarray:
    layer = np.zeros((grid.rows, grid.cols), np.uint8)
    if prim.lines:
        pts = [np.array([grid.to_px(a), grid.to_px(b)], np.int32) for a, b in prim.lines]
        cv2.polylines(layer, pts, False, 1, 1, cv2.LINE_8)
        kernel = np.ones((3, 3), np.uint8)
        layer = cv2.morphologyEx(layer, cv2.MORPH_CLOSE, kernel)
        layer = cv2.erode(layer, kernel, iterations=1)
    for poly in prim.polygons:
        one = np.zeros_like(layer)
        cv2.fillPoly(one, [np.array([grid.to_px_f(p) for p in poly], np.float64).round().astype(np.int32)], 1)
        layer ^= one                                   # even-odd within one primitive
    if prim.mask is not None:
        src = np.asarray(prim.mask.mask).astype(np.uint8)
        # Destination pixel (c, r) -> source pixel: x = x0 + (c + 0.5) px -> c_src = (x - ox) / spx - 0.5.
        m = prim.mask
        sx = grid.px / m.px
        a = np.array([[sx, 0.0, (grid.x0 - m.origin[0]) / m.px + 0.5 * sx - 0.5],
                      [0.0, sx, (m.origin[1] - grid.y1) / m.px + 0.5 * sx - 0.5]], np.float64)
        warped = cv2.warpAffine(src, a, (grid.cols, grid.rows), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                                borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        layer |= (warped > 0).astype(np.uint8)
    return layer


def _drop_small_components(wm: WallMask) -> None:
    mask = np.asarray(wm.mask).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    min_px = MIN_COMPONENT_M2 / (wm.px * wm.px)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] < min_px:
            _release(wm, lab == i, f"component of {stats[i, cv2.CC_STAT_AREA] * wm.px * wm.px:.3f} m² "
                                   f"< {MIN_COMPONENT_M2} m² dropped")


def _release(wm: WallMask, region: np.ndarray, note: str) -> None:
    """Clear a mask region; primitives drawn only there give their strokes back (they are not walls)."""
    index = np.asarray(wm.prim_index)
    inside = set(np.unique(index[region]).tolist()) - {0}
    wm.mask[region] = False
    remaining = set(np.unique(index[np.asarray(wm.mask)]).tolist())
    for k in inside:
        if k not in remaining:
            wm.dropped_strokes.update(wm.prims[k - 1].stroke_ids)
    index[region] = 0
    wm.notes.append(note)


# --------------------------------------------------------------------------
# 3. Rectangles, faces, WallItems
# --------------------------------------------------------------------------

@dataclass
class _Rect:
    axis: str                  # "h" (long side along x) | "v"
    x0: float
    y0: float
    x1: float
    y1: float
    prims: set = field(default_factory=set)
    snapped: int = 0

    @property
    def length(self) -> float:
        return (self.x1 - self.x0) if self.axis == "h" else (self.y1 - self.y0)

    @property
    def thickness(self) -> float:
        return (self.y1 - self.y0) if self.axis == "h" else (self.x1 - self.x0)


def walls_from_mask(mask: MaskLayer, outline_strokes_m: list[Stroke], file_rel: str, page_no: int,
                    units_to_m: Optional[float] = None) -> tuple[list[WallItem], dict]:
    """Wall rectangles from a wall mask (page metres) with faces snapped to the outline strokes.

    R26-D (15 Dec 2026): the walls within ``ANGLED_DEG`` of the axes that S2 rebuilds on their drawn angle are measured on
    the page. When the page has any, it is read twice (``_walls_from_mask``): with them and axis-only; the rebuild is kept
    unless more than ``angled_rebuild_max_loss_share`` (``rebuild_params``) of the axis-only walls' drawn length lies under no rebuilt wall (``uncovered_length``) or the bare walls' closed faces fall (``info
    ["angled_rebuild"]``, a reading decision ``decided_by: code``, also a warning); then the axis-only walls stand.

    Returns ``(walls, info)``; ``info`` holds ``thickness_classes``, ``iou``, ``missed_m2``, ``dominant_deg``,
    ``faces_snapped``/``faces_unsnapped``, ``primitives``, ``dropped_strokes`` (primitive strokes that turned out
    not to be walls; §2.8 treats them as ordinary strokes), ``notes`` and ``warnings``.
    """
    walls, info = _walls_from_mask(mask, outline_strokes_m, file_rel, page_no, units_to_m, True)
    if not info.get("near_axis_angled"):
        return walls, info
    axis_walls, axis_info = _walls_from_mask(mask, outline_strokes_m, file_rel, page_no, units_to_m, False)
    rec = rebuild_check(walls, axis_walls, int(info["near_axis_angled"]))
    if rec["kept"]:
        info["angled_rebuild"] = rec
        info["notes"].append(f"angled rebuild kept: {rec['reason']}")
        return walls, info
    axis_info["angled_rebuild"] = rec
    axis_info["notes"].append(f"angled rebuild refused, the axis-only walls stand: {rec['reason']}")
    axis_info["warnings"].append(f"{rec['near_axis_walls']} near-axis angled wall(s) not built, the page keeps its axis-only "
                                 f"walls: {rec['reason']}")
    return axis_walls, axis_info


def _walls_from_mask(mask: MaskLayer, outline_strokes_m: list[Stroke], file_rel: str, page_no: int,
                     units_to_m: Optional[float], near_axis: bool) -> tuple[list[WallItem], dict]:
    """``walls_from_mask`` with the near-axis angled walls on (``near_axis``) or off (the axis-only decomposition)."""
    info: dict = {"warnings": [], "notes": list(getattr(mask, "notes", []))}
    prims = list(getattr(mask, "prims", []) or [])
    index = getattr(mask, "prim_index", None)
    dropped = set(getattr(mask, "dropped_strokes", set()) or set())
    m = np.asarray(mask.mask).astype(bool).copy()
    if index is None:
        index = np.zeros(m.shape, np.int32)
    index = np.asarray(index)
    grid = _Grid(mask.origin[0], mask.origin[1], mask.px, m.shape[0], m.shape[1])
    # Face-pair walls are their own outline: their face lines are snap targets too (the core passes only the strokes
    # that are no primitive).
    segments = _outline_segments(outline_strokes_m) + [f for p in prims for f in p.faces if math.dist(*f) >= 0.02]
    face_notes = sorted({p.note for p in prims if p.kind in FACE_KINDS and p.note})
    if face_notes:
        info["face_pairs"] = face_notes[0]
        info["warnings"].append(face_notes[0])
    # round G1 (W1): the layers whose hatch was recognised as wall fill by its geometry, logged
    band_notes = sorted({p.note for p in prims if p.kind == "dxf_hatch" and p.note})
    if band_notes:
        info["band_hatches"] = band_notes
        info["warnings"].extend(band_notes)
    theta = _dominant_angle(segments, m, grid)
    info["dominant_deg"] = round(theta, 2)
    m_all = m.copy()                    # round G3 (W2): the whole material, for the decomposition per drawn direction
    # 20 Nov 2026 (rule R35, ``angled_wall``): a face-pair wall drawn at an angle off the plan's axes is one wall at its
    # angle; its pixels leave the mask, so the axis decomposition no longer cuts it into stubs along the axes
    members: dict = {}
    angled, angled_prims, kept_axis = angled_face_walls(prims, theta, file_rel, page_no, units_to_m, near_axis, members)
    info["notes"].extend(kept_axis)
    cover = np.zeros(m.shape, bool)          # R26-D: what the angled walls cover (their footprints), the anchor of the remnants
    if angled:
        # R26-D (15 Dec 2026): a wall rebuilt on its angle takes out of the mask what it covers (its footprint), not every
        # pixel of its primitives: the material of those beyond its ends (a corner's return, a stub) stays and is built
        for _k, w in angled:
            fp = _footprint(w, grid)
            cover |= fp
            for k in members.get(id(w), []):
                m &= ~((index == k) & fp)
        info["angled_walls"] = len(angled)
        info["notes"].append(f"{len(angled)} face-pair wall(s) drawn at an angle off the plan's axes kept at their "
                             f"angle (R35)")
    # 21 Nov 2026 (R35 in filled wall regions, ``angled_bands``): the strips between angled face pairs of a hatched or
    # filled wall body leave the mask (one pixel more, the strip's anti-aliased edge) and are walls at their angle
    bands = angled_band_walls(prims, theta, file_rel, page_no, units_to_m, near_axis)
    if bands:
        kernel = np.ones((3, 3), np.uint8)
        for corners, _w in bands:
            strip = np.zeros(m.shape, np.uint8)
            cv2.fillPoly(strip, [np.array([grid.to_px_f(q) for q in corners], np.float64).round().astype(np.int32)], 1)
            cover |= cv2.dilate(strip, kernel) > 0
            m &= cv2.dilate(strip, kernel) == 0
        angled = list(angled) + [(0, w) for _c, w in bands]
        info["angled_walls"] = len(angled)
        info["notes"].append(f"{len(bands)} strip(s) of filled wall regions drawn at an angle off the plan's axes kept "
                             f"at their angle (R35)")
    # Round G3 (W2, rule ``angled_frames``): the material along each drawn direction off the plan's frame decomposed in
    # its own frame; the R35 walls of that direction give way to its walls, its kept pixels leave the plan's mask
    f_walls, f_parts, f_dirs, f_notes = angled_frame_walls(m_all, index, grid, prims, segments, theta, file_rel,
                                                           page_no, units_to_m, strokes=outline_strokes_m)
    if f_walls:
        for _phi, kept in f_parts:
            m &= ~kept
        before = len(angled)
        angled = [(k, w) for k, w in angled
                  if not any(abs(_frame_dir(_angle_mod180(w.start, w.end), phi)) <= FRAME_TOL_DEG for phi in f_dirs)]
        angled = list(angled) + [(0, w) for w in f_walls]
        info["angled_walls"] = len(angled)
        info["angled_frames"] = [round(phi, 2) for phi in f_dirs]
        info["notes"].append(f"{len(f_walls)} wall(s) decomposed in the frame of their own faces at "
                             f"{', '.join(f'{phi:.1f}' for phi in f_dirs)} deg off the plan's frame "
                             f"({theta:.1f} deg), in place of {before - (len(angled) - len(f_walls))} R35 wall(s) of "
                             f"those directions (rule angled_frames, G3 W2)")
        info["notes"].extend(f_notes)
    if angled:
        # Round G3 (W2, rule ``angled_leaves``): a piece at an angle hinged at a door swing's centre and as long as its
        # radius is the door's leaf drawn open (on a wall layer), never a wall (R35 read such leaves as angled walls)
        from wenart.ingest import rule_guards as RG
        if RG.active("angled_leaves"):
            swings = door_swings(outline_strokes_m)
            leafs = [(k, w) for k, w in angled if swings and open_leaf(w.start, w.end, w.thickness, swings)]
            if leafs:
                angled = [(k, w) for k, w in angled if all(w is not lw for _k, lw in leafs)]
                info["angled_walls"] = len(angled)
                info["notes"].append(f"{len(leafs)} piece(s) at an angle hinged at a door swing and as long as its "
                                     f"radius are door leaves drawn open, not walls (rule angled_leaves, G3 W2)")
    rot_m, rot_index, rot_grid, to_page = (m, index, grid, None)
    if abs(theta) > 0.5:
        rot_m, rot_index, rot_grid, to_page = _rotate_frame(m, index, grid, -theta)
        segments = [(_rot(a, -theta), _rot(b, -theta)) for a, b in segments]

    rects = _decompose(rot_m, rot_index, rot_grid)
    claimed = np.zeros(rot_m.shape, bool)
    for r in rects:
        claimed |= _rect_region(r, rot_grid)
    for r in rects:
        _refine_faces(r, rot_m, claimed, rot_grid)
    all_rects = list(rects)
    cover_rot = None
    if cover.any():
        cover_rot = _rotate_frame(cover, index, grid, -theta)[0] if abs(theta) > 0.5 else cover
    rects, dropped_regions = _filter_components(rects, rot_m, rot_index, rot_grid, _primary_prims(prims),
                                                {k for k, p in enumerate(prims, start=1) if p.kind in FACE_KINDS},
                                                anchor=cover_rot)
    if f_walls and dropped_regions:
        # Round G3 (W2): a short piece of the plan's frame between walls of other directions (a facet of a bay, the
        # end of an axis wall at a wing) touches their material, not a kept wall of its own frame: it stays
        other = np.zeros(m_all.shape, bool)
        for _phi, kept in f_parts:
            other |= kept
        other_rot = _rotate_frame(other, index, grid, -theta)[0] if abs(theta) > 0.5 else other
        dropped_regions = _touching_other(all_rects, rects, dropped_regions, other_rot, rot_grid)
    cover_grown = None
    remnants = []                             # R26-D: (index of its note, its pixels in page metres) of the dropped remnants
    for note, region in dropped_regions:
        if cover_rot is not None and "without an elongated" in note:
            if cover_grown is None:
                k_ = max(1, int(math.ceil(TOUCH_FACE_M / rot_grid.px)))
                cover_grown = cv2.dilate(cover_rot.astype(np.uint8), np.ones((2 * k_ + 1, 2 * k_ + 1), np.uint8)) > 0
            ry, rx = np.nonzero(region)
            step = max(1, len(ry) // 400)
            pts = [(rot_grid.col_x(c + 0.5), rot_grid.row_y(r + 0.5)) for r, c in zip(ry[::step], rx[::step])]
            if abs(theta) > 0.5:
                pts = [_rot(q, theta) for q in pts]
            remnants.append((len(info["notes"]), note, pts, bool((region & cover_grown).any())))
        info["notes"].append(note)
        inside = set(np.unique(rot_index[region]).tolist()) - {0}
        rot_m[region] = False
        remaining = set(np.unique(rot_index[rot_m]).tolist())
        for k in inside:
            if k not in remaining and k - 1 < len(prims):
                dropped.update(prims[k - 1].stroke_ids)
    iou, missed = _union_iou(rects, rot_m, rot_grid)
    info["iou"] = round(iou, 4)
    info["missed_m2"] = round(missed, 4)
    if rects and iou < MIN_IOU:
        info["warnings"].append(f"wall rectangles reproduce the wall mask with IoU {iou:.3f} < {MIN_IOU} "
                                f"({missed:.2f} m² of wall material not modelled; angled or curved walls?)")
    _angled_warning(rects, rot_m, rot_grid, info)

    snapped = unsnapped = 0
    for r in rects:
        n = _snap(r, segments)
        snapped += n
        unsnapped += 4 - n
        _round_thickness(r)
    info["faces_snapped"] = snapped
    info["faces_unsnapped"] = unsnapped
    # Walls inferred from room outlines (``outlines``) snap to their region's own edges like face-pair walls.
    face_ids = {k for k, p in enumerate(prims, start=1) if p.kind in FACE_KINDS or p.kind == "inferred"}
    if face_ids:
        # real10 (1 Nov 2026): the plaster coat too: a face-pair wall end stopping up to ``COLUMN_GAP_M`` short of a
        # perpendicular wall face (masonry drawn to the plaster line) is moved onto it.
        moved = _close_face_joints([r for r in rects if r.prims & face_ids],
                                   max(JOINT_PX * rot_grid.px, COLUMN_GAP_M))
        if moved:
            kind = "inferred" if all(prims[k - 1].kind == "inferred" for k in face_ids) else "face-pair"
            info["notes"].append(f"{moved} {kind} wall ends moved onto the perpendicular wall face they stopped "
                                 f"short of by <= {max(JOINT_PX * rot_grid.px, COLUMN_GAP_M):.3f} m (mask pixels or the "
                                 f"plaster coat)")
    if not segments and rects:
        info["notes"].append("no outline strokes: wall faces from the eroded mask")

    walls = []
    for r in sorted(rects, key=lambda r: (r.axis, round(r.y0, 3), round(r.x0, 3))):
        walls.append(_wall_item(r, prims, theta, file_rel, page_no, units_to_m))
    if angled:
        # S2 (13 Dec 2026): the angled walls of one drawn line are one wall (collinear pieces joined)
        angled, n_joined = join_collinear_angled(angled, theta)
        if n_joined:
            info["notes"].append(f"{n_joined} collinear angled wall piece(s) joined into the wall of their drawn line "
                                 f"(S2)")
    walls += [w for _k, w in angled]
    info["near_axis_angled"] = sum(1 for _k, w in angled if _off_axes(_dir_deg(w), theta) < ANGLED_DEG)
    if angled:
        joined = join_angled_ends(walls, [w for _k, w in angled], theta,
                                  run_ok=_run_ok(m_all, grid, outline_strokes_m, rebuild_params()))
        if joined:
            info["notes"].append(f"{joined} wall end(s) run on to the angled wall they stopped short of by <= "
                                 f"{rebuild_params()['end_reach_m']:.2f} m (R35, R26-D: beyond {ANGLED_JOIN_M:.2f} m only "
                                 f"along drawn wall material)")
    if remnants and walls:
        # R26-D: a remnant dropped for having no elongated part is classified on the walls as they stand after the run-ons:
        # inside them (the corner square a run-on covers) it is covered, not lost; touching an angled wall and under the
        # minimum length it is not built (the run-on metres measured, when there are any); anything else stays a dropped note
        prm = rebuild_params()
        union = unary_union([LineString([w.start, w.end]).buffer(float(w.thickness) / 2.0 + prm["face_close_m"], cap_style=2,
                                                                  join_style=2) for w in walls if math.dist(w.start, w.end) > 1e-9])
        ran = [float(r.get("metres", 0.0)) for _k, w in angled if isinstance(w.evidence, dict)
               for r in w.evidence.get("run_on") or []]
        for at, note, pts, touches in remnants:
            inside = sum(1 for q in pts if union.contains(Point(q)))
            if pts and inside / len(pts) >= prm["remnant_covered_share"]:
                info["notes"][at] = note.replace("without an elongated main-style part dropped",
                                                 "lies inside the walls built (covered, not a wall of its own)")
            elif touches:
                info["notes"][at] = note.replace("without an elongated main-style part dropped",
                                                 f"at an angled wall's end, under {prm['remnant_min_m']:g} m, not built"
                                                 + (f" (the angled walls ran on {max(ran):.2f} m at most)" if ran else ""))
    info["thickness_classes"] = thickness_classes(walls)
    info["primitives"] = [p.describe() for p in prims]
    info["dropped_strokes"] = sorted(dropped)
    return walls, info


def _rebuild_yaml(path: str, mtime: int, _cache: dict = {}) -> dict:
    """The numeric keys of defaults.yaml's ``angled_rebuild:`` block (read once per file version); no PyYAML or no file: ``{}`` (the
    BUILTIN stays). A key that is no threshold or no number is a warning (logger ``wenart.ingest.walls``) and keeps its BUILTIN."""
    import logging

    key = (path, mtime)
    if key in _cache:
        return _cache[key]
    _cache.clear()
    block: dict = {}
    _cache[key] = block
    log = logging.getLogger("wenart.ingest.walls")
    try:
        import yaml

        with open(path, encoding="utf-8") as fh:
            raw = (yaml.safe_load(fh) or {}).get("angled_rebuild")
    except (ImportError, OSError):
        return block
    except Exception as exc:                                   # yaml.YAMLError: the file is broken
        log.warning("angled_rebuild thresholds: %s cannot be read (%s): the BUILTIN values are used", path, type(exc).__name__)
        return block
    if raw is not None and not isinstance(raw, dict):
        log.warning("angled_rebuild thresholds: angled_rebuild is %r, not a mapping: the BUILTIN values are used", raw)
        return block
    for k, v in (raw or {}).items():
        if k in REBUILD_BUILTIN and isinstance(v, (int, float)) and not isinstance(v, bool):
            block[k] = float(v)
        else:
            log.warning("angled_rebuild thresholds: %s=%r is no number or no threshold of the angled rebuild: the BUILTIN value "
                        "is used", k, v)
    return block


def rebuild_params() -> dict:
    """R26-D: the thresholds of the angled rebuild's guard: ``REBUILD_BUILTIN`` over defaults.yaml's ``angled_rebuild:`` block
    (read again when the file changes; Blender has no PyYAML and keeps the BUILTIN)."""
    out = dict(REBUILD_BUILTIN)
    try:
        from wenart.brief import DEFAULTS_PATH

        out.update(_rebuild_yaml(str(DEFAULTS_PATH), DEFAULTS_PATH.stat().st_mtime_ns))
    except (ImportError, OSError):
        pass
    return out


def _footprint(w: WallItem, grid: _Grid) -> np.ndarray:
    """R26-D: the pixels of an angled wall's own footprint (page grid): its centre line run on by ``cover_dilate_m`` at
    both ends and as wide as the wall plus ``cover_dilate_m`` on each side, never more than its thickness (pure)."""
    ax, ay = w.start
    bx, by = w.end
    length = math.dist((ax, ay), (bx, by))
    out = np.zeros((grid.rows, grid.cols), np.uint8)
    if length <= 1e-9:
        return out > 0
    grow = min(rebuild_params()["cover_dilate_m"], float(w.thickness))
    ux, uy = (bx - ax) / length, (by - ay) / length
    nx, ny = -uy * (w.thickness / 2.0 + grow), ux * (w.thickness / 2.0 + grow)
    a = (ax - ux * grow, ay - uy * grow)
    b = (bx + ux * grow, by + uy * grow)
    corners = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
    cv2.fillPoly(out, [np.array([grid.to_px_f(q) for q in corners], np.float64).round().astype(np.int32)], 1)
    return out > 0


def wall_length(walls: list[WallItem]) -> float:
    """R26-D: the total length of the walls' centre lines (page metres; pure)."""
    return float(sum(math.dist(w.start, w.end) for w in walls))


def closed_faces(walls: list[WallItem]) -> int:
    """R26-D: the number of closed faces (rooms) the walls enclose: the holes of the union of the walls, each grown by
    ``face_close_m`` (a near-axis corner's wedge is no gap) and as long as it is wide plus that, of at least ``face_min_m2``
    (``rebuild_params``; pure)."""
    prm = rebuild_params()
    polys = []
    for w in walls:
        if math.dist(w.start, w.end) <= 1e-9:
            continue
        polys.append(LineString([w.start, w.end]).buffer(float(w.thickness) / 2.0 + prm["face_close_m"], cap_style=2,
                                                          join_style=2))
    if not polys:
        return 0
    u = unary_union(polys)
    n = 0
    for g in getattr(u, "geoms", [u]):
        n += sum(1 for ring in g.interiors if Polygon(ring).area >= prm["face_min_m2"])
    return n


def uncovered_length(angled_walls: list[WallItem], axis_walls: list[WallItem]) -> float:
    """R26-D: the length (page metres) of the axis-only walls' centre lines that lies under no rebuilt wall (each rebuilt wall's
    band: its thickness plus ``cover_dilate_m`` either side, square ends); run-ons and merges add length to the rebuilt walls
    and never hide a loss here (pure)."""
    prm = rebuild_params()
    bands = [LineString([w.start, w.end]).buffer(float(w.thickness) / 2.0 + prm["cover_dilate_m"], cap_style=3, join_style=2)
             for w in angled_walls if math.dist(w.start, w.end) > 1e-9]
    if not bands:
        return wall_length(axis_walls)
    union = unary_union(bands)
    return float(sum(LineString([w.start, w.end]).difference(union).length for w in axis_walls
                     if math.dist(w.start, w.end) > 1e-9))


def rebuild_check(angled_walls: list[WallItem], axis_walls: list[WallItem], near_axis_walls: int) -> dict:
    """R26-D (15 Dec 2026, a reading decision of code): did rebuilding the near-axis walls on their drawn angle keep the page's
    drawn wall material? ``loss_share`` is the share of the axis-only walls' drawn length that lies under no rebuilt wall
    (``uncovered_length``; not the net totals, which run-ons and merges raise). ``kept`` is False when that share is over
    ``angled_rebuild_max_loss_share``, or when the closed faces of the bare walls fall (counted before the door gaps are cut:
    on a plan whose rooms have doors both counts are 0 and only the length decides). The record (a ``wall_decisions`` row of
    the level, contract ``check_wall_decision_row``) carries the measured numbers (the net lengths too) and the reason (pure)."""
    share = rebuild_params()["angled_rebuild_max_loss_share"]
    la, lx = wall_length(angled_walls), wall_length(axis_walls)
    fa, fx = closed_faces(angled_walls), closed_faces(axis_walls)
    lost_m = uncovered_length(angled_walls, axis_walls)
    loss = lost_m / lx if lx > 1e-9 else 0.0
    reasons = []
    if loss > share:
        reasons.append(f"{lost_m:.2f} m of the {lx:.2f} m the axis-only walls draw lie under no rebuilt wall ({100 * loss:.1f} % "
                       f"lost, more than {100 * share:g} %; the rebuilt walls are {la:.2f} m)")
    if fa < fx:
        reasons.append(f"the closed faces fall from {fx} to {fa}")
    kept = not reasons
    return {"kind": "angled_rebuild", "rule": "angled_rebuild_check", "decided_by": "code",
            "answer": "kept" if kept else "axis_only", "kept": kept, "near_axis_walls": int(near_axis_walls),
            "length_angled_m": round(la, 3), "length_axis_m": round(lx, 3), "uncovered_m": round(lost_m, 3),
            "loss_share": round(max(loss, 0.0), 4), "max_loss_share": share, "faces_angled": fa, "faces_axis": fx,
            "reason": ("; ".join(reasons) if reasons else
                       f"the rebuilt walls ({la:.2f} m) cover the axis-only walls' drawn length ({lx:.2f} m) but "
                       f"{lost_m:.2f} m ({100 * max(loss, 0.0):.1f} %), closed faces {fa} against {fx}")}


ANGLED_FILL_MIN = 0.9          # R35: a face-pair piece fills at least this share of its smallest rectangle (a clean band)


def angled_enough(off_deg: float, length: float, thickness: float, near_axis: bool = True) -> bool:
    """S2 (13 Dec 2026): the one test of every wall kind, whether a wall ``off_deg`` degrees off the plan's axes, ``length``
    long and ``thickness`` thick is built at its drawn angle: always above ``ANGLED_DEG``; never below ``ANGLED_MIN_OFF_DEG``;
    between the two when an axis rectangle over its length would drift past ``ANGLED_DRIFT_SHARE`` of its thickness
    (``length * sin(off)``). R26-D: ``near_axis=False`` (the page's axis-only decomposition, ``walls_from_mask``) never builds a
    wall within ``ANGLED_DEG`` of the axes at its angle. Pure."""
    if off_deg > ANGLED_DEG:
        return True
    if off_deg < ANGLED_MIN_OFF_DEG or not near_axis:
        return False
    return length * math.sin(math.radians(off_deg)) > thickness * ANGLED_DRIFT_SHARE


def band_geometry(polygon) -> Optional[dict]:
    """``{"start", "end", "thickness", "angle_deg", "length", "corners"}`` of a clean wall band (``ANGLED_FILL_MIN`` of its
    smallest rectangle) whose short side is a wall's thickness (``PAIR_WIDTH_M``) and whose long side is at least twice it;
    the centre line joins the short sides' midpoints; else None (pure, page metres)."""
    try:
        poly = Polygon(polygon)
        if not poly.is_valid:
            poly = poly.buffer(0)
        rect = poly.minimum_rotated_rectangle
        c = list(rect.exterior.coords)[:4]
    except Exception:  # noqa: BLE001 - a degenerate ring is no wall band
        return None
    if len(c) < 4 or rect.area <= 0 or poly.area / rect.area < ANGLED_FILL_MIN:
        return None
    e0, e1 = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if e0 >= e1:
        length, t, a, b = e0, e1, (c[1], c[2]), (c[3], c[0])
        direction = (c[1][0] - c[0][0], c[1][1] - c[0][1])
    else:
        length, t, a, b = e1, e0, (c[0], c[1]), (c[2], c[3])
        direction = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    if not (PAIR_WIDTH_M[0] <= t <= PAIR_WIDTH_M[1]) or length < 2.0 * t:
        return None
    ang = math.degrees(math.atan2(direction[1], direction[0])) % 180.0
    start = ((a[0][0] + a[1][0]) / 2.0, (a[0][1] + a[1][1]) / 2.0)
    end = ((b[0][0] + b[1][0]) / 2.0, (b[0][1] + b[1][1]) / 2.0)
    return {"start": start, "end": end, "thickness": t, "angle_deg": ang, "length": length, "corners": c}


def _dir_deg(w: WallItem) -> float:
    return math.degrees(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0])) % 180.0


def _off_axes(ang: float, theta: float) -> float:
    d = (ang - float(theta)) % 90.0
    return min(d, 90.0 - d)


def angled_piece(polygon, theta: float, span: Optional[float] = None, near_axis: bool = True) -> Optional[dict]:
    """R35 (20 Nov 2026): ``{"start", "end", "thickness", "angle_deg", "off_deg"}`` of a wall band drawn at an angle off the
    plan's axes (``theta`` and ``theta`` + 90 degrees), or None (pure, page metres): a clean band (``band_geometry``)
    that ``angled_enough`` says is angled over ``span`` (S2: the length of the drawn line it lies on; default its own
    length)."""
    g = band_geometry(polygon)
    if g is None:
        return None
    off = _off_axes(g["angle_deg"], theta)
    if not angled_enough(off, span if span else g["length"], g["thickness"], near_axis):
        return None
    g["off_deg"] = off
    return g


def _along_gap(a: tuple, b: tuple) -> Optional[float]:
    """The gap along their line between two centre-line segments ``(start, end, thickness)`` that lie on one drawn line (angles
    within ``ANGLED_JOIN_ANGLE_DEG``, thicknesses within ``THICKNESS_CLASS_M``, ends within ``ANGLED_JOIN_OFF_M`` of the
    other's line), negative when they overlap; None when they are not collinear (pure)."""
    ax, ay = a[1][0] - a[0][0], a[1][1] - a[0][1]
    bx, by = b[1][0] - b[0][0], b[1][1] - b[0][1]
    la, lb = math.hypot(ax, ay), math.hypot(bx, by)
    if la <= 1e-9 or lb <= 1e-9 or abs(float(a[2]) - float(b[2])) > THICKNESS_CLASS_M:
        return None
    dang = abs(math.degrees(math.atan2(ax * by - ay * bx, ax * bx + ay * by)))
    if min(dang, 180.0 - dang) > ANGLED_JOIN_ANGLE_DEG:
        return None
    ux, uy = ax / la, ay / la
    if any(abs((q[0] - a[0][0]) * uy - (q[1] - a[0][1]) * ux) > ANGLED_JOIN_OFF_M for q in (b[0], b[1])):
        return None
    sa = sorted((q[0] - a[0][0]) * ux + (q[1] - a[0][1]) * uy for q in (a[0], a[1]))
    sb = sorted((q[0] - a[0][0]) * ux + (q[1] - a[0][1]) * uy for q in (b[0], b[1]))
    return max(sa[0], sb[0]) - min(sa[1], sb[1])


def _lines_of(segs: list, gap_max: Optional[float] = None, closed_by=None) -> list[list[int]]:
    """Groups of the indices of the centre-line segments ``(start, end, thickness)`` that lie on one drawn line and
    overlap or stop at most ``gap_max`` apart (``_along_gap``; default ``ANGLED_JOIN_GAP_M``), transitively. With
    ``closed_by(point) -> bool`` a gap wider than ``ANGLED_JOIN_TOUCH_M`` counts only where wall material crosses it (the
    point is the middle of the gap on the line): a window or a door in the line is never closed (pure)."""
    gap_max = ANGLED_JOIN_GAP_M if gap_max is None else gap_max
    parent = list(range(len(segs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            gap = _along_gap(segs[i], segs[j])
            if gap is None or gap > gap_max:
                continue
            if closed_by is not None and gap > ANGLED_JOIN_TOUCH_M and not closed_by(_gap_middle(segs[i], segs[j])):
                continue
            parent[find(j)] = find(i)
    groups: dict = {}
    for i in range(len(segs)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def _gap_middle(a: tuple, b: tuple) -> tuple[float, float]:
    """The middle of the gap between two collinear centre-line segments, on the first one's line (pure)."""
    ax, ay = a[1][0] - a[0][0], a[1][1] - a[0][1]
    la = math.hypot(ax, ay)
    ux, uy = ax / la, ay / la

    def along(q):
        return (q[0] - a[0][0]) * ux + (q[1] - a[0][1]) * uy
    sa, sb = sorted(along(q) for q in a[:2]), sorted(along(q) for q in b[:2])
    m = (min(sa[1], sb[1]) + max(sa[0], sb[0])) / 2.0
    return (a[0][0] + ux * m, a[0][1] + uy * m)


def _extremes(segs: list) -> tuple:
    """The two farthest ends of collinear centre-line segments, ordered along the first one's direction (pure)."""
    a = segs[0]
    ax, ay = a[1][0] - a[0][0], a[1][1] - a[0][1]
    la = math.hypot(ax, ay)
    ux, uy = ax / la, ay / la
    pts = [q for sg in segs for q in (sg[0], sg[1])]
    return (min(pts, key=lambda q: (q[0] - a[0][0]) * ux + (q[1] - a[0][1]) * uy),
            max(pts, key=lambda q: (q[0] - a[0][0]) * ux + (q[1] - a[0][1]) * uy))


def join_collinear_angled(items: list, theta: Optional[float] = None) -> tuple[list, int]:
    """S2 (13 Dec 2026): the near-axis angled walls (``[(primitive number, WallItem)]``, less than ``ANGLED_DEG`` off the
    plan's axes ``theta``: the walls this round adds; steeper walls pass untouched) of one drawn line that touch or stop at
    most ``ANGLED_JOIN_TOUCH_M`` apart (``_along_gap``: collinear, same thickness) are one wall from the farthest end to the
    farthest end (the drawn ends kept, the evidence and the entities of all, the first's primitive number, the
    length-weighted thickness). A gap wider than that stays a gap (a window, a door). ``(items, joins)``; pure. Off with the
    rule ``angled_wall``."""
    from wenart.ingest import rule_guards as RG

    if not RG.active("angled_wall"):
        return list(items), 0
    near = [i for i, (_k, w) in enumerate(items) if theta is None or _off_axes(_dir_deg(w), theta) < ANGLED_DEG]
    rest = [items[i] for i in range(len(items)) if i not in set(near)]
    sub = [items[i] for i in near]
    segs = [(w.start, w.end, w.thickness) for _k, w in sub]
    out, joins = [], 0
    for grp in _lines_of(segs, ANGLED_JOIN_TOUCH_M):
        grp = sorted(grp)
        if len(grp) == 1:
            out.append(sub[grp[0]])
            continue
        members = [sub[g] for g in grp]
        first = members[0][1]
        a, b = _extremes([segs[g] for g in grp])
        lens = [math.dist(w.start, w.end) for _k, w in members]
        t = round(round(sum(float(w.thickness) * ln for (_k, w), ln in zip(members, lens)) / sum(lens)
                        / THICKNESS_ROUND_M) * THICKNESS_ROUND_M, 4)
        entities: list[str] = []
        for _k, w in members:
            for part in str(w.entity).split(","):
                if part and part not in entities:
                    entities.append(part)
        boxes = [w.box for _k, w in members if w.box]
        box = [min(v[0] for v in boxes), min(v[1] for v in boxes), max(v[2] for v in boxes),
               max(v[3] for v in boxes)] if boxes else []
        ev = dict(first.evidence or {})
        ev["note"] = ((ev.get("note") + "; ") if ev.get("note") else "") + (
            f"S2: joined with {len(members) - 1} collinear angled piece(s) of its drawn line (one line, one wall)")
        out.append((members[0][0], WallItem(start=(round(a[0], 4), round(a[1], 4)), end=(round(b[0], 4), round(b[1], 4)),
                                            thickness=t, box=box, entity=",".join(entities), evidence=ev)))
        joins += len(members) - 1
    return out + rest, joins


def angled_face_walls(prims: list[WallPrim], theta: float, file_rel: str, page_no: int,
                      units_to_m: Optional[float], near_axis: bool = True,
                      members_out: Optional[dict] = None) -> tuple[list[tuple[int, WallItem]], list[int], list[str]]:
    """R35 (20 Nov 2026, ``rule_guards`` ``angled_wall``; real20's street facade 16 degrees off the plan's axes was cut
    into axis stubs and its rooms stayed open): ``(walls, prim numbers, notes)``. ``walls``: ``[(primitive number,
    WallItem)]`` of the drawn lines off the plan's axes, each one wall at its own angle with the face-pair evidence; the
    prim numbers: every face-pair primitive they replace (they leave the mask); ``notes``: the drawn lines
    ``ANGLED_MIN_OFF_DEG`` or more off the axes that an axis rectangle holds (kept on the axis, with the drift).
    S2 (13 Dec 2026): the face-pair pieces of one drawn line (``_lines_of``: collinear, at most ``ANGLED_JOIN_GAP_M``
    apart: a face pair is cut where a wall crosses it) are one wall first, and ``angled_enough`` decides on its whole length,
    the one test of every wall kind. Off when the rule is switched off (``WENART_RULES_OFF``).
    R26-D (15 Dec 2026): ``near_axis=False`` builds no wall within ``ANGLED_DEG`` of the axes (the page's axis-only decomposition);
    ``members_out`` (a dict) gets ``id(WallItem) -> [the primitive numbers of its pieces]``, so the caller removes from the mask
    only what each wall covers."""
    from wenart.ingest import rule_guards as RG

    if not RG.active("angled_wall"):
        return [], [], []
    cands = []
    for k, p in enumerate(prims, start=1):
        if p.kind != "face_pair" or len(p.polygons) != 1:
            continue
        g = band_geometry(p.polygons[0])
        if g is None or _off_axes(g["angle_deg"], theta) < ANGLED_MIN_OFF_DEG:
            continue
        cands.append((k, p, g))
    out, used, notes = [], [], []
    segs = [(g["start"], g["end"], g["thickness"]) for _k, _p, g in cands]
    material = [(pr, Polygon(pr.polygons[0]).buffer(0.01)) for pr in prims
                if pr.polygons and len(pr.polygons[0]) >= 3 and pr.kind in FACE_KINDS]
    for line in _lines_of(segs, ANGLED_LINE_GAP_M):
        line = sorted(line)
        a, b = _extremes([segs[i] for i in line])
        length = math.dist(a, b)
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
        off = _off_axes(ang, theta)
        t = round(round(sum(cands[i][2]["thickness"] * cands[i][2]["length"] for i in line)
                        / sum(cands[i][2]["length"] for i in line) / THICKNESS_ROUND_M) * THICKNESS_ROUND_M, 4)
        drift = length * math.sin(math.radians(off))
        if not angled_enough(off, length, t, near_axis):
            notes.append(f"a drawn line {length:.2f} m long {off:.2f} deg off the plan's axes drifts {drift:.2f} m, no more "
                         f"than {ANGLED_DRIFT_SHARE:g} of its {t:.2f} m thickness: kept on the axis (S2)")
            continue
        # the line is angled: every piece of it is built at the line's angle; pieces joined by wall material across a
        # gap of at most ANGLED_JOIN_GAP_M (a crossing wall) are one wall, a window or a door stays a gap
        members_of = {i: cands[i] for i in line}
        own = {id(cands[i][1]) for i in line}

        def crossed(pt, _own=own):
            q = Point(pt)
            return any(poly.contains(q) for pr, poly in material if id(pr) not in _own)
        for grp in _lines_of([segs[i] for i in line], ANGLED_JOIN_GAP_M, crossed):
            members = [members_of[line[g]] for g in sorted(grp)]
            pa, pb = _extremes([segs[line[g]] for g in sorted(grp)])
            plen = math.dist(pa, pb)
            main = max(members, key=lambda r: r[2]["length"])
            xs = [q[0] for m in members for q in m[2]["corners"]]
            ys = [q[1] for m in members for q in m[2]["corners"]]
            box = [min(xs), min(ys), max(xs), max(ys)]
            if units_to_m:
                box = [v / units_to_m for v in box]
            entity = ",".join(sorted({sid for m in members for sid in m[1].stroke_ids}))
            pr = main[1]
            pt = round(round(sum(m[2]["thickness"] * m[2]["length"] for m in members)
                             / sum(m[2]["length"] for m in members) / THICKNESS_ROUND_M) * THICKNESS_ROUND_M, 4)
            ev = B.evidence(file_rel, pr.method, round(float(pr.confidence), 3), page=page_no, entity=entity,
                            layer=pr.layer, rule="face_pairs")
            ev["note"] = ((pr.note + "; ") if pr.note else "") + (
                f"R35: drawn at {ang:.1f} deg, {off:.2f} deg off the plan's axes"
                + (f", {len(members)} collinear face pairs joined (S2)" if len(members) > 1 else "")
                + f": one wall at its angle; its drawn line is {length:.2f} m long and an axis rectangle would drift "
                  f"{drift:.2f} m over it (S2)")
            ev["angled"] = {"off_deg": round(off, 3), "length_m": round(length, 3), "drift_m": round(drift, 3),
                            "rule": "angled_wall"}
            wall = WallItem(start=(round(pa[0], 4), round(pa[1], 4)), end=(round(pb[0], 4), round(pb[1], 4)),
                            thickness=pt, box=[round(v, 3) for v in box], entity=entity, evidence=ev)
            out.append((main[0], wall))
            used += [m[0] for m in members]
            if members_out is not None:
                members_out[id(wall)] = [m[0] for m in members]
    return out, sorted(used), notes


BAND_KINDS = ("dxf_hatch", "hatch", "fill", "outline")   # R35: wall material drawn as one filled region
BAND_EDGE_MIN_M = 0.2          # R35: an angled face of a filled region this long or longer ...
BAND_PARALLEL_DEG = 1.0        # ... pairs with the nearest face parallel to it within this angle ...
BAND_MIN_LEN = 2.0             # ... over a shared span of at least this many thicknesses
BAND_MIN_OFF_DEG = ANGLED_MIN_OFF_DEG   # R35 bands: a face less than ``ANGLED_MIN_OFF_DEG`` off the axes is no angled face;
                               # from S2 the strip's test is ``angled_enough``, the same as a face pair's


def angled_bands(prims: list[WallPrim], theta: float, near_axis: bool = True) -> list[tuple[int, dict]]:
    """R35 (21 Nov 2026, dataset bench: 694 angled walls built as axis steps, 282 missed): the angled walls inside wall
    material drawn as filled regions (a hatch or a fill of the whole wall body, ``BAND_KINDS``), where the face-pair
    reading (``angled_face_walls``) never sees a single band. Every face of a region's rings (exterior and holes) off the
    plan's axes by more than ``ANGLED_DEG`` (or by more than ``BAND_MIN_OFF_DEG`` where an axis rectangle over the
    strip's span would drift past half its thickness) pairs with the nearest parallel face (``BAND_PARALLEL_DEG``) at a wall's
    thickness (``PAIR_WIDTH_M``) when the strip between them over their shared span is wall material (its middle inside
    the region) and the span is ``BAND_MIN_LEN`` thicknesses or more: the strip is one wall at its angle, its centre line
    the strip's middle line, its thickness the faces' distance. ``[(primitive number, piece)]`` with the piece as
    ``angled_piece`` gives it (``corners``: the strip); each face is used once, nearest pairs first. Pure, page metres."""

    out = []
    for k, p in enumerate(prims, start=1):
        if p.kind not in BAND_KINDS or not p.polygons:
            continue
        try:
            region = None
            for ring in p.polygons:
                g = Polygon(ring)
                g = g if g.is_valid else g.buffer(0)
                region = g if region is None else region.symmetric_difference(g)   # even-odd, as drawn
        except Exception:  # noqa: BLE001 - a degenerate ring is no wall band
            continue
        if region is None or region.is_empty:
            continue
        edges = []
        for ring in p.polygons:
            n = len(ring)
            for i in range(n):
                a, b = ring[i], ring[(i + 1) % n]
                length = math.dist(a, b)
                if length < BAND_EDGE_MIN_M:
                    continue
                ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0
                d = (ang - float(theta)) % 90.0
                if min(d, 90.0 - d) > BAND_MIN_OFF_DEG:
                    edges.append((a, b, ang, length, min(d, 90.0 - d)))
        pairs = []
        for i, (a, b, ang, la, off_i) in enumerate(edges):
            ux, uy = (b[0] - a[0]) / la, (b[1] - a[1]) / la
            for j in range(i + 1, len(edges)):
                c, d_, ang2, lc, _off = edges[j]
                dang = abs(ang - ang2) % 180.0
                if min(dang, 180.0 - dang) > BAND_PARALLEL_DEG:
                    continue
                dist = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
                dist2 = abs((d_[0] - a[0]) * uy - (d_[1] - a[1]) * ux)
                t = (dist + dist2) / 2.0
                if not (PAIR_WIDTH_M[0] <= t <= PAIR_WIDTH_M[1]):
                    continue
                s = sorted(((c[0] - a[0]) * ux + (c[1] - a[1]) * uy, (d_[0] - a[0]) * ux + (d_[1] - a[1]) * uy))
                lo, hi = max(0.0, s[0]), min(la, s[1])
                if hi - lo < BAND_MIN_LEN * t:
                    continue
                if not angled_enough(off_i, hi - lo, t, near_axis):
                    continue                        # nearly on the axes: an axis rectangle holds it within the drift share
                pairs.append((t, i, j, lo, hi))
        used: set = set()
        for t, i, j, lo, hi in sorted(pairs):
            if i in used or j in used:
                continue
            a, b, ang, la, _off = edges[i]
            c, d_ = edges[j][0], edges[j][1]
            ux, uy = (b[0] - a[0]) / la, (b[1] - a[1]) / la
            nx, ny = -uy, ux
            side = (c[0] - a[0]) * nx + (c[1] - a[1]) * ny
            off = (side / abs(side)) * t if abs(side) > 1e-12 else t
            p0 = (a[0] + ux * lo, a[1] + uy * lo)
            p1 = (a[0] + ux * hi, a[1] + uy * hi)
            corners = [p0, p1, (p1[0] + nx * off, p1[1] + ny * off), (p0[0] + nx * off, p0[1] + ny * off)]
            mid = ((p0[0] + p1[0]) / 2 + nx * off / 2, (p0[1] + p1[1]) / 2 + ny * off / 2)
            if not region.contains(Point(mid)):
                continue                            # the strip between the faces is a room, not wall material
            used |= {i, j}
            d = (ang - float(theta)) % 90.0
            start = (p0[0] + nx * off / 2, p0[1] + ny * off / 2)
            end = (p1[0] + nx * off / 2, p1[1] + ny * off / 2)
            out.append((k, {"start": start, "end": end, "thickness": t, "angle_deg": ang,
                            "off_deg": min(d, 90.0 - d), "corners": corners}))
    return out


def angled_band_walls(prims: list[WallPrim], theta: float, file_rel: str, page_no: int,
                      units_to_m: Optional[float], near_axis: bool = True) -> list[tuple[list, WallItem]]:
    """R35 for filled wall regions (``angled_bands``): ``[(strip corners, WallItem)]``, the evidence the region's own
    (its entity, method and confidence). Off when the rule is switched off (``WENART_RULES_OFF``)."""
    from wenart.ingest import rule_guards as RG

    if not RG.active("angled_wall"):
        return []
    out = []
    for k, piece in angled_bands(prims, theta, near_axis):
        p = prims[k - 1]
        xs, ys = [q[0] for q in piece["corners"]], [q[1] for q in piece["corners"]]
        box = [min(xs), min(ys), max(xs), max(ys)]
        if units_to_m:
            box = [v / units_to_m for v in box]
        ev = B.evidence(file_rel, p.method, round(float(p.confidence), 3), page=page_no, entity=p.entity, layer=p.layer)
        ev["note"] = (f"R35: a strip of the filled wall region between two faces drawn at {piece['angle_deg']:.1f} deg, "
                      f"{piece['off_deg']:.1f} deg off the plan's axes, {piece['thickness']:.3f} m apart: one wall at "
                      f"its angle")
        t = round(round(piece["thickness"] / THICKNESS_ROUND_M) * THICKNESS_ROUND_M, 4)
        start = (round(piece["start"][0], 4), round(piece["start"][1], 4))
        end = (round(piece["end"][0], 4), round(piece["end"][1], 4))
        ev["angled"] = {"off_deg": round(float(piece["off_deg"]), 3), "length_m": round(math.dist(start, end), 3),
                        "drift_m": round(math.dist(start, end) * math.sin(math.radians(piece["off_deg"])), 3),
                        "rule": "angled_wall"}
        out.append((piece["corners"], WallItem(start=start, end=end, thickness=t, box=[round(v, 3) for v in box],
                                               entity=p.entity, evidence=ev)))
    return out


# --- Round G3 (W2, rule ``angled_frames``): the wall material of each drawn direction decomposed in its own frame ---
#
# The bench census of G3 (W2, 886 angled-wall errors in 38 of 107 buildings on c618d6ef): R35 reads an angled wall only
# where two parallel faces share a long span (a clean band); the corner blocks, the junctions, the short piers between
# openings and the wall ends of a wing drawn at an angle went to the axis decomposition (stair steps) or were dropped as
# components without an elongated part, the wing's rooms did not close, and every wall of the wing went to the site.
# The rule: a drawn direction off the plan's frame is a frame of its own when the material's faces hold at least
# ``FRAME_MIN_M`` of it, ``FRAME_MIN_OFF_DEG`` off the plan's frame and off every other frame; every pixel of the
# material belongs to the one frame whose parallel faces bound it on both sides (``_pair_zone``), else to the frame of
# its nearest face, and to the plan's frame when that face runs in no frame's direction (``frame_assign``); the material
# of each frame is decomposed in that frame by the same decomposition, face refinement, component filter and face
# snapping as the plan's frame, and its rectangles are walls at that angle; the R35 walls of that direction give way to
# them. The material its walls do not cover goes back to the plan's frame (as before the rule), and a piece without an
# elongated part that touches the material of another direction stays, in every frame (``_touching_other``).

FRAME_MIN_M = 0.6              # a direction off the plan's frame with this much drawn face length is a frame of its own
FRAME_TOL_DEG = 1.0            # a face within this angle (mod 90) of a frame belongs to it
FRAME_EDGE_MIN_M = 0.05        # shorter face pieces say nothing about a direction
FRAME_MIN_OFF_DEG = 6.0        # a frame lies this far off the plan's frame and off every other frame: the gap reader takes
                               # the walls within its AXIS_TOL_DEG (3 deg) of a frame as that frame's pieces, so frames
                               # closer than twice that would take each other's walls (a 16.5 m axis wall joined at -3 deg)
FRAME_MARGIN_PX = 4            # the distance maps are computed on the material's box grown by this many pixels


def _frame_dir(ang: float, ref: float) -> float:
    """The signed difference of a direction (deg, any) from a frame ``ref`` modulo 90, in [-45, 45)."""
    return (ang - ref + 45.0) % 90.0 - 45.0


def frame_edges(segments, prims: list[WallPrim]) -> list[tuple]:
    """``[(a, b, angle mod 180, length)]``: the drawn faces of the wall material (the outline strokes and face-pair faces
    given as ``segments``, and the rings of the filled wall regions), page metres."""
    out = []
    rings = [ring for p in prims if p.kind in BAND_KINDS for ring in p.polygons]
    pieces = list(segments) + [(ring[i], ring[(i + 1) % len(ring)]) for ring in rings for i in range(len(ring))]
    for a, b in pieces:
        length = math.dist(a, b)
        if length < FRAME_EDGE_MIN_M:
            continue
        out.append((a, b, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0, length))
    return out


FRAME_JUNCTION_M = 0.10        # a junction pixel with a plan-frame face within this of its nearest face is the plan's
FRAME_PAIR_MAX_M = 0.80        # two parallel faces of one frame up to this far apart bound its material (thick walls too)
FRAME_PAIR_FILL = 0.8          # ... when the strip between them is wall material at this share of 3 x 3 samples
FRAME_FACE_SHARE = 0.6         # a drawn line is a face of the wall material along this share of it ...
FRAME_FACE_PX = 2.0            # ... the material on one side of it within this many pixels and not on the other


def material_faces(edges: list[tuple], m: np.ndarray, grid: _Grid) -> list[tuple]:
    """The drawn lines that are faces of the wall material ``m`` (wall on one side, none on the other, along
    ``FRAME_FACE_SHARE`` of the line): furniture, notation, roof or hatch lines elsewhere on the page say nothing about
    the walls' directions. Each kept line's length is weighed by its face share."""
    out = []
    rows, cols = m.shape
    for a, b, ang, length in edges:
        n = max(3, min(40, int(length / 0.05)))
        nx, ny = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
        d = FRAME_FACE_PX * grid.px
        hits = 0
        for i in range(n):
            t = (i + 0.5) / n
            p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            side = []
            for s in (1.0, -1.0):
                c, r = grid.to_px((p[0] + s * nx * d, p[1] + s * ny * d))
                side.append(0 <= r < rows and 0 <= c < cols and bool(m[r, c]))
            hits += side[0] != side[1]
        share = hits / n
        if share >= FRAME_FACE_SHARE:
            out.append((a, b, ang, length * share))
    return out


def angled_frame_dirs(edges: list[tuple], theta: float) -> list[float]:
    """The directions (deg, in (-45, 45]) at least ``FRAME_MIN_OFF_DEG`` off the plan's frame ``theta`` and off each
    other that the drawn faces hold at least ``FRAME_MIN_M`` of within ``FRAME_TOL_DEG``: each the length-weighted mean
    of its faces, the longest first (of two directions closer than ``FRAME_MIN_OFF_DEG``, the longer). Pure."""
    cand = [(e[2] % 90.0, e[3]) for e in edges if abs(_frame_dir(e[2], theta)) >= FRAME_MIN_OFF_DEG]
    out: list[float] = []
    while cand:
        hist = np.zeros(180, np.float64)
        for ang, w in cand:
            hist[int(ang * 2.0) % 180] += w
        wide = hist + np.roll(hist, 1) + np.roll(hist, -1)
        peak = (int(np.argmax(wide)) + 0.5) / 2.0
        near = [(_frame_dir(ang, peak), w) for ang, w in cand if abs(_frame_dir(ang, peak)) <= FRAME_TOL_DEG]
        total = sum(w for _d, w in near)
        if total < FRAME_MIN_M:
            break
        mean = peak + sum(d * w for d, w in near) / total
        mean = (mean + 45.0) % 90.0 - 45.0
        if mean <= -45.0:
            mean += 90.0
        if abs(_frame_dir(mean, theta)) < FRAME_MIN_OFF_DEG or \
                any(abs(_frame_dir(mean, f)) < FRAME_MIN_OFF_DEG for f in out):
            cand = [(ang, w) for ang, w in cand if abs(_frame_dir(ang, mean)) > FRAME_TOL_DEG]
            continue
        out.append(round(mean, 3))
        cand = [(ang, w) for ang, w in cand if abs(_frame_dir(ang, mean)) >= FRAME_MIN_OFF_DEG]
    return out


def _pair_zone(edges: list[tuple], f: float, m: np.ndarray, grid: _Grid, r0: int, c0: int,
               shape: tuple) -> np.ndarray:
    """The pixels (of the box at ``r0``, ``c0`` of ``shape``) lying between two parallel faces of the frame ``f`` (either
    of its two directions) a wall's thickness apart (``PAIR_WIDTH_M`` up to ``FRAME_PAIR_MAX_M``) over their common span, the
    strip wall material across and along (``FRAME_PAIR_FILL``): the material that frame's faces bound on both sides."""
    zone = np.zeros(shape, np.uint8)
    rows, cols = m.shape
    for o in (f, f + 90.0):
        ux, uy = math.cos(math.radians(o)), math.sin(math.radians(o))
        nx, ny = -uy, ux
        faces = []
        for a, b, ang, _length in edges:
            d = abs(ang - o % 180.0) % 180.0
            if min(d, 180.0 - d) > FRAME_TOL_DEG:
                continue
            off = ((a[0] + b[0]) / 2.0) * nx + ((a[1] + b[1]) / 2.0) * ny
            s = sorted((a[0] * ux + a[1] * uy, b[0] * ux + b[1] * uy))
            faces.append((off, s[0], s[1]))
        faces.sort()
        for i, (oi, si0, si1) in enumerate(faces):
            for j in range(i + 1, len(faces)):
                oj, sj0, sj1 = faces[j]
                if oj - oi > FRAME_PAIR_MAX_M + 0.005:
                    break
                if oj - oi < PAIR_WIDTH_M[0] - 0.005:
                    continue
                lo, hi = max(si0, sj0), min(si1, sj1)
                if hi - lo < 0.02:
                    continue
                inside = 0
                for fs in (0.25, 0.5, 0.75):                # the strip is wall material across and along (not a room
                    for fo in (0.25, 0.5, 0.75):            # whose middle a wall crosses)
                        q_s, q_o = lo + (hi - lo) * fs, oi + (oj - oi) * fo
                        c, r = grid.to_px((ux * q_s + nx * q_o, uy * q_s + ny * q_o))
                        inside += bool(0 <= r < rows and 0 <= c < cols and m[r, c])
                if inside < FRAME_PAIR_FILL * 9:
                    continue
                pts = []
                for s_, o_ in ((lo, oi), (hi, oi), (hi, oj), (lo, oj)):
                    p = grid.to_px_f((ux * s_ + nx * o_, uy * s_ + ny * o_))
                    pts.append((p[0] - c0, p[1] - r0))
                cv2.fillPoly(zone, [np.array(pts, np.float64).round().astype(np.int32)], 1)
    return zone > 0


def frame_assign(m: np.ndarray, grid: _Grid, edges: list[tuple], frames: list[float]) -> np.ndarray:
    """Per pixel of the mask the index into ``frames`` of the direction that holds it: the one frame whose faces bound
    it on both sides (``_pair_zone``: a thick wall's end beside a wall of another direction stays its own), else, at a
    junction held by several or by none, the direction whose drawn faces lie nearest (-1 off the mask and where no face
    of any frame is drawn). Faces belong to the frame within ``FRAME_TOL_DEG`` (mod 90)."""
    out = np.full(m.shape, -1, np.int16)
    if not m.any() or not frames:
        return out
    rows_any, cols_any = np.nonzero(m)
    r0 = max(0, int(rows_any.min()) - FRAME_MARGIN_PX)
    r1 = min(m.shape[0], int(rows_any.max()) + FRAME_MARGIN_PX + 1)
    c0 = max(0, int(cols_any.min()) - FRAME_MARGIN_PX)
    c1 = min(m.shape[1], int(cols_any.max()) + FRAME_MARGIN_PX + 1)
    sub = m[r0:r1, c0:c1]
    best = np.full(sub.shape, np.inf, np.float32)
    best_k = np.full(sub.shape, -1, np.int16)
    d_main = None
    held = np.zeros(sub.shape, np.int16)          # how many frames bound the pixel on both sides
    held_k = np.full(sub.shape, -1, np.int16)
    for k, f in enumerate(frames):
        z = _pair_zone(edges, f, m, grid, r0, c0, sub.shape) & sub
        held += z
        held_k[z] = k
    for k, f in enumerate(frames):
        img = np.full(sub.shape, 255, np.uint8)
        drawn = False
        for a, b, ang, _length in edges:
            if abs(_frame_dir(ang, f)) > FRAME_TOL_DEG:
                continue
            pa, pb = grid.to_px_f(a), grid.to_px_f(b)
            cv2.line(img, (int(round(pa[0])) - c0, int(round(pa[1])) - r0), (int(round(pb[0])) - c0,
                                                                              int(round(pb[1])) - r0), 0, 1)
            drawn = True
        if not drawn:
            continue
        d = cv2.distanceTransform(img, cv2.DIST_L2, 3)
        if k == 0:
            d_main = d
        better = d < best
        best[better] = d[better]
        best_k[better] = k
    # material whose nearest face runs in no frame's direction (a wall a few degrees off the plan's frame, a curve's
    # facet below the frame length) stays with the plan's frame (index 0), as before the rule: a frame never takes the
    # material of a direction it does not hold
    img = np.full(sub.shape, 255, np.uint8)
    drawn = False
    for a, b, ang, _length in edges:
        if any(abs(_frame_dir(ang, f)) <= FRAME_TOL_DEG for f in frames):
            continue
        pa, pb = grid.to_px_f(a), grid.to_px_f(b)
        cv2.line(img, (int(round(pa[0])) - c0, int(round(pa[1])) - r0), (int(round(pb[0])) - c0,
                                                                          int(round(pb[1])) - r0), 0, 1)
        drawn = True
    if drawn:
        d = cv2.distanceTransform(img, cv2.DIST_L2, 3)
        best_k[d < best] = 0
    from wenart.ingest import rule_guards as RG
    if RG.active("angled_junctions") and d_main is not None:
        # Round G3 (W2, rule ``angled_junctions``): material no frame's faces bound on both sides (a junction, a wall's
        # end) with a face of the plan's frame nearly as near as the nearest face stays with the plan's frame, as before
        # the rule: a frame takes a junction only where its own faces surround it (an L corner of two angled walls), not
        # the end of an axis wall it meets (b1256: a 0.385 m axis wall's end read as a 45-degree piece)
        mixed = (held != 1) & (best_k > 0) & (d_main <= best + FRAME_JUNCTION_M / grid.px)
        best_k[mixed] = 0
    one = held == 1
    best_k[one] = held_k[one]
    best_k[~sub] = -1
    out[r0:r1, c0:c1] = best_k
    return out


def _touching_other(all_rects: list, rects: list, dropped: list, other: np.ndarray, rg: _Grid) -> list:
    """Round G3 (W2): a component the filter dropped for having no elongated piece stays when it touches ``other`` (the
    wall material of the other drawn directions, in the same rotated grid) within ``TOUCH_FACE_M``, as a piece touching
    a kept wall of its own direction stays: its rectangles go back into ``rects`` (in place); returns the dropped rest."""
    k = max(1, int(math.ceil(TOUCH_FACE_M / rg.px)))
    near = cv2.dilate(other.astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8)) > 0
    kept_ids = {id(r) for r in rects}
    back = []
    for note, region in dropped:
        if "without an elongated" not in note or not (region & near).any():
            back.append((note, region))
            continue
        for r in all_rects:
            if id(r) in kept_ids or r.thickness < MIN_WALL_M - 1e-9:
                continue
            c0, r0 = rg.to_px(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
            if 0 <= r0 < rg.rows and 0 <= c0 < rg.cols and region[r0, c0]:
                rects.append(r)
                kept_ids.add(id(r))
    return back


def _frame_walls(m_f: np.ndarray, index: np.ndarray, grid: _Grid, phi: float, segments, prims: list[WallPrim],
                 file_rel: str, page_no: int, units_to_m: Optional[float],
                 other: Optional[np.ndarray] = None, faces: Optional[list] = None,
                 swings: Optional[list] = None) -> tuple[list, np.ndarray, list]:
    """The walls of the material ``m_f`` decomposed in the frame ``phi`` (deg): ``(walls, kept, notes)``, ``kept`` the
    page pixels of the components the frame's filter kept (the rest goes back to the plan's frame). A component with no
    elongated piece that touches ``other`` (the wall material of the other directions, page pixels) within
    ``TOUCH_FACE_M`` stays, as a piece touching a kept wall stays in the plan's frame (a short pier of a bay or a wing
    end meeting the wall of another direction)."""
    # the frame is turned about the mask's own centre, not the page origin: a drawing in world coordinates (a DWG
    # hundreds of km from its origin) would push the turned grid's offset past the image warp's fixed-point range
    o = (grid.x0 + grid.cols * grid.px / 2.0, grid.y1 - grid.rows * grid.px / 2.0)
    local = _Grid(grid.x0 - o[0], grid.y1 - o[1], grid.px, grid.rows, grid.cols)
    rm, ri, rg, _ = _rotate_frame(m_f, index, local, -phi)
    # the frame's own drawn faces bound its cells (a wall end the nearest faces cut raggedly at a junction gives the
    # mask's edge histogram no line; a cell up to the next line elsewhere is mostly empty and the wall was lost)
    cols, rows_ = [], []
    for a, b, ang, _length in (faces or []):
        if abs(_frame_dir(ang, phi)) > FRAME_TOL_DEG:
            continue
        pa = rg.to_px_f(_rot((a[0] - o[0], a[1] - o[1]), -phi))
        pb = rg.to_px_f(_rot((b[0] - o[0], b[1] - o[1]), -phi))
        if abs(pa[1] - pb[1]) <= abs(pa[0] - pb[0]):          # along the frame's x: a row line, its ends column lines
            rows_.append((pa[1] + pb[1]) / 2.0)
            cols += [pa[0], pb[0]]
        else:
            cols.append((pa[0] + pb[0]) / 2.0)
            rows_ += [pa[1], pb[1]]
    rects = _decompose(rm, ri, rg, faces=(cols, rows_) if faces else None)
    claimed = np.zeros(rm.shape, bool)
    for r in rects:
        claimed |= _rect_region(r, rg)
    for r in rects:
        _refine_faces(r, rm, claimed, rg)
    face_ids = frozenset(k for k, p in enumerate(prims, start=1) if p.kind in FACE_KINDS)
    all_rects = list(rects)
    rects, dropped = _filter_components(rects, rm, ri, rg, _primary_prims(prims), face_ids)
    if dropped and other is not None and other.any():
        ro, _ri2, _rg2, _ = _rotate_frame(other, index, local, -phi)
        dropped = _touching_other(all_rects, rects, dropped, ro, rg)
    notes = [f"frame {phi:.1f} deg: {note}" for note, _region in dropped]

    segs = [(_rot((a[0] - o[0], a[1] - o[1]), -phi), _rot((b[0] - o[0], b[1] - o[1]), -phi)) for a, b in segments]
    for r in rects:
        _snap(r, segs)
        _round_thickness(r)

    faced = [r for r in rects if r.prims & (face_ids | {k for k, p in enumerate(prims, start=1) if p.kind == "inferred"})]
    if faced:
        _close_face_joints(faced, max(JOINT_PX * rg.px, COLUMN_GAP_M))
    walls = []
    covered = np.zeros(m_f.shape, np.uint8)
    leaves = 0
    for r in rects:
        w = _wall_item(r, prims, phi, file_rel, page_no, units_to_m)
        w.start = (round(w.start[0] + o[0], 4), round(w.start[1] + o[1], 4))
        w.end = (round(w.end[0] + o[0], 4), round(w.end[1] + o[1], 4))
        if swings and open_leaf(w.start, w.end, w.thickness, swings):
            leaves += 1                 # a door's leaf drawn open: its material stays with the plan's frame (as before)
            continue
        if symbol_drawn(r, prims):
            leaves += 1                 # material drawn with arcs or circles (a door symbol on the wall layer): no wall
            continue
        k_ = (1.0 / units_to_m) if units_to_m else 1.0
        w.box = [round(w.box[0] + o[0] * k_, 3), round(w.box[1] + o[1] * k_, 3), round(w.box[2] + o[0] * k_, 3),
                 round(w.box[3] + o[1] * k_, 3)]
        if isinstance(w.evidence, dict) and w.evidence.get("pixel_box"):
            w.evidence["pixel_box"] = list(w.box)
        ev = w.evidence if isinstance(w.evidence, dict) else None
        if ev is not None:
            ev["note"] = ((ev.get("note") + "; ") if ev.get("note") else "") + (
                f"G3 W2 (angled_frames): decomposed in the frame of its own faces at {phi:.1f} deg")
        walls.append(w)
        corners = [_rot(q, phi) for q in ((r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1))]
        cv2.fillPoly(covered, [np.array([local.to_px_f(q) for q in corners], np.float64).round().astype(np.int32)], 1)
    # the material the frame's walls hold (one pixel more, the strip's anti-aliased edge); the rest of the frame's
    # material goes back to the plan's frame
    kept = (cv2.dilate(covered, np.ones((3, 3), np.uint8)) > 0) & m_f
    if leaves:
        notes.append(f"frame {phi:.1f} deg: {leaves} piece(s) hinged at a door swing and as long as its radius are the "
                     f"door's leaf drawn open, no wall")
    return walls, kept, notes


def door_swings(strokes) -> list[dict]:
    """The door swing arcs among the page's strokes (page metres): ``openings.arc_of`` of every arc or flattened curve,
    a sweep of ``FRAME_LEAF_SWEEP_DEG``."""
    from wenart.ingest.generic import openings as O

    out = []
    for st in strokes or []:
        if st.kind not in ("arc", "curve", "polyline", "circle") or len(st.pts) < 4:
            continue
        if st.arc is None and st.kind == "polyline" and len(st.pts) < 8:
            continue
        arc = O.arc_of(st.pts)
        if arc is not None and FRAME_LEAF_SWEEP_DEG[0] <= arc["sweep"] <= FRAME_LEAF_SWEEP_DEG[1]:
            out.append(arc)
    return out


FRAME_LEAF_MAX_M = 0.12        # a piece of a frame this thin or thinner ...
FRAME_LEAF_SWEEP_DEG = (25.0, 100.0)   # ... hinged at the centre of a door swing of this sweep, as long as its radius,
                                       # is the door's leaf drawn open (on a wall layer), never a wall


SYMBOL_ENTITIES = ("ARC:", "CIRCLE:", "ELLIPSE:")


def symbol_drawn(r, prims: list) -> bool:
    """Whether a frame piece's material is drawn by face-line primitives that hold arcs or circles (a door's swing and
    hinge marks drawn on the wall layer, read into the face pairs): a straight wall is drawn with straight faces
    (real10's chamfered corridor corners: the doors' symbols became walls of the 45-degree frame). Rule
    ``angled_leaves``."""
    from wenart.ingest import rule_guards as RG

    used = [prims[k - 1] for k in sorted(r.prims) if 0 < k <= len(prims)]
    if not used or not RG.active("angled_leaves"):
        return False
    return all(p.kind in FACE_KINDS and any(str(i).upper().startswith(SYMBOL_ENTITIES) for i in p.stroke_ids)
               for p in used)


def open_leaf(start, end, thickness: float, swings: list[dict]) -> bool:
    """Whether a wall piece is a door leaf drawn open: at most ``FRAME_LEAF_MAX_M`` thick, its length the radius of a
    swing (``openings.LEAF_LENGTH``, plus the hinge reach: the piece read from the material may run into the jamb)
    hinged within ``openings.HINGE_M`` plus its thickness of one of its ends. Pure."""
    from wenart.ingest.generic import openings as O

    if float(thickness) > FRAME_LEAF_MAX_M:
        return False
    length = math.dist(start, end)
    reach = O.HINGE_M + float(thickness)
    return any(O.LEAF_LENGTH[0] * a["radius"] <= length <= O.LEAF_LENGTH[1] * a["radius"] + reach
               and min(math.dist(a["center"], start), math.dist(a["center"], end)) <= reach for a in swings)


def angled_frame_walls(m0: np.ndarray, index: np.ndarray, grid: _Grid, prims: list[WallPrim], segments,
                       theta: float, file_rel: str, page_no: int, units_to_m: Optional[float],
                       building: Optional[dict] = None, strokes=()) -> tuple[list, list[tuple], list[float], list[str]]:
    """Round G3 (W2, ``angled_frames``): ``(walls, [(frame, page pixels its walls cover)], frames, notes)`` of the wall
    material ``m0`` (the whole mask, before R35) along drawn directions off the plan's frame ``theta``; empty when the
    rule is off or the drawing holds no such direction. The caller removes each frame's covered pixels from the plan's
    mask and the R35 walls of that frame."""
    from wenart.ingest import rule_guards as RG

    if not RG.active("angled_frames", building):
        return [], [], [], []
    edges = material_faces(frame_edges(segments, prims), m0, grid)
    frames = angled_frame_dirs(edges, theta)
    if not frames:
        return [], [], [], []
    fams = [float(theta)] + frames
    swings = door_swings(strokes)
    assign = frame_assign(m0, grid, edges, fams)
    walls: list = []
    parts: list = []
    notes: list = []
    used: list = []
    for k, phi in enumerate(frames, start=1):
        m_f = m0 & (assign == k)
        if not m_f.any():
            continue
        ws, kept, ns = _frame_walls(m_f, index, grid, phi, segments, prims, file_rel, page_no, units_to_m,
                                    other=m0 & ~m_f, faces=edges, swings=swings)
        notes.extend(ns)
        if not ws:
            continue
        walls.extend(ws)
        parts.append((phi, kept))
        used.append(phi)
    return walls, parts, used, notes


ANGLED_JOIN_M = 0.35           # R35: a wall end this close (along its own line) to an angled wall's centre line runs on to it
ANGLED_JOIN_MIN_DEG = 10.0     # ... when the two walls meet at this angle or more


def _run_ok(m_all: np.ndarray, grid: "_Grid", strokes: list, prm: dict):
    """``run_ok(p, q)`` for ``join_angled_ends`` (R26-D): the extra run from ``p`` to ``q`` lies along drawn wall material
    (the mask ``m_all`` within 2 px of the run for ``run_on_ink_share`` of its length) and no arc stroke's disc (a door's swing)
    holds any of it; a run with nothing drawn in it is a gap, a door or an opening, and stays open."""
    near = cv2.dilate(m_all.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    arcs = [(tuple(st.arc["center"]), float(st.arc["radius"])) for st in strokes or [] if getattr(st, "arc", None)]

    def ok(p, q) -> bool:
        length = math.dist(p, q)
        if length <= 1e-6:
            return True
        if any(LineString([p, q]).distance(Point(c)) < r for c, r in arcs):
            return False
        n = max(2, int(length / grid.px))
        hit = 0
        for i in range(n + 1):
            x, y = grid.to_px((p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n))
            if 0 <= y < near.shape[0] and 0 <= x < near.shape[1] and near[y, x]:
                hit += 1
        return hit / (n + 1) >= prm["run_on_ink_share"]
    return ok


def join_angled_ends(walls: list[WallItem], angled: list[WallItem], theta: Optional[float] = None,
                     run_ok=None) -> int:
    """R35 (20 Nov 2026): every wall end that stops short of a wall it meets at an angle, where one of the two is an
    angled wall, runs on along its own line to the other's centre line, by at most ``ANGLED_JOIN_M`` (the axis
    decomposition leaves the junction pixels to neither, and real20's rooms along its angled facade stayed open by
    4 cm). An end is only lengthened, never shortened, and only where its line meets the other wall within its length
    (plus half its thickness).
    S2 (13 Dec 2026): where both walls lie within ``ANGLED_DEG`` of the plan's axes (``theta``) and meet within
    ``ANGLED_DEG`` of a right angle (a facade 1 or 2 deg off, a partition on the axis: the wedge between them is under
    1 cm) the junction is read as axis walls meet. A T junction (the end meets the other's side, away from its ends) runs
    on to just inside the other's face (``ANGLED_JOIN_OVERLAP_M``), not to its centre line. An L corner (the end meets the
    other's end region, within its half thickness of an end of it) is made by the longer wall (the earlier one on a tie)
    running through to the other's far face, which covers the corner square; the shorter one stops just inside the
    longer's near face. Each end moved records the metres, the kind and the wall it ran on to in its wall's evidence
    (``run_on``). Changes ``walls`` in place; returns the ends moved.
    R26-D (15 Dec 2026): an angled wall's own end runs on further than ``ANGLED_JOIN_M``, up to ``end_reach_m`` of
    ``rebuild_params``, only where ``run_ok(p, q)`` (``_run_ok``) says drawn wall material lies along the extra run from ``p``
    to ``q`` and no door's swing arc holds it: a gap with nothing drawn in it (a door, an opening) is never closed. Without
    ``run_ok`` every end keeps the reach ``ANGLED_JOIN_M``."""
    angled_ids = {id(w) for w in angled}
    end_reach = rebuild_params()["end_reach_m"]
    geo = [(tuple(w.start), tuple(w.end)) for w in walls]       # every end is judged on the walls as they came in
    moves = []
    for wi, w in enumerate(walls):
        length = math.dist(*geo[wi])
        if length <= 1e-9:
            continue
        ux, uy = (geo[wi][1][0] - geo[wi][0][0]) / length, (geo[wi][1][1] - geo[wi][0][1]) / length
        for which in ("start", "end"):
            p = geo[wi][0] if which == "start" else geo[wi][1]
            d = (-ux, -uy) if which == "start" else (ux, uy)
            best = None                                   # (distance, kind, the wall met)
            for oi, o in enumerate(walls):
                if o is w or (id(o) not in angled_ids and id(w) not in angled_ids):
                    continue
                (os_, oe_) = geo[oi]
                ol = math.dist(os_, oe_)
                if ol <= 1e-9:
                    continue
                vx, vy = (oe_[0] - os_[0]) / ol, (oe_[1] - os_[1]) / ol
                cross = d[0] * vy - d[1] * vx
                if abs(cross) < math.sin(math.radians(ANGLED_JOIN_MIN_DEG)):
                    continue
                # p + t d = o.start + s v
                rx, ry = os_[0] - p[0], os_[1] - p[1]
                t = (rx * vy - ry * vx) / cross
                s = (rx * d[1] - ry * d[0]) / cross
                half = float(o.thickness) / 2.0
                near_axis = theta is not None and abs(cross) >= math.cos(math.radians(ANGLED_DEG)) \
                    and _off_axes(_dir_deg(w), theta) <= ANGLED_DEG and _off_axes(_dir_deg(o), theta) <= ANGLED_DEG
                slack = ANGLED_JOIN_SLACK_M if near_axis else 0.0
                reach = end_reach if (id(w) in angled_ids and run_ok is not None) else ANGLED_JOIN_M
                if not (1e-3 < t <= reach + half) or not (-half - slack <= s <= ol + half + slack):
                    continue
                if t > ANGLED_JOIN_M + half and run_ok is not None and not run_ok(
                        (p[0] + d[0] * ANGLED_JOIN_M, p[1] + d[1] * ANGLED_JOIN_M), (p[0] + d[0] * (t - half), p[1] + d[1] * (t - half))):
                    continue                                     # R26-D: beyond the old reach only along drawn wall material
                kind = "centre line"
                if near_axis:
                    if min(s, ol - s) <= half + slack:           # an L corner: the two ends meet
                        if (length, -wi) > (ol, -oi):
                            t += half                            # the longer wall runs through to the far face
                            kind = "L corner, through to the far face"
                        else:
                            t += ANGLED_JOIN_OVERLAP_M - half    # the shorter stops just inside the longer's face
                            kind = "L corner, to the near face"
                    else:
                        t += ANGLED_JOIN_OVERLAP_M - half        # a T junction: just inside the face
                        kind = "T junction, to the near face"
                    if t <= 1e-3:
                        continue
                if best is None or t < best[0]:
                    best = (t, kind, o)
            if best is None:
                continue
            moves.append((w, which, (round(p[0] + d[0] * best[0], 4), round(p[1] + d[1] * best[0], 4)), best))
    for w, which, q, best in moves:
        ev = dict(w.evidence) if isinstance(w.evidence, dict) else {}
        ev["run_on"] = list(ev.get("run_on") or []) + [{"end": which, "metres": round(best[0], 4), "kind": best[1],
                                                       "onto": str(best[2].entity)[:120]}]
        w.evidence = ev
        if which == "start":
            w.start = q
        else:
            w.end = q
    return len(moves)


def _outline_segments(strokes: list[Stroke]) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    segs = []
    for st in strokes or []:
        if st.arc is not None or (st.fill is not None and st.colour is None):
            continue
        for a, b in segments_of(st):
            if math.dist(a, b) >= 0.02:
                segs.append((a, b))
    return segs


def _dominant_angle(segments, m: np.ndarray, grid: _Grid) -> float:
    """Dominant orientation (deg, in (-45, 45]) of the plan: length-weighted outline strokes, else the mask."""
    if not segments:
        segments = _mask_edges(m, grid)               # no outline strokes: the mask's own straight edges
    hist = np.zeros(180, np.float64)              # 0.5 deg bins over 0..90
    angles = [(_angle_mod180(a, b) % 90.0, math.dist(a, b)) for a, b in segments]
    for ang, w in angles:
        hist[int(ang * 2.0) % 180] += w
    if hist.sum() <= 0:
        return 0.0
    else:
        wide = hist + np.roll(hist, 1) + np.roll(hist, -1)
        peak = (int(np.argmax(wide)) + 0.5) / 2.0
        # Weighted mean of the segments within 1 deg of the peak (differences taken mod 90).
        near = [((ang - peak + 45.0) % 90.0 - 45.0, w) for ang, w in angles]
        near = [(d, w) for d, w in near if abs(d) <= 1.0]
        ang = peak + (sum(d * w for d, w in near) / sum(w for _, w in near) if near else 0.0)
    ang %= 90.0
    if ang > 45.0:
        ang -= 90.0
    return float(ang)


def _mask_edges(m: np.ndarray, grid: _Grid) -> list:
    """Straight edges (>= 5 px) of the mask's contours, polygon-approximated within 1.5 px, in page metres."""
    contours, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    segs = []
    for c in contours:
        approx = cv2.approxPolyDP(c, 1.5, True).reshape(-1, 2)
        for k in range(len(approx)):
            a, b = approx[k], approx[(k + 1) % len(approx)]
            if math.dist(a, b) >= 5:
                segs.append(((grid.col_x(a[0]), grid.row_y(a[1])), (grid.col_x(b[0]), grid.row_y(b[1]))))
    return segs


def _rot(p, deg: float) -> tuple[float, float]:
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def _rotate_frame(m: np.ndarray, index: np.ndarray, grid: _Grid, deg: float):
    """Mask and primitive index rotated by ``deg`` about the page origin into a new grid (nearest neighbour)."""
    corners = [(grid.col_x(c), grid.row_y(r)) for c in (0, grid.cols) for r in (0, grid.rows)]
    rc = [_rot(p, deg) for p in corners]
    x0, x1 = min(p[0] for p in rc), max(p[0] for p in rc)
    y0, y1 = min(p[1] for p in rc), max(p[1] for p in rc)
    px = grid.px
    cols = int(math.ceil((x1 - x0) / px)) + 1
    rows = int(math.ceil((y1 - y0) / px)) + 1
    new = _Grid(x0, y1, px, rows, cols)
    # Destination pixel centre (cd, rd) -> rotated-frame point -> page point (rotate by -deg) -> source pixel:
    # cs = c*cd + s*rd + k1, rs = -s*cd + c*rd + k2 with c, s = cos, sin(-deg).
    t = math.radians(-deg)
    c, s = math.cos(t), math.sin(t)
    k1 = 0.5 * c + 0.5 * s + (c * new.x0 - s * new.y1 - grid.x0) / px - 0.5
    k2 = (grid.y1 - s * new.x0 - c * new.y1) / px - 0.5 * s + 0.5 * c - 0.5
    aff = np.array([[c, s, k1], [-s, c, k2]], np.float64)
    flags = cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP
    rm = cv2.warpAffine(m.astype(np.uint8), aff, (cols, rows), flags=flags) > 0
    ri = cv2.warpAffine(index.astype(np.float32), aff, (cols, rows), flags=flags).astype(np.int32)
    return rm, ri, new, deg


def _with_faces(lines: list[int], faces, size: int) -> list[int]:
    """Round G3 (W2): the mask's grid lines with the drawn faces' lines (pixel positions) put in; a mask line within
    ``EDGE_CLUSTER_PX`` of a face line gives way to it."""
    fl = sorted({int(round(v)) for v in faces if 0 < round(v) < size})
    if not fl:
        return lines
    keep = [v for v in lines if v in (0, size) or all(abs(v - f) > EDGE_CLUSTER_PX for f in fl)]
    return sorted(set(keep + fl))


def _decompose(m: np.ndarray, index: np.ndarray, grid: _Grid, faces: Optional[tuple] = None) -> list[_Rect]:
    """Axis rectangles covering the mask.

    The mask's edge positions are clustered into grid lines (within EDGE_CLUSTER_PX, so the 1-2 px jaggedness of a
    rasterised hatch does not matter) and every grid cell is wall when at least half of its pixels are. A wall cell
    goes to the direction of its longer run of wall cells (so the longer wall keeps an L or T junction square;
    ``openings`` later merges the pieces of a through-wall into one run). Cells of one direction then merge into
    maximal strips of constant cross-section.
    """
    if not m.any():
        return []
    xb = _grid_lines(m, axis=1)
    yb = _grid_lines(m, axis=0)
    if faces is not None:               # (columns, rows) of the drawn faces: the cells end at the faces
        xb = _with_faces(xb, faces[0], m.shape[1])
        yb = _with_faces(yb, faces[1], m.shape[0])
    ii = cv2.integral(m.astype(np.uint8))                       # (rows+1, cols+1)
    nx, ny = len(xb) - 1, len(yb) - 1
    occ = np.zeros((ny, nx), bool)
    for j in range(ny):
        r0, r1 = yb[j], yb[j + 1]
        for i in range(nx):
            c0, c1 = xb[i], xb[i + 1]
            area = (r1 - r0) * (c1 - c0)
            if area <= 0:
                continue
            filled = ii[r1, c1] - ii[r0, c1] - ii[r1, c0] + ii[r0, c0]
            occ[j, i] = filled * 2 >= area
    widths = np.diff(xb)
    heights = np.diff(yb)
    hrun = np.zeros((ny, nx), np.int64)
    vrun = np.zeros((ny, nx), np.int64)
    for j in range(ny):
        for i0, i1 in _true_runs(occ[j]):
            hrun[j, i0:i1] = widths[i0:i1].sum()
    for i in range(nx):
        for j0, j1 in _true_runs(occ[:, i]):
            vrun[j0:j1, i] = heights[j0:j1].sum()
    is_h = occ & (hrun >= vrun)
    is_v = occ & ~is_h
    rects: list[_Rect] = []
    # Horizontal strips: per cell column the vertical runs of H cells, then equal runs of neighbouring columns merge.
    open_h: dict[tuple[int, int], int] = {}
    spans: list[tuple[int, int, int, int]] = []              # (i0, i1 excl, j0, j1 excl)
    for i in range(nx + 1):
        runs = set(_true_runs(is_h[:, i])) if i < nx else set()
        for key in list(open_h):
            if key not in runs:
                spans.append((open_h.pop(key), i, key[0], key[1]))
        for key in runs:
            open_h.setdefault(key, i)
    for i0, i1, j0, j1 in spans:
        rects.append(_cell_rect("h", xb[i0], xb[i1], yb[j0], yb[j1], index, grid))
    open_v: dict[tuple[int, int], int] = {}
    spans = []
    for j in range(ny + 1):
        runs = set(_true_runs(is_v[j])) if j < ny else set()
        for key in list(open_v):
            if key not in runs:
                spans.append((key[0], key[1], open_v.pop(key), j))
        for key in runs:
            open_v.setdefault(key, j)
    for i0, i1, j0, j1 in spans:
        rects.append(_cell_rect("v", xb[i0], xb[i1], yb[j0], yb[j1], index, grid))
    return rects


EDGE_CLUSTER_PX = 2
EDGE_MIN_PX = 4


def _grid_lines(m: np.ndarray, axis: int) -> list[int]:
    """Pixel boundaries where the mask has edges (axis=1: vertical edges -> column boundaries).

    Non-maximum suppression: the boundary with the most edge pixels wins and suppresses its neighbours within
    EDGE_CLUSTER_PX (a chained clustering would merge unrelated walls' faces a few pixels apart across the page).
    """
    mm = m.astype(np.int8)
    if axis == 1:
        hist = np.abs(np.diff(mm, axis=1, prepend=0, append=0)).sum(axis=0)
        size = m.shape[1]
    else:
        hist = np.abs(np.diff(mm, axis=0, prepend=0, append=0)).sum(axis=1)
        size = m.shape[0]
    order = np.argsort(-hist, kind="stable")
    taken = np.zeros(len(hist), bool)
    lines = []
    for k in order:
        if hist[k] < EDGE_MIN_PX:
            break
        if taken[max(0, k - EDGE_CLUSTER_PX):k + EDGE_CLUSTER_PX + 1].any():
            continue
        taken[k] = True
        lines.append(int(k))
    return sorted(set([0, size] + lines))


def _true_runs(row) -> list[tuple[int, int]]:
    """(start, end exclusive) of the runs of True in a 1-D bool array."""
    out = []
    start = None
    for k, v in enumerate(row):
        if v and start is None:
            start = k
        elif not v and start is not None:
            out.append((start, k))
            start = None
    if start is not None:
        out.append((start, len(row)))
    return out


def _cell_rect(axis: str, c0: int, c1: int, r0: int, r1: int, index: np.ndarray, grid: _Grid) -> _Rect:
    prim_ids = set(np.unique(index[r0:r1, c0:c1]).tolist())
    prim_ids.discard(0)
    return _Rect(axis, grid.col_x(c0), grid.row_y(r1), grid.col_x(c1), grid.row_y(r0), prims=prim_ids)


REFINE_PX = 3


def _refine_faces(r: _Rect, m: np.ndarray, claimed: np.ndarray, grid: _Grid) -> None:
    """Move each face to the mask edge (at most REFINE_PX): out while the pixel line beyond it is mostly wall that
    no other rectangle holds, in while its own boundary line is mostly empty. Grid lines are shared by the whole
    page, so a cell boundary can sit a few pixels off a face when a longer edge nearby suppressed it."""
    c0, r0 = grid.to_px((r.x0 + 1e-9, r.y1 - 1e-9))
    c1, r1 = grid.to_px((r.x1 - 1e-9, r.y0 + 1e-9))       # inclusive pixel box
    rows, cols = m.shape
    free = m & ~claimed

    def frac(img, row0, row1, col0, col1):
        if row0 < 0 or col0 < 0 or row1 >= rows or col1 >= cols or row1 < row0 or col1 < col0:
            return 0.0
        return float(img[row0:row1 + 1, col0:col1 + 1].mean())

    for _ in range(REFINE_PX):                      # top face (y1)
        if frac(free, r0 - 1, r0 - 1, c0, c1) >= 0.5:
            r0 -= 1
            claimed[r0, c0:c1 + 1] = True
        elif r1 - r0 > 1 and frac(m, r0, r0, c0, c1) < 0.5:
            r0 += 1
        else:
            break
    for _ in range(REFINE_PX):                      # bottom face (y0)
        if frac(free, r1 + 1, r1 + 1, c0, c1) >= 0.5:
            r1 += 1
            claimed[r1, c0:c1 + 1] = True
        elif r1 - r0 > 1 and frac(m, r1, r1, c0, c1) < 0.5:
            r1 -= 1
        else:
            break
    for _ in range(REFINE_PX):                      # left face (x0)
        if frac(free, r0, r1, c0 - 1, c0 - 1) >= 0.5:
            c0 -= 1
            claimed[r0:r1 + 1, c0] = True
        elif c1 - c0 > 1 and frac(m, r0, r1, c0, c0) < 0.5:
            c0 += 1
        else:
            break
    for _ in range(REFINE_PX):                      # right face (x1)
        if frac(free, r0, r1, c1 + 1, c1 + 1) >= 0.5:
            c1 += 1
            claimed[r0:r1 + 1, c1] = True
        elif c1 - c0 > 1 and frac(m, r0, r1, c1, c1) < 0.5:
            c1 -= 1
        else:
            break
    r.x0, r.x1 = grid.col_x(c0), grid.col_x(c1 + 1)
    r.y0, r.y1 = grid.row_y(r1 + 1), grid.row_y(r0)


def _primary_prims(prims: list[WallPrim]) -> set[int]:
    """1-based indices of the primitives that can carry a wall on their own: every non-hatch primitive, and the
    hatch groups of the page's main hatch directions (>= PRIMARY_SHARE of the lines of the most used direction).
    real01 hatches its walls at 135 deg; the coffee table frame, the round piece and the telephone keypads are solid
    combs of 0/90 deg lines, a secondary style that only counts where it touches a wall of the main style."""
    counts: dict[int, int] = {}
    for p in prims:
        if p.kind == "hatch" and p.direction_deg is not None:
            key = int(round(p.direction_deg / 5.0)) % 36
            counts[key] = counts.get(key, 0) + len(p.lines)
    top = max(counts.values()) if counts else 0
    main = {k for k, n in counts.items() if n >= PRIMARY_SHARE * top}
    out = set()
    for k, p in enumerate(prims, start=1):
        if p.kind != "hatch" or p.direction_deg is None or int(round(p.direction_deg / 5.0)) % 36 in main:
            out.add(k)
    return out


PRIMARY_SHARE = 0.25


def _filter_components(rects: list[_Rect], m: np.ndarray, index: np.ndarray, grid: _Grid, primary: set,
                       face: frozenset = frozenset(), anchor: Optional[np.ndarray] = None):
    """Keep a mask component when it has an elongated rectangle (length >= 3 x thickness, thickness >= MIN_WALL_M)
    drawn by a primary primitive, or when it touches a kept component (§2.4.2); thinner rectangles of kept
    components are dropped too. R26-D: ``anchor`` (the footprints of the walls rebuilt on their angle, same grid) counts as a
    kept component: a remnant of the mask that touches it stays (an angled wall's corner return is no orphan).
    Returns (kept rects, [(note, region mask)])."""
    dropped_regions = []
    n, lab = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
    by_comp: dict[int, list[_Rect]] = {}
    for r in rects:
        c0, r0 = grid.to_px(((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2))
        comp = int(lab[min(max(r0, 0), grid.rows - 1), min(max(c0, 0), grid.cols - 1)])
        by_comp.setdefault(comp, []).append(r)
    kept_comps = set()
    weak = []
    for comp, rs in by_comp.items():
        strong = [r for r in rs if r.thickness >= MIN_WALL_M - 1e-9 and r.length >= MIN_ELONGATION * r.thickness
                  and (not r.prims or r.prims & primary)]
        if strong:
            kept_comps.add(comp)
        else:
            weak.append(comp)
    # A weak component touching a kept one (within TOUCH_M; a face-pair component within TOUCH_FACE_M) stays.
    prm = rebuild_params()
    use_anchor = anchor is not None and anchor.shape == m.shape and bool(anchor.any())
    if weak and (kept_comps or use_anchor):
        kept_mask = np.isin(lab, list(kept_comps)).astype(np.uint8)
        grown_anchor = {}
        grown_at = {}
        for comp in list(weak):
            faces = bool(face) and all(r.prims and r.prims <= face for r in by_comp[comp])
            reach = TOUCH_FACE_M if faces else TOUCH_M
            if reach not in grown_at:
                k = max(1, int(math.ceil(reach / grid.px)))
                grown_at[reach] = cv2.dilate(kept_mask, np.ones((2 * k + 1, 2 * k + 1), np.uint8)) > 0
            if (grown_at[reach] & (lab == comp)).any():
                kept_comps.add(comp)
                weak.remove(comp)
            elif use_anchor and max(_comp_extent(by_comp[comp])) >= prm["remnant_min_m"] - 1e-9:
                # R26-D: a remnant of the mask that touches an angled wall's footprint stays as a short wall of its own; one
                # shorter than ``remnant_min_m`` is the corner square the wall's run-on covers
                if reach not in grown_anchor:
                    k = max(1, int(math.ceil(reach / grid.px)))
                    grown_anchor[reach] = cv2.dilate(anchor.astype(np.uint8), np.ones((2 * k + 1, 2 * k + 1), np.uint8)) > 0
                if (grown_anchor[reach] & (lab == comp)).any():
                    kept_comps.add(comp)
                    weak.remove(comp)
    out = []
    for comp, rs in by_comp.items():
        if comp in kept_comps:
            for r in rs:
                if r.thickness >= MIN_WALL_M - 1e-9:
                    out.append(r)
                else:
                    region = _rect_region(r, grid) & (lab == comp)
                    dropped_regions.append((f"wall-like strip {r.length:.2f} x {r.thickness:.3f} m thinner than "
                                            f"{MIN_WALL_M} m: not a wall", region))
        else:
            ext = _comp_extent(rs)
            dropped_regions.append((f"wall-like component {ext[0]:.2f} x {ext[1]:.2f} m without an elongated "
                                    f"main-style part dropped", lab == comp))
    return out, dropped_regions


def _comp_extent(rs: list[_Rect]) -> tuple[float, float]:
    return (max(r.x1 for r in rs) - min(r.x0 for r in rs), max(r.y1 for r in rs) - min(r.y0 for r in rs))


def _rect_region(r: _Rect, grid: _Grid) -> np.ndarray:
    region = np.zeros((grid.rows, grid.cols), bool)
    c0, r0 = grid.to_px((r.x0 + 1e-9, r.y1 - 1e-9))
    c1, r1 = grid.to_px((r.x1 - 1e-9, r.y0 + 1e-9))
    region[max(r0, 0):r1 + 1, max(c0, 0):c1 + 1] = True
    return region


def _union_iou(rects: list[_Rect], m: np.ndarray, grid: _Grid) -> tuple[float, float]:
    if not m.any():
        return 1.0, 0.0
    u = np.zeros(m.shape, bool)
    for r in rects:
        u |= _rect_region(r, grid)
    inter = (u & m).sum()
    union = (u | m).sum()
    missed = (m & ~u).sum() * grid.px * grid.px
    return (inter / union if union else 1.0), float(missed)


def _angled_warning(rects: list[_Rect], m: np.ndarray, grid: _Grid, info: dict) -> None:
    """Large leftovers of the mask not covered by axis rectangles: walls at another angle."""
    u = np.zeros(m.shape, bool)
    for r in rects:
        u |= _rect_region(r, grid)
    rest = (m & ~u).astype(np.uint8)
    rest = cv2.morphologyEx(rest, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(rest, connectivity=8)
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA] * grid.px * grid.px
        if area < 0.05:
            continue
        ys, xs = np.nonzero(lab == i)
        (_, _), (w, h), ang = cv2.minAreaRect(np.column_stack([xs, ys]).astype(np.float32))
        ang = ang % 90.0
        off = min(ang, 90.0 - ang)
        cx, cy = grid.col_x(xs.mean()), grid.row_y(ys.mean())
        if off > ANGLED_DEG:
            info["warnings"].append(f"angled wall not modelled ({area:.2f} m² at {off:.0f} deg near "
                                    f"({cx:.2f}, {cy:.2f}) m)")


def _snap(r: _Rect, segments) -> int:
    """Move each face of ``r`` to a parallel outline segment within SNAP_M along >= SNAP_COVER of it."""
    n = 0
    faces = (("y0", "h"), ("y1", "h"), ("x0", "v"), ("x1", "v"))
    new = {}
    for attr, fdir in faces:
        if fdir == "h":
            pos, lo, hi = getattr(r, attr), r.x0, r.x1
        else:
            pos, lo, hi = getattr(r, attr), r.y0, r.y1
        best = _snap_face(pos, lo, hi, fdir, segments)
        if best is not None:
            new[attr] = best
            n += 1
    old = (r.x0, r.y0, r.x1, r.y1)
    for attr, value in new.items():
        setattr(r, attr, value)
    if r.x1 - r.x0 < 0.01 or r.y1 - r.y0 < 0.01:     # never collapse or invert a rectangle
        r.x0, r.y0, r.x1, r.y1 = old
        n = 0
    r.snapped = n
    return n


def _snap_face(pos: float, lo: float, hi: float, fdir: str, segments) -> Optional[float]:
    length = hi - lo
    if length <= 1e-9:
        return None
    by_offset: dict[float, list[tuple[float, float]]] = {}
    for a, b in segments:
        if fdir == "h":
            if _angle_diff180(_angle_mod180(a, b), 0.0) > SEGMENT_ANGLE_TOL_DEG:
                continue
            off = (a[1] + b[1]) / 2.0
            s0, s1 = sorted((a[0], b[0]))
        else:
            if _angle_diff180(_angle_mod180(a, b), 90.0) > SEGMENT_ANGLE_TOL_DEG:
                continue
            off = (a[0] + b[0]) / 2.0
            s0, s1 = sorted((a[1], b[1]))
        if abs(off - pos) > SNAP_M or s1 < lo or s0 > hi:
            continue
        key = round(off / 0.002) * 0.002
        by_offset.setdefault(key, []).append((max(s0, lo), min(s1, hi)))
    best = None
    for key, spans in by_offset.items():
        cover = _covered(spans)
        if cover >= SNAP_COVER * length:
            if best is None or abs(key - pos) < abs(best[0] - pos) - 1e-9 or \
                    (abs(abs(key - pos) - abs(best[0] - pos)) <= 1e-9 and cover > best[1]):
                best = (key, cover)
    if best is None:
        return None
    return best[0]


def _covered(spans: list[tuple[float, float]]) -> float:
    total, end = 0.0, -math.inf
    for s0, s1 in sorted(spans):
        if s1 <= end:
            continue
        total += s1 - max(s0, end)
        end = s1
    return total


JOINT_PX = 1.5
JOINT_OVERLAP_M = 0.10         # real10: a wall end facing >= 10 cm of a perpendicular wall's face meets it


def _close_face_joints(rects: list[_Rect], tol: float) -> int:
    """Face-pair walls: an end face that stops short of a perpendicular wall's face by at most ``tol`` (the mask's
    pixel grid: the junction cell's boundary is a pixel line, the wall faces are snapped to the drawn face lines)
    is moved onto that face, so the room faces close. Returns the number of moved ends."""
    moved = 0
    for r in rects:
        for hi_end in (False, True):
            best = None
            for q in rects:
                if q is r or q.axis == r.axis:
                    continue
                if r.axis == "v":
                    overlap = min(r.x1, q.x1) - max(r.x0, q.x0)
                    gap = (q.y0 - r.y1) if hi_end else (r.y0 - q.y1)
                else:
                    overlap = min(r.y1, q.y1) - max(r.y0, q.y0)
                    gap = (q.x0 - r.x1) if hi_end else (r.x0 - q.x1)
                # real10: a pier meeting a thick wall over 19 cm of its 47 cm: >= 10 cm of face is a joint too
                if overlap >= min(0.5 * r.thickness, JOINT_OVERLAP_M) and 1e-9 < gap <= tol and \
                        (best is None or gap < best):
                    best = gap
            if best is None:
                continue
            if r.axis == "v":
                r.y1, r.y0 = (r.y1 + best, r.y0) if hi_end else (r.y1, r.y0 - best)
            else:
                r.x1, r.x0 = (r.x1 + best, r.x0) if hi_end else (r.x1, r.x0 - best)
            moved += 1
    return moved


def _round_thickness(r: _Rect) -> None:
    """Thickness to the nearest 5 mm about the centre line."""
    t = r.thickness
    tr = max(THICKNESS_ROUND_M, round(t / THICKNESS_ROUND_M) * THICKNESS_ROUND_M)
    if r.axis == "h":
        c = (r.y0 + r.y1) / 2.0
        r.y0, r.y1 = c - tr / 2.0, c + tr / 2.0
    else:
        c = (r.x0 + r.x1) / 2.0
        r.x0, r.x1 = c - tr / 2.0, c + tr / 2.0


def _wall_item(r: _Rect, prims: list[WallPrim], theta: float, file_rel: str, page_no: int,
               units_to_m: Optional[float]) -> WallItem:
    if r.axis == "h":
        cy = (r.y0 + r.y1) / 2.0
        start, end = (r.x0, cy), (r.x1, cy)
    else:
        cx = (r.x0 + r.x1) / 2.0
        start, end = (cx, r.y0), (cx, r.y1)
    corners = [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)]
    if abs(theta) > 0.5:
        start, end = _rot(start, theta), _rot(end, theta)
        corners = [_rot(p, theta) for p in corners]
    used = [prims[k - 1] for k in sorted(r.prims) if 0 < k <= len(prims)]
    layer = note = None
    if used:
        method = "raster" if all(p.method == "raster" for p in used) else "vector"
        confidence = min(p.confidence for p in used)
        if all(p.kind in FACE_KINDS for p in used):
            # Face-pair walls name their strokes (each once) and the layer chosen by evidence.
            entity = ",".join(sorted({i for p in used for i in p.stroke_ids}))
            layer, note = used[0].layer, used[0].note
        else:
            entity = ",".join(p.entity for p in used)
    else:
        method, confidence, entity = "vector", 0.5, "mask"
    xs = [p[0] for p in corners]
    ys = [p[1] for p in corners]
    box = [min(xs), min(ys), max(xs), max(ys)]
    if units_to_m:
        box = [v / units_to_m for v in box]
    box = [round(v, 3) for v in box]
    pixel_box = box if (method == "raster" and units_to_m) else None
    ev = B.evidence(file_rel, method, round(confidence, 3), page=page_no, entity=entity, pixel_box=pixel_box,
                    layer=layer, rule="face_pairs" if layer is not None else None)
    if note:
        ev["note"] = note
    start = (round(start[0], 4), round(start[1], 4))
    end = (round(end[0], 4), round(end[1], 4))
    return WallItem(start=start, end=end, thickness=round(r.thickness, 4), box=box, entity=entity, evidence=ev)


def thickness_classes(walls: list[WallItem]) -> list[dict]:
    """Wall thicknesses clustered within 15 mm: ``[{"thickness", "count", "length_m"}]`` by length."""
    items = sorted((w.thickness, math.dist(w.start, w.end)) for w in walls)
    classes: list[list[tuple[float, float]]] = []
    for t, length in items:
        if classes and t - classes[-1][0][0] <= THICKNESS_CLASS_M:
            classes[-1].append((t, length))
        else:
            classes.append([(t, length)])
    out = []
    for cls in classes:
        total = sum(length for _, length in cls)
        mean = sum(t * length for t, length in cls) / total if total > 0 else cls[0][0]
        out.append({"thickness": round(mean, 3), "count": len(cls), "length_m": round(total, 2)})
    out.sort(key=lambda c: -c["length_m"])
    return out
