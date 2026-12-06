"""6 Dec 2026, round W1 ("a part not built is not built at all"; rule switch ``part_refused_whole``; lesson UL702): a wall
part rule R1 refuses is refused whole. None of its walls, openings, stairs, labels, texts or dimensions enters the level;
the level is closed, marked and judged on the built parts only (RC7 no longer says "building walls form N separate
parts"); the part stays as evidence in ``building["wall_parts"]`` (outline, box, counts, ids, plan crop, question, answer)
and in the decision log; the brief answers the question (``wall_parts``: this_floor builds it as a wing, another_floor,
another_building and variant record it); the structure loop knows the parts (facts, the inventory prompt, the cause
``part_decision``).

Pure cases (the part membership, the review reason, the brief, the facts, the re-kind) and the synthetic class
``synthetic-40-far-repeat`` read through the whole pipeline (CPU, a few seconds each); the real16 reading needs the DWG
converter and several minutes, so it runs only where ``dwg2dxf`` is installed (and the slow marker is selected).
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
SYN40 = ROOT / "projects" / "synthetic-40-far-repeat"
SYN14 = ROOT / "projects" / "synthetic-14-elevation-title"


def _read(src: Path, out: Path) -> dict:
    from wenart.ingest import pipeline as PL
    PL.run_project(src, out, no_ai=True)
    return json.loads((out / "building.json").read_text())


@pytest.fixture(scope="module")
def syn40(tmp_path_factory):
    if not (SYN40 / "plan.dxf").exists():
        pytest.skip("synthetic-40 is not generated")
    out = tmp_path_factory.mktemp("w1_syn40")
    return _read(SYN40, out / "on"), out / "on"


def _with_brief(tmp_path: Path, entries: list) -> Path:
    import yaml
    dst = tmp_path / "proj"
    shutil.copytree(SYN40, dst)
    brief = yaml.safe_load((dst / "brief.yaml").read_text()) or {}
    brief["wall_parts"] = entries
    (dst / "brief.yaml").write_text(yaml.safe_dump(brief, allow_unicode=True))
    return dst


def _lv(b, lid="L0"):
    return next(x for x in b["levels"] if x["id"] == lid)


def _count(b, key, lid="L0"):
    return sum(1 for x in b[key] if x["level_id"] == lid)


# ================================================================================================ the rule
def test_a_refused_part_leaves_the_level_whole(syn40):
    b, _out = syn40
    assert _count(b, "walls") == 10 and _count(b, "openings") == 15 and _count(b, "rooms") == 6
    assert not [w for w in b["walls"] if w["start"][0] > 20 or w["end"][0] > 20]           # nothing of the copy at x > 20 m
    assert not [o for o in b["openings"] if o["center"][0] > 20]
    lv = _lv(b)
    assert lv.get("reading_confidence") is None and not lv.get("reading_review")
    assert all(w["exterior"] for w in b["walls"] if w["level_id"] == "L0" and w["thickness"] > 0.2)


def test_the_outer_walls_close_on_the_built_part_alone(syn40):
    b, out = syn40
    assert all("judged again" in w for w in b["warnings"] if "separate parts" in w and "outer walls do not close" in w)
    rc = json.loads((out / "reading_check" / "reading_check.json").read_text())
    assert not [f for f in rc["findings"] if f["check"] == "RC7" and "separate parts" in json.dumps(f)]


def test_the_part_record_keeps_everything_as_evidence(syn40):
    b, out = syn40
    (rec,) = b["wall_parts"]
    assert rec["id"] == "part_L0_2" and rec["level_id"] == "L0" and rec["part"] == 2 and rec["of"] == 2
    assert rec["built"] is False and rec["rule"] == "r1_far_repeat" and rec["repeat_of_main"] is True
    assert rec["counts"]["walls"] == 10 and rec["counts"]["openings"] == 15 and rec["counts"]["labels"] == 6
    assert len(rec["ids"]["walls"]) == 10 and len(rec["ids"]["openings"]) == 15 and len(rec["ids"]["labels"]) == 6
    assert len(rec["outline"]) >= 4 and rec["bbox"][0] > 20 and rec["decided_by"] == "rule" and rec["answer"] is None
    assert "another floor, another building or a variant" in rec["question"]
    assert rec["evidence"] and rec["evidence"][0]["method"] == "vector"
    assert rec["crop"] and (out / rec["crop"]).is_file()
    from wenart import building as B
    assert not [e for e in B.validation_errors(b) if "wall_parts" in str(e)]


def test_needs_review_carries_the_same(syn40):
    b, _out = syn40
    (nr,) = [n for n in b["needs_review"] if n["kind"] == "wall_part_not_built"]
    assert nr["id"] == "part_L0_2" and nr["counts"]["walls"] == 10 and nr["outline"] and nr["bbox"] and nr["crop"]
    assert nr["ids"]["walls"] and nr["built"] is False


def test_the_decision_record_and_the_decisions_inside_the_part(syn40):
    _b, out = syn40
    d = json.loads((out / "reading_check" / "decisions_L0.json").read_text())
    parts = [r for r in d["records"] if r["kind"] == "wall_part"]
    assert {r["id"]: r["rule_answer"] for r in parts} == {"part_L0_1": "main", "part_L0_2": "not_built"}
    assert all(r["decided_by"] == "rule" for r in parts)
    moved = d.get("records_in_unbuilt_parts") or []
    assert moved and all(r["kind"] != "wall_part" for r in moved)
    for r in d["records"]:                                  # no record of the level lies in the refused part
        if r["kind"] != "wall_part":
            pts = [p for p in ([r.get("place")] + list(r.get("line") or [])) if p]
            assert not all(p[0] > 20 for p in pts) or not pts


def test_the_switch_restores_the_old_behaviour(tmp_path, monkeypatch):
    if not (SYN40 / "plan.dxf").exists():
        pytest.skip("synthetic-40 is not generated")
    monkeypatch.setenv("WENART_RULES_OFF", "part_refused_whole")
    b = _read(SYN40, tmp_path / "off")
    assert _count(b, "walls") == 20 and _count(b, "openings") == 30 and _count(b, "rooms") == 6
    assert not b.get("wall_parts")
    assert any("separate parts" in " ".join(_lv(b).get("reading_review") or []) for _ in [0])
    assert _lv(b).get("reading_confidence") == "low"
    assert [n for n in b["needs_review"] if n["kind"] == "wall_part_not_built"]


def test_the_switch_is_a_registered_guard_key_and_on_by_default():
    from wenart.ingest import parts_whole as PW
    from wenart.ingest import rule_guards as RG
    assert "part_refused_whole" in RG.RULES and "part_refused_whole" not in RG.STAGED
    assert PW.active() is True and PW.active({"project": {"brief": {"rules_off": ["part_refused_whole"]}}}) is False


# ===================================================================================== each brief answer
def test_brief_this_floor_builds_the_part_whole_as_a_wing(tmp_path):
    src = _with_brief(tmp_path, [{"level": "L0", "part": 2, "answer": "this_floor"}])
    b = _read(src, tmp_path / "out")
    assert _count(b, "walls") == 20 and _count(b, "openings") == 30 and _count(b, "rooms") == 12
    assert not b.get("wall_parts") and not [n for n in b["needs_review"] if n["kind"] == "wall_part_not_built"]
    d = json.loads((tmp_path / "out" / "reading_check" / "decisions_L0.json").read_text())
    rec = next(r for r in d["records"] if r["id"] == "part_L0_2")
    assert rec["rule"] == "r1_brief_this_floor" and rec["rule_answer"] == "built" and rec["final_answer"] == "this_floor"
    assert rec["decided_by"] == "brief" and rec["brief_key"] == "brief wall_parts[0]" and rec["rule_confidence"] == 1.0
    assert sum(1 for w in b["walls"] if w["level_id"] == "L0" and w["exterior"]) >= 8      # the copy's outer walls too


@pytest.mark.parametrize("answer,floor", (("another_building", None), ("variant", None), ("another_floor", "L1")))
def test_brief_other_answers_leave_the_part_unbuilt_and_record_it(tmp_path, answer, floor):
    entry = {"level": "Zemin Kat", "part": 2, "answer": answer}
    if floor:
        entry["floor"] = floor
    b = _read(_with_brief(tmp_path, [entry]), tmp_path / "out")
    assert _count(b, "walls") == 10 and _count(b, "rooms") == 6                          # nothing of the part built
    (rec,) = b["wall_parts"]
    assert rec["answer"] == answer and rec["decided_by"] == "brief" and rec["brief_key"] == "brief wall_parts[0]"
    assert not [n for n in b["needs_review"] if n["kind"] == "wall_part_not_built"]      # answered: no open question
    d = json.loads((tmp_path / "out" / "reading_check" / "decisions_L0.json").read_text())
    p2 = next(r for r in d["records"] if r["id"] == "part_L0_2")
    assert p2["final_answer"] == answer and p2["decided_by"] == "brief" and p2["rule_answer"] == "not_built"
    if answer == "another_building":
        (blk,) = b["site"]["blocks"]
        assert blk["same_plan_as_main"] is True and blk["main_part"] == "part_L0_1" and blk["built"] is False
        assert blk["position"][0] > 20 and blk["outline"] and blk["source_part"] == "part_L0_2"
        assert "site.blocks" in rec["status"]
    else:
        assert not (b.get("site") or {}).get("blocks")
    if answer == "variant":
        assert rec["status"].startswith("recorded")
    if answer == "another_floor":
        assert rec["floor"] == "L1" and rec["status"].startswith("listed") and rec["target_level"] is None


def test_the_brief_matches_a_part_by_its_place(tmp_path):
    b = _read(_with_brief(tmp_path, [{"level": "L0", "at": [32.0, 4.0], "answer": "this_floor"}]), tmp_path / "out")
    assert _count(b, "rooms") == 12 and _count(b, "walls") == 20
    b = _read(_with_brief(tmp_path / "x", [{"level": "L0", "at": [5.0, 4.0], "answer": "variant"}]), tmp_path / "x" / "o")
    assert _count(b, "walls") == 10 and b["wall_parts"][0]["answer"] is None             # the place is in the main part


def test_a_brief_for_another_level_changes_nothing(tmp_path):
    b = _read(_with_brief(tmp_path, [{"level": "L7", "part": 2, "answer": "this_floor"}]), tmp_path / "out")
    assert _count(b, "walls") == 10 and b["wall_parts"][0]["answer"] is None


def test_the_brief_rule_and_defaults():
    from wenart import brief as BR
    from wenart.ingest import parts_whole as PW
    ok = [{"level": "L0", "part": 2, "answer": "another_floor", "floor": "L1"}, {"level": "L0", "at": [1, 2], "answer": "variant"}]
    assert PW.problem(ok) is None and PW.problem([]) is None and PW.problem(None) is None
    assert PW.problem([{"level": "L0", "part": 2, "answer": "another_floor"}])                      # needs a floor
    assert PW.problem([{"level": "L0", "answer": "variant"}]) and PW.problem([{"part": 1, "answer": "variant"}])
    assert PW.problem([{"level": "L0", "part": 1, "answer": "garden"}]) and PW.problem("variant")
    assert PW.split_answer({"answer": "another_floor: L1"}) == ("another_floor", "L1")
    m = BR.merge_brief({"wall_parts": [{"level": "L0", "part": 0, "answer": "variant"}]})
    assert m["values"]["wall_parts"] == [] and any("wall_parts" in w for w in m["warnings"])        # wrong: the default
    assert BR.merge_brief({})["values"]["wall_parts"] == []
    assert [e["key"] for e in PW.normalise(ok)] == ["brief wall_parts[0]", "brief wall_parts[1]"]
    assert PW.normalise([{"level": "L0"}]) == []


def test_the_room_level_takes_the_brief_for_a_part_beside_the_house():
    """``derive_rooms`` with answers: a far annex is built as a wing on ``this_floor``, kept unbuilt (with the answer on its
    record) on any other answer, and its question is asked only without an answer in the brief."""
    from test_g2_review_20261201 import HOUSE_W, _house_and_annex
    from wenart.ingest import rooms as R
    sh, a, b = _house_and_annex((0.0, False))
    base = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs)
    assert len(base.unbuilt_parts) == 1 and base.unbuilt_parts[0]["outline"] and base.unbuilt_parts[0]["rule"] == "r1_far"
    assert base.unbuilt_parts[0]["bounds"][0] > HOUSE_W and base.built_outlines and base.part_answers_used == []
    yes = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs,
                         part_answers=[{"part": 2, "answer": "this_floor", "key": "k"}])
    assert not yes.unbuilt_parts and len(yes.rooms) == len(base.rooms) + 2 and len(yes.built_outlines) == 2
    assert yes.part_decisions[-1]["decided_by"] == "brief" and yes.part_decisions[-1]["rule"] == "r1_brief_this_floor"
    no = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs,
                        part_answers=[{"part": 2, "answer": "variant", "key": "k"}])
    assert len(no.unbuilt_parts) == 1 and no.unbuilt_parts[0]["brief"]["answer"] == "variant" and len(no.rooms) == len(base.rooms)
    assert no.part_decisions[-1]["final_answer"] == "variant" and no.part_answers_used[0]["at"][0] > HOUSE_W


# ===================================================================================== pure helpers
def _ex(walls=(), openings=(), labels=(), furniture=(), dims=()):
    from wenart.ingest.model import WallItem
    w = [WallItem(start=s, end=e, thickness=0.2, box=[0, 0, 0, 0], entity=f"w{i}", evidence={}) for i, (s, e) in enumerate(walls)]
    o = [SimpleNamespace(center=c, width=0.9, entity=f"o{i}", virtual=False, kind="door", swing_point=None, line=None) for i, c in enumerate(openings)]
    t = [SimpleNamespace(text=x, start=p, box=[p[0], p[1], p[0] + 1, p[1] + 1], entity=f"t{i}") for i, (x, p) in enumerate(labels)]
    f = [SimpleNamespace(center=c, details={}, entity=f"f{i}", type="stair") for i, c in enumerate(furniture)]
    d = [SimpleNamespace(p1=a, p2=b) for a, b in dims]
    return SimpleNamespace(walls=w, openings=o, separators=[], furniture=f, labels=t, texts=[], dimensions=d,
                           transform_to_building=[1, 0, 0, 0, 1, 0], candidates=[], report={}, review=[], reading_review=[],
                           reading_places=[], file="p.dxf", page=1)


def test_members_split_the_elements_by_part_and_keep_the_built_part_untouched():
    from wenart.ingest import parts_whole as PW
    ex = _ex(walls=[((0, 0), (5, 0)), ((30, 0), (35, 0)), ((30, 5), (30, 9)), ((6, 0), (6, 4))],
             openings=[(2, 0), (32, 0), (30, 7)], labels=[("A", (1, 1)), ("B", (31, 1)), ("C", (32, 2))],
             furniture=[(33, 3)], dims=[((30, 1), (34, 1)), ((0, 1), (4, 1))])
    refused = {2: Polygon([(29, -1), (36, -1), (36, 10), (29, 10)])}
    built = [Polygon([(-1, -1), (7, -1), (7, 5), (-1, 5)])]
    found = PW.members(ex, refused, built, lambda e, p: tuple(p))[2]
    assert found["walls"] == [1, 2] and found["openings"] == [1, 2] and found["labels"] == [1, 2]
    assert found["furniture"] == [0] and found["dimensions"] == [0]
    c = PW.counts_of(found, {0})
    assert c["walls"] == 2 and c["stairs"] == 1 and c["furniture"] == 0 and c["labels"] == 2
    PW.leave_out(ex, {2: found})
    assert [w.entity for w in ex.walls] == ["w0", "w3"] and len(ex.openings) == 1 and len(ex.labels) == 1
    assert ex.furniture == [] and len(ex.dimensions) == 1


def test_an_enclosing_frame_takes_only_its_own_walls_and_what_lies_on_them():
    """Reviewer must-fix 1: a refused outline that encloses the built part (a labelled frame, a title border, a site loop)
    must not take the building's labels, dimensions, stair or openings outside its walls but inside the frame; only the
    frame's own walls (and what lies on them) leave the level."""
    from wenart.ingest import parts_whole as PW
    # the house (0..8 x 0..6) inside a frame ring (-5..13 x -5..11) with a title cell line
    ex = _ex(walls=[((0, 0), (8, 0)), ((8, 0), (8, 6)), ((8, 6), (0, 6)), ((0, 6), (0, 0)),
                    ((-5, -5), (13, -5)), ((13, -5), (13, 11)), ((13, 11), (-5, 11)), ((-5, 11), (-5, -5)),
                    ((9, -5), (9, -3))],
             openings=[(4, 0), (0, 3), (3, -5)],
             labels=[("SALON", (3, 3)), ("TERAS", (10, 3)), ("PAFTA", (11, -4.85))],
             furniture=[(10, 5)], dims=[((0, -2), (8, -2))])
    ring = Polygon([(-5.1, -5.1), (13.1, -5.1), (13.1, 11.1), (-5.1, 11.1)])
    built = [Polygon([(-0.2, -0.2), (8.2, -0.2), (8.2, 6.2), (-0.2, 6.2)])]
    found = PW.members(ex, {2: ring}, built, lambda e, q: tuple(q))[2]
    assert found["walls"] == [4, 5, 6, 7, 8]                       # the frame's walls, the title line with them
    assert found["openings"] == [2] and found["labels"] == [2]     # what lies on the frame's own walls
    assert found["furniture"] == [] and found["dimensions"] == []  # the terrace stair and the dimension stay
    assert 1 not in found["openings"] and 1 not in found["labels"]
    # the part's record holds the band, and the helpers that look at records use it
    rec = {"outline": [list(q) for q in ring.exterior.coords[:-1]], "level_id": "L0", "id": "part_L0_2", "part": 2,
           "region": PW.region_rings(found["region"])}
    assert PW.region_of(rec).area < 0.5 * ring.area
    b = {"wall_parts": [rec]}
    assert PW.in_refused_part(b, "L0", (3.0, -5.0)) == "part_L0_2"            # on the frame's wall
    assert PW.in_refused_part(b, "L0", (10.0, 5.0)) is None                   # the terrace stair's place: the building's
    assert PW.in_refused_part(b, "L0", (4.0, 3.0)) is None
    from wenart.reading_check import loop as LP
    assert LP.refused_part_at(b, "L0", (10.0, 5.0)) is None
    assert LP.refused_part_at(b, "L0", (3.0, -5.0))["id"] == "part_L0_2"


def test_a_far_part_keeps_its_filled_outline_as_its_region():
    from wenart.ingest import parts_whole as PW
    ex = _ex(walls=[((0, 0), (5, 0)), ((30, 0), (35, 0))])
    far = Polygon([(29, -1), (36, -1), (36, 10), (29, 10)])
    found = PW.members(ex, {2: far}, [Polygon([(-1, -1), (7, -1), (7, 5), (-1, 5)])], lambda e, q: tuple(q))[2]
    assert found["region"] is far and found["walls"] == [1]


def test_leave_out_drops_the_questions_of_the_pieces_it_takes():
    from wenart.ingest import parts_whole as PW
    ex = _ex(furniture=[(33, 3), (1, 1)])
    ex.furniture[0].details = {"candidate_key": "k1"}
    ex.furniture[1].details = {"candidate_key": "k2"}
    ex.candidates = [{"key": "k1"}, {"key": "k2"}]
    ex.report = {"questions": [{"key": "k1"}, {"key": "k2"}], "pending": ["k1", "k2"], "unanswered": ["k1"]}
    PW.leave_out(ex, {2: {"walls": [], "openings": [], "separators": [], "furniture": [0], "labels": [], "texts": [],
                          "dimensions": []}})
    assert ex.candidates == [{"key": "k2"}] and ex.report["questions"] == [{"key": "k2"}]
    assert ex.report["pending"] == ["k2"] and ex.report["unanswered"] == []


def test_the_core_review_reason_is_judged_again_on_the_walls_that_stay():
    from wenart.ingest import parts_whole as PW
    ex = _ex()
    ex.reading_review = ["real16.dwg: outer walls do not close (building walls form 4 separate parts)", "other reason"]
    ex.review = ["x.dwg: outer walls do not close (building walls form 2 separate parts)"]
    changed = PW.fix_review(ex, None)
    assert ex.reading_review == ["other reason"] and ex.review == [] and len(changed) == 2
    ex.reading_review = ["a.dwg: outer walls do not close (building walls form 3 separate parts)"]
    PW.fix_review(ex, "building walls form 2 separate parts")
    assert ex.reading_review == ["a.dwg: outer walls do not close (building walls form 2 separate parts)"]
    ex.reading_review = ["a.dwg: outer walls do not close (a wall end open)"]
    assert PW.fix_review(ex, None) == [] and ex.reading_review == ["a.dwg: outer walls do not close (a wall end open)"]


def test_split_decisions_moves_only_what_lies_wholly_in_a_part():
    from wenart.ingest import parts_whole as PW
    recs = [{"kind": "wall_part", "id": "part_L0_2", "place": [32, 4]}, {"kind": "gap_kind", "place": [32, 1]},
            {"kind": "wall_or_notation", "place": [30, 5], "line": [[29.5, 5], [30.5, 5]]},
            {"kind": "wall_or_notation", "place": [6, 2], "line": [[3, 2], [33, 2]]}, {"kind": "gap_kind", "place": [1, 1]},
            {"kind": "stroke_role"}]
    kept, moved = PW.split_decisions(recs, {2: Polygon([(29, -1), (36, -1), (36, 10), (29, 10)])})
    assert len(moved[2]) == 2 and [r["kind"] for r in kept] == ["wall_part", "wall_or_notation", "gap_kind", "stroke_role"]


# ===================================================================================== the loop and the critic
def _building_with_part():
    return {"levels": [{"id": "L0", "label": "Zemin Kat", "elevation": 0.0, "variant": None}],
            "rooms": [{"id": "r1", "level_id": "L0", "label_raw": "SALON", "room_type": "living",
                       "polygon": [[0, 0], [5, 0], [5, 4], [0, 4]], "area_computed": 20.0}],
            "walls": [{"id": "w1", "level_id": "L0", "start": [0, 0], "end": [5, 0], "thickness": 0.2}],
            "openings": [], "furniture": [], "site": {},
            "wall_parts": [{"id": "part_L0_2", "level_id": "L0", "part": 2, "of": 2, "rule": "r1_far_repeat",
                            "why": "a repeat 14 m away", "question": "Is it part of this floor?", "answer": None,
                            "decided_by": "rule", "labels": ["SALON"], "repeat_of_main": True,
                            "outline": [[26, 0], [38, 0], [38, 9], [26, 9]], "bbox": [26, 0, 38, 9],
                            "counts": {"walls": 10}}]}


def test_the_critic_facts_carry_the_refused_parts():
    from wenart.reading_check import critic_checks as CC
    b = _building_with_part()
    facts = CC.level_facts(b, "L0")
    (p,) = facts["refused_parts"]
    assert p["id"] == "part_L0_2" and p["outline"] and p["why"] == "a repeat 14 m away" and p["labels"] == ["SALON"]
    assert CC.level_facts({**b, "wall_parts": []}, "L0")["refused_parts"] == []


def test_the_reading_checks_skip_what_lies_in_a_refused_part():
    """A drawn door tag in a refused part is no 'door not read' (RC17), and the stale review reason that left with the part
    is no RC6 finding."""
    from wenart.ingest import parts_whole as PW
    b = _building_with_part()
    assert PW.in_refused_part(b, "L0", (30.0, 4.0)) == "part_L0_2"
    assert PW.in_refused_part(b, "L0", (25.9, 4.0)) == "part_L0_2"          # a tag on the wall edge, 0.1 m outside
    assert PW.in_refused_part(b, "L0", (5.0, 4.0)) is None
    assert PW.in_refused_part(b, "L1", (30.0, 4.0)) is None
    assert PW.in_refused_part(b, "L0", None) is None
    from wenart.reading_check import structure as SR
    from wenart.ingest.generic import core as GC
    page = SimpleNamespace(texts=[], strokes=[])
    tag = ((30.0, 4.0), 0.9, 2.1, "the door size tag '90/210'", {"tag_widths": [0.9]})
    orig = GC._door_evidence
    GC._door_evidence = lambda *a, **k: [tag, ((5.0, 4.0), 0.9, 2.1, "the door size tag '90/210'", {"tag_widths": [0.9]})]
    try:
        out = SR.doors_without_opening(page, [1, 0, 0, 0, 1, 0], b, "L0")
    finally:
        GC._door_evidence = orig
    assert [list(f["place"]) for f in out] == [[5.0, 4.0]]


def test_the_inventory_prompt_says_which_parts_are_not_this_floor():
    from wenart.reading_check import critic_checks as CC
    entry = {"title": "L0", "box": [0, 0, 40, 10], "tf": [1, 0, 0, 0, 1, 0],
             "facts": {"refused_parts": [{"id": "part_L0_2", "outline": [[26, 0], [38, 0], [38, 9], [26, 9]]}]}}
    (r,) = CC.refused_parts_regions(entry)
    assert (r["x0"], r["x1"]) == (650, 951) and abs(r["y0"] - 100) <= 1 and r["y1"] == 1000
    text = CC.inventory_prompt(entry)
    assert "not part of this floor" in text and "x 650-951" in text and "Do not list anything inside those regions" in text
    assert "not part of this floor" not in CC.inventory_prompt({"title": "L0", "facts": {}})


def test_a_finding_inside_a_refused_part_is_re_kinded_to_part_decision():
    from wenart.audit import kinds as K
    from wenart.reading_check import loop as LP
    b = _building_with_part()
    assert "part_decision" in K.STRUCTURE_CAUSES and K.cause_info("part_decision")["audit_kind"] == "misread"
    inside = {"call": "inventory", "kind": "room_missing", "level_id": "L0", "at": [30.0, 4.0], "element_ids": []}
    outside = {"call": "inventory", "kind": "room_missing", "level_id": "L0", "at": [2.0, 2.0], "element_ids": []}
    other_kind = {"call": "plausibility", "kind": "storey_no_stair_access", "level_id": "L0", "at": [30.0, 4.0]}
    near = {"call": "compare", "kind": "window_missing", "level_id": "L0", "at": [38.3, 4.0]}
    far = {"call": "compare", "kind": "window_missing", "level_id": "L0", "at": [39.0, 4.0]}
    other_level = {"call": "inventory", "kind": "room_missing", "level_id": "L1", "at": [30.0, 4.0]}
    got = LP.reclass_parts([inside, outside, other_kind, near, far, other_level], b)
    assert got == [inside, other_kind, near] and inside["checked_kind"] == "room_missing" and inside["kind"] == "room_missing"
    dec = LP.part_decision(inside)
    assert dec["kind"] == "wall_part" and dec["id"] == "part_L0_2" and dec["refused_part"] and dec["final_answer"] == "not_built"
    assert LP.cause_of(inside, dec)[0] == "part_decision" and LP.cause_of(near, LP.part_decision(near))[0] == "part_decision"
    assert LP.cause_of(outside)[0] == "room_missing" and LP.cause_of(other_level)[0] == "room_missing"
    assert LP.cause_of(dict(inside, kind="room_not_in_drawing", call="compare"))[0] in ("part_decision",)
    judge = {"call": "judge", "kind": "wall_across_passage", "rule": "wall_across_passage", "level_id": "L0", "at": [30.0, 4.0]}
    LP.reclass_parts([judge], b)
    assert LP.cause_of(judge)[0] == "part_decision"
    plain = {"call": "judge", "kind": "storeys_missing", "rule": "storeys_missing", "level_id": "L0", "at": [30.0, 4.0]}
    LP.reclass_parts([plain], b)
    assert plain.get("refused_part") and LP.cause_of(plain)[0] == "part_decision"


def test_a_refused_part_with_more_labels_than_the_built_one_is_a_review_finding():
    """Reviewer 5: the part's own question stays, but the finding is no longer hidden at info when the refused part holds
    more room labels than the built one (the main-part choice may be wrong)."""
    from wenart.reading_check import loop as LP
    b = _building_with_part()
    assert not LP.refused_part_at(b, "L0", (30.0, 4.0))["more_labels_than_built"]      # 1 label each
    b["rooms"] = []
    p = LP.refused_part_at(b, "L0", (30.0, 4.0))
    assert p["more_labels_than_built"] and p["built_labels"] == 0
    b["rooms"] = [{"level_id": "L0", "label_raw": "SALON"}, {"level_id": "L0", "label_raw": "MUTFAK"}]
    assert not LP.refused_part_at(b, "L0", (30.0, 4.0))["more_labels_than_built"]


def test_rekind_file_changes_only_the_findings_in_a_part(tmp_path):
    from wenart.reading_check import loop as LP
    work = tmp_path / "work"
    (work / "p").mkdir(parents=True)
    (work / "p" / "building.json").write_text(json.dumps(_building_with_part()))
    mk = lambda i, at, kind="room_missing": {"id": i, "project": "p", "level": "L0", "place": at, "check": "inventory",   # noqa: E731
                                              "kind": kind, "severity": "major", "decision": None, "confidence": 0.8,
                                              "trust": {"precision": 0.87, "findings": 40}, "element_ids": []}
    f = tmp_path / "findings.json"
    f.write_text(json.dumps({"counts": {}, "findings": [mk("a", [30, 4]), mk("b", [2, 2]), mk("c", [33, 8], "stair_missing")]}))
    res = LP.rekind_file(f, work, tmp_path / "out" / "findings.json")
    assert res["counts"]["in_refused_part"] == 2
    by = {x["id"]: x for x in res["findings"]}
    assert by["a"]["cause"] == "part_decision" and by["c"]["cause"] == "part_decision" and by["b"].get("refused_part") is None
    assert by["a"]["severity"] == "info" and by["a"]["checked_kind"] == "room_missing" and by["a"]["decision"]["refused_part"]
    q = LP.build_queue(tmp_path / "out" / "findings.json")
    assert {c["cause"]: c["count"] for c in q["causes"]} == {"part_decision": 2, "room_missing": 1}


# ===================================================================================== the synthetic class
def test_the_synthetic_class_has_truth_with_absent_walls_and_scores_clean(syn40):
    b, _out = syn40
    truth = json.loads((SYN40 / "truth" / "reading_truth.json").read_text())
    walls = truth["per_level"]["L0"]["walls"]
    absent = [w for w in walls if w.get("absent")]
    assert len(walls) == 20 and len(absent) == 10 and all(w["start"][0] > 20 for w in absent)
    from wenart.synthetic import failure_classes as FC
    assert FC.counts(truth)["L0"] == {"rooms": 6, "doors": 6, "windows": 9, "openings": 0, "stairs": 0}
    from wenart.reading_check import score as SC
    res = SC.match(truth, SC.reading_for(truth, b, "synthetic-40-far-repeat"), b)
    assert res["walls"]["absent_hits"] == 0 and res["rooms"]["recall"] == 1.0 and res["rooms"]["precision"] == 1.0


def test_the_synthetic_class_before_the_round_hits_every_absent_wall(tmp_path, monkeypatch):
    if not (SYN40 / "plan.dxf").exists():
        pytest.skip("synthetic-40 is not generated")
    monkeypatch.setenv("WENART_RULES_OFF", "part_refused_whole")
    b = _read(SYN40, tmp_path / "off")
    truth = json.loads((SYN40 / "truth" / "reading_truth.json").read_text())
    from wenart.reading_check import score as SC
    res = SC.match(truth, SC.reading_for(truth, b, "synthetic-40-far-repeat"), b)
    assert res["walls"]["absent_hits"] >= 8


def test_the_brief_answered_twin_builds_both_flats(tmp_path):
    """With ``this_floor`` the copy is part of the floor: the twin's reading holds both flats' rooms, doors and windows."""
    b = _read(_with_brief(tmp_path, [{"level": "L0", "part": 2, "answer": "this_floor"}]), tmp_path / "out")
    assert _count(b, "rooms") == 12
    assert sum(1 for o in b["openings"] if o["type"] == "door") == 12 and sum(1 for o in b["openings"] if o["type"] == "window") == 18


def test_synthetic_14_part_two_is_refused_whole_and_recorded():
    """synthetic-14: the plan under the titled ground floor (its elevation title) is refused as a repeat 7 m away, whole
    (the part choice itself is another cause, noted in progress.md): the level holds the built part only."""
    if not (SYN14 / "plan.dxf").exists():
        pytest.skip("synthetic-14 is not generated")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        b = _read(SYN14, Path(td) / "on")
    assert _count(b, "walls") == 10 and _count(b, "rooms") == 6
    (rec,) = b["wall_parts"]
    assert rec["counts"]["walls"] == 10 and rec["counts"]["stairs"] == 1 and rec["rule"].startswith("r1_")


# ===================================================================================== the frame follows the walls
def test_a_level_in_its_own_frame_starts_at_the_walls_that_stay(tmp_path):
    """The coordinator's decision: the level's frame is a derivative of its outline, which is judged on the built parts:
    synthetic-14's main plan stood 16 m above its own min corner (the refused plan was the lower one). Now the built
    walls start at the origin, and the part's record, the decisions and the reading places moved with them."""
    if not (SYN14 / "plan.dxf").exists():
        pytest.skip("synthetic-14 is not generated")
    b = _read(SYN14, tmp_path / "on")
    walls = [w for w in b["walls"] if w["level_id"] == "L0"]
    xs = [c for w in walls for c in (w["start"][0] - w["thickness"] / 2, w["end"][0] - w["thickness"] / 2)]
    ys = [c for w in walls for c in (w["start"][1], w["end"][1])]
    assert abs(min(ys) - 0.0) <= 0.2 and abs(min(xs)) <= 0.2
    (rec,) = b["wall_parts"]
    assert rec["bbox"][3] < 0.5 and rec["bbox"][1] < -10                 # the refused plan lies below, in the new frame
    assert all(q[1] < 0.5 for q in rec["outline"])
    room_ys = [q[1] for r in b["rooms"] if r["level_id"] == "L0" for q in r["polygon"]]
    assert min(room_ys) >= -0.5 and max(room_ys) <= 9.5
    assert any("frame moved" in w for w in b["warnings"])
    dec = json.loads((tmp_path / "on" / "reading_check" / "decisions_L0.json").read_text())
    kept = [r for r in dec["records"] if r.get("place")]
    assert kept and sum(-0.5 <= r["place"][1] <= 9.5 for r in kept) >= 0.9 * len(kept)  # the built part's records
    inside = [r for r in dec["records_in_unbuilt_parts"] if r.get("place")]
    assert all(r["place"][1] <= 0.5 for r in inside)                                   # the part's records, same frame


def test_the_frame_delta_is_zero_for_a_page_with_no_refusal_and_none_for_a_registered_level(tmp_path):
    from wenart.ingest import parts_whole as PW
    ex = _ex(walls=[((0.1, 0.1), (5, 0.1)), ((5, 0.1), (5, 4)), ((5, 4), (0.1, 4)), ((0.1, 4), (0.1, 0.1))])
    ex.report = {"frame_registered": False}
    assert PW.frame_delta(ex) is None                       # the walls' outer faces start at (0, 0): nothing moves
    moved = _ex(walls=[((3.1, 16.1), (8, 16.1)), ((8, 16.1), (8, 20)), ((8, 20), (3.1, 20)), ((3.1, 20), (3.1, 16.1))])
    moved.report = {"frame_registered": False}
    assert PW.frame_delta(moved) == (3.0, 16.0)
    moved.report = {"frame_registered": True}               # a level registered to a sheet frame keeps the sheets' origin
    assert PW.frame_delta(moved) is None
    moved.report = {}                                       # an extractor that never sets the key is never moved
    assert PW.frame_delta(moved) is None


def test_rebase_moves_everything_of_the_level_and_says_so():
    from wenart.ingest import parts_whole as PW
    ex = _ex(walls=[((3.1, 16.1), (8, 16.1))], openings=[(5, 16.1)], labels=[("A", (4, 17))], furniture=[(6, 18)],
             dims=[((3, 15), (8, 15))])
    ex.site = {}
    ex.separators = []
    ex.notes = []
    ex.transform_to_building = [1.0, 0.0, -2.0, 0.0, 1.0, -1.0]
    ex.report = {"origin_m": [2.0, 1.0], "decisions": [{"kind": "gap_kind", "place": [5, 16.1]},
                                                       {"kind": "wall_or_notation", "place": [5, 16], "line": [[3, 16], [8, 16]]}],
                 "symbols": [{"center": [4, 18]}], "separators": []}
    ex.reading_places = [{"at": [4, 17]}]
    seen = PW.rebase_frame(ex, (3.0, 16.0), "L0")
    assert ex.walls[0].start == (0.1, 0.1) and ex.openings[0].center == (2.0, 0.1) and ex.furniture[0].center == (3.0, 2.0)
    assert ex.dimensions[0].p1 == (0.0, -1.0) and ex.reading_places[0]["at"] == [1.0, 1.0]
    assert ex.report["decisions"][0]["place"] == [2.0, 0.1] and ex.report["decisions"][1]["line"] == [[0.0, 0.0], [5.0, 0.0]]
    assert ex.report["symbols"][0]["center"] == [1.0, 2.0] and len(seen) == 2
    assert ex.transform_to_building == [1.0, 0.0, -5.0, 0.0, 1.0, -17.0]       # labels and texts map through it
    assert ex.report["origin_m"] == [5.0, 17.0]
    assert ex.report["frame_rebased"]["shift"] == [-3.0, -16.0] and ex.report["frame_rebased"]["from"] == [2.0, 1.0]
    assert any("frame moved" in n for n in ex.notes)
    assert PW.shift_records(ex.report["decisions"], (3.0, 16.0), seen) == seen          # a record moves once
    assert ex.report["decisions"][0]["place"] == [2.0, 0.1]


def test_a_page_with_no_refused_part_is_read_as_before(tmp_path, monkeypatch):
    src = ROOT / "projects" / "synthetic-24-sliding-windows"
    if not (src / "plan.dxf").exists():
        pytest.skip("synthetic-24 is not generated")
    on = _read(src, tmp_path / "on")
    monkeypatch.setenv("WENART_RULES_OFF", "part_refused_whole")
    off = _read(src, tmp_path / "off")
    assert on["walls"] == off["walls"] and on["openings"] == off["openings"] and on["wall_parts"] == [] if "wall_parts" in on else True


def test_a_concave_part_is_answered_by_a_place_inside_it():
    """Reviewer 3: the brief answer's place is a point inside the part (a bbox centre of an L lies outside it)."""
    from shapely.geometry import Point
    from test_g2_review_20261201 import HOUSE_W, _house_and_annex
    from wenart.ingest import rooms as R
    sh, a, b = _house_and_annex((0.0, False))
    x0 = HOUSE_W + 0.25 + 6.0
    sh.flat(x0, 3.0, [2.0], [6.0], 0.25, 0.1, words=("A",))
    base = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs)
    assert len(base.unbuilt_parts) == 1
    L = base.unbuilt_parts
    part = Polygon(L[0]["outline"])
    cx, cy = (part.bounds[0] + part.bounds[2]) / 2, (part.bounds[1] + part.bounds[3]) / 2
    no = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs,
                        part_answers=[{"part": L[0]["part"], "answer": "variant", "key": "k"}])
    at = no.part_answers_used[0]["at"]
    assert not part.contains(Point(cx, cy)), "the bbox centre of the L lies outside it"
    assert part.contains(Point(at))
    yes = R.derive_rooms("L0", sh.walls, sh.labels, sh.points, None, "plan.dxf", stairs=sh.stairs,
                         part_answers=[{"part": L[0]["part"], "answer": "this_floor", "key": "k"}])
    assert not yes.unbuilt_parts and len(yes.built_outlines) == 2


# ===================================================================================== real16 (the converter)
def _converter():
    from wenart.ingest import dwg
    try:
        return dwg.find_tool("dwg2dxf")
    except Exception:  # noqa: BLE001
        return None


@pytest.mark.slow
@pytest.mark.skipif(_converter() is None or not (ROOT / "projects" / "real16" / "real16.dwg").exists(),
                    reason="needs the DWG converter (dwg2dxf) and the real16 drawing")
def test_real16_ground_floor_is_read_on_its_built_part_only(tmp_path):
    """real16 L0 drew four equal blocks (18.0 x 24.7 m): R1 builds the main one and refuses three as repeats far away.
    Before the round the level held 362 walls and 148 doors with 0 rooms in the refused parts; now none of their
    elements is in the level and the outer walls close on the main part."""
    b = _read(ROOT / "projects" / "real16", tmp_path / "r16")
    parts = [p for p in b["wall_parts"] if p["level_id"] == "L0"]
    assert len(parts) == 3 and all(p["rule"] == "r1_far_repeat" for p in parts)
    walls = [w for w in b["walls"] if w["level_id"] == "L0"]
    assert len(walls) < 120 and all(w["exterior"] is not None for w in walls)
    assert not any("separate parts" in " ".join(_lv(b).get("reading_review") or []) for _ in [0])
    assert sum(p["counts"]["walls"] for p in parts) > 200
