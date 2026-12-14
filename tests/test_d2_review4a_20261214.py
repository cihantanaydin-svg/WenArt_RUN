"""Round D2, review pass 4 (14 Dec 2026), part a: the contract of ``outline_reductions`` checks every field a later stage reads.

A stored reading with a malformed row (a ring that is not a ring, ``in_dropped_part`` a list) used to pass the contract and
crash the reading check; now each is a contract problem and the reading check reports it instead of crashing.
"""
from __future__ import annotations

import copy

import pytest

from wenart import reading_check as RC
from wenart import robust as RB
from wenart.schema import contracts as K

from test_d2_review3c_20261214 import _room_with_a_thin_part


def _row():
    b = _room_with_a_thin_part()
    return b, b["outline_reductions"][0]


def test_a_row_the_pipeline_wrote_passes_the_contract():
    b, row = _row()
    assert "in_dropped_part" in row and row["dropped_rings"] and row["dropped_parts"]
    assert K.check_outline_reductions(b) == []
    from test_d2_review2b_20261214 import pinched
    p = pinched()
    RB.sanitise_room_outlines(p, "reading.end")
    assert K.check_outline_reductions(p) == []


BAD = [("dropped_rings", [[1, 2]]), ("dropped_rings", "x"), ("dropped_rings", [[[0, 0], [1, 1]]]),
       ("kept_rings", [["a", "b", "c"]]), ("in_dropped_part", ["f1"]), ("in_dropped_part", {"furniture": "f1"}),
       ("dropped_parts", [{"area_m2": "big", "width_m": 1.0}]), ("dropped_parts", "x"),
       ("kept_parts_m2", [1.0, 2.0]), ("second_rooms", "r_x")]


@pytest.mark.parametrize("key,value", BAD)
def test_each_malformed_field_is_a_contract_problem_and_no_crash_of_the_reading_check(key, value):
    b, row = _row()
    row[key] = copy.deepcopy(value)
    problems = K.check_outline_reductions(b)
    assert problems and key in " ".join(problems)
    found = RC.outline_reduction_findings(b)                      # must not raise
    assert any(f.get("claim") == "outline_reductions_invalid" and key in f["message"] for f in found)
    from wenart.ingest import pipeline as PL
    PL._reading_section(b)                                        # the report does not raise either
