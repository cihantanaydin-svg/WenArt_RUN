"""Round S17 (17 Dec 2026, diagnosis D21 rows 26-2 / R2): a roof storey the drawings name is built, a roof the section draws
sloped is never read flat. One test per rule, each with the wrong case that must not fire."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from wenart.sheets import levels as LV
from wenart.sheets import titles as T


def _text(s, y, x=0.0, h=0.2):
    return SimpleNamespace(text=s, point=(x, y), height=h, id=f"T:{s}:{y}")


def _storeys(names_at, marks, extra=()):
    """A section in metres (1 unit = 1 m): level marks ``marks`` printed at their height, names at ``names_at``."""
    texts = [_text(f"{v:+.2f}", v + 0.1) for v in marks]
    texts += [_text(n, y) for n, y in names_at]
    texts += list(extra)
    return SimpleNamespace(texts=texts, strokes=lambda: [], id="r8")


STOREYS = [("ZEMİN KAT", 1.4), ("1.NORMAL KAT", 4.4), ("2.NORMAL KAT", 7.4), ("3.NORMAL KAT", 10.4)]
MARKS = (0.6, 4.02, 6.94, 9.86)


@pytest.mark.parametrize("text", ["ÇATI A. PİYESİ", "Ç.A.P.", "ÇATI ARASI PİYESİ", "ÇATI ARASI KATI"])
def test_roof_storey_name_in_every_written_form(text):
    lw = LV.level_of(text)
    assert lw is not None and lw.kind == "attic" and lw.order is None


def test_a_roof_space_or_a_room_is_no_roof_storey_name():
    # must not fire: 'ÇATI ARASI' alone is a roof space label, 'ÇATI A.' without the storey word names nothing
    assert LV.level_of("ÇATI ARASI") is None
    assert LV.level_of("ÇATI A.") is None


def test_section_names_the_roof_storey_at_its_floor_mark():
    got = LV.storey_elevations([_storeys(STOREYS + [("ÇATI A. PİYESİ", 13.9)], MARKS + (12.78, 14.46, 15.37))])
    assert got["top"] == 12.78 and got[3] == 9.86


@pytest.mark.parametrize("title", ["ÇATI KATI PLANI", "1. KAT PLANI", "ÇATI PLANI"])
def test_a_plan_title_in_the_section_region_is_no_storey_name(title):
    # real26's section region holds the attic plan's title near its foot: it named the top storey at +4.02
    assert T.is_plan_title(title) and LV.storey_name_of(title) is None
    got = LV.storey_elevations([_storeys(STOREYS, MARKS, [_text(title, 0.5, x=30.0)])])
    assert "top" not in got and got[3] == 9.86


def test_a_flats_own_attic_label_low_in_the_drawing_names_no_roof_storey():
    # a flat's 'Ç.A.P.' room label printed at the 1st storey (inside a plan) is no storey of the section: the roof storey's mark
    # stands at least a storey over the storey below's
    got = LV.storey_elevations([_storeys(STOREYS + [("3 NOLU DAİREYE AİT Ç.A.P.", 4.9)], MARKS)])
    assert "top" not in got
    both = LV.storey_elevations([_storeys(STOREYS + [("3 NOLU DAİREYE AİT Ç.A.P.", 4.9), ("ÇATI A. PİYESİ", 13.9)],
                                          MARKS + (12.78,))])
    assert both["top"] == 12.78


def test_a_mark_above_the_top_storey_with_no_name_is_no_storey():
    # a parapet or a tower mark: marks above the top storey, no name beside them
    got = LV.storey_elevations([_storeys(STOREYS, MARKS + (12.78, 15.37, 17.38))])
    assert "top" not in got


def test_storey_name_of_keeps_ordinary_names():
    for text, order in (("ZEMİN KAT", 0), ("2.NORMAL KAT", 2), ("BODRUM KAT", -1)):
        assert LV.storey_name_of(text).order == order


# ----------------------------------------------------------------------------------------------- the sloped top of a section
import math

import yaml

from wenart.ingest.generic.model import Stroke
from wenart.sheets import exterior as EX
from wenart.sheets import heights as HT
from wenart.sheets import roof_top as RT
from wenart.sheets.model import Ent, Region, Sheet, Txt

ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def _line(eid, a, b):
    st = Stroke(id=eid, kind="line", pts=[tuple(a), tuple(b)], layer="0")
    return Ent(id=eid, kind="LINE", layer="0", box=(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])), strokes=[st])


def _txt(tid, text, x, y, h=0.2):
    w = max(len(text), 1) * h * 0.6
    return Txt(id=tid, text=text, box=(x - w / 2, y - h / 2, x + w / 2, y + h / 2), height=h)


def _section(roof=("gable",), ridge_mark=10.5, rid="r9"):
    """A section in metres: outer walls x 0 and 14, slab bands at 0, 3 and 6 m (0.2 thick), marks printed on both sides at
    each floor and at ``ridge_mark``; ``roof``: 'gable' (two 23.8 degree slopes from 6.2 to 9.5), 'tent' (two 2 m slopes: a stair
    flight's span), or nothing (a flat top)."""
    ents = [_line("wl", (0, 0), (0, 6.2)), _line("wr", (14, 0), (14, 6.2))]
    for k, y in enumerate((0.0, 3.0, 6.0)):
        ents += [_line(f"b{k}a", (-1.2, y), (15.2, y)), _line(f"b{k}b", (-1.2, y + 0.2), (15.2, y + 0.2))]
    if "gable" in roof:
        ents += [_line("r1", (-0.5, 6.2), (7, 9.5)), _line("r2", (7, 9.5), (14.5, 6.2))]
    if "tent" in roof:
        ents += [_line("r1", (4, 6.2), (6, 7.4)), _line("r2", (6, 7.4), (8, 6.2))]
    texts = []
    marks = [0.2, 3.2, 6.2] + ([ridge_mark] if ridge_mark is not None else [])
    for k, v in enumerate(marks):
        for side, x in enumerate((-0.9, 14.9)):
            texts.append(_txt(f"m{k}{side}", f"{v:+.2f}", x, v + 0.15))
            ents.append(_line(f"ml{k}{side}", (x - 0.35, v), (x + 0.35, v)))
    reg = Region(id=rid, file="x.dxf", sheet=Sheet(id="s1", space="model", file="x.dxf", page=1), box=(-1.5, -1, 15.5, 12),
                 geometry_box=(-1.5, -1, 15.5, 12), ents=ents, texts=texts, metres_per_unit=1.0, cls="section", use="heights")
    reg._section = HT.read_section(reg, 1.0)
    return reg


def test_a_section_with_a_sloped_top_and_a_ridge_mark_reads_pitched():
    g = _section()._section
    got = RT.sloped_top(g)
    assert got is not None and abs(got["pitch_deg"] - 23.8) < 0.5 and got["run"]["span_m"] >= 7.0
    assert got["ridge_mark"]["value"] == 10.5 and got["ridge_mark"]["role"] == "ridge_candidate"
    assert got["eaves_mark"]["value"] == 6.2 and "pitched roof" in got["reason"]


@pytest.mark.parametrize("roof,ridge,why", [
    ((), 10.5, "slanted line"),                    # a flat top: nothing sloped over the top slab band
    (("tent",), 10.5, "run of one pitch"),         # a stair flight's short slopes
    (("gable",), None, None),                      # sloped but no mark over it: no ridge mark, no pitched roof
    (("gable",), 9.7, None),                       # a mark under the ridge margin is no ridge mark
])
def test_a_flat_top_a_stair_flight_or_a_section_without_a_ridge_mark_is_no_sloped_top(roof, ridge, why):
    g = _section(roof=roof, ridge_mark=ridge)._section
    assert RT.sloped_top(g) is None
    if why:
        assert why in RT.sloped_top_why(g)


def test_flat_is_read_only_from_a_flat_section_top_another_section_that_slopes_gives_pitched():
    flat = _section(roof=(), rid="r8")
    sloped = _section(rid="r9")
    assert EX.roof_from_section(flat._section) == ("flat", [])
    got = EX.sloped_top_of([flat, sloped], flat._section)
    assert got is not None and got["region_id"] == "r9"
    # the wrong case: every section flat (or no mark over the slope) stays flat
    assert EX.sloped_top_of([flat, _section(roof=(), rid="r10")], flat._section) is None
    assert EX.sloped_top_of([flat, _section(ridge_mark=None, rid="r11")], flat._section) is None
    roof = {"type": "hip", "type_source": "section", "assumed": []}
    EX.roof_from_sloped_top(roof, got, {"datum": {"relative": 0.2}}, [])
    assert roof["inferred"] is True and roof["inference"]["rule"] == "sloped_section_top"
    assert roof["eaves_height"]["value"] == 6.0 and roof["ridge_height"]["value"] == 10.3
    assert roof["eaves_height"]["evidence"][0]["rule"] == "section_roof_mark" and roof["roof_top"]["marks_above"]
    from wenart.schema import contracts as CT
    assert CT.check_roof_decision(roof) == []


def test_exterior_reads_pitched_not_flat_when_the_heights_section_draws_no_roof():
    flat, sloped = _section(roof=(), rid="r8"), _section(rid="r9")
    warnings: list = []
    out = EX.exterior(None, flat._section, [], [], None, lambda *a, **k: "c", warnings,
                      heights={"datum": {"relative": 0.2, "value": 0.2}}, sections=[flat, sloped])
    assert out["roof"]["type"] == "hip" and out["roof"]["type_source"] == "section" and out["roof"]["inferred"] is True
    assert out["roof"]["ridge_height"]["value"] == 10.3
    flat_only = EX.exterior(None, flat._section, [], [], None, lambda *a, **k: "c", [], heights={}, sections=[flat])
    assert flat_only["roof"]["type"] == "flat"

