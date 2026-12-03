"""A storey that reuses another storey's plan is checked against the section (27 Nov 2026, audit fix round 5b, rule R22).

What: ``apply(build)`` runs at the end of the reading (``wenart.ingest.pipeline.run_project``). A copied storey is one the
documents do not draw: the typical plan stands for it (``typical.inferred`` of the sheets' levels, the ground floor of
``ground_from_typical``, the storeys ``storeys.inferred`` counts). For each, the section the heights were read from
(``heights.section_evidence``, ``wenart.sheets.section_evidence``) is compared with the same section at a drawn storey of
the same plan:

1. a double-height space: a stretch of at least ``GAP_MIN_M`` where the copy's floor slab is not drawn but the drawn
   storey's is, and the slab above the copy is drawn (a space closed above, not the sky): the rooms of the copy the cut
   line crosses there (at least ``ROOM_INSIDE_SHARE`` of their chord on the cut inside the stretch) are not built:
   their floor becomes a void of the slab under the copy (kind ``void``, the room below gets the double height: the build
   cuts the ceiling under it and guards the free edges), their furniture and fixed equipment go, and so do the openings
   on their walls (a door would open onto the drop, a window onto the hall);
2. a stair of the copy that the cut line crosses, where the section draws no stair in the copy's storey
   (``STAIR_EMPTY_SHARE`` of the strokes the drawn storeys draw there, at least ``STAIR_STROKES_MIN`` of them), is not
   built (``build: false``): its drawn flights start on a higher floor.

Everything is logged (warnings, a listed conflict per storey, ``level_inference.typical_checks``, every removal with
the section crop as its evidence). It acts only where the section clearly says so: a known cut line (its place and the
way it is seen), the section's two ends on the copied and drawn storeys' own facades at each half of the cut (within
``END_TOL_M``), bands at the two storeys' floors, no floor drawn at another height over the stretch (a split level or a
sunken floor is no double height). Otherwise it records why it did not check. A stretch holding anything a correction of
the user asserts present on that storey (``user_assertions``) is left whole as it is, with what stands in it, and listed
as a conflict naming the correction (28 Nov 2026, fix-up SECTIONS-4/-5/-6).

Why: real10 (finding F02): its ground floor reuses the typical plan; section A-A draws the +2.50 slab stopping at the core
landing, a double-height entrance hall south of it up to the +5.50 slab, and the escape stair starting on +5.50; the
model built the escape stair from the ground floor, a slab over the hall, a 2.55 m facade window and two kitchen windows.

How: pure geometry (shapely) on the building JSON and the section evidence; no AI.
"""
from __future__ import annotations

from typing import Optional

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from wenart.ingest import structure_type as ST  # noqa: E402  (G3 second fix round, S3: the structure type)

GAP_MIN_M = 2.0              # a missing slab stretch shorter than this is a stair well, a duct or a drawing gap
SLAB_PIECE_MIN_M = 0.6       # a line piece shorter than this on a band's line is a lintel, an edge or a canopy, no slab
ROOM_INSIDE_SHARE = 0.7      # a room is over the double-height space when this share of its chord on the cut is inside
ABOVE_COVER_SHARE = 0.8      # the slab above the copy covers this share of the stretch (a space closed above)
BAND_Z_TOL_M = 0.20          # a band is a storey's floor when its top lies this close to the storey's floor
WIDTH_TOL_M = 1.5            # the section's width and the building's extent at the cut agree within this (or 10 %)
OPENING_REACH_M = 0.40       # an opening this close to a dropped room's outline is one of its walls'
SHARED_WALL_REACH_M = 0.10   # a window's wall whose band, this much wider than the wall, reaches a room that stays
STAIR_STROKES_MIN = 8        # the drawn storeys draw at least this many strokes where the stair is cut ...
STAIR_EMPTY_SHARE = 0.2      # ... and the copy's storey at most this share of them: no stair drawn there
RULE = "typical_vs_section"
# 28 Nov 2026 (round 5b fix-up, SECTIONS-4): the check acts (``ACT``), but a double-height stretch holding anything a
# correction of the user asserts present on that storey is left as it is, listed as a conflict naming the correction
# (``user_assertions``; never a partial removal that leaves a stair in a removed room)
ACT = True
END_TOL_M = 0.30             # SECTIONS-5: each end of the section lies this close to the storey's facade at its half
NEAR_FLOOR_SHARE = 0.5       # SECTIONS-6: a floor drawn at another height over this share of a stretch: no double height
# 28 Nov 2026 (round 5b2, ROOFSEC2-4: an opening the user asserted 0.35 m off the room face was removed): the veto
# reaches at least as far as the removal does (``OPENING_REACH_M``, and a little more)
ASSERT_REACH_M = OPENING_REACH_M + 0.05   # a correction's place or element this close to a stretch's rooms vetoes it
# 30 Nov 2026 (round 5c-B, B1; the user on real10 C0035: "Upper floors only (L1-L6 keep the stair room and its door; on
# the ground floor the section wins ...)"; C0021 still asserts the facade window on the stair room's wall there): a
# correction asserting only windows on a stretch's walls keeps those windows and does not hold the stretch; one that
# asserts a room, a stair, a door, a passage or a piece there holds it whole (as before)
WINDOW_KINDS = ("window",)
PLACE_ON_ELEMENT_M = 0.05    # a record's place this close to one of its elements' centres names that element
KEPT_WINDOW_M = 0.30         # an opening of the reading this close to a kept window's asserted centre is that window


def _union(spans: list) -> list:
    out: list = []
    for a, b in sorted((float(a), float(b)) for a, b in spans if b > a):
        if out and a <= out[-1][1] + 1e-9:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def gaps(band: dict, width: float) -> list:
    """The stretches of ``[0, width]`` neither line of ``band`` covers (pure)."""
    cov = [c for c in _union(list(band.get("cover_top") or []) + list(band.get("cover_bottom") or []))
           if c[1] - c[0] >= SLAB_PIECE_MIN_M]
    out, at = [], 0.0
    for a, b in cov:
        if a > at:
            out.append([at, min(a, width)])
        at = max(at, b)
    if at < width:
        out.append([at, width])
    return [[a, b] for a, b in out if b > a]


def minus(spans: list, cut: list) -> list:
    """``spans`` without ``cut`` (pure; both lists of [a, b])."""
    out = [list(s) for s in spans]
    for c0, c1 in cut:
        nxt = []
        for a, b in out:
            if c1 <= a or c0 >= b:
                nxt.append([a, b])
                continue
            if c0 > a:
                nxt.append([a, c0])
            if c1 < b:
                nxt.append([c1, b])
        out = nxt
    return out


def covered_share(band: dict, a: float, b: float) -> float:
    cov = _union(list(band.get("cover_top") or []) + list(band.get("cover_bottom") or []))
    hit = sum(max(0.0, min(b, y) - max(a, x)) for x, y in cov)
    return hit / (b - a) if b > a else 0.0


def copied_levels(sheets: dict) -> dict:
    """``{copy level id: drawn level id of the same plan}`` (pure): the storeys no plan draws and the nearest drawn storey
    (above first) the same plan stands for."""
    levels = sheets.get("levels") or []
    order = {lv["id"]: lv.get("order") for lv in levels}
    out = {}
    for lv in levels:
        typ = lv.get("typical") or {}
        group = list(typ.get("levels") or typ.get("ids") or [])
        inferred = set(typ.get("inferred") or [])
        drawn = [x for x in group if x not in inferred]
        for c in inferred:
            if c in order and drawn:
                out[c] = min(drawn, key=lambda d: (abs((order.get(d) or 0) - (order.get(c) or 0)),
                                                   (order.get(d) or 0) < (order.get(c) or 0)))
    for rec in (sheets.get("storeys") or {}).get("inferred") or []:
        c = rec.get("level_id")
        region = rec.get("copy_of_region")
        if not c or c in out:
            continue
        drawn = [lv["id"] for lv in levels if lv.get("base_region") == region and lv["id"] != c
                 and c not in set((lv.get("typical") or {}).get("inferred") or [])]
        if drawn:
            out[c] = min(drawn, key=lambda d: abs((order.get(d) or 0) - (order.get(c) or 0)))
    return out


def _poly(points) -> Optional[Polygon]:
    if not points or len(points) < 3:
        return None
    p = Polygon(points)
    p = p if p.is_valid else p.buffer(0)
    return p if not p.is_empty and p.area > 0 else None


def _outline_extent(b: dict, axis: str, across: float, level_ids: Optional[list] = None) -> Optional[tuple]:
    """The extent along ``axis`` on the line ``across`` of the outlines of ``level_ids`` (every level's when None), or
    None."""
    from wenart.levels import model as LMO
    polys = []
    for lv in b.get("levels") or []:
        if level_ids is not None and lv["id"] not in level_ids:
            continue
        p = _poly(LMO.level_outline(b, lv["id"]))
        if p is not None:
            polys.append(p)
    if not polys:
        return None
    u = unary_union(polys)
    big = 1e4
    line = LineString([(across, -big), (across, big)]) if axis == "y" else LineString([(-big, across), (big, across)])
    hit = u.intersection(line)
    if hit.is_empty:
        return None
    k = 1 if axis == "y" else 0
    vals = [c[k] for c in getattr(hit, "coords", [])] if hit.geom_type == "LineString" else \
        [c[k] for g in getattr(hit, "geoms", []) for c in getattr(g, "coords", [])]
    return (min(vals), max(vals)) if vals else None


def _band_at(ev: dict, z: float) -> Optional[dict]:
    best = min(ev.get("bands") or [], key=lambda bd: abs(float(bd["z"]) - z), default=None)
    return best if best is not None and abs(float(best["z"]) - z) <= BAND_Z_TOL_M else None


def _storey_at(ev: dict, z: float) -> Optional[dict]:
    best = min(ev.get("storeys") or [], key=lambda st: abs(float(st["z_floor"]) - z), default=None)
    return best if best is not None and abs(float(best["z_floor"]) - z) <= BAND_Z_TOL_M else None


class Frame:
    """Section s (metres from its left outer wall) <-> the building axis along the cut (centre-anchored, flipped)."""

    def __init__(self, axis: str, flipped: bool, width: float, extent: tuple, ends: Optional[list], at: float,
                 src: Optional[dict] = None):
        self.axis, self.flipped, self.width = axis, bool(flipped), float(width)
        self.u_c = (extent[0] + extent[1]) / 2.0
        self.ends, self.at = ends, float(at)
        self.src = src or {}

    def crop(self, s0: float, s1: float, z0: float, z1: float, y_floor: Optional[float], z_floor: float) -> Optional[list]:
        """The box of the section drawing (source units) over the stretch ``s0``-``s1`` and the heights ``z0``-``z1``:
        the crop a change cites as its evidence, or None without the section's own frame."""
        x0, m = self.src.get("x0_src"), self.src.get("mpu")
        if x0 is None or not m or y_floor is None:
            return None
        return [round(x0 + s0 / m, 6), round(y_floor + (z0 - z_floor) / m, 6), round(x0 + s1 / m, 6),
                round(y_floor + (z1 - z_floor) / m, 6)]

    def u(self, s: float) -> float:
        d = float(s) - self.width / 2.0
        return self.u_c - d if self.flipped else self.u_c + d

    def s(self, u: float) -> float:
        d = float(u) - self.u_c
        return self.width / 2.0 - d if self.flipped else self.width / 2.0 + d

    def across(self, u: float) -> float:
        """The cut's place across the axis at ``u`` (a jogged cut: the place of its mark on that side)."""
        if not self.ends:
            return self.at
        return min(self.ends, key=lambda e: abs(float(e[0]) - u))[1]

    def line(self, u0: float, u1: float) -> LineString:
        x = self.across((u0 + u1) / 2.0)
        return LineString([(x, u0), (x, u1)]) if self.axis == "y" else LineString([(u0, x), (u1, x)])


def frame_of(b: dict, ev: dict, shift: tuple, level_ids: Optional[list] = None) -> tuple[Optional[Frame], str]:
    """The section's frame in the building (``Frame``) and a note, or (None, why not). 28 Nov 2026 (round 5b fix-up,
    SECTIONS-5: the frame was centred on every level's outline, so a longer basement or roof ring moved the stretch onto
    the wrong rooms): anchored on the outline of ``level_ids`` (the drawn storey and its copy) at each half of the cut
    (a jogged cut: each end at its own mark's place); refused when either end of the section lies more than
    ``END_TOL_M`` from that storey's facade."""
    cut = ev.get("cut") or {}
    if cut.get("axis") not in ("x", "y") or cut.get("at") is None or cut.get("flipped") is None:
        return None, "no cut line with a known way of seeing it on the plans"
    k = 0 if cut["axis"] == "y" else 1                       # the across coordinate's index
    at = float(cut["at"]) - float(shift[k])
    ends = None
    if cut.get("ends"):
        ends = sorted([[float(e[0]) - float(shift[1 - k]), float(e[1]) - float(shift[k])] for e in cut["ends"]])
    lo_at, hi_at = (ends[0][1], ends[-1][1]) if ends else (at, at)
    ext_lo = _outline_extent(b, cut["axis"], lo_at, level_ids)
    ext_hi = _outline_extent(b, cut["axis"], hi_at, level_ids)
    if ext_lo is None or ext_hi is None:
        return None, f"the cut line at {at:.2f} m crosses no outline of {', '.join(level_ids or ['the levels'])}"
    ext = (ext_lo[0], ext_hi[1])
    width = float(ev.get("s_width") or 0.0)
    length = ext[1] - ext[0]
    off = abs(length - width) / 2.0
    if off > END_TOL_M:
        return None, (f"the section is {width:.2f} m wide, the storey {length:.2f} m along the cut at its halves: each "
                      f"end of the section lies {off:.2f} m from the facade (over {END_TOL_M:.2f} m): the section's "
                      f"stretches cannot be placed")
    src = {k2: ev.get(k2) for k2 in ("x0_src", "x1_src", "mpu", "file", "region_id")}
    return Frame(cut["axis"], cut["flipped"], width, ext, ends, at, src), (
        f"cut along {cut['axis']} at {at:.2f} m" + (" (jogged)" if ends else "") + f", seen "
        f"{'flipped' if cut['flipped'] else 'as drawn'}; section {width:.2f} m, the storey {length:.2f} m at the cut's "
        f"halves (each end {off:.2f} m off)")


def user_assertions(project: Optional[str], level_id: str, path=None) -> list:
    """28 Nov 2026 (round 5b fix-up, SECTIONS-4): what the user's corrections (``results/reading_corrections.jsonl``,
    accepted, not a brief input) assert present on ``level_id`` of ``project``: ``[{"id", "points": [(x, y)],
    "polygons": [[...]]}]`` (their place and the places and outlines of the elements they add or retype), read only."""
    import json
    from pathlib import Path
    if not project:
        return []
    path = Path(path) if path is not None else Path(__file__).resolve().parents[2] / "results" / \
        "reading_corrections.jsonl"
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []
    out = []
    for r in rows:
        if r.get("project") != project or r.get("status") != "accepted" or r.get("truth_role") == "brief_input":
            continue
        # 30 Nov 2026 (round 5c-B, B1; the user on C0035: "Upper floors only"): a record whose storey scope the user
        # narrowed (``storeys``) asserts nothing on another storey
        scope = r.get("storeys")
        if isinstance(scope, list) and scope and level_id not in scope:
            continue
        ta = r.get("truth_action") or {}
        els = [e for e in ta.get("elements") or [] if isinstance(e, dict) and e.get("op") != "remove"
               and not e.get("scope_off") and (e.get("level") or r.get("level")) == level_id]
        pts, polys, items = [], [], []
        for e in els:
            if e.get("center"):
                pts.append((float(e["center"][0]), float(e["center"][1])))
                items.append({"kind": str(e.get("kind") or r.get("element_kind") or ""), "point": pts[-1]})
            if len(e.get("polygon") or []) >= 3:
                polys.append(e["polygon"])
                items.append({"kind": str(e.get("kind") or r.get("element_kind") or ""), "polygon": e["polygon"]})
        if r.get("level") == level_id and isinstance(r.get("place"), dict) and r["place"].get("x") is not None:
            p = (float(r["place"]["x"]), float(r["place"]["y"]))
            pts.append(p)
            # the record's place names the element it stands on (within ``PLACE_ON_ELEMENT_M``), else its own kind
            on = next((it["kind"] for it in items if it.get("point") is not None
                       and Point(it["point"]).distance(Point(p)) <= PLACE_ON_ELEMENT_M), None)
            items.append({"kind": on or str(r.get("element_kind") or ""), "point": p})
        if pts or polys:
            out.append({"id": r.get("id"), "points": pts, "polygons": polys, "items": items,
                        "words": str(r.get("user_words") or "")[:120]})
    return out


def _hits(a: dict, area, grown) -> list:
    """The items of assertion ``a`` that stand on ``area`` (a point within ``ASSERT_REACH_M``, an outline touching it);
    an assertion without items (an older caller's) counts each point and outline as an item of no kind."""
    items = a.get("items")
    if items is None:
        items = [{"kind": "", "point": p} for p in a.get("points") or []] + \
            [{"kind": "", "polygon": pg} for pg in a.get("polygons") or []]
    out = []
    for it in items:
        if it.get("point") is not None and grown.contains(Point(it["point"])):
            out.append(it)
        elif it.get("polygon") is not None and (q := _poly(it["polygon"])) is not None and q.intersects(area):
            out.append(it)
    return out


def _vetoed(assertions: list, area) -> list:
    """The ids of the corrections whose points or outlines stand on ``area`` (within ``ASSERT_REACH_M``) and hold it
    whole: anything but a window (30 Nov 2026, round 5c-B, B1: a correction that asserts only windows on the stretch's
    walls keeps those windows, ``_kept_windows``; the section removes the rest)."""
    if area is None or area.is_empty:
        return []
    grown = area.buffer(ASSERT_REACH_M)
    hit = []
    for a in assertions:
        on = _hits(a, area, grown)
        if any(it.get("kind") not in WINDOW_KINDS for it in on):
            hit.append(a["id"])
    return hit


def _kept_windows(assertions: list, area) -> dict:
    """``{correction id: [(x, y), ...]}``: the windows a correction asserts on the walls of ``area`` when it asserts
    nothing else there (30 Nov 2026, round 5c-B, B1: real10 C0021's machine-placed facade window o_L0_001 on the wall of
    the stair room the section removes on L0). A window over a double-height space still lights it: the window and its
    wall stay, the stretch's rooms, pieces and other openings go."""
    if area is None or area.is_empty:
        return {}
    grown = area.buffer(ASSERT_REACH_M)
    out: dict = {}
    for a in assertions:
        on = _hits(a, area, grown)
        if on and all(it.get("kind") in WINDOW_KINDS for it in on):
            pts = [tuple(it["point"]) for it in on if it.get("point") is not None]
            if pts:
                out[a["id"]] = pts
    return out


def _chord_share(room: Polygon, fr: Frame, u0: float, u1: float) -> float:
    big = 1e4
    x = fr.across((u0 + u1) / 2.0)
    full = LineString([(x, -big), (x, big)]) if fr.axis == "y" else LineString([(-big, x), (big, x)])
    chord = room.intersection(full)
    if chord.is_empty or chord.length <= 0:
        return 0.0
    return chord.intersection(fr.line(u0, u1).buffer(1e-6)).length / chord.length


def _kept_opening(o: dict, keep: Optional[dict]) -> Optional[str]:
    """The correction that keeps opening ``o`` (a window or an unclassified gap at a window it asserts), or None."""
    if not keep or o.get("type") not in ("window", "opening") or o.get("center") is None:
        return None
    c = Point(o["center"][:2])
    return next((cid for cid, pts in sorted(keep.items()) if any(c.distance(Point(p)) <= KEPT_WINDOW_M for p in pts)),
                None)


def _drop_room(b: dict, room: dict, slab: Optional[dict], reason: str, evidence: dict,
               keep: Optional[dict] = None) -> dict:
    """Removes ``room`` and what stands in it or on its walls (in place); its outline becomes a void of ``slab``. The
    windows ``keep`` names (``_kept_windows``: a correction of the user asserts them) stay on their walls."""
    lid = room["level_id"]
    poly = _poly(room.get("polygon"))
    gone_f = [f["id"] for f in b.get("furniture") or [] if f.get("level_id") == lid and (
        f.get("room_id") == room["id"] or (poly is not None and (f.get("footprint") or {}).get("center") is not None
                                           and poly.contains(Point(f["footprint"]["center"]))))]
    reach = poly.buffer(OPENING_REACH_M) if poly is not None else None
    near_o = [o for o in b.get("openings") or [] if o.get("level_id") == lid and reach is not None
              and o.get("center") is not None and reach.contains(Point(o["center"][:2]))]
    kept_o = {o["id"]: _kept_opening(o, keep) for o in near_o if _kept_opening(o, keep)}
    # the round's review (6): a window on a wall the room shares with a room that stays serves that room: the section
    # contradicts the copied room, not the wall between (real10 L0: the kitchen's windows win_L0_031 / 032)
    others = [(r["id"], _poly(r.get("polygon"))) for r in b.get("rooms") or []
              if r.get("level_id") == lid and r["id"] != room["id"]]
    walls_by = {w["id"]: w for w in b.get("walls") or [] if w.get("level_id") == lid and w.get("start") and w.get("end")}
    for o in near_o:
        if o["id"] in kept_o or o.get("type") != "window":
            continue
        w = walls_by.get(o.get("wall_id"))
        if w is not None and not w.get("exterior"):
            # its inner wall's band (the wall the reading put it on), where the window stands, reaching a room that
            # stays: a shared wall
            from shapely.geometry import LineString
            axis = LineString([w["start"][:2], w["end"][:2]])
            t = axis.project(Point(o["center"][:2]))
            half = float(o.get("width") or 0.0) / 2.0
            piece = LineString([axis.interpolate(max(0.0, t - half)), axis.interpolate(min(axis.length, t + half))])
            band = piece.buffer(float(w.get("thickness") or 0.0) / 2.0 + SHARED_WALL_REACH_M, cap_style=2)
            mate = next((rid for rid, p2 in others if p2 is not None and p2.intersection(band).area > 0.01), None)
        elif w is not None:
            mate = None                                  # a facade window serves the room the section removes
        else:
            c = Point(o["center"][:2])
            mate = next((rid for rid, p2 in others if p2 is not None and p2.distance(c) <= OPENING_REACH_M), None)
        if mate is not None:
            kept_o[o["id"]] = f"shared wall with {mate}"
    gone_o = [o["id"] for o in near_o if o["id"] not in kept_o]
    inner = poly.buffer(-0.05) if poly is not None else None
    gone_w = [w["id"] for w in b.get("walls") or [] if w.get("level_id") == lid and inner is not None
              and not inner.is_empty and w.get("start") and w.get("end")
              and inner.contains(Point(w["start"][:2])) and inner.contains(Point(w["end"][:2]))]
    b["furniture"] = [f for f in b.get("furniture") or [] if f["id"] not in set(gone_f)]
    b["openings"] = [o for o in b.get("openings") or [] if o["id"] not in set(gone_o)]
    b["walls"] = [w for w in b.get("walls") or [] if w["id"] not in set(gone_w)]
    b["rooms"] = [r for r in b.get("rooms") or [] if r["id"] != room["id"]]
    void = None
    if slab is not None and poly is not None:
        clip = poly
        out = _poly(slab.get("outline"))
        if out is not None:
            clip = poly.intersection(out)
        if clip.geom_type == "Polygon" and clip.area > 0.05:
            pts = [[round(x, 4) + 0.0, round(y, 4) + 0.0] for x, y in list(clip.exterior.coords)[:-1]]
            void = {"id": f"sv_{slab['id'][3:]}_{len(slab.get('openings') or []) + 1:03d}", "kind": "void",
                    "room_id": None, "polygon": pts, "source": "derived", "reason": reason,
                    "entity": evidence.get("region_id"), "rule": RULE, "crop_box": evidence.get("crop_box")}
            slab.setdefault("openings", []).append(void)
    return {"room": room["id"], "label": room.get("label"), "furniture": gone_f, "openings": gone_o, "walls": gone_w,
            "void": void["id"] if void else None, "void_m2": round(_poly(void["polygon"]).area, 2) if void else 0.0,
            "kept_openings": {k: v for k, v in sorted(kept_o.items())}}


def check(b: dict, sheets: dict, shift: tuple = (0.0, 0.0), act: bool = True) -> dict:
    """The checks of every copied storey (module docstring; changes ``b`` in place when ``act``, else it only lists what
    the section says: ``"acted": False``). Returns ``{"checked": [...], "dropped": [...], "stairs": [...], "notes":
    [...], "acted"}``."""
    rec = {"checked": [], "dropped": [], "stairs": [], "notes": [], "acted": bool(act)}
    copies = copied_levels(sheets)
    if not copies:
        return rec
    ev = (sheets.get("heights") or {}).get("section_evidence")
    if not ev:
        rec["notes"].append("no section evidence: the copied storeys " + ", ".join(sorted(copies)) + " are not "
                            "checked against a section")
        return rec
    levels = {lv["id"]: lv for lv in b.get("levels") or []}
    project = (b.get("project") or {}).get("id")
    by_z = sorted(levels.values(), key=lambda lv: float(lv.get("elevation") or 0.0))
    # the section's marks may point at the finished floor and its band tops at the structure: one shift for all
    diffs = sorted(float(lv.get("elevation") or 0.0) - float(bd["z"]) for lv in by_z for bd in
                   [min(ev.get("bands") or [], key=lambda x: abs(float(x["z"]) - float(lv.get("elevation") or 0.0)),
                        default=None)] if bd is not None and abs(float(bd["z"]) - float(lv.get("elevation") or 0.0)) <= 0.6)
    dz = diffs[len(diffs) // 2] if diffs else 0.0
    if dz:
        ev = dict(ev, bands=[dict(bd, z=float(bd["z"]) + dz) for bd in ev.get("bands") or []],
                  storeys=[dict(st, z_floor=float(st["z_floor"]) + dz, z_ceiling=float(st["z_ceiling"]) + dz)
                           for st in ev.get("storeys") or []])
    for cid, rid in sorted(copies.items()):
        c, r = levels.get(cid), levels.get(rid)
        if c is None or r is None:
            continue
        fr, note = frame_of(b, ev, shift, [rid, cid])
        if fr is None:
            rec["notes"].append(f"section {ev.get('region_id')}: {note}: the copied storey {cid} is not checked "
                                f"against it")
            continue
        width = fr.width
        bc, br = _band_at(ev, float(c["elevation"])), _band_at(ev, float(r["elevation"]))
        i = by_z.index(c)
        above = by_z[i + 1] if i + 1 < len(by_z) else None
        ba = _band_at(ev, float(above["elevation"])) if above is not None else None
        item = {"level_id": cid, "drawn_level_id": rid, "section": ev.get("region_id"), "frame": note,
                "double_height": [], "stairs": []}
        rec["checked"].append(item)
        if bc is None or br is None:
            item["note"] = "no slab band at the copy's or the drawn storey's floor"
            continue
        new = [g for g in minus(gaps(bc, width), gaps(br, width)) if g[1] - g[0] >= GAP_MIN_M]
        held_area = None                     # the vetoed stretches' rooms: what stands in them stays too
        slab = next((s for s in b.get("slabs") or [] if s.get("above_level_id") == cid and not s.get("variants")), None)
        for s0, s1 in new:
            if ba is None or covered_share(ba, s0, s1) < ABOVE_COVER_SHARE:
                item["double_height"].append({"s": [round(s0, 2), round(s1, 2)], "used": False,
                                              "why": "the slab above is not drawn over it (open to the sky?)"})
                continue
            near = _union([[max(s0, float(q["s"][0])), min(s1, float(q["s"][1]))] for q in bc.get("near_slabs") or []
                           if min(s1, float(q["s"][1])) > max(s0, float(q["s"][0]))])
            if sum(b_ - a_ for a_, b_ in near) >= NEAR_FLOOR_SHARE * (s1 - s0):
                item["double_height"].append({"s": [round(s0, 2), round(s1, 2)], "used": False,
                                              "why": "the section draws a floor at another height there (a split "
                                                     "level or a sunken floor), not a double-height space"})
                continue
            u0, u1 = sorted((fr.u(s0), fr.u(s1)))
            crop = fr.crop(s0, s1, float(c["elevation"]) - 0.5, float(above["elevation"]) + 0.5,
                           bc.get("y_top_src"), float(bc["z"]))
            entry = {"s": [round(s0, 2), round(s1, 2)], "along": [round(u0, 2), round(u1, 2)], "used": True,
                     "rooms": [], "crop": {"region_id": ev.get("region_id"), "file": ev.get("file"), "box": crop}}
            item["double_height"].append(entry)
            hits = []
            for room in [x for x in b.get("rooms") or [] if x.get("level_id") == cid]:
                poly = _poly(room.get("polygon"))
                if poly is None:
                    continue
                share = _chord_share(poly, fr, u0, u1)
                if share >= ROOM_INSIDE_SHARE:
                    hits.append((room, poly, share))
            if not hits:
                continue
            area = unary_union([q for _r, q, _s in hits])
            asserted = user_assertions(project, cid)
            veto = _vetoed(asserted, area)
            keep = {} if veto else _kept_windows(asserted, area)
            if keep:
                entry["kept_by"] = sorted(keep)
            if veto:
                held_area = area if held_area is None else held_area.union(area)
                entry.update(used=False, vetoed_by=veto, rooms=[r_["id"] for r_, _q, _s in hits])
                rec.setdefault("vetoed", []).append({"level_id": cid, "rooms": entry["rooms"], "corrections": veto,
                                                     "s": entry["s"], "crop": entry["crop"]})
                continue
            for room, poly, share in hits:
                reason = (f"section {ev.get('region_id')} draws no floor slab at {cid} ({c.get('label')}) over "
                          f"{fr.axis} {u0:.2f}-{u1:.2f} m at the cut, while it draws {rid}'s slab there and the slab "
                          f"above: a double-height space; {cid} copies the plan of {rid}, so its room "
                          f"{room['id']} '{room.get('label')}' ({share * 100:.0f} % of it on the cut inside) is not "
                          f"built: its floor is a void over the storey below (rule {RULE})")
                evidence = {"region_id": ev.get("region_id"), "file": ev.get("file"), "rule": RULE,
                            "crop_box": crop, "method": "vector"}
                if act:
                    done = _drop_room(b, room, slab, reason, evidence, keep)
                else:
                    done = {"room": room["id"], "label": room.get("label"), "furniture": [], "openings": [],
                            "walls": [], "void": None, "void_m2": 0.0, "kept_openings": {}}
                done.update(level_id=cid, share=round(share, 2), reason=reason, evidence=evidence)
                entry["rooms"].append(room["id"])
                rec["dropped"].append(done)
                for oid, cid_ in (done.get("kept_openings") or {}).items():
                    rec.setdefault("kept", []).append({"level_id": cid, "opening": oid, "correction": cid_,
                                                       "room": room["id"]})
        # 2. stairs the section does not draw in the copy's storey
        sc = _storey_at(ev, float(c["elevation"]))
        group = [rid]
        for lv in sheets.get("levels") or []:
            typ = lv.get("typical") or {}
            if cid in (typ.get("levels") or []):
                group = [x for x in typ.get("levels") or [] if x not in set(typ.get("inferred") or [])] or group
        drawn_storeys = [st for st in (_storey_at(ev, float(levels[d]["elevation"])) for d in group if d in levels)
                         if st]
        if sc is None or not drawn_storeys:
            continue
        for f in b.get("furniture") or []:
            if f.get("level_id") != cid or not ST.is_stair(f) or f.get("build") is False:
                continue
            fp = f.get("footprint") or {}
            try:
                from wenart import geometry as G
                fpoly = _poly(G.rotated_rectangle(fp["center"], fp["size"], float(fp.get("rotation_deg") or 0.0)))
            except (KeyError, TypeError, ValueError):
                fpoly = None
            if fpoly is None:
                continue
            big = 1e4
            x = fr.across(fp["center"][1] if fr.axis == "y" else fp["center"][0])
            full = LineString([(x, -big), (x, big)]) if fr.axis == "y" else LineString([(-big, x), (big, x)])
            chord = fpoly.intersection(full)
            if chord.is_empty or chord.length < 0.5:
                continue
            k = 1 if fr.axis == "y" else 0
            us = [cc[k] for cc in chord.coords] if chord.geom_type == "LineString" else \
                [cc[k] for g in chord.geoms for cc in g.coords]
            s_lo, s_hi = sorted((fr.s(min(us)), fr.s(max(us))))
            bm = float(ev.get("bin_m") or 0.25)
            keys = [str(n) for n in range(int(max(0.0, s_lo) / bm), int(min(width, s_hi) / bm) + 1)]
            mine = sum(int(sc["strokes"].get(kk, 0)) for kk in keys)
            theirs = sorted(sum(int(st["strokes"].get(kk, 0)) for kk in keys) for st in drawn_storeys)
            med = theirs[len(theirs) // 2]
            if med < STAIR_STROKES_MIN or mine > STAIR_EMPTY_SHARE * med:
                continue
            veto = _vetoed(user_assertions(project, cid), fpoly)
            if not veto and held_area is not None and held_area.buffer(0.05).contains(Point(fp["center"])):
                veto = sorted({c_ for v_ in rec.get("vetoed") or [] if v_.get("level_id") == cid
                               for c_ in v_.get("corrections") or []})
            if veto:
                rec.setdefault("vetoed", []).append({"level_id": cid, "stairs": [f["id"]], "corrections": veto})
                continue
            if act:
                f["build"] = False
            why = (f"section {ev.get('region_id')} draws no stair in {cid}'s storey where the cut crosses {f['id']} "
                   f"({mine} strokes against {med} in the drawn storeys of the same plan): its drawn flights start on "
                   f"a higher floor; {cid} copies that plan, the stair is not built here (rule {RULE})")
            crop_s = fr.crop(max(0.0, s_lo), min(width, s_hi), float(c["elevation"]), float(c["elevation"]) + 3.0,
                             bc.get("y_top_src") if bc else None, float(bc["z"]) if bc else 0.0)
            if act:
                f.setdefault("evidence", []).append({"file": (c.get("evidence") or [{}])[0].get("file", ""),
                                                     "method": "inferred", "confidence": 0.8, "entity": f["id"],
                                                     "region_id": ev.get("region_id"), "rule": RULE, "text": why,
                                                     "crop_box": crop_s})
            item["stairs"].append(f["id"])
            rec["stairs"].append({"level_id": cid, "stair": f["id"], "strokes": mine, "drawn": med, "reason": why})
    # a stair not built here cuts no slab above it. 28 Nov 2026 (round 5b3, C2: the pruning below set each stair void's
    # furniture_id to None first, and the removed stair's hole stayed in the slab above): before the references go
    gone = {f for d in rec["dropped"] for f in d["furniture"]} | {s_["stair"] for s_ in rec["stairs"]}
    rec["voids_removed"] = []
    for slab in (b.get("slabs") or []) if act else []:
        keep = []
        for o in slab.get("openings") or []:
            if o.get("kind") == "stair_void" and o.get("furniture_id") in gone:
                rec["voids_removed"].append({"slab": slab.get("id"), "opening": o.get("id"),
                                             "stair": o.get("furniture_id")})
            else:
                keep.append(o)
        slab["openings"] = keep
    # 28 Nov 2026 (round 5b2, ROOFSEC2-5): a removal leaves nothing that names what it removed, and a record of it
    removed = []
    for d in rec["dropped"] if act else []:
        for kind, ids in (("room", [d["room"]]), ("furniture", d["furniture"]), ("opening", d["openings"]),
                          ("wall", d["walls"])):
            for i in ids:
                removed.append({"id": i, "kind": kind, "level_id": d.get("level_id"), "removed_by": "R22",
                                "rule": RULE, "room": d["room"], "reason": d.get("reason"),
                                "crop": d.get("evidence", {}).get("crop_box"),
                                "region_id": d.get("evidence", {}).get("region_id")})
    if removed:
        lost: list = []
        rec["references_pruned"] = prune_references(b, {r_["id"] for r_ in removed}, lost)
        li = b.setdefault("level_inference", {})
        li["typical_removed"] = [x for x in li.get("typical_removed") or [] if x.get("id") not in
                                 {r_["id"] for r_ in removed}] + removed
        if lost:
            # 28 Nov 2026 (round 5b3, C3): an element that named a removed element (an outdoor space whose door went
            # with the room) stays where it is drawn and says what it lost
            for x in lost:
                x.update(removed_by="R22", rule=RULE)
            li["typical_references_lost"] = [x for x in li.get("typical_references_lost") or [] if x.get("id") not in
                                             {y["id"] for y in lost}] + lost
            rec["references_lost"] = lost
    return rec


PRUNE_SKIP = ("typical_checks", "typical_removed", "typical_references_lost", "warnings", "conflicts", "evidence")
LIST_ID_KEYS = ("element_ids", "ids", "members", "pieces", "rooms", "openings", "doors")
ELEMENT_GEOMETRY_KEYS = ("polygon", "outline", "footprint", "center", "start", "points")


def prune_references(b: dict, gone: set, lost: Optional[list] = None) -> int:
    """28 Nov 2026 (round 5b2, ROOFSEC2-5): every reference to the removed ids ``gone`` in the building JSON (in place;
    the removal records, warnings, conflicts and evidence left as they are): an entry that is one of them (its ``id``)
    goes; an id in a list of ids goes, and an entry whose id list held only removed ids goes (a review question, a stair
    link about them only); a single reference (``room_id``, ``merged_into``, ``same_as`` ...) becomes None. Returns the
    number of references removed (pure apart from ``b``). 28 Nov 2026 (round 5b3, C3: an outdoor space whose only door
    went with a removed room vanished): an element with geometry of its own (``ELEMENT_GEOMETRY_KEYS``) is never removed
    for its id lists; it only loses the removed ids, and ``lost`` gets ``{"id", "lost": {key: [ids]}}`` for it."""
    count = [0]

    def walk(node):
        if isinstance(node, dict):
            for k in list(node):
                if k in PRUNE_SKIP:
                    continue
                v = node[k]
                if isinstance(v, str) and v in gone and k != "id":
                    node[k] = None
                    count[0] += 1
                else:
                    walk(v)
        elif isinstance(node, list):
            keep = []
            for v in node:
                if isinstance(v, str) and v in gone:
                    count[0] += 1
                    continue
                if isinstance(v, dict):
                    if isinstance(v.get("id"), str) and v["id"] in gone:
                        count[0] += 1
                        continue
                    keys = [k for k in LIST_ID_KEYS if isinstance(v.get(k), list) and v.get(k)
                            and all(isinstance(x, str) for x in v.get(k))]
                    element = any(v.get(g) is not None for g in ELEMENT_GEOMETRY_KEYS)
                    if keys and not element and all(all(x in gone for x in v[k]) for k in keys):
                        count[0] += 1
                        continue
                    hit = {k: [x for x in v[k] if x in gone] for k in keys}
                    if element and lost is not None and any(hit.values()):
                        lost.append({"id": v.get("id"), "lost": {k: ids for k, ids in hit.items() if ids},
                                     "kept": "its own drawn geometry stays; the removed ids are gone from it"})
                walk(v)
                keep.append(v)
            node[:] = keep

    walk(b)
    return count[0]


def apply(build) -> dict:
    """``check`` on the pipeline's building (module docstring), logged: a warning per change, a listed conflict per
    copied storey changed, the record in ``level_inference.typical_checks``."""
    b, sheets = build.building, build.sheets
    if not sheets:
        return {}
    try:
        rec = check(b, sheets, tuple(getattr(build, "frame_shift", (0.0, 0.0)) or (0.0, 0.0)), act=ACT)
    except Exception as exc:  # noqa: BLE001 - logged: the copies stay as read
        build.warn(f"copied storeys not checked against the section ({type(exc).__name__}: {exc})")
        return {}
    for n in rec["notes"]:
        build.warn(f"copied storeys: {n}")
    held = "" if rec["acted"] else " (listed, not carried out: the user decides first)"
    for d in rec["dropped"]:
        build.warn(f"copied storey {d['level_id']}: {d['reason']}{held}" + (
            f"; gone with it: furniture {', '.join(d['furniture']) or '-'}, openings {', '.join(d['openings']) or '-'}, "
            f"walls {', '.join(d['walls']) or '-'}; void {d['void'] or '-'} ({d['void_m2']:.2f} m2)" if rec["acted"]
            else ""))
    for s in rec["stairs"]:
        build.warn(f"copied storey {s['level_id']}: {s['reason']}{held}")
    for v in rec.get("vetoed") or []:
        what = ", ".join(v.get("rooms") or v.get("stairs") or [])
        build.warn(f"copied storey {v['level_id']}: the section says {what} is not built, but the user's correction(s) "
                   f"{', '.join(map(str, v['corrections']))} assert it on {v['level_id']}: left as it is (listed)")
        build.conflict("other", list(v.get("rooms") or v.get("stairs") or []),
                       f"{v['level_id']} copies another storey's plan; section "
                       f"{next((c_['section'] for c_ in rec['checked'] if c_.get('section')), '')} draws "
                       f"{what} otherwise, but the user's correction(s) {', '.join(map(str, v['corrections']))} assert "
                       f"it on this storey", "left as it is until the user decides which wins (rule " + RULE + ")")
    for k in rec.get("kept") or []:
        if str(k.get("correction") or "").startswith("shared wall with "):
            build.warn(f"copied storey {k['level_id']}: the window {k['opening']} stays on the {k['correction']} "
                       f"(the section contradicts {k['room']}, not the wall between; rule {RULE})")
            continue
        build.warn(f"copied storey {k['level_id']}: the window {k['opening']} on a wall of {k['room']} stays: the user's "
                   f"correction {k['correction']} asserts it (it lights the double-height space; rule {RULE})")
        build.conflict("other", [k["opening"], k["room"]],
                       f"{k['level_id']} copies another storey's plan; the section removes {k['room']}, but the user's "
                       f"correction {k['correction']} asserts the window {k['opening']} on its wall",
                       f"the room goes, the window and its wall stay (rule {RULE})")
    for v in rec.get("voids_removed") or []:
        build.warn(f"copied storeys: the opening {v['opening']} of {v['slab']} over the stair {v['stair']} is not cut "
                   f"(the stair is not built)")
    for x in rec.get("references_lost") or []:
        what = "; ".join(f"{k} {', '.join(ids)}" for k, ids in (x.get("lost") or {}).items())
        build.warn(f"copied storeys: {x['id']} stays as drawn but lost {what}, removed with a room the section does not "
                   f"draw (rule {RULE}; listed in level_inference.typical_references_lost)")
    for item in rec["checked"]:
        ids = [d["room"] for d in rec["dropped"] if d["level_id"] == item["level_id"]] + list(item["stairs"])
        if ids:
            build.conflict("other", ids, f"{item['level_id']} copies the plan of {item['drawn_level_id']}; section "
                                         f"{item['section']} draws it otherwise ({item['frame']})",
                           (f"the section wins where it clearly differs: rooms over a double-height space and stairs "
                            f"the section does not draw are not built (rule {RULE})") if rec["acted"] else
                           (f"listed, not carried out (rule {RULE}): the rooms over the double-height space and the "
                            f"stairs the section does not draw stay as the copied plan draws them until the user "
                            f"decides which wins"))
    if rec["checked"] or rec["notes"]:
        b.setdefault("level_inference", {})["typical_checks"] = rec
    return rec
