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
import os
import shutil
from pathlib import Path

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
             box(5.95, t, 6.05, 7 - t), box(6.05, 3.45, 10 - t, 3.55),
             box(1.25, t, 1.35, 1.35), box(t, 1.25, 1.25, 1.35)]          # a shaft closed on all sides (fix round C1)
    rows = [_row("WALL", "separator", w, floor) for w in walls]
    rows += [_row("DOOR", "opening", box(5.95, 1.0, 6.05, 1.9), floor),
             _row("DOOR", "opening", box(5.95, 4.5, 6.05, 5.4), floor),
             _row("WINDOW", "opening", box(1.5, 0.0, 3.0, t), floor),
             _row("WINDOW", "opening", box(7.0, 0.0, 8.5, t), floor),
             _row("LIVING_ROOM", "area", box(t, t, 5.95, 7 - t), floor, "1"),
             _row("KITCHEN", "area", box(6.05, t, 10 - t, 3.45), floor, "2"),
             _row("BATHROOM", "area", box(6.05, 3.55, 10 - t, 7 - t), floor, "3"),
             _row("SHAFT", "area", box(t, t, 1.25, 1.25), floor, "4"),
             _row("BATHTUB", "feature", box(8.0, 5.95, 9.7, 6.7), floor),
             _row("KITCHEN", "feature", box(9.15, 0.3, 9.7, 3.4), floor),   # the kitchen run, along the east wall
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
    assert len(thin) == 4 and all(w["thickness"] == pytest.approx(0.10) for w in thin)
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
        c0 = [r["centroid"] for r in a["rooms"]][:3]
        c1 = [r["centroid"] for r in b["rooms"]][:3]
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


# --- fix round (3 Dec 2026): C1, F2, M1, m1-m6, F3-F5 ------------------------------------------------------------

GOLDEN = {"plan.dxf": "4b7370ba07f6d80597212f95e7600aee239777406e5a0007132058ae3f9f0e4b",
          "truth/reading_truth.json": "56a08dffbfa5e92a5c69f7b2532eff18e6a2c21b977707592f68243a2c08746a"}


def _stable_sha(path) -> str:
    """The sha256 of a file; for a DXF, its CLASSES section's lines sorted first: ezdxf writes the class records in an
    order that follows Python's string hash seed (two orders seen), nothing a reader reads."""
    text = Path(path).read_text(encoding="utf-8") if str(path).endswith(".dxf") else None
    if text is None:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    i = text.find("\n  2\nCLASSES\n")
    j = text.find("\n  0\nENDSEC", i + 1) if i >= 0 else -1
    if i >= 0 and j > i:
        text = text[:i] + "\n".join(sorted(text[i:j].split("\n"))) + text[j:]
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_default_conversion_golden(bench):
    """m5: the converted test building is as stored (a change to the converter fails here)."""
    for f, sha in GOLDEN.items():
        assert _stable_sha(bench["src"] / f) == sha, f


def _evenodd_hatch(doc, truth, lid="L0"):
    upm = truth["drawing"]["units_per_metre"]
    lay = truth["style"]["layers"]
    want = {lay.get("wall"), lay.get("hatch")}
    pl = next(p for p in truth["drawing"]["plans"] if lid in p["levels"])
    out = []
    for h in doc.modelspace().query("HATCH"):
        if h.dxf.layer not in want:
            continue
        g = Polygon()
        for path_ in h.paths:
            g = g.symmetric_difference(Polygon([(v[0] / upm, v[1] / upm) for v in path_.vertices]).buffer(0))
        out.append(affinity.translate(g, -pl["origin_m"][0], -pl["origin_m"][1]))
    return unary_union(out)


def _wall_segments(doc, truth, lid="L0"):
    lay = truth["style"]["layers"]["wall"]
    segs = []
    for e in doc.modelspace():
        if e.dxf.layer != lay:
            continue
        if e.dxftype() == "LINE":
            segs.append((_to_truth(truth, e.dxf.start, lid), _to_truth(truth, e.dxf.end, lid)))
        elif e.dxftype() == "LWPOLYLINE":
            pts = [_to_truth(truth, q, lid) for q in e.get_points("xy")]
            if e.closed:
                pts.append(pts[0])
            segs += list(zip(pts, pts[1:]))
    return segs


def test_closed_shaft_stays_open_c1(bench):
    """C1: a room closed by a wall ring (the shaft) is a hole of the wall hatch in every style, as in the default."""
    src = _truth(bench["src"])
    shaft = next(r for r in src["per_level"]["L0"]["rooms"] if r["room_type"] == "shaft")
    c = Point(shaft["centroid"])
    d0 = ezdxf.readfile(str(bench["src"] / "plan.dxf"))
    assert not _evenodd_hatch(d0, src).contains(c)
    assert not BN.truth_material(bench["src"], src)["L0"].contains(c)    # the scorer reads it even-odd too (m0)
    for st in ("thin_pairs", "lookalikes", "mm_turned"):
        t = _truth(bench[st])
        doc = ezdxf.readfile(str(bench[st] / "plan.dxf"))
        cc = Point(next(r for r in t["per_level"]["L0"]["rooms"] if r["room_type"] == "shaft")["centroid"])
        assert not _evenodd_hatch(doc, t).contains(cc), st
        um = unary_union([BS._rec_poly(r) for r in t["drawing"]["unfilled_material"]["L0"]])
        assert not um.contains(cc), st
    # BS._hatch_geom reads the default drawing's holed hatch even-odd (its hole paths carry the EXTERNAL flag)
    geoms = [BS._hatch_geom(h, src["drawing"]["units_per_metre"]) for h in d0.modelspace().query("HATCH")]
    assert any(g is not None and any(len(p.interiors) for p in BS._polys(g)) for g in geoms)


def test_every_thin_wall_faced_and_joined_f2(bench):
    """F2: every thin truth wall of 0.5 m or more has both face lines (less its openings and junctions), every
    face-line end meets another wall line (no break), no face line is shorter than MIN_SEG_M."""
    t = _truth(bench["thin_pairs"])
    doc = ezdxf.readfile(str(bench["thin_pairs"] / "plan.dxf"))
    segs = _wall_segments(doc, t)
    lines = [(_to_truth(t, e.dxf.start), _to_truth(t, e.dxf.end)) for e in doc.modelspace().query("LINE")
             if e.dxf.layer == t["style"]["layers"]["wall"]]
    tl = t["per_level"]["L0"]
    ops = [(o["center"], o["width"]) for k in ("doors", "windows") for o in tl[k]]
    for w in _thin(t):
        axis = LineString([w["start"], w["end"]])
        if axis.length < 0.5:
            continue
        band = axis.buffer(w["thickness"] / 2 + 0.01, cap_style=2)
        ux, uy = (w["end"][0] - w["start"][0]) / axis.length, (w["end"][1] - w["start"][1]) / axis.length
        cov = sum(LineString([a, b]).intersection(band).length for a, b in segs if math.dist(a, b) > 1e-9 and
                  abs((b[0] - a[0]) * uy - (b[1] - a[1]) * ux) / math.dist(a, b) < 0.01)
        gaps = sum(wd for c, wd in ops if axis.distance(Point(c)) < w["thickness"])
        assert cov >= 0.9 * 2 * (axis.length - gaps - 0.4), (w, cov)     # 0.2 m at each end for the junctions
    geoms = [LineString(s) for s in segs if math.dist(*s) > 1e-9]
    for a, b in lines:
        assert math.dist(a, b) >= BS.MIN_SEG_M
        for p in (a, b):
            assert sum(1 for g in geoms if g.distance(Point(p)) < 1e-4) >= 2, p     # itself and one more


def test_joined_vertices_drop_a_vertex_not_a_segment():
    assert BS._joined_vertices([(0, 0), (1, 0), (1.003, 0), (2, 0)]) == [(0, 0), (1, 0), (2, 0)]
    assert BS._joined_vertices([(0, 0), (1, 0), (1.002, 0.0)]) == [(0, 0), (1.002, 0.0)]
    assert BS._joined_vertices([(0, 0), (0.001, 0)]) == []


def test_source_never_overwritten_m1(bench, tmp_path):
    src_bench = bench["src"].parent
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in src_bench.rglob("*") if p.is_file()}
    with pytest.raises(BS.UnsafeTarget):
        BS.style_bench(src_bench, src_bench, "mm_turned")
    with pytest.raises(BS.UnsafeTarget):
        BS.style_bench(src_bench, bench["src"] / "x", "mm_turned")
    with pytest.raises(BS.UnsafeTarget):
        BS.style_project(bench["src"], bench["src"], "thin_pairs")
    with pytest.raises(BS.UnsafeTarget):                 # a style of a style needs restyle
        BS.style_bench(bench["thin_pairs"].parent, tmp_path / "again", "mm_turned")
    assert not (tmp_path / "again" / "swiss-b515151").exists()
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in src_bench.rglob("*") if p.is_file()}
    assert after == before
    got = BS.style_project(bench["thin_pairs"], tmp_path / "re" / "p", "thin_pairs", restyle=True)
    assert got["thin_pairs"]
    assert _truth(tmp_path / "re" / "p")["style_variant"]["restyled_from"]["style"] == "thin_pairs"


def _arc_ends(doc, upm):
    out = []
    for e in doc.modelspace().query("ARC"):
        c, r = e.dxf.center, e.dxf.radius
        for a in (e.dxf.start_angle, e.dxf.end_angle):
            out.append(((c[0] + r * math.cos(math.radians(a))) / upm, (c[1] + r * math.sin(math.radians(a))) / upm))
    return out


def test_mm_turned_arcs_dimension_texts_and_stairs_m1_m3_m5(bench):
    tp, mm = _truth(bench["thin_pairs"]), _truth(bench["mm_turned"])
    d0 = ezdxf.readfile(str(bench["thin_pairs"] / "plan.dxf"))
    d1 = ezdxf.readfile(str(bench["mm_turned"] / "plan.dxf"))
    q = BS._turn(BS.TURN_DEG)
    sheets, offsets = BS.turned_layout(tp)
    want = []
    for p in _arc_ends(d0, tp["drawing"]["units_per_metre"]):
        k = min(range(len(sheets)), key=lambda i: sheets[i].distance(Point(p)))
        x, y = q(p)
        want.append((x + offsets[k][0], y + offsets[k][1]))
    got = _arc_ends(d1, mm["drawing"]["units_per_metre"])
    assert len(got) == len(want) > 0
    for p in want:                                       # each arc end lands where the mirrored, turned one does
        assert min(math.dist(p, g) for g in got) < 0.002

    def texts(doc):
        return sorted(e.plain_text() for d in doc.modelspace().query("DIMENSION")
                      for e in doc.blocks[d.dxf.geometry] if e.dxftype() == "MTEXT")
    assert texts(d0) and texts(d1) == texts(d0)
    for s in mm["per_level"]["L0"]["stairs"]:          # m3: the turned footprint is kept
        assert len(s["corners"]) == 4 and s["box_is_envelope"]


def test_layer0_keeps_colours_f4(bench):
    tp = ezdxf.readfile(str(bench["thin_pairs"] / "plan.dxf"))
    lay_col = {lay.dxf.name: lay.color for lay in tp.layers}
    want = sorted(e.dxf.get("color", 256) if e.dxf.get("color", 256) != 256 else abs(lay_col.get(e.dxf.layer, 7))
                  for e in tp.modelspace())
    l0 = ezdxf.readfile(str(bench["layer0"] / "plan.dxf"))
    nc = ezdxf.readfile(str(bench["layer0_nocolour"] / "plan.dxf"))
    assert sorted(e.dxf.get("color", 256) for e in l0.modelspace()) == want
    assert len({e.dxf.get("color", 256) for e in l0.modelspace()}) > 2
    assert all(e.dxf.layer == "0" for e in nc.modelspace())
    assert {e.dxf.get("color", 256) for e in nc.modelspace() if e.dxftype() != "HATCH"} <= {256, 7}


def test_lookalike_cues_counters_and_low_wall_guard_f3_f5_m6(bench):
    t = _truth(bench["lookalikes"])
    doc = ezdxf.readfile(str(bench["lookalikes"] / "plan.dxf"))
    texts = {e.dxf.text for e in doc.modelspace().query("TEXT")}
    for items in t["lookalikes"].values():
        for it in items:
            if it["kind"] == "low_wall":
                assert ("cue" in it) == (it["layer_class"] != "own")
                if "cue" in it:
                    assert it["cue"] in BS.LOW_WALL_CUES and it["cue"] in texts
            if it["kind"] == "counter":                # along the drawn kitchen run (east wall, x = 9.75 - 0.6)
                assert it["by_fixtures"]
                assert it["band"]["start"][0] == pytest.approx(9.15, abs=0.05)
                assert it["band"]["end"][0] == pytest.approx(9.15, abs=0.05)
    walls = unary_union([BS.wall_rect(w) for w in t["per_level"]["L0"]["walls"]])
    for it in t["lookalikes"]["L0"]:
        if it["kind"] == "low_wall":
            band = LineString([it["band"]["start"], it["band"]["end"]]).buffer(it["band"]["width"] / 2, cap_style=2)
            assert band.intersection(walls).area <= 0.01 * band.area


def test_compare_failures_column_m4(tmp_path):
    for w, scores in (("a", {"p1": 80.0, "p2": 60.0}), ("b", {"p1": 90.0, "p2": None})):
        for n, tot in scores.items():
            d = tmp_path / w / n
            d.mkdir(parents=True)
            res = {"error": "crash"} if tot is None else {
                "total": tot, "room_types": {"matched": 0, "right": 0},
                **{k: {"truth": 1, "read": 1, "matched": 1} for k in ("levels", "rooms", "walls", "doors", "windows",
                                                                     "stairs")}}
            (d / "bench_score.json").write_text(json.dumps(res), encoding="utf-8")
    out = BS.compare([tmp_path / "a", tmp_path / "b"], ["a", "b"], tmp_path / "cmp")
    assert out["projects"] == ["p1"] and out["failures"]["b"]["failed"] == ["p2"]
    assert out["failures"]["a"]["mean_total_fail0"] == 70.0 and out["failures"]["b"]["mean_total_fail0"] == 45.0


# --- second review (3 Dec 2026): the tool never writes through a link, over another bench or around its source --------

def _tree(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(root).rglob("*")
            if p.is_file() and not p.is_symlink()}


@pytest.fixture()
def two_benches(bench, tmp_path):
    """A source bench of two projects and another bench (an original, same project names) beside it."""
    src = tmp_path / "src"
    for name in ("swiss-b515151", "swiss-b515152"):
        shutil.copytree(bench["src"], src / name)
    (src / "manifest.json").write_text(json.dumps({"projects": [{"project": "swiss-b515151"},
                                                                {"project": "swiss-b515152"}]}), encoding="utf-8")
    other = tmp_path / "other"
    shutil.copytree(src, other)
    return src, other


def test_a_symlinked_project_folder_is_refused(two_benches, tmp_path):
    src, other = two_benches
    before_src, before_other = _tree(src), _tree(other)
    for target in (src / "swiss-b515152", other / "swiss-b515151"):   # a sibling source project, another bench's
        out = tmp_path / f"out_{target.parent.name}"
        out.mkdir()
        (out / "swiss-b515151").symlink_to(target, target_is_directory=True)
        with pytest.raises(BS.UnsafeTarget):
            BS.style_bench(src, out, "thin_pairs")
        with pytest.raises(BS.UnsafeTarget):
            BS.style_project(src / "swiss-b515151", out / "swiss-b515151", "thin_pairs", out_dir=out)
    assert _tree(src) == before_src and _tree(other) == before_other


def test_a_non_empty_output_folder_is_refused_unless_overwrite(two_benches, tmp_path):
    src, other = two_benches
    before = _tree(other)
    with pytest.raises(BS.UnsafeTarget):                 # another bench in the output folder
        BS.style_bench(src, other, "thin_pairs")
    assert _tree(other) == before
    out = tmp_path / "out"
    BS.style_bench(src, out, "thin_pairs")
    BS.style_bench(src, out, "thin_pairs", only=["swiss-b515152"])     # a re-run of the same style is fine ...
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert sorted(man["style_variant"]["counts"]) == ["swiss-b515151", "swiss-b515152"]   # ... and keeps the others
    assert [e["project"] for e in man["projects"]] == ["swiss-b515151", "swiss-b515152"]
    with pytest.raises(BS.UnsafeTarget):                 # two styles never mix in one folder
        BS.style_bench(src, out, "mm_turned", only=["swiss-b515152"])
    BS.style_bench(src, tmp_path / "la", "lookalikes", seed=1)
    with pytest.raises(BS.UnsafeTarget):                 # nor two seeds
        BS.style_bench(src, tmp_path / "la", "lookalikes", seed=2)
    BS.style_bench(src, other, "thin_pairs", overwrite=True)           # replaced only when asked
    assert BS.previous_output(other / "swiss-b515151", "thin_pairs", BS.DEFAULT_SEED)


def test_an_output_folder_in_or_around_the_bench_is_refused(two_benches, tmp_path):
    src, _other = two_benches
    before = _tree(src)
    for out in (src / "styled", tmp_path):
        with pytest.raises(BS.UnsafeTarget):
            BS.style_bench(src, out, "thin_pairs")
    assert _tree(src) == before and not (src / "styled").exists()


def test_the_wipe_fails_loudly(tmp_path):
    d = tmp_path / "d"
    (d / "x").mkdir(parents=True)
    BS._wipe(d)
    assert not d.exists()
    link = tmp_path / "l"
    link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(BS.UnsafeTarget):
        BS._wipe(link)


# --- third review (3 Dec 2026): bench-level files, drawing paths, atomic projects, arguments -----------------------

def _floors(src):
    (src / "building_floors.json").write_text(json.dumps({"buildings": {}}), encoding="utf-8")


@pytest.mark.parametrize("name", ["manifest.json", "building_floors.json"])
@pytest.mark.parametrize("how", ["symlink", "hardlink"])
def test_bench_level_files_never_written_through_links_f1(two_benches, tmp_path, name, how):
    src, other = two_benches
    _floors(src)
    _floors(other)
    out = tmp_path / "out"
    out.mkdir()
    target = other / name                            # another bench's file (or the source's own, below)
    if how == "symlink":
        (out / name).symlink_to(target)
    else:
        os.link(src / name, out / name)
    before_src, before_other = _tree(src), _tree(other)
    for overwrite in (False, True):
        with pytest.raises(BS.UnsafeTarget):
            BS.style_bench(src, out, "thin_pairs", overwrite=overwrite)
    assert _tree(src) == before_src and _tree(other) == before_other
    assert not (out / "swiss-b515151").exists()          # refused before anything is written


def test_bench_level_files_written_atomically_f1(two_benches, tmp_path):
    src, _other = two_benches
    _floors(src)
    out = tmp_path / "out"
    BS.style_bench(src, out, "thin_pairs")
    assert (out / "building_floors.json").read_bytes() == (src / "building_floors.json").read_bytes()
    assert os.lstat(out / "manifest.json").st_nlink == 1
    assert not [q for q in out.iterdir() if ".tmp-" in q.name or BS.LEFTOVER.match(q.name)]


@pytest.mark.parametrize("bad", ["../plan.dxf", "/tmp/plan.dxf", "sub/plan.dxf", "..", "a\\\\b.dxf", ""])
def test_the_drawing_file_is_a_bare_name_f3(bench, tmp_path, bad):
    src = tmp_path / "b"
    shutil.copytree(bench["src"], src / "swiss-b515151")
    t = _truth(src / "swiss-b515151")
    t["drawing"]["file"] = bad
    (src / "swiss-b515151" / "truth" / "reading_truth.json").write_text(json.dumps(t), encoding="utf-8")
    if bad == "":
        BS.style_bench(src, tmp_path / "o", "thin_pairs")       # empty: the default plan.dxf
        return
    with pytest.raises(BS.UnsafeTarget):
        BS.style_bench(src, tmp_path / "o", "thin_pairs")
    assert not (tmp_path / "o" / "swiss-b515151").exists()


def test_a_crashed_run_resumes_without_overwrite_f4(two_benches, tmp_path, monkeypatch):
    src, _other = two_benches
    out = tmp_path / "out"
    real = BS._save
    calls = {"n": 0}

    def crash(doc, path):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt("killed")             # a kill in the second project's drawing
        return real(doc, path)
    monkeypatch.setattr(BS, "_save", crash)
    with pytest.raises(KeyboardInterrupt):
        BS.style_bench(src, out, "thin_pairs")
    assert (out / "swiss-b515151" / "plan.dxf").is_file()            # the first project whole ...
    assert not (out / "swiss-b515152").exists()                       # ... the second never half there
    assert [q.name for q in out.iterdir() if BS.LEFTOVER.match(q.name)]
    monkeypatch.setattr(BS, "_save", real)
    BS.style_bench(src, out, "thin_pairs")                            # no --overwrite needed
    assert (out / "swiss-b515152" / "plan.dxf").is_file()
    assert not [q for q in out.iterdir() if BS.LEFTOVER.match(q.name)]


def test_only_names_seeds_and_sources_f5_f6_f7(two_benches, tmp_path):
    src, other = two_benches
    with pytest.raises(BS.BadArguments):
        BS.style_bench(src, tmp_path / "o", "thin_pairs", only=["swiss-b515151", "SWISS-B515152", "../x"])
    assert not (tmp_path / "o").exists()
    out = tmp_path / "out"
    BS.style_bench(other, out, "thin_pairs")
    with pytest.raises(BS.UnsafeTarget):                 # F6: the same names from another source never mix
        BS.style_bench(src, out, "thin_pairs", only=["swiss-b515152"])
    assert _truth(out / "swiss-b515151")["style_variant"]["source"] == str(other.resolve())
    BS.style_bench(other, out, "thin_pairs", seed=5)     # F7: the seed means nothing to thin_pairs, nor to its manifest
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert man["style_variant"]["seed"] is None and man["style_variant"]["source"] == str(other.resolve())


def test_strict_command_line_f8(two_benches, tmp_path, capsys):
    src, _other = two_benches
    f = tmp_path / "a_file"
    f.write_text("x")
    cases = [["styles", str(src), str(tmp_path / "o"), str(tmp_path / "o2"), "--style", "thin_pairs"],
             ["styles", str(src), "--style", "thin_pairs"],
             ["styles", str(src), str(tmp_path / "o"), "--style", "thin_pairs", "--overwite"],
             ["styles", str(src), str(tmp_path / "o"), "--style", "nope"],
             ["styles", str(src), str(f), "--style", "thin_pairs"],
             ["styles", str(src), str(tmp_path / "o"), "--style", "thin_pairs", "--only", "nope"]]
    for argv in cases:
        assert BS.main(argv) == 2, argv
    assert f.read_text() == "x" and not (tmp_path / "o").exists() and not (tmp_path / "o2").exists()
    assert "nope" in capsys.readouterr().out
    assert BS.main(["styles", str(src), str(tmp_path / "ok"), "--style", "thin_pairs"]) == 0
