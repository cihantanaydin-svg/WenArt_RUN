"""Furniture and site decor of the generic plan core (docs/milestone7.md §2.8, §2.5): clusters, composites, rules.

A real plan draws furniture as loose strokes with no block names (real01) or as DXF INSERTs; either way the
footprint must come from the geometry and the type from a rule, a block name or two agreeing AI passes:

1. **Strokes considered**: every stroke except the wall primitives, the strokes the openings own, the dimension
   strokes and glyph strokes inside text boxes (grown 10 %; a vector stroke only when all of it lies in one and it
   is no piece's outline passing under the text, ``under_text``; a raster segment by itself). Polylines and closed
   paths are split into segments, and a
   segment is wall outline (dropped) when >= 90 % of its length lies within 20 mm of the bridged wall geometry (wall
   rectangles plus every opening rectangle) - real01's 94.7 m outline polyline runs across every window and door gap,
   so the whole stroke would never pass a 90 % test against the walls alone - or when >= 50 % of it lies inside the
   wall material (jamb lines crossing a wall). Dropped segments that close a piece's contour (a headboard 9 mm off the
   wall face) are given back to that piece. Segments inside the building outline are furniture strokes; the others
   are site strokes. A furniture segment that is straight, longer than 4.5 m and runs out of the building outline (the
   roof ridge on synthetic-07's attic plan, a grid axis) is dropped: it would chain every piece and door leaf it
   touches.
2. **Clusters**: union-find over segments closer than 20 mm (dots included); a cluster whose bbox lies >= 80 % inside
   another merges into it unless it is a closed polygon with both sides >= 0.3 m that fits a size-table type (a sink or
   hob in a counter stays its own piece) - but not when a closed contour of the container encloses it and it is the
   container's inner outline (>= 40 % of that contour's area: a bed's double outline, a table's inlay) or a detail
   on it (spanning < 60 % of the contour's short side: pillows on a bed). Clusters with both sides < 0.20 m are
   details (counted, dropped).
3. **Deterministic types**: *stair* (merged collinear tread strokes, split at a perpendicular divider crossing >= 80 %
   of them; each side with >= 5 equal, evenly spaced segments 0.20-0.35 m apart is a flight); *kitchen counter* (a
   chained polyline of >= 2 straight legs whose ends lie within 50 mm of a wall face, parallel to walls at 0.45-0.75 m:
   one piece per leg, the corner square to the longer leg; segments with an end on a wall face and perpendicular to
   it are the run's end caps); *block name* (DXF INSERT keywords, checked against the size table).
4. **Composite split**: a cluster that fits no size-table type, or that holds >= 2 top-level closed contours >= 0.20 m
   on both sides, is split. Closed contours are chains of strokes joined end to end (within 5 mm), polygonised and
   filled: a nightstand whose edge merely lies along the bed's edge keeps its own contour; contours overlapping < 15 %
   of the smaller are separate; equal-sized contours that touch each other (sofa cushions, wardrobe doors) are parts of
   one piece. Each top-level contour plus the strokes inside it seeds a piece; the remaining strokes are re-clustered
   at 2 mm (strokes joined end to end stay together) after the seed rings are removed and join the seed whose polygon
   contains them or the piece within 20 mm; edge contact never merges two pieces. Parts that fit no type and cannot
   be split stay **one composite** (``unknown``, ``unverified``, "possible group of N pieces"), never typed as one
   table or bed. A cluster drawn only by DXF block content splits by INSERT instance first (one piece per instance
   of a furniture-named block: a WC's tank and bowl stay one piece, DINING-6 gives its table and each CHAIR).
   Pieces whose outline a circle fits for >= 90 % get ``details`` ``shape "round"`` and ``circle_fit`` (§6.4).
5. Everything else is an **AI candidate** (§3): ``unknown``, ``unverified``, ``type_method "none"`` until two passes
   agree. Clusters > 4.5 m on a side are ``unknown``/``unverified`` and never asked.
6. **Site decor**: clusters outside the building outline: green fills or radial clusters -> ``plant``; edge and
   boundary lines (< 50 mm wide or > 4.5 m long) are not decor; else ``other``.

All coordinates are page metres (y up); ``box`` is in page units when ``units_to_m`` is given.

Milestone 11 (docs/milestone11.md §1.2 U8, U10, U12): the counter rule never reads a block's own strokes; a table
drawn with its chairs (a named table block, or an unknown composite) is split into the table and one chair per
chair part facing it (``split_table_chairs``); a kitchen cluster whose counter run is a closed outline along the
walls is split into counter legs, a peninsula (``kitchen_island``), the named hob and sink blocks and the rest
(``kitchen_split``). Only pieces that were never asked are split, so the AI candidates stay as they were.

Milestone 12 (docs/milestone12.md §4.1 D7, track R; section "Milestone 12" at the end of this file): layer words
and symbol shapes (room-number circle, door swing, north arrow) mark pieces that are not furniture
(``whole_symbol``; ``reading.read_furniture`` moves them to ``building["symbols"]``); the Turkish/English block
words of M12 (``BLOCK_KEYWORDS_M12``) type pieces after the answers only, so earlier questions keep their keys and
hashes; an untyped cluster is re-read (``reread``: symbol strokes out, counter runs, one part per block instance and
stroke group, each typed on its own); its unknown parts that fit a type are asked under content keys
(``extra_candidate``, ``extra_key``); a named block with a stray axis line keeps the named footprint
(``trim_stray_lines``).

Fix round after P4b (17 Oct 2026; pod P4b, real03). What: an unnamed single-part piece (an AI candidate) drawn with a
straight axis line through its middle that sticks out of its closed outline at both ends gets the footprint of the
outline without that line (``trim_axis_lines``: at most ``STRAY_MAX`` lines parallel to the plan axes, crossing the
outline within ``AXIS_CENTRE_SHARE`` of its centre and sticking out at least ``AXIS_OVERHANG_M`` at both ends; the
other strokes within ``AXIS_BOX_M`` of the outline's box; only when the trimmed size fits a size-table type). The
evidence note names the lines and the size with them; the candidate keeps ``axis_lines`` and ``untrimmed_size`` in
its details. Why: real03's six bathroom vanities (washbasin, tap, drain) carry an axis line through the drain, so
their footprints were 0.85 x 0.80 m and 1.00 x 0.85 m instead of 0.50 x 0.80 m and 1.00 x 0.50 m. Washbasin was then
out of their size range: it was missing from the question's choices and from the room's missing-member rule, so both
models answered shower and 6 of 8 bathrooms ended without a washbasin. Pieces without such a line, and named blocks
(``trim_stray_lines``), are read as before.

Fix round after P5 (22 Oct 2026; pod P5, real04). What:

- **A coat closet is no table with chairs** (``hanging_rail`` in ``split_table_chairs``): a split whose table outline
  holds a hanging rail (a straight stroke along the long axis, at least ``RAIL_SHARE`` of its length, within
  ``RAIL_OFFSET_SHARE`` of its depth off the centre line) crossed by at least ``HANGER_MIN`` hangers (strokes or arcs
  across ``HANGER_ACROSS`` of the depth, never wall to wall like plank lines, at most ``HANGER_ALONG_M`` along the
  rail) is one ``wardrobe`` rule item (``table_chair_items``, ``_split_named``: the outline's footprint, every stroke of
  the part as its evidence, note ``CLOSET_NOTE``); its "chairs" are its strokes, no pieces. Geometry only, never size.
  Why: real04's (and real02's) corridor coat closet (a 1.52 x 0.60 m box with a rail and hangers) was split into the
  coffee table f_L1_021 and the chairs f_L1_022 (through the wall into the terrace) and f_L1_023; the twin hall the
  same; the agent then marked one twin "a stair". The real strokes were not available in this session (no DWG
  converter here): the rule is pinned on a synthetic closet, and the run on the pod must show f_L1_021..026 as two
  wardrobes (real02: its first closet's hanger blocks were split off by the re-read, so it may stay a split there).
- **The bed-pillow rule is for beds only** (``HEAD_RULE_TYPES``, ``_drop_rule`` in ``_block_item``): "head = side with
  >= 2 small closed shapes" found the arm ends or cushions of koltuk sofa blocks and turned real04's and real02's oyun
  sofas f_L1_009..012 and salon armchairs f_L-1_049/050 to face away from their tables. A block-named sofa or
  armchair with no other front gets one from its own lines (``seat_back_front``: the back strip and the two arms are
  lines ``SEAT_LINE_M`` inside three sides; the front is the one open side, a long side for a sofa), else none: the
  reading then turns it to its coffee table (``reading._front_of``).

Fix round after P6a (22 Oct 2026; pod P6a, real04; strokes read from the DWG with LibreDWG 0.14 in this session). What:

- **A hanger is the group of pieces that touch** (``hanging_rail``, ``HANGER_JOIN_M``): the inside pieces are grouped
  by touching (5 mm) and each group is judged as a whole (across the rail, ``HANGER_ACROSS`` of the depth, at most
  ``HANGER_ALONG_M`` along it); the rail's lines and the outline's sides never join two hangers. Why: real04 draws
  each hanger as a hook loop around the double rail (0.07 m across) and two bulged arms that end on the loop, short
  of the rail, so the P5 rule (one stroke at a time) found no hanger and f_L1_021 / f_L1_024 stayed a coffee table
  with two "chairs" (the closet's side lines, one through the wall into the terrace). Now 14 hangers each: two
  1.52 x 0.60 m wardrobes, no chairs.
- **A table with its chairs on a rug outline** (``rug_outline``, ``split_table_chairs``, ``rug_mark_item``;
  CLAUDE.md "a rug outline read as a piece", "a table footprint that includes its chairs"): the largest ring of a part
  (a contour, or one stroke whose ends lie within ``RUG_GAP_M``) that covers ``RUG_MIN_M2``, fills less than
  ``RUG_FILL_MAX`` of its minimum rectangle (never a bed, table, sofa or wardrobe outline) and holds everything else
  of the part ``RUG_CLEAR_M`` inside it is taken off before the table + chairs split. When the rest is a table with
  chairs, the table (``shape: round`` when a circle fits its outline), the chairs facing it and a rug mark (an
  ``unknown`` item with ``not_furniture: {"as": "rug"}``: not built, ``inferred_as: rug``, explained) are made, also
  for a single-part piece whose box fits a type (the gate of ``furniture`` split only composites and pieces fitting
  no type). Why: real04's play-room sets f_L1_017/018 (one 1.63 x 1.52 m block each: an open rug curve around a
  0.80 m round table and two chairs) fit a double bed, were asked with the choices bed / stair / unknown /
  not_furniture, stayed unknown and were marked not furniture by the agent (P5 and P6a). They are no longer asked:
  the later candidates of the page renumber, and their answers follow their crops (``recognition.answers``: by input
  hash).
- **A chair diagonal to a round table** (``chair_footprint``): a chair whose centre lies within the table's box on
  both axes stands on the side its offset from the table's centre points to (it always faced 180 deg and grew west),
  so the chairs of mirrored twin blocks are mirror images and the twin rooms still pair (else the U16 twin copy
  left real04's second play-room bench untyped).

Fix round after P6b (23 Oct 2026; F_reading's ask, narrowed). What: in a re-read cluster (``reread``), a group of
strokes on a structure layer (``layer_kind`` "structure": ``... - BA``, ``KOLON``, ``PERDE``, ...) thinner than
``LINE_DETAIL_M`` (``short_side``: a line, not an outline) is no column: it is dropped like every other drawn line of
the re-read, and the page notes name its strokes. Every structure group with an outline stays a column (a not-built
obstacle) as before. Why: the end lines of real03's shear-wall outlines ('MYD - BA', INSERT:7C9C9/22/21..35) lie on
a wall's end face once the lined gaps split the thick run; the re-read kept each as a "column" of 0.85 x 0.00 m or
0.30 x 0.00 m (six on the replay of this round, four in P4b and P6b), listed under Inferred as columns. F_reading
asked for every wall-hint-layer stroke (``dxf_generic.is_wall_hint_layer``) to be dropped from the furniture; that is
not safe: real02 / real04 draw their 0.40 m columns on 'A-BA' (kept as obstacles) and a stair on 'A-merdiven
betonarme', and the layer words read DUVAR / WALL strokes as symbols already. Checked on the replays of real02 (P4a
answers), real03 (P6b) and real04 (P6a): only real03's six lines change.

Reading fixes of 26 Oct 2026 (user: "fix should be general, it is not a fix for real06, it must be a fix for the
project"; real06 is the test case, tests/test_reading_sense_20261026.py). What:

- **One seat, not a table with chairs** (``seat_part``, ``whole_seat_type``, ``seat_front``, ``one_seat`` in
  ``split_table_chairs``; ``table_chair_items`` makes the seat): when the whole part is seat-sized (``SEAT_WHOLE_TYPES``:
  an armchair, else a sofa, by the size table) and every "chair" around the outline hugs it (at least ``SEAT_HUG_M``
  of its strokes within ``SEAT_GAP_M`` of it, along ``SEAT_SIDE_SHARE`` of one side) and either reaches less than
  ``SEAT_PART_DEPTH_M`` from it or, grown to a chair's depth, would lie ``SEAT_CUT_SHARE`` inside it (a chair tucked
  at a dining table covers a stretch of its side only), the outline is a seat cushion and the parts its arms and back:
  one seat rule item (all the strokes as evidence; the front is the cushion's one free side, or the one opposite the
  clearly longer held side, else none: the reading turns it to its coffee table). When only some parts hug the
  outline, the part is no table with chairs (no split). A part that is not seat-sized is split as before (a dining
  chair drawn open towards its table touches it at two line ends only; a closed chair abutting the table is 0.45 m
  deep). The core's "context before AI" split never overrides the AI passes with a seat; a table-named block is not
  split into a seat. Why: real06's armchair block (a 0.77 x 0.62 m cushion with 0.14 m strips along two sides, drawn
  five times, four of them at 29.5 / 119.5 / 150.5 deg) became five dining tables with two chairs each, every "chair"
  cutting its "table" by 0.30-0.39 m, around a round table the AI called a floor lamp.
- **A counter needs a sink, hob or fridge, or an L / U run** (``counter_run_evidence``, used by ``furniture`` on
  ``counter_rule``'s legs and by the re-read's front-line runs): two legs along two walls that meet at a corner, or a
  sink's drain or a hob's burners drawn in a leg (``kitchen_signs``: full circles ``DRAIN_RADIUS_M`` /
  ``BURNER_RADIUS_M``, at least ``HOB_BURNERS``), or a kitchen block within ``KITCHEN_NEAR_M``. One straight 0.45-0.75 m
  deep run along one wall without any of these is no counter (noted; the piece is read like any other: a wardrobe,
  shelf or sideboard by size and room). Why: real06's guest room upstairs got two "kitchen counters" (f_L1_003, the
  inner outline of its wardrobe, and f_L1_004) and then a kitchen zone, with no sink, hob or fridge drawn.
- **A kitchen run drawn as one outline of lines** (``_counter_runs``): an outline of more than four strokes is read
  as a counter run when a sink's drain or a hob's burners are drawn inside it; three or more burner circles in a
  counter leg are its hob (``stove`` rule item). Unknown pieces carry ``details["kitchen_signs"]`` for the reading's
  kitchen-outline rule. Why: real06's kitchen run f_L0_002 (3.99 x 2.40 m, LINEs, sink and hob circles) stayed an
  unbuilt box that "fits no size-table type".

Bathroom sense of 26 Oct 2026 (user: "fix should be general"; tests/test_bathroom_sense_20261026.py). What: a vector
stroke that lies whole in a text box is a glyph, unless it is a piece's outline passing under the text
(``under_text``): the strokes in the text boxes joined end to end form chains, and a chain is kept as drawing when every
free end of it (at least ``UNDER_TEXT_JOINS``) joins the end of a stroke outside the boxes, those ends are joined to
each other by the outside strokes (the chain closes a ring) and a closed contour through it is at least
``CONTOUR_MIN_M`` on both sides. The page notes name the strokes kept. Why: real06's ground-floor bathroom has the text
"50" (0.13 x 0.10 m) written over the bottom arc of the basin's ellipse (ARC:2958A9, 0.11 m long, wholly inside it);
dropped as a glyph, the ellipse did not close, so it did not keep its own piece (``_keeps_own_piece``) and merged into
the vanity and quadrant-shower outline (a 2.54 x 1.01 m untyped piece): the drawn basin was never built and the
completion added one elsewhere. The upper floor, drawn without that text, read its basin (f_L1_029). Glyphs (strokes
that end inside the text, closed letters) and lines under a text that close no piece's outline stay out, so the other
pieces keep their clusters and their questions (real06: the basin, typed by its upper-floor twin, and the
three-seat sofa by the salon window, whose outline the text "160" cut so the rug outline swallowed it, a new question;
nothing else changes; real01-real04 read the same).
"""
from __future__ import annotations

import hashlib
import math
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box as sbox
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree

from wenart import building as B
from wenart.ingest.generic import topology as TP
from wenart.ingest.generic.model import Stroke
from wenart.ingest.model import FurnitureItem, OpeningItem, WallItem

OUTLINE_NEAR_M = 0.02
OUTLINE_SHARE = 0.9
WALL_MATERIAL_SHARE = 0.5
TEXT_GROW = 0.10
UNDER_TEXT_JOINS = 2           # 26 Oct 2026: a stroke chain in a text box joined to the drawing at both ends is drawing
CHAIN_M = 0.005
CLUSTER_M = 0.02
RECLUSTER_M = 0.002
CONTAIN_SHARE = 0.8
CONTAIN_KEEP_SIDE_M = 0.3
DETAIL_M = 0.20
LINE_DETAIL_M = 0.05           # a cluster whose minimum rectangle is thinner than this is a drawn line, not furniture
MAX_SIDE_M = 4.5
OVERSIZE_SPLIT_MAX_SEGS = 4000     # an oversized cluster with more segments is not split (time bound)
CONTOUR_MIN_M = 0.20
CONTOUR_OVERLAP = 0.15
ATTACH_M = 0.02
SNAP_DEG = 3.0
FOOTPRINT_CONFIDENCE = 0.9
SIZE_TOLERANCE = 0.15

STAIR_MERGE_M = 0.005
STAIR_DIVIDER_SHARE = 0.8
STAIR_MIN_TREADS = 5
STAIR_STEP_M = (0.20, 0.35)
STAIR_STEP_TOL = 0.10
TREAD_LENGTH_M = (0.5, 3.0)    # an isolated tread line spans a flight 0.5-3.0 m wide (size table: stair 0.7-3.0 m)
TREAD_ALIGN_M = 0.01           # equal tread lines: both ends within 10 mm (the stair rule's flight sides)
TREAD_WALL_M = 0.03            # the tread area, shrunk by 30 mm, must hold no wall
NOSING_M = 0.06                # Milestone 10 (real02): a tread drawn as a nosing strip, two lines <= 60 mm apart
LOOSE_TREAD_M = 0.4            # ... and treads cut by the stair's break line: the loose rule takes lines >= 0.4 m
LOOSE_OVERLAP = 0.8            # ... whose extent overlaps the flight's by >= 80 % of the shorter
# 23 Nov 2026 (stairs round, lesson UL375): the stair rule's general fixes, every drawing source alike
STAIR_MAX_M = 6.0              # a stair's longest side (size table: 1.5-6.0 m): a straight flight of a whole storey (17-19
                               # risers at 0.27-0.30 m, 4.6-5.7 m) is longer than any piece of furniture (MAX_SIDE_M)
ANGLED_MIN_DEG = 1.0           # a flight turned at least this much off the plan's axes is read in its own frame
ANGLED_BUCKET_DEG = 0.5        # ... the frame of its most numerous parallel lines (this wide a bucket)
STAIR_GLYPH_MIN_M = 0.4        # a straight line on a stair layer this long under a text is a tread, never a glyph
STRAIGHT_SKEW_DEG = 1.0        # a line this far askew is still on its axis for the stair rule (an outline drawn askew)
STRAIGHT_SKEW = math.tan(math.radians(STRAIGHT_SKEW_DEG))
COUNTER_END_M = 0.05
COUNTER_DEPTH_M = (0.45, 0.75)
FRONT_WALL_M = 0.25
# Block-named pieces (``_block_item``): types without a front (recognition.symbols.FRONTLESS_TYPES) and types whose
# back is their long side, which may take the corner rule (``corner_back_front``; not beds, toilets, baths: their
# back is a short side or they have none).
FRONTLESS_BLOCK_TYPES: tuple[str, ...] = ("table_dining", "table_coffee", "side_table", "floor_lamp", "potted_plant")
LONG_BACK_TYPES: tuple[str, ...] = ("washbasin", "wardrobe", "kitchen_counter", "sink_kitchen", "sofa", "tv_unit",
                                    "bookshelf", "dresser", "sideboard", "console_table", "shoe_cabinet",
                                    "display_cabinet", "tall_cabinet", "wall_cabinet", "desk")
CORNER_LONG_RATIO = 1.25
ROUND_SHARE = 0.9              # §6.4: round when a circle fits >= 90 % of the outline
L_ARM_M = (0.5, 1.3)           # Milestone 10: an L outline (the corner sofa) with both arms 0.5-1.3 m deep ...
L_NOTCH_SHARE = 0.15           # ... the open corner >= 15 % of its box ...
L_REST_SHARE = 0.08            # ... and <= 8 % of the box left open elsewhere (rounded or stepped corners)
L_BOX_M = 0.05
ROUND_TOL_M = 0.01
ROUND_TOL_REL = 0.03

# Built-in size table, used when wenart/recognition/size_table.yaml is missing or unreadable: plausible footprint
# (width range, depth range) in metres, either orientation, +15 % tolerance applied by ``fits``. Sources: standard
# furniture sizes (Neufert, manufacturer ranges), the synthetic block table (wenart/synthetic/blocks.py) and the
# real01 reference (tests/fixtures/real01_reference.yaml).
FALLBACK_SIZE_TABLE: dict[str, tuple[tuple[float, float], tuple[float, float]]] = {
    "bed_single": ((0.8, 1.2), (1.8, 2.2)),
    "bed_double": ((1.35, 2.0), (1.85, 2.25)),
    "sofa": ((1.2, 3.0), (0.7, 1.1)),
    "armchair": ((0.6, 1.1), (0.6, 1.1)),
    "table_dining": ((0.7, 1.2), (0.8, 2.6)),
    "table_coffee": ((0.4, 1.2), (0.6, 1.4)),
    "desk": ((0.9, 2.0), (0.5, 0.9)),
    "chair": ((0.35, 0.65), (0.35, 0.65)),
    "wardrobe": ((0.8, 3.0), (0.5, 0.7)),
    "kitchen_counter": ((0.6, 5.0), (0.5, 0.75)),
    "kitchen_island": ((1.0, 2.5), (0.6, 1.2)),
    "fridge": ((0.55, 0.95), (0.55, 0.8)),
    "stove": ((0.45, 0.95), (0.5, 0.7)),
    "sink_kitchen": ((0.45, 1.2), (0.4, 0.6)),
    "washbasin": ((0.4, 0.9), (0.35, 0.6)),
    "toilet": ((0.35, 0.5), (0.55, 0.8)),
    "shower": ((0.7, 1.6), (0.7, 1.2)),
    "bathtub": ((1.4, 1.9), (0.65, 0.9)),
    "tv_unit": ((1.0, 2.4), (0.3, 0.6)),
    "bookshelf": ((0.6, 2.0), (0.25, 0.45)),
    "nightstand": ((0.35, 0.65), (0.3, 0.55)),
    "dresser": ((0.8, 1.6), (0.4, 0.6)),
    "washing_machine": ((0.55, 0.7), (0.55, 0.7)),
    "stair": ((0.7, 3.0), (1.5, 6.0)),
    "side_table": ((0.3, 0.7), (0.3, 0.7)),
    "floor_lamp": ((0.25, 0.6), (0.25, 0.6)),
    "potted_plant": ((0.2, 1.0), (0.2, 1.0)),
    # Milestone 10 (docs/milestone10.md §1.1; size_table.yaml has the sources).
    "sofa_corner": ((1.8, 4.0), (1.4, 3.0)),
    "chaise": ((0.55, 0.95), (1.3, 2.0)),
    "ottoman": ((0.35, 1.0), (0.35, 1.0)),
    "bench": ((0.8, 2.0), (0.3, 0.55)),
    "bar_stool": ((0.3, 0.5), (0.3, 0.5)),
    "office_chair": ((0.5, 0.75), (0.5, 0.75)),
    "console_table": ((0.7, 1.6), (0.25, 0.45)),
    "crib": ((0.6, 0.85), (1.15, 1.5)),
    "bunk_bed": ((0.85, 1.2), (1.9, 2.2)),
    "sideboard": ((1.0, 2.4), (0.35, 0.55)),
    "shoe_cabinet": ((0.5, 1.4), (0.2, 0.4)),
    "display_cabinet": ((0.5, 1.6), (0.3, 0.55)),
    "tall_cabinet": ((0.3, 1.2), (0.3, 0.7)),
    "wall_cabinet": ((0.3, 1.2), (0.25, 0.4)),
}

# Milestone 10 block-name words (docs/milestone10.md §1.1), tried before BLOCK_KEYWORDS: only words that name the
# type in English or Turkish (Turkish letters folded to ASCII, spaces and hyphens read as "_"); words of up to four
# letters must be a whole word of the name (BANK is a bench, BANKO a counter). The generic words YATAK (bed) and
# MASA (table) are tried after BLOCK_KEYWORDS (YATAK_TEK, YEMEK_MASASI say more), and BLOCK_KEYWORDS' KOLTUK
# (armchair in M7) is read as a seat: armchair or sofa by the size table, the corner sofa for an L outline.
BLOCK_KEYWORDS_M10: tuple[tuple[str, str], ...] = (
    # A TV console is the M7 TV unit, not a console table (review #15: "TV konsolu" is the Turkish name of a TV unit).
    ("TV_KONSOL", "tv_unit"), ("TVKONSOL", "tv_unit"), ("TV_CONSOLE", "tv_unit"), ("TVCONSOLE", "tv_unit"),
    ("KOSE_KOLTUK", "sofa_corner"), ("KOSEKOLTUK", "sofa_corner"), ("CORNER_SOFA", "sofa_corner"),
    ("SECTIONAL", "sofa_corner"), ("CHAISE", "chaise"), ("SEZLONG", "chaise"), ("OTTOMAN", "ottoman"),
    ("PUF", "ottoman"), ("POUF", "ottoman"), ("BENCH", "bench"), ("BANK", "bench"), ("BAR_STOOL", "bar_stool"),
    ("BARSTOOL", "bar_stool"), ("BAR_TABURE", "bar_stool"), ("OFFICE_CHAIR", "office_chair"),
    ("CALISMA_SANDALYE", "office_chair"), ("OFIS_KOLTU", "office_chair"), ("OFIS_SANDALYE", "office_chair"),
    ("CONSOLE", "console_table"), ("KONSOL", "console_table"), ("CRIB", "crib"), ("BESIK", "crib"),
    ("BUNK", "bunk_bed"), ("RANZA", "bunk_bed"), ("SIDEBOARD", "sideboard"), ("BUFE", "sideboard"),
    ("SHOE", "shoe_cabinet"), ("AYAKKABI", "shoe_cabinet"), ("VITRIN", "display_cabinet"),
    ("DISPLAY_CABINET", "display_cabinet"), ("TALL_CABINET", "tall_cabinet"), ("BOY_DOLAB", "tall_cabinet"),
    ("WALL_CABINET", "wall_cabinet"), ("UST_DOLAP", "wall_cabinet"), ("USTDOLAP", "wall_cabinet"),
)
BLOCK_GENERIC_M10: tuple[tuple[str, str], ...] = (("YATAK", "bed"), ("MASA", "table"))
# Milestone 12 (docs/milestone12.md §4.1 D7): more Turkish and English words, tried first, matched like the M10 words
# (folded: İ/ı -> I, Ş -> S, Ç -> C, ...; words of up to four letters only as a whole word of the name). The more
# specific word comes first (DISHWASHER before WASHER, ALT_DOLAP before the M7 DOLAP). A dishwasher (BULAŞIK
# makinesi) is a base unit of the counter run: a kitchen counter piece.
BLOCK_KEYWORDS_M12: tuple[tuple[str, str], ...] = (
    ("DISHWASHER", "kitchen_counter"), ("BULASIK", "kitchen_counter"), ("ALT_DOLAP", "kitchen_counter"),
    ("ALTDOLAP", "kitchen_counter"), ("WASHING_MACHINE", "washing_machine"), ("WASHER", "washing_machine"),
    ("DRYER", "washing_machine"), ("KURUTMA", "washing_machine"), ("CAMASIR", "washing_machine"),
    ("REFRIGERATOR", "fridge"), ("BUZDOLAB", "fridge"), ("FIRIN", "stove"), ("OVEN", "stove"), ("COOKER", "stove"),
    ("EVYE", "sink_kitchen"), ("VANITY", "washbasin"), ("LAVATORY", "washbasin"), ("JAKUZI", "bathtub"),
    ("BERJER", "armchair"), ("CEKYAT", "sofa"), ("GARDIROP", "wardrobe"), ("GARDROP", "wardrobe"),
    ("CLOSET", "wardrobe"), ("KOMODIN", "nightstand"), ("BOOKCASE", "bookshelf"), ("SHELF", "bookshelf"),
    ("DRESSER", "dresser"), ("ORTA_SEHPA", "table_coffee"), ("YAN_SEHPA", "side_table"), ("TELEVIZYON", "tv_unit"),
    ("TV_UNITE", "tv_unit"), ("TABURE", "bar_stool"), ("SAKSI", "potted_plant"), ("BITKI", "potted_plant"),
    ("ABAJUR", "floor_lamp"), ("LAMBADER", "floor_lamp"),
)
SEAT_KEYWORDS = ("KOLTUK",)
WHOLE_WORD_MAX = 4
_FOLD = str.maketrans({"İ": "I", "ı": "i", "Ş": "S", "ş": "s", "Ğ": "G", "ğ": "g", "Ü": "U", "ü": "u", "Ö": "O",
                       "ö": "o", "Ç": "C", "ç": "c", " ": "_", "-": "_"})

# DXF block-name keywords (§2.8), English then Turkish (wenart/synthetic/blocks.py); first match wins, so the more
# specific words come first (ARMCHAIR before CHAIR, CHAIR before DINING, BEDSIDE before BED).
BLOCK_KEYWORDS: tuple[tuple[str, str], ...] = (
    ("ARMCHAIR", "armchair"), ("CHAIR", "chair"), ("NIGHTSTAND", "nightstand"), ("BEDSIDE", "nightstand"),
    ("SOFA", "sofa"), ("DINING", "table_dining"), ("COFFEE", "table_coffee"), ("BED-DOUBLE", "bed_double"),
    ("BED_DOUBLE", "bed_double"), ("BED-SINGLE", "bed_single"), ("BED_SINGLE", "bed_single"), ("BED", "bed"),
    ("TABLE", "table"), ("WC", "toilet"), ("TOILET", "toilet"), ("BASIN", "washbasin"), ("SINK", "sink_kitchen"),
    ("WARDROBE", "wardrobe"), ("FRIDGE", "fridge"), ("STOVE", "stove"), ("HOB", "stove"), ("BATH", "bathtub"),
    ("SHOWER", "shower"), ("DESK", "desk"), ("TV", "tv_unit"), ("PLANT", "potted_plant"), ("LAMP", "floor_lamp"),
    ("KANEPE", "sofa"), ("KOLTUK", "armchair"), ("SEHPA", "table_coffee"), ("YEMEK_MASASI", "table_dining"),
    ("SANDALYE", "chair"), ("TV_UNITESI", "tv_unit"), ("KITAPLIK", "bookshelf"), ("YATAK_CIFT", "bed_double"),
    ("YATAK_TEK", "bed_single"), ("KOMIDIN", "nightstand"), ("DOLAP", "wardrobe"), ("SIFONYER", "dresser"),
    ("CALISMA_MASASI", "desk"), ("TEZGAH", "kitchen_counter"), ("BUZDOLABI", "fridge"), ("OCAK", "stove"),
    ("EVIYE", "sink_kitchen"), ("LAVABO", "washbasin"), ("KLOZET", "toilet"), ("DUS", "shower"), ("KUVET", "bathtub"),
    ("CAMASIR_MAK", "washing_machine"),
)


# --------------------------------------------------------------------------
# Size table
# --------------------------------------------------------------------------

def load_size_table() -> tuple[dict, str]:
    """(table, source): ``wenart/recognition/size_table.yaml`` (area Y) when present and readable, else the
    built-in FALLBACK_SIZE_TABLE. Accepted YAML shapes: ``{types: {t: {width: [lo, hi], depth: [lo, hi]}}}`` or the
    same without ``types``; ``width_m``/``depth_m`` keys are accepted too."""
    path = Path(__file__).resolve().parents[2] / "recognition" / "size_table.yaml"
    if path.exists():
        try:
            import yaml

            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            types = data.get("types", data) if isinstance(data, dict) else {}
            table = {}
            for name, spec in types.items():
                if not isinstance(spec, dict):
                    continue
                w = spec.get("width", spec.get("width_m"))
                d = spec.get("depth", spec.get("depth_m"))
                if isinstance(w, (list, tuple)) and isinstance(d, (list, tuple)) and len(w) == 2 and len(d) == 2:
                    table[name] = ((float(w[0]), float(w[1])), (float(d[0]), float(d[1])))
            if table:
                return table, "wenart/recognition/size_table.yaml"
        except Exception:                                  # unreadable: the built-in table, said so in the notes
            pass
    return dict(FALLBACK_SIZE_TABLE), "built-in size table (symbols.FALLBACK_SIZE_TABLE)"


def fits(table: dict, ftype: str, size) -> bool:
    """Whether a footprint (a, b) fits ``ftype``'s range in either orientation (+15 %)."""
    if ftype not in table:
        return False
    (w0, w1), (d0, d1) = table[ftype]
    a, b = size

    def inside(v, lo, hi):
        return lo / (1 + SIZE_TOLERANCE) <= v <= hi * (1 + SIZE_TOLERANCE)
    return (inside(a, w0, w1) and inside(b, d0, d1)) or (inside(a, d0, d1) and inside(b, w0, w1))


def fitting_types(table: dict, size, shape: Optional[str] = None) -> list[str]:
    """Types whose size range fits (``stair`` never: the stair rule decides); a shaped type (the corner sofa) only
    for its drawn shape (``recognition.symbols.SHAPED_TYPES``)."""
    from wenart.recognition.symbols import shape_allows
    return [t for t in table if t != "stair" and fits(table, t, size) and shape_allows(t, shape)]


# --------------------------------------------------------------------------
# Segments
# --------------------------------------------------------------------------

@dataclass
class Seg:
    id: str                    # stroke id, "#k" appended for a polyline piece
    stroke: Stroke
    pts: list[tuple[float, float]]
    geom: object
    curve: bool                # an arc / curve kept whole
    dot: bool = False

    @property
    def length(self) -> float:
        return self.geom.length


def _segments(strokes: list[Stroke], drop: set) -> list[Seg]:
    out = []
    for st in strokes:
        if st.id in drop or not st.pts:
            continue
        pts = list(st.pts)
        if len(set(pts)) == 1:
            out.append(Seg(st.id, st, [pts[0]], Point(pts[0]), False, dot=True))
            continue
        curved = st.kind in ("arc", "circle", "curve") or st.arc is not None
        if curved:
            ring = pts + [pts[0]] if st.closed and len(pts) > 2 else pts
            out.append(Seg(st.id, st, ring, LineString(ring), True))
            continue
        if st.closed and len(pts) > 2:
            pts = pts + [pts[0]]
        if len(pts) == 2:
            out.append(Seg(st.id, st, pts, LineString(pts), False))
            continue
        for k, (a, b) in enumerate(zip(pts, pts[1:])):
            if a == b:
                continue
            out.append(Seg(f"{st.id}#{k}", st, [a, b], LineString([a, b]), False))
    return out


def _dimension_ids(dims) -> set[str]:
    """Stroke ids of the dimension candidates: G1's ``DimCandidate.stroke_ids`` (line pieces and end marks) and
    ``extension_ids`` (attributes or dict keys; strokes or ids)."""
    out: set[str] = set()
    for d in dims or []:
        for key in ("stroke_ids", "extension_ids"):
            ids = d.get(key) if isinstance(d, dict) else getattr(d, key, None)
            for x in ids or []:
                out.add(x.id if isinstance(x, Stroke) else str(x))
    return out


def _stroke_geom(st: Stroke):
    """The whole stroke as one geometry (closed paths closed)."""
    pts = list(st.pts)
    if len(set(pts)) == 1:
        return Point(pts[0])
    if st.closed and len(pts) > 2:
        pts.append(pts[0])
    return LineString(pts)


def _text_boxes(texts) -> list:
    boxes = []
    for t in texts or []:
        x0, y0, x1, y1 = t.box
        gx, gy = (x1 - x0) * TEXT_GROW / 2.0, (y1 - y0) * TEXT_GROW / 2.0
        boxes.append(sbox(x0 - gx, y0 - gy, x1 + gx, y1 + gy))
    return boxes


def under_text(in_box: list[Seg], outside: list[Seg]) -> set[int]:
    """Bathroom sense of 26 Oct 2026 (module docstring): the indices of the ``in_box`` segments (vector strokes lying
    wholly in a text box) that are a piece's outline passing under the text, not glyphs. The ``in_box`` segments
    joined end to end (within ``CHAIN_M``) form chains; a chain is outline when every free end of it (a node only one
    of its segments ends at; at least ``UNDER_TEXT_JOINS``) joins the end of an ``outside`` segment (all of the page's
    other segments), those ends are joined to each other by the outside segments (the chain closes a ring) and a closed
    contour through the chain is at least ``CONTOUR_MIN_M`` on both sides (a piece's outline, not a hatch or a frame
    line). A glyph's strokes end inside the text (a closed glyph has no free end); other strokes under a text stay
    out as before, so the pieces they would touch keep their clusters and their questions."""
    if not in_box:
        return set()
    n_in = len(in_box)
    segs = list(in_box) + list(outside)
    ends, _coords = _end_nodes(segs)
    parent: dict = {}

    def find(k):
        while parent.setdefault(k, k) != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    outside_nodes: set = set()
    for e in ends[n_in:]:
        if e is not None:
            outside_nodes.update(e)
            ra, rb = find(e[0]), find(e[1])
            if ra != rb:
                parent[ra] = rb
    chain_of = list(range(n_in))

    def chain(i):
        while chain_of[i] != i:
            chain_of[i] = chain_of[chain_of[i]]
            i = chain_of[i]
        return i

    first: dict = {}
    for i in range(n_in):
        if ends[i] is None:
            continue
        for n in ends[i]:
            if n in first:
                ri, rj = chain(i), chain(first[n])
                if ri != rj:
                    chain_of[ri] = rj
            else:
                first[n] = i
    chains: dict = {}
    for i in range(n_in):
        if ends[i] is not None:
            chains.setdefault(chain(i), []).append(i)
    rings: dict = {}                                   # outside component -> its segments (built when asked)
    out: set[int] = set()
    for members in chains.values():
        degree: dict = {}
        for i in members:
            a, b = ends[i]
            if a == b:
                continue                               # a closed stroke (a glyph's ring) has no free end
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        free = [n for n, k in degree.items() if k == 1]
        if len(free) < UNDER_TEXT_JOINS or not all(n in outside_nodes for n in free):
            continue
        roots = {find(n) for n in free}
        if len(roots) != 1:
            continue                                   # its ends are not joined to each other: no ring closed
        root = roots.pop()
        if not rings:
            for j in range(n_in, len(segs)):
                if ends[j] is not None:
                    rings.setdefault(find(ends[j][0]), []).append(segs[j])
        local = [in_box[i] for i in members] + rings.get(root, [])
        for poly, ring in contours(local):
            if any(k < len(members) for k in ring) and min(_rect_sides(poly)) >= CONTOUR_MIN_M:
                out.update(members)
                break
    return out


def _as_polygon(outline):
    if outline is None:
        return None
    if isinstance(outline, (Polygon,)) or hasattr(outline, "geom_type"):
        return outline
    return Polygon(outline)


def _wall_geometry(walls: list, openings: list, site_walls: list):
    polys = [TP.wall_polygon(w) for w in list(walls) + list(site_walls)]
    all_walls = list(walls) + list(site_walls)
    for o in openings or []:
        if getattr(o, "virtual", False):
            continue
        p = TP.opening_polygon(o, all_walls)
        if p is not None:
            polys.append(p)
    return unary_union(polys) if polys else Polygon()


def _drop_outline(segs: list[Seg], wall_geom) -> tuple[list[Seg], int]:
    """Segments with >= 90 % of their length within 20 mm of the bridged wall geometry are wall outline (§2.8).
    Segments with >= 50 % of their length inside the wall or opening material itself are wall drawing too (real01's
    window jamb line runs from the outer wall face to the bed's head edge: 89 % near the wall, 82 % inside it)."""
    if wall_geom.is_empty or not segs:
        return segs, 0
    near = wall_geom.buffer(OUTLINE_NEAR_M, join_style=2)
    shapely.prepare(near)
    shapely.prepare(wall_geom)
    geoms = np.array([s.geom for s in segs], dtype=object)
    inside = shapely.within(geoms, near)
    disjoint = shapely.disjoint(geoms, near)
    keep = []
    dropped = 0
    for i, s in enumerate(segs):
        if inside[i]:
            dropped += 1
            continue
        if disjoint[i] or s.dot or s.length <= 0:
            keep.append(s)
            continue
        share = s.geom.intersection(near).length / s.length
        in_wall = s.geom.intersection(wall_geom).length / s.length
        if share >= OUTLINE_SHARE or in_wall >= WALL_MATERIAL_SHARE:
            dropped += 1
        else:
            keep.append(s)
    return keep, dropped


OPENING_LINE_NEAR_M = 0.10          # a sill or trim line stands at most 10 cm off the wall face


def _drop_opening_lines(segs: list[Seg], wall_geom) -> tuple[list[Seg], list[str]]:
    """27 Oct 2026 (pod run 091638, real06: the 'DENIZLIK' sill line 4 cm inside the wall face touched a single bed and
    made it a 2.65 m "sofa"): a straight stroke on an opening layer (``layer_kind`` "door": doors, windows, sills,
    trims) with >= 90 % of its length within ``OPENING_LINE_NEAR_M`` of the walls and openings is drawing of the
    opening, not furniture. Door swings (arcs) and strokes away from the walls stay for the symbol rules."""
    if wall_geom.is_empty or not segs:
        return segs, []
    near = None
    keep, dropped = [], []
    for s in segs:
        if s.curve or s.dot or s.length <= 0 or layer_kind(s.stroke.layer) != "door":
            keep.append(s)
            continue
        if near is None:
            near = wall_geom.buffer(OPENING_LINE_NEAR_M, join_style=2)
            shapely.prepare(near)
        if s.geom.intersection(near).length / s.length >= OUTLINE_SHARE:
            dropped.append(s.stroke.id)
        else:
            keep.append(s)
    return keep, sorted(set(dropped), key=_id_key)


# --------------------------------------------------------------------------
# Clusters
# --------------------------------------------------------------------------

def _union_find(geoms: list, dist: float) -> list[list[int]]:
    if not geoms:
        return []
    tree = STRtree(geoms)
    left, right = tree.query(np.array(geoms, dtype=object), predicate="dwithin", distance=dist)
    parent = list(range(len(geoms)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in zip(left.tolist(), right.tolist()):
        if i != j:
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[ri] = rj
    groups: dict[int, list[int]] = {}
    for i in range(len(geoms)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


@dataclass
class Cluster:
    segs: list[Seg]
    note: list = field(default_factory=list)

    @property
    def geom(self):
        return unary_union([s.geom for s in self.segs])

    def bounds(self, theta: float = 0.0) -> tuple[float, float, float, float]:
        """Bounding box on the page axes, or in the plan's aligned frame (rotated by -``theta``) when ``theta`` is
        not 0: on a plan drawn at an angle the page-axis box of a rotated piece covers its neighbours (§2.8)."""
        pts = [p for s in self.segs for p in s.pts]
        if theta % 360.0:
            to_f, _ = _frame(theta)
            pts = [to_f(p) for p in pts]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        return (min(xs), min(ys), max(xs), max(ys))

    def size(self, theta: float = 0.0) -> tuple[float, float]:
        b = self.bounds(theta)
        return (b[2] - b[0], b[3] - b[1])

    def stroke_ids(self) -> list[str]:
        return sorted({s.stroke.id for s in self.segs}, key=_id_key)


def _id_key(sid: str):
    """Numeric ids in numeric order; the id itself breaks ties (DXF ids such as ``INSERT:2DE26/3`` all had key
    ``(head, 0)``, so their order followed Python's per-process string hashing and varied from run to run)."""
    head, _, tail = sid.partition(":")
    try:
        return (head, int(tail.split("#")[0]), sid)
    except ValueError:
        return (head, 0, sid)


def clusters_of(segs: list[Seg], dist: float = CLUSTER_M) -> list[Cluster]:
    return [Cluster([segs[i] for i in idx]) for idx in _union_find([s.geom for s in segs], dist)]


def chain_clusters(segs: list[Seg], dist: float = RECLUSTER_M) -> list[Cluster]:
    """Clusters at ``dist`` that also keep strokes joined end to end (within 5 mm) together: the 2 mm re-cluster of
    the composite split must separate touching pieces without breaking a shape whose joints carry the 1-3 mm gaps
    of a 0.12 pt coordinate grid."""
    if not segs:
        return []
    groups = _union_find([s.geom for s in segs], dist)
    parent = list(range(len(segs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(i, j):
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj

    for idx in groups:
        for k in idx[1:]:
            union(idx[0], k)
    ends, _ = _end_nodes(segs)
    first: dict = {}
    for i, e in enumerate(ends):
        if e is None:
            continue
        for n in e:
            if n in first:
                union(i, first[n])
            else:
                first[n] = i
    out: dict = {}
    for i in range(len(segs)):
        out.setdefault(find(i), []).append(segs[i])
    return [Cluster(v) for v in out.values()]


# --------------------------------------------------------------------------
# Closed contours (endpoint chains) and the containment merge
# --------------------------------------------------------------------------

def _end_nodes(segs: list[Seg], tol: float = CHAIN_M) -> tuple[list, dict]:
    """Stroke ends merged within ``tol`` (5 mm: a CAD PDF on a 0.12 pt grid leaves 1-3 mm between joined ends).
    Returns ``(ends, coords)``: per segment ``(node a, node b)`` or None, and node -> mean coordinate."""
    pts, owner = [], []
    for i, s in enumerate(segs):
        if s.dot or len(s.pts) < 2:
            continue
        pts.extend([s.pts[0], s.pts[-1]])
        owner.extend([i, i])
    parent = list(range(len(pts)))

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    grid: dict = {}
    for k, p in enumerate(pts):
        cx, cy = int(math.floor(p[0] / tol)), int(math.floor(p[1] / tol))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grid.get((cx + dx, cy + dy), ()):
                    if math.dist(p, pts[j]) <= tol:
                        ra, rb = find(k), find(j)
                        if ra != rb:
                            parent[ra] = rb
        grid.setdefault((cx, cy), []).append(k)
    members: dict = {}
    for k in range(len(pts)):
        members.setdefault(find(k), []).append(k)
    coords = {r: (sum(pts[k][0] for k in ks) / len(ks), sum(pts[k][1] for k in ks) / len(ks))
              for r, ks in members.items()}
    ends: list = [None] * len(segs)
    for k in range(0, len(pts), 2):
        ends[owner[k]] = (find(k), find(k + 1))
    return ends, coords


def contours(segs: list[Seg]) -> list[tuple[Polygon, list[int]]]:
    """Closed contours of a stroke set: strokes joined end to end (within 5 mm) form chains; the faces of each
    chain component, polygonised and filled, are its contours. Strokes that only touch another stroke's middle (a
    blanket line ending on a bed outline, a nightstand edge lying along the bed's edge) are not joined, so touching
    pieces keep separate contours. Returns ``[(polygon, indices of the ring strokes)]``."""
    ends, coords = _end_nodes(segs)
    parent: dict = {}

    def find(k):
        while parent.setdefault(k, k) != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for e in ends:
        if e is not None:
            ra, rb = find(e[0]), find(e[1])
            if ra != rb:
                parent[ra] = rb
    comps: dict = {}
    for i, e in enumerate(ends):
        if e is not None:
            comps.setdefault(find(e[0]), []).append(i)
    out = []
    for idx in comps.values():
        if len(idx) == 1 and not segs[idx[0]].stroke.closed:
            continue
        lines = []
        for i in idx:
            pts = list(segs[i].pts)
            pts[0], pts[-1] = coords[ends[i][0]], coords[ends[i][1]]
            if len(set(pts)) >= 2:
                lines.append(LineString(pts))
        if not lines:
            continue
        faces = [p for p in polygonize(unary_union(lines)) if p.area > 1e-6]
        if not faces:
            continue
        filled = unary_union([Polygon(f.exterior) for f in faces])
        for poly in getattr(filled, "geoms", [filled]):
            ring = poly.exterior.buffer(CHAIN_M)
            members = [i for i in idx if ring.contains(segs[i].geom)]
            out.append((Polygon(poly.exterior), members or idx))
    return out


def _rect_sides(geom) -> tuple[float, float]:
    rect = geom.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        b = geom.bounds
        return (b[2] - b[0], b[3] - b[1])
    c = list(rect.exterior.coords)
    return (math.dist(c[0], c[1]), math.dist(c[1], c[2]))


def _closed_outline(cl: Cluster, theta: float = 0.0) -> Optional[Polygon]:
    """The cluster's own closed outline: a contour covering >= 80 % of the cluster's bbox area (aligned frame of
    ``theta``), else the filled faces of all its strokes noded together when they do (Milestone 10, real02: an
    armchair whose arms are drawn as open lines ending on the body's sides closes only at those T-junctions; its body
    alone covers 79.9-80.0 % of the box, so mirrored copies fell either side of the share), else None."""
    b = cl.bounds(theta)
    area = max((b[2] - b[0]) * (b[3] - b[1]), 1e-12)
    best = None
    for poly, _ in contours(cl.segs):
        if poly.area >= 0.8 * area and (best is None or poly.area > best.area):
            best = poly
    if best is None:
        lines = [s.geom for s in cl.segs if not s.dot]
        faces = [p for p in polygonize(unary_union(lines)) if p.area > 1e-6] if lines else []
        if faces:
            filled = unary_union([Polygon(f.exterior) for f in faces])
            top = max(getattr(filled, "geoms", [filled]), key=lambda g: g.area)
            if top.area >= 0.8 * area:
                best = Polygon(top.exterior)
    return best


def _merge_contained(clusters: list[Cluster], table: dict, theta: float = 0.0) -> list[Cluster]:
    """A cluster whose bbox lies >= 80 % inside another merges into it, unless it is a closed polygon with both sides
    >= 0.3 m that fits a size-table type and is not an inner outline of the container (a closed contour of the
    container encloses it and it covers >= 40 % of that contour: a bed's double outline, a table's inlay).

    The boxes are taken in the plan's aligned frame (``theta``, the dominant wall angle), like the walls and the
    footprints: on a plan drawn at an angle a page-axis box of a rotated stair covers the chairs next door."""
    boxes = {i: clusters[i].bounds(theta) for i in range(len(clusters))}
    order = sorted(range(len(clusters)), key=lambda i: -_bbox_area(boxes[i]))
    alive = {i: clusters[i] for i in order}
    container_contours: dict[int, list] = {}
    for pos, i in enumerate(order):
        if i not in alive:
            continue
        bi = boxes[i]
        for j in order[pos + 1:]:
            if j not in alive:
                continue
            if _inside_share(boxes[j], bi) < CONTAIN_SHARE:
                continue
            if _keeps_own_piece(alive[j], alive[i], table, container_contours, i, theta):
                continue
            alive[i].segs.extend(alive[j].segs)
            del alive[j]
            container_contours.pop(i, None)
            bi = boxes[i] = alive[i].bounds(theta)
    return list(alive.values())


def _keeps_own_piece(inner: Cluster, outer: Cluster, table: dict, cache: dict, key, theta: float = 0.0) -> bool:
    """The containment exception of §2.8 (a sink or hob in a counter stays its own piece), limited to shapes that
    are not drawn details of the container: when a closed contour of the container encloses the shape, the shape is
    the container's inner outline (>= 40 % of its area: a bed's double outline, a table's inlay) or a detail on it
    (spanning < 60 % of its short side: pillows on a bed); a sink spans most of a counter's depth."""
    w, h = inner.size(theta)
    if min(w, h) < CONTAIN_KEEP_SIDE_M:
        return False
    poly = _closed_outline(inner, theta)
    if poly is None or not fitting_types(table, _rect_sides(poly)):
        return False
    if key not in cache:
        cache[key] = [p for p, _ in contours(outer.segs)]
    for c in cache[key]:
        if not c.buffer(0.005).contains(poly):
            continue
        if poly.area >= 0.4 * c.area:
            return False
        rect = c.minimum_rotated_rectangle
        if rect.geom_type != "Polygon":
            return False
        q = list(rect.exterior.coords)
        e1 = (q[1][0] - q[0][0], q[1][1] - q[0][1])
        e2 = (q[2][0] - q[1][0], q[2][1] - q[1][1])
        short = e1 if math.hypot(*e1) <= math.hypot(*e2) else e2
        n = math.hypot(*short) or 1.0
        u = (short[0] / n, short[1] / n)
        proj = [p[0] * u[0] + p[1] * u[1] for p in poly.exterior.coords]
        if max(proj) - min(proj) < 0.6 * n:
            return False
    return True


def _bbox_area(b) -> float:
    return max(b[2] - b[0], 0.0) * max(b[3] - b[1], 0.0)


def _inside_share(inner, outer) -> float:
    """Share of bbox ``inner`` lying inside bbox ``outer`` (a degenerate box counts by its extent)."""
    ix0, iy0 = max(inner[0], outer[0]), max(inner[1], outer[1])
    ix1, iy1 = min(inner[2], outer[2]), min(inner[3], outer[3])
    if ix1 < ix0 or iy1 < iy0:
        return 0.0
    area = _bbox_area(inner)
    if area <= 1e-12:
        span = max(inner[2] - inner[0], inner[3] - inner[1])
        inside = max(ix1 - ix0, iy1 - iy0)
        return 1.0 if span <= 1e-12 else inside / span
    return _bbox_area((ix0, iy0, ix1, iy1)) / area


# --------------------------------------------------------------------------
# Composite split
# --------------------------------------------------------------------------

def top_contours(cl: Cluster) -> list[tuple[Polygon, list[int]]]:
    """Top-level closed contours >= 0.20 m on both sides: nested ones dropped, ones overlapping >= 15 % of the
    smaller merged, and equal-sized contours that touch each other (sofa cushions, wardrobe doors, cabinet fronts)
    merged into one object."""
    cands = [(p, m) for p, m in contours(cl.segs) if min(_rect_sides(p)) >= CONTOUR_MIN_M]
    cands.sort(key=lambda pm: -pm[0].area)
    tops: list[list] = []
    for poly, members in cands:
        placed = False
        for t in tops:
            inter = t[0].intersection(poly).area
            if inter >= 0.85 * poly.area:
                placed = True                       # nested: part of the bigger one
                break
            if inter >= CONTOUR_OVERLAP * min(poly.area, t[0].area):
                t[0] = t[0].union(poly)
                t[1] = t[1] + members
                placed = True
                break
        if not placed:
            tops.append([poly, list(members), [poly]])
    # Equal neighbours are parts of one piece.
    merged = True
    while merged:
        merged = False
        for a in range(len(tops)):
            for b in range(a + 1, len(tops)):
                pa, pb = tops[a][2][0], tops[b][2][0]
                if tops[a][0].distance(tops[b][0]) > 0.005:
                    continue
                sa, sb = sorted(_rect_sides(pa)), sorted(_rect_sides(pb))
                if all(abs(x - y) <= 0.15 * max(x, y) for x, y in zip(sa, sb)):
                    tops[a][0] = tops[a][0].union(tops[b][0])
                    tops[a][1] += tops[b][1]
                    tops[a][2] += tops[b][2]
                    del tops[b]
                    merged = True
                    break
            if merged:
                break
    return [(t[0], t[1]) for t in tops]


def _block_keyword(name: str) -> Optional[str]:
    # Milestone 12: the composite split groups strokes by the instances the M7-M11 words name, so the parts (and the
    # questions and answers) of earlier rounds stay as they were; the M12 words type the parts.
    return keyword_type(name, extended=False)


# 27 Nov 2026 (audit fix round 5a, R21; real15: eight 'KLO' toilet blocks typed by no word, left untyped): the common
# abbreviations and misspellings of sanitary and kitchen block names, matched against whole name tokens only (the name
# folded, split at every non-letter: 'KLO', 'klo-01', 'LAV_2' -> KLO, LAV); a stem of five letters or more also as a
# token's start ('KLOZET1', 'LAVABOSAG'). Two tokens in a row ('DUS TEKNE') are one phrase.
BLOCK_ABBREVIATIONS: tuple[tuple[str, str], ...] = (
    ("DUS TEKNE", "shower"), ("DUS TEKNESI", "shower"), ("DUSTEKNE", "shower"), ("SHOWER TRAY", "shower"),
    ("KLO", "toilet"), ("KLZ", "toilet"), ("KLOZ", "toilet"), ("KLOZET", "toilet"), ("ALAFRANGA", "toilet"),
    ("ALATURKA", "toilet"), ("WC", "toilet"),
    # 30 Nov 2026 (round 5c-B, B7; real17's 'Hela-2' squat toilets in its 'WC' rooms): 'hela' (a toilet, 'hela taşı' the
    # squat pan) is a toilet
    ("HELA", "toilet"),
    ("LAV", "washbasin"), ("LVB", "washbasin"), ("LAVA", "washbasin"), ("LAVABO", "washbasin"),
    ("KUV", "bathtub"), ("KUVE", "bathtub"), ("KUVET", "bathtub"), ("KUVETI", "bathtub"), ("BANYO KUVET", "bathtub"),
    ("EVY", "sink_kitchen"), ("EVYE", "sink_kitchen"), ("EVIY", "sink_kitchen"), ("EVIYE", "sink_kitchen"),
)
ABBREV_STEM_MIN = 5             # a key this long also matches the start of a token (LAVABO, KLOZET, KUVET)


def name_tokens(name: str) -> list[str]:
    """A block name's tokens: folded to ASCII upper case, split at every non-letter (digits too)."""
    folded = B.fold_ascii(str(name or "")).upper()
    return [t for t in re.split(r"[^A-Z]+", folded) if t]


def abbreviation_type(name: str) -> Optional[str]:
    """The fixture type an abbreviation in a block name gives (``BLOCK_ABBREVIATIONS``, whole tokens; a long stem as a
    token's start), or None (pure)."""
    toks = name_tokens(name)
    if not toks:
        return None
    phrases = [" ".join(toks[i:i + 2]) for i in range(len(toks) - 1)]
    for key, ftype in BLOCK_ABBREVIATIONS:
        if " " in key:
            if key in phrases:
                return ftype
            continue
        if key in toks or (len(key) >= ABBREV_STEM_MIN and any(t.startswith(key) and len(t) <= len(key) + 4
                                                                for t in toks)):
            return ftype
    return None


def keyword_type(name: str, extended: bool = True) -> Optional[str]:
    """The type word of a block name: the Milestone 12 words (``extended``) and the Milestone 10 words first (folded
    name, whole words for short ones), then the M7 keywords (substring of the upper-case or the folded name: DUŞ is
    DUS), then the generic M10 words; None when no word matches. Generic words (``bed``, ``table``, ``seat``) are
    resolved by ``block_type``."""
    folded = (name or "").translate(_FOLD).upper()
    words = set(folded.replace(".", "_").split("_"))

    def match(table):
        for key, ftype in table:
            if (key in words) if len(key) <= WHOLE_WORD_MAX else (key in folded):
                return key, ftype
        return None, None

    key, ftype = match(BLOCK_KEYWORDS_M12) if extended else (None, None)
    if ftype is not None:
        return ftype
    key, ftype = match(BLOCK_KEYWORDS_M10)
    if ftype is not None:
        return ftype
    upper = (name or "").upper()
    hit = next(((key, ftype) for key, ftype in BLOCK_KEYWORDS if key in upper or key in folded), None)
    if hit is not None:
        return "seat" if hit[0] in SEAT_KEYWORDS else hit[1]
    # 27 Nov 2026 (R21): KLO, LAV, KÜV, EVİYE, DUŞ TEKNE as name tokens; 28 Nov 2026 (round 5a fix-up, BLOCK-1): after
    # the M7 table, so a counter block with a sink or basin word ('TEZGAH EVIYE') stays a counter
    ftype = abbreviation_type(name)
    if ftype is not None:
        return ftype
    return match(BLOCK_GENERIC_M10)[1]


def block_instance(st: Stroke) -> tuple[str, bool]:
    """(instance key, named) of a DXF block stroke: the INSERT instance of the innermost block in its chain whose
    name holds a furniture keyword (``INSERT:FF/3`` for a CHAIR nested in DINING-6, ``INSERT:FF`` for the table
    lines of DINING-6 or for a pillow block inside a BED block), else the outermost instance; ``named`` tells
    whether a keyword was found. Ids that do not follow ``dxf_generic``'s ``INSERT:<h>/<k>/...`` form group by the
    block chain."""
    names = (st.block or "").split("/")
    parts = st.id.split("/")
    keyed = [i for i, name in enumerate(names) if _block_keyword(name) is not None]
    if len(parts) < len(names) + 1:
        return f"{st.block}|", bool(keyed)
    i = keyed[-1] if keyed else 0
    return f"{'/'.join(names[:i + 1])}|{'/'.join(parts[:i + 1])}", bool(keyed)


HATCH_STUB_M = 0.15     # B7: a loose stroke this short a floor hatch's boundary caught with fixture blocks is a stub


def _hatch_seg(s) -> bool:
    """A segment of a plan-level HATCH boundary (``dxf_generic``: ``HATCH:<handle>#<k>``; not block content)."""
    return str(getattr(s.stroke, "id", "") or "").startswith("HATCH:") and not getattr(s.stroke, "block", None)


def split_composite(cl: Cluster, table: dict) -> list[tuple[Cluster, int]]:
    """Pieces of a cluster: ``[(cluster, n)]`` where ``n`` > 1 marks an unsplittable composite of n parts.

    A cluster drawn entirely by DXF block content splits by block instance first (one piece per INSERT of a
    furniture-named block: a WC's tank and bowl stay one piece, DINING-6 gives its table and each CHAIR); instances
    whose chain names no furniture go through the geometric split."""
    # 30 Nov 2026 (round 5c-B, B7; real17's 'WC' rooms: the floor hatch's boundary drawn round the squat toilet and
    # basin blocks joined them and the door block into one 2.07 x 1.0 m cluster, typed by nothing): a hatch boundary of
    # the plan (no block content) in a cluster of block content is the floor's pattern area, no piece: the blocks split
    # by instance as without it
    blocks = [s for s in cl.segs if not _hatch_seg(s) and s.stroke.block]
    stubs = [s for s in cl.segs if not _hatch_seg(s) and not s.stroke.block]
    if blocks and any(_hatch_seg(s) for s in cl.segs) and \
            all(s.geom is not None and s.geom.length <= HATCH_STUB_M for s in stubs) and \
            any(_block_keyword(n) for s in blocks for n in str(s.stroke.block or "").split("/")):
        cl = Cluster(blocks)              # the hatch boundary and the wall stubs it caught go (a wall's 6 cm end)
    if cl.segs and all(s.stroke.block for s in cl.segs):
        groups: dict[str, list[Seg]] = {}
        named: dict[str, bool] = {}
        for s in cl.segs:
            key, has_name = block_instance(s.stroke)
            groups.setdefault(key, []).append(s)
            named[key] = has_name
        out: list[tuple[Cluster, int]] = []
        for key in sorted(groups):
            sub = Cluster(groups[key])
            out.extend([(sub, 1)] if named[key] else _split_geometric(sub, table))
        return out
    return _split_geometric(cl, table)


def _split_geometric(cl: Cluster, table: dict) -> list[tuple[Cluster, int]]:
    tops = top_contours(cl)
    corners, _ = min_rect([p for s in cl.segs for p in s.pts])
    size = (math.dist(corners[0], corners[1]), math.dist(corners[1], corners[2]))
    fits_any = bool(fitting_types(table, size))
    if len(tops) < 2 and fits_any:
        return [(cl, 1)]
    if not tops:
        return [(cl, _parts_count(cl))]
    ring_ids = {i for _, members in tops for i in members}
    pieces = [Cluster([cl.segs[i] for i in members]) for _, members in tops]
    polys = [p for p, _ in tops]
    rest = [s for i, s in enumerate(cl.segs) if i not in ring_ids]
    loose: list[Cluster] = []
    for sub in chain_clusters(rest, RECLUSTER_M):
        g = sub.geom
        home = None
        for k, p in enumerate(polys):
            if g.length > 0 and g.intersection(p.buffer(0.003)).length >= 0.9 * g.length:
                home = k
                break
            if g.length == 0 and p.buffer(0.003).contains(g):
                home = k
                break
        if home is None:
            dists = [p.boundary.distance(g) for p in polys]     # (3 Nov 2026, real17: a top contour of two parts)
            k = int(np.argmin(dists))
            if dists[k] <= ATTACH_M:
                home = k
        if home is None:
            loose.append(sub)
        else:
            pieces[home].segs.extend(sub.segs)
    # Loose parts next to a grown piece (a chair back beyond its connector) join that piece.
    changed = True
    while loose and changed:
        changed = False
        geoms = [p.geom for p in pieces]
        for sub in list(loose):
            dists = [g.distance(sub.geom) for g in geoms]
            k = int(np.argmin(dists))
            if dists[k] <= ATTACH_M:
                pieces[k].segs.extend(sub.segs)
                loose.remove(sub)
                changed = True
    out = [(p, 1) for p in pieces]
    if loose:
        for sub in clusters_of([s for c in loose for s in c.segs], CLUSTER_M):
            out.append((sub, 1))
    if len(out) == 1 and not fits_any:
        return [(cl, _parts_count(cl))]
    return out


def _parts_count(cl: Cluster) -> int:
    return max(1, len(top_contours(cl)), len(clusters_of(cl.segs, RECLUSTER_M)) if len(cl.segs) < 50 else 1)


def reclose(cl: Cluster, pool: list[Seg], taken: set, theta: float = 0.0) -> int:
    """Give a cluster back the near-wall segments that close its contours.

    The outline rule drops every segment within 20 mm of a wall face, which also removes the back edge of a bed or a
    nightstand standing against the wall (real01: 6-9 mm off the face). A chain of dropped segments that lies inside
    the cluster's bbox (grown 20 mm) and joins two ends of the cluster's strokes is part of the piece, not wall
    outline. Returns the number of segments added. The bbox is taken in the aligned frame of ``theta``."""
    b = cl.bounds(theta)
    grow = OUTLINE_NEAR_M
    box_ = (b[0] - grow, b[1] - grow, b[2] + grow, b[3] + grow)
    to_f = _frame(theta)[0] if theta % 360.0 else (lambda p: p)
    near = [s for s in pool if id(s) not in taken and all(box_[0] <= q[0] <= box_[2] and box_[1] <= q[1] <= box_[3]
                                                          for q in map(to_f, s.pts))]
    if not near:
        return 0
    allsegs = cl.segs + near
    ends, _ = _end_nodes(allsegs)
    n0 = len(cl.segs)
    anchored = {n for e in ends[:n0] if e is not None for n in e}
    parent: dict = {}

    def find(k):
        while parent.setdefault(k, k) != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    for e in ends[n0:]:
        if e is not None:
            ra, rb = find(e[0]), find(e[1])
            if ra != rb:
                parent[ra] = rb
    comp_segs: dict = {}
    comp_nodes: dict = {}
    for k, e in enumerate(ends[n0:]):
        if e is None:
            continue
        r = find(e[0])
        comp_segs.setdefault(r, []).append(near[k])
        comp_nodes.setdefault(r, set()).update(e)
    added = 0
    for r, members in comp_segs.items():
        if len(comp_nodes[r] & anchored) >= 2:
            for s in members:
                cl.segs.append(s)
                taken.add(id(s))
                added += 1
    return added


# --------------------------------------------------------------------------
# Deterministic types: stair and kitchen counter
# --------------------------------------------------------------------------

def _frame(theta: float):
    """(page -> aligned frame, aligned frame -> page) point maps for the plan's dominant angle ``theta``."""
    t = math.radians(theta)
    c, s = math.cos(t), math.sin(t)

    def to_f(p):
        return (p[0] * c + p[1] * s, -p[0] * s + p[1] * c)

    def from_f(p):
        return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)
    return to_f, from_f


def _straight(segs: list[Seg], to_f) -> list[tuple[str, float, float, float, Seg]]:
    """Axis segments in the aligned frame: (axis, offset, lo, hi, seg); axis "h" lies along x. 23 Nov 2026 (stairs
    round; bench swiss-b2383, swiss-b3431 L1: a flight's outline drawn 0.4-0.6 degrees askew lost its two end lines,
    the flight kept 4 treads and was never read): a line askew by at most ``STRAIGHT_SKEW_DEG`` is on its axis too
    (3 mm at the least, as before)."""
    out = []
    for s in segs:
        if s.curve or s.dot:
            continue
        a, b = to_f(s.pts[0]), to_f(s.pts[-1])
        tol = max(0.003, math.hypot(b[0] - a[0], b[1] - a[1]) * STRAIGHT_SKEW)
        if abs(a[1] - b[1]) <= tol and abs(a[0] - b[0]) > 0.003:
            out.append(("h", (a[1] + b[1]) / 2, min(a[0], b[0]), max(a[0], b[0]), s))
        elif abs(a[0] - b[0]) <= tol and abs(a[1] - b[1]) > 0.003:
            out.append(("v", (a[0] + b[0]) / 2, min(a[1], b[1]), max(a[1], b[1]), s))
    return out


FINISH_SHARE = 0.5          # 3 Nov 2026: tread lines mostly on a floor-finish layer (tiles) are no stair
GRID_CUTS = 4               # ... nor treads cut by this many evenly spaced cross lines (a tile grid)
GRID_CROSS_MIN = 2          # 12 Nov 2026: a cross line counts for the grid when it crosses this many treads ...
GRID_PITCH_M = (0.08, 0.80)  # ... and the cross lines' pitch is a tile's (mosaic to large tiles)
GRID_PITCH_RATIO = 2.5      # ... within this ratio of the treads' pitch (tiles: alike both ways)
GRID_ON_PITCH = 0.75        # ... with this share of the steps on the pitch (the rest whole multiples: text gaps)
# 12 Nov 2026 (review of the reader targets, real18's kitchens: 6 to 10 'flights' in 5.3-5.7 m2 of tile hatch): RC14's
# false_stair rule as a rule of the reader (``wenart.reading_check.sense`` imports these): a stair read with
# GRID_FLIGHTS_MIN flights or more and less than FLIGHT_MIN_AREA_M2 of its footprint per flight is a grid of lines
GRID_FLIGHTS_MIN = 3
FLIGHT_MIN_AREA_M2 = 2.0
FLIGHT_MIN_WIDTH_M = 0.6    # the narrowest walkable flight (stair_numbers' width range starts there)


def _tile_grid(cross: list, pitch: float) -> bool:
    """12 Nov 2026 (review of the reader targets, real18: kitchen tile hatches and the halls' mosaic grids, their cross
    lines cut by the texts' gaps, read as five stairs): the offsets of the cross lines over a run of tread lines are a
    tile grid when at least ``GRID_CUTS`` of them are spaced at a tile's pitch (``GRID_PITCH_M``) like the treads'
    (``GRID_PITCH_RATIO``), ``GRID_ON_PITCH`` of the steps on it and every other step a whole multiple of it (a line
    lost under a text). A stair has one to three cross lines (a stringer, the dividing wall, a rail, an arrow)."""
    v = sorted(set(round(c, 3) for c in cross))
    steps = [b - a for a, b in zip(v, v[1:]) if b - a > 0.01]
    if len(v) < GRID_CUTS or not steps or pitch <= 0:
        return False
    med = sorted(steps)[len(steps) // 2]
    if not (GRID_PITCH_M[0] <= med <= GRID_PITCH_M[1]) or not (1.0 / GRID_PITCH_RATIO <= med / pitch <= GRID_PITCH_RATIO):
        return False
    tol = max(STAIR_STEP_TOL * med, 0.02)
    on = sum(1 for st in steps if abs(st - med) <= tol)
    whole = all(abs(st - med * round(st / med)) <= tol for st in steps)
    return whole and on >= GRID_ON_PITCH * len(steps)


ARROW_SHAFT_DEG = (5.0, 45.0)   # 23 Nov 2026: an arrow head's strokes leave its tip at this angle to the shaft
LONG_STAIR_COVER = 0.7          # 23 Nov 2026: a long cluster is a stair when its flights and landing cover this much of it


def stair_cover(stair: dict) -> float:
    """The area (m2) a stair rule result's flights (one tread's spacing past each end line) and landing cover (pure)."""
    from shapely.geometry import LineString as _LS

    parts = []
    for f in stair.get("flights") or []:
        a, b = f.get("start"), f.get("end")
        if not a or not b or math.dist(a, b) <= 1e-9:
            continue
        sp = float(f.get("spacing") or 0.0)
        ux, uy = (b[0] - a[0]) / math.dist(a, b), (b[1] - a[1]) / math.dist(a, b)
        line = _LS([(a[0] - ux * sp, a[1] - uy * sp), (b[0] + ux * sp, b[1] + uy * sp)])
        parts.append(line.buffer(float(f.get("width") or 0.0) / 2.0, cap_style=2))
    land = (stair.get("landing") or {}).get("polygon") if isinstance(stair.get("landing"), dict) else None
    if land and len(land) >= 3:
        parts.append(Polygon(land).buffer(0))
    return unary_union(parts).area if parts else 0.0


def arrow_end(seg, segs: list) -> bool:
    """23 Nov 2026 (stairs round; bench swiss-b2891 L0: a 1.48 m flight with its walking line down the middle was read
    as a U stair of two 0.74 m flights): a line that ends in an arrow head (two short strokes, ``ARROW_HEAD_M``, leaving
    one of its ends back along it at ``ARROW_SHAFT_DEG``) is a walking line: it never splits the treads into two flights
    (the line between the two flights of a U stair carries no arrow head) (pure)."""
    if seg.curve or seg.dot or len(seg.pts) < 2:
        return False
    p0, p1 = seg.pts[0], seg.pts[-1]
    for tip, back in ((p0, p1), (p1, p0)):
        dx, dy = back[0] - tip[0], back[1] - tip[1]
        n = math.hypot(dx, dy)
        if n <= 1e-9:
            continue
        heads = 0
        for s in segs:
            if s is seg or s.curve or s.dot or not (ARROW_HEAD_M[0] <= s.length <= ARROW_HEAD_M[1]):
                continue
            a, b = s.pts[0], s.pts[-1]
            if math.dist(a, tip) <= 0.01:
                vx, vy = b[0] - a[0], b[1] - a[1]
            elif math.dist(b, tip) <= 0.01:
                vx, vy = a[0] - b[0], a[1] - b[1]
            else:
                continue
            c = (vx * dx + vy * dy) / ((math.hypot(vx, vy) * n) or 1.0)
            if ARROW_SHAFT_DEG[0] <= math.degrees(math.acos(max(-1.0, min(1.0, c)))) <= ARROW_SHAFT_DEG[1]:
                heads += 1
        if heads >= 2:
            return True
    return False


def _stair_layer_line(s) -> bool:
    """23 Nov 2026 (stairs round; bench swiss-b5460: the label 'Merdiven ALAN 1.89 M2' written over a flight hid one
    tread as a glyph, the flight's even pitch broke and the stair was lost): a straight line on a stair layer at least
    ``STAIR_GLYPH_MIN_M`` long (longer than any glyph stroke) is drawing, even wholly inside a text's box (pure)."""
    from wenart.ingest.generic import layer_names as LN

    if s.curve or s.dot or s.length < STAIR_GLYPH_MIN_M:
        return False
    return LN.layer_role(getattr(s.stroke, "layer", None)) == "stair"


def _finish_share(segs: list) -> float:
    """The share of the straight lines' length on a floor-finish layer (``layer_names``: karo, tile, Fliesen ...)."""
    from wenart.ingest.generic import layer_names as LN

    total = finish = 0.0
    for s in segs:
        if s.curve or s.dot:
            continue
        L = s.length
        total += L
        if LN.layer_role(getattr(s.stroke, "layer", None)) == "finish":
            finish += L
    return finish / total if total > 0 else 0.0


def _even(values: list, lo: float, hi: float) -> bool:
    """Values evenly spaced at a pitch between ``lo`` and ``hi`` (within ``STAIR_STEP_TOL``)."""
    v = sorted(values)
    steps = [b - a for a, b in zip(v, v[1:])]
    if not steps:
        return False
    med = sorted(steps)[len(steps) // 2]
    return lo <= med <= hi and all(abs(st - med) <= max(STAIR_STEP_TOL * med, 0.02) for st in steps)


def own_angle(cl: Cluster, theta: float) -> Optional[float]:
    """23 Nov 2026 (stairs round; bench swiss-b2891 L0 and L3, swiss-b5481: flights turned 3-6 degrees off the plan's
    axes in a wing of the building, never read): the angle (degrees) of the cluster's most numerous set of parallel
    straight lines (``ANGLED_BUCKET_DEG`` wide, at least ``STAIR_MIN_TREADS`` lines of 0.3 m or more), when it stands at
    least ``ANGLED_MIN_DEG`` off the plan's axes (``theta``); else None (pure)."""
    angs = []
    for s in cl.segs:
        if s.curve or s.dot or s.length < 0.3:
            continue
        a, b = s.pts[0], s.pts[-1]
        angs.append(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 90.0)
    if len(angs) < STAIR_MIN_TREADS:
        return None
    best = None
    for a in angs:
        near = [x for x in angs if min(abs(x - a), 90.0 - abs(x - a)) <= ANGLED_BUCKET_DEG / 2.0]
        if best is None or len(near) > len(best[1]):
            best = (a, near)
    a, near = best
    if len(near) < STAIR_MIN_TREADS:
        return None
    # the mean of the bucket around its first member (angles near 0 and 90 folded together)
    mean = a + sum(((x - a + 45.0) % 90.0) - 45.0 for x in near) / len(near)
    off = (mean - theta) % 90.0
    if min(off, 90.0 - off) < ANGLED_MIN_DEG:
        return None
    return mean % 90.0


def stair_rule(cl: Cluster, theta: float) -> Optional[dict]:
    """Flights of evenly spaced tread lines (``_stair_rule_at`` in the plan's frame ``theta``); 23 Nov 2026 (stairs
    round): a cluster whose lines stand at an angle to the plan's axes (``own_angle``) is read again in its own frame
    (the stair's ``angled_deg`` says how far it turns off the plan's axes)."""
    found = _stair_rule_at(cl, theta)
    if found is not None:
        return found
    own = own_angle(cl, theta)
    if own is None:
        return None
    found = _stair_rule_at(cl, own)
    if found is not None:
        off = (own - theta) % 90.0
        found["angled_deg"] = round(off if off <= 45.0 else off - 90.0, 2)
    return found


def _stair_rule_at(cl: Cluster, theta: float) -> Optional[dict]:
    """Flights of evenly spaced tread lines (§2.8): ``{"flights", "landing", "bbox_f", "segs"}`` in the aligned
    frame, or None. 3 Nov 2026 (real09: the tile grids of the kitchens and bathrooms, layer 'karo', read as six
    stairs; one bathroom was named a stair): lines mostly on a floor-finish layer (``FINISH_SHARE``) are no stair,
    and treads cut by ``GRID_CUTS`` or more evenly spaced cross lines are a tile grid."""
    if _finish_share(cl.segs) >= FINISH_SHARE:
        return None
    to_f, from_f = _frame(theta)
    axis_segs = _straight(cl.segs, to_f)
    best = None
    grid_axis = False
    for axis in ("h", "v"):
        treads = _merge_collinear([x for x in axis_segs if x[0] == axis])
        if len(treads) < STAIR_MIN_TREADS:
            continue
        others = [x for x in axis_segs if x[0] != axis]
        # A perpendicular divider crossing >= 80 % of the treads splits them.
        cuts = []
        for o in others:
            # treads: (offset, lo, hi, members); o: (axis, offset, lo, hi, seg)
            crossing = [t for t in treads if t[1] + 0.01 < o[1] < t[2] - 0.01 and o[2] - 0.005 <= t[0] <= o[3] + 0.005]
            if len(crossing) >= STAIR_DIVIDER_SHARE * len(treads):
                if o[4] is not None and arrow_end(o[4], cl.segs):
                    continue       # 23 Nov 2026 (stairs round): the walking line, never the line between two flights
                cuts.append(o[1])
        cuts = sorted(set(round(c, 3) for c in cuts))
        if len(cuts) >= GRID_CUTS and _even(cuts, STAIR_STEP_M[0] * (1 - STAIR_STEP_TOL),
                                           STAIR_STEP_M[1] * (1 + STAIR_STEP_TOL) * 2.0):
            grid_axis = True
            continue                                    # a grid of tiles, not treads
        # 12 Nov 2026 (real18): the cross lines cut by the texts' gaps cross fewer treads each: every cross line over
        # at least GRID_CROSS_MIN treads counts for the grid test
        # the distinct offsets (pieces of one broken line share an offset: a pitch of 0 otherwise)
        offs = sorted(set(round(t[0], 3) for t in treads))
        tread_pitch = sorted(b - a for a, b in zip(offs, offs[1:]))[(len(offs) - 1) // 2] if len(offs) > 1 else 0.0
        cross = [o[1] for o in others
                 if sum(1 for t in treads if t[1] + 0.01 < o[1] < t[2] - 0.01 and o[2] - 0.005 <= t[0] <= o[3] + 0.005)
                 >= GRID_CROSS_MIN]
        if _tile_grid(cross, tread_pitch):
            grid_axis = True
            continue                                    # a tile grid (its cross lines cut by text gaps), not treads
        pieces = []
        for off, lo, hi, members in treads:
            bounds = [lo] + [c for c in cuts if lo + 0.01 < c < hi - 0.01] + [hi]
            for u, v in zip(bounds, bounds[1:]):
                pieces.append((off, u, v, members))
        flights = []
        sides: dict = {}
        for off, u, v, members in pieces:
            key = (round(u / 0.01), round(v / 0.01))
            sides.setdefault(key, []).append((off, u, v, members))
        for key, group in sides.items():
            flight = _flight(sorted(group, key=lambda g: g[0]))
            if flight and not _grille(flight, [x for x in axis_segs if x[0] == axis]):
                flights.append(flight)
        if flights and (best is None or sum(f["lines"] for f in flights) > sum(f["lines"] for f in best[1])):
            best = (axis, flights, cuts)
    if best is None and not grid_axis:
        # 12 Nov 2026 (round-2 review, A2-FC5: real18's hall mosaic, its lines broken around the label, came back as a
        # one-flight 'stair' from the loose rule right after the grid test had rejected it): never after a grid
        best = _loose_flights(axis_segs)
    if best is None:
        return None
    axis, flights, cuts = best
    tread_segs = [sg for f in flights for sg in f.get("segs") or []]
    if tread_segs and _finish_share(tread_segs) >= FINISH_SHARE:
        return None                                     # the treads are tile joints (real09: 'karo')
    xs = [p[0] for s in cl.segs for p in map(to_f, s.pts)]
    ys = [p[1] for s in cl.segs for p in map(to_f, s.pts)]
    bbox = (min(xs), min(ys), max(xs), max(ys))
    # 12 Nov 2026 (round-2 review, CODE-A5 / G3): only walkable flights count (a strip between a rail or walk line and
    # the stringer, or a well drawn as two lines, is no flight): many walkable 'flights' in a small footprint, or none
    # walkable at all, are a tile grid; the strips leave the flights
    flights = _join_split_strips(flights)
    walkable = [f for f in flights if f["v"] - f["u"] >= FLIGHT_MIN_WIDTH_M]
    if not walkable or (len(walkable) >= GRID_FLIGHTS_MIN and
                        (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]) / len(walkable) < FLIGHT_MIN_AREA_M2):
        return None                                     # a tile grid, not a stair
    flights = walkable
    lo_off = min(f["offsets"][0] for f in flights)
    hi_off = max(f["offsets"][-1] for f in flights)
    lo_end, hi_end = (bbox[1], bbox[3]) if axis == "h" else (bbox[0], bbox[2])
    landing = None
    if hi_end - hi_off >= 0.3 and hi_end - hi_off >= lo_off - lo_end:
        landing = (hi_off, hi_end)
    elif lo_off - lo_end >= 0.3:
        landing = (lo_end, lo_off)
    # 27 Oct 2026 (real06: a 0.35 m strip at one end of a U stair, a 0.30 m one at the other, the half landing taken
    # from the larger, at the wrong end): flights side by side turn on a half landing at least as deep as they are wide
    # (``stair_access.HALF_LANDING_MIN_M`` at least); a thinner strip is no drawn half landing: it is kept as drawn,
    # but its end is assumed (``landing_assumed``), so the plan of the level above or the walk check may name the end
    landing_note = None
    if len(flights) >= 2:
        from wenart.blender.stair_access import HALF_LANDING_MIN_M, LANDING_TOL_M
        need = max([HALF_LANDING_MIN_M] + [f["v"] - f["u"] for f in flights])
        if (landing[1] - landing[0] if landing else 0.0) < need - LANDING_TOL_M:
            landing_note = (f"the strips at the ends of the flights ({max(0.0, lo_off - lo_end):.2f} m and "
                            f"{max(0.0, hi_end - hi_off):.2f} m) are thinner than a half landing ({need:.2f} m, the "
                            f"flights' width at least {HALF_LANDING_MIN_M:.2f} m): "
                            + ("the larger is kept as drawn; the end of the half landing is assumed" if landing
                               else "no half landing is drawn"))

    def pt(along_axis_pos, off):
        return from_f((along_axis_pos, off)) if axis == "h" else from_f((off, along_axis_pos))

    out_flights = []
    for f in sorted(flights, key=lambda f: f["u"]):
        mid = (f["u"] + f["v"]) / 2.0
        out_flights.append({"start": _r(pt(mid, f["offsets"][0])), "end": _r(pt(mid, f["offsets"][-1])),
                            "width": round(f["v"] - f["u"], 4), "lines": f["lines"],
                            "spacing": round(f["spacing"], 4)})
    land = None
    if landing:
        u = min(f["u"] for f in flights)
        v = max(f["v"] for f in flights)
        corners = [pt(u, landing[0]), pt(v, landing[0]), pt(v, landing[1]), pt(u, landing[1])]
        land = {"polygon": [list(_r(c)) for c in corners], "depth": round(landing[1] - landing[0], 4)}
    used = {id(s) for f in flights for s in f["segs"]}
    return {"flights": out_flights, "landing": land, "axis": axis, "bbox_f": bbox, "theta": theta,
            "tread_segs": used, "dividers": cuts, "landing_note": landing_note}


# 13 Nov 2026 (coordinator, round 3 follow-up: "A tile grid inside a room whose floor finish text is a tile word is never
# a stair. Neither is a flight under 1.0 m wide that has no numbers, arrow or riser tag."; review A2-FC5, real18's hall
# mosaic 'stairs'): the stair rule's flights checked against what the plan writes beside them (``check_rule_stairs``)
STAIR_NARROW_M = 1.0              # a flight narrower than this needs a mark of a stair (numbers, an arrow, a riser tag)
STAIR_MARK_REACH_M = 0.30         # the marks within this of the stair's footprint
TILE_FINISH_RE = re.compile(r"MOZAIK|SERAMIK|KARO|PARKE|GRANIT|FAYANS")
STAIR_TAG_RE = re.compile(r"(?<!\d)\d{1,2}\s*[X*]\s*\d{1,2}(?:[.,]\d+)?(?!\d)|\bR\s*[:=]\s*\d|BASAMAK|RIHT|"
                          r"\b(?:UP|DN|DOWN|CIKIS|INIS|YUKARI|ASAGI)\b")
STAIR_NUMBER_RE = re.compile(r"^\s*\d{1,2}\s*$")
STAIR_NUMBER_H_MAX_M = 0.30
ARROW_HEAD_M = (0.04, 0.50)       # an arrow head's two strokes this long ...
ARROW_HEAD_DEG = (15.0, 75.0)     # ... meeting at this angle (a tile grid meets at 90, a winder fan's lines are longer)
TILE_GRID_CROSS_MIN = 3           # in a tile-finished room: this many lines along the flight crossing two treads or more


def _footprint_poly(p) -> Polygon:
    w, d = float(p.size[0]), float(p.size[1])
    a = math.radians(float(p.rotation_deg or 0.0))
    ux, uy, vx, vy = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    cx, cy = float(p.center[0]), float(p.center[1])
    return Polygon([(cx + sx * w / 2.0 * ux + sy * d / 2.0 * vx, cy + sx * w / 2.0 * uy + sy * d / 2.0 * vy)
                    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])


def _arrow_head(segs: list) -> bool:
    """Two short strokes meeting at an arrow's angle (``ARROW_HEAD_M``, ``ARROW_HEAD_DEG``)."""
    short = [(a, b) for a, b in segs if ARROW_HEAD_M[0] <= math.dist(a, b) <= ARROW_HEAD_M[1]]
    for i, (a1, b1) in enumerate(short):
        for a2, b2 in short[i + 1:]:
            for p, q1 in ((a1, b1), (b1, a1)):
                for r, q2 in ((a2, b2), (b2, a2)):
                    if math.dist(p, r) > 0.01:
                        continue
                    v1, v2 = (q1[0] - p[0], q1[1] - p[1]), (q2[0] - r[0], q2[1] - r[1])
                    c = (v1[0] * v2[0] + v1[1] * v2[1]) / ((math.hypot(*v1) * math.hypot(*v2)) or 1.0)
                    if ARROW_HEAD_DEG[0] <= math.degrees(math.acos(max(-1.0, min(1.0, c)))) <= ARROW_HEAD_DEG[1]:
                        return True
    return False


def _grid_cross(segs: list, direction) -> int:
    """The lines along the walking ``direction`` that cross two tread lines or more (a tile grid's other way)."""
    dx, dy = direction
    treads, along = [], []
    for a, b in segs:
        L = math.dist(a, b)
        if L < 0.3:
            continue
        c = abs(((b[0] - a[0]) * dx + (b[1] - a[1]) * dy) / L)
        (along if c > 0.98 else treads if c < 0.2 else []).append(LineString([a, b]))
    return sum(1 for ln in along if sum(1 for t in treads if ln.crosses(t)) >= 2)


def _stair_width(flights: list) -> float:
    """19 Nov 2026 (review A3, A3C-4: a 1.3 m flight with a walking line read as two 0.65 m flights was then dropped as
    narrow): the widest flight, or two parallel flights side by side (their centre lines half their widths apart,
    overlapping along their run: one stair cut by one line) taken together (pure)."""
    best = max((float(f.get("width") or 0.0) for f in flights), default=0.0)
    for i, a in enumerate(flights):
        for b in flights[i + 1:]:
            try:
                (ax, ay), (bx, by) = a["start"][:2], a["end"][:2]
                (cx, cy), (dx, dy) = b["start"][:2], b["end"][:2]
            except (KeyError, TypeError, ValueError):
                continue
            la = math.hypot(bx - ax, by - ay)
            if la <= 1e-6:
                continue
            ux, uy = (bx - ax) / la, (by - ay) / la
            lb = math.hypot(dx - cx, dy - cy)
            if lb <= 1e-6 or abs(((dx - cx) * ux + (dy - cy) * uy) / lb) < 0.99:
                continue                                        # not parallel
            wa, wb = float(a.get("width") or 0.0), float(b.get("width") or 0.0)
            off = abs(-(cx - ax) * uy + (cy - ay) * ux)
            t = sorted(((cx - ax) * ux + (cy - ay) * uy, (dx - ax) * ux + (dy - ay) * uy))
            if abs(off - (wa + wb) / 2.0) <= 0.05 and min(la, t[1]) - max(0.0, t[0]) > 0.5 * min(la, lb):
                best = max(best, wa + wb)
    return best


def check_rule_stairs(pieces: list, texts: list, strokes: list, faces: list, notes: list) -> list:
    """13 Nov 2026 (the coordinator's rule; review A2-FC5): the stair rule's stairs (``stair rule`` evidence) that are
    no stair are dropped, each with a note:

    - a flight narrower than ``STAIR_NARROW_M`` with no tread numbers, arrow (an arrow head or an UP / ÇIKIŞ word) or
      riser tag (17x17, R:17, BASAMAK) within ``STAIR_MARK_REACH_M`` of it;
    - lines that cross like a tile grid (``TILE_GRID_CROSS_MIN`` lines along the flight over two treads or more) in a
      room whose texts name a tile floor finish (MOZAİK, SERAMİK, KARO, PARKE, GRANİT, FAYANS), with no tread numbers.

    Page metres; ``faces``: the faces' polygons. A numbered stair always stays (real18's winder stairs numbered 1-15
    in the top floor's halls)."""
    segs_all = []
    for st in strokes or ():
        pts = [tuple(map(float, q)) for q in st.pts or ()]
        if getattr(st, "arc", None) is None and len(pts) >= 2:
            segs_all.extend(zip(pts, pts[1:]))
    tree = STRtree([LineString(s) for s in segs_all]) if segs_all else None
    out = []
    for p in pieces:
        note = str((p.evidence or {}).get("note") or "")
        if p.type != "stair" or p.type_method != "rule" or not note.startswith("stair rule"):
            out.append(p)
            continue
        poly = _footprint_poly(p)
        zone = poly.buffer(STAIR_MARK_REACH_M)
        near = []
        for t in texts or ():
            box = getattr(t, "box", None)
            if box and zone.contains(Point((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)):
                near.append(t)
        numbers = [t for t in near if STAIR_NUMBER_RE.match(str(t.text or ""))
                   and float(getattr(t, "height", 0.0) or 0.0) <= STAIR_NUMBER_H_MAX_M]
        tags = [t for t in near if STAIR_TAG_RE.search(B.fold_ascii(str(t.text or "")).upper())]
        inside = [segs_all[int(k)] for k in tree.query(zone, predicate="contains")] if tree is not None else []
        flights = ((p.details or {}).get("stair") or {}).get("flights") or []
        widths = [float(f.get("width") or 0.0) for f in flights]
        at = f"({p.center[0]:.2f}, {p.center[1]:.2f})"
        if widths and _stair_width(flights) < STAIR_NARROW_M and not numbers and not tags and not _arrow_head(inside):
            notes.append(f"stair rule at {at}: a flight of {max(widths):.2f} m (under {STAIR_NARROW_M:.1f} m) with no "
                         f"tread numbers, arrow or riser tag drawn: no stair (lines of a finish or a piece), dropped")
            continue
        if not numbers:
            face = next((f for f in faces or () if f.contains(Point(p.center))), None)
            finish = [t for t in texts or () if face is not None and getattr(t, "box", None)
                      and face.contains(Point((t.box[0] + t.box[2]) / 2.0, (t.box[1] + t.box[3]) / 2.0))
                      and TILE_FINISH_RE.search(B.fold_ascii(str(t.text or "")).upper())]
            direction = ((p.details or {}).get("stair") or {}).get("direction")
            if finish and direction and _grid_cross(inside, direction) >= TILE_GRID_CROSS_MIN:
                notes.append(f"stair rule at {at}: its lines cross like a tile grid in a room whose floor finish is "
                             f"'{finish[0].text}': no stair, dropped")
                continue
        out.append(p)
    return out


def _loose_flights(axis_segs) -> Optional[tuple[str, list, list]]:
    """The stair rule's fallback for treads drawn as nosing strips and flights cut by a break line (real02's U stairs
    with winders: every tread is two lines 50 mm apart, the treads beside the break line are shorter, the two flights
    are not crossed by one divider line). Per axis: tread lines >= 0.4 m, nosing pairs (<= 60 mm apart, overlapping)
    as one tread, the treads grouped by overlapping extents (>= 80 % of the shorter) into flight sides, and in each
    side the longest run of >= 5 evenly spaced treads (0.20-0.35 m +- 10 %) is a flight. A grid (the same on the
    other axis: floor tiles) is no stair. Returns ``(axis, flights, [])`` like the strict rule, or None."""
    found: dict = {}
    for axis in ("h", "v"):
        lines = [m for m in _merge_collinear([x for x in axis_segs if x[0] == axis])
                 if m[2] - m[1] >= LOOSE_TREAD_M]
        treads: list[list] = []
        for off, lo, hi, members in sorted(lines, key=lambda m: m[0]):
            last = treads[-1] if treads else None
            if last is not None and off - last[4] <= NOSING_M and _overlap(last[1], last[2], lo, hi) >= \
                    LOOSE_OVERLAP * min(last[2] - last[1], hi - lo):
                last[0] = (last[0] + off) / 2.0
                last[1], last[2], last[4] = min(last[1], lo), max(last[2], hi), off
                last[3] = last[3] + list(members)
                continue
            treads.append([off, lo, hi, list(members), off])
        sides: list[list] = []
        for tr in treads:
            for side in sides:
                ref = side[0]
                if _overlap(ref[1], ref[2], tr[1], tr[2]) >= LOOSE_OVERLAP * min(ref[2] - ref[1], tr[2] - tr[1]):
                    side.append(tr)
                    break
            else:
                sides.append([tr])
        flights = []
        for side in sides:
            run = _even_run(sorted(side, key=lambda tr: tr[0]))
            if run:
                los, his = sorted(tr[1] for tr in run), sorted(tr[2] for tr in run)
                fl = {"offsets": [tr[0] for tr in run], "u": los[len(los) // 2], "v": his[len(his) // 2],
                      "lines": len(run), "spacing": statistics.median([b[0] - a[0] for a, b in zip(run, run[1:])]),
                      "segs": [s for tr in run for s in tr[3]]}
                if not _grille(fl, [(axis, tr[0], tr[1], tr[2], None) for tr in side]):
                    flights.append(fl)        # (13 Nov 2026: every other line of a grille is no flight)
        found[axis] = flights
    for axis, other in (("h", "v"), ("v", "h")):
        if found[axis] and not found[other]:
            return axis, found[axis], []
    return None


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return min(a1, b1) - max(a0, b0)


def _even_run(treads: list) -> Optional[list]:
    """The longest run of >= STAIR_MIN_TREADS treads with steps 0.20-0.35 m (+- 10 %) equal within 10 %."""
    lo_step, hi_step = STAIR_STEP_M[0] * (1 - STAIR_STEP_TOL), STAIR_STEP_M[1] * (1 + STAIR_STEP_TOL)
    best: list = []
    for i in range(len(treads)):
        run = [treads[i]]
        for tr in treads[i + 1:]:
            step = tr[0] - run[-1][0]
            if step < lo_step:
                continue
            first = run[1][0] - run[0][0] if len(run) > 1 else step
            if step > hi_step or abs(step - first) > STAIR_STEP_TOL * first:
                break
            run.append(tr)
        if len(run) > len(best):
            best = run
    return best if len(best) >= STAIR_MIN_TREADS else None


def _r(p) -> tuple[float, float]:
    return (round(p[0], 4), round(p[1], 4))


GRILLE_SHARE = 0.5          # 13 Nov 2026: a 'flight' with this many lines between its treads (per gap) is a grille
GRILLE_MID = 0.3            # ... lines at least this share of a gap away from every tread line


def _grille(flight: dict, same_axis: list) -> bool:
    """13 Nov 2026 (real10 L-1: a 0.64 m band of lines 0.10 m apart at the end of a room, two interleaved sets of equal
    lines each 0.20 m apart, was read as a 7-riser stair): a flight with other parallel lines of about its treads'
    length standing between its treads, at least ``GRILLE_SHARE`` per gap, is a grille or a hatch drawn finer than any
    stair's going, not a stair (pure)."""
    offs = flight["offsets"]
    if len(offs) < 2:
        return False
    u, v = flight["u"], flight["v"]
    gap = float(flight.get("spacing") or 0.0)
    between = 0
    for _axis, off, lo, hi, _seg in same_axis:
        # (a nosing line 3-4 cm beside its tread is the tread's own; a grille's line stands mid-way between two)
        if not offs[0] < off < offs[-1] or min(abs(off - o) for o in offs) < GRILLE_MID * gap:
            continue
        if min(hi, v) - max(lo, u) >= 0.5 * (v - u):
            between += 1
    return between >= GRILLE_SHARE * (len(offs) - 1)


def _merge_collinear(items) -> list[tuple[float, float, float, list]]:
    """Strokes on one line (within 5 mm) with overlapping or touching extents become one (union extent)."""
    out: list[list] = []
    for axis, off, lo, hi, s in sorted(items, key=lambda x: (x[1], x[2])):
        for m in out:
            if abs(m[0] - off) <= STAIR_MERGE_M and lo <= m[2] + STAIR_MERGE_M and hi >= m[1] - STAIR_MERGE_M:
                m[1], m[2] = min(m[1], lo), max(m[2], hi)
                m[3].append(s)
                break
        else:
            out.append([off, lo, hi, [s]])
    return [tuple(m) for m in out]


SPLIT_STRIP_TOL_M = 0.02        # 19 Nov 2026: two strips of one tread meet within this at the line that splits them
SPLIT_COMMON_SHARE = 0.7        # 23 Nov 2026: strips with unequal treads share this much of each one's lines


def _join_split_strips(flights: list) -> list:
    """19 Nov 2026 (review A3, A3C-4: a 1.0-1.19 m straight flight drawn with a walking line down its middle was split
    into two strips under ``FLIGHT_MIN_WIDTH_M`` and lost): two side-by-side strips of the same treads (equal offsets),
    meeting at the line that cuts them, both narrower than a flight and together at least as wide as one, are one
    flight (the cut is a walking line or a centre rail). A strip beside a wider flight (a rail, a two-line well) stays a
    strip (pure)."""
    out = sorted(flights, key=lambda f: f["u"])
    k = 0
    while k + 1 < len(out):
        a, b = out[k], out[k + 1]
        if (a["v"] - a["u"] < FLIGHT_MIN_WIDTH_M and b["v"] - b["u"] < FLIGHT_MIN_WIDTH_M
                and abs(a["v"] - b["u"]) <= SPLIT_STRIP_TOL_M and b["v"] - a["u"] >= FLIGHT_MIN_WIDTH_M):
            segs = list(a.get("segs") or []) + list(b.get("segs") or [])
            if a["lines"] == b["lines"] and all(abs(x - y) <= SPLIT_STRIP_TOL_M
                                                for x, y in zip(a["offsets"], b["offsets"])):
                out[k:k + 2] = [dict(a, v=b["v"], segs=segs, joined_at=round((a["v"] + b["u"]) / 2.0, 4))]
                continue
            # 23 Nov 2026 (stairs round; bench swiss-b16820 L1: a narrow strip drawn beside a flight touched two of its
            # treads, so the walking line cut 9 treads on one side and 7 on the other and the flight was lost): the
            # two strips are one flight on the treads they share, when they share at least STAIR_MIN_TREADS of them
            # and SPLIT_COMMON_SHARE of each strip's lines, evenly spaced
            common = [x for x in a["offsets"] if any(abs(x - y) <= SPLIT_STRIP_TOL_M for y in b["offsets"])]
            steps = [q - p for p, q in zip(common, common[1:])]
            if len(common) >= STAIR_MIN_TREADS and len(common) >= SPLIT_COMMON_SHARE * max(a["lines"], b["lines"]) \
                    and steps and all(abs(st - statistics.median(steps)) <= STAIR_STEP_TOL * statistics.median(steps)
                                      for st in steps):
                out[k:k + 2] = [dict(a, v=b["v"], segs=segs, offsets=common, lines=len(common),
                                     spacing=statistics.median(steps), joined_at=round((a["v"] + b["u"]) / 2.0, 4))]
                continue
        k += 1
    return out


def _flight(group) -> Optional[dict]:
    """>= 5 equal, evenly spaced (0.20-0.35 m +- 10 %) tread segments."""
    if len(group) < STAIR_MIN_TREADS:
        return None
    offs = [g[0] for g in group]
    steps = [b - a for a, b in zip(offs, offs[1:])]
    if not steps:
        return None
    med = statistics.median(steps)
    if not STAIR_STEP_M[0] * (1 - STAIR_STEP_TOL) <= med <= STAIR_STEP_M[1] * (1 + STAIR_STEP_TOL):
        return None
    if any(abs(st - med) > STAIR_STEP_TOL * med for st in steps):
        return None
    return {"offsets": offs, "u": group[0][1], "v": group[0][2], "lines": len(group), "spacing": med,
            "segs": [s for g in group for s in g[3]]}


def group_treads(clusters: list[Cluster], theta: float, wall_geom=None, notes: Optional[list] = None
                 ) -> list[Cluster]:
    """Isolated tread lines become one stair cluster (§2.8).

    Treads drawn from wall face to wall face lose their side strokes with the wall outline, so every tread is a
    cluster of its own and the stair rule never sees >= 5 of them together. Clusters that are one straight line
    along a frame axis (``theta``), 0.5-3.0 m long, with both ends within 10 mm of each other's, evenly spaced
    0.20-0.35 m apart (+-10 %, >= 5 lines: the flight test of the stair rule) and with no wall in the area between the
    first and the last line, are merged into one cluster - kept only when the stair rule then finds its flight.
    Returns the new cluster list; ``notes`` receives a line per stair candidate."""
    to_f, from_f = _frame(theta)
    lines: dict[str, list] = {"h": [], "v": []}
    for i, cl in enumerate(clusters):
        if not cl.segs or any(s.curve or s.dot for s in cl.segs):
            continue
        st = _straight(cl.segs, to_f)
        if len(st) != len(cl.segs) or len({x[0] for x in st}) != 1:
            continue
        merged = _merge_collinear(st)
        if len(merged) != 1:
            continue
        off, lo, hi, _ = merged[0]
        if TREAD_LENGTH_M[0] <= hi - lo <= TREAD_LENGTH_M[1]:
            lines[st[0][0]].append((off, lo, hi, [i]))
    step_lo = STAIR_STEP_M[0] * (1 - STAIR_STEP_TOL)
    step_hi = STAIR_STEP_M[1] * (1 + STAIR_STEP_TOL)
    groups: list[list[int]] = []
    for axis, items in lines.items():
        bins: list[list] = []
        for it in sorted(items, key=lambda x: (x[1], x[2], x[0])):
            for b in bins:
                if abs(b[0][1] - it[1]) <= TREAD_ALIGN_M and abs(b[0][2] - it[2]) <= TREAD_ALIGN_M:
                    b.append(it)
                    break
            else:
                bins.append([it])
        for b in bins:
            b.sort(key=lambda x: x[0])
            rows: list = []                                  # a line drawn twice is one tread
            for it in b:
                if rows and it[0] - rows[-1][0] <= STAIR_MERGE_M:
                    rows[-1] = (rows[-1][0], rows[-1][1], rows[-1][2], rows[-1][3] + it[3])
                else:
                    rows.append(it)
            run: list = []
            for it in rows + [None]:
                if it is not None and run and step_lo <= it[0] - run[-1][0] <= step_hi:
                    run.append(it)
                    continue
                fl = _flight(run) if len(run) >= STAIR_MIN_TREADS else None
                if fl is not None and not _wall_between(run, axis, from_f, wall_geom) \
                        and not _grille(fl, [(axis, x[0], x[1], x[2], None) for x in items]):
                    groups.append([k for r in run for k in r[3]])
                run = [it] if it is not None else []
    if not groups:
        return clusters
    out = list(clusters)
    gone: set = set()
    for idx in groups:
        merged = Cluster([s for k in idx for s in clusters[k].segs])
        if stair_rule(merged, theta) is None:
            continue
        merged.note.append(f"{len(idx)} isolated tread lines grouped")
        out.append(merged)
        gone.update(idx)
        if notes is not None:
            b = merged.bounds()
            notes.append(f"{len(idx)} isolated, evenly spaced tread lines at ({(b[0] + b[2]) / 2:.2f}, "
                         f"{(b[1] + b[3]) / 2:.2f}) grouped as a stair candidate")
    return [cl for k, cl in enumerate(out) if k not in gone]


def _wall_between(run, axis: str, from_f, wall_geom) -> bool:
    """True when a wall (or an opening rectangle) lies in the area spanned by the tread lines ``run``, shrunk by 30
    mm: lines on both sides of a wall are no flight."""
    if wall_geom is None or wall_geom.is_empty:
        return False
    lo = max(r[1] for r in run) + TREAD_WALL_M
    hi = min(r[2] for r in run) - TREAD_WALL_M
    a, b = run[0][0] + TREAD_WALL_M, run[-1][0] - TREAD_WALL_M
    if hi <= lo or b <= a:
        return False
    corners = [(lo, a), (hi, a), (hi, b), (lo, b)] if axis == "h" else [(a, lo), (b, lo), (b, hi), (a, hi)]
    return Polygon([from_f(p) for p in corners]).intersects(wall_geom)


def _chains(segs: list[Seg], to_f) -> list[list[Seg]]:
    """Straight axis segments joined end to end (within 5 mm) into simple chains, in order."""
    straight = [s for s in segs if not s.curve and not s.dot]
    ends, coords = _end_nodes(straight)
    adj: dict = {}
    for i, e in enumerate(ends):
        if e is None:
            continue
        adj.setdefault(e[0], []).append(i)
        adj.setdefault(e[1], []).append(i)
    seen = set()
    chains = []
    for i in range(len(straight)):
        if i in seen or ends[i] is None:
            continue
        # Walk to one end of the chain, then collect forward.
        comp = []
        stack = [i]
        while stack:
            k = stack.pop()
            if k in seen:
                continue
            seen.add(k)
            comp.append(k)
            for n in ends[k]:
                stack.extend(j for j in adj[n] if j not in seen)
        degrees = {}
        for k in comp:
            for n in ends[k]:
                degrees[n] = degrees.get(n, 0) + 1
        if any(d > 2 for d in degrees.values()):
            continue
        start_nodes = [n for n, d in degrees.items() if d == 1]
        if len(start_nodes) != 2:
            continue
        order, node, used = [], start_nodes[0], set()
        while True:
            nxt = [k for k in adj[node] if k in comp and k not in used]
            if not nxt:
                break
            k = nxt[0]
            used.add(k)
            order.append(straight[k])
            a, b = ends[k]
            node = b if a == node else a
        chains.append((order, coords[start_nodes[0]], coords[node]))
    return chains


def counter_rule(cl: Cluster, walls: list, openings: list, theta: float, loose_in_blocks: bool = False) -> list[dict]:
    """Kitchen counter legs (§2.8): a chain of >= 2 straight segments whose two ends lie within 50 mm of a wall
    face (openings included) with segments parallel to a wall face at 0.45-0.75 m. Returns one dict per leg
    ``{"rect_f", "front_f", "wall", "segs", "length", "depth"}`` (aligned frame). ``loose_in_blocks`` (Milestone 12
    re-read): the cluster's strokes are the loose drawing of a block holding blocks (a flat inserted as a block,
    real03), so they count as loose strokes."""
    to_f, from_f = _frame(theta)
    faces = _wall_faces(walls, openings, to_f)
    out = []
    # Milestone 11 (docs/milestone11.md §1.2 U12): a block's own strokes are never a counter run (real02: five strokes
    # of a bedroom wardrobe block were read as counter legs); a counter drawn as a block is typed by its name.
    loose = list(cl.segs) if loose_in_blocks else [s for s in cl.segs if not s.stroke.block]
    for chain, a_end, b_end in _chains(loose, to_f):
        if len(chain) < 2:
            continue
        if not (_near_face(to_f(a_end), faces) and _near_face(to_f(b_end), faces)):
            continue
        legs = []
        for s in chain:
            p, q = to_f(s.pts[0]), to_f(s.pts[-1])
            if _is_cap(p, q, faces):
                continue
            for f in faces:
                if f["axis"] == "h" and abs(p[1] - q[1]) <= 0.003:
                    d = (p[1] + q[1]) / 2 - f["pos"]
                    lo, hi = sorted((p[0], q[0]))
                    if COUNTER_DEPTH_M[0] <= abs(d) <= COUNTER_DEPTH_M[1] and math.copysign(1, d) == f["normal"] \
                            and min(hi, f["hi"]) - max(lo, f["lo"]) >= 0.8 * (hi - lo):
                        legs.append({"seg": s, "axis": "h", "lo": lo, "hi": hi, "front": (p[1] + q[1]) / 2,
                                     "back": f["pos"], "face": f})
                        break
                if f["axis"] == "v" and abs(p[0] - q[0]) <= 0.003:
                    d = (p[0] + q[0]) / 2 - f["pos"]
                    lo, hi = sorted((p[1], q[1]))
                    if COUNTER_DEPTH_M[0] <= abs(d) <= COUNTER_DEPTH_M[1] and math.copysign(1, d) == f["normal"] \
                            and min(hi, f["hi"]) - max(lo, f["lo"]) >= 0.8 * (hi - lo):
                        legs.append({"seg": s, "axis": "v", "lo": lo, "hi": hi, "front": (p[0] + q[0]) / 2,
                                     "back": f["pos"], "face": f})
                        break
        if not legs:
            continue
        # The corner square goes to the longer leg: extend it to the other leg's wall face.
        for i in range(len(legs)):
            for j in range(len(legs)):
                if i == j or legs[i]["axis"] == legs[j]["axis"]:
                    continue
                li, lj = legs[i], legs[j]
                if (li["hi"] - li["lo"]) < (lj["hi"] - lj["lo"]):
                    continue
                # Does lj's front line meet li's extent end? Extend li to lj's back face.
                if abs(lj["front"] - li["hi"]) <= COUNTER_END_M and abs(lj["back"] - li["hi"]) <= COUNTER_DEPTH_M[1]:
                    li["hi"] = max(li["hi"], lj["back"])
                elif abs(lj["front"] - li["lo"]) <= COUNTER_END_M:
                    li["lo"] = min(li["lo"], lj["back"])
        for leg in legs:
            f0, f1 = sorted((leg["front"], leg["back"]))
            rect = (leg["lo"], f0, leg["hi"], f1) if leg["axis"] == "h" else (f0, leg["lo"], f1, leg["hi"])
            front_dir = (0.0, math.copysign(1.0, leg["front"] - leg["back"])) if leg["axis"] == "h" else \
                (math.copysign(1.0, leg["front"] - leg["back"]), 0.0)
            out.append({"rect_f": rect, "front_f": front_dir, "segs": chain, "leg": leg["seg"],
                        "length": leg["hi"] - leg["lo"], "depth": abs(leg["front"] - leg["back"]),
                        "wall_face": leg["face"]})
    return out


BURNER_RADIUS_M = (0.04, 0.14)    # 26 Oct 2026: a hob's burner is a full circle 8-28 cm across ...
HOB_BURNERS = 3                   # ... and a hob draws at least this many


def kitchen_signs(segs: list, area=None) -> dict:
    """26 Oct 2026 (module docstring): the kitchen fixtures drawn by loose circles among ``segs`` (only those whose
    centre lies in ``area``, a polygon, when given): ``{"sink": drains, "hob": burners}`` (a drain: a full circle
    ``DRAIN_RADIUS_M``; a burner: ``BURNER_RADIUS_M``); the hob counts only with at least ``HOB_BURNERS`` burners.
    Empty when there is neither."""
    drains = burners = 0
    for s in segs:
        circle = _full_circle(s)
        if circle is None or (area is not None and not area.contains(Point(circle[0]))):
            continue
        if DRAIN_RADIUS_M[0] <= circle[1] <= DRAIN_RADIUS_M[1]:
            drains += 1
        elif BURNER_RADIUS_M[0] <= circle[1] <= BURNER_RADIUS_M[1]:
            burners += 1
    out = {}
    if drains:
        out["sink"] = drains
    if burners >= HOB_BURNERS:
        out["hob"] = burners
    return out


def counter_run_evidence(legs: list[dict], segs: list, theta: float) -> Optional[str]:
    """26 Oct 2026 (user: "a counter needs a sink, hob or fridge"; module docstring): why the legs of a counter run
    (``counter_rule``'s dicts, aligned frame) are a kitchen counter, else None: two legs along two walls that meet at a
    corner (an L or a U run), or a kitchen fixture drawn on the run (a sink's drain or a hob's burners in a leg,
    ``kitchen_signs``) or a kitchen block near it (``_kitchen_near``; ``segs`` are the strokes around it). One straight
    0.45-0.75 m deep run along one wall without any of these may be a wardrobe, a shelf or a sideboard."""
    from shapely.geometry import box as sbox

    rects = [sbox(*leg["rect_f"]) for leg in legs]
    for i, a in enumerate(legs):
        for j in range(i + 1, len(legs)):
            if bool(a["front_f"][0]) != bool(legs[j]["front_f"][0]) and \
                    rects[i].distance(rects[j]) <= COUNTER_END_M + 1e-9:
                return "an L or U run: two legs along two walls meet at a corner"
    _to_f, from_f = _frame(theta)
    polys = [Polygon([from_f(p) for p in r.exterior.coords]) for r in rects]
    for poly in polys:
        signs = kitchen_signs(segs, poly)
        if signs:
            return "a kitchen fixture drawn on the run (" + ", ".join(f"{k}: {v} circles" for k, v in
                                                                       sorted(signs.items())) + ")"
    if polys and _kitchen_near(unary_union(polys), segs):
        return f"a kitchen appliance block within {KITCHEN_NEAR_M:.1f} m of the run"
    return None


def _wall_faces(walls: list, openings: list, to_f) -> list[dict]:
    """Both long faces of every axis wall in the aligned frame: {"axis", "pos", "lo", "hi", "normal"} where
    ``normal`` is the side of the face away from the wall (+1 / -1)."""
    faces = []
    for w in walls:
        start, end, t = (w["start"], w["end"], w["thickness"]) if isinstance(w, dict) else (w.start, w.end, w.thickness)
        a, b = to_f(start), to_f(end)
        if abs(a[1] - b[1]) <= 0.01:
            c, lo, hi = (a[1] + b[1]) / 2, min(a[0], b[0]), max(a[0], b[0])
            faces.append({"axis": "h", "pos": c + t / 2, "lo": lo, "hi": hi, "normal": 1.0})
            faces.append({"axis": "h", "pos": c - t / 2, "lo": lo, "hi": hi, "normal": -1.0})
        elif abs(a[0] - b[0]) <= 0.01:
            c, lo, hi = (a[0] + b[0]) / 2, min(a[1], b[1]), max(a[1], b[1])
            faces.append({"axis": "v", "pos": c + t / 2, "lo": lo, "hi": hi, "normal": 1.0})
            faces.append({"axis": "v", "pos": c - t / 2, "lo": lo, "hi": hi, "normal": -1.0})
    return faces


def _is_cap(p, q, faces: list[dict]) -> bool:
    """A segment with one end on a wall face, perpendicular to that face: the end of a counter run, not a leg."""
    horizontal = abs(p[1] - q[1]) <= 0.003
    for end in (p, q):
        for f in faces:
            if f["axis"] == "h" and not horizontal and abs(end[1] - f["pos"]) <= COUNTER_END_M \
                    and f["lo"] - COUNTER_END_M <= end[0] <= f["hi"] + COUNTER_END_M:
                return True
            if f["axis"] == "v" and horizontal and abs(end[0] - f["pos"]) <= COUNTER_END_M \
                    and f["lo"] - COUNTER_END_M <= end[1] <= f["hi"] + COUNTER_END_M:
                return True
    return False


def _near_face(p, faces: list[dict]) -> bool:
    """Whether point ``p`` (aligned frame) lies within 50 mm of a wall face."""
    for f in faces:
        across, along = (p[1], p[0]) if f["axis"] == "h" else (p[0], p[1])
        if abs(across - f["pos"]) <= COUNTER_END_M and f["lo"] - COUNTER_END_M <= along <= f["hi"] + COUNTER_END_M:
            return True
    return False


# --------------------------------------------------------------------------
# Footprints, fronts, evidence
# --------------------------------------------------------------------------

def min_rect(pts) -> tuple[list[tuple[float, float]], float]:
    """Corners and area of the minimum-area rectangle of a point set (cv2.minAreaRect, fast on thousands of
    points; coordinates are shifted to the first point to keep float32 precision)."""
    import cv2

    arr = np.asarray(pts, dtype=np.float64)
    o = arr[0]
    box = cv2.boxPoints(cv2.minAreaRect((arr - o).astype(np.float32)))
    corners = [(float(x) + o[0], float(y) + o[1]) for x, y in box]
    return corners, math.dist(corners[0], corners[1]) * math.dist(corners[1], corners[2])


def short_side(segs: list[Seg]) -> float:
    """Short side of the minimum-area rectangle of a stroke set (0 for one straight line, whatever its angle)."""
    pts = list({p for s in segs for p in s.pts})
    if len(pts) < 3:
        return 0.0
    c, _ = min_rect(pts)
    return min(math.dist(c[0], c[1]), math.dist(c[1], c[2]))


def _short_ids(ids, limit: int = 12) -> str:
    """``id_ranges`` of ``ids``, at most ``limit`` entries (then ``... (+n)``)."""
    parts = id_ranges(ids).split(",") if ids else []
    if len(parts) <= limit:
        return ",".join(parts)
    return ",".join(parts[:limit]) + f",... (+{len(parts) - limit})"


def circle_fit(segs: list[Seg]) -> Optional[dict]:
    """``{"share", "radius"}`` of a least-squares circle through the piece's outline: the convex hull of its stroke
    points, sampled every ~1 cm (sampling the outline, not the vertices: a rectangle's 4 corners lie on a circle
    too). ``share`` = the fraction of the outline within max(10 mm, 3 % r) of the circle."""
    return _circle_fit_pts([p for s in segs for p in s.pts])


def _circle_fit_pts(pts) -> Optional[dict]:
    """``circle_fit`` of a point set (fix round after P6a: also the outline polygon of a split's table)."""
    from shapely.geometry import MultiPoint

    if len(set(pts)) < 3:
        return None
    hull = MultiPoint(pts).convex_hull
    if hull.geom_type != "Polygon" or hull.area <= 0:
        return None
    ring = hull.exterior
    n = max(64, min(2000, int(ring.length / 0.01)))
    samples = np.array([ring.interpolate(k * ring.length / n).coords[0] for k in range(n)])
    o = samples.mean(axis=0)
    xs, ys = samples[:, 0] - o[0], samples[:, 1] - o[1]
    a = np.c_[2.0 * xs, 2.0 * ys, np.ones(n)]
    sol, *_ = np.linalg.lstsq(a, xs * xs + ys * ys, rcond=None)
    cx, cy, c = sol
    r2 = c + cx * cx + cy * cy
    if r2 <= 0:
        return None
    r = math.sqrt(r2)
    d = np.hypot(xs - cx, ys - cy)
    share = float(np.mean(np.abs(d - r) <= max(ROUND_TOL_M, ROUND_TOL_REL * r)))
    return {"share": round(share, 3), "radius": round(r, 4)}


def round_shape(segs: list[Seg]) -> dict:
    """``{"shape": "round", "circle_fit": {...}}`` when a circle fits >= 90 % of the piece's outline
    (docs/milestone7.md §6.4: a round side table), else ``{}``."""
    fit = circle_fit(segs)
    if fit is None or fit["share"] < ROUND_SHARE:
        return {}
    return {"shape": "round", "circle_fit": fit}


def poly_round_shape(poly) -> dict:
    """``round_shape`` of an outline polygon (fix round after P6a: the round table a rug split finds)."""
    fit = _circle_fit_pts([tuple(c) for c in poly.exterior.coords])
    if fit is None or fit["share"] < ROUND_SHARE:
        return {}
    return {"shape": "round", "circle_fit": fit}


def footprint(pts, theta: float) -> tuple[tuple[float, float], float, float, float, list]:
    """(centre, extent along u, extent along v, angle of u in deg, corners): the minimum-area rectangle, snapped to
    the plan's dominant orientation when within 3 deg of it."""
    to_f, from_f = _frame(theta)
    fp = [to_f(p) for p in pts]
    xs = [p[0] for p in fp]
    ys = [p[1] for p in fp]
    frame_area = (max(xs) - min(xs)) * (max(ys) - min(ys))
    c, area = min_rect(pts)
    if len(pts) >= 3 and area > 1e-12 and frame_area > 1.02 * area:     # round pieces stay in the frame
        c = c + [c[0]]
        ang = math.degrees(math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]))
        off = (ang - theta) % 90.0
        off = min(off, 90.0 - off)
        if off > SNAP_DEG:
            angle_u = ang % 180.0
            ext_u, ext_v = math.dist(c[0], c[1]), math.dist(c[1], c[2])
            centre = ((c[0][0] + c[2][0]) / 2.0, (c[0][1] + c[2][1]) / 2.0)
            return centre, ext_u, ext_v, angle_u, [tuple(p) for p in c[:4]]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    corners = [from_f(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    centre = from_f(((x0 + x1) / 2.0, (y0 + y1) / 2.0))
    return centre, x1 - x0, y1 - y0, theta % 180.0, corners


def size_rotation(ext_u: float, ext_v: float, angle_u: float, front_deg: Optional[float]):
    """(size [width, depth], rotation_deg) in the codebase convention: an unrotated piece faces -Y, width across
    the front; without a front the width is the longer side."""
    if front_deg is None:
        if ext_u >= ext_v:
            return (round(ext_u, 4), round(ext_v, 4)), round(angle_u % 180.0, 3)
        return (round(ext_v, 4), round(ext_u, 4)), round((angle_u + 90.0) % 180.0, 3)
    rotation = (front_deg + 90.0) % 360.0
    d = abs((front_deg - angle_u + 90.0) % 180.0 - 90.0)      # 0 when the front is along u
    if d < 45.0:
        return (round(ext_v, 4), round(ext_u, 4)), round(rotation, 3)
    return (round(ext_u, 4), round(ext_v, 4)), round(rotation, 3)


def id_ranges(ids) -> str:
    """``line:3,line:4,line:5,curve:9`` -> ``curve:9,line:3-5`` (segment suffixes dropped). Numeric ids are
    grouped into ranges per prefix; other ids (``INSERT:4B/3``) follow sorted, so the text does not depend on the
    cluster order (a DWG and its DXF give the same evidence)."""
    groups: dict[str, list[int]] = {}
    other: list[str] = []
    for sid in ids:
        base = sid.split("#", 1)[0]
        head, _, tail = base.partition(":")
        if tail.isdigit():
            groups.setdefault(head, []).append(int(tail))
        elif base not in other:
            other.append(base)
    parts = []
    for head in sorted(groups):
        nums = sorted(set(groups[head]))
        start = prev = nums[0]
        for n in nums[1:] + [None]:
            if n is not None and n == prev + 1:
                prev = n
                continue
            parts.append(f"{head}:{start}" if start == prev else f"{head}:{start}-{prev}")
            if n is not None:
                start = prev = n
    return ",".join(parts + sorted(other))


def _sides(corners) -> list[tuple[tuple, tuple]]:
    return [(corners[i], corners[(i + 1) % 4]) for i in range(4)]


def _outward_deg(side, centre) -> float:
    mx, my = (side[0][0] + side[1][0]) / 2.0, (side[0][1] + side[1][1]) / 2.0
    return math.degrees(math.atan2(my - centre[1], mx - centre[0])) % 360.0


def _snap_deg(deg: float, theta: float) -> float:
    k = round((deg - theta) / 90.0)
    return round((theta + 90.0 * k) % 360.0, 3)


def near_wall_sides(sides, centre, wall_polys: list) -> list[int]:
    """Indices of the sides that have a wall within ``FRONT_WALL_M`` in front of them: the probe runs from the
    side's midpoint outwards, perpendicular to the side. (Measuring the midpoint's distance to any wall counted the
    short sides of a piece <= 0.5 m deep as near the wall its back touches, so a shallow piece against one wall got
    no front; M11 diagnosis, real02.)"""
    out = []
    for k, side in enumerate(sides):
        (ax, ay), (bx, by) = side
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        length = math.hypot(bx - ax, by - ay)
        if length < 1e-9:
            continue
        nx, ny = (by - ay) / length, -(bx - ax) / length
        if nx * (mx - centre[0]) + ny * (my - centre[1]) < 0:
            nx, ny = -nx, -ny
        probe = LineString([(mx, my), (mx + nx * FRONT_WALL_M, my + ny * FRONT_WALL_M)])
        if any(w.distance(probe) <= 1e-9 for w in wall_polys):
            out.append(k)
    return out


def front_candidates(piece_segs: list[Seg], centre, corners, wall_polys: list, others: list, theta: float,
                     table: dict) -> list[dict]:
    """Deterministic front candidates (§2.8): the only side within 0.25 m of a wall is the back; the side holding
    >= 2 small closed shapes is a bed's head (pillows); a chair-sized piece faces the nearest table-sized piece."""
    out = []
    sides = _sides(corners)
    near = [sides[k] for k in near_wall_sides(sides, centre, wall_polys)]
    if len(near) == 1:
        back = _outward_deg(near[0], centre)
        out.append({"front_deg": _snap_deg(back + 180.0, theta),
                    "rule": "only side within 0.25 m of a wall is the back"})
    # Pillows: >= 2 small closed contours next to one side.
    small = [p for p, _ in contours(piece_segs) if 0.15 <= max(_rect_sides(p)) <= 0.8 and min(_rect_sides(p)) >= 0.08]
    if len(small) >= 2:
        best = None
        tied = False
        for k, side in enumerate(sides):
            line = LineString(side)
            reach = 0.3 * math.dist(*sides[(k + 1) % 4])          # 30 % of the piece's extent away from the side
            n = sum(1 for p in small if line.distance(p.centroid) <= reach)
            if n >= 2 and best is not None and n == best[0]:
                tied = True
            elif n >= 2 and (best is None or n > best[0]):
                best, tied = (n, side), False
        # Two sides with the same count: the rule cannot tell the head (picking the first side made mirrored twins
        # disagree: real02's r_L0_yatak_odasi_3 bed lost its front, its twin kept one; M11 diagnosis).
        if best is not None and not tied:
            head = _outward_deg(best[1], centre)
            out.append({"front_deg": _snap_deg(head + 180.0, theta),
                        "rule": "head = side with >= 2 small closed shapes"})
    # A chair faces the nearest table.
    u = math.dist(*sides[0])
    v = math.dist(*sides[1])
    if max(u, v) <= 0.7:
        best = None
        for o in others:
            if o["poly"] is None:
                continue
            if not (fits(table, "table_dining", o["size"]) or fits(table, "table_coffee", o["size"])):
                continue
            seats = [x for x in others
                     if x is not o and max(x["size"]) <= 0.7 and x["poly"].distance(o["poly"]) <= 0.5]
            if len(seats) + 1 < 2:                    # a table has at least two seats around it
                continue
            d = o["poly"].distance(Point(centre))
            if d <= 0.5 + max(u, v) / 2 and (best is None or d < best[0]):
                best = (d, o)
        if best is not None:
            tc = best[1]["poly"].centroid
            deg = math.degrees(math.atan2(tc.y - centre[1], tc.x - centre[0]))
            out.append({"front_deg": _snap_deg(deg, theta), "rule": "chair faces the nearest table"})
    uniq: list[dict] = []
    for c in out:
        same = [u for u in uniq if abs(c["front_deg"] - u["front_deg"]) < 1e-6]
        if same:
            same[0]["rule"] += "; " + c["rule"]          # rules that agree are kept together
        else:
            uniq.append(dict(c))
    return uniq


# --------------------------------------------------------------------------
# Main entry
# --------------------------------------------------------------------------

@dataclass
class _Ctx:
    file_rel: str
    page_no: Optional[int]
    units_to_m: Optional[float]
    theta: float
    level_id: Optional[str]

    def evidence(self, ids, confidence: float = FOOTPRINT_CONFIDENCE, raster: bool = False, box=None,
                 method: Optional[str] = None, note: Optional[str] = None) -> dict:
        m = method or ("raster" if raster else "vector")
        if m == "raster":
            confidence = min(confidence, 0.7)
        ev = B.evidence(self.file_rel, m, round(confidence, 3), page=self.page_no, entity=id_ranges(ids) or None,
                        pixel_box=box if (m == "raster" and box) else None)
        if note:
            ev["note"] = note
        return ev

    def box(self, corners) -> list[float]:
        xs = [p[0] for p in corners]
        ys = [p[1] for p in corners]
        bx = [min(xs), min(ys), max(xs), max(ys)]
        if self.units_to_m:
            bx = [v / self.units_to_m for v in bx]
        return [round(v, 3) for v in bx]


def _face_info(faces, point) -> tuple[Optional[str], Optional[str]]:
    """(room_type, label) of the face containing ``point``; faces are polygons, point lists or dicts with
    ``polygon`` and optional ``room_type``/``label``."""
    for f in faces or []:
        if isinstance(f, dict):
            poly = f.get("polygon")
            poly = poly if hasattr(poly, "contains") else Polygon(poly)
            if poly.contains(Point(point)):
                return f.get("room_type"), f.get("label")
        else:
            poly = f if hasattr(f, "contains") else Polygon(f)
            if poly.contains(Point(point)):
                return None, None
    return None, None


def furniture(strokes_m: list[Stroke], owned: set, walls: list[WallItem], openings: list[OpeningItem], texts_m: list,
              dims: list, outline, faces: list, *, wall_strokes=(), site_walls=(), level_id: Optional[str] = None,
              file_rel: Optional[str] = None, page_no: Optional[int] = None, units_to_m: Optional[float] = None,
              size_table: Optional[dict] = None, notes: Optional[list] = None, extra_out: Optional[list] = None,
              symbols_out: Optional[list] = None
              ) -> tuple[list[FurnitureItem], list[dict], list[dict]]:
    """Furniture pieces typed by rules or block names, AI candidates and site decor (all page metres).

    ``owned``: stroke ids the openings own; ``wall_strokes``: ids of the wall primitives (hatch lines, fills) that are
    walls; ``site_walls``: the plot/other walls (WallItems or ``site.boundary_walls`` dicts) so their outline strokes
    are not decor; ``outline``: the building outline (shapely polygon or point list; None -> from ``walls``);
    ``faces``: room faces (polygons, or dicts with ``polygon``, ``room_type``, ``label``) for room checks and hints;
    ``dims``: dimension candidates exposing ``stroke_ids``. ``notes`` (a list) receives report lines.
    Returns ``(pieces, candidates, decor)``: rule/block-name typed pieces plus the unknown composites and oversize
    clusters (never asked); AI candidate dicts ``{key, footprint, strokes, bbox, room_hint, front_candidates, fits,
    item}`` whose ``item`` is the FurnitureItem (``unknown``, ``unverified``, ``type_method "none"``) to keep until
    answers exist; site decor dicts ``{kind, center, size, evidence[, id]}``.

    Milestone 12 (track R): clusters nobody types (larger than 4.5 m, composites, parts fitting no type) are re-read
    (``reread``). Every piece and candidate whose strokes are a symbol gets ``details["symbol"]`` (``whole_symbol``;
    or ``details["not_furniture"]`` for a column or decor) for ``reading.read_furniture``. With ``extra_out`` (a list)
    the never-asked unknown pieces that fit a type become extra candidates there (``extra_key``; the core asks them
    after its own); with ``symbols_out`` the symbols found inside re-read clusters are appended there.
    """
    notes = notes if notes is not None else []
    if size_table is None:
        table, source = load_size_table()
    else:
        table, source = size_table, "given size table"
    notes.append(f"furniture size checks use the {source}")
    ref = walls[0].evidence if walls else {}
    ctx = _Ctx(file_rel or ref.get("file", ""), page_no if page_no is not None else ref.get("page"), units_to_m,
               _dominant(walls), level_id)
    raster_page = bool(strokes_m) and all(st.source == "raster" for st in strokes_m)

    drop = set(owned or ()) | set(wall_strokes or ()) | _dimension_ids(dims)
    segs = _segments(strokes_m, drop)
    boxes = _text_boxes(texts_m)
    if boxes:
        tree = STRtree(boxes)
        whole_in: dict[str, bool] = {}
        flags = []
        for s in segs:
            if s.stroke.source == "vector":
                # Milestone 10 (real02): a vector stroke is a glyph only when all of it lies in a text box; a room
                # label written over a fixture (BANYO over the WC bowl) must not cut the fixture's outline.
                inside = whole_in.get(s.stroke.id)
                if inside is None:
                    inside = whole_in[s.stroke.id] = bool(len(tree.query(_stroke_geom(s.stroke), predicate="within")))
            else:
                inside = bool(len(tree.query(s.geom, predicate="within")))
            if inside and _stair_layer_line(s):
                inside = False         # 23 Nov 2026 (stairs round): a tread under a room label is drawing
            flags.append(inside)
        # Bathroom sense of 26 Oct 2026 (module docstring): a short stroke of an outline that a text covers whole
        # (a "50" written over a basin's bowl) continues the outline on both sides: it is drawing, not a glyph.
        in_box = [s for s, f in zip(segs, flags) if f and s.stroke.source == "vector"]
        back = {id(in_box[i]) for i in under_text(in_box, [s for s, f in zip(segs, flags) if not f])}
        if back:
            kept_ids = sorted({s.stroke.id for s in in_box if id(s) in back}, key=_id_key)
            notes.append(f"{len(back)} strokes inside text boxes kept: they continue a drawn outline under the text "
                         f"(26 Oct 2026): {_short_ids(kept_ids)}")
        glyphs = sum(1 for s, f in zip(segs, flags) if f and id(s) not in back)
        segs = [s for s, f in zip(segs, flags) if not f or id(s) in back]
        if glyphs:
            notes.append(f"{glyphs} glyph strokes inside text boxes ignored")
    wall_geom = _wall_geometry(walls, openings, list(site_walls or ()))
    kept, n_outline = _drop_outline(segs, wall_geom)
    kept_ids = {id(s) for s in kept}
    near_wall = [s for s in segs if id(s) not in kept_ids]
    notes.append(f"{n_outline} stroke segments dropped as wall outline (>= 90 % within 20 mm of walls/openings)")
    kept, sill_ids = _drop_opening_lines(kept, wall_geom)
    if sill_ids:
        notes.append(f"{len(sill_ids)} straight strokes on opening layers along the walls (sills, trims) are no "
                     f"furniture: {_short_ids(sill_ids)}")
    # Milestone 10 (real02's attic): the long sides of an outline larger than any piece in both directions (the
    # mansard's break line runs through the bathrooms) are no furniture strokes: they would chain every fixture they
    # touch into one cluster. A long piece drawn by separate lines (one 5 m stroke per side) stays.
    def _area_outline(s: Seg) -> bool:
        b = s.stroke.bbox()
        return min(b[2] - b[0], b[3] - b[1]) > MAX_SIDE_M
    long_lines = [s for s in kept if not s.curve and not s.dot and s.length > MAX_SIDE_M and _area_outline(s)]
    if long_lines:
        kept = [s for s in kept if s not in long_lines]
        notes.append(f"{len(long_lines)} sides of outlines larger than {MAX_SIDE_M} m both ways are no furniture: "
                     f"{_short_ids([s.id for s in long_lines])}")

    poly = _as_polygon(outline)
    if poly is None or poly.is_empty:
        poly = TP.building_outline(walls, openings)
    inside_poly = poly.buffer(0.001)
    shapely.prepare(inside_poly)
    mids = np.array([s.geom.centroid if not s.dot else s.geom for s in kept], dtype=object)
    inside_mask = shapely.contains(inside_poly, mids) if len(mids) else np.zeros(0, bool)
    inside = [s for s, m in zip(kept, inside_mask) if m]
    outside = [s for s, m in zip(kept, inside_mask) if not m]
    # Pod F2 (synthetic-07's attic): a long straight stroke that crosses the building outline (a roof ridge or eaves
    # line drawn on the top plan, a grid axis, a section line) is no furniture stroke: it would chain every piece and
    # door leaf it touches into one cluster. Strokes outside the outline (site decor) are not touched.
    crossing = [s for s in inside if not s.curve and not s.dot and s.length > MAX_SIDE_M
                and s.geom.difference(inside_poly).length > OUTLINE_NEAR_M]
    if crossing:
        drop_ids = {id(s) for s in crossing}
        inside = [s for s in inside if id(s) not in drop_ids]
        notes.append(f"{len(crossing)} straight strokes longer than {MAX_SIDE_M} m that cross the building outline "
                     f"are no furniture: {_short_ids([s.id for s in crossing])}")
    pool = [s for s in near_wall if inside_poly.contains(s.geom.centroid if not s.dot else s.geom)]

    clusters = clusters_of(inside)
    taken: set = set()
    for cl in sorted(clusters, key=lambda c: -_bbox_area(c.bounds(ctx.theta))):
        reclose(cl, pool, taken, ctx.theta)
    clusters = group_treads(clusters, ctx.theta, wall_geom, notes)
    clusters = _merge_contained(clusters, table, ctx.theta)

    wall_polys = [TP.wall_polygon(w) for w in walls]
    pieces: list[FurnitureItem] = []
    cands: list[dict] = []
    reread_symbols: list[dict] = []

    def run_legs(cl: Cluster) -> list[dict]:
        """26 Oct 2026 (module docstring): ``counter_rule``'s legs of ``cl`` when the run shows it is a kitchen counter
        (``counter_run_evidence``: an L or U, a sink, hob or kitchen block), else none (noted)."""
        found = counter_rule(cl, walls, openings, ctx.theta)
        if not found:
            return found
        why = counter_run_evidence(found, inside, ctx.theta)
        if why is None:
            notes.append(f"counter-like run of {len(found)} leg(s) at {_short_ids(cl.stroke_ids(), 4)}: one straight "
                         f"run along one wall with no sink, hob or fridge drawn: no kitchen counter (a wardrobe, shelf "
                         f"or sideboard by its size and room; 26 Oct 2026)")
            return []
        for leg in found:
            leg["why"] = why
        return found
    page_containers = containers_of(s.stroke for s in segs)
    details = 0
    line_ids: list[str] = []
    parts_all: list[tuple[Cluster, int]] = []
    l_parts: dict[int, dict] = {}
    for cl in clusters:
        w, h = cl.size(ctx.theta)
        if max(w, h) < DETAIL_M:
            details += 1
            continue
        if short_side(cl.segs) < LINE_DETAIL_M:
            line_ids.extend(cl.stroke_ids())
            continue
        # A stair is read before the L outline: a quarter-turn stair drawn as a closed L with its treads inside is
        # a stair, not a corner sofa (review #11).
        small = max(w, h) <= MAX_SIDE_M
        stair = stair_rule(cl, ctx.theta) if small else None
        lsh = l_shape(cl, ctx.theta) if small and stair is None else None
        if lsh is not None:
            # An L outline is one piece (its rotated minimum rectangle is no footprint): the corner sofa (§1.1).
            l_parts[id(cl)] = lsh
            parts_all.append((cl, 1))
            continue
        fp = footprint([p for s in cl.segs for p in s.pts], ctx.theta)
        oversize = max(fp[1], fp[2]) > MAX_SIDE_M
        if oversize and max(fp[1], fp[2]) <= STAIR_MAX_M and not numbered_stair(Polygon(fp[4]), texts_m):
            # 23 Nov 2026 (stairs round; bench swiss-b263: a 4.51 m straight flight of 16 treads never reached the
            # stair rule): a straight flight of a whole storey is longer than any piece of furniture; up to a stair's
            # length (size table) the stair rule reads it before the cluster is split as an oversize group
            long_stair = stair_rule(cl, ctx.theta)
            if long_stair is not None and stair_cover(long_stair) >= LONG_STAIR_COVER * fp[1] * fp[2]:
                pieces.append(_stair_item(cl, long_stair, fp, ctx, raster_page, notes))
                continue
            # (a flight with other lines in its cluster: the oversize split below parts them; its re-read takes a
            # part up to a stair's length, so the flight keeps its own footprint)
        # Milestone 10 (real02): a kitchen whose counter run, appliances and bar stools touch is one cluster larger
        # than 4.5 m; its counter legs are still read, and the rest is split as usual.
        legs = run_legs(cl) if oversize else None
        if oversize and not legs:
            # Milestone 11 (U8): a kitchen whose counter run is drawn as closed outlines along the walls is split into
            # the counter legs, the hob and sink blocks and the rest (never asked).
            ks = kitchen_split(cl, walls, openings, ctx.theta)
            if ks is not None:
                pieces.extend(kitchen_items(ks, walls, ctx, raster_page, table, wall_polys, notes))
                continue
            # real03 (10 Oct 2026): a living room whose sofa, table, chairs and kitchen blocks touch is one cluster
            # larger than 4.5 m. It is split like a composite (named blocks by instance, the rest by contours); the
            # parts that fit within 4.5 m go on as pieces, and what is still larger is recorded but not built.
            subs = split_composite(cl, table) if len(cl.segs) <= OVERSIZE_SPLIT_MAX_SEGS else []
            small_subs = [(sub, n) for sub, n in subs if max(sub.size(ctx.theta)) <= MAX_SIDE_M]
            if len(subs) > 1 and small_subs:
                parts_all.extend(small_subs)
                rest = [sub for sub, _ in subs if max(sub.size(ctx.theta)) > MAX_SIDE_M]
                notes.append(f"cluster {fp[1]:.2f} x {fp[2]:.2f} m at ({fp[0][0]:.2f}, {fp[0][1]:.2f}) larger than "
                             f"{MAX_SIDE_M} m split into {len(small_subs)} parts"
                             + (f" ({len(rest)} still larger: not built)" if rest else ""))
            else:
                rest = [cl]
                notes.append(f"cluster {fp[1]:.2f} x {fp[2]:.2f} m at ({fp[0][0]:.2f}, {fp[0][1]:.2f}) larger than "
                             f"{MAX_SIDE_M} m: unknown, unverified, not asked, not built")
            for big in rest:
                # Milestone 12 (track R): what stays larger than 4.5 m is re-read (symbol strokes out, one part per
                # block instance and stroke group); only when that gives nothing is it recorded as before.
                got = reread(big, ctx, table, walls, openings, wall_polys, texts_m, notes, raster_page,
                             containers=page_containers,
                             why=f"cluster larger than {MAX_SIDE_M} m") if len(big.segs) <= OVERSIZE_SPLIT_MAX_SEGS \
                    else {"items": [], "symbols": []}
                for it in got["items"]:
                    if it.type == "unknown" and max(it.size) > MAX_SIDE_M:
                        it.details.update(oversize=True, build=False)
                if got["symbols"] or [it for it in got["items"] if not it.details.get("oversize")]:
                    pieces.extend(got["items"])
                    reread_symbols.extend(got["symbols"])
                    notes.append(f"cluster larger than {MAX_SIDE_M} m re-read (M12): {len(got['items'])} pieces, "
                                 f"{len(got['symbols'])} symbols")
                    continue
                bfp = footprint([p for s in big.segs for p in s.pts], ctx.theta)
                signs = kitchen_signs(big.segs)    # 26 Oct 2026: for the reading's kitchen-outline rule
                pieces.append(_unknown(big, bfp, ctx, raster_page, f"cluster larger than {MAX_SIDE_M} m on a side: "
                                       "a group of drawn pieces, not built",
                                       dict({"oversize": True, "build": False},
                                            **({"kitchen_signs": signs} if signs else {}))))
            continue
        if oversize:
            stair = None
        elif not small:
            stair = stair_rule(cl, ctx.theta)
        if stair is not None:
            pieces.append(_stair_item(cl, stair, fp, ctx, raster_page, notes))
            continue
        if not oversize:
            legs = run_legs(cl)
            if legs or not fitting_types(table, (fp[1], fp[2])):
                # Milestone 11 (U8): a kitchen cluster (a counter run, or one that fits no type): its closed counter
                # outlines become the legs and the free blocks (a peninsula), its hob and sink blocks are named, the
                # rest is never asked. Mirrored twins take the same path whichever strokes their clusters hold.
                ks = kitchen_split(cl, walls, openings, ctx.theta)
                if ks is not None:
                    pieces.extend(kitchen_items(ks, walls, ctx, raster_page, table, wall_polys, notes))
                    continue
        if legs:
            used = set()
            for leg in legs:
                pieces.append(_counter_item(leg, walls, ctx, raster_page))
                used.update(id(s) for s in leg["segs"])
            rest = [s for s in cl.segs if id(s) not in used]
            for sub in clusters_of(rest, CLUSTER_M):
                if max(sub.size(ctx.theta)) >= DETAIL_M:
                    parts_all.extend(split_composite(sub, table))
                else:
                    details += 1
            continue
        parts_all.extend(split_composite(cl, table))

    # Footprints of all parts first (the chair rule looks at the tables).
    infos = []
    for part, n in parts_all:
        if max(part.size(ctx.theta)) < DETAIL_M:
            details += 1
            continue
        if short_side(part.segs) < LINE_DETAIL_M:
            line_ids.extend(part.stroke_ids())
            continue
        pts = [p for s in part.segs for p in s.pts]
        lsh = l_parts.get(id(part))
        fp = lsh["fp"] if lsh else footprint(pts, ctx.theta)
        infos.append({"part": part, "n": n, "fp": fp, "size": (fp[1], fp[2]), "poly": Polygon(fp[4]), "l": lsh,
                      "note": lsh["note"] if lsh else None})
    infos = named_instances(infos, table, ctx.theta, notes)
    for info in infos:
        part, n, fp, lsh = info["part"], info["n"], info["fp"], info.get("l")
        if info.get("rug_mark"):
            pieces.append(rug_mark_item(info["rug_mark"], ctx, raster_page))      # fix round after P6a
            continue
        if info.get("rule_type"):
            # Milestone 11: a chair split off a named table block (``_split_named``).
            pieces.append(_rule_item(part.segs, fp, info["rule_type"], info.get("front"), ctx, raster_page, table,
                                     info.get("note") or "split (M11)"))
            continue
        shape = l_details(lsh) if lsh else (round_shape(part.segs) if n == 1 else {})
        if lsh:
            # Integration of the fix round after P4b (the P4b verifier's better fix 1 for the corner sofas): the L's
            # front travels with the candidate as on the re-read path, so the reading's context rule (and the code
            # typing) turns the piece to its open inner corner (real03's f_L0_139 lost it: rotation 90 / front 0)
            shape = dict(shape, l_front=lsh["front_deg"])
        block_item = None if info.get("no_name") else _block_item(part, fp, ctx, raster_page, table, lsh,
                                                                   wall_polys, [o for o in infos if o is not info],
                                                                   extended=False)
        if block_item is not None:
            block_item.details.update(shape)
            if info.get("note"):
                block_item.evidence["note"] = "; ".join(x for x in (block_item.evidence.get("note"), info["note"]) if x)
            pieces.append(block_item)
            continue
        axis_trim = trim_axis_lines(part, ctx.theta) if n == 1 and not lsh else None
        if axis_trim is not None and not fitting_types(table, (axis_trim[0][1], axis_trim[0][2])):
            axis_trim = None                    # only a piece the trimmed outline makes a candidate of
        if axis_trim is not None:
            # Fix round after P4b (module docstring): an axis line through an unnamed piece is no part of it
            # (real03's vanities: 0.85 x 0.80 m with the line, 0.50 x 0.80 m without).
            fp = axis_trim[0]
            info.update(fp=fp, size=(fp[1], fp[2]), poly=Polygon(fp[4]),
                        note="; ".join(x for x in (info.get("note"), axis_trim[1]) if x))
        types = fitting_types(table, (fp[1], fp[2]), "L" if lsh else None)
        rug_split = None
        if n == 1 and types and not lsh and rug_outline(part) is not None:
            # Fix round after P6a (module docstring): a table with its chairs drawn on a rug outline is one part
            # whose box fits a bed (real04's play-room sets f_L1_017/018, 1.63 x 1.52 m), so the gate below never
            # split it and it was asked; it is read as the table, its chairs and a rug mark instead.
            rug_split = split_table_chairs(part, table, ctx.theta)
            if rug_split is not None and not rug_split.get("rug"):
                rug_split = None
        if rug_split is not None or ((n > 1 or not types) and not lsh):
            # Milestone 11 (U10, U8): a composite that is a table with its chairs, or a kitchen counter run with its
            # appliances, is split into its pieces (never asked: the candidates and their keys do not change).
            split = rug_split if rug_split is not None else split_table_chairs(part, table, ctx.theta)
            if split is not None:
                made = table_chair_items(split, ctx, raster_page, table)
                pieces.extend(made)
                if split.get("seat"):
                    # 26 Oct 2026 (module docstring): a cushion with its arms and back is one seat
                    notes.append(f"{split['seat']['type']} at ({fp[0][0]:.2f}, {fp[0][1]:.2f}): {split['seat']['note']}")
                    continue
                notes.append(f"{split['wardrobe']['note']} at ({fp[0][0]:.2f}, {fp[0][1]:.2f}): one wardrobe, not "
                             f"a table with chairs (fix round after P5)" if split.get("wardrobe") else
                             f"table + {len(split['chairs'])} chairs at ({fp[0][0]:.2f}, {fp[0][1]:.2f}) split (M11)"
                             + ("; their rug outline is a rug mark (fix round after P6a)" if split.get("rug") else ""))
                continue
            ks = kitchen_split(part, walls, openings, ctx.theta)
            if ks is not None:
                pieces.extend(kitchen_items(ks, walls, ctx, raster_page, table, wall_polys, notes))
                continue
        if n > 1 or not types:
            reason = (f"possible group of {n} pieces" if n > 1 else "fits no size-table type")
            # Milestone 12 (track R): never asked, so it may be re-read; the re-read is kept when it found more than
            # the one unknown piece it started from.
            got = reread(part, ctx, table, walls, openings, wall_polys, texts_m, notes, raster_page, why=reason,
                         containers=page_containers)
            typed = [it for it in got["items"] if it.type != "unknown"]
            if typed or got["symbols"] or len(got["items"]) > 1:
                pieces.extend(got["items"])
                reread_symbols.extend(got["symbols"])
                notes.append(f"unknown piece {fp[1]:.2f} x {fp[2]:.2f} m at ({fp[0][0]:.2f}, {fp[0][1]:.2f}) "
                             f"({reason}) re-read (M12): {len(got['items'])} pieces, {len(got['symbols'])} symbols")
                continue
            signs = kitchen_signs(part.segs)       # 26 Oct 2026: for the reading's kitchen-outline rule
            pieces.append(_unknown(part, fp, ctx, raster_page, reason,
                                   dict({"composite": n} if n > 1 else {}, **shape,
                                        **({"kitchen_signs": signs} if signs else {}))))
            notes.append(f"unknown piece {fp[1]:.2f} x {fp[2]:.2f} m at ({fp[0][0]:.2f}, {fp[0][1]:.2f}): {reason}")
            continue
        others = [o for o in infos if o is not info]
        if lsh:
            # The open inner corner of an L is its front (the drawn outline decides, before walls or pillows).
            fronts = [{"front_deg": lsh["front_deg"], "rule": "L outline: the open inner corner is the front"}]
        else:
            fronts = front_candidates(part.segs, fp[0], fp[4], wall_polys, others, ctx.theta, table)
        cand = _candidate(part, fp, ctx, raster_page, faces, fronts, types, len(cands) + 1)
        cand["item"].details.update(shape)
        if axis_trim is not None:
            cand["item"].details.update(axis_lines=list(axis_trim[3]), untrimmed_size=list(axis_trim[2]))
        if not lsh:
            # M11: the fronts that would face a wall (an AI front there is vetoed, recognition.symbols._front) and
            # the corner rule's front (used once the type is known to have its back on the long side, core).
            sides = _sides(fp[4])
            cand["wall_fronts"] = [_snap_deg(_outward_deg(sides[k], fp[0]), ctx.theta)
                                   for k in near_wall_sides(sides, fp[0], wall_polys)]
            corner = corner_back_front(fp[0], fp[4], wall_polys, ctx.theta)
            if corner is not None:
                cand["item"].details["corner_front"] = corner
        if lsh:
            cand["footprint"]["shape"] = "L"            # travels with the footprint into the question and decide
        if info.get("note"):
            cand["item"].evidence["note"] = "; ".join(x for x in (cand["item"].evidence.get("note"), info["note"]) if x)
        cands.append(cand)
    if details:
        notes.append(f"{details} drawn details smaller than {DETAIL_M} m ignored")
    if line_ids:
        notes.append(f"{len(line_ids)} line details (minimum rectangle thinner than {LINE_DETAIL_M} m: single lines, "
                     f"not furniture) ignored: {_short_ids(line_ids)}")
    # 23 Nov 2026 (stairs round, UL375): the drawer's stair layer read on its own (``stair_layer_pass``)
    pieces, cands, outside = stair_layer_pass(segs, pieces, cands, outside, wall_polys, texts_m, ctx, raster_page,
                                              notes)
    decor = _site_decor(outside, ctx, raster_page, notes, wall_geom)
    pieces = _m12_pass(pieces, cands, segs, texts_m, openings, ctx, raster_page, table, faces, wall_polys,
                       reread_symbols, notes, extra_out, symbols_out)
    apply_room_checks(pieces, cands, faces, notes)
    return pieces, cands, decor


def _m12_pass(pieces: list[FurnitureItem], cands: list[dict], segs: list[Seg], texts, openings: list, ctx: _Ctx,
              raster: bool, table: dict, faces, wall_polys: list, reread_symbols: list, notes: list,
              extra_out: Optional[list], symbols_out: Optional[list]) -> list[FurnitureItem]:
    """Milestone 12 (track R), the end of ``furniture``: every piece and candidate whose strokes are a symbol (or a
    column, or decor) is marked (``whole_symbol``; the drawing outranks the AI passes, CLAUDE.md trust order); the
    candidates keep their re-read part (``cand["_part"]``) for the core's re-read after the answers; with
    ``extra_out`` the never-asked unknown pieces that fit a type become extra candidates (``extra_candidate``)."""
    index: dict[str, list[Seg]] = {}
    for s in segs:
        index.setdefault(s.stroke.id, []).append(s)
    jambs = opening_jambs(openings)

    def strokes_of(item: FurnitureItem) -> list[Seg]:
        return [s for sid in expand_ids(item.evidence.get("entity")) for s in index.get(sid, [])]

    marked = 0
    for item in pieces + [c["item"] for c in cands]:
        keys = copy_keys(strokes_of(item))
        if keys:
            item.details["copy_keys"] = keys
        if item.type == "stair" or item.details.get("build") is False:
            continue
        found = whole_symbol(strokes_of(item), texts, jambs)
        if found is None or (found["by"] == "layer" and item.type_method in ("rule", "block_name")):
            continue           # a rule or a block name typed it: its layer name says less (real02: "DEKOAKRILIK01")
        item.details["not_furniture" if "as" in found else "symbol"] = dict(found)
        marked += 1
    if marked:
        notes.append(f"{marked} drawn pieces are symbols, columns or decor, not furniture (M12; moved by the reading "
                     f"step)")
    for cand in cands:
        part = strokes_of(cand["item"])
        if part:
            cand["_part"] = Cluster(part)
    if symbols_out is not None:
        symbols_out.extend(reread_symbols)
    if extra_out is None:
        return pieces
    kept = []
    for item in pieces:
        part = strokes_of(item)
        if (item.type != "unknown" or item.details.get("build") is False or item.details.get("symbol")
                or item.details.get("not_furniture") or not part or item.details.get("oversize")):
            kept.append(item)
            continue
        fp = footprint([p for s in part for p in s.pts], ctx.theta)
        if not fitting_types(table, (fp[1], fp[2]), "L" if item.details.get("l_outline") else None):
            kept.append(item)                     # nothing to offer: the reading step lists it (needs review)
            continue
        extra_out.append(extra_candidate(Cluster(part), fp, item, ctx, raster, faces, wall_polys, table))
    if len(kept) < len(pieces):
        notes.append(f"{len(pieces) - len(kept)} never-asked unknown pieces that fit a type are asked as extra "
                     f"questions (M12)")
    return kept


def extra_candidate(part: Cluster, fp, item: FurnitureItem, ctx: _Ctx, raster: bool, faces, wall_polys: list,
                    table: dict) -> dict:
    """An AI candidate for a never-asked unknown piece (Milestone 12): as ``_candidate`` but keyed by its strokes
    (``extra_key``) and keeping the piece's own evidence and details (the re-read reason, a door swing)."""
    shape = "L" if item.details.get("l_outline") else None
    types = fitting_types(table, (fp[1], fp[2]), shape)
    cand = _candidate(part, fp, ctx, raster, faces, front_candidates(part.segs, fp[0], fp[4], wall_polys, [],
                                                                     ctx.theta, table), types, 0)
    key = extra_key(ctx.level_id, part.stroke_ids())
    cand["key"] = key
    cand["extra"] = True
    if shape:
        cand["footprint"]["shape"] = shape
    cand["item"].details.update({k: v for k, v in item.details.items() if k not in ("candidate_key",)},
                                candidate_key=key)
    cand["item"].evidence = item.evidence
    sides = _sides(fp[4])
    cand["wall_fronts"] = [_snap_deg(_outward_deg(sides[k], fp[0]), ctx.theta)
                           for k in near_wall_sides(sides, fp[0], wall_polys)]
    cand["_part"] = part
    return cand


def apply_room_checks(pieces: list[FurnitureItem], candidates: list[dict], faces: list, notes: list) -> None:
    """Room-dependent parts of §2.8, also callable again once the separators are known: a kitchen counter is
    ``verified`` only in a kitchen; a rule stair in a face that is neither hall nor unlabelled is ``unverified``;
    candidates get their ``room_hint``. ``faces``: dicts with ``polygon``, ``room_type``, ``label`` (or bare
    polygons, which carry no room type)."""
    for p in pieces:
        room_type, label = _face_info(faces, p.center)
        if p.type == "kitchen_counter" and p.type_method == "rule":
            p.status = "verified" if room_type == "kitchen" else "unverified"
            if p.status == "unverified" and faces:
                notes.append(f"kitchen counter at ({p.center[0]:.2f}, {p.center[1]:.2f}) not in a kitchen "
                             f"({label or 'unlabelled'}): unverified")
        elif p.type == "stair" and p.type_method == "rule":
            if label is not None and room_type not in (None, "hall", "unknown"):
                if p.status != "unverified":
                    notes.append(f"stair drawn in the labelled room '{label}' ({room_type}): unverified")
                p.status = "unverified"
    for c in candidates:
        room_type, label = _face_info(faces, c["footprint"]["center"])
        c["room_hint"] = label or room_type


def _dominant(walls) -> float:
    from wenart.ingest.generic.openings import dominant_angle
    return dominant_angle(walls) if walls else 0.0


def _unknown(cl: Cluster, fp, ctx: _Ctx, raster: bool, reason: str, details: dict) -> FurnitureItem:
    size, rotation = size_rotation(fp[1], fp[2], fp[3], None)
    box = ctx.box(fp[4])
    ev = ctx.evidence(cl.stroke_ids(), raster=raster, box=box, note=reason)
    item = FurnitureItem(type="unknown", type_raw=None, center=_r(fp[0]), size=size, rotation_deg=rotation,
                         front_deg=None, box=box, entity=cl.stroke_ids()[0], evidence=ev, status="unverified",
                         type_method="none", details=dict(details, reason=reason))
    _wet_details(item, cl.segs, Polygon(fp[4]))
    return item


def _wet_details(item: FurnitureItem, segs: list, area) -> None:
    """28 Nov 2026 (round 5a2, WET2-1 / WET2-4): what an untyped piece draws of a wet fixture (a tray's quadrant,
    diagonal or drain; the tray or tub outlines inside a cluster) goes with it whatever type a pass gives it later
    (``fixture_parts``, ``fixture_signs``; not for more than ``PARTS_SEGS_MAX`` strokes)."""
    if len(segs) > PARTS_SEGS_MAX or "parts" in item.details:
        return
    parts = fixture_parts(segs)
    if parts:
        item.details["parts"] = parts
    fsigns = fixture_signs(segs, area)
    if fsigns:
        item.details["fixture_signs"] = fsigns


def _stair_item(cl: Cluster, stair: dict, fp, ctx: _Ctx, raster: bool, notes: list) -> FurnitureItem:
    size, rotation = size_rotation(fp[1], fp[2], fp[3], None)
    box = ctx.box(fp[4])
    status = "verified"
    flights = stair["flights"]
    turn = "U" if len(flights) == 2 else ("straight" if len(flights) == 1 else "other")
    a = flights[0]
    d = (a["end"][0] - a["start"][0], a["end"][1] - a["start"][1])
    n = math.hypot(*d) or 1.0
    reason = ("no UP arrow, break line or riser text drawn: rise direction and flight order are assumed"
              + ("; two side-by-side flights read as a U-turn (dog-leg) stair" if len(flights) == 2 else "")
              + (f"; {stair['landing_note']}" if stair.get("landing_note") else ""))
    details = {"stair": {"flights": [{k: (list(v) if isinstance(v, tuple) else v) for k, v in f.items()}
                                     for f in flights],
                         "landing": stair["landing"], "direction": [round(d[0] / n, 4), round(d[1] / n, 4)],
                         "direction_assumed": True, "turn": turn, "turn_assumed": True, "void_assumed": True,
                         "riser_m": None, "riser_source": None, "reason": reason}}
    if len(flights) >= 2:                  # 27 Oct 2026: the half landing's end is drawn only when deep enough
        details["stair"]["landing_assumed"] = bool(stair.get("landing_note"))
    for key in ("angled_deg", "read_by", "short_steps", "short_steps_mark"):  # 23-24 Nov 2026: its frame, pass, run
        if stair.get(key) is not None:
            details["stair"][key] = stair[key]
    ev = ctx.evidence(cl.stroke_ids(), raster=raster, box=box,
                      note=(f"short steps (UL381): {stair['short_steps']} risers, marked by "
                            f"{stair.get('short_steps_mark') or 'its outline'}; built as a short run, not a storey's "
                            f"stair" if stair.get("short_steps") else
                            f"stair rule: {len(flights)} flight(s), {', '.join(str(f['lines']) for f in flights)} "
                            f"tread lines"))
    widths = ", ".join(f"{f['width']:.3f}" for f in flights)
    notes.append(f"stair at ({fp[0][0]:.2f}, {fp[0][1]:.2f}): {len(flights)} flight(s) of {widths} m")
    return FurnitureItem(type="stair", type_raw=None, center=_r(fp[0]), size=size, rotation_deg=rotation,
                         front_deg=None, box=box, entity=cl.stroke_ids()[0], evidence=ev, status=status,
                         type_method="rule", details=details)


def _counter_item(leg: dict, walls: list, ctx: _Ctx, raster: bool) -> FurnitureItem:
    to_f, from_f = _frame(ctx.theta)
    x0, y0, x1, y1 = leg["rect_f"]
    corners = [from_f(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    centre = from_f(((x0 + x1) / 2, (y0 + y1) / 2))
    fdir = from_f(leg["front_f"])
    front_deg = round(math.degrees(math.atan2(fdir[1], fdir[0])) % 360.0, 3)
    size, rotation = size_rotation(x1 - x0, y1 - y0, ctx.theta % 180.0, front_deg)
    box = ctx.box(corners)
    status = "unverified"                      # verified by apply_room_checks when it stands in a kitchen
    ids = sorted({s.stroke.id for s in leg["segs"]}, key=_id_key)
    wall_index = None
    best = math.inf
    for k, w in enumerate(walls):
        d = TP.wall_polygon(w).distance(Polygon(corners))
        if d < best:
            best, wall_index = d, k
    note = "kitchen counter rule: chained legs between wall faces"
    if leg.get("why"):
        note += f" ({leg['why']})"                  # 26 Oct 2026: the evidence that the run is a kitchen counter
    ev = ctx.evidence(ids, raster=raster, box=box, note=note)
    return FurnitureItem(type="kitchen_counter", type_raw=None, center=_r(centre), size=size, rotation_deg=rotation,
                         front_deg=front_deg, box=box, entity=ids[0], evidence=ev, status=status, type_method="rule",
                         details={"counter_run": {"wall_id": None, "wall_index": wall_index, "strokes": ids,
                                                  "depth": round(leg["depth"], 4), "length": round(x1 - x0 if
                                                  abs(leg["front_f"][1]) > 0 else y1 - y0, 4)}})


def block_type(names: list[str], size, table: dict, shape: Optional[str] = None, extended: bool = True
               ) -> Optional[str]:
    """Furniture type from DXF block names (innermost first) by the keyword tables (``keyword_type``), resolved by
    the size table for the generic words BED / YATAK, TABLE / MASA and KOLTUK (armchair, sofa; an L-shaped outline:
    the corner sofa); None when no keyword matches."""
    for name in names:
        ftype = keyword_type(name, extended)
        if ftype is None:
            continue
        if ftype == "bed":
            return "bed_double" if fits(table, "bed_double", size) else "bed_single"
        if ftype == "table":
            for t in ("table_dining", "table_coffee", "desk"):
                if fits(table, t, size):
                    return t
            return "table_dining"
        if ftype == "seat":
            # KOLTUK: an armchair (M7) or, when the drawn piece is longer, a sofa; an L outline is a corner sofa.
            if shape == "L":
                return "sofa_corner"
            for t in ("armchair", "sofa"):
                if fits(table, t, size):
                    return t
            return "armchair"
        return ftype
    return None


def _block_chain(part: Cluster) -> Optional[str]:
    """The block chain that draws >= 60 % of a part's segments, or None."""
    chains = [s.stroke.block for s in part.segs if s.stroke.block]
    if not chains or len(chains) < 0.6 * len(part.segs):
        return None
    chain = max(set(chains), key=chains.count)
    return chain if chains.count(chain) >= 0.6 * len(part.segs) else None


def corner_back_front(centre, corners, wall_polys: list, theta: float) -> Optional[float]:
    """The front of an elongated piece standing in a corner: exactly two adjacent sides within ``FRONT_WALL_M`` of a
    wall, one of them the long side (>= ``CORNER_LONG_RATIO`` x the short side) -> the long side is the back. None
    otherwise. Only used for types whose back is their long side (``LONG_BACK_TYPES``: block-named pieces here, AI-typed
    pieces in ``core._apply_decision``), where the general rule (only one side near a wall) gives nothing (real02:
    washbasins and wardrobes drawn in a corner)."""
    sides = _sides(corners)
    near = near_wall_sides(sides, centre, wall_polys)
    if len(near) != 2 or (near[1] - near[0]) % 2 == 0:            # two adjacent sides, not two opposite ones
        return None
    lengths = {k: math.dist(*sides[k]) for k in near}
    long_k, short_k = sorted(near, key=lambda k: -lengths[k])
    if lengths[long_k] < CORNER_LONG_RATIO * lengths[short_k]:
        return None
    return _snap_deg(_outward_deg(sides[long_k], centre) + 180.0, theta)


STRAY_MAX = 2                      # at most this many straight lines are left out of a named block's footprint
CHAIR_RULE_TYPES: tuple[str, ...] = ("chair", "office_chair", "bar_stool", "armchair", "ottoman")


def trim_stray_lines(part: Cluster, ftype: str, table: dict, theta: float) -> Optional[tuple[tuple, str]]:
    """Milestone 12 (real03's ``klozet1``: a 1.15 m axis line through a 0.36 x 0.85 m toilet made it 1.145 x 0.356 m):
    the footprint of a named block without the straight lines that stick out of it (longest first, at most
    ``STRAY_MAX``), when that footprint fits the named type; ``(footprint, note)`` or None."""
    by_stroke: dict[str, list[Seg]] = {}
    for s in part.segs:
        by_stroke.setdefault(s.stroke.id, []).append(s)
    lines = sorted((sid for sid, ss in by_stroke.items() if len(ss) == 1 and not ss[0].curve and not ss[0].dot
                    and len(set(ss[0].pts)) == 2), key=lambda sid: (-by_stroke[sid][0].length, sid))
    left_out: list[str] = []
    for sid in lines[:STRAY_MAX]:
        left_out.append(sid)
        rest = [p for k, ss in by_stroke.items() if k not in left_out for s in ss for p in s.pts]
        if len(rest) < 3:
            return None
        fp = footprint(rest, theta)
        if fits(table, ftype, (fp[1], fp[2])):
            return fp, (f"{len(left_out)} straight line(s) drawn past the {ftype} ({', '.join(left_out)}: an axis or "
                        f"reference line) left out of its footprint")
    return None


AXIS_BOX_M = 0.02                  # the rest of an unnamed piece lies within this of its outline's box ...
AXIS_OVERHANG_M = 0.05             # ... and an axis line sticks out at least this far past the outline at both ends ...
AXIS_CENTRE_SHARE = 0.25           # ... and runs at most this share of the crossed side off the outline's centre


def trim_axis_lines(part: Cluster, theta: float) -> Optional[tuple[tuple, str, tuple[float, float], list[str]]]:
    """Fix round after P4b (module docstring): the footprint of an unnamed piece without the straight
    axis lines drawn through it, or None. A line is left out only when all of these hold (in the plan's aligned frame):
    it is one straight stroke (no curve, no dot), parallel to a frame axis (``SNAP_DEG``); it crosses the inside of the
    piece's largest closed outline (``contours``, both sides >= ``CONTOUR_MIN_M``) within ``AXIS_CENTRE_SHARE`` of
    that outline's side it runs across from its centre; it sticks out at least ``AXIS_OVERHANG_M`` past the outline
    at both ends. At most ``STRAY_MAX`` lines (longest first), and the strokes left must lie within ``AXIS_BOX_M`` of
    the outline's box. Returns ``(footprint, note, untrimmed size, line ids)``."""
    to_f, _ = _frame(theta)
    outline = max((p for p, _m in contours(part.segs) if min(_rect_sides(p)) >= CONTOUR_MIN_M),
                  key=lambda p: p.area, default=None)
    if outline is None:
        return None
    ring = [to_f(p) for p in outline.exterior.coords]
    ox0, oy0 = min(p[0] for p in ring), min(p[1] for p in ring)
    ox1, oy1 = max(p[0] for p in ring), max(p[1] for p in ring)
    cx, cy = (ox0 + ox1) / 2.0, (oy0 + oy1) / 2.0
    by_stroke: dict[str, list[Seg]] = {}
    for s in part.segs:
        by_stroke.setdefault(s.stroke.id, []).append(s)
    axis: list[str] = []
    for sid in sorted(by_stroke, key=lambda k: (-sum(s.length for s in by_stroke[k]), k)):
        ss = by_stroke[sid]
        if len(ss) != 1 or ss[0].curve or ss[0].dot or len(set(ss[0].pts)) != 2 or len(axis) >= STRAY_MAX:
            continue
        (ax, ay), (bx, by) = (to_f(p) for p in ss[0].pts)
        if abs(ay - by) <= abs(ax - bx) * math.tan(math.radians(SNAP_DEG)):        # along x: crosses the x sides
            lo, hi, off, side = min(ax, bx), max(ax, bx), (ay + by) / 2.0 - cy, oy1 - oy0
            reach = (ox0 - lo, hi - ox1)
        elif abs(ax - bx) <= abs(ay - by) * math.tan(math.radians(SNAP_DEG)):      # along y
            lo, hi, off, side = min(ay, by), max(ay, by), (ax + bx) / 2.0 - cx, ox1 - ox0
            reach = (oy0 - lo, hi - oy1)
        else:
            continue
        if min(reach) < AXIS_OVERHANG_M or abs(off) > AXIS_CENTRE_SHARE * side:
            continue
        if not ss[0].geom.intersects(outline.buffer(-1e-4)):
            continue
        axis.append(sid)
    if not axis:
        return None
    rest = [p for k, ss in by_stroke.items() if k not in axis for s in ss for p in s.pts]
    if len(rest) < 3:
        return None
    fr = [to_f(p) for p in rest]
    box = (min(p[0] for p in fr), min(p[1] for p in fr), max(p[0] for p in fr), max(p[1] for p in fr))
    if any(abs(a - b) > AXIS_BOX_M for a, b in zip(box, (ox0, oy0, ox1, oy1))):
        return None
    full = footprint([p for s in part.segs for p in s.pts], theta)
    fp = footprint(rest, theta)
    note = (f"{len(axis)} straight line(s) drawn through and past the outline ({', '.join(axis)}: an axis line) left "
            f"out of its footprint ({full[1]:.2f} x {full[2]:.2f} m with them)")
    return fp, note, (round(full[1], 4), round(full[2], 4)), axis


HEAD_RULE_TYPES: tuple[str, ...] = ("bed_double", "bed_single", "bunk_bed")   # fix round after P5: the pillow rule
SEAT_BACK_TYPES: tuple[str, ...] = ("sofa", "armchair")
SEAT_BACK_RULE = "seat: the only side with no inner line along it is the front (back strip and arms drawn)"
SEAT_LINE_M = (0.10, 0.30)     # a back strip or an arm: a line this far inside a side, along it ...
SEAT_LINE_SHARE = 0.4          # ... covering at least this share of the side


def _drop_rule(fronts: list[dict], prefix: str) -> list[dict]:
    """``front_candidates`` without the rule whose text starts with ``prefix`` (a candidate only that rule gave
    goes)."""
    return [dict(c, rule="; ".join(r for r in c["rule"].split("; ") if not r.startswith(prefix)))
            for c in fronts if any(not r.startswith(prefix) for r in c["rule"].split("; "))]


def seat_back_front(segs: list[Seg], centre, corners, theta: float, long_side: bool = True) -> Optional[float]:
    """Fix round after P5 (module docstring): the front of a sofa or armchair block from its own lines. Its back strip
    and its arms are drawn as straight lines along the back and the two ends, ``SEAT_LINE_M`` inside the outline and
    covering at least ``SEAT_LINE_SHARE`` of the side; the seat opens to the front, the one side with no such line.
    The front is that side when exactly one side has none and the side opposite it has one (and, ``long_side``, it is
    a long side); else None."""
    sides = _sides(corners)
    lengths = [math.dist(*s) for s in sides]
    tan = math.tan(math.radians(SNAP_DEG))
    lined = []
    for k, ((ax, ay), (bx, by)) in enumerate(sides):
        length = lengths[k]
        if length < 1e-6:
            return None
        ux, uy = (bx - ax) / length, (by - ay) / length
        nx, ny = -uy, ux
        if nx * (centre[0] - ax) + ny * (centre[1] - ay) < 0:
            nx, ny = -nx, -ny                                  # the inward normal
        cover: list[tuple[float, float]] = []
        for s in segs:
            if s.curve or s.dot or len(s.pts) != 2:
                continue
            (px, py), (qx, qy) = s.pts
            along = ((px - ax) * ux + (py - ay) * uy, (qx - ax) * ux + (qy - ay) * uy)
            inward = ((px - ax) * nx + (py - ay) * ny, (qx - ax) * nx + (qy - ay) * ny)
            if abs(inward[1] - inward[0]) > abs(along[1] - along[0]) * tan + 1e-9:
                continue                                       # not along the side
            depth = (inward[0] + inward[1]) / 2.0
            if not (SEAT_LINE_M[0] - 1e-9 <= depth <= SEAT_LINE_M[1] + 1e-9):
                continue
            lo, hi = max(0.0, min(along)), min(length, max(along))
            if hi > lo:
                cover.append((lo, hi))
        cover.sort()
        total, end = 0.0, 0.0
        for lo, hi in cover:
            lo = max(lo, end)
            if hi > lo:
                total += hi - lo
                end = hi
        lined.append(total >= SEAT_LINE_SHARE * length - 1e-9)
    open_sides = [k for k in range(4) if not lined[k]]
    if len(open_sides) != 1 or not lined[(open_sides[0] + 2) % 4]:
        return None
    k = open_sides[0]
    if long_side and lengths[k] < lengths[(k + 1) % 4] - 1e-6:
        return None
    return _snap_deg(_outward_deg(sides[k], centre), theta)


def _unique_front(fronts: list[dict]) -> Optional[dict]:
    """The one deterministic front of ``front_candidates`` (rules that agree are merged there), else None."""
    return fronts[0] if len(fronts) == 1 else None


def _block_item(part: Cluster, fp, ctx: _Ctx, raster: bool, table: dict,
                lsh: Optional[dict] = None, wall_polys: Optional[list] = None,
                others: Optional[list] = None, extended: bool = True) -> Optional[FurnitureItem]:
    """A piece typed by its block name. Its front: the L outline's open corner for a corner sofa; else the unique
    deterministic front of ``front_candidates`` (§2.8: the only side near a wall is the back, a bed's pillows, a
    chair facing a table), else, for a type whose back is its long side, the corner rule (``corner_back_front``);
    else none (frontless types never get one). Block-named pieces are never asked (§3.3), so without this the drawn
    front was lost and the builder faced the piece by its footprint rotation alone (real02: every washbasin and two
    wardrobes faced the wall, a bed stood with its head in the room, toilets turned 90 deg)."""
    chain = _block_chain(part)
    if chain is None:
        return None
    names = list(reversed(chain.split("/")))
    ftype = block_type(names, (fp[1], fp[2]), table, "L" if lsh else None, extended)
    if ftype is None:
        return None
    trim_note = None
    if not lsh and not fits(table, ftype, (fp[1], fp[2])):
        trimmed = trim_stray_lines(part, ftype, table, ctx.theta)
        if trimmed is not None:
            fp, trim_note = trimmed
    front, rule = (lsh["front_deg"], None) if lsh and ftype == "sofa_corner" else (None, None)
    if front is None and ftype not in FRONTLESS_BLOCK_TYPES and wall_polys is not None:
        fronts = front_candidates(part.segs, fp[0], fp[4], wall_polys, list(others or []), ctx.theta, table)
        if ftype not in CHAIR_RULE_TYPES:
            # Milestone 12: "a chair faces the nearest table" is for seats; a toilet or washing machine named by its
            # block next to a table-sized piece is no chair (real03: toilets and washing machines faced sideways).
            fronts = _drop_rule(fronts, "chair faces")
        if ftype not in HEAD_RULE_TYPES:
            # Fix round after P5 (module docstring): the pillow rule finds a bed's head; on a sofa or armchair block
            # the small closed shapes are its arm ends or cushions (P5 real04: the oyun sofas faced away).
            fronts = _drop_rule(fronts, "head = side")
        if ftype in SEAT_BACK_TYPES:
            strip = seat_back_front(part.segs, fp[0], fp[4], ctx.theta, long_side=ftype != "armchair")
            if strip is not None and not fronts:
                fronts = [{"front_deg": strip, "rule": SEAT_BACK_RULE}]
        found = _unique_front(fronts)
        if found is not None:
            front, rule = found["front_deg"], found["rule"]
            width, depth = size_rotation(fp[1], fp[2], fp[3], front)[0]
            if ftype in LONG_BACK_TYPES and width * CORNER_LONG_RATIO <= depth:
                front, rule = None, None          # its short end on the wall: the front is one of the long sides
        elif ftype in LONG_BACK_TYPES:
            front = corner_back_front(fp[0], fp[4], wall_polys, ctx.theta)
            rule = "corner: the long side against a wall is the back" if front is not None else None
    size, rotation = size_rotation(fp[1], fp[2], fp[3], front)
    box = ctx.box(fp[4])
    ok = fits(table, ftype, (fp[1], fp[2]))
    note = None if ok else f"block name says {ftype} but {fp[1]:.2f} x {fp[2]:.2f} m does not fit its size range"
    note = "; ".join(x for x in (trim_note, note) if x) or None
    if rule:
        note = "; ".join(x for x in (note, f"front {front:g} deg: {rule}") if x)
    ev = ctx.evidence(part.stroke_ids(), confidence=0.9, raster=raster, box=box, note=note)
    ev["block"] = chain
    item = FurnitureItem(type=ftype, type_raw=chain, center=_r(fp[0]), size=size, rotation_deg=rotation,
                         front_deg=round(front, 3) if front is not None else None, box=box,
                         entity=part.stroke_ids()[0], evidence=ev, status="verified" if ok else "unverified",
                         type_method="block_name")
    if rule:
        item.details["front_rule"] = rule
    return item


# --------------------------------------------------------------------------
# Milestone 10: L outlines and named block instances
# --------------------------------------------------------------------------

def l_shape(cl: Cluster, theta: float) -> Optional[dict]:
    """An L-shaped outline in the plan's aligned frame (docs/milestone10.md §1.1: the drawn corner sofas of real02's
    basement): the largest top contour fills its box but for one open corner (>= 15 % of the box, the rest open
    <= 8 %: rounded or stepped corners), both arms 0.5-1.3 m deep. The arm along the longer side is the main seat,
    the other arm the chaise (it runs the full depth of the box); the open corner is the front. ``chaise_side`` is
    seen from the front, i.e. by someone standing there and facing the piece. Returns ``{"fp", "front_deg",
    "chaise_side", "chaise_depth", "seat_depth", "chaise_width", "note"}`` (``fp`` as ``footprint``: the box) or
    None."""
    tops = top_contours(cl)
    if not tops:
        return None
    to_f, from_f = _frame(theta)
    pts = [to_f(p) for s in cl.segs for p in s.pts]
    x0, y0 = min(p[0] for p in pts), min(p[1] for p in pts)
    x1, y1 = max(p[0] for p in pts), max(p[1] for p in pts)
    w, h = x1 - x0, y1 - y0
    if min(w, h) < 2 * L_ARM_M[0]:
        return None
    outline = max(tops, key=lambda tm: tm[0].area)[0]
    if outline.geom_type != "Polygon":
        # 3 Nov 2026 (real17: a top contour of two parts crashed the reading): its largest part is the outline
        parts = [g for g in getattr(outline, "geoms", []) if g.geom_type == "Polygon"]
        if not parts:
            return None
        outline = max(parts, key=lambda g: g.area)
    poly = Polygon([to_f(q) for q in outline.exterior.coords])
    if not poly.is_valid:
        poly = poly.buffer(0)
    b = poly.bounds
    if max(abs(b[0] - x0), abs(b[1] - y0), abs(b[2] - x1), abs(b[3] - y1)) > L_BOX_M:
        return None
    box = sbox(x0, y0, x1, y1)
    rest = sorted(getattr(box.difference(poly), "geoms", [box.difference(poly)]), key=lambda g: -g.area)
    if not rest or rest[0].is_empty or rest[0].area < L_NOTCH_SHARE * box.area:
        return None
    if sum(g.area for g in rest[1:]) > L_REST_SHARE * box.area:
        return None
    nx0, ny0, nx1, ny1 = rest[0].bounds
    left, right = nx0 - x0 <= L_BOX_M, x1 - nx1 <= L_BOX_M
    bottom, top = ny0 - y0 <= L_BOX_M, y1 - ny1 <= L_BOX_M
    if left == right or bottom == top:
        return None                                   # the open part is not one corner
    arm_x, arm_y = h - (ny1 - ny0), w - (nx1 - nx0)  # depth of the arm along x (full width), along y (full height)
    if not (L_ARM_M[0] <= arm_x <= L_ARM_M[1] and L_ARM_M[0] <= arm_y <= L_ARM_M[1]):
        return None
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if w >= h:                                        # main seat along x, the chaise is the arm along y
        front = (0.0, -1.0) if bottom else (0.0, 1.0)
        seat, chaise_w, chaise_d = arm_x, arm_y, h
        chaise_c = ((x1 - arm_y / 2.0) if left else (x0 + arm_y / 2.0), cy)
    else:
        front = (-1.0, 0.0) if left else (1.0, 0.0)
        seat, chaise_w, chaise_d = arm_y, arm_x, w
        chaise_c = (cx, (y0 + arm_x / 2.0) if top else (y1 - arm_x / 2.0))
    look = (-front[0], -front[1])                     # the viewer in front faces the piece
    right_hand = (look[1], -look[0])
    side = "right" if (chaise_c[0] - cx) * right_hand[0] + (chaise_c[1] - cy) * right_hand[1] > 0 else "left"
    fx, fy = from_f(front)
    front_deg = round(math.degrees(math.atan2(fy, fx)) % 360.0, 3)
    corners = [from_f(q) for q in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    fp = (from_f((cx, cy)), w, h, theta % 180.0, corners)
    note = (f"L outline {max(w, h):.2f} x {min(w, h):.2f} m: main seat {seat:.2f} m deep, chaise {chaise_w:.2f} x "
            f"{chaise_d:.2f} m on the {side} (seen from the front), open corner {nx1 - nx0:.2f} x {ny1 - ny0:.2f} m")
    return {"fp": fp, "front_deg": front_deg, "chaise_side": side, "chaise_depth": round(chaise_d, 4),
            "seat_depth": round(seat, 4), "chaise_width": round(chaise_w, 4), "note": note}


def l_details(lsh: dict) -> dict:
    """``FurnitureItem.details`` of an L-shaped piece: ``l_outline`` = the building fields of a corner sofa
    (``chaise_side``, ``chaise_depth``, ``seat_depth``, ``chaise_width``; docs/milestone10.md §1.6b row 15). Not
    ``shape`` itself: the schema allows ``shape: L`` only on a ``sofa_corner``, and a candidate's type is decided
    later (the pipeline writes ``shape: L`` and these fields when the piece is a ``sofa_corner``)."""
    return {"l_outline": {"chaise_side": lsh["chaise_side"], "chaise_depth": lsh["chaise_depth"],
                          "seat_depth": lsh["seat_depth"], "chaise_width": lsh["chaise_width"]}}


def _instance_key(part: Cluster) -> Optional[str]:
    """The named block instance (``block_instance``) that draws every segment of a part, or None."""
    keys = set()
    for s in part.segs:
        if not s.stroke.block:
            return None
        key, named = block_instance(s.stroke)
        if not named:
            return None
        keys.add(key)
    return keys.pop() if len(keys) == 1 else None


def named_instances(infos: list[dict], table: dict, theta: float, notes: list) -> list[dict]:
    """One named piece per named block instance (Milestone 10, real02): a detail part (< 0.20 m across) that the
    20 mm clustering split off (a WC's flush plate) joins the instance's largest part; of several furniture-sized
    parts (an armchair block with its footstool) and of an instance whose whole footprint does not fit its named type
    (a bed block drawn with its two nightstands, split geometrically) the largest part that fits takes the name and
    the others are asked like unnamed strokes (``no_name``). Notes for each."""
    groups: dict[str, list[dict]] = {}
    out: list[dict] = []
    for info in infos:
        key = _instance_key(info["part"]) if not info.get("l") else None
        if key is None:
            out.append(info)
        else:
            groups.setdefault(key, []).append(info)
    for key, items in groups.items():
        small = [it for it in items if min(it["size"]) < DETAIL_M]
        big = [it for it in items if it not in small]
        if small and big:
            # A detail of the instance (a WC's flush plate) joins its largest piece.
            host = max(big, key=lambda it: it["size"][0] * it["size"][1])
            part = Cluster(host["part"].segs + [s for it in small for s in it["part"].segs])
            fp = footprint([q for s in part.segs for q in s.pts], theta)
            note = f"{len(small) + 1} drawn parts of one block instance are one piece"
            notes.append(f"{key.split('|')[0]} at ({fp[0][0]:.2f}, {fp[0][1]:.2f}): {note}")
            items = [it for it in big if it is not host] + [
                {"part": part, "n": 1, "fp": fp, "size": (fp[1], fp[2]), "poly": Polygon(fp[4]), "note": note}]
        if len(items) > 1:
            out.extend(_pick_named(items, table, notes))
            continue
        for info in items:
            out.extend(_split_named(info, table, theta, notes))
    return out


def _pick_named(items: list[dict], table: dict, notes: list) -> list[dict]:
    """Several furniture-sized parts of one named instance (an armchair block with its footstool): the largest part
    that fits the named type takes the name, the others are asked; none fits -> each keeps the name (unverified)."""
    chain = _block_chain(items[0]["part"])
    names = list(reversed(chain.split("/"))) if chain else []
    named = [it for it in items if names and block_type(names, it["size"], table, extended=False) is not None and
             fits(table, block_type(names, it["size"], table, extended=False), it["size"])]
    if not named:
        return items
    keep = max(named, key=lambda it: it["size"][0] * it["size"][1])
    note = f"block {chain} holds {len(items)} drawn pieces: the {keep['size'][0]:.2f} x {keep['size'][1]:.2f} m " \
           f"piece takes the name, the others are asked"
    notes.append(note)
    keep["note"] = "; ".join(x for x in (keep.get("note"), note) if x)
    for it in items:
        if it is not keep:
            it["no_name"] = True
            it["note"] = f"drawn inside block {chain} next to its named piece; type asked"
    return items


def _split_named(info: dict, table: dict, theta: float, notes: list) -> list[dict]:
    chain = _block_chain(info["part"])
    if chain is None:
        return [info]
    names = list(reversed(chain.split("/")))
    ftype = block_type(names, info["size"], table, extended=False)
    if ftype is None or ftype in ("stair",) or fits(table, ftype, info["size"]):
        return [info]
    if ftype in TABLE_TYPES:
        # Milestone 11 (U10): a table block drawn with its chairs (real02's "masa": a 3.35 m table and 10 chairs read
        # as one 3.35 x 1.57 m table) -> the named table and one chair per chair part, each facing the table.
        split = split_table_chairs(info["part"], table, theta)
        if split is not None and split.get("seat"):
            return [info]           # 26 Oct 2026: a table-named block drawn like a seat keeps its name (not split)
        if split is not None and split.get("wardrobe"):
            # Fix round after P5: a table-named block that draws a hanging rail with hangers is a coat closet
            tfp = footprint(list(split["table_poly"].exterior.coords)[:-1], theta)
            note = f"block {chain}: {split['wardrobe']['note']}"
            notes.append(note)
            return [{"part": split["table"], "n": 1, "fp": tfp, "size": (tfp[1], tfp[2]), "poly": Polygon(tfp[4]),
                     "rule_type": "wardrobe", "front": None, "note": note}]
        if split is not None:
            tfp = footprint(list(split["table_poly"].exterior.coords)[:-1], theta)
            note = (f"block {chain} ({info['size'][0]:.2f} x {info['size'][1]:.2f} m) holds a table and "
                    f"{len(split['chairs'])} chairs: split (M11)")
            notes.append(note)
            out = [{"part": split["table"], "n": 1, "fp": tfp, "size": (tfp[1], tfp[2]), "poly": Polygon(tfp[4]),
                    "note": note}]
            for chair in split["chairs"]:
                cfp, front = chair_footprint(chair, split["table_poly"], theta)
                out.append({"part": chair, "n": 1, "fp": cfp, "size": (cfp[1], cfp[2]), "poly": Polygon(cfp[4]),
                            "rule_type": "chair", "front": front,
                            "note": f"chair of block {chain}, facing the table (M11 split)"})
            if split.get("rug"):
                # Fix round after P6a: the block's rug outline is a rug mark (``rug_mark_item``), not a piece.
                rug = Cluster(list(split["rug"]["segs"]))
                rfp = footprint([q for s in rug.segs for q in s.pts], theta)
                out.append({"part": rug, "n": 1, "fp": rfp, "size": (rfp[1], rfp[2]), "poly": Polygon(rfp[4]),
                            "rug_mark": split["rug"]})
            return out
    subs = [sub for sub, n in _split_geometric(info["part"], table) if n == 1]
    if len(subs) < 2:
        return [info]
    parts = []
    for sub in subs:
        fp = footprint([q for s in sub.segs for q in s.pts], theta)
        parts.append({"part": sub, "n": 1, "fp": fp, "size": (fp[1], fp[2]), "poly": Polygon(fp[4])})
    named = [pt for pt in parts if block_type(names, pt["size"], table, extended=False) is not None and
             fits(table, block_type(names, pt["size"], table, extended=False), pt["size"])]
    if not named:
        return [info]
    keep = max(named, key=lambda pt: pt["fp"][1] * pt["fp"][2])
    note = (f"block {chain} ({info['size'][0]:.2f} x {info['size'][1]:.2f} m) holds {len(parts)} drawn pieces: the "
            f"{keep['size'][0]:.2f} x {keep['size'][1]:.2f} m piece takes the name, the others are asked")
    notes.append(note)
    keep["note"] = note
    for pt in parts:
        if pt is not keep:
            pt["no_name"] = True
            pt["note"] = f"drawn inside block {chain} next to its named piece; type asked"
    return parts


# --------------------------------------------------------------------------
# Milestone 11: group splitting (docs/milestone11.md §1.2 U8, U10, step 4)
# --------------------------------------------------------------------------
#
# A drawn group read as one piece is split into its pieces when the drawing shows them: a dining table with the
# chairs around it (real02's 10-seat "masa" block and the open kitchen's MASA111), and a kitchen counter run drawn
# as closed outlines along the walls with the hob and sink blocks on it (real02's kitchens, one 4.6 x 2.9 m cluster).
# Only pieces that were never asked are split (named blocks, composites, oversize clusters): the AI candidates and
# their keys stay as they were, so the answers of earlier runs still apply. Parts of a split that no rule or block
# name types stay unknown and are not asked (the agent types them, docs/milestone11.md §5).

TABLE_TYPES = ("table_dining", "table_coffee")
CHAIR_MAX_M = 0.8              # a chair part is at most this large across ...
CHAIR_REACH_M = 0.4            # ... and stands within this of the table outline
CHAIR_DEPTH_M = 0.45           # a chair whose visible part is shallower is tucked under the table to this depth
KITCHEN_APPLIANCES = ("stove", "sink_kitchen", "fridge")
OUTLINE_CLOSE_M = 0.3          # an open counter outline whose ends are this close is closed
COUNTER_LEG_FILL = 0.85        # a leg fills >= 85 % of its box
COUNTER_COVER = 0.9            # the legs and islands cover >= 90 % of the outline
ISLAND_MIN_M2 = 0.25


RAIL_SHARE = 0.5               # fix round after P5: a hanging rail runs at least half the outline's length ...
RAIL_OFFSET_SHARE = 0.25       # ... within this share of its depth off the long centre line ...
HANGER_MIN = 4                 # ... crossed by at least this many hangers at distinct places along it ...
HANGER_ACROSS = (0.3, 0.9)     # ... each across this share of the depth (never wall to wall: no plank line) ...
HANGER_ALONG_M = 0.15          # ... and at most this long along the rail
HANGER_SEP_M = 0.03            # crossers this close along the rail are one hanger
HANGER_JOIN_M = 0.005          # fix round after P6a: the pieces of one hanger touch (hook loop and its two arms)
CLOSET_NOTE = "hanging rail with hangers: coat closet"


def hanging_rail(segs: list[Seg], tpoly, theta: float) -> Optional[dict]:
    """Fix round after P5 (module docstring): the hanging rail of a wardrobe or coat closet drawn inside the outline
    ``tpoly``, by geometry only (never by size): in the plan's aligned frame, a straight stroke along the outline's
    long axis (``SNAP_DEG``) at least ``RAIL_SHARE`` of its length, within ``RAIL_OFFSET_SHARE`` of its depth off the
    centre line, crossed by at least ``HANGER_MIN`` hangers (strokes or arcs that cross the rail, span
    ``HANGER_ACROSS`` of the depth and at most ``HANGER_ALONG_M`` along it; crossers within ``HANGER_SEP_M`` are one).
    Returns ``{"rail": stroke id, "hangers": n, "note"}`` or None.

    Fix round after P6a (22 Oct 2026; module docstring): a hanger is the group of inside pieces that touch
    (``clusters_of`` at ``HANGER_JOIN_M``), judged as a whole: real04 draws each hanger as a hook loop around the
    rail (0.07 m across) and two arms that end on the loop, short of the rail, so no single piece crossed it. The
    straight strokes along the long axis of at least ``RAIL_SHARE`` of its length (the rail, its twin line, the
    outline's long sides) and the straight strokes across more than ``HANGER_ACROSS[1]`` of the depth (the outline's
    ends, plank lines) are no hanger pieces and never join two hangers."""
    to_f, _ = _frame(theta)
    ring = [to_f(p) for p in tpoly.exterior.coords]
    x0, y0 = min(p[0] for p in ring), min(p[1] for p in ring)
    x1, y1 = max(p[0] for p in ring), max(p[1] for p in ring)
    along_x = (x1 - x0) >= (y1 - y0)
    length, depth = (x1 - x0, y1 - y0) if along_x else (y1 - y0, x1 - x0)
    mid = (y0 + y1) / 2.0 if along_x else (x0 + x1) / 2.0
    if depth <= 0 or length <= 0:
        return None
    tan = math.tan(math.radians(SNAP_DEG))

    def frame(s: Seg) -> list[tuple[float, float]]:
        """(along, across) points of a segment."""
        return [(q[0], q[1]) if along_x else (q[1], q[0]) for q in (to_f(p) for p in s.pts)]

    inner = tpoly.buffer(0.01)
    inside = [s for s in segs if not s.dot and inner.contains(s.geom)]

    def long_along(s: Seg) -> bool:
        """A straight stroke along the long axis over at least ``RAIL_SHARE`` of the length."""
        pts = frame(s)
        if s.curve or len(pts) != 2:
            return False
        (a0, c0), (a1, c1) = pts
        return abs(c1 - c0) <= abs(a1 - a0) * tan and abs(a1 - a0) >= RAIL_SHARE * length - 1e-9

    def wall_to_wall(s: Seg) -> bool:
        """A straight stroke across more than ``HANGER_ACROSS[1]`` of the depth (an outline end, a plank line)."""
        pts = frame(s)
        return not s.curve and len(pts) == 2 and abs(pts[1][1] - pts[0][1]) > HANGER_ACROSS[1] * depth + 1e-9

    rail = None
    for s in sorted(inside, key=lambda s: (-s.length, s.id)):
        if not long_along(s):
            continue
        (a0, c0), (a1, c1) = frame(s)
        if abs((c0 + c1) / 2.0 - mid) > RAIL_OFFSET_SHARE * depth + 1e-9:
            continue
        rail = (s, min(a0, a1), max(a0, a1), (c0 + c1) / 2.0)
        break
    if rail is None:
        return None
    rs, lo, hi, line = rail
    pieces = [s for s in inside if s is not rs and not long_along(s) and not wall_to_wall(s)]
    places: list[float] = []
    for group in clusters_of(pieces, HANGER_JOIN_M):
        pts = [p for s in group.segs for p in frame(s)]
        al = [p[0] for p in pts]
        ac = [p[1] for p in pts]
        if max(al) - min(al) > HANGER_ALONG_M + 1e-9:
            continue
        span = max(ac) - min(ac)
        if not (HANGER_ACROSS[0] * depth - 1e-9 <= span <= HANGER_ACROSS[1] * depth + 1e-9):
            continue
        centre = (min(al) + max(al)) / 2.0
        if not (min(ac) - 1e-9 <= line <= max(ac) + 1e-9) or not (lo - 1e-9 <= centre <= hi + 1e-9):
            continue
        if all(abs(centre - q) > HANGER_SEP_M for q in places):
            places.append(centre)
    if len(places) < HANGER_MIN:
        return None
    return {"rail": rs.stroke.id, "hangers": len(places),
            "note": f"{CLOSET_NOTE} ({rs.stroke.id}, {len(places)} hangers)"}


RUG_GAP_M = 0.05               # fix round after P6a: an outline stroke whose ends are this close is closed (real04: 15 mm)
RUG_MIN_M2 = 1.0               # a rug outline is at least this large (= infer.OUTLINE_MIN_M2) ...
RUG_FILL_MAX = 0.9             # ... fills less than this share of its minimum rectangle (a bed, a table, a sofa or a
                               # wardrobe outline is a rectangle; real04's rug 0.78, a round rug 0.79) ...
RUG_CLEAR_M = 0.03             # ... and everything else of the part stands at least this far inside it (a sofa's
                               # cushions and back touch its outline)
RUG_NOTE = "rug outline drawn around a table and its chairs: a rug mark, not a piece"


def _filled_ring(pts) -> Optional[Polygon]:
    """The largest filled face of the ring through ``pts`` (closed back to its start), or None."""
    ring = list(pts) + [pts[0]]
    if len(set(ring)) < 3:
        return None
    faces = [p for p in polygonize(unary_union(LineString(ring))) if p.area > 1e-6]
    if not faces:
        return None
    filled = unary_union([Polygon(f.exterior) for f in faces])
    return max(getattr(filled, "geoms", [filled]), key=lambda p: p.area)


def rug_outline(part: Cluster) -> Optional[dict]:
    """Fix round after P6a (module docstring): the rug outline drawn around the rest of ``part``, or None.

    The largest ring of the part (a closed contour, or one stroke whose ends lie within ``RUG_GAP_M``: real04's rug
    is an open curve with a 15 mm gap) when it covers at least ``RUG_MIN_M2``, fills less than ``RUG_FILL_MAX`` of
    its minimum rectangle (never a bed, table, sofa or wardrobe outline) and every other stroke of the part lies at
    least ``RUG_CLEAR_M`` inside it. Returns ``{"poly", "segs": the ring's segments, "fill"}``. Geometry only: what
    stands on the rug is ``split_table_chairs``'s business."""
    rings = [(poly, [part.segs[i] for i in members]) for poly, members in contours(part.segs)]
    by_stroke: dict[str, list[Seg]] = {}
    for s in part.segs:
        by_stroke.setdefault(s.stroke.id, []).append(s)
    for segs in by_stroke.values():
        st = segs[0].stroke
        if st.closed or len(st.pts) < 4 or math.dist(st.pts[0], st.pts[-1]) > RUG_GAP_M:
            continue                                    # a closed one is a contour already
        poly = _filled_ring(st.pts)
        if poly is not None:
            rings.append((poly, segs))
    if not rings:
        return None
    poly, segs = max(rings, key=lambda r: r[0].area)
    if poly.area < RUG_MIN_M2:
        return None
    rect = poly.minimum_rotated_rectangle
    fill = poly.area / rect.area if rect.area > 0 else 1.0
    if fill >= RUG_FILL_MAX:
        return None
    own = {id(s) for s in segs}
    rest = [s for s in part.segs if id(s) not in own]
    hold = poly.buffer(-RUG_CLEAR_M)
    if not rest or hold.is_empty or not all(hold.contains(s.geom) for s in rest):
        return None
    return {"poly": poly, "segs": segs, "fill": round(fill, 3)}


def split_table_chairs(part: Cluster, table: dict, theta: float, rug: bool = True) -> Optional[dict]:
    """``{"table": Cluster, "table_poly", "chairs": [Cluster]}`` when ``part`` is a table outline (its largest
    top-level closed contour fits a table type) with at least two chair-sized parts within ``CHAIR_REACH_M`` around
    it and nothing else; else None.

    Fix round after P5 (module docstring): a split whose outline holds a hanging rail with hangers (``hanging_rail``)
    is a wardrobe (a coat closet), never a table with chairs: ``{"wardrobe": rail, "table": Cluster(all of the
    part), "table_poly", "chairs": []}`` (``table_chair_items`` makes one wardrobe of it; the "chairs" stay its
    strokes).

    Fix round after P6a (module docstring): with ``rug`` (default) a rug outline drawn around the table and its chairs
    (``rug_outline``) is taken off first; when what it holds is a table with chairs, the split carries ``"rug"``
    (``rug_outline``'s dict) and ``"table_shape"`` (``round_shape`` of the table outline). Otherwise the part is split
    as before.

    26 Oct 2026 (user: "fix should be general"; module docstring): when the whole part is seat-sized (an armchair or
    a sofa, ``SEAT_WHOLE_TYPES``) and its "chairs" hug the outline (``seat_part``: an arm or a back), it is one seat:
    ``{"seat": one_seat's dict, "table": Cluster(all of the part), "table_poly", "chairs": []}`` when every part is
    an arm or a back, else None (some parts hug the outline: no table with chairs). A part that is not seat-sized is
    split as before."""
    if rug:
        mark = rug_outline(part)
        if mark is not None:
            own = {id(s) for s in mark["segs"]}
            split = split_table_chairs(Cluster([s for s in part.segs if id(s) not in own]), table, theta, rug=False)
            if split is not None and not split.get("wardrobe") and not split.get("seat"):
                return dict(split, rug=mark, table_shape=poly_round_shape(split["table_poly"]))
    tops = top_contours(part)
    if not tops:
        return None
    tpoly, tidx = max(tops, key=lambda tm: tm[0].area)
    sides = _rect_sides(tpoly)
    if not any(fits(table, t, sides) for t in TABLE_TYPES):
        return None
    split = _table_chairs(part, tpoly, tidx, theta)
    if split is None:
        return None
    rail = hanging_rail(part.segs, tpoly, theta)
    if rail is not None:
        return {"wardrobe": rail, "table": Cluster(list(part.segs)), "table_poly": tpoly, "chairs": []}
    seat_type = whole_seat_type(part, table, theta)
    if seat_type is not None:
        # 26 Oct 2026 (module docstring): an armchair drawn as its seat cushion with the arms and the back is no
        # table with chairs (real06: four 0.77 x 0.62 m "tables" with two "chairs" each around a round table).
        loose = _loose_strokes(part, tpoly, tidx, split["chairs"])
        why = [seat_part(chair, tpoly, theta, loose) for chair in split["chairs"]]
        if all(why):
            return {"seat": one_seat(part, tpoly, split["chairs"], why, seat_type, table, theta),
                    "table": Cluster(list(part.segs)), "table_poly": tpoly, "chairs": []}
        if any(why):
            return None
    return split


def _table_chairs(part: Cluster, tpoly, tidx, theta: float) -> Optional[dict]:
    """``split_table_chairs`` once the table outline ``tpoly`` (its contour members ``tidx``) is found."""
    own = set(tidx)
    inner = tpoly.buffer(-0.02)
    inside, rest = [], []
    for k, s in enumerate(part.segs):
        mid = s.geom if s.dot else s.geom.centroid
        (inside if k in own or inner.contains(mid) else rest).append(s)
    subs = [sub for sub in clusters_of(rest, CLUSTER_M) if max(sub.size(theta)) >= DETAIL_M]
    if len(subs) < 2:
        return None
    for sub in subs:
        w, h = sub.size(theta)
        if max(w, h) > CHAIR_MAX_M or sub.geom.distance(tpoly) > CHAIR_REACH_M:
            return None
    small = [s for s in rest if not any(s in sub.segs for sub in subs)]
    return {"table": Cluster(inside + small), "table_poly": tpoly, "chairs": subs}


def chair_footprint(chair: Cluster, tpoly, theta: float) -> tuple[tuple, float]:
    """(footprint as ``footprint`` returns it, front_deg) of a chair beside a table: its visible box in the plan's
    aligned frame, grown towards the table to ``CHAIR_DEPTH_M`` when shallower (the seat under the table edge),
    facing the table.

    Fix round after P6a (22 Oct 2026): a chair whose centre lies within the table's box on both axes (diagonal at a
    round table: real04's play-room sets) stands on the side its offset from the table's centre points to. Before,
    it always faced 180 deg and grew west, so the chairs of mirrored twin blocks were no mirror images (3-5 cm off)
    and the twin rooms no longer paired."""
    to_f, from_f = _frame(theta)
    x0, y0, x1, y1 = chair.bounds(theta)
    tb = [to_f(p) for p in tpoly.exterior.coords]
    tx0, ty0 = min(p[0] for p in tb), min(p[1] for p in tb)
    tx1, ty1 = max(p[0] for p in tb), max(p[1] for p in tb)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    # The side of the table the chair stands on: the axis on which it lies outside the table's extent.
    out_x = max(tx0 - cx, cx - tx1, 0.0)
    out_y = max(ty0 - cy, cy - ty1, 0.0)
    if out_x == 0.0 and out_y == 0.0:
        tcx, tcy = (tx0 + tx1) / 2.0, (ty0 + ty1) / 2.0
        on_x, west, south = abs(cx - tcx) + 1e-6 >= abs(cy - tcy), cx < tcx, cy < tcy    # a tie: x, for both twins
    else:
        on_x, west, south = out_x >= out_y, cx < tx0, cy < ty0
    if on_x:
        d = (1.0, 0.0) if west else (-1.0, 0.0)
        depth = x1 - x0
        if depth < CHAIR_DEPTH_M:
            if d[0] > 0:
                x1 = x0 + CHAIR_DEPTH_M
            else:
                x0 = x1 - CHAIR_DEPTH_M
    else:
        d = (0.0, 1.0) if south else (0.0, -1.0)
        depth = y1 - y0
        if depth < CHAIR_DEPTH_M:
            if d[1] > 0:
                y1 = y0 + CHAIR_DEPTH_M
            else:
                y0 = y1 - CHAIR_DEPTH_M
    corners = [from_f(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    fd = from_f(d)
    front = _snap_deg(math.degrees(math.atan2(fd[1], fd[0])), theta)
    return footprint(corners, theta), front


# --------------------------------------------------------------------------
# 26 Oct 2026: one seat drawn as its cushion with the arms and the back (module docstring)
# --------------------------------------------------------------------------

SEAT_GAP_M = 0.03              # a part this close to the seat outline touches it ...
SEAT_HUG_M = 0.15              # ... and runs along it when at least this much of its strokes lies that close ...
SEAT_SIDE_SHARE = 0.6          # ... along at least this share of one side (a chair tucked at a table: a stretch of it)
SEAT_PART_DEPTH_M = 0.25       # an arm or a back reaches less than this from the cushion (a chair is deeper) ...
SEAT_CUT_SHARE = 0.5           # ... or its box, grown to a chair's depth (``chair_footprint``), lies this much inside it
SEAT_WHOLE_TYPES = ("armchair", "sofa")   # the whole part is one of these by its size, else it is no seat
SEAT_BACK_RATIO = 1.25         # with two free sides at a corner, the back runs this much longer than the arm
SEAT_NOTE = "one seat drawn as its seat cushion with its arms and back (not a table with chairs)"


def _loose_strokes(part: Cluster, tpoly, tidx, chairs: list[Cluster]) -> list:
    """Pod 5fr7dp2g1co4sx (26 Oct 2026): the strokes of ``part`` outside the outline ``tpoly`` (not its contour members
    ``tidx``, not inside it) that no "chair" holds: a piece of an arm pad the clustering left beside its chair part."""
    own = set(tidx)
    held = {id(s) for ch in chairs for s in ch.segs}
    inner = tpoly.buffer(-0.02)
    return [s for k, s in enumerate(part.segs)
            if k not in own and id(s) not in held and not inner.contains(s.geom if s.dot else s.geom.centroid)]


def seat_part(chair: Cluster, tpoly, theta: float, loose: list = ()) -> Optional[str]:
    """26 Oct 2026 (module docstring): why the "chair" part ``chair`` of a table + chairs split is an arm or the back
    of one seat whose cushion is ``tpoly``, else None. It hugs the outline (at least ``SEAT_HUG_M`` of its strokes
    within ``SEAT_GAP_M`` of it: a dining chair drawn open towards its table touches it at two line ends only) along
    at least ``SEAT_SIDE_SHARE`` of one side (a chair tucked at a table covers a stretch of its side) and either
    reaches less than ``SEAT_PART_DEPTH_M`` from it or, grown to a chair's depth, would lie at least
    ``SEAT_CUT_SHARE`` inside it (it would cut the "table").

    Or (pod 5fr7dp2g1co4sx, 26 Oct 2026: a hand-drawn armchair's wavy pads keep 2-5 cm off the cushion, so their
    strokes hug it on 10 % of a side only) it is a strip against one side of the cushion's minimum rectangle
    (``seat_strip``): touching it, thinner than ``SEAT_PART_DEPTH_M``, over ``SEAT_SIDE_SHARE`` of the side, the
    ``loose`` strokes of the piece in the same strip counted with it (a pad the clustering cut in two)."""
    strip = seat_strip(chair.segs, tpoly, loose)
    if strip is not None:
        return (f"a {strip['depth']:.2f} m strip against the outline along {strip['cover']:.0%} of its "
                f"{strip['side']:.2f} m side: an arm or a back")
    ring = tpoly.exterior.buffer(SEAT_GAP_M)
    hug = sum(s.geom.intersection(ring).length for s in chair.segs if not s.dot)
    if hug < SEAT_HUG_M - 1e-9 or max(_side_cover(chair.segs, tpoly)) < SEAT_SIDE_SHARE - 1e-9:
        return None             # a chair tucked at a table covers a stretch of its side, an arm or back most of it
    reach = max((tpoly.distance(Point(p)) for s in chair.segs for p in s.pts), default=0.0)
    if reach < SEAT_PART_DEPTH_M - 1e-9:
        return (f"runs {hug:.2f} m along the outline and reaches {reach:.2f} m from it (under "
                f"{SEAT_PART_DEPTH_M:.2f} m): an arm or a back")
    fp, _front = chair_footprint(chair, tpoly, theta)
    box = Polygon(fp[4])
    cut = box.intersection(tpoly).area / box.area if box.area > 0 else 0.0
    if cut >= SEAT_CUT_SHARE - 1e-9:
        return (f"runs {hug:.2f} m along the outline and, as a chair, would stand {cut:.0%} inside it: an arm or a "
                f"back")
    return None


def seat_strip(segs: list, tpoly, loose: list = ()) -> Optional[dict]:
    """Pod 5fr7dp2g1co4sx (26 Oct 2026; ``seat_part``): the side of the outline's minimum rectangle the strokes ``segs``
    lie against as a strip, or None: in that side's frame they reach the side (their nearest point within
    ``SEAT_GAP_M`` of it, inside or out), stay outside the cushion beyond that gap, are thinner than
    ``SEAT_PART_DEPTH_M`` and, with the ``loose`` strokes that lie wholly in the same strip, run along at least
    ``SEAT_SIDE_SHARE`` of it. ``{"cover", "depth", "side"}``."""
    rect = tpoly.minimum_rotated_rectangle
    pts = [p for s in segs for p in s.pts]
    if rect.geom_type != "Polygon" or not pts:
        return None
    extra = [[p for p in s.pts] for s in loose if s.pts]
    c = list(rect.exterior.coords)[:4]
    cx, cy = sum(p[0] for p in c) / 4.0, sum(p[1] for p in c) / 4.0
    best = None
    for k in range(4):
        a, b = c[k], c[(k + 1) % 4]
        side = math.dist(a, b)
        if side <= 1e-9:
            continue
        ux, uy = (b[0] - a[0]) / side, (b[1] - a[1]) / side
        nx, ny = uy, -ux
        if (cx - a[0]) * nx + (cy - a[1]) * ny > 0:
            nx, ny = -nx, -ny                          # the outward normal of the side
        ts = [(p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in pts]
        ds = [(p[0] - a[0]) * nx + (p[1] - a[1]) * ny for p in pts]
        near, far = min(ds), max(ds)
        if abs(near) > SEAT_GAP_M + 1e-9 or far - max(near, 0.0) >= SEAT_PART_DEPTH_M - 1e-9:
            continue
        spans = [(min(ts), max(ts))]
        for sp in extra:
            es = [(p[0] - a[0]) * nx + (p[1] - a[1]) * ny for p in sp]
            if min(es) >= -SEAT_GAP_M - 1e-9 and max(es) <= far + SEAT_GAP_M + 1e-9:
                et = [(p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in sp]
                spans.append((min(et), max(et)))
        cover = _span_cover(spans, side) / side
        if cover >= SEAT_SIDE_SHARE - 1e-9 and (best is None or cover > best["cover"]):
            best = {"cover": round(cover, 4), "depth": round(far - max(near, 0.0), 4), "side": round(side, 4)}
    return best


def _span_cover(spans: list[tuple[float, float]], length: float) -> float:
    """The length of ``[0, length]`` the union of the intervals ``spans`` covers."""
    out, end = 0.0, 0.0
    for lo, hi in sorted((max(a, 0.0), min(b, length)) for a, b in spans):
        if hi <= end:
            continue
        out += hi - max(lo, end)
        end = hi
    return out


def _side_cover(segs: list, tpoly) -> list[float]:
    """26 Oct 2026: per side of the outline's minimum rectangle, the share of its length the strokes ``segs`` run along
    within ``SEAT_GAP_M`` (a flat-ended strip along the side)."""
    rect = tpoly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return [0.0]
    c = list(rect.exterior.coords)[:4]
    out = []
    for k in range(4):
        side = LineString([c[k], c[(k + 1) % 4]])
        if side.length <= 1e-9:
            out.append(0.0)
            continue
        zone = side.buffer(SEAT_GAP_M, cap_style=2)
        out.append(sum(s.geom.intersection(zone).length for s in segs if not s.dot) / side.length)
    return out


def whole_seat_type(part: Cluster, table: dict, theta: float) -> Optional[str]:
    """26 Oct 2026: the first ``SEAT_WHOLE_TYPES`` type whose size range fits the whole part's footprint, else None."""
    fp = footprint([p for s in part.segs for p in s.pts], theta)
    return next((t for t in SEAT_WHOLE_TYPES if fits(table, t, (fp[1], fp[2]))), None)


def seat_front(tpoly, parts: list[Cluster]) -> Optional[float]:
    """26 Oct 2026: the front of a seat drawn as its cushion ``tpoly`` with its arms and back (``parts``), in degrees,
    or None. The cushion's sides (its minimum rectangle) along which a part runs are held (the back and the arms);
    the front is the one free side, or, with two free sides, the one opposite the side held the longest (the back)."""
    rect = tpoly.minimum_rotated_rectangle
    if rect.geom_type != "Polygon":
        return None
    c = list(rect.exterior.coords)[:4]
    centre = (sum(p[0] for p in c) / 4.0, sum(p[1] for p in c) / 4.0)
    held = []
    for k in range(4):
        side = LineString([c[k], c[(k + 1) % 4]])
        zone = side.buffer(SEAT_GAP_M, cap_style=2)
        held.append(sum(s.geom.intersection(zone).length for p in parts for s in p.segs if not s.dot))
    need = [min(SEAT_HUG_M, 0.3 * math.dist(c[k], c[(k + 1) % 4])) for k in range(4)]
    free = [k for k in range(4) if held[k] < need[k] - 1e-9]
    if len(free) == 2 and (free[1] - free[0]) % 2 == 1:
        # two free sides at a corner: the front is opposite the side held clearly the longest (the back runs the
        # width; ``SEAT_BACK_RATIO``), else none (the reading turns the seat to its coffee table, ``reading._front_of``)
        opp = {k: held[(k + 2) % 4] for k in free}
        best = sorted(free, key=lambda k: -opp[k])
        free = [best[0]] if opp[best[0]] >= SEAT_BACK_RATIO * opp[best[1]] - 1e-9 else free
    if len(free) != 1:
        return None
    a, b = c[free[0]], c[(free[0] + 1) % 4]
    mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    return round(math.degrees(math.atan2(mid[1] - centre[1], mid[0] - centre[0])) % 360.0, 3)


def one_seat(part: Cluster, tpoly, parts: list[Cluster], why: list, seat_type: str, table: dict,
             theta: float) -> dict:
    """26 Oct 2026: ``split_table_chairs``'s seat: ``{"type", "fp", "front", "note", "record"}`` for the whole part
    (its footprint, the type ``whole_seat_type`` found, the front ``seat_front`` gives or None)."""
    fp = footprint([p for s in part.segs for p in s.pts], theta)
    front = seat_front(tpoly, parts)
    tw, td = sorted(_rect_sides(tpoly), reverse=True)
    note = (f"{SEAT_NOTE}: the {tw:.2f} x {td:.2f} m outline is its cushion and the {len(parts)} parts around it "
            f"{'; '.join(sorted(set(str(w) for w in why)))}; a {fp[1]:.2f} x {fp[2]:.2f} m {seat_type} (26 Oct 2026)")
    record = {"cushion": [round(tw, 4), round(td, 4)], "parts": len(parts), "front": front,
              "reasons": [str(w) for w in why]}
    return {"type": seat_type, "fp": fp, "front": front, "note": note, "record": record}


def _rule_item(segs: list, fp, ftype: str, front: Optional[float], ctx: _Ctx, raster: bool, table: dict,
               note: str, details: Optional[dict] = None) -> FurnitureItem:
    """A piece typed by a Milestone 11 split rule (``type_method: rule``); ``verified`` when its footprint fits the
    type's size range."""
    size, rotation = size_rotation(fp[1], fp[2], fp[3], front)
    box = ctx.box(fp[4])
    ids = sorted({s.stroke.id for s in segs}, key=_id_key)
    ok = fits(table, ftype, (fp[1], fp[2]))
    full = note if ok else f"{note}; {fp[1]:.2f} x {fp[2]:.2f} m does not fit the {ftype} size range"
    ev = ctx.evidence(ids, confidence=0.85, raster=raster, box=box, note=full)
    return FurnitureItem(type=ftype, type_raw=None, center=_r(fp[0]), size=size, rotation_deg=rotation,
                         front_deg=round(front, 3) if front is not None else None, box=box, entity=ids[0], evidence=ev,
                         status="verified" if ok else "unverified", type_method="rule",
                         details=dict(details or {}, split_rule=note))


def table_chair_items(split: dict, ctx: _Ctx, raster: bool, table: dict, named: Optional[FurnitureItem] = None
                      ) -> list[FurnitureItem]:
    """The table (``named``: the block-named table, else a rule table) and one chair per part, facing the table.
    Fix round after P5: a coat closet split (``split["wardrobe"]``) is one ``wardrobe`` rule item, the outline's
    footprint, all the part's strokes as its evidence; the wall rules give its front at the reading.
    26 Oct 2026: a seat split (``split["seat"]``: a cushion with its arms and back) is one seat rule item (an armchair
    or a sofa by the whole footprint, the front of its free side or none), all the part's strokes as its evidence."""
    tpoly = split["table_poly"]
    if split.get("seat"):
        seat = split["seat"]
        return [_rule_item(split["table"].segs, seat["fp"], seat["type"], seat["front"], ctx, raster, table,
                           seat["note"], details={"seat_split": dict(seat["record"])})]
    if split.get("wardrobe"):
        fp = footprint(list(tpoly.exterior.coords)[:-1], ctx.theta)
        return [_rule_item(split["table"].segs, fp, "wardrobe", None, ctx, raster, table, split["wardrobe"]["note"],
                           details={"hanging_rail": dict(split["wardrobe"])})]
    out = []
    note = f"table + {len(split['chairs'])} chairs drawn as one group: split (M11)"
    if split.get("rug"):
        note = (f"table + {len(split['chairs'])} chairs drawn on a rug outline as one group: split, the outline a rug "
                f"mark (fix round after P6a)")
    if named is None:
        fp = footprint(list(tpoly.exterior.coords)[:-1], ctx.theta)
        ttype = next((t for t in TABLE_TYPES if fits(table, t, (fp[1], fp[2]))), "table_dining")
        out.append(_rule_item(split["table"].segs, fp, ttype, None, ctx, raster, table, note,
                              details=split.get("table_shape") or None))
    else:
        out.append(named)
    for chair in split["chairs"]:
        fp, front = chair_footprint(chair, tpoly, ctx.theta)
        out.append(_rule_item(chair.segs, fp, "chair", front, ctx, raster, table,
                              "chair of the drawn table + chairs group, facing the table (M11 split)"))
    if split.get("rug"):
        out.append(rug_mark_item(split["rug"], ctx, raster))
    return out


def rug_mark_item(mark: dict, ctx: _Ctx, raster: bool) -> FurnitureItem:
    """Fix round after P6a: the rug outline of a split (``rug_outline``) as a drawn mark, not a piece: an ``unknown``
    item with ``details["not_furniture"] = {"as": "rug", ...}`` (``reading.move_symbols`` keeps it not built,
    ``inferred_as: "rug"``; the decor stage lays the rugs), its strokes as the vector evidence."""
    cl = Cluster(list(mark["segs"]))
    fp = footprint([p for s in cl.segs for p in s.pts], ctx.theta)
    reason = (f"{RUG_NOTE}: {fp[1]:.2f} x {fp[2]:.2f} m, {mark['fill']:.0%} of its box, the table and chairs inside "
              f"it (fix round after P6a)")
    return _unknown(cl, fp, ctx, raster, reason, {"not_furniture": {"as": "rug", "reason": reason, "by": "outline"},
                                                  "rug_outline": {"fill": mark["fill"],
                                                                  "area_m2": round(mark["poly"].area, 3)}})


def _appliance_type(s: Seg, extended: bool = False) -> Optional[str]:
    # The M11 kitchen split keeps its M7-M11 words (Milestone 12: the parts of earlier rounds stay as they were).
    for name in reversed((s.stroke.block or "").split("/")):
        t = keyword_type(name, extended) if name else None
        if t in KITCHEN_APPLIANCES:
            return t
    return None


def _outline_polygons(segs: list[Seg], to_f) -> list[tuple[Polygon, list[Seg]]]:
    """Closed (or nearly closed) loose polylines of a cluster as polygons in the aligned frame, with their segments."""
    by_stroke: dict[str, list[Seg]] = {}
    for s in segs:
        if s.stroke.block or s.curve or s.dot or s.stroke.kind != "polyline":
            continue
        by_stroke.setdefault(s.stroke.id, []).append(s)
    out = []
    for sid, ss in sorted(by_stroke.items()):
        pts = [to_f(p) for p in ss[0].stroke.pts]
        if len(pts) < 4:
            continue
        if not ss[0].stroke.closed and math.dist(pts[0], pts[-1]) > OUTLINE_CLOSE_M:
            continue
        poly = Polygon(pts).buffer(0)
        if poly.is_empty or poly.geom_type != "Polygon" or poly.area < 0.3:
            continue
        out.append((poly, ss))
    return out


def counter_legs(poly: Polygon, faces: list[dict], cover: float = COUNTER_COVER, short_corner: bool = False
                 ) -> Optional[tuple[list[dict], list[tuple]]]:
    """A counter outline (aligned frame) as legs along wall faces and free blocks (a peninsula or island):
    ``([{"rect": (x0, y0, x1, y1), "front_f", "depth", "length"}], [(x0, y0, x1, y1)])``, or None when it is no
    counter run (no leg, or the legs and blocks cover < ``cover`` of it). A leg is the outline within 0.75 m of a wall
    face it lies on, 0.45-0.75 m deep and filling its box; a corner goes to the longer leg. Milestone 12 re-read
    (``short_corner``): where the longer leg stops short of the corner, the other leg keeps its full-depth part."""
    from shapely.geometry import box as sbox

    legs = []
    coords = list(poly.exterior.coords)
    for f in faces:
        lo, hi = f["lo"], f["hi"]
        k = 0 if f["axis"] == "v" else 1
        # The leg's depth is the distance from the face to an outline corner (0.45-0.75 m): the strip stops at the
        # leg's front edge, so a perpendicular leg running away from the wall is not taken in.
        depths = sorted({round((p[k] - f["pos"]) * f["normal"], 4) for p in coords
                         if COUNTER_DEPTH_M[0] <= (p[k] - f["pos"]) * f["normal"] <= COUNTER_DEPTH_M[1] + 0.02})
        for reach in depths:
            a, b = sorted((f["pos"], f["pos"] + f["normal"] * reach))
            strip = sbox(a, lo, b, hi) if f["axis"] == "v" else sbox(lo, a, hi, b)
            part = poly.intersection(strip)
            if part.is_empty or part.area < 0.1:
                continue
            x0, y0, x1, y1 = part.bounds
            on_face = (abs((x0 if f["normal"] > 0 else x1) - f["pos"]) if f["axis"] == "v"
                       else abs((y0 if f["normal"] > 0 else y1) - f["pos"]))
            depth = (x1 - x0) if f["axis"] == "v" else (y1 - y0)
            length = (y1 - y0) if f["axis"] == "v" else (x1 - x0)
            if on_face > COUNTER_END_M or depth < COUNTER_DEPTH_M[0] or length < 0.3:
                continue
            if part.area < COUNTER_LEG_FILL * (x1 - x0) * (y1 - y0):
                continue
            front = (f["normal"], 0.0) if f["axis"] == "v" else (0.0, f["normal"])
            legs.append({"rect": (x0, y0, x1, y1), "front_f": front, "depth": depth, "length": length})
            break
    if not legs:
        return None
    legs.sort(key=lambda lg: (-lg["length"], lg["rect"]))
    kept: list[dict] = []
    for lg in legs:
        r = sbox(*lg["rect"])
        for k in kept:
            r = r.difference(sbox(*k["rect"]))
        r = r.buffer(-0.005, join_style="mitre").buffer(0.005, join_style="mitre")  # no slivers (mm offsets)
        if r.is_empty:
            continue
        r = max(getattr(r, "geoms", [r]), key=lambda g: g.area)
        x0, y0, x1, y1 = r.bounds
        if r.area < 0.9 * (x1 - x0) * (y1 - y0):
            # Milestone 12 (real03): a longer leg that stops short of the corner leaves an L; the leg is its part of
            # full depth (``_full_depth``), the corner piece goes with it only where the leg reaches.
            full = _full_depth(r, bool(lg["front_f"][0])) if short_corner else None
            if full is None:
                continue
            x0, y0, x1, y1 = full
        length = (y1 - y0) if lg["front_f"][0] else (x1 - x0)
        if length < 0.3:
            continue
        kept.append(dict(lg, rect=(x0, y0, x1, y1), length=length))
    if not kept:
        return None
    rest = poly.difference(unary_union([sbox(*k["rect"]) for k in kept]))
    rest = rest.buffer(-0.005, join_style="mitre").buffer(0.005, join_style="mitre")   # no slivers along the legs
    blocks = []
    for g in getattr(rest, "geoms", [rest]):
        if g.is_empty or g.area < ISLAND_MIN_M2:
            continue
        x0, y0, x1, y1 = g.bounds
        if g.area >= 0.85 * (x1 - x0) * (y1 - y0) and min(x1 - x0, y1 - y0) >= COUNTER_DEPTH_M[0]:
            blocks.append((x0, y0, x1, y1))
    covered = sum(sbox(*k["rect"]).intersection(poly).area for k in kept) + sum(
        sbox(*b).intersection(poly).area for b in blocks)
    if covered < cover * poly.area:
        return None
    return kept, blocks


def _full_depth(r, along_y: bool) -> Optional[tuple[float, float, float, float]]:
    """The longest box of ``r``'s full depth (across the leg) along the leg's axis (y for a leg on a vertical wall
    face), between two of ``r``'s vertex coordinates; None when there is none."""
    x0, y0, x1, y1 = r.bounds
    cuts = sorted({round(p[1] if along_y else p[0], 6) for p in r.exterior.coords})
    inside = r.buffer(0.002, join_style="mitre")
    best = None
    for i, a in enumerate(cuts):
        for b in cuts[i + 1:]:
            box = (x0, a, x1, b) if along_y else (a, y0, b, y1)
            if (best is None or b - a > best[0]) and inside.contains(sbox(*box)):
                best = (b - a, box)
    return best[1] if best else None


def kitchen_split(cl: Cluster, walls: list, openings: list, theta: float) -> Optional[dict]:
    """``{"legs": [counter_rule-shaped leg dicts], "blocks": [(rect_f, segs)], "rest": [Seg]}``: a cluster whose loose
    closed outlines are counter runs along the walls (``counter_legs``; one leg is enough when the cluster holds a
    stove, sink or fridge block, else an L or U along two walls); ``rest`` = every other segment (the appliance
    blocks, stools, chairs). None otherwise."""
    appliance = any(_appliance_type(s) for s in cl.segs)
    to_f, _from_f = _frame(theta)
    faces = _wall_faces(walls, openings, to_f)
    legs, blocks, used = [], [], set()
    for poly, ss in _outline_polygons(cl.segs, to_f):
        found = counter_legs(poly, faces)
        if found is None or (not appliance and len(found[0]) < 2):
            # Without a hob, sink or fridge block only an L or U run along two walls is a counter (one 0.6 m deep
            # rectangle along one wall may be a wardrobe or a shelf).
            continue
        for lg in found[0]:
            legs.append({"rect_f": lg["rect"], "front_f": lg["front_f"], "segs": ss, "leg": ss[0],
                         "length": lg["length"], "depth": lg["depth"]})
        blocks += [(b, ss) for b in found[1]]
        used.update(id(s) for s in ss)
    if not legs:
        return None
    return {"legs": legs, "blocks": blocks, "rest": [s for s in cl.segs if id(s) not in used]}


def split_by_instance(segs: list[Seg]) -> list[Cluster]:
    """One part per DXF block instance (``block_instance``) and the loose strokes clustered at 20 mm."""
    groups: dict[str, list[Seg]] = {}
    loose = []
    for s in segs:
        if s.stroke.block:
            groups.setdefault(block_instance(s.stroke)[0], []).append(s)
        else:
            loose.append(s)
    parts = [Cluster(v) for _k, v in sorted(groups.items())]
    return parts + clusters_of(loose, CLUSTER_M)


def no_counter_outlines(split: dict, table: dict) -> dict:
    """``{id(segment list): (hatch entity ids, (short, long) side of its free block)}``: the outlines of a kitchen split
    drawn as a hatch whose free block is deeper than any kitchen counter or island of the size table (its short side
    over both types' deepest, +15 %; a long island keeps its outline). Review of f706c8a1: an outline drawn in lines
    (a real U or L run with a deep peninsula) keeps its pieces, its block listed for review (pure apart from the
    table)."""
    deepest = max(float(max((table.get(t) or ((0.0, 0.0), (0.0, 0.0)))[1])) for t in ("kitchen_counter",
                                                                                   "kitchen_island"))
    bad: dict = {}
    for (x0, y0, x1, y1), ss in split.get("blocks") or []:
        if deepest <= 0 or min(x1 - x0, y1 - y0) <= deepest * (1 + SIZE_TOLERANCE):
            continue
        ents = sorted({str(sg.stroke.id).split("#")[0] for sg in ss})
        if ents and all(e.startswith("HATCH") for e in ents):
            bad[id(ss)] = (ents, (round(min(x1 - x0, y1 - y0), 2), round(max(x1 - x0, y1 - y0), 2)))
    return bad


def kitchen_items(split: dict, walls: list, ctx: _Ctx, raster: bool, table: dict, wall_polys: list,
                  notes: list) -> list[FurnitureItem]:
    """The counter legs (``_counter_item``), the free blocks (a peninsula or island: ``kitchen_island``) and the rest
    by block instance: a named block (hob, sink) by its name, every other part unknown and not asked."""
    # 24 Nov 2026 (real17 L1/L2 'mutfak 2': the kitchen's floor hatch around the drawn counter was split into three
    # "counter legs" along the walls and a 3.71 x 2.12 m free block, a marble slab over most of the room): a closed
    # outline whose free part fits neither a counter nor an island is no counter run (a floor hatch, a tiled area, a
    # rug): none of its legs and blocks is built (``no_counter_outlines``)
    bad = no_counter_outlines(split, table)
    for ents, (short, long_) in bad.values():
        legs = sum(1 for lg in split["legs"] if id(lg["segs"]) in bad)
        notes.append(f"kitchen hatch {', '.join(ents)}: its free part {long_:.2f} x {short:.2f} m is deeper than any "
                     f"counter or island: a floor hatch, no counter run ({legs} leg(s) and its block not built)")
    if bad:
        split = dict(split, legs=[lg for lg in split["legs"] if id(lg["segs"]) not in bad],
                     blocks=[(b, ss) for b, ss in split["blocks"] if id(ss) not in bad])
    out = [_counter_item(leg, walls, ctx, raster) for leg in split["legs"]]
    for item in out:
        item.evidence["note"] = "kitchen counter run drawn as a closed outline along the walls (M11 split)"
    _to_f, from_f = _frame(ctx.theta)
    for (x0, y0, x1, y1), ss in split["blocks"]:
        corners = [from_f(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        fp = footprint(corners, ctx.theta)
        ftype = "kitchen_island" if fits(table, "kitchen_island", (fp[1], fp[2])) else "kitchen_counter"
        out.append(_rule_item(ss, fp, ftype, None, ctx, raster, table,
                              "free block of a kitchen counter outline (peninsula or island, M11 split)"))
    runs = []
    for leg in split["legs"]:
        x0, y0, x1, y1 = leg["rect_f"]
        fdir = from_f(leg["front_f"])
        runs.append((Polygon([from_f(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]),
                     round(math.degrees(math.atan2(fdir[1], fdir[0])) % 360.0, 3)))
    for sub in split_by_instance(split["rest"]):
        w, h = sub.size(ctx.theta)
        if max(w, h) < DETAIL_M or short_side(sub.segs) < LINE_DETAIL_M:
            continue
        fp = footprint([p for s in sub.segs for p in s.pts], ctx.theta)
        poly = Polygon(fp[4])
        run = next(((rp, fr) for rp, fr in runs if rp.contains(Point(fp[0]))), None)
        item = _block_item(sub, fp, ctx, raster, table, None, wall_polys, [])
        if item is not None and item.front_deg is None and run is not None and item.type in KITCHEN_APPLIANCES:
            # A hob or sink set into a counter leg faces the way the leg faces.
            item = _rule_item(sub.segs, fp, item.type, run[1], ctx, raster, table,
                              f"{item.type} block {item.type_raw} on a counter leg: the leg's front (M11 split)")
            item.type_method, item.type_raw = "block_name", _block_chain(sub)
        if item is None:
            inside = run is not None and poly.area > 0 and poly.intersection(run[0]).area >= 0.8 * poly.area
            if inside:
                item = _unknown(sub, fp, ctx, raster, "detail inside a kitchen counter leg (an appliance front or "
                                "drawers, M11 split): not built", {"split": "kitchen", "build": False})
            else:
                item = _unknown(sub, fp, ctx, raster, "part of a kitchen counter cluster (M11 split): not asked, the "
                                "agent types it", {"split": "kitchen"})
        out.append(item)
    notes.append(f"kitchen counter cluster split (M11): {len(split['legs'])} counter legs, "
                 f"{len(split['blocks'])} free blocks, {len(out) - len(split['legs']) - len(split['blocks'])} other "
                 f"parts")
    return out


def _candidate(part: Cluster, fp, ctx: _Ctx, raster: bool, faces, fronts: list, types: list, n: int) -> dict:
    size, rotation = size_rotation(fp[1], fp[2], fp[3], None)
    box = ctx.box(fp[4])
    key = f"sym_{ctx.level_id}_{n:03d}" if ctx.level_id else f"sym_{n:03d}"
    room_type, label = _face_info(faces, fp[0])        # apply_room_checks refreshes it
    ev = ctx.evidence(part.stroke_ids(), raster=raster, box=box)
    item = FurnitureItem(type="unknown", type_raw=None, center=_r(fp[0]), size=size, rotation_deg=rotation,
                         front_deg=None, box=box, entity=part.stroke_ids()[0], evidence=ev, status="unverified",
                         type_method="none", details={"candidate_key": key, "front_candidates": fronts})
    _wet_details(item, part.segs, Polygon(fp[4]))
    xs = [p[0] for s in part.segs for p in s.pts]
    ys = [p[1] for s in part.segs for p in s.pts]
    return {"key": key, "footprint": {"center": list(_r(fp[0])), "size": list(size), "rotation_deg": rotation},
            "strokes": [[list(_r(p)) for p in s.pts] for s in part.segs],
            "bbox": [round(min(xs), 4), round(min(ys), 4), round(max(xs), 4), round(max(ys), 4)],
            "room_hint": label or room_type, "front_candidates": fronts, "fits": types, "item": item}


def raster_clusters(segs: list[Seg], dist: float = CLUSTER_M, px: float = 0.01) -> list[Cluster]:
    """Clusters of strokes closer than about ``dist``, from connected components of the strokes drawn on a ``px``
    raster with a line width reaching ``dist``. Used for site decor, where dense plant fills (real01: 9 x ~2,500
    segments) make the exact pairwise clustering slow and stroke-exact grouping is not needed."""
    import cv2

    if not segs:
        return []
    xs = [p[0] for s in segs for p in s.pts]
    ys = [p[1] for s in segs for p in s.pts]
    x0, y0 = min(xs) - 3 * px, min(ys) - 3 * px
    w = int((max(xs) - x0) / px) + 4
    h = int((max(ys) - y0) / px) + 4
    while w * h > 6e7:
        px *= 2.0
        w = int((max(xs) - x0) / px) + 4
        h = int((max(ys) - y0) / px) + 4
    img = np.zeros((h, w), np.uint8)
    thick = max(1, int(math.ceil(dist / px)))
    polys = []
    for s in segs:
        arr = np.array([[int((p[0] - x0) / px), int((p[1] - y0) / px)] for p in s.pts], np.int32)
        polys.append(arr)
    cv2.polylines(img, polys, False, 255, thick, cv2.LINE_8)
    n, lab = cv2.connectedComponents(img, connectivity=8)
    groups: dict = {}
    for s, arr in zip(segs, polys):
        c, r = arr[0]
        groups.setdefault(int(lab[r, c]), []).append(s)
    return [Cluster(v) for v in groups.values()]


STAIR_LAYER_HULL_SHARE = 0.8      # 23 Nov 2026: a stair-layer flight this much inside the building walls' hull
STAIR_NUMBERS_MIN = 3             # ... with this many tread numbers in it is left to the numbered-stair reader


def numbered_stair(poly, texts) -> bool:
    """23 Nov 2026 (stairs round): ``STAIR_NUMBERS_MIN`` tread numbers or more stand in ``poly`` (page metres): the
    numbered-stair reader (``stair_numbers``) reads that stair from its numbers, with its own footprint (pure)."""
    if poly is None or poly.is_empty:
        return False
    zone = poly.buffer(0.1)
    n = 0
    for t in texts or ():
        box = getattr(t, "box", None)
        if box and STAIR_NUMBER_RE.match(str(t.text or "")) and \
                float(getattr(t, "height", 0.0) or 0.0) <= STAIR_NUMBER_H_MAX_M and \
                zone.contains(Point((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0)):
            n += 1
            if n >= STAIR_NUMBERS_MIN:
                return True
    return False


SHORT_STEP_LINES = (3, 4)         # 24 Nov 2026 (UL381): a run of 2-3 risers drawn as 3-4 tread lines (ends included)
SHORT_STEP_END_M = 0.02           # ... equal lines (their ends within this) and side lines meeting them within this
SHORT_STEP_STRAY_M = 0.10         # ... and no other line longer than this in the cluster
SHORT_STEP_GOING_MAX_M = 0.45     # ... their going up to this (outside steps: swiss-b2891 L3's two of 0.39-0.40 m)


def short_steps(cl: Cluster, theta: float) -> Optional[dict]:
    """``_short_steps_at`` in the plan's frame, else in the frame of the cluster's longest lines when they stand 1
    degree or more off the plan's axes (a run of steps at an angle, swiss-b2891 L3) (pure)."""
    found = _short_steps_at(cl, theta)
    if found is not None:
        return found
    longs = [s for s in cl.segs if not s.curve and not s.dot and s.length >= 0.3]
    if not longs:
        return None
    s0 = max(longs, key=lambda s: s.length)
    ang = math.degrees(math.atan2(s0.pts[-1][1] - s0.pts[0][1], s0.pts[-1][0] - s0.pts[0][0])) % 90.0
    off = (ang - theta) % 90.0
    if min(off, 90.0 - off) < 1.0:
        return None
    found = _short_steps_at(cl, ang)
    if found is not None:
        found["angled_deg"] = round(off if off <= 45.0 else off - 90.0, 2)
    return found


def _short_steps_at(cl: Cluster, theta: float) -> Optional[dict]:
    """24 Nov 2026 (UL381, the user: "Read short steps, not narrow"; bench: swiss-b2486 L0 two entrance steps of 3
    risers, swiss-b1747 L0 two of 3, swiss-b2891 L3 one of 2, all on the stair layer, missed under the stair rule's
    5-line minimum): a stair-layer cluster that is a run of 2-3 risers, as the stair rule's result (``stair_rule``
    keys, ``short_steps`` the risers), or None. The cluster holds 3-4 equal parallel tread lines (``SHORT_STEP_LINES``,
    the run's two ends among them) evenly spaced at a stair's going (``STAIR_STEP_M`` less ``STAIR_STEP_TOL`` up to
    ``SHORT_STEP_GOING_MAX_M``: outside steps have longer goings), at least
    a walkable flight wide (``FLIGHT_MIN_WIDTH_M``: a narrower run stays unread, UL381), and a stair's mark: both side
    lines closing the run into a box, or a walking line with an arrow head (``arrow_end``) across its treads; and
    nothing else (no other line over ``SHORT_STEP_STRAY_M``: a tile grid, a threshold pair or a kerb has none of this
    or more). Only the stair layer's own clusters come here (``stair_layer_pass``); lines mostly on a floor-finish
    layer are no steps (pure)."""
    if _finish_share(cl.segs) >= FINISH_SHARE:
        return None
    to_f, from_f = _frame(theta)
    axis_segs = _straight(cl.segs, to_f)
    for axis in ("h", "v"):
        treads = _merge_collinear([x for x in axis_segs if x[0] == axis])
        cross = [x for x in axis_segs if x[0] != axis]
        for off0, u, v, _m in treads:
            if v - u < FLIGHT_MIN_WIDTH_M:
                continue
            run = sorted((t for t in treads if abs(t[1] - u) <= SHORT_STEP_END_M and abs(t[2] - v) <= SHORT_STEP_END_M),
                         key=lambda t: t[0])
            offs = [t[0] for t in run]
            if not SHORT_STEP_LINES[0] <= len(offs) <= SHORT_STEP_LINES[1] or offs[0] != off0:
                continue
            steps = [b - a for a, b in zip(offs, offs[1:])]
            med = statistics.median(steps)
            if not STAIR_STEP_M[0] * (1 - STAIR_STEP_TOL) <= med <= SHORT_STEP_GOING_MAX_M \
                    or any(abs(st - med) > STAIR_STEP_TOL * med for st in steps):
                continue
            lo, hi = offs[0], offs[-1]
            sides = [x for x in cross if min(abs(x[1] - u), abs(x[1] - v)) <= SHORT_STEP_END_M
                     and x[2] <= lo + SHORT_STEP_END_M and x[3] >= hi - SHORT_STEP_END_M]
            boxed = any(abs(x[1] - u) <= SHORT_STEP_END_M for x in sides) and \
                any(abs(x[1] - v) <= SHORT_STEP_END_M for x in sides)
            walk = [x for x in cross if u + 0.05 < x[1] < v - 0.05 and x[3] - x[2] >= 0.5 * (hi - lo)
                    and x[4] is not None and arrow_end(x[4], cl.segs)]
            if not boxed and not walk:
                continue
            known = {id(s) for t in run for s in t[3]} | {id(x[4]) for x in sides + walk}
            tips = [q for x in walk for q in (x[4].pts[0], x[4].pts[-1])]
            for s in cl.segs:                   # the arrow heads' strokes leave a walking line's tip
                if not s.curve and ARROW_HEAD_M[0] <= s.length <= ARROW_HEAD_M[1] \
                        and any(math.dist(e, q) <= 0.01 for e in (s.pts[0], s.pts[-1]) for q in tips):
                    known.add(id(s))
            if any(id(s) not in known and not s.dot and s.length > SHORT_STEP_STRAY_M for s in cl.segs):
                continue
            xs = [p[0] for s in cl.segs for p in map(to_f, s.pts)]
            ys = [p[1] for s in cl.segs for p in map(to_f, s.pts)]
            mid = (u + v) / 2.0

            def pt(a, o):
                return from_f((a, o)) if axis == "h" else from_f((o, a))
            return {"flights": [{"start": _r(pt(mid, lo)), "end": _r(pt(mid, hi)), "width": round(v - u, 4),
                                 "lines": len(offs), "spacing": round(med, 4)}],
                    "landing": None, "axis": axis, "bbox_f": (min(xs), min(ys), max(xs), max(ys)), "theta": theta,
                    "tread_segs": {id(s) for t in run for s in t[3]}, "dividers": [], "landing_note": None,
                    "short_steps": len(offs) - 1,
                    "short_steps_mark": "a closed outline" if boxed else "a walking line with an arrow head"}
    return None


def stair_layer_pass(segs: list[Seg], pieces: list, cands: list, outside: list[Seg], wall_polys: list, texts_m,
                     ctx: "_Ctx", raster: bool, notes: list) -> tuple[list, list, list]:
    """23 Nov 2026 (stairs round, lesson UL375; bench: 10 of the 29 missed stairs drawn on the stair layer stood outside
    the building outline the walls closed, so their lines went to the site decor as 'steps'; others lost their side
    lines to the wall-outline rule, so their end treads stood alone, or chained with other layers' lines into a cluster
    longer than a stair): the drawer's stair layer is read on its own. Its lines (``layer_names`` role ``stair``,
    before the wall-outline rule, glyphs out) are clustered by themselves; a cluster inside the building walls' convex
    hull (``STAIR_LAYER_HULL_SHARE``), no longer than a stair (``STAIR_MAX_M``), that no stair piece covers yet and
    that holds no tread numbers (``stair_numbers`` reads those), is a stair when the stair rule finds walkable flights
    in it (``read_by: stair layer``; the narrow-flight and tile checks of ``check_rule_stairs`` follow in the core).
    The candidates and non-stair pieces standing inside it (its own lines read as a piece) are dropped and its lines
    leave the site decor. Vector pages only; nothing is added on a page without a stair layer. Returns ``(pieces,
    cands, outside)``."""
    from wenart.ingest.generic import layer_names as LN

    if raster or not wall_polys:
        return pieces, cands, outside
    st_segs = [s for s in segs if LN.layer_role(getattr(s.stroke, "layer", None)) == "stair"]
    if len(st_segs) < STAIR_MIN_TREADS:
        return pieces, cands, outside
    hull = unary_union([p for p in wall_polys if p is not None and not p.is_empty]).convex_hull.buffer(0.05)
    taken = [_footprint_poly(p) for p in pieces if p.type == "stair"]
    used: set = set()
    for cl in clusters_of(st_segs):
        pts = [p for s in cl.segs for p in s.pts]
        if len(pts) < 4:
            continue
        fp = footprint(pts, ctx.theta)
        if not (TREAD_LENGTH_M[0] <= max(fp[1], fp[2]) <= STAIR_MAX_M):
            continue
        poly = Polygon(fp[4]).buffer(0)
        if poly.is_empty or poly.area <= 0 or poly.intersection(hull).area < STAIR_LAYER_HULL_SHARE * poly.area:
            continue
        if any(poly.intersection(q).area > 0.1 * min(poly.area, q.area) for q in taken):
            continue
        if numbered_stair(poly, texts_m):
            continue
        st = stair_rule(cl, ctx.theta)
        if st is None:
            st = short_steps(cl, ctx.theta)      # 24 Nov 2026 (UL381): a run of 2-3 risers on the stair layer
        if st is None:
            continue
        st["read_by"] = "stair layer"
        item = _stair_item(cl, st, fp, ctx, raster, notes)
        item.evidence["note"] = (item.evidence.get("note") or "") + "; read from the stair layer's own lines"
        inside = poly.buffer(-0.05)
        gone_p = [p for p in pieces if p.type != "stair" and inside.contains(Point(p.center))]
        gone_c = [c for c in cands if inside.contains(Point(c["footprint"]["center"]))]
        pieces = [p for p in pieces if p not in gone_p] + [item]
        cands = [c for c in cands if c not in gone_c]
        taken.append(_footprint_poly(item))
        used.update(id(s) for s in cl.segs)
        notes.append(f"stair layer: a stair at ({fp[0][0]:.2f}, {fp[0][1]:.2f}) read from the stair layer's own lines "
                     f"({len(st['flights'])} flight(s)); the stair rule had not read it among the other lines"
                     + (f"; {len(gone_p) + len(gone_c)} piece(s) read from its lines dropped" if gone_p or gone_c
                        else ""))
    if used:
        outside = [s for s in outside if id(s) not in used]
    return pieces, cands, outside


def _site_decor(segs: list[Seg], ctx: _Ctx, raster: bool, notes: list, wall_geom=None) -> list[dict]:
    """Clusters outside the building: green fills or radial clusters -> plant; edge lines -> not decor; else other.
    Footprints leave out the parts of strokes lying on a wall face (an edge line continuing a house face)."""
    clusters = raster_clusters(segs)
    near = wall_geom.buffer(OUTLINE_NEAR_M, join_style=2) if wall_geom is not None and not wall_geom.is_empty else None
    out = []
    lines = 0
    for cl in clusters:
        w, h = cl.size()
        if max(w, h) < DETAIL_M:
            continue
        pts = [p for s in cl.segs for p in s.pts]
        if near is not None:
            clipped = []
            for s in cl.segs:
                g = s.geom.difference(near) if s.geom.intersects(near) else s.geom
                for part in getattr(g, "geoms", [g]):
                    if not part.is_empty:
                        clipped.extend(part.coords)
            pts = clipped or pts
        fp = footprint(pts, ctx.theta)
        if min(fp[1], fp[2]) < 0.05 or max(fp[1], fp[2]) > MAX_SIDE_M:
            lines += 1                                   # a boundary, edge or extension line, not an object
            continue
        fills = [s.stroke.fill for s in cl.segs if s.stroke.fill is not None]
        green = [f for f in fills if f[1] >= f[0] + 0.05 and f[1] >= f[2] + 0.05]
        kind = "plant" if fills and len(green) >= 0.3 * len(fills) else ("plant" if _radial(cl) else "other")
        box = ctx.box(fp[4])
        ev = ctx.evidence(cl.stroke_ids(), raster=raster, box=box)
        # 26 Oct 2026 (real06: 42 site symbols, grid bubbles, columns and sills among them, typed by nothing): the
        # layers and blocks of the strokes, most strokes first, for the site's symbol typing (wenart.levels.outdoor)
        for key, attr in (("layer", "layer"), ("block", "block")):
            names: dict = {}
            for s in cl.segs:
                name = getattr(s.stroke, attr, None)
                if name:
                    names[name] = names.get(name, 0) + 1
            if names:
                ev[key] = ",".join(sorted(names, key=lambda n: (-names[n], n))[:4])
        # 28 Oct 2026 (user on real06: "columns under is too thick"; a 0.40 m round column drawn on KOLON with its
        # hatch on TARAMA and its axis cross on "aks merkezleri" was sized 0.53 m by the whole cluster): the footprint
        # of the strokes of each layer, so a typed symbol takes the size of the layer that names it
        by_layer: dict = {}
        for s in cl.segs:
            name = getattr(s.stroke, "layer", None)
            if name:
                by_layer.setdefault(name, []).extend(s.pts)
        if len(by_layer) > 1:
            boxes = {}
            for name, lpts in by_layer.items():
                if len(lpts) >= 2:
                    lfp = footprint(lpts, ctx.theta)
                    boxes[name] = {"center": list(_r(lfp[0])), "size": [round(lfp[1], 4), round(lfp[2], 4)]}
            if boxes:
                ev["layer_boxes"] = boxes
        item = {"kind": kind, "center": list(_r(fp[0])), "size": [round(fp[1], 4), round(fp[2], 4)],
                "evidence": [ev], "box": box}
        out.append(item)
    out.sort(key=lambda d: (d["center"][1], d["center"][0]))
    for n, item in enumerate(out, start=1):
        if ctx.level_id:
            item["id"] = f"sd_{ctx.level_id}_{n:03d}"
    if lines:
        notes.append(f"{lines} site edge or boundary line groups outside the building (not decor)")
    return out


def _radial(cl: Cluster) -> bool:
    """>= 8 straight strokes whose lines pass within 5 % of the cluster size of its centre (a drawn tree/plant)."""
    b = cl.bounds()
    c = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    tol = 0.05 * max(b[2] - b[0], b[3] - b[1])
    n = 0
    for s in cl.segs:
        if s.curve or s.dot:
            continue
        a, q = s.pts[0], s.pts[-1]
        length = math.dist(a, q)
        if length < 0.2 * max(b[2] - b[0], b[3] - b[1]):
            continue
        d = abs((q[0] - a[0]) * (a[1] - c[1]) - (a[0] - c[0]) * (q[1] - a[1])) / length
        if d <= tol:
            n += 1
    return n >= 8


# --------------------------------------------------------------------------
# Milestone 12 (docs/milestone12.md §4.1 D7, track R): non-furniture symbols and the deeper re-read
# --------------------------------------------------------------------------
#
# What the drawing says about a stroke before its shape: a layer whose name says door, text, area outline, axis,
# section, level mark, wall, structure, view line or services holds no furniture (real03: the "MYD - IZ-1" trace
# lines along the facades and the "MYD - ALAN-NET" area outlines chained whole living rooms into 5-13 m clusters;
# door details on "MYD - KAPI" and "Pkapı" were typed console tables and shoe cabinets by both AI passes). Strong
# shapes say what a drawn symbol is: a small circle with a short number inside is a room-number tag, a quarter arc
# with its leaf is a door swing. Symbols are recorded (``building["symbols"]`` by ``reading.read_furniture``) and
# never built (CLAUDE.md: "removed only when clearly not furniture, logged with the plan crop as evidence").
#
# The re-read (``reread``) takes a cluster nobody typed (an oversized cluster, a composite that fits no type, an AI
# candidate still unknown after its answers) apart: symbol strokes out, then one part per block instance and per
# connected stroke group, each typed on its own (block name, stair, counter run, table + chairs). Parts that no rule
# types are asked as extra questions with content keys (``extra_key``): the keys and input hashes of the questions of
# earlier rounds stay as they were, so their answers still apply.

SYMBOL_KINDS: tuple[str, ...] = ("level_mark", "room_number", "north_arrow", "axis_bubble", "section_mark",
                                 "door_arc", "dimension_outline", "text_frame", "other")
# Words of a layer name (folded, upper case; keys of up to three letters only as a whole word, longer ones anywhere
# in a word: "Pkapı" is a door layer) -> what its strokes are. Furniture words win (a sanitary layer "Pvitrifiye").
FURNITURE_LAYER_WORDS: tuple[str, ...] = ("TEFRIS", "MOBILYA", "FURN", "VITRIFIYE", "SIHHI", "SANITARY", "FIXTURE",
                                          "PLUMB", "APPLIANCE", "EQUIP", "MUTFAK", "KITCHEN")
LAYER_WORDS: tuple[tuple[str, str], ...] = (
    ("KOTA", "dimension_outline"), ("KOT", "level_mark"), ("LEVEL", "level_mark"),
    ("ALAN", "dimension_outline"), ("AREA", "dimension_outline"), ("OLCU", "dimension_outline"),
    ("DIM", "dimension_outline"),
    ("TEXT", "text_frame"), ("YAZI", "text_frame"), ("ETIKET", "text_frame"), ("TAG", "text_frame"),
    ("ANNO", "text_frame"), ("NOTE", "text_frame"),
    ("AKS", "axis_bubble"), ("AXIS", "axis_bubble"), ("GRID", "axis_bubble"),
    ("KESIT", "section_mark"), ("SECTION", "section_mark"), ("NORTH", "north_arrow"), ("KUZEY", "north_arrow"),
    ("KAPI", "door"), ("DOOR", "door"), ("PENCERE", "door"), ("WINDOW", "door"), ("CAM", "door"), ("GLASS", "door"),
    ("GLAZ", "door"), ("DOGRAMA", "door"),
    # 27 Oct 2026 (pod run 091638, real06: a window sill line on 'DENIZLIK' joined a single bed into a 2.65 m "sofa"):
    # sills, trims and shutters are drawing of the opening
    ("DENIZLIK", "door"), ("SILL", "door"), ("PERVAZ", "door"), ("PANJUR", "door"), ("KEPENK", "door"),
    ("KOLON", "structure"), ("COLUMN", "structure"), ("BETON", "structure"), ("PERDE", "structure"),
    ("KIRIS", "structure"), ("BEAM", "structure"), ("BA", "structure"),
    ("DEKO", "decor"), ("DECOR", "decor"), ("AKSESUAR", "decor"), ("ACCESSOR", "decor"),
    ("DUVAR", "other"), ("WALL", "other"), ("DOSEME", "other"), ("SLAB", "other"), ("IZ", "other"), ("GOR", "other"),
    ("GORUNUS", "other"), ("HIDDEN", "other"), ("OVERHEAD", "other"), ("TARAMA", "other"), ("HATCH", "other"),
    ("MEKANIK", "other"), ("ELEKTRIK", "other"), ("TESISAT", "other"), ("HVAC", "other"), ("ASANSOR", "other"),
    ("LIFT", "other"), ("ELEVATOR", "other"), ("CATI", "other"), ("ROOF", "other"), ("BAGIMSIZ", "other"),
    # 19 Nov 2026 (review A4, A4FC-2: real14's 25 x 25 cm flue squares on 'baca' became tall cabinets): a flue or a
    # services shaft is never furniture
    ("BACA", "flue"), ("SAFT", "flue"), ("SHAFT", "flue"), ("FLUE", "flue"), ("CHIMNEY", "flue"),
    ("SCHORNSTEIN", "flue"),
)
# Pseudo kinds of a whole piece that is not furniture but stays in the building: a column stands in the room (kept as
# a not-built obstacle), decor is left to the decor stage.
NOT_FURNITURE_AS: dict[str, str] = {"structure": "column", "decor": "decor", "flue": "flue"}
LAYER_SHARE = 0.9                   # a piece is a symbol by its layers when >= 90 % of its strokes say so
ROOM_NUMBER_RADIUS_M = (0.10, 0.35)  # a room-number tag: a circle 0.20-0.70 m across ...
ROOM_NUMBER_RE = re.compile(r"^[A-Z]{0,2}-?\d{1,3}[A-Z]?$")       # ... with one short number inside
DOOR_RADIUS_M = (0.40, 1.40)        # a door swing: a 45-135 deg arc of 0.40-1.40 m ...
DOOR_SWEEP_DEG = (45.0, 135.0)
LEAF_THIN_M = 0.08                  # ... with its leaf (a line or a strip <= 8 cm) from the hinge
HINGE_M = 0.05
HINGE_WALL_M = 0.15                 # a lone arc (its leaf owned by the opening) hinged within 15 cm of a wall
NORTH_TEXTS = ("N", "K", "KUZEY", "NORTH")
EXTRA_KEY_HEX = 8
DETAIL_INSIDE_LEG = 0.6             # a part >= 60 % inside a counter leg is a detail of it (a dishwasher front)


def _fold_words(name: Optional[str]) -> list[str]:
    folded = (name or "").translate(_FOLD).upper()
    return [w for w in re.split(r"[^A-Z0-9]+", folded) if w]


def _word_hit(key: str, words: list[str]) -> bool:
    return key in words if len(key) <= 3 else any(key in w for w in words)


def layer_kind(layer: Optional[str]) -> Optional[str]:
    """What a layer name says about its strokes: ``"furniture"``, a symbol kind of ``SYMBOL_KINDS``, the pseudo kinds
    ``"door"`` (a door or window layer: ``door_arc`` or ``other`` by shape), ``"structure"``, ``"decor"``, or None
    (nothing). Only the layer's own name counts (``xref$0$LAYER`` -> ``LAYER``; ``xref|LAYER`` -> ``LAYER``)."""
    if not layer:
        return None
    words = _fold_words(re.split(r"[$|]", layer)[-1])
    if any(_word_hit(k, words) for k in FURNITURE_LAYER_WORDS):
        return "furniture"
    for key, kind in LAYER_WORDS:
        if _word_hit(key, words):
            return kind
    return None


def stroke_kind(st: Stroke) -> Optional[str]:
    """``layer_kind`` of a stroke, unless a block of its chain names a furniture type (a WC block on a services layer
    is furniture)."""
    for name in reversed((st.block or "").split("/")):
        if name and keyword_type(name) is not None:
            return "furniture"
    return layer_kind(st.layer)


def split_symbol_strokes(segs: list[Seg]) -> tuple[list[Seg], dict[str, list[Seg]]]:
    """(furniture segments, {kind: segments}) by ``stroke_kind``; segments of no kind stay furniture."""
    keep: list[Seg] = []
    out: dict[str, list[Seg]] = {}
    for s in segs:
        kind = stroke_kind(s.stroke)
        if kind in (None, "furniture"):
            keep.append(s)
        else:
            out.setdefault(kind, []).append(s)
    return keep, out


def _full_circle(s: Seg) -> Optional[tuple[tuple[float, float], float]]:
    arc = s.stroke.arc
    if not s.curve or not arc:
        return None
    if abs(float(arc["end_deg"]) - float(arc["start_deg"])) < 359.0:
        return None
    return (float(arc["center"][0]), float(arc["center"][1])), float(arc["radius"])


def _sweep(arc: dict) -> float:
    return (float(arc["end_deg"]) - float(arc["start_deg"])) % 360.0


def _text_centres(texts) -> list[tuple[float, float, str]]:
    out = []
    for t in texts or []:
        box = t.box if hasattr(t, "box") else t["box"]
        text = t.text if hasattr(t, "text") else t["text"]
        out.append(((box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0, str(text)))
    return out


def room_number_sign(segs: list[Seg], texts) -> Optional[str]:
    """Why ``segs`` are a room-number tag (one circle 0.20-0.70 m across, every other stroke inside it, a short
    number such as ``5``, ``12``, ``A3`` written inside), else None (real03: the TAG_BBOLUM circles 1-8, read as
    floor lamps by both AI passes)."""
    circles = [(s, c) for s in segs for c in [_full_circle(s)] if c and ROOM_NUMBER_RADIUS_M[0] <= c[1] <=
               ROOM_NUMBER_RADIUS_M[1]]
    if len(circles) != 1:
        return None
    circle, ((cx, cy), r) = circles[0]
    for s in segs:
        if s is not circle and any(math.dist(p, (cx, cy)) > 1.05 * r for p in s.pts):
            return None
    for tx, ty, text in _text_centres(texts):
        word = re.sub(r"\s+", "", text.translate(_FOLD).upper())
        if math.dist((tx, ty), (cx, cy)) <= r and ROOM_NUMBER_RE.match(word):
            return f"circle {2 * r:.2f} m across with the number {text.strip()!r} inside: a room-number tag"
    return None


def north_arrow_sign(segs: list[Seg], texts) -> Optional[str]:
    """A circle with an arrow and the letter N (K for Kuzey) inside or next to it: a north arrow."""
    circles = [c for c in (_full_circle(s) for s in segs) if c and 0.15 <= c[1] <= 1.5]
    if not circles or len(segs) < 2:
        return None
    (cx, cy), r = max(circles, key=lambda c: c[1])
    for tx, ty, text in _text_centres(texts):
        if text.translate(_FOLD).upper().strip() in NORTH_TEXTS and math.dist((tx, ty), (cx, cy)) <= 1.6 * r:
            return f"circle {2 * r:.2f} m across with an arrow and {text.strip()!r}: a north arrow"
    return None


def _sector(s: Seg) -> Optional[Polygon]:
    poly = Polygon([tuple(s.stroke.arc["center"])] + list(s.pts))
    poly = poly if poly.is_valid else poly.buffer(0)
    return None if poly.is_empty else poly


def opening_jambs(openings: list) -> list[tuple[float, float]]:
    """Both ends of every opening (OpeningItems or building dicts with ``center``, ``width``, ``rotation_deg``): the
    jambs a door leaf is hinged at."""
    out = []
    for o in openings or []:
        centre = o.center if hasattr(o, "center") else o.get("center")
        width = o.width if hasattr(o, "width") else o.get("width")
        rot = o.rotation_deg if hasattr(o, "rotation_deg") else o.get("rotation_deg", 0.0)
        if centre is None or not width:
            continue
        ux, uy = math.cos(math.radians(rot or 0.0)), math.sin(math.radians(rot or 0.0))
        h = float(width) / 2.0
        out += [(centre[0] - ux * h, centre[1] - uy * h), (centre[0] + ux * h, centre[1] + uy * h)]
    return out


def door_swing(segs: list[Seg], jambs: Optional[list] = None) -> Optional[tuple[list[Seg], list[Seg], str]]:
    """``(swing segments, other segments, reason)`` when ``segs`` hold a door swing: one or two arcs of 45-135 deg
    and 0.40-1.40 m radius with the thin strokes inside their sectors (the leaf open or closed: lines or strips
    <= 8 cm). The door is told by its leaf, a strip <= 8 cm wide and >= 70 % of the radius long with an end at the
    hinge (the arc centre, 5 cm), or by a hinge within 15 cm of an opening's jamb (``jambs``: the leaf belongs to the
    opening). None otherwise: a chair's half-round back is too small, a quadrant shower's sides are plain lines and
    its corner is no jamb."""
    if any(keyword_type(n) for s in segs for n in (s.stroke.block or "").split("/") if n):
        return None                         # a furniture-named block (a quadrant shower, a corner sofa)
    arcs = [s for s in segs if s.curve and s.stroke.arc and DOOR_RADIUS_M[0] <= float(s.stroke.arc["radius"]) <=
            DOOR_RADIUS_M[1] and DOOR_SWEEP_DEG[0] <= _sweep(s.stroke.arc) <= DOOR_SWEEP_DEG[1]]
    if not arcs or len(arcs) > 2:
        return None
    sectors = [p for p in (_sector(a) for a in arcs) if p is not None]
    if not sectors:
        return None
    zone = unary_union(sectors).buffer(0.03)
    hinges = [tuple(a.stroke.arc["center"]) for a in arcs]
    r = max(float(a.stroke.arc["radius"]) for a in arcs)
    swing = list(arcs)
    leaf = False
    by_stroke: dict[str, list[Seg]] = {}
    for s in segs:
        if s not in arcs and not s.dot and not s.curve and s.geom.length > 0:
            by_stroke.setdefault(s.stroke.id, []).append(s)
    for sid in sorted(by_stroke):
        ss = by_stroke[sid]
        geom = unary_union([s.geom for s in ss])
        line = len(ss) == 1 and len(set(ss[0].pts)) <= 2
        if not (line or short_side(ss) <= LEAF_THIN_M):
            continue
        if geom.intersection(zone).length < 0.9 * geom.length:
            continue
        swing.extend(ss)
        pts = [p for s in ss for p in s.pts]
        if not line and any(min(math.dist(p, h) for p in pts) <= HINGE_M for h in hinges) and \
                max(_rect_sides(geom)) >= 0.7 * r:
            leaf = True
    at_jamb = any(math.dist(j, h) <= HINGE_WALL_M for j in (jambs or []) for h in hinges)
    if not leaf and not at_jamb:
        return None
    rest = [s for s in segs if s not in swing]
    why = (f"{len(arcs)} quarter arc(s) of {r:.2f} m " + ("with its leaf from the hinge" if leaf else
                                                         "hinged at an opening's jamb") + ": a door swing")
    return swing, rest, why


def whole_symbol(segs: list[Seg], texts=None, jambs: Optional[list] = None) -> Optional[dict]:
    """``{"kind", "reason"}`` (or ``{"as": "column" | "decor", "reason"}``) when the strokes of one piece are a
    symbol, not furniture: a room-number tag, a north arrow, a door swing and nothing else, or >= 90 % of its strokes on
    non-furniture layers (none on a furniture layer or in a furniture-named block). None otherwise."""
    if not segs:
        return None
    why = room_number_sign(segs, texts)
    if why:
        return {"kind": "room_number", "reason": why, "by": "shape"}
    why = north_arrow_sign(segs, texts)
    if why:
        return {"kind": "north_arrow", "reason": why, "by": "shape"}
    swing = door_swing(segs, jambs)
    if swing is not None and not swing[1]:
        return {"kind": "door_arc", "reason": swing[2], "by": "shape"}
    kinds = [stroke_kind(s.stroke) for s in segs]
    if "furniture" in kinds:
        return None
    named = [k for k in kinds if k is not None]
    if not named or len(named) < LAYER_SHARE * len(kinds):
        return None
    kind = max(sorted(set(named)), key=named.count)
    layers = sorted({re.split(r"[$|]", s.stroke.layer or "")[-1] for s, k in zip(segs, kinds) if k == kind})
    reason = f"drawn on the {', '.join(repr(x) for x in layers[:3])} layer(s): {kind}, not furniture"
    if kind in NOT_FURNITURE_AS:
        return {"as": NOT_FURNITURE_AS[kind], "reason": reason, "by": "layer"}
    if kind == "door":
        kind = "door_arc" if any(s.curve and s.stroke.arc for s in segs) else "other"
    return {"kind": kind, "reason": reason, "by": "layer"}


def expand_ids(entity: Optional[str]) -> list[str]:
    """``id_ranges`` back to ids (``path:3-5,curve:9`` -> path:3, path:4, path:5, curve:9), in order."""
    out: list[str] = []
    for part in (entity or "").split(","):
        head, _, tail = part.partition(":")
        match = re.fullmatch(r"(\d+)-(\d+)", tail)
        if match:
            out.extend(f"{head}:{n}" for n in range(int(match.group(1)), int(match.group(2)) + 1))
        elif part:
            out.append(part)
    return out


def copy_keys(segs: list[Seg]) -> list[str]:
    """Keys that are equal for two pieces drawn by the same entities of the same block definition in two inserts of
    that block (real03: the four 1+1 B flats are one block inserted four times; entity 36 of each is the same bathtub).
    One key per level ``j`` >= 1 of the block chain: the hash of the strokes' (block names from ``j`` on, entity
    indices below ``j``). Empty for strokes outside blocks."""
    rows: dict[int, set] = {}
    depth = None
    for s in segs:
        if not s.stroke.block:
            return []
        names = s.stroke.block.split("/")
        parts = s.stroke.id.split("#", 1)[0].split("/")
        if len(parts) < len(names) + 1:
            return []
        depth = len(names) if depth is None else min(depth, len(names))
        for j in range(1, len(names)):
            rows.setdefault(j, set()).add(("/".join(names[j:]), "/".join(parts[j + 1:])))
    out = []
    for j in range(1, depth or 0):
        digest = hashlib.sha1(repr(sorted(rows[j])).encode("utf-8")).hexdigest()[:12]
        out.append(f"{j}:{digest}")
    return out


def extra_key(level_id: Optional[str], stroke_ids) -> str:
    """The question key of a re-read part: ``sym_<level>_x<hash of its stroke ids>``. A content key, so it is the same
    in every round whatever else the round asks (the sequential keys of the core's candidates must not move)."""
    digest = hashlib.sha1("\n".join(sorted(set(stroke_ids))).encode("utf-8")).hexdigest()[:EXTRA_KEY_HEX]
    return f"sym_{level_id}_x{digest}" if level_id else f"sym_x{digest}"


def symbol_record(segs: list[Seg], kind: str, reason: str, ctx: "_Ctx", raster: bool) -> dict:
    """A symbol found in the strokes (page metres; the core moves ``center`` to the building frame)."""
    fp = footprint([p for s in segs for p in s.pts], ctx.theta)
    size, rotation = size_rotation(fp[1], fp[2], fp[3], None)
    box = ctx.box(fp[4])
    ids = sorted({s.stroke.id for s in segs}, key=_id_key)
    ev = ctx.evidence(ids, raster=raster, box=box, note=reason)
    return {"kind": kind, "reason": reason, "center": list(_r(fp[0])), "size": list(size), "rotation_deg": rotation,
            "box": box, "evidence": [ev], "stroke_ids": ids}


def _object_key(st: Stroke) -> str:
    """The block instance a stroke belongs to as an object: the innermost instance whose block name names a furniture
    type (a tap block inside a shower block belongs to the shower; a chair block inside a dining block is a chair),
    else the innermost instance (``INSERT:7C/5/20`` for a sink block nested in a flat block); the chain for ids of
    another form; "" for a stroke outside any block."""
    if not st.block:
        return ""
    names = st.block.split("/")
    parts = st.id.split("#", 1)[0].split("/")
    if len(parts) < len(names) + 1:
        return f"{st.block}|"
    named = [i for i, n in enumerate(names) if n and keyword_type(n) is not None]
    depth = named[-1] + 1 if named else len(names)
    return "/".join(parts[:depth])


def containers_of(strokes) -> set[str]:
    """Block instances that hold other block instances among ``strokes`` (a flat block holding sink and fridge
    blocks): their own strokes are loose drawing, not one object. Taken over the whole page (``furniture``, the core)
    so that a re-read of a few strokes of a flat still knows the flat is a container."""
    out: set[str] = set()
    for st in strokes:
        parts = _object_key(st).split("/")
        for i in range(1, len(parts)):
            out.add("/".join(parts[:i]))
    return out


def _containers(segs: list[Seg], given: Optional[set] = None) -> set[str]:
    return containers_of(s.stroke for s in segs) | set(given or ())


def _is_loose(st: Stroke, containers: set[str]) -> bool:
    key = _object_key(st)
    return key == "" or key in containers or key.endswith("|")


def object_groups(segs: list[Seg], table: dict, theta: float, containers: Optional[set] = None) -> list[Cluster]:
    """One part per block instance and connected stroke group (``_object_key``): a block that holds no other block (a
    sink, a fridge, a shower with its tap) is one object, ``part.note`` ``["block"]``, never merged into another part
    (unless it draws several things that together fit no type: then it is split like loose strokes); the loose strokes
    of a block holding blocks (a flat) are clustered at 20 mm and a part lying >= 80 % inside another is merged into
    it (``_merge_contained``: a bed's pillows; a sink in a counter stays its own)."""
    by_inst: dict[str, list[Seg]] = {}
    for s in segs:
        by_inst.setdefault(_object_key(s.stroke), []).append(s)
    containers = _containers(segs, containers)
    blocks: list[Cluster] = []
    loose: list[Cluster] = []
    for key in sorted(by_inst):
        groups = sorted(clusters_of(by_inst[key], CLUSTER_M), key=lambda c: c.stroke_ids()[0])
        whole = Cluster(by_inst[key], note=["block"])
        if key and key not in containers and not key.endswith("|") and (
                len(groups) == 1 or fitting_types(table, whole.size(theta))):
            blocks.append(whole)
        else:
            loose.extend(groups)                  # a flat's own strokes, or a block drawing several things
    return blocks + _merge_contained(loose, table, theta)


DRAIN_RADIUS_M = (0.015, 0.06)      # a sink's or basin's drain: a small full circle
KITCHEN_NEAR_M = 1.0                # a kitchen appliance block this close makes an outline along the walls a counter
# The re-read takes a counter outline whose legs cover >= 80 % of it (real03's 1+1 B counter ends in a 0.2 m^2 step
# round a column: 86 %); the uncovered rest is left out.
REREAD_COUNTER_COVER = 0.8


def _drain(segs: list[Seg]) -> bool:
    """A drain among the strokes: a full circle 3-12 cm across."""
    return any(c is not None and DRAIN_RADIUS_M[0] <= c[1] <= DRAIN_RADIUS_M[1] for c in map(_full_circle, segs))


# 28 Nov 2026 (audit fix round 5a2, WET2-1 / WET2-4; real10's 'Duş' rooms: the quadrant shower tray with its drain was
# read as a counter leg, the room's other fixtures as one untyped cluster): what the strokes of a piece draw of a wet
# fixture, carried to the building piece (``drawn_signs``, ``drawn_parts``) for the wet-room rules
QUADRANT_SWEEP_DEG = (45.0, 135.0)   # a tray's rounded corner: an arc of about a quarter turn ...
QUADRANT_MIN_R_M = 0.35              # ... of this radius at least (a basin's or a bowl's arcs are smaller)
DIAGONAL_MIN_SHARE = 0.4             # a tray's fall line: a straight stroke this share of the box's diagonal at least
DIAGONAL_OFF_M = 0.04                # ... both ends this close to one diagonal of the piece's box
FALLS_REACH_M = 0.06                 # 30 Nov 2026 (B8 b): a fall line's end this close to a drain's centre ends there ...
FALLS_REACH_R = 1.5                  # ... (or this many of its radii): the sign ``falls``
PART_SIZE_M = (0.30, 2.10)           # a sub-outline this size (each side) can be a fixture: a basin or a WC bowl
#                                      (28 Nov 2026, round 5a3, A2: real10's 0.45 x 0.60 m oval basin), a tray, a bath
PARTS_MAX = 10
TERMINATOR_OFF_M = 0.006             # a small circle centred this close to a straight stroke's end is its terminator
CURVED_SHARE = 0.25                  # a sub-outline this share of whose boundary is drawn by arcs is 'curved'
PART_SNAP_M = 0.002                  # stroke ends this close are one point when the sub-outlines are closed
PARTS_SEGS_MAX = 400                 # a vision candidate of more strokes (a hatch, a plant) is not searched for parts


def _dimension_layer(layer: str) -> bool:
    from wenart.ingest.generic import layer_names as LN

    return bool(LN.layer_roles(layer) & {"dimension", "annotation", "text"})


def fixture_signs(segs: list[Seg], area: Polygon) -> dict:
    """``{"drain", "quadrant", "diagonal", "cross"}`` (only those present): a drain circle in ``area`` (a polygon; not
    a circle a straight stroke starts or ends in: a terminator), a quadrant arc (``QUADRANT_SWEEP_DEG``, radius
    ``QUADRANT_MIN_R_M`` or more) in it, a straight stroke on one diagonal of its rotated box (``DIAGONAL_MIN_SHARE``,
    ``DIAGONAL_OFF_M``); strokes on both diagonals are a 'cross' (a shaft's or a void's symbol), no diagonal (pure)."""
    out: dict = {}
    if area is None or area.is_empty:
        return out
    near = area.buffer(0.05)
    drains: list = []              # 30 Nov 2026 (round 5c-B, B8 b): the drains' centres, for the falls that end there
    ends = [(q, str(s.stroke.layer or "")) for s in segs if not s.curve and not s.dot and len(s.pts) >= 2
            for q in (s.pts[0], s.pts[-1])]
    layers: dict = {}
    for s in segs:
        layers[str(s.stroke.layer or "")] = layers.get(str(s.stroke.layer or ""), 0) + 1
    main = max(layers, key=lambda k: (layers[k], k)) if layers else ""
    for s in segs:
        c = _full_circle(s)
        if c is None or not DRAIN_RADIUS_M[0] <= c[1] <= DRAIN_RADIUS_M[1] or not area.buffer(0.02).contains(Point(c[0])):
            continue
        layer = str(s.stroke.layer or "")
        # 28 Nov 2026 (round 5a3, B1; 5a4): a circle a straight stroke starts or ends in is that stroke's terminator (a
        # dimension's tick, real10's L-1 shaft) when it is drawn on another layer than the piece's own strokes or on a
        # dimension layer, never a drain; a tray's fall line ending at its drain (one layer) keeps the drain
        tick = any(math.dist(c[0], q) <= max(TERMINATOR_OFF_M, 0.25 * c[1]) for q, _lay in ends)
        if tick and (layer != main or _dimension_layer(layer)):
            continue
        out["drain"] = True
        drains.append((c[0], float(c[1])))
    corners = list(area.minimum_rotated_rectangle.exterior.coords)[:4]
    if len(corners) < 4:
        return out
    diag = max(math.dist(a, b) for a in corners for b in corners)
    diagonals = (LineString([corners[0], corners[2]]), LineString([corners[1], corners[3]]))
    on = set()
    falls = False
    for s in segs:
        if s.dot or not near.contains(s.geom):
            continue
        arc = s.stroke.arc if s.curve else None
        if arc and QUADRANT_SWEEP_DEG[0] <= _sweep(arc) <= QUADRANT_SWEEP_DEG[1] \
                and float(arc.get("radius") or 0.0) >= QUADRANT_MIN_R_M:
            out["quadrant"] = True
        elif not s.curve and len(s.pts) == 2 and s.geom.length >= DIAGONAL_MIN_SHARE * diag:
            # a tray's fall line: on a diagonal of the piece's box (real10's trays: from the corner drain towards the
            # opposite corner, 0.54 of a 1.06 m diagonal)
            for k, line in enumerate(diagonals):
                if all(line.distance(Point(q)) <= DIAGONAL_OFF_M for q in s.pts):
                    on.add(k)
                    # 30 Nov 2026 (B8 b): a fall line ends at the drain (a bath screen's line does not)
                    if any(math.dist(q, dc) <= max(FALLS_REACH_M, FALLS_REACH_R * dr) for q in s.pts
                           for dc, dr in drains):
                        falls = True
    if len(on) == 1:
        out["diagonal"] = True
    elif len(on) == 2:
        out["cross"] = True          # both diagonals: a shaft's or a void's cross, never a tray
        # an X whose crossing is the drain: the falls of a tray to its centre drain
        cx = sum(p[0] for p in corners) / 4.0
        cy = sum(p[1] for p in corners) / 4.0
        if any(math.dist((cx, cy), dc) <= max(FALLS_REACH_M, FALLS_REACH_R * dr) for dc, dr in drains):
            falls = True
    if falls:
        out["falls"] = True
    return out


def fixture_parts(segs: list[Seg]) -> list[dict]:
    """The closed sub-outlines a cluster's strokes draw of a fixture's size (``PART_SIZE_M`` each side: a basin, a WC
    bowl, a tray, a bath; ``polygonize`` of its lines per layer, a ring's outer boundary), largest first: ``{"center",
    "size": [long, short], "rotation_deg" (the long side), "signs": fixture_signs + 'curved'}`` in page metres
    (pure)."""
    by_layer: dict = {}
    for s in segs:
        if not s.dot and s.geom is not None and s.geom.length > 0:
            by_layer.setdefault(str(s.stroke.layer or ""), []).append(s.geom)
    # a fixture's outline is drawn on one layer: each layer's strokes alone (an axis or a dimension line across a tub
    # would cut its ring, real10's 'Banyo'), then all of them
    groups = [g for g in by_layer.values() if len(g) >= 3]
    if len(by_layer) > 1:
        groups.append([x for g in by_layer.values() for x in g])
    faces = []
    for lines in groups:
        try:
            # the ends of an arc's flattened points and of the lines it joins differ by float noise: snapped to
            # PART_SNAP_M so the rings close; a ring's outer boundary is the piece (its inner outline a face of its own)
            snapped = [g for g in (shapely.set_precision(x, PART_SNAP_M) for x in lines) if not g.is_empty]
            faces += [ext for f in polygonize(unary_union(snapped)) for ext in [Polygon(f.exterior)]
                      if ext.area >= PART_SIZE_M[0] ** 2]
        except Exception:  # noqa: BLE001 - a degenerate stroke set: no parts
            continue
    out = []
    for f in sorted(faces, key=lambda g: -g.area):
        mrr = f.minimum_rotated_rectangle
        cs = list(mrr.exterior.coords)[:4]
        if len(cs) < 4:
            continue
        a, b = math.dist(cs[0], cs[1]), math.dist(cs[1], cs[2])
        long_, short = max(a, b), min(a, b)
        if not (PART_SIZE_M[0] <= short and long_ <= PART_SIZE_M[1]):
            continue
        p, q = (cs[0], cs[1]) if a >= b else (cs[1], cs[2])
        rot = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])) % 180.0
        c = mrr.centroid
        if any(math.dist((c.x, c.y), tuple(x["center"])) <= 0.05 and abs(x["size"][0] - long_) <= 0.05
               for x in out):
            continue
        signs = fixture_signs(segs, f)
        if _curved(segs, f):
            signs["curved"] = True          # 5a3: a basin's oval, a WC's bowl, a tub's rounded ends
        out.append({"center": [round(c.x, 4), round(c.y, 4)], "size": [round(long_, 3), round(short, 3)],
                    "rotation_deg": round(rot, 2), "signs": signs})
        if len(out) >= PARTS_MAX:
            break
    return out


def _curved(segs: list[Seg], face: Polygon) -> bool:
    """At least ``CURVED_SHARE`` of the face's boundary is drawn by arcs (not full circles) (pure)."""
    ring = face.exterior
    if ring.length <= 0:
        return False
    on = sum(s.geom.length for s in segs if s.curve and not s.dot and _full_circle(s) is None
             and s.geom is not None and ring.buffer(0.01).contains(s.geom))
    return on >= CURVED_SHARE * ring.length


def _leg_front(poly: Polygon, leg_polys: list, leg_fronts: list) -> Optional[float]:
    """The front of the counter leg that holds most of ``poly`` (None without one)."""
    best = None
    for lp, front in zip(leg_polys, leg_fronts):
        share = poly.intersection(lp).area
        if share > 0 and (best is None or share > best[0]):
            best = (share, front)
    return best[1] if best else None


def _kitchen_block(s: Seg) -> bool:
    """A stroke of a kitchen appliance block (hob, sink, fridge, dishwasher, base cabinet) by its name."""
    return bool(_appliance_type(s, True)) or any(keyword_type(n) == "kitchen_counter"
                                                for n in (s.stroke.block or "").split("/") if n)


def _kitchen_near(geom, segs: list[Seg]) -> bool:
    """A kitchen appliance block within ``KITCHEN_NEAR_M`` of ``geom`` (page metres). Local on purpose: a whole flat
    re-read at once holds the kitchen blocks, but the vanity in its bathroom is no counter."""
    near = geom.buffer(KITCHEN_NEAR_M)
    return any(_kitchen_block(s) and near.intersects(s.geom) for s in segs)


def _counter_runs(keep: list[Seg], ctx: "_Ctx", walls: list, openings: list, raster: bool, notes: list,
                  containers: Optional[set] = None
                  ) -> tuple[list[FurnitureItem], list[Polygon], list[Optional[float]], set]:
    """Counter runs among the loose strokes of a re-read cluster (Milestone 12, real03: every counter is drawn in the
    flat block itself): a closed outline of loose strokes joined end to end (``contours``) along wall faces
    (``counter_legs``), or an open front line running between wall faces (``counter_rule``), with two legs or a
    kitchen appliance block near it. Returns (counter items, leg polygons, leg fronts, ids of the used segments)."""
    containers = _containers(keep, containers)
    loose = [s for s in keep if _is_loose(s.stroke, containers)]
    to_f, from_f = _frame(ctx.theta)
    faces = _wall_faces(walls, openings, to_f)
    items: list[FurnitureItem] = []
    polys: list[Polygon] = []
    fronts: list[Optional[float]] = []
    used: set = set()

    def add_leg(leg: dict, note: str, area: Optional[Polygon] = None) -> None:
        item = _counter_item(leg, walls, ctx, raster)
        item.evidence["note"] = note
        if area is not None:
            # 28 Nov 2026 (WET2-1): a shower tray drawn as a closed outline with its drain reads as a counter leg here;
            # its quadrant, diagonal and drain go with the piece (the wet-room rule decides in the room)
            fs = fixture_signs(list(leg["segs"]) + [x for x in keep if area.buffer(0.05).intersects(x.geom)], area)
            if fs:
                item.details["fixture_signs"] = fs
        items.append(item)
        x0, y0, x1, y1 = leg["rect_f"]
        polys.append(Polygon([from_f(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]))
        fronts.append(item.front_deg)

    for poly, members in sorted(contours(loose), key=lambda pm: (-pm[0].area, sorted(pm[1]))):
        segs = [loose[i] for i in members]
        if poly.area < 0.3 or any(id(s) in used for s in segs):
            continue
        # 26 Oct 2026 (module docstring): an outline drawn by more than four lines is a counter run only when a sink's
        # drain or a hob's burners are drawn inside it (real06's kitchen run: one 3.99 x 2.40 m outline of LINEs with
        # its sink and hob circles stayed an unknown box that "fits no size-table type").
        signs = kitchen_signs(keep, poly)
        if len({s.stroke.id for s in segs}) > 4 and not signs:
            continue
        found = counter_legs(Polygon([to_f(p) for p in poly.exterior.coords]).buffer(0), faces, REREAD_COUNTER_COVER,
                             short_corner=True)
        if found is None or not (len(found[0]) >= 2 or signs or _kitchen_near(poly, keep)):
            continue
        for lg in found[0]:
            add_leg({"rect_f": lg["rect"], "front_f": lg["front_f"], "segs": segs, "length": lg["length"],
                     "depth": lg["depth"]}, "kitchen counter run drawn as one outline along the walls (M12 re-read)",
                    poly)
        for (x0, y0, x1, y1) in found[1]:
            notes.append(f"counter outline {segs[0].stroke.id}: a free block {x1 - x0:.2f} x {y1 - y0:.2f} m left "
                         f"to the re-read")
        used.update(id(s) for s in segs)
        notes.append(f"counter outline {segs[0].stroke.id}: {len(found[0])} legs (M12 re-read)")
    by_stroke: dict[str, list[Seg]] = {}
    for s in loose:
        if id(s) not in used and s.stroke.kind == "polyline" and not s.curve:
            by_stroke.setdefault(s.stroke.id, []).append(s)
    for sid in sorted(by_stroke):
        segs = by_stroke[sid]
        if len(segs) < 2:
            continue
        legs = counter_rule(Cluster(segs), walls, openings, ctx.theta, loose_in_blocks=True)
        # 26 Oct 2026 (module docstring): two legs count only when they meet at a corner (an L or a U), else a sink,
        # hob or kitchen block must be drawn on or near the run (``counter_run_evidence``)
        if not legs or counter_run_evidence(legs, keep, ctx.theta) is None:
            continue
        for leg in legs:
            add_leg(leg, "kitchen counter: its front line runs between wall faces (M12 re-read)")
        used.update(id(s) for s in segs)
        notes.append(f"counter front line {sid}: {len(legs)} legs (M12 re-read)")
    return items, polys, fronts, used


def reread(cl: Cluster, ctx: "_Ctx", table: dict, walls: list, openings: list, wall_polys: list, texts,
           notes: list, raster: bool = False, why: str = "", containers: Optional[set] = None) -> dict:
    """The deeper re-read of an untyped cluster: ``{"items": [FurnitureItem], "symbols": [symbol records]}``.

    1. Strokes on non-furniture layers leave the cluster (``split_symbol_strokes``); their groups >= 0.20 m are
       symbols (a room-number tag by its shape, a door layer group with an arc a ``door_arc``).
    2. Counter runs drawn as loose outlines or front lines along the walls (``_counter_runs``).
    3. The rest is split by block instance and connected stroke group (``object_groups``). Each part: details
       (< 0.20 m) and lines are dropped; a room-number tag, a north arrow or a lone door swing is a symbol; a door
       swing on a part (a fridge drawn with its door) is a symbol and the part goes on without it (``details["door"]``);
       the stair rule; a bowl with a drain in a counter leg or beside a kitchen block is the kitchen sink; another part
       >= 60 % inside a counter leg is a detail of it (a dishwasher front); a block name (``_block_item``, its L
       outline kept); loose strokes drawn as a table with chairs around it (``split_table_chairs``); what is left is an
       ``unknown`` piece (``details["reread"]``, ``l_outline``/``l_front``, ``drain``, ``door``: the reading step's
       context rules and the core's extra question use them).

    Fix round after P6b (module docstring): a structure group thinner than ``LINE_DETAIL_M`` (a line: a wall's end
    or face drawn on a concrete layer) is dropped, not kept as a column; ``notes`` names its strokes.
    """
    keep, removed = split_symbol_strokes(cl.segs)
    jambs = opening_jambs(openings)
    symbols: list[dict] = []
    columns: list[FurnitureItem] = []
    dropped = 0
    struct_lines: list[str] = []
    for kind in sorted(removed):
        for g in sorted(clusters_of(removed[kind], CLUSTER_M), key=lambda c: c.stroke_ids()[0]):
            if max(g.size(ctx.theta)) < DETAIL_M:
                dropped += 1
                continue
            k = kind
            layers = sorted({re.split(r"[$|]", s.stroke.layer or "")[-1] for s in g.segs})
            why_k = (f"drawn on the {', '.join(repr(x) for x in layers[:3])} layer(s) inside a furniture cluster: "
                     f"{kind}, not furniture")
            if kind == "structure" and short_side(g.segs) < LINE_DETAIL_M:
                # Fix round after P6b (module docstring): a line on a structure layer is no column (real03's
                # shear-wall end lines, 0.85 x 0.00 m "columns").
                struct_lines.extend(g.stroke_ids())
                continue
            if kind == "structure":
                # A column stands in the room: a not-built piece (an obstacle for the layout), not a symbol.
                gfp = footprint([p for s in g.segs for p in s.pts], ctx.theta)
                columns.append(_unknown(g, gfp, ctx, raster, why_k, {
                    "not_furniture": {"as": NOT_FURNITURE_AS[kind], "reason": why_k, "by": "layer"},
                    "reread": why or "cluster"}))
                continue
            if kind == "door":
                k = "door_arc" if any(s.curve and s.stroke.arc for s in g.segs) else "other"
            elif kind in NOT_FURNITURE_AS:
                k = "other"                 # decor strokes inside a piece's cluster (accessories, tile hatches)
            sign = room_number_sign(g.segs, texts)
            if sign:
                k, why_k = "room_number", sign
            symbols.append(symbol_record(g.segs, k, why_k, ctx, raster))
    items, leg_polys, leg_fronts, used = _counter_runs(keep, ctx, walls, openings, raster, notes, containers)
    items.extend(columns)
    rest = [s for s in keep if id(s) not in used]
    later: list[tuple[Cluster, Optional[str]]] = []
    for part in object_groups(rest, table, ctx.theta, containers):
        if max(part.size(ctx.theta)) < DETAIL_M or short_side(part.segs) < LINE_DETAIL_M:
            dropped += 1
            continue
        sign = room_number_sign(part.segs, texts)
        if sign:
            symbols.append(symbol_record(part.segs, "room_number", sign, ctx, raster))
            continue
        sign = north_arrow_sign(part.segs, texts)
        if sign:
            symbols.append(symbol_record(part.segs, "north_arrow", sign, ctx, raster))
            continue
        door_note = None
        swing = door_swing(part.segs, jambs)
        if swing is not None:
            symbols.append(symbol_record(swing[0], "door_arc", swing[2], ctx, raster))
            if not swing[1]:
                continue
            part = Cluster(swing[1], note=list(part.note))
            door_note = "drawn with a door swing (a cabinet or appliance door)"
            if max(part.size(ctx.theta)) < DETAIL_M:
                continue
        fp = footprint([p for s in part.segs for p in s.pts], ctx.theta)
        # 23 Nov 2026 (stairs round): a part up to a stair's length (STAIR_MAX_M, a straight flight of a storey)
        side = max(fp[1], fp[2])
        stair = stair_rule(part, ctx.theta) if side <= MAX_SIDE_M or (
            side <= STAIR_MAX_M and not numbered_stair(Polygon(fp[4]), texts)) else None
        if stair is not None:
            items.append(_stair_item(part, stair, fp, ctx, raster, notes))
            continue
        later.append((part, door_note))
    for part, door_note in later:
        lsh = l_shape(part, ctx.theta)
        fp = lsh["fp"] if lsh else footprint([p for s in part.segs for p in s.pts], ctx.theta)
        poly = Polygon(fp[4])
        in_leg = bool(leg_polys) and poly.area > 0 and max(poly.intersection(lp).area for lp in leg_polys) >= \
            DETAIL_INSIDE_LEG * poly.area
        named = keyword_type((_block_chain(part) or "").split("/")[-1])
        drain = _drain(part.segs)
        own = {id(s) for s in part.segs}
        if drain and named in (None, "sink_kitchen") and fits(table, "sink_kitchen", (fp[1], fp[2])) and (
                in_leg or _kitchen_near(poly, [s for s in keep if id(s) not in own])):
            front = _leg_front(poly, leg_polys, leg_fronts)
            items.append(_rule_item(part.segs, fp, "sink_kitchen", front, ctx, raster, table,
                                    "a bowl with its drain " + ("in a counter leg" if in_leg else "beside the "
                                                                "kitchen appliances") + " (M12 re-read)"))
            continue
        if in_leg and named in (None, "stove") and "hob" in kitchen_signs(part.segs) and \
                fits(table, "stove", (fp[1], fp[2])):
            # 26 Oct 2026 (module docstring): three or more burner circles in a counter leg are its hob
            items.append(_rule_item(part.segs, fp, "stove", _leg_front(poly, leg_polys, leg_fronts), ctx, raster,
                                    table, "a hob: burner circles in a counter leg (M12 re-read, 26 Oct 2026)"))
            continue
        if in_leg and named not in KITCHEN_APPLIANCES:
            dropped += 1                    # a dishwasher, drawers or a door front drawn in a counter leg
            continue
        item = _block_item(part, fp, ctx, raster, table, lsh, wall_polys, [])
        if item is not None and not fits(table, item.type, tuple(item.size)):
            item = None                     # a piece of a named block (a bed's pillow) is not the named piece
        if item is not None:
            if lsh:
                item.details.update(l_details(lsh))
            if door_note:
                item.evidence["note"] = "; ".join(x for x in (item.evidence.get("note"), door_note) if x)
            items.append(item)
            continue
        split = split_table_chairs(part, table, ctx.theta) if "block" not in part.note and not lsh else None
        if split is not None:
            items.extend(table_chair_items(split, ctx, raster, table))
            continue
        reason = "re-read part of an untyped cluster" + (f" ({why})" if why else "")
        details = dict({"reread": why or "cluster"}, **(l_details(lsh) if lsh else round_shape(part.segs)))
        if lsh:
            details["l_front"] = lsh["front_deg"]
        if drain:
            details["drain"] = True
        signs = kitchen_signs(part.segs)
        if signs:
            details["kitchen_signs"] = signs        # 26 Oct 2026: for the reading's kitchen-outline rule
        if door_note:
            details["door"] = True
            reason += f"; {door_note}"
        items.append(_unknown(part, fp, ctx, raster, reason, details))
    if dropped:
        notes.append(f"re-read of {cl.stroke_ids()[0]}: {dropped} details, lines or symbol strokes dropped")
    if struct_lines:
        notes.append(f"re-read of {cl.stroke_ids()[0]}: {len(struct_lines)} line(s) on a structure layer thinner than "
                     f"{LINE_DETAIL_M} m dropped, no column (a wall's end or face drawn on a concrete layer; fix round "
                     f"after P6b): {_short_ids(struct_lines)}")
    index: dict[str, list[Seg]] = {}
    for s in cl.segs:
        index.setdefault(s.stroke.id, []).append(s)
    for item in items:
        keys = copy_keys([s for sid in expand_ids(item.evidence.get("entity")) for s in index.get(sid, [])])
        if keys:
            item.details["copy_keys"] = keys
    return {"items": items, "symbols": symbols}
