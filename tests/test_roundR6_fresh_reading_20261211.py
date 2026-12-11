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
No pod, no model, no network.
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
    rc2 = lambda c: sorted((f["level"], f["severity"], f["message"]) for f in c["findings"] if f.get("check") == "RC2")        # noqa: E731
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
