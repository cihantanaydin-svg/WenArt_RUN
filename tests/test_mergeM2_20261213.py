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


# ---------------------------------------------------------------------------------------------------------------- (2)
from wenart.blender import exposed_roof as XR                      # noqa: E402
from wenart.levels import model as LM                              # noqa: E402
from wenart.levels import rules as LR                              # noqa: E402

STREET_L1 = {"street_storey": {"id": "L-1", "title_id": "L0", "changed": True}}      # round S5: the titled basement is the street


def _stack(levels, li=None, upper=(2.0, 0.0, 18.0, 10.0)):
    rect = lambda x0, y0, x1, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    low, high = levels[0]["id"], levels[1]["id"]
    building = {"levels": levels, "rooms": [{"id": "r0", "level_id": low, "room_type": "living", "polygon": rect(0, 0, 20, 10)},
                                            {"id": "r1", "level_id": high, "room_type": "bedroom", "polygon": rect(*upper)}],
                "walls": [], **({"level_inference": li} if li else {})}
    slabs = {"slabs": [{"id": f"sl_{high}", "above_level_id": high, "below_level_id": low, "z_top": levels[1]["elevation"],
                        "thickness": 0.2, "outline": rect(0, 0, 20, 10), "voids": []}]}
    return building, levels, slabs, {low: rect(0, 0, 20, 10), high: rect(*upper)}


def _levels(low_kind="basement", low_elev=-3.0, high_elev=0.0):
    return [{"id": "L-1", "label": "Bodrum Kat", "order": -1, "elevation": low_elev, "kind": low_kind},
            {"id": "L0", "label": "Zemin Kat", "order": 0, "elevation": high_elev, "kind": "floor"}]


def test_a_storey_at_or_above_the_street_storey_is_no_basement_whatever_its_title_says():
    levels = _levels(low_elev=0.0, high_elev=3.0)                    # S5: L-1 (titled basement) is the street storey, L0 over it
    assert LR.at_or_above_street(levels[0], levels, STREET_L1) and LR.at_or_above_street(levels[1], levels, STREET_L1)
    assert not LR.is_basement(levels[0], levels, STREET_L1)
    assert LR.is_basement(levels[0], levels, None) is True            # the title's ground (order 0) is the street when nothing says otherwise
    deeper = [{"id": "L-2", "order": -2, "elevation": -3.0, "kind": "basement"}] + levels
    assert LR.is_basement(deeper[0], deeper, STREET_L1)                # a storey below the street storey stays a basement
    assert not LR.is_basement(deeper[1], deeper, STREET_L1) and not LR.is_basement({"id": "x", "kind": "floor"}, deeper, STREET_L1)


def test_the_relabel_keeps_the_drawn_kind_and_the_title_and_says_why_and_is_idempotent():
    levels = _levels(low_elev=0.0, high_elev=3.0)
    deeper = [{"id": "L-2", "order": -2, "elevation": -3.0, "kind": "basement", "label": "Bodrum 2"}] + levels
    got = LR.relabel_street_basements(deeper, STREET_L1)
    assert [x["level_id"] for x in got] == ["L-1"] and got[0]["drawn_kind"] == "basement" and "street storey L-1" in got[0]["reason"]
    low = deeper[1]
    assert low["kind"] == "floor" and low["drawn_kind"] == "basement" and low["label"] == "Bodrum Kat"
    assert low["adjusted_by_ai"]["by"] == "code" and low["adjusted_by_ai"]["changed"] == {"kind": "basement"} and low["adjusted_by_ai"]["reason"]
    assert deeper[0]["kind"] == "basement" and "drawn_kind" not in deeper[0]      # the one below the street is untouched
    assert LR.relabel_street_basements(deeper, STREET_L1) == []                    # again: nothing changes
    assert LR.is_basement(deeper[0], deeper, STREET_L1)


def test_a_basement_titled_street_storey_gets_its_exposed_roof_finish_and_parapet_a_real_basement_does_not():
    levels = _levels(low_elev=0.0, high_elev=3.0)
    building, lv, slabs, outlines = _stack(levels, STREET_L1)
    got = XR.plan(building, lv, slabs, outlines)
    assert len(got["pieces"]) == 2 and got["left"] == [] and all(p["parapet_m"] > 10.0 for p in got["pieces"])
    # the same drawing with the basement BELOW the street storey: no roof finish, with the reason
    levels = _levels(low_elev=-3.0, high_elev=0.0)
    building, lv, slabs, outlines = _stack(levels, {"street_storey": {"id": "L0", "title_id": "L0", "changed": False}})
    got = XR.plan(building, lv, slabs, outlines)
    assert got["pieces"] == [] and "basement" in got["left"][0]["reason"]


def test_basements_lists_only_storeys_below_the_street_storey(monkeypatch):
    from wenart.blender import site as S
    monkeypatch.setattr(S, "light_wells", lambda *a, **k: ([], []))
    monkeypatch.setattr(S, "ground_z", lambda tm, x, y: 0.0)
    outline = [(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)]

    def run(levels, li, gl):
        b = {"site": {"ground": {}}, "level_inference": li, "levels": levels}
        return LM._basements(b, {}, gl, levels, outline, {}, {}, None)
    levels = _levels(low_elev=0.0, high_elev=3.0)
    assert run(levels, STREET_L1, levels[0]) == []                    # L-1 is the street storey: none below it
    deeper = [{"id": "L-2", "order": -2, "label": "Bodrum 2", "elevation": -3.0, "kind": "basement"}] + levels
    assert [x["level_id"] for x in run(deeper, STREET_L1, levels[0])] == ["L-2"]
    titled = [dict(levels[0], elevation=0.0), dict(levels[1])]
    assert run(titled, STREET_L1, titled[0]) == []                    # also by the title word BODRUM
    assert [x["level_id"] for x in run(_levels(), {"street_storey": {"id": "L0", "changed": False}}, _levels()[1])] == ["L-1"]


# ---------------------------------------------------------------------------------------------------------------- (3)
from pathlib import Path                                                   # noqa: E402

import yaml                                                                 # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_the_site_note_thresholds_are_pinned_between_defaults_yaml_and_the_module():
    from wenart.sheets import classify as CL
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    assert data["site_note"] == CL.SITE_NOTE
    assert set(CL.SITE_NOTE) == {"min_regions", "spread_m", "sheet_same_m", "reach_m"}


@pytest.mark.parametrize("way", ["ramp", "flight"])
def test_the_warning_of_an_unbuilt_way_down_names_the_way_the_entrance_record_says(monkeypatch, way):
    from wenart.blender import overrides as O
    from wenart.blender import site as S
    ent = {"opening_id": "d1", "level_id": "L0", "centre": (5.0, 0.0), "outward": (0.0, -1.0), "axis": "-y", "width": 1.0,
           "bottom": -1.0, "ground_z": 0.0, "rise": 0.0, "half_t": 0.1, "way_down_unbuilt": True,
           "record": {"door_id": "d1", "reached_by": way, "below_ground": True}}
    monkeypatch.setattr(S, "entrances", lambda *a, **k: [dict(ent)])
    monkeypatch.setattr(S, "main_facade", lambda *a, **k: {"axis": "-y", "opening_ids": ["d1"]})
    outline = [(0.0, 0.0), (10.0, 0.0), (10.0, 8.0), (0.0, 8.0)]
    b = {"levels": [{"id": "L0", "elevation": 0.0}], "walls": [], "openings": [], "rooms": [], "site": {}}
    out = S.inferred_site(b, b["levels"], {"kind": "flat", "z": {"+x": 0.0, "-x": 0.0, "+y": 0.0, "-y": 0.0}}, outline, {"L0": outline}, [], "inferred",
                          O.site_options(b, "auto"), True)
    msgs = [w for w in out["warnings"] if "no steps, path or forecourt at d1" in w]
    assert len(msgs) == 1 and f"({way})" in msgs[0], out["warnings"]
    assert out["steps"] == [] and out["paths"] == []                      # nothing is built for it (it is no built entrance)
    assert out["main"]["opening_ids"] == ["d1"]                           # the main facade sees it
