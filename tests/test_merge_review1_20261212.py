"""Merge review pass 1 (12 Dec 2026): a decision's own work is not the draft.

The next round re-verifies a published decision on a packet reading that already holds that decision's own work (its openings, its extension, its
wall). Verify measures a decision against the draft: what no decision made. Each round trip below is verify -> apply -> the next packet reading
(holding the work) -> verify, and the second verdict must be the first. The plans are generated here (a box of wall centre lines), not read from
a project. No pod, no model, no network.
"""
from __future__ import annotations

import copy

import test_roundR4_reading_agent_20261210 as R4
import test_roundR7_reader_causes_20261212 as R7
from wenart.ingest import agent_build as AB
from wenart.reading_agent import params
from wenart.reading_agent import verify as VF


def _dec(did, v, rnd):
    return {"id": did, "kind": "line_role", "label": v["label"], "reason": "r", "message": v["message"], "effect": v["effect"], "model": "m",
            "round": rnd, "confidence": 0.8, "decided_by": "agent"}


def _next_reading(cx, b):
    """The packet reading of the next round: the published work is in it."""
    cx.src.reading = type(cx.src.reading)("p", b, {})
    cx.src.openings = {o["id"]: o for o in b["openings"]}
    cx.src.rooms = {r["id"]: r for r in b.get("rooms") or []}


ADD = {"id": "po", "kind": "opening_add", "points_at": ["ls_L0_001"], "answer": {"type": "window"}, "reason": "r", "confidence": 0.8}


def test_glazed_wall_round_trip_keeps_its_openings_and_its_verdict():
    tags = [("P6 100/150", (1.5, 5.4)), ("K1 100/220", (3.8, 4.7))]
    cx = R4._glazed_cx(tags)
    v = VF.verify_all(cx, [R4.GLAZED])[0]
    b = R4._open_box()
    out = AB.set_line_role(b, _dec("pg", v, 3), {}, {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied" and len(out["changed"]["openings"]) == 2
    assert len([o for o in b["openings"] if o.get("made_by") == "i3_pg"]) == 2
    cx2 = R4._glazed_cx(tags, building=copy.deepcopy(b))
    v2 = VF.verify_all(cx2, [dict(R4.GLAZED, id="i3_pg")])[0]
    assert v2["verdict"] == v["verdict"] and v2["changes_draft"] is True, (v2["verdict"], v2["message"])
    assert [o["tag"] for o in v2["effect"]["openings"]] == [o["tag"] for o in v["effect"]["openings"]]
    # applied on the draft again: the same openings are cut
    draft = R4._open_box()
    out2 = AB.set_line_role(draft, _dec("i3_pg", v2, 3), {}, {"L0": cx.src.decisions("L0")})
    assert out2["outcome"] == "applied" and len(out2["changed"]["openings"]) == 2


def test_frame_tag_opening_round_trip_keeps_its_openings_and_its_verdict():
    cx, b = R7._tag_cx(3.2, with_door=False)
    v = VF.verify_all(cx, [ADD])[0]
    assert v["verdict"] == VF.INFERRED and v["effect"]["openings"]
    dec = {"id": "po", "kind": "opening_add", "label": v["label"], "reason": "r", "message": "m", "effect": v["effect"], "model": "m", "round": 4,
           "confidence": 0.8, "decided_by": "agent"}
    assert AB.add_opening(b, dec, params())["outcome"] == "applied"
    assert [o for o in b["openings"] if o.get("made_by") == "i4_po"]
    cx2, b2 = R7._tag_cx(3.2, with_door=False)
    b2["openings"] = copy.deepcopy(b["openings"])
    _next_reading(cx2, b2)
    v2 = VF.verify_all(cx2, [dict(ADD, id="i4_po")])[0]
    assert v2["verdict"] == v["verdict"] and v2["changes_draft"] is True, (v2["verdict"], v2["message"])
    assert v2["effect"].get("openings") == v["effect"]["openings"]
    draft = R7._tag_cx(3.2, with_door=False)[1]
    out2 = AB.add_opening(draft, dict(dec, id="i4_po", effect=v2["effect"]), params())
    assert out2["outcome"] == "applied" and [o for o in draft["openings"] if str(o["id"]).startswith("o_L0_a")]


def test_wall_extension_round_trip_is_the_same_verdict_not_rejected():
    cx = R7._ext_cx(R7._short_north())
    v = VF.verify_all(cx, [R7.EXT])[0]
    assert v["effect"].get("extend")
    b = R7._short_north()
    out = AB.set_line_role(b, _dec("pe", v, 4), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied"
    cx2 = R7._ext_cx(copy.deepcopy(b))
    v2 = VF.verify_all(cx2, [dict(R7.EXT, id="i4_pe")])[0]
    assert v2["verdict"] == v["verdict"] and v2["changes_draft"] is True, (v2["verdict"], v2["message"])
    assert v2["effect"]["extend"] == v["effect"]["extend"] and v2["effect"]["wall"] == v["effect"]["wall"]
    draft = R7._short_north()
    out2 = AB.set_line_role(draft, _dec("i4_pe", v2, 4), params(), {"L0": cx.src.decisions("L0")})
    assert out2["outcome"] == "applied" and "extended" in out2["message"]


def test_a_plain_wall_answer_on_an_extended_wall_is_measured_as_the_same_extension():
    cx = R7._ext_cx(R7._short_north())
    v = VF.verify_all(cx, [R7.EXT])[0]
    b = R7._short_north()
    AB.set_line_role(b, _dec("pe", v, 4), params(), {"L0": cx.src.decisions("L0")})
    cx2 = R7._ext_cx(copy.deepcopy(b))
    pw = dict(R7.EXT, id="i4_pw", answer={"role": "wall"})
    v3 = VF.verify_all(cx2, [pw])[0]
    assert v3["changes_draft"] is True and v3["effect"].get("extend") == v["effect"]["extend"], (v3["verdict"], v3["message"])
    draft = R7._short_north()
    out3 = AB.set_line_role(draft, _dec("i4_pw", v3, 4), params(), {"L0": cx.src.decisions("L0")})
    assert out3["outcome"] == "applied" and "extended" in out3["message"]


def test_a_drawn_wall_that_was_extended_is_not_confirmed_by_its_own_extension_box_path():
    """C3: the box path says "stands there already" for a drawn wall that a decision extended. The draft does not hold the extension."""
    cx = R7._ext_cx(R7._short_north())
    v = VF.verify_all(cx, [R7.EXT])[0]
    b = R7._short_north()
    AB.set_line_role(b, _dec("pe", v, 4), params(), {"L0": cx.src.decisions("L0")})
    walls = AB.wall_before_extensions
    w = next(x for x in b["walls"] if x.get("adjusted_by_ai"))
    d = walls(w)
    assert d is not w and d["end"] != w["end"]
    assert d["end"] == [4.2, 5.0] and d["start"] == [0.0, 5.0]
    cx2 = R7._ext_cx(copy.deepcopy(b))
    drawn = VF.walls_of_the_draft(cx2, "L0")
    assert max(x["end"][0] for x in drawn if abs(x["start"][1] - 5.0) < 1e-6 and abs(x["end"][1] - 5.0) < 1e-6) == 4.2


# ---- the real rule stands: what the drawing holds counts as there already
def test_a_drawn_opening_still_counts_as_there_already():
    cx, b = R7._tag_cx(3.2, with_door=False)
    b["openings"].append({"id": "o_drawn", "type": "window", "level_id": "L0", "wall_id": "w2", "center": [3.2, 5.0], "width": 1.2, "height": 1.5})
    _next_reading(cx, b)
    v = VF.verify_all(cx, [ADD])[0]
    assert v["changes_draft"] is False and not v["effect"].get("openings"), (v["verdict"], v["message"])
    assert "stands" in v["message"]


def test_a_drawn_opening_with_a_glazed_tag_leaves_the_tag_out():
    tags = [("P6 100/150", (1.5, 5.4)), ("K1 100/220", (3.8, 4.7))]
    cx = R4._glazed_cx(tags)
    b = R4._open_box()
    b["openings"].append({"id": "o_drawn", "type": "window", "level_id": "L0", "wall_id": "w2", "center": [1.5, 5.0], "width": 1.0, "height": 1.5})
    cx2 = R4._glazed_cx(tags, building=b)
    v = VF.verify_all(cx2, [R4.GLAZED])[0]
    assert [o["tag"] for o in v["effect"]["openings"]] == ["K1 100/220"], v["message"]


def test_a_drawn_wall_still_counts_as_a_wall_that_stands_there_already():
    cx = R7._ext_cx(R7._short_north())
    assert any(w.get("end") == [4.2, 5.0] for w in VF.walls_of_the_draft(cx, "L0"))
    # an extension a decision made is undone for the draft; a wall that was never extended is the very same object
    w = cx.src.reading.of_level("walls", "L0")[0]
    assert AB.wall_before_extensions(w) is w


def test_a_room_a_decision_made_does_not_cover_that_decisions_own_point_a_drawn_room_does():
    from shapely.geometry import Point  # noqa: F401  (the cover test of verify)

    drawn = [{"kind": "wall_or_notation", "id": "LINE:1", "layer": "A-WALL", "line": [[0, 5], [5, 5]]}]
    cx = R4._cx_file(R4._open_box())
    cx.src._decisions["L0"] = drawn
    v = VF.v_room_add(cx, R4.ROOM)
    assert v[0] == VF.INFERRED and v[4] is True
    at = v[3]["at"]
    room = {"id": "r_made", "level_id": "L0", "label": "salon", "polygon": [[at[0] - 1, at[1] - 1], [at[0] + 1, at[1] - 1], [at[0] + 1, at[1] + 1], [at[0] - 1, at[1] + 1]]}
    cx.src.rooms = {"r_made": dict(room, made_by="i4_pr")}
    again = VF.v_room_add(cx, R4.ROOM)
    assert again[0] == v[0] and again[4] is True, again[1]
    cx.src.rooms = {"r_drawn": dict(room, id="r_drawn")}
    drawn_cover = VF.v_room_add(cx, R4.ROOM)
    assert drawn_cover[4] is False and "covers" in drawn_cover[1]


# ---- merge review pass 2 (12 Dec 2026): the same rule for the room overlap check and the openings that stop an extension -----------------------------------

def _room_add_face():
    drawn = [{"kind": "wall_or_notation", "id": "LINE:1", "layer": "A-WALL", "line": [[0, 5], [5, 5]]}]
    cx = R4._cx_file(R4._open_box())
    cx.src._decisions["L0"] = drawn
    v = VF.v_room_add(cx, R4.ROOM)
    assert v[0] == VF.INFERRED and v[4] is True and v[3].get("polygon"), v[1]
    return cx, v


def test_room_add_round_trip_the_room_it_made_is_the_face_and_does_not_refuse_it():
    cx, v = _room_add_face()
    cx.src.rooms = {"r_L0_a1": {"id": "r_L0_a1", "level_id": "L0", "label": "salon", "polygon": v[3]["polygon"], "made_by": "i4_pr"}}        # 100 % of the face
    again = VF.v_room_add(cx, R4.ROOM)
    assert again[0] == v[0] and again[4] is True and again[3].get("polygon") == v[3]["polygon"], again[1]
    cx.src.rooms["r_L0_a1"].pop("made_by")
    cx.src.rooms["r_L0_a1"]["made_by_alias"] = ["i4_pr"]
    assert VF.v_room_add(cx, R4.ROOM)[0] == v[0], "the maker may also be recorded as an alias"


def test_room_add_a_drawn_room_over_a_fifth_of_the_face_still_refuses_it():
    cx, v = _room_add_face()
    xs = [q[0] for q in v[3]["polygon"]]
    ys = [q[1] for q in v[3]["polygon"]]
    x1 = min(xs) + 0.4 * (max(xs) - min(xs))
    assert x1 < v[3]["at"][0], "the strip must not hold the point, or 'covers it already' answers first"
    strip = [[min(xs), min(ys)], [x1, min(ys)], [x1, max(ys)], [min(xs), max(ys)]]
    cx.src.rooms = {"r_drawn": {"id": "r_drawn", "level_id": "L0", "label": "kitchen", "polygon": strip}}
    again = VF.v_room_add(cx, R4.ROOM)
    assert again[0] == VF.REJECTED and "overlaps r_drawn" in again[1], again[1]
    cx.src.rooms["r_drawn"]["made_by"] = "i4_pr"
    assert VF.v_room_add(cx, R4.ROOM)[0] == v[0], "the same strip, made by a decision, is no overlap"


def _extension_with_opening_on_its_stretch(made):
    b = R7._short_north()
    cx = R7._ext_cx(copy.deepcopy(b))
    v = VF.verify_all(cx, [R7.EXT])[0]
    out = AB.set_line_role(b, _dec("pe", v, 4), params(), {"L0": cx.src.decisions("L0")})
    assert out["outcome"] == "applied"
    o = {"id": "o_L0_a1", "type": "window", "level_id": "L0", "wall_id": "w2", "center": [4.6, 5.0], "width": 0.4, "height": 1.2}
    b["openings"].append(dict(o, made_by="i5_pg") if made else o)
    v2 = VF.verify_all(R7._ext_cx(copy.deepcopy(b)), [dict(R7.EXT, id="i4_pe")])[0]
    return v, v2


def test_extension_re_verified_with_an_opening_a_decision_made_on_its_stretch_is_the_same_extension():
    v, v2 = _extension_with_opening_on_its_stretch(made=True)
    assert v2["verdict"] == v["verdict"] and v2["changes_draft"] is True, (v2["verdict"], v2["message"])
    assert v2["effect"]["extend"] == v["effect"]["extend"] and v2["message"] == v["message"], (v["effect"]["extend"], v2["effect"]["extend"])


def test_extension_still_stops_at_a_drawn_opening_on_its_stretch():
    v, v2 = _extension_with_opening_on_its_stretch(made=False)
    assert v2["effect"]["extend"] != v["effect"]["extend"] and v2["effect"]["extend"]["end_m"] < v["effect"]["extend"]["end_m"], v2["effect"]["extend"]


def test_room_add_box_round_trip_the_room_it_made_is_the_face_and_does_not_refuse_it():
    from wenart.reading_agent import source as SR

    box = SR.Thing(id="image:plan:1,1,2,2", kind="image_box", level="L0", file="f.dxf", mpu=1.0, box=(2.0, 2.0, 3.0, 3.0), bpoints=[(2.0, 2.0), (3.0, 3.0)])
    rec = {"id": "r", "kind": "room_add", "points_at": [box.id], "answer": {"type": "shop"}}
    cx = R4._cx_file(R4._open_box())
    cx.src._decisions["L0"] = [{"kind": "wall_or_notation", "id": "LINE:1", "layer": "A-WALL", "line": [[0, 5], [5, 5]]}]
    cx.src.texts_in = lambda file, box, limit=200: []
    v = VF.v_room_add_box(cx, rec, box)
    assert v[0] == VF.INFERRED and v[3].get("polygon"), v[1]
    cx.src.rooms = {"r_L0_a1": {"id": "r_L0_a1", "level_id": "L0", "label": "shop", "polygon": v[3]["polygon"], "made_by": "i4_r"}}
    again = VF.v_room_add_box(cx, rec, box)
    assert again[0] == v[0] and again[4] is True and again[3].get("polygon") == v[3]["polygon"], again[1]
    cx.src.rooms["r_L0_a1"].pop("made_by")
    drawn = VF.v_room_add_box(cx, rec, box)
    assert drawn[4] is False, "the same room, drawn, covers the box already: nothing to add"
