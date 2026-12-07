"""The drawing conventions of the synthetic projects as reusable transforms (7 Dec 2026, round P3).

What: every convention the failure-class and weak-spot projects draw (``failure_projects``, ``weak_projects``) as a function
of a ``Plan`` or a ``FailureProject`` (spaced labels, jamb stubs, dimension chains, an axis grid, sliding sashes, a stair of
each kind, a stair's open side, corner fittings drawn as arcs, plain layer names, a double facade, an open passage, cut-line
openings, partial windows, a balcony element, a sheet frame, a plan with missing walls, a level mark in the title, a far
repeat or a storey drawn twice) and the registry ``REGISTRY`` that says, per convention: its name (after the drawing feature,
never after a project), its axes (the values it can be drawn with; the first value of each axis is the one the weak project
uses), the truth it implies, the base plans it can be drawn on and the conventions it cannot be combined with, with the
reason. The weak projects call these functions (the committed files are byte-equal to what they were: a test regenerates
them); ``wenart.synthetic.fuzz`` draws random points of the matrix ``conventions x base plans`` from the same registry.

Why (user, 7 Dec 2026: "We are encountering too many mistakes in every brand new project", lesson UL710 measure 3): every
weak-spot project so far was built by hand after a real project failed. Each real drawing combines conventions the
generator knew one at a time (a sheet frame and a missing wall: real26; a storey drawn twice with marks in the titles:
real14; cut-line openings: real17; a far repeat: real16; balconies without a door: real03). The failures come from the
combinations, so the generator combines them on purpose.

How: a convention is applied to the main plan (``p0``, the ground floor of every base, a flat drawn by ``base_house``) or to
the project; the truth is not stored in the convention: it follows from the layout (``failure_classes.reading_truth``: the
rooms are the holes of the wall union, openings and walls come from the plan), the convention only sets the plan's data
(``truth_type``, ``truth_absent``, ``drawn=False`` ...). Two conventions that change the same wall, opening, label or layer
name cannot be drawn together (``conflict``): the reason is stored with the convention (``Convention.touches``, ``excludes``,
``TOKEN_WHY``) and the matrix never draws such a pair. The order of application is ``ORDER`` (the plan's conventions
that add things first, the ones that remove walls last, then the project-level ones).
"""
from __future__ import annotations

import copy
import dataclasses
import math
from dataclasses import dataclass, field
from typing import Callable, Optional

from wenart.synthetic import failure_classes as FC
from wenart.synthetic.failure_classes import FailureProject, Label, Opening, Plan, Prim, StairTruth, TruthLevel, Wall, r6
from wenart.synthetic import failure_projects as FP
from wenart.synthetic.failure_projects import BRIEF, GROUND, base_house, stair_house, terrace_plan, upper_floor

BASES = ("house", "stair", "upper", "terrace")

# --------------------------------------------------------------------------------------------------------------------
# Helpers shared with the weak projects
# --------------------------------------------------------------------------------------------------------------------

SASH_T = 0.025               # m, a sash profile across the wall
SASH_OVERLAP = 0.07          # m, the two sashes overlap at the meeting rail
ELEMENT_BLOCK, ELEMENT_LAYER = "E7", "ALU"       # a drafter's neutral names: nothing says door or window
BALCONY_DEPTH = 1.3                               # m, deeper than a service balcony (1.0 m)
L_FURNITURE = "TEFRIS"
FRAME_LAYER = "glass"


def relabel(plan: Plan, mapping: dict) -> None:
    for lb in plan.labels:
        lb.text = mapping.get(lb.text, lb.text)


def drop_openings(plan: Plan, *ids: str) -> None:
    plan.openings = [o for o in plan.openings if o.id not in ids]


def tag(plan: Plan, op: Opening, text: str, off: tuple) -> Prim:
    """A size tag (text) beside an opening, ``off`` metres from the gap's centre."""
    at = plan.wall(op.wall).at(op.s)
    return Prim("text", FC.L_TEXT, [(r6(at[0] + off[0]), r6(at[1] + off[1]))], text=text, height=0.12)


def sliding_window_prims(plan: Plan, op: Opening) -> list:
    """Two sashes of a sliding window in ``op``'s gap on the window layer: each a thin rectangle on its own track
    (a quarter of the wall thickness either side of the axis), meeting with ``SASH_OVERLAP`` in the middle."""
    w = plan.wall(op.wall)
    s0, s1 = op.s - op.width / 2, op.s + op.width / 2
    mid = (s0 + s1) / 2
    q = w.t / 4
    out = []
    for (a, b), track in (((s0, mid + SASH_OVERLAP / 2), -q), ((mid - SASH_OVERLAP / 2, s1), q)):
        lo, hi = track - SASH_T / 2, track + SASH_T / 2
        out.append(Prim("poly", FC.L_WINDOW, [w.at(a, lo), w.at(b, lo), w.at(b, hi), w.at(a, hi)], closed=True))
    return out


def leaf_pieces(y0: float, y1: float, x0: float, x1: float, gaps: list) -> list:
    """The closed outlines of one facade leaf (y0..y1) from x0 to x1 on the wall layer, cut at ``gaps``."""
    out, x = [], x0
    for g0, g1 in sorted(gaps) + [(x1, x1)]:
        if g0 - x > 1e-6:
            out.append(Prim("poly", FC.L_WALL, [(r6(x), r6(y0)), (r6(g0), r6(y0)), (r6(g0), r6(y1)),
                                                (r6(x), r6(y1))], closed=True))
        x = g1
    return out


def hatch(x0: float, y0: float, x1: float, y1: float, pitch: float = 0.25) -> list:
    """Floor hatch: 45-degree lines ``pitch`` apart on TARAMA, clipped to the box (the drafter's tile hatch)."""
    from shapely.geometry import LineString, box

    clip, out, k = box(x0, y0, x1, y1), [], 0
    while True:
        c = x0 - (y1 - y0) + k * pitch          # the line y - y0 = x - c
        if c > x1:
            return out
        seg = LineString([(c, y0), (c + (y1 - y0) + (x1 - x0), y1 + (x1 - x0))]).intersection(clip)
        if seg.length > 0.05:
            (a, b) = list(seg.coords)[0], list(seg.coords)[-1]
            out.append(Prim("line", "TARAMA", [(r6(a[0]), r6(a[1])), (r6(b[0]), r6(b[1]))]))
        k += 1


def balcony(plan: Plan, p0: tuple, p1: tuple, normal: tuple) -> None:
    """A balcony off a facade run ``p0`` -> ``p1`` (on the facade's outer face, building metres) standing out
    ``BALCONY_DEPTH`` m along ``normal``: its edge a closed outline on the layer BALKON (no walls: real03's way), its word
    and its stated area written inside."""
    length = math.dist(p0, p1)
    d = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
    depth = BALCONY_DEPTH
    corners = [(r6(p0[0] + d[0] * a + normal[0] * o), r6(p0[1] + d[1] * a + normal[1] * o))
               for a, o in ((0.0, 0.0), (length, 0.0), (length, depth), (0.0, depth))]
    mid = (r6(p0[0] + d[0] * length / 2 + normal[0] * depth * 0.55),
           r6(p0[1] + d[1] * length / 2 + normal[1] * depth * 0.55))
    plan.prims.append(Prim("poly", "BALKON", corners, closed=True))
    plan.labels += [Label("BALKON", mid, height=0.15),
                    Label(f"{length * depth:.2f} m2".replace(".", ","), (mid[0], r6(mid[1] - 0.25)), height=0.12)]


def element(plan: Plan, oid: str, wall: str, at: tuple, width: float, truth_type: str = "door",
            as_block: bool = True) -> None:
    """The drawing's element in a facade gap: the four lines of a window across the gap, in the block E7 on the neutral
    layer ALU (every instance of one name is one block definition: the drawing's own element); the truth says
    ``truth_type``. ``as_block=False``: the same lines in the model space on the same layer."""
    op = FC.place(plan, oid, "window", wall, at, width, draw_symbol=False)
    op.truth_type = truth_type
    w = plan.wall(wall)
    s0, s1 = op.s - width / 2, op.s + width / 2
    h = w.t / 2
    plan.prims += [Prim("line", ELEMENT_LAYER, [w.at(s0, o), w.at(s1, o)], block=ELEMENT_BLOCK if as_block else "")
                   for o in (-h, -h / 3, h / 3, h)]


# the three balconies of the balcony flat: (the window the balcony's gap replaces, element id, wall, gap centre, width,
# facade run, normal)
BALCONIES = (("w_yatak2", "d_balkon1", "e2", (12.0 - 0.125, 2.2), 1.6, ((12.0, 1.0), (12.0, 3.4), (1.0, 0.0))),
             ("w_cocuk1", "d_balkon2", "e3", (10.0, 8.875), 1.4, ((9.0, 9.0), (11.0, 9.0), (0.0, 1.0))),
             ("w_salon2", "d_balkon3", "e1", (5.0, 0.125), 1.6, ((4.0, 0.0), (6.0, 0.0), (0.0, -1.0))))


def balcony_flat(plan: Plan, count: int = 3) -> float:
    """The flat with ``count`` balconies 1.3 m deep (the YATAK ODASI's off the right facade, the ÇOCUK ODASI's off the
    upper one, the SALON's off the lower one); the windows of the balcony gaps are taken out (the cases place their
    openings). Returns the plan's width."""
    width = 12.0
    drop_openings(plan, *[b[0] for b in BALCONIES[:count]])
    # a seventh room (the DEPO of synthetic-39, behind the corridor's end) so that the wall layer still closes round 70 % of
    # the labels with the balcony words outside the walls
    plan.walls = [Wall("i2", (0.0, 5.8), (12.0, 5.8), FC.INT_T) if w.id == "i2" else w for w in plan.walls]
    plan.labels.append(Label("DEPO", (10.25, 5.1)))
    plan.openings.append(Opening("d_depo", "door", "i6", 0.7, 0.8, hinge="start", side=-1))
    for b in BALCONIES[:count]:
        balcony(plan, *b[5])
    return width


# --------------------------------------------------------------------------------------------------------------------
# The conventions (each: a transform of the main plan or of the project)
# --------------------------------------------------------------------------------------------------------------------

def spaced_labels(plan: Plan, *, which: str = "all") -> None:
    """Room labels written letter by letter, one TEXT per letter (the drawing of synthetic-08; real07's site plan):
    ``which`` 'all' or 'alternate' (every second label)."""
    for k, lb in enumerate(plan.labels):
        if which == "all" or k % 2 == 0:
            lb.spaced = True


def jamb_stubs(plan: Plan, *, thickness: float = 0.16) -> None:
    """Inner walls ``thickness`` thick and every inner door's jambs drawn as real10's drafter draws them: on one side of
    the gap two short stubs side by side across the wall, on the other a frame cap (synthetic-09)."""
    plan.walls = [Wall(w.id, w.a, w.b, thickness) if w.id.startswith("i") else w for w in plan.walls]
    for op in plan.openings:
        if op.kind == "door" and op.wall.startswith("i"):
            op.jamb_start, op.jamb_end = ("cap", "stubs") if op.hinge == "start" else ("stubs", "cap")


def dimension_chain(plan: Plan, *, where: str = "both") -> None:
    """Exploded dimension chains on OLCU (tick circles, slashes, extension lines, lengths in centimetres): 'outer' on all
    four sides 0.3 m outside the outer faces and a total chain 0.9 m out, 'inner' along the SALON's facade and the ÇOCUK
    ODASI's right wall, 'both' (synthetic-11, real10 and real13). None of it is a wall, a window or a room."""
    W, H = 12.0, 9.0
    if where in ("outer", "both"):
        xs_bottom = [0.0, 1.2, 2.8, 4.2, 5.8, 6.925, 7.075, 8.8, 10.2, 12.0]
        xs_top = [0.0, 1.4, 2.6, 3.925, 4.075, 4.95, 5.55, 6.425, 6.575, 8.5, 9.9, 12.0]
        ys_left = [0.0, 1.5, 2.9, 4.325, 4.475, 4.6, 5.6, 5.725, 5.875, 9.0]
        ys_right = [0.0, 1.6, 2.8, 4.325, 4.475, 6.1, 7.1, 9.0]
        plan.prims += FC.dim_chain(xs_bottom, (-0.3,), "x", ext_from=-0.05)
        plan.prims += FC.dim_chain([0.0, W], (-0.9,), "x")
        plan.prims += FC.dim_chain(xs_top, (H + 0.3,), "x", ext_from=H + 0.05)
        plan.prims += FC.dim_chain([0.0, W], (H + 0.9,), "x")
        plan.prims += FC.dim_chain(ys_left, (-0.3,), "y", ext_from=-0.05)
        plan.prims += FC.dim_chain([0.0, H], (-0.9,), "y")
        plan.prims += FC.dim_chain(ys_right, (W + 0.3,), "y", ext_from=W + 0.05)
        plan.prims += FC.dim_chain([0.0, H], (W + 0.9,), "y")
        plan.title_at = (6.0, -3.6)
    if where in ("inner", "both"):
        plan.prims += FC.dim_chain([0.25, 1.2, 2.8, 4.2, 5.8, 6.925], (0.25 + 0.3,), "x")
        plan.prims += FC.dim_chain([4.475, 6.1, 7.1, 8.75], (W - 0.25 - 0.3,), "y")


def axis_grid(plan: Plan, *, grid: str = "full") -> None:
    """A grid of solid axis lines on AKS through the wall centres with lettered and numbered bubbles at both ends
    ('full'), or one lettered axis through the corridor's lower wall ('single')."""
    W, H = 12.0, 9.0
    if grid == "full":
        plan.prims += FC.axis_grid([0.125, 4.0, 7.0, 11.875], [0.125, 4.4, 8.875], (-2.0, -2.0, W + 2.0, H + 2.0),
                                   ["1", "2", "3", "4"], ["A", "B", "C"])
    else:
        plan.prims += FC.axis_grid([], [4.4], (-2.0, -2.0, 14.0, 11.0), [], ["B"])


def sliding_openings(plan: Plan, *, sashes: bool = True, salon_pair: str = "door_tag", kitchen: str = "sliding") -> None:
    """Sliding openings drawn as their leaves (synthetic-24, synthetic-32; the user's C0085, C0086, C0087, C0091 on real10):
    ``sashes``: the three windows w_salon1, w_yatak1 and w_cocuk1 as two sashes on two tracks on the window layer (truth:
    windows); ``salon_pair``: the SALON's second window as the same sashes with a door-high tag '160/220' beside them
    ('door_tag', truth a door) or as sliding leaves on the door layer with the window-high tag '160/140' ('window_tag', truth
    a window), 'none' keeps the window; ``kitchen``: the MUTFAK's door a sliding door on the door layer ('sliding'), or the
    MUTFAK turned into a lift (ASANSÖR) whose sliding door carries '90/210' ('lift', truth a door), 'none'."""
    if kitchen == "lift":
        relabel(plan, {"MUTFAK": "ASANSÖR"})
    for op in plan.openings:
        if sashes and op.id in ("w_salon1", "w_yatak1", "w_cocuk1"):
            op.draw_symbol = False
            plan.prims += sliding_window_prims(plan, op)
        if op.id == "d_mutfak" and kitchen != "none":
            op.kind = "sliding"
            if kitchen == "lift":
                plan.prims.append(tag(plan, op, "90/210", (0.0, 0.40)))
        if op.id == "w_salon2" and salon_pair != "none":
            if salon_pair == "door_tag":
                # the same sashes on the window layer with a door-high size tag beside them: a sliding door to the garden
                op.draw_symbol = False
                op.truth_type = "door"
                plan.prims += sliding_window_prims(plan, op)
                plan.prims.append(tag(plan, op, "160/220", (0.0, 0.45)))
            else:
                op.kind, op.truth_type = "sliding", "window"
                plan.prims.append(tag(plan, op, "160/140", (0.0, 0.45)))


def stair_edge(plan: Plan, *, run: bool = False) -> None:
    """A straight flight of 16 treads in the SALON along its inner wall (the corridor's lower wall), its open side drawn
    as two lines on the wall layer, free at both ends (synthetic-25: lines 5 cm apart, the user's C0053 on real07: 'no
    wall: the stair's edge'). ``run``: the lines 0.10 m apart run on past the flight's top end as the faces of a 0.10 m
    partition up to the next wall (synthetic-28: the partition is a wall, none along the flight)."""
    going, n = 0.25, 16                           # 17 risers of 0.176 m over a 3.00 m storey
    y_wall = 4.4 - FC.INT_T / 2 - 0.05            # 5 cm clear of the inner wall's face
    y_edge = y_wall - 1.0                         # a 1.0 m wide flight
    if run:
        x_end = 7.0 - FC.INT_T / 2                # the face of i3 (SALON | YATAK ODASI)
        x1 = x_end - 1.5                          # the flight's top end, 1.5 m short of i3
        x0 = x1 - n * going
        t = 0.10
        prims = [Prim("poly", FC.L_STAIR, [(r6(x0), y_edge), (r6(x1), y_edge), (r6(x1), y_wall), (r6(x0), y_wall)],
                      closed=True)]
        for k in range(1, n):
            x = r6(x0 + k * going)
            prims.append(Prim("line", FC.L_STAIR, [(x, y_edge), (x, y_wall)]))
        ym = (y_edge + y_wall) / 2
        prims += [Prim("line", FC.L_STAIR, [(r6(x0 + 0.1), ym), (r6(x1 - 0.1), ym)]),
                  Prim("line", FC.L_STAIR, [(r6(x1 - 0.1), ym), (r6(x1 - 0.25), ym + 0.08)]),
                  Prim("line", FC.L_STAIR, [(r6(x1 - 0.1), ym), (r6(x1 - 0.25), ym - 0.08)])]
        # the open side and the partition: two lines 0.10 m apart on the wall layer from the flight's foot to i3's face
        prims += [Prim("line", FC.L_WALL, [(r6(x0), r6(y_edge)), (r6(x_end), r6(y_edge))]),
                  Prim("line", FC.L_WALL, [(r6(x0), r6(y_edge - t)), (r6(x_end), r6(y_edge - t))])]
        plan.prims += prims
        # the partition stands in the truth; its faces are the two lines above (not drawn a second time)
        plan.walls.append(Wall("p1", (r6(x1), r6(y_edge - t / 2)), (r6(x_end), r6(y_edge - t / 2)), t, drawn=False))
    else:
        x0, x1 = 2.6, 6.6
        prims = [Prim("poly", FC.L_STAIR, [(x0, y_edge), (x1, y_edge), (x1, y_wall), (x0, y_wall)], closed=True)]
        for k in range(1, int(round((x1 - x0) / going))):
            x = r6(x0 + k * going)
            prims.append(Prim("line", FC.L_STAIR, [(x, y_edge), (x, y_wall)]))
        ym = (y_edge + y_wall) / 2
        prims += [Prim("line", FC.L_STAIR, [(x0 + 0.1, ym), (x1 - 0.1, ym)]),
                  Prim("line", FC.L_STAIR, [(x1 - 0.1, ym), (x1 - 0.25, ym + 0.08)]),
                  Prim("line", FC.L_STAIR, [(x1 - 0.1, ym), (x1 - 0.25, ym - 0.08)])]
        # the open side: the stringer and balustrade as two parallel lines 5 cm apart on the wall layer, free at both ends
        prims += [Prim("line", FC.L_WALL, [(x0, r6(y_edge)), (x1, r6(y_edge))]),
                  Prim("line", FC.L_WALL, [(x0, r6(y_edge - 0.05)), (x1, r6(y_edge - 0.05))])]
        plan.prims += prims
        n = int(round((x1 - x0) / going))
    plan.stairs.append(StairTruth("s_{L}_001", "straight", ((x0 + x1) / 2, ym), n + 1,
                                  extra={"treads": n, "box": [FC.rp((x0, y_edge)), FC.rp((x1, y_wall))]}))
    for lb in plan.labels:
        if lb.text == "SALON":
            lb.at = (2.0, 1.6)


def furniture_arcs(plan: Plan) -> None:
    """A quarter-circle corner shower in the BANYO (its curved front an arc of 0.80 m with its two straight sides, on the
    sanitary layer VITRIFIYE) and a quarter-round corner cabinet in the MUTFAK (an arc of 0.60 m on TEFRIS) beside the
    window gaps: curves that are no door swings (synthetic-26)."""
    # BANYO: x 4.0..6.5, y 5.8..9.0 (inner faces x 4.075..6.425, y 5.875..8.875); the shower in its top-right corner
    cx, cy, r = 6.425, 8.875, 0.80
    shower = [Prim("arc", "VITRIFIYE", [(cx, cy)], radius=r, angles=(180.0, 270.0)),
              Prim("line", "VITRIFIYE", [(cx - r, cy), (cx, cy)]),
              Prim("line", "VITRIFIYE", [(cx, cy - r), (cx, cy)]),
              Prim("arc", "VITRIFIYE", [(cx, cy)], radius=r - 0.05, angles=(180.0, 270.0))]
    # MUTFAK: x 0..4.0, y 5.8..9.0 (inner faces x 0.125..3.925, y 5.875..8.875); a quarter-round corner cabinet
    kx, ky, kr = 0.125, 8.875, 0.60
    cabinet = [Prim("arc", "TEFRIS", [(kx, ky)], radius=kr, angles=(270.0, 360.0)),
               Prim("line", "TEFRIS", [(kx, ky - kr), (kx, ky)]),
               Prim("line", "TEFRIS", [(kx, ky), (kx + kr, ky)])]
    plan.prims += shower + cabinet


def plain_layers(project: FailureProject) -> None:
    """Every layer renamed L1, L2 ... (layer 0 kept), so no layer name says wall, door, window or text (synthetic-31;
    real09 read twice with renamed layers lost 290 of 388 walls). The truth is that of the named layers."""
    project.plain_layers = True


def double_wall(plan: Plan, *, cavity: float = 0.04, shaft: bool = True) -> None:
    """The bottom facade drawn as two leaves, an inner 0.20 m leaf, a ``cavity`` and an outer 0.10 m skin (the build-up of a
    Turkish double wall with its insulation gap). The SALON's first window is a sliding window, its two sashes in the inner
    leaf's gap (the outer leaf's gap facing it is empty), its second opening a swung door through both leaves; ``shaft``: a
    0.10 m shaft wall 0.15 m inside the facade, parallel to it. Truth: one facade wall of the total thickness, one window,
    one door, the shaft wall a wall of its own (synthetic-33, the user's C0086 on real10)."""
    inner_t, outer_t = 0.20, 0.10
    total = inner_t + cavity + outer_t
    e1 = plan.wall("e1")
    e1.a, e1.b, e1.t, e1.drawn = (0.0, r6(total / 2)), (12.0, r6(total / 2)), r6(total), False
    plan.wall("i3").a = (7.0, r6(total))         # SALON | YATAK ODASI ends on the inner leaf's face
    plan.openings = [op for op in plan.openings if op.id != "w_yatak1"]
    gaps = []
    for op in plan.openings:
        if op.wall != "e1":
            continue
        if op.id == "w_salon1":                  # the sliding window: two sashes on two tracks in the inner leaf
            op.draw_symbol = False
            s0, s1 = op.s - op.width / 2, op.s + op.width / 2
            mid, yc, q = (s0 + s1) / 2, outer_t + cavity + inner_t / 2, inner_t / 4
            for (a, b), track in (((s0, mid + 0.035), yc - q), ((mid - 0.035, s1), yc + q)):
                lo, hi = track - 0.0125, track + 0.0125
                plan.prims.append(Prim("poly", FC.L_WINDOW, [(r6(a), r6(lo)), (r6(b), r6(lo)), (r6(b), r6(hi)),
                                                             (r6(a), r6(hi))], closed=True))
        if op.id == "w_salon2":                  # a swung door to the garden through both leaves
            op.kind, op.width, op.hinge, op.side = "door", 0.9, "start", 1
        gaps.append((op.s - op.width / 2, op.s + op.width / 2))
    x0, x1 = FC.EXT_T, 12.0 - FC.EXT_T           # the inner faces of e4 and e2
    plan.prims += leaf_pieces(outer_t + cavity, total, x0, x1, gaps)      # the inner leaf
    plan.prims += leaf_pieces(0.0, outer_t, x0, x1, gaps)                 # the outer skin
    if shaft:
        # the shaft wall: 0.10 m thick, 0.15 m inside the facade's inner face, from x 9.5 to e2's inner face
        ys = r6(total + 0.15 + 0.05)
        plan.walls.append(Wall("sh1", (9.5, ys), (x1, ys), 0.10))


def open_passage(plan: Plan, *, decoys: bool = True) -> None:
    """The SALON opens to the HOL where the corridor's lower partition ends 2.325 m short of the SALON | YATAK ODASI wall
    (nothing in the gap but the floor hatch on TARAMA and the grid axis B on AKS): an open passage up to the ceiling.
    ``decoys``: beside it the MUTFAK's 1.20 m doorless gap with a dashed beam (KIRIS) along both faces, the BANYO's only way
    in drawn as an empty 0.80 m gap and an empty 0.80 m gap in the MUTFAK's outer wall, none of them an open passage
    (synthetic-34, the user's C0053 on real07, UL363)."""
    gone = ("d_salon", "d_mutfak", "d_banyo") if decoys else ("d_salon",)
    plan.openings = [op for op in plan.openings if op.id not in gone]
    x_end = 7.0 - FC.INT_T / 2                  # the face of i3 (SALON | YATAK ODASI)
    x0 = 4.6                                     # the corridor's lower partition ends here, short of i3
    plan.openings.append(Opening("p_salon", "opening", "i1", r6((x0 + x_end) / 2), r6(x_end - x0), draw_symbol=False,
                                 truth_attrs={"open_passage": True}))
    if decoys:
        plan.openings += [
            Opening("g_beam", "opening", "i2", 2.0, 1.2, draw_symbol=False, truth_attrs={"open_passage": False}),
            Opening("g_banyo", "opening", "i2", 5.2, 0.8, draw_symbol=False, truth_attrs={"open_passage": False}),
            Opening("g_facade", "opening", "e4", 1.6, 0.8, draw_symbol=False, truth_type="window",   # e4: s = 9 - y
                    truth_attrs={"open_passage": False})]
        h = FC.INT_T / 2
        plan.prims += [Prim("line", "KIRIS", [(1.4, r6(5.8 - h)), (2.6, r6(5.8 - h))], linetype="DASHED"),
                       Prim("line", "KIRIS", [(1.4, r6(5.8 + h)), (2.6, r6(5.8 + h))], linetype="DASHED")]
    plan.prims += hatch(x0 + 0.1, 3.9, x_end - 0.1, 4.9)
    plan.prims += FC.axis_grid([], [4.4], (-2.0, -2.0, 14.0, 11.0), [], ["B"])


def cut_line_openings(plan: Plan, *, sliding_leaf: bool = True, decoys: bool = True) -> None:
    """Every opening marked by two cut lines on the wall layer 'duvar-kesim' (a wall layer by its name), one on each wall face
    from jamb to jamb, the wall faces stopping open at the jambs (round C1, UL697: real17's shower doors). Four more windows
    keep the census share above the 0.80 gate. ``sliding_leaf``: the BANYO's door a 0.80 m sliding door of which only its
    cut lines span the opening, the leaf (1.2 x the opening, half open) lying beside the wall face with the word 'SÜRGÜ
    KAPI'. ``decoys``: two gaps of the wall faces the cut layer also closes that are no openings (truth: wall): a column
    drawn on the cut layer in the corridor wall and a bare 0.80 m span of cut lines in an outer wall (synthetic-38)."""
    for op in plan.openings:
        op.cut_lines = True
        op.jamb_start = op.jamb_end = "open"
        if sliding_leaf and op.id == "d_banyo":
            op.kind, op.width, op.draw_symbol, op.leaf_beside = "sliding", 0.8, False, True
            op.leaf_len = 1.2               # not real17's 1.3 x: the rule must not be tuned to one leaf length
    plan.openings += [Opening("w_yatak3", "window", "e2", 3.6, 0.5, cut_lines=True, jamb_start="open", jamb_end="open"),
                      Opening("w_cocuk3", "window", "e2", 7.9, 0.8, cut_lines=True, jamb_start="open", jamb_end="open"),
                      Opening("w_salon4", "window", "e4", 8.0, 0.8, cut_lines=True, jamb_start="open", jamb_end="open"),
                      Opening("w_mutfak2", "window", "e3", 0.9, 0.6, cut_lines=True, jamb_start="open", jamb_end="open")]
    if decoys:
        plan.openings += [
            Opening("x_column", "opening", "i1", 10.5, 0.5, draw_symbol=False, truth_type="absent", cut_lines=True,
                    box_on_cut=True, jamb_start="open", jamb_end="open"),
            Opening("x_outer", "opening", "e1", 8.0, 0.8, draw_symbol=False, truth_type="absent", cut_lines=True,
                    jamb_start="open", jamb_end="open")]


def partial_windows(plan: Plan, *, salon_tag: bool = True) -> None:
    """The plan draws the windows of the YATAK ODASI (w_yatak1, w_yatak2) and leaves the MUTFAK and the ÇOCUK ODASI silent: an
    exterior face and nothing drawn on it. The SALON's window w_salon1 is in the truth and ``salon_tag``: not drawn, only its
    size tag '160/140' is written beside it (the reader pays recall for it until it reads a window from its tag; False: the
    SALON has no window in the truth). A DEPO behind the corridor's end (door from the corridor, one exterior face) and
    the BANYO (a wet room) are the decoys of the rule: negated windows (``absent``) at the places the rule would put one
    (synthetic-39, round C2b)."""
    keep = {"w_yatak1", "w_yatak2", "w_banyo"} | ({"w_salon1"} if salon_tag else set())
    plan.openings = [o for o in plan.openings if o.kind != "window" or o.id in keep]
    for o in plan.openings:
        if o.id == "w_salon1":                  # in the truth, not on the plan: the tag is all the drawing shows
            o.draw_symbol = o.cut = False
        elif o.id == "w_banyo":                 # negated: nothing is drawn, the truth says no window here
            o.draw_symbol = o.cut = False
            o.truth_absent = True
    if salon_tag:
        plan.prims.append(Prim("text", FC.L_TEXT, [(1.4, 0.75)], text="160/140", height=0.2))
    # the DEPO: the corner behind the corridor's end (x 8.5-12, y 4.4-5.8), closed by the corridor's upper wall run on (i2),
    # one door from the corridor; the negated window sits in the middle of its exterior face
    plan.walls = [Wall("i2", (0.0, 5.8), (12.0, 5.8), FC.INT_T) if w.id == "i2" else w for w in plan.walls]
    plan.labels.append(Label("DEPO", (10.25, 5.1)))
    plan.openings.append(Opening("d_depo", "door", "i6", 0.7, 0.8, hinge="start", side=-1))
    plan.openings.append(Opening("w_depo", "window", "e2", 5.1, 1.0, draw_symbol=False, cut=False, truth_absent=True))


def balcony_element(plan: Plan, *, count: int = 3, as_block: bool = True) -> None:
    """``count`` balconies 1.3 m deep, each reached through one 1.4 to 1.6 m opening drawn as the same element: four lines
    across the wall in the block 'E7' on the layer 'ALU' (names that say neither door nor window; ``as_block`` False: the
    same lines in the model space), no swing, no size tag, nowhere else (the other windows are drawn on PENCERE). The
    drawing has no door onto any balcony, so the element is how it draws its balcony door. Truth: a door at each balcony
    gap (synthetic-41, round B1, UL703: real03's balconies without a door)."""
    balcony_flat(plan, count)
    for b in BALCONIES[:count]:
        element(plan, b[1], b[2], b[3], b[4], as_block=as_block)


def partial_walls(plan: Plan, *, missing: str = "north_and_corridor_end") -> None:
    """The plan's north wall (and the corridor's end) not drawn: a plan whose north side is drawn on another sheet (round
    R26-B, real26's basement and ground floor). The openings of the missing walls and the ones that touch none of the rooms
    that stay closed are not in the truth (the truth checks that every opening touches a room). This convention leaves the
    outline open on purpose."""
    gone = ("e3", "i6") if missing == "north_and_corridor_end" else ("e3",)
    plan.walls = [w for w in plan.walls if w.id not in gone]
    plan.openings = [o for o in plan.openings if o.wall not in gone]
    # the rooms that stay closed are the truth's rooms: an opening that touches none of them lies in the part of the flat
    # drawn on another sheet
    from shapely.geometry import Point as _Pt
    faces = FC.room_faces(plan)
    plan.openings = [o for o in plan.openings
                     if any(f.distance(_Pt(plan.wall(o.wall).at(o.s))) <= 0.2 for f in faces)]


HALL_BOX = (8.7, 5.95, 11.7, 8.7)


def stair(plan: Plan, *, kind: str = "u_winder") -> None:
    """The stair hall's stair drawn as ``kind``: 'u_landing' (two flights of 9 treads, a landing), 'u_winder' (six straight
    treads, five winders round the turn, six back, every tread numbered 1 to 17: synthetic-15, UL286) or 'curved' (a half-turn
    curved stair of 18 treads round a 0.3 m eye, outer radius 1.3 m, numbered: synthetic-22, real07). The base's own U stair
    is taken out first; a base without a stair hall gets its ÇOCUK ODASI turned into the stair hall (MERDİVEN)."""
    x0, y0, x1, y1 = HALL_BOX
    if not any(lb.text == "MERDİVEN" for lb in plan.labels):
        relabel(plan, {"ÇOCUK ODASI": "MERDİVEN"})
        for lb in plan.labels:
            if lb.text == "MERDİVEN":
                lb.at = (7.6, 7.4)

    def inside(p: Prim) -> bool:
        return all(x0 - 1e-6 <= q[0] <= x1 + 1e-6 and y0 - 1e-6 <= q[1] <= y1 + 1e-6 for q in p.pts)

    plan.prims = [p for p in plan.prims if not (p.layer == FC.L_STAIR and p.pts and inside(p))]
    plan.stairs = [s for s in plan.stairs if not s.kind.startswith(("u_", "curved"))]
    if kind == "curved":
        prims, truth = FC.curved_stair(10.2, 7.35, 0.3, 1.3, 18)
        plan.prims += prims
        plan.stairs.append(StairTruth("s_{L}_001", "curved", (10.2 + 0.65, 7.35), 18, extra=truth))
        return
    winders = 5 if kind == "u_winder" else 0
    flights, going = (6, 0.27) if winders else (9, 0.25)
    prims, truth = FC.u_stair(x0, y0, x1, y1, going, flights, flights, winders=winders, numbers=bool(winders))
    plan.prims += prims
    risers = truth["treads"] + (0 if winders else 1)
    plan.stairs.append(StairTruth("s_{L}_001", kind, ((x0 + x1) / 2, (y0 + y1) / 2), risers, extra=truth))


# ----- project-level conventions ---------------------------------------------------------------------------------------

def sheet_frame_prims(x0: float, y0: float, x1: float, y1: float, layer: str = FRAME_LAYER, pitch: float = 0.2,
                      strip: bool = True) -> list:
    """A sheet frame as real26 draws it: an outer rectangle on one layer, a second ``pitch`` inside it (a double line) and,
    ``strip``, a title strip 1.8 m deep along the bottom edge (two more rectangles), all closed polylines (sheet metres)."""
    d, deep = pitch, 1.8
    out = [Prim("poly", layer, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], closed=True),
           Prim("poly", layer, [(x0 + d, y0 + d), (x1 - d, y0 + d), (x1 - d, y1 - d), (x0 + d, y1 - d)], closed=True)]
    if strip:
        out += [Prim("poly", layer, [(x0, y0), (x1, y0), (x1, y0 + deep), (x0, y0 + deep)], closed=True),
                Prim("poly", layer, [(x0 + d, y0 + d), (x1 - d, y0 + d), (x1 - d, y0 + deep - d), (x0 + d, y0 + deep - d)],
                     closed=True)]
    return out


def title_box(plan: Plan) -> Optional[tuple]:
    """The sheet box (x0, y0, x1, y1, metres) of a plan's title and its scale note when the title has been moved from its
    default place below the plan (``plan.title_at``, plan metres from the plan origin, text from its insertion point to the right: a dimension
    chain pushes it down), else None: a title at its default place stays out of the extent on purpose (the frame of the
    committed synthetic-44 is drawn without it, and the byte-equal test keeps it so); 0.32 m a letter at the title height."""
    if not plan.title or not plan.title_at:
        return None
    w = max(len(plan.title) * 0.32, 2.0)
    ax, ay = plan.origin[0] + plan.title_at[0], plan.origin[1] + plan.title_at[1]
    return ax, ay - 0.6, ax + w, ay + 0.4


def sheet_extent(project: FailureProject, titles: bool = False) -> tuple:
    """The sheet box (x0, y0, x1, y1, metres) of the walls and the primitives of every plan and the sheet primitives (a
    circle or an arc by its radius): what a frame or a copy must clear. ``titles``: also the boxes of the titles that were
    moved from their default place (``title_box``), so that a title never lands on the frame."""
    xs, ys = [], []
    for plan in project.plans:
        bx0, by0, bx1, by1 = plan.bounds()
        xs += [plan.origin[0] + bx0, plan.origin[0] + bx1]
        ys += [plan.origin[1] + by0, plan.origin[1] + by1]
        for p in plan.prims:
            for q in p.pts:
                xs += [plan.origin[0] + q[0] - p.radius, plan.origin[0] + q[0] + p.radius]
                ys += [plan.origin[1] + q[1] - p.radius, plan.origin[1] + q[1] + p.radius]
        box = title_box(plan) if titles else None
        if box:
            xs += [box[0], box[2]]
            ys += [box[1], box[3]]
    for p in project.sheet_prims:
        for q in p.pts:
            xs += [q[0] - p.radius, q[0] + p.radius]
            ys += [q[1] - p.radius, q[1] + p.radius]
    return r6(min(xs)), r6(min(ys)), r6(max(xs)), r6(max(ys))


def sheet_frame(project: FailureProject, *, layer: str = FRAME_LAYER, pitch: float = 0.2, strip: bool = True) -> None:
    """The drawings inside a sheet frame drawn as closed rectangles on one layer (default 'glass': a layer name that says
    window), a double line and a title strip, 1 m round the plans' walls (3 m below, 1.5 m above: the strip and the title).
    The frame closes in every label (a rectangle round the whole plan always does): it must not be read as walls
    (synthetic-44, round R26-B: real26 took the frame for the walls and left the drawn ones out)."""
    x0, y0, x1, y1 = sheet_extent(project, titles=True)
    project.sheet_prims += sheet_frame_prims(x0 - 1.0, y0 - 3.0, x1 + 1.0, y1 + 1.5, layer, pitch, strip)


def mark_title(title: str, z: float, mark: str, suffix: str = "none") -> str:
    """A plan title with its level mark: 'bracket' '(+3.00) 1. KAT PLANI' (real14), 'elevation_only' '+3.00 KOTU KAT PLANI'
    for a floor above the ground (synthetic-14: no floor word), 'none' as it is; ``suffix`` 'scale' appends '(1/50)', any
    other text is appended as it is ('(Açık mutfak)' is how 43's alternative is named), 'none' nothing."""
    m = "±0.00" if abs(z) < 1e-9 and mark == "plain" else f"{z:+.2f}"
    if mark == "bracket":
        out = f"({m}) {title}"
    elif mark == "elevation_only" and z > 1e-9:
        out = f"{m} KOTU KAT PLANI"
    elif mark == "plain":
        out = f"{m} {title}"
    else:
        out = title
    if suffix and suffix != "none":
        out += " " + ("(1/50)" if suffix == "scale" else suffix)
    return out


def title_marks(project: FailureProject, *, mark: str = "bracket", suffix: str = "none") -> None:
    """Every plan's title carries its level's mark (``mark_title``) and, ``suffix``, a bracket note after it. The levels'
    labels and elevations (the truth) stay as they are: a scale note in brackets is no alternative."""
    for plan in project.plans:
        lv = next((lv for lv in project.levels if lv.plan == plan.key), None)
        if lv is not None and plan.title:
            plan.title = mark_title(plan.title, lv.elevation, mark, suffix)


def has_title_marks(project: FailureProject) -> bool:
    return any(p.title and (p.title.startswith("(") or p.title[:1] in "+±") for p in project.plans)


def copy_plan(plan: Plan, key: str, origin: tuple, *, title="keep", drop_walls: tuple = ()) -> Plan:
    """A copy of a plan under another key at another sheet position (a revision: ``drop_walls`` leaves some walls out)."""
    c = copy.deepcopy(plan)
    c.key, c.origin = key, origin
    if title != "keep":
        c.title = title
    if drop_walls:
        c.walls = [w for w in c.walls if w.id not in drop_walls]
    return c


def copies(project: FailureProject, *, kind: str = "far_repeat", gap: float = 14.0) -> None:
    """The drawing copied on the sheet. 'far_repeat': an untitled copy of the main plan ``gap`` m to the right of the last
    drawing (real16's four equal blocks on one page; synthetic-40): another building, a variant or another floor; the main
    level must stay whole, the copy's walls stand in the truth as ``absent`` entries. 'storey_twice': the whole set of
    plans drawn again 30 m below it, every title carrying its level mark (real14's drawing set twice; synthetic-43), the
    copy of the upper plan without its BANYO | MERDİVEN wall (a revision); the copies are no storeys (truth: the same levels)."""
    if kind == "far_repeat":
        main = project.plans[0]
        x0, y0, x1, y1 = sheet_extent(project)
        key = f"p{len(project.plans)}"
        project.plans.append(copy_plan(main, key, (x1 + gap, main.origin[1]), title=None))
        first = project.levels[0]
        project.levels[0] = dataclasses.replace(first, decoys=tuple(first.decoys) + (key,))
        project.extra_truth.setdefault("copies", {})[first.id] = key
        return
    shift = 30.0
    if not has_title_marks(project):
        title_marks(project, mark="bracket")
    originals = list(project.plans)
    for p in originals:
        p.origin = (p.origin[0], p.origin[1] + shift)
    project.sheet_prims = [dataclasses.replace(p, pts=[(q[0], q[1] + shift) for q in p.pts]) for p in project.sheet_prims]
    again = []
    for k, p in enumerate(originals):
        drop = ("i5",) if k == 1 and any(w.id == "i5" for w in p.walls) else ()
        again.append(copy_plan(p, f"c{p.key}", (p.origin[0], p.origin[1] - shift), drop_walls=drop))
    project.plans += again
    project.extra_truth["copies"] = {lv.id: f"c{lv.plan}" for lv in project.levels}


# --------------------------------------------------------------------------------------------------------------------
# The registry
# --------------------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Convention:
    """One drawing convention: its name, its axes (the values it can be drawn with; the first is the weak project's), what
    the truth says about it, the base plans it is drawn on and what it cannot be combined with."""
    name: str
    level: str                                   # "plan" (the main plan) | "project"
    summary: str
    truth: str
    axes: dict
    fn: Callable = field(compare=False)
    touches: frozenset = frozenset()             # what it changes: two conventions sharing a token cannot be combined
    excludes: dict = field(default_factory=dict, compare=False)     # name -> why (explicit)
    bases: tuple = BASES
    cites: str = ""                              # the real project that showed it, the weak project that draws it

    def defaults(self) -> dict:
        return {a: v[0] for a, v in self.axes.items()}

    def apply(self, project: FailureProject, **axes) -> None:
        values = dict(self.defaults(), **axes)
        for a, v in values.items():
            if a not in self.axes or v not in self.axes[a]:
                raise ValueError(f"convention {self.name}: axis {a}={v!r} not in {self.axes.get(a)}")
        target = project.plans[0] if self.level == "plan" else project
        self.fn(target, **values)


TOKEN_WHY = {
    "layer-names": "a rule that keys on a layer name and plain layers that erase the names",
    "inner-wall-thickness": "positions drawn from the base flat's 0.15 m inner walls and a convention that changes those walls",
    "jamb-style": "both set the jambs of the same openings",
}


def _c(name, level, summary, truth, axes, fn, touches=(), excludes=None, cites="", bases=BASES) -> Convention:
    return Convention(name, level, summary, truth, axes, fn, frozenset(touches), dict(excludes or {}), bases, cites)


_WINDOWS = ("w_salon1", "w_salon2", "w_salon3", "w_yatak1", "w_yatak2", "w_mutfak", "w_banyo", "w_cocuk1", "w_cocuk2")

CONVENTIONS = (
    _c("stair", "plan", "the stair hall's stair drawn as a U stair with a landing, with winders (numbered treads) or curved",
       "one stair of that kind, its risers as the numbered treads", {"kind": ("u_winder", "u_landing", "curved")}, stair,
       {"label:MERDİVEN", "stair:hall"}, cites="synthetic-15, synthetic-22 (real07)"),
    _c("double_wall", "plan", "the bottom facade as two leaves with a cavity, a sliding window and a door through both",
       "one facade wall of the total thickness, one window, one door, a shaft wall of its own",
       {"cavity": (0.04, 0.08), "shaft": (True, False)}, double_wall,
       {"wall:e1", "wall:i3", "opening:w_salon1", "opening:w_salon2", "opening:w_yatak1"},
       cites="synthetic-33 (real10, C0086)"),
    _c("open_passage", "plan", "a partition ending short of the next wall: nothing in the gap but hatch and an axis",
       "an opening with no wall over it there only; the decoys are no open passage", {"decoys": (True, False)},
       open_passage, {"opening:d_salon", "opening:d_mutfak", "opening:d_banyo", "wall-face:i1", "wall:i2", "axis:B",
                      "dep:inner-wall-thickness"}, cites="synthetic-34 (real07, C0053)"),
    _c("partial_windows", "plan", "a plan that draws some windows and leaves the others silent; a window shown only by its tag",
       "the drawn windows (and the tagged one), a negated window in the DEPO and the BANYO",
       {"salon_tag": (True, False)}, partial_windows,
       {f"opening:{w}" for w in _WINDOWS} | {"wall:i2", "label:DEPO", "opening:d_depo", "dep:inner-wall-thickness"},
       cites="synthetic-39 (round C2b)"),
    _c("balcony_element", "plan", "balconies reached through one neutral element (a block of four lines) drawn nowhere else",
       "a door at every balcony gap", {"count": (3, 1, 2), "as_block": (True, False)}, balcony_element,
       {"opening:w_yatak2", "opening:w_cocuk1", "opening:w_salon2", "wall:i2", "dep:wall:e3", "label:DEPO",
        "opening:d_depo", "dep:inner-wall-thickness"}, cites="synthetic-41 (real03, UL703)"),
    _c("sliding_openings", "plan", "sliding windows and doors drawn as their leaves, with and without a size tag",
       "windows stay windows, a door-high tag makes a door, the lift's sliding door is a door",
       {"sashes": (True, False), "salon_pair": ("door_tag", "window_tag", "none"),
        "kitchen": ("sliding", "lift", "none")}, sliding_openings,
       {"opening:w_salon1", "opening:w_salon2", "opening:w_yatak1", "opening:w_cocuk1", "opening:d_mutfak",
        "label:MUTFAK", "dep:wall:e3"}, cites="synthetic-24, synthetic-32 (real10, C0085 to C0091)"),
    _c("cut_line_openings", "plan", "every opening marked by two cut lines on a wall layer, a sliding door as a leaf beside the wall",
       "the base openings, the sliding door and four more windows; two decoys that are wall",
       {"sliding_leaf": (True, False), "decoys": (True, False)}, cut_line_openings,
       {"opening:*", "jamb-style", "dep:layer-names"}, cites="synthetic-38 (real17, UL697)"),
    _c("stair_edge", "plan", "a straight flight whose open side is drawn as two lines on the wall layer",
       "the stair; no wall along the flight (a partition beyond it when it runs on)", {"run": (False, True)}, stair_edge,
       {"label:SALON", "wall-face:i1", "dep:inner-wall-thickness", "stair:salon"}, cites="synthetic-25, synthetic-28 (real07)"),
    _c("furniture_arcs", "plan", "a quarter-circle corner shower and a corner cabinet drawn as arcs beside window gaps",
       "no door at the curves", {}, furniture_arcs, {"dep:wall:e3", "dep:inner-wall-thickness", "dep:layer-names"},
       cites="synthetic-26"),
    _c("jamb_stubs", "plan", "inner walls 16 cm thick, door jambs drawn as two stubs side by side and as frame caps",
       "the base flat", {"thickness": (0.16, 0.14)}, jamb_stubs, {"set:inner-wall-thickness", "jamb-style"},
       cites="synthetic-09 (real10, UL301)"),
    _c("dimension_chain", "plan", "exploded dimension chains with tick circles outside and inside the walls",
       "none of it is a wall, a window or a room", {"where": ("both", "outer", "inner")}, dimension_chain, {"layer:OLCU"},
       cites="synthetic-11 (real10, real13)"),
    _c("axis_grid", "plan", "a grid of axis lines with lettered and numbered bubbles",
       "none of it is a wall", {"grid": ("full", "single")}, axis_grid, {"axis:B"}, cites="synthetic-11, synthetic-34"),
    _c("spaced_labels", "plan", "room labels written letter by letter, one TEXT per letter",
       "the rooms carry their words", {"which": ("all", "alternate")}, spaced_labels, cites="synthetic-08 (UL323)"),
    _c("partial_walls", "plan", "the north wall (and the corridor's end) not drawn: the outline is open",
       "the rooms that stay closed, no wall where none is drawn", {"missing": ("north_and_corridor_end", "north")},
       partial_walls, {"wall:e3", "wall:i6"}, cites="synthetic-44 (real26)"),
    _c("title_marks", "project", "plan titles carrying their level mark, with a bracket note after it",
       "the levels as they are (label, elevation); a scale note is no alternative",
       {"mark": ("bracket", "elevation_only", "plain"), "suffix": ("none", "scale")}, title_marks, {"title"},
       cites="synthetic-43 (real14), synthetic-14"),
    _c("copies", "project", "the drawing copied on the sheet: a far repeat, or the whole set of storeys drawn twice",
       "a far repeat is no part of the level (its walls absent); the copies of a storey set are no storeys",
       {"kind": ("far_repeat", "storey_twice"), "gap": (14.0, 22.0)}, copies, {"copies"},
       cites="synthetic-40 (real16), synthetic-43 (real14)"),
    _c("sheet_frame", "project", "the drawings inside a sheet frame of closed rectangles on one layer",
       "no wall, no room from the frame", {"layer": ("glass", "PAFTA", "A-ANNO"), "pitch": (0.2, 0.1), "strip": (True, False)},
       sheet_frame, {"sheet-frame"}, cites="synthetic-44 (real26), synthetic-18"),
    _c("plain_layers", "project", "every layer renamed L1, L2 ...: no layer name says anything",
       "the truth of the named layers", {}, plain_layers, {"layer-names"}, cites="synthetic-31 (real09)"),
)
REGISTRY = {c.name: c for c in CONVENTIONS}
# order of application: what adds to the plan first, what removes walls after it, then the project's
ORDER = tuple(c.name for c in CONVENTIONS)


def _split(token: str) -> tuple:
    """``dep:<what>`` (relies on it), ``set:<what>`` or a plain ``<what>`` (changes it): two conventions that only rely on the
    same thing go together, one that changes it and another that relies on it or changes it too do not."""
    head, _, rest = token.partition(":")
    return (head, rest) if head in ("dep", "set") and rest else ("set", token)


def _shared(a: frozenset, b: frozenset) -> list:
    out = set()
    for x in a:
        for y in b:
            (kx, rx), (ky, ry) = _split(x), _split(y)
            if kx == "dep" and ky == "dep":
                continue
            if rx == ry:
                out.add(rx)
            elif rx.endswith(":*") and ry.startswith(rx[:-1]):
                out.add(ry)
            elif ry.endswith(":*") and rx.startswith(ry[:-1]):
                out.add(rx)
    return sorted(out)


def conflict(a: str, b: str) -> Optional[str]:
    """Why two conventions cannot be drawn together, None when they can (pure)."""
    ca, cb = REGISTRY[a], REGISTRY[b]
    if a == b:
        return "the same convention twice"
    why = ca.excludes.get(b) or cb.excludes.get(a)
    if why:
        return why
    shared = _shared(ca.touches, cb.touches)
    if shared:
        return "; ".join(TOKEN_WHY.get(t, f"both change {t}") for t in shared)
    return None


def compatible(names) -> Optional[str]:
    """The first conflict inside a set of conventions (a reason string), None when all pairs go together."""
    names = list(names)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            why = conflict(a, b)
            if why:
                return f"{a} + {b}: {why}"
    return None


def pairs() -> list:
    """Every pair of conventions that can be drawn together (registry order)."""
    return [(a, b) for i, a in enumerate(ORDER) for b in ORDER[i + 1:] if conflict(a, b) is None]


# --------------------------------------------------------------------------------------------------------------------
# The base plans and the build
# --------------------------------------------------------------------------------------------------------------------

def base_project(base: str, name: str) -> FailureProject:
    """The base project of the matrix: 'house' (the flat), 'stair' (the stair house), 'upper' (the stair house and a first
    floor with a section naming the storeys), 'terrace' (that and a roof terrace plan with its parapet, synthetic-21's)."""
    if base == "house":
        plans, levels, sheet = [base_house()], [dataclasses.replace(GROUND)], []
    elif base == "stair":
        plans, levels, sheet = [stair_house("p0", (10.0, 10.0), "ZEMİN KAT PLANI")], [dataclasses.replace(GROUND)], []
    elif base == "upper":
        g = stair_house("p0", (10.0, 10.0), "ZEMİN KAT PLANI")
        u = stair_house("p1", (30.0, 10.0), "1. KAT PLANI")
        upper_floor(u)
        sheet = FC.section_prims((50.0, 10.0), 12.0, [("ZEMİN KAT", 0.0), ("1. KAT", 3.0)], ("ÇATI", 6.0), "A-A KESİTİ")
        plans = [g, u]
        levels = [TruthLevel("L0", "Zemin Kat", 0.0, 0, "p0"), TruthLevel("L1", "1. Kat", 3.0, 1, "p1")]
    elif base == "terrace":
        p = FP.project_21()
        plans, levels, sheet = p.plans, p.levels, p.sheet_prims
    else:
        raise ValueError(f"unknown base {base!r}: one of {BASES}")
    return FailureProject(name, "fuzz", "UL710", f"base {base}", plans, levels, dict(BRIEF), sheet_prims=list(sheet))


def build(name: str, base: str, chosen: dict) -> FailureProject:
    """The project of a point of the matrix: the base and ``{convention: {axis: value}}`` (axes not given take the
    convention's default), applied in ``ORDER``. A conflicting or unknown set raises ``ValueError``."""
    unknown = sorted(set(chosen) - set(REGISTRY))
    if unknown:
        raise ValueError(f"unknown convention(s): {', '.join(unknown)}")
    bad = [n for n in chosen if base not in REGISTRY[n].bases]
    if bad:
        raise ValueError(f"{', '.join(bad)} cannot be drawn on base {base}")
    why = compatible(chosen)
    if why:
        raise ValueError(f"conventions that cannot be combined: {why}")
    project = base_project(base, name)
    for n in ORDER:
        if n in chosen:
            REGISTRY[n].apply(project, **(chosen[n] or {}))
    parts = [f"{n}({', '.join(f'{k}={v}' for k, v in sorted(dict(REGISTRY[n].defaults(), **(chosen[n] or {})).items()))})"
             for n in ORDER if n in chosen]
    project.summary = f"{base} base + " + (" + ".join(parts) if parts else "nothing")
    project.extra_truth["fuzz"] = {"base": base, "conventions": {n: dict(REGISTRY[n].defaults(), **(chosen[n] or {}))
                                                                 for n in ORDER if n in chosen}}
    return project
