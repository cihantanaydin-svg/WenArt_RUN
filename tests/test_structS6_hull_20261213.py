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


def _glaze_cx(rows, layer="TAGS"):
    from wenart.reading_agent import params as RAP

    src = SimpleNamespace(texts_in=lambda f, b, limit=0: [dict(r) for r in rows], to_building=lambda lid, at: tuple(at),
                        reading=SimpleNamespace(of_level=lambda kind, lid: []))
    return SimpleNamespace(p=RAP(), src=src)


def _line_thing(x1):
    from wenart.reading_agent import source as SRC

    return SRC.Thing(id="ls1", kind="line_set", level="L0", file="f.dxf", mpu=1.0, box=(0.0, -0.1, x1, 0.1), data={})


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
    assert "walls alone" in info["built_walls_only"] and len(info["gap_bridges"]) == 1
    from wenart.reading_agent import verify as VF

    assert "bridged in the face only" in VF.face_note(info) and "walls alone do" in VF.face_note(info)
    assert "bridged in the face only" in AB.face_evidence(info)
    # the same lines with a face that closes with them keep their drawn lines (no retry)
    b2, extra2 = _room(0.0)
    info2: dict = {}
    assert AB.room_face(b2, "L0", (3.0, 2.0), 6.0, 60.0, p, extra_lines=extra2, info=info2)[0] is not None and "built_walls_only" not in info2
