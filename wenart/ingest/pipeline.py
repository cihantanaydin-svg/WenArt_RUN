"""Project folder -> ``building.json`` + ``report.md`` + debug images.

Steps (docs/milestone2.md §2): classify pages -> convert DWG -> extract every
vector floor/furniture plan -> rooms from walls -> link openings and furniture
to walls and rooms -> cross-checks (dimension text vs measured, area label vs
computed, element counts across documents of one level, outline across
levels) -> conflicts, unverified, warnings -> schema validation -> files.

Several documents may show the same level. The best source becomes the
*master* (DWG/DXF > vector PDF; floor plan before furniture plan; then file
order); the others add evidence to the master's elements. Elements the
master lacks are added as ``unverified`` with a ``count_mismatch`` conflict,
elements a secondary page lacks are kept (the master wins) and reported.
Fix round after P3 (16-17 Oct 2026): an extra element is added only when it
neither repeats nor crosses the master's (``_merge_secondary``: a wall on the
line of a master wall is trimmed, and not added when nothing is left or what is
left runs through a master room; a door or window beside a master one of its
kind on the same wall, or a piece over a master piece, is that element drawn
again); the conflict lists what was not added (``not_added``, with the entity
ids and the reason). A secondary page's recognition questions are never asked
(only the pages in ``furniture_works`` are): its report says so
(``reading.NOT_ASKED_KEY``) so the reading step waits for none of them, and its
crops are written to ``recognition/secondary/<page>/crops`` so they never
overwrite the asked page's crops of the same key.
A matched element that the second document draws differently (furniture
footprint or facing, room label) keeps the master's values, carries both
evidences, becomes ``unverified`` and gets a ``type_disagreement`` conflict.

Furniture is class-aware: a floor plan commonly draws none, so a floor plan
without furniture never conflicts with a page that has it. When the master
draws no furniture, a furniture plan of the same level is the furniture
source (its pieces keep the status the extractor gave them); any other page
that draws furniture the master lacks goes through the count check above.

``status`` is ``needs_review`` when a plan page has no scale source, the
outer walls of a level do not close, a DWG cannot be converted, a floor plan
has no level title, or no vector plan page exists at all. The files are
written in every case so the report explains what is missing.

Milestone 7 (docs/milestone7.md §1.2-§1.4, §2): pages the synthetic readers
do not understand go to the generic plan core (``generic.core.extract``):
PDF pages classified ``generic_labels`` and titled PDF pages without 0.5 pt
wall rectangles (read by ``cad_pdf``), and DXF/DWG files without the
synthetic layers (read by ``dxf_generic``). Their levels get virtual
separators, doorless openings, room-size checks, a ``site`` block (plot
walls, exterior areas, decor; recorded, never built), rule-typed stairs and
kitchen counters, and AI candidates for the other drawn furniture. The
candidates' questions are written to ``<out>/recognition/requests.json`` with
their crops; a GPU stage answers them and the pipeline runs again with
``--answers <out>/recognition``. A single untitled plan page is level ``L0``
"Ground floor" (assumed, warned); several untitled plan pages need review.

CLI: ``python -m wenart.ingest.pipeline projects/synthetic-01 --out outputs/synthetic-01
[--answers <out>/recognition] [--no-ai]``. Exit codes: 0 ok, 1 ``needs_review``,
4 = questions written and answers missing (the building is written in its
pre-answer state: AI candidates ``unknown`` / ``unverified``). With complete
answers, or with ``--no-ai`` (unanswered candidates stay ``unverified``), it
never exits 4.

Milestone 13 (docs/milestone13.md §3.0 K3): code types what it can prove before any AI (the reading step's
``code_first`` with ``wenart.furniture.infer.code_types``: the twin room, another level, the block name, the missing
group member, before the context rules; build round 3: the context rules of the reading step type the open
questions too, as ``context:<type>``); such a candidate's question is withdrawn
(``generic.reading.withdraw_questions``, ``build.code_typed`` with ``build.code_typed_methods``) and is not
written to ``requests.json``: the AI types only the rest, the same questions in every run.

Fix round after P4b (17 Oct 2026; pod P4b, real03). What: a late question (asked by this run, not in the round the
answers belong to: ``_write_questions``) whose drawn piece is still untyped says so in its ``needs_review`` entry and
in a warning (``LATE_REVIEW_NOTE``): its question was not among the first reading's questions (withdrawn there, or new
in this reading), and the run's late recognition pass (``wenart.run.scheduler``) asks it and runs this pipeline again.
A piece the size inference types gets ``type_method: "inferred"`` (``reading.mark_inferred``). Why: P4b's six drawn
washbasins were listed as plain "has no type" boxes, with nothing saying that their questions had never been asked.

Pass before P5, integration (17 Oct 2026; track I's ask). What: a piece ``_infer_types`` types and builds leaves the
review list: its ``untyped_piece`` entry (``reading.never_a_box``, ``UNTYPED_REVIEW_KIND``) is dropped and the
reading's review count follows (``_drop_typed_reviews``), as ``edit_ops`` drops the entry of a piece the agent types.
Why: ``_infer_types`` runs after ``never_a_box``, so a piece it typed by code kept "has no type: not built" while it
was built, and that stale entry is an NR finding for the agent (``critic_code``) and lifts the piece's mark lock
(``edit_ops.mark_lock_refusal``). P3's real04 twin case is typed inside ``read_furniture`` now, so this matters only
for rarer chains; the committed real02 / real03 / real04 buildings have no such entry.

Source ledger (26 Oct 2026; user: "everything needs to be judged ... there was a veranda in real06, it has been
fully missed"). What: every run also writes ``<out>/source_items.json`` (``wenart.ingest.source_items``): the pages
read or not, every text with its layer, position and the reading's role, the block instances, layers, hatches and
closed outlines, with the ids the evidence uses. ``_extract_generic`` keeps each generic page's stroke summary
(``build.source_pages``) before the page model is dropped; ``_write_source_items`` writes the file once the
documents are listed. Nothing the reading builds changes; a failure is a warning. Why: real06's VERANDA / 22,80m²
were recorded as a site area without an outline and nothing checked the model against what the documents hold; the
source ledger (``wenart.audit.ledger``) does that with this inventory.

Furniture name texts (26 Oct 2026; the ledger's A6 on real06: "*SIFONIYER" x3, "çamaşır mak."). What: the reading
records the furniture name texts of the plans (``building["furniture_texts"]``) and types, or corrects, the drawn
pieces they name (``wenart.furniture.names`` rules 1 and 1b); after the last typing ``_add_named_pieces`` adds the
piece a name text names where no drawn piece stands (rule 2: ``from_documents``, the text as evidence, the footprint
inferred and placed by the placer at the text, every check passed), or lists the text for review with the reason.
The zone labels of the rooms (``building["zone_labels"]``) type the anchors drawn in their zones, and the conflicts of
the pieces these rules typed get the decision as their resolution (``reading.resolve_named_conflicts``).
"""
from __future__ import annotations

import argparse
import copy
import math
import json
import os
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import yaml
from shapely.geometry import Polygon

from wenart import building as B
from wenart import geometry as G
from wenart import units as U
from wenart.ingest import debug_image as DI
from wenart.ingest import label_rooms as LRM
from wenart.ingest import rooms as R
from wenart.ingest.classify import SAME_STEM_REASON, SHX_TEXT_REASON, PageRecord, classify_pages
from wenart.ingest.dxf_extract import extract_dxf
from wenart.ingest.model import DimensionItem, FurnitureItem, LevelExtraction, OpeningItem, WallItem, normalise_level
from wenart.ingest.pdf_extract import extract_pdf_page

DEFAULT_CEILING_HEIGHT = 2.70
LEVEL_PITCH = 3.00              # assumed floor-to-floor height when no section exists
WALL_TOL = 0.005                # metres: centre line and thickness matching
OPENING_TOL = 0.010             # metres: opening centre and width matching
FURNITURE_TOL = 0.010           # metres: furniture centre and footprint corner matching
ROTATION_TOL = 1.0              # degrees: furniture facing across documents
SWING_MARGIN = 0.05             # metres past the wall face where the door swing probe is placed
AREA_TOL = 0.08                 # label vs computed area (M11 D4: 8 %, was 3 %): conflict beyond, unverified beyond this
DIMENSION_TOL = 0.01            # printed vs measured dimension
PRINT_EPS = 0.0051              # texts show two decimals: smaller differences are rounding
OUTLINE_TOL = 0.005             # metres, Hausdorff distance of exterior rings across levels
SOURCE_RANK = {"dwg": 0, "dxf": 0, "pdf": 1, "scan": 2, "photo": 3}   # DWG/DXF > vector PDF > scan > photo
CLASS_RANK = {"floor_plan": 0, "furniture_plan": 1}
CONFLICT_ORDER = ["area_label_vs_computed", "dimension_vs_measured", "count_mismatch", "outline_mismatch",
                  "scale_disagreement", "type_disagreement", "label_size_mismatch", "symbol_type_disagreement",
                  "raster_count_mismatch", "other"]
SOURCE_NAME = {"dwg": "DWG", "dxf": "DXF", "pdf": "vector PDF", "scan": "scan", "photo": "photo"}
RASTER_KINDS = ("scan", "photo")
RECTIFIED_DIR = "rectified"
NO_PLAN_REASON = "no floor plan page could be used"
# Evidence-only raster pages (docs/milestone7.md §0, §4.4): matching tolerances against the master and the count rule.
RASTER_WALL_TOL = 0.10          # metres, wall centre line
RASTER_THICKNESS_TOL = 0.05
RASTER_OPENING_TOL = 0.20       # metres, opening centre (same kind)
RASTER_FURNITURE_TOL = 0.15     # metres, footprint centre and sides
RASTER_COUNT_TOL = 1            # door / window / labelled-room counts may differ by one
GENERIC_PDF_DPI = 150           # debug image of generic pages (docs/milestone7.md §2.9)
EXIT_OK, EXIT_REVIEW, EXIT_QUESTIONS = 0, 1, 4
RECOGNITION_DIR = "recognition"
SYMBOL_COLOUR = (150, 60, 200)      # Milestone 12 debug images: symbols moved out of the furniture (purple, dashed)
LEVEL_MARK_COLOUR = (140, 70, 20)   # ... and the level marks (brown; orange is the scale dimensions)
READING_LEGEND = "symbols purple dashed, level marks brown, not built dashed"
# 4 Nov 2026 (Milestone 14 R2, user: "never leave a level out; carry confidence instead"; the request behind it: "I
# want structure recognition to be cumulatively better with the feedbacks I am giving"): the ``failed_levels`` policy
# when the brief names none, and the confidence a level built with review reasons carries (``levels[].
# reading_confidence``). The 11 of 21 real projects that lost whole levels over open outer walls lost the 95 % that
# was right with them; now the level is built and its places to check are listed (reading check RC7).
FAILED_LEVELS_DEFAULT = "build_marked"
READING_CONFIDENCE_LOW = "low"
BUILT_MARKED_NOTE = "built, reading confidence low"


@dataclass
class PageWork:
    """One extracted page with its classification."""
    record: PageRecord
    extraction: LevelExtraction
    rooms: list = field(default_factory=list)   # rooms of the page's level, once assembled

    @property
    def rank(self) -> tuple:
        return page_rank(self.record)

    @property
    def where(self) -> str:
        return self.record.file if self.record.format != "pdf" else f"{self.record.file} p{self.record.page}"


def source_key(record: PageRecord) -> str:
    """The source kind that ranks a page: dwg/dxf by format, vector PDF, scan or photo by kind."""
    if record.format in ("dwg", "dxf"):
        return record.format
    return record.kind if record.kind in RASTER_KINDS else record.format


def page_rank(record: PageRecord) -> tuple:
    """Master order of a level's pages: DWG/DXF > vector PDF > scan > photo (CLAUDE.md), floor plan before furniture
    plan, then file order."""
    return (SOURCE_RANK.get(source_key(record), 9), CLASS_RANK.get(record.page_class, 9), record.file, record.page,
            getattr(record, "copy_order", 0))


def pipeline_commit() -> str:
    try:
        root = Path(__file__).resolve().parents[2]
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def format_m2(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


# --------------------------------------------------------------------------
# Level assembly
# --------------------------------------------------------------------------

class ProjectBuild:
    """Mutable state while a project is assembled (keeps build_project readable)."""

    def __init__(self, building: dict) -> None:
        self.building = building
        self.ids = B.IdCounter()
        self.review_reasons: list[str] = []
        self.raw_conflicts: list[dict] = []     # without ids; numbered at the end
        self.pages: list[PageWork] = []
        self.unions: dict[str, object] = {}     # level id -> shapely wall union
        # Milestone 7: generic pages whose furniture went into the building (their questions count), the
        # recognition questions and the keys still waiting for answers.
        self.furniture_works: list[PageWork] = []
        self.questions: list[dict] = []
        self.pending: list[str] = []
        # Every question without a complete pair of answers, with or without --no-ai (``pending`` is empty with
        # --no-ai: nothing waits for answers then, but they are still unanswered).
        self.unanswered: list[str] = []
        self.no_ai = False
        self.generic: list[PageWork] = []
        # (page, the extraction's notes, evidence only): rule outcomes report.md lists per page
        # (``LevelExtraction.notes``).
        self.page_notes: list[tuple[str, list[str], bool]] = []
        # Raster pages that stopped before a building but asked questions whose answers may let them go on (a
        # provisional scale waiting for the room-size labels, §3.4), and the review reasons those answers decide.
        self.question_only: list[LevelExtraction] = []
        self.review_after_answers: list[str] = []
        # Milestone 10: the sheets.json of a multi-region project (None: one drawing per page, M2-M9), its
        # reference region, and how far the core's origin (the reference's outer wall faces, step 8) lies from the
        # sheets outline corner (page metres; every region and every sheets coordinate moves by it).
        self.sheets: Optional[dict] = None
        self.reference_region: Optional[str] = None
        self.frame_shift: tuple[float, float] = (0.0, 0.0)
        self.voids: list[dict] = []             # 3 Nov 2026: labelled voids (generic.voids), building frame
        # Milestone 12 (track R): the counts of the reading step (``generic.reading.read_furniture``) for the report.
        self.reading: dict = {}
        # Milestone 13 (K3): the recognition questions withdrawn because code typed their piece before the AI
        # (``generic.reading.withdraw_questions``: question key -> piece id); left out of requests.json. Build
        # round 3: ``code_typed_methods`` (key -> twin | level | block | group_member | context:<type>) says how.
        self.code_typed: dict[str, str] = {}
        self.code_typed_methods: dict[str, str] = {}
        # Fix round after P3: the output folder (``run_project``), where a page's crops are published
        # (``_publish_crops``); None in hand-made builds (tests).
        self.out_dir: Optional[Path] = None
        # Source ledger (26 Oct 2026): page key -> the stroke summary of each generic page (``source_items.
        # page_summary``: layers, block inserts, hatches, closed outlines), taken before the page model is dropped.
        self.source_pages: dict = {}
        self.document_wall_layers: dict[str, list[str]] = {}   # real10: file -> the face-pair wall layers chosen
        # 4 Nov 2026 (Milestone 14 R2): the brief's ``failed_levels`` policy (``build_marked`` | ``leave_out`` |
        # ``stop``), read once in ``run_project``; the level ids built with review reasons under ``build_marked``.
        self.failed_levels: str = FAILED_LEVELS_DEFAULT
        self.marked_levels: set[str] = set()
        # 5 Nov 2026 (review): level id -> the unreadable level below it (built and marked under build_marked), and
        # the outline closure's report per level (written to reading_check/outline_closure.json)
        self.below_unread: dict[str, str] = {}
        self.outline_closure: dict[str, dict] = {}
        # 5 Dec 2026 (round C1): level id -> the cut-line rule's report (census, opened spans, refused pairs with their
        # reasons, spans listed for review), written to reading_check/cut_lines.json
        self.cut_lines: dict[str, dict] = {}
        # 5 Nov 2026 (Milestone 14 R3): level id -> the reader's decision records (``generic.decisions``), written to
        # reading_check/decisions_<level>.json
        self.decisions: dict[str, list] = {}
        # 6 Dec 2026 (round W1, ``parts_whole``): the brief's answers to the wall-part questions, the refused parts'
        # records (``building["wall_parts"]``) and the decision records that lay inside them (per level)
        self.wall_parts_brief: list = []
        self.wall_parts: list = []
        self.decisions_in_parts: dict[str, list] = {}
        self.decision_summaries: dict[str, dict] = {}
        # Round G2 (G2-0): level id -> the filled outlines of its wall union's parts, for the levels whose master page
        # lands in the registered building frame (``LevelExtraction.report["frame_registered"]``): the other levels'
        # footprints pick the main part of a multi-part wall union (``rooms.stacked_main``)
        self.level_footprints: dict[str, list] = {}

    def warn(self, text: str) -> None:
        if text not in self.building["warnings"]:
            self.building["warnings"].append(text)

    def review(self, reason: str) -> None:
        self.review_reasons.append(reason)
        self.warn(f"needs review: {reason}")

    def conflict(self, kind: str, element_ids: list[str], description: str, resolution: str) -> dict:
        entry = {"kind": kind, "element_ids": list(element_ids), "description": description, "resolution": resolution}
        self.raw_conflicts.append(entry)
        return entry


def _to_building(ex: LevelExtraction, p) -> tuple[float, float]:
    return G.snap_point(G.apply_affine(ex.transform_to_building, p), 4)


def _mirror_twin_rooms(build, level_id: str, ex: LevelExtraction, rooms: list) -> None:
    """20 Nov 2026 (R09-1, real09 L2: the left kitchen, closed as the mirror twin of the labelled MUTFAK, is drawn
    2.44 m wide against its twin's 1.84 m, too far off for ``twins.mirror_labels``): a room the reader closed as the
    mirror twin of a labelled room (``generic.core._glazed_facades``, ``report["mirror_twins"]``) takes that room's
    label and type, ``inferred`` with the axis and the drawing's evidence (``label_raw`` stays null: no text names it)."""
    mt = (ex.report or {}).get("mirror_twins") if isinstance(ex.report, dict) else None
    s = float((ex.report or {}).get("units_to_m") or 0.0) if isinstance(ex.report, dict) else 0.0
    if not mt or s <= 0 or not ex.transform_to_building:
        return
    ax = mt["axis"]
    v = _to_building(ex, (ax[1] / s, ax[1] / s))[0 if ax[0] == "x" else 1]
    for rec in mt.get("rooms") or []:
        q = _to_building(ex, (rec["seed"][0] / s, rec["seed"][1] / s))
        a = _to_building(ex, (rec["of"][0] / s, rec["of"][1] / s))
        room, twin = R.room_containing(rooms, q), R.room_containing(rooms, a)
        if room is None or twin is None or room is twin or room.get("label_raw") or not twin.get("label_raw"):
            continue
        room["label"], room["room_type"] = twin["label"], twin["room_type"]
        room["inferred"] = True
        room["label_inferred"] = {"method": "mirror", "rule": "mirror_twin", "of": twin["id"],
                                  "axis": [ax[0], round(v, 4)], "evidence": list(rec.get("evidence") or [])}
        build.warn(f"mirror twin: {level_id}: room {room['id']} takes the label '{twin['label']}' of {twin['id']}, the "
                   f"room the reader closed as its mirror twin about {ax[0]} = {v:.3f} (inferred): "
                   + "; ".join(rec.get("evidence") or []))


def _wall_dict(level_id: str, wall: WallItem, wall_id: str, ceiling: float) -> dict:
    """The building's wall record of ``wall``. Fix round after P6b (23 Oct 2026; F_reading's ask): a wall the generic
    core's openings rules corrected (``openings._mark_lined``: real03's 0.30 / 0.315 m shear walls on the hall-living
    partition, read as walls of their own where a thinner wall lines the gaps, not one thick wall from end to end)
    keeps its ``corrected_by_ai`` label (by, stage, rule, reason, evidence and ``before``: the one wall the run made
    before, shifted into the building frame by ``core._shift_wall``) in building.json, as ``inferred`` is kept.
    Before, the label stayed on the WallItem and only the evidence note and the page notes said so (CLAUDE.md: every
    item the AI or code corrects is marked ``corrected_by_ai``)."""
    wall.element_id = wall_id
    out = {"id": wall_id, "level_id": level_id, "start": list(wall.start), "end": list(wall.end),
           "thickness": wall.thickness, "height": ceiling, "exterior": wall.exterior, "status": wall.status,
           "evidence": [wall.evidence]}
    if getattr(wall, "inferred", False):
        out["inferred"] = True            # Milestone 11: not drawn, inferred by code (listed in the report)
    if getattr(wall, "corrected_by_ai", None):
        out["corrected_by_ai"] = copy.deepcopy(wall.corrected_by_ai)
    return out


def _nearest_wall(point, rotation_deg: float, walls: list[dict]) -> tuple[Optional[dict], float]:
    """Wall whose centre line is closest to ``point`` and parallel to ``rotation_deg``."""
    best, best_d = None, float("inf")
    for wall in walls:
        angle = G.segment_angle_deg(wall["start"], wall["end"])
        diff = G.angle_difference_deg(angle, rotation_deg)
        if min(diff, 180.0 - diff) > 2.0:
            continue
        d = G.point_segment_distance(point, wall["start"], wall["end"])
        if d < best_d:
            best, best_d = wall, d
    return best, best_d


def _swing_probe(opening: OpeningItem, wall: Optional[dict], dist: float) -> tuple[float, float]:
    """A point just past the face of ``wall`` on the side the door opens into.

    The extractor's ``swing_point`` only gives the direction: it sits a fixed
    distance from the door centre and lands inside the wall itself when the
    wall is thick. ``dist`` is how far the door centre is from the wall's
    centre line, added so an off-centre insert still clears the face.
    """
    sx, sy = opening.swing_point
    dx, dy = sx - opening.center[0], sy - opening.center[1]
    length = math.hypot(dx, dy)
    if wall is None or length < 1e-9:
        return (sx, sy)
    reach = wall["thickness"] / 2 + dist + SWING_MARGIN
    return (opening.center[0] + dx / length * reach, opening.center[1] + dy / length * reach)


def _opening_dict(level_id: str, opening: OpeningItem, opening_id: str, walls: list[dict], rooms: list[dict],
                  build: ProjectBuild) -> dict:
    opening.element_id = opening_id
    status = opening.status
    if opening.virtual:
        # A virtual separator (§2.7.1): no wall, a line between two rooms.
        line = [list(opening.line[0]), list(opening.line[1])] if opening.line else None
        return {"id": opening_id, "type": "opening", "level_id": level_id, "wall_id": None, "virtual": True,
                "line": line, "center": list(opening.center), "width": opening.width, "height": None,
                "sill_height": None, "swing_side": None, "status": status, "evidence": [opening.evidence]}
    wall, dist = _nearest_wall(opening.center, opening.rotation_deg, walls)
    if wall is None or dist > wall["thickness"] / 2 + WALL_TOL:
        status = "unverified"
        build.warn(f"{opening_id}: not on any wall of {level_id} (nearest {dist:.3f} m)")
    swing_side = None
    if opening.kind == "door" and opening.swing_point is not None:
        probe = _swing_probe(opening, wall, dist)
        room = R.room_containing(rooms, probe)
        if room is not None:
            swing_side = room["id"]
        elif wall is None or not wall["exterior"]:
            # The drawing shows a swing side but no room lies there: not a
            # door to the outside (the wall is not exterior), so do not guess.
            status = "unverified"
            build.warn(f"{opening_id}: swing side ({probe[0]:.2f}, {probe[1]:.2f}) lies in no room of {level_id}")
    out = {"id": opening_id, "type": opening.kind, "level_id": level_id, "wall_id": wall["id"] if wall else "",
           "center": list(opening.center), "width": opening.width, "height": opening.height,
           "sill_height": opening.sill, "swing_side": swing_side, "status": status,
           "evidence": [opening.evidence] + [dict(e) for e in opening.extra_evidence or [] if isinstance(e, dict)]}
    if opening.assumed:
        out["assumed"] = list(opening.assumed)
    if opening.type_raw:
        out["type_raw"] = opening.type_raw
    if opening.operation is not None:                    # M10: kept through the pipeline (§1.6b row 17)
        out["operation"] = opening.operation
        out["operation_source"] = opening.operation_source
    return out


def _stair_room(rooms: list[dict], stair: dict) -> Optional[dict]:
    """The room holding the largest share of a stair's flights (their bands from start to end, the flight's width
    wide), or None when no room holds any of them (pure)."""
    from shapely.geometry import LineString, Polygon

    bands = []
    for f in stair.get("flights") or []:
        try:
            line = LineString([tuple(f["start"][:2]), tuple(f["end"][:2])])
            if line.length > 1e-6:
                bands.append(line.buffer(float(f["width"]) / 2.0, cap_style=2))
        except (KeyError, TypeError, ValueError):
            continue
    if not bands:
        return None
    best, area = None, 0.0
    for r in rooms:
        try:
            poly = Polygon(r["polygon"]).buffer(0)
        except (KeyError, TypeError, ValueError):
            continue
        a = sum(poly.intersection(b).area for b in bands)
        if a > area + 1e-9:
            best, area = r, a
    return best


def _furniture_dict(level_id: str, piece: FurnitureItem, piece_id: str, rooms: list[dict], build: ProjectBuild,
                    walls: Optional[list[dict]] = None) -> dict:
    piece.element_id = piece_id
    status = piece.status
    room = R.room_containing(rooms, piece.center)
    if piece.details.get("stair"):
        # 13 Nov 2026 (review BLD-04: real10's fire stair, its footprint centre on the wall between two rooms, lost its
        # room, and the architect then walled its hall's door gap): a stair's room is the one holding most of its
        # flights
        room = _stair_room(rooms, piece.details["stair"]) or room
    if room is None:
        status = "unverified"
        build.warn(f"{piece_id}: centre {piece.center} lies in no room of {level_id}")
    else:
        room["has_documented_furniture"] = True
    out = {"id": piece_id, "level_id": level_id, "room_id": room["id"] if room else None, "type": piece.type,
           "type_raw": piece.type_raw, "source": "from_documents",
           "footprint": {"center": list(piece.center), "size": list(piece.size), "rotation_deg": piece.rotation_deg},
           "front_deg": piece.front_deg, "height": None, "asset": None, "status": status,
           "evidence": [piece.evidence] + list(piece.extra_evidence)}
    if piece.type_method is not None:
        # Generic core pieces (docs/milestone7.md §1.3).
        out["type_method"] = piece.type_method
        out["type_candidates"] = list(piece.type_candidates)
        out["build"] = piece.details.get("build", True) is not False
        from wenart.recognition import symbols as RS_
        if piece.details.get("note") == RS_.TECHNICAL_NOTE and not out["build"]:
            # round 5a4 review (point 3): both passes said technical equipment (a heater or boiler its word names): the
            # reason reaches the building (report, scene manifest, Argus C4), and the outline stays an obstacle
            out["not_built_reason"] = RS_.TECHNICAL_NOTE
            out["equipment"] = "technical"
        if piece.details.get("structure_only"):
            # G3 (item 3): the code's drawn outline the vision answers' re-read replaced: room structure only
            out["structure_only"] = True
            out["not_built_reason"] = str((piece.details.get("not_furniture") or {}).get("reason") or "structure only")
            out.setdefault("details", {})["not_furniture"] = dict(piece.details.get("not_furniture") or {})
        if piece.details.get("front_assumed"):
            out["assumed"] = ["front_deg"]          # drawn front kept although both passes answered 'none' (review ingest-6)
        if piece.details.get("stair"):
            out["stair"] = piece.details["stair"]
            # 13 Nov 2026 (review B3-REG-03: a stair the numbered treads re-read kept its label inside the stair dict
            # only, so the report and the top-down view listed none): the piece carries adjusted_by_ai and the drawn
            # footprint at its top level, as the other code fixes do
            adj = out["stair"].get("adjusted_by_ai")
            if isinstance(adj, dict) and "adjusted_by_ai" not in out:
                out["adjusted_by_ai"] = dict(adj)
                dfp = (out["stair"].get("drawn_stair") or {}).get("footprint")
                if isinstance(dfp, dict) and dfp.get("center") is not None:
                    out["drawn_footprint"] = dict(dfp)
        if piece.details.get("drain"):
            out["drain"] = True             # 28 Nov 2026 (round 5a fix-up, TUB-1): a drain drawn in it (a tub, a tray)
        if piece.details.get("fixture_signs"):
            # 28 Nov 2026 (round 5a2, WET2-1 / WET2-4): what its strokes draw of a wet fixture (drain, quadrant,
            # diagonal) and the closed sub-outlines of a tray's or a bath's size inside it, for the wet-room rules
            out["drawn_signs"] = dict(piece.details["fixture_signs"])
        if piece.details.get("parts"):
            out["drawn_parts"] = [dict(x) for x in piece.details["parts"]]
        if piece.details.get("shape"):
            # A round outline (§6.4: a round side table); Blender reads shape / circle_fit.
            out["shape"] = piece.details["shape"]
            if piece.details.get("circle_fit"):
                out["circle_fit"] = dict(piece.details["circle_fit"])
        lo = piece.details.get("l_outline")
        if lo and piece.type == "sofa_corner":
            # Milestone 10 (§1.6b row 15): the drawn L of a corner sofa (generic/symbols.l_shape); never on another
            # type (schema conditional: shape L -> sofa_corner).
            out.update(shape="L", chaise_side=lo["chaise_side"], chaise_depth=lo["chaise_depth"],
                       seat_depth=lo["seat_depth"], chaise_width=lo["chaise_width"])
        run = piece.details.get("counter_run")
        if run:
            index = run.get("wall_index")
            wall_id = walls[index]["id"] if walls is not None and index is not None and 0 <= index < len(walls) \
                else run.get("wall_id")
            out["counter_run"] = {"wall_id": wall_id, "strokes": list(run.get("strokes") or [])}
        for conflict in (piece.details.get("ai_conflict"), piece.details.get("front_conflict")):
            if conflict:
                build.conflict(conflict["kind"], [piece_id], f"{piece_id}: {conflict['description']}",
                               conflict["resolution"])
    return out


def _level_review(build: ProjectBuild, level_id: str, ex: LevelExtraction, reason: str, marked: bool,
                  places: Optional[list] = None) -> None:
    """A review reason the level assembly finds (open outer loop, labels in no closed face): under
    ``failed_levels: build_marked`` for a region level (``marked``) it marks the level (``reading_review``, the places
    to check, a warning) instead of stopping the project; else the project needs review as before (4 Nov 2026,
    Milestone 14 R2, user: "never leave a level out; carry confidence instead")."""
    if not marked:
        build.review(reason)
        return
    ex.reading_review.append(reason)
    ex.reading_places.extend(places or [])
    build.marked_levels.add(level_id)
    build.warn(f"{reason} ({BUILT_MARKED_NOTE})")


def _finish_decisions(build: ProjectBuild, building: dict) -> None:
    """6 Nov 2026 (Milestone 14 R3, review): the reader's decision records finished from the FINAL building, after every
    pass that changes openings and walls (underground closing, twin walls, facade gaps, lift doors, gaps behind
    furniture): each record's ``final_answer`` is read again from the level's walls and openings
    (``decisions.final_answers_from_building``; the core's provisional answer stays as ``core_final_answer`` where it
    differs), the summary is counted again, and the undecided gaps whose weak answer the built level still holds become
    ``reading_places`` (kind ``undecided_gap``, RC7 numbers them; ``decisions.places_from_records``). A typical-floor
    copy keeps no records of its own (its file points to the original's) and gets no places. Never silent: the number
    of answers that changed after the core is in the summary (``final_changed_after_core``)."""
    if not build.decisions:
        return
    from wenart.ingest.generic import decisions as DEC

    levels = {lv["id"]: lv for lv in building.get("levels") or []}
    for level_id, records in build.decisions.items():
        level = levels.get(level_id)
        if level is None or level.get("typical_of"):
            continue
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == level_id]
        openings = [o for o in building.get("openings") or [] if o.get("level_id") == level_id]
        changed = DEC.final_answers_from_building(records, walls, openings)
        old = build.decision_summaries.get(level_id) or {}
        summary = DEC.summary(records)
        for key in ("wall_pairs_per_layer_rule", "pairs_without_record"):
            if key in old:
                summary[key] = old[key]
        summary["final_changed_after_core"] = changed
        build.decision_summaries[level_id] = summary
        places = DEC.places_from_records(records)
        if places:
            have = list(level.get("reading_places") or [])
            seen = {(round(float(p["at"][0]), 2), round(float(p["at"][1]), 2)) for p in have if p.get("at")}
            for p in places:
                key = (round(float(p["at"][0]), 2), round(float(p["at"][1]), 2))
                if key not in seen:
                    seen.add(key)
                    have.append(p)
            level["reading_places"] = have


def _mark_level(level: dict, ex: LevelExtraction) -> None:
    """``reading_confidence: low``, ``reading_review`` and ``reading_places`` on a level built with review reasons
    (``_build_marked``, ``_level_review``); nothing on a level without them (schema ``level``). The undecided gaps of
    Milestone 14 R3 are added at the end of the pipeline from the built level (``_finish_decisions``)."""
    if not ex.reading_review:
        return
    level["reading_confidence"] = READING_CONFIDENCE_LOW
    level["reading_review"] = list(ex.reading_review)
    places, seen = [], set()
    for p in ex.reading_places:                        # one place per label (the core and the assembly may both add it)
        key = (p.get("text"), round(float(p["at"][0]), 1), round(float(p["at"][1]), 1)) if p.get("at") else None
        if key in seen:
            continue
        seen.add(key)
        places.append(dict(p))
    if places:
        level["reading_places"] = places


def _level_dict(level_id: str, record: PageRecord, works: list[PageWork]) -> dict:
    label, order = record.level_label, record.level_order
    if label is None:
        normalised = normalise_level(record.level_label_raw or "")
        label, order = normalised if normalised else (level_id, 0)
    level = {
        "id": level_id, "label": label, "order": order, "elevation": round(order * LEVEL_PITCH, 3),
        "ceiling_height": DEFAULT_CEILING_HEIGHT, "ceiling_height_source": "assumed_default",
        "evidence": [e for w in works for e in w.record.evidence],
    }
    if record.label_source is not None:
        level["label_source"] = record.label_source
    if getattr(record, "typical_of", None):
        level["typical_of"] = record.typical_of       # real10: read from the typical floor plan of that level
    return level


def _generic_rooms(build: ProjectBuild, level_id: str, ex: LevelExtraction, part_answers=()) -> R.RoomResult:
    """Rooms of a generic page: faces of the bridged wall union (openings and separators), named by the label
    blocks (docs/milestone7.md §2.7). Round W1: ``part_answers`` are the brief's answers to the wall-part questions;
    the room conflicts are registered by ``_room_conflicts`` once the level's rooms are final."""
    from wenart.ingest.generic import topology as TP

    from wenart.ingest import twins as TW
    # G3 (item 3): the stairs the rooms are derived with are the code's (a stair only the vision answers typed changes
    # no room: twins.structure_type)
    stairs = [f for f in ex.furniture if TW.structure_type(f) == "stair"]
    real = [o for o in ex.openings if not o.virtual]
    union = TP.bridged_union(ex.walls, real, ex.separators)

    turkish = ex.report.get("unlabelled_label", R.UNLABELLED_LABEL) == R.UNLABELLED_LABEL
    all_faces = TP.faces(ex.walls, real, ex.separators)     # 3 Nov 2026: a light well's windows open onto other rooms

    # 21 Nov 2026 (the RC18 fix round): the drawing's texts in building metres (any layer), so a doorless face is
    # typed by the words drawn in it (an air shaft's H.B, a closet's YÜKLÜK) before its size makes it a light well
    page_texts = []
    if ex.transform_to_building:
        for t in ex.texts or []:
            if t.text and str(t.text).strip() and not str(t.text).strip().replace(".", "").replace(",", "").isdigit():
                page_texts.append((str(t.text), _to_building(ex, G.box_center(t.box) if t.box else t.start)))

    def face_type(poly):
        x0, y0, x1, y1 = poly.bounds
        near = [(t, q) for t, q in page_texts if x0 - 0.1 <= q[0] <= x1 + 0.1 and y0 - 0.1 <= q[1] <= y1 + 0.1]
        room_type, reason = TP.unlabelled_face_type(poly, ex.walls, real, stairs, others=all_faces, texts=near)
        label = TP.stair_room_label(poly, stairs, turkish)   # Milestone 11 (M8): a stair core is no "Oda"
        label = label or TP.light_well_label(reason, turkish)  # 3 Nov 2026 (real09): a light well is no "Oda"
        if reason and reason.startswith("named:") and "|" in reason:
            reason = reason.rsplit("|", 1)[0].rstrip()
        label = label or TP.closet_label(reason, turkish)      # 3 Nov 2026 (real10): a closet is a "Depo"
        label = label or TP.wet_cell_label(reason, turkish)    # 27 Nov 2026 (R21): a wet cell is a "Duş"
        # (every such name is a role name: ``label_role``, the reader's placeholder kept; rooms.derive_rooms)
        return (room_type, reason, label) if label else (room_type, reason)

    anchors = [_to_building(ex, t.start) for t in ex.labels]
    fallbacks = [_to_building(ex, G.box_center(t.box)) for t in ex.labels]
    # The separators go with the ready union so the faces they split are snapped back onto the separator line:
    # neighbouring rooms share it exactly (no 4 mm slit between their floors and ceilings, review dwgblender-1).
    # 6 Nov 2026 (reader target 5): the stairs let a small room's label give up a much larger face
    # Round G2 (G2-0): the other registered levels' footprints pick the main part of a multi-part wall union; a level
    # not registered to the others (its own frame) has none and keeps the largest part
    stack = None
    if level_id in build.level_footprints:
        stack = [poly for lid, polys in build.level_footprints.items() if lid != level_id for poly in polys] or None
    title_at = (ex.report or {}).get("level_title_at") if isinstance(ex.report, dict) else None
    title = _to_building(ex, title_at) if title_at and ex.transform_to_building else None
    result = R.derive_rooms(level_id, ex.walls, ex.labels, anchors, fallbacks, ex.file, build.ids, union=union,
                            separators=ex.separators,
                            unlabelled_label=ex.report.get("unlabelled_label", R.UNLABELLED_LABEL),
                            face_type=face_type, stairs=stairs, stack=stack, title=title, part_answers=part_answers)
    return result


def _room_conflicts(build: ProjectBuild, ex: LevelExtraction, result: R.RoomResult) -> None:
    """The conflicts of a generic page's rooms (label sizes, one face with two names), once the rooms are final."""
    system = ex.units_system
    for room_id, check in result.label_size_conflicts:
        measured = check["measured"]
        sides = " x ".join(U.format_length(v, system or "metric") for v in measured)
        offs = ", ".join(f"{v:+.1f}%" for v in check.get("off_pct", []))
        unverified = check.get("unverified")
        build.conflict("label_size_mismatch", [room_id],
                       f"{room_id}: label size '{check['text']}' vs the room's clear size {sides} ({offs})",
                       "drawn walls kept; room marked unverified" if unverified else
                       "drawn walls kept (within 10 %)")
    for room_id, label, others in result.multi_labels:
        build.conflict("other", [room_id], f"{room_id}: one face holds the room names '{label}' and "
                                           f"{', '.join(repr(o) for o in others)}",
                       "unresolved: first label kept, room unverified")


def _assemble_level(build: ProjectBuild, level_id: str, works: list[PageWork]) -> None:
    """Master page -> walls, rooms, openings, furniture; other pages -> evidence and count checks."""
    bld = build.building
    works = sorted(works, key=lambda w: w.rank)
    master = works[0]
    ex = master.extraction
    record = master.record
    level = _level_dict(level_id, record, works)
    bld["levels"].append(level)
    if record.region_id is not None and build.sheets is not None:
        from wenart.sheets import to_building as TB
        TB.level_fields(level, record, build.sheets, build.warn)      # heights from the section (M10)
    else:
        build.warn(f"Level {level_id}: ceiling height assumed {DEFAULT_CEILING_HEIGHT:.2f} m (no section drawing "
                   f"found)")
    ceiling = float(level["ceiling_height"])
    generic = ex.source_kind is not None

    # Rooms need the walls first (exterior flags come from the union).
    def derive(part_answers=()) -> R.RoomResult:
        if generic:
            return _generic_rooms(build, level_id, ex, part_answers)
        anchors = [_to_building(ex, t.start) for t in ex.labels]
        fallbacks = [_to_building(ex, G.box_center(t.box)) for t in ex.labels]
        return R.derive_rooms(level_id, ex.walls, ex.labels, anchors, fallbacks, ex.file, build.ids,
                              part_answers=part_answers)

    from wenart.ingest import parts_whole as PW
    from wenart.ingest import twins as TWN
    ids_state = (dict(build.ids._counts), set(build.ids._rooms))
    result = derive(PW.answers_for_level(build.wall_parts_brief, level_id, level["label"]))

    def derive_again(part_answers) -> R.RoomResult:
        build.ids._counts, build.ids._rooms = dict(ids_state[0]), set(ids_state[1])    # the ids of the first pass
        return derive(part_answers)

    # 6 Dec 2026 (round W1, "a part not built is not built at all"): a wall part R1 does not build leaves the level
    # whole (walls, openings, stairs, labels, dimensions); the level is derived again from what stays
    result, part_records, _found = PW.refuse_whole(
        level_id, ex, result, derive_again, _to_building, building=bld, out_dir=build.out_dir,
        stair_of=lambda f: TWN.structure_type(f) == "stair")
    for old_text, new_text in getattr(result, "reviewed", None) or []:
        # the warning that named the reason when the page was read says what became of it (nothing is deleted)
        for k, w in enumerate(bld["warnings"]):
            if old_text in w and "judged again" not in w:
                bld["warnings"][k] = (f"{w} [judged again after the wall parts not built left the level (rule "
                                      f"{PW.RULE}): " + (f"now '{new_text}'" if new_text else "it no longer holds") + "]")
    if getattr(result, "frame_shift", None):
        # the level's frame moved with its refused parts (``PW.rebase_frame``): the decisions of the level move with it
        PW.shift_records(build.decisions.get(level_id) or [], result.frame_shift, result.shifted_ids)
        build.warn(f"{level_id}: frame moved by ({-result.frame_shift[0]:+.3f}, {-result.frame_shift[1]:+.3f}) m to the "
                   f"min corner of the walls that stay (rule {PW.RULE})")
    if part_records:
        kept, moved = PW.split_decisions(build.decisions.get(level_id) or [],
                                         {r["part"]: PW.region_of(r) for r in part_records})
        build.decisions[level_id] = kept
        for r in part_records:
            r["decisions_moved"] = len(moved.get(r["part"], []))
            build.decisions_in_parts.setdefault(level_id, []).extend(moved.get(r["part"], []))
        build.wall_parts.extend(part_records)
    if generic:
        _room_conflicts(build, ex, result)
    for text in result.warnings:
        build.warn(text)
    # G1 review (1 Dec 2026, R1): a wall part that is no wing of the main part (another building, a variant, another
    # floor, a table) is not built; the architect is asked what it is
    # Round G2 (G2-0): every part decision of a multi-part wall union in the Milestone 14 decision log
    if getattr(result, "part_decisions", None):
        build.decisions.setdefault(level_id, []).extend(result.part_decisions)
    wp = {r["part"]: r for r in part_records}
    for up in getattr(result, "unbuilt_parts", None) or []:
        if up.get("brief"):
            continue                       # answered by the brief (a brief input): recorded in ``wall_parts``, no question
        rec = wp.get(up["part"]) or {}
        entry = {"id": f"part_{level_id}_{up['part']}", "kind": "wall_part_not_built", "reason": up["question"],
                 "crop": rec.get("crop"), "level_id": level_id, "center": up["center"], "size": up["size"],
                 "labels": up["labels"]}
        if rec:
            entry.update(outline=rec["outline"], bbox=rec["bbox"], counts=rec["counts"], ids=rec["ids"],
                         built=False, rule=rec.get("rule"))
        bld.setdefault("needs_review", []).append(entry)
    # 5 Nov 2026 (review): a one-plan project (no region) is marked the same way, never stopped
    marked = build.failed_levels == FAILED_LEVELS_DEFAULT
    from wenart.ingest.generic.core import CLOSURE_CONFIDENCE, OUTLINE_CLOSURE_RULE
    n_closure = sum(1 for w in ex.walls if isinstance(w.evidence, dict) and w.evidence.get("rule") == OUTLINE_CLOSURE_RULE)
    if n_closure:
        # the ring closes only through the outline closure's bridges: the level is low-confidence by construction
        _level_review(build, level_id, ex, f"{level_id}: outer ring closed by {n_closure} inferred wall(s) (confidence "
                                            f"{CLOSURE_CONFIDENCE:g}, rule {OUTLINE_CLOSURE_RULE})", marked)
    if ex.walls and not result.rooms:
        reason = f"{level_id}: {len(ex.walls)} wall(s) and no room closed on this level"
        if marked:
            _level_review(build, level_id, ex, reason, True)
        else:
            build.warn(reason)
    if level_id in build.below_unread:
        _level_review(build, level_id, ex, f"{level_id}: the level below ({build.below_unread[level_id]}) could not be "
                                            f"read (no scale, no frame or no wall there)", marked)
    if not result.closed and not any("outer walls do not close" in r for r in ex.review + ex.reading_review):
        _level_review(build, level_id, ex, f"{level_id}: outer walls do not form a closed loop ({master.where})", marked)
    if result.unplaced_labels:
        # A room label outside every face means the walls around that room do not close. 4 Nov 2026 (build_marked):
        # the rooms stay as they are (none invented); the labels are recorded on the level as places to check.
        names = ", ".join(f"'{t.text}'" for t in result.unplaced_labels)
        _level_review(build, level_id, ex, f"{level_id}: room labels outside every enclosed room ({names}); walls do "
                                            f"not close ({master.where})", marked,
                      places=[{"kind": "unplaced_label", "text": t.text,
                               "at": [round(v, 4) for v in _to_building(ex, t.start)],
                               "note": "a room label in no closed face: the walls around that room do not close",
                               **LRM.label_fields(getattr(t, "block", None))}
                              for t in result.unplaced_labels])
    _mark_level(level, ex)
    if ex.label_outside:                               # RC6 reads the place of an outside label from here, not from the warning's text
        level["label_outside"] = [dict(p) for p in ex.label_outside]
    if getattr(ex, "wall_decisions", None):               # R26-D: the wall reader's page-level decisions (RC6 reads the fallbacks)
        level["wall_decisions"] = [dict(r) for r in ex.wall_decisions]
    if generic:
        from wenart.ingest.generic import topology as TP
        build.unions[level_id] = TP.bridged_union(ex.walls, [o for o in ex.openings if not o.virtual],
                                                  ex.separators) if ex.walls else None
    else:
        build.unions[level_id] = R.wall_union(ex.walls) if ex.walls else None

    walls = [_wall_dict(level_id, w, build.ids.next("wall", level_id), ceiling) for w in ex.walls]
    bld["walls"].extend(walls)
    rooms = result.rooms
    for room in rooms:
        wall_ids = [walls[i]["id"] for i in result.room_walls.get(room["id"], [])]
        room["evidence"].append(B.evidence(ex.file, "derived", 1.0, entity="derived-from:" + ",".join(wall_ids)))
        if not room["evidence"]:
            room["evidence"].append(B.evidence(ex.file, "derived", 0.5, entity="derived-from:walls"))
    for i, text in enumerate(ex.labels):
        for room in rooms:
            if any(e is text.evidence for e in room["evidence"]):
                text.element_id = room["id"]
    if generic:
        _mirror_twin_rooms(build, level_id, ex, rooms)
        for text in ex.labels:
            room = R.room_containing(rooms, _to_building(ex, text.start))
            if room is not None and room["label_raw"] is not None:
                text.element_id = room["id"]
    if (ex.source_kind or "").startswith("raster"):
        _raster_room_labels(build, level_id, ex, rooms, master.where)
    bld["rooms"].extend(rooms)

    openings = []
    mirror_n: dict = {}
    for opening in list(ex.openings) + list(ex.separators):
        if str(opening.entity or "").startswith("inferred:mirror_twin:"):
            # 5 Nov 2026: a mirror copy (generic.mirror) has its own numbers (d_L0_m001), so a copy the reader no longer
            # makes does not shift the ids of the other elements; the copies may still shift among themselves (m002 ->
            # m001). Ids are reader hints only: the truth identifies its elements by place (reading_check.truth)
            mirror_n[opening.kind] = mirror_n.get(opening.kind, 0) + 1
            opening_id = f"{B.ID_PREFIX[opening.kind]}_{level_id}_m{mirror_n[opening.kind]:03d}"
        else:
            opening_id = build.ids.next(opening.kind, level_id)
        openings.append(_opening_dict(level_id, opening, opening_id, walls, rooms, build))
    bld["openings"].extend(openings)
    if generic:
        # Rooms bounded by a separator name it as evidence too.
        for opening, element in zip(list(ex.openings) + list(ex.separators), openings):
            if not opening.virtual or not opening.line:
                continue
            for room in rooms:
                if any(G.point_segment_distance(p, *opening.line) <= 0.01 for p in room["polygon"]):
                    room["evidence"].append(B.evidence(ex.file, "derived", 0.8, entity=f"separator:{element['id']}"))

    furniture = []
    for piece in ex.furniture:
        furniture.append(_furniture_dict(level_id, piece, build.ids.next("furniture", level_id), rooms, build, walls))
    bld["furniture"].extend(furniture)
    if ex.furniture or (ex.report or {}).get("questions"):
        # Its questions go to requests.json: furniture candidates, and the room_label questions of a raster page
        # (asked for every room face, furnished or not, §3.4).
        build.furniture_works.append(master)
        _publish_crops(build, master)               # fix round after P3: its questions are asked, so are its crops
    if generic:
        _add_site(build, level_id, ex)
    if record.region_id is not None:
        # Everything so far comes from the master region (the rooms' derived evidence too); the other works add
        # their own evidence below, tagged with their regions when they were read.
        for element in [*walls, *openings, *rooms, *furniture]:
            _tag_evidence(element.get("evidence"), record.region_id)

    for work in works[1:]:
        if work.record.kind in RASTER_KINDS:
            _merge_raster_evidence(build, level_id, level["label"], master, work, walls, openings, furniture, rooms)
        else:
            _merge_secondary(build, level_id, level["label"], master, work, walls, openings, furniture, rooms)
    # Fix round after P3 (16-17 Oct 2026): a secondary page's questions are never asked (only ``furniture_works`` go to
    # requests.json): the reading step must wait for none of them (``reading.NOT_ASKED_KEY``).
    from wenart.ingest.generic import reading as RD
    for work in works[1:]:
        if isinstance(work.extraction.report, dict) and all(w is not work for w in build.furniture_works):
            work.extraction.report[RD.NOT_ASKED_KEY] = (f"secondary page of {level_id}: the questions of "
                                                        f"{master.where} are asked")

    for work in works:
        if getattr(work.record, "typical_of", None):
            continue                     # real10: the typical floor plan's dimensions are checked once (its first level)
        _check_dimensions(build, work, walls, evidence_only=work is not master and work.record.kind in RASTER_KINDS)
    _check_areas(build, rooms, master, furniture)


def _raster_room_labels(build: ProjectBuild, level_id: str, ex: LevelExtraction, rooms: list[dict], where: str) -> None:
    """Rooms of a raster master page (§3.4): a name accepted by the two passes (or one pass equal to Tesseract)
    keeps the room's status and adds the passes' evidence; a name Tesseract read but no pass confirmed leaves the
    room ``unverified`` (and says so). Other Tesseract names of the face that an accepted name replaced are listed
    as warnings; a name both passes agree on against what Tesseract read is a conflict (OCR outranks AI: Tesseract's
    name kept, room ``unverified``)."""
    to_building = ex.transform_to_building
    for entry in (ex.report.get("raster") or {}).get("labels") or []:
        anchor = entry.get("anchor")
        if not anchor or len(anchor) < 2:
            continue
        room = R.room_containing(rooms, G.apply_affine(to_building, anchor))
        if room is None:
            continue
        for e in entry.get("evidence") or []:
            if e not in room["evidence"]:
                room["evidence"].insert(len([x for x in room["evidence"] if x["method"] != "derived"]), dict(e))
        if entry.get("label"):
            dropped = [n for n in entry.get("dropped") or [] if n != entry.get("ocr_spelling")]
            if dropped:
                build.warn(f"{room['id']}: Tesseract also read {', '.join(repr(n) for n in dropped)} in this room on "
                           f"{where}; replaced by the accepted label '{entry['label']}' (§3.4)")
            if entry.get("ocr_spelling"):
                build.warn(f"{room['id']}: room label '{entry['label']}' (two VLM passes) where Tesseract read "
                           f"'{entry['ocr_spelling']}' on {where}: no word disagrees, the passes' spelling kept")
            continue
        conflict = entry.get("conflict")
        if conflict:
            room["status"] = "unverified"
            build.conflict("other", [room["id"]],
                           f"{room['id']}: both VLM passes read the room name '{conflict['ai']}' but Tesseract read "
                           f"{', '.join(repr(n) for n in conflict['ocr'])} in the same room on {where}",
                           "OCR outranks AI: Tesseract's name kept, room unverified")
            continue
        if room["label_raw"] is not None:
            room["status"] = "unverified"
            build.warn(f"{room['id']}: room label '{room['label_raw']}' read by Tesseract only on {where}; not "
                       f"confirmed by the two VLM passes (§3.4), room unverified")


def _merge_raster_evidence(build: ProjectBuild, level_id: str, level_label: str, master: PageWork, work: PageWork,
                           walls: list[dict], openings: list[dict], furniture: list[dict], rooms: list[dict]) -> None:
    """A raster page of a level that has a better page is evidence only (docs/milestone7.md §0, §4.4): what it shows
    at the master's place (walls: centre line <= 0.10 m, thickness <= 0.05 m; doors and windows: same kind, centre
    <= 0.20 m; furniture: centre and sides <= 0.15 m; room names equal to the master's) adds its evidence to the
    master's element; nothing is added, moved or re-typed. Door, window and labelled-room counts are compared and a
    difference of more than one is a ``raster_count_mismatch`` conflict."""
    ex = work.extraction
    master_name = SOURCE_NAME.get(source_key(master.record), "document")
    sec_name = SOURCE_NAME.get(source_key(work.record), "document")

    def wall_hit(item: WallItem) -> Optional[dict]:
        mid = ((item.start[0] + item.end[0]) / 2.0, (item.start[1] + item.end[1]) / 2.0)
        best, best_d = None, RASTER_WALL_TOL
        for wall in walls:
            if G.angle_difference_deg(G.segment_angle_deg(wall["start"], wall["end"]) % 180.0,
                                      G.segment_angle_deg(item.start, item.end) % 180.0) > 3.0 and \
                    G.angle_difference_deg(G.segment_angle_deg(wall["start"], wall["end"]) % 180.0,
                                           (G.segment_angle_deg(item.start, item.end) + 180.0) % 180.0) > 3.0:
                continue
            if abs(wall["thickness"] - item.thickness) > RASTER_THICKNESS_TOL:
                continue
            d = G.point_segment_distance(mid, wall["start"], wall["end"])
            if d <= best_d:
                best, best_d = wall, d
        return best

    matched = {"walls": 0, "openings": 0, "furniture": 0, "labels": 0}
    for item in ex.walls:
        wall = wall_hit(item)
        if wall is not None:
            wall["evidence"].append(item.evidence)
            matched["walls"] += 1
    for item in ex.openings:
        hit = min((o for o in openings if o["type"] == item.kind),
                  key=lambda o: G.distance(item.center, o["center"]), default=None)
        if hit is not None and G.distance(item.center, hit["center"]) <= RASTER_OPENING_TOL:
            hit["evidence"].append(item.evidence)
            matched["openings"] += 1
    for item in ex.furniture:
        hit = min(furniture, key=lambda f: G.distance(item.center, f["footprint"]["center"]), default=None)
        if hit is None or G.distance(item.center, hit["footprint"]["center"]) > RASTER_FURNITURE_TOL:
            continue
        size = sorted(hit["footprint"]["size"])
        if all(abs(a - b) <= RASTER_FURNITURE_TOL for a, b in zip(sorted(item.size), size)):
            hit["evidence"].append(item.evidence)
            matched["furniture"] += 1
    labelled = 0
    for text in ex.labels:
        if text.block is not None and text.block.exterior:
            continue
        labelled += 1
        label, _, _ = B.normalise_room_label(text.text, turkish=text.turkish)
        room = R.room_containing(rooms, _to_building(ex, text.start))
        if room is not None and room["label"] == label:
            room["evidence"].insert(len([e for e in room["evidence"] if e["method"] != "derived"]), text.evidence)
            matched["labels"] += 1
    level_rooms = [r for r in rooms if r["label_raw"] is not None]
    counts = [("doors", len(ex.doors()), sum(1 for o in openings if o["type"] == "door")),
              ("windows", len(ex.windows()), sum(1 for o in openings if o["type"] == "window")),
              ("labelled rooms", labelled, len(level_rooms))]
    for what, theirs, mine in counts:
        if abs(theirs - mine) > RASTER_COUNT_TOL:
            ids = [o["id"] for o in openings if (what == "doors" and o["type"] == "door")
                   or (what == "windows" and o["type"] == "window")] if what != "labelled rooms" else \
                [r["id"] for r in level_rooms]
            build.conflict("raster_count_mismatch", ids or [level_id],
                           f"{level_label}: {master.where} has {mine} {what}, the {sec_name} {work.where} shows {theirs} "
                           f"(more than {RASTER_COUNT_TOL} apart)",
                           f"{master_name} wins; the {sec_name} is evidence only")
    build.warn(f"{level_label}: {work.where} ({sec_name}) is evidence only for {master.where}: "
               f"{matched['walls']} walls, {matched['openings']} openings, {matched['furniture']} furniture pieces and "
               f"{matched['labels']} room names confirmed")


def _add_site(build: ProjectBuild, level_id: str, ex: LevelExtraction) -> None:
    """The level's ``site`` block (building frame) into ``building["site"]``: plot and other boundary walls,
    exterior areas, decor and the openings of boundary walls; recorded, never built (§2.5)."""
    site = ex.site or {}
    target = build.building.setdefault("site", {"boundary_walls": [], "areas": [], "decor": [], "openings": []})
    ids = []
    for k, w in enumerate(site.get("boundary_walls", [])):
        item = {"id": w.get("id") or f"sw_{level_id}_{k + 1:03d}", "level_id": level_id, **{
            key: v for key, v in w.items() if key != "id"}}
        ids.append(item["id"])
        target["boundary_walls"].append(item)
    for a in site.get("areas", []):
        target["areas"].append({"id": a.get("id"), "level_id": level_id, **{k: v for k, v in a.items() if k != "id"}})
    # 3 Nov 2026: the voids the plan labels (generic.voids) become openings of the level's floor slab (slabs_block)
    for v in site.get("voids") or []:
        if v.get("polygon"):
            build.voids.append(dict(v, level_id=level_id))
    for d in site.get("decor", []):
        target["decor"].append({"id": d.get("id"), "level_id": level_id,
                                **{k: v for k, v in d.items() if k not in ("id", "box")}})
    # round S21 (18 Dec 2026): the bays of an unlabelled outdoor strip and the strips listed for the reader (``ingest.outdoor_strips``)
    for key in ("outdoor_strips", "outdoor_strips_listed"):
        for r in site.get(key) or []:
            target.setdefault(key, []).append(dict(r, id=f"{r['id']}_{level_id}", level_id=level_id))
    for k, o in enumerate(site.get("openings", [])):
        index = o.get("boundary_wall")
        item = {"id": f"so_{level_id}_{k + 1:03d}", "level_id": level_id, "type": o["type"], "center": o["center"],
                "width": o["width"], "boundary_wall_id": ids[index] if index is not None and index < len(ids) else None,
                "status": o.get("status", "verified"), "evidence": o.get("evidence", [])}
        target["openings"].append(item)


def _match(items, candidates, match_fn):
    """Greedy one-to-one matching; returns (pairs, unmatched items, unmatched candidates)."""
    taken = set()
    pairs = []
    unmatched = []
    for item in items:
        hit = None
        for j, cand in enumerate(candidates):
            if j in taken:
                continue
            if match_fn(item, cand):
                hit = j
                break
        if hit is None:
            unmatched.append(item)
        else:
            taken.add(hit)
            pairs.append((item, candidates[hit]))
    left = [c for j, c in enumerate(candidates) if j not in taken]
    return pairs, unmatched, left


def _footprint_disagreement(item: FurnitureItem, piece: dict, master_where: str, item_where: str) -> Optional[str]:
    """How the secondary page draws a matched piece differently, or None.

    The footprint is compared corner by corner (so a rectangle given with
    swapped width/depth and a 90 degree turn still agrees); the facing is
    compared only when both documents mark a front side.
    """
    fp = piece["footprint"]
    theirs = G.rotated_rectangle(item.center, item.size, item.rotation_deg)
    mine = G.rotated_rectangle(fp["center"], fp["size"], fp["rotation_deg"])
    if any(min(G.distance(a, b) for b in mine) > FURNITURE_TOL for a in theirs):
        return (f"footprint {fp['size'][0]:.2f} x {fp['size'][1]:.2f} m at {fp['rotation_deg']:.0f} deg in {master_where}, "
                f"{item.size[0]:.2f} x {item.size[1]:.2f} m at {item.rotation_deg:.0f} deg in {item_where}")
    if (item.front_deg is not None and piece["front_deg"] is not None
            and G.angle_difference_deg(item.rotation_deg, fp["rotation_deg"]) > ROTATION_TOL):
        return f"rotation {fp['rotation_deg']:.0f} deg in {master_where}, {item.rotation_deg:.0f} deg in {item_where}"
    return None


# Fix round after P3 (16-17 Oct 2026): what a secondary page draws beyond the master is added only when it neither
# repeats nor crosses the master's elements (``_extra_wall_problem``, ``_extra_opening_problem``,
# ``_extra_furniture_problem``). real04: the second plan region of the ground floor
# (r16, another drawing of the level) added its 10 m wall on the line of a 7.5 m master wall; the 2.6 m left over
# closed a bedroom bay with a drawn desk in it (no door), and its doors, wardrobes, beds and desks were added as
# second copies 0.12-0.16 m beside the master's.
EXTRA_WALL_LINE_SLACK = 0.02        # metres past half the thicker wall: an extra wall on a master wall's line
EXTRA_WALL_ANGLE_DEG = 2.0          # ... and parallel within this
EXTRA_WALL_MIN_LEFT = 0.05          # metres: less than this left after the trim is nothing left
EXTRA_WALL_IN_ROOM_MAX = 0.10       # metres of what is left that may lie inside the master's rooms
ROOM_INSIDE_MARGIN = 0.02           # metres: a centre line on a room outline (a bounding wall) is not inside it
EXTRA_OPENING_NEAR = 0.20           # metres: an extra door / window this close to a master one of its kind on its wall
EXTRA_FURNITURE_OVERLAP = 0.50      # share of the smaller footprint over a master piece: the same piece drawn again
EXTRA_FURNITURE_MISSED = 0.25       # ... over a master piece the secondary page does not draw at its place


def _short_entity(entity: Optional[str]) -> str:
    """The first entity id of an evidence entity list, with the count of the others (for report text)."""
    parts = [p for p in str(entity or "").split(",") if p]
    if not parts:
        return "?"
    return parts[0] + (f" (+{len(parts) - 1})" if len(parts) > 1 else "")


def _extra_wall_problem(item: WallItem, walls: list[dict], rooms: list[dict]) -> Optional[tuple[str, list[str]]]:
    """Why an extra wall of a secondary page is not added, as ``(reason, element ids it repeats or crosses)``, or
    None (it is added). The parts that lie on the line of a level wall (parallel within ``EXTRA_WALL_ANGLE_DEG``,
    centre lines at most half the thicker wall + ``EXTRA_WALL_LINE_SLACK`` apart) are trimmed off as the shell's
    overlap trim does; nothing left means the same wall drawn again; more than ``EXTRA_WALL_IN_ROOM_MAX`` of what is
    left inside the master's room outlines means a wall through a room the master draws open (CLAUDE.md: source
    geometry is the anchor, the master's rooms win over another drawing of the level)."""
    from shapely.geometry import LineString

    length = G.distance(item.start, item.end)
    if length < 1e-9:
        return "a wall of zero length", []
    ux, uy = (item.end[0] - item.start[0]) / length, (item.end[1] - item.start[1]) / length
    covered: list[tuple[float, float]] = []
    on_line: list[str] = []
    for wall in walls:
        wl = G.distance(wall["start"], wall["end"])
        if wl < 1e-9:
            continue
        diff = G.angle_difference_deg(G.segment_angle_deg(wall["start"], wall["end"]),
                                      G.segment_angle_deg(item.start, item.end))
        if min(diff, 180.0 - diff) > EXTRA_WALL_ANGLE_DEG:
            continue
        slack = max(float(wall["thickness"]), float(item.thickness)) / 2.0 + EXTRA_WALL_LINE_SLACK
        offsets = [abs((p[0] - item.start[0]) * -uy + (p[1] - item.start[1]) * ux)
                   for p in (wall["start"], wall["end"])]
        if max(offsets) > slack:
            continue
        a = (wall["start"][0] - item.start[0]) * ux + (wall["start"][1] - item.start[1]) * uy
        b = (wall["end"][0] - item.start[0]) * ux + (wall["end"][1] - item.start[1]) * uy
        lo, hi = max(min(a, b), 0.0), min(max(a, b), length)
        if hi - lo > 1e-9:
            covered.append((lo, hi))
            on_line.append(wall["id"])
    left: list[tuple[float, float]] = []
    start = 0.0
    for lo, hi in sorted(covered):
        if lo - start >= EXTRA_WALL_MIN_LEFT:
            left.append((start, lo))
        start = max(start, hi)
    if length - start >= EXTRA_WALL_MIN_LEFT:
        left.append((start, length))
    if not left:
        return f"it lies on the line of {', '.join(on_line)}: the same wall drawn again", on_line
    pieces = [LineString([(item.start[0] + ux * s0, item.start[1] + uy * s0),
                          (item.start[0] + ux * s1, item.start[1] + uy * s1)]) for s0, s1 in left]
    inside: dict[str, float] = {}
    for room in rooms:
        if len(room.get("polygon") or []) < 3:
            continue
        poly = Polygon(room["polygon"])
        if not poly.is_valid:
            poly = poly.buffer(0)
        core = poly.buffer(-ROOM_INSIDE_MARGIN)
        if core.is_empty:
            continue
        run = sum(piece.intersection(core).length for piece in pieces)
        if run > 1e-9:
            inside[room["id"]] = run
    total = sum(inside.values())
    if total <= EXTRA_WALL_IN_ROOM_MAX:
        return None
    kept = sum(s1 - s0 for s0, s1 in left)
    names = ", ".join(f"{rid} ({run:.2f} m)" for rid, run in sorted(inside.items(), key=lambda kv: -kv[1]))
    trimmed = f"after the trim on the line of {', '.join(on_line)} " if on_line else ""
    return (f"the {kept:.2f} m left {trimmed}runs through the master's room(s) {names}: a wall through a room the "
            f"master draws open"), on_line + sorted(inside, key=lambda rid: -inside[rid])


def _extra_opening_problem(item: OpeningItem, candidates: list[dict],
                           walls: list[dict]) -> Optional[tuple[str, list[str]]]:
    """Why an extra door or window of a secondary page is not added, or None: on the wall of a master opening of its
    kind, within ``EXTRA_OPENING_NEAR`` of it or with the two spans overlapping (two leaves in one place cannot be
    built; the master's opening is that one drawn again)."""
    wall, dist = _nearest_wall(item.center, item.rotation_deg, walls)
    if wall is None or dist > wall["thickness"] / 2 + WALL_TOL:
        return None
    for o in candidates:
        if o.get("wall_id") != wall["id"]:
            continue
        d = G.distance(item.center, o["center"])
        if d <= EXTRA_OPENING_NEAR or d < (float(item.width) + float(o["width"])) / 2.0 - 1e-9:
            return (f"{d:.2f} m from the master's {o['type']} {o['id']} on wall {wall['id']}: that {o['type']} drawn "
                    f"again"), [o["id"]]
    return None


def _extra_furniture_problem(item: FurnitureItem, candidates: list[dict], missing: list[dict], rooms: list[dict],
                             used: set) -> Optional[tuple[str, list[str]]]:
    """Why an extra piece of a secondary page is not added, or None: its footprint covers ``EXTRA_FURNITURE_OVERLAP``
    of a master piece (or of itself, the smaller one counts), or ``EXTRA_FURNITURE_MISSED`` of a master piece the
    secondary page does not draw at its place (``missing``: its own version of that piece), or it has the type and
    size (within ``FURNITURE_TOL``; an unknown type matches any) of such a missed piece in the same room (that piece
    drawn at another place; each missed piece explains one extra, ``used``)."""
    mine = Polygon(G.rotated_rectangle(item.center, item.size, item.rotation_deg))
    missed = {m["id"] for m in missing}
    for piece in candidates:
        fp = piece["footprint"]
        other = Polygon(G.rotated_rectangle(fp["center"], fp["size"], fp["rotation_deg"]))
        smaller = min(mine.area, other.area)
        if smaller <= 1e-9:
            continue
        share = mine.intersection(other).area / smaller
        limit = EXTRA_FURNITURE_MISSED if piece["id"] in missed else EXTRA_FURNITURE_OVERLAP
        if share >= limit:
            where = ", which the page does not draw at its place" if piece["id"] in missed else ""
            return (f"it overlaps the master's {piece['type']} {piece['id']} by {share:.0%} of the smaller footprint"
                    f"{where}: that piece drawn again"), [piece["id"]]
    room = R.room_containing(rooms, item.center)
    if room is None:
        return None
    size = sorted(float(v) for v in item.size)
    for piece in missing:
        if piece["id"] in used or piece.get("room_id") != room["id"]:
            continue
        if not (item.type == piece["type"] or "unknown" in (item.type, piece["type"])):
            continue
        if all(abs(a - b) <= FURNITURE_TOL for a, b in zip(size, sorted(float(v) for v in piece["footprint"]["size"]))):
            used.add(piece["id"])
            return (f"the same {piece['type']} footprint {size[1]:.2f} x {size[0]:.2f} m as the master's {piece['id']} "
                    f"in {room['id']}, which the secondary page does not draw at its place: that piece drawn "
                    f"elsewhere"), [piece["id"]]
    return None


def _plan_copy_check(build: ProjectBuild, level_id: str, master: PageWork, work: PageWork, walls: list[dict]) -> None:
    """Round S1 (6 Dec 2026, real14 holds its drawing set twice): the walls the reader built from a storey's copy against
    the walls of the level's base plan, laid on each other by the best shift (``copies.wall_check``: the share of one
    plan's wall points within 8 cm of the other's, both ways). At least 0.97 both ways: ``plan_copy: identical``
    (logged, a record in ``building["plan_copies"]``). Lower: a revision, a ``plan_copies_differ`` conflict naming the
    walls that differ (the longest of each side, with their lengths and places) and the plan that is read; the brief's
    ``plan_copies`` may name the other. The copy's own elements are then merged as for any secondary page."""
    from wenart.sheets import copies as CP

    ex = work.extraction
    base = [(tuple(w["start"]), tuple(w["end"])) for w in walls]
    copy = [(tuple(w.start), tuple(w.end)) for w in ex.walls]      # the walls are in the building frame (as ``wall_match``)
    if not base or not copy:
        return
    co = CP.wall_check(base, copy)
    base_id, copy_id = master.record.region_id, work.record.region_id
    chosen_by = "trust order"
    for lv in (build.sheets or {}).get("levels") or []:
        for rec in lv.get("copies") or []:
            if rec.get("region") == copy_id:
                chosen_by = rec.get("chosen_by") or chosen_by
    record = {"level_id": level_id, "base_region": base_id, "copy_region": copy_id, "walls": [len(base), len(copy)],
              "a_on_b": co["a_on_b"], "b_on_a": co["b_on_a"], "shift_m": co["shift_m"], "verdict": co["verdict"],
              "chosen_by": chosen_by}
    if co["verdict"] == "identical":
        build.building.setdefault("plan_copies", []).append(record)
        build.warn(f"plan_copy: identical: {copy_id} is {base_id} drawn again (level {level_id}; the built walls "
                   f"coincide {co['a_on_b']:.2f} / {co['b_on_a']:.2f}, {len(base)} and {len(copy)} walls)")
        return

    def named(items: list) -> str:
        return ", ".join(f"{n:.2f} m at ({s[0]:.1f}, {s[1]:.1f})-({e[0]:.1f}, {e[1]:.1f})" for n, s, e in items) or "none"

    text = (f"level {level_id}: {copy_id} is {base_id} drawn again with differences: the built walls coincide "
            f"{co['a_on_b']:.2f} / {co['b_on_a']:.2f} ({len(base)} walls on {base_id}, {len(copy)} on {copy_id}); "
            f"{co['only_copy_n']} wall(s) of {copy_id} ({co['only_copy_m']:.1f} m) are not on {base_id}"
            + (f", the longest {named(co['only_copy'][:3])}" if co["only_copy"] else "")
            + f"; {co['only_base_n']} wall(s) of {base_id} ({co['only_base_m']:.1f} m) are not on {copy_id}"
            + (f", the longest {named(co['only_base'][:3])}" if co["only_base"] else ""))
    record["only_copy"], record["only_base"] = co["only_copy"], co["only_base"]
    record["only_copy_m"], record["only_base_m"] = co["only_copy_m"], co["only_base_m"]
    build.building.setdefault("plan_copies", []).append(record)
    build.conflict("plan_copies_differ", [base_id, copy_id], text,
                   f"{base_id} is read (chosen by {chosen_by}); {copy_id}'s extra elements are added as unverified "
                   f"where they do not repeat or cross {base_id}'s; the brief's plan_copies names the other plan")


def _merge_secondary(build: ProjectBuild, level_id: str, level_label: str, master: PageWork, work: PageWork,
                     walls: list[dict], openings: list[dict], furniture: list[dict], rooms: list[dict]) -> None:
    """A secondary page of a level (not a raster page: ``_merge_raster_evidence``) against the master.

    What: its walls, doors, windows and furniture that match the master's add their evidence (a furniture piece drawn
    differently is a ``type_disagreement``); a count difference is a ``count_mismatch`` conflict naming the master's
    elements the page lacks and the page's extras. Its room labels confirm the master's rooms or disagree.

    Fix round after P3 (16-17 Oct 2026): an extra is added (``unverified``) only when it neither repeats nor crosses
    the master's elements: a wall is trimmed where it lies on the line of a level wall, and not added when nothing is
    left or when more than ``EXTRA_WALL_IN_ROOM_MAX`` of what is left runs through a master room
    (``_extra_wall_problem``); a door or window on the wall of a master one of its kind, within
    ``EXTRA_OPENING_NEAR`` or with overlapping spans, is not added (``_extra_opening_problem``); a piece covering
    half of a master piece, a quarter of one the page does not draw at its place, or with the type and size of such a
    missed piece in the same room, is not added (``_extra_furniture_problem``). The conflict lists every extra not
    added under ``not_added`` (kind, entity ids, region, reason, the master elements) and in its resolution
    ("... not added"); the master elements named are added to its ``element_ids``.
    Why: real04's second plan region of the ground floor (r16, another drawing of the level, registered 0.25 m RMS
    off the master r5) sealed a bedroom bay with a drawn desk in it and added second copies of doors, wardrobes, beds
    and desks beside the master's. How: the master's walls, openings and furniture at the time of the merge."""
    ex = work.extraction
    master_name = SOURCE_NAME.get(source_key(master.record), "document")
    sec_name = SOURCE_NAME.get(source_key(work.record), "document")
    if getattr(work.record, "copy_order", 0) == 1 and master.record.region_id and work.record.region_id \
            and work.record.file == master.record.file:
        # round S1: a storey drawn twice in one document, measured on walls (a DXF and its PDF are the cross-check below)
        _plan_copy_check(build, level_id, master, work, walls)

    def wall_match(item: WallItem, wall: dict) -> bool:
        return (G.distance(item.start, wall["start"]) <= WALL_TOL and G.distance(item.end, wall["end"]) <= WALL_TOL
                and abs(item.thickness - wall["thickness"]) <= WALL_TOL)

    def opening_match(item: OpeningItem, opening: dict) -> bool:
        return (item.kind == opening["type"] and G.distance(item.center, opening["center"]) <= OPENING_TOL
                and abs(item.width - opening["width"]) <= OPENING_TOL)

    def furniture_match(item: FurnitureItem, piece: dict) -> bool:
        same_type = item.type == piece["type"] or "unknown" in (item.type, piece["type"])
        return same_type and G.distance(item.center, piece["footprint"]["center"]) <= FURNITURE_TOL

    def furniture_disagreement(item: FurnitureItem, piece: dict) -> Optional[str]:
        return _footprint_disagreement(item, piece, master.where, work.where)

    def make_furniture(item: FurnitureItem, element_id: str) -> dict:
        return _furniture_dict(level_id, item, element_id, rooms, build, walls)

    # (kind, secondary items, master elements, match, build element, describe a disagreement)
    groups = [
        ("wall", ex.walls, walls, wall_match, lambda it, eid: _wall_dict(level_id, it, eid, DEFAULT_CEILING_HEIGHT), None),
        ("door", ex.doors(), [o for o in openings if o["type"] == "door"], opening_match,
         lambda it, eid: _opening_dict(level_id, it, eid, walls, rooms, build), None),
        ("window", ex.windows(), [o for o in openings if o["type"] == "window"], opening_match,
         lambda it, eid: _opening_dict(level_id, it, eid, walls, rooms, build), None),
    ]
    furniture_plan = work.record.page_class == "furniture_plan"
    if ex.furniture and not furniture and furniture_plan:
        # The master (a floor plan) draws no furniture: the furniture plan is
        # the furniture source of this level. Pieces keep the extractor's status.
        for item in ex.furniture:
            element = make_furniture(item, build.ids.next("furniture", level_id))
            build.building["furniture"].append(element)
            furniture.append(element)
        build.furniture_works.append(work)
        _publish_crops(build, work)                 # fix round after P3: its questions are asked, so are its crops
        build.warn(f"{level_label}: furniture taken from {work.where} ({len(ex.furniture)} pieces); "
                   f"{master.where} draws none")
    elif ex.furniture or (furniture and furniture_plan):
        # Both pages draw furniture, a page other than a furniture plan draws
        # what the master lacks, or a furniture plan draws none: cross-check.
        # A floor plan without furniture is normal and is not compared.
        groups.append(("furniture", ex.furniture, furniture, furniture_match, make_furniture, furniture_disagreement))
    target = {"wall": build.building["walls"], "door": build.building["openings"],
              "window": build.building["openings"], "furniture": build.building["furniture"]}
    plural = {"wall": "walls", "door": "doors", "window": "windows", "furniture": "furniture pieces"}
    for kind, items, candidates, match_fn, make, disagreement in groups:
        master_count, secondary_count = len(candidates), len(items)
        pairs, extra, missing = _match(items, candidates, match_fn)
        for item, element in pairs:
            element["evidence"].append(item.evidence)
            item.element_id = element["id"]
            text = disagreement(item, element) if disagreement else None
            if text is not None:
                element["status"] = item.status = "unverified"
                build.conflict("type_disagreement", [element["id"]],
                               f"{level_label}: {element['id']} ({element.get('type', kind)}) {text}",
                               f"{master_name} wins over {sec_name}, {kind} kept as drawn there")
        if not extra and not missing:
            continue
        element_ids = [m["id"] for m in missing]
        added = 0
        not_added: list[dict] = []
        used: set = set()
        for item in extra:
            # Fix round after P3: an extra that repeats or crosses the master's elements is not added.
            if kind == "wall":
                problem = _extra_wall_problem(item, walls, rooms)
            elif kind in ("door", "window"):
                problem = _extra_opening_problem(item, candidates, walls)
            else:
                problem = _extra_furniture_problem(item, candidates, missing, rooms, used)
            if problem is not None:
                reason, involved = problem
                evidence = item.evidence or {}
                not_added.append({"kind": kind, "entity": evidence.get("entity") or item.entity,
                                  "region_id": evidence.get("region_id"), "reason": reason,
                                  "element_ids": list(involved)})
                build.warn(f"{level_label}: extra {kind} {_short_entity(evidence.get('entity') or item.entity)} of "
                           f"{work.where} not added: {reason}")
                continue
            item.status = "unverified"
            element = make(item, build.ids.next(kind, level_id))
            element["status"] = "unverified"
            target[kind].append(element)
            if kind in ("door", "window"):
                openings.append(element)
            elif kind == "wall":
                walls.append(element)
            else:
                furniture.append(element)
            element_ids.append(element["id"])
            added += 1
        for entry in not_added:
            element_ids.extend(i for i in entry["element_ids"] if i not in element_ids)
        description = (f"{level_label}: {master.where} has {master_count} {plural[kind]}, "
                       f"{work.where} has {secondary_count}")
        resolution = f"{master_name} wins over {sec_name}, {kind} kept"
        if added:
            resolution += f"; {added} extra from {sec_name} added as unverified"
        if not_added:
            resolution += (f"; {len(not_added)} extra from {sec_name} not added ("
                           + "; ".join(f"{_short_entity(e['entity'])}: {e['reason']}" for e in not_added) + ")")
        entry = build.conflict("count_mismatch", element_ids, description, resolution)
        if not_added:
            entry["not_added"] = not_added

    # Room labels of the secondary page confirm the master's rooms, or disagree.
    for text in ex.labels:
        if text.block is not None and text.block.exterior:
            continue
        label, _, _ = B.normalise_room_label(text.text, turkish=text.turkish)
        anchor = _to_building(ex, text.start)
        room = R.room_containing(rooms, anchor) or R.room_containing(rooms, _to_building(ex, G.box_center(text.box)))
        if room is None:
            build.warn(f"{work.where}: label '{text.text}' lies in no room of {level_id}")
            continue
        room["evidence"].insert(len([e for e in room["evidence"] if e["method"] != "derived"]), text.evidence)
        text.element_id = room["id"]
        if room["label"] == label:
            continue
        if room["label_raw"] is None:
            # The master page has no label for this face; it stays unverified
            # under the master's placeholder name, the secondary's text is evidence.
            build.warn(f"{work.where}: label '{text.text}' names room {room['id']}, which has no label in {master.where}")
            continue
        room["status"] = "unverified"
        build.conflict("type_disagreement", [room["id"]],
                       f"{level_label}: {master.where} labels room {room['id']} '{room['label']}', "
                       f"{work.where} labels it '{label}'",
                       f"{master_name} wins over {sec_name}, label kept")


def _link_dimension_walls(dim: DimensionItem, walls: list[dict]) -> list[str]:
    """Nearest parallel wall(s) whose centre line covers the measured span."""
    direction = G.segment_angle_deg(dim.p1, dim.p2)
    hits = []
    for wall in walls:
        angle = G.segment_angle_deg(wall["start"], wall["end"])
        diff = G.angle_difference_deg(direction, angle)
        if min(diff, 180.0 - diff) > 1.0:
            continue
        length = G.distance(wall["start"], wall["end"])
        if length < 1e-9:
            continue
        ux = (wall["end"][0] - wall["start"][0]) / length
        uy = (wall["end"][1] - wall["start"][1]) / length
        ts = [((p[0] - wall["start"][0]) * ux + (p[1] - wall["start"][1]) * uy) for p in (dim.p1, dim.p2)]
        if min(ts) < -WALL_TOL or max(ts) > length + WALL_TOL:
            continue
        offset = abs((dim.p1[0] - wall["start"][0]) * -uy + (dim.p1[1] - wall["start"][1]) * ux)
        hits.append((offset, wall["id"]))
    if not hits:
        return []
    hits.sort()
    nearest = hits[0][0]
    return [wall_id for offset, wall_id in hits if offset - nearest <= WALL_TOL]


TEXT_FACTOR_TOL = 0.05          # real10: the median dimension text within 5 % of 10 / 100 / 1000 x the measured length


def dimension_text_factor(dimensions: list) -> float:
    """real10 (1 Nov 2026): the unit factor of a page's dimension texts: a plan drawn in metres (at 1:50) writes its
    dimensions in centimetres (``20`` beside a 0.20 m wall). The median of printed / measured within
    ``TEXT_FACTOR_TOL`` of 10, 100 or 1000 gives that factor; else 1 (the texts are in the drawing's own unit)."""
    import statistics as _st

    ratios = [d.printed_value / d.measured for d in dimensions if d.printed_value and d.measured and d.measured > 0]
    if len(ratios) < 3:
        return 1.0
    med = _st.median(ratios)
    for f in (100.0, 1000.0, 10.0):
        if abs(med / f - 1.0) <= TEXT_FACTOR_TOL:
            return f
    return 1.0


def _check_dimensions(build: ProjectBuild, work: PageWork, walls: list[dict], evidence_only: bool = False) -> None:
    """Dimension text vs measured length. On an evidence-only raster page (§0) the dimensions measure that page's
    own raster geometry (the master's geometry is kept), so a difference is reported as a warning, not a conflict."""
    ex = work.extraction
    source = SOURCE_NAME.get(source_key(work.record), "document")
    factor = dimension_text_factor(ex.dimensions)
    if factor != 1.0:
        build.warn(f"{work.where}: the dimension texts are written in "
                   f"{ {10.0: 'decimetres', 100.0: 'centimetres', 1000.0: 'millimetres'}[factor]} (the median text is "
                   f"{factor:g} x the measured length); they are compared as such")
    for dim in ex.dimensions:
        dim.wall_ids = _link_dimension_walls(dim, walls)
        if dim.printed_value is None or dim.measured <= 0:
            continue
        diff = abs(dim.printed_value / factor - dim.measured)
        if diff <= PRINT_EPS or diff / dim.measured <= DIMENSION_TOL:
            continue
        pct = diff / dim.measured * 100.0
        if evidence_only:
            build.warn(f"{work.where} (evidence only): dimension text {dim.printed} vs {dim.measured:.2f} m measured on "
                       f"the raster ({pct:.1f}%)")
            continue
        entry = build.conflict("dimension_vs_measured", dim.wall_ids or [work.extraction.level_id],
                               f"{work.where}: dimension text {dim.printed} vs measured {dim.measured:.2f} m ({pct:.1f}%)",
                               f"kept measured geometry ({source})")
        dim.conflict_id = entry["description"]


def stair_area(room: dict, furniture: list[dict]) -> float:
    """Milestone 11 (decision D4): the floor area the drawn stairs of a room take (their footprints inside its
    polygon, m²): a stair opening is not counted in a printed room area."""
    from wenart.ingest.generic import topology as TP

    stairs = [f for f in furniture if f.get("room_id") == room["id"] and f.get("type") == "stair"]
    if not stairs or len(room.get("polygon") or []) < 3:
        return 0.0
    return round(TP.stair_fill(room["polygon"], stairs) * Polygon(room["polygon"]).area, 3)


def _check_areas(build: ProjectBuild, rooms: list[dict], master: PageWork,
                 furniture: Optional[list[dict]] = None) -> None:
    """Area label vs polygon (Milestone 11, decision D4): the label is compared with the polygon and with the polygon
    minus its stair openings (``stair_area``), the closer one counts; ``AREA_TOL`` (8 %, as the generic label check)."""
    for room in rooms:
        label_area = room.get("area_label")
        if label_area is None or room["area_computed"] <= 0:
            continue
        stairs = stair_area(room, furniture or [])
        net = room["area_computed"] - stairs
        diff = abs(label_area - room["area_computed"])
        if stairs > 0 and abs(label_area - net) < diff:
            diff = abs(label_area - net)
        else:
            stairs = 0.0
        if diff <= PRINT_EPS:
            continue
        pct = diff / label_area * 100.0
        description = (f"Label says {format_m2(label_area)} m², polygon gives {format_m2(room['area_computed'])} m² "
                       + (f"minus the stair {format_m2(stairs)} m² = {format_m2(net)} m² " if stairs else "")
                       + f"({pct:.1f}%)")
        if diff / label_area <= AREA_TOL:
            resolution = f"within tolerance ({AREA_TOL * 100:.0f}%), kept polygon from {master.record.file}"
        else:
            resolution = f"over {AREA_TOL * 100:.0f}%: room marked unverified, polygon from {master.record.file} kept"
            room["status"] = "unverified"
        build.conflict("area_label_vs_computed", [room["id"]], description, resolution)


def _check_outlines(build: ProjectBuild) -> None:
    """Exterior rings of all levels should coincide (same building footprint)."""
    levels = []
    for lv in build.building["levels"]:
        union = build.unions.get(lv["id"])
        if union is None:
            continue
        if union.geom_type != "Polygon":
            # Disconnected wall groups have no single exterior ring; the level
            # is already a review reason, so only say why it is not compared.
            build.warn(f"outline check skipped for {lv['id']}: walls do not form one closed loop ({union.geom_type})")
            continue
        levels.append(lv)
    if len(levels) < 2:
        return
    base = next((lv for lv in levels if lv["id"] == "L0"), levels[0])
    base_poly = Polygon(build.unions[base["id"]].exterior)
    for lv in levels:
        if lv is base:
            continue
        poly = Polygon(build.unions[lv["id"]].exterior)
        distance = base_poly.hausdorff_distance(poly)
        if distance > OUTLINE_TOL:
            build.conflict("outline_mismatch", [base["id"], lv["id"]],
                           f"Outer wall outline of {lv['label']} differs from {base['label']} by up to {distance:.3f} m "
                           f"(areas {base_poly.area:.2f} / {poly.area:.2f} m²)",
                           "unresolved: each level kept as drawn")


# --------------------------------------------------------------------------
# Documents, debug images, report
# --------------------------------------------------------------------------

def _source_kind(record: PageRecord, work: Optional[PageWork]) -> Optional[str]:
    if work is not None and work.extraction.source_kind:
        return work.extraction.source_kind
    if record.format in ("dxf", "dwg"):
        return "dxf"
    if record.format == "pdf" and record.kind == "vector":
        return "cad_pdf"
    if record.kind in RASTER_KINDS and record.extractor == "raster":
        return "raster_scan" if record.kind == "scan" else "raster_photo"
    return None


def _documents(records: list[PageRecord], works: dict, out_dir: Path, project_dir: Path, build: ProjectBuild) -> list[dict]:
    docs: dict[str, dict] = {}
    for record in records:
        doc = docs.setdefault(record.file, {"id": "doc_" + B.slugify(record.file), "file": record.file,
                                            "format": record.format, "converter": record.converter, "pages": []})
        if record.conversion:
            doc["conversion"] = {k: v for k, v in record.conversion.items() if k != "converter"}
        entry = record.to_json()
        work = works.get(record.key)
        if work is not None:
            # M10: a CAD region's unit comes from the sheets unit check (method unit_check when it overrode the
            # header, §1.6b row 3); the extractor used that unit.
            entry["scale"] = record.scale if record.units_override is not None and record.scale else \
                work.extraction.scale
            entry["transform_to_building"] = work.extraction.transform_to_building
            if work.extraction.report.get("mirrored"):      # round R6 (cause 1): the record carries its frame: this page was mirrored before the core read it
                entry["mirrored"] = work.extraction.report["mirrored"]
            doc["unit_system"] = work.extraction.units_system or "metric"
            if work.extraction.report.get("rectified_image"):
                entry["rectified_image"] = work.extraction.report["rectified_image"]
                entry["to_original"] = work.extraction.report["to_original"]
            if work.extraction.report.get("aspect"):
                entry["aspect"] = dict(work.extraction.report["aspect"])     # photos: the sheet ratio (§4.1)
        if work is None and record.region_id is not None and entry.get("transform_to_building") \
                and any(build.frame_shift):
            tf = list(entry["transform_to_building"])              # a registered site plan, in the core's frame
            tf[2], tf[5] = tf[2] - build.frame_shift[0], tf[5] - build.frame_shift[1]
            entry["transform_to_building"] = tf
        kind = _source_kind(record, work)
        if kind is not None and "source_kind" not in doc:
            doc["source_kind"] = kind
        debug_path = _debug_image(record, work, out_dir, project_dir, build)
        entry["debug_image"] = debug_path.relative_to(out_dir).as_posix() if debug_path else None
        doc["pages"].append(entry)
    return list(docs.values())


def _raster_debug_images(record: PageRecord, work: PageWork, out_path: Path, build: ProjectBuild) -> Optional[Path]:
    """Raster pages (§4.1): the overlays drawn on the **original** image through ``to_original`` (walls, openings,
    rooms, furniture, labels as on generic pages, coloured by method and confidence; the wall mask warped onto it;
    the page quad of a photo) and the same overlays on the rectified image (``<name>_rectified.png``)."""
    import cv2
    from PIL import Image

    ex = work.extraction
    rp = ex.report.get("raster_page")
    if rp is None or rp.original is None:
        return None
    h_page = np.asarray(ex.report["to_original"], dtype=np.float64)
    original = np.asarray(rp.original, dtype=np.uint8)
    factor = min(1.0, DI.IMAGE_MAX_WIDTH / float(original.shape[1]))

    def to_orig(p):
        x, y = p[0], p[1]
        w = h_page[2, 0] * x + h_page[2, 1] * y + h_page[2, 2]
        return (((h_page[0, 0] * x + h_page[0, 1] * y + h_page[0, 2]) / w + 0.5) * factor,
                ((h_page[1, 0] * x + h_page[1, 1] * y + h_page[1, 2]) / w + 0.5) * factor)

    items = _generic_debug_items(work, build.building)
    note = (f"{record.file} p{record.page}: {record.page_class} / {record.kind}"
            + (" (evidence only)" if (ex.report.get("raster") or {}).get("evidence_only") else ""))
    rect = rp.rect
    page_h = rp.image.shape[0]
    mask = ex.report.get("mask")
    s = ex.report.get("units_to_m") or 1.0

    def mask_page_px() -> Optional[np.ndarray]:
        """The core's wall mask (page metres) resampled onto the rectified image's pixels."""
        if mask is None or not np.asarray(mask.mask).any():
            return None
        x0, y1 = mask.origin
        px = mask.px / s                                   # page units per mask pixel
        # Rectified pixel (c, r) centre = page (c + 0.5, H - r - 0.5) -> mask (col, row).
        a = np.array([[1.0 / px, 0.0, (0.5 - x0 / s) / px - 0.5],
                      [0.0, 1.0 / px, (y1 / s - page_h + 0.5) / px - 0.5]], np.float64)
        return cv2.warpAffine(np.asarray(mask.mask).astype(np.uint8), a, (rp.image.shape[1], page_h),
                              flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)

    def tinted(base: np.ndarray, m: Optional[np.ndarray]) -> Image.Image:
        img = Image.fromarray(base).convert("RGB")
        if m is not None and m.any():
            tint = Image.new("RGBA", img.size, DI.MASK_COLOUR + (0,))
            tint.putalpha(Image.fromarray((m > 0).astype(np.uint8) * DI.MASK_ALPHA))
            img = Image.alpha_composite(img.convert("RGBA"), tint).convert("RGB")
        return img

    m_rect = mask_page_px()
    # On the original: warp the mask with the rectified -> original homography, then scale for display.
    m_orig = None
    if m_rect is not None:
        m_orig = cv2.warpPerspective(m_rect, np.asarray(rect.to_original, np.float64),
                                     (original.shape[1], original.shape[0]), flags=cv2.INTER_NEAREST, borderValue=0)
    base = original if factor == 1.0 else cv2.resize(original, None, fx=factor, fy=factor,
                                                      interpolation=cv2.INTER_AREA)
    if m_orig is not None and factor != 1.0:
        m_orig = cv2.resize(m_orig, (base.shape[1], base.shape[0]), interpolation=cv2.INTER_NEAREST)
    orig_items = list(items)
    if rect.quad:
        quad = [(p[0] + 0.5, p[1] + 0.5) for p in rect.quad]
        # The page quad is in original pixels already: give it in page units by mapping back.
        inv = np.linalg.inv(h_page)
        quad_page = []
        for x, y in quad:
            v = inv @ np.array([x - 0.5, y - 0.5, 1.0])
            quad_page.append((v[0] / v[2], v[1] / v[2]))
        orig_items.append(DI.DebugItem(quad_page, "raster", 1.0, label="page quad", colour=(0, 160, 160), width=2))
    raster = DI.PageRaster(image=tinted(base, m_orig), to_pixels=to_orig)
    DI.write_debug_image(raster, orig_items, out_path,
                         note=DI.legend_note(note + " | drawn on the original image", generic=True)
                         + f"; {READING_LEGEND}")
    rect_raster = DI.PageRaster(image=tinted(rp.image, m_rect), to_pixels=lambda p: (p[0], page_h - p[1]))
    DI.write_debug_image(rect_raster, items, out_path.with_name(out_path.stem + "_rectified.png"),
                         note=DI.legend_note(note + " | rectified page", generic=True) + f"; {READING_LEGEND}")
    return out_path


def _debug_image(record: PageRecord, work: Optional[PageWork], out_dir: Path, project_dir: Path,
                 build: ProjectBuild) -> Optional[Path]:
    region = f"_{record.region_id}" if record.region_id else ""
    out_path = out_dir / "debug" / f"{B.slugify(record.file)}_p{record.page}{region}.png"
    if work is not None and work.record.kind in RASTER_KINDS and work.extraction.report.get("raster_page"):
        try:
            done = _raster_debug_images(record, work, out_path, build)
        except Exception as exc:  # noqa: BLE001 - a failed debug image must not stop the pipeline
            build.warn(f"{record.file} p{record.page}: debug image not rendered ({exc})")
            done = None
        if done is not None:
            return done
    source = Path(record.source_path) if record.source_path else project_dir / record.file
    generic = work is not None and work.extraction.source_kind is not None
    try:
        if record.format == "pdf":
            raster = DI.raster_from_pdf(source, record.page, dpi=GENERIC_PDF_DPI if generic else DI.PDF_DPI)
        elif record.format in ("dxf", "dwg") and record.region_box is not None:
            # round A: strokes coloured by their role; round R6 (review pass 1, finding 5): a mirrored storey is drawn mirrored, as the core read it
            raster = DI.raster_from_region(source, record.file, record.region_box, mirrored=_region_mirror(record),
                                           units_to_m=record.units_override)
        elif record.format in ("dxf", "dwg"):
            raster = DI.raster_from_dxf(source)
        else:
            raster = DI.raster_from_image(source)
    except Exception as exc:  # noqa: BLE001 - a failed debug image must not stop the pipeline
        build.warn(f"{record.file} p{record.page}: debug image not rendered ({exc})")
        return None
    items: list[DI.DebugItem] = []
    note = f"{record.file} p{record.page}: {record.page_class} / {record.kind}"
    if raster.note:                       # e.g. stray entities left out of the DXF window (DI.drawing_window)
        note += f" | {raster.note}"
    if work is None:
        note += f" | skipped: {record.skip_reason}" if record.skip_reason else " | not extracted"
    elif generic:
        items = _generic_debug_items(work, build.building)
        mask = work.extraction.report.get("mask")
        if mask is not None:
            DI.overlay_mask(raster, mask, work.extraction.report.get("units_to_m") or 1.0)
        DI.write_debug_image(raster, items, out_path,
                             note=DI.legend_note(note, generic=True) + f"; {READING_LEGEND}")
        return out_path
    else:
        items = _debug_items(work)
    DI.write_debug_image(raster, items, out_path, note=DI.legend_note(note))
    return out_path


def _generic_debug_items(work: PageWork, building: dict) -> list[DI.DebugItem]:
    """Overlays of a generic page (docs/milestone7.md §2.9): wall centre lines by method and confidence, doors with
    their swing arc, windows, doorless openings dashed, separators dashed magenta, rooms with label and type,
    furniture by ``type_method`` (rule green, block_name blue, ai_two_pass cyan, none red striped), site grey,
    scale dimensions orange. The wall mask is drawn under them (``DI.overlay_mask``)."""
    ex = work.extraction
    to_page = G.invert_affine(ex.transform_to_building)

    def page(pts) -> list:
        return [G.apply_affine(to_page, p) for p in pts]

    items: list[DI.DebugItem] = []
    level_id = ex.level_id
    for room in work.rooms:
        label = f"{room['id']} {room['label']} ({room['room_type']})"
        items.append(DI.DebugItem(page(room["polygon"]), "derived", 1.0, label=label, status=room["status"], width=1))
    for wall in ex.walls:
        corners = G.centerline_to_rectangle(wall.start, wall.end, wall.thickness)
        items.append(DI.DebugItem(page(corners), wall.evidence["method"], wall.evidence["confidence"],
                                  label=wall.element_id or "", status=wall.status, width=1))
        items.append(DI.DebugItem(page([wall.start, wall.end]), wall.evidence["method"],
                                  wall.evidence["confidence"], closed=False, width=2))
    for opening in ex.openings:
        corners = G.box_corners(opening.box)
        method = opening.evidence.get("method", "vector")
        conf = opening.evidence.get("confidence", 1.0)
        if opening.kind == "opening":
            items.append(DI.DebugItem(corners, method, conf, label=opening.element_id or "?", status=opening.status,
                                      dashed=True))
            continue
        items.append(DI.DebugItem(corners, method, conf, label=opening.element_id or "?", status=opening.status))
        if opening.kind == "door" and opening.swing_point is not None:
            # The swing: a quarter circle from the hinge side over the swing point (drawn, not measured).
            c = opening.center
            r = opening.width
            rot = math.radians(opening.rotation_deg)
            u = (math.cos(rot), math.sin(rot))
            v = (opening.swing_point[0] - c[0], opening.swing_point[1] - c[1])
            norm = math.hypot(*v) or 1.0
            v = (v[0] / norm, v[1] / norm)
            hinge = (c[0] - u[0] * r / 2.0, c[1] - u[1] * r / 2.0)
            arc = [(hinge[0] + r * (math.cos(a) * u[0] + math.sin(a) * v[0]),
                    hinge[1] + r * (math.cos(a) * u[1] + math.sin(a) * v[1]))
                   for a in [k * math.pi / 2 / 12 for k in range(13)]]
            items.append(DI.DebugItem(page(arc), method, conf, closed=False, width=1))
    for sep in ex.separators:
        if sep.line:
            items.append(DI.DebugItem(page(list(sep.line)), "derived", 1.0, label=sep.element_id or "sep",
                                      colour=DI.SEPARATOR_COLOUR, dashed=True, closed=False, width=3))
    # Milestone 12 (track R): the pieces as the reading step left them (type, footprint, not built); the symbols it
    # moved out of the furniture and the level marks (track L) are drawn in their own colours.
    pieces = {f["id"]: f for f in building.get("furniture") or []}
    for piece in ex.furniture:
        bp = pieces.get(piece.element_id)
        if piece.element_id and bp is None:
            continue                                    # moved to the symbols, drawn below
        fp = bp["footprint"] if bp else {"center": piece.center, "size": piece.size, "rotation_deg": piece.rotation_deg}
        corners = G.rotated_rectangle(fp["center"], fp["size"], fp["rotation_deg"])
        method = (bp or {}).get("type_method") or piece.type_method or "none"
        ftype = bp["type"] if bp else piece.type
        not_built = bp is not None and bp.get("build") is False
        items.append(DI.DebugItem(page(corners), "vector", piece.evidence.get("confidence", 0.9),
                                  label=f"{piece.element_id or '?'} {ftype}" + (" (not built)" if not_built else ""),
                                  status=bp["status"] if bp else piece.status,
                                  colour=DI.TYPE_METHOD_COLOURS.get(method, DI.TYPE_METHOD_COLOURS["none"]),
                                  striped=method == "none" or ftype == "unknown", dashed=not_built))
    page_ids = {p.element_id for p in ex.furniture if p.element_id}
    for sym in building.get("symbols") or []:
        fp = sym.get("footprint")
        if sym.get("level_id") != level_id or not fp or (sym.get("former_piece_id") and
                                                           sym["former_piece_id"] not in page_ids):
            continue
        corners = G.rotated_rectangle(fp["center"], fp["size"], fp.get("rotation_deg") or 0.0)
        items.append(DI.DebugItem(page(corners), "derived", 1.0, label=f"{sym['id']} {sym['kind']}",
                                  colour=SYMBOL_COLOUR, dashed=True, width=1))
    for mark in building.get("level_marks") or []:
        pt = mark.get("point")
        if mark.get("level_id") not in (None, level_id) or not pt:
            continue
        p = G.apply_affine(to_page, pt)
        size = 0.15 / float(ex.transform_to_building[0] or 1.0)
        box = [p[0] - size, p[1] - size, p[0] + size, p[1] + size]
        items.append(DI.DebugItem(G.box_corners(box), "derived", 1.0, label=f"{mark['id']} {mark.get('raw', '')}",
                                  colour=LEVEL_MARK_COLOUR, width=2))
    site = building.get("site") or {}
    for w in site.get("boundary_walls", []):
        if w.get("level_id") != level_id:
            continue
        corners = G.centerline_to_rectangle(w["start"], w["end"], w["thickness"])
        items.append(DI.DebugItem(page(corners), "derived", 1.0, label=w["id"], colour=DI.SITE_COLOUR, width=1))
    for d in site.get("decor", []):
        if d.get("level_id") != level_id:
            continue
        corners = G.rotated_rectangle(d["center"], d["size"], 0.0)
        items.append(DI.DebugItem(page(corners), "derived", 1.0, label=d.get("kind", ""), colour=DI.SITE_COLOUR,
                                  width=1))
    for a in site.get("areas", []):
        if a.get("level_id") != level_id or not a.get("anchor"):
            continue
        p = G.apply_affine(to_page, a["anchor"])
        box = [p[0] - 1, p[1] - 1, p[0] + 1, p[1] + 1]
        items.append(DI.DebugItem(G.box_corners(box), "derived", 1.0, label=f"{a['id']} (site)",
                                  colour=DI.SITE_COLOUR, width=1))
    for dim in ex.report.get("dims_page") or []:
        items.append(DI.DebugItem([dim.p1, dim.p2], "vector", 1.0, label=dim.text, colour=DI.DIMENSION_COLOUR,
                                  closed=False, width=3))
    for text in ex.labels:
        items.append(DI.DebugItem(G.box_corners(text.box), "vector", 1.0, label="", width=1))
    return items


def _debug_items(work: PageWork) -> list[DI.DebugItem]:
    ex = work.extraction
    to_page = G.invert_affine(ex.transform_to_building)
    items = []
    for room in work.rooms:
        items.append(DI.DebugItem([G.apply_affine(to_page, p) for p in room["polygon"]], "derived", 1.0,
                                  label=room["id"], status=room["status"], width=1))
    for wall in ex.walls:
        corners = G.centerline_to_rectangle(wall.start, wall.end, wall.thickness)
        items.append(DI.DebugItem([G.apply_affine(to_page, c) for c in corners], "vector", wall.evidence["confidence"],
                                  label=wall.element_id or "", status=wall.status))
    for opening in ex.openings:
        items.append(DI.DebugItem(G.box_corners(opening.box), "vector", opening.evidence["confidence"],
                                  label=opening.element_id or "?", status=opening.status))
    for piece in ex.furniture:
        corners = G.rotated_rectangle(piece.center, piece.size, piece.rotation_deg)
        items.append(DI.DebugItem([G.apply_affine(to_page, c) for c in corners], "vector", piece.evidence["confidence"],
                                  label=f"{piece.element_id or '?'} {piece.type}", status=piece.status))
    for text in ex.texts:
        if text.role == "dimension":
            continue
        label = text.element_id or text.role
        items.append(DI.DebugItem(G.box_corners(text.box), "vector", 1.0, label=label, width=1))
    for dim in ex.dimensions:
        status = "unverified" if dim.conflict_id else "verified"
        label = dim.printed if not dim.conflict_id else f"{dim.printed} != {dim.measured:.2f}"
        items.append(DI.DebugItem(G.box_corners(dim.box), "vector", 1.0, label=label, status=status, width=1))
    return items


def _length(metres: Optional[float], system: Optional[str]) -> str:
    """A length in the project's system: imperial ``11' 3" (3.43 m)``, metric ``3,43 m``; ``-`` for None."""
    if metres is None:
        return "-"
    if system == "imperial":
        return f"{U.format_length(metres, 'imperial')} ({metres:.2f} m)"
    return U.format_length(metres, "metric")


def _cell(text) -> str:
    return str(text).replace("|", "/").replace("\n", " ")


def _generic_sections(b: dict, build: ProjectBuild) -> list[str]:
    """Report sections of the generic core (docs/milestone7.md §2.9)."""
    system = b["project"].get("unit_system")
    lines = ["", "## Units", ""]
    lines.append(f"Project unit system: **{system or 'metric'}**"
                 + (" (lengths in feet and inches, metres in brackets)" if system == "imperial" else ""))
    lines += ["", "| Document | Unit system | Source kind |", "|---|---|---|"]
    for doc in b["documents"]:
        lines.append(f"| {doc['file']} | {doc.get('unit_system') or '-'} | {doc.get('source_kind') or '-'} |")

    lines += ["", "## Scale", ""]
    for work in build.generic:
        ex = work.extraction
        sc = ex.scale or {}
        lines.append(f"**{work.where}**: {sc.get('metres_per_unit', 0):.6g} m/unit, method "
                     f"`{sc.get('method', '-')}`, confidence {sc.get('confidence', 0):.2f}")
        lines.append("")
        rows = ex.report.get("dimensions") or []
        if rows:
            lines += ["| Dimension text | Printed | Measured (page units) | Measured | Ratio (m/unit) | Off | "
                      "End marks |", "|---|---|---|---|---|---|---|"]
            for r in rows:
                off = f"{r['off_pct']:+.2f}%" if "off_pct" in r else "-"
                lines.append(f"| {_cell(r['text'])} | {_length(r['printed_m'], system)} | {r['measured_units']:.2f} | "
                             f"{_length(r.get('measured_m'), system)} | {r['ratio']:.6g} | {off} | "
                             f"{' / '.join(r['end_marks'])} ({r['how']}) |")
            lines.append("")
        labels = ex.report.get("size_labels") or []
        if labels:
            lines += ["| Room-size label | Printed | Measured (clear size) | Off | Status |", "|---|---|---|---|---|"]
            for r in labels:
                printed = f"{_length(r['width_m'], system)} x {_length(r['length_m'], system)}"
                measured = " x ".join(_length(v, system) for v in r["measured"])
                off = ", ".join(f"{v:+.1f}%" for v in r.get("off_pct", [])) or "-"
                lines.append(f"| {_cell(r['name'])} ({_cell(r['text'])}) | {printed} | {measured} | {off} | "
                             f"{r['status']} |")
            lines.append("")
        lines += [f"- {_cell(reason)}" for reason in ex.report.get("scale_reasons") or []]
        lines.append("")

    rooms = [r for r in b["rooms"] if r.get("label_size")]
    lines += ["## Room size labels", ""]
    if rooms:
        lines += ["| Room | Label size | Measured | Status |", "|---|---|---|---|"]
        for r in rooms:
            ls = r["label_size"]
            measured = " x ".join(_length(v, system) for v in ls.get("measured") or []) or "-"
            lines.append(f"| {r['id']} | {_cell(ls['text'])} | {measured} | {ls['status']} |")
    else:
        lines.append("None.")

    site = b.get("site") or {}
    lines += ["", "## Site", "", "Recorded, not built."]
    if any(site.get(k) for k in ("boundary_walls", "areas", "decor", "openings")):
        lines += ["", "| Id | What | Detail |", "|---|---|---|"]
        for w in site.get("boundary_walls", []):
            length = G.distance(w["start"], w["end"])
            lines.append(f"| {w['id']} | boundary wall ({w['kind']}) | {_length(length, system)} long, "
                         f"{_length(w['thickness'], system)} thick |")
        for a in site.get("areas", []):
            ls = a.get("label_size") or {}
            measured = " x ".join(_length(v, system) for v in ls.get("measured") or []) or "-"
            detail = f"label size {ls.get('text') or '-'}, measured {measured} ({ls.get('status', '-')})"
            if a.get("polygon") is None:
                detail += ", no closed outline"
            lines.append(f"| {a['id']} | area '{_cell(a['label'])}' | {detail} |")
        for d in site.get("decor", []):
            lines.append(f"| {d['id']} | decor ({d['kind']}) | {' x '.join(_length(v, system) for v in d['size'])} |")
        for o in site.get("openings", []):
            lines.append(f"| {o['id']} | {o['type']} in {o.get('boundary_wall_id') or '-'} | "
                         f"{_length(o['width'], system)} wide |")
    else:
        lines += ["", "None."]

    lines += ["", "## Separators", ""]
    seps = [(work, e) for work in build.generic for e in work.extraction.report.get("separators") or []]
    if seps:
        lines += ["| Page | Kind | Length | Kept | Reason |", "|---|---|---|---|---|"]
        for work, e in seps:
            lines.append(f"| {work.where} | {e.get('kind', '-')} | {_length(e.get('length'), system)} | "
                         f"{'yes' if e.get('kept') else 'no'} | {_cell(e.get('reason', '-'))} |")
    else:
        lines.append("None considered.")

    lines += ["", "## Gaps", ""]
    gaps = [(work, e) for work in build.generic for e in work.extraction.report.get("gaps") or []
            if e.get("kind") not in ("free_end", "wall_piece")]      # wall_piece entries are page notes
    if gaps:
        # Fix round after P6b (23 Oct 2026; F_reading's ask): the rule that decided the gap (``openings.GAP_RULES``:
        # lined_gap, inside_wall, wall_faces, no_glass) and its note, or the closing warning, next to its class; the
        # windows dropped for want of glass (kind continuous, class none) are rows of their own.
        lines += ["| Page | Kind | Class | Width | Owned strokes | Rule and note |", "|---|---|---|---|---|---|"]
        for work, e in gaps:
            owned = e.get("owned") or []
            owned_text = ", ".join(owned[:6]) + (f" (+{len(owned) - 6})" if len(owned) > 6 else "") if owned else "-"
            cls = e.get("class", "-")
            why = "; ".join(x for x in (e.get("rule"), e.get("note") or e.get("warning")) if x) or "-"
            lines.append(f"| {work.where} | {e.get('kind')} | {cls} | {_length(e.get('width'), system)} | "
                         f"{_cell(owned_text)} | {_cell(why)} |")
    else:
        lines.append("None.")

    lines += ["", "## Furniture typing", ""]
    typed = [f for f in b["furniture"] if f.get("type_method")]
    if typed:
        lines += ["| Piece | Type | Method | Candidates | Build | Status |", "|---|---|---|---|---|---|"]
        for f in typed:
            cands = "; ".join(f"pass {c.get('pass')}: {c.get('type')}" for c in f.get("type_candidates") or []) or "-"
            notes = [e.get("note") for e in f["evidence"] if e.get("note")]
            method = f["type_method"] + (f" ({_cell(notes[0])})" if notes else "")
            lines.append(f"| {f['id']} | {f['type']} | {method} | {_cell(cands)} | "
                         f"{'yes' if f.get('build', True) else 'no (drawn symbol, not built)'} | {f['status']} |")
    else:
        lines.append("None.")
    if build.questions:
        # Also when no piece is typed (a raster page asks its room labels with or without furniture).
        lines += ["", f"Recognition questions: {len(build.questions)} (`recognition/requests.json`), "
                      f"{unanswered_text(build)}."]
    withdrawn = getattr(build, "code_typed", None) or {}
    if withdrawn:
        # Milestone 13 (K3): the questions code answered before the AI are not asked at all. Build round 3: with
        # the method (twin | level | block | group_member, or context:<type> for the drawing's context rules).
        how = getattr(build, "code_typed_methods", None) or {}
        named = ", ".join(f"{k} -> {pid} [{how.get(k) or 'code'}]" for k, pid in sorted(withdrawn.items()))
        lines += ["", f"Recognition questions withdrawn (typed by code before the AI, K3): {len(withdrawn)} "
                      f"({named})."]

    lines += ["", "## Assumed values", ""]
    assumed = []
    for doc in b["documents"]:
        for page in doc.get("pages") or []:
            if (page.get("aspect") or {}).get("assumed"):
                assumed.append(f"{doc['file']} p{page['page']}: {aspect_text(page['aspect'])}")
    for lv in b["levels"]:
        if lv.get("label_source") == "assumed":
            assumed.append(f"{lv['id']}: level '{lv['label']}' assumed (no level title on the page)")
        assumed.append(f"{lv['id']}: ceiling height {lv['ceiling_height']:.2f} m ({lv['ceiling_height_source']})")
    for o in b["openings"]:
        for key in o.get("assumed") or []:
            value = o.get(key)
            assumed.append(f"{o['id']} ({o['type']}): {key.replace('_', ' ')} "
                           f"{_length(value, system) if value is not None else '-'}")
    for f in b["furniture"]:
        if "front_deg" in (f.get("assumed") or []):
            front = f"{f['front_deg']:.0f} deg" if f.get("front_deg") is not None else "-"
            assumed.append(f"{f['id']} ({f['type']}): front {front} assumed (the drawn front kept; both AI passes "
                           f"answered 'none')")
        stair = f.get("stair")
        if stair:
            what = [k[:-len("_assumed")] for k in ("direction_assumed", "turn_assumed", "void_assumed") if stair.get(k)]
            if what:
                assumed.append(f"{f['id']} (stair): {', '.join(what)} assumed"
                               + (f" ({_cell(stair['reason'])})" if stair.get("reason") else ""))
    lines += [f"- {a}" for a in assumed] or ["None."]
    return lines


def _m10_sections(b: dict) -> list[str]:
    """Report sections of a multi-region project (docs/milestone10.md §3.1): the levels by region and variant, the
    levels left out, the variants, slabs and roof (values from the section or assumed), the drawn facade faces and
    elevations (with their plan check) and the site."""
    def val(v) -> str:
        if not v or v.get("value") is None:
            return "-"
        return f"{v['value']:.2f}" + (" (assumed)" if v.get("method") == "assumed" else "")

    lines = ["", "## Building (sheets)", "",
             "| Level | Kind | Variant | Region | Elevation | Source | Ceiling | Source |", "|---|---|---|---|---|---|---|---|"]
    for lv in b["levels"]:
        lines.append(f"| {lv['id']} | {lv.get('kind') or '-'} | {lv.get('variant') or '-'} | "
                     f"{lv.get('region_id') or '-'} | {lv['elevation']:.2f} | {lv.get('elevation_source') or '-'} | "
                     f"{lv['ceiling_height']:.2f} | {lv['ceiling_height_source']} |")
    left = b.get("levels_left_out") or []
    lines += ["", "Levels left out (failed_levels):", ""]
    lines += [f"- {x['label']} ({x.get('region_id') or '-'}): {_cell(x['reason'])}" for x in left] or ["- none"]
    # 4 Nov 2026 (Milestone 14 R2): the levels built although their reading has review reasons (build_marked)
    low = [lv for lv in b["levels"] if lv.get("reading_confidence") == READING_CONFIDENCE_LOW]
    lines += ["", f"Levels built with low reading confidence (failed_levels: {FAILED_LEVELS_DEFAULT}; the reading "
                  f"check lists their places under RC7):", ""]
    lines += [f"- {lv['id']} {lv['label']} ({lv.get('region_id') or '-'}): "
              + "; ".join(_cell(r) for r in lv.get("reading_review") or [])
              + (f"; {len(lv['reading_places'])} label(s) in no closed face" if lv.get("reading_places") else "")
              for lv in low] or ["- none"]
    lines += ["", "| Variant | Label | Levels | Rooms changed | Exterior changed |", "|---|---|---|---|---|"]
    for v in b.get("variants") or []:
        lines.append(f"| {v['id']} | {_cell(v['label'])} | {', '.join(v['levels'])} | "
                     f"{', '.join(v.get('rooms_changed') or []) or '-'} | {v.get('exterior_changed')} |")
    lines += ["", "| Slab | Top z | Thickness | Source | Stair voids |", "|---|---|---|---|---|"]
    for s in b.get("slabs") or []:
        lines.append(f"| {s['id']} | {s['z_top']:.2f} | {s['thickness']:.2f} | {s['thickness_source']} | "
                     f"{len(s.get('openings') or [])} |")
    roof = b.get("roof")
    if roof:
        pitches = ", ".join(val(p) for p in roof.get("pitches_deg") or []) or "-"
        lines += ["", f"Roof: **{roof['type']}** ({roof['type_source']}); eaves {val(roof.get('eaves_height'))} m, "
                      f"ridge {val(roof.get('ridge_height'))} m, pitches {pitches} deg, overhang "
                      f"{val(roof.get('overhang'))} m, thickness {val(roof.get('thickness'))} m; assumed: "
                      f"{', '.join(roof.get('assumed') or []) or 'none'}"]
    else:
        lines += ["", "Roof: not drawn."]
    facade = b.get("facade") or {}
    lines += ["", "Facade (drawn faces only; every other look is resolved by the build):", ""]
    lines += [f"- {f['side']}: {f['material']}" + (f" z {f['z_range'][0]:.2f} to {f['z_range'][1]:.2f} m"
                                                    if f.get("z_range") else " (whole height)")
              for f in facade.get("faces") or []] or ["- none drawn"]
    for e in facade.get("elevations") or []:
        check = e.get("plan_check")
        text = (f"plan check: {check['matched']} matched, {check['missing']} on the plans only, {check['extra']} on "
                f"the elevation only" if check else "not checked against the plans (side not placed)")
        lines.append(f"- elevation {e['region_id']} ({e['side']}): {e['windows']} windows, {e['doors']} doors; {text}")
    site = b.get("site") or {}
    if site:
        north = site.get("north_deg")
        north_text = f"north {north['value']:.1f} deg" if north else "north unknown"
        lines += ["", f"Site: plot {'drawn' if site.get('plot') else 'not drawn'}; "
                      f"{len(site.get('paving') or [])} paving, {len(site.get('grass') or [])} grass, "
                      f"{len(site.get('parking') or [])} parking surfaces; {len(site.get('areas') or [])} labels; "
                      f"{north_text}"]
    return lines


def _notes_section(build: ProjectBuild) -> list[str]:
    """``LevelExtraction.notes`` of every extracted page (rule outcomes: strokes and drawn details dropped, the photo
    aspect, unanswered candidates, ...), one block per page; a note's own '<file> p<n>: ' prefix is left out."""
    lines = ["", "## Notes", ""]
    for where, notes, secondary in build.page_notes:
        lines += [f"### {where}" + (" (evidence-only page)" if secondary else ""), ""]
        for note in notes:
            text = note[len(where) + 2:] if note.startswith(where + ": ") else note
            lines.append(f"- {text}")
        lines.append("")
    return lines[:-1]


def write_report(building: dict, out_path: Path, review_reasons: list[str],
                 build: Optional[ProjectBuild] = None) -> Path:
    b = building
    lines = [f"# Ingest report: {b['project']['id']}", ""]
    lines.append(f"Status: **{b['status']}**" + (f" ({'; '.join(review_reasons)})" if review_reasons else ""))
    lines.append(f"Source: `{b['project']['source_folder']}`, pipeline commit `{b['project']['pipeline_commit']}`, "
                 f"created {b['project']['created_utc']}")
    lines += ["", "## Documents", "", "| File | Page | Class | Kind | Level | Scale | Confidence | Skip reason | Debug image |",
              "|---|---|---|---|---|---|---|---|---|"]
    for doc in b["documents"]:
        for page in doc["pages"]:
            scale = page["scale"]
            scale_text = f"{scale['metres_per_unit']:.6g} m/unit ({scale['method']})" if scale else "-"
            page_cell = f"{page['page']} {page['region_id']}" if page.get("region_id") else page["page"]
            lines.append(f"| {doc['file']} | {page_cell} | {page['class']} | {page['kind']} | {page['level_id'] or '-'} | "
                         f"{scale_text} | {page['confidence']:.2f} | {page['skip_reason'] or '-'} | {page['debug_image'] or '-'} |")
    lines += ["", "## Levels", "", "| Level | Label | Order | Elevation | Ceiling | Walls | Openings | Rooms | Furniture |",
              "|---|---|---|---|---|---|---|---|---|"]
    for lv in b["levels"]:
        lid = lv["id"]
        counts = [sum(1 for x in b[key] if x["level_id"] == lid) for key in ("walls", "openings", "rooms", "furniture")]
        label = lv["label"] + (" (assumed)" if lv.get("label_source") == "assumed" else "")
        lines.append(f"| {lid} | {label} | {lv['order']} | {lv['elevation']:.2f} | {lv['ceiling_height']:.2f} "
                     f"({lv['ceiling_height_source']}) | {counts[0]} | {counts[1]} | {counts[2]} | {counts[3]} |")
    lines += ["", "## Rooms", "", "| Room | Level | Label | As drawn | Type | Area computed | Area label | "
              "Furniture in documents | Status |", "|---|---|---|---|---|---|---|---|---|"]
    for r in b["rooms"]:
        area_label = format_m2(r["area_label"]) if r["area_label"] is not None else "-"
        drawn = _cell(r["label_raw"]) if r["label_raw"] else "—"
        lines.append(f"| {r['id']} | {r['level_id']} | {r['label']} | {drawn} | "
                     f"{r['room_type']} | {format_m2(r['area_computed'])} | {area_label} | "
                     f"{'yes' if r['has_documented_furniture'] else 'no'} | {r['status']} |")
    lines += ["", "## Furniture", "", "| Piece | Level | Room | Type | As drawn | Source | Size (m) | Rotation | Status | File |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for f in b["furniture"]:
        fp = f["footprint"]
        lines.append(f"| {f['id']} | {f['level_id']} | {f['room_id'] or '-'} | {f['type']} | {f['type_raw'] or '-'} | {f['source']} | "
                     f"{fp['size'][0]:.2f} x {fp['size'][1]:.2f} | {fp['rotation_deg']:.0f} | {f['status']} | {f['evidence'][0]['file']} |")
    lines += _inferred_section(b)
    lines += _reading_section(b, build)
    if build is not None and getattr(build, "sheets", None) is not None:
        lines += _m10_sections(b)
    if build is not None and build.generic:
        lines += _generic_sections(b, build)
    if build is not None and build.page_notes:
        lines += _notes_section(build)
    lines += ["", "## Conflicts", ""]
    if b["conflicts"]:
        lines += ["| Id | Kind | Elements | Description | Resolution |", "|---|---|---|---|---|"]
        for c in b["conflicts"]:
            lines.append(f"| {c['id']} | {c['kind']} | {', '.join(c['element_ids'])} | {_cell(c['description'])} | "
                         f"{_cell(c['resolution'])} |")
    else:
        lines.append("None.")
    lines += ["", "## Unverified", ""]
    lines += [f"- {x}" for x in b["unverified"]] or ["None."]
    lines += ["", "## Warnings", ""]
    lines += [f"- {w}" for w in b["warnings"]] or ["None."]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------

SECONDARY_CROPS_DIR = "secondary"     # fix round after P3: <out>/recognition/secondary/<page>/crops


def _page_tag(record: PageRecord) -> str:
    """A folder name for one page or region (``r16``, ``plan_p2``)."""
    import re

    raw = record.region_id or f"{Path(record.file).stem}_p{record.page}"
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(raw)) or "page"


def _crop_leads(records: list[PageRecord], selected_alts: set, sheets: Optional[dict]) -> set:
    """Fix round after P3 (16-17 Oct 2026): the keys of the generic plan pages that write their recognition crops to
    ``<out>/recognition/crops``: per level, the page that ranks first (``page_rank``, then the read order, as
    ``_assemble_level`` picks the master). Why: the core numbers a page's candidates per level (``sym_L0_001`` ...),
    so a second page of the level (real04: the plan regions r5 and r16 of the ground floor) wrote its crops over the
    master's of the same key, and the AI read r16's shower for r5's desk question. The other pages write theirs to
    ``recognition/secondary/<page>/crops`` (never asked); a page that turns out to be asked after all (its level's
    first page could not be read, or a furniture plan furnishes the level) is published by ``_publish_crops``."""
    best: dict[str, tuple] = {}
    for record in records:
        if record.extractor != "generic" or record.level_id is None or record.kind != "vector" \
                or record.page_class not in ("floor_plan", "furniture_plan") or record.level_problem \
                or (record.skip_reason and (record.region_id is not None or record.format == "dwg"
                                            or record.skip_reason == SHX_TEXT_REASON)):
            continue
        if sheets is not None and record.region_id is not None and record.base_level_id \
                and record.level_id not in selected_alts:
            continue
        rank = page_rank(record)
        if record.level_id not in best or rank < best[record.level_id][0]:
            best[record.level_id] = (rank, record.key)
    return {key for _rank, key in best.values()}


def _publish_crops(build: ProjectBuild, work: PageWork) -> int:
    """Fix round after P3: a page whose crops went to its own folder (``report["crop_dir"]``) and whose questions are
    asked after all: its question images are copied to ``<out>/recognition/crops`` (where requests.json points)
    and its pieces point there again. Returns the number of files copied."""
    import shutil

    from wenart.recognition import answers as A

    report = work.extraction.report if isinstance(work.extraction.report, dict) else {}
    rel = report.get("crop_dir")
    if not rel:
        return 0
    copied = 0
    if build.out_dir is not None:
        src = Path(build.out_dir) / rel
        dst = Path(build.out_dir) / RECOGNITION_DIR / A.CROPS_DIR
        for q in report.get("questions") or []:
            for image in q.get("images") or []:
                name = Path(str(image)).name
                if (src / name).is_file():
                    dst.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src / name, dst / name)
                    copied += 1
    report.pop("crop_dir", None)
    for item in work.extraction.furniture:
        item.details.pop("crop_dir", None)
    build.warn(f"{work.where}: its recognition questions are asked; {copied} crop images published to "
               f"{RECOGNITION_DIR}/{A.CROPS_DIR}")
    return copied


PLACED_RESIDUAL_MAX_M = 1.0      # G3: a level placed by its core, stairs or grid lies this close to the reference outline


def registration_holds(reg: Optional[dict]) -> bool:
    """G3 (the tie rule's review, 2 Dec 2026): a region's registration holds when it is the reference, when its core,
    stairs or grid placed it (``register.PLACED_METHODS``) with its outline within ``PLACED_RESIDUAL_MAX_M`` of the
    reference's, or when its outline fit lies within the residual the sheets stage accepts (``register.RESIDUAL_MAX_M``;
    beyond it the stage raises a ``registration_residual`` conflict and every level is built as drawn). A record
    without registration (one plan) holds: there is nothing to lay it on (pure)."""
    from wenart.sheets import register as RGS
    if not isinstance(reg, dict):
        return True
    if reg.get("method") == "reference":
        return True
    if reg.get("method") == RGS.AGENT_METHOD and (reg.get("agent") or {}).get("measured") is True:
        return True                      # round R2: a storey the reasoning reader's anchor placed AND the drawn walls measured (S1)
    res = reg.get("residual_m")
    if res is None:
        return False
    if reg.get("method") in RGS.PLACED_METHODS:
        # a level its core, stairs or grid placed may differ in outline (a smaller basement, an attic): its outline
        # residual may be large, but not so large that the outline lies a block away (real16's L-1: its shaft fit on
        # another block's lift, 22.75 m)
        return float(res) <= PLACED_RESIDUAL_MAX_M
    return float(res) <= RGS.RESIDUAL_MAX_M


def _level_footprints(build: ProjectBuild, by_level: dict) -> None:
    """Round G2 (G2-0): ``build.level_footprints``: for every level whose master page is a generic page in the
    registered building frame (``report["frame_registered"]``), the filled outlines of its wall union's parts (building
    metres). Levels in their own frames are left out: their footprints cannot be laid on each other. G3 (the tie rule's
    review): so are levels whose registration does not hold (``report["frame_registration_holds"]``, real16's L1 5.63 m
    and L-1 22.75 m off): a footprint laid in the wrong place says nothing of which part the other levels stack on."""
    from shapely.geometry import Polygon
    for level_id, works in by_level.items():
        ex = sorted(works, key=lambda w: w.rank)[0].extraction
        rep = ex.report or {}
        if ex.source_kind is None or not ex.walls or not rep.get("frame_registered") \
                or not rep.get("frame_registration_holds", True):
            continue
        parts = R.union_parts(R.drop_inner_pieces(R.wall_union(ex.walls)))
        if parts:
            build.level_footprints[level_id] = [Polygon(p.exterior) for p in parts]


def _extract_generic(record: PageRecord, out_dir: Path, answers, no_ai: bool,
                     build: Optional[ProjectBuild] = None, lead: bool = True) -> LevelExtraction:
    """A page for the generic core: the page the classifier already read, else read now by its adapter.

    Milestone 10: a region record reads only its region (``dxf_generic.clip_page``), a CAD region at the drawing
    unit of the unit check, and lands in the registered frame of the sheets stage (``origin`` from the region's
    ``transform_to_building`` when it is a pure scale and shift at the core's scale). The reference region keeps the
    core's own origin (the min corner of its outer wall faces, docs/milestone10.md §1.6b row 1); how far that lies
    from the sheets outline corner (``build.frame_shift``) moves every other region with it.

    Fix round after P3 (16-17 Oct 2026): ``lead`` False (not its level's first page, ``_crop_leads``): the crops go to
    ``recognition/secondary/<page>/crops`` (``report["crop_dir"]`` and each candidate's ``details["crop_dir"]`` say
    where); the questions, keys and input hashes are the same."""
    from wenart.ingest import dxf_generic
    from wenart.ingest.generic import core
    from wenart.recognition import answers as A

    # Fix round after P3: a page that is not its level's first (``lead``, ``_crop_leads``) writes its crops to its own
    # folder, never over the first page's crops of the same key.
    rec_dir = out_dir / RECOGNITION_DIR
    crop_rel = None
    if not lead:
        rec_dir = out_dir / RECOGNITION_DIR / SECONDARY_CROPS_DIR / _page_tag(record)
        crop_rel = f"{RECOGNITION_DIR}/{SECONDARY_CROPS_DIR}/{_page_tag(record)}/{A.CROPS_DIR}"
    page = record.generic_page
    if page is None:
        if record.format == "pdf":
            from wenart.ingest import cad_pdf
            page = cad_pdf.read_page(record.source_path, record.page, record.file)
            if record.region_box is not None:
                page = dxf_generic.clip_page(page, record.region_box)
        else:
            page = dxf_generic.read_page(record.source_path, record.file, region_box=record.region_box,
                                         units_to_m_override=record.units_override)
    record.generic_page = None                   # the page model is large; the extraction keeps what is needed
    if getattr(record, "carried_texts", None):
        # 13 Dec 2026 (structure round S1): the room labels of the copies a typical floor plan stands for, where the plan
        # itself has none (``sheets.blocks.carry_labels``): inferred, method copy_plan, with the source plan
        from wenart.ingest.generic.model import TextRun

        for c in record.carried_texts:
            page.texts.append(TextRun(id=c["id"], text=c["text"], box=tuple(c["box"]), height=float(c["height"]),
                                      rotation_deg=float(c.get("rotation_deg") or 0.0), source="inferred",
                                      evidence=[dict(c.get("evidence") or {})]))
        if build is not None:
            build.warn(f"{record.file} {record.region_id}: {len(record.carried_texts)} room label(s) carried from "
                       f"{', '.join(sorted({c['from_region'] for c in record.carried_texts}))} (copy_plan, inferred)")
    # Round A (4 Dec 2026): the strokes on layers that say nothing ("0", none, pen numbers) get a role from their
    # geometry in a pseudo-layer '<layer>§<role>' the layer-role rules read (``stroke_roles``; named layers untouched;
    # a page mostly on named layers is returned as it is)
    from wenart.ingest.generic import stroke_roles as SR
    page, _sr_records = SR.assign(page, getattr(page, "units_to_m", None))
    if record.region_id is not None:
        # The section cut line (A-A, its arms and arrow heads) is drawing annotation, read by the sheets stage: it
        # is never a wall, an opening or site decor of the plan.
        from wenart.sheets import register as RG
        from wenart.sheets import titles as T
        page.strokes = [st for st in page.strokes if not (st.layer and RG.CUT_LAYER_RE.search(T.fold(st.layer)))]
    # 2 Nov 2026 (real10, user: "the red lines should have been dotted lines, those are for coordinates, you can
    # understand this from the numbers at the end"): the axis lines of the grid are never walls, rooms or site decor
    from wenart.ingest.generic import axes as AX
    axis_ids = AX.axis_line_ids(page.strokes, getattr(page, "texts", []) or []) \
        if getattr(page, "strokes", None) else set()
    if axis_ids:
        page.strokes = [st for st in page.strokes if st.id not in axis_ids]
        page.warnings.append(f"{len(axis_ids)} axis line(s) of the structural grid left out of the walls, the rooms "
                             f"and the outline (a grid layer, a centre / dash-dot linetype or a bubble at their end)")
    if build is not None:
        build.source_pages[record.key] = _page_summary(SR.public_page(page))   # round A: the drawing's own layers
        # real10 (1 Nov 2026): a plan with too few room labels to choose its wall layers takes the document's (the
        # layers its other plans chose by evidence, generic.walls.face_pair_walls).
        page.document_wall_layers = tuple(build.document_wall_layers.get(record.file, ()))
    origin, why = _region_origin(record)
    mirror = _region_mirror(record) if origin is not None else None
    if mirror:
        from wenart.ingest.generic import page_mirror as PMR

        if not PMR.mirror_page(page, mirror):                      # a raster page is not mirrored: the level keeps its own frame, and says so
            origin, why, mirror = None, "a mirrored registration of a page that cannot be mirrored (a raster page)", None
    is_reference = build is not None and record.region_id is not None and record.region_id == build.reference_region \
        and not getattr(record, "deferred_retry", False)
    if origin is not None and build is not None and not is_reference:
        origin = (origin[0] + build.frame_shift[0], origin[1] + build.frame_shift[1])
    ex = core.extract(page, record.level_id, record.file, answers=answers, no_ai=no_ai,
                      rec_dir=rec_dir, origin=None if is_reference else origin,
                      rules_building=build.building if build is not None else None)
    if origin is not None and not record.units_override and ex.transform_to_building:
        # A PDF region: its origin holds only at the registered scale; the core read the scale on its own.
        core_s, reg_s = float(ex.transform_to_building[0]), abs(float(record.region_transform[0]))
        if abs(core_s - reg_s) > PDF_SCALE_TOL * reg_s:
            why = f"the core's scale {core_s:.6g} m per unit differs from the registered scale {reg_s:.6g}"
            origin = None
            if not is_reference:
                ex = core.extract(page, record.level_id, record.file, answers=answers, no_ai=no_ai,
                                  rec_dir=rec_dir, origin=None,
                                  rules_building=build.building if build is not None else None)
    if is_reference and origin is not None and ex.walls and ex.report.get("origin_m"):
        core_origin = ex.report["origin_m"]
        build.frame_shift = (round(core_origin[0] - origin[0], 6) + 0.0, round(core_origin[1] - origin[1], 6) + 0.0)
        if max(abs(v) for v in build.frame_shift) > 0.005:
            build.warn(f"building frame: the outer wall faces of the reference {record.region_id} start "
                       f"({build.frame_shift[0]:+.3f}, {build.frame_shift[1]:+.3f}) m from the sheets outline corner; "
                       f"every region and the sheets coordinates move with them")
    if record.region_id is not None:
        if record.region_transform is not None and origin is None:
            ex.warnings.append(f"{record.file} {record.region_id}: the registered transform "
                               f"{record.region_transform} is not used ({why}); the level keeps its own frame "
                               f"(origin at its walls)")
        if record.units_override and ex.scale and ex.scale.get("method") == "dxf_insunits" and record.scale:
            ex.scale = dict(ex.scale, evidence=dict(record.scale["evidence"]))
    if build is not None:
        chosen = sorted({w.evidence.get("layer") for w in ex.walls if isinstance(w.evidence, dict)
                         and w.evidence.get("rule") == "face_pairs" and w.evidence.get("layer")
                         and "chosen by evidence" in str(w.evidence.get("note") or "")})
        if chosen and record.file not in build.document_wall_layers:
            build.document_wall_layers[record.file] = chosen
    if isinstance(ex.report, dict):
        # Round G2 (G2-0): the level lands in the registered building frame (the sheets stage's transform used: the
        # reference region's origin known, or another region's registered origin applied); else its own frame
        ex.report["frame_registered"] = bool(record.region_id is not None and origin is not None)
        if mirror:                           # round R5 (cause 2): the page was mirrored before the core read it (inferred; the storey is the mirror image of the one below)
            ex.report["mirrored"] = mirror
            ex.warnings.append(f"{record.file} {record.region_id}: drawn as the mirror image of the storey below; the page is mirrored in {mirror} before "
                               f"it is read, so the level stands as the storey below does (inferred, the reasoning reader's two stacking anchors)")
        # G3 (the tie rule's review: real16's L1 and L-1 registered 5.63 m and 22.75 m off and still stacked): whether the
        # registration holds (the reference, a level placed by its core, stairs or grid, or an outline fit within the
        # residual the sheets stage accepts); only such levels lay their footprints on each other (``_level_footprints``)
        from wenart.ingest import rule_guards as RG
        ex.report["frame_registration_holds"] = bool(ex.report["frame_registered"] and (
            not RG.active("g3_stack_registered") or registration_holds(getattr(record, "region_registration", None))))
        # G3 (the tie rule; real16's L0 page held the normal floors beside its ground floors): the centre of the level's
        # title text (page units), the key that keeps the level's own drawing at the top of tied wall parts
        tb = getattr(record, "region_title_box", None)
        if tb:
            ex.report["level_title_at"] = [(tb[0] + tb[2]) / 2.0, (tb[1] + tb[3]) / 2.0]
    if crop_rel is not None and isinstance(ex.report, dict):
        ex.report["crop_dir"] = crop_rel
        for item in ex.furniture:
            if item.details.get("candidate_key"):
                item.details["crop_dir"] = crop_rel
    return ex


PDF_SCALE_TOL = 1e-4        # relative: sheets.json rounds a registered transform to 6 digits


def _page_summary(page) -> dict:
    """``source_items.page_summary`` of a generic page; an error is recorded, never raised (the inventory never stops
    the reading)."""
    from wenart.ingest import source_items as SI

    try:
        return SI.page_summary(page)
    except Exception as exc:                     # noqa: BLE001 - recorded in source_items.json
        return {"error": f"{type(exc).__name__}: {exc}"}


def _write_source_items(build: ProjectBuild, records: list[PageRecord], works: dict, out_dir: Path) -> None:
    """``<out>/source_items.json``: the inventory of the source documents for the source ledger
    (``wenart.audit.ledger``). It reads what the reading kept and changes nothing; a failure is a warning."""
    from wenart.ingest import source_items as SI

    try:
        SI.write(build, records, works, out_dir)
    except Exception as exc:                     # noqa: BLE001 - the ledger reports the missing inventory
        build.warn(f"source inventory not written ({type(exc).__name__}: {exc}): the source ledger has no list of "
                   f"the documents' items")


def _region_origin(record: PageRecord) -> tuple[Optional[tuple[float, float]], Optional[str]]:
    """Page-metre origin of a registered region (``[s, 0, c, 0, s, f]`` -> origin ``(-c, -f)``) and, without one, why.
    ``s`` is the drawing unit of the unit check (CAD) or, for a PDF region, the registered scale itself (checked
    against the core's scale after the extraction, review finding 13)."""
    tf = record.region_transform
    if record.region_id is None or not tf:
        return None, None
    if abs(tf[1]) > 1e-12 or abs(tf[3]) > 1e-12:
        return None, "a rotated or skewed registration"
    if record.units_override:
        s, tol = float(record.units_override), 1e-9 * float(record.units_override)
    elif record.format == "pdf":
        s, tol = abs(float(tf[0])), PDF_SCALE_TOL * abs(float(tf[0]))
    else:
        return None, "no drawing unit for the region"
    if abs(abs(tf[0]) - s) > tol or abs(abs(tf[4]) - s) > tol:
        return None, f"its scale {tf[0]:.6g} x {tf[4]:.6g} is not the drawing unit {s:.6g}"
    if tf[0] < 0 and tf[4] < 0:
        return None, "a rotated registration (a turn of 180 degrees)"
    return (-float(tf[2]), -float(tf[5])), None


def _region_mirror(record: PageRecord) -> Optional[str]:
    """Round R5 (cause 2): ``"x"`` or ``"y"`` when the region's registered transform is a reflection about an axis of the drawing (a storey the
    reasoning reader's two anchors showed to be drawn as the mirror image of the one below: ``register.pin_level`` with ``flip_axis_deg``), else
    None. ``_region_origin`` returns the origin of such a region as of any other; the page is mirrored first (``generic.page_mirror``)."""
    if record.region_id is None:
        return None
    from wenart.ingest.generic import page_mirror as PMR

    return PMR.kind_of(record.region_transform)


def _evidence_only_pages(records: list[PageRecord]) -> set[tuple]:
    """(file, page) of the raster pages that are evidence only: a level's best page (``page_rank``: DWG/DXF > vector
    PDF > scan > photo) is its master; every other raster page of that level only adds evidence (§0, §4.4)."""
    by_level: dict[str, list[PageRecord]] = {}
    for r in records:
        if r.is_extractable() and r.level_id is not None and not r.level_problem:
            by_level.setdefault(r.level_id, []).append(r)
    out = set()
    for recs in by_level.values():
        recs = sorted(recs, key=page_rank)
        for r in recs[1:]:
            if r.kind in RASTER_KINDS:
                out.add(r.key)
    return out


def _extract_raster(record: PageRecord, out_dir: Path, answers, no_ai: bool, evidence_only: bool) -> LevelExtraction:
    """A raster page: the adapter's page (read while classifying, else now) -> the generic core. The rectified image
    goes to ``<out>/rectified/<file>_p<n>.png`` (§4.1). An evidence-only page asks no questions and waits for no
    answers."""
    import cv2

    from wenart.ingest import raster as RA
    from wenart.ingest.generic import core

    rp = record.raster_page or RA.read_page(record.source_path, record.page, record.file, record.kind)
    record.raster_page = None
    rect_path = out_dir / RECTIFIED_DIR / f"{B.slugify(record.file)}_p{record.page}.png"
    rect_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(rect_path), rp.image, [cv2.IMWRITE_PNG_COMPRESSION, 9])
    ex = core.extract(rp.page, record.level_id, record.file, answers=None if evidence_only else answers,
                      no_ai=no_ai or evidence_only, rec_dir=None if evidence_only else out_dir / RECOGNITION_DIR,
                      raster=rp, evidence_only=evidence_only)
    ex.report["raster_page"] = rp
    ex.report["rectified_image"] = rect_path.relative_to(out_dir).as_posix()
    ex.report["to_original"] = [[round(v, 9) for v in row] for row in rp.page.to_original]
    aspect = aspect_entry(getattr(rp.rect, "aspect", None))
    if aspect is not None:
        ex.report["aspect"] = aspect
        if aspect.get("assumed"):
            # An assumed value that changes the geometry (every length across the page scales with it): a warning
            # of the building, the page entry's ``aspect`` and report.md's assumed values (§4.1 "assumed, reported").
            ex.warnings.append(f"{record.file} p{record.page}: {aspect_text(aspect)}")
    return ex


ASPECT_KEYS = ("measured", "method", "side_ratio", "snapped", "name", "off_pct", "assumed", "solved_from", "factor",
               "checked_by_dimensions")


def aspect_entry(aspect: Optional[dict]) -> Optional[dict]:
    """A photo's sheet aspect (``rectify.rectify_photo``: measured from the page quad, snapped to a standard sheet
    ratio or solved from the dimension groups) as the page entry's ``aspect`` (JSON values, ratios width / height
    of the page quad). None for scans."""
    if not aspect:
        return None
    out = {}
    for key in ASPECT_KEYS:
        value = aspect.get(key)
        if isinstance(value, (float, np.floating)):
            value = round(float(value), 5)
        out[key] = value
    out["assumed"] = bool(out.get("assumed"))
    return out


def aspect_text(aspect: dict) -> str:
    """One report line for an assumed photo aspect."""
    check = aspect.get("checked_by_dimensions")
    how = (f"the dimension groups agree within {abs(float(check) - 1.0) * 100:.2f} %" if check is not None
           else "no dimension groups to check it")
    return (f"photo aspect assumed: the page quad measures {float(aspect['measured']):.4f} (width / height, "
            f"{aspect.get('method')}), snapped to the {aspect.get('name')} sheet ratio {float(aspect['snapped']):.4f} "
            f"({float(aspect.get('off_pct') or 0.0):.1f} % off; {how})")


def _mark_unverified(ex: LevelExtraction) -> None:
    for item in list(ex.walls) + list(ex.openings) + list(ex.separators) + list(ex.furniture):
        item.status = "unverified"


def _asked_before(answers) -> Optional[set]:
    """``{(key, input_sha256)}`` of the requests the answers in ``answers`` (a recognition folder) were given for,
    read before this run rewrites them; None without such a folder or file."""
    from wenart.recognition import answers as A

    if not isinstance(answers, (str, Path)):
        return None
    doc = A.read_requests(Path(answers))
    if not doc:
        return None
    return {(it.get("key"), it.get("input_sha256")) for it in doc.get("items") or []}


def _without_answers(items: list[dict], answers) -> list[str]:
    """Keys of ``items`` without a complete pair of answers (both ``MODEL_KEYS``) in ``answers`` (a recognition
    folder, or ``{key: {model: data}}``; None: no answers at all). The same rule as the core's ``pending``, but
    independent of ``--no-ai`` (which only stops the run from waiting for them)."""
    from wenart.recognition import answers as A

    if not items:
        return []
    loaded: dict = {}
    if isinstance(answers, (str, Path)):
        loaded = A.load(Path(answers), items)
    elif isinstance(answers, dict):
        loaded = answers
    return [it["key"] for it in items
            if not all((loaded.get(it["key"]) or {}).get(m) is not None for m in A.MODEL_KEYS)]


def unanswered_text(build: ProjectBuild) -> str:
    """'N without a complete pair of answers' for report.md and the CLI, saying what happens to them: with
    ``--no-ai`` the answers are not applied (nothing waits for them); a question that was not in the round the
    answers belong to is not waited for either."""
    n = len(build.unanswered)
    text = f"{n} without a complete pair of answers"
    if n and build.no_ai:
        text += " (--no-ai: not applied, they stay unknown/unverified)"
    elif n > len(build.pending):
        text += (f" ({n - len(build.pending)} not in the round the answers belong to: not applied, they stay "
                 f"unknown/unverified)")
    return text


def _mount_wall_cabinets(building: dict) -> None:
    """Milestone 10 (docs/milestone10.md §4.4; the schema requires ``mount_bottom_m`` on a ``wall_cabinet``): a drawn
    wall cabinet (symbol typing or the two AI passes) hangs at the rule's bottom height, which no plan gives. The
    value gets an evidence entry naming the rule and a warning, so it is listed as assumed, never silent (real02,
    pod L1d of 9 Oct 2026: two AI-typed wall cabinets failed the schema)."""
    from wenart.furniture.schemas import WALL_CABINET_Z      # lazy: the furniture package is not an ingest import

    lo = WALL_CABINET_Z[0]
    for f in building["furniture"]:
        if f.get("type") != "wall_cabinet" or "mount_bottom_m" in f:
            continue
        f["mount_bottom_m"] = lo
        source = next((e["file"] for e in f.get("evidence") or [] if e.get("file")),
                      building["project"]["source_folder"])
        f.setdefault("evidence", []).append(B.evidence(
            source, "derived", 0.5, rule="wall_cabinet_mount",
            text=f"bottom {lo:.2f} m above the floor (rule, docs/milestone10.md §4.4); the documents give no height"))
        building["warnings"].append(f"{f['id']}: wall cabinet hung at {lo:.2f} m above the floor (assumed: the "
                                    f"rule of docs/milestone10.md §4.4, the documents give no height)")


LATE_REVIEW_NOTE = ("its question {key} was not among the first reading's questions (withdrawn there, or new in this "
                    "reading) and is untyped now: the run's late recognition pass asks it")


def _late_review(build: ProjectBuild, late: list[str]) -> int:
    """Fix round after P4b (module docstring): the drawn pieces of the late questions ``late`` that are still
    untyped get ``LATE_REVIEW_NOTE`` in their ``needs_review`` entry and a warning. Returns how many."""
    by_key: dict[str, str] = {}
    for w in build.furniture_works:
        for f in getattr(w.extraction, "furniture", None) or []:
            key = (getattr(f, "details", None) or {}).get("candidate_key")
            if key in late and getattr(f, "element_id", None):
                by_key.setdefault(str(key), f.element_id)
    pieces = {f["id"]: f for f in build.building.get("furniture") or []}
    review = {n.get("id"): n for n in build.building.get("needs_review") or [] if isinstance(n, dict)}
    n = 0
    for key in late:
        pid = by_key.get(key)
        if pid is None or (pieces.get(pid) or {}).get("type") != "unknown":
            continue
        note = LATE_REVIEW_NOTE.format(key=key)
        entry = review.get(pid)
        if entry is not None and note not in str(entry.get("reason") or ""):
            entry["reason"] = f"{entry.get('reason') or 'untyped drawn piece'}; {note}"
        build.warn(f"{pid}: {note}")
        n += 1
    return n


def _write_questions(build: ProjectBuild, out_dir: Path, asked: Optional[set] = None, answers=None) -> None:
    """``<out>/recognition/requests.json`` with the questions of the pages whose furniture is in the building
    (§1.4); an earlier file is rewritten (empty when nothing is asked) so it never lists stale questions.

    ``asked``: the (key, input hash) pairs of the requests the given answers belong to (``_asked_before``). §1.4 has
    one round of questions: a question this run asks that was not in that round (a raster page whose accepted
    labels changed what it asks) cannot have answers, so it is not pending (the run never exits 4 for it); it is
    written to the requests, its piece stays ``unknown``/``unverified`` and a warning lists it.

    ``build.unanswered`` (and each extraction's ``report["unanswered"]``) lists every question without a complete
    pair of ``answers``, also with ``--no-ai`` (where ``pending`` is empty because nothing waits for them)."""
    from wenart.recognition import answers as A

    items, pending, unanswered = [], [], []
    # Milestone 13 (K3): a question whose piece code typed before the AI is withdrawn (not written, not pending).
    withdrawn = set(getattr(build, "code_typed", None) or {})
    seen: set = set()
    for ex in [w.extraction for w in build.furniture_works] + build.question_only:
        mine = [q for q in ex.report.get("questions") or [] if q.get("key") not in withdrawn]
        # real10 (1 Nov 2026): the levels a typical floor plan stands for read that plan's extraction again: their
        # questions are the same (same keys), asked once; the answer applies to every such level.
        items.extend(q for q in mine if q.get("key") not in seen)
        seen.update(q.get("key") for q in mine)
        pending.extend(k for k in ex.report.get("pending") or [] if k not in withdrawn and k not in pending)
        ex.report["unanswered"] = _without_answers(mine, answers)
        unanswered.extend(ex.report["unanswered"])
    build.unanswered = unanswered
    if asked is not None and pending:
        hashes = {it["key"]: it.get("input_sha256") for it in items}
        late = [k for k in pending if (k, hashes.get(k)) not in asked]
        if late:
            pending = [k for k in pending if k not in late]
            build.warn(f"{len(late)} recognition questions were not in the round the answers belong to "
                       f"({', '.join(late)}): not answered, they stay unknown / unverified (one round of questions, "
                       f"§1.4)")
            _late_review(build, late)
    build.questions, build.pending = items, pending
    rec_dir = out_dir / RECOGNITION_DIR
    if items or (rec_dir / A.REQUESTS_NAME).is_file():
        A.write_requests(rec_dir, build.building["project"]["id"], items)


# --------------------------------------------------------------------------
# Milestone 10: sheets.json, levels left out, the whole-building blocks (docs/milestone10.md §1.6a, §3.1)
# --------------------------------------------------------------------------

SHEETS_FAILED = "sheet analysis failed ({error}); every page is read as one drawing (M2-M9)"


def _sheets_for(project_dir: Path, out_dir: Path, build: ProjectBuild) -> Optional[dict]:
    """``<out>/sheets.json`` when it was made from the project's current documents and brief, else the sheets stage
    run in-process (standalone runs and old tests). A failing analysis never stops the pipeline: it is warned and
    every page is read as one drawing, as before Milestone 10."""
    import wenart.sheets as SH

    try:
        agent = getattr(build, "agent_pins", None)
        doc = SH.load(out_dir)
        if doc is not None and doc.get("inputs") == SH.inputs_of(project_dir, out_dir, agent):
            from wenart.ingest.generic import layer_names as LN
            for d in doc.get("documents") or []:            # 22 Nov 2026 (S5): the roles the geometry gave
                if isinstance(d.get("layer_roles_geometry"), dict):
                    LN.set_geometry_roles(d.get("file") or "?", d["layer_roles_geometry"])
            return doc
        if doc is not None:
            build.warn(f"{SH.SHEETS_JSON} was made from other documents or another brief: the sheets stage ran again")
        return SH.run(project_dir, out_dir, no_ai=True, agent_pins=agent).doc
    except Exception as exc:  # noqa: BLE001 - the M2-M9 page path stays available
        build.warn(SHEETS_FAILED.format(error=f"{type(exc).__name__}: {exc}"))
        return None


def _brief_value(project_dir: Path, key: str, default):
    """A brief value through ``wenart.brief.load_brief`` (Milestone 10 keys: §1.6b row 7)."""
    from wenart import brief as BR
    return BR.value(BR.load_brief(project_dir), key, default)


def _build_marked(build: ProjectBuild, record: PageRecord, extraction: LevelExtraction) -> bool:
    """4 Nov 2026 (Milestone 14 R2, user: "never leave a level out; carry confidence instead"): under the policy
    ``failed_levels: build_marked`` (the default) a region whose reading has review reasons is built anyway when
    something can be placed: it has a scale, a frame (``transform_to_building``) and at least one building wall.

    What: the review reasons move to ``extraction.reading_review`` (the level is written with ``reading_confidence:
    low`` and these reasons, ``_level_dict``), each becomes a warning naming the region (never silent), and the level
    id is remembered in ``build.marked_levels`` (``_assemble_level`` marks what it finds later the same way). Returns
    False, changing nothing, under ``leave_out`` / ``stop``, and for a region with no scale, no frame or no wall
    (nothing can be placed: it is left out as before).

    Why: 11 of 21 real projects lost whole levels over an outer ring that did not close or one label outside the
    closed faces; the 95 % of the level that was right was never seen. The user's request: "I want structure
    recognition to be cumulatively better with the feedbacks I am giving"; the places to check now stand on the
    comparison sheets (reading check RC7) instead of a missing floor."""
    if build.failed_levels != FAILED_LEVELS_DEFAULT:
        return False
    if extraction.scale is None or extraction.transform_to_building is None or not extraction.walls:
        return False
    if not extraction.review:
        return True                                     # nothing to mark: built as any other region
    # 5 Nov 2026 (review): the reason names the file already; the warning adds the region and the level once
    tag = f"{record.region_id} ({record.level_id})" if record.region_id else f"p{record.page} ({record.level_id})"
    for reason in extraction.review:
        extraction.reading_review.append(reason)
        text = reason if reason.startswith(record.file) else f"{record.file}: {reason}"
        build.warn(f"{tag}: {text} ({BUILT_MARKED_NOTE}: failed_levels {FAILED_LEVELS_DEFAULT})")
    extraction.review = []
    build.marked_levels.add(record.level_id)
    return True


def _leave_out(build: ProjectBuild, records: list[PageRecord], by_level: dict, failed: dict) -> None:
    """``failed_levels`` (brief; user decision 3): ``leave_out`` leaves a level whose region could not be read out of
    the building and lists it in ``levels_left_out`` with the levels above it (a missing level never leaves the
    building above it floating; a basement that fails leaves only the basements below it, the levels from the
    ground floor up stand on the terrain); an alternative level that fails drops only its variant. The status stays
    ``ok`` while at least one level remains (docs/milestone10.md §1.6b row 7); ``stop``, or no level left, ends the
    project ``needs_review`` with every region's reason. 4 Nov 2026: ``build_marked`` (the default, ``_build_marked``)
    comes here only with the regions nothing can be placed in (no scale, no frame, no wall) and leaves those out the
    same way."""
    if not failed:
        return
    policy = build.failed_levels
    if policy == "stop":
        for reasons in failed.values():
            for r in reasons:
                build.review(r)
        return
    info = {r.level_id: r for r in records if r.region_id is not None and r.level_id is not None}
    out: dict[str, str] = {}
    for level_id, reasons in failed.items():
        out[level_id] = "; ".join(reasons)
    base_failed = [info[lid] for lid in failed if lid in info and not info[lid].base_level_id]
    for rec in base_failed:
        order = rec.level_order or 0
        for lid, works in list(by_level.items()):
            other = works[0].record
            if lid in out:
                continue
            above = (other.level_order or 0) > order if order >= 0 else (other.level_order or 0) < order
            if above and policy == FAILED_LEVELS_DEFAULT:
                # 5 Nov 2026 (review): under build_marked only the unreadable level is left out; the levels above it
                # are built and marked low ("the level below could not be read", ``_assemble_level``)
                build.below_unread.setdefault(lid, rec.level_id)
            elif above:
                out[lid] = f"{'above' if order >= 0 else 'below'} the left-out level {rec.level_id}"
    left = build.building.setdefault("levels_left_out", [])
    for lid, reason in sorted(out.items(), key=lambda kv: (info[kv[0]].level_order if kv[0] in info else 0, kv[0])):
        rec = info.get(lid)
        left.append({"label": rec.level_label if rec else lid, "order": rec.level_order if rec else None,
                     "region_id": rec.region_id if rec else None, "variant": rec.variant if rec else None,
                     "reason": reason})
        build.warn(f"level {lid} left out (failed_levels: {policy}): {reason}")
        by_level.pop(lid, None)
    if not by_level:
        for reasons in failed.values():
            for r in reasons:
                build.review(r)
    elif not any(not works[0].record.base_level_id for works in by_level.values()):
        build.warn(f"no base level could be read; only alternative levels remain ({', '.join(sorted(by_level))})")


# 4 Nov 2026 (real17 L0: 'DÜKKAN GİRİŞİ', the shop entrance): up to two words may name whose entrance it is; (real11
# L-1: 'SIĞINAK KAÇIŞI', the shelter's escape hatch outside the walls) an exit or escape word is a way out, no room
ENTRANCE_WORD_RE = re.compile(r"^(?:[A-Z0-9.]+\s+){0,2}(?:GIRIS|GIRISI|ENTRANCE|ENTRY|EINGANG|ENTREE|INGRESSO|ENTRADA|"
                              r"INGANG|CIKIS|CIKISI|KACIS|KACISI|EXIT|ESCAPE|AUSGANG|SORTIE|USCITA|SALIDA)$")
# 4 Nov 2026 (real17 L0: 'TABİ ZEMİNE GÖMÜLÜ SU DEPOSU', a water tank buried in the ground beside the building): a
# label of something buried or underground outside the walls is a site item, not a room of the level
BURIED_WORD_RE = re.compile(r"\b(?:GOMULU|BURIED|UNDERGROUND|YERALTI|TOPRAK\s+ALTI|UNTERIRDISCH|ENTERRE)\b")


def _labels_outside_building(ex: LevelExtraction) -> list[str]:
    """Indoor room names of a region page that lie outside the outline of the walls read as the building (review
    finding 10). A region page holds one plan, so such a name means its outer walls do not close and an inner block
    of walls was taken for the building: the region cannot be read (its level is left out, §3.1 item 10)."""
    from shapely.geometry import Point
    from shapely.ops import unary_union

    from wenart.ingest.generic import topology as TP

    if not ex.walls or ex.transform_to_building is None:
        return []
    union = TP.bridged_union(ex.walls, [o for o in ex.openings if not o.virtual], ex.separators)
    parts = [p for p in getattr(union, "geoms", [union]) if not p.is_empty]
    outline = unary_union([Polygon(p.exterior) for p in parts]) if parts else Polygon()
    out = []
    for t in ex.labels:
        block = getattr(t, "block", None)
        if block is None or getattr(block, "exterior", False):
            continue
        if getattr(block, "room_type", None) == "balcony" or TP._outdoor_label(block):
            continue           # an open balcony, terrace or canopy outside the outer walls (real06's VERANDA, real11's
            #                    GİRİŞ SAÇAK): ``topology`` records it as an outdoor space
        # 2 Nov 2026 (real10's 2nd basement, user: "2n basement is fully underground and fully walled around ... you can
        # enter ... first from the stairs and than from the door"): an entrance word outside the walls (GİRİŞ with its
        # arrow) marks the way in, not a room; it never leaves a level out
        folded = " ".join(B.fold_ascii(t.text or "").upper().split())
        if ENTRANCE_WORD_RE.search(folded) or BURIED_WORD_RE.search(folded):
            continue
        # 4 Nov 2026 (real17's 'HİDROFOR', a pump room in the garden): a technical room outside the walls (pump, tank,
        # boiler house) is a site installation; it never leaves a level out
        if B.room_type_for(t.text or "") == "technical":
            continue
        points = (_to_building(ex, t.start), _to_building(ex, G.box_center(t.box)))
        if not any(outline.contains(Point(p)) for p in points):
            out.append((t.text, [round(v, 4) for v in points[1]], LRM.label_fields(block)))     # 5 Nov 2026 (review): with its place (S10: and its area text)
    return out


def _tag_evidence(evidence, region_id: str) -> None:
    """``region_id`` into every evidence dict that has none (a dict, or a list of dicts)."""
    for ev in [evidence] if isinstance(evidence, dict) else evidence or []:
        if isinstance(ev, dict):
            ev.setdefault("region_id", region_id)


def _tag_extraction(ex: LevelExtraction, region_id: str) -> None:
    """Everything a region page read names that region (``region_id``, §1.6b row 19), tagged while each work is still
    separate: a copy or a furniture plan of a level on the same sheet keeps its own region id (review finding 14)."""
    for item in [*ex.walls, *ex.openings, *ex.separators, *ex.furniture, *ex.labels]:
        _tag_evidence(item.evidence, region_id)
    for piece in ex.furniture:
        _tag_evidence(piece.extra_evidence, region_id)
    site = ex.site or {}
    for key in ("boundary_walls", "areas", "decor", "openings"):
        for x in site.get(key) or []:
            _tag_evidence(x.get("evidence"), region_id)


def _tag_regions(build: ProjectBuild) -> None:
    """Evidence still without a region (written after the works were merged) names the region of its level, file and
    page when exactly one region was read there; with two or more (a copy, a furniture plan on the same sheet) it is
    left without one and listed (§1.6b row 19)."""
    regions_of: dict[tuple, set] = {}
    for work in build.generic:
        rec = work.record
        if rec.region_id is not None:
            regions_of.setdefault((rec.level_id, rec.file, rec.page or 1), set()).add(rec.region_id)
    if not regions_of:
        return
    b = build.building
    items = [x for key in ("walls", "openings", "rooms", "furniture", "levels") for x in b.get(key) or []]
    site = b.get("site") or {}
    items += [x for key in ("boundary_walls", "areas", "decor", "openings") for x in site.get(key) or []]
    untagged: dict[tuple, int] = {}
    for x in items:
        level_id = x.get("level_id") or x.get("id")
        for ev in x.get("evidence") or []:
            key = (level_id, ev.get("file"), ev.get("page") or 1)
            rids = regions_of.get(key)
            if not rids or "region_id" in ev:
                continue
            if len(rids) == 1:
                ev["region_id"] = next(iter(rids))
            else:
                untagged[key] = untagged.get(key, 0) + 1
    for (level_id, file, page), n in untagged.items():
        build.warn(f"{level_id} {file} p{page}: {n} evidence item(s) could not be tied to one of the regions "
                   f"{', '.join(sorted(regions_of[(level_id, file, page)]))}; left without a region_id")


def _face_lines_by_level(build: ProjectBuild, attr: str = "face_lines_m") -> dict:
    """19 Nov 2026 (review A4, POD-A4-02 / A4FC-1): each level's drawn wall faces (``core._face_lines`` kept on its master
    page's extraction) in the building frame: ``{level_id: [(a, b)]}``; ``attr`` ``detail_lines_m``: its drawn detail
    lines (``core._detail_lines``) instead."""
    out: dict = {}
    for w in build.furniture_works:
        ex = w.extraction
        lines = getattr(ex, attr, None)
        s = float((ex.report or {}).get("units_to_m") or 0.0) if isinstance(ex.report, dict) else 0.0
        if not lines or not ex.transform_to_building or s <= 0:
            continue
        T = ex.transform_to_building
        out.setdefault(ex.level_id, []).extend(
            (tuple(G.apply_affine(T, (a[0] / s, a[1] / s))), tuple(G.apply_affine(T, (b[0] / s, b[1] / s))))
            for a, b, _layer in lines)
    return out


def _drawn_by_level(by_level: dict) -> dict:
    """``{level id: Drawn}``: each level's drawn strokes in building metres (its best-ranked page with a transform and
    the generic core's strokes; ``wenart.ingest.drawn_strokes``), for the rules that ask what the drawing draws."""
    from wenart.ingest.drawn_strokes import Drawn
    out = {}
    for lid, works in (by_level or {}).items():
        if not works:
            continue
        ex = sorted(works, key=lambda w: w.rank)[0].extraction
        if getattr(ex, "transform_to_building", None) is None:
            continue
        drawn = Drawn.of(ex)
        if drawn is not None:
            out[lid] = drawn
    return out


def _open_passages(build: ProjectBuild) -> None:
    """4 Nov 2026 (UL327: a dressing room's doorless gap); 22 Nov 2026 (UL363, the general form: a doorless gap with
    nothing drawn in it in an inner partition): open passages up to the ceiling (``twins.open_passages``), for every
    building, whatever its sheets (a single drawing never reached the multi-region steps); every one is a warning."""
    from wenart.ingest import twins as TW

    b = build.building
    for line in TW.open_passages(b["rooms"], b["openings"], b["levels"], b["walls"]):
        build.warn(f"open passage: {line}")


def _lift_rules(build: ProjectBuild) -> None:
    """The lift shafts' rules (13 Nov 2026, building-sense review S1-03b: real03's single drawing never reached the
    multi-region steps, so its twin lifts and their landing doors were never read): the drawn lift cars, the landing
    doors (UL306) and the shaft's other gaps, for every building, whatever its sheets."""
    from wenart.ingest import twins as TW

    b = build.building
    # 13 Nov 2026 (S1-03b): the pages' symbols are the reading's until ``reading.read_furniture`` moves them into the
    # building, after this step: the drawn lift cars are looked for among them too
    page_syms, texts = [], []
    for w in build.furniture_works:
        ex = w.extraction
        for sym in (ex.report or {}).get("symbols") or []:
            if sym.get("center") is None or sym.get("size") is None:
                continue
            ev0 = (sym.get("evidence") or [{}])[0] or {}
            ent = str(ev0.get("entity") or "")
            page_syms.append({"id": ent.split(",")[0] or f"symbol at {sym['center']}", "kind": sym.get("kind"),
                              "level_id": ex.level_id, "evidence": [ev0] if isinstance(ev0, dict) else [],
                              "footprint": {"center": list(sym["center"]), "size": list(sym["size"]),
                                            "rotation_deg": sym.get("rotation_deg") or 0.0}})
        # 19 Nov 2026 (review A3, POD-A3-01): the pages' texts in the building frame, for the door size tags a lift car's
        # face may hold (real09's 'K:50/210' and 'K:100/210' in its street-entrance vestibule)
        if ex.transform_to_building:
            for t in ex.texts or []:
                if t.box and len(t.box) == 4:
                    p = G.apply_affine(ex.transform_to_building, ((t.box[0] + t.box[2]) / 2.0, (t.box[1] + t.box[3]) / 2.0))
                    texts.append({"text": t.text, "point": [p[0], p[1]], "level_id": ex.level_id})
    for line in TW.lift_cars(b["rooms"], (b.get("symbols") or []) + page_syms, b["furniture"], b["openings"],
                             b["walls"], texts, b.get("levels") or []):
        build.warn(f"lift car: {line}")                                     # 13 Nov 2026 (S1-03b)
    # (the shaft's other openings are closed by ``lift_doors``: a shaft is entered by its landing door only)
    # 19 Nov 2026 (review A3, M4): every gap a landing door takes or closes is listed in ``openings_merged``; a gap
    # into a shaft that opens onto nothing is kept and listed in ``needs_review``
    for line in TW.lift_doors(b["rooms"], b["openings"], b["walls"], b["furniture"],     # 4 Nov 2026 (UL306)
                              b.setdefault("openings_merged", []), b.setdefault("needs_review", []),
                              _face_lines_by_level(build), _face_lines_by_level(build, "detail_lines_m"), texts):
        build.warn(f"lift door: {line}")


def _building_m10(build: ProjectBuild, project_dir: Path) -> None:
    """The M10 blocks of a multi-region project: rooms (child subtype, mirror twins, same_as), variants, slabs, roof,
    facade and the site additions."""
    from wenart import brief as BR
    from wenart.ingest import twins as TW
    from wenart.sheets import classify as SC
    from wenart.sheets import exterior as SE
    from wenart.sheets import to_building as TB

    b = build.building
    sheets = build.sheets
    _tag_regions(build)
    for room in b["rooms"]:
        room["room_subtype"] = SC.room_subtype(room.get("label_raw") or room["label"])
        room["twin_of"] = None
        room["twin_transform"] = None
        room["twin_residual_m"] = None
        room["same_as"] = None
    # real10 (1 Nov 2026): one of two mirrored halves labelled only: the other's faces take the mirrored labels.
    for line in TW.mirror_labels(b["rooms"], b["walls"]):
        build.warn(f"mirror label: {line}")
    # 13 Dec 2026 (round S4, real19: the east flat of L1 has no texts, L3 names the same rooms): a room still no text names
    # takes the name of the same room on another storey of its block; what stays unnamed is listed
    from wenart.ingest import storey_labels as SL
    notes, rec = SL.storey_twin_labels(b["rooms"], b.get("levels"))
    for line in notes:
        build.warn(f"storey label: {line}")
    if rec["named"] or rec["disagree"] or rec["split"] or rec["unnamed"]:
        b.setdefault("level_inference", {})["storey_labels"] = rec
    for item in rec["split"]:                  # a majority names the room, the dissenting drawings are never silent
        b.setdefault("needs_review", []).append({
            "id": f"storey_label_split:{item['room']}", "kind": "storey_label_split", "severity": "minor", "crop": None,
            "room_id": item["room"], "level_id": item["level_id"],
            "reason": f"named '{item['label']}' by a majority of the drawings of its stack; the others say " + ", ".join(
                f"{v['level_id']} {v['room_id']} '{v['label']}'" for v in item["dissent"]) + ": a storey may be re-purposed"})
    for item in rec["disagree"]:
        b.setdefault("needs_review", []).append({
            "id": f"storey_label:{item['room']}", "kind": "storey_label_disagree", "crop": None, "room_id": item["room"],
            "level_id": item["level_id"],
            "reason": "the storeys of its stack name this room differently: " + ", ".join(
                f"{v['level_id']} {v['room_id']} '{v['label']}'" for v in item["votes"]) + "; left unnamed"})
    for item in rec["unnamed"]:
        build.warn(f"unnamed room: {item['level_id']}: {item['room']} ({item['area_m2']:g} m2) has no text and no twin on "
                   f"another storey to name it; it stays unknown (listed)")
    # 3 Nov 2026 (real09): the room holding the stair that stacks through the levels is the stair core
    for line in TW.stair_cores(b["rooms"], b["furniture"]):
        build.warn(f"stair core: {line}")
    # 3 Nov 2026 (real10): a stair core room that holds the open landing in front of its stair is two rooms
    for line in TW.split_core_landings(b["rooms"], b["openings"], b["furniture"], b["walls"]):
        build.warn(f"core landing: {line}")
    # 3 Nov 2026 (real10, user: "green marking is outside shared hall"): the room the stair core opens into
    for line in TW.shared_halls(b["rooms"], b["openings"]):
        build.warn(f"shared hall: {line}")
    # 12 Nov 2026 (review, real20): a pending small room whose label stands on an untyped drawn outline of its size
    faces = _face_lines_by_level(build)      # 19 Nov 2026 (review A4): the drawn wall faces, for the lift shafts
    for line in TW.carve_sub_spaces(b["rooms"], b["furniture"], b["walls"], faces):
        build.warn(f"sub-space: {line}")
    # 19 Nov 2026 (review A3, OA3-02; A4): a lift's pending label: its shaft from the drawn faces round it, else stacked
    for line in TW.carve_stacked_lifts(b["rooms"], b["walls"], faces, b["furniture"]):
        build.warn(f"sub-space: {line}")
    for room in b["rooms"]:
        for sp in room.get("sub_spaces") or []:
            # 12 Nov 2026 (review, A-L2): a small room's label that gave up the larger face and found no part of its
            # own is never silent (RC14 label_names_larger_face names it too)
            build.warn(f"sub-space not read: {room['level_id']}: '{sp['label']}' ({sp['type']}, at most "
                       f"{sp['max_m2']:g} m2) stands in {room['id']} '{room.get('label')}' ({room.get('area_computed')} "
                       f"m2): its walls are not read, the {sp['type']} is not built")
    _lift_rules(build)
    for line in TW.fire_stairs(b["rooms"], b["openings"], b["furniture"]):   # 4 Nov 2026 (UL307, UL312)
        build.warn(f"fire stair: {line}")
    for line in TW.flat_entrance_doors(b["rooms"], b["openings"]):          # 4 Nov 2026 (UL316)
        build.warn(f"flat entrance: {line}")
    for line in TW.garage_doors(b["rooms"], b["openings"], b["walls"]):     # 4 Nov 2026 (UL320)
        build.warn(f"garage door: {line}")
    for line in TW.chamfer_frames(b["rooms"], b["openings"], b["walls"]):   # 4 Nov 2026 (UL328)
        build.warn(f"chamfer frame: {line}")
    _open_passages(build)                    # 4 Nov 2026 (UL327); 22 Nov 2026 (UL363, the general form)
    for second, info in TW.twin_transforms(b["rooms"], b["openings"], b["furniture"]).items():
        room = next(r for r in b["rooms"] if r["id"] == second)
        room["twin_of"], room["twin_transform"], room["twin_residual_m"] = (info["twin_of"], info["transform"],
                                                                            info["residual_m"])
    # Milestone 11 (U16): a twin's untyped (or frontless) drawn piece takes the agreed twin's type and front.
    for line in TW.apply_twin_copies(b["furniture"], TW.twin_copies(b["rooms"], b["furniture"])):
        build.warn(f"twin copy: {line}")
    for lv in b["levels"]:
        # real10 (1 Nov 2026): a level the typical floor plan stands for: its rooms equal that plan's first level's
        # (same_as: furnished, decorated and rendered once, copied to every such level).
        partner = lv.get("base_level_id") or lv.get("typical_of")
        if not partner:
            continue
        alt = [r for r in b["rooms"] if r["level_id"] == lv["id"]]
        base = [r for r in b["rooms"] if r["level_id"] == partner]
        for a_id, b_id in TW.same_as(alt, base, b["openings"], b["furniture"]).items():
            next(r for r in b["rooms"] if r["id"] == a_id)["same_as"] = b_id
    b["variants"] = TB.variants_block(sheets, b["levels"], b["rooms"], b["walls"], b["openings"])
    # 27 Oct 2026 (real06's first floor: the stair arrived on a strip its opening cut off from the hall): a U stair the
    # plan of the next level up draws again takes that plan's half landing and arriving flight before its floor
    # opening is cut (wenart/blender/stair_access.py); every change is a warning and is labelled on the stair
    from wenart.blender import stair_access as SA
    for rec in SA.read_across_levels(b):
        build.warn(f"stair {rec['stair']}: {rec['reason']}")
    # 24 Nov 2026 (render audit; review of f706c8a1): rooms labelled with an unknown abbreviation before ODASI are
    # bedrooms only in a flat's context (``building.abbreviated_room_types``), each listed
    for line in B.abbreviated_room_types(b):
        build.warn(line)
    slab_default = float(BR.value(BR.load_brief(project_dir), "slab_thickness", 0.20))
    from wenart.levels import model as LMO        # 20 Nov 2026 (R03-02): the walls' outline when no union closes
    b["slabs"] = TB.slabs_block(sheets, b["levels"], build.unions, b["furniture"], slab_default, build.warn,
                                b["variants"], b["rooms"], build.voids, outline_of=lambda lid: LMO.level_outline(b, lid))
    terrace = TB.roof_terrace(b, sheets, build.warn, build.frame_shift)   # real10: parapets, stair house (R23 ring)
    b["roof"] = TB.roof_block(sheets, b["levels"], b["rooms"], b["walls"], build.frame_shift, b.get("site"),
                              terrace=terrace)
    from wenart.schema import contracts as K_
    K_.enforce(K_.check_roof_decision(b["roof"], live=True), "roof record")     # round S8 (review S7): the roof's record at the write
    hint = (sheets.get("exterior") or {}).get("roof_hint")     # round S8 (review 1): the roof words of every region
    if hint:
        b["roof_hint"] = hint
    why = TB.roof_frame_guard(b["roof"], b["levels"], sheets)        # 20 Nov 2026 (pre-pod check, R09-10)
    if why:
        build.conflict("roof_frame", [b["roof"].get("over_level_id") or "roof"], why, "roof moved over its storey")
        build.warn(f"roof: {why}")
    b["facade"] = TB.facade_block(sheets, b["walls"], build.warn, b["levels"], b["openings"], build.unions)
    site = b.get("site") or {"boundary_walls": [], "areas": [], "decor": [], "openings": []}
    ground = next((lv["id"] for lv in b["levels"] if lv.get("order") == 0 and not lv.get("base_level_id")), None)
    if ground is not None:
        # The site is drawn around the ground floor: what another level's plan region reads outside its walls (a
        # basement's or an attic's) is not site (listed). 26 Oct 2026 (real06's upper "BALKON 11,80m²" was dropped
        # here): a labelled outdoor space of any level stays (wenart.levels.outdoor builds it at its level); an
        # upper plan's symbols that repeat the ground plan's at the same place are recorded as such.
        from wenart.levels import outdoor as OD
        ground_decor = [x for x in site.get("decor") or [] if x.get("level_id") in (None, ground)]
        for key in ("boundary_walls", "areas", "decor", "openings"):
            other = [x for x in site.get(key) or [] if x.get("level_id") not in (None, ground)]
            if key == "areas":
                kept = [x for x in other if OD.space_kind(x.get("label_raw") or x.get("label")) is not None]
                for x in kept:
                    build.warn(f"site: the labelled outdoor space '{x.get('label')}' ({x.get('id')}) read outside the "
                               f"walls of {x['level_id']} is kept: it is built at that level (wenart.levels.outdoor)")
                other = [x for x in other if x not in kept]
            if other:
                gone = {id(x) for x in other}
                site[key] = [x for x in site[key] if id(x) not in gone]
                note = ""
                if key == "decor":
                    same = OD.same_symbols(other, ground_decor)
                    rows = []
                    for x in other:
                        word = OD.decor_word(x)
                        sid = same.get(str(x.get("id")))
                        rows.append({"id": x.get("id"), "level_id": x.get("level_id"), "center": x.get("center"),
                                     "size": x.get("size"), "same_as": sid,
                                     "inferred_as": word[0] if word else "unidentified", "evidence": x.get("evidence"),
                                     "reason": (f"the same drawn symbol as {sid} of {ground} (the upper plan repeats "
                                                f"the ground plan's symbols at the same place)" if sid else
                                                "drawn outside the walls of an upper plan"
                                                + (f" on {word[1]!r} ({word[0]})" if word else "")
                                                + ": no symbol of the ground's site, not built")})
                    site["decor_other_levels"] = rows
                    note = (f"; {len(same)} of them repeat the ground plan's symbols at the same place "
                            f"(site.decor_other_levels)")
                build.warn(f"site: {len(other)} {key.replace('_', ' ')} read outside the walls of "
                           f"{', '.join(sorted({x['level_id'] for x in other}))} not used (the site is the ground "
                           f"floor's, {ground}){note}")
    b["site"] = TB.site_block(site, sheets, SE.area_kind, ground, build.frame_shift)
    b["project"]["datum"] = (sheets.get("heights") or {}).get("datum")
    for c in sheets.get("conflicts") or []:
        # The sheet analysis's conflicts name drawing regions (sheets.json ids), not building elements.
        build.conflict(c["kind"], list(c.get("regions") or []), f"sheets.json {c['id']}: {c['description']}",
                       c["resolution"])


def _pending_piece_ids(build: ProjectBuild) -> set[str]:
    """Ids of the drawn pieces whose AI question is still waiting for its answers (the run with the answers decides
    them; nothing is inferred before). Fix round after P3 (16-17 Oct 2026): a secondary page's questions are never
    asked (``reading.NOT_ASKED_KEY``), so none of its pieces waits (real04: r16's pending keys held the master's
    f_L0_021 / f_L0_024 and r16's own pieces out of the inference in the run with the answers)."""
    from wenart.ingest.generic import reading as RD

    out = set()
    for work in build.generic:
        if RD._not_asked(work):
            continue
        pending = set((work.extraction.report or {}).get("pending") or [])
        for f in work.extraction.furniture:
            if f.details.get("candidate_key") in pending and getattr(f, "element_id", None):
                out.add(f.element_id)
    return out


def _gaps_behind_furniture(build: ProjectBuild) -> None:
    """27 Oct 2026 (``architect_actions.gaps_behind_furniture``): a gap in an outer wall with drawn furniture across
    its approach is read as a window before the furnishing; each one is a warning. Never fails the reading."""
    from wenart.blender import architect_actions as AA
    try:
        for reason in AA.gaps_behind_furniture(build.building):
            build.warn(reason)
    except Exception as exc:  # noqa: BLE001 - a correction, never a stop
        build.warn(f"gaps behind furniture: not checked ({type(exc).__name__}: {exc})")


def _infer_types(build: ProjectBuild) -> None:
    """Milestone 11 (docs/milestone11.md §6, CLAUDE.md "never an unexplained box"): the drawn ``unknown`` pieces get an
    inferred type or are recognised as rug / group outlines (``wenart.furniture.infer``), after the AI answers were
    applied; every inference is a warning and is listed in the report (``inferred: true``). Milestone 13 (K3): a
    code-typed proposal (twin / level / block / group member) applies to a piece whose question waits as well (code
    needs no answer; the reading step did the same before) and the question is withdrawn."""
    from wenart.furniture import infer as INF
    from wenart.ingest.generic import reading as RD

    b = build.building
    pending = _pending_piece_ids(build)
    # The conflicts are written to the building at the end; the inference needs them now (a face that holds two room
    # names, real02's open kitchen with its living room, allows the types of both).
    view = dict(b, conflicts=list(b.get("conflicts") or []) + list(build.raw_conflicts))
    # 28 Nov 2026 (round 5a3, A3): a wet room's drawn tray, tub, basin or WC sub-outline types its cluster by code
    # (vector evidence) like the code types, its question withdrawn
    by_code = INF.CODE_TYPE_METHODS + (INF.WET_CLUSTER_METHOD,)
    proposals = [p for p in INF.infer_types(view)
                 if p["piece_id"] not in pending or p.get("type_method") in by_code]
    if not proposals:
        for reason in INF.missing_fronts(b):          # 28 Oct 2026: no typed piece is left without a front
            build.warn(reason)
        return
    b["furniture"] = INF.apply_inferences(b, proposals)["furniture"]
    for reason in INF.missing_fronts(b):              # 28 Oct 2026: no typed piece is left without a front
        build.warn(reason)
    RD.mark_inferred(b, proposals)          # fix round after P4b: a size-inferred piece says so in type_method
    _drop_typed_reviews(build, {p["piece_id"] for p in proposals})      # pass before P5, integration
    coded = []
    for p in proposals:
        if p.get("type_method") in INF.CODE_TYPE_METHODS:
            what = f"typed {p['type']} by code ({p['type_method']}, before any AI)"
            coded.append(p["piece_id"])
        elif p.get("type_method") == INF.WET_CLUSTER_METHOD and p["piece_id"] in pending:
            what = f"typed {p['type']} by code (its drawn wet fixture, before any AI)"
            coded.append(p["piece_id"])
        else:
            what = "not built (rug or group outline)" if p.get("build") is False else f"inferred {p['type']}"
        build.warn(f"{p['piece_id']}: {what}: {p['reason']}")
    if coded:
        by_id = {f["id"]: f for f in b["furniture"]}
        methods = {pid: str((by_id.get(pid) or {}).get("type_method") or "code") for pid in coded}
        withdrawn = RD.withdraw_questions(build, {}, RD._items(build, {}), coded, methods)
        # review (round 2): the report's Reading line counts this pass too (the same keys as build.code_typed)
        stats = build.reading if isinstance(build.reading, dict) else {}
        stats["code_typed"] = sorted(set(stats.get("code_typed") or []) | set(coded))
        stats["questions_withdrawn"] = sorted(set(stats.get("questions_withdrawn") or []) | set(withdrawn))
        stats["typed_by"] = dict(sorted({**(stats.get("typed_by") or {}), **methods}.items()))
        build.reading = stats


# Pass before P5, integration (module docstring): the kind of the review entry of an untyped piece (reading.never_a_box)
UNTYPED_REVIEW_KIND = "untyped_piece"


def _add_named_pieces(build: ProjectBuild) -> list[str]:
    """26 Oct 2026 (``wenart.furniture.names`` rule 2, after the last typing): a furniture name text of the plan with no
    drawn piece near it adds the piece it names (``from_documents``, the text as evidence, the footprint inferred and
    placed by the placer at the text); a text that cannot be placed is listed for review with the reason. Every
    addition and every review entry is a warning; the reading's counts follow. Returns the added ids."""
    from wenart.furniture import names as NM

    b = build.building
    if not b.get("furniture_texts"):
        return []
    out = NM.add_named_pieces(b)
    for line in out["warnings"]:
        build.warn(line)
    if out["added"] or out["review"]:
        stats = build.reading if isinstance(build.reading, dict) else {}
        stats["named_pieces"] = sorted(set(stats.get("named_pieces") or []) | set(out["added"]))
        stats["named_review"] = sorted(set(stats.get("named_review") or []) | {n["id"] for n in out["review"]})
        if isinstance(stats.get("needs_review"), int):
            stats["needs_review"] += len(out["review"])
        build.reading = stats
    return list(out["added"])


def _drop_typed_reviews(build: ProjectBuild, piece_ids: set) -> int:
    """Pass before P5, integration (module docstring): drop the ``UNTYPED_REVIEW_KIND`` review entries of the pieces of
    ``piece_ids`` that now have a type and are built (another entry, or a piece still unknown or not built, stays);
    the reading's ``needs_review`` count follows. Returns how many were dropped."""
    b = build.building
    typed = {f["id"] for f in b.get("furniture") or [] if f.get("id") in piece_ids
             and f.get("type") not in (None, "unknown") and f.get("build") is not False}
    review = b.get("needs_review") or []
    kept = [n for n in review if not (isinstance(n, dict) and n.get("kind") == UNTYPED_REVIEW_KIND
                                      and n.get("id") in typed)]
    dropped = len(review) - len(kept)
    if dropped:
        b["needs_review"] = kept
        stats = build.reading if isinstance(build.reading, dict) else {}
        if isinstance(stats.get("needs_review"), int):
            stats["needs_review"] = max(0, stats["needs_review"] - dropped)
    return dropped


def _inferred_section(b: dict) -> list[str]:
    """Milestone 11: every inferred item (walls; furniture type, front or outline) with its reason. Fix round after
    P6b (23 Oct 2026): also every wall the reading corrected (``corrected_by_ai``, ``_wall_dict``) by its building
    id, with the wall it was before and the rule's reason (the page notes name them by coordinates only)."""
    walls = [w for w in b.get("walls") or [] if w.get("inferred")]
    fixed = [w for w in b.get("walls") or [] if w.get("corrected_by_ai")]
    rows = [f for f in b["furniture"] if f.get("inferred")]
    if not rows and not walls and not fixed:
        return []
    lines = ["", "## Inferred (Milestone 11)"]
    if fixed:
        lines += ["", f"Walls corrected by the reading: {len(fixed)} (`corrected_by_ai`; the drawing's lines are "
                      "the evidence).", "",
                  "| Wall | Level | Start | End | Thickness | Before | Rule | Reason |",
                  "|---|---|---|---|---|---|---|---|"]
        for w in fixed:
            label = w["corrected_by_ai"] if isinstance(w["corrected_by_ai"], dict) else {}
            before = label.get("before") or {}
            was = (f"{_pt(before['start'])}-{_pt(before['end'])} {before.get('thickness', 0.0):.3f}"
                   if before.get("start") and before.get("end") else "-")
            lines.append(f"| {w['id']} | {w['level_id']} | {_pt(w['start'])} | {_pt(w['end'])} | "
                         f"{w['thickness']:.3f} | {was} | {_cell(label.get('rule') or '-')} | "
                         f"{_cell(label.get('reason') or '')} |")
    if walls:
        lines += ["", f"Walls inferred from room outlines: {len(walls)} (the documents do not draw them; evidence "
                      "method inferred, status unverified).", "",
                  "| Wall | Level | Start | End | Thickness | Outlines | Reason |", "|---|---|---|---|---|---|---|"]
        for w in walls:
            ev = (w.get("evidence") or [{}])[0]
            lines.append(f"| {w['id']} | {w['level_id']} | {_pt(w['start'])} | {_pt(w['end'])} | "
                         f"{w['thickness']:.3f} | {_cell(ev.get('entity') or '')} | {_cell(ev.get('note') or '')} |")
    if rows:
        lines += ["", "Pieces whose type, front or role the documents left unclear; inferred by code (the agent may "
                      "change them on the plan crop).", "", "| Piece | Room | Type | Front | Built | Reason |",
                  "|---|---|---|---|---|---|"]
    for f in rows:
        front = f"{f['front_deg']:g}" if f.get("front_deg") is not None else "-"
        lines.append(f"| {f['id']} | {f.get('room_id') or '-'} | {f['type']} | {front} | "
                     f"{'no' if f.get('build') is False else 'yes'} | {_cell(f.get('inferred_reason') or '')} |")
    return lines


def _reading_section(b: dict, build: Optional[ProjectBuild] = None) -> list[str]:
    """Milestone 12 (track R, docs/milestone12.md §4.1): what the reading step did: the symbols moved out of the
    furniture (by kind, each with its reason and crop), the pieces left for a person (needs review), the misread fixed
    equipment it adjusted, the open-kitchen zones and the counts of its context rules."""
    from wenart import robust as RB
    symbols = b.get("symbols") or []
    review = b.get("needs_review") or []
    adjusted = [f for f in b["furniture"] if (f.get("adjusted_by_ai") or {}).get("rule") == "reading.fixed_equipment"]
    zones = [(r["id"], z) for r in b["rooms"] for z in r.get("zones") or []]
    stats = getattr(build, "reading", None) or {}
    reductions = [x for x in b.get("outline_reductions") or [] if isinstance(x, dict)]
    if not (symbols or review or adjusted or zones or stats or reductions):
        return []
    lines = ["", "## Reading (Milestone 12)", ""]
    if stats:
        context = ", ".join(f"{k} {v}" for k, v in sorted((stats.get("context") or {}).items())) or "none"
        coded = stats.get("code_typed") or []
        how = stats.get("typed_by") or {}
        lines.append(f"Context rules: {context}; inferred by size and room: {stats.get('inferred', 0)}"
                     + (f" (typed by code before the AI: {len(coded)}: "
                        f"{', '.join(f'{pid} [{how[pid]}]' if how.get(pid) else pid for pid in coded)})" if coded
                        else "")
                     + f"; fronts inferred: {stats.get('fronts', 0)}.")
    by_kind: dict[str, int] = {}
    for s in symbols:
        by_kind[s["kind"]] = by_kind.get(s["kind"], 0) + 1
    lines += ["", f"Symbols (not furniture, never built): {len(symbols)}"
              + (f" ({', '.join(f'{k} {n}' for k, n in sorted(by_kind.items()))})" if symbols else "") + "."]
    if symbols:
        lines += ["", "| Symbol | Kind | Level | Room | Was piece | Reason | Crop |", "|---|---|---|---|---|---|---|"]
        for s in symbols:
            lines.append(f"| {s['id']} | {s['kind']} | {s.get('level_id') or '-'} | {s.get('room_id') or '-'} | "
                         f"{s.get('former_piece_id') or '-'} | {_cell(s.get('reason') or '')} | "
                         f"{s.get('crop') or '-'} |")
    lines += ["", f"Needs review (untyped drawn pieces, not built): {len(review)}."]
    if review:
        lines += ["", "| Piece | Room | Reason | Crop |", "|---|---|---|---|"]
        for n in review:
            lines.append(f"| {n['id']} | {n.get('room_id') or '-'} | {_cell(n['reason'])} | {n.get('crop') or '-'} |")
    if adjusted:
        lines += ["", "Misread fixed equipment adjusted (CLAUDE.md, user OK of 10 Oct 2026):", "",
                  "| Piece | Type | Drawn size | Size | Reason |", "|---|---|---|---|---|"]
        for f in adjusted:
            d = f.get("drawn_footprint") or f["footprint"]
            lines.append(f"| {f['id']} | {f['type']} | {d['size'][0]:.2f} x {d['size'][1]:.2f} | "
                         f"{f['footprint']['size'][0]:.2f} x {f['footprint']['size'][1]:.2f} | "
                         f"{_cell(f['adjusted_by_ai']['reason'])} |")
    if reductions:
        lines += ["", "Room outlines reduced to one valid polygon (round D2, code adjustments; a part over the suspect share is "
                  "kept as a second room labelled inferred):", "",
                  "| Room | Level | Where | Kind | Dropped m2 | Share | Second room | Reason |", "|---|---|---|---|---|---|---|---|"]
        for x in reductions:
            lines.append(f"| {x.get('room_id') or '-'} | {x.get('level_id') or '-'} | {x.get('where') or '-'} | "
                         f"{x.get('level') or '-'} | {x.get('dropped_m2', 0):.4f} | {100 * (x.get('dropped_share') or 0):.1f} % | "
                         f"{', '.join(x.get('second_rooms') or []) or ('(this is the part)' if x.get('part_of') else '-')} | "
                         f"{_cell((x.get('reason') or '') + ('; ' + RB.stranded_text(x) if x.get('in_dropped_part') else ''))} |")
    if zones:
        lines += ["", "Open-kitchen zones:", "", "| Room | Zone | Pieces |", "|---|---|---|"]
        for rid, z in zones:
            lines.append(f"| {rid} | {z['zone_id']} ({z['kind']}) | {', '.join(z.get('piece_ids') or [])} |")
    return lines


def _pt(p) -> str:
    return f"({p[0]:.2f}, {p[1]:.2f})"


def run_project(project_dir: str | Path, out_dir: str | Path, ocr: Optional[Callable] = None, answers=None,
                no_ai: bool = False, agent_pins=None) -> tuple[dict, ProjectBuild]:
    """Run the vector path on a project folder; writes building.json, report.md, debug images and (for generic
    pages with AI candidates) ``recognition/requests.json`` with the crops. Returns the building and the build
    state (questions, pending answers, review reasons)."""
    project_dir = Path(project_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    from wenart.ingest.generic import layer_names as _LN
    _LN.clear_geometry_roles()          # 22 Nov 2026 (S5): the layer roles by geometry are per project (sheets stage)
    brief = None
    brief_path = project_dir / "brief.yaml"
    if brief_path.is_file():
        brief = yaml.safe_load(brief_path.read_text(encoding="utf-8")) or {}
    building = B.empty_building(project_dir.name, project_dir.as_posix(), pipeline_commit(), brief=brief)
    build = ProjectBuild(building)
    build.no_ai = bool(no_ai)
    build.out_dir = out_dir
    asked = _asked_before(answers)              # read before this run rewrites requests.json

    build.agent_pins = agent_pins
    sheets = _sheets_for(project_dir, out_dir, build)
    build.sheets = sheets if sheets and sheets.get("multi_region") else None
    if build.sheets is not None:
        build.reference_region = next((r["id"] for r in build.sheets.get("regions") or []
                                       if (r.get("registration") or {}).get("method") == "reference"), None)
    build.failed_levels = str(_brief_value(project_dir, "failed_levels", FAILED_LEVELS_DEFAULT))
    from wenart.ingest import parts_whole as PW        # 6 Dec 2026 (round W1): the user's answers to the wall-part questions
    build.wall_parts_brief = PW.normalise(_brief_value(project_dir, PW.KEY, []))
    records = classify_pages(project_dir, work_dir=out_dir / "converted", ocr=ocr, sheets=sheets)
    if sheets and build.sheets is None:
        # 21 Nov 2026: a single-plan CAD page read in the unit of the sheets unit check (``classify.single_plan_units``)
        # lists the header conflict as a multi-region project does
        overridden = {r.file for r in records if r.units_override}
        for c in sheets.get("conflicts") or []:
            if c.get("kind") == "unit_mismatch" and any(f in str(c.get("description")) for f in overridden):
                build.conflict(c["kind"], list(c.get("regions") or []), f"sheets.json {c['id']}: {c['description']}",
                               c["resolution"])
    evidence_only = _evidence_only_pages(records)
    works: dict[tuple, PageWork] = {}
    by_level: dict[str, list[PageWork]] = {}
    failed: dict[str, list[str]] = {}           # Milestone 10: level id -> why its region could not be read
    not_selected: list[PageRecord] = []         # Milestone 10: alternatives the brief's variants leave out
    typical_reads: dict[str, LevelExtraction] = {}  # real10: the typical floor plan's extraction, per region
    selected_alts = {lid for v in (build.sheets or {}).get("variants") or [] if not v["base"] for lid in v["levels"]}
    # M10: the reference region is read first: its outer wall faces fix the building origin for every region.
    order = sorted(records, key=lambda r: 0 if r.region_id is not None and r.region_id == build.reference_region else 1)
    leads = _crop_leads(order, selected_alts, build.sheets)    # fix round after P3: who writes recognition/crops
    # 4 Nov 2026 (real17, user: "fix the real17 shop floor"): a region read before the document's other plans chose
    # their wall layers by evidence, that fails, is read again after them with those layers (once)
    deferred: set = set()
    done_keys: set = set()
    for record in order:
        retry = record.key in deferred
        done_keys.add(record.key)
        if record.region_id is not None and record.skip_reason:
            # Milestone 10: a region that is no plan (title block, section, ...) is listed, never a review.
            build.warn(f"{record.file} {record.region_id}: {record.skip_reason}")
            continue
        if record.skip_reason and record.format == "dwg":
            if record.skip_reason == SAME_STEM_REASON:
                build.warn(f"{record.file}: {record.skip_reason}")
            else:
                build.review(f"{record.file}: {record.skip_reason}")
            continue
        if record.kind in RASTER_KINDS and record.extractor == "raster" and not record.is_extractable():
            reason = f"{record.file} p{record.page}: {record.kind} page skipped ({record.skip_reason})"
            # A photo without a page quadrilateral needs review unless another page draws the project (§4.1).
            if record.kind == "photo" and record.skip_reason and "quadrilateral" in record.skip_reason \
                    and not any(r.is_extractable() for r in records):
                build.review(reason)
            else:
                build.warn(reason)
            continue
        if record.kind != "vector" and record.extractor != "raster":
            build.warn(f"{record.file} p{record.page}: {record.kind} page skipped ({record.skip_reason})")
            continue
        if record.skip_reason == SHX_TEXT_REASON:
            build.review(f"{record.file} p{record.page}: {record.skip_reason}")
            continue
        if record.page_class not in ("floor_plan", "furniture_plan"):
            build.warn(f"{record.file} p{record.page}: class {record.page_class} not used by the vector path"
                       + (f" ({record.skip_reason})" if record.skip_reason else ""))
            continue
        if record.level_problem:
            build.review(f"{record.file} p{record.page}: {record.level_problem}")
            continue
        if record.level_id is None:
            build.review(f"{record.file} p{record.page}: {record.page_class} without a level title "
                         f"(found: {record.level_label_raw!r})")
            continue
        if getattr(record, "level_note", None) and not retry:
            build.warn(f"{record.file} p{record.page}: {record.level_note}")
        elif record.label_source == "assumed":
            build.warn(f"level title missing: assumed {record.level_id} {record.level_label}")
        if record.extractor == "generic" and getattr(record, "extractor_note", None):
            # A DXF/DWG with the synthetic layer names read by the generic adapter: the choice is listed.
            build.warn(f"{record.file}: {record.extractor_note}")
        if build.sheets is not None and record.region_id is not None and record.base_level_id \
                and record.level_id not in selected_alts:
            not_selected.append(record)
            continue
        secondary = record.key in evidence_only
        if record.extractor == "raster":
            extraction = _extract_raster(record, out_dir, answers, no_ai, secondary)
            extraction.level_assumed = record.label_source == "assumed"
        elif record.extractor == "generic" and record.typical_of and record.region_id in typical_reads:
            # real10 (1 Nov 2026): a level a typical floor plan stands for reads that plan's extraction again (a copy)
            extraction = copy.deepcopy(typical_reads[record.region_id])
            extraction.level_assumed = record.label_source == "assumed"
        elif record.extractor == "generic":
            had_layers = bool(build.document_wall_layers.get(record.file))
            extraction = _extract_generic(record, out_dir, answers, no_ai, build, lead=record.key in leads)
            if record.region_id is not None and extraction.review and not had_layers and not retry \
                    and any(r.extractor == "generic" and r.file == record.file and r.key not in done_keys
                            and r.region_id is not None for r in order):
                deferred.add(record.key)
                # the reference read again is placed by its registration like the others (they were read without it)
                record.deferred_retry = True
                if record.region_id == build.reference_region:
                    build.frame_shift = (0.0, 0.0)
                order.append(record)
                continue
            if retry:
                extraction.notes.append(f"{record.file} {record.region_id}: read again with the wall layers the "
                                        f"document's other plans chose "
                                        f"({', '.join(build.document_wall_layers.get(record.file) or []) or 'none'})")
            extraction.level_assumed = record.label_source == "assumed"
            # 2 Nov 2026 (real10's 2nd basement, user: "2n basement is fully underground and fully walled around"): a
            # level with soil outside its walls on 3 or more sides is closed all round, with no opening to the soil
            from wenart.ingest.generic import underground as UG
            if extraction.walls and extraction.transform_to_building is not None:
                ug = UG.close_underground(extraction, lambda p, ex=extraction: _to_building(ex, p))
                if ug:
                    extraction.warnings.append(f"{record.file}" + (f" {record.region_id}" if record.region_id else "")
                                               + f" ({record.level_id}): {ug}")
            if any(r.typical_of and r.region_id == record.region_id for r in records):
                typical_reads[record.region_id] = copy.deepcopy(extraction)
        elif record.format in ("dxf", "dwg"):
            extraction = extract_dxf(record.source_path, record.level_id, record.file)
        else:
            extraction = extract_pdf_page(record.source_path, record.page, record.level_id, record.file)
        if record.region_id is not None:
            _tag_extraction(extraction, record.region_id)
            if build.sheets is not None and extraction.source_kind is not None:
                outside = _labels_outside_building(extraction)
                if outside:
                    extraction.review.append(
                        f"{record.file} {record.region_id}: outer walls do not close: room label(s) "
                        f"{', '.join(repr(t) for t, _, _ in outside)} lie outside the walls read as the building")
                    # 5 Nov 2026 (review): the places of those labels go with the level (RC7 numbers them)
                    extraction.reading_places.extend(
                        {"kind": "unplaced_label", "text": t, "at": at,
                         "note": "a room label outside the walls read as the building", **extra} for t, at, extra in outside)
            if extraction.report.get("outline_closure"):
                build.outline_closure[record.level_id] = extraction.report["outline_closure"]
            if extraction.report.get("cut_lines"):
                build.cut_lines[record.level_id] = extraction.report["cut_lines"]
            if extraction.report.get("decisions") is not None:
                build.decisions[record.level_id] = extraction.report["decisions"]
                build.decision_summaries[record.level_id] = extraction.report.get("decisions_summary") or {}
        audit = (record.conversion or {}).get("audit") or {}
        if audit.get("errors"):
            _mark_unverified(extraction)
            build.warn(f"{record.file}: the converted DXF has {audit['errors']} audit errors; its elements are "
                       f"unverified")
        for text in extraction.warnings:
            build.warn(f"{text} (evidence-only page)" if secondary else text)
        if extraction.notes:
            where = record.file if record.format in ("dxf", "dwg") else f"{record.file} p{record.page}"
            build.page_notes.append((where, list(extraction.notes), secondary))
        if secondary:
            # An evidence-only raster page never stops the project and adds no conflicts of its own: what it cannot
            # show, or disagrees with, is a warning (§0); its counts are compared with the master's later.
            for reason in extraction.review:
                build.warn(f"evidence-only page not used: {reason}")
            for conflict in extraction.conflicts:
                build.warn(f"{conflict['description']} (evidence-only page, {conflict['kind']}: not a conflict of "
                           f"the building)")
            extraction.conflicts = []
            if extraction.scale is None or extraction.transform_to_building is None:
                build.warn(f"{record.file} p{record.page}: evidence-only raster page has no scale; not used")
                continue
        elif record.region_id is not None and build.sheets is not None and (
                extraction.review or extraction.scale is None or extraction.transform_to_building is None) \
                and not _build_marked(build, record, extraction):
            # Milestone 10 (§3.1 item 10): a region that cannot be read leaves its level out (failed_levels), decided
            # once every region was read; its reasons name the region. 4 Nov 2026 (``build_marked``): only a region
            # with no scale, no frame or no building wall comes here; one with review reasons is built and marked
            # (``_build_marked``).
            reasons = list(extraction.review) or [f"{record.file} {record.region_id}: no scale source"]
            failed.setdefault(record.level_id, []).extend(f"{record.region_id} ({record.level_id}): {r}"
                                                          for r in reasons)
            for conflict in extraction.conflicts:
                build.conflict(conflict["kind"], conflict["element_ids"], conflict["description"],
                               conflict["resolution"])
            continue
        else:
            # 5 Nov 2026 (review): a one-plan project with a scale, a frame and walls is built marked, not stopped
            if not _build_marked(build, record, extraction):
                for reason in extraction.review:
                    build.review(reason)
            if extraction.report.get("outline_closure"):
                build.outline_closure[record.level_id] = extraction.report["outline_closure"]
            if extraction.report.get("cut_lines"):
                build.cut_lines[record.level_id] = extraction.report["cut_lines"]
            if extraction.report.get("decisions") is not None:
                build.decisions[record.level_id] = extraction.report["decisions"]
                build.decision_summaries[record.level_id] = extraction.report.get("decisions_summary") or {}
            if extraction.report.get("questions") and (extraction.scale is None or
                                                        extraction.transform_to_building is None):
                build.question_only.append(extraction)
                if extraction.report.get("review_awaits_answers"):
                    build.review_after_answers.extend(extraction.review)
        for conflict in extraction.conflicts:
            build.conflict(conflict["kind"], conflict["element_ids"], conflict["description"], conflict["resolution"])
        if extraction.scale is None or extraction.transform_to_building is None:
            if not extraction.review:
                build.review(f"{record.file} p{record.page}: no scale source")
            continue
        work = PageWork(record=record, extraction=extraction)
        works[record.key] = work
        by_level.setdefault(record.level_id, []).append(work)
        if extraction.source_kind is not None:
            build.generic.append(work)

    if build.sheets is not None:
        _leave_out(build, records, by_level, failed)
        for rec in not_selected:
            reason = (f"alternative read, not built: the brief's variants "
                      f"({_brief_value(project_dir, 'variants', 'all')}) do not select it")
            build.building.setdefault("levels_left_out", []).append(
                {"label": rec.level_label or rec.level_id, "order": rec.level_order, "region_id": rec.region_id,
                 "variant": rec.variant, "reason": reason})
            build.warn(f"level {rec.level_id} ({rec.region_id}) not built: {reason}")
    if not by_level:
        build.review(NO_PLAN_REASON)

    def level_order(level_id: str) -> int:
        rec = by_level[level_id][0].record
        return rec.level_order if rec.level_order is not None else 0

    _level_footprints(build, by_level)
    for level_id in sorted(by_level, key=lambda lid: (level_order(lid), lid)):
        _assemble_level(build, level_id, by_level[level_id])
        level_rooms = [r for r in building["rooms"] if r["level_id"] == level_id]
        for work in by_level[level_id]:
            work.rooms = level_rooms
    _check_outlines(build)
    if build.sheets is not None:
        _building_m10(build, project_dir)
    else:
        _lift_rules(build)           # 13 Nov 2026 (S1-03b): a single drawing's lifts too
        _open_passages(build)        # 22 Nov 2026 (UL363): a single drawing's open passages too
    # Milestone 12 (docs/milestone12.md §3, §4.1, contract §13.2): the level marks (track L), then the furniture
    # reading (track R), before the type inference.
    from wenart.ingest.generic import levels as LV, reading as RD, twin_walls as TW
    # 29 Oct 2026: one wall read twice is one wall, its openings on it; 30 Nov 2026 (round 5c-B, B3): a thicker wall
    # over a thinner one whose own face the drawing does not draw too (the level's drawn strokes decide)
    TW.merge_twin_walls(building, build.warn, _drawn_by_level(by_level))
    from wenart.ingest.generic import double_leaf as DL
    DL.merge_double_leaves(building, build.warn)   # 22 Nov 2026 (C0086): a facade drawn as two leaves is one wall
    DL.facing_gaps(building, build.warn)           # ... and an empty gap outside it facing its opening is that opening
    from wenart.ingest.generic import wall_pieces as WPC   # 22 Nov 2026 (UL366): a block is part of the wall running
    WPC.fold_blocks(building, build.warn)          # into it, and one wall on one line is one wall
    WPC.merge_collinear(building, build.warn)
    TW.one_door_per_gap(building, build.warn)   # 19 Nov 2026 (review A3, M5): an arc-only door in a drawn door's gap
    TW.stair_side_walls(building, build.warn)   # 13 Nov 2026 (review BLD-05): no wall face inside a stair's flight
    from wenart.ingest import door_validity as DV  # 26 Nov 2026 (audit rule R05): every door inside its wall, between
    from wenart.ingest.generic import facade as FCD  # two spaces, its passage free (the build checks them again)
    # 27 Nov 2026 (audit O3): a step that changes the model reads the strict mirror axis (facade: MIRROR_FIX_SHARE)
    DV.check(building, "reading", build.warn, mirror_axis=lambda ws: FCD.mirror_axis(ws, FCD.MIRROR_FIX_SHARE))
    LV.apply_levels(build, works)
    RD.read_furniture(build, works)
    _infer_types(build)
    _add_named_pieces(build)          # 26 Oct 2026: a furniture name text with no drawn piece adds the piece it names
    RD.resolve_named_conflicts(build)  # 26 Oct 2026: the disputed pieces a name text, a zone label or the AI typed
    _gaps_behind_furniture(build)      # 27 Oct 2026: a gap the drawing puts furniture in front of is a window
    from wenart.ingest.generic import reading as RDG  # 28 Nov 2026 (round 5a fix-up): a counter the type inference
    RDG.wet_room_vanities(build)                       # made in a wet room is its vanity too
    from wenart.ingest import fixed_context as FXC  # 27 Nov 2026 (audit fix round 5a, R18): kitchen kit only in a
    kit = FXC.kitchen_context(building)             # kitchen; a run along a bedroom's wall is a wardrobe
    cells = FXC.wet_cells(building)                 # 28 Nov 2026 (R21 fix-up): a cell holding a drawn shower or toilet
    if cells:
        building.setdefault("level_inference", {})["wet_cells"] = cells
        build.warn("wet cells: " + "; ".join(x["reason"] for x in cells[:3]))
    RDG.wet_room_checks(build)      # 29 Nov 2026 (round 5a4 review M2): one drawn basin is one basin; a shower room's tray
    from wenart.furniture import infer as INFB   # 30 Nov 2026 (round 5c-B, B8 g): a washer in a counter run's bay is
    INFB.counter_bay_appliances(building, build.warn)   # typed, not built on its own (the run is built over it)
    if kit:
        building.setdefault("level_inference", {})["kitchen_context"] = kit
        build.warn(f"fixed equipment: {len(kit)} kitchen piece(s) out of a kitchen read again (R18): "
                   + "; ".join(x["reason"] for x in kit[:3]))
    from wenart.ingest import open_ring as ORG   # 13 Dec 2026 (round S2, review pass 2): a band round the top storey's rooms
    ORG.apply(building, build.warn)                # no text names is its terrace, before the completion reads the rooms' faces
    from wenart.ingest import completion as CP   # 6 Nov 2026 (real21, UL331): the storeys and windows a drawing leaves out
    CP.complete(build, sheets, by_level, _to_building)
    from wenart.ingest import edge_guards as EGD   # 26 Nov 2026 (audit rule R04): balcony edges are guards, not walls
    EGD.apply(build)
    from wenart.ingest import room_names as RN     # 27 Nov 2026 (audit fix round 5a, R28): a face no text names takes
    named = RN.name_faces(building)                # its open neighbour's label or a role name, never a bare 'Oda'
    if named:
        building.setdefault("level_inference", {})["room_names"] = named
    from wenart.sheets import typical_check as TCK   # 27 Nov 2026 (round 5b, R22): copied storeys against the section
    TCK.apply(build)
    # 30 Nov 2026 (round 5c-B, B5): a floor part a stair's opening cuts off from every door and stair is the stair's well
    from wenart.sheets import to_building as TBW
    TBW.stair_well_parts(building, build.warn)
    from wenart.sheets import elevation_data as ELD   # 30 Nov 2026 (round 5c-B, B4, R11): elevations as data: the
    ELD.apply(build)                                  # copies' facade openings, the attic's eaves key (listed)
    from wenart.ingest import agent_reading as AGR     # 9 Dec 2026 (round R1): the reasoning reader's decisions, measured
    pins = AGR.load(project_dir.name, out_dir, getattr(build, "agent_pins", None), building, build.warn, project_dir=project_dir)
    if pins:                                          # against the drawing before they come here (``wenart.reading_agent``)
        AGR.apply_building(building, pins, ((build.sheets or sheets or {}).get("agent_reading") or {}).get("outcomes"), build.warn,
                           decisions=getattr(build, "decisions", None))
    from wenart.ingest import tag_binding as TBN       # round S14: a size tag that labels a glazed bay the reader built as a wall
    TBN.bay_pass(building, lambda kind, lid: build.ids.next(kind, lid), build.warn, build.conflict)
    # 14 Dec 2026 (round S10; real13's DÜKKAN 127 m2): a labelled floor area is a room, built from the walls round it once every wall is in (the
    # walls the reasoning reader built on the glazing lines came after the rooms were made); the street front's glazing lines are shop windows
    LRM.run(building, build.warn, decisions=getattr(build, "decisions", None))
    # 28 Nov 2026 (round 5b fix-up): the upper floors past the walls under them are judged by R16's one rule inside the
    # levels model (``outdoor_checks.upper_reach``), not here
    masters =[sorted(ws, key=lambda w: w.rank)[0] for ws in by_level.values()]
    if any(w.extraction.source_kind is not None for w in masters):
        # The generic core's unit system; an evidence-only raster page beside a DXF/PDF level does not count.
        systems = [w.extraction.units_system or "metric" for w in masters]
        building["project"]["unit_system"] = "imperial" if systems.count("imperial") > systems.count("metric") \
            else "metric"
    _write_questions(build, out_dir, asked, answers)
    _mount_wall_cabinets(building)
    # round D2 (14 Dec 2026): a room outline is one valid polygon for every later stage; one that still is not (a
    # self-crossing ring, several parts) is reduced to its largest part, a second part over the suspect share is kept as
    # a second room labelled inferred, everything is recorded on the rooms, in the warnings, in ``outline_reductions``
    # (the report's section and the reading check's RC6 finding read it); never a stop of the building
    from wenart import robust as RB
    RB.sanitise_room_outlines(building, "reading.end")

    # Conflicts: stable order and ids.
    build.raw_conflicts.sort(key=lambda c: CONFLICT_ORDER.index(c["kind"]) if c["kind"] in CONFLICT_ORDER else 99)
    for entry in build.raw_conflicts:
        building["conflicts"].append({"id": build.ids.next("conflict"), **entry})
    for key in ("walls", "openings", "rooms", "furniture"):
        building["unverified"].extend(x["id"] for x in building[key] if x["status"] == "unverified")
    if build.review_reasons:
        building["status"] = "needs_review"

    building["documents"] = _documents(records, works, out_dir, project_dir, build)
    _write_source_items(build, records, works, out_dir)
    PW.finish(building, build.wall_parts)          # round W1: the refused parts' records, site.blocks, the listing
    _finish_decisions(build, building)
    # round A (4 Dec 2026): a role the stroke-role pass gave is written as the drawing's own layer with role_source
    # geometry (the pseudo-layer encoding stays inside the reader)
    from wenart.ingest.generic import stroke_roles as SR
    SR.public_layers(building)
    errors = B.validation_errors(building)
    # round P2 (7 Dec 2026): the record contracts of wenart/schema/contracts.py (the shapes the later stages read), named
    # by record and key like the schema's own errors; the ones the schema already names are not listed twice
    errors = errors + [f"contract {e}" for e in B.contract_errors(building, errors)]
    if errors:
        building["status"] = "needs_review"
        build.review_reasons.append("building JSON failed schema validation")
        building["warnings"].extend(f"schema: {e}" for e in errors[:20])
    B.save(building, out_dir / "building.json", check=False)
    write_report(building, out_dir / "report.md", build.review_reasons, build)
    # 2 Nov 2026 (user: "We need to improve this initial project reading part"): the reading checks itself against the
    # drawing (wenart.reading_check: levels left out, floors that do not stack, areas, drawn walls not built, walls on
    # no drawn line); its verdict and findings go to reading_check/ and the report; never fatal
    if build.outline_closure:
        # 5 Nov 2026 (review): the outline closure's record per level (kept and refused candidates with their reasons,
        # the fragments, the drawn outline, the mirror axis) is saved; the comparison sheets draw the refused ones
        rc_dir = out_dir / "reading_check"
        rc_dir.mkdir(parents=True, exist_ok=True)
        (rc_dir / "outline_closure.json").write_text(json.dumps(build.outline_closure, ensure_ascii=False, indent=1,
                                                               default=str) + "\n", encoding="utf-8")
    if build.cut_lines:
        # 5 Dec 2026 (round C1): the cut-line rule's record per level (the census of every layer that came near, the
        # spans opened, every pair left as wall with its reason, the spans listed for review)
        rc_dir = out_dir / "reading_check"
        rc_dir.mkdir(parents=True, exist_ok=True)
        (rc_dir / "cut_lines.json").write_text(json.dumps(build.cut_lines, ensure_ascii=False, indent=1,
                                                         default=str) + "\n", encoding="utf-8")
    if build.decisions:
        # 5 Nov 2026 (Milestone 14 R3): the reader's decision records per level (gap kinds, wall or notation; the
        # features, the rule, its confidence, the final answer, who decided), the ranker's labelled examples
        rc_dir = out_dir / "reading_check"
        rc_dir.mkdir(parents=True, exist_ok=True)
        typical = {lv["id"]: lv.get("typical_of") for lv in building.get("levels") or []}
        for level_id, records in build.decisions.items():
            # a typical-floor copy (real10's L1 to L6 of L0) repeats the original's decisions: 6 Nov 2026 (review) its
            # file is only a pointer to the original's (the ranker's labels count the drawing once, read_decisions)
            copy_of = typical.get(level_id)
            if copy_of:
                payload = {"level_id": level_id, "typical_of": copy_of, "records_in": f"decisions_{copy_of}.json",
                           "count": 0, "records": []}
            else:
                payload = {"level_id": level_id, "count": len(records),
                           "summary": build.decision_summaries.get(level_id) or {}, "records": records}
                if build.decisions_in_parts.get(level_id):
                    # round W1: the reader's decisions inside the wall parts not built (kept as evidence)
                    payload["records_in_unbuilt_parts"] = build.decisions_in_parts[level_id]
                SR.public_layers(payload)               # round A: the drawing's own layers, role_source geometry
            (rc_dir / f"decisions_{level_id}.json").write_text(json.dumps(payload, ensure_ascii=False, default=str)
                                                                + "\n", encoding="utf-8")
    if os.environ.get("WENART_READING_CHECK", "1") != "0":
        try:
            from wenart import reading_check as RCK
            res = RCK.check(out_dir)
            RCK.write(out_dir, res)
            with (out_dir / "report.md").open("a", encoding="utf-8") as fh:
                fh.write(f"\n## Reading check\n\nVerdict: **{res['verdict']}** ({res['counts']['critical']} critical, "
                         f"{res['counts']['major']} major); every finding: `reading_check/reading_check.md`.\n")
        except Exception as exc:  # noqa: BLE001 - the check never stops a reading
            with (out_dir / "report.md").open("a", encoding="utf-8") as fh:
                fh.write(f"\n## Reading check\n\nNot run: {type(exc).__name__}: {str(exc)[:200]}\n")
    return building, build


def build_project(project_dir: str | Path, out_dir: str | Path, ocr: Optional[Callable] = None, answers=None,
                  no_ai: bool = False) -> dict:
    """Run the vector path on a project folder; writes building.json, report.md and debug images."""
    return run_project(project_dir, out_dir, ocr=ocr, answers=answers, no_ai=no_ai)[0]


def exit_code(building: dict, build: ProjectBuild, no_ai: bool = False) -> int:
    """0 ok, 1 needs_review, 4 = questions written and answers missing (never with ``--no-ai``) (§1.4).

    ``needs_review`` wins over pending questions: a project that stops for review gets no GPU time for its
    furniture questions (AI typing never causes a review)."""
    if building["status"] != "ok":
        # A raster page whose scale waits for its room-size label answers (§3.4) is not finished yet: when every
        # review reason is of that kind, the questions go to the GPU stage first.
        after = list(getattr(build, "review_after_answers", None) or [])
        waiting = build.pending and not no_ai and after
        if waiting and all(r in after or r == NO_PLAN_REASON for r in getattr(build, "review_reasons", [])):
            return EXIT_QUESTIONS
        return EXIT_REVIEW
    return EXIT_QUESTIONS if build.pending and not no_ai else EXIT_OK


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Vector path: project folder -> building.json")
    parser.add_argument("project_dir")
    parser.add_argument("--out", default=None, help="output folder (default: outputs/<project name>)")
    parser.add_argument("--answers", default=None,
                        help="recognition folder with the answers of an earlier run (<out>/recognition)")
    parser.add_argument("--no-ai", action="store_true",
                        help="do not wait for AI answers: unanswered candidates stay unknown / unverified")
    args = parser.parse_args(argv)
    project_dir = Path(args.project_dir)
    out_dir = Path(args.out) if args.out else Path("outputs") / project_dir.name
    building, build = run_project(project_dir, out_dir, answers=Path(args.answers) if args.answers else None,
                                  no_ai=args.no_ai)
    code = exit_code(building, build, args.no_ai)
    unanswered = f"{len(build.unanswered)} unanswered" + (", --no-ai: not applied" if build.no_ai and build.unanswered
                                                          else "")
    asked = f", {len(build.questions)} questions ({unanswered})" if build.questions else ""
    print(f"{building['project']['id']}: status {building['status']}, {len(building['levels'])} levels, "
          f"{len(building['walls'])} walls, {len(building['openings'])} openings, {len(building['rooms'])} rooms, "
          f"{len(building['furniture'])} furniture, {len(building['conflicts'])} conflicts, "
          f"{len(building['unverified'])} unverified{asked} -> {out_dir / 'building.json'}")
    if code == EXIT_QUESTIONS:
        print(f"questions written to {out_dir / RECOGNITION_DIR / 'requests.json'}; answers missing (exit 4)")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
