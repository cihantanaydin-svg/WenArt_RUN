"""The site around the building (docs/milestone10.md §3.2 item 5; brief ``site: full`` / ``ground``).

What: the ground around the building at the ground level of each side (``site.ground.levels``, ``terrain:
sides`` for a sloped site; the building's outline is cut out of it), light wells in front of basement
windows below the ground, and with ``site: full`` the plot walls, paving, parking, grass and trees as drawn
(``build: true`` elements of ``building.site``). ``site: ground`` gives the ground plane and the light wells
only. Every detail no drawing gives is ``assumed`` with its reason (scene manifest).

Why: the exterior views need the building standing on its plot; the interior views see the garden
through the windows instead of the world below the horizon; real02 sits on a sloped site with its basement
open on one side.

How (pure Python, tested on the CPU; ``build_site`` makes the Blender objects):

- ``terrain_model``: the building's bounding rectangle in the building frame; each drawn side (compass side
  with its azimuth and the building's ``north_deg``, or front / back / left / right drawing-relative) is
  mapped to the nearest axis direction; a point in front of a facade takes that side's level, a point
  beyond a building corner blends the two sides by the angle around the corner (a slope, no retaining wall:
  assumed); a side without a level takes the mean of the others (assumed). ``ground_z`` evaluates it.
- ``ground_faces``: the ground region (the plot or a margin around the building, whichever is larger,
  minus the building outline and the light wells) in convex pieces on a grid (``GRID_M``), lifted to
  ``ground_z`` (triangles where the terrain is not flat).
- ``door_terrain``: an outside door whose bottom lies below the ground outside (a basement door) puts the
  terrain of its side at its floor (``terrain_model(..., overrides=)``; assumed, in the scene manifest; the
  drawn ``site.ground`` is never changed, §1.6b row 12).
- ``light_wells``: a window on an outer wall whose sill lies less than ``LIGHT_WELL_CLEARANCE`` above the
  ground outside it gets an open concrete light well (assumed size), unless one is drawn.
- plot walls step with the ground (segments of ``PLOT_WALL_STEP_M``); trees are a trunk and a low-poly
  crown sized from the drawn crown (height assumed); cars and other site decor are listed, not built.
- ``build_site``: object kinds ``terrain``, ``light_well``, ``site_wall``, ``site_area``, ``site_decor``
  (§1.6b row 11); the looks come from ``exterior.resolve_looks`` (an area's own drawn material first).

Milestone 12 (docs/milestone12.md §3.3-§3.4, track L): the terrain surface ``site.ground.surface`` of kind
``planar`` or ``tin`` (ground marks, ``wenart.levels.terrain``) is the ground where the pipeline wrote one
(``terrain_model`` kind ``planar`` / ``tin``, ``ground_z`` evaluates it, flat beyond the points; the basement doors'
side changes do not apply to it, a warning); the entrances come from ``site.entrances`` when the pipeline wrote them
(``wenart.levels.model``: threshold, ground, steps with their riser, tread and intermediate landings, the landing,
a ramp along the facade, handrails and cheek walls: ``entrance_steps``, ``entrance_meshes``); a light well record
of ``source: assumed`` in the building JSON (the pipeline's copy of the build's own rule) is not a drawn one.

Milestone 13 (docs/milestone13.md §13.2, track T6; CLAUDE.md vegetation and site rules, user OK of 12 Oct 2026):

- ``tree_height(crown_radius_m)`` gives the height and the size class by the crown (shrub under a 1.5 m crown
  radius, small 1.5-2.5 m -> 4-6 m, medium 2.5-4 m -> 6-10 m, large over 4 m -> 10-15 m); the 4 m minimum that
  turned real04's 0.36 m shrub symbols into 4 m trees is gone. ``climate_of`` reads the project's climate (the brief,
  else the drawing's language: Turkish labels -> Mediterranean / Anatolian species) and ``species_for`` names an
  inferred species per size class; ``tree_parts`` keeps the low-poly proxy (the camera model's obstacle) and names
  the species.
- ``hedges_of``: the building's ``site.hedges`` (the sheets stage, ``wenart.sheets.exterior.hedge_rows``), else the
  same detector over the site decor's tree symbols (the committed buildings carry none); ``hedge_parts`` is the
  hedge volume following the ground (the camera model's low obstacle and the leaf-card hedge's core).
- ``platforms(site)``: one level per drawn terrace, pool or parking polygon from the level marks inside it (else
  the ground under it), with its edge treatment (retaining walls where the ground lies below or above the level,
  kerbs, steps on the lowest edge); ``platform_parts`` builds the slab, the walls, the kerb and the steps. Pools
  get a coping ring, a basin clipped under the deck, tiles and a water slab with ripples and absorption
  (``pool_parts`` v2). The ground beyond the sloped ground's rectangle (``skirt_faces``) and a rising backdrop
  ring to the clip distance (``backdrop_faces``) keep the horizon in the image; the haze is a closed hollow mesh
  volume (``haze_box``; a World volume would kill the sun and the sky).
- ``build_site`` keeps its signature; the vegetation objects come from ``wenart.blender.vegetation`` (Poly Haven
  CC0 instances near the cameras, Sapling species-look trees elsewhere, geometry-nodes hedges and grass); the
  A/B switches of ``scripts/jobs/site_ab.sh`` are ``site_levers`` (``WENART_SITE_VARIANT``).

Round 3 (pod P1 of 15 Oct 2026, docs/milestone13.md §14.3): no retaining wall taller than ``RETAINING_MAX_M``
(``stepped_bands``: a larger level difference becomes stepped terraces with intermediate platforms, each with its own
wall; every platform record says ``wall_max_m`` and the terrain under it); the hedge core is a hull with rounded
shoulders (``hedge_hull_profile``); the lawn material gets its tiling and variation (``vegetation.lawn_material``);
``terrain_record`` never raises on a bare terrain record.

Fix round after P3 (16-17 Oct 2026; docs/milestone13.md §14.8 attempt 2, P3's real04 exterior views):

- plants stand on the surface under them: ``stand_terrain`` gives the terrain model the flat platforms' levels
  (``stand``; ``ground_z`` of a point inside one is its level), and ``tree_parts`` / ``hedge_parts`` take it in
  ``build_site`` and in the exterior camera model. P3 built every hedge and shrub on the terrain under the
  terraces: real04's hedge_003 stood 1.2-1.8 m under the -3.0 m terrace sp_001, so its hull showed only as dark
  triangles and loose leaf cards on the terrace's retaining wall, and shrubs on the stepped bands were buried;
- ``fit_hedges`` keeps a hedge's hull on its planting side: a hedge on a terrace stays on the slab (inside its
  edges by half its width), a hedge beside a terrace or the building stays outside its retaining wall or facade;
  the polyline moves at most ``HEDGE_FIT["max_shift_m"]``, else the hedge gets narrower (never under
  ``min_width_m``); the hedge records ``fit`` (drawn polyline and width, the shift, the reason) and an ``assumed``
  entry;
- the lawn's far relief only goes down (``vegetation.LAWN_RELIEF``) and keeps every edge of the ground at its level:
  P3's +-3 cm relief pushed the lawn through the paving (lifted ``PAVING_LIFT`` = 1.2 cm) of the paths;
- ``SITE_FALLBACK_LOOKS`` names the slugs the builder puts on by itself (``exterior.build_finish_slugs``: their
  texture sets are fetched since).

Fix round part 2 (17 Oct 2026; review of part 1):

- the down-only lawn relief lowered the lawn under everything placed at terrain height (bpy 5.2.2, a sloped synthetic
  site: a draped path and a sloped parking 2.1 / 2.0 cm over the lawn with no edge under them, a shrub's and a tree's
  base 2.6 / 2.8 cm in the air). ``relief_keep`` lists the footprints the relief leaves level (the ground's holes,
  the draped areas, the sloped platforms, the inferred entrance steps, every tree, shrub and hedge), ``build_site``
  gives them to ``vegetation.lawn_relief`` with ``vegetation.relief_reach`` (the margin plus a ground cell's
  diagonal); measured again: 0 cm under the path, the parking and the shrub, 0.1 cm at the tree (the mesh's own
  interpolation);
- the near-camera grass gets the relief only when the ground got one (``summary["grass"]``: ``relief``,
  ``relief_requested``, ``relief_reason``): on a flat site the ground of convex pieces has no inner vertex, so no
  relief, and the clumps sank 2.1 cm into it; the grass surface takes the ground's keep polygons, reach and grid.

Fix round after P4b (17 Oct 2026; pod P4b, real03, the look lens's "bare paddock", verified in part): the documents
draw no planting and ``place_trees`` kept none of its 122 candidates on real03 (a 33 m bungalow with 22 outside
windows: their 8 m window bands removed 108), silently. When its first pass places fewer than ``TREE_RELAXED
["tree_min"]`` trees, a second pass narrows the window band (4 m out, 1 m on each side) and keeps every other rule
(the building, the paths, the corner views' lines of sight, the front garden; no tree at the plot corners): real03
gets 2 trees behind the building, real02 keeps its 2 first-pass trees. Every build that infers trees lists
``inferred trees: placed k of n`` with the filter that removed the most candidates (``trees_record``: an ``assumed``
entry, a site warning when short, ``inferred.tree_stats`` and the manifest's ``site.inferred.tree_stats``). The
agent's fence choice stays; the exterior framing is not changed (the camera policy of Milestone 11 stays). (26 Oct
2026: the relaxed pass and ``TREE_RELAXED`` are replaced by the framing and beyond-plot passes below.)

26 Oct 2026 (real06; in every real06 run the judge said "the view out the window is a flat grey void" and the GPU test
measured a median pane saturation of 0.063 < 0.065; Argus found "inferred trees: placed 0 of 3"). Three causes, three
general rules:

- the trees: every candidate stood on one ring 3.5 m from the facade of the inferred plot, inside the window band of
  some window on every side (real06 has windows on all four); ``place_trees`` now runs the strict pass of before, then
  the ``framing`` pass (a 1 m grid over the plot, the window rule only near the facade: the crown keeps its distance
  from the window's light and off its straight view; picked by the windows that see the tree, ``windows_seeing``),
  then the ``beyond_plot`` pass (a neighbour's tree just beyond the plot edge, ``context: true``, clear of the paths'
  continuation, ``path_corridor``), with every pass's candidates and removals logged (``TREE_FRAMING``). real06: 0 ->
  3 of 3 (two olives 5.9 and 6.0 m from the windows that see them, a stone pine 9.1 m behind the back windows, 3 m
  beyond the plot), seen from 18 of its 29 windows;
- the lawn: ``vegetation.lawn_material`` greyed the lawn for every ray but the camera's, and the camera's ray through a
  pane is not a camera ray after the glass: the lawn behind every window read 75 % grey. It now keeps its colour on
  every path without a diffuse bounce (``vegetation.LAWN_OWN_COLOUR_RAYS``);
- the horizon: nothing stood between the hedge and the sky. ``horizon_context`` adds tree groups around the site at the
  horizon (a near ring beyond the near ground and the exterior cameras' reach, a far broken tree line from 350 m, open
  fields between the groups so the horizon stays in view), built by ``build_context`` as one mesh that casts no shadow
  and lights nothing (the room light and the exposure stay), with the ``sky`` lever.

26 Oct 2026 (real06, user on ext_4: "these sections not making sense, the AI inspector needs to make sense of this"):
the garden door and the small side door in the inner corner of real06's L each got a landing and four risers; the two
flights ran into each other at right angles and their handrails crossed in front of the small door. The entrances are
now laid out together (``entrance_layout``, a rule for every project): entrances whose landing and flight footprints
overlap or come within 0.6 m of each other, with their landings within 0.05 m in height, share one platform (the
rectangle around their landings in the lead door's frame, the building cut out) with one flight from its free edge in
the lead door's outward direction (the lead: the main entrance, else the widest door), handrails along that flight
only, no steps or path of their own for the other doors, and an ``assumed`` entry with the reason (``merged_steps``).
A ramp never passes in front of another door (``door_approach``: the door's width + 0.1 m on each side, 1.0 m out):
the other side of the landing, else straight out beside the flight, logged (``ramp_options``, ``choose_ramp``). A
single entrance with nothing in the way keeps exactly the steps of before. The model review's M8 measures the result.

26 Oct 2026 (real06, user: "There was a veranda in real06, it has been fully missed ... think to solve issues like
veranda"): every labelled outdoor space of ``site.outdoor_spaces`` (``wenart.levels.outdoor``: a veranda, porch,
balcony, terrace, deck, patio, loggia, winter garden, pergola or courtyard of any level) is a platform
(``space_platform``): kind ``terrace`` at its doors' floor with the platform rules (its base walls, its steps down to
the ground on an open edge, the drawn flight's place, width and treads when drawn: ``steps_at``); an upper floor's
space is ``elevated``: a ``SPACE_SLAB_M`` slab with a guard on every open edge, no base or steps. Its cover
(``cover_parts``): a light roof (a slab whose top falls ``roof.fall`` away from the building, ``roof_z``), a glass
roof or a pergola (edge beams and rafters), beams under the open edges and posts (a drawn column as a cylinder of its
size, an inferred post square). A door onto a space has no steps of its own (``site.entrances[].onto``); the space's
path starts at the foot of its flight (``space_paths``); an upper floor's door onto a balcony is no entrance
(``record_entrances``). A typed site symbol says what it is in ``not_built`` (``inferred_as``, ``type_reason``).
"""
from __future__ import annotations

import math
import re
from typing import Optional, Sequence

from wenart import geometry as G
from wenart.blender import geom2d
from wenart.blender import grading as GR
from wenart.blender.shell import outward_side
from wenart.levels import terrain as LT

GRID_M = 1.0                    # ground grid where the terrain is not flat
GRID_MAX_CELLS = 80              # per side: a large ground gets a coarser grid
MARGIN_M = 30.0                  # ground beyond the building (and at least PLOT_MARGIN_M beyond the plot)
# Flat ground runs on to the horizon (exterior.CLIP_END stays beyond it): a 30 m plane ended in the middle of the
# exterior views, the HDRI's own ground showed behind its edge (the "lake shore" of real02's views) and the aerial
# view saw the plane's corner. A slope keeps MARGIN_M (its grid would get too coarse near the building).
HORIZON_M = 1000.0
PLOT_MARGIN_M = 15.0
GRASS_LIFT = 0.004               # draped areas stand this far above the ground (no coplanar faces)
PAVING_LIFT = 0.012
PLOT_WALL_STEP_M = 2.0
LIGHT_WELL_CLEARANCE = 0.05      # sill this little above the ground outside (or below it) -> light well
DEFAULTS = {
    "plot_wall_height": 1.2, "plot_wall_thickness": 0.2,
    "light_well_depth": 0.8, "light_well_side": 0.2, "light_well_wall": 0.1, "light_well_below_sill": 0.15,
    "light_well_curb": 0.05,
    "tree_height_factor": 1.6, "trunk_radius": 0.12, "crown_share": 0.6,
    "plant_height": 0.8, "shrub_height_factor": 1.2,
}
# Milestone 13 (T6): the tree size classes by the crown radius (docs/milestone13.md §13.2): the height is
# tree_height_factor x the crown diameter clamped to the class range; a crown under 1.5 m radius is a shrub.
TREE_CLASSES = (("shrub", 0.0, 1.5, 0.4, 3.0), ("small", 1.5, 2.5, 4.0, 6.0), ("medium", 2.5, 4.0, 6.0, 10.0),
                ("large", 4.0, math.inf, 10.0, 15.0))      # (class, r_min, r_max, h_min, h_max)
AXES = {"+x": (1.0, 0.0), "-x": (-1.0, 0.0), "+y": (0.0, 1.0), "-y": (0.0, -1.0)}
# Drawing-relative sides (no north known): the plan's bottom edge is the front.
SIDE_DIRECTIONS = {"north": "+y", "south": "-y", "east": "+x", "west": "-x",
                   "front": "-y", "back": "+y", "left": "-x", "right": "+x"}
COMPASS = {"north": 0.0, "east": 90.0, "south": 180.0, "west": 270.0}


def tree_height(crown_radius_m: float) -> tuple[float, str]:
    """``(height_m, size_class)`` of a tree from its crown radius (pure; Milestone 13 T6): ``shrub`` under a
    1.5 m crown radius (``shrub_height_factor`` x the diameter, 0.4-3.0 m), ``small`` 1.5-2.5 m -> 4-6 m,
    ``medium`` 2.5-4 m -> 6-10 m, ``large`` over 4 m -> 10-15 m (``tree_height_factor`` x the diameter clamped to
    the class range). No 4 m minimum: a 0.36 m symbol is a 0.86 m shrub."""
    r = max(0.0, float(crown_radius_m))
    for cls, r0, r1, h0, h1 in TREE_CLASSES:
        if r0 <= r < r1:
            factor = DEFAULTS["shrub_height_factor"] if cls == "shrub" else DEFAULTS["tree_height_factor"]
            return round(min(h1, max(h0, factor * 2.0 * r)), 3), cls
    return 15.0, "large"


# The inferred species per climate and size class (user OK of 12 Oct 2026: species not named in the documents
# are inferred and named in the report). The Mediterranean / Anatolian set for Turkish projects, a temperate set
# otherwise; every name is a key of wenart.blender.vegetation.SPECIES.
SPECIES_BY_CLIMATE = {
    "mediterranean": {"shrub": "oleander", "small": "olive", "medium": "stone_pine", "large": "plane",
                      "hedge_low": "boxwood", "hedge_mid": "cherry_laurel", "hedge_high": "cypress_hedge"},
    "temperate": {"shrub": "privet_shrub", "small": "birch", "medium": "maple", "large": "oak",
                  "hedge_low": "boxwood", "hedge_mid": "privet", "hedge_high": "hornbeam"},
}
# 27 Oct 2026 (generality review: the old word list held one project's district name and matched by substring, so
# "salon", "villa" or "kat" in any plan meant Mediterranean). The climate comes, in this order, from: the brief's or
# the site's explicit climate; a location the brief names (``LOCATION_CLIMATE``, whole words: a region or city of a
# known climate, Koppen Csa/Csb coasts as "mediterranean", continental and oceanic places as "temperate"); the
# drawing's language (``LANGUAGE_WORDS``: words only that language uses for rooms, two or more) and the climate most
# of that country's houses stand in (``LANGUAGE_CLIMATE``), a low-confidence guess the report asks to confirm; else
# temperate. Words are compared without accents and case (``_plain``).
LOCATION_CLIMATE = {
    "mediterranean": ("mediterranean", "akdeniz", "aegean", "ege", "marmara", "istanbul", "izmir", "antalya", "mugla",
                      "bodrum", "fethiye", "alanya", "cesme", "mersin", "adana", "greece", "athens", "crete", "cyprus",
                      "malta", "sicily", "sardinia", "corsica", "andalusia", "provence", "riviera", "cote d azur",
                      "barcelona", "valencia", "malaga", "lisbon", "algarve", "dalmatia", "croatia coast", "beirut",
                      "tel aviv", "tunis", "algiers", "california", "los angeles", "perth", "adelaide", "cape town",
                      "santiago"),
    "temperate": ("ankara", "konya", "kayseri", "erzurum", "sivas", "eskisehir", "trabzon", "london", "paris",
                  "berlin", "munich", "amsterdam", "brussels", "copenhagen", "stockholm", "oslo", "helsinki", "vienna",
                  "zurich", "prague", "warsaw", "dublin", "edinburgh", "new york", "boston", "chicago", "toronto",
                  "vancouver", "seattle", "melbourne", "wellington", "tokyo", "seoul"),
}
LANGUAGE_WORDS = {
    "tr": ("mutfak", "banyo", "yatak", "otopark", "bahce", "giris", "ebeveyn", "cocuk", "oturma", "yemek odasi",
           "kiler", "camasir", "merdiven", "vestiyer", "calisma", "misafir", "hamam", "antre", "dolap"),
    # round S8 pass 4 (S1): the other languages the roof words are read in (data only; no climate is guessed from them)
    "en": ("kitchen", "bathroom", "bedroom", "living room", "dining room", "hallway", "laundry", "wardrobe", "staircase", "study"),
    "de": ("kueche", "kuche", "schlafzimmer", "wohnzimmer", "badezimmer", "esszimmer", "kinderzimmer", "flur", "abstellraum", "treppenhaus"),
    "fr": ("cuisine", "chambre", "salle de bain", "sejour", "couloir", "buanderie", "escalier", "salon"),
    "it": ("cucina", "camera da letto", "soggiorno", "bagno", "corridoio", "ripostiglio", "scala", "ingresso"),
}
LANGUAGE_CLIMATE = {"tr": "mediterranean"}         # most of Turkey's houses: the Marmara, Aegean and Mediterranean coasts
LOCATION_FIELDS = (("brief", "location"), ("brief", "address"), ("brief.site", "location"), ("brief.site", "address"),
                   ("project", "location"), ("project", "address"), ("site", "location"), ("site", "address"))


def _plain(text: str) -> str:
    """``text`` in lower case without accents, its words split by single spaces and padded (pure)."""
    import re
    import unicodedata

    t = unicodedata.normalize("NFKD", str(text).replace("ı", "i").replace("İ", "I")).casefold()
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    return " " + " ".join(re.findall(r"[^\W\d_]+", t)) + " "


def _words_in(blob: str, words) -> list[str]:
    return [w for w in words if w and f" {_plain(w).strip()} " in blob]


def climate_of(building: dict) -> dict:
    """The project's climate for the inferred species (pure): ``{"climate": "mediterranean" | "temperate",
    "source", "inferred", "evidence": [words]}`` (and ``"ask"`` when it is a guess from the drawing's language). The
    order: the brief's or the site's ``climate``; a location the brief, the project or the site names
    (``LOCATION_FIELDS`` / ``LOCATION_CLIMATE``, whole words); the drawing's language (``LANGUAGE_WORDS`` in the room
    and site labels, two or more words) and ``LANGUAGE_CLIMATE``; else temperate."""
    project = building.get("project") if isinstance(building.get("project"), dict) else {}
    brief = project.get("brief") if isinstance(project.get("brief"), dict) else {}
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    bsite = brief.get("site") if isinstance(brief.get("site"), dict) else {}
    for src, value in (("brief.climate", brief.get("climate")), ("site.climate", site.get("climate")),
                       ("brief.site.climate", bsite.get("climate"))):
        if isinstance(value, str) and value.strip().lower() in SPECIES_BY_CLIMATE:
            return {"climate": value.strip().lower(), "source": src, "inferred": False, "evidence": [value]}
    holders = {"brief": brief, "brief.site": bsite, "project": project, "site": site}
    for holder, key in LOCATION_FIELDS:
        value = holders[holder].get(key)
        if not isinstance(value, str) or not value.strip():
            continue
        blob = _plain(value)
        for climate, words in LOCATION_CLIMATE.items():
            hits = _words_in(blob, words)
            if hits:
                return {"climate": climate, "source": f"the location in {holder}.{key}", "inferred": True,
                        "evidence": hits[:4]}
    texts = [str(r.get("label_raw") or r.get("label") or "") for r in building.get("rooms") or [] if isinstance(r, dict)]
    texts += [str(a.get("label_raw") or a.get("label") or "") for a in site.get("areas") or [] if isinstance(a, dict)]
    blob = _plain(" ".join(texts))
    for lang, words in LANGUAGE_WORDS.items():
        hits = _words_in(blob, words)
        if len(hits) >= 2 and lang in LANGUAGE_CLIMATE:
            return {"climate": LANGUAGE_CLIMATE[lang], "inferred": True, "evidence": sorted(set(hits))[:8],
                    "source": f"the drawing's language ({lang}): the climate most of its houses stand in (a guess)",
                    "ask": "the site's location or climate (brief: site.location or site.climate)"}
    return {"climate": "temperate", "source": "no climate, location or language word: temperate assumed",
            "inferred": True, "evidence": []}


def species_for(size_class: str, climate: str = "temperate", kind: str = "tree") -> str:
    """The inferred species name of a tree size class (``shrub`` / ``small`` / ``medium`` / ``large``) or a hedge
    height class (``kind`` ``hedge``: ``low`` / ``mid`` / ``high``) in a climate (``SPECIES_BY_CLIMATE``)."""
    table = SPECIES_BY_CLIMATE.get(climate) or SPECIES_BY_CLIMATE["temperate"]
    key = f"hedge_{size_class}" if kind == "hedge" else size_class
    return table.get(key) or table["small"]


def _value(entry) -> Optional[float]:
    if isinstance(entry, dict):
        v = entry.get("value")
        return None if v is None else float(v)
    if isinstance(entry, (int, float)) and not isinstance(entry, bool):
        return float(entry)
    return None


def north_deg(building: dict) -> tuple[float, str]:
    """``(north_deg, source)``: the compass bearing of the building's +Y axis (``site.north_deg``), else 0
    (assumed: +Y is north)."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    entry = site.get("north_deg")
    v = _value(entry)
    if v is None:
        return 0.0, "assumed (+Y is north: no north arrow)"
    method = entry.get("method") if isinstance(entry, dict) else None
    return v % 360.0, f"site.north_deg ({method or 'given'})"


def compass_to_building(azimuth_deg: float, north: float) -> tuple[float, float]:
    """Unit vector in the building frame of a compass direction (degrees clockwise from north), when the
    building's +Y axis points to the compass bearing ``north``."""
    a = math.radians(float(azimuth_deg) - float(north))
    return (math.sin(a), math.cos(a))


def nearest_axis(d: Sequence[float]) -> str:
    return max(AXES, key=lambda k: AXES[k][0] * d[0] + AXES[k][1] * d[1])


# Drawing-relative sides (docs/milestone10.md §1.6b row 1, $defs/side): front = -Y, back = +Y, left = -X, right = +X.
DRAWING_SIDES = {"front": (0.0, -1.0), "back": (0.0, 1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}


def side_direction(side: Optional[str], north: float = 0.0) -> Optional[tuple[float, float]]:
    """The outward unit vector in the building frame of a ``$defs/side`` (a compass side with the building's
    ``north`` bearing, or a drawing-relative one); None for ``all`` or an unknown word."""
    if side in COMPASS:
        return compass_to_building(COMPASS[side], north)
    return DRAWING_SIDES.get(str(side)) if side else None


def side_of(direction: Sequence[float], north: float = 0.0, north_known: bool = True) -> str:
    """The ``$defs/side`` an outward direction (building frame) faces within 45 degrees: a compass side when
    north is known, else front / back / left / right."""
    if north_known:
        theta = math.degrees(math.atan2(float(direction[1]), float(direction[0])))
        bearing = (float(north) + 90.0 - theta) % 360.0
        return min(COMPASS, key=lambda s: abs((bearing - COMPASS[s] + 180.0) % 360.0 - 180.0))
    return max(DRAWING_SIDES, key=lambda s: DRAWING_SIDES[s][0] * direction[0] + DRAWING_SIDES[s][1] * direction[1])


# --------------------------------------------------------------------------
# Terrain
# --------------------------------------------------------------------------

GROUND_FROM_ELEVATION = "ground_from_elevation"      # ``ingest.agent_reading.GROUND_RULE``: a side's ground the drawn elevation gives (round S13, review D20 R3)
# The drawn elevation's ground against the level marks (review S13 pass 1 R2). A copy of the ``ground_from_elevation:`` block of wenart/defaults.yaml
# (Blender's Python has no PyYAML; tests/test_elevation_agent_s13_20261217.py pins the two): ``sides_min`` sides of drawn ground win over a terrain
# surface of level marks; a side's drawn ground agrees with the marks it passes within ``mark_tol_m`` (marks on that side of the building within
# ``mark_reach_m`` of it), else the marks stay on that side and the conflict is listed.
GROUND_FROM_ELEVATION_RULE = {"sides_min": 2, "mark_tol_m": 1.0, "mark_reach_m": 8.0, "frame_reach_m": 0.5}
GROUND_FROM_ELEVATION_SIDES_MIN = GROUND_FROM_ELEVATION_RULE["sides_min"]
_RULE_YAML: dict = {}


def _yaml_rule() -> dict:
    """The ``ground_from_elevation:`` block of wenart/defaults.yaml where PyYAML and the file are there (a CPU run), else ``{}`` (Blender's Python:
    ``GROUND_FROM_ELEVATION_RULE`` is the copy); read once."""
    if "v" not in _RULE_YAML:
        try:
            import yaml
            from wenart.brief import DEFAULTS_PATH

            _RULE_YAML["v"] = dict((yaml.safe_load(DEFAULTS_PATH.read_text(encoding="utf-8")) or {}).get("ground_from_elevation") or {})
        except (ImportError, OSError, ValueError):
            _RULE_YAML["v"] = {}
    return _RULE_YAML["v"]


def ground_from_elevation_params(overrides: Optional[dict] = None) -> dict:
    """The one accessor of the rule's numbers: the defaults.yaml block on a CPU run, else the copy ``GROUND_FROM_ELEVATION_RULE``, then the caller's
    overrides (review S13 pass 2 M3)."""
    return {**GROUND_FROM_ELEVATION_RULE, **_yaml_rule(), **(overrides or {})}


def ground_marks(ground: dict) -> list:
    """The drawn ground marks of the building JSON as ``{x, y, z, id}``: the terrain surface's points and ``ground.points`` (each once; a point
    labelled ``inferred``, such as an entrance pin, is no drawn mark: review S13 pass 3 M1). ``id`` is the
    entity of the mark's evidence (or its mark id) where ``ground.points`` names it, so a conflict can point at the drawn mark (review S13 pass 2 R1)."""
    ground = ground if isinstance(ground, dict) else {}
    names, inferred = {}, set()
    for q in ground.get("points") or []:
        if isinstance(q, dict) and all(isinstance(q.get(k), (int, float)) for k in ("x", "y", "z")):
            if q.get("inferred"):
                inferred.add(tuple(round(float(q[k]), 3) for k in ("x", "y", "z")))   # an entrance pin or another inferred point is no drawn mark
                continue
            ev = next((e.get("entity") for e in q.get("evidence") or [] if isinstance(e, dict) and e.get("entity")), None)
            names[tuple(round(float(q[k]), 3) for k in ("x", "y", "z"))] = str(ev or q.get("mark_id") or "") or None
    out, seen = [], set()
    pts = list((ground.get("surface") or {}).get("points") or []) if isinstance(ground.get("surface"), dict) else []
    pts += list(ground.get("points") or [])
    for q in pts:
        try:
            t = (float(q["x"]), float(q["y"]), float(q["z"])) if isinstance(q, dict) else (float(q[0]), float(q[1]), float(q[2]))
        except (KeyError, TypeError, ValueError, IndexError):
            continue
        key = tuple(round(v, 3) for v in t)
        if key not in seen and key not in inferred:
            seen.add(key)
            out.append({"x": t[0], "y": t[1], "z": t[2], "id": names.get(key)})
    return out


def side_axis(side: Optional[str], north: float = 0.0) -> Optional[str]:
    """The axis (``+x`` ...) a compass side's ground level belongs to (pure)."""
    if side in SIDE_DIRECTIONS:
        axis = SIDE_DIRECTIONS[side]
        return nearest_axis(compass_to_building(COMPASS[side], north)) if side in COMPASS and north else axis
    return None


def ground_frame_rect(building: dict, params: Optional[dict] = None) -> Optional[list]:
    """``[x0, y0, x1, y1]``: the one frame a side's drawn ground is measured against its marks in (review S13 pass 2 R2, UL747). The terrain is cut around
    the largest outline of the levels at or just under the highest drawn ground level (``build.ground_outline``); this is the bounding box of
    the walls of those levels, taken from the building JSON so that apply and the build see the same rectangle. The highest ground level is
    the highest the plan marks and the plinth give (the elevations' own levels do not take part: no circle); with none, the lowest level.
    None when no wall is drawn."""
    q = ground_from_elevation_params(params)
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    ground = site.get("ground") if isinstance(site.get("ground"), dict) else {}
    zs = [_value(g.get("z")) for g in ground.get("levels") or [] if isinstance(g, dict) and g.get("rule") != GROUND_FROM_ELEVATION]
    zs += [m["z"] for m in ground_marks(ground)]
    zs = [z for z in zs if z is not None]
    if not zs and isinstance(site.get("plinth"), dict) and isinstance(site["plinth"].get("top_z"), (int, float)):
        zs = [float(site["plinth"]["top_z"])]
    levels = sorted((lv for lv in building.get("levels") or [] if isinstance(lv.get("elevation"), (int, float))), key=lambda lv: float(lv["elevation"]))
    if not levels:
        return None
    top = max(zs) if zs else float(levels[0]["elevation"])
    touching = [lv for lv in levels if float(lv["elevation"]) <= top + q["frame_reach_m"]] or levels[:1]
    best = None
    for lv in touching:
        pts = [c for w in building.get("walls") or [] if w.get("level_id") == lv["id"] for c in (w.get("start"), w.get("end")) if c]
        if not pts:
            continue
        r = [min(float(c[0]) for c in pts), min(float(c[1]) for c in pts), max(float(c[0]) for c in pts), max(float(c[1]) for c in pts)]
        if best is None or (r[2] - r[0]) * (r[3] - r[1]) > (best[2] - best[0]) * (best[3] - best[1]):
            best = r
    return best


def measure_ground_side(building: dict, side: str, z: float, rect: Optional[Sequence[float]] = None, params: Optional[dict] = None,
                        north: Optional[float] = None) -> Optional[dict]:
    """The one measurement of a side's drawn ground ``z`` against the plan's level marks on that side (pure; review S13 pass 2 R2): the row
    ``{side, axis, z, rect, frame, marks: [{x, y, z, id}], worst_m, agrees, tol_m, reach_m, state}``. ``state`` is one of three (review S13 pass 4):
    ``agrees`` (a mark on that side of the ``rect`` (default ``ground_frame_rect``) within ``mark_reach_m`` of it, each within ``mark_tol_m``: the
    line is confirmed, ``from_documents``), ``conflict`` (a mark differs by more: the marks stay and the reader is asked) and ``no_marks`` (no
    mark in reach: nothing contradicts the line, it is built ``inferred``, and it does not count toward ``sides_min``). ``agrees`` is False only
    for a conflict. None when no frame or no axis can be named."""
    q = ground_from_elevation_params(params)
    rect = list(rect) if rect is not None else ground_frame_rect(building, q)
    if north is None:
        north, _src = north_deg(building)
    axis = side_axis(side, north)
    if rect is None or axis is None:
        return None
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    mid = ((rect[0] + rect[2]) / 2.0, (rect[1] + rect[3]) / 2.0)
    on_side = []
    for m in ground_marks(site.get("ground") if isinstance(site.get("ground"), dict) else {}):
        if nearest_axis((m["x"] - mid[0], m["y"] - mid[1])) != axis:
            continue
        dx = max(rect[0] - m["x"], 0.0, m["x"] - rect[2])
        dy = max(rect[1] - m["y"], 0.0, m["y"] - rect[3])
        if math.hypot(dx, dy) <= q["mark_reach_m"]:
            on_side.append(m)
    worst = max((abs(m["z"] - z) for m in on_side), default=0.0)
    return {"side": side, "axis": axis, "z": round(float(z), 3), "rect": [round(v, 3) for v in rect], "frame": "ground_frame_rect", "marks": on_side,
            "worst_m": round(worst, 3), "agrees": worst <= q["mark_tol_m"], "tol_m": q["mark_tol_m"], "reach_m": q["mark_reach_m"],
            "state": ("no_marks" if not on_side else "agrees" if worst <= q["mark_tol_m"] else "conflict")}


def elevation_vs_marks(ground: dict, rect: Sequence[float], north: float = 0.0, params: Optional[dict] = None) -> list:
    """Each drawn elevation ground level (rule ``ground_from_elevation``) against the drawn level marks on its side (pure): the row of
    ``measure_ground_side`` (``agrees`` also True when the reader decided for the elevation, ``decided``). The verdict the entry stores
    (``marks_check``, measured once at apply in ``ground_frame_rect``) is used as it is; only an entry without one (a reading stored before) is
    measured here, in the ``rect`` given (the build's outline), with ``frame`` ``outline``."""
    q = ground_from_elevation_params(params)
    rows = []
    for e in (ground or {}).get("levels") or []:
        if not isinstance(e, dict) or e.get("rule") != GROUND_FROM_ELEVATION:
            continue
        z = _value(e.get("z"))
        if z is None:
            continue
        chk = e.get("marks_check") if isinstance(e.get("marks_check"), dict) else None
        if chk is None:
            row = measure_ground_side({"site": {"ground": ground}}, str(e.get("side")), z, rect, q, north)
            if row is None:
                continue
            row["frame"] = "outline"
        else:
            row = dict(chk, z=round(z, 3))
        row["decided"] = bool(e.get("decided"))
        row["agrees"] = bool(row["agrees"]) or row["decided"]
        row["state"] = "decided" if row["decided"] else row.get("state") or ("agrees" if row["agrees"] else "conflict")
        row["confirmed"] = row["state"] in ("agrees", "decided")      # a side with no mark in reach (no_marks) is built, but confirms nothing
        row["decision"] = e.get("decision")
        rows.append(row)
    return rows


def drawn_ground_wins(ground: dict, rect: Optional[Sequence[float]] = None, north: float = 0.0, params: Optional[dict] = None) -> bool:
    """Round S13 (review D20 R3: real13's terrain was a TIN of two ramp marks and a door pin, the elevations draw the grade): the ground levels
    the drawn elevations gave (rule ``ground_from_elevation``, verified against the level marks) of at least ``sides_min`` sides win over a
    terrain surface of level marks (pure). Review pass 1 R2: with the building's ``rect`` only the sides whose level agrees with the marks they
    pass (or that the reader decided for) count (``elevation_vs_marks``)."""
    q = ground_from_elevation_params(params)
    if rect is None:
        sides = {x.get("side") for x in (ground or {}).get("levels") or [] if isinstance(x, dict) and x.get("rule") == GROUND_FROM_ELEVATION}
        return len(sides) >= q["sides_min"]
    return sum(1 for r in elevation_vs_marks(ground, rect, north, q) if r["confirmed"]) >= q["sides_min"]


def recorded_ground_conflicts(building: dict, north: float = 0.0, listed: Sequence[str] = ()) -> list:
    """The ground conflicts apply recorded (``building.ground_conflicts``, undecided: no level entry was written) as terrain rows
    ``{side, axis, z, marks, worst_m, agrees False, decided False, frame "recorded", decision, elevation_id}``, except those on an axis already
    ``listed`` (pure; review S13 pass 3 M2)."""
    out = []
    for g in building.get("ground_conflicts") or []:
        if not isinstance(g, dict) or g.get("kind") != "ground_conflict" or g.get("decided"):
            continue
        axis = side_axis(str(g.get("facade")), north)
        if axis is None or axis in listed or any(r["axis"] == axis for r in out):
            continue
        out.append({"side": g.get("facade"), "axis": axis, "z": round(float(g.get("elevation_z") or 0.0), 3), "marks": list(g.get("marks") or []),
                    "worst_m": g.get("worst_m"), "agrees": False, "decided": False, "frame": "recorded", "decision": g.get("decision"),
                    "elevation_id": g.get("elevation_id")})
    return out


def terrain_model(building: dict, outline: Sequence[Sequence[float]], default_z: float = 0.0,
                  overrides: Optional[dict] = None) -> dict:
    """The ground levels around the building (pure; see the module docstring).

    ``overrides``: ``{axis: {"z", "reason", "opening_ids"}}`` the build's own terrain changes (``door_terrain``:
    the ground at a basement door's floor on its side; assumed); a side with a drawn level of its own keeps it
    (a warning). Returns ``{"kind": "flat" | "sides", "z": {axis: z}, "rect": [x0, y0, x1, y1], "sides":
    [{"side", "axis", "z", "method"}], "assumed": [{"field", "value", "reason"}], "warnings", "changes":
    [{"axis", "z", "reason", "opening_ids"}]}``."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    ground = site.get("ground") if isinstance(site.get("ground"), dict) else {}
    north, north_src = north_deg(building)
    xs = [float(p[0]) for p in outline] or [0.0]
    ys = [float(p[1]) for p in outline] or [0.0]
    rect = [min(xs), min(ys), max(xs), max(ys)]
    assumed, warnings, sides = [], [], []
    surface = ground.get("surface") if isinstance(ground.get("surface"), dict) else None
    mid = ((rect[0] + rect[2]) / 2.0, (rect[1] + rect[3]) / 2.0)
    probe = {"+x": (rect[2] + 0.5, mid[1]), "-x": (rect[0] - 0.5, mid[1]), "+y": (mid[0], rect[3] + 0.5), "-y": (mid[0], rect[1] - 0.5)}
    kept_surface, conflicts, ground_rows = None, [], []
    if surface is not None and any(isinstance(x, dict) and x.get("rule") == GROUND_FROM_ELEVATION for x in ground.get("levels") or []):
        ground_rows = elevation_vs_marks(ground, rect, north)
        conflicts = [r for r in ground_rows if not r["agrees"]]
        if drawn_ground_wins(ground, rect, north):
            kept_surface = surface          # the marks' own ground stays on the sides whose drawn ground contradicts them (and on sides with none)
            surface = None
        for r in conflicts:
            warnings.append(f"ground conflict, {r['side']} ({r['axis']}): the drawn elevation's ground z {r['z']:+.2f} m differs by up to {r['worst_m']:.2f} m "
                            f"from the drawn level marks on that side {[(round(m['x'], 2), round(m['y'], 2), m['z'], m.get('id')) for m in r['marks']]}: the marks "
                            f"stay (answer prefer elevation to the question to replace them), the side is not replaced")
        if surface is not None:
            warnings.append("the drawn elevations' ground (rule ground_from_elevation) holds on too few sides against the level marks: "
                            "the terrain surface of the marks is kept")
    recorded = recorded_ground_conflicts(building, north, {r["axis"] for r in conflicts})
    for r in recorded:
        warnings.append(f"ground conflict, {r['side']} ({r['axis']}): the drawn elevation's ground z {r['z']:+.2f} m differs by up to {r['worst_m']:.2f} m "
                        f"from the drawn level marks on that side {[(round(m['x'], 2), round(m['y'], 2), m['z'], m.get('id')) for m in r['marks']]}: the marks "
                        f"stay (recorded at apply), the side is not replaced")
    conflicts = conflicts + recorded      # the record lists apply's conflicts too (they never became a level entry)
    if surface and surface.get("kind") in ("planar", "tin") and len(surface.get("points") or []) >= 3:
        # Milestone 12: the terrain surface from ground marks (wenart.levels.terrain).
        for axis in sorted(overrides or {}):
            warnings.append(f"{', '.join((overrides[axis].get('opening_ids') or []))}: below the drawn terrain "
                            f"surface on the {axis} side; the surface is kept")
        zs = {k: LT.surface_z(surface, *p) for k, p in probe.items()}
        if surface.get("inferred"):
            assumed.append({"field": "terrain", "value": surface["kind"],
                            "reason": surface.get("reason") or "terrain surface inferred"})
        return {"kind": surface["kind"], "z": zs, "rect": rect, "sides": sides, "assumed": assumed,
                "warnings": warnings, "north_deg": north, "north_source": north_src, "changes": [],
                "surface": surface, "ground_conflicts": conflicts}
    by_axis: dict[str, list[float]] = {}
    flat_z, from_drawn = None, set()
    for entry in ground.get("levels") or []:
        if not isinstance(entry, dict):
            continue
        z = _value(entry.get("z"))
        if z is None:
            continue
        name = str(entry.get("side") or "all")
        method = (entry.get("z") or {}).get("method") if isinstance(entry.get("z"), dict) else None
        if method == "assumed":
            assumed.append({"field": f"ground:{name}", "value": z,
                            "reason": (entry.get("z") or {}).get("note") or "ground level assumed in the building JSON"})
        if name == "all":
            flat_z = z
            sides.append({"side": name, "axis": None, "z": z, "method": method})
            continue
        az = entry.get("azimuth_deg")
        if az is not None:
            axis = nearest_axis(compass_to_building(float(az), north))
        elif name in SIDE_DIRECTIONS:
            axis = SIDE_DIRECTIONS[name]
            if name in COMPASS and north:
                axis = nearest_axis(compass_to_building(COMPASS[name], north))
        else:
            warnings.append(f"ground side {name!r} without an azimuth: not used")
            continue
        if entry.get("rule") == GROUND_FROM_ELEVATION and any(r["axis"] == axis for r in conflicts):
            continue                                  # the drawn marks stay on this side (conflict listed)
        by_axis.setdefault(axis, []).append(z)
        row = {"side": name, "axis": axis, "z": z, "method": method}
        if entry.get("rule") == GROUND_FROM_ELEVATION:
            # review S13 pass 3 R2: the reader's side keeps its labels (inferred, the decision, the model, the round, the reason; decided over the marks)
            row.update({k: entry[k] for k in ("inferred", "decided", "decision", "model", "round", "reason", "state") if entry.get(k) not in (None, "")})
            from_drawn.add(axis)
            if entry.get("inferred"):
                why = ("decided over the plan's level marks" if entry.get("decided") else
                       "no drawn mark within reach; from the elevation's ground line only" if entry.get("state") == "no_marks" else
                       "the drawn elevation's ground line of the side")
                assumed.append({"field": f"ground:{axis}", "value": round(z, 4), "inferred": True, "decision": entry.get("decision"),
                                "model": entry.get("model"), "round": entry.get("round"), "decided": bool(entry.get("decided")),
                                "state": entry.get("state"), "reason": f"{name} side: {why}" + (f" ({entry['reason']})" if entry.get("reason") and entry.get("state") != "no_marks" else "")})
        sides.append(row)
    if kept_surface is not None:
        before = {k: LT.surface_z(kept_surface, *pt) for k, pt in probe.items()}
        for axis in AXES:                             # a side the drawn elevations do not (or must not) replace keeps the marks' ground
            if axis not in by_axis:
                by_axis[axis] = [before[axis]]
                sides.append({"side": None, "axis": axis, "z": before[axis], "method": "drawn_marks"})
        warnings.append("the ground of the drawn elevations (rule ground_from_elevation) replaces the terrain surface of level marks on the sides "
                        "where it agrees with them: " + "; ".join(
                            f"{axis} {before[axis]:+.2f} -> {sum(by_axis[axis]) / len(by_axis[axis]):+.2f} m" for axis in sorted(from_drawn)))
    changes = []
    for axis, ov in sorted((overrides or {}).items()):
        if axis in by_axis:
            warnings.append(f"{', '.join(ov.get('opening_ids') or [])}: below the drawn ground on the {axis} side; "
                            f"the drawn ground is kept")
            continue
        by_axis[axis] = [float(ov["z"])]
        sides.append({"side": None, "axis": axis, "z": float(ov["z"]), "method": "assumed"})
        assumed.append({"field": f"ground:{axis}", "value": round(float(ov["z"]), 4), "reason": ov["reason"]})
        changes.append({"axis": axis, "z": round(float(ov["z"]), 4), "reason": ov["reason"],
                        "opening_ids": list(ov.get("opening_ids") or [])})
    if not by_axis:
        z = flat_z if flat_z is not None else default_z
        if flat_z is None:
            assumed.append({"field": "ground", "value": z, "reason": "no ground level drawn: the ground is flat at "
                                                                      f"z {z:.2f} (the lowest level above ground)"})
        return {"kind": "flat", "z": {k: z for k in AXES}, "rect": rect, "sides": sides, "assumed": assumed,
                "warnings": warnings, "north_deg": north, "north_source": north_src, "changes": changes, "ground_conflicts": conflicts}
    zs = {k: sum(v) / len(v) for k, v in by_axis.items()}
    mean = sum(zs.values()) / len(zs)
    for k in AXES:
        if k not in zs:
            zs[k] = flat_z if flat_z is not None else mean
            if flat_z is None:                     # a drawn "all" level holds for the sides without their own
                assumed.append({"field": f"ground:{k}", "value": round(zs[k], 4),
                                "reason": "no ground level drawn on this side: the mean of the drawn sides"})
    kind = "flat" if max(zs.values()) - min(zs.values()) < 1e-6 else "sides"
    if kind == "sides":
        assumed.append({"field": "terrain_slope", "value": "between the sides",
                        "reason": "the ground between two sides of different level slopes around the building "
                                  "corner (no retaining wall drawn)"})
    return {"kind": kind, "z": zs, "rect": rect, "sides": sides, "assumed": assumed, "warnings": warnings,
            "north_deg": north, "north_source": north_src, "changes": changes, "ground_conflicts": conflicts}


def door_terrain(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
                 outlines: Optional[dict] = None) -> dict:
    """The build's terrain changes for outside doors below the ground (pure; §3.2 item 5): a door on an outer
    wall whose bottom lies more than ``LIGHT_WELL_CLEARANCE`` under the ground outside (a basement door) puts
    the terrain of its side at its floor: ``{axis: {"z", "reason", "opening_ids"}}`` (the lowest door of a
    side), for ``terrain_model(..., overrides=)``."""
    from wenart.blender.shell import opening_centre_on_wall, opening_vertical

    ids = {lv["id"] for lv in levels}
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") in ids}
    out: dict = {}
    for o in building.get("openings") or []:
        lv = next((lv for lv in levels if lv["id"] == o.get("level_id")), None)
        wall = walls.get(o.get("wall_id"))
        if lv is None or wall is None or o.get("type") != "door":
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        side = outward_side(wall, (outlines or {}).get(lv["id"]) or outline, (cx, cy))     # its own level (#27)
        if side is None:
            continue
        levels_above = any(float(x["elevation"]) > float(lv["elevation"]) for x in levels)
        bottom, _top, _ = opening_vertical(o, lv, levels_above)
        half_t = float(wall["thickness"]) / 2.0
        gz = ground_z(terrain, cx + side[0] * (half_t + 0.3), cy + side[1] * (half_t + 0.3))
        if bottom >= gz - LIGHT_WELL_CLEARANCE:
            continue
        axis = nearest_axis(side)
        rec = out.setdefault(axis, {"z": bottom, "opening_ids": []})
        rec["z"] = min(rec["z"], bottom)
        rec["opening_ids"].append(o["id"])
    for axis, rec in out.items():
        rec["reason"] = (f"outside door {', '.join(rec['opening_ids'])} below the ground: the terrain on the {axis} "
                         f"side at its floor ({rec['z']:.2f} m), sloping to the drawn ground around the building "
                         f"corners (no retaining wall drawn)")
    return out


def ground_z(model: dict, x: float, y: float) -> float:
    """The ground level at ``(x, y)`` (``terrain_model``). A model of ``stand_terrain`` (fix round after P3) gives a
    point inside one of its flat platforms that platform's level (the highest one when they overlap).

    28 Oct 2026 (``grading``): a model with ``grading`` (the platforms' lawn and planted banks,
    ``grading.plan_embankments``) gives the graded ground there (``grading.grade_z``): the ground mesh, the walls, the
    flights, the plants and the cameras all stand on the same banks."""
    for poly, level in model.get("stand") or ():
        if G.point_in_polygon((x, y), poly):
            return float(level)
    rows = model.get("grading")
    if rows:
        return GR.grade_z(rows, x, y, _terrain_z(model, x, y))
    return _terrain_z(model, x, y)


def _terrain_z(model: dict, x: float, y: float) -> float:
    """The terrain model's own ground at ``(x, y)`` (``ground_z`` without the stands and the banks)."""
    z = model["z"]
    if model["kind"] == "flat":
        return float(z["+x"])
    if model["kind"] in ("planar", "tin") and model.get("surface"):
        return LT.surface_z(model["surface"], x, y)
    x0, y0, x1, y1 = model["rect"]
    dx = -1 if x < x0 else (1 if x > x1 else 0)
    dy = -1 if y < y0 else (1 if y > y1 else 0)
    if dx == 0 and dy == 0:                           # under the building: the nearest side
        d = {"-x": x - x0, "+x": x1 - x, "-y": y - y0, "+y": y1 - y}
        near = min(d.values())
        # A building corner belongs to two sides: the lower one (the ground never rises over a door there).
        return float(min(z[k] for k in d if d[k] <= near + 1e-9))
    if dy == 0:
        return float(z["+x" if dx > 0 else "-x"])
    if dx == 0:
        return float(z["+y" if dy > 0 else "-y"])
    cx, cy = (x1 if dx > 0 else x0), (y1 if dy > 0 else y0)
    w = math.atan2(abs(y - cy), abs(x - cx)) / (math.pi / 2.0)      # 0 along the x side, 1 along the y side
    zx, zy = float(z["+x" if dx > 0 else "-x"]), float(z["+y" if dy > 0 else "-y"])
    return (1.0 - w) * zx + w * zy


def stand_terrain(terrain: dict, platforms: Sequence[dict] = ()) -> dict:
    """The surface plants stand on (pure; fix round after P3, 16-17 Oct 2026): ``terrain`` with ``stand``, the
    polygon and level of every platform with a flat slab (``platforms``; a sloped one is draped on the terrain), the
    highest first, so ``ground_z`` gives a tree, a shrub or a hedge on a terrace the terrace's level. ``terrain``
    itself when no platform has a flat slab. The ground mesh, the walls and the platforms keep using ``terrain``."""
    stand = sorted(((geom2d.ccw([(float(p[0]), float(p[1])) for p in pf["polygon"]]), float(pf["z"]))
                    for pf in ground_platforms(platforms) if not pf.get("sloped") and len(pf.get("polygon") or []) >= 3),
                   key=lambda r: -r[1])
    return dict(terrain, stand=stand) if stand else terrain


def is_flat(model: dict) -> bool:
    return model["kind"] == "flat"


# --------------------------------------------------------------------------
# Extent, ground and draped areas
# --------------------------------------------------------------------------

def plot_polygon(building: dict) -> tuple[list, str]:
    """``(polygon, source)`` of the plot: ``site.plot`` (``build`` not false), else the hull of the plot
    walls, else []."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    plot = site.get("plot")
    if isinstance(plot, dict) and plot.get("build", True) is not False and len(plot.get("polygon") or []) >= 3:
        return geom2d.ccw(plot["polygon"]), f"site.plot ({plot.get('source') or 'given'})"
    walls = [w for w in site.get("boundary_walls") or [] if w.get("kind") == "plot"]
    pts = [p for w in walls for p in (w["start"], w["end"])]
    if len(pts) >= 3:
        hull = geom2d.convex_hull(pts)
        if len(hull) >= 3:
            return hull, "the hull of the plot walls"
    return [], "none"


def ground_extent(outline: Sequence[Sequence[float]], plot: Sequence[Sequence[float]],
                  margin: float = MARGIN_M) -> list[tuple[float, float]]:
    """The ground rectangle: ``margin`` (default ``MARGIN_M``) around the building and ``PLOT_MARGIN_M`` around
    the plot."""
    pts = [tuple(p[:2]) for p in outline]
    x0, y0, x1, y1 = G.bbox(pts)
    x0, y0, x1, y1 = x0 - margin, y0 - margin, x1 + margin, y1 + margin
    if plot:
        px0, py0, px1, py1 = G.bbox([tuple(p[:2]) for p in plot])
        x0, y0 = min(x0, px0 - PLOT_MARGIN_M), min(y0, py0 - PLOT_MARGIN_M)
        x1, y1 = max(x1, px1 + PLOT_MARGIN_M), max(y1, py1 + PLOT_MARGIN_M)
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


SKIRT_STEP_M = 5.0


def skirt_faces(extent: Sequence[Sequence[float]], terrain: dict, reach: float = HORIZON_M,
                step: float = SKIRT_STEP_M) -> tuple[list, list]:
    """The ground beyond a sloped ground's rectangle to the horizon (pure; 11 Oct 2026, real04: the site view looked
    down past the 15 m margin into a black world). The inner edge follows the ground (``ground_z`` every ``step``),
    the outer edge ``reach`` away lies at the ground's level there (the surface is flat beyond its marks). Quads
    face up."""
    x0, y0 = min(p[0] for p in extent), min(p[1] for p in extent)
    x1, y1 = max(p[0] for p in extent), max(p[1] for p in extent)
    X0, Y0, X1, Y1 = x0 - reach, y0 - reach, x1 + reach, y1 + reach

    def ticks(a: float, b: float) -> list[float]:
        n = max(1, int(math.ceil((b - a) / step)))
        return [a + (b - a) * k / n for k in range(n + 1)]

    verts: list = []
    faces: list = []

    def v(x: float, y: float) -> int:
        verts.append((x, y, ground_z(terrain, x, y)))
        return len(verts) - 1

    # each side: inner points along it and their outward projections; corners join two outer points
    sides = [([(x, y0) for x in ticks(x0, x1)], (0.0, Y0 - y0)),           # south, outward -y
             ([(x1, y) for y in ticks(y0, y1)], (X1 - x1, 0.0)),           # east, outward +x
             ([(x, y1) for x in reversed(ticks(x0, x1))], (0.0, Y1 - y1)),  # north, outward +y
             ([(x0, y) for y in reversed(ticks(y0, y1))], (X0 - x0, 0.0))]  # west, outward -x
    for pts, (dx, dy) in sides:
        inner = [v(x, y) for x, y in pts]
        outer = [v(x + dx, y + dy) for x, y in pts]
        for k in range(len(pts) - 1):
            faces.append((inner[k], outer[k], outer[k + 1], inner[k + 1]))   # ccw seen from above (outside the rect)
    for cx, cy, ox, oy in ((x0, y0, X0, Y0), (x1, y0, X1, Y0), (x1, y1, X1, Y1), (x0, y1, X0, Y1)):
        a, b, c, d = v(cx, cy), v(cx, oy), v(ox, oy), v(ox, cy)
        quad = (a, b, c, d)
        area = sum(verts[quad[i]][0] * verts[quad[(i + 1) % 4]][1] - verts[quad[(i + 1) % 4]][0] * verts[quad[i]][1]
                   for i in range(4))
        faces.append(quad if area > 0 else tuple(reversed(quad)))
    return verts, faces


def grid_step(polygon: Sequence[Sequence[float]]) -> float:
    x0, y0, x1, y1 = G.bbox([tuple(p[:2]) for p in polygon])
    return max(GRID_M, max(x1 - x0, y1 - y0) / GRID_MAX_CELLS)


def draped_faces(outer, holes, terrain: dict, lift: float = 0.0, z: Optional[float] = None,
                 step: Optional[float] = None) -> tuple[list, list]:
    """``(verts, faces)`` of a region (``outer`` minus ``holes``) on the ground (``ground_z`` + ``lift``),
    or flat at ``z`` + ``lift`` when ``z`` is given. Flat regions keep the convex pieces; on a slope every
    piece is cut on a grid (``step``, default ``grid_step``) and fanned into triangles."""
    pieces = geom2d.convex_pieces(geom2d.ccw(outer), [geom2d.ccw(h) for h in holes if len(h) >= 3])
    verts: list = []
    faces: list = []
    index: dict = {}
    flat = z is not None or is_flat(terrain)
    zf = (float(z) if z is not None else ground_z(terrain, 0.0, 0.0)) + lift

    def add(poly, tri: bool):
        if flat:
            pts = [(x, y, zf) for x, y in poly]
        else:
            pts = [(x, y, ground_z(terrain, x, y) + lift) for x, y in poly]
        ids = []
        for p in pts:                                # vertices shared by position (0.1 mm)
            key = (round(p[0], 4), round(p[1], 4))
            if key not in index:
                index[key] = len(verts)
                verts.append(p)
            ids.append(index[key])
        # pre-flight of pod P3: two points of a clipped cell within the 0.1 mm key share one vertex, so a face could
        # use a vertex twice (real04: 732 ground and 112 grass faces, "Mesh ground is not valid" in the glTF export);
        # the repeated corner is dropped and a face of fewer than 3 distinct vertices is not made
        ids = [i for k, i in enumerate(ids) if i != ids[k - 1]] if len(ids) > 1 else ids
        if not tri and len(set(ids)) == len(ids) >= 3:
            faces.append(ids)
            return
        for k in range(1, len(ids) - 1):               # a fan; a piece that still repeats a vertex is fanned too
            if len({ids[0], ids[k], ids[k + 1]}) == 3:
                faces.append([ids[0], ids[k], ids[k + 1]])

    if flat:
        for piece in pieces:
            add(piece, False)
        return verts, faces
    step = float(step) if step else grid_step(outer)
    for piece in pieces:
        bx0, by0, bx1, by1 = G.bbox(piece)
        i0, i1 = math.floor(bx0 / step), math.ceil(bx1 / step)
        j0, j1 = math.floor(by0 / step), math.ceil(by1 / step)
        for i in range(i0, i1):
            for j in range(j0, j1):
                cell = piece
                for a, b, c in ((-1.0, 0.0, i * step), (1.0, 0.0, -(i + 1) * step),
                                (0.0, -1.0, j * step), (0.0, 1.0, -(j + 1) * step)):
                    cell = geom2d.clip_half_plane(cell, a, b, c)
                    if not cell:
                        break
                if len(cell) >= 3 and G.polygon_area(cell) > 1e-6:
                    add(geom2d.ccw(cell), True)
    return verts, faces


# --------------------------------------------------------------------------
# Light wells
# --------------------------------------------------------------------------

def light_wells(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
                outlines: Optional[dict] = None, front_court: str = "no") -> tuple[list[dict], list[str]]:
    """``(wells, warnings)``: the light wells of windows whose sill lies less than ``LIGHT_WELL_CLEARANCE``
    above the ground outside (pure). A drawn light well (``site.ground.light_wells`` with the window's
    ``opening_id``) is used as drawn; any other is assumed: ``light_well_depth`` out from the wall face,
    ``light_well_side`` wider on each side, its floor ``light_well_below_sill`` under the sill. A door below
    the ground outside is a warning (no well is made for it). Each well: ``{"opening_id", "level_id",
    "polygon", "floor_z", "top_z", "outward", "source", "reason"}``.

    Milestone 11 (docs/milestone11.md §1.1 E9, decision D6, brief ``site_options.front_court``): ``auto`` makes a
    sunken front court (``front_courts``, ``source: inferred``, ``kind: front_court``) instead of the light well in
    front of a window whose sill lies more than ``COURT["min_below"]`` under the ground, ``yes`` in front of every
    window at least ``COURT["yes_min_below"]`` below the ground (30 Oct 2026, UL158: a window at grade keeps its
    paved light well), ``no`` (the default here, the M10 build) never; a drawn light well always wins."""
    from wenart.blender import complete as C
    from wenart.blender.shell import opening_centre_on_wall, opening_vertical

    # Milestone 12: the pipeline's copy of this rule (``source: assumed``, inferred) is no drawn light well.
    drawn = _drawn_wells(building)
    wells, warnings = [], []
    ids = {lv["id"] for lv in levels}
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") in ids}
    ground_floor_z = _ground_floor_z(building, levels)
    for o in building.get("openings") or []:
        lv = next((lv for lv in levels if lv["id"] == o.get("level_id")), None)
        wall = walls.get(o.get("wall_id"))
        if lv is None or wall is None or o.get("type") not in ("window", "door"):
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        out = outward_side(wall, (outlines or {}).get(lv["id"]) or outline, (cx, cy))      # its own level (#27)
        if out is None:
            continue
        levels_above = any(float(x["elevation"]) > float(lv["elevation"]) for x in levels)
        bottom, _top, _ = opening_vertical(o, lv, levels_above)
        half_t = float(wall["thickness"]) / 2.0
        probe = (cx + out[0] * (half_t + 0.3), cy + out[1] * (half_t + 0.3))
        gz = ground_z(terrain, *probe)
        if o["type"] == "door":
            if bottom < gz - LIGHT_WELL_CLEARANCE:
                warnings.append(f"{o['id']}: door bottom {bottom:.2f} m below the ground outside ({gz:.2f} m); "
                                f"no light well for a door")
            continue
        if bottom >= gz + LIGHT_WELL_CLEARANCE:
            continue
        # round S10 (review pass 2, P2-6): a window whose sill ``raise_sills_to_ground`` put on the ground has no kerb at its foot to note, and no well
        if o.get("sill_raised") and bottom >= gz - float(C.params()["window_ground_tol_m"]):
            continue
        if o["id"] in drawn and len(drawn[o["id"]].get("polygon") or []) >= 3:
            d = drawn[o["id"]]
            depth = float(d.get("depth") or (gz - bottom + DEFAULTS["light_well_below_sill"]))
            wells.append({"opening_id": o["id"], "level_id": lv["id"], "polygon": geom2d.ccw(d["polygon"]),
                          "floor_z": gz - depth, "top_z": gz, "outward": list(out), "source": "drawn",
                          "sill_z": bottom, "reason": "drawn light well"})
            continue
        ux, uy = (-out[1], out[0])
        below = gz - bottom
        # 26 Nov 2026 (audit rule R25, real17: shop windows 0.16 / 0.32 m under a sloping pavement got concrete pits):
        # a window of the ground floor or above needs the ground ``LIGHT_WELL_MIN_BELOW`` or more over its sill for a
        # light well; less is a kerb or regraded ground at the foot of the glazing (the elevation draws the ground line
        # crossing it). A basement window keeps its paved light well at grade (lesson UL158, user on real04)
        if below < LIGHT_WELL_MIN_BELOW - 1e-9 and not under_ground_floor(lv, ground_floor_z):
            warnings.append(f"{o['id']}: the ground outside ({gz:.2f} m) lies only {below:.2f} m over its sill "
                            f"({bottom:.2f} m): a kerb or regraded ground at the foot of the glazing, no light well "
                            f"(under {LIGHT_WELL_MIN_BELOW:g} m)")
            continue
        refused = None
        # 30 Oct 2026 (lesson UL158): ``yes`` courts only a window at least ``COURT["yes_min_below"]`` under the
        # ground; one at grade keeps its paved light well (a court's parapet would stand in front of the glazing)
        if (front_court == "yes" and below >= COURT["yes_min_below"]) or (front_court == "auto"
                                                                          and below > COURT["min_below"]):
            court = court_for(o, lv, (cx, cy), out, half_t, gz, below, front_court)
            refused = court_refused(building, levels, o, lv, (cx, cy), out, half_t, court["polygon"], terrain,
                                    outline, outlines, asked=front_court == "yes")
            if refused is None:
                wells.append(dict(court, sill_z=bottom))
                continue
        at_grade = (f"; brief front_court yes, but the sill lies only {below:.2f} m under the ground (under "
                    f"{COURT['yes_min_below']:g} m): no sunken court at grade (lesson UL158)"
                    if front_court == "yes" and refused is None else "")
        vent = window_glass_m2(o) <= VENT_MAX_M2 + 1e-9
        side, depth = (VENT_PIT["side"], VENT_PIT["depth"]) if vent else (DEFAULTS["light_well_side"],
                                                                          DEFAULTS["light_well_depth"])
        w = float(o["width"]) / 2.0 + side
        d0, d1 = half_t, half_t + depth
        poly = [(cx + ux * s + out[0] * d, cy + uy * s + out[1] * d) for s, d in ((-w, d0), (w, d0), (w, d1), (-w, d1))]
        what = (f"a small grated vent pit {depth:g} m deep, {2 * w:.2f} m wide (a vent of "
                f"{window_glass_m2(o):.2f} m2)" if vent else
                f"an open concrete light well {DEFAULTS['light_well_depth']} m deep, {2 * w:.2f} m wide")
        wells.append({"opening_id": o["id"], "level_id": lv["id"], "polygon": geom2d.ccw(poly),
                      "floor_z": bottom - DEFAULTS["light_well_below_sill"], "top_z": gz, "outward": list(out),
                      "source": "assumed", "sill_z": bottom, **({"vent_pit": True, "grate": True} if vent else {}),
                      "reason": f"window sill {bottom:.2f} m, ground outside {gz:.2f} m: {what} (no light well drawn)"
                                + (f"; no sunken court: {refused}" if refused else "") + f"{at_grade}"})
    return merge_courts(wells), warnings


GROUND_FLOOR_TOL_M = 0.05       # a storey whose floor lies this far under the ground floor's is "under the ground floor" (``under_ground_floor``)


def under_ground_floor(lv: dict, ground_floor_z: float) -> bool:
    """Whether storey ``lv`` lies under the ground floor (its floor under ``ground_floor_z`` by more than ``GROUND_FLOOR_TOL_M``): the one test of
    ``raise_sills_to_ground`` (a basement window at grade is left to the light well, lesson UL158) and of ``light_wells`` (the kerb note and no
    well only above it), which must agree or a window gets neither a raise nor a well."""
    return float(lv["elevation"]) < float(ground_floor_z) - GROUND_FLOOR_TOL_M


def _ground_floor_z(building: dict, levels: Sequence[dict]) -> float:
    """The elevation of the ground floor (``levels.rules.ground_floor_of``, the one rule: the street storey the levels model decided, else the level
    of order 0, else the lowest at or above -0.5 m)."""
    from wenart.levels.rules import ground_floor_of
    return float((ground_floor_of(levels, building.get("level_inference")) or {"elevation": 0.0})["elevation"])


def _drawn_wells(building: dict) -> dict:
    """The drawn light wells by window id (the pipeline's own copy of the rule, ``source`` assumed or inferred, is none)."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    return {w.get("opening_id"): w for w in ((site.get("ground") or {}).get("light_wells") or [])
            if isinstance(w, dict) and w.get("opening_id") and w.get("source", "drawn") == "drawn"}


def raise_sills_to_ground(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
                          outlines: Optional[dict] = None) -> list[dict]:
    """Round S10 (14 Dec 2026, review M5 and pass 2 P2-2): a window on an outer wall whose sill lies under the graded ground outside by more than
    ``window_ground_tol_m`` and by less than ``LIGHT_WELL_MIN_BELOW`` (a light well is built past that) is a window at a kerb or a regraded ground:
    its sill is the ground (the higher of the floor and the ground), its head stays where it was (the window gets lower, never taller), unless that
    leaves it under ``window_ground_min_height_m`` (a vent keeps the light well's rule). Deeper ones stay with ``light_wells``; so does a window with
    a drawn light well, and a window of a storey under the ground floor (lesson UL158: a basement window at grade keeps its paved light well), except a
    shopfront pane, which runs from the floor and never has a well. In place, before the light wells of ``site_plan`` (the build's own ground, graded);
    one record per window changed (``sill_raised`` on the window, ``level_inference.sills_raised``, and ``adjusted_by_ai`` by code, ``drawn_sill_height``
    and ``drawn_height`` kept); pure otherwise."""
    from wenart.blender import complete as C
    from wenart.blender.shell import opening_centre_on_wall, opening_vertical
    from wenart.drawn import keep_drawn
    from wenart.ingest import rule_guards as RG

    if not RG.active("s10_sill_ground", building):     # the key by its name: test_rule_guards lists the asked keys
        return []
    cp = C.params()
    tol, min_h = float(cp["window_ground_tol_m"]), float(cp["window_ground_min_height_m"])
    walls = {w["id"]: w for w in building.get("walls") or []}
    drawn = _drawn_wells(building)
    ground_floor_z = _ground_floor_z(building, levels)
    out = []
    for o in building.get("openings") or []:
        if o.get("type") != "window" or o["id"] in drawn:
            continue
        lv = next((x for x in levels if x["id"] == o.get("level_id")), None)
        wall = walls.get(o.get("wall_id"))
        if lv is None or wall is None:
            continue
        if not o.get("shopfront") and under_ground_floor(lv, ground_floor_z):
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        side = outward_side(wall, (outlines or {}).get(lv["id"]) or outline, (cx, cy))
        if side is None:
            continue
        half_t = float(wall["thickness"]) / 2.0
        gz = ground_z(terrain, cx + side[0] * (half_t + 0.3), cy + side[1] * (half_t + 0.3))
        above = any(float(x["elevation"]) > float(lv["elevation"]) for x in levels)
        bottom, top, _ = opening_vertical(o, lv, above)
        if not (tol < gz - bottom < LIGHT_WELL_MIN_BELOW) or top - gz < min_h:
            continue
        sill, height = round(gz - float(lv["elevation"]), 3), round(top - gz, 3)
        what = "its shopfront pane" if o.get("shopfront") else "the window"
        reason = (f"{o['id']}: the ground outside its wall lies at {gz:.2f} m, {gz - bottom:.2f} m over {what}'s sill ({bottom:.2f} m; under "
                  f"{LIGHT_WELL_MIN_BELOW:g} m is a kerb or regraded ground, no light well): the sill is the ground (the higher of the floor and the "
                  f"ground), the head stays at {top:.2f} m")
        rec = {"opening_id": o["id"], "level_id": lv["id"], "sill_was_m": round(bottom - float(lv["elevation"]), 3), "sill_m": sill,
               "height_was_m": o.get("height"), "height_m": height, "ground_z": round(gz, 3), "reason": reason}
        keep_drawn(o, "sill_height")
        keep_drawn(o, "height")
        o["sill_height"], o["height"] = sill, height
        change = {"sill_height": [rec["sill_was_m"], sill], "height": [rec["height_was_m"], height]}
        if isinstance(o.get("adjusted_by_ai"), dict):
            o["adjusted_by_ai"].setdefault("changed", {}).update(change)
            o["adjusted_by_ai"]["reason"] = f"{o['adjusted_by_ai'].get('reason') or ''}; {reason}".lstrip("; ")
        else:
            o["adjusted_by_ai"] = {"by": "code", "rule": RULE_SILL, "reason": reason, "changed": change}
        o["sill_raised"] = rec
        out.append(rec)
    if out:
        building.setdefault("level_inference", {}).setdefault("sills_raised", []).extend(out)
    return out


RULE_SILL = "s10_sill_ground"       # the switch of ``raise_sills_to_ground`` (``rule_guards.RULES``)
LIGHT_WELL_MIN_BELOW = 0.45     # 26 Nov 2026 (R25): the ground this much over a sill makes a light well (less: a kerb)
VENT_MAX_M2 = 0.36              # ... a window of this much glass or less is a vent: a small grated pit, never a court
VENT_PIT = {"depth": 0.5, "side": 0.1}
COURT_MIN_GLASS_M2 = 0.6        # a sunken court only for a main window of this much glass or more ...
COURT_ROOMS = ("bedroom", "living", "dining", "kitchen", "office", "study")     # ... of a habitable room ...
COURT_DOOR_GAP_M = 1.5          # ... never this close to an entrance or exit door
COURT_DOOR_RISE_M = 1.2         # (an outside door within this of the ground outside is an entrance or exit)
UNCLEAR_GAP_TYPES = ("unclassified gap content",)


def window_glass_m2(o: dict) -> float:
    """A window's glass (m2): its width times its height (pure)."""
    return float(o.get("width") or 0.0) * float(o.get("height") if o.get("height") is not None else 1.2)


def _room_behind(building: dict, level_id, centre, out, half_t: float) -> Optional[dict]:
    p = (centre[0] - out[0] * (half_t + 0.25), centre[1] - out[1] * (half_t + 0.25))
    return next((r for r in building.get("rooms") or [] if isinstance(r, dict) and r.get("level_id") == level_id
                 and len(r.get("polygon") or []) >= 3 and G.point_in_polygon(p, r["polygon"])), None)


def court_refused(building: dict, levels: Sequence[dict], o: dict, lv: dict, centre, out, half_t: float, polygon,
                  terrain: dict, outline, outlines: Optional[dict], asked: bool = False) -> Optional[str]:
    """Why a sunken front court is not made in front of window ``o`` (pure; 26 Nov 2026, audit rule R25, real17: three
    3 m courts with 0.9 m parapets dug for two 0.5 x 0.5 m WC and store vents and a 0.28 m unclassified gap, beside the
    entrance and both exit doors, where the elevation draws plain ground), or None. A court is made only for a main
    window of a habitable room (``COURT_ROOMS``) with no daylight from a window over the ground and with
    ``COURT_MIN_GLASS_M2`` or more glass (the room's windows under the ground are its main windows together); never
    for a vent (``VENT_MAX_M2``), an unclassified gap, a WC or a store; never within ``COURT_DOOR_GAP_M`` of an
    entrance or exit door (an outside door whose bottom lies within ``COURT_DOOR_RISE_M`` of the ground). With ``asked`` (the brief's ``front_court: yes``) only the vent and the unclassified gap are
    refused. (The elevation's ground line is not tested: the side ground levels a reading stores come from section and
    elevation ground lines alike and say nothing of a pit drawn there.)"""
    from wenart.blender.shell import opening_centre_on_wall, opening_vertical

    glass = window_glass_m2(o)
    if str(o.get("type_raw") or "") in UNCLEAR_GAP_TYPES or o.get("drawn_type") == "opening":
        return f"{o['id']} is an unclassified gap of the drawing, no main window"
    if glass <= VENT_MAX_M2 + 1e-9:
        return f"{o['id']} is a vent ({glass:.2f} m2 of glass, {VENT_MAX_M2:g} m2 or less)"
    if asked:
        return None             # the brief asks for courts (site_options.front_court: yes): every window but a vent
    if glass < COURT_MIN_GLASS_M2 - 1e-9:
        return f"{o['id']} has only {glass:.2f} m2 of glass (a court serves a main window of {COURT_MIN_GLASS_M2:g} m2)"
    room = _room_behind(building, lv["id"], centre, out, half_t)
    rtype = str((room or {}).get("room_type") or "").lower()
    if rtype not in COURT_ROOMS:
        return f"it lights {(room or {}).get('id') or 'no room'} ({rtype or 'untyped'}), no habitable room"
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") == lv["id"]}
    others = []
    for p in building.get("openings") or []:
        wall = walls.get(p.get("wall_id"))
        if p is o or p.get("type") != "window" or wall is None:
            continue
        pc = opening_centre_on_wall(p, wall)[:2]
        pout = outward_side(wall, (outlines or {}).get(lv["id"]) or outline, pc)
        if pout is None:
            continue
        r = _room_behind(building, lv["id"], pc, pout, float(wall["thickness"]) / 2.0)
        if r is None or r.get("id") != room.get("id"):
            continue
        pb = opening_vertical(p, lv, any(float(x["elevation"]) > float(lv["elevation"]) for x in levels))[0]
        pg = ground_z(terrain, pc[0] + pout[0] * (float(wall["thickness"]) / 2.0 + 0.3),
                      pc[1] + pout[1] * (float(wall["thickness"]) / 2.0 + 0.3))
        others.append((p, pb >= pg + LIGHT_WELL_CLEARANCE))
    if any(lit for _p, lit in others):
        return f"{room['id']} has daylight from another window over the ground"
    # (the room's windows under the ground are its main windows together: each of 0.6 m2 or more gets its court, and
    # merge_courts makes one court of those side by side)
    # an entrance or exit door: an outside door of any level whose bottom lies within COURT_DOOR_RISE_M of the ground
    # outside it (a door at grade or a few steps up; never an upper floor's balcony door over the court)
    for rec in outer_openings(building, levels, outline, outlines, kinds=("door",)):
        d = rec["opening"]
        dc, dout = rec["centre"], rec["outward"]
        dg = ground_z(terrain, dc[0] + dout[0] * (rec["half_t"] + 0.3), dc[1] + dout[1] * (rec["half_t"] + 0.3))
        if abs(float(rec["bottom"]) - dg) > COURT_DOOR_RISE_M:
            continue
        gap = _point_polygon_gap(dc, polygon)
        if gap < COURT_DOOR_GAP_M - 1e-9:
            return f"it lies {max(gap, 0.0):.2f} m from the entrance or exit door {d['id']} (under {COURT_DOOR_GAP_M:g} m)"
    return None


def _point_polygon_gap(p, polygon) -> float:
    """The distance from point ``p`` to ``polygon`` (0 inside; pure)."""
    if G.point_in_polygon(p, polygon):
        return 0.0
    n = len(polygon)
    return min(G.point_segment_distance(p, polygon[i], polygon[(i + 1) % n]) for i in range(n))


# 30 Oct 2026 (lesson UL142, user on real04: "This white section needs to go all the way": the light well of
# win_L-1_002 paved the foot of the right half of the long glazed basement facade, the lawn ran up to the glass of
# win_L-1_001 beside it): the paved strip at the foot of a glazed facade runs the whole glazing run.
APRON = {"run_gap_m": 1.5, "piece_m": 0.25, "min_m": 0.3,
         # 30 Oct 2026 (lesson UL158, user on real04: "the same as old one but reaching all the way to the other
         # pool"): the strip runs on along its facade to the next paved floor (a terrace, a pool deck) at most this
         # far past the glazing run's end, within the facade's own walls, and meets its edge (no sliver of lawn)
         "link_m": 6.0, "step_m": 0.01}


def _glazing(building: dict, levels: Sequence[dict], outline: Sequence[Sequence[float]],
             outlines: Optional[dict]) -> list[dict]:
    """The windows and doors on the outer walls (pure): ``{"id", "level_id", "out", "u", "line", "s0", "s1",
    "half_t"}`` (``line``: the wall centre line along ``out``; ``s0``-``s1``: the opening's span along ``u``)."""
    from wenart.blender.shell import opening_centre_on_wall

    ids = {lv["id"] for lv in levels}
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") in ids}
    out = []
    for o in building.get("openings") or []:
        wall = walls.get(o.get("wall_id"))
        if wall is None or o.get("type") not in ("window", "door") or not o.get("width"):
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        d = outward_side(wall, (outlines or {}).get(o.get("level_id")) or outline, (cx, cy))
        if d is None:
            continue
        u = (-d[1], d[0])
        s = cx * u[0] + cy * u[1]
        half = float(o["width"]) / 2.0
        out.append({"id": o["id"], "level_id": o.get("level_id"), "out": (float(d[0]), float(d[1])), "u": u,
                    "line": cx * d[0] + cy * d[1], "s0": s - half, "s1": s + half,
                    "half_t": float(wall["thickness"]) / 2.0})
    return out


def facade_aprons(building: dict, levels: Sequence[dict], outline: Sequence[Sequence[float]],
                  outlines: Optional[dict], wells: Sequence[dict], platforms_: Sequence[dict] = ()
                  ) -> tuple[list[dict], list[dict]]:
    """``(aprons, runs)`` (pure; lesson UL142): every light well at the foot of a glazed facade runs on as a paved
    apron (the well's depth, draped on the ground) along the rest of its glazing run, the windows and doors of the same
    level on the same wall line whose spans lie within ``APRON["run_gap_m"]`` of each other, from the run's first to
    its last opening (``light_well_side`` past each end), never over a platform (its floor is the edge there) or
    another well. ``runs``: ``[{"well", "run_ids", "covered_ids"}]`` (the review's G12)."""
    glaz = _glazing(building, levels, outline, outlines)
    by_id = {g["id"]: g for g in glaz}
    depth, side = DEFAULTS["light_well_depth"], DEFAULTS["light_well_side"]
    pfs = [pf for pf in ground_platforms(platforms_) if len(pf.get("polygon") or []) >= 3 and not pf.get("elevated")]
    aprons, runs = [], []
    done = set()
    for w in wells:
        if w.get("kind") == "front_court" or w.get("opening_id") not in by_id:
            continue
        me = by_id[w["opening_id"]]
        same = sorted((g for g in glaz if g["level_id"] == me["level_id"] and abs(g["line"] - me["line"]) < 0.05
                       and g["out"][0] * me["out"][0] + g["out"][1] * me["out"][1] > 0.999), key=lambda g: g["s0"])
        k = next(i for i, g in enumerate(same) if g["id"] == me["id"])
        lo, hi = k, k
        while lo > 0 and same[lo]["s0"] - same[lo - 1]["s1"] <= APRON["run_gap_m"]:
            lo -= 1
        while hi < len(same) - 1 and same[hi + 1]["s0"] - same[hi]["s1"] <= APRON["run_gap_m"]:
            hi += 1
        run = same[lo:hi + 1]
        key = tuple(g["id"] for g in run)
        if key in done:
            continue
        done.add(key)
        u, d = me["u"], me["out"]
        # the spans the wells of this line already pave
        paved = []
        for x in wells:
            ps = [p[0] * u[0] + p[1] * u[1] for p in x.get("polygon") or []]
            dn = [p[0] * d[0] + p[1] * d[1] for p in x.get("polygon") or []]
            if ps and abs(min(dn) - (me["line"] + me["half_t"])) < 0.1:
                paved.append((min(ps), max(ps)))
        s_lo, s_hi = min(g["s0"] for g in run) - side, max(g["s1"] for g in run) + side
        # UL158: on to the next paved floor along the facade (within its walls, at most APRON["link_m"])
        mid_d = me["line"] + me["half_t"] + depth / 2.0
        f_lo, f_hi = _facade_extent(building, me, levels)
        s_lo = _link_end(s_lo, -1.0, max(f_lo, s_lo - APRON["link_m"]), u, d, mid_d, pfs)
        s_hi = _link_end(s_hi, 1.0, min(f_hi, s_hi + APRON["link_m"]), u, d, mid_d, pfs)
        n = max(1, int(math.ceil((s_hi - s_lo) / APRON["piece_m"])))
        keep = []
        for j in range(n):
            a, b = s_lo + (s_hi - s_lo) * j / n, s_lo + (s_hi - s_lo) * (j + 1) / n
            m = (a + b) / 2.0
            c = (u[0] * m + d[0] * (me["line"] + me["half_t"] + depth / 2.0),
                 u[1] * m + d[1] * (me["line"] + me["half_t"] + depth / 2.0))
            if any(p0 - 1e-6 <= m <= p1 + 1e-6 for p0, p1 in paved):
                keep.append(None)
                continue
            if any(G.point_in_polygon(c, pf["polygon"]) for pf in pfs):
                keep.append(None)
                continue
            keep.append((a, b))
        spans, cur = [], None
        for piece in keep + [None]:
            if piece is None:
                if cur is not None and cur[1] - cur[0] >= APRON["min_m"]:
                    spans.append(cur)
                cur = None
            else:
                cur = [piece[0], piece[1]] if cur is None else [cur[0], piece[1]]
        for sp in spans:                                  # meet the well's paving exactly (no sliver of lawn)
            for p0, p1 in paved:
                if 0.0 < p0 - sp[1] <= APRON["piece_m"] + 1e-6:
                    sp[1] = p0
                if 0.0 < sp[0] - p1 <= APRON["piece_m"] + 1e-6:
                    sp[0] = p1
            # ... and a platform's edge (UL158: the strip meets the terrace or the pool deck it runs to)
            sp[0] = _platform_edge(sp[0], -1.0, u, d, mid_d, pfs)
            sp[1] = _platform_edge(sp[1], 1.0, u, d, mid_d, pfs)
        covered = [g["id"] for g in run if g["id"] == w["opening_id"]]
        for s0, s1 in spans:
            d0, d1 = me["line"] + me["half_t"], me["line"] + me["half_t"] + depth
            poly = geom2d.ccw([(u[0] * s + d[0] * dd, u[1] * s + d[1] * dd) for s, dd in ((s0, d0), (s1, d0), (s1, d1),
                                                                                           (s0, d1))])
            ids = [g["id"] for g in run if g["s1"] > s0 and g["s0"] < s1]
            covered += ids
            aprons.append({"id": f"apron_{me['level_id']}_{len(aprons) + 1}", "kind": "apron", "opening_ids": ids,
                           "run_ids": list(key), "level_id": me["level_id"], "polygon": poly, "outward": list(d),
                           "well": w["opening_id"], "source": "inferred", "inferred": True,
                           "reason": f"the paved strip at the foot of the glazed facade runs its whole glazing run "
                                     f"({', '.join(key)}): {s1 - s0:.2f} m on from the light well of "
                                     f"{w['opening_id']}, {depth:.1f} m deep, on the ground (lesson UL142; inferred)"})
        # an opening of the run under a platform or another well is covered by that floor
        for g in run:
            mid = (g["s0"] + g["s1"]) / 2.0
            if any(p0 <= mid <= p1 for p0, p1 in paved):
                covered.append(g["id"])
            c = (u[0] * mid + d[0] * (me["line"] + me["half_t"] + depth / 2.0),
                 u[1] * mid + d[1] * (me["line"] + me["half_t"] + depth / 2.0))
            if any(G.point_in_polygon(c, pf["polygon"]) for pf in pfs):
                covered.append(g["id"])
        runs.append({"well": w["opening_id"], "run_ids": list(key), "covered_ids": sorted(set(covered))})
    return aprons, runs


def _on_platform(s: float, u, d, mid_d: float, pfs: Sequence[dict]) -> bool:
    c = (u[0] * s + d[0] * mid_d, u[1] * s + d[1] * mid_d)
    return any(G.point_in_polygon(c, pf["polygon"]) for pf in pfs)


def _link_end(s: float, sign: float, limit: float, u, d, mid_d: float, pfs: Sequence[dict]) -> float:
    """The strip's end ``s`` moved along the facade (``sign``) to the first paved platform it meets before ``limit``
    (pure; lesson UL158), else ``s`` unchanged."""
    k, n = 1, int(abs(limit - s) / APRON["step_m"]) if (limit - s) * sign > 0 else 0
    while k <= n:
        t = s + sign * k * APRON["step_m"]
        if _on_platform(t, u, d, mid_d, pfs):
            return t
        k += 1
    return s


def _platform_edge(s: float, sign: float, u, d, mid_d: float, pfs: Sequence[dict]) -> float:
    """A span end ``s`` moved on (``sign``) to the edge of a platform that starts within one apron piece (pure)."""
    k, n = 1, int(APRON["piece_m"] / APRON["step_m"]) + 1
    if _on_platform(s, u, d, mid_d, pfs):
        return s
    while k <= n:
        t = s + sign * k * APRON["step_m"]
        if _on_platform(t, u, d, mid_d, pfs):
            return t
        k += 1
    return s


def _facade_extent(building: dict, me: dict, levels: Sequence[dict]) -> tuple[float, float]:
    """``(s_min, s_max)`` along ``me["u"]`` of the level's walls on the opening's facade line (collinear, same
    outward side): the strip never runs past the house's corner (pure)."""
    u, d = me["u"], me["out"]
    lo, hi = me["s0"], me["s1"]
    for w in building.get("walls") or []:
        if w.get("level_id") != me["level_id"] or not w.get("start") or not w.get("end"):
            continue
        a, b = w["start"], w["end"]
        la, lb = a[0] * d[0] + a[1] * d[1], b[0] * d[0] + b[1] * d[1]
        if abs(la - me["line"]) < 0.05 and abs(lb - me["line"]) < 0.05:
            sa, sb = a[0] * u[0] + a[1] * u[1], b[0] * u[0] + b[1] * u[1]
            lo, hi = min(lo, sa, sb), max(hi, sa, sb)
    half = me["half_t"]
    return lo - half, hi + half


# 30 Nov 2026 (round 5c-A, A4, lesson UL577; the coordinator's real15 finding of 27 Nov: the scene had 13 platforms, the
# building JSON 19, and the six planned ones the scene left out were recorded nowhere): the build plans the site's
# platforms again (``platforms`` on the build's terrain: the doors' sides, the copies, the inferred forecourt), so its
# list may differ from the building JSON's ``site.platforms`` (the pipeline_final hook). Every planned platform is built
# (its id among the build's) or listed as skipped with its reason (the site's ``not_built``, which the scene manifest
# carries and Argus reads); every platform the build adds is listed too, and a kept one whose level moved.
PLATFORM_CHECK_RULE = "site.platform_check"
PLATFORM_Z_TOL_M = 0.05            # a kept platform whose level moved more than this is listed as changed


def platform_check(planned: Sequence[dict], built: Sequence[dict], keep_out: Sequence = ()) -> dict:
    """``{"rule", "planned", "built", "kept", "skipped": [{"id", "kind", "platform_kind", "reason"}], "added": [{"id",
    "platform_kind", "reason"}], "changed": [{"id", "z_planned", "z_built"}]}`` (pure; the section comment above):
    ``planned`` the building JSON's ``site.platforms``, ``built`` the build's own (``site_plan``), ``keep_out`` the
    building's ground outline and the copies' footprints. The reason of a skipped platform says what the build did
    instead: a stepped band its parent no longer needs on the build's ground (or whose parent is not built), a
    platform inside the building, a site area the build planned under other ids, else the build's own plan."""
    planned = [p for p in planned or () if isinstance(p, dict) and p.get("id") is not None]
    built = [p for p in built or () if isinstance(p, dict) and p.get("id") is not None]
    by_id = {str(p["id"]): p for p in built}
    planned_ids = {str(p["id"]) for p in planned}
    keep = [geom2d.ccw(k) for k in keep_out or () if len(k or []) >= 3]
    skipped, kept, changed = [], [], []
    for p in planned:
        pid = str(p["id"])
        if pid in by_id:
            kept.append(pid)
            zb, zp = by_id[pid].get("z"), p.get("z")
            if isinstance(zb, (int, float)) and isinstance(zp, (int, float)) and abs(zb - zp) > PLATFORM_Z_TOL_M:
                changed.append({"id": pid, "z_planned": round(float(zp), 3), "z_built": round(float(zb), 3)})
            continue
        poly = [q[:2] for q in p.get("polygon") or [] if isinstance(q, (list, tuple)) and len(q) >= 2]
        parent = p.get("parent")
        if parent:
            bands = sorted(q for q, b in by_id.items() if str(b.get("parent") or "") == str(parent))
            if str(parent) in by_id:
                why = (f"a stepped band of {parent} (level {p.get('z')}): on the build's ground {parent} is stepped "
                       + (f"by {', '.join(bands)}" if bands else "by no band") + ", so this band is not needed")
            else:
                why = f"a stepped band of {parent}, which the build does not make: no band without its platform"
        elif len(poly) >= 3 and any(G.point_in_polygon(G.polygon_centroid(poly), k) for k in keep):
            why = "it lies inside the building's ground outline or a copy's footprint (no platform there)"
        else:
            same = sorted(q for q, b in by_id.items() if p.get("area_id") and b.get("area_id") == p.get("area_id")
                          and q not in planned_ids)
            why = (f"its site area {p.get('area_id')} is planned by the build as {', '.join(same)}" if same else
                   "the build's site plan (its terrain with the doors' sides, the copies and the inferred site) makes "
                   "no platform there")
        skipped.append({"id": pid, "kind": "platform", "platform_kind": p.get("kind"),
                        "reason": f"planned platform {pid} not built: {why} ({PLATFORM_CHECK_RULE})"})
    added = [{"id": str(b["id"]), "platform_kind": b.get("kind"),
              "reason": str(b.get("reason") or "planned by the build's site plan")}
             for b in built if str(b["id"]) not in planned_ids]
    return {"rule": PLATFORM_CHECK_RULE, "planned": len(planned), "built": len(built), "kept": kept,
            "skipped": skipped, "added": added, "changed": changed}


def wells_on_platforms(wells: Sequence[dict], pfs: Sequence[dict]) -> tuple[list[dict], list[dict]]:
    """``(wells, dropped)``: the light wells and front courts the site's flat platforms leave (pure; 24 Oct 2026,
    real04: a 1 m concrete well stood 0.75 m above the pool terrace beside the basement window, made against the
    sloped ground the terrace replaces). An assumed or inferred well whose middle lies on a flat platform is dropped
    when the platform's level is at least ``LIGHT_WELL_CLEARANCE`` under the window sill (the terrace lights the
    window), else it opens at the platform's level (``top_z``); a drawn well stays as drawn.

    26 Nov 2026 (audit rule R25, real17: the L1 balcony os_L1_balkon_1, 3.30 m up, raised the well of the shop window
    under it to a 3.5 m concrete box): only a platform on the ground counts (the window's level's or the garden's),
    never an ``elevated`` one (an upper floor's balcony or terrace slab)."""
    flat = [pf for pf in ground_platforms(pfs) if not pf.get("sloped") and isinstance(pf.get("z"), (int, float))
            and len(pf.get("polygon") or []) >= 3 and not pf.get("elevated")]
    kept, dropped = [], []
    for w in wells:
        poly = w.get("polygon") or []
        if w.get("source") == "drawn" or not poly or w.get("sill_z") is None:
            kept.append(w)
            continue
        c = (sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly))
        pf = next((pf for pf in flat if G.point_in_polygon(c, pf["polygon"])
                   and not any(G.point_in_polygon(c, h) for h in pf.get("holes") or [])), None)
        if pf is None:
            kept.append(w)
        elif float(w["sill_z"]) >= float(pf["z"]) + LIGHT_WELL_CLEARANCE:
            dropped.append(dict(w, dropped_reason=f"the {pf.get('kind') or 'platform'} {pf['id']} at "
                                                  f"{float(pf['z']):.2f} m lies under the sill {float(w['sill_z']):.2f} m: "
                                                  f"no light well"))
        else:
            kept.append(dict(w, top_z=float(pf["z"]), platform_id=pf["id"]))
    return kept, dropped


# Milestone 11 (docs/milestone11.md §1.1 E9, decision D6): a sunken front court in front of a deep basement window.
COURT = {"min_below": 1.0, "depth": 3.0, "side": 0.6, "floor_below": 0.05, "parapet": 0.9, "merge_gap": 1.0,
         # 30 Oct 2026 (lesson UL158, real04: brief yes made a 3 m court with 0.9 m white parapets in front of the
         # basement glazing whose sill lay 3 cm under the lawn): yes courts only a window this far under the ground
         "yes_min_below": 0.45}


def court_for(opening: dict, level: dict, centre, out, half_t: float, gz: float, below: float, mode: str) -> dict:
    """The inferred front court of one basement window (pure): ``COURT["depth"]`` out from the wall face,
    ``COURT["side"]`` wider than the window on each side, its paved floor ``COURT["floor_below"]`` under the
    basement floor, its retaining walls up to a ``COURT["parapet"]`` parapet above the ground (a drop of over
    1 m needs a guard)."""
    cx, cy = centre
    ux, uy = (-out[1], out[0])
    w = float(opening["width"]) / 2.0 + COURT["side"]
    d0, d1 = half_t, half_t + COURT["depth"]
    poly = [(cx + ux * s + out[0] * d, cy + uy * s + out[1] * d) for s, d in ((-w, d0), (w, d0), (w, d1), (-w, d1))]
    floor_z = float(level["elevation"]) - COURT["floor_below"]
    why = (f"window sill {below:.2f} m below the ground outside (> {COURT['min_below']:g} m)" if mode == "auto"
           else "brief site_options.front_court: yes")
    return {"opening_id": opening["id"], "opening_ids": [opening["id"]], "level_id": level["id"],
            "polygon": geom2d.ccw(poly), "floor_z": floor_z, "top_z": gz, "outward": list(out), "source": "inferred",
            "kind": "front_court", "inferred": True, "curb": COURT["parapet"],
            "reason": f"{why}: an inferred sunken front court {COURT['depth']:g} m deep, {2 * w:.2f} m wide, its floor "
                      f"at the basement floor, a {COURT['parapet']:g} m parapet (decision D6; no court drawn)"}


def merge_courts(wells: list[dict]) -> list[dict]:
    """Front courts on the same facade line whose spans overlap or lie within ``COURT["merge_gap"]`` become one
    court (pure; the other wells unchanged)."""
    courts = [w for w in wells if w.get("kind") == "front_court"]
    if len(courts) < 2:
        return wells
    rest = [w for w in wells if w.get("kind") != "front_court"]
    groups: list[dict] = []
    for c in courts:
        ox, oy = c["outward"]
        ux, uy = -oy, ox
        span = [p[0] * ux + p[1] * uy for p in c["polygon"]]
        depth = [p[0] * ox + p[1] * oy for p in c["polygon"]]
        rec = {"court": c, "u": (ux, uy), "s": (min(span), max(span)), "d": (min(depth), max(depth))}
        for g in groups:
            if g["court"]["outward"] == c["outward"] and abs(g["d"][0] - rec["d"][0]) < 0.05 \
                    and rec["s"][0] <= g["s"][1] + COURT["merge_gap"] and g["s"][0] <= rec["s"][1] + COURT["merge_gap"]:
                g["s"] = (min(g["s"][0], rec["s"][0]), max(g["s"][1], rec["s"][1]))
                g["d"] = (g["d"][0], max(g["d"][1], rec["d"][1]))
                g["court"] = dict(g["court"], opening_ids=g["court"]["opening_ids"] + c["opening_ids"],
                                  floor_z=min(g["court"]["floor_z"], c["floor_z"]), top_z=max(g["court"]["top_z"], c["top_z"]))
                break
        else:
            groups.append(rec)
    out = list(rest)
    for g in groups:
        (ux, uy), (s0, s1), (d0, d1) = g["u"], g["s"], g["d"]
        ox, oy = g["court"]["outward"]
        poly = [(ux * s + ox * d, uy * s + oy * d) for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))]
        c = dict(g["court"], polygon=geom2d.ccw(poly))
        if len(c["opening_ids"]) > 1:
            c["reason"] += f"; one court for {', '.join(c['opening_ids'])}"
        out.append(c)
    return out


def light_well_faces(well: dict) -> tuple[list, list]:
    """``(verts, faces)`` of a light well: its floor and three walls (``light_well_wall`` thick) from the
    floor to ``light_well_curb`` above the ground; the side against the building stays open."""
    poly = geom2d.ccw(well["polygon"])
    t = DEFAULTS["light_well_wall"]
    z0, z1 = float(well["floor_z"]), float(well["top_z"]) + float(well.get("curb", DEFAULTS["light_well_curb"]))
    parts = [geom2d.polygon_face(poly, z0, facing_up=True)]
    ox, oy = well["outward"]
    nearest = min(x * ox + y * oy for x, y in poly)
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        mid = G.segment_midpoint(p, q)
        nx, ny = G.unit_normal_left(p, q)           # counter-clockwise: into the well
        # The edge on the wall face (parallel to it, nearest the building) is the building wall: no wall.
        if abs(nx * ox + ny * oy) > 0.9 and mid[0] * ox + mid[1] * oy <= nearest + 1e-6:
            continue
        length = G.distance(p, q)
        # A box along the edge, outside the well.
        cx, cy = mid[0] - nx * t / 2.0, mid[1] - ny * t / 2.0
        parts.append(geom2d.box((cx, cy, (z0 + z1) / 2.0), (length + 2 * t, t, z1 - z0),
                                G.segment_angle_deg(p, q)))
    return geom2d.merge(parts)


# --------------------------------------------------------------------------
# Plot walls and trees
# --------------------------------------------------------------------------

def plot_wall_parts(wall: dict, terrain: dict) -> tuple[list, list, dict]:
    """``(verts, faces, info)`` of a plot wall stepping with the ground: segments of at most
    ``PLOT_WALL_STEP_M``, each from 0.1 m under its lowest ground to its highest ground + the height
    (drawn, else ``plot_wall_height`` assumed)."""
    h = _value(wall.get("height"))
    assumed = h is None or (isinstance(wall.get("height"), dict) and wall["height"].get("method") == "assumed")
    h = DEFAULTS["plot_wall_height"] if h is None else h
    t = float(wall.get("thickness") or DEFAULTS["plot_wall_thickness"])
    a, b = wall["start"], wall["end"]
    length = G.distance(a, b)
    k = max(1, int(math.ceil(length / PLOT_WALL_STEP_M)))
    angle = G.segment_angle_deg(a, b)
    steps = []                                   # [t0, t1, z0, z1]; neighbours at the same heights are joined
    for i in range(k):
        p = G.point_along_segment(a, b, i / k)
        q = G.point_along_segment(a, b, (i + 1) / k)
        g = [ground_z(terrain, *p), ground_z(terrain, *q), ground_z(terrain, *G.segment_midpoint(p, q))]
        z0, z1 = round(min(g) - 0.1, 6), round(max(g) + h, 6)
        if steps and steps[-1][2:] == [z0, z1]:
            steps[-1][1] = (i + 1) / k
        else:
            steps.append([i / k, (i + 1) / k, z0, z1])
    parts, zs = [], []
    for j, (t0, t1, z0, z1) in enumerate(steps):
        mid = G.point_along_segment(a, b, (t0 + t1) / 2.0)
        # Steps overlap by the thickness so they leave no slit; every second one is 2 mm thicker so the overlapping
        # faces are never coplanar (no z-fighting stripes in Cycles).
        reach = length * (t1 - t0) + (t if len(steps) > 1 else 0.0)
        parts.append(geom2d.box((mid[0], mid[1], (z0 + z1) / 2.0), (reach, t + 0.002 * (j % 2), z1 - z0), angle))
        zs += [z0, z1]
    verts, faces = geom2d.merge(parts)
    return verts, faces, {"height": h, "height_assumed": assumed, "thickness": t, "segments": k,
                          "steps": len(steps), "z_range": [round(min(zs), 4), round(max(zs), 4)]}


def _sphere(center, rx: float, ry: float, rz: float, segments: int = 10, rings: int = 6) -> tuple[list, list]:
    cx, cy, cz = center
    verts = [(cx, cy, cz - rz)]
    for r in range(1, rings):
        phi = math.pi * r / rings - math.pi / 2.0
        for s in range(segments):
            th = 2.0 * math.pi * s / segments
            verts.append((cx + rx * math.cos(phi) * math.cos(th), cy + ry * math.cos(phi) * math.sin(th),
                          cz + rz * math.sin(phi)))
    verts.append((cx, cy, cz + rz))
    top = len(verts) - 1
    faces = []
    for s in range(segments):
        faces.append([0, 1 + (s + 1) % segments, 1 + s])
    for r in range(rings - 2):
        b0, b1 = 1 + r * segments, 1 + (r + 1) * segments
        for s in range(segments):
            faces.append([b0 + s, b0 + (s + 1) % segments, b1 + (s + 1) % segments, b1 + s])
    last = 1 + (rings - 2) * segments
    for s in range(segments):
        faces.append([last + s, last + (s + 1) % segments, top])
    return verts, faces


def _cylinder(center, radius: float, z0: float, z1: float, segments: int = 8) -> tuple[list, list]:
    cx, cy = center
    ring = [(cx + radius * math.cos(2 * math.pi * s / segments), cy + radius * math.sin(2 * math.pi * s / segments))
            for s in range(segments)]
    return geom2d.prism(ring, z0, z1)


def tree_parts(item: dict, terrain: dict, climate: str = "temperate") -> dict:
    """The low-poly proxy of a tree (site decor ``tree``) or bush (``plant``) on the ground (pure): trunk and crown
    meshes (the exterior camera model's obstacle; the scene's real tree comes from ``wenart.blender.vegetation``),
    the sizes and the species. Crown diameter = the drawn size; the height and the class by ``tree_height`` (a
    crown under 1.5 m radius is a shrub without a trunk); the species the item names (``species``), else the
    climate's inferred one (``species_for``). ``plant``: a bush of the drawn size, ``plant_height`` tall."""
    cx, cy = float(item["center"][0]), float(item["center"][1])
    size = [float(v) for v in (item.get("size") or [1.0, 1.0])[:2]]
    dia = max(0.3, max(size))
    # 1 Nov 2026 (UL248, UL249): a plant standing on something (a planting step, a planter's soil: ``z``) and a planted
    # plant of a set height (``height_m``: the landscape's ground cover, grasses and accent shrubs, wenart.blender.landscape)
    gz = float(item["z"]) if isinstance(item.get("z"), (int, float)) else ground_z(terrain, cx, cy)
    inferred = item.get("species_inferred", not item.get("species"))
    if item.get("kind") == "plant":
        h = float(item["height_m"]) if isinstance(item.get("height_m"), (int, float)) else DEFAULTS["plant_height"]
        crown = _sphere((cx, cy, gz + h / 2.0), size[0] / 2.0, size[1] / 2.0, h / 2.0)
        return {"trunk": None, "crown": crown, "height": h, "diameter": dia, "ground_z": gz, "size_class": "shrub",
                "species": item.get("species") or species_for("shrub", climate), "species_inferred": inferred,
                "crown_z": [round(gz, 3), round(gz + h, 3)],
                "reason": (f"bush of the drawn size, {h} m tall (height assumed)" if item.get("source") != "landscape"
                           else f"{item.get('role') or 'plant'} of the planting, {h} m tall: {item.get('reason')}")}
    h, cls = tree_height(dia / 2.0)
    species = item.get("species") or species_for(cls, climate)
    if cls == "shrub":
        crown = _sphere((cx, cy, gz + h / 2.0), size[0] / 2.0, size[1] / 2.0, h / 2.0)
        return {"trunk": None, "crown": crown, "height": round(h, 3), "diameter": dia, "ground_z": gz,
                "size_class": cls, "species": species, "species_inferred": inferred,
                "crown_z": [round(gz, 3), round(gz + h, 3)],
                "reason": f"shrub: crown {dia:.2f} m as drawn (under a 1.5 m crown radius), {h:.2f} m tall "
                          f"(height by the crown class, assumed); species {species} (inferred)"}
    crown_h = DEFAULTS["crown_share"] * h
    trunk = _cylinder((cx, cy), DEFAULTS["trunk_radius"], gz - 0.05, gz + h - crown_h * 0.6)
    crown = _sphere((cx, cy, gz + h - crown_h / 2.0), size[0] / 2.0, size[1] / 2.0, crown_h / 2.0)
    return {"trunk": trunk, "crown": crown, "height": round(h, 3), "diameter": dia, "ground_z": gz,
            "size_class": cls, "species": species, "species_inferred": inferred,
            "crown_z": [round(gz + h - crown_h, 3), round(gz + h, 3)],
            "reason": f"{cls} tree: crown {dia:.1f} m as drawn, {h:.1f} m tall (height by the crown class, assumed); "
                      f"species {species} ({'drawn' if item.get('species') else 'inferred'})"}


# --------------------------------------------------------------------------
# Milestone 11: the site no drawing gives (docs/milestone11.md §1.1 E11, §7), inferred
# --------------------------------------------------------------------------

INFERRED = {
    "plot_margin": 6.0,          # the plot = the outline's rectangle grown by this when no site plan draws one
    "path_width": 1.2, "entrance_max_rise": 1.5, "step_rise": 0.17, "step_run": 0.30, "landing": 1.2,
    "landing_side": 0.3,
    "hedge_height": 0.6, "hedge_thickness": 0.5, "fence_height": 0.9, "fence_post": 0.08, "fence_rail": 0.04,
    "fence_spacing": 2.0, "gate_gap": 0.4,
    "tree_crown": 3.5, "tree_inset": 2.5, "tree_from_building": 3.5, "tree_from_path": 2.0, "tree_window_reach": 8.0,
    "tree_window_side": 2.0, "tree_spacing": 6.0, "tree_step": 1.0, "front_zone_extra": 2.0,
    "tree_sightline": 1.0, "sightline_m": 40.0, "sightline_deg": 30.0,
}


def outer_openings(building: dict, levels: Sequence[dict], outline: Sequence[Sequence[float]],
                   outlines: Optional[dict] = None, kinds=("door", "window")) -> list[dict]:
    """The doors and windows on the outside of the building (pure): ``[{"opening", "level", "centre": (x, y),
    "outward": (x, y), "axis", "bottom", "top", "half_t"}]``, the outward side judged on the opening's own level
    outline."""
    from wenart.blender.shell import opening_centre_on_wall, opening_vertical

    ids = {lv["id"]: lv for lv in levels}
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") in ids}
    out = []
    for o in building.get("openings") or []:
        lv = ids.get(o.get("level_id"))
        wall = walls.get(o.get("wall_id"))
        if lv is None or wall is None or o.get("type") not in kinds:
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        side = outward_side(wall, (outlines or {}).get(lv["id"]) or outline, (cx, cy))
        if side is None:
            continue
        above = any(float(x["elevation"]) > float(lv["elevation"]) for x in levels)
        bottom, top, _ = opening_vertical(o, lv, above)
        out.append({"opening": o, "level": lv, "centre": (cx, cy), "outward": side, "axis": nearest_axis(side),
                    "bottom": bottom, "top": top, "half_t": float(wall["thickness"]) / 2.0})
    return out


LANDING_FLOOR_TOL_M = 0.25      # 26 Nov 2026 (R10): an outdoor space or platform this close to a door's floor lands it


def ground_platforms(pfs: Sequence[dict]) -> list[dict]:
    """The platforms that are a surface (pure; round S7, 13 Dec 2026): never a ``roof_only`` one (a canopy, the roof surface of
    a space labelled as not walkable), which has no floor to land on, arrive at, stand plants on or stand a hedge on."""
    return [pf for pf in pfs or () if isinstance(pf, dict) and not pf.get("roof_only")]


def landing_at(building: dict, level_id, probe, floor_z: float, platforms: Optional[Sequence[dict]] = None,
               tol: float = LANDING_FLOOR_TOL_M) -> Optional[dict]:
    """What an opening of ``level_id`` whose floor is ``floor_z`` steps onto at ``probe`` (pure; 26 Nov 2026, audit
    rule R10: real06's balcony doors d_L1_002 / d_L1_007 got a glass guard across them because the guard test looked
    only for balcony rooms, and the balcony was the outdoor space os_L1_balkon): ``{"kind", "id", "z"}`` or None.

    - an open-air room of the level that is no void (a balcony, a terrace, a loggia room; never a light well or an air
      shaft: ``outdoor.is_open_air`` / ``is_void``);
    - an outdoor space of the site (``site.outdoor_spaces``, os_*) holding the probe whose floor ``z`` lies within
      ``tol`` of ``floor_z`` (a space with no ``z``: one of the same level);
    - a platform (``platforms``, else ``site.platforms``) holding the probe whose ``z`` lies within ``tol``.

    The guard rule (``facade.guard_need``), the architect's outside doors (E1 / O2, ``architect.outer_gaps``) and the
    report's rise table use this one test. A space a full step or more under the door (over ``tol``) is no landing."""
    from wenart.blender import outdoor as OD

    px, py = float(probe[0]), float(probe[1])
    lv = next((x for x in building.get("levels") or [] if isinstance(x, dict) and x.get("id") == level_id), None)
    for r in building.get("rooms") or []:
        if isinstance(r, dict) and r.get("level_id") == level_id and len(r.get("polygon") or []) >= 3 \
                and OD.is_open_air(r) and not OD.is_void(r) and G.point_in_polygon((px, py), r["polygon"]):
            # review of 26 Nov 2026: the room's own floor (its level + floor_offset_m), within ``tol`` like a space
            z = float(lv.get("elevation") or 0.0) + float(r.get("floor_offset_m") or 0.0) if lv is not None else None
            if z is not None and abs(z - float(floor_z)) > tol + 1e-9:
                continue
            return {"kind": str(r.get("room_type") or "open-air room"), "id": r.get("id"),
                    "z": round(z, 3) if z is not None else None}
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    for s in site.get("outdoor_spaces") or []:
        if not isinstance(s, dict) or len(s.get("polygon") or []) < 3 or s.get("roof_only"):
            continue                                       # round S7: a roof only (a canopy, a roof surface) is no landing
        z = s.get("z")
        ok = abs(float(z) - float(floor_z)) <= tol + 1e-9 if isinstance(z, (int, float)) \
            else s.get("level_id") == level_id
        if ok and G.point_in_polygon((px, py), s["polygon"]):
            return {"kind": str(s.get("kind") or "outdoor space"), "id": s.get("id"),
                    "z": float(z) if isinstance(z, (int, float)) else None}
    for p in ground_platforms(platforms if platforms is not None else site.get("platforms")):
        if len(p.get("polygon") or []) < 3 or not isinstance(p.get("z"), (int, float)):
            continue
        if abs(float(p["z"]) - float(floor_z)) <= tol + 1e-9 and G.point_in_polygon((px, py), p["polygon"]):
            return {"kind": str(p.get("kind") or "platform"), "id": p.get("id"), "z": float(p["z"])}
    return None


def facade_openings(building: dict, levels: Sequence[dict], outline: Sequence[Sequence[float]],
                    outlines: Optional[dict] = None) -> dict:
    """The outside doors and windows of the building and of every copy on the plot in site metres (pure; 25 Oct
    2026, real04: the east pool deck took the mean ground under it, -1.40 m, half way between the basement and the
    ground floor; it buried the basement window and a front court was cut into the deck). ``{"openings": [{"id",
    "building", "type", "level_id", "bottom", "top", "probe": (x, y)}], "floors": {building: [(z, level ids)]}}``:
    ``probe`` lies 0.3 m out of the wall face, a copy's openings are the building's moved by its transform and
    raised by its ``dz`` (``copies``)."""
    from wenart.blender import copies as CP

    recs = outer_openings(building, levels, outline, outlines)
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    ref = next((c for c in site.get("buildings") or [] if isinstance(c, dict) and c.get("reference")), {})
    floors_ref: dict[float, list[str]] = {}
    for lv in levels:
        floors_ref.setdefault(round(float(lv["elevation"]), 3), []).append(str(lv["id"]))
    out: dict = {"openings": [], "floors": {}}
    for c in [None] + CP.copies_of(building):
        bid = str((c or ref).get("id") or "building")
        dz = float((c or {}).get("dz") or 0.0)
        out["floors"][bid] = [(round(z + dz, 3), ids) for z, ids in sorted(floors_ref.items())]
        for r in recs:
            (cx, cy), (ox, oy), reach = r["centre"], r["outward"], r["half_t"] + 0.3
            p = (cx + ox * reach, cy + oy * reach)
            out["openings"].append({"id": str(r["opening"]["id"]), "building": bid, "type": r["opening"]["type"],
                                    "level_id": r["level"]["id"], "bottom": round(r["bottom"] + dz, 3),
                                    "top": round(r["top"] + dz, 3),
                                    "probe": CP.move_point(c, p) if c is not None else p})
    return out


def building_facades(building: dict) -> dict:
    """``facade_openings`` of a building JSON on its own (pure): each level's wall outline as the outward test, the
    largest one as the fallback (``building_keep_out``'s outlines)."""
    outlines = {}
    for lv in building.get("levels") or []:
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lv.get("id")]
        if walls:
            outlines[lv["id"]] = geom2d.wall_outline(walls)[0]
    levels = [lv for lv in building.get("levels") or [] if lv.get("elevation") is not None
              and lv.get("ceiling_height") is not None]
    if not outlines or not levels:
        return {"openings": [], "floors": {}}
    largest = max(outlines.values(), key=lambda p: G.polygon_area(p) if len(p) >= 3 else 0.0)
    return facade_openings(building, levels, largest, outlines)


def entrances(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
              outlines: Optional[dict] = None) -> list[dict]:
    """The entrance doors (pure): outside doors whose bottom lies from ``LIGHT_WELL_CLEARANCE`` under to
    ``entrance_max_rise`` over the ground outside (a door higher up opens onto a balcony or a terrace). Each:
    ``{"opening_id", "level_id", "centre", "outward", "axis", "width", "bottom", "ground_z", "rise", "half_t"}``;
    ``rise`` > ``LIGHT_WELL_CLEARANCE`` needs steps.

    Milestone 12: when the pipeline wrote ``site.entrances`` (``wenart.levels.model``), those are the entrances (every
    rise; a door into the air or below the ground is left out, the level checks L2 / L3 report it), each with its
    ``record``."""
    records = record_entrances(building, levels)
    if records is not None:
        return records
    out = []
    for rec in outer_openings(building, levels, outline, outlines, kinds=("door",)):
        cx, cy = rec["centre"]
        ox, oy = rec["outward"]
        gz = ground_z(terrain, cx + ox * (rec["half_t"] + 0.3), cy + oy * (rec["half_t"] + 0.3))
        rise = rec["bottom"] - gz
        if rise < -LIGHT_WELL_CLEARANCE or rise > INFERRED["entrance_max_rise"]:
            continue
        out.append({"opening_id": rec["opening"]["id"], "level_id": rec["level"]["id"], "centre": (cx, cy),
                    "outward": (ox, oy), "axis": rec["axis"], "width": float(rec["opening"]["width"]),
                    "bottom": rec["bottom"], "ground_z": gz, "rise": max(0.0, rise), "half_t": rec["half_t"]})
    return out


def record_entrances(building: dict, levels: Sequence[dict]) -> Optional[list[dict]]:
    """The entrances of ``site.entrances`` (Milestone 12) in the format of ``entrances``, or None when the building
    has none written (the M10/M11 rule applies then). Doors into the air and below the ground are left out, except
    a below-ground door the drawing gives a way down (``reached_by``, ``levels.rules.entrance_eligible``): it stays with
    ``way_down_unbuilt: true``, so the main facade sees it and the steps, paths, forecourt, rails and canopy skip it (13 Dec
    2026, round S5, review 3: the way down is not built yet; merge round M2: the paths never saw it, they come from the built
    entrances)."""
    from wenart.levels.rules import entrance_eligible
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    recs = site.get("entrances")
    if not isinstance(recs, list):
        return None
    ids = {lv["id"] for lv in levels}
    # 28 Oct 2026 (user on real06: "Enterence to the window?": the kitchen's 0.65 m sliding door was read as a window
    # behind the drawn counter after the entrances were written, and its steps, handrails, path and canopy were still
    # built): an entrance is a door of the building as built
    kinds = {o.get("id"): o.get("type") for o in building.get("openings") or [] if isinstance(o, dict)}
    out = []
    for r in recs:
        # 26 Oct 2026: an upper floor's door onto a labelled balcony (``onto``, ``upper_floor``) is no entrance
        if not isinstance(r, dict) or r.get("level_id") not in ids or not entrance_eligible(r) \
                or (r.get("upper_floor") and r.get("onto")):
            continue
        if kinds.get(r.get("door_id"), "door") != "door":
            continue
        if not r.get("centre") or not r.get("outward"):
            continue
        outward = (float(r["outward"][0]), float(r["outward"][1]))
        out.append({"opening_id": r["door_id"], "level_id": r["level_id"],
                    "centre": (float(r["centre"][0]), float(r["centre"][1])), "outward": outward,
                    "axis": nearest_axis(outward), "width": float(r.get("width") or 0.9),
                    "bottom": float(r["threshold_z"]), "ground_z": float(r["ground_z"]),
                    "rise": max(0.0, float(r.get("rise") or 0.0)), "half_t": float(r.get("half_t") or 0.1),
                    "record": r, **({"way_down_unbuilt": True} if r.get("below_ground") else {})})
    return out


def ground_conflict(e: dict, terrain: Optional[dict]) -> Optional[dict]:
    """Whether an entrance that claims to be flush with the ground stands farther than ``INFERRED_STREET["start_mismatch_m"]``
    from the ground the site model has at its face (pure; 13 Dec 2026, review pass 2 of L3, S1): the reading's level of the
    door (its threshold or entrance mark, ``ground_z`` of the ``site.entrances`` record) against the ground marks' terrain.
    ``{"opening_id", "door_z", "terrain_z", "gap", "reason"}`` or None. A door with a rise (steps, a ramp) bridges its own
    height and is not measured here; a record entrance only (the other doors' ground is the terrain there)."""
    if not terrain or not e.get("record") or float(e.get("rise") or 0.0) > INFERRED["entrance_max_rise"] + 1e-9:
        return None
    cx, cy = e["centre"]
    ox, oy = e["outward"]
    tz = ground_z(terrain, cx + ox * (e["half_t"] + 0.3), cy + oy * (e["half_t"] + 0.3))
    dz = float(e["ground_z"])
    gap = abs(tz - dz)
    if gap <= INFERRED_STREET["start_mismatch_m"] + 1e-9:
        return None
    return {"opening_id": e["opening_id"], "door_z": round(dz, 3), "terrain_z": round(tz, 3), "gap": round(gap, 3),
            "reason": (f"entrance {e['opening_id']}: the reading puts its threshold at {float(e['bottom']):.2f} m (the "
                       f"entrance mark, ground {dz:.2f} m) but the ground marks' terrain stands at {tz:.2f} m at its face "
                       f"({gap:.2f} m apart, more than the {INFERRED_STREET['start_mismatch_m']:g} m a path's steps "
                       f"bridge): a reading conflict, no path, forecourt or street is built to this door (visitor check "
                       f"Q9, entrances; {INFERRED_STREET_RULE}; inferred)")}


def reaches_ground(e: dict, terrain: Optional[dict] = None) -> bool:
    """Whether an entrance door can be walked to from the ground (pure; 13 Dec 2026, looks round L3): its threshold lies at
    most ``INFERRED["entrance_max_rise"]`` over the ground outside, or the entrance has a way down (steps, a ramp, a
    landing or a drive: a ``solution`` other than none). A balcony or terrace door high over the ground with no flight
    does not reach it. With ``terrain`` (review pass 2, S1): not when the reading's level of the door conflicts with the
    terrain at its face (``ground_conflict``)."""
    if ground_conflict(e, terrain) is not None:
        return False
    rec = e.get("record") or {}
    if float(e.get("rise") or 0.0) <= INFERRED["entrance_max_rise"] + 1e-9:
        return True
    return str(rec.get("solution") or "none") not in ("none", "")


def longest_facade_direction(outline: Sequence) -> tuple[tuple[float, float], str]:
    """The outward direction of the outline's longest facade (pure): the oriented rectangle's long sides face along its
    short axis; of the two sides the one nearer the drawing's front (-Y) is taken (on a tie the plus-X one).
    ``(direction, source text)``."""
    v = geom2d.oriented_rectangle(outline)["v"]
    if abs(v[1]) > 1e-9:
        d = v if v[1] < 0 else (-v[0], -v[1])
    else:
        d = v if v[0] >= 0 else (-v[0], -v[1])
    return (round(d[0], 6), round(d[1], 6)), "the longest facade (no entrance door at grade and no outside opening)"


def main_facade(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
                outlines: Optional[dict] = None) -> dict:
    """The main (entrance) facade: the ONE decision the street, the sun and the exterior cameras share (pure;
    docs/milestone11.md §4.1 X6, X7, §7; 13 Dec 2026, looks round L3). In this order: (1) the entrance the reading marks
    ``main`` (``site.entrances``: ``main: true``, its ``main_reason``); (2) the side with the most entrance doors that
    reach the ground (``reaches_ground``: a balcony door high up with no flight is no entrance); (3) the side with the
    most outside openings; (4) the outline's longest facade; (5) the drawing's front (-Y) when there is no outline.
    ``{"axis", "direction", "source", "opening_ids", "decided_by", "reason"}``; the caller logs it in ``assumed``."""
    ents = entrances(building, levels, terrain, outline, outlines) if len(outline) >= 3 else []
    order = ("-y", "+y", "-x", "+x")

    def pick(counts: dict) -> str:
        return max(counts, key=lambda k: (len(counts[k]), -order.index(k)))

    def done(axis: str, ids: list, source: str, by: str, why: str) -> dict:
        rec = {"axis": axis, "direction": AXES[axis], "source": source, "opening_ids": ids, "decided_by": by,
               "reason": why}
        from wenart.schema import contracts as K          # three stages read it: its contract

        K.enforce(K.check_main_facade(rec), "site.main_facade")
        return rec

    conflicts = [c for c in (ground_conflict(e, terrain) for e in ents) if c is not None]
    bad = {c["opening_id"] for c in conflicts}
    # a door the reading puts far from the terrain at its face decides nothing (``ground_conflict``): reported, and the
    # decision falls to the next rule
    marked = [e for e in ents if (e.get("record") or {}).get("main") and e["opening_id"] not in bad]
    cnote = (f"; {', '.join(sorted(bad))} conflict with the terrain at the door and do not count (reading conflict)"
             if bad else "")
    if marked:
        counts: dict[str, list[str]] = {}
        for e in marked:
            counts.setdefault(e["axis"], []).append(e["opening_id"])
        axis = pick(counts)
        e0 = next(e for e in marked if e["axis"] == axis)
        note = (e0.get("record") or {}).get("main_reason") or "marked main by the reading"
        return done(axis, counts[axis], "the reading's main entrance", "reading_main_entrance",
                    f"the reading marks {', '.join(counts[axis])} as the main entrance ({note}): the {axis} facade{cnote}")
    counts = {}
    skipped = []
    for e in ents:
        if reaches_ground(e, terrain):
            counts.setdefault(e["axis"], []).append(e["opening_id"])
        else:
            skipped.append(e["opening_id"])
    if counts:
        axis = pick(counts)
        return done(axis, counts[axis], "entrance doors", "entrance_doors",
                    f"the {axis} facade has the most entrance doors that reach the ground ({len(counts[axis])})"
                    + (f"; {', '.join(skipped)} open high over the ground with no way down, or conflict with the terrain at "
                       f"the door, and do not count" if skipped else ""))
    if len(outline) >= 3:
        for rec in outer_openings(building, levels, outline, outlines):
            counts.setdefault(rec["axis"], []).append(rec["opening"]["id"])
    if counts:
        axis = pick(counts)
        return done(axis, counts[axis], "most outside openings (no entrance door at grade)", "outside_openings",
                    f"no entrance door reaches the ground: the {axis} facade has the most outside openings "
                    f"({len(counts[axis])}){cnote}")
    if len(outline) >= 3:
        d, source = longest_facade_direction(outline)
        axis = nearest_axis(d)
        return done(axis, [], source, "longest_facade", f"no entrance door and no outside opening: {source} ({axis})")
    return done("-y", [], "assumed: the drawing's front (no outside opening)", "drawing_front",
                "no outline: the drawing's front (-y) is assumed")


def inferred_plot(outline: Sequence[Sequence[float]], margin: float = INFERRED["plot_margin"]) -> list:
    """The plot of a project without a site plan: the outline's rectangle grown by ``margin`` (assumed)."""
    return geom2d.ccw(geom2d.rectangle_corners(geom2d.oriented_rectangle(outline), margin))


def ray_exit(p, d, polygon) -> Optional[float]:
    """The distance from ``p`` (inside ``polygon``) along the unit direction ``d`` to the polygon boundary."""
    best = None
    n = len(polygon)
    for i in range(n):
        a, b = polygon[i], polygon[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        rx, ry = a[0] - p[0], a[1] - p[1]
        t = (rx * ey - ry * ex) / den
        s = (rx * d[1] - ry * d[0]) / den
        if t > 1e-9 and -1e-9 <= s <= 1.0 + 1e-9 and (best is None or t < best):
            best = t
    return best


def _rect_along(origin, d, start: float, end: float, half_w: float) -> list:
    ux, uy = -d[1], d[0]
    return geom2d.ccw([(origin[0] + d[0] * t + ux * s, origin[1] + d[1] * t + uy * s)
                       for t, s in ((start, -half_w), (start, half_w), (end, half_w), (end, -half_w))])


# 30 Oct 2026 (lesson UL203, user on real04 run 20261030-112241-full: "also include a step to go into the house"): an
# entrance whose floor is flush with the ground outside gets one step up into the house: its landing one outdoor riser
# (the levels' rule) under the door's floor, a stone threshold at the door, the ground around the landing graded down to
# it and falling away from the door (``fall``). Not when the documents give the level in front of the door (a level
# mark at the landing), for a garage door (cars drive in) or a door onto an outdoor space (the space is its landing);
# an accessible route (the brief's levels.accessible_entrance for the main entrance, a drawn ramp) gets a level
# threshold with a drain instead.
STEP_UP = {"depth_m": 1.2, "nosing_m": 0.05, "threshold_side_m": 0.05, "fall": 0.06, "drain_w": 0.12,
           "drain_t": 0.03, "drain_side_m": 0.1}


def brief_levels(building: dict) -> dict:
    """The brief's ``levels:`` block carried in the building JSON (``project.brief``; pure), {} when none."""
    brief = (building.get("project") or {}).get("brief") if isinstance(building.get("project"), dict) else None
    if not isinstance(brief, dict):
        return {}
    block = brief.get("levels") if "values" not in brief else (brief.get("values") or {}).get("levels")
    if isinstance(block, dict) and "value" in block and isinstance(block.get("value"), dict):
        block = block["value"]
    return dict(block) if isinstance(block, dict) else {}


def entrance_threshold(e: dict, building: dict, rules: Optional[dict] = None) -> Optional[dict]:
    """How a flush entrance meets the ground in front (pure; lesson UL203): ``{"kind": step_up | level | keep,
    "riser", "reason"}``; None for a door with steps (its rise is above the ground). ``keep``: the documents give the
    level there, a garage door, a door onto an outdoor space."""
    from wenart.blender import grading as GR

    if float(e.get("rise") or 0.0) > LIGHT_WELL_CLEARANCE:
        return None
    rules = rules or GR.level_rules()
    rec = e.get("record") or {}
    did = str(e["opening_id"])
    if rec.get("onto"):
        return {"kind": "keep", "riser": 0.0, "reason": f"{did} opens onto {rec['onto']}: the space is its landing"}
    room = next((r for r in building.get("rooms") or [] if r.get("id") == rec.get("room_id")), None)
    opening = next((o for o in building.get("openings") or [] if o.get("id") == did), None) or {}
    from wenart.levels import model as LM

    if LM.is_garage_door(dict(opening, width=opening.get("width") or e.get("width")), room):
        # 12 Nov 2026 (round-2 review, BP4): the levels' one garage-door predicate, whatever the room's type
        return {"kind": "keep", "riser": 0.0, "reason": f"{did} is a garage door: the cars drive in level"}
    face = (e["centre"][0] + e["outward"][0] * e["half_t"], e["centre"][1] + e["outward"][1] * e["half_t"])
    reach = float(rules.get("door_mark_reach", 1.5)) + float(e.get("width") or 0.9) / 2.0
    if rec.get("drawn"):
        return {"kind": "keep", "riser": 0.0, "reason": f"{did}: the documents draw its landing level (kept)"}
    for m in building.get("level_marks") or []:
        if not isinstance(m, dict) or m.get("point") is None or m.get("z") is None:
            continue
        if m.get("level_id") not in (None, e.get("level_id")) or not str(m.get("kind") or "").startswith(
                ("ground", "threshold", "entrance", "landing")):
            continue
        if G.distance(face, m["point"]) <= reach:
            return {"kind": "keep", "riser": 0.0,
                    "reason": f"{did}: the documents give the level in front of the door (level mark {m.get('id')} "
                              f"{m.get('raw') or m['z']}, {G.distance(face, m['point']):.1f} m out): kept as drawn"}
    ramps = {r.get("door_id") for r in (building.get("site") or {}).get("drawn_ramps") or [] if isinstance(r, dict)}
    if rec.get("ramp") or did in ramps or (rec.get("main") and bool(brief_levels(building).get("accessible_entrance"))):
        return {"kind": "level", "riser": 0.0,
                "reason": f"{did}: an accessible entrance: a level threshold with a drain channel at the door and the "
                          f"landing falling away from it (lesson UL203; inferred)"}
    riser = min(float(rules.get("ground_rise", 0.15)), float(rules.get("riser_max_outdoor", 0.15)))
    return {"kind": "step_up", "riser": riser,
            "reason": f"{did} is flush with the ground outside and the documents give no level at its landing: one "
                      f"step of {riser:.2f} m up into the house (the levels' riser), its landing {riser:.2f} m under "
                      f"the floor with a stone threshold at the door, the ground graded down to the landing and "
                      f"falling away from it {STEP_UP['fall'] * 100:.0f} % (lesson UL203; inferred)"}


def threshold_steps(e: dict, face, th: dict) -> dict:
    """The landing of a flush entrance (pure; lesson UL203, ``entrance_threshold``): a step up into the house (the
    landing ``riser`` under the door's floor, a stone threshold from the middle of the wall to ``nosing_m`` past its
    face) or a level threshold (the landing at the floor, a drain channel along the door). The landing is the
    walking level a path from the door starts on (``grading.entrance_landings``)."""
    rec = e.get("record") or {}
    width = float((rec.get("landing") or {}).get("width") or e["width"] + 2 * INFERRED["landing_side"])
    half_w = width / 2.0
    depth = float((rec.get("landing") or {}).get("depth") or STEP_UP["depth_m"])
    o = e["outward"]
    top = float(e["bottom"]) - float(th["riser"])
    out = {"opening_id": e["opening_id"], "blocks": [{"polygon": _rect_along(face, o, 0.0, depth, half_w),
                                                      "z_top": top}],
           "end": depth, "count": 0, "rise": round(float(th["riser"]), 4), "face": face, "risers": 0,
           "solution": "step_up" if th["kind"] == "step_up" else "level_threshold", "reason": th["reason"],
           "thresholds": [], "drains": []}
    if th["kind"] == "step_up":
        out["step_up"] = {"riser": round(float(th["riser"]), 4), "z": round(top, 4), "reason": th["reason"]}
        out["thresholds"].append({"polygon": _rect_along(face, o, -float(e["half_t"]), STEP_UP["nosing_m"],
                                                         e["width"] / 2.0 + STEP_UP["threshold_side_m"]),
                                  "z_top": float(e["bottom"])})
    else:
        out["level_threshold"] = {"z": round(top, 4), "reason": th["reason"]}
        out["drains"].append({"polygon": _rect_along(face, o, 0.0, STEP_UP["drain_w"],
                                                     e["width"] / 2.0 + STEP_UP["drain_side_m"]),
                              "z_top": top + 0.002, "depth": STEP_UP["drain_t"]})
    return out


def entrance_pads(steps: Sequence[dict]) -> list[dict]:
    """The terrain rows of the flush entrances' landings (pure; lesson UL203): the ground in each landing at its level
    and falling away from it at ``STEP_UP["fall"]`` (``grading.grade_z``'s ``pad`` rows)."""
    out = []
    for st in steps:
        info = st.get("step_up") or st.get("level_threshold")
        if not info:
            continue
        for b in st.get("blocks") or []:
            poly = geom2d.ccw([(float(q[0]), float(q[1])) for q in b["polygon"]])
            rise = max(float((st.get("step_up") or {}).get("riser") or 0.15), 0.05)
            out.append({"kind": "pad", "polygon": poly, "box": list(G.bbox(poly)), "z_top": float(b["z_top"]),
                        "slope": STEP_UP["fall"], "width_m": round(rise / STEP_UP["fall"] + 0.5, 3),
                        "fill": False, "finish": "lawn", "platform": f"entrance {st['opening_id']}", "edge": None})
    return out


def entrance_steps(e: dict, keep_out: Sequence = (), building: Sequence = ()) -> dict:
    """The landing and steps in front of an entrance door above the ground (pure; assumed): a landing
    ``landing`` deep at the door's floor, then steps of at most ``step_rise`` and ``step_run`` deep down to the
    ground, as wide as the door + ``landing_side`` on each side. ``{"opening_id", "blocks": [{"polygon",
    "z_top"}], "end": distance from the wall face where the path starts, "count", "rise"}``; no blocks for a door
    at grade. ``keep_out`` (the other doors' approach zones, ``door_approach``) and ``building`` (the outline) are
    where a record's ramp may not run (``record_steps``, 26 Oct 2026). 30 Oct 2026 (lesson UL203): a door at grade
    with a ``threshold`` (``entrance_threshold``) gets its step up into the house or level threshold
    (``threshold_steps``)."""
    face = (e["centre"][0] + e["outward"][0] * e["half_t"], e["centre"][1] + e["outward"][1] * e["half_t"])
    half_w = e["width"] / 2.0 + INFERRED["landing_side"]
    th = e.get("threshold")
    if th and th.get("kind") in ("step_up", "level"):
        return threshold_steps(e, face, th)
    if e.get("record") is not None:
        return record_steps(e, face, keep_out, building)
    if e["rise"] <= LIGHT_WELL_CLEARANCE:
        return {"opening_id": e["opening_id"], "blocks": [], "end": 0.0, "count": 0, "rise": 0.0, "face": face}
    n = max(1, int(math.ceil(e["rise"] / INFERRED["step_rise"] - 1e-9)))
    r = e["rise"] / n
    blocks = [{"polygon": _rect_along(face, e["outward"], 0.0, INFERRED["landing"], half_w), "z_top": e["bottom"]}]
    for i in range(1, n):
        a = INFERRED["landing"] + (i - 1) * INFERRED["step_run"]
        blocks.append({"polygon": _rect_along(face, e["outward"], a, a + INFERRED["step_run"], half_w),
                       "z_top": e["bottom"] - i * r})
    return {"opening_id": e["opening_id"], "blocks": blocks, "end": INFERRED["landing"] + (n - 1) * INFERRED["step_run"],
            "count": n - 1, "rise": round(r, 4), "face": face}


HANDRAIL = {"height": 0.90, "inset": 0.05, "rail": 0.05, "post": 0.05}      # our assumption (flagged in the report)
CHEEK = {"thickness": 0.15, "above": 0.10}


def record_steps(e: dict, face, keep_out: Sequence = (), building: Sequence = ()) -> dict:
    """The landing, flights, intermediate landings, ramp, handrails and cheek walls of a ``site.entrances`` record
    (Milestone 12, pure): ``{"opening_id", "blocks": [{"polygon", "z_top"}], "end", "count", "rise", "face",
    "risers", "intermediate_landings", "ramp": {"polygon", "z_start", "z_end", "s"} | None, "rails": [(p0, p1)],
    "posts": [(p0, p1)], "cheeks": [{"polygon", "z_top"}], "solution"}``. The flight runs straight out from the
    landing (riser and tread of the record, an intermediate landing between flights); a ramp runs along the facade
    from the landing's side, down to the ground; handrails 0.90 m above the walking line on both sides.

    26 Oct 2026 (real06): a ramp never passes in front of another door. ``ramp_options`` lists the places in order
    (along the facade from the landing's +u side, as before; from its -u side; straight out beside the flight, the
    landing widened to reach it); the first whose ramp keeps clear of ``keep_out`` (the other doors' approach zones)
    and of the ``building`` outline is built, its ``placement`` and ``reason`` on the ramp record; when none is
    clear the first is built and ``reason`` says so. With nothing in the way the ramp is the one of before."""
    rec = e["record"]
    o = e["outward"]
    u = (-o[1], o[0])
    st = rec.get("steps") or None
    landing = rec.get("landing") or None
    ramp = rec.get("ramp") or None
    out = {"opening_id": e["opening_id"], "blocks": [], "end": 0.0, "count": 0, "rise": 0.0, "face": face,
           "risers": 0, "intermediate_landings": 0, "ramp": None, "rails": [], "posts": [], "cheeks": [],
           "solution": rec.get("solution") or "none"}
    if rec.get("solution") in (None, "none") or (st is None and ramp is None):
        return out
    top = float((landing or {}).get("z", e["bottom"]))
    ground = float(e["ground_z"])
    depth = float((landing or {}).get("depth", INFERRED["landing"]))
    width = float((landing or {}).get("width", e["width"] + 2 * INFERRED["landing_side"]))
    half_w = width / 2.0

    def at(s: float, d: float, z: float) -> tuple[float, float, float]:
        return (face[0] + u[0] * s + o[0] * d, face[1] + u[1] * s + o[1] * d, z)

    if rec.get("solution") == "drive" and ramp:
        # 12 Nov 2026 (real07, user correction C0045 "a car should be able to enter and exit"): a garage door's drive
        # runs straight out from the door face, centred on it, from the door's floor down to the ground; no landing,
        # no handrails (``levels.rules.drive_for``)
        hw2, length = float(ramp["width"]) / 2.0, float(ramp["length"])
        # 12 Nov 2026 (round-2 review, A2-FC9): a drawn drive keeps its place across the door (``shift`` along ``u``,
        # the outward turned left, as ``levels.model`` measures it)
        sh0 = float(ramp.get("shift") or 0.0)
        # ramp_solid's order: the first and the last corner at the door (z_start), the middle two at the far end
        poly = [at(sh0 + s, dd, 0.0)[:2] for s, dd in ((-hw2, 0.0), (-hw2, length), (hw2, length), (hw2, 0.0))]
        out["ramp"] = {"polygon": poly, "z_start": top, "z_end": ground, "s": [sh0 - hw2, sh0 + hw2], "d": [0.0, length],
                       "length": length, "slope": ramp.get("slope"),
                       "placement": "the drawn ramp (a drive)" if ramp.get("drawn") else
                       "straight out from the door (a drive)", "reason": "", "clear": True, "drive": True}
        # 12 Nov 2026 (round-2 review, CODE-A9 / BP6): the drive's own rise and reason (no landing, no steps)
        out.update(end=length, solution="drive", drive_rise=round(top - ground, 4),
                   reason=f"garage door {top - ground:.2f} m above the ground: a drive {2 * hw2:.2f} m wide, "
                          f"{length:.2f} m straight out at {float(ramp.get('slope') or 0):.2f}, no steps "
                          + ("(drawn)" if ramp.get("drawn") else "(inferred)"))
        return out

    def side_cheeks(d0: float, d1: float, z_top: float) -> None:
        if st and st.get("cheek_walls"):
            for s0, s1 in ((half_w, half_w + CHEEK["thickness"]), (-half_w - CHEEK["thickness"], -half_w)):
                poly = geom2d.ccw([at(s, d, 0.0)[:2] for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))])
                out["cheeks"].append({"polygon": poly, "z_top": z_top + CHEEK["above"]})

    out["blocks"].append({"polygon": _rect_along(face, o, 0.0, depth, half_w), "z_top": top})
    side_cheeks(0.0, depth, top)
    d, z = depth, top
    if st:
        n = int(st["count"])
        r = (top - ground) / n if n > 0 and top > ground else float(st["riser"])   # exact (the record rounds it)
        t = float(st["tread"])
        flights = [int(k) for k in st.get("flights") or [n]]
        done = 0
        for fi, k in enumerate(flights):
            for j in range(k):
                z -= r
                done += 1
                if done >= n:
                    break
                run = depth if j == k - 1 else t       # the last riser of a flight (not the last one): a landing
                out["blocks"].append({"polygon": _rect_along(face, o, d, d + run, half_w), "z_top": z})
                side_cheeks(d, d + run, z)
                d += run
        out.update(end=d, count=n - 1, rise=round(r, 4), risers=n, intermediate_landings=len(flights) - 1)
        if st.get("handrails"):
            for s in (half_w - HANDRAIL["inset"], -half_w + HANDRAIL["inset"]):
                h = HANDRAIL["height"]
                a, b, c = at(s, 0.0, top + h), at(s, depth, top + h), at(s, d, ground + r + h)
                out["rails"] += [(a, b), (b, c)]
                out["posts"] += [((p[0], p[1], p[2] - h), p) for p in (a, b, c)]
    if ramp:
        opts = ramp_options(at, ramp, top, ground, -half_w, half_w, 0.0, depth, 0.0, half_w)
        pick = choose_ramp(opts, keep_out, building)
        place_ramp(out, pick, top)
    return out


# 26 Oct 2026 (real06, user: "these sections not making sense"): the steps of the entrances are laid out together.
# A door's approach zone (``door_approach``: the door's width + 0.1 m on each side, 1.0 m out) stays free of another
# door's ramp and handrails; entrances whose landings and flights would meet or come within ``gap_m`` of each other
# with their landings at one height (``level_tol_m``) share one platform with one flight (``entrance_layout``).
APPROACH = {"side_m": 0.10, "depth_m": 1.0}
ENTRANCE_GROUP = {"gap_m": 0.6, "level_tol_m": 0.05, "overlap_tol_m": 0.01, "outline_margin_m": 0.02,
                  "rail_min_m": 0.02}
RAMP_PLACES = ("along the facade (+u side of the landing)", "along the facade (-u side of the landing)",
               "straight out beside the flight (+u side)", "straight out beside the flight (-u side)")


HALL_ROOM_TYPES = ("hall", "stair", "corridor", "entry", "vestibule", "lobby", "foyer", "landing")
GARAGE_ROOM_TYPES = ("garage", "carport", "parking")
SERVICE_ROOM_TYPES = ("storage", "shaft", "laundry", "technical", "boiler", "utility")
# folded (ASCII, lower-case) label words; Turkish, English, German, French (labels.AREA_KIND_WORDS' parking words)
GARAGE_WORDS = ("garaj", "garage", "carport", "otopark", "park yeri", "car porch", "parking", "stellplatz")
HALL_WORDS = ("antre", "hol", "koridor", "giris", "ruzgarlik", "hall", "entry", "entrance", "foyer", "lobby",
              "vestibule", "corridor", "flur", "diele", "windfang", "couloir", "merdiven", "stair")
_TR_FOLD = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g", "ç": "c", "Ç": "c", "ö": "o",
                          "Ö": "o", "ü": "u", "Ü": "u"})


def _fold(text) -> str:
    import unicodedata
    folded = unicodedata.normalize("NFKD", str(text or "").translate(_TR_FOLD))
    return " ".join("".join(ch for ch in folded if not unicodedata.combining(ch)).lower().split())


def room_role(room: Optional[dict]) -> Optional[str]:
    """What a door leads into, for the entrance rules (pure; 26 Oct 2026): ``garage`` (a garage, carport or parking
    room: its type or its label), ``hall`` (a hall, entry, corridor or stair room), ``service`` (storage, shafts,
    technical rooms), else ``room``; None without a room."""
    if not isinstance(room, dict):
        return None
    rtype = str(room.get("room_type") or "").lower()
    words = " " + " ".join(_fold(room.get(k)) for k in ("label", "label_raw", "room_subtype", "name")) + " "
    if rtype in GARAGE_ROOM_TYPES or any(f" {w}" in words for w in GARAGE_WORDS):
        return "garage"
    if rtype in HALL_ROOM_TYPES:
        return "hall"
    if rtype in SERVICE_ROOM_TYPES:
        return "service"
    if rtype in ("", "unknown", "other") and any(f" {w}" in words for w in HALL_WORDS):
        return "hall"
    return "room"


def door_approach(e: dict, shrink: float = 0.0) -> list:
    """The approach zone of a door (pure): the rectangle in front of its outer wall face, the door's width +
    ``APPROACH["side_m"]`` on each side wide and ``APPROACH["depth_m"]`` deep, ``shrink`` smaller on every side.
    ``e``: an entrance (``entrances``: ``centre``, ``outward``, ``width``, ``half_t``)."""
    o = (float(e["outward"][0]), float(e["outward"][1]))
    ht = float(e.get("half_t") or 0.1)
    face = (float(e["centre"][0]) + o[0] * ht, float(e["centre"][1]) + o[1] * ht)
    half = float(e.get("width") or 0.9) / 2.0 + APPROACH["side_m"] - shrink
    return _rect_along(face, o, shrink, APPROACH["depth_m"] - shrink, max(half, 0.01))


def convex_overlap(a: Sequence, b: Sequence, tol: float = 0.0) -> bool:
    """Whether two convex polygons overlap by more than ``tol`` (pure; separating axes): polygons that only touch,
    or overlap by ``tol`` or less, do not."""
    a = [(float(p[0]), float(p[1])) for p in a]
    b = [(float(p[0]), float(p[1])) for p in b]
    if len(a) < 3 or len(b) < 3:
        return False
    for poly in (a, b):
        n = len(poly)
        for i in range(n):
            ex, ey = poly[(i + 1) % n][0] - poly[i][0], poly[(i + 1) % n][1] - poly[i][1]
            length = math.hypot(ex, ey)
            if length < 1e-12:
                continue
            nx, ny = -ey / length, ex / length
            pa = [x * nx + y * ny for x, y in a]
            pb = [x * nx + y * ny for x, y in b]
            if min(max(pa), max(pb)) - max(min(pa), min(pb)) <= tol:
                return False
    return True


def convex_gap(a: Sequence, b: Sequence) -> float:
    """The distance between two convex polygons (pure): 0 when they touch or overlap."""
    if convex_overlap(a, b, 0.0):
        return 0.0
    best = math.inf
    for i in range(len(a)):
        p0, p1 = a[i], a[(i + 1) % len(a)]
        for j in range(len(b)):
            q0, q1 = b[j], b[(j + 1) % len(b)]
            if _segments_cross(p0, p1, q0, q1):
                return 0.0
            best = min(best, G.point_segment_distance(p0, q0, q1), G.point_segment_distance(p1, q0, q1),
                       G.point_segment_distance(q0, p0, p1), G.point_segment_distance(q1, p0, p1))
    return best


def segment_in_convex(p0: Sequence, p1: Sequence, poly: Sequence) -> float:
    """The length of the segment ``p0``-``p1`` (2D; a 3D point's height is ignored) inside a convex polygon (pure;
    Cyrus-Beck clipping)."""
    pts = geom2d.ccw([(float(p[0]), float(p[1])) for p in poly])
    if len(pts) < 3:
        return 0.0
    dx, dy = float(p1[0]) - float(p0[0]), float(p1[1]) - float(p0[1])
    t0, t1 = 0.0, 1.0
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        nx, ny = -(b[1] - a[1]), b[0] - a[0]                 # the inner normal of a counter-clockwise edge
        num = nx * (float(p0[0]) - a[0]) + ny * (float(p0[1]) - a[1])
        den = nx * dx + ny * dy
        if abs(den) < 1e-15:
            if num < 0.0:
                return 0.0
            continue
        t = -num / den
        if den > 0.0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 >= t1:
            return 0.0
    return (t1 - t0) * math.hypot(dx, dy)


def inside_outline(poly: Sequence, outline: Sequence, margin: float = ENTRANCE_GROUP["outline_margin_m"]) -> bool:
    """Whether a part of the convex polygon lies inside the (maybe concave) building outline by more than
    ``margin`` (pure): its points on a grid of about 0.1 m (at most about 1500), each at least ``margin`` inside the
    polygon. A polygon that only touches the outline's face is outside."""
    if len(outline) < 3 or len(poly) < 3:
        return False
    pts = [(float(p[0]), float(p[1])) for p in poly]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    area = G.polygon_area(pts)
    step = max(0.1, math.sqrt(area / 1500.0)) if area > 0 else 0.1
    nx = max(1, int(math.ceil((max(xs) - min(xs)) / step)))
    ny = max(1, int(math.ceil((max(ys) - min(ys)) / step)))
    for i in range(nx + 1):
        for j in range(ny + 1):
            p = (min(xs) + (max(xs) - min(xs)) * i / nx, min(ys) + (max(ys) - min(ys)) * j / ny)
            if not G.point_in_polygon(p, pts) or geom2d.distance_to_polygon_edges(p, pts) < margin:
                continue
            if G.point_in_polygon(p, outline) and geom2d.distance_to_polygon_edges(p, outline) > margin:
                return True
    return False


def ramp_options(at, ramp: dict, top: float, ground: float, s0: float, s1: float, dlo: float, dfar: float,
                 c: float, hw: float) -> list[dict]:
    """The places of a ramp at a landing or platform (pure; 26 Oct 2026), in the order ``RAMP_PLACES``: along the
    facade from the +u side of the landing (``s1``; the Milestone 12 place, unchanged), from its -u side (``s0``),
    straight out from the far edge (``dfar``) beside the flight (centred at ``c``, half width ``hw``) on its +u and
    -u side, the landing widened (``ext``) where the ramp's top lies beyond ``s0`` .. ``s1``. ``at(s, d, z)``: the
    landing's frame (``d`` out from the wall face). Each: ``{"placement", "ramp", "ext": [polygon], "rails",
    "posts"}``."""
    length, rw = float(ramp["length"]), float(ramp["width"])
    h, inset = HANDRAIL["height"], HANDRAIL["inset"]
    d0, d1 = max(dlo, dfar - rw), dfar
    out = []

    def rec(placement, corners, s_rng, d_rng, rail_pairs, ext):
        poly = [at(s, dd, 0.0)[:2] for s, dd in corners]
        r = {"polygon": poly, "z_start": top, "z_end": ground, "s": list(s_rng), "d": list(d_rng),
             "length": length, "slope": ramp.get("slope"), "placement": placement}
        rails, posts = [], []
        if ramp.get("handrails"):
            for (sa, da), (sb, db) in rail_pairs:
                a, b = at(sa, da, top + h), at(sb, db, ground + h)
                rails.append((a, b))
                posts += [((p[0], p[1], p[2] - h), p) for p in (a, b)]
        ext_polys = [geom2d.ccw([at(s, dd, 0.0)[:2] for s, dd in ((e0, d0), (e1, d0), (e1, d1), (e0, d1))])
                     for e0, e1 in ext if e1 - e0 > 1e-6]
        out.append({"placement": placement, "ramp": r, "ext": ext_polys, "rails": rails, "posts": posts})

    # along the facade, +u side: exactly the Milestone 12 ramp (s from the landing's side out, near end first)
    a0, a1 = s1, s1 + length
    rec(RAMP_PLACES[0], ((a0, d0), (a1, d0), (a1, d1), (a0, d1)), (a0, a1), (d0, d1),
        [((a0, dd), (a1, dd)) for dd in (d1 - inset, d0 + inset)], [])
    b0, b1 = s0, s0 - length
    rec(RAMP_PLACES[1], ((b0, d0), (b1, d0), (b1, d1), (b0, d1)), (b1, b0), (d0, d1),
        [((b0, dd), (b1, dd)) for dd in (d1 - inset, d0 + inset)], [])
    e0, e1 = dfar, dfar + length
    pa, pb = c + hw, c + hw + rw                         # beside the flight, +u side
    rec(RAMP_PLACES[2], ((pa, e0), (pa, e1), (pb, e1), (pb, e0)), (pa, pb), (e0, e1),
        [((ss, e0), (ss, e1)) for ss in (pb - inset, pa + inset)], [(max(pa, s1), pb)] if pb > s1 + 1e-6 else [])
    ma, mb = c - hw, c - hw - rw                         # beside the flight, -u side
    rec(RAMP_PLACES[3], ((ma, e0), (ma, e1), (mb, e1), (mb, e0)), (mb, ma), (e0, e1),
        [((ss, e0), (ss, e1)) for ss in (mb + inset, ma - inset)], [(mb, min(ma, s0))] if mb < s0 - 1e-6 else [])
    return out


def ramp_blocked(opt: dict, keep_out: Sequence, building: Sequence) -> Optional[str]:
    """Why a ramp place (``ramp_options``) is not free (pure): ``"door <i>"`` when it crosses the i-th approach zone
    of ``keep_out``, ``"building"`` when it runs into the outline, else None."""
    tol = ENTRANCE_GROUP["overlap_tol_m"]
    polys = [opt["ramp"]["polygon"]] + list(opt["ext"])
    for k, zone in enumerate(keep_out or ()):
        if any(convex_overlap(p, zone, tol) for p in polys):
            return f"door {k}"
    if building and any(inside_outline(p, building) for p in polys):
        return "building"
    return None


def choose_ramp(opts: Sequence[dict], keep_out: Sequence, building: Sequence) -> dict:
    """The first ramp place that keeps clear of the other doors' approach zones and of the building (pure), with
    ``reason``; the first place when none is clear (its ``reason`` says so)."""
    blocked = []
    for opt in opts:
        why = ramp_blocked(opt, keep_out, building)
        if why is None:
            reason = "" if not blocked else (f"the ramp runs {opt['placement']}: " + "; ".join(
                f"{p} would pass in front of another door" if w.startswith("door") else f"{p} runs into the building"
                for p, w in blocked) + " (inferred)")
            return dict(opt, reason=reason, clear=True)
        blocked.append((opt["placement"], why))
    return dict(opts[0], clear=False, reason="no ramp place keeps clear of the other doors and the building: the ramp "
                                             f"runs {opts[0]['placement']} (to review)")


def place_ramp(out: dict, pick: dict, top: float) -> None:
    """Puts the chosen ramp (``choose_ramp``) on a steps record (mutated): the ramp, its rails and posts, the
    landing's widening (a block at the landing's height)."""
    out["ramp"] = dict(pick["ramp"], reason=pick.get("reason") or "", clear=pick.get("clear", True))
    out["rails"] += pick["rails"]
    out["posts"] += pick["posts"]
    for poly in pick["ext"]:
        out["blocks"].append({"polygon": poly, "z_top": top})


def steps_footprint(st: dict, cheeks: bool = True) -> list[list]:
    """The plan polygons of an entrance's landing (or platform) and flight (pure): its blocks, with ``cheeks`` its
    cheek walls too (no ramp)."""
    polys = [b["polygon"] for b in st.get("blocks") or []]
    if cheeks:
        polys += [c["polygon"] for c in st.get("cheeks") or []]
    return [p for p in polys if len(p) >= 3]


def footprints_gap(a: Sequence, b: Sequence) -> float:
    """The smallest distance between two lists of convex polygons (pure)."""
    return min((convex_gap(p, q) for p in a for q in b), default=math.inf)


def flight_spec(e: dict, st: dict) -> Optional[dict]:
    """The flight of an entrance as its steps record makes it (pure): ``{"n", "riser", "tread", "flights",
    "landing", "handrails", "cheeks", "top", "ground"}``, None without steps (a ramp only, or at grade)."""
    if not st.get("blocks") or st.get("step_up") or st.get("level_threshold"):
        return None                                  # UL203: the step up is the door's threshold, no flight
    top = float(st["blocks"][0]["z_top"])
    rec = e.get("record")
    if rec is not None:
        s = rec.get("steps")
        if not s:
            return None
        ground = float(e["ground_z"])
        n = int(s["count"])
        r = (top - ground) / n if n > 0 and top > ground else float(s["riser"])
        landing = float((rec.get("landing") or {}).get("depth", INFERRED["landing"]))
        return {"n": n, "riser": r, "tread": float(s["tread"]), "flights": [int(k) for k in s.get("flights") or [n]],
                "landing": landing, "handrails": bool(s.get("handrails")), "cheeks": bool(s.get("cheek_walls")),
                "top": top, "ground": ground}
    n = max(1, int(math.ceil(e["rise"] / INFERRED["step_rise"] - 1e-9)))
    return {"n": n, "riser": e["rise"] / n, "tread": INFERRED["step_run"], "flights": [n],
            "landing": INFERRED["landing"], "handrails": False, "cheeks": False, "top": top,
            "ground": top - float(e["rise"])}


def flight_parts(base, o, spec: dict, half_w: float) -> dict:
    """One flight of steps from ``base`` (the middle of the platform's edge) out along ``o`` (pure; 26 Oct 2026):
    the blocks of ``spec`` (``flight_spec``: risers, tread, an intermediate landing between flights, as
    ``record_steps`` builds them), the cheek walls, handrails on both sides from the platform's edge to the last
    tread and their posts. ``{"blocks", "cheeks", "rails", "posts", "end", "footprint"}``; ``end``: the run from
    ``base``."""
    u = (-o[1], o[0])

    def at(s: float, d: float, z: float = 0.0) -> tuple[float, float, float]:
        return (base[0] + u[0] * s + o[0] * d, base[1] + u[1] * s + o[1] * d, z)

    blocks, cheeks, rails, posts = [], [], [], []
    top, r, t = spec["top"], spec["riser"], spec["tread"]
    d, z, done = 0.0, top, 0
    for k in spec["flights"]:
        for j in range(k):
            z -= r
            done += 1
            if done >= spec["n"]:
                break
            run = spec["landing"] if j == k - 1 else t     # the last riser of a flight (not the last one): a landing
            blocks.append({"polygon": _rect_along(base, o, d, d + run, half_w), "z_top": z})
            if spec["cheeks"]:
                for s0, s1 in ((half_w, half_w + CHEEK["thickness"]), (-half_w - CHEEK["thickness"], -half_w)):
                    poly = geom2d.ccw([at(s, dd)[:2] for s, dd in ((s0, d), (s1, d), (s1, d + run), (s0, d + run))])
                    cheeks.append({"polygon": poly, "z_top": z + CHEEK["above"]})
            d += run
    if spec["handrails"] and d > 1e-9:
        h = HANDRAIL["height"]
        for s in (half_w - HANDRAIL["inset"], -half_w + HANDRAIL["inset"]):
            a, c = at(s, 0.0, top + h), at(s, d, spec["ground"] + r + h)
            rails.append((a, c))
            posts += [((p[0], p[1], p[2] - h), p) for p in (a, c)]
    side = half_w + (CHEEK["thickness"] if spec["cheeks"] else 0.0)
    return {"blocks": blocks, "cheeks": cheeks, "rails": rails, "posts": posts, "end": d,
            "footprint": _rect_along(base, o, 0.0, d, side) if d > 1e-9 else []}


def entrance_lead(group: Sequence[dict]) -> dict:
    """The door a shared platform is laid out from (pure): the main entrance when it is in the group, else the widest
    door (then the first by id)."""
    mains = [e for e in group if (e.get("record") or {}).get("main")]
    return mains[0] if mains else sorted(group, key=lambda e: (-float(e["width"]), str(e["opening_id"])))[0]


def merged_steps(group: Sequence[dict], single: dict, zones: dict, building: Sequence) -> dict:
    """One platform and one flight for entrances whose steps would meet (pure; 26 Oct 2026, real06: two doors in the
    inner corner of an L got a landing and four risers each, the flights ran into each other at right angles and
    their handrails crossed in front of the small door).

    The platform: the rectangle around the members' landings in the lead door's frame (``entrance_lead``), the
    building outline cut out of it (``geom2d.convex_pieces``), at the lead's landing height. The flight: the lead's
    risers and tread (``flight_spec``), from the platform's free edge in the lead's outward direction, centred on the
    lead door (moved inside the edge when the platform is narrower there); when it would run into the building or in
    front of another door, from the platform's side edges (``u``, ``-u``) instead. Handrails run along the flight
    only (never along the platform in front of a door); no member keeps its own steps; a ramp of the lead (or of a
    member) starts at the platform (``ramp_options``). The record has ``members`` (the other doors), ``doors``,
    ``platform`` and ``flight``; ``path_face`` / ``path_dir`` say where the path starts."""
    lead = entrance_lead(group)
    lid = lead["opening_id"]
    lst = single[lid]
    o = (float(lead["outward"][0]), float(lead["outward"][1]))
    u = (-o[1], o[0])
    face = (float(lst["face"][0]), float(lst["face"][1]))

    def at(s: float, d: float, z: float = 0.0) -> tuple[float, float, float]:
        return (face[0] + u[0] * s + o[0] * d, face[1] + u[1] * s + o[1] * d, z)

    ss, dd = [], []
    for e in group:
        for p in single[e["opening_id"]]["blocks"][0]["polygon"]:
            ss.append((p[0] - face[0]) * u[0] + (p[1] - face[1]) * u[1])
            dd.append((p[0] - face[0]) * o[0] + (p[1] - face[1]) * o[1])
    s0, s1, d0, d1 = min(ss), max(ss), min(dd), max(dd)
    rect = geom2d.ccw([at(s, d)[:2] for s, d in ((s0, d0), (s1, d0), (s1, d1), (s0, d1))])
    cut = len(building) >= 3 and inside_outline(rect, building)          # else the rectangle stays one block
    pieces = geom2d.convex_pieces(rect, [building]) if cut else [rect]
    pieces = [geom2d.ccw(p) for p in pieces if len(p) >= 3 and G.polygon_area(p) > 1e-4]
    if not pieces:
        pieces = [rect]
    loops = geom2d.polygon_union_outline(pieces) if len(pieces) > 1 else [pieces[0]]
    outline = max((lp for lp in loops if G.polygon_signed_area(lp) > 0), key=G.polygon_area, default=rect)
    top = float(lst["blocks"][0]["z_top"])
    members = [e for e in group if e["opening_id"] != lid]
    ids = [lid] + sorted(e["opening_id"] for e in members)
    order = [lead] + sorted(members, key=lambda e: (-float(e["width"]), str(e["opening_id"])))
    spec = next((sp for sp in (flight_spec(e, single[e["opening_id"]]) for e in order) if sp is not None), None)
    if spec is not None:
        spec = dict(spec, top=top)
    hw = float(lead["width"]) / 2.0 + INFERRED["landing_side"]
    if lead.get("record") is not None and (lead["record"].get("landing") or {}).get("width"):
        hw = float(lead["record"]["landing"]["width"]) / 2.0
    c = 0.0 if s1 - s0 >= 2 * hw else (s0 + s1) / 2.0
    c = min(max(c, s0 + hw), s1 - hw) if s1 - s0 >= 2 * hw else c
    dm = (d0 + d1) / 2.0
    cd = min(max(dm, d0 + hw), d1 - hw) if d1 - d0 >= 2 * hw else dm
    cands = [("out from the platform's free edge, centred on the lead door", at(c, d1)[:2], o),
             ("from the platform's +u side edge", at(s1, cd)[:2], u),
             ("from the platform's -u side edge", at(s0, cd)[:2], (-u[0], -u[1]))]
    keep = list(zones.values())                # every door's approach zone (the members' lie on the platform)
    tol = ENTRANCE_GROUP["overlap_tol_m"]
    flight, placement, base, fdir, note = None, cands[0][0], cands[0][1], cands[0][2], ""
    if spec is not None:
        tried = []
        for name, b, dvec in cands:
            fp = flight_parts(b, dvec, spec, hw)
            polys = [x["polygon"] for x in fp["blocks"] + fp["cheeks"]]
            probe = (b[0] - dvec[0] * 0.05, b[1] - dvec[1] * 0.05)     # the flight's top meets the platform there
            blocked = ("another door's approach" if any(convex_overlap(p, z, tol) for p in polys for z in keep)
                       else "the building" if any(inside_outline(p, building) for p in polys)
                       else "no platform edge" if not any(G.point_in_polygon(probe, p) for p in pieces) else None)
            if blocked is None:
                flight, placement, base, fdir = fp, name, b, dvec
                break
            tried.append(f"{name} would run into {blocked}")
        if flight is None:
            b, dvec = cands[0][1], cands[0][2]
            flight, placement, base, fdir = flight_parts(b, dvec, spec, hw), cands[0][0], b, dvec
            note = "; no free edge: " + "; ".join(tried) + " (to review)"
        elif tried:
            note = "; " + "; ".join(tried)
    else:
        flight = {"blocks": [], "cheeks": [], "rails": [], "posts": [], "end": 0.0, "footprint": []}
    rec0 = lead.get("record") or {}
    out = {"opening_id": lid, "members": ids[1:], "doors": ids, "face": face,
           "blocks": [{"polygon": p, "z_top": top} for p in pieces] + flight["blocks"],
           "cheeks": list(flight["cheeks"]), "rails": list(flight["rails"]), "posts": list(flight["posts"]),
           "end": flight["end"], "count": max(0, (spec or {"n": 1})["n"] - 1),
           "rise": round((spec or {"riser": 0.0})["riser"], 4), "risers": (spec or {"n": 0})["n"],
           "intermediate_landings": len((spec or {"flights": [0]})["flights"]) - 1, "ramp": None,
           "solution": rec0.get("solution") or ("steps" if spec else "none"),
           "path_face": base, "path_dir": fdir,
           "platform": {"polygon": [list(map(float, p)) for p in outline], "pieces": len(pieces), "z": top,
                        "size_m": [round(s1 - s0, 3), round(d1 - d0, 3)],
                        "area_m2": round(sum(G.polygon_area(p) for p in pieces), 3)},
           "flight": {"placement": placement, "base": list(base), "dir": list(fdir), "width": round(2 * hw, 3),
                      "run": round(flight["end"], 3), "footprint": flight["footprint"]},
           # 30 Oct 2026 (UL203): the members' thresholds and drains stay at their doors
           "thresholds": [t for e in group for t in single[e["opening_id"]].get("thresholds") or []],
           "drains": [t for e in group for t in single[e["opening_id"]].get("drains") or []]}
    for key in ("step_up", "level_threshold"):
        if lst.get(key):
            out[key] = dict(lst[key])
    ramp_e = next((e for e in order if (e.get("record") or {}).get("ramp")), None)
    if ramp_e is not None:
        ramp = ramp_e["record"]["ramp"]
        primary = placement == cands[0][0]
        opts = ramp_options(at, ramp, top, float(ramp_e["ground_z"]), s0, s1, d0, d1, c, hw)
        if not primary:
            opts = opts[:2]                    # beside the flight only when the flight leaves from the far edge
        extra = [flight["footprint"]] if len(flight["footprint"]) >= 3 else []
        pick = choose_ramp(opts, keep + extra, building)
        place_ramp(out, pick, top)
        out["solution"] = "steps_and_ramp" if spec is not None else "ramp"
    feet = {e["opening_id"]: steps_footprint(single[e["opening_id"]], False) for e in group}
    gap = max((min(footprints_gap(feet[a], feet[b]) for b in feet if b != a) for a in feet), default=0.0)
    w, dpt = out["platform"]["size_m"]
    rails = "handrails along the flight only" if out["rails"] else "no handrails (a low rise)"
    cut_note = " (the building cut out)" if out["platform"]["area_m2"] < w * dpt - 1e-3 else ""
    flight_note = (f"one flight of {out['risers']} riser(s) {placement} ({lid})" if out["risers"] > 1 else
                   f"the platform's edge is the one step ({out['rise']:.2f} m)" if out["risers"] == 1 else
                   f"one step of {out['step_up']['riser']:.2f} m up into the house at each door (UL203)"
                   if out.get("step_up") else "a level threshold with a drain at each door (UL203)"
                   if out.get("level_threshold") else "no steps (a ramp)")
    out["reason"] = (f"doors {', '.join(ids)}: their landings and steps would meet (at most {gap:.2f} m apart, "
                     f"landings at {top:+.2f} m): one platform {w:.2f} x {dpt:.2f} m in front of all of them"
                     f"{cut_note}, {flight_note}, {rails}; no door keeps steps of its own (inferred){note}")
    return out


def entrance_layout(ents: Sequence[dict], outline: Sequence = ()) -> dict:
    """The steps of all the entrances, laid out together (pure; 26 Oct 2026, CLAUDE.md: every fix a rule for every
    project). Each door's own steps first (``entrance_steps``; a ramp keeps clear of the other doors' approach zones
    and of the building, ``record_steps``); then the entrances whose landing and flight footprints overlap or come
    within ``ENTRANCE_GROUP["gap_m"]`` of each other, with their landings within ``level_tol_m`` in height, are
    grouped (transitively) and each group becomes one platform with one flight (``merged_steps``). Returns
    ``{"steps": {door id: steps record} (the lead's for a group; a member has none), "members": {member: lead},
    "groups": [[door ids]], "assumed": [{"field", "value", "reason"}], "warnings": [...]}``; single entrances keep
    the record of before."""
    ents = list(ents)
    building = geom2d.ccw(outline) if len(outline) >= 3 else []
    zones = {e["opening_id"]: door_approach(e) for e in ents}
    single = {}
    for e in ents:
        others = [z for i, z in zones.items() if i != e["opening_id"]]
        single[e["opening_id"]] = entrance_steps(e, others, building)
    stepped = [e for e in ents if single[e["opening_id"]]["blocks"]]
    parent = {e["opening_id"]: e["opening_id"] for e in stepped}

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    feet = {e["opening_id"]: steps_footprint(single[e["opening_id"]], cheeks=False) for e in stepped}
    for i, a in enumerate(stepped):
        for b in stepped[i + 1:]:
            ta = float(single[a["opening_id"]]["blocks"][0]["z_top"])
            tb = float(single[b["opening_id"]]["blocks"][0]["z_top"])
            if abs(ta - tb) > ENTRANCE_GROUP["level_tol_m"] + 1e-9:
                continue
            if footprints_gap(feet[a["opening_id"]], feet[b["opening_id"]]) <= ENTRANCE_GROUP["gap_m"] + 1e-9:
                parent[find(a["opening_id"])] = find(b["opening_id"])
    comps: dict = {}
    for e in stepped:
        comps.setdefault(find(e["opening_id"]), []).append(e)
    out = {"steps": dict(single), "members": {}, "groups": [], "assumed": [], "warnings": []}
    for group in sorted((g for g in comps.values() if len(g) >= 2), key=lambda g: sorted(e["opening_id"] for e in g)):
        group = sorted(group, key=lambda e: str(e["opening_id"]))
        st = merged_steps(group, single, zones, building)
        for m in st["members"]:
            out["steps"].pop(m, None)
            out["members"][m] = st["opening_id"]
        out["steps"][st["opening_id"]] = st
        out["groups"].append(st["doors"])
        out["assumed"].append({"field": f"entrance_platform:{','.join(st['doors'])}",
                               "value": {"doors": st["doors"], "size_m": st["platform"]["size_m"],
                                         "z": round(st["platform"]["z"], 3), "flight": st["flight"]["placement"]},
                               "reason": st["reason"]})
        if "(to review)" in st["reason"]:
            out["warnings"].append(f"entrance platform {','.join(st['doors'])}: no free edge for its flight")
    for st in out["steps"].values():
        ramp = st.get("ramp")
        if ramp and (ramp.get("reason") or not ramp.get("clear", True)):
            out["assumed"].append({"field": f"ramp:{st['opening_id']}", "value": ramp.get("placement"),
                                   "reason": ramp.get("reason") or ""})
            if not ramp.get("clear", True):
                out["warnings"].append(f"ramp of {st['opening_id']}: no place keeps clear of the other doors")
    return out


def bar(p0: Sequence[float], p1: Sequence[float], w: float, h: float) -> tuple[list, list]:
    """A square bar ``w`` wide and ``h`` high from ``p0`` to ``p1`` (3D, may slope): 8 vertices, 6 faces."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    hl = math.hypot(dx, dy)
    if hl <= 1e-9:                                    # a vertical post: a box w x w
        return geom2d.box(((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0, (p0[2] + p1[2]) / 2.0),
                          (w, w, abs(dz) + h), 0.0)
    nx, ny = -dy / hl, dx / hl
    verts = []
    for p in (p0, p1):
        for sw, sh in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append((p[0] + nx * sw * w / 2.0, p[1] + ny * sw * w / 2.0, p[2] + sh * h / 2.0))
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    return verts, faces


def ramp_solid(ramp: dict, z_bottom: float) -> tuple[list, list]:
    """The ramp's solid: its polygon from ``z_bottom`` up to a top sloping from ``z_start`` (at the landing) to
    ``z_end`` (at the far end)."""
    poly = ramp["polygon"]                            # (s0, d0), (s1, d0), (s1, d1), (s0, d1)
    zt = [ramp["z_start"], ramp["z_end"], ramp["z_end"], ramp["z_start"]]
    verts = [(p[0], p[1], z_bottom) for p in poly] + [(p[0], p[1], z) for p, z in zip(poly, zt)]
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]
    if G.polygon_signed_area(poly) < 0:
        faces = [list(reversed(f)) for f in faces]
    return verts, faces


def step_floor_use(st: dict, mesh: dict) -> str:
    """12 Nov 2026 (round-2 review, BP6: real07's drive was dressed in the steps stone): the floor use
    (``grading.FLOOR_USES``) of an entrance mesh: a garage door's drive is paved as the drive ('a stronger paver for the
    cars'), every other landing, flight and ramp in the steps stone."""
    drive = st.get("solution") == "drive" or bool((st.get("ramp") or {}).get("drive"))
    return "drive" if drive and mesh.get("kind") == "site_ramp" else "steps"


def entrance_meshes(st: dict, terrain: dict) -> list[dict]:
    """The Blender meshes of one entrance (pure): ``[{"name", "kind", "verts", "faces"}]``: ``steps_<door>``
    (kind ``site_steps``: landing, flights and cheek walls, each block from 0.1 m under the ground), ``ramp_<door>``
    (``site_ramp``) and ``handrail_<door>`` (``site_handrail``: rails and posts)."""
    out = []
    parts = []
    # 30 Oct 2026 (UL203): the stone threshold of a step up into the house is part of the steps
    for blk in list(st["blocks"]) + list(st.get("cheeks") or []) + list(st.get("thresholds") or []):
        z0 = min(min(ground_z(terrain, *p) for p in blk["polygon"]), float(blk["z_top"])) - 0.1
        parts.append(geom2d.prism(blk["polygon"], z0, blk["z_top"]))
    if parts:
        v, f = geom2d.merge(parts)
        out.append({"name": f"steps_{st['opening_id']}", "kind": "site_steps", "verts": v, "faces": f})
    drains = [geom2d.prism(d["polygon"], float(d["z_top"]) - float(d.get("depth") or 0.03), float(d["z_top"]))
              for d in st.get("drains") or []]
    if drains:                                       # UL203: a level threshold's drain channel (a metal grate)
        v, f = geom2d.merge(drains)
        out.append({"name": f"drain_{st['opening_id']}", "kind": "site_steps", "verts": v, "faces": f,
                    "grate": True})
    if st.get("ramp"):
        z0 = min(ground_z(terrain, *p) for p in st["ramp"]["polygon"]) - 0.1
        v, f = ramp_solid(st["ramp"], z0)
        out.append({"name": f"ramp_{st['opening_id']}", "kind": "site_ramp", "verts": v, "faces": f})
    rails = [bar(a, b, HANDRAIL["rail"], HANDRAIL["rail"]) for a, b in st.get("rails") or []]
    rails += [bar(a, b, HANDRAIL["post"], HANDRAIL["post"]) for a, b in st.get("posts") or []]
    if rails:
        v, f = geom2d.merge(rails)
        out.append({"name": f"handrail_{st['opening_id']}", "kind": "site_handrail", "verts": v, "faces": f})
    return out


# 30 Oct 2026 (lesson UL129: real04's entrance paths ran from the back doors of b1 straight through the second house
# b2 and on under the parking to the plot edge, their step edges and edge walls standing in the paving): a path ends
# where it arrives at another surface, and it never runs into a building.
PATH_STOP = {"sample_m": 0.1, "building_gap_m": 0.3, "min_m": 1.0, "overlap_m": 0.05}


def path_stop(face, out_dir, start: float, reach: float, half: float, stops: Sequence[dict]) -> tuple[float, Optional[dict]]:
    """Where a straight path from ``face`` along ``out_dir`` ends (pure; ``PATH_STOP``): ``(end, stop)``. ``stops``:
    ``[{"kind": building | surface, "id", "polygon"}]``; the first one the path's middle or a side enters after its
    start ends it: a surface (a terrace, a drive, a parking) ``overlap_m`` inside its edge (the path arrives there),
    a building ``building_gap_m`` before its wall; none: ``reach`` (the plot edge)."""
    step = PATH_STOP["sample_m"]
    live = [s for s in stops if len(s.get("polygon") or []) >= 3]
    if not live:
        return reach, None
    ux, uy = -out_dir[1], out_dir[0]

    def inside(t: float, s: dict) -> bool:
        return any(G.point_in_polygon((face[0] + out_dir[0] * t + ux * o, face[1] + out_dir[1] * t + uy * o),
                                      s["polygon"]) for o in (0.0, half - 0.05, -(half - 0.05)))
    # a stop the path starts in (its own platform, its steps' landing) does not end it
    live = [s for s in live if not inside(start + 0.05, s)]
    t = start + step
    while t <= reach and live:
        hit = next((s for s in live if inside(t, s)), None)
        if hit is not None:
            if hit["kind"] == "building":
                return t - step - PATH_STOP["building_gap_m"], hit
            return t + PATH_STOP["overlap_m"], hit
        t += step
    return reach, None


def entrance_paths(ents: Sequence[dict], steps: dict, plot: Sequence, stops: Sequence[dict] = (),
                   dropped: Optional[list] = None) -> list[dict]:
    """A path from every entrance (the end of its steps) straight out to the plot edge (pure; assumed),
    ``path_width`` wide; paths of one facade that overlap are one path. ``[{"opening_ids", "polygon", "outward",
    "length"}]``. 26 Oct 2026: a shared platform's path starts at the end of its one flight (``path_face`` /
    ``path_dir`` of ``merged_steps``); the caller leaves the platform's other doors out (``entrance_layout``).
    30 Oct 2026 (lesson UL129): the path ends where it arrives at a surface or before a building in its way
    (``path_stop``; ``ends_at``); a path that would be shorter than ``PATH_STOP["min_m"]`` is not made (``dropped``
    gets the door and the reason)."""
    raw = []
    for e in ents:
        st = steps.get(e["opening_id"]) or {"end": 0.0, "face": e["centre"]}
        face = st.get("path_face") or st["face"]
        out_dir = tuple(st.get("path_dir") or e["outward"])
        reach = ray_exit(face, out_dir, plot) if plot else None
        if reach is None or reach <= st["end"] + 0.2:
            continue
        half = INFERRED["path_width"] / 2.0
        drive = st.get("solution") == "drive"
        if drive:
            # 12 Nov 2026 (round-2 review, BP3: a car met a 1.2 m footpath and a 1.6 m hedge gap after the drive): a
            # garage door's way on to the plot's edge is as wide as its drive (the boundary's gate gap follows it)
            sp = (st.get("ramp") or {}).get("s") or [-half, half]
            half = max(half, (float(sp[1]) - float(sp[0])) / 2.0)
        end, stop = path_stop(face, out_dir, st["end"], reach + 0.05, half, stops)
        if stop is not None and end - st["end"] < PATH_STOP["min_m"]:
            if dropped is not None:
                dropped.append({"opening_ids": list(st.get("doors") or [e["opening_id"]]), "stop": stop["id"],
                                "reason": f"no path: {stop['kind']} {stop['id']} stands {max(0.0, end - st['end']):.1f}"
                                          f" m out from the door's steps (lesson UL129; inferred)"})
            continue
        raw.append({"opening_ids": list(st.get("doors") or [e["opening_id"]]), "outward": out_dir, "face": face,
                    "start": st["end"], "end": end, "half": half, "drive": drive,
                    "ends_at": ({"kind": stop["kind"], "id": stop["id"]} if stop is not None else None)})
    merged: list[dict] = []
    for p in raw:
        ux, uy = -p["outward"][1], p["outward"][0]
        s = p["face"][0] * ux + p["face"][1] * uy
        for m in merged:
            if m["outward"] == p["outward"] and abs(m["s"] - s) <= m["half"] + p["half"] + 1e-6:
                lo, hi = min(m["s"] - m["half"], s - p["half"]), max(m["s"] + m["half"], s + p["half"])
                m["s"], m["half"] = (lo + hi) / 2.0, (hi - lo) / 2.0
                m["opening_ids"] += p["opening_ids"]
                m["start"] = min(m["start"], p["start"])
                if p["end"] > m["end"]:
                    m["end"], m["ends_at"] = p["end"], p.get("ends_at")
                break
        else:
            merged.append(dict(p, s=s))
    out = []
    for m in merged:
        ox, oy = m["outward"]
        ux, uy = -oy, ox
        d0 = m["face"][0] * ox + m["face"][1] * oy
        origin = (ux * m["s"] + ox * d0, uy * m["s"] + oy * d0)
        out.append({"opening_ids": m["opening_ids"], "outward": list(m["outward"]),
                    "polygon": _rect_along(origin, m["outward"], m["start"], m["end"], m["half"]),
                    "length": round(m["end"] - m["start"], 3), "width": round(2 * m["half"], 3),
                    **({"kind": "drive"} if m.get("drive") else {}),
                    **({"ends_at": m["ends_at"]} if m.get("ends_at") else {})})
    return out


def boundary_segments(plot: Sequence, paths: Sequence[dict], kind: str) -> list[dict]:
    """The plot edges of the inferred boundary (``hedge`` or ``fence``) with a gate gap where a path crosses
    (pure): ``[{"kind", "start", "end"}]``."""
    out = []
    n = len(plot)
    for i in range(n):
        a, b = plot[i], plot[(i + 1) % n]
        length = G.distance(a, b)
        if length < 1e-6:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        gaps = []
        for p in paths:
            ts = [(q[0] - a[0]) * ux + (q[1] - a[1]) * uy for q in p["polygon"]]
            ds = [abs((q[0] - a[0]) * -uy + (q[1] - a[1]) * ux) for q in p["polygon"]]
            if p.get("routed"):              # looks round L3: only the end that meets this edge opens it
                ts = [t for t, d in zip(ts, ds) if d <= 0.2] or ts
            if min(ds) <= 0.2:
                gaps.append((min(ts) - INFERRED["gate_gap"] / 2.0, max(ts) + INFERRED["gate_gap"] / 2.0))
        t = 0.0
        for g0, g1 in sorted(gaps):
            if g0 > t + 0.05:
                out.append({"kind": kind, "start": (a[0] + ux * t, a[1] + uy * t),
                            "end": (a[0] + ux * min(g0, length), a[1] + uy * min(g0, length))})
            t = max(t, g1)
        if t < length - 0.05:
            out.append({"kind": kind, "start": (a[0] + ux * t, a[1] + uy * t), "end": tuple(b)})
    return out


def boundary_parts(seg: dict, terrain: dict) -> tuple[list, list, dict]:
    """``(verts, faces, info)`` of one boundary segment: a hedge is a stepped box (``plot_wall_parts``) of
    ``hedge_thickness`` x ``hedge_height``; a fence posts every ``fence_spacing`` and two rails."""
    if seg["kind"] == "hedge":
        wall = {"start": seg["start"], "end": seg["end"], "thickness": INFERRED["hedge_thickness"],
                "height": {"value": INFERRED["hedge_height"], "method": "assumed"}}
        return plot_wall_parts(wall, terrain)
    a, b = seg["start"], seg["end"]
    length = G.distance(a, b)
    angle = G.segment_angle_deg(a, b)
    h = INFERRED["fence_height"]
    parts = []
    k = max(1, int(math.ceil(length / INFERRED["fence_spacing"])))
    zs = []
    for i in range(k + 1):
        p = G.point_along_segment(a, b, i / k)
        gz = ground_z(terrain, *p)
        parts.append(geom2d.box((p[0], p[1], gz + h / 2.0 - 0.05), (INFERRED["fence_post"], INFERRED["fence_post"],
                                                                     h + 0.1), angle))
        zs += [gz - 0.1, gz + h]
    mid = G.segment_midpoint(a, b)
    gz = ground_z(terrain, *mid)
    for z in (0.35, h - 0.12):
        parts.append(geom2d.box((mid[0], mid[1], gz + z), (length, INFERRED["fence_rail"], 0.09), angle))
    verts, faces = geom2d.merge(parts)
    return verts, faces, {"height": h, "height_assumed": True, "thickness": INFERRED["fence_post"],
                          "segments": k, "steps": 1, "z_range": [round(min(zs), 4), round(max(zs), 4)]}


# 30 Oct 2026 (lesson UL196, user on real04 run 20261030-112241-full: "Better road section and fencing area is needed on the
# outside": the neighbours' plots had a low two-rail ranch fence): a neighbour's fence is a real garden fence product,
# ``height_m`` high: square posts every ``post_every_m`` set ``post_foot_m`` into the ground, horizontal boards
# ``board_h`` high with ``board_gap`` between them from ``foot_m`` over the ground, a top cap ``cap_w`` wide; the gate
# (``_fence_ring``'s gap) hangs between two stouter gate posts: a frame of stiles and rails with the same boards
FENCE = {"height_m": 1.4, "post": 0.09, "post_every_m": 2.0, "post_foot_m": 0.4, "board_h": 0.14, "board_t": 0.022,
         "board_gap": 0.035, "foot_m": 0.06, "cap_h": 0.04, "cap_w": 0.11, "gate_post": 0.12, "gate_clear_m": 0.05,
         "frame_w": 0.07}


def _boards(a, b, gz: float, height: float, angle: float, z0: float) -> list:
    """The horizontal boards of a bay from ``a`` to ``b`` (pure): ``board_h`` boards ``board_gap`` apart from ``z0`` to
    the cap, as boxes."""
    length = G.distance(a, b)
    if length < 0.05:
        return []
    mid = G.segment_midpoint(a, b)
    out = []
    pitch = FENCE["board_h"] + FENCE["board_gap"]
    z = z0
    while z + FENCE["board_h"] <= height - FENCE["cap_h"] + 1e-9:
        out.append(geom2d.box((mid[0], mid[1], gz + z + FENCE["board_h"] / 2.0),
                              (length, FENCE["board_t"], FENCE["board_h"]), angle))
        z += pitch
    return out


def fence_product_parts(seg: dict, terrain: dict) -> tuple[list, list, dict]:
    """``(verts, faces, info)`` of one neighbour's fence segment (``FENCE``; pure): ``kind`` ``fence`` a run of posts,
    boards and the cap, bay by bay on the ground under each bay; ``gate`` two gate posts and a framed leaf of boards
    between them (lesson UL196)."""
    a, b = seg["start"], seg["end"]
    length = G.distance(a, b)
    angle = G.segment_angle_deg(a, b)
    h = FENCE["height_m"]
    parts = []
    zs = []
    if seg.get("kind") == "gate":
        gp = FENCE["gate_post"]
        for p in (a, b):
            gz = ground_z(terrain, *p)
            parts.append(geom2d.box((p[0], p[1], gz + (h + 0.05 - FENCE["post_foot_m"]) / 2.0),
                                    (gp, gp, h + 0.05 + FENCE["post_foot_m"]), angle))
            zs += [gz - FENCE["post_foot_m"], gz + h + 0.05]
        clear = FENCE["gate_clear_m"] + gp / 2.0
        if length > 2.0 * clear + 0.3:
            ua = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            la = (a[0] + ua[0] * clear, a[1] + ua[1] * clear)
            lb = (b[0] - ua[0] * clear, b[1] - ua[1] * clear)
            mid = G.segment_midpoint(la, lb)
            gz = ground_z(terrain, *mid)
            lw = G.distance(la, lb)
            fw = FENCE["frame_w"]
            parts.append(geom2d.box((mid[0], mid[1], gz + FENCE["foot_m"] + fw / 2.0), (lw, FENCE["board_t"] * 1.6, fw),
                                    angle))
            parts.append(geom2d.box((mid[0], mid[1], gz + h - fw / 2.0), (lw, FENCE["board_t"] * 1.6, fw), angle))
            for p in (la, lb):
                c = (p[0] + (mid[0] - p[0]) * fw / max(lw, 1e-6), p[1] + (mid[1] - p[1]) * fw / max(lw, 1e-6))
                parts.append(geom2d.box((c[0], c[1], gz + (FENCE["foot_m"] + h) / 2.0),
                                        (fw, FENCE["board_t"] * 1.6, h - FENCE["foot_m"]), angle))
            parts += _boards(la, lb, gz, h - fw, angle, FENCE["foot_m"] + fw + FENCE["board_gap"])
        verts, faces = geom2d.merge(parts)
        return verts, faces, {"kind": "gate", "height": h, "width": round(length, 3), "height_assumed": True,
                              "z_range": [round(min(zs), 4), round(max(zs), 4)] if zs else None}
    k = max(1, int(math.ceil(length / FENCE["post_every_m"])))
    pts = [G.point_along_segment(a, b, i / k) for i in range(k + 1)]
    for p in pts:
        gz = ground_z(terrain, *p)
        parts.append(geom2d.box((p[0], p[1], gz + (h - FENCE["post_foot_m"]) / 2.0),
                                (FENCE["post"], FENCE["post"], h + FENCE["post_foot_m"]), angle))
        zs += [gz - FENCE["post_foot_m"], gz + h]
    for p, q in zip(pts, pts[1:]):
        mid = G.segment_midpoint(p, q)
        gz = ground_z(terrain, *mid)
        parts += _boards(p, q, gz, h, angle, FENCE["foot_m"])
        parts.append(geom2d.box((mid[0], mid[1], gz + h - FENCE["cap_h"] / 2.0),
                                (G.distance(p, q) + FENCE["post"], FENCE["cap_w"], FENCE["cap_h"]), angle))
    verts, faces = geom2d.merge(parts)
    return verts, faces, {"kind": "fence", "height": h, "height_assumed": True, "posts": len(pts),
                          "post_every_m": round(length / k, 3), "z_range": [round(min(zs), 4), round(max(zs), 4)]}


def _run_boxes(run, terrain: dict, width: float, offset: float, top: float, depth: float, piece: float = 1.0) -> list:
    """Boxes along a run ``[a, b]`` (pure): pieces of at most ``piece`` m, each on the ground under its middle, its top
    ``top`` over the ground and ``depth`` under it, ``width`` across, its axis ``offset`` m to the run's right
    (counter-clockwise polygons: the outside)."""
    a, b = run
    length = G.distance(a, b)
    if length < 0.05:
        return []
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    nx, ny = uy, -ux
    angle = G.segment_angle_deg(a, b)
    k = max(1, int(math.ceil(length / piece)))
    out = []
    for m in range(k):
        t = (m + 0.5) * length / k
        c = (a[0] + ux * t + nx * offset, a[1] + uy * t + ny * offset)
        gz = ground_z(terrain, *c)
        out.append(geom2d.box((c[0], c[1], gz + (top - depth) / 2.0), (length / k + 0.002, width, top + depth), angle))
    return out


def street_parts(streets: dict, terrain: dict) -> dict:
    """The street section's parts as meshes (pure; ``STREET``, lesson UL196): ``{"kerb", "edging", "line", "lamp":
    (verts, faces)}``: the concrete kerbs on the pavement's side of the carriageway's edge, their tops just over the
    pavement; the pavement's back edging; the centre line's dashes draped on the ground over the asphalt; and every
    street lamp (a base, an octagonal pole ``lamp_h`` high, an arm ``lamp_arm_m`` over the road, the lamp head)."""
    top = PAVING_LIFT + STREET["pave_lift_m"] + 0.005
    out: dict = {}
    kerbs = [b for r in streets.get("kerbs") or [] for b in _run_boxes(r, terrain, STREET["kerb_w"],
                                                                        STREET["kerb_w"] / 2.0, top, 0.12)]
    if kerbs:
        out["kerb"] = geom2d.merge(kerbs)
    edgings = [b for r in streets.get("edgings") or [] for b in _run_boxes(r, terrain, STREET["edging_w"],
                                                                            -STREET["edging_w"] / 2.0, top - 0.002, 0.1)]
    if edgings:
        out["edging"] = geom2d.merge(edgings)
    lines = []
    for d in streets.get("dashes") or []:
        v, f = draped_faces(d, [], terrain, lift=PAVING_LIFT + 0.004)
        if f:
            lines.append((v, f))
    if lines:
        out["line"] = geom2d.merge(lines)
    lamps = []
    h, arm = STREET["lamp_h"], STREET["lamp_arm_m"]
    for lp in streets.get("lamps") or []:
        x, y = lp["at"]
        dx, dy = lp["arm"]
        gz = ground_z(terrain, x, y) + PAVING_LIFT + STREET["pave_lift_m"]
        ring = [(x + 0.065 * math.cos(math.radians(22.5 + 45 * k)), y + 0.065 * math.sin(math.radians(22.5 + 45 * k)))
                for k in range(8)]
        base = [(x + 0.11 * math.cos(math.radians(22.5 + 45 * k)), y + 0.11 * math.sin(math.radians(22.5 + 45 * k)))
                for k in range(8)]
        lamps.append(geom2d.prism(base, gz - 0.05, gz + 0.45))
        lamps.append(geom2d.prism(ring, gz + 0.45, gz + h))
        ang = math.degrees(math.atan2(dy, dx))
        lamps.append(geom2d.box((x + dx * arm / 2.0, y + dy * arm / 2.0, gz + h - 0.04), (arm + 0.06, 0.06, 0.06), ang))
        lamps.append(geom2d.box((x + dx * (arm - 0.12), y + dy * (arm - 0.12), gz + h - 0.12), (0.52, 0.22, 0.09), ang))
    if lamps:
        out["lamp"] = geom2d.merge(lamps)
    return out


# Fix round after P4b (17 Oct 2026; pod P4b, real03: a 33 x 15 m bungalow with 22 outside windows on a 6 m plot
# margin). The first pass kept none of its 122 candidates (window band 108, front zone 51, corner sightlines 36, path
# 6; a candidate counts for every filter that removes it), so the exterior showed a bare lawn and nothing said so.
#
# 26 Oct 2026 (real06; every real06 run: the judge's "the view out the window is a flat grey void", the GPU test's
# median pane saturation 0.063 < 0.065; Argus: "inferred trees: placed 0 of 3 (74 candidates; ... window 67 ...)").
# The cause: every candidate stood on one ring ``tree_inset`` inside the plot edge. On an inferred plot that ring is
# ``plot_margin`` - ``tree_inset`` = 3.5 m from the facade, and the band in front of every window (8 m out; the old
# relaxed pass: 4 m out plus the crown, 5.75 m) covers it wherever a facade has a window: real06 has windows on all
# four sides, so the window band, the front garden and the corner sightlines removed all 74 in both passes (the
# relaxed band still reached past the 6 m plot margin). The rule now places the planned trees where they keep a
# window's light and its straight view but are seen from the windows (``TREE_FRAMING``; a rule for every project):
# 1. ``strict``: the pass of before, unchanged (real02's two first-pass trees stay where they were);
# 2. ``framing``, when short: every point of a 1 m grid over the plot (``edge_inset_m`` inside its edge, so the plot's
#    corners and edges too) with the window rule only near the facade: the crown stays ``light_m`` clear of the
#    window and ``side_m`` beside it (the window's light), and off the window's straight-out strip nearer than
#    ``view_m`` (the view): a tree beside that strip frames the view instead of blocking it. The building, path,
#    corner-sightline and front-garden rules stay. Picked by the windows that see it (``windows_seeing``: in front of
#    the window, within ``seen_deg`` of its axis and ``seen_m``, no wall in between): first the candidate the most
#    windows without a tree yet see, then the most windows, then the one nearest ``frame_m`` from its nearest window;
# 3. ``beyond_plot``, when still short (the plot is too small): a neighbour's tree (``beyond_crown``, inferred
#    context) on ``beyond_rows`` rings ``beyond_m`` (+ ``beyond_row_m`` per row) outside the plot edge, clear of the
#    paths' continuation, the corner sightlines, the front and the windows' near zones, picked the same way.
# Every pass logs its candidates and its removals per filter (``stats["passes"]``); every tree says its pass
# (``placement``), the windows that see it (``seen_from``) and its distance to the nearest of them.
TREE_FRAMING = {"light_m": 2.5, "side_m": 1.0, "view_m": 6.0, "frame_m": 6.0, "seen_m": 25.0, "seen_deg": 55.0,
                "edge_inset_m": 1.0, "grid_m": 1.0, "grid_max": 4000, "beyond_m": 3.0, "beyond_row_m": 2.0,
                "beyond_rows": 2, "beyond_crown": 5.0}
TREE_FILTERS = ("building", "path", "sightline", "window", "front")
TREE_PASSES = ("strict", "framing", "beyond_plot")


def window_zone(p, window: dict, r: float, light_m: float, side_m: float, view_m: float = 0.0) -> Optional[str]:
    """Which near zone of an outside window a tree crown of radius ``r`` at ``p`` enters (pure; 26 Oct 2026):
    ``"light"`` when its trunk stands less than ``light_m`` + ``r`` in front of the window and less than the half
    width + ``side_m`` + ``r`` beside its axis (the crown nearer than ``light_m`` to the window, or beside it), ``"view"``
    when the crown covers the window's straight-out strip (less than the half width + ``r`` beside the axis) nearer
    than ``view_m`` + ``r``, else None. ``window``: ``{"centre", "outward", "opening": {"width"}}``. ``view_m`` 0
    is the band of the strict pass (``tree_window_reach`` / ``tree_window_side``)."""
    (cx, cy), (ox, oy) = window["centre"], window["outward"]
    dx, dy = p[0] - cx, p[1] - cy
    along, side = dx * ox + dy * oy, abs(dx * -oy + dy * ox)
    hw = float(window["opening"]["width"]) / 2.0
    if along <= 0.0:
        return None
    if along < light_m + r and side < hw + side_m + r:
        return "light"
    if along < view_m + r and side < hw + r:
        return "view"
    return None


def windows_seeing(p, windows: Sequence[dict], outline: Sequence, seen_m: float = TREE_FRAMING["seen_m"],
                   seen_deg: float = TREE_FRAMING["seen_deg"]) -> list[tuple[str, float]]:
    """The outside windows that see a tree at ``p`` (pure; 26 Oct 2026): ``[(window id, distance)]`` for every window
    whose outer face point (its centre ``half_t`` + 5 cm out) has ``p`` in front of it, within ``seen_deg`` of its
    outward axis and ``seen_m``, with no edge of the building ``outline`` between them."""
    out = []
    cos_max = math.cos(math.radians(seen_deg))
    n = len(outline)
    for k, w in enumerate(windows):
        (cx, cy), (ox, oy) = w["centre"], w["outward"]
        reach = float(w.get("half_t") or 0.1) + 0.05
        q = (cx + ox * reach, cy + oy * reach)
        dx, dy = p[0] - q[0], p[1] - q[1]
        dist = math.hypot(dx, dy)
        if dist < 1e-6 or dist > seen_m or (dx * ox + dy * oy) / dist < cos_max:
            continue
        if any(_segments_cross(q, p, outline[i], outline[(i + 1) % n]) for i in range(n)):
            continue
        out.append((str((w.get("opening") or {}).get("id") or w.get("id") or f"window_{k + 1}"), round(dist, 3)))
    return out


def path_corridor(path: dict, reach: float) -> list:
    """A path's polygon continued ``reach`` metres along its outward direction (pure; 26 Oct 2026): a tree beyond the
    plot edge keeps clear of the path's way on (the street or the neighbour's gate it leads to). A path without
    ``outward`` (a drawn one) is continued both ways along its oriented rectangle's long side."""
    poly = [(float(x), float(y)) for x, y in path["polygon"]]
    if len(poly) < 3:
        return poly
    if path.get("outward"):
        dirs = [(float(path["outward"][0]), float(path["outward"][1]))]
    else:
        u = geom2d.oriented_rectangle(poly)["u"]
        dirs = [u, (-u[0], -u[1])]
    pts = list(poly)
    for dx, dy in dirs:
        pts += [(x + dx * reach, y + dy * reach) for x, y in poly]
    return geom2d.convex_hull(pts)


def _ring_points(poly: Sequence, step: float) -> list[tuple[float, float]]:
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        k = max(1, int(G.distance(a, b) // step))
        for j in range(k + 1):
            p = G.point_along_segment(a, b, j / k)
            out.append((round(p[0], 6), round(p[1], 6)))
    return sorted(set(out))


def _grid_points(poly: Sequence, step: float) -> list[tuple[float, float]]:
    if len(poly) < 3:
        return []
    x0, y0, x1, y1 = G.bbox(poly)
    out = []
    nx, ny = int((x1 - x0) // step), int((y1 - y0) // step)
    for i in range(nx + 1):
        for j in range(ny + 1):
            p = (round(x0 + i * step, 6), round(y0 + j * step, 6))
            if G.point_in_polygon(p, poly) or geom2d.distance_to_polygon_edges(p, poly) < 1e-6:
                out.append(p)
    return sorted(set(out))


def building_cover(building: dict, outline: Sequence, outlines: Optional[dict] = None) -> list[list]:
    """27 Nov 2026 (audit fix round 4; a first floor's terrace hung over the open ground and two inferred trees stood
    up through it and through the roof): what the building covers from above, as polygons (pure): the ground outline,
    every level's own outline, the roof's outline and every outdoor space (balcony, terrace) of a level above the
    lowest level at or above the ground. A site tree never stands inside any of them."""
    out = []
    for poly in [outline] + list((outlines or {}).values()) + [((building.get("roof") or {}).get("outline") or [])]:
        if isinstance(poly, (list, tuple)) and len(poly) >= 3:
            out.append(geom2d.ccw([(float(p[0]), float(p[1])) for p in poly]))
    orders = {lv.get("id"): lv.get("order") for lv in building.get("levels") or [] if isinstance(lv, dict)}
    above = sorted(o for o in orders.values() if isinstance(o, (int, float)) and o >= 0)
    ground = above[0] if above else 0
    for s in (building.get("site") or {}).get("outdoor_spaces") or []:
        if not isinstance(s, dict) or len(s.get("polygon") or []) < 3:
            continue
        o = orders.get(s.get("level_id"))
        if isinstance(o, (int, float)) and o > ground:
            out.append(geom2d.ccw([(float(p[0]), float(p[1])) for p in s["polygon"]]))
    return out


COURTYARD_RE = re.compile(r"(?<![a-z])(?:avlu|courtyard|ic\s*bahce|atrium|innenhof|patio|cour\s+interieure)")
SKY_COVER_SHARE = 0.2           # a room of a level above covering this share of an open room roofs it over


def open_to_sky(building: dict) -> list[list]:
    """27 Nov 2026 (audit fix round 4b, defect 14: a drawn tree in an O-shaped house's courtyard was dropped as 'under
    the building', the cover being the levels' outer outlines): the parts of the building's cover open to the sky, as
    polygons (pure): the roof's openings (light wells, cut terraces, courtyards) and every open-air room
    (``outdoor.is_open_air``: a patio, terrace, light well ..., or a room named a courtyard, ``COURTYARD_RE``) that no
    room of a level above covers (``SKY_COVER_SHARE``), and the outdoor spaces of the ground level or below."""
    from shapely.geometry import Polygon as _P
    from wenart.blender import outdoor as OD
    fold = str.maketrans("ÇĞİÖŞÜçğıöşü", "CGIOSUcgiosu")     # Blender's Python: no wenart.building here

    out = []
    roof = building.get("roof") if isinstance(building.get("roof"), dict) else {}
    for o in roof.get("openings") or []:
        if isinstance(o, dict) and len(o.get("polygon") or []) >= 3:
            out.append(geom2d.ccw([(float(q[0]), float(q[1])) for q in o["polygon"]]))
    orders = {lv.get("id"): lv.get("order") for lv in building.get("levels") or [] if isinstance(lv, dict)}
    sky = OD.sky_room_ids(building)
    rooms = [r for r in building.get("rooms") or [] if isinstance(r, dict) and len(r.get("polygon") or []) >= 3]

    def shp(poly):
        try:
            g = _P([(float(q[0]), float(q[1])) for q in poly])
            return g if g.is_valid and g.area > 0 else g.buffer(0)
        except (TypeError, ValueError):
            return None
    for r in rooms:
        words = (f"{r.get('room_type') or ''} {r.get('label') or ''} {r.get('name') or ''}").translate(fold).lower()
        if not (OD.is_open_air(r, sky) or COURTYARD_RE.search(words)):
            continue
        k = orders.get(r.get("level_id"))
        g = shp(r["polygon"])
        if g is None or g.is_empty or not isinstance(k, (int, float)):
            continue
        covered = False
        for q in rooms:
            kq = orders.get(q.get("level_id"))
            if q is r or not isinstance(kq, (int, float)) or kq <= k or OD.is_open_air(q, sky):
                continue
            gq = shp(q["polygon"])
            if gq is not None and not gq.is_empty and g.intersection(gq).area >= SKY_COVER_SHARE * g.area:
                covered = True
                break
        if not covered:
            out.append(geom2d.ccw([(float(q[0]), float(q[1])) for q in r["polygon"]]))
    above = sorted(o for o in orders.values() if isinstance(o, (int, float)) and o >= 0)
    ground = above[0] if above else 0
    for sp in (building.get("site") or {}).get("outdoor_spaces") or []:
        if not isinstance(sp, dict) or len(sp.get("polygon") or []) < 3:
            continue
        o = orders.get(sp.get("level_id"))
        if not isinstance(o, (int, float)) or o <= ground:
            out.append(geom2d.ccw([(float(q[0]), float(q[1])) for q in sp["polygon"]]))
    return out


def trees_clear_of_cover(trees: Sequence[dict], cover: Sequence, open_sky: Sequence = ()) -> tuple[list[dict], list[dict]]:
    """27 Nov 2026 (audit fix round 4): ``(kept, dropped)`` of the site's trees: an inferred tree whose trunk stands
    inside the building's cover (``building_cover``: its footprint, a roof's outline, an upper terrace) is dropped,
    with the reason (pure; a placement error). 27 Nov 2026 (audit fix round 4b, defect 14): a point open to the sky
    (``open_to_sky``: a courtyard, a light well, a cut terrace) is not covered; a DRAWN tree is never dropped: one in
    the cover is kept as drawn with ``review`` (the reason; the drawing and the building disagree, listed)."""
    kept, dropped = [], []
    for t in trees:
        c = t.get("center") if isinstance(t, dict) else None
        hit = None
        if c and len(c) >= 2:
            pt = (float(c[0]), float(c[1]))
            hit = next((k for k, poly in enumerate(cover) if G.point_in_polygon(pt, poly)), None)
            if hit is not None and any(G.point_in_polygon(pt, h) for h in open_sky or ()):
                hit = None
        if hit is None:
            kept.append(t)
            continue
        where = (f"tree {t.get('id')} at ({float(c[0]):.2f}, {float(c[1]):.2f}) stands inside the building's cover (its "
                 f"footprint, a roof's outline or an upper terrace)")
        if tree_drawn(t):
            kept.append(dict(t, review=f"{where}: a drawn tree, kept as drawn and listed for review (the drawing and "
                                       f"the building disagree: a courtyard or an open room not read, or a misread "
                                       f"symbol)"))
            continue
        dropped.append(dict(t, dropped_reason=f"{where}: no inferred site tree stands under the building (dropped)"))
    return kept, dropped


def tree_drawn(t: dict) -> bool:
    """A site tree read from the drawings (not one the site inferred; pure)."""
    return not (t.get("inferred") is True or str(t.get("source") or "") in ("inferred", "assumed")
                or t.get("placement") is not None)


def place_trees(plot: Sequence, outline: Sequence, paths: Sequence[dict], windows: Sequence[dict], main: dict,
                count: int, stats: Optional[dict] = None, cover: Sequence = ()) -> list[dict]:
    """Up to ``count`` inferred trees (pure; docs/milestone11.md §1.1 E11). The ``strict`` pass: candidates every
    ``tree_step`` along the plot edges ``tree_inset`` inside; a candidate is kept ``tree_from_building`` clear of the
    building, ``tree_from_path`` of every path, out of the band in front of every outside window (``tree_window_reach``
    out, its width + ``tree_window_side`` on each side), off the corner views' lines of sight and out of the front
    garden (nothing nearer the main facade's side than ``front_zone_extra`` behind its face, so the frontal and corner
    views of the entrance stay open); picked greedily, beside the side facades first (nearest their middle), then
    behind the building, at least ``tree_spacing`` apart. Each tree is site decor ``{"id", "kind": "tree", "center",
    "size", "inferred": true, "reason", "placement", "seen_from", "window_distance_m"}``.

    26 Oct 2026 (real06, ``TREE_FRAMING``; the comment above): when the strict pass places fewer than ``count``, the
    ``framing`` pass (a grid over the plot, the window rule near the facade only, picked by the windows that see the
    tree) and then the ``beyond_plot`` pass (a neighbour's tree just beyond the plot edge, ``context: true``) add trees
    up to ``count``. ``stats`` (a dict, filled when given): ``candidates``, ``removed`` (per filter of
    ``TREE_FILTERS``, the strict pass's removals; one candidate can count for several), ``spacing``, ``placed_first``,
    ``relaxed`` (the framing pass ran), ``placed_relaxed`` (its trees), ``beyond`` / ``placed_beyond``, ``placed``,
    ``count``, ``top_filter`` (the strict pass's filter that removed the most, None when none), ``passes`` (per pass:
    ``name``, ``ran``, ``candidates``, ``removed``, ``kept``, ``placed``), ``windows`` and ``windows_seeing`` (the
    windows that see a placed tree)."""
    st = stats if stats is not None else {}
    st.update(candidates=0, removed={k: 0 for k in TREE_FILTERS}, spacing=0, placed_first=0, relaxed=False,
              placed_relaxed=0, beyond=False, placed_beyond=0, placed=0, count=max(0, int(count)), top_filter=None,
              passes=[], windows=len(windows), windows_seeing=0)
    if count <= 0 or len(plot) < 3 or len(outline) < 3:
        return []
    inner = geom2d.offset_polygon(plot, INFERRED["tree_inset"])
    if len(inner) < 3:
        return []
    cfg = TREE_FRAMING
    md = main["direction"]
    proj = [p[0] * md[0] + p[1] * md[1] for p in outline]
    across = [p[0] * -md[1] + p[1] * md[0] for p in outline]
    front_edge = max(proj)
    r = INFERRED["tree_crown"] / 2.0
    # the lines of sight of the corner views (exterior.plan_exterior, E14): from every corner of the outline's
    # rectangle, sightline_deg off each of its two facades
    rect = geom2d.oriented_rectangle(outline)
    sightlines = []
    for c in geom2d.rectangle_corners(rect):
        su = 1.0 if (c[0] - rect["center"][0]) * rect["u"][0] + (c[1] - rect["center"][1]) * rect["u"][1] > 0 else -1.0
        sv = 1.0 if (c[0] - rect["center"][0]) * rect["v"][0] + (c[1] - rect["center"][1]) * rect["v"][1] > 0 else -1.0
        n1 = (rect["u"][0] * su, rect["u"][1] * su)
        n2 = (rect["v"][0] * sv, rect["v"][1] * sv)
        ang = math.radians(INFERRED["sightline_deg"])
        for a, b in ((n1, n2), (n2, n1)):
            d = (math.cos(ang) * a[0] + math.sin(ang) * b[0], math.cos(ang) * a[1] + math.sin(ang) * b[1])
            sightlines.append((tuple(c), (c[0] + d[0] * INFERRED["sightline_m"], c[1] + d[1] * INFERRED["sightline_m"])))
    path_polys = [q["polygon"] for q in paths]

    def failed(p, rr: float, light_m: float, side_m: float, view_m: float, ways: Sequence) -> list[str]:
        """The filters of ``TREE_FILTERS`` that remove a crown of radius ``rr`` at ``p`` with these window zones."""
        out = []
        if G.point_in_polygon(p, outline) or geom2d.distance_to_polygon_edges(p, outline) < INFERRED["tree_from_building"] \
                or any(G.point_in_polygon(p, q) or geom2d.distance_to_polygon_edges(p, q) < rr for q in cover):
            # 27 Nov 2026 (audit fix round 4): the crown also stays clear of the whole cover (upper terraces, the roof)
            out.append("building")
        if any(G.point_in_polygon(p, q) or geom2d.distance_to_polygon_edges(p, q) < INFERRED["tree_from_path"]
               for q in ways):
            out.append("path")
        if any(G.point_segment_distance(p, a, b) < rr + INFERRED["tree_sightline"] for a, b in sightlines):
            out.append("sightline")                   # the corner views stay open (E14)
        if any(window_zone(p, w, rr, light_m, side_m, view_m) for w in windows):
            out.append("window")
        if p[0] * md[0] + p[1] * md[1] > front_edge - INFERRED["front_zone_extra"]:
            out.append("front")                       # the front garden and the entrance views stay open
        return out

    def tree(p, crown: float, placement: str, reason: str, seen: Sequence) -> dict:
        t = {"id": f"tree_inferred_{len(out) + 1}", "kind": "tree", "center": [p[0], p[1]], "size": [crown, crown],
             "inferred": True, "reason": reason, "placement": placement,
             "seen_from": sorted({s[0] for s in seen}),
             "window_distance_m": round(min(s[1] for s in seen), 3) if seen else None}
        if placement == "beyond_plot":
            t["context"] = True
        return t

    out: list[dict] = []
    # 1. the strict pass (unchanged)
    cands = _ring_points(inner, INFERRED["tree_step"])
    st["candidates"] = len(cands)
    keep = []
    for p in cands:
        why = failed(p, r, INFERRED["tree_window_reach"], INFERRED["tree_window_side"], 0.0, path_polys)
        for k in why:
            st["removed"][k] += 1
        if why:
            continue
        pm = p[0] * md[0] + p[1] * md[1]
        pa = p[0] * -md[1] + p[1] * md[0]
        # beside the side facades first (nearest their middle), then behind the building
        rank = 0 if (pa < min(across) or pa > max(across)) else 1
        keep.append((rank, round(abs(pm - (min(proj) + max(proj)) / 2.0), 6) if rank == 0 else round(pm, 6), p))
    keep.sort()
    for _rank, _key, p in keep:
        if len(out) >= count:
            break
        if all(G.distance(p, t["center"]) >= INFERRED["tree_spacing"] for t in out):
            out.append(tree(p, INFERRED["tree_crown"], "strict", "no site plan: a tree clear of the windows, the paths "
                            "and the front garden (inferred, docs/milestone11.md §1.1 E11)",
                            windows_seeing(p, windows, outline)))
        else:
            st["spacing"] += 1
    st["placed_first"] = len(out)
    st["passes"].append({"name": "strict", "ran": True, "candidates": len(cands), "removed": dict(st["removed"]),
                         "kept": len(keep), "placed": len(out)})

    def by_windows(name: str, points: list, rr: float, crown: float, ways: Sequence, reason) -> int:
        """A pass of the framing rule over ``points``: the window zones near the facade only, the candidates picked
        by the windows that see them (most windows without a tree first). Returns the trees it placed."""
        rec = {"name": name, "ran": True, "candidates": len(points), "removed": {k: 0 for k in TREE_FILTERS},
               "kept": 0, "placed": 0}
        st["passes"].append(rec)
        kept = []
        for p in points:
            why = failed(p, rr, cfg["light_m"], cfg["side_m"], cfg["view_m"], ways)
            for k in why:
                rec["removed"][k] += 1
            if not why:
                kept.append((p, windows_seeing(p, windows, outline)))
        rec["kept"] = len(kept)
        before = len(out)
        while len(out) < count:
            served = {w for t in out for w in t.get("seen_from") or []}
            best, best_key = None, None
            for p, seen in kept:
                if any(G.distance(p, t["center"]) < INFERRED["tree_spacing"] for t in out):
                    continue
                ids = {s[0] for s in seen}
                near = min((s[1] for s in seen), default=1e9)
                key = (len(ids - served), len(ids), -round(abs(near - cfg["frame_m"]), 6))
                if best_key is None or key > best_key:
                    best, best_key = (p, seen), key
            if best is None:
                break
            out.append(tree(best[0], crown, name, reason(best[1]), best[1]))
        rec["placed"] = len(out) - before
        return rec["placed"]

    def seen_text(seen: Sequence) -> str:
        if not seen:
            return "seen from no window"
        ids = sorted({s[0] for s in seen})
        return (f"seen from {len(ids)} window(s) ({', '.join(ids[:4])}{', ...' if len(ids) > 4 else ''}), "
                f"{min(s[1] for s in seen):.1f} m from the nearest")

    # 2. the framing pass: a grid over the plot, the window rule near the facade only
    if len(out) < count:
        st["relaxed"] = True
        first = st["placed_first"]
        edge = geom2d.offset_polygon(plot, cfg["edge_inset_m"])
        # a large drawn plot gets a coarser grid (at most about grid_max points)
        step = max(cfg["grid_m"], math.sqrt(abs(G.polygon_area(edge)) / cfg["grid_max"]) if len(edge) >= 3 else 0.0)
        grid = _grid_points(edge, step)
        st["placed_relaxed"] = by_windows(
            "framing", grid, r, INFERRED["tree_crown"], path_polys,
            lambda seen: (f"no site plan: a tree that frames the windows' view ({seen_text(seen)}); its crown keeps "
                          f"{cfg['light_m']:g} m clear of every window and off their straight view within "
                          f"{cfg['view_m']:g} m; the strict pass placed {first} of {int(count)} "
                          f"(inferred, docs/milestone11.md §1.1 E11; 26 Oct 2026)"))
    # 3. beyond the plot: a neighbour's tree, inferred context
    if len(out) < count:
        st["beyond"] = True
        rb = cfg["beyond_crown"] / 2.0
        rows = [cfg["beyond_m"] + k * cfg["beyond_row_m"] for k in range(int(cfg["beyond_rows"]))]
        ring = sorted({p for d in rows for p in _ring_points(geom2d.offset_polygon(plot, -d), cfg["grid_m"])})
        ways = [path_corridor(q, max(rows) + rb + INFERRED["tree_from_path"]) for q in paths]
        st["placed_beyond"] = by_windows(
            "beyond_plot", ring, rb, cfg["beyond_crown"], ways,
            lambda seen: (f"the plot leaves no room for {int(count)} trees: a neighbour's tree just beyond the plot "
                          f"edge ({seen_text(seen)}; inferred context, 26 Oct 2026)"))
    else:
        st["passes"].append({"name": "beyond_plot", "ran": False, "candidates": 0,
                             "removed": {k: 0 for k in TREE_FILTERS}, "kept": 0, "placed": 0})
    if not st["relaxed"]:
        st["passes"].insert(1, {"name": "framing", "ran": False, "candidates": 0,
                                "removed": {k: 0 for k in TREE_FILTERS}, "kept": 0, "placed": 0})
    st["placed"] = len(out)
    st["windows_seeing"] = len({w for t in out for w in t["seen_from"]})
    top = max(TREE_FILTERS, key=lambda k: st["removed"][k])
    st["top_filter"] = top if st["removed"][top] > 0 else None
    return out


def trees_record(stats: dict) -> tuple[dict, Optional[str]]:
    """``(assumed entry, warning or None)`` of ``place_trees``' ``stats`` (pure; fix round after P4b, 17 Oct 2026):
    every build that infers trees lists ``inferred trees: placed k of n`` with the filter that removed the most
    candidates of the strict pass and what the framing and beyond-plot passes did (26 Oct 2026; CLAUDE.md: everything
    inferred is listed; P4b's real03 got 0 of 3 in silence); a warning when fewer than asked are placed."""
    removed = ", ".join(f"{k} {v}" for k, v in stats["removed"].items() if v) or "none"
    text = (f"inferred trees: placed {stats['placed']} of {stats['count']} ({stats['candidates']} candidates; "
            f"removed by {removed}; most by {stats['top_filter'] or 'none'}")
    passes = {p["name"]: p for p in stats.get("passes") or []}
    for name, what in (("framing", "the framing pass (the window rule near the facade only)"),
                       ("beyond_plot", "the beyond-plot pass (a neighbour's garden)")):
        p = passes.get(name)
        if p and p.get("ran"):
            gone = ", ".join(f"{k} {v}" for k, v in p["removed"].items() if v) or "none"
            text += f"; {what} placed {p['placed']} of {p['candidates']} candidates (removed by {gone})"
    if stats.get("placed"):
        text += f"; seen from {stats.get('windows_seeing', 0)} of {stats.get('windows', 0)} windows"
    text += ")"
    entry = {"field": "trees", "value": stats["placed"], "reason": text}
    return entry, (text if stats["placed"] < stats["count"] else None)


def space_paths(spaces: Sequence[dict]) -> tuple[list[dict], dict]:
    """``(entrances, steps)`` for ``entrance_paths`` of the labelled outdoor spaces with doors onto them and a flight
    down to the ground (pure; 26 Oct 2026): the path starts at the foot of the space's flight (its drawn place, else
    the steps edge's middle) in the edge's outward direction, for all the space's doors."""
    ents, steps = [], {}
    for pf in spaces:
        doors = list((pf.get("space") or {}).get("doors") or [])
        i = pf.get("steps_edge")
        poly = pf.get("polygon") or []
        if not doors or i is None or pf.get("elevated") or pf.get("steps_dir") == "up" or len(poly) < 3:
            continue
        a, b = poly[i], poly[(i + 1) % len(poly)]
        length = G.distance(a, b)
        if length <= 1e-6:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        out = (uy, -ux)
        at = pf.get("steps_at")
        mid = G.segment_midpoint(a, b)
        if at:
            t = (at["point"][0] - a[0]) * ux + (at["point"][1] - a[1]) * uy
            mid = (a[0] + ux * t, a[1] + uy * t)
        drop = float((pf.get("edge_drops") or {}).get(i, pf.get("drop_m") or 0.3))
        count = max(1, int(math.ceil(drop / PLATFORM["step_rise"] - 1e-9)))
        tread = float((at or {}).get("tread") or PLATFORM["step_tread"])
        if at and int(at.get("treads") or 0) + 1 > 1 and drop / (int(at["treads"]) + 1) <= DRAWN_RISER_MAX_M:
            count = int(at["treads"]) + 1
        ents.append({"opening_id": pf["id"], "outward": out, "centre": mid, "width": PLATFORM["step_width"]})
        steps[pf["id"]] = {"opening_id": pf["id"], "end": count * tread, "face": mid, "doors": doors, "blocks": []}
    return ents, steps


def inferred_site(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
                  outlines: Optional[dict], plot: Sequence, plot_source: str, options: dict,
                  drawn_trees: bool, spaces: Sequence[dict] = (), stops: Sequence[dict] = (),
                  street: Optional[dict] = None, main: Optional[dict] = None) -> dict:
    """What the build adds where the documents are silent (pure; docs/milestone11.md §1.1 E11, §7, CLAUDE.md
    evidence rules: every item ``inferred`` and listed): the plot (``inferred_plot`` when none is drawn), the
    entrances with their steps, the paths, the boundary (hedge or fence on an inferred plot), the trees (when
    none is drawn). ``options``: ``overrides.site_options``. Returns ``{"plot", "plot_inferred", "main",
    "entrances", "steps", "paths", "boundary", "trees", "assumed", "warnings", "tree_stats"}``. Fix round after P4b
    (17 Oct 2026): when it infers trees, ``assumed`` gets ``trees_record``'s entry (placed k of n, the filters) and
    ``warnings`` its warning when fewer than asked are placed; ``tree_stats`` keeps ``place_trees``' stats.
    26 Oct 2026: the steps come from ``entrance_layout`` (a shared platform is one ``steps`` record with its
    ``members``; ``entrance_groups`` lists the groups; the members get no path of their own).
    13 Dec 2026 (looks round L3): ``street`` (``street_side``, the street inferred where no drive or street is drawn)
    is returned as ``street``, and an entrance whose straight way out does not meet the street's plot edge gets a path
    round the building to it (``street_paths``; ``routed``), and an entrance on the street's side that cannot be reached
    (a door high over the ground with no flight) is a finding (``unreachable``, ``warnings``). ``main``: the one
    main-facade decision of ``site_plan`` (``main_facade``; computed here when not given)."""
    out = {"plot": list(plot), "plot_inferred": False, "main": None, "entrances": [], "steps": [], "paths": [],
           "boundary": [], "trees": [], "assumed": [], "warnings": [], "tree_stats": None, "entrance_groups": [],
           "pads": [], "street": street, "unreachable": [], "conflicts": []}
    if len(outline) < 3:
        return out
    if not plot:
        out["plot"] = inferred_plot(outline)
        out["plot_inferred"] = True
        out["assumed"].append({"field": "plot", "value": [[round(x, 3), round(y, 3)] for x, y in out["plot"]],
                               "reason": f"no site plan: the plot is the outline's rectangle + "
                                         f"{INFERRED['plot_margin']:g} m (inferred)"})
    out["main"] = main or main_facade(building, levels, terrain, outline, outlines)
    ents = entrances(building, levels, terrain, outline, outlines)
    # 13 Dec 2026 (S5, review 3): a below-ground main entrance with a drawn way down (way_down_unbuilt) is seen by the main
    # facade (``ents``: the main-facade decision above, the ground conflicts and the street's reachability finding below); the
    # steps, paths, forecourt and rails come from ``built``, which leaves it out until the way down is built (merge round M2:
    # this comment said the paths saw it)
    built = [e for e in ents if not e.get("way_down_unbuilt")]
    for e in ents:
        if e.get("way_down_unbuilt"):
            way = (e.get("record") or {}).get("reached_by") or "way down"      # the entrance record's own word: a ramp or a flight
            out["warnings"].append(f"no steps, path or forecourt at {e['opening_id']}: its drawn way down ({way}) is not built "
                                   f"(S5)")
    # 13 Dec 2026 (review pass 2 of L3, S1): a door whose level (the reading's entrance mark) lies far from the terrain at its
    # face is a reading conflict: a finding naming both, and no path, forecourt or street goes to it
    out["conflicts"] = [c for c in (ground_conflict(e, terrain) for e in ents) if c is not None]
    for c in out["conflicts"]:
        out["warnings"].append(c["reason"])
        out["assumed"].append({"field": f"entrance_conflict:{c['opening_id']}", "value": c["gap"], "reason": c["reason"]})
    bad = {c["opening_id"] for c in out["conflicts"]}
    # 30 Oct 2026 (lesson UL203): a flush entrance gets a step up into the house (or a level threshold), unless the
    # documents give its level
    for e in built:
        th = entrance_threshold(e, building)
        if th is not None:
            e["threshold"] = th
            if th["kind"] == "keep":
                out["assumed"].append({"field": f"threshold:{e['opening_id']}", "value": "as drawn",
                                       "reason": th["reason"]})
    out["entrances"] = [{k: (list(v) if isinstance(v, tuple) else v) for k, v in e.items()} for e in ents]
    if street is not None:
        # 13 Dec 2026 (looks round L3): an entrance on the street's side that cannot be reached is a finding, never silence
        ring = geom2d.ccw(out["plot"])
        side = _edge_of(ring, street["edge_a"], street["edge_b"])
        for e in ents:
            hit = _ray_to_edge(tuple(e["centre"]), tuple(e["outward"]), ring)
            if reaches_ground(e, terrain) or hit is None or hit[1] != side:
                continue
            if e["opening_id"] in bad:        # its own finding (``conflicts``) says why
                out["unreachable"].append({"opening_id": e["opening_id"], "rise": round(float(e["rise"]), 3), "onto": None,
                                           "reason": next(c["reason"] for c in out["conflicts"]
                                                          if c["opening_id"] == e["opening_id"])})
                continue
            onto = (e.get("record") or {}).get("onto")
            why = (f"entrance {e['opening_id']} faces the street but its threshold stands {float(e['rise']):.2f} m over "
                   f"the ground{f' (it opens onto {onto})' if onto else ''} and no flight leads down: it cannot be "
                   f"reached from the street (visitor check Q9, entrances; {INFERRED_STREET_RULE}; inferred)")
            out["unreachable"].append({"opening_id": e["opening_id"], "rise": round(float(e["rise"]), 3), "onto": onto,
                                       "reason": why})
            out["warnings"].append(why)
            out["assumed"].append({"field": f"entrance_unreachable:{e['opening_id']}", "value": round(float(e["rise"]), 3),
                                   "reason": why})
        if ents and not any(reaches_ground(e, terrain) for e in ents):
            why = ("no entrance door reaches the ground: the street leads to no door (visitor check Q9, entrances; "
                   f"{INFERRED_STREET_RULE}; inferred)")
            out["warnings"].append(why)
            out["assumed"].append({"field": "entrance_unreachable", "value": None, "reason": why})
        # a building with no door read at all is a reading finding already, not a Q9 one (review pass 2 of L3, B2)
        if not ents and any(isinstance(o, dict) and o.get("type") == "door" for o in building.get("openings") or []):
            why = (f"no entrance door is drawn at grade: the street at the {street['axis']} edge leads to no door "
                   f"(visitor check Q9, entrances; {INFERRED_STREET_RULE}; inferred)")
            out["warnings"].append(why)
            out["assumed"].append({"field": "entrance_unreachable", "value": None, "reason": why})
    # 26 Oct 2026 (real06): the entrances are laid out together: doors whose steps would meet share one platform and
    # one flight, a ramp keeps clear of the other doors (entrance_layout)
    layout = entrance_layout(built, outline)
    steps = layout["steps"]
    out["steps"] = [s for s in steps.values() if s["blocks"] or s.get("solution") == "drive"]   # a drive: a ramp only
    out["entrance_groups"] = layout["groups"]
    for s in out["steps"]:
        if s.get("solution") == "drive":
            # 12 Nov 2026 (round-2 review, CODE-A9 / BP6): a drive is listed as a drive, never as 'a landing and steps'
            rp = s.get("ramp") or {}
            out["assumed"].append({"field": f"drive:{s['opening_id']}",
                                   # 19 Nov 2026 (review A3, A3FC-5 (2): real07's drive read 3.421 m for 3.70 m: its
                                   # shift is off the middle): the width between its two sides
                                   "value": {"rise": s.get("drive_rise"), "length": rp.get("length"),
                                             "slope": rp.get("slope"),
                                             "width": round(float((rp.get("s") or [0, 0])[-1])
                                                            - float((rp.get("s") or [0, 0])[0]), 3)},
                                   "reason": s.get("reason") or "a garage door's drive (inferred)"})
            continue
        if s.get("step_up") or s.get("level_threshold"):
            out["assumed"].append({"field": f"threshold:{s['opening_id']}",
                                   "value": "step_up" if s.get("step_up") else "level_threshold",
                                   "reason": s.get("reason") or (s.get("step_up") or s["level_threshold"])["reason"]})
            continue
        what = (f"a platform for doors {', '.join(s['doors'])} and {s['count']} steps" if s.get("members")
                else f"a landing and {s['count']} steps")
        out["assumed"].append({"field": f"steps:{s['opening_id']}", "value": s["count"],
                               "reason": f"entrance door {s['rise'] * (s['count'] + 1):.2f} m above the ground: "
                                         f"{what} of {s['rise']:.3f} m (inferred)"})
    out["pads"] = entrance_pads(out["steps"])          # UL203: the ground graded down to the landings
    out["assumed"] += layout["assumed"]
    out["warnings"] += layout["warnings"]
    if options.get("path", True):
        # 26 Oct 2026: a door onto a labelled outdoor space (its record's ``onto``) has no path of its own: the
        # space's path starts at the foot of its flight (space_paths)
        onto = {d for pf in spaces for d in (pf.get("space") or {}).get("doors") or []}
        own = [e for e in built if e["opening_id"] not in layout["members"] and e["opening_id"] not in onto
               and e["opening_id"] not in bad and not (e.get("record") or {}).get("onto")]
        extra, extra_steps = space_paths(spaces)
        # 30 Oct 2026 (lesson UL129): a path ends at the surface it arrives at, before a building in its way
        dropped: list = []
        every, all_steps = own + extra, {**steps, **extra_steps}
        routed_ents = []
        if street is not None:
            ring = geom2d.ccw(out["plot"])
            to_street = _edge_of(ring, street["edge_a"], street["edge_b"])
            straight = []
            for e in every:
                st = all_steps.get(e["opening_id"]) or {"end": 0.0, "face": e["centre"]}
                hit = _ray_to_edge(st.get("path_face") or st["face"], tuple(st.get("path_dir") or e["outward"]), ring)
                if st.get("solution") == "drive" or (hit is not None and hit[1] == to_street):
                    straight.append(e)               # a drive, or a door that faces the street: straight out
                else:
                    routed_ents.append(e)
            every = straight
        out["paths"] = entrance_paths(every, all_steps, out["plot"], stops=stops, dropped=dropped)
        if routed_ents:
            around = [outline] + [q for q in (outlines or {}).values() if len(q or []) >= 3] \
                + [s["polygon"] for s in stops if s.get("kind") == "building"]
            out["paths"] += street_paths(routed_ents, all_steps, out["plot"], street, around,
                                         stops=[s for s in stops if s.get("kind") != "building"], dropped=dropped,
                                         terrain=terrain)
        for p in out["paths"]:
            end = p.get("ends_at")
            out["assumed"].append({"field": f"path:{','.join(p['opening_ids'])}", "value": p["length"],
                                   # 19 Nov 2026 (review A3, A3FC-5 (3)): a drive's continuation says so
                                   "reason": (f"a paved path of {p['length']:.1f} m from the entrance round the building "
                                              f"to the street's pavement ({INFERRED_STREET_RULE}; inferred)"
                                              if p.get("routed") and not end else
                                              f"the drive continued at its width ({float(p.get('width') or 0):.2f} m) to "
                                              if p.get("kind") == "drive" else "a paved path from the entrance to "
                                              + (f"the {end['id']} it arrives at" if end and end["kind"] == "surface"
                                                 else f"the front of {end['id']} (it never runs into a building)"
                                                 if end else "the plot edge") + " (inferred)")})
        facing = {e["opening_id"] for e in every} if street is not None else set()
        for d in dropped:
            if street is not None and not d.get("finding") and facing & set(d["opening_ids"]):
                # a door that faces the street and gets no path is a finding, never silence (visitor check Q9)
                d["finding"] = True
                d["reason"] += (f"; {', '.join(d['opening_ids'])} faces the street and no path leads from the street to "
                                f"it (visitor check Q9, entrances; {INFERRED_STREET_RULE})")
            out["assumed"].append({"field": f"path:{','.join(d['opening_ids'])}", "value": None, "reason": d["reason"]})
            if d.get("finding"):
                out["warnings"].append(d["reason"])
        out["paths_dropped"] = dropped
    kind = options.get("fence", "hedge")
    if out["plot_inferred"] and kind in ("hedge", "fence"):
        # 30 Oct 2026 (lesson UL198): a drive crossing the plot's edge leaves an opening in the boundary for the cars
        out["boundary"] = boundary_segments(out["plot"], list(out["paths"]) + [s for s in stops if s.get("road")],
                                            kind)
        out["assumed"].append({"field": "boundary", "value": kind,
                               "reason": f"no site plan: a low {kind} on the inferred plot boundary (inferred)"})
    if not drawn_trees:
        windows = outer_openings(building, levels, outline, outlines, kinds=("window",))
        stats: dict = {}
        out["trees"] = place_trees(out["plot"], outline, out["paths"], windows, out["main"],
                                   int(options.get("trees", 3)), stats=stats,
                                   cover=building_cover(building, outline, outlines))
        if stats.get("count"):                    # fix round after P4b: never a silent 0 (trees_record)
            entry, warning = trees_record(stats)
            out["assumed"].append(entry)
            if warning:
                out["warnings"].append(warning)
            out["tree_stats"] = stats
    return out


# --------------------------------------------------------------------------
# Milestone 13 (T6): hedges, platforms, pools v2, the backdrop and the haze (pure)
# --------------------------------------------------------------------------

# The A/B switches of scripts/jobs/site_ab.sh (docs/milestone13.md §13.3): WENART_SITE_VARIANT = all (the default
# build: everything on) | base (every lever off: the Milestone 12 site layout, but the trees keep the Milestone 13
# crown-class heights and are leaf-card trees, never the Milestone 12 ellipsoid: CLAUDE.md "never a primitive") |
# one lever on. 1 Nov 2026 (UL248, UL249): ``landscape``, the planted banks, beds, edges, planters and lights
# (wenart.blender.landscape; the terrain is never paved whatever the levers).
SITE_LEVERS = ("hedge", "instances", "sapling", "platforms", "pools", "sky", "landscape")
SITE_VARIANT_ENV = "WENART_SITE_VARIANT"


def site_levers(variant: Optional[str] = None) -> dict:
    """``{lever: bool}`` of a site variant (pure): ``None`` reads ``WENART_SITE_VARIANT``; unset, ``all`` or ``""``
    turn every lever on; ``base`` / ``none`` turn every lever off; a lever name turns that one on; several names
    joined by ``+`` turn those on. An unknown name raises ValueError."""
    import os

    v = (os.environ.get(SITE_VARIANT_ENV, "") if variant is None else str(variant or "")).strip().lower()
    if v in ("", "all"):
        return {k: True for k in SITE_LEVERS}
    if v in ("base", "none"):
        return {k: False for k in SITE_LEVERS}
    names = [x for x in v.split("+") if x]
    unknown = [x for x in names if x not in SITE_LEVERS]
    if unknown:
        raise ValueError(f"{SITE_VARIANT_ENV} {v!r}: unknown lever {unknown}; one of {SITE_LEVERS}, all, base")
    return {k: k in names for k in SITE_LEVERS}


HEDGE_DEFAULT_HEIGHT_M = 1.2


def hedges_of(building: dict, climate: str = "temperate", detect: bool = True) -> tuple[list[dict], set]:
    """``(hedges, symbol_ids)`` of the building (pure; Milestone 13 T6): the ``site.hedges`` the sheets stage wrote
    (``wenart.sheets.exterior.hedge_rows``, ``build`` not false), else, with ``detect``, the same detector over the
    site decor's tree symbols (the committed real04 building carries 100 single trees in four rows). Every hedge:
    ``id``, ``polyline``, ``width_m``, ``height_m``, ``height_class``, ``species`` (named, else inferred by the
    climate: ``species_inferred``), ``inferred``, ``evidence``, ``source`` (``site.hedges`` | ``decor_rows``);
    ``symbol_ids`` are the decor ids of the symbols a hedge took (no longer single trees)."""
    from wenart.blender.vegetation import hedge_height_class, hedge_rows, HEDGE_HEIGHT_M

    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    out, taken = [], set()
    drawn = [h for h in site.get("hedges") or [] if isinstance(h, dict) and h.get("build", True) is not False
             and len(h.get("polyline") or []) >= 2]
    if drawn:
        for k, h in enumerate(drawn):
            width = float(h.get("width_m") or 0.7)
            cls = h.get("height_class") or hedge_height_class(width / 2.0)
            height = float(h.get("height_m") or HEDGE_HEIGHT_M.get(cls, HEDGE_DEFAULT_HEIGHT_M))
            rec = {"id": str(h.get("id") or f"hedge_{k + 1:03d}"), "polyline": [[float(x), float(y)] for x, y in h["polyline"]],
                   "width_m": width, "height_m": height, "height_class": cls,
                   "species": h.get("species") or species_for(cls, climate, kind="hedge"),
                   "species_inferred": not h.get("species"), "inferred": bool(h.get("inferred", True)),
                   "evidence": list(h.get("evidence") or []), "source": "site.hedges",
                   "symbol_ids": list(h.get("symbol_ids") or []), "reason": h.get("reason") or "site.hedges"}
            out.append(rec)
            taken |= set(rec["symbol_ids"])
        return out, taken
    if not detect:
        return [], set()
    trees = [d for d in site.get("decor") or [] if isinstance(d, dict) and d.get("kind") == "tree"
             and d.get("build", True) is not False]
    for k, row in enumerate(hedge_rows(trees)):
        ids = row["symbol_ids"]
        taken |= set(ids)
        ev = []
        for i in row["symbol_indices"][:3]:
            ev += [dict(e, rule="site_hedge_symbol") for e in (trees[i].get("evidence") or [])[:1]]
        out.append({"id": f"hedge_{k + 1:03d}", "polyline": row["polyline"], "width_m": row["width_m"],
                    "height_m": row["height_m"], "height_class": row["height_class"],
                    "species": species_for(row["height_class"], climate, kind="hedge"), "species_inferred": True,
                    "inferred": True, "evidence": ev, "source": "decor_rows", "symbol_ids": ids,
                    "reason": f"{row['count']} drawn tree symbols of radius {row['radius_m']:.2f} m at a pitch of "
                              f"{row['pitch_m']:.2f} m in one row ({row['length_m']:.1f} m): a {row['height_class']} "
                              f"hedge {row['height_m']:.1f} m high (inferred; the symbols are not single trees)"})
    return out, taken


HEDGE_TOP_ROUND_M = 0.2          # the clipped hedge's rounded shoulders (round 3; P1 'hedge' row: the core read as a box)
HEDGE_HULL_STEPS = 3             # segments per shoulder arc


def hedge_hull_profile(width_m: float, height_m: float, round_m: float = HEDGE_TOP_ROUND_M,
                       steps: int = HEDGE_HULL_STEPS) -> list[tuple[float, float]]:
    """The cross-section of a hedge hull (pure; round 3): ``[(across, z), ...]`` from z 0 (the bottom) to
    ``height_m``, ``width_m`` wide with its two top shoulders rounded by ``round_m`` (capped at half the width and
    half the height; a flat top between them). Convex, no repeated point; a box when ``round_m`` is 0."""
    w, h = float(width_m), float(height_m)
    r = max(0.0, min(float(round_m), w / 2.0, h / 2.0))
    pts = [(-w / 2.0, 0.0), (w / 2.0, 0.0)]
    if r <= 1e-6:
        return pts + [(w / 2.0, h), (-w / 2.0, h)]
    cx, cz = w / 2.0 - r, h - r
    n = max(1, int(steps))
    for k in range(n + 1):                                 # the right shoulder, 0..90°
        th = (math.pi / 2.0) * k / n
        pts.append((cx + r * math.cos(th), cz + r * math.sin(th)))
    for k in range(n + 1):                                 # the left shoulder, 90..180°
        th = math.pi / 2.0 + (math.pi / 2.0) * k / n
        pts.append((-cx + r * math.cos(th), cz + r * math.sin(th)))
    out: list[tuple[float, float]] = []
    for q in pts:
        if not out or abs(out[-1][0] - q[0]) > 1e-9 or abs(out[-1][1] - q[1]) > 1e-9:
            out.append((round(q[0], 6), round(q[1], 6)))
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < 1e-9 and abs(out[0][1] - out[-1][1]) < 1e-9:
        out.pop()
    return out


def hedge_parts(hedge: dict, terrain: dict) -> tuple[list, list, dict]:
    """``(verts, faces, info)`` of a hedge's solid hull following the ground (pure): one closed prism per
    polyline segment and ground step (``PLOT_WALL_STEP_M``, as ``plot_wall_parts``), ``width_m`` thick, from 0.1 m
    under the ground to ``height_m`` over it, its cross-section ``hedge_hull_profile`` (rounded shoulders since
    round 3; the Milestone 13 round-1 core was a box); the exterior camera model's low obstacle and the leaf-card
    hedge's opaque core. ``info``: ``z_range``, ``segments``, ``length_m``, ``top_z``, ``core`` (``hull``),
    ``top_round_m``."""
    pts = [(float(x), float(y)) for x, y in hedge["polyline"]]
    w, h = float(hedge["width_m"]), float(hedge["height_m"])
    r = max(0.0, min(HEDGE_TOP_ROUND_M, w / 2.0, h / 2.0))
    parts, zs = [], []
    segments = 0
    for a, b in zip(pts, pts[1:]):
        length = G.distance(a, b)
        if length < 0.05:
            continue
        segments += 1
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        across = (uy, -ux)                                   # the profile's s axis: across the hedge
        k = max(1, int(math.ceil(length / PLOT_WALL_STEP_M)))
        steps = []                                           # [t0, t1, z0, z1]; equal neighbours are joined
        for i in range(k):
            p0 = G.point_along_segment(a, b, i / k)
            p1 = G.point_along_segment(a, b, (i + 1) / k)
            g = [ground_z(terrain, *p0), ground_z(terrain, *p1), ground_z(terrain, *G.segment_midpoint(p0, p1))]
            z0, z1 = round(min(g) - 0.1, 6), round(max(g) + h, 6)
            if steps and steps[-1][2:] == [z0, z1]:
                steps[-1][1] = (i + 1) / k
            else:
                steps.append([i / k, (i + 1) / k, z0, z1])
        for j, (t0, t1, z0, z1) in enumerate(steps):
            mid = G.point_along_segment(a, b, (t0 + t1) / 2.0)
            # steps overlap by the hedge width (no slit), every second one 2 mm wider (no coplanar faces)
            reach = length * (t1 - t0) + (w if len(steps) > 1 else 0.0)
            prof = [(sx + 0.001 * (j % 2) * (1 if sx > 0 else -1), z0 + z)
                    for sx, z in hedge_hull_profile(w, z1 - z0, r)]
            parts.append(geom2d.extrude_profile(prof, mid, across, reach))
            zs += [z0, z1]
    if not parts:
        return [], [], {"z_range": [0.0, 0.0], "segments": 0, "length_m": 0.0, "core": "hull", "top_round_m": r}
    verts, faces = geom2d.merge(parts)
    length = sum(G.distance(a, b) for a, b in zip(pts, pts[1:]))
    return verts, faces, {"z_range": [round(min(zs), 4), round(max(zs), 4)], "segments": segments,
                          "length_m": round(length, 3), "top_z": round(max(zs), 4), "core": "hull",
                          "top_round_m": round(r, 3)}


# Fix round after P3 (16-17 Oct 2026): a hedge's hull stays on its planting side (``fit_hedges``). real04's hedge
# rows run 0.01-0.2 m from terrace edges with a 0.72 m wide hull: hedge_003 and hedge_004 overhung their terraces'
# retaining walls by 0.16-0.22 m, hedge_001 cut 0.35 m into a stepped band.
HEDGE_FIT = {"max_shift_m": 0.5, "min_width_m": 0.3, "sample_m": 0.25, "tol_m": 0.01, "rounds": 3,
             # how far a leaf card reaches out of the hull (vegetation: a 0.18 x 0.22 m cherry-laurel card at up to
             # 1.25 x its size, tilted up to 45 degrees off the hull's normal: about 0.13 m)
             "card_reach_m": 0.15}


def _boundary_nearest(p, poly) -> tuple[float, tuple[float, float], tuple[float, float]]:
    """``(distance, nearest point, outward normal of that edge)`` of ``p`` to the edges of the ccw ``poly`` (pure)."""
    best = (math.inf, (float(p[0]), float(p[1])), (0.0, 0.0))
    n = len(poly)
    for k in range(n):
        a, b = poly[k], poly[(k + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        l2 = dx * dx + dy * dy
        if l2 <= 0.0:
            continue
        t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
        q = (a[0] + t * dx, a[1] + t * dy)
        d = math.hypot(p[0] - q[0], p[1] - q[1])
        if d < best[0]:
            length = math.sqrt(l2)
            best = (d, q, (dy / length, -dx / length))            # ccw: the right side of an edge is outside
    return best


def _hedge_samples(pts: list, hw: float, step: float) -> list[tuple[tuple[float, float], int, bool]]:
    """``[(point, vertex, core)]`` along a hedge polyline (pure): a point every ``step`` (``vertex``: the polyline
    vertex it moves with, the nearer end of its segment; ``core`` True) and the hull's two ends, ``hw`` beyond the end
    points (``core`` False: they do not decide on which side of a platform the hedge stands, and they are the hull's
    edge already, so they need ``hw`` less clearance)."""
    out = []
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        length = G.distance(a, b)
        if length < 1e-9:
            continue
        n = max(1, int(math.ceil(length / step)))
        for k in range(n + 1):
            t = k / n
            out.append(((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), i if t < 0.5 else i + 1, True))
    if len(pts) >= 2:
        for p, q, idx in ((pts[0], pts[1], 0), (pts[-1], pts[-2], len(pts) - 1)):
            length = G.distance(p, q)
            if length > 1e-9:
                out.append(((p[0] + (p[0] - q[0]) / length * hw, p[1] + (p[1] - q[1]) / length * hw), idx, False))
    return out


def _hedge_keeps(samples: list, hw: float, platforms_: Sequence[dict], keep_out: Sequence) -> list[dict]:
    """The sides a hedge keeps (pure): ``[{"name", "poly", "inside", "margin"}]``. A flat platform with every core
    sample inside: the hull stays on its slab (margin ``hw``; its leaf cards may spill over the edge, over the
    retaining wall outside it); a flat platform with none inside but within reach: the hull stays ``hw`` +
    ``card_reach_m`` off its edge, so no leaf card reaches through its retaining wall onto the slab; the building
    and the copies (``keep_out``) the same way with margin ``hw`` (the cards end inside the outer wall). A hedge
    that crosses a polygon is left alone for it (drawn across on purpose); a sloped platform (draped on the terrain,
    no wall) and the stepped bands of the platform a hedge stands on (they share its edge) set nothing."""
    core = [p for p, _v, c in samples if c]
    flat = [pf for pf in ground_platforms(platforms_) if not pf.get("sloped") and len(pf.get("polygon") or []) >= 3]
    polys = [(pf, geom2d.ccw(pf["polygon"])) for pf in flat]
    on = {str(pf.get("id")) for pf, poly in polys if core and all(G.point_in_polygon(p, poly) for p in core)}
    related = {str(pf.get("parent")) for pf, _poly in polys if str(pf.get("id")) in on and pf.get("parent")}
    related |= {str(pf.get("id")) for pf, _poly in polys if str(pf.get("parent")) in on}
    rows = [(str(pf.get("id")), poly, str(pf.get("id")) in on, hw + HEDGE_FIT["card_reach_m"]) for pf, poly in polys
            if str(pf.get("id")) not in related]
    rows += [(f"footprint_{k}", geom2d.ccw(poly), False, hw) for k, poly in enumerate(keep_out or ()) if len(poly) >= 3]
    keeps = []
    for name, poly, is_on, out_margin in rows:
        if is_on:
            keeps.append({"name": name, "poly": poly, "inside": True, "margin": hw})
        elif not any(G.point_in_polygon(p, poly) for p in core):
            near = min(_boundary_nearest(p, poly)[0] for p, _v, _c in samples)
            if near < out_margin + HEDGE_FIT["tol_m"]:
                keeps.append({"name": name, "poly": poly, "inside": False, "margin": out_margin})
    return keeps


def _violation(p, keep, end_off: float = 0.0) -> tuple[float, tuple[float, float]]:
    """``(metres the hull crosses the keep's line, the direction that fixes it)`` for one sample (pure); ``end_off``:
    the clearance a hull end sample already is (its half-width)."""
    d, q, normal = _boundary_nearest(p, keep["poly"])
    inside = G.point_in_polygon(p, keep["poly"])
    margin = max(0.0, keep["margin"] - end_off)
    if d < 1e-6:                                                # on the line: the edge's normal says the side
        return margin, (normal if not keep["inside"] else (-normal[0], -normal[1]))
    away = ((p[0] - q[0]) / d, (p[1] - q[1]) / d)              # from the boundary to the sample
    if inside == keep["inside"]:                                # on the right side: needs ``margin`` from the line
        return margin - d, away
    return margin + d, (-away[0], -away[1])                    # on the wrong side: back across the line


def fit_hedges(hedges: Sequence[dict], platforms_: Sequence[dict] = (), keep_out: Sequence = ()
               ) -> tuple[list[dict], list[dict]]:
    """``(hedges, assumed)``: every hedge with its hull kept on its planting side (pure; fix round after P3,
    16-17 Oct 2026). A hedge on a flat terrace (every point of its polyline inside the platform) keeps its hull on
    the slab, half its width inside the edges; a hedge beside a platform keeps its hull outside the retaining wall
    (``PLATFORM["wall_t"]``); no hedge reaches into the building or a copy (``keep_out``). The polyline vertices move
    (``HEDGE_FIT["rounds"]`` rounds, each vertex at most ``max_shift_m`` from where it was drawn); what still crosses
    makes the hedge narrower (down to ``min_width_m``). A changed hedge keeps ``fit``: ``polyline_drawn``,
    ``width_m_drawn``, ``shift_m`` per vertex, ``narrowed``, ``crossing_left_m``, ``keeps`` and the reason; the
    change is ``assumed`` (a hedge row drawn along a terrace edge is planted on the terrace). Why: P3's leaf cards and
    dark hull triangles on real04's retaining walls (ext_4)."""
    out, assumed = [], []
    cfg = HEDGE_FIT
    for h in hedges or ():
        pts = [(float(x), float(y)) for x, y in h.get("polyline") or []]
        w = float(h.get("width_m") or 0.0)
        if len(pts) < 2 or w <= 0.0:
            out.append(h)
            continue
        drawn = list(pts)
        keeps = _hedge_keeps(_hedge_samples(pts, w / 2.0, cfg["sample_m"]), w / 2.0, platforms_, keep_out)
        if not keeps:
            out.append(h)
            continue
        for _ in range(int(cfg["rounds"])):
            samples = _hedge_samples(pts, w / 2.0, cfg["sample_m"])
            push = [[0.0, 0.0] for _p in pts]
            moved = False
            for keep in keeps:
                worst: dict = {}
                for p, v, c in samples:
                    amount, direction = _violation(p, keep, 0.0 if c else w / 2.0)
                    if amount > cfg["tol_m"] and amount > worst.get(v, (0.0, None))[0]:
                        worst[v] = (amount, direction)
                for v, (amount, direction) in worst.items():
                    push[v][0] += amount * direction[0]
                    push[v][1] += amount * direction[1]
                    moved = True
            if not moved:
                break
            for i, (dx, dy) in enumerate(push):
                nx, ny = pts[i][0] + dx, pts[i][1] + dy
                off = math.hypot(nx - drawn[i][0], ny - drawn[i][1])
                if off > cfg["max_shift_m"]:                   # never further than max_shift_m from the drawing
                    k = cfg["max_shift_m"] / off
                    nx, ny = drawn[i][0] + (nx - drawn[i][0]) * k, drawn[i][1] + (ny - drawn[i][1]) * k
                pts[i] = (nx, ny)

        def crossing(width):
            samples_ = _hedge_samples(pts, width / 2.0, cfg["sample_m"])
            worst_ = 0.0
            for keep in keeps:
                margin = keep["margin"] - (w - width) / 2.0     # the margin shrinks with the half-width
                for p, _v, c in samples_:
                    amount, _d = _violation(p, dict(keep, margin=margin), 0.0 if c else width / 2.0)
                    worst_ = max(worst_, amount)
            return worst_

        left = crossing(w)
        width = w
        if left > cfg["tol_m"]:
            width = max(cfg["min_width_m"], round(w - 2.0 * left, 3))
            left = crossing(width)
        shift = [round(G.distance(a, b), 3) for a, b in zip(drawn, pts)]
        if max(shift) <= cfg["tol_m"] and width == w:
            out.append(h)
            continue
        names = sorted({k["name"] for k in keeps})
        reason = (f"hedge {h.get('id')}: its {w:.2f} m hull kept on its planting side of {', '.join(names)} "
                  f"(moved up to {max(shift):.2f} m" + (f", narrowed to {width:.2f} m" if width < w else "")
                  + "; a row drawn along a terrace edge or a wall is planted beside it, inferred)")
        new = dict(h, polyline=[[round(x, 4), round(y, 4)] for x, y in pts], width_m=width,
                   fit={"polyline_drawn": [list(p) for p in drawn], "width_m_drawn": w, "shift_m": shift,
                        "narrowed": width < w, "crossing_left_m": round(max(0.0, left), 3), "keeps": names,
                        "reason": reason})
        out.append(new)
        assumed.append({"field": f"hedge:{h.get('id')}:fit", "value": {"shift_m": max(shift), "width_m": width},
                        "reason": reason})
    return out, assumed


PLATFORM = {"mark_reach": 2.0, "level_tol": 0.15, "max_spread": 1.0, "step_max_drop": 1.2, "wall_t": 0.25,
            "kerb_h": 0.12, "kerb_w": 0.15, "step_rise": 0.16, "step_tread": 0.30, "step_width": 1.2, "lip": 0.04,
            "pool_join_m": 0.5, "pool_deck_m": 0.9, "railing_drop": 0.5, "below": 0.3, "round": 0.05,
            # round 3: a stepped terrace band is this wide; at most this many bands per edge; a platform edge longer
            # than edge_split_m is split into pieces (each steps in its own direction: real04 sp_001's 11.8 m west
            # edge has the ground 1.8 m over the level at one end and 1.9 m under it at the other)
            "band_w": 1.2, "band_max": 6, "edge_split_m": 3.0,
            # a retaining wall is built in pieces of wall_piece_m that follow the ground (its top and bottom per
            # piece), so the visible face at a piece's low end is bounded by the ground span over one piece
            "wall_piece_m": 1.0,
            # review of round 3 (real04: 5 bands of sp_001 / sp_002 stood inside the basement L-1 at -2.2 .. -0.9 m,
            # 1.2-2.1 m tall blocks in its rooms, and walls stood on the terrace edges drawn 0.65 m inside the
            # building): an edge whose outside, keep_out_reach out, lies in the building outline or a copy's footprint
            # faces the building (``against_edges``: no wall, band, steps or railing: the building's wall retains
            # there); a band may reach keep_out_wall into the outline (the outer wall's thickness), no further, and
            # never into another platform (``_band_blocked``)
            "keep_out_reach": 0.3, "keep_out_wall": 0.25}
# Round 3 (docs/milestone13.md §14.3 row 'platforms'; P1 real04 ext_1 'platforms' and 'all'): the retaining wall of
# sp_001 (level -3.0 m, ground 1.86 m under and 1.79 m over it) showed as a tall white box. No retaining wall is
# taller than this: a larger level difference along an edge becomes stepped terraces (``stepped_bands``: bands of
# ``band_w`` outside the edge, each ``RETAINING_MAX_M`` or less above the next, down to the ground; a cut (the ground
# above the level) steps up the same way).
RETAINING_MAX_M = 1.2
# 25 Oct 2026: a cut wall that holds the ground more than this over the platform (only where no stepped band fits)
# carries a guard on its top (the fall from the ground outside into the platform).
GUARD_RISE_M = RETAINING_MAX_M
PLATFORM_KINDS = {"paving": "terrace", "parking": "parking", "pools": "pool", "path": "path"}
ROAD_KINDS = ("parking", "drive", "road")
ROAD_CLEAR_M = 4.0         # UL188: a sunken terrace's flight lands this far from a road when an edge allows it   # surfaces that stay only road (UL162): no flight is cut into them
POOL_COPING_M = 0.35


def _site_ground_fn(site: dict, terrain: Optional[dict]):
    """``gz(x, y)`` for ``platforms``: the terrain model when given, else the site's surface, else its flat level."""
    if terrain is not None:
        return lambda x, y: ground_z(terrain, x, y)
    ground = site.get("ground") if isinstance(site.get("ground"), dict) else {}
    surface = ground.get("surface") if isinstance(ground.get("surface"), dict) else None
    if surface and surface.get("kind") in ("planar", "tin") and len(surface.get("points") or []) >= 3:
        return lambda x, y: LT.surface_z(surface, x, y)
    flat = 0.0
    for entry in ground.get("levels") or []:
        z = _value((entry or {}).get("z")) if isinstance(entry, dict) else None
        if z is not None:
            flat = z
            break
    return lambda x, y: flat


def subdivide_edges(poly, max_len: float) -> list[tuple[float, float]]:
    """The polygon with every edge longer than ``max_len`` cut into equal pieces of at most ``max_len`` (pure;
    collinear points added, the winding kept)."""
    pts = [(float(x), float(y)) for x, y in poly]
    out: list[tuple[float, float]] = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        out.append(a)
        length = G.distance(a, b)
        k = int(math.ceil(length / max_len - 1e-9)) if max_len > 0 else 1
        for j in range(1, max(1, k)):
            out.append(G.point_along_segment(a, b, j / k))
    return out


def _edge_samples(poly, k: int = 3) -> list[list[tuple[float, float]]]:
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        out.append([G.point_along_segment(a, b, (j + 0.5) / k) for j in range(k)])
    return out


def floor_level(poly, g: dict, facades: Optional[dict]) -> Optional[tuple[float, str, list[str]]]:
    """The floor level a terrace beside a building takes when no level mark sets it (pure; 25 Oct 2026, real04: the
    east pool deck at the mean ground, -1.40 m, buried the basement window and got a front court cut into it, while
    its mirror twin at the basement floor from a level mark let the window open onto it). ``(z, reason, opening
    ids)`` or None: the doors and windows whose outside (``facade_openings`` probe) lies on the platform, or within
    ``FLOOR_SNAP["probe_m"]`` of it, open onto it; the candidates are the floors of their buildings within
    ``FLOOR_SNAP["reach_m"]`` of the ground under the platform; a floor that buries one of them (a window sill less
    than ``LIGHT_WELL_CLEARANCE`` over it, a door under it) is out; of the rest the one most doors open onto at their
    threshold wins, then the one nearest the mean ground. None when no opening faces the platform or every floor
    buries one (the mean ground stays, with its light wells)."""
    if not facades:
        return None
    facing = [o for o in facades.get("openings") or [] if G.point_in_polygon(o["probe"], poly)
              or geom2d.distance_to_polygon_edges(o["probe"], poly) <= FLOOR_SNAP["probe_m"]]
    if not facing:
        return None
    lo, hi = float(g["min"]) - FLOOR_SNAP["reach_m"], float(g["max"]) + FLOOR_SNAP["reach_m"]
    best = None
    for bid in sorted({o["building"] for o in facing}):
        mine = [o for o in facing if o["building"] == bid]
        for z, ids in (facades.get("floors") or {}).get(bid) or []:
            if not lo <= z <= hi:
                continue
            buried = [o["id"] for o in mine if (o["type"] == "window" and o["bottom"] < z + LIGHT_WELL_CLEARANCE)
                      or (o["type"] == "door" and o["bottom"] < z - LIGHT_WELL_CLEARANCE)]
            if buried:
                continue
            served = [o["id"] for o in mine if o["type"] == "door" and abs(o["bottom"] - z) <= FLOOR_SNAP["door_step_m"]]
            key = (-len(served), abs(z - float(g["mean"])))
            if best is None or key < best[0]:
                names = "/".join(ids) + (f" of {bid}" if len(facades.get("floors") or {}) > 1 else "")
                why = (f"the floor of {names} ({z:+.2f} m): "
                       + (f"the doors {', '.join(served)} open onto it" if served else
                          f"the windows {', '.join(sorted({o['id'] for o in mine}))} open over it")
                       + f" (a terrace takes the floor its doors and windows serve; the mean ground under it "
                         f"{float(g['mean']):+.2f} m)")
                best = (key, z, why, sorted({o["id"] for o in mine}))
    return None if best is None else (round(best[1], 3), best[2], best[3])


# 25 Oct 2026: a terrace that doors or windows open onto takes a floor of their building (``floor_level``): within
# reach_m of the ground under it, a door's threshold within door_step_m of it, the openings 0.3 m out of the wall face
# within probe_m of the platform.
FLOOR_SNAP = {"reach_m": 1.0, "probe_m": 0.5, "door_step_m": 0.2}


def hedge_keep_out(hedges: Sequence[dict]) -> list[tuple[str, list]]:
    """``[(hedge id, rectangle)]``: every drawn hedge's hull, one rectangle per stretch of its polyline (pure; 25 Oct
    2026: a stepped band, an inferred part, stops at a drawn hedge instead of running under it)."""
    out = []
    for h in hedges or []:
        pts, hw = h.get("polyline") or [], float(h.get("width_m") or 0.0) / 2.0
        for a, b in zip(pts, pts[1:]):
            length = G.distance(a, b)
            if length > 1e-6 and hw > 0:
                d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
                out.append((str(h.get("id")), _rect_along(a, d, -hw, length + hw, hw)))
    return out


GUARD_EDGE_TOL_M = 0.05             # a platform edge this close to an asked guard edge (both ends) takes the guard


def on_guard_edge(a, b, guards) -> bool:
    """Whether the platform edge ``a``-``b`` lies on one of the ``guards`` segments (pure): both its ends within
    ``GUARD_EDGE_TOL_M`` of the segment (the platform's edges are split after the answer was given)."""
    for g in guards or []:
        p, q = tuple(g[0][:2]), tuple(g[1][:2])
        if G.point_segment_distance(tuple(a[:2]), p, q) <= GUARD_EDGE_TOL_M and \
                G.point_segment_distance(tuple(b[:2]), p, q) <= GUARD_EDGE_TOL_M:
            return True
    return False


def space_platform(space: dict, gz) -> Optional[dict]:
    """A labelled outdoor space (``site.outdoor_spaces``, ``wenart.levels.outdoor``) as a platform record (pure; 26
    Oct 2026, real06's veranda and balcony): kind ``terrace`` at the space's floor (the doors' level), ``space`` (its
    kind, label, level, doors, cover, method), ``elevated`` (a slab with a guard on its open edges, no base walls or
    steps), ``steps_drawn`` (the drawn flight), ``roof`` and ``posts``. None for a polygon under 3 points."""
    poly = geom2d.ccw(space.get("polygon") or [])
    if len(poly) < 3 or not isinstance(space.get("z"), (int, float)):
        return None
    samples = list(poly) + [G.polygon_centroid(poly)] + [q for seg in _edge_samples(poly) for q in seg]
    zs = [gz(x, y) for x, y in samples]
    g = {"min": round(min(zs), 3), "mean": round(sum(zs) / len(zs), 3), "max": round(max(zs), 3)}
    return {"id": str(space["id"]), "polygon": poly, "holes": [], "z": round(float(space["z"]), 3), "kind": "terrace",
            "source": "outdoor_space", "area_id": space.get("area_id"), "z_source": space.get("z_source") or "",
            "marks": [], "ground": g, "sloped": False, "pools": [], "inferred": True, "material": None, "colour": None,
            "space": {k: space.get(k) for k in ("kind", "label", "level_id", "doors", "cover", "method", "area_m2",
                                                "stated_area_m2", "roof_only", "walkable", "covers_doors")},
            "roof_only": bool(space.get("roof_only")),
            "elevated": bool(space.get("elevated")), "steps_drawn": space.get("steps"), "roof": space.get("roof"),
            "posts": list(space.get("posts") or []), "space_reason": space.get("reason"),
            "through_posts": list(space.get("through_posts") or []),
            "guard_edges": [list(map(list, e)) for e in space.get("guard_edges") or []],
            "guard": space.get("guard") if isinstance(space.get("guard"), dict) else None,
            "guard_only": bool(space.get("strip"))}


def parapet_edges(pf: dict) -> list[int]:
    """The edges of a platform that carry a solid parapet (pure; round S21, 18 Dec 2026): a space whose ``guard`` is a parapet (an unlabelled
    strip whose drawn outer line is a double line, ``levels.outdoor.strip_record``) has it on the platform's edges that lie on the guard's
    ``edge`` (``on_guard_edge``); the other open edges keep the balustrade. A railing guard, or none, gives no edge."""
    g = pf.get("guard")
    if not (isinstance(g, dict) and g.get("kind") == "parapet" and g.get("edge")):
        return []
    poly = pf.get("polygon") or []
    n = len(poly)
    return [i for i in range(n) if i not in (pf.get("against_edges") or [])
            and on_guard_edge(poly[i], poly[(i + 1) % n], [g["edge"]])]


def _nearest_edge(poly, p, skip=()) -> Optional[int]:
    best = None
    n = len(poly)
    for i in range(n):
        if i in skip:
            continue
        d = G.point_segment_distance(p, poly[i], poly[(i + 1) % n])
        if best is None or d < best[0]:
            best = (d, i)
    return None if best is None else best[1]


# 30 Oct 2026 (lesson UL129, user on real04 run 20261029-201533-full: "These things needs fixing": two pairs of small
# low stone blocks on the paved drive beside the pools). They were the cheek walls of the flights up out of the sunken
# pool terraces sp_002 and sp_003 (edge 0, onto the parking spk_001): the flight ran out from the terrace's edge under
# the draped parking, whose paving covered its treads, so only its two cheeks (0.1 m over the ground) stood out of the
# paving, 1.5 m long and 1.45 m apart. A site element is built only where it makes sense: a flight onto another
# surface is cut into it (the surface's hole, ``cuts``), and a kerb stops where another surface abuts the edge.
CUT_SHARE = 0.05                 # a flight footprint this much under another surface is cut into it
SHARE_STEP_M = 0.2               # the sample grid of ``area_share``
KERB_SAMPLE_M = 0.25             # the kerb gaps are found every this far along an edge


def area_share(poly: Sequence, region: Sequence, holes: Sequence = (), step: float = SHARE_STEP_M) -> float:
    """The share of ``poly`` inside ``region`` and outside its ``holes`` (pure; the points of a ``step`` grid in
    ``poly``, its corners and centre); 0.0 for a degenerate polygon."""
    poly = [(float(p[0]), float(p[1])) for p in poly or []]
    if len(poly) < 3 or len(region or []) < 3:
        return 0.0
    pts = _grid_points(poly, step) + [G.polygon_centroid(poly)]
    if not pts:
        return 0.0
    hit = sum(1 for p in pts if G.point_in_polygon(p, region) and not any(G.point_in_polygon(p, h) for h in holes
                                                                        if len(h) >= 3))
    return hit / len(pts)


def cut_flights(pfs: Sequence[dict]) -> list[dict]:
    """Cut every flight up out of a platform (``flight``: ``up_flight``) into the other surfaces it runs under (pure;
    lesson UL129): a platform whose polygon holds more than ``CUT_SHARE`` of the flight's footprint (treads and
    cheeks) gets the footprint as a cut (``cuts``: ``{"by", "polygon", "reason"}``; ``platform_parts`` makes it a
    hole in its slab), and the flight records ``cut_into``. Returns the cuts made."""
    made = []
    pfs = ground_platforms(pfs)                    # round S7: a roof only (a canopy) is no surface a flight is buried under
    for pf in pfs:
        fl = pf.get("flight")
        if not isinstance(fl, dict) or len(fl.get("footprint") or []) < 3:
            continue
        for q in pfs:
            if q is pf or q.get("parent") == pf.get("id") or pf.get("parent") == q.get("id") or q.get("elevated"):
                continue
            share = area_share(fl["footprint"], q.get("polygon") or [], q.get("holes") or [])
            if share <= CUT_SHARE:
                continue
            cut = {"by": pf["id"], "polygon": [[round(float(x), 4), round(float(y), 4)] for x, y in fl["footprint"]],
                   "share": round(share, 3),
                   "reason": f"cut for the flight of {pf['id']} ({share * 100:.0f} % of its footprint lay under "
                             f"{q['id']}: its treads would be buried and only its cheeks show; the flight is open to "
                             f"the sky, lesson UL129; inferred)"}
            q.setdefault("cuts", []).append(cut)
            fl.setdefault("cut_into", []).append(q["id"])
            made.append(dict(cut, into=q["id"]))
    return made


# 30 Oct 2026 (lesson UL162, user on real04: "in the project roads going to nowhere we can increase the roads outside,
# first the project section and closed off sections and outside roads"): the drive's strips ended at the lawn. A dead
# end of a road (a short end edge of a strip whose two neighbour edges turn square away from it, nothing paved past it)
# runs on in the drive's paving to the plot's edge (the project's section, at most ``link_m``), and a street of
# ``street_w_m`` runs along that plot edge outside the plot across the ground (the outside road it joins).
ROADS = {"end_min_m": 2.5, "end_max_m": 9.0, "square_cos": 0.25, "probe_m": 0.6, "link_m": 12.0, "street_w_m": 6.0,
         "on_edge_m": 0.3}


def road_dead_ends(pfs: Sequence[dict], blocked: Sequence) -> list[dict]:
    """The dead ends of the road platforms (pure; ``ROADS``): ``[{"platform", "edge", "a", "b", "mid", "out",
    "width"}]``. ``blocked``: polygons a road may lead to (the house, the other buildings); a point past the end on
    another platform or in ``blocked`` is no dead end."""
    out = []
    for pf in pfs:
        if pf.get("kind") not in ROAD_KINDS or len(pf.get("polygon") or []) < 3:
            continue
        poly = geom2d.ccw(pf["polygon"])
        n = len(poly)
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            w = G.distance(a, b)
            if not ROADS["end_min_m"] <= w <= ROADS["end_max_m"]:
                continue
            u = ((b[0] - a[0]) / w, (b[1] - a[1]) / w)
            prev_a, next_b = poly[i - 1], poly[(i + 2) % n]
            square = True
            for p, q in ((prev_a, a), (b, next_b)):
                ln = G.distance(p, q)
                if ln < 1e-6 or abs(((q[0] - p[0]) * u[0] + (q[1] - p[1]) * u[1]) / ln) > ROADS["square_cos"]:
                    square = False
            if not square:
                continue
            o = (u[1], -u[0])                                   # counter-clockwise: the right side is outside
            mid = G.segment_midpoint(a, b)
            probe = (mid[0] + o[0] * ROADS["probe_m"], mid[1] + o[1] * ROADS["probe_m"])
            inside = (mid[0] - o[0] * 2.0 * w, mid[1] - o[1] * 2.0 * w)
            if not G.point_in_polygon(inside, poly):
                continue                                         # not the end of a strip
            if any(G.point_in_polygon(probe, q["polygon"]) for q in pfs if q is not pf
                   and len(q.get("polygon") or []) >= 3) or any(G.point_in_polygon(probe, h) for h in blocked
                                                                  if len(h) >= 3):
                continue
            out.append({"platform": pf["id"], "edge": i, "a": a, "b": b, "mid": mid, "out": o, "width": w})
    return out


def _ray_to_edge(p, d, poly) -> Optional[tuple[float, int]]:
    """``(distance, edge index)`` from ``p`` along ``d`` to the first edge of ``poly`` it crosses (pure)."""
    best = None
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        t = ((a[0] - p[0]) * ey - (a[1] - p[1]) * ex) / den
        s = ((a[0] - p[0]) * d[1] - (a[1] - p[1]) * d[0]) / den
        if t >= -1e-6 and -1e-6 <= s <= 1.0 + 1e-6 and (best is None or t < best[0]):
            best = (max(0.0, t), i)
    return best


# 30 Oct 2026 (lesson UL196, user on real04 run 20261030-112241-full: "Better road section and fencing area is needed on the
# outside": the streets were bare asphalt strips): a street is a real section: its carriageway ``street_w_m`` wide set
# back ``pave_m`` from the plot's edge, a pavement of paving slabs ``pave_m`` wide on each side, lifted ``pave_lift_m``
# behind a concrete kerb (``kerb_w``; dropped where a drive crosses the pavement, the crossover, and none where the
# ground's extent cuts the street), an edging along the pavement's back, a dashed white centre line (``dash_m`` lines
# ``gap_m`` apart, ``line_w`` wide) and street lamps every ``lamp_every_m`` on the pavement away from the plot (a
# ``lamp_h`` pole, an arm of ``lamp_arm_m`` over the road and a lamp head), all inferred
STREET = {"pave_m": 1.8, "kerb_w": 0.15, "pave_lift_m": 0.10, "edging_w": 0.06, "dash_m": 3.0, "gap_m": 6.0,
          "line_w": 0.12, "lamp_every_m": 28.0, "lamp_h": 6.0, "lamp_arm_m": 1.2, "lamp_back_m": 0.45,
          "lamp_clear_m": 3.0, "probe_m": 0.1, "sample_m": 0.5}


def _runs_along(poly, inside, probe: float, step: float) -> list[list]:
    """The stretches of the edges of ``poly`` (made counter-clockwise) whose outside, ``probe`` m out, ``inside(p)``
    accepts (pure): ``[[(x, y), (x, y)]]``, each longer than 0.2 m."""
    poly = geom2d.ccw(poly)
    n = len(poly)
    out = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        length = G.distance(a, b)
        if length < 0.05:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = uy, -ux                                    # counter-clockwise: the right side is outside
        k = max(1, int(math.ceil(length / step)))
        spans, cur = [], None
        for m in range(k):
            t0, t1 = length * m / k, length * (m + 1) / k
            t = (t0 + t1) / 2.0
            if inside((a[0] + ux * t + nx * probe, a[1] + uy * t + ny * probe)):
                cur = [t0, t1] if cur is None else [cur[0], t1]
            elif cur is not None:
                spans.append(cur)
                cur = None
        if cur is not None:
            spans.append(cur)
        out += [[(a[0] + ux * t0, a[1] + uy * t0), (a[0] + ux * t1, a[1] + uy * t1)] for t0, t1 in spans
                if t1 - t0 > 0.2]
    return out


def _dashes(line, area, dash: float, gap: float, width: float, skip=()) -> list[list]:
    """The dashes of a centre line (pure): ``dash`` long every ``dash + gap`` along ``line`` (a shapely LineString),
    each a rectangle ``width`` wide kept where it lies whole in ``area`` and its middle clear of ``skip`` (polygons)."""
    from shapely.geometry import Point, Polygon

    (x0, y0), (x1, y1) = list(line.coords)[0], list(line.coords)[-1]
    length = math.hypot(x1 - x0, y1 - y0)
    if length < dash:
        return []
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    nx, ny = -uy, ux
    hw = width / 2.0
    out = []
    t = gap / 2.0
    while t + dash <= length:
        a = (x0 + ux * t, y0 + uy * t)
        b = (x0 + ux * (t + dash), y0 + uy * (t + dash))
        rect = [(a[0] + nx * hw, a[1] + ny * hw), (a[0] - nx * hw, a[1] - ny * hw), (b[0] - nx * hw, b[1] - ny * hw),
                (b[0] + nx * hw, b[1] + ny * hw)]
        mid = Point((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        if area.contains(Polygon(rect)) and not any(s.contains(mid) for s in skip):
            out.append(geom2d.ccw(rect))
        t += dash + gap
    return out


def _edge_of(plot: Sequence, a, b, tol: float = 0.05) -> Optional[int]:
    """The index of the edge of ``plot`` whose ends are ``a`` and ``b`` (either way round; pure), else None."""
    n = len(plot)
    for i in range(n):
        p, q = plot[i], plot[(i + 1) % n]
        if (G.distance(p, a) <= tol and G.distance(q, b) <= tol) or (G.distance(p, b) <= tol
                                                                      and G.distance(q, a) <= tol):
            return i
    return None


def _edge_street(plot: Sequence, j: int, half: Optional[float] = None) -> tuple:
    """The street along edge ``j`` of the counter-clockwise ``plot`` (pure; ``ROADS``, ``STREET``): ``(carriageway
    polygon, {"line", "lamp_side", "kind"}, edge direction, edge outside)``: ``street_w_m`` wide, its near side
    ``pave_m`` out from the edge (the pavement lies between). The street of a drive runs 1000 m each way from the edge's
    start; the inferred street (``half`` given: ``INFERRED_STREET["street_half_length_m"]``) ``half`` metres each way
    from the middle of the edge."""
    from shapely.geometry import LineString, Polygon

    pave, sw = STREET["pave_m"], ROADS["street_w_m"]
    pa, pb = plot[j], plot[(j + 1) % len(plot)]
    ln = G.distance(pa, pb) or 1.0
    eu = ((pb[0] - pa[0]) / ln, (pb[1] - pa[1]) / ln)
    eo = (eu[1], -eu[0])                                    # the plot edge's outside
    far = 1000.0 if half is None else float(half)
    if half is not None:
        pa = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)
    q0 = (pa[0] + eo[0] * pave, pa[1] + eo[1] * pave)       # the carriageway's near edge (UL196: its pavement)
    street = Polygon([(q0[0] - eu[0] * far, q0[1] - eu[1] * far), (q0[0] + eu[0] * far, q0[1] + eu[1] * far),
                      (q0[0] + eu[0] * far + eo[0] * sw, q0[1] + eu[1] * far + eo[1] * sw),
                      (q0[0] - eu[0] * far + eo[0] * sw, q0[1] - eu[1] * far + eo[1] * sw)])
    c0 = (q0[0] + eo[0] * sw / 2.0, q0[1] + eo[1] * sw / 2.0)
    line = {"line": LineString([(c0[0] - eu[0] * far, c0[1] - eu[1] * far), (c0[0] + eu[0] * far, c0[1] + eu[1] * far)]),
            "lamp_side": eo, "kind": "street"}
    return street, line, eu, eo


def _hole_free(geoms: Sequence) -> list:
    """The polygons of ``geoms`` with no hole (pure): a polygon with a hole (streets on every side of a plot close a ring
    round it) is cut by a line through its first hole's centre into pieces, so an area's outline never fills the hole."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import split

    out = []
    for g in geoms:
        if not list(g.interiors):
            out.append(g)
            continue
        c = Polygon(g.interiors[0]).centroid
        cut = LineString([(g.bounds[0] - 1.0, c.y), (g.bounds[2] + 1.0, c.y)])
        parts = [q for q in split(g, cut).geoms if q.geom_type == "Polygon" and q.area > 1.0]
        out.extend(_hole_free(parts) if len(parts) > 1 or list(parts[0].interiors) != list(g.interiors) else parts)
    return out


def outside_roads(pfs: Sequence[dict], plot: Sequence, extent: Sequence, outline: Sequence = (),
                  copy_holes: Sequence = (), seeds: Sequence[dict] = (), keep_free: Sequence = ()) -> dict:
    """The drive's links to the street and the streets outside the plot (pure; ``ROADS``, ``STREET``, lessons UL162,
    UL196): ``{"areas": [site areas: the carriageways (kind ``road``, ``asphalt``) and the pavements (kind
    ``pavement``, paving slabs lifted ``pave_lift_m``)], "links": [{"id", "platform", "polygon", "reason"}: the stretch a
    drive grows by to the carriageway: to the plot's edge and across the pavement, the crossover (``extend_drives``)],
    "dead_ends", "neighbours", "streets": {"kerbs", "edgings", "dashes", "lamps", "centrelines", "reason"}}``. A dead
    end farther than ``link_m`` from the plot's edge is left as it is. 13 Dec 2026 (looks round L3): ``seeds``
    (``street_side``) are plot edges a street runs along where no drive is drawn: ``[{"edge_a", "edge_b",
    "reason"}]``; the street, its pavement, kerbs, centre line, lamps and the neighbouring plots are the same."""
    from shapely.geometry import LineString, Point, Polygon
    from shapely.ops import unary_union

    plot = geom2d.ccw(plot)
    ends = road_dead_ends(pfs, [outline] + list(copy_holes))
    areas, streets, links, lines = [], [], [], []
    pave, sw = STREET["pave_m"], ROADS["street_w_m"]
    for k, e in enumerate(ends):
        hit = _ray_to_edge(e["mid"], e["out"], plot)
        if hit is None or hit[0] > ROADS["link_m"]:
            continue
        dist, j = hit
        dist = dist if dist > ROADS["on_edge_m"] else 0.0
        o, (a, b) = e["out"], (e["a"], e["b"])
        reach = dist + pave                                 # to the carriageway's edge, across the pavement
        link = [a, b, (b[0] + o[0] * reach, b[1] + o[1] * reach), (a[0] + o[0] * reach, a[1] + o[1] * reach)]
        links.append({"id": f"road_link_{e['platform']}_{k + 1}", "platform": e["platform"],
                      "polygon": geom2d.ccw(link),
                      "reason": (f"the drive {e['platform']} ended {dist:.1f} m short of the plot's edge: it runs on in "
                                 f"its paving to the edge and across the {pave:g} m pavement to the carriageway (the "
                                 f"crossover, the kerb dropped; lessons UL162, UL196, UL198; inferred)")})
        street, line, eu, eo = _edge_street(plot, j)
        streets.append(street)
        lines.append(line)
        far = 1000.0
        # 30 Oct 2026 (lesson UL172, user: "fenced neighbouring plots and some roads coming to this project"): a road
        # comes to the drive from outside, square to the street, on across the ground
        sf = (e["mid"][0] + eo[0] * (dist + pave + sw), e["mid"][1] + eo[1] * (dist + pave + sw))
        hw = sw / 2.0
        streets.append(Polygon([(sf[0] - eu[0] * hw - eo[0] * 0.5, sf[1] - eu[1] * hw - eo[1] * 0.5),
                                (sf[0] + eu[0] * hw - eo[0] * 0.5, sf[1] + eu[1] * hw - eo[1] * 0.5),
                                (sf[0] + eu[0] * hw + eo[0] * far, sf[1] + eu[1] * hw + eo[1] * far),
                                (sf[0] - eu[0] * hw + eo[0] * far, sf[1] - eu[1] * hw + eo[1] * far)]))
        lines.append({"line": LineString([sf, (sf[0] + eo[0] * far, sf[1] + eo[1] * far)]), "lamp_side": eu,
                      "kind": "branch"})
    named_depth: dict = {}                                  # the drawn street's side -> how far its pavement reaches out
    for sd in seeds:
        j = _edge_of(plot, sd["edge_a"], sd["edge_b"])
        if j is not None:
            street, line, _eu, _eo = _edge_street(plot, j, INFERRED_STREET["street_half_length_m"])
            streets.append(street)
            lines.append(line)
            if sd.get("drawn"):
                named_depth[sd["axis"]] = max(named_depth.get(sd["axis"], 0.0),
                                              _reach_beyond(plot, street.buffer(pave, join_style=2), sd["axis"]))
    seeded = bool(seeds) and not links
    drawn_streets = any(sd.get("drawn") for sd in seeds)
    neighbours: list = []
    record: dict = {"kerbs": [], "edgings": [], "dashes": [], "lamps": [], "centrelines": [], "reason": ""}
    if streets and len(extent or []) >= 3:
        ground = Polygon(extent).buffer(-0.5).difference(Polygon(plot))
        road = unary_union(streets)
        crossings = unary_union([Polygon(ln["polygon"]).buffer(0.01, join_style=2) for ln in links]) if links else None
        walk = road.buffer(pave, join_style=2).difference(road)
        if crossings is not None:
            walk = walk.difference(crossings)
        neighbours = neighbour_plots(plot, extent, road.buffer(pave, join_style=2), keep_free=keep_free,
                                     street_depth=named_depth)
        carriage = road.intersection(ground)
        walk = walk.intersection(ground)
        geoms = [g for g in getattr(carriage, "geoms", [carriage]) if g.geom_type == "Polygon" and g.area > 1.0]
        for m, g in enumerate(_hole_free(geoms)):             # streets on every side close a ring round the plot
            areas.append({"id": f"street_{m + 1}", "kind": "road", "polygon": geom2d.ccw(list(g.exterior.coords)[:-1]),
                          "z": None, "material": "asphalt", "colour": None,
                          "source": "documents" if drawn_streets else "inferred", "area_id": None,
                          "lift": PAVING_LIFT, "inferred": not drawn_streets,
                          "reason": (f"the street outside the plot, along the main facade's side: {sw:g} m of carriageway "
                                     f"between kerbs, set back {pave:g} m for its pavement (no drive and no street drawn; "
                                     f"looks round L3, UL196; inferred)" if seeded and not any(
                                         sd.get("drawn") for sd in seeds) else
                                     f"the street the drawing names ({', '.join(sd['name'] for sd in seeds if sd.get('drawn'))}"
                                     f"): {sw:g} m of carriageway between kerbs, set back {pave:g} m for its pavement "
                                     f"(from the documents, looks round L3, UL196)" if seeded else
                                     f"the street outside the plot the drive joins: {sw:g} m of carriageway between "
                                     f"kerbs, set back {pave:g} m for its pavement (no road drawn; lessons UL162, UL196; "
                                     f"inferred)")})
        pgeoms = [g for g in getattr(walk, "geoms", [walk]) if g.geom_type == "Polygon" and g.area > 1.0]
        for m, g in enumerate(_hole_free(pgeoms)):
            areas.append({"id": f"pavement_{m + 1}", "kind": "pavement",
                          "polygon": geom2d.ccw(list(g.exterior.coords)[:-1]), "z": None, "material": "paving",
                          "colour": None, "source": "documents" if drawn_streets else "inferred", "area_id": None,
                          "lift": PAVING_LIFT + STREET["pave_lift_m"], "inferred": not drawn_streets,
                          "reason": f"the street's pavement: {pave:g} m of paving slabs behind a concrete kerb (no "
                                    f"street drawn; lesson UL196; inferred)"})
        walk_u = unary_union(pgeoms) if pgeoms else None
        road_u = unary_union(geoms).buffer(0.02) if geoms else None
        on_walk = (lambda q: walk_u is not None and walk_u.contains(Point(q)))
        behind = (lambda q: (road_u is None or not road_u.contains(Point(q))) and ground.contains(Point(q))
                  and (crossings is None or not crossings.buffer(0.05).contains(Point(q))))
        for g in geoms:
            for ring in [g.exterior] + list(g.interiors):
                record["kerbs"] += _runs_along(list(ring.coords)[:-1], on_walk, STREET["probe_m"], STREET["sample_m"])
        for g in pgeoms:
            for ring in [g.exterior] + list(g.interiors):
                record["edgings"] += _runs_along(list(ring.coords)[:-1], behind, STREET["probe_m"],
                                                 STREET["sample_m"])
        heads = [Point(ln["line"].coords[0]).buffer(sw, 8) for ln in lines if ln["kind"] == "branch"]
        for ln in lines:
            seg = ln["line"].intersection(carriage)
            for piece in getattr(seg, "geoms", [seg]):
                if piece.geom_type != "LineString" or piece.length < STREET["dash_m"]:
                    continue
                record["centrelines"].append([list(piece.coords[0]), list(piece.coords[-1])])
                record["dashes"] += _dashes(piece, carriage, STREET["dash_m"], STREET["gap_m"], STREET["line_w"],
                                            skip=[] if ln["kind"] == "branch" else heads)
                if walk_u is None:
                    continue
                (x0, y0), (x1, y1) = piece.coords[0], piece.coords[-1]
                ux, uy = (x1 - x0) / piece.length, (y1 - y0) / piece.length
                side = ln["lamp_side"]
                off = sw / 2.0 + STREET["kerb_w"] + STREET["lamp_back_m"]
                t = STREET["lamp_every_m"] / 2.0
                while t < piece.length:
                    at = (x0 + ux * t + side[0] * off, y0 + uy * t + side[1] * off)
                    if walk_u.buffer(-0.2).contains(Point(at)) and (
                            crossings is None or crossings.distance(Point(at)) > STREET["lamp_clear_m"]):
                        record["lamps"].append({"at": [round(at[0], 4), round(at[1], 4)],
                                                "arm": [-side[0], -side[1]]})
                    t += STREET["lamp_every_m"]
        record["reason"] = (f"the street section: concrete kerbs ({len(record['kerbs'])} runs, dropped at the drive's "
                            f"crossovers), a {pave:g} m pavement, a dashed centre line ({len(record['dashes'])} dashes) "
                            f"and {len(record['lamps'])} street lamps every {STREET['lamp_every_m']:g} m (no street "
                            f"drawn; lesson UL196; inferred)")
    return {"areas": areas, "links": links, "dead_ends": ends, "neighbours": neighbours, "streets": record}


# 13 Dec 2026 (looks round L3, user: "Terrible renders continues you need to fix them"; the renders of real13 and real19:
# a flat lawn with a hedge rectangle and trees to the horizon, no street, no pavement, no path, no neighbours): a street was
# built only from the dead end of a drawn drive (``outside_roads``). Where no drive and no street are drawn, the street is
# inferred: along the plot edge in front of the main (entrance) facade, else the side most openings face, else the longest
# facade, with its pavement, kerbs, centre line and lamps (``outside_roads`` ``seeds``), the fenced neighbouring plots and
# their houses (``neighbour_plots``, ``neighbour_houses``), and a paved path from every entrance at grade to the street's
# pavement (``street_paths``, round past the building). What is drawn wins: a drive that joins the plot edge makes the
# street (``outside_roads``), a drive that stops short of the edge points the street at its edge, the drawn plot is the plot
# edge (the building JSON has no other road: site areas are parking, garden, paving, pool, terrace, other). The street's
# width and its pavement are ``ROADS["street_w_m"]`` and ``STREET["pave_m"]``, the plot's margin ``INFERRED["plot_margin"]``
# (not restated). ``INFERRED_STREET`` is a copy of the ``inferred_street:`` block of wenart/defaults.yaml (tests pin the two).
INFERRED_STREET = {"enabled": True, "street_half_length_m": 100.0, "view_corridor_m": 50.0, "start_mismatch_m": 1.0,
                   "route_clear_m": 1.0, "lead_step_m": 0.25, "lead_max_m": 6.0, "goal_inset_m": 1.0, "goal_edge_m": 1.5,
                   "fence_sight_clear_m": 20.0, "neighbour_plot_top_m": 3.0, "elevation_lens_min_mm": 16.0}
INFERRED_STREET_RULE = "site.inferred_street"


def named_streets(site: dict, outline: Sequence[Sequence[float]], plot: Sequence, main: Optional[dict] = None) -> list[dict]:
    """The streets the drawing names (pure; ``site.streets`` of the reading: ``{"id", "side", "name", "at", "evidence"}``,
    review pass 2 of L3, S3), one street record per plot edge (the first name of a side), in the format of ``street_side``
    with ``drawn: True`` and ``decided_by: drawn_street``. Each runs along the plot edge a ray from the outline's centre
    leaves by in the named side's direction. Drawn evidence wins over the inferred single street (``site_plan`` builds these
    and no other); the street on the main facade's side (else the nearest to its direction) is first: the one the entrance's
    path leads to. ``[]`` with the switch off, no outline or plot, or no named street."""
    cfg = INFERRED_STREET
    recs = [r for r in (site or {}).get("streets") or [] if isinstance(r, dict)]
    if not cfg["enabled"] or not recs or len(outline) < 3 or len(plot or []) < 3:
        return []
    from wenart.schema import contracts as K

    K.enforce(K.check_site_streets(recs), "site.streets")
    ring = geom2d.ccw(plot)
    centre = G.polygon_centroid(outline)
    out, seen = [], set()
    for r in recs:
        axis = r["side"]
        if axis in seen:
            continue
        hit = _ray_to_edge(centre, AXES[axis], ring)
        if hit is None:
            continue
        seen.add(axis)
        j = hit[1]
        a, b = ring[j], ring[(j + 1) % len(ring)]
        ev = (r.get("evidence") or [{}])[0]
        where = ", ".join(f"{k} {ev[k]}" for k in ("file", "page", "layer", "entity") if ev.get(k) is not None)
        out.append({"rule": INFERRED_STREET_RULE, "edge": j, "edge_a": [round(a[0], 4), round(a[1], 4)],
                    "edge_b": [round(b[0], 4), round(b[1], 4)], "direction": [float(AXES[axis][0]), float(AXES[axis][1])],
                    "axis": axis, "source": f"the drawing names the street {r['name']} on the {axis} side ({where})",
                    "decided_by": "drawn_street", "opening_ids": [], "drawn": True, "name": r["name"],
                    "evidence": r.get("evidence") or [],
                    "reason": (f"the drawing names the street {r['name']} on the {axis} side ({where}): a "
                               f"{ROADS['street_w_m']:g} m street with a {STREET['pave_m']:g} m pavement on each side runs "
                               f"along the plot edge there, no neighbouring plot on that side (from the documents; looks "
                               f"round L3)")})
    if main is not None and out:
        out.sort(key=lambda x: -(x["direction"][0] * main["direction"][0] + x["direction"][1] * main["direction"][1]))
    return out


def street_side(main: dict, outline: Sequence[Sequence[float]], plot: Sequence,
                dead_ends: Sequence[dict] = ()) -> Optional[dict]:
    """Which edge of the plot the inferred street runs along (pure; ``INFERRED_STREET``). ``main``: the one main-facade
    decision (``main_facade``, taken once by ``site_plan`` and stored as ``prep["main_facade"]``; the street never decides
    it again). A drawn drive that stops short of the plot's edge (``dead_ends`` of ``road_dead_ends``, farther than
    ``ROADS["link_m"]``) points the street at the edge it leads to; else the street runs along the edge a ray from the
    outline's centre leaves the plot by, along the main facade's direction. ``{"rule", "edge" (index in the
    counter-clockwise plot), "edge_a", "edge_b", "direction", "axis", "source", "decided_by", "opening_ids", "reason"}`` or
    None (the switch off, no outline or plot, or no edge in that direction)."""
    cfg = INFERRED_STREET
    if not cfg["enabled"] or len(outline) < 3 or len(plot or []) < 3 or not main:
        return None
    ring = geom2d.ccw(plot)
    pointed = None
    for e in dead_ends:                       # a drawn drive keeps winning: the street goes where it points
        hit = _ray_to_edge(e["mid"], e["out"], ring)
        if hit is not None and (pointed is None or hit[0] < pointed[0][0]):
            pointed = (hit, e)
    if pointed is not None:
        (dist, j), e = pointed
        direction = e["out"]
        ids: list = []
        by = "drawn_drive"
        source = (f"the drawn drive {e['platform']} points at this edge ({dist:.1f} m short of it, more than the "
                  f"{ROADS['link_m']:g} m a drive is joined over)")
    else:
        direction, source, ids, by = main["direction"], main["source"], list(main["opening_ids"]), main["decided_by"]
        hit = _ray_to_edge(G.polygon_centroid(outline), direction, ring)
        if hit is None:
            return None
        j = hit[1]
    a, b = ring[j], ring[(j + 1) % len(ring)]
    axis = nearest_axis(direction)
    rec = {"rule": INFERRED_STREET_RULE, "edge": j, "edge_a": [round(a[0], 4), round(a[1], 4)],
           "edge_b": [round(b[0], 4), round(b[1], 4)], "direction": [round(direction[0], 4), round(direction[1], 4)],
           "axis": axis, "source": source, "decided_by": by, "opening_ids": ids,
           "reason": (f"no drive reaches the plot and no street is drawn: a {ROADS['street_w_m']:g} m street with a "
                      f"{STREET['pave_m']:g} m pavement on each side, {cfg['street_half_length_m']:g} m each way, runs "
                      f"along the plot edge in front of the main facade ({axis}; {source}); a path leads from it to "
                      f"each entrance at grade, fenced neighbouring plots with houses stand around (looks round L3; "
                      f"inferred)")}
    from wenart.schema import contracts as K              # a record the build and the report read: its contract

    K.enforce(K.check_inferred_street(rec), "site.street_side")
    return rec


def view_strips(building: dict, outline: Sequence, main: Optional[dict]) -> list:
    """The strips the exterior views look through (pure; 13 Dec 2026, review pass 3 of L3): in front of the main facade (the
    frontal view) and in front of every side a drawn elevation looks at (``exterior.elevation_views``; a drawn elevation is
    document evidence, an inferred neighbour yields). No neighbouring plot, fence or house stands in any of them."""
    if len(outline) < 3:
        return []
    from wenart.blender import exterior as EX

    dirs = [tuple(main["direction"])] if main else []
    for ev in EX.elevation_views(building)[0]:
        d = (float(ev["outward"][0]), float(ev["outward"][1]))
        if all(abs(d[0] - q[0]) + abs(d[1] - q[1]) > 0.05 for q in dirs):
            dirs.append(d)
    return [view_corridor(outline, d) for d in dirs]


def view_corridor(outline: Sequence, direction: Sequence[float], length_m: Optional[float] = None) -> list:
    """The strip in front of the main facade the exterior views look through (pure; ``INFERRED_STREET``): as wide as the
    outline across the facade, ``view_corridor_m`` out from its front. No neighbouring house stands in it (the frontal
    view and the corner views stand in it and look back at the building)."""
    length = float(INFERRED_STREET["view_corridor_m"] if length_m is None else length_m)
    u = (float(direction[0]), float(direction[1]))
    w = (-u[1], u[0])
    along = [p[0] * u[0] + p[1] * u[1] for p in outline]
    across = [p[0] * w[0] + p[1] * w[1] for p in outline]
    a0, a1, c0, c1 = max(along), max(along) + length, min(across), max(across)
    return geom2d.ccw([(u[0] * a + w[0] * c, u[1] * a + w[1] * c) for a, c in ((a0, c0), (a1, c0), (a1, c1), (a0, c1))])


def _route_nodes(obstacle, plot_inner) -> list[tuple[float, float]]:
    """The corners of the obstacle's polygons that lie in the plot (pure): the places a route bends."""
    from shapely.geometry import Point

    out = []
    for part in getattr(obstacle, "geoms", [obstacle]):
        if part.geom_type != "Polygon":
            continue
        for ring in [part.exterior] + list(part.interiors):
            for x, y in list(ring.coords)[:-1]:
                if plot_inner.contains(Point(x, y)):
                    out.append((x, y))
    return out


def street_route(start, out_dir, goal, goal_out, obstacle, plot_poly) -> Optional[list]:
    """The shortest way from ``start`` out of the entrance's steps to ``goal`` on the street's plot edge (pure;
    ``INFERRED_STREET``): leaves along ``out_dir`` to the first point outside ``obstacle`` (the building and the other
    buildings, grown by ``route_clear_m``), then a taut line round the obstacle's corners, ending square to the edge
    (the last ``goal_inset_m``). A list of points or None (no way inside the plot)."""
    import heapq

    from shapely.geometry import LineString, Point

    cfg = INFERRED_STREET
    inner = plot_poly.buffer(-0.3)
    core = obstacle.buffer(-1e-3)
    lead = 0.0
    p0 = (start[0], start[1])
    while obstacle.contains(Point(p0)) and lead <= cfg["lead_max_m"]:
        lead += cfg["lead_step_m"]
        p0 = (start[0] + out_dir[0] * lead, start[1] + out_dir[1] * lead)
    if obstacle.contains(Point(p0)) or not plot_poly.contains(Point(p0)):
        return None
    g_in = (goal[0] - goal_out[0] * cfg["goal_inset_m"], goal[1] - goal_out[1] * cfg["goal_inset_m"])
    nodes = [p0, g_in] + _route_nodes(obstacle, inner)
    wide = plot_poly.buffer(0.01)

    def visible(a, b) -> bool:
        seg = LineString([a, b])
        return seg.intersection(core).length < 1e-6 and wide.contains(seg)

    dist = {0: 0.0}
    prev: dict = {}
    heap = [(0.0, 0)]
    done = set()
    while heap:
        d, i = heapq.heappop(heap)
        if i in done:
            continue
        done.add(i)
        if i == 1:
            break
        for k in range(len(nodes)):
            if k == i or k in done or not visible(nodes[i], nodes[k]):
                continue
            nd = d + G.distance(nodes[i], nodes[k])
            if nd < dist.get(k, 1e18):
                dist[k], prev[k] = nd, i
                heapq.heappush(heap, (nd, k))
    if 1 not in done:
        return None
    chain, i = [], 1
    while i != 0:
        chain.append(nodes[i])
        i = prev[i]
    route = [(start[0], start[1]), p0] + list(reversed(chain)) + [(goal[0], goal[1])]
    out = [route[0]]
    for q in route[1:]:
        if G.distance(out[-1], q) > 1e-6:
            out.append(q)
    return out


def street_paths(ents: Sequence[dict], steps: dict, plot: Sequence, street: dict, obstacle_polys: Sequence,
                 stops: Sequence[dict] = (), dropped: Optional[list] = None,
                 terrain: Optional[dict] = None) -> list[dict]:
    """The paths from the entrances whose straight way out does not meet the street's plot edge, round the building to
    that edge (pure; ``INFERRED_STREET``): each ``{"opening_ids", "polygon", "outward", "length", "width", "routed":
    True, "route", "areas", "ends_at"}``. The route is built as straight legs with a level landing at each bend
    (``architect.path_areas``: one path area per leg), so ``grading.graded_paths`` steps or slopes and pins every leg
    (a bent polygon is not a strip and was draped as drawn). A path that arrives at a surface ends there; one shorter than
    ``PATH_STOP["min_m"]``, one with no way round, and one whose start lies more than ``start_mismatch_m`` over or
    under the door's ground (a door below the ground, a balcony door: the steps cannot bridge it) is not made:
    ``dropped`` gets the door, the reason and ``finding: True`` (the site plan lists it as a warning)."""
    from shapely.geometry import LineString, Polygon
    from shapely.ops import substring, unary_union
    from wenart.blender import architect as AR
    from wenart.schema import contracts as K

    cfg = INFERRED_STREET
    ring = geom2d.ccw(plot)
    plot_poly = Polygon(ring)
    obstacle = unary_union([Polygon(q).buffer(cfg["route_clear_m"], join_style=2) for q in obstacle_polys
                            if len(q) >= 3]) if obstacle_polys else Polygon()
    ea, eb = street["edge_a"], street["edge_b"]
    so = (street["direction"][0], street["direction"][1])
    half = INFERRED["path_width"] / 2.0
    out = []
    for e in ents:
        st = steps.get(e["opening_id"]) or {"end": 0.0, "face": e["centre"]}
        face = st.get("path_face") or st["face"]
        out_dir = tuple(st.get("path_dir") or e["outward"])
        start = (face[0] + out_dir[0] * st["end"], face[1] + out_dir[1] * st["end"])
        ids = list(st.get("doors") or [e["opening_id"]])

        def drop(why: str, stop=None) -> None:
            if dropped is not None:
                dropped.append({"opening_ids": ids, "stop": stop, "reason": why, "finding": True})

        if terrain:
            z0, zd = ground_z(terrain, start[0], start[1]), float(e.get("ground_z") if e.get("ground_z") is not None
                                                                   else e.get("bottom") or 0.0)
            if abs(z0 - zd) > cfg["start_mismatch_m"] + 1e-9:
                drop(f"no path to the street from {', '.join(ids)}: the ground at the end of its steps lies {z0:.2f} m "
                     f"against {zd:.2f} m at the door ({abs(z0 - zd):.2f} m apart, more than the "
                     f"{cfg['start_mismatch_m']:g} m the steps bridge): a door below or high over the ground, no way "
                     f"to the street ({INFERRED_STREET_RULE}; inferred)")
                continue
        # the goal: the plot edge's point nearest the start, kept ``goal_edge_m`` off its ends
        ex, ey = eb[0] - ea[0], eb[1] - ea[1]
        ln = math.hypot(ex, ey) or 1.0
        t = ((start[0] - ea[0]) * ex + (start[1] - ea[1]) * ey) / ln
        t = min(max(t, cfg["goal_edge_m"]), max(cfg["goal_edge_m"], ln - cfg["goal_edge_m"]))
        goal = (ea[0] + ex / ln * t, ea[1] + ey / ln * t)
        route = street_route(start, out_dir, goal, so, obstacle, plot_poly)
        if route is None:
            drop(f"no path to the street from {', '.join(ids)}: no way from the entrance round the building to the plot "
                 f"edge in front of the main facade ({INFERRED_STREET_RULE}; inferred)")
            continue
        line = LineString(route)
        # a path ends where it arrives at another surface (a terrace, a parking), as ``path_stop``
        live = [q for q in stops if len(q.get("polygon") or []) >= 3 and not G.point_in_polygon(route[0], q["polygon"])
                and not G.point_in_polygon(route[1], q["polygon"])]
        end_at, hit = line.length, None
        pos = PATH_STOP["sample_m"]
        while pos < line.length and live:
            q = line.interpolate(pos)
            hit = next((x for x in live if G.point_in_polygon((q.x, q.y), x["polygon"])), None)
            if hit is not None:
                end_at = min(line.length, pos + PATH_STOP["overlap_m"])
                break
            pos += PATH_STOP["sample_m"]
        if hit is not None and end_at < PATH_STOP["min_m"]:
            drop(f"no path: {hit['kind']} {hit['id']} stands {end_at:.1f} m out from the door's steps (lesson UL129; "
                 f"inferred)", stop=hit["id"])
            continue
        if hit is not None:
            line = substring(line, 0.0, end_at)
        pts = [tuple(c) for c in line.coords]
        why = (f"a paved path of {line.length:.1f} m from the entrance round the building to the street's pavement, "
               f"straight legs with a level landing at each bend ({INFERRED_STREET_RULE}; inferred)")
        areas = AR.path_areas(f"street_{'_'.join(ids)}", pts, half, why, end_extend=False, start_back=0.0)
        if not areas:
            continue
        merged = unary_union([Polygon(a["polygon"]) for a in areas])
        if merged.geom_type != "Polygon" or merged.is_empty:
            continue
        ring_pts = geom2d.ccw(geom2d.clean_polygon([tuple(c) for c in list(merged.exterior.coords)[:-1]]))
        rec = {"opening_ids": ids, "outward": [so[0], so[1]], "polygon": ring_pts, "length": round(line.length, 3),
               "width": round(2 * half, 3), "routed": True, "rule": INFERRED_STREET_RULE,
               "route": [[round(x, 3), round(y, 3)] for x, y in pts], "areas": areas,
               **({"ends_at": {"kind": hit["kind"], "id": hit["id"]}} if hit is not None else {})}
        K.enforce(K.check_routed_path(rec, f"path {','.join(ids)}"), "site.street_paths")
        out.append(rec)
    return out


NEIGHBOURS = {"gap_m": 8.0, "verge_m": 1.0, "min_share": 0.3, "fence_in_m": 0.3, "piece_m": 6.0, "gate_m": 3.0}


def _reach_beyond(plot: Sequence, area, axis: str) -> float:
    """How far ``area`` reaches out beyond the plot's bounds on the side ``axis`` ("+x", "-x", "+y", "-y"; pure): the street
    of a named side with its pavements, measured from the plot's edge (0 when it does not reach)."""
    from shapely.geometry import Polygon

    x0, y0, x1, y1 = Polygon(plot).bounds
    ax0, ay0, ax1, ay1 = area.bounds
    return max(0.0, {"+x": ax1 - x1, "-x": x0 - ax0, "+y": ay1 - y1, "-y": y0 - ay0}[axis])


def neighbour_plots(plot: Sequence, extent: Sequence, roads=None, keep_free: Sequence = (),
                    street_depth: Optional[dict] = None) -> list[dict]:
    """The fenced plots around the project (pure; lesson UL172, user: "fenced neighbouring plots"): plots of the
    project plot's size on the eight sides of it, ``gap_m`` apart (a street's width and its verges), cut back from the
    roads by ``verge_m`` and kept where at least ``min_share`` of a plot lies on the ground; each fenced
    ``fence_in_m`` inside its edge (the inferred fence, pieces of at most ``piece_m``) with a ``gate_m`` gate in the
    middle of its edge nearest a road. ``[{"id", "polygon", "fence": [{"kind", "start", "end"}], "reason"}]``.
    ``keep_free`` (13 Dec 2026, looks round L3, review pass 2 B1: ``view_corridor``): polygons no plot lies in, so no
    neighbour's fence or gate stands in the strip the exterior views look through. ``street_depth`` (review pass 2 of L3,
    S3; pass 3: ``{side: metres}``, the sides "+x", "-x", "+y", "-y"): on the side of a street the drawing names, the plots
    stand across the street, their near edge ``verge_m`` beyond the street and its pavements (``_reach_beyond``: how far
    they reach out from the plot's edge), never nearer than ``gap_m``; the side is never left empty."""
    from shapely.affinity import translate
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    pb = Polygon(plot)
    x0, y0, x1, y1 = pb.bounds
    w, h = x1 - x0, y1 - y0
    ground = Polygon(extent).buffer(-1.0)
    keep_out = pb.buffer(NEIGHBOURS["verge_m"])
    if roads is not None and not roads.is_empty:
        keep_out = keep_out.union(roads.buffer(NEIGHBOURS["verge_m"]))
    if keep_free:
        keep_out = keep_out.union(unary_union([Polygon(q) for q in keep_free if len(q) >= 3]))
    out = []
    g = NEIGHBOURS["gap_m"]
    depth = street_depth or {}

    def gap(axis: str) -> float:                       # across a drawn street: beyond its pavements
        return max(g, float(depth.get(axis, 0.0)) + NEIGHBOURS["verge_m"]) if axis in depth else g
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            if i == 0 and j == 0:
                continue
            gx, gy = gap("+x" if i > 0 else "-x"), gap("+y" if j > 0 else "-y")
            cell = translate(pb, i * (w + gx), j * (h + gy)).intersection(ground).difference(keep_out)
            for part in getattr(cell, "geoms", [cell]):
                if part.geom_type != "Polygon" or part.area < NEIGHBOURS["min_share"] * pb.area:
                    continue
                inner = part.buffer(-NEIGHBOURS["fence_in_m"], join_style=2)
                if inner.is_empty or inner.geom_type != "Polygon":
                    continue
                ring = geom2d.ccw(geom2d.clean_polygon([tuple(c) for c in list(inner.exterior.coords)[:-1]]))
                nid = f"neighbour_{len(out) + 1}"
                out.append({"id": nid, "polygon": ring, "fence": _fence_ring(ring, roads),
                            "reason": "a neighbouring plot, fenced, its gate towards the road (no neighbours drawn; "
                                      "lesson UL172; inferred)"})
    return out


def _fence_ring(ring: Sequence, roads=None) -> list[dict]:
    """A fenced plot's segments (pure): every edge in pieces of at most ``piece_m``, a ``gate_m`` gap in the middle of
    the edge nearest a road."""
    from shapely.geometry import Point

    n = len(ring)
    gate_edge = None
    if roads is not None and not roads.is_empty:
        dists = [roads.distance(Point(G.segment_midpoint(ring[i], ring[(i + 1) % n]))) for i in range(n)]
        gate_edge = min(range(n), key=lambda i: dists[i]) if dists else None
    segs = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        length = G.distance(a, b)
        if length < 0.3:
            continue
        spans = [(0.0, length)]
        if i == gate_edge and length > NEIGHBOURS["gate_m"] + 1.0:
            spans = [(0.0, length / 2.0 - NEIGHBOURS["gate_m"] / 2.0), (length / 2.0 + NEIGHBOURS["gate_m"] / 2.0,
                                                                        length)]
            # 30 Oct 2026 (lesson UL196): the gap holds the gate (``fence_product_parts``)
            segs.append({"kind": "gate", "start": G.point_along_segment(a, b, spans[0][1] / length),
                         "end": G.point_along_segment(a, b, spans[1][0] / length)})
        for t0, t1 in spans:
            k = max(1, int(math.ceil((t1 - t0) / NEIGHBOURS["piece_m"])))
            for m in range(k):
                s0, s1 = t0 + (t1 - t0) * m / k, t0 + (t1 - t0) * (m + 1) / k
                segs.append({"kind": "fence", "start": G.point_along_segment(a, b, s0 / length),
                             "end": G.point_along_segment(a, b, s1 / length)})
    return segs


# 2 Nov 2026 (user request: houses on the neighbouring plots; the fenced plots around the project stood empty and no
# neighbouring building stood anywhere): a house per neighbour plot (``neighbour_houses``), set back ``front_m`` from the
# plot's front (the fence edge with the gate, towards the road). Context, not design: every house is inferred and
# labelled (site record, ``assumed``, manifest ``site_part`` ``neighbour_house``), hidden from the haze's volume scatter only
# (``hidden_rays``; looks round L6: a house casts its shadows and takes diffuse light like any building, so its reveals, sills
# and canopies read; the planner's sun record already counts it as a shadow caster: ``exterior.SHADOW_SKIP`` has no
# ``neighbour``; the far horizon trees keep ``CONTEXT_HIDDEN_RAYS``), an obstacle of the exterior cameras (``exterior.build_model``, label ``neighbour``: no
# camera stands in or behind one) and never on our plot (``keep_out``) or on a tree (``avoid``). Built with
# ``site: full`` and the ``sky`` lever (the context lever: backdrop, haze, horizon trees); ``NEIGHBOUR_HOUSES["on"]`` or
# ``WENART_NEIGHBOUR_HOUSES=off`` switch them off. Deterministic: the n-th plot takes the n-th entry of the cycles below.
#
# Looks round L6 (14 Dec 2026, user: "Terrible renders continues you need to fix them"; the real13 and real19 renders of
# 20261214-052813-full: the neighbours were grey boxes with black rectangles painted on): the houses are built like houses.
# What. Three typical types (``types``: a detached house, a two-storey block, an apartment block), each with its own size
# range, roof, window size and rhythm. The type follows the storeys, the storeys follow OUR building (``own_storeys``): a street
# of a four-storey block has neighbours of 2 to 5 storeys (``storey_range``: half of ours rounded up to one more, at most
# ``storeys_max``; a street of one or two storeys keeps 1 to 2), 3 storeys and more are an apartment block, 2 storeys
# a block or a detached house, 1 a detached house; where the plot is too small for the type the next smaller one is built and
# the reason says so. Every opening is a real opening (``neighbour_house_openings``): the wall is cut (``_wall_panels``), the
# reveal is ``reveal_m`` deep, a frame of four bars (and a mullion over ``mullion_over_m``) stands in it with glass in the
# frame and a dark back behind, a sill below and a lintel above; the door has a frame, a leaf set back, a canopy and a step; a
# plinth runs round the foot. A gable roof has eaves, a fascia board, a ridge cap and (a detached house) a chimney, a flat
# roof a parapet with a coping (an apartment block a stair head). The cladding is plaster (``render``) or, in a temperate
# climate, a brick; the colour comes from the style family's palette (``palettes``, the first colour is the family's facade
# scheme colour) one house after the other; the roof is a tile or a sheet by climate and family (``roofs``, ``family_roofs``).
# The detailed parts (``neighbour_house_parts``) are what the render builds; the planner's model uses the plain massing
# (``neighbour_house_shell``) so its ray casts stay cheap. Every house records its ``type`` and why (``type_reason``), and
# is ``inferred``. Sizes are designer values of typical houses. ``NEIGHBOUR_HOUSES`` is a copy of the ``neighbour_houses:``
# block of wenart/defaults.yaml (Blender's Python has no PyYAML; tests/test_looksL6_neighbours_20261214.py pins the two).
NEIGHBOUR_HOUSES = {
    "on": True, "front_m": 5.0, "side_m": 3.0, "rear_m": 4.0, "width_share": 0.5, "depth_share": 0.4,
    "shrink": [1.0, 0.85, 0.0], "storey_m": 2.9, "plinth_m": 0.3, "sink_m": 0.3, "eave_m": 0.4, "roof_t_m": 0.2,
    "parapet_w_m": 0.25, "clear_m": 2.0, "tree_clear_m": 0.5, "far_gain_m": 1.0, "hidden_rays": ["visible_volume_scatter"],
    "storeys_max": 6, "storey_stride": 5, "storey_offset": 2,
    "types": {
        "detached": {"label": "detached house", "storeys": [1, 2], "width_m": [8.0, 12.0], "depth_m": [7.0, 10.0],
                     "roofs": ["gable", "gable", "flat"], "pitch_deg": 35.0, "parapet_m": 0.4,
                     "window_m": [1.2, 1.4], "window_pitch_m": 3.2, "sill_m": 0.9, "chimney": True,
                     "stair_head": False},
        "block_two": {"label": "two-storey block", "storeys": [2, 2], "width_m": [12.0, 18.0], "depth_m": [9.0, 12.0],
                      "roofs": ["gable", "flat"], "pitch_deg": 22.0, "parapet_m": 0.5,
                      "window_m": [1.2, 1.4], "window_pitch_m": 3.0, "sill_m": 0.9, "chimney": False,
                      "stair_head": False},
        "apartment": {"label": "apartment block", "storeys": [3, 6], "width_m": [14.0, 24.0], "depth_m": [11.0, 15.0],
                      "roofs": ["flat"], "pitch_deg": 0.0, "parapet_m": 0.6,
                      "window_m": [1.5, 1.5], "window_pitch_m": 3.0, "sill_m": 0.9, "chimney": False,
                      "stair_head": True},
    },
    "facades": {"temperate": ["render", "render", "render", "brick_white", "brick_grey"], "mediterranean": ["render"]},
    "palettes": {
        "default": ["off white", "greige", "light grey", "ivory", "white"],
        "modern": ["off white", "greige", "light grey", "ivory", "white"],
        "modern minimal": ["white", "off white", "light grey", "greige"],
        "minimal": ["white", "off white", "light grey", "greige"],
        "scandinavian": ["white", "off white", "greige", "light grey"],
        "japandi": ["off white", "greige", "ivory", "light grey"],
        "industrial": ["light grey", "grey", "greige", "off white", "taupe"],
        "mediterranean": ["cream", "ivory", "sand", "off white", "beige"],
        "classic": ["ivory", "cream", "off white", "greige", "beige"],
        "rustic": ["cream", "beige", "sand", "off white", "greige"],
    },
    "roofs": {"temperate": ["clay_tiles", "concrete_tiles", "slate"], "mediterranean": ["clay_tiles"]},
    "family_roofs": {"modern": ["concrete_tiles", "standing_seam", "slate"],
                     "modern minimal": ["standing_seam", "concrete_tiles", "slate"],
                     "minimal": ["standing_seam", "concrete_tiles", "slate"],
                     "scandinavian": ["slate", "standing_seam", "concrete_tiles"],
                     "japandi": ["slate", "concrete_tiles"], "industrial": ["standing_seam", "concrete_tiles"],
                     "classic": ["clay_tiles", "slate"], "rustic": ["clay_tiles"], "mediterranean": ["clay_tiles"]},
    "flat_roof": "concrete_exposed",
    "windows": {"default": "aluminium_anthracite", "classic": "pvc_white", "rustic": "pvc_white",
                "mediterranean": "pvc_white", "scandinavian": "pvc_white"},
    "doors": ["wood_oak_natural", "aluminium_anthracite", "wood_oak_smoked"],
    "trim": {"material": "render", "colour": "white"}, "plinth": "concrete_exposed", "chimney": "brick_red",
    "window_back": {"material": "lacquer_dark", "colour": None},
    "reveal_m": 0.2, "frame_w_m": 0.06, "frame_d_m": 0.07, "mullion_over_m": 1.1,
    "sill_proud_m": 0.07, "sill_t_m": 0.05, "sill_ears_m": 0.06, "lintel_h_m": 0.12, "lintel_ears_m": 0.08,
    "lintel_proud_m": 0.025, "plinth_proud_m": 0.03, "plinth_inset_m": 0.01, "door_m": [1.0, 2.1], "door_set_m": 0.12,
    "door_gap_m": 0.3, "canopy_m": [1.8, 0.9, 0.08], "canopy_gap_m": 0.25, "step_m": [1.6, 0.9],
    "fascia_h_m": 0.18, "fascia_t_m": 0.03, "ridge_cap_m": [0.3, 0.1], "coping_proud_m": 0.04, "coping_t_m": 0.05,
    "chimney_m": [0.55, 0.55, 0.9], "chimney_cap_m": [0.7, 0.06], "stair_head_m": [3.0, 3.2, 2.6], "gable_t_m": 0.25,
    # designer numbers of the builder, named (review 1 of round L6)
    "wall_margin_m": 1.0, "head_gap_m": 0.1, "chimney_edge_m": 1.6, "chimney_foot_m": 0.4, "stair_head_s_share": 0.2,
    "stair_head_t_share": 0.55, "door_frame_extra_m": 0.01, "door_leaf_t_m": 0.05, "mullion_share": 0.4,
    "sill_back_m": 0.02, "sill_lap_m": 0.005, "ridge_cap_sink_m": 0.02, "flat_roof_t_m": 0.02,
    "type_order": {"apartment": ["apartment", "block_two", "detached"], "block_two": ["block_two", "detached"],
                   "detached": ["detached"]},          # a type that does not fit its plot falls back down this list
    # looks round L8 (15 Dec 2026, cause 3): the roof of a neighbouring house follows the project building's roof (its drawn or
    # decided type) or, where that is none of ``roof_context_types``, the region's convention (S8 ``roof_default_by_region``)
    "roof_context_on": True, "roof_context_types": ["hip", "gable", "flat"], "roof_context_pitch_deg": [15.0, 45.0],
    "metal_roofs": ["standing_seam"],
}
NEIGHBOUR_HOUSES_ENV = "WENART_NEIGHBOUR_HOUSES"
NEIGHBOUR_HOUSE_PART = "neighbour_house"
NEIGHBOUR_HOUSES_NAME = "neighbour_houses"
NEIGHBOUR_TYPE_ORDER = NEIGHBOUR_HOUSES["type_order"]


def neighbour_houses_on(on: Optional[bool] = None) -> bool:
    """Whether the neighbouring houses are built: ``on`` when given, else ``NEIGHBOUR_HOUSES["on"]`` unless
    ``WENART_NEIGHBOUR_HOUSES`` says off (the ``context_scans_on`` pattern)."""
    import os

    if on is not None:
        return bool(on)
    env = str(os.environ.get(NEIGHBOUR_HOUSES_ENV) or "").strip().lower()
    return bool(NEIGHBOUR_HOUSES["on"]) and env not in ("off", "0", "no", "false")


def _front_edge(nb: dict, keep_out: Sequence) -> int:
    """The index of a neighbour plot's front edge (pure): the edge that holds its gate (``_fence_ring``: towards the
    road); without a gate the edge farthest from ``keep_out`` (our plot), i.e. the plot faces away from it."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    ring = nb["polygon"]
    n = len(ring)
    mids = [G.segment_midpoint(ring[i], ring[(i + 1) % n]) for i in range(n)]
    gate = next((s for s in nb.get("fence") or [] if s.get("kind") == "gate"), None)
    if gate is not None:
        g = G.segment_midpoint(gate["start"], gate["end"])
        return min(range(n), key=lambda i: G.point_segment_distance(g, ring[i], ring[(i + 1) % n]))
    polys = [Polygon(p) for p in keep_out if len(p or []) >= 3]
    if not polys:
        return max(range(n), key=lambda i: G.distance(ring[i], ring[(i + 1) % n]))
    ours = unary_union(polys)
    return max(range(n), key=lambda i: ours.distance(Point(mids[i])))


def own_storeys_of(levels: Sequence[dict], default_z: float = 0.0, cfg: Optional[dict] = None) -> int:
    """The storeys of OUR building over the ground (pure; looks round L6): its height over ``default_z`` (the top of its
    highest level, no roof allowance) over ``storey_m``, rounded, at least 1."""
    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    return max(1, int(round(building_height(levels, default_z, roof_allowance=0.0) / float(c["storey_m"]))))


def storey_range(own: Optional[int], cfg: Optional[dict] = None) -> tuple[int, int]:
    """``(lowest, highest)`` storeys of the neighbouring houses of a street whose own building has ``own`` storeys (pure;
    looks round L6): from half of ours rounded up to one more, at most ``storeys_max``: 4 storeys give 2 to 5, 3 give 2 to
    4, 5 and more give 3 to 6; a street of one or two storeys (or none known) keeps 1 to 2. Both ends are capped at
    ``storeys_max`` (merge fix of 15 Dec 2026, real03's 14 levels: half of 14 is 7, over the cap of 6, and an inverted range
    gave an empty span and a modulo by zero in ``neighbour_houses``): a street of a tall block has neighbours of the cap."""
    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    if own is None or int(own) < 3:
        return 1, 2
    own = int(own)
    hi = min(int(c["storeys_max"]), own + 1)
    lo = min(max(1, -(-own // 2)), hi)
    return lo, hi


def neighbour_type_for(storeys: int, k: int, own: Optional[int]) -> str:
    """The house type that stands on the ``k``-th plot with ``storeys`` storeys (pure; looks round L6): 3 and more an
    apartment block; 2 a two-storey block on every other plot of a street whose own building has 3 storeys or more, else a
    detached house; 1 a detached house."""
    if storeys >= 3:
        return "apartment"
    if storeys == 2 and own is not None and int(own) >= 3 and k % 2 == 0:
        return "block_two"
    return "detached"


def neighbour_house_openings(house: dict, cfg: Optional[dict] = None) -> list[dict]:
    """The openings of a neighbouring house (pure; looks round L6): ``[{"wall", "storey", "kind" (window | door), "a0",
    "a1", "z0", "z1"}]`` with ``wall`` 0 the front, 1 the right, 2 the back, 3 the left wall (counter-clockwise, each seen
    from outside; ``a`` the distance along the wall from its start, ``z`` absolute). ``window_pitch_m`` windows a wall per
    storey, the door in the middle of the front's ground floor (the windows that would crowd it are left out)."""
    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    tc = c["types"][house.get("type") or "detached"]
    w, d = float(house["width_m"]), float(house["depth_m"])
    ground = float(house["ground_z"])
    ww, wh = (float(v) for v in tc["window_m"])
    dw, dh = (float(v) for v in c["door_m"])
    storey, floor0 = float(c["storey_m"]), ground + float(c["plinth_m"])
    out: list = []
    for wall, length in enumerate((w, d, w, d)):
        count = max(1, int((length - float(c["wall_margin_m"])) // float(tc["window_pitch_m"])))
        for st in range(int(house["storeys"])):
            floor = floor0 + st * storey
            for j in range(count):
                a = length * (j + 0.5) / count
                if wall == 0 and st == 0 and abs(a - length / 2.0) < dw / 2.0 + ww / 2.0 + float(c["door_gap_m"]):
                    continue
                z0 = floor + float(tc["sill_m"])
                if z0 + wh + float(c["lintel_h_m"]) > floor + storey - float(c["head_gap_m"]):
                    continue
                out.append({"wall": wall, "storey": st, "kind": "window", "a0": round(a - ww / 2.0, 4),
                            "a1": round(a + ww / 2.0, 4), "z0": round(z0, 4), "z1": round(z0 + wh, 4)})
    out.append({"wall": 0, "storey": 0, "kind": "door", "a0": round(w / 2.0 - dw / 2.0, 4),
                "a1": round(w / 2.0 + dw / 2.0, 4), "z0": round(floor0, 4), "z1": round(floor0 + dh, 4)})
    return out


def neighbour_roof_context(building: Optional[dict], cfg: Optional[dict] = None, params: Optional[dict] = None
                           ) -> Optional[dict]:
    """The roof a neighbouring house takes from its context (pure; looks round L8, cause 3, 15 Dec 2026): the project
    building's roof type when it is drawn or decided (the S8 ``roof.decision``) and is one of ``roof_context_types``; else
    (a vault, a shed, a mansard or a gambrel is never copied; no roof at all) the region's convention
    (``roof_default_by_region``, S8). ``{"type", "from" (drawn | decided | region_default), "pitch_deg" or None, "covering_kind"
    (tiled | metal | membrane), "region", "reason"}``; None when ``roof_context_on`` is off (the old per-type roof list).
    ``params``: the S8 roof parameters (default ``roof_params()``)."""
    from wenart.blender import roof as R
    from wenart.blender.complete import roofs as CR

    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    if not c.get("roof_context_on", True):
        return None
    b = building if isinstance(building, dict) else {}
    p = params or CR.roof_params()
    region, _words = CR.region_of(b, p)
    conv = p["roof_default_by_region"].get(region) or p["roof_default_by_region"]["default"]
    roof = b.get("roof") if isinstance(b.get("roof"), dict) else None
    allowed = [str(t) for t in c["roof_context_types"]]
    lo, hi = (float(v) for v in c["roof_context_pitch_deg"])
    own = str(roof.get("type") or "") if roof else ""
    if roof and own in allowed:
        decision = roof.get("decision") if isinstance(roof.get("decision"), dict) else {}
        origin = "drawn" if not roof.get("inferred") else "decided"
        if roof.get("inferred") and decision.get("chosen") in (None, "region_default"):
            origin = "region_default"                         # the S8 default roof: the convention itself
        kind = R.covering_kind(roof)
        typ = own
        pitches = [x for x in roof.get("pitches_deg") or [] if isinstance(x, dict) and x.get("value") is not None]
        pitch = float(pitches[0]["value"]) if pitches else None
        if origin == "region_default" or pitch is None or not lo <= pitch <= hi:
            pitch = None
        why = (f"the project building's roof is a {own} roof ({origin}"
               f"{', ' + str(decision.get('chosen')) if decision.get('chosen') else ''})")
    else:
        origin = "region_default"
        kind = R.covering_kind({"covering": conv.get("covering")})       # the S8 region default's own covering (review pass 1, F12)
        typ = str(conv["type"])
        pitch = None
        why = ((f"the project building's roof is a {own} roof, which is not copied" if own else
                "the project building has no roof record") +
               f": the {region} convention (roof_default_by_region): a {typ} roof")
    if typ not in allowed:                                    # the convention itself is no allowed type: the first allowed
        typ = allowed[0]
    if typ != "flat" and pitch is None:
        pitch = round(math.degrees(math.atan(float(conv["pitch_pct"]) / 100.0)), 2)
    pitch = None if typ == "flat" else min(max(float(pitch), lo), hi)
    return {"type": typ, "from": origin, "pitch_deg": pitch, "covering_kind": kind, "region": region,
            "covering_convention": conv.get("covering"), "reason": why}


def _roof_slugs(tile_set: Sequence[str], ctx: Optional[dict], c: dict) -> list[str]:
    """The tile slugs of the same material family as the context roof (pure): a metal covering keeps the metal looks of
    ``metal_roofs``, a tiled one the others (the whole set when none is left)."""
    if not ctx:
        return list(tile_set)
    metal = set(c["metal_roofs"])
    if ctx["covering_kind"] == "metal":
        keep = [s for s in tile_set if s in metal] or list(c["metal_roofs"])
    else:
        keep = [s for s in tile_set if s not in metal]
        conv = ctx.get("covering_convention")
        if ctx.get("from") == "region_default" and conv in keep:
            keep = [conv] + [s for s in keep if s != conv]
    return keep or list(tile_set)


def _hip_solid(house: dict, c: dict, world, w: float, d: float, eave: float, pitch: float) -> list[tuple]:
    """``[(verts, faces, slot)]`` of a neighbouring house's hip roof (pure; looks round L8, cause 3): the S8 hip planes
    (``roof._rect_planes``, the same slopes on all four sides, the ridge along the longer side) over the footprint grown by
    ``eave_m``, solid with its soffit and fascia (``roof.roof_solid``); the covering is slot ``roof``, soffit and fascia
    are ``trim``."""
    from wenart.blender import roof as R

    e = float(c["eave_m"])
    tan_p = math.tan(math.radians(pitch))
    u, n = house["axes"]["u"], house["axes"]["n"]
    hs, ht = w / 2.0 + e, d / 2.0 + e
    r, hl, hc = (u, hs, ht) if hs >= ht else (n, ht, hs)
    across = (-r[1], r[0])
    eqs, _names, _notes = R._rect_planes(world(0.0, d / 2.0), r, across, hl, hc, eave - e * tan_p, tan_p, "hip", None, "")
    outline = geom2d.ccw([world(-w / 2 - e, -e), world(w / 2 + e, -e), world(w / 2 + e, d + e), world(-w / 2 - e, d + e)])
    verts, faces, slots = R.roof_solid({"equations": eqs, "outline": outline, "thickness": float(c["roof_t_m"]),
                                        "openings": []})
    names = {R.SLOT_COVERING: "roof", R.SLOT_SOFFIT: "trim", R.SLOT_FASCIA: "trim"}
    out: dict = {}
    for f, sl in zip(faces, slots):
        out.setdefault(names[sl], []).append(f)
    res = []
    for slot, fs in out.items():
        used = sorted({i for f in fs for i in f})
        at = {i: k for k, i in enumerate(used)}
        res.append(([tuple(verts[i]) for i in used], [[at[i] for i in f] for f in fs], slot))
    return res


def _house_top(roof: str, eave: float, d: float, tc: dict, c: dict, chimney: bool, pitch: Optional[float] = None,
               w: Optional[float] = None) -> float:
    """The highest point of a neighbouring house (pure): a gable roof's ridge cap (a detached house's chimney with its
    cap), a hip roof's ridge (``w`` the width; the hip planes' top), a flat roof's coping (an apartment block's stair head
    with its coping)."""
    if roof == "hip":
        return eave + min(float(w if w is not None else d), d) / 2.0 * math.tan(math.radians(float(pitch or tc["pitch_deg"])))
    if roof == "gable":
        pitch = float(pitch or tc["pitch_deg"])
        tv = float(c["roof_t_m"]) / math.cos(math.radians(pitch))
        ridge = eave + d / 2.0 * math.tan(math.radians(pitch)) + tv
        if chimney:
            return ridge + float(c["chimney_m"][2]) + float(c["chimney_cap_m"][1])
        return ridge + float(c["ridge_cap_m"][1])
    top = eave + float(tc["parapet_m"]) + float(c["coping_t_m"])
    if tc.get("stair_head"):
        top = max(top, eave + float(c["stair_head_m"][2]) + float(c["coping_t_m"]))
    return top


def _with_article(label: str) -> str:
    """``label`` with its indefinite article (pure): "an apartment block", "a detached house"."""
    return ("an " if str(label)[:1].lower() in "aeiou" else "a ") + str(label)


def neighbour_houses(neighbours: Sequence[dict], terrain: dict, keep_out: Sequence = (), avoid: Sequence = (),
                     cfg: Optional[dict] = None, view_free: Sequence = (), own_storeys: Optional[int] = None,
                     climate: str = "temperate", family: Optional[str] = None,
                     roof_context: Optional[dict] = None) -> dict:
    """The house on each neighbour plot (pure; the comment above ``NEIGHBOUR_HOUSES``): ``{"houses": [{"id", "plot",
    "type" (detached | block_two | apartment), "type_reason", "footprint" (4 corners, counter-clockwise), "front" [a, b],
    "facing" (unit, out of the front), "width_m", "depth_m", "storeys", "roof" (gable | flat), "pitch_deg", "setback_m",
    "base_z", "ground_z", "eave_z", "top_z", "axes" {"u", "n", "origin"}, "facade", "roof_look", "window", "window_back", "glass", "trim",
    "plinth", "door", "chimney_look", "chimney" ({"s", "t"} or None), "stair_head" ({"s", "t"} or None), "inferred",
    "source", "context", "hidden_rays", "reason"}], "skipped": [{"plot", "reason"}], "own_storeys", "storey_range",
    "reason"}``. ``keep_out``: polygons no house comes within ``clear_m`` of (our plot, the building, the copies);
    ``avoid``: polygons a house never covers (the trees' crowns); ``view_free`` (13 Dec 2026, looks round L3:
    ``view_corridor``): polygons a house never covers, the strip the exterior views look through (a house is moved along
    its plot's front or left out, with the reason). ``own_storeys`` (looks round L6): our building's storeys (the type and
    the storeys of the neighbours follow it, ``storey_range``); ``climate`` and ``family`` choose the cladding, the roof and
    the colours. ``roof_context`` (looks round L8, ``neighbour_roof_context``): the roof every house takes (its type, pitch and
    material family; ``roof_source`` "context", the context kept as ``roof_context``); None keeps the per-type ``roofs`` list
    (``roof_source`` "default")."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    ours = [Polygon(p) for p in keep_out if len(p or []) >= 3]
    ours_u = unary_union(ours).buffer(float(c["clear_m"]), join_style=2) if ours else None
    blocks = [Polygon(p) for p in avoid if len(p or []) >= 3]
    blocks_u = unary_union(blocks).buffer(float(c["tree_clear_m"])) if blocks else None
    free = [Polygon(p) for p in view_free if len(p or []) >= 3]
    free_u = unary_union(free) if free else None
    lo, hi = storey_range(own_storeys, c)
    span = hi - lo + 1
    fam = str(family or "").strip().lower()
    palette = c["palettes"].get(fam) or c["palettes"]["default"]
    clim = climate if climate in c["roofs"] else "temperate"
    tile_set = c["roofs"]["mediterranean"] if clim == "mediterranean" else (c["family_roofs"].get(fam) or c["roofs"][clim])
    tile_set = _roof_slugs(tile_set, roof_context, c)
    houses, skipped = [], []
    for k, nb in enumerate(neighbours):
        ring = [tuple(map(float, p[:2])) for p in nb.get("polygon") or []]
        if len(ring) < 3:
            skipped.append({"plot": nb.get("id"), "reason": "no plot outline"})
            continue
        ring = geom2d.ccw(ring)
        plot = Polygon(ring)
        nb = dict(nb, polygon=ring)
        i = _front_edge(nb, keep_out)
        a, b = ring[i], ring[(i + 1) % len(ring)]
        ln = G.distance(a, b)
        if ln < 1e-6:
            skipped.append({"plot": nb.get("id"), "reason": "a degenerate front edge"})
            continue
        u = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
        n = (-u[1], u[0])                                   # into the plot (the ring is counter-clockwise)
        st = [((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1], (p[0] - a[0]) * n[0] + (p[1] - a[1]) * n[1]) for p in ring]
        depth = max(t for _s, t in st)
        cen = plot.centroid
        s_mid = ((cen.x - a[0]) * u[0] + (cen.y - a[1]) * u[1])
        t0 = float(c["front_m"])

        def world(s, t):
            return (a[0] + u[0] * s + n[0] * t, a[1] + u[1] * s + n[1] * t)

        want_storeys = lo + (k * int(c["storey_stride"]) + int(c["storey_offset"])) % span
        want = neighbour_type_for(want_storeys, k, own_storeys)
        found, typ = None, want
        whys: dict = {}
        for typ in c["type_order"][want]:
            whys[typ] = "the plot is too small for a house with its garden"
            tc = c["types"][typ]
            w0 = min(max(float(c["width_share"]) * ln, tc["width_m"][0]), tc["width_m"][1])
            d0 = min(max(float(c["depth_share"]) * depth, tc["depth_m"][0]), tc["depth_m"][1])
            for f in c["shrink"]:
                w = max(tc["width_m"][0], w0 * f) if f > 0 else tc["width_m"][0]
                d = max(tc["depth_m"][0], d0 * f) if f > 0 else tc["depth_m"][0]
                for sc in (s_mid, ln / 2.0):
                    rect = [world(sc - w / 2, t0), world(sc + w / 2, t0), world(sc + w / 2, t0 + d),
                            world(sc - w / 2, t0 + d)]
                    lot = Polygon([world(sc - w / 2 - c["side_m"], t0), world(sc + w / 2 + c["side_m"], t0),
                                   world(sc + w / 2 + c["side_m"], t0 + d + c["rear_m"]),
                                   world(sc - w / 2 - c["side_m"], t0 + d + c["rear_m"])])
                    if not plot.buffer(1e-6).contains(lot):
                        continue
                    foot = Polygon(rect)
                    if ours_u is not None and ours_u.intersects(foot):
                        whys[typ] = "it would come within the clearance of our plot"
                        continue
                    if blocks_u is not None and blocks_u.intersects(foot):
                        whys[typ] = "a tree stands where the house would go"
                        continue
                    if free_u is not None and free_u.intersects(foot):
                        whys[typ] = ("it would stand in the strip in front of the main facade that the exterior views "
                                     "look through")
                        continue
                    found = (rect, w, d, sc)
                    break
                if found:
                    break
            if found:
                break
        if found is None:
            skipped.append({"plot": nb.get("id"), "reason": whys[typ]})
            continue
        rect, w, d, sc = found
        tc = c["types"][typ]
        storeys = min(max(int(want_storeys), int(tc["storeys"][0])), int(tc["storeys"][1]))
        roof = roof_context["type"] if roof_context else tc["roofs"][k % len(tc["roofs"])]
        pitch = (float(roof_context["pitch_deg"] or tc["pitch_deg"]) if roof_context else float(tc["pitch_deg"])) \
            if roof != "flat" else None
        zs = [ground_z(terrain, x, y) for x, y in rect]
        ground_top = max(zs)
        base = min(zs) - float(c["sink_m"])
        eave = ground_top + float(c["plinth_m"]) + int(storeys) * float(c["storey_m"])
        chimney = bool(tc.get("chimney")) and roof == "gable"
        top = _house_top(roof, eave, d, tc, c, chimney, pitch, w)
        colour = palette[k % len(palette)]
        facade_mat = "render" if typ != "detached" else c["facades"][clim][k % len(c["facades"][clim])]
        facade = {"material": facade_mat, "colour": colour if facade_mat == "render" else None}
        roof_slug = tile_set[k % len(tile_set)] if roof != "flat" else c["flat_roof"]
        window_slug = c["windows"].get(fam) or c["windows"]["default"]
        foot = geom2d.ccw(rect)
        side = 1.0 if k % 2 == 0 else -1.0
        if own_storeys is None:
            storeys_why = "our building's height is not known: 1 to 2 storeys"
        else:
            storeys_why = f"our building has {int(own_storeys)} storeys: its neighbours have {lo} to {hi}"
        want_label = c["types"][want]["label"]
        if typ == want:
            type_reason = (f"{storeys} storeys (street range {lo}-{hi}; {storeys_why}), the plot's {w:.1f} x {d:.1f} m "
                           f"footprint")
        else:
            most = int(storeys) == int(tc["storeys"][1]) and int(want_storeys) > int(storeys)
            type_reason = (f"wanted {int(want_storeys)} storeys (street range {lo}-{hi}; {storeys_why}); "
                           f"{_with_article(want_label)} does not fit this plot ({whys[want]}): "
                           f"{_with_article(tc['label'])} of {storeys} storeys{' (its most)' if most else ''} is built, "
                           f"the plot's {w:.1f} x {d:.1f} m footprint")
        houses.append({
            "id": f"{nb.get('id')}_house", "plot": nb.get("id"), "type": typ, "type_reason": type_reason,
            "footprint": [[round(x, 4), round(y, 4)] for x, y in foot],
            "front": [list(a), list(b)], "facing": [round(-n[0], 6), round(-n[1], 6)],
            "width_m": round(w, 3), "depth_m": round(d, 3), "storeys": int(storeys), "roof": roof,
            "pitch_deg": pitch, "roof_type": roof, "roof_source": "context" if roof_context else "default",
            "roof_context": dict(roof_context) if roof_context else None, "setback_m": t0,
            "base_z": round(base, 4), "ground_z": round(ground_top, 4), "eave_z": round(eave, 4), "top_z": round(top, 4),
            "axes": {"u": [round(u[0], 9), round(u[1], 9)], "n": [round(n[0], 9), round(n[1], 9)],
                     "origin": [round(v, 6) for v in world(sc, t0)]},
            "facade": facade, "roof_look": {"material": roof_slug, "colour": None},
            "window": {"material": window_slug, "colour": None}, "window_back": dict(c["window_back"]), "glass": {"material": "glass", "colour": None},
            "trim": dict(c["trim"]), "plinth": {"material": c["plinth"], "colour": None},
            "door": {"material": c["doors"][k % len(c["doors"])], "colour": None},
            "chimney_look": {"material": c["chimney"], "colour": None},
            "chimney": {"s": round(side * (w / 2.0 - float(c["chimney_edge_m"])), 3), "t": round(d / 2.0, 3)} if chimney else None,
            "stair_head": {"s": round(-side * w * float(c["stair_head_s_share"]), 3),
                           "t": round(d * float(c["stair_head_t_share"]), 3)} if tc.get("stair_head") and roof == "flat" else None,
            "inferred": True, "source": "inferred", "context": True, "hidden_rays": list(c["hidden_rays"]),
            "reason": (f"a neighbouring house on {nb.get('id')}: a {int(storeys)}-storey {tc['label']} ({type_reason}) "
                       f"with a {roof} roof{' (' + roof_context['reason'] + ')' if roof_context else ''}, {w:.1f} x {d:.1f} m, set back {t0:g} m from its front (the fence edge with "
                       f"the gate, towards the road), {facade_mat} in {colour} and {roof_slug}, windows with reveals, "
                       f"frames, sills and lintels, a door with a frame and a canopy, a plinth (no neighbours drawn; "
                       f"site context, hidden from the haze volume only; inferred)")})
    reason = (f"{len(houses)} neighbouring house(s) on the {len(neighbours)} fenced neighbour plot(s), "
              f"{len(skipped)} plot(s) left empty (no neighbours drawn; site context; inferred)")
    return {"houses": houses, "skipped": skipped, "own_storeys": own_storeys, "storey_range": [lo, hi], "reason": reason}


def house_resized(house: dict, terrain: dict, width: float, depth: float, front_t: Optional[float] = None,
                  cfg: Optional[dict] = None) -> dict:
    """A copy of the neighbouring ``house`` with another size and, with ``front_t``, another setback (pure; looks round L8,
    15 Dec 2026): the same type, storeys, roof, looks and front line, the middle of its front wall kept along the front
    (``axes.u``), the front wall ``front_t`` m into the plot (``setback_m``); the footprint, the ground, base, eave and top
    heights, the chimney and the stair head follow (``neighbour_houses`` computes them the same way)."""
    import copy

    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    tc = c["types"][house.get("type") or "detached"]
    u, n, o = house["axes"]["u"], house["axes"]["n"], house["axes"]["origin"]
    t_old = float(house["setback_m"])
    t_new = t_old if front_t is None else float(front_t)
    o2 = (float(o[0]) + n[0] * (t_new - t_old), float(o[1]) + n[1] * (t_new - t_old))
    w, d = float(width), float(depth)

    def world(s_, t_):
        return (o2[0] + u[0] * s_ + n[0] * t_, o2[1] + u[1] * s_ + n[1] * t_)

    rect = [world(-w / 2, 0.0), world(w / 2, 0.0), world(w / 2, d), world(-w / 2, d)]
    zs = [ground_z(terrain, x, y) for x, y in rect]
    ground_top = max(zs)
    eave = ground_top + float(c["plinth_m"]) + int(house["storeys"]) * float(c["storey_m"])
    out = copy.deepcopy(house)
    out["footprint"] = [[round(x, 4), round(y, 4)] for x, y in geom2d.ccw(rect)]
    out.update(width_m=round(w, 3), depth_m=round(d, 3), setback_m=t_new, base_z=round(min(zs) - float(c["sink_m"]), 4),
               ground_z=round(ground_top, 4), eave_z=round(eave, 4))
    out["top_z"] = round(_house_top(house["roof"], eave, d, tc, c, bool(house.get("chimney")), house.get("pitch_deg"), w), 4)
    out["axes"]["origin"] = [round(o2[0], 6), round(o2[1], 6)]
    if house.get("chimney"):
        side = 1.0 if float(house["chimney"]["s"]) >= 0.0 else -1.0
        out["chimney"] = {"s": round(side * (w / 2.0 - float(c["chimney_edge_m"])), 3), "t": round(d / 2.0, 3)}
    if house.get("stair_head"):
        side = -1.0 if float(house["stair_head"]["s"]) >= 0.0 else 1.0
        out["stair_head"] = {"s": round(-side * w * float(c["stair_head_s_share"]), 3),
                             "t": round(d * float(c["stair_head_t_share"]), 3)}
    return out


def neighbour_relax_record(nh: Optional[dict]) -> Optional[dict]:
    """The relaxed neighbour set of a site plan's ``neighbour_houses`` as a record to store (pure; review pass 1, F7, looks
    round L8): ``{"houses": [the records of the houses that were changed and still stand], "garden": [the ``skipped`` entries of
    the plots left as garden], "relaxed": [the relax records]}``, or None when nothing was relaxed. ``build.main`` writes it into
    the built building's site record; ``site_plan`` replays it (``apply_neighbour_relax``), so the CPU models made after the
    build (the exterior checks, the agent's tools, the critic) see the street the scene was built with."""
    import copy

    if not isinstance(nh, dict) or not nh.get("relaxed"):
        return None
    return {"houses": [copy.deepcopy(h) for h in nh.get("houses") or [] if h.get("relaxed")],
            "garden": [copy.deepcopy(x) for x in nh.get("skipped") or [] if x.get("relaxed")],
            "relaxed": copy.deepcopy(nh["relaxed"])}


def apply_neighbour_relax(nh: dict, record: Optional[dict]) -> dict:
    """``nh`` (a ``neighbour_houses`` result) with the stored relax record replayed (pure; ``nh`` changes in place and is
    returned): a stored house replaces the house of the same id, a plot left as garden loses its house (its ``skipped`` entry
    comes from the record), the relax records are kept. A record whose house is not in ``nh`` is ignored (the street changed:
    the record belonged to another one)."""
    import copy

    if not isinstance(record, dict) or not isinstance(nh, dict):
        return nh
    by_id = {h.get("id"): at for at, h in enumerate(nh.get("houses") or [])}
    hit = False
    orig = nh.setdefault("relax_original", {})      # N1: the street as it was planned, so a replan starts from it (``ExteriorModel.neighbour_unrelax``)
    for h in record.get("houses") or []:
        at = by_id.get(h.get("id"))
        if at is not None:
            orig.setdefault(h["id"], {"house": copy.deepcopy(nh["houses"][at]), "index": at})
            nh["houses"][at] = copy.deepcopy(h)
            hit = True
    for g in record.get("garden") or []:
        at = next((i for i, h in enumerate(nh["houses"]) if h.get("id") == g.get("house")), None)
        if at is not None:
            orig.setdefault(g["house"], {"house": copy.deepcopy(nh["houses"][at]), "index": at})
            nh["houses"].pop(at)
            nh.setdefault("skipped", []).append(copy.deepcopy(g))
            hit = True
    if hit:
        nh["relaxed"] = copy.deepcopy(record.get("relaxed") or [])
    elif not orig:
        nh.pop("relax_original", None)
    return nh


def house_far_side_t(house: dict, plot_ring: Sequence, cfg: Optional[dict] = None) -> Optional[float]:
    """The setback (front wall to the plot's front edge) that puts the house at the far side of its plot (pure; looks
    round L8): the plot's depth along ``axes.n`` less the house's depth and ``rear_m``; None when that is not deeper than
    the present setback by ``far_gain_m`` or the lot (the house with ``side_m`` and ``rear_m``) would leave the plot."""
    from shapely.geometry import Polygon

    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    if len(plot_ring or []) < 3:
        return None
    u, n, o = house["axes"]["u"], house["axes"]["n"], house["axes"]["origin"]
    a = house["front"][0]
    depth_plot = max((float(p[0]) - a[0]) * n[0] + (float(p[1]) - a[1]) * n[1] for p in plot_ring)
    d, w, t_old = float(house["depth_m"]), float(house["width_m"]), float(house["setback_m"])
    t_new = depth_plot - d - float(c["rear_m"])
    if t_new < t_old + float(c["far_gain_m"]):
        return None
    sh = t_new - t_old
    ox, oy = float(o[0]) + n[0] * sh, float(o[1]) + n[1] * sh

    def world(s_, t_):
        return (ox + u[0] * s_ + n[0] * t_, oy + u[1] * s_ + n[1] * t_)

    sd, rr = float(c["side_m"]), float(c["rear_m"])
    lot = Polygon([world(-w / 2 - sd, 0.0), world(w / 2 + sd, 0.0), world(w / 2 + sd, d + rr), world(-w / 2 - sd, d + rr)])
    if not Polygon([(float(p[0]), float(p[1])) for p in plot_ring]).buffer(1e-6).contains(lot):
        return None
    return t_new


def _house_frame(house: dict):
    """``(world, w, d, base, eave, ground)`` of a neighbouring house: ``world(s, t)`` maps its (along the front, into the
    plot) plan coordinates to the plan."""
    u, n = house["axes"]["u"], house["axes"]["n"]
    o = house["axes"]["origin"]                       # the middle of the front wall at ground level, plan only

    def world(s, t):
        return (o[0] + u[0] * s + n[0] * t, o[1] + u[1] * s + n[1] * t)

    return (world, float(house["width_m"]), float(house["depth_m"]), float(house["base_z"]), float(house["eave_z"]),
            float(house["ground_z"]))


def neighbour_house_shell(house: dict, cfg: Optional[dict] = None) -> tuple[list, list, list[str]]:
    """``(verts, faces, slots)`` of one neighbouring house's plain massing (pure; the planner's model, looks round L6): the
    body (a box, with the two gable triangles for a ``gable`` roof), the roof (two slabs over the eaves with ``eave_m``
    overhang, or a flat roof face and a parapet). No openings and no details; the same outline, eaves and height as
    ``neighbour_house_parts`` (the ray casts of the exterior views stay cheap). ``slots`` per face: ``facade``, ``roof`` or
    ``flat_roof``."""
    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    tc = c["types"][house.get("type") or "detached"]
    world, w, d, base, eave, _ground = _house_frame(house)
    u, n, o = house["axes"]["u"], house["axes"]["n"], house["axes"]["origin"]
    parts: list = []

    def add(vf, slot):
        parts.append((vf[0], vf[1], slot))

    rect = [world(-w / 2, 0.0), world(w / 2, 0.0), world(w / 2, d), world(-w / 2, d)]
    if house["roof"] == "gable":
        pitch = float(house.get("pitch_deg") or tc["pitch_deg"])
        tan_p = math.tan(math.radians(pitch))
        tv = float(c["roof_t_m"]) / math.cos(math.radians(pitch))
        ridge = eave + d / 2.0 * tan_p
        # the walls with their gables: the pentagon in the (t, z) plane, pushed along the front (``along`` = n)
        add(geom2d.extrude_profile([(0.0, base), (d, base), (d, eave), (d / 2.0, ridge), (0.0, eave)], o, n, w),
            "facade")
        e = float(c["eave_m"])
        for prof in ([(-e, eave - e * tan_p), (d / 2.0, ridge), (d / 2.0, ridge + tv), (-e, eave - e * tan_p + tv)],
                     [(d / 2.0, ridge), (d + e, eave - e * tan_p), (d + e, eave - e * tan_p + tv), (d / 2.0, ridge + tv)]):
            add(geom2d.extrude_profile(prof, o, n, w + 2.0 * e), "roof")
    elif house["roof"] == "hip":
        add(geom2d.prism(rect, base, eave), "facade")
        for vf in _hip_solid(house, c, world, w, d, eave, float(house.get("pitch_deg") or tc["pitch_deg"])):
            add(vf[:2], vf[2])
    else:
        add(geom2d.prism(rect, base, eave), "facade")
        pw, ph = float(c["parapet_w_m"]), float(tc["parapet_m"])
        add(geom2d.prism([world(-w / 2 + pw, pw), world(w / 2 - pw, pw), world(w / 2 - pw, d - pw),
                          world(-w / 2 + pw, d - pw)], eave, eave + float(c["flat_roof_t_m"])), "flat_roof")
        for strip in ([(-w / 2, 0.0), (w / 2, 0.0), (w / 2, pw), (-w / 2, pw)],
                      [(-w / 2, d - pw), (w / 2, d - pw), (w / 2, d), (-w / 2, d)],
                      [(-w / 2, pw), (-w / 2 + pw, pw), (-w / 2 + pw, d - pw), (-w / 2, d - pw)],
                      [(w / 2 - pw, pw), (w / 2, pw), (w / 2, d - pw), (w / 2 - pw, d - pw)]):
            add(geom2d.prism([world(s, t) for s, t in strip], eave, eave + ph), "facade")
        if house.get("stair_head"):
            sh = house["stair_head"]
            sw, sd, shh = (float(v) for v in c["stair_head_m"])
            add(geom2d.prism([world(sh["s"] - sw / 2, sh["t"] - sd / 2), world(sh["s"] + sw / 2, sh["t"] - sd / 2),
                              world(sh["s"] + sw / 2, sh["t"] + sd / 2), world(sh["s"] - sw / 2, sh["t"] + sd / 2)],
                             eave, eave + shh), "facade")
    verts, faces, slots = [], [], []
    for v, f, slot in parts:
        k = len(verts)
        verts.extend(v)
        faces.extend([[k + i for i in face] for face in f])
        slots.extend([slot] * len(f))
    return verts, faces, slots


def _normal_of(pts: Sequence[Sequence[float]]) -> tuple[float, float, float]:
    """The (Newell) normal of a planar polygon of 3D points (pure; not normalised)."""
    nx = ny = nz = 0.0
    for i in range(len(pts)):
        x0, y0, z0 = pts[i]
        x1, y1, z1 = pts[(i + 1) % len(pts)]
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    return nx, ny, nz


def _facing(pts: Sequence[Sequence[float]], hint: Sequence[float]) -> list:
    """The polygon ``pts`` wound so its normal points along ``hint`` (pure)."""
    nx, ny, nz = _normal_of(pts)
    return list(pts) if nx * hint[0] + ny * hint[1] + nz * hint[2] >= 0.0 else list(reversed(pts))


def _wall_panels(length: float, z0: float, z1: float, holes: Sequence[tuple]) -> list[tuple]:
    """``[(a0, a1, za, zb)]`` rectangles that tile the wall ``[0, length] x [z0, z1]`` minus the ``holes`` ``(a0, a1, za, zb)``
    (pure; looks round L6): the wall is cut at every hole's heights; in each band the intervals between the holes that span
    it are walls."""
    zs = sorted({z0, z1, *[min(max(h[2], z0), z1) for h in holes], *[min(max(h[3], z0), z1) for h in holes]})
    out: list = []
    for za, zb in zip(zs, zs[1:]):
        if zb - za < 1e-6:
            continue
        spans = sorted((max(0.0, h[0]), min(length, h[1])) for h in holes if h[2] <= za + 1e-6 and h[3] >= zb - 1e-6)
        at = 0.0
        for s0, s1 in spans:
            if s0 > at + 1e-6:
                out.append((at, s0, za, zb))
            at = max(at, s1)
        if length > at + 1e-6:
            out.append((at, length, za, zb))
    return out


def neighbour_house_parts(house: dict, cfg: Optional[dict] = None) -> tuple[list, list, list[str]]:
    """``(verts, faces, slots)`` of one neighbouring house as it is built (pure; looks round L6, the comment above
    ``NEIGHBOUR_HOUSES``): the outer walls cut at every opening of ``neighbour_house_openings`` (a reveal of ``reveal_m``
    round each, a dark back in the reveal, a frame of four bars and a mullion, the glass in the frame, a sill below and a
    lintel above; the door with its frame, its leaf set back, a canopy and a step), a plinth round the foot, the floor and the
    top cap that close the skin, and the roof: a gable roof (slabs with ``eave_m`` overhang, the two gable triangles, a fascia
    board along each eave, a ridge cap, a detached house's chimney) or a flat roof (a roof face, a parapet with a coping, an
    apartment block's stair head). ``slots`` per face: ``facade``, ``roof``, ``flat_roof``, ``window`` (the frames), ``window_back`` (the dark room behind the glass: its own dark look, never the frame's), ``glass``, ``trim`` (sills, lintels, canopy, fascia, coping, caps), ``plinth`` (and the step), ``door`` or
    ``chimney``."""
    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    tc = c["types"][house.get("type") or "detached"]
    world, w, d, base, eave, ground = _house_frame(house)
    u, n, o = house["axes"]["u"], house["axes"]["n"], house["axes"]["origin"]
    parts: list = []

    def add(vf, slot):
        parts.append((vf[0], vf[1], slot))

    def quad(pts, hint, slot):
        add((_facing(pts, hint), [[0, 1, 2, 3]]), slot)

    # the walls, counter-clockwise from outside: front, right, back, left (their start in (s, t) plan coordinates)
    corners = ((-w / 2, 0.0), (w / 2, 0.0), (w / 2, d), (-w / 2, d))
    openings = neighbour_house_openings(house, c)
    reveal, fw, fd = float(c["reveal_m"]), float(c["frame_w_m"]), float(c["frame_d_m"])
    plinth_top = ground + float(c["plinth_m"])
    for wi in range(4):
        (s0, t0), (s1, t1) = corners[wi], corners[(wi + 1) % 4]
        p0, p1 = world(s0, t0), world(s1, t1)
        length = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        e = ((p1[0] - p0[0]) / length, (p1[1] - p0[1]) / length)
        m = (e[1], -e[0])                              # outward: to the right of the wall's direction

        def W(a, z, dd, p0=p0, e=e, m=m):
            return (p0[0] + e[0] * a + m[0] * dd, p0[1] + e[1] * a + m[1] * dd, z)

        def box(a0, a1, d0, d1, z0, z1, slot, p0=p0, e=e, m=m):
            ring = [(p0[0] + e[0] * a + m[0] * dd, p0[1] + e[1] * a + m[1] * dd) for a, dd in
                    ((a0, d0), (a1, d0), (a1, d1), (a0, d1))]
            add(geom2d.prism(ring, z0, z1), slot)

        e3, m3 = (e[0], e[1], 0.0), (m[0], m[1], 0.0)
        mine = [op for op in openings if op["wall"] == wi]
        for a0, a1, za, zb in _wall_panels(length, base, eave, [(op["a0"], op["a1"], op["z0"], op["z1"]) for op in mine]):
            quad([W(a0, za, 0.0), W(a1, za, 0.0), W(a1, zb, 0.0), W(a0, zb, 0.0)], m3, "facade")
        for op in mine:
            a0, a1, z0, z1 = op["a0"], op["a1"], op["z0"], op["z1"]
            quad([W(a0, z0, 0.0), W(a0, z0, -reveal), W(a0, z1, -reveal), W(a0, z1, 0.0)], e3, "facade")      # jambs
            quad([W(a1, z0, 0.0), W(a1, z0, -reveal), W(a1, z1, -reveal), W(a1, z1, 0.0)], (-e[0], -e[1], 0.0), "facade")
            quad([W(a0, z1, 0.0), W(a1, z1, 0.0), W(a1, z1, -reveal), W(a0, z1, -reveal)], (0.0, 0.0, -1.0), "facade")
            quad([W(a0, z0, -reveal), W(a1, z0, -reveal), W(a1, z0, 0.0), W(a0, z0, 0.0)], (0.0, 0.0, 1.0),
                 "plinth" if op["kind"] == "door" else "facade")                            # the door's threshold: the plinth look
            quad([W(a0, z0, -reveal), W(a1, z0, -reveal), W(a1, z1, -reveal), W(a0, z1, -reveal)], m3, "window_back")  # the dark room behind
            lintel = [a0 - float(c["lintel_ears_m"]), a1 + float(c["lintel_ears_m"])]
            box(lintel[0], lintel[1], 0.0, float(c["lintel_proud_m"]), z1, z1 + float(c["lintel_h_m"]), "trim")
            if op["kind"] == "window":
                box(a0, a1, -reveal, -reveal + fd, z0, z0 + fw, "window")                                       # the frame
                box(a0, a1, -reveal, -reveal + fd, z1 - fw, z1, "window")
                box(a0, a0 + fw, -reveal, -reveal + fd, z0 + fw, z1 - fw, "window")
                box(a1 - fw, a1, -reveal, -reveal + fd, z0 + fw, z1 - fw, "window")
                if a1 - a0 > float(c["mullion_over_m"]):
                    mid = (a0 + a1) / 2.0
                    box(mid - fw * float(c["mullion_share"]), mid + fw * float(c["mullion_share"]), -reveal, -reveal + fd, z0 + fw, z1 - fw, "window")
                quad([W(a0 + fw, z0 + fw, -reveal + fd / 2), W(a1 - fw, z0 + fw, -reveal + fd / 2),
                      W(a1 - fw, z1 - fw, -reveal + fd / 2), W(a0 + fw, z1 - fw, -reveal + fd / 2)], m3, "glass")
                ears = float(c["sill_ears_m"])
                box(a0 - ears, a1 + ears, -float(c["sill_back_m"]), float(c["sill_proud_m"]), z0 - float(c["sill_t_m"]),
                    z0 + float(c["sill_lap_m"]), "trim")
            else:                                                                                               # the door
                dfw = fw + float(c["door_frame_extra_m"])
                box(a0, a0 + dfw, -reveal, -reveal + fd, z0, z1, "window")
                box(a1 - dfw, a1, -reveal, -reveal + fd, z0, z1, "window")
                box(a0 + dfw, a1 - dfw, -reveal, -reveal + fd, z1 - dfw, z1, "window")
                leaf = -reveal + float(c["door_set_m"])
                box(a0 + dfw, a1 - dfw, leaf, leaf + float(c["door_leaf_t_m"]), z0, z1 - dfw, "door")
                cw, cdp, ct = (float(v) for v in c["canopy_m"])
                mid = (a0 + a1) / 2.0
                zc = z1 + float(c["canopy_gap_m"])
                box(mid - cw / 2, mid + cw / 2, 0.0, cdp, zc, zc + ct, "trim")
                sw, sdp = (float(v) for v in c["step_m"])
                box(mid - sw / 2, mid + sw / 2, 0.0, sdp, base, z0, "plinth")
    # the plinth: four strips outside the walls (``plinth_proud_m`` thick, ``plinth_inset_m`` into the wall line so no face
    # lies on a wall quad; none stands inside the footprint, so the door's threshold is no coplanar pair), then the floor and
    # the top cap that close the skin
    pp, pi = float(c["plinth_proud_m"]), float(c["plinth_inset_m"])
    for strip in ([(-w / 2 - pp, -pp), (w / 2 + pp, -pp), (w / 2 + pp, pi), (-w / 2 - pp, pi)],
                  [(-w / 2 - pp, d - pi), (w / 2 + pp, d - pi), (w / 2 + pp, d + pp), (-w / 2 - pp, d + pp)],
                  [(-w / 2 - pp, pi), (-w / 2 + pi, pi), (-w / 2 + pi, d - pi), (-w / 2 - pp, d - pi)],
                  [(w / 2 - pi, pi), (w / 2 + pp, pi), (w / 2 + pp, d - pi), (w / 2 - pi, d - pi)]):
        add(geom2d.prism([world(s_, t_) for s_, t_ in strip], base, plinth_top), "plinth")
    rect3 = [world(-w / 2, 0.0), world(w / 2, 0.0), world(w / 2, d), world(-w / 2, d)]
    add(([(x, y, base) for x, y in reversed(rect3)], [[0, 1, 2, 3]]), "facade")
    add(([(x, y, eave) for x, y in rect3], [[0, 1, 2, 3]]), "roof" if house["roof"] in ("gable", "hip") else "flat_roof")
    if house["roof"] == "hip":
        for vf in _hip_solid(house, c, world, w, d, eave, float(house.get("pitch_deg") or tc["pitch_deg"])):
            add(vf[:2], vf[2])
    elif house["roof"] == "gable":
        pitch = float(house.get("pitch_deg") or tc["pitch_deg"])
        tan_p = math.tan(math.radians(pitch))
        tv = float(c["roof_t_m"]) / math.cos(math.radians(pitch))
        ridge = eave + d / 2.0 * tan_p
        gt = float(c["gable_t_m"])
        for sgn in (-1.0, 1.0):                         # the gable triangles on the two end walls
            add(geom2d.extrude_profile([(0.0, eave), (d, eave), (d / 2.0, ridge)], world(sgn * (w / 2 - gt / 2), 0.0), n, gt),
                "facade")
        e = float(c["eave_m"])
        for prof in ([(-e, eave - e * tan_p), (d / 2.0, ridge), (d / 2.0, ridge + tv), (-e, eave - e * tan_p + tv)],
                     [(d / 2.0, ridge), (d + e, eave - e * tan_p), (d + e, eave - e * tan_p + tv), (d / 2.0, ridge + tv)]):
            add(geom2d.extrude_profile(prof, o, n, w + 2.0 * e), "roof")
        fh, ft = float(c["fascia_h_m"]), float(c["fascia_t_m"])
        zf1 = eave - e * tan_p + tv
        for t0_, t1_ in ((-e - ft, -e), (d + e, d + e + ft)):          # the fascia board along each eave
            add(geom2d.prism([world(-w / 2 - e, t0_), world(w / 2 + e, t0_), world(w / 2 + e, t1_), world(-w / 2 - e, t1_)],
                             zf1 - fh, zf1), "trim")
        rw, rh = (float(v) for v in c["ridge_cap_m"])
        add(geom2d.prism([world(-w / 2 - e, d / 2 - rw / 2), world(w / 2 + e, d / 2 - rw / 2),
                          world(w / 2 + e, d / 2 + rw / 2), world(-w / 2 - e, d / 2 + rw / 2)],
                         ridge + tv - float(c["ridge_cap_sink_m"]), ridge + tv + rh), "roof")
        ch = house.get("chimney")
        if ch:
            cs, ct_, chh = (float(v) for v in c["chimney_m"])
            cap_w, cap_t = (float(v) for v in c["chimney_cap_m"])
            stack_top = ridge + tv + chh
            add(geom2d.prism([world(ch["s"] - cs / 2, ch["t"] - ct_ / 2), world(ch["s"] + cs / 2, ch["t"] - ct_ / 2),
                              world(ch["s"] + cs / 2, ch["t"] + ct_ / 2), world(ch["s"] - cs / 2, ch["t"] + ct_ / 2)],
                             ridge - float(c["chimney_foot_m"]), stack_top), "chimney")
            add(geom2d.prism([world(ch["s"] - cap_w / 2, ch["t"] - cap_w / 2), world(ch["s"] + cap_w / 2, ch["t"] - cap_w / 2),
                              world(ch["s"] + cap_w / 2, ch["t"] + cap_w / 2), world(ch["s"] - cap_w / 2, ch["t"] + cap_w / 2)],
                             stack_top, stack_top + cap_t), "trim")
    else:
        pw, ph = float(c["parapet_w_m"]), float(tc["parapet_m"])
        cp, ct = float(c["coping_proud_m"]), float(c["coping_t_m"])
        for strip in ([(-w / 2, 0.0), (w / 2, 0.0), (w / 2, pw), (-w / 2, pw)],
                      [(-w / 2, d - pw), (w / 2, d - pw), (w / 2, d), (-w / 2, d)],
                      [(-w / 2, pw), (-w / 2 + pw, pw), (-w / 2 + pw, d - pw), (-w / 2, d - pw)],
                      [(w / 2 - pw, pw), (w / 2, pw), (w / 2, d - pw), (w / 2 - pw, d - pw)]):
            add(geom2d.prism([world(s, t) for s, t in strip], eave, eave + ph), "facade")
        for strip in ([(-w / 2 - cp, -cp), (w / 2 + cp, -cp), (w / 2 + cp, pw + cp), (-w / 2 - cp, pw + cp)],
                      [(-w / 2 - cp, d - pw - cp), (w / 2 + cp, d - pw - cp), (w / 2 + cp, d + cp), (-w / 2 - cp, d + cp)],
                      [(-w / 2 - cp, pw), (-w / 2 + pw + cp, pw), (-w / 2 + pw + cp, d - pw), (-w / 2 - cp, d - pw)],
                      [(w / 2 - pw - cp, pw), (w / 2 + cp, pw), (w / 2 + cp, d - pw), (w / 2 - pw - cp, d - pw)]):
            add(geom2d.prism([world(s, t) for s, t in strip], eave + ph, eave + ph + ct), "trim")
        sh = house.get("stair_head")
        if sh:
            sw, sd, shh = (float(v) for v in c["stair_head_m"])
            add(geom2d.prism([world(sh["s"] - sw / 2, sh["t"] - sd / 2), world(sh["s"] + sw / 2, sh["t"] - sd / 2),
                              world(sh["s"] + sw / 2, sh["t"] + sd / 2), world(sh["s"] - sw / 2, sh["t"] + sd / 2)],
                             eave, eave + shh), "facade")
            add(geom2d.prism([world(sh["s"] - sw / 2 - cp, sh["t"] - sd / 2 - cp),
                              world(sh["s"] + sw / 2 + cp, sh["t"] - sd / 2 - cp),
                              world(sh["s"] + sw / 2 + cp, sh["t"] + sd / 2 + cp),
                              world(sh["s"] - sw / 2 - cp, sh["t"] + sd / 2 + cp)], eave + shh, eave + shh + ct), "trim")
    verts, faces, slots = [], [], []
    for v, f, slot in parts:
        k = len(verts)
        verts.extend(v)
        faces.extend([[k + i for i in face] for face in f])
        slots.extend([slot] * len(f))
    return verts, faces, slots


def clear_context_for_houses(ctx: Optional[dict], houses: Sequence[dict], margin: float = 1.0) -> Optional[dict]:
    """The horizon context without the trees whose crown (``width`` / 2 + ``margin``) touches a neighbouring house
    (pure; 2 Nov 2026): a copy of ``ctx`` with ``trees``, ``count`` and ``species`` updated and
    ``cleared_for_houses`` (the number left out); ``ctx`` itself when nothing is in the way."""
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union

    if not ctx or not ctx.get("trees") or not houses:
        return ctx
    foot = unary_union([Polygon(h["footprint"]) for h in houses])
    keep = [t for t in ctx["trees"]
            if not foot.intersects(Point(t["center"][0], t["center"][1]).buffer(float(t["width"]) / 2.0 + margin))]
    gone = len(ctx["trees"]) - len(keep)
    if not gone:
        return ctx
    species: dict = {}
    for t in keep:
        species[t["species"]] = species.get(t["species"], 0) + 1
    return dict(ctx, trees=keep, count=len(keep), species=species, cleared_for_houses=gone,
                reason=f"{ctx.get('reason')}; {gone} context tree(s) left out where the neighbouring houses stand")


def extend_drives(pfs: Sequence[dict], links: Sequence[dict]) -> list[str]:
    """Grow each road platform by its links to the plot's edge (in place; lesson UL162): the drive runs on in its own
    paving (one polygon, one slab). Returns the ids of the links made."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    made = []
    by = {pf["id"]: pf for pf in pfs}
    for ln in links:
        pf = by.get(ln["platform"])
        if pf is None:
            continue
        u = unary_union([Polygon(pf["polygon"]).buffer(0.001, join_style=2), Polygon(ln["polygon"]).buffer(0.001,
                                                                                                         join_style=2)])
        if u.geom_type != "Polygon":
            continue
        pf["polygon"] = geom2d.ccw(geom2d.clean_polygon([tuple(c) for c in list(u.exterior.coords)[:-1]]))
        pf.setdefault("links", []).append({"id": ln["id"], "reason": ln["reason"]})
        made.append(ln["id"])
    return made


def inferred_forecourt(building: dict, levels: Sequence[dict], terrain: dict, outline: Sequence[Sequence[float]],
                       outlines: Optional[dict], plot: Sequence, main: Optional[dict] = None) -> Optional[dict]:
    """real10 (1 Nov 2026, lesson UL252: no site drawn: an inferred street, pavement, entrance and planting): the
    paved forecourt of the main entrance (the widest entrance door on the main facade, ``main_facade``) from the
    facade to the inferred plot's edge, ``FORECOURT["width"]`` (the door + 1 m a side, within the bounds), where the
    street comes (``with_outside_roads``: its open end meets a street outside the plot). ``{"id", "polygon",
    "opening_id", "reason"}`` or None."""
    if len(outline) < 3 or len(plot or []) < 3:
        return None
    # 13 Dec 2026 (S5, review 4): no paving against the face of a door under the ground whose way down is not built;
    # (L3, review 2): nor at a door in a ground conflict
    ents = [e for e in entrances(building, levels, terrain, outline, outlines)
            if ground_conflict(e, terrain) is None and not e.get("way_down_unbuilt")]
    main = main or main_facade(building, levels, terrain, outline, outlines)
    pick = [e for e in ents if e["axis"] == main["axis"]] or ents
    if not pick:
        return None
    e = max(pick, key=lambda e: (e["width"], e["opening_id"]))
    # 2 Nov 2026 (real06's veranda door landed on the forecourt instead of its drawn veranda): a door that opens onto a
    # drawn outdoor space (a veranda, a terrace) has its landing; no forecourt is inferred in front of it
    rec = next((r for r in (building.get("site") or {}).get("entrances") or []
                if isinstance(r, dict) and r.get("door_id") == e["opening_id"]), None)
    if rec is not None and rec.get("onto"):
        return None
    (cx, cy), (ox, oy) = e["centre"], e["outward"]
    start = (cx + ox * e["half_t"], cy + oy * e["half_t"])
    reach = ray_exit(start, (ox, oy), geom2d.ccw(plot))
    if reach is None or reach < 1.0:
        return None
    w = min(max(e["width"] + 2.0, FORECOURT["width"][0]), FORECOURT["width"][1])
    ux, uy = -oy, ox
    end = (start[0] + ox * reach, start[1] + oy * reach)
    poly = [(start[0] - ux * w / 2, start[1] - uy * w / 2), (start[0] + ux * w / 2, start[1] + uy * w / 2),
            (end[0] + ux * w / 2, end[1] + uy * w / 2), (end[0] - ux * w / 2, end[1] - uy * w / 2)]
    return {"id": "forecourt_inferred", "polygon": geom2d.ccw([[round(x, 4), round(y, 4)] for x, y in poly]),
            "opening_id": e["opening_id"],
            "reason": f"no site plan: a {w:.1f} m paved forecourt from the main entrance {e['opening_id']} to the "
                      f"plot's edge, where the street comes (lesson UL252, inferred)"}


FORECOURT = {"width": (3.0, 8.0)}


def drawn_surfaces(site: dict) -> list[dict]:
    """The site's drawn paving, parking and pools as surfaces for ``road_dead_ends`` (pure): ``[{"id", "kind", "polygon"}]``
    (``PLATFORM_KINDS``)."""
    surf = []
    for key in ("paving", "parking", "pools"):
        for a in _built(site.get(key)):
            if len(a.get("polygon") or []) >= 3:
                surf.append({"id": str(a.get("id")), "kind": PLATFORM_KINDS[key], "polygon": geom2d.ccw(a["polygon"])})
    return surf


def with_outside_roads(site: dict, plot: Sequence, extent: Sequence, outline: Sequence = (),
                       copy_holes: Sequence = (), extra: Sequence[dict] = (),
                       seeds: Sequence[dict] = (), keep_free: Sequence = ()) -> tuple[dict, dict]:
    """``(site, roads)`` (pure; lesson UL162): the site's drawn paving, parking and pools as surfaces, their road dead
    ends (``outside_roads``), and a copy of ``site`` whose parking areas have grown by their links to the plot's
    edge (``extend_drives``); ``site`` itself is unchanged."""
    surf = drawn_surfaces(site)
    surf.extend(dict(x) for x in extra)              # real10: the inferred forecourt, a way in from the street
    roads = outside_roads(surf, plot, extent, outline, copy_holes, seeds=seeds, keep_free=keep_free)
    if not roads["links"]:
        return site, roads
    extend_drives(surf, roads["links"])
    grown = {p["id"]: p for p in surf if p.get("links")}
    out = dict(site)
    out["parking"] = [dict(a, polygon=[list(q) for q in grown[str(a.get("id"))]["polygon"]],
                           links=grown[str(a.get("id"))]["links"]) if str(a.get("id")) in grown else a
                      for a in site.get("parking") or []]
    return out, roads


# 30 Oct 2026 (lesson UL198, user on real04 run 20261030-112241-full: "Understand that the cars should be able to enter to
# this location and exit": the drive's two ends met the streets behind a kerb, nothing said whether a car gets in): a
# car reaches a parking from a street over a stretch of its edge at least ``width_m`` wide where nothing stands across
# it (a kerb that is not dropped, a railing, a step over ``step_max_m``, a plot wall, a boundary fence or hedge, a
# neighbour's fence, a flight) and the ground is no steeper than ``grade_max`` over ``grade_run_m`` into the parking;
# it leaves again through a second such stretch (it drives through) or turns on the parking (a ``turn_m`` square fits)
CAR = {"width_m": 3.0, "grade_max": 0.15, "grade_run_m": 5.0, "step_max_m": 0.05, "turn_m": 6.0, "probe_m": 0.2,
       "strip_m": 1.0, "sample_m": 0.25, "leg_m": 5.5}


def _edge_index(poly, p) -> int:
    n = len(poly)
    return min(range(n), key=lambda i: G.point_segment_distance(p, poly[i], poly[(i + 1) % n]))


def turning_room(poly) -> Optional[str]:
    """Where a car turns on a parking (pure; ``CAR``): ``turning head`` when a ``turn_m`` square fits, ``hammerhead``
    when two legs ``width_m`` wide and ``leg_m`` long meet square at a corner (forward past the corner, back into the
    other leg), else None."""
    from shapely.geometry import Polygon

    shape = Polygon(poly)
    if not shape.is_valid:
        shape = shape.buffer(0)
    if not shape.buffer(-CAR["turn_m"] / 2.0, join_style=2).is_empty:
        return "turning head"
    simple = shape.simplify(0.05)
    if simple.geom_type != "Polygon":
        return None
    ring = geom2d.ccw([tuple(c) for c in list(simple.exterior.coords)[:-1]])
    room = shape.buffer(0.02, join_style=2)
    leg, w = CAR["leg_m"], CAR["width_m"]
    n = len(ring)
    for k in range(n):
        a, c, b = ring[k - 1], ring[k], ring[(k + 1) % n]
        la, lb = G.distance(c, a), G.distance(c, b)
        if la < leg - 1e-6 or lb < leg - 1e-6:
            continue
        ua = ((a[0] - c[0]) / la, (a[1] - c[1]) / la)
        ub = ((b[0] - c[0]) / lb, (b[1] - c[1]) / lb)
        if abs(ua[0] * ub[0] + ua[1] * ub[1]) > 0.2:
            continue
        legs = [Polygon([c, (c[0] + u[0] * leg, c[1] + u[1] * leg),
                         (c[0] + u[0] * leg + v[0] * w, c[1] + u[1] * leg + v[1] * w), (c[0] + v[0] * w, c[1] + v[1] * w)])
                for u, v in ((ua, ub), (ub, ua))]
        if all(room.contains(p) for p in legs):
            return "hammerhead"
    return None


def vehicle_access(site: dict) -> list[dict]:
    """Whether a car can drive into each parking from a street and out again (pure; ``CAR``, lesson UL198): per road
    platform ``{"platform", "connections": [{"from", "to", "width_m", "problems"}], "turn", "ok", "problems"}``;
    ``turn``: ``drive-through`` (two clear connections), ``turning head`` (one, and a ``turn_m`` square fits on the
    parking) or None."""
    from shapely.geometry import LineString, Polygon

    streets = [a["polygon"] for a in site.get("areas") or [] if a.get("kind") == "road" and len(a.get("polygon") or []) >= 3]
    terrain = site.get("terrain")
    pfs = list(site.get("platforms") or [])
    barriers: list[tuple[str, str, object]] = []
    for w in site.get("plot_walls") or []:
        if w.get("start") and w.get("end"):
            barriers.append(("plot wall", str(w.get("id")), LineString([tuple(w["start"][:2]), tuple(w["end"][:2])])))
    for s in (site.get("inferred") or {}).get("boundary") or []:
        barriers.append((f"boundary {s.get('kind')}", "of the plot", LineString([tuple(s["start"]), tuple(s["end"])])))
    for h in site.get("hedges") or []:
        if len(h.get("polyline") or []) >= 2:
            barriers.append(("hedge", str(h.get("id")), LineString([tuple(q[:2]) for q in h["polyline"]])))
    for nb in site.get("neighbours") or []:
        for s in nb.get("fence") or []:
            if s.get("kind") == "fence":
                barriers.append(("fence", str(nb.get("id")), LineString([tuple(s["start"]), tuple(s["end"])])))
    flights = []
    for q in pfs:
        for key in ("flight", "flight_down"):
            fp = (q.get(key) or {}).get("footprint") or []
            if len(fp) >= 3:
                flights.append((str(q.get("id")), Polygon([tuple(p[:2]) for p in fp])))
    out = []
    for pf in pfs:
        if pf.get("kind") not in ROAD_KINDS or len(pf.get("polygon") or []) < 3:
            continue
        poly = geom2d.ccw(pf["polygon"])
        runs = _runs_along(poly, lambda q: any(G.point_in_polygon(q, s) for s in streets), CAR["probe_m"],
                           CAR["sample_m"]) if streets else []
        gaps = pf.get("kerb_gaps") or []
        conns = []
        for a, b in runs:
            w = G.distance(a, b)
            mid = G.segment_midpoint(a, b)
            i = _edge_index(poly, mid)
            ux, uy = (b[0] - a[0]) / w, (b[1] - a[1]) / w
            nx, ny = uy, -ux                                    # the outside
            probs = []
            if w < CAR["width_m"] - 1e-6:
                probs.append(f"{w:.1f} m wide (a car needs {CAR['width_m']:g} m)")
            if pf.get("edge") == "kerb" or pf.get("kind") == "parking":
                ea = poly[i]
                t0 = (a[0] - ea[0]) * ux + (a[1] - ea[1]) * uy
                covered = sum(max(0.0, min(t0 + w, g[2]) - max(t0, g[1])) for g in gaps if g[0] == i)
                if covered < min(w, CAR["width_m"]) - 0.3:
                    probs.append(f"a kerb across it ({covered:.1f} of {w:.1f} m dropped)")
            if i in (pf.get("railing_edges") or []):
                probs.append("a railing across it")
            if terrain is not None:
                inside = (mid[0] - nx * CAR["grade_run_m"], mid[1] - ny * CAR["grade_run_m"])
                outside = (mid[0] + nx * CAR["probe_m"], mid[1] + ny * CAR["probe_m"])
                g0 = ground_z(terrain, *outside)
                if not pf.get("sloped") and pf.get("z") is not None and abs(float(pf["z"]) - g0) > CAR["step_max_m"]:
                    probs.append(f"a step of {abs(float(pf['z']) - g0):.2f} m from the street")
                elif pf.get("sloped") and G.point_in_polygon(inside, poly):
                    grade = abs(ground_z(terrain, *inside) - g0) / CAR["grade_run_m"]
                    if grade > CAR["grade_max"] + 1e-9:
                        probs.append(f"a gradient of {grade * 100:.0f} % (at most {CAR['grade_max'] * 100:.0f} %)")
            sm = CAR["strip_m"]
            strip = Polygon([(a[0] + nx * sm, a[1] + ny * sm), (b[0] + nx * sm, b[1] + ny * sm),
                             (b[0] - nx * sm, b[1] - ny * sm), (a[0] - nx * sm, a[1] - ny * sm)])
            for kind, bid, line in barriers:
                if line.intersects(strip):
                    probs.append(f"the {kind} {bid} across it")
            for fid, fp in flights:
                if fid != pf.get("id") and fp.intersects(strip):
                    probs.append(f"the flight of {fid} in its way")
            conns.append({"from": [round(a[0], 3), round(a[1], 3)], "to": [round(b[0], 3), round(b[1], 3)],
                          "edge": i, "width_m": round(w, 3), "problems": probs})
        good = [c for c in conns if not c["problems"]]
        turn = "drive-through" if len(good) >= 2 else turning_room(poly) if good else None
        problems = []
        if not good:
            why = "; ".join(f"edge {c['edge']}: {', '.join(c['problems'])}" for c in conns)
            problems.append(f"no street a car can drive in from ({why})" if conns else
                            "it meets no street: a car cannot reach it")
        elif turn is None:
            problems.append(f"one way in and no room to turn (a {CAR['turn_m']:g} m turning head or a second way out)")
        out.append({"platform": pf.get("id"), "connections": conns, "turn": turn, "ok": not problems,
                    "problems": problems})
    return out


def kerb_gaps(pf: dict, others: Sequence[dict], step: float = KERB_SAMPLE_M) -> list[list]:
    """The stretches of a platform's edges where another surface abuts it (pure; lesson UL129): ``[[edge, t0, t1]]``
    in metres along each edge of the counter-clockwise polygon. A point of the edge abuts when the point
    ``kerb_w`` / 2 + 2 cm outside it, or the point a kerb and a retaining wall (``wall_t``) out, lies on another
    platform (not in its holes): a kerb there would stand between two surfaces (a bar on the paving or against a sunken
    terrace's wall); the neighbour's wall and coping, or the shared level, is the edge."""
    poly = geom2d.ccw(pf.get("polygon") or [])
    n = len(poly)
    if n < 3:
        return []
    # the point just outside the kerb, and the point past a neighbour's retaining wall (its wall stands outside its
    # own edge: a kerb in the strip of ground before it stands against that wall)
    offs = (PLATFORM["kerb_w"] / 2.0 + 0.02, PLATFORM["kerb_w"] + PLATFORM["wall_t"])
    rings = [(q.get("polygon") or [], q.get("holes") or []) for q in others if len(q.get("polygon") or []) >= 3]
    out = []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        length = G.distance(a, b)
        if length < 0.05:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = uy, -ux
        k = max(1, int(math.ceil(length / step)))
        cur = None
        for j in range(k):
            t = (j + 0.5) * length / k
            probes = [(a[0] + ux * t + nx * off, a[1] + uy * t + ny * off) for off in offs]
            hit = any(G.point_in_polygon(p, r) and not any(G.point_in_polygon(p, h) for h in hs if len(h) >= 3)
                      for r, hs in rings for p in probes)
            if hit and cur is None:
                cur = [i, j * length / k, (j + 1) * length / k]
            elif hit:
                cur[2] = (j + 1) * length / k
            elif cur is not None:
                out.append(cur)
                cur = None
        if cur is not None:
            out.append(cur)
    return [[g[0], round(g[1], 3), round(g[2], 3)] for g in out]


def clip_to(poly: Sequence, convex: Sequence) -> list[tuple[float, float]]:
    """The part of ``poly`` inside the convex polygon ``convex`` (pure; Sutherland-Hodgman, area-correct for a
    concave ``poly``): a flight's cut as the hole of a flat slab, never reaching past the slab's edge."""
    clip = geom2d.ccw([(float(p[0]), float(p[1])) for p in convex])
    out = [(float(p[0]), float(p[1])) for p in poly]
    n = len(clip)
    for i in range(n):
        (px, py), (qx, qy) = clip[i], clip[(i + 1) % n]
        out = geom2d.clip_half_plane(out, qy - py, -(qx - px), -(qy - py) * px + (qx - px) * py)
        if len(out) < 3:
            return []
    return out


def _in_gaps(t: float, gaps: Sequence) -> bool:
    return any(t0 - 1e-6 <= t <= t1 + 1e-6 for t0, t1 in gaps)


def _outside_gaps(length: float, gaps: Sequence, min_m: float = 0.1) -> list[tuple[float, float]]:
    """The stretches of ``0..length`` outside the ``gaps`` (pure), each at least ``min_m`` long."""
    out, t = [], 0.0
    for t0, t1 in sorted(gaps):
        if t0 - t >= min_m:
            out.append((t, t0))
        t = max(t, t1)
    if length - t >= min_m:
        out.append((t, length))
    return out


GUARD_EDGE_REACH_M = 0.15     # a platform edge this far (plus half the wall) from a guard wall runs along it


def guarded_edges(polygon: Sequence, walls: Sequence[dict], reach: float = GUARD_EDGE_REACH_M) -> list[int]:
    """The edges of ``polygon`` a guard wall runs along (pure; review of 26 Nov 2026, audit rule R04: real17's
    balcony os_L1_balkon_1 got the site's railing on its west edge 2.5 cm beside the guard w_L1_042 and its own
    balustrade): edge ``i`` (from point ``i`` to ``i + 1``) when it is parallel to a wall of ``walls`` (within about 5
    degrees), its midpoint lies within half the wall's thickness plus ``reach`` of the wall's centre line and within
    the wall's length (plus ``reach``)."""
    out = []
    n = len(polygon)
    for i in range(n):
        (ax, ay), (bx, by) = polygon[i][:2], polygon[(i + 1) % n][:2]
        el = math.hypot(bx - ax, by - ay)
        if el < 1e-6:
            continue
        ex, ey = (bx - ax) / el, (by - ay) / el
        mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
        for w in walls:
            (sx, sy), (tx, ty) = w["start"][:2], w["end"][:2]
            wl = math.hypot(tx - sx, ty - sy)
            if wl < 1e-6:
                continue
            ux, uy = (tx - sx) / wl, (ty - sy) / wl
            if abs(ex * ux + ey * uy) < 0.996:
                continue
            off = abs((mx - sx) * -uy + (my - sy) * ux)
            along = (mx - sx) * ux + (my - sy) * uy
            if off <= float(w.get("thickness") or 0.0) / 2.0 + reach and -reach <= along <= wl + reach:
                out.append(i)
                break
    return out


def platforms(site: dict, terrain: Optional[dict] = None, keep_out: Sequence = (),
              facades: Optional[dict] = None, band_keep: Sequence[tuple[str, list]] = (),
              outlines: Optional[dict] = None, guard_walls: Sequence[dict] = ()) -> list[dict]:
    """One level per drawn terrace, pool or parking polygon (pure; Milestone 13 T6, docs/milestone13.md §13.2):
    ``[{"id", "polygon", "holes", "z", "kind": terrace | pool | parking | path, "edge": retaining | kerb | steps |
    none, "source", "z_source", "marks", "ground": {min, mean, max}, "drop_m", "rise_m", "sloped", "steps_edge",
    "railing_edges", "pools", "inferred": true, "reason"}]``.

    The level ``z``: the mean of the level marks (``site.ground.points`` of a ground kind) inside the polygon or
    within ``mark_reach`` of it, else the mean ground under it (``PLATFORM["round"]``); marks that spread more
    than ``max_spread`` say the area is drawn sloped (a driveway): it stays draped (``sloped``) with kerbs. A pool
    joins the terrace platform within ``pool_join_m`` of it (one deck level, the pool a hole in the slab), else it
    gets its own deck ``pool_deck_m`` wide. The edge treatment: ``none`` / ``kerb`` within ``level_tol`` of the
    ground, ``steps`` when the lowest drop of a terrace or pool deck is at most ``step_max_drop`` (the flight on the
    longest such edge, retaining walls on the others), else ``retaining``; ``railing_edges`` are the edges with a
    drop over ``railing_drop``. ``keep_out``: the building's ground outline and the copies' footprints (``site_plan``,
    ``platforms_into_building``): the edges facing them are ``against_edges`` (no wall, band, steps or railing) and no
    stepped band enters them (review of round 3). ``guard_walls``: the building's guard walls (``ingest.edge_guards``,
    ``guard_of`` a space): an elevated space's edge along one is guarded by that wall (``guarded_edges``), never by a
    second railing (review of 26 Nov 2026, real17's balconies)."""
    gz = _site_ground_fn(site, terrain)
    keep = [geom2d.ccw(p) for p in (keep_out or []) if len(p or []) >= 3]
    keep_inner = [q for q in (geom2d.offset_polygon(p, PLATFORM["keep_out_wall"]) for p in keep) if len(q) >= 3]
    ground = site.get("ground") if isinstance(site.get("ground"), dict) else {}
    marks = [m for m in ground.get("points") or [] if isinstance(m, dict) and m.get("z") is not None
             and m.get("used") is not False and str(m.get("kind") or "ground").startswith("ground")]
    reach = PLATFORM["mark_reach"]

    def level_of(poly):
        near = [m for m in marks if G.point_in_polygon((m["x"], m["y"]), poly)
                or geom2d.distance_to_polygon_edges((m["x"], m["y"]), poly) <= reach]
        samples = list(poly) + [G.polygon_centroid(poly)] + [q for seg in _edge_samples(poly) for q in seg]
        zs = [gz(x, y) for x, y in samples]
        g = {"min": round(min(zs), 3), "mean": round(sum(zs) / len(zs), 3), "max": round(max(zs), 3)}
        if near:
            vals = [float(m["z"]) for m in near]
            z = sum(vals) / len(vals)
            return (round(round(z / PLATFORM["round"]) * PLATFORM["round"], 3), "level marks",
                    [str(m.get("mark_id") or m.get("id") or k) for k, m in enumerate(near)],
                    g, max(vals) - min(vals) > PLATFORM["max_spread"])
        snap = floor_level(poly, g, facades)
        if snap is not None:
            return snap[0], snap[1], [], g, False
        return round(round(g["mean"] / PLATFORM["round"]) * PLATFORM["round"], 3), "the mean ground under it", [], g, False

    def edges_of(poly, z, kind, sloped, skip=()):
        rec = {"drop_m": 0.0, "rise_m": 0.0, "steps_edge": None, "railing_edges": [], "edge": "none"}
        if sloped:
            rec["edge"] = "kerb"
            return rec
        drops, rises = [], []
        for i, seg in enumerate(_edge_samples(poly)):
            if i in skip:                                   # a band's inner edge faces its parent, not the ground
                drops.append(0.0)
                rises.append(0.0)
                continue
            zs = [gz(x, y) for x, y in seg]
            drops.append(z - min(zs))
            rises.append(max(zs) - z)
        rec["drop_m"], rec["rise_m"] = round(max(drops), 3), round(max(rises), 3)
        rec["edge_drops"] = {i: round(v, 3) for i, v in enumerate(drops)}       # architect.access_edge reads them
        tol = PLATFORM["level_tol"]
        n = len(poly)
        rec["railing_edges"] = [i for i in range(n) if drops[i] > PLATFORM["railing_drop"]]
        if rec["drop_m"] <= tol and rec["rise_m"] <= tol:
            rec["edge"] = "kerb" if kind in ("parking", "path") else "none"
            return rec
        rec["edge_rises"] = {i: round(v, 3) for i, v in enumerate(rises) if i not in skip}
        cands = [i for i in range(n) if tol < drops[i] <= PLATFORM["step_max_drop"]
                 and G.distance(poly[i], poly[(i + 1) % n]) >= PLATFORM["step_width"]]
        # 25 Oct 2026 (real04: the east pool deck at the basement floor lies under the ground on every side): a sunken
        # terrace with no edge to step down from gets a flight up into the slope on the edge with the smallest rise
        ups = [i for i in range(n) if i not in skip and drops[i] <= tol and tol < rises[i] <= PLATFORM["step_max_drop"]
               and G.distance(poly[i], poly[(i + 1) % n]) >= PLATFORM["step_width"] + 2 * PLATFORM["wall_t"]]
        if kind in ("terrace", "pool") and cands:
            rec["steps_edge"] = max(cands, key=lambda i: (G.distance(poly[i], poly[(i + 1) % n]), -drops[i]))
            rec["edge"] = "steps"
        elif kind in ("terrace", "pool") and ups:
            ups.sort(key=lambda i: (rises[i], -G.distance(poly[i], poly[(i + 1) % n])))
            rec["steps_edge"], rec["up_edges"] = ups[0], ups
            rec["steps_dir"] = "up"
            rec["edge"] = "steps"
        else:
            rec["edge"] = "retaining"
        return rec

    out = []
    pools = [p for p in _built(site.get("pools")) if len(p.get("polygon") or []) >= 3]
    for key in ("paving", "parking"):
        for a in _built(site.get(key)):
            poly = geom2d.ccw(a.get("polygon") or [])
            if len(poly) < 3:
                continue
            kind = PLATFORM_KINDS[key]
            z, z_src, mark_ids, g, sloped = level_of(poly)
            # 30 Oct 2026 (UL129): the drawn label of the area (its anchor: where the cars park first)
            label = next((x for x in site.get("areas") or [] if isinstance(x, dict) and a.get("area_id")
                          and x.get("id") == a.get("area_id") and x.get("anchor")
                          and G.point_in_polygon(tuple(x["anchor"][:2]), poly)), None)
            out.append({"id": str(a.get("id") or f"{kind}_{len(out) + 1}"), "polygon": poly, "holes": [], "z": z,
                        "kind": kind, "source": a.get("source"), "area_id": a.get("area_id"), "z_source": z_src,
                        "marks": mark_ids, "ground": g, "sloped": sloped, "pools": [], "inferred": True,
                        "material": a.get("material"), "colour": a.get("colour"),
                        **({"anchor": [float(label["anchor"][0]), float(label["anchor"][1])]} if label else {})})
    for k, pool in enumerate(pools):
        poly = geom2d.ccw(pool["polygon"])
        pid = str(pool.get("id") or f"pool_{k + 1:03d}")
        host = None
        for pf in out:
            if pf["kind"] != "terrace" or pf["sloped"]:
                continue
            if any(G.point_in_polygon(q, pf["polygon"]) for q in poly) or \
                    min(geom2d.distance_to_polygon_edges(q, pf["polygon"]) for q in poly) <= PLATFORM["pool_join_m"]:
                host = pf
                break
        if host is not None:
            deck = geom2d.offset_polygon(poly, -POOL_COPING_M - 0.3)
            union = geom2d.polygon_union_outline([host["polygon"], deck]) if len(deck) >= 3 else []
            outer = [r for r in union if G.polygon_signed_area(r) > 0]
            if len(outer) == 1 and len(outer[0]) >= 3:
                host["polygon"] = geom2d.ccw(outer[0])
            host["holes"].append(poly)
            host["pools"].append(pid)
            continue
        deck = geom2d.ccw(geom2d.offset_polygon(poly, -PLATFORM["pool_deck_m"]))
        z, z_src, mark_ids, g, sloped = level_of(deck if len(deck) >= 3 else poly)
        out.append({"id": f"{pid}_deck", "polygon": deck if len(deck) >= 3 else poly, "holes": [poly], "z": z,
                    "kind": "pool", "source": pool.get("source"), "area_id": None, "z_source": z_src,
                    "marks": mark_ids, "ground": g, "sloped": False, "pools": [pid], "inferred": True,
                    "material": None, "colour": None})
    # 26 Oct 2026 (real06): the labelled outdoor spaces (veranda, balcony, terrace ...) at their doors' floor.
    # 30 Oct 2026 (lesson UL209): a post standing on a post of the space below is one column through the slab
    # (``wenart.levels.columns``; the levels stage joins them, a building of before is joined here; idempotent)
    from wenart.levels import columns as LC
    LC.join_stacked_posts([s for s in site.get("outdoor_spaces") or [] if isinstance(s, dict) and "z" in s])
    for s in site.get("outdoor_spaces") or []:
        # 13 Dec 2026 (round S7): a canopy and a roof surface (a space labelled as not walkable) are roofs only: no floor,
        # base walls, railing, steps or grading; they are added at the end (``roof_only_platform``)
        if isinstance(s, dict) and not s.get("roof_only"):
            pf = space_platform(s, gz)
            if pf is not None:
                out.append(pf)
    for pf in out:
        if not pf["sloped"]:                        # round 3: short edges, each with its own wall and bands
            pf["polygon"] = subdivide_edges(pf["polygon"], PLATFORM["edge_split_m"])
        mine = keep
        if pf.get("space") and (outlines or {}).get(pf["space"].get("level_id")):
            mine = [geom2d.ccw(outlines[pf["space"]["level_id"]])] + keep[1:]      # an upper space: its level's walls
        pf["against_edges"] = [] if pf["sloped"] else against_edges(pf["polygon"], mine)
        pf.update(edges_of(pf["polygon"], pf["z"], pf["kind"], pf["sloped"], skip=pf["against_edges"]))
        if pf.get("elevated"):
            # an upper balcony or terrace: a slab with a guard on every open edge; no base wall, no steps
            n = len(pf["polygon"])
            walled = guarded_edges(pf["polygon"], [w for w in guard_walls or []
                                                   if pf.get("space") and w.get("guard_of") == pf.get("id")])
            pf.update(edge="none", steps_edge=None,
                      railing_edges=[i for i in range(n) if i not in pf["against_edges"] and i not in walled])
            if walled:
                pf["guard_wall_edges"] = walled
            pf.pop("steps_dir", None)
            pf.pop("up_edges", None)
        elif pf.get("steps_drawn") and pf.get("drop_m", 0.0) > PLATFORM["level_tol"]:
            # the drawn flight: its edge and its place on it
            st = pf["steps_drawn"]
            mid = G.segment_midpoint(st["edge"][0], st["edge"][1])
            i = _nearest_edge(pf["polygon"], mid, skip=pf["against_edges"])
            if i is not None:
                pf["steps_edge"] = i
                pf["edge"] = "steps"
                pf.pop("steps_dir", None)
                pf["steps_at"] = {"point": [round(mid[0], 4), round(mid[1], 4)], "width": float(st["width_m"]),
                                  "tread": float(st.get("tread_m") or PLATFORM["step_tread"]),
                                  "treads": int(st.get("treads") or 0), "source": "drawn"}
        if pf.get("guard_edges"):                   # 27 Oct 2026: the guards an answer asked for (architect guard_edge)
            n = len(pf["polygon"])
            asked = [i for i in range(n) if i != pf.get("steps_edge")
                     and on_guard_edge(pf["polygon"][i], pf["polygon"][(i + 1) % n], pf["guard_edges"])]
            pf["railing_edges"] = sorted(set(pf.get("railing_edges") or []) | set(asked))
        if pf.get("guard_only") and pf.get("guard_edges"):
            # round S21: an unlabelled strip is closed by the glazing wall and its cross walls; only its outer line carries a guard
            n = len(pf["polygon"])
            mine = [i for i in range(n) if on_guard_edge(pf["polygon"][i], pf["polygon"][(i + 1) % n], pf["guard_edges"])]
            pf["railing_edges"] = [i for i in pf.get("railing_edges") or [] if i in mine] or mine
    for pf in out:
        if pf.get("steps_dir") != "up":
            continue
        # the flight lands on a paved area (a path, another terrace) where one of its edges allows it, else on the edge
        # with the smallest rise (the garden). 30 Oct 2026 (lesson UL188, user on real04 run 20261030-112241-full:
        # "Stairs here not making sense you can give access from the other side of the pool for both of the houses":
        # the pool terraces' flights climbed out onto the drive beside the basement windows): never onto a road (a
        # drive, a parking, a road); with no paved landing the flight takes the edge whose landing lies farthest from
        # the roads when the smallest rise would land within ROAD_CLEAR_M of one (the garden side of the pool)
        paved = [q["polygon"] for q in out if q is not pf and q.get("kind") not in ROAD_KINDS]
        roads = [q["polygon"] for q in out if q is not pf and q.get("kind") in ROAD_KINDS
                 and len(q.get("polygon") or []) >= 3]
        landed = False
        for i in pf.get("up_edges") or [pf["steps_edge"]]:
            fl = up_flight(dict(pf, steps_edge=i), gz=gz)
            if fl is not None and any(G.point_in_polygon(fl["landing"], q) for q in paved):
                pf["steps_edge"] = i
                pf["flight_lands_on"] = next(q["id"] for q in out if q is not pf and q.get("kind") not in ROAD_KINDS
                                             and G.point_in_polygon(fl["landing"], q["polygon"]))
                landed = True
                break
        if not landed and roads:
            def road_gap(i):
                fl = up_flight(dict(pf, steps_edge=i), gz=gz)
                if fl is None:
                    return None
                pt = fl["landing"]
                return min(0.0 if G.point_in_polygon(pt, q) else geom2d.distance_to_polygon_edges(pt, q)
                           for q in roads)
            gaps = {i: road_gap(i) for i in pf.get("up_edges") or [pf["steps_edge"]]}
            gaps = {i: g for i, g in gaps.items() if g is not None}
            if gaps and gaps.get(pf["steps_edge"], 0.0) < ROAD_CLEAR_M:
                best = max(gaps, key=lambda i: (round(gaps[i], 2), -(pf.get("edge_rises") or {}).get(i, 0.0)))
                if gaps[best] > gaps.get(pf["steps_edge"], 0.0) + 1e-6:
                    pf["steps_edge"] = best
                    pf["flight_away_from_road"] = (f"the flight leaves the {pf.get('kind')} on the side away from the "
                                                   f"road ({gaps[best]:.1f} m from it; UL188)")
        # 30 Oct 2026 (lesson UL162, user on real04's drive: "it needs to be only road"): a flight up onto a road (a
        # drive, a parking) is set into the sunken platform itself, its top step at the road's edge; the road stays
        # whole, no steps or cheek blocks in it
        lands = next((q for q in out if q.get("id") == pf.get("flight_lands_on")), None)
        if lands is not None and lands.get("kind") in ROAD_KINDS:
            # the edge it chose first, then every other edge onto the same road, nearest first: the first spot clear
            # of the platform's pools; none clear: the flight runs out as before
            pf["flight_inward"] = True
            n = len(pf["polygon"])
            m0 = G.segment_midpoint(pf["polygon"][pf["steps_edge"]], pf["polygon"][(pf["steps_edge"] + 1) % n])
            order = sorted(range(n), key=lambda j: (j != pf["steps_edge"], G.distance(
                m0, G.segment_midpoint(pf["polygon"][j], pf["polygon"][(j + 1) % n]))))
            for j in order:
                fl = up_flight(dict(pf, steps_edge=j), gz=gz)
                if fl is not None and fl.get("inward") and G.point_in_polygon(fl["landing"], lands["polygon"]):
                    pf["steps_edge"] = j
                    break
            else:
                pf.pop("flight_inward", None)
        pf["flight"] = up_flight(pf, gz=gz)
    # 30 Oct 2026 (lesson UL129): a flight up onto another surface is cut into that surface (``cut_flights``)
    cut_flights(out)
    # 28 Oct 2026 (user on real04: "There could be better outside solutions to the grade slope"): where the ground
    # can be graded a platform edge meets it by a lawn (1:3) or planted (1:2) bank, no wall (grading.plan_embankments,
    # inside the plot, clear of the house, the other platforms and the flights); the walls, bands and flights after
    # this see the graded ground
    natural = gz
    corridors = [pf["flight"]["footprint"] for pf in out if pf.get("flight")]
    corridors += [GR._rect(G.segment_midpoint(pf["polygon"][pf["steps_edge"]],
                                              pf["polygon"][(pf["steps_edge"] + 1) % len(pf["polygon"])]),
                           _edge_out(pf["polygon"], pf["steps_edge"]), 0.0, 6.0,
                           PLATFORM["step_width"] / 2.0 + GR.GRADE["cheek_t"] + 0.3)
                  for pf in out if pf.get("steps_edge") is not None and pf.get("steps_dir") != "up"
                  and not pf.get("sloped") and _edge_out(pf["polygon"], pf["steps_edge"]) is not None]
    grading_rows = GR.plan_embankments(out, gz, keep_out=keep, plot=plot_polygon({"site": site})[0],
                                       corridors=corridors + [poly for _, poly in band_keep])
    if grading_rows:
        gz = GR.graded(natural, grading_rows)
    for pf in out:
        pf["reason"] = (f"{pf['kind']} {pf['id']}: one level at {pf['z']:+.2f} m ({pf['z_source']}"
                        + (f" {', '.join(pf['marks'])}" if pf["marks"] else "") + f"); ground {pf['ground']['min']:+.2f}"
                        f"..{pf['ground']['max']:+.2f} m under it; edge: {pf['edge']}"
                        + (" (the marks spread over 1 m: the area is drawn sloped and stays draped)" if pf["sloped"] else "")
                        + (f"; pools {', '.join(pf['pools'])} in the deck" if pf["pools"] else "") + " (inferred)")
        if pf.get("space"):
            sp = pf["space"]
            pf["reason"] += (f"; the labelled {sp['kind']} '{sp.get('label')}' of {sp.get('level_id')}"
                             + (f", the landing of {', '.join(sp['doors'])}" if sp.get("doors") else "")
                             + ("; elevated: a slab with a guard on its open edges" if pf.get("elevated") else "")
                             + (f"; the drawn steps on edge {pf['steps_edge']}" if pf.get("steps_at") else ""))
    # Round 3: the stepped terraces where a retaining wall would pass RETAINING_MAX_M; every record says the tallest
    # wall it builds (wall_max_m).
    bands: list[dict] = []
    for pf in out:
        if pf["sloped"] or pf.get("elevated"):
            pf["wall_max_m"] = 0.0
            pf["cap_exceeded"] = []
            continue
        others = [q for q in out if q is not pf]
        # a hedge drawn on the platform itself (fit_hedges keeps it there) is planted on it, not in a band's way
        hedges_out = [(hid, poly) for hid, poly in band_keep
                      if not G.point_in_polygon(G.polygon_centroid(poly), pf["polygon"])
                      and geom2d.distance_to_polygon_edges(G.polygon_centroid(poly), pf["polygon"])
                      > HEDGE_FIT["max_shift_m"] + 0.5]
        # 28 Oct 2026: the platform's own flight down (grading.down_flight) is a keep-out of its bands: the terraces
        # stop beside the stair, never steps through a planter
        own = GR.down_flight(pf, gz)
        flights_keep = [own["footprint"]] if own else []
        for band in stepped_bands(pf, gz, keep_out=keep_inner + [q["polygon"] for q in others]
                                  + [poly for _, poly in hedges_out] + flights_keep,
                                  keep_ids=["building"] * len(keep_inner) + [q["id"] for q in others]
                                  + [hid for hid, _ in hedges_out] + ["flight"] * len(flights_keep)):
            band["against_edges"] = []
            band.update(edges_of(band["polygon"], band["z"], band["kind"], False, skip=band["shared_edges"]))
            band["steps_edge"], band["railing_edges"] = None, []
            band.pop("steps_dir", None)
            band["edge"] = "retaining"
            band["wall_max_m"] = platform_wall_max(band, gz)
            # the outermost band of a chain that had no room for the next one keeps its full outer wall
            chain_by = {b["edge"]: b.get("by") for b in pf.get("band_blocked") or []}
            # a band's side (not its outer edge) never steps on: the rising ground beside a band's end is held by a
            # full wall there (with a guard on it over the cap), recorded as band_side (25 Oct 2026)
            band["cap_exceeded"] = [{"edge": i, "height_m": h,
                                     "blocked_by": chain_by.get(band["stepped_from"]["edge"])
                                     if i == band.get("outer_edge") else "band_side"}
                                    for i, h in sorted(platform_wall_edges(band, gz).items())
                                    if h > RETAINING_MAX_M + 1e-6]
            band["reason"] = (f"terrace {band['id']}: step {band['step']} of {band['parent']} at {band['z']:+.2f} m "
                              f"(stepped terrace: the ground lies {band['stepped_from']['difference_m']:.2f} m "
                              f"{'under' if band['stepped_from']['direction'] == 'down' else 'over'} the level along "
                              f"its edge {band['stepped_from']['edge']}, more than the {RETAINING_MAX_M} m retaining "
                              f"cap); ground {band['ground']['min']:+.2f}..{band['ground']['max']:+.2f} m under it; "
                              f"edge: retaining (inferred)")
            bands.append(band)
        pf["wall_max_m"] = platform_wall_max(pf, gz)
        # review of round 3: a wall over the cap stays only where a band had no room (another drawn platform or the
        # building outside the edge); it is recorded with the edge and what blocked it, never silent
        blocked_by = {b["edge"]: b.get("by") for b in pf.get("band_blocked") or []}
        pf["cap_exceeded"] = [{"edge": i, "height_m": h, "blocked_by": blocked_by.get(i)}
                              for i, h in sorted(platform_wall_edges(pf, gz).items()) if h > RETAINING_MAX_M + 1e-6]
        if pf["cap_exceeded"]:
            pf["reason"] += ("; retaining wall over the cap where no band fits: " + ", ".join(
                f"edge {c['edge']} {c['height_m']:.2f} m (next to {c['blocked_by'] or 'the plot'})"
                for c in pf["cap_exceeded"]))
        if pf.get("stepped"):
            pf["reason"] += (f"; stepped terraces on edge{'s' if len(pf['stepped']) > 1 else ''} "
                             + ", ".join(f"{st['edge']} ({st['bands']} x {st['step_m']:.2f} m {st['direction']})"
                                         for st in pf["stepped"]) + f" (retaining cap {RETAINING_MAX_M} m)")
        if pf.get("flight"):
            pf["reason"] += (f"; a flight of {pf['flight']['count']} steps up out of it on edge {pf['steps_edge']} "
                             f"({pf['flight']['rise']:.2f} m" + (f", onto {pf['flight_lands_on']}" if
                                                                 pf.get("flight_lands_on") else "")
                             + (f", cut into {', '.join(pf['flight']['cut_into'])}" if pf["flight"].get("cut_into")
                                else "") + ")")
        if pf.get("cuts"):
            pf["reason"] += "; " + "; ".join(c["reason"] for c in pf["cuts"])
        if pf.get("against_edges"):
            pf["reason"] += (f"; edges {', '.join(str(i) for i in pf['against_edges'])} face the building (its walls "
                             f"retain there: no wall, band or steps)")
        if pf.get("band_blocked"):
            pf["reason"] += ("; no further stepped band where it would enter the building or another platform (edge "
                             + ", ".join(f"{b['edge']} after {b['bands']}" for b in pf["band_blocked"]) + ")")
        # 28 Oct 2026: the banks and the flight down as planned (grading.plan_embankments, grading.down_flight)
        if pf.get("embankments"):
            pf["reason"] += "; " + "; ".join(e["reason"] for e in pf["embankments"])
        fl = GR.down_flight(pf, gz)
        if fl is not None:
            pf["flight_down"] = {k: fl[k] for k in ("edge", "count", "riser", "tread", "flights", "rise", "foot_z",
                                                     "end", "landing", "footprint", "on_band", "handrails", "reason")}
            pf["reason"] += f"; {fl['reason']}"
    # 30 Oct 2026 (lesson UL129): no kerb along an edge another surface abuts (``kerb_gaps``)
    every = out + bands
    # 30 Oct 2026 (lesson UL198): the street's carriageway abuts a drive where the drive joins it: no kerb across it
    streets = [{"id": f"street_{k + 1}", "polygon": poly} for k, poly in enumerate(site.get("street_areas") or [])
               if len(poly or []) >= 3]
    for pf in every:
        if pf.get("edge") == "kerb" or pf.get("kind") in ("parking", "path"):
            gaps = kerb_gaps(pf, [q for q in every if q is not pf] + streets)
            if gaps:
                pf["kerb_gaps"] = gaps
                pf["reason"] += (f"; no kerb along {sum(g[2] - g[1] for g in gaps):.1f} m of its edges where another "
                                 f"surface abuts it (its wall, coping or paving is the edge there; inferred)")
    # 30 Oct 2026 (UL148): no retaining wall or coping enters the building: the stretches of an edge where they would
    # are cut out (``wall_cuts``, read by ``platform_parts``), each recorded in the reason
    for pf in every:
        if pf.get("sloped") or pf.get("elevated") or not keep:
            continue
        poly = geom2d.ccw(pf["polygon"])
        skip = set(pf.get("shared_edges") or []) | set(pf.get("against_edges") or [])
        cuts = {}
        for i in range(len(poly)):
            if i not in skip:
                spans = wall_cut_spans(poly[i], poly[(i + 1) % len(poly)], keep)
                if spans:
                    cuts[str(i)] = spans
        if cuts:
            pf["wall_cuts"] = cuts
            pf["reason"] += ("; its retaining wall stops at the building on edge" + ("s " if len(cuts) > 1 else " ")
                             + ", ".join(f"{i} ({', '.join(f'{s0:.2f}-{s1:.2f} m' for s0, s1 in sp)})"
                                         for i, sp in cuts.items()) + " (never through the house's wall, UL148)")
    # 30 Oct 2026 (lesson UL214, the user's choice D+A): a raised outdoor floor over a lower outdoor space (a balcony
    # over a veranda or a covered terrace) reads as one crisp horizontal line: an edge band on its exposed edges
    # (``fascia_edges``, built by ``platform_parts``)
    for pf in every:
        if pf.get("elevated") and pf.get("railing_edges") and over_lower_space(pf, every):
            edges = fascia_edges(pf, every)
            if edges:
                pf["fascia_edges"] = edges
                pf["reason"] += (f"; a crisp {FASCIA['depth']:.2f} m edge band on its exposed edge"
                                 f"{'s' if len(edges) > 1 else ''} {', '.join(str(i) for i in edges)} (UL214)")
    for s in site.get("outdoor_spaces") or []:
        if isinstance(s, dict) and s.get("roof_only"):
            pf = roof_only_platform(s, gz)
            if pf is not None:
                every.append(pf)
    return every


def roof_only_platform(space: dict, gz) -> Optional[dict]:
    """A roof with no floor under it (round S7, 13 Dec 2026; pure): a canopy over a door, or the roof surface of a space
    labelled as not walkable (``levels.outdoor.canopy_space``, ``roof_surface``) as a platform record that
    ``platform_parts`` builds as its cover only (``roof_only``): no slab, base wall, kerb, railing or steps, no drop, no
    embankment, no stepped band."""
    pf = space_platform(space, gz)
    if pf is None:
        return None
    n = len(pf["polygon"])
    # round S7 pass 2: a roof only has a kind of its own (``canopy``, ``roof_surface``), so every reader that asks for a
    # ``terrace`` or a ``pool`` (the architect's access answers, the tree keep-outs, the railings) skips it by construction
    pf["kind"] = "canopy" if space.get("kind") == "canopy" else "roof_surface"
    pf.update(roof_only=True, edge="none", drop_m=0.0, rise_m=0.0, steps_edge=None, railing_edges=[], against_edges=[],
              wall_max_m=0.0, cap_exceeded=[], elevated=False, posts=[], guard_edges=[])
    pf["reason"] = (f"{space.get('kind')} {space['id']}: a roof only, at {pf['z']:+.2f} m: "
                    + str(space.get("reason") or "no floor, railing or steps") + f" ({n} edges)")
    return pf


def over_lower_space(pf: dict, pfs: Sequence[dict], step: float = 0.25) -> bool:
    """Whether a raised outdoor floor stands over a lower outdoor space (pure; UL214): a point of its own floor on a
    ``step`` grid lies in the floor of a labelled outdoor space at least 1 m lower."""
    poly = geom2d.ccw(pf.get("polygon") or [])
    if len(poly) < 3:
        return False
    lows = [geom2d.ccw(q["polygon"]) for q in ground_platforms(pfs) if q is not pf and q.get("source") == "outdoor_space"
            and len(q.get("polygon") or []) >= 3 and float(q.get("z") or 0.0) < float(pf.get("z") or 0.0) - 1.0]
    if not lows:
        return False
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    x = min(xs) + step / 2.0
    while x < max(xs):
        y = min(ys) + step / 2.0
        while y < max(ys):
            if G.point_in_polygon((x, y), poly) and any(G.point_in_polygon((x, y), q) for q in lows):
                return True
            y += step
        x += step
    return False


def _edge_out(poly, i) -> Optional[tuple[float, float]]:
    """The outward unit normal of edge ``i`` of a counter-clockwise polygon (None for a zero-length edge)."""
    a, b = poly[i], poly[(i + 1) % len(poly)]
    length = G.distance(a, b)
    if length < 1e-9:
        return None
    return ((b[1] - a[1]) / length, -(b[0] - a[0]) / length)


def _same_poly(p, q, tol: float = 1e-6) -> bool:
    """Whether two polygons have the same corners (any order and start)."""
    if len(p) != len(q):
        return False
    return all(min(G.distance(tuple(a[:2]), tuple(b[:2])) for b in q) < tol for a in p)


WALL_CUT_STEP_M = 0.02          # 30 Oct 2026 (UL148): the edge is probed every 2 cm for the building's outline


def wall_cut_spans(a, b, keep_out: Sequence, t: Optional[float] = None, over: Optional[float] = None
                   ) -> list[list[float]]:
    """30 Oct 2026 (lesson UL148, user on real04 run 20261029-201533-full: "this seems to be coming from the outside
    texture, it is in the kitchen": the retaining wall and coping of the stepped band sp_001_s1e2 ran along the
    house's outer wall and their ends came through it into the basement kitchen as a stone strip by the window): the
    spans ``[[s0, s1], ...]`` (metres from ``a`` along the edge ``a``-``b``) where the edge's retaining wall (``t``
    thick outside the edge, ``PLATFORM["wall_t"]``) or its coping (``over`` beyond both faces,
    ``grading.GRADE["coping_over"]``) would enter a ``keep_out`` polygon (the building's ground outline, a copy's
    footprint), widened by half the wall (a wall piece reaches that far past its ends) and the coping's overhang, so
    no part of a site wall stands inside the building (pure). A real retaining wall stops against the house's wall."""
    if not keep_out:
        return []
    t = float(PLATFORM["wall_t"] if t is None else t)
    over = float(GR.GRADE["coping_over"] if over is None else over)
    length = G.distance(a, b)
    if length < 1e-6:
        return []
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    nx, ny = uy, -ux                                            # ccw: the right side of the edge is outside
    offsets = (-over + 0.002, 0.002, t / 2.0, t - 0.002, t + over - 0.002)
    steps = max(1, int(math.ceil(length / WALL_CUT_STEP_M)))
    # 2 Nov 2026 (real10 run 20261101-233829-full: a block's long platform edges, probed every 2 cm at five offsets
    # in every round of the build's prepare): only the polygons whose box (widened by 1 mm) holds a probe point are
    # tested (a point outside it is outside the polygon and off its edges: the same spans)
    boxes = [(poly, G.bbox(poly)) for poly in keep_out if len(poly) > 0]
    hit = []
    for k in range(steps + 1):
        s = length * k / steps
        px, py = a[0] + ux * s, a[1] + uy * s
        hit.append(any(_inside_boxed((px + nx * o, py + ny * o), boxes) for o in offsets))
    spans: list[list[float]] = []
    for k, h in enumerate(hit):
        if not h:
            continue
        s = length * k / steps
        if spans and s - spans[-1][1] <= length / steps + 1e-9:
            spans[-1][1] = s
        else:
            spans.append([s, s])
    reach = t / 2.0 + over + length / steps
    out = []
    for s0, s1 in spans:
        lo, hi = max(0.0, s0 - reach), min(length, s1 + reach)
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        else:
            out.append([lo, hi])
    return [[round(s0, 4), round(s1, 4)] for s0, s1 in out]


def _uncut(a, b, cuts: Sequence) -> list[tuple]:
    """The stretches ``[(p0, p1)]`` of the edge ``a``-``b`` outside the ``cuts`` (``[[s0, s1]]`` metres from ``a``),
    each at least 5 cm long (pure; UL148)."""
    length = G.distance(a, b)
    if length < 1e-9:
        return []
    out, s = [], 0.0
    for s0, s1 in sorted((max(0.0, float(c0)), min(length, float(c1))) for c0, c1 in cuts):
        if s0 - s >= 0.05:
            out.append((G.point_along_segment(a, b, s / length), G.point_along_segment(a, b, s0 / length)))
        s = max(s, s1)
    if length - s >= 0.05:
        out.append((G.point_along_segment(a, b, s / length), b))
    return out


def _inside_any(p, polygons) -> bool:
    return any(G.point_in_polygon(p, poly) for poly in polygons)


def _inside_boxed(p, boxes: Sequence) -> bool:
    """``_inside_any`` over ``[(polygon, bbox)]``, the point tested only against the polygons whose box (widened by
    1 mm) holds it."""
    x, y = p[0], p[1]
    return any(bb[0] - 1e-3 <= x <= bb[2] + 1e-3 and bb[1] - 1e-3 <= y <= bb[3] + 1e-3
               and G.point_in_polygon(p, poly) for poly, bb in boxes)


def against_edges(poly, keep_out: Sequence, reach: Optional[float] = None) -> list[int]:
    """The edges of a platform that face the building (pure; review of round 3): the point ``reach``
    (``PLATFORM["keep_out_reach"]``) outside the edge at a quarter, the half and three quarters of its length lies in
    a ``keep_out`` polygon (the building's ground outline, a copy's footprint) for at least two of the three. There
    the building's own wall retains the ground: no retaining wall, stepped band, steps or railing (real04 sp_001
    is drawn 0.65 m into the basement L-1: its edges along x 1.0 and 1.65 m)."""
    reach = float(PLATFORM["keep_out_reach"] if reach is None else reach)
    if not keep_out:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        length = G.distance(a, b)
        if length < 1e-9:
            continue
        nx, ny = (b[1] - a[1]) / length, -(b[0] - a[0]) / length      # ccw: outward is to the right of the edge
        hits = 0
        for t in (0.25, 0.5, 0.75):
            p = G.point_along_segment(a, b, t)
            hits += int(_inside_any((p[0] + nx * reach, p[1] + ny * reach), keep_out))
        if hits >= 2:
            out.append(i)
    return out


def _band_blocked(quad, keep_out: Sequence) -> Optional[int]:
    """The index of the first ``keep_out`` polygon a stepped band's quad ``[a_in, b_in, b_out, a_out]`` enters, else
    None (pure; review of round 3): any of 18 points inside the quad (a 6 x 3 grid of its bilinear parameters, the
    boundary left out) lies in it. ``platforms`` passes the building outline and the copies' footprints shrunk by
    ``keep_out_wall`` (a band may end inside the outer wall) and the other platforms."""
    p00, p10, p11, p01 = quad[0], quad[1], quad[2], quad[3]
    for u in (1 / 12, 3 / 12, 5 / 12, 7 / 12, 9 / 12, 11 / 12):
        for v in (1 / 6, 3 / 6, 5 / 6):
            x = (1 - u) * (1 - v) * p00[0] + u * (1 - v) * p10[0] + u * v * p11[0] + (1 - u) * v * p01[0]
            y = (1 - u) * (1 - v) * p00[1] + u * (1 - v) * p10[1] + u * v * p11[1] + (1 - u) * v * p01[1]
            for j, poly in enumerate(keep_out):
                if G.point_in_polygon((x, y), poly):
                    return j
    return None


def _offset_corner(point, n_this, n_other, w: float, mitre: bool):
    """A corner of a band's edge moved outward by ``w`` (pure): along the bisector of this edge's outward normal
    ``n_this`` and the neighbouring edge's ``n_other`` when ``mitre`` (the neighbouring edge is stepped too, so the
    two bands meet without a gap or an overlap), else square: along ``n_this`` alone (review of round 3: the square
    branch offset along the argument that held the *next* edge's normal for the b corner, so every non-mitred b
    corner left the band skewed along the neighbouring edge)."""
    if mitre:
        dot = n_this[0] * n_other[0] + n_this[1] * n_other[1]
        if 1.0 + dot > 0.2:
            f = w / (1.0 + dot)
            return (point[0] + (n_this[0] + n_other[0]) * f, point[1] + (n_this[1] + n_other[1]) * f)
    return (point[0] + n_this[0] * w, point[1] + n_this[1] * w)


def _edge_excess(poly, i: int, z: float, gz, zone_w: float = 0.0):
    """``(direction, difference_m)`` of edge ``i`` against the ground (pure): ``down`` with the fill height when the
    ground lies under the level, ``up`` with the cut height when it lies over it (the larger of the two). With
    ``zone_w`` the ground of the band zone outside the edge (the strip ``zone_w`` wide) counts too."""
    n = len(poly)
    a, b = poly[i], poly[(i + 1) % n]
    pts = _edge_samples([a, b], 4)[0] + [a, b]
    length = G.distance(a, b)
    if zone_w > 0 and length > 1e-9:
        nx, ny = (b[1] - a[1]) / length, -(b[0] - a[0]) / length
        pts += [(x + nx * zone_w, y + ny * zone_w) for x, y in pts]
        pts += [(x + nx * zone_w / 2.0, y + ny * zone_w / 2.0) for x, y in pts[:6]]
    zs = [gz(*q) for q in pts]
    drop, rise = z - min(zs), max(zs) - z
    return ("down", drop) if drop >= rise else ("up", rise)


def stepped_bands(pf: dict, gz, cap: float = RETAINING_MAX_M, keep_out: Sequence = (),
                  keep_ids: Sequence = ()) -> list[dict]:
    """The intermediate terraces of a platform (pure; round 3): for every edge whose ground lies more than ``cap``
    under (fill) or over (cut) the level, bands ``PLATFORM["band_w"]`` wide outside the edge, each a step of at most
    ``cap`` below (or above) the one before, until the outermost band's own wall to the ground is within the cap
    (at most ``band_max`` bands). Band ends are mitred where the neighbouring edge is stepped the same way, square
    (on this edge's normal) elsewhere and for the whole edge when a mitred band would be a bow-tie
    (``_band_quad_ok``; the record says ``mitred``). Writes
    ``pf["stepped"]`` (``[{edge, bands, step_m, direction}]``) and ``pf["edge_floor"]`` (edge index as a string ->
    the first band's level: the parent's wall on that edge ends there) and returns the band records: ``id``
    ``<parent>_s<k>e<edge>``, ``parent``, ``step``, ``kind`` ``terrace``, ``z``, ``polygon``, ``shared_edges`` (the
    inner edge and a mitred end edge: the parent or the neighbouring band is there, no wall), ``edge_floor`` (an
    intermediate band's outer edge ends at the next band), ``bottom_z`` (the slab's bottom: the parent's level minus
    ``below``), ``ground``, ``stepped_from``. A sloped (draped) platform gets none. Review of round 3: an edge in
    ``pf["against_edges"]`` (it faces the building) gets no band, and a band whose quad enters a ``keep_out`` polygon
    (``_band_blocked``) is not built: the edge keeps the bands before it (``pf["band_blocked"]``: edge, bands, the
    blocking polygon's ``keep_ids`` entry)."""
    poly = geom2d.ccw(pf["polygon"])
    n = len(poly)
    z = float(pf["z"])
    pf["stepped"] = []
    pf["edge_floor"] = {}
    pf["band_blocked"] = []
    against = set(pf.get("against_edges") or [])
    if pf.get("sloped") or n < 3:
        return []
    band_w = PLATFORM["band_w"]
    normals, excess = [], []
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        length = G.distance(a, b)
        if length < 1e-9:
            normals.append((0.0, 0.0))
            excess.append(None)
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        normals.append((uy, -ux))                              # ccw: outward is to the right of the edge
        direction, diff = _edge_excess(poly, i, z, gz, zone_w=band_w)
        excess.append((direction, diff) if diff > cap + 1e-9 and length >= band_w / 2.0 and i not in against
                      else None)
    # 28 Oct 2026 (user on real04: "There could be better outside solutions to the grade slope"; sp_001's west side
    # stepped in six bands at six levels, -3.66 .. -4.16 m, a staircase of boxes): consecutive edges stepped the same way
    # are one terrace run, its bands at the run's levels (grading.run_steps), one level per tier along a side
    run_step = GR.run_steps(excess, cap)
    bands = []
    for i in range(n):
        if excess[i] is None:
            continue
        direction, diff = excess[i]
        sign = -1.0 if direction == "down" else 1.0
        count = max(1, int(math.ceil(diff / cap - 1e-9)))
        step = run_step.get(i, diff / count)
        prev_i, next_i = (i - 1) % n, (i + 1) % n
        same_a = excess[prev_i] is not None and excess[prev_i][0] == direction
        same_b = excess[next_i] is not None and excess[next_i][0] == direction
        a, b = poly[i], poly[next_i]

        # Mitred ends where the neighbouring edge steps the same way; square ends for the whole edge when a mitred
        # band would be a bow-tie (a reflex corner, or an edge shorter than the mitre: real04 sp_001 edge 16 is
        # 0.67 m long and its band's offset corners crossed, a twisted slab of 0.4 m² over a 0.08 m² polygon) or
        # would enter a keep-out polygon that square ends miss (review of round 3: real04 sp_002 edge 14, whose
        # mitred end reached into the parking spk_001).
        def attempt(mitre_a: bool, mitre_b: bool):
            mine: list[dict] = []
            k = 0
            while k < PLATFORM["band_max"]:
                k += 1
                zk = round(z + sign * k * step, 3)
                w_in, w_out = (k - 1) * band_w, k * band_w
                a_in = _offset_corner(a, normals[i], normals[prev_i], w_in, mitre_a) if w_in > 0 else a
                b_in = _offset_corner(b, normals[i], normals[next_i], w_in, mitre_b) if w_in > 0 else b
                a_out = _offset_corner(a, normals[i], normals[prev_i], w_out, mitre_a)
                b_out = _offset_corner(b, normals[i], normals[next_i], w_out, mitre_b)
                if not _band_quad_ok(a_in, b_in, b_out, a_out):
                    return mine, "bow-tie", None
                hit = _band_blocked([a_in, b_in, b_out, a_out], keep_out)
                if hit is not None:                             # it would enter the building or another platform
                    return mine, "blocked", hit
                # 25 Oct 2026 (real04 sp_004 at its floor level: the bands of two short edges of a notch overlapped):
                # a band never enters this platform's earlier bands; the first band of an edge whose place an earlier
                # band at its level already takes is served by it (the edge's wall ends at that band)
                own = _band_blocked([a_in, b_in, b_out, a_out], [q["polygon"] for q in bands])
                if own is not None:
                    if k == 1 and abs(float(bands[own]["z"]) - zk) <= PLATFORM["level_tol"]:
                        return mine, "served", own
                    return mine, "blocked_own", own
                quad = geom2d.ccw([a_in, b_in, b_out, a_out])

                def edge_index(p0, p1):
                    m = G.segment_midpoint(p0, p1)
                    return next((j for j in range(len(quad))
                                 if G.distance(G.segment_midpoint(quad[j], quad[(j + 1) % len(quad)]), m) < 1e-6), None)

                inner_idx = edge_index(a_in, b_in)
                shared = [j for j in (inner_idx, edge_index(a_in, a_out) if mitre_a else None,
                                      edge_index(b_in, b_out) if mitre_b else None) if j is not None]
                outer_idx = edge_index(a_out, b_out)
                if mine and mine[-1].get("outer_edge") is not None:
                    mine[-1]["edge_floor"][str(mine[-1]["outer_edge"])] = zk   # the band before ends at this level
                samples = list(quad) + [G.polygon_centroid(quad)] + [q for seg in _edge_samples(quad) for q in seg]
                zs = [gz(x, y) for x, y in samples]
                ground = {"min": round(min(zs), 3), "mean": round(sum(zs) / len(zs), 3), "max": round(max(zs), 3)}
                outer = [gz(*q) for q in _edge_samples([a_out, b_out], 4)[0]] + [gz(*a_out), gz(*b_out)]
                left = (zk - min(outer)) if direction == "down" else (max(outer) - zk)
                mine.append({"id": f"{pf['id']}_s{k}e{i}", "parent": pf["id"], "step": k, "polygon": quad,
                             "holes": [], "z": zk, "kind": "terrace", "source": "stepped", "area_id": pf.get("area_id"),
                             "z_source": "stepped terrace", "marks": [], "ground": ground, "sloped": False,
                             "pools": [], "inferred": True, "material": pf.get("material"), "colour": pf.get("colour"),
                             "shared_edges": shared, "outer_edge": outer_idx, "inner_edge": inner_idx, "edge_floor": {},
                             "bottom_z": round(z - PLATFORM["below"], 3), "mitred": [bool(mitre_a), bool(mitre_b)],
                             "stepped_from": {"edge": i, "direction": direction, "difference_m": round(diff, 3),
                                              "step_m": round(step, 3)}})
                if left <= cap + 1e-9:
                    return mine, "done", None
            return mine, "band_max", None                   # band_max bands and the outermost wall still over the cap

        chosen = None
        for mitre_a, mitre_b in [(same_a, same_b)] + ([(False, False)] if same_a or same_b else []):
            mine, status, hit = attempt(mitre_a, mitre_b)
            complete = status in ("done", "band_max", "served")
            if chosen is None or complete or len(mine) > len(chosen[0]):
                chosen = (mine, status, hit, mitre_a, mitre_b)
            if complete:
                break
        mine, status, hit, mitre_a, mitre_b = chosen
        if status == "served":
            pf["edge_floor"][str(i)] = float(bands[hit]["z"])
            pf.setdefault("band_served", []).append({"edge": i, "by": bands[hit]["id"]})
            continue
        if status == "blocked_own":
            pf["band_blocked"].append({"edge": i, "bands": len(mine), "direction": direction, "by": bands[hit]["id"]})
        elif status in ("blocked", "band_max"):
            by = "band_max" if status == "band_max" else (keep_ids[hit] if hit is not None and hit < len(keep_ids)
                                                           else "keep_out")
            pf["band_blocked"].append({"edge": i, "bands": len(mine), "direction": direction, "by": by})
        if not mine:
            continue
        bands += mine
        pf["stepped"].append({"edge": i, "bands": len(mine), "step_m": round(step, 3), "direction": direction,
                              "mitred": [bool(mitre_a), bool(mitre_b)], "run_level": i in run_step})
        pf["edge_floor"][str(i)] = round(z + sign * step, 3)
    # 28 Oct 2026: a mitred band end with no band of its level beyond it gets its wall (never a bare slab side)
    GR.close_band_ends(bands, PLATFORM["level_tol"])
    return bands


def _segments_cross(p0, p1, q0, q1) -> bool:
    """Whether the open segments ``p0``-``p1`` and ``q0``-``q1`` cross each other (pure; a shared end is no
    crossing)."""
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = orient(q0, q1, p0), orient(q0, q1, p1)
    d3, d4 = orient(p0, p1, q0), orient(p0, p1, q1)
    return d1 * d2 < -1e-12 and d3 * d4 < -1e-12


def _band_quad_ok(a_in, b_in, b_out, a_out) -> bool:
    """A stepped band's quad is a proper strip (pure): its outer edge runs the way of its inner edge, its two end
    edges do not cross and it has an area. A mitred band at a reflex corner, or on an edge shorter than its mitre,
    fails (a bow-tie) and the edge gets square ends instead."""
    ux, uy = b_in[0] - a_in[0], b_in[1] - a_in[1]
    if (b_out[0] - a_out[0]) * ux + (b_out[1] - a_out[1]) * uy <= 1e-9:
        return False
    if abs(G.polygon_signed_area([a_in, b_in, b_out, a_out])) < 1e-6:
        return False
    return not _segments_cross(a_in, a_out, b_in, b_out)


def sloped_box(centre, length: float, thickness: float, angle_deg: float, z0: float, z1_start: float,
               z1_end: float, z0_end: Optional[float] = None) -> tuple[list, list]:
    """``(verts, faces)`` of a wall, kerb or rail piece (pure): ``length`` along ``angle_deg``, ``thickness``
    across, its bottom from ``z0`` (the start end) to ``z0_end`` (default ``z0``: flat) and its top from
    ``z1_start`` to ``z1_end`` (25 Oct 2026: pieces with flat tops stepped like teeth along a slope)."""
    z0_end = z0 if z0_end is None else z0_end
    lo, top = min(z0, z0_end), max(z1_start, z1_end)
    v, f = geom2d.box((centre[0], centre[1], (lo + top) / 2.0), (length, thickness, top - lo), angle_deg)
    v = [list(p) for p in v]
    for k, zb in ((0, z0), (3, z0), (1, z0_end), (2, z0_end)):
        v[k][2] = zb
    for k, zt, zb in ((4, z1_start, z0), (7, z1_start, z0), (5, z1_end, z0_end), (6, z1_end, z0_end)):
        v[k][2] = max(zt, zb + 0.01)
    return [tuple(p) for p in v], f


def guard_parts(p0, p1, z_start: float, z_end: float) -> tuple[list, list, list]:
    """``(rails, panels, posts)`` of a guard on a sloping wall top from ``p0`` (standing at ``z_start``) to ``p1``
    (``z_end``) (pure; ``shell.RAILING`` sizes: a rail, a glass panel and a post at ``p0``; 25 Oct 2026)."""
    from wenart.blender.shell import RAILING as R

    length = G.distance(p0, p1)
    if length <= 1e-6:
        return [], [], []
    mid, angle = G.segment_midpoint(p0, p1), G.segment_angle_deg(p0, p1)
    h, r = float(R["height"]), float(R["rail"])
    rail = sloped_box(mid, length, r, angle, z_start + h - r, z_start + h, z_end + h, z_end + h - r)
    panel = sloped_box(mid, length, float(R["panel"]), angle, z_start + float(R["panel_bottom"]), z_start + h - r,
                       z_end + h - r, z_end + float(R["panel_bottom"]))
    post = geom2d.box((p0[0], p0[1], z_start + (h - r) / 2.0), (float(R["post"]), float(R["post"]), h - r), angle)
    return [rail], [panel], [post]


def wall_pieces(a, b, z: float, gz, floor: Optional[float] = None, piece_m: Optional[float] = None) -> list[dict]:
    """The retaining wall pieces along one platform edge (pure; round 3): the edge cut into pieces of at most
    ``piece_m`` (``PLATFORM["wall_piece_m"]``); a piece gets a wall when the ground along it lies more than
    ``level_tol`` under the level (fill) or over it (cut), from ``below`` under its lowest ground (or the level) to
    the level + ``lip`` (fill) or its highest ground + 0.1 (cut). With ``floor`` (a stepped band outside the edge)
    the piece's ground is the band's level and the wall ends there. ``height_m`` is the face a viewer can see:
    ``max(z, ground max) - min(z, ground min)`` over the piece (the fill height, the cut height, or the ground span
    where the ground crosses the level). ``[{"p0", "p1", "zs", "drop", "rise", "z0", "z1", "height_m", "to_band"}]``."""
    piece_m = float(piece_m or PLATFORM["wall_piece_m"])
    length = G.distance(a, b)
    if length < 0.05:
        return []
    k = max(1, int(math.ceil(length / piece_m - 1e-9)))
    tol, lip, below = PLATFORM["level_tol"], PLATFORM["lip"], PLATFORM["below"]
    out = []
    for j in range(k):
        p0, p1 = G.point_along_segment(a, b, j / k), G.point_along_segment(a, b, (j + 1) / k)
        if floor is not None:
            zs = [float(floor)]
        else:
            zs = [gz(*q) for q in _edge_samples([p0, p1], 4)[0]] + [gz(*p0), gz(*p1)]
        drop, rise = z - min(zs), max(zs) - z
        if drop <= tol and rise <= tol:
            continue
        z0 = min(z, min(zs)) - below
        z1 = max(z + lip, max(zs) + (lip if floor is not None else 0.1)) if rise > tol else z + lip
        # 25 Oct 2026 (real04 ext_7: the cut wall beside the driveway read as a saw-tooth): a cut piece's top follows
        # the ground from one end to the other (its ends' ground + 0.1, never under the level + lip)
        if rise > tol and floor is None:
            ends = tuple(round(max(z + lip, gz(*q) + 0.1), 4) for q in (p0, p1))
        else:
            ends = (round(z1, 4), round(z1, 4))
        out.append({"p0": p0, "p1": p1, "zs": zs, "drop": round(drop, 4), "rise": round(rise, 4), "z0": round(z0, 4),
                    "z1": round(z1, 4), "z1_ends": ends, "height_m": round(max(z, max(zs)) - min(z, min(zs)), 3),
                    "to_band": floor is not None, "piece": j})
    return out


def platform_wall_max(pf: dict, gz) -> float:
    """The tallest retaining wall face a platform record builds (pure; round 3): the ``wall_pieces`` of every edge
    that is not a band's inner edge, with the first band's level on a stepped edge (``edge_floor``). Sloped
    platforms build no wall."""
    return round(max(platform_wall_edges(pf, gz).values() or [0.0]), 3)


def platform_wall_edges(pf: dict, gz) -> dict[int, float]:
    """``{edge index: the tallest wall face on it}`` of a platform record (pure): the ``wall_pieces`` of every edge
    that is not a band's inner edge or an edge facing the building (``against_edges``), with the first band's level
    on a stepped edge (``edge_floor``); edges without a wall are left out. Sloped platforms build no wall."""
    if pf.get("sloped"):
        return {}
    poly = geom2d.ccw(pf["polygon"])
    n = len(poly)
    z = float(pf["z"])
    floors = pf.get("edge_floor") or {}
    shared = set(pf.get("shared_edges") or []) | set(pf.get("against_edges") or [])
    out: dict[int, float] = {}
    for i in range(n):
        if i in shared:
            continue
        floor = float(floors[str(i)]) if str(i) in floors else None
        for piece in wall_pieces(poly[i], poly[(i + 1) % n], z, gz, floor):
            out[i] = round(max(out.get(i, 0.0), piece["height_m"]), 3)
    return out


def slab_with_holes(outer, holes, z_top: float, z_bottom: float) -> tuple[list, list]:
    """A closed slab (pure): the region ``outer`` minus ``holes`` as top and bottom faces with vertical sides along
    every loop (the hole sides face into the hole)."""
    outer = geom2d.ccw(outer)
    hs = [geom2d.ccw(h) for h in holes if len(h) >= 3]
    top_planes = [(0.0, 0.0, z_top)]
    bottom_planes = [(0.0, 0.0, z_bottom)]
    vt, ft = geom2d.polygon_faces(outer, hs, z_top, facing_up=True)
    vb, fb = geom2d.polygon_faces(outer, hs, z_bottom, facing_up=False)
    parts = [(vt, ft), (vb, fb)]
    loops = [outer] + [list(reversed(h)) for h in hs]
    for loop in loops:
        quads = geom2d.side_faces(loop, top_planes, bottom_planes)
        if quads:
            verts, faces = [], []
            for q in quads:
                base = len(verts)
                verts += [tuple(v) for v in q]
                faces.append([base + i for i in range(len(q))])
            parts.append((verts, faces))
    return geom2d.merge(parts)


def railing_runs(a, b, i: int, pf: dict) -> list[tuple]:
    """The stretches of a platform's railing on edge ``i`` (pure): the whole edge, or (25 Oct 2026, architect A2: a
    railing closed real04's pool-deck steps) the two pieces beside the flight when the edge is in ``railing_gaps``."""
    # UL162: an inward flight arrives at the edge itself: its railing always leaves the flight's gap
    if (i not in (pf.get("railing_gaps") or []) and not pf.get("flight_inward")) or i != pf.get("steps_edge"):
        return [(a, b)]
    from wenart.blender.architect import STEP_GAP_M
    length = G.distance(a, b)
    if length <= 1e-6:
        return []
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    # 28 Oct 2026: the flight has cheek walls on both sides (grading.down_flight): the railing stops beside them
    half = PLATFORM["step_width"] / 2.0 + GR.GRADE["cheek_t"] + STEP_GAP_M
    at = float(((pf.get("flight") or {}).get("at")) or length / 2.0)      # UL162: an inward flight slid along its edge
    t0, t1 = at - half, at + half
    out = []
    if t0 > 0.2:
        out.append((a, (a[0] + ux * t0, a[1] + uy * t0)))
    if length - t1 > 0.2:
        out.append(((a[0] + ux * t1, a[1] + uy * t1), b))
    return out


def up_flight(pf: dict, terrain: Optional[dict] = None, gz=None) -> Optional[dict]:
    """The flight of steps up out of a sunken platform (``steps_dir: up``; pure, 25 Oct 2026): from the middle of its
    steps edge out into the slope until the treads reach the ground. ``{"edge", "mid", "out", "count", "rise",
    "length", "half_w", "footprint", "landing"}``: ``footprint`` is the flight with its cheek walls (a hole in the
    ground), ``landing`` the ground point past its top step. None for any other platform."""
    i = pf.get("steps_edge")
    poly = pf.get("polygon") or []
    if pf.get("steps_dir") != "up" or i is None or len(poly) < 3 or pf.get("sloped"):
        return None
    if gz is None:
        if terrain is None:
            return None
        gz = lambda x, y: ground_z(terrain, x, y)          # noqa: E731
    a, b = poly[i], poly[(i + 1) % len(poly)]
    length = G.distance(a, b)
    if length <= 1e-6:
        return None
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    out = (uy, -ux)                                          # counter-clockwise: the right side is outside
    mid = G.segment_midpoint(a, b)
    z, tread = float(pf["z"]), PLATFORM["step_tread"]
    count = 1
    for _ in range(4):                                       # the ground rises further out: settle the count
        d = count * tread
        g = gz(mid[0] + out[0] * d, mid[1] + out[1] * d)
        count = max(1, min(12, int(math.ceil((g - z) / PLATFORM["step_rise"] - 1e-9))))
    d = count * tread
    rise = max(PLATFORM["level_tol"], gz(mid[0] + out[0] * d, mid[1] + out[1] * d) - z)
    half_w = PLATFORM["step_width"] / 2.0
    t = PLATFORM["wall_t"]
    if pf.get("flight_inward"):
        # UL162: the flight runs down into the platform from its edge (the road beside it stays whole), at the spot of
        # the edge nearest its middle where its footprint stays clear of the platform's pools and holes
        top = gz(mid[0] + out[0] * (t + 0.3), mid[1] + out[1] * (t + 0.3))
        rise = max(PLATFORM["level_tol"], top - z)
        count = max(1, min(12, int(math.ceil(rise / PLATFORM["step_rise"] - 1e-9))))
        d = count * tread
        at = inward_flight_at(pf, a, (ux, uy), out, length, d, half_w + t)
        if at is not None:
            mid = (a[0] + ux * at, a[1] + uy * at)
            top = gz(mid[0] + out[0] * (t + 0.3), mid[1] + out[1] * (t + 0.3))
            rise = max(PLATFORM["level_tol"], top - z)
            count = max(1, min(12, int(math.ceil(rise / PLATFORM["step_rise"] - 1e-9))))
            d = count * tread
            return {"edge": i, "mid": mid, "out": out, "count": count, "rise": round(rise, 3), "length": round(d, 3),
                    "half_w": half_w, "inward": True, "at": round(at, 4),
                    "footprint": _rect_along(mid, out, -d, 0.0, half_w + t),
                    "landing": (mid[0] + out[0] * (t + 0.3), mid[1] + out[1] * (t + 0.3)),
                    "span": (at - half_w - t, at + half_w + t)}
        mid = G.segment_midpoint(a, b)                       # no clear spot: the flight runs out (as before)
        z, tread = float(pf["z"]), PLATFORM["step_tread"]
        count = 1
        for _ in range(4):
            dd = count * tread
            g = gz(mid[0] + out[0] * dd, mid[1] + out[1] * dd)
            count = max(1, min(12, int(math.ceil((g - z) / PLATFORM["step_rise"] - 1e-9))))
        d = count * tread
        rise = max(PLATFORM["level_tol"], gz(mid[0] + out[0] * d, mid[1] + out[1] * d) - z)
    return {"edge": i, "mid": mid, "out": out, "count": count, "rise": round(rise, 3), "length": round(d, 3),
            "half_w": half_w, "footprint": _rect_along(mid, out, 0.0, d, half_w + t),
            "landing": (mid[0] + out[0] * (d + 0.6), mid[1] + out[1] * (d + 0.6)), "span": (length / 2.0 - half_w - t,
                                                                                            length / 2.0 + half_w + t)}


INWARD_STEP_M = 0.1                # the spots an inward flight tries along its edge


def inward_flight_at(pf: dict, a, u, out, length: float, depth: float, half: float) -> Optional[float]:
    """Where along its edge (metres from ``a``) an inward flight of ``depth`` and half-width ``half`` stands (pure;
    lesson UL162): the spot nearest the edge's middle whose footprint lies inside the platform and clear of its holes
    (the pools); None when no spot along the edge is clear."""
    from shapely.geometry import Polygon

    poly = Polygon(pf["polygon"])
    holes = [Polygon(h) for h in pf.get("holes") or [] if len(h) >= 3]
    lo, hi = half, length - half
    if hi < lo:
        return None
    n = int((hi - lo) / INWARD_STEP_M)
    spots = sorted({round(lo + k * INWARD_STEP_M, 4) for k in range(n + 1)} | {round(length / 2.0, 4)},
                   key=lambda s: abs(s - length / 2.0))
    for s in spots:
        if not lo - 1e-9 <= s <= hi + 1e-9:
            continue
        m = (a[0] + u[0] * s, a[1] + u[1] * s)
        fp = Polygon(_rect_along(m, out, -depth, 0.0, half))
        if fp.difference(poly.buffer(0.02)).area > 1e-4:
            continue
        if any(fp.intersects(h) and fp.intersection(h).area > 1e-4 for h in holes):
            continue
        return s
    return None


def up_flight_parts(fl: dict, z: float, gz) -> tuple[list, list]:
    """``(steps, cheeks)`` meshes of an up flight (pure): ``count`` treads rising from the platform to the ground and
    a cheek wall on each side holding the slope back, its top 0.1 m over the ground."""
    mid, out, n, tread = fl["mid"], fl["out"], fl["count"], PLATFORM["step_tread"]
    r = fl["rise"] / n
    below, t = PLATFORM["below"], PLATFORM["wall_t"]
    if fl.get("inward"):
        # UL162: the steps rise towards the edge inside the platform, a low cheek on each side from the first tread to
        # the road's level at the edge (no block stands over the road)
        steps = [geom2d.prism(_rect_along(mid, out, -(n - j + 1) * tread, -(n - j) * tread, fl["half_w"]),
                              z - below, z + j * r) for j in range(1, n + 1)]
        cheeks = []
        side = (-out[1], out[0])
        angle = math.degrees(math.atan2(out[1], out[0]))
        for sgn in (-1.0, 1.0):
            off = sgn * (fl["half_w"] + t / 2.0)
            p0 = (mid[0] + side[0] * off - out[0] * fl["length"], mid[1] + side[1] * off - out[1] * fl["length"])
            p1 = (mid[0] + side[0] * off, mid[1] + side[1] * off)
            cheeks.append(sloped_box(G.segment_midpoint(p0, p1), fl["length"], t, angle, z - below, z + r + 0.05,
                                     z + fl["rise"]))
        return steps, cheeks
    steps = [geom2d.prism(_rect_along(mid, out, (j - 1) * tread, j * tread, fl["half_w"]), z - below, z + j * r)
             for j in range(1, n + 1)]
    cheeks = []
    side = (-out[1], out[0])
    angle = math.degrees(math.atan2(out[1], out[0]))
    for sgn in (-1.0, 1.0):
        off = sgn * (fl["half_w"] + t / 2.0)
        p0 = (mid[0] + side[0] * off, mid[1] + side[1] * off)
        p1 = (p0[0] + out[0] * fl["length"], p0[1] + out[1] * fl["length"])
        c = G.segment_midpoint(p0, p1)
        cheeks.append(sloped_box(c, fl["length"], t, angle, z - below, max(z + 0.05, gz(*p0) + 0.1),
                                 max(z + fl["rise"] + 0.05, gz(*p1) + 0.1)))
    return steps, cheeks


def platform_parts(pf: dict, terrain: dict) -> list[dict]:
    """The meshes of one platform (pure): ``[{"part": slab | wall | kerb | steps | railing, "verts", "faces"}]``.
    The slab is a closed block from ``PLATFORM["below"]`` under its lowest ground (or ``bottom_z``: a band's slab
    reaches down to its parent's level) to ``z`` (its holes are the pools); a retaining wall skin (``wall_t``) stands
    outside every edge where the ground lies more than ``level_tol`` under the level (fill) or over it (cut: the wall
    holds the slope back up to the ground), with a ``lip`` over the slab; on an edge with a stepped band
    (``edge_floor``, round 3) the wall ends at the band's level, so it is never taller than ``RETAINING_MAX_M``; a
    band's ``shared_edges`` (its inner edge) get no wall, kerb or steps; kerbs along the edges of a parking, a path
    or a sloped area; the flight of steps on ``steps_edge`` down to the ground (or the band); a railing (rail and
    panel, ``shell.railing_parts``) on the ``railing_edges`` of a terrace or pool deck that is not a band. The
    ``wall`` part carries ``walls``: ``[{edge, height_m, z0, z1}]`` (the visible height over the floor)."""
    from wenart.blender import details as D

    if pf.get("roof_only"):
        return cover_parts(pf)             # 13 Dec 2026 (round S7): a canopy or a roof surface: the roof only
    # 28 Oct 2026: a platform's own banks shape the ground its walls and flight meet, even on a bare terrain model
    if pf.get("embankments") and not terrain.get("grading"):
        terrain = GR.graded_terrain(terrain, [pf])
    poly = geom2d.ccw(pf["polygon"])
    z = float(pf["z"])
    out = []
    n = len(poly)
    floors = {int(k): float(v) for k, v in (pf.get("edge_floor") or {}).items()}
    # a band's inner edge (the parent is there) and an edge facing the building (its wall retains there; review of
    # round 3) get no wall, kerb, steps or railing
    shared = set(pf.get("shared_edges") or []) | set(pf.get("against_edges") or [])
    # 30 Oct 2026 (lesson UL129): a flight of another platform runs out under this one: its footprint is a hole here
    cuts = [c["polygon"] for c in pf.get("cuts") or [] if len(c.get("polygon") or []) >= 3]
    if pf.get("sloped"):
        v, f = draped_faces(poly, list(pf.get("holes") or []) + cuts, terrain, lift=PAVING_LIFT)
        out.append({"part": "slab", "verts": v, "faces": f})
    elif pf.get("elevated"):
        # 26 Oct 2026: an upper balcony or terrace is a slab at its floor, SPACE_SLAB_M thick, no base to the ground
        v, f = slab_with_holes(poly, pf.get("holes") or [], z, z - SPACE_SLAB_M)
        out.append({"part": "slab", "verts": v, "faces": f})
        # 30 Oct 2026 (lesson UL214): the crisp edge band on its exposed edges (``fascia_edges``)
        band = fascia_parts(pf)
        if band:
            v, f = geom2d.merge(band)
            out.append({"part": "fascia", "verts": v, "faces": f})
    else:
        zmin = min(ground_z(terrain, x, y) for x, y in poly)
        bottom = min(z, zmin) - PLATFORM["below"]
        if pf.get("bottom_z") is not None:
            bottom = min(bottom, float(pf["bottom_z"]))
        v, f = slab_with_holes(poly, list(pf.get("holes") or []) + [h for h in (clip_to(poly, c) for c in cuts)
                                                                    if len(h) >= 3], z, bottom)
        out.append({"part": "slab", "verts": v, "faces": f})
    tol = PLATFORM["level_tol"]
    walls, kerbs, steps, rails, panels, wall_recs = [], [], [], [], [], []
    copings, tread_recs = [], []
    parapets = set(parapet_edges(pf))                   # round S21: a solid parapet in place of the balustrade
    flight = up_flight(pf, terrain)
    if flight is not None and flight["edge"] not in shared:
        st, ch = up_flight_parts(flight, z, lambda x, y: ground_z(terrain, x, y))
        steps += st
        walls += ch
    # 28 Oct 2026 (users on real04: "There could be better outside solutions to the grade slope", "Better solutions
    # needed for the elevation difference outside": every tread of sp_001's and sp_004's flights lay 5-23 cm under the
    # cross-falling ground, loose bars in the grass): the flight down follows the ground to its foot, each tread a
    # solid block, cheek walls, a landing at its foot, a hole in the lawn (grading.down_flight); the edge's wall leaves
    # its place free
    down = GR.down_flight(pf, lambda x, y: ground_z(terrain, x, y)) if pf.get("steps_edge") not in shared else None
    if down is not None:
        fm = GR.flight_meshes(down, lambda x, y: ground_z(terrain, x, y), PLATFORM["below"])
        steps += fm["steps"]
        walls += fm["walls"]
        rails += fm["rails"]
        tread_recs = fm["treads"]
    coping_t, coping_over = GR.GRADE["coping_t"], GR.GRADE["coping_over"]
    for i in range(n):
        if i in shared:
            continue
        a, b = poly[i], poly[(i + 1) % n]
        length = G.distance(a, b)
        if length < 0.05:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = uy, -ux                                        # ccw: the right side of the edge is outside
        angle = G.segment_angle_deg(a, b)
        if not pf.get("sloped") and not pf.get("elevated"):
            # the wall in pieces that follow the ground (wall_pieces); pieces overlap by the thickness, every
            # second one 2 mm thicker (no coplanar faces); an up flight's edge has a gap for the flight
            gzf = lambda x, y: ground_z(terrain, x, y)          # noqa: E731
            gap = flight["span"] if flight is not None and i == flight["edge"] else \
                (down["span"] if down is not None and i == down["edge"] else None)
            # 30 Oct 2026 (UL148): the stretches where the wall would enter the building are left out too
            gaps = ([list(gap)] if gap is not None else []) + list((pf.get("wall_cuts") or {}).get(str(i)) or [])
            if gaps:
                pieces = [dict(pc, piece=pc["piece"] + 100 * k) for k, (q0, q1) in enumerate(_uncut(a, b, gaps))
                          for pc in wall_pieces(q0, q1, z, gzf, floors.get(i))]
            else:
                pieces = wall_pieces(a, b, z, gzf, floors.get(i))
            t = PLATFORM["wall_t"]
            for piece in pieces:
                pm = G.segment_midpoint(piece["p0"], piece["p1"])
                reach = G.distance(piece["p0"], piece["p1"]) + t
                c = (pm[0] + nx * (t / 2.0 + 0.001), pm[1] + ny * (t / 2.0 + 0.001))
                walls.append(sloped_box(c, reach, t + 0.002 * (piece["piece"] % 2), angle, piece["z0"],
                                        *piece.get("z1_ends", (piece["z1"], piece["z1"]))))
                # 28 Oct 2026: every retaining wall carries a coping (the steps' stone), its top 1 cm over the wall
                za, zb = piece.get("z1_ends", (piece["z1"], piece["z1"]))
                odd = 0.002 * (piece["piece"] % 2)
                copings.append(sloped_box(c, reach, t + 2.0 * coping_over + odd, angle, za - coping_t + 0.01,
                                          za + 0.01 + odd, zb + 0.01 + odd, zb - coping_t + 0.01))
                wall_recs.append({"edge": i, "piece": piece["piece"], "height_m": piece["height_m"], "z0": piece["z0"],
                                  "z1": piece["z1"], "to_band": piece["to_band"]})
                if piece["rise"] > GUARD_RISE_M and not piece["to_band"]:
                    # 25 Oct 2026: the ground over a wall taller than the cap (no band fits there, e.g. a driveway
                    # beside a sunken pool deck) is a fall into the deck: a guard on the wall top
                    off = t / 2.0
                    ga = (piece["p0"][0] + nx * off, piece["p0"][1] + ny * off)
                    gb = (piece["p1"][0] + nx * off, piece["p1"][1] + ny * off)
                    rl, pn, po = guard_parts(ga, gb, *piece["z1_ends"])
                    rails += rl + po
                    panels += pn
                    wall_recs[-1]["guard"] = True
        if pf.get("edge") == "kerb" or pf.get("kind") in ("parking", "path"):
            kh, kw = PLATFORM["kerb_h"], PLATFORM["kerb_w"]
            # 30 Oct 2026 (lesson UL129): no kerb piece where another surface abuts the edge (``kerb_gaps``)
            kgaps = [(float(g[1]), float(g[2])) for g in pf.get("kerb_gaps") or [] if int(g[0]) == i]
            if pf.get("sloped"):
                k = max(1, int(math.ceil(length / PLOT_WALL_STEP_M)))
                for j in range(k):
                    if kgaps and _in_gaps((j + 0.5) * length / k, kgaps):
                        continue
                    p0, p1 = G.point_along_segment(a, b, j / k), G.point_along_segment(a, b, (j + 1) / k)
                    m2 = G.segment_midpoint(p0, p1)
                    # review of round 3 (P1 real04 ext_5: the parking's kerb pieces floated as bars over the slope):
                    # each piece reaches down to 2 cm under the lowest ground of its footprint (the piece's ends
                    # with the kw/2 overlap, on both faces), its top kh over the highest
                    ends = [(p0[0] - ux * kw / 2.0, p0[1] - uy * kw / 2.0), (p1[0] + ux * kw / 2.0, p1[1] + uy * kw / 2.0)]
                    g_end = [[ground_z(terrain, q[0] + nx * off, q[1] + ny * off) for off in (0.0, kw)] for q in ends]
                    g = [ground_z(terrain, *m2)] + g_end[0] + g_end[1]
                    # 25 Oct 2026 (real04 ext_7: the kerb pieces read as teeth): the top follows the slope
                    zb = min(g) - 0.02
                    kerbs.append(sloped_box((m2[0] + nx * kw / 2.0, m2[1] + ny * kw / 2.0), G.distance(p0, p1) + kw,
                                            kw, angle, zb, max(g_end[0]) + PAVING_LIFT + kh,
                                            max(g_end[1]) + PAVING_LIFT + kh))
            else:
                for s0, s1 in (_outside_gaps(length, kgaps) if kgaps else [(0.0, length)]):
                    cm = G.point_along_segment(a, b, (s0 + s1) / 2.0 / length)
                    kerbs.append(geom2d.box((cm[0] + nx * kw / 2.0, cm[1] + ny * kw / 2.0, z + kh / 2.0 - 0.02),
                                            (s1 - s0 + kw, kw, kh + 0.04), angle))
        if i in parapets:
            gd = pf["guard"]
            pt, ph = float(gd.get("thickness_m") or 0.15), float(gd.get("height_m") or 1.0)
            pm = G.segment_midpoint(a, b)
            walls.append(geom2d.box((pm[0] - nx * pt / 2.0, pm[1] - ny * pt / 2.0, z + ph / 2.0), (length, pt, ph), angle))
            continue
        if i in (pf.get("railing_edges") or []) and pf.get("kind") in ("terrace", "pool") and not pf.get("parent") \
                and not pf.get("elevated"):
            discs = column_discs(pf, z)
            for ra, rb in railing_runs(a, b, i, pf):
                # 30 Oct 2026 (UL209): a guard stops at a post or column standing on its line
                for qa, qb, ca, cb in (free_runs(ra, rb, discs, COLUMN["guard_gap_m"]) if discs
                                       else [(ra, rb, False, False)]):
                    metal, panes = D.balustrade(qa, qb, z, 1.0, pf.get("balustrade") or D.DEFAULT_KIND,
                                                ends=(not ca, not cb))
                    rails += metal
                    panels += panes
    # 30 Oct 2026 (lesson UL209, user on real06's balcony: "handrails not making sense"): an upper slab's guard stands
    # COLUMN["guard_inset_m"] in from its edge (it stood on the edge line, half over the void, and ran through the
    # columns on that line), one straight run along each side (the edge pieces merged), meeting at the corners, up to
    # the walls, and stopping at every column it meets (no post beside a column)
    if pf.get("elevated") and pf.get("railing_edges") and pf.get("kind") in ("terrace", "pool") \
            and not pf.get("parent"):
        discs = column_discs(pf, z)
        lines = guard_lines(poly, [e for e in pf["railing_edges"] if e not in parapets], COLUMN["guard_inset_m"])
        runs = [r for la, lb in lines for r in (free_runs(la, lb, discs, COLUMN["guard_gap_m"]) if discs
                                                 else [(la, lb, False, False)])]
        kind = pf.get("balustrade") or D.DEFAULT_KIND
        if any(ca or cb for _a, _b, ca, cb in runs):
            kind = D.framed_kind(kind)                   # columns frame it: no posts of its own (UL209)
        for qa, qb, ca, cb in runs:
            metal, panes = D.balustrade(qa, qb, z, 1.0, kind, ends=(not ca, not cb))
            rails += metal
            panels += panes
    # 28 Oct 2026: a bank end that cannot run on (no cone) is held by a wing wall with its coping (grading.wing_walls)
    if pf.get("embankments") and not pf.get("sloped") and not pf.get("elevated"):
        natural = (lambda x, y: _terrain_z(terrain, x, y))
        t = PLATFORM["wall_t"]
        for k, w in enumerate(GR.wing_walls(pf, natural, lambda x, y: ground_z(terrain, x, y))):
            length = G.distance(w["p0"], w["p1"])
            if length < 0.05:
                continue
            c = G.segment_midpoint(w["p0"], w["p1"])
            angle = G.segment_angle_deg(w["p0"], w["p1"])
            za, zb = w["z1_ends"]
            odd = 0.002 * (k % 2)
            walls.append(sloped_box(c, length + t, t + odd, angle, w["z0"], za, zb))
            copings.append(sloped_box(c, length + t, t + 2.0 * coping_over + odd, angle, za - coping_t + 0.01,
                                      za + 0.01 + odd, zb + 0.01 + odd, zb - coping_t + 0.01))
    for part, meshes in (("wall", walls), ("coping", copings), ("kerb", kerbs), ("steps", steps),
                         ("railing", rails + panels)):
        if meshes:
            v, f = geom2d.merge(meshes)
            rec = {"part": part, "verts": v, "faces": f}
            if part == "railing":
                # The rails and posts in metal (slot 0), the panels in glass (slot 1): one material made real04's
                # terrace guard a solid steel slab beside the basement (24 Oct 2026).
                rec["slots"] = [0] * sum(len(m[1]) for m in rails) + [1] * sum(len(m[1]) for m in panels)
            if part == "wall":
                rec["walls"] = wall_recs
            if part == "steps" and tread_recs:
                rec["treads"] = tread_recs              # 28 Oct 2026: every tread as built (model review M15 G2)
            out.append(rec)
    out += cover_parts(pf)
    return out


# 26 Oct 2026 (labelled outdoor spaces, wenart.levels.outdoor): an upper balcony's slab, the riser a drawn flight may
# keep, and the sizes of a space's cover (beams under the roof's open edges, a pergola's rafters, a glass roof's pane).
SPACE_SLAB_M = 0.20
DRAWN_RISER_MAX_M = 0.20
COVER_TOP_MATERIAL = "standing_seam"     # 28 Oct 2026: a light roof's covering (wenart.style.finishes)
COVER = {"beam_w": 0.12, "beam_h": 0.20, "rafter_w": 0.06, "rafter_h": 0.16, "rafter_pitch": 0.6, "glass_t": 0.03,
         "post_segments": 12}


# 30 Oct 2026 (lesson UL209, user on real06's front: "it is not elegant, columns seems cut in the middle handrails not
# making sense this whole area requires a huge rework"). A drawn column is one architectural element:
# - its shaft is smooth (``COLUMN["segments"]``: the 12-sided post read as an octagonal pipe) and runs as one piece
#   through the slabs it passes (``wenart.levels.columns``);
# - it stands on a slim base (``base_h`` high, ``base_over`` proud each side) and ends in a slim head under what it
#   carries (``head_h``, ``head_over``), so it reads as a made column, not a pipe cut to length;
# - nothing passes through it: a lower roof and its edge beams are cut around it (``roof_gap_m``), a guard stops
#   ``guard_gap_m`` short of it (``free_runs``) and stands ``guard_inset_m`` in from an upper slab's edge (a guard on
#   the edge line hung half over the void and ran into the columns standing on that line).
# Posts thinner than ``min_m`` (a light roof's timber or steel post) stay plain prisms with ``post_segments``.
COLUMN = {"min_m": 0.25, "segments": 48, "base_h": 0.06, "base_over": 0.03, "head_h": 0.05, "head_over": 0.025,
          "roof_gap_m": 0.02, "guard_gap_m": 0.03, "guard_inset_m": 0.05, "min_run_m": 0.15}
# 30 Oct 2026 (lesson UL214, wenart.levels.columns.design_columns): a slender round steel post stands on a square base
# plate (``plate_t`` thick, ``plate_over`` proud each side) and ends in a square cap plate under what it carries.
POST_DETAIL = {"plate_t": 0.015, "plate_over": 0.04, "cap_t": 0.012, "cap_over": 0.015}
# The crisp edge band of a raised outdoor floor (UL214, the user's choice D): a fascia ``depth`` deep from just over the
# floor down past the soffit, ``t`` proud of the slab's exposed edges (those with a guard: never along a wall), in the
# beams' finish; none where a lower roof meets the edge (``fascia_edges``) and stopping ``gap`` short of a column.
FASCIA = {"depth": 0.42, "t": 0.04, "over_floor": 0.02, "gap": 0.02, "roof_reach": 0.35, "roof_drop": 0.8}


def post_radius(q: dict) -> float:
    """The plan radius a post takes up (pure): half the size of a round one, half the diagonal of a box."""
    if q.get("shape") == "round":
        return float(q.get("size_m") or 0.15) / 2.0
    w, d = (q.get("size_xy") or [q.get("size_m") or 0.15] * 2)[:2]
    return math.hypot(float(w), float(d)) / 2.0


def _all_posts(pf: dict) -> list[dict]:
    return [q for q in list(pf.get("posts") or []) + list(pf.get("through_posts") or []) if q.get("center")]


def column_discs(pf: dict, z: Optional[float] = None) -> list[tuple[tuple[float, float], float]]:
    """``[(centre, radius)]`` of the posts and through-going columns of a platform (pure; lesson UL209): with ``z``
    only those standing at that height (their ``z0``-``z1`` holds it)."""
    out = []
    for q in _all_posts(pf):
        if z is not None and not (float(q.get("z0", -1e9)) - 1e-6 <= z <= float(q.get("z1", 1e9)) + 1e-6):
            continue
        out.append(((float(q["center"][0]), float(q["center"][1])), post_radius(q)))
    return out


def free_runs(p, q, discs: Sequence, gap: float) -> list[tuple[tuple, tuple, bool, bool]]:
    """The stretches of the segment ``p``-``q`` clear of the discs (pure; lesson UL209): ``[(a, b, a_at_column,
    b_at_column)]``, each at least ``COLUMN["min_run_m"]`` long; a disc blocks the line within its radius + ``gap``."""
    length = G.distance(p, q)
    if length < 1e-9:
        return []
    ux, uy = (q[0] - p[0]) / length, (q[1] - p[1]) / length
    cuts = []
    for c, r in discs:
        rr = float(r) + gap
        t = (c[0] - p[0]) * ux + (c[1] - p[1]) * uy
        d = abs((c[0] - p[0]) * uy - (c[1] - p[1]) * ux)
        if d >= rr:
            continue
        h = math.sqrt(rr * rr - d * d)
        if t + h <= 0.0 or t - h >= length:
            continue
        cuts.append((max(0.0, t - h), min(length, t + h)))
    out, s, s_col = [], 0.0, False
    for s0, s1 in sorted(cuts):
        if s0 - s >= COLUMN["min_run_m"]:
            out.append(((p[0] + ux * s, p[1] + uy * s), (p[0] + ux * s0, p[1] + uy * s0), s_col, True))
        if s1 > s:
            s, s_col = s1, True
    if length - s >= COLUMN["min_run_m"]:
        out.append(((p[0] + ux * s, p[1] + uy * s), tuple(q), s_col, False))
    return out


def column_parts(q: dict) -> list[tuple[list, list]]:
    """The meshes of one post (pure): a column (``COLUMN["min_m"]`` or more across) is a smooth shaft on a slim base
    under a slim head; a thinner post a plain prism (round: ``COVER["post_segments"]`` sides, else a box)."""
    z0, z1 = float(q["z0"]), float(q["z1"])
    c = (float(q["center"][0]), float(q["center"][1]))
    size = float(q.get("size_m") or 0.15)
    rot = float(q.get("rotation_deg") or 0.0)
    w, d = [float(v) for v in (q.get("size_xy") or [size, size])[:2]]
    if size < COLUMN["min_m"] - 1e-9:
        if q.get("shape") == "round":
            return [_cylinder(c, size / 2.0, z0, z1, COVER["post_segments"])]
        return [geom2d.box((c[0], c[1], (z0 + z1) / 2.0), (w, d, z1 - z0), rot)]
    bh, bo, hh, ho = COLUMN["base_h"], COLUMN["base_over"], COLUMN["head_h"], COLUMN["head_over"]
    if z1 - z0 < bh + hh + 0.3:
        bh = hh = 0.0
    if q.get("shape") == "round":
        r = size / 2.0
        out = [_cylinder(c, r, z0 + bh, z1 - hh, COLUMN["segments"])]
        if bh:
            out.append(_cylinder(c, r + bo, z0, z0 + bh, COLUMN["segments"]))
        if hh:
            out.append(_cylinder(c, r + ho, z1 - hh, z1, COLUMN["segments"]))
        return out
    out = [geom2d.box((c[0], c[1], (z0 + bh + z1 - hh) / 2.0), (w, d, z1 - hh - z0 - bh), rot)]
    if bh:
        out.append(geom2d.box((c[0], c[1], z0 + bh / 2.0), (w + 2 * bo, d + 2 * bo, bh), rot))
    if hh:
        out.append(geom2d.box((c[0], c[1], z1 - hh / 2.0), (w + 2 * ho, d + 2 * ho, hh), rot))
    return out


def steel_post_parts(q: dict) -> list[tuple[list, list]]:
    """The meshes of a slender round steel post ``wenart.levels.columns.design_columns`` made (pure; lesson UL214): its
    shaft between a square base plate and a square cap plate (``POST_DETAIL``)."""
    z0, z1 = float(q["z0"]), float(q["z1"])
    if z1 - z0 < 0.3:
        return []
    s = float(q.get("size_m") or 0.15)
    c = (float(q["center"][0]), float(q["center"][1]))
    rot = float(q.get("rotation_deg") or 0.0)
    pd = POST_DETAIL
    pt, ct = pd["plate_t"], pd["cap_t"]
    return [_cylinder(c, s / 2.0, z0 + pt, z1 - ct, COLUMN["segments"]),
            geom2d.box((c[0], c[1], z0 + pt / 2.0), (s + 2 * pd["plate_over"], s + 2 * pd["plate_over"], pt), rot),
            geom2d.box((c[0], c[1], z1 - ct / 2.0), (s + 2 * pd["cap_over"], s + 2 * pd["cap_over"], ct), rot)]


def fascia_edges(pf: dict, others: Sequence[dict]) -> list[int]:
    """The edges of a raised outdoor floor that take the crisp edge band (pure; lesson UL214): its exposed edges (those
    with a guard, ``railing_edges``: never along a wall), less those a lower space's roof meets (``others``: a roof
    within ``FASCIA["roof_reach"]`` outside the edge whose top stands within ``FASCIA["roof_drop"]`` under the
    floor)."""
    poly = geom2d.ccw(pf.get("polygon") or [])
    z = float(pf.get("z") or 0.0)
    out = []
    for i in pf.get("railing_edges") or []:
        if not 0 <= i < len(poly):
            continue
        a, b = poly[i], poly[(i + 1) % len(poly)]
        length = G.distance(a, b)
        if length < 0.2:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        ox, oy = uy, -ux                                       # outward of a counter-clockwise edge
        r = FASCIA["roof_reach"]
        probes = [(a[0] + ux * length * t + ox * r, a[1] + uy * length * t + oy * r) for t in (0.25, 0.5, 0.75)]
        met = False
        for o in others:
            roof = o.get("roof") if isinstance(o.get("roof"), dict) else None
            if o is pf or roof is None or len(roof.get("polygon") or []) < 3:
                continue
            rp = geom2d.ccw(roof["polygon"])
            for p in probes:
                if G.point_in_polygon(p, rp) and 0.0 <= z - roof_z(roof, p) <= FASCIA["roof_drop"]:
                    met = True
                    break
            if met:
                break
        if not met:
            out.append(i)
    return out


def fascia_parts(pf: dict) -> list[tuple[list, list]]:
    """The crisp edge band of a raised outdoor floor (pure; lesson UL214): along ``pf["fascia_edges"]``, ``FASCIA["t"]``
    proud of the edge, from ``over_floor`` over the floor down ``depth``, each run stopping ``gap`` short of a post or
    column on its line; a run reaches ``t`` past its end into the next band's outer corner (convex) to close it, and
    ends flush where the next edge has no band (a wall, a lower roof)."""
    poly = geom2d.ccw(pf.get("polygon") or [])
    z = float(pf.get("z") or 0.0)
    t, depth = FASCIA["t"], FASCIA["depth"]
    top = z + FASCIA["over_floor"]
    discs = column_discs(pf, z - SPACE_SLAB_M / 2.0)
    edges = set(pf.get("fascia_edges") or [])
    out = []
    for i in sorted(edges):
        if not 0 <= i < len(poly):
            continue
        a, b = poly[i], poly[(i + 1) % len(poly)]
        length = G.distance(a, b)
        if length < 0.2:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        ox, oy = uy, -ux
        c = poly[(i + 2) % len(poly)]
        turn = ux * (c[1] - b[1]) - uy * (c[0] - b[0])            # > 0: a convex corner of the ccw outline
        reach = t if (i + 1) % len(poly) in edges and turn > 1e-9 else 0.0
        line = ((a[0] + ox * t / 2.0, a[1] + oy * t / 2.0),
                (b[0] + ux * reach + ox * t / 2.0, b[1] + uy * reach + oy * t / 2.0))
        for p, q, _ca, _cb in (free_runs(line[0], line[1], discs, FASCIA["gap"]) if discs
                               else [(line[0], line[1], False, False)]):
            run = G.distance(p, q)
            if run < 0.05:
                continue
            out.append(geom2d.box((G.segment_midpoint(p, q)[0], G.segment_midpoint(p, q)[1], top - depth / 2.0),
                                  (run, t, depth), G.segment_angle_deg(p, q)))
    return out


def _line_meet(p, d, q, e) -> Optional[tuple[float, float]]:
    """Where the line through ``p`` along ``d`` meets the one through ``q`` along ``e`` (None when parallel)."""
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + d[0] * t, p[1] + d[1] * t)


def guard_lines(poly: Sequence, edges: Sequence[int], inset: float) -> list[tuple[tuple, tuple]]:
    """The lines a slab's guard stands on (pure; lesson UL209): the railing ``edges`` of the counter-clockwise
    ``poly``, consecutive collinear pieces as one run (``subdivide_edges`` cut them), each moved ``inset`` in from the
    edge; a run's end meets the next railing edge's inset line at a corner, and the next edge's own line where that
    edge is not guarded (a wall: the guard runs up to it)."""
    n = len(poly)
    es = sorted({int(i) % n for i in edges}) if n >= 3 else []
    if not es:
        return []

    def unit(i):
        a, b = poly[i], poly[(i + 1) % n]
        ln = G.distance(a, b)
        return ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln) if ln > 1e-9 else None

    def collinear(i, j):
        u, v = unit(i), unit(j)
        return u is not None and v is not None and abs(u[0] * v[1] - u[1] * v[0]) < 1e-6 and u[0] * v[0] + u[1] * v[1] > 0

    chains, seen = [], set()
    for i in es:
        if i in seen:
            continue
        s = i
        while (s - 1) % n in es and collinear((s - 1) % n, s) and (s - 1) % n not in seen and (s - 1) % n != i:
            s = (s - 1) % n
        e, chain = s, [s]
        while (e + 1) % n in es and collinear(e, (e + 1) % n) and (e + 1) % n != s:
            e = (e + 1) % n
            chain.append(e)
        seen.update(chain)
        chains.append((s, e))
    out = []
    for s, e in chains:
        u = unit(s)
        if u is None:
            continue
        inn = (-u[1], u[0])                                   # counter-clockwise: the inside is on the left
        a = (poly[s][0] + inn[0] * inset, poly[s][1] + inn[1] * inset)
        b = (poly[(e + 1) % n][0] + inn[0] * inset, poly[(e + 1) % n][1] + inn[1] * inset)
        for end, k, vert in (("a", (s - 1) % n, poly[s]), ("b", (e + 1) % n, poly[(e + 1) % n])):
            v = unit(k)
            if v is None or collinear(k, s):
                continue
            off = inset if k in es else 0.0
            vin = (-v[1], v[0])
            hit = _line_meet(a, u, (vert[0] + vin[0] * off, vert[1] + vin[1] * off), v)
            if hit is not None and G.distance(hit, (vert[0] + inn[0] * inset, vert[1] + inn[1] * inset)) <= 3 * inset + 1e-6:
                if end == "a":
                    a = hit
                else:
                    b = hit
        if G.distance(a, b) >= COLUMN["min_run_m"]:
            out.append((a, b))
    return out


def roof_around_columns(poly: Sequence, discs: Sequence) -> tuple[list, list]:
    """``(outer, holes)`` of a lower roof's outline with the columns that rise through it cut out (pure; lesson
    UL209): a disc inside the outline is a hole, one on its edge a notch; ``(poly, [])`` when none touches it."""
    if not discs:
        return list(poly), []
    from shapely.geometry import Point, Polygon

    shape = Polygon(poly)
    cut = shape
    for c, r in discs:
        disc = Point(c).buffer(float(r) + COLUMN["roof_gap_m"], 24)
        if disc.intersects(shape):
            cut = cut.difference(disc)
    if cut.equals(shape) or cut.is_empty:
        return list(poly), []
    if cut.geom_type != "Polygon":
        cut = max(cut.geoms, key=lambda g: g.area)
    outer = [(float(x), float(y)) for x, y in list(cut.exterior.coords)[:-1]]
    holes = [[(float(x), float(y)) for x, y in list(h.coords)[:-1]] for h in cut.interiors]
    return outer, holes


def roof_z(roof: dict, p: Sequence[float]) -> float:
    """The top of a space's roof at plan point ``p`` (pure): ``top_z`` at the plane's origin, falling ``fall`` per
    metre along its ``dir``."""
    top = float(roof["top_z"])
    pl = roof.get("plane") or {}
    if not pl:
        return top
    o, d = pl["origin"], pl["dir"]
    return top - float(roof.get("fall") or 0.0) * max(0.0, (p[0] - o[0]) * d[0] + (p[1] - o[1]) * d[1])


def _clip_convex(p0, p1, poly) -> Optional[tuple]:
    """The part of segment p0-p1 inside the convex polygon ``poly`` (counter-clockwise), or None (Cyrus-Beck)."""
    t0, t1 = 0.0, 1.0
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        nx, ny = b[1] - a[1], -(b[0] - a[0])                  # outward normal of a counter-clockwise edge
        num = (p0[0] - a[0]) * nx + (p0[1] - a[1]) * ny
        den = dx * nx + dy * ny
        if abs(den) < 1e-12:
            if num > 0:
                return None
            continue
        t = -num / den
        if den > 0:
            t1 = min(t1, t)
        else:
            t0 = max(t0, t)
        if t0 > t1:
            return None
    return (p0[0] + dx * t0, p0[1] + dy * t0), (p0[0] + dx * t1, p0[1] + dy * t1)


def cover_top_look(roof: dict, looks: dict) -> dict:
    """The look of a space's roof slab (pure): a lower roof the roof plan draws is covered like the house roof (its
    tiles; 28 Oct 2026); every other cover is a metal standing-seam canopy in the window frames' colour.

    28 Oct 2026 (user on real06's veranda: "this roof of veranda needs to make sense"): the light roof took the facade's
    look, and on a wood-clad house its top read as a deck in the air; a roof is covered with a roofing, never with a
    wall cladding or a floor (``exterior_checks.floor_texture``)."""
    if roof.get("covering") == "roof" and looks.get("roof"):
        return looks["roof"]
    colour = (looks.get("window_frame") or {}).get("colour") or "dark grey"
    return {"material": COVER_TOP_MATERIAL, "colour": colour, "source": "build", "assumed": True,
            "reason": f"the cover of an outdoor space: a {COVER_TOP_MATERIAL.replace('_', ' ')} canopy in the window "
                      f"frames' colour ({colour}), the soffit in wood boards"}


def cover_parts(pf: dict) -> list[dict]:
    """The cover of a labelled outdoor space (pure; 26 Oct 2026): ``roof`` (a light roof: a slab ``thickness`` thick
    whose top follows ``roof_z``; a glass roof: a ``glass_t`` pane, its faces in slot 1), ``beams`` (under the roof's
    ``open_edges``; a pergola's edge beams and its rafters every ``rafter_pitch`` along the fall) and ``posts`` (a
    drawn column in its drawn shape (``outdoor.column_look``: a cylinder for a round symbol, else a box of its drawn
    footprint and rotation), an inferred post in its space's post look, from ``z0`` to ``z1``). ``[]`` for a
    platform without ``roof`` or ``posts``."""
    out = []
    roof = pf.get("roof") if isinstance(pf.get("roof"), dict) else None
    beams = []
    if roof and len(roof.get("polygon") or []) >= 3:
        poly = geom2d.ccw(roof["polygon"])
        kind = roof.get("kind") or "light_roof"
        t = float(roof.get("thickness") or 0.18)
        # 30 Oct 2026 (UL209): the columns that rise through the roof (their top over its underside) cut it
        through = [(c, r) for c, r, q in ((d[0], d[1], q) for d, q in zip(column_discs(pf), _all_posts(pf)))
                   if float(q.get("z1") or 0.0) > roof_z(roof, c) - t + 0.05]
        # round S7: a roof surface over a floor slab of the storey below builds no slab of its own (the exposed roof does)
        if kind in ("light_roof", "glass_roof", "pitched") and roof.get("own_slab") is not False:   # 28 Oct 2026: a drawn lower roof, sloped
            tt = COVER["glass_t"] if kind == "glass_roof" else t
            outer, holes = roof_around_columns(poly, through)
            v, f = slab_with_holes(outer, holes, 0.0, -tt)
            v = [(x, y, zz + roof_z(roof, (x, y))) for x, y, zz in v]
            rec = {"part": "roof", "verts": v, "faces": f}
            if kind == "glass_roof":
                rec["slots"] = [1] * len(f)
            out.append(rec)
        under = 0.0 if kind == "pergola" else (COVER["glass_t"] if kind == "glass_roof" else t)
        bw, bh = COVER["beam_w"], COVER["beam_h"]
        for a0, b0 in roof.get("open_edges") or []:
            if G.distance(a0, b0) < 0.2:
                continue
            ux, uy = (b0[0] - a0[0]) / G.distance(a0, b0), (b0[1] - a0[1]) / G.distance(a0, b0)
            nx, ny = -uy, ux                                  # inward of a counter-clockwise edge
            line = ((a0[0] + nx * bw / 2.0, a0[1] + ny * bw / 2.0), (b0[0] + nx * bw / 2.0, b0[1] + ny * bw / 2.0))
            # 30 Oct 2026 (UL209): an edge beam stops at a column that rises through the roof (its end on the column)
            for a, b, _ca, _cb in free_runs(line[0], line[1], through, COLUMN["roof_gap_m"]) if through else \
                    [(line[0], line[1], False, False)]:
                length = G.distance(a, b)
                if length < 0.2:
                    continue
                za, zb = roof_z(roof, a) - under, roof_z(roof, b) - under
                beams.append(sloped_box(G.segment_midpoint(a, b), length, bw, G.segment_angle_deg(a, b),
                                        za - bh, za, zb, zb - bh))
        if kind == "pergola":
            d = (roof.get("plane") or {}).get("dir") or [0.0, -1.0]
            u = (-d[1], d[0])
            proj = [p[0] * u[0] + p[1] * u[1] for p in poly]
            along = [p[0] * d[0] + p[1] * d[1] for p in poly]
            s = min(proj) + COVER["rafter_pitch"] / 2.0
            pieces = [geom2d.ccw(q) for q in geom2d.convex_pieces(poly)] or [poly]
            while s < max(proj):
                p0 = (u[0] * s + d[0] * (min(along) - 1.0), u[1] * s + d[1] * (min(along) - 1.0))
                p1 = (u[0] * s + d[0] * (max(along) + 1.0), u[1] * s + d[1] * (max(along) + 1.0))
                for piece in pieces:
                    seg = _clip_convex(p0, p1, piece)
                    if seg is None or G.distance(*seg) < 0.1:
                        continue
                    q0, q1 = seg
                    rw, rh = COVER["rafter_w"], COVER["rafter_h"]
                    beams.append(sloped_box(G.segment_midpoint(q0, q1), G.distance(q0, q1), rw,
                                            G.segment_angle_deg(q0, q1), roof_z(roof, q0) - rh, roof_z(roof, q0),
                                            roof_z(roof, q1), roof_z(roof, q1) - rh))
                s += COVER["rafter_pitch"]
    if beams:
        v, f = geom2d.merge(beams)
        out.append({"part": "beams", "verts": v, "faces": f})
    # round S7: a roof surface with nothing under it has its own slab and a parapet on its free edges (``roof["parapet"]``)
    para = roof.get("parapet") if roof and isinstance(roof.get("parapet"), dict) else None
    if para and roof.get("own_slab") is not False:
        ph, pt = float(para["height_m"]), float(para["thickness_m"])
        top = float(roof.get("top_z") or 0.0)
        pieces = []
        for a0, b0 in para.get("edges") or []:
            ln = G.distance(a0, b0)
            if ln < 0.2:
                continue
            ux, uy = (b0[0] - a0[0]) / ln, (b0[1] - a0[1]) / ln
            nx, ny = -uy, ux                                  # inward of a counter-clockwise edge
            a1 = (a0[0] + nx * pt / 2.0, a0[1] + ny * pt / 2.0)
            b1 = (b0[0] + nx * pt / 2.0, b0[1] + ny * pt / 2.0)
            pieces.append(sloped_box(G.segment_midpoint(a1, b1), ln, pt, G.segment_angle_deg(a1, b1), top, top + ph, top + ph))
        if pieces:
            v, f = geom2d.merge(pieces)
            out.append({"part": "parapet", "verts": v, "faces": f})
    posts = []
    for q in pf.get("posts") or []:
        z0, z1 = float(q["z0"]), float(q["z1"])
        if z1 - z0 < 0.3:
            continue
        # 27 Oct 2026: the drawn shape (outdoor.column_look); 30 Oct 2026 (UL209): a column a smooth shaft on a base;
        # (UL214): a slender round steel post on its plates (levels.columns.design_columns)
        posts += steel_post_parts(q) if q.get("finish") == "steel" else column_parts(q)
    if posts:
        v, f = geom2d.merge(posts)
        out.append({"part": "posts", "verts": v, "faces": f})
    return out


def backdrop_faces(inner: Sequence[Sequence[float]], terrain: dict, outer_reach: float = 1800.0,
                   rise: float = 25.0) -> tuple[list, list]:
    """The rising ground ring beyond ``inner`` (the rectangle where the ground or its skirt ends; pure, Milestone 13
    T6): its inner edge at the ground's level there, its outer edge ``outer_reach`` further out and ``rise`` higher,
    so a soft hill line stands at the horizon within the cameras' clip distance (a flat ground to 1000 m still left
    a black band between its edge and the sky's horizon). Quads face up."""
    x0, y0 = min(p[0] for p in inner), min(p[1] for p in inner)
    x1, y1 = max(p[0] for p in inner), max(p[1] for p in inner)
    X0, Y0, X1, Y1 = x0 - outer_reach, y0 - outer_reach, x1 + outer_reach, y1 + outer_reach
    verts: list = []
    faces: list = []

    def v(x: float, y: float, dz: float) -> int:
        verts.append((x, y, ground_z(terrain, x, y) + dz))
        return len(verts) - 1

    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    outers = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    for k in range(4):
        a, b = corners[k], corners[(k + 1) % 4]
        oa, ob = outers[k], outers[(k + 1) % 4]
        ia, ib = v(*a, 0.0), v(*b, 0.0)
        ja, jb = v(*oa, rise), v(*ob, rise)
        quad = (ia, ja, jb, ib)
        area = sum(verts[quad[i]][0] * verts[quad[(i + 1) % 4]][1] - verts[quad[(i + 1) % 4]][0] * verts[quad[i]][1]
                   for i in range(4))
        faces.append(quad if area > 0 else tuple(reversed(quad)))
    return verts, faces


# 2 Nov 2026 (house-score item 5; the judge on real04's balcony view: "the background beyond the balcony is a flat grey
# void with lollipop trees"): density 0.0009 -> 0.0003 (optical depth over the reach about 1 -> 0.36): the horizon keeps
# a light aerial perspective instead of a white-grey band
# 14 Dec 2026 (looks round L5: "trees to infinity with no aerial perspective, a hard green horizon line"): the density
# follows a NAMED transmittance over the reach (``AERIAL["reach_transmittance"]``: 0.55 = a far tree keeps 55 % of its
# contrast, optical depth 0.6) instead of a bare number: 0.0003 (T 0.70) left the far ground and the far trees as crisp
# as the near ones; 0.0009 (T 0.34) gave the white-grey band of 2 Nov under a grey sky. With the clear sky of round L5
# (a pale blue horizon) the middle value reads as depth, not as a band.
AERIAL = {
    "reach_transmittance": 0.55,    # the share of a far object's light that crosses the whole haze reach (density = -ln T / reach)
    "far_camera_factor": 6.0,       # the far ring starts at least this x the farthest exterior camera distance (clear_m) ...
    "far_max_reach_share": 0.9,     # ... and at most this share of the haze reach (beyond it the haze is as thick as it gets)
    "far_min_angle_deg": 1.4,       # a far tree is at least this tall seen from the building's centre (it breaks the horizon line)
    "far_height_spread": 1.6,       # the far ring's tallest trees are this x its shortest (never under the old 12-20 m, never over far_max_tree_m)
    "far_max_tree_m": 30.0,         # no context tree is taller than this (the tallest size class of the species: CLAUDE.md, tree height follows the size class); where the angle floor would need more, the line comes nearer
    "far_rows": 2,                  # rows of the far ring (a broken line two trees deep, never a single picket row)
    "far_row_m": 45.0,              # distance between its rows
    "far_pitch_m": 24.0,            # distance between two trees of a group
    "far_cluster": (4, 9),          # trees per group
    "far_gap": (3, 7),              # empty places between two groups (open fields keep the sky in view)
    "edge_margin_m": 60.0,          # the ground (flat: HORIZON_M or more) extends this far beyond the far ring's outer row
    "max_reach_m": 1500.0,          # the ground's reach never exceeds this (a larger ground leaves the backdrop ring too little room: see backdrop_reach_m)
    "clip_end_m": 3000.0,           # the exterior cameras' clip end (exterior.CLIP_END; a test pins the two)
    "clip_margin_m": 100.0,         # the backdrop's outer rim stands at least this far inside the clip end, along a view's axis, seen from a camera on the far side (along the diagonals of the square rim it stands further out, as before)
    "backdrop_reach_m": 1800.0,     # the rising backdrop ring is this wide beyond the ground (the most; backdrop_reach_m shrinks it where the clip end needs)
    "backdrop_min_m": 600.0,        # ... and never narrower than this
    "camera_allowance_m": 100.0,    # how far from the building's centre an exterior camera stands, where the context says nothing
}


def haze_density(transmittance: float, reach_m: float) -> float:
    """The Volume Scatter density that leaves ``transmittance`` of the light across ``reach_m`` (pure; Beer-Lambert:
    ``T = exp(-density x reach)``)."""
    t = min(max(float(transmittance), 0.01), 0.999)
    return -math.log(t) / max(1.0, float(reach_m))


HAZE = {"reach_m": 1200.0, "below_m": 50.0, "above_m": 250.0, "hole_above_m": 80.0, "hole_below_m": 5.0,
        "density": haze_density(AERIAL["reach_transmittance"], 1200.0), "anisotropy": 0.3, "colour": (0.78, 0.84, 0.92)}
# Fix round part 3 (17 Oct 2026): the haze object's reserved pass index (Blender's ``Object.pass_index`` maximum; the
# build's indices count up from 1), recorded in its manifest entry. Cycles writes the haze shell into the depth and
# index passes on a random half of the rays that cross it (bpy 5.2.2: real02's terrace and ext_2 at 16 and 128 spp),
# so ``render.sky_mask`` reads a hit with this index and no normal behind it as sky; the render keeps the index out of
# its helper maps and its pass index table (the haze is no object in view).
HAZE_PASS_INDEX = 32767
# Looks round L1 (review pass 2): the terrain objects' reserved pass index (ground, skirt, backdrop; the render reserves it
# too for a scene built before). Trees, hedges, cars and plot walls keep index 0, so the metering finds a lawn bank by this
# index and not by "no index"; like the haze's it stays out of the render's helper maps and tables.
TERRAIN_PASS_INDEX = 32766
# Looks round L5 (review pass 1, item 9): the index the metering pre-render gives the own building's walls (``BUILDING_METER_KINDS``)
# for the length of that pre-render only (``render.meter_camera`` sets and restores it), so the sunlit-wall quantile reads the own
# facade and never a fence, a plot wall or a neighbouring house (which keep index 0). It is never in a saved map or table.
BUILDING_METER_INDEX = 32765
BUILDING_METER_KINDS = ("wall", "facade", "facade_detail")


def check_running_pass_indices(pass_indices: dict) -> None:
    """Looks round L1 (review pass 3): the build's running pass indices (1, 2, 3 ... one per window, door, opening, proxy) must stay
    under ``TERRAIN_PASS_INDEX`` (and so under ``HAZE_PASS_INDEX``): a running index that reached a reserved one would be read as
    the terrain (a lawn bank) or the haze. Raises ``ValueError`` naming the first offender."""
    for key, value in pass_indices.items():
        if int(value) >= BUILDING_METER_INDEX:
            raise ValueError(f"pass index {int(value)} of {key} reaches the reserved metering index {BUILDING_METER_INDEX} "
                             f"(terrain {TERRAIN_PASS_INDEX}, haze {HAZE_PASS_INDEX}): the build's running indices must stay below it")


def haze_box(near: Sequence[Sequence[float]], z_range: tuple[float, float], cfg: Optional[dict] = None
             ) -> tuple[list, list]:
    """A closed hollow box (pure; Milestone 13 T6): the haze volume around the site, an outer box ``reach_m`` beyond
    the near ground rectangle and an inner hole over the near rectangle itself (the building, its plot and the
    cameras stand in clear air; the far ground, the backdrop and the horizon are seen through the haze). The outer
    shell faces out, the inner shell faces in (Cycles treats the space between them as the volume); a World
    volume would switch the sun and the sky off (the 5.2 manual)."""
    c = dict(HAZE, **(cfg or {}))
    x0, y0 = min(p[0] for p in near), min(p[1] for p in near)
    x1, y1 = max(p[0] for p in near), max(p[1] for p in near)
    zb, zt = float(z_range[0]), float(z_range[1])
    outer = geom2d.box(((x0 + x1) / 2.0, (y0 + y1) / 2.0, (zb - c["below_m"] + zt + c["above_m"]) / 2.0),
                       (x1 - x0 + 2 * c["reach_m"], y1 - y0 + 2 * c["reach_m"], zt + c["above_m"] - zb + c["below_m"]))
    inner = geom2d.box(((x0 + x1) / 2.0, (y0 + y1) / 2.0, (zb - c["hole_below_m"] + zt + c["hole_above_m"]) / 2.0),
                       (x1 - x0, y1 - y0, zt + c["hole_above_m"] - zb + c["hole_below_m"]))
    iv, if_ = inner
    return geom2d.merge([outer, (iv, [list(reversed(f)) for f in if_])])


# 26 Oct 2026 (real06; the judge in every real06 run: "the view out the window is a flat grey void"; the GPU test's
# median pane saturation 0.063 < 0.065). The windows looked over the lawn and the hedge onto nothing: a flat ground to
# 1000 m, the backdrop ring and the sky. The site now has a distant context at the horizon, a rule for every project
# with ``site: full`` (the ``sky`` lever, with the backdrop and the haze): two rings of tree groups around the
# building, ``near`` (groups of 8-14 m trees with open fields between them, starting ``gap_m`` beyond the near ground,
# the haze's clear-air hole, and never nearer than ``camera_factor`` x the buildings' radius + ``camera_margin_m`` from
# their centre: the farthest exterior cameras, the aerial at 1.5 / tan 20 deg = 4.12 radii and the site view of the
# copies at about 4.3, stand inside it) and
# ``far`` (a broken tree line of 12-20 m trees from ``from_m``: the horizon's own line). Each tree is a trunk and a
# lumpy crown of the climate's species shapes (``CONTEXT_SPECIES``, the crown shapes of ``vegetation.SPECIES``),
# deterministic by ``seed``; ``build_site`` makes them one mesh object with a leaf-textured material per species
# (``vegetation.context_material``) that casts no shadow and is not seen by diffuse rays, so the room light, the
# exposure and the white point stay as they are; the camera, the view through a pane and the reflections see it.
# The open fields between the groups keep the horizon and the sky in every exterior view (CLAUDE.md).
HORIZON_CONTEXT = {
    "gap_m": 10.0, "camera_factor": 4.5, "camera_margin_m": 10.0, "roof_allowance_m": 3.0,
    "rings": ({"name": "near", "rows": 2, "row_m": 14.0, "pitch_m": 8.0, "cluster": (2, 4), "gap": (4, 8),
               "height_m": (8.0, 14.0), "jitter_m": 3.0},
              {"name": "far", "from_m": 350.0, "rows": 1, "row_m": 60.0, "pitch_m": 16.0, "cluster": (3, 8),
               "gap": (3, 7), "height_m": (12.0, 20.0), "jitter_m": 8.0}),
    "sink_m": 0.3, "seed": 2610, "segments": 10, "crown_rings": 6, "lump": 0.16, "trunk_sides": 6,
    "max_trees": 1200,
    # 27 Oct 2026 (pod run 224516: the judge called the context "crude low-poly lollipop trees" in 20 of 28 views; a
    # crown was one 60-face ball on a thin stick): a crown is a cluster of foliage masses (``crown_cluster``), each a
    # lumpy blob, on a tapered trunk that reaches into the crown
    "blobs": {"round": 6, "spreading": 7, "umbrella": 7, "conical": 5, "columnar": 4, "shrub": 5, "palm": 4,
              "hedge": 5},
    "blob_segments": 11, "blob_rings": 7, "blob_lump": 0.24, "blob_radius": (0.42, 0.62), "trunk_taper": 0.55,
}
# The context species per climate (weights) and the crown shapes: width over height, the crown's share of the height.
CONTEXT_SPECIES = {"mediterranean": (("stone_pine", 0.35), ("olive", 0.25), ("cypress", 0.2), ("plane", 0.2)),
                   "temperate": (("oak", 0.3), ("maple", 0.3), ("conifer", 0.2), ("birch", 0.2))}
CONTEXT_SHAPES = {"round": (0.75, 0.65), "spreading": (0.9, 0.6), "columnar": (0.22, 0.85), "conical": (0.45, 0.8),
                  "umbrella": (0.9, 0.35), "shrub": (1.0, 0.9), "palm": (0.5, 0.3), "hedge": (1.0, 0.9)}
# 27 Oct 2026 (pod run 130756: the judge named "lollipop trees on a flat green plane" in 58 findings, nearly every
# view; the blob crowns of ``context_parts`` read as a game asset however many masses they get): the context trees are
# instances of the photoscanned Poly Haven trees (CC0) the site already downloads for the trees near the cameras.
# Each tree takes its species' own scan (``vegetation.SPECIES`` source.polyhaven), else the scan of its crown shape
# (``standin``: an inferred look, named in the manifest); a tree without one (a palm, or no scan on the volume) stays a
# blob crown in ``context_trees``. The instance is scaled to the tree's height, its width to the tree's width within
# ``xy_ratio`` of the uniform scale (a narrow fir for a cypress), turned by its seed. Instances share one mesh per
# scan, so the rings cost one import each. The scans cast their shadows (a crown shades itself: without it a scan
# reads flat) but are hidden from diffuse and volume rays (``hidden_rays``: the room light, the exposure and the
# white point stay as they are); their shadows fall on the ground far beyond the near ground. ``WENART_CONTEXT_SCANS``
# off (or ``scans=False``) keeps the blob crowns.
CONTEXT_SCANS = {
    "on": True,
    "standin": {"round": "island_tree_02", "spreading": "jacaranda_tree", "umbrella": "jacaranda_tree",
                "conical": "fir_sapling_medium", "columnar": "fir_sapling_medium", "shrub": "searsia_lucida"},
    # 2 Nov 2026 (item 5: the stretched scans read as lollipops: island_tree_02, 3.4 m tall and 4.2 m wide, made 4-14 m
    # trees x2.3-4.1 tall at 0.61 of its width): a scan keeps its own proportions within 0.85-1.2, more scans in use
    "xy_ratio": (0.85, 1.2), "max_models": 6, "sink_m": 0.05,
    "hidden_rays": ("visible_diffuse", "visible_volume_scatter"),
}
CONTEXT_SCANS_ENV = "WENART_CONTEXT_SCANS"


def context_scan_asset(species: str, shape: str, available) -> tuple[Optional[str], bool]:
    """The scan of one context tree (pure): ``(asset id, stand_in)``: the species' own Poly Haven scan when
    ``available`` holds it, else its crown shape's stand-in (``CONTEXT_SCANS["standin"]``) when available, else
    ``(None, False)`` (a blob crown)."""
    from wenart.blender import vegetation as VG          # stdlib-only at import

    own = (VG.species_record(species).get("source") or {}).get("polyhaven")
    if own and own in available:
        return own, False
    alt = CONTEXT_SCANS["standin"].get(shape)
    if alt and alt in available:
        return alt, True
    return None, False


def context_scan_plan(ctx: dict, models: dict, cfg: Optional[dict] = None) -> dict:
    """Which context trees are scan instances (pure; 27 Oct 2026, the comment above): ``{"scans": [{"tree" (index in
    ``ctx["trees"]``), "asset", "stand_in", "position" (x, y, z: its ground point less ``sink_m``), "scale" (x, y, z),
    "yaw"}], "blobs": [indices], "assets": {id: count}, "stand_ins": {species: id}}``. ``models``: asset id ->
    ``{"height_m", "width_m"}`` of the scans at hand (measured on import); at most ``max_models`` of them are used, the
    most needed first (the other trees fall back to the next scan of their shape or a blob crown)."""
    c = dict(CONTEXT_SCANS, **(cfg or {}))
    trees = ctx.get("trees") or []
    want: dict = {}
    for t in trees:
        aid, _alt = context_scan_asset(t["species"], t["shape"], models)
        if aid:
            want[aid] = want.get(aid, 0) + 1
    keep = {a for a, _n in sorted(want.items(), key=lambda kv: (-kv[1], kv[0]))[:int(c["max_models"])]}
    lo, hi = c["xy_ratio"]
    out = {"scans": [], "blobs": [], "assets": {}, "stand_ins": {}}
    import random

    for i, t in enumerate(trees):
        aid, alt = context_scan_asset(t["species"], t["shape"], {a: models[a] for a in keep})
        m = models.get(aid) if aid else None
        if not m or float(m.get("height_m") or 0) <= 0 or float(m.get("width_m") or 0) <= 0:
            out["blobs"].append(i)
            continue
        sz = float(t["height"]) / float(m["height_m"])
        sxy = min(max(float(t["width"]) / float(m["width_m"]), lo * sz), hi * sz)
        out["scans"].append({"tree": i, "asset": aid, "stand_in": alt,
                             "position": [float(t["center"][0]), float(t["center"][1]),
                                          round(float(t["z"]) - float(c["sink_m"]), 4)],
                             "scale": [round(sxy, 4), round(sxy, 4), round(sz, 4)],
                             "yaw": round(random.Random(int(t.get("seed") or i)).uniform(0.0, 2.0 * math.pi), 4)})
        out["assets"][aid] = out["assets"].get(aid, 0) + 1
        if alt:
            out["stand_ins"][t["species"]] = aid
    return out


def context_scans_on(scans: Optional[bool] = None) -> bool:
    """Whether the context trees are scan instances: ``scans`` when given, else ``CONTEXT_SCANS["on"]`` unless
    ``WENART_CONTEXT_SCANS`` says off."""
    import os

    if scans is not None:
        return bool(scans)
    env = str(os.environ.get(CONTEXT_SCANS_ENV) or "").strip().lower()
    return bool(CONTEXT_SCANS["on"]) and env not in ("off", "0", "no", "false")


def building_height(levels: Sequence[dict], default_z: float = 0.0,
                    roof_allowance: float = HORIZON_CONTEXT["roof_allowance_m"]) -> float:
    """The building's height over ``default_z`` for the context's camera radius (pure): the top of its highest level
    (elevation + ceiling height) plus ``roof_allowance`` for a roof (assumed)."""
    tops = [float(lv["elevation"]) + float(lv.get("ceiling_height") or 2.8) for lv in levels or []
            if lv.get("elevation") is not None]
    return round(max(tops or [default_z + 3.0]) - default_z + roof_allowance, 3)


def context_clear_radius(outline: Sequence[Sequence[float]], height_m: float, cfg: Optional[dict] = None) -> float:
    """How far from the buildings' centre the exterior cameras may stand (pure): ``camera_factor`` x their radius
    (the half diagonal of the box of ``outline``, the building's outline with the footprints of its copies on the
    plot, with half its height) + ``camera_margin_m``. The farthest exterior cameras of ``exterior.plan_exterior``: the
    aerial at 1.5 x radius / tan 20 deg = 4.12 radii, the site view of the copies (``copies.site_view``) at about 4.3
    radii from the box centre at most."""
    c = dict(HORIZON_CONTEXT, **(cfg or {}))
    x0, y0, x1, y1 = G.bbox([tuple(p[:2]) for p in outline])
    radius = math.hypot(math.hypot(x1 - x0, y1 - y0) / 2.0, float(height_m) / 2.0)
    return round(c["camera_factor"] * radius + c["camera_margin_m"], 3)


def _rect_walk(cx: float, cy: float, hx: float, hy: float, s: float) -> tuple[tuple[float, float], tuple[float, float]]:
    """The point at arc length ``s`` along the rectangle (centre, half sizes) counter-clockwise from its
    bottom-left corner, and its outward normal."""
    edges = (((cx - hx, cy - hy), (1.0, 0.0), 2 * hx, (0.0, -1.0)), ((cx + hx, cy - hy), (0.0, 1.0), 2 * hy, (1.0, 0.0)),
             ((cx + hx, cy + hy), (-1.0, 0.0), 2 * hx, (0.0, 1.0)), ((cx - hx, cy + hy), (0.0, -1.0), 2 * hy, (-1.0, 0.0)))
    per = 4 * (hx + hy)
    s = s % per
    for start, d, length, normal in edges:
        if s <= length:
            return (start[0] + d[0] * s, start[1] + d[1] * s), normal
        s -= length
    return edges[0][0], edges[0][3]


def far_ring_spec(clear_m: float, cfg: Optional[dict] = None, aerial: Optional[dict] = None) -> dict:
    """The far ring of the horizon context, sized from the camera distance (pure; looks round L5): ``{"from_m", "rows",
    "row_m", "pitch_m", "cluster", "gap", "height_m", "angle_deg", "reason"}``.

    The ring starts ``far_camera_factor`` x ``clear_m`` (the farthest exterior camera from the building's centre) out,
    kept between the static ring's ``from_m`` and ``far_max_reach_share`` of the haze reach: far enough that the
    haze fades it (aerial perspective), near enough to be seen. Its trees are at least ``far_min_angle_deg`` tall
    seen from the building's centre along a side, even in the outer row and with the jitter (``farthest`` x tan), so
    even the shortest one rises above the flat ground's horizon line, and at most ``far_height_spread`` x that. Review pass
    1 (item 7): never under the old 12-20 m of the static ring and never over ``far_max_tree_m`` (30 m, the tallest size class
    of the species): where the angle floor would need taller trees (a large building, a far line) ``from_m`` is pulled in to
    ``far_max_tree_m / tan(far_min_angle_deg)`` less the rows and the jitter (``pulled_in_from_m`` records where it was).
    Rows, pitch, groups and gaps are the ``AERIAL`` ``far_*`` values."""
    a = dict(AERIAL, **(aerial or {}))
    base = dict(HORIZON_CONTEXT, **(cfg or {}))
    static = [r for r in base["rings"] if r["name"] == "far"][0]
    top = float(a["far_max_reach_share"]) * HAZE["reach_m"]
    start = min(top, max(float(static.get("from_m") or 0.0), float(a["far_camera_factor"]) * float(clear_m)))
    tan = math.tan(math.radians(float(a["far_min_angle_deg"])))
    jitter = float(static.get("jitter_m", 8.0))
    spread_m = (int(a["far_rows"]) - 1) * float(a["far_row_m"]) + jitter
    cap = float(a["far_max_tree_m"])
    old_lo, old_hi = (float(v) for v in static["height_m"])
    pulled = None
    if (start + spread_m) * tan > cap:
        # the angle floor needs a tree taller than any context species grows: the line comes nearer instead
        pulled = start
        start = max(0.0, cap / tan - spread_m)
    # never under the old heights, never over the cap. The min() is a guard that the named values never reach (after the pull-in
    # (start + spread) x tan equals the cap; it bites only where the rows' spread alone, over 1 km, would need more than the cap)
    lo = min(cap, max(old_lo, (start + spread_m) * tan))
    hi = max(lo, min(cap, max(old_hi, lo * float(a["far_height_spread"]))))
    return {"name": "far", "from_m": round(start, 3), "rows": int(a["far_rows"]), "row_m": float(a["far_row_m"]),
            "pitch_m": float(a["far_pitch_m"]), "cluster": tuple(a["far_cluster"]), "gap": tuple(a["far_gap"]),
            "height_m": (round(lo, 3), round(hi, 3)), "jitter_m": jitter,
            "angle_deg": float(a["far_min_angle_deg"]), "pulled_in_from_m": pulled,
            "reason": (f"far tree line {start:.0f} m out ({float(a['far_camera_factor']):.0f} x the cameras' {clear_m:.0f} m, "
                       f"inside {a['far_max_reach_share']:.0%} of the haze reach"
                       + (f"; pulled in from {pulled:.0f} m: the angle floor would need trees over {cap:g} m" if pulled else "")
                       + f"), trees {lo:.0f}-{hi:.0f} m (never under the old {old_lo:g}-{old_hi:g} m, never over {cap:g} m; at "
                       f"least {a['far_min_angle_deg']} deg tall from the centre where the cap allows: they break the horizon "
                       f"line)")}


def backdrop_reach_m(outer_rect: Sequence[Sequence[float]], clear_m: Optional[float] = None, aerial: Optional[dict] = None) -> float:
    """How wide the rising backdrop ring is beyond ``outer_rect`` (the rectangle where the ground or its skirt ends; pure; looks
    round L5, review pass 1 item 14): ``backdrop_reach_m`` (1800 m) where its outer rim stays ``clip_margin_m`` inside the exterior
    cameras' clip end ALONG A VIEW'S AXIS, as seen from a camera ``clear_m`` from the centre on the far side (the rim there is at
    half the rectangle + the ring + ``clear_m``; the rim is a square, so along the diagonals, the corner views, it stands about
    sqrt(2) further out, 3.9-4.1 km as it did before: the 25 m rise is then cut at the clip end behind the haze, about 0.06
    degrees lower; no formula change without a render), narrower where the ground is wide (a reach of 1185-1500 m: 1800 m more put the rim
    past the clip), never under ``backdrop_min_m``."""
    a = dict(AERIAL, **(aerial or {}))
    x0, y0 = min(p[0] for p in outer_rect), min(p[1] for p in outer_rect)
    x1, y1 = max(p[0] for p in outer_rect), max(p[1] for p in outer_rect)
    half = max(x1 - x0, y1 - y0) / 2.0
    cam = float(a["camera_allowance_m"] if clear_m is None else clear_m)
    room = float(a["clip_end_m"]) - float(a["clip_margin_m"]) - half - cam
    return round(min(float(a["backdrop_reach_m"]), max(float(a["backdrop_min_m"]), room)), 3)


def horizon_reach_m(clear_m: float, cfg: Optional[dict] = None, aerial: Optional[dict] = None) -> float:
    """How far a flat ground reaches (pure; looks round L5): ``HORIZON_M`` or, where the far tree line stands farther
    out, its outer row plus ``edge_margin_m`` (the trees stand on the ground, the ground's edge and the backdrop ring
    lie beyond them), never more than ``max_reach_m``."""
    a = dict(AERIAL, **(aerial or {}))
    ring = far_ring_spec(clear_m, cfg, a)
    outer = ring["from_m"] + (ring["rows"] - 1) * ring["row_m"]
    return round(min(float(a["max_reach_m"]), max(HORIZON_M, outer + float(a["edge_margin_m"]))), 3)


def horizon_context(outline: Sequence[Sequence[float]], near_extent: Sequence[Sequence[float]], terrain: dict,
                    climate: str = "temperate", height_m: float = 8.0, cfg: Optional[dict] = None) -> dict:
    """The distant context at the horizon (pure; 26 Oct 2026, the comment above): ``{"trees": [{"center", "z",
    "height", "width", "crown_h", "species", "shape", "ring", "row"}], "rings": [{"name", "rows", "half_m",
    "outer_half_m", "count"}], "clear_m", "centre", "species": {name: count}, "count", "reason", "inferred": True}``.
    The rings are rectangles around the building's centre (the ground and the backdrop are axis-aligned too); the
    ``near`` ring starts ``gap_m`` beyond ``near_extent`` (the haze's clear hole) and at least ``context_clear_radius``
    out, the ``far`` one at ``from_m`` (and beyond the near ring). Along each row, groups of ``cluster`` trees
    ``pitch_m`` apart alternate with ``gap`` empty places (open fields: the horizon shows between the groups); every
    position, height, width and species is drawn from a seeded random generator, so a build repeats."""
    import random

    c = dict(HORIZON_CONTEXT, **(cfg or {}))
    rng = random.Random(int(c["seed"]))
    x0, y0, x1, y1 = G.bbox([tuple(p[:2]) for p in outline])
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    clear = context_clear_radius(outline, height_m, c)
    nx0, ny0, nx1, ny1 = G.bbox([tuple(p[:2]) for p in near_extent]) if near_extent else (x0, y0, x1, y1)
    half = (max(cx - nx0, nx1 - cx, clear - c["gap_m"]) + c["gap_m"],
            max(cy - ny0, ny1 - cy, clear - c["gap_m"]) + c["gap_m"])
    far = None
    if not (cfg or {}).get("rings"):
        # 14 Dec 2026 (looks round L5): the far ring is sized from the camera distance (``far_ring_spec``)
        far = far_ring_spec(clear, c)
        c["rings"] = tuple(far if r["name"] == "far" else r for r in c["rings"])
    palette = CONTEXT_SPECIES.get(climate) or CONTEXT_SPECIES["temperate"]
    names = [n for n, _w in palette]
    weights = [w for _n, w in palette]
    from wenart.blender import vegetation as VG          # stdlib-only at import

    trees: list[dict] = []
    rings: list[dict] = []
    outer = half
    for ring in c["rings"]:
        start = (max(ring.get("from_m") or 0.0, half[0] if ring["name"] == "near" else outer[0] + ring["row_m"]),
                 max(ring.get("from_m") or 0.0, half[1] if ring["name"] == "near" else outer[1] + ring["row_m"]))
        count = 0
        for row in range(int(ring["rows"])):
            hx, hy = start[0] + row * ring["row_m"], start[1] + row * ring["row_m"]
            per = 4.0 * (hx + hy)
            s = rng.uniform(0.0, ring["pitch_m"] * 3.0)
            left = rng.randint(*ring["cluster"])
            while s < per and len(trees) < c["max_trees"]:
                if left <= 0:                              # an open field between two groups
                    s += ring["pitch_m"] * rng.randint(*ring["gap"])
                    left = rng.randint(*ring["cluster"])
                    continue
                (px, py), (ox, oy) = _rect_walk(cx, cy, hx, hy, s + rng.uniform(-0.3, 0.3) * ring["pitch_m"])
                off = rng.uniform(-ring["jitter_m"], ring["jitter_m"])
                p = (px + ox * off, py + oy * off)
                species = rng.choices(names, weights)[0]
                shape = VG.species_record(species).get("crown") or "round"
                wf, share = CONTEXT_SHAPES.get(shape, CONTEXT_SHAPES["round"])
                h = rng.uniform(*ring["height_m"])
                w = h * wf * rng.uniform(0.85, 1.15)
                trees.append({"center": [round(p[0], 3), round(p[1], 3)], "z": round(ground_z(terrain, *p), 4),
                              "height": round(h, 3), "width": round(w, 3), "crown_h": round(h * share, 3),
                              "species": species, "shape": shape, "ring": ring["name"], "row": row,
                              "seed": rng.randint(0, 10 ** 6)})
                count += 1
                left -= 1
                s += ring["pitch_m"]
        outer = (start[0] + (int(ring["rows"]) - 1) * ring["row_m"], start[1] + (int(ring["rows"]) - 1) * ring["row_m"])
        rings.append({"name": ring["name"], "rows": int(ring["rows"]), "half_m": [round(start[0], 3), round(start[1], 3)],
                      "outer_half_m": [round(outer[0], 3), round(outer[1], 3)], "count": count,
                      "height_m": list(ring["height_m"])})
    species: dict = {}
    for t in trees:
        species[t["species"]] = species.get(t["species"], 0) + 1
    return {"trees": trees, "rings": rings, "clear_m": clear, "centre": [round(cx, 3), round(cy, 3)],
            "species": species, "count": len(trees), "climate": climate, "inferred": True, "far_ring": far,
            "reason": (f"no context drawn: {len(trees)} trees of the {climate} climate ("
                       + ", ".join(f"{k} {v}" for k, v in sorted(species.items(), key=lambda kv: (-kv[1], kv[0])))
                       + f"; species inferred) in groups around the site, "
                       f"{rings[0]['half_m'][0]:.0f}-{rings[-1]['outer_half_m'][0]:.0f} m from the building's centre "
                       f"(the exterior cameras stand within {clear:.0f} m), with open fields between them so the "
                       f"horizon stays in view (inferred context); "
                       + (far["reason"] if far else "far ring as configured"))}


def _context_crown(center, rx: float, rz: float, shape: str, seed: int, segments: int, rings: int,
                   lump: float) -> tuple[list, list]:
    """A lumpy crown (pure): the ``_sphere`` topology with the shape's profile (``conical`` narrows to the top,
    ``columnar`` tapers a little) and a seeded radial noise of ``lump`` (an irregular silhouette, never a smooth
    ball)."""
    import random

    rng = random.Random(seed)
    a, b, c, d = (rng.uniform(0.0, 2.0 * math.pi) for _ in range(4))
    cx, cy, cz = center
    verts = [(cx, cy, cz - rz)]
    for r in range(1, rings):
        phi = math.pi * r / rings - math.pi / 2.0
        t = (math.sin(phi) + 1.0) / 2.0
        horiz = math.cos(phi)
        if shape == "conical":
            horiz = math.sqrt(max(0.0, math.cos(phi))) * (1.0 - t) * 1.25
        elif shape == "columnar":
            horiz = math.cos(phi) * (1.0 - 0.35 * t)
        for s in range(segments):
            th = 2.0 * math.pi * s / segments
            n = lump * (0.6 * math.sin(3.0 * th + a) * math.sin(2.0 * phi + b) + 0.4 * math.sin(5.0 * th + 3.0 * phi + c))
            f = 1.0 + n
            verts.append((cx + rx * horiz * math.cos(th) * f, cy + rx * horiz * math.sin(th) * f,
                          cz + rz * math.sin(phi) * (1.0 + 0.5 * n * math.sin(d + th))))
    verts.append((cx, cy, cz + rz))
    top = len(verts) - 1
    faces = []
    for s in range(segments):
        faces.append([0, 1 + (s + 1) % segments, 1 + s])
    for r in range(rings - 2):
        b0, b1 = 1 + r * segments, 1 + (r + 1) * segments
        for s in range(segments):
            faces.append([b0 + s, b0 + (s + 1) % segments, b1 + (s + 1) % segments, b1 + s])
    last = 1 + (rings - 2) * segments
    for s in range(segments):
        faces.append([last + s, last + (s + 1) % segments, top])
    return verts, faces


def crown_cluster(center, rx: float, rz: float, shape: str, seed: int, cfg: Optional[dict] = None) -> list[dict]:
    """The foliage masses of one context crown (pure; 27 Oct 2026): ``[{"center", "rx", "rz"}]``: a core mass and
    ``blobs[shape] - 1`` others of ``blob_radius`` x the crown's size, seeded, inside the crown's envelope: around the
    core and a little lower for a round, spreading or umbrella crown (an irregular rim and underside, never a ball),
    stacked and narrowing upwards for a conical or columnar one."""
    import random

    c = dict(HORIZON_CONTEXT, **(cfg or {}))
    rng = random.Random(int(seed) * 7919 + 13)
    cx, cy, cz = (float(v) for v in center)
    n = int((c.get("blobs") or {}).get(shape, 6))
    lo, hi = c["blob_radius"]
    out = [{"center": (cx, cy, cz + 0.05 * rz), "rx": rx * 0.74, "rz": rz * 0.88}]
    stacked = shape in ("conical", "columnar")
    for k in range(1, max(1, n)):
        f = rng.uniform(lo, hi)
        if stacked:
            t = k / max(1, n - 1)                             # 0 at the bottom, 1 at the top
            narrow = 1.0 - (0.75 if shape == "conical" else 0.3) * t
            th = rng.uniform(0.0, 2.0 * math.pi)
            off = rx * 0.25 * narrow
            out.append({"center": (cx + off * math.cos(th), cy + off * math.sin(th), cz - 0.7 * rz + 1.4 * rz * t),
                        "rx": max(0.2, rx * narrow * rng.uniform(0.7, 1.0)), "rz": rz * f * 0.8})
            continue
        th = 2.0 * math.pi * k / (n - 1) + rng.uniform(-0.4, 0.4)
        dist = rx * rng.uniform(0.38, 0.6)
        flat = 0.6 if shape == "umbrella" else 1.0
        out.append({"center": (cx + dist * math.cos(th), cy + dist * math.sin(th),
                               cz + rz * rng.uniform(-0.5, 0.35)),
                    "rx": rx * f, "rz": rz * f * flat})
    return out


def tapered_trunk(x: float, y: float, z0: float, z1: float, r0: float, r1: float, sides: int) -> tuple[list, list]:
    """A trunk (pure): a ``sides``-gon from radius ``r0`` at ``z0`` to ``r1`` at ``z1``, closed, wound outwards."""
    k = max(3, int(sides))
    verts = [(x + r0 * math.cos(2 * math.pi * j / k), y + r0 * math.sin(2 * math.pi * j / k), z0) for j in range(k)]
    verts += [(x + r1 * math.cos(2 * math.pi * j / k), y + r1 * math.sin(2 * math.pi * j / k), z1) for j in range(k)]
    faces = [list(range(k - 1, -1, -1)), list(range(k, 2 * k))]
    faces += [[j, (j + 1) % k, k + (j + 1) % k, k + j] for j in range(k)]
    return verts, faces


def context_parts(ctx: dict, cfg: Optional[dict] = None) -> dict:
    """The mesh of the horizon context (pure): ``{"verts", "faces", "slots", "materials": [species ..., "bark"],
    "faces_per_tree"}``; every tree a tapered trunk (``tapered_trunk``, ``trunk_sides``) from ``sink_m`` under its
    ground point into the middle of its crown and a crown of foliage masses (``crown_cluster``: each a lumpy blob,
    ``_context_crown``) of its species' shape; ``slots`` gives each face its material index (the species' leaf
    material, the bark last)."""
    c = dict(HORIZON_CONTEXT, **(cfg or {}))
    species = sorted({t["species"] for t in ctx.get("trees") or []})
    index = {s: k for k, s in enumerate(species)}
    bark = len(species)
    verts: list = []
    faces: list = []
    slots: list = []
    for t in ctx.get("trees") or []:
        x, y = float(t["center"][0]), float(t["center"][1])
        z, h, w, ch = float(t["z"]), float(t["height"]), float(t["width"]), float(t["crown_h"])
        rz = ch / 2.0
        cz = z + h - rz
        tr = max(0.12, 0.03 * h)
        seed = int(t.get("seed") or 0)
        pieces = [tapered_trunk(x, y, z - c["sink_m"], cz, tr, tr * float(c["trunk_taper"]), int(c["trunk_sides"]))
                  + (bark,)]
        for k, blob in enumerate(crown_cluster((x, y, cz), w / 2.0, rz, t["shape"], seed, c)):
            pieces.append(_context_crown(blob["center"], blob["rx"], blob["rz"], t["shape"], seed + 31 * k,
                                         int(c["blob_segments"]), int(c["blob_rings"]), float(c["blob_lump"]))
                          + (index[t["species"]],))
        for vs, fs, slot in pieces:
            base = len(verts)
            verts += [tuple(v) for v in vs]
            faces += [[base + i for i in f] for f in fs]
            slots += [slot] * len(fs)
    n = len(ctx.get("trees") or [])
    return {"verts": verts, "faces": faces, "slots": slots, "materials": species + ["bark"],
            "faces_per_tree": round(len(faces) / n, 1) if n else 0}


POOL_WATER_BOTTOM_M = 0.02                   # the water slab starts this far above the basin floor


def pool_parts(pool: dict, terrain: dict, deck_z: Optional[float] = None) -> dict:
    """A pool (pure): its edge at ``deck_z`` (the platform's level; else the highest ground of its corners), the
    basin clipped under the edge (walls inward, floor) down to ``depth``, the water as a closed slab from
    ``POOL_WATER_BOTTOM_M`` over the floor up to ``POOL_WATER_DROP_M`` under the edge (a volume: absorption needs a
    closed mesh), and a coping ring ``POOL_COPING_M`` wide standing ``lip`` over the deck with a 3 cm overhang over
    the water. ``{"basin": (verts, faces), "water", "coping", "edge_z", "floor_z", "water_z", "coping_z"}``."""
    poly = geom2d.ccw([(float(p[0]), float(p[1])) for p in pool["polygon"]])
    edge = float(deck_z) if deck_z is not None else max(ground_z(terrain, x, y) for x, y in poly)
    floor = edge - float(pool.get("depth") or POOL_DEPTH_M)
    inner = geom2d.offset_polygon(poly, 0.01)                      # 1 cm inside the slab's hole: no coplanar faces
    inner = inner if len(inner) >= 3 else poly
    n = len(inner)
    verts = [(x, y, floor) for x, y in inner] + [(x, y, edge) for x, y in inner]
    faces = [tuple(range(n))]                                    # floor (ccw seen from above: up)
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, n + i, n + j, j))                     # inward-facing walls of a ccw outline
    water_z = edge - POOL_WATER_DROP_M
    wv, wf = geom2d.prism(inner, floor + POOL_WATER_BOTTOM_M, water_z)
    lip = PLATFORM["lip"]
    coping_z = edge + lip
    ring_out = geom2d.offset_polygon(poly, -POOL_COPING_M)
    ring_in = geom2d.offset_polygon(poly, 0.03)
    coping = slab_with_holes(ring_out, [ring_in], coping_z, edge - 0.02) if len(ring_out) >= 3 and len(ring_in) >= 3 \
        else ([], [])
    return {"basin": (verts, faces), "water": (wv, wf), "coping": coping, "edge_z": edge, "floor_z": floor,
            "water_z": water_z, "coping_z": coping_z, "coping_width": POOL_COPING_M}


# --------------------------------------------------------------------------
# The plan of the site (pure) and the Blender objects
# --------------------------------------------------------------------------

def _built(items) -> list[dict]:
    return [i for i in items or [] if isinstance(i, dict) and i.get("build", True) is not False]


def set_back_levels(levels: Sequence[dict], outline: Sequence[Sequence[float]], outlines: dict, terrain: dict,
                    tol_m2: float = 0.05) -> list[str]:
    """Warnings for the levels below the ground whose own outline differs from the ground hole ``outline`` (pure;
    review #27): a basement set back from (or reaching past) the ground floor's faces leaves an open gap between
    the terrain and its walls (or walls in the earth)."""
    hole = G.polygon_area(outline) if len(outline) >= 3 else 0.0
    top = max(float(z) for z in terrain["z"].values()) if terrain.get("z") else 0.0
    out = []
    for lv in levels:
        own = outlines.get(lv["id"]) or []
        if len(own) < 3 or float(lv["elevation"]) >= top - 0.5:
            continue
        diff = G.polygon_area(own) - hole
        inside = all(G.point_in_polygon(p, outline) or geom2d.distance_to_polygon_edges(p, outline) < 1e-3
                     for p in own)
        if abs(diff) > tol_m2 or not inside:
            out.append(f"{lv['id']}: its outline ({G.polygon_area(own):.2f} m2) differs from the ground hole cut at "
                       f"the outline of the levels at the ground ({hole:.2f} m2): "
                       + ("the gap between its walls and the terrain is open" if diff < 0 and inside
                          else "part of its walls stands in the earth"))
    return out


POOL_DEPTH_M = 1.5
POOL_WATER_DROP_M = 0.12                     # the water stands this far under the pool's edge


def pool_materials(ripples: bool = True):
    """The pool's tiles and water (bpy; procedural, no texture: assumed looks). Milestone 13 (T6): the tiles are a
    light mosaic with a grout grid (Brick texture), the water a Principled glass (transmission 1, IOR 1.33) with
    ripples from a Wave texture through a Bump node and Volume Absorption in the water slab (the 5.2 manual:
    ``Volume Absorption`` for water and coloured glass, its ``Density`` input); ``ripples`` False keeps the
    Milestone 12 flat water (the ``pools`` lever off)."""
    import bpy

    def principled(name, colour, roughness, transmission=0.0, ior=1.45):
        mat = bpy.data.materials.get(name)
        if mat is not None:
            return mat
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (*colour, 1.0)
            bsdf.inputs["Roughness"].default_value = roughness
            for key in ("Transmission Weight", "Transmission"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = transmission
                    break
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = ior
        return mat

    tiles = principled("pool_tiles", (0.62, 0.80, 0.86), 0.25)
    if ripples and "pool_tiles_grid" not in tiles:
        tree = tiles.node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        if bsdf is not None and "Brick Texture" not in tree.nodes:
            coord = tree.nodes.new("ShaderNodeTexCoord")
            brick = tree.nodes.new("ShaderNodeTexBrick")
            brick.inputs["Scale"].default_value = 20.0                     # 5 cm mosaic tiles
            brick.inputs["Mortar Size"].default_value = 0.04
            brick.inputs["Color1"].default_value = (0.62, 0.80, 0.86, 1.0)
            brick.inputs["Color2"].default_value = (0.52, 0.74, 0.84, 1.0)
            brick.inputs["Mortar"].default_value = (0.85, 0.87, 0.88, 1.0)
            tree.links.new(coord.outputs["Object"], brick.inputs["Vector"])
            tree.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
            bump = tree.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.3
            tree.links.new(brick.outputs["Fac"], bump.inputs["Height"])
            tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            if "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = 0.5                # glazed tiles
            tiles["pool_tiles_grid"] = True
    water = principled("pool_water", (0.55, 0.85, 0.90), 0.02, transmission=1.0, ior=1.33)
    if ripples and "pool_water_ripples" not in water:
        tree = water.node_tree
        bsdf = tree.nodes.get("Principled BSDF")
        out = next((n for n in tree.nodes if n.bl_idname == "ShaderNodeOutputMaterial"), None)
        if bsdf is not None and out is not None:
            bsdf.inputs["Base Color"].default_value = (0.9, 0.97, 1.0, 1.0)
            coord = tree.nodes.new("ShaderNodeTexCoord")
            wave = tree.nodes.new("ShaderNodeTexWave")
            wave.inputs["Scale"].default_value = 1.5
            wave.inputs["Distortion"].default_value = 6.0
            wave.inputs["Detail"].default_value = 3.0
            wave.inputs["Detail Scale"].default_value = 2.0
            tree.links.new(coord.outputs["Object"], wave.inputs["Vector"])
            noise = tree.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 3.0
            noise.inputs["Detail"].default_value = 4.0
            tree.links.new(coord.outputs["Object"], noise.inputs["Vector"])
            mix = tree.nodes.new("ShaderNodeMix")
            mix.data_type = "FLOAT"
            mix.inputs["Factor"].default_value = 0.5
            tree.links.new(wave.outputs["Fac"], mix.inputs[2])
            tree.links.new(noise.outputs["Fac"], mix.inputs[3])
            bump = tree.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.08
            bump.inputs["Distance"].default_value = 0.02
            tree.links.new(mix.outputs[0], bump.inputs["Height"])
            tree.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
            absorb = tree.nodes.new("ShaderNodeVolumeAbsorption")
            absorb.inputs["Color"].default_value = (0.45, 0.8, 0.85, 1.0)
            absorb.inputs["Density"].default_value = 0.6
            tree.links.new(absorb.outputs["Volume"], out.inputs["Volume"])
            water["pool_water_ripples"] = True
    return tiles, water


def haze_material():
    """The haze volume's material (bpy; Milestone 13 T6): Volume Scatter (``Density`` ``HAZE["density"]`` per
    metre, ``Anisotropy`` forward) on the material's Volume output, no surface (a transparent surface so the shell
    itself is invisible); the 5.2 manual's Volume Scatter node (fog) and ``volume_step_rate`` of the material."""
    import bpy

    mat = bpy.data.materials.get("site_haze")
    if mat is not None:
        return mat
    mat = bpy.data.materials.new("site_haze")
    mat.use_nodes = True
    tree = mat.node_tree
    for n in list(tree.nodes):
        tree.nodes.remove(n)
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    clear = tree.nodes.new("ShaderNodeBsdfTransparent")
    tree.links.new(clear.outputs["BSDF"], out.inputs["Surface"])
    scatter = tree.nodes.new("ShaderNodeVolumeScatter")
    scatter.inputs["Color"].default_value = (*HAZE["colour"], 1.0)
    scatter.inputs["Density"].default_value = HAZE["density"]
    scatter.inputs["Anisotropy"].default_value = HAZE["anisotropy"]
    tree.links.new(scatter.outputs["Volume"], out.inputs["Volume"])
    if hasattr(mat, "cycles") and hasattr(mat.cycles, "volume_step_rate"):
        mat.cycles.volume_step_rate = 4.0                       # a thin, even fog needs few steps
    mat["wenart_haze"] = True
    return mat


CONTEXT_NAME = "context_trees"
# The rays that do not see the horizon context (26 Oct 2026): it casts no shadow and lights nothing (the room light,
# the exposure, the white point and the exterior's light stay as before); the camera, the view through a pane
# (transmission) and the reflections (glossy) see it.
CONTEXT_HIDDEN_RAYS = ("visible_shadow", "visible_diffuse", "visible_volume_scatter")


def build_context_scans(ctx: dict, collection, entry, cfg: Optional[dict] = None) -> dict:
    """The context trees that are scan instances (bpy; 27 Oct 2026, ``CONTEXT_SCANS``): the scans the trees want are
    looked up (``vegetation.scan_model``), the ``max_models`` most wanted imported (``vegetation.scan_library``,
    measured), ``context_scan_plan`` made with their measures, and per scan an empty ``context_scan_<id>`` with its
    instances (``vegetation.context_instance``) and one manifest entry (``veg_method`` polyhaven, the asset, CC0, the
    species it stands in for). Returns ``{"built", "instances", "assets", "stand_ins", "blobs" (tree indices left to the
    blob crowns), "hidden_rays", "reason" | "error"}``; a failure removes what it made and leaves every tree a blob."""
    from wenart.blender import vegetation as VG

    c = dict(CONTEXT_SCANS, **(cfg or {}))
    trees = ctx.get("trees") or []
    every = list(range(len(trees)))
    needed = set()
    for t in trees:
        for aid in ((VG.species_record(t["species"]).get("source") or {}).get("polyhaven"),
                    c["standin"].get(t["shape"])):
            if aid:
                needed.add(aid)
    heroes = {a: h for a in sorted(needed) if (h := VG.scan_model(a))}
    if not heroes:
        return {"built": False, "blobs": every, "reason": "no Poly Haven scan of the context's species or crown shapes "
                                                          f"in the assets ({', '.join(sorted(needed)) or 'none'})"}
    # the most wanted scans first, by a nominal measure (the import measures them)
    nominal = {a: {"height_m": h["height_m"], "width_m": 0.7 * h["height_m"]} for a, h in heroes.items()}
    first = context_scan_plan(ctx, nominal, c)
    made: list = []
    try:
        import bpy

        libs = {}
        for aid in sorted(first["assets"]):
            lib = VG.scan_library(heroes[aid])
            if lib is not None:
                libs[aid] = lib
        plan = context_scan_plan(ctx, {a: {"height_m": lib["height_m"], "width_m": lib.get("width_m") or
                                           0.7 * lib["height_m"]} for a, lib in libs.items()}, c)
        if not plan["scans"]:
            return {"built": False, "blobs": every, "reason": "the scans did not import: "
                                                              + ", ".join(sorted(first["assets"]))}
        hidden = [a for a in c["hidden_rays"]]
        parents = {}
        for aid in sorted(plan["assets"]):
            par = bpy.data.objects.new(f"context_scan_{aid}", None)
            (collection or bpy.context.scene.collection).objects.link(par)
            made.append(par)
            par["wenart_id"] = par.name
            par["wenart_kind"] = "site_decor"
            par["wenart_site_part"] = "context"
            par["wenart_veg_method"] = "polyhaven"
            par["wenart_asset"] = aid
            par["wenart_licence"] = VG.POLYHAVEN_LICENCE
            parents[aid] = par
        for s in plan["scans"]:                           # named by the tree's index in the context
            made.append(VG.context_instance(f"context_scan_{s['asset']}_{s['tree']:03d}", libs[s["asset"]], s["position"],
                                            s["scale"], s["yaw"], parents[s["asset"]], collection, hidden))
        for aid, par in parents.items():
            species = sorted({trees[s["tree"]]["species"] for s in plan["scans"] if s["asset"] == aid})
            alt = sorted(sp for sp, a in plan["stand_ins"].items() if a == aid)
            entry(par.name, par.name, "site_decor", None, "assumed",
                  {"site_part": "context", "inferred": True, "veg_method": "polyhaven", "asset": aid,
                   "licence": VG.POLYHAVEN_LICENCE, "context_trees": plan["assets"][aid], "context_species": species,
                   "species_inferred": True, "stand_in_for": alt, "hidden_rays": hidden,
                   "assumed": {"reason": (ctx.get("reason") or "the distant context at the horizon (inferred)")
                               + f"; {plan['assets'][aid]} of them are instances of the Poly Haven scan {aid}"
                               + (f" (standing in for {', '.join(alt)}: no scan of that species; inferred look)"
                                  if alt else "")}})
        return {"built": True, "instances": len(plan["scans"]), "assets": dict(plan["assets"]),
                "stand_ins": dict(plan["stand_ins"]), "blobs": list(plan["blobs"]), "hidden_rays": hidden}
    except Exception as exc:  # noqa: BLE001 - the blob crowns stand in; the reason is in the manifest
        try:
            import bpy
            for ob in reversed(made):
                bpy.data.objects.remove(ob, do_unlink=True)
        except Exception:  # noqa: BLE001 - nothing more to undo
            pass
        return {"built": False, "blobs": every, "error": f"{type(exc).__name__}: {exc}"}


def build_context(ctx: dict, collection, entry, scans: Optional[bool] = None) -> dict:
    """The horizon context of ``horizon_context`` (bpy; 26 Oct 2026): since 27 Oct 2026 its trees are instances of the
    Poly Haven scans where one fits (``build_context_scans``, ``context_scans_on(scans)``), the rest one mesh object
    ``context_trees``: the trunks and lumpy crowns of ``context_parts`` with a leaf-textured material per species
    (``vegetation.context_material``) and the bark, smooth shaded, hidden from ``CONTEXT_HIDDEN_RAYS``. ``entry`` is
    ``build_site``'s manifest writer. Returns the summary record (``built``, ``trees``, ``faces``, ``rings``,
    ``species``, ``atlas``, ``hidden_rays``, ``scans``); a failure is recorded with its error and builds nothing."""
    from wenart.blender import common
    from wenart.blender import vegetation as VG

    rec = {"built": False, "trees": int(ctx.get("count") or 0), "rings": ctx.get("rings") or [],
           "species": ctx.get("species") or {}, "clear_m": ctx.get("clear_m"), "climate": ctx.get("climate")}
    trees = ctx.get("trees") or []
    if context_scans_on(scans) and trees:
        srec = build_context_scans(ctx, collection, entry)
        rec["scans"] = srec
        if srec.get("built"):
            ctx = dict(ctx, trees=[trees[i] for i in srec["blobs"]])
            if not ctx["trees"]:                       # every tree a scan: no blob mesh
                rec.update(built=True, faces=0, blob_trees=0)
                return rec
    rec["blob_trees"] = len(ctx.get("trees") or [])
    ob = None
    try:
        parts = context_parts(ctx)
        mats = [VG.context_material(s) for s in parts["materials"][:-1]] + [VG.bark_material()]
        ob = common.new_mesh_object(CONTEXT_NAME, parts["verts"], parts["faces"], collection=collection,
                                    wenart_id=CONTEXT_NAME, kind="site_decor", status="assumed", materials=mats,
                                    face_material_indices=parts["slots"])
        if hasattr(ob.data, "shade_smooth"):
            ob.data.shade_smooth()
        hidden = []
        for attr in CONTEXT_HIDDEN_RAYS:
            if hasattr(ob, attr):
                setattr(ob, attr, False)
                hidden.append(attr)
        atlases = sorted({str(m.get("wenart_atlas") or "") for m in mats[:-1]} - {""})
        atlas = atlases[0] if atlases else None
        ob["wenart_site_part"] = "context"
        ob["wenart_veg_method"] = "context"
        ob["wenart_asset"] = atlas or ""
        ob["wenart_licence"] = "CC0" if atlas else ""
        rec.update(built=True, faces=len(parts["faces"]), faces_per_tree=parts["faces_per_tree"],
                   materials=[m.name for m in mats], atlas=atlas, hidden_rays=hidden,
                   leaf_texture="atlas" if atlas else "procedural")
        entry(ob.name, CONTEXT_NAME, "site_decor", None, "assumed",
              {"site_part": "context", "inferred": True, "veg_method": "context", "asset": atlas,
               "licence": "CC0" if atlas else None, "context_species": dict(rec["species"]), "species_inferred": True,
               "context_trees": rec["blob_trees"], "faces": rec["faces"], "hidden_rays": hidden,
               "assumed": {"reason": ctx.get("reason") or "the distant context at the horizon (inferred)"}})
    except Exception as exc:  # noqa: BLE001 - the site builds without the context; the reason is in the manifest
        rec.update(built=bool((rec.get("scans") or {}).get("built")), error=f"{type(exc).__name__}: {exc}")
        if ob is not None:                            # no object without its manifest entry
            try:
                import bpy
                bpy.data.objects.remove(ob, do_unlink=True)
            except Exception:  # noqa: BLE001 - nothing more to undo
                pass
    return rec


NEIGHBOUR_LOOK_KEYS = (("facade", "facade"), ("roof", "roof_look"), ("window", "window"), ("window_back", "window_back"), ("trim", "trim"),
                       ("plinth", "plinth"), ("door", "door"), ("chimney", "chimney_look"))   # slot -> the house's look


def neighbour_house_looks(houses: Sequence[dict]) -> list[tuple[str, dict]]:
    """``[(key, look)]``: the distinct looks of the neighbouring houses' parts in first-use order (pure): per house its
    ``facade``, ``roof_look`` (the roof slabs, or the flat roof's face), ``window`` (the frames), ``window_back`` (the dark room behind the glass) and, from
    looks round L6, its ``trim``, ``plinth``, ``door`` and ``chimney_look``; the key is ``material|colour``. The glass is no
    entry (``build_neighbour_houses`` takes the build's glass). ``build_neighbour_houses`` makes one material per key."""
    out: list = []
    seen: set = set()
    for h in houses:
        for _slot, field in NEIGHBOUR_LOOK_KEYS:
            look = h.get(field)
            if not look:
                continue
            key = f"{look['material']}|{look.get('colour') or ''}"
            if key not in seen:
                seen.add(key)
                out.append((key, {"material": look["material"], "colour": look.get("colour")}))
    return out


def neighbour_house_slugs(cfg: Optional[dict] = None) -> list[tuple[str, str]]:
    """``[(slug, part)]``: every vocabulary slug a neighbouring house can take (pure; looks round L6): the cladding, the
    roofs of every climate and family, the flat roof, the windows, the doors, the plinth, the chimney and the trim; the assets
    stage fetches their texture sets (``exterior.build_finish_slugs``)."""
    c = dict(NEIGHBOUR_HOUSES, **(cfg or {}))
    rows = [(slug, "neighbour_facade") for slug in sorted({s for v in c["facades"].values() for s in v} | {"render"})]
    roofs = [s for v in c["roofs"].values() for s in v] + [s for v in c["family_roofs"].values() for s in v]
    rows += [(slug, "neighbour_roof") for slug in dict.fromkeys(roofs)]
    rows += [(c["flat_roof"], "neighbour_flat_roof")]
    rows += [(slug, "neighbour_window") for slug in dict.fromkeys(c["windows"].values())]
    rows += [(slug, "neighbour_door") for slug in c["doors"]]
    rows += [(c["window_back"]["material"], "neighbour_window_back")]
    rows += [(c["plinth"], "neighbour_plinth"), (c["chimney"], "neighbour_chimney"), (c["trim"]["material"], "neighbour_trim")]
    return rows


def neighbour_slot_looks(h: dict) -> dict:
    """The look of every part slot of a neighbouring house (pure; looks round L6): ``{slot: look}`` for the slots of
    ``neighbour_house_parts`` except ``glass`` (the build's glass). The dark back of a window has its own look."""
    return {"facade": h["facade"], "roof": h["roof_look"], "flat_roof": h["roof_look"], "window": h["window"],
            "window_back": h.get("window_back") or h["window"],
            "trim": h.get("trim") or h["facade"], "plinth": h.get("plinth") or h["facade"],
            "door": h.get("door") or h["window"], "chimney": h.get("chimney_look") or h["facade"]}


def neighbour_hidden_rays(houses: Sequence[dict]) -> list:
    """The ray kinds the neighbouring houses' object is hidden from (pure; review 2 of round L6, N5): the union, in order, of
    the ``hidden_rays`` every house record carries (the list of the cfg ``neighbour_houses`` was given, so a test or an
    override that passes its own list is the one applied; an empty list means hide from nothing, review 3 P3); the module's
    ``NEIGHBOUR_HOUSES["hidden_rays"]`` only when no house record carries the key at all."""
    out: list = []
    for h in houses:
        for r in h.get("hidden_rays") or []:
            if r not in out:
                out.append(r)
    if any("hidden_rays" in h for h in houses):
        return out
    return list(NEIGHBOUR_HOUSES["hidden_rays"])


def build_neighbour_houses(houses: Sequence[dict], collection, make_material, entry, glass=None) -> dict:
    """The neighbouring houses of ``neighbour_houses`` (bpy; 2 Nov 2026, the comment above ``NEIGHBOUR_HOUSES``): one
    mesh object ``neighbour_houses`` (kind ``site_decor``, ``site_part`` ``neighbour_house``) of every house's
    ``neighbour_house_parts``, one material per look (``neighbour_house_looks`` through ``make_material``), hidden from
    ``neighbour_hidden_rays`` (the houses' own ``hidden_rays``, by default those of ``NEIGHBOUR_HOUSES``: the haze volume only: the houses cast shadows and take diffuse light; the far
    horizon trees keep ``CONTEXT_HIDDEN_RAYS``). Looks round L6: ``glass`` (the build's glass
    material, as ``build_site`` gets it) is the material of the panes; without it the panes take the window look (a dark
    pane, as before). Returns the site record ``{"built", "houses", "faces", "hidden_rays", "looks", "inferred", "context",
    "records" (per house: id, plot, type, footprint, size, storeys, roof, setback, top, inferred, source, reason, relaxed)}``; a
    failure builds nothing and is recorded as ``error``."""
    from wenart.blender import common

    looks = neighbour_house_looks(houses)
    rec = {"built": False, "houses": [h["id"] for h in houses], "looks": [k for k, _ in looks],
           "inferred": True, "context": True,
           "records": [{k: h.get(k) for k in ("id", "plot", "type", "type_reason", "footprint", "width_m", "depth_m",
                                              "storeys", "roof", "roof_type", "roof_source", "roof_context", "pitch_deg", "setback_m", "top_z",
                                              "inferred", "source", "reason", "relaxed")}
                       for h in houses]}
    ob = None
    try:
        index = {k: i for i, (k, _look) in enumerate(looks)}
        mats = [make_material(dict(look, source="build", assumed=True,
                                   reason="a neighbouring house (site context; inferred)")) for _k, look in looks]
        glass_at = None
        if glass is not None:
            mats.append(glass)
            glass_at = len(mats) - 1
            rec["glass"] = True
        verts, faces, slots = [], [], []
        for h in houses:
            v, f, s = neighbour_house_parts(h)
            keys = neighbour_slot_looks(h)
            k0 = len(verts)
            verts.extend(v)
            faces.extend([[k0 + i for i in face] for face in f])
            for x in s:
                if x == "glass":
                    slots.append(glass_at if glass_at is not None else index[f"{keys['window']['material']}|"
                                                                           f"{keys['window'].get('colour') or ''}"])
                else:
                    slots.append(index[f"{keys[x]['material']}|{keys[x].get('colour') or ''}"])
        ob = common.new_mesh_object(NEIGHBOUR_HOUSES_NAME, verts, faces, collection=collection,
                                    wenart_id=NEIGHBOUR_HOUSES_NAME, kind="site_decor", status="assumed",
                                    materials=mats, face_material_indices=slots)
        hidden = []
        for attr in neighbour_hidden_rays(houses):
            if hasattr(ob, attr):
                setattr(ob, attr, False)
                hidden.append(attr)
        ob["wenart_site_part"] = NEIGHBOUR_HOUSE_PART
        rec.update(built=True, faces=len(faces), hidden_rays=hidden)
        entry(ob.name, NEIGHBOUR_HOUSES_NAME, "site_decor", mats[0] if mats else None, "assumed",
              {"site_part": NEIGHBOUR_HOUSE_PART, "inferred": True, "context": True, "houses": rec["houses"],
               "faces": len(faces), "hidden_rays": hidden, "looks": rec["looks"],
               "types": {h["id"]: h.get("type") for h in houses},
               "assumed": {"reason": f"{len(houses)} neighbouring house(s) on the fenced neighbour plots: "
                                     + "; ".join(h["reason"] for h in houses)}})
    except Exception as exc:  # noqa: BLE001 - the site builds without them; the reason is in the manifest
        rec.update(built=False, error=f"{type(exc).__name__}: {exc}")
        if ob is not None:                            # no object without its manifest entry
            try:
                import bpy
                bpy.data.objects.remove(ob, do_unlink=True)
            except Exception:  # noqa: BLE001 - nothing more to undo
                pass
    return rec


def rebuild_neighbour_object(plan: dict, collection, make_material, manifest_objects: list, assumed: list, summary: dict,
                             glass=None) -> dict:
    """Build the object ``neighbour_houses`` again from ``plan["neighbour_houses"]`` after the exterior views changed some
    inferred house (bpy; looks round L8, 15 Dec 2026: the planner runs after ``build_site``): the old object and its
    manifest entry go, the houses as they stand now are built, the ``assumed`` entries of the houses follow and
    ``summary["neighbour_houses"]`` is replaced. Returns the new summary record."""
    import bpy

    old = bpy.data.objects.get(NEIGHBOUR_HOUSES_NAME)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    manifest_objects[:] = [m for m in manifest_objects if m.get("wenart_id") != NEIGHBOUR_HOUSES_NAME]
    summary["objects"] = [n for n in summary.get("objects") or [] if n != NEIGHBOUR_HOUSES_NAME]

    def entry(name, wid, kind, mat, status, extra):
        manifest_objects.append({"name": name, "wenart_id": wid, "kind": kind, "status": status, "level_id": None,
                                 "element_id": wid, "evidence": [], "material": mat.name if mat else None,
                                 "textured": False, "pass_index": None, **extra})
        summary["objects"].append(name)

    nh = plan.get("neighbour_houses") or {}
    houses = nh.get("houses") or []
    rec = (build_neighbour_houses(houses, collection, make_material, entry, glass=glass) if houses
           else {"built": False, "houses": [], "looks": [], "inferred": True, "context": True, "records": []})
    rec["relaxed"] = list(nh.get("relaxed") or [])
    rec["left_as_garden"] = [x for x in nh.get("skipped") or [] if x.get("relaxed")]
    summary["neighbour_houses"] = rec
    kept = {f"neighbour_house:{h['id']}": h for h in houses}
    for a in assumed:
        field = a.get("field")
        if a.get("object") == "site" and isinstance(field, str) and field.startswith("neighbour_house:"):
            if field in kept:
                a.update(value=kept[field]["footprint"], reason=kept[field]["reason"])
            else:
                plot = field.split(":", 1)[1].removesuffix("_house")
                why = next((x["reason"] for x in nh.get("skipped") or [] if x.get("plot") == plot and x.get("relaxed")), None)
                if why:
                    a.update(value=None, reason=f"no neighbouring house on {plot}: {why} (site context; inferred)")
    return rec


UPPER_FLOOR_SITE_M = 1.0     # a wall drawn outside the building on a floor this far over the ground is no garden wall


UPPER_FLOOR_FACADE_M = 2.0   # ... and that stands this close to the building (an AC box on the facade, not a garden wall)


def upper_floor_wall(wall: dict, levels: Sequence[dict], terrain: dict,
                     outline: Optional[Sequence[Sequence[float]]] = None) -> Optional[str]:
    """4 Nov 2026 (real10, user: "What are these white thing on the ground"): the air-conditioner boxes ('KLİMA') drawn
    beside the balconies of the typical floor, outside its walls, went to the site and stood on the ground as 1.2 m
    garden walls. A wall drawn outside the building on the plan of a floor whose floor stands more than
    ``UPPER_FLOOR_SITE_M`` over the ground there belongs to that floor's facade (a balcony's or an AC unit's box), not
    to the garden: the reason it is not built, or None (pure)."""
    lv = next((x for x in levels or [] if x.get("id") == wall.get("level_id")), None)
    if lv is None or lv.get("elevation") is None or not wall.get("start") or not wall.get("end") \
            or wall.get("kind") == "plot":
        return None                                   # a plot wall is the garden's, whatever floor draws it
    if outline is not None and len(outline) >= 3:
        from shapely.geometry import LineString, Polygon
        if Polygon(outline).distance(LineString([tuple(wall["start"][:2]), tuple(wall["end"][:2])])) \
                > UPPER_FLOOR_FACADE_M:
            return None                               # away from the building: a garden wall
    (x0, y0), (x1, y1) = wall["start"], wall["end"]
    ground = ground_z(terrain, (x0 + x1) / 2.0, (y0 + y1) / 2.0)
    floor = float(lv["elevation"])
    if floor - ground <= UPPER_FLOOR_SITE_M:
        return None
    return (f"drawn outside the walls on the plan of {lv['id']}, whose floor stands {floor - ground:.2f} m over the "
            f"ground there: part of that floor's facade (a balcony's or an air-conditioner's box), not a garden wall")


def label_holder(site: dict, area: dict) -> Optional[str]:
    """The drawn surface that holds a labelled site area (pure; lesson UL129): a paving, parking, grass or pool of the
    site that names it (``area_id``) or whose outline holds its label's anchor; None."""
    anchor = area.get("anchor")
    for key in ("paving", "parking", "grass", "pools"):
        for s in _built(site.get(key)):
            if area.get("id") and s.get("area_id") == area.get("id"):
                return str(s.get("id"))
            poly = s.get("polygon") or []
            if anchor and len(poly) >= 3 and G.point_in_polygon((float(anchor[0]), float(anchor[1])), poly):
                return str(s.get("id"))
    return None


def site_plan(building: dict, levels: Sequence[dict], outline: Sequence[Sequence[float]], mode: str = "full",
              outlines: Optional[dict] = None, options: Optional[dict] = None) -> dict:
    """Everything the site build makes (pure): ``{"mode", "terrain", "outline", "plot", "extent", "wells",
    "plot_walls", "areas": [{"id", "kind", "polygon", "z", "material", "source"}], "trees", "not_built",
    "assumed", "warnings", "ground_is_grass"}``. ``mode`` ``full`` (plot, paving, grass, plot walls,
    parking, trees as drawn) or ``ground`` (the ground plane and the light wells). ``outlines``: each level's own
    outline (review #27: a wall's outward side for its light well or basement door is judged on its level's
    outline, and a level below the ground that differs from the ground hole is a warning).

    Milestone 11 (docs/milestone11.md §1.1 E9, E11, §7): ``options`` (``overrides.site_options``: the brief's
    ``front_court`` and the agent's site keys; None = the M10 site) makes the front courts (D6) and, with
    ``site: full``, the inferred site (``inferred_site``: the plot when none is drawn, entrance steps, paths, a
    hedge or fence, trees when none is drawn), returned under ``inferred``; the paths are areas of kind ``path``,
    the inferred trees join ``trees``; every inferred item is in ``assumed``.

    Milestone 13 (T6): ``climate`` (``climate_of``), ``levers`` (``site_levers``), ``hedges`` (``hedges_of``: the
    symbols of a hedge leave ``trees``), ``platforms`` (``platforms``: an area with a platform carries its
    ``platform_id`` and is not draped), the pools with their deck level (``deck_z``), ``near_extent`` (the ground
    rectangle around the building and the plot: the clear-air hole of the haze and the near-camera grass) and
    ``species`` (tree id -> species, size class, inferred).

    26 Oct 2026 (real06): ``context`` (``horizon_context``: the tree groups around the site at the horizon, with
    ``site: full`` and the ``sky`` lever; None otherwise), listed in ``assumed``."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    climate = climate_of(building)
    levers = site_levers()
    lowest = min(levels, key=lambda lv: float(lv["elevation"])) if levels else None
    default_z = 0.0 if lowest is None or float(lowest["elevation"]) < 0 else float(lowest["elevation"])
    terrain = terrain_model(building, outline, default_z)
    doors = door_terrain(building, levels, terrain, outline, outlines)
    if doors:                                   # the basement doors' sides at their floor (assumed)
        terrain = terrain_model(building, outline, default_z, overrides=doors)
    plot, plot_src = plot_polygon(building) if mode == "full" else ([], "none")
    # Flat ground reaches the horizon (HORIZON_M); a sloped one keeps MARGIN_M.
    # 14 Dec 2026 (looks round L5): the flat ground reaches the far tree line (sized from the cameras' distance) and a margin
    # beyond it, never less than HORIZON_M
    from wenart.blender import copies as _CP0

    reach_m = horizon_reach_m(context_clear_radius(
        list(outline) + [p for fp in _CP0.footprints(building) for p in fp], building_height(levels, default_z))) \
        if len(outline) >= 3 else HORIZON_M
    extent = ground_extent(outline, plot, reach_m if is_flat(terrain) else MARGIN_M)
    # 30 Oct 2026 (lesson UL162): a drive that ends at the lawn runs on to the plot's edge (its own area grows, so the
    # platforms, kerbs and paths all see it) and joins a street outside the plot
    roads = {"areas": [], "links": [], "dead_ends": []}
    forecourt = None
    # 13 Dec 2026 (looks round L3): the ONE main-facade decision of the build (``main_facade``): the street, the sun
    # (``build.prepare`` stores it as ``prep["main_facade"]``) and the exterior cameras take this record
    main = main_facade(building, levels, terrain, outline, outlines) if len(outline) >= 3 else None
    # no neighbouring plot (its fence and gate) and no neighbouring house stands in the strip in front of the main facade
    # that the exterior views look through (review pass 2 of L3, B1)
    free = view_strips(building, outline, main)
    if mode == "full" and len(plot or []) < 3 and options is not None and len(outline) >= 3:
        # real10 (1 Nov 2026, lesson UL252): no site drawn: the main entrance's forecourt runs to the inferred plot's
        # edge and a street with its pavement passes there (inferred)
        from wenart.blender import copies as CP
        forecourt = inferred_forecourt(building, levels, terrain, outline, outlines, inferred_plot(outline), main)
        if forecourt is not None:
            site = dict(site, paving=list(site.get("paving") or []) + [
                {"id": forecourt["id"], "polygon": forecourt["polygon"], "inferred": True,
                 "material": "paving", "note": forecourt["reason"]}])
            site, roads = with_outside_roads(site, inferred_plot(outline), extent, outline,
                                             [geom2d.ccw(fp) for fp in CP.footprints(building)],
                                             extra=[{"id": forecourt["id"], "kind": "drive",
                                                     "polygon": forecourt["polygon"]}], keep_free=free)
            site = dict(site, street_areas=[a["polygon"] for a in roads["areas"] if a.get("kind") == "road"])
    forecourt_street = forecourt is not None and bool(roads.get("areas"))    # the forecourt's own road (review pass 2, C1)
    if mode == "full" and len(plot or []) >= 3 and options is not None:
        from wenart.blender import copies as CP
        site, roads = with_outside_roads(site, plot, extent, outline, [geom2d.ccw(fp) for fp in CP.footprints(building)],
                                         keep_free=free)
        # 30 Oct 2026 (lesson UL198): the carriageways a drive meets are surfaces of the kerb gaps (no kerb across the
        # drive's way out onto the street)
        site = dict(site, street_areas=[a["polygon"] for a in roads["areas"] if a.get("kind") == "road"])
    # 13 Dec 2026 (looks round L3): no drive or street drawn (no street came of the drive or the forecourt): a street with
    # its pavement along the plot edge in front of the main facade, the neighbours around, a path from it to each
    # entrance (``street_side``, ``outside_roads`` seeds, ``street_paths``)
    street, streets = None, []
    if mode == "full" and options is not None and len(outline) >= 3 and not roads.get("areas"):
        from wenart.blender import copies as CP
        own_plot = geom2d.ccw(plot) if len(plot or []) >= 3 else inferred_plot(outline)
        fps = [geom2d.ccw(fp) for fp in CP.footprints(building)]
        named = named_streets(site, outline, own_plot, main)
        streets = named or [x for x in [street_side(main, outline, own_plot,
                                                    road_dead_ends(drawn_surfaces(site), [outline] + fps))] if x]
        street = streets[0] if streets else None
        if street is not None:
            site, roads = with_outside_roads(site, own_plot, extent, outline, fps, seeds=streets, keep_free=free)
            site = dict(site, street_areas=[a["polygon"] for a in roads["areas"] if a.get("kind") == "road"])
            if not roads.get("areas"):
                street, streets = None, []
    court = (options or {}).get("front_court") or "no"
    # round S10 (review M5, P2-2): a window's sill is never under the ground outside by less than a light well's depth (the build's own ground, with its grading), before any light well
    sills = raise_sills_to_ground(building, levels, terrain, outline, outlines)
    wells, warnings = light_wells(building, levels, terrain, outline, outlines,
                                  front_court=court if options is not None else "no")
    warnings = list(terrain["warnings"]) + [s["reason"] for s in sills] + warnings + set_back_levels(levels, outline, outlines or {}, terrain)
    assumed = list(terrain["assumed"])
    if forecourt is not None:
        assumed.append({"field": "forecourt", "value": forecourt["polygon"], "reason": forecourt["reason"]})
        if forecourt_street:
            assumed.append({"field": "street", "value": len(roads["areas"]),
                            "reason": "no site plan: a street and its pavement pass the forecourt's end (lesson UL252, "
                                      "inferred)"})
    if main is not None:
        assumed.append({"field": "main_facade", "value": main["axis"],
                        "reason": f"{main['reason']} (decided by {main['decided_by']}; one decision for the street, the "
                                  f"sun and the exterior cameras; looks round L3; inferred)"})
    for st in streets:
        assumed.append({"field": "street_side" if st is street else f"street_side:{st['axis']}",
                        "value": {"axis": st["axis"], "edge": [st["edge_a"], st["edge_b"]]}, "reason": st["reason"]})
    for w in wells:
        if w["source"] in ("assumed", "inferred"):
            assumed.append({"field": f"light_well:{w['opening_id']}", "value": [round(w["floor_z"], 3),
                                                                                round(w["top_z"], 3)],
                            "reason": w["reason"]})
    plot_walls, areas, trees, not_built = [], [], [], []
    ground_is_grass = False
    if mode == "full":
        for w in _built(site.get("boundary_walls")):
            why = upper_floor_wall(w, levels, terrain, outline)
            if why:
                not_built.append({"id": w.get("id"), "kind": "site_wall", "reason": why})
                continue
            plot_walls.append(w)
        for key, kind, lift in (("grass", "grass", GRASS_LIFT), ("paving", "paving", PAVING_LIFT),
                                ("parking", "parking", PAVING_LIFT)):
            for a in _built(site.get(key)):
                poly = geom2d.ccw(a.get("polygon") or [])
                if len(poly) < 3:
                    continue
                if kind == "grass" and plot and G.polygon_area(poly) >= 0.98 * G.polygon_area(plot):
                    ground_is_grass = True          # the grass covers the plot: the ground takes it
                    continue
                areas.append({"id": a.get("id"), "kind": kind, "polygon": poly, "z": a.get("z"),
                              "material": a.get("material"), "colour": a.get("colour"), "source": a.get("source"),
                              "area_id": a.get("area_id"), "lift": lift})
        for item in _built(site.get("decor")):
            if item.get("kind") in ("tree", "plant"):
                trees.append(item)
            else:
                # 26 Oct 2026: a typed symbol says what it is (wenart.levels.outdoor.type_site_decor)
                not_built.append({"id": item.get("id"), "kind": item.get("kind"),
                                  **({"inferred_as": item["inferred_as"]} if item.get("inferred_as") else {}),
                                  "reason": item.get("type_reason") or f"site decor of kind {item.get('kind')!r} is "
                                                                       f"not built (no model)"})
        for item in site.get("openings") or []:
            if isinstance(item, dict):
                not_built.append({"id": item.get("id"), "kind": "site_opening",
                                  "reason": "gates in the plot walls are not built (the wall is closed)"})
        for a in site.get("areas") or []:            # label records (build: false, §1.6b row 12)
            if isinstance(a, dict):
                # 30 Oct 2026 (UL129): the reason names the surface that holds the label, or says none does
                holder = label_holder(site, a)
                not_built.append({"id": a.get("id"), "kind": f"area:{a.get('kind')}", "held_by": holder,
                                  "reason": (f"exterior label: its surface is the drawn {holder} (built)" if holder
                                             else "exterior label: no drawn paving, parking, grass or pool holds it "
                                                  "(nothing built for it)")})
    else:
        not_built.append({"id": None, "kind": "site", "reason": "brief site: ground (the ground plane and the "
                                                                "light wells only)"})
    inferred = None
    drawn_trees = any(t.get("kind") == "tree" for t in trees)
    # 11 Oct 2026 (real04): the other buildings on the plot (the ground has a hole for each) and the drawn pools.
    from wenart.blender import copies as CP
    copy_holes = [geom2d.ccw(fp) for fp in CP.footprints(building)]
    pools = []
    if mode == "full":
        for k, pool in enumerate(_built(site.get("pools"))):
            poly = geom2d.ccw(pool.get("polygon") or [])
            if len(poly) >= 3:
                depth = float(((pool.get("depth") or {}).get("value")) or POOL_DEPTH_M)
                pools.append({"id": str(pool.get("id") or f"pool_{k + 1:03d}"), "polygon": poly, "depth": depth,
                              "evidence": pool.get("evidence") or [], "deck_z": None})
                if ((pool.get("depth") or {}).get("method")) in (None, "assumed"):
                    assumed.append({"field": f"pool:{pools[-1]['id']}:depth", "value": depth,
                                    "reason": "no pool section drawn: the depth is assumed"})
    # Milestone 13 (T6): hedges (rows of tree symbols), platforms (one level per terrace / pool / parking), species.
    hedges: list[dict] = []
    pfs: list[dict] = []
    species: dict = {}
    if mode == "full":
        hedges, taken = hedges_of(building, climate["climate"], detect=levers["hedge"])
        if taken:
            trees = [t for t in trees if str(t.get("id")) not in taken]
        for h in hedges:
            assumed.append({"field": f"hedge:{h['id']}", "value": [h["height_m"], h["species"]],
                            "reason": h["reason"] + f"; species {h['species']} "
                                      f"({'inferred' if h.get('species_inferred') else 'named'})"})
        if levers["platforms"]:
            pfs = platforms(site, terrain, keep_out=[geom2d.ccw(outline)] + copy_holes,
                            facades=facade_openings(building, levels, outline, outlines),
                            band_keep=hedge_keep_out(hedges), outlines=outlines,
                            guard_walls=[w for w in building.get("walls") or [] if w.get("guard_of")])
            # 28 Oct 2026: the platforms' banks are part of the ground from here on (grading.graded_terrain)
            terrain = GR.graded_terrain(terrain, pfs)
            for row in terrain.get("grading") or []:
                bank = next(e for pf in pfs for e in pf.get("embankments") or []
                            if e["platform"] == row["platform"] and e["edge"] == row["edge"])
                assumed.append({"field": f"bank:{row['platform']}:{row['edge']}", "value": [row["finish"],
                                round(1.0 / row["slope"], 1)], "reason": bank["reason"]})
            wells, gone = wells_on_platforms(wells, pfs)
            for w in gone:
                assumed[:] = [a for a in assumed if a.get("field") != f"light_well:{w['opening_id']}"]
                assumed.append({"field": f"light_well:{w['opening_id']}", "value": None, "reason": w["dropped_reason"]})
            by_pool = {pid: pf for pf in pfs for pid in pf["pools"]}
            for pool in pools:
                if pool["id"] in by_pool:
                    pool["deck_z"] = by_pool[pool["id"]]["z"]
                    pool["platform_id"] = by_pool[pool["id"]]["id"]
            by_area = {pf["id"]: pf for pf in pfs}
            for a in areas:
                if a.get("id") in by_area:
                    a["platform_id"] = a["id"]
            for pf in pfs:
                assumed.append({"field": f"platform:{pf['id']}", "value": pf["z"], "reason": pf["reason"]})
    # 30 Nov 2026 (round 5c-A, A4): every platform the building JSON plans is built or listed as skipped with its reason
    planned_pfs = [p for p in site.get("platforms") or [] if isinstance(p, dict) and p.get("id") is not None]
    if mode == "full" and levers["platforms"]:
        pcheck = platform_check(planned_pfs, pfs, [geom2d.ccw(outline)] + copy_holes if len(outline) >= 3
                                else copy_holes)
    else:
        why = "brief site: ground (no platforms are built)" if mode != "full" else "the platforms lever is off"
        pcheck = {"rule": PLATFORM_CHECK_RULE, "planned": len(planned_pfs), "built": 0, "kept": [], "added": [],
                  "changed": [], "skipped": [{"id": str(p["id"]), "kind": "platform", "platform_kind": p.get("kind"),
                                              "reason": f"planned platform {p['id']} not built: {why} "
                                                        f"({PLATFORM_CHECK_RULE})"} for p in planned_pfs]}
    not_built.extend(pcheck["skipped"])
    if pcheck["skipped"] or pcheck["added"] or pcheck["changed"]:
        warnings.append(f"site platforms: {pcheck['planned']} planned in the building, {pcheck['built']} planned by the "
                        f"build: {len(pcheck['kept'])} kept, {len(pcheck['skipped'])} skipped, "
                        f"{len(pcheck['added'])} added, {len(pcheck['changed'])} at another level "
                        f"({PLATFORM_CHECK_RULE})")
    # 30 Oct 2026 (lesson UL162): the streets outside the plot (with_outside_roads, above)
    areas += roads["areas"]
    for a in list(roads["areas"]) + list(roads["links"]):
        assumed.append({"field": f"road:{a['id']}", "value": a.get("kind") or "drive", "reason": a["reason"]})
    aprons, glazing_runs = [], []
    if mode == "full" and wells:
        # 30 Oct 2026 (lesson UL142): a light well's paving runs the whole glazing run of its facade
        aprons, glazing_runs = facade_aprons(building, levels, outline, outlines, wells, pfs)
        for a in aprons:
            assumed.append({"field": f"apron:{a['id']}", "value": a["opening_ids"], "reason": a["reason"]})
    if mode == "full" and options is not None:
        # 26 Oct 2026: after the platforms: a door onto a labelled outdoor space takes the space's steps and path
        # 30 Oct 2026 (lesson UL129): the other buildings and the surfaces a path may arrive at
        stops = [{"kind": "building", "id": f"building copy {k + 1}", "polygon": h} for k, h in enumerate(copy_holes)]
        stops += [{"kind": "surface", "id": pf["id"], "polygon": pf["polygon"], "road": pf.get("kind") in ROAD_KINDS}
                  for pf in ground_platforms(pfs) if not pf.get("elevated") and len(pf.get("polygon") or []) >= 3]
        inferred = inferred_site(building, levels, terrain, outline, outlines, plot, plot_src, options, drawn_trees,
                                 spaces=[pf for pf in pfs if pf.get("space")], stops=stops, street=street, main=main)
        inferred["streets"] = streets
        if inferred.get("pads"):
            # 30 Oct 2026 (lesson UL203): the ground at a step up into the house lies at its landing and falls away
            terrain = dict(terrain, grading=list(terrain.get("grading") or []) + list(inferred["pads"]))
        assumed += inferred["assumed"]
        warnings += inferred["warnings"]           # fix round after P4b: fewer inferred trees than asked
        for p in inferred["paths"]:
            if p.get("areas"):                       # looks round L3: a routed path is straight legs and corner landings
                areas.extend(dict(a) for a in p["areas"])
                continue
            areas.append({"id": f"path_{'_'.join(p['opening_ids'])}", "kind": "path", "polygon": p["polygon"],
                          "z": None, "material": None, "colour": None, "source": "assumed", "area_id": None,
                          "lift": PAVING_LIFT, "inferred": True})
        for t in inferred["trees"]:
            trees.append(t)
            assumed.append({"field": f"tree:{t['id']}", "value": t["center"], "reason": t["reason"]})
    if trees:
        # 27 Nov 2026 (audit fix round 4): no site tree stands inside the building's cover (its footprint, a roof's
        # outline, an upper terrace), drawn or inferred; each dropped tree is listed
        trees, gone = trees_clear_of_cover(trees, building_cover(building, outline, outlines),
                                           open_to_sky(building))
        for t in gone:
            not_built.append({"id": t.get("id"), "kind": "tree", "reason": t["dropped_reason"]})
            assumed.append({"field": f"tree:{t.get('id')}", "value": None, "reason": t["dropped_reason"]})
            warnings.append(t["dropped_reason"])
        for t in trees:
            if t.get("review"):
                warnings.append(t["review"])
    if mode == "full":
        if hedges:                                   # fix round after P3: every hull on its planting side
            hedges, fit_assumed = fit_hedges(hedges, pfs, [geom2d.ccw(outline)] + copy_holes)
            assumed += fit_assumed
        if pfs:
            # 28 Oct 2026 (user on real04: bare concrete boxes stacked like stairs): every terrace tier and planted
            # bank is a planted bed, clear of the flights, hedges, paths and the drawn plants (grading.tier_plants)
            gz = (lambda x, y: ground_z(terrain, x, y))
            avoid = [fl["footprint"] for fl in (GR.down_flight(pf, gz) for pf in pfs) if fl is not None]
            avoid += [pf["flight"]["footprint"] for pf in pfs if pf.get("flight")]
            avoid += [p for h in hedges for p in _hedge_footprints(h)]
            avoid += [a["polygon"] for a in areas if a.get("kind") == "path"]
            avoid += [disc_polygon(t["center"], max(0.3, max(float(v) for v in (t.get("size") or [1.0, 1.0])[:2])) / 2.0)
                      for t in trees if t.get("center")]
            for p in GR.tier_plants(pfs, avoid=avoid, existing=trees):
                trees.append(p)
                assumed.append({"field": f"plant:{p['id']}", "value": p["center"], "reason": p["reason"]})
        for t in trees:
            parts = tree_parts(t, terrain, climate["climate"])
            species[str(t.get("id"))] = {"species": parts["species"], "size_class": parts["size_class"],
                                        "height_m": parts["height"], "inferred": parts["species_inferred"]}
    if climate.get("inferred"):
        assumed.append({"field": "climate", "value": climate["climate"], "reason": f"{climate['source']} "
                        f"(inferred; the species of trees and hedges follow it): {', '.join(climate['evidence'])}"})
    near_extent = ground_extent(outline, plot, MARGIN_M)
    # 2 Nov 2026 (user request): a neighbouring house on each fenced neighbour plot (neighbour_houses; site context,
    # inferred), never on our plot or on a tree, with the context lever
    houses = {"houses": [], "skipped": [], "reason": None}
    nbs = roads.get("neighbours") or []
    if mode == "full" and levers.get("sky") and nbs and neighbour_houses_on():
        own = plot if len(plot or []) >= 3 else (inferred_plot(outline) if len(outline) >= 3 else [])
        keep_out = ([geom2d.ccw(own)] if len(own) >= 3 else []) + [geom2d.ccw(outline)] + list(copy_holes)
        crowns = [disc_polygon(t["center"], max(0.3, max(float(v) for v in (t.get("size") or [1.0, 1.0])[:2])) / 2.0)
                  for t in trees if t.get("center")]
        houses = neighbour_houses(nbs, terrain, keep_out=keep_out, avoid=crowns, view_free=free,
                                  own_storeys=own_storeys_of(levels, default_z), climate=climate["climate"],
                                  family=(options or {}).get("style_family"),
                                  roof_context=neighbour_roof_context(building))
        # review pass 1 of looks round L8 (F7): the street the scene was built with (a view changed a house)
        houses = apply_neighbour_relax(houses, ((building.get("site") or {}) if isinstance(building, dict) else {})
                                       .get("neighbour_houses_relaxed"))
        for h in houses["houses"]:
            assumed.append({"field": f"neighbour_house:{h['id']}", "value": h["footprint"], "reason": h["reason"]})
        for s in houses["skipped"]:
            assumed.append({"field": f"neighbour_house:{s['plot']}", "value": None,
                            "reason": f"no neighbouring house on {s['plot']}: {s['reason']} (site context; inferred)"})
    context = None
    if mode == "full" and levers.get("sky"):
        # 26 Oct 2026 (real06's "flat grey void" through the windows): the distant context at the horizon
        context = horizon_context(list(outline) + [p for fp in copy_holes for p in fp], near_extent, terrain,
                                  climate["climate"], building_height(levels, default_z))
        context = clear_context_for_houses(context, houses["houses"])     # 2 Nov 2026: no tree through a house
        assumed.append({"field": "context", "value": context["count"], "reason": context["reason"]})
    return {"mode": mode, "terrain": terrain, "outline": geom2d.ccw(outline), "plot": plot, "plot_source": plot_src,
            "extent": extent, "horizon_m": reach_m, "wells": wells, "plot_walls": plot_walls, "areas": areas, "trees": trees,
            "not_built": not_built, "assumed": assumed, "warnings": warnings, "ground_is_grass": ground_is_grass,
            "inferred": inferred, "copy_holes": copy_holes, "pools": pools, "hedges": hedges, "platforms": pfs,
            "climate": climate, "levers": levers, "near_extent": near_extent, "species": species, "context": context,
            "aprons": aprons, "glazing_runs": glazing_runs, "platform_check": pcheck,
            "main_facade": main,
            # 30 Oct 2026 (lesson UL172): the fenced neighbouring plots (outside_roads)
            "neighbours": roads.get("neighbours") or [],
            # 2 Nov 2026: the neighbouring houses on them (neighbour_houses; site context, inferred)
            "neighbour_houses": houses,
            # 30 Oct 2026 (lesson UL196): the street section's kerbs, edgings, centre-line dashes and lamps
            "streets": roads.get("streets") or {}}


# The look of each built area kind (exterior.resolve_looks slots) when the area names no material of its own.
AREA_LOOKS = {"grass": "garden", "paving": "paving", "parking": "paving", "path": "paving"}


def area_look(area: dict, looks: dict) -> dict:
    """The look of a built site area (pure): its own drawn ``material`` / ``colour`` (documents), else the
    resolved look of its kind (``AREA_LOOKS``)."""
    if area.get("material"):
        return {"material": area["material"], "colour": area.get("colour"), "source": "documents",
                "assumed": False, "reason": f"site {area['kind']} {area.get('id')}: drawn material"}
    return looks[AREA_LOOKS.get(area["kind"], "paving")]


# Milestone 13 (T6): the object kinds of the new site parts. ``common.KINDS`` (the closed list of object kinds) and
# ``schemas.WHOLE_BUILDING_KINDS`` (the scene-manifest schema's kinds) both list them since round 2; until both do,
# a part takes the nearest Milestone 10-12 kind (``site_kind``) and says its own in ``site_part``, so a built manifest
# always validates.
SITE_KINDS = {"platform": ("site_platform", "site_area"), "hedge": ("site_hedge", "site_boundary"),
              "grass": ("site_grass", "site_decor"), "haze": ("atmosphere", "site_decor"), "backdrop": ("terrain", "terrain")}


def site_kind(part: str) -> str:
    """The manifest kind of a Milestone 13 site part: its own name when ``common.KINDS`` and the scene-manifest
    schema (``schemas.WHOLE_BUILDING_KINDS``) both know it, else the fallback (``SITE_KINDS``)."""
    from wenart.blender import common, schemas

    own, fallback = SITE_KINDS[part]
    return own if own in common.KINDS and own in schemas.WHOLE_BUILDING_KINDS else fallback


PLATFORM_LOOKS = {"slab": {"terrace": "paving", "pool": "paving", "parking": "paving", "path": "paving"},
                  "wall": ("concrete_exposed", None, "retaining wall: exposed concrete (not drawn)"),
                  "kerb": ("concrete_exposed", None, "kerb: concrete (not drawn)"),
                  "steps": None, "railing": None}
# 27 Oct 2026 (real06, user: "Veranda still not looks like a veranda"; the renders: its floor and the balcony's were the
# garden paving, concrete slabs with grass in the joints, even 3 m up on the balcony, and the undersides of the
# veranda's roof and of the balcony over it bare concrete): a labelled outdoor space (``space_platform``) gets the
# floor of its kind (``OUTDOOR_FLOOR_LOOKS``: a veranda, porch, deck or pergola a wood deck; a balcony, terrace,
# loggia or patio stone tiles; never the garden paving, never anything green above the ground) unless the documents or
# the style name one (``material``); the underside of its cover and of a raised outdoor floor (faces whose normal points
# down, ``SOFFIT_NORMAL_Z``) is a ceiling of wood boards (``OUTDOOR_SOFFIT_LOOK``), as a designer finishes a veranda.
OUTDOOR_FLOOR_LOOKS = {"veranda": "decking", "porch": "decking", "deck": "decking", "pergola": "decking",
                       "balcony": "paving_stone", "terrace": "paving_stone", "loggia": "paving_stone",
                       "patio": "paving_stone", "winter_garden": "paving_stone", "courtyard": "paving_stone"}
OUTDOOR_FLOOR_DEFAULT = "paving_stone"
OUTDOOR_SOFFIT_LOOK = ("wood_oak_natural", None, "the underside of an outdoor cover or a raised outdoor floor: a "
                       "ceiling of wood boards (assumed)")
SOFFIT_NORMAL_Z = -0.7               # a face whose unit normal points down this much is an underside


def outdoor_floor_look(pf: dict) -> Optional[dict]:
    """The floor look of a labelled outdoor space's platform (pure; the comment above): ``{"material", "colour",
    "source", "assumed", "reason"}``, None for another platform or one whose ``material`` the documents or the style
    name."""
    if pf.get("source") != "outdoor_space" or pf.get("material"):
        return None
    kind = str((pf.get("space") or {}).get("kind") or "").lower()
    slug = OUTDOOR_FLOOR_LOOKS.get(kind, OUTDOOR_FLOOR_DEFAULT)
    return {"material": slug, "colour": None, "source": "build", "assumed": True,
            "reason": f"the floor of a {kind or 'outdoor space'}: {slug.replace('_', ' ')} (not the garden paving; "
                      f"assumed, nothing drawn)"}


# 30 Oct 2026 (lesson UL209, user on real06's front: "not elegant": the lower roof's edge showed the roof tiles'
# texture as a rough, streaky dark fascia): a cover's edge faces are its fascia, in the beams' finish; its top keeps the
# covering and its underside the soffit's boards (``cover_face_slots``)
FASCIA_NORMAL_Z = 0.5


def cover_face_slots(verts, faces) -> list[int]:
    """The material slot of each face of a cover's roof slab (pure; lesson UL209): 0 its top (the covering), 1 an
    underside (``down_faces``: the soffit), 2 an edge face (normal within ``FASCIA_NORMAL_Z`` of horizontal: the
    fascia)."""
    out = []
    for f, down in zip(faces, down_faces(verts, faces)):
        if down:
            out.append(1)
            continue
        nx = ny = nz = 0.0
        k = len(f)
        for i in range(k):
            x0, y0, z0 = verts[f[i]]
            x1, y1, z1 = verts[f[(i + 1) % k]]
            nx += (y0 - y1) * (z0 + z1)
            ny += (z0 - z1) * (x0 + x1)
            nz += (x0 - x1) * (y0 + y1)
        n = math.sqrt(nx * nx + ny * ny + nz * nz)
        out.append(2 if n > 1e-12 and abs(nz / n) < FASCIA_NORMAL_Z else 0)
    return out


def down_faces(verts, faces) -> list[int]:
    """The material slot of each face (pure): 1 for a face whose unit normal's z is under ``SOFFIT_NORMAL_Z`` (an
    underside), else 0 (Newell's normal of the face's polygon)."""
    out = []
    for f in faces:
        nx = ny = nz = 0.0
        k = len(f)
        for i in range(k):
            x0, y0, z0 = verts[f[i]]
            x1, y1, z1 = verts[f[(i + 1) % k]]
            nx += (y0 - y1) * (z0 + z1)
            ny += (z0 - z1) * (x0 + x1)
            nz += (x0 - x1) * (y0 + y1)
        n = math.sqrt(nx * nx + ny * ny + nz * nz)
        out.append(1 if n > 1e-12 and nz / n < SOFFIT_NORMAL_Z else 0)
    return out


# Fix round after P3 (16-17 Oct 2026). What: the slugs the site builder puts on by itself when no look names one: the
# railing and the fence of the inferred boundary, the neutral concrete of a retaining wall whose concrete_exposed
# resolved to the facade material. Why: P3's real04 retaining, terrace and pool walls were flat boxes (concrete_exposed
# names Poly Haven concrete_wall_001, which the assets stage never fetched: the style names none of these). How:
# exterior.build_finish_slugs lists these with PLATFORM_LOOKS, so wenart.assets.fetch fetches their texture sets and
# build.referenced_asset_ids follows them; build_site reads the slugs from here.
SITE_FALLBACK_LOOKS = {"railing": "painted_metal_white", "fence": "wood_cladding", "retaining": "concrete"}


def terrain_record(terrain: dict) -> dict:
    """The scene manifest's terrain block of a terrain model (pure; round 3): a ``terrain_model`` result carries
    ``kind``, ``z``, ``sides``, the north and ``changes``; a bare record (``{kind, z}`` of a test or a caller, or a
    planar / tin record with its ``surface`` and no ``sides``) gets empty ``sides`` and ``changes`` and no north,
    never a KeyError (pod P1: tests/gpu/test_m13_site.py::test_hedge_tree_sources_and_pool_in_blender raised
    ``KeyError: 'sides'`` in ``build_site``)."""
    zs = terrain.get("z") if isinstance(terrain.get("z"), dict) else {}
    return {"kind": terrain.get("kind") or "flat", "z": {k: round(float(v), 4) for k, v in zs.items()},
            "sides": list(terrain.get("sides") or []), "north_deg": terrain.get("north_deg"),
            "north_source": terrain.get("north_source"), "changes": list(terrain.get("changes") or [])}


# Fix round part 2 (17 Oct 2026; review of part 1). What: the lawn relief (``vegetation.lawn_relief``, down only since
# part 1) leaves the ground at its level under and around everything that stands on the terrain: ``relief_keep``
# lists those footprints for ``build_site`` (the ground's holes, the draped areas, the sloped platforms, the inferred
# entrance steps, every tree, shrub and hedge). Why: measured in the bpy 5.2.2 module on a sloped synthetic site, the
# relief lowered the lawn 1.8 cm on average (up to 3.4 cm) under the draped path and parking, which kept their level
# (2.1 cm mean gap with no edge under them), and under the shrubs and trees (bases 2.6-2.8 cm in the air). How: pure
# polygons (trees as ``disc_polygon``); ``vegetation.relief_weights`` keeps every ground vertex within
# ``vegetation.relief_reach`` of one level (the margin plus a ground cell's diagonal); the grass surface gets the same
# polygons and reach on the ground's grid, and the relief only where the ground got one.
RELIEF_KEEP_TREE_BASE_M = 0.75      # a tree's footprint for the relief: the trunk with its root flare (assumed)
RELIEF_KEEP_DISC_SIDES = 12


def disc_polygon(center: Sequence[float], radius: float, sides: int = RELIEF_KEEP_DISC_SIDES
                 ) -> list[tuple[float, float]]:
    """A regular polygon around the circle of ``radius`` at ``center`` (pure; its edges touch the circle), ccw."""
    n = max(3, int(sides))
    r = max(0.0, float(radius)) / math.cos(math.pi / n)
    cx, cy = float(center[0]), float(center[1])
    return [(cx + r * math.cos(2.0 * math.pi * k / n), cy + r * math.sin(2.0 * math.pi * k / n)) for k in range(n)]


def ground_holes(plan: dict) -> list:
    """The holes of the ground mesh (pure; ``build_site``): the building's outline, the light wells, the other
    buildings (``copy_holes``), the pools no platform holds and every platform with a flat slab (never a roof only: a canopy or a roof surface has no
    slab, the ground stays under it; round S7)."""
    pfs = list(plan.get("platforms") or [])
    pooled = {pid for pf in pfs for pid in pf.get("pools") or []}
    terrain = GR.plan_terrain(plan)
    # 28 Oct 2026: the flights down (their treads, cheeks and foot landing: no grass between the treads) and the
    # graded paths (level across, their edges hold the ground) are holes too (grading.down_flight, graded_paths)
    downs = []
    if terrain is not None:
        gz = (lambda x, y: ground_z(terrain, x, y))
        downs = [fl["footprint"] for fl in (GR.down_flight(pf, gz) for pf in pfs
                                            if pf.get("steps_edge") not in (pf.get("shared_edges") or []))
                 if fl is not None]
    return [plan["outline"]] + [w["polygon"] for w in plan.get("wells") or []] + list(plan.get("copy_holes") or []) \
        + [p["polygon"] for p in plan.get("pools") or [] if p["id"] not in pooled] \
        + [pf["polygon"] for pf in ground_platforms(pfs) if not pf.get("sloped")] \
        + [fl["footprint"] for fl in (up_flight(pf, plan.get("terrain")) for pf in pfs) if fl is not None] \
        + downs + [geom2d.ccw(r["polygon"]) for r in GR.graded_paths(plan) if r.get("graded")] \
        + [geom2d.ccw(ld["polygon"]) for ld in GR.entrance_landings(plan)]          # UL203: the landings at grade


def hedge_records(plan: dict, levers: Optional[dict] = None) -> list[dict]:
    """The hedges ``build_site`` builds (pure): the plan's hedge rows (``hedges_of`` fitted by ``fit_hedges``) and,
    with the ``hedge`` lever and an inferred site, a low hedge on every inferred boundary segment of kind ``hedge``
    (Milestone 11 E11, Milestone 13 T6)."""
    levers = levers if levers is not None else (plan.get("levers") or site_levers())
    out = list(plan.get("hedges") or [])
    inferred = plan.get("inferred")
    if inferred and levers.get("hedge"):
        segs = [seg for seg in inferred["boundary"] if seg["kind"] == "hedge"]
        for k, seg in enumerate(segs):
            out.append({"id": f"boundary_hedge_{k + 1:02d}", "polyline": [list(seg["start"]), list(seg["end"])],
                        "width_m": INFERRED["hedge_thickness"], "height_m": INFERRED["hedge_height"],
                        "height_class": "low", "species": species_for("low", (plan.get("climate") or {}).get(
                            "climate", "temperate"), kind="hedge"), "species_inferred": True, "inferred": True,
                        "evidence": [], "source": "inferred_boundary", "symbol_ids": [],
                        "reason": "no site plan: a low hedge on the inferred plot boundary (inferred)"})
    return out


def _hedge_footprints(hedge: dict) -> list[list[tuple[float, float]]]:
    """One rectangle per polyline segment of a hedge: half its width to each side, half its width past each end
    (``hedge_parts`` overlaps its steps by the width)."""
    pts = [(float(x), float(y)) for x, y in hedge.get("polyline") or []]
    hw = float(hedge.get("width_m") or 0.0) / 2.0
    out = []
    for a, b in zip(pts, pts[1:]):
        length = G.distance(a, b)
        if length < 0.05:
            continue
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        nx, ny = -uy * hw, ux * hw
        a0, b0 = (a[0] - ux * hw, a[1] - uy * hw), (b[0] + ux * hw, b[1] + uy * hw)
        out.append(geom2d.ccw([(a0[0] - nx, a0[1] - ny), (b0[0] - nx, b0[1] - ny), (b0[0] + nx, b0[1] + ny),
                               (a0[0] + nx, a0[1] + ny)]))
    return out


def relief_keep(plan: dict, hedges: Optional[Sequence[dict]] = None) -> list[dict]:
    """The places the lawn relief leaves at the ground's level (pure; fix round part 2, 17 Oct 2026):
    ``[{"kind", "id", "polygon"}]`` of kind ``hole`` (``ground_holes``), ``area`` (the draped areas: paths, paving,
    parking and grass without a platform), ``sloped_platform``, ``steps`` (the inferred entrance steps' landings,
    flights, cheek walls and ramps), ``shrub`` (a shrub's or bush's drawn crown), ``tree`` (``RELIEF_KEEP_TREE_BASE_M``
    around the trunk) and ``hedge`` (``_hedge_footprints``). ``hedges``: the hedges ``build_site`` builds (default
    ``hedge_records``)."""
    out: list[dict] = []
    for k, hole in enumerate(ground_holes(plan)):
        out.append({"kind": "hole", "id": f"hole_{k}", "polygon": [tuple(map(float, q[:2])) for q in hole]})
    for a in plan.get("areas") or []:
        if not a.get("platform_id") and len(a.get("polygon") or []) >= 3:
            out.append({"kind": "area", "id": a.get("id"), "polygon": [tuple(map(float, q[:2])) for q in a["polygon"]]})
    for a in plan.get("aprons") or []:                # 30 Oct 2026 (UL142): draped like the paved areas
        out.append({"kind": "area", "id": a.get("id"), "polygon": [tuple(map(float, q[:2])) for q in a["polygon"]]})
    for pf in plan.get("platforms") or []:
        if pf.get("sloped") and len(pf.get("polygon") or []) >= 3:
            out.append({"kind": "sloped_platform", "id": pf.get("id"),
                        "polygon": [tuple(map(float, q[:2])) for q in pf["polygon"]]})
    for st in (plan.get("inferred") or {}).get("steps") or []:
        polys = [b["polygon"] for b in list(st.get("blocks") or []) + list(st.get("cheeks") or [])]
        if st.get("ramp"):
            polys.append(st["ramp"]["polygon"])
        for poly in polys:
            if len(poly) >= 3:
                out.append({"kind": "steps", "id": st.get("opening_id"),
                            "polygon": [tuple(map(float, q[:2])) for q in poly]})
    for item in plan.get("trees") or []:
        size = [float(v) for v in (item.get("size") or [1.0, 1.0])[:2]]
        dia = max(0.3, max(size))
        _h, cls = tree_height(dia / 2.0)
        shrub = item.get("kind") == "plant" or cls == "shrub"
        radius = dia / 2.0 if shrub else RELIEF_KEEP_TREE_BASE_M
        out.append({"kind": "shrub" if shrub else "tree", "id": item.get("id"),
                    "polygon": disc_polygon(item["center"], radius)})
    for h in hedge_records(plan) if hedges is None else hedges:
        for poly in _hedge_footprints(h):
            out.append({"kind": "hedge", "id": h.get("id"), "polygon": poly})
    # 1 Nov 2026 (UL248, UL249): the landscape's beds and planting steps (wenart.blender.landscape) meet the lawn at the
    # ground's level
    from wenart.blender import landscape as LS
    for k, poly in enumerate(LS.ground_holes(plan)):
        out.append({"kind": "bed", "id": f"bed_{k}", "polygon": poly})
    return out


def build_site(plan: dict, collection, looks: dict, make_material, manifest_objects: list, assumed: list,
               glass=None) -> dict:
    """The site objects of ``site_plan``: the ground (kind ``terrain``), ``lightwell_<opening>`` (kind
    ``light_well``), the plot walls (``site_wall``, their ids), the areas (``site_area``, their ids) and
    ``tree_<id>`` (``site_decor``). ``looks``: the resolved looks (``exterior.resolve_looks``: ``garden``, ``paving``,
    ``plot_wall``, ``light_well``, ``bark``, ``foliage``, ``ground``); ``make_material(look)`` gives the Blender
    material. Returns the summary for the scene manifest (with the build's terrain changes for basement doors and
    the light wells).

    Milestone 13 (T6, under the ``levers`` of the plan): ``ground_backdrop`` (kind ``terrain``: the rising ring
    to the horizon) and ``haze`` (kind ``atmosphere``: the closed hollow volume) with the ``sky`` lever;
    ``platform_<id>_<part>`` (kind ``site_platform``: slab, wall, kerb, steps, railing) with ``platforms``;
    ``<pool>_basin`` / ``_water`` / ``_coping`` (kind ``site_pool``; the coping and the rippled, absorbing water
    with ``pools``); ``hedge_<id>`` (kind ``site_hedge``: the leaf-card hedge of ``vegetation.hedge_object``, its
    box core when the vegetation module cannot build it) with ``hedge``, the inferred boundary hedge the same way;
    every tree through ``vegetation.tree_object`` (a Poly Haven instance near the cameras with ``instances``, a
    Sapling tree with ``sapling``, else the leaf-card tree; never the Milestone 12 ellipsoid) and the near-camera
    grass (``vegetation.grass_patch``) with ``instances``. Every object's manifest entry says which source built it
    (``veg_method``, ``asset``, ``licence``) and the species (``inferred``).

    26 Oct 2026 (real06): with the ``sky`` lever, ``context_trees`` (kind ``site_decor``, ``site_part`` context: the
    plan's ``context``, ``build_context``) and ``summary["context"]``; ``summary["inferred"]["trees_placed"]`` says
    where each inferred tree stands, by which pass and which windows see it."""
    from wenart.blender import common
    from wenart.blender import vegetation as VG

    # 28 Oct 2026: the plan's terrain with its platforms' banks (grading.plan_terrain; site_plan grades it already)
    terrain = GR.plan_terrain(plan)
    levers = plan.get("levers") or site_levers()
    pfs = [pf for pf in plan.get("platforms") or []]
    from wenart.blender import landscape as LS
    # 1 Nov 2026 (UL248, UL249): the landscape's beds and planting steps are cut from the lawn (each is built in place)
    holes = ground_holes(plan) + LS.ground_holes(plan)
    # the hedges (drawn rows and the inferred boundary) before the ground: the lawn relief keeps their footprints
    hedge_recs = hedge_records(plan, levers)
    summary = {"built": True, "mode": plan["mode"], "objects": [],
               "reason": f"brief site: {plan['mode']} (docs/milestone10.md §3.2 item 5)",
               "terrain": terrain_record(terrain),
        "light_wells": [{"opening_id": w["opening_id"], "level_id": w["level_id"], "source": w["source"],
                         "floor_z": round(w["floor_z"], 4), "top_z": round(w["top_z"], 4), "reason": w["reason"],
                         **({"kind": w["kind"], "inferred": True, "opening_ids": w["opening_ids"]}
                            if w.get("kind") == "front_court" else {})}
                        for w in plan["wells"]],
        "plot_source": plan["plot_source"], "not_built": list(plan["not_built"]), "warnings": plan["warnings"],
        "levers": dict(levers), "climate": plan.get("climate"), "hedges": [], "platforms": [], "vegetation": [],
        "platform_check": plan.get("platform_check")}

    def entry(name, wid, kind, mat, status, extra):
        manifest_objects.append({"name": name, "wenart_id": wid, "kind": kind, "status": status, "level_id": None,
                                 "element_id": wid, "evidence": [], "material": mat.name if mat else None,
                                 "textured": False, "pass_index": None, **extra})
        summary["objects"].append(name)

    use_garden = bool(plan["ground_is_grass"] or plan["mode"] == "full")
    ground_look = looks["garden"] if use_garden else looks["ground"]
    if use_garden:
        # 1 Nov 2026 (lesson UL248, real04 run 20261031-194116-full: the agent's ground slot paving_stone paved the
        # whole terrain, its front bank a ramp of slabs): the terrain is never paved (landscape.terrain_look)
        ground_look, terrain_note = LS.terrain_look(ground_look)
        if terrain_note:
            summary["warnings"].append(terrain_note)
        summary["terrain_finish"] = {"material": ground_look.get("material"), "source": ground_look.get("source"),
                                     "replaced": ground_look.get("replaced"), "reason": terrain_note
                                     or "the garden look (a soft finish: the terrain is never paved)"}
    ground_mat = make_material(ground_look)
    lawn = None
    if use_garden:
        # round 3 (P1: the lawn rendered as a flat saturated green): tiling at 1-2 m, an albedo variation, a bump;
        # 27 Oct 2026: with ``site: full``, field-scale patches beyond the lawn by the house (``VG.LAWN_FIELDS``)
        bx0, by0, bx1, by1 = G.bbox([tuple(p[:2]) for p in plan["outline"]]) if plan.get("outline") else (0, 0, 0, 0)
        try:
            lawn = VG.lawn_material(ground_mat, fields_centre=((bx0 + bx1) / 2.0, (by0 + by1) / 2.0)
                                    if plan["mode"] == "full" else None,
                                    climate=(plan.get("climate") or {}).get("climate", "temperate"))
        except Exception as exc:  # noqa: BLE001 - the ground keeps its plain material; the reason is recorded
            lawn = {"applied": False, "reason": f"{type(exc).__name__}: {exc}"}
    verts, faces = draped_faces(plan["extent"], holes, terrain)
    ob = common.new_mesh_object("ground", verts, faces, collection=collection, wenart_id="ground", kind="terrain",
                                status="assumed", materials=[ground_mat])
    ob.pass_index = TERRAIN_PASS_INDEX             # looks round L1: only the terrain can be a lawn bank
    zs = [v[2] for v in verts] or [0.0]
    entry(ob.name, "ground", "terrain", ground_mat, "assumed",
          {"assumed": {"extent": [list(p) for p in plan["extent"]], "terrain": terrain.get("kind"),
                       "reason": "ground plane around the building (the levels per side as drawn, the rest assumed)"},
           "z_range": [round(min(zs), 4), round(max(zs), 4)], "look_source": ground_look.get("source"),
           "lawn": lawn})
    summary["lawn"] = lawn
    keep: list = []
    if levers.get("instances") and plan["mode"] == "full":
        # the far lawn: a gentle displacement (no blades); down only, its edges kept; fix round part 2: level under
        # and around everything that stands on the terrain (relief_keep)
        keep = relief_keep(plan, hedge_recs)
        rec = VG.lawn_relief(ob, keep=[k["polygon"] for k in keep], reach=VG.relief_reach(grid_step(plan["extent"])))
        kinds: dict = {}
        for k in keep:
            kinds[k["kind"]] = kinds.get(k["kind"], 0) + 1
        summary["lawn_relief"] = dict(rec or {}, range_m=list(VG.relief_range()), edges_kept=True, keep=kinds)
    # 30 Oct 2026 (lesson UL172): the fences of the neighbouring plots, their gates towards the road
    nbs = (plan.get("neighbours") or []) if plan["mode"] == "full" else []
    if nbs:
        look = looks.get("fence") or {"material": SITE_FALLBACK_LOOKS["fence"], "colour": None}
        fmat = make_material(look)
        # 30 Oct 2026 (lesson UL196): a real garden fence of posts, horizontal boards and a cap, a framed gate
        v, f = geom2d.merge([fence_product_parts(seg, terrain)[:2] for nb in nbs for seg in nb["fence"]])
        ob = common.new_mesh_object("neighbour_fences", v, f, collection=collection, wenart_id="neighbour_fences",
                                    kind="site_boundary", status="assumed", materials=[fmat])
        gates = sum(1 for nb in nbs for seg in nb["fence"] if seg.get("kind") == "gate")
        entry(ob.name, "neighbour_fences", "site_boundary", fmat, "assumed",
              {"inferred": True, "boundary_kind": "fence", "fence_product": "board_fence", "plots": [nb["id"] for nb in nbs],
               "segments": sum(len(nb["fence"]) for nb in nbs), "gates": gates,
               "assumed": {"height_m": FENCE["height_m"], "post_every_m": FENCE["post_every_m"],
                           "reason": nbs[0]["reason"] + "; a board fence with a cap and a framed gate (lesson UL196)"}})
        summary["neighbours"] = [{"id": nb["id"], "fence_pieces": len(nb["fence"]),
                                  "gates": sum(1 for s in nb["fence"] if s.get("kind") == "gate")} for nb in nbs]
    # 2 Nov 2026: the neighbouring houses on those plots (neighbour_houses; site context, inferred)
    houses = ((plan.get("neighbour_houses") or {}).get("houses") or []) if plan["mode"] == "full" else []
    if houses:
        summary["neighbour_houses"] = build_neighbour_houses(houses, collection, make_material, entry, glass=glass)
        # looks round L8: what the exterior views changed of these inferred houses (exterior.relax_neighbours), and the
        # plots they left as garden
        summary["neighbour_houses"]["relaxed"] = list((plan.get("neighbour_houses") or {}).get("relaxed") or [])
        summary["neighbour_houses"]["left_as_garden"] = [s_ for s_ in (plan.get("neighbour_houses") or {}).get("skipped") or []
                                                         if s_.get("relaxed")]
        if summary["neighbour_houses"].get("error"):
            summary["warnings"].append(f"neighbouring houses not built: {summary['neighbour_houses']['error']}")
    outer_rect = list(plan["extent"])
    if not is_flat(terrain):                     # 11 Oct 2026 (real04): a sloped ground reaches the horizon too
        sv, sf = skirt_faces(plan["extent"], terrain, plan.get("horizon_m") or HORIZON_M)
        ob = common.new_mesh_object("ground_skirt", sv, sf, collection=collection, wenart_id="ground_skirt",
                                    kind="terrain", status="assumed", materials=[ground_mat])
        ob.pass_index = TERRAIN_PASS_INDEX             # looks round L1: only the terrain can be a lawn bank
        entry(ob.name, "ground_skirt", "terrain", ground_mat, "assumed",
              {"assumed": {"reason": "the ground beyond the sloped ground's rectangle to the horizon, at the ground's "
                                     "level there"}, "look_source": ground_look.get("source")})
        x0, y0 = min(p[0] for p in plan["extent"]), min(p[1] for p in plan["extent"])
        x1, y1 = max(p[0] for p in plan["extent"]), max(p[1] for p in plan["extent"])
        hm = plan.get("horizon_m") or HORIZON_M
        outer_rect = [(x0 - hm, y0 - hm), (x1 + hm, y0 - hm), (x1 + hm, y1 + hm), (x0 - hm, y1 + hm)]
    if levers.get("sky"):
        bv, bf = backdrop_faces(outer_rect, terrain, backdrop_reach_m(outer_rect, (plan.get("context") or {}).get("clear_m")))
        ob = common.new_mesh_object("ground_backdrop", bv, bf, collection=collection, wenart_id="ground_backdrop",
                                    kind="terrain", status="assumed", materials=[ground_mat])
        ob.pass_index = TERRAIN_PASS_INDEX             # looks round L1: only the terrain can be a lawn bank
        entry(ob.name, "ground_backdrop", "terrain", ground_mat, "assumed",
              {"assumed": {"reason": "a rising ground ring to the clip distance: a soft hill line at the horizon "
                                     "(inferred; no context drawn)"}, "inferred": True,
               "look_source": ground_look.get("source")})
        near = plan.get("near_extent") or plan["extent"]
        z_lo = min(ground_z(terrain, x, y) for x, y in near)
        z_hi = max(ground_z(terrain, x, y) for x, y in near) + 15.0
        hv, hf = haze_box(near, (z_lo, z_hi))
        haze_mat = haze_material()
        ob = common.new_mesh_object("haze", hv, hf, collection=collection, wenart_id="haze", kind=site_kind("haze"),
                                    status="assumed", materials=[haze_mat])
        ob.display_type = "WIRE"
        ob.visible_shadow = False
        ob.pass_index = HAZE_PASS_INDEX              # fix round part 3: the render's sky mask knows the shell by it
        entry(ob.name, "haze", site_kind("haze"), haze_mat, "assumed",
              {"site_part": "haze", "pass_index": HAZE_PASS_INDEX,       # fix round part 3: the reserved index
               "assumed": {"reason": "distance haze: a closed hollow mesh volume (Volume Scatter) beyond the near "
                                     "ground, not a World volume (that disables the sun and the sky)",
                           "density_per_m": HAZE["density"], "reach_m": HAZE["reach_m"],
                           "transmittance_over_reach": AERIAL["reach_transmittance"]}, "inferred": True})
        # 26 Oct 2026 (real06's "flat grey void" through the windows): the distant context at the horizon
        if (plan.get("context") or {}).get("trees"):
            summary["context"] = build_context(plan["context"], collection, entry)
            if summary["context"].get("error"):
                summary["warnings"].append(f"horizon context not built: {summary['context']['error']}")
    well_mat = make_material(looks["light_well"])
    for w in plan["wells"]:
        v, f = light_well_faces(w)
        name = f"{'court' if w.get('kind') == 'front_court' else 'lightwell'}_{w['opening_id']}"
        status = "verified" if w["source"] == "drawn" else "assumed"
        ob = common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="light_well",
                                    status=status, materials=[well_mat])
        entry(ob.name, name, "light_well", well_mat, status,
              {"assumed": {} if w["source"] == "drawn" else {"reason": w["reason"]}, "parent": w["opening_id"],
               "z_range": [round(w["floor_z"], 4),
                           round(w["top_z"] + float(w.get("curb", DEFAULTS["light_well_curb"])), 4)],
               **({"well_kind": "front_court", "inferred": True, "opening_ids": w["opening_ids"]}
                  if w.get("kind") == "front_court" else {})})
    # 30 Oct 2026 (lesson UL142): the well's paving runs on along the glazing run, draped on the ground
    summary["aprons"] = []
    for a in plan.get("aprons") or []:
        v, f = draped_faces(a["polygon"], [], terrain, lift=PAVING_LIFT)
        if not f:
            continue
        ob = common.new_mesh_object(a["id"], v, f, collection=collection, wenart_id=a["id"], kind="light_well",
                                    status="assumed", materials=[well_mat])
        entry(ob.name, a["id"], "light_well", well_mat, "assumed",
              {"assumed": {"reason": a["reason"]}, "parent": a["well"], "well_kind": "apron", "inferred": True,
               "opening_ids": a["opening_ids"], "run_ids": a["run_ids"]})
        summary["aprons"].append({"id": a["id"], "opening_ids": a["opening_ids"], "run_ids": a["run_ids"],
                                  "reason": a["reason"]})
    summary["glazing_runs"] = list(plan.get("glazing_runs") or [])
    wall_mat = make_material(looks["plot_wall"]) if plan["plot_walls"] else None
    for wall in plan["plot_walls"]:
        v, f, info = plot_wall_parts(wall, terrain)
        wid = str(wall.get("id") or f"plot_wall_{len(summary['objects'])}")
        ob = common.new_mesh_object(wid, v, f, collection=collection, wenart_id=wid, kind="site_wall",
                                    status="verified", materials=[wall_mat])
        entry(ob.name, wid, "site_wall", wall_mat, "verified",
              {"evidence": wall.get("evidence") or [], "z_range": info["z_range"], "segments": info["segments"],
               "assumed": {"height": info["height"]} if info["height_assumed"] else {}})
        if info["height_assumed"]:
            assumed.append({"object": wid, "field": "height", "value": info["height"],
                            "reason": "plot wall height not drawn"})
    # 28 Oct 2026 (user: "I am not liking this is the only outside flooring"): the outdoor floors by use and style
    # (grading.floor_set: terrace and pool deck, steps and copings, garden path, drive), a drawn material kept; the
    # paths on a slope laid level across, stepped or sloped with their edges (grading.graded_paths)
    floors = GR.floor_set(looks, plan.get("style_family"))
    built_floors: dict = {}
    wall_look = plan.get("wall_look") or GR.wall_look({}, plan.get("style_family"))
    graded = {r["index"]: r for r in GR.graded_paths(plan)}
    walk = GR.walkable(plan)
    gzt = (lambda x, y: ground_z(terrain, x, y))

    def floor_look(area: dict) -> dict:
        use = GR.AREA_USES.get(area["kind"])
        if area.get("material") or use is None:
            return area_look(area, looks)
        return floors[use]

    edge_mats: dict = {}

    def edge_mat(name: str, look: dict):
        if name not in edge_mats:
            edge_mats[name] = make_material(look)
        return edge_mats[name]

    summary["paths"] = []
    for k_area, area in enumerate(plan["areas"]):
        if area.get("platform_id"):
            continue                                  # Milestone 13: built as a platform below
        z = area["z"]
        look = floor_look(area)
        wid = str(area.get("id") or f"{area['kind']}_{len(summary['objects'])}")
        status = "assumed" if area.get("source") == "assumed" else "verified"
        rec = graded.get(k_area)
        if rec is not None and rec.get("graded"):
            meshes = GR.path_meshes(rec, gzt, PLATFORM["below"], walk=[w for w in walk if not _same_poly(
                w, area["polygon"])])
            parts = (("tread", "site_area", look), ("step_edge", "site_steps", floors["steps"]),
                     ("edge_wall", "site_wall", wall_look), ("edging", "site_area", floors["edging"]),
                     ("rail", "site_handrail", looks.get("railing") or {"material": SITE_FALLBACK_LOOKS["railing"],
                                                                        "colour": None}))
            for part, kind, lk in parts:
                if not meshes[part]:
                    continue
                v, f = geom2d.merge(meshes[part])
                name = f"{wid}_{part}"
                mat = edge_mat(f"{part}:{lk.get('material')}", lk)
                ob = common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind=kind,
                                            status="assumed", materials=[mat])
                entry(ob.name, name, kind, mat, "assumed",
                      {"parent": wid, "inferred": True, "area_kind": area["kind"] if part == "tread" else part,
                       "slug": lk.get("material"), "path_grading": rec["kind"],
                       "assumed": {"reason": rec["reason"]}})
            built_floors.setdefault("path", look.get("material"))
            summary["paths"].append({"id": wid, "kind": rec["kind"], "local": rec.get("local"), "cross": rec.get("cross"),
                                     "rise": rec.get("rise"), "flights": rec.get("flights"), "riser": rec.get("riser"),
                                     "tread": rec.get("tread"), "handrails": bool(rec.get("handrails")),
                                     "slices": len(rec["slices"]), "reason": rec["reason"],
                                     **({"accessible_open": rec["accessible_open"]} if rec.get("accessible_open") else {}),
                                     # 30 Oct 2026 (UL144): the one continuous handrail of a stair as built
                                     **({"rail": {"side": meshes["rail_plan"]["side"],
                                                  "posts": len(meshes["rail_plan"]["posts"]),
                                                  "flights": meshes["rail_plan"]["flights"],
                                                  "spacing_m": meshes["rail_plan"]["spacing_m"],
                                                  "continuous": True, "reason": meshes["rail_plan"]["reason"]}}
                                        if meshes.get("rail_plan") else {})})
            assumed.append({"object": wid, "field": "path_grading", "value": rec["kind"], "reason": rec["reason"]})
            continue
        v, f = draped_faces(area["polygon"], holes, terrain, lift=area["lift"], z=z)
        if not f:
            continue
        mat = make_material(look)
        ob = common.new_mesh_object(wid, v, f, collection=collection, wenart_id=wid, kind="site_area", status=status,
                                    materials=[mat])
        entry(ob.name, wid, "site_area", mat, status,
              {"assumed": {"lift_m": area["lift"]} if z is not None else {"lift_m": area["lift"], "draped": True},
               "area_kind": area["kind"], "area_id": area.get("area_id"), "slug": look.get("material"),
               "colour": look.get("colour"), "look_source": look.get("source")})
        if GR.AREA_USES.get(area["kind"]):
            built_floors.setdefault(GR.AREA_USES[area["kind"]], look.get("material"))
        if area["kind"] == "path" and rec is not None:
            # a walk on the ground: a stone edging where it meets the lawn
            ed = GR.walk_edging(area, gzt, walk=[w for w in walk if not _same_poly(w, area["polygon"])])
            if ed:
                v, f = geom2d.merge(ed)
                name = f"{wid}_edging"
                mat = edge_mat(f"edging:{floors['edging'].get('material')}", floors["edging"])
                ob = common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_area",
                                            status="assumed", materials=[mat])
                entry(ob.name, name, "site_area", mat, "assumed",
                      {"parent": wid, "inferred": True, "area_kind": "edging", "slug": floors["edging"].get("material"),
                       "assumed": {"reason": floors["edging"]["reason"]}})
            summary["paths"].append({"id": wid, "kind": "walk", "local": rec.get("local"), "cross": rec.get("cross"),
                                     "reason": rec.get("reason")})
    # 30 Oct 2026 (lesson UL196): the street section's kerbs, pavement edgings, centre line and lamps
    street = plan.get("streets") or {}
    if street and plan["mode"] == "full":
        parts = street_parts(street, terrain)
        street_looks = {"kerb": ("site_area", floors["edging"]), "edging": ("site_area", floors["edging"]),
                        "line": ("site_area", {"material": "paint", "colour": "white", "source": "build",
                                               "assumed": True, "reason": "the street's centre line: white road paint"}),
                        "lamp": ("site_decor", {"material": "aluminium_anthracite", "colour": None, "source": "build",
                                                "assumed": True, "reason": "street lamps: anthracite metal"})}
        summary["streets"] = {"reason": street.get("reason"), "parts": {}}
        for part, (v, f) in parts.items():
            kind, lk = street_looks[part]
            mat = edge_mat(f"street_{part}:{lk.get('material')}", lk)
            name = f"street_{part}s"
            ob = common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind=kind, status="assumed",
                                        materials=[mat])
            count = len(street.get({"kerb": "kerbs", "edging": "edgings", "line": "dashes", "lamp": "lamps"}[part])
                        or [])
            entry(ob.name, name, kind, mat, "assumed",
                  {"inferred": True, "area_kind": f"street_{part}", "slug": lk.get("material"), "count": count,
                   "assumed": {"reason": street.get("reason")}})
            summary["streets"]["parts"][part] = count
    # Milestone 13 (T6): the platforms (one level each with retaining walls, kerbs, steps and railings)
    if pfs:
        # Round 3 (P1 'platforms' row): retaining walls and kerbs are a neutral concrete (PLATFORM_LOOKS), the steps
        # the style's exterior steps or paving; never the facade material (the facade look is checked by name).
        facade_name = getattr(make_material(looks["facade"]), "name", None) if looks.get("facade") else None
        concrete = make_material({"material": PLATFORM_LOOKS["wall"][0], "colour": None, "source": "build",
                                  "assumed": True, "reason": PLATFORM_LOOKS["wall"][2]})
        if facade_name and getattr(concrete, "name", None) == facade_name:
            concrete = make_material({"material": SITE_FALLBACK_LOOKS["retaining"], "colour": "grey", "source": "build",
                                      "assumed": True,
                                      "reason": "retaining wall: neutral concrete (the vocabulary slug resolved to "
                                                "the facade material)"})
        # 28 Oct 2026 (users on real04: grey retaining walls, "a bare grey concrete retaining wall box"): the retaining,
        # cheek and wing walls in the house's base stone (grading.wall_look), the kerbs of a drive stay concrete
        stone = make_material(wall_look)
        if facade_name and getattr(stone, "name", None) == facade_name:
            stone = make_material({"material": GR.FLOOR_SETS["default"][1], "colour": None, "source": "build",
                                   "assumed": True, "reason": "retaining wall: stone (the base slug resolved to the "
                                                             "facade material)"})
        step_mat = make_material(floors["steps"])
        summary["walls"] = {"material": wall_look.get("material"), "source": wall_look.get("source"),
                            "reason": wall_look.get("reason"), "coping": floors["steps"].get("material")}
        rail_mat = make_material(looks.get("railing") or {"material": SITE_FALLBACK_LOOKS["railing"], "colour": None})
        for pf in pfs:
            # 25 Oct 2026 (real04 ext_7: the stepped bands read as paved concrete boxes): a stepped band is a planted
            # terrace of the garden, its top the garden's look
            slab_area = {"kind": "grass" if pf.get("parent") else
                         "paving" if pf["kind"] in ("terrace", "pool", "path", "canopy", "roof_surface") else "parking",
                         "id": pf["id"], "material": None if pf.get("parent") else pf.get("material"),
                         "colour": None if pf.get("parent") else pf.get("colour")}
            # 28 Oct 2026: a terrace, pool deck, drive or path platform takes its use's floor (grading.floor_set)
            slab_look = outdoor_floor_look(pf) or (area_look(slab_area, looks) if pf.get("parent") or pf.get("material")
                                                   else floors[GR.slab_use(pf)])
            if not pf.get("parent") and pf.get("source") != "outdoor_space":
                built_floors.setdefault(GR.slab_use(pf), slab_look.get("material"))
            mats = {"slab": make_material(slab_look), "wall": stone, "kerb": concrete, "steps": step_mat,
                    "railing": rail_mat, "coping": step_mat}
            if (pf.get("roof") or {}).get("parapet"):
                # round S7: a roof surface's parapet is of the facade's look (the house's own wall)
                mats["parapet"] = make_material(looks.get("facade") or {"material": SITE_FALLBACK_LOOKS["retaining"],
                                                                         "colour": "grey", "source": "build", "assumed": True})
            # 27 Oct 2026: the underside of a cover and of a raised outdoor floor is a ceiling of wood boards
            soffit = None
            if pf.get("source") == "outdoor_space":
                soffit = make_material({"material": OUTDOOR_SOFFIT_LOOK[0], "colour": OUTDOOR_SOFFIT_LOOK[1],
                                        "source": "build", "assumed": True, "reason": OUTDOOR_SOFFIT_LOOK[2]})
            parts = platform_parts(dict(pf, balustrade=plan.get("balustrade")) if plan.get("balustrade") else pf,
                                   terrain)
            if not any(q.get("verts") and q.get("faces") for q in parts):
                # 30 Nov 2026 (round 5c-A, A4): a planned platform with nothing to build is listed, never dropped
                owner = (pf.get("roof") or {}).get("own_slab") is False
                summary["not_built"].append({"id": str(pf["id"]), "kind": "platform", "platform_kind": pf.get("kind"),
                                             "reason": (f"roof surface {pf['id']} not built here: a floor slab of the storey below "
                                                        f"lies under it, the exposed roof builds its finish and parapet (round S7)"
                                                        if owner else
                                                        f"planned platform {pf['id']} not built: no part of it could be "
                                                        f"made (platform_parts gave no mesh) ({PLATFORM_CHECK_RULE})")})
                continue
            if any(q["part"] in ("roof", "beams", "posts", "fascia") for q in parts):
                # 26 Oct 2026: a labelled outdoor space's cover in the house's look: the roof slab as the facade
                # (the balcony slabs' render), the posts and beams as the window frames; 30 Oct 2026 (UL214): the
                # edge band of a raised floor in the beams' finish
                mats["roof"] = make_material(cover_top_look(pf.get("roof") or {}, looks))
                mats["beams"] = mats["posts"] = mats["fascia"] = make_material(
                    looks.get("window_frame") or looks.get("railing")
                    or {"material": SITE_FALLBACK_LOOKS["railing"], "colour": None})
            wall_part = next((q for q in parts if q["part"] == "wall"), None)
            built_walls = (wall_part or {}).get("walls") or []
            wall_max = max([w["height_m"] for w in built_walls] or [0.0])
            for part in parts:
                name = f"platform_{pf['id']}_{part['part']}"
                mat = mats[part["part"]]
                slots = part.get("slots") if glass is not None else None
                second = glass
                third = None
                if soffit is not None and not slots and part["part"] == "roof":
                    # 30 Oct 2026 (UL209): the covering on top, the soffit under it, the fascia on its edges
                    slots, second, third = cover_face_slots(part["verts"], part["faces"]), soffit, mats["beams"]
                elif soffit is not None and not slots and part["part"] == "slab" and pf.get("elevated"):
                    under = down_faces(part["verts"], part["faces"])
                    if any(under):
                        slots, second = under, soffit
                ob = common.new_mesh_object(name, part["verts"], part["faces"], collection=collection, wenart_id=name,
                                            kind=site_kind("platform"), status="assumed",
                                            materials=([mat, second, third] if third is not None else [mat, second])
                                            if slots else [mat],
                                            face_material_indices=slots)
                zz = [v[2] for v in part["verts"]] or [pf["z"]]
                entry(ob.name, name, site_kind("platform"), mat, "assumed",
                      {"site_part": "platform", "parent": pf["id"], "platform_kind": pf["kind"], "part": part["part"], "level_z": pf["z"],
                       "edge": pf["edge"], "inferred": True, "z_range": [round(min(zz), 4), round(max(zz), 4)],
                       "assumed": {"reason": pf["reason"]}, "area_id": pf.get("area_id"),
                       "ground_z": pf.get("ground"), "step": pf.get("step"), "platform_parent": pf.get("parent"),
                       **({"walls": part["walls"]} if part["part"] == "wall" else {}),
                       "slug": slab_look.get("material") if part["part"] == "slab" else mats[part["part"]].name,
                       **({"soffit": OUTDOOR_SOFFIT_LOOK[0]} if second is soffit and slots else {})})
            summary["platforms"].append({"id": pf["id"], "kind": pf["kind"], "z": pf["z"], "edge": pf["edge"],
                                         "z_source": pf["z_source"], "marks": pf["marks"], "sloped": pf["sloped"],
                                         "parts": [q["part"] for q in parts], "pools": pf["pools"],
                                         "drop_m": pf["drop_m"], "rise_m": pf["rise_m"],
                                         # round 3: the terrain under it, the stepped terraces, the tallest wall built
                                         "ground_z": pf.get("ground"), "parent": pf.get("parent"), "step": pf.get("step"),
                                         "stepped": pf.get("stepped") or [], "edge_floor": pf.get("edge_floor") or {},
                                         # review of round 3: the edges facing the building (no wall, no band), the
                                         # bands that had no room and the walls left over the cap there
                                         "against_edges": pf.get("against_edges") or [],
                                         "band_blocked": pf.get("band_blocked") or [],
                                         "cap_exceeded": pf.get("cap_exceeded") or [],
                                         "wall_max_m": round(wall_max, 3), "retaining_cap_m": RETAINING_MAX_M,
                                         # 28 Oct 2026: the lawn and planted banks instead of walls (grading)
                                         "banks": [{"edge": e["edge"], "finish": e["finish"],
                                                    "slope": round(e["slope"], 4), "width_m": e["width_m"]}
                                                   for e in pf.get("embankments") or []],
                                         "walls": built_walls,
                                         "materials": {k: getattr(m, "name", None) for k, m in mats.items()
                                                       if k in {q["part"] for q in parts}}})
            # pre-flight of pod P3 (16 Oct 2026): the scene manifest schema needs ``parent`` with ``kind``
            # (schemas.ASSUMED_ENTRY); without it the 28 real04 platforms made validate_scene_manifest fail
            assumed.append({"object": f"platform_{pf['id']}", "field": "level", "value": pf["z"],
                            "reason": pf["reason"], "parent": str(pf["id"]), "kind": "site_platform"})
    # 24 Oct 2026 (user request: "start using the new library items for the outside items, plants cars etc"): parked
    # library cars on the drawn parkings
    summary["cars"] = build_cars(plan, collection, manifest_objects, assumed, glass)
    summary["objects"] += [c["name"] for c in summary["cars"]]
    if plan.get("pools"):                           # 11 Oct 2026 (real04): the drawn pools; Milestone 13: coping, water
        tile, water = pool_materials(ripples=bool(levers.get("pools")))
        for pool in plan["pools"]:
            parts = pool_parts(pool, terrain, deck_z=pool.get("deck_z"))
            built = [("basin", tile, "basin"), ("water", water, "water")]
            if levers.get("pools") and parts["coping"][1]:
                built.append(("coping", step_mat if pfs else make_material(floors["steps"]), "coping"))
            for part, mat, suffix in built:
                v, f = parts[part]
                name = f"{pool['id']}_{suffix}"
                ob = common.new_mesh_object(name, v, f, collection=collection, wenart_id=pool["id"], kind="site_pool",
                                            status="verified", materials=[mat])
                entry(ob.name, pool["id"], "site_pool", mat, "verified",
                      {"evidence": pool.get("evidence") or [], "part": suffix,
                       "z_range": [round(parts["floor_z"], 4), round(parts["coping_z"] if suffix == "coping"
                                                                     else parts["edge_z"], 4)],
                       "deck_z": pool.get("deck_z"), "platform": pool.get("platform_id"),
                       "assumed": {"depth": pool["depth"], "reason": "no pool section drawn"
                                   + ("; coping, tiles and rippled water assumed" if levers.get("pools") else "")}})
        # 30 Oct 2026 (lesson UL143): a ladder into every pool and seating on a deck with room for it
        summary["pool_extras"] = build_pool_extras(plan, collection, make_material, manifest_objects, assumed)
        summary["objects"] += [x["name"] for x in summary["pool_extras"] if x.get("name")]
    # 1 Nov 2026 (lessons UL248, UL249): the landscape: planted banks and planting steps, beds along the house and the
    # paths, border bands, lawn edges, planters, garden lights and boulders (wenart.blender.landscape; its plants are
    # trees of the plan, built below)
    if plan.get("landscape"):
        summary["landscape"] = build_landscape(plan, collection, make_material, manifest_objects, assumed, terrain,
                                               floors, wall_look)
        summary["objects"] += summary["landscape"].pop("objects", [])
        if summary.get("terrain_finish"):
            summary["landscape"]["terrain_finish"] = summary["terrain_finish"]
    # Milestone 13 (T6): hedges (drawn rows and the inferred boundary: hedge_records above) and the trees through the
    # vegetation module
    inferred = plan.get("inferred")
    foliage_mat = make_material(looks["foliage"]) if hedge_recs or plan["trees"] else None
    # fix round after P3: hedges, trees and shrubs stand on the surface under them (a terrace's level, not the
    # terrain under the terrace: P3 buried real04's terrace hedges and the shrubs of the stepped bands)
    stand = stand_terrain(terrain, pfs)
    for h in hedge_recs:
        v, f, info = hedge_parts(h, stand)
        if not f:
            continue
        name = f"hedge_{h['id']}" if not h["id"].startswith(("hedge_", "boundary_")) else h["id"]
        ob, rec = None, None
        if levers.get("hedge"):
            try:
                ob, rec = VG.hedge_object(dict(h, core_verts=v, core_faces=f, ground_z=info["z_range"][0]),
                                          collection=collection, name=name)
            except Exception as exc:                 # the box core stands in; the reason is in the manifest
                rec = {"method": "box", "error": f"{type(exc).__name__}: {exc}"}
                ob = None
        if ob is None:
            ob = common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind=site_kind("hedge"),
                                        status="assumed", materials=[foliage_mat])
            rec = dict(rec or {}, method=(rec or {}).get("method", "box"))
        entry(ob.name, name, site_kind("hedge"), foliage_mat if rec.get("method") == "box" else None, "assumed",
              {"site_part": "hedge", "evidence": h.get("evidence") or [], "inferred": True, "height_m": h["height_m"],
               "width_m": h["width_m"], "length_m": info["length_m"], "height_class": h["height_class"],
               "species": h["species"], "species_inferred": h.get("species_inferred", True),
               "symbol_ids": h.get("symbol_ids") or [], "source": h.get("source"), "veg_method": rec.get("method"),
               # round 2: the leaf atlas the hedge really used (``vegetation.hedge_object`` records it as ``atlas``)
               # and its licence, so ``wenart.run.copy.vegetation_credits`` credits that one
               "asset": rec.get("asset") or rec.get("atlas"), "licence": rec.get("licence"),
               "cards": rec.get("cards"), "material": rec.get("material") or (foliage_mat.name if foliage_mat else None),
               # round 3: the density, card size and cover behind the card count, the hull core
               "cards_per_m2": rec.get("density"), "card_m": rec.get("card_m"), "cover_layers": rec.get("cover_layers"),
               "core": info.get("core"), "top_round_m": info.get("top_round_m"),
               "z_range": info["z_range"], "assumed": {"reason": h["reason"], **({"error": rec["error"]}
                                                                                   if rec.get("error") else {})}})
        summary["hedges"].append({"id": name, "length_m": info["length_m"], "height_m": h["height_m"],
                                  "species": h["species"], "method": rec.get("method"), "symbols": len(h.get("symbol_ids") or []),
                                  "cards": rec.get("cards"), "cards_per_m2": rec.get("density"),
                                  "card_m": rec.get("card_m"), "cover_layers": rec.get("cover_layers"),
                                  "atlas": rec.get("atlas"), "core": info.get("core"),
                                  # fix round after P3: the hull kept on its planting side (fit_hedges), the level
                                  # it stands on (stand_terrain)
                                  "fit": {k: v for k, v in (h.get("fit") or {}).items() if k != "polyline_drawn"}
                                  or None, "z_range": info["z_range"]})
        # pre-flight of pod P3: ``parent`` with ``kind`` (schemas.ASSUMED_ENTRY), as the trees below
        assumed.append({"object": name, "field": "hedge", "value": [h["height_m"], h["species"]], "reason": h["reason"],
                        "parent": str(h["id"]), "kind": "site_hedge"})
    climate = (plan.get("climate") or {}).get("climate", "temperate")
    bark = make_material(looks["bark"]) if plan["trees"] else None
    near_pts = plan.get("near_extent") or plan["extent"]
    for k, item in enumerate(plan["trees"]):
        parts = tree_parts(item, stand, climate)
        wid = f"tree_{item.get('id') or len(summary['objects'])}"
        cx, cy = float(item["center"][0]), float(item["center"][1])
        near = geom2d.distance_to_polygon_edges((cx, cy), plan["outline"]) <= VG.NEAR_CAMERA_M \
            or G.point_in_polygon((cx, cy), plan["outline"])
        ob, rec = None, None
        try:
            ob, rec = VG.tree_object(parts["species"], parts["height"], k, bool(near), collection=collection,
                                     name=wid, position=(cx, cy, parts["ground_z"]), levers=levers,
                                     crown_m=parts["diameter"])
        except Exception as exc:
            rec = {"method": "proxy", "error": f"{type(exc).__name__}: {exc}"}
            ob = None
        if ob is None:                               # the low-poly proxy only when the vegetation module failed
            meshes = [m for m in (parts["trunk"], parts["crown"]) if m is not None]
            v, f = geom2d.merge(meshes)
            slots = ([0] * len(parts["trunk"][1]) if parts["trunk"] else []) + [1] * len(parts["crown"][1])
            ob = common.new_mesh_object(wid, v, f, collection=collection, wenart_id=wid, kind="site_decor",
                                        status="assumed", materials=[bark, foliage_mat], face_material_indices=slots)
        entry(ob.name, wid, "site_decor", None, "assumed",
              {"evidence": item.get("evidence") or [], "parent": item.get("id"), "site_kind": item.get("kind"),
               "species": parts["species"], "species_inferred": parts["species_inferred"],
               "size_class": parts["size_class"], "height_m": parts["height"], "crown_m": parts["diameter"],
               # ``asset``: the Poly Haven model of an instance, else the leaf atlas of a card or Sapling tree
               # (recorded as ``atlas``; round 2, for ``copy.vegetation_credits``); None for a palm or a proxy
               "near_camera": bool(near), "veg_method": rec.get("method"),
               "asset": rec.get("asset") or rec.get("atlas"),
               "licence": rec.get("licence"), "material": rec.get("material"), "inferred": True,
               # round 3: a Sapling tree's leaf faces (never 0: 0 falls back to the leaf-card crown with the reason)
               "leaf_faces": rec.get("leaf_faces"), "cards": rec.get("cards"),
               "fallback_from": rec.get("fallback_from"), "fallback_reason": rec.get("fallback_reason"),
               "assumed": {"height_m": parts["height"], "reason": parts["reason"],
                           **({"error": rec["error"]} if rec.get("error") else {}),
                           **({"fallback": f"{rec['fallback_from']}: {rec.get('fallback_reason')}"}
                              if rec.get("fallback_from") else {})}})
        summary["vegetation"].append({"id": wid, "kind": "tree", "species": parts["species"],
                                      "size_class": parts["size_class"], "height_m": parts["height"],
                                      "method": rec.get("method"), "asset": rec.get("asset"),
                                      "near_camera": bool(near), "leaf_faces": rec.get("leaf_faces"),
                                      "cards": rec.get("cards"), "atlas": rec.get("atlas"),
                                      # pre-flight of P3: the reason travels with the fallback (vegetation.missing_source)
                                      "fallback_from": rec.get("fallback_from"),
                                      "fallback_reason": rec.get("fallback_reason")})
        assumed.append({"object": wid, "field": "tree", "value": parts["height"], "reason": parts["reason"],
                        "parent": str(item.get("id")), "kind": "site_tree"})
    if plan["mode"] == "full" and levers.get("instances"):
        lawn = plan["plot"] if len(plan["plot"]) >= 3 else geom2d.offset_polygon(plan["outline"], -8.0)
        lawn_holes = holes + [pf["polygon"] for pf in pfs if pf.get("sloped")] \
            + [a["polygon"] for a in plan["areas"] if not a.get("platform_id")]
        # fix round part 2 (17 Oct 2026): the clumps' surface gets the relief only when the ground got one (a flat
        # ground of convex pieces gets none: its clumps sank 2 cm into the lawn), with the ground's keep polygons and
        # on the ground's grid, so the clumps follow the lawn under them
        ground_relief = summary.get("lawn_relief") or {}
        relief_on = bool(ground_relief.get("weighted"))
        relief_reason = (f"the ground got the relief ({ground_relief.get('weighted')} vertices move): the clumps' "
                         f"surface follows it" if relief_on else
                         "the ground got no relief (no vertex away from its edges and the keep polygons: a flat ground "
                         "of convex pieces): the clumps' surface keeps the ground's level")
        try:
            gob, grec = VG.grass_patch(lawn, VG.GRASS_DENSITY_NEAR, collection=collection, terrain=terrain,
                                       holes=lawn_holes, name="grass_near", relief=relief_on,
                                       keep=[k["polygon"] for k in keep], step=grid_step(plan["extent"]),
                                       reach=VG.relief_reach(grid_step(plan["extent"])))
        except Exception as exc:
            gob, grec = None, {"method": "none", "error": f"{type(exc).__name__}: {exc}"}
        grec = dict(grec, relief_requested=relief_on, relief_reason=relief_reason)
        if gob is not None:
            entry(gob.name, "grass_near", site_kind("grass"), None, "assumed",
                  {"site_part": "grass", "inferred": True, "veg_method": grec.get("method"), "asset": grec.get("asset"),
                   "licence": grec.get("licence"), "density_per_m2": grec.get("density"), "clumps": grec.get("count"),
                   "assumed": {"reason": "lawn near the cameras: scattered grass clumps over the grass texture "
                                         "(inferred; no planting drawn)"}})
        summary["grass"] = grec
    if inferred:                                     # Milestone 11 E11: steps and the fence (inferred)
        # 28 Oct 2026: the entrance steps in the floor set's steps stone (grading.floor_set)
        step_mat = make_material(floors["steps"]) if inferred["steps"] else None
        rail_mat = make_material(looks.get("railing") or {"material": SITE_FALLBACK_LOOKS["railing"],
                                                          "colour": None}) \
            if any(st.get("rails") for st in inferred["steps"]) else None
        grate_mat = make_material({"material": "aluminium_anthracite", "colour": None, "source": "build",
                                   "reason": "a drain grate at a level threshold (UL203; inferred)"}) \
            if any(st.get("drains") for st in inferred["steps"]) else None
        drive_mat = None
        for st in inferred["steps"]:
            # Milestone 12: landing, flights, cheek walls, a ramp and handrails (entrance_meshes); one object each.
            for mesh in entrance_meshes(st, terrain):
                wid = mesh["name"]
                mat = rail_mat if mesh["kind"] == "site_handrail" else grate_mat if mesh.get("grate") else step_mat
                if mat is step_mat and step_floor_use(st, mesh) == "drive":
                    # 12 Nov 2026 (round-2 review, BP6): a garage door's drive in the drive paving
                    drive_mat = drive_mat or make_material(floors["drive"])
                    built_floors.setdefault("drive", floors["drive"].get("material"))
                    mat = drive_mat
                ob = common.new_mesh_object(wid, mesh["verts"], mesh["faces"], collection=collection, wenart_id=wid,
                                            kind=mesh["kind"], status="assumed", materials=[mat])
                entry(ob.name, wid, mesh["kind"], mat, "assumed",
                      {"parent": st["opening_id"], "inferred": True, "entrance": st["opening_id"],
                       "doors": list(st.get("doors") or [st["opening_id"]]),
                       "assumed": {"steps": st["count"], "risers": st.get("risers"), "rise_m": st["rise"],
                                   "solution": st.get("solution"),
                                   # 26 Oct 2026: doors whose steps would meet share one platform (entrance_layout)
                                   "reason": st.get("reason") or "entrance above the ground: a landing and steps "
                                                                 "(inferred)"}})
        kinds = sorted({seg["kind"] for seg in inferred["boundary"]})
        for kind in kinds:
            if kind == "hedge" and levers.get("hedge"):
                continue                              # built above as leaf-card hedges
            segs = [seg for seg in inferred["boundary"] if seg["kind"] == kind]
            look = looks.get(kind) or (looks["foliage"] if kind == "hedge"
                                       else {"material": SITE_FALLBACK_LOOKS["fence"], "colour": None})
            mat = make_material(look)
            parts = [boundary_parts(seg, terrain)[:2] for seg in segs]
            v, f = geom2d.merge(parts)
            wid = f"boundary_{kind}"
            ob = common.new_mesh_object(wid, v, f, collection=collection, wenart_id=wid, kind="site_boundary",
                                        status="assumed", materials=[mat])
            entry(ob.name, wid, "site_boundary", mat, "assumed",
                  {"inferred": True, "boundary_kind": kind, "segments": len(segs),
                   "assumed": {"height_m": INFERRED[f"{kind}_height"], "reason": f"no site plan: a low {kind} on the "
                                                                                 f"inferred plot boundary (inferred)"}})
        summary["inferred"] = {
            "plot": [[round(x, 3), round(y, 3)] for x, y in inferred["plot"]], "plot_inferred": inferred["plot_inferred"],
            "main_facade": inferred["main"], "entrances": [e["opening_id"] for e in inferred["entrances"]],
            "steps": [{"opening_id": s["opening_id"], "count": s["count"], "rise": s["rise"],
                       "solution": s.get("solution"), "risers": s.get("risers"),
                       "intermediate_landings": s.get("intermediate_landings"), "ramp": bool(s.get("ramp")),
                       "handrails": bool(s.get("rails")), "doors": list(s.get("doors") or [s["opening_id"]]),
                       "platform_m": (s.get("platform") or {}).get("size_m"),
                       "ramp_placement": (s.get("ramp") or {}).get("placement"),
                       # 30 Oct 2026 (UL203): the step up into the house or the level threshold of a flush door
                       **({"step_up": s["step_up"]} if s.get("step_up") else {}),
                       **({"level_threshold": s["level_threshold"]} if s.get("level_threshold") else {})}
                      for s in inferred["steps"]],
            "paths": [{"opening_ids": p["opening_ids"], "length": p["length"], "width": p["width"],
                       **({"routed": True, "route": p.get("route")} if p.get("routed") else {})}
                      for p in inferred["paths"]],
            # 13 Dec 2026 (looks round L3): the street inferred where no drive or street is drawn
            "street": inferred.get("street"), "streets": inferred.get("streets") or [],
            "boundary": kinds[0] if kinds else None, "trees": [t["id"] for t in inferred["trees"]],
            # fix round after P4b (17 Oct 2026): how the trees were placed (place_trees' stats), never a silent 0
            "tree_stats": inferred.get("tree_stats"),
            "trees_relaxed": [t["id"] for t in inferred["trees"] if t.get("placement") == "framing"],
            # 26 Oct 2026 (real06): where each tree stands and which windows see it (place_trees' passes)
            "trees_placed": [{"id": t["id"], "center": [round(float(v), 3) for v in t["center"]],
                              "crown_m": t["size"][0], "placement": t.get("placement"), "context": bool(t.get("context")),
                              "seen_from": t.get("seen_from") or [], "window_distance_m": t.get("window_distance_m")}
                             for t in inferred["trees"]]}
    for a in plan["assumed"]:
        assumed.append({"object": "site", "field": a["field"], "value": a["value"], "reason": a["reason"]})
    # 28 Oct 2026: the outdoor floors by use as built (model review M15 G7) and the grading of the site
    if any(pf.get("steps_edge") is not None for pf in pfs) or (inferred or {}).get("steps"):
        built_floors.setdefault("steps", floors["steps"].get("material"))
    summary["floors"] = {"family": floors.get("family"), "set": {u: floors[u].get("material") for u in GR.FLOOR_USES},
                         "built": built_floors, "reasons": {u: floors[u].get("reason") for u in GR.FLOOR_USES}}
    summary["grading"] = {"banks": [{k: row.get(k) for k in ("platform", "edge", "finish", "slope", "fill", "width_m")}
                                    for row in terrain.get("grading") or [] if row.get("kind") != "pad"],
                          # 30 Oct 2026 (UL203): the ground graded down to the flush entrances' landings
                          "entrance_pads": [{"for": row.get("platform"), "z": round(float(row["z_top"]), 3),
                                             "fall": row.get("slope"), "width_m": row.get("width_m")}
                                            for row in terrain.get("grading") or [] if row.get("kind") == "pad"],
                          "tiers": sum(1 for pf in pfs if pf.get("parent")),
                          "planted_tiers": sum(1 for pf in pfs if pf.get("parent") and (pf.get("planting") or {}).get("plants")),
                          "flights": [{"platform": pf["id"], **{k: v for k, v in (pf.get("flight_down") or {}).items()
                                                               if k not in ("footprint", "landing")}}
                                      for pf in pfs if pf.get("flight_down")]}
    summary["vegetation_counts"] = vegetation_counts(summary)       # Milestone 13 (T8 metric 11): per source
    # 31 Oct 2026 (user on real04 run 20261030-181158-full: "a log that is checking the a person can walk around the
    # house using the designated pathways"): the outdoor walk's log with the architect's fixes (A6, site_walk.walk_log)
    if isinstance(plan.get("walk"), dict):
        summary["walk"] = plan["walk"]
    return summary


# --------------------------------------------------------------------------
# Milestone 13: the vegetation records of the scene manifest, the instances of the 3D export, the building's
def parkings(plan: dict) -> list[dict]:
    """The parkings of a site plan (pure): ``[{"id", "polygon", "z"}]`` from the parking platforms (``z`` None for a
    sloped one: draped on the terrain) and the parking areas that are no platform (``z`` None: on the terrain)."""
    out = []
    # 30 Oct 2026 (UL129): the cars keep clear of the flights cut into the parking (and their landings) and of the
    # paths that arrive at it
    paths = [a["polygon"] for a in plan.get("areas") or [] if a.get("kind") == "path" and len(a.get("polygon") or []) >= 3]
    for pf in plan.get("platforms") or []:
        if pf.get("kind") == "parking" and len(pf.get("polygon") or []) >= 3:
            flat = not pf.get("sloped") and isinstance(pf.get("z"), (int, float))
            keep = [c["polygon"] for c in pf.get("cuts") or [] if len(c.get("polygon") or []) >= 3]
            for q in plan.get("platforms") or []:
                fl = q.get("flight") if isinstance(q.get("flight"), dict) else None
                if fl and pf["id"] in (fl.get("cut_into") or []) and fl.get("mid") and fl.get("out"):
                    keep.append(GR._rect(fl["mid"], fl["out"], 0.0, float(fl["length"]) + 1.2,
                                         float(fl.get("half_w") or 0.6) + 0.3))
            out.append({"id": str(pf["id"]), "polygon": pf["polygon"], "z": float(pf["z"]) if flat else None,
                        "anchor": pf.get("anchor"), "keep": keep + paths})
    for area in plan.get("areas") or []:
        if area.get("kind") == "parking" and not area.get("platform_id") and len(area.get("polygon") or []) >= 3:
            z = area.get("z") if isinstance(area.get("z"), (int, float)) else None
            out.append({"id": str(area.get("id")), "polygon": area["polygon"], "z": z, "anchor": None, "keep": paths})
    return out


CAR_MAX_SLOPE = 0.2            # a bay steeper than 20 % (a steep driveway) gets no car
CAR_UNIFORM_MAX = 1.03         # 30 Oct 2026 (UL129): a car's fit scale differs by at most 3 % between its axes
CAR_LIFT_M = 0.02              # over a draped parking (its own lift)


def car_ground(plan: dict, lot: dict, slot: dict) -> Optional[tuple[float, float, float]]:
    """``(z at the bay centre, dz/dx, dz/dy)`` of a car's bay (pure): the lot's level when flat, else the terrain's
    plane through the bay's corners (None when steeper than ``CAR_MAX_SLOPE``)."""
    if lot.get("z") is not None:
        return float(lot["z"]), 0.0, 0.0
    t = plan["terrain"]
    x, y = slot["center"]
    r = 1.5
    gx = (ground_z(t, x + r, y) - ground_z(t, x - r, y)) / (2 * r)
    gy = (ground_z(t, x, y + r) - ground_z(t, x, y - r)) / (2 * r)
    if math.hypot(gx, gy) > CAR_MAX_SLOPE:
        return None
    return ground_z(t, x, y) + CAR_LIFT_M, gx, gy


def build_cars(plan: dict, collection, manifest_objects: list, assumed: list, glass=None) -> list[dict]:
    """Library cars parked on the drawn parkings (bpy; ``site_models.car_models`` / ``car_slots``): one model per
    bay, the models taken in turn, each scaled to ``CAR_WIDTH_M`` (kind ``site_decor``, ``inferred``). Off with
    ``WENART_SITE_LIBRARY=off``; [] without a parking, a usable car or its file."""
    import os

    from wenart.blender import furniture as F
    from wenart.blender import site_models as SM
    from wenart.blender import vegetation as VG

    if str(os.environ.get("WENART_SITE_LIBRARY") or "").strip().lower() in ("off", "0", "no", "false"):
        return []
    lots = parkings(plan)
    if not lots:
        return []
    VG.library_plant("olive")                       # loads the catalogue's extras once
    mode = str(os.environ.get("WENART_LICENCE_MODE") or "relaxed").strip().lower()
    folder = VG.assets_dir()
    cars = []
    for c in SM.car_models(VG._LIBRARY.get("extras") or [], mode):
        path, _why = F.resolve_asset(c["asset"], str(folder) if folder else None)
        if path is not None:
            cars.append((c, path))
    out: list[dict] = []
    cache: dict = {}
    k = 0
    for lot in lots:
        for i, slot in enumerate(SM.car_slots(lot["polygon"], anchor=lot.get("anchor"), keep_out=lot.get("keep") or [])):
            if not cars:
                return out
            c, path = cars[k % len(cars)]                # one model per bay, in turn: each bay its own car
            k += 1
            try:
                geo = F._cached_geometry(path, collection, cache)
            except Exception as exc:  # a broken file never stops the site
                print(f"car {c['asset']['asset_id']}: import failed ({exc})")
                continue
            if not geo.get("verts"):
                continue
            ground = car_ground(plan, lot, slot)
            if ground is None:
                continue
            z0, gx, gy = ground
            w, length, h = c["size"]
            verts, info = F.fit_vertices(geo["verts"], c["asset"], {"center": slot["center"], "size": [w, length],
                                                                     "rotation_deg": slot["rotation_deg"]},
                                         z0, target_size=[w, length, h])
            sc = [float(v) for v in info.get("fit_scale") or [1.0, 1.0, 1.0]]
            if min(sc) <= 0 or max(sc) / min(sc) > CAR_UNIFORM_MAX:
                # 30 Oct 2026 (UL129): a car is never stretched; a model whose frame does not match its box is skipped
                print(f"car {c['asset']['asset_id']}: fit scale {sc} is not uniform: skipped")
                continue
            if gx or gy:                      # on a draped parking: the car follows the slope (a small shear)
                sx, sy = slot["center"]
                verts = [(x, y, z + gx * (x - sx) + gy * (y - sy)) for x, y, z in verts]
            name = f"car_{lot['id']}_{i}"
            ob = F._mesh_object(name, verts, geo["faces"], geo["materials"], geo["face_materials"], collection,
                                name, "site_decor", "assumed", uvs=geo.get("uvs"), uv_name=geo.get("uv_name"),
                                fallback_material=glass)
            reason = (f"library car {c['asset']['asset_id']} ({str(c['asset'].get('title') or '')[:30]!r}) on the "
                      f"drawn parking {lot['id']} ({slot['layout']} bay, {length:.2f} x {w:.2f} x {h:.2f} m, scaled "
                      f"uniformly; the documents draw the parking, not a car)"
                      + (f"; {c['frame_note']}" if c.get("frame_note") else ""))
            rec = {"name": ob.name, "parking": lot["id"], "asset": c["asset"]["asset_id"],
                   "licence": c["asset"].get("licence"), "licence_flag": c["asset"].get("licence_flag"),
                   "attribution": c["asset"].get("attribution"), "layout": slot["layout"], "fit": info,
                   "inferred": True, "reason": reason}
            manifest_objects.append({"name": ob.name, "wenart_id": name, "kind": "site_decor", "status": "assumed",
                                     "level_id": None, "element_id": name, "evidence": [], "material": None,
                                     "textured": True, "pass_index": None, "site_part": "car", "veg_method": "library",
                                     "asset": c["asset"]["asset_id"], "licence": c["asset"].get("licence"),
                                     "inferred": True, "reason": reason,
                                     "assumed": {"detail": "car", "reason": reason}})
            assumed.append({"object": ob.name, "field": "car", "value": c["asset"]["asset_id"], "reason": reason,
                            "parent": lot["id"], "kind": "site_car"})
            out.append(rec)
    return out


def build_pool_extras(plan: dict, collection, make_material, manifest_objects: list, assumed: list) -> list[dict]:
    """The ladder and the seating of every pool (bpy; ``pool_extras.plan``, lesson UL143): a parametric stainless
    steel ladder (``pool_extras.ladder_meshes``), the deck's seating as audited library models made for outside where
    one fits (``pool_extras.library_seat``), else the parametric outdoor pieces (a library gap, recorded). Every
    object is kind ``site_decor``, ``inferred``, ``source: added_by_ai``, with its pool and reason. Off with
    ``WENART_POOL_EXTRAS=off``."""
    import os

    from wenart.blender import common
    from wenart.blender import pool_extras as PX

    if str(os.environ.get("WENART_POOL_EXTRAS") or "").strip().lower() in ("off", "0", "no", "false"):
        return []
    plans = PX.plan(plan)
    if not plans:
        return []
    mats = {k: make_material({"material": slug, "colour": None, "source": "build", "assumed": True,
                              "reason": f"pool {k}: {slug} (lesson UL143; inferred)"}) for k, slug in PX.MATERIALS.items()}
    library = PX.library_entries()
    mode = str(os.environ.get("WENART_LICENCE_MODE") or "relaxed").strip().lower()
    out = []

    def record(name: str, pid: str, part: str, reason: str, extra: Optional[dict] = None) -> None:
        manifest_objects.append({"name": name, "wenart_id": name, "kind": "site_decor", "status": "assumed",
                                 "level_id": None, "element_id": name, "evidence": [], "material": None,
                                 "textured": False, "pass_index": None, "site_part": part, "pool_id": pid,
                                 "inferred": True, "source": "added_by_ai", "reason": reason,
                                 "assumed": {"detail": part, "reason": reason}, **(extra or {})})
        assumed.append({"object": name, "field": part, "value": pid, "reason": reason, "parent": pid,
                        "kind": "site_pool_extra"})

    for rec in plans:
        pid = rec["pool_id"]
        lad = rec.get("ladder")
        if lad:
            m = PX.ladder_meshes(lad)
            v, f = geom2d.merge(m["rails"] + m["treads"])
            name = f"{pid}_ladder"
            common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_decor",
                                   status="assumed", materials=[mats["metal"]])
            record(name, pid, "pool_ladder", lad["reason"], {"edge": lad["edge"], "long_side": lad.get("long_side")})
            out.append({"name": name, "pool": pid, "part": "ladder", "method": "parametric", "reason": lad["reason"]})
        seating = rec.get("seating")
        for k, piece in enumerate((seating or {}).get("pieces") or []):
            name = f"{pid}_{piece['type']}_{k}"
            entry = PX.library_seat(piece["type"], library, mode) if library else None
            built = None
            if entry is not None:
                built = _library_piece(entry, piece, float(rec["deck_z"]), name, collection)
            if built is not None:
                method, why = "library", (f"{seating['reason']}; library {entry.get('id')} "
                                          f"({str(entry.get('title') or '')[:40]!r}, made for outside)")
            else:
                parts = PX.seat_meshes(piece, float(rec["deck_z"]))
                meshes, slots = [], []
                for key in ("frame", "metal", "cushion"):
                    for mesh in parts[key]:
                        meshes.append(mesh)
                        slots += [("frame", "metal", "cushion").index(key)] * len(mesh[1])
                v, f = geom2d.merge(meshes)
                common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_decor",
                                       status="assumed", materials=[mats["frame"], mats["metal"], mats["cushion"]],
                                       face_material_indices=slots)
                method = "parametric"
                why = (f"{seating['reason']}; library gap: no audited {piece['type'].replace('_', ' ')} made for "
                       f"outside fits, the parametric one (a teak frame on brushed steel, outdoor cushions)")
            record(name, pid, "pool_seat", why, {"furniture_type": piece["type"], "method": method,
                                                 **({"asset": entry.get("id"), "licence": entry.get("licence"),
                                                     "veg_method": "library", "textured": True}
                                                    if built is not None else {})})
            out.append({"name": name, "pool": pid, "part": piece["type"], "method": method, "reason": why,
                        **({"asset": entry.get("id")} if built is not None else {})})
        for note in rec.get("notes") or []:
            out.append({"name": None, "pool": pid, "part": "note", "reason": note})
    return out


def build_landscape(plan: dict, collection, make_material, manifest_objects: list, assumed: list, terrain: dict,
                    floors: dict, wall_look: dict) -> dict:
    """The landscape's parts (bpy; ``plan["landscape"]`` of ``landscape.plan``, lessons UL248, UL249): every bed's gravel
    surface draped in its place (the lawn mesh leaves it out), a terraced bank's planting steps (bed solids, low walls in
    the house's base stone with the steps' coping), the steel lawn edges, the paved areas' border bands, the planters
    (a tapered fibre-cement box with its soil), the garden lights (anthracite bollards with a light band) and the
    boulders. Every object is ``inferred``, ``source: added_by_ai``, with its reason. Returns the summary (``objects``:
    the names made, popped by ``build_site``)."""
    from wenart.blender import common
    from wenart.blender import landscape as LS

    ls = plan.get("landscape") or {}
    out: dict = {"objects": [], "lessons": LS.LESSONS, "counts": dict(ls.get("counts") or {}),
                 "banks": [{k: b.get(k) for k in ("id", "finish", "area_m2", "rise_m", "slope_max", "tiers", "step_m",
                                                  "walls", "plants", "reason")} for b in ls.get("banks") or []],
                 "beds": [{"id": b["id"], "kind": b["kind"], "area_m2": b.get("area_m2"), "plants": b.get("plants"),
                           "reason": b.get("reason")} for b in ls.get("beds") or []],
                 "species": ls.get("species"), "notes": list(ls.get("notes") or [])}
    gz = (lambda x, y: ground_z(terrain, x, y))
    mats: dict = {}

    def mat(key: str, look: dict):
        if key not in mats:
            mats[key] = make_material(look)
        return mats[key]

    def look(slug: str, why: str) -> dict:
        return {"material": slug, "colour": None, "source": "build", "assumed": True, "reason": f"{why} ({LS.LESSONS})"}

    def record(name: str, kind: str, material, part: str, reason: str, extra: Optional[dict] = None) -> None:
        manifest_objects.append({"name": name, "wenart_id": name, "kind": kind, "status": "assumed", "level_id": None,
                                 "element_id": name, "evidence": [], "material": getattr(material, "name", None),
                                 "textured": False, "pass_index": None, "site_part": part, "inferred": True,
                                 "source": "added_by_ai", "reason": reason,
                                 "assumed": {"detail": part, "reason": reason}, **(extra or {})})
        assumed.append({"object": name, "field": part, "value": part, "reason": reason, "parent": "landscape",
                        "kind": "site_landscape"})
        out["objects"].append(name)

    bed_mat = mat("bed", look(LS.LOOKS["bed"], "planting beds: a gravel mulch"))
    stone = mat("wall", wall_look)
    coping = mat("coping", floors["steps"])
    for bd in ls.get("beds") or []:
        name = f"landscape_{bd['id']}"
        if bd["kind"] == "terraced":
            parts = LS.terraced_meshes(bd)
            meshes, slots = [], []
            for v, f, sl in parts["beds"]:
                meshes.append((v, f))
                slots += sl
            if meshes:
                v, f = geom2d.merge(meshes)
                common.new_mesh_object(f"{name}_steps", v, f, collection=collection, wenart_id=f"{name}_steps",
                                       kind="site_area", status="assumed", materials=[stone, bed_mat],
                                       face_material_indices=slots)
                record(f"{name}_steps", "site_area", bed_mat, "planting_steps", bd.get("reason") or "", {
                    "slug": LS.LOOKS["bed"], "tiers": len(bd.get("tiers") or [])})
            for key, part, m in (("walls", "planting_walls", stone), ("coping", "planting_coping", coping)):
                if parts[key]:
                    v, f = geom2d.merge(parts[key])
                    common.new_mesh_object(f"{name}_{key}", v, f, collection=collection, wenart_id=f"{name}_{key}",
                                           kind="site_wall", status="assumed", materials=[m])
                    record(f"{name}_{key}", "site_wall", m, part, f"{bd.get('reason')}: low edging walls in the "
                           f"house's base stone, a coping on each", {"slug": getattr(m, "name", None),
                                                                      "pieces": len(parts[key])})
            continue
        meshes = []
        for r in bd.get("rects") or []:
            v, f = draped_faces(r, [], terrain, lift=0.0, step=grid_step(plan["extent"]))
            if f:
                meshes.append((v, f))
        if meshes:
            v, f = geom2d.merge(meshes)
            common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_area",
                                   status="assumed", materials=[bed_mat])
            record(name, "site_area", bed_mat, f"bed_{bd['kind']}", bd.get("reason") or "",
                   {"area_kind": "planting_bed", "slug": LS.LOOKS["bed"]})
    cfg = LS.LANDSCAPE
    edge_mat = mat("edge", look(LS.LOOKS["edge"], "lawn edges: slim steel strips"))
    edges = [pc for e in ls.get("edges") or [] for pc in e.get("pieces") or []]
    if edges:
        v, f = geom2d.merge(LS.strip_pieces(edges, gz, cfg["edge_t"], cfg["edge_up"], cfg["edge_down"]))
        common.new_mesh_object("landscape_lawn_edges", v, f, collection=collection, wenart_id="landscape_lawn_edges",
                               kind="site_area", status="assumed", materials=[edge_mat])
        record("landscape_lawn_edges", "site_area", edge_mat, "lawn_edge", f"a clean steel edge where a bed meets the "
               f"lawn ({len(edges)} pieces; {LS.LESSONS}; inferred)", {"area_kind": "edging", "pieces": len(edges)})
    for b in ls.get("borders") or []:
        name = f"landscape_border_{b['area']}"
        m = mat(f"border:{b['slug']}", look(b["slug"], f"border band of {b['area']}"))
        z = (float(b["z"]) + PAVING_LIFT) if isinstance(b.get("z"), (int, float)) else None
        meshes = LS.strip_pieces(b["pieces"], (lambda x, y: gz(x, y) + PAVING_LIFT), cfg["border_w"], cfg["border_up"],
                                 cfg["border_down"], inward=True, z=z)
        if meshes:
            v, f = geom2d.merge(meshes)
            common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_area",
                                   status="assumed", materials=[m])
            record(name, "site_area", m, "border_band", b["reason"], {"area_kind": "border", "slug": b["slug"],
                                                                      "parent_area": b["area"]})
    pot_mat = mat("pot", look(LS.LOOKS["pot"], "planters: fibre-cement"))
    for pot in ls.get("planters") or []:
        m = LS.pot_meshes(pot)
        v, f = geom2d.merge([m["pot"], m["soil"]])
        slots = [0] * len(m["pot"][1]) + [1] * len(m["soil"][1])
        name = f"landscape_{pot['id']}"
        common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_decor", status="assumed",
                               materials=[pot_mat, bed_mat], face_material_indices=slots)
        record(name, "site_decor", pot_mat, "planter", pot["reason"] + "; library gap: a parametric planter (no "
               "audited planter model made for outside)", {"method": "parametric", "plant": pot.get("plant")})
    lights = ls.get("lights") or []
    if lights:
        body = mat("bollard", look(LS.LOOKS["bollard"], "garden lights: anthracite metal"))
        lens = mat("lens", look(LS.LOOKS["lens"], "garden lights: a white diffuser band"))
        for lt in lights:
            m = LS.bollard_meshes(lt)
            v, f = geom2d.merge(m["body"] + m["lens"])
            slots = [0] * sum(len(x[1]) for x in m["body"]) + [1] * sum(len(x[1]) for x in m["lens"])
            name = f"landscape_{lt['id']}"
            common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_decor",
                                   status="assumed", materials=[body, lens], face_material_indices=slots)
            record(name, "site_decor", body, "garden_light", lt["reason"] + "; library gap: a parametric bollard",
                   {"method": "parametric", "along": lt.get("along")})
    if ls.get("boulders"):
        rock = mat("boulder", look(LS.LOOKS["boulder"], "boulders: a weathered rock"))
        for b in ls["boulders"]:
            v, f = LS.boulder_mesh(b)
            name = f"landscape_{b['id']}"
            common.new_mesh_object(name, v, f, collection=collection, wenart_id=name, kind="site_decor",
                                   status="assumed", materials=[rock])
            record(name, "site_decor", rock, "boulder", b["reason"], {"method": "generated"})
    out["materials"] = {k: getattr(m, "name", None) for k, m in mats.items()}
    return out


def _library_piece(entry: dict, piece: dict, z: float, name: str, collection):
    """A library model fitted to a pool piece's footprint (bpy), or None when its file is missing or broken."""
    from wenart.blender import furniture as F
    from wenart.blender import site_models as SM
    from wenart.blender import vegetation as VG

    folder = VG.assets_dir()
    asset = SM.asset_of(entry)
    path, _why = F.resolve_asset(asset, str(folder) if folder else None)
    if path is None:
        return None
    try:
        geo = F._cached_geometry(path, collection, {})
    except Exception as exc:  # noqa: BLE001 - a broken file never stops the site
        print(f"pool piece {entry.get('id')}: import failed ({exc})")
        return None
    if not geo.get("verts"):
        return None
    box = entry.get("bbox_m") or [piece["size"][0], piece["size"][1], piece["height"]]
    # uniform, never stretched; a real product keeps its own size when it fits the piece's place
    s = min(1.0, piece["size"][0] / float(box[0]), piece["size"][1] / float(box[1]))
    verts, _info = F.fit_vertices(geo["verts"], asset, {"center": piece["center"], "size": piece["size"],
                                                        "rotation_deg": piece["rotation_deg"]}, z,
                                  target_size=[float(box[0]) * s, float(box[1]) * s, float(box[2]) * s])
    return F._mesh_object(name, verts, geo["faces"], geo["materials"], geo["face_materials"], collection, name,
                          "site_decor", "assumed", uvs=geo.get("uvs"), uv_name=geo.get("uv_name"))


# site.platforms (the pipeline_final hook)
# --------------------------------------------------------------------------

# The methods vegetation.tree_object / hedge_object / grass_patch record, grouped by source for the manifest's
# ``site.vegetation_counts`` (docs/milestone13.md §7 metric 11: trees as real geometry, never a primitive).
VEGETATION_SOURCES = {"library": ("library",), "polyhaven_instances": ("polyhaven",), "sapling": ("sapling",),
                      "leaf_card": ("cards", "palm"), "proxy": ("proxy", "none", "", None)}


def vegetation_counts(summary: dict) -> dict:
    """Per-source counts of what ``build_site`` built (pure; the scene manifest's ``site.vegetation_counts``):
    ``polyhaven_instances`` (collection instances of the CC0 hero models), ``sapling`` (Sapling Tree Gen trees),
    ``leaf_card`` (card trees and palms), ``proxy`` (the low-poly stand-in when the module failed), ``trees`` (all),
    ``hedges`` and ``hedges_leaf_card`` (the ``site.hedges`` built, those with leaf cards), ``grass_patches``
    (the near-camera lawn patch when it was built)."""
    trees = [r for r in summary.get("vegetation") or [] if isinstance(r, dict)]
    hedges = [r for r in summary.get("hedges") or [] if isinstance(r, dict)]
    grass = summary.get("grass") if isinstance(summary.get("grass"), dict) else None
    out = {key: sum(1 for r in trees if r.get("method") in methods) for key, methods in VEGETATION_SOURCES.items()}
    out["trees"] = len(trees)
    out["hedges"] = len(hedges)
    out["hedges_leaf_card"] = sum(1 for r in hedges if r.get("method") == "cards")
    built_grass = bool(grass) and grass.get("method") not in (None, "", "none") and not grass.get("error")
    out["grass_patches"] = 1 if built_grass else 0
    return out


# The polygon cap of ``realize_site_instances`` (env ``WENART_REALIZE_CAP``): the leaf cards of the hedges and card
# trees and the grass clumps are geometry-nodes instances; the glTF export writes an object's evaluated mesh only
# (export_apply), so the instances reach the .glb only when realized (or through the exporter's experimental
# Geometry Nodes Instances option, docs.blender.org/manual/en/5.2/addons/scene_gltf2.html). A cap keeps the .glb
# deliverable: 1 M polygons as the documented choice (the lead may change it after P3).
REALIZE_CAP_POLYS = 1_000_000
REALIZE_CAP_ENV = "WENART_REALIZE_CAP"
VEGETATION_GROUP_PREFIX = "veg_"                # vegetation.scatter_group names every vegetation node group so


def realize_cap(env: Optional[dict] = None) -> int:
    """The polygon cap (pure): ``WENART_REALIZE_CAP`` (a non-negative integer; 0 = realize nothing), else
    ``REALIZE_CAP_POLYS``."""
    import os
    text = str((os.environ if env is None else env).get(REALIZE_CAP_ENV) or "").strip()
    if text.isdigit():
        return int(text)
    return REALIZE_CAP_POLYS


def instance_budget(items: Sequence[dict], cap_polys: int) -> dict:
    """Which vegetation node groups the export realizes under the polygon cap (pure). ``items``: one per node
    group, ``{"group", "objects": [names], "instances": n, "polygons": the polygons of all its instances}``.
    The smallest groups first (the most vegetation reaches the .glb), each taken while the running total stays
    within ``cap_polys``; the rest stay instances (in the .blend, not in the .glb). Returns ``{"cap",
    "realize": [items], "skipped": [items with "reason"], "polygons": the realized total, "polygons_all"}``."""
    cap = max(0, int(cap_polys))
    realize, skipped, total = [], [], 0
    for item in sorted(items, key=lambda it: (int(it.get("polygons") or 0), str(it.get("group")))):
        polys = int(item.get("polygons") or 0)
        if total + polys <= cap:
            realize.append(dict(item))
            total += polys
        else:
            skipped.append(dict(item, reason=f"{polys} polygons would pass the cap of {cap} ({total} realized)"))
    return {"cap": cap, "realize": realize, "skipped": skipped, "polygons": total,
            "polygons_all": sum(int(it.get("polygons") or 0) for it in items)}


def vegetation_instance_items(depsgraph, objects) -> list[dict]:
    """The ``instance_budget`` items of the scene (bpy): for every object with a NODES modifier on a vegetation
    node group (``VEGETATION_GROUP_PREFIX``), the instances the depsgraph generates for it and their polygons
    (``DepsgraphObjectInstance``: ``is_instance``, ``parent``, ``object``), summed per node group (a group is
    shared by the hedges of one species: realizing it realizes every user)."""
    by_object: dict[str, list] = {}
    for ob in objects:
        for mod in ob.modifiers:
            ng = getattr(mod, "node_group", None) if mod.type == "NODES" else None
            if ng is not None and str(ng.name).startswith(VEGETATION_GROUP_PREFIX):
                by_object.setdefault(ob.name, []).append(ng.name)
    if not by_object:
        return []
    counts: dict[str, list] = {name: [0, 0] for name in by_object}
    for inst in depsgraph.object_instances:
        if not inst.is_instance or inst.parent is None:
            continue
        parent = inst.parent.original.name if hasattr(inst.parent, "original") else inst.parent.name
        if parent not in counts:
            continue
        data = getattr(inst.object, "data", None)
        polys = len(data.polygons) if data is not None and hasattr(data, "polygons") else 0
        counts[parent][0] += 1
        counts[parent][1] += polys
    items: dict[str, dict] = {}
    for ob_name, groups in by_object.items():
        for gname in groups:
            item = items.setdefault(gname, {"group": gname, "objects": [], "instances": 0, "polygons": 0})
            item["objects"].append(ob_name)
            item["instances"] += counts[ob_name][0]
            item["polygons"] += counts[ob_name][1]
    return [items[k] for k in sorted(items)]


def realize_node_group(ng) -> bool:
    """A Realize Instances node before the group output of a vegetation node group (bpy): the instances become
    mesh geometry for the export. Idempotent (``ng["wenart_realized"]``); False when the group has no linked
    output."""
    if ng.get("wenart_realized"):
        return True
    go = next((n for n in ng.nodes if n.type == "GROUP_OUTPUT"), None)
    if go is None or not go.inputs or not go.inputs[0].links:
        return False
    link = go.inputs[0].links[0]
    src = link.from_socket
    real = ng.nodes.new("GeometryNodeRealizeInstances")
    ng.links.remove(link)
    ng.links.new(src, real.inputs["Geometry"])
    ng.links.new(real.outputs["Geometry"], go.inputs[0])
    ng["wenart_realized"] = True
    return True


def realize_site_instances(cap_polys: Optional[int] = None, objects=None) -> dict:
    """Realize the vegetation instances for a glTF export (bpy; Milestone 13 T6, the 3D pack): the leaf cards of
    the hedges and card trees and the grass clumps are geometry-nodes instances that ``export_apply`` leaves out
    of the .glb; this adds a Realize Instances node to every vegetation node group that fits under the polygon
    cap (``instance_budget``, smallest first; ``cap_polys`` None = ``realize_cap()``). Call it after the .blend is
    saved (the renders keep the light instances) and before ``bpy.ops.export_scene.gltf``. The Poly Haven hero
    trees are collection instances, not geometry nodes: the cap does not apply to them. Returns the budget with
    ``realized`` (the group names changed), ``cap``, ``polygons`` and the skipped groups with their reasons."""
    import bpy
    cap = realize_cap() if cap_polys is None else int(cap_polys)
    objects = list(objects) if objects is not None else list(bpy.data.objects)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    items = vegetation_instance_items(depsgraph, objects)
    budget = instance_budget(items, cap)
    realized = []
    for item in budget["realize"]:
        ng = bpy.data.node_groups.get(item["group"])
        if ng is not None and realize_node_group(ng):
            realized.append(item["group"])
    if realized:
        bpy.context.view_layer.update()
    budget["realized"] = realized
    budget["groups"] = len(items)
    return budget


def building_keep_out(building: dict) -> list[list[tuple[float, float]]]:
    """The polygons no platform edge builds against and no stepped band enters (pure; review of round 3): the
    building's ground outline (the rule of ``build.ground_outline`` over each level's wall outline, as
    ``build.prepare`` cuts the ground: the largest outline of the levels at or below the highest drawn ground level
    + 0.5 m, else the lowest level's; restated here because site.py must not import build.py, the stage code lists
    of ``wenart.run.stages``) and the copies' footprints (``copies.footprints``, the ground holes of ``site_plan``)."""
    from wenart.blender import copies as CP

    outlines = {}
    for lv in building.get("levels") or []:
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lv.get("id")]
        if walls:
            outlines[lv["id"]] = geom2d.wall_outline(walls)[0]
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    zs = [((g.get("z") or {}).get("value")) for g in ((site.get("ground") or {}).get("levels") or [])
          if isinstance(g, dict)]
    top = max([float(z) for z in zs if z is not None] or [0.0])
    levels = sorted(building.get("levels") or [], key=lambda lv: float(lv["elevation"]))
    touching = [lv for lv in levels if float(lv["elevation"]) <= top + 0.5 and len(outlines.get(lv["id"]) or []) >= 3]
    if not touching:
        touching = [lv for lv in levels if len(outlines.get(lv["id"]) or []) >= 3][:1]
    ground = max((outlines[lv["id"]] for lv in touching), key=G.polygon_area) if touching else []
    return ([geom2d.ccw(ground)] if len(ground) >= 3 else []) + [geom2d.ccw(fp) for fp in CP.footprints(building)]


def platforms_into_building(building: dict) -> dict:
    """``site.platforms`` of the building JSON (pure; docs/milestone13.md §13.3, the hook after the levels stage):
    the records of ``platforms(site)`` on the site's own ground surface (the levels stage's model, as the build
    reads it without the door overrides) written into ``building["site"]["platforms"]`` (an earlier run's list is
    replaced; a site without terrace, pool or parking polygons gets ``[]``), with the building and its copies as the
    keep-out (``building_keep_out``, as ``site_plan`` passes them). Returns ``{"count", "ids", "kinds"}``;
    a building without a site dict is left alone (``count`` None)."""
    import json
    site = building.get("site") if isinstance(building.get("site"), dict) else None
    if site is None:
        return {"count": None, "ids": [], "kinds": {}}
    hedges = hedges_of(building, climate_of(building)["climate"], detect=site_levers()["hedge"])[0] \
        if site_levers()["platforms"] else []
    outlines = {lv["id"]: geom2d.wall_outline([w for w in building.get("walls") or []
                                                if w.get("level_id") == lv.get("id")])[0]
                for lv in building.get("levels") or [] if isinstance(lv, dict)
                and any(w.get("level_id") == lv.get("id") for w in building.get("walls") or [])}
    pfs = json.loads(json.dumps(platforms(site, keep_out=building_keep_out(building),
                                          facades=building_facades(building), band_keep=hedge_keep_out(hedges),
                                          outlines=outlines,
                                          guard_walls=[w for w in building.get("walls") or [] if w.get("guard_of")])))
    site["platforms"] = pfs
    kinds: dict[str, int] = {}
    for pf in pfs:
        kinds[pf["kind"]] = kinds.get(pf["kind"], 0) + 1
    return {"count": len(pfs), "ids": [pf["id"] for pf in pfs], "kinds": kinds}


def main(argv=None) -> int:
    """``python -m wenart.blender.site platforms <building.json> [--out PATH]`` (CPU, no bpy): the hook of the
    pipeline_final stage that writes ``site.platforms`` into the building (in place without ``--out``). Exit 0;
    2 for a file that is not a building JSON."""
    import argparse
    import json
    import sys
    from pathlib import Path

    ap = argparse.ArgumentParser(prog="python -m wenart.blender.site")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("platforms", help="write site.platforms (one level per terrace / pool / parking) into the building")
    p.add_argument("building")
    p.add_argument("--out", default=None, help="where to write (default: the building file itself)")
    args = ap.parse_args(argv)
    path = Path(args.building)
    try:
        building = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"site platforms: {path}: {exc}", file=sys.stderr)
        return 2
    if not isinstance(building, dict):
        print(f"site platforms: {path}: not a building JSON", file=sys.stderr)
        return 2
    rec = platforms_into_building(building)
    out = Path(args.out) if args.out else path
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(building, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"SITE_PLATFORMS {out} count={rec['count']} kinds={rec['kinds']}")
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
