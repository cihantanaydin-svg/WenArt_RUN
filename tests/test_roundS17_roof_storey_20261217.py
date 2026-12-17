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
