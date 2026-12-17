"""Architectural-sense checks of a reading (RC14; 6 Nov 2026, Milestone 14 R6, the code half of the critic).

What: ``findings(out_dir)`` reads a pipeline output (``building.json``, ``sheets.json`` and the texts of each level's
drawing) and returns the findings an architect sees at a glance, each shaped like ``wenart.reading_check._finding``
(``check: "RC14"``, ``name``, ``severity``, ``level_id``, ``message``) plus ``rule``, ``place`` ([x, y] building
metres or None), ``element_ids`` and ``advisory: true``. The rules (``RULES``), each a pure function on the building
dict (and the level texts where it needs them):

1. ``room_type_area``: a room whose type is implausible for its area (``AREA_RANGES``: a 16 m2 lift);
2. ``label_names_larger_face``: a small room's label is the only name of a face several times that room's size
   (``LARGER_FACE_FACTOR``): a fire lobby's label naming the car park around it;
3. ``frame_walls_and_paper_rooms``: walls on the level region's box edges covering most of its perimeter with no
   opening and no wall ending on them (the sheet frame read as walls) and rooms enclosed by those walls or covering
   most of the box with other rooms' labels in them (a room of paper);
4. ``unread_walls``: a level with many room labels and few walls, or most labels outside every room;
5. ``circulation``: a level no stair reaches from its neighbour, a room with no door or opening, a group of rooms
   (a flat) with no door to a stair, a hall or the outside;
6. ``label_vocabulary``: a room label holding a notation phrase (a footprint line, a services wall, a level mark, an
   axis, a number with a unit, a drawing title, a floor's name).

Round 2 (6 Nov 2026; the classes of the user's 3-4 Nov corrections the first six rules missed, measured on the readings
made before those corrections; every distance compared with a reach gets ``EPS`` of slack):

7. ``facade_recess`` (C0003, C0023, C0037): small unnamed rooms with no door, reached only through unclassified gaps,
   one of them the mouth in the facade, with a named room's window looking in or the mouth as wide as the room;
8. ``false_stair`` (C0007): a stair in a wet room or a kitchen, too small, or with many flights in a small box;
9. ``stair_stacking`` (C0009, C0010): the one core stair of two neighbouring floors more than a metre apart;
10. ``mirror_twins`` (C0004, C0018): twin rooms about the reading's own mirror axis that differ in type, in area, or
    of which one cannot be entered;
11. ``wall_across_passage`` (C0051, C0053): an unclassified gap between a hall and a room with no door symbol;
12. ``wall_mass`` (C0020): a face under 0.6 m2 typed hall or unknown.

13 Nov 2026: 13. ``narrow_landing``: the landing split off a stair core (``wenart.ingest.twins.split_core_landings``)
narrower than a landing needs, kept as its own room because a drawn way in opens into it (``narrow_landing`` on the
room).

23 Nov 2026 (the stairs round, UL376): 23. ``storey_stair_risers``: two storeys next to each other whose step no stair of
the lower one can climb at 0.15-0.19 m a riser (``levels.model.storey_stairs``).

Every finding is advisory: ``wenart.reading_check.check`` counts it under ``counts["advisory"]``, never in the
verdict. Each rule's precision was judged one finding at a time on the readings of the 20 real and 21 synthetic
projects (``models/sense_trust.json``, with every judgement and its reason); a rule below ``TRUST_MIN`` writes its
findings with severity ``info`` (``apply_trust``). The tables were tuned on those same readings (6 Nov 2026: a tight
region box is no frame, a drawn area text that agrees is no error, service rooms need no drawn door ...; each tuning is
commented where it is made), so the judged precision is in-sample.

Why: the user (4 Nov 2026): "some AI or something else to give the feedbacks by itself instead of me at some point".
Many of the user's corrections were things an architect sees at a glance: a lift the size of a bedroom, a fire lobby
the size of the car park, the sheet frame read as four walls and a 440 m2 room named from the sheet's area text, floors
whose hatch-drawn walls were mostly not read. Code checks with clear rules raise these classes without the user.

How: room types come from the reading's own ``room_type``, refined by the label's words where the schema type is
coarse (a ``shaft`` may be a lift, a light well or a void; a ``hall`` may be a fire lobby; ``storage`` may be a
shelter or a water tank; ``sense_type``); the region box is the level page's ``region_box`` mapped by its
``transform_to_building``; an opening belongs to a room when its wall touches the room polygon within half the wall
thickness (``ROOM_REACH_M`` added); stairs are rooms of type stair and stair pieces of furniture. No AI, no pod.
``python -m wenart.reading_check sense check --out DIR`` prints the findings; ``sense trust --judged FILE --write``
writes the trust file from a judged calibration.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import math
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from wenart import building as B

CHECK = "RC14"
NAME = "architectural sense"
RULES = {
    "room_type_area": "a room type implausible for its area",
    "label_names_larger_face": "a small room's label names a much larger face",
    "frame_walls_and_paper_rooms": "the sheet frame read as walls, a room of paper",
    "unread_walls": "a level whose walls are mostly unread",
    "circulation": "a level, a room or a flat that cannot be reached",
    "label_vocabulary": "a notation phrase in a room name",
    # 6 Nov 2026, round 2
    "facade_recess": "a facade recess closed into rooms",
    "false_stair": "a stair where no stair can be",
    "stair_stacking": "the core stairs of two floors off each other",
    "mirror_twins": "the two halves of a mirrored plan read differently",
    "wall_across_passage": "a wall across a drawn passage",
    "wall_mass": "a face of wall mass read as a room",
    # 6 Nov 2026 (real21, lesson UL331; user: "all floors needs to be done"): what a drawing leaves out
    "no_windows": "a building with no window, or none of its windows drawn, or drawn windows not read",
    "room_without_window": "a habitable room on an outer wall or a light well with no window",
    "storeys_missing": "a single-storey reading of a building whose evidence says more storeys",
    # 6 Nov 2026 (user: "Make sense of the building"): one coherence check over the whole building
    "light_well_room": "a light well read as a room",
    "well_type": "a light well that is an air shaft by its size or its drawn word, or a room a word drawn in it names",
    "party_wall_openings": "a facade marked attached (a party wall) that carries windows or doors",
    "core_continuity": "a lift core that does not continue through the storeys",
    # round G2 (G2-5, 1 Dec 2026): two openings read on one stretch of a wall
    "openings_overlap": "two openings of one wall that cover the same stretch",
    "no_entrance": "a building without an entrance from outside",
    # 12 Nov 2026 (the architect's audit of 8 buildings): the common core
    "stair_missing": "a storey of a building of several flats or storeys with no stair rising from it",
    "lift_doors": "a lift with no landing door onto the common hall, or an opening into a flat's room",
    "core_gap": "an unclassified gap between a flat's room and the common core",
    "core_door": "a door from a flat's wet room or bedroom straight into the common core",
    "window_on_interior": "a window on a stretch of wall with rooms on both sides (R14 D3)",
    "exterior_between_rooms": "a wall flagged exterior whose faces show rooms on both sides (R14 D1)",
    # 13 Nov 2026
    "narrow_landing": "a landing in front of a stair narrower than a landing needs",
    # 20 Nov 2026 (R09-1): the shell
    "twin_notch": "a notch in a storey's outline where its mirror half or the storeys above and below are built",
    "slab_cover": "a room the storey above does not cover",
    "terrace_support": "a terrace standing on no built storey",
    "door_to_air": "a door in an outer wall above the ground with no balcony, terrace or room behind it",
    "wall_in_wall": "a wall lying inside the band of thicker parallel walls (a line inside a wall read as a wall)",
    # 22 Nov 2026 (the user's "build S2 and double-wall rule")
    "stair_edge_wall": "a thin wall along a flight's side with no room of its own behind the flight (its open side)",
    "double_leaf_walls": "a facade's two leaves read as two walls, or an empty gap outside a facade facing its opening",
    # 22 Nov 2026 (the user's "build the open-passage rule", UL363)
    "open_passage": "a doorless gap with nothing drawn in it left at door height: a wet room's only way in, or walled",
    # 22 Nov 2026 (the user's C0089, "yes start C0089", UL365)
    "unnamed_exit": "an outer door with no swing, door block or door tag drawn, the only door of a face no label names",
    # 23 Nov 2026 (the stairs round, UL376)
    "storey_stair_risers": "a storey whose height no stair of the storey under it can climb",
}
TRUST_PATH = Path(__file__).resolve().parent / "models" / "sense_trust.json"
TRUST_MIN = 0.7                # a rule judged right on less than this share of its findings writes them as info
# 6 Nov 2026, round 2 (the calibration found a door 0.15000000000000036 m from its room miss a reach of
# 0.15000000000000002): every distance compared with a reach or a tolerance gets this much slack
EPS = 1e-6
SMALL_SAMPLE = 5               # a rule judged on fewer findings is marked small_sample in the trust file (reported)

# ------------------------------------------------------------------------------------------- 1. room type and area
# The room types' plausible areas (``AREA_RANGES``: sense type -> (min m2, max m2, reason)) and the words that
# refine the schema's coarse room types (``SENSE_WORDS``) are the reader's tables since 6 Nov 2026
# (``wenart.ingest.generic.labels``; reader target 5: a small room's label never names a much larger face), imported
# here so the reader and the checker judge a room by one table. A room under half the minimum or over twice the
# maximum is a major finding, between that and the range a minor one.
from wenart.ingest.generic.labels import AREA_RANGES, SENSE_WORDS, SENSE_RE as _SENSE_RE  # noqa: E402, F401
MAJOR_FACTOR = 2.0            # over this times the maximum, or under the minimum divided by it: major
AREA_TEXT_AGREES = 0.10       # a drawn area text within this share of the face: the drawing itself gives that room
                              # that size, so the reading follows its drawing (6 Nov 2026 calibration: a 43.5 m2
                              # bedroom drawn with its 43.5 m2 text is no reading error)
BATH_WORDS_RE = re.compile(r"(?<![a-z])(?:banyo|bath)")
# The schema types the ranges apply to (``B.ROOM_TYPES``); other, unknown, balcony, dining and prayer have no range.
TYPE_SENSE = {"lift": "lift", "shaft": "shaft", "wc": "wc", "bathroom": "bathroom", "storage": "storage",
              "stair": "stair", "kitchen": "kitchen", "bedroom": "bedroom", "living": "living", "hall": "hall",
              "garage": "garage", "technical": "technical"}

# ----------------------------------------------------------------------------------- 2. a label naming a larger face
SMALL_TYPES = ("lift", "shaft", "wc", "bathroom", "shower", "closet", "fire_lobby", "stair", "technical")
LARGER_FACE_FACTOR = 2.0      # a small room's face over this many times its type's maximum is a larger space it
                              # names (rule 1's major bound: rule 2 takes those rooms, saying more about them)
TEXT_IN_FACE_M = 0.05         # a text this far inside the face still counts as standing in it
# numbered parking bays ('OTO 1', 'P 12', 'PARK-3') show a car park around them
PARKING_BAY_RE = re.compile(r"^\s*(?:oto|park|p)\s*[-.]?\s*\d{1,3}\s*$")

# ------------------------------------------------------------------------------------- 3. frame walls, paper rooms
FRAME_TOL_M = 0.10            # a wall's outer face this close to the region box's edge lies on it
FRAME_SHARE_MIN = 0.60        # frame walls covering this share of the box perimeter: the sheet frame read as walls
PAPER_ROOM_SHARE = 0.70       # a room covering more than this share of the region box is the sheet, not a room
PAPER_ENCLOSED_SHARE = 0.60   # a room with this share of its outline on frame walls is enclosed by the frame
FRAME_REACH_M = 0.15          # a room's outline this far beyond a frame wall's half thickness runs along it
# 6 Nov 2026 (calibration on 41 readings): a region box cut tight around a building puts its real outer walls on the
# box edges too (real02, the synthetic plans: 99 % of the perimeter). Real outer walls carry windows and doors and
# the inner walls end on them; a sheet frame has no opening and no wall ends on it (real19: 0 openings, 0 or 1 of 80
# walls). So the edge walls are a frame only with at most FRAME_OPENINGS_MAX openings and FRAME_JOINS_MAX joins.
FRAME_OPENINGS_MAX = 0        # openings on the edge walls of a frame
FRAME_JOINS_MAX = 2           # other walls with an end on the edge walls of a frame
JOIN_REACH_M = 0.30           # a wall end this close to an edge wall's centre line ends on it
# 6 Nov 2026 (calibration: synthetic-21's 83 m2 roof terrace fills 77 % of a tight box): a room covering most of
# the box is paper only when the labels of other rooms stand in it (real15: 24 labels in one 1257 m2 'Mutfak')
PAPER_LABELS_MIN = 2          # other room labels inside a room covering most of the box

# ------------------------------------------------------------------------------------------------ 4. unread walls
LABELS_MIN = 5                # more labels than this before the counts mean anything
OUTSIDE_SHARE_MAX = 1.0 / 3.0  # more than this share of the labels outside every room: the walls around them unread
LABEL_MERGE_M = 0.8           # label texts closer than this are one label (a name written on two lines)
# 6 Nov 2026 (calibration: real17's ground floor, 49 walls read, has its buried water tank and its entrance named
# outside the building): with at least WALLS_PER_LABEL walls a label the reading's walls do not surround (their hull,
# HULL_GROW_M wider) is a site note, not a room the walls missed. A floor read well has 3 to 6 wall pieces per room.
WALLS_PER_LABEL = 3
HULL_GROW_M = 0.5

# -------------------------------------------------------------------------------------------------- 5. circulation
STAIR_REACH_M = 1.5           # the stairs of two neighbouring levels this close in plan are one stair
ROOM_REACH_M = 0.10           # an opening belongs to a room whose polygon is this close beyond its wall's half
                              # thickness (crossdoc.ROOM_OPENING_REACH_M)
# 6 Nov 2026 (calibration): only the rooms people use every day must show a door: the dwelling rooms, the baths, the
# halls, the stairs, a lift and a garage. Service rooms (storage, technical rooms, shelters, water tanks, shafts,
# light wells) are often drawn without their door on basement and service plans (real16's shelters and technical rooms:
# no door drawn) and a room the reading could not type may be a light well (real21's AYDINLIK) or a stair core.
DOOR_TYPES = ("living", "bedroom", "kitchen", "bathroom", "shower", "wc", "hall", "fire_lobby", "stair", "lift",
              "garage")
NO_DOOR_AREA_M2 = 1.0         # no face under this needs a door (a riser, a column casing, a sliver between two walls)
ENTRANCE_LEVEL_M = 1.6        # an outer door on a level this close to the ground (0.0) is an entrance
STAIR_PIECE_REACH_M = 0.5     # a stair piece this close to a room belongs to it (the flat's own stair)
UNTYPED_CORE_M2 = 6.0         # an untyped room this large in a group with no way in is named as its likely hall

# ---------------------------------------------------------------------------------------------- 6. label vocabulary
# 6 Nov 2026: the notation phrases a reading glued to room names. The table is the reader's
# (``wenart.ingest.generic.labels.NOTATION_PHRASES``, reader target 3 of 6 Nov 2026: the reader splits them off a label
# line before naming), imported here so the reader and the checker share one table; the title words are
# ``wenart.sheets.titles``, the area and flat notes ``labels.is_annotation``, the level words ``wenart.sheets.levels``.
from wenart.ingest.generic.labels import NOTATION_PHRASES, NOTATION_RE as _NOTATION_RE  # noqa: E402, F401

# ------------------------------------------------------------------------- round 2 (6 Nov 2026): the user's past fixes
# The classes of the user's 3-4 Nov corrections the first six rules missed (the independent recall measure: 7 of 24).
# 7. facade_recess (C0003, C0023, C0037): a recess of the facade closed into small unnamed rooms by a wall drawn across
#    its mouth; open air the model makes a room
RECESS_AREA_M2 = 7.0          # a recess room is smaller than this (real10's two recess rooms: 6.23 and 2.03 m2)
RECESS_MIN_AREA_M2 = 1.0      # ... and larger than this (a smaller face is wall mass, rule 12)
RECESS_MOUTH_SHARE = 0.6      # a gap in the outer wall this wide against the room's side there is the recess's mouth
RECESS_FACADE_M = 1.0         # a mouth opening onto no room this close to the level's outline opens onto the facade
                              # (calibration: real10 draws its facade with a second line 0.5 m out; a gap of the core
                              # onto unread space deep inside the plan is no mouth)
                              # (the user, C0037: "reached only through a facade gap as wide as itself")
# 8. false_stair (C0007): a tile grid read as a stair in a bathroom or a kitchen
FALSE_STAIR_ROOMS = ("bathroom", "wc", "shower", "kitchen")   # no stair stands in a wet room or a kitchen
STAIR_MIN_AREA_M2 = 1.8       # the smallest stair (a spiral of 1.3 m across, a straight flight 0.7 x 2.6 m)
STAIR_MIN_TREADS = 8          # a storey needs 14 to 20 risers; under this many tread lines, with another sign, no stair
# a stair read with GRID_FLIGHTS_MIN flights or more and less footprint than FLIGHT_MIN_AREA_M2 per flight is a grid of
# lines (real09's kitchen tiles: 8 'flights' of 5 lines in 2.67 m2; no stair of the current readings has 3 flights);
# the reader's rule since 12 Nov 2026 (``wenart.ingest.generic.symbols``), imported so both judge by one rule
from wenart.ingest.generic.symbols import FLIGHT_MIN_AREA_M2, GRID_FLIGHTS_MIN  # noqa: E402
# 9. stair_stacking (C0009, C0010): the core stair of one floor off the one below
STACK_OFFSET_M = 1.0          # one core stair on each of two neighbouring floors further apart than this in plan
                              # (the gap between their footprints: calibration, 6 Nov 2026: real13 and real19 read a
                              # different flight of the same U stair on each floor, centres 1.7 to 3.6 m apart, the
                              # footprints overlapping)
# 10. mirror_twins (C0004, C0018): the two halves of a mirrored plan read differently
TWIN_AREA_SHARE = 0.25        # twin rooms differing in area by more than this share of the larger one
TWIN_IOU_MIN = 0.5            # a room and the mirror image of another overlapping this much are twins
TWIN_MIN_AREA_M2 = 1.0        # rooms smaller than this are not paired about an axis (slivers, risers)
TWIN_IMAGE_READ_SHARE = 0.8   # a room's mirror image this much covered by other rooms: the other half is read there
TWIN_REGION_GROW_M = 1.0      # about the reading's own axis, only rooms within its twins' box (this much wider)
CORE_TYPES = ("lift", "stair", "shaft", "fire_lobby", "light_well", "technical")   # the user, C0027: "the core stays
                              # out of every mirror fix": a building's one lift or stair has no twin
# 6 Nov 2026 (calibration): an axis searched from the walls' own symmetry (as the round-2 request allowed) paired a
# salon with a bedroom in single houses, real14's one flat about its corridor and real03's different flat types (A1,
# A3, B): no right finding. Only the reading's own axis (its twins' transform, a label mirrored) is used, and its pairs
# count only when most of them have one type
TWIN_TYPE_AGREE_MIN = 0.6     # share of the pairs (the reading's own included) with one type
# 11. wall_across_passage (C0051, C0053): a drawn open passage walled with a gap left in it
PASSAGE_GAP_M = (0.7, 2.5)    # an unclassified gap this wide between a hall and a room
DOOR_SYMBOL_REACH_M = 1.0     # a door symbol this close to the gap makes it a door, not a passage
PASSAGE_OPEN_TYPES = ("stair", "lift", "shaft", "light_well")   # gaps onto these are no walled passage
# 12. wall_mass (C0020): a face of wall mass (or a closet the walls swallowed) typed as a hall or left untyped
WALL_MASS_FACE_M2 = 0.6       # a face under this typed hall or unknown is no room



def copy_levels(building: dict) -> set:
    """The levels a check skips as copies of a typical floor: the one answer of the copies (``typical_copies.copy_of``;
    G3 second fix round, C6: a floor with rooms of its own is checked, though the drawing calls it a typical floor's)."""
    from wenart.blender import typical_copies as TC

    return set(TC.copy_of(building or {}))

def _finding(rule: str, severity: str, level: Optional[str], message: str, place=None,
             element_ids: Optional[list] = None, **extra) -> dict:
    out = {"check": CHECK, "name": NAME, "rule": rule, "severity": severity, "level_id": level, "message": message,
           "place": None, "element_ids": list(element_ids or []), "advisory": True}
    if place is not None:
        out["place"] = [round(float(place[0]), 2), round(float(place[1]), 2)]
    out.update(extra)
    return out


# --------------------------------------------------------------------------------------------------------- helpers
def _fold(text) -> str:
    return " ".join(B.fold_ascii(str(text or "")).split())


def _label(room: dict) -> str:
    # 27 Nov 2026 (R28): a role name the reading gave a face no text names (``label_role``) is no label of its own
    if room.get("label_role"):
        return ""
    return str(room.get("label") or room.get("label_raw") or "")


def _poly(points) -> Optional[Polygon]:
    if not points or len(points) < 3:
        return None
    p = Polygon([tuple(q[:2]) for q in points]).buffer(0)
    if p.is_empty:
        return None
    if p.geom_type == "MultiPolygon":
        p = max(p.geoms, key=lambda g: g.area)
    return p


def _area(room: dict) -> Optional[float]:
    a = room.get("area_computed")
    if isinstance(a, (int, float)):
        return float(a)
    p = _poly(room.get("polygon"))
    return p.area if p is not None else None


def _centre(room: dict) -> Optional[tuple]:
    p = _poly(room.get("polygon"))
    if p is None:
        return None
    c = p.representative_point()
    return (c.x, c.y)


def _rooms_of(building: dict, lid: str) -> list:
    return [r for r in building.get("rooms") or [] if r.get("level_id") == lid]


def _walls_of(building: dict, lid: str) -> list:
    return [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]


def _wall_len(w: dict) -> float:
    return math.dist(w["start"][:2], w["end"][:2])


def _untyped(room: dict) -> bool:
    """A room the reading could not type: no label, a generic one ('Oda', 'Room') or the type unknown or other."""
    label = _label(room)
    return not label or B.generic_room_label(label) or room.get("room_type") in ("unknown", "other", None)


def _fmt(a: float) -> str:
    return f"{a:.1f}" if a >= 10 else f"{a:.2f}"


def _is_roof(level: Optional[dict]) -> bool:
    """A roof terrace floor (``wenart.sheets.titles.level_of`` of its label: TERAS KATI, ROOF TERRACE ...)."""
    from wenart.sheets import titles as T

    if not level:
        return False
    if level.get("kind") == "roof_terrace":
        return True
    lw = T.level_of(str(level.get("label") or ""))
    return lw is not None and lw.kind == "roof_terrace"


def sense_type(room: dict, roof: bool = False) -> Optional[str]:
    """The type a room's area is judged by (pure): the reading's ``room_type`` refined by its label's words
    (``SENSE_WORDS``): a void (``B.is_void_label``) has none; a ``shaft`` named as a lift, a light well or a machine
    room is that; a ``hall`` named as a fire or smoke lobby is a fire lobby; a ``bathroom`` named only by a shower word
    is a shower; a ``wc`` named with a bath word is a bathroom; ``storage`` named as a shelter has no range, as a pantry
    or a wardrobe a closet, as a water tank a technical room; a ``garage`` named as a car park is a car park. Rooms of
    type other, unknown, balcony, dining or prayer have none. ``roof``: the room stands on a roof terrace floor, where
    the lift's room above its last stop is its machine room (6 Nov 2026 calibration: real10's 13.3 m2 'Asansör
    Mahali' on the roof terrace is drawn so)."""
    # 5a3 (B10): a role name is no label of the plan, but it is the reader's own word for the face's type (a light well,
    # a shower cell): the type is judged by it, and by ``room_subtype``
    label = str(room.get("label") or room.get("label_raw") or "") if room.get("label_role") else _label(room)
    if B.is_void_label(label):
        return None
    rtype = room.get("room_type")
    folded = _fold(label)
    word = next((t for t, rx in _SENSE_RE if rx.search(folded)), None)
    if room.get("room_subtype") == "light_well":
        word = "light_well"
    if rtype == "shaft":
        # 19 Nov 2026 (review A4, POD-A4-01): the reader's one machine-room test (``building.machine_room``, the room's
        # area), and the lift's room above its last stop on a roof floor
        area = room.get("area_computed")
        if word == "lift" and (roof or B.machine_room(label, area if isinstance(area, (int, float)) else None)):
            return "technical"
        return word if word in ("lift", "light_well", "technical") else "shaft"
    if rtype == "stair":
        return "light_well" if word == "light_well" else "stair"
    if rtype == "hall":
        return "fire_lobby" if word == "fire_lobby" else "hall"
    if rtype == "bathroom":
        return "shower" if word == "shower" and not BATH_WORDS_RE.search(folded) else "bathroom"
    if rtype == "wc":
        return "bathroom" if BATH_WORDS_RE.search(folded) else "wc"
    if rtype == "storage":
        if word == "shelter":
            return None
        return word if word in ("closet", "technical") else "storage"
    if rtype == "garage":
        return "car_park" if word == "car_park" else "garage"
    if rtype == "technical":
        return "technical"
    return TYPE_SENSE.get(rtype)


# ------------------------------------------------------------------------------------------- 1. room type and area
def stairs_in(building: dict, room: dict) -> list:
    """The ids of the stair pieces whose footprint centre stands in the room's polygon (pure)."""
    poly = _poly(room.get("polygon"))
    if poly is None:
        return []
    return [f.get("id") for f in building.get("furniture") or [] if f.get("level_id") == room.get("level_id")
            and f.get("type") == "stair" for fp in [_footprint(f)] if fp is not None and poly.contains(fp.centroid)]


def area_text_agrees(room: dict, area: float) -> bool:
    """True when the room's drawn area text (``area_label``) is within ``AREA_TEXT_AGREES`` of its area: the drawing
    itself gives that room that size."""
    lab = room.get("area_label")
    return isinstance(lab, (int, float)) and lab > 0 and abs(lab - area) <= AREA_TEXT_AGREES * max(lab, area)


def room_type_area(building: dict, skip: Optional[set] = None) -> list:
    """Rule 1 (pure): every room whose sense type's ``AREA_RANGES`` does not hold its area, unless its drawn area
    text agrees (``area_text_agrees``); major beyond ``MAJOR_FACTOR``; a stair piece standing in a lift's or a
    shaft's face is named (the stair core named after the lift beside it). ``skip``: room ids another rule already
    named (rule 2 says more about them)."""
    out = []
    roofs = {lv["id"] for lv in building.get("levels") or [] if _is_roof(lv)}
    for r in building.get("rooms") or []:
        if skip and r.get("id") in skip:
            continue
        st = sense_type(r, roof=r.get("level_id") in roofs)
        a = _area(r)
        if st is None or st not in AREA_RANGES or a is None or a <= 0:
            continue
        lo, hi, why = AREA_RANGES[st]
        if lo <= a <= hi or area_text_agrees(r, a):
            continue
        sev = "major" if (a > MAJOR_FACTOR * hi or a < lo / MAJOR_FACTOR) else "minor"
        side = f"over the {_fmt(hi)} m2 a {st.replace('_', ' ')} has at most" if a > hi else \
            f"under the {_fmt(lo)} m2 a {st.replace('_', ' ')} has at least"
        lab = f" (drawn area text {r['area_label']:g} m2)" if isinstance(r.get("area_label"), (int, float)) else ""
        stairs = stairs_in(building, r) if st in ("lift", "shaft") and a > hi else []
        also = (f"; the stair {', '.join(stairs)} stands in it (the stair core is named after the {st})"
                if stairs else "")
        out.append(_finding("room_type_area", sev, r.get("level_id"),
                            f"{r.get('id')} '{_label(r)}' (type {r.get('room_type')}) is {_fmt(a)} m2{lab}, {side} "
                            f"({why}){also}: the face or the name is wrong",
                            _centre(r), [r.get("id")], sense_type=st, area_m2=round(a, 3), range_m2=[lo, hi]))
    return out


# ----------------------------------------------------------------------------------- 2. a label naming a larger face
def _own_entities(room: dict) -> set:
    """The text entities of the room's own label: its evidence items whose text is part of its label (a reading may
    list every label of a merged face in the evidence: real15's 'Mutfak' carries TERAS, GARAJ, SALON ...)."""
    name = " ".join(_fold(f"{room.get('label_raw') or ''} {room.get('label') or ''}").upper().split())
    out = set()
    for e in room.get("evidence") or []:
        if not isinstance(e, dict) or not e.get("entity") or not e.get("text"):
            continue
        text = " ".join(_fold(e["text"]).upper().split())
        if text and (text in name or _is_area_text(text)):
            out.update(str(e["entity"]).split(","))
    return out


def _is_area_text(text: str) -> bool:
    from wenart.reading_check import AREA_RE

    return bool(AREA_RE.search(text))


def _texts_in(poly: Polygon, texts: list, own: set) -> list:
    inner = poly.buffer(-TEXT_IN_FACE_M + EPS) if poly.area > 1.0 else poly.buffer(EPS)
    return [t for t in texts if t.get("entity") not in own and inner.contains(Point(t["x"], t["y"]))]


def _larger_type(text: str) -> Optional[str]:
    """The sense type a text inside a face names, when it is a space larger than the small rooms (a car park, a
    shelter, a living room, a garage, a shop): ``None`` for a small room's word or a text naming no room."""
    folded = _fold(text)
    if PARKING_BAY_RE.match(folded):
        return "car_park"
    word = next((t for t, rx in _SENSE_RE if rx.search(folded)), None)
    if word in ("car_park", "shelter"):
        return word
    if word is not None:
        return None
    rtype = B.room_type_for(text)
    return rtype if rtype in ("living", "garage", "bedroom", "kitchen", "dining") else None


def label_names_larger_face(building: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 2 (pure): a room of a small type (``SMALL_TYPES``) whose face is at least ``LARGER_FACE_FACTOR`` times its
    type's maximum: its label names a small room inside a larger space whose walls were not read apart (major). The
    other labels inside the face are named with it: the level's texts (``texts_by_level``: ``{level: [{text, x, y,
    entity}]}`` in building metres, the room's own label texts left out), its labels in no closed face
    (``reading_places``), numbered parking bays (``PARKING_BAY_RE``) and, in a face named other than a stair or a
    fire lobby, the stair pieces standing in it (a lift's label naming the stair core around it)."""
    out = []
    roofs = {lv["id"] for lv in building.get("levels") or [] if _is_roof(lv)}
    places = {lv["id"]: [{"text": p.get("text"), "x": p["at"][0], "y": p["at"][1], "entity": None}
                         for p in lv.get("reading_places") or [] if p.get("at")]
              for lv in building.get("levels") or []}
    for r in building.get("rooms") or []:
        st = sense_type(r, roof=r.get("level_id") in roofs)
        a = _area(r)
        if st not in SMALL_TYPES or a is None:
            continue
        hi = AREA_RANGES[st][1]
        if a < LARGER_FACE_FACTOR * hi:
            continue
        poly = _poly(r.get("polygon"))
        lid = r.get("level_id")
        others = []
        if poly is not None:
            texts = list((texts_by_level or {}).get(lid) or []) + places.get(lid, [])
            for t in _texts_in(poly, texts, _own_entities(r)):
                kind = _larger_type(t.get("text"))
                if kind:
                    others.append((t["text"].strip(), kind))
            if st not in ("stair", "fire_lobby"):
                others += [(sid, "stair") for sid in stairs_in(building, r)]
        seen, names = set(), []
        for text, kind in others:
            if text not in seen:
                seen.add(text)
                names.append(f"the stair {text}" if kind == "stair" else f"'{text}' ({kind.replace('_', ' ')})")
        other_txt = (f"; inside the same face stand {', '.join(names[:6])}: the face is that space and the label "
                     f"names a small room in it") if names else "; no other label stands in the face"
        out.append(_finding("label_names_larger_face", "major", lid,
                            f"{r.get('id')} '{_label(r)}' names a {st.replace('_', ' ')} (at most {_fmt(hi)} m2) but "
                            f"its face is {_fmt(a)} m2, {a / hi:.1f} times that{other_txt}; the walls between them "
                            f"are not read", _centre(r), [r.get("id")], sense_type=st, area_m2=round(a, 3),
                            other_labels=[t for t, _ in others][:12]))
    for r in building.get("rooms") or []:
        # 12 Nov 2026 (review of the reader targets, A-L2): a small room's label the reader set aside because it stood
        # in a much larger face (``rooms.derive_rooms`` ``sub_spaces``) and that found no part of its own: the small
        # room is not built, so this rule still names it (its evidence is kept, not removed)
        for sp in r.get("sub_spaces") or []:
            kind = str(sp.get("type") or "small room").replace("_", " ")
            at = sp.get("anchor") or _centre(r)
            a = float(_area(r) or 0.0)
            # a lift not built is major (no way up); an installation shaft, a WC or a closet left in the face minor
            # (real19's 'ŞAFT' on the winder treads of its stair hall, no shaft walls drawn)
            out.append(_finding("label_names_larger_face", "major" if sp.get("type") == "lift" else "minor",
                                r.get("level_id"),
                                f"'{sp.get('label')}' names a {kind} (at most {_fmt(float(sp.get('max_m2') or 0))} m2) "
                                f"inside {r.get('id')} '{_label(r)}' ({_fmt(a)} m2): the reader left the face to the "
                                f"larger space and found no part of it for the {kind}; its walls are not read and the "
                                f"{kind} is not built", at, [r.get("id")], sense_type=sp.get("type"),
                                area_m2=round(a, 3), sub_space=sp.get("label")))
    return out


# ------------------------------------------------------------------------------------- 3. frame walls, paper rooms
def _apply(tf, p) -> tuple:
    return (tf[0] * p[0] + tf[1] * p[1] + tf[2], tf[3] * p[0] + tf[4] * p[1] + tf[5])


def region_boxes(building: dict) -> dict:
    """``{level_id: Polygon}`` (pure): each level's region box (``documents[].pages[].region_box``, drawing units)
    mapped to building metres by the page's ``transform_to_building``; levels read from a whole drawing have none."""
    out = {}
    for doc in building.get("documents") or []:
        for pg in doc.get("pages") or []:
            lid, box, tf = pg.get("level_id"), pg.get("region_box"), pg.get("transform_to_building")
            if not lid or lid in out or not box or not tf or len(box) != 4:
                continue
            x0, y0, x1, y1 = box
            out[lid] = Polygon([_apply(tf, q) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
    return out


def frame_evidence(walls: list, ids: list, openings: list) -> tuple[int, int]:
    """``(openings, joins)`` (pure): the openings (not virtual) on the walls ``ids`` and the other walls with an end
    within ``JOIN_REACH_M`` of them: a building's outer walls have both, a sheet frame neither."""
    ids = set(ids)
    lines = [LineString([w["start"][:2], w["end"][:2]]) for w in walls if w.get("id") in ids]
    n_open = sum(1 for o in openings if o.get("wall_id") in ids and not o.get("virtual"))
    joins = 0
    for w in walls:
        if w.get("id") in ids:
            continue
        if any(ln.distance(Point(e[:2])) <= JOIN_REACH_M + EPS for e in (w["start"], w["end"]) for ln in lines):
            joins += 1
    return n_open, joins


def frame_walls(walls: list, box: Polygon) -> tuple[list, float]:
    """``(wall ids, share)`` (pure): the walls whose outer face lies on an edge of the box within ``FRAME_TOL_M``
    (both ends; the face is the centre line moved out by half the thickness) and the share of the box perimeter their
    projections cover."""
    pts = list(box.exterior.coords)[:-1]
    ids, covered = [], 0.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        edge = LineString([a, b])
        if edge.length <= 0:
            continue
        spans = []
        for w in walls:
            reach = FRAME_TOL_M + float(w.get("thickness") or 0.0) / 2.0
            p, q = Point(w["start"][:2]), Point(w["end"][:2])
            if edge.distance(p) > reach + EPS or edge.distance(q) > reach + EPS or p.distance(q) < 0.3:
                continue
            # the line through the edge, not only the segment: a wall a little longer than the box still lies on it
            s, t = sorted((edge.project(p), edge.project(q)))
            spans.append((max(0.0, s), min(edge.length, t)))
            if w.get("id") not in ids:
                ids.append(w.get("id"))
        spans.sort()
        run_end = -1.0
        for s, t in spans:
            if t <= run_end:
                continue
            covered += t - max(s, run_end)
            run_end = t
    return ids, (covered / box.length if box.length > 0 else 0.0)


def frame_walls_and_paper_rooms(building: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 3 (pure): per level with a region box, the walls on its edges covering ``FRAME_SHARE_MIN`` of its
    perimeter with no more than ``FRAME_OPENINGS_MAX`` openings and ``FRAME_JOINS_MAX`` walls ending on them
    (``frame_evidence``; one major finding naming them); every room with ``PAPER_ENCLOSED_SHARE`` of its outline
    along those frame walls, or covering more than ``PAPER_ROOM_SHARE`` of the box with at least ``PAPER_LABELS_MIN``
    other rooms' labels standing in it (``texts_by_level`` and the level's ``reading_places``; a major finding each)."""
    out = []
    boxes = region_boxes(building)
    places = {lv["id"]: [{"text": p.get("text"), "x": p["at"][0], "y": p["at"][1], "entity": None}
                         for p in lv.get("reading_places") or [] if p.get("at")]
              for lv in building.get("levels") or []}
    for lid, box in boxes.items():
        if box.area <= 0:
            continue
        walls = _walls_of(building, lid)
        ids, share = frame_walls(walls, box)
        frame, joins = [], 0
        if share >= FRAME_SHARE_MIN:
            ops = [o for o in building.get("openings") or [] if o.get("level_id") == lid]
            n_open, joins = frame_evidence(walls, ids, ops)
            if n_open <= FRAME_OPENINGS_MAX and joins <= FRAME_JOINS_MAX:
                frame = [w for w in walls if w.get("id") in ids]
        if frame:
            lens = sorted((_wall_len(w) for w in frame), reverse=True)
            c = box.centroid
            out.append(_finding("frame_walls_and_paper_rooms", "major", lid,
                                f"{lid}: {len(frame)} walls ({', '.join(f'{x:.2f}' for x in lens[:4])} m ...) lie on "
                                f"the edges of the drawing's region box and cover {share * 100:.0f} % of its "
                                f"perimeter, with no opening and {joins} other wall(s) ending on them: the sheet frame "
                                f"is read as walls", (c.x, c.y), [w.get("id") for w in frame],
                                frame_share=round(share, 3), joins=joins))
        frame_union = unary_union([LineString([w["start"][:2], w["end"][:2]]).buffer(
            float(w.get("thickness") or 0.1) / 2.0 + FRAME_REACH_M, cap_style=2) for w in frame]) if frame else None
        for r in _rooms_of(building, lid):
            poly = _poly(r.get("polygon"))
            if poly is None:
                continue
            cover = poly.area / box.area
            along = (poly.exterior.intersection(frame_union).length / poly.exterior.length
                     if frame_union is not None and poly.exterior.length > 0 else 0.0)
            inner = []
            if cover > PAPER_ROOM_SHARE:
                texts = list((texts_by_level or {}).get(lid) or []) + places.get(lid, [])
                own = {_fold(_label(r)).upper()} | {_fold(w).upper() for w in _label(r).split()}
                for t in _texts_in(poly, texts, _own_entities(r)):
                    name = str(t.get("text") or "").strip()
                    if _is_room_label(name) and _fold(name).upper() not in own \
                            and not any(math.dist((t["x"], t["y"]), (q[1], q[2])) < LABEL_MERGE_M + EPS
                                        for q in inner):
                        inner.append((name, t["x"], t["y"]))
            papered = cover > PAPER_ROOM_SHARE and len(inner) >= PAPER_LABELS_MIN
            if not papered and along < PAPER_ENCLOSED_SHARE:
                continue
            why = (f"covers {cover * 100:.0f} % of the region box ({box.area:.0f} m2) and holds {len(inner)} other "
                   f"rooms' labels ({', '.join(repr(t[0]) for t in inner[:5])}{' ...' if len(inner) > 5 else ''})"
                   if papered else f"runs along the frame walls for {along * 100:.0f} % of its outline")
            lab = f", drawn area text {r['area_label']:g} m2" if isinstance(r.get("area_label"), (int, float)) else ""
            out.append(_finding("frame_walls_and_paper_rooms", "major", lid,
                                f"{r.get('id')} '{_label(r)}' ({poly.area:.0f} m2{lab}) {why}: a room of paper (the "
                                f"sheet or its frame closed as a room, named from a sheet text)", _centre(r),
                                [r.get("id")], cover_share=round(cover, 3), frame_share=round(along, 3)))
    return out


# ------------------------------------------------------------------------------------------------ 4. unread walls
def _is_room_label(text: str) -> bool:
    """A text naming a room (``wenart.ingest.generic.labels``: a room keyword, at most five words, no length), not an
    area note or a drawing title."""
    from wenart.ingest.generic import labels as LB

    if not text or LB.is_drawing_title(text) or LB.is_annotation(text):
        return False
    return bool(LB.room_name_runs([SimpleNamespace(text=text)]))


def level_labels(building: dict, lid: str, texts: Optional[list] = None) -> list:
    """The room labels of a level (pure): ``[(text, x, y)]`` in building metres, labels written on two lines merged
    (``LABEL_MERGE_M``). From the level's texts when given (``texts``), else (or when none names a room) from its rooms
    (their centre) and its labels in no closed face (``reading_places``)."""
    raw = []
    if texts:
        raw = [(t["text"], t["x"], t["y"]) for t in texts if _is_room_label(t.get("text"))]
    if not raw:                       # no texts, or none of them names a room (names kept in block attributes)
        for r in _rooms_of(building, lid):
            c = _centre(r)
            if c is not None and _label(r) and not B.generic_room_label(_label(r)):
                raw.append((_label(r), c[0], c[1]))
        lv = next((x for x in building.get("levels") or [] if x.get("id") == lid), {}) or {}
        raw += [(p.get("text") or "", p["at"][0], p["at"][1]) for p in lv.get("reading_places") or []
                if p.get("at") and p.get("kind", "unplaced_label") == "unplaced_label"]
    out: list = []
    for t, x, y in raw:
        if any(math.dist((x, y), (q[1], q[2])) < LABEL_MERGE_M + EPS for q in out):
            continue
        out.append((t, x, y))
    return out


def unread_walls(building: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 4 (pure): a level (not a typical floor's copy) with more than ``LABELS_MIN`` room labels and fewer walls
    than labels, or more than ``OUTSIDE_SHARE_MAX`` of its labels outside every room and every outdoor space of the
    level (with ``WALLS_PER_LABEL`` walls per label or more, only the labels inside the walls' hull count): its walls
    are mostly unread, or read but open around the rooms (major, with the counts)."""
    out = []
    site = building.get("site") or {}
    for lv in building.get("levels") or []:
        lid = lv["id"]
        if lid in copy_levels(building):
            continue
        labels = level_labels(building, lid, (texts_by_level or {}).get(lid))
        if len(labels) <= LABELS_MIN:
            continue
        walls = _walls_of(building, lid)
        rooms = _rooms_of(building, lid)
        spaces = [p for p in (_poly(r.get("polygon")) for r in rooms) if p is not None]
        spaces += [p for p in (_poly(s.get("polygon")) for s in site.get("outdoor_spaces") or []
                               if s.get("level_id") == lid) if p is not None]
        inside = unary_union([p.buffer(0.1) for p in spaces]) if spaces else None
        outside = [t for t in labels if inside is None or not inside.contains(Point(t[1], t[2]))]
        if walls and len(walls) >= WALLS_PER_LABEL * len(labels):
            pts = [tuple(w[k][:2]) for w in walls for k in ("start", "end")]
            hull = unary_union([Point(q) for q in pts]).convex_hull.buffer(HULL_GROW_M)
            outside = [t for t in outside if hull.contains(Point(t[1], t[2]))]
        few = len(walls) < len(labels)
        share = len(outside) / len(labels)
        if not few and share <= OUTSIDE_SHARE_MAX:
            continue
        reasons = []
        if few:
            reasons.append(f"{len(walls)} walls for {len(labels)} room labels")
        if share > OUTSIDE_SHARE_MAX:
            reasons.append(f"{len(outside)} of {len(labels)} labels ({share * 100:.0f} %) outside every room")
        names = sorted({t[0] for t in outside})[:8]
        xs, ys = [t[1] for t in outside or labels], [t[2] for t in outside or labels]
        what = ("the walls of this floor are mostly not read (hatch-drawn or on an unread layer)"
                if len(walls) < WALLS_PER_LABEL * len(labels) else
                "its walls are read but do not close around the rooms (gaps, a frame or open joints)")
        out.append(_finding("unread_walls", "major", lid,
                            f"{lid} {lv.get('label') or ''}: " + "; ".join(reasons) + f" ({len(rooms)} rooms closed)"
                            + (f", e.g. {', '.join(repr(n) for n in names)}" if names else "") + f": {what}",
                            (sum(xs) / len(xs), sum(ys) / len(ys)), [], labels=len(labels), walls=len(walls),
                            rooms=len(rooms), labels_outside=len(outside)))
    return out


# -------------------------------------------------------------------------------------------------- 5. circulation
def _footprint(f: dict) -> Optional[Polygon]:
    fp = f.get("footprint") or {}
    if not fp.get("center") or not fp.get("size"):
        return None
    cx, cy = fp["center"][:2]
    w, d = float(fp["size"][0]), float(fp["size"][1])
    r = math.radians(float(fp.get("rotation_deg") or 0.0))
    pts = [(cx + sx * w / 2 * math.cos(r) - sy * d / 2 * math.sin(r), cy + sx * w / 2 * math.sin(r)
            + sy * d / 2 * math.cos(r)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return Polygon(pts)


def stairs_of(building: dict, lid: str) -> list:
    """``[(id, Polygon)]`` (pure): the level's stair rooms and stair pieces."""
    out = [(r.get("id"), p) for r in _rooms_of(building, lid) if sense_type(r) == "stair"
           for p in [_poly(r.get("polygon"))] if p is not None]
    out += [(f.get("id"), p) for f in building.get("furniture") or []
            if f.get("level_id") == lid and f.get("type") == "stair" and not _steps(f) for p in [_footprint(f)] if p is not None]
    return out


def _steps(piece: dict) -> bool:
    """17 Dec 2026 (round S18): a flight of steps (``levels.stair_rise``: an entrance or landing flight) is no stair between two storeys."""
    from wenart.levels import stair_rise as SR
    return SR.is_steps(piece)


def _el(lv: dict) -> float:
    v = lv.get("elevation")
    if isinstance(v, dict):
        v = v.get("value")
    return float(v) if isinstance(v, (int, float)) else float(lv.get("order") or 0) * 3.0


def base_levels_by_height(building: dict) -> list:
    """The base levels (``base_level_id`` null) by elevation (pure)."""
    return sorted((lv for lv in building.get("levels") or [] if not lv.get("base_level_id")),
                  key=lambda lv: (_el(lv), lv.get("order") or 0))


def core_stairs(building: dict, lid: str, false_ids: Optional[set] = None) -> list:
    """``[(id, Polygon)]`` (pure): the level's stair pieces that are no false stair (``false_ids``, rule 8); the stair
    rooms when the level has no such piece (a stair read as a room only)."""
    pieces = [(f.get("id"), p) for f in building.get("furniture") or []
              if f.get("level_id") == lid and f.get("type") == "stair" and f.get("id") not in (false_ids or set())
              and not _steps(f) for p in [_footprint(f)] if p is not None]
    if pieces:
        return pieces
    return [(r.get("id"), p) for r in _rooms_of(building, lid) if sense_type(r) == "stair"
            for p in [_poly(r.get("polygon"))] if p is not None]


def _arrives(building: dict, lo: str, hi: str, stair_ids: set) -> bool:
    """True when the slab between ``lo`` and ``hi`` has a stair void over one of ``lo``'s stairs, or ``hi`` is a roof
    terrace storey whose enclosed room (a stair head) stands over at least half of one of them that is built upward
    (13 Nov 2026, S1-10c: the builder cuts a built stair's own opening, ``shell.slab_plan``) (pure)."""
    lv = next((x for x in building.get("levels") or [] if x.get("id") == hi), {})
    if lv.get("roof_terrace"):
        from wenart import geometry as G
        from wenart.ingest import completion as CP

        heads = [CP._poly(r.get("polygon")) for r in building.get("rooms") or [] if r.get("level_id") == hi
                 and str(r.get("room_type") or "") not in CP.OPEN_AIR]
        for f in building.get("furniture") or []:
            fp = f.get("footprint") or {}
            if f.get("id") not in stair_ids or f.get("level_id") != lo or f.get("build") is False or not fp.get("size"):
                continue
            p = Polygon(G.rotated_rectangle(fp["center"], fp["size"], fp.get("rotation_deg") or 0.0))
            if p.area > 0 and any(h is not None and h.intersection(p).area >= 0.5 * p.area for h in heads):
                return True
    return any(o.get("kind") == "stair_void" and o.get("furniture_id") in stair_ids
               for s in building.get("slabs") or [] if s.get("below_level_id") == lo and s.get("above_level_id") == hi
               for o in s.get("openings") or [])


def stair_links(building: dict, false_ids: Optional[set] = None) -> list:
    """Rule 5a (pure): the base levels by elevation; for each two neighbours a stair on both within
    ``STAIR_REACH_M`` in plan (false stairs, ``false_ids``, left out: a tile grid read as a stair joins nothing). A
    level with no stair meeting its neighbour's is unreachable (major); no stair on any level is one minor finding (the
    stairs unread or not drawn). Two neighbours with exactly one core stair each are left to ``stair_stacking``."""
    levels = base_levels_by_height(building)
    if len(levels) < 2:
        return []
    stairs = {lv["id"]: core_stairs(building, lv["id"], false_ids) for lv in levels}
    if not any(stairs.values()):
        names = ", ".join(lv["id"] for lv in levels)
        return [_finding("circulation", "minor", None, f"no stair is read on any of the {len(levels)} levels "
                         f"({names}): the stairs are unread or not drawn", None, [], part="levels")]
    out = []
    for lo, hi in zip(levels, levels[1:]):
        if abs(_el(hi) - _el(lo)) < 0.5:
            continue
        a, b = stairs[lo["id"]], stairs[hi["id"]]
        if len(a) == 1 and len(b) == 1:
            continue                                                          # stair_stacking's question
        best = min((pa.distance(pb), ia, ib) for ia, pa in a for ib, pb in b) if a and b else None
        if best is not None and best[0] <= STAIR_REACH_M + EPS:
            continue
        # 12 Nov 2026: the stair of the storey below arrives through its void in the slab above (no flight is drawn on
        # the top storey, so none rises into the roof): the upper storey is reached
        if a and not b and _arrives(building, lo["id"], hi["id"], {i for i, _p in a}):
            continue
        if not a or not b:
            missing = [lv["id"] for lv, s in ((lo, a), (hi, b)) if not s]
            why = f"no stair is read on {' and '.join(missing)}"
            ids = [s[0] for s in a + b]
            place = None
            for _, p in a + b:
                place = (p.centroid.x, p.centroid.y)
                break
        else:
            why = f"the nearest stairs ({best[1]} and {best[2]}) are {best[0]:.1f} m apart in plan"
            ids = [best[1], best[2]]
            pa = next(p for i, p in a if i == best[1])
            place = (pa.centroid.x, pa.centroid.y)
        out.append(_finding("circulation", "major", hi["id"],
                            f"{hi['id']} {hi.get('label') or ''} cannot be reached from {lo['id']} "
                            f"{lo.get('label') or ''} by a stair: {why}", place, ids, part="levels",
                            levels=[lo["id"], hi["id"]]))
    return out


def opening_rooms(building: dict, lid: str) -> list:
    """``[(opening, wall, [room ids])]`` of a level (pure): every opening (doors, windows, openings, the virtual
    separators) with the rooms it touches: the opening's centre and its wall within half the wall's thickness plus
    ``ROOM_REACH_M`` of the room polygon, a separator's line within ``ROOM_REACH_M``."""
    polys = {r["id"]: p for r in _rooms_of(building, lid) for p in [_poly(r.get("polygon"))] if p is not None}
    walls = {w["id"]: w for w in _walls_of(building, lid)}
    out = []
    for o in building.get("openings") or []:
        if o.get("level_id") != lid:
            continue
        if o.get("virtual"):
            if not o.get("line"):
                continue
            shape, reach, wall = LineString([tuple(p[:2]) for p in o["line"]]), ROOM_REACH_M, None
        else:
            wall = walls.get(o.get("wall_id"))
            if wall is None or not o.get("center"):
                continue
            reach = float(wall.get("thickness") or 0.1) / 2.0 + ROOM_REACH_M
            shape = Point(tuple(o["center"][:2]))
        line = LineString([wall["start"][:2], wall["end"][:2]]) if wall is not None else None
        touched = [rid for rid, poly in polys.items() if poly.distance(shape) <= reach + EPS
                   and (line is None or poly.distance(line) <= reach + EPS)]
        out.append((o, wall, touched))
    return out


def dead_end_doors(building: dict, lid: str, entries: Optional[list] = None) -> set:
    """Round S3 review (13 Dec 2026, finding 3): the ids of the doors of a level that open onto an ELEVATED outdoor space (a balcony slab with a
    guard: no steps lead down to it) that no other room's door reaches: every door of the space opens from the same one room. Such a door is
    no way into that room: the space leads nowhere, and a room whose only door it is has no way in from the flat. ``entries`` is
    ``opening_rooms(building, lid)`` when the caller has it."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    spaces = [s for s in site.get("outdoor_spaces") or [] if isinstance(s, dict) and s.get("level_id") == lid and s.get("elevated")]
    if not spaces:
        return set()
    touched_of = {o.get("id"): touched for o, _w, touched in (entries if entries is not None else opening_rooms(building, lid))}
    dead: set = set()
    for sp in spaces:
        ids = [d for d in sp.get("doors") or [] if d in touched_of]
        sides = [tuple(touched_of[d]) for d in ids]
        if ids and all(len(t) == 1 for t in sides) and len({t[0] for t in sides}) == 1:
            dead.update(ids)
    return dead


def room_access(building: dict, lid: str, ways_in: bool = False) -> tuple[dict, list, dict, dict]:
    """``(access, links, outer, loose)`` of a level's rooms (pure): ``access[room] = [opening ids]`` (doors, openings
    and the virtual separators that touch the room: the opening's wall within half its thickness plus ``ROOM_REACH_M``
    of the polygon, a separator's line within ``ROOM_REACH_M``), ``links`` the pairs of rooms an opening joins,
    ``outer[room]`` the doors and openings on an exterior wall that touch only that room and ``loose[room]`` those on
    an inner wall that touch only that room (they lead into space no room closes). With ``ways_in`` (the question "can this room
    be entered": ``room_needs_door``, the circulation rule, the doors completion) a door onto an elevated outdoor space that no
    other room's door reaches (``dead_end_doors``) is left out of all four."""
    rooms = [r for r in _rooms_of(building, lid) if _poly(r.get("polygon")) is not None]
    access = {r["id"]: [] for r in rooms}
    links, outer, loose = [], {}, {}
    entries = opening_rooms(building, lid)
    dead = dead_end_doors(building, lid, entries) if ways_in else set()
    for o, wall, touched in entries:
        if not o.get("virtual") and o.get("type") not in ("door", "opening"):
            continue
        if o.get("id") in dead:
            continue
        for rid in touched:
            access[rid].append(o.get("id"))
        for i in range(len(touched)):
            for j in range(i + 1, len(touched)):
                links.append((touched[i], touched[j]))
        if len(touched) == 1 and wall is not None and wall.get("exterior"):
            outer.setdefault(touched[0], []).append(o.get("id"))
        elif len(touched) == 1 and wall is not None:
            loose.setdefault(touched[0], []).append(o.get("id"))
    return access, links, outer, loose


def room_needs_door(room: dict, level: Optional[dict], access: dict, stair_polys: list) -> bool:
    """Rule 5's test of one room (pure): a room of a type people use every day (``DOOR_TYPES``), no void, at least ``NO_DOOR_AREA_M2``
    large, with no door, opening or separator (``access``, from ``room_access``) and no stair standing in it. R5 cause 3: one function
    for the check and for the completion that gives such a room its door."""
    poly = _poly(room.get("polygon"))
    st = sense_type(room, roof=_is_roof(level))
    if poly is None or access.get(room.get("id")) or st not in DOOR_TYPES or B.is_void_label(_label(room)):
        return False
    if (_area(room) or 0.0) < NO_DOOR_AREA_M2:
        return False
    return not any(poly.distance(sp) <= STAIR_PIECE_REACH_M + EPS for sp in stair_polys)


def circulation(building: dict, false_ids: Optional[set] = None) -> list:
    """Rule 5 (pure): the levels a stair joins (``stair_links``, major per unreachable level); per level every room
    of a type people use every day (``DOOR_TYPES``) with no door, opening or separator and no stair standing in it
    (minor; faces under ``NO_DOOR_AREA_M2`` and voids left out); every group of rooms joined by doors (a flat, two
    rooms or more, not the whole floor) with no door to a stair, a lift, a hall shared by the floor or, on a level near
    the ground (``ENTRANCE_LEVEL_M``), the outside (minor; its doors into unclosed space are named)."""
    out = stair_links(building, false_ids)
    for lv in building.get("levels") or []:
        lid = lv["id"]
        rooms = {r["id"]: r for r in _rooms_of(building, lid) if _poly(r.get("polygon")) is not None}
        if not rooms:
            continue
        access, links, outer, loose = room_access(building, lid, ways_in=True)
        plain = room_access(building, lid)[0]
        dead = dead_end_doors(building, lid)
        dead_spaces = [sp for sp in ((building.get("site") or {}).get("outdoor_spaces") or [])
                       if isinstance(sp, dict) and sp.get("level_id") == lid and set(sp.get("doors") or []) & dead]
        stair_polys = [p for _, p in stairs_of(building, lid)]
        for rid, r in rooms.items():
            if not room_needs_door(r, lv, access, stair_polys):
                continue                                         # a stair standing in a room is its way in
            a = _area(r) or 0.0
            dead_ids = [d for d in plain.get(rid) or [] if d in dead]
            if dead_ids:                  # review S3 pass 2: it has a door, onto a balcony no other room reaches: say so
                onto = sorted({sp["id"] for sp in dead_spaces if set(dead_ids) & set(sp.get("doors") or [])})
                why = (f"its only door(s) {', '.join(dead_ids)} open onto {', '.join(onto)} that no other room reaches: it cannot be "
                       f"entered from the flat")
            else:
                why = "has no door, opening or open side read: it cannot be entered"
            out.append(_finding("circulation", "minor", lid, f"{rid} '{_label(r)}' ({_fmt(a)} m2, type "
                                f"{r.get('room_type')}) {why}", _centre(r), [rid], part="room"))
        # groups of rooms joined by doors
        parent = {rid: rid for rid in rooms}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b in links:
            if a in parent and b in parent:
                parent[find(a)] = find(b)
        groups: dict = {}
        for rid in rooms:
            groups.setdefault(find(rid), []).append(rid)
        near_ground = abs(_el(lv)) <= ENTRANCE_LEVEL_M + EPS
        entered = [rid for rid in rooms if access.get(rid)]
        for members in groups.values():
            # a group holding every room with a door is the whole floor: its way in is the stair rule's question
            if len(members) < 2 or len(members) >= len(entered):
                continue
            reached = False
            for rid in members:
                r = rooms[rid]
                st = sense_type(r, roof=_is_roof(lv))
                poly = _poly(r["polygon"])
                if st in ("stair", "lift", "fire_lobby") or (near_ground and outer.get(rid)):
                    reached = True
                elif any(poly.distance(sp) <= STAIR_PIECE_REACH_M + EPS for sp in stair_polys):
                    reached = True
                elif st == "hall" and re.search(r"(?<![a-z])(?:kat\s*hol|ortak|floor\s*hall|common|lobby|"
                                                r"apartman\s*hol|bina\s*giris)", _fold(_label(r))):
                    reached = True
                if reached:
                    break
            if reached:
                continue
            polys = [_poly(rooms[m]["polygon"]) for m in members]
            u = unary_union(polys)
            c = u.representative_point()
            names = ", ".join(f"'{_label(rooms[m])}'" for m in members[:8])
            doors_out = sorted({o for m in members for o in loose.get(m) or []})
            plural = len(doors_out) > 1
            # 6 Nov 2026, round 2 (calibration: real16's flats reach the floor's corridor and core, read as one untyped
            # 37.7 m2 'Oda'): an untyped room of the group is named as the likely hall or core
            # ... only when the group joins two flats or more (two kitchens or two living rooms): then the unnamed room
            # between them is their hall; in one flat an unnamed 'Oda' is a room of that flat
            kinds = [sense_type(rooms[m]) for m in members]
            flats = max(kinds.count("kitchen"), kinds.count("living"))
            untyped = [m for m in members if not _named(rooms[m]) and (_area(rooms[m]) or 0.0) >= UNTYPED_CORE_M2]
            if untyped and flats >= 2:
                big = max(untyped, key=lambda m: _area(rooms[m]) or 0.0)
                why = (f"the floor's hall or core seems to be the untyped room {big} '{_label(rooms[big])}' "
                       f"({_fmt(_area(rooms[big]) or 0.0)} m2): no stair, lift or hall is read in it")
            elif doors_out:
                why = (f"its door{'s' if plural else ''} {', '.join(doors_out[:4])} lead{'' if plural else 's'} into "
                       f"space no room closes (the hall or the stair behind is unread)")
            else:
                why = "its entrance door is not read"
            out.append(_finding("circulation", "minor", lid,
                                f"{lid}: a group of {len(members)} rooms joined by doors ({names}"
                                f"{' ...' if len(members) > 8 else ''}; {u.area:.0f} m2) has no door to a stair, a "
                                f"lift, the floor's shared hall" + (" or the outside" if near_ground else "")
                                + f": {why}",
                                (c.x, c.y), sorted(members), part="flat", loose_doors=doors_out))
    return out


# ---------------------------------------------------------------------------------------------- 6. label vocabulary
def notation_in(label: str) -> list:
    """The notation a room label holds (pure): ``[what]`` of the ``NOTATION_PHRASES`` it contains, a drawing title
    (``wenart.ingest.generic.labels.is_drawing_title``: a plan, section or elevation title, a scale note), an area or
    flat note (``labels.is_annotation``) and a floor's name read as the room's (``labels.is_floor_name``: NORMAL, ZEMİN,
    BODRUM), when the label has no room word of its own."""
    from wenart.ingest.generic import labels as LB

    if not label:
        return []
    folded = _fold(label).upper()
    found = [what for rx, what in _NOTATION_RE if rx.search(folded)]
    if LB.is_drawing_title(label):
        found.append("a drawing title")
    turkish, english = B.room_keyword_hits(label)
    if not turkish and not english:
        if LB.is_annotation(label):
            found.append("an area or flat note")
        elif LB.is_floor_name(label) and not LB.room_like_floor_word(label):
            # 12 Nov 2026 (round-2 review, CODE-A10): LOFT, ATTIC, BASEMENT name rooms of English plans inside the walls
            # (the reader keeps them there); NORMAL, ZEMİN, BODRUM name no room
            found.append("a floor's name")
    return list(dict.fromkeys(found))


def label_vocabulary(building: dict) -> list:
    """Rule 6 (pure): every room whose label holds a notation phrase (``notation_in``), glued to its name or alone
    (minor)."""
    out = []
    for r in building.get("rooms") or []:
        label = _label(r)
        found = notation_in(label)
        if not found:
            continue
        turkish, english = B.room_keyword_hits(label)
        how = "glued to the room's name" if (turkish or english) else "read as the room's name"
        out.append(_finding("label_vocabulary", "minor", r.get("level_id"),
                            f"{r.get('id')} '{label}': {', '.join(found)} {how}: a notation text of the drawing, not "
                            f"part of the room's name", _centre(r), [r.get("id")], notation=found))
    return out



# ------------------------------------------------------------------------- round 2 (6 Nov 2026): the user's past fixes
def _is_gap(o: dict) -> bool:
    """An opening the reading could not class (type opening, or a virtual separator): no door, no window."""
    return bool(o.get("virtual")) or o.get("type") == "opening"


def _named(room: dict) -> bool:
    """A room with a label of its own (not empty, not a generic 'Oda' / 'Room')."""
    label = _label(room)
    return bool(label) and not B.generic_room_label(label)


def _side_length(poly: Polygon, wall: dict) -> float:
    """The length of a room's outline along a wall (within half its thickness plus ``ROOM_REACH_M``)."""
    band = LineString([wall["start"][:2], wall["end"][:2]]).buffer(
        float(wall.get("thickness") or 0.1) / 2.0 + ROOM_REACH_M + EPS, cap_style=2)
    return poly.exterior.intersection(band).length / 2.0 if poly.exterior.intersects(band) else 0.0


def _level_outline(building: dict, lid: str):
    """The level's filled outer outline from its walls and openings (``crossdoc.level_outline``), or None."""
    from wenart.reading_check.crossdoc import level_outline

    try:
        return level_outline(_walls_of(building, lid), [o for o in building.get("openings") or []
                                                        if o.get("level_id") == lid])
    except Exception:  # noqa: BLE001 - no outline: only exterior walls count as the facade
        return None


def _beyond_outside(o: dict, w: dict, polys: list, outline, rooms_union=None) -> bool:
    """True when the point just beyond an opening, on the side away from the rooms it opens from, lies outside the
    level's outline or in no room (open air, or space the facade's second line closes: real10's recesses behind a
    double facade line)."""
    if not polys or not o.get("center"):
        return False
    (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
    length = math.hypot(x1 - x0, y1 - y0)
    if length <= 0:
        return False
    nx, ny = -(y1 - y0) / length, (x1 - x0) / length
    cx, cy = o["center"][:2]
    c = unary_union(polys).centroid
    if (c.x - cx) * nx + (c.y - cy) * ny > 0:
        nx, ny = -nx, -ny
    reach = float(w.get("thickness") or 0.1) / 2.0 + 0.25
    q = Point(cx + nx * reach, cy + ny * reach)
    if outline is None:
        return False
    if not outline.buffer(-EPS).contains(q):
        return True
    # in no room and close to the outline: the strip between the two lines of a double facade
    return (rooms_union is not None and not rooms_union.buffer(EPS).contains(q)
            and outline.exterior.distance(q) <= RECESS_FACADE_M + EPS)


def facade_recess(building: dict) -> list:
    """Rule 7 (pure; C0003, C0023, C0037): a group of small unnamed rooms (each under ``RECESS_AREA_M2``, no label or a
    generic one; joined to each other by gaps) with no door, whose openings are unclassified gaps (type opening or a
    virtual separator) and windows of named rooms, with a mouth (a gap touching only the group in an exterior wall,
    with open air beyond the level's outline, or with no room beyond it within ``RECESS_FACADE_M`` of the outline), and
    either a window of a named room looking into it or the mouth as wide as the room's side (``RECESS_MOUTH_SHARE``): a
    recess of the facade closed by a wall drawn across its mouth, open air (major; one finding per group)."""
    out = []
    for lv in building.get("levels") or []:
        lid = lv["id"]
        rooms = {r["id"]: r for r in _rooms_of(building, lid) if _poly(r.get("polygon")) is not None}
        cands = {rid for rid, r in rooms.items() if not _named(r) and not B.is_void_label(_label(r))
                 and RECESS_MIN_AREA_M2 <= (_area(r) or 0.0) < RECESS_AREA_M2}
        if not cands:
            continue
        ops = opening_rooms(building, lid)
        outline = _level_outline(building, lid)
        all_rooms = unary_union([_poly(r["polygon"]) for r in rooms.values()])
        parent = {rid: rid for rid in cands}

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for o, _w, t in ops:
            if _is_gap(o):
                inside = [x for x in t if x in cands]
                for x in inside[1:]:
                    parent[find(x)] = find(inside[0])
        groups: dict = {}
        for rid in cands:
            groups.setdefault(find(rid), []).append(rid)
        for members in groups.values():
            group = set(members)
            mine = [(o, w, t) for o, w, t in ops if group & set(t)]
            if not mine or any(o.get("type") == "door" for o, _, _ in mine):
                continue
            if any(o.get("type") == "window" and not any(x not in group and _named(rooms[x]) for x in t)
                   for o, _, t in mine):
                continue                                          # a window of its own: a room, not a recess
            # the mouth: a gap touching only the group, in an outer wall or with open air beyond it (a wall drawn
            # across a recess is often not marked exterior: the reading took the recess for a room)
            mouths = [(o, w, t) for o, w, t in mine if _is_gap(o) and w is not None and set(t) <= group
                      and (w.get("exterior") or _beyond_outside(o, w, [_poly(rooms[x]["polygon"]) for x in t],
                                                                 outline, all_rooms))]
            if not mouths:
                continue
            looks = sorted({o.get("id") for o, _, t in mine if o.get("type") == "window"})
            wide = []
            for o, w, t in mouths:
                side = max((_side_length(_poly(rooms[x]["polygon"]), w) for x in t), default=0.0)
                if side > 0 and float(o.get("width") or 0.0) >= RECESS_MOUTH_SHARE * side - EPS:
                    wide.append(o.get("id"))
            if not looks and not wide:
                continue
            members = sorted(members)
            area = sum(_area(rooms[x]) or 0.0 for x in members)
            named = sorted({f"{x} '{_label(rooms[x])}'" for o, _, t in mine if o.get("type") == "window"
                            for x in t if x not in group})
            signs = []
            if wide:
                signs.append(f"its mouth {', '.join(wide)} in the outer wall is as wide as the room")
            if looks:
                signs.append(f"the window(s) {', '.join(looks)} of {', '.join(named)} look into it")
            u = unary_union([_poly(rooms[x]["polygon"]) for x in members]).representative_point()
            out.append(_finding("facade_recess", "major", lid,
                                f"{', '.join(members)} ({_fmt(area)} m2, no name of their own, no door) "
                                f"{'is' if len(members) == 1 else 'are'} reached only through unclassified gaps, one "
                                f"in an outer wall ({', '.join(o.get('id') for o, _, _ in mouths)}); "
                                + "; ".join(signs) + ": a recess of the facade closed by a wall across its mouth, "
                                "likely open air", (u.x, u.y), members + looks,
                                mouths=[o.get("id") for o, _, _ in mouths]))
    return out


def false_stairs(building: dict) -> tuple[list, set]:
    """Rule 8 (pure; C0007): ``(findings, ids)``: a stair piece standing in a wet room or a kitchen
    (``FALSE_STAIR_ROOMS``) whose own area is in its range (a real bathroom, not a merged face), a stair with a
    footprint under ``STAIR_MIN_AREA_M2``, with ``GRID_FLIGHTS_MIN`` flights or more in less than ``FLIGHT_MIN_AREA_M2``
    each; fewer than ``STAIR_MIN_TREADS`` tread lines are named with another sign: a tile grid read as a stair
    (major). ``ids`` are left out of the stair rules (they join nothing)."""
    out, ids = [], set()
    roofs = {lv["id"] for lv in building.get("levels") or [] if _is_roof(lv)}
    for f in building.get("furniture") or []:
        if f.get("type") != "stair":
            continue
        fp = _footprint(f)
        if fp is None:
            continue
        lid = f.get("level_id")
        reasons = []
        host = None
        for r in _rooms_of(building, lid):
            poly = _poly(r.get("polygon"))
            if poly is not None and poly.buffer(EPS).contains(fp.centroid):
                host = r
                break
        if host is not None:
            st = sense_type(host, roof=lid in roofs)
            a = _area(host) or 0.0
            if st in FALSE_STAIR_ROOMS and a <= AREA_RANGES[st][1] + EPS:
                reasons.append(f"it stands in the {st} {host.get('id')} '{_label(host)}' ({_fmt(a)} m2)")
        if fp.area < STAIR_MIN_AREA_M2 - EPS:
            reasons.append(f"its footprint is {fp.area:.2f} m2 (a stair needs {STAIR_MIN_AREA_M2:g} m2)")
        flights = (f.get("stair") or {}).get("flights") or []
        # 12 Nov 2026 (review B S2): a curved stair's chord flights are one curved flight, not a grid of lines
        n_flights = 1 if (f.get("stair") or {}).get("curved") else len(flights)
        if n_flights >= GRID_FLIGHTS_MIN and fp.area / n_flights < FLIGHT_MIN_AREA_M2 - EPS:
            reasons.append(f"it has {len(flights)} flights in {fp.area:.2f} m2 (a flight needs about "
                           f"{FLIGHT_MIN_AREA_M2:g} m2: a grid of lines, not flights)")
        treads = sum(int(fl.get("lines") or 0) for fl in flights)
        if reasons and 0 < treads < STAIR_MIN_TREADS:
            reasons.append(f"it has {treads} tread lines")
        if not reasons:
            continue
        ids.add(f.get("id"))
        out.append(_finding("false_stair", "major", lid, f"stair {f.get('id')}: " + "; ".join(reasons)
                            + ": no stair can be there (a tile grid or a pattern read as treads)",
                            (fp.centroid.x, fp.centroid.y), [f.get("id")] + ([host.get("id")] if host else []),
                            area_m2=round(fp.area, 3), treads=treads))
    return out, ids


def stair_stacking(building: dict, false_ids: Optional[set] = None) -> list:
    """Rule 9 (pure; C0009, C0010): two neighbouring base levels with exactly one core stair each (``core_stairs``:
    false stairs left out) whose footprints are more than ``STACK_OFFSET_M`` apart in plan: the stair of one floor
    does not stand on the one below (a misplaced floor or a stair read elsewhere); the offset of their centres is
    reported (major)."""
    out = []
    levels = base_levels_by_height(building)
    for lo, hi in zip(levels, levels[1:]):
        if abs(_el(hi) - _el(lo)) < 0.5:
            continue
        a, b = core_stairs(building, lo["id"], false_ids), core_stairs(building, hi["id"], false_ids)
        if len(a) != 1 or len(b) != 1:
            continue
        ca, cb = a[0][1].centroid, b[0][1].centroid
        dx, dy = cb.x - ca.x, cb.y - ca.y
        off = math.hypot(dx, dy)
        gap = a[0][1].distance(b[0][1])
        if gap <= STACK_OFFSET_M + EPS:
            continue
        out.append(_finding("stair_stacking", "major", hi["id"],
                            f"the core stair {b[0][0]} of {hi['id']} {hi.get('label') or ''} stands {off:.2f} m off "
                            f"the core stair {a[0][0]} of {lo['id']} {lo.get('label') or ''} (dx {dx:+.2f} m, dy "
                            f"{dy:+.2f} m; {gap:.2f} m between them): the floors do not stack, or one stair is read "
                            f"in the wrong place", (cb.x, cb.y), [a[0][0], b[0][0]], offset_m=round(off, 3),
                            dx=round(dx, 3), dy=round(dy, 3), levels=[lo["id"], hi["id"]]))
    return out


def _reflect(points, axis: tuple) -> list:
    kind, c = axis
    return [((2 * c - x), y) if kind == "x" else (x, (2 * c - y)) for x, y in points]


def _twin_type(room: dict) -> Optional[str]:
    return None if _untyped(room) else (sense_type(room) or room.get("room_type"))


def _reader_axis(rooms: dict) -> Optional[tuple]:
    """The mirror axis the reading itself used on a level: a twin's ``twin_transform`` (x' = -x + 2c: axis x = c) or a
    label inferred by mirror (``axis``), or None."""
    for r in rooms.values():
        tf = r.get("twin_transform")
        if isinstance(tf, list) and len(tf) == 6:
            if tf[0] < 0 and abs(tf[4] - 1.0) < 1e-3:
                return ("x", round(tf[2] / 2.0, 4))
            if tf[4] < 0 and abs(tf[0] - 1.0) < 1e-3:
                return ("y", round(tf[5] / 2.0, 4))
        li = r.get("label_inferred") or {}
        if li.get("method") == "mirror" and isinstance(li.get("axis"), list) and len(li["axis"]) == 2:
            return (str(li["axis"][0]), float(li["axis"][1]))
    return None


def mirror_pairs(building: dict, lid: str) -> tuple[list, Optional[tuple]]:
    """``([(room a, room b, how)], axis)`` (pure): the twin rooms of a level. First the reading's own pairs
    (``twin_of``, a label inferred by mirror); then, about the reading's own axis (``_reader_axis``), every other room
    of ``TWIN_MIN_AREA_M2`` or more within its twins' box (not the core, ``CORE_TYPES``) and the room its mirror image
    overlaps by ``TWIN_IOU_MIN`` (an image overlapping no room, though other rooms cover ``TWIN_IMAGE_READ_SHARE`` of
    it, is a pair with None: the other half read differently). The axis pairs count only when
    ``TWIN_TYPE_AGREE_MIN`` of all the pairs have one type."""
    rooms = {r["id"]: r for r in _rooms_of(building, lid) if _poly(r.get("polygon")) is not None}
    pairs, seen = [], set()
    for r in rooms.values():
        other = r.get("twin_of") or ((r.get("label_inferred") or {}).get("of")
                                     if (r.get("label_inferred") or {}).get("method") == "mirror" else None)
        if other in rooms and frozenset((r["id"], other)) not in seen:
            seen.add(frozenset((r["id"], other)))
            how = "twin_of" if r.get("twin_of") else "label mirrored"
            pairs.append((rooms[other], r, how))
    axis = _reader_axis(rooms)
    if axis is None:
        return pairs, None
    paired = {x for k in seen for x in k}
    # the reading's axis holds where its own twins stand (a block of two mirrored flats over a single one: real14)
    region = (unary_union([_poly(rooms[x]["polygon"]) for x in paired]).envelope.buffer(TWIN_REGION_GROW_M)
              if paired else None)
    polys = {rid: _poly(r["polygon"]) for rid, r in rooms.items()}
    all_rooms = unary_union(list(polys.values())) if polys else None
    found = []
    for rid, r in sorted(rooms.items()):
        if rid in paired or (_area(r) or 0.0) < TWIN_MIN_AREA_M2 or B.is_void_label(_label(r)) \
                or sense_type(r) in CORE_TYPES or (region is not None and not region.contains(polys[rid].centroid)):
            continue                                      # the core (a lift, a stair, a shaft) stays out of the mirror
        img = Polygon(_reflect(list(polys[rid].exterior.coords), axis)).buffer(0)
        if img.is_empty or img.intersection(polys[rid]).area > 0.5 * img.area:
            continue                                                          # the room stands on the axis
        best = max(((img.intersection(q).area / max(img.union(q).area, EPS), oid) for oid, q in polys.items()
                    if oid != rid), default=(0.0, None))
        how = "the reading's mirror axis"
        if best[1] is not None and best[0] >= TWIN_IOU_MIN - EPS:
            key = frozenset((rid, best[1]))
            if key in seen:
                continue
            seen.add(key)
            found.append((r, rooms[best[1]], how))
        elif (_named(r) or (_area(r) or 0.0) >= UNTYPED_CORE_M2) and all_rooms is not None \
                and img.intersection(all_rooms).area >= TWIN_IMAGE_READ_SHARE * img.area - EPS:
            found.append((r, None, how))                  # the other half is read there, as other rooms
    allp = [(x, y) for x, y, _ in pairs + found]
    agree = sum(1 for x, y in allp if y is not None and _twin_type(x) == _twin_type(y))
    if not any(y is not None for _, y in allp) or agree < TWIN_TYPE_AGREE_MIN * len(allp) - EPS:
        return pairs, None                                # the rooms do not mirror about it: no mirrored plan
    return pairs + found, axis


def mirror_twins(building: dict) -> list:
    """Rule 10 (pure; C0004, C0018, real19's twin flat): twin rooms (``mirror_pairs``) that differ in type, in area by
    more than ``TWIN_AREA_SHARE``, or of which one has a way in (a door, an opening, a separator) and the other none;
    a named room whose mirror image holds no room. Minor; major when one twin cannot be entered."""
    out = []
    for lv in building.get("levels") or []:
        lid = lv["id"]
        pairs, axis = mirror_pairs(building, lid)
        if not pairs:
            continue
        access = room_access(building, lid)[0]
        where = f" about {axis[0]} = {axis[1]:.2f} m" if axis else ""
        for a, b, how in pairs:
            if b is None:
                out.append(_finding("mirror_twins", "minor", lid,
                                    f"{a['id']} '{_label(a)}' ({_fmt(_area(a) or 0.0)} m2) has no twin: its mirror "
                                    f"image{where} overlaps no room (the other half is read differently)",
                                    _centre(a), [a["id"]], part="missing", how=how))
                continue
            diffs = []
            ta, tb = _twin_type(a), _twin_type(b)
            if ta != tb:
                diffs.append(f"type {ta or 'untyped'} / {tb or 'untyped'}")
            aa, ab = _area(a) or 0.0, _area(b) or 0.0
            if max(aa, ab) > 0 and abs(aa - ab) > TWIN_AREA_SHARE * max(aa, ab) + EPS:
                diffs.append(f"area {_fmt(aa)} / {_fmt(ab)} m2")
            na, nb = len(access.get(a["id"]) or []), len(access.get(b["id"]) or [])
            # 6 Nov 2026 (calibration): only a twin with no way in against one with a way in; the counts differ
            # between two well-read halves (an open kitchen's separator, a door read as an opening), and the reading's
            # own twin_of pairs have their counts compared by crossdoc's RC12
            if (na == 0) != (nb == 0):
                diffs.append(f"ways in {na} / {nb}")
            if not diffs:
                continue
            sev = "major" if (na == 0) != (nb == 0) else "minor"
            out.append(_finding("mirror_twins", sev, lid,
                                f"{a['id']} '{_label(a)}' and its twin {b['id']} '{_label(b)}' ({how}{where}) "
                                f"differ: " + ", ".join(diffs) + (": one of them cannot be entered" if sev == "major"
                                                                  else ""),
                                _centre(b), [a["id"], b["id"]], part="pair", how=how, ways_in=[na, nb]))
    return out


def wall_across_passage(building: dict) -> list:
    """Rule 11 (pure; C0051, C0053): an unclassified gap (type opening, not virtual) ``PASSAGE_GAP_M`` wide in an
    inner wall between a hall (or a corridor) and another room, with no door symbol within ``DOOR_SYMBOL_REACH_M``:
    the reading may have walled a drawn open passage (minor: it is often a real door with its symbol missing)."""
    out = []
    lo, hi = PASSAGE_GAP_M
    for lv in building.get("levels") or []:
        lid = lv["id"]
        rooms = {r["id"]: r for r in _rooms_of(building, lid)}
        arcs = [Point(tuple(sy["footprint"]["center"][:2])) for sy in building.get("symbols") or []
                if sy.get("level_id") == lid and sy.get("kind") == "door_arc" and (sy.get("footprint") or {})
                .get("center")]
        for o, w, touched in opening_rooms(building, lid):
            # 22 Nov 2026 (UL363): a gap the reading opened up to the ceiling is walled no more
            if o.get("virtual") or o.get("type") != "opening" or w is None or w.get("exterior") or o.get("open_passage"):
                continue
            width = float(o.get("width") or 0.0)
            if not (lo - EPS <= width <= hi + EPS) or len(touched) != 2:
                continue
            halls = [x for x in touched if sense_type(rooms[x]) in ("hall", "fire_lobby")]
            if not halls:
                continue
            # 6 Nov 2026 (calibration): a gap onto a stair, a lift or a shaft is the open stair or the lift's door, and
            # one between two named halls is a corridor going on; neither is a walled passage
            if any(sense_type(rooms[x]) in PASSAGE_OPEN_TYPES for x in touched):
                continue
            if all(sense_type(rooms[x]) in ("hall", "fire_lobby") and _named(rooms[x]) for x in touched):
                continue
            c = Point(tuple(o["center"][:2]))
            if any(c.distance(q) <= DOOR_SYMBOL_REACH_M + EPS for q in arcs):
                continue
            other = next(x for x in touched if x != halls[0])
            out.append(_finding("wall_across_passage", "minor", lid,
                                f"wall {w.get('id')} has an unclassified gap {o.get('id')} {width:.2f} m wide between "
                                f"the hall {halls[0]} '{_label(rooms[halls[0]])}' and {other} '{_label(rooms[other])}' "
                                f"with no door symbol: an open passage walled by the reading, or a door drawn without "
                                f"its symbol", (c.x, c.y), [w.get("id"), o.get("id"), halls[0], other], width_m=width))
    return out


def wall_mass(building: dict) -> list:
    """Rule 12 (pure; C0020): a face under ``WALL_MASS_FACE_M2`` typed hall or unknown: wall mass, a column casing or
    a closet the walls swallowed, closed as a room (minor; ``room_type_area`` leaves these faces to this rule)."""
    out = []
    for r in building.get("rooms") or []:
        a = _area(r)
        if a is None or a >= WALL_MASS_FACE_M2 - EPS or r.get("room_type") not in ("hall", "unknown"):
            continue
        if B.is_void_label(_label(r)):
            continue
        out.append(_finding("wall_mass", "minor", r.get("level_id"),
                            f"{r.get('id')} '{_label(r) or '-'}' (type {r.get('room_type')}) is a {_fmt(a)} m2 face: "
                            f"wall mass, a column casing or a closet between walls, not a room one enters",
                            _centre(r), [r.get("id")], area_m2=round(a, 3)))
    return out

# ------------------------------------------------------------- 13-15. what a drawing leaves out (6 Nov 2026, UL331)
WINDOW_ROOMS = ("bedroom", "living", "kitchen", "office", "study", "dining")
WINDOW_MAJOR = ("bedroom", "living")   # a bedroom or living room without a window is major, the others minor
FACE_MIN_M = 0.8                       # a room's free face to the outside or a light well at least this long
TYPICAL_TEXT_RE = re.compile(r"(?<![a-z])(?:normal\s+kat|tip\s+kat|typical\s+floor|regelgeschoss)(?![a-z])"
                             r"|(?<![a-z])normal\s*(?:kat\s*)?(?:alani\s*)?[:=]?\s*\d{2,5}(?:[.,]\d+)?(?![\d])")


def _base_storeys(building: dict) -> list:
    """The levels that are storeys of the base variant (alternatives left out, typical copies kept), by order."""
    return sorted((lv for lv in building.get("levels") or [] if not lv.get("base_level_id")),
                  key=lambda lv: (lv.get("order") or 0, lv["id"]))


def no_windows(building: dict) -> list:
    """Rule 13 (pure; UL331, real21): a building that reads no window at all (major); a level whose drawing draws
    windows (``level_inference.windows``: window-layer geometry, blocks or tags) of which none was read (major: a reading
    miss, never hidden by inference); a building whose every window is inferred (minor: the drawing draws none)."""
    rooms = [r for r in building.get("rooms") or [] if _poly(r.get("polygon")) is not None]
    if not rooms:
        return []
    out = []
    wins = [o for o in building.get("openings") or [] if o.get("type") == "window"]
    rec = ((building.get("level_inference") or {}).get("windows") or {}).get("levels") or {}
    copies = copy_levels(building)
    for lid, e in rec.items():
        d = e.get("drawing") or {}
        if lid in copies or not d.get("draws_windows") or e.get("windows_read"):
            continue
        out.append(_finding("no_windows", "major", lid,
                            f"{lid} reads no window although its plan draws windows ({d.get('layer_entities', 0)} "
                            f"window-layer entities, {d.get('blocks', 0)} window blocks, {d.get('tags', 0)} window "
                            f"tags): a reading miss; no window is inferred over it", part="not_read"))
    levels = _base_storeys(building)
    if not wins:
        drawn = any((e.get("drawing") or {}).get("draws_windows") for e in rec.values())
        out.append(_finding("no_windows", "major", None,
                            f"the building reads no window at all ({len(levels)} level(s), {len(rooms)} rooms)"
                            + (": its drawing draws windows that were not read" if drawn else
                               ": the drawing draws none and none was inferred (UL331: a habitable room on an outer "
                               "wall needs one)"), part="none"))
    elif all(o.get("inferred") for o in wins):
        src = ((building.get("level_inference") or {}).get("windows") or {}).get("size_source") or "defaults"
        out.append(_finding("no_windows", "minor", None,
                            f"the drawing draws no window: all {len(wins)} windows are inferred (one per habitable room "
                            f"facing out or onto a light well; sizes from {src}): check their places and sizes",
                            part="all_inferred", element_ids=[]))
    return out


def room_without_window(building: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 14 (pure; UL331): a habitable room (``WINDOW_ROOMS``) with a free face of ``FACE_MIN_M`` to the outside, a
    balcony or a light well on a wall that is no party wall (``level_inference.windows.party_walls``) and no window or
    door on any such face, drawn or inferred. A typical floor's copies, the faces on buried facades (R24,
    ``level_inference.facades``; a level without that record: below ground as a whole), the stretches that are not
    exterior (R14 ``exterior_spans``) and the levels that do not qualify (R14) are left out."""
    from wenart.ingest import completion as CP
    from wenart.ingest import exterior as EX

    party_all = ((building.get("level_inference") or {}).get("windows") or {}).get("party_walls") or {}
    facades = (building.get("level_inference") or {}).get("facades")
    drawn_missed = {}
    for l_id, e in (((building.get("level_inference") or {}).get("windows") or {}).get("levels") or {}).items():
        for d in ((e.get("partial") or {}).get("rooms")) or []:
            if d.get("decision") == "drawn_not_read":
                drawn_missed[(l_id, d["room"])] = CP._hit_words(d.get("drawn_hits") or [])
    out = []
    for lv in building.get("levels") or []:
        # 6 Nov 2026 (user: "underground floors will have no window"): no finding below ground
        if lv["id"] in copy_levels(building) or not EX.level_ok(building, lv["id"])[0]:
            continue
        if (facades is None or lv["id"] not in facades) and CP.below_ground(building, lv):
            continue
        lid = lv["id"]
        texts = [{"text": t["text"], "x": t["x"], "y": t["y"]} for t in (texts_by_level or {}).get(lid) or []]
        level = CP.Level(building, lid, texts)
        if level.outline is None:
            continue
        party = set(party_all.get(lid) or {}) | CP.buried_walls(building, lid)
        for room in level.rooms:
            rtype = str(room.get("room_type") or "")
            if rtype not in WINDOW_ROOMS or room["id"] in level.wells:
                continue
            faces = [f for f in level.faces(room) if f["wall_id"] not in party
                     and f["t1"] - f["t0"] >= FACE_MIN_M - EPS
                     and EX.allows(level.walls[f["wall_id"]], f["t0"], f["t1"])]
            if not faces:
                continue
            lit = False
            for f in faces:
                w = level.walls[f["wall_id"]]
                a, u, _ = CP._axis(w)
                for o in level.openings:
                    if o.get("type") not in ("window", "door") or o.get("virtual") or not o.get("center"):
                        continue
                    w2 = level.walls.get(o.get("wall_id"))
                    if w2 is None:
                        continue
                    c = o["center"]
                    if w2["id"] != w["id"] and abs((c[0] - a[0]) * -u[1] + (c[1] - a[1]) * u[0]) > \
                            0.35 + float(w.get("thickness") or 0.2):
                        continue
                    t = (c[0] - a[0]) * u[0] + (c[1] - a[1]) * u[1]
                    if f["t0"] - 0.2 <= t <= f["t1"] + 0.2:
                        lit = True
                        break
                if lit:
                    break
            if lit:
                continue
            kinds = sorted({f["kind"] for f in faces})
            length = sum(f["t1"] - f["t0"] for f in faces)
            # round C2b review fix 1: the window census found the plan's glazing (or a window size tag) on a free face of
            # this room that the reader did not read: the finding stays and says so (nothing was inferred)
            missed = drawn_missed.get((lid, room["id"]))
            tail = (f"; drawn but not read: the drawing shows {missed}, a reading miss (no window inferred)"
                    if missed else "")
            out.append(_finding("room_without_window", "major" if rtype in WINDOW_MAJOR else "minor", lid,
                                f"{room['id']} '{_label(room) or '-'}' ({rtype}) faces {' and '.join(kinds)} "
                                f"({length:.1f} m of wall, no party wall) and has no window or door there, drawn or "
                                f"inferred" + tail, _centre(room), [room["id"]] + sorted({f['wall_id'] for f in faces}),
                                **({"drawn_not_read": True} if missed else {})))
    return out


STOREY_TREADS_MIN = 11        # a stair that climbs a storey (2.4 m and more at risers of at most 0.2 m) has this many
                              # tread lines at least; fewer are steps (an entrance, a terrace, a split level)


def storey_stairs(building: dict, lid: str, false_ids: Optional[set] = None) -> list:
    """``[(id, Polygon)]`` (pure): the level's stairs that climb a storey: core stairs (``core_stairs``) standing inside
    the level's outline whose flights hold ``STOREY_TREADS_MIN`` tread lines (a stair room counts as such a stair)."""
    outline = _level_outline(building, lid)
    pieces = {f.get("id"): f for f in building.get("furniture") or [] if f.get("level_id") == lid}
    out = []
    for i, p in core_stairs(building, lid, false_ids):
        if outline is not None and not outline.buffer(EPS).contains(p.representative_point()):
            continue
        f = pieces.get(i)
        if f is not None:
            lines = sum(int(fl.get("lines") or 0) for fl in ((f.get("stair") or {}).get("flights") or []))
            if lines < STOREY_TREADS_MIN:
                continue
        out.append((i, p))
    return out


def storeys_missing(building: dict, texts_by_level: Optional[dict] = None, false_ids: Optional[set] = None) -> list:
    """Rule 15 (pure; real21): a reading with one storey at or above the ground while the drawing says the building has
    more (lifts, a typical-floor word or area, a stair inside going up), and, on a reading of several storeys, a core
    stair on the top drawn storey (not an attic or a roof terrace) that no stair of the storey below meets: it goes up
    to a storey not read."""
    from wenart.ingest import completion as CP

    st = (building.get("level_inference") or {}).get("storeys") or {}
    storeys = [lv for lv in _base_storeys(building) if (lv.get("order") or 0) >= 0 and lv.get("kind") != "basement"]
    if not storeys:
        return []
    out = []
    if len(storeys) == 1:
        lv = storeys[0]
        lid = lv["id"]
        rooms = _rooms_of(building, lid)
        lifts = [r["id"] for r in rooms if CP.is_lift(r) or sense_type(r) == "lift"]
        texts = (texts_by_level or {}).get(lid) or []
        typical = [t["text"] for t in texts if TYPICAL_TEXT_RE.search(_fold(t["text"]).lower())]
        if TYPICAL_TEXT_RE.search(_fold(lv.get("label")).lower()):
            typical.insert(0, str(lv.get("label")))
        stairs = [] if _is_roof(lv) or lv.get("kind") == "attic" else [i for i, _p in storey_stairs(building, lid,
                                                                                                      false_ids)]
        why = []
        if lifts:
            why.append(f"{len(lifts)} lift(s) ({', '.join(lifts[:3])})")
        if typical:
            why.append(f"a typical-floor word or area ('{typical[0]}')")
        if stairs:
            why.append(f"a stair going up from the only storey ({', '.join(stairs[:2])})")
        if why:
            note = f"; the storey count: {st.get('note')}" if st.get("note") else ""
            out.append(_finding("storeys_missing", "major", lid,
                                f"a single-storey reading ({lid} '{lv.get('label')}') of a building whose drawing says "
                                f"more storeys: {'; '.join(why)}{note}", None, lifts + stairs, part="single"))
        return out
    top = storeys[-1]
    if _is_roof(top) or top.get("kind") == "attic":
        return out
    below = storeys[-2]
    up = storey_stairs(building, top["id"], false_ids)
    down = core_stairs(building, below["id"], false_ids)
    loose = [i for i, p in up if not any(p.distance(q) <= STAIR_REACH_M + EPS for _j, q in down)]
    if up and loose and len(loose) == len(up):
        out.append(_finding("storeys_missing", "major", top["id"],
                            f"the top drawn storey {top['id']} '{top.get('label')}' has a stair ({', '.join(loose[:2])}) "
                            f"that no stair of {below['id']} meets: it goes up to a storey that is not read",
                            None, loose, part="stair_up"))
    return out


LIFT_IOU_MIN = 0.3            # a lift on the storey above or below overlapping this much continues the shaft


def light_well_room(building: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule 16 (pure; real21): a face labelled or holding a light-well word (AYDINLIK, IŞIKLIK, light well ...) that is
    read as a room (not ``room_subtype`` light_well, not a shaft): a light well is an open-air void through the
    storeys, never a room. A typical floor's copies are left out."""
    from wenart.ingest import completion as CP

    out = []
    for lv in building.get("levels") or []:
        if lv["id"] in copy_levels(building):
            continue
        lid = lv["id"]
        texts = [{"text": t["text"], "x": t["x"], "y": t["y"]} for t in (texts_by_level or {}).get(lid) or []]
        for r in _rooms_of(building, lid):
            if r.get("room_subtype") == "light_well" or r.get("room_type") == "shaft":
                continue
            p = _poly(r.get("polygon"))
            word = CP.light_well_word(r, texts) if p is not None and p.area <= CP.LIGHT_WELL_MAX_M2 else None
            if word:
                out.append(_finding("light_well_room", "major", lid,
                                    f"{r.get('id')} '{_label(r) or '-'}' ({r.get('room_type')}) holds '{word['text']}': "
                                    f"a light well read as a room (an open-air void through the storeys, never "
                                    f"furnished)", _centre(r), [r.get("id")]))
    return out


def well_type(building: dict, texts_by_level: Optional[dict] = None) -> list:
    """Rule ``well_type`` (pure; 21 Nov 2026, the RC18 reader fix round: real17's 'H.B 50/50' and real09's 0.85 x 0.90 m
    shaft typed light wells, real11's YÜKLÜK closet named 'Işıklık'): a room typed a light well (``room_subtype``
    light_well, or a light-well name) that ``topology.well_kind`` judges otherwise with the drawing's texts inside it:
    an air shaft (an air-shaft word, or narrower than ``AIR_SHAFT_MAX_NARROW_M`` and at most ``AIR_SHAFT_MAX_M2``) or
    the room a word drawn in it names. A light-well word drawn in the face keeps it a light well (an undersized drawn
    well is the drawing's: RC18 judges it). A typical floor's copies are left out."""
    from wenart.ingest.generic import topology as TP

    out = []
    for lv in building.get("levels") or []:
        if lv["id"] in copy_levels(building):
            continue
        lid = lv["id"]
        texts = [(t["text"], (t["x"], t["y"])) for t in (texts_by_level or {}).get(lid) or []]
        for r in _rooms_of(building, lid):
            if r.get("room_subtype") != "light_well" and sense_type(r) != "light_well":
                continue
            p = _poly(r.get("polygon"))
            if p is None:
                continue
            x0, y0, x1, y1 = p.bounds
            near = [(t, q) for t, q in texts if x0 - 0.1 <= q[0] <= x1 + 0.1 and y0 - 0.1 <= q[1] <= y1 + 0.1]
            kind, why, _word = TP.well_kind(p, near)
            if kind == "light_well":
                continue
            what = "an air shaft (hava bacası)" if kind == "air_shaft" else "the room the word names"
            out.append(_finding("well_type", "major", lid,
                                f"{r.get('id')} '{_label(r) or '-'}' is typed a light well but is {what}: {why}",
                                _centre(r), [r.get("id")]))
    return out


def party_wall_openings(building: dict) -> list:
    """Rule 17 (pure): a wall marked as a party wall (``party_wall``, or ``level_inference.windows.party_walls``: a
    'bitişik' / 'komşu' / 'attached' text on that side) carrying a window or a door: the neighbour's building touches
    it."""
    party = {w["id"] for w in building.get("walls") or [] if w.get("party_wall")}
    for lid, ids in (((building.get("level_inference") or {}).get("windows") or {}).get("party_walls") or {}).items():
        party |= set(ids)
    if not party:
        return []
    copies = copy_levels(building)
    out = []
    for o in building.get("openings") or []:
        if o.get("wall_id") in party and o.get("type") in ("window", "door") and o.get("level_id") not in copies:
            out.append(_finding("party_wall_openings", "major", o.get("level_id"),
                                f"{o['id']} ({o['type']}{', inferred' if o.get('inferred') else ''}) is on the party "
                                f"wall {o['wall_id']}: the facade is marked attached, the neighbour's building touches "
                                f"it", o.get("center"), [o["id"], o["wall_id"]]))
    return out


def core_continuity(building: dict) -> list:
    """Rule 18 (pure): a lift (a room named or typed lift) on a storey that the storey above or below (both storeys of
    the base variant, a roof terrace and an attic left out above) has no lift overlapping by ``LIFT_IOU_MIN``: a lift
    shaft runs through every storey it serves. The stairs are rule 5's (``stair_links``)."""
    from wenart.ingest import completion as CP

    storeys = [lv for lv in _base_storeys(building) if not _is_roof(lv) and lv.get("kind") != "attic"]
    lifts = {lv["id"]: [(r, _poly(r.get("polygon"))) for r in _rooms_of(building, lv["id"])
                        if (CP.is_lift(r) or sense_type(r) == "lift") and _poly(r.get("polygon")) is not None]
             for lv in storeys}
    if sum(1 for v in lifts.values() if v) == 0 or len(storeys) < 2:
        return []
    out = []
    for i, lv in enumerate(storeys):
        for r, p in lifts[lv["id"]]:
            for j in (i - 1, i + 1):
                if not 0 <= j < len(storeys):
                    continue
                other = lifts[storeys[j]["id"]]
                if any(p.intersection(q).area >= LIFT_IOU_MIN * min(p.area, q.area) for _r, q in other):
                    continue
                where = "above" if j > i else "below"
                out.append(_finding("core_continuity", "major", lv["id"],
                                    f"the lift {r['id']} '{_label(r) or '-'}' on {lv['id']} has no lift {where} it on "
                                    f"{storeys[j]['id']}: the core does not continue through the storeys",
                                    _centre(r), [r["id"]], other_level=storeys[j]["id"], where=where))
    return out


def _onto_outdoor_space(building: dict, e: dict) -> bool:
    """Whether a ``site.entrances`` record's door leads onto a balcony, a loggia, a terrace or a deck (its ``onto``:
    an outdoor space of ``site.outdoor_spaces``); a porch, a veranda or a courtyard may be an entrance's landing."""
    onto = e.get("onto")
    if not onto:
        return False
    space = next((x for x in (building.get("site") or {}).get("outdoor_spaces") or [] if x.get("id") == onto), None)
    if space is not None:
        return space.get("kind") in ("balcony", "loggia", "terrace", "deck")
    return any(w in str(onto).lower() for w in ("balcon", "balkon", "loggia", "terrace", "teras"))


def no_entrance(building: dict) -> list:
    """Rule 19 (pure): no storey at the ground has a door from a room to the outside (``completion.outer_doors``: the
    far side outside the level's outline, not a balcony, not refused as an entrance) and no ``site.entrances`` record
    rises at most ``ENTRANCE_LEVEL_M`` (review POD-05: the storeys at the ground are those within that of a ground
    height the reading knows, the 0.0 datum only without one; real10's main door is on its 1st basement at the street).
    With no entrance record and no outer door at all it is a structural impossibility: never demoted to info."""
    from wenart.ingest import completion as CP
    from wenart.ingest import core_rules as CR

    zs = CR.ground_zs(building)
    storeys = [lv for lv in _base_storeys(building)
               if any(abs(_el(lv) - z) <= ENTRANCE_LEVEL_M + EPS for z in (zs or [0.0]))]
    if not storeys or not any(_rooms_of(building, lv["id"]) for lv in storeys):
        return []
    # (13 Nov 2026, review S1F-POD-P05: real20's salon door onto its ground-level balcony silenced the rule) a record
    # whose door leads onto a balcony or a terrace is no way into the building
    from wenart.levels.rules import entrance_eligible      # S5, review 4: the one rule; a drawn way down is a way in
    ents = [e for e in (building.get("site") or {}).get("entrances") or []
            if entrance_eligible(e) and (e.get("reached_by") or float(e.get("rise") or 0.0) <= ENTRANCE_LEVEL_M + EPS)
            and not _onto_outdoor_space(building, e) and CR._real_door(building, e)]
    if ents:
        return []
    found = {lv["id"]: CP.outer_doors(building, lv["id"]) for lv in storeys}
    if any(found.values()):
        return []
    st = ((building.get("level_inference") or {}).get("storeys") or {}).get("ground_floor") or {}
    note = f"; {st['entrance']['reason']}" if (st.get("entrance") or {}).get("open") else ""
    refused = [o["id"] for o in building.get("openings") or [] if o.get("entrance_refused")]
    if refused:
        note += f"; refused as entrances: {', '.join(refused[:6])}"
    f = _finding("no_entrance", "major", storeys[0]["id"],
                 f"no door leads from the outside into the building on {', '.join(found)} (the storeys at the "
                 f"ground): the building has no entrance{note}", None, [])
    if not (building.get("site") or {}).get("entrances"):
        f["structural"] = True
    return [f]



def stair_missing(building: dict) -> list:
    """Rule 20 (pure; audit real21-1): a building of several flats or storeys (``core_rules.needs_stair``) with a storey
    below the top one that has no stair (no stair piece, no stair room)."""
    from wenart.ingest import core_rules as CR

    if not CR.needs_stair(building):
        return []
    storeys = CR._storeys(building)
    out = []
    for lv in storeys[:-1]:
        if CR.stairs_on(building, lv["id"]) or not _rooms_of(building, lv["id"]):
            continue
        out.append(_finding("stair_missing", "major", lv["id"],
                            f"no stair rises from {lv['id']} '{lv.get('label')}' of a building of "
                            f"{'several flats' if CR.several_flats(building) else 'several storeys'}: the stair is "
                            f"unread or not drawn", None, []))
    return out


def lift_doors(building: dict) -> list:
    """Rule 21 (pure; audit real21-2, real10-1/2/3, real20-3): a lift (a typical floor's copies left out) with no door or
    opening onto the common core or a hall, with an opening into a flat's room (``core_rules.PRIVATE``), or with more
    than one landing opening on a storey and no drawn through-car (review REG-03, MF7: one landing door a car a
    storey)."""
    from wenart.ingest import completion as CP
    from wenart.ingest import core_rules as CR

    out = []
    if not CR.flat_core(building):
        return out                         # a house's own lift opens where its plan says
    for lv in building.get("levels") or []:
        if lv["id"] in copy_levels(building):
            continue
        level = CP.Level(building, lv["id"])
        lifts = [r for r in level.rooms if CP.is_lift(r)]
        if not lifts or level.outline is None:
            continue
        core = CR.core_rooms(building, level)
        for lift in lifts:
            served, private, landing = False, [], []
            for o in level.openings:
                if o.get("type") not in ("door", "opening") or o.get("virtual"):
                    continue
                sides = CR._sides(level, o)
                ids = [s[1]["id"] if s[1] is not None else None for s in sides]
                if lift["id"] not in ids:
                    continue
                other = sides[1 - ids.index(lift["id"])][1]
                if other is not None and CP.is_lift(other):
                    continue
                landing.append(o)
                if other is not None and (other["id"] in core or other.get("room_type") == "hall"):
                    served = True
                if other is not None and other.get("room_type") in CR.PRIVATE and other["id"] not in core:
                    private.append((o["id"], other))
            for oid, other in private:
                out.append(_finding("lift_doors", "major", lv["id"],
                                    f"{oid} opens the lift {lift['id']} into {other['id']} '{_label(other) or '-'}' "
                                    f"({other.get('room_type')}): a lift opens only onto the common hall",
                                    _centre(lift), [lift["id"], oid]))
            if not served:
                out.append(_finding("lift_doors", "major", lv["id"],
                                    f"the lift {lift['id']} has no landing door onto the common hall", _centre(lift),
                                    [lift["id"]]))
            drawn = [o for o in landing if not CR.derived(o)]
            if len(landing) > 1 and len(drawn) < 2:
                out.append(_finding("lift_doors", "major", lv["id"],
                                    f"the lift {lift['id']} has {len(landing)} landing openings on {lv['id']} "
                                    f"({', '.join(o['id'] for o in landing)}) and no drawn through-car: one landing "
                                    f"door a car a storey", _centre(lift), [lift["id"]] + [o["id"] for o in landing]))
    return out



def core_gap(building: dict) -> list:
    """Rule 22 (pure; audit real21-3, real10-1, R16 with its guard G4): an unclassified gap (type opening) between the
    common core (``core_rules.core_rooms``) and a flat's bathroom, WC, shower or bedroom, or a kitchen or living room
    that reaches the core another way too (a kitchen or living room's only link is an open-plan flat's entrance); a
    typical floor's copies left out."""
    from wenart.ingest import completion as CP
    from wenart.ingest import core_rules as CR

    out = []
    if not CR.flat_core(building):
        return out                         # a house's (or a house pair's) stair hall may be open to its rooms
    for lv in building.get("levels") or []:
        if lv["id"] in copy_levels(building):
            continue
        level = CP.Level(building, lv["id"])
        core = CR.core_rooms(building, level)
        if not core:
            continue
        for o in level.openings:
            if o.get("type") != "opening" or o.get("virtual"):
                continue
            rooms = [s[1] for s in CR._sides(level, o) if s[1] is not None]
            if len(rooms) != 2 or (rooms[0]["id"] in core) == (rooms[1]["id"] in core):
                continue
            flat = rooms[1] if rooms[0]["id"] in core else rooms[0]
            rtype = flat.get("room_type")
            if rtype in CR.WET + ("bedroom",) or (rtype in CR.PRIVATE and CR._reaches(level, core, flat["id"], o["id"])):
                out.append(_finding("core_gap", "major", lv["id"],
                                    f"the unclassified gap {o['id']} joins {flat['id']} '{_label(flat) or '-'}' "
                                    f"({flat.get('room_type')}) to the common core: a flat meets the core only "
                                    f"through its entrance door", o.get("center"), [o["id"], flat["id"]]))
    return out


def core_door(building: dict) -> list:
    """Rule 23 (pure; R16, audit real11: bathroom doors onto the stair hall): a door from a flat's wet room or bedroom
    straight into the common core (``core_rules.core_rooms``): a flat meets the core through its entrance door into its
    own hall. Advisory only: the door is drawn, so it is asked about, never removed (R16 G6); a typical floor's copies
    left out."""
    from wenart.ingest import completion as CP
    from wenart.ingest import core_rules as CR

    out = []
    if not CR.flat_core(building):
        return out
    for lv in building.get("levels") or []:
        if lv["id"] in copy_levels(building):
            continue
        level = CP.Level(building, lv["id"])
        core = CR.core_rooms(building, level)
        if not core:
            continue
        for o in level.openings:
            if o.get("type") != "door" or o.get("virtual"):
                continue
            rooms = [x[1] for x in CR._sides(level, o) if x[1] is not None]
            if len(rooms) != 2 or (rooms[0]["id"] in core) == (rooms[1]["id"] in core):
                continue
            flat = rooms[1] if rooms[0]["id"] in core else rooms[0]
            if flat.get("room_type") in CR.WET + ("bedroom",):
                out.append(_finding("core_door", "minor", lv["id"],
                                    f"the door {o['id']} opens {flat['id']} '{_label(flat) or '-'}' "
                                    f"({flat.get('room_type')}) straight into the common core: a flat meets the core "
                                    f"through its entrance door into its own hall (the door is drawn and kept: a room "
                                    f"type is wrong, or the core hall merges a flat's antre and is to be split)",
                                    o.get("center"), [o["id"], flat["id"]]))
    return out


def exterior_between_rooms(building: dict) -> list:
    """Rule 25 (pure; R14 D1): a wall flagged exterior with no exterior stretch and an interior stretch of at least
    1 m by its faces (``exterior_spans``; the flag kept on a level that does not qualify, or a drawn flag the reading
    could not judge); a typical floor's copies left out."""
    out = []
    copies = copy_levels(building)
    for w in building.get("walls") or []:
        spans = w.get("exterior_spans")
        if not w.get("exterior") or not spans or w.get("level_id") in copies:
            continue
        if any(s["kind"] in ("exterior", "light_well") for s in spans):
            continue
        inner = sum(s["t1"] - s["t0"] for s in spans if s["kind"] == "interior")
        if inner >= 1.0 - EPS:
            out.append(_finding("exterior_between_rooms", "minor", w.get("level_id"),
                                f"{w['id']} is flagged exterior but rooms lie on both its faces along {inner:.1f} m "
                                f"(R14: the flag stays only where the level does not qualify)", None, [w["id"]]))
    return out


def window_on_interior(building: dict) -> list:
    """Rule 24 (pure; R14 D3 with the hunters' guard 8): a window on a stretch of wall that is interior by its faces
    (``exterior_spans``: rooms on both sides), a light well (drawn or inferred) or an outdoor room on either side left
    out; a typical floor's copies left out; a level that does not qualify (R14: paper rooms, lost labels) gives one
    level finding instead of one per window. A window drawn on a window layer or block is source geometry: the finding
    asks, it never deletes."""
    from wenart.ingest import completion as CP
    from wenart.ingest import exterior as EX

    out = []
    walls = {w["id"]: w for w in building.get("walls") or []}
    copies = copy_levels(building)
    levels: dict = {}
    per_level: dict = {}
    for o in building.get("openings") or []:
        lid = o.get("level_id")
        if o.get("type") != "window" or o.get("virtual") or lid in copies or not o.get("center"):
            continue
        w = walls.get(o.get("wall_id"))
        spans = (w or {}).get("exterior_spans")
        if not spans:
            continue
        (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
        length = math.hypot(x1 - x0, y1 - y0)
        if length <= 0:
            continue
        t = ((o["center"][0] - x0) * (x1 - x0) + (o["center"][1] - y0) * (y1 - y0)) / length
        span = next((s for s in spans if s["t0"] - 0.05 <= t <= s["t1"] + 0.05), None)
        if span is None or span["kind"] != "interior":
            continue
        if lid not in levels:
            levels[lid] = CP.Level(building, lid)
        level = levels[lid]
        u = ((x1 - x0) / length, (y1 - y0) / length)
        reach = float(w.get("thickness") or 0.15) / 2.0 + 0.25
        qs = [(o["center"][0] - u[1] * k * reach, o["center"][1] + u[0] * k * reach) for k in (1, -1)]
        sides = [level.room_at(q) for q in qs]
        if any(r is not None and (r.get("room_subtype") == "light_well" or r.get("room_type") in ("shaft", "balcony")
                                  or str(r.get("room_type") or "") in CP.OPEN_AIR or CP.is_light_well(r)
                                  or EX.OUTDOOR_WORDS.search(CP._fold(r.get("label") or r.get("label_raw"))))
               for r in sides) or any(level.kind_at(q, "") in ("balcony", "light_well") for q in qs):
            continue                                         # onto a light well or an outdoor room (an enclosed loggia)
        per_level.setdefault(lid, []).append((o, w, span))
    for lid, rows in per_level.items():
        ok, why = EX.level_ok(building, lid)
        if not ok:
            out.append(_finding("window_on_interior", "minor", lid,
                                f"{len(rows)} window(s) on {lid} stand where rooms lie on both sides, on a level that "
                                f"does not qualify ({'; '.join(why)}): the rooms, not the windows, are in question",
                                None, [o["id"] for o, _w, _s in rows]))
            continue
        for o, w, span in rows:
            drawn = not o.get("inferred")
            out.append(_finding("window_on_interior", "minor" if drawn else "major", lid,
                                f"the window {o['id']} stands on {w['id']} where rooms lie on both sides "
                                f"({span['t0']:.2f}-{span['t1']:.2f} m): "
                                + ("a drawn window: is a room missing or a glazed screen drawn? (asked, never deleted)"
                                   if drawn else "an inferred window on an interior stretch"),
                                o.get("center"), [o["id"], w["id"]]))
    return out


def narrow_landing(building: dict) -> list:
    """Rule 13 (pure; 13 Nov 2026, coordinator on real09: "a drawn room label never vanishes"): a landing split off a
    stair core narrower than ``wenart.ingest.twins.LANDING_MIN_WIDTH_M`` that a drawn way in opens into stays its own
    room, flagged ``narrow_landing`` by the reader; each is a minor finding: the stair's footprint may run past its
    last drawn riser, or the drawing gives the landing that width."""
    out = []
    for r in building.get("rooms") or []:
        n = r.get("narrow_landing")
        if not isinstance(n, dict) or n.get("width_m") is None:
            continue
        w, need = float(n["width_m"]), float(n.get("min_m") or 0.9)
        out.append(_finding("narrow_landing", "minor", r.get("level_id"),
                            f"narrow landing {w:.2f} m: {r.get('id')} '{_label(r) or '-'}' in front of the stair is "
                            f"under the {need:g} m a landing needs; kept as its own room because "
                            f"{', '.join(n.get('ways_in') or []) or 'a drawn way in'} open(s) into it (check the "
                            f"stair's footprint against its last drawn riser, or the drawing)",
                            _centre(r), [r.get("id")], width_m=round(w, 3)))
    return out


# ------------------------------------------------------------------------------------------------ 14-17. the shell
# 20 Nov 2026 (R09-1, real09 L0-L2: the left flat's salon was never built: a 5 x 5 m notch in three storeys, the attic
# terrace on nothing, the basement salon open to the sky, doors 2.5-8.5 m above the ground opening into the air; no
# check saw it because the missing walls were glazing). The storey's footprint is its rooms, its walls and its
# balconies and terraces.
NOTCH_MIN_M2 = 4.0            # a notch of a storey's outline this large ...
NOTCH_COVER = 0.6             # ... this much covered by its mirror half (the reading's axis) or by the storeys above
                              # and below both
NOTCH_SMOOTH_M = 0.25         # the outline's notches narrower than twice this are wall steps, not missing rooms
SLAB_COVER_MIN = 0.5          # an indoor room under the storey above (its footprint) by less than this share
SLAB_ROOM_MIN_M2 = 2.0        # ... and at least this large
OPEN_TO_SKY_TYPES = ("balcony", "terrace", "light_well", "shaft", "stair", "lift")
TERRACE_SUPPORT_MIN = 0.5     # a terrace above the lowest storey standing on the storey below by less than this share
DOOR_AIR_ABOVE_M = ENTRANCE_LEVEL_M   # an outer door this far above the ground floor (z 0) ...
DOOR_AIR_PROBE_M = 0.6        # ... with no room, balcony or terrace this far past its wall's face opens into the air
OUTDOOR_REACH_M = 0.3         # an outdoor space this close to the probe stands behind the door


def _outdoor_of(building: dict, lid: str, kinds=("balcony", "terrace")) -> list:
    site = building.get("site") or {}
    return [(o, p) for o in site.get("outdoor_spaces") or [] if o.get("level_id") == lid
            and (kinds is None or o.get("kind") in kinds) for p in [_poly(o.get("polygon"))] if p is not None]


def _wall_poly(w: dict):
    return LineString([tuple(w["start"][:2]), tuple(w["end"][:2])]).buffer(
        float(w.get("thickness") or 0.1) / 2.0, cap_style=2, join_style=2)


def storey_footprint(building: dict, lid: str, outdoor: bool = True):
    """A storey's footprint (pure): its rooms, its walls and (``outdoor``) its balconies and terraces, merged."""
    parts = [p for r in _rooms_of(building, lid) for p in [_poly(r.get("polygon"))] if p is not None]
    parts += [_wall_poly(w) for w in _walls_of(building, lid) if _wall_len(w) > 0]
    if outdoor:
        parts += [p for _o, p in _outdoor_of(building, lid)]
    u = unary_union(parts) if parts else None
    return u if u is not None and not u.is_empty else None


def _neighbours(building: dict) -> dict:
    """``{level_id: (level below or None, level above or None)}`` of the base levels by height (pure)."""
    order = [lv["id"] for lv in base_levels_by_height(building)]
    return {lid: (order[i - 1] if i > 0 else None, order[i + 1] if i + 1 < len(order) else None)
            for i, lid in enumerate(order)}


def twin_notch(building: dict) -> list:
    """Rule 14 (pure): a notch of a storey's outline (its footprint's hull less the footprint, notches narrower than
    ``2 * NOTCH_SMOOTH_M`` left out; its balconies and terraces fill theirs) of ``NOTCH_MIN_M2`` or more that its
    mirror half covers (the reading's own axis, ``_reader_axis``) or the storeys above and below both cover by
    ``NOTCH_COVER``: rooms the reading left out. Major."""
    out = []
    near = _neighbours(building)
    feet = {lid: storey_footprint(building, lid) for lid in near}   # a balcony or terrace fills its notch
    for lid, (below, above) in near.items():
        f = feet.get(lid)
        if f is None:
            continue
        rooms = {r["id"]: r for r in _rooms_of(building, lid) if _poly(r.get("polygon")) is not None}
        axis = _reader_axis(rooms)
        holes = f.convex_hull.difference(f).buffer(-NOTCH_SMOOTH_M, join_style=2).buffer(NOTCH_SMOOTH_M, join_style=2)
        for n in getattr(holes, "geoms", [holes]):
            if n.is_empty or n.area < NOTCH_MIN_M2:
                continue
            why = []
            if axis is not None:
                img = Polygon(_reflect(list(n.exterior.coords), axis)).buffer(0)
                share = img.intersection(f).area / n.area
                if share >= NOTCH_COVER:
                    why.append(f"its mirror about {axis[0]} = {axis[1]:.2f} m is {share:.0%} built")
            if below and above and feet.get(below) is not None and feet.get(above) is not None:
                sb, sa = (feet[below].intersection(n).area / n.area, feet[above].intersection(n).area / n.area)
                if min(sb, sa) >= NOTCH_COVER:
                    why.append(f"{below} below covers {sb:.0%} of it and {above} above {sa:.0%}")
            if not why:
                continue
            c = n.representative_point()
            out.append(_finding("twin_notch", "major", lid,
                                f"a {n.area:.1f} m2 notch in {lid}'s outline at ({c.x:.2f}, {c.y:.2f}) m: "
                                + "; ".join(why) + ": rooms the reading left out (check the drawing there)",
                                (c.x, c.y), [], area_m2=round(n.area, 2)))
    return out


def _roof_cover(building: dict, lid: str, foot):
    """The plan area the reading's roof over ``lid`` covers (pure): its outline, else the storey's footprint grown by
    its overhang (``roof.assumed``: the outer walls + overhang); None without such a roof."""
    roof = building.get("roof") or {}
    if not isinstance(roof, dict) or roof.get("over_level_id") != lid:
        return None
    outline = _poly(roof.get("outline")) if isinstance(roof.get("outline"), list) else None
    if outline is not None:
        return outline
    oh = roof.get("overhang")
    oh = oh.get("value") if isinstance(oh, dict) else oh
    return foot.buffer(float(oh), join_style=2) if foot is not None and isinstance(oh, (int, float)) and oh > 0 \
        else foot


def slab_cover(building: dict) -> list:
    """Rule 15 (pure): an indoor room of ``SLAB_ROOM_MIN_M2`` or more (no balcony, terrace, light well, shaft, stair or
    lift: ``OPEN_TO_SKY_TYPES``) on a storey at or above the ground floor with a storey above that the upper storey's
    footprint (rooms, walls, balconies and terraces, and the reading's roof over it: ``_roof_cover``) covers by less
    than ``SLAB_COVER_MIN``: no floor above it, open to the sky unless a roof of its own is drawn. A storey below the
    ground floor may reach past the one above under the garden or a terrace: not checked. Minor."""
    out = []
    near = _neighbours(building)
    levels = {lv["id"]: lv for lv in building.get("levels") or []}
    feet = {}
    for lid, (_below, above) in near.items():
        if above is None or _el(levels[lid]) < -EPS:
            continue
        if above not in feet:
            foot = storey_footprint(building, above)
            roof = _roof_cover(building, above, foot)
            feet[above] = unary_union([g for g in (foot, roof) if g is not None]) if (foot or roof) else None
        up = feet[above]
        for r in _rooms_of(building, lid):
            p = _poly(r.get("polygon"))
            if p is None or p.area < SLAB_ROOM_MIN_M2 or (sense_type(r) or r.get("room_type")) in OPEN_TO_SKY_TYPES \
                    or r.get("room_type") in OPEN_TO_SKY_TYPES or B.is_void_label(_label(r)):
                continue
            share = up.intersection(p).area / p.area if up is not None else 0.0
            if share < SLAB_COVER_MIN:
                out.append(_finding("slab_cover", "minor", lid,
                                    f"{r['id']} '{_label(r) or '-'}' ({_fmt(p.area)} m2) is {share:.0%} under {above}'s "
                                    f"footprint: no floor above most of it (a missing room above, or a roof of its own "
                                    f"the reading does not hold)", _centre(r), [r["id"]], share=round(share, 3)))
    return out


def terrace_support(building: dict) -> list:
    """Rule 16 (pure): a terrace (not a balcony, which cantilevers; not one on the ground) on a storey above the lowest
    that the storey below covers by less than ``TERRACE_SUPPORT_MIN``: it stands on nothing. Major."""
    out = []
    near = _neighbours(building)
    for lid, (below, _above) in near.items():
        if below is None:
            continue
        foot = None
        for o, p in _outdoor_of(building, lid, ("terrace",)):
            if o.get("ground") or p.area <= 0:
                continue
            if foot is None:
                foot = storey_footprint(building, below, outdoor=False)
            share = foot.intersection(p).area / p.area if foot is not None else 0.0
            if share < TERRACE_SUPPORT_MIN:
                c = p.representative_point()
                out.append(_finding("terrace_support", "major", lid,
                                    f"terrace {o.get('id')} '{o.get('label') or '-'}' ({_fmt(p.area)} m2) stands "
                                    f"{share:.0%} on {below}: it has no storey under it (rooms left out below, or the "
                                    f"terrace read on the wrong level)", (c.x, c.y), [o.get("id")],
                                    share=round(share, 3)))
    return out


def door_to_air(building: dict) -> list:
    """Rule 17 (pure): a door (not virtual) on an exterior wall of a storey ``DOOR_AIR_ABOVE_M`` or more above the
    ground floor whose far side, ``DOOR_AIR_PROBE_M`` past the wall's face, lies in no room and within
    ``OUTDOOR_REACH_M`` of no balcony or terrace of the storey: it opens into the air. Major."""
    out = []
    for lv in base_levels_by_height(building):
        if _el(lv) < DOOR_AIR_ABOVE_M - EPS:
            continue
        lid = lv["id"]
        polys = [p for r in _rooms_of(building, lid) for p in [_poly(r.get("polygon"))] if p is not None]
        outdoor = [p.buffer(OUTDOOR_REACH_M) for _o, p in _outdoor_of(building, lid)]
        walls = {w["id"]: w for w in _walls_of(building, lid)}
        for o in building.get("openings") or []:
            if o.get("level_id") != lid or o.get("type") != "door" or o.get("virtual") or not o.get("center"):
                continue
            w = walls.get(o.get("wall_id"))
            if w is None or not w.get("exterior"):
                continue
            (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
            L = math.hypot(x1 - x0, y1 - y0)
            if L <= 0:
                continue
            nx, ny = -(y1 - y0) / L, (x1 - x0) / L
            d = float(w.get("thickness") or 0.1) / 2.0 + DOOR_AIR_PROBE_M
            cx, cy = o["center"][:2]
            sides = [Point(cx + nx * d, cy + ny * d), Point(cx - nx * d, cy - ny * d)]
            free = [q for q in sides if not any(p.contains(q) for p in polys)]
            if len(free) != 1:
                continue                              # inside on both sides (an inner door) or a wall in no room
            q = free[0]
            if any(p.contains(q) for p in outdoor):
                continue
            out.append(_finding("door_to_air", "major", lid,
                                f"door {o.get('id')} ({float(o.get('width') or 0):.2f} m) on outer wall {w['id']} of "
                                f"{lid}, {_el(lv):.2f} m above the ground floor, opens into the air: no room, balcony "
                                f"or terrace behind it (a room or balcony left out, or a window read as a door)",
                                (q.x, q.y), [o.get("id")]))
    return out


def wall_in_wall(building: dict) -> list:
    """Rule 18 (pure; R09-11, real09: a 0.23 m wall from a plaster line inside the 0.46 m front walls carried 2.9 m
    gaps): a wall whose two faces lie inside the band of thicker parallel walls covering most of it
    (``twin_walls.in_band``; the reader drops those, so a finding is one it missed). Major when it carries openings."""
    from wenart.ingest.generic import twin_walls as TWW

    out = []
    for lv in building.get("levels") or []:
        walls = _walls_of(building, lv["id"])
        for w in walls:
            hosts = TWW.in_band(w, walls)
            if not hosts:
                continue
            ops = [o.get("id") for o in building.get("openings") or [] if o.get("wall_id") == w["id"]]
            out.append(_finding("wall_in_wall", "major" if ops else "minor", lv["id"],
                                f"wall {w['id']} ({float(w.get('thickness') or 0):.2f} m) lies inside the band of "
                                f"{', '.join(c['id'] for c in hosts)}: a line inside a wall read as a wall"
                                + (f"; its openings {', '.join(ops)} would be cut through the real wall" if ops else ""),
                                ((w["start"][0] + w["end"][0]) / 2.0, (w["start"][1] + w["end"][1]) / 2.0),
                                [w["id"]] + ops))
    return out


STAIR_EDGE_SIDE_M = 0.15        # stair_edge_wall: a wall's face this close to a flight's long side runs along it
STAIR_EDGE_ALONG = 0.6          # ... over this share of the flight's length
STAIR_EDGE_BEYOND_M = 0.25      # ... the rooms read this far beyond its faces


def stair_edge_wall(building: dict) -> list:
    """Rule 19 (pure; S2, 22 Nov 2026, synthetic-28): a thin wall (``walls.STAIR_EDGE_MAX_W``) along a stair flight's
    long side (its face within ``STAIR_EDGE_SIDE_M`` of the side, over ``STAIR_EDGE_ALONG`` of the flight) with no
    room of its own behind the flight: the room on the flight's side is the room beyond the wall, or a room with no
    label drawn (the flight's strip closed off as a room of its own). The reader splits such a piece at the flight's ends
    (``walls.split_stair_edges``), so a finding is one it missed."""
    from wenart.ingest.generic import walls as WL

    out = []
    for lv in building.get("levels") or []:
        lid = lv["id"]
        rooms = [(r, p) for r in _rooms_of(building, lid) for p in [_poly(r.get("polygon"))] if p is not None]

        def room_at(q):
            pt = Point(q)
            return next((r for r, p in rooms if p.contains(pt)), None)
        for f in building.get("furniture") or []:
            if f.get("level_id") != lid or f.get("type") != "stair":
                continue
            for fl in ((f.get("stair") or {}).get("flights") or []):
                try:
                    (x0, y0), (x1, y1), width = fl["start"][:2], fl["end"][:2], float(fl.get("width") or 0.0)
                except (KeyError, TypeError, ValueError):
                    continue
                length = math.hypot(x1 - x0, y1 - y0)
                if length < 0.5 or width <= 0:
                    continue
                ux, uy = (x1 - x0) / length, (y1 - y0) / length
                for w in _walls_of(building, lid):
                    t = float(w.get("thickness") or 0.0)
                    if not 0.0 < t <= WL.STAIR_EDGE_MAX_W + EPS:
                        continue
                    (a0, b0), (a1, b1) = w["start"][:2], w["end"][:2]
                    wl = math.hypot(a1 - a0, b1 - b0)
                    if wl < 1e-6 or abs(ux * (b1 - b0) / wl - uy * (a1 - a0) / wl) > math.sin(math.radians(3.0)):
                        continue
                    off = ((a0 + a1) / 2.0 - x0) * -uy + ((b0 + b1) / 2.0 - y0) * ux
                    side = 1.0 if off > 0 else -1.0
                    if abs(abs(off) - t / 2.0 - width / 2.0) > STAIR_EDGE_SIDE_M + EPS:
                        continue
                    s0, s1 = sorted(((a0 - x0) * ux + (b0 - y0) * uy, (a1 - x0) * ux + (b1 - y0) * uy))
                    along = min(length, s1) - max(0.0, s0)
                    if along < STAIR_EDGE_ALONG * length - EPS:
                        continue
                    sm = (max(0.0, s0) + min(length, s1)) / 2.0

                    def at(o, sm=sm, side=side):
                        return (x0 + ux * sm - uy * side * o, y0 + uy * sm + ux * side * o)
                    here = room_at(at(abs(off) - t / 2.0 - STAIR_EDGE_BEYOND_M))
                    there = room_at(at(abs(off) + t / 2.0 + STAIR_EDGE_BEYOND_M))
                    if here is None or there is None or (here is not there and here.get("label_raw")):
                        continue                  # outside, or a room of its own on each side: a stair-hall wall
                    out.append(_finding("stair_edge_wall", "major", lid,
                                        f"wall {w['id']} ({t:.2f} m) runs along the side of the flight of {f.get('id')} "
                                        f"over {along:.2f} of its {length:.2f} m with "
                                        + ("the same room" if here is there else f"an unlabelled room {here.get('id')}")
                                        + f" behind the flight and {there.get('id')} beyond: the flight's open side "
                                          f"(stringer and balustrade) read as a wall", at(abs(off)),
                                        [w["id"], f.get("id")] + ([here.get("id")] if here is not there else [])))
    return out


def double_leaf_walls(building: dict) -> list:
    """Rule 20 (pure; 22 Nov 2026, the user's C0086, synthetic-33): what the double-leaf rule
    (``wenart.ingest.generic.double_leaf``) would still change on the reading: two leaves of one facade read as two
    walls (major when they carry openings that face each other: one opening read twice), or an empty gap in a band
    outside a facade facing its door or window. The reader merges them, so a finding is one it missed."""
    import copy

    from wenart.ingest.generic import double_leaf as DL

    b = copy.deepcopy({k: building.get(k) or [] for k in ("walls", "openings", "rooms")})
    out = []
    for rec in DL.merge_double_leaves(b) + DL.facing_gaps(b):
        out.append(_finding("double_leaf_walls", "major" if rec["openings"] else "minor", rec["level_id"],
                            rec["text"], rec["place"], rec["walls"] + rec["openings"]))
    return out


def open_passage(building: dict) -> list:
    """Rule 21 (pure; 22 Nov 2026, the user's "build the open-passage rule", UL363, C0053, synthetic-34): a doorless gap
    with nothing drawn in it (``twins.passage_clear``) that the reading leaves at door height: the only way into a WC
    or a bathroom (minor: a door is needed for privacy and its leaf may be missing from the drawing; the open-passage
    rule keeps the opening), or a gap the rule opens up to the ceiling that the reading walls over (major: the rule did
    not run on it)."""
    from wenart.ingest import twins as TW

    walls = {w.get("id"): w for w in building.get("walls") or [] if isinstance(w, dict)}
    openings = building.get("openings") or []
    rooms = building.get("rooms") or []
    out = []
    for o in openings:
        if o.get("type") != "opening" or o.get("virtual") or o.get("open_passage") or not TW.passage_clear(o):
            continue
        case = TW.passage_case(o, rooms, walls, openings)
        width = float(o.get("width") or 0.0)
        ids = [o.get("id"), o.get("wall_id")]
        if case["wet_only"] is not None:
            r = case["wet_only"]
            out.append(_finding("open_passage", "minor", o.get("level_id"),
                                f"{o.get('id')}, a {width:.2f} m gap with nothing drawn in it, is the only way into the "
                                f"{r.get('room_type')} {r.get('id')} '{_label(r)}': kept as an opening at door height (a "
                                f"door is needed for privacy; its leaf may be missing from the drawing)",
                                o["center"][:2], ids + [r.get("id")], width_m=width))
        elif case["open"]:
            out.append(_finding("open_passage", "major", o.get("level_id"),
                                f"{o.get('id')} {case['why']}, yet the reading builds a wall over it "
                                f"({float(o.get('height') or 0.0):.2f} m high): an open passage up to the ceiling",
                                o["center"][:2], ids + [r.get("id") for r in case["sides"] if r], width_m=width))
    return out


# size tags: ``wenart.ingest.tag_grammar`` (27 Nov 2026, R09: one parser for the pipeline)
EXIT_TAG_DOOR_CM = 200          # a size tag this high or higher names a door


def _drawn_door(o: dict) -> bool:
    """A door the drawing says is a door (pure): a swing arc (an ARC among the strokes it was read from), a door block
    (its evidence's block name says door) or a door-high size tag ('105/210', its evidence rule ``size_tag``)."""
    from wenart.ingest.generic import layer_names as LN

    for e in o.get("evidence") or []:
        if any(str(x).strip().upper().startswith("ARC:") for x in str(e.get("entity") or "").split(",")):
            return True
        for name in str(e.get("block") or e.get("block_name") or "").split("/"):
            if name and LN.layer_role(name) == "door":
                return True
        from wenart.ingest import tag_grammar as TG
        m = TG.door_size(e.get("text"), EXIT_TAG_DOOR_CM)
        if e.get("rule") == "size_tag" or m is not None:
            return True
    return False


def unnamed_exit(building: dict) -> list:
    """Rule 22 (pure; 22 Nov 2026, the user's C0089 on real10 L-1, "it is not a real room and there is no doors to
    outside", UL365, synthetic-35): a door on an exterior wall that nothing in the drawing names a door (no swing arc,
    no door block, no door-high size tag: its strokes lines only, leaves opened at 90 degrees or a sliding leaf;
    ``_drawn_door``), that is the only door of a face no label names (no
    ``label_raw``): a way out of a space the drawing does not name (a light slot, a recess, a shaft), often a grille, a
    railing or a gate read as a door. Major (an exit the building may not have). A typical floor's copies are left
    out."""
    out = []
    ops = {o.get("id"): o for o in building.get("openings") or [] if o.get("id")}
    for lv in base_levels_by_height(building):
        if lv["id"] in copy_levels(building):
            continue
        lid = lv["id"]
        rooms = {r["id"]: r for r in _rooms_of(building, lid)}
        access, _links, outer, _loose = room_access(building, lid)
        for rid, oids in sorted(outer.items()):
            r = rooms.get(rid)
            if r is None or r.get("label_raw"):
                continue
            doors = [ops[x] for x in access.get(rid) or [] if (ops.get(x) or {}).get("type") == "door"]
            exits = [ops[x] for x in oids if (ops.get(x) or {}).get("type") == "door" and not ops[x].get("virtual")]
            if len(doors) != 1 or len(exits) != 1 or _drawn_door(exits[0]):
                continue
            o = exits[0]
            p = _poly(r.get("polygon"))
            area = f"{p.area:.1f} m2" if p is not None else "?"
            out.append(_finding("unnamed_exit", "major", lid,
                                f"door {o.get('id')} ({float(o.get('width') or 0):.2f} m), drawn without a swing arc, "
                                f"a door block or a door tag, is the only door of {rid} ({area}), a face no label names, "
                                f"and leads outside: a way out of a space the drawing does not name (a light slot, a "
                                f"recess, a shaft), often a grille, a railing or a gate read as a door",
                                o["center"][:2] if o.get("center") else _centre(r), [o.get("id"), rid]))
    return out


def storey_stair_risers(building: dict) -> list:
    """Rule 23 (pure; 23 Nov 2026, the stairs round, lesson UL376; real15: L1 at +7.82 m from a section whose slab
    bands were mapped onto two plans, its 17-tread stair climbing a 3.00 m storey): two storeys next to each other
    whose step no stair of the lower one can climb (``levels.model.storey_stairs``: the stair's lines, one riser fewer
    to two more, each riser 0.15-0.19 m): the storey height or the stair is misread. Major. The reader corrects the
    step only where the plans' floor marks and the stair agree (``levels.model._storey_vs_stairs``); this check says
    so for every reading, whatever gave the elevation."""
    from wenart.levels import model as LMO

    out = []
    levels = [lv for lv in base_levels_by_height(building) if lv.get("order") is not None]
    for a, c in zip(levels, levels[1:]):
        if int(c["order"]) != int(a["order"]) + 1:
            continue
        step = _el(c) - _el(a)
        stairs = LMO.storey_stairs(building, a["id"])
        tol = LMO.STAIR_STOREY_TOL_M
        if not stairs or any(lo - tol <= step <= hi + tol for _f, (lo, hi) in stairs):
            continue
        said = "; ".join(f"{f['id']} ({LMO.stair_lines(f)} lines: {lo:.2f}-{hi:.2f} m)" for f, (lo, hi) in stairs)
        f0 = stairs[0][0]
        out.append(_finding("storey_stair_risers", "major", a["id"],
                            f"{c['id']} stands {step:.2f} m above {a['id']} ({c.get('elevation_source') or 'source '
                            f'unknown'}), but no stair of {a['id']} climbs that at {LMO.STAIR_RISER_M[0]:.2f}-"
                            f"{LMO.STAIR_RISER_M[1]:.2f} m a riser: {said}: the storey height or the stair is misread",
                            ((f0.get("footprint") or {}).get("center") or [None, None])[:2]
                            if (f0.get("footprint") or {}).get("center") else None,
                            [a["id"], c["id"]] + [f["id"] for f, _r in stairs]))
    return out


def openings_overlap(building: dict) -> list:
    """Round G2 (G2-5; pure): two openings (doors, windows or gaps, not virtual) of one level on one wall line whose
    stretches overlap by more than ``door_spacing.OVERLAP_TOL_M``: one stretch read twice (a door and a gap, two
    gaps); a decision that makes the gap a door would put a door over the other. Major when both are doors."""
    from wenart.blender import door_spacing as DS
    out, seen = [], set()
    walls = {w.get("id"): w for w in building.get("walls") or []}
    for o in building.get("openings") or []:
        if o.get("merged_into"):
            continue                                     # merged into the one kept: resolved and logged (G2-5)
        for p, ov in DS.covering(building, o, walls):
            key = tuple(sorted((str(o.get("id")), str(p.get("id")))))
            if key in seen or p.get("merged_into"):
                continue
            seen.add(key)
            both = o.get("type") == "door" and p.get("type") == "door"
            c = ((float(o["center"][0]) + float(p["center"][0])) / 2.0,
                 (float(o["center"][1]) + float(p["center"][1])) / 2.0)
            out.append(_finding("openings_overlap", "major" if both else "minor", o.get("level_id"),
                                f"the {o.get('type')} {o.get('id')} ({float(o.get('width') or 0):.2f} m) and the "
                                f"{p.get('type')} {p.get('id')} ({float(p.get('width') or 0):.2f} m) of one wall cover "
                                f"the same {ov:.2f} m: one stretch read twice (keep the drawn door, else the stronger "
                                f"evidence)", c, [o.get("id"), p.get("id")], overlap_m=ov))
    return out


# --------------------------------------------------------------------------------------------------------- the run
def run(building: dict, texts_by_level: Optional[dict] = None, trust: Optional[dict] = None,
        apply: bool = True) -> list:
    """Every rule on a building (pure); the trust file applied (``apply_trust``) unless ``apply`` is False."""
    larger = label_names_larger_face(building, texts_by_level)
    mass = wall_mass(building)
    out = larger + room_type_area(building, skip={i for f in larger + mass for i in f["element_ids"]})
    out += frame_walls_and_paper_rooms(building, texts_by_level)
    out += unread_walls(building, texts_by_level)
    fake, false_ids = false_stairs(building)
    out += circulation(building, false_ids)
    out += label_vocabulary(building)
    # 6 Nov 2026, round 2
    out += facade_recess(building)
    out += fake
    out += stair_stacking(building, false_ids)
    out += mirror_twins(building)
    out += wall_across_passage(building)
    out += mass
    # 6 Nov 2026 (real21, UL331): what a drawing leaves out
    out += no_windows(building)
    out += room_without_window(building, texts_by_level)
    out += storeys_missing(building, texts_by_level, false_ids)
    # 6 Nov 2026 (user: "Make sense of the building"): the coherence of the whole building
    out += light_well_room(building, texts_by_level)
    out += well_type(building, texts_by_level)                                          # 21 Nov 2026 (RC18 round)
    out += party_wall_openings(building)
    out += core_continuity(building)
    out += no_entrance(building)
    # 12 Nov 2026 (the architect's audit): the common core
    out += stair_missing(building)
    out += lift_doors(building)
    out += core_gap(building)
    out += core_door(building)
    out += window_on_interior(building)
    out += exterior_between_rooms(building)
    out += narrow_landing(building)            # 13 Nov 2026
    out += twin_notch(building) + slab_cover(building) + terrace_support(building) + door_to_air(building)  # R09-1
    out += wall_in_wall(building)                                                                        # R09-11
    out += stair_edge_wall(building) + double_leaf_walls(building)                                    # 22 Nov 2026
    out += open_passage(building)                                                          # 22 Nov 2026 (UL363)
    out += unnamed_exit(building)                                                  # 22 Nov 2026 (UL365, C0089)
    out += storey_stair_risers(building)                                           # 23 Nov 2026 (stairs, UL376)
    out += openings_overlap(building)                                              # round G2 (G2-5)
    return apply_trust(out, trust if trust is not None else load_trust()) if apply else out


def level_texts(out_dir, building: dict, sheets: dict) -> dict:
    """``{level_id: [{text, x, y, layer, entity}]}``: the texts of each level's drawing in building metres (the CAD
    levels; a typical floor's copies share their floor's page)."""
    from wenart.reading_check import level_pages, read_level_page
    from wenart.reading_check.crossdoc import _texts_of

    from wenart.ingest.generic import labels as LB

    out = {}
    for lid, pg in level_pages(building).items():
        page = read_level_page(Path(out_dir), sheets, pg)
        if page is not None:
            # 6 Nov 2026 (reader target 4, real14): a room schedule beside the plan (a list under MAHAL, or outside the
            # walls' hull) is no label for these rules either, as for the reader (``labels.schedules``)
            pts = [tuple(w[k][:2]) for w in _walls_of(building, lid) for k in ("start", "end")]
            hull = unary_union([Point(q) for q in pts]).convex_hull.buffer(HULL_GROW_M) if len(pts) >= 3 else None
            drop = {id(t) for s in LB.schedules(page.texts, hull, tf=pg["tf"]) for t in s.pop("_runs")}
            if drop:
                page.texts = [t for t in page.texts if id(t) not in drop]
            out[lid] = _texts_of(page, pg["tf"])
    return out


def findings(out_dir, trust: Optional[dict] = None, texts: bool = True) -> list:
    """Every RC14 finding of a pipeline output (the module docstring); ``texts=False`` skips reading the drawing's
    texts (rules 2 and 4 then use the reading's own labels)."""
    out_dir = Path(out_dir)
    building = json.loads((out_dir / "building.json").read_text(encoding="utf-8"))
    sp = out_dir / "sheets.json"
    sheets = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
    tx = level_texts(out_dir, building, sheets) if texts else {}
    return run(building, tx, trust)


# --------------------------------------------------------------------------------------------------------- trust
def load_trust(path: Path = TRUST_PATH) -> Optional[dict]:
    path = Path(path)
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def apply_trust(found: list, trust: Optional[dict]) -> list:
    """Each finding gets ``trust`` ``{precision, findings, threshold}`` of its rule; a rule below the threshold, or
    never judged, writes its findings with severity ``info`` (``base_severity`` kept) and says so (in place)."""
    rules = (trust or {}).get("rules") or {}
    threshold = float((trust or {}).get("threshold") or TRUST_MIN)
    for f in found:
        if f.get("check") != CHECK or f.get("rule") not in RULES:
            continue
        if "base_message" not in f:
            f["base_message"] = f["message"]
            f["base_severity"] = f["severity"]
        k = rules.get(f["rule"]) or {}
        n, prec = int(k.get("findings") or 0), k.get("precision")
        f["trust"] = {"precision": prec, "findings": n, "threshold": threshold}
        f["severity"] = f["base_severity"]
        if f.get("structural"):
            # a structural impossibility (no way into the building at all): never demoted (review S1-21c)
            f["message"] = f["base_message"] + " [a structural impossibility: not demoted]"
        elif prec is None or n == 0:
            f["severity"] = "info"
            f["message"] = f["base_message"] + " [info only: this rule is not calibrated yet]"
        elif float(prec) < threshold:
            f["severity"] = "info"
            f["message"] = f["base_message"] + (f" [info only: rule precision {float(prec):.2f} on {n} judged "
                                                f"findings < {threshold:g}]")
        else:
            f["message"] = f["base_message"] + f" [rule precision {float(prec):.2f} on {n} judged findings]"
    return found


def finding_key(project: str, f: dict) -> str:
    """The key a judgement names a finding by: project, level, rule, part and element ids (or the level alone)."""
    ids = ",".join(f.get("element_ids") or []) or "-"
    return f"{project}|{f.get('level_id') or '-'}|{f.get('rule')}|{f.get('part') or '-'}|{ids}"


def trust_from(judgements: list, commit: Optional[str] = None, projects: Optional[list] = None,
               note: Optional[str] = None, extra: Optional[dict] = None) -> dict:
    """The trust file's content (pure) from judged findings ``[{key, project, project_status, rule, right: bool,
    reason, ...}]``: per rule ``{findings, judged_right, precision, trusted}`` over every judged finding (a judgement
    with ``counts: false`` left out), with the split by ``project_status`` (accepted, open, partial) and
    ``small_sample`` under ``SMALL_SAMPLE`` findings; ``extra`` is merged in (the calibration's history)."""
    rules = {}
    for rule in RULES:
        js = [j for j in judgements if j.get("rule") == rule and j.get("counts", True)]
        n = len(js)
        r = sum(1 for j in js if j.get("right"))
        split = {}
        for j in js:
            k = split.setdefault(j.get("project_status") or "unknown", {"findings": 0, "judged_right": 0})
            k["findings"] += 1
            k["judged_right"] += 1 if j.get("right") else 0
        rules[rule] = {"findings": n, "judged_right": r, "precision": round(r / n, 4) if n else None,
                       "trusted": bool(n) and r / n >= TRUST_MIN, "small_sample": n < SMALL_SAMPLE,
                       "by_status": split}
    out = {"note": note or ("Precision of the architectural-sense checks (RC14) per rule, judged one finding at a "
                            "time (a finding is right when it points at a real error of the reading, false when the "
                            "reading follows its drawing); a rule below the threshold, or never judged, writes its "
                            "findings with severity info. The tables were tuned on the same readings: in-sample."),
           "commit": commit, "date": _dt.date.today().isoformat(), "threshold": TRUST_MIN,
           "projects": sorted(set(projects or [j.get("project") for j in judgements if j.get("project")])),
           "rules": rules}
    out.update(extra or {})
    out["judgements"] = judgements
    return out


def save_trust(trust: dict, path: Path = TRUST_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(trust, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return path


# --------------------------------------------------------------------------------------------------------- CLI
def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m wenart.reading_check sense", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="the RC14 findings of a pipeline output")
    c.add_argument("--out", required=True, help="a pipeline output folder (building.json, sheets.json, converted/)")
    c.add_argument("--json", help="write the findings to this JSON file")
    c.add_argument("--no-texts", action="store_true", help="do not read the drawing's texts (faster)")
    c.add_argument("--raw", action="store_true", help="the findings before the trust file lowers them")
    t = sub.add_parser("trust", help="the trust file from judged findings")
    t.add_argument("--judged", required=True, help="a JSON list of judgements {key, project, rule, right, reason}")
    t.add_argument("--commit", default=None)
    t.add_argument("--extra", default=None, help="a JSON file merged into the trust file (the calibration history)")
    t.add_argument("--write", action="store_true", help=f"write {TRUST_PATH.name}")
    args = ap.parse_args(argv)
    if args.cmd == "trust":
        judged = json.loads(Path(args.judged).read_text(encoding="utf-8"))
        extra = json.loads(Path(args.extra).read_text(encoding="utf-8")) if args.extra else None
        tr = trust_from(judged, commit=args.commit, extra=extra)
        for rule, v in tr["rules"].items():
            print(f"{rule:30s} {v['findings']:4d} findings, {v['judged_right']:4d} right, precision "
                  f"{v['precision'] if v['precision'] is not None else '-'}, trusted {v['trusted']}")
        if args.write:
            print(save_trust(tr))
        return 0
    out_dir = Path(args.out)
    building = json.loads((out_dir / "building.json").read_text(encoding="utf-8"))
    sp = out_dir / "sheets.json"
    sheets = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
    tx = {} if args.no_texts else level_texts(out_dir, building, sheets)
    res = run(building, tx, apply=not args.raw)
    for f in res:
        print(f"{f['rule']:28s} {f['severity']:6s} {str(f.get('level_id') or '-'):6s} {f['message']}")
    counts = {s: sum(1 for f in res if f["severity"] == s) for s in ("major", "minor", "info")}
    print(f"{len(res)} findings: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if args.json:
        Path(args.json).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
