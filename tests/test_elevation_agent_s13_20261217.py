"""Structure round S13 (17 Dec 2026, "use of AI models"): the drawn elevation through the reasoning reader's harness.

A synthetic elevation DXF is the drawing; its stored reading is a building whose floors are assumed or measured. An ``elevation_feature``
proposal is resolved to the rule reader's items (``es_...`` ids), measured against the drawn lines and level marks (verify), applied
(heights pinned, shape deltas written) and its schema, packet and questions are the harness's. A site sheet is not an elevation.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
import yaml

from wenart.reading_agent import params as agent_params
from wenart.reading_agent import schemas as SC
from wenart.reading_agent import verify as V
from wenart.reading_agent.source import Source
from wenart.sheets import elevation_shape as ES
from wenart.sheets import titles as T
from wenart.synthetic import elevation as SE

ROOT = Path(__file__).resolve().parents[1]
SPEC = {"floors": [0.0, 3.0, 6.0, 9.0], "top": 12.0, "parapet": 1.0, "balconies": [(1, 0.5, 3.0)], "slab_overhang": 0.0}


def _source(tmp_path, floors=(0.0, 2.7, 5.4, 8.1), source="assumed_default", datum=0.0, spec=None):
    """A Source whose reading is a four-storey building (the floors and where their heights come from are the arguments) and whose
    one region is the synthetic elevation drawn into ``converted/e.dxf``."""
    conv = tmp_path / "reading" / "converted"
    conv.mkdir(parents=True)
    SE.draw_elevation(conv / "e.dxf", dict(SPEC, **(spec or {})))
    reg = ES.region_from_dxf(conv / "e.dxf", "e.dxf", cls="elevation")
    levels = [{"id": f"L{i}", "order": i, "elevation": z, "ceiling_height": 2.7, "elevation_source": source} for i, z in enumerate(floors)]
    building = {"project": {"name": "syn"}, "levels": levels, "walls": [], "openings": [], "rooms": [], "slabs": [], "furniture": [],
                "site": {"outdoor_spaces": [], "plinth": {"top_z": -0.5}}}
    sheets = {"regions": [{"id": "r1", "file": "e.dxf", "page": 1, "class": "elevation", "box": list(reg.box), "metres_per_unit": reg.metres_per_unit,
                           "title": None, "features": {"entities": 99}}],
              "levels": [], "heights": {"datum": {"relative": datum}}}
    return Source("syn", building, sheets, tmp_path / "reading", tmp_path)


def _ctx(src):
    return V.Ctx(src, {"regions": [{"id": "r1", "class": "elevation", "features": {}}]}, [], agent_params())


def _prop(pid, points, feature, level, **extra):
    return {"id": pid, "kind": "elevation_feature", "points_at": points, "answer": dict({"feature": feature, "level": level}, **extra),
            "reason": "test", "confidence": 0.8}


def _line_id(src, z):
    rec = next(iter(src.elevations().values()))
    return next(s["id"] for s in rec["storey_lines"] if abs(s["z"] - z) < 0.05)


def test_the_new_params_are_pinned_to_the_defaults():
    from wenart.reading_agent import BUILTIN

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["reading_agent"]
    for k in ("elevation_line_tol_m", "elevation_line_min_m", "elevation_mark_reach_m", "elevation_ground_tol_m", "elevation_roof_tol_m",
              "elevation_zoom_m", "elevation_views_max", "elevation_image_px", "elevation_pin_floors_min",
              "elevation_ground_plinth_tol_m", "elevation_ground_range_pad_m", "elevation_ground_profile_band_m",
              "elevation_ground_confidence", "elevation_line_pad_m", "elevation_view_pad_m", "elevation_picture_pad_m", "elevation_strip_width_m",
              "elevation_region_entities_min"):
        assert BUILTIN[k] == block[k]


def test_the_schema_knows_the_kind_and_refuses_a_number():
    assert "elevation_feature" in SC.KINDS and "elevation_feature" in SC.EXAMPLES
    assert SC.problems({"model": "m", "round": 1, "project": "p", "proposals": [SC.EXAMPLES["elevation_feature"]]}) == []
    bad = dict(SC.EXAMPLES["elevation_feature"], answer={"feature": "storey_line", "level": "L1", "z": 3.0})
    assert SC.problems({"model": "m", "round": 1, "project": "p", "proposals": [bad]})
    assert "elevation_feature" in SC.format_md()


def test_the_source_resolves_every_item_of_a_view(tmp_path):
    src = _source(tmp_path)
    views = src.elevations()
    assert len(views) == 1
    rec = next(iter(views.values()))
    ids = [rec["id"], rec["roof"]["id"], rec["ground"]["id"] if rec.get("ground") else None, rec["parapet"]["id"]] \
        + [s["id"] for s in rec["storey_lines"]] + [b["id"] for b in rec["balconies"]] + [b["id"] for b in rec["silhouette"]]
    for i in [x for x in ids if x]:
        t = src.resolve(i)
        assert t.kind == "elevation_item" and t.region == "r1"
    with pytest.raises(Exception):
        src.resolve("es_r1_nothing_999")


def test_a_storey_line_on_an_assumed_floor_is_accepted_inferred_and_measured(tmp_path):
    src = _source(tmp_path)                           # L1 is assumed at 2.7 m, the drawn line stands at 3.0 m
    cx = _ctx(src)
    v = V.verdict_of(cx, _prop("p1", [_line_id(src, 3.0)], "storey_line", "L1"))
    assert v["verdict"] == V.FROM_DOCUMENTS, v["message"]          # the level mark +3.00 prints the line's height
    assert v["effect"]["mark"] and v["changes_draft"]
    from wenart.schema import contracts as K
    assert K.check_elevation_effect(v["effect"]) == []
    assert K.check_elevation_effect(dict(v["effect"], feature="wall"))
    cx.p["elevation_mark_reach_m"] = -1.0                          # no level mark prints it: nothing contradicts it, it is inferred
    v = V.verdict_of(cx, _prop("p1", [_line_id(src, 3.0)], "storey_line", "L1"))
    assert v["verdict"] == V.INFERRED, v["message"]
    e = v["effect"]
    assert e["op"] == "elevation_feature" and e["order"] == 1 and abs(e["z_building"] - 3.0) < 0.05 and abs(e["delta_m"] - 0.3) < 0.05
    assert any(c["name"] == "level_floor_is_assumed" for c in v["checks"])


def test_a_storey_line_on_a_floor_the_reading_has_is_from_documents(tmp_path):
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    v = V.verdict_of(_ctx(src), _prop("p1", [_line_id(src, 6.0)], "storey_line", "L2"))
    assert v["verdict"] == V.FROM_DOCUMENTS and not v["changes_draft"]


def test_a_storey_line_against_a_measured_floor_is_rejected_with_the_measurement(tmp_path):
    src = _source(tmp_path, floors=(0.0, 2.7, 5.4, 8.1), source="section")
    v = V.verdict_of(_ctx(src), _prop("p1", [_line_id(src, 3.0)], "storey_line", "L1"))
    assert v["verdict"] == V.REJECTED
    assert "measured" in v["message"] and "2.70" in v["message"]


def test_the_order_of_the_storeys_is_checked(tmp_path):
    src = _source(tmp_path, floors=(0.0, 2.7, 5.4, 8.1), source="assumed_default")
    src.levels["L0"]["elevation_source"] = "section"       # L0 is measured at 0.0: a line at 9.0 as the floor of L1 is fine, a line at -3 is not
    v = V.verdict_of(_ctx(src), _prop("p1", [_line_id(src, 9.0)], "storey_line", "L0"))
    assert v["verdict"] == V.REJECTED


def test_a_wrong_feature_for_the_id_is_rejected(tmp_path):
    src = _source(tmp_path)
    rec = next(iter(src.elevations().values()))
    v = V.verdict_of(_ctx(src), _prop("p1", [rec["roof"]["id"]], "parapet", "none"))
    assert v["verdict"] == V.REJECTED and "roof_line" in v["message"]


def test_a_roof_type_the_drawing_contradicts_is_rejected(tmp_path):
    src = _source(tmp_path, spec={"roof": "flat"} if False else None)
    rec = next(iter(src.elevations().values()))
    other = "curved" if rec["roof"]["type"] != "curved" else "flat"
    v = V.verdict_of(_ctx(src), _prop("p1", [rec["roof"]["id"]], "roof_line", "none", roof_type=other))
    assert v["verdict"] == V.REJECTED and rec["roof"]["type"] in v["message"]
    ok = V.verdict_of(_ctx(src), _prop("p2", [rec["roof"]["id"]], "roof_line", "none", roof_type=rec["roof"]["type"]))
    assert ok["verdict"] != V.REJECTED


def test_a_balcony_is_measured_and_recorded_as_a_shape_delta(tmp_path):
    from wenart.ingest import agent_reading as AGR
    from wenart.schema import contracts as K

    src = _source(tmp_path)
    rec = next(iter(src.elevations().values()))
    bid = rec["balconies"][0]["id"]
    v = V.verdict_of(_ctx(src), _prop("p1", [bid], "balcony", "L1"))
    assert v["verdict"] == V.FROM_DOCUMENTS
    dec = {"id": "p1", "kind": "elevation_feature", "effect": v["effect"], "label": "from_documents", "model": "m", "round": 1, "reason": "r"}
    building = {"levels": [], "site": {}}
    out = AGR.apply_elevation(building, dec, agent_params())
    assert out["outcome"] == "recorded"
    assert K.check_shape_deltas(building["shape_deltas"]) == []
    assert building["shape_deltas"][0]["kind"] == "balcony" and building["shape_gaps"][0]["kind"] == "shape_gap"


def test_a_box_with_no_drawn_line_is_rejected(tmp_path):
    src = _source(tmp_path)
    rec = next(iter(src.elevations().values()))
    src.images = {"v": {"name": "v", "file": "e.dxf", "window": [rec["body"]["x0_units"] - 100, 0, rec["body"]["x1_units"] + 100, 10000],
                        "size": [1000, 1000], "banner_px": 34, "region": "r1"}}
    v = V.verdict_of(_ctx(src), _prop("p1", ["image:v:500,500,520,520"], "storey_line", "L1"))
    assert v["verdict"] == V.REJECTED


def test_the_accepted_storey_lines_pin_the_pitch_and_the_heights(tmp_path):
    from wenart.ingest import agent_reading as AGR
    from wenart.sheets import heights as HT

    src = _source(tmp_path)
    cx = _ctx(src)
    decs = []
    for i, z in ((1, 3.0), (2, 6.0), (3, 9.0)):
        v = V.verdict_of(cx, _prop(f"p{i}", [_line_id(src, z)], "storey_line", f"L{i}"))
        assert v["verdict"] != V.REJECTED, v["message"]
        decs.append({"id": f"p{i}", "kind": "elevation_feature", "effect": v["effect"], "label": "inferred", "verdict": v["verdict"],
                     "model": "m", "round": 1, "reason": "r"})
    pins = {"decisions": decs}
    got = AGR.elevation_pitch(pins)
    assert got and abs(got["pitch_m"] - 3.0) < 0.05 and got["decisions"] == ["p1", "p2", "p3"]
    # one decision alone pins nothing
    assert AGR.elevation_pitch({"decisions": decs[:1]}) is None
    warnings: list = []
    outs = AGR.elevation_outcomes(pins, got, True, warnings)
    assert [o["outcome"] for o in outs] == ["applied"] * 3 and warnings
    heights = {"levels": [{"level_id": f"L{i}", "floor_z": {"method": "assumed", "value": 2.7 * i}, "ceiling_height": {"method": "assumed"}}
                          for i in range(4)], "slabs": []}
    base = [{"id": f"L{i}", "order": i} for i in range(4)]
    lines = HT.apply_pitch(heights, base, got["pitch_m"], 0.2, "e.dxf", "the reasoning reader's storey lines", rule=AGR.ELEVATION_PITCH_RULE,
                           evidence=got["evidence"])
    assert lines and abs(heights["levels"][3]["floor_z"]["value"] - 9.0) < 0.2
    assert any(x.get("rule") == AGR.ELEVATION_PITCH_RULE for x in heights["levels"][3]["floor_z"]["evidence"])


def test_the_sheets_stage_pins_the_agents_pitch_before_the_rule_readers():
    text = (ROOT / "wenart" / "sheets" / "__init__.py").read_text(encoding="utf-8")
    a, b = text.index("AGR.elevation_pitch(pins)"), text.index("ESH.pitch_from_regions")
    assert a < b and "AGR.elevation_outcomes" in text


def test_a_ground_line_writes_the_drawn_ground_and_the_terrain_keeps_it():
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR

    building = {"levels": [], "site": {"ground": {"surface": {"kind": "tin", "points": [[0, 0, -2.6], [5, 0, -2.7], [0, 5, -2.7], [13, 5, -2.7]]}}}}
    for side, z in (("south", -2.5), ("east", -2.7)):
        e = {"op": "elevation_feature", "feature": "ground_line", "side": side, "view": f"es_r2_{side}", "z_building": z, "plinth_top": -3.0,
             "evidence": [], "region": "r2"}
        out = AGR.apply_elevation(building, {"id": f"g_{side}", "kind": "elevation_feature", "effect": e, "model": "m", "round": 1,
                                             "reason": "r", "label": "from_documents"}, agent_params())
        assert out["outcome"] == ("recorded" if side == "south" else "applied")     # written at once, built from the second confirmed side
    assert S.drawn_ground_wins(building["site"]["ground"])
    t = S.terrain_model(building, [[0, 0], [10, 0], [10, 10], [0, 10]])
    assert t["kind"] == "sides" and abs(t["z"]["-y"] - -2.5) < 1e-6 and abs(t["z"]["+x"] - -2.7) < 1e-6
    one = {"levels": [], "site": {"ground": {"surface": building["site"]["ground"]["surface"], "levels": building["site"]["ground"]["levels"][:1]}}}
    assert not S.drawn_ground_wins(one["site"]["ground"])         # one side is no grade: the surface of marks stays


def test_a_region_class_of_a_site_sheet_is_confirmed_and_an_elevation_answer_rejected(tmp_path):
    src = _source(tmp_path)
    rows = [type("T", (), {"text": t}) for t in ()]

    class Row(dict):
        pass
    cx = _ctx(src)
    cx.texts_of_region = lambda rid, limit=3000: [{"text": "A BLOK 19581 OTURUM 172 M2 NORMAL 253 M2"}, {"text": "B BLOK 19582 OTURUM 206 M2 NORMAL 289 M2"}]
    cx.src.regions["r1"]["class"] = "other"
    cx.regions["r1"]["class"] = "other"
    ok = V.verdict_of(cx, {"id": "p1", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "site_plan"}, "reason": "t", "confidence": 0.9})
    assert ok["verdict"] == V.FROM_DOCUMENTS and any(c["name"] == "block_area_table" for c in ok["checks"])
    bad = V.verdict_of(cx, {"id": "p2", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "elevation"}, "reason": "t", "confidence": 0.9})
    assert bad["verdict"] == V.REJECTED and "site sheet" in bad["message"]


def test_the_packet_asks_each_view_its_typed_question(tmp_path):
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import questions as QS

    src = _source(tmp_path)
    rows = DR.elevation_rows(src)
    assert len(rows) == 1 and rows[0]["storey_lines"] and rows[0]["roof"]["id"]
    draft = {"elevations": rows, "regions": [{"id": "r1", "class": "elevation", "features": {"entities": 99}}], "self_check": {"findings": []},
             "loop_findings": {"rows": []}, "per_level": {}, "levels": [], "stairs": [], "completions": []}
    qs = QS.build(src, draft, agent_params())
    q = next(x for x in qs if x["kind"] == "elevation_view")
    assert q["answer_kind"] == "elevation_feature" and q["points_at"] == [rows[0]["id"]] and "storey_line" in q["options"]


def _mark_id(src, value):
    rec = next(iter(src.elevations().values()))
    return next(m["id"] for m in rec["marks"] if abs(m["value"] - value) < 0.01)


def test_a_roof_spring_mark_at_a_drawn_line_is_accepted_and_becomes_the_eaves(tmp_path):
    from wenart.ingest import agent_reading as AGR

    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section", spec={"parapet": 0.0, "cornice": (0.6, 1.0)})
    cx = _ctx(src)
    ref = _mark_id(src, 12.0)
    # the mark of the cornice top: a drawn horizontal line stands at its height
    v = V.verdict_of(cx, _prop("p1", [ref], "roof_spring", "none", part="spring"))
    assert v["verdict"] == V.FROM_DOCUMENTS, v["message"]
    assert any(c["name"] == "drawn_line_at_the_mark" and c["ok"] for c in v["checks"]) and abs(v["effect"]["z_building"] - 12.0) < 0.05
    dec = {"id": "p1", "kind": "elevation_feature", "effect": v["effect"], "label": "from_documents", "model": "m", "round": 1, "reason": "r"}
    building = {"roof": {"type": "flat", "eaves_height": {"value": 12.0, "method": "assumed"}}, "site": {}}
    out = AGR.apply_elevation(building, dec, agent_params())
    assert out["outcome"] == "applied" and abs(building["roof"]["eaves_from_elevation"]["value"] - 12.0) < 0.05
    from wenart.blender import roof as R
    new, note = R.elevation_eaves(building["roof"])
    assert abs(new["eaves_height"]["value"] - 12.0) < 0.05 and note["field"] == "eaves_from_elevation"
    # a mark under the top floor line is no part of the roof profile
    low = V.verdict_of(cx, _prop("p2", [_mark_id(src, 3.0)], "roof_spring", "none"))
    assert low["verdict"] == V.REJECTED and "roof profile" in low["message"]
    # an elevation item cannot stand for a spring: the reader points at the mark text
    rec = next(iter(src.elevations().values()))
    bad = V.verdict_of(cx, _prop("p3", [rec["roof"]["id"]], "roof_spring", "none"))
    assert bad["verdict"] == V.REJECTED


def test_a_ground_line_with_a_mark_text_that_prints_another_height_is_rejected(tmp_path):
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    rec = next(iter(src.elevations().values()))
    gid = rec["ground"]["id"]
    ok = V.verdict_of(_ctx(src), _prop("p1", [gid, _mark_id(src, 0.0)], "ground_line", "none", side="south"))
    assert ok["verdict"] != V.REJECTED, ok["message"]
    bad = V.verdict_of(_ctx(src), _prop("p2", [gid, _mark_id(src, 3.0)], "ground_line", "none", side="south"))
    assert bad["verdict"] == V.REJECTED and "prints" in bad["message"]


def test_a_ground_line_that_the_building_contradicts_is_rejected_with_the_distance(tmp_path):
    """Review S13 pass 1 R1 (real13: the cornice top mark named as the ground was accepted from_documents at z +14.70 m over the plinth)."""
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    rec = next(iter(src.elevations().values()))
    cx = _ctx(src)
    # the +12.00 mark stands at the top of the drawing (a drawn line stands there): it is no ground, the plinth top is -0.5
    top = V.verdict_of(cx, _prop("w1", [_mark_id(src, 12.0)], "ground_line", "none", side="south"))
    assert top["verdict"] == V.REJECTED and "plinth" in top["message"] and "+12.50" in top["message"], top["message"]
    assert any(c["name"] == "near_the_plinth" and not c["ok"] for c in top["checks"])
    # the drawn ground line itself, near the plinth: accepted, and not from_documents without a mark that is not the pointed text
    own = V.verdict_of(cx, _prop("w2", [rec["ground"]["id"]], "ground_line", "none", side="south"))
    assert own["verdict"] != V.REJECTED, own["message"]
    # a ground mark of the view that says another height rejects the line
    ground_mark = next(m for m in rec["marks"] if abs(m["value"] - 3.0) < 0.01)
    ground_mark["kind"] = "ground"
    mism = V.verdict_of(cx, _prop("w3", [rec["ground"]["id"]], "ground_line", "none", side="south"))
    assert mism["verdict"] == V.REJECTED and "ground mark" in mism["message"], mism["message"]
    # a plan ground point at the line's height confirms it as drawn
    ground_mark["kind"] = None
    src.building["site"]["ground"] = {"points": [{"x": 0, "y": 0, "z": 0.0, "kind": "ground_mark"}]}
    conf = V.verdict_of(cx, _prop("w4", [rec["ground"]["id"]], "ground_line", "none", side="south"))
    assert conf["verdict"] == V.FROM_DOCUMENTS and any(c["name"] == "ground_mark_confirms" and c["ok"] for c in conf["checks"])
    src.building["site"]["ground"] = {}
    cx.p = dict(cx.p, elevation_mark_reach_m=-1.0)               # no level mark reaches the line: nothing but the drawn line itself stands there
    inferred = V.verdict_of(cx, _prop("w5", [rec["ground"]["id"]], "ground_line", "none", side="south"))
    assert inferred["verdict"] == V.INFERRED


def test_the_ground_rule_numbers_are_pinned_to_the_defaults():
    from wenart.blender import site as S

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["ground_from_elevation"]
    assert S.GROUND_FROM_ELEVATION_RULE == block and S.ground_from_elevation_params() == block
    assert S.ground_from_elevation_params({"sides_min": 3})["sides_min"] == 3


def _ground_building(marks):
    walls = [{"id": "w1", "start": [0, 0], "end": [10, 0]}, {"id": "w2", "start": [10, 0], "end": [10, 10]},
             {"id": "w3", "start": [10, 10], "end": [0, 10]}, {"id": "w4", "start": [0, 10], "end": [0, 0]}]
    return {"levels": [{"id": "L0", "order": 0, "elevation": -3.0}], "walls": [dict(w, level_id="L0") for w in walls],
            "site": {"ground": {"surface": {"kind": "tin", "points": [list(m) for m in marks]}}}}


def _ground_decision(side, z, pid=None):
    e = {"op": "elevation_feature", "feature": "ground_line", "side": side, "view": f"es_r2_{side}", "z_building": z, "plinth_top": -3.0,
         "evidence": [], "region": "r2", "item": f"es_r2_{side}_ground_001"}
    return {"id": pid or f"g_{side}", "kind": "elevation_feature", "effect": e, "model": "m", "round": 1, "reason": "r", "label": "from_documents"}


def test_the_terrain_keeps_the_marks_of_a_side_the_drawn_ground_contradicts():
    """Review S13 pass 1 R2: both are drawn; a side whose drawn ground disagrees with its marks is not replaced, the conflict is listed."""
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR

    marks = [(5, -3, -2.6), (13, 5, -2.7), (5, 13, -3.1), (-3, 5, -3.3)]     # the marks of the four sides, all within 0.5 m of -2.6 to -3.3
    building = _ground_building(marks)
    outs = {}
    for side, z in (("south", -2.5), ("east", -2.7), ("north", -3.2), ("west", -6.5)):    # the west line is 3.2 m from its mark
        outs[side] = AGR.apply_elevation(building, _ground_decision(side, z), agent_params())
    assert outs["south"]["outcome"] == "recorded" and "ground_level" in outs["south"]["changed"]     # written, not built: one confirmed side only
    assert outs["east"]["outcome"] == "applied" and outs["west"]["outcome"] == "recorded"           # the second confirmed side builds both
    assert building["ground_conflicts"][0]["facade"] == "west" and building["ground_conflicts"][0]["worst_m"] > 3.0
    assert any(g["feature"] == "ground_line" and g["facade"] == "west" for g in building["shape_gaps"])
    assert [x["side"] for x in building["site"]["ground"]["levels"]] == ["south", "east", "north"]
    t = S.terrain_model(building, [[0, 0], [10, 0], [10, 10], [0, 10]])
    from wenart.levels import terrain as LT
    west_marks = LT.surface_z(building["site"]["ground"]["surface"], -0.5, 5.0)
    assert abs(t["z"]["-y"] - -2.5) < 1e-6 and abs(t["z"]["+x"] - -2.7) < 1e-6 and abs(t["z"]["-x"] - west_marks) < 1e-6   # west keeps the marks' ground
    assert any("replaces the terrain surface" in w and "->" in w for w in t["warnings"])
    # a side written with a contradicting level directly (an older reading): the terrain keeps the marks there and lists the conflict
    lv = building["site"]["ground"]["levels"]
    lv.append({"side": "west", "z": {"value": -6.5, "method": "derived"}, "rule": "ground_from_elevation", "decision": "g_west"})
    t = S.terrain_model(building, [[0, 0], [10, 0], [10, 10], [0, 10]])
    assert abs(t["z"]["-x"] - west_marks) < 1e-6 and t["ground_conflicts"][0]["side"] == "west" and any("ground conflict" in w for w in t["warnings"])
    # too few agreeing sides: the surface of the marks stays whole
    one = _ground_building(marks)
    AGR.apply_elevation(one, _ground_decision("south", -2.5), agent_params())
    t1 = S.terrain_model(one, [[0, 0], [10, 0], [10, 10], [0, 10]])
    assert t1["kind"] == "tin"


def _vault_roof(eaves=10.8):
    return {"type": "vault", "eaves_height": {"value": eaves, "method": "vector", "evidence": [{"entity": "ARC:AAA1", "method": "vector"}]},
            "vault": {"profile": [(0.0, eaves), (3.0, eaves + 2.2), (6.0, eaves + 2.65), (9.0, eaves + 2.2), (12.0, eaves)], "span_axis": "x", "chord_m": 12.0},
            "overhang": {"value": 0.0, "method": "vector"}}


def test_a_roof_spring_that_contradicts_the_drawn_eaves_is_a_conflict_and_the_build_is_unchanged(tmp_path):
    """Review S13 pass 1 R3: a vault with vector eaves, an elevation spring 0.9 m higher: a conflict finding with both values, the build not changed;
    decided for the elevation, the build takes it."""
    from wenart.blender import roof as R
    from wenart.ingest import agent_reading as AGR

    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section", spec={"parapet": 0.0, "cornice": (0.6, 1.0)})
    src.building["roof"] = _vault_roof(10.8)
    cx = _ctx(src)
    ref = _mark_id(src, 12.0)
    v = V.verdict_of(cx, _prop("c1", [ref], "roof_spring", "none", part="spring"))
    assert v["verdict"] == V.INFERRED and v["effect"]["conflict"]["section_ids"] == ["ARC:AAA1"] and not v["effect"]["conflict"]["decided"], v["message"]
    assert abs(v["effect"]["conflict"]["difference_m"] - 1.2) < 0.06 and "conflict" in v["message"]
    building = {"roof": _vault_roof(10.8), "site": {}}
    dec = {"id": "c1", "kind": "elevation_feature", "effect": v["effect"], "label": "inferred", "model": "m", "round": 1, "reason": "r"}
    out = AGR.apply_elevation(building, dec, agent_params())
    assert out["outcome"] == "recorded" and "eaves_from_elevation" not in building["roof"]
    assert building["roof_conflicts"][0]["section_z"] == 10.8 and building["roof_conflicts"][0]["elevation_z"] == v["effect"]["z_building"]
    assert any(g["feature"] == "roof_spring" for g in building["shape_gaps"])
    before = R.derive(building["roof"], {"levels": [], "walls": []})
    assert abs(min(z for _u, z in building["roof"]["vault"]["profile"]) - 10.8) < 1e-9
    # a re-apply replaces the decision's gap, it does not double it (review M2)
    AGR.apply_elevation(building, dec, agent_params())
    assert sum(1 for g in building["shape_gaps"] if g["decision"] == "c1") == 1 and len(building["roof_conflicts"]) == 1
    # the reader decides for the elevation: the build takes it, the vault's eaves end points move, the apex stays
    v2 = V.verdict_of(cx, _prop("c2", [ref], "roof_spring", "none", part="spring", prefer="elevation"))
    assert v2["verdict"] == V.INFERRED and v2["effect"]["conflict"]["decided"]
    dec2 = {"id": "c2", "kind": "elevation_feature", "effect": v2["effect"], "label": "inferred", "model": "m", "round": 1, "reason": "r"}
    b2 = {"roof": _vault_roof(10.8), "site": {}}
    assert AGR.apply_elevation(b2, dec2, agent_params())["outcome"] == "applied" and b2["roof"]["eaves_from_elevation"]["decided"]
    prof, text = R.vault_profile_eaves([(u, z) for u, z in b2["roof"]["vault"]["profile"]], b2["roof"]["eaves_from_elevation"]["value"])
    assert abs(min(z for _u, z in prof) - b2["roof"]["eaves_from_elevation"]["value"]) < 1e-9 and abs(max(z for _u, z in prof) - 13.45) < 1e-9, text
    new, note = R.elevation_eaves(b2["roof"])
    assert abs(new["eaves_height"]["value"] - b2["roof"]["eaves_from_elevation"]["value"]) < 1e-6 and note["field"] == "eaves_from_elevation"
    # an undecided key written by the sheets stage keeps the drawn eaves (the conflict is listed, as before)
    undec = dict(b2["roof"], eaves_from_elevation=dict(b2["roof"]["eaves_from_elevation"], decided=False))
    assert R.elevation_eaves(undec)[1]["field"] == "conflict"


def test_the_roof_conflict_is_a_reader_question(tmp_path):
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import questions as QS

    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section", spec={"parapet": 0.0, "cornice": (0.6, 1.0)})
    src.building["roof"] = _vault_roof(10.8)
    rows = DR.elevation_rows(src)
    assert rows[0]["roof_eaves_drawn"]["value"] == 10.8
    from wenart.reading_agent import shape as SH
    rec = next(iter(src.elevations().values()))
    assert SH.spring_candidates(src, rec, agent_params()) == []          # +12.00 is the top floor line here: no mark stands above it
    top = {"id": _mark_id(src, 12.0), "text": "+12.00", "printed": 12.0, "z": 12.0}
    rows[0]["roof_springs"] = [top]                                     # a mark above the top floor and under the ridge (real13: +14.20)
    draft = {"elevations": rows, "regions": [{"id": "r1", "class": "elevation", "features": {"entities": 99}}], "self_check": {"findings": []},
             "loop_findings": {"rows": []}, "per_level": {}, "levels": [], "stairs": [], "completions": []}
    qs = QS.build(src, draft, agent_params())
    q = next(x for x in qs if x["kind"] == "elevation_roof_conflict")
    assert q["answer_kind"] == "elevation_feature" and q["draft_answer"]["default"] == "keep_section" and q["draft_answer"]["section"]["ids"] == ["ARC:AAA1"]
    assert q["points_at"] == [q["draft_answer"]["elevation"]["id"]] and "roof_spring" in q["options"]
    assert "roof_spring" in next(x for x in qs if x["kind"] == "elevation_view")["options"]
    assert SC.OPTIONAL["elevation_feature"]["prefer"]


def test_every_number_of_the_round_is_a_named_default():
    """Review S13 pass 1 R4: the numbers the review found unnamed are keys of the defaults block and their BUILTIN copy (one accessor each)."""
    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["elevation"]
    for k in ("mark_word_dy_text_h", "mark_word_dx_text_h", "facade_depth_reach_m", "plinth_floor_margin_m", "balcony_storey_tol_m",
              "opening_sill_band_m", "opening_top_pad_m", "site_area_classes_min", "site_area_texts_min"):
        assert k in block
    from wenart.reading_check import elevation as EL
    assert ES.params()["mark_word_dx_text_h"] == 14.0 and EL.params()["opening_sill_band_m"] == 0.3
    import inspect
    from wenart.reading_agent import verify as VV
    assert "_site_area_params()" in inspect.getsource(VV.v_region_class)
    assert VV._site_area_params() == (block["site_area_classes_min"], block["site_area_texts_min"])
    with pytest.raises(TypeError):
        T.site_area_sheet([])            # no third unpinned copy of the thresholds in the function's own defaults


def test_a_reapply_of_a_recorded_feature_does_not_double_its_gap():
    """Review S13 pass 1 M2: ``shape_deltas`` removed a decision's earlier row on a re-apply, ``shape_gaps`` did not."""
    from wenart.ingest import agent_reading as AGR

    e = {"op": "elevation_feature", "feature": "balcony", "side": "south", "view": "es_r2_south", "region": "r2", "z_building": 3.0, "evidence": [],
         "item_row": {"z0": 3.0}}
    dec = {"id": "b1", "kind": "elevation_feature", "effect": e, "model": "m", "round": 1, "reason": "r", "label": "from_documents"}
    building: dict = {}
    for _ in range(2):
        assert AGR.apply_elevation(building, dec, agent_params())["outcome"] == "recorded"
    assert len(building["shape_gaps"]) == 1 and len(building["shape_deltas"]) == 1


def test_the_records_the_round_writes_have_contracts_and_a_broken_one_is_refused():
    """Review S13 pass 1 R5: ground levels, the eaves key, shape gaps, conflict rows, the draft's view rows and the elevation questions."""
    from wenart.ingest import agent_reading as AGR
    from wenart.schema import contracts as K

    building = _ground_building([(5, -3, -2.6)])
    assert AGR.apply_elevation(building, _ground_decision("south", -2.5), agent_params())["outcome"] == "applied"
    assert K.check_ground_levels(building["site"]["ground"]["levels"]) == []
    bad = dict(building["site"]["ground"]["levels"][0], z={"value": "high", "method": "derived", "confidence": 3})
    assert K.check_ground_levels([bad]) and K.check_ground_levels([dict(bad, z={"value": 1.0, "method": "d", "confidence": 0.5}, side="up")])
    assert K.check_eaves_from_elevation({"value": 11.7, "kind": "spring", "evidence": [], "decided": True, "decided_by": "agent", "decision": "p", "inferred": True}) == []
    assert K.check_eaves_from_elevation({"value": "x", "kind": "spring"}) and K.check_eaves_from_elevation({"value": 1.0, "kind": "spring", "decided_by": "agent"})
    assert K.check_shape_gaps([{"kind": "shape_gap", "severity": "minor", "feature": "balcony", "decision": "b", "message": "m"}]) == []
    assert K.check_shape_gaps([{"kind": "shape_gap", "severity": "minor", "feature": "wing", "decision": "b", "message": "m"}])
    assert K.check_conflict_rows([{"kind": "roof_eaves_conflict", "severity": "major", "decision": "c", "message": "m", "elevation_z": 11.7,
                                   "section_z": 10.8, "section_ids": [], "default": "keep_section"}], "roof_eaves_conflict", "roof_conflicts") == []
    assert K.check_conflict_rows([{"kind": "roof_eaves_conflict", "severity": "major", "decision": "c", "message": "m", "elevation_z": 11.7,
                                   "section_z": 10.8, "section_ids": [], "default": "use_elevation"}], "roof_eaves_conflict", "roof_conflicts")
    assert K.check_elevation_rows([{"id": "es_a", "region": "r1", "storey_lines": [{"id": "s", "floor": True}], "roof": {"id": "r", "type": "flat"},
                                    "marks": [{"id": "t", "value": 1.0}], "roof_springs": [], "roof_eaves_drawn": None}]) == []
    assert K.check_elevation_rows([{"id": "es_a", "region": "r1", "roof": {"id": "r", "type": "gable"}}])
    q = {"kind": "elevation_roof_conflict", "points_at": ["TEXT:1"], "answer_kind": "elevation_feature", "options": ["keep_section", "roof_spring"],
         "draft_answer": {"section": {"z": 10.8, "ids": []}, "elevation": {"z": 11.7, "id": "TEXT:1"}, "default": "keep_section"}}
    assert K.check_elevation_questions([q]) == [] and K.check_elevation_questions([dict(q, options=["keep_section"])])
    # a writer that would write a broken record fails the outcome, it does not write it
    e = {"op": "elevation_feature", "feature": "balcony", "side": "south", "view": "v", "region": "r", "z_building": 1.0, "evidence": []}
    d = {"id": "", "kind": "elevation_feature", "effect": e, "model": "m", "round": 1, "reason": "r", "label": "from_documents"}
    assert AGR.apply_elevation({}, d, agent_params())["outcome"] == "failed"


def test_a_broken_shape_gap_is_a_finding_of_the_reading_check():
    import inspect
    from wenart import reading_check as RC
    src = inspect.getsource(RC)
    assert "check_shape_findings(shape)" in src and "check_shape_gaps(building.get(\"shape_gaps\"))" in src


def test_a_roof_spring_mark_with_no_drawn_line_at_its_height_is_rejected(tmp_path):
    """Review S13 pass 1 R7: a printed height with no drawn horizontal line standing at it is no spring, however well it fits the profile."""
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section", spec={"parapet": 0.0, "cornice": (0.6, 1.0)})
    rec = next(iter(src.elevations().values()))
    rec["marks"].append({"id": "TEXT:FEED", "text": "+12.60", "value": 12.6, "kind": None, "word": None})   # printed, but no line is drawn there
    v = V.verdict_of(_ctx(src), _prop("n1", ["TEXT:FEED"], "roof_spring", "none"))
    assert v["verdict"] == V.REJECTED and "no drawn horizontal line" in v["message"]
    assert any(c["name"] == "drawn_line_at_the_mark" and not c["ok"] for c in v["checks"])


def test_an_elevation_with_a_block_word_and_typical_floor_labels_stays_an_elevation(tmp_path):
    """Review S13 pass 1 R7: "A BLOK" in a title and "NORMAL KAT" storey labels are two words of the block-area table, but no area texts: not a site sheet."""
    src = _source(tmp_path)
    cx = _ctx(src)
    cx.texts_of_region = lambda rid, limit=3000: [{"text": "A BLOK KUZEY CEPHESI"}, {"text": "NORMAL KAT +3.00"}, {"text": "NORMAL KAT +6.00"},
                                                  {"text": "OTURUM +0.00"}, {"text": "172 M2"}]
    assert T.site_area_sheet(cx.texts_of_region("r1"), *V._site_area_params()) is None      # one area text only
    ok = V.verdict_of(cx, {"id": "p1", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "elevation"}, "reason": "t", "confidence": 0.9})
    assert ok["verdict"] != V.REJECTED, ok["message"]
    bad = V.verdict_of(cx, {"id": "p2", "kind": "region_class", "points_at": ["r1"], "answer": {"class": "site_plan"}, "reason": "t", "confidence": 0.9})
    assert bad["verdict"] != V.FROM_DOCUMENTS                                  # the table does not confirm a site sheet


def test_a_decided_vault_eaves_squeeze_the_profile_toward_its_apex_and_keep_its_order():
    """Review S13 pass 1 R3 (real13, measured: the decided +14.20 spring moves the vault's eaves from 10.80 to 11.70 and keeps the apex at 13.45)."""
    from wenart.blender import roof as R

    prof = [(0.0, 10.8), (2.0, 12.4), (4.0, 13.2), (6.0, 13.45), (8.0, 13.2), (10.0, 12.4), (12.0, 10.8)]
    new, text = R.vault_profile_eaves(prof, 11.7)
    zs = [z for _u, z in new]
    assert abs(min(zs) - 11.7) < 1e-9 and abs(max(zs) - 13.45) < 1e-9 and zs[:4] == sorted(zs[:4]) and "apex" in text
    same, note = R.vault_profile_eaves(prof, 13.4)               # at the apex: not built
    assert same == prof and "not built" in note


def _south_conflict_source(tmp_path):
    """A source whose drawn ground line (z 0.0) is contradicted by a plan mark on the south side (z -1.9, entity TEXT:ABC)."""
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    for lv in src.building["levels"]:
        lv["base_level_id"] = None
    for rec in src.elevations().values():
        rec["side"] = "south"                                                                    # the synthetic drawing's title names no facade
    src.building["walls"] = [dict(w, level_id="L0") for w in
                             ({"id": "w1", "start": [0, 0], "end": [10, 0]}, {"id": "w2", "start": [10, 0], "end": [10, 10]},
                              {"id": "w3", "start": [10, 10], "end": [0, 10]}, {"id": "w4", "start": [0, 10], "end": [0, 0]})]
    src.building["site"]["ground"] = {"points": [{"x": 5.0, "y": -3.0, "z": -1.9, "kind": "ground_mark", "mark_id": "lm_1",
                                                  "evidence": [{"entity": "TEXT:ABC", "method": "vector"}]}]}
    return src


def test_a_ground_conflict_is_a_reader_question_decided_by_prefer(tmp_path):
    """Review S13 pass 2 R1: asked (both candidates as ids), verified (prefer is elevation or marks), applied only when decided."""
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR
    from wenart.reading_agent import draft as DR
    from wenart.reading_agent import questions as QS
    from wenart.schema import contracts as K

    src = _south_conflict_source(tmp_path)
    rows = DR.elevation_rows(src)
    gc = rows[0]["ground_conflict"]
    assert gc and gc["elevation_id"] == rows[0]["ground"]["id"] and gc["mark_ids"] == ["TEXT:ABC"] and gc["default"] == "keep_marks" and gc["worst_m"] > 1.8
    draft = {"elevations": rows, "regions": [{"id": "r1", "class": "elevation", "features": {"entities": 99}}], "self_check": {"findings": []},
             "loop_findings": {"rows": []}, "per_level": {}, "levels": [], "stairs": [], "completions": []}
    q = next(x for x in QS.build(src, draft, agent_params()) if x["kind"] == "elevation_ground_conflict")
    assert q["points_at"][:2] == [gc["elevation_id"], "TEXT:ABC"] and q["draft_answer"]["default"] == "keep_marks" and q["answer_kind"] == "elevation_feature"
    assert K.check_elevation_questions([q]) == [] and "ground_line" in q["options"]
    cx = _ctx(src)
    gid = rows[0]["ground"]["id"]
    undecided = V.verdict_of(cx, _prop("g1", [gid], "ground_line", "none", side="south"))
    assert undecided["verdict"] != V.REJECTED and not undecided["effect"]["marks_check"]["agrees"] and "conflict" in undecided["message"]
    assert V.verdict_of(cx, _prop("g2", [gid], "ground_line", "none", side="south", prefer="section"))["verdict"] == V.REJECTED
    decided = V.verdict_of(cx, _prop("g3", [gid], "ground_line", "none", side="south", prefer="elevation"))
    assert decided["verdict"] != V.REJECTED and decided["effect"]["prefer"] == "elevation"
    for verdict, did in ((undecided, "g1"), (decided, "g3")):
        verdict["id"] = did
    # undecided: the marks stay, nothing is written for the terrain, the conflict row names both ids
    b = {"levels": src.building["levels"], "walls": src.building["walls"], "site": {"ground": json.loads(json.dumps(src.building["site"]["ground"]))}}
    dec = {"id": "g1", "kind": "elevation_feature", "effect": undecided["effect"], "label": "inferred", "model": "m-test", "round": 3, "reason": "r"}
    assert AGR.apply_elevation(b, dec, agent_params())["outcome"] == "recorded"
    assert not b["site"]["ground"].get("levels") and b["ground_conflicts"][0]["mark_ids"] == ["TEXT:ABC"] and b["ground_conflicts"][0]["elevation_id"] == gid
    assert b["ground_conflicts"][0]["default"] == "keep_marks" and K.check_conflict_rows(b["ground_conflicts"], "ground_conflict", "gc") == []
    # decided: the terrain takes this side's elevation ground, labelled with the model, round and reason
    b2 = {"levels": src.building["levels"], "walls": src.building["walls"], "site": {"ground": json.loads(json.dumps(src.building["site"]["ground"]))}}
    dec2 = {"id": "g3", "kind": "elevation_feature", "effect": decided["effect"], "label": "inferred", "model": "m-test", "round": 3, "reason": "the line is the drawn ground"}
    assert AGR.apply_elevation(b2, dec2, agent_params())["outcome"] == "applied"
    ent = b2["site"]["ground"]["levels"][0]
    assert ent["decided"] and ent["model"] == "m-test" and ent["round"] == 3 and ent["reason"] and K.check_ground_levels([ent]) == []
    assert b2["ground_conflicts"][0]["decided"] is True
    rows2 = S.elevation_vs_marks(b2["site"]["ground"], [0, 0, 10, 10])
    assert rows2[0]["agrees"] and rows2[0]["decided"]


def test_apply_and_terrain_never_measure_a_side_twice(tmp_path):
    """Review S13 pass 2 R2 (UL747; real13's west passed apply and was kept by the terrain): one measurement, in ``site.ground_frame_rect``, stored on
    the entry; the terrain reads it whatever outline it is built around."""
    import random
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR

    rnd = random.Random(7)
    for n in range(40):
        walls = [{"id": "w", "level_id": "L0", "start": [0, 0], "end": [10, 0]}, {"id": "w2", "level_id": "L0", "start": [10, 10], "end": [0, 10]},
                 {"id": "w3", "level_id": "B", "start": [-5, -5], "end": [15, 15]}]                  # a basement wider than the ground floor
        marks = [[rnd.uniform(-12, 22), rnd.uniform(-12, 22), rnd.uniform(-5, -1)] for _ in range(4)]
        b = {"levels": [{"id": "L0", "elevation": -3.0}, {"id": "B", "elevation": -6.0}], "walls": walls,
             "site": {"ground": {"surface": {"kind": "tin", "points": marks}}}}
        side = rnd.choice(("north", "south", "east", "west"))
        z = rnd.uniform(-5, -1)
        out = AGR.apply_elevation(b, _ground_decision(side, z, "g"), agent_params())
        conflict = bool(b.get("ground_conflicts"))
        assert ("ground_level" not in (out.get("changed") or {})) == conflict
        for outline in ([[0, 0], [10, 0], [10, 10], [0, 10]], [[-5, -5], [15, -5], [15, 15], [-5, 15]], [[2, 2], [4, 2], [4, 4], [2, 4]]):
            rows = S.elevation_vs_marks(b["site"]["ground"], S.ground_frame_rect(b) and [min(x for x, _ in outline), min(y for _, y in outline),
                                                                                      max(x for x, _ in outline), max(y for _, y in outline)])
            if not conflict and rows:
                assert rows[0]["agrees"] and rows[0]["frame"] == "ground_frame_rect"             # the stored verdict, not a second measurement
    # a mark that sits on the west side in the all-walls box and in reach, but out of reach of a smaller terrain outline
    b = _ground_building([(-9.0, 5.0, -5.0), (-9.0, 8.0, -5.0), (-9.0, 2.0, -5.0)])
    b["levels"].append({"id": "B", "order": -1, "elevation": -6.0})
    b["walls"].append({"id": "wb", "level_id": "B", "start": [-5, -5], "end": [15, 15]})
    assert AGR.apply_elevation(b, _ground_decision("west", -3.0, "gw"), agent_params())["outcome"] == "recorded"       # in the basement frame the mark is 4 m away: it disagrees
    b["site"]["ground"].setdefault("levels", []).append({"side": "west", "z": {"value": -3.0, "method": "derived"}, "rule": "ground_from_elevation",
                                                         "decision": "gw", "marks_check": S.measure_ground_side(b, "west", -3.0)})
    outline = [[0, 0], [10, 0], [10, 10], [0, 10]]
    assert S.measure_ground_side(b, "west", -3.0, rect=[0, 0, 10, 10])["agrees"]                # re-measured in the smaller outline: out of reach, agrees
    t = S.terrain_model(b, outline)
    assert t["ground_conflicts"] and t["ground_conflicts"][0]["frame"] == "ground_frame_rect"    # the terrain keeps the stored verdict


def test_the_apply_copies_of_the_elevation_numbers_are_pinned_to_the_defaults():
    """Review S13 pass 2 M2: ``agent_reading.RETYPE`` is the fallback copy of three reading_agent numbers (the apply code runs where the package may not load)."""
    from wenart.ingest import agent_reading as AGR

    block = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["reading_agent"]
    for k in ("elevation_line_tol_m", "elevation_ground_confidence", "elevation_pin_floors_min"):
        assert AGR.RETYPE[k] == block[k], k
    assert AGR.params()["elevation_ground_confidence"] == block["elevation_ground_confidence"]


def test_the_ground_numbers_change_the_result_not_only_the_pin(tmp_path, monkeypatch):
    """Review S13 pass 2 M2: set a number, see the verdict move (a pin of the value alone proves nothing about its use)."""
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR

    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    rec = next(iter(src.elevations().values()))
    gid = rec["ground"]["id"]
    near = V.verdict_of(_ctx(src), _prop("m1", [gid], "ground_line", "none", side="south"))
    assert near["verdict"] != V.REJECTED                                              # the plinth is 0.5 m off the ground line
    cx = _ctx(src)
    cx.p = dict(cx.p, elevation_ground_plinth_tol_m=0.01)
    tight = V.verdict_of(cx, _prop("m2", [gid], "ground_line", "none", side="south"))
    assert tight["verdict"] == V.REJECTED and any(c["name"] == "near_the_plinth" and not c["ok"] for c in tight["checks"])
    # mark_tol_m: through the accessor (the yaml block is the CPU source), not the Blender copy
    b = _ground_building([(5, -3, -2.0), (13, 5, -2.0), (5, 13, -2.0)])
    monkeypatch.setitem(S._RULE_YAML, "v", {"mark_tol_m": 0.5})
    tight_row = S.measure_ground_side(b, "south", -2.7)                                 # 0.7 m off the marks
    assert not tight_row["agrees"] and tight_row["tol_m"] == 0.5 and S.ground_from_elevation_params()["mark_tol_m"] == 0.5
    monkeypatch.setitem(S._RULE_YAML, "v", {"mark_tol_m": 2.0})
    assert S.measure_ground_side(b, "south", -2.7)["agrees"]                            # the same line, a wider tolerance
    # elevation_ground_confidence and elevation_line_tol_m reach the apply
    out_p = dict(agent_params(), elevation_ground_confidence=0.42)
    b2 = _ground_building([(5, -3, -3.0), (13, 5, -3.0), (5, 13, -3.0)])
    assert "ground_level" in AGR.apply_elevation(b2, _ground_decision("south", -3.0, "gc"), out_p)["changed"]
    assert b2["site"]["ground"]["levels"][0]["z"]["confidence"] == 0.42


def test_the_view_pad_is_metres_of_the_drawing_not_drawing_units(tmp_path):
    """Review S13 pass 2 M4: a box just outside a view's body belongs to it within ``elevation_view_pad_m`` metres, whatever the drawing's unit."""
    from wenart.reading_agent import shape as SH

    class _Box:
        region = "r1"

        def __init__(self, x, y):
            self._c = (x, y)

        def centre(self):
            return self._c

    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    rec = next(iter(src.elevations().values()))
    b, mpu = rec["body"], rec["mpu"]
    y = (b["y0_units"] + b["y1_units"]) / 2 if b.get("y0_units") is not None else 0.0
    out = _Box(b["x0_units"] - 0.05 / mpu, y)                                         # 5 cm left of the body
    p = agent_params()
    assert SH.view_of_box(src, out, p) is not None
    assert SH.view_of_box(src, _Box(b["x0_units"] - 0.5 / mpu, y), p) is None         # 50 cm off: another view or none
    assert SH.view_of_box(src, out, dict(p, elevation_view_pad_m=0.0)) is None        # the number is read


def test_the_terrain_carries_the_readers_labels_and_lists_only_what_it_replaced(tmp_path):
    """Review S13 pass 3 R2 and M2: a side the reader's decision built keeps ``inferred``, ``decided``, the decision, the model, the round and the
    reason on the terrain's side row and in ``assumed``; the replacement warning names the replaced sides only; an undecided conflict that apply
    recorded is in the terrain's ``ground_conflicts`` although it never became a level entry."""
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR

    src = _south_conflict_source(tmp_path)
    gid = next(iter(src.elevations().values()))["ground"]["id"]
    ground0 = json.loads(json.dumps(src.building["site"]["ground"]))
    outline = [[0, 0], [10, 0], [10, 10], [0, 10]]
    verdict = V.verdict_of(_ctx(src), _prop("g3", [gid], "ground_line", "none", side="south", prefer="elevation"))
    b = {"levels": src.building["levels"], "walls": src.building["walls"], "site": {"ground": json.loads(json.dumps(ground0))}}
    dec = {"id": "g3", "kind": "elevation_feature", "effect": verdict["effect"], "label": "inferred", "model": "m-test", "round": 3, "reason": "the line is the drawn ground"}
    assert AGR.apply_elevation(b, dec, agent_params())["outcome"] == "applied"
    t = S.terrain_model(b, outline)
    row = next(r for r in t["sides"] if r["side"] == "south")
    assert row["inferred"] and row["decided"] and row["decision"] == "g3" and row["model"] == "m-test" and row["round"] == 3 and row["reason"]
    item = next(a for a in t["assumed"] if a["field"] == "ground:-y")
    assert item["inferred"] and item["decided"] and item["model"] == "m-test" and "decided over the plan's level marks" in item["reason"]
    # undecided: nothing is built for the side, apply's conflict is on the terrain record
    undecided = V.verdict_of(_ctx(src), _prop("g1", [gid], "ground_line", "none", side="south"))
    b2 = {"levels": src.building["levels"], "walls": src.building["walls"], "site": {"ground": json.loads(json.dumps(ground0))}}
    assert AGR.apply_elevation(b2, {"id": "g1", "kind": "elevation_feature", "effect": undecided["effect"], "label": "inferred", "model": "m", "round": 1,
                                    "reason": "r"}, agent_params())["outcome"] == "recorded"
    t2 = S.terrain_model(b2, outline)
    assert [r["side"] for r in t2["ground_conflicts"]] == ["south"] and t2["ground_conflicts"][0]["worst_m"] > 1.8
    assert any("ground conflict, south" in w for w in t2["warnings"]) and not t2["sides"]
    # the replacement warning: the replaced sides only (a TIN of marks, two agreeing sides replace it, the other two keep the marks)
    marks = [(5, -3, -2.6), (13, 5, -2.7), (5, 13, -3.1), (-3, 5, -3.3)]
    b3 = _ground_building(marks)
    for side, z in (("south", -2.5), ("east", -2.7)):
        assert "ground_level" in AGR.apply_elevation(b3, _ground_decision(side, z, f"d_{side}"), agent_params())["changed"]
    t3 = S.terrain_model(b3, [[0, 0], [10, 0], [10, 10], [0, 10]])
    text = next(w for w in t3["warnings"] if "replaces the terrain surface" in w)
    assert "-y" in text and "+x" in text and "+y" not in text and "-x" not in text.split(": ", 1)[1]


def test_an_inferred_point_is_no_drawn_mark():
    """Review S13 pass 3 M1: an entrance pin (``inferred``) cannot contradict a drawn ground line."""
    from wenart.blender import site as S

    b = _ground_building([])
    b["site"]["ground"] = {"points": [{"x": 5.0, "y": -3.0, "z": -0.5, "kind": "ground_mark", "inferred": True, "mark_id": "pin_d_1"},
                                      {"x": 5.0, "y": -3.5, "z": -3.0, "kind": "ground_mark", "evidence": [{"entity": "TEXT:A"}]}]}
    assert [m["id"] for m in S.ground_marks(b["site"]["ground"])] == ["TEXT:A"]
    assert S.measure_ground_side(b, "south", -3.0)["agrees"]


def test_a_side_is_confirmed_inferred_or_in_conflict_and_only_confirmed_sides_unlock_the_terrain():
    """Review S13 pass 4: three states of a side's ground against the plan's marks. ``agrees`` (a mark within reach, within the tolerance):
    from_documents, counted; ``no_marks`` (no mark within reach): inferred with the stated reason, applied to its side, not counted toward
    ``sides_min``; ``conflict``: the marks stay."""
    from wenart.blender import site as S
    from wenart.ingest import agent_reading as AGR
    from wenart.schema import contracts as K

    marks = [(5, -3, -2.6), (13, 5, -2.7), (5, 13, -3.1)]                      # south, east, north; the west side has none
    b = _ground_building(marks)
    for side, z in (("south", -2.5), ("east", -2.7), ("north", -6.0), ("west", -3.2)):
        out = AGR.apply_elevation(b, _ground_decision(side, z, f"d_{side}"), agent_params())
        want = {"south": "recorded", "east": "applied", "north": "recorded", "west": "applied"}[side]      # written at once; built from the second confirmed side
        assert out["outcome"] == want, (side, out)
        assert ("ground_level" in out["changed"]) == (side != "north")
    ents = {e["side"]: e for e in b["site"]["ground"]["levels"]}
    assert set(ents) == {"south", "east", "west"}                               # the conflict side wrote no entry: the marks stay
    for side in ("south", "east"):
        assert ents[side]["state"] == "agrees" and ents[side]["inferred"] is False
    assert ents["west"]["state"] == "no_marks" and ents["west"]["inferred"] is True
    assert ents["west"]["reason"] == "no drawn mark within reach; from the elevation's ground line only"
    assert K.check_ground_levels(list(ents.values())) == []
    assert b["ground_conflicts"][0]["facade"] == "north"
    rows = {r["side"]: r for r in S.elevation_vs_marks(b["site"]["ground"], [0, 0, 10, 10])}
    assert rows["west"]["agrees"] and not rows["west"]["confirmed"] and rows["south"]["confirmed"]
    t = S.terrain_model(b, [[0, 0], [10, 0], [10, 10], [0, 10]])
    west = next(r for r in t["sides"] if r["side"] == "west")
    assert west["inferred"] and west["state"] == "no_marks" and abs(west["z"] - -3.2) < 1e-6        # built on its side (two confirmed sides unlock the terrain)
    assert next(a for a in t["assumed"] if a["field"] == "ground:-x")["reason"].endswith("no drawn mark within reach; from the elevation's ground line only")
    assert not any(a["field"] == "ground:-y" for a in t["assumed"])             # a confirmed side is from the documents, no assumption
    # one confirmed side and one without marks: nothing unlocks, the marks' surface is kept
    b2 = _ground_building(marks)
    for side, z in (("south", -2.5), ("west", -3.2)):
        out = AGR.apply_elevation(b2, _ground_decision(side, z, f"d_{side}"), agent_params())
        assert out["outcome"] == "recorded" and "ground_level" in out["changed"] and "not built" in out["message"]     # written, not built
    assert not S.drawn_ground_wins(b2["site"]["ground"], [0, 0, 10, 10])
    assert S.terrain_model(b2, [[0, 0], [10, 0], [10, 10], [0, 10]])["kind"] == "tin"


def test_verify_labels_a_side_without_marks_inferred(tmp_path):
    """Review S13 pass 4: a ground line with no drawn mark in reach on its side is accepted ``inferred``, never ``from_documents``."""
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    for rec in src.elevations().values():
        rec["side"] = "south"
    src.building["walls"] = [{"id": "w1", "level_id": "L0", "start": [0, 0], "end": [10, 0]}, {"id": "w2", "level_id": "L0", "start": [10, 0], "end": [10, 10]}]
    src.building["site"]["ground"] = {"points": [{"x": 5.0, "y": -3.0, "z": 0.0, "kind": "ground_mark", "evidence": [{"entity": "TEXT:A"}]}]}
    gid = next(iter(src.elevations().values()))["ground"]["id"]
    confirmed = V.verdict_of(_ctx(src), _prop("c1", [gid], "ground_line", "none", side="south"))
    assert confirmed["verdict"] == V.FROM_DOCUMENTS and confirmed["effect"]["marks_check"]["state"] == "agrees"
    src.building["site"]["ground"] = {"points": [{"x": 5.0, "y": 30.0, "z": 0.0, "kind": "ground_mark"}]}      # only a mark far on another side
    bare = V.verdict_of(_ctx(src), _prop("c2", [gid], "ground_line", "none", side="south"))
    assert bare["verdict"] == V.INFERRED and bare["effect"]["marks_check"]["state"] == "no_marks" and "no drawn mark within reach" in bare["message"]


def test_changes_draft_is_set_only_for_a_decision_that_changes_the_reading(tmp_path):
    """Review S13 pass 6: a ground line apply only writes (the plan has a mark surface and one confirmed side) does not change the draft; the same
    line on a plan without a mark surface is built, so it does."""
    src = _source(tmp_path, floors=(0.0, 3.0, 6.0, 9.0), source="section")
    for rec in src.elevations().values():
        rec["side"] = "south"
    src.building["walls"] = [dict(w, level_id="L0") for w in
                             ({"id": "w1", "start": [0, 0], "end": [10, 0]}, {"id": "w2", "start": [10, 0], "end": [10, 10]},
                              {"id": "w3", "start": [10, 10], "end": [0, 10]}, {"id": "w4", "start": [0, 10], "end": [0, 0]})]
    gid = next(iter(src.elevations().values()))["ground"]["id"]
    prop = _prop("gc1", [gid], "ground_line", "none", side="south")
    built = V.verify_all(_ctx(src), [prop])[0]
    assert built["verdict"] != V.REJECTED and built["changes_draft"] is True                      # no mark surface: built
    src.building["site"]["ground"] = {"surface": {"kind": "tin", "points": [[5, -3, 0.0], [13, 5, 0.0], [5, 13, 0.0]]}}
    written = V.verify_all(_ctx(src), [dict(prop, id="gc2")])[0]
    assert written["verdict"] != V.REJECTED and written["changes_draft"] is False                 # written, not built: one confirmed side


def test_a_storey_line_on_assumed_floors_changes_the_draft_and_on_drawn_floors_does_not(tmp_path):
    """Review S13 pass 7 R1: the sheets stage pins the pitch the storey lines give where the floors are only assumed; that decision changes the draft
    (also after ``verify_all``, which measures the other features with apply's own function). Floors a drawing measured stay False."""
    src = _source(tmp_path / "a")                                       # floors 0, 2.7, 5.4, 8.1 assumed; the drawing has 0, 3, 6, 9
    props = [_prop(f"s{i}", [_line_id(src, z)], "storey_line", f"L{i}") for i, z in enumerate((0.0, 3.0, 6.0, 9.0))]
    done = V.verify_all(_ctx(src), props)
    got = {v["id"]: v["changes_draft"] for v in done.values()}
    assert got == {"s0": False, "s1": True, "s2": True, "s3": True}, got        # L0 is the drawn floor already
    only = V.verify_all(_ctx(src), props[:2])                           # two levels name a pitch; one alone does not
    assert {v["id"]: v["changes_draft"] for v in only.values()} == {"s0": False, "s1": True}
    one = V.verify_all(_ctx(src), props[1:2])
    assert [v["changes_draft"] for v in one.values()] == [False]
    drawn = _source(tmp_path / "b", floors=(0.0, 3.0, 6.0, 9.0), source="section")
    props = [_prop(f"d{i}", [_line_id(drawn, z)], "storey_line", f"L{i}") for i, z in enumerate((0.0, 3.0, 6.0, 9.0))]
    assert [v["changes_draft"] for v in V.verify_all(_ctx(drawn), props).values()] == [False] * 4


def test_one_predicate_says_whether_the_storey_pitch_is_taken(tmp_path):
    """Review S13 pass 8 M1: the sheets stage and verify share ``agent_reading.storeys_all_assumed``. Mixed measured and assumed floors: the pitch is not
    taken and verify counts no change; all assumed: both take it."""
    from wenart.ingest import agent_reading as AGR

    assert AGR.storeys_all_assumed([None, "assumed", None]) and not AGR.storeys_all_assumed([None, "vector"]) and not AGR.storeys_all_assumed([])
    src = _source(tmp_path / "a")                                       # all four floors assumed
    props = [_prop(f"s{i}", [_line_id(src, z)], "storey_line", f"L{i}") for i, z in enumerate((0.0, 3.0, 6.0, 9.0))]
    assert [v["changes_draft"] for v in V.verify_all(_ctx(src), props).values()] == [False, True, True, True]
    mixed = _source(tmp_path / "b")
    mixed.building["levels"][3]["elevation_source"] = "section"         # one floor a drawing measured (the line at 9.0 would reject; keep to the lines of L1, L2)
    props = [_prop(f"m{i}", [_line_id(mixed, z)], "storey_line", f"L{i}") for i, z in ((1, 3.0), (2, 6.0))]
    done = V.verify_all(_ctx(mixed), props)
    assert all(v["verdict"] != V.REJECTED for v in done.values())
    assert [v["changes_draft"] for v in done.values()] == [False, False]
    import wenart.sheets as _sheets                                     # the stage uses the same predicate
    import inspect
    assert "AGR.storeys_all_assumed" in inspect.getsource(_sheets)
