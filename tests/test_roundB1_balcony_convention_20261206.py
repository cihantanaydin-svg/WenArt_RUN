"""6 Dec 2026, round B1 (the drawing's balcony-door convention; rule R27-CONV, switch ``balcony_door_convention``, lesson
UL703): on a drawing whose deeper balconies (more than ``SERVICE_DEPTH_M``) have no drawn door at all, and whose openings
onto habitable rooms are (at least 80 %) one drawn element (the same block definition, else the same layers and stroke
pattern) that the drawing draws nowhere else (at least 80 % of its places are those balconies) and whose own names do not
say window, that element is how the drawing draws its balcony door: every such opening becomes a glazed balcony door
(``adjusted_by_ai``, ``drawn_type`` window, width kept, sill 0, height from a door-high tag else the default, ``assumed``),
with the convention record in ``level_inference.balcony_conventions`` and in each door's evidence (rule id R27-CONV,
``decided_by`` rule, margin = the share). A mixed drawing (some balcony has a drawn door), a window named as one by its own
block or layer, an element that also stands elsewhere, fewer than three balconies, a tag under 1.8 m high or a drawn sill
over 0.3 m keep the rule of 12 Nov 2026 (a swing is required; a review record).

Pure cases on hand-made buildings with a fake drawing, the synthetic classes ``synthetic-41-balcony-doors`` and
``synthetic-42-balcony-mixed`` read through the pipeline, and real03 (the measured case: 104 balconies, every one a service
balcony with the drawing's window block 'Pencere'; needs the DWG converter, minutes, slow marker).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import Point

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from test_sense_rules_20261112 import building, flat, rect  # noqa: E402

from wenart import building as B  # noqa: E402
from wenart.ingest import rule_guards as RG  # noqa: E402
from wenart.ingest import sense_rules as SR  # noqa: E402

SPOTS = [0.4, 2.8, 5.2, 7.6, 10.4, 12.8, 15.2, 17.6]            # 1.8 m wide balconies along the top wall of a 20 m flat
SYN41 = ROOT / "projects" / "synthetic-41-balcony-doors"
SYN42 = ROOT / "projects" / "synthetic-42-balcony-mixed"


class FakeDrawn:
    """The strokes of a page in building metres (``drawn_strokes.Drawn``'s query), with optional door swings."""

    def __init__(self, strokes, arcs=()):
        self.strokes, self._arcs = list(strokes), list(arcs)

    def strokes_in(self, poly):
        return [s for s in self.strokes if any(poly.contains(Point(p)) for p in s["pts"])]

    def arcs(self, poly):
        return [a for a in self._arcs if poly.contains(Point(a["center"]))]

    def segments(self, poly):
        return []


def element(k: int, cx: float, block="E7", layer="ALU", wall_y=6.0, tag="A"):
    """The four strokes of one element across the top wall at ``cx`` and the evidence entity naming them."""
    ids = [f"INSERT:{tag}/{k}/{j}" for j in range(4)]
    strokes = [{"id": i, "layer": layer, "block": f"SHEET/{block}" if block else None, "extent": 1.4,
                "pts": [(cx - 0.7, wall_y + o), (cx + 0.7, wall_y + o)]} for i, o in zip(ids, (-0.1, -0.03, 0.03, 0.1))]
    return strokes, ",".join(ids)


def scene(n=3, depth=1.3, blocks=None, layers=None, region=None, regions=None, extra_windows=0, file="plan.dxf",
          sill_assumed=True):
    """A 20 x 6 flat with ``n`` balconies of ``depth`` m along its top wall, one 1.4 m window each (the element ``blocks[k]``
    on layer ``layers[k]``). Returns ``(building, drawn)``."""
    lv, walls, rooms, ops = flat(w=20.0)
    b = building((lv, walls, rooms, ops))
    spaces, strokes = [], []
    for k in range(n):
        x0 = SPOTS[k]
        reg = (regions or [region] * n)[k]
        spaces.append({"id": f"os_{k}", "kind": "balcony", "level_id": "L0", "polygon": rect(x0, 6.1, x0 + 1.8, 6.1 + depth),
                       "reason": f"balcony 'BALKON' on L0: no door opens onto it; floor +0.00 m",
                       "evidence": [{"file": file, "method": "vector", "confidence": 1.0, "region_id": reg}]})
        st, ent = element(k, x0 + 0.9, (blocks or ["E7"] * n)[k], (layers or ["ALU"] * n)[k])
        strokes += st
        b["openings"].append({"id": f"win_{k}", "type": "window", "level_id": "L0", "wall_id": "w_L0_3",
                              "center": [x0 + 0.9, 6.0], "width": 1.4, "height": 1.2, "sill_height": 0.9,
                              "assumed": ["height", "sill_height"] if sill_assumed else ["height"],
                              "evidence": [{"file": file, "method": "vector", "confidence": 0.9, "entity": ent,
                                            "region_id": reg}]})
    for j in range(extra_windows):                                        # facade windows on the bottom wall, same element
        cx = 3.0 + 3.0 * j
        st, ent = element(100 + j, cx, wall_y=0.0)
        strokes += st
        b["openings"].append({"id": f"fw_{j}", "type": "window", "level_id": "L0", "wall_id": "w_L0_1",
                              "center": [cx, 0.0], "width": 1.4, "height": 1.2, "sill_height": 0.9,
                              "assumed": ["height", "sill_height"],
                              "evidence": [{"file": file, "method": "vector", "confidence": 0.9, "entity": ent}]})
    b["site"] = {"outdoor_spaces": spaces}
    return b, FakeDrawn(strokes)


def run(b, drawn, texts=None):
    return SR.balcony_doors(b, B.IdCounter().next, {"L0": drawn}, {"L0": texts or []})


def op(b, oid):
    return next(o for o in b["openings"] if o["id"] == oid)


def conv(b):
    return (b.get("level_inference") or {}).get("balcony_conventions") or []


# ---------------------------------------------------------------------------------------------------- the rule
def test_a_drawing_with_one_balcony_element_and_no_drawn_door_draws_its_balcony_doors():
    b, drawn = scene(3)
    rec = run(b, drawn)
    for k in range(3):
        o = op(b, f"win_{k}")
        assert o["type"] == "door" and o["drawn_type"] == "window"
        assert o["width"] == 1.4 and o["sill_height"] is None and o["height"] >= 2.1
        assert "height" in o["assumed"] and "sill_height" in o["assumed"]
        assert o["adjusted_by_ai"]["rule"] == "R27-CONV" and o["adjusted_by_ai"]["decided_by"] == "rule"
        assert o["adjusted_by_ai"]["margin"] == 1.0
        last = o["evidence"][-1]
        assert last["rule_id"] == "R27-CONV" and last["decided_by"] == "rule" and last["margin"] == 1.0
        assert last["method"] == "inferred" and last["file"] == "plan.dxf"
        assert o["inference"]["element"] == "block:E7" and o["inference"]["count"] == 3
        s = next(x for x in b["site"]["outdoor_spaces"] if x["id"] == f"os_{k}")
        assert s["doors"] == [f"win_{k}"] and "win_%d opens onto it" % k in s["reason"] and "R27-CONV" in s["reason"]
        assert "no door opens onto it" not in s["reason"]
    [c] = conv(b)
    assert c["held"] and c["rule"] == "R27-CONV" and c["drawing"] == "plan.dxf" and c["element"] == "block:E7"
    assert c["share"] == 1.0 and c["count"] == 3 and c["openings"] == 3 and c["exclusive"] == 1.0
    assert c["balconies"] == ["os_0", "os_1", "os_2"] and c["decided_by"] == "rule"
    assert [r["how"] for r in rec].count("window to door (convention)") == 3
    assert any(r["how"] == "convention held" for r in rec)


def test_the_rule_is_idempotent_and_leaves_no_door_without_its_convention_record():
    b, drawn = scene(3)
    run(b, drawn)
    again = run(b, drawn)                       # every balcony has a door now: nothing more to do, no scope judged
    assert [r for r in again if r.get("opening")] == []
    assert sum(1 for o in b["openings"] if o["type"] == "door" and o.get("adjusted_by_ai", {}).get("rule") == "R27-CONV") == 3


def test_the_share_of_the_element_must_be_eighty_percent():
    b, drawn = scene(4, blocks=["E7", "E7", "E7", "OTHER"])               # 3 of 4: 75 %
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(4))
    [c] = conv(b)
    assert not c["held"] and c["share"] == 0.75 and "under 80%" in c["reason"]
    b, drawn = scene(6, blocks=["E7"] * 5 + ["OTHER"])                    # 5 of 6: 83 %: the odd one stays a window
    rec = run(b, drawn)
    assert [op(b, f"win_{k}")["type"] for k in range(6)] == ["door"] * 5 + ["window"]
    assert conv(b)[0]["held"] and conv(b)[0]["count"] == 5 and conv(b)[0]["openings"] == 6
    assert any(r["how"] == "review" and "win_5" in r["reason"] for r in rec)


def test_a_drawing_needs_three_balconies():
    b, drawn = scene(2)
    rec = run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(2)) and conv(b) == []
    assert [r["how"] for r in rec] == ["review", "review"]
    b, drawn = scene(3)
    b["openings"] = [o for o in b["openings"] if o["id"] != "win_2"]      # three balconies, two openings
    run(b, drawn)
    [c] = conv(b)
    assert not c["held"] and "only 2 of 3" in c["reason"]
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(2))


def test_a_service_balcony_is_not_counted_and_keeps_its_window():
    b, drawn = scene(3, depth=0.9)
    rec = run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3)) and conv(b) == []
    assert [r["how"] for r in rec] == ["service balcony"] * 3


def test_a_tag_under_1_8_m_or_a_drawn_sill_keeps_that_window():
    b, drawn = scene(4, sill_assumed=True)
    b["openings"][-1]["sill_height"] = 0.9
    b["openings"][-1]["assumed"] = ["height"]                          # a drawn sill of 0.9 m
    rec = run(b, drawn, [{"text": "140/120", "x": 3.7, "y": 5.7}])      # a window tag beside win_1 (x 3.7)
    assert [op(b, f"win_{k}")["type"] for k in range(4)] == ["door", "window", "door", "window"]
    assert conv(b)[0]["held"]
    reasons = " ".join(r["reason"] for r in rec if r["how"] == "review")
    assert "140/120" in reasons and "drawn sill of 0.90 m" in reasons


def test_a_door_high_tag_gives_the_door_its_height():
    b, drawn = scene(3)
    run(b, drawn, [{"text": "140/220", "x": 3.7, "y": 5.7, "layer": "YAZI"}])
    o = op(b, "win_1")
    assert o["type"] == "door" and o["height"] == 2.2 and "height" not in o["assumed"] and "sill_height" in o["assumed"]
    assert o["operation_source"] == "size_tag"
    assert op(b, "win_0")["height"] == 2.1 and "height" in op(b, "win_0")["assumed"]


def test_a_mixed_drawing_keeps_the_rule_of_the_twelfth_of_november():
    b, drawn = scene(3)
    o = op(b, "win_0")                                                 # the first balcony has a drawn door instead
    o.update(type="door", height=2.1, sill_height=None)
    swing = {"center": (1.1, 6.0), "radius": 0.7, "id": "ARC:1", "layer": "kapi", "ends": [(1.8, 6.0), (1.1, 6.7)]}
    drawn._arcs = [swing]
    rec = run(b, drawn)
    assert op(b, "win_1")["type"] == "window" and op(b, "win_2")["type"] == "window"
    [c] = conv(b)
    assert not c["held"] and "mixed drawing" in c["reason"]
    assert all(r.get("convention") is None for r in rec if r.get("opening"))
    # a swing drawn at one of the windows still makes it a door under the old rule (R27, not R27-CONV)
    drawn._arcs = [{"center": (3.2, 6.0), "radius": 0.7, "id": "ARC:2", "layer": "kapi", "ends": [(3.9, 6.0), (3.2, 6.7)]}]
    run(b, drawn)
    assert op(b, "win_1")["type"] == "door" and op(b, "win_1")["adjusted_by_ai"]["rule"] == "balcony_door"


def test_an_element_whose_own_names_say_window_is_the_drawings_window():
    b, drawn = scene(3, blocks=["Pencere - 160x20"] * 3)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    [c] = conv(b)
    assert not c["held"] and "named a window" in c["reason"] and c["share"] == 1.0
    b, drawn = scene(3, blocks=[None] * 3, layers=["MYD - PENCERE"] * 3)       # no block: the layer says window
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    assert "window layer" in conv(b)[0]["reason"]


def test_one_definition_in_each_xref_is_one_element_kind():
    names = ["xref_1+1_A1_PLAN$0$Seg 160x20", "xref_1+1_B_PLAN$0$Seg 160x20", "xref_2+1_A3_PLAN$0$Seg 160x20"]
    assert len({SR._kind_name(n) for n in names}) == 1 and SR._kind_name(names[0]) == "Seg 160x20"
    b, drawn = scene(3, blocks=names)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "door" for k in range(3)) and conv(b)[0]["element"] == "block:Seg 160x20"
    assert SR._says_window("xref_1+1_A1_PLAN$0$Pencere - 160x20", []) is not None
    assert SR._says_window("E7", ["ALU"]) is None


def test_an_element_that_also_stands_in_facade_windows_is_the_drawings_window():
    b, drawn = scene(3, extra_windows=3)                              # the same block in three windows of the bottom wall
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    [c] = conv(b)
    assert not c["held"] and c["exclusive"] == 0.5 and "also stands in 3 other opening" in c["reason"]
    b, drawn = scene(4, extra_windows=1)                              # 4 of 5 places are balconies: 80 %: it holds
    run(b, drawn)
    assert conv(b)[0]["held"] and conv(b)[0]["exclusive"] == 0.8
    assert op(b, "fw_0")["type"] == "window"                          # a facade window of the element stays a window


def test_regions_are_judged_alone_when_the_file_does_not_hold():
    b, drawn = scene(6, blocks=["E7"] * 3 + ["Pencere"] * 3, regions=["r1"] * 3 + ["r2"] * 3)
    run(b, drawn)
    assert [op(b, f"win_{k}")["type"] for k in range(6)] == ["door"] * 3 + ["window"] * 3
    recs = conv(b)
    assert [(r["region"], r["held"]) for r in recs] == [(None, False), ("r1", True), ("r2", False)]
    assert recs[1]["balconies"] == ["os_0", "os_1", "os_2"] and "named a window" in recs[2]["reason"]


def test_a_balcony_an_entrance_opens_onto_has_a_door_for_the_convention():
    b, drawn = scene(3)
    b["site"]["entrances"] = [{"id": "en_1", "onto": "os_0", "door_id": "d_x"}]
    run(b, drawn)
    assert op(b, "win_1")["type"] == "window" and op(b, "win_2")["type"] == "window"
    [c] = conv(b)
    assert not c["held"] and "mixed drawing" in c["reason"] and "os_0" in c["reason"]


def test_a_low_confidence_level_is_left_as_it_is():
    b, drawn = scene(3)
    b["levels"][0]["reading_confidence"] = "low"
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3)) and conv(b) == []


def test_without_the_drawings_strokes_the_element_is_unknown_and_nothing_changes():
    b, _ = scene(3)
    rec = SR.balcony_doors(b, B.IdCounter().next, None, {"L0": []})
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    [c] = conv(b)
    assert not c["held"] and "cannot be found" in c["reason"]
    assert all(r["how"] in ("review", "convention not held") for r in rec)


def test_the_element_is_found_from_its_evidence_strokes_in_its_box():
    b, drawn = scene(3)
    from wenart.ingest import completion as CP
    level = CP.Level(b, "L0")
    k = SR.element_kind(op(b, "win_0"), level, drawn)
    assert k["block"] == "E7" and k["key"] == "block:E7" and k["strokes"] == 4 and k["says_window"] is None
    assert SR.element_kind(op(b, "win_0"), level, None) is None
    plain = SR.element_kind(scene(3, blocks=[None] * 3)[0]["openings"][-1], level, scene(3, blocks=[None] * 3)[1])
    assert plain["block"] is None and plain["key"] == "layers:ALU/4"
    assert SR._base_id("LWPOLYLINE:2F:1") == "LWPOLYLINE:2F" and SR._base_id("HATCH:5C#0") == "HATCH:5C"
    assert SR._base_id("INSERT:4B/3/0") == "INSERT:4B/3/0"


# ------------------------------------------------------------------------------------------------ the switch
def test_the_switch_stops_the_convention_and_is_logged(monkeypatch):
    monkeypatch.setenv("WENART_RULES_OFF", "balcony_door_convention")
    b, drawn = scene(3)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))
    [c] = conv(b)
    assert not c["held"] and c["blocked"] and "not applied" in c["reason"]
    assert any(g["rule"] == "balcony_door_convention" and g["audit"] == ["R27-CONV"]
               for g in b["level_inference"]["guarded"])
    monkeypatch.setenv("WENART_RULES_OFF", "R27-CONV")                  # the audit id switches it too
    b, drawn = scene(3)
    run(b, drawn)
    assert all(op(b, f"win_{k}")["type"] == "window" for k in range(3))


def test_the_rule_is_on_by_default_and_registered():
    assert "balcony_door_convention" in RG.RULES and RG.RULES["balcony_door_convention"][0] == ("R27-CONV",)
    assert not RG.switched_off("balcony_door_convention", {})


def test_apply_writes_the_records_and_the_warnings():
    b, drawn = scene(3)
    build = SimpleNamespace(building=b, ids=B.IdCounter(), warn=lambda m: warnings.append(m))
    warnings: list = []
    rec = SR.apply(build, {"L0": []}, {"L0": drawn})
    assert sum(1 for r in rec["balconies"] if r["how"] == "window to door (convention)") == 3
    assert sum(1 for w in warnings if w.startswith("balcony: ")) == 4      # three doors and the convention's record
    assert any("R27-CONV" in w for w in warnings)


# ----------------------------------------------------------------------------- the synthetic reading (pipeline)
def _read(src: Path, out: Path) -> dict:
    from wenart.ingest import pipeline as PL
    PL.run_project(src, out, no_ai=True)
    return json.loads((out / "building.json").read_text())


def _at_balconies(b: dict) -> list:
    from shapely.geometry import Polygon
    out = []
    for s in b["site"]["outdoor_spaces"]:
        p = Polygon(s["polygon"])
        out += [o for o in b["openings"] if o.get("center") and p.distance(Point(o["center"][:2])) <= 0.5]
    return out


@pytest.fixture(scope="module")
def syn41(tmp_path_factory):
    if not (SYN41 / "plan.dxf").exists():
        pytest.skip("synthetic-41 is not generated")
    return _read(SYN41, tmp_path_factory.mktemp("b1_syn41"))


@pytest.fixture(scope="module")
def syn42(tmp_path_factory):
    if not (SYN42 / "plan.dxf").exists():
        pytest.skip("synthetic-42 is not generated")
    return _read(SYN42, tmp_path_factory.mktemp("b1_syn42"))


def test_synthetic_41_reads_three_balcony_doors(syn41):
    spaces = [s for s in syn41["site"]["outdoor_spaces"] if s["kind"] == "balcony"]
    assert len(spaces) == 3
    ops = _at_balconies(syn41)
    assert len(ops) == 3 and {o["type"] for o in ops} == {"door"}
    assert all(o["drawn_type"] == "window" and o["adjusted_by_ai"]["rule"] == "R27-CONV" for o in ops)
    assert all(len(s["doors"]) == 1 and "finding" not in s for s in spaces)
    [c] = syn41["level_inference"]["balcony_conventions"]
    assert c["held"] and c["element"].lower() == "block:e7"
    assert c["share"] == 1.0 and c["exclusive"] == 1.0 and len(c["balconies"]) == 3
    truth = json.loads((SYN41 / "truth" / "reading_truth.json").read_text())["per_level"]["L0"]
    assert sum(1 for o in syn41["openings"] if o["type"] == "door") == len(truth["doors"])
    assert sum(1 for o in syn41["openings"] if o["type"] == "window") == len(truth["windows"])


def test_synthetic_41_with_the_switch_off_keeps_the_windows(tmp_path, monkeypatch):
    if not (SYN41 / "plan.dxf").exists():
        pytest.skip("synthetic-41 is not generated")
    monkeypatch.setenv("WENART_RULES_OFF", "balcony_door_convention")
    b = _read(SYN41, tmp_path / "off")
    ops = _at_balconies(b)
    assert len(ops) == 3 and {o["type"] for o in ops} == {"window"}
    assert any(s.get("finding") for s in b["site"]["outdoor_spaces"])


def test_synthetic_42_the_mixed_drawing_keeps_its_windows(syn42):
    ops = _at_balconies(syn42)
    assert sorted(o["type"] for o in ops) == ["door", "window", "window"]
    assert not any(o.get("adjusted_by_ai", {}).get("rule") == "R27-CONV" for o in syn42["openings"])
    [c] = syn42["level_inference"]["balcony_conventions"]
    assert not c["held"] and "mixed drawing" in c["reason"]


# ------------------------------------------------------------------------------------------------ real03
def _converter():
    from wenart.ingest import dwg
    return dwg.find_tool("dwg2dxf")


@pytest.mark.slow
@pytest.mark.skipif(_converter() is None or not (ROOT / "projects" / "real03" / "tekkat.dwg").exists(),
                    reason="needs the DWG converter (dwg2dxf) and the real03 drawing")
def test_real03_balconies_are_service_balconies_with_the_drawings_window_block(tmp_path, monkeypatch):
    """The measured case: real03's 104 balconies are 0.75 to 0.95 m deep, each reached through the one window block
    'Pencere - 160x20' (the same block in 39 of 47 facade windows of L0, L1 and L5), no swing, no door stroke at any. With the
    service depth lowered (what the convention would have judged) the rule still refuses: the element is the drawing's own
    window (its block and layer are named for one) and it stands in most facade windows. With the shipped depth nothing is
    judged. No balcony of real03 becomes a door through this rule."""
    monkeypatch.setattr(SR, "SERVICE_DEPTH_M", 0.5)
    b = _read(ROOT / "projects" / "real03", tmp_path / "r03")
    spaces = [s for s in b["site"]["outdoor_spaces"] if s["kind"] == "balcony"]
    assert len(spaces) == 104
    assert not any(o.get("adjusted_by_ai", {}).get("rule") == "R27-CONV" for o in b["openings"])
    [c] = b["level_inference"]["balcony_conventions"]
    assert not c["held"] and "Pencere" in c["element"] and c["share"] == 1.0
    assert "named a window" in c["reason"]
