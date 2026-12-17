"""Guards on the completion rules (12 Nov 2026; the coordinator: the building-sense audit rules are being verified
against every real and synthetic project by misfire hunters, and their amended guards are added here, without a
rewrite of the rules).

What: every change a completion rule makes (``wenart.ingest.completion``, ``core_rules``, ``sense_rules``) passes
``blocked(rule, building, item)`` first. ``RULES`` names each rule key with the audit rules it carries and what it
changes. A change is stopped, and logged in ``building["level_inference"]["guarded"]`` with the rule, its audit ids,
the item and the reason, when

- the rule is switched off: ``OFF`` (code), the environment variable ``WENART_RULES_OFF`` (a comma list of rule keys
  or audit ids, e.g. ``R19,core_gap``: a misfire hunt reads a project with a rule off), the brief's ``rules_off``
  (``building.project.brief``) or the building's ``level_inference.rules_off`` (a list, same form);
- the rule is a staged one (``STAGED``: written, not reviewed yet) and nothing switches it on: ``ON`` (code), the
  environment variable ``WENART_RULES_ON``, the brief's ``rules_on`` or ``level_inference.rules_on``. Code that
  branches on a staged rule asks ``active(rule, building)``;
- a guard in ``GUARDS[rule]`` returns a reason: ``def guard(building, item) -> Optional[str]``, registered with
  ``@guard("core_gap")`` or appended to ``GUARDS[key]``.

An item is a plain dict: ``level_id`` and the ids the change touches (``opening``, ``wall``, ``room``, ``lift``,
``stair``, ``space``, ``symbol``), plus the rule's own reason (``why``) where it has one. Every change a rule makes
also stays marked ``inferred`` or ``adjusted_by_ai`` (by code) with its reason, and the RC14 checks stay advisory.

Why: the audit's rules were written from 8 buildings; until the hunters have tested them on every project, each
rule's detection must be stoppable change by change with its reason on record, and a guard must drop in as one
function. No project data, no thresholds here.

How: pure Python; the log is deduplicated (a rule asked twice about the same item logs once).
"""
from __future__ import annotations

import json
import os
from typing import Callable, Optional

# rule key -> (audit rule ids, what the rule changes)
RULES = {
    "stair_box": (("R08",), "a stroke box the reading set aside as notation, with stair strokes inside, becomes the "
                            "missed stair"),
    "stair_typical_copy": (("R08",), "a copy of a typical floor takes its floor's stair"),
    "stair_signs": (("R08",), "a stair-size box beside the core with a well line or a break diagonal drawn in it is an "
                              "inferred stair (the coordinator's decision of 12 Nov 2026)"),
    # 19 Nov 2026 (merge of reader A: the landing door is the reader's one rule, twins.lift_doors): lift_door_unmark,
    # lift_door_merge, lift_door_remove, lift_door_retype and lift_door_add are gone with the completion's own steps
    "core_gap": (("R16",), "an unclassified gap between a flat's room and the common core is closed"),
    "entrance_refuse": (("R09",), "an entrance with a lost room label behind it, or from a wet room, is refused"),
    "entrance_add": (("R09", "R43"), "a building of several flats gets an inferred entrance into its core hall"),
    "entrance_tags": (("R37", "R09"), "an outer door tagged as a window is a window; an outer gap tagged as a door "
                                      "into a hall is the entrance door"),
    "exterior_flag": (("R14",), "a wall's exterior flag is set from the building outline"),
    "stair_over_nothing": (("R18", "R25"), "a stair with no storey over it is not built upward (audit real10-5)"),
    "shaft": (("R20",), "a small face named by a shaft word is a shaft with its slab voids"),
    "balcony_door": (("R27",), "a balcony with no door gets its window as a door, or an inferred door"),
    # 6 Dec 2026 (round B1: the drawing's balcony-door convention)
    "balcony_door_convention": (("R27-CONV",), "a drawing whose deeper balconies all lack a drawn door and whose "
                                               "openings onto them are one element kind drawn nowhere else draws its "
                                               "balcony door that way: every such opening is a balcony door"),
    # 22 Nov 2026 (S3, the user's pick "build S5, S3, S4, S6")
    "door_onto_nothing": (("R37",), "an upper-storey door onto nothing, with no swing or door block drawn, on a window "
                                     "layer or with a window's tag is a window (else a question)"),
    # 23 Nov 2026 (UL371, the user's C0097 on real15)
    "narrow_door": (("R37",), "an upper-storey door onto nothing narrower than any door (0.60 m), with no swing, door "
                              "block or door-high tag, is no door: the wall runs on"),
    "fire_stair_closed": (("R16",), "a fire stair's enclosure has no doorless opening: an empty gap in it is wall"),
    "light_well": (("R52",), "a face named by a light-well word is an open-air void through the storeys (UL334)"),
    "party_wall": (("R46", "R45"), "a wall on the side a party text names is a blank party wall"),
    "party_balcony": (("R46",), "a balcony on an attached side is cut at the party line or left out"),
    "below_ground": (("R24",), "a level, or a facade buried by soil labels or terrain, takes no inferred window or "
                              "balcony door (UL333)"),
    "window_inferred": (("R14", "R24", "R46"), "a habitable or wet room facing the outside on a plan that draws no "
                                                "window gets an inferred window (UL331)"),
    "balcony_door_inferred": (("R27",), "a habitable room onto a balcony on a plan that draws no window gets an "
                                        "inferred balcony door (UL331)"),
    # 5 Dec 2026 (round C2b: the census of round C2 found no glazing drawn where the loop's critic saw no window; the
    # coordinator's OK for inferred elements under the evidence rules)
    "window_inferred_partial": (("RC2B-WINDOW",), "a habitable room or kitchen with a free exterior face of 0.8 m or "
                                                  "more and no opening on any exterior face, on a level whose plan "
                                                  "draws windows elsewhere, gets one inferred window on its longest "
                                                  "free face (a balcony or terrace door counts as lit); a window the drawing shows and the reader missed (glazing strokes, a window block or a size tag in the face's band) is a reading miss: no window (drawn_not_read)"),
    "cantilever_drop": (("R10",), "a ground floor read from a typical floor leaves out the typical floor's balconies"),
    "storey_roof": (("R18",), "storeys added by the storey count get the default roof (round S8: the region's convention) over the new top storey"),
    "ground_cut": (("R10",), "a ground floor read from the typical plan is cut to the drawn footprint"),
    # 17 Dec 2026 (S12 review pass 1, M2: the column rule had no switch)
    "drawn_column": (("S12-COLUMN",), "a closed square or rectangle of column size on a structure layer is a column of the "
                                      "building, from the documents (it replaces the reader's wall stub of the same square)"),
    "footprint_corner": (("S12-COLUMN",), "a square of column size at a corner of a drawn closed footprint outline, on a "
                                          "layer that says nothing, is an inferred column"),
    "column_set": (("S12-COLUMN",), "three or more equal squares on one silent layer, aligned on an axis line and filled "
                                    "or in distinct places, are an inferred column grid"),
    # 17 Dec 2026 (S12 review pass 2, M4)
    "column_conflict": (("S12-COLUMN",), "a drawn column over a drawn stair or fixed equipment is a conflict of two drawn things: "
                                         "the stair or equipment wins, the column is not built (listed)"),
    "column_clearance": (("S12-COLUMN",), "a drawn piece of furniture a column stands in is moved clear by at most 0.5 m along "
                                          "its axes when the placement checks pass (adjusted_by_ai, drawn footprint kept)"),
    "entrance_hall": (("R43",), "an inferred ground floor whose core reaches no street gets an entrance hall from the "
                                "street facade into the core"),
    "copy_door_window": (("R10",), "a door of a copied storey from a room to the true outside becomes a window of its "
                                   "width; one with the outside on both sides is removed (its wall a facade remnant)"),
    "ground_doors": (("R04", "R03"), "a section ground that buries a storey with drawn outer doors is refused; the drawn "
                                     "line beside the doors at grade, or an assumed ground with a question, replaces it"),
    "core_flat_door": (("R09",), "a door from the common core into a flat's habitable room that has its own door from "
                                 "the flat's hall is refused (removed into openings_merged, the wall kept)"),
    "basement_footprint": (("R10",), "a basement a document lists and no plan draws is built as the ground floor's "
                                        "footprint with its core (stairs, lifts), no window, no outside door"),
    "roof_storey": (("R07",), "a roof storey the sections name at its floor mark and no plan draws is built as the top storey's "
                              "outline (cut to the roof's footprint where a roof plan gives it) with its core and one attic "
                              "space, no window (round S17)"),
    # 20 Nov 2026 (real20's 16-degree street facade read as axis stubs; the user: "focus on real structural problems")
    "angled_wall": (("R35",), "a wall drawn at an angle off the plan's axes stays at its angle: its face pair is one "
                              "wall at that angle, and the gaps of its line are read in its own frame; the same switch stops "
                              "the recess cut and the filter that leaves the mouth of a porch with a door set back in "
                              "it unbridged"),
    # 3 Dec 2026 (round G3, W2 angled walls: the bench census, 886 errors in 38 of 107 buildings)
    "angled_frames": (("R35",), "the wall material along each drawn direction off the plan's frame (0.6 m "
                                     "of faces) is decomposed in that direction's own frame, as the plan's frame is: "
                                     "corner blocks, junctions, short piers and wall ends of a wing drawn at an angle "
                                     "are walls at its angle, not axis steps or dropped pieces"),
    "angled_leaves": (("R35",), "a piece at an angle hinged at a door swing's centre and as long as its radius is "
                                     "the door's leaf drawn open on a wall layer, never a wall (R35 and the angled "
                                     "frames)"),
    "angled_junctions": (("R35",), "wall material no angled frame's faces bound on both sides, with a face of the "
                                   "plan's frame nearly as near as the nearest face (a junction, an axis wall's end), "
                                   "stays with the plan's frame"),
    "angled_end_gaps": (("R35",), "a wall piece at an angle shorter than a listed wall (0.30 m and 1.5 x its "
                                  "thickness: a junction's remnant) gives no direction: the angled pass extends no such "
                                  "piece to host a door and no wide-gap bridge runs from its end"),
    "angled_end_hits": (("R35",), "an axis wall's free end cast along its line meets walls at an angle too: a door with "
                                  "a drawn swing between it and an angled wall's face is hosted by the axis wall up to "
                                  "that face"),
    # 3 Dec 2026 (round G3, W2 door fix round: real10 L-1's entrance door in its 135-degree gap lost by the merged code)
    "angled_door_gaps": (("R35",), "a door whose own drawn swing closes along an end gap of a wall at an angle (hinged "
                                   "at the gap's end, its closed leaf along the gap) is that gap's door: the angled pass "
                                   "keeps it, and the piece the gap is cast from hosts it however short"),
    "angled_door_misfit": (("R35",), "a door swing closing along a wall at an angle and not along the plan-frame gap "
                                     "that catches it (or with no wall at its hinge along it) is left to the angled "
                                     "frame; read again as before when no angled pass reads it (with angled_door_gaps)"),
    "angled_door_spans": (("R35",), "an angled frame reads a door drawn between two jambs of material with no wall "
                                    "piece on its line as a wall of openings in its own directions (W4, doors only; "
                                    "with angled_door_gaps)"),
    "angled_door_hits": (("R35",), "an angled frame's free end cast along its line meets walls of other directions "
                                   "too, for a door with a drawn swing only (with angled_door_gaps)"),
    # 13 Dec 2026 (round S2, review pass 2: the ring of real17's attic)
    "open_ring": (("S2-RING",), "an unnamed band round the top storey's rooms (no disc of 1.5 m fits, nothing typed in it, no drawn "
                            "window or door in its outer edge) is the storey's terrace, no indoor room"),
    "angled_facades": (("R35",), "the frame lines of a glazed facade may run along every wall direction the plan "
                                      "holds (a wing or a bay drawn at an angle), not only the plan's dominant one, and "
                                      "a link along such a direction is straight"),
    # 20 Nov 2026 (real20's kitchen-to-balcony door: its gap closed by the wall's cut lines, a door block with no arc)
    "cut_span_door": (("R53",), "a door size tag or door block at a wall span framed by two jamb lines across the wall "
                                "with door strokes inside is that door: the lines along it are the section edge"),
    # 28 Nov 2026 (audit fix round 5a fix-up, ENTRANCES-13): the round's rules, under the audit plan's own ids (A-R08,
    # A-R09, A-R16: the audit of 26 Nov 2026 numbers its rules apart from the building-sense audit's R08 / R16 above)
    "open_porch": (("A-R08",), "a facade gap at the floor with a mark or steps in front of it, into a small unlabelled "
                               "recess, is the open mouth of a covered porch"),
    "facade_gap_entrance": (("A-R08",), "a facade gap at the floor with a mark or steps in front of it is an entrance "
                                        "door"),
    "entrance_word_main": (("A-R08",), "a drawn entrance word or an open porch names the building's main entrance"),
    "size_tag_door": (("A-R09",), "a size tag makes a window a glazed door onto a balcony or terrace, or where its "
                                  "own evidence says door"),
    "outdoor_unreached": (("A-R16",), "an outdoor space no door reaches is a finding (a probable balcony door named)"),
    # 2 Dec 2026 (round G3, part 1; the user: "Forget about superficial fixes ... focus on real structural problems")
    "g3_tie_rule": (("G3-TIE",), "of wall parts of one area and outline the main one is the winner by a real margin of "
                                 "the other levels, the room labels, the names, the faces and the middle (else asked)"),
    # 6 Dec 2026 (round W1: real16's three refused parts stood as 271 walls and 125 openings with no room)
    "part_refused_whole": (("W1-PARTS",), "a wall part rule R1 does not build is not built at all: none of its walls, "
                                          "openings, stairs, labels or dimension texts enters the level, which is "
                                          "closed, marked and judged on the built parts only; the part's elements stay "
                                          "as evidence in its record (``wall_parts``) and the brief may answer what it is"),
    "g3_tie_title": (("G3-TITLE",), "of wall parts of one area the ones nearest the level's own title stay at the top "
                                    "(a page that holds another drawing beside the level's)"),
    "g3_stack_registered": (("G3-STACK",), "only levels whose registration holds lay their footprints on the others (the "
                                           "stack that picks the main wall part)"),
    "w7_thin_partition": (("G3-W7",), "a thin partition drawn as face lines without fill, between walls at both ends "
                                      "and parting two labelled rooms, is a wall of its drawn thickness"),
    "w4_own_band": (("G3-W4",), "a door of a wall made of openings drawn in a wall thinner than the wall of its line "
                                "beyond the jamb keeps its own wall's band: the two are not joined"),
    "g3_enclosure_faces": (("G3-ENC",), "a small labelled room carved from its drawn outline (a WC, a shower, a storeroom) "
                                        "takes its sides from the storey's drawn wall faces where they are drawn"),
    "g3_structure_without_vision": (("G3-VIS",), "the rooms and walls of a level read the code's own furniture types: a "
                                                 "type only the vision answers gave changes no wall and no room"),
    # 3 Dec 2026 (G3 fix round, F10: the copy rule had no switch)
    "g3_copy_same_rooms": (("G3-COPY",), "a floor is a copy of its typical floor (furnished as it, looked at and walked "
                                         "as it) only when both have the same rooms"),
    # 3 Dec 2026 (round G4: thin partitions drawn as two unfilled lines; the user: "All fixes must be general")
    "g4_thin_drafted": (("G4-DRAFT",), "a thin band drawn as the drawing's walls, joined to walls or partitions at both "
                                       "ends, that closes two plausible rooms each with its own access and has no "
                                       "counter-evidence beside it is a wall (no room label needed)"),
    "g4_thin_door": (("G4-DOOR",), "a thin band drawn as the drawing's walls with a door hinged at its end or in its own "
                                   "gap (one leaf or two) and no counter-evidence is a wall (no room label needed)"),
    "g4_thin_passage": (("G4-PASS",), "a thin band's end facing wall material across an open passage (0.6 to 1.3 m along "
                                      "its line, nothing drawn in it) is joined, not free; the passage parts the rooms"),
    "g4_thin_narrow": (("G4-NARROW",), "two unfilled face lines 3.5 to 5 cm apart are a thin band candidate too"),
    "g4_thin_window": (("G4-WINDOW",), "a thin band's end facing wall material across a gap that holds a window's frame "
                                       "or glass lines along the band's line is joined, not free; the window closes the "
                                       "room"),
    "g4_thin_multiline": (("G4-MULTI",), "a thin band beside another that shares its face line (three or more parallel "
                                         "lines), drawn inside a small block, or lying on a wall already read is a "
                                         "symbol's lines or a wall's face or finish, never a partition by G4"),
    "g4_thin_edge": (("G4-EDGE",), "a thin band drawn as the drawing's walls, joined at both ends, between a plausible "
                                   "room with its own access and the outside (a thin outer wall, a balcony's parapet) "
                                   "with no counter-evidence is a wall"),
    # 4 Dec 2026 (round B2: the room check of the thin partitions judged against the drawing; the user: "We need bigger
    # general improvements")
    "rb2_room_check": (("RB2-CHECK",), "a level read with thin partitions is judged against the drawing and the rooms, not "
                                       "against the reading without them: no room label lost, no two labelled rooms "
                                       "merged, the outer walls closed, no drawn wall lost, no wall added off the drawn "
                                       "lines, every door and window kept and standing in a wall"),
    # 5 Dec 2026 (round B3: the review of B2's points, the outer-wall re-read faults, the thin-partition decider; the
    # user: "We need bigger general improvements")
    "rb3_rc_passages": (("RB3-PASSAGE",), "the measured room check keeps every open passage beyond the thin partitions "
                                          "too (a doorway is never closed by inferred wall material under the "
                                          "allowance)"),
    "rb3_rc_hosted": (("RB3-HOSTED",), "the measured room check keeps every door and window that stood in a wall "
                                       "standing in a wall, the kept ones as well as the new ones"),
    "rb3_facade_thickness": (("RB3-FACADE-T",), "an inferred facade wall takes the thickness of the drawn walls that "
                                                "continue it (on its line, on the same side of the room), else the "
                                                "level's outer walls', never of walls meeting it end-on"),
    "rb3_glazed_keep": (("RB3-GLAZED",), "a room whose facade is a run of window or glass frames on its outline is "
                                         "closed along those frames and keeps their windows whatever band closes the "
                                         "outer ring outside it"),
    "rb3_thin_decider": (("RB3-DECIDER",), "the thin-wall candidates are decided by the model learned from the "
                                           "bench truth and the user's corrections, read in its order within the "
                                           "level's read budget; a pair on a dimension or axis layer, on a wall "
                                           "already read or across an opening stays refused"),
    # 5 Dec 2026 (round C1: real17's shower doors, the openings' cut lines; the coordinator's diagnosis)
    "cut_line_openings": (("RC1-CUTLINE",), "a drawing that marks its openings with a pair of cut lines on the two wall "
                                            "faces, jamb to jamb (a census of the layer's pairs against the read "
                                            "openings), has a lone pair of them, with no wall of another layer along "
                                            "it, read as an opening span of its wall, typed by the normal gap rules"),
    # robustness round R1 (4 Dec 2026): no building lost to a crash
    "r1_outline_sound": (("R1-OUTLINE",), "a wall outline traced at any angle that does not close or crosses itself is "
                                          "made again (one direction family turned onto the axes, else the union "
                                          "snapped to 1 micrometre)"),
    "r1_overlay_snap": (("R1-OVERLAY",), "a shape operation GEOS cannot finish on a turned or nearly degenerate outline "
                                         "is made again on valid inputs snapped to a 1 micrometre grid"),
    "r1_stage_failed": (("R1-STAGE",), "an optional inference stage that still fails is left out with a stage_failed "
                                       "finding (the stage, the error class, the level); the levels keep their walls, "
                                       "rooms and openings"),
    # 4 Dec 2026 (round A: layer-free reading by stroke roles, ``generic.stroke_roles``; lessons: roles come from
    # geometry where names say nothing, colour is never a role)
    "stroke_roles": (("RA-SR",), "each stroke on a layer that says nothing (\"0\", none, pen numbers) gets a role from "
                                 "its geometry that the layer-role rules read (role_source geometry); named strokes keep "
                                 "their reading and are audited (the name against the geometry)"),
    "sr_window": (("RA-WIN",), "three to five equal parallel lines evenly across a wall-thick band, closed at both ends "
                               "by a jamb or by the wall's faces running on, are a window's lines"),
    "sr_poche": (("RA-POCHE",), "a pattern hatch shaped like a band (or on drawn face lines) is wall fill (a small squat "
                                "one a column), filled, with the outline on its boundary"),
    "sr_residue_pairs": (("RA-RESIDUE",), "on a page given stroke roles, face pairs are still read on the strokes left "
                                          "without a role when the wall fill already closes the rooms"),
    "sr_stair": (("RA-STAIR",), "four or more equal parallel lines at a tread's pitch, long enough or between stringers, "
                                "are a stair's treads, with their stringers and box"),
    "sr_door": (("RA-DOOR",), "a quarter arc of a door's radius and the straight leaf from its centre are a door"),
    "sr_fixture": (("RA-FIX",), "a closed box no hatch fills, a fixture's size and not part of a wall run, is sanitary "
                                "ware when it holds a circle, an arc or a box, else furniture"),
    "sr_name_conflict": (("RA-CONFLICT",), "a window bundle, a door leaf at its arc or a tread run drawn on a wall layer "
                                           "never becomes wall faces (the face-pair step only; the name is kept)"),
    "sr_pdf": (("RA-PDF",), "the stroke-role pass also runs on vector PDF pages"),
    "framed_jamb_structure": (("RA-JAMB",), "a window frame's jambs may be drawn on a structure layer (a column or a "
                                            "concrete wall), not only on a wall layer"),
    "stroke_linetype": (("RA-LT",), "a stroke keeps its linetype and dash pattern in page metres"),
    # round A2 (4 Dec 2026: stroke roles learned from real drawings' own layer names, ``generic.stroke_learn``)
    "sr_block_vote": (("RA2-BLOCK",), "the strokes of a block whose name says door, window, stair, sanitary ware or "
                                      "furniture (the layer-name words and the block words, view and building-part "
                                      "words stripped, never a drawing's annotation, the innermost named block of a "
                                      "chain deciding) take that role on a layer that says nothing, unless the block "
                                      "is larger than its object (a room or a building part, logged; a run up to 1 m "
                                      "deep may be long) or the stroke is a wall's face in its context (both faces "
                                      "meet a wall)"),
    "sr_block_symbol": (("RA2-SYMBOL",), "the strokes of one block definition inserted three times or more whose name "
                                         "says nothing are a symbol (never wall faces), unless it is structure (a "
                                         "filled or hatched outline, a bare column box, a band one wall thickness "
                                         "wide) or as big as a building part"),
    "sr_fixture_no_window": (("RA2-FIXWIN",), "a counter, an appliance or a fixture the stroke-role pass recognised "
                                              "(furniture or sanitary ware by a fixture motif or a block name) has no "
                                              "line of a window in a wall gap"),
    "sr_verifier": (("RA2-VERIFY",), "a window, stair or fixture candidate on a layer that says nothing takes its role "
                                     "only when the verifier learned from real drawings' layer names accepts it (the "
                                     "roles whose precision reached .90 both leave-one-project-out and "
                                     "leave-one-group-out, a building or an office held out)"),
    # staged rules (``STAGED``): written and tested, off until their review (the coordinator, 13 Nov 2026)
    "exterior_spans": (("R14",), "the exterior flag is read per stretch of a wall before the windows; a level or a "
                                 "stretch that does not qualify takes no inferred window"),
    "facade_ground": (("R24", "R45"), "each facade is read buried or exposed (soil labels, exposure, terrain) with its "
                                      "margin notes; a buried facade takes no inferred window"),
    "party_plot": (("R46",), "a wall on a plot line a party text names is a blank party wall"),
    "party_internal": (("R46",), "a wall between two blocks of one building is an internal party wall"),
    "party_refuse": (("R46",), "a derived or inferred opening on a party wall is refused"),
    "party_eaves": (("R46",), "a roof has no eaves over a party side"),
    "margin_join": (("R45", "R46"), "the stacked lines of a margin note are read as one text before its words count"),
    "party_guards": (("R46",), "a side the reading did not fully build is no party wall; a derived or inferred opening "
                               "whose span crosses a party line is refused"),
    # 8 Dec 2026 (round F1, phase 1 of docs/roadmap_structure.md: complete, don't refuse; user decision "go ahead"): the
    # completions of ``wenart/blender/complete``; each one is built and labelled ``inferred`` (never silently), none
    # moves or deletes a confirmed drawn line; all on by default
    "f1_slab_cover": (("F1-SLAB",), "a slab under every room, balcony and terrace of every built level: the floor slab "
                                    "of a storey grows to the rooms the drawn or derived slab leaves off it (a void, a "
                                    "stair well or a light well keeps its opening)"),
    # 13 Dec 2026 (merge round M3): a roof slab over every part of a storey that the storey above does not cover
    "m3_storey_cover": (("M3-COVER",), "a part of a storey's outline that the storey above does not cover (and no terrace, "
                                       "roof surface or roof model covers) gets a ceiling slab: the slab under the storey above "
                                       "grows to it, and the exposed roof finishes it under the open sky"),
    "f1_stair_arrival": (("F1-STAIR",), "an open stair (an end in a room cut off from the main floor, on no floor, or on the "
                                        "foot of the next stair) is completed: it continues up the next stair, gets a "
                                        "landing where the storey draws none and a passage to the main floor"),
    "f1_roof_cover": (("F1-ROOF",), "a roof over the top storey where none is read: a flat roof (assumed height and outline), "
                                    "and a stored roof outline that leaves rooms of the top storey outside it grows to "
                                    "them; a drawn roof's planes never change"),
    "f1_hull_closed": (("F1-HULL",), "the outer hull closed along the drawn lines: a wall on the straight line between two outer "
                                     "wall ends that leave a gap no door, window, passage symbol or open-air room explains"),
    # 9 Dec 2026 (round R1, phase 2 of docs/roadmap_structure.md): the reasoning reader's accepted decisions
    # (``results/reading_agent/<project>/accepted.json``, ``wenart.ingest.agent_reading``); no file, no change
    "p2_agent_reading": (("R1-AGENT",), "the decisions of the reasoning reader that code measured against the drawing (region "
                                        "classes, storeys, opening types, stair directions, slab completions) are pinned in the "
                                        "reading, each labelled decided_by agent with its model, round and reason"),
    "f1_door_landing": (("F1-LANDING",), "a door of an upper storey that steps onto nothing (no balcony, terrace or lower roof "
                                         "outside it) gets a landing room outside it, which the slab completion floors"),
    "r5_door_from_twin": (("F1-DOORS",), "a level that draws no interior door or gap (its entrance doors, if any, do not count; a convention of the plan, measured) gives each room "
                                         "it cannot enter the way in of its twin on a level that draws doors, inferred"),
    "s10_label_room": (("S10-LABEL",), "a room label in no room of the model, inside the walls that close round it, is a room of that face (typed by the label, "
                                       "the face checked against the area text when the label has one, else against the type's size range; a drawn shop room "
                                       "gets room_use shop, logged), inferred"),
    "s10_shopfront": (("S10-SHOP",), "a run of glazing lines (frame layers, built thin) on the street storey's outer front of a shop room is a shopfront: one fixed "
                                     "full-height window per bay, inferred"),
    "s10_sill_ground": (("S10-SILL",), "a window on an outer wall whose sill lies under the graded ground outside by less than a light well's depth is a window at "
                                       "a kerb or a regraded ground: its sill is raised to the ground, its head stays, logged on the window (adjusted_by_ai by code)"),
}

# the staged rules: off unless switched on (stage 2, not reviewed yet; the coordinator, 13 Nov 2026)
STAGED = {"exterior_spans", "facade_ground", "party_plot", "party_internal", "party_refuse", "party_eaves",
          "margin_join", "party_guards",
          "w4_own_band",   # G3 item 5: right on swiss-b6316 L0, the early W4 check refuses its L1 and L2 (progress.md)
          # round A (4 Dec 2026): stroke_roles (the pass, the named-layer audit) and sr_door are on (off with
          # WENART_RULES_OFF). Staged: the window, stair and fixture motifs land on real named strokes of another role
          # too often (precision on the regression projects' named strokes .26 / .46 / .60, the gate is .90: door
          # frames and thresholds, piers drawn in plaster and masonry lines, door blocks), though they lift the layer-0
          # bench by about 10 points; the pochés cost layer 0 rooms and doors (-3.4 drawn on 17 buildings; the residue
          # pairs win back 0.6 only); the name-conflict override, the PDF pages, the jamb and linetype fixes unmeasured
          "sr_window", "sr_stair", "sr_fixture",
          "sr_poche", "sr_residue_pairs", "sr_name_conflict", "sr_pdf", "framed_jamb_structure", "stroke_linetype",
          # round A2 (4 Dec 2026): the block vote by name and the repeated unnamed blocks are on; the verifier is staged
          "sr_verifier",
          # round B3 (5 Dec 2026): the facade thickness from the continuing walls is staged: on the thin_pairs bench's
          # fold 0 it changed 149 inferred facade walls on 20 buildings and lost 4 of them more than it won (swiss-b787
          # 11 windows, swiss-b2440 6 rooms: the frames' windows and the rooms follow the old thickness)
          "rb3_facade_thickness",
          # round B3: the thin-partition decider is staged: on the default bench's free-end and short candidates (26
          # buildings) half of the bands it would read are no wall (short unfilled pairs at a door swing are the door's
          # drawing where the walls are drawn filled, a wall stub where the partitions are drawn as pairs); a gate on the
          # drawing's own convention comes first. Measured with WENART_RULES_ON=rb3_thin_decider (progress.md)
          "rb3_thin_decider",
          # round B3: measured on the thin_pairs and lookalikes benches (107 each), staged because a kind falls: the
          # glazed facade inside a closed face (total +0.09 / +0.18, rooms, doors, windows up; walls -0.001: its
          # inferred facade walls take the touching walls' thickness and land off the truth's line) and the passages
          # and kept hosts of the measured room check (two buildings refused for a 3.45 m open-plan opening, all kinds
          # down 0.0005-0.001); progress.md, round B3
          "rb3_glazed_keep", "rb3_rc_passages", "rb3_rc_hosted"}

GUARDS: dict = {key: [] for key in RULES}
OFF: set = set()
ON: set = set()


def guard(rule: str) -> Callable:
    """Register ``fn(building, item) -> Optional[str]`` as a guard of ``rule``."""
    if rule not in RULES:
        raise KeyError(f"unknown completion rule {rule!r}")

    def deco(fn: Callable) -> Callable:
        GUARDS.setdefault(rule, []).append(fn)
        return fn
    return deco


def _names(raw) -> set:
    if isinstance(raw, str):
        raw = raw.split(",")
    return {str(x).strip() for x in raw or [] if str(x).strip()}


def _sources(building: Optional[dict], which: str) -> list:
    """``[(where, names)]``: the places that switch rules off (``which`` = "off") or on ("on")."""
    li = building.get("level_inference") if isinstance(building, dict) else None
    project = building.get("project") if isinstance(building, dict) else None
    brief = project.get("brief") if isinstance(project, dict) else None
    key = f"rules_{which}"
    return [("code", OFF if which == "off" else ON),
            (f"WENART_RULES_{which.upper()}", _names(os.environ.get(f"WENART_RULES_{which.upper()}"))),
            (f"brief {key}", _names(brief.get(key) if isinstance(brief, dict) else None)),
            (f"level_inference.{key}", _names(li.get(key) if isinstance(li, dict) else None))]


def switched_off(rule: str, building: Optional[dict] = None) -> Optional[str]:
    """Why ``rule`` is off (by its key or one of its audit ids), or None; a staged rule (``STAGED``) is off unless
    something switches it on by its key."""
    ids = {rule, *RULES.get(rule, ((), ""))[0]}
    for where, names in _sources(building, "off"):
        hit = ids & set(names)
        if hit:
            return f"the rule is switched off ({where}: {', '.join(sorted(hit))})"
    if rule in STAGED and not any(rule in names for _, names in _sources(building, "on")):
        return "a staged rule, not reviewed yet: off unless switched on (rules_on)"
    return None


def active(rule: str, building: Optional[dict] = None) -> bool:
    """Whether ``rule`` runs at all (not switched off; a staged rule switched on): for code that branches on a rule
    rather than stopping one change (nothing logged)."""
    return switched_off(rule, building) is None


def blocked(rule: str, building: Optional[dict], item: dict) -> Optional[str]:
    """Why this one change of ``rule`` may not be made (logged in ``level_inference.guarded``), or None."""
    why = switched_off(rule, building)
    if why is None:
        for fn in GUARDS.get(rule) or []:
            why = fn(building, item)
            if why:
                why = str(why)
                break
    if why and isinstance(building, dict):
        li = building.get("level_inference")
        if not isinstance(li, dict):
            li = building["level_inference"] = {}
        log = li.setdefault("guarded", [])
        entry = {"rule": rule, "audit": list(RULES.get(rule, ((), ""))[0]),
                 "item": {k: v for k, v in item.items() if isinstance(v, (str, int, float, bool, list)) or v is None},
                 "reason": why}
        key = json.dumps([entry["rule"], entry["item"]], sort_keys=True, default=str)
        if key not in {json.dumps([e.get("rule"), e.get("item")], sort_keys=True, default=str) for e in log}:
            log.append(entry)
    return why
