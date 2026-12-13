"""Merge round M2 (13 Dec 2026): the interactions the combined review of the merged looks and structure rounds found.

(1) S1 x L3: a site note (a street name repeated beside each plan) is carried by every plan of the built block, the ignored copies
    of its typical floor included, in the plan's frame; never by another block's plan.
(2) S5 x L4: a storey at or above the street storey is no basement, whatever its title says.
(3) named thresholds (``site_note``) and the cross-references of the sun angles.
"""
from __future__ import annotations

from types import SimpleNamespace as N

import pytest
from shapely.geometry import box as shp_box
from shapely.geometry import Polygon

from wenart.ingest import completion as C
from wenart.schema import contracts as K
from wenart.sheets import blocks as BK


# ---------------------------------------------------------------------------------------------------------------- (1)
def _flat(rid, labels, outline=(10.0, 8.0), order=1):
    r = N(id=rid, file="f.dxf", metres_per_unit=1.0, use="read", level={"order": order, "label": f"{order}. Kat", "id": f"L{order}"})
    r._outline_metres = shp_box(0, 0, *outline)
    r.ents = []
    r.texts = [N(id=f"{rid}:{i}", text=t, point=p, box=(p[0] - 0.5, p[1] - 0.2, p[0] + 0.5, p[1] + 0.2), height=0.3, rotation_deg=0.0)
               for i, (t, p) in enumerate(labels)]
    return r


@pytest.fixture
def plain_rooms(monkeypatch):
    monkeypatch.setattr(BK, "room_texts", lambda r: list(r.texts))


def test_a_copy_has_a_frame_on_its_plan_and_a_text_beside_it_lands_beside_that_plan(plain_rooms):
    rep = _flat("rep", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))])
    cp = _flat("cp", [("SALON", (7.5, 4.0)), ("MUTFAK", (2.5, 4.0))])            # drawn turned 180 degrees
    fr = BK.copy_frame(rep, cp, BK.params())
    assert fr["into"] == "rep" and fr["rotation_deg"] == 180.0 and fr["by"] == "labels" and fr["mirrored"] is False
    x, y = BK.to_plan(fr, (5.0, -3.0))                                              # three metres below the copy's axis ...
    assert (round(x, 3), round(y, 3)) == (5.0, 11.0)                                # ... is three metres above the plan's: the copy lies turned
    assert BK.to_plan({"into": "rep", "reason": "no fit"}, (1.0, 1.0)) is None and BK.to_plan(None, (1.0, 1.0)) is None


def test_a_copy_whose_fit_is_ambiguous_has_no_frame_and_says_why(plain_rooms):
    rep = _flat("rep", [("HOL", (5.0, 4.0))])
    cp = _flat("cp", [("HOL", (5.0, 4.0)), ("MUTFAK", (2.0, 4.0))])                 # the shared label sits on the axis of symmetry
    fr = BK.copy_frame(rep, cp, BK.params())
    assert fr.get("rotation_deg") is None and "ambiguous" in fr["reason"] and BK.to_plan(fr, (1.0, 1.0)) is None
    plain = _flat("rep2", []), _flat("cp2", [])                                    # no label at all and a rectangle: four fits
    fr2 = BK.copy_frame(*plain, BK.params())
    assert fr2.get("rotation_deg") is None and "no room label tells them apart" in fr2["reason"]


def test_typical_runs_record_the_frame_of_each_merged_copy(plain_rooms):
    lower = _flat("r1", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))], order=1)
    upper = _flat("r2", [("SALON", (2.5, 4.0)), ("MUTFAK", (7.5, 4.0))], order=3)
    runs, merged = BK.typical_runs([lower, upper], BK.params(), {})
    assert [m["region"] for m in merged] == ["r1"] and merged[0]["into"] == "r2"
    assert merged[0]["frame"]["rotation_deg"] == 0.0 and merged[0]["frame"]["shift"] == [0.0, 0.0]


OUTLINE = [(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)]
SHIFT = 2700.0          # the copy is drawn 27 m further down the sheet (0.01 m per unit)


def _side(text, point, place="sheet_text"):
    return {"kind": "street", "text": text, "point": list(point), "place": place, "entity": "E1", "layer": "T"}


def _sheets(copy_frame, other_block=False, place="sheet_text"):
    """One typical floor r6 (read) and its copy r4 (ignored, drawn 27 m lower on the sheet), each with the street name beside its
    plan; optionally the same name beside a plan r5 of another block (not built)."""
    below = (500.0, -300.0)                                                # 3 m under the plan (sheet units), in r6's frame
    regions = {"r6": {"side_texts": [_side("Elm Street", below, place)]},
               "r4": {"side_texts": [_side("Elm Street", (below[0], below[1] + SHIFT), place)]},
               "r5": {"side_texts": [_side("Elm Street", (-9000.0, 400.0), place)]}}
    merged = [{"region": "r4", "into": "r6", "level_id": "L1", "frame": copy_frame}]
    blocks = {"merged": merged if copy_frame is not None else [], "not_built": [{"region": "r5", "level_id": "L2", "block": "B"}]}
    if not other_block:
        regions.pop("r5")
    return {"completion": {"regions": regions}, "blocks": blocks}


def _frame(**kw):
    return dict({"into": "r6", "rotation_deg": 0.0, "mirrored": False, "shift": [0.0, -27.0], "rms_m": 0.0, "mpu": 0.01,
                 "into_mpu": 0.01, "by": "labels"}, **kw)


def _street(sheets, monkeypatch, own_place="sheet_text"):
    class Lvl:
        def __init__(self, b, lid, texts=None):
            self.outline = Polygon(OUTLINE)
    monkeypatch.setattr(C, "Level", Lvl)
    reg6 = {"id": "r6", "file": "plan.dwg", "page": 1, "transform_to_building": [0.01, 0.0, 0.0, 0.0, 0.01, 0.0]}
    side = {"L1": [dict(sp, at=[0.01 * sp["point"][0], 0.01 * sp["point"][1]])
                   for sp in [_side("Elm Street", (500.0, -300.0), own_place)]]}
    regs = {"L1": reg6}
    return C._street_records({"levels": []}, side, regs, C._copy_carriers(sheets, regs))


def test_a_street_name_beside_the_typical_floor_and_beside_its_ignored_copy_is_a_site_note(monkeypatch):
    recs = _street(_sheets(_frame()), monkeypatch)
    assert [(r["side"], r["name"]) for r in recs] == [("-y", "Elm Street")]
    ev = recs[0]["evidence"][0]
    assert ev["decided_by"] == "repeated_site_note" and ev["regions"] == 2 and ev["spread_m"] == 0.0 and ev["sheet_spread_m"] == 27.0
    assert K.check_site_streets(recs) == []


def test_without_the_copy_one_plan_says_nothing_about_a_repeat(monkeypatch):
    assert _street(_sheets(None), monkeypatch) == []                            # the rule of before the fix: one read plan, no site note


def test_the_same_text_on_another_blocks_plan_does_not_count(monkeypatch):
    assert _street(_sheets(None, other_block=True), monkeypatch) == []
    both = _street(_sheets(_frame(), other_block=True), monkeypatch)             # the copy counts, the other block's plan adds nothing
    assert both[0]["evidence"][0]["regions"] == 2


def test_a_copy_with_no_fit_or_a_text_that_does_not_agree_in_the_plans_frame_carries_nothing(monkeypatch):
    assert _street(_sheets({"into": "r6", "reason": "ambiguous"}), monkeypatch) == []
    assert _street(_sheets(_frame(shift=[0.0, -20.0])), monkeypatch) == []       # 7 m off in the building frame: a different text
    assert _street(_sheets(_frame()), monkeypatch, own_place="address") == []    # a number word: an address, never here
    sheets = _sheets(_frame(), place="address")
    assert _street(sheets, monkeypatch) == []


def test_the_contract_checks_the_frame_of_a_merged_copy():
    ok = {"into": "r2", "rotation_deg": 0.0, "mirrored": False, "shift": [0.0, 0.0], "mpu": 0.01, "into_mpu": 0.01}
    for frame, good in ((ok, True), ({"into": "r2", "reason": "ambiguous"}, True), ({"into": "r3", "reason": "x"}, False),
                        ({"into": "r2"}, False), (dict(ok, mirrored="no"), False)):
        rec = _record(frame)
        assert (not [p for p in K.check_blocks(rec) if "frame" in p]) is good, (frame, K.check_blocks(rec))


def _record(frame):
    return {"rule": "block_identity", "tags": ["A", "B"], "built": "B", "built_by": "code", "built_reason": "most plans",
            "built_margin": 0.0, "levels_count": 4,
            "plans": [{"region": "r1", "block": "B", "decided_by": "title", "margin": 0.5, "reason": "x", "built": True},
                      {"region": "r2", "block": "B", "decided_by": "title", "margin": 1.0, "reason": "title", "built": True}],
            "not_built": [], "typical": [], "merged": [{"region": "r1", "into": "r2", "level_id": "L1", "frame": frame}],
            "levels_moved": [], "undecided": [], "blocks": [{"tag": "B", "plans": ["r1", "r2"]}, {"tag": "A", "plans": []}],
            "open_point": {"key": BK.OPEN_POINT_KEY, "default": "B", "options": ["A", "B"], "question": "which?"}}
