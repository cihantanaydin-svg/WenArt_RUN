"""Drawing-style variants of the bench (3 Dec 2026, queue item #47): ``wenart.datasets.bench_styles``.

Each style on a small generated building (two floors of one flat: 25 cm outer walls, two 10 cm partitions, a living
room with a stair, a kitchen, a bathroom with a tub): the thin walls become unfilled face-line pairs, the thick ones stay
hatched; layer0 leaves no layer but "0"; mm_turned is in millimetres, mirrored and turned, and its truth follows the
drawing; lookalikes adds lines of known answers where the truth gives a place; the source project and the default
conversion are untouched; the bench scorer sees the same wall material in every style.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil

import ezdxf
import pytest
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from wenart.datasets import bench as BN
from wenart.datasets import bench_styles as BS
from wenart.datasets import swiss_convert as SCV

ANGLE = 11.0


def _row(sub, etype, poly, floor, area_id="", unit="u1"):
    g = affinity.rotate(poly, ANGLE, origin=(50.0, 20.0))
    return {"apartment_id": "a1", "area_id": area_id, "building_id": "515151", "entity_subtype": sub,
            "entity_type": etype, "floor_id": floor, "geometry": g.wkt, "site_id": "7", "unit_id": unit}


def _floor_rows(floor: str) -> list:
    t = 0.25
    walls = [box(0, 0, 10, t), box(0, 7 - t, 10, 7), box(0, 0, t, 7), box(10 - t, 0, 10, 7),
             box(5.95, t, 6.05, 7 - t), box(6.05, 3.45, 10 - t, 3.55)]
    rows = [_row("WALL", "separator", w, floor) for w in walls]
    rows += [_row("DOOR", "opening", box(5.95, 1.0, 6.05, 1.9), floor),
             _row("DOOR", "opening", box(5.95, 4.5, 6.05, 5.4), floor),
             _row("WINDOW", "opening", box(1.5, 0.0, 3.0, t), floor),
             _row("WINDOW", "opening", box(7.0, 0.0, 8.5, t), floor),
             _row("LIVING_ROOM", "area", box(t, t, 5.95, 7 - t), floor, "1"),
             _row("KITCHEN", "area", box(6.05, t, 10 - t, 3.45), floor, "2"),
             _row("BATHROOM", "area", box(6.05, 3.55, 10 - t, 7 - t), floor, "3"),
             _row("BATHTUB", "feature", box(8.0, 5.95, 9.7, 6.7), floor),
             _row("STAIRS", "feature", box(t, 4.0, 1.25, 6.7), floor)]
    return rows


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    root = tmp_path_factory.mktemp("styles")
    src = root / "bench"
    SCV.convert_building({"9001": _floor_rows("9001"), "9002": _floor_rows("9002")}, src, "swiss-b515151", seed=3,
                         overrides={"unit": "cm", "insunits": 5, "dims_as_entities": True})
    (src / "manifest.json").write_text(json.dumps({"projects": [{"project": "swiss-b515151"}]}), encoding="utf-8")
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (src / "swiss-b515151").rglob("*")
              if p.is_file()}
    out = {}
    for st in BS.STYLES:
        BS.style_bench(src, root / st, st, seed=7)
        out[st] = root / st / "swiss-b515151"
    return {"src": src / "swiss-b515151", "before": before, "root": root, **out}


def _truth(pdir):
    return json.loads((pdir / "truth" / "reading_truth.json").read_text(encoding="utf-8"))


def _to_truth(truth, xy, lid="L0"):
    upm = truth["drawing"]["units_per_metre"]
    pl = next(p for p in truth["drawing"]["plans"] if lid in p["levels"])
    return (xy[0] / upm - pl["origin_m"][0], xy[1] / upm - pl["origin_m"][1])


def _thin(truth, lid="L0"):
    return [w for w in truth["per_level"][lid]["walls"] if w["thickness"] <= BS.THIN_MAX_M + 1e-9]


def _hatched(doc, truth, lid="L0"):
    upm = truth["drawing"]["units_per_metre"]
    lay = truth["style"]["layers"]
    hl = lay["wall"] if truth["style"].get("hatch_on_wall_layer") else lay["hatch"]
    out = []
    for h in doc.modelspace().query("HATCH"):
        if h.dxf.layer != hl:
            continue
        g = BS._hatch_geom(h, upm)
        if g is not None:
            pl = next(p for p in truth["drawing"]["plans"] if lid in p["levels"])
            out.append(affinity.translate(g, -pl["origin_m"][0], -pl["origin_m"][1]))
    return unary_union(out)


def test_source_and_default_untouched(bench):
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in bench["src"].rglob("*") if p.is_file()}
    assert after == bench["before"]
    t = _truth(bench["src"])
    assert "unfilled_material" not in t["drawing"] and "style_variant" not in t
    # the default conversion is deterministic and unchanged by the tool: converting again gives the same bytes
    again = bench["root"] / "again"
    SCV.convert_building({"9001": _floor_rows("9001"), "9002": _floor_rows("9002")}, again, "swiss-b515151", seed=3,
                         overrides={"unit": "cm", "insunits": 5, "dims_as_entities": True})
    for f in ("plan.dxf", "truth/reading_truth.json"):
        assert (again / "swiss-b515151" / f).read_bytes() == (bench["src"] / f).read_bytes()


def test_thin_pairs_counts_and_lines(bench):
    src, dst = _truth(bench["src"]), _truth(bench["thin_pairs"])
    assert dst["per_level"] == src["per_level"] and dst["levels"] == src["levels"]
    assert dst["style_variant"]["style"] == "thin_pairs"
    thin = _thin(src)
    assert len(thin) == 2 and all(w["thickness"] == pytest.approx(0.10) for w in thin)
    assert len(src["per_level"]["L0"]["walls"]) - len(thin) == 4
    doc0, doc = ezdxf.readfile(str(bench["src"] / "plan.dxf")), ezdxf.readfile(str(bench["thin_pairs"] / "plan.dxf"))
    assert not doc.audit().has_errors
    h0, h1 = _hatched(doc0, src), _hatched(doc, dst)
    for w in thin:                                  # the thin walls lose their hatch, the thick ones keep it
        mid = Point((w["start"][0] + w["end"][0]) / 2, (w["start"][1] + w["end"][1]) / 2)
        assert h0.contains(mid) and not h1.buffer(0.01).contains(mid)
    for w in src["per_level"]["L0"]["walls"]:
        if w["thickness"] > BS.THIN_MAX_M:
            mid = Point((w["start"][0] + w["end"][0]) / 2, (w["start"][1] + w["end"][1]) / 2)
            assert h1.contains(mid)
    # two face lines per thin wall, its thickness apart, on the wall layer
    wl = dst["style"]["layers"]["wall"]
    segs = [(_to_truth(dst, e.dxf.start), _to_truth(dst, e.dxf.end)) for e in doc.modelspace().query("LINE")
            if e.dxf.layer == wl]
    for w in thin:
        axis = LineString([w["start"], w["end"]])
        ux = (w["end"][0] - w["start"][0]) / axis.length
        uy = (w["end"][1] - w["start"][1]) / axis.length
        faces = {}
        for a, b in segs:
            ln = LineString([a, b])
            if ln.length < 0.3 or abs(((b[0] - a[0]) * uy - (b[1] - a[1]) * ux) / ln.length) > 0.01:
                continue
            d = (a[0] - w["start"][0]) * uy - (a[1] - w["start"][1]) * ux
            if abs(abs(d) - w["thickness"] / 2) < 0.003 and ln.distance(axis) < 0.06:
                faces.setdefault(round(d, 3), 0.0)
                faces[round(d, 3)] += ln.length
        assert len(faces) == 2, faces
        assert all(v >= 0.5 * axis.length for v in faces.values())
    # the scorer sees the same wall material as on the default drawing (the unfilled part listed in the truth)
    m0 = BN.truth_material(bench["src"], src)["L0"]
    m1 = BN.truth_material(bench["thin_pairs"], dst)["L0"]
    assert m1.symmetric_difference(m0).area < 0.01 * m0.area
    assert dst["drawing"]["unfilled_material"]["L0"]


def test_layer0_has_no_layer_names(bench):
    dst = _truth(bench["layer0"])
    doc = ezdxf.readfile(str(bench["layer0"] / "plan.dxf"))
    # "Defpoints" is the CAD system layer the DXF writer keeps for dimensions (no entity on it)
    assert {lay.dxf.name for lay in doc.layers} <= {"0", "Defpoints"}
    assert all(e.dxf.layer == "0" for e in doc.modelspace())
    assert all(e.dxf.layer == "0" for blk in doc.blocks for e in blk)
    assert any(blk.name.startswith("*D") for blk in doc.blocks)         # blocks kept (the dimensions' own)
    assert set(dst["style"]["layers"].values()) == {"0"}
    assert dst["per_level"] == _truth(bench["src"])["per_level"]
    tp = ezdxf.readfile(str(bench["thin_pairs"] / "plan.dxf"))
    assert len(doc.modelspace()) == len(tp.modelspace())
    m = BN.truth_material(bench["layer0"], dst)["L0"]
    m1 = BN.truth_material(bench["thin_pairs"], _truth(bench["thin_pairs"]))["L0"]
    assert m.symmetric_difference(m1).area < 0.01 * m1.area


def _angle(w):
    return math.degrees(math.atan2(w["end"][1] - w["start"][1], w["end"][0] - w["start"][0])) % 180.0


def _orient(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def test_mm_turned_truth_follows_the_drawing(bench):
    src, dst = _truth(bench["src"]), _truth(bench["mm_turned"])
    doc = ezdxf.readfile(str(bench["mm_turned"] / "plan.dxf"))
    assert doc.header["$INSUNITS"] == 4 and dst["drawing"]["units_per_metre"] == 1000.0
    assert dst["style"]["unit"] == "mm" and dst["style_variant"]["turn_deg"] == BS.TURN_DEG
    for lid in ("L0", "L1"):
        a, b = src["per_level"][lid], dst["per_level"][lid]
        assert {k: len(v) for k, v in a.items()} == {k: len(v) for k, v in b.items()}
        for w0, w1 in zip(a["walls"], b["walls"]):
            assert math.dist(w1["start"], w1["end"]) == pytest.approx(math.dist(w0["start"], w0["end"]), abs=1e-5)
            assert w1["thickness"] == w0["thickness"]
            want = ((180.0 - _angle(w0)) + BS.TURN_DEG) % 180.0          # mirrored, then turned
            assert min(abs(_angle(w1) - want), 180.0 - abs(_angle(w1) - want)) < 0.01
        for r0, r1 in zip(a["rooms"], b["rooms"]):
            assert Polygon(r1["polygon"]).area == pytest.approx(Polygon(r0["polygon"]).area, rel=1e-4)
        c0 = [r["centroid"] for r in a["rooms"]]
        c1 = [r["centroid"] for r in b["rooms"]]
        assert _orient(*c0) * _orient(*c1) < 0                          # the plan is mirrored
    # the first level's walls start at the origin again
    rects = unary_union([BS.wall_rect(w) for w in dst["per_level"]["L0"]["walls"]])
    assert rects.bounds[0] == pytest.approx(0.0, abs=1e-4) and rects.bounds[1] == pytest.approx(0.0, abs=1e-4)
    # sheet = truth + origin: the truth walls lie on the drawing's material as on the default drawing
    for lid in ("L0", "L1"):
        m0 = BN.truth_material(bench["src"], src)[lid]
        m1 = BN.truth_material(bench["mm_turned"], dst)[lid]
        r0 = unary_union([BS.wall_rect(w) for w in src["per_level"][lid]["walls"]])
        r1 = unary_union([BS.wall_rect(w) for w in dst["per_level"][lid]["walls"]])
        assert r1.intersection(m1).area / r1.area == pytest.approx(r0.intersection(m0).area / r0.area, abs=0.005)
        assert m1.area == pytest.approx(m0.area, rel=0.01)
        for door in dst["per_level"][lid]["doors"]:      # a door stands in its wall's gap, its jambs half its width away
            assert m1.distance(Point(door["center"])) == pytest.approx(door["width"] / 2, abs=0.01)
    # texts readable: turned with the drawing, never mirrored
    texts = {e.dxf.handle: e for e in doc.modelspace().query("TEXT")}
    before = {e.dxf.handle: e for e in ezdxf.readfile(str(bench["thin_pairs"] / "plan.dxf")).modelspace().query("TEXT")}
    assert texts and set(texts) == set(before)
    assert all(e.dxf.get("text_generation_flag", 0) == 0 for e in texts.values())
    for h, e in texts.items():
        want = (before[h].dxf.get("rotation", 0.0) + BS.TURN_DEG) % 360.0
        assert min(abs(e.dxf.rotation - want), 360.0 - abs(e.dxf.rotation - want)) < 1e-3
        assert e.dxf.text == before[h].dxf.text
    assert len(doc.modelspace().query("DIMENSION")) == len(ezdxf.readfile(str(bench["src"] / "plan.dxf"))
                                                           .modelspace().query("DIMENSION"))


def test_lookalikes_known_answers(bench):
    dst = _truth(bench["lookalikes"])
    assert dst["per_level"] == _truth(bench["src"])["per_level"]
    items = dst["lookalikes"]["L0"]
    kinds = sorted(it["kind"] for it in items)
    assert kinds == ["counter", "low_wall", "railing", "shower_screen"]
    tl = dst["per_level"]["L0"]
    walls = unary_union([BS.wall_rect(w) for w in tl["walls"]])
    rooms = {r["room_type"]: Polygon(r["polygon"]) for r in tl["rooms"]}
    for it in items:
        band = LineString([it["band"]["start"], it["band"]["end"]]).buffer(max(it["band"]["width"], 0.01) / 2,
                                                                          cap_style=2)
        assert band.intersection(walls).area < 0.02 * band.area, it        # never on a wall
        assert it["layer_class"] in ("wall", "zero", "own")
    by = {it["kind"]: it for it in items}
    assert rooms["kitchen"].contains(LineString([by["counter"]["band"]["start"], by["counter"]["band"]["end"]]))
    assert rooms["bathroom"].buffer(0.01).contains(Point(by["shower_screen"]["band"]["start"]))
    assert by["low_wall"]["band"]["width"] in BS.LOW_WALL_WIDTHS_M and len(by["low_wall"]["lines"]) in (2, 3)
    assert by["railing"]["band"]["width"] in BS.RAIL_WIDTHS_M
    # drawn on their layers, every listed line
    doc = ezdxf.readfile(str(bench["lookalikes"] / "plan.dxf"))
    drawn = set()
    for e in doc.modelspace().query("LINE"):
        a = tuple(round(v, 6) for v in _to_truth(dst, e.dxf.start, "L0"))
        b = tuple(round(v, 6) for v in _to_truth(dst, e.dxf.end, "L0"))
        drawn.add((e.dxf.layer, (a, b)))
    l0 = {(it["layer"], tuple(map(tuple, ln))) for it in items for ln in it["lines"]}
    for lay, (a, b) in l0:
        assert any(lay == dl and math.dist(a, da) < 1e-4 and math.dist(b, db) < 1e-4 for dl, (da, db) in drawn)
    # deterministic in the seed
    again = bench["root"] / "again_la"
    BS.style_project(bench["src"], again, "lookalikes", seed=7)
    assert (again / "plan.dxf").read_bytes() == (bench["lookalikes"] / "plan.dxf").read_bytes()
    shutil.rmtree(again)


def test_lookalike_hits_and_turned_lookalikes():
    it = {"band": {"start": [0.0, 0.0], "end": [2.0, 0.0], "width": 0.1}}
    on = {"start": [0.1, 0.01], "end": [1.9, 0.01], "thickness": 0.1}
    off = {"start": [0.0, 1.0], "end": [2.0, 1.0], "thickness": 0.1}
    across = {"start": [1.0, -1.0], "end": [1.0, 1.0], "thickness": 0.1}
    assert BS.lookalike_hits([it], [on, off, across]) == [[0]]
    # a look-alike moves with the truth in mm_turned
    truth = {"levels": [{"id": "L0"}], "per_level": {"L0": {"walls": [{"start": [0, 0], "end": [4, 0],
                                                                      "thickness": 0.2}]}},
             "lookalikes": {"L0": [{"band": {"start": [1.0, 1.0], "end": [2.0, 1.0], "width": 0.1},
                                    "lines": [[[1.0, 1.0], [2.0, 1.0]]]}]}, "drawing": {"plans": []}}
    BS.turn_truth(truth)
    w = truth["per_level"]["L0"]["walls"][0]
    b = truth["lookalikes"]["L0"][0]["band"]
    assert math.dist(b["start"], b["end"]) == pytest.approx(1.0, abs=1e-5)
    # the look-alike keeps its place against the wall: 1 m off its axis, 1 m from its start along it
    ux, uy = (w["end"][0] - w["start"][0]) / 4.0, (w["end"][1] - w["start"][1]) / 4.0
    d = (b["start"][0] - w["start"][0], b["start"][1] - w["start"][1])
    assert abs(d[0] * ux + d[1] * uy) == pytest.approx(3.0, abs=1e-5) or \
        abs(d[0] * ux + d[1] * uy) == pytest.approx(1.0, abs=1e-5)
    assert abs(d[0] * uy - d[1] * ux) == pytest.approx(1.0, abs=1e-5)


def test_w7_decisions_judged_in_the_truth_frame(tmp_path):
    truth = {"per_level": {"L0": {"walls": [{"start": [0.0, 0.0], "end": [4.0, 0.0], "thickness": 0.1}]}}}
    meta = {"lookalikes": {"L0": [{"kind": "low_wall", "band": {"start": [0.0, 3.0], "end": [2.0, 3.0],
                                                                "width": 0.12}}]}}
    rec = lambda line, ans: {"kind": "thin_wall", "rule": "r", "final_answer": ans, "level_id": "L0",  # noqa: E731
                             "line": line, "features": {"width": 0.1}}
    moves = {"L0": {"shift_m": [1.0, 0.0], "rot_deg": 0.0}}            # the reading sits 1 m right of the truth
    (tmp_path / "reading_check").mkdir()
    (tmp_path / "reading_check" / "decisions_L0.json").write_text(json.dumps({"records": [
        rec([[1.5, 0.0], [4.5, 0.0]], "wall"), rec([[1.2, 3.0], [2.8, 3.0]], "wall"), rec([[1.0, 6.0], [3.0, 6.0]], "wall"),
        rec([[1.0, 9.0], [3.0, 9.0]], "notation"), {"kind": "gap_kind"}]}), encoding="utf-8")
    got = BS.w7_decisions(tmp_path, truth, meta, moves)
    assert (got["candidates"], got["kept"], got["kept_on_truth"], got["kept_on_lookalike"], got["kept_other"]) == \
        (4, 3, 1, 1, 1)
    assert got["kept_on_lookalike_by_kind"] == {"low_wall": 1} and got["by_rule"] == {"r|wall": 3, "r|notation": 1}


def test_room_split_at_a_lookalike():
    it = {"band": {"start": [2.0, 0.0], "end": [2.0, 4.0], "width": 0.15}}
    truth_rooms = [box(0, 0, 4, 4)]
    assert BS.room_split_at(it, truth_rooms, [box(0, 0, 2, 4), box(2, 0, 4, 4)])
    assert not BS.room_split_at(it, truth_rooms, [box(0, 0, 4, 4)])
    assert not BS.room_split_at(it, truth_rooms, [box(0, 0, 4, 1), box(0, 1, 4, 4)])   # split elsewhere
