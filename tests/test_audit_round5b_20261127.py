"""Audit fix round 5b (27 Nov 2026): copied storeys against the section (R22), stair floor openings from the stair and
the plan above, the roof's written pitch against its drawn heights (R07 d-g), a roof-terrace level's drawn edge ring
(R23), steps at doors between floors of different height, and upper outdoor spaces past the walls under them. Every test
builds its case in code; each fails on the code before this round (2475714f)."""
from __future__ import annotations

import copy
import math
from types import SimpleNamespace

import pytest

from wenart.ingest.generic.model import Stroke
from wenart.sheets.model import Ent, Region, Sheet, Txt


# --------------------------------------------------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------------------------------------------------

def _line(eid: str, a, b, layer: str = "0") -> Ent:
    st = Stroke(id=eid, kind="line", pts=[tuple(a), tuple(b)], layer=layer)
    return Ent(id=eid, kind="LINE", layer=layer, box=(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]),
                                                      max(a[1], b[1])), strokes=[st])


def _txt(tid: str, text: str, x, y, h: float = 0.2) -> Txt:
    w = max(len(text), 1) * h * 0.6
    return Txt(id=tid, text=text, box=(x - w / 2, y - h / 2, x + w / 2, y + h / 2), height=h)


def _sheet() -> Sheet:
    return Sheet(id="s1", space="model", file="x.dxf", page=1)


def _rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _walls(level_id: str, x0, y0, x1, y1, t: float = 0.2, prefix: str = "w") -> list:
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    out = []
    for k, (a, b) in enumerate(zip(pts, pts[1:] + pts[:1])):
        out.append({"id": f"{prefix}_{level_id}_{k + 1:03d}", "level_id": level_id, "start": list(a), "end": list(b),
                    "thickness": t, "exterior": True, "height": None, "status": "verified", "evidence": []})
    return out


def _room(rid, level_id, poly, rtype="living", label=None):
    return {"id": rid, "level_id": level_id, "label": label or rid, "label_raw": label or rid, "room_type": rtype,
            "polygon": poly, "status": "verified", "evidence": []}


# --------------------------------------------------------------------------------------------------------------------
# R22: a jogged cut line is a cut line
# --------------------------------------------------------------------------------------------------------------------

def _plan_with_jogged_marks(jog: float) -> Region:
    """A 12 x 8 m building; its section marks 'A' left and right, the right one ``jog`` m higher (a jogged cut), both
    triangles standing on their line with the apex +y (the view)."""
    x0, y0 = 9.0, 6.0
    ents = [_line("w1", (x0, y0), (x0 + 12, y0)), _line("w2", (x0 + 12, y0), (x0 + 12, y0 + 8)),
            _line("w3", (x0 + 12, y0 + 8), (x0, y0 + 8)), _line("w4", (x0, y0 + 8), (x0, y0)),
            _line("w5", (x0 + 6, y0), (x0 + 6, y0 + 8))]
    texts = []
    for k, (x, yc) in enumerate(((x0 - 1.5, y0 + 3.0), (x0 + 13.5, y0 + 3.0 + jog))):
        pts = [(x - 0.2, yc), (x + 0.2, yc), (x, yc + 0.3464)]
        ents += [_line(f"t{k}a", pts[0], pts[1]), _line(f"t{k}b", pts[1], pts[2]), _line(f"t{k}c", pts[2], pts[0])]
        texts.append(_txt(f"A{k}", "A", x, yc - 0.35, 0.3))
    return Region(id="r4", file="x.dxf", sheet=_sheet(), box=(0, 0, 30, 20), geometry_box=(0, 0, 30, 20), ents=ents,
                  texts=texts, metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


def test_r22_a_jogged_cut_line_gives_the_cut_axis_and_both_places():
    from wenart.sheets import register as RG
    sec = SimpleNamespace(title={"text": "A-A KESİTİ"})
    cut = RG.cut_line([_plan_with_jogged_marks(2.0)], sec)
    assert cut is not None and cut["axis"] == "x" and cut.get("jogged") is True
    assert cut["view"] == [0.0, 1.0] and cut["flipped"] is False
    assert [round(e[1], 2) for e in cut["ends"]] == [8.65, 10.65]        # each half of the cut at its own mark
    # a straight pair stays a straight cut (no jog record)
    straight = RG.cut_line([_plan_with_jogged_marks(0.0)], sec)
    assert straight is not None and not straight.get("jogged")


def _plan_with_bay_and_marks(bottom, top, label="A", interior=False) -> Region:
    """A 12 x 8 m plan whose south facade (y 0) has a pointed bay (x 4-8, its tip at y -2: it widens the outline's box);
    the letters ``label`` at ``bottom`` and ``top`` with a triangle each, its base along the cut (x = const), apex +x.
    ``interior``: the letters stand inside rooms beside a floor-level triangle (two wet rooms' labels, no cut)."""
    ents = [_line("w1", (0, 0), (4, 0)), _line("w2", (4, 0), (6, -2)), _line("w3", (6, -2), (8, 0)),
            _line("w4", (8, 0), (12, 0)), _line("w5", (12, 0), (12, 8)), _line("w6", (12, 8), (0, 8)),
            _line("w7", (0, 8), (0, 0)), _line("w8", (6, 0), (6, 8)), _line("w9", (0, 4), (12, 4))]
    texts = []
    for k, (x, y) in enumerate((bottom, top)):
        pts = [(x + 0.35, y - 0.2), (x + 0.35, y + 0.2), (x + 0.35 + 0.3464, y)]
        ents += [_line(f"t{k}a", pts[0], pts[1]), _line(f"t{k}b", pts[1], pts[2]), _line(f"t{k}c", pts[2], pts[0])]
        texts.append(_txt(f"m{k}", label, x, y, 0.3))
    return Region(id="r9", file="x.dxf", sheet=_sheet(), box=(-5, -5, 17, 13), geometry_box=(-5, -5, 17, 13), ents=ents,
                  texts=texts, metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


def test_r22_cut_letters_stand_outside_the_outline_never_two_labels_inside_it():
    """Round 5b fix-up (SECTIONS-3): a letter at the facade line inside the outline's box (a pointed bay widens it) is a
    cut mark when it stands outside the outline polygon; two labels inside the plan, each by a floor-level triangle, on
    opposite sides of the centre, are no cut."""
    from wenart.sheets import register as RG
    sec = SimpleNamespace(title={"text": "KESİT"})
    cut = RG.cut_line([_plan_with_bay_and_marks((2.0, -0.6), (2.0, 9.6))], sec)
    assert cut is not None and cut["axis"] == "y" and cut["letter"] == "A"
    assert cut["view"] == [1.0, 0.0]
    # two 'WC' labels 1.15 m inside the end walls, on one line across the plan and 0.8 of its extent apart
    inside = RG.cut_line([_plan_with_bay_and_marks((1.15, 6.0), (10.85, 6.0), label="WC")], sec)
    assert inside is None
    # the pure test: each letter outside the polygon or within the beyond band of its boundary
    from shapely.geometry import Polygon
    poly = Polygon([(0, 0), (4, 0), (6, -2), (8, 0), (12, 0), (12, 8), (0, 8)])
    assert RG._outside_both(poly, (2.0, -0.6), (2.0, 9.6), 1, 1.0) is True
    assert RG._outside_both(poly, (1.15, 6.0), (10.85, 6.0), 0, 1.0) is False
    assert RG._outside_both(poly, (0.5, 6.0), (11.5, 6.0), 0, 1.0) is True       # within the band of the end walls
    assert RG._outside_both(poly, (-0.5, 6.0), (10.85, 6.0), 0, 1.0) is False    # one letter inside the plan


# --------------------------------------------------------------------------------------------------------------------
# R22: a copied storey against the section
# --------------------------------------------------------------------------------------------------------------------

def _copied_block():
    """Three storeys of a 10 x 12 m block (y 0-12); L0 copies the typical plan of L1 and L2. The plan draws a stair
    room (y 0-4) with a stair, a window on the facade and a door from the hall (y 4-12)."""
    levels, rooms, walls, furn, ops = [], [], [], [], []
    for k, lid in enumerate(("L0", "L1", "L2")):
        levels.append({"id": lid, "order": k, "elevation": 3.0 * k, "ceiling_height": 2.7, "label": lid,
                       "evidence": [{"file": "x.dxf"}], "typical_of": "L0" if k else None})
        rooms += [_room(f"r_{lid}_stair", lid, _rect(4, 0, 7, 4), "stair"), _room(f"r_{lid}_hall", lid, _rect(0, 4, 10, 12),
                                                                                  "hall")]
        walls += _walls(lid, 0, 0, 10, 12)
        furn.append({"id": f"f_{lid}_stair", "level_id": lid, "type": "stair", "room_id": f"r_{lid}_stair",
                     "footprint": {"center": [5.5, 2.0], "size": [1.2, 3.0], "rotation_deg": 0.0}, "evidence": []})
        ops += [{"id": f"win_{lid}_1", "level_id": lid, "type": "window", "center": [5.5, 0.0], "width": 1.5,
                 "wall_id": f"w_{lid}_001"},
                {"id": f"d_{lid}_1", "level_id": lid, "type": "door", "center": [5.5, 4.0], "width": 1.0,
                 "wall_id": None}]
    slabs = [{"id": f"sl_{lid}", "above_level_id": lid, "below_level_id": None, "outline": _rect(0, 0, 10, 12),
              "openings": [], "variants": []} for lid in ("L0", "L1", "L2")]
    slabs[2]["openings"].append({"id": "sv_L2_001", "kind": "stair_void", "furniture_id": "f_L1_stair",
                                 "polygon": _rect(5, 0.5, 6, 3.5), "source": "derived"})
    slabs[1]["openings"].append({"id": "sv_L1_001", "kind": "stair_void", "furniture_id": "f_L0_stair",
                                 "polygon": _rect(5, 0.5, 6, 3.5), "source": "derived"})
    b = {"levels": levels, "rooms": rooms, "walls": walls, "furniture": furn, "openings": ops, "slabs": slabs}
    return b


def _sheets(l0_gap=True, above_drawn=True, stair_strokes_l0=0, flipped=False, cut=True):
    """The sheets record: L0 inferred from the typical plan of L0-L2; a section along y at x 5.5, 12 m wide, its slab
    bands at 0, 3, 6 and 9 m: the band at L0's floor stops 4 m from the min end (a double-height space) when
    ``l0_gap``; the strokes of a stair over s 0.5-3.5 in the storeys of L1 and L2 and ``stair_strokes_l0`` in L0's."""
    def band(z, cover):
        return {"z": z, "thickness": 0.3, "cover_top": cover, "cover_bottom": cover}
    full = [[0.0, 12.0]]
    stretch = (lambda a, b: [[12.0 - b, 12.0 - a]]) if flipped else (lambda a, b: [[a, b]])
    l0 = stretch(4.0, 12.0) if l0_gap else full
    l1 = full if above_drawn else stretch(4.0, 12.0)
    stairs = {str(k): 6 for k in range(int((12 - 3.5 if flipped else 0.5) / 0.25),
                                       int((12 - 0.5 if flipped else 3.5) / 0.25))}
    few = dict(list(stairs.items())[:stair_strokes_l0]) if stair_strokes_l0 else {}
    ev = {"region_id": "r1", "z_frame": "level_marks", "s_width": 12.0, "bin_m": 0.25,
          "bands": [band(0.0, l0), band(3.0, l1), band(6.0, full), band(9.0, full)],
          "storeys": [{"z_floor": 0.0, "z_ceiling": 2.7, "strokes": few},
                      {"z_floor": 3.0, "z_ceiling": 5.7, "strokes": stairs},
                      {"z_floor": 6.0, "z_ceiling": 8.7, "strokes": stairs}],
          "cut": {"axis": "y", "at": 5.5, "flipped": flipped} if cut else None}
    return {"levels": [{"id": "L0", "order": 0, "typical": {"levels": ["L0", "L1", "L2"], "inferred": ["L0"]}},
                       {"id": "L1", "order": 1}, {"id": "L2", "order": 2}],
            "heights": {"section_evidence": ev}}


@pytest.mark.parametrize("flipped", [False, True])
def test_r22_rooms_over_a_double_height_space_are_not_built_on_the_copy(flipped):
    from wenart.sheets import typical_check as TCK
    b = _copied_block()
    rec = TCK.check(b, _sheets(flipped=flipped))
    ids = {r["id"] for r in b["rooms"]}
    assert "r_L0_stair" not in ids and "r_L1_stair" in ids and "r_L0_hall" in ids
    assert "f_L0_stair" not in {f["id"] for f in b["furniture"]}
    gone = {o["id"] for o in b["openings"]}
    assert "win_L0_1" not in gone and "d_L0_1" not in gone and "win_L1_1" in gone      # facade window and door go
    sl0 = next(s for s in b["slabs"] if s["id"] == "sl_L0")
    assert [o["kind"] for o in sl0["openings"]] == ["void"] and sl0["openings"][0]["rule"] == "typical_vs_section"
    # the stair not built on the copy cuts no opening in the slab above it
    assert not any(o.get("furniture_id") == "f_L0_stair" for s in b["slabs"] for o in s["openings"])
    assert rec["dropped"][0]["room"] == "r_L0_stair"


def _corrections_file(tmp_path, rows):
    import json
    path = tmp_path / "reading_corrections.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_r22_the_section_acts_but_a_users_correction_on_the_storey_vetoes_the_whole_stretch(tmp_path, monkeypatch):
    """Fix-up (SECTIONS-4): R22 acts (``ACT``); a double-height stretch holding anything a correction of the user asserts
    present on that copied storey is left whole as it is (the room, its stair, its openings), listed as a conflict naming
    the correction; a correction of another project, another storey or a brief input vetoes nothing."""
    from wenart.sheets import typical_check as TCK
    assert TCK.ACT is True
    orig = TCK.user_assertions

    def run(rows):
        path = _corrections_file(tmp_path, rows)
        monkeypatch.setattr(TCK, "user_assertions", lambda project, lid, path_=None: orig(project, lid, path))
        b = _copied_block()
        b["project"] = {"id": "pX"}
        warns, conflicts = [], []
        build = SimpleNamespace(building=b, sheets=_sheets(), frame_shift=(0.0, 0.0), warn=warns.append,
                                conflict=lambda *a: conflicts.append(a))
        return b, TCK.apply(build), warns, conflicts

    # no correction: the section wins, every removal carries the section crop's evidence
    b, rec, warns, conflicts = run([])
    assert rec["acted"] is True and [d["room"] for d in rec["dropped"]] == ["r_L0_stair"]
    assert "r_L0_stair" not in {r["id"] for r in b["rooms"]} and not rec.get("vetoed")
    assert rec["dropped"][0]["evidence"]["rule"] == "typical_vs_section"
    # the user asserts the stair on L0 (its place on the stair): nothing of the stretch changes
    row = {"id": "C9", "project": "pX", "status": "accepted", "level": "L0", "place": {"x": 5.5, "y": 2.0},
           "user_words": "the stair is here"}
    b, rec, warns, conflicts = run([row])
    before = _copied_block()
    assert {r["id"] for r in b["rooms"]} == {r["id"] for r in before["rooms"]}
    assert {o["id"] for o in b["openings"]} == {o["id"] for o in before["openings"]}
    assert next(f for f in b["furniture"] if f["id"] == "f_L0_stair").get("build") is not False
    assert rec["dropped"] == [] and rec["stairs"] == []
    assert {c for v in rec["vetoed"] for c in v["corrections"]} == {"C9"}
    assert any("left as it is" in w and "C9" in w for w in warns)
    assert any("C9" in a[2] for a in conflicts)
    # the correction's place in the room, away from its stair: the stair of the kept room stays too (no partial removal)
    b, rec, _w, _c = run([dict(row, place={"x": 4.2, "y": 3.8})])
    assert "r_L0_stair" in {r["id"] for r in b["rooms"]} and rec["stairs"] == []
    assert next(f for f in b["furniture"] if f["id"] == "f_L0_stair").get("build") is not False
    # a correction of another project, another storey, or a brief input: the section acts
    for other in (dict(row, project="pY"), dict(row, level="L1"), dict(row, truth_role="brief_input"),
                  dict(row, status="rejected")):
        b, rec, _w, _c = run([other])
        assert [d["room"] for d in rec["dropped"]] == ["r_L0_stair"], other


def test_r22_user_assertions_read_the_corrections_and_their_elements(tmp_path):
    from wenart.sheets import typical_check as TCK
    rows = [{"id": "C1", "project": "pX", "status": "accepted", "level": "L0", "place": {"x": 1.0, "y": 2.0}},
            {"id": "C2", "project": "pX", "status": "accepted", "level": "L2",
             "truth_action": {"elements": [{"op": "add", "level": "L0", "center": [3.0, 4.0],
                                            "polygon": _rect(2, 3, 4, 5)},
                                           {"op": "remove", "level": "L0", "center": [9.0, 9.0]}]}}]
    got = TCK.user_assertions("pX", "L0", _corrections_file(tmp_path, rows))
    assert [(a["id"], a["points"]) for a in got] == [("C1", [(1.0, 2.0)]), ("C2", [(3.0, 4.0)])]
    assert got[1]["polygons"] == [_rect(2, 3, 4, 5)]
    assert TCK.user_assertions(None, "L0", _corrections_file(tmp_path, rows)) == []


def test_r22_the_frame_stands_on_the_copied_storeys_own_outline():
    """Fix-up (SECTIONS-5): a basement longer than the storeys the section's walls bound does not move the stretch; a
    section whose ends lie more than ``END_TOL_M`` from the storey's facades is not placed."""
    from wenart.sheets import typical_check as TCK
    b = _copied_block()
    b["levels"].insert(0, {"id": "L-1", "order": -1, "elevation": -3.0, "ceiling_height": 2.7, "label": "L-1",
                           "evidence": [{"file": "x.dxf"}]})
    b["walls"] += _walls("L-1", 0, -3.0, 10, 15.0)                           # 6 m longer along the cut
    b["rooms"].append(_room("r_Lm1_hall", "L-1", _rect(0, -3.0, 10, 15.0), "hall"))
    rec = TCK.check(b, _sheets())
    assert [d["room"] for d in rec["dropped"]] == ["r_L0_stair"]
    # the section 1 m wider than the storey: each end 0.5 m off its facade: not checked
    sh = _sheets()
    sh["heights"]["section_evidence"]["s_width"] = 13.2
    b2 = _copied_block()
    rec2 = TCK.check(b2, sh)
    assert rec2["dropped"] == [] and any("cannot be placed" in n for n in rec2["notes"])


def test_r22_a_split_level_is_no_double_height_space():
    """Fix-up (SECTIONS-6): where the section draws the copy's floor at another height over the stretch (its own slab
    lines, a split level or a sunken floor), nothing is removed."""
    from wenart.sheets import typical_check as TCK
    sh = _sheets()
    sh["heights"]["section_evidence"]["bands"][0]["near_slabs"] = [{"s": [0.0, 4.0], "z": -0.45}]
    b = _copied_block()
    rec = TCK.check(b, sh)
    dh = rec["checked"][0]["double_height"]
    assert rec["dropped"] == [] and dh and dh[0]["used"] is False and "split level" in dh[0]["why"]


def test_r22_section_evidence_reads_a_lower_slab_beside_the_band():
    """The section's own lines of a floor 0.45 m under the band (a split level) are the band's ``near_slabs``."""
    from wenart.sheets import heights as HT
    from wenart.sheets import section_evidence as SEV
    ents = []
    for k, (a, b_) in enumerate([((0, -1.5), (0, 9.0)), ((12, -1.5), (12, 9.0)), ((0.25, -1.5), (0.25, 9.0)),
                                 ((11.75, -1.5), (11.75, 9.0)), ((0, -0.3), (7, -0.3)), ((0, 0.0), (7, 0.0)),
                                 ((7, -0.75), (12, -0.75)), ((7, -0.45), (12, -0.45)), ((7, -0.45), (7, 0.0))]):
        ents.append(_line(f"l{k}", a, b_))
    for k, y in enumerate((2.7, 5.7, 8.7)):
        ents += [_line(f"f{k}a", (0, y), (12, y)), _line(f"f{k}b", (0, y + 0.3), (12, y + 0.3))]
    reg = Region(id="r1", file="x.dxf", sheet=_sheet(), box=(-5, -5, 20, 15), geometry_box=(-5, -5, 20, 15), ents=ents,
                 texts=[], metres_per_unit=1.0, transform_to_building=None)
    sec = HT.read_section(reg, 1.0)
    ev = SEV.read(sec, {"_bands": [(sec.bands[0][0], sec.bands[0][1])]}, {"axis": "y", "at": 5.0, "flipped": False})
    near = ev["bands"][0].get("near_slabs") or []
    assert near and min(q["s"][0] for q in near) <= 7.5 and max(q["s"][1] for q in near) >= 11.0


def test_r22_nothing_changes_when_the_section_does_not_say_so_clearly():
    from wenart.sheets import typical_check as TCK
    for kw in ({"l0_gap": False}, {"above_drawn": False}, {"cut": False}):
        b = _copied_block()
        before = copy.deepcopy(b)
        rec = TCK.check(b, _sheets(**kw))
        assert b["rooms"] == before["rooms"] and b["openings"] == before["openings"], kw
        if kw.get("cut") is False:
            assert rec["notes"] and "no cut line" in rec["notes"][0]


def test_r22_a_stair_the_section_does_not_draw_in_the_copys_storey_is_not_built():
    from wenart.sheets import typical_check as TCK
    b = _copied_block()
    rec = TCK.check(b, _sheets(l0_gap=False))
    f0 = next(f for f in b["furniture"] if f["id"] == "f_L0_stair")
    assert f0["build"] is False and rec["stairs"][0]["stair"] == "f_L0_stair"
    assert next(f for f in b["furniture"] if f["id"] == "f_L1_stair").get("build") is not False
    assert not any(o.get("furniture_id") == "f_L0_stair" for s in b["slabs"] for o in s["openings"])
    # the section draws the stair in the copy's storey too: kept
    b2 = _copied_block()
    TCK.check(b2, _sheets(l0_gap=False, stair_strokes_l0=12))
    assert next(f for f in b2["furniture"] if f["id"] == "f_L0_stair").get("build") is not False


# --------------------------------------------------------------------------------------------------------------------
# stair floor openings: from the stair, clipped to the rooms of the level above; a stair that does not stack cuts none
# --------------------------------------------------------------------------------------------------------------------

def test_stair_opening_is_clipped_to_the_rooms_a_stair_arrives_in():
    from wenart.sheets import to_building as TB
    rooms = [_room("r_L1_hall", "L1", _rect(0, 0, 4, 4), "hall"), _room("r_L1_bath", "L1", _rect(4, 0, 6, 4), "bathroom")]
    fit = TB.void_fit(_rect(1, 1, 5, 3), "L1", rooms)
    # round 5b2: the clip takes the closed room with its wall (CLOSED_WALL_M 0.15 m): 1.15 x 2 m
    assert fit["stacks"] is True and fit["clipped"] == ["r_L1_bath"] and abs(fit["clipped_m2"] - 2.3) < 0.05
    from shapely.geometry import Polygon
    assert abs(Polygon(fit["polygon"]).area - 5.7) < 0.05
    # mostly in a bedroom: the stair does not stack with the plan above
    rooms2 = [_room("r_L1_hall", "L1", _rect(0, 0, 2, 4), "hall"), _room("r_L1_bed", "L1", _rect(2, 0, 6, 4), "bedroom")]
    assert TB.void_fit(_rect(1, 1, 5, 3), "L1", rooms2)["stacks"] is False
    # no closed room under it: as before
    assert TB.void_fit(_rect(1, 1, 5, 3), "L1", rooms[:1])["clipped"] == []
    # a stair the plan above draws there (in the bedroom) stacks: its place stays open
    from shapely.geometry import Polygon as _P
    fit3 = TB.void_fit(_rect(1, 1, 5, 3), "L1", rooms2, [_P(_rect(2.0, 0.8, 5.2, 3.2))])
    assert fit3["stacks"] is True and fit3["clipped"] == []


def test_the_build_keeps_a_clipped_opening_and_cuts_none_for_a_stair_that_does_not_stack():
    from wenart.blender import shell as SH
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}, {"id": "L1", "elevation": 3.0,
                                                                           "ceiling_height": 2.7}],
         "walls": _walls("L0", 0, 0, 8, 6) + _walls("L1", 0, 0, 8, 6), "rooms": [], "openings": [],
         "furniture": [{"id": "f_L0_1", "level_id": "L0", "type": "stair",
                        "footprint": {"center": [2.0, 3.0], "size": [1.0, 3.6], "rotation_deg": 90.0}}],
         "slabs": [{"id": "sl_L1", "above_level_id": "L1", "below_level_id": "L0", "z_top": 3.0, "thickness": 0.2,
                    "outline": _rect(0, 0, 8, 6), "openings": [], "variants": [],
                    "stairs_not_stacked": [{"stair": "f_L0_1"}]}]}
    plan = SH.slab_plan(b, b["levels"], 0.2)
    rec = plan["by_level"]["L1"]["under"]
    assert rec["voids"] == [] and "f_L0_1" not in rec["stairs"]
    clipped = _rect(1.5, 1.5, 2.5, 3.0)
    b["slabs"][0].pop("stairs_not_stacked")
    b["slabs"][0]["openings"] = [{"id": "sv_L1_001", "kind": "stair_void", "furniture_id": "f_L0_1",
                                  "polygon": clipped, "source": "derived", "clipped_rooms": ["r_L1_bath"]}]
    rec2 = SH.slab_plan(b, b["levels"], 0.2)["by_level"]["L1"]["under"]
    assert len(rec2["voids"]) == 1 and not any("widened" in a for a in rec2["assumed"])


def test_stair_opening_counts_uncovered_area_as_open_and_keeps_a_closed_room_inside_it_as_a_hole():
    """Fix-up (SLABS-1, SLABS-3): the part of the opening no room covers is open (a stair well); 'does not stack' needs
    closed rooms over more than half of it; a closed room inside the opening is cut round (no hole quietly open)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from wenart.sheets import to_building as TB
    # a 2 m2 bedroom strip over an 8 m2 opening, the rest in no room: the strip is clipped, the well stays open
    fit = TB.void_fit(_rect(1, 1, 5, 3), "L1", [_room("r_L1_bed", "L1", _rect(4, 0, 6, 4), "bedroom")])
    assert fit["stacks"] is True and fit["clipped"] == ["r_L1_bed"] and fit["open_m2"] == pytest.approx(6.0, abs=0.05)
    assert Polygon(fit["polygon"]).area == pytest.approx(5.7, abs=0.05)                 # with the bedroom's wall
    # a 1 m2 WC inside a 24 m2 opening: the opening is the rest, in pieces without holes
    fit2 = TB.void_fit(_rect(0, 0, 6, 4), "L1", [_room("r_L1_wc", "L1", _rect(2, 1.5, 3, 2.5), "wc")])
    polys = [Polygon(q) for q in fit2["polygons"]]
    assert fit2["clipped"] == ["r_L1_wc"] and len(polys) >= 2 and all(not q.interiors for q in polys)
    assert unary_union(polys).area == pytest.approx(24.0 - 1.3 * 1.3, abs=0.1)       # the WC with its walls (round 5b2)
    assert not unary_union(polys).intersects(Polygon(_rect(2.05, 1.55, 2.95, 2.45)))
    # a store near the opening's edge: no piece of the opening round it is lost (its narrow side piece is 0.38 m2)
    fit3 = TB.void_fit(_rect(0, 0, 6, 4), "L1", [_room("r_L1_depo", "L1", _rect(0.05, 0.2, 0.95, 3.8), "storage")])
    u3 = unary_union([Polygon(q) for q in fit3["polygons"]])
    hole3 = Polygon(_rect(0.05, 0.2, 0.95, 3.8)).buffer(0.15, join_style=2).intersection(Polygon(_rect(0, 0, 6, 4)))
    assert fit3["clipped"] == ["r_L1_depo"] and u3.area == pytest.approx(24.0 - hole3.area, abs=0.05)


def test_open_plan_kitchens_generic_rooms_garages_and_stores_close_an_opening_only_where_their_walls_cross_it():
    """Fix-up (SLABS-5): an open-plan kitchen, a generic 'ODA', a garage or a store is a common arrival: it closes the
    opening only where one of its edges (a wall) crosses the flights."""
    from wenart.sheets import to_building as TB
    for rtype, label in (("kitchen", "MUTFAK-SALON"), ("bedroom", "ODA"), ("garage", "GARAJ"), ("storage", "DEPO")):
        whole = [_room("r_L1_x", "L1", _rect(0, 0, 8, 6), rtype, label)]
        fit = TB.void_fit(_rect(1, 1, 5, 3), "L1", whole)
        assert fit["stacks"] is True and fit["closed"] == [], (rtype, label)
        # its wall crosses the flights (the room covers only half the opening): closed there
        half = [_room("r_L1_x", "L1", _rect(3, 0, 8, 6), rtype, label)]
        assert TB.void_fit(_rect(1, 1, 5, 3), "L1", half)["closed"] == ["r_L1_x"], (rtype, label)
    # a closed kitchen (no open-plan word) closes it
    assert TB.void_fit(_rect(1, 1, 5, 3), "L1", [_room("r_L1_k", "L1", _rect(0, 0, 8, 6), "kitchen",
                                                       "MUTFAK")])["stacks"] is False


def _flight_stair(fid="f_L0_1", level="L0", x=1.0, y0=0.5):
    """One straight flight along +y at ``x``, 1.0 m wide, from ``y0`` (17 lines, 0.25 m going: 4 m)."""
    return {"id": fid, "level_id": level, "type": "stair", "room_id": f"r_{level}_hall", "source": "from_documents",
            "footprint": {"center": [x, y0 + 2.0], "size": [1.0, 4.2], "rotation_deg": 0.0}, "build": True,
            "stair": {"flights": [{"start": [x, y0], "end": [x, y0 + 4.0], "width": 1.0, "lines": 17,
                                   "spacing": 0.25}],
                      "direction": [0.0, 1.0], "direction_assumed": False, "turn": "straight", "turn_assumed": False,
                      "void_assumed": True, "riser_m": None, "riser_source": None, "reason": "test"}}


def _slab_case(rooms_l1, furniture=None):
    from shapely.geometry import box
    from wenart.sheets import to_building as TB
    levels = [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.8},
              {"id": "L1", "order": 1, "elevation": 3.0, "ceiling_height": 2.8}]
    unions = {"L0": box(-0.1, -0.1, 8.1, 6.1), "L1": box(-0.1, -0.1, 8.1, 6.1)}
    furn = furniture or [_flight_stair()]
    rooms = [_room("r_L0_hall", "L0", _rect(0, 0, 8, 6), "hall")] + rooms_l1
    warns = []
    slabs = TB.slabs_block({"heights": {}}, levels, unions, furn, 0.2, warns.append, rooms=rooms)
    b = {"levels": levels, "furniture": furn, "slabs": slabs, "rooms": rooms, "openings": [],
         "walls": _walls("L0", -0.1, -0.1, 8.1, 6.1) + _walls("L1", -0.1, -0.1, 8.1, 6.1)}
    return b, warns


def test_slabs_block_blocks_a_stair_that_does_not_stack_and_the_checks_see_it():
    """Fix-up (SLABS-2, integration): a stair under a bedroom of the plan above gets no opening, is blocked (the level
    above cannot be reached by it): the slab lists it, RC17 raises it as critical, M9 judges the stair cut off and the
    build-time fix leaves it open (never 'fixed')."""
    from wenart.blender import stair_access as SA
    from wenart.reading_check import structure as ST
    b, warns = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 4, 6), "bedroom"),
                           _room("r_L1_hall", "L1", _rect(4, 0, 8, 6), "hall")])
    f = b["furniture"][0]
    sl = next(x for x in b["slabs"] if x["id"] == "sl_L1")
    assert f["stair_blocked"]["level_above"] == "L1" and f["stair_blocked"]["closed_rooms"] == ["r_L1_bed"]
    assert sl["openings"] == [] and sl["stairs_not_stacked"][0]["stair"] == "f_L0_1"
    assert any("does not stack" in w for w in warns)
    rc = ST.stairs_blocked(b)
    assert [(x["rule"], x["severity"]) for x in rc] == [("stair_blocked", "critical")]
    assert "cannot be reached" in rc[0]["message"]
    m9 = SA.walk_review(b)
    assert [(x["stair"], x["ok"]) for x in m9["stairs"]] == [("f_L0_1", False)]
    assert "cannot be reached" in SA.cut_off_text(m9["stairs"][0])
    assert [(x["stair"], x["status"]) for x in SA.fix_arrivals(b)["stairs"]] == [("f_L0_1", "open")]
    # Argus's sense (N3): with an entrance on L0, the level above is reached by no stair
    from wenart.audit import sense as AS
    b["openings"] = [{"id": "d_in", "level_id": "L0", "type": "door", "wall_id": "w_L0_001", "width": 0.9,
                      "center": [6.0, -0.1]}]
    b["walls"].append({"id": "w_L1_mid", "level_id": "L1", "start": [4, 0], "end": [4, 6], "thickness": 0.1})
    b["openings"].append({"id": "d_bed", "level_id": "L1", "type": "door", "wall_id": "w_L1_mid", "width": 0.9,
                          "center": [4.0, 5.0]})
    assert ("N3", "critical") in [(x["check"], x["severity"]) for x in AS.audit(b)["findings"]]
    # the plan above draws a hall there: the stair stacks again and the stale block is cleared on a re-read
    b2, _w = _slab_case([_room("r_L1_hall", "L1", _rect(0, 0, 8, 6), "hall")], furniture=b["furniture"])
    assert "stair_blocked" not in b2["furniture"][0]
    assert [o["kind"] for o in next(x for x in b2["slabs"] if x["id"] == "sl_L1")["openings"]] == ["stair_void"]


def test_a_clipped_opening_reports_the_headroom_over_the_flights_left_under_the_slab():
    """Fix-up (SLABS-4): a bathroom over the top of the flight: the opening is clipped and says how much clear height
    the flights under the bathroom keep (under 2.00 m: RC17 stair_headroom)."""
    from shapely.geometry import Polygon
    from wenart.reading_check import structure as ST
    b, warns = _slab_case([_room("r_L1_hall", "L1", _rect(0, 0, 8, 3.6), "hall"),
                           _room("r_L1_bath", "L1", _rect(0, 3.6, 3, 6), "bathroom")])
    sl = next(x for x in b["slabs"] if x["id"] == "sl_L1")
    o = sl["openings"][0]
    assert o["clipped_rooms"] == ["r_L1_bath"] and o["headroom_short"] is True and o["headroom_m"] < 0.5
    assert Polygon(o["polygon"]).bounds[3] <= 3.6 + 1e-6
    assert "clear height" in o["reason"] and any("clear height" in w for w in warns)
    assert [(x["rule"], x["severity"]) for x in ST.stairs_blocked(b)] == [("stair_headroom", "major")]


def test_the_same_stair_offset_on_the_level_above_is_a_registration_finding_and_keeps_the_opening():
    """Fix-up (SLABS-4, real19 L2): the plan above draws the same stair 1.70 m off (its levels registered off): the
    opening over the stair below is kept, a registration finding (RC17 major), never a blocked stair."""
    from wenart.reading_check import structure as ST
    up = _flight_stair("f_L1_1", "L1", x=2.7)
    b, warns = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 2.2, 6), "bedroom"),
                           _room("r_L1_hall", "L1", _rect(2.2, 0, 8, 6), "hall")], furniture=[_flight_stair(), up])
    f = b["furniture"][0]
    sl = next(x for x in b["slabs"] if x["id"] == "sl_L1")
    assert "stair_blocked" not in f
    ops = [o for o in sl["openings"] if o.get("furniture_id") == "f_L0_1"]
    assert ops and ops[0]["registration"]["stair"] == "f_L1_1" and ops[0]["registration"]["offset_m"] == 1.7
    assert any("registered off" in w for w in warns)
    assert ("stair_registration", "major") in [(x["rule"], x["severity"]) for x in ST.stairs_blocked(b)]


# --------------------------------------------------------------------------------------------------------------------
# R07: section roof heights in a rejected frame, slopes in degrees, marks snapped, written pitch vs drawn heights
# --------------------------------------------------------------------------------------------------------------------

def test_r07e_roof_heights_go_with_rejected_storey_heights():
    from wenart.sheets import heights as HT
    out = {"roof": {"eaves_z": {"value": 13.62, "method": "vector"}, "ridge_z": {"value": 15.74, "method": "vector"},
                    "knee_wall": None, "overhang": {"value": 2.9, "method": "vector"},
                    "pitches_deg": [{"value": 6.4, "method": "vector"}], "profile": [[0, 13.6], [5, 15.7]]}}
    line = HT.reject_roof(out, "the section's heights are no storeys (L-1 ceiling 14.05 m)")
    r = out["roof"]
    assert line and r["eaves_z"]["value"] is None and r["eaves_z"]["method"] == "assumed"
    assert r["ridge_z"]["value"] is None and r["overhang"]["value"] is None and r["profile"] == []
    assert r["pitches_deg"][0]["value"] == 6.4 and r["rejected"]["eaves_z"] == 13.62
    assert HT.reject_roof({"roof": {"eaves_z": None, "ridge_z": None, "profile": []}}, "x") is None


@pytest.mark.parametrize("text,roof,pct,unit", [
    ("EĞİM 30°", False, 57.735, "degrees"), ("EĞİM 30 DERECE", False, 57.735, "degrees"), ("30°", True, 57.735, "degrees"),
    ("EĞİM 30", False, 30.0, "percent"), ("EĞİM:35", False, 35.0, "percent"), ("%30 EĞİM", False, 30.0, "percent"),
    # fix-up (SECTIONS-7): a bare number is per cent over its whole range: 9.9 is flatter than 10, never 17 %
    ("EĞİM 7", False, 7.0, "percent"), ("EĞİM 9.9", True, 9.9, "percent"), ("EĞİM 10", True, 10.0, "percent"),
    ("RAMP SLOPE 8", False, 8.0, "percent")])
def test_r07f_written_slopes_in_degrees_and_bare_numbers(text, roof, pct, unit):
    from wenart.sheets import titles as T
    rd = T.slope_reading(text, roof)
    assert rd is not None and abs(rd["pct"] - pct) < 0.01 and rd["unit"] == unit
    assert abs(T.slope_pct(text, roof) - pct) < 0.01


def test_r07f_no_slope_from_a_bare_angle_off_a_roof_plan_or_a_length():
    from wenart.sheets import titles as T
    assert T.slope_pct("30°", roof=False) is None and T.slope_pct("EĞİM 30 cm", roof=True) is None
    assert T.slope_pct("EĞİM 2", roof=True) is None and T.slope_reading("EĞİM 2 m") is None
    # fix-up (SECTIONS-7): every length word, and a plan's 45 or 90 degree angle, is no slope
    for text in ("EĞİM 30 MT", "EĞİM 30 METRE", "EĞİM 30 mt", "SLOPE 12 METERS", "EĞİM 12 M2", "EĞİM 30 ADET"):
        assert T.slope_reading(text, roof=True) is None, text
    assert T.slope_reading("45°", roof=True) is None and T.slope_reading("90°", roof=True) is None
    assert T.slope_reading("EĞİM 45°", roof=True)["deg"] == 45.0          # a slope word says it is a pitch
    # monotonic: a larger bare number is never a flatter roof
    vals = [T.slope_pct(f"EĞİM {v}") for v in (5, 7, 9.5, 9.99, 10, 12, 30, 60)]
    assert vals == sorted(vals)


def test_r07f_a_bare_angle_votes_only_inside_the_eaves_loop_and_never_on_a_dimension_layer():
    """Fix-up (SECTIONS-7): two '45°' angles at the corners of a roof plan (or any bare angle on a dimension layer) never
    outvote its two '%30' slope texts."""
    from wenart.sheets import exterior as EX
    from wenart.sheets import titles as T

    def plan(texts, layer=None):
        ents = [_line("h1", (0, 0), (4, 4)), _line("h2", (20, 0), (16, 4)), _line("h3", (0, 12), (4, 8)),
                _line("h4", (20, 12), (16, 8))]
        txts = []
        for k, (t, x, y) in enumerate(texts):
            tx = _txt(f"s{k}", t, x, y)
            if layer and "°" in t:
                tx.layer = layer
            txts.append(tx)
        return Region(id="r4", file="x.dxf", sheet=_sheet(), box=(0, -1, 20, 12), geometry_box=(0, -1, 20, 12),
                      ents=ents, texts=txts, metres_per_unit=1.0, features={"hip_lines": 4}, cls="roof_plan",
                      use="exterior")
    corners = [("45°", 0.5, 0.5), ("45°", 19.5, 11.5)]
    hip = EX.roof_from_roof_plan([plan([("%30 EĞİM", 3, 6), ("%30 EĞİM", 17, 6)] + corners)])
    assert hip is not None and hip["slope_pct"] == 30.0
    # a bare 35 degree angle on a dimension layer: listed, not counted
    dims = [("35°", 0.5, 0.5), ("35°", 19.5, 11.5), ("35°", 10, 6)]
    hip2 = EX.roof_from_roof_plan([plan([("%30 EĞİM", 3, 6), ("%30 EĞİM", 17, 6)] + dims, layer="OLCU")])
    assert hip2 is not None and hip2["slope_pct"] == 30.0 and "dimension layer" in hip2["note"]
    assert T.slope_reading("35°", roof=True)["form"] == "bare angle"


def _section(marks):
    from wenart.sheets.heights import SectionGeometry
    reg = SimpleNamespace(id="r5", file="x.dxf")
    g = SectionGeometry(region=reg, mpu=1.0, walls=(0.0, 10.0), wall_ids=("wl", "wr"), wall_inner=(0.2, 9.8),
                        bands=[(-0.2, 0.0, "b0", "b0t"), (2.8, 3.0, "b1", "b1t")],
                        profile=[(-0.5, 5.70), (5.0, 7.30), (10.5, 5.70)], profile_ids=["p1", "p2"])
    for k, (txt, val, y) in enumerate(marks):
        g.marks.append((SimpleNamespace(id=f"m{k}", text=txt), val, (11.0, y), "line",
                        {"value": val, "relative": True, "absolute": None}))
    return g


def test_r07d_eaves_and_ridge_snap_to_the_sections_own_printed_marks():
    from wenart.sheets import heights as HT
    levels = [{"id": "L0", "order": 0, "kind": "floor"}, {"id": "L1", "order": 1, "kind": "floor"}]
    g = _section([("±0.00", 0.0, 0.0), ("+5.80", 5.80, 5.75), ("+7.50", 7.50, 7.45)])
    out, _w = HT.heights(g, levels, None, {}, "x.dxf", lambda *a, **k: "c1", None)
    assert out["roof"]["eaves_z"]["value"] == pytest.approx(5.80) and "snapped" in out["roof"]["eaves_z"]["note"]
    assert out["roof"]["ridge_z"]["value"] == pytest.approx(7.30)        # +7.50 is 0.20 m off: not snapped
    g2 = _section([("±0.00", 0.0, 0.0), ("+7.40", 7.40, 7.35)])
    out2, _w = HT.heights(g2, levels, None, {}, "x.dxf", lambda *a, **k: "c1", None)
    assert out2["roof"]["ridge_z"]["value"] == pytest.approx(7.40)


def _roof_building(top_ceiling=2.7, top_kind="floor"):
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "kind": "floor"},
                    {"id": "L1", "elevation": 3.0, "ceiling_height": top_ceiling, "kind": top_kind}],
         "walls": _walls("L0", 0, 0, 20, 10) + _walls("L1", 0, 0, 20, 10), "openings": [], "rooms": [],
         "furniture": []}
    return b


def _roof(eaves, ridge, pct):
    ev = [{"rule": "roof_slope_text", "region_id": "r4"}]
    return {"type": "gable", "over_level_id": "L1", "outline": _rect(-0.5, -0.5, 20.5, 10.5),
            "eaves_height": {"value": eaves, "method": "vector", "evidence": [{"region_id": "r5"}]},
            "ridge_height": {"value": ridge, "method": "vector", "evidence": [{"region_id": "r4"}]},
            "pitches_deg": [{"value": math.degrees(math.atan(pct / 100.0)), "method": "derived", "evidence": ev}],
            "ridge_lines": [[[-0.5, 5.0], [20.5, 5.0]]]}


def _roof_drawn(eaves, ridge, pct, profile=None, plan_ridge=False, outline=None):
    """``_roof`` with the section's own profile (cut across the ridge), the ridge height from the roof plan's mark, or
    another outline."""
    r = _roof(eaves, ridge, pct)
    if profile:
        r["profile"] = {"region_id": "r5", "cut_axis": "y", "points": profile, "method": "vector"}
    if plan_ridge:
        r["ridge_height"]["evidence"] = [{"rule": "roof_plan_mark", "region_id": "r4"}]
    if outline:
        r["outline"] = outline
    return r


L_OUTLINE = [[-0.5, -0.5], [20.5, -0.5], [20.5, 10.5], [10, 10.5], [10, 4], [-0.5, 4]]


def test_r07g_drawn_heights_win_when_their_pitch_is_plausible():
    from wenart.blender import roof as RF
    b = _roof_building()
    d = RF.derive(_roof(5.8, 7.8, 60.0), b)          # drawn 20.8 deg, written 31 deg: the drawn heights win
    assert d["eaves_z"] == pytest.approx(5.8) and d["ridge_z"] == pytest.approx(7.8, abs=0.01)
    assert any("drawn heights win" in w for w in d["warnings"])
    # fix-up (SECTIONS-2) and round 5c-A (A3 a, UL561): an L outline is built as one roof per part, so the roof's span is
    # the builder's own (the wing's 5.5 m half width across the drawn ridge line at y 5): the written pitch is judged
    # against the drawn heights there and the drawn heights win (20.0 degrees); before, the L was one roof over its
    # rectangle and the span unknown
    dl = RF.derive(_roof_drawn(5.8, 7.8, 60.0, outline=L_OUTLINE), b)
    assert any("drawn heights win" in w for w in dl["warnings"]) and dl.get("parts")
    assert dl["pitches"][0] == pytest.approx(math.degrees(math.atan(2.0 / 5.5)), abs=0.01)
    assert dl["ridge_z"] == pytest.approx(7.8, abs=0.01)
    # ... with the section's profile registered to the plan or not: the section's roof part never gives the span (round
    # 5b5, D2); the builder's parts do (round 5c-A): the drawn heights win the same way, never the section's half width
    rp = _confident(_roof_drawn(5.8, 7.8, 60.0, profile=[[0, 5.8], [5.5, 7.8], [11, 5.8]], outline=L_OUTLINE))
    rp["profile"]["cut"] = {"at": 15.0, "flipped": False}
    for dp in (RF.derive(rp, b), RF.derive(dict(rp, profile={k: v for k, v in rp["profile"].items() if k != "cut"}), b)):
        assert any("drawn heights win" in w for w in dp["warnings"])
        assert dp["ridge_z"] == pytest.approx(7.8, abs=0.01)


def _confident(r):
    """The roof record with the confidence real readings write (drawn 1.0, the roof plan's mark 0.9)."""
    r["eaves_height"]["confidence"] = 1.0
    r["ridge_height"]["confidence"] = 0.9 if any(e.get("rule") == "roof_plan_mark"
                                                 for e in r["ridge_height"]["evidence"]) else 1.0
    return r


def test_r07g_eaves_rafters_that_agree_with_the_text_and_a_peak_that_does_not_say_one_roof_over_several():
    """Round 5b2 (ROOFSEC2-2, real15): the section's eaves-side rafters on both sides draw the written pitch, but its
    peak over its own run does not: one roof over several drawn roofs; the one roof built keeps the drawn eaves and
    ridge, and the listing names the values built (after the section fit)."""
    from wenart.blender import roof as RF
    b = _roof_building()
    prof = [[-0.5, 5.8], [2.5, 6.7], [5.0, 6.95], [7.5, 6.7], [10.5, 5.8]]     # 16.7 degree rafters at both eaves
    d = RF.derive(_confident(_roof_drawn(5.8, 6.95, 30.0, profile=prof)), b)
    assert d["eaves_z"] == pytest.approx(5.8) and d["ridge_z"] == pytest.approx(6.95, abs=0.01)
    lst = [w for w in d["warnings"] if "one roof over several drawn roofs" in w]
    assert len(lst) == 1 and "eaves-side rafters draw 16.7, 16.7" in lst[0] and "ridge 6.950 m" in lst[0]
    assert any(a.get("value") == "multi_part_roof" for a in d["assumed"])


def test_r07g_a_roof_plan_mark_the_section_contradicts_is_an_open_point_never_a_build_change():
    """Round 5b2 (ROOFSEC2-1), round 5b4 (predict and compare), round 5b5 (the coordinator: "A section that disagrees
    with the plan's ridge mark never changes the built roof. The roof keeps the drawn mark and the drawn eaves"): the
    section registered to the plan fits the written pitch from the drawn eaves cut along its line, not the roof plan's
    ridge mark: listed as an open point with both values and what failed. The 9.20 mark is built (the drawn heights
    win); the 6.40 mark falls to the independent storey rule (its eaves would sit under the full storey's ceiling). Not
    registered, the section never calls the mark wrong (listed)."""
    from wenart.blender import roof as RF
    b = _roof_building()
    prof = [[-0.5, 5.8], [5.0, 7.45], [10.5, 5.8]]                             # 16.7 degrees, one-to-one
    for mark, ridge, pitch in ((6.40, 7.45, 16.7), (9.20, 9.20, 31.72)):      # a lower roof's ridge, a chimney top
        r = _confident(_roof_drawn(5.8, mark, 30.0, profile=prof, plan_ridge=True))
        r["profile"]["cut"] = {"at": 10.0, "flipped": False}
        d = RF.derive(r, b)
        assert d["ridge_z"] == pytest.approx(ridge, abs=0.01) and d["pitches"][0] == pytest.approx(pitch, abs=0.1)
        assert d["eaves_z"] == pytest.approx(5.8)
        opened = [w for w in d["warnings"] if w.startswith(f"open point: the roof plan's ridge mark {mark:.3f} m against "
                                                            f"the drawn section's peak 7.450 m")]
        assert len(opened) == 1 and "fits the written pitch 16.7 degrees" in opened[0]
        assert "the section changes nothing" in opened[0] and "the mark is the wrong reading" not in opened[0]
        assert any(a.get("value") == "ridge_mark_open" for a in d["assumed"])
        assert (mark == 6.40) == any("full storey" in w for w in d["warnings"])
        assert not any("one roof over several" in w for w in d["warnings"])
    r = _confident(_roof_drawn(5.8, 9.20, 30.0, profile=prof, plan_ridge=True))
    d = RF.derive(r, b)
    assert d["ridge_z"] == pytest.approx(9.20, abs=0.01) and not any("wrong reading" in w for w in d["warnings"])
    assert any("not registered to the plan" in n for n in d["notes"])


def test_r07g_a_profile_that_is_no_roof_surface_gives_no_span_and_a_dormer_never_votes():
    """Round 5b2 (ROOFSEC2-2, real06): a profile that drops on its way up (trusses, trims, a lower roof drawn with it)
    gives no span: the written pitch is not judged (a note), no listing; a dormer's segment that matches the text does
    not vote (only the eaves-side rafters do)."""
    from wenart.blender import roof as RF
    b = _roof_building()
    dip = [[-0.5, 5.8], [3.0, 6.9], [3.1, 6.2], [5.0, 7.55], [10.5, 5.8]]      # drops 0.7 m on the way up
    d = RF.derive(_confident(_roof_drawn(5.8, 7.55, 33.0, profile=dip)), b)
    assert not any("(R07 g)" in w and ("several" in w or "conflict" in w) for w in d["warnings"])
    assert any("its drawn profile is not one roof surface" in n for n in d["notes"])
    # a profile that draws several roofs (real15): its eaves rafters draw the text and the roof plan's ridge mark and
    # the section's ridge agree, while the one roof built would need 6 degrees: one roof over several drawn roofs
    several = [[-0.5, 5.8], [2.5, 6.7], [3.0, 6.75], [4.0, 6.2], [5.0, 7.05], [7.5, 6.7], [10.5, 5.8]]
    r15 = _confident(_roof_drawn(5.8, 6.4, 30.0, profile=several, plan_ridge=True))
    r15["ridge_height"]["value"] = 6.95
    d3 = RF.derive(r15, b)
    assert d3["ridge_z"] == pytest.approx(6.95, abs=0.01) and d3["eaves_z"] == pytest.approx(5.8)
    assert any("one roof over several drawn roofs" in w and "ridge 6.950 m" in w for w in d3["warnings"])
    dormer = [[-0.5, 5.8], [1.5, 6.955], [1.5, 7.555], [3.5, 7.955], [3.5, 8.109], [5.0, 8.975], [10.5, 5.8]]
    d2 = RF.derive(_confident(_roof_drawn(5.8, 8.975, 20.0, profile=dormer)), b)   # its 2 m dormer is 11.3 degrees
    assert not any("one roof over several" in w for w in d2["warnings"])
    assert RF.drawn_roof_evidence(_roof_drawn(5.8, 8.975, 20.0, profile=dormer))["rafters"] == [30.01, 30.0]


def test_r07g_a_ridge_mark_that_cannot_stand_with_the_full_storeys_eaves_is_the_wrong_reading():
    from wenart.blender import roof as RF
    b = _roof_building()
    d = RF.derive(_roof(5.8, 6.4, 30.0), b)          # drawn 5.9 deg (< 10 for tiles); 30 % with the ridge: eaves 4.7
    assert d["eaves_z"] == pytest.approx(5.8)
    assert d["pitches"][0] == pytest.approx(16.7, abs=0.1) and d["ridge_z"] > 6.4 + 0.5
    assert any("wrong reading" in w for w in d["warnings"])
    # fix-up (SECTIONS-1, real15): the roof plan's ridge mark and the section's ridge agree: the ridge is right, the one
    # roof's span is the wrong reading: the drawn eaves and ridge are kept, listed, never a conflict on the ridge
    prof = [[0, 5.8], [5.5, 6.4], [11, 5.8]]
    d2 = RF.derive(_confident(_roof_drawn(5.8, 6.4, 30.0, profile=prof, plan_ridge=True)), b)
    assert d2["eaves_z"] == pytest.approx(5.8) and d2["ridge_z"] == pytest.approx(6.4, abs=0.01)
    assert any("one roof over several drawn roofs" in w and "agree" in w for w in d2["warnings"])
    assert not any("wrong reading (another roof part" in w for w in d2["warnings"])
    assert any(a.get("value") == "multi_part_roof" for a in d2["assumed"])


def test_r07g_the_written_pitch_wins_with_the_drawn_ridge_when_the_eaves_may_come_down():
    from wenart.blender import roof as RF
    b = _roof_building(top_kind="attic")
    d = RF.derive(_roof(4.2, 4.7, 30.0), b)          # an attic: the eaves may stand low
    assert d["ridge_z"] == pytest.approx(4.7, abs=0.02) and d["pitches"][0] == pytest.approx(16.7, abs=0.1)
    assert d["eaves_z"] < 4.2 and any("written pitch wins" in w for w in d["warnings"])


# --------------------------------------------------------------------------------------------------------------------
# steps at a door between floors of different height
# --------------------------------------------------------------------------------------------------------------------

def _two_rooms(rise: float, low_type="garage", width=0.8, low_depth=4.0):
    b = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}],
         "rooms": [_room("r_low", "L0", _rect(0, 0, 4, low_depth), low_type),
                   _room("r_high", "L0", _rect(0, low_depth + 0.2, 4, low_depth + 4.2), "hall")],
         "walls": [{"id": "w_mid", "level_id": "L0", "start": [0, low_depth + 0.1], "end": [4, low_depth + 0.1],
                    "thickness": 0.2}],
         "openings": [{"id": "d_1", "level_id": "L0", "type": "door", "wall_id": "w_mid", "width": width,
                       "center": [2.0, low_depth + 0.1]}]}
    b["rooms"][0]["floor_offset_m"] = -rise
    steps = [{"opening_id": "d_1", "rise": rise, "low_room": "r_low", "risers": 2, "riser": rise / 2}]
    return b, steps


def _outward_faces(verts, faces) -> list:
    """For each face of a closed convex mesh: does its winding (Newell normal) point away from the mesh's centre?"""
    cx = sum(v[0] for v in verts) / len(verts)
    cy = sum(v[1] for v in verts) / len(verts)
    cz = sum(v[2] for v in verts) / len(verts)
    out = []
    for f in faces:
        n = [0.0, 0.0, 0.0]
        for i in range(len(f)):
            a, c = verts[f[i]], verts[f[(i + 1) % len(f)]]
            n[0] += (a[1] - c[1]) * (a[2] + c[2])
            n[1] += (a[2] - c[2]) * (a[0] + c[0])
            n[2] += (a[0] - c[0]) * (a[1] + c[1])
        fc = [sum(verts[k][j] for k in f) / len(f) for j in range(3)]
        out.append(n[0] * (fc[0] - cx) + n[1] * (fc[1] - cy) + n[2] * (fc[2] - cz) > 0)
    return out


def test_steps_are_built_in_the_lower_room_and_a_garage_vehicle_door_gets_a_ramp():
    from shapely.geometry import Polygon
    from wenart.blender import shell as SH
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    b, steps = _two_rooms(0.35)
    res = DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
    o = b["openings"][0]
    st = o["steps"]
    assert res["built"] and st["kind"] == "steps" and st["risers"] == 2 and st["room_id"] == "r_low"
    assert "blocks" not in st and st["side"] == -1.0 and st["wall_id"] == "w_mid"      # relative to the door
    blocks = DS.plan_blocks(o)
    assert len(blocks) == 1 and blocks[0]["z1"] == pytest.approx(-0.175) and blocks[0]["z0"] == pytest.approx(-0.35)
    assert all(q[1] <= 4.0 + 1e-6 for q in blocks[0]["polygon"])                # in front of the door, low side
    assert Polygon(blocks[0]["polygon"]).area == pytest.approx(0.8 * st["tread"], abs=1e-6)
    verts, faces = SH.door_step_blocks(o)
    assert len(verts) == 8 and len(faces) >= 6 and all(_outward_faces(verts, faces))
    # a garage's vehicle door: a ramp 0.25 / 0.12 m long, inside the garage, its faces wound outwards (STEPS-5) with
    # the garage on either side of the wall
    for low_depth, flip in ((6.0, False), (6.0, True)):
        b2, steps2 = _two_rooms(0.25, width=2.4, low_depth=low_depth)
        if flip:                                       # the wall drawn the other way round
            w = b2["walls"][0]
            w["start"], w["end"] = w["end"], w["start"]
        DS.place(b2, steps2, dict(RU.BUILTIN_PARAMS))
        o2 = b2["openings"][0]
        assert o2["steps"]["kind"] == "ramp" and o2["steps"]["run"] == pytest.approx(0.25 / 0.12, abs=1e-3)
        ramp = DS.plan_blocks(o2)
        assert len(ramp) == 1 and all(q[1] <= low_depth + 1e-6 for q in ramp[0]["polygon"])
        v2, f2 = SH.door_step_blocks(o2)
        assert v2 and all(_outward_faces(v2, f2)), flip
    # STEPS-6: one garage predicate (levels.model.is_garage_door): a 2.1 m garage door lets no car pass: steps
    from wenart.ingest.twins import GARAGE_DOOR_MIN_M
    b3, steps3 = _two_rooms(0.25, width=GARAGE_DOOR_MIN_M - 0.1, low_depth=6.0)
    DS.place(b3, steps3, dict(RU.BUILTIN_PARAMS))
    assert b3["openings"][0]["steps"]["kind"] == "steps"


def test_steps_follow_their_door_and_never_outlive_a_reinference():
    """Fix-up (STEPS-1, STEPS-2, GENERAL-4): the plan is relative to the door: a door moved along its wall carries its
    steps; a door moved to another wall loses them; a re-inference where the floors became flush leaves none behind."""
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    b, steps = _two_rooms(0.35)
    DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
    o = b["openings"][0]
    xs = [q[0] for q in DS.plan_blocks(o)[0]["polygon"]]
    assert min(xs) == pytest.approx(1.6) and max(xs) == pytest.approx(2.4)
    o["center"] = [3.0, 4.1]                            # a later stage moves the door 1 m along its wall
    xs2 = [q[0] for q in DS.plan_blocks(o)[0]["polygon"]]
    assert min(xs2) == pytest.approx(2.6) and max(xs2) == pytest.approx(3.4)
    o["wall_id"] = "w_other"                            # ... or onto another wall: no blocks there
    assert DS.plan_blocks(o) == []
    o["wall_id"] = "w_mid"
    DS.place(b, [], dict(RU.BUILTIN_PARAMS))           # the floors flush now: no inner step record
    assert "steps" not in b["openings"][0]


def test_a_rerun_of_infer_levels_plans_the_steps_again_and_leaves_none_behind():
    """Integration (GENERAL-4): the level model plans a door's steps (the hall 0.35 m lower); a second run where the
    floors are flush (the hall's mark gone) leaves no step plan on any opening."""
    from tests import _levels_fixture  # noqa: F401 - the fixture module the helper below imports
    from tests.test_audit_round2_20261126 import _two_storeys
    from wenart.levels import model as M
    b = M.infer_levels(_two_storeys([("r_living", 0.5), ("r_bed", 0.5), ("r_hall", 0.15)],
                                    [("r_living", 3.5), ("r_bed", 3.5), ("r_hall", 3.5)]))
    assert [(o["id"], o["steps"]["room_id"]) for o in b["openings"] if o.get("steps")] == [("d_inner", "r_hall")]
    b["level_marks"] = [m for m in b["level_marks"] if m.get("room_id") != "r_hall"]
    b = M.infer_levels(b)
    assert b["level_inference"]["inner_steps"] == [] and not any(o.get("steps") for o in b["openings"])


def test_steps_that_do_not_fit_are_a_finding_not_a_build():
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    b, steps = _two_rooms(0.90, low_type="hall", low_depth=0.6)
    res = DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
    assert res["unbuilt"] and b["openings"][0].get("steps") is None and steps[0]["placed"] is None
    assert "does not fit" in steps[0]["reason"]


def _corridor_case(with_wc=True, with_stair=True, width=1.0):
    """A corridor ``width`` wide (floor -0.50) under a room door on its north wall; a WC door on its south wall opposite,
    a stair at its west end."""
    b = {"levels": [{"id": "L0", "elevation": 0.0}],
         "rooms": [dict(_room("r_cor", "L0", _rect(0, 0, 6, width), "hall"), floor_offset_m=-0.5),
                   _room("r_room", "L0", _rect(0, width + 0.2, 6, 5), "living")],
         "walls": [{"id": "w_n", "level_id": "L0", "start": [0, width + 0.1], "end": [6, width + 0.1], "thickness": 0.2},
                   {"id": "w_s", "level_id": "L0", "start": [0, -0.1], "end": [6, -0.1], "thickness": 0.2}],
         "openings": [{"id": "d_room", "level_id": "L0", "type": "door", "wall_id": "w_n", "width": 0.9,
                       "center": [1.2, width + 0.1]}],
         "furniture": []}
    if with_wc:
        b["openings"].append({"id": "d_wc", "level_id": "L0", "type": "door", "wall_id": "w_s", "width": 0.8,
                              "center": [1.2, -0.1]})
    if with_stair:
        b["furniture"].append({"id": "f_stair", "level_id": "L0", "type": "stair",
                               "footprint": {"center": [1.2, width / 2], "size": [0.9, 0.5], "rotation_deg": 0}})
    return b


def test_steps_never_block_another_door_a_stair_or_the_walkway():
    """Fix-up (STEPS-3): the flight is an obstacle check: on another door's approach, on a stair, or leaving less than a
    walkway beside it, it is not built (a finding naming what it would block)."""
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    for kw, word in (({"with_stair": False}, "approach of d_wc"), ({"with_wc": False}, "the stair f_stair")):
        b = _corridor_case(**kw)
        steps = [{"opening_id": "d_room", "rise": 0.5, "low_room": "r_cor"}]
        res = DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
        assert res["unbuilt"] and not res["built"] and word in steps[0]["reason"], kw
        assert "steps" not in b["openings"][0]
    # nothing in the way in a wide hall: built
    b = _corridor_case(with_wc=False, with_stair=False, width=3.0)
    steps = [{"opening_id": "d_room", "rise": 0.5, "low_room": "r_cor"}]
    assert DS.place(b, steps, dict(RU.BUILTIN_PARAMS))["built"]


def test_drawn_short_steps_at_the_door_are_its_steps_and_outdoor_steps_use_outdoor_risers():
    """Fix-up (STEPS-4, STEPS-6): a short run of steps the plan draws at the door is its steps (no inferred blocks);
    a storey's stair beside the door is not; a lower outdoor room (a balcony) takes the outdoor riser."""
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    b, steps = _two_rooms(0.34, low_type="living")
    b["furniture"] = [{"id": "f_L0_steps", "level_id": "L0", "type": "stair", "stair": {"short_steps": 2},
                       "footprint": {"center": [2.0, 3.7], "size": [1.2, 0.6], "rotation_deg": 0.0}}]
    res = DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
    st = b["openings"][0]["steps"]
    assert res["built"] and st["source"] == "drawn" and st["piece"] == "f_L0_steps" and DS.plan_blocks(b["openings"][0]) == []
    assert steps[0]["kind"] == "drawn"
    # a storey's stair (17 steps) by the door is no door step: the steps are inferred (they do not overlap it)
    b3, steps3 = _two_rooms(0.34, low_type="living")
    b3["furniture"] = [{"id": "f_L0_st", "level_id": "L0", "type": "stair",
                        "stair": {"flights": [{"start": [0.5, 0.5], "end": [0.5, 3.5], "width": 0.9, "lines": 17}]},
                        "footprint": {"center": [0.5, 2.0], "size": [0.9, 3.0], "rotation_deg": 0.0}}]
    DS.place(b3, steps3, dict(RU.BUILTIN_PARAMS))
    assert b3["openings"][0]["steps"]["source"] == "inferred"
    params = dict(RU.BUILTIN_PARAMS)
    b4, steps4 = _two_rooms(0.36, low_type="balcony")
    DS.place(b4, steps4, params)
    b5, steps5 = _two_rooms(0.36, low_type="living")
    DS.place(b5, steps5, params)
    r_out, r_in = b4["openings"][0]["steps"]["riser"], b5["openings"][0]["steps"]["riser"]
    assert r_out <= float(params["riser_max_outdoor"]) + 1e-9 and r_in <= float(params["riser_max_indoor"]) + 1e-9
    assert (b4["openings"][0]["steps"]["risers"], b5["openings"][0]["steps"]["risers"]) == (3, 2)


# --------------------------------------------------------------------------------------------------------------------
# an upper outdoor space past the walls under it
# --------------------------------------------------------------------------------------------------------------------

def _upper_case(roof=True):
    """Two storeys: L0 10 x 10 m, L1 10 x 6 m (y 0-6); the levels by id, their outlines (outer faces)."""
    b = {"levels": [{"id": "L0", "elevation": 0.0}, {"id": "L1", "elevation": 3.0}],
         "walls": _walls("L0", 0, 0, 10, 10) + _walls("L1", 0, 0, 10, 6), "furniture": [], "rooms": [],
         "roof": {"type": "hip", "outline": _rect(-0.5, -0.5, 10.5, 10.5)} if roof else None, "site": {}}
    levels = {lv["id"]: lv for lv in b["levels"]}
    outlines = {"L0": _rect(-0.1, -0.1, 10.1, 10.1), "L1": _rect(-0.1, -0.1, 10.1, 6.1)}
    return b, levels, outlines


def test_upper_reach_one_rule_one_reference_one_threshold_and_a_round_join():
    """Fix-up (UPS-1/-3, GENERAL-1/-2/-8/-9; round 5b's upper support folded into R16's ``outdoor_checks``): an upper
    space is judged against the storey directly under it; an inferred rectangle is cut to 2.0 m beyond its walls with a
    round join (no corner 2.83 m out; a second check finds nothing to do); a written area never exempts it."""
    from shapely.geometry import Point, Polygon
    from wenart.ingest import outdoor_checks as OC
    b, levels, outlines = _upper_case(roof=False)
    area = {"id": "sa_L1_teras", "label": "TERAS", "anchor": [-1.0, 8.0]}
    rect = _rect(-4, 6.1, 10, 12)
    up = OC.upper_reach(b, area, "L1", levels, "L0", "rectangle in the inner corner", rect, outlines, [])
    assert up["action"] == "clipped" and up["below"] == "L0" and up["reach_m"] == pytest.approx(4.34, abs=0.01)
    under = Polygon(outlines["L0"])
    assert max(under.distance(Point(q)) for q in up["polygon"]) <= OC.UPPER_REACH_M + 0.01
    again = OC.upper_reach(b, area, "L1", levels, "L0", "rectangle in the inner corner", up["polygon"], outlines, [])
    assert again["action"] is None                              # the same geometry for the trigger and the clip
    # 5a's helper gives the same geometry (one geometry)
    poly2, why2 = OC.clip_upper(rect, "L1", levels, outlines, "L0")
    assert why2 and Polygon(poly2).symmetric_difference(Polygon(up["polygon"])).area < 0.01
    # the stated area sized the rectangle: still cut (it confirms the size, it never exempts)
    area_w = dict(area, label_raw="TERAS A:82.60m²")
    assert OC.upper_reach(b, area_w, "L1", levels, "L0", "rectangle against the facade (scaled to the stated area)",
                          rect, outlines, [])["action"] == "clipped"


def test_upper_reach_never_judges_a_ground_floor_space_and_keeps_what_is_drawn_supported_or_labelled():
    """Fix-up (GENERAL-1, GENERAL-2, 5a's R16 contract): a ground-floor terrace over a basement stands on the ground; a
    drawn outline is kept and listed; walls or columns under the part make it supported; a labelled rectangle with no
    part within the reach is kept as read (listed); only a purely inferred space is refused."""
    from wenart.ingest import outdoor_checks as OC
    b, levels, outlines = _upper_case(roof=False)
    levels["L-1"] = {"id": "L-1", "elevation": -3.0}
    outlines["L-1"] = _rect(-0.1, -0.1, 10.1, 6.1)
    far = _rect(-6, 0, -0.1, 10)
    area = {"id": "sa_L0_teras", "label": "TERAS", "anchor": [-3.0, 5.0]}
    assert OC.upper_reach(b, area, "L0", levels, "L0", "rectangle against the facade", far, outlines,
                          [])["action"] is None
    up_area = {"id": "sa_L1_teras", "label": "TERAS", "anchor": [-1.0, 8.0]}
    rect = _rect(-4, 6.1, 10, 12)
    kept = OC.upper_reach(b, up_area, "L1", levels, "L0", "strokes", rect, outlines, [])
    assert kept["action"] == "kept" and kept["polygon"] == rect and "needs supports" in kept["reason"]
    b["furniture"] = [{"id": "f_col", "level_id": "L0", "type": "column",
                       "footprint": {"center": [-3.0, 11.0], "size": [0.3, 0.3], "rotation_deg": 0}}]
    assert OC.upper_reach(b, up_area, "L1", levels, "L0", "rectangle", rect, outlines, [])["action"] == "supported"
    b["furniture"] = []
    off = _rect(-12, 4, -8, 8)                                      # nothing of it within 2 m of L0
    assert OC.upper_reach(b, up_area, "L1", levels, "L0", "rectangle", off, outlines, [])["action"] == "kept"
    assert OC.upper_reach(b, dict(up_area, label=""), "L1", levels, "L0", "rectangle", off, outlines,
                          [])["action"] == "refused"
    assert OC.upper_reach(b, dict(up_area, label=""), "L1", levels, "L0", "rectangle", off, outlines,
                          ["d_L1_1"])["action"] == "kept"
    # the drawn roof over its part above L0 is named in the finding
    b2, levels2, outlines2 = _upper_case(roof=True)
    named = OC.upper_reach(b2, up_area, "L1", levels2, "L0", "rectangle", rect, outlines2, [])
    assert named["action"] == "clipped" and "the drawn roof covers" in named["reason"]


def _upper_building(label_raw="TERAS"):
    from tests import _levels_fixture  # noqa: F401 - the fixture module the helper below imports
    from tests.test_audit_round2_20261126 import _two_storeys
    b = _two_storeys([("r_living", 0.0), ("r_bed", 0.0), ("r_hall", 0.0)])
    b["site"] = dict(b.get("site") or {}, areas=[{"id": "sa_L1_teras", "level_id": "L1", "label": "TERAS",
                                                   "label_raw": label_raw, "anchor": [-3.5, 4.0], "build": False,
                                                   "evidence": [{"file": "x.dxf", "method": "vector",
                                                                 "text": label_raw}]}])
    return b


def test_upper_reach_runs_inside_the_levels_model_and_survives_a_rerun():
    """Fix-up (UPS-1, UPS-2): the one rule runs inside ``infer_levels`` before the space's floor, roof and posts: the
    space, its site area, the inferred entry and the report agree; a second run gives the same verdict and polygon;
    no separate ``level_inference.upper_support`` record is left."""
    from shapely.geometry import Polygon
    from wenart.levels import model as M
    from wenart.report import final as RF
    b = M.infer_levels(_upper_building())
    os_ = b["site"]["outdoor_spaces"]
    assert [s["id"] for s in os_] == ["os_L1_teras"] and os_[0]["upper_support"]["action"] == "clipped"
    first = Polygon(os_[0]["polygon"])
    assert first.bounds[0] == pytest.approx(-2.1, abs=0.01) and os_[0]["area_m2"] == pytest.approx(first.area, abs=0.01)
    area = b["site"]["areas"][0]
    assert area["space"] == {"built": True, "id": "os_L1_teras"}
    inf = [i for i in b["level_inference"]["inferred"] if i["item"] == "outdoor space os_L1_teras"]
    assert len(inf) == 1 and Polygon(inf[0]["value"]).equals_exact(first, 1e-6)
    assert "upper_support" not in b["level_inference"]
    summ = RF.site_summary(b)
    assert next(x for x in summ["areas"] if x["id"] == "sa_L1_teras")["space"] == "os_L1_teras"
    b = M.infer_levels(b)
    again = b["site"]["outdoor_spaces"]
    assert len(again) == 1 and Polygon(again[0]["polygon"]).equals_exact(first, 1e-6)
    assert again[0]["upper_support"]["action"] == "clipped"


def test_r16_records_survive_a_rerun_of_the_levels_model():
    """Fix-up (OPENINGS2-8): the first run refuses an upper 'TERAS' whose own mark is the floor below (seen from above);
    an agent edit adds a door onto it and the second run builds it, its refusal gone; the 'no door reaches it' finding of
    a drawn balcony is written again by every run (it lived only in the completion)."""
    import copy as _copy
    from tests import _levels_fixture as F
    from tests.test_audit_round2_20261126 import _two_storeys
    from wenart.levels import model as M
    b = _two_storeys([("r_living", 0.0), ("r_bed", 0.0), ("r_hall", 0.0)])
    b["level_marks"].append(F.mark("lm_t", 0.0, point=(-1.6, 4.3), level="L1", raw="+0.00"))
    b["site"] = dict(b.get("site") or {}, areas=[
        {"id": "sa_L1_teras", "level_id": "L1", "label": "TERAS", "label_raw": "TERAS", "anchor": [-1.5, 4.0],
         "build": False, "evidence": [{"file": "t.dxf", "method": "vector", "text": "TERAS"}]},
        {"id": "sa_L1_balkon", "level_id": "L1", "label": "BALKON", "label_raw": "BALKON", "anchor": [10.8, 3.5],
         "polygon": [[10.1, 2.0], [11.5, 2.0], [11.5, 5.0], [10.1, 5.0]], "build": False,
         "evidence": [{"file": "t.dxf", "method": "vector", "text": "BALKON"}]}])
    b1 = M.infer_levels(b)
    s1 = b1["site"]
    assert [r["area_id"] for r in s1["outdoor_spaces_refused"]] == ["sa_L1_teras"]
    assert s1["areas"][0]["space"]["built"] is False and s1["areas"][0]["space"]["finding"] == "R16"
    balk = next(o for o in s1["outdoor_spaces"] if o["id"] == "os_L1_balkon")
    assert balk["finding"]["unreached"] and "no door or opening of L1 reaches it" in balk["finding"]["reason"]
    assert [r["space"] for r in b1["level_inference"]["outdoor_spaces_unreached"]] == ["os_L1_balkon"]
    b2 = _copy.deepcopy(b1)
    b2["openings"].append({"id": "d_L1_teras", "level_id": "L1", "type": "door", "wall_id": "w_4_up", "width": 0.9,
                           "height": 2.1, "center": [0.0, 4.0], "status": "verified", "evidence": [dict(F.EV)]})
    b2 = M.infer_levels(b2)
    s2 = b2["site"]
    assert "os_L1_teras" in [o["id"] for o in s2["outdoor_spaces"]] and not s2.get("outdoor_spaces_refused")
    assert s2["areas"][0]["space"] == {"built": True, "id": "os_L1_teras"}
    balk2 = next(o for o in s2["outdoor_spaces"] if o["id"] == "os_L1_balkon")
    assert balk2["finding"]["unreached"] and "base" not in balk2["finding"]           # written once, not nested
    assert [r["space"] for r in b2["level_inference"]["outdoor_spaces_unreached"]] == ["os_L1_balkon"]
    # a door onto the balcony: its finding goes (the space keeps no stale finding)
    b3 = _copy.deepcopy(b2)
    b3["openings"].append({"id": "d_L1_balkon", "level_id": "L1", "type": "door", "wall_id": "w_2_up", "width": 0.9,
                           "height": 2.1, "center": [10.0, 3.5], "status": "verified", "evidence": [dict(F.EV)]})
    b3 = M.infer_levels(b3)
    assert not next(o for o in b3["site"]["outdoor_spaces"] if o["id"] == "os_L1_balkon").get("finding")
    assert "outdoor_spaces_unreached" not in b3["level_inference"]


def test_a_refused_upper_space_follows_the_refused_contract_and_argus_agrees():
    """Fix-up (GENERAL-3): a refusal moves the space to ``site.outdoor_spaces_refused`` with its rule and reason, sets
    the site area's ``space`` (built False, its reason and finding) and leaves no inferred entry; Argus reports the
    rule's verdict (never 'build the outdoor space') and the report names the reason."""
    from wenart.audit import conservation as CV
    from wenart.ingest import outdoor_checks as OC
    from wenart.report import final as RF
    b = {"site": {"areas": [{"id": "sa_L1_x", "level_id": "L1", "label": "TERAS", "build": False,
                             "space": {"built": False, "reason": "no part within reach", "finding": "R16"},
                             "evidence": [{"method": "vector", "entity": "TEXT:1"}]}],
                  "outdoor_spaces": []}}
    OC.record_refusal(b, b["site"]["areas"][0], "L1", _rect(0, 0, 2, 2), "rectangle", "no part within reach")
    assert b["site"]["outdoor_spaces_refused"][0]["refused"] == {"rule": OC.RULE, "reason": "no part within reach"}
    f = [x for x in CV.untyped(b) if x["check"] == "C5"]
    assert len(f) == 1 and f[0]["severity"] == "major" and f[0]["fix"] is None and "no part within reach" in \
        f[0]["message"]
    summ = RF.site_summary(dict(b, site=dict(b["site"], boundary_walls=[], decor=[], openings=[])))
    row = next(x for x in summ["areas"] if x["id"] == "sa_L1_x")
    assert row["not_built_reason"] == "no part within reach" and row["rule"] == "R16"


# --------------------------------------------------------------------------------------------------------------------
# R23: a roof-terrace level takes its slab and parapets from its own drawn edge ring
# --------------------------------------------------------------------------------------------------------------------

def _terrace_region():
    """A roof-terrace plan: an edge ring on layer '0.3' (12 x 10 m with a 1.0 x 0.6 m slot on the north edge and a
    2 x 2 m recess on the south edge), its inner face 0.15 m inside, and a stair house box on layer '0'."""
    ring = [(0, 0), (5, 0), (5, 2), (7, 2), (7, 0), (12, 0), (12, 10), (6.5, 10), (6.5, 9.4), (5.5, 9.4), (5.5, 10),
            (0, 10)]
    ents = [_line(f"e{k}", a, b, "0.3") for k, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1]))]
    house = [(4, 4), (8, 4), (8, 7), (4, 7)]
    ents += [_line(f"h{k}", a, b, "0") for k, (a, b) in enumerate(zip(house, house[1:] + house[:1]))]
    return Region(id="r9", file="x.dxf", sheet=_sheet(), box=(-1, -1, 13, 11), geometry_box=(-1, -1, 13, 11),
                  ents=ents, texts=[], metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


def test_r23_the_terrace_slab_and_parapets_follow_the_drawn_ring():
    from shapely.geometry import Polygon
    from wenart.sheets import terrace_ring as TRG
    from wenart.sheets import to_building as TB
    cands = TRG.rings(_terrace_region())
    assert cands and cands[0]["layer"] == "0.3"
    b = {"levels": [{"id": "L6", "order": 6, "elevation": 18.0, "ceiling_height": 2.7},
                    {"id": "L7", "order": 7, "elevation": 21.0, "ceiling_height": 3.0, "roof_terrace": True,
                     "region_id": "r9", "evidence": [{"file": "x.dxf"}]}],
         # the floor below: 12 x 10 m with a 2 x 3 m light well notch on the north edge
         "walls": [w for w in _walls("L6", 0, 0, 12, 10)],
         "rooms": [_room("r_L7_stair", "L7", _rect(4, 4, 8, 7), "stair")],
         "slabs": [{"id": "sl_L7", "above_level_id": "L7", "below_level_id": "L6", "outline": [
             [0, 0], [12, 0], [12, 10], [7, 10], [7, 7.5], [5, 7.5], [5, 10], [0, 10]], "openings": [], "variants": []}],
         "openings": [], "furniture": []}
    sheets = {"levels": [{"id": "L7", "edge_rings": cands}], "regions": []}
    warns = []
    ring = TB.drawn_ring(b, sheets, b["levels"][1], [Polygon(_rect(4, 4, 8, 7))], warns.append)
    assert ring is not None and ring["layer"] == "0.3"
    slab = Polygon(b["slabs"][0]["outline"])
    assert slab.area == pytest.approx(120.0 - 4.0 - 0.6, abs=0.05)          # the light well covered, slot and recess open
    assert b["slabs"][0]["outline_source"] == "roof_terrace_ring"
    n = TB._edge_parapets(b, b["levels"][1], 1.1, "assumed", ring=ring)
    pars = [w for w in b["walls"] if w.get("parapet")]
    assert n == len(pars) > 0 and all(w["rule"] == "roof_terrace_ring" for w in pars)
    assert any(abs(w["start"][1] - 2.0) < 0.15 or abs(w["end"][1] - 2.0) < 0.15 for w in pars)  # round the recess


def _terrace_building(rooms_below=()):
    return {"levels": [{"id": "L6", "order": 6, "elevation": 18.0, "ceiling_height": 2.7},
                       {"id": "L7", "order": 7, "elevation": 21.0, "ceiling_height": 3.0, "roof_terrace": True,
                        "region_id": "r9", "evidence": [{"file": "x.dxf"}]}],
            "walls": [w for w in _walls("L6", 0, 0, 12, 10)],
            "rooms": [_room("r_L7_stair", "L7", _rect(4, 4, 8, 7), "stair")] + list(rooms_below),
            "slabs": [{"id": "sl_L7", "above_level_id": "L7", "below_level_id": "L6", "outline": [
                [0, 0], [12, 0], [12, 10], [7, 10], [7, 7.5], [5, 7.5], [5, 10], [0, 10]], "openings": [],
                "variants": []}],
            "openings": [], "furniture": []}


def test_r23_a_ring_never_leaves_a_closed_room_below_open_to_the_sky():
    """Fix-up (RING-1): the ring's south recess stands over a bedroom of the floor below: the floor below's outline stays
    there (a finding naming the room); over a light well the recess stays open."""
    from shapely.geometry import Polygon
    from wenart.sheets import terrace_ring as TRG
    from wenart.sheets import to_building as TB
    cands = TRG.rings(_terrace_region())
    b = _terrace_building([_room("r_L6_bed", "L6", _rect(4, 0, 8, 3), "bedroom", "YATAK ODASI")])
    warns = []
    ring = TB.drawn_ring(b, {"levels": [{"id": "L7", "edge_rings": cands}], "regions": []}, b["levels"][1],
                         [Polygon(_rect(4, 4, 8, 7))], warns.append)
    slab = Polygon(b["slabs"][0]["outline"])
    assert slab.area == pytest.approx(120.0 - 0.6, abs=0.1)              # the recess over the bedroom stays covered
    assert ring["kept_below"] and ring["kept_below"][0][0] == "r_L6_bed"
    assert any("r_L6_bed" in w and "open to the sky" in w for w in warns)
    b2 = _terrace_building([_room("r_L6_lw", "L6", _rect(4.5, 0, 7.5, 2.5), "other", "IŞIKLIK")])
    warns2 = []
    TB.drawn_ring(b2, {"levels": [{"id": "L7", "edge_rings": cands}], "regions": []}, b2["levels"][1],
                  [Polygon(_rect(4, 4, 8, 7))], warns2.append)
    assert Polygon(b2["slabs"][0]["outline"]).area == pytest.approx(120.0 - 4.0 - 0.6, abs=0.1)
    assert not any("open to the sky" in w for w in warns2)


def test_r23_a_double_line_parapet_on_one_layer_gives_the_outer_face_and_its_thickness():
    """Fix-up (GENERAL-6): the parapet drawn as two lines on one layer (outer face and inner face 0.20 m inside): the
    ring is the outer face, its thickness the mean offset (a corner never counts as sqrt 2 of it); the parapets are drawn
    (vector) and stand half the thickness inside; in a frame shifted from the sheets the ring moves with it."""
    from shapely.geometry import Polygon
    from wenart.sheets import terrace_ring as TRG
    from wenart.sheets import to_building as TB
    outer = [(0, 0), (12, 0), (12, 10), (0, 10)]
    inner = [(0.2, 0.2), (11.8, 0.2), (11.8, 9.8), (0.2, 9.8)]
    ents = [_line(f"o{k}", a, c, "PARAPET") for k, (a, c) in enumerate(zip(outer, outer[1:] + outer[:1]))]
    ents += [_line(f"i{k}", a, c, "PARAPET") for k, (a, c) in enumerate(zip(inner, inner[1:] + inner[:1]))]
    house = [(4, 4), (8, 4), (8, 7), (4, 7)]
    ents += [_line(f"h{k}", a, c, "0") for k, (a, c) in enumerate(zip(house, house[1:] + house[:1]))]
    reg = Region(id="r9", file="x.dxf", sheet=_sheet(), box=(-1, -1, 13, 11), geometry_box=(-1, -1, 13, 11),
                 ents=ents, texts=[], metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])
    cands = TRG.rings(reg)
    assert {round(c["area_m2"], 1) for c in cands} >= {120.0, 111.4}       # the outer face and the inner face
    below = Polygon(_rect(0, 0, 12, 10))
    ring = TRG.choose(cands, below, [(6, 5.5)])
    assert ring is not None and ring["polygon"].area == pytest.approx(120.0, abs=0.01)
    assert ring["thickness"] == pytest.approx(0.2, abs=0.01)
    b = _terrace_building()
    n = TB._edge_parapets(b, b["levels"][1], 1.1, "assumed", ring=ring)
    pars = [w for w in b["walls"] if w.get("parapet")]
    assert n == len(pars) > 0 and all(w["status"] == "verified" and w["rule"] == "roof_terrace_ring" for w in pars)
    assert all(w["evidence"][0]["method"] == "vector" for w in pars)
    assert min(min(w["start"][0], w["end"][0]) for w in pars) == pytest.approx(0.1, abs=0.01)
    # the building frame stands 3 m east of the sheets' (building = sheets - shift): the ring is chosen there
    shifted = TRG.choose(cands, Polygon(_rect(-3, 0, 9, 10)), [(3, 5.5)], (3.0, 0.0))
    assert shifted is not None and shifted["polygon"].bounds[0] == pytest.approx(-3.0, abs=0.01)
    # one face only (no inner line): the line, not the thickness: inferred parapets on the ring
    cands1 = [c for c in cands if round(c["area_m2"], 1) == 120.0]
    ring1 = TRG.choose(cands1, below, [(6, 5.5)])
    b1 = _terrace_building()
    TB._edge_parapets(b1, b1["levels"][1], 1.1, "assumed", ring=ring1)
    p1 = [w for w in b1["walls"] if w.get("parapet")]
    assert p1 and all(w["status"] == "unverified" and w["rule"] == "roof_terrace_ring" for w in p1)


def test_r23_a_ring_that_is_no_terrace_edge_is_not_taken():
    from shapely.geometry import Polygon
    from wenart.sheets import terrace_ring as TRG
    below = Polygon(_rect(0, 0, 12, 10))
    far = [{"layer": "FRAME", "area_m2": 400.0, "points": _rect(-5, -5, 15, 15)}]
    assert TRG.choose(far, below, [(6, 5)]) is None                      # a frame round the drawing
    small = [{"layer": "0", "area_m2": 12.0, "points": _rect(4, 4, 8, 7)}]
    assert TRG.choose(small, below, [(6, 5)]) is None                    # the stair house


# --------------------------------------------------------------------------------------------------------------------
# the regression set's new structure lines
# --------------------------------------------------------------------------------------------------------------------

def test_struct_lines_show_slab_openings_door_steps_copies_and_upper_spaces():
    from wenart.reading_check import regress as R
    b = {"slabs": [{"id": "sl_L1", "openings": [{"kind": "stair_void", "furniture_id": "f1", "polygon": _rect(0, 0, 2, 2),
                                                 "clipped_rooms": ["r_bath"]}],
                    "stairs_not_stacked": [{"stair": "f9"}], "outline_source": "roof_terrace_ring"}],
         "level_inference": {"inner_steps": [{"opening_id": "d_1", "rise": 0.25, "risers": 2, "placed": "r_garaj",
                                              "kind": "steps"}],
                             "typical_checks": {"dropped": [{"level_id": "L0", "room": "r_L0_oda"}],
                                                "stairs": [], "notes": []}},
         # 28 Nov 2026 (fix-up): the one upper-reach rule writes its verdict on the space or its refusal
         "site": {"outdoor_spaces": [{"id": "os_L1_teras", "upper_support": {"action": "clipped"}}],
                  "outdoor_spaces_refused": [{"area_id": "sa_L2_balkon",
                                              "refused": {"rule": "A-R16", "reason": "... not built (a purely "
                                                                                     "inferred space)"}}]}}
    lines = R.structure_lines(dict(R.structure_5b(b), levels={}, section={}, roof=None, stairs={}))
    text = "\n".join(lines)
    assert "slab sl_L1: 1 stair void(s), 0 void(s), 4.0 m2 open; clipped f1; not stacked f9; outline roof_terrace_ring" \
        in text
    assert "door step d_1: rise 0.25 m, 2 risers, steps in r_garaj" in text
    assert "copied storeys vs section: rooms dropped L0:r_L0_oda" in text
    b["level_inference"]["typical_checks"]["acted"] = False
    lines2 = R.structure_lines(dict(R.structure_5b(b), levels={}, section={}, roof=None, stairs={}))
    assert "copied storeys vs section: rooms to drop (listed) L0:r_L0_oda" in "\n".join(lines2)
    assert "upper outdoor spaces past the walls below: os_L1_teras:clipped, sa_L2_balkon:refused" in text


def test_struct_lines_from_the_producers_show_blocked_stairs_short_headroom_and_held_copies(tmp_path, monkeypatch):
    """Fix-up (weak test: the struct lines guarded only hand-made records): the records the slab, step and copy rules
    themselves write reach the regression set's lines."""
    from wenart.reading_check import regress as R
    from wenart.sheets import typical_check as TCK

    def lines(b):
        return "\n".join(R.structure_lines(dict(R.structure_5b(b), levels={}, section={}, roof=None, stairs={})))
    b, _w = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 4, 6), "bedroom"),
                        _room("r_L1_hall", "L1", _rect(4, 0, 8, 6), "hall")])
    text = lines(b)
    assert "not stacked f_L0_1" in text and "stairs blocked (the level above cannot be reached): L0:f_L0_1" in text
    b2, _w = _slab_case([_room("r_L1_hall", "L1", _rect(0, 0, 8, 3.6), "hall"),
                         _room("r_L1_bath", "L1", _rect(0, 3.6, 3, 6), "bathroom")])
    assert "clipped f_L0_1 (headroom short f_L0_1)" in lines(b2)
    orig = TCK.user_assertions
    path = _corrections_file(tmp_path, [{"id": "C9", "project": "pX", "status": "accepted", "level": "L0",
                                         "place": {"x": 5.5, "y": 2.0}}])
    monkeypatch.setattr(TCK, "user_assertions", lambda project, lid, path_=None: orig(project, lid, path))
    b3 = _copied_block()
    b3["project"] = {"id": "pX"}
    TCK.apply(SimpleNamespace(building=b3, sheets=_sheets(), frame_shift=(0.0, 0.0), warn=lambda *a: None,
                              conflict=lambda *a: None))
    assert "held by the user's corrections L0:f_L0_stair(C9),L0:r_L0_stair(C9)" in lines(b3)


# --------------------------------------------------------------------------------------------------------------------
# the coordinator's check-pod findings: a section line over the ground floor's doors is no ground
# --------------------------------------------------------------------------------------------------------------------

def _ground_case():
    b = {"levels": [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.7}],
         "walls": _walls("L0", 0, 0, 10, 8), "rooms": [_room("r_L0_salon", "L0", _rect(0.1, 0.1, 9.9, 7.9))],
         "openings": [{"id": "d_L0_1", "level_id": "L0", "type": "door", "wall_id": "w_L0_001", "width": 0.9,
                       "center": [5.0, 0.0], "threshold_z": 0.0}],
         "furniture": [], "site": {}}
    return b


def _gline(side, z):
    return {"side": side, "azimuth_deg": None,
            "z": {"value": z, "method": "vector", "evidence": [{"rule": "ground_line"}]}}


def test_a_section_ground_line_over_the_ground_floors_doors_is_refused():
    """A section ground line is refused when it would bury an outside door on its own side (fix-up SECTIONS-8: each
    line stands at its own end of the cut; a door on another facade never refuses it)."""
    from wenart.levels import model as M
    from wenart.levels import rules as RU
    b = _ground_case()                                   # the door d_L0_1 on the front (-y) facade
    outline = M.level_outline(b, "L0")
    gl = b["levels"][0]
    front = [_gline("front", 2.2)]
    rec = M._section_ground_gate(b, [], gl, outline, front, dict(RU.BUILTIN_PARAMS))
    assert rec is not None and "section's ground line" in rec["why"] and rec["refused"] and rec["buried"] == ["d_L0_1"]
    # the same line at the section's other end (the back, +y) or across (right, +x): no door there, kept
    for side in ("back", "right"):
        assert M._section_ground_gate(b, [], gl, outline, [_gline(side, 2.2)], dict(RU.BUILTIN_PARAMS)) is None, side
    # a site sloping across the cut (both ends of a cut along x at +1.0, the door on the front): kept
    assert M._section_ground_gate(b, [], gl, outline, [_gline("left", 1.0), _gline("right", 1.0)],
                                  dict(RU.BUILTIN_PARAMS)) is None
    # round 5b2: each line on its own side: the front line over the front door is refused, the back line stays
    both = front + [_gline("back", -0.4)]
    rec2 = M._section_ground_gate(b, [], gl, outline, both, dict(RU.BUILTIN_PARAMS))
    assert rec2["refused_index"] == [0] and rec2["all"] is False
    low = [_gline("all", -0.5)]
    assert M._section_ground_gate(b, [], gl, outline, low, dict(RU.BUILTIN_PARAMS)) is None
    # a line for every side over the door: refused
    assert M._section_ground_gate(b, [], gl, outline, [_gline("all", 1.0)], dict(RU.BUILTIN_PARAMS)) is not None


def test_the_ground_step_lists_a_refused_section_line_and_takes_the_next_source():
    """The wiring in ``_ground``: a refused section ground line is listed (``refused_levels``, ``level_inference``), it
    is no ground level any more, and the default ground is held to the gate's limit."""
    from wenart.levels import model as M
    from wenart.levels import rules as RU
    b = _ground_case()
    b["site"] = {"ground": {"levels": [_gline("front", 2.2)]}}
    outline = M.level_outline(b, "L0")
    inferred, warnings = [], []
    M._ground(b, [], dict(RU.BUILTIN_PARAMS), b["levels"][0], outline, inferred, warnings)
    g = b["site"]["ground"]
    assert [x["side"] for x in g["refused_levels"]] == ["front"] and "refused" in g["refused_levels"][0]
    assert b["level_inference"]["section_ground_gate"]["buried"] == ["d_L0_1"]
    assert all(lv.get("side") != "front" for lv in g["levels"])
    assert g["source"] == "D3a" and all(float(lv["z"]["value"]) <= 0.0 + 1e-9 for lv in g["levels"])
    assert any("section's ground line" in w for w in warnings)
    # round 5b2: a front line over the door and a back line under the floor: only the front line is refused
    b1 = _ground_case()
    b1["site"] = {"ground": {"levels": [_gline("front", 2.2), _gline("back", -0.4)]}}
    M._ground(b1, [], dict(RU.BUILTIN_PARAMS), b1["levels"][0], outline, [], [])
    g1 = b1["site"]["ground"]
    assert [x["side"] for x in g1["refused_levels"]] == ["front"] and g1["source"] == "section"
    assert [lv["side"] for lv in g1["levels"]] == ["back"]
    # the line at the back (no door there) stays the ground
    b2 = _ground_case()
    b2["site"] = {"ground": {"levels": [_gline("back", 2.2)]}}
    M._ground(b2, [], dict(RU.BUILTIN_PARAMS), b2["levels"][0], outline, [], [])
    assert b2["site"]["ground"]["source"] == "section" and not b2["site"]["ground"].get("refused_levels")


# --------------------------------------------------------------------------------------------------------------------
# round 5b2 (28 Nov 2026): the second review of the fix-up and item 8
# --------------------------------------------------------------------------------------------------------------------

def _labels_plan(wall_layer):
    """A 20 x 12 m plan whose walls lie on ``wall_layer``, a bed and a wardrobe inside, two 'WC' labels 2 m inside the
    end walls, each beside a floor-level triangle (no cut)."""
    ents = [_line(f"w{k}", a, c, wall_layer) for k, (a, c) in enumerate([((0, 0), (20, 0)), ((20, 0), (20, 12)),
                                                                          ((20, 12), (0, 12)), ((0, 12), (0, 0)),
                                                                          ((10, 0), (10, 12))])]
    ents += [_line(f"m{k}", a, c, "MOBILYA") for k, (a, c) in enumerate([((4, 4), (6, 4)), ((6, 4), (6, 6)),
                                                                         ((6, 6), (4, 6)), ((4, 6), (4, 4))])]
    texts = []
    for k, x in enumerate((2.0, 18.0)):
        pts = [(x + 0.4, 9.0), (x + 0.7, 9.0), (x + 0.55, 8.74)]
        ents += [_line(f"t{k}a", pts[0], pts[1]), _line(f"t{k}b", pts[1], pts[2]), _line(f"t{k}c", pts[2], pts[0])]
        texts.append(_txt(f"wc{k}", "WC", x, 9.0, 0.25))
    return Region(id="r7", file="x.dxf", sheet=_sheet(), box=(-5, -5, 25, 17), geometry_box=(-5, -5, 25, 17),
                  ents=ents, texts=texts, metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


@pytest.mark.parametrize("layer", ["DUVAR", "LEVEL_01", "DUVAR_KOT0", "AKS_DUVAR", "YAZI"])
def test_r22_two_labels_inside_the_plan_are_no_cut_whatever_the_wall_layer_is_called(layer):
    """Round 5b2 (ROOFSEC2-3): an annotation word in the walls' layer name ('LEVEL', 'KOT', 'AKS') never drops the
    walls from the body the cut letters are tested against; walls on a text layer ('YAZI') leave a body under half of
    the outline without the dimension and axis layers: that outline stands in."""
    from wenart.sheets import register as RG
    assert RG.cut_line([_labels_plan(layer)], SimpleNamespace(title={"text": "KESİT"})) is None
    assert RG.annotation_layer("OLCU") and RG.annotation_layer("KOT_1") and not RG.annotation_layer("AKS_DUVAR")
    assert not RG.annotation_layer("DUVAR") and not RG.annotation_layer("MOBILYA")
    assert not RG.annotation_layer("LEVEL_01") and not RG.annotation_layer("DUVAR_KOT0")
    assert all(RG.annotation_layer(n) for n in ("DIMH", "DIMV", "AKS  NO", "TEXT", "kesit", "A-ANNO-DIMS"))


def test_r22_cut_letters_between_the_walls_and_a_dimension_chain_on_a_dimh_layer_are_a_cut():
    """Round 5b2 (the ROOFSEC2-3 rework lost real10's cut: its dimension chains lie on 'DIMH' and 'DIMV', words the
    reader's layer vocabulary knows): the 'A' letters 0.7 m outside the walls, inside a dimension chain drawn 2 m out on
    'DIMH' as plain lines, stand outside the building's body: a cut along y."""
    from wenart.sheets import register as RG
    ents = [_line(f"w{k}", a, c, "DUVAR") for k, (a, c) in enumerate([((0, 0), (20, 0)), ((20, 0), (20, 12)),
                                                                       ((20, 12), (0, 12)), ((0, 12), (0, 0)),
                                                                       ((10, 0), (10, 12))])]
    ents += [_line(f"d{k}", a, c, "DIMH") for k, (a, c) in enumerate([((-2, -2), (22, -2)), ((22, -2), (22, 14)),
                                                                       ((22, 14), (-2, 14)), ((-2, 14), (-2, -2))])]
    texts = []
    for k, y in enumerate((-0.7, 12.7)):
        pts = [(6.4, y), (6.7, y), (6.55, y - 0.26)]
        ents += [_line(f"t{k}a", pts[0], pts[1]), _line(f"t{k}b", pts[1], pts[2]), _line(f"t{k}c", pts[2], pts[0])]
        texts.append(_txt(f"a{k}", "A", 6.0, y, 0.3))
    reg = Region(id="r7", file="x.dxf", sheet=_sheet(), box=(-5, -5, 25, 17), geometry_box=(-5, -5, 25, 17),
                 ents=ents, texts=texts, metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])
    cut = RG.cut_line([reg], SimpleNamespace(title={"text": "KESİT"}))
    assert cut is not None and cut["axis"] == "y" and cut.get("letter") == "A"


def test_r22_the_veto_reaches_as_far_as_the_removal_and_a_removal_leaves_nothing_dangling(tmp_path, monkeypatch):
    """Round 5b2 (ROOFSEC2-4, -5): a correction asserting a window 0.35 m off the room face (inside the removal's
    0.40 m reach) vetoes the stretch; without it, the removal takes the room, its stair, the door into it and the facade
    window, prunes every reference to them (review entries, stair links, merged openings, the drawn storeys' same_as,
    symbols) and leaves a removal record with the section crop. Round 5b3 (C2, C3): the removed stair's opening in the
    slab above goes too (it was pruned to a void with no stair and stayed), and an outdoor space whose only door went
    with the room stays as drawn, recorded as having lost that door."""
    from wenart.sheets import typical_check as TCK
    orig = TCK.user_assertions

    def run(rows):
        path = _corrections_file(tmp_path, rows)
        monkeypatch.setattr(TCK, "user_assertions", lambda project, lid, path_=None: orig(project, lid, path))
        b = _copied_block()
        b["project"] = {"id": "pX"}
        b["openings"][0]["center"] = [5.5, -0.35]          # the facade window 0.35 m off the stair room's face
        b["needs_review"] = [{"kind": "door_passage_blocked", "element_ids": ["d_L0_1"]},
                             {"kind": "untyped_piece", "id": "f_L0_stair", "room_id": "r_L0_stair"},
                             {"kind": "other", "element_ids": ["d_L1_1"]}]
        b["level_inference"] = {"core": {"stairs": {"L0": ["f_L0_stair", "r_L0_stair"]}},
                                "openings_merged": [{"id": "m1", "merged_into": "d_L0_1"}]}
        b["site"] = {"symbols": [{"id": "sy_1", "room_id": "r_L0_stair"}],
                     "outdoor_spaces": [{"id": "os_L0_balkon_1", "level_id": "L0", "kind": "balcony",
                                         "polygon": _rect(4, -1.5, 7, 0), "doors": ["d_L0_1"]},
                                        {"id": "os_L0_teras_2", "level_id": "L0", "kind": "terrace",
                                         "polygon": _rect(7, -1.5, 9, 0), "doors": ["d_L0_1", "d_keep"]}]}
        for r in b["rooms"]:
            if r["level_id"] == "L1" and r["id"] == "r_L1_stair":
                r["same_as"] = "r_L0_stair"
        TCK.apply(SimpleNamespace(building=b, sheets=_sheets(), frame_shift=(0.0, 0.0), warn=lambda *a: None,
                                  conflict=lambda *a: None))
        return b

    b = run([{"id": "C7", "project": "pX", "status": "accepted", "level": "L0", "place": {"x": 5.5, "y": -0.35}}])
    assert "r_L0_stair" in {r["id"] for r in b["rooms"]} and "win_L0_1" in {o["id"] for o in b["openings"]}
    assert [o["id"] for o in next(s_ for s_ in b["slabs"] if s_["id"] == "sl_L1")["openings"]] == ["sv_L1_001"]
    b = run([])
    # round 5b3 (C2): the slab over the removed stair keeps no opening for it
    sl1 = next(s_ for s_ in b["slabs"] if s_["id"] == "sl_L1")
    assert not [o for o in sl1.get("openings") or [] if o.get("kind") == "stair_void"]
    assert all(o.get("furniture_id") for s_ in b["slabs"] for o in s_.get("openings") or []
               if o.get("kind") == "stair_void")
    # round 5b3 (C3): both outdoor spaces stay as drawn; each says what it lost
    os_ = {o["id"]: o for o in b["site"]["outdoor_spaces"]}
    assert os_["os_L0_balkon_1"]["doors"] == [] and os_["os_L0_teras_2"]["doors"] == ["d_keep"]
    lost = {x["id"]: x for x in b["level_inference"]["typical_references_lost"]}
    assert lost["os_L0_balkon_1"]["lost"] == {"doors": ["d_L0_1"]} and lost["os_L0_balkon_1"]["removed_by"] == "R22"
    assert lost["os_L0_teras_2"]["lost"] == {"doors": ["d_L0_1"]}
    gone = {"r_L0_stair", "f_L0_stair", "win_L0_1", "d_L0_1"}
    assert not gone & ({r["id"] for r in b["rooms"]} | {o["id"] for o in b["openings"]}
                       | {f["id"] for f in b["furniture"]})
    hits = []

    def walk(x, path):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in ("typical_checks", "typical_removed", "typical_references_lost", "warnings", "conflicts",
                             "evidence"):
                    walk(v, path + [k])
        elif isinstance(x, list):
            for v in x:
                walk(v, path)
        elif isinstance(x, str) and x in gone:
            hits.append(("/".join(path), x))
    walk(b, [])
    assert hits == []
    assert [e["kind"] for e in b["needs_review"]] == ["other"]
    assert b["site"]["symbols"][0]["room_id"] is None
    rec = {r["id"]: r for r in b["level_inference"]["typical_removed"]}
    assert set(rec) >= gone and all(r["removed_by"] == "R22" and r["rule"] == "typical_vs_section"
                                    for r in rec.values())


def test_upper_reach_never_cuts_away_a_drawn_doors_landing():
    """Round 5b2 (SLABSOUT2-1): the kept part is the one the landing doors keep; when no cut keeps a door's landing,
    the space is kept as read and listed (a drawn door never opens into the air)."""
    from wenart.ingest import outdoor_checks as OC
    b, levels, outlines = _upper_case(roof=False)
    rect = _rect(10.1, -2, 14, 8)                                     # 3.9 m past L0's east facade
    area = {"id": "sa_L1_balkon", "label": "BALKON", "anchor": [11, 7]}
    b["openings"] = [{"id": "d_far", "level_id": "L1", "type": "door", "center": [13.5, 6.1], "width": 0.9}]
    up = OC.upper_reach(b, area, "L1", levels, "L0", "rectangle in the inner corner", rect, outlines, ["d_far"])
    assert up["action"] == "kept" and up["polygon"] == rect and "d_far" in up["reason"]
    b["openings"] = [{"id": "d_near", "level_id": "L1", "type": "door", "center": [11.0, 6.1], "width": 0.9}]
    up2 = OC.upper_reach(b, area, "L1", levels, "L0", "rectangle in the inner corner", rect, outlines, ["d_near"])
    assert up2["action"] == "clipped"
    # the stacked balconies of a typical floor: each judged against the storey directly under it, the same way
    b3, lv3, ol3 = _upper_case(roof=False)
    lv3["L2"] = {"id": "L2", "elevation": 6.0}
    ol3["L2"] = ol3["L1"]
    r1 = OC.upper_reach(b3, area, "L1", lv3, "L0", "rectangle", _rect(-3, 2, -0.1, 5), ol3, [])
    r2 = OC.upper_reach(b3, area, "L2", lv3, "L0", "rectangle", _rect(-3, 2, -0.1, 5), ol3, [])
    assert (r1["action"], r1["below"], r2["action"], r2["below"]) == ("clipped", "L0", "clipped", "L1")


def test_the_first_unreached_pass_of_the_levels_model_writes_no_warning_and_refuses_nothing():
    """Round 5b2 (SLABSOUT2-3): before the completion has landed its doors (``DOORS_LANDED_KEY`` unset) the levels
    model writes the 'no door reaches it' findings only; after it (an agent's level edit), the warnings come too."""
    from wenart.ingest import outdoor_checks as OC
    from wenart.levels import model as M
    b = _upper_building()
    b["site"]["areas"].append({"id": "sa_L1_balkon", "level_id": "L1", "label": "BALKON", "label_raw": "BALKON",
                               "anchor": [10.8, 3.5], "polygon": [[10.1, 2.0], [11.5, 2.0], [11.5, 5.0], [10.1, 5.0]],
                               "build": False, "evidence": [{"file": "t.dxf", "method": "vector", "text": "BALKON"}]})
    b1 = M.infer_levels(b)
    assert any(s.get("finding", {}).get("unreached") for s in b1["site"]["outdoor_spaces"])
    assert not any("reaches it" in w for w in b1["level_inference"]["warnings"])
    b1["level_inference"][OC.DOORS_LANDED_KEY] = True
    b2 = M.infer_levels(b1)
    n = len(b2["level_inference"]["outdoor_spaces_unreached"])
    assert n >= 1 and sum("no door or opening of L1 reaches it" in w for w in b2["level_inference"]["warnings"]) == n


def test_a_variant_slab_never_blocks_the_base_stair():
    """Round 5b2 (SLABSOUT2-4): an alternative plan that closes the stair keeps that verdict on its own slab record;
    the base stair stays unblocked (the base slab cuts its opening)."""
    from shapely.geometry import box
    from wenart.blender import stair_access as SA
    from wenart.sheets import to_building as TB
    levels = [{"id": "L0", "order": 0, "elevation": 0.0, "ceiling_height": 2.8},
              {"id": "L1", "order": 1, "elevation": 3.0, "ceiling_height": 2.8},
              {"id": "L1_alt", "order": 1, "elevation": 3.0, "ceiling_height": 2.8, "base_level_id": "L1"}]
    unions = {k: box(-0.1, -0.1, 8.1, 6.1) for k in ("L0", "L1", "L1_alt")}
    furn = [_flight_stair()]
    rooms = [_room("r_L0_hall", "L0", _rect(0, 0, 8, 6), "hall"), _room("r_L1_hall", "L1", _rect(0, 0, 8, 6), "hall"),
             _room("r_L1a_bed", "L1_alt", _rect(0, 0, 4, 6), "bedroom")]
    variants = [{"id": "v1", "base": False, "changes": [{"level_id": "L1_alt", "replaces": "L1"}]}]
    slabs = TB.slabs_block({"heights": {}}, levels, unions, furn, 0.2, lambda *a: None, variants=variants, rooms=rooms)
    by = {x["id"]: x for x in slabs}
    assert [o["kind"] for o in by["sl_L1"]["openings"]] == ["stair_void"]
    assert [x["stair"] for x in by["sl_L1__v1"].get("stairs_not_stacked") or []] == ["f_L0_1"]
    assert "stair_blocked" not in furn[0]
    assert SA.blocked({"slabs": slabs, "furniture": furn}, furn[0]) is None


def test_a_blocked_stair_is_planned_without_the_slab_opening_and_says_so():
    """Round 5b2 (SLABSOUT2-10): the opening is per stair: a blocked stair beside one that stacks stops under the slab
    (no rail through it) and carries its reason."""
    from wenart.blender import shell as SH
    b, _w = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 4, 6), "bedroom"),
                        _room("r_L1_hall", "L1", _rect(4, 0, 8, 6), "hall")],
                       furniture=[_flight_stair(), _flight_stair("f_L0_2", x=6.0)])
    items = {it["piece"]["id"]: it for it in SH.plan_stairs(b, b["levels"][0], slab_void=True)}
    assert items["f_L0_1"]["plan"]["blocked"]["level_above"] == "L1" and "rail_limit" not in items["f_L0_1"]["plan"]
    assert "blocked" not in items["f_L0_2"]["plan"] and "rail_limit" in items["f_L0_2"]["plan"]


def test_a_blocked_stair_stops_under_the_ceiling_beside_an_arriving_one(monkeypatch):
    """Round 5b3 (C8), round 5b4 (M5: under a slab plan its capped shaft sat inside the solid slab, the ceiling hole
    showed the slab's underside, its top string stood 5 cm over the floor upstairs): on a level whose slab above has
    another stair's opening, the blocked stair stops under the ceiling as one stop: no ceiling opening, no shaft, every
    part of it under the ceiling; its manifest entry says so and never that it arrives; the stacking stair arrives
    through the opening (no shaft). A slab with no opening at all stops its stair the same way."""
    from shapely.geometry import Polygon as _P

    from wenart.blender import common
    from wenart.blender import shell as SH
    made = {}

    class Ob(dict):
        def __init__(self, name, verts=None, faces=None):
            super().__init__()
            self.name, self.pass_index = name, 0
            made[name] = (verts, faces)

    class Mat:
        def __init__(self, n):
            self.name = n

    class Lib:
        def get(self, s):
            return Mat(s)

        def thin_glass(self):
            return Mat("glass")

        def textured(self, m):
            return False

    monkeypatch.setattr(common, "new_mesh_object", lambda name, verts=None, faces=None, **k: Ob(name, verts, faces))
    monkeypatch.setattr(SH, "slot_material", lambda library, slot, unverified=False: Mat(str(slot)))
    b, _w = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 4, 6), "bedroom"),
                        _room("r_L1_hall", "L1", _rect(4, 0, 8, 6), "hall")],
                       furniture=[_flight_stair(), _flight_stair("f_L0_2", x=6.0)])
    above = SH.slab_plan(b, b["levels"], 0.2, True)["by_level"]["L0"]["above"]
    lv = b["levels"][0]
    plans = SH.plan_stairs(b, lv, slab_void=True)
    man = []
    SH.build_stairs(b, lv, None, Lib(), {"floor": {"material": "oak"}, "walls": {"material": "plaster_white"}}, {},
                    man, [], [], plans=plans, shaft=False, floor_voids=[], ceiling_voids=above["voids"])
    by = {e["wenart_id"]: e for e in man}
    ceiling = float(lv["ceiling_height"])
    assert by["f_L0_1"]["blocked"]["level_above"] == "L1" and not by["f_L0_1"]["stair"].get("arrives")
    assert "under the ceiling" in by["f_L0_1"]["stair"]["stops"] and "f_L0_1_void" not in by
    assert max(q[2] for q in made["furn_f_L0_1"][0]) <= ceiling + 1e-6
    blocked = next(it for it in plans if it["piece"]["id"] == "f_L0_1")["plan"]
    assert not blocked["void"] and blocked["cap_z"] <= ceiling
    assert by["f_L0_2"]["stair"]["arrives"].startswith("through the opening") and "f_L0_2_void" not in by
    man2 = []
    SH.build_floors_ceilings(b, lv, None, Lib(), {"floor": {"material": "oak"}}, man2, [], stairs=plans,
                             whole={"floor_voids": [], "ceiling_voids": above["voids"]})
    v, f = made["r_L0_hall_ceiling"]
    got = sum(_P([v[i][:2] for i in face]).area for face in f)
    assert got == pytest.approx(48.0 - sum(_P(x).area for x in above["voids"]), abs=0.05)   # only the slab's opening
    # a slab with no opening at all over the level: the stair stops under the ceiling the same way
    b2, _w2 = _slab_case([_room("r_L1_bed", "L1", _rect(0, 0, 4, 6), "bedroom"),
                          _room("r_L1_hall", "L1", _rect(4, 0, 8, 6), "hall")], furniture=[_flight_stair()])
    p2 = SH.plan_stairs(b2, b2["levels"][0], slab_void=False)[0]["plan"]
    assert p2.get("blocked") and not p2["void"] and p2["rise_m"] <= ceiling
    # round 5b5 (M5 text): its riser source and notes say it stops under the ceiling, never the level elevations or a
    # shaft cap (the manifest entry carries both)
    for stair in (p2, blocked, by["f_L0_1"]["stair"]):
        texts = [str(stair["riser_source"])] + [str(n) for n in stair["notes"]]
        assert stair["riser_source"].startswith("stops under the ceiling")
        assert not any("level elevations" in t or "shaft cap" in t for t in texts), texts
    # a stair that stacks keeps its whole storey's rise whoever asks (callers that pass no slab_void: the review, the
    # lights, the cameras)
    for sv in (False, True):
        p3 = next(it for it in SH.plan_stairs(b, lv, slab_void=sv) if it["piece"]["id"] == "f_L0_2")["plan"]
        assert not p3.get("blocked") and p3["rise_m"] == pytest.approx(3.0)


def test_steps_on_a_door_moved_to_another_wall_are_planned_again_or_listed_and_m1_agrees():
    """Round 5b2 (SLABSOUT2-5): a door re-seated on another wall between the same two rooms gets its steps planned
    again there; on a wall to another room they are not built, and M1 sees the door as unstepped; a wall rewritten end to
    start keeps the steps in the lower room."""
    import copy as _copy
    from wenart.blender import model_review as MR
    from wenart.blender import shell as SH
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    b, steps = _two_rooms(0.35, low_type="storage", width=0.9)
    b["walls"].append({"id": "w_mid2", "level_id": "L0", "start": [4, 4.1], "end": [0, 4.1], "thickness": 0.2})
    b["walls"].append({"id": "w_east", "level_id": "L0", "start": [4.1, 0], "end": [4.1, 8.2], "thickness": 0.2})
    DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
    o = b["openings"][0]
    walls = {w["id"]: w for w in b["walls"]}
    o2 = _copy.deepcopy(o)
    o2["wall_id"] = "w_mid2"                                         # the same line, drawn the other way round
    new = DS.replan(o2, walls["w_mid2"], b["rooms"])
    assert new is not None and all(q[1] <= 4.0 + 1e-6 for q in DS.plan_blocks(dict(o2, steps=new),
                                                                              walls["w_mid2"])[0]["polygon"])
    v, _f = SH.door_step_blocks(o, False, dict(walls["w_mid"], start=[4, 4.1], end=[0, 4.1]))
    assert max(p[1] for p in v) <= 4.0 + 1e-6                        # a reversed wall keeps the low side
    o3 = _copy.deepcopy(o)
    o3.update(wall_id="w_east", center=[4.1, 2.0])                   # moved onto the low room's other wall
    assert DS.replan(o3, walls["w_east"], b["rooms"]) is None and DS.built(o3, walls) is False
    built = {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7}], "rooms": b["rooms"],
             "walls": b["walls"], "openings": [dict(o, wall_id="w_mid", steps=dict(o["steps"], built=False))]}
    out, _n = MR.doors_on_floors(built, MR._room_floors(built))
    assert any(f["check"] == "M1" and "with no stair" in f["message"] for f in out)
    # round 5b3 (C7): the door re-seated on another wall between the same two rooms, its plan still the old wall's: the
    # build plans the steps again there, and M1 (on the building as saved) agrees: no false 'no stair' critical
    o4 = _copy.deepcopy(o)
    o4["wall_id"] = "w_mid2"
    assert DS.plan_blocks(o4, walls["w_mid2"]) == [] and DS.built(o4, walls, b["rooms"]) is True
    built4 = dict(built, openings=[o4])
    out4, _n4 = MR.doors_on_floors(built4, MR._room_floors(built4))
    assert not any(f["check"] == "M1" and "with no stair" in f["message"] for f in out4)


def test_door_steps_take_the_outdoor_riser_for_every_open_air_room_and_respect_the_walkway():
    """Round 5b2 (SLABSOUT2-8, weak tests): a porch, a terrace or a loggia below takes the outdoor riser (the levels
    model's one open-air rule); a flight that leaves less than a walkway beside it is refused on its own."""
    from wenart.levels import door_steps as DS
    from wenart.levels import rules as RU
    for rtype, label in (("porch", "SUNDURMA"), ("other", "TERAS"), ("other", "LOGGIA")):
        b, steps = _two_rooms(0.36, low_type=rtype)
        b["rooms"][0]["label"] = b["rooms"][0]["label_raw"] = label
        DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
        assert b["openings"][0]["steps"]["risers"] == 3, (rtype, label)
    # a 1.0 m corridor under a door in its middle, a 3-riser flight (0.6 m): 0.4 m left beside it splits the
    # corridor's walkway in two (no other door, no stair there)
    b = _corridor_case(with_wc=False, with_stair=False, width=1.0)
    b["openings"][0]["center"] = [3.0, 1.1]
    steps = [{"opening_id": "d_room", "rise": 0.5, "low_room": "r_cor"}]
    res = DS.place(b, steps, dict(RU.BUILTIN_PARAMS))
    assert res["unbuilt"] and "the walkway of r_cor" in steps[0]["reason"]
    b2 = _corridor_case(with_wc=False, with_stair=False, width=1.6)       # 1.0 m left: one walkway, built
    b2["openings"][0]["center"] = [3.0, 1.7]
    steps2 = [{"opening_id": "d_room", "rise": 0.5, "low_room": "r_cor"}]
    assert DS.place(b2, steps2, dict(RU.BUILTIN_PARAMS))["built"]


def test_the_split_pieces_of_an_opening_get_no_guard_on_their_shared_edge_and_no_slot_under_walls():
    """Round 5b2 (SLABSOUT2-6): the pieces of one stair opening round a closed room share their split edge: the build's
    guards leave it; the clip takes the closed room with its walls (no strip of opening under them)."""
    from shapely.geometry import LineString, Polygon
    from wenart.blender import shell
    from wenart.sheets import to_building as TB
    rooms = [_room("r_L1_hall", "L1", _rect(-2, -2, 6, 8), "hall"),
             _room("r_L1_lift", "L1", _rect(0.9, 1.9, 2.1, 3.1), "shaft", "ASANSOR")]
    fit = TB.void_fit(_rect(0, 0, 3, 5), "L1", rooms)
    union = Polygon(_rect(0, 0, 3, 5)).difference(Polygon(_rect(0.75, 1.75, 2.25, 3.25)))
    assert sum(Polygon(q).area for q in fit["polygons"]) == pytest.approx(union.area, abs=0.01)
    b = {"levels": [{"id": "L1", "elevation": 3.0, "ceiling_height": 2.8}], "walls": [], "rooms": rooms,
         "furniture": [], "openings": []}
    for g in shell.floor_void_guards(b, b["levels"][0], fit["polygons"]):
        assert g["shared"]
        for a, c in g["runs"]:
            mid = LineString([a, c]).interpolate(0.5, normalized=True)
            assert not (Polygon(_rect(0, 0, 3, 5)).buffer(-0.2).contains(mid)
                        and Polygon(_rect(0.75, 1.75, 2.25, 3.25)).buffer(0.1).disjoint(mid))


def test_the_reading_check_lists_the_upper_reach_verdict_and_a_covered_finding():
    """Round 5b2 (SLABSOUT2-9): RC17 has a line for the upper-reach verdict of a cut space, and one for the finding an
    unreached finding covers."""
    from wenart import reading_check as RC
    b = {"site": {"outdoor_spaces": [
        {"id": "os_a", "label": "BALKON", "level_id": "L1",
         "upper_support": {"action": "clipped", "rule": "A-R16", "reason": "cut to 2 m beyond the walls of L0"}},
        {"id": "os_b", "label": "BALKON", "level_id": "L2",
         "finding": {"rule": "A-R16", "reason": "no door reaches it", "unreached": True,
                     "base": {"rule": "A-R16", "reason": "kept as read, a cantilever to review"}}}]}}
    msgs = [f["message"] for f in RC.outdoor_space_lines(b)]
    assert any("os_a" in m and "upper reach (clipped)" in m for m in msgs)
    assert any("os_b" in m and "no door reaches it" in m for m in msgs)
    assert any("os_b" in m and "a cantilever to review" in m for m in msgs)


def test_a_refused_space_through_the_levels_model_agrees_with_argus_and_the_report():
    """Weak test of round 5b2: the refusal is made by the levels model itself (R16: the label of the storey below seen
    from above), and Argus and the report agree with it."""
    from tests import _levels_fixture as F
    from tests.test_audit_round2_20261126 import _two_storeys
    from wenart.audit import conservation as CV
    from wenart.levels import model as M
    from wenart.report import final as RF
    b = _two_storeys([("r_living", 0.0), ("r_bed", 0.0), ("r_hall", 0.0)])
    b["level_marks"].append(F.mark("lm_t", 0.0, point=(-1.6, 4.3), level="L1", raw="+0.00"))
    b["site"] = dict(b.get("site") or {}, areas=[
        {"id": "sa_L1_teras", "level_id": "L1", "label": "TERAS", "label_raw": "TERAS", "anchor": [-1.5, 4.0],
         "build": False, "evidence": [{"file": "t.dxf", "method": "vector", "text": "TERAS", "entity": "TEXT:1"}]}],
        boundary_walls=[], decor=[], openings=[])
    b = M.infer_levels(b)
    a = b["site"]["areas"][0]
    assert a["space"]["built"] is False and a["space"]["finding"] == "R16"
    assert b["site"]["outdoor_spaces_refused"][0]["refused"]["rule"] == "A-R16"
    assert not any(i["item"] == "outdoor space os_L1_teras" for i in b["level_inference"]["inferred"])
    c5 = [f for f in CV.untyped(b) if f["check"] == "C5"]
    assert len(c5) == 1 and c5[0]["severity"] == "major" and c5[0]["fix"] is None
    row = next(x for x in RF.site_summary(b)["areas"] if x["id"] == "sa_L1_teras")
    assert row["rule"] == "R16" and "seen from above" in row["not_built_reason"]


def test_r23_parapets_on_a_kept_part_are_inferred_and_the_drawn_recess_parapet_stays():
    """Round 5b2 (SLABSOUT2-7, SLABSOUT2-11): a double-line ring whose recess stands over a bedroom below: the floor
    below's outline is kept there; the parapets on the drawn ring (round the recess too) are drawn, the one on the kept
    part's edge is inferred (RING-1); the inner face is found even when it lies under the outer face's area bound."""
    from shapely.geometry import LineString, Polygon
    from wenart.sheets import terrace_ring as TRG
    from wenart.sheets import to_building as TB
    outer = Polygon([(0, 0), (5, 0), (5, 2), (7, 2), (7, 0), (12, 0), (12, 10), (0, 10)])
    inner = outer.buffer(-0.2, join_style=2)
    cands = [{"layer": "PARAPET", "area_m2": round(q.area, 3), "points": [list(c) for c in list(q.exterior.coords)[:-1]]}
             for q in (outer, inner)]
    b = _terrace_building([_room("r_L6_bed", "L6", _rect(5, 0, 7, 2), "bedroom", "YATAK ODASI")])
    b["slabs"][0]["outline"] = _rect(0, 0, 12, 10)
    ring = TB.drawn_ring(b, {"levels": [{"id": "L7", "edge_rings": cands}], "regions": []}, b["levels"][1],
                         [Polygon(_rect(4, 4, 8, 7))], lambda *a: None)
    assert ring["thickness"] == pytest.approx(0.2, abs=0.02) and ring["kept_below"][0][0] == "r_L6_bed"
    TB._edge_parapets(b, b["levels"][1], 1.1, "assumed", ring=ring)
    pars = [w for w in b["walls"] if w.get("parapet")]
    assert len({w["id"] for w in pars}) == len(pars)

    def mid(w):
        return LineString([w["start"][:2], w["end"][:2]]).interpolate(0.5, normalized=True)
    kept = [w for w in pars if 5.0 < mid(w).x < 7.0 and mid(w).y < 0.5]
    assert kept and all(w["rule"] == "roof_terrace_ring_kept" and w["evidence"][0]["method"] == "inferred" for w in kept)
    # round 5b3 (C9): the kept edge's parapet runs on to the drawn parapets at the recess sides (no gaps at its ends:
    # it meets their faces)
    xs = sorted(x for w in kept for x in (w["start"][0], w["end"][0]))
    sides = sorted((w for w in pars if w["rule"] == "roof_terrace_ring" and abs(w["start"][0] - w["end"][0]) < 1e-6
                    and 4.0 < w["start"][0] < 8.0), key=lambda w: w["start"][0])
    assert len(sides) == 2
    assert xs[0] <= sides[0]["start"][0] + sides[0]["thickness"] / 2 + 0.02
    assert xs[-1] >= sides[1]["start"][0] - sides[1]["thickness"] / 2 - 0.02
    recess = [w for w in pars if 5.0 < mid(w).x < 7.0 and 1.5 < mid(w).y < 2.5]
    assert recess and all(w["rule"] == "roof_terrace_ring" and w["status"] == "verified" for w in recess)
    # the inner face under 0.8 of the floor below while the outer face is over it
    below = Polygon(_rect(0, 0, 12, 10.37))                               # 124.44 m2: the bound is 99.6
    o2 = Polygon(_rect(0, 0, 12, 8.5))                                    # 102 m2; its inner face 94 m2
    i2 = o2.buffer(-0.2, join_style=2)
    c2 = [{"layer": "P", "area_m2": round(q.area, 3), "points": [list(c) for c in list(q.exterior.coords)[:-1]]}
          for q in (o2, i2)]
    ch = TRG.choose(c2, below, [(6, 4.5)])
    assert ch is not None and ch["polygon"].area == pytest.approx(102.0)
    assert ch["thickness"] == pytest.approx(0.2, abs=0.02)


# --------------------------------------------------------------------------------------------------------------------
# round 5b3 (28 Nov 2026): an independent check of round 5b2
# --------------------------------------------------------------------------------------------------------------------

def test_r07g_the_drawn_heights_win_listing_names_the_pitch_and_ridge_built():
    """Round 5b3 (C6): an off-centre peak (a flat ridge from s 4 to 5.5 of an 11 m section): the section's run is half
    its width, the drawn heights give 24.9 degrees over it, the roof is built with the drawn ridge (with or without the
    readings' confidence), and the listing, written after the section fit, names the values built."""
    from wenart.blender import roof as RF
    b = _roof_building()
    prof = [[0, 5.0], [3.0, 6.0], [4.0, 7.55], [5.5, 7.55], [11, 5.0]]
    for conf in (False, True):
        r = _roof_drawn(5.0, 7.55, 33.0, profile=prof)
        if conf:
            r = _confident(r)
        d = RF.derive(r, b)
        assert d["pitches"][0] == pytest.approx(24.87, abs=0.05) and d["ridge_z"] == pytest.approx(7.55, abs=0.01)
        text = next(w for w in d["warnings"] if "the drawn heights win" in w)
        assert "give 24.9 degrees" in text and "built eaves 5.000 m, ridge 7.550 m, pitch 24.9 degrees" in text
        assert any(a["field"] == "conflict" and a["value"] == "pitch" and a["reason"] == text for a in d["assumed"])


def _dim_plan(dim_layer: str, wall_layer: str = "DUVAR", extra=None):
    """A 20 x 12 m plan, walls on ``wall_layer``, a dimension chain drawn 2 m out as plain lines on ``dim_layer``, and
    the cut letters 'A' 0.7 m outside the walls (inside the chain), each beside its triangle."""
    ents = [_line(f"w{k}", a, c, wall_layer) for k, (a, c) in enumerate([((0, 0), (20, 0)), ((20, 0), (20, 12)),
                                                                          ((20, 12), (0, 12)), ((0, 12), (0, 0)),
                                                                          ((10, 0), (10, 12))])]
    if dim_layer:
        ents += [_line(f"d{k}", a, c, dim_layer) for k, (a, c) in enumerate([((-2, -2), (22, -2)), ((22, -2), (22, 14)),
                                                                              ((22, 14), (-2, 14)), ((-2, 14), (-2, -2))])]
    ents += list(extra or [])
    texts = []
    for k, y in enumerate((-0.7, 12.7)):
        pts = [(6.4, y), (6.7, y), (6.55, y - 0.26)]
        ents += [_line(f"t{k}a", pts[0], pts[1]), _line(f"t{k}b", pts[1], pts[2]), _line(f"t{k}c", pts[2], pts[0])]
        texts.append(_txt(f"a{k}", "A", 6.0, y, 0.3))
    return Region(id="r7", file="x.dxf", sheet=_sheet(), box=(-5, -5, 25, 17), geometry_box=(-5, -5, 25, 17),
                  ents=ents, texts=texts, metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


def _closed(eid, x0, y0, x1, y1, layer, kind="LWPOLYLINE"):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    st = Stroke(id=eid, kind="polyline", pts=pts, layer=layer, closed=True)
    return Ent(id=eid, kind=kind, layer=layer, box=(x0, y0, x1, y1), strokes=[st])


@pytest.mark.parametrize("case", ["DIM_WALL", "A-WALL-DIMS", "OLCU_DUVAR", "HATCH_BETON", "frame DIMH", "frame OLCU",
                                  "paving TARAMA"])
def test_cut_letters_between_the_walls_and_an_annotation_ring_are_a_cut_whatever_its_layer(case):
    """Round 5b3 (C4, C5): a dimension chain on a layer whose name also has a wall word, a closed frame on a dimension
    layer, a site-paving hatch boundary round the house: the cut letters between the walls and them stand outside the
    building's body: a cut along y. A mixed-name layer's content decides; a long closed annotation line has no
    exception."""
    from wenart.sheets import register as RG
    if case.startswith("frame"):
        reg = _dim_plan("", extra=[_closed("f1", -2, -2, 22, 14, case.split()[1])])
    elif case.startswith("paving"):
        reg = _dim_plan("", extra=[_closed("h1", -2, -2, 22, 14, "TARAMA", kind="HATCH")])
    else:
        reg = _dim_plan(case)
    cut = RG.cut_line([reg], SimpleNamespace(title={"text": "KESİT"}))
    assert cut is not None and cut["axis"] == "y" and cut.get("letter") == "A"
    if not case.startswith(("frame", "paving")):
        assert RG.mixed_layer(case) and not RG.annotation_layer(case)


@pytest.mark.parametrize("layer", ["DIM_WALL", "SECTION", "KESIT_DUVAR", "A-WALL-SECTION"])
def test_walls_on_a_mixed_or_section_layer_never_make_a_cut_of_two_interior_labels(layer):
    """Round 5b3 (C4, C10): walls on a mixed-name layer or on a layer named for the section cut: the walls still make
    the building (the half-outline test), and the longest wall with its end walls is no cut line (a cut line's arms are
    short): two interior labels give no cut."""
    from wenart.sheets import register as RG
    assert RG.cut_line([_labels_plan(layer)], SimpleNamespace(title={"text": "KESİT"})) is None


def test_walls_on_a_section_named_layer_still_frame_real_cut_letters():
    """Round 5b3 (C10): every wall on a layer named 'SECTION', a dimension chain on 'DIMH': the 'A' letters 0.7 m outside
    the walls are a cut along y (the body test keeps the section layer's walls)."""
    from wenart.sheets import register as RG
    cut = RG.cut_line([_dim_plan("DIMH", wall_layer="SECTION")], SimpleNamespace(title={"text": "KESİT"}))
    assert cut is not None and cut["axis"] == "y" and cut.get("letter") == "A"


# --------------------------------------------------------------------------------------------------------------------
# round 5b4 (28 Nov 2026): R07 g's section judgement as predict-and-compare; the case table every later change runs on
# --------------------------------------------------------------------------------------------------------------------

def _bld(x1, y1):
    return {"levels": [{"id": "L0", "elevation": 0.0, "ceiling_height": 2.7, "kind": "floor"},
                       {"id": "L1", "elevation": 3.0, "ceiling_height": 2.7, "kind": "floor"}],
            "walls": _walls("L0", 0, 0, x1, y1) + _walls("L1", 0, 0, x1, y1), "openings": [], "rooms": [],
            "furniture": []}


def _r07g_roof(eaves, mark, profile, cut=None, line=None, plan_mark=True, pct=30.0, outline=None, rtype="gable",
               axis="y", ridge_lines=None, confident=True):
    """A roof for the R07 g case table: drawn eaves, the ridge (the roof plan's mark when ``plan_mark``), the written
    ``pct`` slope, the section ``profile`` (along ``axis``) registered to the plan by its cut line at ``cut`` (the
    coordinate across the axis; ``line`` a skewed line's two ends) or not registered (``cut`` None)."""
    r = _roof_drawn(eaves, mark, pct, profile=profile, plan_ridge=plan_mark, outline=outline)
    r["type"] = rtype
    r["profile"]["cut_axis"] = axis
    if ridge_lines is not None:
        r["ridge_lines"] = ridge_lines
    if cut is not None:
        r["profile"]["cut"] = {"at": cut, "flipped": False}
        if line is not None:
            r["profile"]["cut"]["line"] = line
    if confident:
        _confident(r)
        if plan_mark:
            r["ridge_height"]["evidence"][0]["text"] = f"+{mark:.2f}"
    return r


def _skew_line(deg, x=10.0, y=5.0, half=8.0):
    a = math.radians(deg)
    return [[x - half * math.sin(a), y - half * math.cos(a)], [x + half * math.sin(a), y + half * math.cos(a)]]


L_WINGS = [[-0.5, -0.5], [20.5, -0.5], [20.5, 18.5], [10.5, 18.5], [10.5, 9.5], [-0.5, 9.5]]
L_WING_RIDGES = [[[-0.5, 4.5], [15.5, 4.5]], [[15.5, 4.5], [15.5, 18.5]]]
WING = [[-0.5, 5.8], [4.5, 7.3], [9.5, 5.8]]                              # a 10 m wing at 30 %
GABLE = [[-0.5, 5.8], [5.0, 7.45], [10.5, 5.8]]                           # the 21 x 11 m roof at 30 %, one-to-one
HIP_LONG = [[-0.5, 5.8], [5.0, 7.45], [15.0, 7.45], [20.5, 5.8]]          # ... cut along its ridge (hip ends)
OTHER_WING = [[0.0, 5.8], [5.5, 7.45], [11.0, 5.8]]                       # an 11 m wing beside a 21 m main roof
OVERHANG = [[-1.5, 5.5], [5.0, 7.45], [11.5, 5.5]]                        # the same roof drawn with a 1.5 m overhang
COMPOUND = [[-0.5, 5.8], [2.5, 6.7], [5.0, 6.95], [7.5, 6.7], [10.5, 5.8]]    # 16.7 degree eaves rafters, 11.8 overall
DORMER = [[-0.5, 5.8], [1.5, 6.955], [1.5, 7.555], [3.5, 7.955], [3.5, 8.109], [5.0, 8.975], [10.5, 5.8]]
FLAT_TOP = [[0, 5.0], [3.0, 6.0], [4.0, 7.55], [5.5, 7.55], [11, 5.0]]


def _uneven(right_end):
    return [[-0.5, 5.8], [5.0, 7.45], [right_end, round(7.45 - (right_end - 5.0) * 0.3, 3)]]


def _skewed(deg):
    k = 1.0 / math.cos(math.radians(deg))
    return [[-0.5 * k, 5.8], [5.0 * k, 7.45], [10.5 * k, 5.8]]


def _true_section(rect, line, eaves, slope, kind="hip", ridge_axis="x", n=400):
    """The drawn section of a uniform-pitch roof over the rectangle ``rect`` (x0, y0, x1, y1) cut along ``line`` (its
    two ends), s from where the line passes y = 0: the profile points between the outline crossings (round 5b5, the
    reviewer's true hip section)."""
    from shapely.geometry import LineString
    x0, y0, x1, y1 = rect
    (ax, ay), (bx, by) = line
    n_len = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / n_len, (by - ay) / n_len
    if uy < 0:
        ux, uy = -ux, -uy
    t0 = -ay / uy
    base = (ax + ux * t0, ay + uy * t0)
    pts = []
    for i in range(n + 1):
        s = -3 + (y1 - y0 + 6) / uy * i / n
        x, y = base[0] + ux * s, base[1] + uy * s
        if not (x0 - 1e-9 <= x <= x1 + 1e-9 and y0 - 1e-9 <= y <= y1 + 1e-9):
            continue
        d = min(x - x0, x1 - x, y - y0, y1 - y) if kind == "hip" else \
            (min(y - y0, y1 - y) if ridge_axis == "x" else min(x - x0, x1 - x))
        pts.append((round(s, 3), round(eaves + slope * d, 3)))
    return [[round(x, 3), round(z, 3)] for x, z in LineString(pts).simplify(0.003).coords]


def _hip_skew(cx, mark, ridge_lines=None):
    line = _skew_line(30, x=cx, y=5.0, half=9.0)
    prof = _true_section((-0.5, -0.5, 20.5, 10.5), line, 5.8, 0.3)
    return _roof_building(), _r07g_roof(5.8, mark, prof, cut=cx, line=line, rtype="hip", ridge_lines=ridge_lines)


# round 5b5 rows: L and T roofs whose narrower wing reaches the main ridge height (the reviewer's D1, B2, B3, T)
L_WEST = [[-0.5, -0.5], [20.5, -0.5], [20.5, 11.5], [7.5, 11.5], [7.5, 19.5], [-0.5, 19.5]]
L_WEST_RIDGES = [[[3.5, 5.5], [20.5, 5.5]], [[3.5, 5.5], [3.5, 19.5]]]
L_EAST = [[-0.5, -0.5], [20.5, -0.5], [20.5, 19.5], [12.5, 19.5], [12.5, 11.5], [-0.5, 11.5]]
L_EAST_RIDGES = [[[-0.5, 5.5], [16.5, 5.5]], [[16.5, 5.5], [16.5, 19.5]]]
T_CROSS = [[-0.5, -0.5], [20.5, -0.5], [20.5, 11.5], [14.5, 11.5], [14.5, 19.5], [6.5, 19.5], [6.5, 11.5], [-0.5, 11.5]]
T_CROSS_RIDGES = [[[-0.5, 5.5], [20.5, 5.5]], [[10.5, 5.5], [10.5, 19.5]]]
OPEN = "open point: the roof plan's ridge mark"
KEPT = "the drawn mark and eaves are built"
STOREY = "full storey"

# (case id, building, roof, expected ridge, expected pitch or None, texts a warning must hold, texts no warning holds).
# Round 5b5 (the coordinator: "A section that disagrees with the plan's ridge mark never changes the built roof. The roof
# keeps the drawn mark and the drawn eaves"): every built ridge is the drawn mark (within the section tolerance), the
# storey rule's (the written pitch from the drawn eaves: the eaves the mark and the written pitch give would sit under
# a full storey's ceiling) or, on an L built on its rectangle, the written pitch's where no pitch reaches the mark; a
# section more than 0.30 m off the mark is an open point, listed with both values, never a build change
R07G_CASES = [
    # c1 shapes: an L gable, the section across one 10 m wing of the same roof. Round 5c-A (A3 a, UL561, UL572): the
    # model builds one roof per part of the L (each ridge over its own 5 m half width; it built one roof over the
    # outline's rectangle, 8.65 m for the 6.40 mark): the 6.40 mark gives 6.8 degrees there, under the 10 a tiled roof
    # needs, so the written pitch from the drawn eaves builds 7.30, the section's own peak
    *[(f"L wing mark {m}", lambda m=m: (_bld(20, 18), _r07g_roof(5.8, m, WING, cut=5.0, outline=L_WINGS,
                                                                   ridge_lines=L_WING_RIDGES)), ridge, None, want, never)
      for m, ridge, want, never in ((7.30, 7.30, (), (OPEN,)),
                                    (6.40, 7.30, (OPEN, "conflict"), (KEPT,)),
                                    (9.20, 9.20, (OPEN, KEPT), ()))],
    # a hip roof cut along its ridge (a trapezoid) and across it
    *[(f"hip along mark {m}", lambda m=m: (_bld(20, 10), _r07g_roof(5.8, m, HIP_LONG, cut=5.0, rtype="hip", axis="x")),
       ridge, pitch, want, never) for m, ridge, pitch, want, never in (
        (7.45, 7.45, 16.7, (), (OPEN, "conflict")), (6.40, 7.45, 16.7, (OPEN, STOREY), (KEPT,)),
        (9.20, 9.20, 31.72, (OPEN, KEPT), ()))],
    # ... not registered: a trapezoid is no compound roof (each side's pitch to its first peak point is the text's)
    ("hip along mark 6.40 free", lambda: (_bld(20, 10), _r07g_roof(5.8, 6.40, HIP_LONG, rtype="hip", axis="x")),
     7.45, 16.7, (STOREY,), ("one roof over several", OPEN)),
    *[(f"hip across mark {m}", lambda m=m: (_bld(20, 10), _r07g_roof(5.8, m, GABLE, cut=10.0, rtype="hip")),
       ridge, pitch, want, never) for m, ridge, pitch, want, never in (
        (7.45, 7.45, 16.7, (), (OPEN, "conflict")), (6.40, 7.45, 16.7, (OPEN, STOREY), (KEPT,)),
        (9.20, 9.20, 31.72, (OPEN, KEPT), ()))],
    # a section skewed off the perpendicular (its cut line followed along its own direction)
    *[(f"skew {d} mark 6.40", lambda d=d: (_roof_building(), _r07g_roof(5.8, 6.40, _skewed(d), cut=10.0,
                                                                        line=_skew_line(d))),
       7.45, 16.7, (OPEN, STOREY), (KEPT,)) for d in (15, 25, 35)],
    # the two eaves at different heights (one side runs on, lower, on the same slope)
    *[(f"uneven right {e} mark {m}", lambda e=e, m=m: (_roof_building(), _r07g_roof(5.8, m, _uneven(e), cut=10.0)),
       ridge, pitch, want, never)
      for e in (11.5, 12.5, 13.5, 15.5) for m, ridge, pitch, want, never in (
        (7.45, 7.45, 16.7, (), (OPEN, "conflict")), (6.40, 7.45, 16.7, (OPEN, STOREY), (KEPT,)),
        (9.20, 9.20, 31.72, (OPEN, KEPT), ()))],
    *[(f"uneven left mark {m}", lambda m=m: (_roof_building(), _r07g_roof(5.8, m, [[-2.5, 5.2], [5.0, 7.45],
                                                                                    [10.5, 5.8]], cut=10.0)),
       7.45, 16.7, want, ()) for m, want in ((7.45, ()), (6.40, (OPEN, STOREY)))],
    # ... with the drawn eaves at the section's lower end (as heights.py writes them): the drawn eaves and mark are built
    # (13.5 / 6.40: the written pitch agrees with the drawn heights within 2 degrees and builds 6.55, within the section
    # tolerance of the mark)
    *[(f"uneven eaves-low {e} mark {m}", lambda e=e, m=m: (_roof_building(), _r07g_roof(
        round(7.45 - (e - 5.0) * 0.3, 3), m, _uneven(e), cut=10.0)), ridge, None, want, ())
      for e, m, ridge, want in ((12.5, 7.45, 7.45, ()), (12.5, 6.40, 6.40, (OPEN, KEPT)), (13.5, 7.45, 7.45, ()),
                                (13.5, 6.40, 6.55, (OPEN, KEPT)))],
    # a section through another, narrower roof part: registered inside the roof, beside it, or not registered
    *[(f"other part mark {m} {where}", lambda m=m, c=c: (_bld(20, 20), _r07g_roof(
        5.8, m, OTHER_WING, cut=c, outline=_rect(-0.5, -0.5, 20.5, 20.5), ridge_lines=[[[-0.5, 10.0], [20.5, 10.0]]])),
       m, pitch, (), (OPEN,))
      for m, pitch in ((8.95, 16.7), (9.475, 19.29)) for c, where in ((5.0, "inside"), (25.0, "beside"), (None, "free"))],
    # the misread mark of the same roof (a lower roof's ridge, a chimney top), the section one-to-one or overhanging:
    # 6.40 falls to the storey rule, 9.20 is built; both listed as open points
    *[(f"misread mark {m} {name}", lambda m=m, p=p: (_roof_building(), _r07g_roof(5.8, m, p, cut=10.0)),
       ridge, pitch, want, never) for m, ridge, pitch, want, never in (
        (6.40, 7.45, 16.7, (OPEN, STOREY), (KEPT,)), (9.20, 9.20, 31.72, (OPEN, KEPT), ()))
      for p, name in ((GABLE, "one-to-one"), (OVERHANG, "overhang"))],
    # ... not registered: the section never calls the mark wrong (9.20 stays; 6.40 falls to the storey rule)
    ("misread mark 9.20 free", lambda: (_roof_building(), _r07g_roof(5.8, 9.20, GABLE)), 9.20, None, (), (OPEN,)),
    ("misread mark 6.40 free", lambda: (_roof_building(), _r07g_roof(5.8, 6.40, GABLE)), 7.45, 16.7,
     (STOREY,), (OPEN,)),
    # round 5b5, D1: a section across a narrower wing at the main ridge height: the right mark 7.60 is built, no conflict
    ("D1 west wing at the main ridge", lambda: (_bld(20, 19), _r07g_roof(
        5.8, 7.6, [[-0.5, 5.8], [3.5, 7.6], [7.5, 5.8]], cut=15.0, outline=L_WEST, ridge_lines=L_WEST_RIDGES, axis="x")),
     7.60, None, (), (OPEN, "conflict")),
    # D2: a hip cut 30 degrees skewed near its end (the section's peak 7.26 m): the mark 7.45 at 16.7 degrees, no conflict
    ("D2 hip skewed near its end", lambda: _hip_skew(4.0, 7.45), 7.45, 16.7, (), (OPEN, "conflict")),
    # D5: a mark within 0.30 m of the section's peak is no open point; one just past it is (the mark built either way;
    # 7.60 and 7.65 give a pitch within 2 degrees of the written one, which builds 7.45 within the section tolerance)
    *[(f"D5 mark {m:.2f}", lambda m=m: (_roof_building(), _r07g_roof(5.8, m, GABLE, cut=10.0)), ridge, None, want, never)
      for m, ridge, want, never in ((7.60, 7.45, (), (OPEN,)), (7.65, 7.45, (), (OPEN,)), (7.70, 7.70, (), (OPEN,)),
                                    (7.20, 7.20, (), (OPEN,)), (7.74, 7.74, (), (OPEN,)),
                                    (7.76, 7.76, (OPEN, KEPT), ()), (7.14, 7.14, (OPEN, KEPT), ()))],
    # A: the hip cut 30 degrees skewed through x = 10, 4 and 2 (peaks 7.45, 7.26, 6.88), with and without a hip ridge line
    *[(f"A hip skew x {cx} mark {m}", lambda cx=cx, m=m: _hip_skew(cx, m), ridge, pitch, want, never)
      for cx in (10.0, 4.0, 2.0) for m, ridge, pitch, want, never in (
        (7.45, 7.45, 16.7, (), (OPEN, "conflict")), (6.40, 7.45, 16.7, (OPEN, STOREY), (KEPT,)),
        (9.20, 9.20, 31.72, (OPEN, KEPT), ()))],
    *[(f"A hip skew x {cx} ridge line", lambda cx=cx: _hip_skew(cx, 7.45, [[[5.0, 5.0], [15.0, 5.0]]]), 7.45, 16.7,
       (), (OPEN, "conflict")) for cx in (10.0, 4.0, 2.0)],
    # B2: an L whose 8 m wing reaches the 12 m main part's ridge 7.60, cut across the wing and across the main part
    ("B2 L across the wing", lambda: (_bld(20, 19), _r07g_roof(5.8, 7.6, [[12.5, 5.8], [16.5, 7.6], [20.5, 5.8]],
                                                               cut=15.0, outline=L_EAST, ridge_lines=L_EAST_RIDGES,
                                                               axis="x")), 7.60, None, (), (OPEN, "conflict")),
    ("B2 L across the main part", lambda: (_bld(20, 19), _r07g_roof(5.8, 7.6, [[-0.5, 5.8], [5.5, 7.6], [11.5, 5.8]],
                                                                    cut=5.0, outline=L_EAST, ridge_lines=L_EAST_RIDGES,
                                                                    axis="y")), 7.60, None, (), (OPEN, "conflict")),
    # T: a T whose 8 m cross wing reaches the main ridge 7.60, cut across the cross wing
    ("T across the cross wing", lambda: (_bld(20, 19), _r07g_roof(5.8, 7.6, [[6.5, 5.8], [10.5, 7.6], [14.5, 5.8]],
                                                                  cut=16.0, outline=T_CROSS, ridge_lines=T_CROSS_RIDGES,
                                                                  axis="x")), 7.60, None, (), (OPEN, "conflict")),
    # B3: the west wing of D1 as a gable and as a hip, the right mark 7.60 and a mark 7.00 the section disagrees with
    *[(f"B3 west wing {rt} mark {m}", lambda m=m, rt=rt: (_bld(20, 19), _r07g_roof(
        5.8, m, [[-0.5, 5.8], [3.5, 7.6], [7.5, 5.8]], cut=15.0, outline=L_WEST,
        ridge_lines=L_WEST_RIDGES if rt == "gable" else [], axis="x", rtype=rt)), m, None, want, never)
      for rt in ("gable", "hip") for m, want, never in ((7.6, (), (OPEN,)), (7.0, (OPEN, KEPT), ()))],
    # an off-centre flat ridge, no roof plan mark: the drawn heights win, listed with the values built
    *[(f"flat top conf {c}", lambda c=c: (_roof_building(), _r07g_roof(5.0, 7.55, FLAT_TOP, plan_mark=False, pct=33.0,
                                                                         confident=c)),
       7.55, 24.87, ("the drawn heights win",), ()) for c in (False, True)],
    # a dormer drawn in the section: only the eaves-side rafters vote
    ("dormer", lambda: (_roof_building(), _r07g_roof(5.8, 8.975, DORMER, plan_mark=False, pct=20.0, confident=False)),
     8.975, 30.0, (), ("several",)),
    # a compound section (eaves rafters at the text, a lower peak): one roof over several drawn roofs, any outline
    *[(f"compound {name} {rtype} conf {c}", lambda o=o, rtype=rtype, c=c: (_roof_building(), _r07g_roof(
        5.8, 6.95, COMPOUND, plan_mark=False, outline=o, rtype=rtype, confident=c,
        ridge_lines=[] if rtype == "hip" else None)), 6.95, None, (), ())
      for name, o in (("rect", None), ("L", L_OUTLINE)) for rtype in ("gable", "hip") for c in (False, True)],
    # ... registered (round 5b5: real15's cut line is found now): a section that fits no candidate, or whose cut line
    # crosses no part of this roof, keeps the listing; the build is the same
    *[(f"compound {name} {rtype} cut {cut}", lambda o=o, rtype=rtype, cut=cut: (_roof_building(), _r07g_roof(
        5.8, 6.95, COMPOUND, cut=cut, plan_mark=False, outline=o, rtype=rtype,
        ridge_lines=[] if rtype == "hip" else None)), 6.95, None, ("one roof over several",), (OPEN,))
      for name, o in (("rect", None), ("L", L_OUTLINE)) for rtype in ("gable", "hip") for cut in (10.0, 25.0)],
    # the real readings (their roof and the levels, walls and openings of the storey under it, read on this code):
    # real06's registered section draws several roofs (no span: a note); real15's section is not registered
    ("real06", lambda: _real_roof("real06"), 7.554, 18.3, ("its drawn profile is not one roof surface",),
     (OPEN, "several")),
    ("real15", lambda: _real_roof("real15"), 6.95, 6.47, ("one roof over several drawn roofs", "not registered"),
     (OPEN,)),
]


def _real_roof(project):
    import json as _json
    from pathlib import Path as _Path
    data = _json.loads((_Path(__file__).parent / "fixtures" / "r07g_roofs_20261128.json").read_text(encoding="utf-8"))
    return copy.deepcopy(data[project]["building"]), copy.deepcopy(data[project]["roof"])


def _built_in(text):
    """The eaves, ridge and pitch a listing names as built."""
    import re as _re
    m = _re.search(r"eaves (\d+\.\d+) m, ridge (\d+\.\d+) m(?:, pitch (\d+\.\d+) degrees)?", text)
    return None if m is None else (float(m.group(1)), float(m.group(2)), None if m.group(3) is None else
                                   float(m.group(3)))


@pytest.mark.parametrize("case", R07G_CASES, ids=[c[0] for c in R07G_CASES])
def test_r07g_case_table(case):
    """Round 5b4 (the coordinator: "Build a parametrized R07 g case table test with every case seen so far, all passing
    at once"): the ridge and pitch built for every roof shape and section seen in rounds 5b-5b5, the listings expected
    or ruled out, and every R07 g listing names the eaves, ridge and pitch actually built. Round 5b5: a section never
    calls the mark the wrong reading any more (it is listed as an open point), and its peak is never carried beyond
    the section."""
    from wenart.blender import roof as RF
    _cid, make, ridge, pitch, want, never = case
    b, r = make()
    d = RF.derive(r, b)
    assert d["ridge_z"] == pytest.approx(ridge, abs=0.02)
    if pitch is not None:
        assert d["pitches"][0] == pytest.approx(pitch, abs=0.1)
    texts = [w for w in d["warnings"] if "(R07 g)" in w] + [str(n) for n in d.get("notes") or [] if "(R07 g)" in str(n)]
    for t in want:
        assert any(t in w for w in texts), (t, texts)
    for t in never + ("the mark is the wrong reading",):
        assert not any(t in w for w in texts), (t, texts)
    for w in d["warnings"]:
        got = _built_in(w) if "(R07 g)" in w else None
        if got is not None:
            assert got[0] == pytest.approx(d["eaves_z"], abs=0.001) and got[1] == pytest.approx(d["ridge_z"], abs=0.001)
            if got[2] is not None:
                assert got[2] == pytest.approx(d["pitches"][0], abs=0.05)


def _cut_line_plan(layer="KESIT", arm=4.5, one_poly=False):
    """A 12 x 8 m plan (double-line walls on DUVAR) with a section cut line across y = 4 from x = -2 to 14 on ``layer``,
    its arms ``arm`` long at both ends (as lines or one polyline), the letters 'A' at its ends."""
    ents = [_line(k, a, c, "DUVAR") for k, (a, c) in {
        "w1": ((0, 0), (12, 0)), "w2": ((12, 0), (12, 8)), "w3": ((12, 8), (0, 8)), "w4": ((0, 8), (0, 0)),
        "w5": ((6, 0), (6, 8)), "i1": ((0.2, 0.2), (11.8, 0.2)), "i2": ((11.8, 0.2), (11.8, 7.8)),
        "i3": ((11.8, 7.8), (0.2, 7.8)), "i4": ((0.2, 7.8), (0.2, 0.2))}.items()]
    a, b = (-2.0, 4.0), (14.0, 4.0)
    if one_poly:
        pts = [(a[0], a[1] + arm), a, b, (b[0], b[1] + arm)]
        st = Stroke(id="c0", kind="polyline", pts=pts, layer=layer)
        ents.append(Ent(id="c0", kind="LWPOLYLINE", layer=layer, box=(-2.0, 4.0, 14.0, 4.0 + arm), strokes=[st]))
    else:
        ents += [_line("c0", a, b, layer), _line("c1", a, (a[0], a[1] + arm), layer),
                 _line("c2", b, (b[0], b[1] + arm), layer)]
    texts = [_txt("m0", "A", a[0] - 0.4, a[1] - 0.4, 0.3), _txt("m1", "A", b[0] + 0.4, b[1] - 0.4, 0.3)]
    return Region(id="r9", file="x.dxf", sheet=_sheet(), box=(-8, -8, 20, 16), geometry_box=(-8, -8, 20, 16),
                  ents=ents, texts=texts, metres_per_unit=1.0, transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


@pytest.mark.parametrize("layer,arm,one_poly", [("KESIT", 2.5, False), ("KESIT HATTI", 4.5, False),
                                                ("SECTION-LINE", 4.5, True), ("KESIT", 0.8, True)])
def test_a_cut_line_is_told_by_its_form_not_by_its_arms_length(layer, arm, one_poly):
    """Round 5b4 (M2: round 5b3's cap of 2 m on the arms lost real cut lines with 2.5-4.5 m arms): a cut line is an open
    line crossing the building's outline with both ends outside it, whatever its arms' length; its two ends are kept in
    the building frame. Walls on a section-named layer still make no cut (they lie on the outline)."""
    from wenart.sheets import register as RG
    cut = RG.cut_line([_cut_line_plan(layer, arm, one_poly)], SimpleNamespace(title={"text": "A-A KESİTİ"}))
    assert cut is not None and cut["axis"] == "x" and cut["at"] == pytest.approx(4.0) and cut["letter"] == "A"
    assert cut["line"] == [[-2.0, 4.0], [14.0, 4.0]]
    assert RG.cut_line([_labels_plan("SECTION")], SimpleNamespace(title={"text": "KESİT"})) is None


def _closed_poly(eid, pts, layer, kind="LWPOLYLINE"):
    st = Stroke(id=eid, kind="polyline", pts=[tuple(p) for p in pts], layer=layer, closed=True)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return Ent(id=eid, kind=kind, layer=layer, box=(min(xs), min(ys), max(xs), max(ys)), strokes=[st])


def _ring(eid, c, r, layer, n=24):
    return _closed_poly(eid, [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n))
                              for k in range(n)], layer)


def _m2_region(extra, texts):
    """The reviewer's M2 plan: a 12 x 8 m double-line plan on DUVAR with a partition at x = 6 (round 5b5)."""
    ents = [_line(k, a, c, "DUVAR") for k, (a, c) in {
        "w1": ((0, 0), (12, 0)), "w2": ((12, 0), (12, 8)), "w3": ((12, 8), (0, 8)), "w4": ((0, 8), (0, 0)),
        "w5": ((6, 0.2), (6, 7.8)), "w6": ((6.2, 0.2), (6.2, 7.8)), "i1": ((0.2, 0.2), (11.8, 0.2)),
        "i2": ((11.8, 0.2), (11.8, 7.8)), "i3": ((11.8, 7.8), (0.2, 7.8)), "i4": ((0.2, 7.8), (0.2, 0.2))}.items()]
    return Region(id="r9", file="x.dxf", sheet=_sheet(), box=(-8, -8, 20, 16), geometry_box=(-8, -8, 20, 16),
                  ents=ents + extra, texts=texts, metres_per_unit=1.0,
                  transform_to_building=[1.0, 0.0, 0.0, 0.0, 1.0, 0.0])


def _m2_lookalikes():
    """The reviewer's M2 lookalikes (round 5b5): lines on cut-named layers that cross the plan and are no cut line."""
    out = {}
    for lay in ("AKS", "KESIT AKS", "SECTION GRID", "KESIT"):
        for word in ("A", "1"):
            out[f"grid line and bubbles on {lay}, labels {word}"] = lambda lay=lay, word=word: _m2_region(
                [_line("g0", (-2.0, 4.0), (14.0, 4.0), lay), _ring("b0", (-2.4, 4.0), 0.4, lay),
                 _ring("b1", (14.4, 4.0), 0.4, lay)], [_txt("ta", word, -2.4, 4.0, 0.3), _txt("tb", word, 14.4, 4.0, 0.3)])
        out[f"grid line and end ticks on {lay}"] = lambda lay=lay: _m2_region(
            [_line("g0", (-2.0, 4.0), (14.0, 4.0), lay), _line("k0", (-2.0, 3.8), (-2.0, 4.2), lay),
             _line("k1", (14.0, 3.8), (14.0, 4.2), lay)], [])
    for lay in ("KESIT_OLCU", "SECTION-DIMS", "KESIT"):
        tick = [_line(f"k{k}", (x - 0.15, 3.85), (x + 0.15, 4.15), lay) for k, x in enumerate((0.0, 6.0, 12.0))]
        for name, (x0, x1), (y0, y1) in (("0..12", (0.0, 12.0), (3.0, 4.5)), ("-1..13", (-1.0, 13.0), (3.0, 4.5)),
                                         ("0..12 extension lines 0.1 past it", (0.0, 12.0), (0.25, 4.1))):
            out[f"dimension line {name} on {lay}"] = lambda lay=lay, x0=x0, x1=x1, y0=y0, y1=y1, tick=tick: _m2_region(
                [_line("d0", (x0, 4.0), (x1, 4.0), lay)] + tick
                + [_line(f"e{k}", (x, y0), (x, y1), lay) for k, x in enumerate((0.0, 6.0, 12.0))],
                [_txt("t1", "600", 3.0, 4.2, 0.2), _txt("t2", "600", 9.0, 4.2, 0.2)])
    for lay in ("KESIT_TARAMA", "SECTION HATCH"):
        out[f"closed hatch boundary on {lay}"] = lambda lay=lay: _m2_region(
            [_closed_poly("h0", [(1.0, 1.0), (11.0, 1.0), (11.0, 7.0), (1.0, 7.0)], lay),
             _line("x1", (3.0, 0.5), (3.0, 7.5), "MOBILYA"), _line("x2", (9.0, 0.5), (9.0, 7.5), "MOBILYA")], [])
        out[f"site hatch boundary on {lay}"] = lambda lay=lay: _m2_region(
            [_closed_poly("h0", [(-3.0, -3.0), (15.0, -3.0), (15.0, 11.0), (-3.0, 11.0)], lay),
             _line("p1", (-4.0, 2.0), (16.0, 2.0), "PEYZAJ"), _line("p2", (-4.0, 6.0), (16.0, 6.0), "PEYZAJ")], [])
    out["counter run line on KESIT MOBILYA"] = lambda: _m2_region(
        [_line("f0", (0.5, 3.0), (11.5, 3.0), "KESIT MOBILYA"), _line("f1", (0.5, 3.0), (0.5, 2.4), "KESIT MOBILYA"),
         _line("f2", (11.5, 3.0), (11.5, 2.4), "KESIT MOBILYA")], [])
    return out


M2_LOOKALIKES = _m2_lookalikes()


def _plain_cut_layer(reg):
    """The same region with every cut-named or axis layer renamed 'KESIT' (only the form tells then)."""
    from wenart.sheets import register as RG
    for e in reg.ents:
        if RG.CUT_LAYER_RE.search(e.layer.upper()) or e.layer.upper().startswith("AKS"):
            e.layer = "KESIT"
            for st in e.strokes:
                st.layer = "KESIT"
    return reg


@pytest.mark.parametrize("plain", [False, True])
@pytest.mark.parametrize("title", ["A-A KESİTİ", "KESİT"])
@pytest.mark.parametrize("name", sorted(M2_LOOKALIKES))
def test_m2_lookalikes_crossing_the_plan_are_no_cut_line(name, title, plain):
    """Round 5b5 (M2, the reviewer's m2_lookalikes: even 888c9f99 and 160b675b took several for cuts): a grid line with
    its bubbles or end ticks, a dimension line with its extension lines and ticks, a closed hatch boundary and a counter
    line on a cut-named layer are no cut line, by the layer name's other role and, on a plain 'KESIT' layer, by their
    form alone."""
    from wenart.sheets import register as RG
    reg = M2_LOOKALIKES[name]()
    if plain:
        reg = _plain_cut_layer(reg)
    assert RG.cut_line([reg], SimpleNamespace(title={"text": title})) is None


@pytest.mark.parametrize("title", ["KESİT", "A-A KESİTİ"])
@pytest.mark.parametrize("grid", [0, 2, 3])
@pytest.mark.parametrize("layer", ["SECTION", "KESIT"])
def test_m2_walls_on_a_cut_named_layer_with_the_axis_grid_give_no_cut(layer, grid, title):
    """Round 5b5 (M2, the reviewer's m2_walls_grid: walls on 'SECTION' or 'KESIT' with two axis lines on 'AKS' made a cut
    of the longest wall in round 5b4; 888c9f99 gave None): the axis lines are no crossing of the building, and the
    wall has no cut letter or arrowhead at its ends."""
    from wenart.sheets import register as RG
    reg = _labels_plan(layer)
    reg.ents.extend(_line(f"ax{k}", (x, -2.0), (x, 14.0), "AKS") for k, x in enumerate([3.0, 13.0, 17.0][:grid]))
    assert RG.cut_line([reg], SimpleNamespace(title={"text": title})) is None


@pytest.mark.parametrize("arrow", [True, False])
def test_a_section_mark_beside_the_line_with_its_filled_arrow_names_the_cut(arrow):
    """Round 5b5 (M2; the form real06's plan draws): a cut line on 'kesit çizgisi' whose ends carry the section mark on
    'kesit yazısı', a 0.27 m circle beside the line with the letter in it and a filled arrow (a HATCH) at the end; a
    two-digit position number nearer than 1 m is not the cut's letter. Without the arrow the letter in the circle is a
    grid label: no mark at the ends, no cut."""
    from wenart.sheets import register as RG
    ents, texts = [], []
    a, b = (-2.0, 4.0), (14.0, 4.0)
    ents.append(_line("c0", a, b, "kesit çizgisi"))
    for k, (x, sgn) in enumerate(((a[0], 1.0), (b[0], -1.0))):
        cx = x + sgn * 0.23
        ents.append(_ring(f"m{k}", (cx, 4.0 - 0.2), 0.135, "kesit yazısı", n=64))
        texts.append(Txt(id=f"l{k}", text="A", box=(cx - 0.05, 3.71, cx + 0.05, 3.84), height=0.13,
                         layer="kesit yazısı"))
        if arrow:
            ents.append(_closed_poly(f"h{k}", [(x, 3.94), (x + sgn * 0.46, 3.94), (x + sgn * 0.23, 3.54)],
                                     "kesit yazısı", kind="HATCH"))
    texts.append(Txt(id="p0", text="70", box=(-1.4, 4.4, -1.2, 4.6), height=0.2, layer="POZ"))
    reg = _m2_region(ents, texts)
    cut = RG.cut_line([reg], SimpleNamespace(title={"text": "KESİT"}))
    if arrow:
        assert cut is not None and cut["letter"] == "A" and cut["at"] == pytest.approx(4.0)
    else:
        assert cut is None


@pytest.mark.parametrize("layer,words", [("DUVAR_KOT0", ["+0.00", "+0.00"]), ("AKS_DUVAR", ["1", "2", "3"]),
                                         ("DUVAR-OLCU", ["20", "25"]), ("KESIT_DUVAR", ["+3.00"])])
def test_a_few_number_texts_never_make_a_wall_layer_a_dimension_layer(layer, words):
    """Round 5b4 (M3: one level mark on a wall layer with a mixed name made layer_content call it a dimension layer, and
    its walls left the cut letters' body and the outline it is checked against): the texts count by their share of the
    layer's content; two interior labels give no cut."""
    from wenart.sheets import register as RG
    reg = _labels_plan(layer)
    reg.texts.extend(Txt(id=f"n{k}", text=w, box=(3 + 2 * k, 2.0, 3.5 + 2 * k, 2.3), height=0.3, layer=layer)
                     for k, w in enumerate(words))
    assert RG.layer_content(reg, 1.0)[layer] == "strokes"
    assert RG.cut_line([reg], SimpleNamespace(title={"text": "KESİT"})) is None


@pytest.mark.parametrize("inset", [0.40, 0.55])
def test_a_ring_drawn_inside_the_kept_outline_gets_no_second_parapet_beside_it(inset):
    """Round 5b4 (M4: a ring drawn 0.3-0.55 m inside the kept outline got an inferred 11.8 m parapet 20 cm beside the
    drawn one): an edge stretch running along a drawn parapet within the old band (0.30 m plus the parapet's thickness
    from its outer face) is already built; no kept parapet runs parallel to a drawn one within 1 m."""
    from shapely.geometry import LineString, Polygon
    from wenart.sheets import to_building as TB
    outer = Polygon(_rect(0, inset, 12, 10))
    inner = outer.buffer(-0.2, join_style=2)
    cands = [{"layer": "PARAPET", "area_m2": round(q.area, 3), "points": [list(c) for c in list(q.exterior.coords)[:-1]]}
             for q in (outer, inner)]
    b = _terrace_building([_room("r_L6_bed", "L6", _rect(0.3, 0.3, 11.7, 4), "bedroom", "YATAK ODASI")])
    b["slabs"][0]["outline"] = _rect(0, 0, 12, 10)
    ring = TB.drawn_ring(b, {"levels": [{"id": "L7", "edge_rings": cands}], "regions": []}, b["levels"][1],
                         [Polygon(_rect(4, 4, 8, 7))], lambda *a: None)
    TB._edge_parapets(b, b["levels"][1], 1.1, "assumed", ring=ring)
    pars = [w for w in b["walls"] if w.get("parapet")]
    kept = [w for w in pars if w.get("rule") == "roof_terrace_ring_kept"]
    drawn = [w for w in pars if w.get("rule") == "roof_terrace_ring"]

    def seg(w):
        return LineString([w["start"][:2], w["end"][:2]])

    def ang(w):
        return math.degrees(math.atan2(w["end"][1] - w["start"][1], w["end"][0] - w["start"][0])) % 180.0
    for k in kept:
        for d in drawn:
            dd = abs(ang(k) - ang(d))
            assert not (min(dd, 180.0 - dd) <= 10.0 and seg(k).length > 1.0 and seg(k).hausdorff_distance(seg(d)) < 1.0)
