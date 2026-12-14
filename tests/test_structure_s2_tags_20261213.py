"""Structure round S2 review (13 Dec 2026): a size tag stays with the drawn door it labels (``core._door_tags``).

real17's porch: the near-axis facade, now one drawn line, shows a 2.1 m gap at the porch's mouth and the double door
('150/210', its larger leaf drawn 0.90 m wide) stands set back inside; the gap took the tag. The drawn door that may be
the larger leaf of the tag's unequal double door keeps the tag against a gap that lies further off. CPU only."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from wenart.ingest.generic import core as C
from wenart.ingest.generic.model import TextRun
from wenart.ingest.model import OpeningItem


def _tag(text, x, y, layer="kapi-yazi"):
    return TextRun(id="T" + text, text=text, box=(x - 0.1, y - 0.05, x + 0.1, y + 0.05), height=0.1, rotation_deg=0.0,
                   evidence=[{"layer": layer}])


def _op(kind, w, c, rot=90.0, type_raw=None):
    return OpeningItem(kind=kind, width=w, center=c, rotation_deg=rot, box=[0, 0, 1, 1], entity=f"{kind}{c}", evidence={},
                       type_raw=type_raw)


def _gap(w, c, rot=90.0):
    return _op("opening", w, c, rot, "unclassified gap content")


def _tags(openings, tag):
    got = C._door_tags(SimpleNamespace(notes=[]), "x", [], openings, [tag], 1.0)
    return got


def test_a_tag_beside_a_narrower_door_stays_with_it_not_with_a_gap_further_off():
    door = _op("door", 0.895, (0.0, 0.0))               # the larger leaf of the '150/210' double door
    gap = _gap(2.124, (1.0, 0.1), 91.9)                # the porch's mouth, bare
    got = _tags([door, gap], _tag("150/210", -0.19, -0.22))
    assert got is None or (got[0].kind == "door" and got[0].width == pytest.approx(0.895) and got[1].kind == "opening")


def test_a_gap_nearer_than_that_door_still_takes_the_tag():
    door = _op("door", 0.895, (0.0, 0.0))
    gap = _gap(1.5, (0.9, 0.0))
    got = _tags([door, gap], _tag("150/210", 0.9, 0.0))
    assert got[1].kind == "door" and got[1].width == pytest.approx(1.5) and got[0].width == pytest.approx(0.895)


def test_a_narrow_partial_door_never_beats_a_door_of_the_tags_width():
    box = _op("door", 0.6, (0.0, 0.0))                  # a small box beside the door, nearer the tag
    door = _op("door", 1.5, (1.2, 0.0))
    got = _tags([box, door], _tag("150/210", 0.35, 0.0))
    assert got is None or (got[0].width == pytest.approx(0.6) and got[1].width == pytest.approx(1.5))
    far = _gap(1.0, (-1.0, 0.0))                        # a gap further off than the door of the tag's width
    got = _tags([box, door, far], _tag("150/210", 0.35, 0.0))
    assert got is None or got[2].kind == "opening"      # the door of the tag's width holds the tag


def test_a_door_much_narrower_than_its_tag_is_another_door():
    narrow = _op("door", 0.43, (0.0, 0.0))               # narrower by more than the double door's second leaf
    gap = _gap(1.5, (0.9, 0.0))
    got = _tags([narrow, gap], _tag("150/210", 0.9, 0.0))
    assert got[1].kind == "door" and got[1].width == pytest.approx(1.5) and got[0].width == pytest.approx(0.43)


def _porch_building(second_front: bool):
    """A door set back in a porch (wall x = 0, y -3..3) with its tag beside it, the porch's mouth an opening on the
    facade one metre in front of it (wall x = -1)."""
    def wall(i, a, b, t=0.2):
        return {"id": i, "level_id": "L0", "start": list(a), "end": list(b), "thickness": t, "height": 3.0}
    b = {"levels": [{"id": "L0", "elevation": 0.0, "order": 0}], "site": {"outdoor_spaces": []}, "rooms": [],
         "walls": [wall("w_back", (0.0, -3.0), (0.0, 3.0)), wall("w_face", (-1.0, -3.0), (-1.0, 3.0))],
         "openings": [{"id": "d1", "level_id": "L0", "type": "door", "wall_id": "w_back", "center": [0.0, -0.2], "width": 0.895,
                       "height": 2.1, "operation": "swing", "assumed": ["height"], "evidence": [{"file": "x", "method": "vector"}]},
                      {"id": "o1", "level_id": "L0", "type": "opening", "wall_id": "w_face", "center": [-1.0, 0.1],
                       "width": 2.1, "evidence": [{"file": "x", "method": "derived"}]}],
         "symbols": [{"id": "sy1", "kind": "door_arc", "level_id": "L0",
                      "footprint": {"center": [0.3, 0.55], "size": [0.6, 0.1]}, "evidence": [{"entity": "ARC:A2"}]}]}
    return b


def test_the_second_leaf_widens_a_door_set_back_behind_an_opening_one_wall_in_front_of_it():
    """The opening is on another wall a metre away: its half-width circle once reached the widened span and blocked it;
    only its own span along its own wall can."""
    from wenart.ingest import tag_binding as TBN
    b = _porch_building(True)
    TBN.bind(b, {"L0": [{"text": "150/210", "x": -0.3, "y": -0.2, "entity": "T1", "layer": "kapi"}]})
    d = next(o for o in b["openings"] if o["id"] == "d1")
    assert d["width"] == pytest.approx(1.5) and d["operation"] == "double"
    assert next(o for o in b["openings"] if o["id"] == "o1")["type"] == "opening"


def test_an_opening_on_the_same_line_still_blocks_the_widened_door():
    from wenart.ingest import tag_binding as TBN
    b = _porch_building(True)
    other = next(o for o in b["openings"] if o["id"] == "o1")
    other.update(wall_id="w_back", center=[0.0, 0.9], width=0.6)       # a window beside the door on its own wall
    TBN.bind(b, {"L0": [{"text": "150/210", "x": -0.3, "y": -0.2, "entity": "T1", "layer": "kapi"}]})
    d = next(o for o in b["openings"] if o["id"] == "d1")
    assert d["width"] == pytest.approx(0.895)
