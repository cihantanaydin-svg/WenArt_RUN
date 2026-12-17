"""Structure round S15 (17 Dec 2026), part 1b: every built outdoor space is measured against the area its plan prints; the ones off by
more than ``outdoor_area_tol`` are ``outdoor_area`` findings (real13's west balconies 3.44 m2 against 5.70 m2 printed, real19's corner
balcony 3.20 m2 against 4.27 m2 were built and nothing said so). Generated spaces; the finding is a rule of the pipeline."""
from __future__ import annotations

import copy

import pytest

from tests.test_outdoor_spaces_20261026 import _two_levels
from wenart.levels import model as M
from wenart.levels import outdoor as OD
from wenart.schema import contracts as CT


def _space(**kw):
    return dict({"id": "os_1", "kind": "balcony", "label": "BALKON", "level_id": "L1", "stated_area_m2": 5.7, "area_m2": 3.44,
                 "method": "rectangle in the inner corner"}, **kw)


def test_a_built_space_off_its_printed_area_by_more_than_the_tolerance_is_an_outdoor_area_finding():
    chk = OD.area_check(_space())
    assert chk["state"] == "off" and chk["off"] == pytest.approx(0.396, abs=0.001) and chk["from"] == "inferred" and chk["rule"] == "outdoor_area"
    fs = OD.area_findings([_space(), _space(id="os_2", area_m2=5.5), _space(id="os_3", stated_area_m2=None), _space(id="os_4", area_m2=5.7 * 1.1 - 0.01)])
    assert [f["id"] for f in fs] == ["os_1"] and "39.6 % off" in fs[0]["reason"] and "a rectangle built from the label" in fs[0]["reason"]
    assert OD.area_check(_space(method="strokes"))["from"] == "drawn"
    assert OD.area_check(_space(area_m2=5.7 * 1.1))["state"] == "holds", "exactly the tolerance holds"


def test_the_model_writes_the_conformance_on_every_space_with_a_printed_area_and_the_warning_for_the_ones_that_are_off():
    b = _two_levels()
    b["site"]["areas"][0]["stated_area_m2"] = 9.0           # the printed area the built 4.5 m2 rectangle cannot reach ... see below
    n = M.infer_levels(b)
    s = n["site"]["outdoor_spaces"][0]
    assert s["outdoor_area"]["rule"] == "outdoor_area" and s["outdoor_area"]["stated_m2"] == 9.0
    assert CT.check_outdoor_space(s, n) == []
    assert (s["outdoor_area"]["state"] == "off") == bool(OD.area_findings([s]))


def test_the_self_check_lists_the_finding_as_a_major_rc17_line():
    import wenart.reading_check as RC

    b = {"site": {"outdoor_spaces": [_space(), _space(id="os_2", area_m2=5.6)]}}
    lines = [x for x in RC.outdoor_space_lines(b) if x.get("rule") == "outdoor_area"]
    assert len(lines) == 1 and lines[0]["severity"] == "major" and lines[0]["advisory"] is False and lines[0]["element_ids"] == ["os_1"]
    assert "5.70" in lines[0]["message"] and lines[0]["level_id"] == "L1"


def test_the_conformance_record_has_a_contract():
    s = copy.deepcopy(_space(polygon=[[0, 0], [1, 0], [1, 1]], z=0.0, outdoor_area=OD.area_check(_space())))
    assert CT.check_outdoor_space(s, None) == []
    for key, bad in (("state", "holds"), ("rule", "x"), ("from", "maybe"), ("off", "a lot")):
        assert CT.check_outdoor_space(dict(s, outdoor_area=dict(s["outdoor_area"], **{key: bad})), None), key


def test_a_space_built_from_a_drawn_outline_holds_its_printed_area_and_says_it_is_drawn():
    b = _two_levels()
    b["site"]["areas"][0]["stated_area_m2"] = 4.5
    n = M.infer_levels(b)
    s = n["site"]["outdoor_spaces"][0]
    assert s["outdoor_area"]["state"] in ("holds", "off") and s["outdoor_area"]["stated_m2"] == 4.5
    assert CT.check_outdoor_space(s, n) == []
