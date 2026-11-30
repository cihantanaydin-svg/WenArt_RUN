"""Audit fix round 5c-B (30 Nov 2026, Milestone 14, structure reading; CPU only, no pod; lessons UL585-UL592).

B1 the user's answer on real10 C0035 ("Upper floors only"): the record's storey scope, the derived truth, R22 on L0.
B2 the user's answer on W2 ("Keep as passage"): the default stays.
B3 a wall built over another wall is one wall (real14 L1-L6).
B4 elevations as data (R11): level marks and openings per facade; R22 (3); the attic eaves key.
B5 a U stair's landing on the copies (real10's escape stair on L2-L6).
B6 drawn flues (R29): a box with a diagonal on stacked plans.
B7 a shower tray drawn in the WC face beside its shower room (real17 dus_2).
B8 the round 5a4 review risks (a)-(g), each a case-table row.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
CORRECTIONS = ROOT / "results" / "reading_corrections.jsonl"
USER_B1 = ("Upper floors only (L1–L6 keep the stair room and its door; on the ground floor the section wins: the "
           "double-height hall is built and the copied stair room is removed there)")


def _records() -> dict:
    return {r["id"]: r for r in (json.loads(x) for x in CORRECTIONS.read_text(encoding="utf-8").splitlines() if x.strip())}


# ------------------------------------------------------------------------------------------------- B1 real10 C0035

def test_b1_c0035_holds_on_l1_to_l6_only_with_the_users_answer_in_its_history():
    from wenart.reading_check import truth as TR
    rec = _records()["C0035"]
    assert rec["storeys"] == ["L1", "L2", "L3", "L4", "L5", "L6"] and rec["level"] == "L1"
    ops = TR.record_ops(rec)
    kept = [o for o in ops if not o.get(TR.SCOPE_OFF)]
    assert len(kept) == 24 and {o["level"] for o in kept} == {"L1", "L2", "L3", "L4", "L5", "L6"}
    # every operation keeps its place and number (the review, 6): the four L0 ones are flagged off the scope
    assert [k for k, o in enumerate(ops, 1) if o.get(TR.SCOPE_OFF)] == [1, 2, 3, 4]
    assert {o["level"] for o in ops if o.get(TR.SCOPE_OFF)} == {"L0"}
    assert rec["reader_ids"] and {TR._id_level(h) for h in rec["reader_ids"]} <= {"L1", "L2", "L3", "L4", "L5", "L6"}
    assert "r_L0_oda" in [x for h in rec["history"] for x in h.get("old_reader_ids") or []]
    h = [x for x in rec["history"] if x.get("by") == TR.SCOPE_BY]
    assert len(h) == 1 and h[0]["date"] == "2026-11-30" and h[0]["user_words"] == USER_B1
    assert h[0]["question"] == "Does your note also hold for the ground floor?" and h[0]["old_level"] == "L0"
    assert [x["n"] for x in h[0]["old_ops"]] == [1, 2, 3, 4] and {x["level"] for x in h[0]["old_ops"]} == {"L0"}
    # the record's own words and the machine's placement history are kept
    assert rec["user_words"].startswith("There should have been fire escape ladders here")
    assert rec["place_source"] == "located_by_machine" and any(x.get("old_element_ids") for x in rec["history"])
    # the gate judges it on its scope: the dropped operations are the old numbers of a logged change
    mv = TR.moved_ops(rec)
    assert mv and mv[-1]["old_numbers"] == [1, 2, 3, 4] and mv[-1]["user_words"] == USER_B1


def test_b1_the_derived_truth_holds_no_c0035_entry_on_l0():
    t = json.loads((ROOT / "results" / "reading_truth" / "real10.json").read_text(encoding="utf-8"))
    mine = [(lid, e) for lid, lv in t["per_level"].items() for k, v in lv.items() if isinstance(v, list)
            for e in v if isinstance(e, dict) and e.get("correction") == "C0035"]
    assert mine and {lid for lid, _e in mine} == {"L1", "L2", "L3", "L4", "L5", "L6"}
    assert len(mine) == 24
    # the stable entry ids: the L1-L6 entries keep the numbers 5-28 they had before the scope
    assert sorted(int(e["id"].rsplit("_", 1)[1]) for _lid, e in mine) == list(range(5, 29))


def test_b1_on_l0_c0035_no_longer_holds_the_stretch_and_c0021_keeps_only_its_windows():
    from shapely.geometry import Polygon

    from wenart.sheets import typical_check as TCK
    asserted = TCK.user_assertions("real10", "L0")
    assert "C0035" not in {a["id"] for a in asserted}
    assert "C0035" in {a["id"] for a in TCK.user_assertions("real10", "L3")}
    c21 = next(a for a in asserted if a["id"] == "C0021")
    assert {it["kind"] for it in c21["items"]} == {"window"}
    # the stair room r_L0_oda of the reading (its outline): no correction holds it whole, C0021 keeps its facade window
    oda = Polygon([[9.89, 0.74], [10.04, 0.74], [10.04, 0.5698], [12.3, 0.5698], [12.3, 0.78], [12.45, 0.78],
                   [12.45, 1.744], [12.39, 1.744], [12.39, 2.2795], [12.09, 2.2795], [12.09, 2.59], [12.05, 2.59],
                   [12.05, 4.09], [11.6655, 4.09], [11.6655, 4.729], [12.05, 4.729], [12.05, 6.03], [10.33, 6.03],
                   [10.33, 4.729], [10.7155, 4.729], [10.7155, 4.09], [10.33, 4.09], [10.33, 2.59], [10.29, 2.59],
                   [10.29, 2.2795], [9.99, 2.2795], [9.99, 1.79], [9.89, 1.79]])
    assert TCK._vetoed(asserted, oda) == []
    kept = TCK._kept_windows(asserted, oda)
    assert list(kept) == ["C0021"] and any(abs(x - 11.176) < 0.01 and abs(y - 0.455) < 0.01 for x, y in kept["C0021"])


def _b5_copied():
    """Round 5b's copied block (L0 copies the typical plan of L1, L2; a stair room over a double-height hall)."""
    from tests import test_audit_round5b_20261127 as T5B
    return T5B


def _run_tck(tmp_path, monkeypatch, rows):
    from wenart.sheets import typical_check as TCK
    T5B = _b5_copied()
    orig = TCK.user_assertions
    path = T5B._corrections_file(tmp_path, rows)
    monkeypatch.setattr(TCK, "user_assertions", lambda project, lid, path_=None: orig(project, lid, path))
    b = T5B._copied_block()
    b["project"] = {"id": "pX"}
    warns, conflicts = [], []
    build = SimpleNamespace(building=b, sheets=T5B._sheets(), frame_shift=(0.0, 0.0), warn=warns.append,
                            conflict=lambda *a: conflicts.append(a))
    return b, TCK.apply(build), warns, conflicts


def test_b1_a_correction_asserting_only_a_window_keeps_it_and_the_section_removes_the_rest(tmp_path, monkeypatch):
    win = {"id": "C7", "project": "pX", "status": "accepted", "level": "L0", "place": {"x": 5.5, "y": 0.0},
           "element_kind": "opening", "user_words": "a window here",
           "truth_action": {"op": "add", "kind": "window", "elements": [
               {"op": "add", "kind": "window", "level": "L0", "center": [5.5, 0.0], "width": 1.5}]}}
    b, rec, warns, conflicts = _run_tck(tmp_path, monkeypatch, [win])
    assert [d["room"] for d in rec["dropped"]] == ["r_L0_stair"] and not rec.get("vetoed")
    ids = {o["id"] for o in b["openings"]}
    assert "win_L0_1" in ids and "d_L0_1" not in ids                      # the window stays, the door goes
    assert rec["kept"] == [{"level_id": "L0", "opening": "win_L0_1", "correction": "C7", "room": "r_L0_stair"}]
    assert "f_L0_stair" not in {f["id"] for f in b["furniture"]}
    assert any("C7" in w and "win_L0_1" in w for w in warns) and any("C7" in a[2] for a in conflicts)
    # a correction that also asserts the door holds the stretch whole (as before)
    door = copy.deepcopy(win)
    door["truth_action"]["elements"].append({"op": "add", "kind": "door", "level": "L0", "center": [5.5, 4.0],
                                             "width": 1.0})
    b, rec, _w, _c = _run_tck(tmp_path, monkeypatch, [door])
    assert rec["dropped"] == [] and {c for v in rec["vetoed"] for c in v["corrections"]} == {"C7"}
    # a record whose storey scope leaves L0 out asserts nothing there: the section acts, nothing is kept
    stair = {"id": "C8", "project": "pX", "status": "accepted", "level": "L1", "place": {"x": 5.5, "y": 2.0},
             "element_kind": "stair", "user_words": "the stair is here", "storeys": ["L1", "L2"],
             "truth_action": {"op": "add", "kind": "stair", "elements": [
                 {"op": "add", "kind": "stair", "level": "L0", "center": [5.5, 2.0]},
                 {"op": "add", "kind": "stair", "level": "L1", "center": [5.5, 2.0]}]}}
    b, rec, _w, _c = _run_tck(tmp_path, monkeypatch, [stair])
    assert [d["room"] for d in rec["dropped"]] == ["r_L0_stair"] and not rec.get("vetoed") and not rec.get("kept")
    b, rec, _w, _c = _run_tck(tmp_path, monkeypatch, [dict(stair, storeys=None)])
    assert rec["dropped"] == [] and rec["vetoed"]


def test_b1_truth_scope_narrows_a_record_and_the_gate_judges_it_on_its_scope(tmp_path):
    """``truth scope`` on a copy of the store: the operations off the scope leave the record (logged with the user's
    words), and ``score.moved_with_ok`` excuses their loss only while every kept entry holds."""
    from wenart.reading_check import score as SC
    from wenart.reading_check import truth as TR
    rec = {"id": "C1", "date": "2026-11-04", "project": "real10", "level": "L0", "place": {"x": 1.0, "y": 1.0},
           "element_kind": "door", "reader_answer": "no door", "right_answer": "a door", "user_words": "a door here",
           "lesson": None, "note": "test", "source": "user_review", "status": "accepted", "placeable": True,
           "truth_action": {"op": "add", "kind": "door", "elements": [
               {"op": "add", "kind": "door", "level": lid, "center": [1.0, 1.0], "width": 0.9}
               for lid in ("L0", "L1", "L2")]}}
    store = tmp_path / "corr.jsonl"
    store.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    args = SimpleNamespace(project="real10", correction="C1", levels="L1,L2", text="upper floors only",
                           why="the user's answer", date="2026-11-30", question="also on L0?")
    code, msg = TR.scope(args, corrections=store, truth_dir=tmp_path / "truth", accepted_dir=tmp_path / "acc",
                         baseline_dir=tmp_path / "base", projects_dir=ROOT / "projects")
    assert code == 0, msg
    new = json.loads(store.read_text(encoding="utf-8").splitlines()[0])
    assert new["storeys"] == ["L1", "L2"] and new["level"] == "L1"
    assert [o["level"] for o in TR.record_ops(new) if not o.get(TR.SCOPE_OFF)] == ["L1", "L2"]
    assert [o.get(TR.SCOPE_OFF) for o in TR.record_ops(new)] == [True, None, None]
    built = json.loads((tmp_path / "truth" / "real10.json").read_text(encoding="utf-8"))
    ids = sorted(e["id"] for lv in built["per_level"].values() for v in lv.values() if isinstance(v, list)
                 for e in v if isinstance(e, dict) and e.get("correction") == "C1")
    assert ids == ["u_C1_2", "u_C1_3"]                     # the kept operations keep their numbers
    mv = TR.moved_ops(new)
    assert mv == [{"date": "2026-11-30", "old_numbers": [1], "new_numbers": [], "user_words": "upper floors only",
                   "by": TR.SCOPE_BY}]
    # a scope that would leave nothing is refused, the store unchanged
    code, msg = TR.scope(SimpleNamespace(**dict(vars(args), levels="L5")), corrections=store,
                         truth_dir=tmp_path / "truth", accepted_dir=tmp_path / "acc", baseline_dir=tmp_path / "base",
                         projects_dir=ROOT / "projects")
    assert code == 2 and json.loads(store.read_text(encoding="utf-8").splitlines()[0]) == new
    was = {"stored_on": "2026-11-20"}
    moved = {"real10": {"C1": mv}}
    assert "C1" in SC.moved_with_ok("real10", {"C1": ["u_C1_1"]}, was, {"records": {"C1": [2, 2]}}, moved)
    assert SC.moved_with_ok("real10", {"C1": ["u_C1_1"]}, was, {"records": {"C1": [1, 2]}}, moved) == {}
    assert SC.moved_with_ok("real10", {"C1": ["u_C1_2"]}, was, {"records": {"C1": [2, 2]}}, moved) == {}


# ---------------------------------------------------------------------------------------------- B2 W2 keeps passage

def _w2(width, wet=False, glass=False):
    from wenart.blender import architect as AR
    from wenart.blender import architect_actions as AA
    from wenart.blender import architect_rules as RU
    from tests import test_audit_round3_20261127 as T3
    dotted = [{"method": "vector", "entity": "gap:LINE:1,LINE:2", "note": "unclassified gap content: LINE:1,LINE:2"}]
    b = T3._w2_house(dotted)
    w = next(o for o in b["openings"] if o["id"] == "w")
    w["width"] = width
    if wet:
        next(r for r in b["rooms"] if r["id"] == "b")["room_type"] = "bathroom"
    if glass:
        b["openings"].append(T3._op("g", "window", "L0", "we", (8, 2), 1.2,
                                    evidence=[{"method": "vector", "entity": "LINE:7,LINE:8"}]))
    q = next(q for q in RU.openings_rules(AA.Plan(b), AR.opening_sides(b)) if q["id"] == "W2")
    a = next(x for x in q["answers"] if x["element"] == "w")
    return a["default"], [o["id"] for o in a["options"]]


def test_b2_w2_keeps_the_passage_default_the_users_answer_of_30_nov():
    """The user (30 Nov 2026, asked "Keep that rule, or build such openings as inner windows?"): "Keep as passage".
    An inner 'window' with no window evidence, 0.6 m or wider, into no wet room, is read again as a doorless passage
    by default; narrower or into a wet room it stays a borrowed-light window (the high one beside a bathroom)."""
    from wenart.blender import architect_actions as AA
    assert AA.PASSAGE_MIN_W == pytest.approx(0.60)
    for width in (0.6, 1.0, 1.6):
        default, ids = _w2(width)
        assert default == "window_to_passage" and ids[0] == "window_to_passage", (width, ids)
        assert "move_window_to_outer_wall" not in ids
    default, ids = _w2(0.55)
    assert default == "interior_glazing" and "window_to_passage" in ids
    default, ids = _w2(1.0, wet=True)
    assert default == "high_window" and "window_to_passage" in ids


# --------------------------------------------------------------------------------- B3 a wall built over another wall

def _drawn(lines, layer="duvar"):
    """A ``Drawn`` of straight strokes given in building metres (identity transform)."""
    from wenart.ingest.drawn_strokes import Drawn
    from wenart.ingest.generic.model import Stroke
    rows = [(ln if len(ln) == 3 else (ln[0], ln[1], layer)) for ln in lines]
    strokes = [Stroke(id=f"LINE:{k}", kind="line", pts=[tuple(a), tuple(b)], layer=lay)
               for k, (a, b, lay) in enumerate(rows)]
    return Drawn(strokes, [1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


def _over_house():
    """real14 L1's case: the 0.14 m wall w_A (y 15.3227, faces 15.2527 / 15.3927) between the bathrooms and the
    'Y.banyo', and the 0.26 m 'wall' w_B (y 15.4068, faces 15.2768 / 15.5368) read over it along 2.8 m from the wall's
    face line and the far edge of a box block; the 'Y.banyo' room begins at w_B's false face."""
    walls = [{"id": "w_A", "level_id": "L1", "start": [0.6, 15.3227], "end": [18.18, 15.3227], "thickness": 0.14},
             {"id": "w_B", "level_id": "L1", "start": [8.05, 15.4068], "end": [10.85, 15.4068], "thickness": 0.26}]
    rooms = [{"id": "r_y", "level_id": "L1", "label": "Y.banyo", "room_type": "bathroom",
              "polygon": [[8.0519, 15.5368], [9.2819, 15.5368], [9.2819, 16.4122], [8.0519, 16.4122]]},
             {"id": "r_b", "level_id": "L1", "label": "Banyo", "room_type": "bathroom",
              "polygon": [[7.37, 13.87], [9.28, 13.87], [9.28, 15.2527], [7.37, 15.2527]]}]
    openings = [{"id": "o_B", "level_id": "L1", "type": "door", "wall_id": "w_B", "center": [9.0, 15.4068],
                 "width": 0.8}]
    return {"walls": walls, "rooms": rooms, "openings": openings}


FACES_A = [((0.6, 15.2527), (18.18, 15.2527)), ((0.6, 15.3927), (18.18, 15.3927))]


def test_b3_a_thicker_wall_over_a_thinner_one_whose_face_is_not_drawn_is_one_wall():
    from wenart.ingest.drawn_strokes import Drawn
    from wenart.ingest.generic import twin_walls as TW
    from wenart.ingest.generic.model import Stroke
    # the X-crossed box block against the wall (y 15.38-15.5515, in the band between the faces): the copy's own source,
    # no face (the round's review: a box lying in the band is a duct or a fixture drawn against the wall)
    box = [Stroke(id=f"INSERT:BX/{k}", kind="line", pts=list(s), layer="duvar", block="BOX")
           for k, s in enumerate((((8.24, 15.38), (8.82, 15.38)), ((8.82, 15.38), (8.82, 15.5515)),
                                  ((8.82, 15.5515), (8.24, 15.5515)), ((8.24, 15.5515), (8.24, 15.38)),
                                  ((8.24, 15.38), (8.82, 15.5515))))]
    lines = _drawn(FACES_A)
    b = _over_house()
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": Drawn(lines.strokes + box, lines.m6)}) == ["w_B"]
    assert [w["id"] for w in b["walls"]] == ["w_A"]
    m = b["walls_merged"][0]
    assert m["merged_into"] == "w_A" and "a wall built over another wall is one wall" in m["corrected_by_ai"]["reason"]
    assert m["rooms_to_face"] == ["r_y"]
    y = next(r for r in b["rooms"] if r["id"] == "r_y")
    assert min(p[1] for p in y["polygon"]) == pytest.approx(15.3927, abs=0.002)    # the room reaches w_A's face
    assert next(o for o in b["openings"] if o["id"] == "o_B")["wall_id"] == "w_A"
    banyo = next(r for r in b["rooms"] if r["id"] == "r_b")
    assert max(p[1] for p in banyo["polygon"]) == pytest.approx(15.2527)       # the room on the other side unchanged


def test_b3_a_drawn_thick_stretch_a_facade_and_a_reading_without_strokes_are_left_as_they_are():
    from wenart.ingest.generic import twin_walls as TW
    far = [((8.05, 15.5368), (10.85, 15.5368), "SıVA")]                       # the thick stretch's face is drawn
    b = _over_house()
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": _drawn(FACES_A + far)}) == []
    assert {w["id"] for w in b["walls"]} == {"w_A", "w_B"}
    # a long plaster line passing through the stretch counts where it passes (its middle lies outside)
    b = _over_house()
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": _drawn(FACES_A + [((-2.0, 15.5368), (10.85, 15.5368))])}) == []
    b = _over_house()
    assert TW.merge_twin_walls(b) == [] and len(b["walls"]) == 2                   # no strokes: no change
    # no room stood on the false face (nothing cut short): left as read (the bench's swiss-b1141: the truth's 0.265 m
    # wall beside an undrawn shaft, no room read there)
    b = _over_house()
    b["rooms"] = [r for r in b["rooms"] if r["id"] != "r_y"]
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": _drawn(FACES_A)}) == [] and len(b["walls"]) == 2
    b = _over_house()
    next(r for r in b["rooms"] if r["id"] == "r_y")["polygon"] = [[8.0519, 15.6], [9.2819, 15.6], [9.2819, 16.4122],
                                                                   [8.0519, 16.4122]]
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": _drawn(FACES_A)}) == []     # a room off the face: the same
    # a wall drawn filled: its hatch's boundary is its face
    from wenart.ingest.drawn_strokes import Drawn
    from wenart.ingest.generic.model import Stroke
    hatch = Stroke(id="HATCH:BD#0", kind="polyline", closed=True, layer="TARAMA",
                   pts=[(8.05, 15.2768), (10.85, 15.2768), (10.85, 15.5368), (8.05, 15.5368), (8.05, 15.2768)])
    lines = _drawn(FACES_A)
    b = _over_house()
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": Drawn(lines.strokes + [hatch], lines.m6)}) == []
    b = _over_house()
    for w in b["walls"]:
        w["exterior"] = True
    assert TW.merge_twin_walls(b, drawn_by_level={"L1": _drawn(FACES_A)}) == []   # a facade: the double-leaf rules'
    # a thinner copy inside the thicker wall still goes as before (29 Oct 2026), with or without strokes
    b = _over_house()
    b["walls"][1].update(thickness=0.10, start=[8.05, 15.3227], end=[10.85, 15.3227])
    assert TW.merge_twin_walls(b) == ["w_B"]


def test_b3_twin_party_and_cavity_walls_stay():
    """Two walls with a gap between their bands (a twin wall, a cavity wall) or touching faces (a party wall) never
    overlap: untouched."""
    from wenart.ingest.generic import twin_walls as TW
    b = {"walls": [{"id": "w1", "level_id": "L0", "start": [0, 0], "end": [6, 0], "thickness": 0.2},
                   {"id": "w2", "level_id": "L0", "start": [0, 0.30], "end": [6, 0.30], "thickness": 0.2}],
         "rooms": [], "openings": []}
    assert TW.merge_twin_walls(b, drawn_by_level={"L0": _drawn([((0, -0.1), (6, -0.1))])}) == []
    b["walls"][1].update(start=[0, 0.2], end=[6, 0.2])
    assert TW.merge_twin_walls(b, drawn_by_level={"L0": _drawn([((0, -0.1), (6, -0.1))])}) == []


# ------------------------------------------------------------------------------------- B4 elevations as data (R11)

def test_b4_marks_are_calibrated_to_the_storeys_and_name_their_floor():
    from wenart.sheets import elevation_data as ED
    levels = [{"id": "L0", "elevation": 0.0}, {"id": "L1", "elevation": 3.3}, {"id": "L2", "elevation": 6.3},
              {"id": "L4", "elevation": 12.3}]
    mks = [{"text": t, "value": v, "z": round(v - 0.794, 3), "kind": None} for t, v in
           (("+0.20", 0.2), ("+3.50", 3.5), ("+6.50", 6.5), ("+12.50", 12.5), ("+13.00", 13.0), ("161.64", 161.64))]
    ED.floor_marks(mks, levels)
    by = {m["text"]: m for m in mks}
    assert by["+0.20"]["z"] == pytest.approx(0.0) and by["+0.20"]["level_id"] == "L0"
    assert by["+12.50"]["level_id"] == "L4" and by["+13.00"]["z"] == pytest.approx(12.8)
    assert by["+13.00"]["kind"] == "other" and by["+13.00"]["z_drawn"] == pytest.approx(12.206)
    assert by["161.64"]["z"] == pytest.approx(161.64 - 0.794, abs=0.002)          # an absolute mark keeps its drawn z
    assert ED.mark_kind(["PARAPET +13.00"]) == ("parapet", "PARAPET")
    assert ED.mark_kind(["+15.72", "MAHYA KOTU"])[0] == "ridge" and ED.mark_kind(["SAÇAK"])[0] == "eaves"


def _attic(marks):
    return {"levels": [{"id": "L3", "elevation": 9.3}, {"id": "L4", "elevation": 12.3}],
            "roof": {"over_level_id": "L4", "eaves_height": {"value": 12.3}, "ridge_height": {"value": 15.517}},
            "facade": {"elevations": [{"region_id": rid, "side": side, "marks": ms} for rid, side, ms in marks]}}


def test_b4_the_attic_eaves_key_from_the_elevations():
    """real17: the section's eaves at the attic floor (12.30), the elevations print +13.00 at the facade's top line
    (z 12.80): ``roof.eaves_from_elevation`` for the build stage."""
    from wenart.sheets import elevation_data as ED
    top = {"text": "+13.00", "value": 13.0, "z": 12.8, "kind": "other", "span_share": 0.67,
           "evidence": [{"entity": "TEXT:1"}]}
    win = {"text": "+14.10", "value": 14.1, "z": 13.9, "kind": "other", "span_share": 0.1}
    b = _attic([("r12", "right", [dict(top, span_share=0.48), win]), ("r13", "back", [top])])
    got = ED.attic_eaves(b)
    assert got["value"] == pytest.approx(12.8) and got["section_value"] == pytest.approx(12.3)
    assert got["level_id"] == "L4" and got["elevations"] == 2 and got["kind"] == "eaves_or_parapet"
    assert ED.attic_eaves(_attic([("r13", "back", [top])])) is None                 # one elevation: not enough
    named = dict(top, kind="parapet", span_share=0.1)
    assert ED.attic_eaves(_attic([("r13", "back", [named])]))["kind"] == "parapet"   # a named mark counts alone
    b = _attic([("r12", "right", [top]), ("r13", "back", [top])])
    b["roof"]["eaves_height"]["value"] = 13.4                                   # the section's eaves stand higher
    assert ED.attic_eaves(b) is None


def _copied_facade(copy_windows):
    """L1 (drawn) and L0 (its copy) of a 12 m long south facade (outward normal -y): three windows on each at x 2, 6,
    10; the elevation draws L1's three and, at L0's height, the windows at ``copy_windows``."""
    walls = [{"id": f"w_{lid}_s", "level_id": lid, "start": [0, 0], "end": [12, 0], "thickness": 0.3,
              "exterior": True} for lid in ("L0", "L1")]
    ops = [{"id": f"win_{lid}_{k}", "level_id": lid, "type": "window", "wall_id": f"w_{lid}_s", "center": [x, 0.0],
            "width": 1.2} for lid in ("L0", "L1") for k, x in enumerate((2.0, 6.0, 10.0))]
    pos = [{"kind": "window", "x": x + 0.3, "width": 1.2, "sill": 3.9, "head": 5.1} for x in (2.0, 6.0, 10.0)] + \
        [{"kind": "window", "x": x + 0.3, "width": 1.2, "sill": 0.9, "head": 2.1} for x in copy_windows]
    elev = {"region_id": "r5", "side": "south", "positions_m": pos, "plan_check": {"walls": ["w_L0_s", "w_L1_s"]}}
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7},
                       {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7}],
            "walls": walls, "openings": ops, "facade": {"elevations": [elev]}}


def test_b4_r22_3_a_copied_storeys_facade_openings_against_the_elevation():
    from wenart.sheets import elevation_data as ED
    normal = lambda side, north: 270.0                                        # noqa: E731 - south: -y
    got = ED.copy_check(_copied_facade((2.0, 10.0)), {"L0": "L1"}, None, normal)
    assert len(got) == 1 and got[0]["calibrated"]
    assert got[0]["not_drawn"] == ["win_L0_1"] and got[0]["missing"] == [] and got[0]["matched"] == 2
    got = ED.copy_check(_copied_facade((2.0, 6.0, 10.0, 8.0)), {"L0": "L1"}, None, normal)[0]
    assert got["not_drawn"] == [] and [m["x"] for m in got["missing"]] == [pytest.approx(8.3)]


# ------------------------------------------------------------------------------- B5 the stair's well beyond its turn

def _rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _well(door_south=False):
    """L2 of real10's escape stair: the stair room r (x 9.9-12.45, y 0.57-6.03), the stair's opening across its width
    (y 3.24-4.88), the door from the hall at its north end; the part south of the stair no door reaches."""
    ops = [{"id": "d_n", "level_id": "L2", "type": "door", "center": [11.19, 6.29], "width": 1.4}]
    if door_south:
        ops.append({"id": "d_s", "level_id": "L2", "type": "door", "center": [9.75, 1.5], "width": 0.9})
    return {"levels": [{"id": "L1", "elevation": 3.0}, {"id": "L2", "elevation": 6.0}],
            "rooms": [{"id": "r", "level_id": "L2", "label": "Merdiven", "room_type": "stair",
                       "polygon": _rect(9.9, 0.57, 12.45, 6.03)}],
            "openings": ops,
            "furniture": [{"id": "f_L2", "level_id": "L2", "type": "stair", "build": True,
                           "footprint": {"center": [11.2, 4.09], "size": [1.71, 1.7], "rotation_deg": 0.0}}],
            "slabs": [{"id": "sl_L2", "above_level_id": "L2", "openings": [
                {"id": "sv_L2_001", "kind": "stair_void", "furniture_id": "f_L1",
                 "polygon": _rect(9.9, 3.24, 12.45, 4.88)}]}]}


def test_b5_a_floor_part_the_stair_opening_cuts_off_is_the_stairs_well():
    from wenart.sheets import to_building as TB
    b = _well()
    got = TB.stair_well_parts(b)
    assert len(got) == 1 and got[0]["room"] == "r" and got[0]["area_m2"] == pytest.approx(6.8, abs=0.1)
    o = b["slabs"][0]["openings"][-1]
    assert o["kind"] == "void" and o["rule"] == TB.WELL_RULE and o["stairs"] == ["f_L1"]
    assert max(p[1] for p in o["polygon"]) < 3.24 and b["level_inference"]["stair_well_parts"] == got
    assert {r["id"] for r in b["rooms"]} == {"r"}                               # the room stays as read
    assert TB.stair_well_parts(_well(door_south=True)) == []                    # a door reaches it: floor
    # only a stair's own room holds its well: a terrace a roof stair cuts stays floor (real13 L4), and so does a part
    # bigger than a well
    terrace = _well()
    terrace["rooms"][0].update(label="Teras", room_type="balcony")
    assert TB.stair_well_parts(terrace) == []
    big = _well()
    big["rooms"][0]["polygon"] = _rect(9.9, -3.0, 12.45, 6.03)
    assert TB.stair_well_parts(big) == []
    # an AI type on a window's sill lines in the well (real10's 'console_table' f_L2_081) holds no floor: the well opens
    # and the piece is not built; a piece the drawing types (its block) stands on floor
    sill = {"id": "f_sill", "level_id": "L2", "type": "console_table", "type_method": "ai_two_pass", "build": True,
            "footprint": {"center": [10.04, 1.30], "size": [1.97, 0.33], "rotation_deg": 90.0}}
    b = _well()
    b["furniture"].append(sill)
    got = TB.stair_well_parts(b)
    assert len(got) == 1 and got[0]["pieces_not_built"] == ["f_sill"] and sill["build"] is False
    b = _well()
    b["furniture"].append(dict(sill, type_method="block_name", build=True))
    assert TB.stair_well_parts(b) == []
    # synthetic-37: the opening stands in a wide stair room with a 5 cm sliver along two wall faces round it (a hole of
    # the room): the room's wide west part joins the south part to the door, no part is cut off (the old split through
    # the hole opened 2.1 m2); and a 5 cm strip alone is no way: there the part beyond is the well
    hole = _well()
    hole["rooms"][0]["polygon"] = _rect(7.0, 0.57, 12.45, 6.03)
    hole["slabs"][0]["openings"][0]["polygon"] = _rect(9.95, 3.24, 12.40, 4.88)
    assert TB.stair_well_parts(hole) == []
    strip = _well()
    strip["slabs"][0]["openings"][0]["polygon"] = _rect(9.95, 3.24, 12.40, 4.88)
    assert len(TB.stair_well_parts(strip)) == 1


# ------------------------------------------------------------------------------------------- B6 drawn flues (R29)

def _flue_piece(pid, lid, signs=None, ftype="unknown", c=(5.28, 9.15), size=(0.25, 0.25)):
    return {"id": pid, "level_id": lid, "type": ftype, "source": "from_documents", "type_method": "none",
            "footprint": {"center": list(c), "size": list(size), "rotation_deg": 0.0},
            "drawn_signs": {"diagonal": True} if signs is None else signs, "evidence": [{"entity": "LWPOLYLINE:1"}]}


def _box_drawn(c=(5.28, 9.15), s=0.25, hatched=False, diagonal=True):
    x0, y0 = c[0] - s / 2, c[1] - s / 2
    lines = [((x0, y0), (x0 + s, y0)), ((x0 + s, y0), (x0 + s, y0 + s)), ((x0 + s, y0 + s), (x0, y0 + s)),
             ((x0, y0 + s), (x0, y0))] + ([((x0, y0), (x0 + s, y0 + s))] if diagonal else [])
    if hatched:
        lines += [((x0 + 0.02 * k, y0 + 0.01), (x0 + 0.02 * k, y0 + s - 0.01)) for k in range(2, 12)]
    return _drawn(lines, layer="baca")


REGIONS = {"L1": "r3", "L1b": "r21", "L2": "r4", "L3": "r4"}


def _flue_building(pieces):
    return {"levels": [{"id": "L1", "elevation": 3.0}, {"id": "L1b", "elevation": 3.0, "base_level_id": "L1"},
                       {"id": "L2", "elevation": 6.0}, {"id": "L3", "elevation": 9.0}], "furniture": pieces}


def test_b6_a_box_with_a_diagonal_on_stacked_plans_is_a_flue_stack():
    from wenart.ingest.generic import flues as FL
    b = _flue_building([_flue_piece("f_1", "L1"), _flue_piece("f_2", "L2"), _flue_piece("f_3", "L3")])
    got = FL.stacks(b, {k: _box_drawn() for k in ("L1", "L2", "L3")}, REGIONS)
    assert len(got) == 1 and got[0]["kind"] == "flue" and got[0]["pieces"] == ["f_1", "f_2", "f_3"]
    assert got[0]["levels"] == ["L1", "L2", "L3"] and got[0]["drawings"] == ["r3", "r4"]
    b = _flue_building([_flue_piece("f_1", "L1", signs={"cross": True}), _flue_piece("f_2", "L2", signs={"cross": True})])
    assert FL.stacks(b, {"L1": _box_drawn(), "L2": _box_drawn()}, REGIONS)[0]["kind"] == "shaft"


def test_b6_toilets_basins_columns_and_one_storey_never_become_flues():
    from wenart.ingest.generic import flues as FL
    drawn = {k: _box_drawn() for k in ("L1", "L1b", "L2", "L3")}
    # real06's toilets and basins: typed, or with a bowl's or a drain's signs, or no diagonal at all
    for p in ([_flue_piece("f_1", "L1", ftype="toilet"), _flue_piece("f_2", "L2", ftype="toilet")],
              [_flue_piece("f_1", "L1", signs={"diagonal": True, "drain": True}),
               _flue_piece("f_2", "L2", signs={"diagonal": True, "drain": True})],
              [_flue_piece("f_1", "L1", signs={"curved": True, "diagonal": True}),
               _flue_piece("f_2", "L2", signs={"curved": True, "diagonal": True})]):
        assert FL.stacks(_flue_building(p), drawn, REGIONS) == []
    # a plain box, no diagonal drawn
    p = [_flue_piece("f_1", "L1", signs={}), _flue_piece("f_2", "L2", signs={})]
    assert FL.stacks(_flue_building(p), {k: _box_drawn(diagonal=False) for k in drawn}, REGIONS) == []
    # real02's columns: a box hatched inside (many strokes), or on a structure layer
    p = [_flue_piece("f_1", "L1"), _flue_piece("f_2", "L2")]
    assert FL.stacks(_flue_building(p), {k: _box_drawn(hatched=True) for k in drawn}, REGIONS) == []
    col = [dict(x, evidence=[{"entity": "LWPOLYLINE:1", "layer": "KOLON"}]) for x in p]
    assert FL.stacks(_flue_building(col), drawn, REGIONS) == []
    # one drawing only (copied storeys), or two plan parts of one storey: no stack
    assert FL.stacks(_flue_building([_flue_piece("f_2", "L2"), _flue_piece("f_3", "L3")]), drawn, REGIONS) == []
    assert FL.stacks(_flue_building([_flue_piece("f_1", "L1"), _flue_piece("f_b", "L1b")]), drawn, REGIONS) == []
    # without the reader's strokes nothing is decided
    assert FL.stacks(_flue_building(p), {}, REGIONS) == []


# ----------------------------------------------------------------- B7 the floor hatch round a WC's fixture blocks

def test_b7_hela_is_a_toilet_and_a_floor_hatch_does_not_join_the_fixture_blocks():
    from wenart.furniture import wet_fixtures as WF
    from wenart.ingest.generic import symbols as SY
    from wenart.ingest.generic.model import Stroke
    assert SY.abbreviation_type("Hela-2") == "toilet" and SY.abbreviation_type("hela taş") == "toilet"
    assert SY.abbreviation_type("Lav-1") == "washbasin" and WF.text_types(["HELA"]) == ["toilet"]

    def ring(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    hatch = Stroke(id="HATCH:FD88#0", kind="polyline", pts=ring(0, 0, 2.07, 1.0), closed=True, layer="tarama")
    hela = Stroke(id="INSERT:BA93/0", kind="polyline", pts=ring(1.16, 0.25, 1.78, 0.72), closed=True, layer="0",
                  block="Hela-2")
    lav = Stroke(id="INSERT:BA94/0", kind="polyline", pts=ring(0.47, 0.65, 0.92, 0.98), closed=True, layer="0",
                 block="Lav-1")
    stub = Stroke(id="LINE:B8BD", kind="line", pts=[(0.0, 0.0), (0.0, 0.064)], layer="DUVAR")
    table, _src = SY.load_size_table()
    parts = SY.split_composite(SY.Cluster(SY._segments([hatch, hela, lav, stub], set())), table)
    assert sorted(SY._block_chain(p) for p, _n in parts) == ["Hela-2", "Lav-1"] and all(n == 1 for _p, n in parts)
    # a cluster with no named fixture block keeps the old way (the hatch stays with it)
    door = Stroke(id="INSERT:B91E/0", kind="polyline", pts=ring(0.1, 0.1, 0.2, 0.9), closed=True, layer="kapi",
                  block="fm-door1")
    parts = SY.split_composite(SY.Cluster(SY._segments([hatch, door], set())), table)
    assert any(any(s.id.startswith("HATCH:") for s in p.segs) for p, _n in parts)


def test_b7_real17_dus_2_draws_no_fixture_and_its_wc_types_its_toilet_and_basin():
    """real17 L1 (the fixture, from a reading of this round's code): the 'WC' r_L1_wc_2's squat toilet and basin are
    typed from their blocks; the 'Duş' r_L1_dus_2 holds no drawn piece (the drawing draws none: the AI furnishes it)."""
    data = json.loads((ROOT / "tests" / "fixtures" / "wet_rooms_20261129.json").read_text(encoding="utf-8"))["real17"]
    types = sorted((f["type"], f.get("type_method")) for f in data["furniture_5cB"])
    assert types == [("toilet", "block_name"), ("washbasin", "block_name")]
    assert {r["id"] for r in data["rooms_5cB"]} == {"r_L1_wc_2", "r_L1_dus_2"}
    assert not any(f.get("room_id") == "r_L1_dus_2" for f in data["furniture_5cB"])


# ------------------------------------------------------------------------- B8 the round 5a4 review risks: case table

def _dec(size, c, texts=(), **signs):
    """``wet_fixtures.decide`` on a candidate in a 2.6 x 2.2 m bathroom missing every role: the decided type or None."""
    from shapely.geometry import Polygon

    from wenart.furniture import wet_fixtures as WF
    room = Polygon([(0, 0), (2.6, 0), (2.6, 2.2), (0, 2.2)])
    cand = {"center": list(c), "size": list(size), "rotation_deg": 0.0, "signs": dict(signs),
            "texts": [{"text": t, "pos": list(c)} for t in texts]}
    d = WF.decide(cand, WF.Context(room_poly=room, wet=True, missing=frozenset({"bath", "basin", "wc"})))
    return d.type if d.decided else None


def _members(furn):
    from tests import test_audit_round5a_20261127 as T5A
    return T5A._members(furn)


def _box_seat_tub():
    """The review's box_seat probe: a 1.70 x 0.75 m tub with its drain holding a 0.70 m square with a diagonal."""
    from tests import test_audit_round5a_20261127 as T5A
    tub = T5A._wuntyped("f_tub", (0.85, 1.825), (1.7, 0.75),
                        parts=[T5A._wpart((0.85, 1.825), (1.7, 0.75), drain=True),
                               T5A._wpart((1.325, 1.825), (0.70, 0.70), diagonal=True)],
                        signs={"drain": True, "diagonal": True})
    return _members([tub])


def _named(text, size, signs=None):
    from wenart.furniture import wet_fixtures as WF
    return WF.text_names([{"text": text}], list(size), signs or {})[0]


def _bay(size, texts, ftype):
    from wenart.furniture import infer as IF
    f = {"id": "f", "type": "unknown", "footprint": {"center": [1, 1], "size": list(size), "rotation_deg": 0.0},
         "drawn_texts": [{"id": f"T{k}", "text": t, "pos": [1, 1]} for k, t in enumerate(texts)]}
    return IF.text_vetoes(f, ftype)


def _real14_cm():
    """real14 L1 (fixture): the 'Ç.M.' box in the counter run's bay: code types it a washer, not built on its own."""
    from wenart.furniture import infer as IF
    data = json.loads((ROOT / "tests" / "fixtures" / "wet_rooms_20261129.json").read_text(encoding="utf-8"))["real14"]
    b = {"rooms": data["rooms"], "furniture": copy.deepcopy(data["furniture"]), "openings": [], "walls": [],
         "levels": data["levels"], "project": {}}
    box = next(f for f in b["furniture"] if f["id"] == "f_L1_066")
    got = IF.type_by_code(b, box)
    return got and (got["type"], got["method"], got.get("build"), got.get("in_counter"))


def _wc_flip_band():
    """B8 f: real09's wall-hung WC bowl over side gaps 0.00-0.25 m: the decision never jumps from one type to another
    within 3.5 cm (a basin up to 0.110 m, a WC from 0.150 m: a 3 mm move near the ramp end turns it into an AI question,
    never into a basin)."""
    from tests import test_audit_round5a_20261127 as T5A
    gaps = [k / 1000.0 for k in range(0, 251, 1)]
    got = [T5A._wc_ramp_case(g) for g in gaps]
    flips = [(gaps[i], gaps[j]) for i in range(len(gaps)) for j in range(i + 1, min(len(gaps), i + 36))
             if got[i] and got[j] and got[i] != got[j]]
    return flips, got[gaps.index(0.153)], got[gaps.index(0.148)]


def _falls(end_at_drain):
    """The reader's sign: a fall line on the box's diagonal ending at the drain gives ``falls``; a bath screen's line
    on the diagonal that stops short of it does not."""
    import math as _m

    from shapely.geometry import box

    from tests import test_audit_round5a_20261127 as T5A
    from wenart.ingest.generic import symbols as SY
    drain = (1.62, 0.81)                                                    # a corner drain on the box's diagonal
    circle = [(drain[0] + 0.04 * _m.cos(a / 8 * _m.pi), drain[1] + 0.04 * _m.sin(a / 8 * _m.pi)) for a in range(17)]
    end = (1.60, 0.80) if end_at_drain else (1.0, 0.5)
    segs = [T5A._seg("O1", [(0, 0), (1.8, 0)]), T5A._seg("O2", [(1.8, 0), (1.8, 0.9)]),
            T5A._seg("O3", [(1.8, 0.9), (0, 0.9)]), T5A._seg("O4", [(0, 0.9), (0, 0)]),
            T5A._seg("D1", [(0.05, 0.025), end]),
            T5A._seg("C1", circle, {"center": drain, "radius": 0.04, "start_deg": 0.0, "end_deg": 360.0})]
    return SY.fixture_signs(segs, box(0, 0, 1.8, 0.9))


B8_CASES = [
    # (a) an X with a drain on a square smaller than any tray: a floor drain box or a washer, never a tray
    ("a 0.60 square drain + X in the corner: not a tray", lambda: _dec((0.6, 0.6), (2.3, 0.3), drain=True, cross=True),
     None),
    ("a 0.50 square drain + X in the corner: not a tray", lambda: _dec((0.5, 0.5), (2.35, 0.25), drain=True,
                                                                       cross=True), None),
    ("a 0.45 square drain + X in the corner: not a tray", lambda: _dec((0.45, 0.45), (2.375, 0.225), drain=True,
                                                                       cross=True), None),
    ("a 0.60 washer drawn with an X and its knobs: not a tray", lambda: _dec((0.6, 0.6), (1.3, 0.3), drain=True,
                                                                             cross=True), None),
    ("a 0.60 X box with 'Ç.M.': the washer", lambda: _dec((0.6, 0.6), (1.3, 0.3), ["Ç.M."], drain=True, cross=True),
     "washing_machine"),
    ("a 1.20 shower area drain + X stays a shower", lambda: _dec((1.2, 1.2), (0.6, 1.6), drain=True, cross=True),
     "shower"),
    ("real14's 0.57 m tray with its drain and fall line stays a shower (M2)",
     lambda: _dec((0.57, 0.57), (2.315, 1.915), drain=True, diagonal=True), "shower"),
    # (b) walk-in trays with falls to the drain
    ("walk-in 1.80 x 0.90 drain + falls to it: a shower", lambda: _dec((1.8, 0.9), (0.9, 1.75), drain=True,
                                                                       diagonal=True, falls=True), "shower"),
    ("walk-in 1.70 x 0.80 drain + X: a shower", lambda: _dec((1.7, 0.8), (0.85, 1.8), drain=True, cross=True),
     "shower"),
    ("walk-in 1.60 x 0.90 drain + falls to it: a shower", lambda: _dec((1.6, 0.9), (0.8, 1.75), drain=True,
                                                                       diagonal=True, falls=True), "shower"),
    ("tub 1.80 x 0.80 drain + a bath screen's diagonal: a tub", lambda: _dec((1.8, 0.8), (0.9, 1.8), drain=True,
                                                                              diagonal=True), "bathtub"),
    ("tub 1.70 x 0.75 drain + diagonal: a tub", lambda: _dec((1.7, 0.75), (0.85, 1.825), drain=True, diagonal=True),
     "bathtub"),
    ("the reader: a fall line ending at the drain is 'falls'", lambda: _falls(True).get("falls"), True),
    ("the reader: a bath screen's line stopping short of the drain is no 'falls'", lambda: _falls(False).get("falls"),
     None),
    # (c) a tub holding a 0.70 m square with a diagonal stays the tub
    ("box_seat: the 1.70 x 0.75 tub with its 0.70 square: the tub on its own outline", _box_seat_tub,
     [("f_tub", "bathtub")]),
    # (d) a floor boiler's or hot-water tank's word names its square box
    ("'BOYLER' in a 0.70 square: technical", lambda: _named("BOYLER", (0.7, 0.7)), ["technical"]),
    ("'KAZAN' in a 0.80 square: technical", lambda: _named("KAZAN", (0.8, 0.8)), ["technical"]),
    ("'SICAK SU' in a 0.75 square: technical", lambda: _named("SICAK SU", (0.75, 0.75)), ["technical"]),
    ("'E.ŞOFBEN' (wall-hung) over a 0.89 x 0.87 tray: a note (M1)", lambda: _named("E.ŞOFBEN", (0.89, 0.87)), []),
    ("'BOYLER' over a 0.80 tray with its drain: a note", lambda: _named("BOYLER", (0.8, 0.8), {"drain": True}), []),
    ("'BOYLER' in a 1.0 square: a note", lambda: _named("BOYLER", (1.0, 1.0)), []),
    # (e) a bay label vetoes a sink only on a bay
    ("'Ç.M.' + 'H.KOMBİ.' on real14's 1.28 x 0.54 bay: no sink", lambda: _bay((1.28, 0.54), ["Ç.M.", "H.KOMBİ."],
                                                                            "sink_kitchen"), True),
    ("'Ç.M.' on a 3.0 x 0.60 counter run: the run's sink stays", lambda: _bay((3.0, 0.6), ["Ç.M."], "sink_kitchen"),
     False),
    ("'B.M.' on a 2.4 x 0.62 run: no veto", lambda: _bay((2.4, 0.62), ["B.M."], "sink_kitchen"), False),
    # (f) real09's WCs near the ramp end: never a type flip within 5 cm
    ("real09's WC across 0-25 cm side gaps: no type flip within 3.5 cm (basin to 0.110, WC from 0.150); 0.153 a WC, 0.148 the AI's", _wc_flip_band,
     ([], "toilet", None)),
    # (g) a word inside a box types the appliance it names when the box fits
    ("real14's 'Ç.M.' box in the counter's bay: a washer, typed, not built", _real14_cm,
     ("washing_machine", "name_text", False, "f_L1_020")),
]


def test_b8_g_a_washer_in_a_counter_bay_is_typed_not_built_whatever_typed_it():
    """B8 g: the copies of a typed washer (another level, a twin, the size) stand in the bay too: not built on their own
    (the build makes no gap for a washer in a run: built, it stood buried in the counter)."""
    from wenart.furniture import infer as IF
    data = json.loads((ROOT / "tests" / "fixtures" / "wet_rooms_20261129.json").read_text(encoding="utf-8"))["real14"]
    furn = copy.deepcopy(data["furniture"])
    box = next(f for f in furn if f["id"] == "f_L1_066")
    box.update(type="washing_machine", type_method="level", build=True)
    box.pop("not_built_reason", None)
    free = dict(copy.deepcopy(box), id="f_free", footprint={"center": [6.0, 3.0], "size": [0.6, 0.6], "rotation_deg": 0})
    b = {"rooms": data["rooms"], "furniture": furn + [free]}
    assert IF.counter_bay_appliances(b) == ["f_L1_066"]
    assert box["build"] is False and box["in_counter"] == "f_L1_020" and box["type"] == "washing_machine"
    assert free["build"] is True and "in_counter" not in free


@pytest.mark.parametrize("name,run,want", B8_CASES, ids=[c[0] for c in B8_CASES])
def test_b8_case_table(name, run, want):
    """Round 5c-B (B8): the round 5a4 review's risks (a)-(g), positive and negative, one classifier."""
    assert run() == want, name
