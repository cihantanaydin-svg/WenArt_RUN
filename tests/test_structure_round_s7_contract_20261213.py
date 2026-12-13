"""Structure round S7 (13 Dec 2026): the record contract of ``site.outdoor_spaces`` (``contracts.check_outdoor_space``),
on records the levels stage makes from generated buildings (no project word) and on records broken one key at a time."""
import copy

import pytest

from wenart.levels import model as M
from wenart.schema import contracts as K
from tests.test_outdoor_spaces_20261026 import _area, _box_building, _l_building


def _made(label, at=(8.0, -1.0)):
    b = _box_building()
    b["site"]["areas"] = [_area(label, at)]
    return M.infer_levels(b)


def _of(n, kind):
    return next(s for s in n["site"]["outdoor_spaces"] if s["kind"] == kind)


def test_the_records_the_levels_stage_makes_hold_their_contract():
    canopy = _made("Entrance canopy")
    walk = M.infer_levels(_l_building(label="TERAS"))
    nonwalk = M.infer_levels(_l_building(label="NON-WALKABLE TERRACE"))
    for n in (canopy, walk, nonwalk):
        assert n["site"]["outdoor_spaces"]
        assert K.check_outdoor_spaces(n) == []
        assert K.check_building(n) == [] or not any("outdoor_spaces" in p for p in K.check_building(n))
    assert _of(canopy, "canopy")["roof_only"] and _of(nonwalk, "terrace")["not_walkable"]


def test_a_stored_record_without_the_round_s7_fields_holds():
    rec = copy.deepcopy(_of(_made("Entrance canopy"), "canopy"))
    for key in ("roof_only", "walkable", "covers_doors", "door_level_id", "canopy", "not_walkable", "building_cut"):
        rec.pop(key, None)
    rec["kind"] = "porch"
    rec["roof"] = None
    assert K.check_outdoor_space(rec) == []


@pytest.mark.parametrize("edit,needle", [
    (lambda r: r.update(kind="spaceship"), "kind"),
    (lambda r: r.update(level_id=""), "level_id"),
    (lambda r: r.update(polygon=[[0, 0], [1, 1]]), "polygon"),
    (lambda r: r.update(polygon=[[0, 0], [1, 1], [2, 2]]), "polygon"),
    (lambda r: r.update(z="high"), "z is"),
    (lambda r: r.update(roof_only="yes"), "roof_only"),
    (lambda r: r.update(walkable=True), "roof only is walkable"),
    (lambda r: r.update(doors=["d_front"]), "landing doors"),
    (lambda r: r.update(steps={"edge": [[0, 0], [1, 0]]}), "steps"),
    (lambda r: r.update(elevated=True), "elevated"),
    (lambda r: r.update(railing=[[0, 0], [1, 0]]), "railing"),
    (lambda r: r.update(covers_doors=[]), "covers_doors"),
    (lambda r: r.update(door_level_id=None), "door_level_id"),
    (lambda r: r.update(canopy={"rule": "S7-canopy"}), "canopy has no rule and door"),
    (lambda r: r.update(not_walkable={"rule": "S7-roof-surface"}), "not_walkable"),
])
def test_a_canopy_record_broken_one_key_at_a_time_names_the_key(edit, needle):
    rec = copy.deepcopy(_of(_made("Entrance canopy"), "canopy"))
    assert K.check_outdoor_space(rec) == []
    edit(rec)
    problems = K.check_outdoor_space(rec)
    assert problems and any(needle in p for p in problems), problems
    assert all(rec["id"] in p for p in problems)                    # every line names the record


def test_a_canopy_that_is_not_a_roof_only_or_covers_no_door_breaks_the_contract():
    rec = copy.deepcopy(_of(_made("Entrance canopy"), "canopy"))
    rec["roof_only"] = False
    assert any("canopy is not a roof only" in p for p in K.check_outdoor_space(rec))
    rec = copy.deepcopy(_of(_made("Entrance canopy"), "canopy"))
    del rec["covers_doors"], rec["door_level_id"]
    assert any("covers no door" in p for p in K.check_outdoor_space(rec))


def test_a_non_walkable_mark_on_a_walkable_space_breaks_the_contract():
    rec = copy.deepcopy(_of(M.infer_levels(_l_building(label="NON-WALKABLE TERRACE")), "terrace"))
    assert K.check_outdoor_space(rec) == []
    rec["roof_only"], rec["walkable"] = False, True
    assert any("not_walkable on a space" in p for p in K.check_outdoor_space(rec))


def _rect_building():
    """A space whose inferred rectangle was cut against the rooms of its level (a ``building_cut`` record)."""
    n = M.infer_levels(_l_building(label="TERAS"))
    rec = _of(n, "terrace")
    rec["building_cut"] = {"cut_m2": 1.0, "kept": True, "rule": "S7-outside"}
    return n, rec


def test_an_outline_that_crosses_the_rooms_of_its_level_breaks_building_cut():
    n, rec = _rect_building()
    assert K.check_outdoor_space(rec, n) == []
    room = next(r for r in n["rooms"] if r["level_id"] == rec["level_id"])
    rec["polygon"] = [list(p) for p in room["polygon"]]               # the whole of an indoor room
    rec["area_m2"] = 1.0
    problems = K.check_outdoor_space(rec, n)
    assert any("building_cut" in p and "never crosses the building" in p for p in problems), problems
    rec["building_cut"] = {"cut_m2": 1.0}
    assert any("building_cut has no cut_m2, kept and rule" in p for p in K.check_outdoor_space(rec, n))


def test_a_space_id_used_twice_breaks_the_contract():
    n = _made("Entrance canopy")
    n["site"]["outdoor_spaces"].append(copy.deepcopy(n["site"]["outdoor_spaces"][0]))
    assert any("used twice" in p for p in K.check_outdoor_spaces(n))
    with pytest.raises(K.ContractError):
        K.enforce(K.check_outdoor_spaces(n), "site.outdoor_spaces")


def test_the_levels_stage_drops_only_the_broken_record_and_lists_it(monkeypatch):
    from wenart.levels import outdoor as OD

    real = OD.outdoor_spaces

    def broken(*a, **k):
        spaces = real(*a, **k)
        for s in spaces:
            if s["kind"] == "canopy":
                s["polygon"] = [[0, 0], [1, 1]]
        return spaces

    monkeypatch.setattr(OD, "outdoor_spaces", broken)
    b = _box_building()
    b["site"]["areas"] = [_area("Entrance canopy", (8.0, -1.0)), _area("VERANDA", (3.0, -2.4), texts=("6,00m²",))]
    n = M.infer_levels(b)
    kinds = [s["kind"] for s in n["site"]["outdoor_spaces"]]
    assert kinds == ["veranda"], kinds                               # the veranda stays, the broken canopy is left out
    failed = [e for e in (n.get("level_inference") or {}).get("stage_failed", []) if e["stage"] == "outdoor_spaces"]
    assert failed == []                                              # the stage did not fail
    li = n["level_inference"]
    assert li["outdoor_spaces_contract"][0]["id"] == "os_L0_entrance" and "polygon" in li["outdoor_spaces_contract"][0]["problems"][0]
    ref = next(a for a in n["site"]["areas"] if a["label"] == "Entrance canopy")
    assert ref["space"]["built"] is False and ref["space"]["finding"] == "S7-contract"
    assert any("breaks its record contract" in str(w) for w in (li.get("warnings") or []) + (n.get("warnings") or []))


def test_a_canopy_roof_that_reaches_into_the_rooms_of_its_levels_breaks_canopy_building_cut():
    n = _made("Entrance canopy")
    rec = copy.deepcopy(_of(n, "canopy"))
    rec["canopy"]["building_cut"] = {"cut_m2": 0.1, "kept": True}
    assert K.check_outdoor_space(rec, n) == []
    room = next(r for r in n["rooms"] if r["level_id"] == rec["level_id"])
    rec["polygon"] = [list(p) for p in room["polygon"]]
    assert any("canopy.building_cut" in p and "never reaches into the building" in p for p in K.check_outdoor_space(rec, n))


def test_a_roof_surface_record_has_one_owner_of_its_slab():
    n = M.infer_levels(_l_building(label="NON-WALKABLE TERRACE"))
    rec = copy.deepcopy(_of(n, "terrace"))
    assert rec["roof_surface"] and K.check_outdoor_space(rec, n) == []
    rec["roof"]["own_slab"] = not rec["roof"]["own_slab"]
    assert any("one owner of the slab" in p for p in K.check_outdoor_space(rec, n))
    rec["roof"]["own_slab"] = not rec["roof"]["own_slab"]
    rec["roof_support"] = {"slab_under": True}
    assert any("roof_support has no" in p for p in K.check_outdoor_space(rec, n))
