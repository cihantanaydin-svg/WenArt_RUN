"""Round S21 (18 Dec 2026): an unlabelled strip outside a glazing wall with outdoor furniture (generated plans, no project words)."""
from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from wenart.ingest import outdoor_strips as OS
from wenart.ingest.generic.model import Stroke
from wenart.ingest.model import OpeningItem, WallItem
from wenart.levels import rules as LR

ROOT = Path(__file__).resolve().parents[1]


def wall(a, b, t=0.2, ent="W"):
    return WallItem(start=a, end=b, thickness=t, box=[], entity=ent, evidence={"entity": ent})


def window(x, y, w, ent="win"):
    return OpeningItem(kind="window", width=w, center=(x, y), rotation_deg=0.0, box=[], entity=ent, evidence={"entity": ent})


def line(a, b, sid, layer="L0"):
    return Stroke(id=sid, kind="line", pts=[a, b], layer=layer)


def furn(x, y, i=1, layer="FURN"):
    return {"id": f"sd_{i}", "kind": "other", "center": [x, y], "size": [0.6, 0.6],
            "evidence": [{"file": "x", "method": "vector", "confidence": 0.9, "entity": f"INSERT:{i}", "layer": layer, "block": "SEAT"}]}


def plan(depth=1.5, furniture=True, label=False, outer="single", ends=True, extra_walls=(), rotate=0.0, windows=True):
    """A glazing wall along y = 5 (x 0..12), a strip below it 1.5 m deep in two bays, one outer line with a gap at the cross wall."""
    y0 = 5.0 - 0.1 - depth                                   # the outer line
    walls = [wall((0.0, 5.0), (12.0, 5.0), 0.2, "GLZ"), wall((6.0, y0), (6.0, 4.9), 0.2, "X6")]
    if ends:
        walls += [wall((0.05, y0), (0.05, 4.9), 0.1, "X0"), wall((11.95, y0), (11.95, 4.9), 0.1, "X12")]
    walls += list(extra_walls)
    ops = [window(2.0, 5.0, 3.0, "w1"), window(6.0, 5.5 - 0.5, 3.0, "w2"), window(10.0, 5.0, 3.0, "w3")] if windows else []
    strokes = [line((0.1, y0), (5.9, y0), "s1"), line((6.1, y0), (11.9, y0), "s2")]
    if outer == "double":
        strokes += [line((0.1, y0 - 0.12), (5.9, y0 - 0.12), "s3"), line((6.1, y0 - 0.12), (11.9, y0 - 0.12), "s4")]
    decor = [furn(3.0, 4.0, 1), furn(3.6, 4.0, 2)] if furniture else []
    blocks = [SimpleNamespace(anchor=(9.0, 4.0), name="ODA")] if label else []
    return walls, ops, strokes, decor, blocks


def read(p, pieces=(), params=None):
    w, o, st, d, b = p
    return OS.read_strips(w, o, st, d, list(pieces), b, params)


def rot(walls, ops, strokes, decor, blocks, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    r = lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c)       # noqa: E731
    for w in walls:
        w.start, w.end = r(w.start), r(w.end)
    for o in ops:
        o.center = r(o.center)
    for st in strokes:
        st.pts = [r(p) for p in st.pts]
    for d in decor:
        d["center"] = list(r(d["center"]))
    for b in blocks:
        b.anchor = r(b.anchor)


def test_a_strip_with_furniture_is_read_in_bays_with_the_evidence():
    got = read(plan())
    assert len(got["strips"]) == 2 and not got["listed"], got["notes"]
    a, b = got["strips"]
    assert math.isclose(a["area_m2"], 5.9 * 1.5 - 0.0, rel_tol=0.05) or a["area_m2"] > 5
    assert a["guard_kind"] == "railing" and a["outer_line"]["kind"] == "single"
    assert a["outer_line"]["cover"] >= 0.9 and a["glazing"]["window_share"] >= 0.5
    assert len(a["strip_furniture"]) == 2 and len(a["furniture"]) == 2 and b["furniture"] == []     # the bay without a symbol shares the strip
    assert a["outer_line"]["entities"] and a["glazing"]["wall"] == ["GLZ"] and a["reason"]


def test_a_double_outer_line_is_a_parapet():
    got = read(plan(outer="double"))
    assert got["strips"] and all(r["guard_kind"] == "parapet" and r["outer_line"]["kind"] == "double" for r in got["strips"])


def test_the_strip_is_found_whatever_the_direction_of_the_wall():
    p = plan()
    rot(*p, 37.0)
    got = read(p)
    assert len(got["strips"]) == 2


def test_a_strip_with_no_furniture_and_no_label_is_listed_and_not_built():
    got = read(plan(furniture=False))
    assert not got["strips"] and len(got["listed"]) == 2 and "no outdoor furniture" in got["listed"][0]["why_not"]


def test_a_bay_with_a_room_label_is_a_room_and_is_left_out():
    got = read(plan(label=True))
    assert len(got["strips"]) == 1 and any("label" in n for n in got["notes"])


def test_a_strip_open_at_an_end_a_wall_stub_or_an_unglazed_wall_is_no_strip():
    assert not read(plan(ends=False))["strips"]
    stub = wall((3.0, 3.3), (3.0, 4.0), 0.2, "STUB")
    assert not read(plan(extra_walls=[stub]))["strips"]
    assert not read(plan(windows=False))["strips"]


def test_an_indoor_piece_makes_it_a_room():
    w, o, s, d, b = plan()
    piece = SimpleNamespace(type="bed_double", center=(3.0, 4.2), element_id=None, type_raw=None, evidence={}, entity="B")
    assert read((w, o, s, d, b))["strips"]
    got = read((w, o, s, d, b), [piece])
    assert not got["strips"] and any("indoor" in n for n in got["notes"])


def test_the_thresholds_are_one_value_in_the_defaults_the_builtin_and_the_accessor():
    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))["levels"]
    for k in OS.KEYS:
        assert data[k] == LR.BUILTIN_PARAMS[k], k
        assert k in LR.READING_TIME_KEYS, k
        assert OS.strip_params()[k] == data[k], k


def test_the_code_reads_the_defaults_file_value(tmp_path, monkeypatch):
    import wenart.brief as BR

    data = yaml.safe_load((ROOT / "wenart" / "defaults.yaml").read_text(encoding="utf-8"))
    data["levels"]["strip_furniture_min"] = 3                       # three symbols are needed now: the plan holds two
    f = tmp_path / "defaults.yaml"
    f.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert read(plan())["strips"]
    monkeypatch.setattr(BR, "DEFAULTS_PATH", f)
    assert OS.strip_params()["strip_furniture_min"] == 3
    got = read(plan())
    assert not got["strips"] and got["listed"], "the yaml value, not the built-in copy, decides"


# ------------------------------------------------------------------------------------------------ the levels stage
from wenart.levels import outdoor as OD            # noqa: E402
from wenart.schema import contracts as CT          # noqa: E402


def _stage(p, upper=True, upper_covers=True):
    rows = read(p)
    strips = [dict(r, level_id="L0", id=f"{r['id']}_L0") for r in rows["strips"]]
    listed = [dict(r, level_id="L0", id=f"{r['id']}_L0") for r in rows["listed"]]
    building = {"site": {"areas": [], "outdoor_strips": strips, "outdoor_strips_listed": listed}, "levels": [], "walls": [], "rooms": [],
                "furniture": [], "openings": []}
    levels = [{"id": "L0", "elevation": 0.0, "order": 0}] + ([{"id": "L1", "elevation": 3.15, "order": 1}] if upper else [])
    ground = [[0, 5.1], [12, 5.1], [12, 12], [0, 12]]
    top = [[0, 3.3 if upper_covers else 4.8], [12, 3.3 if upper_covers else 4.8], [12, 12], [0, 12]]
    outlines = {"L0": ground, **({"L1": top} if upper else {})}
    warnings, inferred = [], []
    out = OD.outdoor_spaces(building, levels, outlines, [], [], lambda x, y: -3.0, inferred, warnings)
    return out, building, warnings, inferred


def test_a_strip_with_furniture_under_the_storey_above_is_a_loggia_with_a_railing_on_the_outer_line():
    out, building, warnings, inferred = _stage(plan())
    assert [s["kind"] for s in out] == ["loggia", "loggia"] and all(s["level_id"] == "L0" for s in out), warnings
    s = out[0]
    assert s["inferred"] and s["method"] == "unlabelled strip" and s["decided_by"] == "code" and s["cover"] == "building"
    assert s["strip"]["decision"]["above"] == "L1" and s["strip"]["decision"]["above_cover"] >= 0.99
    assert s["guard"]["kind"] == "railing" and s["guard"]["height_m"] == OS.strip_params()["strip_parapet_m"]
    assert s["guard_edges"] == [s["strip"]["outer_line"]["line"]] and "outer line" in s["guard"]["reason"]
    assert any(i["item"] == f"outdoor space {s['id']}" for i in inferred)
    assert CT.check_outdoor_space(s, building) == []
    assert all(r["space"]["built"] for r in building["site"]["outdoor_strips"])


def test_a_double_line_gives_a_loggia_with_a_parapet():
    out, building, warnings, _ = _stage(plan(outer="double"))
    assert out and all(s["guard"]["kind"] == "parapet" and s["guard"]["thickness_m"] for s in out), warnings


def test_a_strip_with_no_storey_above_is_a_balcony():
    out, building, warnings, _ = _stage(plan(), upper=False)
    assert [s["kind"] for s in out] == ["balcony", "balcony"] and out[0]["strip"]["decision"]["above"] is None and out[0]["cover"] is None
    out, building, warnings, _ = _stage(plan(), upper=True, upper_covers=False)
    assert [s["kind"] for s in out] == ["balcony", "balcony"] and out[0]["strip"]["decision"]["above_cover"] < 0.8
    assert CT.check_outdoor_space(out[0], building) == []


def test_a_strip_with_a_room_label_is_a_room_and_one_with_no_furniture_builds_nothing():
    out, building, _w, _i = _stage(plan(label=True))
    assert len(out) == 1                                          # the labelled bay is left to its own reading
    out, building, _w, _i = _stage(plan(furniture=False))
    assert out == [] and len(building["site"]["outdoor_strips_listed"]) == 2 and not building["site"].get("outdoor_strips")


def test_the_reading_rows_and_the_space_keep_their_contract():
    rows = read(plan())
    for r in rows["strips"]:
        assert CT.check_unlabelled_strip(dict(r, id="ss_1_L0"), "x") == []
    bad = dict(rows["strips"][0])
    assert CT.check_unlabelled_strip(dict(bad, guard_kind="parapet"), "x"), "a single line is a railing"
    assert CT.check_unlabelled_strip(dict(bad, polygon=[[0, 0]]), "x")
    out, building, *_ = _stage(plan())
    assert CT.check_outdoor_space(dict(out[0], guard={"kind": "wall"}), building)
    assert CT.check_outdoor_space(dict(out[0], kind="balcony"), building), "the kind follows the decision"



# ---------------------------------------------------------------------------------------------- review pass 1, R1
def test_a_strip_whose_outer_line_is_drawn_on_a_stair_layer_is_no_candidate():
    w, o, st, d, b = plan()
    for s in st:
        s.layer = "STAIR"                         # the line is a stair's edge, not a wall or an outline
    got = OS.read_strips(w, o, st, d, [], b)
    assert not got["strips"] and not got["listed"]


@pytest.mark.parametrize("layer", ["FURNITURE", "SANITARY", "DIMENSION", "HATCH", "AXIS", "TEXT", "DOOR", "WINDOW", "DEFPOINTS"])
def test_a_line_of_another_role_never_forms_the_outer_line(layer):
    w, o, st, d, b = plan()
    for s in st:
        s.layer = layer
    got = OS.read_strips(w, o, st, d, [], b)
    assert not got["strips"] and not got["listed"], layer


def test_a_line_on_a_wall_or_unnamed_layer_still_forms_the_outer_line():
    for layer in ("WALL", "0", None):
        w, o, st, d, b = plan()
        for s in st:
            s.layer = layer
        assert len(OS.read_strips(w, o, st, d, [], b)["strips"]) == 2, layer


def test_a_bay_inside_a_room_of_its_level_is_no_candidate_and_says_so():
    from shapely.geometry import box as sbox

    w, o, st, d, b = plan()
    room = sbox(-0.5, 3.0, 12.5, 4.95)           # the strip lies inside a closed room of the level
    got = OS.read_strips(w, o, st, d, [], b, rooms=[room])
    assert not got["strips"] and not got["listed"]
    assert any("inside a room" in n for n in got["notes"])
    got = OS.read_strips(w, o, st, d, [], b, rooms=[sbox(100, 100, 110, 110)])       # a room elsewhere changes nothing
    assert len(got["strips"]) == 2
    # no furniture: still no candidate (the question flood of an indoor strip)
    w, o, st, d, b = plan(furniture=False)
    got = OS.read_strips(w, o, st, d, [], b, rooms=[room])
    assert not got["strips"] and not got["listed"]


def test_the_room_share_is_a_named_threshold():
    from shapely.geometry import box as sbox

    w, o, st, d, b = plan()
    part = sbox(-0.5, 3.0, 2.0, 4.95)             # about a third of the left bay lies in a room
    got = OS.read_strips(w, o, st, d, [], b, rooms=[part])
    assert len(got["strips"]) == 2                # under the default share: still a strip
    P = dict(LR._default_params(), strip_room_share_max=0.2)
    got = OS.read_strips(w, o, st, d, [], b, P, rooms=[part])
    assert len(got["strips"]) == 1                # over a lower share: that bay is a room


# ---------------------------------------------------------------------------------------------- review pass 1, R2
def test_a_bay_found_twice_stays_once_in_the_built_rows_and_in_the_listed_rows():
    for furniture in (True, False):
        w, o, st, d, b = plan(furniture=furniture)
        w.append(wall((0.0, 5.0), (12.0, 5.0), 0.2, "GLZ_COPY"))        # the glazing wall drawn twice: the same two bays found again
        got = OS.read_strips(w, o, st, d, [], b)
        rows = got["strips" if furniture else "listed"]
        assert len(rows) == 2, got["notes"]
        assert not got["listed" if furniture else "strips"]
        assert rows[0]["glazing"]["wall"] == ["GLZ"]                        # the first of each stays
        assert any("found twice" in n for n in got["notes"])


def test_the_duplicate_rule_keeps_bays_that_only_touch():
    rows = [{"id": "a", "polygon": [[0, 0], [2, 0], [2, 1], [0, 1]]}, {"id": "b", "polygon": [[2, 0], [4, 0], [4, 1], [2, 1]]},
            {"id": "c", "polygon": [[0.1, 0], [2.1, 0], [2.1, 1], [0.1, 1]]}]
    assert [r["id"] for r in OS.duplicates_dropped(rows)] == ["a", "b"]


# ---------------------------------------------------------------------------------------------- review pass 1, M1
def test_the_numbers_the_reader_used_unnamed_are_named_thresholds_that_change_the_result():
    base = dict(LR._default_params())
    assert len(OS.read_strips(*plan()[:3], plan()[3], [], plan()[4], base)["strips"]) == 2
    for key, value in (("strip_wall_min_m", 20.0),          # the glazing wall (12 m) is too short
                       ("strip_window_tol_m", -1.0),        # no window belongs to it
                       ("strip_outer_min_m", 20.0),         # the outer line is too short
                       ("strip_partner_cover_min", 0.5)):   # (single line: no change below)
        w, o, st, d, b = plan()
        got = OS.read_strips(w, o, st, d, [], b, dict(base, **{key: value}))
        assert (len(got["strips"]) == 0) == (key != "strip_partner_cover_min"), key
    w, o, st, d, b = plan(outer="double")
    assert OS.read_strips(w, o, st, d, [], b, dict(base))["strips"][0]["outer_line"]["kind"] == "double"
    got = OS.read_strips(w, o, st, d, [], b, dict(base, strip_partner_cover_min=1.5))     # the partner no longer covers enough
    assert got["strips"][0]["outer_line"]["kind"] == "single"
    w, o, st, d, b = plan()
    ev = OS.read_strips(w, o, st, d, [], b, dict(base, strip_confidence=0.4))["strips"][0]["evidence"][0]
    assert ev["confidence"] == 0.4
