"""Round D2, review pass 2 (14 Dec 2026), part c: the reduction findings are wired into the reading check and have a kind.

``reading_check.check`` must carry the D2 RC6 findings (a test that calls ``outline_reduction_findings`` alone cannot see
the line that adds them in ``check``), and each carries a ``claim`` so the reading agent's rows have a kind (never None).
"""
from __future__ import annotations

import json

from wenart import robust as RB
from wenart import reading_check
from wenart.reading_agent import draft

from test_d2_multipolygon_20261214 import building, room
from test_d2_review1a_20261214 import pinch
from test_d2_review1b_20261214 import pinched_room


def _check(tmp_path, b):
    (tmp_path / "building.json").write_text(json.dumps(b), encoding="utf-8")
    return reading_check.check(tmp_path)


def test_check_carries_the_split_finding_with_its_claim(tmp_path):
    b = building([pinched_room()])
    RB.sanitise_room_outlines(b, "reading.end")
    res = _check(tmp_path, b)
    got = [f for f in res["findings"] if f.get("claim") == "outline_split"]
    assert len(got) == 1 and got[0]["check"] == "RC6" and got[0]["severity"] == "major" and "r_pinch" in got[0]["message"]
    rows = [r for r in draft.check_rows(res) if r.get("claim") == "outline_split"]
    assert len(rows) == 1 and rows[0]["kind"] == "outline_split"                      # the kind is never None


def test_check_carries_the_dropped_part_finding_with_its_claim(tmp_path):
    b = building([room("r_a", [list(p) for p in pinch(10 ** 0.5, 1.0).exterior.coords][:-1])])
    RB.sanitise_room_outlines(b, "reading.end")
    res = _check(tmp_path, b)
    got = [f for f in res["findings"] if f.get("claim") == "outline_part_dropped"]
    assert len(got) == 1 and got[0]["severity"] == "minor" and "m wide" in got[0]["message"]
    rows = [r for r in draft.check_rows(res) if r.get("claim") == "outline_part_dropped"]
    assert len(rows) == 1 and rows[0]["kind"] == "outline_part_dropped"


def test_a_sliver_is_no_finding_of_the_check(tmp_path):
    b = building()
    RB.sanitise_room_outlines(b, "reading.end")
    assert not [f for f in _check(tmp_path, b)["findings"] if str(f.get("claim") or "").startswith("outline_")]
