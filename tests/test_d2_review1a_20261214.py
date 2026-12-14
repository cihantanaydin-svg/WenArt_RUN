"""Round D2, review pass 1 (14 Dec 2026), part a: the thresholds, the record shape and what a consumer records.

- the thresholds are in defaults.yaml ``room_outline:`` and BUILTIN in ``wenart.robust.OUTLINE`` (one value, pinned);
- a dropped total under ``outline_drop_sliver_m2`` is a sliver; above it and under the share it is a part dropped (never
  called a sliver, lesson UL850: a share is the second guard, a 10 m2 room with a 1 m2 second part is 9.1 %);
- the record shape: ``where`` on every entry, ``rules`` starts with the earlier rule, ``outline_reason`` is chained;
- ``drawn_polygon`` through ``keep_drawn`` (round D1, UL713);
- a consumer that reduces a room outline records it on the room and logs a warning (nothing changes silently).
"""
from __future__ import annotations

import logging
from pathlib import Path

import pytest
import yaml
from shapely.geometry import Polygon, box

from wenart import robust as RB

from test_d2_multipolygon_20261214 import BOWTIE, building, room

DEFAULTS = Path(__file__).resolve().parent.parent / "wenart" / "defaults.yaml"


def pinch(a_side, b_side):
    """A ring of two squares that touch at one point (a self-touching ring: invalid), areas a_side**2 and b_side**2."""
    a, b = a_side, b_side
    return Polygon([(0, 0), (a, 0), (a, a), (a + b, a), (a + b, a + b), (a, a + b), (a, a), (0, a)])


def test_the_outline_thresholds_are_pinned_between_defaults_yaml_and_the_module():
    data = yaml.safe_load(DEFAULTS.read_text(encoding="utf-8"))
    assert data["room_outline"] == RB.OUTLINE
    assert RB.OUTLINE_DROP_SUSPECT == RB.OUTLINE["drop_suspect_share"] == 0.10
    assert RB.OUTLINE_DROP_SLIVER_M2 == RB.OUTLINE["outline_drop_sliver_m2"] == 0.05
    # review pass 2: a room part has a room's area (the one of the ground-floor cut) and a passable width
    from wenart.ingest import ground_floor
    assert RB.OUTLINE_PART_MIN_M2 == RB.OUTLINE["outline_part_min_m2"] == ground_floor.ROOM_MIN_M2
    assert RB.OUTLINE_PART_MIN_WIDTH_M == RB.OUTLINE["outline_part_min_width_m"] == 0.9


def test_a_hairline_is_a_sliver_a_real_part_is_a_part_and_a_second_room_is_a_split():
    _best, sliver = RB.valid_outline(Polygon(BOWTIE))
    assert sliver["level"] == "sliver" and "a sliver" in sliver["reason"] and sliver["dropped_m2"] < 0.05
    # 10 m2 and a second part of 1.0 m2 (9.1 %): over the sliver area, under the share
    best, part = RB.valid_outline(pinch(10 ** 0.5, 1.0))
    assert part["level"] == "part" and not part["suspect"] and part["dropped_m2"] == pytest.approx(1.0)
    assert "part dropped" in part["reason"] and "sliver" not in part["reason"] and "9.1%" in part["reason"]
    best, split = RB.valid_outline(pinch(3.0, 3.0))
    assert split["level"] == "split" and split["suspect"] and len(split["kept_rings"]) == 1


def test_the_sliver_area_is_absolute_and_the_share_is_a_second_guard():
    # a 0.03 m2 spike on a 0.2 m2 outline is 15 %: a sliver by area, never a second room
    _best, rec = RB.valid_outline(pinch(0.4472, 0.1732))
    assert rec["dropped_m2"] < RB.OUTLINE_DROP_SLIVER_M2 and rec["level"] == "sliver" and not rec["kept_rings"]


def test_a_reduction_is_recorded_with_where_the_earlier_rule_and_a_chained_reason():
    b = building([room(adjusted_by_ai={"by": "code", "rule": "ground_cut", "reason": "cut"})])
    RB.sanitise_room_outlines(b, "reading.end")
    r = b["rooms"][0]
    assert b["outline_reductions"][0]["where"] == "reading.end"
    assert r["adjusted_by_ai"]["rules"] == ["ground_cut", "d2_outline_largest_part"]
    first = r["adjusted_by_ai"]["outline_reason"]
    RB.record_outline_reduction(r, dict(r["outline_reduced"]), "second.pass")
    assert r["adjusted_by_ai"]["outline_reason"].startswith(first) and "second.pass" in r["adjusted_by_ai"]["outline_reason"]
    assert r["outline_reduced"]["previous"][0]["where"] == "reading.end"


def test_drawn_polygon_is_kept_through_keep_drawn_and_a_recorded_none_stays():
    b = building([room(drawn_polygon=None)])
    RB.sanitise_room_outlines(b, "t")
    assert b["rooms"][0]["drawn_polygon"] is None                      # the drawing's own answer, never overwritten
    b = building()
    RB.sanitise_room_outlines(b, "t")
    assert b["rooms"][0]["drawn_polygon"] == BOWTIE
    src = (Path(RB.__file__)).read_text(encoding="utf-8")
    assert 'setdefault("drawn_' not in src and "setdefault('drawn_" not in src


def _recorded(r, where):
    assert r["outline_reduced"]["where"] == where, r.get("outline_reduced")
    assert r["adjusted_by_ai"]["by"] == "code" and r["adjusted_by_ai"]["reason"]
    assert r["outline_reduced"]["rule"] in ("d2_outline_largest_part", "d2_outline_split")


def test_the_placer_records_the_reduction_it_makes_and_logs_it(caplog):
    from wenart.furniture import placer
    b, r = building(), room()
    with caplog.at_level(logging.WARNING, logger="wenart.robust"):
        placer.room_context(b, r)
    _recorded(r, "placer.room_context")
    assert any("r_L0_oda_2" in m for m in caplog.messages)
    again = dict(r["outline_reduced"])
    placer.room_context(b, r)                                          # once: no second record
    assert r["outline_reduced"] == again


@pytest.mark.parametrize("name,where", [("room_poly", "infer._room_poly"), ("room_ring", "infer._room_ring"),
                                        ("wet", "wet_fixtures.room_context"), ("bakeoff", "bakeoff.room_polygon"),
                                        ("program", "program.room_program"), ("agent_build", "agent_build.room_needing")])
def test_every_consumer_that_reduces_an_outline_records_it_on_the_room(name, where):
    b = building()
    r = b["rooms"][0]
    if name == "room_poly":
        from wenart.furniture import infer
        infer._room_poly(r)
    elif name == "room_ring":
        from wenart.furniture import infer
        infer._room_ring(r)
    elif name == "wet":
        from wenart.furniture import wet_fixtures as WF
        WF.room_context(b, r, [])
    elif name == "bakeoff":
        from wenart.agent import bakeoff
        bakeoff.room_polygon(r)
    elif name == "program":
        from wenart.furniture import program
        program.room_program(b, r["id"])
    elif name == "agent_build":
        from wenart.ingest import agent_build
        p = {"line_notation_room_need_m": 0.3, "line_wall_pad_m": 0.05, "line_notation_room_share": 0.5}
        agent_build.room_needing(b, {"id": "w1", "level_id": "L0", "start": [11.3, 5.58], "end": [13.5, 5.58],
                                     "thickness": 0.2}, p)
    _recorded(r, where)


def test_void_fit_records_on_the_room_it_was_given():
    from wenart.sheets import to_building
    r = room(room_type="storage")
    to_building.void_fit([[12.0, 4.0], [13.0, 4.0], [13.0, 5.0], [12.0, 5.0]], "L0", [r])
    _recorded(r, "to_building.void_fit")


def _u_core(stairs_levels=("L0", "L1", "L2")):
    from wenart.ingest import twins as TW
    u = [(0, 0), (5, 0), (5, 3.2), (0, 3.2), (0, 2.3), (4, 2.3), (4, 0.9), (0, 0.9)]
    rooms, furn = [], []
    for lid in stairs_levels:
        rooms.append({"id": f"r_{lid}_core", "level_id": lid, "label": "Oda", "room_type": "hall",
                      "polygon": [list(p) for p in u], "area_computed": Polygon(u).area,
                      "evidence": [{"file": "p.dxf", "method": "derived", "confidence": 1.0}]})
        furn.append({"id": f"f_{lid}_stair", "type": "stair", "level_id": lid,
                     "footprint": {"center": [1.75, 1.6], "size": [3.3, 3.0], "rotation_deg": 0.0}})
    TW.stair_cores(rooms, furn)
    return rooms, furn


def test_a_stair_box_that_cuts_a_core_room_in_two_parts_does_not_crash_split_core_landings(monkeypatch):
    from wenart.ingest import twins as TW
    rooms, furn = _u_core()
    box_ = TW._stair_box(furn[0])
    assert Polygon(rooms[0]["polygon"]).intersection(box_).geom_type == "MultiPolygon"     # the premise
    openings = [{"id": f"o_{lid}", "type": "opening", "level_id": lid, "center": [4.5, 0.1], "width": 1.0}
                for lid in ("L0", "L1", "L2")]
    monkeypatch.setattr(TW, "sub_space_of", lambda hall, r, rooms, ops=None: {"label_raw": "Asansor", "type": "lift",
                                                                              "how": "x", "sub": None})
    notes = TW.split_core_landings(rooms, openings, furn, [])                  # AttributeError before the round
    assert len(notes) == 3 and sorted(r["label"] for r in rooms if r["level_id"] == "L0") == ["Kat Holü", "Merdiven"]
