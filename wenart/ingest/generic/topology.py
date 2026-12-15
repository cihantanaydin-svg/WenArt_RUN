"""Plot, building, faces and virtual separators of the generic plan core (docs/milestone7.md §2.5, §2.7.1).

``split_plot`` decides which wall components are the building and which are site elements:

- wall components are taken with every opening bridged (runs are already merged by ``openings``; door and window
  rectangles are added again so nothing depends on that);
- the **building** = the components whose faces (holes) hold at least one indoor room-name label block;
- a component without indoor labels whose convex hull contains the building outline is the **plot** (a C-shaped
  compound wall open on the gate side counts): its walls go to ``site.boundary_walls`` (``kind "plot"``) and the
  exterior label blocks (Parking, Garden, ...) outside the building and inside the hull go to ``site.areas``
  (``polygon`` only when a closed face exists);
- every other component without indoor labels goes to ``site.boundary_walls`` with ``kind "other"`` and a warning,
  except a component lying inside the building outline (a free-standing wall in a room), which stays a building
  wall with a warning; nothing is dropped silently;
- a building face whose only labels are exterior keywords is a site area with its polygon, not a room;
- an indoor room label in no building face and outside the building outline but inside the convex hull of the
  building's walls is a review reason ("outer walls do not close": an inner block of walls was taken for the
  building, review finding 10); outside that hull it stays a warning (M7 §2.5).

``separators`` closes open-plan faces only where the drawing needs it: candidates come only from free wall ends
whose end gap was empty (*end-to-wall*: the empty end gap itself, <= 2.4 m; *end-to-end*: two free ends of parallel
walls whose end faces lie within 0.20 m of one perpendicular line, <= 2.4 m apart; *end-to-face*, only while two
names still share a face: a free end whose cast met no wall, on along its axis to the first wall or opening within
2.4 m, real02's basement). A candidate is kept only when a face holding >= 2 room-name blocks gets fewer per face, or
when it separates a stair from a labelled face; the others are logged "considered, not needed".

All geometry is in page metres (y up). Review reasons are returned as warnings starting with ``REVIEW_PREFIX``.
"""
from __future__ import annotations

import math
import re
from typing import Optional

from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from wenart import building as B
from wenart.ingest.model import OpeningItem, WallItem

CLOSE_M = 0.002
# Gaps narrower than 2 x this between wall rectangles are closed when the faces are made (real03, 10 Oct 2026: walls
# cut from the wall raster at 10 mm pixels left 1 cm slits at corners, so a bedroom and its hall became one face; a
# real opening is never narrower than 5 cm). (real10's 4 cm plaster slits close where they are: a face-pair wall end
# stopping up to 5 cm short of a perpendicular wall face is moved onto it, ``walls._close_face_joints``.)
SLIT_CLOSE_M = 0.015
CLOSE_ARTEFACT_M2 = 1e-4        # 21 Nov 2026: an erosion reaching this far past the grown union filled a hole (GEOS)
HULL_SHARE = 0.99
WING_NEAR_M = 1.5               # real10: a wall part within 1.5 m of the labelled building holding a room label inside
                                # its outline (a kitchen open to the hall) is a wing of the building
SEPARATOR_MAX_M = 2.4
END_TO_END_ALIGN_M = 0.20
SEPARATOR_CONFIDENCE = 0.8
REVIEW_PREFIX = "needs_review: "
NO_LABELLED_BUILDING = "no wall component encloses an indoor room label"   # R26-D: the warning of a level whose walls close no face round any indoor label


# --------------------------------------------------------------------------
# Shared geometry
# --------------------------------------------------------------------------

def wall_polygon(w) -> Polygon:
    """Rectangle of a WallItem or a ``{"start", "end", "thickness"}`` dict."""
    if isinstance(w, dict):
        start, end, t = w["start"], w["end"], w["thickness"]
    else:
        start, end, t = w.start, w.end, w.thickness
    return LineString([tuple(start), tuple(end)]).buffer(t / 2.0, cap_style=2, join_style=2)


def host_wall(opening: OpeningItem, walls: list) -> Optional[int]:
    """Index of the wall whose centre line carries the opening (parallel, centre within thickness/2 + 20 mm)."""
    best, best_d = None, math.inf
    rot = math.radians(opening.rotation_deg)
    od = (math.cos(rot), math.sin(rot))
    for k, w in enumerate(walls):
        start, end, t = (w["start"], w["end"], w["thickness"]) if isinstance(w, dict) else (w.start, w.end, w.thickness)
        length = math.dist(start, end)
        if length <= 0:
            continue
        wd = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
        if abs(od[0] * wd[1] - od[1] * wd[0]) > math.sin(math.radians(3.0)):
            continue
        d = LineString([tuple(start), tuple(end)]).distance(Point(opening.center))
        if d <= t / 2.0 + 0.02 and d < best_d:
            best, best_d = k, d
    return best


def opening_polygon(opening: OpeningItem, walls: list, extra: float = 0.0) -> Optional[Polygon]:
    """The gap rectangle of an opening on its host wall (virtual separators: a thin strip along the line)."""
    if opening.virtual and opening.line:
        return LineString([tuple(opening.line[0]), tuple(opening.line[1])]).buffer(CLOSE_M, cap_style=2)
    k = host_wall(opening, walls)
    if k is None:
        return None
    w = walls[k]
    t = w["thickness"] if isinstance(w, dict) else w.thickness
    rot = math.radians(opening.rotation_deg)
    dx, dy = math.cos(rot) * (opening.width / 2.0 + extra), math.sin(rot) * (opening.width / 2.0 + extra)
    c = opening.center
    return LineString([(c[0] - dx, c[1] - dy), (c[0] + dx, c[1] + dy)]).buffer(t / 2.0, cap_style=2, join_style=2)


def separator_polygon(line) -> Polygon:
    """A virtual separator as a thin strip that reaches 2 mm into the walls at both ends."""
    (x0, y0), (x1, y1) = line
    length = math.dist((x0, y0), (x1, y1)) or 1.0
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    a = (x0 - ux * CLOSE_M, y0 - uy * CLOSE_M)
    b = (x1 + ux * CLOSE_M, y1 + uy * CLOSE_M)
    return LineString([a, b]).buffer(CLOSE_M, cap_style=2)


def bridged_union(walls: list, openings: list = (), separators: list = ()):
    """Union of the wall rectangles, the opening rectangles and the separator strips, tiny gaps closed."""
    polys = [wall_polygon(w) for w in walls]
    for o in openings:
        p = opening_polygon(o, walls)
        if p is not None:
            polys.append(p)
    for s in separators:
        line = s.line if isinstance(s, OpeningItem) else s
        if line:
            polys.append(separator_polygon(line))
    if not polys:
        return Polygon()
    return close_slits(unary_union(polys))


def close_slits(u):
    """The union ``u`` with its slits narrower than ``2 x SLIT_CLOSE_M`` closed (a mitred closing; pure)."""
    grown = u.buffer(SLIT_CLOSE_M, join_style=2)
    closed = grown.buffer(-SLIT_CLOSE_M, join_style=2)
    # 21 Nov 2026 (real13 L0-L3: with the facade-line walls the lift shaft's face vanished, its label 'outside every
    # room'): GEOS's mitred erosion of the grown union can fill one of its holes whole, a closed room or shaft. An
    # erosion never reaches past what was grown; when it does, the round erosion closes the slits instead, so the
    # closing never opens a space nor fills one (``CLOSE_ARTEFACT_M2``)
    # 26 Nov 2026 (audit round 2, bench swiss-b2485: the mitred erosion came out invalid and the difference raised
    # GEOS's TopologyException, the level was not read): an erosion GEOS cannot compare is taken as an artefact too
    try:
        artefact = closed.difference(grown).area > CLOSE_ARTEFACT_M2
    except GEOSException:
        artefact = True
    if artefact:
        closed = grown.buffer(-SLIT_CLOSE_M, join_style=1)
    # ... and its dilation can fill a hole too (real13 L3: the buffer of one valid 25 m2 part with 12 holes covered the
    # shaft): no closing reaches a hole's core (its points farther than SLIT_CLOSE_M from its edge); a core the result
    # covers is taken out again (the space keeps its place, 1.5 cm in from its walls)
    parts = _parts(u)
    cores = []
    for g in parts:
        for r in g.interiors:
            hole = Polygon(r)
            c = hole.buffer(-SLIT_CLOSE_M * 1.01, join_style=2)
            if c.is_empty:
                continue
            nested = [p for p in parts if p is not g and p.intersects(hole)]      # a free-standing wall in the room
            if nested:
                c = c.difference(unary_union([p.buffer(SLIT_CLOSE_M * 1.01, join_style=2) for p in nested]))
            if not c.is_empty:
                cores.append(c)
    if cores:
        core = unary_union(cores)
        if closed.intersection(core).area > CLOSE_ARTEFACT_M2:
            closed = closed.difference(core)
    return closed


def _parts(geom) -> list[Polygon]:
    if geom.is_empty:
        return []
    return list(getattr(geom, "geoms", [geom]))


def faces(walls: list, openings: list = (), separators: list = ()) -> list[Polygon]:
    """Holes of the bridged wall union: the faces rooms are made of (§2.7.1)."""
    out = []
    for part in _parts(bridged_union(walls, openings, separators)):
        out.extend(Polygon(ring) for ring in part.interiors)
    return out


def building_outline(walls: list, openings: list = ()):
    """The filled outline of the building walls (exterior rings of the bridged union, holes filled)."""
    parts = [Polygon(p.exterior) for p in _parts(bridged_union(walls, openings))]
    return unary_union(parts) if parts else Polygon()


def _outdoor_label(block) -> bool:
    """A label of an outdoor space (balcony, terrace, veranda ...: ``levels.outdoor.space_kind``) or of the room type
    balcony / terrace."""
    if getattr(block, "room_type", None) in ("balcony", "terrace"):
        return True
    from wenart.levels import outdoor as OD

    name = getattr(block, "name", None) or getattr(block, "text", None)
    return bool(name) and OD.space_kind(name) is not None


def outer_loop_problem(walls: list, openings: list = ()) -> Optional[str]:
    """Why the building walls do not form one closed outer loop, or None (§2.5)."""
    parts = _parts(bridged_union(walls, openings))
    if not parts:
        return "no building walls"
    # A free-standing piece inside another part's filled outline (real03: a 0.75 m wall stub inside a flat) does not
    # open the outer loop; split_plot keeps it as a building wall.
    filled = [Polygon(p.exterior) for p in parts]
    parts = [p for k, p in enumerate(parts)
             if not any(j != k and filled[j].contains(p.representative_point()) for j in range(len(parts)))]
    if len(parts) > 1:
        return f"building walls form {len(parts)} separate parts"
    if not parts[0].interiors:
        return "building walls enclose no face"
    return None


def _label_in(poly: Polygon, block) -> bool:
    return poly.contains(Point(block.anchor))


# --------------------------------------------------------------------------
# Plot and building (§2.5)
# --------------------------------------------------------------------------

def split_plot(walls: list[WallItem], openings: list[OpeningItem], label_blocks: list,
               level_id: Optional[str] = None) -> tuple[list[WallItem], dict, list[str]]:
    """Building walls, the ``site`` block (page metres) and warnings.

    ``site["openings"]`` holds the openings whose host wall went to the site (with ``index`` = position in
    ``openings``); the caller drops them from the building. Warnings starting with ``REVIEW_PREFIX`` are review
    reasons.
    """
    warnings: list[str] = []
    site = {"boundary_walls": [], "areas": [], "decor": [], "openings": []}
    if not walls:
        return [], site, warnings
    union = bridged_union(walls, openings)
    comps = _parts(union)
    wall_comp: dict[int, int] = {}
    for k, w in enumerate(walls):
        poly = wall_polygon(w)
        best = max(range(len(comps)), key=lambda i: comps[i].intersection(poly).area) if comps else None
        wall_comp[k] = best
    indoor = [b for b in label_blocks if not getattr(b, "exterior", False)]
    outdoor = [b for b in label_blocks if getattr(b, "exterior", False)]
    comp_labels = {i: [b for b in indoor if any(_label_in(Polygon(r), b) for r in comps[i].interiors)]
                   for i in range(len(comps))}
    building = {i for i, labels in comp_labels.items() if labels}
    # real10 (1 Nov 2026): the typical floor's kitchen and living-room wing touches the bedroom wing only through the
    # wide hall openings, and its kitchen opens to the hall: no label lies in a closed face of the wing, which went
    # to the site. A part next to the labelled building (``WING_NEAR_M``) holding a room label inside its outline
    # is building too.
    if building:
        core = unary_union([Polygon(comps[i].exterior) for i in building])
        grown = True
        while grown:
            grown = False
            for i, comp in enumerate(comps):
                if i in building or comp.distance(core) > WING_NEAR_M:
                    continue
                hull = Polygon(comp.exterior).convex_hull
                # 4 Nov 2026 (real17 L3: the parapet ring of a balcony holding its 'BALKON' label joined as a "wing" and
                # the level was left out, its building walls in 2 parts): an outdoor space's label never makes a wing
                held = [b for b in indoor if hull.contains(Point(b.anchor)) and not _outdoor_label(b)
                        and not any(_label_in(Polygon(r), b) for k in building for r in comps[k].interiors)]
                if held:
                    building.add(i)
                    core = unary_union([core, Polygon(comp.exterior)])
                    grown = True
                    warnings.append(f"wall part at ({comp.centroid.x:.2f}, {comp.centroid.y:.2f}) m "
                                    f"({comp.bounds[2] - comp.bounds[0]:.2f} x {comp.bounds[3] - comp.bounds[1]:.2f} m) "
                                    f"holds the room label(s) {', '.join(repr(getattr(b, 'name', '')) for b in held)} "
                                    f"inside its outline next to the building: a wing of the building")
    labelled_building = bool(building)
    if not building:
        warnings.append(NO_LABELLED_BUILDING + ": every wall is kept as a building wall")
        building = set(range(len(comps)))
    outline = unary_union([Polygon(comps[i].exterior) for i in building])

    kinds: dict[int, str] = {}
    for i, comp in enumerate(comps):
        if i in building:
            continue
        hull = comp.convex_hull
        if not outline.is_empty and hull.intersection(outline).area >= HULL_SHARE * outline.area:
            kinds[i] = "plot"
        elif outline.contains(comp.representative_point()):
            kinds[i] = "inside"
            building.add(i)
            warnings.append(f"free-standing wall component inside the building at "
                            f"({comp.centroid.x:.2f}, {comp.centroid.y:.2f}) m kept as building walls")
        else:
            kinds[i] = "other"
            warnings.append(f"wall component without room labels at ({comp.centroid.x:.2f}, {comp.centroid.y:.2f}) m "
                            f"({comp.bounds[2] - comp.bounds[0]:.2f} x {comp.bounds[3] - comp.bounds[1]:.2f} m) is "
                            f"not part of the building: recorded in site, not built")

    building_walls: list[WallItem] = []
    site_wall_index: dict[int, int] = {}
    n = 0
    for k, w in enumerate(walls):
        comp = wall_comp[k]
        if comp in building:
            building_walls.append(w)
            continue
        n += 1
        item = {"start": [round(v, 4) for v in w.start], "end": [round(v, 4) for v in w.end],
                "thickness": w.thickness, "evidence": [w.evidence], "kind": kinds.get(comp, "other")}
        if level_id:
            item["id"] = f"sw_{level_id}_{n:03d}"
        site_wall_index[k] = len(site["boundary_walls"])
        site["boundary_walls"].append(item)
    for j, o in enumerate(openings):
        k = host_wall(o, walls) if not o.virtual else None
        if k is not None and k in site_wall_index:
            site["openings"].append({"index": j, "type": o.kind, "center": list(o.center), "width": o.width,
                                     "boundary_wall": site_wall_index[k], "evidence": [o.evidence],
                                     "status": o.status})

    # Exterior labels: building faces labelled only with exterior keywords, or areas between house and plot.
    plot_hulls = [comps[i].convex_hull for i, kind in kinds.items() if kind == "plot"]
    building_faces = [Polygon(r) for i in building for r in comps[i].interiors]
    used_outdoor = set()
    for face in building_faces:
        inside = [b for b in label_blocks if _label_in(face, b)]
        if inside and all(getattr(b, "exterior", False) for b in inside):
            for b in inside:
                used_outdoor.add(id(b))
                site["areas"].append(_area(b, [list(p) for p in list(face.exterior.coords)[:-1]], level_id,
                                           note="exterior area enclosed by building walls"))
            warnings.append(f"exterior area '{inside[0].name}' is enclosed by building walls: recorded in site, "
                            f"not a room")
            rest = [f for f in building_faces if f is not face]
            if not rest:
                warnings.append(REVIEW_PREFIX + "exterior area inside the building outline and no indoor face left")
    all_walls_geom = [wall_polygon(w) for w in walls]
    for b in outdoor:
        if id(b) in used_outdoor:
            continue
        pt = Point(b.anchor)
        if not outline.is_empty and outline.contains(pt):
            warnings.append(f"exterior label '{b.name}' lies inside the building but in no closed face")
            site["areas"].append(_area(b, None, level_id, note="inside the building outline, no closed face"))
            continue
        in_plot = any(h.contains(pt) for h in plot_hulls)
        extent = _free_extent(b.anchor, all_walls_geom, plot_hulls)
        site["areas"].append(_area(b, None, level_id, extent=extent,
                                   note=None if in_plot else "outside the plot wall"))
    # Review #10: when some walls close around room labels but another indoor label lies outside them yet inside the
    # hull of the building's walls, the outer walls do not close and an inner block was taken for the building.
    hull = unary_union([comps[i] for i in building]).convex_hull if labelled_building else None
    for b in indoor:
        if any(_label_in(f, b) for f in building_faces):
            continue
        if not outline.is_empty and outline.contains(Point(b.anchor)):
            continue                                     # inside the outline but in no face: rooms report it
        if getattr(b, "room_type", None) == "balcony" or _outdoor_label(b):
            # An open balcony (railing, no walls) outside the outer walls is not a gap in them (real03, 10 Oct
            # 2026: the corner flats' balconies stand in the hull of the building): recorded in site, not built.
            # 4 Nov 2026 (real11: 'GİRİŞ SAÇAK', the entrance canopy between the two wings): every outdoor-space
            # label (``_outdoor_label``: terrace, porch, canopy ...) the same way; none leaves a level out.
            what = "balcony" if getattr(b, "room_type", None) == "balcony" else "outdoor space"
            extent = _free_extent(b.anchor, all_walls_geom, plot_hulls)
            site["areas"].append(_area(b, None, level_id, extent=extent,
                                       note=f"open {what} outside the outer walls (no walls drawn around it)"))
            warnings.append(f"{what} '{b.name}' at ({b.anchor[0]:.2f}, {b.anchor[1]:.2f}) m lies outside the outer "
                            f"walls: an open {what}, recorded in site, not a room")
            continue
        if hull is not None and hull.contains(Point(b.anchor)):
            warnings.append(REVIEW_PREFIX + f"outer walls do not close: room label '{b.name}' at ({b.anchor[0]:.2f}, "
                                            f"{b.anchor[1]:.2f}) m lies inside the walls' hull but in no closed face")
            continue
        where = "inside the plot" if any(h.contains(Point(b.anchor)) for h in plot_hulls) else "outside the plot"
        warnings.append(f"room label '{b.name}' at ({b.anchor[0]:.2f}, {b.anchor[1]:.2f}) m lies outside the "
                        f"building ({where})")
    return building_walls, site, warnings


def _area(block, polygon, level_id: Optional[str], extent=None, note: Optional[str] = None) -> dict:
    item = {"label": block.name, "label_raw": " ".join(getattr(r, "text", "") for r in getattr(block, "name_runs", []))
            or block.name, "polygon": polygon, "evidence": list(getattr(block, "evidence", []) or [])}
    if level_id:
        item["id"] = f"sa_{level_id}_{B.slugify(block.name) or 'area'}"
    size_text = getattr(block, "size_text", None)
    if size_text:
        item["label_size"] = _label_size(size_text, polygon, extent, getattr(block, "size", None))
    # 26 Oct 2026 (real06's "VERANDA 22,80m²"): the area written with the label (wenart.levels.outdoor checks the
    # space's outline against it)
    if getattr(block, "area_m2", None):
        item["stated_area_m2"] = round(float(block.area_m2), 3)
        item["area_text"] = getattr(block, "area_text", None)
    if extent is not None:
        item["extent_m"] = [round(extent[0], 3), round(extent[1], 3)]
    item["anchor"] = [round(block.anchor[0], 4), round(block.anchor[1], 4)]
    if note:
        item["note"] = note
    return item


def _label_size(text: str, polygon, extent, pair=None) -> dict:
    """``label_size`` of a site area: printed size, the measured extent; never a conflict (areas are not rooms).
    ``pair`` is the label block's parsed size (G1); without it the text is parsed here."""
    out = {"text": text, "width_m": None, "length_m": None, "measured": None, "status": "unchecked"}
    if pair is None:
        try:
            from wenart import units as U
            pair = U.parse_size_pair(text)
        except Exception:                                # units module missing or text not a size
            pair = None
    if pair:
        out["width_m"], out["length_m"] = round(pair[0].metres, 4), round(pair[1].metres, 4)
    if polygon:
        poly = Polygon(polygon)
        rect = poly.minimum_rotated_rectangle
        c = list(rect.exterior.coords)
        out["measured"] = sorted([round(math.dist(c[0], c[1]), 3), round(math.dist(c[1], c[2]), 3)])
    elif extent is not None:
        out["measured"] = [round(extent[0], 3), round(extent[1], 3)]
    return out


def _free_extent(anchor, wall_polys: list[Polygon], hulls: list[Polygon], reach: float = 30.0):
    """Open extent around an exterior label: distance along +-x and +-y to the nearest wall face (or the plot hull
    where no wall is hit). Returns (x extent, y extent) or None."""
    x, y = anchor
    stops = []
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        ray = LineString([(x, y), (x + dx * reach, y + dy * reach)])
        best = math.inf
        for poly in wall_polys + [h.exterior for h in hulls]:
            inter = ray.intersection(poly)
            if inter.is_empty:
                continue
            d = Point(x, y).distance(inter)
            best = min(best, d)
        if not math.isfinite(best):
            return None
        stops.append(best)
    return (stops[0] + stops[1], stops[2] + stops[3])


# --------------------------------------------------------------------------
# Separators (§2.7.1)
# --------------------------------------------------------------------------

def separators(walls: list[WallItem], openings: list[OpeningItem], gap_log: list[dict], label_blocks: list,
               stairs: list, units_to_m: Optional[float] = None,
               axis: Optional[tuple] = None, outlines=None) -> tuple[list[OpeningItem], list[dict]]:
    """Virtual separators that keep two room names (or a stair and a room name) out of one face.

    ``walls``: the building walls; ``gap_log``: the log of ``openings.gaps_and_openings`` (its wall indices refer to
    the walls before the plot split, so the walls a separator touches are found by geometry); ``stairs``:
    FurnitureItems (or anything with ``center``). Returns the kept separators (``box`` in page units when
    ``units_to_m`` is given) and one log dict per candidate. 12 Nov 2026: ``outlines`` (a function giving the closed
    outlines that hold one room label and match its printed area, page metres) gives drawn separators
    (``_outline_candidates``) while two names still share a face.
    """
    names = [b for b in label_blocks if not getattr(b, "exterior", False)]
    log: list[dict] = []
    kept: list[dict] = []
    score = _score(faces(walls, openings), names, stairs)
    for cand in sorted(_candidates(walls, gap_log), key=lambda c: c["length"]):
        score = _consider(cand, walls, openings, kept, names, stairs, log, score)
    if score["excess"] > 0:
        # End-to-face candidates only while two room names still share a face (a fallback: the plans the other
        # candidates separate keep their logs).
        for cand in sorted(_face_candidates(walls, gap_log, openings), key=lambda c: c["length"]):
            score = _consider(cand, walls, openings, kept, names, stairs, log, score)
    if score["excess"] > 0 and outlines is not None:
        # 12 Nov 2026 (review B-OPN-06/B-R1/B-r03-hol, real03: the drawing leaves HOL open to the living room, no wall,
        # no door, but draws its net-area outline 'HOL 3.85 m2'): the edges of a labelled room's own outline that run
        # inside the shared face, before any inferred line (drawn evidence first)
        polys = list(outlines() or [])
        if polys:
            cands = _outline_candidates(walls, openings, [c["line"] for c in kept], names, polys)
            for chain in sorted(cands, key=lambda c: c["length"]):
                score = _consider_chain(chain, walls, openings, kept, names, stairs, log, score)
    if score["excess"] > 0:
        # 3 Nov 2026 (real10, user: "Red markings showing the inside hall": the flat's hall and its salon shared one
        # face; the hall's wall stub ends 0.65 m short of the kitchen wall's corner, offset, so no aligned candidate
        # existed): a free end to the nearest point of another wall, crossing no wall
        # A nearest-point candidate is kept only for the names it separates: one that only separates a stair from a
        # labelled face leaves a hall that holds its stair as drawn (real02's L-1b: the open kitchen and the salon
        # share one face by design, and the corridor with the stair was cut in two)
        for cand in sorted(_nearest_candidates(walls, gap_log, openings), key=lambda c: c["length"]):
            score = _consider(cand, walls, openings, kept, names, stairs, log, score, names_only=True)
    if axis is not None:
        _mirror_separators(axis, walls, openings, kept, log)
    items = [_separator_item(c, walls, units_to_m) for c in kept]
    return items, log


MIRROR_SEP_GRAZE_M = 0.25       # a mirrored separator may run this far inside walls (its ends on a slightly offset twin)


def _mirror_separators(axis: tuple, walls: list, openings: list, kept: list, log: list) -> None:
    """3 Nov 2026 (real10, user: "if the left is salon right also needs to be salon"): on a plan of two mirrored
    halves (``axis``: ``facade.mirror_axis``) the separator found between two room names of the labelled half is
    mirrored to the other half, whose faces carry no names to separate, when its mirror runs between walls (both ends
    within 0.05 m of a wall) through no wall and splits a face there."""
    polys = [wall_polygon(w) for w in walls]
    union = bridged_union(walls, openings)
    lines = [c["line"] for c in kept]
    n_faces = len(faces(walls, openings, lines))
    for c in list(kept):
        (x0, y0), (x1, y1) = c["line"]
        if axis[0] == "x":
            m = [(round(2 * axis[1] - x0, 4), y0), (round(2 * axis[1] - x1, 4), y1)]
        else:
            m = [(x0, round(2 * axis[1] - y0, 4)), (x1, round(2 * axis[1] - y1, 4))]
        if any(LineString(m).hausdorff_distance(LineString(other)) <= 0.2 for other in lines):
            continue                                       # a separator stands there (or it is its own mirror)
        if not all(min(pg.distance(Point(q)) for pg in polys) <= 0.05 for q in m):
            continue
        seg = LineString(m)
        inner = LineString([seg.interpolate(0.05, normalized=True), seg.interpolate(0.95, normalized=True)])
        if inner.intersection(union).length > MIRROR_SEP_GRAZE_M:
            continue                                       # it runs through a wall (its ends may graze one)
        n_new = len(faces(walls, openings, lines + [m]))
        if n_new <= n_faces:
            continue
        cand = {"kind": "mirror_twin", "line": m, "length": c["length"], "walls": [],
                "reason": f"the mirror of the separator between two room names on the other half ({axis[0]} = "
                          f"{axis[1]:.2f}): the drafter named one of the two mirrored halves only"}
        kept.append(cand)
        lines.append(m)
        n_faces = n_new
        log.append({k: v for k, v in cand.items()} | {"kept": True})


def _consider(cand: dict, walls: list, openings: list, kept: list, names: list, stairs: list, log: list,
              score: dict, names_only: bool = False) -> dict:
    """Keep ``cand`` (appended to ``kept``) when it lowers the score (``names_only``: when it lowers the count of
    room names sharing a face); one log entry either way. Returns the score with the kept separators."""
    entry = {k: v for k, v in cand.items() if k != "poly"}
    if cand["length"] > SEPARATOR_MAX_M:
        entry.update(kept=False, reason=f"longer than {SEPARATOR_MAX_M} m")
        log.append(entry)
        return score
    after_faces = faces(walls, openings, [c["line"] for c in kept] + [cand["line"]])
    new = _score(after_faces, names, stairs)
    reasons = []
    if new["excess"] < score["excess"]:
        reasons.append("two room names shared one face")
    if new["stair_mixed"] < score["stair_mixed"]:
        held = None if new["excess"] < score["excess"] else \
            _area_text_holds(faces(walls, openings, [c["line"] for c in kept]), after_faces, names)
        if held is None:
            reasons.append("separates the stair from a labelled face")
        else:
            entry.update(kept=False, reason=f"the drawing's area text of '{held}' holds the stair: the face stays whole")
            log.append(entry)
            return score
    if names_only and not new["excess"] < score["excess"]:
        reasons = []
    if reasons:
        cand["reason"] = "; ".join(reasons)
        kept.append(cand)
        entry.update(kept=True, reason=cand["reason"])
        log.append(entry)
        return new
    entry.update(kept=False, reason="considered, not needed")
    log.append(entry)
    return score


AREA_TEXT_AGREE = 0.15          # 12 Nov 2026: a printed area within this share of a face is that face's


def _area_text_holds(before: list, after: list, names: list) -> Optional[str]:
    """12 Nov 2026 (review of the reader targets, real18 L3: the Antre's own stair cut the 6.42 m2 Antre into 'Antre
    1.84' and 'Kat Holü 4.58'): the name of a label whose printed area agrees with its face before a separator
    (``AREA_TEXT_AGREE``) and not after: the drawing says the room holds what the separator would cut off; else None."""
    for b in names:
        a = getattr(b, "area_m2", None)
        if not a or a <= 0:
            continue
        f0 = next((f for f in before if _label_in(f, b)), None)
        f1 = next((f for f in after if _label_in(f, b)), None)
        if f0 is None or f1 is None:
            continue
        if abs(f0.area - a) <= AREA_TEXT_AGREE * a < abs(f1.area - a):
            return str(getattr(b, "name", "") or "")
    return None


OUTLINE_EDGE_MIN_M = 0.3       # an outline's run this long inside a shared face may separate it ...
OUTLINE_REACH_M = 0.3          # ... its ends carried on to the face's edge this far (a net outline drawn off the plaster)
OUTLINE_INSIDE_M = 0.01        # a run along the face's edge (an outline drawn on the wall face) separates nothing


def _reach(p, q, face) -> tuple[float, float]:
    """``p`` carried on away from ``q`` to the face's edge within ``OUTLINE_REACH_M`` (``p`` itself when none)."""
    n = math.dist(p, q)
    if n <= 0:
        return (round(p[0], 4), round(p[1], 4))
    u = ((p[0] - q[0]) / n, (p[1] - q[1]) / n)
    ray = LineString([p, (p[0] + u[0] * OUTLINE_REACH_M, p[1] + u[1] * OUTLINE_REACH_M)])
    hit = ray.intersection(face.exterior)
    d = min((Point(p).distance(h) for h in getattr(hit, "geoms", [hit]) if not h.is_empty), default=0.0)
    return (round(p[0] + u[0] * d, 4), round(p[1] + u[1] * d, 4))


def _outline_candidates(walls: list, openings: list, lines: list, names: list, outlines: list) -> list[dict]:
    """12 Nov 2026 (review B-r03-hol): the runs of the labelled rooms' own outlines (``outlines.labelled_outlines``:
    one room label inside, its printed area matched) inside a face two or more room names share, each at least
    ``OUTLINE_EDGE_MIN_M`` long, its two ends carried on to the face's edge (``OUTLINE_REACH_M``): the drawn boundary of
    a room the walls leave open, as ``{"kind": "outline_edge", "segments", "length", "outline"}`` (pure)."""
    from shapely.ops import linemerge

    shared = [f for f in faces(walls, openings, lines) if sum(1 for b in names if _label_in(f, b)) >= 2]
    out = []
    for poly in outlines:
        ring = LineString(list(poly.exterior.coords))
        name = next((b.name for b in names if _label_in(poly, b)), "")
        for f in shared:
            inter = ring.intersection(f.buffer(-OUTLINE_INSIDE_M))     # not along the face's own edge
            parts = [g for g in getattr(inter, "geoms", [inter]) if g.geom_type == "LineString"]
            if len(parts) > 1:
                merged = linemerge(parts)
                parts = [g for g in getattr(merged, "geoms", [merged]) if g.geom_type == "LineString"]
            for g in parts:
                if g.length < OUTLINE_EDGE_MIN_M:
                    continue
                pts = [tuple(q) for q in g.coords]
                pts[0] = _reach(pts[0], pts[1], f)
                pts[-1] = _reach(pts[-1], pts[-2], f)
                segs = [[pts[k], pts[k + 1]] for k in range(len(pts) - 1) if math.dist(pts[k], pts[k + 1]) > 1e-4]
                if segs:
                    out.append({"kind": "outline_edge", "segments": segs,
                                "length": round(sum(math.dist(*sg) for sg in segs), 4),
                                "outline": f"the drawn outline of '{name}' ({poly.area:.2f} m2, its printed area)"})
    return out


def _consider_chain(chain: dict, walls: list, openings: list, kept: list, names: list, stairs: list, log: list,
                    score: dict) -> dict:
    """Keep the segments of an outline run (``_outline_candidates``) as separators when together they lower the count
    of room names sharing a face (a drawn line: at any length); one log entry either way."""
    lines = [c["line"] for c in kept] + [sg for sg in chain["segments"]]
    new = _score(faces(walls, openings, lines), names, stairs)
    entry = {"kind": chain["kind"], "line": chain["segments"][0], "segments": chain["segments"],
             "length": chain["length"], "walls": [], "outline": chain["outline"]}
    if new["excess"] < score["excess"]:
        for sg in chain["segments"]:
            if any(max(min(math.dist(sg[0], c["line"][0]), math.dist(sg[0], c["line"][1])),
                       min(math.dist(sg[1], c["line"][0]), math.dist(sg[1], c["line"][1]))) <= 0.01 for c in kept):
                continue                                   # the edge two outlines share: one separator
            kept.append({"kind": "outline_edge", "line": sg, "length": round(math.dist(*sg), 4), "walls": [],
                         "reason": "two room names shared one face", "outline": chain["outline"]})
        entry.update(kept=True, reason="two room names shared one face")
        log.append(entry)
        return new
    entry.update(kept=False, reason="considered, not needed")
    log.append(entry)
    return score


def _face_candidates(walls: list[WallItem], gap_log: list[dict], openings: list) -> list[dict]:
    """End-to-face: a free end whose cast met no wall (real02's basement: the stair's wall points across the corridor
    at the kitchen door and the cast runs through the door gap) runs on along its axis to the first wall or opening
    within ``SEPARATOR_MAX_M``."""
    out = []
    union = None
    for e in gap_log:
        if e.get("kind") != "free_end" or e.get("gap_class") != "none":
            continue
        if union is None:
            union = bridged_union(walls, openings)
        (px, py), (dx, dy) = e["point"], e["direction"]
        start = (px + dx * CLOSE_M, py + dy * CLOSE_M)
        ray = LineString([start, (px + dx * SEPARATOR_MAX_M, py + dy * SEPARATOR_MAX_M)])
        hit = ray.intersection(union)
        if hit.is_empty:
            continue
        d = min(Point(start).distance(g) for g in getattr(hit, "geoms", [hit])) + CLOSE_M
        if d <= e["thickness"]:
            continue
        line = [(round(px, 4), round(py, 4)), (round(px + dx * d, 4), round(py + dy * d, 4))]
        out.append({"kind": "end_to_face", "line": line, "length": round(d, 4), "walls": [e.get("wall")]})
    return out


NEAREST_PER_END = 3              # the nearest walls tried from one free end


def _nearest_candidates(walls: list[WallItem], gap_log: list[dict], openings: list) -> list[dict]:
    """Free end to the nearest point of another wall (any direction, at most ``SEPARATOR_MAX_M``, the segment crossing
    no wall): the separator between two room names where the walls stop offset (a hall's stub and a kitchen corner)."""
    from shapely import STRtree
    from shapely.ops import nearest_points
    from shapely.prepared import prep

    polys = [wall_polygon(w) for w in walls]
    if not polys:
        return []
    tree = STRtree(polys)
    union = prep(bridged_union(walls, openings))
    out = []
    for e in gap_log:
        if e.get("kind") != "free_end":
            continue
        (px, py) = e["point"]
        pt = Point(px, py)
        t = float(e.get("thickness") or 0.1)
        # 3 Nov 2026 (real08's whole sheet: thousands of ends and walls): only the walls within reach, by the index
        near = [int(k) for k in tree.query(pt.buffer(SEPARATOR_MAX_M))]
        own = [k for k in near if polys[k].distance(pt) <= t / 2.0 + 0.05]
        cands = []
        for k in near:
            pg = polys[k]
            if k in own:
                continue
            d = pg.distance(pt)
            if not (t < d <= SEPARATOR_MAX_M):
                continue
            _a, q = nearest_points(pt, pg)
            seg = LineString([(px, py), (q.x, q.y)])
            inner = seg.interpolate(0.05, normalized=True), seg.interpolate(0.95, normalized=True)
            mid = LineString([(inner[0].x, inner[0].y), (inner[1].x, inner[1].y)])
            if union.intersects(mid):
                continue                                   # it runs through a wall
            cands.append((d, (round(q.x, 4), round(q.y, 4)), k))
        for d, q, k in sorted(cands)[:NEAREST_PER_END]:
            out.append({"kind": "end_to_nearest", "line": [(round(px, 4), round(py, 4)), q], "length": round(d, 4),
                        "walls": [e.get("wall"), k]})
    return out


def _candidates(walls: list[WallItem], gap_log: list[dict]) -> list[dict]:
    out = []
    for e in gap_log:
        if e.get("kind") == "end" and e.get("class") == "empty":
            line = [tuple(e["line"][0]), tuple(e["line"][1])]
            out.append({"kind": "end_to_wall", "line": line, "length": round(math.dist(*line), 4),
                        "walls": [e.get("free_wall"), e.get("hit_wall")]})
        elif e.get("kind") == "corridor" and e.get("class") == "empty":
            # round G2 (G2-4): a passage between two crossing walls on a wall's line parts the rooms on either side
            # where their labels need it, as an empty end gap does
            line = [tuple(e["line"][0]), tuple(e["line"][1])]
            out.append({"kind": "end_to_wall", "line": line, "length": round(math.dist(*line), 4),
                        "walls": [None, None]})
    ends = [e for e in gap_log if e.get("kind") == "free_end" and e.get("gap_class") in ("empty", "none")
            and not e.get("same_as_run_gap")]
    for i in range(len(ends)):
        for j in range(i + 1, len(ends)):
            a, b = ends[i], ends[j]
            if a.get("wall") == b.get("wall"):
                continue
            da, db = a["direction"], b["direction"]
            if abs(da[0] * db[1] - da[1] * db[0]) > 0.05:          # walls not parallel
                continue
            pa, pb = a["point"], b["point"]
            # Offset along the wall direction must be small (end faces on one perpendicular line).
            along = abs((pb[0] - pa[0]) * da[0] + (pb[1] - pa[1]) * da[1])
            if along > END_TO_END_ALIGN_M:
                continue
            across = abs(-(pb[0] - pa[0]) * da[1] + (pb[1] - pa[1]) * da[0])
            if across <= max(a["thickness"], b["thickness"]):
                continue
            # The line must touch both walls: for stubs pointing the same way it sits at the end of the shorter one,
            # for opposite stubs in the middle of their overlap (none -> no candidate).
            ea = pa[0] * da[0] + pa[1] * da[1]
            eb = pb[0] * da[0] + pb[1] * da[1]
            if da[0] * db[0] + da[1] * db[1] > 0:
                at = min(ea, eb)
            elif eb <= ea:
                at = (ea + eb) / 2.0
            else:
                continue
            off = ((pa[0] + pb[0]) / 2.0) * -da[1] + ((pa[1] + pb[1]) / 2.0) * da[0]
            mid_along = (da[0] * at - da[1] * off, da[1] * at + da[0] * off)
            n = (-da[1], da[0])
            sa = (pa[0] - mid_along[0]) * n[0] + (pa[1] - mid_along[1]) * n[1]
            sb = (pb[0] - mid_along[0]) * n[0] + (pb[1] - mid_along[1]) * n[1]
            lo, hi = sorted((sa, sb))
            ta = a["thickness"] / 2.0 if sa < sb else b["thickness"] / 2.0
            tb = b["thickness"] / 2.0 if sa < sb else a["thickness"] / 2.0
            p0 = (mid_along[0] + n[0] * (lo + ta), mid_along[1] + n[1] * (lo + ta))
            p1 = (mid_along[0] + n[0] * (hi - tb), mid_along[1] + n[1] * (hi - tb))
            line = [(round(p0[0], 4), round(p0[1], 4)), (round(p1[0], 4), round(p1[1], 4))]
            out.append({"kind": "end_to_end", "line": line, "length": round(math.dist(*line), 4),
                        "walls": [a.get("wall"), b.get("wall")]})
    return out


def _score(face_list: list[Polygon], names: list, stairs: list) -> dict:
    excess = 0
    stair_mixed = 0
    for f in face_list:
        n = sum(1 for b in names if _label_in(f, b))
        excess += max(0, n - 1)
        for s in stairs:
            c = s.center if hasattr(s, "center") else s["center"]
            if f.contains(Point(c)) and n > 0:
                stair_mixed += 1
    return {"excess": excess, "stair_mixed": stair_mixed}


def _separator_item(cand: dict, walls: list[WallItem], units_to_m: Optional[float] = None) -> OpeningItem:
    """The kept candidate as a virtual opening; its evidence names the walls its ends touch (found by geometry,
    because the gap log indexes the walls before the plot split)."""
    (x0, y0), (x1, y1) = cand["line"]
    touching = [w for w in walls if wall_polygon(w).distance(Point(x0, y0)) <= 0.01
                or wall_polygon(w).distance(Point(x1, y1)) <= 0.01]
    ref = touching[0] if touching else (walls[0] if walls else None)
    file_rel = ref.evidence.get("file", "") if ref else ""
    page = ref.evidence.get("page") if ref else None
    entity = "separator:" + "|".join(w.entity for w in touching)
    ev = B.evidence(file_rel, "derived", SEPARATOR_CONFIDENCE, page=page, entity=entity)
    ev["note"] = f"virtual separator ({cand['kind'].replace('_', '-')}, {cand['length']:.2f} m): {cand['reason']}" \
        + (f"; {cand['outline']}" if cand.get("outline") else "")
    angle = math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180.0
    box = [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]
    if units_to_m:
        box = [v / units_to_m for v in box]
    return OpeningItem(kind="opening", width=round(math.dist((x0, y0), (x1, y1)), 4),
                       center=(round((x0 + x1) / 2, 4), round((y0 + y1) / 2, 4)), rotation_deg=round(angle, 3),
                       box=[round(v, 4) for v in box], entity=entity, evidence=ev, virtual=True,
                       line=((x0, y0), (x1, y1)))


# --------------------------------------------------------------------------
# Unlabelled faces (§2.7.1)
# --------------------------------------------------------------------------

STAIR_FILL = 0.75                  # Milestone 11 (M8): a stair covering 3/4 of an unlabelled face makes it a stair room
STAIR_LABELS = {"turkish": "Merdiven", "english": "Stair"}


def stair_fill(face, stairs: list = ()) -> float:
    """The share of an unlabelled face the drawn stairs cover (their footprints: FurnitureItems or dicts)."""
    from shapely.geometry import box as sbox
    from shapely import affinity

    poly = face if isinstance(face, Polygon) else Polygon(face)
    if poly.area <= 0:
        return 0.0
    covered = 0.0
    for s in stairs:
        if hasattr(s, "center"):
            c, size, rot = s.center, s.size, s.rotation_deg
        else:
            c, size, rot = s["footprint"]["center"], s["footprint"]["size"], s["footprint"]["rotation_deg"]
        rect = affinity.rotate(sbox(c[0] - size[0] / 2.0, c[1] - size[1] / 2.0, c[0] + size[0] / 2.0,
                                    c[1] + size[1] / 2.0), float(rot), origin=(c[0], c[1]))
        covered += rect.intersection(poly).area
    return min(1.0, covered / poly.area)


def stair_room_label(face, stairs: list = (), turkish: bool = True) -> Optional[str]:
    """Milestone 11 (docs/milestone11.md §1.2 M8): the label of an unlabelled face the stair fills (>= ``STAIR_FILL``;
    real02's stair cores 0.9-1.0, real01's hall with its stair less: it stays a hall "Room"):
    "Merdiven" on a Turkish page, "Stair" else; None otherwise. The schema has no stair room type: the room stays a
    ``hall`` (``unlabelled_face_type``)."""
    if stair_fill(face, stairs) < STAIR_FILL:
        return None
    return STAIR_LABELS["turkish" if turkish else "english"]


DUCT_MAX_M2 = 0.5                  # 24 Nov 2026: an unlabelled face under this that no opening reaches is a duct (VOID)
VOID = "void"                      # ... its type: no room is made of it
DUCT_WINDOW_REACH_M = 0.15         # ... and no window within this of it (the light wells' and air shafts' reach)
LIGHT_WELL_MAX_M2 = 12.0           # 3 Nov 2026: a doorless face up to this size that windows of other rooms open onto
LIGHT_WELL_LABELS = ("Işıklık", "Light well")
# 21 Nov 2026 (the RC18 reader fix round, user OK; RC18 found real17's 'H.B 50/50' (0.5 x 0.5 m) and real09's 0.85 x
# 0.90 m shaft typed light wells): a doorless face that windows open onto is an AIR SHAFT (hava bacası, PAİY 32(3):
# from 0.60 x 0.60 m), not a light well (PAİY 32(2): from 1.50 m), when an air-shaft word stands in it or when it is
# this narrow (the diameter of its largest inscribed circle) and this small: no light well is drawn under 1.0 m
AIR_SHAFT_MAX_NARROW_M = 1.0
AIR_SHAFT_MAX_M2 = 1.5
AIR_SHAFT_LABELS = ("Hava Bacası", "Air shaft")
# 'H.B 50/50', 'HB 50x50', 'HAVA BACASI', 'havalandırma boşluğu', 'air shaft' (ASCII-folded lower case); a light-well
# word (AYDINLIK, IŞIKLIK) keeps the face a light well whatever its size: an undersized drawn light well is the
# drawing's (RC18 judges it)
AIR_SHAFT_WORD_RE = None            # compiled below (re is imported lazily by the helpers)
_AIR_SHAFT_PATTERN = (r"(?<![a-z0-9])(?:h\s*\.\s*b\b\.?|hb\s*\d{2,3}\s*[/x*]\s*\d{2,3}|hava\s*(?:bacasi|baca|boslugu)"
                      r"|havalandirma|air\s*shaft|vent(?:ilation)?\s*shaft)")
_LIGHT_WELL_PATTERN = r"(?<![a-z])(?:aydinlik|isiklik|aydinlatma|light\s*well|lightwell|lichthof)"


def _well_words():
    import re
    global AIR_SHAFT_WORD_RE
    if AIR_SHAFT_WORD_RE is None:
        AIR_SHAFT_WORD_RE = re.compile(_AIR_SHAFT_PATTERN)
    return AIR_SHAFT_WORD_RE, re.compile(_LIGHT_WELL_PATTERN)


def narrow_side(poly) -> float:
    """The diameter of the largest circle inside ``poly`` (the short side of a rectangle; pure)."""
    import shapely
    if poly is None or poly.is_empty:
        return 0.0
    return 2.0 * shapely.maximum_inscribed_circle(poly, 0.01).length


def well_kind(poly, texts: list = ()) -> tuple[str, str, Optional[str]]:
    """``(kind, reason, word)`` of a doorless face windows open onto (pure; 21 Nov 2026, the RC18 fix round):

    - ``room``: a room word of another type is drawn inside it (``texts``: ``[(text, (x, y))]`` building metres, any
      layer; real11's 'YUKLUK', a bedding closet, on the stair layer): the face is that room, never a well (a label
      goes to the space it sits in); ``word`` is the text;
    - ``light_well``: a light-well word is drawn inside it, or it is too large for an air shaft;
    - ``air_shaft``: an air-shaft word is drawn inside it, or it is narrower than ``AIR_SHAFT_MAX_NARROW_M`` and at
      most ``AIR_SHAFT_MAX_M2`` (real17's H.B 50/50, real09's 0.85 x 0.90 m shaft)."""
    from wenart.ingest.generic import labels as LB

    air_re, well_re = _well_words()
    inside = [(str(t), q) for t, q in texts or () if poly.buffer(0.05).contains(Point(q))]
    folded = [(" ".join(B.fold_ascii(t).lower().split()), t) for t, _q in inside]
    for f, t in folded:
        if well_re.search(f):
            return "light_well", f"'{t.strip()}' drawn inside it", t
    for f, t in folded:
        if air_re.search(f):
            return "air_shaft", f"'{t.strip()}' drawn inside it", t
    for f, t in folded:
        kind = LB.sense_word(t)
        rtype, _ext = LB.room_type_for(t)
        if kind in ("closet", "technical", "lift") or rtype not in ("other", "unknown", "hall", "shaft"):
            return "room", f"'{t.strip()}' drawn inside it names a {kind or rtype}", t
    narrow = narrow_side(poly)
    if narrow < AIR_SHAFT_MAX_NARROW_M and poly.area <= AIR_SHAFT_MAX_M2 + 1e-9:
        return "air_shaft", (f"{narrow:.2f} m across and {poly.area:.2f} m2: an air shaft's size (no light well is "
                             f"drawn under {AIR_SHAFT_MAX_NARROW_M:.1f} m across; PAİY 32(2) asks 1.50 m)"), None
    return "light_well", f"{narrow:.2f} m across", None


def _wall_view(w) -> dict:
    s, e, t = (w["start"], w["end"], w["thickness"]) if isinstance(w, dict) else (w.start, w.end, w.thickness)
    return {"id": "", "level_id": None, "start": list(s), "end": list(e), "thickness": float(t or 0.0)}


def twin_band_window(opening: OpeningItem, walls: list, openings: list) -> bool:
    """12 Nov 2026 (round-2 review, F6: real11's light well became an unknown room by a gap read on a second wall in
    the band of the wall that holds its window; the twin merge after the rooms dropped it, the room type stayed):
    whether a door or opening lies on a wall read inside another wall's band (``twin_walls.twin_of``) where a window of
    that other wall covers at least ``twin_walls.SAME_OPENING_SHARE`` of it: one opening read twice, the window."""
    from wenart.ingest.generic import twin_walls as TW

    k = host_wall(opening, walls)
    if k is None:
        return False
    mine = _wall_view(walls[k])
    rot = math.radians(opening.rotation_deg)
    ux, uy = math.cos(rot), math.sin(rot)
    lo = -float(opening.width) / 2.0
    for j, w in enumerate(walls):
        if j == k:
            continue
        other = _wall_view(w)
        if not (TW.twin_of(mine, other) or TW.twin_of(other, mine)):
            continue
        for o in openings:
            if o is opening or o.kind != "window" or host_wall(o, walls) != j:
                continue
            c = (o.center[0] - opening.center[0]) * ux + (o.center[1] - opening.center[1]) * uy
            cover = min(-lo, c + float(o.width) / 2.0) - max(lo, c - float(o.width) / 2.0)
            if cover >= TW.SAME_OPENING_SHARE * float(opening.width) - 1e-6:
                return True
    return False


# 23 Nov 2026 (UL369; real10 L-1, the user: "fix the light well"): a wall read in two layers, two parallel walls whose
# bands touch (within ``STACK_GAP_M``; real10's 0.32 m wall between the bathrooms and the light slot read as the
# bathrooms' 0.16 m wall and a 0.16 m layer of the slot's plaster beside it), holds one opening through both layers: an
# untyped gap of one layer that windows of the other layer face (each lying at least half within it, together covering
# ``STACK_SHARE`` of it) is those windows read again, no door, and they open onto the face beyond it.
STACK_GAP_M = 0.02
STACK_SHARE = 0.5


def stacked_windows(opening: OpeningItem, walls: list, openings: list) -> list:
    """The windows of a parallel wall standing flush against the wall that holds the untyped ``opening`` that face it
    (module comment above; pure), or []. Only a gap of kind ``opening`` (a door is never another layer's window)."""
    if opening.kind != "opening":
        return []
    k = host_wall(opening, walls)
    if k is None:
        return []
    mine = _wall_view(walls[k])
    rot = math.radians(opening.rotation_deg)
    ux, uy = math.cos(rot), math.sin(rot)
    lo, hi = -float(opening.width) / 2.0, float(opening.width) / 2.0
    (sx, sy), (ex, ey) = mine["start"], mine["end"]
    length = math.hypot(ex - sx, ey - sy)
    if length <= 1e-9:
        return []
    nx, ny = -(ey - sy) / length, (ex - sx) / length
    out, spans = [], []
    for j, w in enumerate(walls):
        if j == k:
            continue
        other = _wall_view(w)
        (ox, oy), (qx, qy) = other["start"], other["end"]
        olen = math.hypot(qx - ox, qy - oy)
        if olen <= 1e-9 or abs((qx - ox) / olen * nx + (qy - oy) / olen * ny) > math.sin(math.radians(3.0)):
            continue                         # not parallel
        apart = abs(((ox + qx) / 2.0 - sx) * nx + ((oy + qy) / 2.0 - sy) * ny)
        if abs(apart - (mine["thickness"] + other["thickness"]) / 2.0) > STACK_GAP_M:
            continue                         # the bands do not touch
        for o in openings:
            if o is opening or o.kind != "window" or host_wall(o, walls) != j:
                continue
            c = (o.center[0] - opening.center[0]) * ux + (o.center[1] - opening.center[1]) * uy
            w0, w1 = c - float(o.width) / 2.0, c + float(o.width) / 2.0
            cover = min(hi, w1) - max(lo, w0)
            if cover >= 0.5 * float(o.width) - 1e-6:
                out.append(o)
                spans.append((max(lo, w0), min(hi, w1)))
    total, reach = 0.0, lo
    for s0, s1 in sorted(spans):
        if s1 > reach:
            total += s1 - max(s0, reach)
            reach = s1
    return out if out and total >= STACK_SHARE * float(opening.width) - 1e-6 else []


def unlabelled_face_type(face, walls: list, openings: list, stairs: list = (), others: Optional[list] = None,
                         texts: list = ()) -> tuple[str, str]:
    """``("hall", reason)`` when an unlabelled face holds a stair or touches >= 2 doors/openings, else
    ``("unknown", reason)``. The room stays ``unverified`` either way.

    21 Nov 2026 (the RC18 fix round): a doorless face that windows open onto is judged by ``well_kind`` with the
    drawing's ``texts`` inside it (``[(text, (x, y))]``, any layer): an air shaft (reason ``air shaft: ...``), a
    light well (``light well: ...``), or the room a word drawn in it names (``storage``, ``wc`` ...: reason ``named:
    ...``; ``named_face_label`` gives its label).

    Fix round after P6b (23 Oct 2026), review: a gap that lost its window for want of glass (an unverified opening,
    evidence rule ``no_glass``, ``openings._opening``) counts as the window it was read as before, not as a door:
    real03's lift shaft behind its two 1.09 m lift doors stays 'unknown' (as in P6b), so the layout does not furnish
    it. The reason names the gaps left out (never silent)."""
    poly = face if isinstance(face, Polygon) else Polygon(face)
    for s in stairs:
        c = s.center if hasattr(s, "center") else s["center"]
        if poly.contains(Point(c)):
            return "hall", "unlabelled face holding the stair"
    touching = glassless = twins = 0
    through: list = []                   # 23 Nov 2026 (UL369): the other layer's windows behind a gap of this face
    n_stacked = 0
    for o in openings:
        if o.kind == "window":
            continue
        p = opening_polygon(o, walls)
        if p is None or p.distance(poly) > 0.02:
            continue
        if (o.evidence or {}).get("rule") == "no_glass":
            glassless += 1
        elif twin_band_window(o, walls, openings):
            twins += 1                   # 12 Nov 2026 (round-2 review, F6): the window of the wall it lies in
        elif (behind := stacked_windows(o, walls, openings)):
            n_stacked += 1               # 23 Nov 2026 (UL369): one opening through a wall read in two layers
            through += [w for w in behind if w not in through]
        else:
            touching += 1
    left_out = f" ({glassless} gap(s) without glass not counted as doors)" if glassless else ""
    if twins:
        left_out += (f" ({twins} gap(s) on a wall read inside another wall's band, where that wall's window is, not "
                     f"counted as doors)")
    stack_note = (f" ({n_stacked} gap(s) in a layer of a wall read in two layers, facing {len(through)} window(s) "
                  f"of the other layer, not counted as doors)") if n_stacked else ""
    left_out += stack_note
    # 3 Nov 2026 (real09, user: the space beside the bathroom is "a light well (ışıklık)"): a small face no door
    # reaches that the windows of other rooms open onto is a light well (open to the sky, no room)
    if touching == 0 and poly.area <= LIGHT_WELL_MAX_M2:
        onto = 0
        for o in openings:
            if o.kind != "window":
                continue
            p = opening_polygon(o, walls)
            if p is None or (p.distance(poly) > 0.02 and o not in through):
                continue
            if others is None or any(g is not face and not g.equals(poly) and p.buffer(0.15).intersects(g)
                                     for g in others):
                onto += 1
        if onto:
            kind, why, word = well_kind(poly, texts)
            if kind == "room":
                from wenart.ingest.generic import labels as LB
                rtype, _ext = LB.room_type_for(word)
                if LB.sense_word(word) == "closet" or rtype in ("other", "unknown", "hall"):
                    rtype = "storage"
                return rtype, (f"named: a face of {poly.area:.2f} m2 that no door reaches and {onto} window(s) of "
                               f"other rooms open onto is no light well: {why} (a label goes to the space it sits in) "
                               f"|{word.strip()}")
            if kind == "air_shaft":
                return "shaft", (f"air shaft: a face of {poly.area:.2f} m2 that no door reaches and {onto} window(s) "
                                 f"of other rooms open onto, {why} (hava bacası, no light well){stack_note}")
            return "shaft", (f"light well: a face of {poly.area:.2f} m2 that no door reaches and {onto} window(s) of "
                             f"other rooms open onto (ışıklık; {why}){stack_note}")
    if poly.area < DUCT_MAX_M2 and touching == 0 and not glassless and not twins and not n_stacked \
            and not any(t and str(t).strip() and poly.contains(Point(q)) for t, q in texts) \
            and not any((p := opening_polygon(o, walls)) is not None and p.buffer(DUCT_WINDOW_REACH_M).intersects(poly)
                        for o in openings):
        # 24 Nov 2026 (dataset bench: the duct boxes and leaf cavities the face-pair reader no longer fills with wall,
        # walls.drop_hole_pairs): a face smaller than any room that no door, window or opening reaches and that holds
        # no word is a duct in the walls, never a room (``rooms.derive_rooms`` and ``core.face_table`` leave it out);
        # an air shaft or light well that windows open onto, or one a word names (real03's 'H.B'), is judged above
        return VOID, f"duct: an unlabelled face of {poly.area:.2f} m2 (under {DUCT_MAX_M2} m2) that no opening reaches"
    if touching >= 2:
        return "hall", f"unlabelled face touching {touching} doors/openings{left_out}"
    # 3 Nov 2026 (real10, user: "red sections are small closets (small rooms with a door to store some stuff
    # inside)"): a small face with one door and no window is a closet (storage)
    if touching == 1 and CLOSET_M2[0] <= poly.area <= CLOSET_M2[1]:
        windows = 0
        for o in openings:
            if o.kind != "window":
                continue
            p = opening_polygon(o, walls)
            if p is not None and p.distance(poly) <= 0.02:
                windows += 1
        # 27 Nov 2026 (audit fix round 5a, R21; real15's shower cell with its tray and 'E.ŞOFBEN' became 'Depo'): a
        # small walled face with a shower or bath word in it is a wet cell of the room it opens into, never storage.
        # 28 Nov 2026 (fix-up decision, WET-1 / GENERAL-7): only a shower or bath word ('DUŞ', 'DUŞAKABİN', 'DUŞ
        # TEKNESİ', 'KÜVET') makes a shower cell; a toilet word ('WC', 'KLOZET') a WC; a boiler, water-heater or drain
        # word ('KOMBİ', 'BOYLER', 'TERMOSİFON', 'ŞOFBEN' alone, 'SÜZGEÇ') a technical closet, a laundry word a
        # laundry: never a 'Duş' (a drawn shower or toilet in it makes it a wet cell after the furniture is read,
        # ``furniture.infer``)
        inside = [str(t) for t, q in texts or () if t and poly.buffer(0.05).contains(Point(q))]
        for rx, rtype, what in ((SHOWER_WORD_RE, "bathroom", "wet cell"), (TOILET_WORD_RE, "wc", "wc cell"),
                                (LAUNDRY_WORD_RE, "other", "laundry cell"),
                                (HEATER_WORD_RE, "technical", "technical cell")):
            word = next((t for t in inside if rx.search(B.fold_ascii(t).upper())), None)
            if word is None or (windows and rtype in ("technical", "other")):
                continue
            return rtype, (f"{what}: a face of {poly.area:.2f} m2 with one door and the word '{word.strip()}' in it "
                           f"(of the room it opens into, never storage)")
        if windows == 0:
            return "storage", (f"closet: a face of {poly.area:.2f} m2 with one door and no window (a small room to "
                               f"store things)")
    return "unknown", f"unlabelled face touching {touching} door/opening{left_out}"


CLOSET_M2 = (0.3, 3.5)
CLOSET_LABELS = ("Depo", "Closet")
# 28 Nov 2026 (round 5a fix-up, WET-1 / GENERAL-7): the words of a small cell, by what they make it
SHOWER_WORD_RE = re.compile(r"(?<![A-Z])(?:DUS(?:U|AKABIN\w*|\s*KABIN\w*|\s*TEKNE\w*)?|KUVET\w*|SHOWER\w*|DUSCHE|"
                            r"BATH\s*TUB|BADEWANNE)(?![A-Z])")
TOILET_WORD_RE = re.compile(r"(?<![A-Z])(?:WC|KLOZET\w*|PISUAR\w*|TOILET\w*)(?![A-Z])")
LAUNDRY_WORD_RE = re.compile(r"(?<![A-Z])(?:CAMASIR\w*|LAUNDRY|UTILITY|WASCHKUCHE)(?![A-Z])")
HEATER_WORD_RE = re.compile(r"(?<![A-Z])(?:E\.?\s*)?(?:SOFBEN|KOMBI|BOYLER|TERMOSIFON|SUZGEC|KAZAN|BOILER|HEATER|"
                            r"DRAIN)(?![A-Z])")
WET_CELL_LABELS = ("Duş", "Shower")
CELL_LABELS = {"wet cell": ("Duş", "Shower"), "wc cell": ("WC", "WC"), "laundry cell": ("Çamaşırlık", "Laundry"),
               "technical cell": ("Teknik Hacim", "Technical room")}


def wet_cell_label(reason: Optional[str], turkish: bool) -> Optional[str]:
    """The label of a face ``unlabelled_face_type`` found a wet, WC, laundry or technical cell (else None)."""
    for what, names in CELL_LABELS.items():
        if reason and reason.startswith(what):
            return names[0] if turkish else names[1]
    return None


def closet_label(reason: Optional[str], turkish: bool) -> Optional[str]:
    """The label of a face ``unlabelled_face_type`` found a closet (else None)."""
    if reason and reason.startswith("closet"):
        return CLOSET_LABELS[0] if turkish else CLOSET_LABELS[1]
    return None


def light_well_label(reason: Optional[str], turkish: bool) -> Optional[str]:
    """The label of a face ``unlabelled_face_type`` found a light well, an air shaft (21 Nov 2026) or named by a word
    drawn inside it (else None)."""
    if reason and reason.startswith("light well"):
        return LIGHT_WELL_LABELS[0] if turkish else LIGHT_WELL_LABELS[1]
    if reason and reason.startswith("air shaft"):
        return AIR_SHAFT_LABELS[0] if turkish else AIR_SHAFT_LABELS[1]
    return named_face_label(reason)


def named_face_label(reason: Optional[str]) -> Optional[str]:
    """The word drawn inside a face ``unlabelled_face_type`` named by it (reason ``named: ... |<word>``), else None."""
    if reason and reason.startswith("named:") and "|" in reason:
        word = reason.rsplit("|", 1)[1].strip()
        return " ".join(w[:1].upper() + w[1:].lower() for w in word.split()) or None
    return None
