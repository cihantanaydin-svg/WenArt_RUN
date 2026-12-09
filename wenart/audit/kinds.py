"""The problem kinds (26 Oct 2026, user: "don't only fix the problem I gave it to you, also develop a system to
understand the problem kinds and prevent it happening").

What: ``KINDS`` names the general kinds of problem the project has met (each with what it is, the stage boundary where
it arises, and the guards that catch it: the audit lines and checks that prevent it from passing silently);
``kind_of(finding)`` gives a finding's kind from its line and check (``CHECK_KIND``, ``LINE_KIND``; a finding may carry
its own ``kind``, e.g. from the AI auditor); ``FINDING_KEYS`` is the one format every audit line writes.

Why: a problem the user names is one case of a kind (the veranda: something the documents hold that a stage dropped);
the fix of the case is not enough. With every finding labelled by kind, the report shows which kinds the run still
has, where they arise, and which guard caught them; the problem log (``report.update_log``) counts them across runs,
so a kind that keeps coming back gets its own guard (a rule, a check, a lesson).
"""
from __future__ import annotations

from typing import Optional

FINDING_KEYS = ("line", "check", "kind", "severity", "target", "message", "evidence", "owner", "fix")
SEVERITIES = ("critical", "major", "minor", "info")
SEVERITY_RANK = {"info": 0, "minor": 1, "major": 2, "critical": 3}

KINDS = {
    "lost": {"what": "something the documents or an earlier stage hold is missing from the model (a labelled "
                     "veranda, drawn site symbols, a room, an opening, a piece)",
             "arises": "any stage boundary: reading -> building, fit, layout, build, render",
             "guards": ["ledger (A*)", "conservation (C*)", "plan_vs_model (B*)", "process (P*)"]},
    "untyped": {"what": "a drawn element no rule or model typed, so nothing builds it ('other', 'unknown')",
                "arises": "reading",
                "guards": ["conservation C4", "ledger", "the reading's AI questions"]},
    "misread": {"what": "the reading typed, sized or placed something wrong (armchairs read as tables with chairs, a "
                        "vanity read as a kitchen counter)",
                "arises": "reading",
                "guards": ["plan_vs_model (B*)", "the room-sense rules (G*, R*)", "model review M7"]},
    "no_sense": {"what": "the model makes no sense to a visitor (a door into the air, a basin at knee height, stairs "
                         "running into each other, a railing across a door)",
                 "arises": "architect, build",
                 "guards": ["sense (N*: every room reached, no bathroom as a corridor, every level reached; a stair "
                            "joins the room it starts in and the room it arrives in)",
                            "model review (M*; M9: the walk from every stair into the rooms, to every door; M15: the "
                            "stair's handrails as one balustrade, no rail crossing another or stopping short)",
                            "architect rules (K4: a cut-off stair takes the reading that leads into its floors)",
                            "visitor checks (Q*)"]},
    "taste": {"what": "the house does not look designed (pieces that do not match, plain or dated rooms, a garage "
                      "door look)",
              "arises": "fit, decor, opening models",
              "guards": ["judge (J*)", "visitor checks Q5, Q7", "the fit's matched sets"]},
    "geometry": {"what": "pieces through walls or each other, blocked doors and windows, no walkway",
                 "arises": "layout, agent",
                 "guards": ["code critic (F*, G*)", "architect F-rules"]},
    "stale": {"what": "a stage acted on an older state than the one built (the critic reading doors the architect had "
                      "made windows)",
              "arises": "agent loop, critics",
              "guards": ["the critics read the building as built", "conservation C2",
                         "consistency (Y*: the critic and the architect's rule disagree about one element)"]},
    # 28 Oct 2026 (user, five times since 25 Oct: "flying pillows", "still flying pillows all around", "More flying
    # pillows", "Light is flying in the air needs to be connected to ceiling"; "I did not like this bed"): a recurring
    # kind gets its guards
    "detached": {"what": "a piece is not attached to what holds it: a cushion standing free in front of its back or "
                         "over its seat, a pendant short of the ceiling with no cord, a cloth its host pokes through",
                 "arises": "decor, build",
                 "guards": ["scene check S5 (rest.measure_rest under, measure_back behind, measure_cloth through; "
                            "hang_gap to the ceiling)", "model review M14 (the rest and hang records)",
                            "rest.plan_decor (leans until it rests), furniture.hang_plan (cord and canopy)"]},
    "silent": {"what": "a stage noted a problem in a warning and nothing acted on it",
               "arises": "any stage",
               "guards": ["process P2 (warnings that say something was left out)"]},
    "process": {"what": "the run itself: a stage failed or was skipped, a test failed, time was left unused, a "
                        "question "
                        "stayed unanswered",
                "arises": "scheduler",
                "guards": ["process (P*)"]},
    # 8 Dec 2026 (round F1 review: the build's "completion f1_..." lines were classified other / info): what the build
    # completes where the drawing is silent (a slab, a stair passage, a roof, a hull wall, a landing), built, labelled
    # inferred and listed, never a refusal; the kind exists so the report counts it and the problem log sees it recur
    "completion": {"what": "a part the build completed where the drawing is silent (a slab under a balcony, a passage "
                           "or landing for a stair, a roof, a wall closing the hull, a door's landing): built and "
                           "labelled inferred with the rule and the reason",
                   "arises": "build (complete.run, stair_access.fix_arrivals), E1's door_landing",
                   "guards": ["contracts.check_completions", "preflight completeness (slabs missing, stairs open)",
                              "process (WARN_RULES completion)"]},
    "other": {"what": "not classified yet: a new kind to name", "arises": "-", "guards": []},
}

# 5 Dec 2026 (round L1, the structure loop, ``wenart.reading_check.loop``): the structural causes the loop's cause queue
# groups the vision checks' findings by. A cause is one general reading fault, never one project's; each names the
# audit kind (``KINDS``) it belongs to. The queue also uses the audit kinds themselves (``misread``, ``no_sense``,
# ``other``) where no structural cause fits: ``cause_info`` looks in both.
STRUCTURE_CAUSES = {
    "wall_missing": {"what": "a wall the drawing has that the reading did not build (a pair of lines dropped as "
                             "notation, a wall left at an angle or straight, walls of an unread storey)",
                     "arises": "reading: wall or notation, wall joins, angled walls", "audit_kind": "lost"},
    "wall_extra": {"what": "a wall the reading built where the drawing has none (a line inside a wall, a frame, a "
                           "double leaf, a stair edge, a wall over a passage)",
                   "arises": "reading: wall or notation, thin walls, wall fills", "audit_kind": "misread"},
    "opening_missing": {"what": "a drawn door or window the reading lacks (a gap closed by the wall's lines, a "
                                "cut-line opening or sliding leaf not read)",
                        "arises": "reading: gap kind, opening walls, cut lines", "audit_kind": "lost"},
    "opening_extra": {"what": "a door, window or opening in the reading where the drawing draws a plain wall",
                      "arises": "reading: gap kind, door and window recognition", "audit_kind": "misread"},
    "opening_type": {"what": "an opening read as another type than drawn (a door as a window, a window as a door, a "
                             "plain gap as a door)",
                     "arises": "reading: gap kind, stroke roles", "audit_kind": "misread"},
    "room_missing": {"what": "a drawn room (a labelled place) with no room in the reading",
                     "arises": "reading: rooms, regions, outline closure", "audit_kind": "lost"},
    "room_merged": {"what": "rooms merged, split or invented: the room count or shape differs from the drawing (an "
                            "open-air space closed into a room, two rooms read as one, a room where the drawing has "
                            "none)",
                    "arises": "reading: rooms, room splitting, open-air spaces", "audit_kind": "misread"},
    "level_missing": {"what": "a level the drawing has that the reading left out or did not read (a plan outside the "
                              "walls, fewer storeys than the texts say)",
                      "arises": "reading: levels, regions, scale", "audit_kind": "lost"},
    "storey_copy": {"what": "storeys the reading copied or made up beyond what the drawing's texts name",
                    "arises": "reading: levels, typical floors", "audit_kind": "misread"},
    "stair": {"what": "a stair or lift core missed, false or misread, or a storey no stair reaches",
              "arises": "reading: stairs, lifts, cores", "audit_kind": "misread"},
    "part_decision": {"what": "a finding that lies inside a wall part the reading itself decided is not this floor (a "
                              "repeat far away, another drawing, a frame or a table: rule R1, an open question to the "
                              "architect); the part is not built at all, so what the model counts there is not a fault "
                              "of the reading but the part's own question",
                      "arises": "reading: wall parts (rule R1, round W1), the brief's wall_parts answer",
                      "audit_kind": "misread"},
    "region_overlap": {"what": "a drawn text that lies inside the box of another region of the sheet (a detail, a section, "
                               "another plan whose box overlaps this level's): it is that region's text, not a room this "
                               "level misses",
                       "arises": "reading: the sheet's regions (their boxes), the page's texts",
                       "audit_kind": "misread"},
    "slab": {"what": "a balcony, terrace or floor slab missing, open to the sky or standing on nothing, or a door "
                     "above the ground with nothing to step onto",
             "arises": "reading: outdoor spaces, slabs, outline", "audit_kind": "lost"},
}


def cause_info(cause: str) -> dict:
    """What a cause kind is (``STRUCTURE_CAUSES`` first, then the audit ``KINDS``): ``{what, arises, audit_kind}``."""
    if cause in STRUCTURE_CAUSES:
        return dict(STRUCTURE_CAUSES[cause])
    k = KINDS.get(cause) or KINDS["other"]
    return {"what": k["what"], "arises": k["arises"], "audit_kind": cause if cause in KINDS else "other"}


# A finding's kind from its check (exact id first, then its letter prefix)
CHECK_KIND = {
    # the model review
    "M1": "no_sense", "M2": "no_sense", "M3": "no_sense", "M4": "no_sense", "M5": "no_sense", "M6": "taste",
    "M7": "misread", "M8": "no_sense", "M10": "no_sense",
    # 27 Oct 2026: the roof against the roof plan (an outline assumed while drawn; a finding of a roof the model lost
    # carries its own kind, ``lost``)
    "M11": "misread",
    # 27 Oct 2026: the visitor's walk from every stair into its floors and to every door (model_review.stair_walks)
    "M9": "no_sense",
    "M12": "no_sense",
    # 28 Oct 2026: the kitchen as one designed kitchen (model_review.kitchen_design; its look findings carry "taste")
    "M13": "no_sense",
    # 28 Oct 2026: decor not attached to its support (model review M14, scene check S5)
    "M14": "detached", "S5": "detached",
    # 28 Oct 2026: the grading of the site and its outdoor floors (grading.review; a finding of a tread through a
    # planter carries its own kind, geometry, a crude look taste)
    "M15": "no_sense",
    # 28 Oct 2026 (user on real04's roof terrace: "makes no sense to have that table with the carpet outside"): an
    # indoor rug or model in an outdoor room (outdoor.review); (user: "More lights from the ceiling needed") a room with too
    # little ceiling light for its zones and floor (ceiling_lights.review)
    "M16": "no_sense", "M17": "taste",
    # 28 Oct 2026 (user on real04's stairs: "There should have been better indoor stair solutions"): the stair's
    # handrails as one designed balustrade (model_review.stair_rails_review): rails that cross, stop short, run through
    # a tread, a wall or the floor above, stand beside the floor guard above; a rail out over the room carries "taste"
    "M18": "no_sense",
    # 29 Oct 2026 (user: "Better door models needed"): a door no real product (model_review.door_products; a planned
    # library door the build did not make carries "lost")
    "M20": "taste",
    # 29 Oct 2026: the rooms furnished for their use (model review M21, Argus U19; wenart.furniture.room_use)
    "M21": "taste", "U19": "taste",
    # 29 Oct 2026 (user on real06: "This washing machine would not open", "this sink not making sense there"): a door or
    # drawer front that cannot open, a basin under a low window (model_review.fixtures_in_use); ("There is a gap between
    # wall and water faucet not looking good") a back a drawing gap off its wall (model_review.backs_on_walls)
    "M19": "no_sense", "M22": "misread",
    # 29 Oct 2026 (lesson UL109: "There are no chimneys"): a chimney off the roof, floating, too low for the rule or in
    # front of a window (model_review.chimneys_review)
    "M24": "no_sense",
    # 29 Oct 2026 (lesson UL112: "Also includes some power sockets and light on offs"): a room without a light switch at
    # its door, a bed without a socket, a kitchen without a socket over its worktop (a plate on glass or behind a piece
    # carries "no_sense"; model_review.wall_plates_review)
    "M25": "taste",
    # the visitor checks and the looks
    "Q1": "no_sense", "Q2": "no_sense", "Q3": "no_sense", "Q4": "misread", "Q5": "taste", "Q6": "geometry",
    "Q7": "taste", "Q8": "no_sense", "Q9": "no_sense", "D1": "geometry", "D2": "taste", "D3": "taste",
    "Q10": "no_sense", "Q11": "no_sense", "Q12": "no_sense", "Q13": "taste", "Q14": "taste", "Q15": "taste",
    "X9": "no_sense", "X10": "no_sense",
    # 28 Oct 2026: the lessons line (wenart.audit.lessons): what the user pointed at, measured
    "U11": "taste", "U12": "taste", "U13": "taste", "U14": "taste", "U15": "taste",
    # 29 Oct 2026: the user's real06 review
    "U21": "no_sense", "U22": "taste", "U24": "no_sense", "U25": "misread", "U26": "taste", "U28": "no_sense",
    "U18": "taste",                  # 29 Oct 2026: the door models as built (UL89)
    # 29 Oct 2026 (lesson UL93: "Computer on the table would have been nice or a laptop"): a desk with no work set
    "U17": "taste",
    # 29 Oct 2026: a door front that cannot open (U16, UL92), a back a drawing gap off its wall (U20, UL96)
    "U16": "no_sense", "U20": "misread",
    # 29 Oct 2026 (lesson UL109): a pitched-roof house of a chimney family with no chimney (a drawn fireplace or flue
    # left without one carries "lost")
    "U27": "taste",
    # 29 Oct 2026 (lesson UL112): the light switches and power sockets of the scene (wall_plates.review, M25's rule)
    "U29": "taste",
    # code critic
    "F7": "geometry", "F8": "geometry", "G11": "geometry", "G9": "misread", "G10": "misread",
    # conservation
    "C1": "lost", "C2": "lost", "C3": "lost", "C4": "untyped", "C5": "lost", "C8": "geometry",
    # 28 Oct 2026: a built library model its names or its audit refuse (code critic LT, process P11)
    "LT": "misread", "P11": "misread", "P12": "lost",
}
CHECK_KIND.update({"U23": "taste", "M23": "taste"})     # 29 Oct 2026 (UL106): the professional bar (dressing.review)
# 29 Oct 2026 (UL116, UL117, UL120, UL122, UL125; user: "argus should have think of this"): a reference solution the
# model misses (closed doors everywhere, one door size, a walk-in behind closed panels, doors without frames)
KINDS["reference_missed"] = {
    "what": "the model misses a solution the user's reference photos show and the rules now build (inside doors open, "
            "doors sized by role and family, framed doors, a see-through walk-in dressing room): not a fault of a "
            "stage, a design move left out",
    "arises": "build, architect",
    "guards": ["model review M29", "Argus U33", "the architect's D7 / D8", "the lesson walk (AI5)"]}
CHECK_KIND.update({"U33": "reference_missed", "M29": "reference_missed"})
# 2 Nov 2026 (rule A; real04 run 20261101-093151: "the bedroom has no bed" on the view facing the wardrobe while the bed
# showed in the room's two other views): a missing-anchor claim from one view that code answers is a framing note
KINDS["framing"] = {
    "what": "a view that does not frame a piece another view of the room shows: a vision claim that the room's anchor "
            "is missing, answered by code (the anchor is built and visible in another view)",
    "arises": "cameras, vision critics",
    "guards": ["critic_vision.downgrade_anchor_claims (the render cross-check of every view)"]}
CHECK_KIND.update({"U30": "taste", "M26": "taste"})     # 29 Oct 2026 (UL114): the bathroom's set (bath_details.review)
# 29 Oct 2026 (UL115, UL118): a kitchen missing what its style family's kitchen details give it (kitchen_details.review)
CHECK_KIND.update({"M27": "taste", "U31": "taste"})
# 29 Oct 2026 (UL113, UL115, UL119): a different solution for each room, the reference photos' details
# (room_schemes.review)
CHECK_KIND.update({"U32": "taste", "M28": "taste"})
# 29 Oct 2026 (UL121): a bed missing its style family's bedding (bedding_parts.review)
CHECK_KIND.update({"U34": "taste", "M30": "taste"})
# 30 Oct 2026 (UL131, UL140): a soft seat in flat export colours, faceted or a poor model (soft_seats.review; its parts
# apart carry their own kind, ``detached``)
CHECK_KIND.update({"U36": "taste", "M33": "taste"})
# 30 Oct 2026 (UL134, UL139): a wall item over an opening, another wall item or behind what stands in front of its wall
# (wall_items.review)
CHECK_KIND.update({"U35": "no_sense", "M32": "no_sense"})
# 30 Oct 2026 (UL153, photo P16): a living-dining room missing what its family takes from P16 (salon_details.review)
CHECK_KIND.update({"U38": "taste", "M34": "taste"})
CHECK_KIND.update({"U39": "misread"})       # 2 Nov 2026: the reading self-check's findings (lessons UL260-UL273)
# 30 Oct 2026 (UL210, UL211): windows side by side on different sill or head lines, a window at its facade's corner
# (window_order.review)
CHECK_KIND.update({"M36": "no_sense"})
PREFIX_KIND = {"A": "lost", "B": "lost", "C": "lost", "P": "process", "J": "taste", "F": "geometry", "G": "geometry",
               "S": "taste", "L": "no_sense", "X": "no_sense", "V": "taste", "R": "misread", "W": "no_sense",
               "E": "no_sense", "O": "no_sense", "H": "no_sense", "K": "no_sense", "T": "no_sense", "U": "no_sense"}
LINE_KIND = {"ledger": "lost", "source": "lost", "conservation": "lost", "process": "process",
             "plan_vs_model": "lost", "sense": "no_sense", "render": "lost", "consistency": "stale",
             "elevations": "lost", "judge": "taste", "model": "no_sense", "architect": "no_sense"}


def kind_of(finding: dict) -> str:
    """The kind of a finding (module docstring): its own ``kind`` when it names one of ``KINDS``, else by its check,
    its check's letter, its line; ``other`` when nothing says."""
    k = finding.get("kind")
    if k in KINDS:
        return k
    check = str(finding.get("check") or "")
    if check in CHECK_KIND:
        return CHECK_KIND[check]
    if finding.get("source") == "judge":
        return "taste"
    if check[:1] in PREFIX_KIND and check[1:2].isdigit():
        return PREFIX_KIND[check[:1]]
    return LINE_KIND.get(str(finding.get("line") or ""), "other")


def finding(line: str, check: str, severity: str, target, message: str, *, evidence: Optional[dict] = None,
            owner: Optional[str] = None, fix: Optional[str] = None, kind: Optional[str] = None) -> dict:
    """One audit finding in the common format (``FINDING_KEYS``), its kind filled in."""
    f = {"line": line, "check": check, "severity": severity, "target": target, "message": message,
         "evidence": dict(evidence or {}), "owner": owner, "fix": fix}
    f["kind"] = kind if kind in KINDS else kind_of(f)
    return f
