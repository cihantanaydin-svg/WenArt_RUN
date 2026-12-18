"""Labelled outdoor spaces and the drawn site symbols (26 Oct 2026; CLAUDE.md: every fix a rule for every project).

Why: real06's DWG labels a "VERANDA 22,80m²" in the inner corner of its L-shaped ground floor and a "BALKON 11,80m²"
over it on the upper floor; neither has walls around it, so the reading recorded both as label-only site areas
(``polygon: null``) and nothing was built: the 2.95 m garden door and the house's door opened onto a stepped entrance
platform, the upper doors into the air. The user: "the issue is not just veranda; think to solve issues like
veranda". The same reading left real06's 42 drawn site symbols (grid bubbles, columns, sills, level marks, the
veranda's steps) untyped: nothing said what they were.

What (pure; every item ``inferred`` with its evidence and listed in ``level_inference.inferred``; the drawn values
stay):

- ``space_kind``: one vocabulary table (``SPACE_WORDS``: Turkish, English, German, French) of the labelled outdoor
  spaces: veranda, porch (sundurma), loggia, winter garden (kış bahçesi), pergola (çardak), balcony (balkon),
  terrace (teras), deck, patio, courtyard (avlu); each with its cover (``roof`` a light roof on posts, ``glass``,
  ``pergola``, ``building`` (a loggia under the floor above), None open). Parking, pool and garden words are not
  spaces (their own rules build them).
- ``stated_area``: the area written with the label (``22,80m²``, ``24 m2``, ``110 sq ft``).
- ``close_region`` (the reading, page metres): the region the label sits in, closed from the drawn strokes around
  it (``read_outline``): one pass per layer (a layer named for an outdoor space first, then by stroke count, then
  all layers together; hatches, texts, dimensions, doors, furniture, axes and level marks never), the building's
  facade (the walls' outline) as a boundary, every free stroke end bridged to the next stroke or free end within
  ``SPACE["gap_m"]`` (a column between two edge lines, an edge line that stops short of the facade); the face that
  holds the label and whose area is nearest the stated area (within ``area_tol``) wins; without a stated area only a
  layer named for an outdoor space may close it. ``drawn_steps``: parallel lines outside an edge of the face at a
  tread's spacing are its drawn steps.
- ``rectangle_space``: no closed region: a rectangle in the inner corner the label sits in (both facades its sides,
  the label at its centre), else against the nearest facade (the label at its centre, as deep as twice the label's
  distance); scaled to the stated area; the building cut out.
- ``outdoor_spaces``: one record per labelled space that no room and no built surface holds, on every level
  (``site.outdoor_spaces``): its polygon and method, the doors that open onto it, its floor level (a level mark
  inside it, else the doors' thresholds, else its level's floor), ``elevated`` (over ``elevated_min`` above the
  ground: a slab with a guard on its open edges, no base walls or steps), its drawn steps, its drawn columns and its
  ``roof`` (``roof_plan``: the part no floor or space above covers, a light roof, glass roof or pergola at the floor
  line of the level above (else its level's eaves), falling ``roof_fall`` away from the facade, kept under the
  windows above; drawn columns as posts, an inferred post at every open corner more than ``post_reach`` from a
  support). The site build makes them platforms (``wenart.blender.site.platforms``), the entrances use them
  (``wenart.levels.model``: a door onto a space has no steps of its own; the space's steps lead down).
- 27 Oct 2026 (``mark_roof_cover``, ``ROOF_COVER``): a space mostly under the building's drawn roof outline (a roof
  plan's eaves loop over a balcony) is covered by that roof (``cover`` ``roof``, ``cover_source`` ``building_roof``,
  ``cover_reason``); ``roof_plan`` leaves the part under the drawn roof out of a light roof and records a lower roof
  the roof plan draws over the rest (``roof.drawn``).
- ``type_site_decor``: every drawn site symbol is typed (``inferred_as`` with the reason): by its layer or block
  name first (``DECOR_WORDS``: axis bubbles, columns, sills, level marks, doors, annotation, lamps, bollards, posts,
  planters, outdoor-space details, steps, hatches, walls, furniture, cars; plant words make it vegetation), then by
  its shape: a circle on the extension of a wall axis (three or more) is a grid bubble, a circle of at least
  ``plant_min_m`` across is a tree (CLAUDE.md vegetation rule: a row of >= 5 equal circles is a hedge, single
  symbols are trees, a crown under 1.5 m radius a shrub; built by the Milestone 13 vegetation), anything else stays
  unbuilt with its reason.
"""
from __future__ import annotations

import copy
import math
import re
from typing import Optional, Sequence

# 27 Nov 2026 (audit O1): the text helpers from ``wenart.textfold``, not ``wenart.building`` (jsonschema): the architect's
# actions (``act_cover_space``) call this module inside Blender's own Python
from wenart import textfold as B
from wenart import geometry as G
from wenart.levels.columns import join_stacked_posts
from wenart.levels.rules import BUILTIN_PARAMS as _R
from wenart.reading_agent import BUILTIN as _RA_BUILTIN      # round S3: the typical strip areas are round R7's ``strip_area_m2`` (one source)
from wenart.drawn import keep_drawn

# --------------------------------------------------------------------------
# Vocabulary
# --------------------------------------------------------------------------

# (kind, cover, pattern on fold_ascii lower text). Turkish words match at a word start (inflected forms:
# "balkonu", "terası"); English, German and French words as whole words. The first hit wins (a winter garden before
# a garden word, a porch before a terrace).
SPACE_WORDS: tuple[tuple[str, Optional[str], str], ...] = (
    ("winter_garden", "glass", r"\b(kis bahce|winter ?gardens?\b|wintergarten|jardin d.?hiver|conservatory\b|"
                               r"sun ?room\b|sera\b)"),
    ("veranda", "roof", r"\b(veranda|verandah)"),
    # 4 Nov 2026 (real11: 'GİRİŞ SAÇAK', the entrance canopy, and its projection 'GİRİŞ SAÇAK İZDÜŞÜMÜ' on the plan
    # below, left every level out as a room label outside the walls): a canopy or eaves label (saçak, canopy, auvent,
    # marquise, pensilina) names a roofed outdoor space at a door, never a room; 'saçak alti' is matched on folded text
    # 13 Dec 2026 (round S7, real13: the canopy label became a 25 m² roofed porch with a deck 8 m up, and a deck at the
    # ground): a canopy is a roof over the door it stands in front of, never a floor (``canopy_space``)
    ("canopy", "roof", r"\b(vordach\b|saca[kg]|canopy\b|canopies\b|eaves\b|auvent\b|marquise\b|marquesina\b|pensilina\b|"
                       r"tettoia\b)"),                                                       # saçak, saçağı (real13)
    ("porch", "roof", r"\b(sundurma|portik|porch(es)?\b|portico\b|porche\b)"),
    ("loggia", "building", r"\b(loggia|lodzi|lojya)"),
    ("pergola", "pergola", r"\b(pergola|cardak|kameriye)"),
    ("balcony", None, r"\b(balkon|balcony\b|balconies\b|balcon\b)"),
    ("terrace", None, r"\b(teras|terrace|terrasse|terraza|terrazza|dachterrasse|sit ?out\b|otla\b|guneslenme)"),
    ("deck", None, r"\b(deck\b|decks\b|sundeck\b|guverte)"),
    ("patio", None, r"\b(patio\b|patios\b)"),
    ("courtyard", None, r"\b(avlu|courtyard\b|innenhof\b)"),
)
# 13 Dec 2026 (round S7, real13's 'GEZİLEMEYEN TERAS': "terrace that cannot be walked" was built as a 2.5 m stone platform
# with railings and an outside stair): words that say nobody walks the space; folded text, a Turkish word at a word start
# (inflected), the others as whole words. A space of a kind in ``NON_WALKABLE_KINDS`` with one of them is a roof surface.
NON_WALKABLE_WORDS: tuple[str, ...] = (
    r"\b(gezilemey|gezilemez|girilemey|girilemez|erisilemey|erisilemez|ulasilamay|kullanima kapali)",
    r"\b(non[- ]?walkable|not walkable|unwalkable|non[- ]?accessible|not accessible|inaccessible)\b",
    r"\b(nicht begehbar|unbegehbar|nicht zugaenglich|nicht betretbar)\b",
    r"\b(non praticable|non praticabile|non accessible|inaccessible)\b",
    r"\b(no transitable|no accesible|inaccesible|non calpestabile|non accessibile|inaccessibile)\b",
)
NON_WALKABLE_KINDS = ("terrace", "balcony", "deck", "patio")
_NON_WALKABLE_RE = [re.compile(p) for p in NON_WALKABLE_WORDS]
# Words that name something else outdoors (built by their own rules): parking, pools, gardens and lawns.
NOT_SPACE_RE = re.compile(r"\b(otopark|park yeri|garaj|car porch|carport|parking|garage|stellplatz|havuz|pool|piscine|"
                          r"schwimmbad)\b")
_SPACE_RE = [(kind, cover, re.compile(p)) for kind, cover, p in SPACE_WORDS]
# Layer names that say a stroke draws an outdoor space's edge (the closing pass tries these layers first).
SPACE_LAYER_RE = re.compile(r"(BALKON|BALCON|TERAS|TERRAC|VERANDA|SUNDURMA|PORCH|DECK|PATIO|LOGGIA|PERGOLA|AVLU)")

# Layers that never close a space: hatches, texts, dimensions, doors and windows, furniture, axes, level marks,
# sections, plants (upper-case folded words; keys of up to three letters only as a whole word).
# Round S15 (17 Dec 2026): a drawn rectangle (``drawn_rectangle``) leans on any layer that is no annotation (``layer_annotation``) and, with a printed
# area, on object layers too (``layer_object``); both classes come from the shared layer table (``layer_names.ROLES``), not from words of this module.
SKIP_LAYER_WORDS = ("TARAMA", "HATCH", "YAZI", "TEXT", "ANNO", "DIM", "OLCU", "KOTA", "KOT", "LEVEL", "KAPI", "DOOR",
                    "PENCERE", "WINDOW", "TEFRIS", "MOBILYA", "FURN", "AKS", "AXIS", "GRID", "KESIT", "SECTION",
                    "AGAC", "TREE", "PLANT", "BITKI", "PEYZAJ")

SPACE = {
    "area_tol": 0.15,          # a closed region within 15 % of the stated area is the space
    "gap_m": 0.5,              # free stroke ends are bridged up to this (a column, a short stop at the facade)
    "reach_min": 4.0, "reach_max": 15.0,   # strokes within this of the label (2.5 x the side of the stated area)
    "reach_grow": (6.0, 8.0),  # 19 Nov 2026 (review A4, A4FC-3): with no stated area, these next when nothing closes
    "min_area": 1.5, "max_area": 400.0,
    "label_reach_m": 1.5,      # a built surface or room this close to the label already holds it
    "door_probe": 0.3,         # a door opens onto a space when its probe (this far out of the face) is on it
    "door_reach": 0.3,         # ... or this close to it
    "door_level_tol": 0.2,     # ... and its threshold is this close to the space's floor
    "mark_reach": 0.3,
    "elevated_min": 1.5,       # a space this far above the ground under it is a slab with a guard
    "slab_t": 0.20,            # an elevated space's slab
    "roof_t": 0.18, "roof_fall": 0.02, "min_clear": 2.3, "sill_gap": 0.15, "eaves_extra": 0.20,
    "post_reach": 1.5,         # an open roof corner farther than this from a support gets a post
    "post_span": 4.0,          # posts along an open edge at most this far apart
    "post_size": 0.15,
    "column_reach": 0.4,       # a drawn column this close to a space supports it
    "rect_reach": 8.0,         # the rectangle fallback looks for a facade this close to the label
    "rect_depth": (1.2, 6.0),  # its depth range (twice the label's distance, clamped)
    "rect_width": 3.0,         # its width with no stated area and no door
    "corner_dot": 0.15,        # two facade edges this close to perpendicular make an inner corner ...
    "corner_gap": 0.5,         # ... when their lines meet this close to both
    "tread": (0.22, 0.45),     # drawn steps: parallel lines at a tread's spacing outside an edge
    "plant_min_m": 0.3,        # a circle symbol at least this wide may be a plant
    "axis_tol": 0.03, "axis_min": 3,
    "overlap_m2": 0.25,        # a space reaching this far into the level's wall outline gets the building cut out
    "flush_m": 0.15,           # a space at most this far over the garden needs no steps (site.PLATFORM level_tol)
    "railing_height_m": _R["railing_height_m"],      # round R5 (cause 5): the height of a railing edge (one source: ``rules.BUILTIN_PARAMS`` = defaults.yaml levels:)
    "railing_facade_min_m": _R["railing_facade_min_m"],   # ... a face closes on single lines only where this much of its ring runs along the building's outline
    "partner_gap_m": tuple(_R["partner_gap_m"]), "partner_overlap_m": _R["partner_overlap_m"],   # ... a line with a parallel partner this far away (the other face of a wall) is no single line (= reading_check.PAIR_*)
    # round S3 (13 Dec 2026): the outer-line pass (``_close_outer``) and the slab clip of the inner-corner rectangle
    "outer_line_gap_m": _R["outer_line_gap_m"],              # free ends of the slab's outer line are bridged up to this
    "outer_line_area_tol": _R["outer_line_area_tol"],        # the closed region is `confirmed` within this share of the written area
    "outer_line_area_max_off": _R["outer_line_area_max_off"],   # ... kept as `differs` (drawn geometry beats the text) up to this share
    # ... with no written area: the typical area (m2) of each strip kind (balcony, porch): ONE source with round R7's ``strip_area_m2``
    # (``reading_agent.BUILTIN`` = defaults.yaml ``reading_agent:``); any other kind (terrace, veranda ...) has no typical size and needs a written area
    "outer_line_unstated_m2": {k: tuple(v) for k, v in _RA_BUILTIN["strip_area_m2"].items()},
    # round S15 (17 Dec 2026): the drawn rectangle of an outdoor space (``drawn_rectangle``) and its printed-area check (levels.rules.BUILTIN_PARAMS = defaults.yaml levels:)
    "outdoor_area_tol": _R["outdoor_area_tol"], "rect_side_cover": _R["rect_side_cover"], "rect_ends_cover": _R["rect_ends_cover"], "rect_sides_min": _R["rect_sides_min"],
    "rect_sides_min_candidate": _R["rect_sides_min_candidate"], "rect_finish_max": _R["rect_finish_max"], "rect_object_unstated_kinds": tuple(_R["rect_object_unstated_kinds"]), "rect_short_lines_max": _R["rect_short_lines_max"],
    "rect_snap_m": _R["rect_snap_m"], "rect_axis_tol": _R["rect_axis_tol"], "rect_facade_overlap_max": _R["rect_facade_overlap_max"],
    "rect_coords_max": _R["rect_coords_max"], "rect_min_side_m": _R["rect_min_side_m"], "rect_max_side_m": _R["rect_max_side_m"],
    "rect_lean_m": _R["rect_lean_m"], "outline_candidate_band": _R["outline_candidate_band"],
    "outline_candidates_max": _R["outline_candidates_max"],
    "rect_unstated_m2": {k: tuple(v) for k, v in _R["rect_unstated_m2"].items()},
    "slab_box_tol_m": _R["slab_box_tol_m"],                # an inner-corner rectangle is cut to the oriented bounding box of the outline widened by this
    # round S7 (13 Dec 2026): a canopy is a roof over its door (``canopy_space``); levels.rules.BUILTIN_PARAMS = defaults.yaml levels:
    "canopy_door_reach_m": _R["canopy_door_reach_m"], "canopy_depth_m": _R["canopy_depth_m"],
    "canopy_depth_min_m": _R["canopy_depth_min_m"], "canopy_depth_max_m": _R["canopy_depth_max_m"],
    "canopy_side_m": _R["canopy_side_m"], "canopy_head_gap_m": _R["canopy_head_gap_m"],
    "canopy_label_margin_m": _R["canopy_label_margin_m"],
    "canopy_storey_reach_m": _R["canopy_storey_reach_m"], "canopy_door_height_m": _R["canopy_door_height_m"],
    "canopy_min_area_m2": _R["canopy_min_area_m2"], "canopy_open_edge_m": _R["canopy_open_edge_m"],
    "canopy_mark_reach_m": _R["canopy_mark_reach_m"], "canopy_slab_max_m": _R["canopy_slab_max_m"],
    "canopy_span_reach_m": _R["canopy_span_reach_m"], "canopy_span_max_m": _R["canopy_span_max_m"], "canopy_wing_m": _R["canopy_wing_m"], "roof_surface_support_min": _R["roof_surface_support_min"],
    "roof_surface_parapet_m": _R["roof_surface_parapet_m"], "roof_surface_parapet_t_m": _R["roof_surface_parapet_t_m"],
}


def fold(text) -> str:
    return " ".join(B.fold_ascii(str(text or "")).split())


def space_kind(label) -> Optional[dict]:
    """``{"kind", "cover", "word"}`` of an outdoor-space label (``SPACE_WORDS``), or None (not a space, or a parking,
    pool or garage word)."""
    text = fold(label)
    if not text or NOT_SPACE_RE.search(text):
        return None
    for kind, cover, pattern in _SPACE_RE:
        m = pattern.search(text)
        if m:
            out = {"kind": kind, "cover": cover, "word": m.group(0).strip(), "walkable": True}
            if kind in NON_WALKABLE_KINDS:
                nw = next((r.search(text) for r in _NON_WALKABLE_RE if r.search(text)), None)
                if nw is not None:
                    out.update(walkable=False, not_walkable_word=nw.group(0).strip())
            return out
    return None


AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(m²|m2|m\^2|sqm|qm|sq\.? ?ft|sft|ft²|ft2)(?![a-z])", re.I)
SQFT_M2 = 0.09290304


def parse_area(text) -> Optional[float]:
    """The area written in a text (m², or sq ft converted), or None."""
    m = AREA_RE.search(str(text or "").replace(" ", " "))
    if not m:
        return None
    value = float(m.group(1).replace(",", "."))
    unit = m.group(2).lower()
    if "ft" in unit:
        value *= SQFT_M2
    return round(value, 3) if value > 0 else None


def stated_area(area: dict) -> Optional[dict]:
    """``{"m2", "text", "entity"}``: the area written with a site label (the reading's ``stated_area_m2``, else an
    evidence text or the label itself), or None."""
    if isinstance(area.get("stated_area_m2"), (int, float)) and area["stated_area_m2"] > 0:
        return {"m2": float(area["stated_area_m2"]), "text": area.get("area_text"), "entity": None}
    for ev in area.get("evidence") or []:
        if isinstance(ev, dict):
            v = parse_area(ev.get("text"))
            if v:
                return {"m2": v, "text": ev.get("text"), "entity": ev.get("entity")}
    for key in ("label_raw", "label"):
        v = parse_area(area.get(key))
        if v:
            return {"m2": v, "text": area.get(key), "entity": None}
    return None


def _words(name) -> list[str]:
    folded = B.fold_ascii(re.split(r"[$|]", str(name or ""))[-1]).upper()
    return [w for w in re.split(r"[^A-Z0-9]+", folded) if w]


def _hit(key: str, words: list[str]) -> bool:
    return key in words if len(key) <= 3 else any(key in w for w in words)


def layer_skipped(layer) -> bool:
    words = _words(layer)
    return any(_hit(k, words) for k in SKIP_LAYER_WORDS)


OBJECT_ROLES = ("door", "window", "furniture", "sanitary", "site")      # layer roles (layer_names.ROLES) that draw objects, no walls or railings


def layer_object(layer) -> bool:
    """Round S15: a layer that draws OBJECTS (doors, windows, furniture, sanitary ware, site and plants) by the shared layer table, not annotation:
    its lines are an edge of an outdoor space only where a printed area verifies the rectangle, or for a kind listed in
    ``rect_object_unstated_kinds`` (an open decision, none by default). Pure."""
    from wenart.ingest.generic import layer_names as LN

    return bool(LN.layer_roles(layer) & set(OBJECT_ROLES)) or (layer_skipped(layer) and not layer_annotation(layer))     # plants: the older skip words


def layer_annotation(layer) -> bool:
    """True for a layer that only annotates (hatch, text, dimension, level mark, axis, section mark in any language of the shared layer table, or a
    layer no plotter prints, Defpoints): it draws no edge of anything. Round S15; the word classes are ``layer_names.ROLES``."""
    from wenart.ingest.generic import layer_names as LN

    return LN.is_annotation(layer)


# --------------------------------------------------------------------------
# The region the label sits in (the reading: drawn strokes, page metres)
# --------------------------------------------------------------------------

def _segments_of(pts) -> list:
    return [(tuple(pts[i]), tuple(pts[i + 1])) for i in range(len(pts) - 1) if G.distance(pts[i], pts[i + 1]) > 1e-6]


RAY_HIT_TOL_M = 0.005           # a bridging ray passing this close to a line hits it


def _bridges(strokes: list[dict], fixed_lines, gap: float) -> list[tuple]:
    """Bridging segments for the free ends of ``strokes`` (pure, shapely): an end that touches no other stroke or
    boundary line is extended along its direction to the first stroke or line within ``gap``, else joined to the
    nearest other free end within ``gap``. ``[(p, q, length)]``."""
    from shapely import STRtree
    from shapely.geometry import LineString, Point

    geoms = [LineString(s["pts"]) for s in strokes] + list(fixed_lines)
    tree = STRtree(geoms)
    ends = []
    for k, s in enumerate(strokes):
        pts = s["pts"]
        if s.get("closed") or len(pts) < 2 or G.distance(pts[0], pts[-1]) < 1e-6:
            continue
        for p, q in ((pts[-1], pts[-2]), (pts[0], pts[1])):
            ends.append((k, tuple(p), tuple(q)))

    def touching(k, geom, tol):
        # 3 Nov 2026 (the regression set: real12's 'GALERİ İZİ' labels among dense hatching read for over an hour):
        # the index answers the distance test itself (GEOS dwithin), not a Python loop over every bounding-box hit
        hits = tree.query(geom, predicate="dwithin", distance=tol + 1e-9) if tol > 0 else \
            tree.query(geom, predicate="intersects")
        return [int(j) for j in hits if int(j) != k]

    free = [(k, p, q) for k, p, q in ends if not touching(k, Point(p), 0.002)]
    out = []
    used = set()
    # 3 Nov 2026 (real09's left attic terrace): an end that touches a line (within 2 mm) without meeting it leaves the
    # faces open by a fraction of a millimetre; it is carried 4 mm on along its direction, so it crosses that line
    for k, p, q in ends:
        near_j = touching(k, Point(p), 0.002)
        if not near_j or any(geoms[j].distance(Point(p)) <= 1e-9 for j in near_j):
            continue
        d = G.distance(q, p)
        if d > 1e-9:
            ux, uy = (p[0] - q[0]) / d, (p[1] - q[1]) / d
            out.append((p, (p[0] + ux * 0.004, p[1] + uy * 0.004), 0.004))
    for k, p, q in free:
        d = G.distance(q, p)
        if d <= 1e-9:
            continue
        ux, uy = (p[0] - q[0]) / d, (p[1] - q[1]) / d
        ray = LineString([p, (p[0] + ux * gap, p[1] + uy * gap)])
        best = None
        for j in touching(k, ray, 0.0):
            hit = ray.intersection(geoms[j])
            for g in getattr(hit, "geoms", [hit]):
                for c in (list(g.coords) if hasattr(g, "coords") and not g.is_empty else []):
                    dist = G.distance(p, c)
                    if dist > 1e-6 and (best is None or dist < best[0]):
                        best = (dist, c)
        if best is None:
            # 3 Nov 2026 (real09's left attic terrace: its balcony line ran 0.4 mm beside the facade's edge, the ray
            # along it hit nothing and the terrace stayed open by 3 mm, while its mirror twin closed): a line within
            # ``RAY_HIT_TOL_M`` of the ray is hit at its point nearest the ray; the bridge runs 1 mm past it (a node)
            from shapely.ops import nearest_points
            for j in touching(k, ray, RAY_HIT_TOL_M):
                _a, c = nearest_points(ray, geoms[j])
                dist = (c.x - p[0]) * ux + (c.y - p[1]) * uy
                if dist > 1e-6 and (best is None or dist < best[0]):
                    best = (dist, (c.x + ux * 0.001, c.y + uy * 0.001))
        if best is not None:
            out.append((p, tuple(best[1]), round(best[0], 3)))
            continue
        near = [(G.distance(p, p2), j, p2) for j, (k2, p2, _q2) in enumerate(free) if k2 != k
                and G.distance(p, p2) <= gap]
        if near:
            dist, j, p2 = min(near)
            key = tuple(sorted((p, p2)))
            if key not in used:
                used.add(key)
                out.append((p, p2, round(dist, 3)))
    return out


def _faces(anchor, strokes: list[dict], facade, gap: float) -> list[dict]:
    """The faces holding ``anchor`` that ``strokes`` (with their free ends bridged) and the facade close (pure,
    shapely): ``[{"polygon": shapely Polygon, "bridges", "ids"}]``, outside the facade."""
    from shapely.geometry import LineString, Point
    from shapely.ops import polygonize, unary_union

    pt = Point(anchor)
    fixed = []
    if facade is not None and not facade.is_empty:
        for poly in getattr(facade, "geoms", [facade]):
            fixed.append(poly.exterior)
    lines = [LineString(s["pts"]) for s in strokes if len(s["pts"]) >= 2]
    bridges = _bridges(strokes, fixed, gap)
    lines += [LineString([p, q]) for p, q, _ in bridges]
    if not lines:
        return []
    # 19 Nov 2026 (review A4, A4FC-3: real18's railing corners missed each other by 1e-11 and the ring never closed):
    # the linework snapped to a micrometre grid, the facade with it (strokes ending on it stay on it)
    from shapely import set_precision

    merged = set_precision(unary_union(lines + fixed), 1e-6)
    out = []
    for face in polygonize(merged):
        if not face.is_valid or face.area <= 1e-6 or not face.contains(pt):
            continue
        if facade is not None and not facade.is_empty and facade.buffer(1e-6).contains(face.representative_point()):
            continue
        ring = face.exterior
        ids = sorted({s["id"] for s, g in zip(strokes, lines) if g.distance(ring) <= 0.01
                      and g.length > 0.05 and ring.buffer(0.01).intersection(g).length >= 0.5 * min(g.length, 0.5)})
        out.append({"polygon": face, "bridges": [b for b in bridges if ring.distance(Point(b[0])) <= 0.01],
                    "ids": ids})
    return out


def _has_partner(seg, others: list) -> bool:
    """True when ``seg`` has a parallel segment ``partner_gap_m`` away that overlaps it by ``partner_overlap_m``: a wall's two faces (the
    same test as ``reading_check.paired``)."""
    (ax, ay), (bx, by) = seg
    length = math.hypot(bx - ax, by - ay)
    if length < 1e-9:
        return False
    ux, uy = (bx - ax) / length, (by - ay) / length
    lo, hi = SPACE["partner_gap_m"]
    for (cx, cy), (dx, dy) in others:
        l2 = math.hypot(dx - cx, dy - cy)
        if l2 < 1e-9 or (cx, cy, dx, dy) == (ax, ay, bx, by):
            continue
        vx, vy = (dx - cx) / l2, (dy - cy) / l2
        if abs(ux * vy - uy * vx) > 0.02:
            continue
        gap = abs((cx - ax) * uy - (cy - ay) * ux)
        if not lo <= gap <= hi:
            continue
        s0, s1 = sorted(((cx - ax) * ux + (cy - ay) * uy, (dx - ax) * ux + (dy - ay) * uy))
        if min(length, s1) - max(0.0, s0) >= SPACE["partner_overlap_m"]:
            return True
    return False


def railing_face(name: str, group: list, faces: list, facade) -> Optional[dict]:
    """Round R5 (cause 5): the face an outdoor label sits in that closes on SINGLE lines of a wall layer (a railing drawn as one line on the
    layer the walls are on) and the building's outline: ``{"face", "ids", "facade_m"}`` or None. The layer draws walls, the face lies
    outside the facade and runs along it for at least ``railing_facade_min_m``, its area is that of a space, and none of the strokes that
    close it has a parallel partner (a wall's two faces make a wall, never a railing). Only a label of an outdoor space gets here
    (``read_outline``): an indoor face never closes on a single line."""
    if facade is None or getattr(facade, "is_empty", True) or name == "*":
        return None
    try:
        from wenart.ingest.generic import layer_names as LN
    except ImportError:
        return None
    if not LN.draws_walls(name):
        return None
    segs_of = {s["id"]: _segments_of(s["pts"]) for s in group}
    every = [seg for segs in segs_of.values() for seg in segs]
    best = None
    for f in faces:
        poly = f["polygon"]
        if not SPACE["min_area"] <= poly.area <= SPACE["max_area"] or not f["ids"]:
            continue
        along = poly.exterior.intersection(facade.buffer(0.01)).length
        if along < SPACE["railing_facade_min_m"]:
            continue
        if any(_has_partner(seg, every) for i in f["ids"] for seg in segs_of.get(i, [])):
            continue
        if best is None or poly.area < best["face"].area:
            best = {"face": poly, "ids": f["ids"], "facade_m": round(float(along), 3), "bridges": f["bridges"]}
    return best


# --------------------------------------------------------------------------
# The drawn rectangle (round S15, 17 Dec 2026)
# --------------------------------------------------------------------------

def _cluster(rows: list, snap: float) -> list:
    """``[(position, [(a, b, id, layer)])]``: line positions within ``snap`` of each other are one line (pure); the position is the
    length-weighted mean, the spans every stroke piece that lies on it."""
    rows = sorted(rows, key=lambda r: r[0])
    out: list = []
    for pos, a, b, sid, layer in rows:
        if out and pos - out[-1]["hi"] <= snap:
            out[-1]["items"].append((pos, a, b, sid, layer))
            out[-1]["hi"] = pos
        else:
            out.append({"hi": pos, "items": [(pos, a, b, sid, layer)]})
    res = []
    for c in out:
        w = sum(max(it[2] - it[1], 1e-9) for it in c["items"])
        mean = sum(it[0] * max(it[2] - it[1], 1e-9) for it in c["items"]) / w
        res.append((mean, [(it[1], it[2], it[3], it[4]) for it in c["items"]]))
    return res


def _ends_met(spans: list, lo: float, hi: float, tol: float) -> bool:
    """True when the line's pieces reach BOTH ends of the side ``[lo, hi]`` within ``tol`` and together cover at least ``rect_ends_cover`` of it: a
    railing or wall with a gap in its middle (a door) is still the side the two adjacent drawn sides end on. A line that reaches one end, or neither
    (an unrelated tick), or two short stubs at the ends, is no side. Pure."""
    if _cover(spans, lo, hi)[0] < SPACE["rect_ends_cover"]:
        return False
    return any(a <= lo + tol and b > lo for a, b, _i, _l in spans) and any(b >= hi - tol and a < hi for a, b, _i, _l in spans)


def _cover(spans: list, lo: float, hi: float) -> tuple:
    """``(share of [lo, hi] the spans cover, [ids])`` (pure)."""
    ivs = sorted((max(a, lo), min(b, hi), sid) for a, b, sid, _layer in spans if min(b, hi) > max(a, lo))
    total, end, ids = 0.0, lo, []
    for a, b, sid in ivs:
        if b > end:
            total += b - max(a, end)
            end = b
        ids.append(sid)
    return total / max(hi - lo, 1e-9), ids


def drawn_rectangle(anchor: Sequence[float], strokes: Sequence[dict], facade=None, stated: Optional[float] = None,
                    outer: Sequence[dict] = (), kind: Optional[str] = None, reach: Optional[float] = None,
                   band: Optional[float] = None, limit: int = 1):
    """Round S15 (17 Dec 2026; real13's west balconies and entrance canopy, real19's corner balcony; pure, shapely): the rectangle the
    drawing draws round an outdoor label. Strokes of every layer that is no annotation (``layer_annotation``), the strokes the wall mask
    consumed (``outer``: a railing drawn on a wall layer) and the building's outline are laid in the frame of the outline's longest
    side; the lines parallel to its axes near the label are the candidate edges; a rectangle that holds the label, has at least
    ``rect_sides_min`` sides drawn (a side is drawn when strokes cover ``rect_side_cover`` of it or reach both its ends: a line with a gap; the fourth side is never fitted to the printed area; with ``band`` three, the open side flagged in ``open_sides``, a candidate that is never built) (strokes on at least ``rect_side_cover`` of the side within ``rect_snap_m``: a split outline, a
    railing and a wall piece count together) and lies outdoors (at most ``rect_facade_overlap_max`` of it inside the building) is a
    candidate. With a printed area the candidate nearest to it within ``outdoor_area_tol`` wins (a railing drawn as two lines gives two
    rectangles: the printed area names the one the plan means); with none, only a kind that has a typical size (``rect_unstated_m2``:
    a balcony, a porch, a canopy) is read, the smallest candidate within it, and it must lean on the building (its ring runs along
    the outline within ``rect_lean_m`` for ``railing_facade_min_m``). The part inside the building is cut off.
    Returns the ``close_region`` record (pass ``drawn_rectangle``, key ``drawn_rectangle``) or None. With ``band`` (a share) the printed-area
    window is that wide instead of ``outdoor_area_tol`` and the result is a LIST of up to ``limit`` records, nearest to the printed area
    first (the candidates the reasoning reader chooses from when the drawn outline and the printed area disagree)."""
    from shapely.geometry import Point, Polygon

    tol, snap, ax_tol = SPACE["outdoor_area_tol"], SPACE["rect_snap_m"], SPACE["rect_axis_tol"]
    lo_side, hi_side = SPACE["rect_min_side_m"], SPACE["rect_max_side_m"]
    typical = SPACE["rect_unstated_m2"].get(kind or "")
    if stated:
        w_tol = tol if band is None else band
        a_lo, a_hi = stated * (1.0 - w_tol), stated * (1.0 + w_tol)
    elif typical:
        a_lo, a_hi = typical
    else:
        return None
    if reach is None:
        reach = min(SPACE["reach_max"], max(SPACE["reach_min"], 2.5 * math.sqrt(stated))) if stated else SPACE["reach_grow"][-1]
    ax, ay = float(anchor[0]), float(anchor[1])
    theta = 0.0
    solid = None
    if facade is not None and not getattr(facade, "is_empty", True):
        solid = facade
        rect = facade.minimum_rotated_rectangle
        if rect.geom_type == "Polygon":
            pts = list(rect.exterior.coords)
            edges = sorted(((G.distance(pts[i], pts[i + 1]), pts[i], pts[i + 1]) for i in range(4)), reverse=True)
            theta = math.atan2(edges[0][2][1] - edges[0][1][1], edges[0][2][0] - edges[0][1][0])
    c, sn = math.cos(theta), math.sin(theta)

    def to_uv(p):
        dx, dy = p[0] - ax, p[1] - ay
        return dx * c + dy * sn, -dx * sn + dy * c

    horiz, vert = [], []

    def add(p, q, sid, layer):
        length = G.distance(p, q)
        if length < 0.05:
            return
        if abs(q[1] - p[1]) <= ax_tol * length:
            horiz.append(((p[1] + q[1]) / 2.0, min(p[0], q[0]), max(p[0], q[0]), sid, layer))
        elif abs(q[0] - p[0]) <= ax_tol * length:
            vert.append(((p[0] + q[0]) / 2.0, min(p[1], q[1]), max(p[1], q[1]), sid, layer))

    seen = set()
    for s in list(strokes) + list(outer):
        sid = s.get("id")
        pts = [tuple(p) for p in s.get("pts") or []]
        if len(pts) < 2 or (sid, len(pts)) in seen or layer_annotation(s.get("layer")):
            continue
        if layer_object(s.get("layer")) and not (stated or kind in SPACE["rect_object_unstated_kinds"]):
            continue
        seen.add((sid, len(pts)))
        ring = pts + [pts[0]] if s.get("closed") and pts[0] != pts[-1] else pts
        uv = [to_uv(p) for p in ring]
        if min(math.hypot(u, v) for u, v in uv) > reach * 2.0:
            continue
        for i in range(len(uv) - 1):
            add(uv[i], uv[i + 1], sid, s.get("layer"))
    if solid is not None:
        for poly in getattr(solid, "geoms", [solid]):
            ring = [to_uv(p) for p in poly.exterior.coords]
            for i in range(len(ring) - 1):
                add(ring[i], ring[i + 1], "facade", "facade")
    hs = [h for h in _cluster(horiz, snap) if abs(h[0]) <= reach]
    vs = [v for v in _cluster(vert, snap) if abs(v[0]) <= reach]
    n = max(1, SPACE["rect_coords_max"] // 2)

    def length_of(cl):
        return sum(max(b - a, 0.0) for a, b, _i, _l in cl[1])

    min_len = SPACE["rect_side_cover"] * SPACE["rect_min_side_m"]

    def pick(lines, sign):
        """The ``n`` lines on one side of the label nearest to it that are long enough to be a side (a split outline's pieces count together:
        the line's total length), plus the ``rect_short_lines_max`` nearest shorter ones (the open side a printed area verifies is a stub of
        line at most): on a dense plan the nearest lines alone are furniture edges and symbols that crowd the real sides out (real13's
        canopy: 3000 strokes within the reach). Nearest first."""
        side = sorted((x for x in lines if sign * x[0] > 0.05), key=lambda x: sign * x[0])
        long_ = [x for x in side if length_of(x) >= min_len][:n]
        short = [x for x in side if length_of(x) < min_len][:SPACE["rect_short_lines_max"]]
        return sorted(long_ + short, key=lambda x: sign * x[0])

    v_neg, v_pos = pick(hs, -1), pick(hs, 1)
    u_neg, u_pos = pick(vs, -1), pick(vs, 1)
    found = []
    need, cover_min = SPACE["rect_sides_min" if band is None else "rect_sides_min_candidate"], SPACE["rect_side_cover"]

    def _has_pair(lines, pos, lo, hi):
        """True when another line within ``rect_lean_m`` of ``pos`` covers the side's span too and is drawn on a wall layer (a wall's two faces;
        a canopy or railing drawn as a double line on another layer is no wall)."""
        from wenart.ingest.generic import layer_names as LN

        return any(0.03 < abs(q - pos) <= SPACE["rect_lean_m"] and sp and _cover(sp, lo, hi)[0] >= cover_min
                   and all(LN.name_role(str(l)) in LN.WALL_ROLES for _a, _b, i, l in sp if i != "facade")
                   and not any(i == "facade" for _a, _b, i, _l in sp) for q, sp in lines)

    for u0, us0 in u_neg:
        for u1, us1 in u_pos:
            w = u1 - u0
            if not lo_side <= w <= hi_side:
                continue
            for v0, hs0 in v_neg:
                for v1, hs1 in v_pos:
                    h = v1 - v0
                    if not lo_side <= h <= hi_side or not a_lo <= w * h <= a_hi:
                        continue
                    cov = [_cover(hs0, u0, u1), _cover(hs1, u0, u1), _cover(us0, v0, v1), _cover(us1, v0, v1)]
                    drawn = [x[0] >= cover_min or _ends_met(sp, lo, hi, snap)
                             for x, sp, (lo, hi) in zip(cov, (hs0, hs1, us0, us1), ((u0, u1), (u0, u1), (v0, v1), (v0, v1)))]
                    if sum(drawn) < need:
                        continue
                    if not stated and (_has_pair(hs, v0, u0, u1) or _has_pair(hs, v1, u0, u1)
                                       or _has_pair(vs, u0, v0, v1) or _has_pair(vs, u1, v0, v1)):
                        continue            # no printed area to tell them apart: two parallel lines a wall thick are a wall, no railing
                    area = w * h
                    off = abs(area - stated) / stated if stated else None
                    key = (-sum(drawn), off if off is not None else area, -sum(x[0] for x in cov))
                    found.append((key, (u0, u1, v0, v1), cov, area, off, (us0, us1, hs0, hs1), drawn))
    found.sort(key=lambda f: f[0])

    def from_uv(u, v):
        return (ax + u * c - v * sn, ay + u * sn + v * c)

    def finish(item):
        _key, (u0, u1, v0, v1), cov, area, off, lines, drawn = item
        poly = Polygon([from_uv(u0, v0), from_uv(u1, v0), from_uv(u1, v1), from_uv(u0, v1)])
        along = 0.0
        if solid is not None:
            inside = poly.intersection(solid).area
            if inside > SPACE["rect_facade_overlap_max"] * poly.area:
                return None
            along = poly.exterior.intersection(solid.buffer(SPACE["rect_lean_m"])).length
            if along < SPACE["railing_facade_min_m"]:
                return None
            if inside > 1e-6:
                piece = poly.difference(solid)
                parts = [g for g in getattr(piece, "geoms", [piece]) if g.geom_type == "Polygon" and g.area > 0.05]
                if not parts:
                    return None
                poly = next((g for g in parts if g.buffer(0.01).contains(Point(ax, ay))), max(parts, key=lambda g: g.area))
        else:
            return None
        ids = sorted({i for x in cov for i in x[1] if i != "facade"})
        layers = sorted({str(l) for spans in lines for _a, _b, i, l in spans if i in ids})
        poly = poly.simplify(0.005)
        coords = [[round(x, 4), round(y, 4)] for x, y in list(poly.exterior.coords)[:-1]]
        area_m2 = round(poly.area, 3)
        if stated:
            off = abs(area_m2 - stated) / stated        # of the outline that is built (the part inside the building cut off)
            if off > w_tol:
                return None
        x0, y0, x1, y1 = poly.bounds
        margin = 1.0
        sides = [round(x[0], 3) for x in cov]
        said = (f"{off * 100:.1f} % off the printed {stated:.2f} m² (window {w_tol * 100:.0f} %)" if stated else
                f"no printed area: a typical {kind} size (inferred), {typical[0]:g} to {typical[1]:g} m²")
        reason = (f"the rectangle the drawing draws round the label: {u1 - u0:.2f} x {v1 - v0:.2f} m, "
                  f"{sum(drawn)} of 4 sides drawn (cover {', '.join(f'{x:.2f}' for x in sides)}) by "
                  f"{len(ids)} stroke(s) on layer(s) {', '.join(repr(l) for l in layers[:3])}"
                  + (" and the building's outline" if any("facade" in x[1] for x in cov) else "") + f": {area_m2:.2f} m², {said}")
        rec = {"polygon": coords, "area_m2": area_m2, "stated_m2": stated, "off": None if off is None else round(off, 4),
               "layers": layers, "entities": ids[:40], "bridges": [], "pass": "drawn_rectangle", "method": "strokes", "reason": reason,
               "drawn_rectangle": {"edge_ids": ids[:40], "sides": sides, "sides_drawn": sum(drawn), "open_sides": [k for k, d in enumerate(drawn) if not d], "area_check": (("confirmed" if off <= tol + 1e-9 else "differs") if stated else "no_written_area"),
                                   "stated_m2": stated, "area_m2": area_m2, "off": None if off is None else round(off, 4),
                                   "facade_m": round(float(along), 3),
                                   "crop_box_m": [round(x0 - margin, 3), round(y0 - margin, 3), round(x1 + margin, 3), round(y1 + margin, 3)],
                                   "inferred": True, "reason": reason}}
        from wenart.schema import contracts as CT
        CT.enforce(CT.check_drawn_rectangle(rec["drawn_rectangle"], "drawn_rectangle"), "the drawn-rectangle record of an outdoor space")
        return rec

    out = []
    for item in found[:SPACE["rect_finish_max"]]:
        rec = finish(item)
        if rec is not None:
            out.append(rec)
            if len(out) >= max(1, limit):
                break
    if band is not None:
        return out
    return out[0] if out else None


def drawn_candidates(anchor: Sequence[float], strokes: Sequence[dict], facade=None, stated: Optional[float] = None,
                     outer: Sequence[dict] = (), kind: Optional[str] = None) -> list:
    """Round S15: the rectangles the drawing draws round a label with a printed area, within ``outline_candidate_band`` of it, nearest first
    (at most ``outline_candidates_max``; ``candidate_id`` ``oc_1``...): what the reasoning reader chooses from where the closed outline and
    the printed area disagree. Pure; ``[]`` for a label with no printed area."""
    if not stated:
        return []
    recs = drawn_rectangle(anchor, strokes, facade, stated, outer, kind, None, band=SPACE["outline_candidate_band"],
                           limit=SPACE["outline_candidates_max"]) or []
    for k, r in enumerate(recs, 1):
        r["candidate_id"] = f"oc_{k}"
    return recs


def close_region(anchor: Sequence[float], strokes: Sequence[dict], facade=None, stated: Optional[float] = None,
                 gap: float = SPACE["gap_m"], outer: Sequence[dict] = (), kind: Optional[str] = None) -> Optional[dict]:
    """The region a site label sits in, closed from the drawn strokes around it (pure, shapely; module docstring).
    ``strokes``: ``[{"id", "pts", "layer", "closed"}]`` (metres, the label's frame); ``facade``: the building's
    filled outline (a shapely polygon) or None. Returns ``{"polygon": [[x, y]], "area_m2", "stated_m2", "off",
    "layers", "entities", "bridges": [m], "pass", "reason"}`` or None.

    19 Nov 2026 (review A4, A4FC-3: real18 L0's south BALKON label stood 4.85 m from both legs of its L-shaped railing,
    so nothing closed within 4 m and a rectangle ran past the railing): with no stated area, the reach grows
    (``SPACE["reach_grow"]``) until a face closes around the label.

    13 Dec 2026 (round S3, real19's corner balconies: a ~2 x 2 m notch of the plan closed by the thin outer line of the slab, which the
    wall mask had taken as a wall stroke, so ``strokes`` never held it and the balcony fell back to "a rectangle in the inner corner",
    0.87 x 3.25 m and 1.45 m past the slab): ``outer`` holds the strokes the wall mask consumed; when no pass above closes the label, the
    ``outer_line`` pass (``_close_outer``) closes it with them and the facade."""
    if stated:
        reaches = [min(SPACE["reach_max"], max(SPACE["reach_min"], 2.5 * math.sqrt(stated)))]
    else:
        reaches = [SPACE["reach_min"]] + [r for r in SPACE["reach_grow"] if r > SPACE["reach_min"]]
    got = None
    for reach in reaches:
        got = _close_within(anchor, strokes, facade, stated, gap, reach)
        if got is not None:
            break
    if got is None and outer:
        for reach in reaches:
            got = _close_outer(anchor, strokes, outer, facade, stated, reach, kind)
            if got is not None:
                break
    # round S15 (17 Dec 2026): no pass closed the label, or the region it closed is further off the printed area than ``outdoor_area_tol``
    # (a column or a pipe symbol cut its corner, the facade the passes lean on lacks a wing, a railing was read as a wall): the rectangle
    # the drawing draws round the label (``drawn_rectangle``) replaces it when it is within the tolerance and nearer to the printed area
    if got is None or (stated and got.get("off") is not None and got["off"] > SPACE["outdoor_area_tol"]):
        rect = drawn_rectangle(anchor, strokes, facade, stated, outer, kind, reaches[-1])
        if rect is not None and (got is None or got.get("off") is None or rect["off"] < got["off"]):
            if got is not None:
                rect["replaces"] = {"pass": got.get("pass"), "area_m2": got.get("area_m2"), "off": got.get("off"), "entities": list(got.get("entities") or [])[:20],
                                    "polygon": copy.deepcopy(got.get("polygon")),
                                    "reason": f"its area is {got.get('off') * 100:.1f} % off the printed {stated:g} m², more than {SPACE['outdoor_area_tol'] * 100:.0f} %, "
                                              f"and the drawn rectangle is {rect['off'] * 100:.1f} % off (a drawn value is replaced by a drawn value, never deleted)"}
                rect["reason"] += (f"; it replaces the {got.get('pass')} region of {got.get('area_m2'):.2f} m² ({got['off'] * 100:.1f} % off the "
                                   f"printed area)")
            return rect
    return got


def _close_outer(anchor, strokes, outer: Sequence[dict], facade, stated: Optional[float], reach: float,
                 kind: Optional[str] = None) -> Optional[dict]:
    """Round S3 (13 Dec 2026): the region the label sits in, closed by the drawn OUTER LINE of the slab (pure, shapely): the strokes the
    wall mask consumed (``outer``) and the strokes of the page on layers that draw walls, within ``reach`` of the label, with the
    building's outline as the boundary the face leans on, free ends bridged up to ``SPACE["outer_line_gap_m"]``. The face that holds the
    label must lie outside the facade and run along it for at least ``railing_facade_min_m`` (a balcony leans on a wall); with a written
    area it is accepted when within ``outer_line_area_tol`` of it (``area_check`` ``confirmed``) and, drawn geometry beating the text
    (CLAUDE.md trust order), up to ``outer_line_area_max_off`` as ``differs`` (the reason says so); with no written area its area must be
    in the typical range of its ``kind`` (``outer_line_unstated_m2``: the strip kinds balcony and porch only, inferred; another kind
    needs a written area). The record keeps ``crop_box_m`` (the plan crop that shows it) and the ids of the closing strokes.
    Returns the ``close_region`` record (pass ``outer_line``, key ``outer_line``) or None."""
    from shapely.geometry import LineString, Point

    if facade is None or getattr(facade, "is_empty", True):
        return None
    try:
        from wenart.ingest.generic import layer_names as LN
    except ImportError:
        return None
    pt = Point(anchor)
    outer_ids = {s["id"] for s in outer}
    near, seen = [], set()
    for s in list(outer) + [x for x in strokes if LN.draws_walls(x.get("layer"))]:
        pts = [tuple(p) for p in s.get("pts") or []]
        if s["id"] in seen or len(pts) < 2 or layer_skipped(s.get("layer")):
            continue
        if LineString(pts).distance(pt) > reach:
            continue
        seen.add(s["id"])
        near.append(dict(s, pts=pts))
    if not near:
        return None
    gap = SPACE["outer_line_gap_m"]
    faces = _faces(anchor, near, facade, gap)
    tol, wide = SPACE["outer_line_area_tol"], SPACE["outer_line_area_max_off"]
    typical = SPACE["outer_line_unstated_m2"].get(kind or "")
    lo, hi = typical if typical else (0.0, 0.0)
    best = None
    for f in faces:
        poly = f["polygon"]
        along = poly.exterior.intersection(facade.buffer(0.01)).length
        if along < SPACE["railing_facade_min_m"] or not f["ids"]:
            continue
        if stated:
            off = abs(poly.area - stated) / stated
            if off > wide:
                continue
            check = "confirmed" if off <= tol else "differs"
        else:
            off = None
            if typical is None or not lo <= poly.area <= hi:
                continue
            check = "no_written_area"
        key = (off if off is not None else 0.0, poly.area)
        if best is None or key < best[0]:
            best = (key, f, along, off, check)
    if best is None:
        return None
    _key, f, along, off, check = best
    poly = f["polygon"].buffer(-0.002, join_style=2).buffer(0.002, join_style=2)
    if poly.geom_type != "Polygon":
        poly = max(getattr(poly, "geoms", [f["polygon"]]), key=lambda g: g.area)
    poly = poly.simplify(0.005)
    coords = [[round(x, 4), round(y, 4)] for x, y in list(poly.exterior.coords)[:-1]]
    area = round(poly.area, 3)
    layers = sorted({str(s.get("layer") or "") for s in near if s["id"] in f["ids"]})
    x0, y0, x1, y1 = poly.bounds
    margin = 1.0
    ids = f["ids"][:40]
    bridges = [b[2] for b in f["bridges"]]
    said = {"confirmed": f"{off * 100:.1f} % off the written {stated:.2f} m² (within {tol * 100:.0f} %)" if stated else "",
            "differs": (f"{off * 100:.1f} % off the written {stated:.2f} m² (more than {tol * 100:.0f} %, within "
                        f"{wide * 100:.0f} %: the drawn line is the source, the text a second one)") if stated else "",
            "no_written_area": (f"no written area: a typical {kind} size (inferred), {lo:g} to {hi:g} m²")}[check]
    reason = (f"closed by the drawn outer line of the slab: {len(ids)} stroke(s) on layer(s) "
              f"{', '.join(repr(x) for x in layers[:3])} and the facade (it runs {along:.2f} m along it)"
              + (f", {len(bridges)} gap(s) of up to {max(bridges):.2f} m closed" if bridges else "")
              + f": {area:.2f} m², {said}")
    rec = {"polygon": coords, "area_m2": area, "stated_m2": stated, "off": None if off is None else round(off, 4),
           "layers": layers, "entities": ids, "bridges": bridges, "pass": "outer_line", "method": "strokes",
           "reason": reason,
           "outer_line": {"edge_ids": ids, "from_wall_strokes": sorted(i for i in ids if i in outer_ids)[:40],
                          "facade_m": round(float(along), 3), "area_check": check, "stated_m2": stated, "area_m2": area,
                          "off": None if off is None else round(off, 4),
                          "gap_m": round(max(bridges), 3) if bridges else 0.0,
                          "crop_box_m": [round(x0 - margin, 3), round(y0 - margin, 3), round(x1 + margin, 3), round(y1 + margin, 3)],
                          "inferred": True, "reason": reason}}
    from wenart.schema import contracts as CT
    CT.enforce(CT.check_outer_line(rec["outer_line"], "outer_line"), "the outer-line record of an outdoor space")
    return rec


def _close_within(anchor, strokes, facade, stated: Optional[float], gap: float, reach: float) -> Optional[dict]:
    """``close_region`` with the strokes within ``reach`` of the label (pure)."""
    from shapely.geometry import LineString, Point

    pt = Point(anchor)
    near = []
    for s in strokes:
        pts = [tuple(p) for p in s.get("pts") or []]
        if len(pts) < 2 or layer_skipped(s.get("layer")):
            continue
        if LineString(pts).distance(pt) > reach:
            continue
        near.append(dict(s, pts=pts))
    if not near:
        return None
    by_layer: dict = {}
    for s in near:
        by_layer.setdefault(str(s.get("layer") or ""), []).append(s)
    named = [ly for ly in by_layer if SPACE_LAYER_RE.search(B.fold_ascii(ly).upper())]
    rest = sorted((ly for ly in by_layer if ly not in named), key=lambda ly: (-len(by_layer[ly]), ly))
    passes = [(ly, by_layer[ly], True) for ly in sorted(named)] + [(ly, by_layer[ly], False) for ly in rest]
    if len(by_layer) > 1:
        passes.append(("*", near, False))
    tol = SPACE["area_tol"]
    for name, group, space_layer in passes:
        faces = _faces(anchor, group, facade, gap)
        if not faces:
            continue
        rail = None
        if stated:
            f = min(faces, key=lambda f: abs(f["polygon"].area - stated))
            off = abs(f["polygon"].area - stated) / stated
            if off > tol:
                continue
        else:
            if space_layer:
                f = min(faces, key=lambda f: f["polygon"].area)
                if not SPACE["min_area"] <= f["polygon"].area <= SPACE["max_area"]:
                    continue
            else:
                rail = railing_face(name, group, faces, facade)          # round R5 (cause 5): a railing drawn as single lines on the wall layer
                if rail is None:
                    continue
                f = dict(rail, polygon=rail["face"])
            off = None
        # a face whose ring runs along the facade and back has a hair-thin sliver: a tiny opening (shrink, then grow
        # back with square corners) removes it
        poly = f["polygon"].buffer(-0.002, join_style=2).buffer(0.002, join_style=2)
        if poly.geom_type != "Polygon":
            poly = max(getattr(poly, "geoms", [f["polygon"]]), key=lambda g: g.area)
        poly = poly.simplify(0.005)
        coords = [[round(x, 4), round(y, 4)] for x, y in list(poly.exterior.coords)[:-1]]
        layers = sorted({str(s.get("layer") or "") for s in group if s["id"] in f["ids"]}) or [name]
        what = (f"the {len(f['ids'])} stroke(s) on layer(s) {', '.join(repr(x) for x in layers[:3])} around the label"
                + (" and the facade" if facade is not None else "")
                + (f", {len(f['bridges'])} gap(s) of up to {max(b[2] for b in f['bridges']):.2f} m closed"
                   if f["bridges"] else ""))
        area = round(poly.area, 3)
        out = {"polygon": coords, "area_m2": area, "stated_m2": stated, "off": None if off is None else round(off, 4),
               "layers": layers, "entities": f["ids"][:40], "bridges": [b[2] for b in f["bridges"]],
               "pass": name, "method": "strokes",
               "reason": f"closed from {what}: {area:.2f} m²"
                         + (f", {off * 100:.1f} % off the stated {stated:.2f} m² (within {tol * 100:.0f} %)"
                            if stated else (" (no stated area; a layer named for an outdoor space)" if rail is None else
                                            f" (no stated area; single line(s) of the wall layer {name!r} and the facade: a railing edge)"))}
        if rail is not None:
            out["railing"] = {"edge_ids": list(f["ids"][:40]), "height_m": SPACE["railing_height_m"], "facade_m": rail["facade_m"],
                              "inferred": True, "reason": "a single drawn line on the wall layer bounds the label's face with the facade: a railing, no wall"}
        return out
    return None


def drawn_steps(polygon: Sequence[Sequence[float]], strokes: Sequence[dict]) -> Optional[dict]:
    """Steps drawn outside an edge of a space (pure): two or more lines parallel to an edge, outside it, each at a
    tread's spacing (``SPACE["tread"]``) from the one before (the first from the edge), overlapping the edge by at
    least 0.6 m. ``{"edge": [p0, p1] (the stretch of the edge the flight leaves from), "dir": outward, "treads",
    "tread_m", "width_m", "entities", "reason"}`` or None."""
    poly = [tuple(map(float, p)) for p in polygon]
    if len(poly) < 3:
        return None
    if G.polygon_signed_area(poly) < 0:
        poly = poly[::-1]
    segs = []
    for s in strokes:
        for a, b in _segments_of(s.get("pts") or []):
            segs.append((s.get("id"), a, b))
    t0, t1 = SPACE["tread"]
    best = None
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        length = G.distance(a, b)
        if length < 0.6:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = uy, -ux                                     # counter-clockwise: the right side is outside
        lines = []
        for sid, p, q in segs:
            dp = (p[0] - a[0]) * nx + (p[1] - a[1]) * ny
            dq = (q[0] - a[0]) * nx + (q[1] - a[1]) * ny
            if abs(dp - dq) > 0.01 or dp < 0.05 or dp > 2.5:
                continue
            sp = (p[0] - a[0]) * ux + (p[1] - a[1]) * uy
            sq = (q[0] - a[0]) * ux + (q[1] - a[1]) * uy
            lo, hi = max(min(sp, sq), 0.0), min(max(sp, sq), length)
            if hi - lo < 0.6:
                continue
            lines.append((round(dp, 3), lo, hi, sid))
        lines.sort()
        chain, prev = [], 0.0
        for d, lo, hi, sid in lines:
            if chain and abs(d - chain[-1][0]) < 0.01:
                continue
            if t0 <= d - prev <= t1:
                chain.append((d, lo, hi, sid))
                prev = d
            elif d - prev > t1:
                break
        if len(chain) < 2:
            continue
        lo = max(c[1] for c in chain)
        hi = min(c[2] for c in chain)
        if hi - lo < 0.6:
            continue
        tread = chain[-1][0] / len(chain)
        rec = {"edge": [[round(a[0] + ux * lo, 4), round(a[1] + uy * lo, 4)],
                        [round(a[0] + ux * hi, 4), round(a[1] + uy * hi, 4)]],
               "dir": [round(nx, 6), round(ny, 6)], "treads": len(chain), "tread_m": round(tread, 3),
               "width_m": round(hi - lo, 3), "entities": sorted({str(c[3]) for c in chain}),
               "reason": f"{len(chain)} drawn tread line(s) {tread:.2f} m apart outside the edge, {hi - lo:.2f} m "
                         f"wide: the space's steps as drawn"}
        if best is None or rec["treads"] > best["treads"]:
            best = rec
    return best


def read_outline(area: dict, strokes: Sequence[dict], facade=None, outer: Sequence[dict] = ()) -> Optional[dict]:
    """The reading's step for one site area (page metres; ``wenart.ingest.generic.core``): an outdoor-space label
    without a closed face gets ``outline_inferred`` (``close_region``, with its ``steps`` when drawn) when its
    strokes close; the area's drawn ``polygon`` stays None. Returns the record (also set on the area) or None."""
    label = area.get("label_raw") or area.get("label")
    if area.get("polygon") or space_kind(label) is None or not area.get("anchor"):
        return None
    st = stated_area(area)
    rec = close_region(area["anchor"], strokes, facade, st["m2"] if st else None, outer=outer, kind=space_kind(label)["kind"])
    area.pop("outline_candidates", None)
    if st and (rec is None or rec.get("off") is None or rec["off"] > SPACE["outdoor_area_tol"]):
        # round S15: the closed outline and the printed area disagree (or nothing closed): the drawn rectangles near the printed area are the
        # candidates the reasoning reader chooses from (``outdoor_outline``); the rule reader's own pick stays what it is
        cands = drawn_candidates(area["anchor"], strokes, facade, st["m2"], outer, space_kind(label)["kind"])
        if cands:
            from wenart.schema import contracts as CT

            CT.enforce(CT.check_outline_candidates(cands), "the outline candidates of an outdoor label")
            area["outline_candidates"] = cands
    if rec is None:
        return None
    steps = drawn_steps(rec["polygon"], [s for s in strokes if not layer_skipped(s.get("layer"))
                                         and str(s.get("layer") or "") in rec["layers"]])
    if steps is not None:
        rec["steps"] = steps
    rec["inferred"] = True
    area["outline_inferred"] = rec
    return rec


# --------------------------------------------------------------------------
# The rectangle fallback (building frame)
# --------------------------------------------------------------------------

def _ccw(poly) -> list[tuple[float, float]]:
    pts = [(float(p[0]), float(p[1])) for p in poly]
    return pts if G.polygon_signed_area(pts) >= 0 else pts[::-1]


def _edges(ring) -> list[dict]:
    out = []
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        length = G.distance(a, b)
        if length < 0.2:
            continue
        u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        out.append({"i": i, "a": a, "b": b, "u": u, "n": (u[1], -u[0]), "len": length})
    return out


def _front_of(p, e) -> tuple[float, float]:
    """(distance out of the edge's line, position along it) of point ``p``."""
    rx, ry = p[0] - e["a"][0], p[1] - e["a"][1]
    return rx * e["n"][0] + ry * e["n"][1], rx * e["u"][0] + ry * e["u"][1]


def rectangle_space(anchor: Sequence[float], outline: Sequence[Sequence[float]], stated: Optional[float] = None,
                    doors: Sequence[dict] = (), clip_to_slab: bool = False) -> Optional[dict]:
    """The space a label names when no drawn strokes close it (pure; module docstring): ``{"polygon", "method",
    "area_m2", "reason"}`` or None (no facade within ``rect_reach``). ``clip_to_slab`` (round S3, 13 Dec 2026; a balcony is a slab
    hung on the facade): a rectangle built in an inner corner is cut to the outline's oriented bounding box widened by
    ``SPACE["slab_box_tol_m"]`` (``slab_clip`` in the record); a veranda or porch on the ground may run past the wings, so it is not."""
    from shapely.geometry import Point, Polygon

    ring = _ccw(outline)
    if len(ring) < 3:
        return None
    edges = _edges(ring)
    p = (float(anchor[0]), float(anchor[1]))
    reach = SPACE["rect_reach"]
    facing = []
    for e in edges:
        d, t = _front_of(p, e)
        if 0.05 < d <= reach and -0.5 <= t <= e["len"] + 0.5:
            facing.append((d, t, e))
    if not facing:
        return None
    lo_d, hi_d = SPACE["rect_depth"]
    building = _shp(ring)            # R1 (4 Dec 2026): a self-touching outline made valid before any overlay
    rect, method = None, None
    # an inner corner: two facing edges, nearly perpendicular, whose lines meet within corner_gap of both (a pier or
    # a wall end may jog the outline there) at a reflex corner (the building on both sides behind it) with the label
    # in front of both
    front = [(d, t, e) for e in edges for d, t in [_front_of(p, e)] if 0.05 < d <= reach]
    corners = []
    for d1, t1, e1 in front:
        for d2, t2, e2 in front:
            if e1 is e2 or abs(e1["u"][0] * e2["u"][0] + e1["u"][1] * e2["u"][1]) > SPACE["corner_dot"]:
                continue
            den = e1["u"][0] * e2["u"][1] - e1["u"][1] * e2["u"][0]
            if abs(den) < 1e-9:
                continue
            rx, ry = e2["a"][0] - e1["a"][0], e2["a"][1] - e1["a"][1]
            s = (rx * e2["u"][1] - ry * e2["u"][0]) / den
            corner = (e1["a"][0] + e1["u"][0] * s, e1["a"][1] + e1["u"][1] * s)
            if G.point_segment_distance(corner, e1["a"], e1["b"]) > SPACE["corner_gap"] or \
                    G.point_segment_distance(corner, e2["a"], e2["b"]) > SPACE["corner_gap"]:
                continue
            n1, n2 = e1["n"], e2["n"]
            probes = [(corner[0] + (n2[0] - n1[0]) * 0.3, corner[1] + (n2[1] - n1[1]) * 0.3),
                      (corner[0] + (n1[0] - n2[0]) * 0.3, corner[1] + (n1[1] - n2[1]) * 0.3)]
            if not all(building.contains(Point(q)) for q in probes):
                continue
            # the rectangle from the corner out along both normals, the label at its centre
            a_len = 2.0 * d2                                  # along e2's normal (away from e2) ... = across e1
            b_len = 2.0 * d1
            if stated:
                s = math.sqrt(stated / max(a_len * b_len, 1e-6))
                a_len, b_len = a_len * s, b_len * s
            n1, n2 = e1["n"], e2["n"]
            c = corner
            pts = [c, (c[0] + n2[0] * a_len, c[1] + n2[1] * a_len),
                   (c[0] + n2[0] * a_len + n1[0] * b_len, c[1] + n2[1] * a_len + n1[1] * b_len),
                   (c[0] + n1[0] * b_len, c[1] + n1[1] * b_len)]
            cand = Polygon(pts)
            if cand.is_valid and cand.buffer(0.01).contains(Point(p)):
                corners.append((G.distance(p, corner), cand))
    slab_clip = None
    if corners:
        rect, method = min(corners, key=lambda x: x[0])[1], "rectangle in the inner corner"
        # 13 Dec 2026 (round S3, real19: a corner balcony's rectangle ran 1.45 m past the slab's end): a rectangle that fills an inner
        # corner lies between the wings of the building: a balcony (a slab hung on the facade, ``clip_to_slab``) never hangs past their ends, so it is cut to the level outline's oriented
        # bounding box (an L's missing quadrant stays whole) widened by ``slab_box_tol_m`` (logged: ``slab_clip``)
        from wenart import robust as RB0
        hull = building.minimum_rotated_rectangle.buffer(SPACE["slab_box_tol_m"], join_style=2)
        cut = RB0.overlay("intersection", rect, hull) if clip_to_slab else rect
        parts0 = [g for g in getattr(cut, "geoms", [cut]) if g.geom_type == "Polygon" and g.area > 0.05]
        if clip_to_slab and parts0 and rect.area - sum(g.area for g in parts0) > 0.01:
            keep0 = next((g for g in parts0 if g.buffer(0.01).contains(Point(p))), max(parts0, key=lambda g: g.area))
            slab_clip = {"from_m2": round(rect.area, 3), "to_m2": round(keep0.area, 3), "box_tol_m": SPACE["slab_box_tol_m"],
                         "reason": f"the rectangle ran {rect.area - keep0.area:.2f} m² past the slab's edge (the oriented bounding box of "
                                   f"the level's outline widened by {SPACE['slab_box_tol_m']:g} m): cut to it"}
            rect = keep0
        elif not parts0:                    # review S3 (finding 6): the clip took the whole rectangle: the facade rectangle below, not "nothing built"
            rect, method = None, None
    if rect is None:
        d, t, e = min(facing, key=lambda x: x[0])
        depth = min(hi_d, max(lo_d, 2.0 * d))
        mine = [dr for dr in doors if abs(_front_of(dr["face"], e)[0]) <= 0.05
                and -0.2 <= _front_of(dr["face"], e)[1] <= e["len"] + 0.2]
        if stated:
            width = stated / depth
            t0 = t - width / 2.0
        elif mine:
            ts = [_front_of(dr["face"], e)[1] for dr in mine]
            ws = [float(dr.get("width") or 0.9) / 2.0 for dr in mine]
            lo = min(tt - w for tt, w in zip(ts, ws)) - 0.5
            hi = max(tt + w for tt, w in zip(ts, ws)) + 0.5
            lo, hi = min(lo, t - 1.0), max(hi, t + 1.0)
            t0, width = lo, hi - lo
        else:
            width = min(max(SPACE["rect_width"], 0.0), e["len"] + 1.0)
            t0 = t - width / 2.0
        a0 = (e["a"][0] + e["u"][0] * t0, e["a"][1] + e["u"][1] * t0)
        pts = [a0, (a0[0] + e["u"][0] * width, a0[1] + e["u"][1] * width),
               (a0[0] + e["u"][0] * width + e["n"][0] * depth, a0[1] + e["u"][1] * width + e["n"][1] * depth),
               (a0[0] + e["n"][0] * depth, a0[1] + e["n"][1] * depth)]
        rect, method = Polygon(pts), "rectangle against the facade"
    from wenart import robust as RB
    piece = RB.overlay("difference", rect, building)
    parts = [g for g in getattr(piece, "geoms", [piece]) if g.geom_type == "Polygon" and g.area > 0.05]
    if not parts:
        return None
    keep = next((g for g in parts if g.buffer(0.01).contains(Point(p))), max(parts, key=lambda g: g.area))
    keep = keep.simplify(0.005)
    coords = [[round(x, 4), round(y, 4)] for x, y in list(keep.exterior.coords)[:-1]]
    area = round(keep.area, 3)
    out = {"polygon": coords, "method": method, "area_m2": area,
           "reason": f"no drawn outline closes around the label: a {method} holding the label at its centre"
                     + (f", scaled to the stated {stated:.2f} m²" if stated else "") + f" ({area:.2f} m², inferred)"}
    if slab_clip is not None:
        out["slab_clip"] = slab_clip
        out["reason"] += f"; {slab_clip['reason']}"
    return out


# --------------------------------------------------------------------------
# The drawn site symbols
# --------------------------------------------------------------------------

# (key, inferred_as) on the folded upper-case words of a symbol's layer and block names; the first hit wins (a
# planter before a plant, an axis bubble before a text, a level mark's "KOTA" before "KOT").
DECOR_WORDS: tuple[tuple[str, str], ...] = (
    ("SAKSI", "planter"), ("PLANTER", "planter"), ("JARDINIERE", "planter"), ("PFLANZKUBEL", "planter"),
    ("AGAC", "vegetation"), ("BITKI", "vegetation"), ("PEYZAJ", "vegetation"), ("CALI", "vegetation"),
    ("CICEK", "vegetation"), ("TREE", "vegetation"), ("PLANT", "vegetation"), ("LANDSCAP", "vegetation"),
    ("VEGET", "vegetation"), ("SHRUB", "vegetation"), ("BUSH", "vegetation"), ("HEDGE", "vegetation"),
    ("FOLIAGE", "vegetation"), ("BAUM", "vegetation"), ("PFLANZ", "vegetation"), ("ARBRE", "vegetation"),
    ("ARBUST", "vegetation"), ("GREEN", "vegetation"),
    ("KOLON", "column"), ("COLUMN", "column"), ("SUTUN", "column"), ("PILLAR", "column"), ("STUTZE", "column"),
    ("POTEAU", "column"),
    ("AKS", "axis_bubble"), ("AXIS", "axis_bubble"), ("GRID", "axis_bubble"), ("RASTER", "axis_bubble"),
    ("DENIZLIK", "window_sill"), ("SILL", "window_sill"), ("PARAPET", "window_sill"),
    ("KOTA", "annotation"), ("KOT", "level_mark"), ("LEVEL", "level_mark"),
    ("KAPI", "door_symbol"), ("DOOR", "door_symbol"), ("PENCERE", "window_symbol"), ("WINDOW", "window_symbol"),
    ("YAZI", "annotation"), ("TEXT", "annotation"), ("ANNO", "annotation"), ("DIM", "annotation"),
    ("OLCU", "annotation"), ("NOTE", "annotation"),
    ("KESIT", "section_mark"), ("SECTION", "section_mark"), ("KUZEY", "north_arrow"), ("NORTH", "north_arrow"),
    ("LAMBA", "lamp"), ("AYDINLATMA", "lamp"), ("LAMP", "lamp"), ("LIGHT", "lamp"), ("LUMINAIRE", "lamp"),
    ("BOLLARD", "bollard"), ("BABA", "bollard"), ("DIREK", "post"), ("POST", "post"), ("POLE", "post"),
    ("MERDIVEN", "steps"), ("BASAMAK", "steps"), ("STAIR", "steps"), ("STEP", "steps"),
    ("BALKON", "outdoor_space_detail"), ("BALCON", "outdoor_space_detail"), ("TERAS", "outdoor_space_detail"),
    ("TERRAC", "outdoor_space_detail"), ("VERANDA", "outdoor_space_detail"), ("DECK", "outdoor_space_detail"),
    ("SUNDURMA", "outdoor_space_detail"), ("PERGOLA", "outdoor_space_detail"),
    ("TARAMA", "hatch"), ("HATCH", "hatch"),
    ("DUVAR", "wall_detail"), ("WALL", "wall_detail"), ("SIVA", "wall_detail"), ("BETON", "wall_detail"),
    ("TEFRIS", "furniture"), ("MOBILYA", "furniture"), ("FURN", "furniture"),
    ("ARABA", "car"), ("CAR", "car"), ("VEHICLE", "car"),
)
DECOR_WHAT = {
    "axis_bubble": "a structural grid bubble (the axis label), drawing annotation",
    "column": "a column", "window_sill": "a window sill or coping line", "level_mark": "a level mark symbol",
    "door_symbol": "a door symbol", "window_symbol": "a window symbol", "annotation": "drawing annotation",
    "section_mark": "a section mark", "north_arrow": "the north arrow", "lamp": "an outdoor lamp",
    "bollard": "a bollard", "post": "a post", "planter": "a planter", "steps": "steps",
    "outdoor_space_detail": "a detail of an outdoor space (its edge or steps)", "hatch": "a hatch",
    "wall_detail": "a wall or plaster detail", "furniture": "a furniture symbol", "car": "a car",
    "marker": "a small marker (too small for a plant)", "unidentified": "an unidentified site symbol (lines)",
    "tree": "a tree or shrub", "hedge": "a hedge member",
}
# What the site build makes of a typed symbol (the rest is recorded, not built).
DECOR_BUILT = ("tree", "hedge")


def _entities(item: dict) -> list[str]:
    out = []
    for ev in item.get("evidence") or []:
        if isinstance(ev, dict):
            out += [x for x in str(ev.get("entity") or "").split(",") if x]
    return out


def _names(item: dict) -> list[str]:
    out = []
    for ev in item.get("evidence") or []:
        if isinstance(ev, dict):
            for key in ("layer", "block"):
                for name in str(ev.get(key) or "").split(","):
                    if name.strip():
                        out.append(name.strip())
    return out


def decor_word(item: dict) -> Optional[tuple[str, str]]:
    """``(inferred_as, name)`` of a site symbol by its layer or block names (``DECOR_WORDS``, in the table's order
    over all its names: a hatched column on "TARAMA" and "KOLON" is a column, a level mark's circle with its hatch a
    level mark), or None."""
    named = [(name, _words(name)) for name in _names(item)]
    for key, what in DECOR_WORDS:
        for name, words in named:
            if _hit(key, words):
                return what, name
    return None


def _round_symbol(item: dict) -> bool:
    size = [float(v) for v in (item.get("size") or [0, 0])[:2]]
    if min(size) <= 0:
        return False
    ents = _entities(item)
    circle = any(e.upper().startswith(("CIRCLE", "ARC")) for e in ents) or not ents
    return circle and min(size) / max(size) >= 0.8


def _axis_lines(walls: Sequence[dict]) -> list[tuple[tuple[float, float], tuple[float, float], float]]:
    """The wall lines a structural grid may run on (pure; 27 Oct 2026, generality review: only walls drawn along the
    page axes counted, so a rotated or angled plan's bubbles became trees): ``(point, unit direction, half
    thickness)`` of every wall at any angle (its centre line; its faces lie ``half thickness`` either side)."""
    out = []
    for w in walls or []:
        s, e = w.get("start"), w.get("end")
        if not s or not e:
            continue
        length = math.hypot(float(e[0]) - float(s[0]), float(e[1]) - float(s[1]))
        if length < 0.3:
            continue
        u = ((float(e[0]) - float(s[0])) / length, (float(e[1]) - float(s[1])) / length)
        out.append(((float(s[0]), float(s[1])), u, float(w.get("thickness") or 0.0) / 2.0))
    return out


def on_grid_axis(c, lines, ring, tol: float) -> bool:
    """Whether the point ``c`` lies on the extension of a wall line (its centre line or a face, within ``tol``) beyond
    the whole building along that line (the outline ``ring`` projected on it, 0.3 m clear): where a grid bubble is
    drawn (pure, any angle)."""
    if not ring:
        return False
    for p, u, half in lines:
        dx, dy = c[0] - p[0], c[1] - p[1]
        off = abs(dx * u[1] - dy * u[0])
        if min(off, abs(off - half)) > tol:
            continue
        along = dx * u[0] + dy * u[1]
        ts = [(q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1] for q in ring]
        if along < min(ts) - 0.3 or along > max(ts) + 0.3:
            return True
    return False


def type_site_decor(building: dict, outline: Sequence[Sequence[float]] = ()) -> list[dict]:
    """Types every drawn site symbol of ``building["site"]["decor"]`` (mutated; module docstring). Each untyped item
    (``kind`` other, or no ``inferred_as`` yet) gets ``drawn_kind`` (kept), ``inferred_as``, ``type_reason``,
    ``inferred: true`` and, for vegetation, ``kind: tree`` (the site build's trees and hedges). Returns the
    ``level_inference.inferred`` entries (one per kind)."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    items = [d for d in site.get("decor") or [] if isinstance(d, dict)]
    if not items:
        return []
    ground = None
    levels = sorted((lv for lv in building.get("levels") or [] if isinstance(lv, dict)),
                    key=lambda lv: (lv.get("order") is None, lv.get("order") or 0))
    if levels:
        ground = levels[0].get("id")
    lines = _axis_lines([w for w in building.get("walls") or [] if w.get("level_id") in (None, ground)])
    tol = SPACE["axis_tol"]
    ring = _ccw(outline) if len(outline or []) >= 3 else []

    def on_axis(d) -> bool:
        return on_grid_axis((float(d["center"][0]), float(d["center"][1])), lines, ring, tol)

    todo = [d for d in items if d.get("inferred_as") is None and d.get("kind") in (None, "other")]
    round_axis = [d for d in todo if _round_symbol(d) and decor_word(d) is None and on_axis(d)]
    bubbles = {id(d) for d in round_axis} if len(round_axis) >= SPACE["axis_min"] else set()
    for d in todo:
        keep_drawn(d, "kind", d.get("kind"))
        size = [float(v) for v in (d.get("size") or [0, 0])[:2]]
        word = decor_word(d)
        if word is not None and word[0] != "vegetation":
            what, why = word[0], f"drawn on {word[1]!r}: {DECOR_WHAT.get(word[0], word[0])}"
        elif word is not None:
            what, why = "tree", (f"drawn on {word[1]!r} (a plant layer): a tree, by the crown {max(size):.2f} m "
                                 f"(CLAUDE.md vegetation rule)")
        elif id(d) in bubbles:
            what, why = "axis_bubble", (f"a {max(size):.2f} m circle on the extension of a wall axis, one of "
                                        f"{len(bubbles)} such: a structural grid bubble, drawing annotation")
        elif _round_symbol(d) and max(size) >= SPACE["plant_min_m"]:
            what, why = "tree", (f"a single {max(size):.2f} m circle symbol outside the building that no layer or "
                                 f"block names: a tree or shrub by the crown (CLAUDE.md vegetation rule)")
        elif _round_symbol(d):
            what, why = "marker", f"a {max(size):.2f} m circle: {DECOR_WHAT['marker']}"
        else:
            what, why = "unidentified", (f"{max(size or [0]):.2f} m of lines that no layer, block or shape rule "
                                         f"types: {DECOR_WHAT['unidentified']}, not built")
        d["inferred_as"] = what
        d["inferred"] = True
        if what == "tree":
            d["kind"] = "tree"
            why += "; built by the site's vegetation (species inferred)"
        else:
            why += "; not built" if "not built" not in why else ""
        d["type_reason"] = why
    # rows of equal circles: hedges (the site build's hedges_of takes them; the record says so)
    trees = [d for d in items if d.get("inferred_as") == "tree"]
    if len(trees) >= 5:
        from wenart.blender.vegetation import hedge_rows
        for row in hedge_rows(trees):
            for sid in row["symbol_ids"]:
                d = next((x for x in trees if str(x.get("id")) == str(sid)), None)
                if d is not None:
                    d["inferred_as"] = "hedge"
                    d["type_reason"] = (f"one of {row['count']} equal circles of {row['width_m']:.2f} m in a row at a "
                                        f"pitch of {row['pitch_m']:.2f} m: a hedge (CLAUDE.md vegetation rule); built "
                                        f"by the site's vegetation")
    return decor_summary(building)


def decor_summary(building: dict) -> list[dict]:
    """The ``level_inference.inferred`` entries of the typed site symbols: one per ``inferred_as``, built or not
    (a column a space builds as its post, a space's drawn steps: ``built_by``)."""
    counts: dict = {}
    for d in (building.get("site") or {}).get("decor") or []:
        if isinstance(d, dict) and d.get("inferred_as") and d.get("type_reason"):
            counts.setdefault(d["inferred_as"], []).append(d)
    out = []
    for what, items in sorted(counts.items()):
        ids = [str(d.get("id")) for d in items]
        used = sorted({str(d["built_by"]) for d in items if d.get("built_by")})
        built = "; built" if what in DECOR_BUILT else (f"; built with {', '.join(used)}" if used else "; not built")
        out.append({"item": f"site symbols: {what}", "value": len(ids),
                    "reason": f"{len(ids)} drawn site symbol(s) typed {what} ({DECOR_WHAT.get(what, what)}{built}): "
                              f"{', '.join(ids[:8])}" + (" ..." if len(ids) > 8 else "")})
    return out


def mark_decor_used(building: dict, spaces: Sequence[dict]) -> None:
    """The site symbols the outdoor spaces build (mutated): a drawn column a space's post stands on, a detail drawn on
    the space's own layer at its edge (its steps): ``built_by`` and the reason."""
    from shapely.geometry import Point

    decor = [d for d in (building.get("site") or {}).get("decor") or [] if isinstance(d, dict)]
    for s in spaces:
        posts = {str(q.get("id")) for q in s.get("posts") or [] if q.get("id")}
        layers = set((s.get("outline") or {}).get("layers") or [])
        sp = _shp(s["polygon"])
        for d in decor:
            if str(d.get("id")) in posts and not d.get("built_by"):
                d["built_by"] = s["id"]
                d["type_reason"] = (d.get("type_reason") or "").replace("; not built", "") + \
                    f"; built as a post of the {s['kind']} {s['id']}"
            elif d.get("inferred_as") in ("outdoor_space_detail", "steps") and not d.get("built_by") and \
                    d.get("center") and sp.distance(Point(d["center"])) <= 0.6 and \
                    (not layers or layers & set(_names(d))):
                d["built_by"] = s["id"]
                d["type_reason"] = (d.get("type_reason") or "").replace("; not built", "") + \
                    f"; built with the {s['kind']} {s['id']} (its drawn steps or edge)"


def same_symbols(upper: Sequence[dict], ground: Sequence[dict], tol: float = 0.1) -> dict:
    """``{upper id: ground id}``: the symbols of an upper plan drawn at the same place and size as one of the ground
    plan's (the upper plan repeats the grid, the columns and the sills)."""
    out = {}
    for u in upper or []:
        if not isinstance(u, dict) or not u.get("center"):
            continue
        for g in ground or []:
            if not isinstance(g, dict) or not g.get("center"):
                continue
            su, sg = u.get("size") or [0, 0], g.get("size") or [0, 0]
            if G.distance(u["center"], g["center"]) <= tol and all(abs(float(a) - float(b)) <= tol
                                                                    for a, b in zip(su[:2], sg[:2])):
                out[str(u.get("id"))] = str(g.get("id"))
                break
    return out


# --------------------------------------------------------------------------
# The spaces (building frame)
# --------------------------------------------------------------------------

def _shp(poly):
    from shapely.geometry import Polygon
    p = Polygon([tuple(map(float, q)) for q in poly])
    return p if p.is_valid else p.buffer(0)


def _coords(g) -> list[list[float]]:
    if g.geom_type != "Polygon":
        g = max(getattr(g, "geoms", []), key=lambda x: x.area)
    return [[round(x, 4), round(y, 4)] for x, y in list(g.exterior.coords)[:-1]]


# 27 Oct 2026 (real06: the roof plan draws the main roof over the first-floor balcony, and a lower roof over the rest of
# the veranda; user: "In the plan roof is covering this balcony also"): an outdoor space under the building's drawn roof
# is covered by it. Physical reasons:
ROOF_COVER = {
    # most of the space under the drawn roof: it reads as covered (the rest is the strip past the eaves the rain
    # falls on)
    "share": 0.5,
    # the roof stands at least a door's clear height over the space's floor (a roof lower than that is no cover of it)
    "clear_m": 2.1,
    # 29 Oct 2026 (user on real06: "there is a gap between balcony and small roof"): the building's roof covers a space
    # only when its eaves stand at most about a storey over its floor; the house roof's eaves 6 m over the ground-floor
    # veranda are no cover of it: the veranda's own roof runs on under them to the balcony slab or the wall it meets
    "max_m": 4.0,
    # a drawn lower roof (``roof.roof_plan_outline.others``) is a space's own roof when it lies over this share of the
    # part of the space nothing else covers
    "drawn_share": 0.5,
}
DRAWN_OUTLINE_RULES = ("roof_outline", "roof_plan_outline")      # = wenart.blender.roof.DRAWN_OUTLINE_RULES


def drawn_roof(building: dict) -> Optional[dict]:
    """The building roof as drawn (pure): ``{"polygon", "eaves_z", "source", "others": [drawn lower roofs]}`` when its
    outline comes from a drawing (a roof plan's eaves loop or the top plan's roof outline), else None (the walls +
    overhang the build assumes cover no outdoor space)."""
    roof = building.get("roof") if isinstance(building.get("roof"), dict) else None
    if roof is None or len(roof.get("outline") or []) < 3:
        return None
    rules = {e.get("rule") for e in roof.get("evidence") or [] if isinstance(e, dict)}
    if not rules & set(DRAWN_OUTLINE_RULES) and roof.get("outline_source") != "roof_plan":
        return None
    eaves = roof.get("eaves_height")
    eaves = eaves.get("value") if isinstance(eaves, dict) else eaves
    rec = roof.get("roof_plan_outline") if isinstance(roof.get("roof_plan_outline"), dict) else {}
    src = (f"the roof plan {rec.get('region_id')}" if roof.get("outline_source") == "roof_plan" and rec.get("region_id")
           else "the drawn roof outline")
    return {"polygon": roof["outline"], "eaves_z": None if eaves is None else float(eaves), "source": src,
            "others": [o["points"] for o in rec.get("others") or [] if len(o.get("points") or []) >= 3],
            # a roof terrace cut into the roof is open to the sky
            "openings": [o["polygon"] for o in roof.get("openings") or [] if len(o.get("polygon") or []) >= 3]}


def _roof_shape(roof: dict):
    """The plan the drawn roof covers (its outline less its terrace openings), a shapely geometry."""
    from shapely.ops import unary_union
    poly = _shp(roof["polygon"])
    holes = [_shp(h) for h in roof.get("openings") or []]
    return poly.difference(unary_union(holes)) if holes else poly


def mark_roof_cover(spaces: Sequence[dict], building: dict) -> None:
    """Every space under the building's drawn roof (``drawn_roof``) is covered (mutated): ``cover`` ``roof``,
    ``cover_source`` ``building_roof`` and ``cover_reason``, when at least ``ROOF_COVER["share"]`` of it lies under the
    drawn outline and the eaves stand ``clear_m`` or more over its floor (a balcony under the main roof, a terrace
    under an overhang drawn over it). Its furniture and materials are not touched."""
    roof = drawn_roof(building)
    if roof is None:
        return
    poly = _roof_shape(roof)
    for s in spaces:
        sp = _shp(s["polygon"])
        if sp.area <= 0:
            continue
        share = sp.intersection(poly).area / sp.area
        if share < ROOF_COVER["share"]:
            continue
        if roof["eaves_z"] is not None and roof["eaves_z"] - float(s["z"]) < ROOF_COVER["clear_m"]:
            continue
        if roof["eaves_z"] is not None and roof["eaves_z"] - float(s["z"]) > ROOF_COVER["max_m"] + 1e-6:
            continue                       # 29 Oct 2026: too high over it to be its cover (a storey or more)
        was = s.get("cover")
        s["cover"], s["cover_source"] = "roof", "building_roof"
        s["cover_reason"] = (f"{share:.0%} of it lies under the building's roof as drawn ({roof['source']})"
                             + (f", its eaves {roof['eaves_z'] - float(s['z']):.2f} m over its floor"
                                if roof["eaves_z"] is not None else "")
                             + (f" (its word gave '{was}')" if was not in (None, "roof") else ""))


def space_doors(poly, level_id: str, doors: Sequence[dict]) -> list[dict]:
    """The outside doors of ``level_id`` that open onto ``poly``: their probe (``door_probe`` out of the face) lies
    on it or within ``door_reach``."""
    from shapely.geometry import Point

    sp = _shp(poly)
    out = []
    for d in doors:
        if d.get("level_id") != level_id:
            continue
        f, o = d["face"], d["outward"]
        probe = (f[0] + o[0] * SPACE["door_probe"], f[1] + o[1] * SPACE["door_probe"])
        if sp.distance(Point(probe)) <= SPACE["door_reach"]:
            out.append(d)
    return out


def _held_by(a: dict, building: dict, level_id: str) -> Optional[str]:
    """What already holds a space label: a room of its level, or a built site surface near it."""
    from shapely.geometry import Point

    p = Point(a["anchor"])
    for r in building.get("rooms") or []:
        if r.get("level_id") == level_id and len(r.get("polygon") or []) >= 3 and _shp(r["polygon"]).contains(p):
            return f"the room {r['id']}"
    site = building.get("site") or {}
    for key in ("paving", "grass", "parking", "pools"):
        for s in site.get(key) or []:
            if not isinstance(s, dict) or s.get("build") is False or len(s.get("polygon") or []) < 3:
                continue
            if s.get("area_id") and s.get("area_id") == a.get("id") and _shp(s["polygon"]).distance(p) <= \
                    SPACE["label_reach_m"]:
                return f"the {key} surface {s.get('id')}"
            if _shp(s["polygon"]).distance(p) <= 0.05:
                return f"the {key} surface {s.get('id')}"
    return None


def _columns(building: dict) -> list[dict]:
    """The drawn columns of the site symbols (``type_site_decor``: ``inferred_as`` column), one per place."""
    out = []
    for d in (building.get("site") or {}).get("decor") or []:
        if isinstance(d, dict) and d.get("inferred_as") == "column" and d.get("center"):
            if any(G.distance(c["center"], d["center"]) <= 0.1 for c in out):
                continue
            out.append(d)
    return out


def _rooms_union(building: dict, level_ids: Sequence[str]):
    """The rooms of the levels (the footprints of the building there that the level's wall outline may leave out: a
    room past a jog of the outline), unioned; None when there are none (a drawn open-air room is no part of it)."""
    from shapely.ops import unary_union

    polys = []
    for r in building.get("rooms") or []:
        if r.get("level_id") in level_ids and len(r.get("polygon") or []) >= 3 and \
                str(r.get("room_type") or "") not in OPEN_AIR_ROOM_TYPES:
            p = _shp(r["polygon"])
            if not p.is_empty:
                polys.append(p)
    return unary_union(polys) if polys else None


from wenart.levels.rules import OPEN_AIR_ROOM_TYPES            # noqa: E402 - one list (round S7)


def building_solid(building: dict, level_ids: Sequence[str], outlines: dict):
    """The building as one shape (round S7; pure): the wall outline of each level in ``level_ids`` and the rooms of those
    levels, unioned; None when there is none."""
    from shapely.ops import unary_union

    solid = [_shp(outlines[lid]) for lid in level_ids if len(outlines.get(lid) or []) >= 3]
    rooms = _rooms_union(building, level_ids)
    if rooms is not None:
        solid.append(rooms)
    return unary_union(solid) if solid else None


def building_cut(sp, building: dict, level_ids: Sequence[str], outlines: dict, always: bool, anchor=None,
                 open_m: float = 0.0):
    """``(shape, record)``: the space ``sp`` with the building cut out (round S7, 13 Dec 2026, real13: an inferred rectangle
    reached into the bathroom the level's wall outline leaves out, so a door of the bathroom 'landed' on it). The
    building is the wall outline of each level in ``level_ids`` and the rooms of those levels. ``always`` (an inferred
    rectangle): cut however little overlaps; else (a drawn face) only an overlap of ``overlap_m2`` or more. ``record``
    says what was cut (None when nothing). The part kept is the one holding ``anchor``, else the largest. ``open_m``:
    the building's jogs narrower than twice this do not cut (``COVER_SHAPE["notch_m"]`` for a roof)."""
    from shapely.geometry import Point

    from wenart import robust as RB

    solid = building_solid(building, level_ids, outlines)
    if solid is None:
        return sp, None
    if open_m > 0:                  # the building without its jogs narrower than twice ``open_m`` (a pilaster, a reveal)
        body = solid.buffer(-open_m, join_style=2, mitre_limit=10.0).buffer(open_m, join_style=2, mitre_limit=10.0)
        solid = body if not body.is_empty else solid
    over = RB.overlay("intersection", sp, solid).area
    if over <= (1e-4 if always else SPACE["overlap_m2"]):
        return sp, None
    rest = RB.overlay("difference", sp, solid)
    parts = [g for g in getattr(rest, "geoms", [rest]) if g.geom_type == "Polygon" and g.area > 0.05]
    if not parts:
        return sp, {"cut_m2": round(over, 3), "kept": False}
    keep = next((g for g in parts if anchor is not None and g.buffer(0.01).contains(Point(anchor))),
                max(parts, key=lambda g: g.area))
    return keep, {"cut_m2": round(over, 3), "kept": True}


def _door_height(building: dict, door_id, default: float = _R["canopy_door_height_m"]) -> float:
    for o in building.get("openings") or []:
        if o.get("id") == door_id and isinstance(o.get("height"), (int, float)) and float(o["height"]) > 0.5:
            return float(o["height"])
    return float(default)


def _k_of(params: Optional[dict], prefixes: Sequence[str] = ("canopy_", "roof_surface_")) -> dict:
    """The named S7 thresholds: ``SPACE`` (= defaults.yaml ``levels:``) with a brief's ``levels:`` block over it."""
    return dict({key: SPACE[key] for key in SPACE if key.startswith(tuple(prefixes))}, **{
        key: v for key, v in (params or {}).items() if key.startswith(tuple(prefixes)) and isinstance(v, (int, float))})


CANOPY_MARK_SKIP = ("threshold", "entrance", "ground_natural", "slope_top")    # level marks that are not the level of a canopy


def canopy_marks(a: dict, level_id: str, marks: Sequence[dict], polygon=None, params: Optional[dict] = None) -> list:
    """The level marks that give a canopy label its level (round S7; pure): a mark of the label's own plan (a mark of
    another storey's copy of the drawing at the same place is that storey's), not a door threshold or a ground mark,
    inside the label's outline ``polygon`` or within ``canopy_mark_reach_m`` of its anchor (a canopy is drawn with its level
    beside it: real11's '+2.50' and '+2.70' on the arc)."""
    from shapely.geometry import Point

    k = _k_of(params)
    anchor = Point(float(a["anchor"][0]), float(a["anchor"][1]))
    shape = _shp(polygon) if polygon is not None and len(polygon) >= 3 else None
    out = []
    for m in marks or []:
        if m.get("level_id") not in (None, level_id) or m.get("point") is None or m.get("z") is None \
                or m.get("kind") in CANOPY_MARK_SKIP:
            continue
        p = Point(float(m["point"][0]), float(m["point"][1]))
        if p.distance(anchor) <= k["canopy_mark_reach_m"] or (shape is not None and shape.buffer(1e-6).contains(p)):
            out.append(m)
    return out


def canopy_evidence(a: dict, level_id: str, marks: Sequence[dict], params: Optional[dict] = None) -> tuple:
    """How much of the drawing stands behind a canopy label (round S7; pure; higher is more): ``(drawn face, closed strokes,
    level marks at it, stated area)``. Two labels of one door (the same canopy drawn on two storeys' plans): the one with
    the drawing wins; the storey order only breaks a tie."""
    face = len(a.get("polygon") or []) >= 3
    strokes = (not face) and isinstance(a.get("outline_inferred"), dict) and len(a["outline_inferred"].get("polygon") or []) >= 3
    poly = a.get("polygon") if face else (a["outline_inferred"].get("polygon") if strokes else None)
    return (int(face), int(strokes), len(canopy_marks(a, level_id, marks, poly, params)), int(stated_area(a) is not None))


def inner_corner_span(solid, face, out, side, half: float, reach: float, probe: float) -> Optional[tuple]:
    """``(left, right)``: how far the building stands from a door along its facade on each side, when it stands on both
    (round S7; pure): the door is in an inner corner and the canopy over it spans wall to wall. Walks along the facade
    line ``probe`` out of the wall face (``canopy_wing_m``: what projects less is a pilaster or a reveal, no wing) up to
    ``reach``; None when either side is open."""
    from shapely.geometry import Point

    if solid is None:
        return None
    ends = []
    for sign in (-1.0, 1.0):
        s, hit = max(half, 0.1), None
        while s <= reach:
            p = (face[0] + side[0] * sign * s + out[0] * probe, face[1] + side[1] * sign * s + out[1] * probe)
            if solid.contains(Point(p)):
                lo_s, hi_s = s - 0.1, s                         # the wing's face, to a millimetre
                for _ in range(7):
                    mid = (lo_s + hi_s) / 2.0
                    q = (face[0] + side[0] * sign * mid + out[0] * probe, face[1] + side[1] * sign * mid + out[1] * probe)
                    lo_s, hi_s = (lo_s, mid) if solid.contains(Point(q)) else (mid, hi_s)
                hit = hi_s
                break
            s += 0.1
        if hit is None:
            return None
        ends.append(hit)
    return ends[0], ends[1]


def canopy_space(a: dict, level_id: str, levels: Sequence[dict], outlines: dict, doors: Sequence[dict],
                 building: dict, st: Optional[dict], params: Optional[dict] = None,
                 marks: Sequence[dict] = ()) -> tuple[Optional[dict], str]:
    """The canopy a label names (round S7, 13 Dec 2026; real13's 'GİRİŞ SAÇAĞI'; pure): ``(part, reason)``. A canopy is a roof
    over the outer door it stands in front of, never a floor: ``part`` is None (with the ``reason``) when no outer door
    of the label's storey or the storey under it lies within ``canopy_door_reach_m`` in front of the label, else
    ``{"polygon", "method", "why", "z", "z_source", "roof", "door", "door_level_id", "doors_covered", "shape_read"}``.

    Its outline: the label's own (a drawn face, or the strokes the reader closed), else a rectangle in front of the door:
    where the building stands on both sides of the door within ``canopy_span_reach_m`` (an inner corner) from wall to
    wall, else the door's width and ``canopy_side_m`` past each jamb; ``canopy_depth_m`` out of the wall face, deeper where
    the label's text stands farther out, or as the stated area says (every depth within ``canopy_depth_min_m`` to
    ``canopy_depth_max_m``); the building (its outlines and rooms) is cut out. A rectangle is a default, not the drawn
    shape: ``shape_read`` False, and the caller lists it as a finding.

    Its height, in this order: the level marks at the label (``canopy_marks``: two marks within ``canopy_slab_max_m`` are
    the underside and the top, one is the top); the floor of the label's storey when that is the storey over the door's
    and lies within ``canopy_storey_reach_m`` over its head; else ``canopy_head_gap_m`` over the door's head. The roof
    is a flat light roof falling away from the wall with no posts (a cantilever)."""
    from shapely.geometry import Point, Polygon

    k = _k_of(params)
    by_id = {lv["id"]: lv for lv in levels}
    lv = by_id[level_id]
    elev = float(lv["elevation"])
    below = [x for x in levels if float(x["elevation"]) < elev - 0.5]
    under = max(below, key=lambda x: float(x["elevation"]), default=None)
    reachable = {level_id} | ({under["id"]} if under is not None else set())
    anchor = (float(a["anchor"][0]), float(a["anchor"][1]))
    found = []
    for d in doors:
        if d.get("level_id") not in reachable:
            continue
        v = (anchor[0] - d["face"][0], anchor[1] - d["face"][1])
        along = v[0] * d["outward"][0] + v[1] * d["outward"][1]
        dist = math.hypot(*v)
        if along >= -0.05 and dist <= k["canopy_door_reach_m"]:
            found.append((dist, d.get("level_id") != level_id, d))
    if not found:
        return None, (f"no outer door of {level_id}" + (f" or of {under['id']}" if under is not None else "")
                      + f" lies within {k['canopy_door_reach_m']:g} m in front of the label: a canopy is a roof over "
                        f"a door, and no door is read for it (a canopy label drawn again on a storey above is the "
                        f"one of the storey under it seen from above)")
    dist, _other, door = min(found, key=lambda x: (round(x[0], 3), x[1]))
    f, o = door["face"], door["outward"]
    t = (-o[1], o[0])
    door_w = float(door.get("width") or 0.9)
    width = door_w + 2.0 * k["canopy_side_m"]
    label_out = max(0.0, (anchor[0] - f[0]) * o[0] + (anchor[1] - f[1]) * o[1])
    lo, hi = k["canopy_depth_min_m"], k["canopy_depth_max_m"]
    shape_read = True
    if len(a.get("polygon") or []) >= 3:
        poly, method, size_why = a["polygon"], "drawn face", "the closed face the reading found around the label"
    elif isinstance(a.get("outline_inferred"), dict) and len(a["outline_inferred"].get("polygon") or []) >= 3:
        poly, method = a["outline_inferred"]["polygon"], "strokes"
        size_why = a["outline_inferred"].get("reason") or "closed from the drawn strokes"
    else:
        shape_read = False
        if st:
            depth, size_why = min(hi, max(lo, st["m2"] / width)), f"the stated {st['m2']:.2f} m² over its {width:.2f} m width"
        else:
            depth = min(hi, max(k["canopy_depth_m"], label_out + k["canopy_label_margin_m"]))
            size_why = (f"the named default depth {k['canopy_depth_m']:g} m, {k['canopy_label_margin_m']:g} m past the "
                        f"label's text where that stands farther out")
        span = None if st else inner_corner_span(building_solid(building, [door["level_id"]], outlines), f, o, t, door_w / 2.0, k["canopy_span_reach_m"], k["canopy_wing_m"])
        too_wide = bool(span) and sum(span) > k["canopy_span_max_m"]
        if too_wide:                                       # wider than a real canopy runs: the door's default, with the reason
            span = None
        left, right = (span if span else (width / 2.0, width / 2.0))
        c = (f[0], f[1])
        poly = [[c[0] - t[0] * left, c[1] - t[1] * left], [c[0] + t[0] * right, c[1] + t[1] * right],
                [c[0] + t[0] * right + o[0] * depth, c[1] + t[1] * right + o[1] * depth],
                [c[0] - t[0] * left + o[0] * depth, c[1] - t[1] * left + o[1] * depth]]
        if span:
            method = "canopy spanning its inner corner"
            size_why = (f"{left + right:.2f} m wide, wall to wall (the building stands {left:.2f} m and {right:.2f} m "
                        f"from the door's middle), {depth:.2f} m out of the wall face ({size_why})")
        else:
            method = "canopy over its door"
            size_why = (f"{width:.2f} m wide (the door's {door_w:.2f} m and {k['canopy_side_m']:g} m past each jamb), "
                        f"{depth:.2f} m out of the wall face ({size_why})")
            if too_wide:
                size_why += (f"; the building stands on both sides, but wall to wall is more than the "
                             f"{k['canopy_span_max_m']:g} m a canopy spans (canopy_span_max_m)")
    sp = Polygon([(float(x), float(y)) for x, y in poly])
    sp = sp if sp.is_valid else sp.buffer(0)
    sp, cut = building_cut(sp, building, [level_id, door["level_id"]], outlines, always=True,
                           open_m=COVER_SHAPE["notch_m"])
    if sp.is_empty or sp.geom_type != "Polygon" or sp.area < k["canopy_min_area_m2"]:
        return None, f"the canopy over {door['id']} keeps less than {k['canopy_min_area_m2']:g} m² once the building is cut out"
    ring = _ccw(_coords(sp.simplify(0.005)))
    # the heights, in this order: the label's level marks, the plan floor (the label drawn on the storey over the door's),
    # the door's head and a clear gap over it
    head = float(door["threshold"]) + _door_height(building, door["id"], k["canopy_door_height_m"])
    thick = SPACE["roof_t"]
    bottom = head + k["canopy_head_gap_m"]
    top = bottom + thick
    z_src = f"{k['canopy_head_gap_m']:g} m over the head of {door['id']} ({head:+.2f} m), the slab {thick:g} m thick"
    own = float(by_id[level_id]["elevation"])
    at_label = canopy_marks(a, level_id, marks, ring, params)
    used = False
    if at_label:
        zs = sorted(float(m["z"]) for m in at_label)
        raws = ", ".join(str(m.get("raw") or m.get("id")) for m in at_label)
        gap = zs[-1] - zs[0]
        m_top = zs[-1]
        m_bot = zs[0] if 0.05 <= gap <= k["canopy_slab_max_m"] else m_top - thick
        if m_bot >= head + k["canopy_head_gap_m"] - 1e-6:
            bottom, top, thick, used = m_bot, m_top, m_top - m_bot, True
            what = (f"the underside {m_bot:+.2f} m and the top {m_top:+.2f} m" if 0.05 <= gap <= k["canopy_slab_max_m"]
                    else f"the top {m_top:+.2f} m")
            z_src = f"the level mark(s) {raws} at the label ({what}), over the head of {door['id']} ({head:+.2f} m)"
        else:
            z_src += f"; the level mark(s) {raws} at the label lie under the door's head and are not taken"
    if not used and door["level_id"] != level_id and own - thick >= bottom - 1e-6 and own - bottom <= k["canopy_storey_reach_m"]:
        top = own
        bottom = top - thick
        z_src = (f"the floor of {level_id} ({own:+.2f} m), the slab of the plan the label is drawn on, over the head "
                 f"of {door['id']} ({head:+.2f} m)")
    # the roof falls away from the wall
    origin = min(ring, key=lambda p: (p[0] - f[0]) * o[0] + (p[1] - f[1]) * o[1])
    fall = SPACE["roof_fall"]
    plane = {"origin": [round(origin[0], 4), round(origin[1], 4)], "dir": [round(o[0], 6), round(o[1], 6)]}
    solid_w = [_shp(outlines[x]) for x in {level_id, door["level_id"]} if len(outlines.get(x) or []) >= 3]
    walls = solid_w[0].union(solid_w[1]) if len(solid_w) > 1 else (solid_w[0] if solid_w else None)
    open_edges = [[list(p), list(q)] for p, q in zip(ring, ring[1:] + ring[:1])
                  if walls is None or walls.distance(Point(G.segment_midpoint(p, q))) > k["canopy_open_edge_m"]]
    roof = {"kind": "light_roof", "polygon": [[round(x, 4), round(y, 4)] for x, y in ring],
            "area_m2": round(sp.area, 3), "roof_area_m2": round(sp.area, 3), "shaped": "the canopy's own outline",
            "top_z": round(top, 3), "thickness": round(thick, 3), "fall": fall, "plane": plane, "open_edges": open_edges,
            "posts": [], "inferred": True,
            "reason": (f"canopy over {door['id']}: a flat light roof of {sp.area:.2f} m², its top at {top:+.2f} m "
                       f"({z_src}), falling {fall * 100:.0f} % away from the wall, no posts (it is cantilevered), no floor, "
                       f"railing or steps (inferred)")}
    why = (f"{method}: {size_why}" + (f"; the building cut out ({cut['cut_m2']:.2f} m²)" if cut else ""))
    return {"polygon": roof["polygon"], "method": method, "why": why, "z": round(bottom, 3), "z_source": z_src,
            "roof": roof, "door": door["id"], "door_level_id": door["level_id"], "doors_covered": [door["id"]],
            "label_distance_m": round(dist, 2), "building_cut": cut, "shape_read": shape_read,
            "marks": [m.get("id") for m in at_label] if used else [],
            **({"outline": {k: oi[k] for k in ("layers", "entities", "bridges", "drawn_rectangle", "replaces", "outer_line") if oi.get(k) is not None}}
               if method == "strokes" and isinstance(oi := a.get("outline_inferred"), dict) else {})}, ""


def roof_surface(space: dict, why: str) -> dict:
    """The roof surface of a terrace labelled as not walkable (round S7, 13 Dec 2026; real13's 'GEZİLEMEYEN TERAS'; pure):
    a flat roof slab at the space's floor line covering its whole outline, in the house roof's covering, with no beams,
    posts, floor, railing or steps (``covering`` ``roof``)."""
    ring = _ccw(space["polygon"])
    thick = SPACE["slab_t"]
    top = float(space["z"])
    return {"kind": "light_roof", "polygon": [[round(x, 4), round(y, 4)] for x, y in ring],
            "area_m2": space["area_m2"], "roof_area_m2": space["area_m2"], "shaped": "the space's own outline",
            "top_z": round(top, 3), "thickness": thick, "fall": 0.0, "plane": None, "open_edges": [], "posts": [],
            "covering": "roof", "inferred": True,
            "reason": f"roof surface of {space['id']}: a flat {thick:g} m slab in the house roof's covering at {top:+.2f} m; {why}; "
                      f"no floor, railing or steps (inferred)"}


def roof_surface_support(space: dict, building: dict, levels: Sequence[dict], outlines: dict,
                         params: Optional[dict] = None) -> dict:
    """What a roof surface stands on (round S7, review pass 1; pure): the storey under it, and how much of its outline lies
    over that storey's building (its wall outline and rooms). ``{"level_id", "covered_m2", "fraction", "slab_under",
    "owner", "reason"}``: with ``roof_surface_support_min`` or more of it over the storey below, a floor slab lies under
    it (the storey's own), its ``owner`` is the exposed roof (it builds the finish and the parapet on that slab) and S7
    builds no slab of its own (coplanar faces); with less, nothing holds it: S7 builds the slab and a parapet of the
    facade look on its free edges (``owner`` ``space``) and the caller lists the finding."""
    k = _k_of(params)
    z = float(space["z"])
    below = [lv for lv in levels if float(lv["elevation"]) < z - 0.5]
    under = max(below, key=lambda lv: float(lv["elevation"]), default=None)
    poly = _shp(space["polygon"])
    area = max(poly.area, 1e-9)
    solid = building_solid(building, [under["id"]], outlines) if under is not None else None
    covered = poly.intersection(solid).area if solid is not None else 0.0
    frac = covered / area
    ok = frac >= k["roof_surface_support_min"]
    where = (f"{covered:.2f} m² of its {poly.area:.2f} m² lie over the building of {under['id']}" if under is not None
             else "no storey lies under it")
    return {"level_id": under["id"] if under is not None else None, "covered_m2": round(covered, 3),
            "fraction": round(frac, 3), "slab_under": ok, "owner": "exposed_roof" if ok else "space",
            "reason": (f"{where}: " + ("the floor slab of that storey lies under it, so the exposed roof builds its finish "
                                       "and parapet and no slab is built here (coplanar faces)" if ok else
                                       "nothing holds it up, so a slab and a parapet of the facade look are built here"))}


def roof_surface_parapet(space: dict, outline: Sequence, params: Optional[dict] = None) -> dict:
    """The parapet of a roof surface with nothing under it (round S7; pure): the edges of its outline that are not along the
    building (``canopy_open_edge_m`` from the level's wall outline), ``roof_surface_parapet_m`` high and
    ``roof_surface_parapet_t_m`` thick, in the facade's look."""
    from shapely.geometry import Point

    k = _k_of(params)
    ring = _ccw(space["polygon"])
    walls = _shp(outline) if len(outline or []) >= 3 else None
    edges = [[list(p), list(q)] for p, q in zip(ring, ring[1:] + ring[:1])
             if G.distance(p, q) >= 0.2 and (walls is None or walls.distance(Point(G.segment_midpoint(p, q))) > k["canopy_open_edge_m"])]
    return {"edges": edges, "height_m": k["roof_surface_parapet_m"], "thickness_m": k["roof_surface_parapet_t_m"],
            "look": "facade"}


STRIP_RULE = "unlabelled_strip"          # round S21 (18 Dec 2026): ``ingest.outdoor_strips``


def strip_kind(row: dict, level_id: str, levels: Sequence[dict], outlines: dict, params: Optional[dict] = None) -> tuple[dict, dict]:
    """``(kind record, decision)`` of an unlabelled strip's bay (round S21; pure apart from shapely): a loggia when the storey above
    spans it (its wall outline covers at least ``strip_above_cover_min`` of the bay), else a balcony. The decision says what was measured."""
    from wenart.ingest.outdoor_strips import strip_params

    P = strip_params(params)
    me = next((lv for lv in levels if lv.get("id") == level_id), None)
    above = None
    if me is not None:
        up = [lv for lv in levels if float(lv["elevation"]) > float(me["elevation"]) + 0.5]
        above = min(up, key=lambda lv: float(lv["elevation"])) if up else None
    share, why = 0.0, "no storey above"
    if above is not None:
        out = outlines.get(above["id"]) or []
        if len(out) >= 3:
            sp = _shp(row["polygon"])
            share = _shp(out).intersection(sp).area / sp.area if sp.area > 0 else 0.0
            why = f"the wall outline of {above['id']} covers {share * 100:.0f} % of it"
        else:
            why = f"{above['id']} has no wall outline"
    loggia = above is not None and share >= P["strip_above_cover_min"]
    kind = "loggia" if loggia else "balcony"
    sk = {"kind": kind, "cover": "building" if loggia else None, "word": "strip", "walkable": True}
    return sk, {"kind": kind, "above": above["id"] if above is not None else None, "above_cover": round(share, 3),
                "reason": f"{kind}: {why} (a loggia when it covers at least {P['strip_above_cover_min'] * 100:.0f} %)",
                "decided_by": "code", "rule": STRIP_RULE}


def strip_areas(site: dict, levels: Sequence[dict], outlines: dict, params: Optional[dict] = None) -> list[dict]:
    """The bays of ``site.outdoor_strips`` as area records the space loop reads (round S21): ``{id, level_id, label, polygon, anchor,
    evidence, strip}`` with ``strip`` the reading's record and the kind decision (pure apart from shapely)."""
    out = []
    for r in site.get("outdoor_strips") or []:
        if not isinstance(r, dict) or len(r.get("polygon") or []) < 3 or not r.get("level_id"):
            continue
        if r.get("space") and r["space"].get("built") is False and r["space"].get("finding") == "answer":
            continue                                      # the reasoning reader answered not_outdoor
        lv = [x for x in levels if x["id"] == r["level_id"]]
        if not lv:
            out.append({"id": f"sa_{r['id']}", "level_id": r["level_id"], "label": None, "polygon": r["polygon"], "anchor": r["polygon"][0],
                        "evidence": r.get("evidence") or [], "strip": r, "strip_kind": None, "strip_row": r})
            continue
        sk, decision = strip_kind(r, r["level_id"], levels, outlines, params)
        ans = r.get("answer") if isinstance(r.get("answer"), dict) else None
        if ans and ans.get("kind") == sk["kind"]:
            # review pass 1, M3: the reasoning reader's answer equals the code's kind: the decision is the reader's, confirmed (not asked again)
            decision = dict(decision, decided_by="agent", confirmed=True, model=ans.get("model"), round=ans.get("round"),
                            reason=f"{decision['reason']}; confirmed by the reasoning reader's decision {ans.get('decision')}: {ans.get('reason')}")
        elif ans and ans.get("kind") in ("loggia", "balcony", "terrace"):
            # the reasoning reader named it (``ingest.agent_outdoor.apply_kind``; code checked it against the storey above)
            decision = dict(decision, kind=ans["kind"], decided_by="agent", was=sk["kind"], model=ans.get("model"), round=ans.get("round"),
                            reason=f"{ans['kind']}: the reasoning reader's decision {ans.get('decision')}: {ans.get('reason')}")
            sk = dict(sk, kind=ans["kind"], cover="building" if ans["kind"] == "loggia" else None)
        c = _shp(r["polygon"]).representative_point()
        out.append({"id": f"sa_{r['id']}", "level_id": r["level_id"], "label": f"unlabelled {sk['kind']}", "label_raw": None,
                    "polygon": r["polygon"], "anchor": [round(c.x, 4), round(c.y, 4)], "evidence": [
                        dict(e, file=e.get("file") or "") for e in (r.get("evidence") or []) if isinstance(e, dict)],
                    "strip": r, "strip_kind": (sk, decision), "strip_row": r})
    return out


def strip_record(row: dict, decision: dict, params: Optional[dict] = None) -> dict:
    """The fields a built bay of an unlabelled strip adds to its space record (round S21; contract ``check_unlabelled_strip``): ``strip``
    (what the reading found: the glazing wall, the outer line, the symbols, the bay's place in its strip, and the kind decision), the guard on
    the outer line (``guard``: its kind from the drawn line, parapet or railing, its height and the edge the site builder puts it on) and
    ``decided_by: code``."""
    from wenart.ingest.outdoor_strips import strip_params

    P = strip_params(params)
    outer = row["outer_line"]
    kind = "parapet" if outer.get("kind") == "double" else "railing"
    return {
        "strip": {"rule": STRIP_RULE, "id": row["id"], "glazing": row["glazing"], "outer_line": outer, "cell": row.get("cell"),
                  "cells": row.get("cells"), "depth_m": row.get("depth_m"), "furniture": row.get("furniture") or [],
                  "strip_furniture": row.get("strip_furniture") or [], "decision": decision, "reason": row.get("reason")},
        "guard": {"kind": kind, "height_m": P["strip_parapet_m"], "thickness_m": (round(max(float(outer["gap_m"]), P["strip_parapet_t_min_m"]), 3) if kind == "parapet" else None),
                  "edge": [list(p) for p in outer["line"]], "source": "the drawn outer line",
                  "reason": f"{'a double' if kind == 'parapet' else 'a single'} outer line is drawn: a {kind} {P['strip_parapet_m']:g} m high stands on it"},
        "guard_edges": [[list(p) for p in outer["line"]]],
        "decided_by": "code",
    }


def outdoor_spaces(building: dict, levels: Sequence[dict], outlines: dict, marks: Sequence[dict],
                   doors: Sequence[dict], gz, inferred: list, warnings: list,
                   conflicts: Optional[list] = None, params: Optional[dict] = None) -> list[dict]:
    """``site.outdoor_spaces`` (pure apart from ``inferred`` / ``warnings`` / ``conflicts``; module docstring). ``levels``: the base
    levels; ``outlines``: each level's wall outline; ``marks``: the level marks; ``doors``: the outside doors
    (``{"id", "level_id", "face", "outward", "threshold", "width"}``); ``gz(x, y)``: the ground. ``params``: the level
    rules of the brief (``levels.rules.level_params``; the ``canopy_*`` keys)."""
    from shapely.geometry import Point

    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    # 28 Nov 2026 (round 5b fix-up, OPENINGS2-8: real15's refusal stayed after a door made the space built): R16's
    # refusals are made again on every run of this step and of ``outdoor_checks.unreached`` after it
    from wenart.ingest import outdoor_checks as OC
    if site.get("outdoor_spaces_refused"):
        site["outdoor_spaces_refused"] = [x for x in site["outdoor_spaces_refused"] if not (
            isinstance(x, dict) and (x.get("refused") or {}).get("rule") in OC.RULES)]
        if not site["outdoor_spaces_refused"]:
            site.pop("outdoor_spaces_refused")
    by_id = {lv["id"]: lv for lv in levels}
    order = sorted(levels, key=lambda lv: float(lv["elevation"]))
    # 13 Dec 2026 (round S5): the ground floor is the street storey the levels model decided (``rules.ground_floor_of``)
    from wenart.levels.rules import ground_floor_of
    ground_lv = ground_floor_of(order, building.get("level_inference"))
    ground_id = ground_lv["id"] if ground_lv else None
    out: list[dict] = []
    seen_ids: dict = {}
    covered_doors: dict = {}                    # a door's canopy (round S7): one roof per door

    def new_id(a: dict, level_id: str) -> str:
        base = str(a.get("id") or f"sa_{level_id}_{B.slugify(a.get('label') or 'space')}").replace("sa_", "os_", 1)
        seen_ids[base] = seen_ids.get(base, 0) + 1
        sid = base if seen_ids[base] == 1 else f"{base}_{seen_ids[base]}"
        if seen_ids[base] == 2:                         # the first of a repeated id gets its number too
            first = next(s for s in out if s["id"] == base)
            first["id"] = f"{base}_1"
        return sid

    # the canopy labels: where two cover one door (the same canopy drawn on two storeys' plans) the one with the drawing
    # behind it wins (a face, strokes, level marks, a stated area), the order of the plans only breaks a tie (round S7)
    canopy_pick: dict = {}
    canopy_rivals: dict = {}                              # door -> [(label id, evidence tuple)] of every label that reaches it
    for i_a, a in enumerate(site.get("areas") or []):
        if not isinstance(a, dict) or not a.get("anchor") or not (space_kind(a.get("label_raw") or a.get("label")) or {}).get("kind") == "canopy":
            continue
        lid = a.get("level_id") or ground_id
        if lid not in by_id or _held_by(a, building, lid) is not None:
            continue
        try:
            cand, _why = canopy_space(a, lid, levels, outlines, doors, building, stated_area(a), params, marks)
        except Exception:  # noqa: BLE001 - judged again in the main loop, where the failure is logged
            continue
        if cand is not None:
            rank = (canopy_evidence(a, lid, marks, params), -i_a)
            canopy_rivals.setdefault(cand["door"], []).append((a.get("id"), rank[0]))
            if cand["door"] not in canopy_pick or rank > canopy_pick[cand["door"]][0]:
                canopy_pick[cand["door"]] = (rank, a.get("id"))

    strip_rows = strip_areas(site, levels, outlines, params)
    for a in list(site.get("areas") or []) + strip_rows:
        if not isinstance(a, dict) or not a.get("anchor"):
            continue
        sk = a["strip_kind"][0] if a.get("strip_kind") else (None if a.get("strip") else space_kind(a.get("label_raw") or a.get("label")))
        if sk is None:
            if a.get("strip"):                          # round S21: a strip of a level that is no base level
                a["strip_row"]["space"] = {"built": False, "reason": f"its level {a['level_id']} is no base level (an alternative)"}
            continue
        if a.get("level_id") and a["level_id"] not in by_id:
            a["space"] = {"built": False, "reason": f"its level {a['level_id']} is no base level (an alternative)"}
            continue
        level_id = a.get("level_id") or ground_id
        if level_id is None:
            continue
        lv = by_id[level_id]
        held = _held_by(a, building, level_id)
        if held is not None:
            a["space"] = {"built": False, "reason": f"held by {held}"}
            continue
        st = stated_area(a)
        outline = outlines.get(level_id) or []
        if sk["kind"] == "canopy":
            # 13 Dec 2026 (round S7, real13: the canopy label became a roofed porch with a floor, 25 m² 8 m up, and a deck
            # at the ground): a canopy is a roof over the outer door it stands in front of: no floor, railing or steps
            part, why_not = canopy_space(a, level_id, levels, outlines, doors, building, st, params, marks)
            if part is not None and part["door"] in canopy_pick and canopy_pick[part["door"]][1] != a.get("id"):
                part, why_not = None, (f"the door {part['door']} is covered by the canopy of the label {canopy_pick[part['door']][1]} "
                                       f"(more of the drawing stands behind it: a face, strokes, level marks or a stated area; the "
                                       f"order of the plans only breaks a tie): the same canopy drawn on another storey's plan, "
                                       f"one roof per door")
            elif part is not None and part["door"] in covered_doors:
                part, why_not = None, (f"the door {part['door']} is covered by the canopy {covered_doors[part['door']]} "
                                       f"already: the same canopy drawn on another storey's plan, one roof per door")
            if part is None:
                warnings.append(f"outdoor space {a.get('id')} ({a.get('label')}) on {level_id} not built: {why_not} "
                                f"(S7 canopy; a finding to review)")
                a["space"] = {"built": False, "reason": why_not, "finding": "S7"}
                OC.record_refusal(building, a, level_id, a.get("polygon"), None, why_not, rule=OC.CANOPY_RULE)
                continue
            sid = new_id(a, level_id)
            roof = part["roof"]
            samples = [tuple(q) for q in part["polygon"]] + [sp_c for sp_c in [_shp(part["polygon"]).representative_point().coords[0]]]
            gzs = [gz(x, y) for x, y in samples]
            ev = [dict(e) for e in a.get("evidence") or [] if isinstance(e, dict)][:3]
            ev.append({"file": (ev[0].get("file") if ev else "") or "", "method": "inferred", "confidence": 0.6,
                       "rule": "outdoor_space", "text": f"{part['method']}: {part['why']}"})
            out.append({"id": sid, "area_id": a.get("id"), "label": a.get("label"), "kind": "canopy", "cover": "roof",
                        "word": sk["word"], "level_id": level_id, "polygon": part["polygon"],
                        "area_m2": roof["area_m2"], "stated_area_m2": st["m2"] if st else None,
                        "stated_text": st["text"] if st else None, "method": part["method"], "z": part["z"],
                        "z_source": part["z_source"],
                        "ground": {"min": round(min(gzs), 3), "mean": round(sum(gzs) / len(gzs), 3),
                                   "max": round(max(gzs), 3)},
                        "elevated": False, "doors": [], "steps": None, "columns": [], "roof": roof, "posts": [],
                        "inferred": True, "evidence": ev, "roof_only": True, "walkable": False,
                        "covers_doors": part["doors_covered"], "door_level_id": part["door_level_id"],
                        "canopy": {"rule": OC.CANOPY_RULE, "door": part["door"], "label_distance_m": part["label_distance_m"],
                                   "building_cut": part["building_cut"], "reason": part["why"],
                                   "shape_read": part["shape_read"], "marks": part["marks"]},
                        **({"decided_by": "code"} if len(canopy_rivals.get(part["door"]) or []) > 1 else {}),
                        **({"outline": part["outline"]} if part.get("outline") else {}),        # the drawn strokes the canopy is read from (ids kept)
                        "reason": (f"canopy '{a.get('label')}' on {level_id}: a roof over {part['door']} "
                                   f"({part['door_level_id']}), {roof['area_m2']:.2f} m², {part['method']}; its top "
                                   f"{roof['top_z']:+.2f} m ({part['z_source']}); no floor, railing or steps (inferred)")})
            a["space"] = {"built": True, "id": sid}
            if len(canopy_rivals.get(part["door"]) or []) > 1:
                # two labels reach this door: what code compared (face, strokes, marks, stated area), the winner and the others
                out[-1]["canopy"]["evidence_compared"] = {
                    "fields": ["drawn_face", "closed_strokes", "level_marks", "stated_area"], "decided_by": "code",
                    "winner": {"area": a.get("id"), "evidence": list(canopy_pick[part["door"]][0][0])},
                    "others": [{"area": i, "evidence": list(e)} for i, e in canopy_rivals[part["door"]] if i != a.get("id")]}
            if not part["shape_read"]:
                # the drawn shape is not read: the rectangle is a default; a finding, not only a word in the reason
                find = (f"canopy {sid} ('{a.get('label')}', {level_id}): default rectangle, drawn shape not read ({part['why']}); "
                        f"the drawing may hold a wider or deeper canopy (S7 canopy shape; a finding to review)")
                out[-1]["canopy"]["finding"] = {"rule": OC.CANOPY_SHAPE_RULE, "reason": find}
                warnings.append(find)
            covered_doors[part["door"]] = sid
            inferred.append({"item": f"outdoor space {sid}", "value": part["polygon"], "reason": out[-1]["reason"]})
            continue
        poly, method, why, extra = None, None, "", {}
        if a.get("strip"):
            # round S21 (18 Dec 2026): a bay of an unlabelled strip (``ingest.outdoor_strips``), outdoors by what stands in it
            poly, method = a["polygon"], "unlabelled strip"
            why = a["strip"].get("reason") or "an unlabelled strip with outdoor furniture"
        elif len(a.get("polygon") or []) >= 3:
            poly, method = a["polygon"], "drawn face"
            why = "the closed face the reading found around the label"
        elif isinstance(a.get("outline_inferred"), dict) and len(a["outline_inferred"].get("polygon") or []) >= 3:
            rec = a["outline_inferred"]
            poly, method, why = rec["polygon"], "strokes", rec.get("reason") or "closed from the drawn strokes"
            extra = {"layers": rec.get("layers"), "entities": rec.get("entities"), "bridges": rec.get("bridges")}
            if rec.get("outer_line"):          # round S3 (13 Dec 2026): closed by the drawn outer line of the slab (the record is a contract)
                from wenart.schema import contracts as CT
                extra["outer_line"] = rec["outer_line"]
                for problem in CT.check_outer_line(rec["outer_line"], f"{a.get('id')}.outer_line"):
                    warnings.append(f"outdoor space {a.get('id')}: {problem} (round S3 contract)")
            if rec.get("drawn_rectangle"):     # round S15 (17 Dec 2026): the rectangle the drawing draws round the label (the record is a contract)
                from wenart.schema import contracts as CT
                extra["drawn_rectangle"] = rec["drawn_rectangle"]
                if rec.get("replaces"):
                    extra["replaces"] = rec["replaces"]
                for problem in CT.check_drawn_rectangle(rec["drawn_rectangle"], f"{a.get('id')}.drawn_rectangle"):
                    warnings.append(f"outdoor space {a.get('id')}: {problem} (round S15 contract)")
        else:
            mine = [d for d in doors if d.get("level_id") == level_id]
            rect = rectangle_space(a["anchor"], outline, st["m2"] if st else None, mine, clip_to_slab=sk["kind"] == "balcony")
            if rect is not None:
                poly, method, why = rect["polygon"], rect["method"], rect["reason"]
                if rect.get("slab_clip"):          # round S3 (13 Dec 2026): cut to the slab's edge, logged
                    extra = {"slab_clip": rect["slab_clip"]}
        if poly is None:
            warnings.append(f"outdoor space {a.get('id')} ({a.get('label')}): no drawn outline and no facade within "
                            f"{SPACE['rect_reach']:g} m of the label: not built (to review)")
            a["space"] = {"built": False, "reason": "no outline and no facade near the label"}
            continue
        sp = _shp(poly)
        # the building cut out where the outline overlaps it (a rectangle; a drawn face that reaches into the walls)
        # 13 Dec 2026 (round S7, real13: a rectangle reached into a bathroom the level's wall outline leaves out, so the
        # bathroom's interior doors 'landed' on it): an inferred rectangle never crosses the building, the outline of its
        # level and the rooms of its level both; a drawn face is cut only past ``overlap_m2``
        from wenart import robust as RB
        cut_rec = None
        if len(outline) >= 3 or building.get("rooms"):
            sp, cut_rec = building_cut(sp, building, [level_id], {level_id: outline},
                                       always=str(method or "").startswith("rectangle"), anchor=a["anchor"])
        poly = _coords(sp)
        area = round(sp.area, 3)
        # 13 Dec 2026 (round S7): nobody walks a terrace its label says is not walkable: no door lands on it
        walkable = sk.get("walkable", True)
        on = space_doors(poly, level_id, doors) if walkable else []
        # 27 Nov 2026 (audit fix round 5a, R16; wenart.ingest.outdoor_checks): an upper rectangle no door lands on whose
        # own mark (outside the storey) is a lower floor is the space below seen from above: not built, a finding on
        # site.outdoor_spaces_refused (by area: a re-run gives the same); 28 Nov 2026 (fix-up decision): a space a door
        # lands on, with a drawn outline or its own label is never dropped: a rectangle off its stated area is a finding
        # (the doorless spaces are findings once every door is read, ``outdoor_checks.unreached``); an inferred upper
        # space stays within reach of the storeys under it
        from wenart.ingest import outdoor_checks as OC
        landed = OC.landing_doors(building, a, level_id, poly, [d["id"] for d in on], site.get("areas") or []) \
            if walkable else []
        refused, r16 = OC.verdict(a, sk["kind"], level_id, by_id, ground_id, method, poly, st["m2"] if st else None,
                                  landed, site.get("areas") or [], marks, space_kind, outline)
        if refused:
            warnings.append(f"outdoor space {a.get('id')} ({a.get('label')}) on {level_id} not built: {refused} (R16; "
                            f"a finding to review)")
            a["space"] = {"built": False, "reason": refused, "finding": "R16"}
            OC.record_refusal(building, a, level_id, poly, method, refused)
            continue
        if r16:
            warnings.append(f"outdoor space {a.get('id')} ({a.get('label')}) on {level_id}: {r16} (R16; a finding to "
                            f"review)")
        # 28 Nov 2026 (round 5b fix-up: round 5b's upper support folded into R16): an upper storey's space past the
        # storey under it, one rule (``outdoor_checks.upper_reach``), before its floor, roof and posts are derived
        upper_rec = None
        if level_id != ground_id:
            up = OC.upper_reach(building, a, level_id, by_id, ground_id, method, poly, outlines, landed)
            if up["action"] == "refused":
                warnings.append(f"outdoor space {a.get('id')} ({a.get('label')}) on {level_id} not built: "
                                f"{up['reason']} (R16 upper reach)")
                a["space"] = {"built": False, "reason": up["reason"], "finding": "R16"}
                OC.record_refusal(building, a, level_id, poly, method, up["reason"])
                continue
            if up["action"] in ("clipped", "kept"):
                upper_rec = {"action": up["action"], "below": up["below"], "reach_m": up["reach_m"],
                             "past_m2": up["past_m2"], "rule": OC.RULE, "reason": up["reason"]}
                warnings.append(f"outdoor space {a.get('id')} ({a.get('label')}) on {level_id}: {up['reason']} "
                                f"(R16 upper reach)")
            if up["action"] == "clipped":
                poly, why = up["polygon"], f"{why}; {up['reason']}"
                sp = _shp(poly)
                area = round(sp.area, 3)
                on = space_doors(poly, level_id, doors) if walkable else []
        # the floor: a level mark inside, else the doors' thresholds, else the level's floor
        # 27 Nov 2026 (audit H5): a ground mark the reader found in the space (``outdoor_area``) is its floor too
        inside = [m for m in marks if m.get("level_id") in (None, level_id) and m.get("point") is not None
                  and m.get("z") is not None and (m.get("kind") in ("threshold", "floor", "entrance") or (
                      m.get("outdoor_area") and m.get("kind") in ("ground_natural", "ground_finished", "slope_top")))
                  and sp.distance(Point(m["point"])) <= SPACE["mark_reach"]]
        if inside:
            z = sum(float(m["z"]) for m in inside) / len(inside)
            z_src = f"the level mark(s) {', '.join(str(m.get('raw') or m['id']) for m in inside)} inside it"
        elif on:
            zs = sorted(float(d["threshold"]) for d in on)
            z = zs[len(zs) // 2]
            z_src = f"the threshold of the door(s) {', '.join(d['id'] for d in on)} that open onto it"
        else:
            z = float(lv["elevation"])
            z_src = f"the floor of {level_id} (no door or level mark on it)"
        z = round(z, 3)
        on = [d for d in on if abs(float(d["threshold"]) - z) <= SPACE["door_level_tol"] + 1e-9]
        samples = [tuple(q) for q in poly] + [sp.representative_point().coords[0]]
        gzs = [gz(x, y) for x, y in samples]
        g = {"min": round(min(gzs), 3), "mean": round(sum(gzs) / len(gzs), 3), "max": round(max(gzs), 3)}
        # an upper floor's space high over the ground is a slab with a guard; a ground-floor space over a slope keeps
        # its base (retaining walls, stepped bands, a railing over a drop: the platform rules)
        upper = ground_lv is not None and float(lv["elevation"]) > float(ground_lv["elevation"]) + 0.5
        # 4 Nov 2026 (real10, user: "I am not understanding this sections in the ground floor, there could be a mistake":
        # the ground floor's balconies stand a storey over the garden, read as ground-floor spaces they got retaining
        # walls and planted steps down 3 m): a balcony is a cantilevered slab; high over the ground under it, it has a
        # guard on whichever floor it is
        # round S21: a bay of an unlabelled strip stands in the building's volume (the storey above rests on it or its outer line closes it) like a balcony
        elevated = (upper or sk["kind"] == "balcony" or bool(a.get("strip"))) and z - g["min"] > SPACE["elevated_min"]
        sid = new_id(a, level_id)
        ev = [dict(e) for e in a.get("evidence") or [] if isinstance(e, dict)][:3]
        ev.append({"file": (ev[0].get("file") if ev else "") or "", "method": "inferred", "confidence": 0.6,
                   "rule": "outdoor_space", "text": f"{method}: {why}"})
        rec = {"id": sid, "area_id": a.get("id"), "label": a.get("label"), "kind": sk["kind"], "cover": sk["cover"],
               "word": sk["word"], "level_id": level_id, "polygon": poly, "area_m2": area,
               "stated_area_m2": st["m2"] if st else None, "stated_text": st["text"] if st else None,
               "method": method, "z": z, "z_source": z_src, "ground": g, "elevated": elevated,
               "doors": [d["id"] for d in on], "steps": None, "columns": [], "roof": None, "inferred": True,
               "evidence": ev, **({"outline": extra} if extra else {}),
               **({"outline_candidates": a["outline_candidates"]} if a.get("outline_candidates") else {})}
        drawn = (a.get("outline_inferred") or {}).get("steps") if method == "strokes" else None
        if drawn and not elevated:
            rec["steps"] = dict(drawn, source="drawn")
        if a.get("strip"):
            rec.update(strip_record(a["strip"], a["strip_kind"][1], params))
        for m in inside:
            # 27 Nov 2026 (audit H7): the marks a space takes its floor from are marked used (the report sees them)
            used = m.setdefault("used_for", [])
            if f"outdoor_floor:{sid}" not in used:
                used.append(f"outdoor_floor:{sid}")
        if cut_rec is not None:
            rec["building_cut"] = dict(cut_rec, rule=OC.OUTSIDE_RULE,
                                       reason="the building (its level's wall outline and rooms) is cut out of an inferred "
                                              "rectangle (round S7)" if str(method or "").startswith("rectangle") else
                                              "the building's wall outline and rooms are cut out of the space")
        if not walkable:
            # 13 Dec 2026 (round S7, real13's 'GEZİLEMEYEN TERAS'): a space labelled as not walkable is a roof surface: a
            # flat roof slab at its floor line, no floor, railing, steps or landing door
            rec.update(roof_only=True, walkable=False, elevated=False, steps=None, roof_surface=True)
            rec["roof"] = roof_surface(rec, f"its label says nobody walks it ('{sk.get('not_walkable_word')}')")
            sup = roof_surface_support(rec, building, levels, outlines, params)
            rec["roof_support"] = dict(sup, rule=OC.ROOF_SURFACE_RULE)
            rec["roof"]["own_slab"] = not sup["slab_under"]
            if not sup["slab_under"]:
                rec["roof"]["parapet"] = roof_surface_parapet(rec, outline, params)
                rec["finding"] = {"rule": OC.ROOF_SURFACE_RULE,
                                  "reason": f"roof surface {sid} ({a.get('label')}): {sup['reason']} (S7; a finding to review)"}
                rec["findings"] = [dict(rec["finding"])]
                warnings.append(rec["finding"]["reason"])
            rec["not_walkable"] = {"rule": OC.ROOF_SURFACE_RULE, "word": sk.get("not_walkable_word"),
                                   "reason": f"the label {a.get('label')!r} says the {sk['kind']} is not walkable: a roof "
                                             f"surface, built as a flat roof slab at {z:+.2f} m; no floor, railing, "
                                             f"steps or landing door"}
        if r16:
            # 28 Nov 2026 (R16 fix-up): built, with its finding; round S7 pass 2 (N5): a finding the space already has (the
            # roof surface's) stays, the two are listed in ``findings`` and ``finding`` carries both reasons
            had = rec.get("findings") or []
            rec["findings"] = had + [{"rule": OC.RULE, "reason": r16}]
            rec["finding"] = ({"rule": OC.RULE, "reason": r16} if not had else
                              {"rule": had[0]["rule"], "reason": "; ".join(f["reason"] for f in rec["findings"])})
        if upper_rec is not None:
            rec["upper_support"] = upper_rec
            if upper_rec["action"] == "kept":                     # a cantilever kept as read: a finding to review
                had = rec.get("findings") or []
                one = {"rule": OC.RULE, "reason": (f"{r16}; " if r16 else "") + upper_rec["reason"]}
                if r16:                                           # the R16 line is in the sentence: it replaces its own entry
                    had = [f for f in had if f.get("reason") != r16]
                rec["findings"] = had + [one]
                rec["finding"] = one if not had else {"rule": had[0]["rule"], "reason": "; ".join(f["reason"] for f in rec["findings"])}
        out.append(rec)
        a["space"] = {"built": True, "id": sid}
    for r in site.get("outdoor_strips_listed") or []:      # round S21: a listed strip carries the measure the reader's question needs
        if isinstance(r, dict) and r.get("level_id") in by_id and len(r.get("polygon") or []) >= 3:
            r["decision"] = strip_kind(r, r["level_id"], levels, outlines, params)[1]
    for a in strip_rows:                                 # round S21: what became of each bay is written on its reading record
        if a.get("space") is not None:
            a["strip_row"]["space"] = a["space"]
    if not out:
        return out
    cols = _columns(building)
    for s in out:
        sp = _shp(s["polygon"])
        # 29 Oct 2026: the centre is the symbol's (the building frame); its core box (a layer box of the drawing)
        # holds the sheet's raw coordinates (real06: x 9,138,467 m) and gives only the size
        s["columns"] = [dict({"id": c.get("id"), "center": [round(float(v), 4) for v in c["center"][:2]]},
                             **column_look(c))
                        for c in cols if sp.distance(Point(c["center"])) <= SPACE["column_reach"]]
    # 27 Oct 2026: a space the building's drawn roof covers is covered (``mark_roof_cover``) before its own roof is
    # planned: the drawn roof needs no light roof under it
    mark_roof_cover([s for s in out if not s.get("roof_only")], building)
    for s in out:
        if not s.get("roof_only"):                      # a canopy and a roof surface have their roof already (round S7)
            s["roof"] = roof_plan(s, out, levels, outlines, building, doors)
    assign_posts(out, gz)
    house_roof_posts(out, building, outlines)
    for why in join_stacked_posts(out):
        inferred.append({"item": "outdoor space column", "value": None, "reason": why})
    for s in out:
        if s.get("roof_only"):
            if s.get("kind") != "canopy":              # a canopy wrote its own reason (round S7)
                s["reason"] = (f"{s['kind']} '{s['label']}' on {s['level_id']}: {s['area_m2']:.2f} m², {s['method']}; "
                               + (s.get("not_walkable") or {}).get("reason", "a roof surface") + " (inferred)")
                inferred.append({"item": f"outdoor space {s['id']}", "value": s["polygon"], "reason": s["reason"]})
            continue
        sz = f"{s['area_m2']:.2f} m²" + (f" (stated {s['stated_area_m2']:.2f} m²)" if s["stated_area_m2"] else "")
        what = (f"{s['kind']} '{s['label']}' on {s['level_id']}: {sz}, {s['method']}; floor {s['z']:+.2f} m "
                f"({s['z_source']})"
                + (f"; doors {', '.join(s['doors'])} open onto it (it is their landing)" if s["doors"] else
                   "; no door opens onto it")
                + ("; a slab with a guard on its open edges" if s["elevated"] else
                   f"; its edge and steps down to the ground {s['ground']['min']:+.2f} m"
                   + (" (the drawn steps)" if s.get("steps") else "")
                   if s["z"] - s["ground"]["min"] > SPACE["flush_m"] else
                   f"; at most {s['z'] - s['ground']['min']:.2f} m over the garden (reached from it)")
                + (f"; {s['roof']['kind'].replace('_', ' ')} over {s['roof']['area_m2']:.2f} m², top "
                   f"{s['roof']['top_z']:+.2f} m" if s.get("roof") else "")
                + (f"; {len(s['posts'])} post(s) ({sum(1 for q in s['posts'] if q['source'] == 'drawn')} drawn "
                   f"column(s))" if s.get("posts") else "")
                + " (inferred)")
        s["reason"] = what
        inferred.append({"item": f"outdoor space {s['id']}", "value": s["polygon"], "reason": what})
    # round S15 (17 Dec 2026): every built space with a printed area is measured against it (``area_check``); the ones off by more than
    # ``outdoor_area_tol`` are ``outdoor_area`` findings (the self-check lists them, the agent's packet asks about them)
    for s in out:
        chk = area_check(s)
        if chk is not None:
            s["outdoor_area"] = chk
    for f in area_findings(out):
        warnings.append(f"outdoor space {f['id']}: {f['reason']} (outdoor_area; a finding to review)")
    if conflicts is not None:
        conflicts.extend(outer_line_conflicts(out))
    return out


def area_check(space: dict, tol: Optional[float] = None) -> Optional[dict]:
    """Round S15 (17 Dec 2026): the conformance of a built outdoor space with the area its plan prints (pure): ``{"rule": "outdoor_area",
    "state": "holds" | "off", "stated_m2", "built_m2", "off", "tol", "from"}`` or None when the plan prints no area for it. ``off`` is the
    share the built area is away from the printed one; ``state`` is ``off`` when it is more than ``outdoor_area_tol``. A roof only
    (a canopy, a roof surface) is measured by its roof's area; ``from`` says which outline the built area is
    (``drawn``: strokes or a drawn face, ``inferred``: a rectangle built from the label)."""
    stated = space.get("stated_area_m2")
    if not (isinstance(stated, (int, float)) and not isinstance(stated, bool) and stated > 0):
        return None
    tol = SPACE["outdoor_area_tol"] if tol is None else tol
    built = space.get("area_m2")
    if not (isinstance(built, (int, float)) and not isinstance(built, bool)):
        return None
    off = abs(float(built) - float(stated)) / float(stated)
    return {"rule": "outdoor_area", "state": "off" if off > tol + 1e-9 else "holds", "stated_m2": round(float(stated), 3),
            "built_m2": round(float(built), 3), "off": round(off, 4), "tol": tol,
            "from": "drawn" if str(space.get("method") or "") in ("strokes", "drawn face") else "inferred"}


def area_findings(spaces: Sequence[dict], tol: Optional[float] = None) -> list[dict]:
    """The ``outdoor_area`` findings of a list of built spaces (pure): one per space whose built area is off its printed area by more
    than ``outdoor_area_tol``: ``{"rule", "id", "label", "level_id", "stated_m2", "built_m2", "off", "tol", "reason"}``."""
    out = []
    for sp in spaces:
        chk = area_check(sp, tol)
        if chk is None or chk["state"] != "off":
            continue
        out.append({"rule": chk["rule"], "id": sp.get("id"), "label": sp.get("label"), "level_id": sp.get("level_id"),
                    "stated_m2": chk["stated_m2"], "built_m2": chk["built_m2"], "off": chk["off"], "tol": chk["tol"],
                    "reason": (f"{sp.get('kind')} '{sp.get('label')}' on {sp.get('level_id')}: built {chk['built_m2']:.2f} m² against the "
                               f"printed {chk['stated_m2']:.2f} m² ({chk['off'] * 100:.1f} % off, tolerance {chk['tol'] * 100:.0f} %; the outline "
                               f"is {'drawn' if chk['from'] == 'drawn' else 'a rectangle built from the label, no drawn outline closed'})")})
    return out


def outer_line_conflicts(spaces: Sequence[dict]) -> list[dict]:
    """Round S3 review (13 Dec 2026, finding 2; CLAUDE.md: every conflict is listed in the report): the spaces whose drawn outer line
    closes a region that ``differs`` from the area the plan writes (more than ``outer_line_area_tol``, within ``outer_line_area_max_off``)
    each give one ``area_label_vs_computed`` conflict: the space's id, the drawn and the written area, the plan crop box, and the
    resolution (the drawn outline is kept: geometry beats the text). Pure; the ids are the final ones of ``outdoor_spaces``."""
    out = []
    for sp in spaces:
        ol = (sp.get("outline") or {}).get("outer_line")
        if not isinstance(ol, dict) or ol.get("area_check") != "differs" or not ol.get("stated_m2"):
            continue
        drawn = float(ol.get("area_m2") or sp.get("area_m2") or 0.0)
        stated = float(ol["stated_m2"])
        box = ol.get("crop_box_m")
        out.append({"kind": "area_label_vs_computed", "element_ids": [sp["id"]],
                    "description": (f"{sp.get('kind')} '{sp.get('label')}' on {sp.get('level_id')}: the plan writes {stated:.2f} m², the drawn outer "
                                    f"line closes {drawn:.2f} m² ({abs(drawn - stated) / stated * 100:.0f} % off; more than "
                                    f"{SPACE['outer_line_area_tol'] * 100:.0f} %)"
                                    + (f"; plan crop box {[round(float(v), 2) for v in box]} (page metres)" if box else "")),
                    "resolution": "kept the drawn outline (geometry > text)"})
    return out


def assign_posts(spaces: Sequence[dict], gz) -> None:
    """Every space's ``posts`` (mutated): its roof's posts, and the drawn columns under the slab of a space above
    (real06: the two columns at the veranda's front edge carry the balcony over it), each built once by the lowest
    space it stands on (else by the space above it, from the ground): ``{"center", "size_m", "source", "id", "z0",
    "z1", "carries"}``."""
    from shapely.geometry import Point

    for s in spaces:
        s["posts"] = [dict(q) for q in (s.get("roof") or {}).get("posts") or []]
    for up in sorted(spaces, key=lambda s: float(s["z"])):
        poly = _shp(up["polygon"]).buffer(SPACE["column_reach"])
        under = round(float(up["z"]) - SPACE["slab_t"], 3)
        for c in up.get("columns") or []:
            if not poly.contains(Point(c["center"])):
                continue
            have = next((q for s in spaces for q in s["posts"] if G.distance(q["center"], c["center"]) <= 0.1), None)
            if have is not None:
                if have["z1"] > under > have["z0"]:
                    have["z1"] = under
                    have["carries"] = f"the slab of {up['id']}"
                elif have["z1"] < under:
                    # 29 Oct 2026: a drawn column under the slab's corner carries the slab too, not only a lower roof
                    have["z1"] = under
                    have["carries"] = f"{have.get('carries') or 'a roof'} and the slab of {up['id']}"
                continue
            low = [s for s in spaces if s is not up and float(s["z"]) < float(up["z"]) - 1.0
                   and _shp(s["polygon"]).buffer(SPACE["column_reach"]).contains(Point(c["center"]))]
            owner = min(low, key=lambda s: float(s["z"])) if low else up
            z0 = float(owner["z"]) if low else gz(*c["center"])
            if under - z0 < 1.0:
                continue
            owner["posts"].append(dict({"center": list(c["center"]), "source": "drawn", "id": c["id"],
                                        "z0": round(z0, 3), "z1": under, "carries": f"the slab of {up['id']}"},
                                       **_look_of(c)))


def house_roof_posts(spaces: Sequence[dict], building: dict, outlines: dict) -> None:
    """The posts of a space the house roof covers (mutated; 28 Oct 2026, user on real06: "There is no column supporting
    the roof": the roof plan draws the main roof over the first-floor balcony, and its corner hung 1.6 m out from the
    walls with nothing under it): every corner of a space covered by the building's drawn roof (``cover_source``
    ``building_roof``) farther than ``SPACE["post_reach"]`` from the walls of its level (``outlines``) and from its
    posts gets a post from the space's floor to the roof's eaves (``drawn_roof`` ``eaves_z``; the space's level top
    when the roof gives none), in the post language of the space's drawn columns (``post_look``: the columns under a
    balcony carry on up), standing on a drawn column below it when one is within ``SPACE["column_reach"]`` (its
    centre). Recorded ``source: inferred`` with what it carries."""
    from shapely.geometry import Point

    roof = drawn_roof(building)
    if roof is None:
        return
    for s in spaces:
        if s.get("cover_source") != "building_roof" or len(s.get("polygon") or []) < 3:
            continue
        own = outlines.get(s.get("level_id")) or []
        if len(own) < 3:
            continue
        walls = _shp(own)
        z = float(s["z"])
        top = roof["eaves_z"]
        if top is None or top - z < ROOF_COVER["clear_m"]:
            continue
        look = post_look(s.get("columns") or [])
        posts = s.setdefault("posts", [])
        for p in _ccw(_coords(_shp(s["polygon"]))):
            if walls.distance(Point(p)) <= SPACE["post_reach"]:
                continue
            col = min((c for c in s.get("columns") or [] if G.distance(p, c["center"]) <= SPACE["column_reach"]
                       + float(c.get("size_m") or 0.0)), key=lambda c: G.distance(p, c["center"]), default=None)
            if col is not None:
                c, kind = list(col["center"]), dict(_look_of(col))
            else:
                inset = float(look["size_m"]) / 2.0 + 0.02
                cen = _shp(s["polygon"]).centroid
                d = G.distance(p, (cen.x, cen.y)) or 1.0
                c = [round(p[0] + (cen.x - p[0]) / d * inset, 4), round(p[1] + (cen.y - p[1]) / d * inset, 4)]
                kind = dict(look)
            if any(G.distance(c, q["center"]) <= SPACE["post_reach"] / 2.0 for q in posts):
                continue
            posts.append(dict({"center": c, "source": "inferred", "id": None, "z0": round(z, 3),
                               "z1": round(float(top), 3),
                               "carries": f"the building's roof over {s['id']} ({roof['source']})",
                               "reason": f"the roof reaches {walls.distance(Point(p)):.2f} m out from the walls "
                                         f"of {s['level_id']} over this corner (over {SPACE['post_reach']:g} m: "
                                         f"no cantilever)"}, **kind))


# 28 Oct 2026 (user on real06's veranda, a wood-clad slab that copied the floor outline notch for notch: "This should
# not supposed to be 1 to one with what is under, it is a veranda this roof of veranda needs to make sense"): a cover is
# designed, not traced. Its outline fills the floor's notches narrower than twice ``notch_m`` (a step, a planter, a
# drawing jog), becomes the rectangle around it when that adds at most ``rect_gain`` of its area (a lean-to roof is a
# rectangle), and reaches ``overhang_m`` past the posts on its open sides (eaves past the posts, so the rain drips clear
# of the floor's edge), never into the house, the floors above or the building's roof. The posts and the edge beams
# stand on the floor's filled outline (``post`` shape), never in a notch.
COVER_SHAPE = {"notch_m": 0.5, "rect_gain": 0.15, "overhang_m": 0.25, "simplify_m": 0.03,
               "against_m": 0.3, "against_share": 0.5}


def _rect_sides(rect, blockers) -> tuple:
    """``(corners, against)`` of a rectangle (pure): its corners from its axes' extents and, per side (+u, -u, +v,
    -v), whether it leans on ``blockers`` (``against_share`` of its length within ``against_m``)."""
    from shapely.geometry import Point

    pts = list(rect.exterior.coords)[:4]
    ux, uy = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
    ln = math.hypot(ux, uy) or 1.0
    u = (ux / ln, uy / ln)
    v = (-u[1], u[0])
    pu = [p[0] * u[0] + p[1] * u[1] for p in pts]
    pv = [p[0] * v[0] + p[1] * v[1] for p in pts]
    ext = {"+u": max(pu), "-u": min(pu), "+v": max(pv), "-v": min(pv)}

    def at(a, b):
        return (u[0] * a + v[0] * b, u[1] * a + v[1] * b)

    against = {}
    for side in ext:
        if side[1] == "u":
            line = [at(ext[side], ext["-v"] + (ext["+v"] - ext["-v"]) * k / 8.0) for k in range(9)]
        else:
            line = [at(ext["-u"] + (ext["+u"] - ext["-u"]) * k / 8.0, ext[side]) for k in range(9)]
        near = sum(1 for q in line if blockers is not None and not blockers.is_empty
                   and blockers.distance(Point(q)) <= COVER_SHAPE["against_m"])
        against[side] = near / len(line) >= COVER_SHAPE["against_share"]
    return (u, v, ext, at), against


def _corner_inset(prev, p, nxt, inset: float) -> Optional[tuple[float, float]]:
    """The point ``inset`` inside both edges of a counter-clockwise ring's corner ``p`` (pure; None for a corner of
    less than 30 degrees or more than 150, where the two edges' normals do not frame a post)."""
    ax, ay = p[0] - prev[0], p[1] - prev[1]
    bx, by = nxt[0] - p[0], nxt[1] - p[1]
    la, lb = math.hypot(ax, ay), math.hypot(bx, by)
    if la < 1e-6 or lb < 1e-6:
        return None
    n1 = (-ay / la, ax / la)                          # inward (left) normals of a counter-clockwise ring's edges
    n2 = (-by / lb, bx / lb)
    cos = (ax * bx + ay * by) / (la * lb)
    turn = math.degrees(math.acos(max(-1.0, min(1.0, cos))))      # 90 at a right-angle corner
    if not 30.0 <= turn <= 150.0 or (ax * by - ay * bx) <= 0.0:    # a reflex corner (a notch) frames no post
        return None
    # the point at distance ``inset`` from both edge lines: p + inset * (n1 + n2) / (1 + n1.n2)
    k = inset / (1.0 + n1[0] * n2[0] + n1[1] * n2[1])
    return (p[0] + (n1[0] + n2[0]) * k, p[1] + (n1[1] + n2[1]) * k)


def cover_shape(region, solid: Sequence = ()) -> tuple:
    """``(roof, post, how)`` of a cover over ``region`` (shapely polygons; pure; ``COVER_SHAPE``): the roof's outline,
    the floor's filled outline the posts and beams stand on, and how the roof was shaped. ``solid``: the house, the
    floors above and the building's roof the roof stops at; their jogs narrower than twice ``notch_m`` (a pilaster, a
    column, a reveal) do not cut the roof (it meets the wall's main face). A rectangle reaches ``overhang_m`` past
    the posts on the sides that do not lean on the house (``_rect_sides``); another outline on every side."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    def largest(g):
        polys = [x for x in getattr(g, "geoms", [g]) if x.geom_type == "Polygon" and not x.is_empty]
        return max(polys, key=lambda x: x.area) if polys else None

    n, oh = COVER_SHAPE["notch_m"], COVER_SHAPE["overhang_m"]
    blockers = unary_union([g for g in solid if g is not None and not g.is_empty]) if solid else None
    if blockers is not None and blockers.is_empty:
        blockers = None
    body = None
    if blockers is not None:
        body = blockers.buffer(-n, join_style=2, mitre_limit=10.0).buffer(n, join_style=2, mitre_limit=10.0)
        body = body if not body.is_empty else blockers
    closed = largest(region.buffer(n, join_style=2, mitre_limit=10.0).buffer(-n, join_style=2, mitre_limit=10.0)
                     .union(region)) or region
    if blockers is not None:
        closed = largest(closed.difference(blockers)) or region
    post = Polygon(closed.exterior).simplify(COVER_SHAPE["simplify_m"], preserve_topology=True)
    rect = post.minimum_rotated_rectangle
    if rect.geom_type == "Polygon" and rect.area <= post.area * (1.0 + COVER_SHAPE["rect_gain"]):
        (u, v, ext, at), against = _rect_sides(rect, blockers)
        for side in ext:
            if not against[side]:
                ext[side] += oh if side[0] == "+" else -oh
        roof = Polygon([at(ext["-u"], ext["-v"]), at(ext["+u"], ext["-v"]), at(ext["+u"], ext["+v"]),
                        at(ext["-u"], ext["+v"])])
        leans = [k for k, a in against.items() if a]
        how = (f"the rectangle around the floor, {oh:.2f} m past the posts on its open sides"
               + (f" ({len(leans)} side(s) against the house)" if leans else ""))
    else:
        roof = post.buffer(oh, join_style=2, mitre_limit=10.0)
        how = f"the floor's outline with its notches filled, {oh:.2f} m past the posts"
    if body is not None:
        roof = roof.difference(body)
    roof = largest(roof) or post
    roof = Polygon(roof.exterior).simplify(COVER_SHAPE["simplify_m"], preserve_topology=True)
    return roof, post, how


def roof_plan(space: dict, spaces: Sequence[dict], levels: Sequence[dict], outlines: dict, building: dict,
              doors: Sequence[dict] = ()) -> Optional[dict]:
    """The cover of a space (pure; module docstring): ``{"kind": light_roof | glass_roof | pergola, "polygon",
    "area_m2", "top_z", "thickness", "fall", "posts": [{"center", "size_m", "source", "id", "z0", "z1"}],
    "reason"}`` or None (an open kind, or the floors and spaces above cover it all)."""
    cover = space.get("cover")
    if cover not in ("roof", "glass", "pergola", "building"):
        return None
    from shapely.geometry import Point
    from shapely.ops import unary_union

    z = float(space["z"])
    sp = _shp(space["polygon"])
    lv = next((x for x in levels if x["id"] == space["level_id"]), None)
    above_lvls = sorted((x for x in levels if float(x["elevation"]) > z + 1.0), key=lambda x: float(x["elevation"]))
    covers = [_shp(outlines[x["id"]]) for x in above_lvls if len(outlines.get(x["id"]) or []) >= 3]
    upper = [s for s in spaces if s is not space and float(s["z"]) > z + 1.0]
    covers += [_shp(s["polygon"]) for s in upper]
    # 27 Oct 2026: the building's drawn roof over the space covers it too (``drawn_roof``; a balcony under the main
    # roof gets no light roof of its own); it is no support of a light roof (it stands a storey higher)
    building_roof = drawn_roof(building)
    above = [_roof_shape(building_roof)] if building_roof is not None and (
        building_roof["eaves_z"] is None or ROOF_COVER["clear_m"] <= building_roof["eaves_z"] - z
        <= ROOF_COVER["max_m"] + 1e-6) else []
    rest = sp.difference(unary_union(covers + above)) if covers or above else sp
    # 29 Oct 2026: a sliver under SLIVER_M wide (the floor past a slab's edge, the drip line) gets no roof of its own
    rest = rest.buffer(-SLIVER_M / 2.0, join_style=2).buffer(SLIVER_M / 2.0, join_style=2).intersection(rest)
    parts = [g for g in getattr(rest, "geoms", [rest]) if g.geom_type == "Polygon" and g.area >= 0.5]
    if not parts:
        return None
    region = max(parts, key=lambda g: g.area)
    # a lower roof the roof plan draws over this part is its roof as drawn: recorded with the light roof
    drawn = None
    for other in (building_roof or {}).get("others") or []:
        o = _shp(other)
        # 29 Oct 2026: a roof plan draws a lower roof only up to the eaves of the roof above it (that roof hides the
        # rest from above): the drawn part lying over the space is enough (its share of the drawn outline counts too)
        inter = o.intersection(region).area
        share = max(inter / region.area if region.area > 0 else 0.0, inter / o.area if o.area > 0 else 0.0)
        if share >= ROOF_COVER["drawn_share"] and (drawn is None or share > drawn["share"]):
            drawn = {"polygon": _coords(o), "share": round(share, 3), "area_m2": round(o.area, 3),
                     "source": building_roof["source"]}
    if cover == "building" and region.area < 0.5:
        return None
    kind = {"roof": "light_roof", "glass": "glass_roof", "pergola": "pergola", "building": "light_roof"}[cover]
    nxt = above_lvls[0] if above_lvls else None
    own = _shp(outlines.get(space["level_id"]) or []) if len(outlines.get(space["level_id"]) or []) >= 3 else None
    if nxt is not None:
        top = float(nxt["elevation"])
        why = f"its top at the floor line of {nxt['id']} ({top:+.2f} m)"
    else:
        h = float((lv or {}).get("ceiling_height") or 2.8)
        top = float((lv or {}).get("elevation") or z) + h + SPACE["eaves_extra"]
        why = f"its top at the eaves of {space['level_id']} ({top:+.2f} m)"
    # kept under the windows above it (a sill within 0.5 m of the roof)
    sills = []
    for o in building.get("openings") or []:
        if o.get("type") != "window" or o.get("level_id") == space["level_id"] or not o.get("center"):
            continue
        olv = next((x for x in levels if x["id"] == o.get("level_id")), None)
        if olv is None or float(olv["elevation"]) <= z + 1.0:
            continue
        if region.distance(Point(o["center"])) <= 0.5:
            sills.append(float(olv["elevation"]) + float(o.get("sill_height") or 0.9))
    if sills and min(sills) - SPACE["sill_gap"] < top:
        top = min(sills) - SPACE["sill_gap"]
        why += f", lowered under the window sill above ({min(sills):+.2f} m)"
    t = SPACE["roof_t"]
    fall = SPACE["roof_fall"]
    # the fall: away from the building (its walls and the floors above) towards the open side, so the rain runs off
    # the free edge (CLAUDE.md Q8)
    from shapely.ops import nearest_points
    walls = [g for g in ([own] if own is not None else []) + covers[:len(covers) - len(upper)]
             if g is not None and not g.is_empty]
    c0 = region.centroid
    roof_g, post_g, shaped = cover_shape(region, [own] + covers + above)
    fx, fy = 0.0, -1.0
    if walls:
        near = nearest_points(unary_union(walls), c0)[0]
        dx, dy = c0.x - near.x, c0.y - near.y
        if math.hypot(dx, dy) > 1e-6:
            fx, fy = dx / math.hypot(dx, dy), dy / math.hypot(dx, dy)
    ring = _ccw(_coords(roof_g))                     # the roof's outline (cover_shape): its slope and low edge
    origin = min(ring, key=lambda p: p[0] * fx + p[1] * fy)
    plane = {"origin": [round(origin[0], 4), round(origin[1], 4)], "dir": [round(fx, 6), round(fy, 6)]}
    # 28 Oct 2026 (user on real06: "no sloped roof next to the balcony": the roof plan draws a tiled lower roof with a
    # hip line over the veranda, and a flat slab was built): a lower roof the roof plan draws over the space is built
    # as drawn: its outline, sloping away from the building at the house roof's pitch, covered like the house roof; a
    # pitch that would bring its low edge under the clear height falls to PITCHED["min_deg"] at least, else the
    # space keeps a light roof and says why
    pitched = None
    if drawn is not None:
        pitch = drawn_pitch(building)
        room_m = top - t - z - SPACE["min_clear"]
        # a lower roof drawn against the house falls away from its walls, square to the drawn outline's axes (a
        # lean-to's slope runs square to its high edge): the axis directions that point away from the nearest wall
        # (from it towards the drawn roof's centre), nearest first; the first whose run leaves the least pitch
        dirs = [(fx, fy)]
        if own is not None and not own.is_empty:
            dp = _shp(drawn["polygon"])
            near = nearest_points(own, dp.centroid)[0]
            v = (dp.centroid.x - near.x, dp.centroid.y - near.y)
            if math.hypot(*v) > 1e-6:
                dirs = axis_dirs_away(v, drawn["polygon"])
        fit_deg = 0.0
        for cx_, cy_ in dirs:
            o_ = min(ring, key=lambda p: p[0] * cx_ + p[1] * cy_)
            run_ = max(0.0, max((p[0] - o_[0]) * cx_ + (p[1] - o_[1]) * cy_ for p in ring))
            if run_ <= 0.1 or room_m <= 0.0:
                continue
            fit_deg = math.degrees(math.atan(room_m / run_))
            if min(pitch, fit_deg) >= PITCHED["min_deg"] - 1e-9:
                fx, fy, origin = cx_, cy_, o_
                plane = {"origin": [round(origin[0], 4), round(origin[1], 4)], "dir": [round(fx, 6), round(fy, 6)]}
                break
        if room_m > 0.0 and fit_deg > 0.0:
            use = min(pitch, fit_deg)
            if use >= PITCHED["min_deg"] - 1e-9:
                pitched = round(use, 2)
                fall = math.tan(math.radians(use))
                why += (f"; sloping {use:.1f} degrees away from the building as the roof plan draws it"
                        + (f" (the house roof's {pitch:.1f} degrees, lowered to keep {SPACE['min_clear']:.1f} m "
                           f"clear at its low edge)" if use < pitch - 1e-6 else " (the house roof's pitch)"))
            else:
                why += (f"; the drawn lower roof would slope only {fit_deg:.1f} degrees here (under "
                        f"{PITCHED['min_deg']:g}): a light roof")
    low = min(top - fall * max(0.0, (p[0] - origin[0]) * fx + (p[1] - origin[1]) * fy) for p in ring)
    if low - t - z < SPACE["min_clear"]:
        top += z + SPACE["min_clear"] + t - low
        why += f" (raised to a {SPACE['min_clear']:.1f} m clear height at its low edge)"

    def top_at(p) -> float:
        return top - fall * max(0.0, (p[0] - origin[0]) * fx + (p[1] - origin[1]) * fy)

    # supports: the building, the drawn columns, the slab above's edge
    support = [g for g in ([own] if own is not None else []) + covers if g is not None and not g.is_empty]
    posts = []
    for c in space.get("columns") or []:
        if region.buffer(SPACE["column_reach"]).contains(Point(c["center"])):
            posts.append(dict({"center": list(c["center"]), "source": "drawn", "id": c["id"]}, **_look_of(c)))
    # 27 Oct 2026 (real06: a 0.15 m square stick stood beside the veranda's drawn 0.53 m round column; Argus O6): an
    # inferred post takes the shape of the space's drawn columns, one post language; 29 Oct 2026 (user on real06:
    # "columns are too thick"): a post that carries only this light or lower roof is slim (``LIGHT_POST_M``), a drawn
    # column keeps its drawn size (it carries the slab or the house roof)
    look = light_post_look(space.get("columns") or [])
    post_size = look["size_m"]
    ring = _ccw(_coords(post_g))                     # the posts and beams stand on the floor's filled outline
    for k, p in enumerate(ring):
        pt = Point(p)
        if any(g.distance(pt) <= SPACE["post_reach"] for g in support):
            continue
        if any(G.distance(p, q["center"]) <= SPACE["post_reach"] for q in posts):
            continue
        # 28 Oct 2026: inset square to both edges of its corner (a diagonal inset left a square post's corner
        # outside the floor and the roof)
        inset = post_size / 2.0 + 0.02
        c = _corner_inset(ring[k - 1], p, ring[(k + 1) % len(ring)], inset)
        if c is None:
            cx, cy = post_g.centroid.x, post_g.centroid.y
            d = G.distance(p, (cx, cy)) or 1.0
            c = (p[0] + (cx - p[0]) / d * inset, p[1] + (cy - p[1]) / d * inset)
        posts.append(dict({"center": [round(c[0], 4), round(c[1], 4)], "source": "inferred", "id": None}, **look))
    # long open edges: posts at most post_span apart
    for a, b in zip(ring, ring[1:] + ring[:1]):
        length = G.distance(a, b)
        mid = G.segment_midpoint(a, b)
        if length <= SPACE["post_span"] or any(g.distance(Point(mid)) <= 0.3 for g in support):
            continue
        k = int(math.ceil(length / SPACE["post_span"]))
        nx, ny = -(b[1] - a[1]) / length, (b[0] - a[0]) / length       # inward of a counter-clockwise edge
        for j in range(1, k):
            q = G.point_along_segment(a, b, j / k)
            if any(G.distance(q, x["center"]) <= SPACE["post_span"] / 2.0 for x in posts):
                continue
            inset = post_size / 2.0 + 0.02                              # 28 Oct 2026: on the floor, not half off it
            q = (q[0] + nx * inset, q[1] + ny * inset)
            posts.append(dict({"center": [round(q[0], 4), round(q[1], 4)], "source": "inferred", "id": None},
                              **look))
    for q in posts:
        q["z0"] = round(z, 3)
        q["z1"] = round(top_at(q["center"]) - t, 3)
        q["carries"] = f"the roof of {space['id']}"
    # the open edges (no wall, floor or slab above within 0.3 m) carry a beam under the roof's edge
    open_edges = [[list(a), list(b)] for a, b in zip(ring, ring[1:] + ring[:1])
                  if not any(g.distance(Point(G.segment_midpoint(a, b))) <= 0.3 for g in support)]
    n_in = sum(1 for q in posts if q["source"] == "inferred")
    reason = (f"{kind.replace('_', ' ')} over {region.area:.2f} m² of the {space['kind']} (the part no floor or "
              f"space above covers), shaped as {shaped}, {why}, {t:.2f} m thick, falling {fall * 100:.0f} % away "
              f"from the building; "
              f"{len(posts) - n_in} drawn column(s)" + (f" and {n_in} inferred post(s)" if n_in else "")
              + " (inferred)"
              + (f"; {drawn['source']} draws a lower roof of {drawn['area_m2']:.2f} m² over {drawn['share']:.0%} of "
                 f"it (roof.drawn)" if drawn else "")
              + (f"; the building's drawn roof covers {sp.intersection(above[0]).area:.2f} m² of it"
                 if above and sp.intersection(above[0]).area >= 0.5 else ""))
    roof_ring = _ccw(_coords(roof_g))
    out = {"kind": kind, "polygon": [[round(x, 4), round(y, 4)] for x, y in roof_ring],
           "area_m2": round(region.area, 3), "roof_area_m2": round(roof_g.area, 3), "shaped": shaped,
           "top_z": round(top, 3), "thickness": t, "fall": fall, "plane": plane, "open_edges": open_edges,
           "posts": posts, "reason": reason, "inferred": True}
    if drawn is not None:
        out["drawn"] = drawn
    if pitched is not None:
        # the drawn outline (its eaves past the posts) and the house roof's covering (site.cover_parts)
        # 29 Oct 2026 (user on real06: "there is a gap between balcony and small roof"): the drawn outline runs on
        # under the roof above to the slab or the wall it meets (``roof_g``: the part of the space nothing covers)
        whole = _shp(drawn["polygon"]).union(roof_g)
        whole = whole if whole.geom_type == "Polygon" else max(getattr(whole, "geoms", [whole]), key=lambda g: g.area)
        from shapely.geometry import Polygon as _Poly
        whole = _Poly(whole.exterior).simplify(COVER_SHAPE["simplify_m"], preserve_topology=True)
        out.update(kind="pitched", pitch_deg=pitched, polygon=_ccw(_coords(whole)), covering="roof",
                   area_m2=round(whole.area, 3), drawn_polygon=_ccw(drawn["polygon"]))
    return out


def axis_dirs_away(v, polygon) -> list[tuple[float, float]]:
    """The unit directions among ``polygon``'s edge axes (its longest edge's direction and normal, both ways) that
    point along ``v`` (a positive share of it), closest to ``v`` first (pure)."""
    pts = [(float(p[0]), float(p[1])) for p in polygon]
    edges = [(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]
    a, b = max(edges, key=lambda e: G.distance(e[0], e[1]))
    d = G.distance(a, b) or 1.0
    u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
    n = (-u[1], u[0])
    cands = [c for c in (u, (-u[0], -u[1]), n, (-n[0], -n[1])) if c[0] * v[0] + c[1] * v[1] > 1e-9]
    return sorted(cands, key=lambda c: -(c[0] * v[0] + c[1] * v[1]))


PITCHED = {"min_deg": 10.0,      # the least slope a tiled lower roof is laid at (concrete and clay tiles: 10-15 deg)
           "default_deg": 18.0}  # when the house roof gives no pitch


def drawn_pitch(building: dict) -> float:
    """The house roof's pitch in degrees (pure): the first of ``roof.pitches_deg`` (a value or ``{"value"}``),
    else ``PITCHED["default_deg"]``."""
    for v in ((building.get("roof") or {}).get("pitches_deg") or []):
        v = v.get("value") if isinstance(v, dict) else v
        try:
            if v is not None and 0.0 < float(v) < 70.0:
                return float(v)
        except (TypeError, ValueError):
            continue
    return PITCHED["default_deg"]


def core_box(item: dict) -> Optional[dict]:
    """The footprint of a typed symbol's strokes on the layer that names it (pure; 28 Oct 2026, user on real06:
    "columns under is too thick": a 0.40 m round column drawn on KOLON, its hatch on TARAMA and its axis cross on
    "aks merkezleri", was 0.53 m by the whole symbol): ``{"center", "size"}`` of the reading's ``layer_boxes`` for the
    layer ``decor_word`` matched, None when the symbol has one layer or no such record (its own size is its outline)."""
    word = decor_word(item)
    if word is None:
        return None
    what, _name = word
    for ev in item.get("evidence") or []:
        boxes = ev.get("layer_boxes") if isinstance(ev, dict) else None
        for name, box in (boxes or {}).items():
            if not isinstance(box, dict) or len(box.get("size") or []) < 2:
                continue
            if any(_hit(key, _words(name)) and kind == what for key, kind in DECOR_WORDS):
                if min(float(v) for v in box["size"][:2]) > 0.0:
                    return box
    return None


def column_look(item: dict) -> dict:
    """The shape of a drawn column as drawn (pure; 27 Oct 2026, generality review: every drawn column of 0.2 m or more
    was built round, from one house's round veranda columns; most concrete-frame porches have rectangular ones):
    ``{"shape": round | square | rect, "size_m", "size_xy", "rotation_deg"}``. A round symbol (``_round_symbol``: a
    circle or arc, its sides within 20 %) is a cylinder of its larger side; any other symbol a box of its drawn width
    and depth (``square`` when they are within 5 %) at its drawn rotation. ``size_m`` is its larger side."""
    core = core_box(item)                          # 28 Oct 2026: the column's own outline, not its hatch and axes
    w, d = [float(v) for v in ((core or {}).get("size") or item.get("size") or [0.3, 0.3])[:2]]
    w, d = max(w, 0.05), max(d, 0.05)
    shape = "round" if _round_symbol(dict(item, size=[w, d])) else ("square" if min(w, d) / max(w, d) >= 0.95
                                                                    else "rect")
    return {"shape": shape, "size_m": round(max(w, d), 3), "size_xy": [round(w, 3), round(d, 3)],
            "rotation_deg": round(float(item.get("rotation_deg") or 0.0), 2)}


def _look_of(c: dict) -> dict:
    s = float(c.get("size_m") or SPACE["post_size"])
    return {"size_m": s, "shape": c.get("shape") or "square", "size_xy": list(c.get("size_xy") or [s, s]),
            "rotation_deg": float(c.get("rotation_deg") or 0.0)}


SLIVER_M = 0.6            # 29 Oct 2026: an uncovered strip narrower than this gets no roof of its own
LIGHT_POST_M = 0.15       # 29 Oct 2026: the posts of a light or lower roof (a timber or steel post of a veranda roof)


def light_post_look(columns: list) -> dict:
    """The look of the posts that carry only a space's light or lower roof (pure; 29 Oct 2026): the drawn columns'
    shape (``post_look``), at most ``LIGHT_POST_M`` across."""
    look = post_look(columns)
    s = min(float(look["size_m"]), LIGHT_POST_M)
    return dict(look, size_m=s, size_xy=[s, s])


def post_look(columns: list) -> dict:
    """The look of a space's inferred posts (pure; 27 Oct 2026): one post language with its drawn columns. The
    columns' most common shape and, of those, the one of median size (its size, footprint and rotation); without
    drawn columns a ``SPACE["post_size"]`` square post. Returns ``_look_of``'s fields."""
    cols = [c for c in columns if isinstance(c.get("size_m"), (int, float))]
    if not cols:
        return _look_of({"size_m": SPACE["post_size"], "shape": "square"})
    shapes = [c.get("shape") or "square" for c in cols]
    common = max(sorted(set(shapes)), key=shapes.count)
    same = sorted((c for c in cols if (c.get("shape") or "square") == common), key=lambda c: float(c["size_m"]))
    return _look_of(same[(len(same) - 1) // 2])
