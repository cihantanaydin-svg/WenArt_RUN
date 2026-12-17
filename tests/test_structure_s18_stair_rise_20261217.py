"""Structure round S18 (17 Dec 2026, diagnosis D21 rows 26-3 and R3 / R6): a stair's rise comes from the drawn evidence before the storey height.

The case (real26): the two street entrances are flights of 7 numbered steps from the street grade (-0.55) to the ground floor (+0.60), 1.15 m,
risers 0.164 m. The reader took them for storey stairs to the first floor (7 risers of 0.489 m, built 3.165 m tall into the slab, two critical
RC17 findings, "fix before a pod run"). Held here, on pieces and levels drawn for the purpose and on the stored reading of real26:

(a) 7 treads from the grade mark to the floor: ``steps`` of 0.164 m from the marks, never a storey stair, its slab records and ``stair_blocked`` gone;
(b) a stair with no marks and 17 treads is a storey stair, its rise the storey height, ``inferred`` (the treads agree);
(c) a stair with a mark at each end that matches a storey is a storey stair, ``from_documents`` (not inferred);
(d) a flight in a room with one odd mark stays a storey stair (the marks are not both ends); a flight of a whole storey that ends on its floor from below
    is the stair of the storey below, not steps;
(e) the marks of another storey stand over the same place in the plan and are not the flight's;
(f) the thresholds are the ``stair_rise:`` block of wenart/defaults.yaml and ``PARAMS_BUILTIN``, and the code reads the value.
Words of no project, layer, block or language are in the code under test."""
from __future__ import annotations

import copy
import gzip
import json
from pathlib import Path

import pytest

from wenart.levels import stair_rise as SR

ROOT = Path(__file__).resolve().parents[1]


def _piece(pid="f_L0_007", level="L0", x=9.18, y0=11.46, y1=12.98, lines=7, room=None):
    return {"id": pid, "level_id": level, "room_id": room, "type": "stair",
            "footprint": {"center": [x, (y0 + y1) / 2], "size": [1.2, y1 - y0], "rotation_deg": 0.0},
            "stair": {"flights": [{"start": [x, y0], "end": [x, y1], "width": 1.2, "lines": lines, "spacing": 0.25}],
                      "direction": [0.0, 1.0], "steps_drawn": lines}}


def _levels():
    return [{"id": "L0", "elevation": 0.0}, {"id": "L1", "elevation": 3.42}]


def _mark(mid, x, y, z, kind="floor", level="L0"):
    return {"id": mid, "kind": kind, "point": [x, y], "z": z, "level_id": level}


def _room(level="L0", at=(0.0, 0.0), size=(20.0, 12.0)):
    x, y = at
    return {"id": "r", "level_id": level, "polygon": [[x, y], [x + size[0], y], [x + size[0], y + size[1]], [x, y + size[1]]]}


def _rec(piece, marks, rooms=(), levels=None):
    levels = levels or _levels()
    return SR.rise_record(piece, levels[0], levels, list(marks), list(rooms))


# --------------------------------------------------------------------------------------------------------------------- (a) steps
def test_seven_treads_from_the_grade_mark_to_the_floor_are_steps_not_a_storey_stair():
    marks = [_mark("g", 9.2, 11.0, -1.15, "ground_finished"), _mark("f", 8.9, 13.7, 0.0)]
    rec = _rec(_piece(), marks, [_room(at=(0.0, 13.0), size=(20.0, 8.0))])
    assert rec["kind"] == "steps" and rec["rise_source"] == "marks" and rec["inferred"] is False
    assert rec["rise_m"] == pytest.approx(1.15) and rec["risers"] == 7 and rec["riser_m"] == pytest.approx(0.1643, abs=1e-3)
    assert rec["low"]["z"] == pytest.approx(-1.15) and rec["high"]["z"] == pytest.approx(0.0) and rec["evidence"] == ["g", "f"]
    assert rec["storey_m"] == pytest.approx(3.42)


def test_the_grade_mark_alone_and_the_floor_it_stands_on_give_the_same_steps():
    rec = _rec(_piece(), [_mark("g", 9.2, 11.0, -1.15, "ground_finished")], [_room(at=(0.0, 13.0), size=(20.0, 8.0))])
    assert rec["kind"] == "steps" and rec["rise_m"] == pytest.approx(1.15) and rec["risers"] == 7
    assert rec["inferred"] is True                                    # one end is the floor it stands on, not a mark


def test_steps_are_built_from_their_own_lower_end():
    f = _piece()
    f["stair"]["rise"] = _rec(f, [_mark("g", 9.2, 11.0, -1.15, "ground_finished")], [_room(at=(0.0, 13.0), size=(20.0, 8.0))])
    assert SR.is_steps(f) and SR.steps_risers(f) == 7 and SR.steps_rise(f) == pytest.approx(1.15)
    assert SR.steps_base_offset(f) == pytest.approx(-1.15)
    g = _piece()
    assert not SR.is_steps(g) and SR.steps_rise(g) is None and SR.steps_base_offset(g) == 0.0


def test_numbered_treads_in_the_open_with_no_mark_are_steps_at_a_normal_riser():
    rec = _rec(_piece(), [], [_room(at=(0.0, 13.0), size=(20.0, 8.0))])
    assert rec["kind"] == "steps" and rec["rise_source"] == "treads" and rec["inferred"] is True
    assert rec["risers"] == 7 and rec["rise_m"] == pytest.approx(7 * 0.17) and rec["high"]["z"] == pytest.approx(0.0)


def test_a_flight_in_a_room_with_no_mark_is_never_called_steps_by_its_treads_alone():
    rec = _rec(_piece(), [], [_room(at=(0.0, 0.0), size=(20.0, 20.0))])          # the room holds the flight
    assert rec["kind"] == "storey" and rec["rise_source"] == "storey_height"


# --------------------------------------------------------------------------------------------------------------------- (b) storey
def test_a_stair_with_no_marks_and_17_treads_is_a_storey_stair_from_the_storey_height_inferred():
    f = _piece(lines=17, y0=2.0, y1=6.2, room="r")
    rec = _rec(f, [], [_room()])
    assert rec["kind"] == "storey" and rec["rise_source"] == "storey_height" and rec["inferred"] is True
    assert rec["rise_m"] == pytest.approx(3.42) and rec["risers"] is None
    assert "17 numbered treads agree" in rec["reason"] and rec["evidence"] == []


def test_a_stair_with_a_mark_at_each_end_matching_a_storey_is_a_storey_stair_from_documents():
    f = _piece(lines=17, y0=2.0, y1=6.2, room="r")
    marks = [_mark("a", 9.2, 1.8, 0.0), _mark("b", 9.2, 6.4, 3.42)]
    rec = _rec(f, marks, [_room()])
    assert rec["kind"] == "storey" and rec["rise_source"] == "marks" and rec["inferred"] is False
    assert rec["rise_m"] == pytest.approx(3.42) and rec["evidence"] == ["a", "b"]


# --------------------------------------------------------------------------------------------------------------------- (d) (e) the limits
def test_marks_that_are_not_both_ends_of_a_flight_in_a_room_leave_it_a_storey_stair():
    f = _piece(lines=17, y0=2.0, y1=6.2, room="r")
    rec = _rec(f, [_mark("a", 9.2, 6.4, 1.5)], [_room()])                         # one odd mark, a half landing
    assert rec["kind"] == "storey" and rec["rise_source"] == "marks"


def test_a_whole_storey_flight_in_the_open_that_ends_on_its_floor_from_below_is_not_steps():
    rec = _rec(_piece(lines=19), [_mark("g", 9.2, 11.0, -3.2, "ground_finished")], [_room(at=(0.0, 13.0), size=(20.0, 8.0))])
    assert rec["kind"] == "storey" and rec["rise_m"] == pytest.approx(3.2)


def test_the_marks_of_another_storey_are_not_the_flights():
    marks = [_mark("g", 9.2, 11.0, -1.15, "ground_finished", level="L-1")]
    rec = _rec(_piece(), marks, [_room(at=(0.0, 13.0), size=(20.0, 8.0))])
    assert rec["rise_source"] != "marks"


def test_a_short_run_the_symbol_rule_read_is_steps_at_the_default_riser():
    f = _piece(lines=3, room="r")
    f["stair"]["short_steps"] = 3
    rec = _rec(f, [], [_room(at=(0.0, 0.0), size=(20.0, 20.0))])
    assert rec["kind"] == "steps" and rec["risers"] == 3 and rec["rise_m"] == pytest.approx(0.51)
    f["stair"]["rise"] = rec
    assert SR.steps_risers(f) == 3 and SR.steps_rise(f) == pytest.approx(0.51)


# --------------------------------------------------------------------------------------------------------------------- annotate
def test_annotate_settles_the_slab_records_of_a_flight_of_steps():
    f = _piece()
    f["stair_blocked"] = {"level_above": "L1", "closed_rooms": ["x"], "reason": "does not stack"}
    other = _piece("f_other", x=3.0)
    b = {"furniture": [f, other], "rooms": [_room(at=(0.0, 13.0), size=(20.0, 8.0)), _room(at=(0.0, 11.0), size=(6.0, 3.0))], "level_marks": [],
         "slabs": [{"id": "sl_L1", "above_level_id": "L1", "below_level_id": "L0",
                    "openings": [{"id": "sv1", "kind": "stair_void", "furniture_id": "f_L0_007"},
                                 {"id": "sv2", "kind": "stair_void", "furniture_id": "f_other"}],
                    "stairs_not_stacked": [{"stair": "f_L0_007"}]}]}
    marks = [_mark("g", 9.2, 11.0, -1.15, "ground_finished")]
    rows = SR.annotate(b, _levels(), marks)
    assert [r["id"] for r in rows] == ["f_L0_007"] and rows[0]["changed"] is True
    assert "stair_blocked" not in f and [o["id"] for o in b["slabs"][0]["openings"]] == ["sv2"]
    assert "stairs_not_stacked" not in b["slabs"][0]
    assert SR.rise_of(f)["kind"] == "steps" and SR.rise_of(other)["kind"] == "storey"
    assert SR.annotate(b, _levels(), marks)[0]["changed"] is False                # a second run changes nothing


# --------------------------------------------------------------------------------------------------------------------- the stored reading
@pytest.fixture(scope="module")
def real26_levels():
    path = ROOT / "results" / "readings" / "real26.json.gz"
    if not path.is_file():
        pytest.skip("no stored reading of real26")
    from wenart.levels import model as M

    return M.infer_levels(json.load(gzip.open(path, "rt", encoding="utf-8")))


def test_real26_two_entrance_flights_are_steps_of_a_normal_riser_and_not_blocked(real26_levels):
    b = real26_levels
    steps = {f["id"]: SR.rise_of(f) for f in b["furniture"] if f.get("type") == "stair" and SR.is_steps(f)}
    assert set(steps) == {"f_L0_007", "f_L0_008"}
    assert steps["f_L0_008"]["rise_m"] == pytest.approx(1.15) and steps["f_L0_008"]["riser_m"] == pytest.approx(0.164, abs=1e-3)
    assert steps["f_L0_007"]["rise_m"] == pytest.approx(1.20) and steps["f_L0_007"]["risers"] == 7
    assert not any(f.get("stair_blocked") for f in b["furniture"])
    assert not any(s.get("stairs_not_stacked") for s in b["slabs"])
    ids = {r["stair"] for r in b["level_inference"]["stair_rise"]}
    assert ids == {"f_L0_007", "f_L0_008"}
    for f in b["furniture"]:
        if f["id"] in ids:
            assert f["adjusted_by_ai"]["rule"] == SR.RULE and f["adjusted_by_ai"]["reason"]
    others = [f for f in b["furniture"] if f.get("type") == "stair" and f["id"] not in ids]
    assert others and all(SR.rise_of(f)["kind"] == "storey" for f in others)


# --------------------------------------------------------------------------------------------------------------------- (f) thresholds
def test_the_stair_rise_defaults_are_the_builtin_values():
    import yaml

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["stair_rise"] == SR.PARAMS_BUILTIN


def test_the_code_reads_the_steps_share_from_the_defaults_file(tmp_path, monkeypatch):
    import yaml
    from wenart import brief

    marks = [_mark("g", 9.2, 11.0, -1.15, "ground_finished"), _mark("f", 8.9, 13.7, 0.0)]
    inside = [_room(at=(0.0, 0.0), size=(20.0, 20.0))]                      # a flight in a room: steps only on its two marks
    assert _rec(_piece(room="r"), marks, inside)["kind"] == "steps"
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    data["stair_rise"]["steps_share"] = 0.2                                  # 1.15 m is over a fifth of the 3.42 m storey: not steps
    path = tmp_path / "defaults.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", path)
    assert SR.params()["steps_share"] == 0.2
    assert _rec(_piece(room="r"), marks, inside)["kind"] == "storey"


def test_the_mark_reach_is_read_too(tmp_path, monkeypatch):
    import yaml
    from wenart import brief

    marks = [_mark("g", 9.2, 11.0, -1.15, "ground_finished")]               # 0.46 m from the foot
    rooms = [_room(at=(0.0, 13.0), size=(20.0, 8.0))]
    assert _rec(_piece(), marks, rooms)["rise_source"] == "marks"
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    data["stair_rise"]["mark_reach_m"] = 0.1
    path = tmp_path / "defaults.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", path)
    assert _rec(_piece(), marks, rooms)["rise_source"] == "treads"          # no mark in reach: the numbered treads


# --------------------------------------------------------------------------------------------------------------------- the contract
def test_the_stair_rise_record_of_the_stored_reading_keeps_its_contract(real26_levels):
    from wenart.schema import contracts as K

    assert K.check_stair_rise(real26_levels) == []
    assert not [p for p in K.check_building(real26_levels) if "stair" in p and "rise" in p]


def test_a_broken_stair_rise_record_is_named(real26_levels):
    from wenart.schema import contracts as K

    b = copy.deepcopy(real26_levels)
    f = next(x for x in b["furniture"] if x["id"] == "f_L0_008")
    rec = f["stair"]["rise"]
    rec["risers"], rec["rise_source"], rec["evidence"] = 0, "guess", ["no_such_mark"]
    f2 = next(x for x in b["furniture"] if x["id"] == "f_L0_007")
    f2["stair"]["rise"]["entrance"]["door_id"] = "d_L0_001"          # a door whose entrance does not take this flight
    g = next(x for x in b["furniture"] if x["id"] == "f_L0_006")
    g["stair"]["rise"].update(risers=17, inferred=False, rise_source="storey_height")
    problems = " | ".join(K.check_stair_rise(b))
    for needle in ("risers (an integer of 1 or more)", "rise_source 'guess'", "no_such_mark", "does not take this flight",
                   "a storey stair has no risers", "inferred, not from documents"):
        assert needle in problems, needle


# --------------------------------------------------------------------------------------------------------- review pass 1, R1
def _rec_with(piece, marks, rooms, stairs):
    levels = _levels()
    return SR.rise_record(piece, levels[0], levels, list(marks), list(rooms), stairs)


def test_r1_a_flight_with_tread_lines_and_no_numbers_is_no_steps_by_its_lines_alone():
    f = _piece(lines=8)
    f["stair"].pop("steps_drawn")                                   # eight lines to the plan's cut, no numbered tread
    rec = _rec(f, [], [])                                           # no room around it
    assert rec["kind"] == "storey" and rec["numbered_treads"] is None and rec["drawn_lines"] == 8
    assert _rec(_piece(lines=8), [], [])["kind"] == "steps"         # the same flight with its 8 treads numbered (the old rule's case)


def test_r1_a_flight_is_never_steps_when_the_plan_above_draws_a_stair_over_it_except_with_a_mark_at_each_end():
    f = _piece(lines=8)
    up = _piece(pid="f_L1_001", level="L1", lines=17)
    assert _rec_with(f, [], [], [f, up])["kind"] == "storey"
    assert _rec_with(f, [], [], [f, up])["stair_above"] == "f_L1_001"
    far = _piece(pid="f_L1_002", level="L1", x=30.0, lines=17)       # a stair of the plan above elsewhere: no bearing
    assert _rec_with(f, [], [], [f, far])["kind"] == "steps"
    marks = [_mark("g", 9.2, 11.0, -1.15, "ground_finished"), _mark("f", 8.9, 13.7, 0.0)]
    assert _rec_with(_piece(), marks, [], [_piece(), up])["kind"] == "storey"      # review pass 2: two marks make steps only when no stair stands above
    assert _rec_with(_piece(), marks, [], [_piece()])["kind"] == "steps"            # both ends drawn and nothing above: the marks say so


def test_r1_annotate_keeps_the_slab_void_of_a_stair_the_plan_above_draws():
    b = {"furniture": [_piece(lines=8), _piece(pid="f_L1_001", level="L1", lines=17)], "rooms": [], "slabs": [
        {"id": "sl_L1", "above_level_id": "L1", "openings": [{"furniture_id": "f_L0_007"}], "stairs_not_stacked": []}]}
    from wenart.levels import stair_rise as S

    assert S.annotate(b, _levels() + [], []) == []
    assert b["slabs"][0]["openings"] == [{"furniture_id": "f_L0_007"}]


def test_r1_the_share_is_a_named_value_read_by_the_code(tmp_path, monkeypatch):
    import yaml
    from wenart import brief

    f, up = _piece(lines=8), _piece(pid="f_L1_001", level="L1", lines=17)
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["stair_rise"]["above_share"] == SR.PARAMS_BUILTIN["above_share"]
    data["stair_rise"]["above_share"] = 1.5                          # no footprint shares that much
    path = tmp_path / "defaults.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", path)
    assert _rec_with(f, [], [], [f, up])["kind"] == "steps"


def test_m3_the_door_and_tread_tolerances_are_named_values_the_code_reads(tmp_path, monkeypatch):
    import yaml
    from wenart import brief

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    for k in ("door_back_m", "tread_agree_tol_m", "riser_slack_m"):
        assert data["stair_rise"][k] == SR.PARAMS_BUILTIN[k]
    b = {"furniture": [_piece()]}
    b["furniture"][0]["stair"]["rise"] = {"kind": "steps"}
    # the flight's upper end (y 12.98) lies 0.1 m behind a door face at y 13.08 (outward +y): inside door_back_m 0.2, 0.3 m behind one at 13.28: outside
    assert SR.flight_at_door(b, "L0", (9.18, 13.08), (0.0, 1.0), SR.params()) is not None
    assert SR.flight_at_door(b, "L0", (9.18, 13.28), (0.0, 1.0), SR.params()) is None
    data["stair_rise"]["door_back_m"] = 0.0
    path = tmp_path / "defaults.yaml"
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", path)
    assert SR.params()["door_back_m"] == 0.0
    assert SR.flight_at_door(b, "L0", (9.18, 13.08), (0.0, 1.0)) is None               # the code reads the value


def test_m4_an_existing_label_is_kept_and_the_steps_change_is_added_with_the_previous_kind():
    from wenart.levels import model as M

    f = _piece()
    f["adjusted_by_ai"] = {"by": "code", "rule": "other_rule", "reason": "an earlier change", "changed": {"size": [1, 2]}}
    b = {"furniture": [f], "rooms": [], "slabs": [{"id": "sl_L1", "above_level_id": "L1", "openings": [{"furniture_id": "f_L0_007"}]}],
         "levels": _levels(), "level_marks": [_mark("g", 9.2, 11.0, -1.15, "ground_finished"), _mark("f", 8.9, 13.7, 0.0)]}
    f["stair"]["rise"] = {"kind": "storey"}                                     # it was read as a storey stair
    silent = SR.annotate(b, _levels(), b["level_marks"])
    assert silent and silent[0]["retired"]["openings"] == ["sl_L1"]
    inferred, warnings, record = [], [], {}
    new = M._stair_rises(b, b["level_marks"], (inferred, warnings, record), {"f_L0_007"})
    label = f["adjusted_by_ai"]
    assert label["rule"] == "other_rule" and label["changed"]["size"] == [1, 2]
    assert label["changed"]["stair_rise"]["kind"] == ["storey", "steps"] and label["changed"]["stair_rise"]["retired"]["openings"] == ["sl_L1"]
    assert label["previous"][0]["reason"] == "an earlier change" and warnings


def test_pass2_r1_a_stairwell_flight_with_a_half_landing_mark_and_the_stair_above_keeps_its_void():
    s = _piece(lines=9, y0=2.0, y1=4.4, room="r")
    up = _piece("f_L1_007", "L1", y0=2.0, y1=4.4, lines=10)
    marks = [_mark("a", 9.2, 1.8, 0.0), _mark("b", 9.2, 4.6, 1.71)]                # the foot at 0.00, a half-landing at +1.71
    b = {"furniture": [s, up], "rooms": [_room()], "slabs": [{"id": "sl", "openings": [{"id": "v", "furniture_id": s["id"]}]}]}
    SR.annotate(b, _levels(), marks)
    assert SR.rise_of(s)["kind"] == "storey" and b["slabs"][0]["openings"]
    b2 = {"furniture": [_piece(lines=9, y0=2.0, y1=4.4, room="r")], "rooms": [_room()], "slabs": []}
    SR.annotate(b2, _levels(), marks)
    assert SR.rise_of(b2["furniture"][0])["kind"] == "steps"                        # nothing above: the two marks still say steps
