"""13 Dec 2026, round S3 (real19's corner balconies): an open-air region is closed by the drawn OUTER LINE of the slab.

real19's balconies are ~2 x 2 m notches in the plan's corners, closed by a thin outer line of the slab. The line is drawn on the
wall layer and runs on from the walls' outer faces, so the wall mask consumed it as a wall stroke and ``close_region`` (which got the
other strokes only) never saw it: the balcony fell back to "a rectangle in the inner corner" (0.87 x 3.25 m, 1.45 m past the slab) and
no room wall faced it, so no balcony door was inferred (10 M10 criticals on the built model). The rule (all general, generated plans,
no project words): ``close_region(outer=...)`` closes a label that no other pass closes with those strokes and the facade, checks the
area against the written one (``confirmed`` / ``differs`` / ``no_written_area``), keeps the plan crop box; a rectangle built in an inner
corner is cut to the outline's oriented bounding box; a balcony door may sit 0.10 m from the corner its face ends in.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import Polygon, box

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from wenart import building as B  # noqa: E402
from wenart.ingest import completion as CP  # noqa: E402
from wenart.levels import outdoor as OD  # noqa: E402
from wenart.schema import contracts as CT  # noqa: E402


def facade_with_notch(size=2.0):
    """A 10 x 8 m building with a ``size`` m square notch cut out of its NE corner."""
    return box(0, 0, 10, 8).difference(box(10 - size, 8 - size, 10, 8))


def outer_lines(size=2.0, layer="WALL", skip=0.0):
    """The slab's thin outer line round the notch: two single lines, the east one and the north one."""
    return [{"id": "LINE:e", "pts": [(10.0, 8.0 - size), (10.0, 8.0)], "layer": layer, "closed": False},
            {"id": "LINE:n", "pts": [(10.0, 8.0), (10.0 - size + skip, 8.0)], "layer": layer, "closed": False}]


def label(text="BALKON", at=(9.0, 7.0)):
    return {"id": "sa1", "label_raw": text, "label": text, "anchor": at}


def test_a_notch_closed_only_by_the_walls_outer_line_closes_with_it_and_the_old_call_does_not():
    area = label("BALKON 4 m2")
    assert OD.read_outline(dict(area), [], facade_with_notch()) is None, "the strokes the reader passed hold no line of the notch"
    rec = OD.read_outline(dict(area), [], facade_with_notch(), outer_lines())
    assert rec is not None and rec["pass"] == "outer_line" and rec["method"] == "strokes" and rec["inferred"]
    assert rec["area_m2"] == pytest.approx(4.0, abs=0.05)
    ol = rec["outer_line"]
    assert ol["area_check"] == "confirmed" and ol["off"] < 0.01 and set(ol["edge_ids"]) == {"LINE:e", "LINE:n"}
    assert ol["facade_m"] >= OD.SPACE["railing_facade_min_m"] and ol["gap_m"] == 0.0
    x0, y0, x1, y1 = ol["crop_box_m"]
    assert x0 < 8.0 and x1 > 10.0 and y0 < 6.0 and y1 > 8.0, "the crop box shows the whole notch with a margin"
    assert not CT.check_outer_line(ol, "t")


def test_the_drawn_line_beats_the_written_area_up_to_the_wide_tolerance_and_no_further():
    f, lines = facade_with_notch(), outer_lines()
    near = OD.read_outline(label("BALKON 5.2 m2"), [], f, lines)          # 4.0 vs 5.2: 23 % off the text
    assert near is not None and near["outer_line"]["area_check"] == "differs" and "the drawn line is the source" in near["reason"]
    assert OD.read_outline(label("BALKON 8 m2"), [], f, lines) is None, "50 % off the text: another region than the one written"
    assert OD.read_outline(label("BALKON 4.3 m2"), [], f, lines)["outer_line"]["area_check"] == "confirmed"


def test_no_written_area_needs_a_region_of_a_balcony_size():
    f = facade_with_notch()
    rec = OD.read_outline(label(), [], f, outer_lines())
    assert rec is not None and rec["outer_line"]["area_check"] == "no_written_area" and rec["off"] is None
    big = facade_with_notch(4.0)                                           # a 16 m2 notch: over the named range
    assert OD.read_outline(label(at=(8.0, 6.0)), [], big, outer_lines(4.0)) is None
    lo, hi = OD.SPACE["outer_line_unstated_m2"]["balcony"]
    assert (lo, hi) == (1.5, 12.0)
    assert "a typical balcony size (inferred)" in rec["reason"] and "a typical balcony size (inferred)" in rec["outer_line"]["reason"]


def test_the_unstated_range_is_per_kind_and_only_for_the_strip_kinds():
    """Review S3 pass 1 (finding 4): a balcony-size range is no rule for a terrace, a veranda or a courtyard."""
    f, lines = facade_with_notch(), outer_lines()                          # a 4 m2 notch
    assert OD.read_outline(label("BALKON"), [], f, lines)["outer_line"]["area_check"] == "no_written_area"
    por = OD.read_outline(label("SUNDURMA"), [], f, lines)
    assert por is not None and "a typical porch size (inferred)" in por["reason"]
    for word in ("TERAS", "VERANDA", "AVLU", "PATIO", "DECK"):
        assert OD.read_outline(label(word), [], f, lines) is None, word + ": no typical size, no written area: not closed by the outer line"
        assert OD.read_outline(label(word + " 4 m2"), [], f, lines) is not None, word + ": with its written area it is"
    big = facade_with_notch(3.6)                                           # 13 m2: over a balcony's 12, inside a porch's 15
    assert OD.read_outline(label("BALKON", at=(8.5, 6.5)), [], big, outer_lines(3.6)) is None
    assert OD.read_outline(label("SUNDURMA", at=(8.5, 6.5)), [], big, outer_lines(3.6)) is not None


def test_free_ends_are_bridged_up_to_the_named_gap_only():
    f = facade_with_notch()
    gap = OD.SPACE["outer_line_gap_m"]
    ok = OD.read_outline(label("BALKON 4 m2"), [], f, outer_lines(skip=gap - 0.1))
    assert ok is not None and ok["outer_line"]["gap_m"] == pytest.approx(gap - 0.1, abs=0.02)
    assert OD.read_outline(label("BALKON 4 m2"), [], f, outer_lines(skip=gap + 0.3)) is None


def test_the_pass_needs_a_facade_a_wall_layer_and_a_space_label():
    f = facade_with_notch()
    assert OD.read_outline(label("BALKON 4 m2"), [], None, outer_lines()) is None, "no building outline to lean on"
    assert OD.read_outline(label("SALON"), [], f, outer_lines()) is None, "an indoor label never gets here"
    assert OD.read_outline(label("BALKON 4 m2"), [], f, outer_lines(layer="TEXT")) is None, "a layer that never closes a space"
    # a region that does not lean on the facade (a free-standing box far off): no balcony of the building
    far = [{"id": f"LINE:{k}", "pts": a, "layer": "WALL", "closed": False}
           for k, a in enumerate([[(20, 0), (22, 0)], [(22, 0), (22, 2)], [(22, 2), (20, 2)], [(20, 2), (20, 0)]])]
    assert OD.read_outline(label("BALKON 4 m2", (21, 1)), [], f, far) is None


def test_another_pass_that_closes_the_label_still_wins():
    """The outer-line pass is the last one: a balcony drawn on its own layer is closed as before."""
    f = facade_with_notch()
    own = [{"id": "B:1", "pts": [(8.0, 6.0), (8.0, 8.0)], "layer": "BALKON", "closed": False},
           {"id": "B:2", "pts": [(8.0, 8.0), (10.0, 8.0)], "layer": "BALKON", "closed": False},
           {"id": "B:3", "pts": [(10.0, 8.0), (10.0, 6.0)], "layer": "BALKON", "closed": False}]
    rec = OD.read_outline(label("BALKON 4 m2"), own, f, outer_lines())
    assert rec is not None and rec["pass"] != "outer_line" and "outer_line" not in rec


def test_the_reading_step_passes_the_wall_strokes_as_the_outer_lines_and_notes_the_reason():
    from wenart.ingest.generic import core

    st = lambda i, pts, layer: SimpleNamespace(id=i, pts=pts, layer=layer, closed=False)
    wall_lines = [st(d["id"], d["pts"], d["layer"]) for d in outer_lines()]
    ex = SimpleNamespace(notes=[], report={})
    site = {"areas": [{"id": "sa_L0_balkon", "label": "BALKON", "label_raw": "BALKON", "polygon": None, "anchor": (9.0, 7.0),
                       "stated_area_m2": 4.0, "area_text": "4.0m2"}]}
    core._outdoor_outlines(ex, "p1", site, [], facade_with_notch(), None, None, wall_lines)
    rec = site["areas"][0]["outline_inferred"]
    assert rec["pass"] == "outer_line" and rec["outer_line"]["area_check"] == "confirmed"
    assert any("outer line of the slab" in n for n in ex.notes), ex.notes
    site2 = {"areas": [dict(site["areas"][0], outline_inferred=None)]}
    ex2 = SimpleNamespace(notes=[], report={})
    core._outdoor_outlines(ex2, "p1", site2, [], facade_with_notch(), None, None, None)      # the old call: nothing closes it
    assert not site2["areas"][0].get("outline_inferred") and "no drawn outline closes" in ex2.notes[0]


def test_the_outdoor_space_carries_the_outer_line_record_into_the_level_model():
    rec = OD.read_outline(label("BALKON 4 m2"), [], facade_with_notch(), outer_lines())
    area = dict(label("BALKON 4 m2"), polygon=None, outline_inferred=rec, level_id="L0", stated_area_m2=4.0, area_text="4 m2")
    building = {"site": {"areas": [area]}, "levels": [], "walls": [], "rooms": [], "furniture": []}
    levels = [{"id": "L0", "elevation": 0.0, "order": 0}]
    warnings, inferred = [], []
    out = OD.outdoor_spaces(building, levels, {"L0": [list(p) for p in facade_with_notch().exterior.coords][:-1]}, [], [],
                            lambda x, y: 0.0, inferred, warnings)
    assert len(out) == 1 and out[0]["method"] == "strokes"
    assert out[0]["outline"]["outer_line"]["area_check"] == "confirmed" and not [w for w in warnings if "contract" in w]


def test_the_contract_names_what_a_consumer_reads():
    good = OD.read_outline(label("BALKON 4 m2"), [], facade_with_notch(), outer_lines())["outer_line"]
    assert CT.check_outer_line(good, "x") == []
    for key, bad in (("edge_ids", []), ("facade_m", 0), ("area_check", "maybe"), ("gap_m", -1), ("crop_box_m", [0, 0, 0, 1]),
                     ("inferred", False), ("reason", " ")):
        assert CT.check_outer_line(dict(good, **{key: bad}), "x"), key
    assert CT.check_outer_line(dict(good, stated_m2=None), "x"), "a checked area needs the written one"
    assert CT.check_outer_line(dict(good, area_check="no_written_area", stated_m2=None, off=None), "x") == []
    with pytest.raises(CT.ContractError):
        CT.enforce(CT.check_outer_line({}, "x"), "t")


def _levels_block():
    import yaml

    from wenart.levels.rules import BUILTIN_PARAMS, READING_TIME_KEYS

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    return data["levels"], BUILTIN_PARAMS, READING_TIME_KEYS


def test_the_outer_line_thresholds_are_one_value_in_the_defaults_the_builtin_and_the_module():
    yaml_levels, builtin, reading_keys = _levels_block()
    for k in ("outer_line_gap_m", "outer_line_area_tol", "outer_line_area_max_off"):
        assert yaml_levels[k] == builtin[k] and k in reading_keys, k
        assert OD.SPACE[k] == builtin[k], k
    assert "outer_line_unstated_m2" not in builtin and "outer_line_unstated_m2" not in yaml_levels, "one source: round R7's strip_area_m2"


def test_the_unstated_areas_are_round_r7s_strip_areas_in_the_defaults_the_builtin_and_the_module():
    import yaml

    from wenart import reading_agent as RA

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    table = data["reading_agent"]["strip_area_m2"]
    assert table == RA.BUILTIN["strip_area_m2"] == {"balcony": [1.5, 12.0], "porch": [1.5, 15.0]}
    assert OD.SPACE["outer_line_unstated_m2"] == {k: tuple(v) for k, v in table.items()}


# ------------------------------------------------------------------------------ a balcony on a room wall gets a door from that room
def _living_with_notch_balcony(width):
    from test_sense_rules_20261112 import building, flat, rect

    return building(flat(), site={"outdoor_spaces": [{"id": "os_1", "kind": "balcony", "level_id": "L0",
                                                      "polygon": rect(9.9 - width, 6.1, 9.9, 7.4)}]})


def _inferred_doors(b):
    ids = B.IdCounter()
    return [o for o in CP.infer_level(b, "L0", {}, dict(CP.DEFAULT_SIZES), "defaults", ids.next, None) if o["type"] == "door"]


def test_a_notch_balcony_with_a_short_face_gets_a_balcony_door_from_its_room(monkeypatch):
    width = 1.3                                                           # a face of 1.3 m: 0.7 m free with a window's 0.30 m ends
    monkeypatch.setattr(CP, "BALCONY_EDGE_M", CP.EDGE_M)                   # the old rule: no 0.90 m door fits
    assert _inferred_doors(_living_with_notch_balcony(width)) == []
    monkeypatch.undo()
    doors = _inferred_doors(_living_with_notch_balcony(width))
    assert len(doors) == 1 and doors[0]["inference"]["room_id"] == "r_L0_living" and doors[0]["width"] == pytest.approx(0.9)
    assert doors[0]["inferred"] is True and "balcony door" in json.dumps(doors[0])
    # the door keeps the named distance from the corner at both ends and is inside the face
    t = doors[0]["center"][0]
    assert 9.9 - width + CP.BALCONY_EDGE_M + 0.45 - 1e-6 <= t <= 9.9 - CP.BALCONY_EDGE_M - 0.45 + 1e-6
    # a face too short for a 0.90 m door between the named ends: still none
    assert _inferred_doors(_living_with_notch_balcony(1.0)) == []


def test_the_balcony_door_edge_is_one_value_in_the_defaults_the_builtin_and_the_module():
    yaml_levels, builtin, reading_keys = _levels_block()
    k = "balcony_door_edge_m"
    assert yaml_levels[k] == builtin[k] and k in reading_keys
    assert CP.BALCONY_EDGE_M == builtin[k] < CP.EDGE_M


# ------------------------------------------------------------------------------ a balcony that cannot be closed stays inside the slab
def test_a_rectangle_in_an_inner_corner_never_hangs_past_the_slab_and_an_l_corner_stays_whole():
    # a small L (wings 6 x 2 and 2 x 6): the label far from the corner makes a 5 x 5 rectangle that would run 1 m past both wings
    small = box(0, 0, 6, 2).union(box(0, 0, 2, 6))
    ring = [list(p) for p in small.exterior.coords][:-1]
    free = OD.rectangle_space((4.5, 4.5), ring, 25.0)                      # a veranda on the ground may run past the wings: not cut
    assert free is not None and "slab_clip" not in free and free["area_m2"] == pytest.approx(25.0, abs=0.05)
    rect = OD.rectangle_space((4.5, 4.5), ring, 25.0, clip_to_slab=True)   # a balcony is a slab hung on the facade: cut
    assert rect is not None and rect["method"] == "rectangle in the inner corner" and rect["slab_clip"]["from_m2"] == pytest.approx(25.0, abs=0.05)
    x0, y0, x1, y1 = Polygon(rect["polygon"]).bounds
    tol = OD.SPACE["slab_box_tol_m"]
    assert x1 <= 6 + tol + 1e-6 and y1 <= 6 + tol + 1e-6, (x1, y1)
    assert rect["slab_clip"]["to_m2"] == pytest.approx(rect["area_m2"], abs=0.01) and "past the slab" in rect["reason"]
    # a big L: the inner-corner rectangle fits the bounding box and is not touched (the veranda of an L-shaped house)
    big = box(0, 0, 14, 4).union(box(0, 0, 4, 14))
    ok = OD.rectangle_space((6.5, 6.5), [list(p) for p in big.exterior.coords][:-1], 22.8, clip_to_slab=True)
    assert ok is not None and ok["method"] == "rectangle in the inner corner" and "slab_clip" not in ok
    assert ok["area_m2"] == pytest.approx(22.8, abs=0.1)
    # the level model passes the kind: a balcony label is cut, a veranda label is not
    for word, cut in (("BALKON", True), ("VERANDA", False)):
        area = {"id": "sa_x", "label": word, "label_raw": word, "polygon": None, "anchor": (4.5, 4.5), "level_id": "L0",
                "stated_area_m2": 25.0, "area_text": "25 m2"}
        out = OD.outdoor_spaces({"site": {"areas": [area]}, "levels": [], "walls": [], "rooms": [], "furniture": []},
                                [{"id": "L0", "elevation": 0.0, "order": 0}], {"L0": ring}, [], [], lambda x, y: 0.0, [], [])
        assert len(out) == 1 and bool(out[0].get("outline", {}).get("slab_clip")) is cut, word


def test_the_slab_box_tolerance_is_one_value_in_the_defaults_the_builtin_and_the_module():
    yaml_levels, builtin, reading_keys = _levels_block()
    k = "slab_box_tol_m"
    assert yaml_levels[k] == builtin[k] and k in reading_keys and OD.SPACE[k] == builtin[k]


# ------------------------------------------------------------------------------ review pass 1, finding 2: a `differs` area is a conflict
def _level_model_with_outline(stated, drawn):
    """A box building with one balcony label whose outline the reading closed by an outer line of ``drawn`` m2 against ``stated`` m2."""
    from wenart.levels import model as M
    from test_outdoor_spaces_20261026 import _area, _box_building

    b = _box_building()
    poly = [[3.0, -0.1 - drawn / 2.0], [5.0, -0.1 - drawn / 2.0], [5.0, -0.1], [3.0, -0.1]]       # 2 m along the south face
    off = abs(drawn - stated) / stated
    check = "confirmed" if off <= OD.SPACE["outer_line_area_tol"] else "differs"
    rec = {"polygon": poly, "area_m2": drawn, "stated_m2": stated, "off": round(off, 4), "layers": ["WALL"], "entities": ["LINE:e"],
           "bridges": [], "pass": "outer_line", "method": "strokes", "reason": "closed by the drawn outer line (test)", "inferred": True,
           "outer_line": {"edge_ids": ["LINE:e"], "from_wall_strokes": ["LINE:e"], "facade_m": 2.0, "area_check": check, "stated_m2": stated,
                          "area_m2": drawn, "off": round(off, 4), "gap_m": 0.0, "crop_box_m": [2.0, -3.0, 6.0, 1.0], "inferred": True,
                          "reason": "closed by the drawn outer line (test)"}}
    area = dict(_area("BALKON", (4.0, -0.8), texts=(f"{stated:.2f} m²".replace(".", ","),)), outline_inferred=rec, stated_area_m2=stated,
                area_text=f"{stated:.2f} m2")
    b["site"]["areas"] = [area]
    return M.infer_levels(b)


def test_a_region_that_differs_from_the_written_area_is_a_conflict_with_its_resolution():
    n = _level_model_with_outline(stated=4.27, drawn=3.20)
    spaces = n["site"]["outdoor_spaces"]
    assert len(spaces) == 1 and spaces[0]["outline"]["outer_line"]["area_check"] == "differs"
    got = [c for c in n["level_inference"]["conflicts"] if c["kind"] == "area_label_vs_computed"]
    assert len(got) == 1 and got[0]["element_ids"] == [spaces[0]["id"]]
    text = got[0]["description"]
    assert "4.27 m²" in text and "3.20 m²" in text and "25 % off" in text and "crop box" in text
    assert got[0]["resolution"] == "kept the drawn outline (geometry > text)"
    # a region within the tolerance, or one with no written area, is no conflict
    ok = _level_model_with_outline(stated=3.30, drawn=3.20)["level_inference"]["conflicts"]
    assert not [c for c in ok if c["kind"] == "area_label_vs_computed"]
    rec = OD.read_outline(label(), [], facade_with_notch(), outer_lines())
    assert rec["outer_line"]["area_check"] == "no_written_area" and OD.outer_line_conflicts([{"id": "os_x", "outline": rec}]) == []


def test_the_conflict_kind_is_one_the_schema_knows_and_the_record_carries_the_drawn_area():
    assert '"area_label_vs_computed"' in (ROOT / "wenart" / "schema" / "building.schema.json").read_text(encoding="utf-8")
    good = OD.read_outline(label("BALKON 4 m2"), [], facade_with_notch(), outer_lines())["outer_line"]
    assert good["area_m2"] == pytest.approx(4.0, abs=0.05) and not CT.check_outer_line(good, "t")
    assert CT.check_outer_line(dict(good, area_m2=0), "t") and not CT.check_outer_line({k: v for k, v in good.items() if k != "area_m2"}, "t")


# ------------------------------------------------------------------------------ review pass 1, finding 3: RC14 and a dead-end balcony door
def _flat_with_balcony(second_room_door=False, elevated=True):
    """A flat of two rooms with NO door between them; the living room's only door opens onto a balcony on its east wall."""
    from test_sense_rules_20261112 import building, flat

    lv, walls, rooms, ops = flat()
    ops = [{"id": "d_bal", "type": "door", "level_id": "L0", "wall_id": "w_L0_2", "center": [10.0, 3.0], "width": 0.9}]
    doors = ["d_bal"]
    if second_room_door:                          # the bedroom's door onto the same (wrapped) balcony, on the south wall
        ops.append({"id": "d_bal_2", "type": "door", "level_id": "L0", "wall_id": "w_L0_1", "center": [2.5, 0.0], "width": 0.9})
        doors.append("d_bal_2")
    space = {"id": "os_1", "kind": "balcony", "level_id": "L0", "polygon": rect_poly(10.1, 2.0, 12.0, 4.0), "doors": doors,
             "elevated": elevated}
    return building((lv, walls, rooms, ops), site={"outdoor_spaces": [space]})


def rect_poly(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _cannot_be_entered(b):
    from wenart.reading_check import sense as SN

    return sorted(f["element_ids"][0] for f in SN.circulation(b) if "cannot be entered" in f["message"])


def test_a_door_onto_a_balcony_no_other_door_reaches_is_no_way_into_the_room():
    from wenart.reading_check import sense as SN

    b = _flat_with_balcony()
    assert SN.dead_end_doors(b, "L0") == {"d_bal"}
    assert _cannot_be_entered(b) == ["r_L0_living", "r_L0_oda"], "the living room is not entered through its balcony"
    access = SN.room_access(b, "L0")[0]
    assert access["r_L0_living"] == ["d_bal"], "the plain opening list still names the door"
    assert SN.room_access(b, "L0", ways_in=True)[0]["r_L0_living"] == []
    room = next(r for r in b["rooms"] if r["id"] == "r_L0_living")
    assert SN.room_needs_door(room, b["levels"][0], SN.room_access(b, "L0", ways_in=True)[0], [])
    assert not SN.room_needs_door(room, b["levels"][0], access, [])


def test_a_balcony_door_still_counts_where_the_space_is_not_a_dead_end():
    from wenart.reading_check import sense as SN

    ground = _flat_with_balcony(elevated=False)                   # a terrace reached from the garden: its door is a way in
    assert SN.dead_end_doors(ground, "L0") == set() and "r_L0_living" not in _cannot_be_entered(ground)
    shared = _flat_with_balcony(second_room_door=True)            # two rooms open onto the same balcony: it joins them
    assert SN.dead_end_doors(shared, "L0") == set() and "r_L0_living" not in _cannot_be_entered(shared)
    # a normal interior door is untouched by the rule
    from test_sense_rules_20261112 import building, flat

    assert _cannot_be_entered(building(flat())) == []


def test_a_clip_that_takes_the_whole_inner_corner_rectangle_falls_back_to_the_facade_rectangle(monkeypatch):
    """Review S3 pass 1, finding 6: the reason was "no drawn outline and no facade within 8 m" although a facade is there."""
    outline = [(0.0, 0.0), (10.0, 0.0), (10.0, 6.0), (6.0, 6.0), (6.0, 8.0), (0.0, 8.0)]                      # an L: the missing quadrant is NE
    whole = OD.rectangle_space((8.0, 7.0), outline, None, clip_to_slab=True)
    assert whole is not None and whole["method"] == "rectangle in the inner corner"
    monkeypatch.setitem(OD.SPACE, "slab_box_tol_m", -50.0)                # a box that is nothing: the clip takes everything
    got = OD.rectangle_space((8.0, 7.0), outline, None, clip_to_slab=True)
    assert got is not None and got["method"] == "rectangle against the facade" and got["area_m2"] > 0


def test_the_circulation_message_names_the_dead_end_door_and_the_space():
    """Review S3 pass 2, finding 1: a room that has a door, onto a balcony no other room reaches, is not told it has no door."""
    from wenart.reading_check import sense as SN

    msgs = {f["element_ids"][0]: f["message"] for f in SN.circulation(_flat_with_balcony()) if "cannot be entered" in f["message"]}
    assert "its only door(s) d_bal open onto os_1 that no other room reaches: it cannot be entered from the flat" in msgs["r_L0_living"]
    assert "has no door" not in msgs["r_L0_living"]
    assert "has no door, opening or open side read: it cannot be entered" in msgs["r_L0_oda"], "a room with no door keeps the plain message"


# ------------------------------------------------------------------------------ review pass 2, finding B: Blender's Python has no jsonschema
def test_the_door_from_twin_rule_and_its_imports_run_without_jsonschema():
    """The pod run 20261213-094121: "completion r5_door_from_twin could not run: ModuleNotFoundError: No module named 'jsonschema'"
    (Blender's Python has none; ``reading_check.sense`` imported ``wenart.building``, which imported it at the top)."""
    import subprocess

    code = (
        "import sys, json, logging\n"
        "sys.modules['jsonschema'] = None                      # as in Blender's Python: an import raises\n"
        f"sys.path[:0] = [{str(ROOT)!r}, {str(ROOT / 'tests')!r}]\n"
        "logging.basicConfig(level=logging.WARNING)\n"
        "from wenart import building as B\n"
        "from wenart.reading_check import sense as SN\n"
        "from wenart.blender.complete import doors as DO\n"
        "from test_roundS3_balcony_notch_20261213 import _flat_with_balcony\n"
        "b = _flat_with_balcony()\n"
        "assert B.validation_errors(b) == [], 'no schema check without the module'\n"
        "assert any('cannot be entered' in f['message'] for f in SN.circulation(b))\n"
        "from wenart.blender import complete as C\n"
        "assert isinstance(DO.complete(b, C.params()), list)\n"
        "print('OK')\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=300)
    assert "OK" in r.stdout, r.stderr[-1500:]
    assert "jsonschema is not installed" in r.stderr, "the skipped validation is logged"
