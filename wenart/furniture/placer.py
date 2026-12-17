"""Deterministic checks and repairs for a furniture proposal (pure Python + shapely).

The model proposes, this module decides (CLAUDE.md: AI proposes, checks
against the source decide). Every piece of a proposal is checked against the
room polygon, the walls, the doors and the windows of the building JSON:

- ``inside_room``   the footprint lies inside the room polygon shrunk by 2 cm;
- ``no_overlap``    footprints do not overlap (touching is fine);
- ``clearance_ok``  0.6 m free in front of beds, sofas, desks and wardrobes
                    (inside the room, no other piece);
- ``doors_free``    the piece is not on the 0.6 m approach strip of a door, not
                    in the swing arc (a half disc with the door width as radius,
                    in the room the door opens into) and does not break the
                    0.9 m walkway: with the footprints removed from the room and
                    the free area eroded by 0.45 m, the approach point of every
                    door must stay in the same connected part as the approach
                    point of every other door, and that part must come within
                    1.2 m of every window (a window with a bed, sofa or table
                    under it counts as served). Only connections that exist in
                    the empty room are required, so a narrow room never fails
                    by itself. When the walkway breaks, the piece whose removal
                    restores it is blamed (fallback: the pieces on the straight
                    corridor between the two points);
- ``windows_free``  nothing taller than the sill (0.9 m when the sill is not in
                    the documents) within 0.3 m of a window wall segment; beds,
                    sofas and tables may stand under a window;
- ``wall_contact``  an ``against_wall`` piece touches the room boundary with its
                    back edge (three points of the edge within 5 cm).

Repairs run for at most ``MAX_ITERATIONS`` (40) steps per proposal, one step
per iteration on the last failing non-anchor piece (the room's anchor piece, bed
or sofa, is repaired only when nothing else fails and dropped last; the model lists the main piece first,
so later pieces give way): ``snap`` (against-wall pieces onto the nearest wall
with the back to it; free pieces back into the room), ``slide`` (along that
wall in 10 cm steps up to 2.5 m; free pieces on a 10 cm grid within 1 m, also
turned by 90 degrees), ``shrink`` (next smaller size option of
``schemas.SIZE_OPTIONS``, then slide again), for against-wall pieces
``relocate`` (the other walls, nearest first, at every size option from the
proposed size down) and finally ``drop``. A candidate position is accepted
when the piece passes its own checks there, invades no other piece's front
clearance and breaks no walkway that was intact without it. Every step is
logged with the position before and after and the checks that failed. Pieces
still failing at the cap are dropped and logged as such.

Sizes that are not one of the type's options are snapped to the nearest
option before the checks (logged as ``size_snapped``).

Anchor first: when the proposal names the room's anchor piece but the first
attempt dropped it (the other pieces, repaired earlier, took the floor it
needed), the anchor is placed alone, locked, and the rest of the proposal is
placed around it; a piece that still conflicts with the locked anchor gives
way (dropped, ``gives way to the anchor``). The retry is logged as an
``anchor_first`` step and ``PlacementResult.anchor_first`` is set.

Milestone 10 (docs/milestone10.md §2.5), rooms with drawn furniture:

- the corner sofa (``shape: L``) is its L polygon in every check, its front
  clearance the zone in front of the main seat (``schemas.l_parts``): the
  inner corner is no obstacle; a desk's front clearance may hold its office
  chair (``schemas.CLEARANCE_EXEMPT``);
- ``place_changes``: drawn pieces the AI changed are placed at their anchor
  and front (``anchored_center``: a free piece around its centre, an
  against-wall piece from the wall line); the only repairs are ``shrink`` to
  the next smaller size option and ``revert`` to the drawn type and size,
  never snap, slide or relocate. The baseline rule decides: a changed piece
  may not fail a check its drawn version passes and may not make another
  piece fail or break a walkway; what the drawn layout already fails is
  returned as the ``drawn_layout`` baseline, not counted against the AI;
- ``place(..., obstacles=...)``: the added pieces get the full M4 repairs
  around the drawn pieces, which are locked obstacles (never moved or
  dropped; their own drawn-layout failures excused, a walkway the drawn
  layout already breaks no longer required); an added piece also fails
  ``clearance_ok`` when it stands in a drawn piece's front clearance, so it
  gives way to every drawn piece.

Without ``obstacles`` the Milestone 4 behaviour is unchanged.

Milestone 11 (docs/milestone11.md §6): ``snap_to_wall`` (public) puts a piece's back edge on a wall of the room,
parallel, 2 cm off the face, sliding it off doors, window bands (tall pieces) and other pieces; armchairs keep a
0.45 m free zone in front (``schemas.CLEARANCE_DEPTH_M``, U13), where a coffee table, pouf or side table may stand.

Milestone 13, build round 3 (K2, docs/milestone13.md §14.4 T1/T3): a library model is scaled uniformly to the drawn
width, so its depth may differ from the drawn depth by up to the fit's cap (10-15 %); the scene builder keeps such a
model's back edge on the footprint's back edge for a wall-backed type and the difference goes to its front
(``wenart.blender.furniture.depth_alignment``). The layout plans with that built box: ``planned_footprint`` gives
the fitted box (``asset.bbox_m[1]``, or the drawn depth + ``asset.depth_abs_m``) with the back edge kept (``back``)
or the centre kept (``centre``, a free-standing piece); ``drawn_piece`` carries it on the piece (``planned_center``,
``planned_size``) and ``Piece.planned()`` / ``planned_piece`` give the piece with that box. The drawn footprint stays
the record (``Piece.center`` / ``size`` are the drawing's; an edit that writes the piece back writes the drawn
values); ``place(..., obstacles=...)`` locks the planned boxes, the group solver plans partners and collisions with
them, and ``planned_building`` gives a copy with the planned boxes for the group checks (G1-G14) the solver runs.
A piece without a uniform library fit (a module, a parametric family, an older non-uniform fit) plans as drawn.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass, field
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points, unary_union

from wenart import geometry as G
from wenart import robust as RB
from wenart.furniture import schemas

CHECKS: tuple[str, ...] = ("inside_room", "no_overlap", "clearance_ok", "doors_free", "windows_free", "wall_contact")

ROOM_SHRINK_M = 0.02
CLEARANCE_FRONT_M = 0.6
WALKWAY_M = 0.9
DOOR_APPROACH_M = 0.6
WINDOW_BAND_M = 0.3
WINDOW_REACH_M = 1.2
WALL_TOUCH_M = 0.05
SNAP_GAP_M = ROOM_SHRINK_M + 0.001   # back edge to wall face after a snap (see _snap_to_segment)
DEFAULT_SILL_M = 0.9
DEFAULT_WALL_THICKNESS_M = 0.15
MAX_ITERATIONS = 40
SLIDE_STEP_M = 0.1
SLIDE_MAX_M = 2.5
SHIFT_MAX_M = 1.0
AREA_EPS = 1e-4          # m²: intersections below this count as touching
POINT_TOL_M = 0.06       # a walkway point this close to the eroded free area is "in" it
ERODE_M = WALKWAY_M / 2 - 0.01


# --------------------------------------------------------------------------
# Pieces
# --------------------------------------------------------------------------

def _rect(center, size, rotation_deg: float, y0: float, y1: float) -> Polygon:
    """Local rectangle x in [-w/2, w/2], y in [y0, y1], rotated and moved to ``center``."""
    w = size[0] / 2.0
    local = [(-w, y0), (w, y0), (w, y1), (-w, y1)]
    pts = [G.rotate_point((center[0] + x, center[1] + y), rotation_deg, center) for x, y in local]
    return Polygon(pts)


def _local_box(center, rotation_deg: float, x0: float, x1: float, y0: float, y1: float) -> Polygon:
    """Local box x in [x0, x1], y in [y0, y1], rotated and moved to ``center``."""
    local = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return Polygon([G.rotate_point((center[0] + x, center[1] + y), rotation_deg, center) for x, y in local])


@dataclass
class Piece:
    type: str
    center: tuple[float, float]
    rotation_deg: float
    size: tuple[float, float]
    against_wall: bool
    reason: str = ""
    index: int = 0
    proposed: dict = field(default_factory=dict)
    repairs: list[dict] = field(default_factory=list)
    stage: int = 0            # next repair step: 0 snap, 1 slide, 2 shrink, 3 drop
    locked: bool = False      # placed alone first (anchor first): never repaired or dropped
    proposal_index: int = 0   # position in the model's proposal (the "#n" of the reports)
    # Milestone 10: the corner sofa's L (schemas.l_parts) and the drawn-layout failures of a locked obstacle.
    shape: Optional[str] = None
    chaise_side: Optional[str] = None
    chaise_depth: Optional[float] = None
    seat_depth: Optional[float] = None
    chaise_width: Optional[float] = None
    excused: frozenset = frozenset()
    # Milestone 13 (K2, build round 3): the box the scene builder makes of a uniformly scaled library model when it
    # differs from the drawn footprint (``planned_footprint``); None = the drawn box is the built box. ``center`` and
    # ``size`` stay the drawing's record; ``planned()`` gives the piece with the built box.
    planned_center: Optional[tuple[float, float]] = None
    planned_size: Optional[tuple[float, float]] = None

    def planned(self) -> "Piece":
        """The piece with the box the layout plans with (K2): a copy at the fitted depth when ``drawn_piece`` found
        a uniform library fit deeper or shallower than the drawing, else the piece itself."""
        if self.planned_center is None or self.planned_size is None:
            return self
        return dataclasses.replace(self, center=self.planned_center, size=self.planned_size,
                                   planned_center=None, planned_size=None)

    @classmethod
    def from_proposal(cls, item: dict, index: int, log: Optional[list] = None) -> "Piece":
        ftype = item["type"]
        size = (float(item["size"][0]), float(item["size"][1]))
        center = (round(float(item["center"][0]), 3), round(float(item["center"][1]), 3))
        rotation = G.normalise_angle(float(item.get("rotation_deg", 0.0)))
        if ftype in schemas.SIZE_OPTIONS and schemas.size_index(ftype, size) is None:
            options = schemas.SIZE_OPTIONS[ftype]
            swapped = (size[1], size[0])
            if schemas.size_index(ftype, swapped) is not None:
                # width and depth given the other way round: the same piece turned by 90 degrees
                nearest, turned = options[schemas.size_index(ftype, swapped)], True
                rotation = G.normalise_angle(rotation + 90.0)
            else:
                nearest, turned = min(options, key=lambda o: abs(o[0] - size[0]) + abs(o[1] - size[1])), False
            if log is not None:
                entry = {"iteration": 0, "piece": index, "type": ftype, "step": "size_snapped",
                         "before": {"size": list(size)}, "after": {"size": list(nearest)}, "failed": [], "ok": True}
                if turned:
                    entry["note"] = "width and depth swapped: size option taken with the rotation turned by 90 degrees"
                log.append(entry)
            size = nearest
        return cls(type=ftype, center=center, rotation_deg=rotation, size=size,
                   against_wall=bool(item.get("against_wall", False)), reason=str(item.get("reason", "")),
                   index=index, proposal_index=index,
                   proposed={"center": list(center), "rotation_deg": rotation, "size": list(size)})

    def polygon(self) -> Polygon:
        if self.shape == "L":
            parts = [_local_box(self.center, self.rotation_deg, *box)
                     for box in schemas.l_parts(self.size, self.chaise_side, self.chaise_depth, self.seat_depth,
                                                self.chaise_width)]
            return orient(unary_union(parts).buffer(0), 1.0)
        return _rect(self.center, self.size, self.rotation_deg, -self.size[1] / 2.0, self.size[1] / 2.0)

    def front_zone(self, depth: Optional[float] = None) -> Polygon:
        """The free zone in front of the piece: ``depth`` metres, by default the type's (``schemas.CLEARANCE_DEPTH_M``,
        else 0.6 m)."""
        if depth is None:
            depth = schemas.CLEARANCE_DEPTH_M.get(self.type, CLEARANCE_FRONT_M)
        if self.shape == "L":
            x0, x1, y_front = schemas.l_seat_front(self.size, self.chaise_side, self.chaise_depth, self.seat_depth,
                                                   self.chaise_width)
            return _local_box(self.center, self.rotation_deg, x0, x1, y_front - depth, y_front)
        d = self.size[1] / 2.0
        return _rect(self.center, self.size, self.rotation_deg, -d - depth, -d)

    def back_edge(self) -> LineString:
        w, d = self.size[0] / 2.0, self.size[1] / 2.0
        a = G.rotate_point((self.center[0] - w, self.center[1] + d), self.rotation_deg, self.center)
        b = G.rotate_point((self.center[0] + w, self.center[1] + d), self.rotation_deg, self.center)
        return LineString([a, b])

    def height(self) -> float:
        return schemas.HEIGHTS.get(self.type, 1.0)

    def state(self) -> dict:
        return {"center": [round(self.center[0], 3), round(self.center[1], 3)],
                "rotation_deg": round(self.rotation_deg, 2), "size": [self.size[0], self.size[1]]}

    def to_dict(self) -> dict:
        return {"type": self.type, "center": list(self.state()["center"]), "rotation_deg": round(self.rotation_deg, 2),
                "size": [self.size[0], self.size[1]], "against_wall": self.against_wall, "reason": self.reason,
                "proposed": dict(self.proposed), "repairs": list(self.repairs)}


def face_host(piece: Piece, hosts: list[Piece]) -> Optional[dict]:
    """Turn a companion piece (``schemas.COMPANIONS``: a chair at a dining table, a bar stool at an island, an
    office chair at a desk) so its front faces the nearest of ``hosts``; only turns that keep its footprint polygon
    (180 degrees, or 90 degree steps for a square footprint), so no check result changes. Returns the repair record
    ``{"step": "face_host", "before", "after", "host_type"}`` or None when it already faces the host or no host is
    given. (M11 diagnosis, real02 salon: the model gave every chair rotation 0, so the chairs beside the dining
    table faced the window, away from it; the companion check only measured the distance.)"""
    if not hosts:
        return None
    poly = piece.polygon()
    host = min(hosts, key=lambda h: (round(h.polygon().distance(poly), 6), h.index))
    target = nearest_points(host.polygon(), Point(piece.center))[0]
    dx, dy = target.x - piece.center[0], target.y - piece.center[1]
    if math.hypot(dx, dy) < 1e-6:
        return None
    want = math.degrees(math.atan2(dy, dx))
    square = abs(float(piece.size[0]) - float(piece.size[1])) <= 0.01
    turns = (0.0, 90.0, 180.0, 270.0) if square else (0.0, 180.0)
    turn = min(turns, key=lambda t: (round(G.angle_difference_deg(
        G.front_direction_deg(piece.rotation_deg + t), want), 6), t))
    if turn == 0.0:
        return None
    before = piece.state()
    piece.rotation_deg = G.normalise_angle(piece.rotation_deg + turn)
    return {"step": "face_host", "piece": piece.index, "type": piece.type, "before": before, "after": piece.state(),
            "host_type": host.type, "failed": [], "ok": True}


def piece_from_furniture(item: dict, index: int = 0) -> Piece:
    """A building furniture dict (``footprint`` with center/size/rotation_deg) as a placer piece
    (Milestone 10: a corner sofa with ``shape: L`` keeps its L)."""
    fp = item["footprint"]
    return Piece(type=item["type"], center=(float(fp["center"][0]), float(fp["center"][1])),
                 rotation_deg=G.normalise_angle(float(fp["rotation_deg"])),
                 size=(float(fp["size"][0]), float(fp["size"][1])), against_wall=False, index=index,
                 **_shape_fields(item))


def _shape_fields(item: dict) -> dict:
    if item.get("shape") != "L":
        return {}
    def num(key: str) -> Optional[float]:
        return float(item[key]) if item.get(key) is not None else None

    return {"shape": "L", "chaise_side": item.get("chaise_side") or "right", "chaise_depth": num("chaise_depth"),
            "seat_depth": num("seat_depth"), "chaise_width": num("chaise_width")}


front_frame = G.front_frame          # 29 Oct 2026: in wenart.geometry, so the Blender build shares it


def drawn_piece(item: dict, index: int = 0, against_wall: bool = False) -> Piece:
    """A drawn furniture dict as a placer piece in the frame of its front (``front_frame``), so the front
    clearance and the back edge are where the drawing puts them. Milestone 13 (K2): when the piece carries a uniform
    library fit whose depth differs from the drawing, the built box (``planned_footprint``) rides along as
    ``planned_center`` / ``planned_size``; ``center`` and ``size`` stay the drawn record."""
    rot, size = front_frame(item["footprint"], item.get("front_deg"))
    fp = item["footprint"]
    piece = Piece(type=item["type"], center=(float(fp["center"][0]), float(fp["center"][1])), rotation_deg=rot,
                  size=size, against_wall=against_wall, index=index, **_shape_fields(item))
    planned = planned_footprint(item)
    if planned is not None:
        _prot, psize = front_frame(planned, item.get("front_deg"))
        piece.planned_center = (float(planned["center"][0]), float(planned["center"][1]))
        piece.planned_size = psize
    return piece


def planned_piece(item: dict, index: int = 0, against_wall: bool = False) -> Piece:
    """``drawn_piece`` with the box the layout plans with (K2, build round 3): the fitted depth of a uniform library
    model (back edge kept for a wall-backed piece), else the drawn box. The group solver's obstacles, anchors and
    verification and the placer's locked obstacles use it; the record stays the drawn footprint."""
    return drawn_piece(item, index, against_wall).planned()


# --------------------------------------------------------------------------
# Milestone 13 (K2, build round 3): the box a uniformly scaled library model occupies
# --------------------------------------------------------------------------

# Types whose back normally stands on a wall: the same list as ``wenart.blender.furniture.WALL_BACKED_TYPES`` (that
# module repeats ``schemas.WALL_TYPES`` because Blender's Python has no jsonschema; tests keep the three equal).
WALL_BACKED_TYPES: tuple[str, ...] = schemas.WALL_TYPES
DEPTH_ALIGNMENTS = ("centre", "back")
PLANNED_DEPTH_EPS_M = 0.005          # a fitted depth within 5 mm of the drawn one plans as drawn (the S2 tolerances
                                     # are 3-5 cm; nothing to absorb)


def depth_alignment(item: dict, asset: Optional[dict] = None) -> str:
    """How a fitted library model sits in its footprint's depth: ``back`` for a uniformly scaled model
    (``asset.scaling == "uniform"``) of a wall-backed type (the piece's own ``against_wall`` true / false wins when
    it says so), else ``centre``. The same rule as ``wenart.blender.furniture.depth_alignment`` (the scene builder),
    repeated here so the layout needs no Blender module; ``tests/test_placer.py`` keeps the two equal."""
    asset = item.get("asset") if asset is None else asset
    if not isinstance(asset, dict) or asset.get("scaling") != "uniform":
        return "centre"
    against = item.get("against_wall")
    if isinstance(against, bool):
        return "back" if against else "centre"
    return "back" if item.get("type") in WALL_BACKED_TYPES else "centre"


def _number(v) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None
    return float(v)


def fitted_depth(item: dict, asset: Optional[dict] = None) -> Optional[float]:
    """The depth (footprint frame, the ``size[1]`` axis) a uniformly scaled library model has after the fit:
    ``asset.bbox_m[1]`` (the fit's box at the drawn width), else the drawn depth + ``asset.depth_abs_m``; None when
    the piece has no uniform library fit (``asset.method`` library, ``asset.scaling`` uniform) or the numbers are
    unusable. A module or parametric piece is built on the drawn footprint; an older non-uniform fit was stretched
    to it."""
    asset = item.get("asset") if asset is None else asset
    if not isinstance(asset, dict) or asset.get("scaling") != "uniform" or asset.get("method", "library") != "library":
        return None
    fp = item.get("footprint") if isinstance(item.get("footprint"), dict) else None
    if fp is None or len(fp.get("size") or []) < 2:
        return None
    drawn = _number(fp["size"][1])
    if drawn is None or drawn <= 0:
        return None
    bbox = asset.get("bbox_m")
    if isinstance(bbox, (list, tuple)) and len(bbox) > 1:
        depth = _number(bbox[1])
        if depth is not None and depth > 0:
            return round(depth, 4)
    diff = _number(asset.get("depth_abs_m"))
    if diff is not None and drawn + diff > 0:
        return round(drawn + diff, 4)
    return None


def planned_footprint(item: dict, asset: Optional[dict] = None) -> Optional[dict]:
    """The footprint the layout plans with (K2): None when it is the drawn one (no uniform library fit, the fitted
    depth within ``PLANNED_DEPTH_EPS_M`` of the drawing, an L-shaped piece whose parts the fit does not record),
    else ``{center, size, rotation_deg}`` in the footprint's own frame with the fitted depth: for a wall-backed
    piece (``depth_alignment`` ``back``) the back edge (local +Y) stays where it is drawn and the centre moves by
    half the difference towards the front (local -Y, the scene builder's rule); a free-standing piece keeps its
    centre. The width and the rotation are the drawing's."""
    asset = item.get("asset") if asset is None else asset
    if item.get("shape") == "L":
        return None
    depth = fitted_depth(item, asset)
    if depth is None:
        return None
    fp = item["footprint"]
    drawn = float(fp["size"][1])
    if abs(depth - drawn) <= PLANNED_DEPTH_EPS_M:
        return None
    rot = _number(fp.get("rotation_deg"))
    cx, cy = _number(fp["center"][0]), _number(fp["center"][1])
    if rot is None or cx is None or cy is None:
        return None
    if depth_alignment(item, asset) == "back":
        # the front direction of the footprint frame (local -Y turned by the rotation): the box grows that way
        a = math.radians(G.front_direction_deg(rot))
        shift = (depth - drawn) / 2.0
        cx, cy = cx + math.cos(a) * shift, cy + math.sin(a) * shift
    return {"center": [round(cx, 4), round(cy, 4)], "size": [round(float(fp["size"][0]), 4), round(depth, 4)],
            "rotation_deg": G.normalise_angle(rot)}


def planned_building(building: dict, room_id: Optional[str] = None) -> dict:
    """A shallow copy of ``building`` whose furniture boxes are the ones the layout plans with (K2, build round 3),
    for checks only: every piece (of ``room_id`` when given) with a uniform library fit deeper or shallower than
    its drawing gets its ``planned_footprint``. Why: the group checks (G1-G14, ``group_checks.check_room``) measure
    clearances such as the sofa-to-coffee-table gap from the boxes they are given; the scene builder makes the
    fitted box, so the solver measures that one. How: the copy's asset records the planned depth as its box
    (``bbox_m[1]``, ``depth_abs_m`` 0), so planning the copy again changes nothing (a check module that plans with
    ``planned_piece`` itself gets the same boxes). The copy is never written back: the drawn footprint stays the
    record. Pieces without such a fit are the same objects as in ``building``."""
    out = dict(building)
    furniture = []
    for f in building.get("furniture") or []:
        planned = None
        if room_id is None or f.get("room_id") == room_id:
            try:
                planned = planned_footprint(f)
            except (KeyError, TypeError, ValueError, IndexError):
                planned = None
        if planned is None:
            furniture.append(f)
            continue
        asset = dict(f["asset"])
        bbox = asset.get("bbox_m")
        if isinstance(bbox, (list, tuple)) and len(bbox) > 1:
            asset["bbox_m"] = [bbox[0], planned["size"][1]] + list(bbox[2:])
        asset["depth_abs_m"] = 0.0
        furniture.append(dict(f, footprint=planned, asset=asset))
    out["furniture"] = furniture
    return out


def back_edge_midpoint(center, rotation_deg: float, size) -> tuple[float, float]:
    """Midpoint of the back edge (local +Y) of a footprint in the block frame."""
    return G.rotate_point((center[0], center[1] + size[1] / 2.0), rotation_deg, center)


def anchored_center(anchor: dict, rotation_deg: float, size) -> tuple[float, float]:
    """The centre of a footprint of ``size`` whose anchor stays at ``anchor["point"]`` (Milestone 10, §2.2): a
    ``centre`` anchor is the centre; a ``back_edge`` anchor is the back-edge midpoint, so the centre lies half
    the depth in front of it (the footprint grows or shrinks from the wall line)."""
    px, py = float(anchor["point"][0]), float(anchor["point"][1])
    if anchor.get("kind") != "back_edge":
        return round(px, 4), round(py, 4)
    a = math.radians(G.front_direction_deg(rotation_deg))
    half = float(size[1]) / 2.0
    return round(px + math.cos(a) * half, 4), round(py + math.sin(a) * half, 4)


# --------------------------------------------------------------------------
# Room context: polygon, boundary segments, door and window zones
# --------------------------------------------------------------------------

@dataclass
class DoorZone:
    id: str
    inner_point: tuple[float, float]       # door centre on the inner wall face
    approach_point: tuple[float, float]    # 0.46 m into the room: start of the 0.9 m walkway
    zone: Polygon                           # 0.6 m approach strip
    swing: Optional[Polygon]                # half disc when the door opens into this room
    width: float
    along: Optional[tuple[float, float]] = None     # M11: unit vector along the wall
    normal: Optional[tuple[float, float]] = None    # M11: unit vector into the room

    def hinge_swings(self) -> list[Polygon]:
        """M11: the two quarter discs of the leaf, one per hinge jamb (the half disc ``swing`` covers both,
        because no drawing gives the hinge side). Empty when the door does not open into this room."""
        if self.swing is None or self.swing.is_empty or self.along is None or self.normal is None:
            return []
        (x, y), (tx, ty), (nx, ny), w = self.inner_point, self.along, self.normal, float(self.width)
        out = []
        for s in (1.0, -1.0):
            jx, jy = x + s * tx * w / 2.0, y + s * ty * w / 2.0          # the hinge jamb
            box = Polygon([(jx, jy), (jx + nx * w, jy + ny * w), (jx + nx * w - s * tx * w, jy + ny * w - s * ty * w),
                           (jx - s * tx * w, jy - s * ty * w)])
            out.append(Point(jx, jy).buffer(w, 32).intersection(box).intersection(self.swing.buffer(1e-6)))
        return out


@dataclass
class WindowZone:
    id: str
    inner_point: tuple[float, float]
    band: Polygon                            # 0.3 m strip inside the room along the window
    sill: float
    sill_assumed: bool
    width: float
    height: Optional[float] = None           # 28 Oct 2026: the glass height (G12 judges a tall window by its share)


@dataclass
class RoomContext:
    room: dict
    polygon: Polygon
    shrunk: Polygon
    segments: list[tuple[tuple[float, float], tuple[float, float]]]   # CCW boundary, inward normal = left
    doors: list[DoorZone]
    windows: list[WindowZone]
    baseline_pairs: list[tuple] = field(default_factory=list)          # walkway pairs that exist when empty
    columns: list = field(default_factory=list)   # S12 review R2 (b): the drawn columns standing in the room (polygons)

    @property
    def ring(self) -> LineString:
        return self.polygon.exterior

    def segment_normal(self, i: int) -> tuple[float, float]:
        a, b = self.segments[i]
        return G.unit_normal_left(a, b)

    def nearest_segment(self, point) -> int:
        best, best_d = 0, float("inf")
        for i, (a, b) in enumerate(self.segments):
            d = G.point_segment_distance(point, a, b)
            if d < best_d - 1e-9:
                best, best_d = i, d
        return best


def polygon_parts(geom) -> list[Polygon]:
    """The non-empty polygons of a shapely geometry (a window band cut by an odd room outline can be empty, a
    MultiPolygon or a collection: real03, 10 Oct 2026); for the debug drawings, which need exterior rings."""
    if geom is None or geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [g for part in getattr(geom, "geoms", []) for g in polygon_parts(part)]


def _unit(v) -> tuple[float, float]:
    n = math.hypot(v[0], v[1])
    return (v[0] / n, v[1] / n) if n > 1e-12 else (1.0, 0.0)


def _opening_frame(opening: dict, walls_by_id: dict, ctx_polygon: Polygon,
                   segments: list) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """(direction along the wall, inward unit normal, centre on the inner wall face)."""
    c = (float(opening["center"][0]), float(opening["center"][1]))
    wall = walls_by_id.get(opening.get("wall_id") or "")
    if wall is not None:
        d = _unit((wall["end"][0] - wall["start"][0], wall["end"][1] - wall["start"][1]))
        t = float(wall.get("thickness") or DEFAULT_WALL_THICKNESS_M)
    else:
        a, b = min(segments, key=lambda s: G.point_segment_distance(c, s[0], s[1]))
        d = _unit((b[0] - a[0], b[1] - a[1]))
        t = 2.0 * G.point_segment_distance(c, a, b)
    n = (-d[1], d[0])
    probe = (c[0] + n[0] * (t / 2 + 0.05), c[1] + n[1] * (t / 2 + 0.05))
    if not ctx_polygon.contains(Point(probe)):
        n = (-n[0], -n[1])
    inner = (c[0] + n[0] * t / 2, c[1] + n[1] * t / 2)
    return d, n, inner


def _strip(inner, d, n, half_width: float, depth: float) -> Polygon:
    p0 = (inner[0] - d[0] * half_width, inner[1] - d[1] * half_width)
    p1 = (inner[0] + d[0] * half_width, inner[1] + d[1] * half_width)
    p2 = (p1[0] + n[0] * depth, p1[1] + n[1] * depth)
    p3 = (p0[0] + n[0] * depth, p0[1] + n[1] * depth)
    return Polygon([p0, p1, p2, p3])


def room_openings(building: dict, room: dict) -> tuple[list[dict], list[dict]]:
    """Doors and windows of ``room``: openings of its level whose centre lies on its boundary."""
    polygon = Polygon(room["polygon"])
    ring = polygon.exterior
    walls_by_id = {w["id"]: w for w in building.get("walls", []) if w.get("level_id") == room["level_id"]}
    doors, windows = [], []
    for op in building.get("openings", []):
        if op.get("level_id") != room["level_id"] or op.get("type") not in ("door", "window", "opening"):
            continue
        wall = walls_by_id.get(op.get("wall_id") or "")
        t = float(wall["thickness"]) if wall else DEFAULT_WALL_THICKNESS_M
        if ring.distance(Point(op["center"])) <= t / 2 + 0.06:
            (windows if op["type"] == "window" else doors).append(op)
    return doors, windows


def room_context(building: dict, room: dict, walkways: bool = True) -> RoomContext:
    """The room's outline, door and window zones and (``walkways``) the walkway pairs of the empty room. 2 Nov 2026
    (rule B): ``walkways`` False leaves ``baseline_pairs`` empty, for a caller that reads only the door zones (the
    architect's F2 through ``plausibility.door_measures``)."""
    polygon = orient(Polygon(room["polygon"]), 1.0)   # CCW: left normal points inward
    if not polygon.is_valid:
        # round D2 (14 Dec 2026, real20): a self-crossing outline is made valid and reduced to its largest part (a
        # MultiPolygon has no exterior); the reading records it, a room made later is recorded by outline_polygon
        polygon = orient(RB.outline_polygon(room, "placer.room_context"), 1.0)
    ring = list(polygon.exterior.coords)
    segments = [(tuple(ring[i]), tuple(ring[i + 1])) for i in range(len(ring) - 1)
                if G.distance(ring[i], ring[i + 1]) > 1e-6]
    walls_by_id = {w["id"]: w for w in building.get("walls", []) if w.get("level_id") == room["level_id"]}
    door_items, window_items = room_openings(building, room)
    doors = []
    for op in door_items:
        d, n, inner = _opening_frame(op, walls_by_id, polygon, segments)
        width = float(op["width"])
        zone = _strip(inner, d, n, width / 2, DOOR_APPROACH_M).intersection(polygon)
        swing = None
        if op.get("swing_side") == room["id"]:
            half_plane = _strip(inner, d, n, width + 0.1, width + 0.1)
            swing = Point(inner).buffer(width, 32).intersection(half_plane).intersection(polygon)
        approach = (inner[0] + n[0] * (WALKWAY_M / 2 + 0.01), inner[1] + n[1] * (WALKWAY_M / 2 + 0.01))
        # A door flush with a corner: the point straight in front of it lies outside the
        # eroded free floor, which would silently drop its walkways. Start at the nearest
        # point of the empty room's walkable region instead.
        eroded = polygon.buffer(-ERODE_M, join_style="mitre")
        if not eroded.is_empty and eroded.distance(Point(approach)) > POINT_TOL_M:
            near = nearest_points(eroded, Point(approach))[0]
            approach = (round(near.x, 3), round(near.y, 3))
        doors.append(DoorZone(op["id"], inner, approach, zone, swing, width, along=tuple(d), normal=tuple(n)))
    windows = []
    for op in window_items:
        d, n, inner = _opening_frame(op, walls_by_id, polygon, segments)
        width = float(op["width"])
        band = _strip(inner, d, n, width / 2, WINDOW_BAND_M).intersection(polygon)
        sill = op.get("sill_height")
        windows.append(WindowZone(op["id"], inner, band, float(sill) if sill is not None else DEFAULT_SILL_M,
                                  sill is None, width, float(op["height"]) if op.get("height") else None))
    shrunk = polygon.buffer(-ROOM_SHRINK_M, join_style="mitre")
    # 17 Dec 2026 (structure round S12, review R2 b): a drawn column in the room is no floor: it is cut out of the usable
    # area (``shrunk``, which every containment check and the group solver's masks read) and out of the walkable region, so
    # no added piece stands in a column and the walkways go round it
    cols = room_columns(building, room, polygon)
    if cols:
        shrunk = shrunk.difference(unary_union(cols))
    ctx = RoomContext(room=room, polygon=polygon, shrunk=shrunk, segments=segments, doors=doors, windows=windows,
                      columns=cols)
    if walkways:
        ctx.baseline_pairs = [pair for pair in _all_pairs(ctx) if _pair_ok(pair, walkable_region([], ctx), [], ctx)]
    return ctx


# --------------------------------------------------------------------------
# Walkways
# --------------------------------------------------------------------------

def room_columns(building: dict, room: dict, polygon) -> list:
    """The footprints of the drawn columns of the room's level that stand in the room (``building.columns``; pure)."""
    out = []
    for c in building.get("columns") or []:
        if not isinstance(c, dict) or c.get("level_id") != room.get("level_id"):
            continue
        try:
            from wenart.blender import columns as BC

            p = Polygon(BC.footprint_polygon(c))
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        if p.is_valid and p.intersection(polygon).area > 1e-4:
            out.append(p)
    return out


def walkable_region(pieces: list[Piece], ctx: RoomContext):
    """The free floor eroded by 0.45 m: where the centre of a 0.9 m wide walkway can be."""
    free = ctx.polygon
    if ctx.columns:
        free = free.difference(unary_union(ctx.columns))
    if pieces:
        free = free.difference(unary_union([p.polygon() for p in pieces]))
    return free.buffer(-ERODE_M, join_style="mitre")


def _components(region) -> list:
    if region.is_empty:
        return []
    return list(region.geoms) if hasattr(region, "geoms") else [region]


def _component_at(components: list, point) -> Optional[Polygon]:
    pt = Point(point)
    for comp in components:
        if comp.distance(pt) <= POINT_TOL_M:
            return comp
    return None


def _all_pairs(ctx: RoomContext) -> list[tuple]:
    pairs = []
    for i, door in enumerate(ctx.doors):
        for j, other in enumerate(ctx.doors):
            if j > i:
                pairs.append(("door", door.id, "door", other.id))
        for win in ctx.windows:
            pairs.append(("door", door.id, "window", win.id))
    return pairs


def _door(ctx: RoomContext, door_id: str) -> DoorZone:
    return next(d for d in ctx.doors if d.id == door_id)


def _window(ctx: RoomContext, win_id: str) -> WindowZone:
    return next(w for w in ctx.windows if w.id == win_id)


def _window_served(win: WindowZone, pieces: list[Piece]) -> bool:
    return any(p.type in schemas.UNDER_WINDOW_TYPES and p.polygon().intersection(win.band).area > AREA_EPS
               for p in pieces)


def _pair_ok(pair: tuple, region, pieces: list[Piece], ctx: RoomContext) -> bool:
    comps = _components(region)
    start = _component_at(comps, _door(ctx, pair[1]).approach_point)
    if start is None:
        return False
    if pair[2] == "door":
        return start is _component_at([start], _door(ctx, pair[3]).approach_point)
    win = _window(ctx, pair[3])
    if _window_served(win, pieces):
        return True
    return start.distance(Point(win.inner_point)) <= WINDOW_REACH_M


def walkway_failures(pieces: list[Piece], ctx: RoomContext) -> list[tuple]:
    """Baseline walkway pairs that the pieces break."""
    if not ctx.baseline_pairs:
        return []
    region = walkable_region(pieces, ctx)
    return [pair for pair in ctx.baseline_pairs if not _pair_ok(pair, region, pieces, ctx)]


def _pair_points(pair: tuple, ctx: RoomContext) -> tuple[tuple[float, float], tuple[float, float]]:
    a = _door(ctx, pair[1]).approach_point
    b = _door(ctx, pair[3]).approach_point if pair[2] == "door" else _window(ctx, pair[3]).inner_point
    return a, b


def walkway_blame(pieces: list[Piece], ctx: RoomContext) -> tuple[set[int], list[tuple]]:
    """(indices of the pieces that block a walkway, the broken pairs)."""
    failures = walkway_failures(pieces, ctx)
    if not failures:
        return set(), []
    blamed = set()
    for i in range(len(pieces)):
        others = [p for j, p in enumerate(pieces) if j != i]
        if not walkway_failures(others, ctx):
            blamed.add(i)
    if not blamed:
        for pair in failures:
            a, b = _pair_points(pair, ctx)
            corridor = LineString([a, b]).buffer(WALKWAY_M / 2)
            for i, p in enumerate(pieces):
                if p.polygon().intersection(corridor).area > AREA_EPS:
                    blamed.add(i)
    if not blamed and pieces:
        blamed.add(len(pieces) - 1)
    return blamed, failures


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def check_piece(piece: Piece, others: list[Piece], ctx: RoomContext, walkway_blamed: Optional[set] = None) -> dict:
    """The six checks of one piece against the room and the other pieces."""
    poly = piece.polygon()
    other_polys = [o.polygon() for o in others]
    # Containment (1 mm tolerance), not a leftover-area test: a rotated corner tip
    # outside the shrunk polygon has almost no area but is still outside.
    inside = ctx.shrunk.buffer(1e-3, join_style="mitre").contains(poly)
    no_overlap = all(poly.intersection(op).area < AREA_EPS for op in other_polys)
    clearance = True
    if piece.type in schemas.CLEARANCE_TYPES:
        zone = piece.front_zone()
        exempt = schemas.CLEARANCE_EXEMPT.get(piece.type, ())
        clearance = (zone.difference(ctx.polygon.buffer(0.01, join_style="mitre")).area < AREA_EPS
                     and all(zone.intersection(op).area < AREA_EPS
                             for o, op in zip(others, other_polys) if o.type not in exempt))
    doors = True
    for door in ctx.doors:
        if poly.intersection(door.zone).area > AREA_EPS:
            doors = False
        if door.swing is not None and poly.intersection(door.swing).area > AREA_EPS:
            doors = False
    if walkway_blamed and piece.index in walkway_blamed:
        doors = False
    windows = True
    if piece.type not in schemas.UNDER_WINDOW_TYPES:
        for win in ctx.windows:
            if piece.height() > win.sill + 1e-9 and poly.intersection(win.band).area > AREA_EPS:
                windows = False
    wall_contact = True
    if piece.against_wall:
        edge = piece.back_edge()
        pts = [edge.interpolate(t, normalized=True) for t in (0.0, 0.5, 1.0)]
        wall_contact = all(ctx.ring.distance(pt) <= WALL_TOUCH_M for pt in pts)
    return {"inside_room": inside, "no_overlap": no_overlap, "clearance_ok": clearance,
            "doors_free": doors, "windows_free": windows, "wall_contact": wall_contact}


def check_all(pieces: list[Piece], ctx: RoomContext, walkways: bool = True) -> list[dict]:
    """The six checks of every piece. ``walkways=False`` (Milestone 12, the agent's edits): ``doors_free`` is only the
    door strip and swing; the walkways are judged by the group check G11 (doors 0.60 m, main path 0.80 m, use zones
    reached) in the score instead of the 0.9 m erosion with its window rule."""
    for i, p in enumerate(pieces):
        p.index = i
    blamed = walkway_blame(pieces, ctx)[0] if walkways else set()
    return [check_piece(p, [o for o in pieces if o is not p], ctx, blamed) for p in pieces]


_check_all = check_all   # the module function, for code that shadows the name


def obstacle_checks(pieces: list[Piece], ctx: RoomContext) -> list[dict]:
    """``check_all`` with locked obstacles (Milestone 10): a locked piece's drawn-layout failures
    (``Piece.excused``) count as passed; a free piece that stands in a locked piece's front clearance fails
    ``clearance_ok`` (it gives way to the drawn piece)."""
    checks = check_all(pieces, ctx)
    out = []
    for p, c in zip(pieces, checks):
        c = dict(c)
        if p.locked:
            for name in p.excused:
                c[name] = True
        elif _invades(p, [o for o in pieces if o.locked and o is not p]):
            c["clearance_ok"] = False
        out.append(c)
    return out


def drawn_context(ctx: RoomContext, pieces: list[Piece]) -> RoomContext:
    """The room context with only the walkways the drawn ``pieces`` leave intact (a walkway the drawn layout
    already breaks is recorded as ``drawn_layout``, not required of the added pieces)."""
    region = walkable_region(pieces, ctx)
    return dataclasses.replace(ctx, baseline_pairs=[pair for pair in ctx.baseline_pairs
                                                    if _pair_ok(pair, region, pieces, ctx)])


def obstacles_for(pieces: list[Piece], ctx: RoomContext) -> list[Piece]:
    """Copies of the drawn ``pieces`` as locked obstacles whose drawn-layout failures are excused. Milestone 13 (K2):
    a piece that carries a planned box (``drawn_piece`` of a uniformly scaled library model) blocks with that box,
    the one the scene builder makes."""
    out = [dataclasses.replace(p.planned(), locked=True, repairs=[]) for p in pieces]
    for p, c in zip(out, check_all(out, ctx)):
        p.excused = frozenset(failed_checks(c))
    return out


def failed_checks(checks: dict) -> list[str]:
    return [name for name in CHECKS if not checks.get(name, True)]


# --------------------------------------------------------------------------
# Repairs
# --------------------------------------------------------------------------

def _rotation_for_normal(n_in) -> float:
    """Rotation whose back edge (local +Y) faces the wall with inward normal ``n_in``."""
    return G.normalise_angle(math.degrees(math.atan2(-n_in[1], -n_in[0])) - 90.0)


def _snap_to_segment(piece: Piece, ctx: RoomContext, seg_index: int, offset: float = 0.0) -> tuple:
    """(center, rotation) with the back on boundary segment ``seg_index``, slid by ``offset`` along it."""
    a, b = ctx.segments[seg_index]
    n = ctx.segment_normal(seg_index)
    d = _unit((b[0] - a[0], b[1] - a[1]))
    length = G.distance(a, b)
    t = (piece.center[0] - a[0]) * d[0] + (piece.center[1] - a[1]) * d[1] + offset
    half_w = piece.size[0] / 2.0 + SNAP_GAP_M
    if length >= 2 * half_w:
        t = min(max(t, half_w), length - half_w)
    else:
        t = length / 2.0
    foot = (a[0] + d[0] * t, a[1] + d[1] * t)
    # The back edge sits SNAP_GAP_M (2.1 cm) off the wall face: inside the room polygon
    # shrunk by 2 cm (inside_room) and within the 5 cm wall touch (wall_contact).
    depth = piece.size[1] / 2.0 + SNAP_GAP_M
    center = (round(foot[0] + n[0] * depth, 3), round(foot[1] + n[1] * depth, 3))
    return center, _rotation_for_normal(n)


def _snap_inside(piece: Piece, ctx: RoomContext) -> Optional[tuple[float, float]]:
    """Move a free piece towards the room centroid until it lies inside (None when impossible)."""
    cx, cy = ctx.polygon.centroid.x, ctx.polygon.centroid.y
    v = (cx - piece.center[0], cy - piece.center[1])
    if math.hypot(*v) < 1e-9:
        return None
    u = _unit(v)
    for k in range(1, 121):
        c = (round(piece.center[0] + u[0] * 0.05 * k, 3), round(piece.center[1] + u[1] * 0.05 * k, 3))
        test = Piece(piece.type, c, piece.rotation_deg, piece.size, piece.against_wall)
        if test.polygon().difference(ctx.shrunk).area < AREA_EPS:
            return c
    return None


def _candidate_ok(piece: Piece, pieces: list[Piece], ctx: RoomContext, base_failures: set) -> bool:
    """The piece passes its own checks at its current position, invades no other piece's
    front clearance and breaks no walkway that was intact without it."""
    others = [o for o in pieces if o is not piece]
    if failed_checks(check_piece(piece, others, ctx)):
        return False
    if _invades(piece, others):
        return False
    return set(walkway_failures(pieces, ctx)) <= base_failures


def _invades(piece: Piece, others: list[Piece]) -> bool:
    """The piece stands in the front clearance of another piece (a desk's office chair excepted)."""
    poly = piece.polygon()
    for o in others:
        if (o.type in schemas.CLEARANCE_TYPES and piece.type not in schemas.CLEARANCE_EXEMPT.get(o.type, ())
                and poly.intersection(o.front_zone()).area > AREA_EPS):
            return True
    return False


def _try_candidates(piece: Piece, pieces: list[Piece], ctx: RoomContext, candidates: list[tuple]) -> Optional[tuple]:
    """First (center, rotation[, size]) of ``candidates`` at which the piece passes (see _candidate_ok)."""
    original = (piece.center, piece.rotation_deg, piece.size)
    base_failures = set(walkway_failures([o for o in pieces if o is not piece], ctx))
    seen = set()
    for cand in candidates:
        center, rotation = cand[0], cand[1]
        size = cand[2] if len(cand) > 2 else original[2]
        key = (round(center[0], 3), round(center[1], 3), round(rotation, 1), size)
        if key in seen or key == (round(original[0][0], 3), round(original[0][1], 3), round(original[1], 1), original[2]):
            continue
        seen.add(key)
        piece.center, piece.rotation_deg, piece.size = center, rotation, size
        if _candidate_ok(piece, pieces, ctx, base_failures):
            return center, rotation, size
    piece.center, piece.rotation_deg, piece.size = original
    return None


SNAP_SLIDE_M = 1.0       # Milestone 11 snap_to_wall: how far along a wall the piece may slide off a door or window


def _opening_blocked(piece: Piece, ctx: RoomContext) -> bool:
    """The piece stands on a door's approach strip or swing, or (taller than the sill, not a type allowed under a
    window) in a window band."""
    poly = piece.polygon()
    for door in ctx.doors:
        if poly.intersection(door.zone).area > AREA_EPS:
            return True
        if door.swing is not None and poly.intersection(door.swing).area > AREA_EPS:
            return True
    if piece.type not in schemas.UNDER_WINDOW_TYPES:
        for win in ctx.windows:
            if piece.height() > win.sill + 1e-9 and poly.intersection(win.band).area > AREA_EPS:
                return True
    return False


def snap_to_wall(piece: Piece, ctx: RoomContext, seg_index: Optional[int] = None, offset: float = 0.0,
                 max_shift: Optional[float] = None, others: Optional[list[Piece]] = None
                 ) -> Optional[tuple[tuple[float, float], float, int]]:
    """Milestone 11 (docs/milestone11.md §6 "wall snapping"): the position of ``piece`` with its back edge on a wall
    of the room, parallel to it, ``SNAP_GAP_M`` (2 cm) off the wall face, as ``(center, rotation, segment index)``,
    or None.

    What: the boundary segments are tried nearest first (from the back edge's midpoint; only ``seg_index`` when
    given); on each the piece is slid along the wall (first ``offset``, then 10 cm steps up to ``SNAP_SLIDE_M`` both
    ways) until it stands inside the room, off every door's approach strip and swing, and (when taller than the
    sill) off every window band, and off the ``others`` pieces. ``max_shift``: the centre may move at most this far (a
    drawn piece: 0.3 m, §5). Why: the agent's ``move`` edit and the groups' anchors need one deterministic wall snap;
    ``_snap_to_segment`` alone ignores doors and windows. How: pure; the piece itself is not changed."""
    other_polys = [o.polygon() for o in others or []]
    mid = piece.back_edge().interpolate(0.5, normalized=True).coords[0]
    if seg_index is not None:
        order = [seg_index]
    else:
        order = sorted(range(len(ctx.segments)), key=lambda i: (round(G.point_segment_distance(mid, *ctx.segments[i]),
                                                                       6), i))
    steps = [0.0] + [s * k * SLIDE_STEP_M for k in range(1, int(round(SNAP_SLIDE_M / SLIDE_STEP_M)) + 1)
                     for s in (1.0, -1.0)]
    for i in order:
        a, b = ctx.segments[i]
        if G.distance(a, b) < piece.size[0] + 2 * SNAP_GAP_M - 1e-6:
            continue
        for step in steps:
            center, rotation = _snap_to_segment(piece, ctx, i, offset + step)
            if max_shift is not None and G.distance(center, piece.center) > max_shift + 1e-6:
                continue
            probe = dataclasses.replace(piece, center=center, rotation_deg=rotation, repairs=[])
            poly = probe.polygon()
            inside = ctx.shrunk.buffer(1e-3, join_style="mitre").contains(poly)
            if inside and not _opening_blocked(probe, ctx) and all(poly.intersection(o).area < AREA_EPS
                                                                   for o in other_polys):
                return center, rotation, i
    return None


def _contact_segment(piece: Piece, ctx: RoomContext) -> int:
    return ctx.nearest_segment(piece.back_edge().interpolate(0.5, normalized=True).coords[0])


def _slide_offsets() -> list[float]:
    steps = int(round(SLIDE_MAX_M / SLIDE_STEP_M))
    out = []
    for k in range(1, steps + 1):
        out += [k * SLIDE_STEP_M, -k * SLIDE_STEP_M]
    return out


def _slide_candidates(piece: Piece, ctx: RoomContext) -> list[tuple]:
    """Along the wall the piece touches (against_wall) or on a 10 cm grid within 1 m (free)."""
    if piece.against_wall:
        seg = _contact_segment(piece, ctx)
        return [_snap_to_segment(piece, ctx, seg, off) for off in [0.0] + _slide_offsets()]
    offsets = []
    steps = int(round(SHIFT_MAX_M / SLIDE_STEP_M))
    for ix in range(-steps, steps + 1):
        for iy in range(-steps, steps + 1):
            if ix == 0 and iy == 0:
                continue
            dx, dy = ix * SLIDE_STEP_M, iy * SLIDE_STEP_M
            if math.hypot(dx, dy) <= SHIFT_MAX_M + 1e-9:
                offsets.append((dx, dy))
    offsets.sort(key=lambda o: (math.hypot(*o), o))
    out = []
    for rot in (piece.rotation_deg, G.normalise_angle(piece.rotation_deg + 90.0)):
        for dx, dy in offsets:
            out.append(((round(piece.center[0] + dx, 3), round(piece.center[1] + dy, 3)), rot))
    return out


def _relocate_candidates(piece: Piece, ctx: RoomContext) -> list[tuple]:
    """Other walls, nearest first, at every size option from the proposed size down, slid along each."""
    seg = _contact_segment(piece, ctx)
    order = sorted((i for i in range(len(ctx.segments)) if i != seg),
                   key=lambda i: G.point_segment_distance(piece.center, *ctx.segments[i]))
    proposed = tuple(piece.proposed.get("size", piece.size))
    options = [s for s in schemas.SIZE_OPTIONS.get(piece.type, [proposed]) if s[0] * s[1] <= proposed[0] * proposed[1] + 1e-9]
    sizes = sorted(set(options or [proposed]), key=lambda s: -s[0] * s[1])
    out = []
    for i in order:
        for size in sizes:
            probe = Piece(piece.type, piece.center, piece.rotation_deg, size, True)
            for off in [0.0] + _slide_offsets():
                center, rotation = _snap_to_segment(probe, ctx, i, off)
                out.append((center, rotation, size))
    return out


@dataclass
class PlacementResult:
    pieces: list[Piece]
    checks: list[dict]
    dropped: list[dict]
    log: list[dict]
    iterations: int
    anchor_first: bool = False

    @property
    def all_ok(self) -> bool:
        return all(not failed_checks(c) for c in self.checks)

    def to_dict(self) -> dict:
        return {"pieces": [dict(p.to_dict(), checks=c) for p, c in zip(self.pieces, self.checks)],
                "dropped": list(self.dropped), "log": list(self.log), "iterations": self.iterations,
                "anchor_first": self.anchor_first}


def _log(log: list, iteration: int, piece: Piece, step: str, before: dict, failed: list[str], ok: bool,
         note: str = "") -> dict:
    entry = {"iteration": iteration, "piece": piece.proposal_index, "type": piece.type, "step": step,
             "before": before, "after": piece.state(), "failed": failed, "ok": ok}
    if note:
        entry["note"] = note
    log.append(entry)
    piece.repairs.append({k: v for k, v in entry.items() if k != "piece"})
    return entry


def place(proposal: list[dict], ctx: RoomContext, max_iterations: int = MAX_ITERATIONS,
          obstacles: Optional[list[Piece]] = None) -> PlacementResult:
    """Check and repair a proposal (list of schema-shaped piece dicts) in ``ctx``.
    If the proposal names the room's anchor piece and the first attempt dropped
    it, the anchor is placed alone and locked and the rest is placed around it.

    Milestone 10: ``obstacles`` (the drawn pieces of a room being completed) are
    locked around the proposal (see the module docstring); the result lists only
    the proposal's pieces."""
    strict = obstacles is not None
    fixed: list[Piece] = []
    if strict:
        fixed = obstacles_for(obstacles, ctx)
        ctx = drawn_context(ctx, fixed)
    result = _place(proposal, ctx, max_iterations, locked=list(fixed), strict=strict)
    anchors = set(schemas.ANCHOR_TYPES.get(ctx.room.get("room_type", ""), ()))
    first = next((i for i, item in enumerate(proposal) if item["type"] in anchors), None)
    if first is None or any(p.type in anchors for p in result.pieces):
        return _without(result, fixed)
    alone = _place([proposal[first]], ctx, max_iterations, locked=list(fixed), strict=strict)
    placed = [p for p in alone.pieces if not any(p is f for f in fixed)]
    if not placed:
        return _without(result, fixed)                         # the anchor does not fit the room on its own
    anchor = placed[0]
    anchor.locked = True
    anchor.proposal_index = first
    for entry in alone.log:
        entry["piece"] = first
    rest = [item for i, item in enumerate(proposal) if i != first]
    retry = _place(rest, ctx, max_iterations, locked=list(fixed) + [anchor],
                   proposal_indices=[i for i in range(len(proposal)) if i != first], strict=strict)
    if not any(p.type in anchors for p in retry.pieces):      # cannot happen (locked), kept as a guard
        return _without(result, fixed)
    marker = {"iteration": alone.iterations, "piece": first, "type": anchor.type, "step": "anchor_first",
              "before": dict(anchor.proposed), "after": anchor.state(), "failed": [], "ok": True,
              "note": "the anchor was dropped in the first attempt; placed alone first, the other pieces give way"}
    anchor.repairs.append({k: v for k, v in marker.items() if k != "piece"})
    retry.log = alone.log + [marker] + retry.log
    retry.iterations += alone.iterations
    retry.anchor_first = True
    return _without(retry, fixed)


def _without(result: PlacementResult, fixed: list[Piece]) -> PlacementResult:
    """The result without the locked obstacles (Milestone 10)."""
    if not fixed:
        return result
    keep = [i for i, p in enumerate(result.pieces) if not any(p is f for f in fixed)]
    result.pieces = [result.pieces[i] for i in keep]
    result.checks = [result.checks[i] for i in keep]
    return result


def _place(proposal: list[dict], ctx: RoomContext, max_iterations: int = MAX_ITERATIONS,
           locked: Optional[list[Piece]] = None, proposal_indices: Optional[list[int]] = None,
           strict: bool = False) -> PlacementResult:
    """One placement attempt; ``locked`` pieces are already placed and never repaired or
    dropped; ``proposal_indices`` are the items' positions in the original proposal;
    ``strict`` (Milestone 10, obstacles): the checks of ``obstacle_checks``."""
    log: list[dict] = []
    indices = proposal_indices or list(range(len(proposal)))
    pieces = list(locked or []) + [Piece.from_proposal(item, i, log) for i, item in zip(indices, proposal)]
    dropped: list[dict] = []
    iterations = 0

    def check_all(items: list[Piece], room: RoomContext) -> list[dict]:   # shadows the module function here
        return obstacle_checks(items, room) if strict else _check_all(items, room)

    def drop(piece: Piece, failed: list[str], reason: str, count: bool) -> None:
        nonlocal iterations
        if count:
            iterations += 1
        before = piece.state()
        pieces.remove(piece)
        entry = _log(log, iterations, piece, "drop", before, failed, True, reason)
        dropped.append({"type": piece.type, "proposed": piece.proposed, "last": before, "failed": failed,
                        "reason": reason, "repairs": list(piece.repairs), "log_entry": entry})

    def own_ok(piece: Piece) -> bool:
        return not failed_checks(check_all(pieces, ctx)[piece.index])

    anchors = set(schemas.ANCHOR_TYPES.get(ctx.room.get("room_type", ""), ()))
    budget = max_iterations
    anchor_budget_given = False

    def is_anchor(piece: Piece) -> bool:
        return piece.type in anchors

    def give_way(failing: list[int], checks: list[dict], reason: str) -> bool:
        """Only locked pieces fail: drop the last free piece that sits on a failing
        locked piece or its front clearance (else the last free piece)."""
        free = [p for p in pieces if not p.locked]
        if not free:
            return False
        blockers = [pieces[i] for i in failing if pieces[i].locked]
        zones = unary_union([p.polygon() for p in blockers]
                            + [p.front_zone() for p in blockers if p.type in schemas.CLEARANCE_TYPES])
        culprit = next((p for p in reversed(free) if p.polygon().intersection(zones).area > AREA_EPS), free[-1])
        drop(culprit, failed_checks(checks[culprit.index]), reason, False)
        return True

    while True:
        checks = check_all(pieces, ctx)
        failing = [i for i, c in enumerate(checks) if failed_checks(c)]
        if not failing:
            break
        repairable = [i for i in failing if not pieces[i].locked]
        if not repairable:
            if not give_way(failing, checks, "gives way to the anchor"):
                break
            continue
        if iterations >= budget:
            # The room's anchor piece (bed, sofa, ...) goes last: at the cap the other
            # failing pieces are dropped, and the anchor gets one fresh repair budget of
            # its own before it is dropped too.
            for i in reversed(repairable):
                if not is_anchor(pieces[i]):
                    drop(pieces[i], failed_checks(checks[i]), "iteration cap", False)
            still = [i for i, c in enumerate(check_all(pieces, ctx)) if failed_checks(c) and not pieces[i].locked]
            if still and not anchor_budget_given:
                anchor_budget_given = True
                budget = iterations + max_iterations
                continue
            checks = check_all(pieces, ctx)
            for i in reversed([i for i, c in enumerate(checks) if failed_checks(c) and not pieces[i].locked]):
                drop(pieces[i], failed_checks(checks[i]), "iteration cap (anchor still failing alone)", False)
            while True:                                        # a locked anchor never goes: the rest does
                checks = check_all(pieces, ctx)
                failing = [i for i, c in enumerate(checks) if failed_checks(c)]
                if not failing or not give_way(failing, checks, "gives way to the anchor (iteration cap)"):
                    break
            break
        # Repair the last failing non-anchor piece; the anchor itself only when nothing else fails.
        non_anchor = [i for i in repairable if not is_anchor(pieces[i])]
        piece = pieces[(non_anchor or repairable)[-1]]
        failed = failed_checks(checks[piece.index])
        before = piece.state()
        if piece.stage == 0:                                   # snap
            piece.stage = 1
            target = None
            if piece.against_wall:
                target = _snap_to_segment(piece, ctx, _contact_segment(piece, ctx))
            elif "inside_room" in failed:
                c = _snap_inside(piece, ctx)
                target = (c, piece.rotation_deg) if c else None
            if target is None or (target[0] == piece.center and abs(target[1] - piece.rotation_deg) < 1e-6):
                continue                                       # nothing to snap: not an attempt
            iterations += 1
            piece.center, piece.rotation_deg = target
            _log(log, iterations, piece, "snap", before, failed, own_ok(piece))
        elif piece.stage == 1:                                 # slide
            piece.stage = 2
            iterations += 1
            found = _try_candidates(piece, pieces, ctx, _slide_candidates(piece, ctx))
            _log(log, iterations, piece, "slide", before, failed, found is not None,
                 "" if found else "no free position on this wall" if piece.against_wall else "no free position within 1 m")
        elif piece.stage == 2:                                 # shrink, then slide again
            smaller = schemas.smaller_size(piece.type, piece.size)
            if smaller is None:
                piece.stage = 3 if piece.against_wall else 4
                continue
            iterations += 1
            piece.size = smaller
            if piece.against_wall:
                piece.center, piece.rotation_deg = _snap_to_segment(piece, ctx, _contact_segment(piece, ctx))
            piece.stage = 1
            _log(log, iterations, piece, "shrink", before, failed, own_ok(piece))
        elif piece.stage == 3:                                 # relocate to another wall
            piece.stage = 4
            iterations += 1
            found = _try_candidates(piece, pieces, ctx, _relocate_candidates(piece, ctx))
            _log(log, iterations, piece, "relocate", before, failed, found is not None,
                 "" if found else "no free wall")
        else:
            drop(piece, failed, "no repair left", True)
    checks = check_all(pieces, ctx)
    return PlacementResult(pieces=pieces, checks=checks, dropped=dropped, log=log, iterations=iterations)


# --------------------------------------------------------------------------
# Milestone 10: drawn pieces changed by AI (anchored; shrink, then revert)
# --------------------------------------------------------------------------

@dataclass
class ChangeRequest:
    """An agreed change of drawn piece ``index``: the new type and size, placed at ``anchor``."""
    index: int
    type: str
    size: tuple[float, float]
    anchor: dict                                   # {"kind": "centre" | "back_edge", "point": [x, y], ...}
    chaise_sides: tuple = ("right", "left")        # sofa_corner: the sides tried in this order
    footprint_only: bool = False                   # an unverified drawn piece: only the type changes
    transposed: bool = False                       # a piece without a front drawn along its other axis


@dataclass
class ChangeResult:
    index: int
    applied: bool
    piece: Piece                                   # the final piece (the drawn one when reverted)
    steps: list[dict] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> dict:
        return {"index": self.index, "applied": self.applied, "final": self.piece.state(),
                "type": self.piece.type, "chaise_side": self.piece.chaise_side, "steps": list(self.steps),
                "reason": self.reason}


def _changed_piece(drawn: Piece, req: ChangeRequest, size, side: Optional[str]) -> Piece:
    if req.footprint_only:
        center, size = drawn.center, drawn.size
    else:
        center = anchored_center(req.anchor, drawn.rotation_deg, size)
    shape = {}
    if req.type == "sofa_corner":                  # a drawn corner sofa keeps its seat; a new one gets the defaults
        shape = {"shape": "L", "chaise_side": side, "chaise_depth": float(size[1]),
                 "seat_depth": drawn.seat_depth or schemas.L_SEAT_DEPTH_M,
                 "chaise_width": drawn.chaise_width or schemas.L_CHAISE_WIDTH_M}
    return Piece(type=req.type, center=center, rotation_deg=drawn.rotation_deg, size=(float(size[0]), float(size[1])),
                 against_wall=drawn.against_wall, index=drawn.index, **shape)


def _change_candidates(drawn: Piece, req: ChangeRequest) -> list[tuple[str, tuple, Optional[str]]]:
    """(step, size, chaise side) in the order tried: the agreed size, then each next smaller option."""
    sides = tuple(req.chaise_sides) if req.type == "sofa_corner" else (None,)
    if req.footprint_only:
        return [("place", drawn.size, s) for s in sides]
    out, size, step = [], tuple(req.size), "place"
    while size is not None:
        out += [(step, (size[1], size[0]) if req.transposed else size, s) for s in sides]
        size, step = schemas.smaller_size(req.type, size), "shrink"
    return out


def amounts(i: int, pieces: list[Piece], ctx: RoomContext) -> dict[str, float]:
    """How far piece ``i`` breaks each check, as areas in m² (code review #17): outside the room polygon, overlap
    with each other piece, on each door strip and swing, in each window band (when taller than its sill), its front
    clearance outside the room or under another piece, and in each other piece's front clearance. The keys name
    the check and the other piece / opening, so a changed piece is compared pair by pair with its drawn version."""
    p = pieces[i]
    poly = p.polygon()
    out = {"outside": poly.difference(ctx.polygon).area}
    for j, o in enumerate(pieces):
        if j == i:
            continue
        out[f"overlap:{j}"] = poly.intersection(o.polygon()).area
        if o.type in schemas.CLEARANCE_TYPES and p.type not in schemas.CLEARANCE_EXEMPT.get(o.type, ()):
            out[f"in_clearance:{j}"] = poly.intersection(o.front_zone()).area
    for door in ctx.doors:
        out[f"door:{door.id}"] = poly.intersection(door.zone).area
        if door.swing is not None and not door.swing.is_empty:
            out[f"swing:{door.id}"] = poly.intersection(door.swing).area
    if p.type not in schemas.UNDER_WINDOW_TYPES:
        for win in ctx.windows:
            out[f"window:{win.id}"] = poly.intersection(win.band).area if p.height() > win.sill + 1e-9 else 0.0
    if p.type in schemas.CLEARANCE_TYPES:
        zone = p.front_zone()
        exempt = schemas.CLEARANCE_EXEMPT.get(p.type, ())
        out["clearance_outside"] = zone.difference(ctx.polygon.buffer(0.01, join_style="mitre")).area
        for j, o in enumerate(pieces):
            if j != i and o.type not in exempt:
                out[f"clearance:{j}"] = zone.intersection(o.polygon()).area
    return out


def place_changes(drawn: list[Piece], requests: list[ChangeRequest],
                  ctx: RoomContext) -> tuple[list[Piece], list[ChangeResult], dict]:
    """Place the changed drawn pieces at their anchors (§2.5), in the order of ``requests``.

    ``drawn`` are all drawn floor pieces of the room in their drawn footprints (``drawn_piece``, against-wall
    pieces flagged). Each request tries its size, then each next smaller option (``shrink``), every chaise side
    of a corner sofa; a candidate is taken when it fails no check its drawn version passes, makes no other piece
    fail a check it passed before, breaks no walkway, and breaks no check by more than its drawn version does
    (``amounts``: a drawn failure is excused only up to its drawn area, never by its name alone; code review
    #17); else the piece stays as drawn (``revert``).
    Returns the final pieces (drawn order), one result per request and the drawn-layout baseline
    ``{"pieces": [failed checks per drawn piece], "walkways": [broken pairs]}``.
    """
    current = list(drawn)
    base = [set(failed_checks(c)) for c in check_all(current, ctx)]
    baseline = {"pieces": [sorted(b) for b in base], "walkways": [list(p) for p in walkway_failures(current, ctx)]}
    results: list[ChangeResult] = []
    for req in requests:
        i = req.index
        original = current[i]
        before = [set(failed_checks(c)) for c in check_all(current, ctx)]
        before_walk = set(walkway_failures(current, ctx))
        before_amounts = amounts(i, current, ctx)
        result = ChangeResult(i, False, original)
        for step, size, side in _change_candidates(original, req):
            cand = _changed_piece(original, req, size, side)
            trial = list(current)
            trial[i] = cand
            checks = [set(failed_checks(c)) for c in check_all(trial, ctx)]
            own = sorted(checks[i] - base[i])
            others = sorted({f"{trial[j].type} #{j}: {name}" for j in range(len(trial)) if j != i
                             for name in checks[j] - before[j]})
            walks = sorted(f"{p[1]} - {p[3]}" for p in set(walkway_failures(trial, ctx)) - before_walk)
            grown = sorted(k for k, v in amounts(i, trial, ctx).items() if v > before_amounts.get(k, 0.0) + AREA_EPS)
            ok = not own and not others and not walks and not grown
            entry = {"step": step, "type": req.type, "size": [cand.size[0], cand.size[1]],
                     "center": [round(cand.center[0], 3), round(cand.center[1], 3)], "ok": ok,
                     "failed": own, "others": others, "walkways": walks, "grown": grown}
            if side:
                entry["chaise_side"] = side
            result.steps.append(entry)
            if ok:
                current[i] = cand
                result.applied, result.piece = True, cand
                break
        if not result.applied:
            last = result.steps[-1] if result.steps else {}
            why = ", ".join(last.get("failed", []) + last.get("others", []) + last.get("walkways", [])
                            + [f"more {k} than drawn" for k in last.get("grown", [])])
            result.reason = f"no size fits at the anchor ({why or 'no candidate'}): drawn type and size kept"
            result.steps.append({"step": "revert", "type": original.type,
                                 "size": [original.size[0], original.size[1]],
                                 "center": [round(original.center[0], 3), round(original.center[1], 3)], "ok": True,
                                 "failed": [], "others": [], "walkways": [], "grown": []})
        results.append(result)
    return current, results, baseline
