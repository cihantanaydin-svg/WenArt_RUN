"""Round R4 (10 Dec 2026): what the reasoning reader proposes must close the room, not open new findings (phase 2).

One section per cause of ``docs/progress.md`` "Round R4"; each test has the wrong case that failed on the code of round R3.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest


# ------------------------------------------------------------------------------------------------------ cause 1: applied walls
def _stroke(i, layer, a, b):
    return SimpleNamespace(id=i, layer=layer, pts=[a, b], closed=False, arc=None, kind="line", linetype=None)


def _page(strokes):
    return SimpleNamespace(strokes=strokes, texts=[])


def _wall(wid, a, b, t=0.2, layer=None, rule=None, lid="L0"):
    ev = {"file": "x.dxf", "method": "vector", "confidence": 0.9}
    if layer:
        ev["layer"] = layer
    if rule:
        ev["rule"] = rule
    return {"id": wid, "level_id": lid, "start": list(a), "end": list(b), "thickness": t, "evidence": [ev]}


def test_cause1_a_wall_the_reader_built_is_no_vote_that_its_layer_draws_walls():
    from wenart import reading_check as RC

    drawn = _wall("w1", (0, 0), (5, 0), layer="WALL")
    agent = _wall("w2", (0, 3), (5, 3), layer="DOORS", rule="reading_agent_line_role")
    assert RC.model_wall_layers([drawn, agent]) == {"WALL"}, "the layer of the reader's wall says nothing about the layer"
    # a drawn wall on the same layer is a vote, as before
    assert RC.model_wall_layers([drawn, _wall("w3", (0, 6), (5, 6), layer="DOORS")]) == {"WALL", "DOORS"}


def test_cause1_applied_walls_do_not_open_rc4_on_the_other_strokes_of_their_layer():
    """The real13 fall: 31 walls built from a door layer's line sets made every stroke of that layer a drawn wall face."""
    from wenart import reading_check as RC

    tf = (1, 0, 0, 0, 1, 0)
    # a door layer: two pairs of lines far from every wall (door leaves drawn as parallel lines 0.2 m apart)
    strokes = [_stroke("a", "DOORS", (10, 0), (10, 4)), _stroke("b", "DOORS", (10.2, 0), (10.2, 4)),
               _stroke("c", "DOORS", (12, 0), (12, 4)), _stroke("d", "DOORS", (12.2, 0), (12.2, 4))]
    page = _page(strokes)
    base = [_wall("w1", (0, 0), (5, 0), layer="WALL")]
    agent = _wall("w2", (0, 3), (5, 3), layer="DOORS", rule="reading_agent_line_role")
    before = RC.wall_findings(RC.drawn_wall_segments(page, tf, RC.model_wall_layers(base)), base, "L0")
    after = RC.wall_findings(RC.drawn_wall_segments(page, tf, RC.model_wall_layers(base + [agent])), base + [agent], "L0")
    assert not [f for f in before if f["check"] == "RC4"]
    assert not [f for f in after if f["check"] == "RC4"], "the reader's wall opened RC4 on its layer's other strokes"
    # the wrong case: a DRAWN wall on that layer is a vote, and the strokes elsewhere on it are faces the model lacks
    drawn = _wall("w2", (0, 3), (5, 3), layer="DOORS")
    votes = RC.wall_findings(RC.drawn_wall_segments(page, tf, RC.model_wall_layers(base + [drawn])), base + [drawn], "L0")
    assert [f for f in votes if f["check"] == "RC4"], "a drawn wall's layer still counts"


def _net():
    return {"walls": [_wall("wa", (0, 0), (0, 5), 0.3), _wall("wb", (5, 0), (5, 5), 0.3)]}


def test_cause1_the_reader_wall_joins_the_walls_it_nearly_meets():
    from wenart.ingest import agent_build as AB

    b = _net()
    w = _wall("n", (0.1, 2.0), (4.8, 2.0), 0.08)
    joins = AB.join_wall(b, w)
    assert w["start"] == [0.0, 2.0] and w["end"] == [5.0, 2.0], "both ends move along the axis onto the centre lines"
    assert {j["to"] for j in joins} == {"wa", "wb"} and all(j["how"] == "meets" for j in joins)
    assert w["thickness"] == 0.08, "join_wall moves ends only: the thickness is the line's (review fix S6)"


def test_cause1_a_measured_pair_keeps_its_thickness_and_a_far_end_stays_free():
    from wenart.ingest import agent_build as AB

    b = _net()
    w = _wall("n", (0.1, 2.0), (3.0, 2.0), 0.08)           # the east end is 2 m from any wall: free
    joins = AB.join_wall(b, w)
    assert [j["end"] for j in joins] == ["start"] and w["end"] == [3.0, 2.0] and w["thickness"] == 0.08
    far = _wall("f", (1.0, 2.0), (4.0, 2.0), 0.08)         # both ends 1.0 m from the walls: more than the builder's join tolerance
    assert AB.join_wall(b, far) == [] and far["start"] == [1.0, 2.0] and far["thickness"] == 0.08


def test_cause1_the_join_tolerance_is_the_builders_and_a_wall_is_never_swallowed():
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import core

    assert AB.wall_join_m() == core.JOIN_MAX_M
    b = {"walls": [_wall("wa", (0, 0), (0, 5), 0.2), _wall("wb", (0.3, 0), (0.3, 5), 0.2)]}
    short = _wall("s", (0.05, 2.0), (0.25, 2.0), 0.1)      # 0.2 m long between two walls: moving both ends would flip it
    AB.join_wall(b, short)
    assert math.hypot(short["end"][0] - short["start"][0], short["end"][1] - short["start"][1]) >= 0.05
    parallel = _wall("p", (0.0, 1.0), (0.0, 4.0), 0.1)     # runs along wa: never "met" by it
    assert AB.join_wall({"walls": [_wall("wa", (0, 0), (0, 5), 0.2)]}, parallel) == []


def test_cause1_the_collinear_run_snaps_onto_the_end_it_continues():
    from wenart.ingest import agent_build as AB

    b = {"walls": [_wall("wa", (0, 0), (4, 0), 0.2)]}
    w = _wall("n", (4.25, 0.02), (9.0, 0.02), 0.2)
    joins = AB.join_wall(b, w)
    assert joins and joins[0]["how"] == "end" and abs(w["start"][0] - 4.0) < 1e-6 and abs(w["start"][1] - 0.02) < 1e-6


def _dec(**eff):
    e = {"op": "line_role", "level": "L0", "role": "wall", "was": "notation", "target": "ls_L0_1", "entities": "LINE:A1", "from_box": True,
         "line": [[0.1, 2.0], [4.8, 2.0]], "width": 0.08, "pair": False, "layer": "DOORS"}
    e.update(eff)
    return {"id": "p1", "kind": "line_role", "label": "inferred", "reason": "r", "effect": e, "model": "m", "round": 3, "confidence": 0.7}


def test_cause1_set_line_role_joins_the_wall_and_says_so():
    from wenart.ingest import agent_build as AB

    b = _net()
    b["levels"] = [{"id": "L0"}]
    out = AB.set_line_role(b, _dec(), {}, None)
    assert out["outcome"] == "applied" and "joined at 2 end(s)" in out["message"], out
    new = [w for w in b["walls"] if w["id"].startswith("w_L0_a")][0]
    assert new["start"] == [0.0, 2.0] and new["end"] == [5.0, 2.0] and new["thickness"] == 0.1, \
        "a single line is a partition (no thin wall on the level: the named default), not the 0.3 m walls it meets"
    assert new["adjusted_by_ai"]["changed"]["joined"] and out["changed"]["joined"]
    assert new["evidence"][0]["rule"] == "reading_agent_line_role" and new["evidence"][0]["layer"] == "DOORS"


# ------------------------------------------------------------------------------------------------------ cause 2: dependency order
def _open_box():
    pts = [((0, 0), (5, 0)), ((5, 0), (5, 5)), ((0, 5), (0, 0))]          # the north wall is missing
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "rooms": [], "openings": [], "level_marks": [], "documents": [], "furniture": [],
            "walls": [{"id": f"w{k}", "level_id": "L0", "start": list(a), "end": list(b), "thickness": 0.2} for k, (a, b) in enumerate(pts)]}


def _cx_file(building):
    """A context over ``building`` with one drawn line (the north wall, on a wall layer) and two things the proposals point at."""
    import types

    from wenart.reading_agent import source as SR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    ent = types.SimpleNamespace(dxf=types.SimpleNamespace(layer="A-WALL", handle="A1"), segs=[((0.0, 5.0), (5.0, 5.0))])
    ent.dxftype = lambda: "LINE"
    src = Source("p", building, {})
    src.entities_in = lambda file, box: [ent]
    src.segments_of = lambda e, level: list(e.segs)
    cx = VF.Ctx(src, {}, [], VF.params())
    things = {"ib_L0_001": SR.Thing(id="ib_L0_001", kind="image_box", level="L0", file="f.dxf", mpu=1.0, box=(-1.0, 4.0, 6.0, 6.0),
                                    bpoints=[(-1.0, 4.0), (6.0, 4.0), (6.0, 6.0), (-1.0, 6.0)]),
              "MTEXT:AA": SR.Thing(id="MTEXT:AA", kind="text", level="L0", bpoints=[(2.5, 2.5)], text="SALON", data={"layer": "0"})}

    def thing(ref, *kinds):
        if ref not in things:
            raise VF.Reject(f"{ref} unknown")
        return things[ref]
    cx.thing = thing
    return cx


WALL = {"id": "pw", "kind": "line_role", "points_at": ["ib_L0_001"], "answer": {"role": "wall"}, "reason": "the north wall", "confidence": 0.8}
ROOM = {"id": "pr", "kind": "room_add", "points_at": ["MTEXT:AA"], "answer": {"area_range": "medium"}, "reason": "the salon", "confidence": 0.8}


def test_cause2_a_room_behind_a_wall_of_the_same_file_is_accepted_alone_it_is_rejected():
    from wenart.reading_agent import verify as VF

    alone = VF.verify_all(_cx_file(_open_box()), [ROOM])
    assert alone[0]["verdict"] == VF.REJECTED and "no closed face" in alone[0]["message"], alone[0]["message"]
    both = VF.verify_all(_cx_file(_open_box()), [ROOM, WALL])          # the room is listed BEFORE its wall: the order is the code's
    assert both[1]["verdict"] != VF.REJECTED, both[1]["message"]
    assert both[0]["verdict"] == VF.INFERRED and both[0]["effect"]["op"] == "room_add" and 20 < both[0]["effect"]["area_m2"] < 25, both[0]["message"]
    rest = both[0]["effect"]["rests_on"]
    assert [x["proposal"] for x in rest] == ["pw"] and rest[0]["wall"].startswith("w_L0_a") and "no closed face" in rest[0]["clean"]
    assert "rests on the accepted proposal(s) pw" in both[0]["message"]


def test_cause2_a_rejected_wall_is_no_ground_and_the_reading_is_left_as_it_was():
    from wenart.reading_agent import verify as VF

    bad = dict(WALL, answer={"role": "frame"})                            # a frame is no wall (and is refused on a picture box)
    cx = _cx_file(_open_box())
    done = VF.verify_all(cx, [ROOM, bad])
    assert done[1]["verdict"] == VF.REJECTED and done[0]["verdict"] == VF.REJECTED
    both = _cx_file(_open_box())
    VF.verify_all(both, [ROOM, WALL])
    assert [w["id"] for w in both.src.building["walls"]] == ["w0", "w1", "w2"] and not both.dry and set(both.src.walls) == {"w0", "w1", "w2"}, \
        "the dry walls are taken out when the file is measured"


def test_cause2_a_proposal_that_needs_no_earlier_one_says_so_and_the_order_is_kept_in_the_result():
    from wenart.reading_agent import verify as VF

    cx = _cx_file(_open_box())
    cx.src.building["walls"].append({"id": "wn", "level_id": "L0", "start": [0, 5], "end": [5, 5], "thickness": 0.2})
    done = VF.verify_all(cx, [ROOM, WALL])
    assert done[0]["verdict"] == VF.INFERRED and not done[0]["effect"].get("rests_on"), "the wall stands already: nothing to rest on"
    # (a hull_wall completion that names no drawn line is applied after the walls and after the rooms: tier 1.5, round S6; a second pass follows the rooms, review 3)
    assert [VF.tier_of(r) for r in (ROOM, WALL, dict(WALL, kind="completion", answer={"completion": "hull_wall"}))] == [2, 1, 1.5]  # round S6: a hull completion that names no drawn line comes after the walls and before the rooms (and once more after them)
    anchor = {"id": "a", "kind": "stacking_anchor", "points_at": ["x", "y"], "answer": {}}
    assert VF.tier_of(anchor) == 0


def test_cause2_apply_puts_the_walls_first_as_verify_did():
    from wenart.ingest import agent_reading as AR
    from wenart.reading_agent import verify as VF

    cx = _cx_file(_open_box())
    done = VF.verify_all(cx, [ROOM, WALL])
    decs = [{"id": v["id"], "kind": v["kind"], "label": v["label"], "reason": v["message"], "message": v["message"], "effect": v["effect"],
             "model": "m", "round": 1, "confidence": 0.8} for v in (done[0], done[1])]
    b = _open_box()
    outs = AR.apply_building(b, {"decisions": decs, "model": "m", "round": 1}, None, None, {"L0": []})
    by = {o["id"]: o for o in outs}
    assert by["pw"]["outcome"] == "applied" and by["pr"]["outcome"] == "applied", by
    assert [o["id"] for o in outs][:2] == ["pw", "pr"], "the wall is applied before the room that rests on it"


def test_cause2_the_accepted_file_carries_what_a_decision_rested_on():
    from wenart.reading_agent import apply as AP
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    done = VF.verify_all(_cx_file(_open_box()), [ROOM, WALL])
    rows = [dict(v, reason_given="r") for v in done.values()]
    doc = AP.accepted_doc({"project": "p", "round": 1, "model": "m", "verdicts": rows})
    assert C.check_accepted(doc) == [], C.check_accepted(doc)
    room = next(d for d in doc["decisions"] if d["id"] == "pr")
    assert room["effect"]["rests_on"][0]["proposal"] == "pw"


# ------------------------------------------------------------------------------------------------------ cause 3: room_face snaps like the builder
def _short_box(gap, thick=0.2):
    """A 5 x 5 box whose west wall stops ``gap`` m short of the north wall (real19 L0: w_L0_027 at y 12.86, w_L0_016 at y 12.96)."""
    pts = [((0, 0), (5, 0)), ((5, 0), (5, 5)), ((5, 5), (0, 5)), ((0, 0), (0, 5 - gap))]
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "rooms": [], "openings": [], "level_marks": [], "documents": [], "furniture": [],
            "walls": [{"id": f"w{k}", "level_id": "L0", "start": list(a), "end": list(b), "thickness": thick} for k, (a, b) in enumerate(pts)]}


def test_cause3_a_label_inside_walls_that_stop_a_few_cm_short_is_held_by_a_closed_face():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import verify as VF

    p = VF.params()
    ring, area, why = AB.room_face(_short_box(0.1), "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert ring is not None and 20.0 < area < 25.0, why
    # the wrong case: the old code polygonised the raw centre lines
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union

    raw = list(polygonize(unary_union([LineString([tuple(w["start"]), tuple(w["end"])]) for w in _short_box(0.1)["walls"]])))
    assert not [f for f in raw if f.contains(__import__("shapely.geometry", fromlist=["Point"]).Point(2.5, 2.5))], "raw lines close nothing"
    # a gap wider than the builder's join tolerance is a door or an opening, not a crack
    far, _, why = AB.room_face(_short_box(0.9), "L0", (2.5, 2.5), 6.0, 35.0, p)
    assert far is None and "no closed face" in why


def test_cause3_the_reach_is_the_builders_join_tolerance_plus_half_a_wall():
    from wenart.ingest import agent_build as AB

    lines = [((0.0, 0.0), (0.0, 4.0)), ((-1.0, 4.3), (1.0, 4.3))]           # the first stops 0.3 m short of the second
    assert len(AB.snap_gaps(lines, AB.wall_join_m())) == 1
    assert AB.snap_gaps([((0.0, 0.0), (0.0, 4.0)), ((-1.0, 4.6), (1.0, 4.6))], AB.wall_join_m()) == [], "0.6 m is more than the join tolerance"
    # a line that touches another is not free; a line that runs away from the other is not carried backwards
    assert AB.snap_gaps([((0.0, 0.0), (0.0, 4.0)), ((-1.0, 4.0), (1.0, 4.0))], AB.wall_join_m()) == []
    assert AB.snap_gaps([((0.0, 0.0), (0.0, 4.0)), ((-1.0, -0.3), (1.0, -0.3))], AB.wall_join_m()) != [], "the foot end meets the line behind it"
    assert AB.snap_gaps([((0.0, 1.0), (0.0, 4.0)), ((-1.0, 4.3), (1.0, 4.3))], AB.wall_join_m(), touch=1e-3)[0][1][1] == pytest.approx(4.3)


def test_cause3_the_text_variant_counts_the_drawn_wall_lines_like_the_box_variant():
    from wenart.reading_agent import verify as VF

    drawn = [{"kind": "wall_or_notation", "id": "LINE:1", "layer": "A-WALL", "line": [[0, 5], [5, 5]]}]
    open_side = _open_box()
    cx = _cx_file(open_side)
    cx.src._decisions["L0"] = []
    assert VF.v_room_add(cx, ROOM)[0] == VF.REJECTED, "three built walls and no drawn line close nothing"
    cx = _cx_file(_open_box())
    cx.src._decisions["L0"] = drawn
    verdict, msg, checks, effect, changes = VF.v_room_add(cx, ROOM)
    assert verdict == VF.INFERRED and changes and 20 < effect["area_m2"] < 25, msg
    assert any("1 drawn wall lines" in (c.get("note") or "") for c in checks)


# ------------------------------------------------------------------------------------------------------ cause 4: glazed wall, shop
def _glazed_cx(tags, building=None, role="notation"):
    """A context whose level has a line set on a window layer (the drawn line (0, 5)-(5, 5)) and the size tags ``tags``: ``(text, (x, y))``."""
    from wenart.reading_agent import source as SR
    from wenart.reading_agent import verify as VF

    cx = _cx_file(building or _open_box())
    rows = [{"id": f"TEXT:{i}", "text": txt, "at": list(at), "layer": "TAGS", "height": 0.15} for i, (txt, at) in enumerate(tags)]
    cx.src.texts_in = lambda file, box, limit=200: rows
    cx.src.to_building = lambda lvl, pt: tuple(pt)
    cx.src._decisions["L0"] = [{"id": "LINE:1", "kind": "wall_or_notation", "layer": "WINDOW", "line": [[0.0, 5.0], [5.0, 5.0]], "features": {"width": 0.1}}]
    t = SR.Thing(id="ls_L0_001", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(0.0, 5.0, 5.0, 5.0), points=[(0.0, 5.0), (5.0, 5.0)],
                 bpoints=[(0.0, 5.0), (5.0, 5.0)], data={"id": "ls_L0_001", "entity": "LINE:1", "layer": "WINDOW", "role": role, "level": "L0"})
    inner = cx.thing
    cx.thing = lambda ref, *kinds: t if ref == "ls_L0_001" else inner(ref, *kinds)
    return cx


GLAZED = {"id": "pg", "kind": "line_role", "points_at": ["ls_L0_001"], "answer": {"role": "glazed_wall"}, "reason": "the shop front", "confidence": 0.8}


def test_cause4_a_line_set_with_a_window_tag_becomes_a_wall_with_a_window_of_the_tags_width():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import schemas as SC
    from wenart.reading_agent import verify as VF

    assert "glazed_wall" in SC.LINE_ROLES
    cx = _glazed_cx([("P6 100/150", (1.5, 5.4)), ("K1 100/220", (3.8, 4.7))])
    done = VF.verify_all(cx, [GLAZED])[0]
    assert done["verdict"] != VF.REJECTED, done["message"]
    ops = done["effect"]["openings"]
    assert [(o["type"], o["width"], o["height"]) for o in ops] == [("window", 1.0, 1.5), ("door", 1.0, 2.2)], ops
    assert ops[0]["sill"] == 0.9 and ops[1]["sill"] == 0.0 and ops[0]["assumed"] == ["sill_height"]
    assert done["effect"]["role"] == "wall" and done["effect"]["glazed_wall"]
    b = _open_box()
    dec = {"id": "pg", "kind": "line_role", "label": done["label"], "reason": "the shop front", "effect": done["effect"], "model": "m", "round": 3, "confidence": 0.8}
    out = AB.set_line_role(b, dec, {}, {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and len(out["changed"]["openings"]) == 2, out
    wall = [w for w in b["walls"] if w["id"].startswith("w_L0_a")][0]
    win, door = [o for o in b["openings"] if o["id"].startswith("o_L0_a")]
    assert win["type"] == "window" and win["width"] == 1.0 and win["height"] == 1.5 and win["sill_height"] == 0.9 and win["wall_id"] == wall["id"]
    assert door["type"] == "door" and door["width"] == 1.0 and door["sill_height"] == 0.0
    assert abs(win["center"][0] - 1.5) < 1e-6 and abs(win["center"][1] - 5.0) < 1e-6, "the tag's place projected on the wall"
    assert win["evidence"][0]["entity"] == "TEXT:0" and "P6 100/150" in win["evidence"][0]["note"] and win["size_tag"]["w"] == 1.0
    assert AB.set_line_role(b, dec, {}, {"L0": cx.src.decisions("L0")})["outcome"] == "confirmed", "the wall and its openings stand now"
    assert len([o for o in b["openings"] if o["id"].startswith("o_L0_a")]) == 2


def test_cause4_a_glazed_wall_without_a_tag_beside_it_is_refused_a_far_tag_is_no_evidence():
    from wenart.reading_agent import verify as VF

    none = VF.verify_all(_glazed_cx([]), [GLAZED])[0]
    assert none["verdict"] == VF.REJECTED and "no drawn size tag" in none["message"], none["message"]
    far = VF.verify_all(_glazed_cx([("P6 100/150", (1.5, 8.0))]), [GLAZED])[0]
    assert far["verdict"] == VF.REJECTED, "a tag 3 m from the wall is another opening's"
    not_a_tag = VF.verify_all(_glazed_cx([("OFIS 2", (1.5, 5.3))]), [GLAZED])[0]
    assert not_a_tag["verdict"] == VF.REJECTED
    plain = VF.verify_all(_glazed_cx([("P6 100/150", (1.5, 5.3))]), [dict(GLAZED, answer={"role": "wall"})])[0]
    assert plain["verdict"] != VF.REJECTED and plain["effect"].get("auto_glazed") and plain["effect"].get("openings"), "round S6: a wall answered on a tagged frame line is glazed"
    bare = VF.verify_all(_glazed_cx([]), [dict(GLAZED, answer={"role": "wall"})])[0]
    assert bare["verdict"] != VF.REJECTED and not bare["effect"].get("openings"), "a plain wall with no tag cuts no opening"


def test_cause4_tags_that_overlap_or_do_not_fit_are_left_out_and_said():
    from wenart.reading_agent import verify as VF

    done = VF.verify_all(_glazed_cx([("P6 100/150", (1.5, 5.3)), ("P7 100/150", (1.9, 5.3)), ("P8 800/150", (5.3, 5.3))]), [GLAZED])[0]       # round S6: a wider tag that covers the line is its whole opening, one that does not stays out
    assert [o["tag"] for o in done["effect"]["openings"]] == ["P6 100/150"], done["effect"]["openings"]
    assert "overlap" in done["message"] and "does not fit" in done["message"]
    # the same text twice at one place (drawn on two layers) is one tag
    dup = VF.verify_all(_glazed_cx([("P6 100/150", (1.5, 5.3)), ("P6 100/150", (1.5, 5.31))]), [GLAZED])[0]
    assert len(dup["effect"]["openings"]) == 1


def test_cause4_a_tag_as_high_as_a_french_window_has_no_sill_and_the_head_stays_under_the_wall():
    from wenart.reading_agent import verify as VF

    done = VF.verify_all(_glazed_cx([("P6 120/230", (1.5, 5.3))]), [GLAZED])[0]
    o = done["effect"]["openings"][0]
    assert o["type"] == "door" and o["sill"] == 0.0, "a tag as high as a door is a door's"
    win = VF.verify_all(_glazed_cx([("CP1 100/270", (1.5, 5.3))]), [GLAZED])[0]["effect"]["openings"][0]
    assert win["type"] == "door" and win["sill"] + win["height"] <= 2.8 + 1e-9


def test_cause4_a_shop_is_a_room_type_the_reader_may_name_and_the_schema_type_is_other():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import schemas as SC
    from wenart.reading_agent import verify as VF

    assert "shop" in SC.ROOM_ADD_TYPES and SC.COMMERCIAL_ROOM_TYPES == ("shop",)
    from wenart.reading_agent import source as SR
    box = SR.Thing(id="image:plan:1,1,2,2", kind="image_box", level="L0", file="f.dxf", mpu=1.0, box=(2.0, 2.0, 3.0, 3.0), bpoints=[(2.0, 2.0), (3.0, 3.0)])
    cx = _cx_file(_open_box())
    cx.src._decisions["L0"] = [{"kind": "wall_or_notation", "id": "LINE:1", "layer": "A-WALL", "line": [[0, 5], [5, 5]]}]
    cx.src.texts_in = lambda file, box, limit=200: []
    verdict, msg, checks, effect, changes = VF.v_room_add_box(cx, {"id": "r", "kind": "room_add", "points_at": [box.id], "answer": {"type": "shop"}}, box)
    assert verdict == VF.INFERRED, msg
    assert effect["label"] in ("Dükkan", "Shop"), effect
    b = _open_box()
    dec = {"id": "p1", "model": "m", "round": 3, "label": "inferred", "reason": "a shop", "effect": dict(effect, evidence_texts=[])}
    out = AB.add_room(b, dec, {}, {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied", out
    room = b["rooms"][-1]
    assert room["room_type"] == "other" and room["room_use"] == "shop" and room["label"] in ("Dükkan", "Shop")
    other = VF.v_room_add_box(cx, {"id": "r", "kind": "room_add", "points_at": [box.id], "answer": {"type": "wc"}}, box)
    assert other[0] == VF.REJECTED, "23 m2 is no wc: the shop's own range does not leak to the other types"


# ------------------------------------------------------------------------------------------------------ cause 5: off-plan loop points
def _c5(place, hulls_walls=12):
    """The R3 fixture with the loop's lift_missing finding at ``place`` (building metres); every level's hull is the box 0..26 x 0..6; the asked level
    L1 has ``hulls_walls`` walls (under ``loop_place_walls_min``: a barely read level, the place check said "unknown" before round R4), L0 has a plan."""
    from shapely.geometry import box as sbox

    from tests import test_roundR3_reading_agent_20261209 as T3

    cx = T3._cx3(loop=[{"kind": "lift_missing", "level": "L1", "place": list(place), "element_ids": []}])
    cx.src.plan_footprint = lambda lid: (sbox(0, 0, 26, 6), 40 if lid == "L0" and hulls_walls < 20 else hulls_walls)   # L0 has a plan, the asked level L1 has not
    return cx, T3


def test_cause5_a_point_far_off_every_levels_hull_is_off_plan_even_on_a_barely_read_level():
    from wenart.reading_agent import questions as Q
    from wenart.reading_agent import verify as VF

    cx, T3 = _c5((37.0, 3.0))                                     # 11 m off the hull
    chk = Q.place_check(cx.src, cx.draft["loop_findings"]["rows"][0], cx.p)
    assert chk["state"] == "off_plan" and chk["basis"] == "every level's hull" and 10.9 < chk["distance_m"] < 11.1, chk
    v, msg, checks, effect, ch = T3._v3(cx, "lf_001", ["r_L1_lift"])
    assert v != "rejected" and v == VF.INFERRED, msg
    assert effect["place_check"]["state"] == "off_plan" and any(c["name"] == "place_off_plan" and "every level's hull" in c["note"] for c in checks)
    assert "the reach test is waived" in msg and "every level's hull" in msg, "the waiver is logged in the verdict"


def test_cause5_a_point_one_metre_off_the_hull_is_no_waiver_and_the_evidence_must_still_fit():
    from wenart.reading_agent import questions as Q

    cx, T3 = _c5((27.0, 3.0))                                     # 1 m off
    chk = Q.place_check(cx.src, cx.draft["loop_findings"]["rows"][0], cx.p)
    assert chk["state"] == "unknown", chk
    v, msg, checks, effect, ch = T3._v3(cx, "lf_001", ["r_L1_lift"])
    assert v == "rejected" and "place_check" not in effect, msg
    # beyond the evidence reach (3 m) but under it is the generic 3 m test: a point 2.5 m off with the lift far away is no waiver either
    cx2, _ = _c5((28.5, 3.0))
    assert Q.place_check(cx2.src, cx2.draft["loop_findings"]["rows"][0], cx2.p)["state"] == "unknown"


def test_cause5_the_waiver_still_asks_for_the_thing_and_a_level_with_a_plan_keeps_its_own_test():
    from wenart.reading_agent import questions as Q

    cx, T3 = _c5((37.0, 3.0))
    assert T3._v3(cx, "lf_001", ["r_L1_bed"])[0] == "rejected", "a bedroom is no lift, off the plan or on it"
    full, _ = _c5((10.0, 12.0), hulls_walls=40)                   # a level with a plan: 6 m off its hull, its own test, no basis
    chk = Q.place_check(full.src, full.draft["loop_findings"]["rows"][0], full.p)
    assert chk["state"] == "off_plan" and "basis" not in chk
    nohull = _c5((37.0, 3.0))[0]
    nohull.src.plan_footprint = lambda lid: (None, 0)
    assert Q.place_check(nohull.src, nohull.draft["loop_findings"]["rows"][0], nohull.p)["state"] == "unknown", "no level has a hull: nothing to measure"


def test_cause5_a_point_on_the_asked_levels_own_fragment_is_no_waiver():
    # review S4 (a level registered off the others must not get the waiver on everything it holds): the point lies on the asked level's own
    # fragment, 11 m from the one level that has a plan
    from shapely.geometry import box as sbox

    from wenart.reading_agent import questions as Q

    cx, _ = _c5((37.0, 3.0))
    cx.src.plan_footprint = lambda lid: (sbox(0, 0, 26, 6), 40) if lid == "L0" else (sbox(30, 0, 38, 6), 12)
    assert Q.place_check(cx.src, cx.draft["loop_findings"]["rows"][0], cx.p)["state"] == "unknown"
    far, _ = _c5((60.0, 3.0))                                     # off its own fragment too: the waiver stands
    far.src.plan_footprint = cx.src.plan_footprint
    assert Q.place_check(far.src, far.draft["loop_findings"]["rows"][0], far.p)["state"] == "off_plan"


def test_cause5_a_barely_read_level_is_no_plan_to_be_off():
    from shapely.geometry import box as sbox

    from wenart.reading_agent import questions as Q

    cx, _ = _c5((37.0, 3.0))
    cx.src.plan_footprint = lambda lid: (sbox(0, 0, 26, 6), 12)          # no level has a plan: nothing says where the building is
    assert Q.place_check(cx.src, cx.draft["loop_findings"]["rows"][0], cx.p)["state"] == "unknown"


# ------------------------------------------------------------------------------------------------------ cause 6: kinds with no fit rule
def _c6(sc=(), loop=(), ring=False):
    from tests import test_roundR3_reading_agent_20261209 as T3

    cx = T3._cx3(sc=sc, loop=loop)
    if ring:
        # review pass 2 (smaller 5): a door counts as a way in only where the reading holds its wall: the storey's outer wall, the door on it
        for i, s, e in (("w_w", (0, 0), (0, 6)), ("w_n", (0, 6), (8, 6)), ("w_e", (8, 6), (8, 0)), ("w_s", (8, 0), (0, 0))):
            cx.src.walls[i] = {"id": i, "level_id": "L0", "start": list(s), "end": list(e), "thickness": 0.2}
        cx.src.building["walls"] = list(cx.src.walls.values())
        cx.src.openings["d_a"]["wall_id"] = "w_w"
    return cx, T3


def test_cause6_rc9_has_one_rule_per_claim_measured_on_the_marks_z_in_the_model_frame():
    # review B2: a mark that equals the model's elevation must not refute every RC9 finding of the level
    from tests import test_roundR2_findings_20261209 as T2
    from wenart.reading_agent import verify as VF
    from wenart.reading_check import crossdoc as CD

    # the reviewer's case: a storey of 7 m (to the level above): one mark of one floor says nothing of the storey's height
    msg = "L0: a storey of 7.00 m (to L1) is outside 2.2-6.0 m: no storey has it"
    cx = T2._finding_cx(check="RC9", source="self_check", kind=None, level="L0", place=None, message=msg, description=msg,
                        claim="storey_height", to_level="L1")
    v, m, _, e, _ = T2._fv(cx, ["lm_1"])
    assert v == VF.REJECTED and e["fit_rule"] == "RC9:storey_height" and "only one floor" in m, m
    # with an agreeing floor mark on the other floor too, the two floors are the drawing's: refuted
    cx.src.marks["lm_0"] = {"id": "lm_0", "level_id": "L0", "value": 0.0, "z": 0.0, "kind": "floor", "point": [5.0, 5.0], "raw": "+0.00"}
    v, m, _, e, ch = T2._fv(cx, ["lm_1"])
    assert v != VF.REJECTED and ch is True, m
    # the finding with no claim (the last storey, a mark inside the rooms, a conflict) has no rule: recorded only
    bare = T2._finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg, description=msg)
    v, m, _, e, ch = T2._fv(bare, ["lm_1"])
    assert v == VF.INFERRED and ch is False and e["fit_rule"] is None and "no fit rule" in m, m
    # the heights not used: a floor mark that agrees fixes the floor, one that does not, does not
    un = T2._finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg, description=msg, claim="section_unused")
    assert T2._fv(un, ["lm_1"])[0] != VF.REJECTED and T2._fv(un, ["lm_2"])[0] == VF.REJECTED
    # the printed value is not the model frame: a ground datum of +2.5 puts the printed value 2.5 m off, the z agrees
    msg2 = "L1: section A puts the floor at 4.50 m, the model at 3.00 m (level_mark)"
    c2 = T2._finding_cx(check="RC9", source="self_check", kind=None, level="L1", place=None, message=msg2, description=msg2, section_floor_m=4.5)
    c2.src.marks["lm_1"].update(value=5.52, z=3.02)
    assert T2._fv(c2, ["lm_1"])[0] != VF.REJECTED, "the mark's z agrees with the model; its printed value is the datum's"
    c2.src.marks["lm_1"].update(value=3.02, z=5.52)
    assert T2._fv(c2, ["lm_1"])[0] == VF.REJECTED, "a printed value that happens to agree is not the model frame"
    c2.src.marks["lm_1"].update(value=3.02, z=3.02, kind="unknown")
    assert T2._fv(c2, ["lm_1"])[0] == VF.REJECTED, "a mark that is no floor mark measures no floor"
    # the self-check writes the claim and the level above, and the datum finding's value in the model frame
    lv = lambda i, z: {"id": i, "elevation": z, "order": int(i[1:]), "elevation_source": "level_mark"}      # noqa: E731
    bld = {"levels": [lv("L1", 3.0), lv("L2", 12.0)], "level_marks": [], "rooms": [], "conflicts": []}
    out = CD.rc9(bld, {"heights": {"levels": []}}, {}, {1: 5.5, 2: 12.0})
    assert [f for f in out if f.get("claim") == "storey_height" and f["level_id"] == "L1" and f.get("to_level") == "L2"]
    assert all(f.get("section_floor_m") is not None for f in out if "marks its storey" in f["message"])


def test_cause6_a_low_confidence_level_is_not_refuted_by_the_room_of_one_label_it_lists():
    # review B4: the finding says the level's outer walls do not close; one room of one listed label measures none of that, and a finding with
    # no claim has no rule (recorded only), as in round R3
    msg = "L0: built with low reading confidence (failed_levels build_marked): outer walls do not close: room label(s) 'HOL', 'Gym' lie outside the walls"
    cx, T3 = _c6(sc=[{"check": "RC7", "level": "L0", "message": msg, "element_ids": [], "place": None}])
    v, m, checks, effect, changes = T3._v3(cx, "sc001", ["r_L0_hall"])
    assert effect["fit_rule"] is None and changes is False and "recorded only" in m, m


def test_cause6_a_core_label_in_no_room_is_refuted_by_a_core_room_next_to_it_and_not_by_any_room():
    msg = "level L0: the label 'Lift' names a lift, stair or shaft but stands in no room of the reading: that space was not built"
    row = {"check": "RC17", "rule": "core_space_unbuilt", "level": "L0", "message": msg, "element_ids": [], "place": [8.6, 1.0]}
    cx, T3 = _c6(sc=[row])
    v, m, checks, effect, changes = T3._v3(cx, "sc001", ["r_L0_lift"])
    assert v != "rejected" and effect["fit_rule"] == "RC17:core_space_unbuilt" and changes is True, m
    far = dict(row, place=[5.9, 5.0])                       # the hall holds this point, it is no lift, stair or shaft room and has another label
    cx2, _ = _c6(sc=[far])
    v, m, *_ = T3._v3(cx2, "sc001", ["r_L0_hall"])
    assert v == "rejected" and "is no lift room" in m, m
    cx3, _ = _c6(sc=[dict(row, place=[20.0, 1.0])])
    v, m, *_ = T3._v3(cx3, "sc001", ["r_L0_lift"])
    assert v == "rejected", "a lift room 12 m from the label is another space: " + m
    # review S5: the room must be of the kind the label names: a stair room beside a lift label is no lift's space, and the other way round
    cx4, _ = _c6(sc=[row])
    cx4.src.rooms["r_L0_stair"] = {"id": "r_L0_stair", "level_id": "L0", "room_type": "stair", "label": "Merdiven",
                                   "polygon": [[8.2, 0.0], [10.0, 0.0], [10.0, 2.0], [8.2, 2.0]]}
    v, m, *_ = T3._v3(cx4, "sc001", ["r_L0_stair"])
    assert v == "rejected" and "is no lift room" in m, m
    stair = dict(row, message=row["message"].replace("'Lift'", "'Merdiven'"))
    cx5, _ = _c6(sc=[stair])
    cx5.src.rooms["r_L0_stair"] = dict(cx4.src.rooms["r_L0_stair"], label="Alan")
    assert T3._v3(cx5, "sc001", ["r_L0_stair"])[0] != "rejected", "a stair room beside a stair label is its space"
    v, m, *_ = T3._v3(cx5, "sc001", ["r_L0_lift"])
    assert v == "rejected" and "is no stair room" in m, m


def test_cause6_an_entrance_missing_finding_needs_a_door_of_the_outer_wall_near_the_drawn_entrance():
    loop = {"kind": "entrance_missing", "level": "L0", "place": [-2.0, 3.0], "element_ids": [], "description": "the drawing's entrance door"}
    cx, T3 = _c6(loop=[loop], ring=True)
    v, m, checks, effect, changes = T3._v3(cx, "lf_001", ["d_a"])
    assert v != "rejected" and effect["fit_rule"] == "entrance_missing" and changes is True, m
    # review pass 2 (smaller 5): the same door with its wall not in the reading cannot be shown to be a way in from outside: it does not count
    nowall, _ = _c6(loop=[loop])
    v, m, *_ = T3._v3(nowall, "lf_001", ["d_a"])
    assert v == "rejected" and "its wall is not in the reading" in m, m
    # review B3: the reach is the loop's own (critic_checks.ENTRANCE_REACH_M, 2.5 m): a door 3 m from the drawn entrance is one the finding's
    # own measurement had refused
    from wenart.reading_check import critic_checks as CK

    assert FT_reach() == CK.ENTRANCE_REACH_M == 2.5
    far3, _ = _c6(loop=[dict(loop, place=[-3.0, 3.0])], ring=True)
    v, m, *_ = T3._v3(far3, "lf_001", ["d_a"])
    assert v == "rejected" and "the loop's own reach" in m, m
    assert T3._v3(cx, "lf_001", ["d_b"])[0] == "rejected", "a door inside the plan, 9 m away, is no entrance"
    assert T3._v3(cx, "lf_001", ["r_L0_hall"])[0] == "rejected", "a room is no door"
    from wenart.reading_agent import fit as FT

    row = dict(cx.draft["loop_findings"]["rows"][0], place=[-6.5, 3.0])   # a door on the outline, 6.5 m from the drawn entrance: farther than the rule's reach
    why = FT.fit_entrance_door(cx, row, cx.thing("d_a"))
    assert why and "from the drawn entrance" in why, why
    assert "entrance_missing" in FT.PLACE_WAIVER, "an entrance on the street lies off the plan"


def test_cause6_a_label_off_the_plan_that_stands_at_a_door_of_the_outer_wall_is_by_design():
    row = {"check": "RC6", "claim": "label_outside", "level": "L0", "message": "x.dwg: room label 'Giriş' at (539.2, -222.2) m lies outside the building",
           "element_ids": [], "place": None, "at": [-1.0, 3.0], "text": "Giriş"}
    cx, T3 = _c6(sc=[row], ring=True)
    v, m, checks, effect, changes = T3._v3(cx, "sc001", ["d_a"], verdict="by_design")
    assert v != "rejected" and effect["fit_rule"] == "RC6:label_outside" and changes is True, m
    assert T3._v3(cx, "sc001", ["d_b"], verdict="by_design")[0] == "rejected", "a door inside the plan is no entrance"
    far = dict(row, at=[-12.0, 3.0])
    cx2, _ = _c6(sc=[far], ring=True)
    assert T3._v3(cx2, "sc001", ["d_a"], verdict="by_design")[0] == "rejected", "a label 12 m from the door does not mark it"
    # review B3 (case_g): the label must name an entrance; a living room's label with a door 1 m away is no entrance
    salon, _ = _c6(sc=[dict(row, text="SALON", message=row["message"].replace("Giriş", "SALON"))], ring=True)
    v, m, *_ = T3._v3(salon, "sc001", ["d_a"], verdict="by_design")
    assert v == "rejected" and "names no entrance" in m, m
    from wenart.ingest import room_names as RN

    assert RN.names_role("Ana GİRİŞ", "porch") and RN.names_role("Porch", "porch") and not RN.names_role("Oturma Odası", "porch")


def _finish_texts(title_h=2.0, rows=("Hall", "Kitchen", "Bath", "Store")):
    out = [{"id": f"TEXT:{k}", "text": n, "at": [100.0, 50.0 - 2.0 * k], "layer": "t", "height": 1.0} for k, n in enumerate(rows)]
    if title_h:
        out.append({"id": "TEXT:T", "text": "Room finishes", "at": [100.0, 53.0], "layer": "t", "height": title_h})
    return out


def _finish_cx(texts):
    from tests import test_roundR3_review_20261210 as R3R
    from tests import test_roundR3_reading_agent_20261209 as R3

    cx = R3R._rc7_cx(R3R._kitchen(level="L0", bpoints=[(40.0, 40.0)]), at=(40.0, 40.0))
    cx.src.texts_in = lambda f, b, limit=0: texts
    return cx, R3


def test_cause6_a_finish_list_with_no_numbers_is_a_table_when_a_title_stands_above_it():
    cx, R3 = _finish_cx(_finish_texts())
    v, m, checks, effect, changes = R3._v3(cx, "sc001", ["TEXT:1"])
    assert v != "rejected" and effect["fit_rule"] == "RC7:label_in_no_face", m
    # the wrong cases: no title, a title no taller than the rows, one row only
    only = [x for x in _finish_texts(rows=("Hall", "Kitchen")) if x["id"] != "TEXT:0"]       # the label and its title, no other row
    for texts, why in ((_finish_texts(title_h=0), "no title"), (_finish_texts(title_h=1.0), "no title"),
                       (only, "0 other row(s) of letters")):
        cx2, R3 = _finish_cx(texts)
        v, m, *_ = R3._v3(cx2, "sc001", ["TEXT:1"])
        assert v == "rejected" and why in m, (why, m)
    # review B5 (case_h): the label itself is no row, a text with a number is no row, a taller text near a room's label is no title of a list
    texts = [{"id": "TEXT:1", "text": "Kitchen", "at": [100.0, 50.0], "layer": "t", "height": 1.0},
             {"id": "TEXT:2", "text": "12.50 m2", "at": [100.0, 48.0], "layer": "t", "height": 1.0},
             {"id": "TEXT:T", "text": "FLAT 3", "at": [100.0, 52.0], "layer": "t", "height": 2.0}]
    cx3, R3 = _finish_cx(texts)
    v, m, *_ = R3._v3(cx3, "sc001", ["TEXT:1"])
    assert v == "rejected" and "0 other row(s)" in m, m
    # round R5 (cause 4e): a table of two rows (the label and one other) under a title is a list (three other rows was too many: real13's
    # finish list of a two-row table); with numbers in the rows they are no rows at all
    cx4, R3 = _finish_cx(_finish_texts(rows=("Hall", "Kitchen")))
    assert R3._v3(cx4, "sc001", ["TEXT:1"])[0] != "rejected"
    cx5, R3 = _finish_cx(_finish_texts(rows=("Plan 1", "Kitchen", "Bath 2", "Store 12.5 m2")))
    assert R3._v3(cx5, "sc001", ["TEXT:1"])[0] == "rejected"


def test_cause6_the_new_thresholds_are_named_in_the_defaults_and_in_the_builtin_set():
    from wenart import reading_agent as RA

    for k in ("finding_finish_rows_min", "finding_table_title_ratio", "finding_table_title_reach_m"):
        assert k in RA.BUILTIN


# ------------------------------------------------------------------------------------------------------ cause 7: packet completeness
def test_cause7_a_level_the_findings_point_at_lists_every_line_set_in_pages_and_the_others_count_only():
    from wenart.reading_agent import draft as DR

    rows = [{"id": f"ls_L0_{k:03d}", "layer": "A", "role": "wall", "rule": "r", "decided_by": "rule", "margin": k / 100.0, "rule_confidence": 0.9,
             "length": 1.0, "place": [k, 0.0], "entity": f"E{k}"} for k in range(10)]
    src = SimpleNamespace(line_sets=lambda lid: list(rows))
    paged = DR.line_set_rows(src, "L0", 3, page_rows=4)
    assert len(paged["line_sets"]) == 3 and "not_listed" not in paged, "round R3: seven line sets were only counted"
    assert [pg["rows"] for pg in paged["pages"]] == [4, 3] and set(paged["_pages"]) == {pg["file"] for pg in paged["pages"]}
    listed = [r["id"] for r in paged["line_sets"]] + [r["id"] for body in paged["_pages"].values() for r in body["line_sets"]]
    assert sorted(listed) == sorted(r["id"] for r in rows), "every line set is in the draft or in a page, once"
    plain = DR.line_set_rows(src, "L0", 3)
    assert plain["not_listed"] == 7 and "pages" not in plain, "a level nobody asks about stays counted"


def test_cause7_the_levels_asked_about_are_those_of_the_findings_and_of_a_low_confidence_level():
    from wenart.reading_agent import draft as DR

    got = DR.asked_levels([{"level": "L0"}, {"level": None}], [{"level": "L2"}], [{"id": "L1", "reading_confidence": "low"}, {"id": "L3"}])
    assert got == {"L0", "L2", "L1"}


def test_cause7_the_packet_pages_are_written_next_to_the_draft_and_named_by_it(tmp_path):
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source
    from tests import test_roundR3_reading_agent_20261209 as T3

    src = Source("p", T3._b3(), {})
    n = 30
    src.line_sets = lambda lid: [{"id": f"ls_{lid}_{k:03d}", "layer": "A", "role": "wall", "margin": 0.5, "length": 1.0, "place": [0, 0]} for k in range(n)]
    p = dict(VF.params(), draft_lines_max=10, draft_page_rows=8)
    check = {"verdict": "x", "counts": {}, "findings": [{"id": "sc001", "check": "RC4", "severity": "major", "level_id": "L0", "message": "m", "element_ids": []}]}
    draft = DR.build(src, check, [], [], p)
    pages = draft.pop("_pages")
    assert set(pages) == {f"draft_pages/L0_line_sets_{k}.json" for k in (1, 2, 3)}, "L1 has no finding: its line sets stay counted"
    assert draft["per_level"]["L0"]["line_sets"]["pages"][0]["file"] == "draft_pages/L0_line_sets_1.json"
    assert draft["per_level"]["L1"]["line_sets"]["not_listed"] == 20 and "pages" not in draft["per_level"]["L1"]["line_sets"]


def test_s9_the_packet_text_and_manifest_name_the_paged_line_sets(tmp_path):
    # review S9: a reader told nothing of draft_pages/ never opens them: packet.md and tools.md name the folder, the manifest counts it
    from wenart.reading_agent import packet as PK

    per = {"L0": {"walls": {"count": 3}, "line_sets": {"pages": [{"file": "draft_pages/L0_line_sets_1.json", "rows": 8},
                                                                  {"file": "draft_pages/L0_line_sets_2.json", "rows": 5}]}},
           "L1": {"walls": {"count": 2}, "line_sets": {"not_listed": 4}}}
    assert PK.paged_line_sets({"per_level": per}) == (2, 13)
    assert PK.paged_line_sets({"per_level": {"L1": per["L1"]}}) == (0, 0)
    draft = {"source": "fresh", "reading_commit": "c", "status": "ok", "regions": [], "levels": [], "stairs": [], "per_level": per,
             "self_check": {"findings": []}, "loop_findings": {"open": 0}, "completions": []}
    md = PK.packet_md("p", draft, [], {}, 1, {})
    assert "`draft_pages/`" in md and "13 more line sets in 2 file(s)" in md
    assert "draft_pages/" in PK.tools_md("p", tmp_path)
    plain = PK.packet_md("p", dict(draft, per_level={"L1": per["L1"]}), [], {}, 1, {})
    assert "13 more line sets" not in plain, "no pages: the line is not there"


def _regions(**kw):
    base = {"id": "r1", "class": "section", "level": None, "file": "f.dxf", "box": [0, 0, 100, 100], "use": None}
    return dict(base, **kw)


def _plan_cx(texts):
    from wenart.reading_agent import verify as VF

    src = SimpleNamespace(texts_in=lambda f, box, limit=0: texts)
    return src, VF.params()


def test_cause7_a_titled_plan_in_a_region_that_is_no_levels_plan_raises_a_question():
    from wenart.reading_agent import questions as Q

    src, p = _plan_cx([{"id": "TEXT:1", "text": "TERAS.(+13.30 KOTU) KAT PLANI 1/50", "at": [10.0, 90.0], "height": 3.0},
                       {"id": "TEXT:2", "text": "A-A SECTION", "at": [10.0, 5.0], "height": 3.0}])
    got = Q.unassigned_plans(src, {"regions": [_regions()]}, p)
    assert len(got) == 1 and got[0]["region"] == "r1" and got[0]["titles"][0]["id"] == "TEXT:1", got
    # a floor plan that is a level's plan, a detail and a site plan are not this: wrong cases of the rule
    assert Q.unassigned_plans(src, {"regions": [_regions(**{"class": "floor_plan", "level": "L0"})]}, p) == []
    assert Q.unassigned_plans(src, {"regions": [_regions(**{"class": "detail"})]}, p) == []
    assert Q.unassigned_plans(src, {"regions": [_regions(box=None)]}, p) == []
    # a plan region the reading gave no level is the plan of no level: its own title counts
    assert len(Q.unassigned_plans(src, {"regions": [_regions(**{"class": "floor_plan", "level": None})]}, p)) == 1


def test_cause7_a_title_with_a_name_and_a_level_mark_but_no_sheet_word_counts_only_when_it_is_a_title_in_size():
    from wenart.reading_agent import questions as Q

    small = [{"id": f"TEXT:{k}", "text": "note text here", "at": [1.0, 2.0 + k], "height": 1.0} for k in range(6)]
    tall = {"id": "TEXT:9", "text": "TERAS (+13.30 KOTU) PLANI", "at": [10.0, 90.0], "height": 3.0}
    src, p = _plan_cx(small + [tall])
    assert [t["id"] for t in Q.unassigned_plans(src, {"regions": [_regions(**{"class": None})]}, p)[0]["titles"]] == ["TEXT:9"]
    # review S10: the same text in a section or an elevation is a storey label of that drawing, not a plan's title
    for cls in ("section", "elevation"):
        assert Q.unassigned_plans(src, {"regions": [_regions(**{"class": cls})]}, p) == [], cls
    src2, _ = _plan_cx(small + [dict(tall, height=1.2)])
    assert Q.unassigned_plans(src2, {"regions": [_regions(**{"class": None})]}, p) == [], "a note the size of the others is no title"
    src3, _ = _plan_cx(small + [dict(tall, text="+13.30")])
    assert Q.unassigned_plans(src3, {"regions": [_regions(**{"class": None})]}, p) == [], "a bare mark is no plan title"


def test_cause7_the_question_is_in_the_packets_questions_and_names_the_region():
    from wenart.reading_agent import questions as Q
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source
    from tests import test_roundR3_reading_agent_20261209 as T3

    src = Source("p", T3._b3(), {})
    src.texts_in = lambda f, box, limit=0: [{"id": "TEXT:1", "text": "TERAS.(+13.30 KOTU) KAT PLANI", "at": [1.0, 1.0], "height": 2.0}]
    draft = {"self_check": {"findings": []}, "loop_findings": {"rows": []}, "per_level": {}, "levels": [], "stairs": [], "completions": [],
             "regions": [_regions()]}
    qs = Q.build(src, draft, VF.params())
    got = [q for q in qs if q["kind"] == "region_split"]
    assert len(got) == 1 and got[0]["points_at"] == ["r1"] and got[0]["draft_answer"].get("unassigned") and "made no level of" in got[0]["why"], qs


# ------------------------------------------------------------------------------------------------------ cause 1b: RC5 on the reader's walls
def test_cause1_rc5_measures_a_reader_wall_against_the_lines_it_cites_and_no_other_wall_gets_them():
    """Round R4 (cause 1, found at the real13 re-run): taking the reader's walls out of the layer votes left them on 'no drawn wall line'
    (19 new minor RC5 findings); the lines a reader wall cites are its drawn lines."""
    from wenart import reading_check as RC

    tf = (1, 0, 0, 0, 1, 0)
    strokes = [_stroke("LINE:A", "DOORS", (0, 2.96), (5, 2.96)), _stroke("LINE:B", "DOORS", (0, 3.04), (5, 3.04))]
    page = _page(strokes)
    base = [_wall("w1", (0, 0), (5, 0), layer="WALL")]
    segs = [((0, -0.1), (5, -0.1)), ((0, 0.1), (5, 0.1))]       # the wall layer's own faces: the level has drawn wall lines
    agent = _wall("w2", (0, 3), (5, 3), t=0.08, layer="DOORS", rule="reading_agent_line_role")
    agent["evidence"][0]["entity"] = "LINE:A+LINE:B"
    cited = RC.cited_segments(page, tf, base + [agent])
    assert set(cited) == {"w2"} and len(cited["w2"]) == 2
    assert not [f for f in RC.wall_findings(segs, base + [agent], "L0", cited=cited) if f["check"] == "RC5" and f.get("wall_id") == "w2"]
    # the wrong cases: without the citation the wall lies on no drawn wall line; a cited id the page lacks cites nothing; a wall the reader did
    # not build gets no such lines even when its evidence names an entity
    assert [f for f in RC.wall_findings(segs, base + [agent], "L0") if f.get("wall_id") == "w2"]
    agent2 = dict(agent, evidence=[dict(agent["evidence"][0], entity="LINE:X")])
    assert RC.cited_segments(page, tf, [agent2]) == {}
    drawn = _wall("w3", (0, 3), (5, 3), t=0.08, layer="DOORS")
    drawn["evidence"][0]["entity"] = "LINE:A+LINE:B"
    assert RC.cited_segments(page, tf, [drawn]) == {}


# ------------------------------------------------------------------------------------------------------ review fix B1/S1/S3: one order, the removals dry-applied
def _two_rooms():
    segs = [((0, 0), (10, 0)), ((10, 0), (10, 5)), ((10, 5), (0, 5)), ((0, 5), (0, 0)), ((5, 0), (5, 5))]       # two 5 x 5 rooms split by w4
    return {"levels": [{"id": "L0", "order": 0, "elevation": 0.0}], "rooms": [], "openings": [], "level_marks": [], "documents": [], "furniture": [],
            "walls": [{"id": f"w{k}", "level_id": "L0", "start": list(a), "end": list(b), "thickness": 0.2} for k, (a, b) in enumerate(segs)]}


NOTATION = {"id": "pn", "kind": "line_role", "verdict": "inferred", "changes_draft": True, "label": "inferred", "message": "m", "confidence": 0.8,
            "effect": {"op": "line_role", "level": "L0", "target": "w4", "role": "notation", "was": "wall", "entities": "E4"}}


def test_b1_a_removal_the_file_makes_is_seen_by_the_proposals_after_it_and_undone_after_the_file():
    from wenart.reading_agent import verify as VF

    cx = _cx_file(_two_rooms())
    cx.src.decisions = lambda lid: [{"id": "E4", "kind": "wall_or_notation", "layer": "X", "line": [[5, 0], [5, 5]], "features": {"width": 0.2}}]
    alone = VF.verdict_of(cx, ROOM)
    assert alone["verdict"] != VF.REJECTED and 20 < alone["effect"]["area_m2"] < 25, alone["message"]
    added = VF.dry_apply(cx, NOTATION)
    assert [(x["op"], x["wall"]) for x in added] == [("removed", "w4")] and "w4" not in cx.src.walls, added
    after = VF.verdict_of(cx, ROOM)
    assert after["verdict"] == VF.REJECTED, "apply removes w4 first: the room it builds is the 47 m2 one, outside 6-35 m2: " + after["message"]
    VF.undry(cx)
    assert "w4" in cx.src.walls and any(w["id"] == "w4" for w in cx.src.building["walls"]) and not cx.dry and not cx.src.building.get("agent_removed_walls")
    assert VF.verdict_of(cx, ROOM)["verdict"] != VF.REJECTED


def test_b1_verify_and_apply_use_one_order_function_and_agree_on_every_kind_of_record():
    from wenart.reading_agent import order as OD
    from wenart.reading_agent import verify as VF

    cx = _cx_file(_open_box())
    walls = VF.verdict_of(cx, WALL)
    room = VF.verdict_of(cx, ROOM)
    cases = [(WALL, walls), (ROOM, room),
             ({"id": "q", "kind": "question_answer", "points_at": ["ib_L0_001"], "answer": {"question": "q1", "as": "line_role", "answer": {"role": "wall"}}}, walls),
             ({"id": "n", "kind": "line_role", "points_at": ["x"], "answer": {"role": "notation"}}, NOTATION),
             ({"id": "g", "kind": "line_role", "points_at": ["x"], "answer": {"role": "glazed_wall"}}, {"effect": {"op": "line_role", "role": "glazed_wall"}}),
             ({"id": "a", "kind": "stacking_anchor", "points_at": ["x", "y"], "answer": {}}, {"effect": {"op": "stacking_anchor"}})]
    for rec, v in cases:
        assert OD.tier_of_rec(rec) == OD.tier_of_effect(v["effect"]), (rec["id"], OD.tier_of_rec(rec), OD.tier_of_effect(v["effect"]))
    order_v = sorted(range(len(cases)), key=lambda i: OD.tier_of_rec(cases[i][0]))
    order_a = sorted(range(len(cases)), key=lambda i: OD.tier_of_effect(cases[i][1]["effect"]))
    assert order_v == order_a
    # a removal is NOT first: it stays where the file puts it, on both sides
    assert OD.tier_of_effect(NOTATION["effect"]) == 2


def test_s1_a_glazed_wall_dry_run_leaves_no_openings_or_walls_behind():
    from wenart.reading_agent import verify as VF

    cx = _glazed_cx([("P6 100/150", (1.5, 5.4)), ("K1 100/220", (3.8, 4.7))])
    n0 = len(cx.src.building.get("openings") or [])
    done = VF.verify_all(cx, [GLAZED])
    assert done[0]["verdict"] != VF.REJECTED and done[0]["effect"]["openings"], done[0]["message"]
    assert len(cx.src.building.get("openings") or []) == n0 and not cx.src.openings, "the openings the dry run cut are taken out again"
    assert [w["id"] for w in cx.src.building["walls"]] == ["w0", "w1", "w2"] and set(cx.src.walls) == {"w0", "w1", "w2"} and not cx.dry
    assert "_footprints" not in cx.src.__dict__, "the plan-footprint cache was filled while dry walls stood: dropped with them"


def test_s2_apply_md_says_what_a_decision_rested_on():
    from wenart.reading_agent import apply as AP

    res = {"project": "p", "round": 1, "model": "m", "counts": {"accepted": 2, "from_documents": 0, "inferred": 2, "changes_draft": 2, "rejected": 0},
           "rerun": {"counts": {"applied": 2}, "building_status": "ok", "summary": "| s |\n", "self_check_after": {}}, "self_check_before": {}}
    doc = {"decisions": [{"id": "pr", "effect": {"op": "room_add", "rests_on": [{"proposal": "pw", "wall": "w_L0_a1", "clean": "no closed face"}]}},
                         {"id": "pw", "effect": {"op": "line_role"}}]}
    md = AP.apply_md(res, doc)
    assert "rest on an earlier accepted one" in md and "| pr | room_add | pw: w_L0_a1 | no closed face |" in md
    assert "rest on an earlier" not in AP.apply_md(res, {"decisions": [doc["decisions"][1]]})


# ------------------------------------------------------------------------------------------------------ review fixes B7 / S6: the builder's join rules
def test_b7_a_join_never_runs_through_or_beside_a_drawn_door():
    from wenart.ingest import agent_build as AB

    b = {"walls": [_wall("wa", (0, 0), (6, 0), 0.2)], "openings": [{"id": "d1", "level_id": "L0", "wall_id": "wa", "type": "door", "center": [3.0, 0.0], "width": 0.9}]}
    w = _wall("n", (3.2, 4.0), (3.2, 0.3), 0.1)           # a partition drawn towards the door jamb, 0.3 m short of wa: its end would stand in the door leaf
    assert AB.join_wall(b, w) == [] and w["end"] == [3.2, 0.3], "the builder's _join_clear refuses a join beside a drawn door"
    away = _wall("n2", (1.0, 4.0), (1.0, 0.3), 0.1)       # the same partition 2 m from the door joins
    assert [j["to"] for j in AB.join_wall(b, away)] == ["wa"] and away["end"] == [1.0, 0.0]


def test_b7_a_join_only_lengthens_and_never_trims_a_stub_past_a_wall():
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import core

    b = {"walls": [_wall("wa", (0, 0), (0, 5), 0.2)]}
    w = _wall("n", (-0.35, 2.0), (4.0, 2.0), 0.1)         # a reader wall that runs 0.35 m past the crossing wall
    assert AB.join_wall(b, w) == [] and w["start"] == [-0.35, 2.0], "the stub is kept: trimming it opens the face the wall had"
    tiny = _wall("t", (0.01, 2.0), (4.0, 2.0), 0.1)       # closer than the builder's JOIN_MIN_M: a slit the wall union closes anyway
    assert 0.01 < core.JOIN_MIN_M and AB.join_wall(b, tiny) == [] and tiny["start"] == [0.01, 2.0]


def test_s6_a_single_line_is_a_partition_whatever_wall_it_meets():
    from wenart.ingest import agent_build as AB

    b = {"levels": [{"id": "L0"}], "walls": [_wall("wa", (0, 0), (0, 5), 0.5), _wall("wb", (5, 0), (5, 5), 0.5), _wall("wp", (2, 0), (2, 1), 0.12)]}
    out = AB.set_line_role(b, _dec(), {}, None)
    new = [w for w in b["walls"] if w["id"].startswith("w_L0_a")][0]
    assert out["outcome"] == "applied" and new["thickness"] == 0.12, "the median of the level's thin walls, not the 0.5 m of the walls it joins"
    pair = AB.set_line_role(b, _dec(pair=True, width=0.2, line=[[0.1, 3.0], [4.8, 3.0]]), {}, None)
    assert [w for w in b["walls"] if w["id"].startswith("w_L0_a")][-1]["thickness"] == 0.2, "a measured pair keeps its measured width"


def test_b6_the_cited_lines_of_a_picture_box_wall_are_found_whichever_way_the_ids_are_joined():
    """Review fix B6: a wall built on a picture box joins its entity ids with ',' (verify.v_line_role_box); a range and the /F6 shortcut are the evidence
    string's other forms (``read_bakeoff.render.parse_handles``): one reader of them."""
    from wenart import reading_check as RC
    from wenart.ingest import agent_build as AB
    from wenart.read_bakeoff import render as RR

    tf = (1, 0, 0, 0, 1, 0)
    page = _page([_stroke("LINE:A", "DOORS", (0, 2.96), (5, 2.96)), _stroke("LINE:B", "DOORS", (0, 3.04), (5, 3.04))])
    b = {"walls": [_wall("w1", (0, 0), (5, 0), layer="WALL")]}
    AB.set_line_role(b, _dec(line=[[0, 3.0], [5, 3.0]], entities="LINE:A,LINE:B", pair=True, width=0.08), {}, None)
    new = b["walls"][-1]
    assert new["evidence"][0]["entity"] == "LINE:A,LINE:B"
    cited = RC.cited_segments(page, tf, b["walls"])
    assert set(cited) == {new["id"]} and len(cited[new["id"]]) == 2, cited
    segs = [((0, -0.1), (5, -0.1)), ((0, 0.1), (5, 0.1))]
    assert not [f for f in RC.wall_findings(segs, b["walls"], "L0", cited=cited) if f["check"] == "RC5" and f.get("wall_id") == new["id"]]
    assert RR.entity_ids("LINE:A+LINE:B") == RR.entity_ids("LINE:A,LINE:B") == ["LINE:A", "LINE:B"]
    assert RR.entity_ids("LINE:2574F5/F6") == ["LINE:2574F5", "LINE:2574F6"] and RR.entity_ids("LINE:A-C") == ["LINE:A", "LINE:B", "LINE:C"]
    assert RR.entity_ids("INSERT:7C9C9/10/147") == [] and RR.entity_ids("") == []


# ------------------------------------------------------------------------------------------------------ review fixes B8 / S7
def test_b8_a_tag_past_the_walls_end_belongs_to_the_wall_that_continues_there():
    from wenart.reading_agent import verify as VF

    b = _open_box()
    b["walls"].append({"id": "wE", "level_id": "L0", "start": [5.0, 5.0], "end": [8.0, 5.0], "thickness": 0.2})
    b["openings"].append({"id": "o_east", "level_id": "L0", "wall_id": "wE", "type": "window", "center": [5.9, 5.0], "width": 1.0})
    only_east = _glazed_cx([("P6 100/150", (5.9, 5.3))], building=b)
    d = VF.verify_all(only_east, [GLAZED])[0]
    assert d["verdict"] == VF.REJECTED and "no drawn size tag" in d["message"], d["message"]
    both = _glazed_cx([("P6 100/150", (2.5, 5.3)), ("K1 100/220", (5.9, 5.3))], building=_open_box())
    d = VF.verify_all(both, [GLAZED])[0]
    assert d["verdict"] != VF.REJECTED and [o["tag"] for o in d["effect"]["openings"]] == ["P6 100/150"], d["message"]
    near_end = _glazed_cx([("P6 100/150", (5.2, 5.3))], building=_open_box())       # 0.2 m past the end: within the named slack, the opening is kept inside the wall
    d = VF.verify_all(near_end, [GLAZED])[0]
    assert d["verdict"] != VF.REJECTED and d["effect"]["openings"][0]["place"][0] <= 5.0, d["message"]


def test_b8_the_role_needs_a_window_or_door_layer_or_a_tag_on_the_line():
    from wenart.reading_agent import verify as VF

    wall_layer = _glazed_cx([("P6 100/150", (1.5, 5.6))])
    t = wall_layer.thing("ls_L0_001")
    t.data["layer"] = "A-WALL"
    wall_layer.src._decisions["L0"][0]["layer"] = "A-WALL"
    d = VF.verify_all(wall_layer, [GLAZED])[0]
    assert d["verdict"] == VF.REJECTED and "not on a window or door layer" in d["message"], d["message"]
    assert not next(c for c in d["checks"] if c["name"] == "on_a_window_or_door_layer_or_tag_on_the_line")["ok"]
    on_line = _glazed_cx([("P6 100/150", (1.5, 5.1))])                                 # the tag stands on the line (0.1 m): the second condition
    on_line.thing("ls_L0_001").data["layer"] = "A-WALL"
    on_line.src._decisions["L0"][0]["layer"] = "A-WALL"
    assert VF.verify_all(on_line, [GLAZED])[0]["verdict"] != VF.REJECTED


def test_s7_a_malformed_glazed_effect_is_refused_by_the_contract_not_failed_in_the_build():
    from wenart.reading_agent import verify as VF
    from wenart.schema import contracts as C

    cx = _glazed_cx([("P6 100/150", (1.5, 5.4))])
    v = VF.verify_all(cx, [GLAZED])[0]
    doc = {"project": "p", "round": 1, "model": "m", "decisions": [dict(id="pg", decided_by="agent", label=v["label"], model="m", reason="r", message="m", round=1, effect=v["effect"])]}
    assert C.check_accepted(doc) == []
    bad = {"project": "p", "round": 1, "model": "m", "decisions": [dict(doc["decisions"][0], effect=dict(v["effect"], openings=[{"type": "wall", "width": -1, "place": [1]}]))]}
    msgs = C.check_accepted(bad)
    assert any("type is 'wall'" in m for m in msgs) and any("width" in m for m in msgs) and any("place" in m for m in msgs) and any("names no tag" in m for m in msgs), msgs
    assert C.check_accepted({"project": "p", "round": 1, "model": "m", "decisions": [dict(doc["decisions"][0], effect=dict(v["effect"], openings=[]))]})


def FT_reach():
    from wenart.reading_agent import fit as FT

    return FT.entrance_reach_m()
