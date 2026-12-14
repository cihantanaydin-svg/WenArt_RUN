"""Round D2 (14 Dec 2026), second cause: a room shrunk by its inset is several parts (real26), and the stroke index of
the window census read ``.exterior`` on it (``drawn_strokes.Drawn._candidates`` through ``window_census._stands_in_rooms``).
The parts of the inset are legitimate geometry (nothing is reduced): every part counts for the bounding box.
Failed with ``AttributeError: 'MultiPolygon' object has no attribute 'exterior'`` before the round."""
from __future__ import annotations

from types import SimpleNamespace

from shapely.geometry import box


def multi():
    return box(0, 0, 4, 3).union(box(5, 0, 6, 1))


def test_drawn_strokes_candidates_take_every_part_of_a_shrunk_room():
    from wenart.ingest import drawn_strokes
    strokes = [SimpleNamespace(pts=[(0.5, 0.5), (3.0, 0.5)], layer="A", id="s1", block=None, arc=None),
               SimpleNamespace(pts=[(5.2, 0.2), (5.8, 0.8)], layer="A", id="s2", block=None, arc=None),
               SimpleNamespace(pts=[(50.0, 50.0), (51.0, 50.0)], layer="A", id="far", block=None, arc=None)]
    d = drawn_strokes.Drawn(strokes, [1, 0, 0, 0, 1, 0])
    got = {h["id"] for h in d.strokes_in(multi())}
    assert got == {"s1", "s2"}                                       # the far one is outside both parts' box


def test_window_census_stands_in_rooms_on_a_multipart_inset():
    from wenart.ingest import window_census as WC
    strokes = [SimpleNamespace(pts=[(1.0, 1.0), (1.5, 1.0)], layer="L", id="s1", block="WIN_A", arc=None)]
    drawn = __import__("wenart.ingest.drawn_strokes", fromlist=["x"]).Drawn(strokes, [1, 0, 0, 0, 1, 0])
    census = WC.Census.__new__(WC.Census)
    census.rooms = [multi()]
    census.drawn = drawn
    census.window_centres = []
    assert census._stands_in_rooms("WIN_A") is True
