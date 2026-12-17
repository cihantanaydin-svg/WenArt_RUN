"""The reading self-check: the model the reading made, checked against the drawing, before any pod run (2 Nov 2026).

What: ``check(out_dir)`` reads a pipeline output (``building.json``, ``sheets.json`` and the converted DXF of each
CAD document) and returns the findings, each with its check, severity, level and place:

- RC1 a level left out of the model (critical);
- RC2 floors that do not stack: the shared axis grid's axes (the labelled bubbles) and the core's stair (the same
  concentric arcs) of each level against the reference level's, in the building frame (critical over 0.30 m, major
  over ``STACK_TOL_M``);
- RC3 a room whose area differs from the drawing's own area text in it (``220.60 m2``; major over 5 % and 1 m2);
- RC4 drawn wall lines the model does not build (the strokes of the layers whose name means wall, plaster or column,
  ``generic.layer_names``; major over ``MISSING_MAJOR_M`` of wall face per level);
- RC5 model walls on no drawn wall line (major; inferred walls are listed apart);
- RC6 the reading's own review reasons (needs review) and the labels it found outside the building (major); the
  sheets' review reasons (critical: a pod's sheets stage stops the project) and their schema errors (major); round S8
  (14 Dec 2026, ``roof_findings``): the built roof differs from the section's or an elevation's roof by more than
  ``roof_profile_tol_m`` in type or apex height (major), and the roof is the inferred default (minor); round S11
  (15 Dec 2026, ``level_elevation_findings``, advisory): a level whose elevation is a default (or a section's floor off the
  plans' frame) while its plan's title prints a floor mark (``level_elevation_default``; major off the plans' frame, minor
  where no frame is known) and a floor mark the storeys' order refused (``level_mark_refused``, minor);
- RC7 low-confidence places (4 Nov 2026, Milestone 14 R2; user: "never leave a level out; carry confidence instead"):
  a level built with ``reading_confidence: low`` (its ``reading_review`` reasons; major), every room label the level
  left in no closed face (``reading_places``; minor) and every wall the outline closure inferred (evidence rule
  ``outline_closure``, confidence 0.3; minor). The places with a position are numbered ("place 7") so the user can
  name them on the comparison sheets, where they are drawn in their own colour; RC7 is listed first in the markdown.
  RC7 alone never changes the verdict: these are places to check, not a stop. 5 Nov 2026 (Milestone 14 R3): a gap
  whose rule is under the ranker's trust while the ranker is weak or untrusted there is a place too (``reading_places``
  of kind ``undecided_gap``, on any level that is no typical-floor copy; info since 20 Nov 2026: uncertainty, not an
  error).

- RC8 to RC12 (5 Nov 2026, Milestone 14 R5, ``wenart.reading_check.crossdoc``): the cross-document checks, advisory
  (reported, counted under ``counts["advisory"]``, never in the verdict until they earn it).
- RC14 (6 Nov 2026, Milestone 14 R6, ``wenart.reading_check.sense``): the architectural-sense checks (a room type
  implausible for its area, a small room's label naming a larger face, the sheet frame read as walls, unread walls,
  circulation, notation in room names), advisory like RC8-RC12; a rule below its judged precision writes info.
- RC17 (20 Nov 2026, ``wenart.reading_check.structure``): the structural checks (a door into the air above the
  ground, a storey's slab open inside its own walls, a drawn angled wall built straight, R35), advisory and never
  demoted; RC1 also names a level the reading has and no variant's build takes (``views.levels_not_built``).
- RC18 (21 Nov 2026, ``wenart.reading_check.regulations``): the Turkish building and fire regulations (PAİY, BYKHY:
  room sizes, daylight, light wells, stairs, lift, storey height, escape routes; each limit with its article and
  sources in ``regulations_tr.json``), advisory and counted apart (``counts["regulations"]``), graded nowhere yet.
- RC15 (6 Nov 2026, Milestone 14 R6, ``wenart.reading_check.critic``): the vision critic (the agent model compares the
  drawing with the model on the comparison sheet's two panels and answers the reading lessons' question bank, on a
  pod); its stored findings (``reading_check/critic.json``) join as advisory findings, a kind below its judged
  precision (``models/critic_trust.json``) as info.

``verdict``: ``ready`` without a critical finding, else ``fix before a pod run``. ``write(out_dir, result)`` writes
``reading_check/reading_check.json`` and ``.md``; ``wenart.reading_check.sheets`` draws the comparison sheets (the
drawing, the model in the drawing's orientation, the model's walls over the drawing, the findings marked).

Why: real10 (user: "We need to improve this initial project reading part currently it is requiring a lot of fixing",
"go ahead with all 4"): the floors did not stack, the 2nd basement was left out and the axis lines were read as walls,
and nothing saw it until a pod had rendered the model ($10+, 5 h). The check runs here, on the CPU, in minutes.

How: pure reading of the files; the drawing's strokes come from the same DXF reader as the reading
(``ingest.dxf_generic``), mapped by each level's page transform from ``building.json`` (what the model used).
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Optional

from wenart.levels.rules import BUILTIN_PARAMS as _LEVEL_RULES      # round R7 (cause 4): the wall-partner numbers have one source
from wenart import robust as _RB                                        # round D2 (14 Dec 2026): the reduction records

STACK_TOL_M = 0.05
STACK_CRITICAL_M = 0.30
STACK_CORE_OVERLAP = 0.5      # round R8 (cause 4): a stair core stacks on the core below when their outlines overlap by this share of the smaller
AREA_TOL_SHARE = 0.05
AREA_TOL_M2 = 1.0
WALL_NEAR_M = 0.12            # a drawn face line this far beyond a model wall's half thickness still counts as built
MISSING_MAJOR_M = 3.0         # a level's drawn wall face the model lacks, in metres, before it is a major finding
MISSING_PIECE_M = 1.0         # pieces shorter than this are not listed one by one
DRAWN_SHARE_MIN = 0.5         # a model wall with less than this share of its length along drawn lines is not drawn
SEGMENT_MIN_M = 0.3
AREA_RE = re.compile(r"(\d{1,4}[.,]\d{1,2})\s*(?:M2|M²|M\^2)\b", re.IGNORECASE)
CHECKS = {"RC1": "level left out", "RC2": "floors do not stack", "RC3": "room area against the drawing's area text",
          "RC4": "drawn walls the model does not build", "RC5": "model walls on no drawn wall line",
          "RC6": "the reading's own review reasons", "RC7": "low-confidence places"}
# 4 Nov 2026 (RC7): the evidence rule of the walls the outline closure inferred (``generic.core.OUTLINE_CLOSURE_RULE``,
# the same word; tests/test_reading_closure_20261104.py pins it) and the confidence a level built with review reasons
# carries (``pipeline.READING_CONFIDENCE_LOW``)
CLOSURE_RULE = "outline_closure"
CONFIDENCE_LOW = "low"
FRAME_UNPAIRED_KIND = "frame_wall_unpaired"      # round R7: a wall the reading agent built on a frame line with no wall pair beside it (``evidence.frame_unpaired``)


def _finding(check: str, severity: str, level: Optional[str], message: str, **extra) -> dict:
    return dict({"check": check, "name": CHECKS[check], "severity": severity, "level_id": level,
                 "message": message}, **extra)


def storey_label_findings(building: dict) -> list:
    """13 Dec 2026 (round S4): the room names the reading took from another storey that need a look, as RC6 findings (advisory,
    minor): a room the storeys of its stack name differently (left unnamed) and a room named by a majority against dissenting
    drawings (``level_inference.storey_labels``, ``wenart.ingest.storey_labels``)."""
    rec = (building.get("level_inference") or {}).get("storey_labels") or {}
    out = []

    def votes(rows):
        return ", ".join(f"{v.get('level_id')} {v.get('room_id')} '{v.get('label')}'" for v in rows)

    for d in rec.get("disagree") or []:
        out.append(_finding("RC6", "minor", d.get("level_id"), f"room {d['room']}: the storeys of its stack name it differently "
                            f"({votes(d.get('votes') or [])}); it stays unnamed", element_ids=[d["room"]]))
    for d in rec.get("split") or []:
        out.append(_finding("RC6", "minor", d.get("level_id"), f"room {d['room']} is named '{d.get('label')}' by a majority of the "
                            f"drawings of its stack; the others say {votes(d.get('dissent') or [])}: a storey may be re-purposed",
                            element_ids=[d["room"]]))
    return out


def level_elevation_findings(building: dict) -> list:
    """15 Dec 2026 (round S11, the shop of real13 stood in a frame nobody had checked): a level whose elevation is a default while its
    documents carry a mark is an RC6 finding (advisory), so a default never wins over a drawn mark in silence.
    (a) A level whose ``elevation_source`` is assumed (None, ``assumed_default``) whose plan's title prints a floor mark
    (``sheets.levels.title_elevations`` on the texts of its evidence; a floor a section gave counts only where the frame is known), and no
    ``elevation_inference`` of rule ``pitch_between_marks`` says it was placed by the measured storey height: major when the marks of the other storeys give the plans' frame (the median of mark less
    elevation over the storeys that took their title mark) and the elevation stands off the mark in that frame by more than
    ``STACK_TOL_M``, else minor (the frame is unknown, the mark is listed). (b) The floor marks of a level the storeys' order
    refused (``level_inference.level_marks_refused``), minor: the mark that lost and why."""
    from wenart.sheets import levels as _SL

    out = []
    levels = [lv for lv in building.get("levels") or [] if isinstance(lv, dict) and not lv.get("base_level_id")]

    def title_mark(lv):
        for e in lv.get("evidence") or []:
            el = _SL.title_elevations(e.get("text")) if isinstance(e, dict) and e.get("rule") == "title_keyword" else None
            if el is not None and abs(el[1] - el[0]) < 0.005:
                return float(el[0]), e.get("text")
        return None

    def elevation(lv):
        v = lv.get("elevation")
        v = v.get("value") if isinstance(v, dict) else v
        return float(v) if isinstance(v, (int, float)) else None

    shifts = sorted(tm[0] - elevation(lv) for lv in levels if lv.get("elevation_source") == "level_mark"
                    and lv.get("elevation_rule") == "plan_title_marks" and elevation(lv) is not None
                    for tm in [title_mark(lv)] if tm is not None)
    frame = shifts[len(shifts) // 2] if shifts else None
    for lv in levels:
        src = lv.get("elevation_source")
        if elevation(lv) is None or (src not in (None, "assumed_default", "assumed") and not (src == "section" and frame is not None)):
            continue                     # a section's floor is a candidate only where the plans' frame is known (then a mark off it is a disagreement)
        tm = title_mark(lv)
        if tm is None:
            continue
        mark, text = tm
        expected = None if frame is None else mark - frame
        off = None if expected is None else elevation(lv) - expected
        inf = lv.get("elevation_inference")
        placed = isinstance(inf, dict) and inf.get("rule") == "pitch_between_marks"      # a pitch of the sections' blocks is no placing by the marks
        if placed and (off is None or abs(off) <= STACK_TOL_M):
            continue                     # placed by the storey height the marks measure (listed as inferred), and it agrees
        if off is not None and abs(off) <= STACK_TOL_M:
            continue                     # the default happens to agree with the mark
        major = off is not None
        out.append(_finding("RC6", "major" if major else "minor", lv.get("id"),
                            f"level {lv.get('id')}: its elevation {elevation(lv):+.2f} m is a default ({lv.get('elevation_source') or 'none'}) "
                            f"while its plan's title prints the floor mark {mark:+.2f} ('{str(text)[:60]}')"
                            + (f"; in the plans' frame ({frame:+.2f} m) that is {expected:+.2f} m, {off:+.2f} m off" if major
                               else " (no other storey gives the plans' frame)"),
                            claim="level_elevation_default", element_ids=[lv.get("id")]))
    for r in (building.get("level_inference") or {}).get("level_marks_refused") or []:
        out.append(_finding("RC6", "minor", r.get("level_id"),
                            f"level {r.get('level_id')}: the floor mark(s) {', '.join(r.get('mark_ids') or [])} read "
                            f"{float(r.get('value')):+.2f} m, the elevation {float(r.get('elevation')):+.2f} m is kept: {r.get('reason')}",
                            claim="level_mark_refused", element_ids=[r.get("level_id")] + list(r.get("mark_ids") or [])))
    return out


def _apply(tf, p):
    return (tf[0] * p[0] + tf[1] * p[1] + tf[2], tf[3] * p[0] + tf[4] * p[1] + tf[5])


def stage_failed_findings(building: dict) -> list:
    """4 Dec 2026 (robustness round R1, ``wenart.robust.run_stage``): every optional inference stage that failed and was
    left out (``level_inference.stage_failed``, ``stage_failed``) is an RC6 finding (major): the stage, the error class,
    the level."""
    out = []
    for e in list((building.get("level_inference") or {}).get("stage_failed") or []) + \
            list(building.get("stage_failed") or []):
        if isinstance(e, dict):
            out.append(_finding("RC6", "major", e.get("level_id"),
                                f"stage {e.get('stage')} failed ({e.get('error')}: {str(e.get('message') or '')[:160]}):"
                                f" its items are left out, the levels keep their walls, rooms and openings (stage_failed)",
                                stage_failed=e.get("stage"), error=e.get("error")))
    return out


def outline_reduction_findings(building: dict) -> list:
    """14 Dec 2026 (round D2, ``wenart.robust.reduce_room``): a room outline that was not one valid polygon and was reduced to
    its largest part (``outline_reductions``). A second part over the suspect share, kept as a second room labelled
    inferred ("part of <room> read as one room"), is an RC6 major finding: the reading took two rooms for one; a part
    dropped (over the sliver area, under the share) is minor; a sliver is not a finding (it is in the report). The pod is
    never stopped by it."""
    from wenart.schema.contracts import check_outline_row

    out = []
    for i, x in enumerate(building.get("outline_reductions") or []):
        bad = check_outline_row(x, f"outline_reductions/{i}")      # a row a later stage reads is valid, else it is a finding
        if bad:
            out.append(_finding("RC6", "major", x.get("level_id") if isinstance(x, dict) else None,
                                "a room-outline reduction record is malformed and is not read: " + "; ".join(bad)[:300],
                                claim="outline_reductions_invalid"))
            continue
        if x.get("part_of"):
            continue                          # the second room's own entry repeats its room's
        if x.get("level") == "split":
            second = ", ".join(x.get("second_rooms") or [])
            out.append(_finding("RC6", "major", x.get("level_id"),
                                f"room {x.get('room_id')} was read as one outline of several parts "
                                f"({', '.join(f'{a:.2f}' for a in x.get('parts_m2') or [])} m2): the largest part stays the "
                                f"room, the other part(s) are kept as {second or 'a second room'} labelled inferred "
                                f"({x.get('where')}); two rooms read as one? (a reading to review)"
                                + (f"; {_RB.stranded_text(x)}" if x.get("in_dropped_part") else ""),
                                claim="outline_split",         # what the finding is (its kind: packet identity, ``reading_agent.draft``)
                                element_ids=[x.get("room_id")] + list(x.get("second_rooms") or [])))
        elif x.get("level") == "part":
            sizes = "; ".join(f"{d.get('area_m2', 0):.2f} m2, {d.get('width_m', 0):.2f} m wide" for d in x.get("dropped_parts") or [])
            out.append(_finding("RC6", "minor", x.get("level_id"),
                                f"room {x.get('room_id')}: a part of {x.get('dropped_m2', 0):.2f} m2 "
                                f"({100 * (x.get('dropped_share') or 0):.1f} % of its outline"
                                f"{'; ' + sizes if sizes else ''}) was dropped to keep one polygon, it is no room "
                                f"({x.get('where')})" + (f"; {_RB.stranded_text(x)}" if x.get("in_dropped_part") else ""),
                                claim="outline_part_dropped", element_ids=[x.get("room_id")]))
    return out


def wall_decision_findings(building: dict) -> list:
    """15 Dec 2026 (round R26-D, ``walls.rebuild_check``): a page whose near-axis walls were not rebuilt on their drawn angle because
    the rebuild would have lost drawn wall material (``levels[].wall_decisions``, ``kept`` false) is an RC6 minor finding: the page
    keeps its axis-only walls, the numbers and the reason are in the finding (pure)."""
    from wenart.schema.contracts import check_wall_decision_row

    out = []
    for lv in building.get("levels") or []:
        for i, x in enumerate((lv.get("wall_decisions") if isinstance(lv, dict) else None) or []):
            if check_wall_decision_row(x, f"{lv.get('id')}/wall_decisions/{i}") or x.get("kept"):
                continue
            out.append(_finding("RC6", "minor", lv.get("id"),
                                f"{x.get('near_axis_walls')} near-axis wall(s) of the page are not built on their drawn angle: "
                                f"{x.get('reason')}; the page keeps its axis-only walls (decided by code, rule {x.get('rule')})",
                                claim="angled_rebuild_refused", length_angled_m=x.get("length_angled_m"),
                                length_axis_m=x.get("length_axis_m"), faces_angled=x.get("faces_angled"),
                                faces_axis=x.get("faces_axis")))
    return out


def block_findings(building: dict) -> list:
    """13 Dec 2026 (structure round S1, ``wenart.sheets.blocks``): every plan of a block that is not built is an RC6 finding
    (major, never critical: the open point ``N1b:block`` asks the user which block to build), and every plan the evidence did not
    place in a block is a minor one (pure)."""
    rec = ((building.get("level_inference") or {}).get("storeys") or {}).get("blocks")
    if not isinstance(rec, dict):
        return []
    out = []
    for n in rec.get("not_built") or []:
        out.append(_finding("RC6", "major", None, f"plan {n.get('region')} ({n.get('level_id')} by the brief) is another block "
                            f"(block {n.get('block')}), not built: block {rec.get('built')} is built ({rec.get('built_reason')}); open "
                            f"point {(rec.get('open_point') or {}).get('key')}", region=n.get("region")))
    size_match = float((rec.get("params") or {}).get("size_match") or 0.10)
    for x in rec.get("plans") or []:
        if isinstance(x, dict) and (x.get("outside_built_share") or 0.0) > size_match:
            out.append(_finding("RC6", "minor", None, f"plan {x.get('region')} is shared by blocks {', '.join(x.get('shared') or [])}: "
                                f"{x.get('outside_built_reason')}; open point {(rec.get('open_point') or {}).get('key')}",
                                region=x.get("region")))
    rows = {x.get("region"): x for x in rec.get("plans") or [] if isinstance(x, dict)}
    for r in rec.get("undecided") or []:
        fit = rows.get(r, {})
        if fit.get("fits_built") is False:     # stacked into the built block without any evidence and its outline does not fit it
            what = (f"it is left out (not stacked into block {rec.get('built')}; its storey is the typical floor repeated)"
                    if fit.get("built") is False else f"it is stacked into block {rec.get('built')}")
            out.append(_finding("RC6", "major", None, f"plan {r}: no block title, area table or outline places it in a block and "
                                f"{what}; {fit.get('fit_reason')}; open point "
                                f"{(rec.get('open_point') or {}).get('key')}", region=r))
        else:
            out.append(_finding("RC6", "minor", None, f"plan {r}: no block title or area table places it in a block (kept, asked)",
                                region=r))
    return out


def drawn_for_inferred_ground(building: dict) -> dict:
    """``{inferred ground floor id: drawn storey id}`` (pure; 20 Nov 2026, pre-pod review R21-04 / R20-07): a ground
    floor the storey rule read from the typical plan (``ground_from_typical``; its level has ``storey_inference``) and
    the lowest storey of the same plan the documents draw (a copy without ``storey_inference``)."""
    st = (building.get("level_inference") or {}).get("storeys") or {}
    if not st.get("ground_from_typical"):
        return {}
    levels = {lv["id"]: lv for lv in building.get("levels") or []}
    out = {}
    for lv in levels.values():
        if lv.get("typical_of") or not lv.get("storey_inference"):
            continue
        drawn = sorted((x for x in levels.values() if x.get("typical_of") == lv["id"] and not x.get("storey_inference")),
                       key=lambda x: (x.get("order") or 0, x["id"]))
        if drawn:
            out[lv["id"]] = drawn[0]["id"]
    return out


def level_pages(building: dict, inferred_ground: bool = False) -> dict:
    """``{level_id: {"region", "file", "tf"}}`` of the levels read from a CAD region (the page transform the model
    used); a typical floor's copies are left out (their plan is the typical floor's). 20 Nov 2026 (pre-pod review
    R21-04 / R20-07): a ground floor inferred from the typical plan is left out and the drawn storey of that plan is
    checked in its place; ``inferred_ground`` keeps it too, marked ``inferred_ground`` (its own sheet, not checked)."""
    levels = {lv["id"]: lv for lv in building.get("levels") or []}
    swap = drawn_for_inferred_ground(building)
    drawn = set(swap.values())
    out = {}
    for doc in building.get("documents") or []:
        for pg in doc.get("pages") or []:
            lid, tf = pg.get("level_id"), pg.get("transform_to_building")
            if not lid or not tf or lid in out:
                continue
            if (levels.get(lid) or {}).get("typical_of") and lid not in drawn:
                continue
            if lid in swap and not inferred_ground:
                continue
            out[lid] = {"region": pg.get("region_id"), "file": doc.get("file"), "tf": tf}
            if pg.get("mirrored"):              # round R6 (cause 1): the record carries its frame (the ingest mirrored this page before it read it)
                out[lid]["mirrored"] = pg["mirrored"]
            if lid in swap:
                out[lid]["inferred_ground"] = True
    return out


def source_dxf(out_dir: Path, file_rel: Optional[str]) -> Optional[Path]:
    """The converted DXF of a CAD document in the pipeline output (``converted/<stem>.dxf``), else the DXF itself.

    6 Nov 2026 (found by the out-of-sample calibration of RC14): a project drawn in DXF has no ``converted/`` copy, and
    this returned None for it, so every check that reads the drawing (RC2 stacking, RC4/RC5 walls, RC14's text rules)
    was silent on DXF projects. Now the project's own DXF is used: ``file_rel`` is relative to the project folder,
    found from ``building.json``'s project id under ``projects/`` (or ``file_rel`` itself when it exists)."""
    if not file_rel:
        return None
    stem = Path(file_rel).stem
    cand = Path(out_dir) / "converted" / f"{stem}.dxf"
    if cand.is_file():
        return cand
    if Path(file_rel).suffix.lower() != ".dxf":
        return None
    own = Path(file_rel)
    if own.is_absolute() and own.is_file():
        return own
    try:
        building = json.loads((Path(out_dir) / "building.json").read_text(encoding="utf-8"))
        project = (building.get("project") or {}).get("id")
        folder = (building.get("project") or {}).get("source_folder")
    except (OSError, ValueError):
        project = folder = None
    if project:
        cand = Path(__file__).resolve().parents[2] / "projects" / project / file_rel
        if cand.is_file():
            return cand
    if folder:
        # 21 Nov 2026 (dataset bench: the drawing checks were silent on every project outside projects/, so no angled
        # wall built in steps was named): the project's own source folder as the reading recorded it
        cand = Path(folder) / file_rel
        if cand.is_file():
            return cand
    return None


def read_level_page(out_dir: Path, sheets: dict, page: dict):
    """The generic page of a level's region (the strokes and texts, source units), or None."""
    from wenart.ingest import dxf_generic
    from wenart.ingest.generic import stroke_roles as SR   # round A: the reading's pseudo-layers, the same pass

    regions = {r["id"]: r for r in sheets.get("regions") or []}
    reg = regions.get(page.get("region"))
    dxf = source_dxf(out_dir, page.get("file"))
    if dxf is None:
        return None
    # round R6 (cause 1): the page record's transform maps the page as the ingest read it; a storey the ingest mirrored (``mirrored``) is read
    # mirrored here too, in every process (a page's strokes are no longer shared with the page cache once mirrored: ``page_mirror.mirror_page``)
    from wenart.ingest.generic import page_mirror as PMR

    def as_read(gp):
        return PMR.as_built(gp, page.get("mirrored"))

    if reg is None:
        # a document of one plan (no multi-plan sheet): the whole drawing, at the page transform's scale
        if page.get("region"):
            return None
        tf = page.get("tf") or [1.0, 0, 0, 0, 1.0, 0]
        return as_read(SR.read_like_reading(dxf_generic.read_page(str(dxf), page["file"],
                                                                  units_to_m_override=math.hypot(tf[0], tf[3]))))
    return as_read(SR.read_like_reading(dxf_generic.read_page(str(dxf), page["file"], region_box=tuple(reg["box"]),
                                                              units_to_m_override=reg.get("metres_per_unit"))))


# ---------------------------------------------------------------------------------------------------- anchors (RC2)
def page_axes(page, tf) -> dict:
    """``{label: ("v", x) | ("h", y)}`` in building metres: the labelled bubbles of the axis grid (two of a label
    along one line)."""
    from wenart.ingest.generic import axes as AX

    bub = AX.bubbles(page.strokes, page.texts)
    if not bub:
        return {}
    pts: dict = {}
    for t in page.texts:
        label = " ".join(str(t.text or "").upper().split())
        if not AX.GRID_LABEL_RE.match(label):
            continue
        c = ((t.box[0] + t.box[2]) / 2.0, (t.box[1] + t.box[3]) / 2.0)
        for cx, cy, r in bub:
            if math.dist(c, (cx, cy)) <= 0.6 * r:
                pts.setdefault(label, []).append(_apply(tf, (cx, cy)))
                break
    out = {}
    for label, ps in pts.items():
        if len(ps) < 2:
            continue
        xs, ys = [p[0] for p in ps], [p[1] for p in ps]
        if max(xs) - min(xs) <= 0.10 and max(ys) - min(ys) >= 3.0:
            out[label] = ("v", sum(xs) / len(xs))
        elif max(ys) - min(ys) <= 0.10 and max(xs) - min(xs) >= 3.0:
            out[label] = ("h", sum(ys) / len(ys))
    return out


# 3 Nov 2026 (real07: the WCs and basins of two different floors, on 'S-TEF' and 'TEFRIŞ', made the upper floor
# "5.67 m off" though its outline lies exactly on the ground floor's): arcs on these layers move from floor to floor
NOT_ANCHOR_ROLES = ("furniture", "sanitary", "finish", "dimension", "text", "hatch", "site", "door", "window", "glass")


def page_stairs(page, tf) -> list:
    """``[((x, y), radii)]`` in building metres: sets of concentric arcs (a spiral stair's eye, a newel) with at
    least three radii; arcs on a layer whose name means furniture, sanitary ware, a finish, a door or a window
    (``NOT_ANCHOR_ROLES``) are no anchors."""
    from wenart.ingest.generic import layer_names as LN

    s = math.hypot(tf[0], tf[3])
    groups: dict = {}
    for st in page.strokes:
        arc = getattr(st, "arc", None)
        if not arc or LN.layer_role(getattr(st, "layer", None)) in NOT_ANCHOR_ROLES:
            continue
        r = float(arc["radius"]) * s
        if not (0.05 <= r <= 1.5):
            continue
        c = _apply(tf, arc["center"])
        key = (round(c[0], 2), round(c[1], 2))
        g = groups.setdefault(key, {"radii": set(), "pts": []})
        g["radii"].add(round(r, 2))
        g["pts"].append(c)
    return [((sum(p[0] for p in g["pts"]) / len(g["pts"]), sum(p[1] for p in g["pts"]) / len(g["pts"])), g["radii"])
            for g in groups.values() if len(g["radii"]) >= 3]


def page_stair_lines(page, tf):
    """The line segments on the stair layers (``layer_names`` role ``stair``) in building metres (an ``(m, 2, 2)``
    array)."""
    import numpy as np

    from wenart.ingest.generic import layer_names as LN

    out = []
    for st in page.strokes:
        if LN.layer_role(getattr(st, "layer", None)) != "stair":
            continue
        pts = [_apply(tf, p) for p in getattr(st, "pts", []) or []]
        out += [(a, b) for a, b in zip(pts[:-1], pts[1:])]
    return np.array(out, dtype=float).reshape(-1, 2, 2)


def stair_line_gap(lines, other) -> Optional[float]:
    """3 Nov 2026 (real09: the attic's three stairs on 'merdiven' lay 3.70 m off the duplex floor's): how far a level's
    stair-layer lines (segments) lie from the same stairs on the level next to it (``register.stair_layer_fit``: a clear
    fit of at least half of them), None without a clear fit."""
    from wenart.sheets import register as RG

    if lines is None or other is None or not len(lines) or not len(other):
        return None
    fit = RG.stair_layer_fit(other, RG.sample_segments(lines))
    if fit is None or fit["share"] < RG.STAIR_LAYER_SHARE or fit["second"] >= RG.STAIR_LAYER_UNIQUE:
        return None
    return math.hypot(*fit["shift"])


def stacking(anchors: dict, reference: str, orders: Optional[dict] = None) -> list:
    """RC2 findings: each level's axes and stairs against the reference level's, and its stair-layer lines against
    the level's next to it (below, else above; ``orders``: ``{level: order}``) (``anchors``: ``{level: {"axes",
    "stairs", "stair_lines"}}``)."""
    out = []
    ref = anchors.get(reference) or {}
    orders = orders or {}
    by_order = {o: lid for lid, o in orders.items() if lid in anchors}
    ref_order = orders.get(reference)
    for lid, a in anchors.items():
        if lid == reference:
            continue
        gaps = []
        lo = orders.get(lid)
        if lo is not None and ref_order is not None and lo != ref_order:
            nxt = by_order.get(lo - 1 if lo > ref_order else lo + 1)   # the level next to it, toward the reference
            if nxt is not None:
                g = stair_line_gap(a.get("stair_lines"), (anchors.get(nxt) or {}).get("stair_lines"))
                if g is not None:
                    gaps.append((g, f"the stair lines on {nxt}"))
        by_dir: dict = {}
        for label, (o, c) in (a.get("axes") or {}).items():
            ro = (ref.get("axes") or {}).get(label)
            if ro and ro[0] == o:
                gaps.append((abs(c - ro[1]), f"axis {label}"))
                by_dir.setdefault(o, []).append(abs(c - ro[1]))
        # each arc set against the nearest set of the same radii on the reference (fixtures repeat their arcs)
        for c0, r0 in a.get("stairs") or []:
            near = [math.dist(c0, c1) for c1, r1 in ref.get("stairs") or [] if len(r0 & r1) >= 3]
            if near:
                gaps.append((min(near), "the arc sets (stair, fixtures)"))
        if not gaps:
            continue
        ds = sorted(g[0] for g in gaps)
        typical = ds[len(ds) // 2]                       # the median: one moved fixture does not move the level
        # 19 Nov 2026 (review A3, OA3-10 (b): real13 L-2 lay 1.32 m off in y while its x axes matched, and the pooled
        # median said nothing): the axes of each direction (two or more) apart, their lower median, the larger counts
        for vals in by_dir.values():
            if len(vals) >= 2:
                typical = max(typical, sorted(vals)[(len(vals) - 1) // 2])
        if typical > STACK_TOL_M:
            sev = "critical" if typical > STACK_CRITICAL_M else "major"
            axis_off = [g for g in gaps if g[1].startswith("axis") and g[0] > STACK_TOL_M]
            lines = [g for g in gaps if g[1].startswith("the stair lines")]
            out.append(_finding("RC2", sev, lid, f"{lid} does not stack on {reference}: its anchors are {typical:.2f} m "
                                f"off (median of {len(gaps)}: {len(axis_off)} axes, "
                                f"{sum(1 for g in gaps if g[1].startswith('the arc sets'))} arc sets"
                                + (f", {lines[0][1]} {lines[0][0]:.2f} m" if lines else "") + ")",
                                offset_m=round(typical, 3)))
    return out


def _stair_cores(building: dict, lid: str) -> list:
    """The stair cores of a level, shapely outlines in building metres: its stair rooms (``sense.sense_type``), else its stair pieces."""
    from wenart.reading_check import sense as S

    rooms = [p for r in building.get("rooms") or [] if r.get("level_id") == lid and S.sense_type(r) == "stair"
             for p in [S._poly(r.get("polygon"))] if p is not None]
    if rooms:
        return rooms
    return [p for f in building.get("furniture") or [] if f.get("level_id") == lid and f.get("type") == "stair"
            for p in [S._footprint(f)] if p is not None]


def pinned_levels(building: dict, sheets: dict, pages: dict) -> dict:
    """Round R8 (cause 4): ``{level: how}`` of the levels whose frame the reasoning reader's pin set: the page record says the ingest mirrored it
    (``mirrored``) or its region's registration method is ``agent_anchor``."""
    regions = {r.get("id"): r for r in (sheets or {}).get("regions") or []}
    out = {}
    for lid, pg in pages.items():
        reg = (regions.get(pg.get("region")) or {}).get("registration") or {}
        if pg.get("mirrored") or reg.get("method") == "agent_anchor":
            how = []
            if reg.get("method") == "agent_anchor":
                how.append("placed by the reader's stacking anchor")
            if pg.get("mirrored"):
                how.append(f"the drawing mirrored in {pg['mirrored']}")
            if reg.get("pre_pin_rotation_deg") not in (None, 0, 0.0):
                how.append(f"registered turned {float(reg['pre_pin_rotation_deg']):.0f} degrees before the pin")
            out[lid] = ", ".join(how)
    return out


def _core_overlap(a, b) -> float:
    """The share of the smaller of two cores (shapely) that lies over the other: 1.0 for one over the other, 0.0 for two apart."""
    small = min(a.area, b.area)
    return float(a.intersection(b).area / small) if small > 0 else 0.0


def core_stacking(building: dict, pinned: dict) -> list:
    """Round R8 (cause 4): RC2 for a storey the reader's pin placed. The anchors RC2 reads from the drawing (axes, arc sets, stair lines) are
    silent on a storey whose drawing was laid on the building turned half a circle or mirrored: nothing there fits a level's anchors in either
    frame. The stair cores of the MODEL do not need them: a storey's stair core (its stair rooms, else its stair pieces) lies over the core of the
    storey below it (the outlines overlap by ``STACK_CORE_OVERLAP`` of the smaller, a stair room differs in size from floor to floor, so a distance
    to its outline would say nothing for a room 5 m wide). A pinned storey whose core lies elsewhere is reported (major: a hypothesis of the
    reader's pin, not a measured fact) with the distance of the two cores' centres, which must exceed ``STACK_TOL_M``; the message says which frame
    would stack it: the storey turned 180 degrees about its own plan centre, or mirrored about the vertical or horizontal axis through it (the
    inverse of what the pin did)."""
    from shapely import affinity
    from shapely.ops import unary_union

    from wenart.reading_check import sense as S

    base = sorted((lv for lv in building.get("levels") or [] if not lv.get("base_level_id")), key=lambda lv: (lv.get("order") or 0, lv["id"]))
    out = []
    for lid, how in pinned.items():
        me = next((lv for lv in base if lv["id"] == lid), None)
        if me is None:
            continue
        mine = _stair_cores(building, lid)
        below = next(((lv["id"], c) for lv in reversed(base) if (lv.get("order") or 0) < (me.get("order") or 0)
                      for c in [_stair_cores(building, lv["id"])] if c), None)
        if not mine or below is None:
            continue
        under_id, under = below
        core, ref = unary_union(mine), unary_union(under)
        gap = float(core.centroid.distance(ref.centroid))
        if _core_overlap(core, ref) >= STACK_CORE_OVERLAP or gap <= STACK_TOL_M:
            continue
        rooms = [p for r in building.get("rooms") or [] if r.get("level_id") == lid for p in [S._poly(r.get("polygon"))] if p is not None]
        centre = unary_union(rooms).centroid if rooms else core.centroid
        cands = {"turned 180 degrees": affinity.rotate(core, 180.0, origin=(centre.x, centre.y)),
                 "mirrored about the vertical axis": affinity.scale(core, xfact=-1.0, yfact=1.0, origin=(centre.x, centre.y)),
                 "mirrored about the horizontal axis": affinity.scale(core, xfact=1.0, yfact=-1.0, origin=(centre.x, centre.y))}
        shares = {k: round(_core_overlap(v, ref), 3) for k, v in cands.items()}
        best = max(shares, key=shares.get)
        stacks = [k for k, v in shares.items() if v >= STACK_CORE_OVERLAP]
        out.append(_finding("RC2", "major", lid,
                            f"{lid} does not stack on {under_id}: its stair core lies {gap:.2f} m from the core of {under_id} (their outlines overlap "
                            f"{_core_overlap(core, ref):.0%}) in the frame its pin gave it ({how}); about its own plan centre it would overlap "
                            + ", ".join(f"{v:.0%} {k}" for k, v in shares.items())
                            + (f" (the frame '{best}' stacks it)" if stacks else " (no frame of these stacks it)"),
                            offset_m=round(gap, 3), claim="pinned_core", candidates=shares, pinned=how))
    return out


# ------------------------------------------------------------------------------------------------- areas (RC3)
def _runs(texts) -> list:
    """The page's texts as generic ``TextRun``s (a test's plain objects too)."""
    from wenart.ingest.generic.model import TextRun

    out = []
    for k, t in enumerate(texts):
        if isinstance(t, TextRun):
            out.append(t)
        elif getattr(t, "text", None) and getattr(t, "box", None):
            b = tuple(t.box)
            out.append(TextRun(id=str(getattr(t, "id", k)), text=str(t.text), box=b,
                               height=float(getattr(t, "height", None) or (b[3] - b[1]) or 1e-3),
                               rotation_deg=float(getattr(t, "rotation_deg", 0.0) or 0.0)))
    return out


SITE_AREA_TEXT_TOL = 0.01   # review of 10 Dec 2026 (pass 2): an area text agrees with a site area's stated area within this share (and 0.01 m2)
SITE_TEXT_REACH_M = 1.0     # review of 10 Dec 2026 (round R3, M5): an area text this close to a drawn outdoor space's own text anchor is that space's


def _site_area_text(site_areas, area: float, p) -> bool:
    """Whether the printed ``area`` at ``p`` (building metres) is the area text of a drawn outdoor space of the level: a site area that
    states that area (``stated_area_m2``) with its text anchor within ``SITE_TEXT_REACH_M`` of ``p``."""
    return any(a.get("anchor") and a.get("stated_area_m2") and abs(float(a["stated_area_m2"]) - float(area)) <= SITE_AREA_TEXT_TOL * max(float(area), 1.0)
               and math.hypot(float(a["anchor"][0]) - p[0], float(a["anchor"][1]) - p[1]) <= SITE_TEXT_REACH_M for a in site_areas or ())


def area_findings(page, tf, rooms: list, level: str, furniture: list = (), site_areas: list = ()) -> list:
    """RC3: the printed areas of the labelled spaces in a model room against its area. 2 Nov 2026 (real03): the areas
    are read with their labels (``labels.merge_label_blocks``) and summed per room: an open-plan room that joins two
    labelled spaces (``YAŞAMA 16.68`` + ``GİRİŞ HOLÜ 2.16`` + ``HOL 3.85``) matches their sum; area-summary notes
    (``Net Alan = 54.20 m2``) are no space. A room of several labelled spaces where one has no printed area cannot be
    summed: a minor finding names them. An area text with no name above it counts for the room it stands in.

    19 Nov 2026 (review A3, OA3-14: real15's 'Giriş Holü' 12.10 m2 against 17.5 m2 with its 5.80 m2 stair was a major
    while the reading's own area check took it as within tolerance): the printed area is compared with the room's area
    and with that less its drawn stairs (``pipeline.stair_area``, Milestone 11 decision D4), the closer one counts.

    Review of 10 Dec 2026 (round R3, M5; real13's roof terrace): the area text of a drawn outdoor space (a terrace or balcony the site records
    with its ``stated_area_m2``) is that space's, not that of the room an inferred floor makes under it (a room the plan draws no text for: the
    roof terrace's floor, the slab less the rooms): such a text is not compared with an inferred room, however the levels are registered."""
    from shapely.geometry import Point, Polygon

    from wenart.ingest.generic import labels as LB

    polys = [(r, Polygon(r["polygon"])) for r in rooms if r.get("polygon") and len(r["polygon"]) >= 3]
    runs = _runs(page.texts)
    try:
        blocks = LB.merge_label_blocks(runs)
    except Exception:  # noqa: BLE001 - texts the label reader cannot take: the loose area texts only
        blocks = []
    in_block = {id(r) for b in blocks for r in b.runs}
    from wenart.ingest import label_rooms as LRM

    spaces = [(b.name, b.area_m2, b.anchor) for b in blocks if not b.exterior and not LRM.is_part_label(b.name)]   # S10: 'ASMA BACA' (a flue) is no space of a room
    for t in runs:
        m = AREA_RE.search(t.text)
        if m and id(t) not in in_block and not LB.is_annotation(t.text):
            spaces.append((None, float(m.group(1).replace(",", ".")), ((t.box[0] + t.box[2]) / 2.0,
                                                                        (t.box[1] + t.box[3]) / 2.0)))
    per_room: dict = {}
    for name, area, anchor in spaces:
        p = _apply(tf, anchor)
        room = next((r for r, poly in polys if poly.contains(Point(p))), None)
        if room is not None and area and room.get("inferred") and not room.get("label_raw") and _site_area_text(site_areas, area, p):
            continue
        if room is not None:
            per_room.setdefault(room["id"], (room, []))[1].append((name, area, p))
    out = []
    for rid, (room, items) in per_room.items():
        named = [(n, a) for n, a, _ in items if n]
        with_area = [(n, a, p) for n, a, p in items if a]
        if not with_area:
            continue
        model = float(room.get("area_computed") or Polygon(room["polygon"]).area)
        label = room.get("label") or rid
        if len(named) > 1 and any(a is None for _, a in named):
            out.append(_finding("RC3", "minor", level, f"{label} ({rid}) joins {len(named)} labelled spaces ("
                                + ", ".join(f"{n} {a:.2f} m2" if a else f"{n} (no area)" for n, a in named)
                                + f"): the model has {model:.1f} m2", room_id=rid, model_m2=round(model, 2),
                                spaces=[n for n, _ in named]))
            continue
        drawn = sum(a for _, a, _ in with_area)
        stairs = [f for f in furniture or () if f.get("room_id") == rid and f.get("type") == "stair"]
        if stairs:
            from wenart.ingest.generic import topology as TP

            less = model - TP.stair_fill(room["polygon"], stairs) * Polygon(room["polygon"]).area
            if abs(less - drawn) < abs(model - drawn):
                model = less
        if abs(model - drawn) > max(AREA_TOL_SHARE * drawn, AREA_TOL_M2):
            parts = " + ".join(f"{n or 'area'} {a:.2f}" for n, a, _ in with_area)
            at = with_area[0][2]
            out.append(_finding("RC3", "major", level, f"{label} ({rid}): the drawing says "
                                + (f"{parts} = {drawn:.2f}" if len(with_area) > 1 else f"{drawn:.2f}")
                                + f" m2, the model has {model:.1f} m2", room_id=rid, drawn_m2=round(drawn, 2),
                                model_m2=round(model, 2), at=[round(at[0], 2), round(at[1], 2)],
                                spaces=[n for n, _, _ in with_area]))
    return out


def label_no_room_findings(page, tf, rooms: list, walls: list, level: str) -> list:
    """RC3 ``label_no_room`` (round S10, 14 Dec 2026; real13's 'DÜKKAN 127.00 m2' on a floor the model built only the core of): a room label of the
    drawing that lies in no room of the model and inside the outline the walls and rooms of the level make is a finding, major when the drawing writes an
    area with it, minor when it does not. The label is a room's (``label_rooms.is_room_label``: no entrance, flue, canopy or outdoor label). A label
    outside the outline is the place checks' (RC7), not this one. The completion that builds it is ``wenart.ingest.label_rooms.complete_labels``;
    what it built is a room, so the finding is gone when it ran."""
    import math as _m

    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import unary_union

    from wenart.ingest import label_rooms as LRM
    from wenart.ingest.generic import labels as LB

    polys = [Polygon(r["polygon"]).buffer(0) for r in rooms if r.get("polygon") and len(r["polygon"]) >= 3]
    runs = _runs(page.texts)
    try:
        blocks = LB.merge_label_blocks(runs)
    except Exception:  # noqa: BLE001 - texts the label reader cannot take: no labelled area to compare
        return []
    solid = [g for g in polys if not g.is_empty]
    solid += [LineString([tuple(w["start"][:2]), tuple(w["end"][:2])]).buffer(float(w.get("thickness") or 0.2) / 2.0)
              for w in walls if w.get("start") and w.get("end")]
    if not solid:
        return []
    union = unary_union(solid)
    filled = unary_union([Polygon(g.exterior) for g in getattr(union, "geoms", [union]) if g.geom_type == "Polygon"])
    out = []
    for b in blocks:
        if b.exterior or not LRM.is_room_label(b.name):
            continue
        p = _apply(tf, b.anchor)
        pt = Point(p)
        if any(g.contains(pt) for g in polys) or not filled.contains(pt):
            continue
        area = float(b.area_m2) if b.area_m2 else None
        out.append(_finding("RC3", "major" if area else "minor", level,
                            f"{b.name}" + (f" {area:.2f} m2" if area else "") + f": the drawing labels this floor area but no room of the model covers it "
                            f"(the walls and rooms of {level} close round the label at ({p[0]:.2f}, {p[1]:.2f}) m): a labelled area is a room",
                            kind="label_no_room", room_label=b.name, drawn_m2=round(area, 2) if area else None, at=[round(p[0], 2), round(p[1], 2)]))
    return out


# ------------------------------------------------------------------------------------------------- walls (RC4, RC5)
STOREY_UNDER = 0.9            # 20 Nov 2026: a room under this share of its area text is far under it ...
STOREY_UNDER_SHARE = 1.0 / 3.0  # ... and this share of a storey's labelled rooms (at least STOREY_ROOMS_MIN) so
STOREY_ROOMS_MIN = 4
STOREY_MATCH = 0.03           # the same room (label and area text) within this of its text on another storey matches
GROSS_MATCH = 0.05            # rooms grown by half their walls within this of their texts: the texts are gross areas
THICK_WALL_M = 0.30           # a storey's median wall this thick or more is read thick


def outdoor_space_lines(building: dict) -> list:
    """28 Nov 2026 (audit fix round 5a fix-up, ENTRANCES-14; round 5b2, SLABSOUT2-9): the RC17 lines (advisory, info)
    of the outdoor spaces' R16 findings and refusals, the finding an unreached finding covers and the upper-reach
    verdict (pure)."""
    structural = []
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    for s in list(site.get("outdoor_spaces") or []) + list(site.get("outdoor_spaces_refused") or []):
        why = (s.get("finding") or s.get("refused") or {}) if isinstance(s, dict) else {}
        # 28 Nov 2026 (round 5b2, SLABSOUT2-9): the finding an unreached finding covers (``base``) and the upper-reach
        # verdict (a cut, a cantilever kept) get their own lines
        whys = [why] if isinstance(why, dict) and why.get("reason") else []
        if isinstance(why, dict) and isinstance(why.get("base"), dict) and why["base"].get("reason"):
            whys.append(why["base"])
        up = s.get("upper_support") if isinstance(s, dict) else None
        if isinstance(up, dict) and up.get("reason") and all(up["reason"] not in str(w.get("reason")) for w in whys):
            whys.append({"rule": up.get("rule"), "reason": f"upper reach ({up.get('action')}): {up['reason']}"})
        for w in whys:
            structural.append({"check": "RC17", "name": "outdoor space (R16)", "rule": w.get("rule"),
                               "severity": "info", "level_id": s.get("level_id"),
                               "message": f"outdoor space {s.get('id') or s.get('area_id')} ({s.get('label')})"
                                          f"{' not built' if s.get('refused') else ''}: {w['reason']}",
                               "element_ids": [x for x in (s.get("id"), w.get("probable_door")) if x],
                               "advisory": True})
    # round S15 (17 Dec 2026): a built outdoor space off the area its plan prints by more than ``outdoor_area_tol`` (``outdoor.area_findings``)
    from wenart.levels import outdoor as OD

    for f in OD.area_findings(list(site.get("outdoor_spaces") or [])):
        structural.append({"check": "RC17", "name": "outdoor area", "rule": f["rule"], "severity": "major", "level_id": f["level_id"],
                           "message": f"outdoor space {f['id']} ({f['label']}): {f['reason']}",
                           "element_ids": [f["id"]], "advisory": False})
    return structural


def storey_area_causes(building: dict) -> list:
    """20 Nov 2026 (pre-pod check: real21's ground floor rooms sat 15-25 % under their area texts while the drawn
    storeys above matched them): RC3 per storey whose labelled rooms are far under their area texts (``STOREY_UNDER``,
    for ``STOREY_UNDER_SHARE`` of at least ``STOREY_ROOMS_MIN`` rooms), naming the causes it measures: the same rooms on
    another storey match their texts (this storey's rooms are cut: a storey built to another footprint, or split);
    the rooms grown by half their walls match (the texts are gross areas, wall halves included: the walls stay); the
    storey's walls are read thick (``THICK_WALL_M``). Minor (pure)."""
    import statistics

    from shapely.geometry import Polygon

    rows: dict = {}
    for r in building.get("rooms") or []:
        a = r.get("area_label")
        if not isinstance(a, (int, float)) or a <= 0 or len(r.get("polygon") or []) < 3:
            continue
        p = Polygon([tuple(q[:2]) for q in r["polygon"]]).buffer(0)
        if not p.is_empty:
            rows.setdefault(r["level_id"], []).append((r, p, float(a)))
    out = []
    for lid, rs in rows.items():
        under = [x for x in rs if x[1].area < STOREY_UNDER * x[2]]
        if len(rs) < STOREY_ROOMS_MIN or len(under) < STOREY_UNDER_SHARE * len(rs):
            continue
        causes = []
        same = []
        for r, p, a in under:
            for olid, ors in rows.items():
                if olid != lid and any(str(o.get("label")) == str(r.get("label")) and abs(oa - a) <= 0.01
                                       and abs(op.area / oa - 1.0) <= STOREY_MATCH for o, op, oa in ors):
                    same.append(olid)
                    break
        if same and len(same) >= len(under) / 2.0:
            causes.append(f"the same rooms on {', '.join(sorted(set(same)))} match their texts: this storey's rooms are "
                          f"cut (a storey built to another footprint, or rooms split)")
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")]
        t = statistics.median(float(w.get("thickness") or 0.0) for w in walls) if walls else 0.0
        if t > 0 and sum(1 for r, p, a in under if abs(p.buffer(t / 2.0, join_style=2).area / a - 1.0) <= GROSS_MATCH) \
                >= len(under) / 2.0:
            causes.append(f"grown by half their walls ({t / 2.0:.2f} m) the rooms match: the area texts are gross areas "
                          f"(wall halves included), the walls stay")
        if t >= THICK_WALL_M:
            causes.append(f"the storey's walls are read thick (median {t:.2f} m)")
        out.append(_finding("RC3", "minor", lid,
                            f"{lid}: {len(under)} of {len(rs)} labelled rooms are under {STOREY_UNDER:.0%} of their "
                            f"area texts: " + ("; ".join(causes) if causes else "no cause found (check the walls' "
                                                                                 "faces against the drawing)"),
                            causes=causes, rooms=[r["id"] for r, _p, _a in under]))
    return out


AGENT_EVIDENCE_PREFIX = "reading_agent"    # the ``rule`` of the evidence of a record the reasoning reader's decision built


def model_wall_layers(walls: list) -> set:
    """The layers the reading took a level's walls from (their evidence), upper case.

    Round R4 (cause 1): a wall the reasoning reader built from a line set or a picture box names the layer of THAT line, which
    says nothing about the layer (a door layer's shop front is one wall, not a vote that the door layer draws walls). Counting its
    layer here made every other stroke of a door or window layer a "drawn wall face" and opened RC4 on every level the reader
    added a wall to (real13 L0..L3: 8 m to 25 m of "faces the model does not build"). The wall itself stays covered: its band is in
    ``wall_findings``' ``model`` like any wall's."""
    out = set()
    for w in walls:
        for ev in w.get("evidence") or []:
            if isinstance(ev, dict) and ev.get("layer") and not str(ev.get("rule") or "").startswith(AGENT_EVIDENCE_PREFIX):
                out.add(str(ev["layer"]).upper())
    return out


def entity_ids(text: str) -> list:
    from wenart.read_bakeoff.render import entity_ids as _ids

    return _ids(text)


def cited_segments(page, tf, walls: list) -> dict:
    """The strokes (building metres) a wall of the reasoning reader was built from, by wall id: its evidence names the drawn lines
    (``entity``: ids joined by ``+``). RC5 asks whether a wall lies on drawn lines; a wall the reader built from lines of a door or window
    layer lies on exactly those, and they are no vote that the layer draws walls (round R4, cause 1), so RC5 measures such a wall
    against the lines it cites as well as against the wall layers' (pure). ``{wall id: [(a, b), ...]}``."""
    want = {}
    for w in walls:
        for ev in w.get("evidence") or []:
            if isinstance(ev, dict) and str(ev.get("rule") or "").startswith(AGENT_EVIDENCE_PREFIX) and ev.get("entity"):
                want.setdefault(w.get("id"), set()).update(entity_ids(str(ev["entity"])))
    if not want:
        return {}
    by_id = {str(st.id).upper(): st for st in page.strokes}
    out = {}
    for wid, ids in want.items():
        for i in sorted(ids):
            st = by_id.get(i.upper())
            if st is None or getattr(st, "arc", None):
                continue
            pts = [_apply(tf, p) for p in st.pts] + ([_apply(tf, st.pts[0])] if st.closed else [])
            out.setdefault(wid, []).extend((a, b) for a, b in zip(pts, pts[1:]) if math.dist(a, b) >= SEGMENT_MIN_M)
    return out


def drawn_wall_segments(page, tf, layers: set = frozenset()) -> list:
    """The straight strokes (building metres) of the layers whose name means wall, plaster or column and of the
    layers the reading took the walls from (``layers``, upper case: real02's face-line layer has no such name), the
    axis lines left out."""
    from wenart.ingest.generic import axes as AX
    from wenart.ingest.generic import layer_names as LN

    axis = AX.axis_line_ids(page.strokes, page.texts)
    out = []
    for st in page.strokes:
        layer = getattr(st, "layer", None)
        if st.id in axis or getattr(st, "arc", None) or not (LN.draws_walls(layer) or str(layer or "").upper() in layers):
            continue
        pts = [_apply(tf, p) for p in st.pts] + ([_apply(tf, st.pts[0])] if st.closed else [])
        for a, b in zip(pts, pts[1:]):
            if math.dist(a, b) >= SEGMENT_MIN_M:
                out.append((a, b))
    return out


PAIR_GAP_M = tuple(_LEVEL_RULES["partner_gap_m"])     # a wall face has a parallel partner this far away (the other face): one source, ``levels.rules.BUILTIN_PARAMS``
PAIR_OVERLAP_M = _LEVEL_RULES["partner_overlap_m"]


def paired(segs: list) -> list:
    """The segments with a parallel partner ``PAIR_GAP_M`` away, overlapping it by ``PAIR_OVERLAP_M``: wall faces; a
    lone line (a spiral stair's tread, a hatch edge, a leader) is no wall face (pure)."""
    from shapely.geometry import LineString
    from shapely.strtree import STRtree

    if not segs:
        return []
    lines = [LineString(s) for s in segs]
    tree = STRtree(lines)
    keep = []
    for i, (a, b) in enumerate(segs):
        L = math.dist(a, b)
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for j in tree.query(lines[i].buffer(PAIR_GAP_M[1])):
            if j == i:
                continue
            c, d = segs[j]
            L2 = math.dist(c, d)
            vx, vy = (d[0] - c[0]) / L2, (d[1] - c[1]) / L2
            if abs(ux * vy - uy * vx) > 0.02:             # not parallel (about 1 degree)
                continue
            gap = abs((c[0] - a[0]) * uy - (c[1] - a[1]) * ux)
            if not (PAIR_GAP_M[0] <= gap <= PAIR_GAP_M[1]):
                continue
            s0, s1 = sorted(((c[0] - a[0]) * ux + (c[1] - a[1]) * uy, (d[0] - a[0]) * ux + (d[1] - a[1]) * uy))
            if min(L, s1) - max(0.0, s0) >= PAIR_OVERLAP_M:
                keep.append((a, b))
                break
    return keep


def wall_findings(segs: list, walls: list, level: str, built: list = (), cited: Optional[dict] = None) -> list:
    """RC4 on the paired drawn faces (``paired``), RC5 on every drawn wall line (one face is enough); ``cited`` (``cited_segments``) adds
    to a wall's own measure the lines the reader built it from."""
    from shapely.geometry import LineString, Point
    from shapely.ops import unary_union

    if not segs:
        return []
    every = unary_union([LineString([a, b]) for a, b in segs])
    segs = paired(segs)
    if not segs:
        segs = []
    out = []
    model = [w for w in walls if w.get("start") and w.get("end")]
    bands = unary_union([LineString([tuple(w["start"]), tuple(w["end"])]).buffer(
        float(w.get("thickness") or 0.2) / 2.0 + WALL_NEAR_M, cap_style=2) for w in model] + list(built)) \
        if model or built else None
    drawn = unary_union([LineString([a, b]) for a, b in segs]) if segs else LineString()
    missing = drawn.difference(bands) if bands is not None else drawn
    pieces = [g for g in getattr(missing, "geoms", [missing]) if g.length >= MISSING_PIECE_M]   # no jamb scraps
    total = sum(g.length for g in pieces)
    if total > MISSING_MAJOR_M:
        big = sorted(pieces, key=lambda g: -g.length)
        out.append(_finding("RC4", "major", level, f"{total:.1f} m of drawn wall face the model does not build "
                            f"({len(big)} piece(s) of {MISSING_PIECE_M:g} m or more)", missing_m=round(total, 1),
                            pieces=[[[round(c, 2) for c in g.coords[0]], [round(c, 2) for c in g.coords[-1]]]
                                    for g in big[:20]]))
    for w in model:
        line = LineString([tuple(w["start"]), tuple(w["end"])])
        if line.length < 0.5:
            continue
        own = (cited or {}).get(w.get("id"))
        lines = unary_union([every] + [LineString([a, b]) for a, b in own]) if own else every
        band = lines.intersection(line.buffer(float(w.get("thickness") or 0.2) / 2.0 + WALL_NEAR_M, cap_style=2))
        covered = 0.0
        for g in getattr(band, "geoms", [band]):
            if g.length > 0:
                proj = [line.project(Point(c)) for c in g.coords]
                covered += max(proj) - min(proj)
        share = min(1.0, covered / line.length)
        if share < DRAWN_SHARE_MIN:
            inferred = bool(w.get("inferred"))
            out.append(_finding("RC5", "minor" if inferred else "major", level,
                                f"wall {w.get('id')} ({line.length:.2f} m) lies on drawn wall lines for "
                                f"{share:.0%} of its length" + (" (an inferred wall)" if inferred else ""),
                                wall_id=w.get("id"), share=round(share, 2), inferred=inferred))
    return out


def built_elsewhere(building: dict, level: str) -> list:
    """Shapes (building metres) where drawn wall faces are built as something else than a wall of the building: the
    site's boundary walls of the level (a balcony's parapet), its outdoor spaces (balconies, terraces), its stairs."""
    from shapely.geometry import LineString, Polygon

    out = []
    site = building.get("site") or {}
    for w in site.get("boundary_walls") or []:
        if w.get("level_id") == level and w.get("start") and w.get("end"):
            out.append(LineString([tuple(w["start"]), tuple(w["end"])]).buffer(
                float(w.get("thickness") or 0.2) / 2.0 + WALL_NEAR_M, cap_style=2))
    for sp in site.get("outdoor_spaces") or []:
        if sp.get("level_id") == level and sp.get("polygon") and len(sp["polygon"]) >= 3:
            out.append(Polygon(sp["polygon"]).buffer(WALL_NEAR_M + 0.3, join_style=2))
    for f in building.get("furniture") or []:
        fp = f.get("footprint") or {}
        if f.get("level_id") == level and f.get("type") == "stair" and fp.get("center"):
            cx, cy = fp["center"][:2]
            w, d = fp["size"][:2]
            r = math.radians(float(fp.get("rotation_deg") or 0.0))
            pts = [(cx + sx * w / 2 * math.cos(r) - sy * d / 2 * math.sin(r),
                    cy + sx * w / 2 * math.sin(r) + sy * d / 2 * math.cos(r)) for sx, sy in ((-1, -1), (1, -1), (1, 1),
                                                                                            (-1, 1))]
            out.append(Polygon(pts).buffer(0.1))
    return out


# ------------------------------------------------------------------------------------------- low confidence (RC7)
def is_closure_wall(wall: dict) -> bool:
    """A wall the outline closure inferred (evidence rule ``CLOSURE_RULE``): drawn in its own colour on the sheets."""
    return any(isinstance(e, dict) and e.get("rule") == CLOSURE_RULE for e in wall.get("evidence") or [])


def low_confidence_findings(building: dict) -> list:
    """RC7 (pure): per level with ``reading_confidence: low`` one major finding with its ``reading_review`` reasons;
    per room label the level left in no closed face (``reading_places``) and per outline-closure wall one minor
    finding with its place (``at``, building metres) and a number ``place`` (1, 2, ... in the levels' order, the
    closure walls of a level before its labels) for the sheets and the user's remarks ("place 7")."""
    out = []
    n = 0
    walls_of: dict = {}
    for w in building.get("walls") or []:
        if is_closure_wall(w):
            walls_of.setdefault(w.get("level_id"), []).append(w)
    for lv in building.get("levels") or []:
        lid = lv["id"]
        reasons = list(lv.get("reading_review") or [])
        if lv.get("reading_confidence") == CONFIDENCE_LOW:
            out.append(_finding("RC7", "major", lid, f"{lid} {lv.get('label') or ''}: built with low reading "
                                f"confidence (failed_levels build_marked): " + ("; ".join(reasons) or "no reason "
                                                                                                      "recorded"),
                                reasons=reasons, region=lv.get("region_id")))
        for w in walls_of.get(lid) or []:
            ev = next((e for e in w.get("evidence") or [] if isinstance(e, dict) and e.get("rule") == CLOSURE_RULE),
                      {})
            (x0, y0), (x1, y1) = w["start"], w["end"]
            n += 1
            out.append(_finding("RC7", "minor", lid, f"place {n}: wall {w.get('id')} ({math.dist(w['start'], w['end']):.2f} m)"
                                f" inferred by the outline closure at confidence {ev.get('confidence', 0.3):g}: "
                                f"{ev.get('note') or ev.get('reason') or 'the outer ring did not close'}",
                                place=n, wall_id=w.get("id"), at=[round((x0 + x1) / 2.0, 2), round((y0 + y1) / 2.0, 2)],
                                confidence=ev.get("confidence")))
        for p in lv.get("reading_places") or []:
            if not p.get("at"):
                continue
            n += 1
            severity = "minor"
            if p.get("kind") == "undecided_gap":
                # 5 Nov 2026 (Milestone 14 R3): a gap whose rule is weak and whose ranker is weak or untrusted.
                # 20 Nov 2026 (coordinator's decision): a gap the reader left undecided is uncertainty, not an error:
                # info (still numbered and drawn on the sheets), so it lowers no grade
                severity = "info"
                text = (f"place {n}: gap at ({p['at'][0]:.2f}, {p['at'][1]:.2f}) m kept as {p.get('text') or '?'} on "
                        f"weak evidence: {p.get('note') or 'the rule and the ranker are both unsure'}")
            else:
                text = (f"place {n}: room label '{p.get('text') or '?'}' at ({p['at'][0]:.2f}, {p['at'][1]:.2f}) m in no "
                        f"closed face: {p.get('note') or 'the walls around that room do not close'}")
            # round R3 (item 3): the claim a label place makes, so that a verdict can be fitted to it (``reading_agent.fit``)
            out.append(_finding("RC7", severity, lid, text, place=n,
                                at=[round(float(p["at"][0]), 2), round(float(p["at"][1]), 2)],
                                kind=p.get("kind"), text=p.get("text"),
                                claim=None if p.get("kind") == "undecided_gap" else "label_in_no_face"))
    for w in building.get("walls") or []:                          # round R7 (review pass 1, finding 1): a wall built on a frame line with no wall pair beside it
        ev = next((e for e in w.get("evidence") or [] if isinstance(e, dict) and e.get("frame_unpaired")), None)
        if ev is None or not (w.get("start") and w.get("end")):
            continue
        n += 1
        (x0, y0), (x1, y1) = w["start"], w["end"]
        out.append(_finding("RC7", "minor", w.get("level_id"), f"place {n}: wall {w.get('id')} ({math.dist(w['start'], w['end']):.2f} m) is built on a door or "
                            f"window frame line with no wall pair beside it (kind {FRAME_UNPAIRED_KIND}): {ev.get('note') or ''}".rstrip(),
                            place=n, wall_id=w.get("id"), at=[round((x0 + x1) / 2.0, 2), round((y0 + y1) / 2.0, 2)], kind=FRAME_UNPAIRED_KIND,
                            confidence=ev.get("confidence")))
    return out


# ------------------------------------------------------------------------------------------------------- the check
def _roof_num(v) -> Optional[float]:
    if isinstance(v, dict):
        v = v.get("value")
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def built_roof_type(scene: Optional[dict], roof: Optional[dict]) -> tuple[Optional[str], str]:
    """``(type, where)`` of the roof as built: the scene manifest's roof object (``roof_type``) where a build exists, else the
    stored roof record's type (``where`` says which; pure; review S5)."""
    for o in (scene or {}).get("objects") or []:
        if isinstance(o, dict) and o.get("wenart_id") == "roof" and o.get("roof_type"):
            return str(o["roof_type"]), "the built scene's roof"
    if isinstance(roof, dict) and roof.get("type"):
        return str(roof["type"]), "the stored roof record"
    return None, "no roof record"


def built_roof_top(scene: Optional[dict]) -> Optional[float]:
    """The highest z of the roof as built (the scene manifest's roof object ``z_range``; None without a build; pure; pass 2, S1)."""
    for o in (scene or {}).get("objects") or []:
        if isinstance(o, dict) and o.get("wenart_id") == "roof" and isinstance(o.get("z_range"), (list, tuple)) and len(o["z_range"]) == 2:
            try:
                return float(o["z_range"][1])
            except (TypeError, ValueError):
                return None
    return None


def scene_manifest(out_dir) -> Optional[dict]:
    """The build's scene manifest of a pipeline output: ``<out>/scene/scene_manifest.json`` (where the build writes it), else
    ``<out>/scene_manifest.json``; None when no build ran (pass 2, S1: the reader looked at the wrong path and never saw a build)."""
    out_dir = Path(out_dir)
    for path in (out_dir / "scene" / "scene_manifest.json", out_dir / "scene_manifest.json"):
        if path.is_file():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
    return None


def roof_findings(building: dict, sheets: dict, scene: Optional[dict] = None) -> list:
    """14 Dec 2026 (structure round S8, ``wenart.sheets.roof_curve``, ``wenart.blender.complete.roofs``): the roof's own
    checks, as RC6 findings. (a) The section or an elevation draws a roof (``sheets.exterior.roof``, ``type_source`` section
    or elevation) and the built roof differs from it by more than ``roof_profile_tol_m`` in type or apex height (major:
    a vault turned into a flat lid, a gable into a hip); a roof plan that wins over a drawn curve is listed (minor, its
    decision). (b) The roof is the inferred default (nothing drawn gives it: the region's convention, ``f1_roof_cover``;
    minor: the review page shows it, the open point is the roof's type). Pure."""
    from wenart.sheets import roof_curve as RC

    tol = float(RC.params()["roof_profile_tol_m"])
    out = []
    roof = building.get("roof") if isinstance(building.get("roof"), dict) else None
    drawn = ((sheets.get("exterior") or {}).get("roof")) if isinstance(sheets, dict) else None
    drawn = drawn if isinstance(drawn, dict) else None
    built, where = built_roof_type(scene, roof)
    if drawn is not None and drawn.get("type_source") in ("section", "elevation") and built is None:
        dv = drawn.get("vault") if isinstance(drawn.get("vault"), dict) else None
        what = (f"a vault is drawn (the {drawn['type_source']} {dv.get('source_region')}: chord {dv.get('chord_m')} m, rise "
                f"{dv.get('rise_m')} m)" if dv else f"a {drawn.get('type')} roof is drawn (the {drawn['type_source']})")
        out.append(_finding("RC6", "major", None, f"roof: {what}, no roof built ({where})", claim="roof_missing",
                            drawn=drawn.get("type")))
    if drawn is not None and roof is not None and drawn.get("type_source") in ("section", "elevation"):
        dt, bt = drawn.get("type"), built or roof.get("type")
        da, ba = _roof_num(drawn.get("ridge_height")), _roof_num(roof.get("ridge_height"))
        top = built_roof_top(scene)
        if top is not None:
            ba = top                                              # the built roof's own top, not the record's value
        if dt and bt and dt != bt:
            out.append(_finding("RC6", "major", roof.get("over_level_id"),
                                f"roof: the {drawn['type_source']} draws a {dt} roof, the model builds a {bt} roof "
                                f"({(roof.get('type_source') or 'no source')}); the drawn profile is the roof (roof_profile_tol_m "
                                f"{tol:g})", claim="roof_profile", drawn=dt, built=bt))
        elif da is not None and ba is not None and abs(da - ba) > tol:
            out.append(_finding("RC6", "major", roof.get("over_level_id"),
                                f"roof: the {drawn['type_source']} draws the roof's top at {da:.2f} m, the "
                                f"{'built scene' if top is not None else 'model'} has it at "
                                f"{ba:.2f} m ({abs(da - ba):.2f} m apart, more than roof_profile_tol_m {tol:g})",
                                claim="roof_profile", drawn=da, built=ba))
    for c in (drawn or {}).get("conflicts") or []:
        out.append(_finding("RC6", "minor", (roof or {}).get("over_level_id"), f"roof: {str(c)[:260]}", claim="roof_conflict"))
    inferred = roof is None or (isinstance(roof.get("inference"), dict) and roof["inference"].get("rule") == "f1_roof_cover")
    if inferred and building.get("levels") and not (drawn is not None and built is None and drawn.get("type_source") in ("section", "elevation")):
        if roof is None:
            from wenart.blender.complete import roofs as CR

            roof = CR.default_roof(building, "auto", CR.roof_params())
        out.append(_finding("RC6", "minor", roof.get("over_level_id"),
                            f"roof: the roof is the inferred default, nothing drawn gives it ({roof['inference']['reason'][:300]})",
                            claim="roof_default", type=roof.get("type")))
    return out


def check(out_dir, reference: Optional[str] = None) -> dict:
    """The findings of a pipeline output (the module docstring)."""
    out_dir = Path(out_dir)
    building = json.loads((out_dir / "building.json").read_text(encoding="utf-8"))
    sheets_path = out_dir / "sheets.json"
    sheets = json.loads(sheets_path.read_text(encoding="utf-8")) if sheets_path.is_file() else {}
    findings = low_confidence_findings(building)                   # RC7 first (the module docstring)
    for lo in building.get("levels_left_out") or []:
        findings.append(_finding("RC1", "critical", f"order {lo.get('order')}", f"level {lo.get('label')} left out "
                                 f"of the model: {lo.get('reason')}", region=lo.get("region_id")))
    findings += stage_failed_findings(building)                    # R1 (4 Dec 2026)
    findings += block_findings(building)                           # round S1 (13 Dec 2026)
    findings += outline_reduction_findings(building)               # round D2 (14 Dec 2026)
    findings += wall_decision_findings(building)                   # round R26-D (15 Dec 2026)
    scene = scene_manifest(out_dir)
    findings += roof_findings(building, sheets, scene)             # round S8 (14 Dec 2026)
    # 20 Nov 2026 (real03's basement L-1 read, then left out of the bare build: no variant listed it): a level in the
    # reading that no variant's build takes is left out as surely as one the reading drops
    from wenart import views as _V
    for lo in _V.levels_not_built(building):
        findings.append(_finding("RC1", "critical", lo["id"], f"level {lo['id']} ({lo.get('label')}) is read but no "
                                 f"build takes it: {lo['reason']}"))
    carried =[r for lv in building.get("levels") or [] for r in lv.get("reading_review") or []]
    # 5 Nov 2026 (review): the per-label "lies outside the building" warnings of a level marked for those labels are
    # RC7's places too (the quoted names of the level's reasons)
    carried_names = {n for r in carried for n in re.findall(r"'([^']+)'", r)}
    taken_outside: set = set()
    for w in building.get("warnings") or []:
        if "lies outside the building" in w or "outer walls do not close" in w:
            if "judged again" in w and "no longer holds" in w:
                continue                                # round W1: the reason left with the wall parts not built (kept in wall_parts)
            if any(r in w for r in carried):
                continue                                # 4 Nov 2026: a reason a low-confidence level carries is RC7's
            if "lies outside the building" in w and any(f"'{n}'" in w for n in carried_names):
                continue
            extra, lvl = {}, None
            if "lies outside the building" in w:
                # round R3 (item 3, review M4): the level and the label's place come from the level's own structured record (building metres),
                # never from the warning's text: the record whose quoted name the warning carries and that no warning took yet
                for lv_ in building.get("levels") or []:
                    rec = next((r for r in lv_.get("label_outside") or [] if f"'{r.get('text')}'" in w and id(r) not in taken_outside), None)
                    if rec is not None:
                        taken_outside.add(id(rec))
                        extra = {"claim": "label_outside", "text": rec["text"], "at": [float(rec["at"][0]), float(rec["at"][1])]}
                        lvl = lv_["id"]
                        break
            findings.append(_finding("RC6", "major", lvl, w[:300], **extra))
    # 3 Nov 2026 (real10 structure run 20261103-073227-full built nothing: sheets.json failed its schema on the new
    # registration methods, and a pod's sheets stage stops a project whose sheets need review): the sheets' own
    # review reasons are critical
    for n in sheets.get("needs_review") or []:
        reason = n.get("reason") if isinstance(n, dict) else str(n)
        findings.append(_finding("RC6", "critical", None, f"the sheets need review (a pod's sheets stage stops the "
                                                          f"project): {str(reason)[:240]}", region=(n or {}).get(
                                                              "region") if isinstance(n, dict) else None))
    for w in sheets.get("warnings") or []:
        if str(w).startswith("schema: "):
            findings.append(_finding("RC6", "major", None, f"sheets.json: {str(w)[:280]}"))
    pages = level_pages(building)
    anchors, checked, notes = {}, [], []
    structural: list = []                                          # RC17 (``wenart.reading_check.structure``)
    for g, d in drawn_for_inferred_ground(building).items():
        notes.append(f"{g}: the ground floor inferred from the typical plan (cut to the footprint) is not checked "
                     f"against that plan; its drawn storey {d} is (R21-04)")
    conv = {"layers": {}, "levels": {}}
    for lid, pg in pages.items():
        page = read_level_page(out_dir, sheets, pg)
        if page is None:
            notes.append(f"{lid}: no CAD source to check against (a PDF or a raster page)")
            continue
        tf = pg["tf"]
        checked.append(lid)
        anchors[lid] = {"axes": page_axes(page, tf), "stairs": page_stairs(page, tf),
                        "stair_lines": page_stair_lines(page, tf)}
        _note_conventions(conv, lid, page, anchors[lid], sheets, pg, building)
        rooms = [r for r in building.get("rooms") or [] if r.get("level_id") == lid]
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lid]
        findings += area_findings(page, tf, rooms, lid,
                                  [f for f in building.get("furniture") or [] if f.get("level_id") == lid],
                                  [a for a in (building.get("site") or {}).get("areas") or [] if a.get("level_id") == lid])
        lnr = label_no_room_findings(page, tf, rooms, walls, lid)
        findings += lnr
        if lnr:                                       # round S10: every level whose labelled area has no room is listed
            notes.append(f"{lid}: {len(lnr)} labelled area(s) with no room: " + ", ".join(
                f"{f['room_label']}" + (f" {f['drawn_m2']:.0f} m2" if f.get("drawn_m2") else "") for f in lnr))
        segs = drawn_wall_segments(page, tf, model_wall_layers(walls))
        if segs:
            findings += wall_findings(segs, walls, lid, built_elsewhere(building, lid), cited_segments(page, tf, walls))
            # 20 Nov 2026 (R35): a drawn wall at an angle that no model wall at its angle follows (RC17, advisory)
            try:
                from wenart.reading_check import structure as _SR
                structural += _SR.angled_walls_straight(segs, walls, lid)
            except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
                structural.append({"check": "RC17", "name": "structural integrity", "rule": None, "severity": "info",
                                   "level_id": lid, "message": f"the angled-wall check did not run: "
                                   f"{type(exc).__name__}: {str(exc)[:200]}", "element_ids": [], "advisory": True})
        else:
            notes.append(f"{lid}: no layer named wall, plaster or column: walls not compared")
        # 20 Nov 2026 (rule cut_span_door): a drawn door tag or door block with no opening of the model near it (RC17)
        try:
            from wenart.reading_check import structure as _SR
            structural += _SR.doors_without_opening(page, tf, building, lid)
        except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
            structural.append({"check": "RC17", "name": "structural integrity", "rule": None, "severity": "info",
                               "level_id": lid, "message": f"the door-tag check did not run: {type(exc).__name__}: "
                                                          f"{str(exc)[:200]}", "element_ids": [], "advisory": True})
    findings += storey_area_causes(building)          # 20 Nov 2026 (pre-pod check: real21)
    # 28 Nov 2026 (audit fix round 5a fix-up, ENTRANCES-14): the outdoor spaces' R16 findings and refusals are read here
    # (advisory, info: a space no door reaches, a rectangle off its stated area, a label seen from above)
    structural += outdoor_space_lines(building)
    ref = reference or next((lid for lid in ("L0", "L1") if lid in anchors), next(iter(anchors), None))
    if ref:
        findings += stacking(anchors, ref, {lv["id"]: lv.get("order") for lv in building.get("levels") or []})
    findings += core_stacking(building, pinned_levels(building, sheets, pages))      # round R8 (cause 4): a storey the reader's pin turned or mirrored
    # 5 Nov 2026 (Milestone 14 R5): the cross-document checks RC8-RC12 (elevations against the plans per floor,
    # sections against the levels, the site plan against the model, size tags against the openings read, twins and
    # typical floors against each other) join the reading check as ADVISORY findings: reported and counted apart,
    # never part of the verdict until the trust ledger (R9) shows they earned it; their ``info`` severity is a note.
    # A failure of the module is one info finding, never a stop of the reading check.
    try:
        from wenart.reading_check import crossdoc as CD
        cross = CD.findings(out_dir)
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        cross = [{"check": "RC8", "name": "cross-document checks", "severity": "info", "level_id": None,
                  "message": f"the cross-document checks did not run: {type(exc).__name__}: {str(exc)[:200]}"}]
    for f in cross:
        f["advisory"] = True
    findings += cross
    # 6 Nov 2026 (Milestone 14 R6; user, 4 Nov 2026: "some AI or something else to give the feedbacks by itself instead
    # of me at some point"): the architectural-sense checks RC14 (a room type implausible for its area, a small room's
    # label naming a larger face, the sheet frame read as walls, unread walls, levels, rooms and flats that cannot be
    # reached, notation in room names) join as ADVISORY findings like RC8-RC12: counted under counts["advisory"],
    # never in the verdict; a rule below its judged precision (models/sense_trust.json) writes info. A failure of the
    # module is one info finding.
    try:
        from wenart.reading_check import sense as SN
        sense = SN.findings(out_dir)
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        sense = [{"check": "RC14", "name": "architectural sense", "rule": None, "severity": "info", "level_id": None,
                  "message": f"the architectural-sense checks did not run: {type(exc).__name__}: {str(exc)[:200]}",
                  "place": None, "element_ids": []}]
    for f in sense:
        f["advisory"] = True
    findings += sense
    # 6 Nov 2026 (Milestone 14 R6): the vision critic RC15 (``wenart.reading_check.critic``) runs on a pod and stores
    # its findings in the reading (``reading_check/critic.json``, ``critic store``); here they join as ADVISORY
    # findings like RC8-RC12 and RC14, a kind below its judged precision (models/critic_trust.json) as info; no stored
    # output, no findings. A failure of the module is one info finding.
    try:
        from wenart.reading_check import critic as CR
        vision = CR.findings(out_dir)
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        vision = [{"check": "RC15", "name": "vision critic", "kind": None, "severity": "info", "level_id": None,
                   "message": f"the vision critic's stored findings could not be read: {type(exc).__name__}: "
                              f"{str(exc)[:200]}", "place": None, "element_ids": []}]
    for f in vision:
        f["advisory"] = True
    findings += vision
    # 13 Nov 2026 (coordinator after review B3: "The user should never have to point at a hole in a stair"): the stair
    # integrity check RC16 (``wenart.reading_check.stairs``) joins as ADVISORY findings: every drawn stair built as
    # planned, its holes, overlaps, double steps, missing openings and treads in walls listed
    try:
        from wenart.reading_check import stairs as ST
        integrity = ST.findings(out_dir)
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        integrity = [{"check": "RC16", "name": "stair integrity", "rule": None, "severity": "info", "level_id": None,
                      "message": f"the stair integrity check did not run: {type(exc).__name__}: {str(exc)[:200]}",
                      "element_ids": []}]
    for f in integrity:
        f["advisory"] = True
    findings += integrity
    # 20 Nov 2026 (the user: "focus on real structural problems"): the structural checks RC17
    # (``wenart.reading_check.structure``: a door into the air above the ground, a slab open inside its storey's walls,
    # a drawn angled wall built straight) join as ADVISORY findings that are never demoted (``structural``)
    try:
        from wenart.reading_check import structure as SR
        structural += SR.findings(building)
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        structural.append({"check": "RC17", "name": "structural integrity", "rule": None, "severity": "info",
                           "level_id": None, "message": f"the structural checks did not run: {type(exc).__name__}: "
                                                        f"{str(exc)[:200]}", "element_ids": []})
    for f in structural:
        f["advisory"] = True
    findings += structural
    # 21 Nov 2026 (user OK: "Make sense of the building"): the Turkish building and fire regulations RC18
    # (``wenart.reading_check.regulations``: room sizes, daylight, light wells, stairs, lift, storey height, escape
    # routes, each limit with its article and sources in regulations_tr.json) join as ADVISORY findings counted apart
    # (``counts["regulations"]``): not in the verdict, not in ``counts["advisory"]``, so no grade counts them until they
    # are measured on the projects
    try:
        from wenart.reading_check import regulations as RGL
        regulations = RGL.findings(building)
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        regulations = [{"check": "RC18", "name": "Turkish regulations", "rule": None, "severity": "info",
                        "level_id": None, "message": f"the regulation checks did not run: {type(exc).__name__}: "
                                                     f"{str(exc)[:200]}", "element_ids": []}]
    for f in regulations:
        f["advisory"] = True
    findings += regulations
    # 17 Dec 2026 (round S13, user: "focus on structure shape"): the drawn elevations' shape against the built model, RC19
    # (``wenart.reading_check.elevation``), ADVISORY and counted apart (``counts["shape"]``)
    shape_notes: list = []
    try:
        from wenart.reading_check import elevation as EL
        built, built_from = EL.built_model(out_dir, building)
        shape, drawn_shapes = EL.findings(out_dir, built, sheets, shape_notes)
        shape_deltas = EL.shape_deltas(shape) + [d for d in (building.get("shape_deltas") or []) if d.get("decided_by") == "agent"]
        shape += EL.agent_gaps(building)
        from wenart.schema import contracts as K
        broken = K.check_shape_findings(shape) + K.check_shape_gaps(building.get("shape_gaps"))
        if broken:                                         # review S13 pass 1 R5: a record that breaks its contract is a finding, not a silent row
            shape = [{"check": "RC19", "name": "elevation shape", "severity": "info", "level_id": None, "kind": "elevation_error",
                      "claim": "elevation_shape", "element_ids": [],
                      "message": f"the elevation shape findings break their contract: {'; '.join(broken[:3])}"}]
    except Exception as exc:  # noqa: BLE001 - an advisory check never stops the reading check
        shape, drawn_shapes, shape_deltas, built_from = [{"check": "RC19", "name": "elevation shape", "severity": "info", "level_id": None,
                                                          "kind": "elevation_error", "claim": "elevation_shape", "element_ids": [],
                                                          "message": f"the elevation shape check did not run: {type(exc).__name__}: {str(exc)[:200]}"}], [], [], None
    for f in shape:
        f["advisory"] = True
        f["built_from"] = built_from
    findings += shape
    names = storey_label_findings(building)                   # round S4: room names from other storeys that need a look
    names += level_elevation_findings(building)               # round S11: a default elevation against a drawn mark
    for f in names:
        f["advisory"] = True
    findings += names
    advisory = cross + sense + vision + structural + names
    refuted = agent_verdicts(findings, building)              # round R2 (item 5): findings the reasoning reader refuted, with evidence
    counts = {s: sum(1 for f in findings if f["severity"] == s and not f.get("advisory") and f.get("status") != AGENT_STATUS)
              for s in ("critical", "major", "minor")}
    counts["advisory"] = {s: sum(1 for f in advisory if f["severity"] == s and f.get("status") != AGENT_STATUS)
                          for s in ("major", "minor", "info")}
    counts["shape"] = {s: sum(1 for f in shape if f["severity"] == s and f.get("status") != AGENT_STATUS) for s in ("major", "minor", "info")}
    counts["regulations"] = {s: sum(1 for f in regulations if f["severity"] == s and f.get("status") != AGENT_STATUS) for s in ("minor", "info")}
    if refuted["rows"]:
        counts["refuted_by_agent"] = len(refuted["matched"])
    # 6 Nov 2026 (real21, UL331): what the reading inferred where the documents are silent (the storeys, the windows)
    try:
        from wenart.ingest import completion as CP
        inferred = CP.summary(building)
    except Exception as exc:  # noqa: BLE001 - the list never stops the reading check
        inferred = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
    sl = (building.get("level_inference") or {}).get("storey_labels")
    if isinstance(inferred, dict) and sl:                    # round S4: every room named from, or left unnamed by, another storey
        areas = {r["id"]: r.get("area_computed") for r in building.get("rooms") or []}
        inferred["storey_labels"] = {
            "named": [dict(x, area_m2=areas.get(x["room"])) for x in sl.get("named") or []],
            "split": list(sl.get("split") or []), "disagree": list(sl.get("disagree") or []),
            "unnamed": list(sl.get("unnamed") or [])}
    return {"project": (building.get("project") or {}).get("id"), "levels_checked": checked, "reference": ref,
            "conventions": conv, "inferred": inferred,
            "findings": findings, "counts": counts, "notes": notes + shape_notes, "agent_verdicts": refuted,
            "drawn_elevation": drawn_shapes, "shape_deltas": shape_deltas, "shape_built_from": built_from,
            "verdict": "ready" if not counts["critical"] else "fix before a pod run",
            "levels": [lv["id"] for lv in building.get("levels") or []],
            "levels_left_out": [lo.get("label") for lo in building.get("levels_left_out") or []]}


AGENT_STATUS = "refuted_by_agent"


def unnumbered_message(message, place) -> str:
    """A finding's message (first 300 characters) without the number its check gave its place (RC7 words ``place 4: ...``): that number follows
    the order of the places of one reading, so it shifts when a place comes or goes; a finding is found again without it."""
    text = str(message or "")
    if isinstance(place, int) and not isinstance(place, bool):
        text = text.replace(f"place {place}: ", "", 1)
    return text[:300]


def agent_verdicts(findings: list, building: dict) -> dict:
    """Round R2 (item 5): the findings the reasoning reader's accepted ``finding_verdict`` decisions
    (``building["agent_finding_verdicts"]``, ``wenart.ingest.agent_reading.refute_finding``) name get ``status: refuted_by_agent`` with
    ``refuted_by`` (the evidence ids), ``status_reason`` and ``decided_by: agent``; a refuted finding stays in the list and leaves the
    counts and the verdict. A finding is found again by its check, level and message less the number of its place (the ``sc`` ids follow the sort order, the place
    numbers shift: ``unnumbered_message``).
    ``{"rows", "matched", "unmatched"}``."""
    rows = [r for r in building.get("agent_finding_verdicts") or [] if isinstance(r, dict) and (r.get("fingerprint") or {}).get("source") == "self_check"]
    matched, unmatched = [], []
    for r in rows:
        fp = r["fingerprint"]
        hit = next((f for f in findings if f.get("status") != AGENT_STATUS and f.get("check") == fp.get("check")
                    and (f.get("level_id") or None) == (fp.get("level") or None)
                    and unnumbered_message(f.get("message"), f.get("place")) == unnumbered_message(fp.get("message"), fp.get("place"))), None)
        if hit is None:
            unmatched.append(r["id"])
            continue
        hit.update({"status": AGENT_STATUS, "status_reason": f"{r.get('verdict')}: {r.get('because')}", "refuted_by": list(r.get("evidence") or []),
                    "decided_by": "agent", "agent_verdict": r["id"]})
        matched.append({"verdict": r["id"], "finding": r.get("finding"), "check": hit.get("check")})
    return {"rows": [r["id"] for r in rows], "matched": matched, "unmatched": unmatched}


def _note_conventions(conv: dict, lid: str, page, anchors: dict, sheets: dict, pg: dict, building: dict) -> None:
    """What the reading understood about a level's drawing (2 Nov 2026, the conventions record): every layer with its
    meaning by name (``generic.layer_names``), its linetypes and strokes, the axis lines; the grid's axes, the core's
    arc sets, how the level was placed (``sheets.json`` registration) and whether it lies fully below ground."""
    from wenart.ingest.generic import axes as AX
    from wenart.ingest.generic import layer_names as LN

    axis = AX.axis_line_ids(page.strokes, page.texts)
    from wenart.ingest.generic import stroke_roles as SRL
    for st in page.strokes:
        name = SRL.base_layer(getattr(st, "layer", None)) or "0"       # round A: the drawing's own layer
        row = conv["layers"].setdefault(name, {"role": LN.layer_role(name), "strokes": 0, "linetypes": [],
                                               "axis_lines": 0, "levels": []})
        row["strokes"] += 1
        lt = getattr(st, "linetype", None)
        if lt and lt not in row["linetypes"]:
            row["linetypes"].append(lt)
        if st.id in axis:
            row["axis_lines"] += 1
        if lid not in row["levels"]:
            row["levels"].append(lid)
    reg = next((r for r in sheets.get("regions") or [] if r.get("id") == pg.get("region")), {}) or {}
    under = any("fully below ground" in w and f"({lid})" in w for w in building.get("warnings") or [])
    conv["levels"][lid] = {"region": pg.get("region"), "axes": len(anchors.get("axes") or {}),
                           "arc_sets": len(anchors.get("stairs") or []), "axis_lines": len(axis),
                           "placed_by": (reg.get("registration") or {}).get("method"),
                           "placement_note": (reg.get("registration") or {}).get("note"), "underground": under}
    # round A (4 Dec 2026): the page's share of strokes on layers that say nothing, the roles their geometry gave, and
    # how far the named layers' names agree with their geometry (the layer trust)
    sr = SRL.page_summary(getattr(page, "stroke_roles", None))
    if sr is not None:
        conv["levels"][lid]["stroke_roles"] = {k: sr.get(k) for k in ("silent_share", "roles", "abstained", "audit",
                                                                       "audit_abstained") if k in sr}


def column_lines(cols: dict) -> list:
    """15 Dec 2026 (structure round S12): the drawn columns the reading built (``ingest.columns``): per level how many, every
    ``inferred`` one with its rule and reason (a square that could be a pier or a shaft), the squares it left out with the
    reason, the sets of squares no structure ties (``candidates``, not built), the columns that overlap a drawn stair or
    fixed equipment (``conflicts``, not built) and the drawn pieces moved clear of a column or left in one. Every key is read
    with ``.get`` (contract ``check_columns_record`` names them; a row that lacks one shows ``-``; pure)."""
    if not isinstance(cols, dict) or not any(cols.get(k) for k in ("items", "skipped", "candidates", "conflicts",
                                                                   "moved_pieces", "piece_overlaps")):
        return []

    def cell(row, key):
        v = row.get(key) if isinstance(row, dict) else None
        return "-" if v is None else str(v).replace("|", "/")

    levels = cols.get("levels") if isinstance(cols.get("levels"), dict) else {}
    lines = ["", "### Drawn columns (built as solids; a column drawn on a structure layer is from the documents)", "",
             "| level | columns built | squares seen |", "|---|---|---|"]
    for lid in sorted(levels, key=lambda k: (len(str(k)), str(k))):
        lv = levels[lid] if isinstance(levels[lid], dict) else {}
        lines.append(f"| {lid} | {len(lv.get('columns') or [])} | {lv.get('squares', '-')} |")
    inferred = [c for c in cols.get("inferred") or [] if isinstance(c, dict)]
    if inferred:
        lines += ["", "Inferred columns (to review: the layer says nothing, the typing is a guess):", "",
                  "| column | level | rule | reason |", "|---|---|---|---|"]
        for c in inferred:
            lines.append(f"| {cell(c, 'id')} | {cell(c, 'level_id')} | {cell(c, 'rule')} | {cell(c, 'reason')[:240]} |")
    for key, title, head in (
            ("candidates", "Squares of a possible column set with no structural tie (not built; to review)",
             "| level | entity | layer | reason |"),
            ("conflicts", "Squares that overlap a drawn stair or fixed equipment (not built: the drawing's own stair wins)",
             "| level | entity | layer | reason |"),
            ("skipped", "Squares left out", "| level | entity | layer | reason |")):
        rows = [r for r in cols.get(key) or [] if isinstance(r, dict)]
        if rows:
            lines += ["", f"{title} ({len(rows)}):", "", head, "|---|---|---|---|"]
            for r in rows[:12]:
                lines.append(f"| {cell(r, 'level_id')} | {cell(r, 'entity')} | {cell(r, 'layer')} | {cell(r, 'reason')[:300]} |")
    moved = [r for r in cols.get("moved_pieces") or [] if isinstance(r, dict)]
    if moved:
        lines += ["", f"Drawn pieces moved clear of a column (adjusted_by_ai, at most 0.5 m) ({len(moved)}):", "",
                  "| piece | type | level | columns | moved m |", "|---|---|---|---|---|"]
        for r in moved[:12]:
            lines.append(f"| {cell(r, 'piece')} | {cell(r, 'type')} | {cell(r, 'level_id')} | "
                         f"{', '.join(map(str, r.get('columns') or [])) or '-'} | {cell(r, 'moved_m')} |")
    left = [r for r in cols.get("piece_overlaps") or [] if isinstance(r, dict)]
    if left:
        lines += ["", f"Drawn pieces still standing in a column ({len(left)}; RC17 names them):", "",
                  "| piece | type | level | columns | reason |", "|---|---|---|---|---|"]
        for r in left[:12]:
            lines.append(f"| {cell(r, 'piece')} | {cell(r, 'type')} | {cell(r, 'level_id')} | "
                         f"{', '.join(map(str, r.get('columns') or [])) or '-'} | {cell(r, 'reason')[:200]} |")
    return lines


def inferred_lines(inf: dict) -> list:
    """The report's section on what the reading inferred where the documents are silent (6 Nov 2026, real21): the
    inferred storeys with the evidence ladder and the count's rule (a guess said so), the ground floor's changes, the
    inferred windows and doors per level and the party walls (pure)."""
    st = inf.get("storeys") or {}
    ops = inf.get("openings") or {}
    wells = inf.get("light_wells") or {}
    names = inf.get("storey_labels") or {}
    cols = inf.get("columns") or {}
    if not st.get("inferred") and not ops and not wells and not inf.get("core_rules") and not names and not st.get("blocks") \
            and not any(cols.get(k) for k in ("items", "skipped", "candidates", "conflicts")):
        return []
    lines = ["", "## What the reading inferred (the documents are silent)", ""]
    if st.get("inferred"):
        lines.append(f"Storeys: {st.get('count')} from **{str(st.get('rule')).replace('_', ' ')}** (confidence "
                     f"{st.get('confidence')})" + (" - **a guess**: " + str(st.get("guess_note")) if st.get("guess")
                                                   else "") + ".")
        lines += ["", "| inferred storey | label | reason |", "|---|---|---|"]
        for i in st["inferred"]:
            lines.append(f"| {i['level_id']} | {i['label']} | {str(i['reason']).replace('|', '/')}"
                         + ("" if i.get("built", True) else " (not built)") + " |")
        lines += ["", "| evidence rung | count | what it found |", "|---|---|---|"]
        for r in st.get("ladder") or []:
            lines.append(f"| {r['rung']} | {r['count'] if r['count'] else '-'} | {str(r['note']).replace('|', '/')} |")
        gf = st.get("ground_floor") or {}
        if gf.get("dropped"):
            lines.append(f"\nGround floor: cantilevered balconies left out ({', '.join(d['id'] for d in gf['dropped'])}):"
                         f" {gf['dropped'][0]['reason']}.")
        cut = gf.get("cut") or {}
        if cut:
            lines.append(f"\nGround floor cut to the drawn footprint: {len(cut.get('rooms_cut') or [])} room(s) cut, "
                         f"{len(cut.get('rooms_dropped') or [])} left out, {len(cut.get('windows_moved') or [])} window(s) "
                         f"moved onto the new facade (adjusted_by_ai), {len(cut.get('openings_dropped') or [])} opening(s) "
                         f"of the removed band dropped.")
            if cut.get("openings_dropped"):
                lines += ["", "| dropped opening | type | wall | reason |", "|---|---|---|---|"]
                for d in [x for x in cut["openings_dropped"] if isinstance(x, dict)][:12]:
                    lines.append(f"| {d.get('id')} | {d.get('type')} | {d.get('wall_id')} | "
                                 f"{str(d.get('reason')).replace('|', '/')} |")
            band = cut.get("removed_band") if isinstance(cut.get("removed_band"), dict) else {}
            if band:
                lines.append("\nRemoved with the band: " + "; ".join(
                    f"{k} {', '.join(map(str, v[:8]))}{' ...' if len(v) > 8 else ''}" for k, v in band.items()
                    if k != "survivors" and isinstance(v, list) and v) + (
                    f"; **survivors: {band['survivors']}**" if band.get("survivors") else "") + ".")
        if gf.get("entrance"):
            lines.append(f"\nEntrance: {gf['entrance']['reason']}.")
        if st.get("roof"):
            lines.append(f"\nRoof: {st['roof']} (inferred).")
        if st.get("open_point"):
            op = st["open_point"]
            lines.append(f"\nOpen point {op['key']} ({op['severity']}): {op['question']}; default {op['default']}, "
                         f"choices {op['options']} (brief `storeys: N`).")
    from wenart.sheets import blocks as BK
    lines += BK.report_lines(st.get("blocks"), "### Blocks (the plans of different blocks are never stacked)")
    lines += column_lines(cols)
    if ops:
        lines += ["", f"Windows and doors inferred (the plans draw none; sizes: {inf.get('window_sizes') or '-'}):", "",
                  "| level | windows | doors | party walls (no window) |", "|---|---|---|---|"]
        for lid in sorted(ops, key=lambda k: (len(k), k)):
            lines.append(f"| {lid} | {ops[lid]['windows']} | {ops[lid]['doors']} | "
                         f"{', '.join((inf.get('party_walls') or {}).get(lid) or []) or '-'} |")
    if inf.get("below_ground"):
        lines.append(f"\nBelow ground (no window inferred): {', '.join(inf['below_ground'])}.")
    if wells:
        lines.append("\nLight wells (open-air voids through the storeys, never rooms): "
                     + ", ".join(f"{lid}: {len(ids)}" for lid, ids in sorted((wells.get('rooms') or {}).items()))
                     + f"; {len(wells.get('slab_voids') or [])} slab void(s), {len(wells.get('roof_openings') or [])} "
                       f"roof opening(s).")
    core = inf.get("core") or {}
    for key in ("stair_head", "lift_overrun"):
        if core.get(key):
            lines.append(f"\nCore, {key.replace('_', ' ')}: {core[key]}.")
    rules = inf.get("core_rules") or {}
    if rules:
        lines += ["", "| core rule | count | first reason |", "|---|---|---|"]
        for k, v in rules.items():
            lines.append(f"| {k} | {len(v)} | {str(v[0]).replace('|', '/')[:220]} |")
    if names:
        lines += ["", "### Room names from other storeys", "",
                  "| level | room | size m2 | result | source / votes |", "|---|---|---|---|---|"]
        split = {x["room"]: x for x in names.get("split") or []}
        for x in names.get("named") or []:
            sp = split.get(x["room"])
            lines.append(f"| {x['level_id']} | {x['room']} | {x.get('area_m2') if x.get('area_m2') is not None else '-'} | named '{x['label']}'"
                         f"{' (split vote)' if sp else ''} | {x['of']} on {x['of_level']}"
                         + (f"; dissent: {', '.join(str(v.get('level_id')) + ' ' + str(v.get('label')) for v in sp['dissent'])}" if sp else "")
                         + " |")
        for x in names.get("disagree") or []:
            lines.append(f"| {x['level_id']} | {x['room']} | - | **finding: the storeys disagree, left unnamed** | "
                         + ", ".join(f"{v.get('level_id')} {v.get('label')}" for v in x.get("votes") or []) + " |")
        for x in names.get("unnamed") or []:
            lines.append(f"| {x['level_id']} | {x['room']} | {x.get('area_m2', '-')} | stays unknown | no text, no twin on another storey |")
    return lines


def _trust_text(audit: Optional[dict], abstained: Optional[str]) -> str:
    """Round A: one level's layer trust (the named layers' names against their geometry) for reading_check.md."""
    if abstained:
        return f"; layer trust not measured ({abstained})"
    if not audit or audit.get("layer_trust") is None:
        return ""
    conf = audit.get("conflict") or {}
    worst = sorted(((n, g, nr) for g, d in conf.items() for nr, n in d.items()), reverse=True)[:3]
    return (f"; layer trust {audit['layer_trust']:.0%} ({sum((audit.get('agree') or {}).values())} named strokes agree"
            + (", conflicts: " + ", ".join(f"{n} {g} on a {nr} layer" for n, g, nr in worst) if worst else "") + ")")


def write(out_dir, result: dict) -> Path:
    """``reading_check/reading_check.json`` and ``.md`` in the pipeline output."""
    d = Path(out_dir) / "reading_check"
    d.mkdir(parents=True, exist_ok=True)
    (d / "reading_check.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    adv = (result.get("counts") or {}).get("advisory") or {}
    adv_text = (f" Cross-document checks RC8-RC12, architectural-sense checks RC14, the vision critic RC15 and the "
                f"structural checks RC17, "
                f"advisory: {adv.get('major', 0)} major, {adv.get('minor', 0)} minor, {adv.get('info', 0)} info (not "
                f"in the verdict)." if adv else "")
    shp = (result.get("counts") or {}).get("shape") or {}
    if shp:
        adv_text += (f" Elevation shape RC19 (the drawn sections and elevations against the model built from "
                     f"{result.get('shape_built_from')}), advisory: {shp.get('major', 0)} major, {shp.get('minor', 0)} minor, "
                     f"{shp.get('info', 0)} info (not in the verdict).")
    reg = (result.get("counts") or {}).get("regulations") or {}
    if reg:
        adv_text += (f" Turkish regulation checks RC18 (PAİY, BYKHY), advisory: {reg.get('minor', 0)} minor, "
                     f"{reg.get('info', 0)} info (not in the verdict, not graded).")
    lines = [f"# Reading check: {result.get('project')}", "",
             f"Verdict: **{result['verdict']}** ({result['counts']['critical']} critical, {result['counts']['major']} "
             f"major, {result['counts']['minor']} minor). Levels checked against the drawing: "
             f"{', '.join(result['levels_checked']) or 'none'}; reference {result.get('reference')}.{adv_text}", "",
             "| check | severity | level | finding |", "|---|---|---|---|"]
    order = {"critical": 0, "major": 1, "minor": 2, "info": 3}
    # 4 Nov 2026: RC7's low-confidence places first (the user checks them on the sheets), then by severity; 6 Nov 2026
    # (review): the places sort as numbers (place 5 before place 10)
    def _place(f) -> float:
        try:
            return float(f.get("place") or 0)
        except (TypeError, ValueError):
            return 0.0

    for f in sorted(result["findings"], key=lambda f: (0 if f["check"] == "RC7" else 1, order.get(f["severity"], 3),
                                                       1 if f.get("advisory") else 0, f["check"],
                                                       str(f.get("level_id")), _place(f))):
        lines.append(f"| {f['check']} {f['name']}{' (advisory)' if f.get('advisory') else ''} | {f['severity']}"
                     f"{' (refuted by the agent)' if f.get('status') == AGENT_STATUS else ''} | "
                     f"{f.get('level_id') or '-'} | {f['message'].replace('|', '/')}"
                     f"{' [' + str(f.get('status_reason')) + '; evidence ' + ', '.join(f.get('refuted_by') or []) + ']' if f.get('status') == AGENT_STATUS else ''} |")
    if result.get("notes"):
        lines += ["", "Notes:"] + [f"- {n}" for n in result["notes"]]
    lines += inferred_lines(result.get("inferred") or {})
    conv = result.get("conventions") or {}
    if conv.get("levels"):
        lines += ["", "## What the reading understood about the drawing", "",
                  "| level | placed by | axes | arc sets | axis lines left out | fully below ground |",
                  "|---|---|---|---|---|---|"]
        for lid, c in conv["levels"].items():
            lines.append(f"| {lid} | {c.get('placed_by') or '-'} | {c['axes']} | {c['arc_sets']} | {c['axis_lines']} | "
                         f"{'yes' if c['underground'] else 'no'} |")
        roled = {lid: c["stroke_roles"] for lid, c in conv["levels"].items() if c.get("stroke_roles")}
        if roled:
            lines += ["", "Stroke roles by geometry (round A): strokes on layers that say nothing given a role "
                      "(role_source geometry); the named layers' names checked against their geometry (layer trust: "
                      "agreements over agreements and conflicts):", ""] + [
                f"- {lid}: {r.get('silent_share', 0):.0%} of the strokes silent; "
                + (", ".join(f"{n} {k}" for k, n in (r.get("roles") or {}).items()) or "no role given")
                + (f" (abstained: {r['abstained']})" if r.get("abstained") else "")
                + _trust_text(r.get("audit"), r.get("audit_abstained")) for lid, r in roled.items()]
        lines += ["", "| layer | meaning (by its name) | linetypes | strokes | axis lines |", "|---|---|---|---|---|"]
        for name, c in sorted(conv["layers"].items(), key=lambda kv: -kv[1]["strokes"])[:40]:
            lines.append(f"| {name} | {c['role'] or '-'} | {', '.join(c['linetypes']) or '-'} | {c['strokes']} | "
                         f"{c['axis_lines']} |")
        (d / "conventions.json").write_text(json.dumps(conv, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "reading_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return d
