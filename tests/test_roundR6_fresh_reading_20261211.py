"""Round R6, cause 1 (11 Dec 2026, phase 2 of ``docs/roadmap_structure.md``): one ``accepted.json``, one reading, whichever process reads it.

Round 5 of real19 published six door-pair stacking anchors that mirror the upper storeys. ``apply``'s re-run (the stages in ONE process) read the
file as ``ready, 0 critical``; the pre-flight (the pod's own path: fresh processes) read the SAME file with 3 critical and 205 major findings. The
cause was not the replay of a stored pin: ``page_mirror.mirror_page`` changed the strokes of the page IN PLACE, and a page's strokes are shared with
the page cache of ``dxf_generic`` (a copy of a page keeps its objects). So in the process that mirrored a storey every later read of that drawing
(the reading check after the ingest) saw the mirrored drawing, or, clipped to its region, nothing (a check made blind by the cache); a fresh process
read the drawing as drawn, laid it on the building by a transform that maps the MIRRORED page, and found every wall 178 m off.

The rule: a page record the ingest mirrored carries its frame (``mirrored``), every reader that lays the source drawing on the building mirrors it
the same way (``page_mirror.as_built``), the mirror never touches a shared object, and the gate reads each file the way the pod does and refuses a
file whose fresh-process reading has more critical findings than ``apply``'s (``gate.fresh_compare``, ``publish``).

The test case is the synthetic project ``synthetic-43-storey-twice`` with its first-floor plan drawn as the mirror image of the ground floor's.

What the case proves, and what it does not (review pass 1 of round R6, finding 11): it proves PATH consistency: one ``accepted.json`` read inside
``apply`` and in fresh processes gives the same transforms, the same page records and the same self-check. It does not prove that the pinned first floor
STACKS on the ground floor: the plan is drawn mirrored about its vertical middle (an ``x`` mirror in drawing units), the pins register it through the
pre-pin turn of 180 degrees, so the transform the ingest keeps is a reflection in ``y`` (page record ``mirrored: y``) while the pair's flip is recorded
as ``x`` ("MIRRORED about the vertical axis" in the outcome), and the stair room of the first floor stands about 4.7 m from the ground floor's. RC2 did
not report it then; round R8 (cause 4, ``tests/test_roundR8_fit_reach_20261212.py``) adds the stair-core check of a pinned storey and reports it. No pod, no model, no network.
"""
from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

import pytest

from wenart import reading_check as RC
from wenart import sheets as SH
from wenart.ingest import dxf_generic as DG
from wenart.ingest import pipeline as P
from wenart.ingest.generic import page_mirror as PM
from wenart.reading_agent import apply as AP
from wenart.reading_agent import gate as GT
from wenart.schema import contracts as C

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "projects" / "synthetic-43-storey-twice"
needs_43 = pytest.mark.skipif(not BASE.exists(), reason="projects/synthetic-43-storey-twice not present")
PLAN_BOXES = ((3000, 4000, 4200, 4900), (3000, 1000, 4200, 1900))      # the first-floor plans of the sheet (r3, r7)
AXIS_X = 3600.0                                                          # the drawing mirrored about x = 3600 (the plan's own middle)


# ---------------------------------------------------------------------------------------------------- the shared page cache
def _tiny_dxf(path: Path) -> None:
    import ezdxf

    d = ezdxf.new("R2010")
    m = d.modelspace()
    m.add_lwpolyline([(100, 100), (900, 100), (900, 600), (100, 600)], close=True)
    m.add_line((300, 100), (300, 600))
    m.add_text("SALON", dxfattribs={"insert": (400, 300), "height": 20})
    d.saveas(path)


def test_a_mirrored_page_leaves_the_cached_drawing_as_drawn(tmp_path):
    f = tmp_path / "t.dxf"
    _tiny_dxf(f)
    one = DG.read_page(str(f), "t.dxf")
    drawn = [list(s.pts) for s in one.strokes]
    texts = [tuple(t.box) for t in one.texts]
    assert PM.mirror_page(one, "x") is True
    assert [list(s.pts) for s in one.strokes] != drawn, "the page itself is mirrored"
    two = DG.read_page(str(f), "t.dxf")                        # the next reader of the same file in this process
    assert [list(s.pts) for s in two.strokes] == drawn and [tuple(t.box) for t in two.texts] == texts, \
        "the page cache still holds the drawing as drawn: a mirror never changes a shared object"


def test_the_mirror_of_a_registered_transform_is_one_rule():
    assert PM.kind_of([-0.01, 0, 5.0, 0, 0.01, 1.0]) == "x" and PM.kind_of([0.01, 0, 5.0, 0, -0.01, 1.0]) == "y"
    assert PM.kind_of([0.01, 0, 5.0, 0, 0.01, 1.0]) is None and PM.kind_of([-0.01, 0, 5.0, 0, -0.01, 1.0]) is None
    assert PM.kind_of([0.01, 0.002, 5.0, 0, 0.01, 1.0]) is None and PM.kind_of(None) is None
    rec = type("R", (), {"region_id": "r4", "region_transform": [-0.01, 0, 5.0, 0, 0.01, 1.0]})()
    assert P._region_mirror(rec) == "x"
    assert P._region_mirror(type("R", (), {"region_id": None, "region_transform": [-0.01, 0, 5.0, 0, 0.01, 1.0]})()) is None


# ---------------------------------------------------------------------------------------------------- a mirrored two-storey plan
def _mirrored_project(dst: Path) -> Path:
    """``synthetic-43-storey-twice`` with the first-floor plans drawn as the mirror image (about their own vertical middle) of the ground floor's."""
    import ezdxf
    from ezdxf import bbox
    from ezdxf.math import Matrix44

    dst.mkdir(parents=True)
    shutil.copy(BASE / "brief.yaml", dst / "brief.yaml")
    d = ezdxf.readfile(BASE / "plan.dxf")
    m = Matrix44.translate(-AXIS_X, 0, 0) @ Matrix44.scale(-1, 1, 1) @ Matrix44.translate(AXIS_X, 0, 0)
    for e in list(d.modelspace()):
        try:
            ext = bbox.extents([e])
        except Exception:                                                                              # noqa: BLE001
            continue
        if ext.has_data and any(b[0] <= ext.center.x <= b[2] and b[1] <= ext.center.y <= b[3] for b in PLAN_BOXES):
            e.transform(m)
    d.saveas(dst / "plan.dxf")
    return dst


def _apply_tf(tf, p):
    return (tf[0] * p[0] + tf[1] * p[1] + tf[2], tf[3] * p[0] + tf[4] * p[1] + tf[5])


def _unapply_tf(tf, q):
    det = tf[0] * tf[4] - tf[1] * tf[3]
    x, y = q[0] - tf[2], q[1] - tf[5]
    return ((tf[4] * x - tf[1] * y) / det, (-tf[3] * x + tf[0] * y) / det)


def _accepted(project: str, sheets_doc: dict) -> dict:
    """Two door-pair anchors (ground floor r2 = first floor r3) that say the first floor is the mirror image of the ground floor, as the reader
    would propose them: the places of the upper plan are the lower plan's, mirrored in the frames the sheets stage laid them in."""
    regions = {r["id"]: r for r in sheets_doc["regions"]}
    lo, up = regions["r2"], regions["r3"]
    pa = [(1300.0, 4300.0), (1900.0, 4650.0)]                                   # two places of the ground floor (drawing units)
    low_b = [_apply_tf(lo["transform_to_building"], p) for p in pa]
    cx = sum(q[0] for q in low_b) / 2.0
    up_b = [(2.0 * cx - q[0] + 1.0, q[1] + 2.0) for q in low_b]                  # the same two things on the upper plan: mirrored, moved (1, 2) m
    pb = [_unapply_tf(up["transform_to_building"], q) for q in up_b]

    def anchor(r, level, thing, at):
        return {"thing": thing, "kind": "opening", "level": level, "region": r["id"],
                "pin": {"box": list(r["box"]), "title": None, "file": "plan.dxf"}, "at": [round(at[0], 3), round(at[1], 3)]}
    flip = {"with": ["a1", "a2"], "axis_deg": 90.0, "ok": True, "applied": True, "kind": "x", "residual_m": 0.0, "pivot": [0.0, 0.0],
            "why": "the mirror lifts the overlap of the drawn walls"}
    rows = []
    for i in (0, 1):
        rows.append({"id": f"a{i + 1}", "kind": "stacking_anchor", "points_at": [f"t{i}0", f"t{i}1"], "answer": {"levels": ["L0", "L1"]},
                     "reason": "the same entrance door on both floors; the core is drawn as a mirror copy", "message": "a1 and a2 say L1 is the mirror image of L0",
                     "confidence": 0.75, "label": "inferred", "verdict": "accepted_inferred", "decided_by": "agent", "model": "test reader",
                     "round": 1, "changes_draft": True,
                     "effect": {"op": "stacking_anchor", "levels": ["L0", "L1"], "things": [f"t{i}0", f"t{i}1"], "measured": True,
                                "anchor_a": anchor(lo, "L0", f"t{i}0", pa[i]), "anchor_b": anchor(up, "L1", f"t{i}1", pb[i]),
                                "pair_flip": dict(flip), "mirrored": True}})
    return {"version": 1, "project": project, "round": 1, "model": "test reader", "reading_commit": None, "documents": {}, "packet_source": "fresh",
            "decided_by": "agent", "decisions": rows, "rejected": [], "vetoed": [], "dropped_inherited": [],
            "counts": {"accepted": 2, "from_documents": 0, "inferred": 2, "inherited": 0, "vetoed": 0, "dropped_inherited": 0, "changes_draft": 2, "rejected": 0}}


@pytest.fixture(scope="module")
def case(tmp_path_factory):
    root = tmp_path_factory.mktemp("r6c1")
    pd = _mirrored_project(root / "projects" / "mirrored-43")
    out0 = root / "sheets_only"
    sheets_doc = SH.run(pd, out0, no_ai=True).doc
    doc = _accepted("mirrored-43", sheets_doc)
    assert C.check_accepted(doc) == [], C.check_accepted(doc)
    accepted = root / "accepted.json"
    accepted.write_text(json.dumps(doc), encoding="utf-8")
    # path A: ``apply``'s own re-run, the stages inside this process (its page cache is warm from the sheets run above)
    rerun = root / "apply" / "rerun"
    res = AP.rerun("mirrored-43", doc, rerun, projects_dir=pd.parent)
    # path B: the pod's own path, fresh processes, the file found as the pipeline finds a published one
    fresh, how = GT.fresh_run(root / "gate", "mirrored-43", accepted, rerun, pd.parent, 1)
    return {"root": root, "pd": pd, "doc": doc, "accepted": accepted, "rerun": rerun, "fresh": fresh, "res": res, "how": how}


def _j(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


@needs_43
def test_the_pin_mirrors_the_upper_storey_and_the_record_carries_its_frame(case):
    outs = {o["id"]: o for o in case["res"]["sheet_outcomes"]}
    assert outs["a1"]["outcome"] == "applied" and outs["a1"]["changed"]["mirrored"] is True, outs
    b = _j(case["rerun"] / "building.json")
    pages = {p["region_id"]: p for d in b["documents"] for p in d["pages"] if p.get("region_id")}
    assert pages["r3"].get("mirrored") in ("x", "y"), "the page record of a mirrored storey says it was mirrored"
    # the frames as they stand: the page is a reflection in y (the pre-pin turn of 180 degrees composed with the x mirror), the pair's flip says x
    assert pages["r3"]["mirrored"] == "y" and "vertical axis" in outs["a1"]["message"], (pages["r3"]["mirrored"], outs["a1"]["message"][:120])
    assert not pages["r2"].get("mirrored"), "the storey below is read as drawn"
    assert C.check_building(b) == []


@needs_43
def test_one_accepted_file_gives_the_same_transforms_through_apply_and_through_the_pod_path(case):
    for name in ("sheets.json", "building.json"):
        a, f = _j(case["rerun"] / name), _j(case["fresh"] / name)
        if name == "sheets.json":
            ta = {r["id"]: (r.get("transform_to_building"), (r.get("registration") or {}).get("method")) for r in a["regions"]}
            tf = {r["id"]: (r.get("transform_to_building"), (r.get("registration") or {}).get("method")) for r in f["regions"]}
        else:
            ta = {(d["file"], p.get("region_id")): (p.get("transform_to_building"), p.get("mirrored")) for d in a["documents"] for p in d["pages"]}
            tf = {(d["file"], p.get("region_id")): (p.get("transform_to_building"), p.get("mirrored")) for d in f["documents"] for p in d["pages"]}
        assert ta == tf, f"{name}: the level transforms differ between apply's re-run and the pod's path"
    a, f = _j(case["rerun"] / "building.json"), _j(case["fresh"] / "building.json")
    for k in ("walls", "openings", "rooms", "levels"):
        assert len(a[k]) == len(f[k]), k


@needs_43
def test_one_accepted_file_gives_the_same_self_check_through_apply_and_through_the_pod_path(case):
    ca, cf = _j(case["rerun"] / "reading_check" / "reading_check.json"), _j(case["fresh"] / "reading_check" / "reading_check.json")
    assert ca["counts"] == cf["counts"] and ca["verdict"] == cf["verdict"], (ca["counts"], cf["counts"])
    rc2 = lambda c: sorted((f.get("level_id"), f["severity"], f["message"]) for f in c["findings"] if f.get("check") == "RC2")        # noqa: E731
    assert rc2(ca) == rc2(cf), "the stacking check reads the mirrored storey the same way in both processes"
    assert not [f for f in cf["findings"] if f["severity"] == "critical"]


@needs_43
def test_the_check_run_alone_on_the_rerun_reads_the_drawing_as_the_ingest_built_it(case):
    """The old failure in one line: the check, run in a fresh call over the finished output, found the mirrored storey 178 m off."""
    res = RC.check(case["rerun"])
    assert res["counts"]["critical"] == 0, [f["message"] for f in res["findings"] if f["severity"] == "critical"]
    pages = RC.level_pages(_j(case["rerun"] / "building.json"))
    assert pages["L1"]["region"] == "r3" and pages["L1"]["mirrored"] in ("x", "y") and "mirrored" not in pages["L0"]


@needs_43
def test_a_reader_that_ignores_the_record_reads_the_mirrored_storey_another_way(case, monkeypatch):
    """The wrong case itself: the check without the frame the record carries lays the unmirrored drawing on the mirrored page's transform."""
    monkeypatch.setattr(PM, "as_built", lambda page, mirrored: page)
    wrong = RC.check(case["rerun"])
    monkeypatch.undo()
    right = RC.check(case["rerun"])
    keys = lambda r: sorted((f.get("check"), f.get("level"), f.get("severity")) for f in r["findings"])          # noqa: E731
    assert keys(wrong) != keys(right) and wrong["counts"] != right["counts"], "ignoring the record changes the reading of the mirrored storey"


@needs_43
def test_the_gate_compares_the_pod_path_with_the_rerun_and_holds_when_they_agree(case):
    cmp_ = GT.fresh_compare(case["root"] / "gate", "mirrored-43", case["accepted"], case["rerun"], case["pd"].parent, 1)
    assert cmp_["evaluated"] is True and cmp_["worse"] == [], cmp_
    assert cmp_["critical_fresh"] == cmp_["critical_applied"] == 0 and cmp_["how"] == "kept"


@needs_43
def test_a_fresh_reading_with_more_critical_findings_is_not_published(case, tmp_path):
    """``publish`` refuses a file the pod's path reads worse than ``apply``'s re-run (the round-5 case: 0 critical against 3)."""
    work = tmp_path / "work"
    rdir = work / "mirrored-43" / "round1"
    (rdir / "apply").mkdir(parents=True)
    shutil.copyfile(case["accepted"], rdir / "apply" / "accepted.json")
    (rdir / "apply" / "apply.json").write_text("{}", encoding="utf-8")
    sha = GT.sha256_of(rdir / "apply" / "accepted.json")
    from wenart.reading_agent import standing as ST

    pubd = tmp_path / "results"
    gate = {"holds": True, "self_check": {"evaluated": True}, "accepted_sha256": sha, "published": {"evaluated": True, "published": None},
            "fresh": {"evaluated": True, "critical_fresh": 3, "critical_applied": 0, "new_critical": []}}
    (rdir / GT.GATE_NAME).write_text(json.dumps(gate), encoding="utf-8")
    assert ST.published_path("mirrored-43", pubd) is None
    with pytest.raises(ValueError, match="pod's own path has 3 critical"):
        AP.publish(work, "mirrored-43", 1, results_dir=pubd)
    assert not (pubd / "mirrored-43" / "accepted.json").exists()
    gate2 = copy.deepcopy(gate)
    gate2["fresh"] = {"evaluated": False}
    (rdir / GT.GATE_NAME).write_text(json.dumps(gate2), encoding="utf-8")
    with pytest.raises(ValueError, match="lacks the reading of the pod's own path"):
        AP.publish(work, "mirrored-43", 1, results_dir=pubd)
    gate3 = {k: v for k, v in gate.items() if k != "fresh"}
    (rdir / GT.GATE_NAME).write_text(json.dumps(gate3), encoding="utf-8")
    with pytest.raises(ValueError, match="lacks the reading of the pod's own path"):
        AP.publish(work, "mirrored-43", 1, results_dir=pubd)
    gate["fresh"] = {"evaluated": True, "critical_fresh": 0, "critical_applied": 0, "new_critical": []}
    (rdir / GT.GATE_NAME).write_text(json.dumps(gate), encoding="utf-8")
    assert AP.publish(work, "mirrored-43", 1, results_dir=pubd)["published"].endswith("accepted.json")


def test_the_threshold_is_named_in_the_defaults_and_in_the_builtin_set():
    import yaml

    from wenart.brief import DEFAULTS_PATH
    from wenart.reading_agent import BUILTIN

    data = yaml.safe_load(Path(DEFAULTS_PATH).read_text(encoding="utf-8"))["reading_agent"]
    for k in ("fresh_critical_slack", "fresh_run_timeout_s"):
        assert k in BUILTIN and data[k] == BUILTIN[k], k


# ---------------------------------------------------------------------------------------------------- readers as built (review pass 1, findings 5 and 7)
def _page_record(building: dict, region: str):
    for d in building["documents"]:
        for pg in d["pages"]:
            if pg.get("region_id") == region:
                return d, pg
    raise AssertionError(region)


def _rooms_in_raster(case, region: str) -> tuple:
    """(rooms of the page's level whose centre lies in the raster ``plan_crop`` draws for the page, rooms with a label)."""
    from wenart import geometry as G
    from wenart.vision_check import plan_crop as PC

    b = _j(case["rerun"] / "building.json")
    d, pg = _page_record(b, region)
    raster = PC.load_raster(d, pg, case["pd"] / "plan.dxf")
    to_page = G.invert_affine(pg["transform_to_building"])
    W, H = raster.image.size
    inside = total = 0
    for r in b["rooms"]:
        if r.get("level_id") != pg["level_id"] or not r.get("label"):
            continue
        poly = r["polygon"]
        px, py = raster.to_pixels(G.apply_affine(to_page, (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))))
        total += 1
        inside += int(0 <= px <= W and 0 <= py <= H)
    return inside, total


@needs_43
def test_plan_crop_lays_the_mirrored_storey_on_its_own_raster(case):
    """Every room centre of the mirrored storey (r3) maps onto the raster of the drawing as the ingest read it, as the storey below (r2) does."""
    below, n_below = _rooms_in_raster(case, "r2")
    above, n_above = _rooms_in_raster(case, "r3")
    assert n_below >= 3 and below == n_below
    assert n_above >= 3 and above == n_above, f"{above}/{n_above} room centres of the mirrored storey land on its plan_crop raster"


@needs_43
def test_the_debug_image_of_the_mirrored_storey_carries_its_overlay(case):
    import numpy as np
    from PIL import Image

    def coloured(region):
        a = np.asarray(Image.open(next((case["rerun"] / "debug").glob(f"*_{region}.png"))).convert("RGB")).astype(int)
        return int(((abs(a[..., 0] - a[..., 1]) > 40) | (abs(a[..., 1] - a[..., 2]) > 40)).sum())
    assert coloured("r2") > 0
    assert coloured("r3") > 0, "the detected elements are drawn on the mirrored drawing, not beside it"


@needs_43
def test_the_vector_measure_reads_the_mirrored_page_as_built(case, monkeypatch):
    """``vector_measure.retrofit`` reads the source page of a level through the page record: a mirrored one goes through ``as_built``."""
    from wenart.reading_check import vector_measure as VM
    seen = []
    real = PM.as_built
    monkeypatch.setattr(PM, "as_built", lambda page, mirrored: (seen.append(mirrored), real(page, mirrored))[1])
    b = _j(case["rerun"] / "building.json")
    _, pg = _page_record(b, "r3")
    reg = next(r for r in _j(case["rerun"] / "sheets.json")["regions"] if r["id"] == "r3")
    entry = {"id": "e1", "set": "s", "project": "mirrored-43", "folder": "f", "level": pg["level_id"], "box": list(reg["box"]),
             "tf": list(pg["transform_to_building"]), "facts": {"rooms": [], "walls": [], "openings": []}}
    out = case["root"] / "vm_inputs"
    (out / "f").mkdir(parents=True, exist_ok=True)
    try:
        VM.retrofit({"entries": [entry], "texts": []}, out, readings={"f": case["rerun"]}, log=lambda *a: None)
    except Exception:                                                                                # noqa: BLE001 - only the page read is under test
        pass
    assert pg["mirrored"] in seen


def test_the_audit_reads_a_mirrored_pdf_page_as_built(monkeypatch, tmp_path):
    from wenart.audit import plan_vs_model as PVM
    from wenart.ingest import cad_pdf
    marker = object()
    seen = []
    monkeypatch.setattr(cad_pdf, "read_page", lambda *a, **k: marker)
    monkeypatch.setattr(PVM.SR if hasattr(PVM, "SR") else __import__("wenart.ingest.generic.stroke_roles", fromlist=["x"]), "read_like_reading", lambda p: p)
    monkeypatch.setattr(PM, "as_built", lambda page, mirrored: (seen.append((page, mirrored)), page)[1])
    got = PVM._read_vector_page({"format": "pdf", "file": "a.pdf"}, {"page": 1, "mirrored": "x"}, tmp_path / "a.pdf")
    assert got is marker and seen == [(marker, "x")]


# ---------------------------------------------------------------------------------------------------- the pod's path is the pre-flight's (finding 8)
def test_the_fresh_reading_of_a_project_with_committed_answers_runs_pipeline_final(tmp_path):
    """Review pass 1 of round R6 (finding 8): ``synthetic-02`` has committed recognition answers (``results/recognition/synthetic-02``), so the pod's path
    makes ``pipeline_final`` after the pipeline's questions; the gate's fresh reading runs the pre-flight's own stage functions and does too."""
    from wenart.reading_agent import fresh as FR
    if not (ROOT / "projects" / "synthetic-02").exists() or not (ROOT / "results" / "recognition" / "synthetic-02").exists():
        pytest.skip("synthetic-02 or its committed answers are not present")
    (tmp_path / "rerun").mkdir()
    (tmp_path / "rerun" / "sheets.json").write_text(json.dumps({"code_commit": FR.head()}), encoding="utf-8")
    acc = tmp_path / "accepted.json"
    acc.write_text(json.dumps({"version": 1, "project": "synthetic-02", "round": 1, "decisions": []}), encoding="utf-8")
    run, how = GT.fresh_run(tmp_path / "gate", "synthetic-02", acc, tmp_path / "rerun", None, 1)
    assert how == "run" and (run / "reading_check" / "reading_check.json").is_file()
    final = _j(run / "run" / "pipeline_final.json")
    assert final["stage"] == "pipeline_final" and final["status"] in ("ok", "warning"), final["status"]
    assert (run / "run" / "recognize.json").is_file()
