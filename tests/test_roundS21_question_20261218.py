"""Round S21, review pass 1 (M2): the reader's question on an unlabelled strip says what reaches it (generated plans only)."""
from __future__ import annotations

from tests.test_roundS21_reader_20261218 import _asked, _built


def test_the_question_says_windows_only_and_no_door_reaches_it_where_that_is_so():
    out, b = _built()
    texts = [q["why"] for q in _asked(b)]
    assert texts and all("window(s)" in t and "no door or opening of the level reaches it" in t for t in texts), texts


def test_the_question_names_the_doors_that_reach_the_strip():
    out, b = _built()
    b["openings"] = [{"id": "d_1", "type": "door", "level_id": "L0"}, {"id": "w_1", "type": "window", "level_id": "L0"}]
    b["site"]["outdoor_spaces"][0]["doors"] = ["d_1", "w_1"]
    q = _asked(b)[0]
    t = q["why"]
    assert "door(s) onto it: d_1 (door)" in t and "w_1" not in t and "no door or opening" not in t


def test_a_listed_strip_says_only_what_its_glazing_is():
    from tests.test_roundS21_strips_20261218 import _stage, plan
    b = _stage(plan(furniture=False), upper=False)[1]
    b["levels"] = [{"id": "L0", "order": 0}]
    qs = _asked(b)
    t = qs[0]["why"]
    assert "the glazing wall carries" in t and "reaches it" not in t
