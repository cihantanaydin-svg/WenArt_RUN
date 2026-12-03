"""Generality round G3, part 2a, door fix round (3 Dec 2026): a door drawn in a wall at an angle (an angled frame)
stays a door. Generated-variation tests (the user's rule of 30 Nov, lesson UL600; lesson UL610: look-alikes in every
family, the expected outcome computed from the generator, never from the code under test).

The case that showed it: real10 L-1, the flat's entrance door ('100/230') in a gap running at 135 degrees between the
end of a 45-degree corridor chamfer and the end of an axis wall cut at the angle (a 0.13 m stub along the door's line);
the merged angled-wall code (W2) read the gap in the 45-degree frame, did not extend the stub (a junction's remnant
gives no direction) and dropped the end gap's door (an angled pass dropped every end gap's opening).

Each family is seeded and parametric: the door's line at 120/135/150 degrees and arbitrary (mirrored: 60/45/30), the
plan turned (0, 37 degrees, arbitrary) and mirrored, single and double leaves, hinged at either jamb, swinging to
either side, the leaf drawn open or not, wall thicknesses and door widths, drawn in mm, cm and m, near the origin or
in world coordinates. The page goes through the core's chain: wall primitives, the mask, the decomposition (the
angled frames), the gap reader with its angled passes. Pure, CPU only."""
from __future__ import annotations

import math
import os
import random

import pytest
from shapely.affinity import rotate, scale, translate
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

N = 48
UNITS = (("mm", 0.001), ("cm", 0.01), ("m", 1.0))


def _u(deg):
    return (math.cos(math.radians(deg)), math.sin(math.radians(deg)))


def _add(p, v, k=1.0):
    return (p[0] + k * v[0], p[1] + k * v[1])


class DoorScene:
    """A corner of a plan where a door stands in a wall at an angle: in the local frame the door's line runs from the
    jamb J1 at ``psi`` degrees to the jamb J2 (the door's width); at J1 a chamfer perpendicular to the door's line
    (at ``psi`` - 90) ends, joined below by an axis wall and on the right by an axis wall (real10's kitchen wall); at
    J2 the wall on the far side ends in a stub along the door's line (``stub`` m: real10's 0.13 m) and turns into an
    axis wall going up. ``far`` "wall" makes the far side a long wall along the door's line instead of a stub (a door
    in the middle of an angled wall). The whole plan is mirrored, turned by ``rho`` and shifted."""

    def __init__(self, rng: random.Random, k: int, far: str = "stub", world: bool = False):
        self.rho = [0.0, 37.0, rng.uniform(-90.0, 90.0)][k % 3]
        self.mirror = bool((k // 3) % 2)
        self.psi = [135.0, 120.0, 150.0, rng.uniform(110.0, 160.0)][k % 4]
        self.shift = (476980.0 + 3.0 * k, -71570.0) if world else (5.0, 4.0)
        self.double = (k // 6) % 4 == 3
        self.wd = rng.choice([1.2, 1.4, 1.6]) if self.double else rng.choice([0.8, 0.9, 1.0])
        self.t = rng.choice([0.10, 0.12, 0.16, 0.20])
        self.tc = rng.choice([0.12, 0.16, 0.20])
        self.leaf = rng.random() < 0.6
        self.hinge_at = rng.choice(["J1", "J2"])
        self.side = rng.choice([1.0, -1.0])
        u = _u(self.psi)
        self.C = (0.0, 0.0)                        # the corner: the chamfer meets the door's wall line (an L)
        self.J1 = _add(self.C, u, self.tc / 2.0)   # the jamb on the chamfer's side face
        self.J2 = _add(self.J1, u, self.wd)
        lc = rng.uniform(0.7, 1.2)                 # a frame: at least 0.6 m of drawn faces
        down = _u(self.psi + 90.0)                 # the chamfer runs from the corner away, perpendicular to the door
        self.P1 = _add(self.C, down, lc)
        self.walls = [(self.P1, self.C, self.tc, "chamfer")]
        self.walls.append((self.P1, (self.P1[0], self.P1[1] - rng.uniform(2.0, 3.0)), self.t, "axis"))
        self.walls.append((self.C, (self.C[0] + rng.uniform(2.0, 3.0), self.C[1]), self.t, "axis"))
        if far in ("stub", "nub"):
            # "stub": the wall's end drawn along the door's line, longer than thick (real10: 0.13 x 0.10 m); "nub": a
            # block no longer than thick (its direction not drawn)
            lo = max(0.12, 1.3 * self.t)
            ls = rng.uniform(lo, lo + 0.25) if far == "stub" else rng.uniform(0.05, max(0.06, 0.9 * self.t))
            self.P2 = _add(self.J2, u, ls)
            self.walls.append((self.J2, self.P2, self.t, "stub"))
            self.walls.append((self.P2, (self.P2[0], self.P2[1] + rng.uniform(2.0, 3.0)), self.t, "axis"))
        else:
            self.P2 = _add(self.J2, u, rng.uniform(1.2, 2.0))
            self.walls.append((self.J2, self.P2, self.t, "angled"))
        self.far = far

    # -- geometry -----------------------------------------------------------------------------------------------------
    def tf(self, p):
        g = Point(p)
        if self.mirror:
            g = scale(g, xfact=-1.0, yfact=1.0, origin=(0, 0))
        g = translate(rotate(g, self.rho, origin=(0, 0)), self.shift[0], self.shift[1])
        return (g.x, g.y)

    def material(self):
        """The wall material (local frame): each wall's rectangle, the jambs flush across the door's line."""
        rects = []
        for a, b, t, kind in self.walls:
            L = math.dist(a, b)
            ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
            ext = t / 2.0
            a2 = (a[0] - ux * ext, a[1] - uy * ext) if kind not in ("stub", "angled") else a
            b2 = (b[0] + ux * ext, b[1] + uy * ext)
            if kind == "chamfer":
                b2 = (b[0] + ux * self.t / 2.0, b[1] + uy * self.t / 2.0)   # it covers the L corner
            rects.append(LineString([a2, b2]).buffer(t / 2.0, cap_style=2, join_style=2))
        body = unary_union(rects)
        # the door's band is free (the jamb faces flush with the line's ends)
        band = LineString([self.J1, self.J2]).buffer(max(self.t, self.tc), cap_style=2)
        return body.difference(band).buffer(0)

    def door_strokes(self):
        """The door's swing arc(s) and open leaves (local frame), on the door layer."""
        u = _u(self.psi)
        n = (-u[1] * self.side, u[0] * self.side)
        out = []
        leaves = [("J1", self.J1, u, self.wd / 2.0 if self.double else self.wd),
                  ("J2", self.J2, (-u[0], -u[1]), self.wd / 2.0 if self.double else self.wd)]
        for name, hinge, along, r in leaves:
            if not self.double and name != self.hinge_at:
                continue
            a0 = math.degrees(math.atan2(along[1], along[0]))
            a1 = math.degrees(math.atan2(n[1], n[0]))
            d = (a1 - a0 + 540.0) % 360.0 - 180.0      # +-90
            pts = [_add(hinge, _u(a0 + d * i / 16.0), r) for i in range(17)]
            out.append(("arc", pts))
            if self.leaf:
                out.append(("leaf", [hinge, _add(hinge, n, r)]))
        return out

    @property
    def centre(self):
        return self.tf(((self.J1[0] + self.J2[0]) / 2.0, (self.J1[1] + self.J2[1]) / 2.0))

    @property
    def line_deg(self):
        a, b = self.tf(self.J1), self.tf(self.J2)
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180.0


def read_scene(sc: DoorScene, unit_m: float = 1.0, door: str = "door", rules_off: str = ""):
    """The scene drawn as a DXF page in drawing units (the wall material as filled hatch boundaries and outlines on
    the wall layer, the door's arc and leaf on the door layer; ``door`` "none" draws nothing in the gap, "furniture" a
    small table arc beside it) read through the core's chain. Returns (walls, openings), page metres."""
    from wenart.ingest.generic import core as CO
    from wenart.ingest.generic import openings as O
    from wenart.ingest.generic import walls as W
    from wenart.ingest.generic.model import GenericPage, Stroke
    k_ = 1.0 / unit_m
    mat = sc.material()
    polys = [mat] if mat.geom_type == "Polygon" else list(mat.geoms)
    strokes = []

    def pg(p):
        q = sc.tf(p)
        return (q[0] * k_, q[1] * k_)
    for k, p in enumerate(polys):
        rings = [list(p.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in p.interiors]
        for j, ring in enumerate(rings):
            pts = [pg(q) for q in ring]
            strokes.append(Stroke(id=f"ent:H{k}#{j}", kind="polyline", pts=pts, closed=True, fill=(0.5, 0.5, 0.5),
                                  layer="DUVAR"))
            strokes.append(Stroke(id=f"ent:O{k}_{j}", kind="polyline", pts=pts, closed=True, layer="DUVAR"))
    if door == "door":
        for j, (kind, pts) in enumerate(sc.door_strokes()):
            strokes.append(Stroke(id=f"ent:D{j}", kind="curve" if kind == "arc" else "line", pts=[pg(q) for q in pts],
                                  layer="KAPI"))
    elif door == "furniture":
        c = _add(((sc.J1[0] + sc.J2[0]) / 2.0, (sc.J1[1] + sc.J2[1]) / 2.0), _u(sc.psi - 90.0), 0.9)
        pts = [_add(c, _u(30.0 * i), 0.25) for i in range(13)]
        strokes.append(Stroke(id="ent:T0", kind="curve", pts=[pg(q) for q in pts], layer="MOBILYA"))
    page = GenericPage(file="plan.dxf", page=1, source_kind="dxf", units="dxf", units_to_m=unit_m,
                       size=(100.0 * k_, 100.0 * k_), strokes=strokes, wall_hint_layers=("DUVAR",))
    old = os.environ.get("WENART_RULES_OFF")
    try:
        if rules_off:
            os.environ["WENART_RULES_OFF"] = rules_off
        else:
            os.environ.pop("WENART_RULES_OFF", None)
        prims = W.wall_primitives(page, unit_m)
        mask = W.wall_mask(page, prims, unit_m)
        prim_ids = {i for p in prims for i in p.stroke_ids}
        strokes_m, _texts = CO.to_metres(page, unit_m)
        walls, _info = W.walls_from_mask(mask, [st for st in strokes_m if st.id not in prim_ids], "plan.dxf", None,
                                         units_to_m=unit_m)
        wall_ids = prim_ids - set(_info.get("dropped_strokes", []))
        non_wall = [st for st in strokes_m if st.id not in wall_ids]
        out_walls, openings, _log, _owned = O.gaps_and_openings(
            walls, non_wall, "plan.dxf", None, units_to_m=unit_m,
            wall_strokes=[st for st in strokes_m if st.id in wall_ids])
    finally:
        if old is None:
            os.environ.pop("WENART_RULES_OFF", None)
        else:
            os.environ["WENART_RULES_OFF"] = old
    return out_walls, openings


def _dd(a, b):
    d = abs(a - b) % 180.0
    return min(d, 180.0 - d)


def _host(walls, o, line_deg):
    """The read walls along the door's line (within 3 degrees) whose centre line passes within 2 cm of its centre."""
    out = []
    for w in walls:
        if math.dist(w.start, w.end) < 1e-6:
            continue
        d = math.degrees(math.atan2(w.end[1] - w.start[1], w.end[0] - w.start[0])) % 180.0
        if _dd(d, line_deg) <= 3.0 and LineString([w.start, w.end]).distance(Point(o.center)) <= 0.02:
            out.append(w)
    return out


def _doors(openings, centre, reach=0.3):
    return [o for o in openings if o.kind == "door" and math.dist(o.center, centre) <= reach]


# ------------------------------------------------------------------------------------------------ the door is kept
def _at_place(sc, walls, openings) -> bool:
    """One door near the gap, at its place (6 cm) and width (8 cm), in a wall along its line."""
    d = _doors(openings, sc.centre, reach=0.6)
    return len(d) == 1 and math.dist(d[0].center, sc.centre) <= 0.06 and abs(d[0].width - sc.wd) <= 0.08 \
        and bool(_host(walls, d[0], sc.line_deg))


def _family(base: int, n: int, far: str, unit_m: float = 1.0, world_every: int = 0):
    """``[(case, read on, read off)]`` of a family: each scene read with the rule on and off."""
    out = []
    for k in range(n):
        sc = DoorScene(random.Random(base + k), k, far=far, world=bool(world_every) and k % world_every == world_every - 1)
        on = read_scene(sc, unit_m)
        off = read_scene(sc, unit_m, rules_off="angled_door_gaps")
        out.append((sc, on, off))
    return out


def _never_worse(fam) -> list:
    """The cases the rule makes worse: a door at its place lost, or a door near the gap lost or doubled."""
    bad = []
    for k, (sc, on, off) in enumerate(fam):
        n_on, n_off = len(_doors(on[1], sc.centre, reach=0.6)), len(_doors(off[1], sc.centre, reach=0.6))
        if (_at_place(sc, *off) and not _at_place(sc, *on)) or n_on < min(n_off, 1) or n_on > max(n_off, 1):
            bad.append(k)
    return bad


@pytest.fixture(scope="module")
def stub_family():
    return _family(64000, N, "stub")


def test_door_at_an_angled_stub_read_in_its_wall(stub_family):
    """A door between the end of a chamfer and a wall's end drawn along the door's line (a stub longer than thick,
    real10 L-1's entrance door), at 30/45/60/135 degrees and arbitrary, turned and mirrored, single and double, hinged
    at either jamb, with or without its leaf: read once, in its gap, at its width, in a wall along its line, in at least
    85 % of the family (none with the rule off: the angled pass dropped every end gap's door); no case worse than with
    the rule off. Left: a chamfer the wall reader does not read at its angle (no angled frame), a double door read as
    two leaves on an axis wall, a corner where an axis wall's read end overlaps the gap."""
    placed = [k for k, (sc, on, _off) in enumerate(stub_family) if _at_place(sc, *on)]
    assert len(placed) >= 0.85 * len(stub_family), f"at their place: {len(placed)} of {len(stub_family)}"
    assert not _never_worse(stub_family), f"worse than with the rule off: {_never_worse(stub_family)}"


@pytest.mark.parametrize("unit", UNITS)
def test_door_at_an_angled_stub_in_drawing_units(unit):
    """The same family drawn in mm, cm and m (every fourth case in world coordinates): at their place in at least 80 %,
    never worse than with the rule off."""
    name, unit_m = unit
    fam = _family(65000, N // 3, "stub", unit_m, world_every=4)
    placed = [k for k, (sc, on, _off) in enumerate(fam) if _at_place(sc, *on)]
    assert len(placed) >= 0.8 * len(fam), f"{name}: at their place {len(placed)} of {len(fam)}"
    assert not _never_worse(fam), f"{name}: worse than with the rule off: {_never_worse(fam)}"


def test_door_at_an_angled_wall_end_read_in_its_gap():
    """A door between a long angled wall's end and the chamfer (the wall on the far side runs on along the door's line):
    read in its gap, in that wall, in at least 85 % of the family; never worse than with the rule off."""
    fam = _family(66000, N // 2, "wall")
    placed = [k for k, (sc, on, _off) in enumerate(fam) if _at_place(sc, *on)]
    assert len(placed) >= 0.85 * len(fam), f"at their place: {len(placed)} of {len(fam)}"
    assert not _never_worse(fam), f"worse than with the rule off: {_never_worse(fam)}"


def test_door_at_an_angled_nub_never_worse():
    """With the wall's end only a block (no longer than thick: its direction not drawn) the rule never loses or doubles
    a door the reading had (in its gap where an angled pass reads it, else read as before the rule)."""
    fam = _family(69000, N // 2, "nub")
    assert not _never_worse(fam), f"worse than with the rule off: {_never_worse(fam)}"


# ------------------------------------------------------------------------------------------------ look-alikes
@pytest.mark.parametrize("k", range(N // 2))
def test_no_door_without_a_swing_in_the_angled_gap(k):
    """The same gap with nothing drawn in it, or a table's arc in the room beside it, gets no door (the rule keeps
    only a door whose own drawn swing closes along the gap)."""
    rng = random.Random(67000 + k)
    sc = DoorScene(rng, k, far=["stub", "wall"][(k // 2) % 2])
    walls, openings = read_scene(sc, door=["none", "furniture"][k % 2])
    assert not _doors(openings, sc.centre, reach=0.6)


class KitchenScene(DoorScene):
    """real10's kitchen doors: the axis wall from the chamfer's corner holds a door hinged at the corner, closing along
    the axis wall; the angled line from the corner is a whole wall (no gap)."""

    def __init__(self, rng, k):
        super().__init__(rng, k, far="wall")
        self.kd = rng.choice([0.8, 0.9])
        self.kside = rng.choice([1.0, -1.0])
        self.walls.append((self.J1, self.J2, self.t, "angled"))      # the angled line closed

    def material(self):
        parts = [LineString([a, b]).buffer(t / 2.0, cap_style=2, join_style=2) for a, b, t, _k in self.walls
                 if _k != "chamfer"]
        parts.append(LineString([self.P1, _add(self.C, _u(self.psi - 90.0), self.t / 2.0)]).buffer(self.tc / 2.0,
                                                                                                   cap_style=2))
        x0 = self.tc / 2.0
        gap = LineString([(x0, 0.0), (x0 + self.kd, 0.0)]).buffer(self.t, cap_style=2)
        return unary_union(parts).difference(gap).buffer(0)

    def door_strokes(self):
        hinge = (self.tc / 2.0, 0.0)
        pts = [_add(hinge, _u(self.kside * 90.0 * i / 16.0), self.kd) for i in range(17)]
        return [("arc", pts), ("leaf", [hinge, _add(hinge, _u(self.kside * 90.0), self.kd)])]

    @property
    def kitchen_centre(self):
        return self.tf((self.tc / 2.0 + self.kd / 2.0, 0.0))


@pytest.mark.parametrize("k", range(N // 2))
def test_door_beside_an_angled_corner_stays_with_its_own_wall(k):
    """A door of the axis wall hinged at the chamfer's corner, closing along the axis wall (real10's kitchen doors) is
    that wall's door: read there as with the rule off, and no door on the angled line."""
    rng = random.Random(68000 + k)
    sc = KitchenScene(rng, k)
    walls, on = read_scene(sc)
    _w, off = read_scene(sc, rules_off="angled_door_gaps")
    kc = sc.kitchen_centre
    d_on = [o for o in on if o.kind == "door" and math.dist(o.center, kc) <= 0.1]
    d_off = [o for o in off if o.kind == "door" and math.dist(o.center, kc) <= 0.1]
    assert len(d_on) == 1 and len(d_off) <= 1
    assert not _doors(on, sc.centre, reach=0.3), "no door on the angled line"


def angled_run_scene(rng: random.Random, k: int):
    """An angled wall (30/45/60 degrees and arbitrary) with a door gap between two long pieces of it (a run gap),
    meeting axis walls at both ends; turned and mirrored."""
    sc = DoorScene(rng, k, far="wall")
    u = _u(sc.psi)
    a = _add(sc.J1, u, -rng.uniform(1.0, 1.6))
    sc.walls = [(a, sc.J1, sc.t, "angled"), (sc.J2, sc.P2, sc.t, "angled"),
                (a, (a[0], a[1] - 2.5), sc.t, "axis"), (sc.P2, (sc.P2[0], sc.P2[1] + 2.5), sc.t, "axis")]
    return sc


@pytest.mark.parametrize("k", range(N // 2))
def test_door_in_an_angled_run_gap_unchanged(k):
    """A door in a run gap of an angled wall (between two long pieces of it) is read as before the rule: the same
    openings with the rule on and off."""
    rng = random.Random(66500 + k)
    sc = angled_run_scene(rng, k)
    _w1, on = read_scene(sc)
    _w2, off = read_scene(sc, rules_off="angled_door_gaps")
    key = sorted((o.kind, round(o.center[0], 6), round(o.center[1], 6), round(o.width, 6)) for o in on)
    assert key == sorted((o.kind, round(o.center[0], 6), round(o.center[1], 6), round(o.width, 6)) for o in off)
    assert len(_doors(on, sc.centre, reach=0.1)) <= 1


def test_own_swing_pure():
    """``own_swing``: an arc hinged at the gap's end whose closed end lies along the gap is the gap's; one closing
    across the gap, or whose only end along the gap is the one its drawn leaf reaches, is not."""
    from wenart.ingest.generic import openings as O

    class It:
        def __init__(self, pts):
            self.pts = pts
    g = O.Gap("end", "h", 0.0, 0.1, 0.0, 1.0, [])
    g.cls = "door"
    along = {"center": (0.0, 0.05), "radius": 1.0, "start": (1.0, 0.05), "end": (0.0, 1.05)}
    g.found = {"arc": [along], "arcs": [], "leaves": [It([(0.0, 0.05), (0.0, 1.05)])]}
    assert O.own_swing(g)
    across = {"center": (0.0, 0.05), "radius": 1.0, "start": (0.0, -0.95), "end": (-1.0, 0.05)}
    g.found = {"arc": [across], "arcs": [], "leaves": []}
    assert not O.own_swing(g)
    g.found = {"arc": [along], "arcs": [], "leaves": [It([(0.0, 0.05), (1.0, 0.05)])]}   # the leaf lies along the gap
    assert not O.own_swing(g)
    g.found = {"arc": [], "arcs": [], "leaves": [], "open_leaf": True}
    assert O.own_swing(g)


def test_rule_switch_listed():
    from wenart.ingest import rule_guards as RG
    assert "angled_door_gaps" in RG.RULES


