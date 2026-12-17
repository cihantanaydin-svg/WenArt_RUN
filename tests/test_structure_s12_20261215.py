"""15 Dec 2026, structure round S12 (the case: real19, upper storeys that overhang a smaller ground storey on four drawn
corner columns): the three rules, on hand-made storeys (no project data).

1. Drawn columns are built: a closed square within ``column_side_m`` is a ``column`` item of the building (evidence, label,
   storey height); a structure layer's square is ``from_documents``, one whose layer says nothing is ``inferred`` only where
   something ties it to a structure (a drawn footprint's corner, a set of equal free squares), and the reader's own stub of the
   same square is built whole as the column.
2. A cut facade gets its openings: the windows of the removed band move onto the new facade where a room lies behind them.
3. The ground storey's own program: nothing of the removed band survives.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

from shapely.geometry import Point, Polygon

from wenart import building as B
from wenart.ingest import columns as COL
from wenart.ingest import ground_floor as GF
from wenart.schema import contracts as K
from tests.test_ground_floor_20261113 import building, drawn, wall, FOOT, CANT, STREET, rect


def square(cx, cy, side=0.5, layer="kolon", sid="LWPOLYLINE:S0", block=None, fill=None, depth=None):
    h = side / 2.0
    d = (depth if depth is not None else side) / 2.0
    return SimpleNamespace(id=sid, pts=[(cx - h, cy - d), (cx + h, cy - d), (cx + h, cy + d), (cx - h, cy + d)], closed=True,
                           layer=layer, linetype="BYLAYER", arc=None, block=block, fill=fill)


def with_squares(d, *sq):
    d.strokes.extend(sq)
    return d


def cut_building(layer="kolon", extra=(), texts=None):
    """The 12 x 10 m typical floor read as the ground floor, cut to a footprint 1.5 m short of the north facade (the footprint's
    corners are (0,0) (12,0) (12,8.5) (0,8.5)) and four 0.5 m squares at its corners."""
    b = building()
    d = drawn(*FOOT)
    d = with_squares(d, square(0.5 + 0.0, 0.25, layer=layer, sid="LWPOLYLINE:C1"),
                     square(11.75, 0.25, layer=layer, sid="LWPOLYLINE:C2"),
                     square(11.75, 8.25, layer=layer, sid="LWPOLYLINE:C3"),
                     square(0.25, 8.25, layer=layer, sid="LWPOLYLINE:C4"), *extra)
    build = SimpleNamespace(building=b, ids=B.IdCounter(), warn=lambda *_: None)
    out = GF.apply(build, b["levels"][0], CANT, texts or [], d, STREET)
    b["level_inference"]["storeys"] = {"ground_floor": out}
    return b, d, build


# ------------------------------------------------------------------------------------------------ 1. columns
def test_four_corner_squares_of_a_structure_layer_are_four_columns_from_the_documents():
    b, d, build = cut_building(layer="KOLON")
    rec = COL.apply(build, {"L0": d})
    cols = b["columns"]
    assert len(cols) == 4 and all(c["level_id"] == "L0" and c["label"] == "from_documents" for c in cols)
    b2, d2, build2 = cut_building(layer="KOLON")
    b2["levels"][0]["floor_to_floor"] = {"value": 3.0}
    COL.apply(build2, {"L0": d2})
    assert {c["height"] for c in b2["columns"]} == {3.0}                  # the storey's floor-to-floor height where it is known
    assert not K.check_building({"columns": cols}) and not any(c.get("inferred") for c in cols)
    c = next(c for c in cols if c["evidence"][0]["entity"] == "LWPOLYLINE:C3")
    assert c["footprint"]["size"] == [0.5, 0.5] and abs(c["footprint"]["center"][0] - 11.75) < 1e-6
    assert c["height"] == 2.7                                                # the storey's height (no floor-to-floor drawn)
    assert c["evidence"][0]["method"] == "vector" and c["evidence"][0]["layer"] == "KOLON" and c["evidence"][0]["rule"]
    assert rec["levels"]["L0"]["squares"] == 4 and b["level_inference"]["columns"]["items"] == [x["id"] for x in cols]


def test_a_square_whose_layer_says_nothing_is_a_column_only_at_a_footprint_corner_and_is_inferred():
    b, d, build = cut_building(layer="ZZ9")                           # the layer's name says nothing
    COL.apply(build, {"L0": d})
    cols = b["columns"]
    assert len(cols) == 4 and all(c["label"] == "inferred" and c["inferred"] for c in cols)
    inf = cols[0]["inference"]
    assert inf["rule"] == "footprint_corner" and "pier" in inf["alternatives"] and "shaft" in inf["alternatives"]
    assert cols[0]["evidence"][0]["method"] == "inferred" and "footprint" in cols[0]["evidence"][0]["text"]
    assert len(b["level_inference"]["columns"]["inferred"]) == 4          # the reading check lists them
    assert not K.check_building({"columns": cols})


def test_a_square_in_the_middle_of_a_room_on_a_silent_layer_is_no_column_but_a_set_of_equal_squares_is_a_grid():
    b, d, build = cut_building(layer="KOLON")
    one = square(2.0, 4.0, layer="ZZ9", sid="LWPOLYLINE:X1")
    got = COL.read(b, "L0", with_squares(d, one))
    assert "LWPOLYLINE:X1" in [s["entity"] for s in got["skipped"]]
    assert "LWPOLYLINE:X1" not in [c["square"]["id"] for c in got["columns"]]
    grid = [square(2.0, y, layer="ZZ9", sid=f"LWPOLYLINE:G{k}", fill=(0.4, 0.4, 0.4)) for k, y in enumerate((2.0, 6.0))]
    one.fill = (0.4, 0.4, 0.4)
    got = COL.read(b, "L0", with_squares(d, *grid))                 # X1 + two more: three equal free squares on one axis line, filled
    ids = {c["square"]["id"]: c for c in got["columns"]}
    assert {"LWPOLYLINE:X1", "LWPOLYLINE:G0", "LWPOLYLINE:G1"} <= set(ids)
    assert ids["LWPOLYLINE:X1"]["rule"] == "column_set" and ids["LWPOLYLINE:X1"]["label"] == "inferred"


def test_squares_that_are_not_columns():
    b, d, build = cut_building(layer="KOLON")
    wrong = [square(6.0, 3.0, layer="MOBILYA", sid="LWPOLYLINE:F"),             # a furniture layer
             square(6.0, 5.0, side=1.2, layer="KOLON", sid="LWPOLYLINE:BIG"),    # over the size range
             square(5.0, 1.0, side=0.1, layer="KOLON", sid="LWPOLYLINE:TINY"),   # under it
             square(4.6, 1.0, layer="KOLON", sid="LWPOLYLINE:LIFT")]           # inside the lift shaft room
    got = COL.read(b, "L0", with_squares(d, *wrong))
    built = {c["square"]["id"] for c in got["columns"]}
    assert not built & {"LWPOLYLINE:F", "LWPOLYLINE:BIG", "LWPOLYLINE:TINY"}
    why = {s["entity"]: s["reason"] for s in got["skipped"]}
    assert "furniture" in why["LWPOLYLINE:F"] and ("lift" in why["LWPOLYLINE:LIFT"] or "shaft" in why["LWPOLYLINE:LIFT"])


def test_the_square_of_the_band_cut_away_is_no_column_of_the_ground_storey():
    b, d, build = cut_building(layer="KOLON")
    out = with_squares(d, square(6.0, 9.5, layer="KOLON", sid="LWPOLYLINE:BAND"))    # in the band the cut removed
    COL.apply(build, {"L0": out})
    assert len(b["columns"]) == 4
    assert any(s["entity"] == "LWPOLYLINE:BAND" and "cut away" in s["reason"] for s in b["level_inference"]["columns"]["skipped"])


def test_the_readers_stub_of_the_same_square_is_replaced_by_the_whole_column():
    b, d, build = cut_building(layer="KOLON")
    stub = wall("w_L0_stub", (11.9, 0.25), (12.0, 0.25), t=0.5, exterior=True)
    stub["evidence"] = [{"file": "x.dxf", "method": "vector", "confidence": 0.8, "entity": "LWPOLYLINE:C2"}]
    b["walls"].append(stub)
    COL.apply(build, {"L0": d})
    col = next(c for c in b["columns"] if c["evidence"][0]["entity"] == "LWPOLYLINE:C2")
    assert col["replaces_walls"] == ["w_L0_stub"]
    assert stub["replaced_by_column"] == col["id"] and stub["build"] is False and "built whole" in stub["not_built_reason"]
    assert not any(w.get("replaced_by_column") for w in b["walls"] if w["id"] != "w_L0_stub")


def test_a_square_the_walls_model_whole_gets_no_item_and_a_level_is_read_once():
    b, d, build = cut_building(layer="KOLON")
    b["walls"].append(wall("w_L0_pier", (11.5, 8.0), (12.0, 8.0), t=0.5))      # a wall piece that covers C3 whole
    COL.apply(build, {"L0": d})
    ents = {c["evidence"][0]["entity"] for c in b["columns"]}
    assert "LWPOLYLINE:C3" not in ents
    assert any(s["entity"] == "LWPOLYLINE:C3" and "modelled whole" in s["reason"] for s in b["level_inference"]["columns"]["skipped"])
    n = len(b["columns"])
    COL.apply(build, {"L0": d})
    assert len(b["columns"]) == n


def test_the_thresholds_are_pinned_to_defaults_yaml():
    import yaml
    from wenart.brief import DEFAULTS_PATH

    block = yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8"))["columns"]
    assert {k: (list(v) if isinstance(v, (list, tuple)) else v) for k, v in block.items()} == \
        {k: (list(v) if isinstance(v, (list, tuple)) else v) for k, v in COL.BUILTIN.items()}
    assert COL.BUILTIN["column_side_m"] == [0.2, 0.8]


def test_the_column_contract_names_the_record_and_the_key():
    assert K.check_column({"id": "col_L0_001"})
    good = {"id": "col_L0_001", "level_id": "L0", "footprint": {"center": [1, 1], "size": [0.5, 0.5], "rotation_deg": 0},
            "height": 3.0, "label": "inferred", "status": "unverified",
            "evidence": [{"file": "x.dwg", "method": "inferred", "confidence": 0.5, "entity": "LWPOLYLINE:1"}]}
    assert any("inference" in p for p in K.check_column(good))
    good["inference"] = {"rule": "footprint_corner", "reason": "a square at a corner"}
    assert K.check_column(good) == []
    good2 = dict(good, label="from_documents")
    good2["evidence"] = [{"file": "x.dwg", "method": "inferred", "confidence": 0.5}]
    assert any("drawn entity" in p for p in K.check_column(good2))


def test_the_solid_runs_to_the_slab_above_and_the_stair_walk_and_rc17_treat_it_as_an_obstacle():
    from wenart.blender import columns as BC
    from wenart.blender import stair_access as SA
    from wenart.reading_check import structure as RC17

    col = {"id": "col_L0_001", "level_id": "L0", "footprint": {"center": [4.0, 4.0], "size": [0.5, 0.5], "rotation_deg": 0.0},
           "height": 3.0}
    assert BC.top_height(col, 0.0) == 3.0 and abs(BC.top_height(col, 0.0, {"z_top": 3.15}, 0.003) - 3.147) < 1e-9
    poly = BC.footprint_polygon(col)
    assert abs(Polygon(poly).area - 0.25) < 1e-9
    b = building()
    b["columns"] = [dict(col, footprint={"center": [6.0, 6.0], "size": [0.5, 0.5], "rotation_deg": 0.0})]   # in the door d_L0_f's gap
    found = RC17.columns_in_the_way(b)
    assert len(found) == 1 and found[0]["rule"] == "column_in_the_way" and "d_L0_f" in found[0]["element_ids"]
    b["columns"] = [dict(col, footprint={"center": [2.0, 4.0], "size": [0.5, 0.5], "rotation_deg": 0.0})]
    assert RC17.columns_in_the_way(b) == []
    lv = b["levels"][0]
    g0 = SA.walk_graph(dict(b, columns=[]), lv)
    g1 = SA.walk_graph(b, lv)
    assert ("col_L0_001" in [i for i, _p in g1["obstacles"]]) and g1["free"].area < g0["free"].area


# ------------------------------------------------------------------------------------------------ 2. a cut facade's openings
def window(wid, x, y=10.0, w=1.2, wall="w_L0_n", level="L0", sill=0.9, height=1.3, inferred=False):
    return {"id": wid, "type": "window", "level_id": level, "wall_id": wall, "center": [x, y], "width": w, "height": height,
            "sill_height": sill, "status": "verified", "evidence": [{"file": "x.dxf", "method": "vector", "confidence": 0.8,
                                                                    "entity": f"INSERT:{wid}"}]} | ({"inferred": True} if inferred else {})


def facade_building(windows, drop_front=False):
    """The typical floor of ``building()`` with windows on its north wall (the wall the cut removes) and, when asked, no room
    in front of x = 4-8 m (a hall bay the reading holds no room for)."""
    b = building()
    b["levels"][0]["evidence"] = [{"file": "x.dxf", "method": "vector", "confidence": 0.7, "region_id": "r6"}]
    b["openings"] += windows
    if drop_front:
        b["rooms"] = [r for r in b["rooms"] if r["id"] not in ("r_L0_front", "r_L1_front")]
        b["furniture"] = [f for f in b["furniture"] if f.get("room_id") != "r_L0_front"]
    return b


def run_cut(b, layer="KOLON"):
    d = with_squares(drawn(*FOOT), square(0.25, 8.25, layer=layer, sid="LWPOLYLINE:C4"),
                     square(11.75, 8.25, layer=layer, sid="LWPOLYLINE:C3"))
    build = SimpleNamespace(building=b, ids=B.IdCounter(), warn=lambda *_: None)
    build.ids.next("window", "L0")                          # the ids the typical floor's windows used
    return GF.apply(build, b["levels"][0], CANT, [], d, STREET), d


def test_the_windows_of_the_removed_band_stand_on_the_new_facade_and_one_with_no_room_behind_is_dropped():
    wins = [window("win_L0_a", 0.8, w=1.0), window("win_L0_b", 3.0), window("win_L0_c", 10.0, w=1.4),
            window("win_L0_d", 6.0)]                         # d: the hall bay holds no room
    b = facade_building(wins, drop_front=True)
    out, _d = run_cut(b)
    cut = out["cut"]
    moved = {m["from"]: m for m in cut["windows_moved"]}
    assert set(moved) == {"win_L0_a", "win_L0_b", "win_L0_c"} and len(cut["windows_moved"]) == 3
    new = {o["id"]: o for o in b["openings"] if o["id"] in {m["to"] for m in cut["windows_moved"]}}
    walls = {w["id"]: w for w in b["walls"]}
    for m in cut["windows_moved"]:
        o = new[m["to"]]
        w = walls[o["wall_id"]]
        assert w["id"] in cut["walls_added"] and abs(o["center"][1] - w["start"][1]) < 1e-6      # on the new facade line
        assert o["adjusted_by_ai"]["by"] == "code" and o["adjusted_by_ai"]["rule"] == "ground_window_moved"
        assert o["drawn_footprint"]["from"] == m["from"] and o["drawn_footprint"]["center"][1] == 10.0
        assert o["evidence"][0]["method"] == "vector" and o["evidence"][-1]["method"] == "inferred"
        assert o["width"] in (1.0, 1.2, 1.4) and o["sill_height"] == 0.9 and o["height"] == 1.3     # width and sill kept
    # window a stood 0.8 m along a facade whose corner column fills 0 - 0.5 m: it keeps 0.10 m from it, jambs inside
    assert moved["win_L0_a"]["moved_m"] >= 0.29 and \
        new[moved["win_L0_a"]["to"]]["center"][0] >= 0.5 + COL.thresholds()["column_opening_clear_m"] + 0.5 - 1e-6
    assert moved["win_L0_c"]["moved_m"] == 0 and abs(new[moved["win_L0_c"]["to"]]["center"][0] - 10.0) < 1e-6
    dropped = cut["openings_dropped"]
    assert [d["id"] for d in dropped] == ["win_L0_d"] and "room" in dropped[0]["reason"]
    assert set(cut["openings_removed"]) == {"win_L0_a", "win_L0_b", "win_L0_c", "win_L0_d"}
    assert "3 window(s) moved" in out["questions"][0]["found"] and "1 opening(s) dropped" in out["questions"][0]["found"]
    assert not K.check_building({"levels": [], "openings": [new[m["to"]] for m in cut["windows_moved"]]})


def test_a_window_stays_on_its_own_side_and_a_plan_that_draws_no_windows_moves_none():
    # a window on the north wall at x = 11.8 (the east room's corner) must not land on the east new wall
    b = facade_building([window("win_L0_e", 11.7, w=0.8), window("win_L0_f", 2.0, inferred=True)])
    out, _d = run_cut(b)
    cut = out["cut"]
    for m in cut["windows_moved"]:
        w = next(w for w in b["walls"] if w["id"] == m["wall_id"])
        assert abs(w["start"][1] - w["end"][1]) < 1e-6          # a north-south facade (the east one) takes no north window
    b2 = facade_building([window("win_L0_g", 2.0, inferred=True), window("win_L0_h", 10.0, inferred=True)])
    out2, _d = run_cut(b2)
    assert out2["cut"]["windows_moved"] == []
    assert all("draws no windows" in d["reason"] for d in out2["cut"]["openings_dropped"]) and out2["cut"]["openings_dropped"]


def test_a_door_of_the_removed_band_is_dropped_with_its_reason_not_moved():
    door = {"id": "d_L0_n", "type": "door", "level_id": "L0", "wall_id": "w_L0_n", "center": [2.0, 10.0], "width": 0.9,
            "evidence": [{"file": "x.dxf", "method": "vector", "confidence": 0.8}]}
    b = facade_building([window("win_L0_a", 3.0), door])
    out, _d = run_cut(b)
    dropped = {d["id"]: d for d in out["cut"]["openings_dropped"]}
    assert "d_L0_n" in dropped and "entrance rule" in dropped["d_L0_n"]["reason"]
    assert not any(o["id"] == "d_L0_n" for o in b["openings"])




def test_the_ground_cut_thresholds_are_pinned_to_defaults_yaml():
    import yaml
    from wenart.ingest import ground_floor as GF

    with open(__import__("pathlib").Path(__file__).resolve().parents[1] / "wenart" / "defaults.yaml") as fh:
        y = yaml.safe_load(fh)["ground_cut"]
    assert y == GF.CUT_BUILTIN and GF.params() == GF.CUT_BUILTIN

# ------------------------------------------------------------------------------------------------ 3. the ground storey's own program
def band_building():
    """``building()`` with a store (2.1 x 1.15 m) in the band the cut removes (north of 8.7 m), its furniture, a room tag and
    a door from the front room into it, and a piece standing half past the footprint line."""
    b = facade_building([])
    for lid in ("L0", "L1"):
        b["rooms"].append({"id": f"r_{lid}_store", "level_id": lid, "label": "Depo", "room_type": "storage",
                           "polygon": rect(4.1, 8.7, 6.2, 9.85), "area_computed": 2.4})
    b["rooms"] = [dict(r, polygon=rect(4.1, 6.1, 7.9, 8.6)) if r["id"] == "r_L0_front" else r for r in b["rooms"]]
    b["furniture"] += [{"id": "f_shelf", "level_id": "L0", "room_id": "r_L0_store", "type": "shelving",
                        "footprint": {"center": [5.0, 9.4], "size": [1.0, 0.4], "rotation_deg": 0.0}},
                       {"id": "f_half", "level_id": "L0", "room_id": "r_L0_west", "type": "wardrobe",
                        "footprint": {"center": [2.0, 8.6], "size": [1.6, 0.6], "rotation_deg": 0.0}}]
    b["symbols"] = [{"id": "sy_L0_tag", "kind": "room_number", "level_id": "L0", "room_id": "r_L0_store",
                     "footprint": {"center": [5.0, 9.2], "size": [0.3, 0.3], "rotation_deg": 0.0}}]
    b["openings"].append({"id": "d_L0_store", "type": "door", "level_id": "L0", "wall_id": "w_L0_n", "center": [5.0, 9.9],
                          "width": 0.8, "evidence": [{"file": "x.dxf", "method": "vector", "confidence": 0.8}]})
    return b


def test_nothing_of_the_removed_band_survives_and_every_removed_id_is_logged():
    b = band_building()
    out, _d = run_cut(b)
    cut = out["cut"]
    band = cut["removed_band"]
    assert "r_L0_store" in band["rooms"] and "f_shelf" in band["furniture"] and "sy_L0_tag" in band["symbols"]
    assert "f_half" in band["furniture"]                                  # more than half of it past the line
    assert "d_L0_store" in band["openings"] and "w_L0_n" in band["walls"] and band["survivors"] == {} 
    inside = Polygon(out["footprint"]["polygon"]).buffer(0.05)
    l0 = [r for r in b["rooms"] if r["level_id"] == "L0"]
    assert l0 and all(Polygon(r["polygon"]).difference(inside).area < 0.05 for r in l0)
    assert not [f for f in b["furniture"] if f["level_id"] == "L0" and f["id"] in ("f_shelf", "f_half")]
    assert not [s for s in b["symbols"] if s["id"] == "sy_L0_tag"]
    assert all(inside.contains(Point(f["footprint"]["center"])) for f in b["furniture"] if f["level_id"] == "L0")
    # the copies keep their storey: the store stays on L1
    assert any(r["id"] == "r_L1_store" for r in b["rooms"])


def test_the_cut_storey_keeps_its_drawn_labels_and_types():
    b = band_building()
    before = {r["id"]: (r["label"], r["room_type"]) for r in b["rooms"] if r["level_id"] == "L0"}
    out, _d = run_cut(b)
    for r in b["rooms"]:
        if r["level_id"] == "L0" and r["id"] in before and r["id"] != "r_L0_front":      # the front room becomes the entrance hall
            assert (r["label"], r["room_type"]) == before[r["id"]]
    assert out["cut"]["rooms_dropped"] == ["r_L0_store"]


# ------------------------------------------------------------------------------------------------ review pass 1 (17 Dec 2026)
def _set(layer, ys, x=2.0, side=0.4, fill=None, prefix="D"):
    return [square(x, y, side=side, layer=layer, sid=f"LWPOLYLINE:{prefix}{k}", fill=fill) for k, y in enumerate(ys)]


def test_M1_a_set_of_equal_silent_squares_needs_a_structural_tie_else_it_is_listed_not_built():
    # (pass 2 R1) a tie is a filled square or a place in an aligned set of DISTINCT places; touching a wall ties nothing
    # three 0.4 m squares of ONE block (one symbol inserted three times) on one axis line, beside a wall: one place
    b, d, build = cut_building(layer="KOLON")
    ins = [square(2.0, y, side=0.4, layer="TESISAT_X", sid=f"INSERT:A/{k}/50", block="TESISAT_BLOK") for k, y in enumerate((2.0, 4.0, 6.0))]
    got = COL.read(b, "L0", with_squares(d, *ins))
    assert not [c for c in got["columns"] if c["square"]["layer"] == "TESISAT_X"]
    cand = [c for c in got["candidates"] if c["layer"] == "TESISAT_X"]
    assert len(cand) == 3 and all("nothing ties" in c["reason"] and c["rule"] == "column_set" for c in cand)
    # the same three drawn as three strokes: three distinct places on one axis line, a grid (inferred)
    b, d, build = cut_building(layer="KOLON")
    got = COL.read(b, "L0", with_squares(d, *_set("TESISAT_X", (2.0, 4.0, 6.0))))
    assert len([c for c in got["columns"] if c["square"]["layer"] == "TESISAT_X"]) == 3
    # filled and aligned: a grid (inferred)
    b, d, build = cut_building(layer="KOLON")
    got = COL.read(b, "L0", with_squares(d, *_set("0", (2.0, 4.0, 6.0), fill=(0.3, 0.3, 0.3), prefix="F")))
    assert {c["square"]["id"] for c in got["columns"]} >= {"LWPOLYLINE:F0", "LWPOLYLINE:F1", "LWPOLYLINE:F2"}
    # on no common axis line, not filled: not a grid
    b, d, build = cut_building(layer="KOLON")
    scatter = [square(1.5, 2.0, 0.4, "0", "LWPOLYLINE:S1"), square(2.4, 4.0, 0.4, "0", "LWPOLYLINE:S2"),
               square(3.3, 6.0, 0.4, "0", "LWPOLYLINE:S3")]
    got = COL.read(b, "L0", with_squares(d, *scatter))
    assert not [c for c in got["columns"] if c["square"]["id"].startswith("LWPOLYLINE:S")] and len(got["candidates"]) == 3
    # the apply writes the candidates to the record and warns; nothing is built from them
    b, d, build = cut_building(layer="KOLON")
    COL.apply(build, {"L0": with_squares(d, *ins)})
    assert len(b["columns"]) == 4 and len(b["level_inference"]["columns"]["candidates"]) == 3


def _apply_texts(build, drawn_by_level, texts_by_level):
    """``COL.apply`` with the level texts; a version of the rule that takes none is called without them, so a test of the
    text rule fails on behaviour there and not on the signature."""
    import inspect

    if "texts_by_level" in inspect.signature(COL.apply).parameters:
        return COL.apply(build, drawn_by_level, texts_by_level)
    return COL.apply(build, drawn_by_level)


def test_pass2_R1_a_square_that_holds_a_text_or_lies_outside_the_building_is_a_candidate_never_a_column():
    from tests.test_structure_s12_20261215 import _set as mk

    # three aligned squares on layer 0 against a wall, each with the text DOLAP (a cupboard) or klima (a unit) inside
    for word, named in (("DOLAP", True), ("klima", False)):
        b, d, build = cut_building(layer="KOLON")
        sq = mk("0", (1.0, 2.5, 6.5), x=3.7, side=0.4, prefix="K")
        texts = [{"text": word, "x": 3.7, "y": y, "entity": f"TEXT:{k}"} for k, y in enumerate((1.0, 2.5, 6.5))]
        rec = _apply_texts(build, {"L0": with_squares(d, *sq)}, {"L0": texts})
        assert not [c for c in b["columns"] if c["evidence"][0]["entity"].startswith("LWPOLYLINE:K")]
        cand = [c for c in rec["candidates"] if c["entity"].startswith("LWPOLYLINE:K")]
        assert len(cand) == 3 and all(word in c["reason"] and ("names furniture" in c["reason"]) == named for c in cand)
        # a structure layer keeps its column even with a tag text inside (the layer is the evidence)
    b, d, build = cut_building(layer="KOLON")
    sq = mk("KOLON", (1.0, 2.5, 6.5), x=3.7, side=0.4, prefix="K")
    _apply_texts(build, {"L0": with_squares(d, *sq)}, {"L0": [{"text": "K1", "x": 3.7, "y": 1.0, "entity": "TEXT:1"}]})
    assert len([c for c in b["columns"] if c["evidence"][0]["entity"].startswith("LWPOLYLINE:K")]) == 3
    # outside every room and wall: a candidate
    b, d, build = cut_building(layer="KOLON")
    out = mk("0", (2.0, 4.0, 6.0), x=-3.0, side=0.4, prefix="O")
    rec = COL.apply(build, {"L0": with_squares(d, *out)})
    assert not [c for c in b["columns"] if c["evidence"][0]["entity"].startswith("LWPOLYLINE:O")]
    assert len([c for c in rec["candidates"] if c["entity"].startswith("LWPOLYLINE:O") and "outside" in c["reason"]]) == 3


def test_M2_each_kind_of_column_has_a_switch_in_rule_guards():
    from wenart.ingest import rule_guards as RG

    assert {"drawn_column", "footprint_corner", "column_set"} <= set(RG.RULES)
    for key, layer, extra in (("drawn_column", "KOLON", ()), ("footprint_corner", "ZZ9", ()),
                              ("column_set", "KOLON", tuple(_set("0", (2.0, 4.0, 6.0), fill=(0.3,) * 3, prefix="G")))):
        b, d, build = cut_building(layer=layer, extra=extra)
        b["level_inference"]["rules_off"] = [key]
        COL.apply(build, {"L0": d})
        kinds = {(c.get("inference") or {}).get("rule", "structure_layer") for c in b.get("columns") or []}
        want = {"drawn_column": "structure_layer", "footprint_corner": "footprint_corner", "column_set": "column_set"}[key]
        assert want not in kinds, key
        assert any(g["rule"] == key for g in b["level_inference"]["guarded"]), key
        assert any("switched off" in s["reason"] for s in b["level_inference"]["columns"]["skipped"]), key
    # the other kinds still build with a different switch off
    b, d, build = cut_building(layer="KOLON")
    b["level_inference"]["rules_off"] = ["column_set"]
    COL.apply(build, {"L0": d})
    assert len(b["columns"]) == 4


def test_A1_a_side_at_the_bound_counts_and_A6_a_pier_is_listed_with_its_reason():
    b, d, build = cut_building(layer="KOLON")
    edge = square(6.0, 3.0, side=0.19999999999999973, depth=0.4, layer="KOLON", sid="LWPOLYLINE:EDGE")     # 0.2 x 0.4 after the transform
    hi = square(8.0, 3.0, side=0.8000000000000002, depth=0.8, layer="KOLON", sid="LWPOLYLINE:HI")
    pier = square(9.5, 3.0, side=0.2, depth=0.8, layer="KOLON", sid="LWPOLYLINE:PIER")                     # aspect 4
    furn = square(9.5, 6.0, side=0.2, depth=0.8, layer="MOBILYA", sid="LWPOLYLINE:FPIER")
    got = COL.read(b, "L0", with_squares(d, edge, hi, pier, furn))
    built = {c["square"]["id"] for c in got["columns"]}
    assert {"LWPOLYLINE:EDGE", "LWPOLYLINE:HI"} <= built
    why = {s["entity"]: s["reason"] for s in got["skipped"]}
    assert "pier" in why["LWPOLYLINE:PIER"] and "aspect" in why["LWPOLYLINE:PIER"] and "LWPOLYLINE:FPIER" not in why


def stair_piece(center, size=(1.0, 2.0), pid="f_stair"):
    return {"id": pid, "level_id": "L0", "room_id": "r_L0_east", "type": "stair",
            "footprint": {"center": list(center), "size": list(size), "rotation_deg": 0.0},
            "evidence": [{"file": "x.dxf", "method": "vector", "confidence": 0.8, "entity": "INSERT:STAIR"}]}


def test_R2a_a_column_over_a_drawn_stair_is_a_conflict_the_stair_wins_and_rc17_stays_quiet():
    from wenart.reading_check import structure as RC17

    b, d, build = cut_building(layer="KOLON")
    b["furniture"].append(stair_piece((11.2, 8.0)))                      # 0.2 m of C3's 0.5 m width, 40 % of the column
    rec = COL.apply(build, {"L0": d})
    ids = {c["evidence"][0]["entity"] for c in b["columns"]}
    assert "LWPOLYLINE:C3" not in ids and len(b["columns"]) == 3
    row = next(c for c in rec["conflicts"] if c["entity"] == "LWPOLYLINE:C3")
    assert row["with"] == "f_stair" and row["with_type"] == "stair" and row["overlap_m2"] >= 0.09
    assert len(row["evidence"]) == 2 and row["evidence"][0]["entity"] == "LWPOLYLINE:C3" and row["evidence"][1]["entity"] == "INSERT:STAIR"
    assert "wins" in row["reason"] and not K.check_columns_record(b["level_inference"]["columns"])
    assert [f for f in RC17.columns_in_the_way(b) if "f_stair" in f["element_ids"]] == []
    # a column that only touches the stair (under the overlap threshold) is built
    b, d, build = cut_building(layer="KOLON")
    b["furniture"].append(stair_piece((10.99, 8.0)))
    COL.apply(build, {"L0": d})
    assert len(b["columns"]) == 4


def wardrobe(center, size=(1.0, 0.6), pid="f_ward", room="r_L0_west"):
    return {"id": pid, "level_id": "L0", "room_id": room, "type": "wardrobe", "source": "from_documents",
            "footprint": {"center": list(center), "size": list(size), "rotation_deg": 0.0},
            "evidence": [{"file": "x.dxf", "method": "vector", "confidence": 0.8}]}


def test_R2b_a_drawn_piece_in_a_column_is_moved_clear_by_at_most_half_a_metre_and_labelled():
    b, d, build = cut_building(layer="KOLON")
    b["furniture"].append(wardrobe((1.1, 0.6)))                         # x 0.6-1.6, y 0.3-0.9: 0.15 m into C1 (x 0.25-0.75, y 0-0.5)
    rec = COL.apply(build, {"L0": d})
    f = next(x for x in b["furniture"] if x["id"] == "f_ward")
    mv = rec["moved_pieces"][0]
    assert mv["piece"] == "f_ward" and 0 < mv["moved_m"] <= 0.5 and mv["columns"] == ["col_L0_001"]
    assert f["adjusted_by_ai"]["by"] == "code" and f["adjusted_by_ai"]["rule"] == "column_clearance" and "col_L0_001" in f["adjusted_by_ai"]["reason"]
    assert f["drawn_footprint"]["center"] == [1.1, 0.6] and f["footprint"]["center"] != [1.1, 0.6]
    col = Polygon(COL_BC().footprint_polygon(b["columns"][0]))
    from wenart.ingest.columns import _rect

    assert _rect(f["footprint"]).intersection(col).area < 1e-9
    assert Polygon(next(r for r in b["rooms"] if r["id"] == "r_L0_west")["polygon"]).buffer(0.01).contains(_rect(f["footprint"]))
    assert not K.check_building({"levels": [], "furniture": [f]})
    # the move is capped: with a 0.05 m allowance the piece stays and the overlap is listed (RC17 names it)
    from wenart.reading_check import structure as RC17

    b, d, build = cut_building(layer="KOLON")
    b["furniture"].append(wardrobe((1.1, 0.6)))
    th = dict(COL.thresholds(), column_piece_move_max_m=0.05)
    moved, left = COL._clear_pieces(b, "L0", [dict(id="col_L0_001", level_id="L0", footprint={"center": [0.5, 0.25], "size": [0.5, 0.5],
                                                                                           "rotation_deg": 0.0})], th)
    assert moved == [] and left[0]["piece"] == "f_ward" and "no move" in left[0]["reason"]
    b["columns"] = [dict(id="col_L0_001", level_id="L0", footprint={"center": [0.5, 0.25], "size": [0.5, 0.5], "rotation_deg": 0.0})]
    assert any("f_ward" in f["element_ids"] for f in RC17.columns_in_the_way(b))


def COL_BC():
    from wenart.blender import columns as BC

    return BC


def test_R2b_the_furniture_solver_reads_columns_as_obstacles_of_the_room():
    from wenart.furniture import placer as PLC

    b = building()
    room = next(r for r in b["rooms"] if r["id"] == "r_L0_west")
    free = PLC.room_context(b, room)
    b["columns"] = [{"id": "col_L0_001", "level_id": "L0", "footprint": {"center": [2.0, 5.0], "size": [0.5, 0.5], "rotation_deg": 0.0},
                     "height": 3.0}]
    ctx = PLC.room_context(b, room)
    inside = Polygon([(1.9, 4.9), (2.1, 4.9), (2.1, 5.1), (1.9, 5.1)])
    assert free.shrunk.contains(inside) and not ctx.shrunk.intersects(inside) and len(ctx.columns) == 1
    piece = PLC.Piece(type="wardrobe", center=(2.0, 5.0), rotation_deg=0.0, size=(1.0, 0.6), against_wall=False)
    assert PLC.check_piece(piece, [], free)["inside_room"] and not PLC.check_piece(piece, [], ctx)["inside_room"]   # a piece in a column fails
    assert PLC.walkable_region([], ctx).area < PLC.walkable_region([], free).area       # the walkways go round it
    other = dict(b["columns"][0], level_id="L1")
    b["columns"] = [other]
    assert PLC.room_context(b, room).columns == []                                       # a column of another storey is none


def test_M3_the_records_that_cross_stages_have_contracts_and_the_report_survives_a_missing_key():
    from wenart.reading_check import column_lines, inferred_lines

    good = {"rule": "drawn_column", "items": ["col_L0_001"], "levels": {"L0": {"columns": ["col_L0_001"], "squares": 1}},
            "skipped": [{"entity": "E", "level_id": "L0", "reason": "r"}], "inferred": []}
    assert K.check_columns_record(good) == []
    assert K.check_columns_record(dict(good, items="x")) and K.check_columns_record(dict(good, skipped=[{"entity": "E"}]))
    assert K.check_columns_record(dict(good, conflicts=[{"entity": "E", "level_id": "L0", "reason": "r"}]))      # no two evidences
    assert K.check_columns_record(dict(good, levels={"L0": []})) and K.check_columns_record("no")
    cut_ok = {"removed_band": {k: [] for k in K.GROUND_CUT_BAND_KEYS} | {"survivors": {}}, "openings_dropped": [{"id": "o", "reason": "r"}],
              "windows_moved": [{"from": "a", "to": "b", "moved_m": 0.1}]}
    assert K.check_ground_cut(cut_ok) == []
    assert K.check_ground_cut(dict(cut_ok, removed_band={"rooms": []})) and K.check_ground_cut(dict(cut_ok, openings_dropped=[{"id": "o"}]))
    assert K.check_ground_cut(dict(cut_ok, windows_moved=[{"from": "a"}]))
    b = {"level_inference": {"columns": dict(good, skipped=[{"entity": "E"}]),
                             "storeys": {"ground_floor": {"cut": {"removed_band": {"rooms": "x"}}}}}}
    probs = K.check_building(b)
    assert any("level_inference/columns" in p for p in probs) and any("removed_band" in p for p in probs)
    # a moved window needs its drawn footprint and its evidence
    o = {"id": "w1", "type": "window", "adjusted_by_ai": {"rule": "ground_window_moved", "reason": "r"}, "evidence": [{"method": "vector"}]}
    assert len(K.check_moved_opening(o)) == 2 and K.check_moved_opening(dict(o, adjusted_by_ai={"rule": "x", "reason": "r"})) == []
    # the report reads every key with .get: malformed rows never raise
    lines = column_lines({"items": ["c"], "levels": {"L0": None}, "inferred": [{"id": "c"}], "skipped": [{}], "candidates": [{"entity": "E"}],
                          "conflicts": ["x"], "moved_pieces": [{"piece": "p"}], "piece_overlaps": [{}]})
    assert any("Drawn columns" in x for x in lines)
    assert inferred_lines({"columns": {"items": ["c"]}, "storeys": {"ground_floor": {"cut": {"removed_band": {"rooms": "x"},
                                                                                               "openings_dropped": ["x"]}}}})


def test_M4_a_door_or_window_the_rules_infer_keeps_clear_of_a_drawn_column():
    from wenart.ingest import completion as CP

    b = building()
    b["columns"] = [{"id": "col_L0_001", "level_id": "L0", "height": 3.0,
                     "footprint": {"center": [6.0, 0.0], "size": [0.5, 0.5], "rotation_deg": 0.0}}]
    lv = CP.Level(b, "L0")
    wall_s = lv.walls["w_L0_s"]
    iv = [(round(a, 2), round(c, 2)) for a, c in lv.column_stretches(wall_s)]
    assert iv == [(5.75, 6.25)]                                                      # the column takes its stretch like an opening
    face = {"wall_id": "w_L0_s", "t0": 0.0, "t1": 12.0}
    free = lv.free(face)
    assert all(not (p0 < 6.0 < p1) for p0, p1 in free) and any(abs(p1 - 5.65) < 1e-6 for p0, p1 in free) \
        and any(abs(p0 - 6.35) < 1e-6 for p0, p1 in free)                          # 0.10 m clear of the column on both sides
    # the R43 entrance door: a column on the footprint line near the middle of the street facade moves the door aside
    from wenart.reading_check import structure as RC17

    b, d, build = cut_building(layer="KOLON", extra=(square(6.5, 8.25, layer="KOLON", sid="LWPOLYLINE:MID"),))
    door = next(o for o in b["openings"] if (o.get("inference") or {}).get("rule") == "inferred_entrance")
    COL.apply(build, {"L0": d})
    assert abs(door["center"][0] - 6.0) > 0.3 and not [f for f in RC17.columns_in_the_way(b) if door["id"] in f["element_ids"]]
    # a column in the middle that leaves no stretch wide enough: no door through the column, an open point instead
    b, d, build = cut_building(layer="KOLON", extra=(square(6.0, 8.25, layer="KOLON", sid="LWPOLYLINE:MID"),))
    assert not [o for o in b["openings"] if (o.get("inference") or {}).get("rule") == "inferred_entrance"]
    assert "no free stretch takes a door" in b["level_inference"]["storeys"]["ground_floor"]["entrance_hall"]["open"]


def test_A2_a_moved_window_is_unverified_and_its_drawn_depth_is_the_old_walls():
    b = facade_building([window("win_L0_b", 3.0)])
    out, _d = run_cut(b)
    o = next(x for x in b["openings"] if x["id"] == out["cut"]["windows_moved"][0]["to"])
    assert o["status"] == "unverified" and o["drawn_footprint"]["size"][1] == 0.25            # the removed north wall's thickness
    assert K.check_moved_opening(o) == []


def test_A3_the_ground_cut_block_is_read_at_run_time(monkeypatch, tmp_path):
    import yaml
    from wenart import brief

    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump({"ground_cut": {"band_furniture_share": 0.4, "band_room_m2": 9.0}, "columns": {"column_opening_clear_m": 0.4}}), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", f)
    p = GF.params()
    assert p["band_furniture_share"] == 0.4 and p["band_room_m2"] == 9.0
    from wenart.ingest import completion as CP

    assert COL.thresholds()["column_opening_clear_m"] == 0.4 and not hasattr(CP, "COLUMN_OPENING_CLEAR_M")      # pass 2 M3: one key
    assert not hasattr(CP, "COLUMN_AT_WALL_M") and "window_column_clear_m" not in GF.CUT_BUILTIN
    b, d, build = cut_building(layer="KOLON")
    assert GF._column_polygons(b, "L0", Polygon([(0, 0), (12, 0), (12, 8.5), (0, 8.5)]), d)[0].bounds[2] - 0.75 > 0.39


def test_review_two_squares_one_inside_the_other_are_one_symbol_and_only_the_outer_is_a_column():
    b, d, build = cut_building(layer="KOLON")
    inner = square(6.0, 3.0, side=0.35, depth=0.2, layer="KOLON", sid="LWPOLYLINE:IN")
    outer = square(6.0, 3.0, side=0.55, depth=0.28, layer="KOLON", sid="LWPOLYLINE:OUT")
    twin = square(8.0, 3.0, side=0.55, depth=0.28, layer="KOLON", sid="LWPOLYLINE:TWIN")       # same size, not inside: both stay
    twin2 = square(8.0, 3.0, side=0.55, depth=0.28, layer="KOLON", sid="LWPOLYLINE:TWIN2")
    got = COL.read(b, "L0", with_squares(d, inner, outer))
    built = {c["square"]["id"] for c in got["columns"]}
    assert "LWPOLYLINE:OUT" in built and "LWPOLYLINE:IN" not in built
    assert "inner outline" in {s["entity"]: s["reason"] for s in got["skipped"]}["LWPOLYLINE:IN"]
    b2, d2, _ = cut_building(layer="KOLON")
    got2 = COL.read(b2, "L0", with_squares(d2, twin, twin2))
    assert {"LWPOLYLINE:TWIN", "LWPOLYLINE:TWIN2"} <= {c["square"]["id"] for c in got2["columns"]}


def _dresser_case():
    b, d, build = cut_building(layer="KOLON", extra=(square(3.65, 3.3, layer="KOLON", sid="LWPOLYLINE:IN_ROOM"),))
    b["furniture"].append({"id": "f_dresser", "level_id": "L0", "room_id": "r_L0_west", "type": "dresser", "source": "from_documents",
                           "footprint": {"center": [3.25, 3.3], "size": [1.2, 0.2], "rotation_deg": 0.0},
                           "evidence": [{"file": "x.dxf", "method": "vector", "confidence": 0.8}]})
    return b, d, build


def test_pass2_R2_a_piece_moved_clear_of_a_column_passes_the_placement_checks_door_swings_included():
    from wenart.furniture import placer as PLC

    b, d, build = _dresser_case()
    rec = COL.apply(build, {"L0": d})
    f = next(x for x in b["furniture"] if x["id"] == "f_dresser")
    assert len(rec["moved_pieces"]) == 1 and f["adjusted_by_ai"]["rule"] == "column_clearance"
    assert f["drawn_footprint"]["center"] == [3.25, 3.3] and f["footprint"]["center"][1] < 3.3       # the swing side (+y) is refused
    room = next(r for r in b["rooms"] if r["id"] == "r_L0_west")
    pc = PLC.Piece(type="dresser", center=tuple(f["footprint"]["center"]), rotation_deg=0.0, size=(1.2, 0.2), against_wall=False)
    assert all(PLC.check_piece(pc, [], PLC.room_context(b, room)).values())


def test_pass2_R2_a_move_that_fails_a_placement_check_is_refused_and_the_piece_stays_with_its_reason(monkeypatch):
    b, d, build = _dresser_case()
    monkeypatch.setattr(COL, "_placement_gate", lambda *a: (lambda dx, dy: "doors_free fails for f_dresser"))
    rec = COL.apply(build, {"L0": d})
    f = next(x for x in b["furniture"] if x["id"] == "f_dresser")
    assert not rec["moved_pieces"] and f["footprint"]["center"] == [3.25, 3.3] and "adjusted_by_ai" not in f
    left = next(x for x in rec["piece_overlaps"] if x["piece"] == "f_dresser")
    assert "doors_free fails" in left["reason"] and "stays where it is drawn" in left["reason"]


def test_pass2_M1_a_conflict_square_drawn_twice_is_one_conflict():
    dup = (square(6.0, 3.0, layer="KOLON", sid="LWPOLYLINE:A"), square(6.0, 3.0, layer="KOLON", sid="LWPOLYLINE:B"))
    b, d, build = cut_building(layer="KOLON", extra=dup)
    b["furniture"].append(dict(stair_piece((6.7, 3.0)), room_id="r_L0_hall"))
    rec = COL.apply(build, {"L0": d})
    assert len(rec["conflicts"]) == 1 and not [c for c in b["columns"] if c["footprint"]["center"] == [6.0, 3.0]]


def test_pass2_M2_a_structure_square_mostly_over_a_stair_is_a_conflict_not_a_skip():
    b, d, build = cut_building(layer="KOLON", extra=(square(6.0, 3.0, side=0.4, layer="KOLON", sid="LWPOLYLINE:IN"),))
    b["furniture"].append(dict(stair_piece((6.0, 3.0), size=(1.0, 2.0)), room_id="r_L0_hall"))        # the square lies wholly in the stair
    rec = COL.apply(build, {"L0": d})
    row = next(c for c in rec["conflicts"] if c["entity"] == "LWPOLYLINE:IN")
    assert row["with_type"] == "stair" and len(row["evidence"]) == 2
    assert not any(s["entity"] == "LWPOLYLINE:IN" for s in rec["skipped"])


def test_pass2_M4_the_move_and_the_conflict_have_switches_and_a_move_keeps_an_earlier_adjustment():
    from wenart.ingest import rule_guards as RG

    assert {"column_conflict", "column_clearance"} <= set(RG.RULES)
    # conflict off: the square over a stair is built
    b, d, build = cut_building(layer="KOLON", extra=(square(6.0, 3.0, layer="KOLON", sid="LWPOLYLINE:S"),))
    b["furniture"].append(dict(stair_piece((6.0, 3.0)), room_id="r_L0_hall"))
    b["level_inference"]["rules_off"] = ["column_conflict"]
    rec = COL.apply(build, {"L0": d})
    assert not rec["conflicts"] and any(c["footprint"]["center"] == [6.0, 3.0] for c in b["columns"])
    assert any(g["rule"] == "column_conflict" for g in b["level_inference"]["guarded"])
    # clearance off: the dresser stays and is listed
    b, d, build = _dresser_case()
    b["level_inference"]["rules_off"] = ["column_clearance"]
    rec = COL.apply(build, {"L0": d})
    f = next(x for x in b["furniture"] if x["id"] == "f_dresser")
    assert not rec["moved_pieces"] and f["footprint"]["center"] == [3.25, 3.3]
    assert "switched off" in rec["piece_overlaps"][0]["reason"]
    # an earlier adjustment is kept: its rule and changes stay, ours is appended
    b, d, build = _dresser_case()
    f = next(x for x in b["furniture"] if x["id"] == "f_dresser")
    f["adjusted_by_ai"] = {"by": "code", "rule": "snap_size", "reason": "size snapped", "changed": {"size": [1.0, 0.2]}}
    COL.apply(build, {"L0": d})
    a = f["adjusted_by_ai"]
    assert a["rule"] == "snap_size" and a["rules"] == ["snap_size", "column_clearance"] and "size snapped" in a["reason"]
    assert "moved" in a["reason"] and set(a["changed"]) == {"size", "footprint"} and f["drawn_footprint"]["center"] == [3.25, 3.3]


def test_pass3_R1_the_cut_and_the_column_stage_agree_labelled_units_at_the_street_facade_are_no_columns_for_the_door():
    units = tuple(square(x, 8.0, side=0.4, layer="0", sid=f"LWPOLYLINE:U{k}") for k, x in enumerate((5.0, 6.0, 7.0)))
    texts = [{"text": "klima", "x": x, "y": 8.0, "entity": f"TEXT:{k}"} for k, x in enumerate((5.0, 6.0, 7.0))]

    def door(b):
        return next((o for o in b["openings"] if (o.get("inference") or {}).get("rule") == "entrance_hall"
                     or (o.get("inference") or {}).get("rule") == "inferred_entrance"), None)

    b0, _d0, _ = cut_building(layer="KOLON")
    b1, d1, build1 = cut_building(layer="KOLON", extra=units, texts=texts)
    rec = COL.apply(build1, {"L0": d1}, {"L0": texts})
    assert [c for c in rec["candidates"] if c["entity"].startswith("LWPOLYLINE:U")] and not any(
        c["evidence"][0]["entity"].startswith("LWPOLYLINE:U") for c in b1.get("columns") or [])
    assert door(b0) is not None and door(b1) is not None and door(b1)["center"] == door(b0)["center"]      # the same door
    # the cut's polygons are the column stage's own: the labelled units are in neither
    assert not [p for p in GF._column_polygons(b1, "L0", Polygon([(0, 0), (12, 0), (12, 8.5), (0, 8.5)]), d1, texts)
                if p.intersects(Point(6.0, 8.0))]


def test_pass3_A1_the_thresholds_are_parsed_once_per_file_state_and_a_changed_file_is_read_again(monkeypatch, tmp_path):
    import yaml
    from wenart import brief

    f = tmp_path / "d.yaml"
    f.write_text(yaml.safe_dump({"columns": {"column_opening_clear_m": 0.2}}), encoding="utf-8")
    monkeypatch.setattr(brief, "DEFAULTS_PATH", f)
    calls = []
    real = yaml.safe_load
    monkeypatch.setattr(yaml, "safe_load", lambda *a, **k: calls.append(1) or real(*a, **k))
    first = COL.thresholds()
    first["column_side_m"].append(9.9)                                   # a caller's change does not reach the cache
    assert COL.thresholds()["column_opening_clear_m"] == 0.2 and COL.thresholds()["column_side_m"] == [0.2, 0.8]
    assert len(calls) == 1
    f.write_text(yaml.safe_dump({"columns": {"column_opening_clear_m": 0.3}}), encoding="utf-8")
    import os
    os.utime(f, ns=(1, 2 * 10 ** 18))
    assert COL.thresholds()["column_opening_clear_m"] == 0.3 and len(calls) == 2
