"""Generality round G1 (30 Nov 2026): generated-variation tests for every rule the round adds (the user's rule of 30 Nov,
lesson UL600: a fix must hold on buildings nobody has seen). Each family is a seeded, parametric set of cases with
known answers (50 or more variations each): positions, angles, thicknesses, layer names (Turkish, English, numbers),
block or plain entities and units vary, and cases where the rule must not fire are among them. Pure, CPU only."""
from __future__ import annotations

import copy
import csv
import math
import random
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
N = 60


def _rot(p, ang, origin=(0.0, 0.0)):
    c, s = math.cos(ang), math.sin(ang)
    return (round(origin[0] + p[0] * c - p[1] * s, 6), round(origin[1] + p[0] * s + p[1] * c, 6))


# ===================================================================== item 0 (a): the drawn-levels measure (P1)
def _level_elements(rnd, lid):
    """A small plausible level: a box of walls, a partition, doors, windows and rooms (truth-shaped)."""
    w, h = rnd.uniform(8, 16), rnd.uniform(6, 12)
    t = round(rnd.uniform(0.15, 0.35), 3)
    x = round(rnd.uniform(2.5, w - 2.5), 3)
    walls = [{"id": f"{lid}w{i}", "start": list(a), "end": list(b), "thickness": t}
             for i, (a, b) in enumerate((((0, 0), (w, 0)), ((w, 0), (w, h)), ((w, h), (0, h)), ((0, h), (0, 0))))]
    walls.append({"id": f"{lid}w4", "start": [x, 0], "end": [x, h], "thickness": 0.1})
    doors = [{"id": f"{lid}d{i}", "center": [x, round(rnd.uniform(1, h - 1), 3)], "width": 0.9}
             for i in range(rnd.randint(1, 3))]
    windows = [{"id": f"{lid}n{i}", "center": [round(rnd.uniform(1, w - 1), 3), 0.0], "width": 1.2}
               for i in range(rnd.randint(1, 3))]
    rooms = [{"id": f"{lid}r0", "label": "ODA", "polygon": [[0, 0], [x, 0], [x, h], [0, h]], "centroid": [x / 2, h / 2]},
             {"id": f"{lid}r1", "label": "SALON", "polygon": [[x, 0], [w, 0], [w, h], [x, h]],
              "centroid": [(x + w) / 2, h / 2]}]
    return {"walls": walls, "doors": doors, "windows": windows, "rooms": rooms}


def _p1_case(seed):
    """``(truth, read, building, expect)``: drawn floors read right, plus copies the type-default guess built (or a
    level another rung inferred: kept), plus an optional misread on a drawn floor."""
    rnd = random.Random(seed)
    n_drawn = rnd.choice((1, 1, 1, 2, 3))
    lids = [f"L{i}" for i in range(n_drawn)]
    truth = {"levels": [{"id": lid} for lid in lids], "per_level": {lid: _level_elements(rnd, lid) for lid in lids}}
    read = copy.deepcopy(truth)
    building = {"levels": [{"id": lid, "kind": "floor"} for lid in lids]}
    copies = rnd.choice((0, 2, 3, 4)) if n_drawn == 1 else 0
    other_rule = seed % 5 == 0
    for k in range(1, copies + 1):
        lid = f"L{k}"
        read["levels"].append({"id": lid})
        read["per_level"][lid] = copy.deepcopy(read["per_level"]["L0"])
        rule = "title" if other_rule and k == 1 else "type_default"
        building["levels"].append({"id": lid, "kind": "floor", "typical_of": "L0",
                                   "storey_inference": {"inferred": True, "rule": rule, "guess": rule == "type_default"}})
    misread = seed % 3 == 0
    if misread:                                   # a drawn floor's door lost: both measures count it
        read["per_level"]["L0"]["doors"] = read["per_level"]["L0"]["doors"][1:]
    left = [lv["id"] for lv in building["levels"] if (lv.get("storey_inference") or {}).get("rule") == "type_default"]
    return truth, read, building, {"copies": copies, "left": left, "misread": misread, "other_rule": other_rule}


@pytest.mark.parametrize("seed", range(N))
def test_p1_drawn_levels_measure_leaves_out_only_the_guessed_copies(seed):
    from wenart.datasets import bench as BE
    from wenart.reading_check import score as SC

    truth, read, building, ex = _p1_case(seed)
    assert BE.guessed_storeys(building) == ex["left"]
    res = SC.match(truth, read, building)
    res["walls"] = BE.bench_wall_stats(truth, read, {})[0]
    res["total"] = SC.total({k: res[k] for k in SC.WEIGHTS if isinstance(res.get(k), dict)})
    d = BE.drawn_measure(truth, read, building, {}, res)
    assert d["left_out_levels"] == ex["left"] and d["left_out_truth_levels"] == []
    kept_extra = 1 if (ex["other_rule"] and ex["copies"]) else 0       # a level another rung inferred stays
    assert d["levels"]["read"] == len(truth["levels"]) + kept_extra
    if not ex["misread"] and not kept_extra:
        assert d["total"] == 100.0
    if ex["misread"]:                                                  # the drawn floor's miss counts in both
        assert d["doors"]["matched"] == res["doors"]["matched"] < d["doors"]["truth"]
    if ex["left"]:
        assert res["total"] < d["total"] and res["walls"]["read"] > d["walls"]["read"]
    else:
        assert d["total"] == res["total"]
    for k in ("walls", "doors", "windows", "rooms"):                   # the truth is never thinned
        assert d[k]["truth"] == res[k]["truth"]


# ========================================================================== item 0 (a): the dataset floor counts
@pytest.mark.parametrize("seed", range(50))
def test_p1_floor_counts_read_in_chunks(tmp_path, seed):
    from wenart.datasets import bench as BE

    rnd = random.Random(seed)
    want = {}
    rows = []
    for b in range(rnd.randint(2, 6)):
        bid = str(rnd.randint(1, 30000))
        n = rnd.randint(1, 8)
        fids = rnd.sample(range(1, 90000), n)
        want[bid] = n
        for f in fids:
            for _ in range(rnd.randint(1, 4)):
                rows.append({"building_id": bid, "floor_id": str(f), "geometry": "POLYGON ((0 0, 1 0, 1 1, 0 0))",
                             "entity_subtype": rnd.choice(("ROOM", "WALL", "DOOR"))})
    other = {"building_id": "999999", "floor_id": "1", "geometry": "x", "entity_subtype": "ROOM"}
    rows.append(other)
    rnd.shuffle(rows)
    path = tmp_path / "geometries.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        wr = csv.DictWriter(fh, fieldnames=["entity_subtype", "building_id", "floor_id", "geometry"])
        wr.writeheader()
        wr.writerows(rows)
    got = BE.floor_counts(path, set(want), chunk_rows=rnd.randint(1, 9))
    assert {b: v["floors"] for b, v in got.items()} == {b: n for b, n in want.items() if n}
    assert "999999" not in got


def test_p1_storey_check_compares_the_guess_with_the_dataset():
    from wenart.datasets import bench as BE

    results = {"a": {"building_id": "1", "storeys": {"count": 5, "rule": "type_default", "guessed_levels": 4,
                                                     "drawn": 1, "truth_levels": 1, "built": 5}},
               "b": {"building_id": "2", "storeys": {"count": 3, "rule": "type_default", "guessed_levels": 2,
                                                     "drawn": 1, "truth_levels": 1, "built": 3}},
               "c": {"building_id": "3", "storeys": {"count": None, "rule": None, "guessed_levels": 0, "drawn": 2,
                                                     "truth_levels": 2, "built": 2}},
               "d": {"error": "x"}}
    sc = BE.storey_check(results, {"1": {"floors": 4}, "2": {"floors": 3}, "3": {"floors": 6}})
    assert sc["guessed_summary"] == {"n": 2, "exact": 1, "within_1": 2, "mean_abs_error": 0.5, "mean_error": 0.5}
    assert sc["drawn_only_summary"]["mean_error"] == -2.5
    assert sc["every_summary"]["n"] == 3 and sc["with_floors"] == 3


# ======================================================== item 0 (b): the level alignment refined by the openings (X1)
def _x1_level(rnd):
    """A truth level: a box with partitions, doors in the partitions, windows in the outer walls, a parapet strip off
    one side (the reading misses it, so the min corners differ)."""
    w, h = rnd.uniform(10, 22), rnd.uniform(8, 16)
    t = round(rnd.uniform(0.2, 0.4), 3)
    walls = [{"start": list(a), "end": list(b), "thickness": t} for a, b in
             (((0, 0), (w, 0)), ((w, 0), (w, h)), ((w, h), (0, h)), ((0, h), (0, 0)))]
    doors, windows = [], []
    for k in range(rnd.randint(2, 4)):
        x = round(w * (k + 1) / 5 + rnd.uniform(-0.5, 0.5), 3)
        walls.append({"start": [x, 0], "end": [x, h], "thickness": 0.12})
        for _ in range(rnd.randint(1, 2)):
            doors.append({"center": [x, round(rnd.uniform(1, h - 1), 3)], "width": rnd.choice((0.8, 0.9, 1.0))})
    for _ in range(rnd.randint(3, 8)):
        side = rnd.choice(("s", "n", "e", "w"))
        u = rnd.uniform(1, (w if side in "sn" else h) - 1)
        c = {"s": [u, 0], "n": [u, h], "e": [w, u], "w": [0, u]}[side]
        windows.append({"center": [round(c[0], 3), round(c[1], 3)], "width": rnd.choice((1.2, 1.4, 1.6))})
    dx, dy = rnd.uniform(0.1, 0.4), rnd.uniform(0.1, 0.4)        # railings outside the west and south faces
    paras = [{"start": [-t / 2 - dx, 1.0], "end": [-t / 2 - dx, h - 1.0], "thickness": 0.06, "parapet": True},
             {"start": [1.0, -t / 2 - dy], "end": [w - 1.0, -t / 2 - dy], "thickness": 0.06, "parapet": True}]
    return {"walls": walls + paras, "doors": doors, "windows": windows, "rooms": []}


@pytest.mark.parametrize("seed", range(N))
def test_x1_align_finds_the_frame_the_openings_agree_on(seed):
    """The reading is the truth moved far (5-20 m: beyond the line shifts' reach) without the railings 0.1-0.4 m outside
    two faces, so the min-corner move is off by them; the openings agree on the residual: the frame is found within
    2 cm and every opening matches. Must not fire: a reading already on the frame, or openings scattered
    at random (no bin holds 30 % of them) beside walls that already match."""
    from wenart.datasets import bench as BE
    from wenart.reading_check import score as SC

    rnd = random.Random(seed)
    tl = _x1_level(rnd)
    truth = {"levels": [{"id": "L0"}], "per_level": {"L0": tl}}
    kind = ("far", "far", "far", "on_frame", "scattered")[seed % 5]
    if kind == "on_frame":
        read = {"levels": [{"id": "L0"}], "per_level": {"L0": copy.deepcopy(tl)}}
        out, moves = BE.align(truth, read)
        assert moves == {}
        return
    big = (rnd.choice((-1, 1)) * rnd.uniform(5.5, 20), rnd.choice((-1, 1)) * rnd.uniform(5.5, 20))
    res_ = (0.0, 0.0)               # the min-corner move is off by the railings the reading misses (0.1-0.4 m)
    rl = copy.deepcopy(tl)
    rl["walls"] = [w for w in rl["walls"] if not w.get("parapet")]
    if kind == "scattered":
        for o in rl["doors"] + rl["windows"]:
            o["center"] = [o["center"][0] + rnd.uniform(-1.2, 1.2), o["center"][1] + rnd.uniform(-1.2, 1.2)]
        read = {"levels": [{"id": "L0"}], "per_level": {"L0": rl}}
        before = BE._matches(tl, rl)
        out, moves = BE.align(truth, read)
        assert BE._matches(tl, out["per_level"]["L0"]) >= before        # never worse than unmoved
        return
    moved = BE._shift_level(rl, -big[0] - res_[0], -big[1] - res_[1], 0.0)
    read = {"levels": [{"id": "L0"}], "per_level": {"L0": moved}}
    out, moves = BE.align(truth, read)
    got = moves["L0"]["shift_m"]
    assert abs(got[0] - (big[0] + res_[0])) <= 0.02 and abs(got[1] - (big[1] + res_[1])) <= 0.02
    ol = out["per_level"]["L0"]
    for k in ("doors", "windows"):
        assert len(SC.match_kind(k, tl[k], ol[k])) == len(tl[k])


# ========================================================================== item 1 (R1): rooms of every union part
ROOM_WORDS = ("ODA", "SALON", "BANYO", "MUTFAK", "YATAK ODASI", "BEDROOM", "KITCHEN", "LIVING ROOM", "WC", "HOL")


def _r1_case(seed):
    """Walls (building metres), labels and their points of 1-3 blocks of rooms 0.05-5 m apart (outer faces), with
    stray pieces (a garden wall, a column row, an unlabelled box: a title frame or a planter), turned and moved."""
    from wenart.ingest.model import TextItem, WallItem
    rnd = random.Random(seed)
    ang = math.radians(rnd.uniform(0, 360))
    origin = (rnd.uniform(-50, 50), rnd.uniform(-50, 50))
    n_blocks = (1, 2, 2, 3)[seed % 4]
    walls, labels, points, expect = [], [], [], []
    x0 = 0.0
    tk_out = round(rnd.uniform(0.15, 0.35), 3)

    def wall(a, b, t):
        walls.append(WallItem(start=_rot(a, ang, origin), end=_rot(b, ang, origin), thickness=t, box=[],
                              entity=f"LINE:{len(walls)}", evidence={}))

    for k in range(n_blocks):
        cols, rows = rnd.randint(1, 3), rnd.randint(1, 2)
        ws = [round(rnd.uniform(2.6, 5.0), 2) for _ in range(cols)]
        hs = [round(rnd.uniform(2.6, 4.5), 2) for _ in range(rows)]
        W, H = sum(ws), sum(hs)
        y0 = rnd.uniform(-2, 2) if k else 0.0
        tp = round(rnd.uniform(0.08, 0.15), 3)
        for a, b in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
            wall((x0 + a[0], y0 + a[1]), (x0 + b[0], y0 + b[1]), tk_out)
        xs = [sum(ws[:i]) for i in range(cols + 1)]
        ys = [sum(hs[:j]) for j in range(rows + 1)]
        for x in xs[1:-1]:
            wall((x0 + x, y0), (x0 + x, y0 + H), tp)
        for y in ys[1:-1]:
            wall((x0, y0 + y), (x0 + W, y0 + y), tp)
        for i in range(cols):
            for j in range(rows):
                c = (x0 + (xs[i] + xs[i + 1]) / 2 + rnd.uniform(-0.4, 0.4), y0 + (ys[j] + ys[j + 1]) / 2)
                word = rnd.choice(ROOM_WORDS)
                p = _rot(c, ang, origin)
                labels.append(TextItem(text=word, start=p, box=[p[0], p[1], p[0] + 1, p[1] + 0.2], rotation_deg=0.0,
                                       entity=f"TEXT:{len(labels)}", height=0.15, role="room_label"))
                points.append(p)
                expect.append(p)
        gap = rnd.choice((0.05, 0.3, 1.0, 2.5, 5.0)) + tk_out
        x0 += W + gap
    stray = seed % 3
    box_pts = []
    if stray == 0:                                       # a garden wall: one free-standing line of wall
        wall((-3.0, -2.0), (x0, -2.0), 0.2)
    elif stray == 1:                                     # a column row: closed 0.3 m squares (no room fits)
        for i in range(4):
            cx = i * 3.0
            sq = [(cx, -3), (cx + 0.3, -3), (cx + 0.3, -2.7), (cx, -2.7)]
            for a in range(4):
                wall(sq[a], sq[(a + 1) % 4], 0.05)
    else:                                                # an unlabelled closed box: a title frame or a planter
        bw, bh = rnd.uniform(1.5, 2.4), rnd.uniform(0.8, 1.6)
        bx, by = rnd.uniform(0, 5), -bh - 3.0
        sq = [(bx, by), (bx + bw, by), (bx + bw, by + bh), (bx, by + bh)]
        for a in range(4):
            wall(sq[a], sq[(a + 1) % 4], 0.1)
        box_pts = [_rot((bx + bw / 2, by + bh / 2), ang, origin)]
    return walls, labels, points, expect, box_pts, n_blocks


@pytest.mark.parametrize("seed", range(N))
def test_r1_every_union_part_builds_its_labelled_rooms(seed):
    from shapely.geometry import Point, Polygon
    from wenart.ingest import rooms as R

    walls, labels, points, expect, box_pts, n_blocks = _r1_case(seed)
    res = R.derive_rooms("L0", walls, labels, points, None, "plan.dxf")
    polys = [Polygon(r["polygon"]) for r in res.rooms]
    for p in expect:                                     # every labelled room built, named by its own label
        holders = [k for k, poly in enumerate(polys) if poly.contains(Point(p))]
        assert len(holders) == 1
    assert len(res.rooms) == len(expect)                 # no room from the strays
    for q in box_pts:
        assert not any(poly.contains(Point(q)) for poly in polys)
        assert any("no room label: no room built" in w for w in res.warnings)
    parts = len(R.union_parts(R.drop_inner_pieces(R.wall_union(walls))))
    if parts > 1:                                        # the level stays not closed (logged), rooms built anyway
        assert res.closed is False
        if n_blocks > 1:
            assert any("rule R1" in w and "built as rooms" in w for w in res.warnings)
