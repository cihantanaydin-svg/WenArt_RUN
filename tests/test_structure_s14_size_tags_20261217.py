"""Structure round S14 (17 Dec 2026): window sizes from the stacked size tags beside a mark, their binding, the conflicts, the
elevation match, the reading agent's questions and the build (real13: 1 of 33 plain windows had its tag size).

Every plan here is generated: a south wall with windows and a west wall with a bay, tags written as two numbers one over the
other, a circled mark beside them (rotated by 90 degrees along the side wall). CPU only."""
from __future__ import annotations

import copy

import pytest

from wenart.ingest import size_tag_stacks as SS
from wenart.ingest import tag_binding as TBN
from wenart.schema import contracts as K


def _t(text, x, y, h=0.1, rot=0.0, layer="yazi", ent=None):
    return {"text": text, "x": x, "y": y, "height": h, "rotation": rot, "layer": layer, "entity": ent or f"T{text}@{x:.2f},{y:.2f}"}


def _wall(i, a, b, t=0.3):
    return {"id": i, "level_id": "L0", "start": list(a), "end": list(b), "thickness": t, "height": 2.8, "exterior": True}


def _win(i, wall, c, w, **kw):
    o = {"id": i, "level_id": "L0", "type": "window", "wall_id": wall, "center": list(c), "width": w, "height": 1.2,
         "sill_height": 0.9, "assumed": ["height", "sill_height"], "status": "verified",
         "evidence": [{"file": "p.dwg", "method": "vector", "confidence": 0.9}]}
    o.update(kw)
    return o


def _building(openings, extra_walls=()):
    return {"levels": [{"id": "L0", "elevation": 0.0, "order": 0}], "site": {"outdoor_spaces": []}, "rooms": [],
            "walls": [_wall("w_s", (0.0, 0.0), (12.0, 0.0)), _wall("w_w", (0.0, 0.0), (0.0, 10.0)),
                      _wall("w_n", (0.0, 10.0), (12.0, 10.0)), _wall("w_e", (12.0, 0.0), (12.0, 10.0)), *extra_walls],
            "openings": openings, "symbols": []}


def _stack(w, h, x, y, mark=None, rot=0.0, hh=0.1):
    """The tag as a plan writes it: the width over the height (in the text's own frame), a mark beside them."""
    import math
    r = math.radians(rot)
    ux, uy, nx, ny = math.cos(r), math.sin(r), -math.sin(r), math.cos(r)
    out = [_t(str(w), x + nx * hh * 0.8, y + ny * hh * 0.8, hh, rot), _t(str(h), x - nx * hh * 0.8, y - ny * hh * 0.8, hh, rot)]
    if mark:
        out.append(_t(mark, x + ux * hh * 2.2 - nx * 0.0, y + uy * hh * 2.2, hh * 1.3, rot))
    return out


# ------------------------------------------------------------------------------------------------------ the stacks
def test_two_numbers_one_over_the_other_with_a_mark_are_one_tag():
    got = SS.stacked_tags(_stack(120, 150, 2.0, -0.5, "P2"))
    assert len(got) == 1 and got[0]["text"] == "P2 120/150" and (got[0]["w_cm"], got[0]["h_cm"]) == (120, 150)


def test_a_stack_written_along_a_side_wall_reads_the_same_in_its_own_frame():
    got = SS.stacked_tags(_stack(355, 270, -0.5, 5.0, "P4", rot=90.0))
    assert len(got) == 1 and (got[0]["w_cm"], got[0]["h_cm"]) == (355, 270) and got[0]["text"] == "P4 355/270"
    flipped = SS.stacked_tags(_stack(355, 270, -0.5, 5.0, "P4", rot=270.0))
    assert flipped and (flipped[0]["w_cm"], flipped[0]["h_cm"]) == (355, 270)


def test_numbers_side_by_side_or_a_stair_step_pair_are_no_tag():
    assert SS.stacked_tags([_t("120", 0.0, 0.0), _t("150", 0.5, 0.0)]) == []
    assert SS.stacked_tags([_t("15", 0.0, 0.0), _t("16", 0.0, -0.15)]) == []
    assert SS.stacked_tags([_t("120", 0.0, 0.0, layer="olcu"), _t("150", 0.0, -0.15, layer="olcu")]) == []


def test_the_thresholds_match_defaults_yaml_and_are_read_through_params():
    import yaml
    from wenart.brief import DEFAULTS_PATH
    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["size_tags"]
    assert block == SS.BUILTIN and SS.params() == SS.BUILTIN


# ------------------------------------------------------------------------------------------------------- the binding
def test_stacked_tags_give_the_windows_their_height_and_sill():
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2), _win("w2", "w_s", (6.0, 0.0), 1.2)])
    texts = _stack(120, 150, 2.0, -0.45, "P2") + _stack(120, 150, 6.0, -0.45, "P2")
    TBN.bind(b, {"L0": texts})
    for o in b["openings"]:
        assert o["height"] == pytest.approx(1.5) and o["sill_height"] == pytest.approx(0.7)
        assert o["size_from_tag"]["text"] == "P2 120/150" and o["size_from_tag"]["rule"] == "size_tag_stack"
        assert "height" not in o["assumed"] and o["height_source"].startswith("size tag")
    rows = b["level_inference"]["size_tag_bindings"]
    assert [r["status"] for r in rows] == ["bound", "bound"] and K.check_size_tag_bindings(b) == []


def test_a_stack_along_a_side_wall_gives_a_glazed_bay_its_size():
    b = _building([_win("bay", "w_w", (0.0, 5.0), 3.55)])
    TBN.bind(b, {"L0": _stack(355, 270, -0.45, 5.0, "P4", rot=90.0)})
    o = b["openings"][0]
    assert o["height"] == pytest.approx(2.7) and o["sill_height"] == pytest.approx(0.0)
    assert o["width"] == pytest.approx(3.55) and o["size_from_tag"]["height"] == pytest.approx(2.7)


def test_a_tag_that_disagrees_with_the_drawn_gap_is_a_conflict_the_tag_wins_the_height_the_gap_the_width():
    b = _building([_win("bay", "w_w", (0.0, 5.0), 2.19)])
    seen = []
    TBN.bind(b, {"L0": _stack(355, 270, -0.45, 5.0, "P4", rot=90.0)}, conflict=lambda *a: seen.append(a))
    o = b["openings"][0]
    assert o["width"] == pytest.approx(2.19) and o["height"] == pytest.approx(2.7)
    assert seen and seen[0][0] == "size_tag_vs_gap" and seen[0][1] == ["bay"]
    row = b["level_inference"]["size_tag_bindings"][0]
    assert row["status"] == "width_conflict" and row["conflict"]["drawn_width"] == pytest.approx(2.19)
    assert o["size_from_tag"]["width_from"] == "gap" and K.check_size_tag_bindings(b) == []


def test_a_stack_that_labels_no_opening_is_a_notation_row_and_changes_nothing():
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2)])
    before = copy.deepcopy(b["openings"])
    TBN.bind(b, {"L0": _stack(120, 150, 8.0, 5.0, "P2")})        # in the middle of a room, far from every wall
    assert b["openings"] == before
    rows = b["level_inference"]["size_tag_bindings"]
    assert [r["status"] for r in rows] == ["no_opening"] and rows[0]["opening"] is None


def test_a_tag_between_two_windows_is_a_doubtful_binding_with_both_candidates():
    b = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (3.5, 0.0), 1.2)])
    TBN.bind(b, {"L0": _stack(120, 150, 2.75, -0.45, "P2")})
    rows = b["level_inference"]["size_tag_bindings"]
    assert len(rows) == 1 and rows[0]["status"] == "doubtful" and len(rows[0]["candidates"]) == 2
    assert rows[0]["margin"] is not None and rows[0]["margin"] < SS.params()["margin_low_m"]
    for o in b["openings"]:                                # review R7: a doubtful binding applies nothing and says so
        assert o["height"] == pytest.approx(1.2) and "height" in o["assumed"] and not o.get("height_source")
        assert not any(e.get("rule") == "size_tag_bound" for e in o["evidence"])
    chosen = next(o for o in b["openings"] if o["id"] == rows[0]["opening"])
    assert chosen["size_from_tag"]["doubtful"] is True and chosen["size_from_tag"]["applied"] == []
    assert K.check_size_tag_bindings(b) == []


def test_a_drawn_leader_line_binds_a_far_tag_to_the_window_it_points_at():
    from types import SimpleNamespace
    b = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (6.0, 0.0), 1.2)])
    # the tag stands 3 m out in front of the wall, nearer to nothing; the leader runs from it to window c
    texts = _stack(120, 150, 6.8, -2.0, "P2")
    seg = {"a": (6.6, -1.85), "b": (6.1, -0.1), "length": 1.8, "id": "L1", "layer": "yazi"}
    drawn = SimpleNamespace(segments=lambda poly: [seg])
    TBN.bind(b, {"L0": texts}, drawn_by_level={"L0": drawn})
    by_id = {o["id"]: o for o in b["openings"]}
    assert by_id["c"]["height"] == pytest.approx(1.5) and by_id["a"]["height"] == pytest.approx(1.2)
    row = b["level_inference"]["size_tag_bindings"][0]
    assert row["by"] == "leader" and row["leader"] == {"entity": "L1", "layer": "yazi"}
    assert by_id["c"]["size_from_tag"]["leader"]["entity"] == "L1"
    assert any(e.get("rule") == "size_tag_leader" and e["entity"] == "L1" for e in by_id["c"]["evidence"])


def test_a_leader_wins_over_the_nearest_opening_and_a_stroke_on_a_drawing_layer_is_no_leader():
    from types import SimpleNamespace
    b = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (3.5, 0.0), 1.2)])
    texts = _stack(120, 150, 2.4, -0.45, "P2")                 # nearer to a; the leader runs to c
    seg = {"a": (2.4, -0.5), "b": (3.4, -0.1), "length": 1.1, "id": "L1", "layer": "yazi"}
    TBN.bind(b, {"L0": texts}, drawn_by_level={"L0": SimpleNamespace(segments=lambda poly: [seg])})
    row = b["level_inference"]["size_tag_bindings"][0]
    assert row["opening"] == "c" and row["by"] == "leader" and len(row["candidates"]) == 2 and row["margin"] is not None
    # review pass 2, M4: the leader takes the tag past the nearer opening (negative margin): doubtful, nothing applied, asked
    assert row["margin"] < 0 and row["status"] == "doubtful" and b["openings"][1]["height"] == 1.2 and b["openings"][1]["size_from_tag"]["doubtful"]
    other = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (3.5, 0.0), 1.2)])
    wall_line = dict(seg, layer="duvar")                         # a stroke on a wall layer
    TBN.bind(other, {"L0": texts}, drawn_by_level={"L0": SimpleNamespace(segments=lambda poly: [wall_line])})
    assert other["level_inference"]["size_tag_bindings"][0]["by"] == "nearest"


def test_the_slash_between_a_tags_two_numbers_is_no_leader():
    from types import SimpleNamespace
    b = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (3.5, 0.0), 1.2)])
    texts = _stack(120, 150, 2.4, -0.45, "P2")
    slash = {"a": (2.35, -0.55), "b": (2.45, -0.35), "length": 0.22, "id": "L9", "layer": "yazi"}      # both ends at the tag
    TBN.bind(b, {"L0": texts}, drawn_by_level={"L0": SimpleNamespace(segments=lambda poly: [slash])})
    row = b["level_inference"]["size_tag_bindings"][0]
    assert row["by"] == "nearest" and "leader" not in row


# ------------------------------------------------------------------------------------------- the elevation match (C2)
from wenart.sheets import elevation_sizes as ES


def _elev(positions, side="south", bearing=90.0, walls=("w_s",)):
    return {"region_id": "r2.south", "side": side, "view_bearing_deg": bearing, "plan_check": {"walls": list(walls)},
            "positions_m": positions}


def _pos(kind, x, width, sill, head, ent):
    return {"kind": kind, "x": x, "x_left": x - width / 2.0, "width": width, "sill": sill, "head": head, "entity": ent,
            "evidence": [{"file": "e.dwg", "method": "vector", "entity": ent}]}


class _Ids:
    def __init__(self):
        self.n = 0

    def next(self, kind, lid):
        self.n += 1
        return f"win_{lid}_{900 + self.n}"


def _facade_building():
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2), _win("w2", "w_s", (6.0, 0.0), 1.2)])
    # the elevation's left end lies 3 m east of the plan's origin: its x = plan x + 3; each frame 1.6 m wide with 0.2 m trim
    b["facade"] = {"elevations": [_elev([_pos("window", 5.0, 1.6, 0.7, 2.5, "R1"), _pos("window", 9.0, 1.6, 0.7, 2.5, "R2"),
                                         _pos("window", 12.0, 2.4, 0.0, 2.2, "R3")])]}
    return b


def test_an_elevation_opening_gives_the_plan_opening_its_height_and_sill_less_the_trim():
    b = _facade_building()
    rows = ES.match(b, _Ids().next)
    for o in b["openings"][:2]:
        assert o["height"] == pytest.approx(1.4) and o["sill_height"] == pytest.approx(0.9)
        assert o["size_from_elevation"]["trim_m"] == pytest.approx(0.2) and "height" not in o["assumed"]
        assert o["size_from_elevation"]["entity"] in ("R1", "R2")
    assert rows[0]["calibrated"] and rows[0]["offset_m"] == pytest.approx(3.0) and len(rows[0]["matched"]) == 2


def test_an_elevation_opening_with_no_plan_opening_is_a_shopfront_finding_and_is_built_inferred():
    b = _facade_building()
    rows = ES.match(b, _Ids().next)
    miss = rows[0]["missing_in_plan"]
    assert len(miss) == 1 and miss[0]["kind"] == "shopfront" and miss[0]["built"]
    o = next(x for x in b["openings"] if x["id"] == miss[0]["built"])
    assert o["inferred"] and o["shopfront"] and o["width"] == pytest.approx(2.4) and o["sill_height"] == pytest.approx(0.0)
    assert o["center"][0] == pytest.approx(9.0, abs=1e-3) and o["adjusted_by_ai"]["rule"] == ES.RULE_MISSING
    # review R3: the opening carries its view, drawn entities and the north decision, and is doubtful (a reader question)
    ev = next(e for e in o["evidence"] if e.get("rule") == ES.RULE_MISSING)
    assert ev["region_id"] == "r2.south" and ev["entity"] == "R3" and ev["orientation"] == {"decided_by": "north_arrow", "guessed": False}
    assert o["doubtful"] is True and o["size_from_elevation"]["entities"] == ["R3"] and o["type"] == "window"


def test_an_elevation_door_is_built_as_a_door_within_the_door_range_and_never_as_a_fixed_pane():
    b = _facade_building()
    b["facade"]["elevations"][0]["positions_m"][2] = _pos("door", 12.0, 1.0, 0.0, 2.1, "R3")
    ES.match(b, _Ids().next)
    d = next(x for x in b["openings"] if x["id"].endswith("901"))
    assert d["type"] == "door" and d["operation"] == "swing" and d["sill_height"] == 0.0 and d["inferred"]
    wide = _facade_building()
    wide["facade"]["elevations"][0]["positions_m"][2] = _pos("door", 12.0, 2.4, 0.0, 2.2, "R3")
    rows = ES.match(wide, _Ids().next)
    miss = rows[0]["missing_in_plan"][0]
    assert miss["built"] is None and "never a fixed pane" in miss["not_built"] and len(wide["openings"]) == 2


def test_an_elevation_opening_is_never_built_on_a_partition_or_where_two_outer_walls_could_carry_it():
    b = _facade_building()
    part = _wall("i1", (0.0, 2.0), (12.0, 2.0))
    part["exterior"] = False
    b["walls"].insert(0, part)                                   # listed first, 2 m behind the facade: a partition
    ES.match(b, _Ids().next)
    built = [o for o in b["openings"] if o.get("inferred")]
    assert built and all(o["wall_id"] == "w_s" for o in built)
    two = _facade_building()
    two["walls"].append(_wall("w_s2", (6.0, 0.0), (12.0, 0.0)))   # a second outer wall on the same line: two carriers
    two["facade"]["elevations"][0]["plan_check"]["walls"] = ["w_s", "w_s2"]
    rows = ES.match(two, _Ids().next)
    miss = rows[0]["missing_in_plan"][0]
    assert miss["built"] is None and "2 outer walls" in miss["not_built"] and sorted(miss["carriers"]) == ["w_s", "w_s2"]


def _courtyard_building(with_plan_window):
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2), _win("w2", "w_s", (6.0, 0.0), 1.2)] + ([_win("w3", "w_s", (9.0, 0.0), 1.2)] if with_plan_window else []))
    b["walls"].append(dict(_wall("c1", (6.0, 5.0), (12.0, 5.0), 0.2)))          # an outer courtyard wall 5 m behind the facade
    pos = [_pos("window", 5.0, 1.6, 0.7, 2.5, "R1"), _pos("window", 9.0, 1.6, 0.7, 2.5, "R2"), _pos("window", 12.0, 1.6, 0.7, 2.5, "R3")]
    b["facade"] = {"elevations": [_elev(pos, walls=("w_s", "c1"))]}
    return b


def test_a_wall_behind_the_wall_the_view_sees_never_carries_an_elevation_opening():
    # wrong case (review pass 2, R1b): the opening at plan x 9 overlaps the facade's own window, the courtyard wall behind has room
    b = _courtyard_building(True)
    b["facade"]["elevations"][0]["positions_m"].append(_pos("window", 12.2, 1.0, 0.9, 2.1, "R9"))   # unpaired, over w3's place
    rows = ES.match(b, _Ids().next)
    miss = [m for m in rows[0]["missing_in_plan"] if m["entity"] == "R9"]
    assert miss and miss[0]["built"] is None and "w_s" in miss[0]["not_built"] and "already has an opening" in miss[0]["not_built"]
    assert not [o for o in b["openings"] if o.get("inferred")]
    # without the plan window the facade wall is the first wall seen and carries it, the courtyard wall does not
    free = _courtyard_building(False)
    ES.match(free, _Ids().next)
    built = [o for o in free["openings"] if o.get("inferred")]
    assert built and all(o["wall_id"] == "w_s" for o in built)


def test_a_set_back_facade_carries_the_opening_the_view_sees_there():
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2), _win("w2", "w_s", (4.5, 0.0), 1.2)])
    b["walls"] = [w for w in b["walls"] if w["id"] != "w_s"] + [_wall("w_s", (0.0, 0.0), (6.0, 0.0)), _wall("s2", (6.0, 2.0), (12.0, 2.0))]
    pos = [_pos("window", 5.0, 1.6, 0.7, 2.5, "R1"), _pos("window", 7.5, 1.6, 0.7, 2.5, "R2"), _pos("window", 12.0, 1.2, 0.9, 2.1, "R3")]
    b["facade"] = {"elevations": [_elev(pos, walls=("w_s", "s2"))]}
    rows = ES.match(b, _Ids().next)
    miss = rows[0]["missing_in_plan"]
    assert len(miss) == 1 and miss[0]["built"]
    assert next(o for o in b["openings"] if o["id"] == miss[0]["built"])["wall_id"] == "s2"


def test_a_size_from_an_elevation_on_a_guessed_side_is_labelled_inferred_with_the_orientation():
    sure = _facade_building()
    ES.match(sure, _Ids().next)
    ev = next(e for e in sure["openings"][0]["evidence"] if e.get("rule") == ES.RULE_SIZE)
    assert ev["method"] == "vector" and ev["orientation"]["guessed"] is False and sure["openings"][0]["size_from_elevation"]["side_guessed"] is False
    b = _facade_building()
    e = b["facade"]["elevations"][0]
    e["plan_check"], e["view_bearing_deg"] = None, None                           # no north arrow: the hypothesis places the side
    rows = ES.match(b, _Ids().next)
    assert rows[0]["orientation"]["guessed"] is True and rows[0]["matched"] and rows[0]["matched"][0]["applied"]
    o = b["openings"][0]
    ev = next(x for x in o["evidence"] if x.get("rule") == ES.RULE_SIZE)
    assert ev["method"] == "inferred" and ev["orientation"]["decided_by"] == "code" and "side guessed" in ev["note"]
    sfe = o["size_from_elevation"]
    assert sfe["side_guessed"] is True and sfe["orientation"]["rule"] == "north_hypothesis" and "side guessed" in o["height_source"]


def test_nothing_is_built_on_a_side_the_north_hypothesis_placed():
    b = _facade_building()
    e = b["facade"]["elevations"][0]
    e["plan_check"], e["view_bearing_deg"] = None, None
    rows = ES.match(b, _Ids().next)
    miss = rows[0]["missing_in_plan"][0]
    assert miss["built"] is None and "guess" in miss["not_built"] and len(b["openings"]) == 2


def test_a_compass_view_without_a_north_arrow_takes_the_north_that_pairs_its_openings():
    b = _facade_building()
    e = b["facade"]["elevations"][0]
    e["plan_check"], e["view_bearing_deg"] = None, None                  # the sheet has no north arrow: the view is unplaced
    rows = ES.match(b, _Ids().next)
    o = rows[0]["orientation"]
    assert rows and rows[0]["calibrated"] and o["decided_by"] == "code" and o["guessed"] is True and o["north_deg"] == 0.0
    assert o["pairs"] == 2 and o["second_pairs"] == 0 and o["margin"] is None
    assert [c["north"] for c in rows[0]["north_candidates"]][0] == 0.0 and len(rows[0]["matched"]) == 2
    assert e["orientation"] == o
    assert b["openings"][0]["height"] == pytest.approx(1.4)



def test_a_mirror_symmetric_building_stays_unplaced():
    b = _building([_win("s1", "w_s", (2.0, 0.0), 1.2), _win("s2", "w_s", (6.0, 0.0), 1.2),
                   _win("n1", "w_n", (2.0, 10.0), 1.2), _win("n2", "w_n", (6.0, 10.0), 1.2)])
    e = _elev([_pos("window", 5.0, 1.6, 0.7, 2.5, "R1"), _pos("window", 9.0, 1.6, 0.7, 2.5, "R2")], walls=())
    e["plan_check"], e["view_bearing_deg"] = None, None
    b["facade"] = {"elevations": [e]}
    # a view that pairs the north wall as well as the south wall: two hypotheses are as good as each other (no 1.5 gain)
    assert ES.match(b, _Ids().next) == [] and "orientation" not in e


def test_a_size_tag_wins_over_the_elevation_and_a_drawn_height_stays():
    b = _facade_building()
    TBN.bind(b, {"L0": _stack(120, 150, 2.0, -0.45, "P2")})
    b["openings"][1]["assumed"] = ["sill_height"]            # the drawing gave w2's height
    b["openings"][1]["height"] = 1.35
    ES.match(b, _Ids().next)
    assert b["openings"][0]["height"] == pytest.approx(1.5) and "size_from_elevation" not in b["openings"][0]
    assert b["openings"][1]["height"] == pytest.approx(1.35) and "size_from_elevation" not in b["openings"][1]


def test_an_elevation_that_pairs_too_few_openings_is_not_trusted():
    b = _facade_building()
    b["facade"]["elevations"][0]["positions_m"] = [_pos("window", 20.0, 1.6, 0.7, 2.5, "R9")]
    rows = ES.match(b, _Ids().next)
    assert not rows[0]["calibrated"] and b["openings"][0]["height"] == pytest.approx(1.2) and len(b["openings"]) == 2


def test_the_view_bearing_orients_the_facade_for_every_side():
    # an east elevation: the viewer looks west (180 degrees): his right is +y... north; the wall w_e at x = 12
    b = _building([_win("e1", "w_e", (12.0, 2.0), 1.2), _win("e2", "w_e", (12.0, 6.0), 1.2)])
    b["openings"][0]["wall_id"] = b["openings"][1]["wall_id"] = "w_e"
    b["facade"] = {"elevations": [_elev([_pos("window", 2.0 - 1.0, 1.6, 0.7, 2.5, "A"), _pos("window", 6.0 - 1.0, 1.6, 0.7, 2.5, "B")],
                                        side="east", bearing=180.0, walls=("w_e",))]}
    rows = ES.match(b, _Ids().next)
    assert rows[0]["calibrated"] and b["openings"][0]["height"] == pytest.approx(1.4)


def test_the_elevation_thresholds_match_defaults_yaml():
    import yaml
    from wenart.brief import DEFAULTS_PATH
    assert yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["elevation_match"] == ES.BUILTIN and ES.params() == ES.BUILTIN


def test_a_region_with_several_titled_views_is_cut_into_one_region_per_view():
    from wenart.sheets import model as M

    def txt(i, s, x, h):
        return M.Txt(id=i, text=s, box=(x, 0.0, x + 100.0, h), height=h)

    def ent(i, x):
        from wenart.ingest.generic.model import Stroke
        return M.Ent(id=i, kind="LINE", layer="L", box=(x, 10.0, x + 50.0, 400.0), strokes=[object()])

    texts = [txt("t1", "SOUTH ELEVATION", 100.0, 20.0), txt("t2", "EAST ELEVATION", 900.0, 20.0)] + [txt(f"m{i}", "+2.50", 50.0 * i, 3.0) for i in range(5)]
    reg = M.Region(id="r2", file="e.dwg", sheet=None, box=(0, 0, 1100, 500), geometry_box=(0, 0, 1100, 500),
                   ents=[ent("a", 120.0), ent("b", 700.0), ent("c", 950.0)], texts=texts, cls="elevation", metres_per_unit=0.01)
    views = ES.split_views(reg)
    assert len(views) == 2 and [v.id for v in views] == ["r2.south", "r2.east"] and [len(v.ents) for v in views] == [1, 2]
    one = M.Region(id="r3", file="e.dwg", sheet=None, box=(0, 0, 1100, 500), geometry_box=(0, 0, 1100, 500),
                   ents=reg.ents, texts=texts[:1] + texts[2:], cls="elevation", metres_per_unit=0.01)
    assert ES.split_views(one) == [one]


# ------------------------------------------------------------------------------- the reading agent's tag binding (C3)
def _agent_ctx(b):
    from wenart.reading_agent import params as RAP
    from wenart.reading_agent import source as SR
    from wenart.reading_agent import verify as VF
    for lv in b["levels"]:
        lv.setdefault("label", lv["id"])
    src = SR.Source("p", b, {"regions": [], "levels": []})
    return VF.Ctx(src, {"regions": [], "completions": []}, [], RAP()), VF, src


def _doubtful_building():
    b = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (3.5, 0.0), 1.2), _win("far", "w_s", (9.0, 0.0), 1.2)])
    TBN.bind(b, {"L0": _stack(120, 150, 2.75, -0.45, "P2")})
    return b


def test_a_doubtful_binding_becomes_a_question_with_its_candidates_and_a_proposal_kind():
    from wenart.reading_agent import params as RAP
    from wenart.reading_agent import questions as QS
    from wenart.reading_agent import schemas as SC
    b = _doubtful_building()
    ctx, _vf, src = _agent_ctx(b)
    rows = QS.size_tag_rows(src, RAP())
    assert len(rows) == 1 and rows[0]["status"] == "doubtful"
    assert "tag_binding" in SC.KINDS and QS.ANSWER_KINDS["size_tag"] == "tag_binding" and "size_tag" in QS.PRIORITY


def test_a_tag_binding_is_verified_by_the_reach_of_the_tag_to_the_opening():
    b = _doubtful_building()
    ctx, VF, src = _agent_ctx(b)
    row = b["level_inference"]["size_tag_bindings"][0]
    good = {"id": "p1", "kind": "tag_binding", "points_at": [row["id"], "c"], "answer": {"binds": "opening"}}
    verdict, msg, checks, effect, _ = VF.v_tag_binding(ctx, good)
    assert verdict in (VF.INFERRED, VF.FROM_DOCUMENTS) and effect["op"] == "tag_binding" and effect["opening"] == "c"
    far = dict(good, points_at=[row["id"], "far"])
    verdict, msg, *_ = VF.v_tag_binding(ctx, far)
    assert verdict == VF.REJECTED and "within_reach_m" in msg


def test_a_notation_is_refused_while_an_opening_of_the_tags_width_stands_beside_it():
    b = _doubtful_building()
    ctx, VF, src = _agent_ctx(b)
    row = b["level_inference"]["size_tag_bindings"][0]
    verdict, *_ = VF.v_tag_binding(ctx, {"id": "p2", "kind": "tag_binding", "points_at": [row["id"]], "answer": {"binds": "notation"}})
    assert verdict == VF.REJECTED


def test_the_readers_verdict_decides_the_binding_in_the_next_reading_and_a_notation_binds_nothing():
    b = _doubtful_building()
    row = b["level_inference"]["size_tag_bindings"][0]
    texts = _stack(120, 150, 2.75, -0.45, "P2")
    for pin, want in ((("c"), "c"), ("a", "a"), ("notation", None)):
        b2 = _building([_win("a", "w_s", (2.0, 0.0), 1.2), _win("c", "w_s", (3.5, 0.0), 1.2)])
        b2["level_inference"] = {"agent_tag_bindings": {f"L0:{row['entity']}": pin}}
        TBN.bind(b2, {"L0": texts})
        r = b2["level_inference"]["size_tag_bindings"][0]
        assert r["opening"] == want and r["by"] == "agent"
        assert [o["id"] for o in b2["openings"] if o["height"] == pytest.approx(1.5)] == ([want] if want else [])
    from wenart.ingest import agent_reading as AGR
    pins = {"decisions": [{"id": "d1", "effect": {"op": "tag_binding", "level": "L0", "entity": row["entity"], "binds": "opening", "opening": "c"}}]}
    assert AGR.tag_bindings(pins) == {f"L0:{row['entity']}": "c"}


def test_the_agent_thresholds_match_defaults_yaml_and_the_contract_knows_the_op():
    import yaml
    from wenart import reading_agent as RA
    from wenart.brief import DEFAULTS_PATH
    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["reading_agent"]
    for k in ("size_tag_questions_max", "elevation_questions_max"):
        assert block[k] == RA.BUILTIN[k]
    assert "tag_binding" in K.ACCEPTED_OPS


# ----------------------------------------------------------------------------------------------- the glazed bay (C4)
def _bay_building(openings=(), room=True):
    b = _building(list(openings))
    b["walls"] = [_wall("w_s", (0.0, 0.0), (12.0, 0.0)), _wall("w_n", (0.0, 10.0), (12.0, 10.0)), _wall("w_e", (12.0, 0.0), (12.0, 10.0)),
                  _wall("a1", (0.64, 2.7), (0.64, 4.4), 0.2), _wall("a2", (0.64, 4.4), (0.64, 6.1), 0.2),
                  _wall("w_w", (0.0, 0.0), (0.0, 2.7)), _wall("w_w2", (0.0, 6.1), (0.0, 10.0))]
    for w in b["walls"]:
        w["exterior"] = w["id"] in ("w_s", "w_n", "w_e")
    if room:
        b["rooms"] = [{"id": "r1", "level_id": "L0", "name": "hall", "type": "living", "area": 60.0,
                       "polygon": [[0.74, 0.1], [11.9, 0.1], [11.9, 9.9], [0.74, 9.9]]}]
    return b


def test_a_window_tag_wide_as_a_wall_run_that_holds_no_opening_is_a_glazed_bay_of_its_size():
    b = _bay_building()
    TBN.bind(b, {"L0": _stack(340, 270, 0.1, 4.4, "P4", rot=90.0)}, next_id=lambda kind, lid: "win_L0_900")
    bays = [o for o in b["openings"] if o.get("glazed_bay")]
    assert len(bays) == 1
    o = bays[0]
    assert o["id"] == "win_L0_900" and o["wall_id"] in ("a1", "a2") and o["inferred"] is True
    assert o["width"] == pytest.approx(3.4, abs=0.01) and o["height"] == pytest.approx(2.7) and o["sill_height"] == pytest.approx(0.0)
    assert o["adjusted_by_ai"]["rule"] == "size_tag_bay" and o["size_from_tag"]["rule"] == "size_tag_bay"
    assert o["height_source"].startswith("size tag") and "P4" in o["adjusted_by_ai"]["reason"]
    rows = b["level_inference"]["size_tag_bindings"]
    assert [r["status"] for r in rows] == ["bay"] and rows[0]["opening"] == "win_L0_900" and K.check_size_tag_bindings(b) == []


def test_no_bay_is_built_where_the_run_has_an_opening_or_the_tag_is_far_wider_or_no_window_tag():
    b = _bay_building([_win("held", "a1", (0.64, 4.4), 3.0, assumed=[])])
    TBN.bind(b, {"L0": _stack(340, 270, 0.1, 4.4, "P4", rot=90.0)})
    assert not [o for o in b["openings"] if o.get("glazed_bay")]
    wide = _bay_building()
    TBN.bind(wide, {"L0": _stack(590, 270, 0.1, 4.4, "P4", rot=90.0)})                    # wider than the run plus the overhang
    assert not [o for o in wide["openings"] if o.get("glazed_bay")]
    door = _bay_building()
    TBN.bind(door, {"L0": _stack(340, 270, 0.1, 4.4, "K4", rot=90.0)})                    # the code says door
    assert not [o for o in door["openings"] if o.get("glazed_bay")]


def test_a_bay_parameters_match_defaults_yaml():
    p = SS.params()
    assert (p["bay_wall_share"], p["bay_overhang_m"], p["bay_max_w_cm"]) == (0.8, 0.3, 600)


def test_the_build_rules_keep_a_size_that_a_tag_or_an_elevation_gave_and_may_change_an_assumed_one():
    from wenart.blender import architect_actions as AA
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2), _win("w2", "w_s", (6.0, 0.0), 1.2)])
    TBN.bind(b, {"L0": _stack(120, 150, 2.0, -0.45, "P2")})
    tagged, plain = b["openings"]
    assert "size tag" in AA.heights_given(b, tagged) and AA.heights_given(b, plain) is None
    eb = _facade_building()
    ES.match(eb, lambda kind, lid: "win_x")
    got = [o for o in eb["openings"] if (o.get("size_from_elevation") or {}).get("height")]
    assert got and all(AA.heights_given(eb, o) for o in got)


def test_the_elevation_rows_and_sizes_pass_their_contract_and_a_broken_row_does_not():
    eb = _facade_building()
    rows = ES.match(eb, lambda kind, lid: "win_x")
    eb.setdefault("level_inference", {})["elevation_openings"] = rows
    assert K.check_elevation_openings(eb) == []
    eb["level_inference"]["elevation_openings"] = [dict(rows[0], matched="no")]
    assert K.check_elevation_openings(eb)


def test_the_conflict_kind_of_a_tag_against_its_gap_is_in_the_building_schema():
    import json
    from wenart.ingest import pipeline as PL  # noqa: F401  (the schema file sits beside it)
    from pathlib import Path
    import wenart.schema as S
    schema = json.loads((Path(S.__file__).parent / "building.schema.json").read_text(encoding="utf-8"))
    assert "size_tag_vs_gap" in json.dumps(schema)
    b = _building([_win("bay", "w_w", (0.0, 5.0), 2.19)])
    seen = []
    TBN.bind(b, {"L0": _stack(355, 270, -0.45, 5.0, "P4", rot=90.0)}, conflict=lambda *a: seen.append(a))
    enum = next(v for k, v in _walk(schema) if k == "enum" and "label_size_mismatch" in v)
    assert seen[0][0] in enum


def _walk(d):
    if isinstance(d, dict):
        for k, v in d.items():
            yield k, v
            yield from _walk(v)
    elif isinstance(d, list):
        for v in d:
            yield from _walk(v)


def test_a_wall_the_reader_builds_after_the_binding_still_gets_its_bay_from_the_tag_row():
    b = _bay_building()
    late = [w for w in b["walls"] if w["id"] in ("a1", "a2")]
    b["walls"] = [w for w in b["walls"] if w not in late]                # the glazing wall is not built yet
    TBN.bind(b, {"L0": _stack(340, 270, 0.1, 4.4, "P4", rot=90.0)}, next_id=lambda kind, lid: "win_L0_900")
    assert [r["status"] for r in b["level_inference"]["size_tag_bindings"]] == ["no_opening"] and not b["openings"]
    b["walls"] += late                                                   # the reasoning reader's wall on the glazing lines
    got = TBN.bay_pass(b, lambda kind, lid: "win_L0_901")
    assert [o["id"] for o in got] == ["win_L0_901"] and got[0]["glazed_bay"]
    row = b["level_inference"]["size_tag_bindings"][0]
    assert row["status"] == "bay" and row["opening"] == "win_L0_901" and K.check_size_tag_bindings(b) == []
    assert TBN.bay_pass(b, lambda kind, lid: "win_L0_902") == []        # idempotent


def _patched(monkeypatch, **kw):
    """The ``size_tags:`` block of a changed defaults.yaml: what ``params()`` then returns."""
    from wenart.ingest import size_tag_stacks as S
    monkeypatch.setattr(S, "_block", lambda: dict(S.BUILTIN, **kw))


def test_the_binding_reads_its_reach_and_width_tolerance_from_the_one_accessor(monkeypatch):
    texts = _stack(120, 150, 2.0, -1.0, "P2")                         # 1.0 m off the wall: beyond the 0.8 m reach
    near = _building([_win("w1", "w_s", (2.0, 0.0), 1.2)])
    TBN.bind(near, {"L0": texts})
    assert near["openings"][0].get("size_from_tag") is None
    _patched(monkeypatch, bind_reach_m=1.4)
    wide = _building([_win("w1", "w_s", (2.0, 0.0), 1.2)])
    TBN.bind(wide, {"L0": texts})
    assert wide["openings"][0]["size_from_tag"]["height"] == pytest.approx(1.5)
    # the width tolerance: a 1.20 tag on a 1.30 gap keeps the gap's width; with 0.25 the tag sets it
    _patched(monkeypatch, conflict_tol_m=0.05)
    a = _building([_win("w1", "w_s", (2.0, 0.0), 1.3)])
    TBN.bind(a, {"L0": _stack(120, 150, 2.0, -0.45, "P2")})
    _patched(monkeypatch, conflict_tol_m=0.25)
    c = _building([_win("w1", "w_s", (2.0, 0.0), 1.3)])
    TBN.bind(c, {"L0": _stack(120, 150, 2.0, -0.45, "P2")})
    assert a["openings"][0]["width"] == pytest.approx(1.3) and c["openings"][0]["width"] == pytest.approx(1.2)


def test_the_readers_check_reads_the_same_accessor(monkeypatch):
    import inspect
    from wenart.reading_agent import verify as V
    src = inspect.getsource(V.v_tag_binding)
    assert "tag_bind_reach_m" not in src and 'sp["bind_reach_m"]' in src and 'sp["conflict_tol_m"]' in src and 'sp["conflict_ratio"]' in src
    from wenart.ingest import tag_binding as T
    assert not hasattr(T, "BIND_REACH_M") and not hasattr(T, "WIDTH_AGREE_M")


def test_an_opening_taller_than_its_wall_is_capped_with_a_size_tag_vs_wall_conflict_row():
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2)])
    b["walls"][0]["height"] = 2.5
    seen = []
    TBN.bind(b, {"L0": _stack(120, 270, 2.0, -0.45, "P2")}, conflict=lambda *a: seen.append(a))
    o = b["openings"][0]
    assert o["sill_height"] + o["height"] <= 2.5 + 1e-9 and o["height"] == pytest.approx(2.5) and o["sill_height"] == pytest.approx(0.0)
    assert o["size_from_tag"]["height"] == pytest.approx(2.7) and o["size_from_tag"]["height_built"] == pytest.approx(2.5)
    assert o["size_over_wall"]["given_height"] == pytest.approx(2.7) and o["size_over_wall"]["wall_height"] == pytest.approx(2.5)
    assert [a[0] for a in seen] == ["size_tag_vs_wall"] and seen[0][1] == ["w1"]
    assert any(e.get("rule") == "size_tag_vs_wall" for e in o["evidence"]) and o["drawn_height"] == pytest.approx(1.2)
    fit = _building([_win("w1", "w_s", (2.0, 0.0), 1.2)])
    TBN.bind(fit, {"L0": _stack(120, 150, 2.0, -0.45, "P2")}, conflict=lambda *a: seen.append(("x",)))
    assert len(seen) == 1 and "size_over_wall" not in fit["openings"][0]


def test_the_cap_keeps_the_drawn_sill_makes_up_none_and_names_the_source_of_the_wall_height():
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2, sill_height=0.9, height=1.9)])
    b["walls"][0]["height"] = 2.5
    b["levels"][0]["ceiling_height_source"] = "assumed_default"
    seen = []
    rec = TBN.cap_to_wall(b, b["openings"][0], lambda *a: seen.append(a), "elevation r2")
    o = b["openings"][0]
    assert o["sill_height"] == pytest.approx(0.9) and o["height"] == pytest.approx(1.6)           # not a 0.60 m sill with the full 1.9 m
    assert rec["wall_height_source"] == "assumed_default" and "assumed_default" in seen[0][2] and "assumed number" in seen[0][2]
    d = _building([_win("w1", "w_s", (2.0, 0.0), 1.2, sill_height=0.9, height=2.1)])
    d["walls"][0]["height"] = 2.5
    TBN.cap_to_wall(d, d["openings"][0], None, "size tag")
    assert d["openings"][0]["sill_height"] == 0.0 and d["openings"][0]["height"] == pytest.approx(2.1)      # a door's size reaches the floor


def test_a_doubtful_tag_gives_nothing_so_the_elevation_may_size_the_window_and_the_door_keeps_its_width():
    b = _facade_building()
    b["openings"][0]["size_from_tag"] = {"width": 1.2, "height": 1.5, "doubtful": True}
    b["openings"][0]["size_tag"] = {"w": 0.55}
    ES.match(b, _Ids().next)
    assert b["openings"][0]["size_from_elevation"]["entity"] == "R1"
    from wenart.reading_agent import fit as F
    assert F.door_width(b["openings"][0]) == pytest.approx(1.2)
    assert F.door_width({"width": 0.9, "size_tag": {"w": 0.8}}) == pytest.approx(0.8)


def test_a_bay_over_its_wall_is_capped_and_a_bay_shorter_than_its_tag_is_a_conflict_row():
    b = _bay_building()
    for w in b["walls"]:
        w["height"] = 2.5
    seen = []
    got = TBN.bay_pass(b, lambda kind, lid: "win_x", None, lambda *a: seen.append(a)) or None
    TBN.bind(b, {"L0": _stack(365, 270, 0.1, 4.4, "P4", rot=90.0)}, conflict=lambda *a: seen.append(a), next_id=lambda kind, lid: "win_L0_900")
    o = next(x for x in b["openings"] if x.get("glazed_bay"))
    assert o["height"] == pytest.approx(2.5) and o["size_from_tag"]["height_built"] == pytest.approx(2.5)
    kinds = [a[0] for a in seen]
    assert "size_tag_vs_wall" in kinds and "size_tag_vs_gap" in kinds              # 3.65 m tag, 3.4 m run


def test_a_balcony_beyond_a_wall_run_is_no_glazed_bay():
    b = _bay_building()
    b["site"]["outdoor_spaces"] = [{"id": "os1", "level_id": "L0", "kind": "balcony", "polygon": [[-1.5, 2.0], [0.5, 2.0], [0.5, 6.5], [-1.5, 6.5]], "doors": []}]
    TBN.bind(b, {"L0": _stack(340, 270, 0.1, 4.4, "P4", rot=90.0)}, next_id=lambda kind, lid: "win_L0_900")
    assert not [o for o in b["openings"] if o.get("glazed_bay")]
    assert [r["status"] for r in b["level_inference"]["size_tag_bindings"]] == ["no_opening"]


def test_a_size_an_elevation_gives_over_the_wall_is_capped_with_a_conflict_row():
    b = _facade_building()
    b["walls"][0]["height"] = 2.0
    seen = []
    ES.match(b, _Ids().next, conflict=lambda *a: seen.append(a))
    o = b["openings"][0]
    assert o["sill_height"] + o["height"] <= 2.0 + 1e-9 and o["size_from_elevation"]["height_built"] == o["height"]
    assert seen and seen[0][0] == "size_tag_vs_wall"


def test_split_views_keep_the_drawn_regions_id_and_name_their_view_and_the_contract_says_so():
    rec = {"region": "r2.east", "side": "east", "positions_m": [{"evidence": [{"region_id": "r2.east", "entity": "X"}]}], "marks": []}
    ES.to_parent(rec, "r2.east", "r2", "east")
    assert rec["region"] == "r2" and rec["view"] == "east" and rec["positions_m"][0]["evidence"][0]["region_id"] == "r2"
    assert rec["positions_m"][0]["evidence"][0]["view"] == "east"
    other = {"region": "r5"}
    assert ES.to_parent(other, "r5", "r5", None) == {"region": "r5"}
    b = {"facade": {"elevations": [{"region_id": "r2", "view": "east", "side": "east", "view_box": [0, 0, 1, 1], "orientation": {"decided_by": "code", "guessed": True, "margin": 2.1}},
                                   {"region_id": "r2", "view": "west", "side": "west"}]}}
    assert K.check_elevation_views(b) == []
    b["facade"]["elevations"][1]["view"] = None
    b["facade"]["elevations"][0]["region_id"] = "r2.east"
    assert len(K.check_elevation_views(b)) == 1 or K.check_elevation_views(b)
    b["facade"]["elevations"][0]["orientation"] = {"decided_by": "code"}
    assert any("orientation" in x for x in K.check_elevation_views(b))


def test_every_window_tag_with_no_opening_and_every_elevation_opening_is_a_reader_question():
    from wenart.reading_agent import params as RAP
    from wenart.reading_agent import questions as QS
    b = _building([_win("w1", "w_s", (2.0, 0.0), 1.2), _win("w2", "w_s", (6.0, 0.0), 1.2)])
    TBN.bind(b, {"L0": _stack(120, 150, 8.0, 5.0, "P2")})                    # far from every wall: no candidate at all
    b["facade"] = {"elevations": [_elev([_pos("window", 5.0, 1.6, 0.7, 2.5, "R1"), _pos("window", 9.0, 1.6, 0.7, 2.5, "R2"),
                                         _pos("window", 12.0, 2.4, 0.0, 2.2, "R3")])]}
    b["facade"]["elevations"][0]["region_id"] = "r2"
    b["level_inference"]["elevation_openings"] = ES.match(b, _Ids().next)
    ctx, _vf, src = _agent_ctx(b)
    tags = QS.size_tag_rows(src, RAP())
    assert [r["status"] for r in tags] == ["no_opening"] and not tags[0]["candidates"]
    miss = QS.elevation_rows(src, RAP())
    assert [m["kind"] for m in miss] == ["shopfront"] and miss[0]["built"]
    assert all(m["id"] and m["level_id"] == "L0" for m in miss) and "elevation_opening" in QS.PRIORITY


def test_an_elevation_question_has_a_typed_answer_and_a_row_with_no_place_is_not_asked():
    from wenart.reading_agent import params as RAP
    from wenart.reading_agent import questions as QS
    assert QS.ANSWER_KINDS["elevation_opening"] == "opening_type"               # keep confirms the built opening, `closed` removes it
    b = _facade_building()
    b["facade"]["elevations"][0]["positions_m"][2] = _pos("door", 12.0, 2.4, 0.0, 2.2, "R3")      # a door too wide: nothing built
    b["facade"]["elevations"][0]["region_id"] = "r_unknown"
    b["level_inference"] = {"elevation_openings": ES.match(b, _Ids().next)}
    ctx, _vf, src = _agent_ctx(b)
    assert b["level_inference"]["elevation_openings"][0]["missing_in_plan"][0]["built"] is None
    assert "r_unknown" not in src.regions and QS.elevation_rows(src, RAP()) == []                # no built opening, no region: no question
    src.regions["r_unknown"] = {"id": "r_unknown"}
    rows = QS.elevation_rows(src, RAP())
    assert len(rows) == 1 and rows[0]["region_id"] == "r_unknown"


def test_closed_on_an_elevation_built_opening_removes_it_and_holds_when_the_reading_runs_again():
    from wenart.ingest import agent_reading as AGR
    b = _facade_building()
    b["level_inference"] = {"elevation_openings": ES.match(b, _Ids().next)}
    oid = next(o["id"] for o in b["openings"] if o.get("inferred"))
    ctx, VF, _src = _agent_ctx(b)
    rec = {"id": "p9", "kind": "opening_type", "points_at": [oid], "answer": {"type": "closed"}, "reason": "no door there", "confidence": 0.8}
    verdict, _msg, _checks, effect, _ch = VF.v_opening_type(ctx, rec)
    dec = {"id": "d_p9", "kind": "opening_type", "effect": effect, "model": "m1", "round": 2, "reason": "no door there", "label": "inferred",
           "decided_by": "agent", "message": "closed"}
    pins = {"project": "p", "round": 2, "model": "m1", "decisions": [dec]}
    from wenart.schema import contracts as C
    assert C.check_accepted(pins) == []
    outs = AGR.apply_building(b, pins)
    assert outs[0]["outcome"] == "applied" and not any(o["id"] == oid for o in b["openings"])
    row = b["level_inference"]["elevation_openings"][0]["missing_in_plan"][0]
    assert row["built"] is None and row["removed"] == oid and row["removed_by"] == {"decision": "d_p9", "model": "m1", "round": 2, "reason": "no door there"}
    assert K.check_elevation_openings(b) == []
    # the reading runs again: the elevation step reads the standing decision and builds nothing there
    again = _facade_building()
    removed = AGR.opening_removals(pins)
    rows = ES.match(again, _Ids().next, removed=removed)
    row2 = rows[0]["missing_in_plan"][0]
    assert row2["built"] is None and row2["removed_by"]["decision"] == "d_p9" and "not built again" in row2["not_built"]
    assert not [o for o in again["openings"] if o.get("inferred")] and K.check_elevation_openings(dict(again, level_inference={"elevation_openings": rows})) == []
    again["level_inference"] = {"elevation_openings": rows}
    assert AGR.apply_building(again, pins)[0]["outcome"] == "confirmed"
    # the pipeline step reads the decision from the build's pins
    from types import SimpleNamespace
    third = _facade_building()
    third["project"] = "p"
    build = SimpleNamespace(building=third, ids=_Ids(), warn=lambda *a, **k: None, conflict=None, agent_pins=pins, out_dir=None)
    got = ES.apply(build)
    assert got[0]["missing_in_plan"][0]["removed_by"]["decision"] == "d_p9" and not [o for o in third["openings"] if o.get("inferred")]
    # a removed row is no longer asked
    from wenart.reading_agent import params as RAP
    from wenart.reading_agent import questions as QS
    _c, _v, src = _agent_ctx(again)
    src.regions["r2.south"] = {"id": "r2.south"}
    assert QS.elevation_rows(src, RAP()) == []


def test_the_readers_verdict_record_and_a_not_built_elevation_row_have_contracts():
    b = _building([])
    b["level_inference"] = {"agent_tag_bindings": {"L0:ENT": "c", "L0:ENT2": "notation"}}
    assert K.check_size_tag_bindings(b) == []
    b["level_inference"]["agent_tag_bindings"]["bad"] = ""
    assert K.check_size_tag_bindings(b)
    eb = _facade_building()
    eb.setdefault("level_inference", {})["elevation_openings"] = ES.match(eb, None)
    assert K.check_elevation_openings(eb) == []


def test_a_mirrored_page_swaps_the_width_over_the_height_of_a_stack():
    from wenart.ingest import completion as CP
    assert CP._frame_mirrored([1, 0, 0, 0, -1, 0]) and not CP._frame_mirrored([0, 1, 0, -1, 0, 0])
    plain = SS.stacked_tags(_stack(120, 150, 2.0, 0.0, "P2"))[0]
    texts = _stack(120, 150, 2.0, 0.0, "P2")
    for t in texts:
        t["mirrored"] = True
    flipped = SS.stacked_tags(texts)[0]
    assert (plain["w_cm"], plain["h_cm"]) == (120, 150) and (flipped["w_cm"], flipped["h_cm"]) == (150, 120)
