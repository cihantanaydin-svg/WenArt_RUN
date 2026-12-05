"""Round B2 (4 Dec 2026): the measured room check of the thin partitions (rule ``rb2_room_check``, id RB2-CHECK).

What: ``thin_walls.breaks`` refused a level read with thin partitions when anything beyond them changed (more than
``W7_BEYOND_M2`` of wall material, an opening's centre by 5 cm). A partition that closes rooms changes the reading
around it by design: a wing whose labels now lie in closed faces joins the building (its walls leave the site), the
outer ring is traced again round it, its gaps are read again. Round B measured it: with the truth deciding the bands,
the old check still refused 1299 of the 2542 true bands of the thin_pairs bench. This check judges the new reading
against the drawing and the hard structure instead of against the old reading:

- ``rooms``: no room label leaves every face, the outer walls do not open, no two labels of two faces fall into one,
  no fewer faces hold labels (``thin_walls.breaks`` without the readings), a label drawn on a partition's line left out
  (``rooms``);
- ``drawn_lost``: no drawn wall is lost: the building walls of the old reading whose two face lines lie on drawn lines
  (``RB2_FACE_TOL_M``, ``RB2_FACE_SHARE`` of their length) keep their material in the new one beyond the partitions'
  zone (``thin_walls.W7_ZONE_REACH_M``), up to the old allowance (``W7_BEYOND_M2`` plus ``G4_BEYOND_M2_PER_M`` per
  metre of partition read);
- ``undrawn_added``: no new wall material off the drawing: the new reading's building walls that are not drawn add no
  material beyond the zone (same allowance); the inferred walls of drawn joinery or gaps (``JOINERY_RULES``: a wide
  opening, a glazed facade, a wall made of openings) are judged by their own rules;
- ``opening_lost``: every door and window of the old reading stays (same kind, its centre within
  ``RB2_OPENING_MOVE`` of its width, at least ``W7_OPENING_SAME_M``; beside the partitions ``G4_OPENING_MOVE``),
  anywhere;
- ``opening_unhosted``: a door or window the new reading adds stands in a building wall (``hosted``: a wall on its
  line runs through it or ends at its span, a jamb);
- ``ring_inferred``: no more inferred walls close the outer ring.

``measures`` gives the numbers (for the round's measurement), ``criteria`` every criterion's verdict, ``breaks`` the
first failing one of ``CRITERIA`` (the kept ones) or None.

Why: the user, 4 Dec 2026: "We need bigger general improvements". The old check compared the reading with the reading
without the partitions ("nothing else may change"); the right reference is the drawing (drawn walls kept, no wall off
the drawn lines added, every opening kept) and the rooms (labels kept apart, the outer ring closed).

How: pure geometry (shapely) on the two readings' walls and openings and the page's drawn strokes in page metres
(``Drawn``, built once per page). The drawn test looks only at the walls that differ between the readings.
"""
from __future__ import annotations

import math
from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

from wenart.ingest import rule_guards as RG

RULE = "rb2_room_check"
RULE_PASSAGES = "rb3_rc_passages"   # round B3 (RB3-PASSAGE): open passages beyond the zone are compared too
RULE_HOSTED = "rb3_rc_hosted"       # round B3 (RB3-HOSTED): a kept door or window keeps a host wall
RB2_FACE_TOL_M = 0.02            # a wall face lies on a drawn line within this ...
RB2_FACE_SHARE = 0.6             # ... along this share of its length, on both faces
RB2_OPENING_MOVE = 0.5           # an opening read again beyond the partitions may move this share of its width
RB2_JAMB_M = 0.15                # a door or window stands in a wall: a wall on its line reaches this near its span
RB2_JAMB_LATERAL_M = 0.05        # ... its centre within the wall's half thickness plus this of the wall's line
RB2_LABEL_ON_BAND_M = 0.05       # a room label this near a partition's band lies on it (its text drawn over the line)
INFERRED_RING_RULES = ("outline_closure",)
# the inferred walls that stand for drawn joinery or a gap between two drawn jambs (a wide opening, a glazed facade or
# run, a wall made of openings): their own rules judged them against the drawing, they are no wall off the drawn lines
JOINERY_RULES = ("wide_gap", "glazed_run", "glazed_facade", "w4_jamb_stubs")
CRITERIA = ("rooms", "drawn_lost", "undrawn_added", "opening_lost", "opening_unhosted", "ring_inferred")


class Drawn:
    """The page's drawn strokes as segments in page metres with a tree (dimension strokes left out)."""

    def __init__(self, page, s: float, skip=frozenset()):
        segs = []
        for st in getattr(page, "strokes", None) or []:
            if st.id in skip or not st.pts:
                continue
            pts = [(float(x) * s, float(y) * s) for x, y in st.pts]
            if st.closed and len(pts) > 2:
                pts = pts + [pts[0]]
            for p, q in zip(pts, pts[1:]):
                if p != q:
                    segs.append(LineString([p, q]))
        self.segs = segs
        self.tree = STRtree(segs) if segs else None

    def cover(self, line: LineString, tol: float = RB2_FACE_TOL_M) -> float:
        """The share of ``line`` lying within ``tol`` of a drawn stroke."""
        if self.tree is None or line.length <= 0:
            return 0.0
        near = [self.segs[int(i)] for i in self.tree.query(line.buffer(tol))]
        if not near:
            return 0.0
        band = unary_union([g.buffer(tol, cap_style=2) for g in near])
        return min(1.0, line.intersection(band).length / line.length)


def _wall_parts(w) -> tuple:
    if isinstance(w, dict):
        return tuple(w["start"]), tuple(w["end"]), float(w["thickness"])
    return tuple(w.start), tuple(w.end), float(w.thickness)


def wall_key(w) -> tuple:
    a, b, t = _wall_parts(w)
    a, b = tuple(round(c, 3) for c in a), tuple(round(c, 3) for c in b)
    return min(a, b), max(a, b), round(t, 3)


def wall_polygon(w) -> Polygon:
    a, b, t = _wall_parts(w)
    return LineString([a, b]).buffer(max(t, 1e-4) / 2.0, cap_style=2, join_style=2)


def wall_drawn(w, drawn: Optional[Drawn]) -> bool:
    """Both face lines of ``w`` lie on drawn lines along ``RB2_FACE_SHARE`` of their length (a line-thin wall: its
    centre line)."""
    if drawn is None:
        return False
    (x0, y0), (x1, y1), t = _wall_parts(w)
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 1e-6:
        return False
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    nx, ny = -uy, ux
    offs = (0.0,) if t <= 2 * RB2_FACE_TOL_M else (-t / 2.0, t / 2.0)
    for o in offs:
        face = LineString([(x0 + nx * o, y0 + ny * o), (x1 + nx * o, y1 + ny * o)])
        if drawn.cover(face) < RB2_FACE_SHARE:
            return False
    return True


def _real(ops, kinds=("door", "window")) -> list:
    return [o for o in ops or [] if o.kind in kinds and not getattr(o, "virtual", False)]


def _g4_on() -> bool:
    """Round B3 (review of B2): the G4 allowances (``G4_BEYOND_M2_PER_M``, ``G4_OPENING_MOVE``) follow the G4 switches
    as in ``thin_walls.breaks``: with the G4 rules off the measured check grants none of them."""
    from wenart.ingest import rule_guards as RG
    return RG.active("g4_thin_drafted") or RG.active("g4_thin_door")


def _kept(o, others: list, zone=None) -> bool:
    """``o`` is read again in ``others``: same kind, its centre within ``RB2_OPENING_MOVE`` of its width (beside the
    partitions, within its width of their zone: ``thin_walls.G4_OPENING_MOVE``, a door at a partition's end is read again
    in the gap the partition now draws), at least ``W7_OPENING_SAME_M``."""
    from wenart.ingest.generic import thin_walls as TW
    w = float(o.width or 0.0)
    share = TW.G4_OPENING_MOVE if zone is not None and _g4_on() and zone.buffer(w).contains(Point(o.center)) \
        else RB2_OPENING_MOVE
    same = max(TW.W7_OPENING_SAME_M, share * w)
    return any(q.kind == o.kind and math.dist(q.center, o.center) <= same for q in others)


def hosted(o, walls: list) -> bool:
    """``o`` stands in a wall: a wall parallel to it (its rotation), its centre within the wall's half thickness plus
    ``RB2_JAMB_LATERAL_M`` of the wall's line, reaches its span grown by ``RB2_JAMB_M`` (the wall runs through it, or a
    jamb ends at it: a door in the gap between a partition's end and the wall across, pure)."""
    r = math.radians(float(o.rotation_deg or 0.0))
    ux, uy = math.cos(r), math.sin(r)
    cx, cy = float(o.center[0]), float(o.center[1])
    half = float(o.width or 0.0) / 2.0 + RB2_JAMB_M
    for w in walls or []:
        (x0, y0), (x1, y1), t = _wall_parts(w)
        L = math.hypot(x1 - x0, y1 - y0)
        if L < 1e-6:
            continue
        wx, wy = (x1 - x0) / L, (y1 - y0) / L
        if abs(wx * uy - wy * ux) > 0.05:
            continue
        if abs(-(cx - x0) * wy + (cy - y0) * wx) > t / 2.0 + RB2_JAMB_LATERAL_M:
            continue
        a, b = sorted(((x0 - cx) * wx + (y0 - cy) * wy, (x1 - cx) * wx + (y1 - cy) * wy))
        if a <= half and b >= -half:
            return True
    return False


def _inferred_ring(walls) -> int:
    return sum(1 for w in walls or [] if isinstance(getattr(w, "evidence", None), dict)
               and w.evidence.get("rule") in INFERRED_RING_RULES)


def _rule_of(w) -> str:
    ev = getattr(w, "evidence", None)
    ev = ev if isinstance(ev, dict) else {}
    return str(ev.get("rule") or ev.get("method") or "-")


def measures(got0: dict, got1: dict, bands: list, drawn: Optional[Drawn], rb3: bool = True) -> dict:
    """The numbers the criteria judge (pure): drawn wall material lost and wall material off the drawing added beyond
    the zone (m2; the added material by its walls' rules too), the allowance, the openings lost and unhosted, the
    inferred ring walls before and after."""
    from wenart.ingest.generic import thin_walls as TW
    zone = unary_union([b.polygon() for b in bands]).buffer(TW.W7_ZONE_REACH_M) if bands else None
    W0, W1 = list(got0.get("bwalls") or []), list(got1.get("bwalls") or [])
    k0, k1 = {wall_key(w) for w in W0}, {wall_key(w) for w in W1}
    ch0 = [w for w in W0 if wall_key(w) not in k1]
    ch1 = [w for w in W1 if wall_key(w) not in k0]

    def beyond(g):
        return g.difference(zone) if zone is not None and not g.is_empty else g
    lost = 0.0
    d0 = [w for w in ch0 if wall_drawn(w, drawn)]
    if d0:
        m1 = unary_union([wall_polygon(w) for w in W1]) if W1 else Polygon()
        lost = beyond(unary_union([wall_polygon(w) for w in d0]).difference(m1)).area
    added, by_rule = 0.0, {}
    u1 = [w for w in ch1 if _rule_of(w) not in JOINERY_RULES and not wall_drawn(w, drawn)]
    if u1:
        m0 = unary_union([wall_polygon(w) for w in W0]) if W0 else Polygon()
        g = beyond(unary_union([wall_polygon(w) for w in u1]).difference(m0))
        added = g.area
        if added > 0:
            for w in u1:
                a = g.intersection(wall_polygon(w)).area
                if a > 1e-6:
                    by_rule[_rule_of(w)] = round(by_rule.get(_rule_of(w), 0.0) + a, 4)
    ops0, ops1 = _real(got0.get("b_openings")), _real(got1.get("b_openings"))
    gone = [o for o in ops0 if not _kept(o, ops1, zone)]
    if rb3 and RG.active("rb3_rc_passages"):
        # round B3 (RB3-PASSAGE; review of B2): an open passage (kind 'opening') beyond the partitions' zone stays too,
        # as the old check compared it (a bridge of inferred wall material under the allowance closed a doorway)
        p0, p1 = _real(got0.get("b_openings"), ("opening",)), _real(got1.get("b_openings"), ("opening",))
        gone += [o for o in p0 if (zone is None or not zone.contains(Point(o.center))) and not _kept(o, p1, zone)]
    new = [o for o in ops1 if not _kept(o, ops0, zone)]
    if rb3 and RG.active("rb3_rc_hosted"):
        # round B3 (RB3-HOSTED; review of B2): every door and window stands in a wall, the kept ones too: one that
        # stood in a wall of the old reading may not lose it in the new one
        newset = {id(o) for o in new}
        unhosted = [o for o in ops1 if not hosted(o, W1) and (id(o) in newset or hosted(o, W0))]
    else:
        unhosted = [o for o in new if not hosted(o, W1)]
    allow = TW.W7_BEYOND_M2 + (TW.G4_BEYOND_M2_PER_M * sum(b.length for b in bands)
                               if RG.active("g4_thin_drafted") else 0.0)
    return {"drawn_lost_m2": round(lost, 4), "undrawn_added_m2": round(added, 4), "added_by_rule": by_rule,
            "allow_m2": round(allow, 4), "openings_lost": [(o.kind, round(float(o.width or 0.0), 2),
                                                             [round(c, 2) for c in o.center]) for o in gone],
            "openings_unhosted": [(o.kind, round(float(o.width or 0.0), 2), [round(c, 2) for c in o.center])
                                  for o in unhosted],
            "ring0": _inferred_ring(W0), "ring1": _inferred_ring(W1)}


def rooms(faces0: list, faces1: list, anchors: list, problem0, problem1, bands: list = ()) -> Optional[str]:
    """``thin_walls.breaks`` without the readings (a label leaves every face, the outer walls open, two labels of two
    faces in one, fewer labelled faces), a label lying on a partition's band (``RB2_LABEL_ON_BAND_M``: its text drawn
    over the new wall's line) left out: it names a room on one side, the band cannot take it from every face."""
    from wenart.ingest.generic import thin_walls as TW
    if bands:
        on = unary_union([b.polygon() for b in bands]).buffer(RB2_LABEL_ON_BAND_M)
        anchors = [a for a in anchors if not on.contains(Point(a))]
    return TW.breaks(faces0, faces1, anchors, problem0, problem1)


def criteria(faces0: list, faces1: list, anchors: list, problem0, problem1, got0: dict, got1: dict, bands: list,
             drawn: Optional[Drawn], m: Optional[dict] = None, rb3: bool = True) -> dict:
    """Every criterion's reason, or None where it holds (pure)."""
    from wenart.ingest.generic import thin_walls as TW
    m = m if m is not None else measures(got0, got1, bands, drawn, rb3)
    out = {"rooms": rooms(faces0, faces1, anchors, problem0, problem1, bands)}
    out["drawn_lost"] = (f"it would lose drawn walls beyond the partitions ({m['drawn_lost_m2']:.2f} m2 of wall "
                         f"material)" if m["drawn_lost_m2"] > m["allow_m2"] else None)
    out["undrawn_added"] = (f"it would add walls off the drawn lines beyond the partitions ({m['undrawn_added_m2']:.2f} "
                            f"m2 of wall material)" if m["undrawn_added_m2"] > m["allow_m2"] else None)
    out["opening_lost"] = (f"it would close the {m['openings_lost'][0][0]} {m['openings_lost'][0][1]:.2f} m read at "
                           f"({m['openings_lost'][0][2][0]:.2f}, {m['openings_lost'][0][2][1]:.2f})"
                           if m["openings_lost"] else None)
    out["opening_unhosted"] = (f"it would read the {m['openings_unhosted'][0][0]} at ({m['openings_unhosted'][0][2][0]:.2f}"
                               f", {m['openings_unhosted'][0][2][1]:.2f}) in no wall" if m["openings_unhosted"] else None)
    out["ring_inferred"] = ("it would need more inferred walls to close the outer ring" if m["ring1"] > m["ring0"]
                            else None)
    return out


def breaks(faces0: list, faces1: list, anchors: list, problem0, problem1, got0: dict, got1: dict, bands: list,
           drawn: Optional[Drawn], kept=CRITERIA, rb3: bool = True) -> Optional[str]:
    """Why the reading with the partitions breaks the drawing or the rooms (the first failing criterion of ``kept``),
    else None (pure)."""
    c = criteria(faces0, faces1, anchors, problem0, problem1, got0, got1, bands, drawn, rb3=rb3)
    for name in kept:
        if c.get(name):
            return c[name]
    return None


def breaks_b2(faces0: list, faces1: list, anchors: list, problem0, problem1, got0: dict, got1: dict, bands: list,
              drawn: Optional[Drawn], kept=CRITERIA) -> Optional[str]:
    """``breaks`` with round B2's criteria only (round B3's passages and kept hosts left out): the core's census of the
    verdicts round B3 changed (pure)."""
    c = criteria(faces0, faces1, anchors, problem0, problem1, got0, got1, bands, drawn, rb3=False)
    for name in kept:
        if c.get(name):
            return c[name]
    return None
