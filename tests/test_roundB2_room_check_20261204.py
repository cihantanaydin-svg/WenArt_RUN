"""Round B2 (4 Dec 2026): the measured room check of the thin partitions (``ingest.generic.room_check``, RB2-CHECK).

Small synthetic cases of each criterion: drawn walls kept, no wall added off the drawn lines, openings kept and in a
wall, no more inferred ring walls, the rooms' checks unchanged; the switch and the core's use of it.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from shapely.geometry import Polygon

from wenart.ingest import rule_guards as RG
from wenart.ingest.generic import room_check as RC
from wenart.ingest.generic import thin_walls as TW
from wenart.ingest.generic.model import Stroke
from wenart.ingest.model import OpeningItem, WallItem

ROOT = Path(__file__).resolve().parents[1]


def wall(a, b, t=0.2, rule=None, method="vector"):
    ev = {"method": method}
    if rule:
        ev["rule"] = rule
    return WallItem(start=a, end=b, thickness=t, box=[0, 0, 0, 0], entity="e", evidence=ev)


def door(c, w=0.9, kind="door"):
    return OpeningItem(kind=kind, width=w, center=c, rotation_deg=0.0, box=[0, 0, 0, 0], entity="d", evidence={})


def faces_of(w):
    """The two face lines of an axis wall as strokes (page units = metres)."""
    (x0, y0), (x1, y1), t = w.start, w.end, w.thickness
    if y0 == y1:
        return [((x0, y0 - t / 2), (x1, y1 - t / 2)), ((x0, y0 + t / 2), (x1, y1 + t / 2))]
    return [((x0 - t / 2, y0), (x1 - t / 2, y1)), ((x0 + t / 2, y0), (x1 + t / 2, y1))]


def page_of(walls, extra=()):
    strokes = []
    for k, w in enumerate(walls):
        for j, (p, q) in enumerate(faces_of(w)):
            strokes.append(Stroke(id=f"s{k}_{j}", kind="line", pts=[p, q]))
    for k, (p, q) in enumerate(extra):
        strokes.append(Stroke(id=f"x{k}", kind="line", pts=[p, q]))
    return SimpleNamespace(strokes=strokes)


# a 10 x 6 m box of drawn 0.2 m walls; the thin partition (0.1 m) at x = 5 parts it
BOX = [wall((0, 0), (10, 0)), wall((10, 0), (10, 6)), wall((10, 6), (0, 6)), wall((0, 6), (0, 0))]
BAND = TW.Band(layer="A", u=(0.0, 1.0), n=(-1.0, 0.0), lo=0.1, hi=5.9, o0=-5.05, o1=-4.95, ids=["p1", "p2"])
PART = wall((5, 0.1), (5, 5.9), t=0.1, rule="w7_thin_partition")


def got(walls, ops=()):
    return {"bwalls": list(walls), "walls2": list(walls), "b_openings": list(ops)}


def test_switch_is_known_and_on_by_default():
    assert "rb2_room_check" in RG.RULES and RG.RULES["rb2_room_check"][0] == ("RB2-CHECK",)
    assert "rb2_room_check" not in RG.STAGED and RG.active("rb2_room_check")
    src = (ROOT / "wenart" / "ingest" / "generic" / "core.py").read_text(encoding="utf-8")
    assert 'RG.active("rb2_room_check")' in src and "RC.breaks(" in src


def test_a_wall_with_both_faces_drawn_is_drawn():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    assert RC.wall_drawn(BOX[0], drawn)
    half = RC.Drawn(SimpleNamespace(strokes=[Stroke(id="a", kind="line", pts=list(faces_of(BOX[0])[0]))]), 1.0)
    assert not RC.wall_drawn(BOX[0], half)              # one face only
    inferred = wall((0, 3), (10, 3))
    assert not RC.wall_drawn(inferred, drawn)


def test_a_drawn_wall_lost_beyond_the_partitions_breaks():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    g0, g1 = got(BOX), got(BOX[:3] + [PART])          # the left wall (5 m from the band) is lost
    m = RC.measures(g0, g1, [BAND], drawn)
    assert m["drawn_lost_m2"] > 1.0
    c = RC.criteria([], [], [], None, None, g0, g1, [BAND], drawn, m)
    assert c["drawn_lost"] and "drawn walls" in c["drawn_lost"]
    g1 = got(BOX + [PART])
    assert RC.criteria([], [], [], None, None, g0, g1, [BAND], drawn)["drawn_lost"] is None


def test_a_lost_wall_off_the_drawing_is_no_loss_of_a_drawn_wall():
    glass = wall((0, 0), (0, 6), rule="glazed_facade", method="inferred")
    drawn = RC.Drawn(page_of(BOX[:3]), 1.0)              # the left side is not drawn as a wall
    g0, g1 = got(BOX[:3] + [glass]), got(BOX[:3] + [PART])
    assert RC.measures(g0, g1, [BAND], drawn)["drawn_lost_m2"] == 0.0


def test_new_wall_material_off_the_drawn_lines_breaks_and_on_them_does_not():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    bridge = wall((0, 3), (2, 3), rule="derived", method="inferred")       # 3 m from the band, nothing drawn
    g0, g1 = got(BOX), got(BOX + [PART, bridge])
    m = RC.measures(g0, g1, [BAND], drawn)
    assert m["undrawn_added_m2"] > 0.3 and m["added_by_rule"] == {"derived": m["undrawn_added_m2"]}
    assert RC.criteria([], [], [], None, None, g0, g1, [BAND], drawn, m)["undrawn_added"]
    # a drawn wall that joins the building (it was the site's) adds drawn material: no break
    shed = wall((0, 3), (2, 3))
    drawn2 = RC.Drawn(page_of(BOX + [shed]), 1.0)
    assert RC.criteria([], [], [], None, None, got(BOX), got(BOX + [PART, shed]), [BAND], drawn2)["undrawn_added"] \
        is None


def test_openings_kept_within_half_their_width_and_in_a_wall():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    d0 = door((2.0, 0.0))
    g0 = got(BOX, [d0])
    assert RC.criteria([], [], [], None, None, g0, got(BOX + [PART], [door((2.4, 0.0))]), [BAND],
                       drawn)["opening_lost"] is None
    lost = RC.criteria([], [], [], None, None, g0, got(BOX + [PART], []), [BAND], drawn)["opening_lost"]
    assert lost and "close the door" in lost
    floating = RC.criteria([], [], [], None, None, g0, got(BOX + [PART], [d0, door((2.0, 3.0))]), [BAND], drawn)
    assert floating["opening_unhosted"] and floating["opening_lost"] is None


def test_more_inferred_ring_walls_and_the_rooms_still_break():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    ring = wall((0, 0), (0, 6), rule="outline_closure", method="inferred")
    g0, g1 = got(BOX[:3]), got(BOX[:3] + [PART, ring])
    assert RC.criteria([], [], [], None, None, g0, g1, [BAND], drawn)["ring_inferred"]
    # two labelled rooms of two faces in one face
    f0 = [Polygon([(0, 0), (5, 0), (5, 6), (0, 6)]), Polygon([(5, 0), (10, 0), (10, 6), (5, 6)])]
    f1 = [Polygon([(0, 0), (10, 0), (10, 6), (0, 6)])]
    c = RC.criteria(f0, f1, [(2, 3), (8, 3)], None, None, got(BOX), got(BOX), [BAND], drawn)
    assert c["rooms"] == "two labelled rooms would become one"
    assert RC.breaks(f0, f1, [(2, 3), (8, 3)], None, None, got(BOX), got(BOX), [BAND], drawn) == c["rooms"]


def test_nothing_changed_passes_every_criterion():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    g0, g1 = got(BOX, [door((2.0, 0.0))]), got(BOX + [PART], [door((2.0, 0.0))])
    assert not any(RC.criteria([], [], [], None, None, g0, g1, [BAND], drawn).values())


def test_a_joinery_bridge_is_judged_by_its_own_rule():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    for rule in RC.JOINERY_RULES:
        bridge = wall((0, 3), (2, 3), rule=rule, method="inferred")
        assert RC.measures(got(BOX), got(BOX + [PART, bridge]), [BAND], drawn)["undrawn_added_m2"] == 0.0


def test_a_label_drawn_on_the_partition_is_not_lost():
    f0 = [Polygon([(0, 0), (10, 0), (10, 6), (0, 6)])]
    f1 = [Polygon([(0, 0), (4.95, 0), (4.95, 6), (0, 6)]), Polygon([(5.05, 0), (10, 0), (10, 6), (5.05, 6)])]
    on_line = [(2, 3), (5.0, 3.0)]
    assert TW.breaks(f0, f1, on_line, None, None) == "a room label would leave every face"
    assert RC.rooms(f0, f1, on_line, None, None, [BAND]) is None
    assert RC.rooms(f0, f1, [(2, 3), (5.3, 3.0)], None, None, [BAND]) is None
    assert RC.rooms(f0, [], [(2, 3)], None, None, [BAND]) == "a room label would leave every face"


def test_a_door_at_the_partition_end_may_move_into_its_gap():
    drawn = RC.Drawn(page_of(BOX), 1.0)
    d0 = door((4.9, 0.0), w=0.8)                       # beside the band's end: read again 0.55 m away
    c = RC.criteria([], [], [], None, None, got(BOX, [d0]), got(BOX + [PART], [door((4.9, 0.55), w=0.8)]), [BAND],
                    drawn)
    assert c["opening_lost"] is None
    d1 = door((8.5, 0.0), w=0.8)                       # beyond the zone: at most half its width
    c = RC.criteria([], [], [], None, None, got(BOX, [d1]), got(BOX + [PART], [door((8.5 - 0.55, 0.0), w=0.8)]),
                    [BAND], drawn)
    assert c["opening_lost"]


def test_a_door_in_the_gap_at_a_partitions_end_stands_in_a_wall():
    # the partition runs along y = 3 from x = 1.1 to 10; the door 1.0 m wide in the gap from x = 0.1 to 1.1
    part = wall((1.1, 3.0), (10.0, 3.0), t=0.1, rule="w7_thin_partition")
    assert RC.hosted(door((0.6, 3.0), w=1.0), BOX + [part])
    assert RC.hosted(door((5.0, 3.0), w=0.9), BOX + [part])           # on the partition itself
    assert not RC.hosted(door((5.0, 4.5), w=0.9), BOX + [part])       # in the middle of a room
    turned = OpeningItem(kind="door", width=0.9, center=(5.0, 3.0), rotation_deg=90.0, box=[0, 0, 0, 0], entity="d",
                         evidence={})
    assert not RC.hosted(turned, [part])                               # across the wall's line
