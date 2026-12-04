"""Robustness round R1 (4 Dec 2026): no building lost to a crash.

- the wall outline traced at any angle (``blender.geom2d._wall_outline``) on the exact wall set of swiss-b1074 drawn in
  millimetres, mirrored and turned 37 degrees: the old trace stopped at a dead end (nearly collinear edges a few
  micrometres apart), kept a self-crossing fragment of 82 m² of a 180 m² outline and crashed the outdoor spaces; it is
  made again (rule ``r1_outline_sound``);
- ``levels.outdoor.rectangle_space`` on that exact self-crossing outline, and ``robust.overlay`` on the exact rectangle
  and outline GEOS could not subtract (rule ``r1_overlay_snap``); the second crash class, swiss-b1479's facade walls
  (``ingest.generic.facade.facade_wall_items``, a non-noded intersection; ``fixtures/r1_b1479_facade_overlay.json``);
- ``robust.run_stage`` (rule ``r1_stage_failed``) and its RC6 finding in the reading check;
- the guard: the stress family (``datasets.bench_styles.STRESS``: odd turns, a mirror, mm / cm / m, no $INSUNITS,
  national-grid coordinates, noise, duplicated entities) of a small generated building reads without an exception, and
  the pure move far from the origin (``stress_far``) reads the same building as the source.
"""
from __future__ import annotations

import json
import math

import pytest
from shapely import affinity
from shapely.errors import GEOSException
from shapely.geometry import Point, Polygon, box

from wenart import robust as RB
from wenart.blender import geom2d as GD
from wenart.ingest import rule_guards as RG
from wenart.levels import outdoor as OD

# swiss-b1074 (mm_turned) L0: the walls of the outline that crashed (start, end, thickness; building metres)
B1074_WALLS = [
    [[17.2647, 8.0274], [18.3877, 8.8736], 0.345], [[7.2168, 0.6008], [9.5925, 2.391], 0.34],
    [[11.7745, 4.6067], [17.0453, 8.5786], 0.315], [[9.4534, 2.9179], [11.7456, 4.6451], 0.305],
    [[9.5712, 8.0288], [11.4192, 9.4214], 0.1075], [[8.5079, 9.4546], [11.1474, 11.4437], 0.185],
    [[10.5334, 12.5022], [10.5494, 12.5143], 0.15], [[7.4822, 10.389], [9.2021, 11.681], 0.25],
    [[10.5072, 15.8576], [10.6077, 15.9331], 0.215], [[9.1728, 14.8796], [10.5943, 15.9507], 0.24],
    [[4.2439, 11.2347], [5.7853, 12.3962], 0.235], [[8.3361, 15.7895], [11.0854, 17.8612], 0.35],
    [[11.077, 17.8725], [13.3606, 19.5933], 0.28], [[2.2805, 11.3343], [3.5536, 12.2907], 0.34],
    [[-0.0574, 9.6364], [2.2499, 11.375], 0.275], [[8.2068, 15.8824], [8.2439, 15.9103], 0.075],
    [[7.131, 0.3508], [0.1477, 9.6471], 0.43], [[9.7898, 2.3107], [6.983, 6.0355], 0.18],
    [[9.8462, 2.3367], [9.5213, 2.768], 0.34], [[5.7672, 9.0694], [3.5585, 12.0004], 0.15],
    [[3.5972, 12.0295], [3.563, 12.0751], 0.215], [[5.9504, 12.3551], [5.0333, 13.576], 0.21],
    [[6.4304, 11.7526], [5.968, 12.3683], 0.15], [[7.4738, 10.5353], [6.4107, 11.9505], 0.16],
    [[11.9933, 4.5736], [8.3258, 9.4405], 0.29], [[9.8975, 10.6176], [9.2175, 11.52], 0.17],
    [[14.7839, 6.6725], [11.2398, 11.3757], 0.205], [[11.2774, 11.404], [9.6586, 13.5523], 0.16],
    [[8.8693, 14.798], [8.1666, 15.7334], 0.34], [[8.1984, 15.7573], [8.1186, 15.8637], 0.165],
    [[9.7938, 13.6539], [8.9109, 14.8292], 0.46], [[12.3083, 13.813], [10.6001, 16.0869], 0.16],
    [[17.3042, 8.2731], [17.17, 8.4512], 0.34], [[17.3714, 8.3238], [14.3143, 12.3807], 0.19],
    [[20.2576, 10.0489], [13.2802, 19.3372], 0.44], [[18.3877, 8.8736], [19.9776, 10.0716], 0.345],
    [[3.5536, 12.2907], [5.0407, 13.4079], 0.34]]

# the self-crossing outline the old trace gave for it, and the label the outdoor spaces placed against it
B1074_OUTLINE = [
    [17.230743, 7.785823], [18.491509, 8.735833], [20.073409, 9.927804], [20.213837, 9.740866], [20.565634, 10.005137],
    [13.446203, 19.482508], [13.556663, 19.565744], [13.388156, 19.789363], [11.132435, 18.089572],
    [11.119846, 18.106278], [8.260003, 15.95128], [8.251332, 15.96281], [8.222931, 15.941451], [8.200413, 15.971427],
    [8.162366, 15.942845], [8.1351, 15.9792], [8.0031, 15.8802], [8.030444, 15.843741], [7.928573, 15.767213],
    [8.595259, 14.879754], [8.588864, 14.87495], [9.561929, 13.579625], [9.546564, 13.568048], [11.09168, 11.517534],
    [9.965377, 10.668764], [9.277652, 11.581415], [9.377119, 11.656135], [9.226965, 11.856019], [7.535972, 10.585734],
    [6.426614, 12.062512], [6.340199, 11.997597], [6.091011, 12.329399], [6.097416, 12.33421], [5.05419, 13.723016],
    [4.886284, 13.59689], [4.930638, 13.537844], [3.315573, 12.324508]]
B1074_ANCHOR = [11.5571, 19.1667]
# the rectangle rectangle_space laid in the inner corner, which GEOS could not subtract the outline from
B1074_RECT = [[9.965377, 10.668764], [20.164570904, 18.354331241], [13.148778596, 27.664165382],
              [2.949584692, 19.978598141]]


def _walls(rows):
    return [{"start": s, "end": e, "thickness": t} for s, e, t in rows]


@pytest.fixture
def rules_off(monkeypatch):
    def off(*keys):
        monkeypatch.setenv("WENART_RULES_OFF", ",".join(keys))
        GD._WALL_OUTLINE_CACHE.clear()
    yield off
    GD._WALL_OUTLINE_CACHE.clear()


# --- the wall outline -------------------------------------------------------------------------------------------------

def test_turned_outline_is_whole_and_simple(rules_off):
    GD._WALL_OUTLINE_CACHE.clear()
    loop, method = GD.wall_outline(_walls(B1074_WALLS))
    poly = Polygon(loop)
    assert method == "wall_union" and poly.is_valid and GD.ring_is_simple(loop)
    exact = Polygon(GD._snapped_union_outline([GD.G.centerline_to_rectangle(
        GD.G.point_at_distance(s, e, -t / 2.0), GD.G.point_at_distance(s, e, GD.G.distance(s, e) + t / 2.0), t)
        for s, e, t in B1074_WALLS]))
    assert abs(poly.area - exact.area) < 0.5 and poly.area > 175.0          # the whole 180 m², not an 82 m² fragment
    rules_off("r1_outline_sound")                                            # the old trace: a self-crossing fragment
    old, _m = GD.wall_outline(_walls(B1074_WALLS))
    assert not Polygon(old).is_valid and not GD.ring_is_simple(old) and Polygon(old).area < 100.0


def test_trace_reports_its_open_chain():
    quads = [GD.G.centerline_to_rectangle(GD.G.point_at_distance(s, e, -t / 2.0),
                                          GD.G.point_at_distance(s, e, GD.G.distance(s, e) + t / 2.0), t)
             for s, e, t in B1074_WALLS]
    loops = GD._union_loops(quads)
    assert any(not closed for _lp, closed in loops)
    assert GD.polygon_union_outline(quads) == [lp for lp, _c in loops]       # the public trace is unchanged


def test_ring_is_simple_cases():
    assert GD.ring_is_simple([(0, 0), (4, 0), (4, 3), (0, 3)])
    assert GD.ring_is_simple([(0, 0), (4, 0), (4, 3), (2, 3), (2, 1), (1, 1), (1, 3), (0, 3)])
    assert not GD.ring_is_simple([(0, 0), (4, 3), (4, 0), (0, 3)])                    # a bow tie
    assert not GD.ring_is_simple([(0, 0), (4, 0), (4, 3), (4, 1), (0, 3)])             # folds back on its edge
    assert not GD.ring_is_simple([(0, 0), (4, 0), (2, 2), (4, 4), (0, 4), (2, 2)])     # touches itself


def test_one_direction_family_turned_onto_the_axes():
    """An L of walls turned 23 degrees: the fallback outline is the axis outline turned (pure, as inside Blender)."""
    rows = [[[0, 0], [8, 0], 0.3], [[8, 0], [8, 5], 0.3], [[8, 5], [4, 5], 0.3], [[4, 5], [4, 9], 0.3],
            [[4, 9], [0, 9], 0.3], [[0, 9], [0, 0], 0.3]]
    axis, _m = GD.wall_outline(_walls(rows))
    a = math.radians(23.0)

    def t(p):
        return [p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a)]
    turned = [[t(s), t(e), w] for s, e, w in rows]
    quads = [GD.G.centerline_to_rectangle(GD.G.point_at_distance(s, e, -w / 2.0),
                                          GD.G.point_at_distance(s, e, GD.G.distance(s, e) + w / 2.0), w)
             for s, e, w in turned]
    theta = GD._family_angle([(GD.G.segment_angle_deg(s, e) % 90.0, GD.G.distance(s, e)) for s, e, _w in turned], 0.5)
    assert theta == pytest.approx(23.0, abs=1e-6)
    out = Polygon(GD._turned_rect_outline(quads, theta))
    ref = affinity.rotate(Polygon(axis), 23.0, origin=(0, 0))
    assert out.symmetric_difference(ref).area < 1e-4                         # the 1 µm rounding of the corners
    assert GD._family_angle([(10.0, 1.0), (40.0, 1.0)], 0.5) is None


# --- the outdoor spaces and the overlay -------------------------------------------------------------------------------

def test_rectangle_space_on_the_self_crossing_outline():
    assert not Polygon(B1074_OUTLINE).is_valid
    rec = OD.rectangle_space(B1074_ANCHOR, B1074_OUTLINE)
    assert rec is None or (Polygon(rec["polygon"]).is_valid and rec["area_m2"] > 0.0)


def test_overlay_snaps_what_geos_cannot_finish(rules_off):
    rect, bad = Polygon(B1074_RECT), Polygon(B1074_OUTLINE)
    with pytest.raises(GEOSException):
        rect.difference(bad)
    got = RB.overlay("difference", rect, bad)
    assert got.is_valid and 100.0 < got.area < rect.area
    assert RB.overlay("intersection", box(0, 0, 2, 2), box(1, 1, 3, 3)).area == pytest.approx(1.0)
    rules_off("r1_overlay_snap")
    with pytest.raises(GEOSException):
        RB.overlay("difference", rect, bad)


def test_facade_overlay_of_a_turned_drawing(rules_off):
    """The second crash class (found on the mm_turned bench with this round's code): swiss-b1479's facade walls,
    ``facade.facade_wall_items``: the grown faces less the faces (an invalid multipolygon) less the drawn walls; GEOS
    found a non-noded intersection. The exact shapes, clipped to 5 m around the error."""
    from pathlib import Path

    from shapely import wkt
    d = json.loads((Path(__file__).parent / "fixtures" / "r1_b1479_facade_overlay.json").read_text(encoding="utf-8"))
    a, b = wkt.loads(d["a"]), wkt.loads(d["b"])
    with pytest.raises(GEOSException):
        a.difference(b)
    got = RB.overlay("difference", a, b)
    assert got.is_valid and 0.0 < got.area <= RB.polygonal(a).area + 1e-6
    rules_off("r1_overlay_snap")
    with pytest.raises(GEOSException):
        RB.overlay("difference", a, b)


def test_polygonal_keeps_the_areas():
    bow = Polygon([(0, 0), (2, 2), (2, 0), (0, 2)])
    v = RB.polygonal(bow)
    assert v.is_valid and v.area == pytest.approx(2.0) and v.geom_type == "MultiPolygon"
    sq = box(0, 0, 1, 1)
    assert RB.polygonal(sq) is sq


# --- the stage guard --------------------------------------------------------------------------------------------------

def test_run_stage_logs_and_restores(rules_off):
    from wenart import reading_check as RCK
    record, warnings, state = {}, [], {"x": 1}

    def boom():
        state["x"] = 2
        raise GEOSException("TopologyException: side location conflict at 1 2")

    got = RB.run_stage("outdoor_spaces", boom, record, warnings, default=[], level_id="L0",
                       restore=lambda: state.update(x=1))
    assert got == [] and state["x"] == 1
    e = record["stage_failed"][0]
    assert e["stage"] == "outdoor_spaces" and e["error"] == "GEOSException" and e["level_id"] == "L0"
    assert "outdoor_spaces failed (GEOSException" in warnings[0]
    f = RCK.stage_failed_findings({"level_inference": record})
    assert f and f[0]["check"] == "RC6" and f[0]["severity"] == "major" and f[0]["stage_failed"] == "outdoor_spaces"
    assert RB.run_stage("ok", lambda: 5, record, warnings) == 5 and len(record["stage_failed"]) == 1
    rules_off("r1_stage_failed")
    with pytest.raises(GEOSException):
        RB.run_stage("outdoor_spaces", boom, {}, [])


def test_rules_are_registered_and_on():
    for key in ("r1_outline_sound", "r1_overlay_snap", "r1_stage_failed"):
        assert key in RG.RULES and key not in RG.STAGED and RG.active(key)


# --- the guard: the stress family reads -------------------------------------------------------------------------------

def _rows(floor: str) -> list:
    from shapely.geometry import box as B
    t = 0.25

    def row(sub, etype, poly, area_id=""):
        g = affinity.rotate(poly, 19.0, origin=(30.0, 12.0))
        return {"apartment_id": "a1", "area_id": area_id, "building_id": "626262", "entity_subtype": sub,
                "entity_type": etype, "floor_id": floor, "geometry": g.wkt, "site_id": "7", "unit_id": "u1"}
    walls = [B(0, 0, 11, t), B(0, 8 - t, 11, 8), B(0, 0, t, 8), B(11 - t, 0, 11, 8), B(5.95, t, 6.05, 8 - t),
             B(6.05, 3.95, 11 - t, 4.05)]
    rows = [row("WALL", "separator", w) for w in walls]
    rows += [row("DOOR", "opening", B(5.95, 1.0, 6.05, 1.9)), row("DOOR", "opening", B(5.95, 5.0, 6.05, 5.9)),
             row("ENTRANCE_DOOR", "opening", B(2.0, 0.0, 3.0, t)), row("WINDOW", "opening", B(7.0, 0.0, 8.5, t)),
             row("WINDOW", "opening", B(2.0, 8 - t, 3.5, 8)), row("LIVING_ROOM", "area", B(t, t, 5.95, 8 - t), "1"),
             row("KITCHEN", "area", B(6.05, t, 11 - t, 3.95), "2"), row("BEDROOM", "area", B(6.05, 4.05, 11 - t, 8 - t),
                                                                         "3")]
    return rows


@pytest.fixture(scope="module")
def stress_bench(tmp_path_factory):
    from wenart.datasets import bench_styles as BS
    from wenart.datasets import swiss_convert as SCV
    root = tmp_path_factory.mktemp("r1_stress")
    src = root / "bench"
    SCV.convert_building({"9101": _rows("9101"), "9102": _rows("9102")}, src, "swiss-b626262", seed=5,
                         overrides={"unit": "cm", "insunits": 5, "dims_as_entities": True})
    (src / "manifest.json").write_text(json.dumps({"projects": [{"project": "swiss-b626262"}]}), encoding="utf-8")
    out = {"src": src / "swiss-b626262"}
    for st in BS.STRESS:
        BS.style_bench(src, root / st, st, seed=11)
        out[st] = root / st / "swiss-b626262"
    return {"root": root, **out}


def _read(pdir, out):
    from wenart.ingest import pipeline as PL
    building, _build = PL.run_project(pdir, out, no_ai=True)
    return building


def test_stress_family_is_kept_apart_from_the_styles():
    from wenart.datasets import bench_styles as BS
    assert not set(BS.STRESS) & set(BS.STYLES)
    assert {s["unit"] for s in BS.STRESS.values()} >= {"mm", "cm", "m"}
    assert any(not s["insunits"] for s in BS.STRESS.values()) and any(s["dup"] for s in BS.STRESS.values())
    assert max(max(abs(v) for v in s["shift"]) for s in BS.STRESS.values()) >= 1e6


def test_stress_drawings_follow_their_truth(stress_bench):
    import ezdxf
    from wenart.datasets import bench_styles as BS
    for st, spec in BS.STRESS.items():
        pdir = stress_bench[st]
        truth = json.loads((pdir / "truth" / "reading_truth.json").read_text(encoding="utf-8"))
        doc = ezdxf.readfile(str(pdir / "plan.dxf"))
        assert truth["style_variant"]["style"] == st
        upm = truth["drawing"]["units_per_metre"]
        xs = [e.dxf.start[0] / upm for e in doc.modelspace().query("LINE")]
        assert min(xs) > spec["shift"][0] - 200.0                         # every line moved to its national grid
        assert doc.header["$INSUNITS"] == truth["drawing"]["insunits"]


@pytest.mark.slow
def test_every_stress_variant_reads(stress_bench, tmp_path):
    from wenart.datasets import bench_styles as BS
    for st in BS.STRESS:
        b = _read(stress_bench[st], tmp_path / st)
        assert b.get("levels") and b.get("walls"), st
        assert (tmp_path / st / "building.json").is_file()


def _elements(b):
    out = {"walls": sorted((w.get("level_id"), tuple(round(v, 3) for p in (w["start"], w["end"]) for v in p))
                           for w in b.get("walls") or []),
           "openings": sorted((o.get("level_id"), o.get("type"), tuple(round(v, 3) for v in o.get("center") or []))
                              for o in b.get("openings") or []),
           "rooms": sorted((r.get("level_id"), round(Polygon(r["polygon"]).area, 3)) for r in b.get("rooms") or []
                           if len(r.get("polygon") or []) >= 3)}
    return out


@pytest.mark.slow
def test_far_from_the_origin_reads_the_same_building(stress_bench, tmp_path):
    a = _read(stress_bench["src"], tmp_path / "src")
    b = _read(stress_bench["stress_far"], tmp_path / "far")
    ea, eb = _elements(a), _elements(b)
    for kind in ea:
        assert len(ea[kind]) == len(eb[kind]), kind
        for x, y in zip(ea[kind], eb[kind]):
            assert x[0] == y[0]
            for u, v in zip(x[1:], y[1:]):
                if isinstance(u, str) or u is None:
                    assert u == v, (kind, u, v)
                    continue
                if isinstance(u, tuple):
                    assert all(abs(p - q) <= 1e-3 for p, q in zip(u, v)), (kind, u, v)
                else:
                    assert abs(u - v) <= 1e-3, (kind, u, v)
