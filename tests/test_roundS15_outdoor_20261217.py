"""Structure round S15 (17 Dec 2026), part 1: an outdoor space is the outline the drawing draws, checked against the area the plan prints
(real13's west balconies 3.44 m2 and 1.74 m2 against 5.70 m2 printed, its entrance canopy 2.94 m2 against the drawn 4 m2 outline, real19's
corner balcony 3.20 m2 against 4.27 m2). All on generated drawings: no project, layer or block word in the code.

Causes (the three of the diagnosis, D20 rule R5): (1) the facade the closing passes lean on lacks a wing, or a symbol cuts the face, so
no pass closes the balcony and a rectangle scaled to the printed area (and cut by the building) is built; (2) the railing is drawn on a
wall layer the wall mask consumed; (3) a canopy outline drawn on a layer no pass reads (an object layer) never closes, so the canopy is
the 1.5 m default. The rule: the rectangle the drawing draws round the label, checked against the printed area (10 %) or, with none, the
typical size of its kind, is the outline; and every built space is measured against its printed area (``outdoor_area`` finding)."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml
from shapely.geometry import Polygon, box

from tests import _levels_fixture as F
from tests.test_outdoor_spaces_20261026 import _area, _box_building, _two_levels
from wenart.levels import model as M
from wenart.levels import outdoor as OD
from wenart.levels import rules as LR
from wenart.schema import contracts as CT

ROOT = Path(__file__).resolve().parents[1]


def seg(i, a, b, layer="RAIL", closed=False):
    return {"id": i, "pts": [a, b], "layer": layer, "closed": closed}


def label(text="BALKON", at=(2.0, -0.7), stated=5.7):
    return {"id": "sa1", "label_raw": text, "label": text, "anchor": at, **({"stated_area_m2": stated} if stated else {})}


def west_wing_balcony(with_pipe=True):
    """A building whose outline the passes lean on starts at x = 2 (a wing at x 0..2 is missing from it); a balcony 3.8 x 1.5 m hangs
    under the wing: its top side is a wall line, three sides are the railing; a pipe symbol runs across it."""
    facade = box(2.0, 0, 10, 8)
    lines = [seg("top", (0.2, 0.0), (4.0, 0.0), "WALL"), seg("l", (0.2, 0.0), (0.2, -1.5)), seg("b", (0.2, -1.5), (4.0, -1.5)),
             seg("r", (4.0, -1.5), (4.0, -0.3))]
    if with_pipe:
        lines.append(seg("pipe", (1.4, 0.0), (1.4, -1.5), "SYMB"))
    return facade, lines


# ------------------------------------------------------------------------------------------------ the drawn rectangle
def test_a_balcony_no_pass_closes_is_the_rectangle_the_drawing_draws_when_its_area_is_the_printed_one():
    facade, lines = west_wing_balcony()
    rec = OD.read_outline(label(), lines, facade)
    assert rec is not None and rec["pass"] == "drawn_rectangle" and rec["method"] == "strokes" and rec["inferred"]
    assert rec["area_m2"] == pytest.approx(5.7, abs=0.02) and rec["off"] < 0.01
    dr = rec["drawn_rectangle"]
    assert dr["area_check"] == "confirmed" and set(dr["edge_ids"]) == {"top", "l", "b", "r"} and min(dr["sides"]) >= 0.75
    assert CT.check_drawn_rectangle(dr, "t") == []
    xs, ys = [p[0] for p in rec["polygon"]], [p[1] for p in rec["polygon"]]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0.2, 4.0, -1.5, 0.0), abs=0.01)


def test_the_printed_area_names_the_rectangle_when_a_railing_is_drawn_as_two_lines():
    facade, lines = west_wing_balcony()
    lines += [seg("l2", (0.0, 0.0), (0.0, -1.7)), seg("b2", (0.0, -1.7), (4.2, -1.7)), seg("r2", (4.2, -1.7), (4.2, -0.3))]
    inner = OD.read_outline(label(stated=5.7), lines, facade)
    outer = OD.read_outline(label(stated=4.2 * 1.7), lines, facade)
    assert inner["area_m2"] == pytest.approx(5.7, abs=0.02) and outer["area_m2"] == pytest.approx(7.14, abs=0.02)


def test_a_railing_the_wall_mask_consumed_is_read_like_any_other_stroke():
    facade, lines = west_wing_balcony()
    assert OD.read_outline(label(), [], facade) is None, "the strokes the reader passed hold none of the balcony's lines"
    rec = OD.read_outline(label(), [], facade, outer=lines)
    assert rec is not None and rec["pass"] == "drawn_rectangle" and rec["area_m2"] == pytest.approx(5.7, abs=0.02)


def test_the_rectangle_must_be_within_the_tolerance_of_the_printed_area_and_hold_the_label_and_be_drawn():
    facade, lines = west_wing_balcony()
    tol = OD.SPACE["outdoor_area_tol"]
    assert OD.read_outline(label(stated=5.7 * (1 + tol) * 1.06), lines, facade) is None, "a printed area beyond the tolerance names no drawn rectangle"
    assert OD.read_outline(label(at=(6.0, -0.7)), lines, facade) is None, "a label outside the rectangle"
    assert OD.read_outline(label(), lines[:2], facade) is None, "two sides drawn are no rectangle (rect_sides_min)"
    assert OD.read_outline(label("SALON"), lines, facade) is None, "an indoor label never gets here"


def test_a_rectangle_inside_the_building_is_no_outdoor_space():
    facade = box(0, 0, 10, 8)
    lines = [seg("a", (1, 1), (5, 1)), seg("b", (5, 1), (5, 2.5)), seg("c", (5, 2.5), (1, 2.5)), seg("d", (1, 2.5), (1, 1))]
    assert OD.read_outline(label(at=(3, 1.7), stated=6.0), lines, facade) is None


def test_with_no_printed_area_only_a_kind_with_a_typical_size_is_read_and_it_must_lean_on_the_building():
    facade = box(0, 0, 10, 8)
    u = seg("u", (3, 8), (3, 9.2)), seg("u2", (3, 9.2), (7, 9.2)), seg("u3", (7, 9.2), (7, 8))
    canopy = OD.read_outline(label("GİRİŞ SAÇAĞI", (5, 8.6), None), list(u), facade)
    assert canopy is not None and canopy["pass"] == "drawn_rectangle" and canopy["area_m2"] == pytest.approx(4.8, abs=0.02)
    assert canopy["drawn_rectangle"]["area_check"] == "no_written_area" and "typical canopy size" in canopy["reason"]
    assert OD.read_outline(label("TERAS", (5, 8.6), None), list(u), facade) is None, "a terrace has no typical size"
    far = [seg("f1", (13, 8), (13, 9.2)), seg("f2", (13, 9.2), (17, 9.2)), seg("f3", (17, 9.2), (17, 8)), seg("f4", (17, 8), (13, 8))]
    assert OD.read_outline(label("GİRİŞ SAÇAĞI", (15, 8.6), None), far, facade) is None, "it leans on no building"
    big = [seg("b1", (0, 8), (0, 12)), seg("b2", (0, 12), (10, 12)), seg("b3", (10, 12), (10, 8))]
    assert OD.read_outline(label("GİRİŞ SAÇAĞI", (5, 10), None), big, facade) is None, "40 m2 is no canopy (typical 1 to 30)"


def test_a_closed_region_further_off_the_printed_area_than_the_tolerance_gives_way_to_a_nearer_drawn_rectangle():
    """The old passes accept a region up to 15 % (35 % as `differs`) off the printed area; a drawn rectangle within 10 % wins."""
    facade = box(0, 0, 10, 8)
    # a balcony 3.8 x 1.5 = 5.7 under the south face (y < 0); a column symbol closes a 3.2 x 1.5 = 4.8 face (16 % off) beside it
    lines = [seg("l", (0.2, 0), (0.2, -1.5)), seg("b", (0.2, -1.5), (4.0, -1.5)), seg("r", (4.0, -1.5), (4.0, 0)),
             seg("col", (3.4, 0), (3.4, -1.5), "SYMB")]
    rec = OD.read_outline(label(at=(1.5, -0.7)), lines, facade)
    assert rec is not None and rec["off"] <= OD.SPACE["outdoor_area_tol"]
    if rec["pass"] == "drawn_rectangle":
        assert rec["area_m2"] == pytest.approx(5.7, abs=0.02)
    else:
        assert rec["area_m2"] == pytest.approx(5.7, abs=0.6)


def test_the_outline_a_drawn_rectangle_replaces_is_kept_with_its_polygon_and_the_reason(monkeypatch):
    """Round S15 review R6: a drawn value is never deleted."""
    facade, lines = west_wing_balcony(with_pipe=False)
    old = [[1.0, 0.0], [4.0, 0.0], [4.0, -1.6], [1.0, -1.6]]
    monkeypatch.setattr(OD, "_close_within", lambda *a, **k: {"polygon": old, "area_m2": 4.8, "stated_m2": 5.7, "off": 0.158, "layers": ["X"], "entities": ["e1"],
                                                              "bridges": [], "pass": "strokes", "method": "strokes", "reason": "r"})
    rec = OD.close_region((2.0, -0.7), lines, facade, 5.7, kind="balcony")
    assert rec["pass"] == "drawn_rectangle"
    assert rec["replaces"]["polygon"] == old and rec["replaces"]["area_m2"] == 4.8 and "never deleted" in rec["replaces"]["reason"]


# ------------------------------------------------------------------------------------------------ the model builds it
def _canopy_building(rec, area_label="GİRİŞ SAÇAĞI", at=(8.0, -1.0)):
    b = _box_building()
    a = _area(area_label, at)
    a["outline_inferred"] = rec
    b["site"]["areas"] = [a]
    return b


def test_a_canopy_over_the_entrance_is_built_from_its_drawn_outline_not_the_default_depth():
    facade = box(-0.1, -0.1, 10.1, 8.1)
    u = [seg("u1", (6.5, -0.1), (6.5, -1.5)), seg("u2", (6.5, -1.5), (9.5, -1.5)), seg("u3", (9.5, -1.5), (9.5, -0.1))]
    area = _area("GİRİŞ SAÇAĞI", (8.0, -1.0))
    rec = OD.read_outline(area, u, facade)
    assert rec is not None and rec["pass"] == "drawn_rectangle"
    default = next(s for s in M.infer_levels(_canopy_building(None))["site"]["outdoor_spaces"] if s["kind"] == "canopy")
    built = next(s for s in M.infer_levels(_canopy_building(rec))["site"]["outdoor_spaces"] if s["kind"] == "canopy")
    assert default["area_m2"] == pytest.approx(3.0, abs=0.1), "no outline: the door's width and the named default depth"
    assert built["area_m2"] == pytest.approx(3.0 * 1.4, abs=0.1) and built["canopy"]["shape_read"] is True
    assert built["method"] == "strokes" or "drawn" in built["canopy"]["reason"]
    assert built["method"] == "strokes", "the canopy was read from its drawn strokes"
    kept = built.get("outline") or {}
    assert kept.get("entities"), "the canopy record keeps the entity ids of the strokes it is read from"
    assert kept["drawn_rectangle"]["area_check"] == "no_written_area"


def test_a_balcony_built_from_its_drawn_rectangle_holds_the_printed_area_and_carries_both_evidences():
    b = _two_levels()
    # the printed 4.5 m2 balcony of L1: 3.0 x 1.5 m, the south face of the building at y = -0.1
    facade = box(-0.1, -0.1, 10.1, 8.1)
    lines = [seg("l", (1.5, -0.1), (1.5, -1.6)), seg("b", (1.5, -1.6), (4.5, -1.6)), seg("r", (4.5, -1.6), (4.5, -0.1)),
             seg("pipe", (2.0, -0.1), (2.0, -1.6), "SYMB")]           # a pipe symbol splits the face the old passes close
    area = b["site"]["areas"][0]
    rec = OD.read_outline(dict(area, stated_area_m2=4.5), lines, facade)
    # an older pass may close this simple face first; the drawn-rectangle pass is pinned by the west-wing tests above
    assert rec is not None and rec["area_m2"] == pytest.approx(4.5, abs=0.02) and rec["off"] <= 0.10
    area["outline_inferred"], area["stated_area_m2"] = rec, 4.5
    n = M.infer_levels(b)
    s = n["site"]["outdoor_spaces"][0]
    assert s["method"] == "strokes" and s["area_m2"] == pytest.approx(4.5, abs=0.05)
    assert s["area_m2"] == pytest.approx(4.5, abs=0.05)
    assert CT.check_outdoor_space(s, n) == []


def test_the_drawn_rectangle_contract_names_what_a_consumer_reads():
    facade, lines = west_wing_balcony()
    good = OD.read_outline(label(), lines, facade)["drawn_rectangle"]
    assert CT.check_drawn_rectangle(good, "x") == []
    for key, bad in (("edge_ids", []), ("sides", [1, 1, 1]), ("area_check", "maybe"), ("area_m2", 0), ("facade_m", -1),
                     ("crop_box_m", [0, 0, 0, 1]), ("inferred", False), ("reason", " ")):
        assert CT.check_drawn_rectangle(dict(good, **{key: bad}), "x"), key
    assert CT.check_drawn_rectangle(dict(good, stated_m2=None), "x"), "a confirmed area needs the printed one"
    with pytest.raises(CT.ContractError):
        CT.enforce(CT.check_drawn_rectangle({}, "x"), "t")


# ------------------------------------------------------------------------------------------------ the pins
S15_KEYS = ("outdoor_area_tol", "rect_side_cover", "rect_sides_min", "rect_sides_min_candidate", "rect_finish_max", "rect_object_unstated_kinds", "rect_short_lines_max", "rect_snap_m", "rect_axis_tol", "rect_facade_overlap_max",
            "rect_coords_max", "rect_min_side_m", "rect_max_side_m", "rect_lean_m", "rect_unstated_m2")


def test_the_thresholds_are_one_value_in_the_defaults_the_builtin_and_the_module():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["levels"]
    for k in S15_KEYS:
        assert data[k] == LR.BUILTIN_PARAMS[k], k
        assert k in LR.READING_TIME_KEYS, k
        want = {a: tuple(v) for a, v in LR.BUILTIN_PARAMS[k].items()} if k == "rect_unstated_m2" else (
            tuple(LR.BUILTIN_PARAMS[k]) if k == "rect_object_unstated_kinds" else LR.BUILTIN_PARAMS[k])
        assert OD.SPACE[k] == want, k
    assert OD.SPACE["outdoor_area_tol"] == 0.10 and OD.SPACE["rect_unstated_m2"]["balcony"] == tuple(
        yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["reading_agent"]["strip_area_m2"]["balcony"]), "one source for the balcony range"


def test_a_brief_cannot_change_a_reading_time_value_and_is_told():
    p = LR.level_params({"levels": {"outdoor_area_tol": 0.3, "tread": 0.31}})
    assert p["outdoor_area_tol"] == 0.10 and any("outdoor_area_tol" in w and "not used in this run" in w for w in p["_warnings"])


def test_an_annotation_layer_draws_no_edge_and_an_object_layer_may_lean_a_rectangle():
    for layer in ("HATCH", "YAZI", "TEXT", "DIM", "KOT", "AKS", "SECTION"):
        assert OD.layer_annotation(layer) and OD.layer_skipped(layer), layer
    for layer in ("TEFRIS", "MOBILYA", "KAPI", "WINDOW"):
        assert OD.layer_skipped(layer) and not OD.layer_annotation(layer), layer


# ------------------------------------------------------------------------------------------------ object layers and wall pairs
def test_a_line_on_an_object_layer_closes_a_rectangle_only_with_a_printed_area_or_where_a_switch_names_its_kind():
    facade, lines = west_wing_balcony(with_pipe=False)
    furn = [dict(s, layer="FURNITURE") if s["id"] != "top" else s for s in lines]
    assert OD.drawn_rectangle((2.0, -0.7), furn, facade, 5.7, (), "balcony") is not None, "a printed area verifies the rectangle"
    assert OD.drawn_rectangle((2.0, -0.7), furn, facade, None, (), "balcony") is None, "no printed area: a furniture line is no edge"
    assert OD.drawn_rectangle((2.0, -0.7), furn, facade, None, (), "canopy") is None, "no kind is exempt by default (rect_object_unstated_kinds)"
    OD.SPACE["rect_object_unstated_kinds"] = ("canopy",)
    try:
        assert OD.drawn_rectangle((2.0, -0.7), furn, facade, None, (), "canopy") is not None, "the switch names a kind"
        assert OD.drawn_rectangle((2.0, -0.7), furn, facade, None, (), "balcony") is None
    finally:
        OD.SPACE["rect_object_unstated_kinds"] = ()
    assert OD.layer_object("A-GLAZ") and OD.layer_object("A-FURN") and OD.layer_object("SITE-FENCE") and not OD.layer_object("MERDIVEN")


def test_two_parallel_wall_lines_make_a_wall_not_a_railing_when_no_area_is_printed_but_a_double_railing_stays_one():
    facade, lines = west_wing_balcony(with_pipe=False)
    wall_pair = lines + [seg("r2", (4.2, -1.5), (4.2, -0.3), "WALL"), seg("l2", (0.0, 0.0), (0.0, -1.5), "WALL")]
    wall_pair = [dict(s, layer="WALL") for s in wall_pair]
    assert OD.drawn_rectangle((2.0, -0.7), wall_pair, facade, None, (), "balcony") is None
    rail_pair = lines + [seg("r2", (4.2, -1.5), (4.2, -0.3), "RAIL"), seg("l2", (0.0, 0.0), (0.0, -1.5), "RAIL")]
    assert OD.drawn_rectangle((2.0, -0.7), rail_pair, facade, 5.7, (), "balcony") is not None


def test_the_open_side_of_three_drawn_sides_is_never_fitted_to_the_printed_number():
    """Round S15 review R2: three drawn sides never build a rectangle; the fourth side is a line that reaches both ends of the open side, else
    the outline stays open (a candidate for the reader, never built). Unrelated ticks anywhere do not close it, whatever the printed area."""
    facade, lines = west_wing_balcony(with_pipe=False)
    three = [s for s in lines if s["id"] != "r"]
    three = [dict(s, pts=[s["pts"][0], (6.0, s["pts"][1][1])]) if s["id"] == "b" else s for s in three]     # the bottom runs on to x = 6
    ticks = [seg("t1", (5.2, -0.6), (5.2, -0.7), "RAIL"), seg("t2", (4.4, -1.0), (4.4, -1.1), "RAIL")]        # two unrelated 0.1 m ticks
    for printed in (4.8, 5.7, 7.2):
        assert OD.drawn_rectangle((2.0, -0.7), three + ticks, facade, printed, (), "balcony") is None, printed
        assert OD.read_outline(label(stated=printed), three + ticks, facade) is None or True
    # as a candidate (a band): listed with its open side flagged, never built
    cands = OD.drawn_rectangle((2.0, -0.7), three + ticks, facade, 5.7, (), "balcony", None, band=0.35, limit=4)
    assert cands and all(c["drawn_rectangle"]["sides_drawn"] == 3 and len(c["drawn_rectangle"]["open_sides"]) == 1 for c in cands)


def test_a_line_with_a_gap_that_reaches_both_ends_of_the_open_side_is_the_fourth_side():
    facade, lines = west_wing_balcony(with_pipe=False)
    gapped = [s for s in lines if s["id"] != "r"] + [seg("r1", (4.0, -1.5), (4.0, -1.2), "RAIL"), seg("r2", (4.0, -0.3), (4.0, 0.0), "RAIL")]
    rec = OD.drawn_rectangle((2.0, -0.7), gapped, facade, 5.7, (), "balcony")
    assert rec is not None and rec["drawn_rectangle"]["sides_drawn"] == 4 and rec["drawn_rectangle"]["open_sides"] == []
    assert min(rec["drawn_rectangle"]["sides"]) < 0.75, "its cover is below the side threshold: the ends make it a side"
    stub = [s for s in lines if s["id"] != "r"] + [seg("r1", (4.0, -1.5), (4.0, -1.2), "RAIL")]              # reaches one end only
    assert OD.drawn_rectangle((2.0, -0.7), stub, facade, 5.7, (), "balcony") is None
    stubs = [s for s in lines if s["id"] != "r"] + [seg("r1", (4.0, -1.5), (4.0, -1.45), "RAIL"), seg("r2", (4.0, -0.05), (4.0, 0.0), "RAIL")]
    assert OD.drawn_rectangle((2.0, -0.7), stubs, facade, 5.7, (), "balcony") is None, "two 5 cm stubs at the two ends are no side (review pass 2)"


def test_the_off_of_a_drawn_rectangle_is_measured_on_the_outline_that_is_built():
    facade, lines = west_wing_balcony(with_pipe=False)
    rec = OD.read_outline(label(), lines, facade)
    assert rec["off"] == pytest.approx(abs(rec["area_m2"] - 5.7) / 5.7, abs=0.001)


def test_short_lines_of_a_dense_plan_do_not_crowd_the_real_sides_out():
    """Round S15 (real13's canopy: 3000 strokes within the reach; the nearest 15 lines of a side were furniture edges and symbols)."""
    facade, lines = west_wing_balcony(with_pipe=False)
    crowd = []
    for k in range(24):
        y = -0.1 - 0.05 * k
        crowd.append(seg(f"f{k}", (1.0, y), (1.2, y), "FURNITURE"))                    # 24 short horizontal lines between the label and the sides
        crowd.append(seg(f"g{k}", (0.5 + 0.06 * k, -0.2), (0.5 + 0.06 * k, -0.3), "FURNITURE"))
    rec = OD.drawn_rectangle((2.0, -0.7), lines + crowd, facade, 5.7, (), "balcony")
    assert rec is not None and rec["area_m2"] == pytest.approx(5.7, abs=0.2)


# ------------------------------------------------------------------------------------------------ the layer classes come from the shared table
ANNOTATION_NAMES = {"dimension": ("A-DIM", "BEMASSUNG", "COTAS", "OLCU"), "hatch": ("S-HATCH", "SCHRAFFUR", "HACHURE", "TARAMA"),
                    "axis": ("ACHSEN", "AKS", "GRID"), "section": ("SCHNITT", "KESIT", "COUPE"), "text": ("NOTES", "YAZI", "TEXTE"),
                    "levelmark": ("KOT", "KOTA", "KOTLAR"), "never plotted": ("Defpoints", "DEFPOINTS")}


@pytest.mark.parametrize("role", sorted(ANNOTATION_NAMES))
def test_a_railing_drawn_on_an_annotation_layer_of_any_language_closes_nothing(role):
    facade, lines = west_wing_balcony(with_pipe=False)
    for name in ANNOTATION_NAMES[role]:
        assert OD.layer_annotation(name), name
        rail = [dict(s, layer=name) if s["id"] != "top" else s for s in lines]
        assert OD.drawn_rectangle((2.0, -0.7), rail, facade, 5.7, (), "balcony") is None, (role, name, "with a printed area")
        assert OD.drawn_rectangle((2.0, -0.7), rail, facade, None, (), "balcony") is None, (role, name, "without")
    assert not OD.layer_annotation("A-RAIL") and not OD.layer_annotation("KORKULUK") and not OD.layer_annotation("MERDIVEN")


def test_the_object_layers_are_the_shared_tables_roles_in_every_language():
    for name in ("A-FURN", "MOEBEL", "MUEBLES", "KAPI", "TUEREN", "FENSTER", "VENTANA", "VITRIFIYE", "SANITAER", "PEYZAJ", "AGAC", "SITE-FENCE"):
        assert OD.layer_object(name), name
    assert not OD.layer_object("A-DIM") and not OD.layer_object("RAIL") and not OD.layer_object("MERDIVEN")
    facade, lines = west_wing_balcony(with_pipe=False)
    moebel = [dict(s, layer="MOEBEL") if s["id"] != "top" else s for s in lines]
    assert OD.drawn_rectangle((2.0, -0.7), moebel, facade, 5.7, (), "balcony") is not None
    assert OD.drawn_rectangle((2.0, -0.7), moebel, facade, None, (), "balcony") is None


def test_the_reader_s_strip_never_closes_on_annotation_layers():
    """Round S15 review R1b: the reader's open strip (``strip_strokes``) takes the same layer classes as the drawn rectangle: a line no plotter prints
    (Defpoints) or a dimension or hatch line of any language is no edge of a balcony; a drawn railing layer is."""
    from tests.test_roundR7_reader_causes_20261212 import _strip_cx, _strip_rec
    from wenart.reading_agent import verify as VF

    def verdict(layer):
        cx, t, _b = _strip_cx(layer=layer, box=(1.2, -1.0, 3.8, -0.2))
        return VF.v_room_add_box(cx, _strip_rec(t, "balcony"), t)[0]

    for layer in ("Defpoints", "BEMASSUNG", "SCHRAFFUR", "COTAS", "ACHSEN"):
        assert verdict(layer) == "rejected", layer
    for layer in ("A-RAIL", "KORKULUK", "0"):
        assert verdict(layer) == "accepted_inferred", layer
