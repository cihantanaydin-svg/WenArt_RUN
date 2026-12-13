"""Structure round S6 (reader round R11, 13 Dec 2026): hull completions apply, a gap is snapped, a tagged frame line is glazed.
Generated cases only (no project, layer, block or language word)."""
from __future__ import annotations


def _parts(*specs, layer="TAGS", h=0.15):
    return [{"id": f"TEXT:{t}", "text": t, "at": [x, y], "layer": layer, "height": h} for t, x, y in specs]


def _join(rows, **kw):
    from wenart.ingest import tag_grammar as TG

    return TG.join_split(rows, lambda r: r["text"], lambda r: r["at"], lambda r: r["height"], lambda r: r["layer"], **kw)


def test_s6_cause1_a_tag_whose_code_stands_under_its_numbers_is_one_tag():
    from wenart.ingest import tag_grammar as TG

    # the numbers side by side, the code under them: the same tag as the code over them
    under = _join(_parts(("470", 3.0, 0.9), ("205", 3.45, 0.9), ("P10", 3.2, 0.6), h=0.15))
    over = _join(_parts(("P10", 3.2, 0.9), ("470", 3.0, 0.6), ("205", 3.45, 0.6), h=0.15))
    assert [j["text"] for j in under] == ["P10 470/205"] == [j["text"] for j in over], (under, over)
    tag = TG.parse(under[0]["text"])
    assert (tag.w_cm, tag.h_cm) == (470, 205)
    # the old rules stay: two bare numbers are no tag, and a code with one number is no size
    assert _join(_parts(("470", 3.0, 0.9), ("205", 3.45, 0.9))) == []
    assert _join(_parts(("470", 3.0, 0.9), ("P10", 3.2, 0.6))) == []


# ------------------------------------------------------------------------------------------------------ cause 3: a tagged frame line is glazed
from types import SimpleNamespace


def _glaze_cx(rows, layer="TAGS", rooms=(), walls=()):
    from wenart.reading_agent import params as RAP

    src = SimpleNamespace(texts_in=lambda f, b, limit=0: [dict(r) for r in rows], to_building=lambda lid, at: tuple(at),
                        reading=SimpleNamespace(of_level=lambda kind, lid: [dict(r) for r in rooms] if kind == "rooms" else ([dict(w) for w in walls] if kind == "walls" else [])))
    return SimpleNamespace(p=RAP(), src=src)


def _line_thing(x1):
    from wenart.reading_agent import source as SRC

    return SRC.Thing(id="ls1", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(0.0, -0.1, x1, 0.1), data={})


def test_s6_review_s5_a_door_high_window_coded_tag_onto_a_balcony_stays_the_door_onto_it():
    from wenart.reading_agent import verify as VF

    win = _parts(("P6", 1.0, 0.25), ("205", 0.8, 0.3), ("240", 1.25, 0.3), h=0.15)
    balcony = {"id": "r1", "level_id": "L0", "label": "Balcony", "room_type": "balcony", "polygon": [[0, -0.1], [2.05, -0.1], [2.05, -1.5], [0, -1.5]]}
    cx, t = _glaze_cx(win, rooms=[balcony]), _line_thing(2.05)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (2.05, 0.0)), "L0")
    assert ops and ops[0]["type"] == "door", ops
    inside = dict(balcony, label="Salon", room_type="living", polygon=[[0, -0.1], [2.05, -0.1], [2.05, -3.5], [0, -3.5]])        # a room, not the open air
    cx, t = _glaze_cx(win, rooms=[inside]), _line_thing(2.05)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (2.05, 0.0)), "L0")
    assert ops and ops[0]["type"] == "window", ops


def test_s6_cause3_a_tag_wider_than_its_line_that_covers_it_makes_the_whole_line_glazed():
    from wenart.reading_agent import verify as VF

    # a 2.15 m line, the size of the run (4.70 m) written once, its place on the line: the line is one pane of the run
    rows = _parts(("P10", 1.0, 0.25), ("470", 0.8, 0.3), ("205", 1.25, 0.3), h=0.15)
    cx, t = _glaze_cx(rows), _line_thing(2.15)
    ops, notes = VF.glazed_openings(cx, t, ((0.0, 0.0), (2.15, 0.0)), "L0")
    assert len(ops) == 1, (ops, notes)
    o = ops[0]
    assert o["width"] == 2.15 and o["fills_line"] and o["tag_wider_than_line"] and o["type"] == "window", o
    assert o["place"] == [1.075, 0.0]


def test_s6_cause3_a_tag_whose_code_stands_under_its_numbers_is_measured_from_its_nearest_part():
    from wenart.reading_agent import verify as VF

    # a 3.35 m line, the tag 3.55 x 2.70 written as '355' '270' 0.27 m off the line and the code 0.5 m off: the mean of its parts stands 0.35 m
    # off (past the 0.3 m of a tag ON the line), its numbers stand 0.27 m off: it is the line's, 0.2 m wider than the line, covering it
    rows = _parts(("P4", 1.675, 0.5), ("355", 1.55, 0.27), ("270", 1.8, 0.27), h=0.15)
    cx, t = _glaze_cx(rows), _line_thing(3.35)
    ops, notes = VF.glazed_openings(cx, t, ((0.0, 0.0), (3.35, 0.0)), "L0")
    assert len(ops) == 1 and ops[0]["width"] == 3.35 and ops[0]["tag_wider_than_line"], (ops, notes)
    far = _parts(("P4", 1.675, 1.0), ("355", 1.55, 0.77), ("270", 1.8, 0.77), h=0.15)         # the nearest part 0.77 m off: not this line's
    cx, t = _glaze_cx(far), _line_thing(3.35)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (3.35, 0.0)), "L0")
    assert not any(o.get("tag_wider_than_line") for o in ops)


def test_s6_cause3_a_wider_tag_that_covers_nothing_of_the_line_stays_the_neighbours():
    from wenart.reading_agent import verify as VF

    # the same 4.70 m tag stands past the end of a 1.0 m line: its extent (3.15 to 7.85) covers none of it
    rows = _parts(("P10", 5.5, 0.25), ("470", 5.3, 0.3), ("205", 5.75, 0.3), h=0.15)
    cx, t = _glaze_cx(rows), _line_thing(1.0)
    tags, _ = VF.glazed_tags(cx, t, ((0.0, 0.0), (1.0, 0.0)))
    assert tags == []
    # a tag beside the line, more than the on-line distance away, never takes it by width
    rows = _parts(("P10", 1.0, 0.8), ("470", 0.8, 0.85), ("205", 1.25, 0.85), h=0.15)
    cx, t = _glaze_cx(rows), _line_thing(2.15)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (2.15, 0.0)), "L0")
    assert not any(o.get("tag_wider_than_line") for o in ops)


def test_s6_cause3_a_tag_whose_code_says_window_is_a_window_however_high():
    from wenart.reading_agent import verify as VF

    win = _parts(("P6", 1.0, 0.25), ("205", 0.8, 0.3), ("240", 1.25, 0.3), h=0.15)       # code and size, written as parts: window, 2.05 x 2.40
    cx, t = _glaze_cx(win), _line_thing(2.05)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (2.05, 0.0)), "L0")
    assert ops and ops[0]["type"] == "window", ops
    door = _parts(("K1 100/210", 0.5, 0.2), h=0.15)
    cx, t = _glaze_cx(door), _line_thing(2.0)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (2.0, 0.0)), "L0")
    assert ops and ops[0]["type"] == "door", ops
    narrow = _parts(("P6 120/230", 0.5, 0.2), h=0.15)         # a window code as high as a door but no wider than a door stays a door's (round R4)
    cx, t = _glaze_cx(narrow), _line_thing(1.2)
    ops, _ = VF.glazed_openings(cx, t, ((0.0, 0.0), (1.2, 0.0)), "L0")
    assert ops and ops[0]["type"] == "door", ops


def test_s6_cause3_a_wall_answered_on_a_tagged_frame_line_is_measured_as_glazed(monkeypatch):
    from wenart.reading_agent import verify as VF

    calls = []

    def fake_glazed(cx, rec):
        calls.append(rec["answer"]["role"])
        return VF.INFERRED, "msg", [], {"op": "line_role", "role": "wall", "glazed_wall": True, "openings": [{"tag": "P1"}]}, True

    rows = _parts(("P10", 1.0, 0.25), ("470", 0.8, 0.3), ("205", 1.25, 0.3), h=0.15)
    cx, t = _glaze_cx(rows), _line_thing(2.15)
    monkeypatch.setattr(VF, "v_glazed_wall", fake_glazed)
    rec = {"id": "p1", "kind": "line_role", "points_at": ["ls1"], "answer": {"role": "wall"}, "reason": "r", "confidence": 0.5}
    line = [[0.0, 0.0], [2.15, 0.0]]
    got = VF.frame_glazed(cx, rec, t, line, ["A-WINDOW"])
    assert got is not None and calls == ["glazed_wall"]
    assert got[3]["auto_glazed"]["answered"] == "wall" and got[3]["auto_glazed"]["tags"] == ["P10 470/205"]
    assert any(c["name"] == "frame_line_with_tags_is_glazed" for c in got[2]), got[2]
    # a line on a wall layer, a layer that says nothing, or no tag on the line: the answer wall stays a wall
    assert VF.frame_glazed(cx, rec, t, line, ["A-WALL"]) is None
    assert VF.frame_glazed(cx, rec, t, line, ["XYZ"]) is None
    assert VF.frame_glazed(_glaze_cx([]), rec, t, line, ["A-WINDOW"]) is None
    # a glazed measure that refuses the line leaves the plain wall measure to say why
    monkeypatch.setattr(VF, "v_glazed_wall", lambda cx, rec: (VF.REJECTED, "no", [], {}, True))
    assert VF.frame_glazed(cx, rec, t, line, ["A-WINDOW"]) is None


# ------------------------------------------------------------------------------------------------------ cause 2: a gap between two free wall ends is snapped
def _room(gap, arm=None, dy=0.12):
    """A 6 x 4 m room whose south wall is two pieces with ``gap`` m between their ends, the second ``dy`` m off the first's axis (so no axis ray and no
    nearest-line jog joins them: the gap rule alone does); ``arm`` is a drawn line that stops 5 cm short of the first piece's end (a symbol's arm: the end is joined to it by the jog rule, the arm leads nowhere)."""
    def w(i, a, b):
        return {"id": f"w{i}", "level_id": "L0", "start": list(a), "end": list(b), "thickness": 0.2}

    x = (6.0 - gap) / 2.0
    walls = [w(1, (0, 0), (x, 0)), w(2, (x + gap, dy if gap else 0), (6, dy if gap else 0)), w(3, (6, 0), (6, 4)), w(4, (6, 4), (0, 4)), w(5, (0, 4), (0, 0))]
    extra = [((x, -arm), (x, -0.05))] if arm else []
    return {"walls": walls}, extra


def test_s6_cause2_two_free_wall_ends_a_few_decimetres_apart_close_the_face_and_a_door_width_does_not():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    assert p["room_face_gap_m"] < 0.6, "below any door's width"
    b, _ = _room(0.30)
    info: dict = {}
    ring, area, why = AB.room_face(b, "L0", (3.0, 2.0), 6.0, 60.0, p, info=info)
    assert ring is not None and 20.0 < area < 24.0, why
    assert len(info["gap_bridges"]) == 1 and abs(info["gap_bridges"][0]["length_m"] - 0.3231) < 1e-3, info
    assert b["walls"][0]["end"] == [2.85, 0] and b["walls"][1]["start"] == [3.15, 0.12], "the drawn ends are kept"
    ring, area, why = AB.room_face(_room(0.9)[0], "L0", (3.0, 2.0), 6.0, 60.0, p)
    assert ring is None and "no closed face" in why, "a gap as wide as a door stays an opening"
    off = dict(p, room_face_gap_m=0.0)
    assert AB.room_face(_room(0.30)[0], "L0", (3.0, 2.0), 6.0, 60.0, off)[0] is None, "before the rule the 0.30 m gap left the face open"


def test_s6_cause2_a_drawn_symbol_that_cuts_the_network_does_not_keep_the_built_walls_apart():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    b, extra = _room(0.30, arm=0.5)               # a drawn arm hangs 5 cm off one wall end and leads nowhere: the walls' two free ends are no longer paired with each other
    info: dict = {}
    ring, area, why = AB.room_face(b, "L0", (3.0, 2.0), 6.0, 60.0, p, extra_lines=extra, info=info)
    assert ring is not None, why
    assert "bridged on the walls alone" in info["built_walls_only"] and len(info["gap_bridges"]) == 1
    from wenart.reading_agent import verify as VF

    assert "bridged in the face only" in VF.face_note(info) and "still cut the face" in VF.face_note(info)
    assert "bridged in the face only" in AB.face_evidence(info)
    # the same lines with a face that closes with them keep their drawn lines (no retry)
    b2, extra2 = _room(0.0)
    info2: dict = {}
    assert AB.room_face(b2, "L0", (3.0, 2.0), 6.0, 60.0, p, extra_lines=extra2, info=info2)[0] is not None and "built_walls_only" not in info2


def test_s6_review_s4_a_drawn_partition_still_cuts_the_face_the_walls_alone_close():
    from wenart.ingest import agent_build as AB
    from wenart.reading_agent import params

    p = params()
    b, extra = _room(0.30, arm=0.5)
    partition = ((4.5, 0.12), (4.5, 4.0))          # a drawn partition the reading did not build, wall to wall
    info: dict = {}
    ring, area, why = AB.room_face(b, "L0", (2.0, 2.0), 1.0, 60.0, p, extra_lines=extra + [partition], info=info)
    assert ring is not None and info.get("built_walls_only"), why
    whole, a_whole, _ = AB.room_face(b, "L0", (2.0, 2.0), 1.0, 60.0, p, extra_lines=extra, info={})
    assert a_whole is not None and area < a_whole - 3.0, (area, a_whole)
    assert all(x <= 4.5 + 1e-6 for x, _ in ring), "the face stops at the drawn partition"


# ------------------------------------------------------------------------------------------------------ cause 1: an accepted hull completion is applied
def _hull_building(pier=False, two_names=False):
    """An 8 x 5 m storey: three outer walls the build knows (exterior) and a west wall a decision made, which stops 0.6 m short of the south wall's
    end 1.0 m short of the corner: an open corner. The label of the room that lies in the corner room has no closed face."""
    def w(i, a, b, ext=True, made=None, t=0.2):
        d = {"id": i, "level_id": "L0", "start": list(a), "end": list(b), "thickness": t, "exterior": ext, "height": 2.7}
        if made:
            d["made_by"] = made
        return d

    walls = [w("n", (0, 5), (8, 5)), w("e", (8, 5), (8, 0)), w("s", (8, 0), (1.0, 0)),
             w("wmade", (0, 0.6), (0, 5), ext=False, made="i4_p9")]
    if pier:                                       # a 0.2 m pier a decision laid on the end of the west wall, along it
        walls.append(w("pier", (0, 0.6), (0, 0.8), ext=False, made="i4_p9", t=0.45))
    places = [{"kind": "unplaced_label", "text": "ALPHA", "at": [2.0, 2.0]}]
    if two_names:
        places.append({"kind": "unplaced_label", "text": "BRAVO", "at": [3.0, 2.5]})
    return {"levels": [{"id": "L0", "reading_places": places}], "walls": walls, "rooms": [], "openings": [], "symbols": [], "furniture": []}


def _hull_dec(i="i4_p41"):
    return {"id": i, "kind": "completion", "label": "inferred", "reason": "close the open corner", "model": "m", "round": 4, "confidence": 0.5,
            "effect": {"op": "completion", "target": "L0", "level": "L0", "completion": "hull_wall"}}


def test_s6_cause1_the_hull_a_decision_asks_to_close_is_closed_and_the_label_gets_its_room():
    import copy

    from wenart.blender.complete import hulls as HU
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH
    from wenart.ingest import agent_reading as AR

    b = _hull_building()
    p = AB._p()
    assert HU.gaps(b, None, None, ["L0"]) == [], "the build's own hull rule sees no outer wall in the west: it closed nothing before"
    assert AB.room_face(b, "L0", (2.0, 2.0), 4.0, 400.0, p)[0] is None, "no closed face holds the label"
    out = AR.apply_building(b, {"decisions": [_hull_dec()], "model": "m", "round": 4})[0]
    assert out["outcome"] == "applied" and out["op"] == "completion", out
    walls = [x for x in b["walls"] if x["id"].startswith("w_L0_f1_")]
    assert len(walls) == 2 and all(x["made_by"] == "i4_p41" and x["inferred"] and x["exterior"] for x in walls)
    assert all(x["evidence"][-1]["rule"] == "reading_agent_hull" and x["evidence"][-1]["model"] == "m" and x["adjusted_by_ai"]["decision"] == "i4_p41" for x in walls)
    rec = [c for c in b["completions"] if c["kind"] == "hull_wall"]
    assert len(rec) == 1 and rec[0]["by"] == "reading_agent" and rec[0]["decision"] == "i4_p41" and rec[0]["round"] == 4 and rec[0]["label"] == "inferred"
    rooms = [r for r in b["rooms"] if r["level_id"] == "L0"]
    assert len(rooms) == 1 and rooms[0]["label_raw"] == "ALPHA" and 30.0 < rooms[0]["area_computed"] < 40.0 and rooms[0]["made_by"] == "i4_p41"
    assert rooms[0]["has_documented_furniture"] is False and rooms[0]["style_override"] is None, "the report and the schema read both fields of every room"
    assert out["changed"]["walls"] == [x["id"] for x in walls] and out["changed"]["rooms"] == [rooms[0]["id"]]
    from wenart.schema import contracts as K

    assert K.check_completions(b) == [], K.check_completions(b)
    assert K.check_agent_hulls(b) == []
    bad = copy.deepcopy(b)
    bad["completions"][-1].pop("decision")
    assert K.check_agent_hulls(bad), "a hull the reader made names its decision"


def test_s6_cause1_the_round_trip_the_next_packet_measures_the_same_verdict():
    """verify measures, apply applies, the next packet's reading holds the result, verify measures again: nothing is left to close, the same decision
    is confirmed (the same function on both sides: CLAUDE.md UL823)."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH

    b = _hull_building()
    p = AB._p()
    first = AH.measure(b, "L0", p)
    assert len(first["gaps"]) == 1 and first["gaps"][0]["kind"] == "corner"
    out1 = AH.apply_hull(b, _hull_dec(), p)
    assert out1["outcome"] == "applied"
    again = AH.measure(b, "L0", p)
    assert again["gaps"] == [], "the hull is closed: the next measure finds nothing"
    out2 = AH.apply_hull(b, _hull_dec(), p)
    assert out2["outcome"] == "confirmed" and not out2.get("changed", {}).get("walls"), out2
    assert len([x for x in b["walls"] if "_f1_" in x["id"]]) == 2 and len(b["rooms"]) == 1, "idempotent: nothing is built twice"


def test_s6_cause1_a_pier_a_decision_laid_on_a_wall_end_is_no_column_and_no_recess():
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH

    b = _hull_building(pier=True)
    p = AB._p()
    m = AH.measure(b, "L0", p)
    assert len(m["gaps"]) == 1, (m["gaps"], m["rejected"])
    from wenart.blender.complete import hulls as HU

    assert HU.gaps(b, None, None, ["L0"]) == [], "the build's own rule (no made_ok) still reads none of those walls as the building's edge"


def test_s6_cause1_a_face_that_holds_two_names_is_left_to_a_room_add():
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH

    b = _hull_building(two_names=True)
    out = AH.apply_hull(b, _hull_dec(), AB._p())
    assert out["outcome"] == "applied" and not b["rooms"] and len(b["walls"]) == 6, "the walls close; no room is guessed between two names"
    assert any("other names" in x["why"] for x in out["changed"]["labels_left"]), out["changed"]["labels_left"]


def test_s6_cause1_no_closure_without_a_room_or_label_behind_it_and_a_hull_completion_is_no_longer_only_recorded():
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH
    from wenart.reading_agent import order as OD
    from wenart.reading_agent import verify as VF

    b = _hull_building()
    b["levels"][0]["reading_places"] = []
    m = AH.measure(b, "L0", AB._p())
    assert m["gaps"] == [] and any("no room lies behind" in r["reason"] for r in m["rejected"]), m
    eff = {"op": "completion", "completion": "hull_wall", "level": "L0", "target": "L0"}
    assert VF.recorded_only(eff) is False
    assert VF.recorded_only({"op": "completion", "completion": "roof_flat"}) is True, "the other completions are still the planner's"
    assert OD.tier_of_effect(eff) == OD.HULL_TIER and 1 < OD.HULL_TIER < 2, "after every wall, before a room or an opening (a second pass follows the rest)"
    assert OD.tier_of_rec({"kind": "completion", "points_at": ["L0"], "answer": {"completion": "hull_wall"}}, lambda ref: False) == OD.HULL_TIER


def test_s6_thresholds_are_named_in_the_yaml_and_the_builtin():
    from pathlib import Path

    import yaml

    from wenart.blender import complete as C
    from wenart.reading_agent import BUILTIN

    data = yaml.safe_load((Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    for k in ("tag_span_slack_m", "room_face_gap_m", "glazed_door_max_width_m", "glazed_open_air_m", "glazed_tag_nearer_m", "apply_check_pin_m"):
        assert data["reading_agent"][k] == BUILTIN[k], k
    assert data["complete"]["hull_label_m"] == C.BUILTIN["hull_label_m"]
    assert data["complete"]["hull_side_probe_m"] == C.BUILTIN["hull_side_probe_m"]
    assert data["complete"]["hull_confirm_m"] == C.BUILTIN["hull_confirm_m"]


def test_s6_review_b2_a_passage_between_two_partitions_a_decision_made_is_not_closed():
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH

    def w(i, a, b, ext=True, made=None, t=0.2):
        d = {"id": i, "level_id": "L0", "start": list(a), "end": list(b), "thickness": t, "exterior": ext, "height": 2.7}
        if made:
            d["made_by"] = made
        return d

    p = AB._p()
    for gap in (0.8, 0.9, 1.2):
        y0 = (6 - gap) / 2
        walls = [w("n", (0, 6), (10, 6)), w("e", (10, 6), (10, 0)), w("s", (10, 0), (0, 0)), w("west", (0, 0), (0, 6)),
                 w("p1", (5, 0), (5, y0), ext=False, made="i4_p1", t=0.1), w("p2", (5, y0 + gap), (5, 6), ext=False, made="i4_p2", t=0.1)]
        places = [{"kind": "unplaced_label", "text": "ALPHA", "at": [2.5, 3.0]}, {"kind": "unplaced_label", "text": "BETA", "at": [7.5, 3.0]}]
        b = {"levels": [{"id": "L0", "reading_places": places}], "walls": walls, "rooms": [], "openings": [], "symbols": [], "furniture": []}
        m = AH.measure(b, "L0", p)
        assert m["gaps"] == [], (gap, m["gaps"])
        assert any("both sides" in r["reason"] for r in m["rejected"]), m["rejected"]
        dec = {"id": "i4_p41", "kind": "completion", "label": "inferred", "reason": "close the hull", "model": "m", "round": 4, "confidence": 0.5,
               "effect": {"op": "completion", "target": "L0", "level": "L0", "completion": "hull_wall"}}
        out = AH.apply_hull(b, dec, p)
        assert out["outcome"] != "applied" and not any(x["id"].startswith("w_L0_f1_") for x in b["walls"]) and not b["rooms"], out
        assert not w_ext(b, "p1") and not w_ext(b, "p2"), "no interior partition is flipped to exterior"


def w_ext(b, wid):
    return next(x for x in b["walls"] if x["id"] == wid).get("exterior")


def test_s6_review_b3_the_round_trip_through_verify_gives_the_same_verdict_and_effect_in_the_next_round():
    """UL823: verify (round N) -> apply -> the next packet's reading holds the decision's walls, rooms and completion records -> verify again: the same
    verdict, ``changes_draft`` true, the same measured effect; the decision's own records are no completion of the planner."""
    import copy

    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH
    from wenart.reading_agent import source as SR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    def cx_of(building, completions=()):
        cx = VF.Ctx(Source("p", building, {}), {"completions": list(completions)}, [], VF.params())
        cx.round = 4
        lv = SR.Thing(id="L0", kind="level", level="L0")
        cx.thing = lambda ref, *kinds: lv if ref == "L0" else (_ for _ in ()).throw(VF.Reject(ref))
        return cx

    rec = {"id": "p41", "kind": "completion", "points_at": ["L0"], "answer": {"completion": "hull_wall"}, "reason": "close the open corner", "confidence": 0.5}
    draft = _hull_building()
    v1 = VF.verify_all(cx_of(copy.deepcopy(draft)), [rec])[0]
    assert v1["verdict"] == VF.INFERRED and v1["changes_draft"] is True and v1["effect"]["hull"]["walls"] and v1["effect"]["hull"]["rooms"], v1
    b = copy.deepcopy(draft)
    dec = {"id": "p41", "kind": "completion", "label": "inferred", "reason": "r", "model": "m", "round": 4, "confidence": 0.5, "effect": v1["effect"]}
    assert AH.apply_hull(b, dec, AB._p())["outcome"] == "applied"
    flipped = [x for x in b["walls"] if x.get("exterior") and x.get("exterior_by")]
    assert flipped and all(x["exterior_by"] == "i4_p41" for x in flipped), "a wall the closure joined records who set its exterior flag"
    stale = [{"id": c["id"], "kind": c["kind"], "level": c["level_id"], "items": c["items"]} for c in b["completions"]]        # a packet's draft that lists them
    v2 = VF.verify_all(cx_of(copy.deepcopy(b), stale), [dict(rec, id="i4_p41")])[0]
    assert v2["verdict"] == v1["verdict"] and v2["changes_draft"] is True, v2
    assert v2["effect"]["hull"] == v1["effect"]["hull"] and "confirms" not in v2["effect"], (v1["effect"]["hull"], v2["effect"])
    assert "planner makes this hull_wall" not in v2["message"]


def test_s6_review_s9_each_closure_leg_is_as_thick_as_the_wall_it_extends_and_records_a_drawn_line_on_it():
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH

    b = _hull_building(pier=True)
    for x in b["walls"]:
        if x["id"] == "wmade":
            x["thickness"] = 0.3                       # a pier of 0.45 m lies on its end: the leg that goes on along the 0.30 m wall is 0.30 m
    drawn = {"L0": [{"kind": "wall_or_notation", "layer": "A-WALL", "line": [[0.0, 0.0], [0.0, 0.6]]}]}
    assert AH.apply_hull(b, _hull_dec(), AB._p(), drawn)["outcome"] == "applied"
    legs = {x["id"]: x for x in b["walls"] if "_f1_" in x["id"]}
    along_south = [x for x in legs.values() if x["inference"]["extends"] == "s"][0]
    along_west = [x for x in legs.values() if x["inference"]["extends"] == "wmade"][0]
    assert along_south["thickness"] == 0.2 and along_west["thickness"] == 0.3, (along_south["thickness"], along_west["thickness"])
    assert along_west["inference"]["drawn_line_confirms"] is True and along_south["inference"]["drawn_line_confirms"] is False


def test_s6_review_c_the_wider_tag_keeps_its_own_width_the_rejects_carry_a_kind_and_the_contract_checks_the_maker():
    import copy

    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH
    from wenart.schema import contracts as K

    host = {"id": "w1", "level_id": "L0", "start": [0.0, 0.0], "end": [2.15, 0.0], "thickness": 0.2, "height": 2.7}
    b = {"walls": [host], "openings": []}
    op = {"place": [1.0, 0.0], "width": 2.15, "fills_line": True, "tag_wider_than_line": True, "tag_width": 4.7, "type": "window", "height": 2.05,
          "sill": 0.0, "tag": "P10 470/205", "tag_id": "T1"}
    dec = {"id": "p1", "kind": "line_role", "round": 4, "reason": "the shop front", "model": "m", "confidence": 0.5}
    ids, _ = AB.cut_glazed_openings(b, host, [op], dec)
    o = b["openings"][0]
    assert ids and o["width"] == 2.15 and o["size_tag"]["w"] == 4.7 and o["tag_wider_than_line"] is True, o
    assert "wider than the drawn line" in o["evidence"][0]["note"] and "covers it" in o["evidence"][0]["note"]
    # a column the build's own rule rejects carries the kind, the reader's measure leaves it out by it
    hb = _hull_building()
    hb["walls"].append({"id": "stub", "level_id": "L0", "start": [7.0, 5.0], "end": [7.0, 4.9], "thickness": 0.2, "exterior": True, "height": 2.7})
    m = AH.measure(hb, "L0", AB._p())
    assert all(r.get("kind") != "column" for r in m["rejected"])
    # the contract: a wall a hull made names its maker
    d2 = _hull_building()
    assert AH.apply_hull(d2, _hull_dec(), AB._p())["outcome"] == "applied" and K.check_agent_hulls(d2) == []
    bad = copy.deepcopy(d2)
    next(x for x in bad["walls"] if "_f1_" in x["id"]).pop("made_by")
    assert any("names no maker" in x for x in K.check_agent_hulls(bad)), K.check_agent_hulls(bad)


def _slit_building():
    """A 6 x 4 m storey of four outer walls with a 0.30 m slit in the south wall, no room, no label: the face is open and no room lies behind the slit."""
    b, _ = _room(0.30, dy=0.0)
    for w in b["walls"]:
        w.update(exterior=True, height=2.7)
    b.update(levels=[{"id": "L0", "reading_places": []}], rooms=[], openings=[], symbols=[], furniture=[])
    return b


def test_s6_review2_the_hull_sees_the_room_a_decision_of_the_same_file_adds_in_every_file_order():
    """Review 2, B (UL823), review 3 (1): the hull is applied after the walls (tier 1.5: a room of the file may rest on it) and once more after the rest
    of the file, so a room a ``room_add`` of the same file builds is a room behind its line, in apply, whatever the order the reader wrote the decisions
    in; the two passes are one outcome."""
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH
    from wenart.ingest import agent_reading as AR
    from wenart.reading_agent import order as OD

    alone = AH.measure(_slit_building(), "L0", AB._p())
    assert alone["gaps"] == [] and any("no room lies behind" in r["reason"] for r in alone["rejected"]), "no room, no label: the slit is not closed"
    room = {"id": "i4_p7", "kind": "room_add", "label": "inferred", "reason": "r", "model": "m", "round": 4, "confidence": 0.5,
            "effect": {"op": "room_add", "level": "L0", "at": [3.0, 2.0], "target": "ALPHA", "size": "medium", "label": "ALPHA"}}
    hull = _hull_dec()
    assert [d["id"] for d in sorted([hull, room], key=lambda d: OD.tier_of_effect(d["effect"]))] == ["i4_p41", "i4_p7"]
    for order in ([hull, room], [room, hull]):
        b = _slit_building()
        outs = AR.apply_building(b, {"decisions": order, "model": "m", "round": 4})
        assert [o["id"] for o in outs] == ["i4_p41", "i4_p7"] and [o["outcome"] for o in outs] == ["applied", "applied"], outs
        assert outs[0]["changed"]["walls"] == ["w_L0_f1_1"], outs[0]
        assert [x["id"] for x in b["walls"] if "_f1_" in x["id"]] == ["w_L0_f1_1"] and [r["id"] for r in b["rooms"]] == ["r_L0_a1"]
        # the next round (the same file again, on the applied reading): nothing more to close, the same decisions are confirmed
        again = AR.apply_building(b, {"decisions": order, "model": "m", "round": 5})
        assert all(o["outcome"] == "confirmed" for o in again), again


def _file_cx(b):
    from wenart.reading_agent import source as SR
    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    cx = VF.Ctx(Source("p", b, {}), {}, [], VF.params())
    cx.round = 4
    things = {"L0": SR.Thing(id="L0", kind="level", level="L0"),
              "MTEXT:AA": SR.Thing(id="MTEXT:AA", kind="text", level="L0", bpoints=[(2.0, 2.0)], text="ALPHA", data={"layer": "0"})}

    def thing(ref, *k):
        if ref not in things:
            raise VF.Reject(ref)
        return things[ref]

    cx.thing = thing
    return cx


def test_s6_review3_a_room_add_that_only_the_hull_closes_is_accepted_and_the_slit_case_still_closes():
    """Review 3, 1: moving the hull after the rooms made a room_add whose face only the level hull closes 'rejected' (no closed face). The hull keeps tier
    1.5 and is applied once more after the rest: both cases hold in both file orders, in verify (one effect) and in apply, and verify's walls are apply's."""
    import copy

    from wenart.ingest import agent_reading as AR
    from wenart.reading_agent import verify as VF

    hull = {"id": "ph", "kind": "completion", "points_at": ["L0"], "answer": {"completion": "hull_wall"}, "reason": "close the corner", "confidence": 0.5}
    for make, size in ((_hull_building, "large"), (_slit_building, "medium")):
        room = {"id": "pr", "kind": "room_add", "points_at": ["MTEXT:AA"], "answer": {"area_range": size}, "reason": "the salon", "confidence": 0.8}
        for order in ([room, hull], [hull, room]):
            b = make()
            b.setdefault("level_marks", [])
            b.setdefault("documents", [])
            b["levels"][0].update(order=0, elevation=0.0)
            done = VF.verify_all(_file_cx(copy.deepcopy(b)), copy.deepcopy(order))
            by = {v["id"]: v for v in done.values()}
            assert by["pr"]["verdict"] != VF.REJECTED, (make.__name__, by["pr"]["message"])
            assert by["ph"]["verdict"] != VF.REJECTED and by["ph"]["changes_draft"] is True and by["ph"]["effect"]["hull"]["walls"], by["ph"]
            decs = [{"id": "i4_" + d["id"], "kind": d["effect"].get("op"), "label": d["verdict"], "reason": "r", "model": "m", "round": 4, "confidence": 0.5,
                     "effect": d["effect"]} for d in done.values() if d["verdict"] != VF.REJECTED]
            outs = AR.apply_building(b, {"decisions": decs, "model": "m", "round": 4})
            hull_out = next(o for o in outs if o["op"] == "completion")
            assert hull_out["outcome"] == "applied", outs
            assert sorted(hull_out["changed"]["walls"]) == sorted(by["ph"]["effect"]["hull"]["walls"]), (make.__name__, hull_out["changed"], by["ph"]["effect"]["hull"])

def test_s6_review2_s2_one_tag_one_line_a_partition_behind_a_tagged_facade_gets_no_opening():
    """The numbers of a tag stand 0.27 m off the facade, the code under them; a built wall the facade is: a parallel line behind it (or just in front of
    the numbers, farther from them than the facade) never takes the facade's tag, however far the code reaches. The facade's own line keeps it."""
    from wenart.reading_agent import verify as VF

    rows = _parts(("P4", 1.675, 0.5), ("355", 1.55, 0.27), ("270", 1.8, 0.27), h=0.15)
    facade = {"id": "w_facade", "level_id": "L0", "start": [0.0, 0.0], "end": [3.35, 0.0], "thickness": 0.2}
    cx = _glaze_cx(rows, walls=[facade])
    ops, notes = VF.glazed_openings(cx, _line_thing(3.35), ((0.0, 0.0), (3.35, 0.0)), "L0")
    assert len(ops) == 1 and ops[0]["width"] == 3.35, (ops, notes)           # the facade's own line (its wall stands on it) keeps the tag
    for y in (-0.3, 0.6, 0.75):
        ops, notes = VF.glazed_openings(cx, _line_thing(3.35), ((0.0, y), (3.35, y)), "L0")
        assert ops == [] and any("w_facade" in n and "that wall's" in n for n in notes), (y, ops, notes)
    # no wall nearer: the line takes the tag, as before (a tag is one line's, not nobody's)
    ops, _ = VF.glazed_openings(_glaze_cx(rows), _line_thing(3.35), ((0.0, 0.3), (3.35, 0.3)), "L0")
    assert len(ops) == 1
    # a wall across the line (a pier at its end) is no competitor: the tag is written along its wall
    pier = {"id": "w_pier", "level_id": "L0", "start": [3.5, 0.0], "end": [3.5, 2.0], "thickness": 0.3}
    ops, _ = VF.glazed_openings(_glaze_cx(rows, walls=[pier]), _line_thing(3.35), ((0.0, 0.0), (3.35, 0.0)), "L0")
    assert len(ops) == 1


def test_s6_review2_s3_only_a_room_of_the_open_air_within_the_door_cap_makes_the_window_coded_tag_a_door():
    """The open-air set is the one the build knows (``outdoor.OPEN_AIR_ROOMS``): an entrance hall, a garage or a parking area is no balcony; and a tag
    wider than the ingest's door cap (``tag_binding.DOOR_MAX_W_M``) is glass whatever lies outside."""
    from wenart.ingest import tag_binding as TB
    from wenart.reading_agent import verify as VF

    def outside(rt, label, depth=1.4):
        return {"id": "r1", "level_id": "L0", "label": label, "room_type": rt, "polygon": [[0, -0.1], [6, -0.1], [6, -depth], [0, -depth]]}

    def kinds(rows, room, width):
        ops, notes = VF.glazed_openings(_glaze_cx(rows, rooms=[room]), _line_thing(width), ((0.0, 0.0), (width, 0.0)), "L0")
        return [(o["type"], o["width"]) for o in ops], notes

    win = _parts(("P6", 1.2, 0.25), ("240", 1.0, 0.3), ("220", 1.45, 0.3), h=0.15)             # P6 240/220: a window code, as high as a door, 2.4 m wide
    got, _ = kinds(win, outside("terrace", "Terrace"), 2.4)
    assert got == [("door", 2.4)], got
    for rt, label in (("hall", "Entrance hall"), ("garage", "Garage"), ("other", "Parking")):
        got, notes = kinds(win, outside(rt, label), 2.4)
        assert got and got[0][0] == "window", (rt, got, notes)
    wide = _parts(("P6", 2.3, 0.25), ("470", 2.1, 0.3), ("220", 2.55, 0.3), h=0.15)
    assert 4.7 > TB.DOOR_MAX_W_M
    got, notes = kinds(wide, outside("terrace", "Terrace"), 4.7)
    assert got and got[0][0] == "window", (got, notes)


def test_s6_review2_c1_a_label_outside_the_facade_is_no_room_behind_a_closure_line():
    from wenart.ingest import agent_build as AB
    from wenart.ingest import agent_hull as AH

    p = AB._p()
    b = _hull_building()
    b["levels"][0]["reading_places"].append({"kind": "unplaced_label", "text": "NOTE", "at": [-2.0, 0.3]})         # a text outside the west wall, within the label reach
    m = AH.measure(b, "L0", p)
    assert len(m["gaps"]) == 1 and m["gaps"][0]["kind"] == "corner", m


def test_s6_review3_s2_the_distance_starts_from_the_numbers_and_a_tag_near_two_walls_goes_to_one_line():
    """C1: the mean of all parts (the code stands farther off) is no start of the distance; C2: a tag between two built walls belongs to the nearer one,
    also inside the margin of a few centimetres, never to both."""
    from wenart.reading_agent import verify as VF

    rows = _parts(("P4", 1.675, 0.51), ("355", 1.55, 0.27), ("270", 1.8, 0.27), h=0.15)
    tags, _ = VF.glazed_tags(_glaze_cx(rows), _line_thing(3.35), ((0.0, 0.6), (3.35, 0.6)))
    assert len(tags) == 1 and abs(tags[0]["d"] - 0.33) < 1e-6, [t["d"] for t in tags]            # the mean of the parts stands 0.21 m off: not the distance
    walls = [{"id": "a", "level_id": "L0", "start": [0.0, 0.0], "end": [3.35, 0.0], "thickness": 0.1},
             {"id": "b", "level_id": "L0", "start": [0.0, 0.6], "end": [3.35, 0.6], "thickness": 0.1}]
    for ny in (0.27, 0.29, 0.31):
        rows = _parts(("P4", 1.675, ny + 0.2), ("355", 1.55, ny), ("270", 1.8, ny), h=0.15)
        got = []
        for y in (0.0, 0.6):
            ops, _ = VF.glazed_openings(_glaze_cx(rows, walls=walls), _line_thing(3.35), ((0.0, y), (3.35, y)), "L0")
            got.append(len(ops))
        assert got == ([1, 0] if ny < 0.3 else [0, 1]), (ny, got)


def _joined_and_apart():
    """The same storey twice: the packet's reading (the published run's walls joined end to end across the 0.30 m slit) and the draft (the slit stands)."""
    import copy

    draft = _slit_building()
    draft["levels"][0]["reading_places"] = [{"kind": "unplaced_label", "text": "ALPHA", "at": [3.0, 2.0]}]
    pinned = copy.deepcopy(draft)
    pinned["walls"][1]["start"] = list(pinned["walls"][0]["end"])          # the second piece of the south wall starts where the first ends
    pinned["levels"][0]["reading_places"] = []                             # and the label has its room there (nothing is left to place)
    return pinned, draft


def test_s6_review4_a_hull_is_also_measured_as_apply_builds_it_on_the_draft():
    """Review 4 (UL823): verify's dry apply runs on the packet's reading, where neighbour walls the published run built are joined; apply builds on the
    draft, where they stand apart and the hull closes the slit. The verdict must not say 'nothing to apply' then: apply's own function runs on the draft
    with the file's decisions and the verdict takes its measurement."""
    import copy

    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    pinned, draft = _joined_and_apart()
    hull = {"id": "ph", "kind": "completion", "points_at": ["L0"], "answer": {"completion": "hull_wall"}, "reason": "close the slit", "confidence": 0.5}
    cx = _file_cx(copy.deepcopy(pinned))
    verdicts = [copy.deepcopy(v) for v in VF.verify_all(cx, [hull]).values()]
    assert verdicts[0]["effect"]["hull"]["walls"] == [] and verdicts[0]["changes_draft"] is False, verdicts[0]
    unp = VF.Ctx(Source("p", copy.deepcopy(draft), {}), {}, [], VF.params())
    assert VF.apply_check(cx, unp, verdicts, 4, "m") == ["ph"]
    v = verdicts[0]
    assert v["effect"]["hull"]["walls"] == ["w_L0_f1_1"] and v["effect"]["hull_packet_reading"]["walls"] == [] and v["changes_draft"] is True, v
    assert "nothing to apply" not in v["message"] and "as apply builds it" in v["message"] and any(c["name"] == "measured_as_apply_builds_it" and c["ok"] for c in v["checks"])
    # apply's own build on the draft gives exactly these walls
    from wenart.ingest import agent_reading as AR

    b = copy.deepcopy(draft)
    out = AR.apply_building(b, {"decisions": [{"id": "ph", "kind": "completion", "label": "inferred", "reason": "r", "model": "m", "round": 4, "confidence": 0.5,
                                               "effect": v["effect"]}], "model": "m", "round": 4})
    assert out[0]["changed"]["walls"] == v["effect"]["hull"]["walls"]
    # a reading that agrees is left as it is, and a level a pin of the file moves is not measured
    same = _file_cx(copy.deepcopy(draft))
    again = [copy.deepcopy(x) for x in VF.verify_all(same, [hull]).values()]
    before = copy.deepcopy(again)
    assert VF.apply_check(same, VF.Ctx(Source("p", copy.deepcopy(draft), {}), {}, [], VF.params()), again, 4, "m") == [] and again == before
    assert verdicts[0]["effect"]["hull"]["lines"] == [[[2.85, 0.0], [3.15, 0.0]]], "the verdict names the places of the closures"


def test_s6_review5_closures_are_compared_by_place_a_pinned_level_alone_is_skipped_and_the_inherited_prefix_stays():
    """C1: two closures of equal count at different places are a difference (counter ids are no evidence); C2: of the two levels an anchor names only the
    one it moves is skipped; C3: the rewritten message keeps the '[inherited from round N, pNNN]' prefix."""
    import copy

    from wenart.reading_agent import verify as VF
    from wenart.reading_agent.source import Source

    v = {"effect": {"hull": {"walls": ["w_L0_f1_1"], "rooms": [], "lines": [[[2.85, 0.0], [3.15, 0.0]]]}}}
    out = {"outcome": "applied", "changed": {"walls": ["w_L0_f1_1"], "rooms": []}}
    assert VF._compare_hull(v, out, [[[3.15, 0.0], [2.86, 0.0]]], 0.05) is None, "the same closure, the other way round, a centimetre off"
    other = VF._compare_hull(v, out, [[[5.0, 0.0], [5.3, 0.0]]], 0.05)
    assert other is not None and other["lines"] == [[[5.0, 0.0], [5.3, 0.0]]], "the same counter id at another place is a difference"
    assert VF._compare_hull(v, {"outcome": "applied", "changed": {"walls": ["w_L0_f1_1", "w_L0_f1_2"], "rooms": []}},
                            [[[2.85, 0.0], [3.15, 0.0]], [[0.0, 0.0], [0.3, 0.0]]], 0.05) is not None

    pinned, draft = _joined_and_apart()
    hull = {"id": "ph", "kind": "completion", "points_at": ["L0"], "answer": {"completion": "hull_wall"}, "reason": "close the slit", "confidence": 0.5}
    cx = _file_cx(copy.deepcopy(pinned))
    unp = VF.Ctx(Source("p", copy.deepcopy(draft), {}), {}, [], VF.params())
    def anchor(levels):
        return {"id": "pa", "verdict": VF.INFERRED, "effect": {"op": "stacking_anchor", "levels": levels, "shift_m": [1.0, 0.0], "measured": True}}

    assert set(VF.compose_pins([anchor(["L0", "L1"])], cx.p, cx.src)) == {"L1"}, "an anchor moves the upper storey it names, not the lower"
    verdicts = [copy.deepcopy(x) for x in VF.verify_all(cx, [hull]).values()]
    verdicts[0]["message"] = "[inherited from round 4, p040] " + verdicts[0]["message"]
    assert VF.apply_check(cx, unp, verdicts + [anchor(["L0", "L1"])], 4, "m") == ["ph"], "L0 is named by the anchor but does not move: it is measured"
    assert verdicts[0]["message"].startswith("[inherited from round 4, p040] L0: "), verdicts[0]["message"]
    again = [copy.deepcopy(x) for x in VF.verify_all(cx, [hull]).values()]
    assert VF.apply_check(cx, unp, again + [anchor(["L1", "L0"])], 4, "m") == [] and again[0]["effect"]["hull"]["walls"] == [], "the level the anchor moves is skipped"
