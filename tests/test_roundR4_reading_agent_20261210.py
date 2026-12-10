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
    joins = AB.join_wall(b, w, measured_width=False)
    assert w["start"] == [0.0, 2.0] and w["end"] == [5.0, 2.0], "both ends move along the axis onto the centre lines"
    assert {j["to"] for j in joins} == {"wa", "wb"} and all(j["how"] == "meets" for j in joins)
    assert w["thickness"] == 0.3, "a single line takes the thickness of the walls it joins"


def test_cause1_a_measured_pair_keeps_its_thickness_and_a_far_end_stays_free():
    from wenart.ingest import agent_build as AB

    b = _net()
    w = _wall("n", (0.1, 2.0), (3.0, 2.0), 0.08)           # the east end is 2 m from any wall: free
    joins = AB.join_wall(b, w, measured_width=True)
    assert [j["end"] for j in joins] == ["start"] and w["end"] == [3.0, 2.0] and w["thickness"] == 0.08
    far = _wall("f", (1.0, 2.0), (4.0, 2.0), 0.08)         # both ends 1.0 m from the walls: more than the builder's join tolerance
    assert AB.join_wall(b, far, measured_width=False) == [] and far["start"] == [1.0, 2.0] and far["thickness"] == 0.08


def test_cause1_the_join_tolerance_is_the_builders_and_a_wall_is_never_swallowed():
    from wenart.ingest import agent_build as AB
    from wenart.ingest.generic import core

    assert AB.wall_join_m() == core.JOIN_MAX_M
    b = {"walls": [_wall("wa", (0, 0), (0, 5), 0.2), _wall("wb", (0.3, 0), (0.3, 5), 0.2)]}
    short = _wall("s", (0.05, 2.0), (0.25, 2.0), 0.1)      # 0.2 m long between two walls: moving both ends would flip it
    AB.join_wall(b, short, measured_width=True)
    assert math.hypot(short["end"][0] - short["start"][0], short["end"][1] - short["start"][1]) >= 0.05
    parallel = _wall("p", (0.0, 1.0), (0.0, 4.0), 0.1)     # runs along wa: never "met" by it
    assert AB.join_wall({"walls": [_wall("wa", (0, 0), (0, 5), 0.2)]}, parallel, measured_width=True) == []


def test_cause1_the_collinear_run_snaps_onto_the_end_it_continues():
    from wenart.ingest import agent_build as AB

    b = {"walls": [_wall("wa", (0, 0), (4, 0), 0.2)]}
    w = _wall("n", (4.25, 0.02), (9.0, 0.02), 0.2)
    joins = AB.join_wall(b, w, measured_width=True)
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
    assert new["start"] == [0.0, 2.0] and new["end"] == [5.0, 2.0] and new["thickness"] == 0.3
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
    assert [VF.tier_of(r) for r in (ROOM, WALL, dict(WALL, kind="completion", answer={"completion": "hull_wall"}))] == [2, 1, 1]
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
    assert AR.WALLS_FIRST == ("line_role",)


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
    assert plain["verdict"] != VF.REJECTED and not plain["effect"].get("openings"), "a plain wall cuts no opening"


def test_cause4_tags_that_overlap_or_do_not_fit_are_left_out_and_said():
    from wenart.reading_agent import verify as VF

    done = VF.verify_all(_glazed_cx([("P6 100/150", (1.5, 5.3)), ("P7 100/150", (1.9, 5.3)), ("P8 800/150", (3.0, 5.3))]), [GLAZED])[0]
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


def test_cause5_a_barely_read_level_is_no_plan_to_be_off():
    from shapely.geometry import box as sbox

    from wenart.reading_agent import questions as Q

    cx, _ = _c5((37.0, 3.0))
    cx.src.plan_footprint = lambda lid: (sbox(0, 0, 26, 6), 12)          # no level has a plan: nothing says where the building is
    assert Q.place_check(cx.src, cx.draft["loop_findings"]["rows"][0], cx.p)["state"] == "unknown"
