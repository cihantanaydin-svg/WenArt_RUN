"""The ``sheets`` stage (docs/milestone10.md §1.2, §1.6a, §3.1): what is drawn on every sheet of a project.

What: ``analyse(project_dir, out_dir, answers=None, no_ai=False) -> dict`` splits every sheet into drawing regions,
checks the drawing unit of each CAD document, classifies the regions (title, then geometry, then two AI passes only
for a region neither decided), gives the plans their levels and variants, registers them into one building frame,
reads the heights from the section and the exterior evidence, and writes ``<out>/sheets.json``
(``wenart/schema/sheets.schema.json``, validated before writing), ``<out>/sheets_report.md``,
``<out>/sheets_debug/<file>_<sheet>.png`` and the ``sheet_region`` questions of the undecided regions
(``<out>/sheets/requests.json``, crops in ``<out>/sheets/crops/``; none when title or geometry decided every
region). ``run`` returns the same with what the CLI needs for its exit code (questions without answers, needs
review).

Why: real02 holds four plans and a section on one sheet, drawn in centimetres under a millimetre header; the
pipeline must read each plan on its own, at the right scale, in one frame, with heights from the section.

How: ``read`` -> ``split`` -> ``units_check`` -> ``classify`` -> ``question`` (merge) -> ``levels`` ->
``variants`` -> ``register`` -> ``heights`` -> ``exterior`` -> ``debug`` / ``report``. Regions are numbered
``r<n>`` in the project (documents in order, then sheets, then reading order). Raster pages (images, scanned PDF
pages) are one region each, left to the pipeline's OCR classification (M7). The brief is read through
``wenart.brief.load_brief`` (``variants``, ``ceiling_height``, ``slab_thickness``, ``failed_levels``).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from wenart.sheets import heights as _HT_S11
from wenart.sheets.model import Region, round_box

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema" / "sheets.schema.json"
SHEETS_JSON = "sheets.json"
REPORT_MD = "sheets_report.md"
DEBUG_DIR = "sheets_debug"
QUESTIONS_DIR = "sheets"
NO_PLAN_REASON = "no readable plan region"
TITLE_STOREY_M = (_HT_S11.storey_marks_params()["title_storey_min_m"], _HT_S11.storey_marks_params()["title_storey_max_m"])          # 19 Nov 2026 (review A3, A3C-6): the plans' title floors stand this far a storey apart
#                                      (``levels.model.STOREY_MIN_M`` / ``STOREY_MAX_M``)


TITLE_SECTION_TOL_M = 0.10        # 24 Nov 2026: a section's ground-floor mark this far off the plans' title disagrees


def title_storey_gaps(title_el: dict) -> list:
    """19 Nov 2026 (review A3, A3C-6): the storeys the plans' title floors (storey order -> elevation) put out of a
    storey's height, ``[(order a, order b, metres a storey)]`` for every neighbour pair outside ``TITLE_STOREY_M``
    (pure)."""
    keys = sorted(title_el)
    out = []
    for a, c in zip(keys, keys[1:]):
        step = (float(title_el[c]) - float(title_el[a])) / max(1, c - a)
        if not TITLE_STOREY_M[0] <= step <= TITLE_STOREY_M[1]:
            out.append((a, c, round(step, 2)))
    return out


@dataclass
class Result:
    doc: dict
    pending: list[str] = field(default_factory=list)       # question keys without a complete pair of answers
    questions: int = 0
    review: list[str] = field(default_factory=list)
    regions: list = field(default_factory=list)            # Region objects (in-process use by the pipeline)


def analyse(project_dir, out_dir, answers=None, no_ai: bool = False) -> dict:
    """Analyse a project's sheets and write the outputs; returns the ``sheets.json`` document."""
    return run(project_dir, out_dir, answers=answers, no_ai=no_ai).doc


def _commit() -> str:
    from wenart.ingest.pipeline import pipeline_commit
    return pipeline_commit()


def file_fingerprint(path: Path) -> dict:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return {"size": path.stat().st_size, "sha256": h.hexdigest()}


def inputs_of(project_dir: Path, out_dir=None, agent_pins=None) -> list[dict]:
    """The documents and the brief a ``sheets.json`` was made from (the pipeline re-runs the stage when they
    changed), and the reasoning reader's accepted decisions when there are some (round R1: ``ingest.agent_reading``)."""
    from wenart.ingest.classify import project_documents

    project_dir = Path(project_dir)
    files = list(project_documents(project_dir))
    brief = project_dir / "brief.yaml"
    if brief.is_file():
        files.append(brief)
    out = [{"file": p.relative_to(project_dir).as_posix(), **file_fingerprint(p)} for p in files]
    from wenart.ingest import agent_reading as AGR

    pins = AGR.load(project_dir.name, out_dir, agent_pins)
    if pins:
        out.append({"file": "reading_agent/accepted.json", "digest": AGR.digest(pins)})
    return out


def run(project_dir, out_dir, answers=None, no_ai: bool = False, work_dir=None, debug: bool = True,
        questions: bool = True, agent_pins=None) -> Result:
    from wenart import brief as BR
    from wenart.recognition import answers as A
    from wenart.sheets import classify as CL
    from wenart.sheets import exterior as EX
    from wenart.sheets import heights as HT
    from wenart.sheets import levels as LV
    from wenart.sheets import question as Q
    from wenart.sheets import read as RD
    from wenart.sheets import register as RG
    from wenart.sheets import report as RP
    from wenart.sheets import split as SP
    from wenart.sheets import units_check as UC
    from wenart.sheets import variants as VR

    project_dir = Path(project_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    brief = BR.load_brief(project_dir)
    values = brief["values"]
    conflicts: list[dict] = []
    warnings: list[str] = []
    needs_review: list[dict] = []

    def conflict(kind: str, regions: list, description: str, resolution: str) -> str:
        cid = f"sc_{len(conflicts) + 1:03d}"
        conflicts.append({"id": cid, "kind": kind, "regions": list(regions), "description": description,
                          "resolution": resolution})
        return cid

    docs = RD.read_documents(project_dir, Path(work_dir) if work_dir else out_dir / "converted")
    documents_json, regions, strays_json = [], [], []
    stray_draw: dict[tuple, list] = {}
    for doc in docs:
        units_json = {"insunits": doc.insunits, "metres_per_unit": None, "method": "none", "checks": [],
                      "conflict": None}
        entry = {"file": doc.file, "format": doc.format, "converter": doc.converter, "units": units_json,
                 "sheets": []}
        documents_json.append(entry)
        warnings.extend(doc.warnings)
        if doc.skip_reason:
            entry["skip_reason"] = doc.skip_reason
            if doc.skip_reason.startswith("DWG conversion failed"):
                needs_review.append({"region": None, "file": doc.file, "reason": f"{doc.file}: {doc.skip_reason}"})
            else:
                warnings.append(f"{doc.file}: {doc.skip_reason}")
            continue
        doc_regions: list[Region] = []
        n_doc = sum(len(s.ents) + len(s.texts) for s in doc.sheets)
        frames_all = []
        for sheet in doc.sheets:
            sheet_json = {"id": sheet.id, "space": sheet.space, "box": [0.0, 0.0, 0.0, 0.0], "frames": [],
                          "gap_units": None, "debug_image": None}
            entry["sheets"].append(sheet_json)
            if sheet.raster:
                w, h = sheet.size or (0.0, 0.0)
                sheet.box = (0.0, 0.0, w, h)
                sheet_json["box"] = round_box(sheet.box)
                r = Region(id=f"r{len(regions) + len(doc_regions) + 1}", file=doc.file, sheet=sheet, box=sheet.box,
                           geometry_box=sheet.box, kind="raster")
                r.features = {"raster": True, "note": "raster page: one region; classified and read by the "
                                                      "pipeline's OCR path (M7), not split"}
                r.use, r.ignored_reason = "ignored", "raster page: classified and read by the pipeline's OCR path"
                doc_regions.append(r)
                continue
            if not sheet.ents and not sheet.texts:
                continue
            res = SP.split_sheet(sheet, n_doc)
            sheet_json.update({"box": round_box(res.box), "frames": [{"entity": f["entity"], "box": round_box(f["box"])}
                                                                    for f in res.frames],
                               "gap_units": round(res.gap, 3)})
            frames_all.extend(res.frames)
            for c in res.clusters:
                rid = f"r{len(regions) + len(doc_regions) + 1}"         # unique in the project (§1.6b row 2)
                # The region box is the box of its non-text entities (texts join by their point; a title below the
                # drawing is outside it): what the pipeline clips and what synthetic-07's truth gives.
                doc_regions.append(Region(id=rid, file=doc.file, sheet=sheet, box=c.geometry_box,
                                          geometry_box=c.geometry_box, ents=c.ents, texts=c.texts, frame=c.frame,
                                          kind=c.kind))
            for c, dist in res.strays:
                for e in c.ents:
                    strays_json.append({"file": doc.file, "sheet": sheet.id, "entity": e.id, "type": e.kind,
                                        "layer": e.layer, "box": round_box(e.box), "distance_m": dist,
                                        "reason": _stray_reason(c, n_doc, bool(res.frames))})
                    stray_draw.setdefault((doc.file, sheet.id), []).append((e.box, dist, e.id))
                for t in c.texts:
                    strays_json.append({"file": doc.file, "sheet": sheet.id, "entity": t.id, "type": t.id.split(":")[0],
                                        "layer": t.layer, "box": round_box(t.box), "distance_m": dist,
                                        "reason": _stray_reason(c, n_doc, bool(res.frames))})
            for hid in doc.hidden if sheet.space == "model" else []:
                dist = _hidden_stray(hid, res, doc_regions)
                if dist is not None:
                    strays_json.append({"file": doc.file, "sheet": sheet.id, "entity": hid["id"], "type": hid["type"],
                                        "layer": hid["layer"], "box": round_box(hid["box"]), "distance_m": dist,
                                        "reason": "far outside the frame; on a layer that is off or frozen (not drawn)"
                                        if res.frames else "far from every drawing; on a layer that is off or frozen"})
                    stray_draw.setdefault((doc.file, sheet.id), []).append((tuple(hid["box"]), dist, hid["id"]))

        # Units.
        mpu = None
        if doc.format in ("dxf", "dwg"):
            ur = UC.check_units(doc.insunits, [r for r in doc_regions if r.kind != "raster"], doc.file)
            entry["units"] = ur.to_json()
            mpu = ur.metres_per_unit
            warnings.extend(ur.warnings)
            # 22 Nov 2026 (S5): a drawing whose layer names say nothing gets its layers' roles from their geometry
            # (``ingest.generic.layer_geometry``), registered for every later rule and recorded here
            page0 = next((s.generic_page for s in doc.sheets if getattr(s, "generic_page", None) is not None), None)
            if page0 is not None:
                from wenart.ingest.generic import layer_geometry as LGEO
                geo_roles = LGEO.register(doc.file, page0, unit=mpu)
                if geo_roles is not None:
                    entry["layer_roles_geometry"] = geo_roles
                    warnings.append(f"{doc.file}: the layer names say nothing; the roles of {len(geo_roles)} layer(s) "
                                    f"come from their geometry: " + ", ".join(f"'{k}' {v['role']}" for k, v in
                                                                             sorted(geo_roles.items())))
            if ur.conflict:
                entry["units"]["conflict"] = ur.conflict
                conflict("unit_mismatch", [r.id for r in doc_regions], f"{doc.file}: {ur.conflict}",
                         f"{ur.unit} used (user decision 8 of 8 Oct 2026: >= 2 independent checks agree)")
            if ur.review:
                needs_review.append({"region": None, "file": doc.file, "reason": ur.review})
        elif doc.format == "pdf":
            mpu, method = _pdf_scale(doc)
            entry["units"].update({"metres_per_unit": mpu, "method": method})
        else:
            entry["units"]["method"] = "raster"
        for r in doc_regions:
            r.metres_per_unit = mpu if r.kind != "raster" else None
        CL.mark_sheet_texts(doc_regions)         # 6 Dec 2026 (R26-A): a text on >= 3 regions of a sheet is sheet text
        for sj in entry["sheets"]:
            if mpu is not None and sj["gap_units"] is not None:
                sj["gap_m"] = round(sj["gap_units"] * mpu, 4)
        for s in strays_json:
            if s["file"] == doc.file and isinstance(s["distance_m"], float) and not s.get("_m"):
                s["distance_m"] = round(s["distance_m"] * mpu, 2) if mpu else None
                s["_m"] = True

        # Classes: a title block first (its field texts never make it a plan), then the title, then geometry.
        for r in doc_regions:
            if r.kind == "raster":
                continue
            if CL.is_title_block(r, mpu, r.sheet.frames, r.sheet.gap or 0.0):
                r.features = CL.features(r, mpu)
                CL.by_geometry(r, r.features, r.sheet.frames, r.sheet.gap or 0.0)
                continue
            titled = CL.by_title(r)
            r.features = CL.features(r, mpu)
            if not titled:
                CL.by_geometry(r, r.features, r.sheet.frames, r.sheet.gap or 0.0)
        for r in CL.outside_views(doc_regions):
            warnings.append(f"{r.file} {r.id}: slab bands but no room name, beside sections with rooms: an elevation "
                            f"(inferred)")
        rt = CL.repeated_titles(doc_regions)
        for r in rt["site_plans"]:
            warnings.append(f"{r.file} {r.id}: its title '{(r.title or {}).get('text')}' titles another drawing too and "
                            f"it carries site evidence ({', '.join(CL.site_evidence(r.features, r.cls))}) and does not look like "
                            f"the sheet's plans: the site plan (the title is a key drawing's caption)")
        for r, why in rt["kept"]:
            warnings.append(f"{r.file} {r.id}: its title '{(r.title or {}).get('text')}' titles another drawing too; it "
                            f"stays a plan ({why})")
        for r in rt["schedules"]:
            warnings.append(f"{r.file} {r.id}: '{(r.title or {}).get('text')}' is a schedule of areas, not a plan: "
                            f"{r.features['schedule']['reason']} (class schedule, never a level)")
        for ids, text, resolution in rt["conflicts"]:
            cid = conflict("repeated_title", ids, text, resolution)
            for r in doc_regions:
                if r.id in ids:
                    r.conflicts.append(cid)
        regions.extend(doc_regions)
    for s in strays_json:
        s.pop("_m", None)

    # AI questions and answers: the fall-through of §3.1 item 2 (title, then geometry, then two AI passes). Only a
    # region whose class neither its title nor its geometry decided is asked; a decided region (also one that only
    # lacks its level word: an AI-only answer never makes a plan) costs no question and no model-server start.
    asked = [r for r in regions if r.kind != "raster" and r.class_method not in ("title", "geometry")]
    items: list[dict] = []
    pending: list[str] = []
    qdir = out_dir / QUESTIONS_DIR
    if questions and not asked and (qdir / A.REQUESTS_NAME).is_file():
        # A stale request file of an earlier run must not make the run wait for answers.
        A.write_requests(qdir, project_dir.name, [], crop_version=Q.CROP_VERSION)
    if questions and asked:
        items = Q.requests(asked, qdir)
        A.write_requests(qdir, project_dir.name, items, crop_version=Q.CROP_VERSION)
        if answers is not None:
            models = {}
            try:
                models = A.load_models()
            except OSError:
                pass
            loaded = A.load(Path(answers), items) if isinstance(answers, (str, Path)) else dict(answers)
            missing = Q.merge(asked, loaded, models, conflict, warnings)
            pending = [] if no_ai else missing
        else:
            pending = [] if no_ai else [it["key"] for it in items]
    # round R1 (9 Dec 2026, phase 2 of docs/roadmap_structure.md): the decisions of the reasoning reader that code measured
    # against the drawing (``ingest.agent_reading``): region classes here, storeys through ``assign_levels`` below
    from wenart.ingest import agent_reading as AGR
    pins = AGR.load(project_dir.name, out_dir, agent_pins, warn=warnings.append, project_dir=project_dir)
    agent_outcomes = AGR.apply_classes(regions, pins, warnings) if pins else []
    for r in regions:
        if r.kind != "raster":
            CL.use_of(r)
        for e in r.evidence:
            e.setdefault("region_id", r.id)                 # §1.6b row 19

    # Levels, variants, registration.
    plans = [r for r in regions if r.use == "read" and r.cls in CL.PLAN_CLASSES]
    # real10 (1 Nov 2026): the storeys the sections name tell how many floors a typical floor plan stands for.
    storeys = LV.storey_words([r for r in regions if r.cls == "section" and r.use == "heights"])
    # 3 Nov 2026 (real09): the storeys' floor elevations on the sections place the plans titled by an elevation
    roof_detail: dict = {}                    # round S17: what the section that named the roof storey says (``roof_storey.read``)
    storey_el = LV.storey_elevations([r for r in regions if r.cls == "section"], warnings, detail=roof_detail)
    # 3 Nov 2026: the user's levels of the plans the drawing gives no level title (the brief's plan_levels)
    agent_levels = AGR.user_levels(regions, pins) if pins else []
    LV.assign_levels(plans, needs_review, warnings, storeys, storey_el,
                     user_levels=list(values.get("plan_levels") or []) + agent_levels)
    if pins:
        agent_outcomes += AGR.level_outcomes(regions, agent_levels, pins, warnings)
    # 13 Dec 2026 (structure round S1, real19: the plans of two blocks were stacked into one house): every plan is matched to its
    # block by the drawing's own evidence; the plans of different blocks are never stacked (wenart/sheets/blocks.py)
    from wenart.sheets import blocks as BK
    blocks_json = BK.resolve(plans, regions, docs, values, warnings, conflict, project_dir, needs_review=needs_review,
                             decisions=AGR.block_decisions(pins, regions) if pins else None)
    if pins:
        agent_outcomes += AGR.block_outcomes(pins, blocks_json, warnings, regions)
    from wenart.schema import contracts as CT
    CT.enforce(CT.check_blocks(blocks_json), "sheets: the block record")
    CT.enforce([x for r in regions for x in CT.check_carried_texts(getattr(r, "carried_texts", None), f"{r.id}/carried_texts")],
               "sheets: the labels a typical floor plan carries")
    # 6 Dec 2026 (round S1, real14: '(+21.50) TERAS KAT PLANI' and '(+24.00) TERAS KAT PLANI' became one level): plans of
    # one label whose level marks are a storey apart are two storeys (wenart/sheets/copies.py)
    from wenart.sheets import copies as CP
    storey_splits = CP.split_storeys(plans, conflict, warnings, needs_review)
    # 6 Nov 2026 (real21, user: "all floors needs to be done"): the storeys the documents do not draw, counted by the
    # evidence ladder; the top drawn plan stands for them through the typical-floor copies (wenart/sheets/storeys.py)
    from wenart.sheets import storeys as ST
    storeys_json = ST.infer(plans, regions, docs, values, warnings, conflict, storeys, project_dir,
                            agent=AGR.storey_decisions(pins, regions) if pins else None, blocks=blocks_json)
    if pins:
        agent_outcomes += AGR.storey_outcomes(pins, storeys_json, warnings, regions)
    levels_json, variants_json = VR.group(plans, values.get("variants", "all"), conflict, warnings,
                                          plan_copies=values.get("plan_copies") or None)
    BK.tag_levels(blocks_json, levels_json)               # round S15: the block of every level (a project holds buildings, not storeys)
    read_plans = [r for r in plans if r.use == "read" and r.level is not None]
    multi = multi_region(regions) or bool((storeys_json or {}).get("inferred"))
    reference = _reference(read_plans, levels_json, warnings)
    outlines = {}
    if not multi:
        # One drawing per page (M2-M9 projects): every level keeps its own frame (the pipeline's page records).
        reference = None
    if reference is not None and reference.metres_per_unit:
        registrable = [r for r in read_plans if r.metres_per_unit]
        outlines = RG.register(registrable, reference, conflict, warnings)
        if pins:
            # round R2 (9 Dec 2026): the reasoning reader's accepted stacking anchors place the storeys the rule reader laid off their
            # core (``agent_reading.pin_registration`` through ``register.pin_level``), before the stairs are checked against them
            agent_outcomes += AGR.pin_registration(registrable, reference, outlines, pins, warnings)
        RG.stairs_check(registrable, conflict, warnings)
        _polyline_note(registrable, warnings)
    for r in read_plans:
        cad = r.sheet.generic_page is not None and r.sheet.generic_page.source_kind == "dxf"
        if not r.metres_per_unit and cad and not any(n["file"] == r.file for n in needs_review):
            # A PDF's scale comes from its dimension texts in the generic core (M7); a CAD document needs a unit.
            needs_review.append({"region": r.id, "file": r.file,
                                 "reason": f"{r.file} {r.id}: plan without a drawing unit (missing scale)"})
    if not read_plans and not any(r.kind == "raster" for r in regions):
        needs_review.append({"region": None, "file": None, "reason": NO_PLAN_REASON})

    # Heights and exterior.
    sections = [r for r in regions if r.use == "heights" and r.cls == "section"]
    base_levels = [{"id": lv["id"], "order": lv["order"], "kind": lv["kind"]} for lv in levels_json]
    ref_extent = None
    if reference is not None and reference.id in outlines:
        b = outlines[reference.id].bounds
        # The outline's box and the extent most of it reaches (an entrance step outside the walls left out).
        ref_extent = [(b[2] - b[0], b[3] - b[1]), RG.wall_extent(outlines[reference.id])]
        # 27 Nov 2026 (audit fix round 4, R06): the reference extent is the building's outline, never a sheet frame
        # drawn round the plan (its frame lines left out, ``register.building_extent``)
        if RG.frame_stack_ids(reference):
            ext = RG.building_extent(reference)
            if ext is not None:
                warnings.append(f"sections: the reference plan {reference.id} is drawn in a frame: the cut-axis check "
                                f"uses its building outline {ext[0][0]:.2f} x {ext[0][1]:.2f} m, not the frame "
                                f"{ref_extent[0][0]:.2f} x {ref_extent[0][1]:.2f} m")
                ref_extent = ext
    if len(sections) > 1:
        # 4 Nov 2026 (real07, user: "There are lots of details on how the roofing should have been ... why you are not
        # using it to design the roof?"): the site plan, titled by a section mark among its thumbnails, came first and
        # gave heights no storey can have and a flat roof; the drawn sections A-A and B-B were never read. The
        # section whose width fits the plans and whose heights are storeys is read first (``_section_fit``).
        ranked = sorted(sections, key=lambda r: _section_fit(r, base_levels, ref_extent, values))
        if ranked[0] is not sections[0]:
            warnings.append(f"sections: {ranked[0].id} read for the heights before {sections[0].id} (its width fits "
                            f"the plans and its heights are storeys)")
        sections = ranked
    section_geom = None
    if sections:
        sec = sections[0]
        section_geom = getattr(sec, "_section", None)
        if len(sections) > 1:
            warnings.append(f"{len(sections)} sections: heights from {sections[0].id}; "
                            f"{', '.join(s.id for s in sections[1:])} not read for heights")
    cut = RG.cut_line(read_plans, sections[0]) if sections and reference is not None and outlines else None
    if cut is not None and cut.get("method") == "cut_marks":
        warnings.append(f"section {sections[0].id}: its cut marks '{cut['letter']}' found by their geometry on "
                        f"{cut['region']} (no line on a cut-line layer): the cut runs along {cut['axis']} at "
                        f"{cut['at']:.2f} m" + (" (a jogged cut: the middle of its two marks)" if cut.get("jogged") else "")
                        + ("" if cut["flipped"] is not None else
                                                "; the triangles do not say which way it looks (flipped unknown)"))
    heights_json, hw = HT.heights(section_geom, base_levels, ref_extent, values,
                                  sections[0].file if sections else None, conflict, cut)
    named_lines = []
    if storey_el:
        # 3 Nov 2026 (real09): the storeys the sections name at their floor marks set the floor heights
        named_lines = HT.apply_storey_marks(heights_json, base_levels, storey_el,
                                            float(values.get("slab_thickness", 0.20)),
                                            sections[0].file if sections else None, sections[0].id if sections else None)
        hw += named_lines
    if section_geom is not None and section_geom.mpu and not any(ln.startswith("heights from") for ln in named_lines):
        hw += _marks_first(heights_json, base_levels, section_geom, read_plans, levels_json, values,
                           sections[0], warnings, conflict)
    # 27 Nov 2026 (audit fix round 5b, R22): what the section draws per storey, for the storeys no plan draws
    from wenart.sheets import section_evidence as SEV
    try:
        heights_json["section_evidence"] = SEV.read(section_geom, heights_json, cut)
    except Exception as exc:  # noqa: BLE001 - logged: the copied storeys are then not checked against the section
        heights_json["section_evidence"] = None
        warnings.append(f"section evidence not read ({type(exc).__name__}: {exc}): the copied storeys are not checked "
                        f"against the section")
    heights_json.pop("_mark_frame", None)
    heights_json.pop("_bands", None)
    hw += HT.high_ground(heights_json, base_levels)
    bad = HT.implausible(heights_json, base_levels)
    if bad:
        # 4 Nov 2026 (real07): heights no storey can have are not used; the floors take the assumed defaults
        heights_json["levels"], heights_json["slabs"] = [], []
        HT._assumed_levels(heights_json, base_levels, float(values.get("ceiling_height", 2.70)),
                           float(values.get("slab_thickness", 0.20)), f"the section's heights are no storeys ({bad})")
        hw.append(f"the section's heights are no storeys ({bad}): the floors take the assumed heights")
        warnings.append(f"the section's heights are no storeys ({bad}): the floors take the assumed heights")
        line = HT.reject_roof(heights_json, f"the section's heights are no storeys ({bad})")   # round 5b, R07 e
        if line:
            hw.append(line)
            warnings.append(line)
    # 13 Nov 2026 (coordinator, real13: "a building's entrance never disappears"; its plans print each storey's floor in
    # the title, 'ZEMİN (+2.50 KOTU)', '1.(+5.20 KOTU)' ... '3.BODRUM (-5.50 KOTU)', and the ground floor's own floor mark
    # agrees, while the section's storey marks were no storeys and their datum +3.70 stood 1.20 m off every plan): when
    # the floors take the assumed heights and the plans' titles print one floor elevation each for the ground floor and
    # at least one other storey, those are the floors (vector, the plans' own statement), the ground floor's is building
    # z 0 and the datum of the plans' relative marks (it replaces a datum of the storey marks that were no storeys)
    # 19 Nov 2026 (review A3, A3C-6: a bare '98,50' right of '1.KAT PLANI' became that floor, a 98.5 m storey): only an
    # elevation printed in the title itself (``title_elevations``, not the bare-number fallback), and every storey
    # ``TITLE_STOREY_M`` above the one below, else the titles set nothing (a warning)
    title_el, title_rid = {}, {}
    for lv in levels_json:
        rr = next((p for p in read_plans if p.id == lv.get("base_region")), None)
        el = LV.title_elevations(rr.title["text"]) if rr is not None and rr.title else None
        if el is not None and abs(el[1] - el[0]) < 0.005 and lv.get("order") is not None:
            title_el[lv["order"]], title_rid[lv["order"]] = float(el[0]), rr.id
    floors_assumed = not any((e.get("floor_z") or {}).get("method") == "vector" for e in heights_json.get("levels") or [])
    odd = title_storey_gaps(title_el)
    if floors_assumed and 0 in title_el and len(title_el) >= 2 and odd:
        line = ("the plans' title elevations give no storeys (" + "; ".join(
            f"storey {a} to {c}: {st:+.2f} m a storey" for a, c, st in odd) + f"; every storey {TITLE_STOREY_M[0]:.1f}-"
            f"{TITLE_STOREY_M[1]:.1f} m above the one below): the floors keep the assumed heights")
        hw.append(line)
        warnings.append(line)
    if odd and len(title_el) >= 2:
        # 15 Dec 2026 (round S11): a mark that contradicts the stacking is a conflict, listed with the marks that lost
        # (it was only a warning, and only when the ground floor printed a mark)
        for a, c, st in odd:
            conflict("level_mark_mismatch", [title_rid.get(a, ""), title_rid.get(c, "")],
                     f"the plans' title marks {float(title_el[a]):+.2f} (storey {a}) and {float(title_el[c]):+.2f} (storey {c}) "
                     f"stand {st:+.2f} m a storey apart (storeys are {TITLE_STOREY_M[0]:.1f}-{TITLE_STOREY_M[1]:.1f} m)",
                     "the plans' title marks are no one frame, so none of them is used as a floor; "
                     + ("the floors keep the assumed heights" if floors_assumed else "the floors a section gave keep their heights"))
    # 24 Nov 2026 (review of f706c8a1, real13: once the section's bands were matched by height its storey marks were no
    # longer 'no storeys', and their ground floor +3.70 stood 1.20 m off the plans' titles '+2.50 KOTU' and the ground
    # floor's own floor mark): the floor elevations the plans' titles print outrank a section's storey marks whose
    # ground floor disagrees with them (the plan's own statement)
    marks_disagree = bool(storey_el) and 0 in storey_el and 0 in title_el and \
        abs(float(storey_el[0]) - float(title_el[0])) > TITLE_SECTION_TOL_M
    if marks_disagree and 0 in title_el and len(title_el) >= 2 and not odd:
        hw.append(f"the section's storey marks put the ground floor at {float(storey_el[0]):+.2f}, the plans' titles at "
                  f"{float(title_el[0]):+.2f}: the titles win")
        heights_json["levels"], heights_json["slabs"] = [], []
        HT._assumed_levels(heights_json, base_levels, float(values.get("ceiling_height", 2.70)),
                           float(values.get("slab_thickness", 0.20)), "the section's storey marks disagree with the "
                                                                      "plans' titles")
        floors_assumed = True
        # 27 Nov 2026 (round 5b, R07 e): the section's roof stays: its z 0 is the ground floor's band in both frames
        # (only the printed value of that floor disagrees), so its roof heights are not in a rejected frame
    if floors_assumed and 0 in title_el and len(title_el) >= 2 and not odd:
        old_datum = heights_json.get("datum")
        heights_json["datum"] = None
        lines = HT.apply_storey_marks(heights_json, base_levels, title_el, float(values.get("slab_thickness", 0.20)),
                                      read_plans[0].file if read_plans else None, title_rid[0],
                                      rule="plan_title_marks", source="the floor elevations the plans' titles print")
        if any(ln.startswith("heights from") for ln in lines):
            if isinstance(old_datum, dict) and heights_json.get("datum") is not None:
                lines.append(f"datum {float(old_datum.get('value') or 0.0):+.2f} (the storey marks that were no storeys) "
                             f"replaced by the ground floor's title {title_el[0]:+.2f}")
        else:
            heights_json["datum"] = old_datum
        hw += lines
        warnings.extend(lines)
    # 6 Dec 2026 (round S1, real14's roof plan '(+24.00)'): a floor the heights only assume, whose plan's title prints a
    # level mark a storey step above a read floor that also prints one, takes that mark (``heights.fill_title_marks``)
    lines = HT.fill_title_marks(heights_json, base_levels, title_el, read_plans[0].file if read_plans else None, title_rid)
    hw += lines
    warnings.extend(lines)
    # 15 Dec 2026 (round S11): a storey whose plan prints no mark, among storeys whose plans print one (or the ground floor
    # prints none), takes the storey height the marks measure, not the default (``heights.place_unmarked_storeys``)
    if not odd:
        lines = HT.place_unmarked_storeys(heights_json, base_levels, title_el, float(values.get("slab_thickness", 0.20)),
                                          read_plans[0].file if read_plans else None, title_rid)
        hw += lines
        warnings.extend(lines)
    # 20 Nov 2026 (pre-pod review R03-01): floors still assumed take the storey pitch the CAD file's unused section
    # blocks of the same building give (``storeys.dwg_rung``), inferred
    floors_assumed = not any((e.get("floor_z") or {}).get("method") == "vector" for e in heights_json.get("levels") or [])
    if floors_assumed and (storeys_json or {}).get("pitch_m"):
        lines = HT.apply_pitch(heights_json, base_levels, float(storeys_json["pitch_m"]),
                               float(values.get("slab_thickness", 0.20)), read_plans[0].file if read_plans else None,
                               "the storey pitch of the drawing's unused section blocks of the same building")
        hw += lines
        warnings.extend(lines)
    # 17 Dec 2026 (structure round S13, "use of AI models"): the storey lines the reasoning reader pointed at (``elevation_feature``, each measured
    # against the drawing and the datum by ``reading_agent.verify``) pin the heights that only an assumption holds; the rule reader's own pitch
    # (the next block) is the fallback
    pin_pitch, pin_done = None, False
    if pins and AGR.storeys_all_assumed((e.get("floor_z") or {}).get("method") for e in heights_json.get("levels") or []):
        pin_pitch = AGR.elevation_pitch(pins)
        if pin_pitch:
            lines = HT.apply_pitch(heights_json, base_levels, float(pin_pitch["pitch_m"]), float(values.get("slab_thickness", 0.20)),
                                   read_plans[0].file if read_plans else None,
                                   f"the storey lines the reasoning reader pointed at on the drawn elevations ({', '.join(pin_pitch['decisions'])})",
                                   rule=AGR.ELEVATION_PITCH_RULE, evidence=pin_pitch["evidence"])
            pin_done = bool(lines)
            hw += lines
            warnings.extend(lines)
    if pins:
        agent_outcomes += AGR.elevation_outcomes(pins, pin_pitch, pin_done, warnings)
    # 17 Dec 2026 (structure round S13, user: "focus on structure shape"): floors that are still the assumed 3.00 m (no section, no
    # plan marks, no block pitch) take the storey pitch the drawn elevation's storey lines measure, inferred with their evidence
    # (``elevation_shape.storey_pitch``; the assumed pitch is the last resort)
    if AGR.storeys_all_assumed((e.get("floor_z") or {}).get("method") for e in heights_json.get("levels") or []):
        try:
            from wenart.sheets import elevation_shape as ESH
            ep = ESH.pitch_from_regions([r for r in regions if r.cls == "elevation" and r.kind != "raster"])
            if ep:
                lines = HT.apply_pitch(heights_json, base_levels, float(ep["pitch_m"]), float(values.get("slab_thickness", 0.20)),
                                       read_plans[0].file if read_plans else None,
                                       f"the storey lines of the drawn elevation {ep['view']} ({ep['floors']} floors)",
                                       rule=ESH.RULE_PITCH, evidence=ep["evidence"])
                hw += lines
                warnings.extend(lines)
        except Exception as exc:  # noqa: BLE001 - logged: the floors keep the assumed pitch
            warnings.append(f"heights: the elevation's storey lines were not read ({type(exc).__name__}: {str(exc)[:160]})")
    # real10 (1 Nov 2026): a roof terrace floor on top: its parapet and stair house heights from the section's marks.
    if any(lv.get("roof_terrace") for lv in levels_json) and sections:
        rt = LV.roof_terrace_heights(sections)
        if rt is not None:
            heights_json["roof_terrace"] = rt
            warnings.append(f"roof terrace: floor mark {rt['floor_mark']:+.2f}, parapet "
                            + (f"{rt['parapet_height']:.2f} m" if rt["parapet_height"] is not None else "not marked")
                            + ", stair house " + (f"{rt['house_height']:.2f} m" if rt["house_height"] is not None
                                                  else "not marked") + " (section level marks)")
    if multi:
        warnings.extend(hw)
    # 27 Nov 2026 (audit fix round 5b, R23): the rings a roof-terrace plan's lines close (the building stage picks its
    # drawn edge: ``terrace_ring.choose``)
    from wenart.sheets import terrace_ring as TRG
    for lv in levels_json:
        if not lv.get("roof_terrace"):
            continue
        rr = next((p for p in read_plans if p.id == lv.get("base_region")), None)
        if rr is None:
            continue
        try:
            lv["edge_rings"] = TRG.rings(rr)
        except Exception as exc:  # noqa: BLE001 - logged: the terrace then takes the floor below's outline
            warnings.append(f"roof terrace {lv.get('id')}: its drawn rings not read ({type(exc).__name__}: {exc})")
    top_plan = None
    if levels_json:
        top_level = max(levels_json, key=lambda lv: lv["order"])
        top_plan = next((r for r in read_plans if r.id == top_level["base_region"]), None)
    elevations = [r for r in regions if r.cls == "elevation" and r.use == "exterior"]
    sites = [r for r in regions if r.cls == "site_plan" and r.use == "exterior"]
    roof_plans = [r for r in regions if r.cls == "roof_plan" and r.use == "exterior"]
    # 27 Nov 2026 (audit fix round 4, R06): a reference plan drawn in a frame: its building outline (frame left out)
    bld_outline = RG.building_outline_m(reference) if reference is not None and reference.id in outlines \
        and RG.frame_stack_ids(reference) else None
    from wenart.sheets import roof_hint as RH
    roof_hint_json = RH.build(regions, docs)             # round S8 (review 1): the roof words of every region, whatever its class
    exterior_json = EX.exterior(top_plan, section_geom, elevations, sites,
                                outlines.get(reference.id) if reference is not None else None, conflict, warnings,
                                reference=reference if reference is not None and reference.id in outlines else None,
                                heights=heights_json, plans=read_plans, outlines=outlines, roof_plans=roof_plans,
                                building_outline=bld_outline, sections=sections, cut=cut, roof_hint=roof_hint_json)
    exterior_json["roof_hint"] = roof_hint_json
    # round S17 (17 Dec 2026, D21 R2): the roof storey the sections name at its floor mark (wenart/sheets/roof_storey.py)
    from wenart.sheets import roof_storey as RSY
    roof_storey_json = RSY.read(roof_detail, storey_el, heights_json, levels_json, read_plans,
                                sections[0].file if sections else None)
    if roof_storey_json is not None:
        CT.enforce(CT.check_roof_storey(roof_storey_json), "sheets: the roof storey record")
        if storeys_json is None:
            storeys_json = {"count": None, "rule": None, "inferred": [], "note": "no storey is inferred"}
        storeys_json["roof_storey"] = roof_storey_json
        warnings.append(f"roof storey ({roof_storey_json['status']}): {roof_storey_json['reason']}")
    if exterior_json.get("roof") is not None:
        feats = EX.roof_features(exterior_json["roof"], roof_hint_json, exterior_json.get("openings_seen") or [], roof_storey_json,
                                sections[0].file if sections else None)
        if feats:
            CT.enforce(CT.check_roof_features(feats), "sheets: the roof features")
            exterior_json["roof"]["roof_features"] = feats
            warnings.append("roof features listed, not built: " + "; ".join(f"{f['kind']} {f.get('text') or f.get('region_id')}" for f in feats))
    if multi and not elevations:
        warnings.append("no elevation drawn: facade materials and outside openings are not drawn (facade empty)")

    # Debug images.
    if debug:
        for entry, doc in zip(documents_json, docs):
            for sj in entry["sheets"]:
                sheet = next((s for s in doc.sheets if s.id == sj["id"]), None)
                sheet_regions = [r for r in regions if r.file == doc.file and r.sheet is sheet and r.kind != "raster"]
                if sheet is None or not sheet_regions:
                    continue
                from wenart.building import slugify
                from wenart.sheets import debug as DB
                name = f"{slugify(doc.file)}_{sheet.id}.png"
                mpu = entry["units"].get("metres_per_unit") or 1.0
                DB.sheet_image(sheet, sheet_regions,
                               [(b, d * mpu, e) for b, d, e in stray_draw.get((doc.file, sheet.id), [])],
                               out_dir / DEBUG_DIR / name)
                sj["debug_image"] = f"{DEBUG_DIR}/{name}"

    doc_json = {
        "schema_version": "1.0", "kind": "sheets", "project": project_dir.name,
        "created_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "code_commit": _commit(),
        "inputs": inputs_of(project_dir, out_dir, agent_pins),
        "multi_region": multi,
        "documents": documents_json, "regions": [region_json(r) for r in regions], "stray": strays_json,
        "levels": levels_json, "variants": variants_json, "heights": heights_json, "exterior": exterior_json,
        "storeys": storeys_json, "completion": ST.completion_record(regions, docs), "storey_splits": storey_splits,
        "conflicts": conflicts, "warnings": list(dict.fromkeys(warnings)), "needs_review": needs_review,
        "questions": len(items), "answers": str(answers) if isinstance(answers, (str, Path)) else None,
    }
    if blocks_json:
        doc_json["blocks"] = blocks_json                  # 13 Dec 2026 (round S1): only a drawing that names two blocks
    if pins:
        doc_json["agent_reading"] = {"model": pins.get("model"), "round": pins.get("round"), "source": pins.get("_path"),
                                     "outcomes": agent_outcomes}
    errors = validation_errors(doc_json)
    if errors:
        doc_json["warnings"].extend(f"schema: {e}" for e in errors[:20])
        doc_json["needs_review"].append({"region": None, "file": None,
                                         "reason": "sheets.json failed schema validation"})
    (out_dir / SHEETS_JSON).write_text(json.dumps(doc_json, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    RP.write_report(doc_json, out_dir / REPORT_MD, pending)
    return Result(doc=doc_json, pending=pending, questions=len(items),
                  review=[n["reason"] for n in doc_json["needs_review"]], regions=regions)


def _marks_first(heights_json: dict, base_levels: list, section_geom, read_plans: list, levels_json: list,
                 values: dict, section_region, warnings: list, conflict: Optional[Callable] = None) -> list[str]:
    """27 Nov 2026 (audit fix round 4, R06; a section region holding two sections and two elevations gave a 7.82 m
    ground floor from its slab bands while it printed ±0.00, +0.50, +3.20, +3.50 ... and the plans' floor marks were
    +0.50 and +3.50): a section's level marks come before its slab bands. When the bands give no storeys, do not match
    the plans, or give a house storey over ``heights.HOUSE_STOREY_MAX_M`` that no mark confirms
    (``heights.marks_first_reasons``), the plans' own floor marks that the section prints set the storeys (rule
    ``section_plan_marks``) and the section's marks a slab under the next floor their ceilings. 27 Nov 2026 (audit fix
    round 4b): the frame's z 0 is the ground floor's own floor mark (from its plan when the section does not print it;
    no ground floor mark: the printed marks set nothing, defect 5); a house storey over the limit that no mark can
    replace refuses only itself and the storeys above it (``heights.refuse_storeys``; a conflict is listed, defect 4);
    bands that give no storeys at all are left to the caller (every floor assumed). Returns the lines (logged)."""
    from wenart.sheets import heights as HT
    from wenart.sheets import levels as LV

    n = len(base_levels)
    nb = len(section_geom.bands or [])
    why = HT.marks_first_reasons(heights_json, base_levels, section_geom, nb not in (n, n + 1))
    if not why:
        return []
    marks = {}
    for lv in levels_json:
        if lv.get("typical") and lv.get("id") != (lv.get("typical") or {}).get("levels", [lv.get("id")])[0]:
            continue                                  # a typical plan's copies print its first storey's marks
        r = next((p for p in read_plans if p.id == lv.get("base_region")), None)
        if r is None or lv.get("order") is None or lv.get("order") in marks:
            continue
        try:
            marks[lv["order"]] = LV.floor_mark(r)
        except Exception as exc:  # noqa: BLE001 - a plan without readable marks gives none (logged, round 4b)
            marks[lv["order"]] = None
            warnings.append(f"section {section_region.id}: the floor mark of plan {r.id} ({lv.get('id')}) could not "
                            f"be read ({type(exc).__name__}: {exc}): its storey takes no plan floor mark")
    el = HT.plan_marks_on_section(section_geom, marks)
    lead = f"section {section_region.id}: its level marks come before its slab bands ({'; '.join(why)})"
    base_from_plan = False
    if el and 0 not in el:
        if marks.get(0) is not None:
            el = dict(el)
            el[0] = float(marks[0])
            base_from_plan = True
        else:
            warnings.append(f"{lead}: the ground floor's own floor mark is known neither on the section nor on its "
                            f"plan: the printed marks ({', '.join(f'{v:+.2f}' for v in sorted(el.values()))}) have no "
                            f"z 0 and set no storey")
            el = {}
    if el:
        slab = float(values.get("slab_thickness", 0.20))
        heights_json["levels"], heights_json["slabs"] = [], []
        HT._assumed_levels(heights_json, base_levels, float(values.get("ceiling_height", 2.70)), slab,
                           "not printed on the section")
        lines = HT.apply_storey_marks(heights_json, base_levels, el, slab, section_region.file, section_region.id,
                                      rule=HT.PLAN_MARKS_RULE, source="the plans' floor marks the section prints")
        if base_from_plan:
            gid = next((lv["id"] for lv in base_levels if lv.get("order") == 0), None)
            g = next((e for e in heights_json.get("levels") or [] if e.get("level_id") == gid), None)
            if g is not None and isinstance(g.get("floor_z"), dict):
                g["floor_z"]["note"] = "its plan's own floor mark (not printed on the section): building z 0"
            lines = [ln.replace(f"{gid}: floor {float(marks[0]):+.2f} m (section mark)",
                                f"{gid}: floor {float(marks[0]):+.2f} m (its plan's own floor mark, not printed on "
                                f"the section)") for ln in lines]
        lines += HT.ceilings_from_marks(heights_json, base_levels, section_geom, el, section_region.file,
                                        section_region.id)
        out = [lead + ": " + "; ".join(lines)]
    elif HT.implausible(heights_json, base_levels) is None and HT.tall_storeys(heights_json, base_levels,
                                                                              section_geom):
        tall = HT.tall_storeys(heights_json, base_levels, section_geom)
        reason = (f"a house storey over {HT.HOUSE_STOREY_MAX_M:.1f} m that no level mark confirms")
        done = HT.refuse_storeys(heights_json, base_levels, [lid for lid, _f in tall],
                                 float(values.get("ceiling_height", 2.70)), float(values.get("slab_thickness", 0.20)),
                                 reason)
        desc = (f"section {section_region.id}: the slab bands give " + ", ".join(f"{lid} {ftf:.2f} m floor to floor"
                                                                                for lid, ftf in tall)
                + f" (over {HT.HOUSE_STOREY_MAX_M:.1f} m) and no level mark, in the datum's frame, stands at the floor "
                  f"above; no plan floor mark is printed on it")
        res = (f"refused: {', '.join(done)} take the assumed heights (the storeys below keep the drawn ones)")
        if conflict is not None:
            conflict("level_mark_mismatch", [section_region.id], desc, res)
        out = [f"{lead}: no plan floor mark is printed on it; {res}"]
    else:
        out = []                                      # no storeys at all: the caller assumes every floor
    warnings.extend(out)
    return out


def multi_region(regions: list) -> bool:
    """True when a sheet holds >= 2 plan regions, or a section, elevation, roof plan or site plan is drawn: the
    project is read region by region in one registered frame (M10). Otherwise every page is one plan (M2-M9)."""
    from wenart.sheets import storeys as ST

    per_sheet: dict[tuple, int] = {}
    for r in regions:
        # 3 Nov 2026 (real20: two buildings on one sheet, the user's brief leaving one out): a plan the brief leaves
        # out still makes the sheet one of regions, so the other plan is read by its region (and its sheet's unit)
        if r.use == "read" or "plan_levels" in str(getattr(r, "ignored_reason", "") or "") \
                or str(getattr(r, "ignored_reason", "") or "").startswith(ST.OTHER_BLOCK):
            per_sheet[(r.file, r.sheet.id)] = per_sheet.get((r.file, r.sheet.id), 0) + 1
    return any(n >= 2 for n in per_sheet.values()) or any(r.use in ("heights", "exterior") for r in regions)


def _polyline_note(plans: list, warnings: list) -> None:
    """Report (never fix) the largest drawn polylines of registered plans whose sizes differ by more than 5 cm
    (real02: the dwelling outline is 7.19 x 10.50 m in the basement, 7.59 x 10.50 m on the ground floor)."""
    sized = [(r, r.features.get("largest_polyline")) for r in plans]
    sized = [(r, p) for r, p in sized if p and p.get("size_m")]
    if len(sized) < 2:
        return
    sizes = {tuple(sorted(p["size_m"])) for _, p in sized}
    lo = min(min(s) for s in sizes), min(max(s) for s in sizes)
    hi = max(min(s) for s in sizes), max(max(s) for s in sizes)
    if max(hi[0] - lo[0], hi[1] - lo[1]) <= 0.05:
        return
    def one(r, p) -> str:
        shape = "closed" if p["closed"] else f"open, ends {p['ends_m']:.2f} m apart"
        return (f"{r.id} ({(r.level or {}).get('id')}) {p['entity']} on {p['layer']} {p['size_m'][0]:.2f} x "
                f"{p['size_m'][1]:.2f} m ({shape})")

    listed = "; ".join(one(r, p) for r, p in sized)
    residuals = ", ".join(f"{r.id} {r.registration.get('residual_m')}" for r, _ in sized
                          if r.registration and r.registration.get("method") not in ("reference", None))
    warnings.append(f"the largest drawn polylines of the plans differ in size: {listed}; the registered outlines "
                    f"(all long strokes, columns included) give residuals {residuals or '-'} m; each level is kept "
                    f"as drawn")


def _stray_reason(cluster, n_doc: int, framed: bool) -> str:
    share = cluster.size / max(n_doc, 1) * 100.0
    where = "far outside the frame" if framed else "far from every other drawing"
    return f"{where}, {cluster.size} entit{'y' if cluster.size == 1 else 'ies'} ({share:.2f} % of the document)"


def _hidden_stray(hid: dict, res, regions: list) -> Optional[float]:
    """Distance (source units) of a not-drawn entity that lies outside every frame (or far from every region)."""
    from wenart.sheets.model import box_distance, in_box
    from wenart.sheets.split import STRAY_FAR

    b = tuple(hid["box"])
    c = ((b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0)
    drawn = [r for r in regions if r.kind != "raster"]
    if not drawn:
        return None
    dist = min(box_distance(b, r.box) for r in drawn)
    if res.frames:
        if any(in_box(c, f["box"]) for f in res.frames):
            return None
        return dist
    sizes = [max(r.box[2] - r.box[0], r.box[3] - r.box[1]) for r in drawn]
    if dist > STRAY_FAR * statistics.median(sizes):
        return dist
    return None


def _pdf_scale(doc) -> tuple[Optional[float], str]:
    """A PDF's scale from its scale notes (``ÖLÇEK 1/100``) when every page that has one agrees; else none (the
    generic core reads the scale from the dimension texts, M7)."""
    from wenart.ingest.model import METRES_PER_POINT, parse_scale_text

    ratios = {parse_scale_text(t.text) for s in doc.sheets for t in s.texts if parse_scale_text(t.text)}
    if len(ratios) == 1:
        return next(iter(ratios)) * METRES_PER_POINT, "pdf_scale_text"
    return None, "none"


def _section_fit(region, base_levels: list, ref_extent, values: dict) -> tuple:
    """The rank of a section for the heights (lower first, pure but for the heights it reads): 0 when its heights
    are storeys and its width fits the plans, 1 when only one holds, 2 when neither; the drawing's order breaks ties
    (a stable sort)."""
    geom = getattr(region, "_section", None)
    if geom is None:
        return (3,)
    seen: list = []
    try:
        out, _w = HT.heights(geom, base_levels, ref_extent, values, region.file,
                             lambda kind, *a, **k: seen.append(kind) or "x", None)
    except Exception:  # noqa: BLE001 - a section the heights cannot read ranks last
        return (3,)
    out.pop("_mark_frame", None)
    bad = HT.implausible(out, base_levels) is not None
    misfit = "section_width_mismatch" in seen
    return (int(bad) + int(misfit),)


def _reference(plans: list, levels: list, warnings: Optional[list] = None) -> Optional[Region]:
    """The base ground-floor plan, else the lowest base plan. 6 Dec 2026 (round R26-A): a plan with walls only (the wall test,
    or wall face pairs of at least a third of the bases' median), never a region whose walls are not there; when no base
    shows walls the old choice stands. 7 Dec 2026 (review): a warning when the filter moves the reference away from the
    ground-floor base, or when it falls back to a base with no walls."""
    bases = []
    for lv in levels:
        r = next((p for p in plans if p.id == lv["base_region"]), None)
        if r is not None and r.metres_per_unit:
            bases.append((lv["order"], r))
    if not bases:
        return None
    pairs = sorted(int((r.features or {}).get("wall_pairs") or 0) for o, r in bases)
    third = (pairs[len(pairs) // 2] if len(pairs) % 2 else (pairs[len(pairs) // 2 - 1] + pairs[len(pairs) // 2]) / 2.0) / 3.0
    walled = [(o, r) for o, r in bases
              if (r.features or {}).get("wall_test") or (third > 0 and int((r.features or {}).get("wall_pairs") or 0) >= third)]
    chosen = walled or bases
    ground = [r for o, r in chosen if o == 0]
    ref = ground[0] if ground else min(chosen, key=lambda x: x[0])[1]
    if warnings is not None:
        old_ground = [r for o, r in bases if o == 0]
        first = old_ground[0] if old_ground else min(bases, key=lambda x: x[0])[1]
        if not walled:
            warnings.append(f"{ref.file} {ref.id}: no level base shows walls (wall test, or wall face pairs of a third of "
                            f"the bases' median); the registration reference is the old choice, a plan with no walls")
        elif ref is not first:
            warnings.append(f"{ref.file} {ref.id}: the registration reference is not the ground-floor base {first.id}: "
                            f"{first.id} shows no walls (wall test none, {int((first.features or {}).get('wall_pairs') or 0)} "
                            f"wall face pairs against a third of the bases' median {third:.0f})")
    return ref


def region_json(r: Region) -> dict:
    mpu = r.metres_per_unit
    w, h = r.box[2] - r.box[0], r.box[3] - r.box[1]
    return {
        "id": r.id, "file": r.file, "sheet": r.sheet.id, "page": r.sheet.page, "box": round_box(r.box),
        "box_m": [round(w * mpu, 3), round(h * mpu, 3)] if mpu else None, "entities": r.n_entities,
        "frame": r.frame, "class": r.cls, "class_method": r.class_method,
        "class_confidence": round(float(r.class_confidence), 3), "status": r.status, "title": r.title,
        "features": _jsonable(r.features), "level": r.level, "variant_group": r.variant_group, "variant": r.variant,
        "variant_slug": r.variant_slug, "variant_gloss": r.variant_gloss, "ai": r.ai, "metres_per_unit": mpu,
        "transform_to_building": r.transform_to_building, "registration": r.registration, "use": r.use,
        "ignored_reason": r.ignored_reason, "evidence": r.evidence, "conflicts": r.conflicts,
        **({"carried_texts": r.carried_texts} if getattr(r, "carried_texts", None) else {}),
    }


def _jsonable(value):
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items() if not k.startswith("_")}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, float):
        return round(value, 4)
    return value


def validation_errors(doc: dict) -> list[str]:
    import jsonschema

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = jsonschema.Draft202012Validator(schema)
    return [f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in validator.iter_errors(doc)]


def load(out_dir) -> Optional[dict]:
    """``<out>/sheets.json`` or None."""
    path = Path(out_dir) / SHEETS_JSON
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
