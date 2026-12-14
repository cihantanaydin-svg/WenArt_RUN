"""Type inference for drawn pieces the documents leave unclear (docs/milestone11.md §6, CLAUDE.md furniture rules,
contract §17.2): an unknown footprint that holds other pieces is a rug or a group outline; one that matches a
type's size table, room and position rule gets that type, marked ``inferred``. Pure; owner: track B.

What: ``infer_types(building) -> [proposal]`` looks at every built drawn piece of type ``unknown``;
``apply_inferences(building, proposals) -> building`` returns a copy with them applied. A proposal is
``{"piece_id", "type", "reason", "confidence", "evidence": {...}, "front_deg"?: float, "build"?: false}``.

Why: CLAUDE.md (9 Oct 2026): "Footprint clear but type unclear -> the AI infers the type from size, room and
neighbours, marks it inferred and lists it in the report. It never stays an unexplained box." real02 had 56 built
unknown boxes (U17): rug and zone outlines read as one 13 m² piece (U9), pieces the two AI passes disagreed on.

How (deterministic; the agent may confirm or change the type later on the plan crop):

1. **Outline**: an unknown footprint whose polygon holds the centre of at least one other piece of its room is a rug
   or zone outline drawn around a group. The furniture schema has no rug type, so it is not built (``build:
   false``, proposal type ``rug``); the decor rules lay rugs under the groups (``decor.rugs_for_room``).
1b. **Detail**: an unknown footprint drawn >= 60 % inside a larger typed piece (a sink bowl in a counter leg) is a
   detail of that piece: not built (proposal type ``detail``).
2. **One type**: the types the footprint can be are those whose product size range fits it (size table, +15 %,
   either way), that the room type allows (``schemas.allowed_types``, plus stand-alone lamps, plants and side
   tables) and whose position rule holds (``schemas.ORIENTATION_RULES``: a back-to-wall type has a side on a wall;
   a free piece has a side on a wall or a group partner near). Exactly one -> that type (confidence 0.6).
1c. **Mark** (real03): an unknown footprint that fits no type and is smaller than ``MARK_SIDE_M`` both ways or
   thinner than ``MARK_THIN_M`` is a drawn mark (a tap, a valve, a threshold line): not built (type ``detail``).
3. **One named**: several fit, but exactly one of them was named by an AI pass (``type_candidates``) -> that type
   (confidence 0.55).
4. The front of an inferred type with a front: the side opposite the only side on a wall; a seat faces its nearest
   partner; else none (the builder's side, listed as assumed).

Nothing else is guessed: an unknown piece with no single answer stays unknown and is listed.

Milestone 13 (docs/milestone13.md §1.4, §3.0 K3, §5.2, §13.2; track T3; CLAUDE.md "an untyped drawn footprint is
typed by code first"): **code-first typing**, ``type_by_code(building, piece) -> {"type", "method": twin | level |
block | group_member, "evidence", "confidence"} | None``, runs before any AI typing (step 0 of ``infer_types``, so
the ingest's inference step and the completion get it; ``code_types`` applies it in rounds so a twin of a piece typed
by another level is typed too):

0a. **twin**: the same footprint (sizes within ``SAME_FOOTPRINT_M``, the mirrored centre within ``SAME_CENTRE_M``) in
    the room's twin (``rooms[].twin_of`` / ``twin_transform``, the ingest's mirror; a mirror about the rooms'
    midline when no transform is recorded) carries a type: that type, the mirrored front (``ingest.twins``).
0b. **level**: a typed drawn piece on another level whose footprint lies at the same plan position (polygons within
    ``SAME_FOOTPRINT_M``, mirrored or turned allowed): real04's bathtub f_L-1_056 types the ARC cluster f_L0_043 one
    level up; the front is copied.
0c. **block**: a word of the piece's block name (``evidence[].block``, ``type_raw``; ``groups.yaml`` ``block_words``,
    folded to ASCII: YATAK, masa, klozet, evye ...) names exactly one type whose product range fits the footprint
    (``sizes.fits``, ``BLOCK_SIZE_TOL``) and that the room may hold.
0d. **group_member**: the room's drawn groups miss a member (``groups.group_members``: "shower|bathtub" of a bath
    set, the nightstands of a bed, the chairs of a table, the fridge of a run) or the room kind misses its anchor
    (``program.room_kind``: a bedroom without a bed) and exactly one of those types fits the footprint (the nearest
    product when two alternatives of one role fit): that type.

Every proposal carries ``type_method`` (the method), ``inferred: true`` with the evidence (the source piece or
block, the rule, the confidence: twin / level ``CONF_TWIN``, block ``CONF_BLOCK``, group member ``CONF_GROUP``). The
AI types the rest (the existing path). ``apply_code_types(building, proposal=False)`` applies the proposals and
returns the new building with them; ``proposal=True`` (the completion path, after the locked source was written)
records a ``type_proposal`` with ``drawn_type`` and keeps the footprint and status, as ``locked.check`` requires.

Fix round after P4a (17 Oct 2026; pod P4a, real02). What: a **group member** type (rule 0d) is given only when the
group that misses it really takes the piece in: the piece typed on a copy of the building must lower that type's
count in the room's missing lists (``groups.group_members`` and the unbuilt drawn groups), i.e. it stands within
the role's reach of that group's anchor and no other anchor is nearer (``_adopted``); else code leaves it to the AI
(the plan crop). The room kind's missing anchor ("the bedroom misses its bed") is kept as it was. Why: the rule
ignored where the footprint stands, so every small square of a room was "the only missing member" of the same
group: P4a typed 7 coffee tables in each basement salon (the group named in the reason, seating.2 of the 1.30 m
"sofa" f_L-1_061, never took any of them: they joined the corner sofa's group or none, so the coffee table stayed
missing for every later footprint), 2-3 in each L1 play room. The check is made from the building on every call,
so it holds across the reading's code passes, ``infer_types`` and the completion; two nightstands of one bed or the
chairs of one table are still typed one by one (each lowers the count).

- **Nightstand symbols** (``nightstand_symbols``, run first in ``infer_types``): a drawn ``floor_lamp`` or
  ``side_table`` of a nightstand's size (``plausibility.size_range("nightstand")``) standing at a drawn bed's head
  end, beside the bed (from inside a bed block that holds it up to ``groups.yaml`` ``nightstand_gap`` outside the
  bed's long side), with no nightstand on that side yet, is that bed's nightstand: type ``nightstand``, the bed's
  front, ``inferred`` with the reason and ``adjusted_by_ai`` (``by: code``, ``drawn_type`` and the drawn footprint and
  front kept, the plan crop of the reading's question as evidence when the piece has one). Why: real02's YATAK blocks
  draw a nightstand with a table lamp on each side of the bed; both VLMs read the round lamp and answered
  ``floor_lamp``, the lamps then held the nightstand places and r_L0_e_yatak_odasi and _2 got no nightstand.

Fix round after P4b (17 Oct 2026; pod P4b, real03). What: ``chaise_sides(building)`` proposes the chaise side of a
built drawn ``sofa_corner`` that carries no L from the drawing (no ``shape`` and no ``chaise_side``: typed by code,
not by the reading's L-outline rule) when a drawn coffee table of its room reaches into its footprint box: the side
whose chaise (``schemas.l_parts``, default seat depth and chaise width, in the piece's front frame) leaves the table
free while the other side's chaise covers it; nothing when both or neither do. ``apply_chaise_sides`` writes
``shape: L``, ``chaise_side``, ``chaise_depth`` and ``inferred`` with the evidence (rule ``CHAISE_RULE``, the table
ids); the completion runs it (``complete.complete_building``). Why: real03's f_L0_190 was typed by the group-member
rule and lost the drawn L; the fit took a right-chaise model and the chaise covered the drawn coffee table f_L0_191
(the agent could not fix it in 3 rounds). The pin: f_L0_190 left, f_L0_196 right (its table already sits in the open
corner of a right chaise). The drawing's own L (the ingest's ``l_outline``) always wins; this is the fallback when
the documents are silent.

Fix round after P5 (22 Oct 2026; pod P5, real04; user decisions of 22 Oct 2026). What:

- **The group-member rule waits for an untyped L outline** (``_l_outline_waits``): while an untyped drawn piece of the
  room carries the reader's L-outline note on its vector evidence (``L_OUTLINE_NOTE``; the reading's context rule
  will make it the corner sofa), the room does not "miss its seating anchor". The reading now types the drawn L
  corner sofas before the first code typing (``reading.corner_sofa_pass``), so this guard is for the other callers.
- **A seating partner only at its role's place** (``ROLE_PLACES``): the group-member rule gives ``table_coffee`` only to
  a footprint in front of a seating anchor (gap from the front edge to its near side within ``COFFEE_ZONE_GAP_M``,
  centre in the anchor's front-width band; for a corner sofa also its open corner, at most ``COFFEE_IN_BODY`` of it
  inside the drawn L; an anchor without a front is tried on both long sides) and ``tv_unit`` only to one on a wall,
  outside every sofa's box, at least ``TV_MIN_M`` in front of an anchor within ``TV_FACING_DEG``
  (``coffee_zone_anchor``, ``tv_place_anchor``). A footprint that fits such a role by size but stands elsewhere is
  left to the plan crop (AI), unless another role it fits stands where it should. Why: P5 typed the 1.30 x 0.63 m outline f_L-1_061 in the open
  corner of the corner sofa f_L-1_053 as "the living room's missing sofa" (the L was still an untyped box), then the
  0.59 m lamp symbols f_L-1_063/065 by the window as that phantom's coffee tables; real02 the same. On the run
  buildings in the reading's first-pass state: f_L-1_061/062 are no sofas and f_L-1_063/065 no coffee tables on
  real02 and real04, f_L1_033/035 (behind the oyun sofas) are no TV units (the AI passes said bench / sideboard);
  real03's f_L0_191/197 (the tables of the code-typed corner sofas) and real01's 9 group-member typings are unchanged.
- **Corner tables** (``corner_tables``, run in ``infer_types``; user decision (1) of 22 Oct 2026, CLAUDE.md "code may
  retype a drawn piece the vision models typed when its size, room and neighbours clearly say otherwise"): a drawn
  sofa / armchair / ottoman / chaise typed by the AI passes or the group-member rule (never by a block name or a
  reading rule) of a coffee table's size, standing in the open corner of a drawn L corner sofa of its room, is that
  sofa's coffee table: ``type_method: inferred``, ``adjusted_by_ai`` (``by: code``, ``rule: corner_table``, the reason,
  the changed type) with ``drawn_type`` and the plan crop of its question (``_apply_nightstand``). Run buildings:
  real04 f_L-1_061/062, real02 f_L-1_062.
- The nightstand symbols of the fix round after P4a are approved by the same user decision; their label already holds
  ``by: code``, ``drawn_type`` and the plan crop.

Fix round after P5 (22 Oct 2026), review:

- **An agreed ottoman stays an ottoman** (``CORNER_OTTOMAN_FROM``): ``corner_tables`` retypes a drawn ottoman only when
  the AI passes did not agree on it (the group-member rule or the tie-break / size inference typed it). An ottoman in
  a corner sofa's open corner is a normal design (``plausibility.EXTRA_EXEMPT`` allows it in front of a
  ``sofa_corner``), so the size, room and neighbours do not clearly say otherwise; every P5 case was a 'sofa'.
- **A second code correction keeps the first one's record** (``merge_code_label``, used by ``_apply_nightstand`` and
  ``generic.reading._code_label``): an earlier code record is merged, not replaced: the reasons joined, the earliest
  value of every changed field kept, ``rules`` listing every rule (``rule`` = the latest, as ``fit`` labels do), the
  first plan crop kept. An agent's (or the solver's) record stays under ``previous`` as ``edit_ops._label`` keeps it.
  Why: a desk whose short-side AI front ``long_side_fronts`` turned lost that record when ``desk_chairs`` split it, and
  a nightstand retype after a front correction recorded the corrected front as the drawn one.

Fix round after P6a (22-23 Oct 2026; pod P6a, real04; the decor track's ask on the look lens' minor "two drawn floor
lamps overlap"). What: **duplicate symbols** (``duplicate_symbols``, run in ``infer_types``): two built drawn pieces
of one free-standing type that never shares its floor (``DUPLICATE_SYMBOL_TYPES``: a floor lamp) in
one room whose footprints overlap by at least ``DUPLICATE_SYMBOL_SHARE`` of the smaller one are one piece drawn
twice: the larger stays (the first id on a tie), the other is not built (``build: false``, ``inferred_as: detail``,
``not_built_reason``) and labelled ``adjusted_by_ai`` by code (``rule`` ``DUPLICATE_SYMBOL_RULE``, ``not_furniture:
duplicate_symbol``, ``duplicate_of``, ``drawn_*`` kept, the plan crop of its own question as evidence). Seats (two
chairs at a table's corner overlap by design: real03's 8 %, real04's 18 %), tables, runs and every other type keep
the old rule. Why: real04's basement salons hold two pairs of overlapping lamp symbols each (f_L-1_059 / 060 and
f_L-1_063 / 064, mirrored f_L-1_057 / 058 and f_L-1_065 / 066: 17-33 % of the smaller inside the other, two lamp
blocks of different sizes typed floor_lamp by both AI passes); every render showed two lamps standing in each other
(four lamps in each salon). The reading types them, so the rule runs where the inference runs (``reading.infer`` and
``pipeline._infer_types``) and never on an AI piece.

Fix round after P6a (23 Oct 2026), review: the rule holds the floor lamp only (the measured case; potted plants
are drawn as overlapping corner groups: 0.60 / 0.45 / 0.40 m canopies 0.45 m apart are three plants, not one), and
a piece without the plan crop of its own question (``_crop_of``: a block-named symbol had none) is never left out.
Real04's four duplicate lamps (P6a) and real02's two keep their crops and their verdict.

Reading fixes of 26 Oct 2026 (user: "fix should be general, it is not a fix for real06, it must be a fix for the
project"; real06 is the test case, tests/test_reading_sense_20261026.py). What:

- **One block, one type** (``_same_block_type``, code method ``same_block`` after ``level``, in ``CODE_TYPE_METHODS``
  and the schema): an untyped drawn piece with the same footprint (``SAME_FOOTPRINT_M``) and the same block
  (``block_signature`` / ``same_block``: the block names, or the same stroke kinds with counts within
  ``SAME_BLOCK_COUNT_TOL``, and the same shape) as typed drawn pieces anywhere in the project, all of one type, gets
  that type (the twin / other-level rules extended to every room and level). Why: real06 draws one armchair block
  in the salon (typed armchair) and again in the master bedroom upstairs (f_L1_020: "the bedroom's missing wardrobe").
  real01: the second sofa (the reference's F15, "the same block as F14") and the second bed's nightstands.
- **A wall type typed by code needs its back on a wall** (``placeable``, ``back_wall_side``, ``side_on_wall``; used by
  the group-member rule, the size inference and the reading's tie-break): a type whose back stands on a wall
  (``needs_wall``: wardrobe, bookcase, dresser, sideboard, TV unit, kitchen run, bed ...) needs a side of the drawn
  footprint with ``WALL_BACK_SHARE`` of it within ``WALL_BACK_M`` of the room outline and parallel to it within
  ``WALL_BACK_DEG``; else the next type. A round piece is never a chair (``ROUND_NEVER``). Why: real06's f_L1_020
  (0.92 x 0.77 m at 60.5 deg) became a wardrobe standing diagonal in the room.
- **A round table ringed by seats** (``ringed_tables``, in ``infer_types``; CLAUDE.md "code may retype a drawn piece
  the vision models typed when its size, room and neighbours clearly say otherwise"): a drawn round lamp, side table,
  chair, ottoman or plant of a coffee table's size with at least ``RING_SEATS_MIN`` seats of its room around it
  (within ``RING_REACH_M``, facing it when they have a front, no gap of ``RING_OPEN_DEG`` between their bearings) is
  their coffee table: ``adjusted_by_ai`` by code with ``drawn_type`` and the plan crop. Why: real06's f_L0_028 (0.66 m,
  "floor lamp" by both passes) stands in the middle of four armchairs.

Furniture name texts of 26 Oct 2026 (the auditor Argus, source ledger check A6; ``wenart.furniture.names``; user:
"fix should be general"; real06 is the test case, tests/test_name_texts_20261026.py). What:

- **A name text types the footprint it names** (code method ``name_text``, after ``block`` in ``CODE_TYPE_METHODS``;
  ``_name_text``): an untyped drawn footprint with a furniture name text of the plan (``building["furniture_texts"]``,
  recorded by the reading) on it or within ``names.NAME_NEAR_M``, when the text names this piece (of the drawn pieces
  whose size fits the named type, it is the nearest: ``names.named_piece``), the type fits the size
  (``names.NAME_SIZE_TOL``, the block name's tolerance), the room may hold it and a wall type has a side on a wall
  (``_name_choice``); the nearer text wins. The evidence names the text (entity id, value, position). A text that is
  not used says why (``name_text_note``: the reading puts it in the piece's review entry).
- **A name text corrects an AI type** (``name_text_retypes``, in ``infer_types`` before the other retype rules;
  proposal method ``NAME_RETYPE_METHOD``, the piece's ``type_method`` becomes ``name_text``): a drawn piece typed by the
  AI passes or a weak code guess (``names.RETYPE_FROM``) with a name text of another type written on it (within
  ``names.NAME_RETYPE_M``) takes the named type when it fits the size and the room: ``adjusted_by_ai`` by code with
  ``drawn_type`` and the plan crop (``_apply_nightstand``). A block-named piece or one a reading rule typed is never
  changed.

- **A zone label types the anchor of its zone** (code method ``zone_label``, after ``name_text``; ``_zone_label_type``):
  a second label of a room naming a zone of another kind (``building["zone_labels"]``, ``names.zone_records``:
  "YEMEK BÖLÜMÜ" in a salon, Essbereich, salle à manger, zona pranzo, comedor) gives the zone's anchor (the dining
  table) to the untyped drawn footprint of its zone nearest the label whose size fits it (``names.fits_with_partners``:
  a table drawn with its chairs counts, ``names.partner_margin``), when the zone has no anchor yet and the room holds
  it. The group-member rule never gives the room kind's anchor to a footprint in a zone of another kind.
- **The member the room misses, named by the AI passes** (``ai_named_members``, in ``infer_types`` before the size
  inference; proposal method ``AI_MEMBER_METHOD``, ``type_method: inferred``): an untyped drawn footprint whose room
  misses a member of its groups (``_group_wants``: a bathroom set's "shower|bathtub") and whose passes named that
  member as their answer or in their reason (``names.mentioned_types``: "likely a bathtub or shower") gets it; a type
  the room may not hold (a bunk bed in a bathroom) is ignored and said; a drawn size outside the type's ranges takes
  the nearest real product inside the drawn footprint (``product_inside``; ``adjusted_by_ai`` by code, ``drawn_*``
  kept, the plan crop), the reading's ``fix_fixed`` then checks it like any fixed piece. 27 Oct 2026
  (``fixture_seat``; user on real06 run 180412: "clashing sink and bath, also bath is not in proper place"): an outline
  outside the type's ranges is a misread or merged one (real06: the corner bath read with its screen and the vanity's
  edge and taps, 2.54 x 1.01 m at 161.5 deg around the basin), so neither its centre nor its box angle is the piece's:
  the product of a fixed type is seated in it (``_seated_member``: its back on a wall and along it, clear of the
  room's other drawn fixed pieces and the door swings, covering most of the outline, a corner counting more; its
  front away from its wall). Only when no such place exists are the centre and the rotation kept as before.
- **The wet room's untyped cluster** (``wet_cluster_members``, 28 Nov 2026, round 5a fix-up; real10's 'Duş' rooms
  L0-L6: one 2.45 x 1.40 m arc cluster over the whole fixture wall, its toilet and basin read on their own, the AI
  unsure, the shower never built): an untyped drawn footprint in a bathroom, shower room or WC whose room misses its
  shower or bath (``_group_wants``) is that member, seated in the part of the outline the room's typed fixtures leave
  free (``_seated_member``: back on a wall, clear of the other fixtures and the door swings, at least half on the
  outline); the shower first, the bath first where the room's label names one ('KÜVET', 'BANYO'); ``type_method``
  inferred, ``adjusted_by_ai`` by code with ``drawn_*`` kept and the plan crop. One piece per room.
- **A wardrobe run the room's program needs** (``_wardrobe_run_type``, method ``group_member`` after the group-member
  rule): in a dressing room (``program.room_kind`` ``dressing`` / ``program.dressing_room``: wardrobe runs along its
  walls) every untyped drawn footprint with its long side on a wall, a wardrobe run's length (the size table, +15 %)
  and a depth in ``WARDROBE_DEPTH_M`` is a wardrobe; in a room whose required group has a wardrobe anchor and none is
  built (a bedroom's storage) only its one such footprint. A depth outside the wardrobe's range is snapped to the
  product depth with the back kept on its wall (``snapped``: ``drawn_*`` kept, ``adjusted_by_ai`` by code, rule
  ``WARDROBE_RULE``); an AI answer of another type the room holds that fits the size leaves it to the plan crop (a
  "stair" answer never counts: stairs come from the drawing). real06's dressing room f_L1_014 / f_L1_015 (2.27 x 0.85
  m, the passes: unknown / stair) were unbuilt and the completion would have added new runs beside them.

Why: real06 L1 writes "*SIFONIYER" on f_L1_007 (two passes: dresser / desk; the tie-break took desk) and on f_L1_019,
and "çamaşır mak." on the empty square f_L1_021 (two passes: washbasin); none of them was read. Rule 2 of ``names``
(a name text with no drawn piece adds the piece) runs in the pipeline after the last typing. real06's salon holds the
label "YEMEK BÖLÜMÜ" on its round dining table f_L0_011 (1.69 m with four chairs inside the outline), which the
group-member rule made "the living room's corner sofa"; its bathrooms' corner baths f_L0_010 / f_L1_011 (2.42 x 0.98
m, pass 1 "likely a bathtub or shower", pass 2 "bunk_bed") stayed untyped and the bathrooms had no bath.
"""
from __future__ import annotations

import copy
import dataclasses
import logging
import math
import re
from typing import Optional

from shapely.geometry import Point

from wenart import geometry as G
from wenart import robust as RB
from wenart.furniture import groups as GR
from wenart.furniture import placer, plausibility as PL, schemas
from wenart.ingest import structure_type as ST  # noqa: E402  (G3 fix round, F3)
from wenart.drawn import keep_drawn

log = logging.getLogger(__name__)

# Milestone 13 (T3): code-first typing. 26 Oct 2026: same_block (one block drawn again elsewhere in the project) and
# name_text (a furniture name written as a text of the plan, ``wenart.furniture.names``).
NAME_TEXT_METHOD = "name_text"
NAME_RETYPE_METHOD = "name_text_retype"   # the proposal's method of rule 1b; the piece's type_method becomes name_text
ZONE_LABEL_METHOD = "zone_label"          # 26 Oct 2026: a zone label of the room ("YEMEK BÖLÜMÜ") names its anchor
AI_MEMBER_METHOD = "ai_member"            # 26 Oct 2026: ai_named_members' proposal method (type_method inferred)
AI_MEMBER_RULE = "furniture.infer.ai_named_members"
WET_CLUSTER_METHOD = "wet_cluster"        # 28 Nov 2026: wet_cluster_members' proposal method (type_method inferred)
WET_CLUSTER_RULE = "furniture.infer.wet_cluster_members"
WET_CLUSTER_ROOMS = ("bathroom", "shower", "wc", "toilet")
TUB_WORD_RE = re.compile(r"(?<![a-z])(?:kuvet|kuveti|bathtub|bath\s+tub|badewanne)(?![a-z])")   # never 'banyo'
WET_MOVE_MAX_M = 0.5              # CLAUDE.md: a fixed piece moves at most this from its drawn place
TUB_SHAPE = (1.4, 0.9)            # a sub-outline at least this long and at most this deep is a bath's, never a shower's
SHOWER_WORD_RE = re.compile(r"(?<![a-z])(?:dus|dusu|dusakabin|shower|dusche)(?![a-z])")
INFER_METHOD_VALUE = "inferred"           # the schema's type_method of a piece typed by inference
# 26 Oct 2026 (wardrobe runs, method group_member): a drawn wardrobe run is this deep (its doors drawn in front, a
# block drawn deeper than the product); a depth outside the wardrobe's range is snapped to the product depth.
WARDROBE_DEPTH_M = (0.55, 0.90)
WARDROBE_ROOM = "dressing"                # the room kind whose program is wardrobe runs (program.room_kind)
WARDROBE_RULE = "wardrobe_run"
CODE_TYPE_METHODS = ("twin", "level", "same_block", "block", NAME_TEXT_METHOD, ZONE_LABEL_METHOD, "group_member")
SAME_FOOTPRINT_M = 0.01          # the same footprint: sizes (and, on another level, the polygon) within 1 cm
SAME_CENTRE_M = 0.02             # a twin's mirrored centre within this (ingest.twins.TOL: the transform is rounded)
CONF_TWIN = 0.8
CONF_BLOCK = 0.7
CONF_GROUP = 0.6
BLOCK_SIZE_TOL = 0.40            # a block-named type must fit the footprint within this (a misread YATAK block is 27 % out)
CODE_ROUNDS = 3                  # chains: a twin of a piece typed by another level

# Fix round after P4a (module docstring): a drawn lamp or side table of a nightstand's size at a bed's head is the
# bed's nightstand (a nightstand with its table lamp drawn from above).
NIGHTSTAND_METHOD = "nightstand_symbol"
NIGHTSTAND_SYMBOL_TYPES = ("floor_lamp", "side_table")
CONF_NIGHTSTAND = 0.7
NIGHTSTAND_SIDE_IN_M = 0.05       # the symbol's outer side reaches at least this close to the bed's side line
RECOGNITION_CROP = "recognition/crops/{key}_ctx.png"     # the reading's plan crop of a question (reading.CROP_DIR)

# Fix round after P5 (module docstring): the group-member rule waits for an untyped L outline (the room's corner sofa
# to be) and gives a seating partner only at its role's place.
L_OUTLINE_NOTE = re.compile(r"\bL outline\b")      # symbols.l_shape's note on the piece's vector evidence
COFFEE_ZONE_GAP_M = (-0.05, 1.60)  # sofa front edge to the coffee table's near side (reading.COFFEE_FRONT_M, drawn)
COFFEE_IN_BODY = 0.2               # at most this share of a coffee table inside the corner sofa's L (reading's notch)
TV_MIN_M = 0.90                    # a TV unit stands at least this far in front of the sofa (reading.TV_DISTANCE_M)
TV_FACING_DEG = 45.0               # ... within this of the sofa's front direction
# Fix round after P5 (user decision of 22 Oct 2026): a seat drawn in a corner sofa's open corner is its coffee table.
CORNER_TABLE_METHOD = "corner_table"    # the proposal's method; the piece's type_method becomes "inferred"
CORNER_TABLE_RULE = "furniture.infer.corner_tables"
CORNER_TABLE_FROM = ("sofa", "armchair", "ottoman", "chaise")
CORNER_OTTOMAN_FROM = ("group_member", "inferred")   # review: an ottoman only when the passes did not agree on it
CORNER_IN_BOX = 0.4                # at least this share of the piece inside the corner sofa's box (reading's notch)
CONF_CORNER_TABLE = 0.7

# Fix round after P6a (module docstring): two overlapping drawn symbols of one free-standing type are one piece.
DUPLICATE_SYMBOL_METHOD = "duplicate_symbol"     # the proposal's method (the piece keeps its type_method)
DUPLICATE_SYMBOL_RULE = "furniture.infer.duplicate_symbols"
# fix round after P6a (23 Oct 2026), review: the floor lamp only, the one measured case (a corner group of drawn
# plants overlaps by design: 0.60 / 0.45 / 0.40 m canopies 0.45 m apart are three plants)
DUPLICATE_SYMBOL_TYPES = ("floor_lamp",)
DUPLICATE_SYMBOL_SHARE = 0.10      # at least this share of the smaller footprint lies in the larger one
CONF_DUPLICATE = 0.7

# 26 Oct 2026 (module docstring "Reading fixes of 26 Oct 2026"): a wall type typed by code needs its back on a wall;
# a round piece is never a chair; one block drawn again elsewhere gets one type; a round table ringed by seats.
WALL_BACK_M = 0.10                # a side this close to the room outline ...
WALL_BACK_DEG = 5.0               # ... parallel to the nearest outline segment within this ...
WALL_BACK_SHARE = 0.6             # ... along at least this share of its length can be a wall type's back
ROUND_NEVER = ("chair",)          # user, 26 Oct 2026: "round shapes are never chairs"
SAME_BLOCK_METHOD = "same_block"
BLOCK_VOTE_RANK = {"block_name": 4, "name_text": 4, "zone_label": 4, "block": 3, "ai_two_pass": 2, "rule": 2}
# 27 Nov 2026 (R21): the strength of a copy's type in the one-block vote; 28 Nov 2026 (round 5a fix-up, BLOCK-2): a
# drawn zone label counts with a name text, and a type copied from another piece (a storey's, a twin's, another copy of
# the block's) is no vote of its own: only the copies typed from their own evidence vote
DERIVED_METHODS = ("level", "twin", "same_block")
SAME_BLOCK_MIN_STROKES = 4        # a stroke pattern of fewer strokes says nothing (a plain box)
SAME_BLOCK_COUNT_TOL = 0.02       # the strokes of each kind agree within this share (real06's two copies of its
                                  # 0.92 x 0.77 m armchair block hold 301 and 306 lines: a few loose strokes joined)
RING_TABLE_METHOD = "ringed_table"
RING_TABLE_RULE = "furniture.infer.ringed_tables"
RING_TABLE_FROM = ("floor_lamp", "side_table", "chair", "ottoman", "potted_plant")
RING_SEATS = ("armchair", "sofa", "sofa_corner", "chaise", "chair", "ottoman", "bench")
RING_SEATS_MIN = 3                # at least this many seats stand around the round piece ...
RING_REACH_M = 0.8                # ... each within this of it ...
RING_FACING_DEG = 60.0            # ... facing it within this when it has a front ...
RING_OPEN_DEG = 180.0             # ... and no gap between their bearings as wide as this (it is surrounded)
CONF_RING = 0.7

OUTLINE_TYPE = "rug"              # what an outline holding other pieces is (a decor type, not a furniture type)
WALL_SIDE_M = 0.10                # a side this close to the room outline stands on a wall
CONF_ONE = 0.6
CONF_NAMED = 0.55
CONF_OUTLINE = 0.7
SKIP_TYPES = ("stair", "unknown", "wall_cabinet")


OUTLINE_MIN_M2 = 1.0              # an outline (rug, zone) is at least this large ...
HELD_INSIDE = 0.5                 # ... and holds >= half of each smaller piece it is drawn around


def outline_holds(poly, mates: list[dict]) -> list[str]:
    """Ids of the pieces an outline ``poly`` is drawn around: smaller pieces whose centre lies in it with at least
    ``HELD_INSIDE`` of their area (none when the outline is smaller than ``OUTLINE_MIN_M2``). 27 Oct 2026: a small
    mark (``small_mark``: a cushion or pillow symbol) is a detail of the outline, never a piece it is drawn around
    (real06's salon: two drawn sofas holding their cushion marks were "rug outlines")."""
    if poly.area < OUTLINE_MIN_M2:
        return []
    out = []
    for f in mates:
        if small_mark(f):
            continue
        try:
            other = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if other.area >= poly.area or not poly.contains(Point(f["footprint"]["center"])):
            continue
        if other.intersection(poly).area >= HELD_INSIDE * other.area:
            out.append(f["id"])
    return sorted(out)


DETAIL_TYPE = "detail"            # a drawn part inside a typed piece (not a furniture type: not built)
# real03 (10 Oct 2026): a symbol smaller than this both ways (a tap, a valve) or thinner than MARK_THIN_M (a
# threshold, a shelf line) that fits no type is a drawn mark, not a piece: not built (rule 1c).
MARK_SIDE_M = 0.30
MARK_THIN_M = 0.20
DETAIL_INSIDE = 0.6


def _host_of(poly, mates: list[dict]) -> Optional[dict]:
    """The built, typed (larger) piece that holds >= ``DETAIL_INSIDE`` of ``poly`` (real02: the sink bowls inside
    the counter legs, typed bar stools by one AI pass), else None."""
    for f in mates:
        if f.get("type") in ("unknown", "stair") or f.get("build") is False:
            continue
        try:
            other = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if other.area > poly.area and poly.intersection(other).area >= DETAIL_INSIDE * poly.area:
            return f
    return None


def small_mark(piece: dict) -> bool:
    """A drawn piece smaller than ``MARK_SIDE_M`` both ways (a cushion or pillow symbol, a tap, a plant mark): never a
    piece an outline is drawn around (27 Oct 2026, module docstring)."""
    try:
        return max(float(v) for v in piece["footprint"]["size"][:2]) < MARK_SIDE_M
    except (KeyError, TypeError, ValueError):
        return False


CUSHION_HOST_FACTOR = 4.0         # a drawn outline at least this many times a small mark's area holds it as a detail


def drawn_host_of(item: dict, poly, mates: list[dict]) -> Optional[dict]:
    """27 Oct 2026 (pod run 224516, real06's salon: the cushion marks of two drawn sofas were typed potted plants and
    made the sofas "rug outlines"): the drawn piece (typed or not, built or not, not a rug) that holds at least
    ``DETAIL_INSIDE`` of the small mark ``item`` (``small_mark``) and is ``CUSHION_HOST_FACTOR`` times its area or more:
    the mark is a detail drawn on it (a cushion, a pillow), not a piece; else None."""
    if not small_mark(item):
        return None
    for f in mates:
        if f.get("source") != "from_documents" or f.get("type") in ("stair", OUTLINE_TYPE) or small_mark(f):
            continue
        try:
            other = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if other.area >= CUSHION_HOST_FACTOR * poly.area and poly.intersection(other).area >= DETAIL_INSIDE * poly.area:
            return f
    return None


def _rooms(building: dict) -> dict[str, dict]:
    return {r["id"]: r for r in building.get("rooms") or [] if len(r.get("polygon") or []) >= 3}


def _sides(poly) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    c = list(poly.exterior.coords)
    return [(c[i], c[i + 1]) for i in range(len(c) - 1)]


def _wall_sides(piece: placer.Piece, ring) -> list[int]:
    """Indices of the footprint's sides (local order: front, right, back, left) within ``WALL_SIDE_M`` of the room
    outline along most of their length."""
    out = []
    for k, (a, b) in enumerate(_sides(piece.polygon())):
        pts = [((a[0] * (1 - t) + b[0] * t), (a[1] * (1 - t) + b[1] * t)) for t in (0.2, 0.5, 0.8)]
        if all(ring.distance(Point(p)) <= WALL_SIDE_M for p in pts):
            out.append(k)
    return out


def _outward_deg(piece: placer.Piece, side: tuple) -> float:
    mid = ((side[0][0] + side[1][0]) / 2.0, (side[0][1] + side[1][1]) / 2.0)
    return math.degrees(math.atan2(mid[1] - piece.center[1], mid[0] - piece.center[0]))


def _snap_quarter(deg: float, rotation: float) -> float:
    """``deg`` snapped to the nearest of the footprint's four side normals."""
    base = G.front_direction_deg(rotation)
    k = round(G.normalise_angle(deg - base) / 90.0) % 4
    return round(G.normalise_angle(base + 90.0 * k), 3)


def _front_for(ftype: str, piece: placer.Piece, ring, partners: list[placer.Piece]) -> Optional[float]:
    if ftype in schemas.FRONTLESS_TYPES:
        return None
    rule = schemas.orientation_rule(ftype)
    if rule["back"] == "free" and partners:
        host = min(partners, key=lambda h: (round(h.polygon().distance(piece.polygon()), 6), h.index))
        target = host.polygon().centroid
        return _snap_quarter(math.degrees(math.atan2(target.y - piece.center[1], target.x - piece.center[0])),
                             piece.rotation_deg)
    sides = _sides(piece.polygon())
    near = _wall_sides(piece, ring)
    if len(near) == 1:
        return _snap_quarter(_outward_deg(piece, sides[near[0]]) + 180.0, piece.rotation_deg)
    return None


SQUARE_TYPES = ("potted_plant", "side_table", "floor_lamp", "bar_stool", "chair", "office_chair")
PARTNER_ONLY = ("chair", "bar_stool", "office_chair")   # a seat is placed by its table, never by a wall alone
SQUARE_ASPECT = 1.3               # these are about as wide as deep (a 1.03 x 0.69 m outline is no plant)


def _shape_ok(ftype: str, size) -> bool:
    a, b = sorted(float(v) for v in size)
    return ftype not in SQUARE_TYPES or b <= SQUARE_ASPECT * a + 1e-9


GROUP_SEATS = ("sofa", "sofa_corner", "armchair", "chaise")
GROUP_REACH_M = 2.0               # a seat this close to another seat or to what it faces stands in its group


def _position_ok(ftype: str, piece: placer.Piece, on_wall: bool, others: list[tuple[str, placer.Piece]]) -> bool:
    rule = schemas.orientation_rule(ftype)
    if rule["back"] == "wall_or_group":
        # 27 Oct 2026 (real06's salon: a drawn 1.52 m sofa 0.107 m off the wall beside its armchairs stayed untyped):
        # on a wall, or in its group (``schemas``: free when it faces its group): a seat or what it faces nearby
        if on_wall:
            return True
        poly = piece.polygon()
        mates = set(rule.get("front_to") or ()) | set(GROUP_SEATS)
        return any(t in mates and o.polygon().distance(poly) <= GROUP_REACH_M for t, o in others)
    if rule["back"] == "wall":
        return on_wall
    if rule["back"] == "free" and rule["partners"]:
        poly = piece.polygon()
        near = any(t in rule["partners"] and o.polygon().distance(poly) <= rule["partner_m"] for t, o in others)
        return near if ftype in PARTNER_ONLY else (on_wall or near)
    return True


def _evidence(item: dict, reason: str, confidence: float) -> dict:
    src = (item.get("evidence") or [{}])[0]
    ev = {"file": src.get("file") or "building.json", "method": "inferred", "confidence": confidence,
          "rule": "furniture.infer", "text": reason}
    for k in ("page", "entity", "region_id"):
        if src.get(k) is not None:
            ev[k] = src[k]
    return ev


# --------------------------------------------------------------------------
# Milestone 13 (T3): code-first typing (twin, level, block name, missing group member)
# --------------------------------------------------------------------------

def untyped_drawn(piece: dict) -> bool:
    """A drawn footprint code may type: ``unknown``, not recorded as something else (a rug outline, a detail, a
    column, not furniture) and either built or left unbuilt only because it is untyped."""
    if piece.get("type") != "unknown" or piece.get("source") != "from_documents" or not piece.get("footprint"):
        return False
    if piece.get("inferred_as") or piece.get("not_furniture"):
        return False
    if piece.get("build") is False and not str(piece.get("not_built_reason") or "").lower().startswith("untyped"):
        return False
    return True


def _typed_drawn(piece: dict) -> bool:
    """A drawn piece whose type code may copy: typed, with a footprint, not a mark and not marked not furniture."""
    return (piece.get("source") == "from_documents" and piece.get("type") not in (None, "unknown", "stair")
            and bool(piece.get("footprint")) and not piece.get("inferred_as") and not piece.get("not_furniture")
            and piece.get("build") is not False)


def _sorted_size(piece: dict) -> tuple[float, float]:
    a, b = sorted(float(v) for v in piece["footprint"]["size"])
    return a, b


def _same_size(a: dict, b: dict, tol: float = SAME_FOOTPRINT_M) -> bool:
    return all(abs(u - v) <= tol + 1e-9 for u, v in zip(_sorted_size(a), _sorted_size(b)))


def _mirror_affine_of(a: dict, b: dict) -> list[float]:
    """A mirror between two twin rooms without a recorded transform: about the vertical or horizontal line between
    their centroids (``ingest.twins.mirror_affine``)."""
    from shapely.geometry import Polygon

    from wenart.ingest import twins as TW

    ca, cb = Polygon(a["polygon"]).centroid, Polygon(b["polygon"]).centroid
    if abs(cb.x - ca.x) >= abs(cb.y - ca.y):
        return TW.mirror_affine(("x", (ca.x + cb.x) / 2.0))
    return TW.mirror_affine(("y", (ca.y + cb.y) / 2.0))


def _twin_rooms(building: dict, room: dict) -> list[tuple[dict, list[float]]]:
    """``(twin room, transform)`` pairs of a room (a mirror is its own inverse, so one transform serves both ways)."""
    rooms = _rooms(building)
    out = []
    first = rooms.get(room.get("twin_of") or "")
    if first is not None:
        t = room.get("twin_transform") or first.get("twin_transform") or _mirror_affine_of(first, room)
        out.append((first, list(t)))
    for r in rooms.values():
        if r.get("twin_of") == room.get("id") and r["id"] != room["id"]:
            t = r.get("twin_transform") or room.get("twin_transform") or _mirror_affine_of(room, r)
            out.append((r, list(t)))
    return out


def _evidence_code(item: dict, method: str, text: str, confidence: float, **extra) -> dict:
    ev = _evidence(item, text, confidence)
    ev["rule"] = f"furniture.infer.type_by_code:{method}"
    ev.update(extra)
    return ev


def _twin_type(building: dict, piece: dict, room: dict) -> Optional[dict]:
    from wenart.ingest import twins as TW

    furniture = building.get("furniture") or []
    for other, t in _twin_rooms(building, room):
        mapped = TW._apply(t, piece["footprint"]["center"])
        for f in furniture:
            if f.get("room_id") != other["id"] or not _typed_drawn(f) or f["id"] == piece["id"]:
                continue
            if G.distance(mapped, tuple(f["footprint"]["center"])) > SAME_CENTRE_M + 1e-9 or not _same_size(piece, f):
                continue
            fp, front = TW._mirror_footprint(f, piece, t)
            text = (f"{f['type']}: the same footprint ({_sorted_size(f)[1]:.2f} x {_sorted_size(f)[0]:.2f} m) as "
                    f"{f['id']} in the twin room {other['id']} (mirrored centre within {SAME_CENTRE_M:.2f} m)")
            return {"type": f["type"], "method": "twin", "confidence": CONF_TWIN, "reason": text,
                    "evidence": _evidence_code(piece, "twin", text, CONF_TWIN, source_id=f["id"], room_id=other["id"]),
                    "front_deg": front, "footprint": fp, "source_status": f.get("status")}
    return None


def _level_type(building: dict, piece: dict, room: Optional[dict]) -> Optional[dict]:
    furniture = building.get("furniture") or []
    rooms = _rooms(building)
    try:
        poly = placer.drawn_piece(piece).polygon()
    except (KeyError, TypeError, ValueError):
        return None
    hits = []
    for f in furniture:
        if f.get("level_id") == piece.get("level_id") or not _typed_drawn(f) or not _same_size(piece, f):
            continue
        if G.distance(tuple(piece["footprint"]["center"]), tuple(f["footprint"]["center"])) > SAME_CENTRE_M + 1e-9:
            continue
        try:
            other = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if poly.hausdorff_distance(other) > SAME_FOOTPRINT_M + 1e-9:
            continue
        r2 = rooms.get(f.get("room_id") or "")
        same_kind = 0 if room is not None and r2 is not None and r2.get("room_type") == room.get("room_type") else 1
        hits.append((same_kind, f.get("level_id") or "", f["id"], f))
    if not hits:
        return None
    hits.sort(key=lambda h: h[:3])
    f = hits[0][3]
    text = (f"{f['type']}: the same footprint ({_sorted_size(f)[1]:.2f} x {_sorted_size(f)[0]:.2f} m) at the same "
            f"plan position as {f['id']} on level {f.get('level_id')} (within {SAME_FOOTPRINT_M:.2f} m)")
    out = {"type": f["type"], "method": "level", "confidence": CONF_TWIN, "reason": text,
           "evidence": _evidence_code(piece, "level", text, CONF_TWIN, source_id=f["id"], level_id=f.get("level_id")),
           "source_status": f.get("status")}
    if f.get("front_deg") is not None and piece.get("front_deg") is None:
        out["front_deg"] = float(f["front_deg"])
    return out


def entity_counts(entity) -> dict[str, int]:
    """26 Oct 2026: the stroke count per entity kind of an evidence ``entity`` (``symbols.id_ranges`` text:
    ``LINE:295C60,LINE:295C61,ARC:298801-298804`` -> ``{"LINE": 2, "ARC": 4}``; a numeric range counts its ids)."""
    counts: dict[str, int] = {}
    for part in str(entity or "").split(","):
        part = part.strip()
        if not part or part.startswith(("recognition:", "derived-from:")):
            continue
        head, _, tail = part.partition(":")
        lo, dash, hi = tail.partition("-")
        n = int(hi) - int(lo) + 1 if dash and lo.isdigit() and hi.isdigit() and int(hi) >= int(lo) else 1
        counts[head] = counts.get(head, 0) + n
    return counts


def block_signature(piece: dict) -> Optional[tuple]:
    """26 Oct 2026 (module docstring): what a drawn piece's block is: ``(block names, stroke counts per kind, shape)``
    from its drawing evidence (``vector`` / ``raster`` entities), or None when it names no block and holds fewer than
    ``SAME_BLOCK_MIN_STROKES`` strokes (a plain box says nothing)."""
    names = tuple(sorted(set(_block_names(piece))))
    counts: dict[str, int] = {}
    for ev in piece.get("evidence") or []:
        if isinstance(ev, dict) and ev.get("method") in ("vector", "raster") and ev.get("entity"):
            counts = entity_counts(ev["entity"])
            break
    if not names and sum(counts.values()) < SAME_BLOCK_MIN_STROKES:
        return None
    return names, tuple(sorted(counts.items())), piece.get("shape") or None


def same_block(a: Optional[tuple], b: Optional[tuple]) -> bool:
    """26 Oct 2026: two ``block_signature``s name one block: the same block names (when either names one), the same
    shape, the same stroke kinds, and per kind counts within ``SAME_BLOCK_COUNT_TOL`` (at least one stroke)."""
    if a is None or b is None or a[0] != b[0] or a[2] != b[2]:
        return False
    if a[0]:
        return True
    ca, cb = dict(a[1]), dict(b[1])
    if set(ca) != set(cb):
        return False
    return all(abs(ca[k] - cb[k]) <= max(1.0, SAME_BLOCK_COUNT_TOL * max(ca[k], cb[k])) + 1e-9 for k in ca)


def _same_block_type(building: dict, piece: dict) -> Optional[dict]:
    """26 Oct 2026 (module docstring, user: "identical blocks get one type"): the type of the typed drawn pieces
    anywhere in the project (every room and level) with the same footprint (sizes within ``SAME_FOOTPRINT_M``) and the
    same block (``same_block``: block names, or the same strokes per kind, and shape), when they all have one type;
    else None."""
    sig = block_signature(piece)
    if sig is None:
        return None
    hits = []
    for f in building.get("furniture") or []:
        if f.get("id") == piece.get("id") or not _typed_drawn(f) or not _same_size(piece, f):
            continue
        if same_block(block_signature(f), sig):
            hits.append(f)
    types = sorted({f["type"] for f in hits})
    vote = ""
    if not hits:
        return None
    if len(types) > 1:
        # 27 Nov 2026 (audit fix round 5a, R21: "every insert of one block gets one type"): copies of one block that
        # were typed differently decide by the strongest evidence (a block or name word over a code rule over the AI),
        # then by the majority; a tie decides nothing
        def strength(f):
            return BLOCK_VOTE_RANK.get(str(f.get("type_method") or ""), 1)
        own = [f for f in hits if str(f.get("type_method") or "") not in DERIVED_METHODS]
        if not own:
            return None                     # only copies of other pieces disagree: the plan crop decides
        best = max(strength(f) for f in own)
        strong = [f for f in own if strength(f) == best]
        counts = {t: sum(1 for f in strong if f["type"] == t) for t in {f["type"] for f in strong}}
        top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if len(top) > 1 and top[0][1] == top[1][1]:
            return None
        types = [top[0][0]]
        hits = [f for f in strong if f["type"] == types[0]]
        vote = (f"; the copies disagree ({', '.join(f'{t} x{n}' for t, n in sorted(counts.items()))} among the "
                f"strongest evidence): the majority of the strongest decides")
    src = sorted(hits, key=lambda f: (str(f.get("level_id") or ""), str(f["id"])))[0]
    what = f"block {sig[0][0]!r}" if sig[0] else "the same strokes (" + ", ".join(f"{n} {k}" for k, n in sig[1]) + \
        f" here, within {SAME_BLOCK_COUNT_TOL:.0%})"
    text = (f"{types[0]}: the same drawn block ({what}) and footprint ({_sorted_size(src)[1]:.2f} x "
            f"{_sorted_size(src)[0]:.2f} m, within {SAME_FOOTPRINT_M:.2f} m) as {', '.join(f['id'] for f in hits[:4])}"
            f" (typed {types[0]}): one block, one type" + vote)
    return {"type": types[0], "method": SAME_BLOCK_METHOD, "confidence": CONF_TWIN, "reason": text,
            "evidence": _evidence_code(piece, SAME_BLOCK_METHOD, text, CONF_TWIN, source_id=src["id"],
                                       copies=[f["id"] for f in hits]),
            "source_status": src.get("status")}


def needs_wall(ftype: str) -> bool:
    """26 Oct 2026: a type whose back stands on a wall (``schemas.ORIENTATION_RULES`` back ``wall``, not a minor
    one): a wardrobe, bookcase, dresser, sideboard, TV unit, kitchen run, bed, toilet ..."""
    rule = schemas.orientation_rule(ftype)
    return rule["back"] == "wall" and rule.get("back_severity") != "minor"


def _ring_angle(ring, point) -> float:
    """The direction (deg) of the room outline's segment nearest to ``point``."""
    from shapely.geometry import LineString

    c = list(ring.coords)
    best = min(range(len(c) - 1), key=lambda i: LineString([c[i], c[i + 1]]).distance(Point(point)))
    (x0, y0), (x1, y1) = c[best], c[best + 1]
    return math.degrees(math.atan2(y1 - y0, x1 - x0))


def back_wall_side(piece: dict, room: dict) -> Optional[int]:
    """26 Oct 2026 (module docstring): the index of a side of the drawn footprint (``placer.drawn_piece``) that can be
    the back of a wall type (``side_on_wall``), or None when no side can be. Which side is the front stays the
    front rules' business (``_front_for``, the reading's ``_front_of``)."""
    if len(room.get("polygon") or []) < 3:
        return None
    try:
        poly = placer.drawn_piece(piece).polygon()
    except (KeyError, TypeError, ValueError):
        return None
    ring = _room_ring(room)
    for k, (a, b) in enumerate(_sides(poly)):
        if math.dist(a, b) > 1e-6 and side_on_wall(a, b, ring):
            return k
    return None


def side_on_wall(a, b, ring) -> bool:
    """26 Oct 2026: the segment ``a``-``b`` stands on the room outline ``ring``: at least ``WALL_BACK_SHARE`` of it
    within ``WALL_BACK_M`` and parallel to the nearest outline segment within ``WALL_BACK_DEG``."""
    pts = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in (0.05, 0.25, 0.5, 0.75, 0.95)]
    if sum(ring.distance(Point(q)) <= WALL_BACK_M + 1e-9 for q in pts) < WALL_BACK_SHARE * len(pts) - 1e-9:
        return False
    diff = abs((math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - _ring_angle(ring, pts[2]) + 90.0) % 180.0 - 90.0)
    return diff <= WALL_BACK_DEG + 1e-9


def placeable(ftype: str, piece: dict, room: Optional[dict]) -> Optional[str]:
    """26 Oct 2026 (module docstring): why code may not give ``piece`` the type ``ftype``, else None: a wall type
    (``needs_wall``) with no side that can be its back on a wall (``back_wall_side``), or a chair drawn round."""
    if ftype in ROUND_NEVER and (piece.get("shape") == "round"):
        return f"a round piece is never a {ftype}"
    if room is not None and needs_wall(ftype) and back_wall_side(piece, room) is None:
        rot = float((piece.get("footprint") or {}).get("rotation_deg") or 0.0)
        return (f"a {ftype} needs its back on a wall (within {WALL_BACK_DEG:g} deg and {WALL_BACK_M:.2f} m); the drawn "
                f"piece (at {rot:g} deg) has no side there")
    return None


def _block_names(piece: dict) -> list[str]:
    names = []
    for ev in piece.get("evidence") or []:
        for key in ("block", "block_name"):
            if ev.get(key):
                names.append(str(ev[key]))
    for key in ("type_raw", "block", "block_name"):
        if piece.get(key):
            names.append(str(piece[key]))
    return names


def _block_type(building: dict, piece: dict, room: Optional[dict]) -> Optional[dict]:
    from wenart import building as B
    from wenart.furniture import sizes as SZ

    names = _block_names(piece)
    if not names:
        return None
    words = []
    for name in names:
        words += [w for w in re.split(r"[^a-z0-9]+", B.fold_ascii(name)) if w]
    if not words:
        return None
    text = " " + " ".join(words) + " "
    hits = []
    for ftype, keys in GR.block_words().items():
        for key in keys:
            parts = key.split()
            if (len(parts) > 1 and f" {' '.join(parts)} " in text) or (len(parts) == 1 and any(
                    w.startswith(parts[0]) for w in words)):
                hits.append((ftype, key))
                break
    if not hits:
        return None
    size = [float(v) for v in piece["footprint"]["size"]]
    allowed = None
    if room is not None and not any(t in ("other", "unknown") for t in PL.room_types(building, room)):
        allowed = PL.allowed_in(building, room)
    fits = [(t, k) for t, k in hits if SZ.fits(t, size, BLOCK_SIZE_TOL) and (allowed is None or t in allowed)]
    if len(fits) != 1:
        return None
    ftype, key = fits[0]
    text = (f"{ftype}: the block name '{names[0]}' holds the word '{key}' (groups.yaml block_words) and the type's "
            f"product range fits {size[0]:.2f} x {size[1]:.2f} m within {BLOCK_SIZE_TOL:.0%}")
    return {"type": ftype, "method": "block", "confidence": CONF_BLOCK, "reason": text,
            "evidence": _evidence_code(piece, "block", text, CONF_BLOCK, block=names[0], word=key)}


def _name_choice(building: dict, piece: dict, room: Optional[dict], types, size, fit=None) -> tuple[Optional[str], str]:
    """26 Oct 2026 (``names`` rule 1 / 1b, zone labels): ``(type, "")`` of the types a name text names that fit the
    piece's size (``fit``, by default ``names.fits_size``: ``names.NAME_SIZE_TOL``), that its room may hold and whose
    position rule holds (``placeable``), the nearest product of two when one is clearly nearer; else ``(None, why
    not)``."""
    from wenart.furniture import names as NM

    fit = fit or NM.fits_size
    fits = [t for t in types if fit(t, piece)]
    if not fits:
        return None, f"its product range does not fit {size[0]:.2f} x {size[1]:.2f} m"
    if room is not None and not any(t in ("other", "unknown") for t in PL.room_types(building, room)):
        allowed = PL.allowed_in(building, room)
        ok = [t for t in fits if t in allowed]
        if not ok:
            return None, f"a {' + '.join(PL.room_types(building, room))} room holds no {' / '.join(fits)}"
        fits = ok
    whys = [placeable(t, piece, room) for t in fits]
    ok = [t for t, why in zip(fits, whys) if why is None]
    if not ok:
        return None, str(whys[0])
    if len(ok) > 1:
        ranked = sorted(ok, key=lambda t: (round(_product_distance(t, size), 4), t))
        if _product_distance(ranked[1], size) - _product_distance(ranked[0], size) < NM.PRODUCT_MARGIN:
            return None, f"{ranked[0]} and {ranked[1]} fit {size[0]:.2f} x {size[1]:.2f} m about equally"
        ok = ranked[:1]
    return ok[0], ""


def _name_evidence(piece: dict, text: dict, distance: float, reason: str, rule: str) -> dict:
    from wenart.furniture import names as NM

    ev = _evidence(piece, reason, NM.CONF_NAME_TEXT)
    ev.update({"entity": text.get("id"), "rule": rule,
               "name_text": {"id": text.get("id"), "text": text.get("text"), "pos": list(text.get("pos") or []),
                             "distance_m": round(float(distance), 3)}})
    if text.get("layer"):
        ev["layer"] = text["layer"]
    return ev


def _where(distance: float) -> str:
    return "on the footprint" if distance <= 1e-6 else f"{distance:.2f} m from it"


def _name_text(building: dict, piece: dict, room: Optional[dict]) -> tuple[Optional[dict], list[str]]:
    """26 Oct 2026 (``names`` rule 1): ``(proposal, notes)``: the type a furniture name text of the plan gives the
    untyped drawn ``piece`` (the text on or within ``names.NAME_NEAR_M`` of it, nearest first: it names this piece
    (``names.named_piece``), its type fits the size and the room (``_name_choice``)), else None with one note per
    text that was not used and why."""
    from wenart.furniture import names as NM

    near = NM.texts_near(building, piece)
    if not near:
        return None, []
    size = [float(v) for v in piece["footprint"]["size"]]
    notes = []
    for d, t in near:
        if any(f.get("id") != piece.get("id") for f in NM.used_by(building, t)):
            continue                                     # the text names another piece already (rule 1 or 1b)
        what = t.get("type") or f"{t.get('family')} ({' / '.join(t.get('types') or ())})"
        head = f"the documents name a {what} here ({NM.describe(t)}, {_where(d)})"
        if not any(NM.fits_size(x, piece) for x in t.get("types") or ()):
            notes.append(f"{head}: not used: its product range does not fit {size[0]:.2f} x {size[1]:.2f} m")
            continue
        owner = NM.named_piece(building, t)
        if owner is not None and owner.get("id") != piece.get("id"):
            notes.append(f"{head}: not used here: it names {owner['id']} (nearer to the text)")
            continue
        ftype, why = _name_choice(building, piece, room, list(t.get("types") or ()), size)
        if ftype is None:
            notes.append(f"{head}: not used: {why}")
            continue
        text = (f"{ftype}: the documents name it: the text {NM.describe(t)} stands {_where(d)} (within "
                f"{NM.NAME_NEAR_M:g} m, the nearest drawn piece of that size), and the type's product range fits "
                f"{size[0]:.2f} x {size[1]:.2f} m within {NM.NAME_SIZE_TOL:.0%}")
        return {"type": ftype, "method": NAME_TEXT_METHOD, "confidence": NM.CONF_NAME_TEXT, "reason": text,
                "evidence": _name_evidence(piece, t, d, text, NM.RULE_TYPE)}, notes
    return None, notes


def _zone_label_type(building: dict, piece: dict, room: Optional[dict]) -> Optional[dict]:
    """26 Oct 2026 (module docstring, zone labels): the anchor type of the zone label whose zone holds the untyped
    drawn ``piece`` ("YEMEK BÖLÜMÜ": the dining table), when the zone has no built anchor yet, the piece is the untyped
    drawn footprint of the zone nearest the label whose size fits an anchor (``names.fits_with_partners``: a table
    drawn with its chairs counts), and the type fits the room (``_name_choice``); else None."""
    from shapely.geometry import Point, Polygon

    from wenart.furniture import names as NM

    if room is None:
        return None
    zone = NM.zone_of(building, piece)
    if zone is None:
        return None
    cell = Polygon(zone["zone"]).buffer(1e-6)
    anchors = list(zone.get("anchors") or ())
    mine = [f for f in building.get("furniture") or [] if f.get("room_id") == room["id"] and f.get("footprint")
            and cell.contains(Point(*[float(v) for v in f["footprint"]["center"]]))]
    if any(f.get("type") in anchors and f.get("build") is not False for f in mine):
        return None                                      # the zone has its anchor
    label = Point(float(zone["pos"][0]), float(zone["pos"][1]))

    def key(f):
        try:
            d = placer.drawn_piece(f).polygon().distance(label)
        except (KeyError, TypeError, ValueError):
            d = 9e9
        return (round(d, 4), str(f.get("id")))

    cands = sorted((f for f in mine if untyped_drawn(f) and any(NM.fits_with_partners(t, f) for t in anchors)), key=key)
    if not cands or cands[0].get("id") != piece.get("id"):
        return None
    size = [float(v) for v in piece["footprint"]["size"]]
    ftype, _why = _name_choice(building, piece, room, anchors, size, fit=NM.fits_with_partners)
    if ftype is None:
        return None
    d = key(piece)[0]
    with_partners = not NM.fits_size(ftype, piece)
    text = (f"{ftype}: the documents name this zone of the room: the label {zone['text']!r} ({zone['id']}, a "
            f"{zone['kind']} zone of {room['id']}) stands {_where(d)}, the nearest untyped drawn footprint of its "
            f"zone; the {ftype}'s product range fits {size[0]:.2f} x {size[1]:.2f} m"
            + (f" drawn with its chairs ({NM.partner_margin(ftype):.2f} m around it)" if with_partners else "")
            + " and the room holds it")
    ev = _evidence_code(piece, ZONE_LABEL_METHOD, text, NM.CONF_NAME_TEXT)
    ev.update({"entity": zone["id"], "zone_label": {"id": zone["id"], "text": zone["text"], "kind": zone["kind"],
                                                    "pos": list(zone["pos"]), "distance_m": d}})
    return {"type": ftype, "method": ZONE_LABEL_METHOD, "confidence": NM.CONF_NAME_TEXT, "reason": text,
            "evidence": ev}


def name_text_note(building: dict, piece: dict) -> Optional[str]:
    """26 Oct 2026 (``names`` rule 1): why the furniture name texts near an untyped drawn piece did not type it ("the
    documents name a dresser here ('*SIFONIYER' (TEXT:29ABD3), on the footprint): not used: a living room holds no
    dresser"), or None when no name text stands near it or one types it. For the piece's review entry."""
    room = _rooms(building).get(piece.get("room_id") or "")
    try:
        found, notes = _name_text(building, piece, room)
    except (KeyError, TypeError, ValueError):
        return None
    return None if found is not None or not notes else "; ".join(notes)


def _code_front(building: dict, piece: dict, room: Optional[dict], ftype: str) -> Optional[float]:
    """The front rule 4 gives a piece typed ``ftype`` by code: the side opposite the only wall side, or towards the
    nearest partner (None without a room outline or a rule)."""
    if room is None or len(room.get("polygon") or []) < 3:
        return None
    mates = [f for f in building.get("furniture") or [] if f.get("room_id") == piece.get("room_id")
             and f["id"] != piece["id"]]
    others = [(f["type"], placer.drawn_piece(f, k)) for k, f in enumerate(mates)
              if f.get("type") != "unknown" and f.get("build") is not False and f.get("footprint")]
    partners = [o for t, o in others if t in schemas.orientation_rule(ftype)["partners"]]
    return _front_for(ftype, placer.drawn_piece(piece), _room_ring(room), partners)


def name_text_retypes(building: dict) -> list[dict]:
    """26 Oct 2026 (``names`` rule 1b; CLAUDE.md "code may retype a drawn piece that the vision models typed when its
    size, room and neighbours clearly say otherwise"): proposals ``{"piece_id", "type", "type_method":
    NAME_RETYPE_METHOD, "reason", "confidence", "evidence", "drawn_type", "crop", "front_deg"?}`` for the drawn pieces
    typed by the AI passes or a weak code guess (``names.RETYPE_FROM``) on which a furniture name text of another
    type is written (within ``names.NAME_RETYPE_M``; the text names this piece, no built piece of the named type
    stands near it and no piece uses it yet), when the named type fits the size and the room. Pure."""
    from wenart.furniture import names as NM

    rooms = _rooms(building)
    out: list[dict] = []
    done: set = set()
    for t in sorted(NM.texts_of(building), key=lambda t: (str(t.get("level_id")), str(t.get("id")))):
        if NM.used_by(building, t) or NM.named_near(building, t) is not None:
            continue
        owner = NM.named_piece(building, t)
        if owner is None or owner["id"] in done or owner.get("type") in (None, "unknown") \
                or owner.get("build") is False or owner.get("type_method") not in NM.RETYPE_FROM \
                or owner.get("type") in (t.get("types") or ()):
            continue
        d = NM.text_distance(t, owner)
        if d > NM.NAME_RETYPE_M + 1e-9:
            continue
        room = rooms.get(owner.get("room_id") or "")
        size = [float(v) for v in owner["footprint"]["size"]]
        ftype, _why = _name_choice(building, owner, room, list(t.get("types") or ()), size)
        if ftype is None:
            continue
        crop = _crop_of(owner)
        reason = (f"{ftype}: the documents name it: the text {NM.describe(t)} is written {_where(d)}; the "
                  f"{owner.get('type_method') or 'AI'} reading said {owner['type']}; the named type's product range "
                  f"fits {size[0]:.2f} x {size[1]:.2f} m and the room holds it (trust order: the documents' text "
                  f"before AI vision)" + (f"; plan crop {crop}" if crop else ""))
        prop = {"piece_id": owner["id"], "type": ftype, "type_method": NAME_RETYPE_METHOD, "reason": reason,
                "confidence": NM.CONF_NAME_TEXT, "drawn_type": owner["type"], "crop": crop,
                "evidence": _name_evidence(owner, t, d, reason, NM.RULE_RETYPE)}
        if owner.get("front_deg") is None:
            front = _code_front(building, owner, room, ftype)
            if front is not None:
                prop["front_deg"] = front
        out.append(prop)
        done.add(owner["id"])
    return out


def product_inside(ftype: str, size) -> Optional[tuple[float, list[float]]]:
    """26 Oct 2026 (``ai_named_members``): ``(log distance, size)`` of the drawn size itself when it lies inside the
    type's ranges (distance 0), else of the nearest real product (``sizes.products``) that fits inside the drawn
    footprint, in the drawn orientation (the long side along the drawn long side); None when none fits inside."""
    from wenart.furniture import sizes as SZ

    w, d = (float(v) for v in size[:2])
    if SZ.fits(ftype, [w, d], 0.0):
        return 0.0, [w, d]
    long_, short = max(w, d), min(w, d)
    best = None
    for prod in SZ.products(ftype):
        pl, ps = max(float(prod[0]), float(prod[1])), min(float(prod[0]), float(prod[1]))
        if pl > long_ + 1e-9 or ps > short + 1e-9:
            continue
        dist = max(abs(math.log(long_ / pl)), abs(math.log(short / ps)))
        if best is None or dist < best[0] - 1e-9:
            best = (dist, [pl, ps] if w >= d else [ps, pl])
    return best


def ai_named_members(building: dict) -> list[dict]:
    """26 Oct 2026 (module docstring): proposals ``{"piece_id", "type", "type_method": AI_MEMBER_METHOD, "reason",
    "confidence", "evidence", "drawn_type", "crop", "footprint"?}`` for the untyped drawn footprints whose room misses a
    member of its groups (``_group_wants``: a bathroom set's "shower|bathtub") and whose AI passes named that member, as
    their answer or in their reason (``names.mentioned_types``: "likely a bathtub or shower"); a type the room may not
    hold (a bunk bed in a bathroom) is ignored and said. Of two named members the one whose real product lies nearer the
    drawn size wins (``product_inside``; about equal: nothing). A drawn size outside the type's ranges takes the nearest
    real product inside the drawn footprint (``footprint``, the centre and rotation kept). One piece per missing type
    and room. Pure."""
    from wenart.furniture import names as NM

    rooms = _rooms(building)
    furniture = building.get("furniture") or []
    out: list[dict] = []
    taken: dict[str, set] = {}
    for f in sorted(furniture, key=lambda f: str(f.get("id"))):
        cands = [c for c in f.get("type_candidates") or [] if isinstance(c, dict)]
        room = rooms.get(f.get("room_id") or "")
        if not cands or room is None or not untyped_drawn(f):
            continue
        try:
            poly = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        mates = [g for g in furniture if g.get("room_id") == f.get("room_id") and g["id"] != f["id"]]
        by_id = {g["id"]: g for g in mates}
        held = outline_holds(poly, mates)
        if any(by_id[h].get("type") not in schemas.FIXED_TYPES for h in held) or _host_of(poly, mates) is not None:
            continue          # a rug or zone outline around loose pieces, or a part of a piece (the box of a curved
            #                   bath may hold a basin beside it: fixed pieces held are no reason)
        wanted = _group_wants(building, room)
        if not wanted:
            continue
        allowed = None
        if not any(t in ("other", "unknown") for t in PL.room_types(building, room)):
            allowed = PL.allowed_in(building, room)
        named: dict[str, list[str]] = {}
        for c in cands:
            who = f"pass {c.get('pass')}" + (f" ({c['model_key']})" if c.get("model_key") else "")
            if c.get("type") in schemas.SIZE_OPTIONS:
                named.setdefault(c["type"], []).append(f"{who} answered {c['type']}")
            for t in NM.mentioned_types(c.get("reason") or ""):
                if t in schemas.SIZE_OPTIONS:
                    named.setdefault(t, []).append(f"{who}'s reason names {t}")
        ignored = sorted(t for t in named if allowed is not None and t not in allowed)
        # round 5a4: a text written inside the piece outranks the AI's names ('ELK.ŞOFBEN' is no washbasin)
        options = [t for t in named if t in wanted and t not in ignored
                   and t not in taken.get(room["id"], set()) and not text_vetoes(f, t)]
        ranked = sorted((r[0], t, r[1]) for t in options for r in [product_inside(t, f["footprint"]["size"])] if r)
        if not ranked or (len(ranked) > 1 and ranked[1][0] - ranked[0][0] < NM.PRODUCT_MARGIN):
            continue
        dist, ftype, size = ranked[0]
        drawn = [float(v) for v in f["footprint"]["size"]]
        crop = _crop_of(f)
        resized = abs(size[0] - drawn[0]) > 1e-6 or abs(size[1] - drawn[1]) > 1e-6
        # 27 Oct 2026 (module docstring): an outline outside the ranges is misread or merged: a fixed type is seated
        seated = _seated_member(building, f, room, ftype, mates) if resized else None
        if seated is not None:
            how = (f"; the drawn {drawn[0]:.2f} x {drawn[1]:.2f} m is outside the {ftype}'s range: {seated['reason']} "
                   f"(CLAUDE.md: a misread size), drawn_footprint kept")
        elif resized:
            how = (f"; the drawn {drawn[0]:.2f} x {drawn[1]:.2f} m is outside the {ftype}'s range: the nearest real "
                   f"product inside it, {size[0]:.2f} x {size[1]:.2f} m, centre and rotation kept (CLAUDE.md: a "
                   f"misread size), drawn_footprint kept")
        else:
            how = ""
        reason = (f"{ftype}: {room['id']} misses it ({'; '.join(wanted[ftype][:2])}) and the AI passes named it "
                  f"({'; '.join(named[ftype][:3])})"
                  + (f"; ignored: {', '.join(ignored)} (not a piece of a {' + '.join(PL.room_types(building, room))} "
                     f"room)" if ignored else "")
                  + how + (f"; plan crop {crop}" if crop else ""))
        ev = _evidence(f, reason, CONF_GROUP)
        ev.update({"rule": AI_MEMBER_RULE, "missing": wanted[ftype][:3],
                   "ai_reasons": [str(c.get("reason") or "") for c in cands if c.get("reason")][:2]})
        prop = {"piece_id": f["id"], "type": ftype, "type_method": AI_MEMBER_METHOD, "reason": reason,
                "confidence": CONF_GROUP, "evidence": ev, "drawn_type": f.get("type"), "crop": crop,
                "type_basis": ST.VISION_BASIS}     # G3 fix round (F3): named by the AI passes: no structure reads it
        if seated is not None:
            prop["footprint"] = dict(seated["footprint"])
            prop["front_deg"] = seated["front_deg"]
        elif resized:
            prop["footprint"] = dict(f["footprint"], size=[round(size[0], 4), round(size[1], 4)])
        out.append(prop)
        # the slot is taken, with the alternatives of its role ("shower|bathtub": one of them)
        lines = set(wanted[ftype])
        taken.setdefault(room["id"], set()).update(t for t, ls in wanted.items() if set(ls) & lines)
    return out


def _part_fits(ftype: str, part: dict) -> bool:
    """A drawn sub-outline (``drawn_parts``, long side first) of the type's size: a bath long and narrow
    (``TUB_SHAPE``), a shower tray of the shower's range and never bath-shaped (pure)."""
    from wenart.furniture import sizes as SZ

    long_, short = float(part["size"][0]), float(part["size"][1])
    rng = SZ.real_range(ftype) or {}
    w0, w1 = rng.get("width") or (0.0, 9.0)
    d0, d1 = rng.get("depth") or (0.0, 9.0)
    tol = 0.12
    if ftype == "bathtub":
        return long_ >= TUB_SHAPE[0] and short <= TUB_SHAPE[1] and w0 - tol <= long_ <= w1 + tol and d0 - tol <= short
    if long_ >= TUB_SHAPE[0] and short <= TUB_SHAPE[1]:
        return False                                  # a tub-shaped outline is never a shower
    return min(w0, d0) - tol <= short and long_ <= max(w1, d1) + tol


def _footprint_part(f: dict) -> dict:
    """The piece's own footprint as a drawn part (long side first, the rotation of the long side)."""
    fp = f["footprint"]
    w, d = (float(v) for v in fp["size"])
    rot = float(fp.get("rotation_deg") or 0.0) + (0.0 if w >= d else 90.0)
    return {"center": list(fp["center"][:2]), "size": [max(w, d), min(w, d)], "rotation_deg": rot % 180.0,
            "signs": dict(f.get("drawn_signs") or ({"drain": True} if f.get("drain") else {})), "own": True}


def _seat_on_part(building: dict, room: dict, f: dict, ftype: str, part: dict, mates: list[dict]) -> Optional[dict]:
    """The ``ftype`` on the drawn sub-outline ``part``: the part itself when its size lies in the type's ranges, else
    the nearest real product inside it, on it and turned as it is drawn (clear of the room's fixtures); a part smaller
    than every product (a tub drawn by its inner basin) takes the nearest real product seated on it
    (``fixture_seat.seat``: its back on a wall, at least half on the part) within ``WET_MOVE_MAX_M`` of its centre."""
    got = product_inside(ftype, part["size"])
    if not got:
        from wenart.furniture import fixture_seat as FS
        drawn = {"center": part["center"], "size": list(part["size"]), "rotation_deg": part["rotation_deg"]}
        long_, short = max(part["size"]), min(part["size"])
        # the real products nearest the drawn size first (CLAUDE.md: a misread size takes a real product's size)
        near = sorted(FS.products_of(ftype), key=lambda p: (
            round(max(abs(math.log(long_ / max(p))), abs(math.log(short / min(p)))), 6),
            round(abs(math.log(long_ / max(p))) + abs(math.log(short / min(p))), 6), p))
        for prod in near:
            seated = _seated_member(building, dict(f, footprint=drawn), room, ftype, mates, products=[prod])
            if seated is not None and \
                    math.dist(seated["footprint"]["center"][:2], part["center"][:2]) <= WET_MOVE_MAX_M:
                return seated
        signs = part.get("signs") or {}
        if ftype == "shower" and signs.get("drain") and (signs.get("diagonal") or signs.get("cross")):
            # round 5a4 review (M2, point 8): a tray drawn with its drain and falls is built where it is drawn when no
            # real tray seats on it (the room's outline, its fixtures, its door swings): left as drawn, a finding
            return {"footprint": {"center": [round(float(v), 4) for v in part["center"][:2]],
                                  "size": [round(float(v), 4) for v in part["size"][:2]],
                                  "rotation_deg": round(float(part["rotation_deg"]), 3)},
                    "front_deg": None, "as_drawn": True,
                    "reason": f"no real tray seats on the drawn {part['size'][0]:.2f} x {part['size'][1]:.2f} m tray "
                              f"(the room, its fixtures, its door swings): left as drawn (a finding)"}
        return None
    size = [round(float(got[1][0]), 4), round(float(got[1][1]), 4)]
    long_first = size if size[0] >= size[1] else [size[1], size[0]]
    rot = float(part["rotation_deg"])
    # the front: across the long side, towards the room's middle (a WC: along its long side, out from its wall)
    poly = _room_poly(room)
    nx, ny = -math.sin(math.radians(rot)), math.cos(math.radians(rot))
    if ftype == "toilet":
        nx, ny = math.cos(math.radians(rot)), math.sin(math.radians(rot))
    if poly is not None:
        c = poly.centroid
        if (c.x - part["center"][0]) * nx + (c.y - part["center"][1]) * ny < 0:
            nx, ny = -nx, -ny
    front = round(math.degrees(math.atan2(ny, nx)) % 360.0, 3)
    obstacles = [placer.drawn_piece(g).polygon() for g in mates if g.get("build") is not False
                 and g.get("footprint") and g.get("type") in schemas.FIXED_TYPES and not _vanity_of_counter(g)]
    rect = placer.drawn_piece({"footprint": {"center": part["center"], "size": long_first, "rotation_deg": rot},
                               "type": ftype}).polygon()
    if any(rect.intersection(o).area > 0.02 * rect.area for o in obstacles):
        return None
    return {"footprint": {"center": [round(part["center"][0], 4), round(part["center"][1], 4)], "size": long_first,
                          "rotation_deg": round(rot, 3)},
            "front_deg": front, "reason": f"the drawn {part['size'][0]:.2f} x {part['size'][1]:.2f} m sub-outline is "
                                          f"the {ftype}: the real product {long_first[0]:.2f} x {long_first[1]:.2f} m "
                                          f"on it, turned as it is drawn"}


def _room_poly(room: dict):
    try:
        from shapely.geometry import Polygon
        p = RB.outline_polygon(room, "infer._room_poly")
        return p if not p.is_empty else None
    except (KeyError, TypeError, ValueError):
        return None


def _vanity_of_counter(f: dict) -> bool:
    """A washbasin the wet-room rule made of a counter the code typed (no fixed obstacle for the cluster rule)."""
    lab = f.get("adjusted_by_ai") if isinstance(f.get("adjusted_by_ai"), dict) else {}
    return f.get("type") == "washbasin" and f.get("drawn_type") in ("kitchen_counter", "sink_kitchen") and \
        "reading.wet_room_vanity" in ([lab.get("rule")] + list(lab.get("rules") or []))


# 29 Nov 2026 (audit fix round 5a4): the wet-room fixtures are typed by one evidence-scored classifier
# (``wenart.furniture.wet_fixtures``); the rules below only gather its candidates and seat what it decides


def tray_signs(signs: Optional[dict], strong: bool = True) -> bool:
    """A shower tray's strokes (a cell's tray, ``fixed_context.wet_cells``): never a shaft's cross with no drain;
    ``strong``: its drain with its quadrant or fall line, or the quadrant with the fall line; else a drain or a quadrant
    alone."""
    s = signs or {}
    if s.get("cross") and not s.get("drain"):
        return False
    if strong:
        return bool((s.get("drain") and (s.get("quadrant") or s.get("diagonal") or s.get("cross")))
                    or (s.get("quadrant") and s.get("diagonal")))
    return bool(s.get("drain") or s.get("quadrant"))


def wet_evidence(f: dict, room: Optional[dict]) -> bool:
    """A wet room's untyped piece with a fixture's sign on one of its candidate outlines (``wet_fixtures``): never a
    rug outline (A3), the classifier decides it."""
    from wenart.furniture import wet_fixtures as WF

    if room is None or not _wet_room(room):
        return False
    return any(any((c.get("signs") or {}).get(k) for k in WF.FIXTURE_SIGNS) for c in WF.candidates(f))


def _wet_room(room: dict) -> bool:
    return str(room.get("room_type") or "") in WET_CLUSTER_ROOMS


def wet_cluster_members(building: dict, done: Optional[set] = None) -> list[dict]:
    """28-29 Nov 2026 (rounds 5a2 / 5a3 / 5a4): proposals ``{"piece_id", "type", "type_method": WET_CLUSTER_METHOD,
    "rule", "reason", "confidence", "evidence", "drawn_type", "crop", "footprint", "front_deg", "extra_members"?}`` for the
    untyped drawn pieces of wet rooms.

    Every candidate outline of the room's untyped pieces (``wet_fixtures.candidates``: the drawn sub-outlines, outer
    ones only, and the piece's own outline unless a part carries a fixture sign) is classified (``wet_fixtures.decide``:
    the evidence scores, the margin). A decided shower, bathtub, washbasin or WC fills its role (bath, basin, WC) when no
    built piece of the room fills it and no other candidate took it (the decisions with the larger margin first; a role
    taken is no option of the others, which are decided again), seated on its drawn place (its size when in the type's
    ranges, else the nearest real product, within ``WET_MOVE_MAX_M``). A piece holding several gives its first member to
    itself and the others as new pieces (``extra_members``). A room with no typed anchor (a reading before the AI) takes
    the bath first (A3); once the bath its drawn tray or tub decided is taken, the basin and the WC follow in the same
    pass (round 5a4, open point 1: in a reading without answers every piece of the room waits for the AI, so no anchor
    is typed before this pass; a bath that finds no seat opens nothing). Below the margin nothing is proposed: the piece
    stays untyped and its AI question is kept. Never
    for a detail of another piece, nor one whose AI candidates name another type that fits. ``done``: pieces other rules
    typed already. Pure."""
    from wenart.furniture import wet_fixtures as WF

    rooms = _rooms(building)
    furniture = building.get("furniture") or []
    by_room: dict[str, list[dict]] = {}
    for f in sorted(furniture, key=lambda f: str(f.get("id"))):
        room = rooms.get(f.get("room_id") or "")
        if room is None or f["id"] in (done or ()) or not untyped_drawn(f):
            continue
        if not set(PL.room_types(building, room)) & set(WET_CLUSTER_ROOMS) and not _wet_room(room):
            continue
        by_room.setdefault(room["id"], []).append(f)
    out: list[dict] = []
    for rid, pieces in sorted(by_room.items()):
        room = rooms[rid]
        mates_all = [g for g in furniture if g.get("room_id") == rid]
        typed = [g for g in mates_all if g.get("type") not in (None, "unknown")]
        ctx = WF.room_context(building, room, typed)
        anchored = bool(GR.group_members(building, rid))
        allowed = _allowed_or_all(building, room)
        cands: list[tuple[dict, dict]] = []
        for f in pieces:
            mates = [g for g in mates_all if g["id"] != f["id"]]
            try:
                poly = placer.drawn_piece(f).polygon()
            except (KeyError, TypeError, ValueError):
                continue
            if _host_of(poly, mates) is not None or drawn_host_of(f, poly, mates) is not None:
                continue                              # a detail of another piece
            size = [float(v) for v in f["footprint"]["size"]]
            answers = {str(c.get("type")) for c in f.get("type_candidates") or [] if isinstance(c, dict)}
            rivals = sorted(t for t in answers - {"unknown", "not_furniture", "none", "shower", "bathtub", "shower_tray",
                                                  "washbasin", "toilet"}
                            if t in schemas.SIZE_OPTIONS and t in allowed and t in PL._size_table()
                            and PL._fits(t, size))
            if rivals:
                continue                              # WET2-2: the AI named another type that fits: the plan crop
            cands += [(f, c) for c in WF.candidates(f)]
        taken: dict[str, tuple[dict, dict, object]] = {}
        open_roles = {r for r in WF.ROLE_TYPES if r not in ctx.filled and (anchored or r == "bath")}
        by_bath = False         # round 5a4 (open point 1): a bath decided in this pass anchors the room's set
        pending = list(cands)
        while pending:
            # a role another candidate took is no option of the rest (the larger margin first)
            exclude = frozenset(t for t, role in WF.ROLE_OF.items() if role in taken)
            best = None
            for f, c in pending:
                d = WF.decide(c, ctx, exclude=exclude)
                role = WF.ROLE_OF.get(d.type)
                if d.decided and role in open_roles and role not in taken and d.type in allowed \
                        and (best is None or d.margin > best[2].margin + 1e-9):
                    best = (f, c, d)
            if best is None:
                break
            role = WF.ROLE_OF[best[2].type]
            taken[role] = best
            if role == "bath" and not anchored:
                # every piece of the room waits for the AI (a reading without answers): the bath its drawn tray or tub
                # decided anchors the set, so the basin and the WC the classifier decides follow in the same pass
                by_bath = True
                open_roles |= {r for r in WF.ROLE_TYPES if r not in ctx.filled}
            pending = [(g, x) for g, x in pending if x is not best[1]]
        members: dict[str, list[tuple[dict, dict]]] = {}
        seated_roles: set[str] = set()
        seated_now: list[dict] = []          # the members seated in this pass are fixtures for the next ones
        for role, (f, c, d) in taken.items():
            mates = [g for g in mates_all if g["id"] != f["id"]] + seated_now
            seated = _seat_on_part(building, room, f, d.type, c, mates)
            if seated is None:
                continue
            seated_now.append({"id": f"{f['id']}:{role}", "type": d.type, "footprint": dict(seated["footprint"]),
                               "build": True})
            seated_roles.add(role)
            members.setdefault(f["id"], []).append((c, {"decision": d, "seat": seated, "role": role}))
        if by_bath and "bath" not in seated_roles:
            # the bath that opened the set found no seat: the basin and the WC wait for the AI as before
            members = {pid: kept for pid, ms in members.items()
                       if (kept := [m for m in ms if m[1]["role"] == "bath"])}
        for f in pieces:
            got = members.get(f["id"])
            if not got:
                continue
            got.sort(key=lambda x: -float(x[0]["size"][0]) * float(x[0]["size"][1]))
            crop = _crop_of(f)
            props = [_wet_member(f, room, c, m["decision"], m["seat"], crop,
                                 _anchor_note(m["role"], anchored, by_bath)) for c, m in got]
            first = props[0]
            prop = {"piece_id": f["id"], "type": first["type"], "type_method": WET_CLUSTER_METHOD,
                    "rule": WET_CLUSTER_RULE, "reason": first["reason"], "confidence": CONF_GROUP,
                    "evidence": first["evidence"], "drawn_type": f.get("type"), "crop": crop,
                    "footprint": first["footprint"], "front_deg": first["front_deg"]}
            if len(props) > 1:
                prop["extra_members"] = props[1:]
            out.append(prop)
    return out


def _anchor_note(role: str, anchored: bool, by_bath: bool) -> str:
    """The reason's note on the room's anchor: only a bath decides in a room with no typed anchor; a basin or a WC
    there follows the bath decided in the same pass (round 5a4, open point 1)."""
    if anchored:
        return ""
    if role == "bath":
        return "; the room has no typed anchor yet: a drawn tray or tub decides alone"
    return ("; the room had no typed anchor: its bath, decided in this pass from its drawn tray or tub, anchors the set"
            if by_bath else "")


def _wet_member(f: dict, room: dict, c: dict, d, seat: dict, crop: Optional[str], note: str) -> dict:
    """One member of a wet room's piece: its reason (the classifier's scores and margin, ``note`` on the room's
    anchor), evidence and seat."""
    size = [float(v) for v in f["footprint"]["size"]]
    where = ("its own outline" if c.get("own") else
             f"the drawn {c['size'][0]:.2f} x {c['size'][1]:.2f} m sub-outline inside it")
    terms = "; ".join(d.evidence.get(d.type) or [])
    reason = (f"{d.type}: the untyped drawn piece {f['id']} ({size[0]:.2f} x {size[1]:.2f} m) in the wet room "
              f"{room['id']} '{room.get('label') or ''}': {where} is a {d.type} (score {d.score:.1f}, margin "
              f"{d.margin:.1f} over the next type: {terms}), seated as drawn: {seat['reason']} (CLAUDE.md: drawn "
              f"sanitary ware keeps its type, place and footprint, within {WET_MOVE_MAX_M:g} m)"
              + note + "; drawn_footprint kept" + (f"; plan crop {crop}" if crop else ""))
    ev = _evidence(f, reason, CONF_GROUP)
    ev.update({"rule": WET_CLUSTER_RULE, "classifier": d.as_dict()})
    return {"type": d.type, "reason": reason, "evidence": ev, "footprint": dict(seat["footprint"]),
            "front_deg": seat["front_deg"],
            "drawn_part": {k: c[k] for k in ("center", "size", "rotation_deg")}}


def _allowed_or_all(building: dict, room: dict) -> set:
    """``plausibility.allowed_in`` of the room; every type when its rules cannot read it (logged)."""
    try:
        return set(PL.allowed_in(building, room))
    except (KeyError, TypeError, ValueError) as exc:
        log.warning("allowed_in(%s) failed (%s): every type is allowed there", room.get("id"), exc)
        return set(schemas.SIZE_OPTIONS)


def _seated_member(building: dict, f: dict, room: dict, ftype: str, mates: list[dict],
                   products: Optional[list] = None) -> Optional[dict]:
    """27 Oct 2026 (``ai_named_members``, ``fixture_seat`` rule 1): the product of the fixed type ``ftype`` seated in
    the drawn outline of ``f`` (its back on a wall of ``room`` and along it, clear of the room's other built fixed
    pieces and of the door swings, covering most of the outline), else None (no fixed type that stands on its own, or
    no such place)."""
    from shapely.geometry import Polygon

    from wenart.furniture import fixture_seat as FS
    from wenart.ingest.generic import reading as RD

    if ftype not in FS.SEAT_TYPES or len(room.get("polygon") or []) < 3:
        return None
    me = dict(f, type=ftype)
    # (28 Nov 2026, WET2-1: a washbasin the wet-room rule made of a code-typed counter is no fixed obstacle)
    obstacles = [FS.footprint_rect(g["footprint"]) for g in mates if g.get("build") is not False
                 and g.get("footprint") and g.get("type") in schemas.FIXED_TYPES and not FS.hosted_pair(me, g)
                 and not _vanity_of_counter(g)]
    swings = RD.swing_polys(building, room)

    def blocked(r) -> bool:
        poly = Polygon(r)
        return any(poly.intersection(s).area > RD.SWING_SHARE * poly.area for s in swings)

    return FS.seat(ftype, f["footprint"], room["polygon"], obstacles, blocked=blocked if swings else None,
                   products=products)


def _apply_ai_member(item: dict, prop: dict) -> None:
    """``ai_named_members``: the type (``type_method: inferred``, ``inferred`` with the reason and the evidence) and,
    for a drawn size outside the type's ranges, the real product size with ``adjusted_by_ai`` by code (``drawn_*``
    kept, the plan crop)."""
    item["type"] = prop["type"]
    item["type_method"] = INFER_METHOD_VALUE
    if prop.get("type_basis"):
        item["type_basis"] = prop["type_basis"]
    item["inferred"] = True
    item["inferred_reason"] = prop["reason"]
    item.setdefault("evidence", []).append(dict(prop["evidence"]))
    if item.get("build") is False and str(item.get("not_built_reason") or "").lower().startswith("untyped"):
        item["build"] = True
        item.pop("not_built_reason", None)
    if prop.get("in_counter"):
        # 30 Nov 2026 (B8 g): an appliance in a counter run's bay: typed, the run is built over it
        item.update(build=False, in_counter=prop["in_counter"],
                    not_built_reason=f"stands in the bay of {prop['in_counter']}: the counter run is built over it")
    if item.get("height") is None and schemas.HEIGHTS.get(prop["type"]) is not None:
        item["height"] = schemas.HEIGHTS[prop["type"]]
    if prop.get("footprint"):
        keep_drawn(item, "type", prop.get("drawn_type"), fill_silent=True)
        keep_drawn(item, "footprint", copy.deepcopy(item.get("footprint")), fill_silent=True)
        keep_drawn(item, "front_deg", item.get("front_deg"), fill_silent=True)
        keep_drawn(item, "height", None, fill_silent=True)
        before = copy.deepcopy(item.get("footprint"))
        item["footprint"] = dict(prop["footprint"])
        changed = {"type": prop.get("drawn_type"), "footprint": before}
        if prop.get("front_deg") is not None and item.get("front_deg") is None:
            # 27 Oct 2026: a seated fixture faces away from its wall (``_seated_member``)
            changed["front_deg"] = None
            item["front_deg"] = round(G.normalise_angle(float(prop["front_deg"])), 3)
        label = {"by": "code", "stage": "reading", "rule": prop.get("rule") or AI_MEMBER_METHOD,
                 "reason": prop["reason"], "changed": changed}
        if prop.get("crop"):
            label["crop"] = prop["crop"]
        merge_code_label(item, label)


def _wet_member_piece(b: dict, cluster: dict, extra: dict) -> dict:
    """28 Nov 2026 (round 5a3, A2): a further drawn fixture of a wet room's cluster as a piece of its own: from the
    documents (the cluster's vector evidence and the rule's), on its drawn sub-outline (``drawn_footprint``), the next
    free id of its level, ``split_from`` the cluster."""
    lid = cluster.get("level_id") or ""
    pattern = re.compile(rf"^f_{re.escape(lid)}_(\d+)$")
    n = max((int(m.group(1)) for f in b.get("furniture") or [] for m in [pattern.match(str(f.get("id") or ""))] if m),
            default=0) + 1
    vector = [dict(e) for e in cluster.get("evidence") or [] if isinstance(e, dict) and e.get("method") == "vector"][:1]
    part = extra["drawn_part"]
    piece = {"id": f"f_{lid}_{n:03d}", "level_id": lid, "room_id": cluster.get("room_id"), "type": extra["type"],
             "type_raw": None, "source": "from_documents", "footprint": dict(extra["footprint"]),
             "front_deg": round(G.normalise_angle(float(extra["front_deg"])), 3),
             "height": schemas.HEIGHTS.get(extra["type"]), "asset": None, "status": cluster.get("status") or "unverified",
             "type_method": INFER_METHOD_VALUE, "type_candidates": [], "build": True, "inferred": True,
             "inferred_reason": extra["reason"], "evidence": vector + [dict(extra["evidence"])],
             "drawn_type": "unknown", "drawn_front_deg": None, "drawn_height": None,
             "drawn_footprint": {"center": list(part["center"][:2]), "size": list(part["size"]),
                                 "rotation_deg": part["rotation_deg"]},
             "split_from": cluster["id"],
             "adjusted_by_ai": {"by": "code", "stage": "reading", "rule": WET_CLUSTER_RULE, "reason": extra["reason"],
                                "changed": {"type": "unknown", "split_from": cluster["id"]}}}
    return piece


def _product_distance(ftype: str, size) -> float:
    from wenart.furniture import sizes as SZ

    rng = SZ.real_range(ftype) or {}
    product = rng.get("product")
    if not product:
        return 9.0
    w, d = sorted(float(v) for v in size)
    pw, pd = sorted(float(v) for v in product[:2])
    return max(abs(math.log(max(w, 1e-3) / pw)), abs(math.log(max(d, 1e-3) / pd)))


def _group_wants(building: dict, room: dict) -> dict[str, list[str]]:
    """type -> one line per missing member of that type in the room's groups (``groups.group_members``) and in its
    unbuilt drawn groups (``groups.drawn_groups``, whose built anchor's group is in the first list already)."""
    wanted: dict[str, list[str]] = {}
    for g in GR.group_members(building, room["id"]):
        for miss in g.get("missing") or []:
            for t in str(miss).split("|"):
                wanted.setdefault(t, []).append(f"{g['group_id']} (anchor {g.get('anchor_id')}) misses {miss}")
    by_id = {f["id"]: f for f in building.get("furniture") or []}
    for g in GR.drawn_groups(building, room["id"]):        # drawn groups, built or not (an unbuilt sofa too)
        if g["built"].get(g["anchor_id"]):
            continue                                     # a built anchor's group is in group_members already
        anchor = by_id.get(g["anchor_id"])
        members = [by_id[m] for m in g["members"] if m in by_id]
        for miss in GR._expected_missing(g["template"], anchor, members, room, building):
            for t in str(miss).split("|"):
                wanted.setdefault(t, []).append(f"the drawn {g['template']} group of {g['anchor_id']} misses {miss}")
    return wanted


def _adopted(building: dict, piece: dict, room: dict, ftype: str, before: int) -> bool:
    """Fix round after P4a (module docstring): True when ``piece`` typed ``ftype`` (on a copy) lowers the count of
    ``ftype`` in the room's missing lists below ``before``: a group really takes it in."""
    trial_piece = dict(piece, type=ftype, type_method="group_member")
    if trial_piece.get("build") is False:
        trial_piece["build"] = True                     # untyped and unbuilt: built once typed (_apply_code_type)
        trial_piece.pop("not_built_reason", None)
    trial = dict(building, furniture=[trial_piece if f.get("id") == piece["id"] else f
                                      for f in building.get("furniture") or []])
    return len(_group_wants(trial, room).get(ftype, [])) < before


def _l_outline_waits(building: dict, piece: dict, room: dict) -> Optional[str]:
    """Fix round after P5 (module docstring): the id of an untyped drawn piece of ``room`` (not ``piece``) whose
    vector evidence notes the reader's L outline (``symbols.l_shape``: "L outline 4.38 x 1.97 m: main seat ..."): the
    context rule will make it the room's corner sofa, so the room does not miss its seating anchor. Else None."""
    for f in building.get("furniture") or []:
        if f.get("room_id") != room.get("id") or f.get("id") == piece.get("id") or not untyped_drawn(f):
            continue
        if any(isinstance(e, dict) and L_OUTLINE_NOTE.search(str(e.get("note") or ""))
               for e in f.get("evidence") or []):
            return str(f["id"])
    return None


def _seat_anchors(building: dict, room: dict) -> list[dict]:
    """The drawn or placed seating anchors (``groups.yaml`` seating anchor types) of ``room`` with a footprint."""
    types = set((GR.load_groups().get("seating") or {}).get("anchor", {}).get("types") or ("sofa", "sofa_corner"))
    return [f for f in building.get("furniture") or [] if f.get("room_id") == room.get("id") and f.get("type") in types
            and f.get("footprint") and not f.get("inferred_as") and not f.get("not_furniture")]


PILLOW_FRONT_NOTE = "head = side with >= 2 small closed shapes"   # symbols.front_candidates' bed-pillow rule


def _anchor_frames(anchor: dict) -> list[placer.Piece]:
    """The anchor as placer pieces in the frame of its front; without a front, both long sides are tried. A seat
    fronted by the reader's bed-pillow rule (a building read before this round: ``symbols`` keeps that rule to beds
    now; real04's oyun sofas faced away from their table) counts as without a front."""
    p = placer.drawn_piece(anchor)
    pillow = any(isinstance(e, dict) and PILLOW_FRONT_NOTE in str(e.get("note") or "")
                 for e in anchor.get("evidence") or [])
    if anchor.get("front_deg") is not None and not pillow:
        return [p]
    base = G.front_direction_deg(p.rotation_deg)
    turn = 0.0 if p.size[0] >= p.size[1] else 90.0           # the long side faces -Y after the turn
    out = []
    for extra in (0.0, 180.0):
        fp = dict(anchor["footprint"])
        rot, size = placer.front_frame(fp, G.normalise_angle(base + turn + extra))
        out.append(dataclasses.replace(p, rotation_deg=rot, size=size))
    return out


def coffee_zone_anchor(building: dict, piece: dict, room: dict) -> Optional[str]:
    """Fix round after P5 (module docstring): the id of the seating anchor whose coffee-table place ``piece`` stands
    in, else None. A straight sofa's place: in front of its front edge (the gap from the edge to the piece's near side
    within ``COFFEE_ZONE_GAP_M``) with the piece's centre inside the sofa's front-width band. A corner sofa's place:
    that, or its open corner (the centre inside the footprint box, at most ``COFFEE_IN_BODY`` of the piece inside the
    drawn L)."""
    from wenart.furniture import group_checks as GC

    try:
        poly = placer.drawn_piece(piece).polygon()
    except (KeyError, TypeError, ValueError):
        return None
    if poly.area <= 0:
        return None
    centre = (poly.centroid.x, poly.centroid.y)
    for anchor in _seat_anchors(building, room):
        if anchor.get("id") == piece.get("id"):
            continue
        try:
            frames = _anchor_frames(anchor)
        except (KeyError, TypeError, ValueError):
            continue
        for ap in frames:
            half_w, half_d = ap.size[0] / 2.0, ap.size[1] / 2.0
            x, y = GC.to_local(ap, centre)
            if abs(x) > half_w + 1e-9:
                continue                               # outside the anchor's front-width band
            if anchor.get("type") == "sofa_corner":
                # the open corner (inside the box, off the drawn L) or the strip in front of the box; a corner sofa
                # without its L (typed by code) holds its table in the box's open corner too (real03 f_L0_191)
                body = ap.polygon() if ap.shape == "L" else None
                if -half_d - COFFEE_ZONE_GAP_M[1] - 1e-9 <= y <= half_d + 1e-9 and (
                        body is None or poly.intersection(body).area <= COFFEE_IN_BODY * poly.area + 1e-9):
                    return str(anchor["id"])
                continue
            near = max(GC.to_local(ap, c)[1] for c in poly.exterior.coords)
            gap = -half_d - near                       # from the anchor's front edge to the piece's near side
            if COFFEE_ZONE_GAP_M[0] - 1e-9 <= gap <= COFFEE_ZONE_GAP_M[1] + 1e-9:
                return str(anchor["id"])
    return None


def tv_place_anchor(building: dict, piece: dict, room: dict) -> Optional[str]:
    """Fix round after P5 (module docstring): the id of the seating anchor that faces ``piece`` as its TV unit, else
    None: the piece has a side on a wall (``WALL_SIDE_M``), lies outside every seating anchor's box (at most
    ``COFFEE_IN_BODY`` of it inside), and stands in front of the anchor at least ``TV_MIN_M`` from its front edge,
    within ``TV_FACING_DEG`` of its front direction."""
    from wenart.furniture import group_checks as GC

    try:
        p = placer.drawn_piece(piece)
        poly = p.polygon()
    except (KeyError, TypeError, ValueError):
        return None
    if poly.area <= 0 or len(room.get("polygon") or []) < 3 or not _wall_sides(p, _room_ring(room)):
        return None
    anchors = _seat_anchors(building, room)
    for anchor in anchors:
        try:
            box = dataclasses.replace(placer.drawn_piece(anchor), shape=None).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if poly.intersection(box).area > COFFEE_IN_BODY * poly.area + 1e-9:
            return None                                # drawn inside a sofa's box: never its TV unit
    centre = (poly.centroid.x, poly.centroid.y)
    for anchor in anchors:
        if anchor.get("id") == piece.get("id"):
            continue
        try:
            frames = _anchor_frames(anchor)
        except (KeyError, TypeError, ValueError):
            continue
        for ap in frames:
            x, y = GC.to_local(ap, centre)
            along = -y - ap.size[1] / 2.0
            if along >= TV_MIN_M - 1e-9 and math.degrees(math.atan2(abs(x), -y)) <= TV_FACING_DEG + 1e-9:
                return str(anchor["id"])
    return None


ROLE_PLACES = {"table_coffee": coffee_zone_anchor, "tv_unit": tv_place_anchor}


def _role_place_ok(building: dict, piece: dict, room: dict, ftype: str) -> bool:
    """Fix round after P5 (module docstring): a seating partner typed by the group-member rule stands at its role's
    place (``ROLE_PLACES``: the coffee table in front of a seating anchor or in its open corner, the TV unit at a wall
    facing it); other types are not checked here (``_adopted`` checks that a group takes the piece in)."""
    check = ROLE_PLACES.get(ftype)
    return True if check is None else check(building, piece, room) is not None


def _needs_wardrobe(building: dict, room: dict) -> Optional[str]:
    """26 Oct 2026 (``_wardrobe_run_type``): why the room's program needs a wardrobe run, or None: a dressing room or
    walk-in closet (``program.room_kind`` ``dressing`` or ``program.dressing_room``: wardrobe runs along its walls), or
    a room kind whose required groups have a wardrobe anchor (a bedroom's storage) with no wardrobe built yet."""
    from wenart.furniture import program as PR

    kind = PR.room_kind(building, room)
    if kind == WARDROBE_ROOM or PR.dressing_room(building, room):
        return f"{room['id']} is a dressing room: its program puts wardrobe runs along its walls (groups.yaml dressing)"
    present = {f.get("type") for f in building.get("furniture") or [] if f.get("room_id") == room["id"]
               and f.get("build") is not False}
    if "wardrobe" in present:
        return None
    required = {g for g, req, _opts in PR._rows(kind, PR._area(room), placer.room_context(building, room).polygon,
                                                 building, room, room.get("room_subtype")) if req}
    for name, template in GR.load_groups().items():
        if name in required and template["layout"] == "anchored" and "wardrobe" in template["anchor"]["types"]:
            return f"the {kind} room misses its {name} anchor (wardrobe)"
    return None


def _wardrobe_candidate(piece: dict, room: dict) -> Optional[tuple[float, float, int]]:
    """``(length, depth, wall side index)`` of an untyped drawn footprint that can be a wardrobe run: its long side on a
    wall (``side_on_wall``), its length in the wardrobe's width range (``sizes``, +15 %), its depth in
    ``WARDROBE_DEPTH_M``; else None."""
    from wenart.furniture import sizes as SZ

    if not untyped_drawn(piece) or len(room.get("polygon") or []) < 3:
        return None
    w, d = (float(v) for v in piece["footprint"]["size"][:2])
    length, depth = max(w, d), min(w, d)
    rng = SZ.real_range("wardrobe") or {}
    lo, hi = rng.get("width") or (0.8, 3.2)
    if not (lo / 1.15 <= length <= hi * 1.15 and WARDROBE_DEPTH_M[0] - 1e-9 <= depth <= WARDROBE_DEPTH_M[1] + 1e-9):
        return None
    try:
        poly = placer.drawn_piece(piece).polygon()
    except (KeyError, TypeError, ValueError):
        return None
    ring = _room_ring(room)
    for k, (a, b) in enumerate(_sides(poly)):
        if abs(math.dist(a, b) - length) <= 0.02 and side_on_wall(a, b, ring):
            return length, depth, k
    return None


def _wardrobe_run_type(building: dict, piece: dict, room: dict) -> Optional[dict]:
    """26 Oct 2026 (module docstring, wardrobe runs; method ``group_member``): an untyped drawn footprint along a wall
    of a room whose program needs a wardrobe run (``_needs_wardrobe``), with a wardrobe run's length and a depth near a
    wardrobe's (``_wardrobe_candidate``), is a wardrobe: in a dressing room every such footprint, elsewhere only the
    room's one candidate. A depth outside the wardrobe's range is snapped to the product depth, the back kept on its
    wall (``snapped``: ``drawn_footprint`` kept, ``adjusted_by_ai`` by code); the front faces the room. An AI answer of
    another type the room holds and the size fits leaves it to the plan crop."""
    from wenart.furniture import sizes as SZ

    found = _wardrobe_candidate(piece, room)
    if found is None:
        return None
    why = _needs_wardrobe(building, room)
    if why is None:
        return None
    dressing = why.endswith("(groups.yaml dressing)")
    if not dressing:
        others = [f for f in building.get("furniture") or [] if f.get("room_id") == room["id"]
                  and f["id"] != piece["id"] and _wardrobe_candidate(f, room) is not None]
        if others:
            return None                                  # two candidates: the plan crop decides (AI)
    size = [float(v) for v in piece["footprint"]["size"]]
    allowed = PL.allowed_in(building, room) | {"wardrobe"}
    answers = {c.get("type") for c in piece.get("type_candidates") or [] if c.get("type")}
    # (a stair is typed by the stair rule from the drawing, never by an AI answer alone: hanger lines read as treads)
    if any(a not in (None, "unknown", "wardrobe", "stair") and a in allowed and SZ.fits(a, size, 0.15)
           for a in answers):
        return None
    length, depth, k = found
    rng = SZ.real_range("wardrobe") or {}
    dlo, dhi = rng.get("depth") or (0.5, 0.7)
    poly = placer.drawn_piece(piece).polygon()
    a, b = _sides(poly)[k]
    mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    c = poly.centroid
    ux, uy = c.x - mid[0], c.y - mid[1]
    n = math.hypot(ux, uy) or 1.0
    ux, uy = ux / n, uy / n
    front = round(G.normalise_angle(math.degrees(math.atan2(uy, ux))), 3)
    out_depth = depth if dlo - 1e-9 <= depth <= dhi + 1e-9 else float((rng.get("product") or (1.2, 0.6))[1])
    text = (f"wardrobe: {why}; the drawn {length:.2f} x {depth:.2f} m stands with its long side on a wall, its length "
            f"fits a wardrobe run ({_span_text(rng.get('width') or (0.8, 3.2))}) and its depth is a wardrobe's "
            f"({WARDROBE_DEPTH_M[0]:.2f}-{WARDROBE_DEPTH_M[1]:.2f} m drawn)")
    out = {"type": "wardrobe", "method": "group_member", "confidence": CONF_GROUP, "front_deg": front}
    if abs(out_depth - depth) > 1e-6:
        text += (f"; the depth is outside the wardrobe's range ({dlo:.2f}-{dhi:.2f} m): {out_depth:.2f} m, the back "
                 f"kept on its wall, drawn_footprint kept (CLAUDE.md: a real product size)")
        cx, cy = mid[0] + ux * out_depth / 2.0, mid[1] + uy * out_depth / 2.0
        w0, d0 = size
        new_size = [w0, out_depth] if w0 >= d0 else [out_depth, d0]
        out["footprint"] = {"center": [round(cx, 4), round(cy, 4)], "size": [round(new_size[0], 4),
                                                                              round(new_size[1], 4)],
                            "rotation_deg": piece["footprint"]["rotation_deg"]}
        out["snapped"] = True
    out["reason"] = text
    out["evidence"] = _evidence_code(piece, "group_member", text, CONF_GROUP, missing=[why], rule_detail=WARDROBE_RULE)
    return out


def _span_text(pair) -> str:
    return f"{float(pair[0]):.2f}-{float(pair[1]):.2f} m"


def _group_member_type(building: dict, piece: dict, room: dict) -> Optional[dict]:
    from wenart.furniture import program as PR
    from wenart.furniture import sizes as SZ

    wanted = _group_wants(building, room)
    by_group = {t: len(v) for t, v in wanted.items()}   # fix round after P4a: the groups' own count per type
    kind = PR.room_kind(building, room)
    present = {f.get("type") for f in building.get("furniture") or [] if f.get("room_id") == room["id"]
               and f.get("type") not in (None, "unknown") and f.get("build") is not False}
    required = {g for g, req, _opts in PR._rows(kind, PR._area(room), placer.room_context(building, room).polygon,
                                                 building, room, room.get("room_subtype")) if req}
    # Fix round after P5 (module docstring): an untyped L outline of the room is its corner sofa to be (the context
    # rule types it): the room does not miss its seating anchor, and no other footprint stands in for it.
    l_waits = _l_outline_waits(building, piece, room)
    # 26 Oct 2026 (zone labels): a footprint in a labelled zone of another kind ("YEMEK BÖLÜMÜ" in a salon) is never
    # the room kind's missing anchor (real06 f_L0_011, the round dining table, was "the living room's corner sofa")
    from wenart.furniture import names as NM

    zone = NM.zone_of(building, piece)
    foreign_zone = zone is not None and zone.get("kind") != kind
    for name, template in GR.load_groups().items():
        # Only the anchor of a group the room kind requires (a bedroom's bed, a living room's sofa): an optional
        # group's anchor (a dining table in a living room) is no evidence for a lone footprint.
        if name not in required or template["layout"] != "anchored" or foreign_zone:
            continue
        if l_waits is not None and "sofa_corner" in template["anchor"]["types"]:
            continue
        for t in template["anchor"]["types"]:
            if t not in present and not (set(template["anchor"]["types"]) & present):
                wanted.setdefault(t, []).append(f"the {kind} room misses its {name} anchor ({t})")
        # 27 Oct 2026 (pod run 091638, real06's r_L1_oda_2: an 11 m2 bedroom whose program asks for a double bed held
        # a drawn 1.90 x 0.90 m single bed, read as a "sofa"): the room's anchor is any of its anchor types
        # (``schemas.anchor_types``: a bedroom's double or single bed), so a drawn footprint of the other one is
        # the missing anchor too
        room_anchors = schemas.anchor_types(kind, room.get("room_subtype"))
        if set(template["anchor"]["types"]) & set(room_anchors) and not (set(room_anchors) & present):
            for t in room_anchors:
                wanted.setdefault(t, []).append(f"the {kind} room misses its anchor ({' | '.join(room_anchors)})")
    if not wanted:
        return None
    size = [float(v) for v in piece["footprint"]["size"]]
    allowed = PL.allowed_in(building, room) | set(schemas.allowed_types(kind, room.get("room_subtype")))
    fits = sorted(t for t in wanted if t in allowed and SZ.fits(t, size, 0.15))
    # 26 Oct 2026 (module docstring): a wall type needs its back on a wall, a round piece is no chair: else the next
    # type (real06: the 0.92 x 0.77 m armchair f_L1_020, drawn at 60.5 deg, was "the bedroom's missing wardrobe")
    fits = [t for t in fits if placeable(t, piece, room) is None]
    if not fits:
        return None
    # Fix round after P5 (module docstring): a coffee table or TV unit only where its role stands. A footprint that
    # fits such a role by size but stands elsewhere is left to the plan crop (AI), unless another role it fits by
    # size stands where it should (a table in front of the sofa that is also TV-unit sized); never another member.
    placed = [t for t in fits if _role_place_ok(building, piece, room, t)]
    if len(placed) < len(fits):
        if not any(t in ROLE_PLACES for t in placed):
            return None
        fits = placed
    # An AI pass named another type that fits the size and the shape (real02's sofa / kitchen_island): the plan
    # crop decides, not the group rule.
    answers = {c.get("type") for c in piece.get("type_candidates") or [] if c.get("type")}
    if any(a not in fits and a in schemas.SIZE_OPTIONS and SZ.fits(a, size, 0.15) and _shape_ok(a, size)
           for a in answers):
        return None
    if len(fits) > 1:
        ranked = sorted(fits, key=lambda t: (round(_product_distance(t, size), 4), t))
        best, second = ranked[0], ranked[1]
        if _product_distance(second, size) - _product_distance(best, size) < 0.15:
            return None                         # two members fit about equally: the plan crop decides (AI)
        fits = [best]
    ftype = fits[0]
    if by_group.get(ftype) and not _adopted(building, piece, room, ftype, by_group[ftype]):
        # fix round after P4a (module docstring): no group takes this footprint in (too far from the anchor that
        # misses the type, or nearer another one): the plan crop decides (AI), never one more member of that type
        return None
    text = (f"{ftype}: {'; '.join(wanted[ftype][:2])}, and the type's product range fits {size[0]:.2f} x "
            f"{size[1]:.2f} m (the only missing member of that size)")
    return {"type": ftype, "method": "group_member", "confidence": CONF_GROUP, "reason": text,
            "evidence": _evidence_code(piece, "group_member", text, CONF_GROUP, missing=wanted[ftype][:3])}


def text_vetoes(piece: dict, ftype: str) -> bool:
    """29 Nov 2026 (round 5a4; WET2-5's rule for every code path): a text drawn inside the piece (``drawn_texts``,
    ``wet_fixtures.TEXT_WORDS``: 'ELK.ŞOFBEN', 'LAVABO', 'KLOZET' ...) names a type other than ``ftype``: no code rule
    gives the piece ``ftype`` (real10's L-1 'Banyo': the water heater was typed a second washbasin by the group-member
    rule and copied to its twin). Round 5a4 review (M1): the text names the piece only when the piece fits the type it
    names (``wet_fixtures.text_excludes``): a heater word at a tub's end or on a counter run is something hung over it
    and vetoes nothing; a washer's or dishwasher's bay label keeps a sink or another appliance out of the bay."""
    from wenart.furniture import wet_fixtures as WF

    return WF.text_excludes(piece, ftype)


TEXT_INSIDE_TYPES = ("washing_machine", "washbasin", "toilet", "bathtub", "shower")   # furniture types a word names
TEXT_INSIDE_CONF = 0.9


def _text_inside_type(building: dict, piece: dict) -> Optional[dict]:
    """30 Nov 2026 (round 5c-B, B8 g; real14: 22 'Ç.M.' boxes left untyped): the one furniture type the words written
    inside the untyped drawn ``piece`` name, when its drawn outline fits that type (``wet_fixtures.piece_text_types``:
    the product range with the drawing tolerance; a word inside a bigger outline is a note, never a name). A box in a
    counter run's bay keeps the run built over it: typed, not built on its own (``in_counter``). None otherwise (a
    word naming no furniture type of the schema, a dishwasher or a boiler, stays the AI's or a note). Only a washing
    machine or a dishwasher (``BAY_APPLIANCES``) is ever in a bay, and only in a kitchen counter run or island
    (``BAY_HOSTS``): a basin in a cabinet, a WC over a rug stand on their own (the round's review, 4)."""
    from wenart.furniture import wet_fixtures as WF

    named = WF.piece_text_types(piece)
    if len(named) != 1 or named[0] not in TEXT_INSIDE_TYPES:
        return None
    ftype = named[0]
    word = next((t for t in piece.get("drawn_texts") or [] if isinstance(t, dict) and WF.text_types([t]) == [ftype]),
                {})
    size = [float(v) for v in piece["footprint"]["size"]]
    text = (f"{ftype}: the word {word.get('text')!r} written inside it names a {ftype}, and its drawn outline "
            f"{size[0]:.2f} x {size[1]:.2f} m fits one (within {WF.NAMED_TOLERANCE - 1:.0%})")
    out = {"type": ftype, "method": NAME_TEXT_METHOD, "confidence": TEXT_INSIDE_CONF, "reason": text,
           "evidence": {"file": ((piece.get("evidence") or [{}])[0] or {}).get("file", "documents"),
                        "method": "vector", "confidence": TEXT_INSIDE_CONF, "entity": word.get("id"),
                        "text": word.get("text"), "rule": "text_inside", "note": text}}
    try:
        poly = placer.drawn_piece(piece).polygon()
    except (KeyError, TypeError, ValueError):
        return out
    if ftype not in BAY_APPLIANCES:
        return out                     # a basin, a WC, a tub or a shower stands on its own, whatever is drawn round it
    # the round's review (4): only a floor appliance in a kitchen counter run's (or island's) bay is built over
    mates = [f for f in building.get("furniture") or [] if f.get("room_id") == piece.get("room_id")
             and f["id"] != piece["id"] and f.get("type") in BAY_HOSTS]
    host = _host_of(poly, mates)
    if host is not None:
        out.update(build=False, in_counter=host["id"],
                   reason=text + f"; it stands in the bay of {host['id']} ({host.get('type')}), which is built over it")
    return out


BAY_APPLIANCES = ("washing_machine", "dishwasher")   # floor appliances a counter run's bay holds (no gap for them)
BAY_HOSTS = ("kitchen_counter", "kitchen_island")


def counter_bay_appliances(building: dict, warn=lambda _m: None) -> list[str]:
    """30 Nov 2026 (round 5c-B, B8 g): a drawn floor appliance (``BAY_APPLIANCES``) standing in a built counter run's
    bay (``DETAIL_INSIDE`` of its drawn outline inside the run's) keeps its type and is not built on its own: the run is
    built over it (``modules.plan_kitchen_run`` makes no gap for it; built, it stood buried in the run, S2), whatever
    typed it (the words inside it, a twin, another level, the size). Returns the ids (in place; ``in_counter``)."""
    out = []
    for f in building.get("furniture") or []:
        if f.get("type") not in BAY_APPLIANCES or f.get("source") != "from_documents" or f.get("build") is False:
            continue
        try:
            poly = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        mates = [g for g in building.get("furniture") or [] if g.get("level_id") == f.get("level_id")
                 and g is not f and g.get("type") in BAY_HOSTS]
        host = _host_of(poly, mates)
        if host is None:
            continue
        f.update(build=False, in_counter=host["id"],
                 not_built_reason=f"stands in the bay of {host['id']} ({host.get('type')}): the run is built over it")
        out.append(f["id"])
        warn(f"{f['id']}: a {f['type']} in the bay of {host['id']}: typed, not built on its own (the run is built "
             f"over it)")
    return out


def type_by_code(building: dict, piece: dict) -> Optional[dict]:
    """``_type_by_code`` (below) unless a text drawn inside the piece names another type (``text_vetoes``, round 5a4:
    every code path, the copies of a twin or a level too): then code types nothing and the AI decides."""
    found = _type_by_code(building, piece)
    if found is not None and text_vetoes(piece, found["type"]):
        return None
    return found


def _type_by_code(building: dict, piece: dict) -> Optional[dict]:
    """Milestone 13 (§13.2): ``{"type", "method": twin | level | same_block | block | name_text | group_member,
    "evidence", "confidence", "reason", "front_deg"?, "footprint"?}`` for an untyped drawn footprint, or None when
    code cannot tell (the AI types it from the plan crop). The methods are tried in that order (the module
    docstring)."""
    if not untyped_drawn(piece):
        return None
    room = _rooms(building).get(piece.get("room_id") or "")
    if room is not None:
        found = _twin_type(building, piece, room)
        if found is not None:
            return found
    found = _level_type(building, piece, room)
    if found is not None:
        return found
    found = _same_block_type(building, piece)          # 26 Oct 2026: one block drawn again elsewhere, one type
    if found is not None:
        return found
    found = _text_inside_type(building, piece)          # 30 Nov 2026 (round 5c-B, B8 g): the word written inside it
    if found is not None:
        return found
    # An outline drawn around other pieces (a rug, a zone, a counter run) or a part inside a typed piece is no
    # furniture of its own: rules 1 and 1b of ``infer_types`` decide those, not a block word or a missing member.
    try:
        poly = placer.drawn_piece(piece).polygon()
    except (KeyError, TypeError, ValueError):
        return None
    mates = [f for f in building.get("furniture") or [] if f.get("room_id") == piece.get("room_id")
             and f["id"] != piece["id"]]
    if outline_holds(poly, mates) or _host_of(poly, mates) is not None:
        return None
    found = _block_type(building, piece, room)
    if found is None:
        found = _name_text(building, piece, room)[0]      # 26 Oct 2026: a furniture name written beside it
    if found is None:
        found = _zone_label_type(building, piece, room)   # 26 Oct 2026: a zone label of its room ("YEMEK BÖLÜMÜ")
    if found is None and room is not None:
        found = _group_member_type(building, piece, room)
    if found is None and room is not None:
        found = _wardrobe_run_type(building, piece, room)  # 26 Oct 2026: a wardrobe run the room's program needs
    if found is None:
        return None
    if room is not None and piece.get("front_deg") is None and found.get("front_deg") is None \
            and len(room.get("polygon") or []) >= 3:
        # The front as rule 4 gives it: the side opposite the only wall side, or towards the nearest partner.
        front = _code_front(building, piece, room, found["type"])
        if front is not None:
            found["front_deg"] = front
    return found


def code_types(building: dict) -> list[dict]:
    """Every untyped drawn piece code can type (``type_by_code``), as proposals ``{"piece_id", "type",
    "type_method", "reason", "confidence", "evidence", ...}``; applied in rounds on a working copy so chains resolve
    (a twin of a piece typed by another level). The building is unchanged."""
    work = copy.deepcopy(building)
    by_id = {f.get("id"): f for f in work.get("furniture") or []}
    out: list[dict] = []
    for _round in range(CODE_ROUNDS):
        found = 0
        for f in work.get("furniture") or []:
            if not untyped_drawn(f):
                continue
            prop = type_by_code(work, f)
            if prop is None:
                continue
            prop = dict(prop, piece_id=f["id"], type_method=prop["method"])
            src = by_id.get((prop.get("evidence") or {}).get("source_id"))
            if src is not None and ST.from_vision(src):
                prop["type_basis"] = ST.VISION_BASIS   # G3 fix round (F3): copied from a piece the vision answers typed
            _apply_code_type(f, prop, proposal=False)     # at once: a missing member is missing only once
            out.append(prop)
            found += 1
        if not found:
            break
    return out


def _apply_code_type(item: dict, prop: dict, proposal: bool) -> None:
    before = {"type": item.get("type"), "footprint": copy.deepcopy(item.get("footprint")),
              "front_deg": item.get("front_deg"), "height": item.get("height")}
    item["type"] = prop["type"]
    item["type_method"] = prop["type_method"]
    if prop.get("type_basis"):
        item["type_basis"] = prop["type_basis"]
    item["inferred"] = True
    item["inferred_reason"] = prop["reason"]
    item.setdefault("evidence", []).append(dict(prop["evidence"]))
    if item.get("build") is False and str(item.get("not_built_reason") or "").lower().startswith("untyped"):
        item["build"] = True
        item.pop("not_built_reason", None)
    if prop.get("in_counter"):
        # 30 Nov 2026 (B8 g): an appliance in a counter run's bay: typed, the run is built over it
        item.update(build=False, in_counter=prop["in_counter"],
                    not_built_reason=f"stands in the bay of {prop['in_counter']}: the counter run is built over it")
    if item.get("height") is None and schemas.HEIGHTS.get(prop["type"]) is not None:
        item["height"] = schemas.HEIGHTS[prop["type"]]
    if proposal:
        # The completion path: the locked check allows a typed unknown piece with its drawn footprint and status
        # as a validated change (``adjusted_by_ai`` with the reason and ``drawn_type``, ``locked._agent_problems``:
        # "a drawn unknown that was not built may be typed"); ``type_proposal`` keeps the Milestone 10 rule too.
        item["type_proposal"] = True
        if item.get("drawn_type") is None:
            item["drawn_type"] = "unknown"
        item["adjusted_by_ai"] = {"by": "code", "stage": "layout", "typed_by_code": prop["type_method"],
                                  "reason": f"typed {prop['type']} by code ({prop['type_method']}): {prop['reason']}"}
        return
    if prop["type_method"] in ("twin", "level", SAME_BLOCK_METHOD) and prop.get("source_status"):
        item["status"] = prop["source_status"]      # the same drawing as an agreed piece: its status
    if prop.get("footprint") and prop.get("snapped"):
        # 26 Oct 2026 (wardrobe runs): the drawn depth outside the type's range snapped to a real product's, the
        # drawn values kept (CLAUDE.md: a drawn size outside the product range ... ``adjusted_by_ai``)
        for key in ("type", "footprint", "front_deg", "height"):
            keep_drawn(item, key, before[key], fill_silent=True)
        merge_code_label(item, {"by": "code", "stage": "reading", "rule": WARDROBE_RULE, "reason": prop["reason"],
                                "changed": {"type": before["type"], "footprint": before["footprint"]}})
        item["front_deg"] = None                     # the snapped footprint's front (below)
    if prop.get("footprint"):
        item["footprint"] = dict(prop["footprint"])
    if prop.get("front_deg") is not None and item.get("front_deg") is None:
        if prop.get("footprint"):
            item["front_deg"] = round(float(prop["front_deg"]), 3)
        else:
            set_front(item, float(prop["front_deg"]))


def apply_code_types(building: dict, proposal: bool = False) -> tuple[dict, list[dict]]:
    """A copy of the building with ``code_types`` applied (``type_method`` the method, ``inferred`` with the
    evidence) and the proposals; ``proposal=True`` for the completion path (see the module docstring)."""
    props = code_types(building)
    b = copy.deepcopy(building)
    by_id = {f["id"]: f for f in b.get("furniture") or []}
    for prop in props:
        if prop["piece_id"] in by_id:
            _apply_code_type(by_id[prop["piece_id"]], prop, proposal)
    return b, props


def infer_types(building: dict) -> list[dict]:
    """``[{"piece_id", "type", "reason", "confidence", "evidence": {...}}]`` (proposals; the building is unchanged).
    Milestone 13: the code-typed pieces (``code_types``: ``type_method`` twin / level / block / group_member) come
    first; the rules below see the building with them applied."""
    coded = code_types(building)
    out = list(coded)
    if coded:
        building = apply_code_types(building)[0]
    # 26 Oct 2026: the member the room misses, named by the AI passes (answer or reason), before the size inference
    out += ai_named_members(building)
    done = {p["piece_id"] for p in out}
    rooms = _rooms(building)
    furniture = building.get("furniture") or []
    for item in furniture:
        if item["id"] in done:
            continue
        if item.get("type") != "unknown" or item.get("source") != "from_documents" or item.get("build") is False:
            continue
        room = rooms.get(item.get("room_id"))
        if room is None:
            continue
        piece = placer.drawn_piece(item)
        poly = piece.polygon()
        mates = [f for f in furniture if f.get("room_id") == room["id"] and f["id"] != item["id"]]
        # 27 Oct 2026: the small marks an outline holds (its cushions) never make it a rug; a small mark drawn on a
        # larger drawn outline is a detail of it, before any type fits its size (a 0.21 m "potted plant")
        held = outline_holds(poly, mates)
        drawn_host = drawn_host_of(item, poly, mates)
        if drawn_host is not None:
            reason = (f"drawn inside {drawn_host['type']} {drawn_host['id']} "
                      f"({_sorted_size(drawn_host)[1]:.2f} x {_sorted_size(drawn_host)[0]:.2f} m): a cushion, pillow or "
                      f"detail drawn on that piece, not a piece of its own (not built)")
            out.append({"piece_id": item["id"], "type": DETAIL_TYPE, "build": False, "reason": reason,
                        "confidence": CONF_OUTLINE, "evidence": _evidence(item, reason, CONF_OUTLINE),
                        "detail_of": drawn_host["id"]})
            continue
        # 5a3 (A3; 5a4: only the rug outline, never the size inference): a wet room's piece with a fixture's sign on
        # one of its outlines is no rug (``wet_cluster_members`` classifies it)
        if held and not wet_evidence(item, room) \
                and not any(f["type"] in schemas.FIXED_TYPES for f in mates if f["id"] in held):
            reason = (f"outline {piece.size[0]:.2f} x {piece.size[1]:.2f} m around {len(held)} other piece(s) "
                      f"({', '.join(held[:6])}): a rug or zone outline, not a piece (not built; the decor rules lay "
                      f"rugs under the groups)")
            out.append({"piece_id": item["id"], "type": OUTLINE_TYPE, "build": False, "reason": reason,
                        "confidence": CONF_OUTLINE, "evidence": _evidence(item, reason, CONF_OUTLINE)})
            continue
        ring = _room_ring(room)
        on_wall = bool(_wall_sides(piece, ring))
        others = [(f["type"], placer.drawn_piece(f, k)) for k, f in enumerate(mates)
                  if f.get("type") != "unknown" and f.get("build") is not False]
        if held:
            continue                       # an outline around fixed equipment: a counter run (split at ingest)
        host = _host_of(poly, mates)
        if host is not None:
            reason = (f"drawn inside {host['type']} {host['id']} ({DETAIL_INSIDE:.0%} or more of it): a detail of that "
                      f"piece (a sink bowl, an appliance front), not a piece of its own (not built)")
            out.append({"piece_id": item["id"], "type": DETAIL_TYPE, "build": False, "reason": reason,
                        "confidence": CONF_OUTLINE, "evidence": _evidence(item, reason, CONF_OUTLINE)})
            continue
        size_now = sorted(float(v) for v in item["footprint"]["size"])
        if (size_now[1] < MARK_SIDE_M or size_now[0] < MARK_THIN_M) and not any(
                PL._fits(t, size_now) for t in PL._size_table() if t not in SKIP_TYPES):
            reason = (f"{size_now[1]:.2f} x {size_now[0]:.2f} m fits no type and is "
                      + (f"smaller than {MARK_SIDE_M} m both ways" if size_now[1] < MARK_SIDE_M
                         else f"thinner than {MARK_THIN_M} m")
                      + ": a drawn mark (a tap, a valve, a threshold or shelf line), not a piece (not built)")
            out.append({"piece_id": item["id"], "type": DETAIL_TYPE, "build": False, "reason": reason,
                        "confidence": CONF_OUTLINE, "evidence": _evidence(item, reason, CONF_OUTLINE)})
            continue
        types = PL.room_types(building, room)
        rtype = " + ".join(types)
        if any(t in ("other", "unknown") for t in types):
            # A room of no known purpose (real02's play and rest room is "other") says nothing about its pieces: the
            # room rule does not narrow the types there.
            allowed = {t for t in schemas.SIZE_OPTIONS if t not in schemas.CHILD_ONLY_TYPES}
        else:
            allowed = PL.allowed_in(building, room)
        size = [float(v) for v in item["footprint"]["size"]]
        # 27 Oct 2026: a type whose labelled zone of the room lies elsewhere is not this piece's (names module)
        from wenart.furniture import names as NM
        elsewhere = NM.zone_types_elsewhere(building, item)
        sized = [t for t in allowed if t not in SKIP_TYPES and t in PL._size_table() and PL._fits(t, size)
                 and _shape_ok(t, size) and t not in elsewhere]
        # 26 Oct 2026 (module docstring): a wall type's back on a wall (within 5 deg), never a round chair
        fits = sorted(t for t in sized if _position_ok(t, piece, on_wall, others) and placeable(t, item, room) is None)
        fits = [t for t in fits if not text_vetoes(item, t)]   # 5a4: a text inside the piece keeps or decides its type
        answers = {c.get("type") for c in item.get("type_candidates") or []} - elsewhere
        named = sorted(answers & set(fits))
        # An AI pass named another type that fits the size and the room: the piece is ambiguous (real02's sofas in
        # the open kitchen: kitchen_island / sofa); the agent decides on the plan crop, nothing is inferred.
        rivals = sorted((answers & set(sized)) - set(fits[:1] if len(fits) == 1 else named[:1]))
        if rivals:
            continue
        if len(fits) == 1:
            ftype, conf = fits[0], CONF_ONE
            reason = (f"{ftype}: the only type whose size range fits {size[0]:.2f} x {size[1]:.2f} m, that a "
                      f"{rtype} room holds and whose position rule holds here")
        elif len(named) == 1:
            ftype, conf = named[0], CONF_NAMED
            reason = (f"{ftype}: named by an AI pass and the only named type that fits the size ({size[0]:.2f} x "
                      f"{size[1]:.2f} m), the {rtype} room and the position (others fitting: "
                      f"{', '.join(t for t in fits if t != ftype)})")
        else:
            continue
        partners = [o for t, o in others if t in schemas.orientation_rule(ftype)["partners"]]
        prop = {"piece_id": item["id"], "type": ftype, "reason": reason, "confidence": conf,
                "evidence": _evidence(item, reason, conf)}
        if len(fits) != 1:
            prop["type_basis"] = ST.VISION_BASIS   # G3 fix round (F3): a single AI pass named it: no structure reads it
        if item.get("front_deg") is None:
            front = _front_for(ftype, piece, ring, partners)
            if front is not None:
                prop["front_deg"] = front
        out.append(prop)
    # 26 Oct 2026 (names rule 1b): a furniture name text written on a piece the AI typed otherwise names it
    done = {p["piece_id"] for p in out}
    out += [p for p in name_text_retypes(building) if p["piece_id"] not in done]
    done = {p["piece_id"] for p in out}
    # fix round after P4a: the drawn nightstand-with-lamp symbols at a bed's head (module docstring)
    out += [p for p in nightstand_symbols(building) if p["piece_id"] not in done]
    # fix round after P5 (user decision of 22 Oct 2026): a seat drawn in a corner sofa's open corner is its table
    out += [p for p in corner_tables(building) if p["piece_id"] not in done]
    # 26 Oct 2026: a round "lamp" in the middle of three seats facing it is their table
    done = {p["piece_id"] for p in out}
    out += [p for p in ringed_tables(building) if p["piece_id"] not in done]
    # fix round after P6a: two overlapping drawn lamp (plant) symbols are one lamp (plant) drawn twice
    done = {p["piece_id"] for p in out}
    out += [p for p in duplicate_symbols(building) if p["piece_id"] not in done and p["kept_id"] not in done]
    # 28 Nov 2026 (round 5a fix-up; 5a2: after the detail, mark and rival rules): a wet room's untyped cluster is the
    # shower or bath the room misses, seated on its drawn fixture
    done = {p["piece_id"] for p in out}
    out += wet_cluster_members(building, done)
    return out


def _nightstand_size(size) -> bool:
    rng = PL.size_range("nightstand")
    if rng is None:
        return False
    (w0, w1), (d0, d1) = rng
    w, d = (float(v) for v in size)
    return (w0 <= w <= w1 and d0 <= d <= d1) or (w0 <= d <= w1 and d0 <= w <= d1)


def _crop_of(item: dict) -> Optional[str]:
    """The reading's plan crop of the piece's question (an AI evidence entry ``recognition:<key>``), else None."""
    for e in item.get("evidence") or []:
        entity = str((e or {}).get("entity") or "") if isinstance(e, dict) else ""
        if entity.startswith("recognition:") and len(entity) > len("recognition:"):
            return RECOGNITION_CROP.format(key=entity.split(":", 1)[1])
    return None


def nightstand_symbols(building: dict) -> list[dict]:
    """Fix round after P4a (module docstring): proposals ``{"piece_id", "type": "nightstand", "type_method":
    NIGHTSTAND_METHOD, "reason", "confidence", "evidence", "front_deg", "drawn_type", "bed_id", "side", "crop"}``
    for the drawn ``floor_lamp`` / ``side_table`` pieces of a nightstand's size standing beside a drawn bed's head
    (``group_checks.nightstand_place``: the back within ``nightstand_gap`` of the headboard line; the symbol from inside
    the bed block up to ``nightstand_gap`` outside the long side), one per free side and at most the bed's
    nightstands (``schemas.NIGHTSTANDS_PER_BED``); nearest first. Pure; the building is unchanged."""
    from wenart.furniture import group_checks as GC

    gap_max = float(GR.rule("nightstand_gap")["max"])
    furniture = building.get("furniture") or []
    out: list[dict] = []
    taken: set = set()
    for room in building.get("rooms") or []:
        items = [f for f in furniture if f.get("room_id") == room.get("id") and f.get("source") == "from_documents"
                 and f.get("build") is not False and f.get("footprint")]
        beds = sorted((f for f in items if schemas.NIGHTSTANDS_PER_BED.get(f.get("type"), 0) > 0),
                      key=lambda f: str(f["id"]))
        cands = [f for f in items if f.get("type") in NIGHTSTAND_SYMBOL_TYPES
                 and _nightstand_size(f["footprint"]["size"])]
        if not beds or not cands:
            continue
        stands = [f for f in items if f.get("type") == "nightstand"]
        for bed in beds:
            try:
                bp = placer.drawn_piece(bed)
            except (KeyError, TypeError, ValueError):
                continue
            half = bp.size[0] / 2.0

            def beside(f) -> Optional[dict]:
                try:
                    piece = placer.drawn_piece(f)
                except (KeyError, TypeError, ValueError):
                    return None
                xs = [abs(GC.to_local(bp, c)[0]) for c in piece.polygon().exterior.coords]
                if max(xs) < half - NIGHTSTAND_SIDE_IN_M or min(xs) > half + gap_max + 1e-9:
                    return None                     # not at the bed's long side (the middle of the bed, or too far)
                place = GC.nightstand_place(bp, piece)
                return place if place["head_offset_m"] <= gap_max + 1e-9 else None

            have = {pl["side"] for pl in (beside(f) for f in stands) if pl is not None}
            best: dict[str, tuple] = {}
            for f in cands:
                if f["id"] in taken:
                    continue
                pl = beside(f)
                if pl is None or pl["side"] in have:
                    continue
                key = (round(pl["head_offset_m"] + abs(pl["side_gap_m"]), 4), str(f["id"]))
                if pl["side"] not in best or key < best[pl["side"]][0]:
                    best[pl["side"]] = (key, f, pl)
            want = schemas.NIGHTSTANDS_PER_BED[bed["type"]] - len(have)
            front = bed.get("front_deg")
            if front is None:
                front = G.front_direction_deg(bp.rotation_deg)
            for side, (_key, f, pl) in sorted(best.items(), key=lambda kv: kv[1][0])[:max(0, want)]:
                taken.add(f["id"])
                w, d = (float(v) for v in f["footprint"]["size"])
                crop = _crop_of(f)
                text = (f"nightstand: a drawn {f['type']} of a nightstand's size ({w:.2f} x {d:.2f} m) at the {side} "
                        f"side of the drawn {bed['type']} {bed['id']}'s head (back {pl['head_offset_m']:.2f} m from "
                        f"the headboard line, {pl['side_gap_m']:.2f} m from the bed side; nightstand_gap "
                        f"{gap_max:.2f} m): the bed's nightstand drawn with its table lamp, not a floor lamp"
                        + (f" (plan crop {crop})" if crop else ""))
                ev = _evidence_code(f, NIGHTSTAND_METHOD, text, CONF_NIGHTSTAND, bed=bed["id"], side=side,
                                    drawn_type=f["type"])
                ev["rule"] = "furniture.infer.nightstand_symbols"
                if crop:
                    ev["crop"] = crop
                out.append({"piece_id": f["id"], "type": "nightstand", "type_method": NIGHTSTAND_METHOD,
                            "reason": text, "confidence": CONF_NIGHTSTAND, "evidence": ev,
                            "front_deg": round(float(front) % 360.0, 3), "drawn_type": f["type"], "bed_id": bed["id"],
                            "side": side, "crop": crop})
    return out


def _apply_nightstand(item: dict, prop: dict) -> None:
    """A nightstand symbol (``nightstand_symbols``): the type, the bed's front, ``inferred`` with the reason and
    ``adjusted_by_ai`` (``by: code``) with the drawn values kept (CLAUDE.md: every change keeps ``drawn_type``,
    ``drawn_footprint``, ``drawn_front_deg``, ``drawn_height`` and is labelled with the reason)."""
    keep_drawn(item, "type", item.get("type"), fill_silent=True)
    keep_drawn(item, "footprint", copy.deepcopy(item.get("footprint")), fill_silent=True)
    keep_drawn(item, "front_deg", item.get("front_deg"), fill_silent=True)
    keep_drawn(item, "height", item.get("height"), fill_silent=True)
    changed = {"type": item.get("type"), "front_deg": item.get("front_deg")}
    item["type"] = prop["type"]
    item["type_method"] = prop["type_method"]
    item["inferred"] = True
    item["inferred_reason"] = prop["reason"]
    item.setdefault("evidence", []).append(dict(prop["evidence"]))
    if prop.get("front_deg") is not None and (item.get("front_deg") is None or G.angle_difference_deg(
            float(item["front_deg"]), float(prop["front_deg"])) > 1.0):
        set_front(item, float(prop["front_deg"]))
    if isinstance(item.get("assumed"), list) and item.get("front_deg") is not None:
        item["assumed"] = [a for a in item["assumed"] if a != "front_deg"]
    label = {"by": "code", "stage": "reading", "rule": prop["type_method"], "reason": prop["reason"],
             "changed": changed}
    if prop.get("crop"):
        label["crop"] = prop["crop"]
    merge_code_label(item, label)           # fix round after P5, review: an earlier code record is kept


LABEL_MERGED_KEYS = ("reason", "changed", "rule", "rules", "crop", "by")


def merge_code_label(item: dict, label: dict) -> dict:
    """Fix round after P5 (22 Oct 2026), review (module docstring): ``label`` (a code record: ``by: code``, ``rule``,
    ``reason``, ``changed``, optional ``crop``) as the piece's ``adjusted_by_ai``, merged into an earlier code record
    instead of replacing it: the reasons joined ("<earlier>; <this>"), ``changed`` keeps the earliest value of every
    field, ``rules`` lists every rule in order, ``rule`` is this one, the earlier record's crop and other keys stay. An
    earlier record of an agent (``model``) or of another author (``by`` not code) is kept under ``previous`` (oldest
    first, as ``edit_ops._label`` keeps them). Returns the record set."""
    old = item.get("adjusted_by_ai") if isinstance(item.get("adjusted_by_ai"), dict) else None
    if not old:
        item["adjusted_by_ai"] = label
        return label
    if old.get("model") or old.get("by") not in (None, "code"):
        new = dict(label)
        previous = [copy.deepcopy(r) for r in old.get("previous") or [] if isinstance(r, dict)]
        previous.append({k: copy.deepcopy(v) for k, v in old.items() if k != "previous"})
        new["previous"] = previous
        item["adjusted_by_ai"] = new
        return new
    new = copy.deepcopy(old)
    new["by"] = "code"
    for k, v in label.items():
        if k not in LABEL_MERGED_KEYS:
            new.setdefault(k, copy.deepcopy(v))
    reasons = [r for r in (old.get("reason"), label.get("reason")) if r]
    if len(reasons) == 2 and reasons[0] == reasons[1]:
        reasons = reasons[:1]
    new["reason"] = "; ".join(str(r) for r in reasons)
    changed = dict(old.get("changed") or {})
    for k, v in (label.get("changed") or {}).items():
        changed.setdefault(k, copy.deepcopy(v))
    new["changed"] = changed
    rules = list(old.get("rules") or ([old["rule"]] if old.get("rule") else []))
    if label.get("rule") and label["rule"] not in rules:
        rules.append(label["rule"])
    if rules:
        new["rules"] = rules
    new["rule"] = label.get("rule") or old.get("rule")
    if not new.get("crop") and label.get("crop"):
        new["crop"] = label["crop"]
    item["adjusted_by_ai"] = new
    return new


def corner_tables(building: dict) -> list[dict]:
    """Fix round after P5 (module docstring; user decision of 22 Oct 2026): proposals ``{"piece_id", "type":
    "table_coffee", "type_method": CORNER_TABLE_METHOD, "reason", "confidence", "evidence", "drawn_type", "crop"}`` for
    the drawn seats (``CORNER_TABLE_FROM``, typed by the AI passes or by the group-member rule, never by a block name or
    a reading rule of the drawing) of a coffee table's size (``sizes.fits``, +15 %) that stand in the open corner of a
    built drawn L corner sofa of their room: the centre inside the sofa's box, at least ``CORNER_IN_BOX`` of the piece
    inside the box and at most ``COFFEE_IN_BODY`` inside the drawn L (the reading's notch rule). A seat cannot stand in
    another sofa's open corner. Fix round after P5, review: an ottoman only when the passes did not agree on it
    (``CORNER_OTTOMAN_FROM``). Pure; the building is unchanged."""
    from wenart.furniture import sizes as SZ

    furniture = building.get("furniture") or []
    out: list[dict] = []
    for f in furniture:
        if f.get("type") not in CORNER_TABLE_FROM or f.get("source") != "from_documents" or f.get("build") is False \
                or not f.get("footprint") or f.get("type_method") in ("block_name", "rule"):
            continue
        if f.get("type") == "ottoman" and f.get("type_method") not in CORNER_OTTOMAN_FROM:
            continue                    # fix round after P5, review: an agreed ottoman there is a normal design
        if not SZ.fits("table_coffee", [float(v) for v in f["footprint"]["size"]], 0.15):
            continue
        try:
            poly = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if poly.area <= 0:
            continue
        for s in furniture:
            if s.get("type") != "sofa_corner" or s.get("shape") != "L" or s.get("room_id") != f.get("room_id") \
                    or s.get("source") != "from_documents" or s.get("build") is False or not s.get("footprint"):
                continue
            try:
                sp = placer.drawn_piece(s)
            except (KeyError, TypeError, ValueError):
                continue
            box, body = dataclasses.replace(sp, shape=None).polygon(), sp.polygon()
            if not box.contains(poly.centroid) or poly.intersection(box).area < CORNER_IN_BOX * poly.area - 1e-9 \
                    or poly.intersection(body).area > COFFEE_IN_BODY * poly.area + 1e-9:
                continue
            crop = _crop_of(f)
            w, d = (float(v) for v in f["footprint"]["size"])
            text = (f"table_coffee: a drawn {f['type']} ({f.get('type_method')}) of a coffee table's size ({w:.2f} x "
                    f"{d:.2f} m) in the open corner of the drawn corner sofa {s['id']} "
                    f"({poly.intersection(body).area / poly.area:.0%} of it inside the L): the sofa's coffee table, "
                    f"not a seat" + (f" (plan crop {crop})" if crop else ""))
            ev = _evidence_code(f, CORNER_TABLE_METHOD, text, CONF_CORNER_TABLE, sofa=s["id"], drawn_type=f["type"])
            ev["rule"] = CORNER_TABLE_RULE
            if crop:
                ev["crop"] = crop
            out.append({"piece_id": f["id"], "type": "table_coffee", "type_method": CORNER_TABLE_METHOD,
                        "reason": text, "confidence": CONF_CORNER_TABLE, "evidence": ev, "drawn_type": f["type"],
                        "crop": crop})
            break
    return out


def ringed_tables(building: dict) -> list[dict]:
    """26 Oct 2026 (module docstring; CLAUDE.md "code may retype a drawn piece the vision models typed when its size,
    room and neighbours clearly say otherwise"): proposals ``{"piece_id", "type": "table_coffee", "type_method":
    RING_TABLE_METHOD, "reason", "confidence", "evidence", "drawn_type", "crop"}`` for a built drawn round piece
    (``shape: round``) of a coffee table's size typed as a lamp, side table, chair, ottoman or plant
    (``RING_TABLE_FROM``; never by a block name) with at least ``RING_SEATS_MIN`` drawn seats of its room around it:
    each within ``RING_REACH_M``, facing it within ``RING_FACING_DEG`` when it has a front, and no gap of
    ``RING_OPEN_DEG`` or more between their bearings (it stands in their middle). A lamp stands beside a seat, never
    in the middle of three. Pure; the building is unchanged."""
    from wenart.furniture import sizes as SZ

    furniture = building.get("furniture") or []
    out: list[dict] = []
    for f in furniture:
        if f.get("type") not in RING_TABLE_FROM or f.get("shape") != "round" or f.get("source") != "from_documents" \
                or f.get("build") is False or not f.get("footprint") or f.get("type_method") == "block_name":
            continue
        if not SZ.fits("table_coffee", [float(v) for v in f["footprint"]["size"]], 0.15):
            continue
        try:
            poly = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        c = poly.centroid
        seats = []
        for s in furniture:
            if s is f or s.get("room_id") != f.get("room_id") or s.get("type") not in RING_SEATS \
                    or s.get("build") is False or not s.get("footprint"):
                continue
            try:
                sp = placer.drawn_piece(s).polygon()
            except (KeyError, TypeError, ValueError):
                continue
            if sp.distance(poly) > RING_REACH_M + 1e-9:
                continue
            sc = sp.centroid
            to_table = math.degrees(math.atan2(c.y - sc.y, c.x - sc.x))
            if s.get("front_deg") is not None and \
                    G.angle_difference_deg(float(s["front_deg"]), to_table) > RING_FACING_DEG + 1e-9:
                continue
            seats.append((math.degrees(math.atan2(sc.y - c.y, sc.x - c.x)) % 360.0, str(s["id"])))
        if len(seats) < RING_SEATS_MIN:
            continue
        bearings = sorted(b for b, _sid in seats)
        gaps = [(bearings[(i + 1) % len(bearings)] - bearings[i]) % 360.0 for i in range(len(bearings))]
        if max(gaps) >= RING_OPEN_DEG - 1e-9:
            continue
        crop = _crop_of(f)
        ids = sorted(sid for _b, sid in seats)
        r = float((f.get("circle_fit") or {}).get("radius") or max(float(v) for v in f["footprint"]["size"]) / 2.0)
        text = (f"table_coffee: a drawn round {f['type']} ({f.get('type_method')}) {2 * r:.2f} m across with "
                f"{len(ids)} seats around it ({', '.join(ids)}) facing it: the table of the seating group, not a "
                f"{f['type'].replace('_', ' ')}" + (f" (plan crop {crop})" if crop else ""))
        ev = _evidence_code(f, RING_TABLE_METHOD, text, CONF_RING, seats=ids, drawn_type=f["type"])
        ev["rule"] = RING_TABLE_RULE
        if crop:
            ev["crop"] = crop
        out.append({"piece_id": f["id"], "type": "table_coffee", "type_method": RING_TABLE_METHOD, "reason": text,
                    "confidence": CONF_RING, "evidence": ev, "drawn_type": f["type"], "crop": crop})
    return out


CHAISE_RULE = "furniture.infer.chaise_sides"
CONF_CHAISE = 0.6


def chaise_sides(building: dict) -> list[dict]:
    """Fix round after P4b (module docstring): ``{"piece_id", "chaise_side", "chaise_depth", "reason", "evidence"}``
    for every built drawn ``sofa_corner`` without the drawing's L (no ``shape``, no ``chaise_side``) whose footprint
    box a drawn coffee table of its room reaches into, when the chaise on one side (``schemas.l_parts`` with the
    default seat depth and chaise width, in the piece's front frame) covers the table and the chaise on the other
    side leaves it free: that other side. Pure; the building is unchanged."""
    import dataclasses

    furniture = building.get("furniture") or []
    out: list[dict] = []
    for f in furniture:
        if f.get("type") != "sofa_corner" or f.get("source") != "from_documents" or f.get("build") is False:
            continue
        if f.get("shape") or f.get("chaise_side") or not f.get("footprint"):
            continue                                    # the drawing's L (reading.context_types) decides
        try:
            p = placer.drawn_piece(f)
        except (KeyError, TypeError, ValueError):
            continue
        box = p.polygon()
        tables = []
        for t in furniture:
            if t.get("room_id") != f.get("room_id") or t.get("type") != "table_coffee" or not t.get("footprint") \
                    or t.get("source") != "from_documents" or t.get("build") is False:
                continue
            try:
                tp = placer.drawn_piece(t).polygon()
            except (KeyError, TypeError, ValueError):
                continue
            if tp.intersection(box).area > placer.AREA_EPS:
                tables.append((str(t["id"]), tp))
        if not tables:
            continue
        cover = {}
        for side in ("right", "left"):
            lp = dataclasses.replace(p, shape="L", chaise_side=side, chaise_depth=p.size[1], seat_depth=None,
                                     chaise_width=None).polygon()
            cover[side] = sum(lp.intersection(tp).area for _tid, tp in tables)
        free = [side for side in ("right", "left") if cover[side] <= placer.AREA_EPS]
        if len(free) != 1:
            continue                                    # both sides free or both cover it: the documents decide
        side = free[0]
        other = "left" if side == "right" else "right"
        ids = ", ".join(tid for tid, _tp in tables)
        text = (f"chaise on the {side}: the drawing gives no L outline for {f['id']}, and a chaise on the {other} "
                f"would cover {cover[other]:.2f} m² of the drawn coffee table {ids}, which stands in the sofa's open "
                f"corner with the chaise on the {side}")
        ev = _evidence_code(f, "chaise_side", text, CONF_CHAISE, tables=[tid for tid, _tp in tables])
        ev["rule"] = CHAISE_RULE
        out.append({"piece_id": f["id"], "chaise_side": side, "chaise_depth": round(float(p.size[1]), 4),
                    "reason": text, "evidence": ev})
    return out


def apply_chaise_sides(building: dict, proposals: list[dict]) -> None:
    """Fix round after P4b: write ``chaise_sides`` proposals in place: ``shape: L``, ``chaise_side``, ``chaise_depth``
    (the footprint depth; seat depth and chaise width stay the schema defaults), ``inferred: true`` and the evidence
    (CLAUDE.md: where the documents are silent the AI infers and marks it ``inferred``)."""
    by_id = {f["id"]: f for f in building.get("furniture") or []}
    for prop in proposals:
        item = by_id.get(prop["piece_id"])
        if item is None or item.get("shape") or item.get("chaise_side"):
            continue
        item["shape"] = "L"
        item["chaise_side"] = prop["chaise_side"]
        item["chaise_depth"] = prop["chaise_depth"]
        item["inferred"] = True
        item.setdefault("evidence", []).append(dict(prop["evidence"]))


def _room_ring(room: dict):
    """The room outline as a shapely ring (CCW)."""
    from shapely.geometry import Polygon
    from shapely.geometry.polygon import orient

    poly = orient(RB.outline_polygon(room, "infer._room_ring"), 1.0)
    return poly.exterior


def duplicate_symbols(building: dict) -> list[dict]:
    """Fix round after P6a (module docstring): proposals ``{"piece_id", "type", "type_method":
    DUPLICATE_SYMBOL_METHOD, "build": False, "reason", "confidence", "evidence", "kept_id", "share", "crop"}`` for the
    built drawn pieces of a ``DUPLICATE_SYMBOL_TYPES`` type that lie at least ``DUPLICATE_SYMBOL_SHARE`` (of their own
    footprint, the smaller one) inside a larger built drawn piece of the same type and room (largest first, ties by
    id; a piece left out keeps no other piece out). Pure; the building is unchanged. Fix round after P6a (23 Oct 2026),
    review: a piece without its plan crop (``_crop_of``: a block-named symbol had no question) is never proposed, so
    no drawn piece is left out without the crop as evidence (CLAUDE.md)."""
    furniture = building.get("furniture") or []
    groups: dict = {}
    for f in furniture:
        if f.get("type") not in DUPLICATE_SYMBOL_TYPES or f.get("source") != "from_documents" \
                or f.get("build") is False or not f.get("footprint") or not f.get("room_id"):
            continue
        try:
            poly = placer.drawn_piece(f).polygon()
        except (KeyError, TypeError, ValueError):
            continue
        if poly.area > 0:
            groups.setdefault((f["room_id"], f["type"]), []).append((f, poly))
    out: list[dict] = []
    for (_room, ftype), items in sorted(groups.items()):
        items.sort(key=lambda fp: (-round(fp[1].area, 6), str(fp[0]["id"])))
        dropped: set = set()
        for i, (keep, kp) in enumerate(items):
            if keep["id"] in dropped:
                continue
            for other, op in items[i + 1:]:
                if other["id"] in dropped:
                    continue
                share = op.intersection(kp).area / op.area
                if share < DUPLICATE_SYMBOL_SHARE - 1e-9:
                    continue
                crop = _crop_of(other)
                if not crop:
                    continue                    # fix round after P6a, review: no removal without the plan crop
                dropped.add(other["id"])
                w, d = (float(v) for v in other["footprint"]["size"])
                kw, kd = (float(v) for v in keep["footprint"]["size"])
                text = (f"{ftype} {other['id']} ({w:.2f} x {d:.2f} m) is drawn {share:.0%} inside the larger "
                        f"{ftype} {keep['id']} ({kw:.2f} x {kd:.2f} m) of its room: one {ftype.replace('_', ' ')} "
                        f"drawn twice, not two (two {ftype.replace('_', ' ')}s never stand in each other); "
                        f"{keep['id']} stays, {other['id']} is not built" + (f" (plan crop {crop})" if crop else ""))
                ev = _evidence_code(other, DUPLICATE_SYMBOL_METHOD, text, CONF_DUPLICATE, kept=keep["id"],
                                    share=round(share, 3))
                ev["rule"] = DUPLICATE_SYMBOL_RULE
                if crop:
                    ev["crop"] = crop
                out.append({"piece_id": other["id"], "type": ftype, "type_method": DUPLICATE_SYMBOL_METHOD,
                            "build": False, "reason": text, "confidence": CONF_DUPLICATE, "evidence": ev,
                            "kept_id": keep["id"], "share": round(share, 3), "crop": crop})
    return out


def _apply_duplicate(item: dict, prop: dict) -> None:
    """A duplicate symbol (``duplicate_symbols``): not built, explained (``inferred_as: detail``), labelled
    ``adjusted_by_ai`` by code with the drawn values kept and the plan crop as evidence (CLAUDE.md: a drawn piece is
    removed only with its plan crop; every change keeps ``drawn_*`` and names its reason)."""
    keep_drawn(item, "type", item.get("type"), fill_silent=True)
    keep_drawn(item, "footprint", copy.deepcopy(item.get("footprint")), fill_silent=True)
    keep_drawn(item, "front_deg", item.get("front_deg"), fill_silent=True)
    keep_drawn(item, "height", item.get("height"), fill_silent=True)
    label = {"by": "code", "stage": "reading", "rule": DUPLICATE_SYMBOL_RULE, "reason": prop["reason"],
             "changed": {"build": True}, "not_furniture": "duplicate_symbol", "duplicate_of": prop["kept_id"]}
    if prop.get("crop"):
        label["crop"] = prop["crop"]
    merge_code_label(item, label)
    item.update(build=False, inferred=True, inferred_as=DETAIL_TYPE, inferred_reason=prop["reason"],
                not_built_reason=prop["reason"])
    item.setdefault("evidence", []).append(dict(prop["evidence"]))


# 30 Oct 2026 (lesson UL194, user on real04 run 20261030-112241-full: "I did not like this sofa": the open-kitchen salons'
# drawn 2.13 x 0.90 m sofas, given no front by the drawing, took the front "into the most open floor" along their length;
# the fit then saw a sofa 0.90 m wide and 2.13 m deep, no library sofa fitted and the parametric box was built): a piece
# this much longer than deep faces from one of its long sides
LONG_ASPECT = 1.3


def _long_side_turns(piece: placer.Piece) -> tuple[int, ...]:
    """The quarter turns from the footprint's own front (local -Y) a piece may face: the two long sides of an elongated
    piece (``LONG_ASPECT``), all four of a squarish one."""
    w, d = (float(v) for v in piece.size)
    if w >= LONG_ASPECT * d:
        return (0, 2)
    if d >= LONG_ASPECT * w:
        return (1, 3)
    return (0, 1, 2, 3)


def _on_long_side(piece: placer.Piece, deg: float) -> bool:
    """Whether a front at ``deg`` faces from a side ``_long_side_turns`` allows (UL194)."""
    base = G.front_direction_deg(piece.rotation_deg)
    return int(round(((float(deg) - base) % 360.0) / 90.0)) % 4 in _long_side_turns(piece)


# 30 Oct 2026 (lesson UL200, user on real04 run 20261030-112241-full: "Not all the bathrooms requires a bath sometimes a
# shower solution could be better solution": eight drawn 1.83 x 0.80 m footprints with no block name or label were all
# typed bathtubs by code, the room's missing bathing member of that size): a bath-sized footprint the code typed (a
# walk-in shower tray comes in that size too) keeps the bathtub only in the house's main bathrooms (on the level with
# the most bedrooms); the others become walk-in showers. A bathtub the drawing names (a block, a label, a text) stays.
BATH_STRONG_METHODS: tuple[str, ...] = ("block", "same_block", "block_name", NAME_TEXT_METHOD, ZONE_LABEL_METHOD)
BATH_WORDS: tuple[str, ...] = ("bath", "tub", "küvet", "kuvet", "jakuzi", "jacuzzi", "wanne")
BATH_OR_SHOWER_RULE = "infer.bath_or_shower"


def _bath_named(item: dict) -> bool:
    text = " ".join(str(item.get(k) or "") for k in ("type_raw", "label", "block_name")).lower()
    return item.get("type_method") in BATH_STRONG_METHODS or any(w in text for w in BATH_WORDS)


TUB_DRAWN_METHODS: tuple[str, ...] = ("ai_two_pass", "ai")   # typed from its outline
TUB_COPY_METHODS: tuple[str, ...] = ("twin", "level", "same_block")   # a copy: as drawn as its source (TUB-1)
TUB_DRAWN_SHAPES: tuple[str, ...] = ("round", "oval", "curved", "corner", "quarter", "l_shape")


def tub_drawn(item: dict, building: Optional[dict] = None, _seen: Optional[set] = None) -> bool:
    """27 Nov 2026 (audit fix round 5a, R18; the user's answer of 26 Nov "keep bathtub", UL397): the plan clearly draws a
    bathtub: its type comes from its drawn outline (the AI passes), its outline is curved (a corner tub: an arc or a
    circle among its strokes, or a round or corner shape), or a drain is drawn in it (``drain``, carried from the
    reader's details by the pipeline). 28 Nov 2026 (round 5a fix-up, TUB-1): a twin's, a storey's or a block's copy is
    as drawn as its source (followed in ``building``; without it a copy is not), so identical bathrooms of a typical
    floor stay alike. Only a bath-sized box the code typed by its size may become a walk-in shower (UL200)."""
    method = str(item.get("type_method") or "")
    if method in TUB_DRAWN_METHODS:
        return True
    if str(item.get("shape") or "").lower() in TUB_DRAWN_SHAPES or item.get("drain"):
        return True
    for e in item.get("evidence") or []:
        if isinstance(e, dict) and e.get("method") in ("vector", "raster") and \
                any(p.strip().upper().startswith(("ARC:", "CIRCLE:")) for p in str(e.get("entity") or "").split(",")):
            return True
    if method in TUB_COPY_METHODS and building is not None:
        seen = set(_seen or ()) | {item.get("id")}
        src_ids = [e.get("source_id") for e in item.get("evidence") or [] if isinstance(e, dict) and e.get("source_id")]
        by_id = {f.get("id"): f for f in building.get("furniture") or []}
        return any(tub_drawn(by_id[s], building, seen) for s in src_ids if s in by_id and s not in seen)
    return False


def bath_or_shower(building: dict) -> list[str]:
    """In place (UL200): the code-typed bathtubs outside the main bathrooms become walk-in showers (``adjusted_by_ai``
    by code, ``drawn_type`` and the drawn footprint kept); returns the reasons. The main bathrooms: the bathrooms with
    such a bathtub on the level with the most bedrooms (its rooms of type bedroom); with one bathroom of that kind the
    house keeps its bath. Off with the brief's ``bath_or_shower: keep``."""
    brief = (building.get("project") or {}).get("brief") or {}
    if str(brief.get("bath_or_shower") or "").strip().lower() in ("keep", "off", "false", "no"):
        return []
    rooms = {r.get("id"): r for r in building.get("rooms") or []}
    tubs = [f for f in building.get("furniture") or [] if f.get("type") == "bathtub" and f.get("build") is not False
            and f.get("source") == "from_documents" and not _bath_named(f) and not tub_drawn(f, building)
            and f.get("room_id") in rooms]
    if len({f["room_id"] for f in tubs}) < 2:
        return []
    beds: dict = {}
    for r in rooms.values():
        if r.get("room_type") == "bedroom":
            beds[r.get("level_id")] = beds.get(r.get("level_id"), 0) + 1
    levels = {rooms[f["room_id"]].get("level_id") for f in tubs}
    main = max(levels, key=lambda lv: (beds.get(lv, 0), str(lv))) if beds else None
    if main is None or not beds.get(main):
        return []
    out = []
    for f in tubs:
        lv = rooms[f["room_id"]].get("level_id")
        if lv == main:
            continue
        keep_drawn(f, "type", f.get("type"), fill_silent=True)
        keep_drawn(f, "footprint", copy.deepcopy(f.get("footprint")), fill_silent=True)
        keep_drawn(f, "front_deg", f.get("front_deg"), fill_silent=True)
        reason = (f"{f['id']}: a bath-sized footprint ({f['footprint']['size'][0]:.2f} x {f['footprint']['size'][1]:.2f} "
                  f"m) the drawing does not name a bath, in a bathroom off the bedrooms' level ({lv}; the main bathroom "
                  f"keeps its bath on {main}): a walk-in shower (UL200)")
        f["type"] = "shower"
        f["shower_kind"] = "walk_in"
        merge_code_label(f, {"by": "code", "stage": "layout", "rule": BATH_OR_SHOWER_RULE, "reason": reason,
                             "changed": {"type": "bathtub"}})
        out.append(reason)
    return out


SEAT_FRONT_REACH_M = 3.0          # missing_fronts: the open floor before a seat counted to this distance
SEAT_FRONT_PARTNER_W = 0.5         # ... plus this weight towards its nearest partner (cosine)


def _open_front(piece: placer.Piece, ring, partners: list[placer.Piece]) -> Optional[float]:
    """The quarter turn of ``piece`` that looks into the most open floor of its room (``ring``), towards its nearest
    partner when it has one (pure; 28 Oct 2026, user on real06: "Why this chair looking at the wall")."""
    from shapely.geometry import LineString, Point, Polygon

    room = Polygon(ring.coords)
    c = Point(piece.center)
    base = G.front_direction_deg(piece.rotation_deg)
    mate = min(partners, key=lambda h: h.polygon().distance(piece.polygon()), default=None)
    best = None
    for k in _long_side_turns(piece):                 # UL194: an elongated seat faces from a long side
        deg = G.normalise_angle(base + 90.0 * k)
        ux, uy = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        ray = LineString([(c.x, c.y), (c.x + ux * SEAT_FRONT_REACH_M, c.y + uy * SEAT_FRONT_REACH_M)])
        hit = ray.intersection(ring)
        free = SEAT_FRONT_REACH_M if hit.is_empty or not room.contains(c) else min(
            c.distance(Point(q)) for g in getattr(hit, "geoms", [hit]) for q in getattr(g, "coords", []))
        score = free
        if mate is not None:
            m = mate.polygon().centroid
            dx, dy = m.x - c.x, m.y - c.y
            d = math.hypot(dx, dy) or 1.0
            score += SEAT_FRONT_PARTNER_W * (ux * dx + uy * dy) / d
        if best is None or score > best[0] + 1e-9:
            best = (score, deg)
    return None if best is None else round(best[1], 3)


def missing_fronts(building: dict) -> list[str]:
    """Every drawn piece of a type with a front that has none gets the code front (mutated; 28 Oct 2026, user on real06:
    "Why this chair looking at the wall": the vision passes typed two armchairs of a reading corner without a front and
    the build gave one of them its model's default, facing the corner): ``_code_front`` (the side away from its only
    wall, or towards its partner), else for a seat the quarter turn into the most open floor (``_open_front``).
    Labelled ``adjusted_by_ai`` by code with ``drawn_front_deg`` kept (None). Returns the reasons."""
    rooms = _rooms(building)
    out = []
    for item in building.get("furniture") or []:
        if item.get("front_deg") is not None or item.get("build") is False or not item.get("footprint") \
                or item.get("type") in (None, "unknown") or item["type"] in schemas.FRONTLESS_TYPES:
            continue
        room = rooms.get(item.get("room_id") or "")
        if room is None or len(room.get("polygon") or []) < 3:
            continue
        front = _code_front(building, item, room, item["type"])
        how = "the side away from its wall or towards its partner"
        if front is not None and not _on_long_side(placer.drawn_piece(item), front):
            front = None                                  # UL194: never along an elongated piece's length
        if front is None and item["type"] in GROUP_SEATS + PARTNER_ONLY:
            mates = [f for f in building.get("furniture") or [] if f.get("room_id") == item.get("room_id")
                     and f["id"] != item["id"] and f.get("footprint") and f.get("build") is not False]
            partners = [placer.drawn_piece(f, k) for k, f in enumerate(mates)
                        if f.get("type") in tuple(schemas.orientation_rule(item["type"])["partners"]) + tuple(GROUP_SEATS)]
            front = _open_front(placer.drawn_piece(item), _room_ring(room), partners)
            how = "the side that looks into the most open floor, towards its partner"
        if front is None:
            continue
        keep_drawn(item, "front_deg", item.get("front_deg"), fill_silent=True)
        keep_drawn(item, "footprint", copy.deepcopy(item["footprint"]), fill_silent=True)
        set_front(item, front)
        reason = f"{item['id']} ({item['type']}) had no front: {how} ({item['front_deg']:.0f} deg)"
        merge_code_label(item, {"by": "code", "stage": "reading", "rule": "missing_front", "reason": reason,
                                "changed": {"front_deg": None}})
        out.append(reason)
    return out


def set_front(item: dict, front_deg: float) -> None:
    """Give a piece a front: the footprint turned by whole quarter turns so its local -Y faces ``front_deg``
    (``placer.front_frame``: same rectangle, size swapped on an odd turn)."""
    rot, size = placer.front_frame(item["footprint"], front_deg)
    item["footprint"] = dict(item["footprint"], rotation_deg=round(rot, 3), size=[round(size[0], 4),
                                                                                   round(size[1], 4)])
    item["front_deg"] = round(G.normalise_angle(front_deg), 3)


def apply_inferences(building: dict, proposals: list[dict]) -> dict:
    """A copy of the building with the proposals applied (``inferred: true``, evidence method ``inferred``)."""
    b = copy.deepcopy(building)
    by_id = {f["id"]: f for f in b.get("furniture") or []}
    for prop in proposals:
        item = by_id.get(prop["piece_id"])
        if item is None:
            continue
        if prop.get("type_method") in CODE_TYPE_METHODS:          # Milestone 13: typed by code
            _apply_code_type(item, prop, proposal=False)
            continue
        if prop.get("type_method") == NIGHTSTAND_METHOD:          # fix round after P4a: a nightstand symbol
            _apply_nightstand(item, prop)
            continue
        if prop.get("type_method") == NAME_RETYPE_METHOD:        # 26 Oct 2026: the name text written on it
            _apply_nightstand(item, dict(prop, type_method=NAME_TEXT_METHOD))
            continue
        if prop.get("type_method") in (AI_MEMBER_METHOD, WET_CLUSTER_METHOD):   # the missing member (AI named / the
            _apply_ai_member(item, prop)                                       # wet room's cluster, 28 Nov 2026)
            for extra in prop.get("extra_members") or []:                      # 5a3 (A2): its other drawn fixtures
                b["furniture"].append(_wet_member_piece(b, item, extra))
            continue
        if prop.get("type_method") in (CORNER_TABLE_METHOD, RING_TABLE_METHOD):   # a seating group's drawn table
            _apply_nightstand(item, prop)
            item["type_method"] = "inferred"                      # a schema value; the label names the rule
            continue
        if prop.get("type_method") == DUPLICATE_SYMBOL_METHOD:    # fix round after P6a: one symbol drawn twice
            _apply_duplicate(item, prop)
            continue
        ev = dict(prop.get("evidence") or _evidence(item, prop["reason"], float(prop.get("confidence", 0.5))))
        item.setdefault("evidence", []).append(ev)
        item["inferred"] = True
        item["inferred_reason"] = prop["reason"]
        if prop.get("build") is False or prop["type"] not in schemas.SIZE_OPTIONS:
            item["build"] = False
            item["inferred_as"] = prop["type"]
            if prop.get("detail_of"):                             # 27 Oct 2026: the drawn piece it is a mark of
                item["detail_of"] = prop["detail_of"]
            continue
        item["type"] = prop["type"]
        if prop.get("type_basis"):
            item["type_basis"] = prop["type_basis"]
        if prop.get("front_deg") is not None and item.get("front_deg") is None:
            set_front(item, float(prop["front_deg"]))
    return b
