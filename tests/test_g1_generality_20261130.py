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
