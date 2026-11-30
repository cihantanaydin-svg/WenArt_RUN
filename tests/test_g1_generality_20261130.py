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


# ========================================================================== item 2 (B1): the drawing unit and scale
SCALED = {"m 1:50": 50.0, "m 1:100": 100.0, "m 1:20": 20.0, "m 1:200": 200.0}   # (0.5 m per unit: open, see G1)
PLAIN = {"mm": 0.001, "cm": 0.01, "m": 1.0}


def _checks(rnd, mpu, *, doors=0, door_fit=1.0, walls=0, texts=0, text_m=0.15, areas=0, dims=0, marks=0, dim_texts=0):
    """The six unit checks (and the dimension-text check) of a drawing at ``mpu`` metres per unit, built from raw
    samples the way ``units_check`` builds them (``_decide`` over the samples' fits)."""
    import statistics

    from wenart.sheets import units_check as UC
    radii = [(rnd.uniform(0.7, 1.0) if rnd.random() < door_fit else rnd.uniform(0.2, 2.5)) / mpu for _ in range(doors)]
    pairs = [(rnd.uniform(0.1, 0.4) if rnd.random() < 0.65 else rnd.choice((rnd.uniform(0.01, 0.06),
                                                                            rnd.uniform(0.7, 3.0)))) / mpu
             for _ in range(walls)]
    hs = [max(0.01, rnd.gauss(text_m, 0.01)) / mpu for _ in range(texts)]
    area_s = []
    for _ in range(areas):
        a = rnd.uniform(4, 30)
        area_s.append(("room", round(a * rnd.uniform(0.92, 1.0), 2), a / (mpu * mpu)))
    out = []
    p = {u: sum(1 for _k, m2, ar in area_s if UC._in(m2 / (ar * f * f), UC.ROOM_AREA)) for u, f in UC.UNITS.items()}
    out.append(UC._with_values(UC._decide("area_labels", p, len(area_s)), area_s))
    mk = [mpu * rnd.uniform(0.98, 1.02) for _ in range(marks)]
    p = {u: sum(1 for m in mk if UC._ratio_ok(m, f)) for u, f in UC.UNITS.items()}
    out.append(UC._with_values(UC._decide("level_marks", p, len(mk)), mk))
    p = {u: sum(1 for r in radii if UC._in(r * f, UC.DOOR_RADIUS_M)) for u, f in UC.UNITS.items()}
    out.append(UC._with_values(UC._decide("door_widths", p, len(radii)), radii))
    p = {u: sum(1 for d in pairs if UC._in(d * f, UC.WALL_M)) for u, f in UC.UNITS.items()}
    out.append(UC._with_values(UC._decide("wall_thickness", p, len(pairs)), pairs))
    if len(hs) < UC.MIN_SAMPLES["text_height"]:
        out.append(UC.Check("text_height", None, None, len(hs), values=hs))
    else:
        med = statistics.median(hs)
        fit = [u for u, f in UC.UNITS.items() if UC._in(med * f, UC.TEXT_HEIGHT_M)]
        out.append(UC.Check("text_height", fit[0] if len(fit) == 1 else None, 1.0 if len(fit) == 1 else None,
                            len(hs), values=hs))
    # dimensions printing their own measurement as a bare whole number: the drawing's unit is the text's (cm or mm)
    ratios = [mpu / (0.01 if mpu >= 0.01 else 0.001) for _ in range(dims)]
    p = {u: sum(1 for m in ratios if any(UC._ratio_ok(m * k, f) for k in UC.BARE_INT_UNITS))
         for u, f in UC.UNITS.items()}
    out.append(UC._with_values(UC._decide("dimensions", p, len(ratios)), ratios))
    dt = [mpu * rnd.uniform(0.995, 1.005) for _ in range(dim_texts)]
    dimt = UC.Check("dimension_texts", None, None, len(dt), values=dt)
    return out, dimt


def _units(monkeypatch, checks, dimt, insunits, mpu, n_regions=2, side_m=None):
    from types import SimpleNamespace

    from wenart.sheets import units_check as UC
    by = {c.check: c for c in checks}
    monkeypatch.setattr(UC, "check_area_labels", lambda regs: by["area_labels"])
    monkeypatch.setattr(UC, "check_level_marks", lambda regs: (by["level_marks"], None))
    monkeypatch.setattr(UC, "check_door_widths", lambda regs: by["door_widths"])
    monkeypatch.setattr(UC, "check_wall_thickness", lambda regs: by["wall_thickness"])
    monkeypatch.setattr(UC, "check_text_height", lambda regs: by["text_height"])
    monkeypatch.setattr(UC, "check_dimensions", lambda regs: by["dimensions"])
    monkeypatch.setattr(UC, "check_dimension_texts", lambda regs: dimt)
    side = (side_m or 20.0) / mpu
    regs = [SimpleNamespace(geometry_box=(0, 0, side, side * 0.7), ents=[None] * 200, kind="drawing")
            for _ in range(n_regions)]
    return UC.check_units(insunits, regs, "plan.dxf")


def _never_wrong(res, mpu):
    if res.metres_per_unit is not None:
        assert math.isclose(res.metres_per_unit, mpu, rel_tol=1e-9), (res.unit, res.metres_per_unit, mpu)


@pytest.mark.parametrize("seed", range(N))
def test_b1_a_weak_check_the_dimensions_contradict_does_not_veto(seed, monkeypatch):
    """A cm or mm drawing whose dimensions print bare whole numbers (cm or mm): strong door swings and the wall pairs
    agree on the unit; a weak check (the text height's median of 7-8 cm tags, a few area labels) says inch. It is set
    aside. Not when the contradicting check is precise (level marks), or no physical check decides strongly."""
    from wenart.sheets import units_check as UC
    rnd = random.Random(seed)
    unit = rnd.choice(("cm", "cm", "mm"))
    mpu = PLAIN[unit]
    kind = ("text", "areas", "few_doors", "precise_marks", "text")[seed % 5]
    insunits = rnd.choice((0, 0, 4 if unit == "cm" else 5))
    doors = rnd.randint(20, 70) if kind != "few_doors" else rnd.randint(3, 15)
    tag_m = rnd.uniform(0.072, 0.079) * (1.0 if unit == "cm" else 0.1)     # a tag median the text check reads as inch
    checks, dimt = _checks(rnd, mpu, doors=doors, walls=rnd.randint(200, 800), texts=rnd.randint(50, 300),
                           text_m=tag_m if kind in ("text", "few_doors") else 0.15, dims=rnd.randint(4, 40))
    if kind == "areas":                                   # a few area labels deciding inch (weak: < 20 samples)
        n = rnd.randint(2, 6)
        checks[0] = UC.Check("area_labels", "in", 0.5, n, shares={"in": 0.5}, values=[("room", 1.0, 1.0)] * n)
    if kind == "precise_marks":                           # a level-mark check (precise) saying m: never set aside
        checks[1] = UC.Check("level_marks", "m", 1.0, 3, shares={"m": 1.0}, values=[1.0] * 3)
    res = _units(monkeypatch, checks, dimt, insunits, mpu)
    _never_wrong(res, mpu)
    said = " ".join(res.warnings + [res.conflict or ""])
    if kind in ("text", "areas") and (kind == "areas" or checks[4].unit == "in"):
        assert res.unit == unit and "set aside" in said
    if kind in ("precise_marks", "few_doors"):
        assert "set aside" not in said


@pytest.mark.parametrize("seed", range(N))
def test_b1_a_paper_scale_drawing_is_decided_by_three_physical_checks(seed, monkeypatch):
    """A drawing scaled as a whole (1 unit = 20, 50 or 100 m; 0.5 m) with no dimension and no level mark: >= 20 door
    swings decide the scale, the text height, the wall pairs or the drawing size agree. Never with too few doors or a
    drawing no building's size at that scale."""
    rnd = random.Random(seed)
    unit = rnd.choice(tuple(SCALED))
    mpu = SCALED[unit]
    kind = ("ok", "ok", "few_doors", "ok", "wrong_size", "header_mm", "ok")[seed % 7]
    insunits = 4 if kind == "header_mm" else rnd.choice((0, 0, 6))
    doors = rnd.randint(3, 15) if kind == "few_doors" else rnd.randint(20, 60)
    checks, dimt = _checks(rnd, mpu, doors=doors, walls=rnd.randint(150, 700), texts=rnd.randint(30, 300),
                           text_m=rnd.uniform(0.09, 0.2), areas=rnd.randint(0, 6))
    res = _units(monkeypatch, checks, dimt, insunits, mpu,
                 side_m=2000.0 if kind == "wrong_size" else rnd.uniform(9, 45))
    _never_wrong(res, mpu)
    if kind in ("ok", "header_mm"):
        from wenart.sheets import units_check as UC
        if res.unit is None:                              # undecided only when the door swings do not decide it
            assert UC._decide_scaled(checks[2], UC.scaled_units()) != unit
        else:
            assert res.unit == unit and res.scaled and res.scaled.get("by") == "physical_checks"
    else:
        assert res.metres_per_unit is None


@pytest.mark.parametrize("seed", range(N))
def test_b1_a_header_every_check_contradicts_is_never_kept(seed, monkeypatch):
    """$INSUNITS names a unit that no check with samples fits (few or odd samples, so no unit is decided): the header is
    not kept. A header the samples do not contradict is kept."""
    from wenart.sheets import units_check as UC
    rnd = random.Random(seed)
    kind = ("contradicted", "contradicted", "kept", "contradicted", "kept_sparse")[seed % 5]
    if kind == "contradicted":
        mpu = rnd.choice((50.0, 100.0, 0.01, 20.0))
        header = {50.0: 4, 100.0: 6, 0.01: 6, 20.0: 4}[mpu]
        checks, dimt = _checks(rnd, mpu, doors=rnd.randint(3, 15), door_fit=0.3, walls=rnd.randint(25, 200),
                               texts=rnd.randint(5, 50), text_m=rnd.uniform(0.7, 0.9))
    else:
        mpu = rnd.choice((0.01, 0.001))
        header = 5 if mpu == 0.01 else 4
        checks, dimt = _checks(rnd, mpu, doors=rnd.randint(0, 2),
                               walls=rnd.randint(0, 4) if kind == "kept_sparse" else rnd.randint(30, 200),
                               texts=rnd.randint(0, 2))
    res = _units(monkeypatch, checks, dimt, header, mpu, side_m=rnd.uniform(10, 40))
    hdr_mpu = UC.UNITS[UC.INSUNITS_NAME[header]]
    if kind == "contradicted":
        assert not math.isclose(hdr_mpu, mpu)
        assert res.method != "dxf_insunits"
        _never_wrong(res, mpu)
    else:
        assert res.metres_per_unit is not None and math.isclose(res.metres_per_unit, mpu)


@pytest.mark.parametrize("seed", range(80))
def test_b1_mixed_drawings_never_get_a_wrong_unit(seed, monkeypatch):
    """Every family together, at random: plain and scaled units, headers right, wrong or absent, bare-number
    dimensions or none, dimension texts, level marks, 0-60 doors, tags 7-25 cm: the chosen unit is the true one or
    none (a wrong header is kept only when no check has samples enough to contradict it)."""
    from wenart.sheets import units_check as UC
    rnd = random.Random(1000 + seed)
    unit = rnd.choice(tuple(PLAIN) + ("m 1:20", "m 1:50", "m 1:100"))      # the scales drawings use
    mpu = {**PLAIN, **SCALED}[unit]
    plain_hdr = UC.NAME_INSUNITS.get(unit) if unit in PLAIN else 6
    insunits = rnd.choice((0, plain_hdr, rnd.choice((1, 4, 5, 6))))
    checks, dimt = _checks(rnd, mpu, doors=rnd.randint(0, 60), door_fit=rnd.uniform(0.6, 1.0),
                           walls=rnd.randint(0, 800), texts=rnd.randint(0, 300), text_m=rnd.uniform(0.07, 0.25),
                           areas=rnd.randint(0, 8), dims=rnd.randint(0, 30) if unit in ("cm", "mm") else 0,
                           marks=rnd.choice((0, 0, rnd.randint(1, 5))), dim_texts=rnd.choice((0, rnd.randint(2, 20))))
    res = _units(monkeypatch, checks, dimt, insunits, mpu, side_m=rnd.uniform(8, 60))
    hdr = UC.INSUNITS_NAME.get(insunits)
    if res.method == "dxf_insunits" and hdr is not None and not math.isclose(UC.UNITS[hdr], mpu):
        assert not UC.header_contradicted(checks, hdr)
        return
    _never_wrong(res, mpu)


# =================================================================== item 3 (D1): doors in end gaps at T-junctions
def _d1_door(hinge, closed_dir, open_dir, r, ang, origin, rnd):
    """A swing (ARC or a polyline arc) from the closed to the open direction, and its leaf along the open radius,
    turned by ``ang`` about ``origin``: strokes on a door layer (Turkish or English name)."""
    import _real01_page as R
    a0 = math.degrees(math.atan2(closed_dir[1], closed_dir[0]))
    a1 = math.degrees(math.atan2(open_dir[1], open_dir[0]))
    if a1 - a0 > 180:
        a1 -= 360
    if a0 - a1 > 180:
        a1 += 360
    h = _rot(hinge, ang, origin)
    st = R.arc(h, r, a0 + math.degrees(ang), a1 + math.degrees(ang))
    if rnd.random() < 0.3:                                  # an exploded arc: a polyline the reader fits again
        st.arc = None
        st.kind = "polyline"
    st.layer = rnd.choice(("KAPI", "kapı", "A-DOOR", "DOOR", "doors"))
    leaf_end = (hinge[0] + open_dir[0] * r, hinge[1] + open_dir[1] * r)
    leaf = R.stroke([h, _rot(leaf_end, ang, origin)])
    leaf.layer = st.layer
    return [st, leaf]


def _d1_case(seed):
    """A wall along x with an opening that a T-junction's stem (a perpendicular partition ending at the wall's band)
    splits; the opening ends at the wall going on in line, 2-5 cm off its line or at a perpendicular wall (an L
    corner); a door drawn in one or both parts, hinged at either jamb, swinging to either side; or (must not fire) a
    stem that stops 0.2-0.6 m short of the band, or a part holding no swing."""
    import _real01_page as R
    rnd = random.Random(seed)
    ang = math.radians(rnd.choice((0, 90, 180, 270)) + (rnd.uniform(-20, 20) if seed % 4 == 0 else 0.0))
    origin = (rnd.uniform(-30, 30), rnd.uniform(-30, 30))
    tb = round(rnd.uniform(0.10, 0.30), 3)
    ts = round(rnd.uniform(0.07, 0.25), 3)
    kind = ("both", "left", "right", "both", "short_stem", "both", "left")[seed % 7]
    w1, w2 = round(rnd.uniform(0.75, 1.15), 3), round(rnd.uniform(0.75, 1.15), 3)
    g0 = round(rnd.uniform(2.0, 4.0), 3)
    xs = g0 + w1 + ts / 2.0
    g1 = round(xs + ts / 2.0 + w2, 3)
    side = rnd.choice((1, -1))                               # the stem comes from below (-1) or above (+1)
    reach = rnd.uniform(0.0, 0.04) if kind != "short_stem" else rnd.uniform(0.2, 0.6)
    near_face = side * (tb / 2.0 + reach)
    far = side * (tb / 2.0 + rnd.uniform(2.5, 4.0))
    # the far side of the opening: the wall going on in line, the wall going on 2-5 cm off its line (another run: the
    # free end casts an end gap), or a perpendicular wall the opening ends at (an L corner)
    right = ("line", "offset", "corner")[(seed // 7) % 3]
    if right == "corner" and kind in ("both", "right"):
        kind = "left"           # between the stem and the corner no piece of the wall is drawn: a door there is W4's
    if right == "corner":
        tr = round(rnd.uniform(0.10, 0.30), 3)
        far_wall = R.wall(_rot((g1 + tr / 2.0, -2.5), ang, origin), _rot((g1 + tr / 2.0, 2.5), ang, origin), tr,
                          entity="LINE:R")
    else:
        dy = rnd.choice((-1, 1)) * rnd.uniform(0.025, 0.05) if right == "offset" else 0.0
        far_wall = R.wall(_rot((g1, dy), ang, origin), _rot((g1 + rnd.uniform(2, 4), dy), ang, origin), tb,
                          entity="LINE:R")
    walls = [R.wall(_rot((0, 0), ang, origin), _rot((g0, 0), ang, origin), tb, entity="LINE:L"), far_wall,
             R.wall(_rot((xs, near_face), ang, origin), _rot((xs, far), ang, origin), ts, entity="LINE:S")]
    strokes, expect = [], []
    for part, (a, b) in (("left", (g0, xs - ts / 2.0)), ("right", (xs + ts / 2.0, g1))):
        if kind in ("left", "right") and part != kind:
            continue
        frame = rnd.uniform(0.0, 0.06)
        r = (b - a) - frame
        swing = rnd.choice((1, -1))
        # (in line, two doors hinged at the outer jambs close onto the stem like a double door's leaves: a run gap the
        # double-door rule reads as one door; the right one is hinged at the stem then)
        stem_side = right == "line" and kind == "both" and part == "right"
        if stem_side or (not (right == "line" and kind == "both" and part == "left") and rnd.random() < 0.5):
            hinge = (a + frame / 2.0, swing * (tb / 2.0 - 0.02))
            closed, opened = (1.0, 0.0), (0.0, float(swing))
        else:
            hinge = (b - frame / 2.0, swing * (tb / 2.0 - 0.02))
            closed, opened = (-1.0, 0.0), (0.0, float(swing))
        strokes += _d1_door(hinge, closed, opened, r, ang, origin, rnd)
        expect.append(((a + b) / 2.0, b - a))
    return walls, strokes, expect, kind, ang, origin, (g0, g1, xs, ts, tb)


@pytest.mark.parametrize("seed", range(N))
def test_d1_doors_beside_a_t_junction_stem_are_read_on_their_wall(seed):
    from wenart.ingest.generic import openings as O

    walls, strokes, expect, kind, ang, origin, (g0, g1, xs, ts, tb) = _d1_case(seed)
    _w, openings, _log, _owned = O.gaps_and_openings(walls, strokes, "test.dxf", 1)
    doors = [o for o in openings if o.kind == "door"]
    inv = -ang
    local = [(_rot((o.center[0] - origin[0], o.center[1] - origin[1]), inv), o) for o in doors]
    if kind == "short_stem":
        # no T-junction: the stem's cut does not apply (the gap is read as before: never a door on the stem's line)
        assert not any(abs(c[0] - xs) <= 0.05 and abs(c[1]) > tb for c, _o in local)
        return
    for cx, w in expect:                                    # every drawn door, on the wall along x, within 6 cm
        hits = [o for c, o in local if abs(c[0] - cx) <= 0.06 and abs(c[1]) <= tb / 2.0 + 0.01]
        assert len(hits) == 1, (cx, w, [(round(c[0], 3), round(c[1], 3), o.width) for c, o in local])
        a_deg = (math.degrees(ang) + 360.0) % 180.0
        assert abs((float(hits[0].rotation_deg) - a_deg + 90.0) % 180.0 - 90.0) <= 1.0     # along its own wall
    assert len(doors) == len(expect)
    if kind in ("left", "right"):                           # the part with no swing is left as it is: no door there
        other = (xs + ts / 2.0 + g1) / 2.0 if kind == "left" else (g0 + xs - ts / 2.0) / 2.0
        assert not any(abs(c[0] - other) <= 0.1 for c, _o in local)


def test_d1_stem_meets_band_geometry():
    """``stem_meets_band``: a perpendicular wall ending at a face or within 5 cm short of it, from either side, is a
    stem; one reaching into the band (left to the old rules), crossing it, short of it by more, a short nub, or a wall
    of the band's own direction is not."""
    from wenart.ingest.generic import openings as O
    p = O.Piece(0, "h", 0.0, 0.2, 0.0, 2.0, None)
    q = O.Piece(1, "v", 3.0, 0.15, -3.0, -0.12, None)
    lo, hi = -0.1, 0.1
    assert O.stem_meets_band(p, q, -3.0, -0.12, lo, hi)                 # from below, 2 cm short of the face
    assert O.stem_meets_band(p, q, -3.0, -0.1, lo, hi)                  # at the face
    assert not O.stem_meets_band(p, q, -3.0, 0.02, lo, hi)              # reaches into the band: the old rules
    assert O.stem_meets_band(p, q, 0.13, 3.0, lo, hi)                   # from above, 3 cm off the face
    assert not O.stem_meets_band(p, q, -3.0, -0.2, lo, hi)              # 10 cm short: no T-junction
    assert not O.stem_meets_band(p, q, -3.0, 3.0, lo, hi)               # crosses the band (a crossing, already a hit)
    assert not O.stem_meets_band(p, q, -0.2, -0.11, lo, hi)             # a 9 cm nub (a frame, a jamb mark)
    assert not O.stem_meets_band(p, O.Piece(2, "h", 0.0, 0.2, 3.0, 4.0, None), -0.1, 0.1, lo, hi)


@pytest.mark.parametrize("seed", range(50))
def test_d1_a_double_door_with_no_stem_stays_one_door(seed):
    """Must not fire: a double door (two leaves hinged at the jambs, closing onto one point) in a run gap, with a
    perpendicular wall nearby that stops 0.2-0.8 m short of the band or runs past the gap: one door of the whole gap."""
    import _real01_page as R
    from wenart.ingest.generic import openings as O
    rnd = random.Random(7000 + seed)
    ang = math.radians(rnd.choice((0, 90, 180, 270)) + (rnd.uniform(-20, 20) if seed % 3 == 0 else 0.0))
    origin = (rnd.uniform(-30, 30), rnd.uniform(-30, 30))
    tb = round(rnd.uniform(0.12, 0.30), 3)
    leaf = round(rnd.uniform(0.6, 0.9), 3)
    g0 = round(rnd.uniform(2.0, 4.0), 3)
    g1 = g0 + 2 * leaf + 0.02
    side = rnd.choice((1, -1))
    walls = [R.wall(_rot((0, 0), ang, origin), _rot((g0, 0), ang, origin), tb, entity="LINE:L"),
             R.wall(_rot((g1, 0), ang, origin), _rot((g1 + 3.0, 0), ang, origin), tb, entity="LINE:R")]
    xs = (g0 + g1) / 2.0 + rnd.uniform(-0.3, 0.3)
    if seed % 2 == 0:                                       # a wall nearby, short of the band: no T-junction
        gap = rnd.uniform(0.2, 0.8)
        walls.append(R.wall(_rot((xs, side * (tb / 2 + gap)), ang, origin),
                            _rot((xs, side * (tb / 2 + gap + 3.0)), ang, origin), 0.1, entity="LINE:S"))
    else:                                                   # a wall past the gap's end (beside the far piece)
        walls.append(R.wall(_rot((g1 + 1.5, side * tb / 2), ang, origin),
                            _rot((g1 + 1.5, side * (tb / 2 + 3.0)), ang, origin), 0.1, entity="LINE:S"))
    swing = rnd.choice((1, -1))
    strokes = _d1_door((g0 + 0.01, swing * (tb / 2 - 0.02)), (1.0, 0.0), (0.0, float(swing)), leaf, ang, origin, rnd)
    strokes += _d1_door((g1 - 0.01, swing * (tb / 2 - 0.02)), (-1.0, 0.0), (0.0, float(swing)), leaf, ang, origin,
                        rnd)
    _w, openings, _log, _owned = O.gaps_and_openings(walls, strokes, "test.dxf", 1)
    doors = [o for o in openings if o.kind == "door"]
    assert len(doors) == 1
    c = _rot((doors[0].center[0] - origin[0], doors[0].center[1] - origin[1]), -ang)
    assert abs(c[0] - (g0 + g1) / 2.0) <= 0.06 and abs(doors[0].width - (g1 - g0)) <= 0.08


# ====================================================== item 4 (W1): wall fill recognised by geometry, any layer name
W1_FILL_LAYERS = ("TARAMA", "HATCH", "0", "A-HATCH", "tarama ıslak zemin", "12", "ÇATI TARAMA", "XYZ_7", "Z_tarama")
W1_FACE_LAYERS = ("DUVAR", "A-WALL", "0", "duvar-kesim", "WALLS", "7")


def _w1_case(seed):
    """A DXF-like page (metres): a block of rooms whose walls are drawn as face lines and filled by hatches on a layer
    whose name says nothing (or the opposite) of walls, one hatch per wall or the whole wall union as one hatch with
    its rooms as islands, turned; room labels; distractor hatches (a wet floor's tiles, a counter band on a kitchen
    layer, a room-sized floor pattern, insulation in the outer walls only). Must not fire: only the outer walls hatched,
    no labels, or the bands off the drawn faces."""
    from shapely.geometry import LineString, Polygon as SPoly
    from shapely.ops import unary_union

    import _real01_page as R
    from wenart.ingest.generic.model import GenericPage, TextRun
    rnd = random.Random(seed)
    ang = math.radians(rnd.choice((0, 0, 90, rnd.uniform(0, 360))))
    origin = (rnd.uniform(-40, 40), rnd.uniform(-40, 40))
    kind = ("per_wall", "union", "per_wall", "outer_only", "union", "no_labels", "off_faces", "per_wall")[seed % 8]
    cols, rows = rnd.randint(2, 3), rnd.randint(1, 2)
    ws = [round(rnd.uniform(2.8, 5.0), 2) for _ in range(cols)]
    hs = [round(rnd.uniform(2.8, 4.5), 2) for _ in range(rows)]
    W, H = sum(ws), sum(hs)
    to, ti = round(rnd.uniform(0.2, 0.4), 3), round(rnd.uniform(0.08, 0.15), 3)
    xs = [sum(ws[:i]) for i in range(cols + 1)]
    ys = [sum(hs[:j]) for j in range(rows + 1)]
    segs = [((0, 0), (W, 0), to), ((W, 0), (W, H), to), ((W, H), (0, H), to), ((0, H), (0, 0), to)]
    inner = [((x, 0), (x, H), ti) for x in xs[1:-1]] + [((0, y), (W, y), ti) for y in ys[1:-1]]
    bands = [LineString([a, b]).buffer(t / 2.0, cap_style=2, join_style=2) for a, b, t in segs + inner]
    union = unary_union(bands)
    fill_layer = rnd.choice(W1_FILL_LAYERS)
    face_layer = rnd.choice(W1_FACE_LAYERS)

    def turn(pts):
        return [_rot(p, ang, origin) for p in pts]

    strokes = []
    k = 0

    def add(pts, layer, closed=True, hatch=None):
        nonlocal k
        k += 1
        st = R.stroke(turn(pts), closed=closed)
        st.layer = layer
        if hatch is not None:
            st.id = f"HATCH:{hatch}#{k}"
        else:
            st.id = f"LWPOLYLINE:{k}"
        strokes.append(st)

    for g in getattr(union, "geoms", [union]):          # the drawn wall faces: the union's outline, on the face layer
        off = 0.25 if kind == "off_faces" else 0.0
        add([(p[0] + off, p[1] + off) for p in list(g.exterior.coords)[:-1]], face_layer)
        for r in g.interiors:
            add([(p[0] + off, p[1] + off) for p in list(r.coords)[:-1]], face_layer)
    hatch_ids = []
    if kind == "union":
        for g in getattr(union, "geoms", [union]):
            hid = f"U{len(hatch_ids)}"
            hatch_ids.append(hid)
            add(list(g.exterior.coords)[:-1], fill_layer, hatch=hid)
            for r in g.interiors:
                add(list(r.coords)[:-1], fill_layer, hatch=hid)
    else:
        for n, (b, (a_, b_, t)) in enumerate(zip(bands, segs + inner)):
            if kind == "outer_only" and n >= 4:
                continue
            hid = f"W{n}"
            hatch_ids.append(hid)
            add(list(b.exterior.coords)[:-1], fill_layer, hatch=hid)
    # distractors on their own hatch entities
    rx0, ry0 = xs[0] + to / 2, ys[0] + to / 2
    rx1, ry1 = xs[1] - ti / 2, ys[1] - (ti / 2 if rows > 1 else to / 2)
    add([(rx0, ry0), (rx1, ry0), (rx1, ry1), (rx0, ry1)], rnd.choice(("tarama ıslak zemin", "FLOOR-PATTERN",
                                                                     fill_layer)), hatch="WET")
    cx0 = xs[-2] + ti / 2
    add([(cx0, ry0), (cx0 + 2.4, ry0), (cx0 + 2.4, ry0 + 0.6), (cx0, ry0 + 0.6)], "MUTFAK TEZGAH", closed=True)
    add([(cx0, ry0), (cx0 + 2.4, ry0), (cx0 + 2.4, ry0 + 0.6), (cx0, ry0 + 0.6)], fill_layer, hatch="COUNTER")
    texts = []
    if kind != "no_labels":
        for i in range(cols):
            for j in range(rows):
                c = _rot(((xs[i] + xs[i + 1]) / 2 + 0.3, (ys[j] + ys[j + 1]) / 2), ang, origin)
                word = rnd.choice(ROOM_WORDS)
                texts.append(TextRun(id=f"TEXT:{i}{j}", text=word, box=(c[0], c[1], c[0] + 0.12 * len(word),
                                                                         c[1] + 0.15), height=0.15))
    page = GenericPage(file="plan.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=1.0, size=(200.0, 200.0),
                       strokes=strokes, texts=texts,
                       wall_hint_layers=(face_layer,) if face_layer.upper() in ("DUVAR", "A-WALL", "WALLS",
                                                                                "DUVAR-KESIM") else ())
    material = SPoly([_rot(p, ang, origin) for p in union.exterior.coords]) if union.geom_type == "Polygon" else None
    if material is not None:
        from shapely.geometry import Polygon as P2
        material = P2([_rot(p, ang, origin) for p in union.exterior.coords],
                      [[_rot(p, ang, origin) for p in r.coords] for r in union.interiors])
    return page, kind, material, fill_layer, face_layer


@pytest.mark.parametrize("seed", range(64))
def test_w1_wall_fill_is_read_by_its_geometry_whatever_its_layer(seed):
    from shapely.geometry import Polygon as SPoly
    from shapely.ops import unary_union

    from wenart.ingest.generic import walls as W
    page, kind, material, fill_layer, face_layer = _w1_case(seed)
    if fill_layer.upper() in {n.upper() for n in page.wall_hint_layers}:
        pytest.skip("the fill shares the wall layer: read as before (_dxf_hatches)")
    prims = W.band_hatches(page, 1.0, set(), [])
    if kind in ("outer_only", "no_labels", "off_faces") or len(W._labels_m(page, 1.0)) < 2:
        assert prims == []                              # must not fire (one label parts no room: the face pairs decide)
        return
    assert prims, (kind, fill_layer, face_layer)
    filled = []
    for pr in prims:                                    # each primitive's paths filled even-odd (as the mask does)
        area = None
        for p in pr.polygons:
            g = SPoly(p).buffer(0)
            area = g if area is None else area.symmetric_difference(g)
        filled.append(area)
    got = unary_union(filled)
    assert all(pr.kind == "dxf_hatch" and "rule W1" in (pr.note or "") for pr in prims)
    assert not any(e in pr.entity for pr in prims for e in ("WET", "COUNTER"))      # no distractor taken
    if material is not None:                            # exactly the wall bands
        assert got.symmetric_difference(material).area <= 0.01 * material.area


@pytest.mark.parametrize("seed", range(50))
def test_w1_band_like_and_rooms_apart(seed):
    """``band_like``: a band 5-60 cm wide passes, a room-sized area or a hairline does not; ``rooms_apart``: an outer
    ring parts no labelled room from its neighbour, a ring with its partitions does."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union

    from wenart.ingest.generic import walls as W
    rnd = random.Random(500 + seed)
    t = rnd.uniform(0.06, 0.55)
    L = rnd.uniform(1.0, 8.0)
    band = LineString([(0, 0), (L, 0)]).buffer(t / 2, cap_style=2)
    assert W.band_like(band) is None
    assert W.band_like(box(0, 0, rnd.uniform(1.5, 6), rnd.uniform(1.5, 6))) is not None       # room-sized
    assert W.band_like(LineString([(0, 0), (L, 0)]).buffer(0.01, cap_style=2)) is not None     # a 2 cm hairline
    w, h = rnd.uniform(6, 12), rnd.uniform(5, 10)
    ring = box(-0.15, -0.15, w + 0.15, h + 0.15).difference(box(0.15, 0.15, w - 0.15, h - 0.15))
    anchors = [(w * 0.25, h / 2), (w * 0.75, h / 2)]
    assert W.rooms_apart(anchors, [ring]) == 0
    part = LineString([(w / 2, 0), (w / 2, h)]).buffer(0.06, cap_style=2)
    assert W.rooms_apart(anchors, [unary_union([ring, part])]) == 2
