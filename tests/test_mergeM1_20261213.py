"""Round M1 (13 Dec 2026): the L4 exposed roof skips the S7 roof-only spaces (a canopy, a roof surface)."""
from __future__ import annotations

import pytest

from tests.test_looksL4_finishes_20261213 import XR, _rect, _stack


def _east(got):
    return next(p for p in got["pieces"] if min(x for x, _ in p["polygon"]) > 17.0)


@pytest.mark.parametrize("where", ["outdoor_spaces", "platforms"])
def test_a_roof_only_space_on_the_slab_still_gets_the_roof_finish_and_its_parapet(where):
    building, levels, slabs, outlines = _stack()
    plain = _east(XR.plan(building, levels, slabs, outlines))
    rec = {"id": "os_L1_c", "polygon": _rect(18, 0, 20, 5), "z": 3.0, "level_id": "L1", "roof_only": True,
           "kind": "roof_surface"}
    building["site"] = {where: [rec]}
    got = XR.plan(building, levels, slabs, outlines)
    east = _east(got)
    assert east["subtracted"] == [] and east["area_m2"] == pytest.approx(plain["area_m2"], abs=0.01)
    assert east["parapet_m"] == pytest.approx(plain["parapet_m"], abs=0.01)
    # the same record handed over as a built platform
    building["site"] = {}
    got = XR.plan(building, levels, slabs, outlines, platforms=[dict(rec)])
    assert _east(got)["subtracted"] == [] and _east(got)["area_m2"] == pytest.approx(plain["area_m2"], abs=0.01)


def test_a_real_terrace_without_roof_only_still_keeps_its_deck():
    building, levels, slabs, outlines = _stack()
    plain = _east(XR.plan(building, levels, slabs, outlines))
    building["site"] = {"outdoor_spaces": [{"id": "os_L1_t", "polygon": _rect(18, 0, 20, 5), "z": 3.0, "level_id": "L1"}]}
    east = _east(XR.plan(building, levels, slabs, outlines))
    assert east["subtracted"] == ["os_L1_t"] and east["area_m2"] < plain["area_m2"] - 5.0
    building["site"] = {"outdoor_spaces": [{"id": "os_L1_t", "polygon": _rect(18, 0, 20, 5), "z": 3.0, "level_id": "L1",
                                            "roof_only": False}]}
    assert _east(XR.plan(building, levels, slabs, outlines))["subtracted"] == ["os_L1_t"]
