"""Round R2 (9 Dec 2026), item 7: the packet's questions.

7a: a loop finding's point is the vision model's, never the drawing's. A finding with no element and a plan kind is tested against
the level's plan (``questions.place_check``): off the plan, its place is dropped and kept as ``place_stored``, so the packet does not
draw a ring on a title block. 7b: a region that holds two drawings is listed as a ``region_split`` question with its two title
texts, recorded only. The producer is ``wenart.reading_agent.questions``; its consumer is ``packet.question_images`` and the reader.
No pod, no model, no network.
"""
from __future__ import annotations

from wenart.reading_agent import BUILTIN
from wenart.reading_agent import questions as Q
from wenart.reading_agent.source import Source


def _p(**kw) -> dict:
    return dict(BUILTIN, **kw)


def _building(n_walls: int = 24) -> dict:
    """One level, a 20 x 12 m rectangle drawn as ``n_walls`` short walls."""
    pts = [(x, 0.0) for x in range(0, 20)] + [(20.0, y) for y in range(0, 12)]
    walls = []
    for i in range(n_walls):
        a = pts[i % len(pts)]
        b = pts[(i + 1) % len(pts)]
        walls.append({"id": f"w_L1_{i + 1:03d}", "level_id": "L1", "start": list(a), "end": list(b), "thickness": 0.2})
    walls.append({"id": "w_L1_900", "level_id": "L1", "start": [0.0, 12.0], "end": [20.0, 12.0], "thickness": 0.2})
    walls.append({"id": "w_L1_901", "level_id": "L1", "start": [0.0, 0.0], "end": [0.0, 12.0], "thickness": 0.2})
    return {"levels": [{"id": "L1", "order": 1, "elevation": 3.0}], "walls": walls, "rooms": [], "openings": [], "furniture": [],
            "level_marks": [], "documents": [], "site": {}}


def _row(kind="balcony_missing", place=(10.0, 16.0), ids=(), **kw) -> dict:
    return dict({"id": "loop/p/L1|inventory|x:0", "level": "L1", "place": None if place is None else list(place), "check": "inventory", "kind": kind, "cause": "slab",
                 "status": "open", "description": "the drawing has a balcony here", "element_ids": list(ids), "confidence": 0.7,
                 "crop": None}, **kw)


def _draft(rows=(), regions=()) -> dict:
    return {"self_check": {"findings": []}, "loop_findings": {"rows": list(rows)}, "per_level": {}, "levels": [], "stairs": [],
            "completions": [], "regions": list(regions)}


# ============================================================================================================ item 7a
def test_item7a_a_point_off_the_plan_is_dropped_and_kept_as_place_stored():
    src = Source("p", _building(), {})
    chk = Q.place_check(src, _row(place=(10.0, 16.0)), _p())
    assert chk["state"] == "off_plan" and chk["distance_m"] == 4.0 and chk["walls"] >= 20
    qs = Q.build(src, _draft([_row(place=(10.0, 16.0))]), _p())
    q = next(x for x in qs if x["kind"] == "loop_finding")
    assert q["place"] is None and q["place_stored"] == [10.0, 16.0] and q["place_check"]["state"] == "off_plan"


def test_item7a_a_point_on_the_plan_keeps_its_place():
    src = Source("p", _building(), {})
    for pt in ((10.0, 6.0), (10.0, 12.4)):                     # inside, and 0.4 m outside (inside the 0.5 m reach)
        chk = Q.place_check(src, _row(kind="room_missing", place=pt), _p())
        assert chk["state"] == "on_plan", (pt, chk)
    assert Q.place_check(src, _row(kind="room_missing", place=(10.0, 12.6)), _p())["state"] == "off_plan"
    q = next(x for x in Q.build(src, _draft([_row(place=(10.0, 6.0))]), _p()) if x["kind"] == "loop_finding")
    assert q["place"] == [10.0, 6.0] and "place_stored" not in q and q["place_check"]["state"] == "on_plan"


def test_item7a_the_reach_is_a_named_threshold():
    src = Source("p", _building(), {})
    assert Q.place_check(src, _row(kind="room_missing", place=(10.0, 13.5)), _p(loop_place_reach_m=2.0))["state"] == "on_plan"
    assert Q.place_check(src, _row(kind="room_missing", place=(10.0, 13.5)), _p(loop_place_reach_m=0.5))["state"] == "off_plan"


def test_review_s6_a_balcony_may_stand_one_named_depth_outside_the_walls_other_kinds_keep_the_plan_reach():
    src = Source("p", _building(), {})
    # 1.5 m outside the hull (12 m deep plan, point at y = 13.5): a balcony is drawn there, a room is not
    assert Q.place_check(src, _row(kind="balcony_missing", place=(10.0, 13.5)), _p())["state"] == "on_plan"
    assert Q.place_check(src, _row(kind="room_missing", place=(10.0, 13.5)), _p())["state"] == "off_plan"
    chk = Q.place_check(src, _row(kind="balcony_missing", place=(10.0, 13.5)), _p())
    assert chk["reach_m"] == _p()["loop_balcony_depth_m"] and Q.place_check(src, _row(kind="stair_missing", place=(10.0, 13.5)), _p())["reach_m"] == 0.5
    # beyond the named depth (4 m off, the title block of the real19 case) it is off the plan again; the depth is a named threshold
    assert Q.place_check(src, _row(kind="balcony_missing", place=(10.0, 16.0)), _p())["state"] == "off_plan"
    assert Q.place_check(src, _row(kind="balcony_missing", place=(10.0, 16.0)), _p(loop_balcony_depth_m=5.0))["state"] == "on_plan"
    assert Q.place_check(src, _row(kind="balcony_missing", place=(10.0, 13.5)), _p(loop_balcony_depth_m=1.0))["state"] == "off_plan"


def test_item7a_findings_that_need_no_test_are_left_alone():
    src = Source("p", _building(), {})
    far = (10.0, 30.0)
    assert Q.place_check(src, _row(place=far, ids=["w_L1_001"]), _p()) is None              # an element names it
    assert Q.place_check(src, _row(place=far, point_from_drawing=True), _p()) is None       # moved to a drawn text
    assert Q.place_check(src, _row(kind="plan_not_read", place=far), _p()) is None          # outside the walls by definition
    assert Q.place_check(src, _row(place=None), _p()) is None
    assert Q.place_check(src, dict(_row(place=far), level=None), _p()) is None
    q = next(x for x in Q.build(src, _draft([_row(kind="plan_not_read", place=far)]), _p()) if x["kind"] == "loop_finding")
    assert q["place"] == [10.0, 30.0] and "place_check" not in q


def test_item7a_a_barely_read_level_is_not_tested():
    src = Source("p", _building(n_walls=5), {})
    walls = src.plan_footprint("L1")[1]
    assert walls < BUILTIN["loop_place_walls_min"]
    chk = Q.place_check(src, _row(place=(10.0, 30.0)), _p())
    assert chk["state"] == "unknown"
    q = next(x for x in Q.build(src, _draft([_row(place=(10.0, 30.0))]), _p()) if x["kind"] == "loop_finding")
    assert q["place"] == [10.0, 30.0] and q["place_check"]["state"] == "unknown" and "place_stored" not in q


def test_item7a_the_loop_row_of_the_draft_carries_the_drawing_point_flag():
    from wenart.reading_agent import draft as D

    rows = D.loop_rows([{"id": "a", "level": "L1", "place": [1, 2], "kind": "room_missing", "point_from_drawing": {"moved_m": 3.0}},
                        {"id": "b", "level": "L1", "place": [1, 2], "kind": "room_missing"}])
    by = {r["loop_id"]: r for r in rows}                     # round R3 (item 2): the row's id is the packet's lf_ id, the loop's own is loop_id
    assert by["a"]["point_from_drawing"] is True and by["b"]["point_from_drawing"] is False


# ============================================================================================================ item 7b
class _Src:
    """A source with texts only: the regions' text entities (``{id, text, at, layer, height}``) in drawing units."""

    def __init__(self, texts: list, mpu: float = 0.01):
        self._texts = texts
        self.regions = {"r1": {"id": "r1", "metres_per_unit": mpu}}

    def texts_in(self, file, box, limit=200):
        return [t for t in self._texts if box[0] <= t["at"][0] <= box[2] and box[1] <= t["at"][1] <= box[3]][:limit]


def _t(i, text, x, y):
    return {"id": f"TEXT:{i}", "text": text, "at": [float(x), float(y)], "layer": "t", "height": 20.0}


def _region(**kw) -> dict:
    return dict({"id": "r1", "file": "a.dxf", "class": "floor_plan", "use": "read", "level": "L1", "box": [0, 0, 5000, 3000]}, **kw)


def test_item7b_two_titles_apart_make_a_region_split_with_both_texts():
    src = _Src([_t(1, "1. KAT PLANI", 500, 2800), _t(2, "CATI PLANI", 3800, 2800), _t(3, "ODA", 1000, 1000)])
    out = Q.region_splits(src, {"regions": [_region()]}, _p())
    assert len(out) == 1 and out[0]["region"] == "r1" and out[0]["level"] == "L1"
    assert [(t["text"], t["class"]) for t in out[0]["titles"]] == [("1. KAT PLANI", "floor_plan"), ("CATI PLANI", "roof_plan")] \
        or sorted((t["text"], t["class"]) for t in out[0]["titles"]) == [("1. KAT PLANI", "floor_plan"), ("CATI PLANI", "roof_plan")]
    assert all(t["id"].startswith("TEXT:") for t in out[0]["titles"])


def test_item7b_one_title_a_repeated_title_close_titles_and_details_make_no_split():
    p = _p()
    assert Q.region_splits(_Src([_t(1, "1. KAT PLANI", 500, 2800)]), {"regions": [_region()]}, p) == []
    # the same title twice (a copy of the label), however far apart
    assert Q.region_splits(_Src([_t(1, "1. KAT PLANI", 500, 2800), _t(2, "1. KAT PLANI", 4000, 2800)]), {"regions": [_region()]}, p) == []
    # two titles 1 m apart (a title and its subtitle)
    assert Q.region_splits(_Src([_t(1, "1. KAT PLANI", 500, 2800), _t(2, "CATI PLANI", 560, 2800)]), {"regions": [_region()]}, p) == []
    # a detail at a detail scale is no drawing title
    assert Q.region_splits(_Src([_t(1, "1. KAT PLANI", 500, 2800), _t(2, "PLAN 1:20", 4000, 2800)]), {"regions": [_region()]}, p) == []
    # an ignored region and a section are not asked
    two = [_t(1, "1. KAT PLANI", 500, 2800), _t(2, "CATI PLANI", 4000, 2800)]
    assert Q.region_splits(_Src(two), {"regions": [_region(use="ignored")]}, p) == []
    assert Q.region_splits(_Src(two), {"regions": [_region(**{"class": "section"})]}, p) == []


def test_item7b_the_gap_is_a_named_threshold_in_metres_of_the_region():
    two = [_t(1, "1. KAT PLANI", 500, 2800), _t(2, "CATI PLANI", 1000, 2800)]               # 5 m apart at 0.01 m per unit
    assert len(Q.region_splits(_Src(two), {"regions": [_region()]}, _p(region_split_gap_m=3.0))) == 1
    assert Q.region_splits(_Src(two), {"regions": [_region()]}, _p(region_split_gap_m=6.0)) == []
    assert len(Q.region_splits(_Src(two, mpu=0.001), {"regions": [_region()]}, _p(region_split_gap_m=3.0))) == 0


def test_item7b_the_question_is_recorded_only_and_comes_before_the_major_findings():
    src = Source("p", _building(), {})
    two = [_t(1, "1. KAT PLANI", 500, 2800), _t(2, "CATI PLANI", 3800, 2800)]
    src.texts_in = _Src(two).texts_in                                                      # the reading's drawing, in this test
    src.regions = {"r1": {"id": "r1", "metres_per_unit": 0.01}}
    qs = Q.build(src, _draft([_row(place=(10.0, 6.0))], [_region()]), _p())
    sp = [q for q in qs if q["kind"] == "region_split"]
    assert len(sp) == 1 and sp[0]["answer_kind"] is None and sp[0]["region"] == "r1" and sp[0]["points_at"] == ["r1"]
    assert sp[0]["draft_answer"]["titles"] and "1. KAT PLANI" in sp[0]["why"] and "CATI PLANI" in sp[0]["why"]
    kinds = [q["kind"] for q in qs]
    assert kinds.index("region_split") < kinds.index("loop_finding")
    assert "region_split" not in Q.ANSWER_KINDS


def test_item7_the_new_thresholds_are_in_yaml_and_builtin():
    import yaml
    from pathlib import Path

    y = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["reading_agent"]
    for k in ("loop_place_reach_m", "loop_place_walls_min", "region_split_texts_min", "region_split_gap_m"):
        assert k in y and y[k] == BUILTIN[k], k
