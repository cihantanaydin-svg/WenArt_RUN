"""Round A (4 Dec 2026): layer-free reading by stroke roles (pseudo-layers).

What: ``assign(page, unit_m) -> (page, records)``. Strokes whose layer says nothing of what they draw (layer "0", "",
"-", none (every PDF stroke), or a name with no role by its words and none by its layer's geometry: pen numbers,
L1 ...) get a role from their own geometry, written into a pseudo-layer ``<base>§<role>`` (``0§window``,
``§door``); the reader's layer-role gates (``layer_names.layer_role``, whose word split ends at "§") then read them
as they read a named layer, unedited. The roles:

- ``window``: a bundle of three to five parallel lines of equal extent (``BUNDLE_*``), close across a band a wall's
  thickness wide, closed at both ends by a jamb across the band or by the wall's faces running on (``sr_window``);
- ``wall`` / ``structure``: a pattern hatch shaped like a band (a wall poché: long, touching another band, or a short
  band whose boundary runs on drawn face lines), and the closed outline drawn on its boundary; a small squat one is a column (``sr_poche``). The hatch is filled;
- ``stair``: a run of four or more equal parallel lines at a tread's pitch (``TREAD_*``), long enough or flanked by
  stringers, with its stringers and the box round it (``sr_stair``);
- ``door``: a quarter arc of a door's radius and the straight leaf from its centre to one of its ends (``sr_door``);
- ``sanitary`` / ``furniture``: a closed box no hatch fills, a fixture's size, not part of a wall run, with what it
  holds: a circle, an arc or a box inside makes it sanitary ware (``sr_fixture``).
- round A2 (``generic.stroke_learn``, ``_learned``): a block named for a role gives its strokes that role
  (``sr_block_vote``); a repeated block whose name says nothing gives ``symbol`` (never wall faces,
  ``sr_block_symbol``); the learned verifier of the window, stair and fixture candidates (``sr_verifier``, staged).

Colour is never read (lesson: colour is never a role). Every page is looked at, whatever share of its strokes is silent
(real drawings are mixed: windows and doors on "0" among named walls); a vector PDF page only with ``sr_pdf``. Each motif
group is a Milestone 14 record (kind ``stroke_role``: role, score, margin over its best rival, ``decided_by`` code,
why, members); a group whose margin is below ``MARGIN_MIN`` keeps its layer and is recorded undecided with its rivals.
No geometry is made: walls still come only from the existing room-checked rules.

Named layers keep their reading: the detectors also run on them as an audit (``_audit``): per role, whether the name and
the geometry agree, one ``stroke_role_conflict`` record per conflicting group, and the page's layer trust (agreements over
agreements and conflicts) in the self-check. The staged switch ``sr_name_conflict`` lets a window bundle, a door leaf or
a tread run drawn on a wall layer stay out of the wall face pairs (``face_pair_skip``), nothing else.

The pseudo-layer is internal: ``stroke_role`` is the one accessor (role, role_source "name" or "geometry", the drawing's
own layer); ``public_layers`` writes the drawing's own layer with ``role_source`` into the building and the logs.

Why: the layer-0 bench (every entity on layer "0", 107 buildings) read windows at F1 .41 and stairs at .61 against .82
and .90 with named layers: the window frame lines were paired as wall faces and the window, stair and fixture rules
that read a layer's role had nothing to read (the round-A census). Real drawings put most windows on no window layer.

How: a canonical view in metres (duplicate segments dropped, arcs kept as arcs, nothing merged across joints); segments
bucketed by direction and indexed in a grid of their end points; a per-page time cap (``TIME_CAP_S``): on timeout the
page keeps its layers (logged). Pure apart from the page it returns (a copy whose strokes are new objects where moved).
"""
from __future__ import annotations

import dataclasses
import math
import time
from collections import defaultdict
from typing import Optional

SEP = "§"
TIME_CAP_S = 30.0                # per page: on timeout no stroke is relabelled (logged)
AUDIT_CAP_S = 20.0               # per page: the audit of the named layers (records only) stops here (logged)
MARGIN_MIN = 0.34                # a motif group's margin over its best rival below this: undecided, recorded
RECORD_MEMBERS = 50              # member ids kept per record
DUP_M = 0.001                    # canonical view: a segment repeated within this is one
ANGLE_TOL_DEG = 1.0              # parallel: directions within this
# window bundles
BUNDLE_LEN_M = (0.3, 6.0)
BUNDLE_END_M = 0.05              # equal extents: both ends within this
BUNDLE_SPACING_M = 0.30          # neighbouring lines at most this far apart ...
BUNDLE_BAND_M = (0.04, 0.65)     # ... across a band this wide
BUNDLE_WIDE_SPACING_M = 0.45     # three lines (never a tread run) may lie this far apart ...
BUNDLE_WIDE_BAND_M = 0.90        # ... across a thick wall's band this wide
BUNDLE_MIN, BUNDLE_MAX = 3, 5    # lines in a bundle (more at an even pitch: a hatch comb, undecided)
BUNDLE_EVEN = 2.5                # a comb's lines: largest gap at most this many times the smallest
SAME_OFFSET_M = 0.002            # two lines this close across are one line drawn twice
CAP_TOL_M = 0.03                 # a jamb's ends lie this close to the bundle's end ...
CAP_COVER = 0.8                  # ... and it covers this share of the band
RUN_ON_M = 0.05                  # a wall face running on past the bundle's end at least this far
COMB_HELD = 3                    # a box holding this many parallel lines across its sides holds an exploded hatch
DOOR_END_M = 0.15                # a door swing hinged this near a bundle's end makes it a door's frame
COMB_MIN = 6                     # equal-pitch parallels of this many or more with no jambs: a hatch comb
# tread runs
TREAD_LEN_M = (0.6, 3.0)
TREAD_PITCH_M = (0.18, 0.45)
TREAD_EVEN = 0.2                 # every step within this share of the median step
TREAD_MIN = 4
TREAD_RUN_M = 0.72               # a run this long, or flanked by stringers
STRINGER_OVER_M = 0.5            # a stringer runs at most this far past the run's first and last treads
GRID_CROSS_MIN = 3              # lines crossing the run's inside across its treads: a tile grid, no stair
# door swings
SWING_SWEEP_DEG = (70.0, 110.0)
SWING_R_M = (0.45, 1.2)
LEAF_HINGE_M = 0.03              # the leaf starts this close to the arc's centre ...
LEAF_LEN = 0.1                   # ... is as long as the radius within this share ...
LEAF_END = 0.25                  # ... and ends this many radii from one of the arc's ends
# fixtures and pochés
BOX_MIN_M = 0.3                  # a fixture box's short side at least this ...
BOX_MAX_M = 3.2                  # ... its long side at most this
INSET_M = 0.01                   # a line it holds lies at least this inside its sides
HATCH_SAME_M = 0.02              # a closed outline on a hatch's boundary: bounding boxes within this
COLUMN_MAX_M, COLUMN_ASPECT = 0.8, 2.5
SHOWER_MIN_M = 0.6               # a box with its X this wide or wider is a shower tray (narrower: a column or a shaft)
POCHE_WIDTH_M = 0.65             # 2A/P of a band
POCHE_LONG = 4.0                 # its length at least this many widths, or touching another band
POCHE_FACE_SHARE = 0.7           # or this share of its boundary on drawn face lines
FACE_M = 0.02
TOUCH_M = 0.02
POCHE_FILL = (0.0, 0.0, 0.0)     # the fill a poché hatch takes (wall fill), whatever colour it is drawn in

# round A2: ``symbol``, the strokes of a block definition inserted many times whose name says nothing (never wall faces)
NON_WALL_ROLES = ("window", "glass", "door", "stair", "sanitary", "furniture", "symbol")
ROLE_SWITCH = {"window": "sr_window", "wall": "sr_poche", "structure": "sr_poche", "stair": "sr_stair",
               "door": "sr_door", "sanitary": "sr_fixture", "furniture": "sr_fixture", "symbol": "sr_block_symbol"}
SWITCHES = ("stroke_roles", "sr_window", "sr_poche", "sr_residue_pairs", "sr_stair", "sr_door", "sr_fixture",
            "sr_pdf", "sr_name_conflict",
            # round A2 (4 Dec 2026, ``generic.stroke_learn``): the block vote by name, the repeated unnamed blocks, the
            # learned verifier of the window, stair and fixture candidates (exploded dimensions not built)
            "sr_block_vote", "sr_block_symbol", "sr_verifier")


def pseudo_layer(base: Optional[str], role: str) -> str:
    return f"{base or ''}{SEP}{role}"


def base_layer(name: Optional[str]) -> Optional[str]:
    """The layer a pseudo-layer was made from (``0§window`` -> ``0``, ``§door`` -> None); other names unchanged."""
    if not name or SEP not in name:
        return name
    head = name.split(SEP, 1)[0]
    return head or None


def pseudo_role(name: Optional[str]) -> Optional[str]:
    """The role written into a pseudo-layer, None for any other layer."""
    if not name or SEP not in name:
        return None
    return name.split(SEP, 1)[1] or None


def is_silent(layer: Optional[str]) -> bool:
    """A layer that says nothing of what it draws: generic ("0", "", "-"), none, or a name with neither a role by its
    words nor one its geometry gave (``layer_names``). DEFPOINTS is never plotted: never relabelled."""
    from wenart.ingest.generic import layer_names as LN
    from wenart.ingest.generic import thin_walls as TW

    if layer is None:
        return True
    if SEP in layer:
        return False
    key = str(layer).strip().upper()
    if key == "DEFPOINTS":
        return False
    if key in TW.GENERIC_LAYERS:
        return True
    return LN.name_role(layer) is None and LN.geometry_role(layer) is None


def silent_share(page) -> float:
    strokes = getattr(page, "strokes", None) or []
    if not strokes:
        return 0.0
    return sum(1 for st in strokes if is_silent(st.layer)) / len(strokes)


from wenart.ingest import rule_guards as RG   # noqa: E402 - the switches (asked by their keys, ``rule_guards``)


# ---------------------------------------------------------------------------------------------------- canonical view
class _Timeout(Exception):
    pass


class _View:
    """The page's straight segments in metres (duplicates merged, arcs apart), with a grid index of their end points."""

    def __init__(self, strokes: list, unit: float, silent: list, deadline: float):
        self.unit = unit
        self.deadline = deadline
        self.strokes = strokes
        self.silent = silent
        self.segs: list = []          # (a, b, length, angle mod pi)
        self.owners: list = []        # per seg: [stroke index]
        self.of_stroke: dict = defaultdict(list)   # stroke index -> seg indices
        seen: dict = {}
        q = DUP_M
        for i, st in enumerate(strokes):
            if st.arc is not None or st.kind in ("circle", "curve", "arc"):
                continue
            pts = [(p[0] * unit, p[1] * unit) for p in st.pts]
            if st.closed and len(pts) > 2 and pts[0] != pts[-1]:
                pts = pts + [pts[0]]
            for a, b in zip(pts, pts[1:]):
                if math.dist(a, b) < 0.005:
                    continue
                ka = (round(a[0] / q), round(a[1] / q))
                kb = (round(b[0] / q), round(b[1] / q))
                key = (ka, kb) if ka <= kb else (kb, ka)
                j = seen.get(key)
                if j is None:
                    j = len(self.segs)
                    seen[key] = j
                    L = math.dist(a, b)
                    self.segs.append((a, b, L, math.atan2(b[1] - a[1], b[0] - a[0]) % math.pi))
                    self.owners.append([])
                self.owners[j].append(i)
                self.of_stroke[i].append(j)
        self.cell = 0.25
        self._arcs = None
        self.grid: dict = defaultdict(list)
        for j, (a, b, _L, _t) in enumerate(self.segs):
            for p in (a, b):
                self.grid[(int(math.floor(p[0] / self.cell)), int(math.floor(p[1] / self.cell)))].append(j)

    def arcs_near(self, p, reach: float) -> list:
        """Strokes with an arc whose centre lies within ``reach`` of ``p`` (metres)."""
        if self._arcs is None:
            self._arcs = defaultdict(list)
            for i, st in enumerate(self.strokes):
                if st.arc is not None:
                    c = (st.arc["center"][0] * self.unit, st.arc["center"][1] * self.unit)
                    self._arcs[(int(math.floor(c[0] / self.cell)), int(math.floor(c[1] / self.cell)))].append((i, c))
        k = int(math.ceil(reach / self.cell))
        cx, cy = int(math.floor(p[0] / self.cell)), int(math.floor(p[1] / self.cell))
        return [i for dx in range(-k, k + 1) for dy in range(-k, k + 1)
                for i, c in self._arcs.get((cx + dx, cy + dy), ()) if math.dist(c, p) <= reach]

    def tick(self) -> None:
        if time.monotonic() > self.deadline:
            raise _Timeout()

    def near(self, p, reach: float) -> set:
        k = int(math.ceil(reach / self.cell))
        cx, cy = int(math.floor(p[0] / self.cell)), int(math.floor(p[1] / self.cell))
        out = set()
        for dx in range(-k, k + 1):
            for dy in range(-k, k + 1):
                out.update(self.grid.get((cx + dx, cy + dy), ()))
        return out

    def silent_seg(self, j: int) -> bool:
        return any(self.silent[i] for i in self.owners[j])

    def open_seg(self, j: int) -> bool:
        """A segment of an open stroke (a line or an open polyline): never an edge of a box or a hatch."""
        return any(not self.strokes[i].closed and "#" not in str(self.strokes[i].id) for i in self.owners[j])

    def material_edge(self, j: int) -> bool:
        """A segment on a hatch's boundary (filled material's edge: a wall piece's jamb or face)."""
        return any("#" in str(self.strokes[i].id) for i in self.owners[j])


def _direction_groups(view: _View, idx: list) -> list:
    """``[(u, n, [seg index])]``: segments within ``ANGLE_TOL_DEG`` of each other's direction (chained, the wrap at 180
    degrees joined)."""
    if not idx:
        return []
    tol = math.radians(ANGLE_TOL_DEG)
    order = sorted(idx, key=lambda j: view.segs[j][3])
    groups = [[order[0]]]
    for j in order[1:]:
        if view.segs[j][3] - view.segs[groups[-1][-1]][3] <= tol:
            groups[-1].append(j)
        else:
            groups.append([j])
    if len(groups) > 1 and view.segs[groups[0][0]][3] + math.pi - view.segs[groups[-1][-1]][3] <= tol:
        groups[0] = groups.pop() + groups[0]
    out = []
    for g in groups:
        # the group's direction: the longest member's
        a, b, _L, _t = view.segs[max(g, key=lambda j: view.segs[j][2])]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        out.append((u, (-u[1], u[0]), g))
    return out


def _rows(view: _View, u, n, g: list) -> list:
    """``[(s0, s1, off, j)]`` of a direction group."""
    rows = []
    for j in g:
        a, b, _L, _t = view.segs[j]
        s0 = a[0] * u[0] + a[1] * u[1]
        s1 = b[0] * u[0] + b[1] * u[1]
        off = ((a[0] + b[0]) * n[0] + (a[1] + b[1]) * n[1]) / 2.0
        rows.append((min(s0, s1), max(s0, s1), off, j))
    return rows


def _equal_extent_groups(rows: list, tol: float) -> list:
    """Rows whose two ends agree within ``tol`` of the group's first row (bucketed)."""
    groups: list = []
    index: dict = {}
    for r in sorted(rows, key=lambda r: (r[0], r[1], r[2])):
        k0, k1 = round(r[0] / tol), round(r[1] / tol)
        g = None
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                c = index.get((k0 + a, k1 + b))
                if c is not None and abs(c[0][0] - r[0]) <= tol and abs(c[0][1] - r[1]) <= tol:
                    g = c
                    break
            if g is not None:
                break
        if g is None:
            g = [r]
            groups.append(g)
            index[(k0, k1)] = g
        else:
            g.append(r)
    return groups


def _collapse(rows: list) -> list:
    """Rows sorted across, one per distinct offset (``SAME_OFFSET_M``): ``[(off, [rows])]``."""
    out: list = []
    for r in sorted(rows, key=lambda r: r[2]):
        if out and r[2] - out[-1][0] <= SAME_OFFSET_M:
            out[-1][1].append(r)
        else:
            out.append((r[2], [r]))
    return out


def _tread_run_lines(lines: list) -> set:
    """``id``s of the lines (``[(off, rows)]`` sorted across) in runs of more than ``BUNDLE_MAX`` lines at an even
    pitch within ``TREAD_PITCH_M`` (a flight's treads, which a window bundle can never be)."""
    out: set = set()
    i = 0
    while i < len(lines) - 1:
        step = lines[i + 1][0] - lines[i][0]
        if not (TREAD_PITCH_M[0] <= step <= TREAD_PITCH_M[1]):
            i += 1
            continue
        j = i + 1
        while j + 1 < len(lines) and abs((lines[j + 1][0] - lines[j][0]) - step) <= TREAD_EVEN * step:
            j += 1
        if j - i + 1 > BUNDLE_MAX:
            out.update(id(ln) for ln in lines[i:j + 1])
        i = j
    return out


def _door_at_ends(view: _View, u, n, s0: float, s1: float, o0: float, o1: float) -> bool:
    """A door swing (an arc of a door's size) hinged at either end of the band: the lines are a door's frame or
    threshold, never a window."""
    for sv in (s0, s1):
        mid = (u[0] * sv + n[0] * (o0 + o1) / 2.0, u[1] * sv + n[1] * (o0 + o1) / 2.0)
        for i in view.arcs_near(mid, (o1 - o0) / 2.0 + DOOR_END_M):
            arc = view.strokes[i].arc
            r = float(arc["radius"]) * view.unit
            if SWING_SWEEP_DEG[0] <= _sweep(arc) <= SWING_SWEEP_DEG[1] and SWING_R_M[0] <= r <= SWING_R_M[1]:
                return True
    return False


def _chains(lines: list, spacing: float) -> list:
    """Runs of neighbouring lines (``[(off, rows)]`` sorted across) at most ``spacing`` apart."""
    chains: list = []
    for ln in lines:
        if chains and ln[0] - chains[-1][-1][0] <= spacing + 1e-6:
            chains[-1].append(ln)
        else:
            chains.append([ln])
    return chains


# ---------------------------------------------------------------------------------------------------- the motifs
def _end_closed(view: _View, u, n, sv: float, o0: float, o1: float, members: set, outward: float) -> Optional[str]:
    """How the bundle's end at ``sv`` is closed: ``jamb`` (a line across the band within ``CAP_TOL_M`` of the end,
    covering ``CAP_COVER`` of it), ``faces`` (both outer lines' wall faces run on past the end), else None."""
    band = o1 - o0
    mid = (u[0] * sv + n[0] * (o0 + o1) / 2.0, u[1] * sv + n[1] * (o0 + o1) / 2.0)
    run_on = {0: False, 1: False}
    jamb = jamb_material = False
    for j in view.near(mid, band / 2.0 + 0.1):
        if j in members:
            continue
        a, b, L, _t = view.segs[j]
        sa, sb = a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]
        oa, ob = a[0] * n[0] + a[1] * n[1], b[0] * n[0] + b[1] * n[1]
        along = abs((b[0] - a[0]) * u[0] + (b[1] - a[1]) * u[1]) / L
        if along < math.sin(math.radians(10.0)):          # across the band
            if abs(sa - sv) <= CAP_TOL_M and abs(sb - sv) <= CAP_TOL_M:
                lo, hi = min(oa, ob), max(oa, ob)
                if min(hi, o1) - max(lo, o0) >= CAP_COVER * band:
                    jamb = True
                    jamb_material = jamb_material or view.material_edge(j)
        elif along > math.cos(math.radians(ANGLE_TOL_DEG)):   # along: a face running on
            for k, o in ((0, o0), (1, o1)):
                if abs(oa - o) <= 0.01 and abs(ob - o) <= 0.01:
                    near_end = min(sa, sb) if outward > 0 else max(sa, sb)
                    far_end = max(sa, sb) if outward > 0 else min(sa, sb)
                    if abs(near_end - sv) <= CAP_TOL_M and (far_end - sv) * outward >= RUN_ON_M:
                        run_on[k] = True
    faces = run_on[0] and run_on[1] or jamb_material      # a jamb on filled material: the wall's own edge
    return ("jamb+faces" if faces else "jamb") if jamb else ("faces" if faces else None)


def windows(view: _View, cand: list) -> tuple[dict, list]:
    """``({seg: "window"}, records)``: the window bundles among the silent segments ``cand``."""
    roles: dict = {}
    records: list = []
    idx = [j for j in cand if BUNDLE_LEN_M[0] <= view.segs[j][2] <= BUNDLE_LEN_M[1] and view.open_seg(j)]
    for u, n, g in _direction_groups(view, idx):
        view.tick()
        if len(g) < BUNDLE_MIN:
            continue
        for same in _equal_extent_groups(_rows(view, u, n, g), BUNDLE_END_M):
            if len(same) < BUNDLE_MIN:
                continue
            lines = _collapse(same)
            # a run of more lines at a tread's even pitch than a window can hold is a stair's: never a window
            run_ids = _tread_run_lines(lines)
            if run_ids:
                lines = [ln for ln in lines if id(ln) not in run_ids]
                if len(lines) < BUNDLE_MIN:
                    continue
            # chains of neighbours within the spacing; the lines left out, three at most ``BUNDLE_WIDE_SPACING_M``
            # apart (a thick wall's window: three lines can never be a tread run)
            chains = _chains(lines, BUNDLE_SPACING_M)
            left = [ln for ch in chains if len(ch) < BUNDLE_MIN for ln in ch]
            chains = [ch for ch in chains if len(ch) >= BUNDLE_MIN] + \
                [ch for ch in _chains(left, BUNDLE_WIDE_SPACING_M) if len(ch) == BUNDLE_MIN]
            for ch in chains:
                if len(ch) < BUNDLE_MIN:
                    continue
                offs = [x[0] for x in ch]
                band = offs[-1] - offs[0]
                gaps = [b - a for a, b in zip(offs, offs[1:])]
                members = {r[3] for x in ch for r in x[1]}
                s0 = sum(r[0] for x in ch for r in x[1]) / sum(len(x[1]) for x in ch)
                s1 = sum(r[1] for x in ch for r in x[1]) / sum(len(x[1]) for x in ch)
                even = min(gaps) > SAME_OFFSET_M and max(gaps) <= BUNDLE_EVEN * min(gaps)
                ends = [_end_closed(view, u, n, s0, offs[0], offs[-1], members, -1.0),
                        _end_closed(view, u, n, s1, offs[0], offs[-1], members, 1.0)]
                closed = sum(e is not None for e in ends)
                comb = len(ch) >= COMB_MIN and even
                # evenness is not asked (a frame and its glass lines are spaced unevenly): the jambs decide
                # a thick wall's window: up to ``BUNDLE_MAX`` lines across ``BUNDLE_WIDE_BAND_M`` when the wall's faces
                # run on past both ends (a flight's treads end at stringers, never on collinear faces)
                faces_both = all(e is not None and "faces" in e for e in ends)
                fits = len(ch) <= BUNDLE_MAX and BUNDLE_BAND_M[0] <= band <= (
                    BUNDLE_BAND_M[1] if max(gaps) <= BUNDLE_SPACING_M and not faces_both else BUNDLE_WIDE_BAND_M)
                # score: the share of the window's tests passed; rivals: a hatch comb, a tread run, plain lines
                score = (int(fits) + closed) / 3.0
                rivals = {"comb": 1.0 if comb else 0.0,
                          "tread": 1.0 if (len(ch) >= TREAD_MIN and TREAD_PITCH_M[0] <= min(gaps) and
                                           TREAD_LEN_M[0] <= s1 - s0 <= TREAD_LEN_M[1] and closed < 2) else 0.0,
                          "lines": 1.0 - score}
                margin = score - max(rivals.values())
                rec = _record("window", score, margin, members, view,
                              f"{len(ch)} parallel lines {s1 - s0:.2f} m long across a {band:.2f} m band, ends "
                              f"{'/'.join(e or 'open' for e in ends)}", rivals)
                # the wall runs on past both ends (its faces, or a filled wall's edge at the jamb): a window sits in
                # a wall; a pier between two openings, a door's frame or threshold, a flight's treads do not
                walled_in = all(e is not None and "faces" in e for e in ends) and \
                    not _door_at_ends(view, u, n, s0, s1, offs[0], offs[-1])
                if not walled_in:
                    rivals["pier_or_frame"] = 1.0
                    margin = score - max(rivals.values())
                    rec["margin"] = round(float(margin), 3)
                    rec["rivals"] = {k: round(float(v), 3) for k, v in rivals.items()}
                if fits and closed == 2 and walled_in and not comb and margin >= MARGIN_MIN:
                    for j in members:
                        roles[j] = "window"
                else:
                    rec["role"] = None
                    rec["undecided"] = "window"
                    if not (fits or comb) and closed == 0:
                        continue                     # plain parallel lines: no motif, not recorded
                records.append(rec)
    return roles, records


def treads(view: _View, cand: list, taken: dict) -> tuple[dict, list]:
    """``({seg: "stair"}, records)``: tread runs (with their stringers) among the silent segments not taken."""
    roles: dict = {}
    records: list = []
    idx = [j for j in cand if j not in taken and TREAD_LEN_M[0] <= view.segs[j][2] <= TREAD_LEN_M[1]
           and view.open_seg(j)]
    for u, n, g in _direction_groups(view, idx):
        view.tick()
        if len(g) < TREAD_MIN:
            continue
        for same in _equal_extent_groups(_rows(view, u, n, g), BUNDLE_END_M):
            if len(same) < TREAD_MIN:
                continue
            lines = _collapse(same)
            chains = [[lines[0]]]
            for ln in lines[1:]:
                if ln[0] - chains[-1][-1][0] <= TREAD_PITCH_M[1] * 1.05:
                    chains[-1].append(ln)
                else:
                    chains.append([ln])
            for ch in chains:
                if len(ch) < TREAD_MIN:
                    continue
                offs = [x[0] for x in ch]
                steps = sorted(b - a for a, b in zip(offs, offs[1:]))
                med = steps[len(steps) // 2]
                if not (TREAD_PITCH_M[0] <= med <= TREAD_PITCH_M[1]) or \
                        any(abs(s - med) > TREAD_EVEN * med for s in steps):
                    continue
                members = {r[3] for x in ch for r in x[1]}
                s0 = min(r[0] for x in ch for r in x[1])
                s1 = max(r[1] for x in ch for r in x[1])
                run = offs[-1] - offs[0]
                stringers, crossing = set(), 0
                centre = (u[0] * (s0 + s1) / 2 + n[0] * (offs[0] + offs[-1]) / 2,
                          u[1] * (s0 + s1) / 2 + n[1] * (offs[0] + offs[-1]) / 2)
                for j in view.near(centre, max(run, s1 - s0) / 2.0 + 0.3):
                    if j in members:
                        continue
                    a, b, L, _t = view.segs[j]
                    across = abs((b[0] - a[0]) * n[0] + (b[1] - a[1]) * n[1]) / L
                    if across < math.cos(math.radians(5.0)):
                        continue
                    sa, sb = a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]
                    oa, ob = sorted((a[0] * n[0] + a[1] * n[1], b[0] * n[0] + b[1] * n[1]))
                    cover = min(ob, offs[-1]) - max(oa, offs[0])
                    if cover < 0.6 * run:
                        continue
                    sm = (sa + sb) / 2.0
                    if abs(sm - s0) <= 0.05 or abs(sm - s1) <= 0.05:
                        # a stringer stays within the run (a wall's face running on past it is the wall's)
                        if oa >= offs[0] - STRINGER_OVER_M and ob <= offs[-1] + STRINGER_OVER_M:
                            stringers.add(j)
                    elif s0 + 0.05 < sm < s1 - 0.05:
                        crossing += 1
                grid = crossing >= GRID_CROSS_MIN
                # the outer lines running on as a wall's faces past both ends: a thick wall's window, never treads
                walled = all(e is not None and "faces" in e for e in
                             (_end_closed(view, u, n, s0, offs[0], offs[-1], members, -1.0),
                              _end_closed(view, u, n, s1, offs[0], offs[-1], members, 1.0)))
                grid = grid or walled
                long_enough = run >= TREAD_RUN_M or len(stringers) >= 1
                score = (1.0 + int(long_enough) + int(not grid)) / 3.0
                rivals = {"tile_grid": 1.0 if grid and not walled else 0.0, "window": 1.0 if walled else 0.0,
                          "lines": 1.0 - score}
                margin = score - max(rivals.values())
                rec = _record("stair", score, margin, members | stringers, view,
                              f"{len(ch)} treads {s1 - s0:.2f} m wide at a {med:.2f} m pitch, run {run:.2f} m, "
                              f"{len(stringers)} stringer(s), {crossing} line(s) across", rivals)
                if long_enough and not grid and margin >= MARGIN_MIN:
                    for j in members | {j for j in stringers if view.silent_seg(j)}:
                        roles[j] = "stair"
                else:
                    rec["role"] = None
                    rec["undecided"] = "stair"
                records.append(rec)
    return roles, records


def _swing_size(arc: dict, unit: float) -> bool:
    """An arc of a door's or a casement's swing (``SWING_SWEEP_DEG``, ``SWING_R_M``)."""
    r = float(arc["radius"]) * unit
    return SWING_SWEEP_DEG[0] <= _sweep(arc) <= SWING_SWEEP_DEG[1] and SWING_R_M[0] <= r <= SWING_R_M[1]


def _sweep(arc: dict) -> float:
    s = (float(arc.get("end_deg", 0.0)) - float(arc.get("start_deg", 0.0))) % 360.0
    return 360.0 if s == 0.0 else s


def doors(view: _View, unit: float, taken: dict) -> tuple[dict, dict, list]:
    """``({stroke index: "door"}, {seg: "door"}, records)``: door swings (a quarter arc of a door's radius) on silent
    strokes and the straight leaf from the arc's centre to one of its ends."""
    st_roles: dict = {}
    seg_roles: dict = {}
    records: list = []
    for i, st in enumerate(view.strokes):
        arc = st.arc
        if arc is None or not view.silent[i]:
            continue
        r = float(arc["radius"]) * unit
        sw = _sweep(arc)
        if not (SWING_SWEEP_DEG[0] <= sw <= SWING_SWEEP_DEG[1] and SWING_R_M[0] <= r <= SWING_R_M[1]):
            continue
        view.tick()
        c = (arc["center"][0] * unit, arc["center"][1] * unit)
        ends = [(c[0] + r * math.cos(math.radians(float(arc[k]))), c[1] + r * math.sin(math.radians(float(arc[k]))))
                for k in ("start_deg", "end_deg")]
        leaves = set()
        for j in view.near(c, LEAF_HINGE_M + 0.01):
            if j in taken:
                continue
            a, b, L, _t = view.segs[j]
            if abs(L - r) > LEAF_LEN * r:
                continue
            for p, q in ((a, b), (b, a)):
                if math.dist(p, c) <= LEAF_HINGE_M and min(math.dist(q, e) for e in ends) <= LEAF_END * r:
                    leaves.add(j)
        if not leaves:
            continue                                   # a door's arc needs its leaf (a casement's or a chair's arc has none)
        st_roles[i] = "door"
        members = {j for j in leaves if view.silent_seg(j)}
        for j in members:
            seg_roles[j] = "door"
        rec = _record("door", 1.0, 1.0, members, view, f"a {sw:.0f}-degree swing of radius {r:.2f} m with "
                      f"{len(leaves)} leaf line(s)", {"arc_only": 0.0})
        rec["members"] = [st.id] + rec["members"][:RECORD_MEMBERS - 1]
        rec["n"] += 1
        rec["_idx"] = [i] + [k for k in rec["_idx"] if k != i]
        records.append(rec)
    return st_roles, seg_roles, records


def _box(view: _View, i: int) -> Optional[tuple]:
    """``(x0, y0, x1, y1, short, long)`` of a closed four-sided outline (a rectangle within 2 degrees), metres."""
    st = view.strokes[i]
    pts = [(p[0] * view.unit, p[1] * view.unit) for p in st.pts]
    if len(pts) > 1 and math.dist(pts[0], pts[-1]) < 1e-6:
        pts = pts[:-1]
    if not (st.closed or (len(st.pts) > 3 and math.dist(st.pts[0], st.pts[-1]) * view.unit < 0.002)):
        return None
    clean = []
    for p in pts:
        if not clean or math.dist(p, clean[-1]) > 0.002:
            clean.append(p)
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 0.002:
        clean.pop()
    if len(clean) != 4:
        return None
    sides = [math.dist(clean[k], clean[(k + 1) % 4]) for k in range(4)]
    if min(sides) < 1e-6:
        return None
    for k in range(4):
        a, b, c = clean[k - 1], clean[k], clean[(k + 1) % 4]
        v1 = (a[0] - b[0], a[1] - b[1])
        v2 = (c[0] - b[0], c[1] - b[1])
        cos = abs(v1[0] * v2[0] + v1[1] * v2[1]) / (math.hypot(*v1) * math.hypot(*v2))
        if cos > math.sin(math.radians(2.0)):
            return None
    xs, ys = [p[0] for p in clean], [p[1] for p in clean]
    short, long_ = min(sides[0], sides[1]), max(sides[0], sides[1])
    return (min(xs), min(ys), max(xs), max(ys), short, long_, clean)


def _poly(view: _View, i: int):
    from shapely.geometry import Polygon
    st = view.strokes[i]
    pts = [(p[0] * view.unit, p[1] * view.unit) for p in st.pts]
    if len(pts) < 3:
        return None
    try:
        poly = Polygon(pts)
        if not poly.is_valid:
            poly = poly.buffer(0)
    except Exception:  # noqa: BLE001 - a degenerate path: no poché
        return None
    return None if poly.is_empty or poly.area <= 0 else poly


def poches(view: _View, hatch_idx: list, outline_idx: list) -> tuple[dict, list]:
    """``({stroke index: "wall" | "structure"}, records)``: pattern hatches (no fill) on silent layers that are wall
    fill (a band, or a boundary on drawn face lines), and the closed outlines drawn on their boundary."""
    from shapely.strtree import STRtree

    roles: dict = {}
    records: list = []
    polys = {}
    for i in hatch_idx:
        p = _poly(view, i)
        if p is not None:
            polys[i] = p
    if not polys:
        return roles, records
    keys = list(polys)
    tree = STRtree([polys[i] for i in keys])
    bands = {}
    for i in keys:
        view.tick()
        p = polys[i]
        width = 2.0 * p.area / p.length if p.length > 0 else 0.0
        x0, y0, x1, y1 = p.bounds
        long_side = max(x1 - x0, y1 - y0)
        bands[i] = (width, long_side, width <= POCHE_WIDTH_M)
    for i in keys:
        view.tick()
        p = polys[i]
        width, long_side, is_band = bands[i]
        touching = False
        if is_band and long_side < POCHE_LONG * width:
            for k in tree.query(p.buffer(TOUCH_M)):
                o = keys[int(k)]
                if o != i and bands[o][2] and polys[o].distance(p) <= TOUCH_M:
                    touching = True
                    break
        band_ok = is_band and (long_side >= POCHE_LONG * width or touching)
        # the face test only completes a band (a room's floor hatch runs on the walls' faces too)
        face = _face_share(view, i, p) if is_band and not band_ok else None
        ok = band_ok or (face is not None and face >= POCHE_FACE_SHARE)
        x0, y0, x1, y1 = p.bounds
        sx, sy = x1 - x0, y1 - y0
        column = max(sx, sy) <= COLUMN_MAX_M and max(sx, sy) <= COLUMN_ASPECT * max(1e-9, min(sx, sy))
        role = "structure" if column else "wall"
        score = 1.0 if ok else (0.5 if is_band else 0.0)
        rivals = {"floor_or_symbol_hatch": 0.0 if ok else 1.0}
        rec = _record(role, score, score - max(rivals.values()), set(), view,
                      f"a pattern hatch {width:.2f} m wide (2A/P), {long_side:.2f} m long"
                      + (", touching another band" if touching else "")
                      + (f", {face:.0%} of its boundary on face lines" if face is not None else ""), rivals)
        rec["members"] = [view.strokes[i].id]
        rec["n"] = 1
        rec["_idx"] = [i]
        if ok:
            roles[i] = role
            records.append(rec)
    if roles:
        boxes = []
        for i, role in roles.items():
            boxes.append((polys[i].bounds, role))
        btree = STRtree([_bbox_geom(b) for b, _r in boxes])
        for i in outline_idx:
            st = view.strokes[i]
            x0, y0, x1, y1 = st.bbox()
            bb = (x0 * view.unit, y0 * view.unit, x1 * view.unit, y1 * view.unit)
            for k in btree.query(_bbox_geom(bb).buffer(HATCH_SAME_M)):
                hb, role = boxes[int(k)]
                if all(abs(hb[m] - bb[m]) <= HATCH_SAME_M for m in range(4)):
                    roles[i] = role
                    break
    return roles, records


def _bbox_geom(b):
    from shapely.geometry import box
    return box(b[0], b[1], max(b[2], b[0] + 1e-9), max(b[3], b[1] + 1e-9))


def _face_share(view: _View, i: int, poly) -> float:
    """The share of a hatch's boundary that runs within ``FACE_M`` of drawn straight segments of other strokes."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union

    ring = poly.exterior if hasattr(poly, "exterior") else None
    if ring is None:
        return 0.0
    near = set()
    x0, y0, x1, y1 = poly.bounds
    for x in (x0, (x0 + x1) / 2, x1):
        for y in (y0, (y0 + y1) / 2, y1):
            near |= view.near((x, y), max(x1 - x0, y1 - y0) / 2 + 0.3)
    lines = [LineString([view.segs[j][0], view.segs[j][1]]) for j in near if i not in view.owners[j]]
    if not lines:
        return 0.0
    cover = unary_union(lines).buffer(FACE_M)
    return ring.intersection(cover).length / ring.length if ring.length > 0 else 0.0


def fixtures(view: _View, closed_idx: list, hatch_boxes: list, taken_st: dict, stair_segs: set,
             lined: frozenset = frozenset()) -> tuple[dict, list]:
    """``({stroke index: role}, records)``: closed boxes no hatch fills, a fixture's size, not part of a wall run:
    sanitary ware when it holds a circle, an arc or another box, else furniture; a box round a tread run is the stair's;
    the strokes inside a fixture box take its role."""
    from shapely.geometry import Point, Polygon
    from shapely.strtree import STRtree

    roles: dict = {}
    records: list = []
    hb_tree = STRtree([_bbox_geom(b) for b in hatch_boxes]) if hatch_boxes else None
    boxes = {}
    for i in closed_idx:
        if i in taken_st:
            continue
        b = _box(view, i)
        if b is None or b[4] < BOX_MIN_M or b[5] > BOX_MAX_M:
            continue
        boxes[i] = b
    if not boxes:
        return roles, records
    # every stroke's bounding box in metres, for "what the box holds"
    bbs = []
    for k, st in enumerate(view.strokes):
        x0, y0, x1, y1 = st.bbox()
        bbs.append((x0 * view.unit, y0 * view.unit, x1 * view.unit, y1 * view.unit))
    tree = STRtree([_bbox_geom(b) for b in bbs])
    for i, (x0, y0, x1, y1, short, long_, pts) in boxes.items():
        view.tick()
        bb = (x0, y0, x1, y1)
        if hb_tree is not None and any(all(abs(hatch_boxes[int(k)][m] - bb[m]) <= HATCH_SAME_M for m in range(4))
                                       for k in hb_tree.query(_bbox_geom(bb).buffer(HATCH_SAME_M))):
            continue                                   # a hatch's outline: wall fill, never a fixture
        inside, holds_round, holds_box, holds_swing = [], False, False, False
        on_side: set = set()
        # what the box holds: strokes inside the box itself (a turned box's bounding box holds more)
        shape = Polygon(pts)
        grown = shape.buffer(0.005, join_style=2)
        for k in tree.query(_bbox_geom(bb)):
            k = int(k)
            if k == i or not view.silent[k]:
                continue
            b2 = bbs[k]
            if not (b2[0] >= x0 - 0.005 and b2[1] >= y0 - 0.005 and b2[2] <= x1 + 0.005 and b2[3] <= y1 + 0.005):
                continue
            st = view.strokes[k]
            spts = [(p[0] * view.unit, p[1] * view.unit) for p in st.pts]
            if not all(grown.contains(Point(q)) for q in spts):
                continue
            if st.arc is None and not st.closed and st.kind in ("line", "polyline") and \
                    all(shape.exterior.distance(Point(q)) <= INSET_M for q in _with_mids(spts)):
                on_side.add(k)                         # a line along the box's side (a wall face it stands against)
            inside.append(k)
            if st.arc is not None and _swing_size(st.arc, view.unit):
                holds_swing = True                     # a door's or a casement's swing: a leaf's box, no fixture
            elif st.arc is not None or st.kind in ("circle", "curve", "arc"):
                holds_round = True
            elif st.closed and len(st.pts) >= 4 and Polygon(spts).area < shape.area - 0.01 * shape.length:
                holds_box = True
        if holds_swing or any("#" in str(view.strokes[k].id) and view.strokes[k].closed for k in inside) or \
                _holds_comb(view, inside, pts):
            continue                                   # a box round a hatch (or its exploded lines): filled material
        holds_tread = any(j in stair_segs for k in inside for j in view.of_stroke.get(k, ())) or \
            _spanning_steps(view, inside, pts)
        wall_run = _wall_run(view, i, pts)
        # a column's or a shaft's box: column-sized, empty or holding only its diagonals (an X) under a shower tray's
        # size (``SHOWER_MIN_M``: a shower tray is drawn as a box with its X)
        cross = bool(inside) and _only_diagonals(view, inside, pts)
        column_like = long_ <= COLUMN_MAX_M and long_ <= COLUMN_ASPECT * short and \
            (not inside or (cross and short < SHOWER_MIN_M))
        holds_box = holds_box or (cross and short >= SHOWER_MIN_M)
        if holds_tread:
            role = "stair"
        elif holds_round or holds_box:
            role = "sanitary"
        else:
            role = "furniture"
        blocked = (wall_run or column_like) and role != "stair"
        score = 1.0 if not blocked else 0.0
        rivals = {"wall_run": 1.0 if wall_run else 0.0, "column": 1.0 if column_like else 0.0}
        rec = _record(role, score, score - max(rivals.values()), set(), view,
                      f"a closed {short:.2f} x {long_:.2f} m box holding {len(inside)} stroke(s)"
                      + (" (a circle or arc)" if holds_round else "") + (" (a box)" if holds_box else "")
                      + (" (treads)" if holds_tread else ""), rivals)
        rec["members"] = [view.strokes[i].id] + [view.strokes[k].id for k in inside][:RECORD_MEMBERS - 1]
        rec["n"] = 1 + len(inside)
        rec["_idx"] = [i] + [k for k in inside if k != i]
        if blocked:
            rec["role"] = None
            rec["undecided"] = role
            records.append(rec)
            continue
        roles[i] = role
        for k in inside:
            if k not in taken_st and k not in roles and (role == "stair" or (k not in lined and k not in on_side)):
                roles[k] = role
        records.append(rec)
    return roles, records


def _with_mids(pts: list) -> list:
    """The points of a polyline and the middle of each of its pieces."""
    return list(pts) + [((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0) for a, b in zip(pts, pts[1:])]


def _only_diagonals(view: _View, inside: list, pts: list) -> bool:
    """Everything the box holds is straight lines from one of its corners to the opposite one (a column's or a
    shaft's X)."""
    for k in inside:
        segs = view.of_stroke.get(k, ())
        if not segs:
            return False
        for j in segs:
            a, b, _L, _t = view.segs[j]
            ok = False
            for c in range(2):
                p, q = pts[c], pts[c + 2]
                if (math.dist(a, p) <= 0.02 and math.dist(b, q) <= 0.02) or \
                        (math.dist(a, q) <= 0.02 and math.dist(b, p) <= 0.02):
                    ok = True
            if not ok:
                return False
    return True


def _holds_comb(view: _View, inside: list, pts: list) -> bool:
    """``COMB_HELD`` or more parallel lines inside the box at an angle to its sides (more than 10 degrees): a hatch
    exploded into its pattern lines (filled material, never a fixture or a stair)."""
    a, b = pts[0], pts[1]
    side = math.atan2(b[1] - a[1], b[0] - a[0]) % (math.pi / 2.0)
    by_dir: dict = defaultdict(int)
    for k in inside:
        for j in view.of_stroke.get(k, ()):
            t = view.segs[j][3] % (math.pi / 2.0)
            off = min(abs(t - side), math.pi / 2.0 - abs(t - side))
            if off > math.radians(10.0):
                by_dir[round(math.degrees(view.segs[j][3]))] += 1
    return any(n >= COMB_HELD for n in by_dir.values())


def _spanning_steps(view: _View, inside: list, pts: list) -> bool:
    """Two or more lines inside the box spanning it side to side, parallel to one side at a tread's even pitch
    (``TREAD_PITCH_M``): a short flight's treads in its box (fewer than a tread run needs)."""
    for k0 in range(2):
        a, b = pts[k0], pts[k0 + 1]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-u[1], u[0])
        offs = []
        for k in inside:
            for j in view.of_stroke.get(k, ()):
                p, q, Lj, _t = view.segs[j]
                if Lj < 0.9 * L or abs((q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1]) < 0.995 * Lj:
                    continue
                offs.append(((p[0] + q[0]) / 2 - a[0]) * n[0] + ((p[1] + q[1]) / 2 - a[1]) * n[1])
        offs = sorted(set(round(o, 3) for o in offs))
        steps = [y - x for x, y in zip(offs, offs[1:])]
        if len(offs) >= 2 and steps and all(TREAD_PITCH_M[0] <= st <= TREAD_PITCH_M[1] for st in steps) and \
                max(steps) - min(steps) <= TREAD_EVEN * min(steps):
            return True
    return False


def _wall_run(view: _View, i: int, pts: list) -> bool:
    """Two opposite sides of the box each touched by an outside line running away from it (a wall's faces running
    into a column or a closet set in a wall run)."""
    own = set(view.of_stroke.get(i, ()))
    touched = []
    for k in range(4):
        a, b = pts[k], pts[(k + 1) % 4]
        L = math.dist(a, b)
        u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        n = (-u[1], u[0])
        hit = False
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        for j in view.near(mid, L / 2 + 0.05):
            if j in own:
                continue
            p, q, Lj, _t = view.segs[j]
            if Lj < 0.1:
                continue
            for e, f in ((p, q), (q, p)):
                s = (e[0] - a[0]) * u[0] + (e[1] - a[1]) * u[1]
                o = (e[0] - a[0]) * n[0] + (e[1] - a[1]) * n[1]
                if -0.01 <= s <= L + 0.01 and abs(o) <= TOUCH_M:
                    # the other end lies away from the box, across the side
                    of = (f[0] - a[0]) * n[0] + (f[1] - a[1]) * n[1]
                    cx = sum(x for x, _ in pts) / 4.0
                    cy = sum(y for _, y in pts) / 4.0
                    oc = (cx - a[0]) * n[0] + (cy - a[1]) * n[1]
                    if of * oc < 0 and abs(of) >= 0.1 and abs((f[0] - e[0]) * u[0] + (f[1] - e[1]) * u[1]) < 0.2 * Lj:
                        hit = True
                        break
            if hit:
                break
        touched.append(hit)
    return (touched[0] and touched[2]) or (touched[1] and touched[3])


def _record(role, score, margin, members, view: _View, why: str, rivals: dict) -> dict:
    ids = []
    for j in sorted(members):
        for i in view.owners[j]:
            sid = view.strokes[i].id
            if sid not in ids:
                ids.append(sid)
    # round A2: ``_idx``, every member's stroke index (the verifier's group; dropped before the records leave the pass)
    return {"kind": "stroke_role", "role": role, "score": round(float(score), 3), "margin": round(float(margin), 3),
            "decided_by": "code", "rule": f"sr_{role}", "rule_answer": role, "final_answer": role, "why": why,
            "rivals": {k: round(float(v), 3) for k, v in rivals.items()}, "n": len(ids),
            "members": ids[:RECORD_MEMBERS], "_idx": sorted({i for j in members for i in view.owners[j]})}


# ---------------------------------------------------------------------------------------------------- the pass
def _detect(view: _View, strokes: list, mask: list, unit: float, audit: bool = False, page=None
            ) -> tuple[dict, dict, list]:
    """``(stroke roles, poché roles, records)`` of the strokes ``mask`` selects (the detectors in order: windows,
    treads, doors, pochés, fixtures; each behind its switch, all of them for the ``audit`` of the named layers, which
    changes no reading). Raises ``_Timeout`` past the view's deadline."""
    view.silent = mask
    records: list = []
    cand = [j for j in range(len(view.segs)) if view.silent_seg(j)]
    seg_roles: dict = {}
    st_roles: dict = {}
    if audit or RG.active("sr_window"):
        r, rec = windows(view, cand)
        seg_roles.update(r)
        records += rec
    stair_segs: set = set()
    if audit or RG.active("sr_stair"):
        r, rec = treads(view, cand, seg_roles)
        seg_roles.update(r)
        stair_segs = {j for j, v in r.items() if v == "stair"}
        records += rec
    if audit or RG.active("sr_door"):
        sr, gr, rec = doors(view, float(unit), seg_roles)
        st_roles.update(sr)
        for j, v in gr.items():
            seg_roles.setdefault(j, v)
        records += rec
    hatch_idx = [i for i, st in enumerate(strokes) if mask[i] and "#" in str(st.id) and st.closed and st.fill is None]
    outline_idx = [i for i, st in enumerate(strokes) if mask[i] and "#" not in str(st.id) and len(st.pts) >= 3
                   and (st.closed or st.pts[0] == st.pts[-1]) and st.arc is None]
    poche_roles: dict = {}
    if audit or RG.active("sr_poche"):
        poche_roles, rec = poches(view, hatch_idx, outline_idx)
        records += rec
    if audit or RG.active("sr_fixture"):
        hboxes = []
        for i in hatch_idx:
            x0, y0, x1, y1 = strokes[i].bbox()
            hboxes.append((x0 * unit, y0 * unit, x1 * unit, y1 * unit))
        taken = dict(poche_roles)
        taken.update(st_roles)
        # a window's or a stair's lines inside a sanitary or furniture box keep their own role (a stair's box takes
        # its lines, the treads a window bundle took among them too)
        lined = {i for i, segs in view.of_stroke.items() if segs and all(seg_roles.get(j) for j in segs)}
        fr, rec = fixtures(view, outline_idx, hboxes, taken, stair_segs, lined)
        for i, v in fr.items():
            st_roles.setdefault(i, v)
        records += rec
    # a stroke takes a segment role when every one of its segments has it
    for i, segs in view.of_stroke.items():
        if i in st_roles or i in poche_roles or not mask[i]:
            continue
        got = {seg_roles.get(j) for j in segs}
        if len(got) == 1 and None not in got:
            st_roles[i] = got.pop()
    if not audit:
        _learned(view, strokes, mask, page, st_roles, poche_roles, records)
    return {i: r for i, r in st_roles.items() if mask[i]}, poche_roles, records


def _learned(view: _View, strokes: list, mask: list, page, st_roles: dict, poche_roles: dict, records: list) -> None:
    """Round A2 (``generic.stroke_learn``), in place: the learned verifier's window, stair and fixture candidates
    (``sr_verifier``, the roles its model has ON), then the block vote: a block named for a role gives its strokes that
    role over any motif's (``sr_block_vote``); a repeated unnamed block's strokes without a role are symbols
    (``sr_block_symbol``)."""
    vote, sym, ver = RG.active("sr_block_vote"), RG.active("sr_block_symbol"), RG.active("sr_verifier")
    if not (vote or sym or ver):
        return
    from wenart.ingest.generic import stroke_learn as SL

    if ver:
        model = SL.model()
        on = set((model or {}).get("on") or ())
        if on:
            ctx = SL.PageContext(view, page)
            # the candidates of every detector (the staged ones too), decided by the model alone
            _r, _p, cands = _detect(view, strokes, mask, view.unit, audit=True)
            for c in SL.motif_candidates(cands) + SL.extra_candidates(view, ctx, mask, cands):
                if c["role"] not in on or c["role"] == "door":
                    continue
                view.tick()
                ok, score, margin = SL.verdict(model, c["role"], SL.group_features(ctx, c["idx"], c["role"],
                                                                                  c.get("rec"), c["source"]))
                if not ok:
                    continue
                for i in c["idx"]:
                    if mask[i] and i not in poche_roles:
                        st_roles.setdefault(i, c["role"])
                rec = _record(c["role"], score, margin, set(), view, (c.get("rec") or {}).get("why")
                              or f"a {c.get('gen') or c['source']} candidate", {})
                rec.update(decided_by="ranker", rule="sr_verifier", members=[strokes[i].id for i in c["idx"]][
                    :RECORD_MEMBERS], n=len(c["idx"]), _idx=list(c["idx"]))
                records.append(rec)
    if vote or sym:
        index = SL.BlockIndex(strokes, view)
        for c in SL.block_candidates(view, index, mask):
            role = c["role"]
            if (role == SL.SYMBOL and not sym) or (role != SL.SYMBOL and not vote):
                continue
            view.tick()
            if c.get("skipped"):
                # fix round (review of 4 Dec 2026): a block larger than its object is no vote (logged, undecided)
                rec = _record(None, 0.0, 0.0, set(), view, c["why"], {"room_or_building_part": 1.0})
                rec.update(rule="sr_block_vote", undecided=role, decided_by="code",
                           members=[strokes[i].id for i in c["idx"]][:RECORD_MEMBERS], n=len(c["idx"]))
                records.append(rec)
                continue
            n = 0
            for i in c["idx"]:
                if not mask[i] or i in poche_roles:
                    continue
                if role == SL.SYMBOL:
                    if i in st_roles:
                        continue                 # a motif inside a repeated block keeps its role
                if st_roles.get(i) == "door" and role != "door":
                    continue                     # fix round: a swing with its leaf stays a door (a toilet block's or
                                                 # a French window block's door), a hard rule
                st_roles[i] = role
                n += 1
            if not n:
                continue
            rec = _record(role, 1.0, 1.0, set(), view, c["why"], {})
            rec.update(rule="sr_block_symbol" if role == SL.SYMBOL else "sr_block_vote",
                       members=[strokes[i].id for i in c["idx"]][:RECORD_MEMBERS], n=len(c["idx"]),
                       _idx=list(c["idx"]))
            records.append(rec)


# the name roles a geometric role agrees with (a layer named for joinery or furnishing covers both of its kinds)
AGREES = {"window": {"window", "glass", "sill"}, "door": {"door"}, "stair": {"stair"},
          "sanitary": {"sanitary", "furniture"}, "furniture": {"furniture", "sanitary"},
          "wall": {"wall", "plaster", "structure", "hatch"}, "structure": {"structure", "wall", "plaster", "hatch"}}
CONFLICT_RECORDS = 200           # conflict records kept per page (every one is counted)
FACE_SKIP_ROLES = ("window", "door", "stair")    # ``sr_name_conflict``: on a wall layer these never make wall faces


def _audit(view: _View, strokes: list, named: list, unit: float, info: dict) -> list:
    """Round A audit of the named layers: the detectors run on the strokes whose layer name gives a role, their reading
    unchanged; per role, how often the name and the geometry agree or conflict (``info["audit"]``, the page's layer
    trust: agreements over both), one ``stroke_role_conflict`` record per conflicting motif group, and, with the staged
    switch ``sr_name_conflict``, the strokes of a wall layer whose geometry is a window, a door or a stair, which the
    face-pair step then skips (``info["face_pair_skip"]``)."""
    from wenart.ingest.generic import layer_names as LN

    roles, poche, recs = _detect(view, strokes, named, unit, audit=True)
    roles.update(poche)
    agree: dict = defaultdict(int)
    conflict: dict = defaultdict(lambda: defaultdict(int))
    named_total: dict = defaultdict(int)
    named_found: dict = defaultdict(int)
    skip = []
    for i, ok in enumerate(named):
        if not ok:
            continue
        names = LN.layer_roles(strokes[i].layer)
        for r in names & {"window", "door", "stair", "sanitary", "furniture"}:
            named_total[r] += 1
            if roles.get(i) in AGREES and r in AGREES[roles[i]]:
                named_found[r] += 1
    member_role: dict = {}
    for i, g in roles.items():
        names = LN.layer_roles(strokes[i].layer)
        if names & AGREES.get(g, set()):
            agree[g] += 1
        else:
            for nr in sorted(names) or ["none"]:
                conflict[g][nr] += 1
            member_role[strokes[i].id] = (g, sorted(names))
            if g in FACE_SKIP_ROLES and names & {"wall", "plaster", "structure"}:
                skip.append(strokes[i].id)
    out = []
    for rec in recs:
        if rec.get("role") is None:
            continue
        hits = [m for m in rec.get("members") or [] if m in member_role]
        if not hits:
            continue
        g, names = member_role[hits[0]]
        out.append(dict(rec, kind="stroke_role_conflict", name_roles=names, geometry_role=g,
                        rule="sr_name_conflict", rule_answer=g, final_answer=names[0] if names else None,
                        why=rec.get("why", "") + f"; drawn on a layer named for {', '.join(names) or 'nothing'}",
                        members=hits[:RECORD_MEMBERS], n=len(hits)))
    total_agree = sum(agree.values())
    total_conflict = sum(n for d in conflict.values() for n in d.values())
    info["audit"] = {"agree": dict(agree), "conflict": {g: dict(d) for g, d in conflict.items()},
                     "named_total": dict(named_total), "named_found": dict(named_found),
                     "layer_trust": round(total_agree / (total_agree + total_conflict), 4)
                     if total_agree + total_conflict else None}
    if skip and RG.active("sr_name_conflict"):
        info["face_pair_skip"] = sorted(skip)
    return out[:CONFLICT_RECORDS]


def assign(page, unit_m: Optional[float] = None):
    """``(page, records)``: the page with its silent strokes' roles written into pseudo-layers (a copy; the input page
    is not changed), and the records (module docstring). Off (the page returned as it is, no records) when the master
    switch ``stroke_roles`` is off, the page is a raster or a vector PDF without ``sr_pdf``, or it has no stroke.
    Every page is looked at (no share of silent strokes is asked): its silent strokes get roles, its named strokes are
    audited (``_audit``: the name against the geometry, records only)."""
    from wenart.ingest.generic import layer_names as LN

    records: list = []
    if page is None or not RG.active("stroke_roles") or not getattr(page, "strokes", None):
        return page, records
    kind = str(getattr(page, "source_kind", "") or "")
    if kind.startswith("raster") or getattr(page, "wall_mask", None) is not None:
        return page, records
    if kind == "cad_pdf" and not RG.active("sr_pdf"):
        return page, records
    strokes = page.strokes
    silent = [is_silent(st.layer) for st in strokes]
    named = [not s and st.layer is not None and str(st.layer).strip().upper() != "DEFPOINTS"
             and SEP not in str(st.layer) and bool(LN.layer_roles(st.layer)) for s, st in zip(silent, strokes)]
    share = sum(silent) / len(strokes)
    info = {"kind": "stroke_role_page", "silent_share": round(share, 4), "strokes": len(strokes), "roles": {}}
    unit = unit_m or getattr(page, "units_to_m", None) or _swing_unit(strokes)
    if not unit:
        info["abstained"] = "no unit"
        return _with(page, [info]), [info]
    t0 = time.monotonic()
    view = _View(strokes, float(unit), silent, t0 + TIME_CAP_S)
    st_roles: dict = {}
    if any(silent):
        try:
            st_roles, poche_roles, rec = _detect(view, strokes, silent, float(unit), page=page)
            st_roles.update(poche_roles)
            records += rec
        except _Timeout:
            info["abstained"] = f"time cap {TIME_CAP_S:.0f} s"
            st_roles, records = {}, []
    if any(named):
        view.deadline = time.monotonic() + AUDIT_CAP_S
        try:
            records += _audit(view, strokes, named, float(unit), info)
        except _Timeout:
            info["audit_abstained"] = f"time cap {AUDIT_CAP_S:.0f} s"
    info["seconds"] = round(time.monotonic() - t0, 3)
    records = [{k: v for k, v in r.items() if k != "_idx"} for r in records]
    if not st_roles:
        return _with(page, [info] + records), [info] + records
    new = list(strokes)
    counts: dict = defaultdict(int)
    for i, role in st_roles.items():
        st = strokes[i]
        if not silent[i]:
            continue
        repl = {"layer": pseudo_layer(st.layer, role)}
        if role in ("wall", "structure") and "#" in str(st.id) and st.fill is None:
            repl["fill"] = POCHE_FILL         # a fixed fill: the stroke's colour is never read (colour is no role)
        new[i] = dataclasses.replace(st, **repl)
        counts[role] += 1
    info["roles"] = dict(sorted(counts.items()))
    hints = tuple(sorted({st.layer for st in new if st.layer and _wall_hint(st.layer)}))
    out = dataclasses.replace(page, strokes=new, wall_hint_layers=hints, warnings=list(page.warnings),
                              stroke_roles=[info] + records)
    out.warnings.append(f"stroke roles (round A): {share:.0%} of the page's strokes on layers that say nothing; "
                        + ", ".join(f"{n} {r}" for r, n in sorted(counts.items()))
                        + " stroke(s) given a role by their geometry (role_source geometry)")
    return out, [info] + records


def stroke_role(stroke_or_layer) -> tuple:
    """The one accessor of a stroke's role: ``(role, role_source, source_layer)``, ``role_source`` "geometry" for a
    role the stroke-role pass gave (the pseudo-layer is internal), "name" for a role the layer's name gives, "layer
    geometry" for the role ``layer_geometry`` gave a whole layer of a drawing whose names say nothing, None without a
    role; ``source_layer`` the drawing's own layer."""
    from wenart.ingest.generic import layer_names as LN

    layer = getattr(stroke_or_layer, "layer", stroke_or_layer)
    if layer and SEP in str(layer):
        return pseudo_role(layer), "geometry", base_layer(layer)
    if LN.name_role(layer):
        return LN.name_role(layer), "name", layer
    geo = LN.geometry_role(layer)
    return (geo, "layer geometry", layer) if geo else (None, None, layer)


def public_layers(obj) -> int:
    """Every ``layer`` of a JSON-like structure (the building, the decision records) written as the drawing's own layer,
    with ``role_source`` "geometry" and ``geometry_role`` where the stroke-role pass gave the role (in place; the
    pseudo-layer encoding never leaves the reader). Returns how many were rewritten."""
    n = 0
    stack = [obj]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            lay = x.get("layer")
            if isinstance(lay, str) and SEP in lay:
                role, source, base = stroke_role(lay)
                x["layer"] = base
                x["role_source"] = source
                x["geometry_role"] = role
                n += 1
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(v for v in x if isinstance(v, (dict, list)))
    return n


def public_page(page):
    """The page with every stroke on its drawing's own layer (for the source inventory); the page itself when no
    stroke has a pseudo-layer."""
    if page is None or not any(st.layer and SEP in st.layer for st in page.strokes):
        return page
    return dataclasses.replace(page, strokes=[dataclasses.replace(st, layer=base_layer(st.layer))
                                              if st.layer and SEP in st.layer else st for st in page.strokes])


def face_pair_skip(page) -> set:
    """The named strokes the face-pair step leaves out (``sr_name_conflict``: a window, a door or a stair by its geometry
    on a wall layer)."""
    info = page_summary(getattr(page, "stroke_roles", None)) or {}
    return set(info.get("face_pair_skip") or ())


def _with(page, records: list):
    """A copy of the page carrying the records (its strokes unchanged)."""
    return dataclasses.replace(page, strokes=list(page.strokes), warnings=list(page.warnings), stroke_roles=records)


def _swing_unit(strokes) -> Optional[float]:
    """Metres per unit from the silent door swings (``layer_geometry``: their median radius is a door's), None with
    fewer than three swings."""
    from wenart.ingest.generic import layer_geometry as LG

    arcs, segs = [], []
    for st in strokes:
        if st.arc is not None:
            arcs.append((st.arc, st))
        else:
            segs.extend(LG._segments(st))
    radii = LG.swings(arcs, segs)
    return LG.DOOR_RADIUS_M / LG.statistics_median(radii) if len(radii) >= LG.SWING_MIN else None


def read_like_reading(page):
    """A page re-read by the self-check or the audit with the reading's pseudo-layers (the same pass, the same
    switches), so that they never contradict the reading; None stays None."""
    if page is None:
        return None
    return assign(page, getattr(page, "units_to_m", None))[0]


def _wall_hint(layer: str) -> bool:
    from wenart.ingest import dxf_generic
    return dxf_generic.is_wall_hint_layer(layer)


def residue_wall_layers(page) -> set:
    """The silent layers (upper case) of a page whose pochés the pass made wall fill (``0§wall`` -> ``0``): their
    strokes left without a role are the plain-line drafting of the walls (``sr_residue_pairs``, ``thin_walls``)."""
    out = set()
    for st in getattr(page, "strokes", None) or []:
        if pseudo_role(st.layer) in ("wall", "structure"):
            out.add(str(base_layer(st.layer) or "").upper())
    return out


def page_summary(records: list) -> Optional[dict]:
    """The page line of the records (silent share, roles, abstention), None when the pass did not look at the page."""
    for r in records or []:
        if r.get("kind") == "stroke_role_page":
            return r
    return None
