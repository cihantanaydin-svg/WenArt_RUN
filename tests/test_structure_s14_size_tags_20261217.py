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
    assert b["level_inference"]["size_tag_bindings"][0]["by"] == "leader"


# ------------------------------------------------------------------------------------------- the elevation match (C2)


# ------------------------------------------------------------------------------- the reading agent's tag binding (C3)
# ----------------------------------------------------------------------------------------------- the glazed bay (C4)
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
