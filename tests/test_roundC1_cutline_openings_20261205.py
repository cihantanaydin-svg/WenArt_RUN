"""Round C1 (5 Dec 2026): the openings' cut lines (``wenart.ingest.generic.cut_lines``, rule ``cut_line_openings``,
audit id RC1-CUTLINE; real17's shower doors).

A drawing may mark every opening with a pair of cut lines on the two wall faces, jamb to jamb, on a layer the wall
reader joins to the walls. A lone pair of them with no gap read inside is read as a piece of wall and closes the
opening. The rule learns the convention from the drawing (a census of the layer's pairs against the read openings) and
opens the lone pair as the opening it is. Code-built cases (walls as face lines on one layer, the openings' cut-line
pairs on a second one); the real17 reading at the end is skipped without the DWG converter.
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path

import pytest

from wenart.ingest import rule_guards as RG
from wenart.ingest.generic import cut_lines as CL
from wenart.ingest.generic import openings as O
from wenart.ingest.generic.model import Stroke
from wenart.ingest.model import OpeningItem, WallItem

ROOT = Path(__file__).resolve().parents[1]
CUT = "duvar-kesim"
T = 0.12                                     # the wall's thickness: faces at y = +-0.06


def _line(sid, layer, a, b):
    return Stroke(id=sid, kind="line", layer=layer, pts=[a, b])


def _rect(sid, layer, x0, y0, x1, y1):
    return Stroke(id=sid, kind="polyline", layer=layer, pts=[(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True)


def _wall(x0=0.0, x1=14.0, y=0.0):
    return WallItem(start=(x0, y), end=(x1, y), thickness=T, box=[x0, y - T / 2, x1, y + T / 2], entity="W1",
                    evidence={"method": "vector"})


def _op(kind, x, w, y=0.0):
    return OpeningItem(kind=kind, width=w, center=(x, y), rotation_deg=0.0, box=[x - w / 2, y - 0.1, x + w / 2, y + 0.1],
                       entity=f"{kind}{x}", evidence={"method": "vector", "confidence": 0.9})


def _pair(sid, x0, x1, layer=CUT):
    return [_line(f"{sid}a", layer, (x0, T / 2), (x1, T / 2)), _line(f"{sid}b", layer, (x0, -T / 2), (x1, -T / 2))]


def _faces(sid, x0, x1, layer="DUVAR"):
    return _pair(sid, x0, x1, layer)


XS = (1.5, 3.5, 5.5, 7.5, 9.5)               # five read openings, 0.9 m wide, jambs 0.45 m either side of the centre
LONE = (11.0, 11.8)                          # the lone span: 0.80 m


def _plan(n_openings=5, lone=True, leaf=True, faces_through=False, extra=(), layer=CUT, windows_at=()):
    """A wall of face lines on DUVAR with a gap at each opening (``n_openings`` of ``XS``, each with its pair of cut
    lines on ``layer``) and a lone span ``LONE`` closed by a lone pair of cut lines, with a sliding leaf beside the
    wall; the faces stop at the span's ends (or run through it with ``faces_through``)."""
    walls = [_wall()]
    strokes, openings = [], []
    cuts = []
    for k, x in enumerate(XS[:n_openings]):
        openings.append(_op("window" if x in windows_at else "door", x, 0.9))
        strokes += _pair(f"c{k}", x - 0.45, x + 0.45, layer)
        cuts.append((x - 0.45, x + 0.45))
    if lone:
        strokes += _pair("lone", LONE[0], LONE[1], layer)
        cuts.append(LONE)
    cuts.sort()
    cur = 0.0
    for k, (a, b) in enumerate(cuts):
        if a > cur:
            strokes += _faces(f"f{k}", cur, a)
        cur = b
    strokes += _faces("flast", cur, 14.0)
    if faces_through:
        strokes += _faces("through", LONE[0] - 0.05, LONE[1] + 0.05)
    if leaf:
        strokes.append(_rect("leaf", "kapi", 11.2, 0.10, 12.24, 0.14))
    strokes += list(extra)
    return walls, openings, strokes


def _read(walls, openings, strokes, hints=None, owned=()):
    return CL.read_spans(walls, openings, strokes, {s.id for s in strokes if s.layer != "kapi"}, set(owned), "t.dxf", 1,
                         1.0, hints)


HINT = [((11.4, 0.4), "the door word 'SÜRGÜ KAPI'")]


# ------------------------------------------------------------------------------------------ (a) the rule
def test_a_the_census_finds_the_cut_line_layer_and_the_lone_pair_with_its_leaf_becomes_a_sliding_door():
    res = _read(*_plan(), hints=HINT)
    assert res.openings is not None and len(res.openings) == 6
    new = res.openings[-1]
    assert new.kind == "door" and new.operation == "sliding" and new.width == pytest.approx(0.80)
    assert new.center == pytest.approx((11.4, 0.0), abs=0.01) and new.rotation_deg == pytest.approx(0.0)
    row = next(r for r in res.census if r["layer"] == CUT)
    assert row["is_cut_layer"] and row["pairs_on_openings"] == 5 and row["pairs_elsewhere"] == 1
    assert row["strokes_on"] == 10 and row["strokes_elsewhere"] == 2 and row["share"] == pytest.approx(10 / 12, abs=1e-3)
    assert res.owned >= {"lonea", "loneb", "leaf"}                       # the opening owns its strokes
    assert any("opening cut-line layer" in n for n in res.notes) and any("opened" in n for n in res.notes)


def test_a_a_window_symbol_in_the_lone_span_makes_a_window_and_a_bare_span_an_unverified_opening():
    walls, openings, strokes = _plan(leaf=False)
    glass = [_line("g1", "PENCERE", (LONE[0], 0.0), (LONE[1], 0.0)),
             _line("g2", "PENCERE", (LONE[0], 0.04), (LONE[1], 0.04)),
             _line("g3", "PENCERE", (LONE[0], -0.04), (LONE[1], -0.04))]
    res = _read(walls, openings, strokes + glass)
    assert res.openings is not None and res.openings[-1].kind == "window"
    res = _read(walls, openings, strokes)                                # nothing drawn in or beside it
    new = res.openings[-1]
    assert new.kind == "opening" and new.status == "unverified" and new.evidence["confidence"] <= 0.5
    res = _read(walls, openings, strokes, hints=HINT)                    # a door word near it, no leaf
    new = res.openings[-1]
    assert new.kind == "door" and new.status == "unverified" and "SÜRGÜ KAPI" in new.evidence["note"]


# ------------------------------------------------------------------------------------------ (b) the minimum and the share
def test_b_below_the_minimum_count_nothing_changes():
    res = _read(*_plan(n_openings=3), hints=HINT)
    assert res.openings is None and res.opened == []
    row = next(r for r in res.census if r["layer"] == CUT)
    assert row["pairs_on_openings"] == 3 and not row["is_cut_layer"]
    assert CL.MIN_PAIRS == 4 and CL.MIN_SHARE == 0.80


def test_b_below_the_share_nothing_changes():
    """Five pairs on openings, but the layer draws long lines elsewhere too (it is used for walls)."""
    more = [_line(f"x{k}", CUT, (0.0, 4.0 + k), (6.0, 4.0 + k)) for k in range(8)]
    res = _read(*_plan(extra=more), hints=HINT)
    assert res.openings is None
    row = next(r for r in res.census if r["layer"] == CUT)
    assert row["pairs_on_openings"] == 5 and row["share"] < CL.MIN_SHARE and not row["is_cut_layer"]


# ------------------------------------------------------------------------------------------ (c) partitions stay wall
def test_c_a_layer_whose_pairs_are_partitions_elsewhere_stays_wall():
    parts = []
    for k in range(8):                                       # eight partitions of the layer, each a pair of faces
        y = 3.0 + 1.5 * k
        parts += [_line(f"p{k}a", "PART", (0.0, y), (4.0, y)), _line(f"p{k}b", "PART", (0.0, y + 0.1), (4.0, y + 0.1))]
    walls, openings, strokes = _plan(layer="PART", extra=parts)
    res = _read(walls, openings, strokes, hints=HINT)
    assert res.openings is None and res.opened == []
    row = next(r for r in res.census if r["layer"] == "PART")
    assert row["pairs_on_openings"] == 5 and row["pairs_elsewhere"] >= 8 and not row["is_cut_layer"]


# ------------------------------------------------------------------------------------------ (d) nothing without a pair
def test_d_a_leaf_beside_a_continuous_wall_opens_nothing():
    walls, openings, strokes = _plan(lone=False)
    strokes += _faces("cont", 10.0, 14.0)                    # the faces run on where the lone span would be
    res = _read(walls, openings, strokes, hints=HINT)
    assert res.openings is None and res.opened == [] and res.refused == []


def test_d_wall_material_of_another_layer_along_the_pair_keeps_the_wall():
    res = _read(*_plan(faces_through=True), hints=HINT)
    assert res.openings is None
    assert res.refused and "runs along or across" in res.refused[0]["why"]


def test_d_a_pair_between_no_wall_ends_or_on_no_wall_is_left_alone():
    walls, openings, strokes = _plan()
    strokes = [s for s in strokes if not s.id.startswith(("f", "flast"))]       # no wall face ends at the pair
    strokes += _faces("a", 0.0, 0.5) + _faces("b", 13.0, 14.0)                  # (far away wall material only)
    res = _read(walls, openings, strokes, hints=HINT)
    assert res.openings is None and "no two wall ends" in res.refused[0]["why"]
    walls, openings, strokes = _plan()
    res = _read([_wall(0.0, 9.0)], openings, strokes, hints=HINT)               # no wall carries the lone pair
    assert res.openings is None and "no wall of the reading carries it" in res.refused[0]["why"]


def test_d_an_opening_read_there_already_is_not_made_twice():
    walls, openings, strokes = _plan()
    res = _read(walls, openings + [_op("door", 11.4, 0.8)], strokes, hints=HINT)        # on the span: the pair is the census's
    assert res.openings is None and res.refused == []
    openings.append(_op("door", 11.1, 1.0))                                         # off its jambs: read there already
    res = _read(walls, openings, strokes, hints=HINT)
    assert res.openings is None and "read there already" in res.refused[0]["why"]


# ------------------------------------------------------------------------------------------ (e) the switch
def test_e_the_switch_keeps_the_old_reading(monkeypatch):
    assert "cut_line_openings" in RG.RULES and RG.RULES["cut_line_openings"][0] == ("RC1-CUTLINE",)
    assert "cut_line_openings" not in RG.STAGED                              # on by default
    assert RG.active("cut_line_openings")
    for name in ("cut_line_openings", "RC1-CUTLINE"):
        monkeypatch.setenv("WENART_RULES_OFF", name)
        assert not RG.active("cut_line_openings")
        res = _read(*_plan(), hints=HINT)
        assert res.openings is None and res.census == [] and res.opened == []
    monkeypatch.delenv("WENART_RULES_OFF")
    assert _read(*_plan(), hints=HINT).openings is not None
    # the brief's rules_off (a building dict) and the code's OFF set stop it the same way
    assert RG.switched_off("cut_line_openings", {"project": {"brief": {"rules_off": ["cut_line_openings"]}}})


# ------------------------------------------------------------------------------------------ (f) the evidence
def test_f_the_new_opening_carries_its_evidence():
    res = _read(*_plan(), hints=HINT)
    ev = res.openings[-1].evidence
    assert ev["rule"] == "cut_line_opening" and ev["rule_id"] == "RC1-CUTLINE" and ev["decided_by"] == "rule"
    assert ev["method"] == "vector" and ev["file"] == "t.dxf" and ev["page"] == 1
    assert sorted(ev["cut_lines"]) == ["lonea", "loneb"] and ev["cut_line_layer"] == CUT
    assert ev["census"] == {"pairs_on_openings": 5, "pairs_elsewhere": 1, "share": pytest.approx(0.833, abs=1e-3)}
    assert ev["margin"] == pytest.approx(0.833, abs=1e-3) and ev["confidence"] <= ev["margin"]
    assert ev["entity"] == "leaf" and "0.80 m" in ev["reason"] and "SÜRGÜ KAPI" in ev["reason"]
    assert "run on" in ev["reason"] or "runs on" in ev["reason"]
    rec = res.opened[0]
    assert rec["width"] == pytest.approx(0.8) and rec["operation"] == "sliding"


def test_f_the_walls_and_the_other_openings_are_never_changed():
    walls, openings, strokes = _plan()
    before = [(w.start, w.end, w.thickness) for w in walls], [(o.kind, o.center, o.width) for o in openings]
    res = _read(walls, openings, strokes, hints=HINT)
    assert res.openings[:5] == openings and ([(w.start, w.end, w.thickness) for w in walls],
                                             [(o.kind, o.center, o.width) for o in openings]) == before


def test_f_an_angled_or_arced_stroke_and_a_stroke_off_the_walls_are_no_census_material():
    walls, openings, strokes = _plan()
    arc = Stroke(id="arc", kind="curve", layer=CUT, pts=[(0, 0), (1, 1), (2, 0)], arc={"center": (1, 0), "radius": 1})
    res = _read(walls, openings, strokes + [arc])
    assert res.openings is not None                                           # the arc is skipped
    ids = {s.id for s in strokes} - {"lonea", "loneb"}                        # the lone pair was never wall material
    res = CL.read_spans(walls, openings, strokes, ids, set(), "t.dxf", 1, 1.0, HINT)
    assert res.openings is None


# ------------------------------------------------------------------------------------------ the pair finder
def test_pairs_are_parallel_equal_ended_and_a_wall_thick_apart():
    segs = [CL.Seg("L", "h", 0.0, 1.0, 2.0, "a"), CL.Seg("L", "h", 0.12, 1.02, 1.95, "b"),     # a pair
            CL.Seg("L", "h", 3.0, 1.0, 2.0, "c"), CL.Seg("L", "h", 3.9, 1.0, 2.0, "d"),         # 0.9 m apart: none
            CL.Seg("L", "h", 5.0, 1.0, 2.0, "e"), CL.Seg("L", "h", 5.1, 1.0, 1.5, "f")]         # unequal ends: none
    pairs, used = CL._pairs(segs)
    assert [p.ids for p in pairs] == [("a", "b")] and used == {0, 1}


# ------------------------------------------------------------------------------------------ real17
def _converter() -> bool:
    from wenart.ingest import dwg
    return dwg.find_tool("dwg2dxf") is not None


def test_real17_every_shower_cell_has_its_door_and_the_door_word_finding_is_gone(tmp_path):
    pdir = ROOT / "projects" / "real17"
    if not pdir.is_dir() or not _converter():
        pytest.skip("real17: no DWG or no converter")
    import json

    from wenart.reading_check import regress as R
    out = R.read_project("real17", tmp_path)
    shutil.rmtree(out / "converted", ignore_errors=True)
    b = json.loads((out / "building.json").read_text(encoding="utf-8"))
    rooms = [r for r in b["rooms"] if str(r.get("label") or "").lower() in ("duş", "dus")]
    assert {r["level_id"] for r in rooms} >= {"L1", "L2", "L3"}
    doors = [o for o in b["openings"] if any(e.get("rule") == "cut_line_opening" for e in o.get("evidence") or [])]
    assert {o["level_id"] for o in doors} >= {"L1", "L2", "L3"}
    for o in doors:
        assert o["type"] == "door" and o["width"] == pytest.approx(0.8, abs=0.01) and o["operation"] == "sliding"
    for r in rooms:                                  # every shower cell has a door at its walls (the other cell's was read already)
        poly = r["polygon"]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        near = [o for o in b["openings"] if o["type"] == "door" and o["level_id"] == r["level_id"]
                and min(xs) - 0.3 <= o["center"][0] <= max(xs) + 0.3 and min(ys) - 0.3 <= o["center"][1] <= max(ys) + 0.3]
        assert near, (r["id"], "no door at the shower cell")
    check = (out / "reading_check" / "reading_check.md").read_text(encoding="utf-8")
    assert "SÜRGÜ KAPI" not in check


# ------------------------------------------------------------------------------------------ synthetic-38
def _read_synthetic_38(tmp_path, name: str):
    import json

    from wenart.ingest import pipeline as PL
    from wenart.synthetic import weak_projects as WP
    from wenart.synthetic.generate import generate_project

    project = WP.project_38()
    generate_project(project, tmp_path / "src", None, None)
    out = tmp_path / name
    PL.run_project(tmp_path / "src" / project.name, out, no_ai=True)
    return json.loads((out / "building.json").read_text(encoding="utf-8")), project


def test_synthetic_38_the_banyos_sliding_door_is_read_with_the_rule_and_missing_without_it(tmp_path, monkeypatch):
    """The failure class of UL697: every opening marked by cut lines on a wall layer, the BANYO's sliding door only a
    leaf beside the wall and a door word. Truth: 6 doors, 9 windows; without the rule the shower door is missing."""
    from wenart.synthetic import failure_classes as FC

    monkeypatch.setenv("WENART_RULES_OFF", "cut_line_openings")
    b, project = _read_synthetic_38(tmp_path, "off")
    doors = [o for o in b["openings"] if o["type"] == "door"]
    assert len(doors) == 5 and not any(any(e.get("rule") == "cut_line_opening" for e in o["evidence"]) for o in doors)
    monkeypatch.delenv("WENART_RULES_OFF")
    b, project = _read_synthetic_38(tmp_path, "on")
    truth = FC.reading_truth(project)["per_level"]["L0"]
    doors = [o for o in b["openings"] if o["type"] == "door"]
    assert len(doors) == len(truth["doors"]) == 6 and len([o for o in b["openings"] if o["type"] == "window"]) == 9
    new = [o for o in doors if any(e.get("rule") == "cut_line_opening" for e in o["evidence"])]
    assert len(new) == 1 and new[0]["operation"] == "sliding" and new[0]["width"] == pytest.approx(0.8, abs=0.01)
    want = next(d for d in truth["doors"] if d["width"] == 0.8)
    assert math.dist(new[0]["center"], want["center"]) < 0.2
