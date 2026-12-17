"""Exterior cameras of the whole building (docs/milestone10.md §3.3 item 1).

What: ``plan_exterior(model, building, ...)`` places the exterior views of a variant: four eye-level corner
views (1.6 m above the ground, from the plot corners, else 10-15 m from each building corner along its
diagonal, aimed so both facades show), one 3/4 aerial view (at most 30 degrees down; since the fix round after P3
the pitch that keeps the horizon in the upper part of the frame, ``AERIAL_HORIZON_FRAC``) from the corner whose two
facades carry the most openings, and one view per drawn elevation (``facade.elevations[]``: looking along its
``view_bearing_deg``, counter-clockwise from +X, else square to its side; its ``region_id``). Camera ids
``ext_<n>`` (corners 1-4, aerial 5, elevations from 6 on), kind ``exterior``, with the scene manifest's camera
fields (``variant``, ``view``, ``sides``, ``region_id``, ``dropped_reason``; docs/milestone10.md §1.6b row 11).
``create_cameras`` (bpy) makes the camera objects. ``resolve_looks`` (pure, §1.6b row 12) decides the outside
looks: documents > the brief's ``exterior:`` words > the style's ``exterior`` slots > ``style.exterior_fallback``.

Why: Feature 2 of Milestone 10: renders of the building from outside per variant (acceptance: >= 5 exterior
views per variant).

How: ``ExteriorModel`` is a triangle model of what stands outside (pure numpy, as ``camsearch``): the levels
as prisms of their outline (the level under the roof cut by the roof underside: gable ends and knee walls),
the roof's top faces, the plot walls, the trees and a coarse ground. A candidate camera is refused when it
stands inside the building, the roof, a tree crown or trunk, within ``CLEARANCE`` of a plot wall, or when its
view of the building is blocked: a 32 x 18 ray grid over its frame (``camsearch.ray_grid``, the §1.3 lens
shift convention) must see the building on at least ``MIN_BUILDING_SHARE`` of the rays, at most
``MAX_BLOCKED`` of the building rays may end on a tree or plot wall first, and the ray to the aim point must
reach the building. Milestone 13 (D8): a hedge (``site.hedges`` and the inferred boundary hedge) is an obstacle of
its own height: a ray through it counts as blocked only when the camera stands below the hedge's top (a camera above
the hedge, or one that looks over it, keeps its view); in Milestone 12 real04's hedge rows were 4 m trees and three
of seven views were dropped behind them. A refused camera moves along its diagonal (10-15 m) or towards / away from
its facade;
when no place works it is dropped and listed with the reason. Eye-level cameras stay level (pitch 0) and
frame the building with a vertical lens shift (straight verticals); the lens is chosen so the building fills
at most ``FRAME_FILL`` of the frame (``LENS_RANGE_MM``). Every plan lists the outer openings it sees
(facing the camera, centre in the frame, the ray to it unblocked): the expected openings of the checks.

Integration of the fix round after P4b (17 Oct 2026; pod P4b, real03): the policy's frontal view of the entrance
facade (E14) and the views of the drawn elevations are never dropped only because the building fills less than
``MIN_BUILDING_SHARE`` of the frame: when no candidate passes, the candidate with the best share among those that
failed on that rule alone (free, the aim visible, not blocked) is kept with a warning
(``_try(keep_best_share=True)``, ``SHARE_KEPT_WARNING``; on real03 with the overhang and the agent's fence, one of
the seven candidates was also blocked by the fence). Why: real03 is a 33 m long, 3.5 m high bungalow; its frontal view was already marginal
(share 0.0833) and the agent's roof overhang of 0.5 m pushed every candidate under 8 %, so the planner dropped
ext_6 and X6 reported "no frontal view" in the next round. The corner, aerial and entrance views keep the rule.

Fix round after P5 (22 Oct 2026; user decision (2) of 22 Oct 2026: "exterior views of long, low buildings may use a
wider or tilted framing"). What: a long, low building (``long_low``: the long side of its outline's rectangle is at
least ``LONG_LOW_RATIO`` times its height, ``z_range``) gets its eye-level corner views and its frontal view framed
closer: the camera stays on the same view line (the same corner, ``CORNER_ANGLE_DEG`` off the same facade, or square
to the entrance facade), level, at eye height, with ``EYE_LENS_MM`` and the lens shift, and moves in until the
building fills ``LONG_LOW_FILL`` of the frame width (``fill_distance``; ``FILL_TARGET`` otherwise). The rule only
adds candidates (``eye_distances``): the close place and its outward steps (``LONG_LOW_STEPS_M``: a step in would
cut the building at the frame edges) short of the Milestone 11 distance come first, then the Milestone 11 list as
before, so a view whose close places are all refused (a tree, a wall, a hedge above the eye) keeps its old place.
The plans of a long, low building record ``long_low`` (the length, the height, the ratio and the fill target), the
placement of a close place says so, and ``exterior_checks`` X6 takes the fill range ``LONG_LOW_FILL_RANGE`` for
them. Why: P4b's real03 (33.3 m long, 3.2 m high: ratio 10.4) filled 11-12 % of each corner view (ray share,
``view_check``) and 7.6 % of the frontal view at the Milestone 11 fill of 0.7: at a fixed width fill, the share of a
level view depends mainly on the building's length over height and the frame's aspect (only on them for a frontal
view), so the thin strip came from the proportions, not from a wrong distance. Moving in to 0.9 of the width
(10.5-11 m from the corners, 27 m from the entrance facade) raises the corner views to 23-25 % and the frontal view
to 14-15 %, where real02 and real04 (ratio 1.5-1.7: the rule does not fire, their plans are unchanged) frame theirs
at 20-35 %. Not done: a downward pitch or lens shift (it only moves the horizon up and adds lawn, the P4b verifier's
point 3; the level frame keeps the horizon and the sky in every view, CLAUDE.md), a wider lens (stronger perspective
at 7 m from a 33 m facade) and a wider aspect (every view renders at one resolution in render.py; at 2:1 the share
would gain about 12 %).

Fix round after P6a (22 Oct 2026; pod P6a, real04, docs/milestone13.md §14.13 decision 16). What: ``sky_share`` is the
share of a pose's ``RAY_GRID`` rays that look above the horizon (direction z > 0) and reach nothing (the sky; the
coarse ground ends, so a miss below the horizon is no sky), ``frame_check`` adds it to ``frame_fixed``'s ``fill`` and
``fits`` of the pose's view line at its lens; ``SKY_MIN_SHARE`` (3 % of the rays) is the floor the agent's eye-level
exterior camera must reach (``exterior_checks.validate_camera_override``) and X6's frontal view must reach
(``exterior_checks.frame_problem``); ``EYE_LENS_RANGE_MM`` (24-28 mm, Milestone 11 E14) is the eye-level lens range
outside a long, low building (``long_low``; CLAUDE.md, user OK of 22 Oct 2026). Why: P6a's agent camera
ext_front_entrance ((8.5, 17.5, 1.6) -> (8.5, 12.5, 2.0), 26 mm, 5 m from the 15.4 m entrance facade) was accepted and
rendered: 0 of 576 rays reach the sky, the facade spans 2.34 frame widths (both doors cut), 37 % of the pixels are
near black; every other exterior view of real02 / real03 / real04 has 17-44 % sky rays and fits its frame
(``frame_fixed``: fill 0.31-0.94).

Fix round after P6b (23 Oct 2026; pod P6b, real03; the look lens's ext_7 finding, upheld by its verifier, and the
agent lens's verifier's better fix). What: an entrance view (``entrance_views``, a ``flat_cut`` building only) is
framed on its door, not on the whole building: ``entrance_frame`` keeps the camera level and aims it at the door (the
target is the door's aim point at the camera's height; no yaw re-centring), and takes the lens shift from the building
points inside its horizontal field of view only (``facade_points``: the corners plus the prism and roof edges sampled
every ``ENTRANCE_POINT_STEP_M``, so a facade that crosses the frame between two corners outside it still counts)
together with the door's aim point. ``_try_entrance`` accepts a place only when its door is in ``visible_openings``
and ``sky_share`` reaches ``SKY_MIN_SHARE`` (``entrance_shot_problem``); else the same place level with no lens shift,
then the next distance of ``ENTRANCE_VIEW_M``; with no such place the first free one is kept with
``ENTRANCE_KEPT_WARNING`` (X6 reports its door) and with no free place the view is dropped, as before. The entrance
plan records ``sky_share`` and no ``fill`` (exterior_checks judges an entrance view by ``entrance_view_problem``, not
by the whole-building fill). The corner, aerial, elevation and frontal views keep ``_try`` unchanged. Why: P6b's ext_7
(8 m from the door of real03's 33 m facade) went through ``frame_fixed`` on all 246 building points; the agent's
round-3 roof edit (overhang 0.5 -> 0.6 m) moved the re-centred yaw so that the wall corner at (30.13, 0.15) lay 0.17 m
in front of the camera plane, beside the camera: its tangents set the lens shift to -0.72 (clamped to -0.35), the
frame looked 26 degrees down onto the path and the boundary hedge (the round's site edit; 46 % of the image), with no
sky and the door out of the frame (X6 major in the final, critical-only round). Overhangs of 0.55-0.8 m all broke the
same way, 0, 0.3 and 0.5 m did not (the verifiers' replays); on a plain 33 m box the old frame turned so far to the
building's middle that the door was never in it. Now, on P6b's building_final with overhang 0.5-0.8 m and the fence
none or hedge, ext_7 aims at (15.603, 0.0003, 1.45) with a shift of +0.004 to +0.009, the door d_L0_019 in the frame,
18-19 % sky, the building on 57-59 % of the rays and no hedge ray; real02 and real04 (not ``flat_cut``) plan no
entrance view and keep every plan.

Looks round L2 (13 Dec 2026; diagnosis R2, user: "Terrible renders continues you need to fix them"). What: the view set is
chosen with the sun. ``plan_exterior(sun=..., main=..., log=...)`` gives every kept view a ``sun`` record
(``sun_view_record``: the offset of its direction from the sun's azimuth, the ``sunlit_share`` of its building rays through
``sunlit_stats`` (face turned to the sun, shadow ray free), the status ``sunlit`` / ``shaded`` / ``into_sun`` against
``SUN_MIN_OFFSET_DEG`` and ``SUNLIT_MIN_SHARE``). A corner slot whose default view is shaded or looks into the sun tries the
same facade nearer square on, the corner's other facade, then the other corners (``CORNER_ANGLES_DEG``; a facade turned
away from the sun is not planned), each at least ``VIEW_APART_DEG`` from the views kept; at most ``SHADED_VIEWS_MAX`` shaded
corner view stays, only where it shows a facade no sunlit view shows (drawn elevations and the frontal view are never dropped
for their light and take that allowance first); the aerial is tried from every corner in the order of the openings and stays
one view; the corner views take ``CORNER_LENS_MM`` (35, range 32-40), the Milestone 11 26 mm only where no place at 35 is
free. The thresholds are ``BUILTIN`` (a copy of the ``exterior_sun:`` block of wenart/defaults.yaml); the log lists every
candidate with its offset, sunlit share and why it was kept or not. Why: real19 and real13 of pod 9cptbj0ife95m0 had ext_3
4-5 degrees off the sun and ext_4, ext_5 and one more view mostly in shade (3.2-3.5 stops under the sunlit face), at a 26 mm
lens 14-20 m from the near corner. Without ``sun`` the set is chosen as before (the corner lens apart).

Looks round L9 (17 Dec 2026): the shade test is made with the hour search of round L7 (``daylight.py``). Why: L2 judged every
candidate slot with ONE project sun, before L7 chose an hour per view; today's real19 lost ext_1 (21 % sunlit under its azimuth
135) and ext_3 that way and rendered 3 views (``exterior_views_short``), real13 lost ext_1, and L7 then found an hour with the sun
behind the camera for every surviving view. What: ``plan_exterior(daylight=...)`` (``build.daylight_plan_input``; None where
``daylight.enabled`` is false, an agent or a mood keeps the sun, or a drawn north keeps round L5's sun) gives each candidate view
its own best hour: ``daylight.hour_candidates`` ranks the hours of the day (sun behind the camera within
``sun_behind_camera_max_deg``, elevation inside the band, the climate's latitude, one sun-path turn for the project:
``daylight.best_turn`` over the fixed views and the default corner views), the sunlit share is measured with the first hour of
the ranking and the next ones (``sun_hour_search``, at most ``hour_search_params()['max_hours']``), and the first that reaches
``SUNLIT_MIN_SHARE`` is the view's hour. A slot is dropped for shade only when no hour of the range reaches it. The hour is
stored on the plan (``plan["sun_hour"]``, ``plan["sun"]`` is measured with it) and ``build.apply_daylight`` takes it as its first
try (``daylight.choose_hour(first_hour=...)``: no second search). The log's ``daylight`` block lists, per slot, the hour and the
sunlit share before (project sun) and after; a dropped slot names the best hour tried and its share.
"""
from __future__ import annotations

import math
import time
from typing import Optional, Sequence

import numpy as np

from wenart import geometry as G
from wenart.blender import geom2d
from wenart.blender import roof as R
from wenart.blender import site as S
from wenart.levels.rules import entrance_eligible as _eligible     # the one rule (S5, review 3)

EYE_HEIGHT = 1.6
AERIAL_PITCH_DEG = 30.0                                 # the cap of the aerial view's downward pitch
# Fix round after P3 (16-17 Oct 2026). What: the aerial view (ext_5) pitches only so far down that the horizon line
# lies at AERIAL_HORIZON_FRAC of the frame height (copies.pitch_for_horizon for AERIAL_LENS_MM, at most
# AERIAL_PITCH_DEG), and its lens is at most AERIAL_LENS_MM (frame() may pick a wider one, never a longer one).
# Why: P3's ext_5 (30 degrees down, 26.87 mm) had the horizon at 1.27 of the frame height: lawn at the top, no sky;
# CLAUDE.md: "the sky, the sun and the horizon are always in the image". A longer lens than the one the pitch was
# chosen for would push the horizon out of the frame again (at 16 degrees frame() picks about 40 mm for real04).
# How: the candidates keep their distance to the aim (the building centre); only the pitch, so the height and the
# horizontal offset, change; a wider lens than the guess only lowers the horizon in the frame.
AERIAL_HORIZON_FRAC = 0.86                              # the horizon line in the upper part of the frame
AERIAL_LENS_MM = 26.0                                   # the aerial's longest lens (as EYE_LENS_MM)
DIAGONAL_M = (12.0, 10.0, 11.0, 13.0, 14.0, 15.0)      # nominal first, then along the diagonal
PLOT_CORNER_INSET = 0.6
ELEVATION_STEPS = (1.0, 0.85, 0.7, 0.55, 0.4)          # fractions of the fit distance tried for an elevation
SENSOR_MM = 36.0
RESOLUTION = (1920, 1080)
LENS_RANGE_MM = (14.0, 50.0)
FRAME_FILL = 0.85
MAX_SHIFT_Y = 0.35
RAY_GRID = (32, 18)
MIN_BUILDING_SHARE = 0.08
# Integration after P4b (module docstring): the warning of a policy view kept at its best share under the floor.
SHARE_KEPT_WARNING = ("kept: no candidate passed; the best free one fills {share:.1%} of the frame (< {floor:.0%}) "
                      "and is kept (the policy view is never dropped for its share alone)")
MAX_BLOCKED = 0.35
CLEARANCE = 0.3
CLIP_END = 3000.0                                       # beyond the flat ground (site.HORIZON_M)
# Milestone 11 (docs/milestone11.md §1.1 E14, §4.1 X6, §7): the eye-level views of the main (entrance) facade.
# Looks round L2 (13 Dec 2026, module docstring): the exterior view set is chosen with the sun. A copy of the
# ``exterior_sun:`` block of wenart/defaults.yaml (Blender's Python has no PyYAML; tests/test_looksL2_sun_views_20261213.py
# pins the two).
BUILTIN = {
    "min_offset_deg": 45.0, "sunlit_min_share": 0.5, "shaded_views_max": 0, "view_apart_deg": 30.0,
    "corner_lens_mm": 35.0, "corner_lens_range_mm": [32.0, 40.0], "corner_angles_deg": [30.0, 15.0],
    "shadow_skip": ["tree", "plot_wall", "neighbour_fence", "hedge", "ground"], "normal_eps_m": 0.05,
    "sun_to_main_facade_deg": 45.0,
    "hour_search": True, "hour_search_max_hours": 17,
}
# Merge round M2 (13 Dec 2026, finding 8 of the combined review): three sun angles serve three purposes. ``sun_to_main_facade_deg`` (45)
# AIMS the sun at the main facade where no north arrow is drawn. ``min_offset_deg`` (45) REFUSES a view of the choice that looks
# within it of the sun's azimuth (the sky of such a view stays white at any exposure), except the fixed views (entrance, drawn
# elevation), which are exempt and kept. ``render.SKY_INTO_SUN_DEG`` (30) only RECORDS, for the report, that a rendered view looks into
# the sun (``sky_pull.into_sun``): it refuses nothing, so an exempt view 30 to 45 degrees off the sun is ``into_sun`` in this module's
# log but not in the render's record. They are not one threshold; a shared helper would hide that.
SUN_MIN_OFFSET_DEG = BUILTIN["min_offset_deg"]            # no view looks within this of the sun's azimuth
SUNLIT_MIN_SHARE = BUILTIN["sunlit_min_share"]            # a sunlit view: at least this share of its building rays lit
SHADED_VIEWS_MAX = BUILTIN["shaded_views_max"]            # shaded corner views allowed in a set (0: none; the fixed views are exempt)
VIEW_APART_DEG = BUILTIN["view_apart_deg"]                # corner views of a set look along lines this far apart
CORNER_LENS_MM = BUILTIN["corner_lens_mm"]                # the eye-level 3/4 views' lens (32-40 mm)
CORNER_LENS_RANGE_MM = tuple(BUILTIN["corner_lens_range_mm"])
CORNER_ANGLES_DEG = tuple(BUILTIN["corner_angles_deg"])    # the angles off a facade a corner view tries: the first is the default
SHADOW_SKIP = tuple(BUILTIN["shadow_skip"])               # labels that cast no shadow
SUN_TO_MAIN_FACADE_DEG = BUILTIN["sun_to_main_facade_deg"]   # no north arrow: the sun this far off the main facade's normal
NORMAL_EPS_M = BUILTIN["normal_eps_m"]                    # a shadow ray starts this far off the face
# looks round L9: ``BUILTIN["hour_search"]`` (the planner's shade test is made with the daylight hour search) and
# ``BUILTIN["hour_search_max_hours"]`` (at most this many hours of the day's ranking measured per candidate view) are read through
# ``hour_search_params()`` only (review M1: one accessor, no constant that a test override of BUILTIN would not reach)
EYE_LENS_MM = 26.0                                      # 24-28 mm (frontal, elevation, entrance views and the 3/4 fallback)
EYE_LENS_RANGE_MM = (24.0, 28.0)                        # fix round after P6a: E14's range (outside a long, low one); looks round L2: or CORNER_LENS_RANGE_MM


def eye_lens_ok(lens: float) -> bool:
    """Looks round L2 (pure): ``lens`` lies in the eye-level range ``EYE_LENS_RANGE_MM`` (frontal, elevation and entrance
    views) or in ``CORNER_LENS_RANGE_MM`` (the 3/4 views)."""
    return any(lo - 1e-6 <= float(lens) <= hi + 1e-6 for lo, hi in (EYE_LENS_RANGE_MM, CORNER_LENS_RANGE_MM))
SKY_MIN_SHARE = 0.03                                    # fix round after P6a: rays that look up into the sky
ENTRANCE_POINT_STEP_M = 0.5                             # fix round after P6b: facade samples of an entrance frame
ENTRANCE_KEPT_WARNING = "kept: no place shows the door {door} with the sky ({why})"   # fix round after P6b
CORNER_ANGLE_DEG = 30.0                                 # off the facade a corner view faces (30/60 instead of 45)
FILL_RANGE = (0.6, 0.8)                                 # the building's share of the frame width
FILL_TARGET = 0.7
DISTANCE_SCAN_M = (6.0, 80.0, 0.5)
MOVE_STEPS_M = (0.0, 2.0, 4.0, -1.5, 6.0, 9.0, 12.0)      # a blocked eye-level view moves out (or a little in)
# Fix round after P5 (module docstring): the closer framing of a long, low building's corner and frontal views.
LONG_LOW_RATIO = 5.0                                    # the outline rectangle's long side over the building's height
LONG_LOW_FILL = 0.9                                     # the share of the frame width those views aim at
LONG_LOW_FILL_RANGE = (FILL_RANGE[0], LONG_LOW_FILL)    # X6's fill range for them (exterior_checks)
LONG_LOW_STEPS_M = tuple(s for s in MOVE_STEPS_M if s >= 0.0)   # a blocked close view only moves out
LONG_LOW_NOTE = " (long, low building, {length:.1f} m long and {height:.1f} m high: framed closer)"
KIND = "exterior"
# 13 Dec 2026 (looks round L3, review pass 2 B1): an eye-level view is refused when a neighbour's fence crosses its line to
# the aim within ``fence_sight_clear_m`` of the camera (the view would be a board fence), and no eye-level camera stands in a
# neighbouring plot (below ``neighbour_plot_top_m`` over its ground)
# (named in ``site.INFERRED_STREET``: ``fence_sight_clear_m``, ``neighbour_plot_top_m``; wenart/defaults.yaml)

LABELS = {"nothing": 0, "building": 1, "plot_wall": 2, "tree": 3, "ground": 4, "copy": 5,    # copy: 11 Oct 2026
          "hedge": 6,                                                                           # hedge: Milestone 13
          "neighbour": 7,              # 2 Nov 2026: the neighbouring houses (site.neighbour_houses)
          "neighbour_fence": 8}        # 14 Dec 2026 (looks round L6): a neighbour's fence piece or gate (it was a plot_wall)


# --------------------------------------------------------------------------
# The outside looks (docs/milestone10.md §1.6b rows 12, 14; §4.8)
# --------------------------------------------------------------------------

EXTERIOR_SLOTS = ("facade", "roof", "window_frame", "door", "paving", "garden")
# wenart/defaults.yaml ``style.exterior_fallback`` (Blender's Python has no PyYAML; tests/test_blender_exterior.py
# keeps this copy equal to the file). Colour "walls" = the interior wall colour of the style; "interior" = the
# interior slot's look, seen from outside.
EXTERIOR_FALLBACK = {"facade": {"material": "render", "colour": "walls"},
                     "roof": {"material": "concrete_tiles", "colour": "anthracite"},
                     "window_frame": "interior", "door": "interior",
                     "paving": {"material": "paving", "colour": "grey"},
                     "garden": {"material": "grass", "colour": None}}
# Looks of the details the build adds (no drawing, brief or style names them): slug, colour, reason.
BUILD_LOOKS = {"sill": ("stone", None, "exterior sill not drawn"),
               "light_well": ("concrete", None, "light well: concrete (not drawn)"),
               "railing": ("steel_brushed", None, "railing not drawn: steel rail and glass panel"),
               "soffit": ("soffit", None, "roof soffit: painted (not drawn)"),
               "bark": ("bark", None, "parametric tree"), "foliage": ("foliage", None, "parametric tree"),
               "ground": ("soil", None, "neutral ground (brief site: ground)")}


def build_finish_slugs(style: Optional[dict] = None) -> list[tuple[str, str]]:
    """``[(slug, part)]``: every vocabulary slug the outside build puts on by itself, whatever the style names (pure).

    What (fix round after P3, 16-17 Oct 2026): the retaining walls and kerbs of the platforms (``site.PLATFORM_LOOKS``)
    and the site's own fallbacks (``site.SITE_FALLBACK_LOOKS``: railing, fence, neutral concrete), the plinth and the
    window surrounds of the style family (``facade.family_rules``), the facade kit (``facade.KIT_LOOKS``) and the
    details of ``BUILD_LOOKS``; each slug once, in that order, ``part`` naming where it goes (``platform_wall``,
    ``plinth``, ``kit_gutter``, ``railing_fallback`` ...).
    Why: P3's real04 retaining, terrace and pool walls (29 objects) and the plinth were flat untextured boxes: their
    slug ``concrete_exposed`` names the Poly Haven set concrete_wall_001, which the assets stage never fetched (the
    style profile names none of these slugs; ``wenart.assets.fetch`` fetched the style's sets and the shell slots').
    How: one source of truth for the assets stage (``wenart.assets.fetch.site_texture_rows`` keeps the slugs with a
    texture set) and for the build fingerprint (``build.referenced_asset_ids``)."""
    from wenart.blender import facade as FA

    rows: list[tuple[str, str]] = [(S.PLATFORM_LOOKS["wall"][0], "platform_wall"),
                                   (S.PLATFORM_LOOKS["kerb"][0], "platform_kerb")]
    rows += [(slug, f"{name}_fallback") for name, slug in S.SITE_FALLBACK_LOOKS.items()]
    # 27 Oct 2026: the floors of the labelled outdoor spaces by kind and the wood ceiling under their covers
    rows += [(slug, "outdoor_floor") for slug in sorted(set(S.OUTDOOR_FLOOR_LOOKS.values()) | {S.OUTDOOR_FLOOR_DEFAULT})]
    rows += [(S.OUTDOOR_SOFFIT_LOOK[0], "outdoor_soffit")]
    # 28 Oct 2026: the outdoor floors by use of the style family (grading.floor_set: terrace, steps and edging, garden
    # path, drive), so the gravel path or the travertine deck has its texture set
    from wenart.blender import grading as GR
    fs = GR.floor_set(None, (style or {}).get("family"))
    rows += [(fs[use]["material"], f"floor_{use}") for use in ("terrace", "steps", "path", "drive")]
    # 1 Nov 2026 (lessons UL248, UL249): the landscape's beds, lawn edges, borders, planters, lights and boulders
    from wenart.blender import landscape as LS
    rows += [(slug, f"landscape_{part}") for part, slug in LS.LOOKS.items()]
    rules = FA.family_rules(style)
    rows += [(rules.get("plinth"), "plinth"), (rules.get("surround"), "window_surround")]
    sch = FA.scheme_of(style)
    rows += [(sch["main"][0], "scheme_main"), (sch.get("base"), "scheme_base"), (sch.get("accent"), "scheme_accent")]
    rows += [(slug, f"kit_{kind}") for kind, (slug, _colour, _why) in FA.KIT_LOOKS.items()]
    rows += [(slug, f"build_{name}") for name, (slug, _colour, _why) in BUILD_LOOKS.items()]
    # 2 Nov 2026: the neighbouring houses' plaster, roofs and panes (site.NEIGHBOUR_HOUSES)
    rows += S.neighbour_house_slugs()      # looks round L6: the cladding, roofs, windows, doors, plinth and trim of every type
    out, seen = [], set()
    for slug, part in rows:
        if slug and slug not in seen:
            seen.add(slug)
            out.append((str(slug), part))
    return out


def look_from_words(slot: str, phrase: str) -> Optional[dict]:
    """``{"material", "colour"}`` of a brief phrase for an exterior slot, None when no material word matches: track
    C's tables (``wenart.style.profile.exterior_look_from_words``: vocabulary slugs such as
    ``aluminium_anthracite``, ``steel_black``, ``paving_stone``; colours of ``wenart/style/colours.py``; track F
    switched to them, docs/milestone10.md §1.6b row 20)."""
    from wenart.style.profile import exterior_look_from_words

    look, _notes = exterior_look_from_words(slot, str(phrase or ""))
    if not look or not look.get("material"):
        return None
    return {"material": look["material"], "colour": look.get("colour")}


def _asset_of(slug: Optional[str]) -> Optional[str]:
    """The vocabulary's asset id of a slug (``wenart.style.profile.asset_of``), None when it has none."""
    from wenart.style.profile import asset_of

    return asset_of(slug)


def _wall_colour(style: dict) -> tuple[Optional[str], Optional[list], str]:
    """``(colour name, linear rgb, how)`` of the style's interior walls: the slot's ``colour`` name, else the
    flat colour of its material (``vocabulary.MATERIALS``)."""
    walls = style.get("walls") if isinstance(style.get("walls"), dict) else {}
    if walls.get("colour"):
        return str(walls["colour"]), None, f"the style's wall colour {walls['colour']!r}"
    slug = walls.get("material") or "plaster_white"
    try:
        from wenart.style.vocabulary import MATERIALS
        flat = (MATERIALS.get(slug) or {}).get("flat")
    except ImportError:
        flat = None
    if flat:
        return None, [round(float(v), 4) for v in flat], f"the flat colour of the style's wall material {slug!r}"
    return "white", None, f"the style's wall material {slug!r} has no flat colour: white"


def _look(material, colour, source: str, reason: str, rgb=None, asset=None, evidence=None) -> dict:
    return {"material": material, "colour": colour, "rgb": rgb, "asset": asset, "source": source,
            "assumed": source in ("fallback", "build", "inferred"), "reason": reason, "evidence": list(evidence or [])}


def resolve_looks(building: dict, style: dict, brief=None) -> dict:
    """The outside looks of the whole building (pure; §1.6b row 12): per slot of ``EXTERIOR_SLOTS`` the first
    of the documents (``facade.faces`` with side ``all`` and no wall or z band: the whole facade;
    ``roof.covering``), the brief's ``exterior:`` words (``look_from_words``; ``brief`` a ``load_brief`` result
    or a values dict, None = the building's stored brief), the style profile's ``exterior`` slot (track C:
    ``{material|slug, colour, source, assumed}``; an assumed entry counts as the fallback) and
    ``style.exterior_fallback`` (the style's copy, else ``EXTERIOR_FALLBACK``; colour ``walls`` = the interior
    wall colour, ``interior`` = the inside slot); then the looks the build adds (``BUILD_LOOKS``, the plot wall
    = the facade's). Each look: ``{"material", "colour", "rgb", "asset", "source": documents | brief | style |
    fallback | build, "assumed", "reason", "evidence"}``; a brief phrase that names no material adds
    ``warnings``. Recorded in the scene manifest (``exterior_looks``), never written back."""
    from wenart import views as V

    facade = building.get("facade") if isinstance(building.get("facade"), dict) else {}
    roof = building.get("roof") if isinstance(building.get("roof"), dict) else {}
    style = style or {}
    ext = style.get("exterior") if isinstance(style.get("exterior"), dict) else {}
    fallback = style.get("exterior_fallback") if isinstance(style.get("exterior_fallback"), dict) else EXTERIOR_FALLBACK
    words, _ = V.brief_value(building, brief, "exterior")
    words = words if isinstance(words, dict) else {}
    out: dict = {}
    for slot in EXTERIOR_SLOTS:
        look, warnings = None, []
        if slot == "facade":
            whole = [f for f in facade.get("faces") or [] if isinstance(f, dict) and f.get("material")
                     and (f.get("side") or "all") == "all" and not f.get("wall_id") and not f.get("z_range")]
            if whole:
                f = whole[0]
                look = _look(f["material"], f.get("colour"), "documents", f"facade.faces: the whole facade "
                             f"({f.get('source') or 'drawn'})", evidence=f.get("evidence"))
        elif slot == "roof" and roof.get("covering") and roof.get("covering_source") != "inferred":
            look = _look(roof["covering"], roof.get("covering_colour"), "documents",
                         f"roof.covering ({roof.get('covering_source') or 'drawn'})")
        phrase = str(words.get(slot) or "").strip()
        e = ext.get(slot)
        if look is None and phrase:
            if isinstance(e, dict) and e.get("source") == "brief" and (e.get("material") or e.get("slug")) \
                    and not e.get("assumed"):
                # The style profile read the same words (track C): its entry, with the asset it fetched (review
                # #29/#34: the scene, style.json and the fetched assets agree).
                look = _look(e.get("material") or e.get("slug"), e.get("colour"), "brief",
                             f"brief exterior.{slot}: {phrase!r} (as the style profile reads it)", asset=e.get("asset"))
            else:
                found = look_from_words(slot, phrase)
                if found:
                    look = _look(found["material"], found["colour"], "brief", f"brief exterior.{slot}: {phrase!r}",
                                 asset=_asset_of(found["material"]))
                else:
                    warnings.append(f"brief exterior.{slot} {phrase!r}: no known material word; the next source "
                                    f"decides")
        if look is None and isinstance(e, dict) and (e.get("material") or e.get("slug")) and not e.get("assumed"):
            src = "brief" if e.get("source") == "brief" else "style"
            look = _look(e.get("material") or e.get("slug"), e.get("colour"), src, f"style profile exterior.{slot}",
                         asset=e.get("asset"))
        if look is None and slot == "roof" and (roof.get("covering_default") or roof.get("covering_source") == "inferred"
                                                 and roof.get("covering")):
            # round S8 (review 1, S1): the covering the roof's inference names, below the brief and the style: never
            # "from the documents"; the slug is a vocabulary finish (style/finishes.py)
            slug = str(roof.get("covering_default") or roof.get("covering"))
            known = look_from_words(slot, slug.replace("_", " "))
            slug = known["material"] if known else slug
            look = _look(slug, roof.get("covering_colour") or (known or {}).get("colour"), "inferred",
                         f"roof.covering_default: {slug} inferred ({(roof.get('inference') or {}).get('rule') or 'roof inference'}: "
                         f"no drawing, brief or style names the roof covering)", asset=_asset_of(slug))
        if look is None and isinstance(e, dict) and (e.get("material") or e.get("slug")):
            look = _look(e.get("material") or e.get("slug"), e.get("colour"), "fallback",
                         f"style profile exterior.{slot} (assumed)", asset=e.get("asset"))
        if look is None:
            fb = fallback.get(slot, EXTERIOR_FALLBACK.get(slot))
            if fb == "interior":
                inside = style.get(slot) if isinstance(style.get(slot), dict) else {}
                default = "painted_metal_white" if slot == "window_frame" else "wood_oak_light"
                look = _look(inside.get("material") or default, inside.get("colour"), "fallback",
                             f"style.exterior_fallback: the interior {slot} seen from outside",
                             asset=inside.get("asset"))
            else:
                fb = fb if isinstance(fb, dict) else {}
                colour, rgb, how = fb.get("colour"), None, None
                if colour == "walls":
                    colour, rgb, how = _wall_colour(style)
                reason = f"style.exterior_fallback: {fb.get('material')}" + (f" in {colour}" if colour else "") + \
                         (f" ({how})" if how else "")
                look = _look(fb.get("material") or "render", colour, "fallback", reason, rgb=rgb)
        if slot == "facade" and look["source"] == "fallback":
            # No drawing, brief or style word names the facade: the style family's facade scheme (user request of
            # 24 Oct 2026): its render colour here, its base and accent claddings as faces (``facade.scheme_faces``).
            from wenart.blender import facade as FA

            sch = FA.scheme_of(style)
            material, colour = sch["main"]
            try:
                from wenart.style import colours as C
                rgb = tuple(round(float(v), 4) for v in C.linear_rgb(colour))
            except (ImportError, KeyError, ValueError):
                rgb = None
            look = _look(material, colour, "fallback", f"facade scheme ({sch['family']}): {material} in {colour} "
                         f"(no drawing, brief or style names the facade)", rgb=rgb, asset=_asset_of(material))
            look["scheme"] = {"family": sch["family"], "base": sch["base"], "accent": sch["accent"]}
        if warnings:
            look["warnings"] = warnings
        out[slot] = look
    for name, (slug, colour, reason) in BUILD_LOOKS.items():
        out[name] = _look(slug, colour, "build", reason)
    out["plot_wall"] = dict(out["facade"], source="build", assumed=True, evidence=[],
                            reason="plot wall finish not drawn: the facade's look")
    return out


# --------------------------------------------------------------------------
# The model
# --------------------------------------------------------------------------

class ExteriorModel:
    """Triangles with labels (``LABELS``) plus the solids used for the inside tests (pure numpy)."""

    def __init__(self):
        self.tris: list = []
        self.labels: list[int] = []
        self.prisms: list[tuple] = []          # (outline, z0, top planes or None, z1) of the building
        self.copy_prisms: list[tuple] = []     # (outline, z0, z1) of the other buildings on the plot (11 Oct 2026)
        self.neighbour_prisms: list[tuple] = []  # (footprint, z0, z1) of the neighbouring houses (2 Nov 2026)
        self.roof: Optional[dict] = None        # the roof model
        self.walls: list[tuple] = []            # plot walls: (start, end, half thickness, z top)
        self.trees: list[tuple] = []            # (centre, rx, ry, z0 crown, z1 crown, trunk radius, ground z)
        self.hedges: list[tuple] = []           # Milestone 13: (start, end, half width, z top) per hedge segment
        self.neighbour_plots: list[list] = []   # 13 Dec 2026 (L3): the neighbouring plots (no eye-level camera stands in one)
        self.neighbour_fences: list[tuple] = []  # 13 Dec 2026 (L3): (start, end) of every neighbour fence piece and gate
        self.terrain: Optional[dict] = None
        self.outline: list = []
        self.z_range = (0.0, 0.0)
        self._arrays = None
        self.tops: list[float] = []             # the highest z of every triangle (the hedge rule of view_check)
        # looks round L8 (15 Dec 2026): which neighbour a triangle belongs to (a house id, a plot id for its fence; None
        # elsewhere) and the site plan's own neighbour records, so a view refused only for an inferred neighbour can change it
        self.owners: list = []
        self.neighbour_prism_owner: list = []   # the house id of every ``neighbour_prisms`` entry
        self.neighbour_site: Optional[dict] = None     # ``site_plan["neighbour_houses"]`` (its ``houses`` list is changed in place)
        self.neighbour_plot_rings: dict = {}    # plot id -> its ring (the far-side step of ``relax_house``)
        self.site_assumed: Optional[list] = None       # ``site_plan["assumed"]`` (the house entries follow a change)
        self.relax_log: list = []               # every KEPT change of an inferred neighbour (``relax_neighbours``; rolled back with the street)
        self.relax_tries: list = []             # review pass 1 (F4): every step tried, kept or undone, with the share after it (never rolled back)
        self.relax_view: Optional[str] = None   # the view the tries below are for

    def fence_on_sight(self, pos, aim) -> Optional[float]:
        """The distance from ``pos`` to the nearest neighbour fence piece that crosses the line to ``aim`` within
        ``INFERRED_STREET["fence_sight_clear_m"]`` (None: none does)."""
        from shapely.geometry import LineString, Point
        if not self.neighbour_fences:
            return None
        line = LineString([(float(pos[0]), float(pos[1])), (float(aim[0]), float(aim[1]))])
        best = None
        for a, b in self.neighbour_fences:
            hit = line.intersection(LineString([a, b]))
            if hit.is_empty:
                continue
            d = Point(float(pos[0]), float(pos[1])).distance(hit)
            if d <= S.INFERRED_STREET["fence_sight_clear_m"] and (best is None or d < best):
                best = d
        return best

    def add_mesh(self, verts, faces, label: str, owner: Optional[str] = None) -> None:
        code = LABELS[label]
        for f in faces:
            for k in range(1, len(f) - 1):
                tri = (verts[f[0]], verts[f[k]], verts[f[k + 1]])
                self.tris.append(tri)
                self.labels.append(code)
                self.owners.append(owner)
                self.tops.append(max(float(tri[0][2]), float(tri[1][2]), float(tri[2][2])))
        self._arrays = None

    def arrays(self):
        if self._arrays is None:
            t = np.asarray(self.tris, dtype=np.float64).reshape(-1, 3, 3)
            self._arrays = (t[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0], np.asarray(self.labels, dtype=np.int32),
                            np.asarray(self.tops, dtype=np.float64))
        return self._arrays

    def add_neighbour_house(self, h: dict) -> None:
        """One neighbouring house: its plain massing (looks round L6: the planner's cheap ray casts), owned by its id, and
        its prism (no camera stands in it)."""
        v, f, _slots = S.neighbour_house_shell(h)
        self.add_mesh(v, f, "neighbour", owner=h["id"])
        self.neighbour_prisms.append(([tuple(p) for p in h["footprint"]], float(h["base_z"]), float(h["top_z"])))
        self.neighbour_prism_owner.append(h["id"])

    def rebuild_neighbour_houses(self) -> None:
        """Rebuild every neighbouring house of ``neighbour_site`` after one was changed (looks round L8)."""
        keep = [i for i, code in enumerate(self.labels) if code != LABELS["neighbour"]]
        self.tris = [self.tris[i] for i in keep]
        self.labels = [self.labels[i] for i in keep]
        self.owners = [self.owners[i] for i in keep]
        self.tops = [self.tops[i] for i in keep]
        self.neighbour_prisms.clear()
        self.neighbour_prism_owner.clear()
        for h in (self.neighbour_site or {}).get("houses") or []:
            self.add_neighbour_house(h)
        self._arrays = None

    def neighbour_unrelax(self) -> bool:
        """Put the street back as it was planned before any view changed a house (N1, looks round L8): a planner run on a
        street that a former run relaxed (``site.neighbour_houses_relaxed`` of a built building) starts from the original one, so
        the slot that was refused there is refused again and the relax finds it again (a replan gives the same views). True when
        something was put back."""
        import copy

        site = self.neighbour_site
        orig = (site or {}).get("relax_original")
        if not orig or not site.get("relaxed"):
            return False
        houses = site["houses"]
        for hid, o in sorted(orig.items(), key=lambda kv: kv[1]["index"]):
            h = copy.deepcopy(o["house"])
            at = next((i for i, x in enumerate(houses) if x.get("id") == hid), None)
            if at is not None:
                houses[at] = h
            else:
                houses.insert(min(int(o["index"]), len(houses)), h)
            if self.site_assumed is not None:
                self.site_assumed[:] = [a for a in self.site_assumed
                                        if a.get("field") not in (f"neighbour_house:{hid}", f"neighbour_house:{h.get('plot')}")]
                self.site_assumed.append({"object": "site", "field": f"neighbour_house:{hid}", "value": h["footprint"],
                                          "reason": h["reason"]})
        site["skipped"][:] = [x for x in site.get("skipped") or [] if not x.get("relaxed")]
        site.pop("relaxed", None)
        self.relax_log.clear()
        self.rebuild_neighbour_houses()
        return True

    def undo_tries(self, start: int, why: str) -> None:
        """The tries from ``start`` on that were kept are undone now (the place was not the slot's view, or refused after all):
        their rows stay in ``relax_tries`` as ``undone`` with the reason (review pass 1, F4)."""
        for row in self.relax_tries[start:]:
            if row["status"] == "kept":
                row.update(status="undone", reason=f"{row['reason']}; undone afterwards: {why}")

    def house(self, owner) -> Optional[dict]:
        return next((h for h in (self.neighbour_site or {}).get("houses") or [] if h.get("id") == owner), None)

    def house_is_inferred(self, owner) -> bool:
        """Whether the house ``owner`` is the pipeline's own guess (no document draws it): ``inferred`` is not False and
        its ``source`` is not a drawn one. A house that is not in the site plan's records is not ours to change."""
        h = self.house(owner)
        return h is not None and h.get("inferred") is not False and str(h.get("source") or "inferred") == "inferred"

    def neighbour_snapshot(self) -> dict:
        import copy

        site = self.neighbour_site or {}
        return {"houses": copy.deepcopy(site.get("houses") or []), "skipped": copy.deepcopy(site.get("skipped") or []),
                "assumed": copy.deepcopy(self.site_assumed) if self.site_assumed is not None else None,
                "relaxed": copy.deepcopy(site.get("relaxed") or [])}

    def street_state(self) -> dict:
        """The street as it stands after a planning pass (looks round L9, review R1): ``neighbour_snapshot`` plus the kept relaxes
        (``relax_log``), the originals they were made from (``site.relax_original``) and how many ``relax_tries`` rows exist."""
        import copy

        site = self.neighbour_site or {}
        return {"street": self.neighbour_snapshot(), "relax_log": copy.deepcopy(self.relax_log),
                "relax_original": copy.deepcopy(site.get("relax_original")), "tries": len(self.relax_tries)}

    def restore_street(self, state: dict) -> None:
        """Put the street back as ``street_state`` found it (the other planning pass's houses, relaxes and ``relax_original`` go)."""
        self.neighbour_restore(state["street"])
        self.relax_log[:] = state["relax_log"]
        site = self.neighbour_site
        if site is not None:
            if state["relax_original"] is None:
                site.pop("relax_original", None)
            else:
                site["relax_original"] = state["relax_original"]

    def undo_try_rows(self, start: int, stop: Optional[int], why: str) -> None:
        """The kept rows of ``relax_tries[start:stop]`` are ``undone`` now with ``why`` (a planning pass that was not kept)."""
        for row in self.relax_tries[start:stop]:
            if row["status"] == "kept":
                row.update(status="undone", reason=f"{row['reason']}; undone afterwards: {why}")

    def neighbour_restore(self, snap: dict) -> None:
        """Put the neighbours back as ``neighbour_snapshot`` found them (the lists change in place: the site plan's own)."""
        site = self.neighbour_site
        if site is None:
            return
        site["houses"][:] = snap["houses"]
        site.setdefault("skipped", [])[:] = snap["skipped"]
        if snap["relaxed"]:
            site["relaxed"] = snap["relaxed"]
        else:
            site.pop("relaxed", None)
        if self.site_assumed is not None and snap["assumed"] is not None:
            self.site_assumed[:] = snap["assumed"]
        self.rebuild_neighbour_houses()

    def cast(self, origin, dirs: np.ndarray, skip: Sequence[str] = (), want_tops: bool = False,
             want_normals: bool = False, want_index: bool = False):
        """``(labels, t)`` of rays ``origin + t d`` (Moller-Trumbore over every triangle); label 0 and t = inf
        where nothing is hit. ``skip``: labels to look through. ``want_tops`` (Milestone 13) adds the hit
        triangle's highest z as a third array (-inf where nothing is hit). ``want_normals`` (looks round L2) adds, then,
        the hit triangle's unit normal turned to face the ray (n x 3; zeros where nothing is hit). ``want_index`` (looks
        round L8) adds, last, the hit triangle's index in the model's lists (``owners``; -1 where nothing is hit)."""
        v0, e1, e2, lab, tops = self.arrays()
        d = np.asarray(dirs, dtype=np.float64).reshape(-1, 3)
        n = d.shape[0]
        best_t = np.full(n, np.inf)
        best_l = np.zeros(n, dtype=np.int32)
        best_top = np.full(n, -np.inf)
        best_i = np.full(n, -1, dtype=np.int64)

        def result():
            out = (best_l, best_t)
            if want_tops:
                out += (best_top,)
            if want_normals:
                nrm = np.zeros((n, 3))
                hit = best_i >= 0
                if hit.any():
                    c = np.cross(e1[best_i[hit]], e2[best_i[hit]])
                    c /= np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-12)
                    flip = np.einsum("ij,ij->i", c, d[hit]) > 0.0
                    c[flip] *= -1.0
                    nrm[hit] = c
                out += (nrm,)
            if want_index:
                out += (np.where(best_i >= 0, kept_at[np.maximum(best_i, 0)], -1) if len(kept_at) else best_i,)
            return out

        kept_at = np.arange(len(lab))
        if not len(lab):
            return result()
        keep = ~np.isin(lab, [LABELS[s] for s in skip]) if skip else np.ones(len(lab), dtype=bool)
        kept_at = kept_at[keep]
        v0, e1, e2, lab, tops = v0[keep], e1[keep], e2[keep], lab[keep], tops[keep]
        o = np.asarray(origin, dtype=np.float64)
        dx, dy, dz = d[:, 0:1], d[:, 1:2], d[:, 2:3]                              # n x 1
        for start in range(0, len(lab), 2048):
            sl = slice(start, start + 2048)
            a0, a1, a2, al, atop = v0[sl], e1[sl], e2[sl], lab[sl], tops[sl]
            # Moller-Trumbore on the components (looks round L2: the same arithmetic as np.cross / einsum, about 3 times
            # faster: the n x m x 3 broadcast is what cost the planner minutes on a building with trees)
            a1x, a1y, a1z = a1[:, 0][None, :], a1[:, 1][None, :], a1[:, 2][None, :]
            a2x, a2y, a2z = a2[:, 0][None, :], a2[:, 1][None, :], a2[:, 2][None, :]
            px = dy * a2z - dz * a2y                                              # d x e2, n x m
            py = dz * a2x - dx * a2z
            pz = dx * a2y - dy * a2x
            det = px * a1x + py * a1y + pz * a1z
            with np.errstate(divide="ignore", invalid="ignore"):
                inv = 1.0 / det
                s = o[None, :] - a0                                               # m x 3
                sx, sy, sz = s[:, 0][None, :], s[:, 1][None, :], s[:, 2][None, :]
                u = (px * sx + py * sy + pz * sz) * inv
                qx, qy, qz = sy * a1z - sz * a1y, sz * a1x - sx * a1z, sx * a1y - sy * a1x     # s x e1, 1 x m
                v = (dx * qx + dy * qy + dz * qz) * inv
                t = (a2x * qx + a2y * qy + a2z * qz) * inv
                ok = (np.abs(det) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
            t = np.where(ok, t, np.inf)
            j = np.argmin(t, axis=1)
            tj = t[np.arange(n), j]
            closer = tj < best_t
            best_t = np.where(closer, tj, best_t)
            best_l = np.where(closer, al[j], best_l)
            best_top = np.where(closer, atop[j], best_top)
            best_i = np.where(closer, start + j, best_i)
        return result()

    def occluded(self, points: np.ndarray, direction, skip: Sequence[str] = ()) -> np.ndarray:
        """Looks round L2 (pure numpy): which of ``points`` (n x 3) a ray along ``direction`` (one unit vector, to the
        sun) meets a triangle of the model on (bool n; ``skip``: labels that cast no shadow). The same Moller-Trumbore
        test as ``cast`` with one shared direction."""
        v0, e1, e2, lab, _tops = self.arrays()
        pts = np.asarray(points, dtype=np.float64).reshape(-1, 3)
        out = np.zeros(len(pts), dtype=bool)
        if not len(lab) or not len(pts):
            return out
        keep = ~np.isin(lab, [LABELS[s] for s in skip]) if skip else np.ones(len(lab), dtype=bool)
        v0, e1, e2 = v0[keep], e1[keep], e2[keep]
        d = np.asarray(direction, dtype=np.float64).reshape(3)
        dx, dy, dz = float(d[0]), float(d[1]), float(d[2])
        for start in range(0, len(v0), 1024):
            sl = slice(start, start + 1024)
            a0, a1, a2 = v0[sl], e1[sl], e2[sl]
            px = dy * a2[:, 2] - dz * a2[:, 1]                                    # d x e2, m
            py = dz * a2[:, 0] - dx * a2[:, 2]
            pz = dx * a2[:, 1] - dy * a2[:, 0]
            det = px * a1[:, 0] + py * a1[:, 1] + pz * a1[:, 2]
            with np.errstate(divide="ignore", invalid="ignore"):
                inv = 1.0 / det
                sx = pts[:, 0:1] - a0[:, 0][None, :]                               # n x m
                sy = pts[:, 1:2] - a0[:, 1][None, :]
                sz = pts[:, 2:3] - a0[:, 2][None, :]
                u = (sx * px + sy * py + sz * pz) * inv
                qx, qy, qz = sy * a1[:, 2] - sz * a1[:, 1], sz * a1[:, 0] - sx * a1[:, 2], sx * a1[:, 1] - sy * a1[:, 0]
                v = (dx * qx + dy * qy + dz * qz) * inv
                t = (a2[:, 0] * qx + a2[:, 1] * qy + a2[:, 2] * qz) * inv
                ok = (np.abs(det) > 1e-12)[None, :] & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
            out |= ok.any(axis=1)
        return out

    # ------------------------------------------------------------------
    def inside(self, p) -> Optional[str]:
        """What solid ``p`` is in (or within ``CLEARANCE`` of a plot wall), None when free."""
        x, y, z = (float(v) for v in p)
        for outline, z0, planes, z1 in self.prisms:
            if z0 - CLEARANCE <= z <= z1 + CLEARANCE and (G.point_in_polygon((x, y), outline)
                                                          or geom2d.distance_to_polygon_edges((x, y), outline) < CLEARANCE):
                top = z1 if planes is None else min(z1, R.surface_z(planes, x, y))
                if z <= top + CLEARANCE:
                    return "building"
        for outline, z0, z1 in self.copy_prisms:
            if z0 - CLEARANCE <= z <= z1 + CLEARANCE and (G.point_in_polygon((x, y), outline)
                                                          or geom2d.distance_to_polygon_edges((x, y), outline) < CLEARANCE):
                return "copy"
        for outline, z0, z1 in self.neighbour_prisms:          # 2 Nov 2026: no camera inside a neighbouring house
            if z0 - CLEARANCE <= z <= z1 + CLEARANCE and (G.point_in_polygon((x, y), outline)
                                                          or geom2d.distance_to_polygon_edges((x, y), outline) < CLEARANCE):
                return "neighbour"
        if self.roof is not None and self.roof.get("equations") and G.point_in_polygon((x, y), self.roof["outline"]):
            top = R.top_z(self.roof, x, y)
            if top - self.roof["thickness"] - CLEARANCE <= z <= top + CLEARANCE:
                return "roof"
        for (a, b, half, ztop) in self.walls:
            if G.point_segment_distance((x, y), a, b) < half + CLEARANCE and z <= ztop + CLEARANCE:
                return "plot_wall"
        for (a, b, half, ztop) in self.hedges:
            if G.point_segment_distance((x, y), a, b) < half + CLEARANCE and z <= ztop + CLEARANCE:
                return "hedge"
        if self.neighbour_plots and (self.terrain is None or z < S.ground_z(self.terrain, x, y) + S.INFERRED_STREET["neighbour_plot_top_m"]):
            for ring in self.neighbour_plots:     # 13 Dec 2026 (L3): no eye-level camera stands in a neighbour's fenced plot
                if G.point_in_polygon((x, y), ring):
                    return "neighbour plot"
        for (cx, cy), rx, ry, z0, z1, trunk, gz in self.trees:
            zc, rz = (z0 + z1) / 2.0, (z1 - z0) / 2.0
            if ((x - cx) / (rx + CLEARANCE)) ** 2 + ((y - cy) / (ry + CLEARANCE)) ** 2 + \
                    ((z - zc) / (rz + CLEARANCE)) ** 2 <= 1.0:
                return "tree"
            if math.hypot(x - cx, y - cy) < trunk + CLEARANCE and gz <= z <= z0:
                return "tree"
        if self.terrain is not None and z < S.ground_z(self.terrain, x, y) + 0.5:
            return "ground"
        return None


def level_prisms(building: dict, levels: Sequence[dict], roof_model: Optional[dict]) -> list[tuple]:
    """``[(outline, z0, top planes or None, z1)]``: per level its outer outline (``geom2d.wall_outline``)
    from its floor (minus the slab under it) to the next floor; the level under the roof up to the roof
    underside (clipped by its planes), a top level without roof to its ceiling + 0.3 m."""
    out = []
    order = sorted(levels, key=lambda lv: float(lv["elevation"]))
    slabs = {s.get("above_level_id"): s for s in building.get("slabs") or []}
    for i, lv in enumerate(order):
        walls = [w for w in building.get("walls") or [] if w.get("level_id") == lv["id"]]
        outline, _ = geom2d.wall_outline(walls)
        if len(outline) < 3:
            continue
        z0 = float(lv["elevation"]) - float((slabs.get(lv["id"]) or {}).get("thickness") or 0.0)
        planes = None
        if i + 1 < len(order):
            z1 = float(order[i + 1]["elevation"])
        elif roof_model is not None and roof_model.get("convex") and roof_model.get("over_level_id") == lv["id"]:
            planes = R.underside(roof_model)
            # the highest underside point is a plane corner (the ridge), not an outline corner
            z1 = max(R.surface_z(planes, float(p[0]), float(p[1])) for pl in roof_model["planes"] for p in pl["points"])
        else:
            z1 = float(lv["elevation"]) + float(lv["ceiling_height"]) + 0.3
        out.append((outline, z0, planes, z1))
    return out


def build_model(building: dict, levels: Sequence[dict], roof_model: Optional[dict], site_plan: Optional[dict]
                ) -> ExteriorModel:
    """The ``ExteriorModel`` of a variant (pure): its levels, roof, plot walls, trees and a coarse ground."""
    m = ExteriorModel()
    # 27 Oct 2026: a stepped hip roof (``parts``) is built and seen like a convex one (roof.top_z, roof.roof_solid)
    m.roof = roof_model if roof_model and (roof_model.get("convex") or roof_model.get("parts")) else None
    for outline, z0, planes, z1 in level_prisms(building, levels, roof_model):
        m.prisms.append((outline, z0, planes, z1))
        for piece in geom2d.convex_pieces(outline):
            v, f = geom2d.prism(piece, z0, z1)
            if planes is not None:
                v, f = R.clip_solid_below(v, f, planes)
            m.add_mesh(v, f, "building")
        m.outline = outline if not m.outline or G.polygon_area(outline) > G.polygon_area(m.outline) else m.outline
    if m.roof is not None:
        v, f, slots = R.roof_solid(m.roof)
        m.add_mesh(v, [face for face, s in zip(f, slots) if s != R.SLOT_SOFFIT], "building")
    zs = [z for p in m.prisms for z in (p[1], p[3])] + ([m.roof["ridge_z"]] if m.roof and m.roof.get("ridge_z") else [])
    m.z_range = (min(zs), max(zs)) if zs else (0.0, 3.0)
    # 11 Oct 2026 (real04): the other buildings on the plot are obstacles of their own label
    from wenart.blender import copies as CP
    top = m.z_range[1]
    for c in CP.copies_of(building):
        dz = float(c.get("dz") or 0.0)
        for outline, z0, _planes, z1 in m.prisms:
            moved = CP.move_polygon(c, outline)
            m.copy_prisms.append((moved, z0 + dz, max(z1, top) + dz))
            for piece in geom2d.convex_pieces(moved):
                v, f = geom2d.prism(piece, z0 + dz, z1 + dz)
                m.add_mesh(v, f, "copy")
        if m.roof is not None:
            v, f, slots = R.roof_solid(m.roof)
            mv = [(*CP.move_point(c, q[:2]), q[2] + dz) for q in v]
            m.add_mesh(mv, [face for face, s_ in zip(f, slots) if s_ != R.SLOT_SOFFIT], "copy")
    if site_plan is not None:
        m.terrain = site_plan["terrain"]
        ext = site_plan["extent"]
        v, f = S.draped_faces(ext, [site_plan["outline"]] + list(site_plan.get("copy_holes") or []), m.terrain,
                              step=max(4.0, S.grid_step(ext)))
        m.add_mesh(v, f, "ground")
        for wall in site_plan["plot_walls"]:
            v, f, info = S.plot_wall_parts(wall, m.terrain)
            m.add_mesh(v, f, "plot_wall")
            m.walls.append((tuple(wall["start"]), tuple(wall["end"]), info["thickness"] / 2.0, info["z_range"][1]))
        for seg in (site_plan.get("inferred") or {}).get("boundary") or []:     # Milestone 11: hedge or fence
            v, f, info = S.boundary_parts(seg, m.terrain)
            if seg["kind"] == "hedge":                 # Milestone 13: a hedge is a low obstacle of its own height
                m.add_mesh(v, f, "hedge")
                m.hedges.append((tuple(seg["start"]), tuple(seg["end"]), S.INFERRED["hedge_thickness"] / 2.0,
                                 info["z_range"][1]))
                continue
            m.add_mesh(v, f, "plot_wall")
            m.walls.append((tuple(seg["start"]), tuple(seg["end"]), S.INFERRED["fence_post"] / 2.0, info["z_range"][1]))
        # fix round after P3: plants stand on the surface under them (a terrace's level), as build_site builds them
        stand = S.stand_terrain(m.terrain, site_plan.get("platforms") or [])
        for h in site_plan.get("hedges") or []:        # Milestone 13: the drawn hedge rows (site.hedges)
            v, f, info = S.hedge_parts(h, stand)
            if not f:
                continue
            m.add_mesh(v, f, "hedge")
            pts = [(float(x), float(y)) for x, y in h["polyline"]]
            for a, b in zip(pts, pts[1:]):
                m.hedges.append((a, b, float(h["width_m"]) / 2.0, info["z_range"][1]))
        # 2 Nov 2026: the neighbouring houses (site.neighbour_houses) block the view like another building and no
        # camera stands in one (their panes are no obstacle of their own)
        nh = site_plan.get("neighbour_houses")
        m.neighbour_site = nh if isinstance(nh, dict) else None      # looks round L8: the records ``relax_house`` changes in place
        m.site_assumed = site_plan.get("assumed") if isinstance(site_plan.get("assumed"), list) else None
        m.neighbour_plot_rings = {nb.get("id"): [tuple(q) for q in nb.get("polygon") or []]
                                  for nb in site_plan.get("neighbours") or [] if nb.get("id")}
        for h in (nh or {}).get("houses") or []:
            m.add_neighbour_house(h)
        # 13 Dec 2026 (looks round L3, review pass 2 B1): the neighbours' fenced plots. The fence is an obstacle of its own
        # (a closed wall of the fence's height: the boards' gaps are ignored, as for the hedge) and no eye-level camera stands
        # in a plot: the frontal view of real19 stood behind a neighbour's gate, 4.7 m in front
        for nb in site_plan.get("neighbours") or []:
            if len(nb.get("polygon") or []) >= 3:
                m.neighbour_plots.append([tuple(q) for q in nb["polygon"]])
            for seg in nb.get("fence") or []:
                wall = {"start": seg["start"], "end": seg["end"], "thickness": S.FENCE["post"],
                        "height": {"value": S.FENCE["height_m"], "method": "assumed"}}
                v, f, info = S.plot_wall_parts(wall, m.terrain)
                m.add_mesh(v, f, "neighbour_fence", owner=nb.get("id"))
                m.neighbour_fences.append((tuple(seg["start"]), tuple(seg["end"])))
                m.walls.append((tuple(seg["start"]), tuple(seg["end"]), S.FENCE["post"] / 2.0, info["z_range"][1]))
        for item in site_plan["trees"]:
            parts = S.tree_parts(item, stand)
            for mesh in (parts["trunk"], parts["crown"]):
                if mesh is not None:
                    m.add_mesh(*mesh, "tree")
            if parts["trunk"] is not None:
                size = [float(v) for v in (item.get("size") or [1.0, 1.0])[:2]]
                z0, z1 = parts["crown_z"]
                m.trees.append(((float(item["center"][0]), float(item["center"][1])), size[0] / 2.0, size[1] / 2.0,
                                z0, z1, S.DEFAULTS["trunk_radius"], parts["ground_z"]))
    return m


# --------------------------------------------------------------------------
# Framing and checks
# --------------------------------------------------------------------------

def _basis(position, target) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    f = np.asarray(target, dtype=np.float64) - np.asarray(position, dtype=np.float64)
    f /= np.linalg.norm(f)
    r = np.cross(f, [0.0, 0.0, 1.0])
    r = np.array([1.0, 0.0, 0.0]) if np.linalg.norm(r) < 1e-9 else r / np.linalg.norm(r)
    return f, r, np.cross(r, f)


def _column(model: ExteriorModel, x: float, y: float, z0: float, planes, z1: float) -> list[tuple]:
    """The bottom and top point of a prism's facade at ``(x, y)``: the top under the roof planes, the bottom on the
    lowest ground just outside (a facade open to a lower side shows down to it)."""
    top = z1 if planes is None else min(z1, R.surface_z(planes, x, y))
    gz = min(S.ground_z(model.terrain, x + dx, y + dy) for dx in (-0.3, 0.3) for dy in (-0.3, 0.3)) \
        if model.terrain is not None else z0
    return [(x, y, max(z0, gz)), (x, y, top)]


def building_points(model: ExteriorModel) -> np.ndarray:
    """Corner points of the building (every prism corner at its bottom and top, the roof outline at the
    eaves and the ridge points) for the framing."""
    pts = []
    for outline, z0, planes, z1 in model.prisms:
        for x, y in outline:
            pts += _column(model, float(x), float(y), z0, planes, z1)
    if model.roof is not None:
        for plane in model.roof["planes"]:
            pts += [tuple(float(c) for c in p) for p in plane["points"]]
    return np.asarray(pts, dtype=np.float64)


def facade_points(model: ExteriorModel, step: float = ENTRANCE_POINT_STEP_M) -> np.ndarray:
    """Fix round after P6b (module docstring; pure): ``building_points`` plus points at most ``step`` apart along
    every prism outline edge (bottom and top, as ``_column``) and every roof plane edge: the facade and the eaves that
    cross an entrance view's frame between two corners outside it."""
    pts = [tuple(p) for p in building_points(model)]

    def between(p, q):
        n = int(math.ceil(math.dist(p, q) / step))
        return [tuple(p[i] + (q[i] - p[i]) * j / n for i in range(len(p))) for j in range(1, n)]

    for outline, z0, planes, z1 in model.prisms:
        for p, q in zip(outline, list(outline[1:]) + list(outline[:1])):
            for x, y in between((float(p[0]), float(p[1])), (float(q[0]), float(q[1]))):
                pts += _column(model, x, y, z0, planes, z1)
    if model.roof is not None:
        for plane in model.roof["planes"]:
            poly = [tuple(float(c) for c in p) for p in plane["points"]]
            for p, q in zip(poly, poly[1:] + poly[:1]):
                pts += between(p, q)
    return np.asarray(pts, dtype=np.float64)


def frame(position, target, points: np.ndarray, level: bool = True) -> tuple[float, float, list, Optional[str]]:
    """``(lens_mm, shift_y, target, warning)`` that fit ``points`` into the frame from ``position``: the yaw
    re-centred on the points' horizontal extent; a level camera (``level``) keeps pitch 0 and centres the
    points vertically with the lens shift (at most ``MAX_SHIFT_Y``); the lens is the longest one in
    ``LENS_RANGE_MM`` with the points within ``FRAME_FILL`` of the frame."""
    pos = np.asarray(position, dtype=np.float64)
    tgt = np.asarray(target, dtype=np.float64)
    if level:
        tgt = np.array([tgt[0], tgt[1], pos[2]])
    for _ in range(2):                                       # re-centre the yaw on the horizontal extent
        f, r, u = _basis(pos, tgt)
        v = points - pos
        depth = v @ f
        ok = depth > 0.1
        if not ok.any():
            return LENS_RANGE_MM[0], 0.0, tgt.tolist(), "the building is behind the camera"
        a = (v[ok] @ r) / depth[ok]
        ac = (a.min() + a.max()) / 2.0
        dist = np.linalg.norm(tgt - pos)
        yaw_turn = math.atan(ac)
        c, s = math.cos(-yaw_turn), math.sin(-yaw_turn)
        d = tgt - pos
        tgt = pos + np.array([c * d[0] - s * d[1], s * d[0] + c * d[1], d[2]]) * (dist / max(np.linalg.norm(d), 1e-9))
    f, r, u = _basis(pos, tgt)
    v = points - pos
    depth = v @ f
    ok = depth > 0.1
    a = (v[ok] @ r) / depth[ok]
    b = (v[ok] @ u) / depth[ok]
    warning = None
    th_h = max(abs(a.min()), abs(a.max())) / FRAME_FILL
    aspect = RESOLUTION[1] / RESOLUTION[0]
    shift_y = 0.0
    if level:
        bc = (b.min() + b.max()) / 2.0
        hb = (b.max() - b.min()) / 2.0 / FRAME_FILL
        th = max(th_h, hb / aspect, 1e-6)
        lens = SENSOR_MM / (2.0 * th)
        lens = min(LENS_RANGE_MM[1], max(LENS_RANGE_MM[0], lens))
        shift_y = bc * lens / SENSOR_MM
        if abs(shift_y) > MAX_SHIFT_Y:
            warning = f"lens shift {shift_y:+.2f} limited to {math.copysign(MAX_SHIFT_Y, shift_y):+.2f}"
            shift_y = math.copysign(MAX_SHIFT_Y, shift_y)
    else:
        hb = max(abs(b.min()), abs(b.max())) / FRAME_FILL
        th = max(th_h, hb / aspect, 1e-6)
        lens = min(LENS_RANGE_MM[1], max(LENS_RANGE_MM[0], SENSOR_MM / (2.0 * th)))
    if SENSOR_MM / (2.0 * th) < LENS_RANGE_MM[0] - 1e-6:
        warning = (warning + "; " if warning else "") + f"the building does not fit at {LENS_RANGE_MM[0]:g} mm"
    return round(float(lens), 2), round(float(shift_y), 4), [round(float(c), 4) for c in tgt], warning


def frame_fixed(position, target, points: np.ndarray, lens: float) -> dict:
    """A level camera with a fixed ``lens`` (Milestone 11 E14): the yaw re-centred on the points' horizontal extent
    (as ``frame``), the vertical lens shift that centres them (at most ``MAX_SHIFT_Y``). Returns ``{"lens_mm",
    "shift_y", "target", "fill": the share of the frame width the points span, "fits": every point in the frame,
    "warning"}``."""
    pos = np.asarray(position, dtype=np.float64)
    tgt = np.array([float(target[0]), float(target[1]), pos[2]])
    for _ in range(2):
        f, r, u = _basis(pos, tgt)
        v = points - pos
        depth = v @ f
        ok = depth > 0.1
        if not ok.any():
            return {"lens_mm": lens, "shift_y": 0.0, "target": tgt.tolist(), "fill": 0.0, "fits": False,
                    "warning": "the building is behind the camera"}
        a = (v[ok] @ r) / depth[ok]
        ac = (a.min() + a.max()) / 2.0
        dist = np.linalg.norm(tgt - pos)
        c, s_ = math.cos(-math.atan(ac)), math.sin(-math.atan(ac))
        d = tgt - pos
        tgt = pos + np.array([c * d[0] - s_ * d[1], s_ * d[0] + c * d[1], d[2]]) * (dist / max(np.linalg.norm(d), 1e-9))
    f, r, u = _basis(pos, tgt)
    v = points - pos
    depth = v @ f
    ok = depth > 0.1
    a = (v[ok] @ r) / depth[ok]
    b = (v[ok] @ u) / depth[ok]
    tan_h = SENSOR_MM / (2.0 * lens)
    tan_v = tan_h * RESOLUTION[1] / RESOLUTION[0]
    fill = float((a.max() - a.min()) / (2.0 * tan_h))
    bc = (b.min() + b.max()) / 2.0
    shift_y = bc * lens / SENSOR_MM
    warning = None
    if abs(shift_y) > MAX_SHIFT_Y:
        warning = f"lens shift {shift_y:+.2f} limited to {math.copysign(MAX_SHIFT_Y, shift_y):+.2f}"
        shift_y = math.copysign(MAX_SHIFT_Y, shift_y)
    centre_b = shift_y * SENSOR_MM / lens
    fits = bool(ok.all() and fill <= 1.0 and b.max() - centre_b <= tan_v and centre_b - b.min() <= tan_v)
    return {"lens_mm": float(lens), "shift_y": round(float(shift_y), 4), "target": [round(float(c), 4) for c in tgt],
            "fill": round(fill, 4), "fits": fits, "warning": warning}


def entrance_frame(position, aim, points: np.ndarray, lens: float) -> dict:
    """Fix round after P6b (module docstring; pure): the frame of an entrance view: a level camera aimed at the door
    (the target is ``aim``'s x, y at the camera's height: no yaw re-centring on the building) with the vertical lens
    shift that centres the building points in its horizontal field of view (``points``, ``facade_points``: depth over
    0.1 m and within the half width of ``lens``) together with the door's aim point, at most ``MAX_SHIFT_Y``. Returns
    ``frame_fixed``'s keys; ``fill`` and ``fits`` are None (an entrance view frames its door, not the building:
    exterior_checks judges it by ``entrance_view_problem``)."""
    pos = np.asarray(position, dtype=np.float64)
    tgt = np.array([float(aim[0]), float(aim[1]), pos[2]])
    f, r, u = _basis(pos, tgt)
    v = np.asarray(points, dtype=np.float64).reshape(-1, 3) - pos
    depth = v @ f
    ok = depth > 0.1
    safe = np.where(ok, depth, 1.0)
    a = (v @ r) / safe
    b = (v @ u) / safe
    seen = ok & (np.abs(a) <= SENSOR_MM / (2.0 * lens) + 1e-9)
    d = np.asarray(aim, dtype=np.float64) - pos
    bs = np.concatenate([b[seen], [float(d @ u) / max(float(d @ f), 1e-6)]])
    shift_y = (bs.min() + bs.max()) / 2.0 * lens / SENSOR_MM
    warning = None
    if abs(shift_y) > MAX_SHIFT_Y:
        warning = f"lens shift {shift_y:+.2f} limited to {math.copysign(MAX_SHIFT_Y, shift_y):+.2f}"
        shift_y = math.copysign(MAX_SHIFT_Y, shift_y)
    return {"lens_mm": float(lens), "shift_y": round(float(shift_y), 4), "target": [round(float(c), 4) for c in tgt],
            "fill": None, "fits": None, "warning": warning}


def entrance_shot_problem(door: Optional[str], visible: Sequence[str], sky: float) -> Optional[str]:
    """Fix round after P6b (module docstring; pure): why an entrance view's pose is refused: its door is not in
    ``visible`` (``visible_openings``) or under ``SKY_MIN_SHARE`` of its rays reach the sky (``sky_share``); None
    when it shows both."""
    parts = []
    if door and door not in visible:
        parts.append(f"the door {door} is not in the frame")
    if sky < SKY_MIN_SHARE - 1e-9:
        parts.append(f"{sky:.0%} sky (< {SKY_MIN_SHARE:.0%})")
    return "; ".join(parts) or None


def fill_distance(model: "ExteriorModel", origin, direction, aim, points: np.ndarray, lens: float = EYE_LENS_MM,
                  fill_target: float = FILL_TARGET) -> tuple[float, dict]:
    """The distance along ``direction`` from ``origin`` (a building corner or a facade centre) at which a level
    camera with ``lens`` sees the whole building filling about ``fill_target`` of the frame width (the first scanned
    distance with the fill at most ``fill_target`` and every point in the frame); ``(distance, frame_fixed
    record)``. ``fill_target`` (fix round after P5): ``FILL_TARGET``, or ``LONG_LOW_FILL`` for a long, low
    building (``long_low``)."""
    lo, hi, step = DISTANCE_SCAN_M
    best = None
    dist = lo
    while dist <= hi + 1e-9:
        p = (origin[0] + direction[0] * dist, origin[1] + direction[1] * dist)
        pos = (p[0], p[1], _eye(model, *p))
        rec = frame_fixed(pos, aim, points, lens)
        best = (dist, rec)
        if rec["fits"] and rec["fill"] <= fill_target + 1e-9:
            return dist, rec
        dist += step
    return best


def long_low(model: "ExteriorModel") -> Optional[dict]:
    """Fix round after P5 (module docstring; pure): ``{"length_m", "height_m", "ratio", "fill_target"}`` of a long,
    low building, whose eye-level corner and frontal views are framed to ``LONG_LOW_FILL`` of the frame width; None
    for any other building (or without an outline). ``length_m``: the long side of the outline's rectangle
    (``geom2d.oriented_rectangle``); ``height_m``: the model's ``z_range`` (the lowest floor or slab to the roof top);
    long and low when ``length_m >= LONG_LOW_RATIO * height_m`` (P4b's real03: 33.3 / 3.2 = 10.4; real02 and
    real04: 1.5-1.7)."""
    if len(model.outline) < 3:
        return None
    rect = geom2d.oriented_rectangle(model.outline)
    length = 2.0 * max(float(h) for h in rect["half"])
    height = float(model.z_range[1]) - float(model.z_range[0])
    if height <= 1e-6 or length < LONG_LOW_RATIO * height:
        return None
    return {"length_m": round(length, 3), "height_m": round(height, 3), "ratio": round(length / height, 3),
            "fill_target": LONG_LOW_FILL}


def sky_share(model: "ExteriorModel", position, target, lens: float, shift_y: float = 0.0) -> float:
    """Fix round after P6a (module docstring; pure): the share of the pose's ``RAY_GRID`` rays (``camsearch.ray_grid``
    at ``lens`` with ``shift_y``) that look above the horizon (direction z > 0) and hit nothing in ``model``: the
    sky in the frame. A ray below the horizon that misses the coarse ground is not counted (an aerial looking down
    past the ground's edge has misses but no sky)."""
    from wenart.blender import camsearch

    a, b = camsearch.ray_grid(RAY_GRID, lens_mm=lens, sensor_mm=SENSOR_MM, resolution=RESOLUTION, shift_y=shift_y)
    dirs = camsearch.camera_directions(position, target, a, b)
    labels, _t = model.cast(position, dirs)
    up = dirs[:, 2] > 1e-9
    return round(float(np.count_nonzero(up & (labels == LABELS["nothing"]))) / max(1, len(labels)), 4)


def frame_check(model: "ExteriorModel", position, target, lens: float, points: Optional[np.ndarray] = None,
                shift_y: float = 0.0) -> dict:
    """Fix round after P6a (module docstring; pure): ``{"fill", "fits", "frame_target", "sky_share"}`` of an exterior
    pose: ``frame_fixed``'s fill and fit of the building (``points``, default ``building_points(model)``) from the
    pose's place at ``lens`` (level, the yaw re-centred on the building: can this place frame the building?), the
    target of that re-centred frame (``frame_target``: X6 checks that it still looks square at the main facade), and
    ``sky_share`` of the pose itself."""
    pts = building_points(model) if points is None else points
    rec = frame_fixed(position, target, pts, lens)
    return {"fill": rec["fill"], "fits": bool(rec["fits"]), "frame_target": [float(c) for c in rec["target"]],
            "sky_share": sky_share(model, position, target, lens, shift_y)}


def eye_distances(d_policy: float, d_close: Optional[float] = None) -> list[tuple[float, bool]]:
    """Fix round after P5 (module docstring; pure): ``[(distance, close)]`` an eye-level corner or frontal view tries,
    in order, along its view line. ``d_policy``: the Milestone 11 distance (``FILL_TARGET``); the list is
    ``d_policy + MOVE_STEPS_M``, as before. ``d_close`` (a long, low building: the distance at ``LONG_LOW_FILL``)
    puts the closer places ``d_close + LONG_LOW_STEPS_M`` short of ``d_policy`` in front of that list (``close``
    True); the rule only adds candidates, so a view whose close places are all blocked keeps its Milestone 11 place.
    A Milestone 11 distance already in the close list is not tried twice; distances under ``DISTANCE_SCAN_M[0]`` are
    left out."""
    out = []
    if d_close is not None:
        out += [(d_close + s, True) for s in LONG_LOW_STEPS_M if d_close + s < d_policy - 1e-6]
    out += [(d_policy + s, False) for s in MOVE_STEPS_M
            if not any(abs(d_policy + s - dist) < 1e-6 for dist, _close in out)]
    return [(dist, close) for dist, close in out if dist >= DISTANCE_SCAN_M[0]]


def view_check(model: ExteriorModel, position, target, lens: float, shift_y: float, aim) -> dict:
    """The ray check of a camera: ``{"building_share", "blocked", "aim_visible", "ok", "why", "hedge_blocked",
    "hedge_over", "offenders" (looks round L8: the ids of the neighbouring houses that block it, most rays first)}``. Milestone 13 (D8): a building ray that ends on a hedge counts as blocked only when the camera
    stands below that hedge's top (``hedge_blocked``); a camera above the hedge looks over it (``hedge_over``: the
    share of the building rays that pass through a hedge under the camera), and the aim ray may pass a hedge the
    same way."""
    from wenart.blender import camsearch

    a, b = camsearch.ray_grid(RAY_GRID, lens_mm=lens, sensor_mm=SENSOR_MM, resolution=RESOLUTION, shift_y=shift_y)
    dirs = camsearch.camera_directions(position, target, a, b)
    labels, _t, tops, hit = model.cast(position, dirs, want_tops=True, want_index=True)
    clear, _ = model.cast(position, dirs, skip=("plot_wall", "tree", "copy", "hedge", "neighbour_fence", "neighbour"))
    building = labels == LABELS["building"]
    reach = clear == LABELS["building"]
    cam_z = float(position[2])
    hedge_hit = (labels == LABELS["hedge"]) & reach
    over = hedge_hit & (tops < cam_z)                     # the camera stands above the hedge: it looks over it
    blocked_mask = (labels != LABELS["building"]) & reach & ~over
    n_reach = max(1, int(reach.sum()))
    blocked = float(blocked_mask.sum()) / n_reach
    # review pass 1 (F5): the neighbouring houses that block the building (the most rays first; ``relax_neighbours`` changes the inferred ones)
    counts: dict = {}
    for j in hit[blocked_mask & (labels == LABELS["neighbour"])]:
        owner = model.owners[int(j)] if 0 <= int(j) < len(model.owners) else None
        if owner is not None:
            counts[owner] = counts.get(owner, 0) + 1
    offenders = [o for o, _k in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))]
    share = float(building.mean())
    d = np.asarray(aim, dtype=np.float64) - np.asarray(position, dtype=np.float64)
    lab, _, top = model.cast(position, d[None, :] / np.linalg.norm(d), want_tops=True)
    aim_ok = int(lab[0]) == LABELS["building"]
    if not aim_ok and int(lab[0]) == LABELS["hedge"] and float(top[0]) < cam_z:
        lab2, _ = model.cast(position, d[None, :] / np.linalg.norm(d), skip=("hedge",))
        aim_ok = int(lab2[0]) == LABELS["building"]
        if aim_ok:
            lab = lab2
    why = None
    if blocked > MAX_BLOCKED:
        why = f"{blocked:.0%} of the view of the building is blocked by trees, the plot wall or another building"
    elif share < MIN_BUILDING_SHARE:
        why = f"the building fills {share:.0%} of the frame (< {MIN_BUILDING_SHARE:.0%})"
    elif not aim_ok:
        names = {v: k for k, v in LABELS.items()}
        why = f"the line of sight to the building ends on {names.get(int(lab[0]), 'nothing')}"
    return {"building_share": round(share, 4), "blocked": round(blocked, 4), "aim_visible": aim_ok,
            "ok": why is None, "why": why, "hedge_blocked": round(float((hedge_hit & ~over).sum()) / n_reach, 4),
            "hedge_over": round(float(over.sum()) / n_reach, 4), "offenders": offenders}


def visible_openings(model: ExteriorModel, building: dict, levels: Sequence[dict], position, target, lens: float,
                     shift_y: float) -> list[str]:
    """Outer openings the camera sees: on a wall face turned to the camera, centre inside the frame, the
    ray to it reaching the building first (it may cross nothing else)."""
    from wenart.blender.shell import opening_centre_on_wall, opening_vertical

    ids = {lv["id"]: lv for lv in levels}
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") in ids}
    tangents = geom2d.frustum_tangents(lens, SENSOR_MM, RESOLUTION)
    out = []
    pos = np.asarray(position, dtype=np.float64)
    for o in building.get("openings") or []:
        wall = walls.get(o.get("wall_id"))
        lv = ids.get(o.get("level_id"))
        if wall is None or lv is None or o.get("type") not in ("door", "window"):
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        outward = S.outward_side(wall, model.outline, (cx, cy)) if model.outline else None
        if outward is None:
            continue
        above = any(float(x["elevation"]) > float(lv["elevation"]) for x in levels)
        bottom, top, _ = opening_vertical(o, lv, above)
        half = float(wall["thickness"]) / 2.0
        p = np.array([cx + outward[0] * (half + 0.02), cy + outward[1] * (half + 0.02), (bottom + top) / 2.0])
        if (pos[0] - p[0]) * outward[0] + (pos[1] - p[1]) * outward[1] <= 0.0:
            continue
        if not geom2d.point_in_frustum(p, position, target, tangents, shift_y=shift_y):
            continue
        d = p - pos
        dist = float(np.linalg.norm(d))
        lab, t = model.cast(pos, (d / dist)[None, :])
        if not np.isfinite(t[0]) or t[0] >= dist - 0.05 or int(lab[0]) == LABELS["building"] and t[0] >= dist - 0.4:
            out.append(o["id"])
    return out


# --------------------------------------------------------------------------
# Candidates
# --------------------------------------------------------------------------

def _rect(model: ExteriorModel) -> dict:
    return geom2d.oriented_rectangle(model.outline)


def _eye(model: ExteriorModel, x: float, y: float) -> float:
    gz = S.ground_z(model.terrain, x, y) if model.terrain is not None else model.z_range[0]
    return gz + EYE_HEIGHT


def _plot_corner(plot: Sequence, centre, direction) -> Optional[tuple[float, float]]:
    """The plot corner along ``direction`` from the building centre (within 35 degrees), moved
    ``PLOT_CORNER_INSET`` towards the plot's inside."""
    best, best_dot = None, math.cos(math.radians(35.0))
    pts = geom2d.ccw(plot)
    for i, p in enumerate(pts):
        d = (p[0] - centre[0], p[1] - centre[1])
        n = math.hypot(*d)
        if n < 1e-6:
            continue
        dot = (d[0] * direction[0] + d[1] * direction[1]) / n
        if dot > best_dot:
            prev, nxt = pts[i - 1], pts[(i + 1) % len(pts)]
            bis = (prev[0] - p[0]) / max(G.distance(prev, p), 1e-9) + (nxt[0] - p[0]) / max(G.distance(nxt, p), 1e-9), \
                  (prev[1] - p[1]) / max(G.distance(prev, p), 1e-9) + (nxt[1] - p[1]) / max(G.distance(nxt, p), 1e-9)
            bn = math.hypot(*bis) or 1.0
            inset = PLOT_CORNER_INSET * math.sqrt(2.0)
            best, best_dot = (p[0] + bis[0] / bn * inset, p[1] + bis[1] / bn * inset), dot
    return best


def _opening_counts(building: dict, levels: Sequence[dict], outline) -> dict[str, int]:
    """Outer openings per facade axis (``+x``, ``-x``, ``+y``, ``-y``)."""
    from wenart.blender.shell import opening_centre_on_wall

    ids = {lv["id"] for lv in levels}
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") in ids}
    counts = {k: 0 for k in S.AXES}
    for o in building.get("openings") or []:
        wall = walls.get(o.get("wall_id"))
        if wall is None or o.get("level_id") not in ids:
            continue
        cx, cy, _ = opening_centre_on_wall(o, wall)
        out = S.outward_side(wall, outline, (cx, cy))
        if out is not None:
            counts[S.nearest_axis(out)] += 1
    return counts


def share_only(check: dict) -> bool:
    """True when a refused view check failed only on ``MIN_BUILDING_SHARE`` (pure; integration after P4b): not
    blocked over ``MAX_BLOCKED``, the aim visible, the share under the floor."""
    return (not check.get("ok") and float(check.get("blocked") or 0.0) <= MAX_BLOCKED and bool(check.get("aim_visible"))
            and float(check.get("building_share") or 0.0) < MIN_BUILDING_SHARE)


# Looks round L6 (14 Dec 2026, user: "Terrible renders continues you need to fix them"; real13 ext_1 and ext_2 of
# 20261214-052813-full): the composition of an eye-level exterior view. The building is the subject; a neighbouring house or
# fence may frame it, never dominate it. ``composition_check`` casts the view's ``RAY_GRID`` through the model and measures
# (1) the share of the frame the neighbouring houses and fences cover (``neighbour_frame_share_max``), (2) the nearest
# neighbour house or fence in the middle ``centre_band_share`` of the frame's width against the building's distance
# (``foreground_depth_ratio_min``: no neighbour nearer than that fraction of it; review 1 of round L6: only when the near
# rays are at least ``foreground_min_share`` of the frame AND they hide the building, i.e. rays that reach it when the
# neighbours are skipped are over ``foreground_hide_max`` of its rays: a low neighbour beside it frames, it does not
# dominate), and (3) a neighbour's fence in the lower
# ``fence_lower_band_share`` of the frame nearer than ``fence_lower_band_clear_m`` (over ``fence_lower_band_min_share`` of the
# band: a board fence across the bottom of the picture). ``_try`` refuses a candidate that breaks one, with the reason, and
# takes the next; when every candidate breaks it, the first two refused places move along the facade (``move_along_m``, the side
# away from the offending neighbour first) or in towards the building (``move_in_m``, back into our own plot) and the
# plan says so in its warning and its ``composition`` record; when no place passes, a policy view (``keep_best_share``: the
# frontal and the drawn elevations) keeps the least bad refused place with the warning, any other view is dropped with the
# reasons. Why: real13's ext_1 and ext_2 had a neighbour box a third of the frame wide, nearer than the building, behind a
# slat fence across the bottom; the camera stood on the pavement between a neighbour's fence and its wall. A copy of the
# ``exterior_composition:`` block of wenart/defaults.yaml (Blender's Python has no PyYAML; the test pins the two).
COMPOSITION = {
    "enabled": True, "neighbour_frame_share_max": 0.15, "foreground_depth_ratio_min": 0.6, "centre_band_share": 0.4,
    "fence_lower_band_share": 0.3, "fence_lower_band_clear_m": 10.0, "fence_lower_band_min_share": 0.2,
    "foreground_min_share": 0.03, "foreground_hide_max": 0.05, "refused_log_max": 12, "refused_probe_max": 3,
    "move_along_m": [3.0, 6.0, 9.0, 12.0], "move_in_m": [2.0, 4.0, 6.0], "move_from_places": 2,
    "move_keep_m": 4.0, "move_budget": 16, "frontal_move_deg_max": 10.0,
    "ring_angles_deg": [0.0, 10.0, -10.0, 20.0, -20.0],
    "ring_far_m": 12.0, "ring_budget": 24, "ring_refine_steps": 2,
    # looks round L8 (15 Dec 2026; defaults.yaml ``exterior_composition``): an inferred neighbour never costs a view
    "composition_places_min": 6, "ring_angles_more_deg": [30.0, -30.0, 40.0, -40.0], "relax_enabled": True,
    "relax_steps": ["smaller", "far_side", "garden"], "relax_smaller_share": 0.7, "exterior_views_min": 5,
    "relax_gain_min": 0.001, "relax_smaller_tol_m": 0.05,
}


def composition_check(model: "ExteriorModel", position, target, lens: float, shift_y: float = 0.0, aim=None,
                      cfg: Optional[dict] = None) -> dict:
    """The composition of an eye-level exterior view (pure numpy; looks round L6, the comment above ``COMPOSITION``):
    ``{"ok", "why", "problems", "share" (neighbouring houses and fences over the frame), "house_share", "fence_share",
    "building_distance_m", "nearest_centre_m" (the nearest neighbour house or fence in the centre band, None: none),
    "fence_lower_share", "fence_lower_m", "score" (0 when ok, else how far over), "side" (-1 left, +1 right: where the
    offending neighbours are), "offenders" (looks round L8: the ids of the neighbouring houses the rays meet, most first)}``. The measure is the model's own ray cast (``RAY_GRID`` through ``model.cast``): the first
    hit of each ray decides, the depth is the distance along the view axis."""
    from wenart.blender import camsearch

    c = dict(COMPOSITION, **(cfg or {}))
    cols, rows = RAY_GRID
    a, b = camsearch.ray_grid(RAY_GRID, lens_mm=lens, sensor_mm=SENSOR_MM, resolution=RESOLUTION, shift_y=shift_y)
    dirs = camsearch.camera_directions(position, target, a, b)
    labels, depth, hit = model.cast(position, dirs, want_index=True)
    n = len(labels)
    idx = np.arange(n)
    col, row = idx % cols, idx // cols
    house = labels == LABELS["neighbour"]
    fence = labels == LABELS["neighbour_fence"]
    # looks round L8: the houses the frame's rays meet, the most rays first (``relax_neighbours`` changes the inferred ones)
    counts: dict = {}
    for j in hit[house]:
        owner = model.owners[int(j)] if 0 <= int(j) < len(model.owners) else None
        if owner is not None:
            counts[owner] = counts.get(owner, 0) + 1
    offenders = [o for o, _k in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))]
    bld = (labels == LABELS["building"]) & np.isfinite(depth)
    if bld.any():
        dist = float(np.median(depth[bld]))
    elif aim is not None:
        dist = float(np.linalg.norm(np.asarray(aim, dtype=np.float64) - np.asarray(position, dtype=np.float64)))
    else:
        dist = float(np.linalg.norm(np.asarray(target, dtype=np.float64) - np.asarray(position, dtype=np.float64)))
    centre = np.abs((col + 0.5) / cols - 0.5) <= float(c["centre_band_share"]) / 2.0 + 1e-9
    near = (house | fence) & centre & (depth < float(c["foreground_depth_ratio_min"]) * dist)
    near_rays = int(np.count_nonzero(near))
    near_share = near_rays / float(max(1, n))
    hidden_share = 0.0
    if near_rays and near_share >= float(c["foreground_min_share"]) - 1e-9:
        behind, tb = model.cast(position, dirs[near], skip=("neighbour", "neighbour_fence"))
        hidden = int(np.count_nonzero((behind == LABELS["building"]) & np.isfinite(tb)))
        hidden_share = hidden / float(max(1, int(np.count_nonzero(bld)) + hidden))
    lower = row >= int(round(rows * (1.0 - float(c["fence_lower_band_share"]))))
    low_fence = fence & lower & (depth < float(c["fence_lower_band_clear_m"]))
    band_rays = max(1, int(np.count_nonzero(lower)))
    share_h, share_f = float(house.mean()), float(fence.mean())
    share = share_h + share_f
    low_share = float(np.count_nonzero(low_fence)) / band_rays
    problems, score = [], 0.0
    if share > float(c["neighbour_frame_share_max"]) + 1e-9:
        problems.append(f"the neighbouring houses and fences fill {share:.0%} of the frame "
                        f"(> {float(c['neighbour_frame_share_max']):.0%})")
        score += (share - float(c["neighbour_frame_share_max"])) / float(c["neighbour_frame_share_max"])
    nearest = float(depth[near].min()) if near.any() else None
    if nearest is not None and near_share >= float(c["foreground_min_share"]) - 1e-9 \
            and hidden_share > float(c["foreground_hide_max"]) + 1e-9:
        kind = "house" if house[near][int(np.argmin(depth[near]))] else "fence"
        problems.append(f"a neighbour's {kind} stands {nearest:.1f} m away in the centre of the frame, nearer than "
                        f"{float(c['foreground_depth_ratio_min']):.0%} of the building's {dist:.1f} m and hides "
                        f"{hidden_share:.0%} of it ({near_rays} near ray(s))")
        score += 1.0 - nearest / max(1e-6, float(c["foreground_depth_ratio_min"]) * dist)
    low_m = float(depth[low_fence].min()) if low_fence.any() else None
    if low_share >= float(c["fence_lower_band_min_share"]) - 1e-9 and low_m is not None:
        problems.append(f"a neighbour's fence crosses the lower part of the frame {low_m:.1f} m away "
                        f"(< {float(c['fence_lower_band_clear_m']):g} m)")
        score += low_share
    bad = (house | fence) if problems else np.zeros(n, dtype=bool)
    side = 0
    if bad.any():
        off = ((col[bad] + 0.5) / cols - 0.5).mean()
        side = -1 if off < 0 else 1
    return {"ok": not problems, "why": "; ".join(problems) or None, "problems": problems, "share": round(share, 4),
            "house_share": round(share_h, 4), "fence_share": round(share_f, 4), "building_distance_m": round(dist, 2),
            "nearest_centre_m": None if nearest is None else round(nearest, 2), "near_rays": near_rays,
            "near_share": round(near_share, 4), "hidden_share": round(hidden_share, 4),
            "fence_lower_share": round(low_share, 4), "fence_lower_m": None if low_m is None else round(low_m, 2),
            "score": round(float(score), 4), "side": side, "offenders": offenders}


def relax_house(model: "ExteriorModel", owner, step: str, cfg: Optional[dict] = None, why_not: Optional[list] = None
                ) -> Optional[dict]:
    """Change the inferred neighbouring house ``owner`` by one ``step`` (looks round L8, 15 Dec 2026; the records of
    ``model.neighbour_site`` change in place, the caller rebuilds the model's houses): ``smaller`` (``relax_smaller_share`` of its
    width and depth, at least the type's smallest), ``far_side`` (set back to the far side of its plot: ``site.house_far_side_t``,
    not within ``clear_m`` of our building or a tree), ``garden`` (the house is taken away, the plot is left as garden: a
    ``skipped`` entry with the reason). Returns ``{"house", "plot", "step", "from", "to", "reason"}`` or None when the step does not
    apply (not inferred, already as small as it gets, no room at the far side; the reason is appended to ``why_not``). Every
    change is on the house's ``relaxed`` list and in the site plan's ``assumed`` entry of it."""

    def no(reason):
        if why_not is not None:
            why_not.append(reason)
        return None

    from shapely.geometry import Point, Polygon

    c = dict(COMPOSITION, **(cfg or {}))
    site = model.neighbour_site
    h = model.house(owner)
    if site is None or h is None:
        return no("the house is not in the site plan's records")
    if not model.house_is_inferred(owner):
        return no("a house a document draws is never changed")
    tc = S.NEIGHBOUR_HOUSES["types"][h.get("type") or "detached"]
    w, d, t0 = float(h["width_m"]), float(h["depth_m"]), float(h["setback_m"])
    before = {"width_m": w, "depth_m": d, "setback_m": t0}
    if step == "smaller":
        w2 = max(float(tc["width_m"][0]), w * float(c["relax_smaller_share"]))
        d2 = max(float(tc["depth_m"][0]), d * float(c["relax_smaller_share"]))
        tol = float(c["relax_smaller_tol_m"])
        if w2 >= w - tol and d2 >= d - tol:
            return no(f"the house is as small as its type gets ({tc['width_m'][0]:g} x {tc['depth_m'][0]:g} m)")
        new = S.house_resized(h, model.terrain, w2, d2)
        why = f"a smaller house: {w2:.1f} x {d2:.1f} m instead of {w:.1f} x {d:.1f} m (the type's smallest is {tc['width_m'][0]:g} x {tc['depth_m'][0]:g} m)"
    elif step == "far_side":
        t1 = S.house_far_side_t(h, model.neighbour_plot_rings.get(h.get("plot")) or [])
        if t1 is None:
            return no(f"the plot's far side gains less than {float(S.NEIGHBOUR_HOUSES['far_gain_m']):g} m")
        new = S.house_resized(h, model.terrain, w, d, front_t=t1)
        foot = Polygon([tuple(p) for p in new["footprint"]])
        clear = float(S.NEIGHBOUR_HOUSES["clear_m"])
        if any(foot.distance(Polygon(o)) < clear for o, *_r in model.prisms if len(o) >= 3) \
                or any(foot.distance(Polygon(o)) < clear for o, *_r in model.copy_prisms if len(o) >= 3):
            return no(f"the far side lies within {clear:g} m of our building")
        tree_clear = float(S.NEIGHBOUR_HOUSES["tree_clear_m"])
        if any(foot.distance(Point(cx, cy)) < max(rx, ry) + tree_clear for (cx, cy), rx, ry, *_t in model.trees):
            return no("a tree stands at the far side")
        why = f"set back to the far side of its plot: {t1:.1f} m from the front instead of {t0:.1f} m"
    elif step == "garden":
        new = None
        why = "the plot is left as garden: no house"
    else:
        raise ValueError(f"unknown relax step {step!r}")
    rec = {"house": h["id"], "plot": h.get("plot"), "step": step, "from": before,
           "to": None if new is None else {"width_m": new["width_m"], "depth_m": new["depth_m"],
                                          "setback_m": new["setback_m"]}, "reason": why}
    houses = site["houses"]
    at = next(i for i, x in enumerate(houses) if x.get("id") == h["id"])
    import copy as _copy
    site.setdefault("relax_original", {}).setdefault(h["id"], {"house": _copy.deepcopy(h), "index": at})
    entry = next((a for a in model.site_assumed or [] if a.get("field") == f"neighbour_house:{h['id']}"), None)
    if new is None:
        houses.pop(at)
        site.setdefault("skipped", []).append({"plot": h.get("plot"), "reason": f"{why} (inferred; it would have filled the "
                                               f"frame of an exterior view)", "relaxed": True, "house": h["id"]})
        if entry is not None:
            entry.update(value=None, reason=f"no neighbouring house on {h.get('plot')}: {why} (site context; inferred)")
    else:
        new["relaxed"] = list(h.get("relaxed") or []) + [rec]
        new["reason"] = f"{h['reason']}; changed for the view (looks round L8): {why}"
        houses[at] = new
        if entry is not None:
            entry.update(value=new["footprint"], reason=new["reason"])
    return rec


def relax_neighbours(model: "ExteriorModel", comp: dict, measure, cfg: Optional[dict] = None, kind: str = "composition"
                     ) -> tuple[dict, Optional[dict]]:
    """``(check record, relax record or None)`` (looks round L8, 15 Dec 2026; reworked in review pass 1): a view refused by
    the composition rule (``kind`` "composition", measure ``share``) or whose building is blocked by another building
    (``kind`` "view_blocked", measure ``blocked``) changes the INFERRED neighbouring houses it meets (no document draws them:
    the pipeline's own guess), ONE HOUSE AT A TIME, the one the rays meet most first, one ``relax_steps`` step at a time, and
    ``measure()`` again after each step; it stops at the first step that makes the view clean, so a house the view does not need
    stays. A step that lowers the measure by less than ``relax_gain_min`` is no change: undone, logged as undone. Every step
    tried is a row of ``model.relax_tries`` (house, step, measure before and after, ``kept`` | ``undone`` | ``not_applied``, the
    reason); when no step makes the view clean everything is undone and the rows stay as ``undone`` (a drawn thing blocks it, a
    fence, or nothing is inferred). A house a document draws is never changed. The model's houses are rebuilt after each step, so
    ``measure`` casts through the changed neighbours."""
    c = dict(COMPOSITION, **(cfg or {}))
    if comp.get("ok") or not c["relax_enabled"] or model.neighbour_site is None:
        return comp, None
    key = "blocked" if kind == "view_blocked" else "share"
    offenders = list(comp.get("offenders") or [])
    inferred = [o for o in offenders if model.house_is_inferred(o)]
    drawn = [o for o in offenders if o not in inferred]
    first = len(model.relax_tries)

    def row(owner, step, status, reason, before, after=None):
        h = model.house(owner)
        model.relax_tries.append({"view": model.relax_view, "kind": kind, "house": owner,
                                  "plot": None if h is None else h.get("plot"), "step": step, "status": status,
                                  f"{key}_before": before, f"{key}_after": after, "reason": reason})

    if not inferred:
        return comp, None
    snap = model.neighbour_snapshot()
    cur, done = comp, []
    for owner in inferred:
        for step in c["relax_steps"]:
            if model.house(owner) is None:
                break
            inner = model.neighbour_snapshot()
            why_not: list = []
            rec = relax_house(model, owner, step, c, why_not)
            if rec is None:
                row(owner, step, "not_applied", why_not[0] if why_not else "the step does not apply", cur[key])
                continue
            model.rebuild_neighbour_houses()
            new = measure()
            if cur[key] - new[key] < float(c["relax_gain_min"]) - 1e-12 and not new["ok"]:
                model.neighbour_restore(inner)
                row(owner, step, "undone", f"{rec['reason']}: the {key} did not fall ({cur[key]:.4f} -> {new[key]:.4f})",
                    cur[key], new[key])
                continue
            row(owner, step, "kept", rec["reason"], cur[key], new[key])
            done.append(rec)
            cur = new
            if cur["ok"]:
                break
        if cur["ok"]:
            break
    if not cur["ok"]:
        model.neighbour_restore(snap)
        model.undo_tries(first, f"no step made the view clean ({key} {comp[key]:.4f} -> {cur[key]:.4f}); every change undone")
        return comp, None
    inf_text = ", ".join(str(o) for o in inferred if any(r["house"] == o for r in done))
    drawn_text = f"; drawn house(s) {', '.join(str(o) for o in drawn)} among them, never changed" if drawn else ""
    rec = {"steps": done, "kind": kind, f"{key}_before": comp[key], f"{key}_after": cur[key], "share_before": comp.get("share"),
           "share_after": cur.get("share"), "why_before": comp["why"], "inferred_changed": inf_text.split(", ") if inf_text else [],
           "drawn_untouched": [str(o) for o in drawn], "tries": [dict(r) for r in model.relax_tries[first:]],
           "reason": (f"the view was refused ({comp['why']}); inferred neighbour house(s) {inf_text} changed "
                      f"({'; '.join(r['house'] + ': ' + r['reason'] for r in done)}): clean at {cur[key]:.0%} of the "
                      f"{'view' if kind == 'view_blocked' else 'frame'}{drawn_text}")}
    model.neighbour_site.setdefault("relaxed", []).append(rec)
    model.relax_log.append(rec)
    return cur, rec


def ring_distances(dists: Sequence[float], cfg: Optional[dict] = None) -> list[float]:
    """The distances a slot's ring uses (pure; review 2 of round L6): the nearest, the middle and the farthest of the view's
    own distances (``dists`` is the order ``eye_distances`` tries them in, not sorted) and ``ring_far_m`` beyond the
    farthest (the far pavement of a street), sorted."""
    c = dict(COMPOSITION, **(cfg or {}))
    sd = sorted(float(x) for x in dists)
    return sorted({sd[0], sd[len(sd) // 2], sd[-1], sd[-1] + float(c["ring_far_m"])})


def _composition_moves(pos, aim, comp: dict, cfg: Optional[dict] = None, view: Optional[str] = None) -> list[tuple[tuple, str]]:
    """The places a refused eye-level camera may move to (pure; looks round L6): ``[(position, how)]`` along the facade
    (the horizontal line square to the line of sight; the side away from the offending neighbours first) by each
    ``move_along_m`` and in towards the aim by each ``move_in_m`` (that stops ``move_keep_m`` short of it), in the order of
    the steps. Review 1: a frontal or drawn-elevation ``view`` moves along the facade only while it looks at most
    ``frontal_move_deg_max`` degrees off the line it was on (it stays the frontal or the elevation view); a corner slot
    searches its own ring instead (``plan_exterior``)."""
    c = dict(COMPOSITION, **(cfg or {}))
    p = np.asarray(pos, dtype=np.float64)
    d = np.asarray(aim, dtype=np.float64) - p
    d[2] = 0.0
    dist = float(np.linalg.norm(d))
    if dist < 1e-6:
        return []
    d /= dist
    lateral = np.array([-d[1], d[0], 0.0])                # to the camera's left
    away = 1.0 if comp.get("side", 0) > 0 else -1.0       # the neighbours are on the right: step left first
    moves: list = []
    for step in c["move_along_m"]:
        if view in ("frontal", "elevation") and math.degrees(math.atan2(float(step), dist)) > float(c["frontal_move_deg_max"]) + 1e-9:
            continue                                      # it would no longer look square at its facade
        for sign in (away, -away):
            q = p + lateral * sign * float(step)
            moves.append(((float(q[0]), float(q[1]), float(p[2])), f"moved {float(step):g} m along the facade "
                                                                  f"({'left' if sign > 0 else 'right'}) off the neighbours"))
    for step in c["move_in_m"]:
        if step < dist - float(c["move_keep_m"]):
            q = p + d * float(step)
            moves.append(((float(q[0]), float(q[1]), float(p[2])), f"moved {float(step):g} m in towards the building, "
                                                                  f"back into our own plot, away from the neighbours"))
    return moves


def _try(model, building, levels, name, view, candidates, aim, level_cam=True, extra=None,
         lens_mm: Optional[float] = None, lens_max: Optional[float] = None, keep_best_share: bool = False,
         lens_min: Optional[float] = None, moves: bool = True, cheap_first: bool = False,
         need_fit: bool = False, relax: bool = False) -> dict:
    """The first candidate position that is free and sees the building; the plan or the drop record (the
    camera record with ``dropped: true`` and ``dropped_reason``). ``lens_mm`` (Milestone 11): a fixed lens for a
    level camera (``frame_fixed``; the plan records the ``fill``). ``lens_max`` (fix round after P3, 16-17 Oct
    2026): the longest lens ``frame`` may pick (the aerial view: a longer lens would cut its horizon off).
    ``keep_best_share`` (integration after P4b, module docstring): when no candidate passed, the one with the best
    share among those that failed on the share alone (``share_only``) is the plan, with ``SHARE_KEPT_WARNING``.
    Looks round L6: a level (eye-level) candidate must also pass ``composition_check`` (the comment above
    ``COMPOSITION``): refused with the reason, the next one taken; when all are refused the first places move
    (``_composition_moves``, at most ``move_budget`` moved places, each tested by the one-cast composition check before the
    three-cast view check; ``moves=False``: none, a corner slot searches its own ring in ``plan_exterior``); the plan
    records ``composition``. ``cheap_first``: every place gets the one-cast composition check before the view check. ``need_fit``
    (review 2: the ring's places are search places): a place where the building does not fit the frame is refused, not kept
    with a warning, as a moved place is. ``relax`` (looks round L8): a place the composition rule refuses changes the inferred
    neighbouring houses it meets first (``relax_neighbours``) and is measured again; the plan records ``neighbour_relaxed``;
    every change is undone when the place is refused for another reason."""
    extra = dict({"sides": [], "region_id": None, "variant": None}, **(extra or {}))
    pts = building_points(model)
    reasons = []
    best = None                 # (share, k, pos, how, lens, shift_y, target, warn, fill, check) of a share-only fail
    short = None                # (k, pos, how, aim, needed lens) of the first free candidate that needs a lens under lens_min
    comp_on = bool(level_cam and COMPOSITION["enabled"])
    relax = bool(relax and COMPOSITION["relax_enabled"] and getattr(model, "neighbour_site", None) is not None)
    if relax:
        model.relax_view = name
    tries_from = len(getattr(model, "relax_tries", []))     # review pass 1 (F4): the rows of this call
    blocked_by: set = set()     # inferred houses that blocked a refused place (the ring relaxes them)
    spent = [0]                 # moved places evaluated (``move_budget``)
    refused_comp: list = []     # (score, k, pos, how, lens, shift_y, target, warn, fill, check, comp) of a composition fail
    comp_log: list = []         # every place the composition rule refused (the dropped plan's ``composition_refused``)

    def refuse_comp(k, pos, how, comp, lens, shift_y, target, warn, fill, check, moved):
        reasons.append(f"{how}: {comp['why']}")
        if len(comp_log) < int(COMPOSITION["refused_log_max"]):
            comp_log.append({"how": how, "why": comp["why"], "share": comp["share"],
                             "nearest_centre_m": comp["nearest_centre_m"], "hidden_share": comp["hidden_share"],
                             "position": [round(float(v), 3) for v in pos], "target": [float(v) for v in target],
                             "lens_mm": float(lens), "shift_y": float(shift_y)})
        if not moved:
            refused_comp.append((comp["score"], k, pos, how, lens, shift_y, target, warn, fill, check, comp))

    def step(k, pos, how, moved=False):
        """``step_one``; a change of the inferred neighbours it made is undone when the place is refused after all."""
        logged, tried = (len(model.relax_log), len(model.relax_tries)) if relax else (0, 0)
        snap = model.neighbour_snapshot() if relax else None
        plan = step_one(k, pos, how, moved)
        if plan is None and snap is not None and len(model.relax_log) > logged:
            model.neighbour_restore(snap)
            del model.relax_log[logged:]
            model.undo_tries(tried, "the place was refused after all")
        return plan

    def measure_comp(pos, target, lens, shift_y, how):
        """The composition of a place; with ``relax`` a refusal by inferred neighbours changes them and measures again."""
        comp = composition_check(model, pos, target, lens, shift_y, aim)
        rec = None
        if relax and not comp["ok"]:
            comp, rec = relax_neighbours(model, comp, lambda: composition_check(model, pos, target, lens, shift_y, aim))
        return comp, rec

    def step_one(k, pos, how, moved=False):
        nonlocal best, short
        if moved:
            if spent[0] >= int(COMPOSITION["move_budget"]):
                return None
            spent[0] += 1
        inside = model.inside(pos)
        if inside:
            reasons.append(f"{how}: inside the {inside}")
            return None
        if level_cam:
            near = model.fence_on_sight(pos, aim)
            if near is not None:
                reasons.append(f"{how}: a neighbour's fence stands {near:.1f} m in front")
                return None
        fill = None
        if lens_mm is not None and level_cam:
            rec = frame_fixed(pos, aim, pts, lens_mm)
            lens, shift_y, target, warn, fill = rec["lens_mm"], rec["shift_y"], rec["target"], rec["warning"], rec["fill"]
            if not rec["fits"]:
                if moved or need_fit:
                    reasons.append(f"{how}: the building does not fit the frame from there")
                    return None
                warn = "; ".join(w for w in (warn, "the building does not fit the frame") if w)
        else:
            lens, shift_y, target, warn = frame(pos, aim, pts, level=level_cam)
            if lens_max is not None and lens > lens_max:
                lens = float(lens_max)
            if lens_min is not None and lens < lens_min - 1e-6:        # review pass 3 of L3: never under the policy's lens
                # the policy's lens is kept and the view cropped: the nearest free distance that does not fit is the
                # fallback (a finding in the plan's warning), a farther one that fits is taken when there is one
                if not moved:
                    short = short or (k, pos, how, aim, lens)
                reasons.append(f"{how}: the building does not fit at {lens_min:g} mm from here (needs {lens:g} mm)")
                return None
        comp, relaxed = None, None
        if comp_on and (moved or cheap_first):     # a moved place (or ``cheap_first``, the ring's): the one-cast composition check first, the three-cast view check second
            comp, relaxed = measure_comp(pos, target, lens, shift_y, how)
            if not comp["ok"]:
                refuse_comp(k, pos, how, comp, lens, shift_y, target, warn, fill, None, moved)
                return None
        check = view_check(model, pos, target, lens, shift_y, aim)
        relaxed_view = None
        if not check["ok"] and relax and check.get("offenders") and check["blocked"] > MAX_BLOCKED:
            # review pass 1 (F5): the building is blocked by a neighbouring house: the inferred ones change first
            check, relaxed_view = relax_neighbours(model, check, lambda: view_check(model, pos, target, lens, shift_y, aim),
                                                   kind="view_blocked")
        if not check["ok"]:
            reasons.append(f"{how}: {check['why']}")
            blocked_by.update(o for o in check.get("offenders") or [] if model.house_is_inferred(o))
            if share_only(check) and (best is None or check["building_share"] > best[0]):
                best = (check["building_share"], k, pos, how, lens, shift_y, target, warn, fill, check)
            return None
        if comp_on and comp is None:
            comp, relaxed = measure_comp(pos, target, lens, shift_y, how)
            if not comp["ok"]:
                refuse_comp(k, pos, how, comp, lens, shift_y, target, warn, fill, check, moved)
                return None
        moved_note = [f"moved: {reasons[-1]}"] if reasons and not moved else []
        warning = "; ".join([w for w in ([warn] + moved_note) if w]) or None
        plan = _plan_of(model, building, levels, name, view, k, pos, how, lens, shift_y, target, warning, fill,
                        check, extra)
        if relaxed_view is not None:
            plan["score"]["neighbour_relaxed"] = relaxed_view
            plan["warning"] = "; ".join(w for w in (plan.get("warning"), f"inferred neighbour changed for this view: "
                                                    f"{relaxed_view['reason']}") if w)
        if comp is not None:
            plan["composition"] = comp
            if relaxed is not None:
                plan["composition"]["neighbour_relaxed"] = relaxed
                plan["warning"] = "; ".join(w for w in (plan.get("warning"), f"inferred neighbour changed for this view: "
                                                        f"{relaxed['reason']}") if w)
        return plan

    for k, (pos, how) in enumerate(candidates):
        plan = step(k, pos, how)
        if plan is not None:
            return plan
    if refused_comp:                  # every place that was free and saw the building broke the composition rule
        why_first = refused_comp[0][10]["why"]
        for _score, k, pos0, how0, *_rest, comp0 in (refused_comp[:int(COMPOSITION["move_from_places"])] if moves else []):
            for pos, how in _composition_moves(pos0, aim, comp0, view=view):
                plan = step(k, pos, f"{how0}, {how}", moved=True)
                if plan is not None:
                    plan["warning"] = "; ".join(w for w in (plan.get("warning"), f"{how}: the place first chosen was "
                                                            f"refused ({why_first})") if w)
                    plan["composition"]["moved"] = how
                    return plan
        if keep_best_share:
            # review 2 of round L6 (N6): a place refused by the one-cast check first (``cheap_first``) has no view check yet;
            # it gets it here, and a place the view check refuses is never kept
            for score, k, pos, how, lens, shift_y, target, warn, fill, check, comp in sorted(refused_comp, key=lambda r: r[0]):
                if check is None:
                    check = view_check(model, pos, target, lens, shift_y, aim)
                    if not check["ok"]:
                        reasons.append(f"{how}: {check['why']}")
                        continue
                assert check is not None and check["ok"], "a kept place has passed the view check"
                warning = "; ".join(w for w in (warn, f"kept although the composition is not clean ({comp['why']}): no place "
                                                      f"along the facade or in towards the building is better") if w)
                plan = _plan_of(model, building, levels, name, view, k, pos, how, lens, shift_y, target, warning, fill,
                                check, extra)
                plan["composition"] = dict(comp, kept=True)
                return plan
    if short is not None and lens_min is not None:
        k, pos, how, aim_, need = short
        lens, shift_y, target, warn = frame(pos, aim_, pts, level=level_cam)
        lens = float(lens_min)
        check = view_check(model, pos, target, lens, shift_y, aim_)
        if check["ok"]:
            warning = (f"the building does not fit at {lens_min:g} mm from {how}: it needs {need:g} mm; the policy's lens is "
                       f"kept and the view is cropped (finding, never a shorter lens)")
            return _plan_of(model, building, levels, name, view, k, pos, how, lens, shift_y, target, warning, None,
                            check, extra)
    if keep_best_share and best is not None:
        share, k, pos, how, lens, shift_y, target, warn, fill, check = best
        kept = SHARE_KEPT_WARNING.format(share=share, floor=MIN_BUILDING_SHARE)
        warning = "; ".join(w for w in (warn, kept) if w)
        plan = _plan_of(model, building, levels, name, view, k, pos, how, lens, shift_y, target, warning, fill,
                        check, extra)
        plan["share_kept"] = True
        return plan
    out = {"name": name, "kind": KIND, "view": view, "room_id": None, "level_id": None,
           "index": int(name.split("_")[1]), "dropped": True, "dropped_reason": "; ".join(reasons) or "no candidate",
           **extra}
    if comp_log:                      # review 1 of round L6: a view lost to the composition rule says so
        out["composition_refused"] = comp_log
    if blocked_by:                    # review pass 1 (F5): a view whose building an inferred neighbouring house blocks says so
        out["neighbour_blocked"] = sorted(blocked_by, key=str)
    rows = [dict(r) for r in getattr(model, "relax_tries", [])[tries_from:]] if relax else []
    if rows:                          # review pass 1 (F4): the steps tried for this place, kept or undone, with the reason
        out["neighbour_tries"] = rows
    return out


def _try_entrance(model, building, levels, name, candidates, aim, door: Optional[str], extra=None) -> dict:
    """Fix round after P6b (module docstring): ``_try`` of an entrance view: every free place (``model.inside``,
    ``view_check``) in the candidates' order is framed by ``entrance_frame`` at ``EYE_LENS_MM`` and accepted only when
    its door ``door`` is in ``visible_openings`` and ``sky_share`` reaches ``SKY_MIN_SHARE``
    (``entrance_shot_problem``); else the same place level with no lens shift (aimed at the door), then the next
    place. When no place passes, the first free one is kept with ``ENTRANCE_KEPT_WARNING`` (as before: X6 reports a
    door that is not in its view); with no free place the view is dropped. The plan records ``sky_share``."""
    extra = dict({"sides": [], "region_id": None, "variant": None}, **(extra or {}))
    pts = facade_points(model)
    lens = EYE_LENS_MM
    reasons, first = [], None
    comp_first = None                 # looks round L6: the least bad place that broke the composition rule alone
    comp_door = None                  # ... of those, the least bad one that shows its door and enough sky (review 1)
    for k, (pos, how) in enumerate(candidates):
        inside = model.inside(pos)
        if inside:
            reasons.append(f"{how}: inside the {inside}")
            continue
        rec = entrance_frame(pos, aim, pts, lens)
        target = rec["target"]
        tries = [(rec["shift_y"], rec["warning"], "")]
        if abs(rec["shift_y"]) > 1e-4:
            tries.append((0.0, "level with no lens shift", " (no lens shift)"))
        for shift_y, note, tag in tries:
            check = view_check(model, pos, target, lens, shift_y, aim)
            if not check["ok"]:
                reasons.append(f"{how}{tag}: {check['why']}")
                continue
            comp = composition_check(model, pos, target, lens, shift_y, aim) if COMPOSITION["enabled"] else None
            if comp is not None and not comp["ok"]:          # looks round L6: a neighbour may frame the door, not fill the view
                reasons.append(f"{how}{tag}: {comp['why']}")
                sky_c = sky_share(model, pos, target, lens, shift_y)
                door_why = entrance_shot_problem(door, visible_openings(model, building, levels, pos, target, lens,
                                                                        shift_y), sky_c)
                entry = (comp["score"], k, pos, how, shift_y, rec["warning"] if not tag else note, target, check, comp,
                         sky_c)
                if comp_first is None or comp["score"] < comp_first[0]:
                    comp_first = entry
                if door_why is None and (comp_door is None or comp["score"] < comp_door[0]):
                    comp_door = entry
                continue
            sky = sky_share(model, pos, target, lens, shift_y)
            why = entrance_shot_problem(door, visible_openings(model, building, levels, pos, target, lens, shift_y),
                                        sky)
            if why is not None:
                reasons.append(f"{how}{tag}: {why}")
                if first is None:
                    first = (k, pos, how, shift_y, rec["warning"] if not tag else note, target, check, sky, why)
                continue
            moved = [f"refused before: {reasons[-1]}"] if reasons else []
            warning = "; ".join(w for w in [note] + moved if w) or None
            plan = _plan_of(model, building, levels, name, "entrance", k, pos, how, lens, shift_y, target, warning,
                            None, check, extra)
            plan["sky_share"] = sky
            if comp is not None:
                plan["composition"] = comp
            return plan
    # review 1 of round L6: a place that shows the door but breaks the composition rule beats one that is clean but shows no
    # door (the door is the view's subject); then the first free place as before; then the least bad composition
    if comp_door is not None:
        _score, k, pos, how, shift_y, note, target, check, comp, sky = comp_door
        warning = "; ".join(w for w in (note, f"kept although the composition is not clean ({comp['why']}): no other "
                                              f"place shows the door {door} with a clean composition") if w)
        plan = _plan_of(model, building, levels, name, "entrance", k, pos, how, lens, shift_y, target, warning, None,
                        check, extra)
        plan["sky_share"] = sky
        plan["composition"] = dict(comp, kept=True)
        return plan
    if first is not None:
        k, pos, how, shift_y, note, target, check, sky, why = first
        warning = "; ".join(w for w in (note, ENTRANCE_KEPT_WARNING.format(door=door, why=why)) if w)
        plan = _plan_of(model, building, levels, name, "entrance", k, pos, how, lens, shift_y, target, warning, None,
                        check, extra)
        plan["sky_share"] = sky
        return plan
    if comp_first is not None:
        _score, k, pos, how, shift_y, note, target, check, comp, sky = comp_first
        warning = "; ".join(w for w in (note, f"kept although the composition is not clean ({comp['why']}): no other "
                                              f"place shows the door") if w)
        plan = _plan_of(model, building, levels, name, "entrance", k, pos, how, lens, shift_y, target, warning, None,
                        check, extra)
        plan["sky_share"] = sky
        plan["composition"] = dict(comp, kept=True)
        return plan
    return {"name": name, "kind": KIND, "view": "entrance", "room_id": None, "level_id": None,
            "index": int(name.split("_")[1]), "dropped": True, "dropped_reason": "; ".join(reasons) or "no candidate",
            **extra}


def _plan_of(model, building, levels, name, view, k, pos, how, lens, shift_y, target, warning, fill, check,
             extra) -> dict:
    """The camera plan of ``_try``'s candidate ``k`` (pure but for the ray casts of ``visible_openings``)."""
    pitch = math.degrees(math.atan2(target[2] - pos[2], math.hypot(target[0] - pos[0], target[1] - pos[1])))
    plan = {"name": name, "kind": KIND, "view": view, "room_id": None, "level_id": None,
            "index": int(name.split("_")[1]), "position": [round(float(c), 4) for c in pos], "target": target,
            "lens_mm": lens, "sensor_mm": SENSOR_MM, "resolution": list(RESOLUTION), "shift_x": 0.0,
            "shift_y": shift_y, "pitch_deg": round(pitch, 2), "placement": how, "warning": warning,
            "visible_openings": visible_openings(model, building, levels, pos, target, lens, shift_y),
            "visible_furniture": [], "score": {**check, "tried": k + 1}, "status": "assumed",
            "dropped_reason": None}
    if fill is not None:
        plan["fill"] = fill
    plan.update(extra)
    return plan


def elevation_views(building: dict) -> tuple[list[dict], list[str]]:
    """``([{"region_id", "side", "view", "outward"}], warnings)`` of the drawn elevations (``facade.elevations``,
    pure): ``view`` the direction the camera looks (building frame, unit; ``view_bearing_deg``: counter-clockwise
    from +X, else the opposite of the side's outward direction), ``outward`` its opposite. An elevation with
    neither a known side nor a bearing is a warning."""
    north, _ = S.north_deg(building)
    out, warnings = [], []
    for e in (building.get("facade") or {}).get("elevations") or []:
        if not isinstance(e, dict):
            continue
        side = e.get("side")
        bearing = e.get("view_bearing_deg")
        if bearing is not None:
            a = math.radians(float(bearing))
            view = (math.cos(a), math.sin(a))
        else:
            d = S.side_direction(side, north)
            if d is None:
                warnings.append(f"elevation {e.get('region_id')}: side {side!r} without a view bearing: no view")
                continue
            view = (-d[0], -d[1])
        out.append({"region_id": e.get("region_id"), "side": side, "view": view, "outward": (-view[0], -view[1])})
    return out, warnings


def sun_vector(sun: Optional[dict]) -> Optional[np.ndarray]:
    """Looks round L2 (module docstring; pure): the unit vector from the scene to the sun in the building frame, from
    ``sun = {"azimuth_deg": clockwise from the building's +Y, "elevation_deg"}`` (``lighting.sun_direction``); None
    without a sun."""
    if not sun or sun.get("azimuth_deg") is None:
        return None
    az, el = math.radians(float(sun["azimuth_deg"])), math.radians(float(sun.get("elevation_deg") or 0.0))
    return np.array([math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)])


def sun_offset_deg(position, target, sun_dir) -> Optional[float]:
    """Looks round L2 (pure): the angle (0..180) between a view's horizontal direction (``position`` -> ``target``) and
    the horizontal direction to the sun (``sun_dir``, ``sun_vector``); small = the view looks into the sun. None for a
    vertical view or a sun at the zenith."""
    vx, vy = float(target[0]) - float(position[0]), float(target[1]) - float(position[1])
    sx, sy = float(sun_dir[0]), float(sun_dir[1])
    if math.hypot(vx, vy) < 1e-9 or math.hypot(sx, sy) < 1e-9:
        return None
    diff = abs(math.degrees(math.atan2(vy, vx) - math.atan2(sy, sx))) % 360.0
    return round(min(diff, 360.0 - diff), 2)


def sunlit_stats(model: "ExteriorModel", position, target, lens: float, shift_y: float, sun_dir) -> dict:
    """Looks round L2 (pure numpy): how much of the building a view shows is in the sun. The rays of the view's
    ``RAY_GRID`` that end on the building (label ``building``) are the view's building; of those ``facing_share`` turn
    their face to the sun (the face's normal, turned to the camera, has a positive dot with ``sun_dir``) and
    ``shadowed_share`` of the facing ones meet the model on the way to the sun (a shadow ray from ``NORMAL_EPS_M`` off the
    face; labels in ``SHADOW_SKIP`` cast none). ``sunlit_share`` = facing and not shadowed, over the building rays;
    0 when the view sees no building."""
    from wenart.blender import camsearch

    a, b = camsearch.ray_grid(RAY_GRID, lens_mm=lens, sensor_mm=SENSOR_MM, resolution=RESOLUTION, shift_y=shift_y)
    dirs = camsearch.camera_directions(position, target, a, b)
    labels, t, nrm = model.cast(position, dirs, want_normals=True)
    hit = (labels == LABELS["building"]) & np.isfinite(t)
    n = int(hit.sum())
    if n == 0:
        return {"building_rays": 0, "facing_share": 0.0, "shadowed_share": 0.0, "sunlit_share": 0.0}
    pos = np.asarray(position, dtype=np.float64)
    pts = pos[None, :] + dirs[hit] * t[hit][:, None]
    nh = nrm[hit]
    facing = nh @ np.asarray(sun_dir, dtype=np.float64) > 1e-6
    shadow = np.zeros(n, dtype=bool)
    if facing.any():
        shadow[facing] = model.occluded(pts[facing] + nh[facing] * NORMAL_EPS_M, sun_dir, skip=SHADOW_SKIP)
    lit = facing & ~shadow
    return {"building_rays": n, "facing_share": round(float(facing.sum()) / n, 4),
            "shadowed_share": round(float(shadow.sum()) / max(1, int(facing.sum())), 4),
            "sunlit_share": round(float(lit.sum()) / n, 4)}


def sun_view_record(model: "ExteriorModel", plan: dict, sun: dict) -> dict:
    """Looks round L2 (pure): the sun record of a camera plan: the sun, the view's ``offset_deg`` from the sun's
    azimuth (``sun_offset_deg``), its ``sunlit_share`` (``sunlit_stats``) and its ``status``: ``into_sun`` (the offset is
    at most ``SUN_MIN_OFFSET_DEG``), else ``shaded`` (the sunlit share is under ``SUNLIT_MIN_SHARE``), else ``sunlit``."""
    sun_dir = sun_vector(sun)
    offset = sun_offset_deg(plan["position"], plan["target"], sun_dir)
    stats = sunlit_stats(model, plan["position"], plan["target"], float(plan["lens_mm"]),
                         float(plan.get("shift_y") or 0.0), sun_dir)
    if offset is not None and offset <= SUN_MIN_OFFSET_DEG + 1e-9:
        status = "into_sun"
    elif stats["sunlit_share"] < SUNLIT_MIN_SHARE - 1e-9:
        status = "shaded"
    else:
        status = "sunlit"
    return {"azimuth_deg": round(float(sun["azimuth_deg"]), 3), "elevation_deg": round(float(sun.get("elevation_deg") or 0.0), 3),
            "offset_deg": offset, **stats, "status": status}


def _view_angle_deg(a: dict, b: dict) -> float:
    """The angle between the horizontal directions two plans look along (pure)."""
    va = (a["target"][0] - a["position"][0], a["target"][1] - a["position"][1])
    vb = (b["target"][0] - b["position"][0], b["target"][1] - b["position"][1])
    diff = abs(math.degrees(math.atan2(va[1], va[0]) - math.atan2(vb[1], vb[0]))) % 360.0
    return min(diff, 360.0 - diff)


def _first_reason(text, limit: int = 200) -> str:
    """The first reason of a refusal text (reasons are joined by `` | `` or ``; ``) and how many more there are, at most
    ``limit`` characters (pure): a decision or a warning carries this, the full text stays in the candidate list."""
    parts = [x.strip() for x in str(text or "").replace(" | ", "; ").split("; ") if x.strip()]
    if not parts:
        return ""
    first = parts[0] if len(parts[0]) <= limit else parts[0][:limit - 3] + "..."
    return first + (f" (and {len(parts) - 1} more)" if len(parts) > 1 else "")


def sun_outcome_text(status: str, rec: Optional[dict]) -> str:
    """The reason a view of ``status`` is not sunlit, in one line (pure; the manifest's candidate log)."""
    if rec is None:
        return "no sun record"
    at = f" at {rec['clock']} solar time" if rec.get("clock") else ""       # looks round L9: the hour the view was measured at
    if status == "into_sun":
        return f"looks {rec['offset_deg']:g} degrees off the sun's azimuth{at} (at most {SUN_MIN_OFFSET_DEG:g} is into the sun)"
    if status == "shaded":
        if rec.get("clock"):
            return (f"mostly in shade at every hour tried (the best, {rec['clock']}, lights {rec['sunlit_share']:.0%} of its building; at "
                    f"least {SUNLIT_MIN_SHARE:.0%} is a sunlit view)")
        return (f"mostly in shade: {rec['sunlit_share']:.0%} of its building is sunlit (at least "
                f"{SUNLIT_MIN_SHARE:.0%} is a sunlit view)")
    return f"sunlit{at}: {rec['sunlit_share']:.0%} of its building, {rec['offset_deg']:g} degrees off the sun's azimuth"


def hour_search_params(cfg: Optional[dict] = None) -> dict:
    """Looks round L9 (pure): ``{"enabled", "max_hours"}`` of the planner's hour search, from ``BUILTIN`` (the ``exterior_sun:`` block of
    wenart/defaults.yaml) with the keys of ``cfg`` over it."""
    c = dict(BUILTIN, **(cfg or {}))
    return {"enabled": bool(c["hour_search"]), "max_hours": max(1, int(c["hour_search_max_hours"]))}


def sun_hour_search(model: "ExteriorModel", plan: dict, path: Sequence[dict], frame_offset_deg: float, dl_cfg: Optional[dict] = None,
                    max_hours: Optional[int] = None, project_sun: Optional[dict] = None, turn_deg: float = 0.0) -> tuple[dict, dict]:
    """``(sun record, hour record)`` of a view under the hours of the day (looks round L9; needs the model). The hours are the
    ranking of ``daylight.hour_candidates`` (the sun behind the camera within ``sun_behind_camera_max_deg`` and inside the elevation
    band first, by the modelled share of the facades the view shows, then the others nearest behind the camera); each is measured
    in turn (``sun_view_record``; an hour whose sun is within ``SUN_MIN_OFFSET_DEG`` of the view's direction is not cast) until one
    is ``sunlit`` (at least ``SUNLIT_MIN_SHARE`` of the building in the sun), at most ``max_hours``. The first sunlit hour is the
    view's; where none is, the hour with the largest sunlit share (``status`` ``shaded``) is the best tried. The sun record is
    ``sun_view_record``'s under that hour's sun plus ``hour``, ``clock``, ``compass_azimuth_deg``, ``behind_deg``, ``feasible``;
    the hour record (``plan["sun_hour"]``) adds the rows tried, the frame (``frame_offset_deg``, ``north_turn_deg``) and, with
    ``project_sun``, the view's share under that one sun (the share before round L9)."""
    from wenart.blender import daylight as DL
    from wenart.blender import sunny as SU

    limit = int(hour_search_params()["max_hours"] if max_hours is None else max_hours)
    ranked = DL.hour_candidates(SU.view_direction_az(plan), SU.view_facades(model, plan), path, frame_offset_deg, dl_cfg)
    tried, chosen, best = [], None, None
    for cand in ranked[:max(1, limit)]:
        hsun = {"azimuth_deg": cand["azimuth_deg"], "elevation_deg": cand["elevation_deg"]}
        offset = sun_offset_deg(plan["position"], plan["target"], sun_vector(hsun))
        if offset is not None and offset <= SUN_MIN_OFFSET_DEG + 1e-9:
            tried.append({"hour": cand["hour"], "clock": cand["clock"], "sunlit_share": None, "status": "into_sun",
                          "offset_deg": offset, "behind_deg": cand["behind_deg"], "feasible": cand["feasible"]})
            continue
        rec = sun_view_record(model, plan, hsun)
        tried.append({"hour": cand["hour"], "clock": cand["clock"], "sunlit_share": rec["sunlit_share"], "status": rec["status"],
                      "offset_deg": rec["offset_deg"], "behind_deg": cand["behind_deg"], "feasible": cand["feasible"]})
        if best is None or rec["sunlit_share"] > best[1]["sunlit_share"] + 1e-9:
            best = (cand, rec)
        if rec["status"] == "sunlit":
            chosen = (cand, rec)
            break
    if chosen is None:
        if best is None:                    # every hour looks into the sun: the first of the ranking, measured
            cand = ranked[0]
            best = (cand, sun_view_record(model, plan, {"azimuth_deg": cand["azimuth_deg"], "elevation_deg": cand["elevation_deg"]}))
        chosen = best
    cand, rec = chosen
    rec = dict(rec, hour=cand["hour"], clock=cand["clock"], compass_azimuth_deg=cand["compass_azimuth_deg"],
               behind_deg=cand["behind_deg"], feasible=cand["feasible"])
    before = None
    if project_sun is not None:
        pr = sun_view_record(model, plan, project_sun)
        before = {k: pr[k] for k in ("azimuth_deg", "elevation_deg", "offset_deg", "sunlit_share", "status")}
    lit = rec["status"] == "sunlit"
    row = {"hour": cand["hour"], "clock": cand["clock"], "azimuth_deg": cand["azimuth_deg"], "elevation_deg": cand["elevation_deg"],
           "compass_azimuth_deg": cand["compass_azimuth_deg"], "behind_deg": cand["behind_deg"], "feasible": cand["feasible"],
           "sunlit_share": rec["sunlit_share"], "status": rec["status"], "searched": len(tried), "available": len(ranked),
           "tried": tried, "frame_offset_deg": round(float(frame_offset_deg), 3), "north_turn_deg": round(float(turn_deg), 3),
           "project_sun": before, "decided_by": "code", "inferred": True,
           "rule": (f"{cand['clock']} solar time: {rec['sunlit_share']:.0%} of the building sunlit, the sun {cand['behind_deg']:g} degrees off "
                    f"straight behind the camera, {cand['elevation_deg']:g} degrees up" if lit else
                    f"no hour of the day reaches {SUNLIT_MIN_SHARE:.0%} sunlit ({len(tried)} of {len(ranked)} measured): the best, "
                    f"{cand['clock']}, gives {rec['sunlit_share']:.0%}")}
    return rec, row


def second_pass_wins(one: dict, two: dict) -> bool:
    """Looks round L9 (pure): the second planning pass (another sun-path turn) is kept only when it keeps no fewer views AND
    strictly more of its views have an hour with the sun behind the camera (the tallies of ``plan_exterior``: ``views``,
    ``feasible``). More views with fewer suns behind the camera, or the same number of both, is not kept."""
    return two["views"] >= one["views"] and two["feasible"] > one["feasible"]


def plan_exterior(model: ExteriorModel, building: dict, levels: Sequence[dict], plot: Sequence = (),
                  variant: Optional[str] = None, sun: Optional[dict] = None, main: Optional[dict] = None,
                  log: Optional[dict] = None, daylight: Optional[dict] = None) -> tuple[list[dict], list[dict]]:
    """``(plans, dropped)`` of the exterior cameras of a variant (``_plan_exterior`` below holds the rules and the docstring).

    Looks round L9, the project's one sun-path turn: the first pass decides it from the fixed views and the four default corner
    views (``ensure_turn``), the set that comes out may hold other views (a slot moved round the corner, a replaced corner). Where
    a view of that set has no hour with the sun behind the camera at that turn and ``daylight.best_turn`` on the set's own views
    names another turn, the set is planned once more at that turn (``daylight["turn_deg"]``); the second pass is kept only when it
    keeps no fewer views and strictly more of them have the sun behind the camera (``second_pass_wins``). The street the first pass
    left (the neighbour relaxes it kept) is put back when it is the one kept, and the tries of the pass that was not kept are marked
    ``undone`` (review R1). The log's ``daylight.passes`` says both."""
    dl_in = daylight if (daylight and daylight.get("applied") and sun is not None and hour_search_params()["enabled"]) else None
    first_log: dict = {} if log is not None else None
    plans, dropped = _plan_exterior(model, building, levels, plot, variant, sun, main, first_log, daylight)
    if dl_in is None or dl_in.get("turn_deg") is not None:
        if log is not None:
            log.update(first_log or {})
        return plans, dropped

    def tally(ps):
        hs_ = [p["sun_hour"] for p in ps if p.get("sun_hour")]
        return {"views": len([p for p in ps if not p.get("site_view")]), "with_hour": len(hs_),
                "feasible": sum(1 for h in hs_ if h["feasible"]), "turn_deg": hs_[0]["north_turn_deg"] if hs_ else 0.0}

    one = tally(plans)
    passes = [one]
    chosen, which = (plans, dropped, first_log), 0
    if one["with_hour"] and one["feasible"] < one["with_hour"] and not dl_in.get("north_drawn"):
        from wenart.blender import daylight as DL
        from wenart.blender import sunny as SU

        cfg = DL.cfg_of(dl_in.get("cfg"))
        path = DL.sun_path(float(dl_in["latitude_deg"]), cfg)
        views_ = {p["name"]: {"facades": SU.view_facades(model, p), "view_az": SU.view_direction_az(p)}
                  for p in plans if p.get("sun_hour")}
        turn2, _off2 = DL.best_turn(views_, float(dl_in.get("north_deg", 0.0)), False, path, cfg)
        if abs(turn2 - one["turn_deg"]) > 1e-6:
            street1 = model.street_state()
            second_log: dict = {} if log is not None else None
            plans2, dropped2 = _plan_exterior(model, building, levels, plot, variant, sun, main, second_log,
                                              dict(dl_in, turn_deg=turn2))
            two = tally(plans2)
            passes.append(two)
            if second_pass_wins(one, two):
                chosen, which = (plans2, dropped2, second_log), 1
                model.undo_try_rows(0, street1["tries"], "the first planning pass was not kept (the set was planned again at another turn)")
            else:
                model.restore_street(street1)
                model.undo_try_rows(street1["tries"], None, "the second planning pass was not kept")
    plans, dropped, chosen_log = chosen
    if log is not None:
        log.update(chosen_log or {})
        if log.get("daylight"):
            log["daylight"]["passes"] = [dict(x, kept=(i == which)) for i, x in enumerate(passes)]
    return plans, dropped


def _plan_exterior(model: ExteriorModel, building: dict, levels: Sequence[dict], plot: Sequence = (),
                   variant: Optional[str] = None, sun: Optional[dict] = None, main: Optional[dict] = None,
                   log: Optional[dict] = None, daylight: Optional[dict] = None) -> tuple[list[dict], list[dict]]:
    """``(plans, dropped)`` of the exterior cameras of a variant (pure; module docstring). Every record has
    the scene manifest's camera fields (§1.6b row 11): ``kind`` exterior, ``room_id`` / ``level_id`` null,
    ``index``, ``variant``, ``view`` (corner / aerial / elevation), ``sides`` (the ``$defs/side`` names of the
    facades it looks at), ``region_id`` (the drawn elevation's) and ``dropped_reason`` (null for a plan).

    Looks round L2 (module docstring): ``sun`` = ``{"azimuth_deg" (clockwise from the building's +Y), "elevation_deg"}``
    chooses the set with the sun (``sun_view_record``: no view into the sun, every facade view mostly sunlit, at most
    ``SHADED_VIEWS_MAX`` shaded ones); without it the set is chosen as before. ``main``: the build's main (entrance)
    facade (``site.main_facade`` with the level outlines), so the views and the sun the build turned to it agree; else it
    is found here. ``log`` (a dict, filled): the sun, the thresholds, every candidate view with its offset, sunlit share,
    status and why it was kept or not, and what each kept view replaced. ``main`` is the one main-facade decision of the build (``prep["main_facade"]``, ``site.main_facade``;
    13 Dec 2026, looks round L3): the street and the sun use it too; decided here from the model's outline only when not
    given (tests).

    Looks round L9 (module docstring): ``daylight`` (``build.daylight_plan_input``: ``{"applied", "cfg" (the ``daylight:`` block),
    "latitude_deg", "north_deg", "north_drawn", ...}``) with ``sun`` makes every shade test of the set with the hour search
    (``sun_hour_search``); ``sun`` then only names the project sun the shares "before" are measured under. Without ``daylight``
    (or ``applied`` false, or ``hour_search`` off) the one-sun test stays. Each plan has ``sun_hour`` (the hour record) and its
    ``sun`` is measured with that hour's sun; the log gets a ``daylight`` block."""
    if len(model.outline) < 3:
        return [], [{"name": "ext_*", "kind": KIND, "view": None, "room_id": None, "level_id": None, "sides": [],
                     "region_id": None, "variant": variant, "dropped": True, "dropped_reason": "no building outline"}]
    if hasattr(model, "neighbour_unrelax"):
        model.neighbour_unrelax()        # N1: plan on the street as it was drawn up, whatever a former run relaxed
    rect = _rect(model)
    corners = geom2d.rectangle_corners(rect)
    cx, cy = rect["center"]
    zmid = (model.z_range[0] + model.z_range[1]) / 2.0
    north, north_src = S.north_deg(building)
    north_known = not north_src.startswith("assumed")
    plans, dropped = [], []
    sun_dir = sun_vector(sun)
    started = time.perf_counter()
    hs = hour_search_params()
    dl = None                      # looks round L9: the hour search's state (None: the one-sun test of round L2)
    if sun_dir is not None and daylight and daylight.get("applied") and hs["enabled"]:
        from wenart.blender import daylight as DL
        from wenart.blender import sunny as SU

        dl_cfg = DL.cfg_of(daylight.get("cfg"))
        dl = {"cfg": dl_cfg, "path": DL.sun_path(float(daylight["latitude_deg"]), dl_cfg), "turn": None, "offset": None,
              "latitude_deg": float(daylight["latitude_deg"]), "force_turn": daylight.get("turn_deg"),
              "north": float(daylight.get("north_deg", north)), "drawn": bool(daylight.get("north_drawn", north_known)),
              "searched": 0, "measures": 0}

    def keep(plan):
        (dropped if plan.get("dropped") else plans).append(plan)

    def sides_at(corner):
        return [S.side_of(v, north, north_known) for v in _corner_axes(corner, rect)]

    def ensure_turn():
        """The project's one sun-path turn (looks round L9), decided on the first need from the fixed views and the four default
        corner views (geometry only: ``daylight.best_turn`` as round L7 chooses it), kept for every candidate of the set."""
        if dl["offset"] is not None:
            return
        refs = [p for p in elevation_plans + ([frontal_plan] if frontal_plan else []) if not p.get("dropped")]
        refs += [p for p in (corner_geom(k, "A", a0) for k in range(4)) if not p.get("dropped")]
        views_ = {p["name"]: {"facades": SU.view_facades(model, p), "view_az": SU.view_direction_az(p)} for p in refs}
        if dl["force_turn"] is not None:         # the second pass of ``plan_exterior``: the turn of the first pass's own set
            turn_, offset_ = float(dl["force_turn"]), (-dl["north"] + float(dl["force_turn"])) % 360.0
        elif views_:
            turn_, offset_ = DL.best_turn(views_, dl["north"], dl["drawn"], dl["path"], dl["cfg"])
        else:
            turn_, offset_ = 0.0, (-dl["north"]) % 360.0
        dl["turn"], dl["offset"] = turn_, offset_
        dl["turn_views"] = sorted(views_)

    def sun_rec_of(plan_like):
        """The sun record of a view (a plan, or a place with ``position``, ``target``, ``lens_mm``, ``shift_y``): the one-sun
        ``sun_view_record``, or with the hour search (round L9) the best hour's record (``sun_hour_search``)."""
        if dl is None:
            return sun_view_record(model, plan_like, sun), None
        ensure_turn()
        rec, hour = sun_hour_search(model, plan_like, dl["path"], dl["offset"], dl["cfg"], hs["max_hours"], sun, dl["turn"])
        dl["searched"] += 1
        dl["measures"] += hour["searched"]
        return rec, hour

    def with_sun(plan):
        """The plan with its sun record (a view that was not dropped, when there is a sun); with the hour search its best
        hour (``plan["sun_hour"]``) too."""
        if sun_dir is not None and not plan.get("dropped"):
            plan["sun"], hour = sun_rec_of(plan)
            if hour is not None:
                plan["sun_hour"] = hour
        return plan

    terrain = model.terrain or {"kind": "flat", "z": {a: model.z_range[0] for a in S.AXES}}
    if main is None:
        main = S.main_facade(building, levels, terrain, model.outline)
    md = main["direction"]
    pts_all = building_points(model)
    # fix round after P5 (module docstring): a long, low building's corner and frontal views are framed closer, on
    # the same view lines; their blocked fallbacks only move out
    low = long_low(model)
    eye_note = LONG_LOW_NOTE.format(length=low["length_m"], height=low["height_m"]) if low else ""
    eye_extra = {"long_low": dict(low)} if low else {}
    sun_log = {"candidates": [], "kept": {}, "replaced": {}, "notes": []}
    fixed_axis: dict = {}            # camera name -> the facade direction ("+x" ...) a fixed view looks at

    # ---- the drawn elevations and the frontal view of the entrance facade (planned first: a shaded one takes the set's
    # shaded allowance before the corner views are chosen; they show what no other view shows, so they are never dropped
    # for their light). Kept below in the order the set has always had.
    views, _warnings = elevation_views(building)
    height = model.z_range[1] - model.z_range[0]
    tan_h = SENSOR_MM / 2.0 / 28.0
    elevation_plans = []
    for i, ev in enumerate(views):
        name = f"ext_{6 + i}"
        u = ev["outward"]
        w = (-u[1], u[0])
        along = [p[0] * u[0] + p[1] * u[1] for p in model.outline]
        across = [p[0] * w[0] + p[1] * w[1] for p in model.outline]
        a, b = max(along), (min(across) + max(across)) / 2.0
        face = (u[0] * a + w[0] * b, u[1] * a + w[1] * b)
        width = max(across) - min(across)
        fit = max(width / 2.0 / tan_h / FRAME_FILL, height / 2.0 / (tan_h * RESOLUTION[1] / RESOLUTION[0]) / FRAME_FILL)
        side = ev["side"] or S.side_of(u, north, north_known)
        cands = []
        for frac in ELEVATION_STEPS:
            dist = max(4.0, fit * frac)
            p = (face[0] + u[0] * dist, face[1] + u[1] * dist)
            cands.append(((p[0], p[1], _eye(model, *p)), f"{dist:.1f} m in front of the {side} facade"))
        fixed_axis[name] = S.nearest_axis(u)
        elevation_plans.append(_try(model, building, levels, name, "elevation", cands, (face[0], face[1], zmid),
                                    extra={"side": side, "sides": [side], "region_id": ev["region_id"],
                                           "variant": variant}, keep_best_share=True,
                                    lens_min=S.INFERRED_STREET["elevation_lens_min_mm"]))

    # Milestone 11 E14: one frontal view of the entrance facade, unless a drawn elevation already looks at it.
    main_side = S.side_of(md, north, north_known)
    frontal_plan = None
    fixed_axis[f"ext_{6 + len(views)}"] = S.nearest_axis(md)
    if not any(ev["outward"][0] * md[0] + ev["outward"][1] * md[1] > math.cos(math.radians(30.0)) for ev in views):
        along = [p[0] * md[0] + p[1] * md[1] for p in model.outline]
        w = (-md[1], md[0])
        across = [p[0] * w[0] + p[1] * w[1] for p in model.outline]
        a, b = max(along), (min(across) + max(across)) / 2.0
        face = (md[0] * a + w[0] * b, md[1] * a + w[1] * b)
        aim = (face[0], face[1], zmid)
        d0, _rec = fill_distance(model, face, md, aim, pts_all)
        d_close = fill_distance(model, face, md, aim, pts_all, fill_target=low["fill_target"])[0] if low else None
        cands = []
        for dist, close in eye_distances(d0, d_close):
            p = (face[0] + md[0] * dist, face[1] + md[1] * dist)
            cands.append(((p[0], p[1], _eye(model, *p)), f"{dist:.1f} m in front of the {main_side} (entrance) facade"
                                                         f"{eye_note if close else ''}"))
        frontal_plan = _try(model, building, levels, f"ext_{6 + len(views)}", "frontal", cands, aim,
                            lens_mm=EYE_LENS_MM,
                            extra={"side": main_side, "sides": [main_side], "variant": variant,
                                   "main_facade": main["axis"], "main_facade_source": main["source"],
                                   **eye_extra}, keep_best_share=True)
    # ---- the four eye-level corner views
    lens_order = [CORNER_LENS_MM] + ([EYE_LENS_MM] if abs(CORNER_LENS_MM - EYE_LENS_MM) > 1e-6 else [])
    cache: dict = {}

    def corner_normals(k, ori):
        """The outward normals ``(n1, n2)`` of corner ``k``'s two facades: ``n1`` the one its view is turned to
        (A: the facade more aligned with the main facade; B: the other one)."""
        n1, n2 = _corner_axes(corners[k], rect)
        if abs(n1[0] * md[0] + n1[1] * md[1]) < abs(n2[0] * md[0] + n2[1] * md[1]):
            n1, n2 = n2, n1
        return (n2, n1) if ori == "B" else (n1, n2)

    def corner_setup(k, ori, ang_deg, lens):
        # Milestone 11 E14: the camera stands CORNER_ANGLE_DEG off the facade it faces (``ori`` "A": the facade more
        # aligned with the main facade, so the main facade at the two front corners and the back facade at the two back
        # ones; "B": the other facade of the corner, looks round L2), at the distance where the building fills about
        # FILL_TARGET of the frame through ``lens`` (straight verticals: level, lens shift). Returns the places, the aim,
        # the plan's extra record, the view line ``d`` and the distances of its places.
        corner = corners[k]
        n1, n2 = corner_normals(k, ori)
        ang = math.radians(ang_deg)
        d = (math.cos(ang) * n1[0] + math.sin(ang) * n2[0], math.cos(ang) * n1[1] + math.sin(ang) * n2[1])
        aim = (corner[0], corner[1], zmid)
        d0, _rec = fill_distance(model, corner, d, aim, pts_all, lens)
        d_close = fill_distance(model, corner, d, aim, pts_all, lens, fill_target=low["fill_target"])[0] if low else None
        facing = S.side_of(n1, north, north_known)
        cands, dists = [], []
        for dist, close in eye_distances(d0, d_close):
            p = (corner[0] + d[0] * dist, corner[1] + d[1] * dist)
            dists.append(dist)
            cands.append(((p[0], p[1], _eye(model, *p)), f"{dist:.1f} m from the building corner, "
                                                         f"{ang_deg:g} degrees off the {facing} facade"
                                                         f"{eye_note if close else ''}"))
        extra = {"corner": k + 1, "sides": sides_at(corner), "variant": variant, "faces": facing,
                 "main_facade": main["axis"], "orientation": ori, "angle_deg": ang_deg, **eye_extra}
        return cands, aim, extra, d, dists, facing

    def corner_try(k, ori, ang_deg, lens):
        cands, aim, extra, _d, _dists, _facing = corner_setup(k, ori, ang_deg, lens)
        # a refused slot searches its own ring afterwards (``ring_plan``), not blind steps: moves=False
        return _try(model, building, levels, f"ext_{k + 1}", "corner", cands, aim, lens_mm=lens, extra=extra, moves=False)

    def corner_plan(k, ori, ang_deg):
        """Corner ``k``'s view as ``corner_geom`` plans it, with its sun record (looks round L9: the geometry is planned once;
        the sun record, with the hour search, is made on first use)."""
        if (k, ori, ang_deg) in cache:
            return cache[(k, ori, ang_deg)]
        cache[(k, ori, ang_deg)] = with_sun(corner_geom(k, ori, ang_deg))
        return cache[(k, ori, ang_deg)]

    geom_cache: dict = {}

    def corner_geom(k, ori, ang_deg):
        """Corner ``k``'s view with ``ori`` (A: as before, B: the other facade) ``ang_deg`` off its facade, at
        ``CORNER_LENS_MM``; the Milestone 11 lens only where every place at the longer lens is refused (recorded in
        ``lens_rule``); no sun record yet (looks round L9: the sun-path turn is decided from the geometry of the default views)."""
        if (k, ori, ang_deg) in geom_cache:
            return geom_cache[(k, ori, ang_deg)]
        refused = []
        comp_refused: list = []
        blocked_nb: set = set()
        plan = None
        for lens in lens_order:
            plan = corner_try(k, ori, ang_deg, lens)
            blocked_nb.update(plan.get("neighbour_blocked") or [])
            if not plan.get("dropped"):
                if refused:
                    plan["lens_rule"] = (f"{lens:g} mm: no place at {CORNER_LENS_MM:g} mm is free "
                                         f"({'; '.join(refused)[:240]})")
                else:
                    plan["lens_rule"] = (f"{lens:g} mm eye-level 3/4 view (the {CORNER_LENS_RANGE_MM[0]:g}-"
                                         f"{CORNER_LENS_RANGE_MM[1]:g} mm lens of looks round L2: the near corner does not loom)")
                break
            refused.append(f"{lens:g} mm: {plan['dropped_reason']}")
            comp_refused += plan.get("composition_refused") or []
        else:
            plan["dropped_reason"] = " | ".join(refused)
            if comp_refused:
                plan["composition_refused"] = comp_refused
            if blocked_nb:
                plan["neighbour_blocked"] = sorted(blocked_nb, key=str)
        geom_cache[(k, ori, ang_deg)] = plan
        return plan

    def axis_of(p):
        """The facade direction (``"+x"`` ...) a plan of any kind looks at (corner: its ``faces`` facade, by its
        orientation; elevation and frontal: the facade drawn or the entrance's)."""
        if p.get("view") == "corner" and p.get("orientation") in ("A", "B"):
            return S.nearest_axis(corner_normals(p["corner"] - 1, p["orientation"])[0])
        return fixed_axis.get(p.get("name"))

    def usable(p):
        return p is not None and not p.get("dropped")

    def sunlit(p):
        return usable(p) and (sun_dir is None or p["sun"]["status"] == "sunlit")

    def apart(p, others):
        return all(_view_angle_deg(p, o) >= VIEW_APART_DEG - 1e-9 for o in others)

    def slot_of(p, k):
        """``p`` (a candidate of any corner) as the plan of slot ``ext_<k+1>``."""
        return dict(p, name=f"ext_{k + 1}", index=k + 1)

    def facing_sun(k, ori):
        """How squarely the facade the view of corner ``k`` is turned to faces the sun (the dot of its normal with the
        horizontal direction to the sun; a candidate with a value <= 0 is not planned)."""
        n1 = corner_normals(k, ori)[0]
        if dl is not None:               # looks round L9: the hour search lights it when ANY hour of the day's path faces it
            ensure_turn()
            best_ = -1.0
            for h_ in dl["path"]:
                az_ = math.radians((float(h_["azimuth_deg"]) + dl["offset"]) % 360.0)
                best_ = max(best_, n1[0] * math.sin(az_) + n1[1] * math.cos(az_))
            return best_
        h = math.hypot(float(sun_dir[0]), float(sun_dir[1]))
        return (n1[0] * float(sun_dir[0]) + n1[1] * float(sun_dir[1])) / h if h > 1e-9 else 1.0

    def composition_refusals(plans_by_key, kept_views, slots):
        """``{slot: [{candidate, how, why, ...}]}``: the sunlit places of the dropped candidates (of any corner) that the
        composition rule refused and that look along a line no kept view looks along (the ``apart`` rule; review 1 and
        review 2 of round L6, N4): what a slot lost to the neighbours, not to the sun, says about itself. A place is given to
        one slot only, the lost slot whose corner is the nearest of all four corners to it (a place nearest to a kept slot's corner
        is nobody's), so two slots never quote one place and a slot never quotes another corner's place."""
        out: dict = {k: [] for k in slots}
        if sun_dir is None or not slots:
            return out
        for (j, o, a), p in sorted(plans_by_key.items()):
            for r in (p.get("composition_refused") or [])[:int(COMPOSITION["refused_probe_max"])]:
                if not apart({"position": r["position"], "target": r["target"]}, kept_views):
                    continue
                rec, _hour = sun_rec_of({"position": r["position"], "target": r["target"], "lens_mm": r["lens_mm"],
                                         "shift_y": r["shift_y"]})
                if rec["status"] != "sunlit":
                    continue
                near = min(range(4), key=lambda k: (math.hypot(corners[k][0] - r["position"][0],
                                                              corners[k][1] - r["position"][1]), k))
                if near not in out:        # review 3 (P2): its nearest corner is a kept slot's: the place is not this slot's
                    continue
                if len(out[near]) >= int(COMPOSITION["refused_log_max"]):
                    continue
                out[near].append({"candidate": f"corner {j + 1} {o} {a:g} degrees", "how": r["how"], "why": r["why"],
                                  "position": list(r["position"]),
                                  "share": r["share"], "nearest_centre_m": r["nearest_centre_m"],
                                  "hidden_share": r["hidden_share"], "sunlit_share": rec["sunlit_share"]})
        return out

    ring_places: dict = {}          # slot -> the places each ring pass measured (looks round L8: the lost slot's record says)

    def ring_plan(k, taken, relax=False):
        """``(plan, key)`` of slot ``k`` from its own ring, or None (looks round L6, reviews 1 and 2): the slot's own corner,
        the default facade then its other one, at ``ring_distances`` of the view, turned round the corner by
        ``ring_angles_deg`` (the nearest to the view's line first). A place needs the one-cast composition check, the view
        check, the frame (``need_fit``) and the sun; the first that passes all, looks along a line no kept view looks along
        and is sunlit is the slot's view. Then a bisection (``ring_refine_steps``): at one distance, two neighbouring angles
        of which one was refused by the composition rule and the other was shaded fail for opposite reasons (the neighbours
        stand on one side of the view, the shade grows towards the facade that turns from the sun): the midpoint is tried,
        and the half whose end failed the other way is kept, up to the named number of steps. At most ``ring_budget``
        places in all. Only for a slot whose candidates the composition rule refused (the places it refused say why in the
        plan's warning). Looks round L8: the ring measures at least ``composition_places_min`` places before the slot is given
        up (the angles of ``ring_angles_more_deg`` are added until it does), and with ``relax`` a place the composition rule
        refuses changes the inferred neighbours first (``relax_neighbours``; undone when the place is not the slot's view)."""
        c = COMPOSITION
        own = [p for (j, _o, _a), p in cache.items() if j == k and (p.get("composition_refused") or p.get("neighbour_blocked"))]
        if not own:
            return None
        why_first = (own[0]["composition_refused"][0]["why"] if own[0].get("composition_refused")
                     else f"{own[0]['dropped_reason']}")
        refused_by = "by the composition rule " if own[0].get("composition_refused") else ""
        spent = [0]
        ring_places.setdefault(k, []).append(spent)
        for lens in lens_order:
            for ori in ("A", "B"):
                if sun_dir is not None and facing_sun(k, ori) <= 0.0:
                    continue                              # its facade turns away from the sun: no place can be sunlit
                cands, aim, extra, d, dists, facing = corner_setup(k, ori, a0, lens)
                corner = corners[k]
                ring_d = ring_distances(dists)

                def evaluate(off, dist, lens=lens, ori=ori, aim=aim, extra=extra, d=d, facing=facing):
                    """``(plan | None, kind)``; kind: ok, into_sun, budget, composition (refused by the rule), shaded, apart,
                    other (not free, no view, does not fit)."""
                    ca, sa = math.cos(math.radians(off)), math.sin(math.radians(off))
                    dd = (d[0] * ca - d[1] * sa, d[0] * sa + d[1] * ca)
                    q = (corner[0] + dd[0] * dist, corner[1] + dd[1] * dist)
                    pos = (q[0], q[1], _eye(model, q[0], q[1]))
                    how = (f"{dist:.1f} m from the building corner, {off:+g} degrees round the corner from the "
                           f"{a0:g} degrees off the {facing} facade view (the slot's own ring)")
                    if sun_dir is not None and dl is None:    # no cast for a place that looks into the sun (round L9: with the hour
                        # search the place's own hour is searched below, the project sun does not judge it)
                        off_sun = sun_offset_deg(pos, aim, sun_dir)
                        if off_sun is not None and off_sun <= SUN_MIN_OFFSET_DEG + 1e-9:
                            return None, "into_sun"
                    if spent[0] >= int(c["ring_budget"]):
                        return None, "budget"
                    spent[0] += 1
                    logged, tried = len(model.relax_log), len(model.relax_tries)
                    snap = model.neighbour_snapshot() if relax and model.neighbour_site is not None else None
                    plan = _try(model, building, levels, f"ext_{k + 1}", "corner", [(pos, how)], aim, lens_mm=lens,
                                extra=extra, moves=False, cheap_first=True, need_fit=True, relax=relax)
                    if plan.get("dropped"):
                        return None, ("composition" if plan.get("composition_refused") else "other")
                    plan = with_sun(plan)
                    if sun_dir is not None and (plan["sun"]["status"] != "sunlit" or not apart(plan, taken)):
                        if snap is not None and len(model.relax_log) > logged:      # the place is not this slot's view
                            model.neighbour_restore(snap)
                            del model.relax_log[logged:]
                            model.undo_tries(tried, "the place is not this slot's view (shaded or looks along a kept view)")
                        return None, ("shaded" if plan["sun"]["status"] != "sunlit" else "apart")
                    plan["warning"] = "; ".join(w for w in (plan.get("warning"), f"moved: the place first chosen was refused "
                                                            f"{refused_by}({why_first})") if w)
                    plan["composition"] = dict(plan.get("composition") or {}, moved=how)
                    plan["ring"] = {"offset_deg": round(float(off), 3), "distance_m": round(float(dist), 2),
                                    "places_tried": spent[0]}
                    plan["lens_rule"] = f"{lens:g} mm: the slot's own ring (the places of the view's line were refused)"
                    return plan, "ok"

                kinds: dict = {}
                order = sorted(((abs(o), dist, o) for o in c["ring_angles_deg"] for dist in ring_d
                                if not (abs(o) < 1e-9 and any(abs(dist - x) < 1e-9 for x in dists))))
                for _a, dist, off in order:       # the view's own line at its own distances was refused already
                    plan, kind = evaluate(float(off), dist)
                    if kind == "ok":
                        return plan, (k, ori, a0, "ring")
                    if kind == "budget":
                        return None
                    kinds[(float(off), dist)] = kind
                if spent[0] < int(c["composition_places_min"]):      # looks round L8: more places before the slot is given up
                    for _a, dist, off in sorted((abs(o), dist, o) for o in c["ring_angles_more_deg"] for dist in ring_d):
                        if spent[0] >= int(c["composition_places_min"]):
                            break
                        plan, kind = evaluate(float(off), dist)
                        if kind == "ok":
                            return plan, (k, ori, a0, "ring")
                        if kind == "budget":
                            return None
                        kinds[(float(off), dist)] = kind
                offs = sorted(float(o) for o in c["ring_angles_deg"])
                for dist in ring_d:
                    for lo, hi in zip(offs, offs[1:]):
                        pair = (kinds.get((lo, dist)), kinds.get((hi, dist)))
                        if set(pair) != {"composition", "shaded"}:
                            continue
                        a, b = (lo, hi) if pair[0] == "composition" else (hi, lo)       # a: refused by the rule, b: shaded
                        for _step in range(int(c["ring_refine_steps"])):
                            mid = (a + b) / 2.0
                            plan, kind = evaluate(mid, dist)
                            if kind == "ok":
                                return plan, (k, ori, a0, "ring")
                            if kind == "budget":
                                return None
                            if kind == "composition":
                                a = mid
                            elif kind == "shaded":
                                b = mid
                            else:
                                break
        return None

    # looks round L9: the fixed views' sun records come here, after the corner closures: the hour search needs the project's one
    # sun-path turn, which is decided from the fixed views and the default corner views (``ensure_turn``)
    a0 = CORNER_ANGLES_DEG[0]
    for fp in elevation_plans + ([frontal_plan] if frontal_plan else []):
        with_sun(fp)
    fixed_views = [p for p in elevation_plans + ([frontal_plan] if frontal_plan else []) if not p.get("dropped")]
    shaded_used = sum(1 for p in fixed_views if (p.get("sun") or {}).get("status") in ("shaded", "into_sun"))
    for p in fixed_views:
        if p.get("sun") and p["sun"]["status"] != "sunlit":
            p["sun"]["decision"] = (f"kept although {sun_outcome_text(p['sun']['status'], p['sun'])}: it shows the "
                                    f"{p.get('side') or 'entrance'} facade ({'entrance' if p.get('view') == 'frontal' else 'drawn elevation'}), "
                                    f"never dropped for its light")
            sun_log["kept"][p["name"]] = p["sun"]["decision"]
        elif p.get("sun"):
            p["sun"]["decision"] = sun_outcome_text("sunlit", p["sun"])
            sun_log["kept"][p["name"]] = p["sun"]["decision"]
    if sun_dir is not None and shaded_used > SHADED_VIEWS_MAX:
        sun_log["notes"].append(
            f"{shaded_used} fixed view(s) (drawn elevations or the entrance view) are shaded or into the sun, more than the "
            f"{SHADED_VIEWS_MAX} shaded view(s) a set may have: they are never dropped for their light, so no corner view "
            f"is shaded")

    chosen: dict = {}
    why_default = {}
    not_tried: dict = {}
    for k in range(4):
        p = corner_plan(k, "A", a0)
        if sun_dir is None or (sunlit(p) and apart(p, [c[0] for c in chosen.values()] + fixed_views)):
            chosen[k] = (p, (k, "A", a0))
        else:
            why_default[k] = _first_reason(p["dropped_reason"]) if p.get("dropped") else \
                sun_outcome_text(p["sun"]["status"], p["sun"])
    if sun_dir is not None:
        # a slot whose own view is into the sun, shaded or refused: first the same corner (the same facade nearer square
        # on, then its other facade), then the best sunlit view of any other corner, each not looking along the line of a
        # view kept
        for k in range(4):
            if k in chosen:
                continue
            taken = [c[0] for c in chosen.values()] + fixed_views
            own = [(k, "A", a) for a in CORNER_ANGLES_DEG[1:]] + [(k, "B", a) for a in CORNER_ANGLES_DEG]
            others = [(j, o, a) for j in range(4) if j != k for o in ("A", "B") for a in CORNER_ANGLES_DEG]
            # the views are planned in the order of how squarely their facade faces the sun; a facade that turns away
            # from it is not planned at all (its view cannot be mostly sunlit): listed as not tried
            others.sort(key=lambda jo: (-facing_sun(*jo[:2]), jo))
            for jo in own + others:
                if facing_sun(*jo[:2]) <= 0.0:
                    not_tried[jo] = "not tried: the facade this view is turned to faces away from the sun"
                    continue
                p = corner_plan(*jo)
                if sunlit(p) and apart(p, taken):
                    chosen[k] = (p, jo)
                    break
        budget = max(0, SHADED_VIEWS_MAX - shaded_used)
        for k in range(4):
            if k in chosen:
                continue
            taken = [c[0] for c in chosen.values()] + fixed_views
            # a shaded view only where it shows a facade no sunlit view of the set shows (facades compared by direction)
            shown = {axis_of(c[0]) for c in chosen.values() if c[0]["sun"]["status"] == "sunlit"} | \
                    {axis_of(p) for p in fixed_views if (p.get("sun") or {}).get("status") == "sunlit"}
            if budget > 0:               # the views not planned for facing away from the sun may show a facade no other shows
                for jo in sorted(not_tried):
                    if jo[2] == a0 and jo not in cache and S.nearest_axis(corner_normals(*jo[:2])[0]) not in shown:
                        corner_plan(*jo)
            shaded = sorted((p for p in cache.values() if usable(p) and p["sun"]["status"] == "shaded"
                             and axis_of(p) not in shown), key=lambda p: -p["sun"]["sunlit_share"])
            shaded = [p for p in shaded if apart(p, taken)]
            if budget > 0 and shaded:
                chosen[k] = (shaded[0], (shaded[0]["corner"] - 1, shaded[0]["orientation"], shaded[0]["angle_deg"]))
                budget -= 1
                shaded_used += 1
    for k in range(4):         # a slot left empty whose places the composition rule refused: its own ring
        if k not in chosen and COMPOSITION["enabled"]:
            ring = ring_plan(k, [c[0] for c in chosen.values()] + fixed_views)
            if ring is None and COMPOSITION["relax_enabled"] and model.neighbour_site is not None:
                # looks round L8: still lost: the same ring again, now allowed to change the INFERRED neighbours (a smaller
                # house, one at the far side of its plot, the plot left as garden); a drawn thing is never changed
                ring = ring_plan(k, [c[0] for c in chosen.values()] + fixed_views, relax=True)
            if ring is not None:
                chosen[k] = ring
    if COMPOSITION["enabled"] and COMPOSITION["relax_enabled"] and model.neighbour_site is not None:
        # review pass 1 (F5): a slot whose own view the neighbours refused (the composition rule, or a house that blocks the
        # building) and that another corner's view fills would lose its facade to a guess of the pipeline: its own ring, now
        # allowed to change the inferred houses; the view it replaces moves to a lost slot when it still stands apart
        for k in range(4):
            if k not in chosen or chosen[k][1][0] == k:
                continue
            if not any(j == k and (p.get("composition_refused") or p.get("neighbour_blocked")) for (j, _o, _a), p in cache.items()):
                continue
            others = [c[0] for j, c in chosen.items() if j != k] + fixed_views
            ring = ring_plan(k, others)
            if ring is None:
                ring = ring_plan(k, others, relax=True)
            if ring is None:
                continue
            displaced = chosen[k]
            chosen[k] = ring
            free = [x for x in range(4) if x not in chosen]
            if free and apart(displaced[0], [ring[0]] + others):
                chosen[free[0]] = displaced
    used_keys = {jo: k for k, (_p, jo) in chosen.items()}
    lost_slots = [k for k in range(4) if k not in chosen]
    refused_sunlit = composition_refusals(cache, [c[0] for c in chosen.values()] + fixed_views, lost_slots)
    for k in range(4):
        if k not in chosen:
            own_view = (f"its default view (corner {k + 1} A {a0:g} degrees)" if dl is not None else "its own view")
            reason = (f"no sunlit view for this slot: {own_view} {why_default.get(k) or 'was refused'}; no other sunlit "
                      f"view looks along a different line, and {SHADED_VIEWS_MAX} shaded corner view(s) are allowed "
                      f"(only where one shows a facade no sunlit view shows)")
            lost = {"name": f"ext_{k + 1}", "kind": KIND, "view": "corner", "room_id": None, "level_id": None,
                    "index": k + 1, "dropped": True, "dropped_reason": reason, "corner": k + 1,
                    "sides": sides_at(corners[k]), "region_id": None, "variant": variant}
            if dl is not None:        # looks round L9: the best hour the hour search tried for this slot's own corner, and its share
                own_ = [(p_["sun"]["sunlit_share"], f"corner {j_ + 1} {o_} {a_:g} degrees", p_) for (j_, o_, a_), p_ in sorted(cache.items())
                        if j_ == k and usable(p_) and p_.get("sun_hour")]
                if own_:
                    share_, name_, pb = max(own_, key=lambda t: t[0])
                    h_ = pb["sun_hour"]
                    lost["best_hour_tried"] = {"candidate": name_, "hour": h_["hour"], "clock": h_["clock"], "sunlit_share": share_,
                                               "status": pb["sun"]["status"], "behind_deg": h_["behind_deg"],
                                               "hours_measured": h_["searched"], "project_sun_share":
                                               (h_.get("project_sun") or {}).get("sunlit_share")}
                    lost["dropped_reason"] += (f"; the best of the slot's {len(own_)} candidate place(s): {name_} at {h_['clock']} "
                                               f"solar time, {share_:.0%} of its building sunlit ({h_['searched']} hour(s) measured "
                                               f"there, none reaches {SUNLIT_MIN_SHARE:.0%})")
                    lost["best_hour_tried"]["places"] = len(own_)
            mine = refused_sunlit.get(k) or []
            if mine:                  # review 1 of round L6: the composition rule lost it, not the sun
                lost["dropped_reason"] = (f"no sunlit view clean of the neighbours: {len(mine)} sunlit place(s) of any "
                                          f"corner nearest to this one, refused by the composition rule (first: "
                                          f"{mine[0]['why']}); " + reason + lost["dropped_reason"][len(reason):])
                lost["composition_refused"] = mine[:int(COMPOSITION["refused_log_max"])]
            if k in ring_places:      # looks round L8: what the slot's ring measured before it was given up (both passes, review pass 1: F8)
                lost["composition_places_tried"] = sum(x[0] for x in ring_places[k])
                lost["composition_places_by_pass"] = [x[0] for x in ring_places[k]]
                lost["composition_places_min"] = int(COMPOSITION["composition_places_min"])
            tries = [dict(r) for r in model.relax_tries if r.get("view") == f"ext_{k + 1}"]
            if tries:                 # review pass 1 (F4): the neighbour steps tried for this slot, every one undone
                lost["neighbour_tries"] = tries
            keep(lost)
            continue
        p, jo = chosen[k]
        plan = slot_of(p, k)
        if sun_dir is not None:
            rec = dict(plan["sun"])
            if len(jo) == 4:
                rec["decision"] = (f"moved round the corner ({plan['placement']}): the places of its own view were refused by "
                                   f"the composition rule; {sun_outcome_text(rec['status'], rec)}")
            elif jo == (k, "A", a0):
                rec["decision"] = sun_outcome_text("sunlit", rec) if rec["status"] == "sunlit" else \
                    f"kept shaded (it shows the {plan.get('faces')} facade no sunlit view shows): {sun_outcome_text(rec['status'], rec)}"
            else:
                rec["replaces"] = {"corner": k + 1, "orientation": "A", "angle_deg": a0,
                                   "why": why_default.get(k, "")}
                where = (f"corner {k + 1} {jo[2]:g} degrees off its {plan.get('faces')} facade" if jo[0] == k else
                         f"corner {jo[0] + 1}, {jo[2]:g} degrees off its {plan.get('faces')} facade")
                rec["decision"] = (f"replaces the default view of corner {k + 1} ({why_default.get(k, 'refused')}) with "
                                   f"{where}: {sun_outcome_text(rec['status'], rec)}")
                if rec["status"] == "shaded":
                    rec["decision"] += (f"; a shaded view, the one allowed: it shows the {plan.get('faces')} facade, which "
                                        f"no sunlit view of the set shows")
                sun_log["replaced"][plan["name"]] = rec["replaces"]
            plan["sun"] = rec
            sun_log["kept"][plan["name"]] = rec["decision"]
        keep(plan)
    if sun_dir is not None:
        for (j, o, a), p in sorted(cache.items()):
            entry = {"candidate": f"corner {j + 1} {o} {a:g} degrees", "faces": p.get("faces"),
                     "lens_mm": p.get("lens_mm")}
            if p.get("dropped") and p.get("composition_refused"):
                cr = p["composition_refused"]
                entry.update(status="refused_composition", composition_refused=[
                    {k_: r[k_] for k_ in ("how", "why", "share", "nearest_centre_m", "hidden_share")} for r in cr],
                    outcome=f"refused by the composition rule: {len(cr)} place(s) (first: {cr[0]['how']}: {cr[0]['why']})")
            elif p.get("dropped"):
                entry.update(status="dropped", outcome=f"refused: {p['dropped_reason']}"[:400])
            else:
                s = p["sun"]
                entry.update(position=p["position"], offset_deg=s["offset_deg"], sunlit_share=s["sunlit_share"],
                             status=s["status"])
                if p.get("sun_hour"):         # looks round L9: the hour the share was measured at, and the share under the project sun
                    entry.update(hour=p["sun_hour"]["hour"], clock=p["sun_hour"]["clock"],
                                 project_sun_share=(p["sun_hour"].get("project_sun") or {}).get("sunlit_share"))
                if (j, o, a) in used_keys:
                    entry["outcome"] = f"kept as ext_{used_keys[(j, o, a)] + 1}"
                elif s["status"] != "sunlit":
                    entry["outcome"] = f"not used: {sun_outcome_text(s['status'], s)}"
                else:
                    entry["outcome"] = (f"not used: sunlit, but the slots were filled by better-ranked views or this "
                                        f"one looks within {VIEW_APART_DEG:g} degrees of one kept")
            sun_log["candidates"].append(entry)
        for (j, o, a), why in sorted(not_tried.items()):
            if (j, o, a) not in cache:
                sun_log["candidates"].append({"candidate": f"corner {j + 1} {o} {a:g} degrees", "status": "dropped",
                                              "outcome": why})

    # ---- the aerial view
    counts = _opening_counts(building, levels, model.outline)
    order = sorted(range(4), key=lambda k: (-sum(counts[S.nearest_axis(v)] for v in _corner_axes(corners[k], rect)), k))
    best = order[0]
    pts = building_points(model)
    from wenart.blender import copies as CP

    def aerial_plan(kc):
        corner = corners[kc]
        d = (corner[0] - cx, corner[1] - cy)
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        radius = float(np.max(np.linalg.norm(pts - np.array([cx, cy, zmid]), axis=1)))

        def aerial_cands(pitch_deg):
            out = []
            for scale in (1.0, 1.2, 1.5):
                dist = radius / math.tan(math.radians(20.0)) * scale
                h = dist * math.sin(math.radians(pitch_deg))
                horiz = dist * math.cos(math.radians(pitch_deg))
                out.append(((cx + d[0] * horiz, cy + d[1] * horiz, zmid + h),
                            f"aerial {dist:.1f} m from the centre, {pitch_deg:g} degrees down"))
            return out

        # Milestone 13 (D8): the one true aerial view of the policy (the vision critic's eye-level rule applies to
        # the corner and frontal views only; exterior_checks X6 allows one aerial and the site view). Fix round after
        # P3: the pitch keeps the horizon in the upper part of the frame (AERIAL_HORIZON_FRAC); the plan records
        # ``horizon_frac`` as the site view does.
        pitch = CP.pitch_for_horizon(AERIAL_HORIZON_FRAC, AERIAL_LENS_MM, AERIAL_PITCH_DEG)
        plan = _try(model, building, levels, "ext_5", "aerial", aerial_cands(pitch), (cx, cy, zmid), level_cam=False,
                    extra={"corner": kc + 1, "sides": sides_at(corner), "variant": variant, "aerial_allowed": True},
                    lens_max=AERIAL_LENS_MM)
        if not plan.get("dropped"):
            plan["horizon_frac"] = round(CP.horizon_fraction(-plan["pitch_deg"], plan["lens_mm"]), 4)
        return with_sun(plan)

    # the corner views were kept above (ext_1-4); now ext_5
    if flat_cut(building):
        # Milestone 12 (docs/milestone12.md §3.4, U2): a single drawn ground floor: no aerial view (it would show the
        # cut roof of a building whose upper floors are not drawn); eye-level views of the entrances instead.
        corner = corners[best]
        dropped.append({"name": "ext_5", "kind": KIND, "view": "aerial", "room_id": None, "level_id": None,
                        "index": 5, "dropped": True, "corner": best + 1, "sides": sides_at(corner),
                        "region_id": None, "variant": variant,
                        "dropped_reason": "flat_cut roof (upper floors not drawn): no aerial view"})
    else:
        tried = []
        aerial = None
        eye_views = [p for p in plans if p.get("view") == "corner"] + fixed_views
        for kc in (order if sun_dir is not None else order[:1]):
            plan = aerial_plan(kc)
            gap = None
            if sun_dir is not None:
                entry = {"candidate": f"aerial from corner {kc + 1}", "lens_mm": plan.get("lens_mm")}
                if plan.get("dropped"):
                    entry.update(status="dropped", outcome=f"refused: {plan['dropped_reason']}"[:400])
                else:
                    s = plan["sun"]
                    gap = min([_view_angle_deg(plan, v) for v in eye_views], default=180.0)
                    plan["sun"] = dict(s, apart_deg=round(gap, 1))
                    entry.update(position=plan["position"], offset_deg=s["offset_deg"], sunlit_share=s["sunlit_share"],
                                 status=s["status"], apart_deg=round(gap, 1))
                    if plan.get("sun_hour"):
                        entry.update(hour=plan["sun_hour"]["hour"], clock=plan["sun_hour"]["clock"],
                                     project_sun_share=(plan["sun_hour"].get("project_sun") or {}).get("sunlit_share"))
                tried.append((plan, entry))
            if sun_dir is None:
                aerial = plan
                break
            if sunlit(plan) and gap is not None and gap >= VIEW_APART_DEG - 1e-9:
                aerial = plan
                break
        if sun_dir is not None:
            if aerial is None:           # no corner gives a sunlit aerial apart from the eye-level views: the sunlit one
                # farthest from them, else the best-ranked one that is not into the sun
                lit = [p for p, _e in tried if sunlit(p)]
                if lit:
                    aerial = max(lit, key=lambda p: p["sun"]["apart_deg"])
                else:
                    aerial = next((p for p, _e in tried if usable(p) and p["sun"]["status"] != "into_sun"), None)
            for p, entry in tried:
                if p is aerial:
                    entry["outcome"] = "kept as ext_5"
                elif entry["status"] == "dropped":
                    pass
                elif entry["status"] != "sunlit":
                    entry["outcome"] = f"not used: {sun_outcome_text(entry['status'], p['sun'])}"
                elif entry["apart_deg"] < VIEW_APART_DEG - 1e-9:
                    entry["outcome"] = (f"not used: sunlit, but it looks only {entry['apart_deg']:g} degrees off an "
                                        f"eye-level view (at least {VIEW_APART_DEG:g})")
                else:
                    entry["outcome"] = "not used: sunlit, but a better-ranked corner gave the aerial"
                sun_log["candidates"].append(entry)
            if aerial is not None:
                gap = aerial["sun"]["apart_deg"]
                apart_text = (f"{gap:g} degrees from the nearest eye-level view" if gap >= VIEW_APART_DEG - 1e-9 else
                              f"the farthest sunlit aerial, only {gap:g} degrees from the nearest eye-level view (at least "
                              f"{VIEW_APART_DEG:g} wanted; no corner gives more)")
                aerial["sun"] = dict(aerial["sun"], decision=(
                    f"{sun_outcome_text('sunlit', aerial['sun'])}; {apart_text}" if aerial["sun"]["status"] == "sunlit" else
                    f"kept although {sun_outcome_text(aerial['sun']['status'], aerial['sun'])}: no corner gives a sunlit "
                    f"aerial"))
                if aerial["corner"] - 1 != best:
                    aerial["sun"]["replaces"] = {"corner": best + 1, "why": "the corner with the most openings gives a view "
                                                                            "that is shaded, into the sun or looks along "
                                                                            "an eye-level view"}
                    sun_log["replaced"]["ext_5"] = aerial["sun"]["replaces"]
                sun_log["kept"]["ext_5"] = aerial["sun"]["decision"]
        if aerial is None:
            aerial = tried[-1][0] if tried else aerial_plan(best)
            if sun_dir is not None and usable(aerial):
                aerial = dict(aerial, dropped=True, dropped_reason="every corner's aerial looks into the sun: " +
                              sun_outcome_text(aerial["sun"]["status"], aerial["sun"]))
        keep(aerial)

    for p in elevation_plans:
        keep(p)
    if frontal_plan is not None:
        keep(frontal_plan)
    # 11 Oct 2026 (real04): one view of every building on the plot (copies.site_view)
    sv = CP.site_view(model.outline, building, model.z_range, plot)
    if sv is not None:
        nxt = max([p["index"] for p in plans + dropped if isinstance(p.get("index"), int)] + [5]) + 1
        pos, target = list(sv["position"]), list(sv["target"])
        # Milestone 13 (D8): the camera never stands under the ground or below eye height; the pitch is kept (the
        # target rises with it), so the horizon stays where site_view put it; the ray check aims at the modelled
        # building (the target, the centre of all blocks, may lie on the ground between them)
        floor = _eye(model, pos[0], pos[1])
        if pos[2] < floor:
            lift = floor - pos[2]
            pos[2], target[2] = round(pos[2] + lift, 4), round(target[2] + lift, 4)
        check = view_check(model, pos, target, sv["lens_mm"], 0.0, (cx, cy, zmid))
        pitch = math.degrees(math.atan2(target[2] - pos[2], math.hypot(target[0] - pos[0], target[1] - pos[1])))
        keep({"name": f"ext_{nxt}", "kind": KIND, "view": "aerial", "room_id": None, "level_id": None, "index": nxt,
              "position": pos, "target": target, "lens_mm": sv["lens_mm"], "sensor_mm": SENSOR_MM,
              "resolution": list(RESOLUTION), "shift_x": 0.0, "shift_y": 0.0, "pitch_deg": round(pitch, 2),
              "horizon_frac": round(CP.horizon_fraction(-pitch, sv["lens_mm"]), 4),
              "placement": sv["reason"], "warning": None if check["ok"] else f"site view: {check['why']}",
              "visible_openings": visible_openings(model, building, levels, pos, target, sv["lens_mm"], 0.0),
              "visible_furniture": [], "score": check, "status": "assumed", "dropped_reason": None,
              "sides": [], "region_id": None, "variant": variant, "site_view": True, "aerial_allowed": True})
    if flat_cut(building):
        nxt = max([p["index"] for p in plans + dropped if isinstance(p.get("index"), int)] + [5]) + 1
        for k, (pos_cands, aim, ent) in enumerate(entrance_views(building, model)):
            side = S.side_of(ent["outward"], north, north_known)
            # fix round after P6b (module docstring): framed on its door, not on the whole building
            keep(_try_entrance(model, building, levels, f"ext_{nxt + k}", pos_cands, aim, ent["door_id"],
                               extra={"side": side, "sides": [side], "variant": variant, "entrance": ent["door_id"]}))
    if log is not None and sun_dir is not None:
        log.update({"rule": "looks round L2: the exterior view set is chosen with the sun",
                    "sun": {"azimuth_deg": round(float(sun["azimuth_deg"]), 3),
                            "elevation_deg": round(float(sun.get("elevation_deg") or 0.0), 3),
                            "direction": [round(float(c), 4) for c in sun_dir]},
                    "thresholds": {"min_offset_deg": SUN_MIN_OFFSET_DEG, "sunlit_min_share": SUNLIT_MIN_SHARE,
                                   "shaded_views_max": SHADED_VIEWS_MAX, "view_apart_deg": VIEW_APART_DEG,
                                   "corner_lens_mm": CORNER_LENS_MM, "hour_search": bool(dl is not None),
                                   "hour_search_max_hours": hs["max_hours"]},
                    "main_facade": {"axis": main["axis"], "source": main.get("source")},
                    "shaded_views": shaded_used, "elapsed_s": round(time.perf_counter() - started, 1),
                    **({"daylight": daylight_log(dl, plans, dropped, hs)} if dl is not None else {}),
                    "candidates_planned": len(cache) + len([c for c in sun_log["candidates"]
                                                            if str(c.get("candidate", "")).startswith("aerial")]),
                    **sun_log})
    remeasure_after_relax(model, plans, (cx, cy, zmid))
    return plans, dropped


def remeasure_after_relax(model: "ExteriorModel", plans: Sequence[dict], aim) -> list[dict]:
    """Review pass 1 (F10; looks round L8): the eye-level views kept before a later relax are measured again on the changed
    street (a house set back to its far side can come into another view's frame). Every kept view that carries a
    composition record gets ``composition.remeasured`` (share before and after, the composition and the blocked share on
    the street as it is now, the houses changed); a view that is no longer clean says so in its warning (it is never dropped
    here: the set is chosen, the change is logged). Returns the rows (empty when nothing was relaxed)."""
    changed = sorted({str(r["house"]) for rec in model.relax_log for r in rec["steps"]})
    if not changed:
        return []
    rows = []
    for p in plans:
        comp = p.get("composition")
        if p.get("dropped") or not isinstance(comp, dict) or not p.get("position") or p.get("target") is None:
            continue
        now = composition_check(model, p["position"], p["target"], p["lens_mm"], p.get("shift_y") or 0.0, aim)
        vc = view_check(model, p["position"], p["target"], p["lens_mm"], p.get("shift_y") or 0.0, aim)
        rec = {"share_before": comp.get("share"), "share_after": now["share"], "composition_ok": now["ok"],
               "blocked_after": vc["blocked"], "houses_changed": changed}
        comp["remeasured"] = rec
        bad = []
        if not now["ok"]:
            bad.append(f"the composition rule: {now['why']}")
        if vc["blocked"] > MAX_BLOCKED:
            bad.append(f"{vc['blocked']:.0%} of the building blocked")
        if bad:
            p["warning"] = "; ".join(w for w in (p.get("warning"), f"measured again after the neighbouring house(s) "
                                                  f"{', '.join(changed)} were changed for another view: {'; '.join(bad)}") if w)
        rows.append(dict(rec, view=p["name"]))
    return rows


def daylight_log(dl: dict, plans: Sequence[dict], dropped: Sequence[dict], hs: dict) -> dict:
    """The ``daylight`` block of the exterior-sun log (looks round L9; pure): the project's sun path (latitude, one turn, the frame),
    the number of views and hours measured, and per view of the set (``kept``) the hour, the sunlit share at that hour and the
    share under the project sun (the one-sun test before round L9); per slot lost for its light (``dropped``) the best hour
    tried and its share."""
    kept = {}
    for p in plans:
        h = p.get("sun_hour")
        if not h:
            continue
        ps = h.get("project_sun") or {}
        kept[p["name"]] = {"hour": h["hour"], "clock": h["clock"], "sunlit_share": h["sunlit_share"], "status": h["status"],
                           "behind_deg": h["behind_deg"], "feasible": h["feasible"], "hours_measured": h["searched"],
                           "project_sun_share": ps.get("sunlit_share"), "project_sun_status": ps.get("status")}
    lost = {d["name"]: d["best_hour_tried"] for d in dropped if d.get("best_hour_tried")}
    return {"rule": "looks round L9: the shade test is made with the hour search of round L7", "applied": True,
            "latitude_deg": dl["latitude_deg"], "north_turn_deg": float(dl["turn"] or 0.0),
            "frame_offset_deg": round(float(dl["offset"] if dl["offset"] is not None else (-dl["north"]) % 360.0), 3), "north_drawn": dl["drawn"],
            "views_searched": dl["searched"], "hours_measured": dl["measures"], "max_hours": hs["max_hours"],
            "turn_decided_on": dl.get("turn_views") or [], "kept": kept, "lost": lost}


def exterior_views_finding(plans: Sequence[dict], dropped: Sequence[dict], cfg: Optional[dict] = None) -> Optional[dict]:
    """The finding of a scene whose exterior views fell under ``exterior_views_min`` (pure; looks round L8, 15 Dec 2026: real13
    kept 4 of its 6 views and nothing said why): ``{"kind": "exterior_views_short", "views", "min", "dropped": [{name, view,
    why, places_tried}], "reason"}``, or None when the set holds the minimum (or the project has no exterior view at all: a
    project that is refused every view by ``plan_exterior`` has its own record). Every dropped view names its reason."""
    c = dict(COMPOSITION, **(cfg or {}))
    n = len([p for p in plans if not p.get("dropped")])
    if n >= int(c["exterior_views_min"]) or (n == 0 and not dropped):
        return None
    rows = [{"name": d.get("name"), "view": d.get("view"), "corner": d.get("corner"), "sides": d.get("sides"),
             "why": d.get("dropped_reason") or "no reason recorded", "places_tried": d.get("composition_places_tried"),
             "neighbour_tries": len(d.get("neighbour_tries") or []), "best_hour_tried": d.get("best_hour_tried")} for d in dropped]
    def hour_text(r):         # looks round L9: the best hour tried and its share, named for every slot the sun refused
        b = r.get("best_hour_tried")
        return (f" [best hour tried {b['clock']}, {b['sunlit_share']:.0%} sunlit]" if b and b.get("clock") not in (None, "")
                and f"at {b['clock']} solar time" not in r["why"] else "")

    named = "; ".join(f"{r['name']} ({r['view']}{', corner ' + str(r['corner']) if r['corner'] else ''}"
                      f"{', facing ' + '/'.join(map(str, r['sides'])) if r['sides'] else ''}): {r['why']}{hour_text(r)}"
                      for r in rows) or "no view was refused: the building gave fewer"
    return {"kind": "exterior_views_short", "views": n, "min": int(c["exterior_views_min"]), "dropped": rows,
            "reason": f"{n} exterior view(s), under the {int(c['exterior_views_min'])} a project gets: {named}"}


ENTRANCE_VIEWS_MAX = 3
ENTRANCE_VIEW_M = (8.0, 10.0, 12.0, 6.0)             # eye-level distances tried in front of an entrance
ENTRANCE_VIEW_APART_M = 3.0                           # entrances closer than this share one view


def flat_cut(building: dict) -> bool:
    """True for a building that ends with a ``flat_cut`` roof (Milestone 12: a single drawn ground floor)."""
    roof = building.get("roof")
    return isinstance(roof, dict) and roof.get("kind") == "flat_cut"


def entrance_views(building: dict, model: "ExteriorModel") -> list[tuple[list, tuple, dict]]:
    """Milestone 12 (pure): ``[(candidates, aim, entrance)]`` of the eye-level views framing the entrances of
    ``site.entrances`` (the main one first, at most ``ENTRANCE_VIEWS_MAX``): the camera 20 degrees off the door's
    axis at ``ENTRANCE_VIEW_M``, aimed at the door's middle 1.2 m above its threshold. Fix round after P6b (module
    docstring): ``_try_entrance`` frames them level on that aim (``entrance_frame``; the camera looks 20 degrees off
    the door's axis, straight at the door) and keeps a place only with its door and the sky in the frame."""
    recs = [r for r in ((building.get("site") or {}).get("entrances") or [])
            if isinstance(r, dict) and r.get("centre") and r.get("outward") and _eligible(r)     # S5, review 3
            and not (r.get("upper_floor") and r.get("onto"))]   # no upper balcony door
    recs.sort(key=lambda r: (not r.get("main"), r["door_id"]))
    out = []
    ang = math.radians(20.0)
    chosen: list = []
    for r in recs:
        face0 = r.get("face") or r["centre"]
        if len(out) >= ENTRANCE_VIEWS_MAX or any(G.distance(face0, f) < ENTRANCE_VIEW_APART_M for f in chosen):
            continue                                  # a door beside one already framed (a double entrance)
        chosen.append(face0)
        o = (float(r["outward"][0]), float(r["outward"][1]))
        u = (-o[1], o[0])
        d = (math.cos(ang) * o[0] + math.sin(ang) * u[0], math.cos(ang) * o[1] + math.sin(ang) * u[1])
        face = r.get("face") or r["centre"]
        aim = (float(face[0]), float(face[1]), float(r["threshold_z"]) + 1.2)
        cands = []
        for dist in ENTRANCE_VIEW_M:
            p = (float(face[0]) + d[0] * dist, float(face[1]) + d[1] * dist)
            cands.append(((p[0], p[1], _eye(model, *p)), f"{dist:.1f} m in front of the entrance {r['door_id']}"))
        out.append((cands, aim, r))
    return out


def _corner_axes(corner, rect) -> list[tuple[float, float]]:
    """The two outward facade directions that meet at a rectangle corner."""
    (cx, cy), u, v = rect["center"], rect["u"], rect["v"]
    su = 1.0 if (corner[0] - cx) * u[0] + (corner[1] - cy) * u[1] > 0 else -1.0
    sv = 1.0 if (corner[0] - cx) * v[0] + (corner[1] - cy) * v[1] > 0 else -1.0
    return [(u[0] * su, u[1] * su), (v[0] * sv, v[1] * sv)]


# --------------------------------------------------------------------------
# Blender
# --------------------------------------------------------------------------

def camera_pose(plan: dict) -> tuple[str, list[float]]:
    """How an exterior camera is turned (pure; Milestone 13 K8): ``("target", [x, y, z])`` when the plan has a
    target (the searched cameras, the agent's fixed cameras, the M11 records), else ``("rotation", [rx, ry, rz])``
    in radians from a replayed record's ``rotation_euler_deg`` (``cameras.replay_cameras`` keeps a record that has
    a rotation but no target). A plan with neither looks level along +Y (the replay drops such a record before)."""
    target = plan.get("target")
    if isinstance(target, (list, tuple)) and len(target) == 3:
        return "target", [float(v) for v in target]
    rot = plan.get("rotation_euler_deg")
    if isinstance(rot, (list, tuple)) and len(rot) == 3:
        return "rotation", [math.radians(float(v)) for v in rot]
    return "rotation", [math.pi / 2.0, 0.0, 0.0]


def camera_clip(plan: dict) -> tuple[float, float]:
    """``(clip_start, clip_end)`` of an exterior camera (pure): the plan's own values when it carries them (a
    replayed record), else 0.1 m and ``CLIP_END`` (the flat ground runs to ``site.HORIZON_M``, so a replayed
    record without clip values, as the M11 manifests, keeps the far horizon)."""
    start = plan.get("clip_start")
    end = plan.get("clip_end")
    start = float(start) if isinstance(start, (int, float)) and not isinstance(start, bool) and start > 0 else 0.1
    end = float(end) if isinstance(end, (int, float)) and not isinstance(end, bool) and end > start else CLIP_END
    return start, end


def create_cameras(plans: Sequence[dict], collection, manifest_objects: list) -> list:
    """One camera object per exterior plan (kind ``camera``, ``wenart_camera_kind`` = ``exterior``; no room,
    no level): lens, sensor, the vertical lens shift, the clip range of ``camera_clip`` (``CLIP_END`` unless the
    plan is a replayed record with its own values) and the pose of ``camera_pose`` (the target, else a replayed
    record's rotation; Milestone 13 K8)."""
    import bpy
    from mathutils import Vector

    from wenart.blender import common

    created = []
    for plan in plans:
        cam = bpy.data.cameras.new(plan["name"])
        cam.lens = plan["lens_mm"]
        cam.sensor_width = plan["sensor_mm"]
        cam.sensor_fit = "HORIZONTAL"
        cam.shift_x = float(plan.get("shift_x") or 0.0)
        cam.shift_y = float(plan.get("shift_y") or 0.0)
        cam.clip_start, cam.clip_end = camera_clip(plan)
        ob = bpy.data.objects.new(plan["name"], cam)
        ob.location = Vector(plan["position"])
        mode, pose = camera_pose(plan)
        if mode == "target":
            direction = Vector(pose) - Vector(plan["position"])
            ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        else:                                   # a replayed record without a target: its recorded rotation
            ob.rotation_euler = tuple(pose)
        collection.objects.link(ob)
        common.set_props(ob, wenart_id=plan["name"], kind="camera", status="assumed")
        ob["wenart_camera_kind"] = KIND
        ob["wenart_view"] = plan["view"]
        manifest_objects.append({
            "name": plan["name"], "wenart_id": plan["name"], "kind": "camera", "status": "assumed",
            "level_id": None, "element_id": None, "evidence": [], "material": None, "textured": False,
            "pass_index": None, "assumed": {"view": plan["view"], "placement": plan["placement"]},
            "camera_kind": KIND, "sides": list(plan.get("sides") or []), "region_id": plan.get("region_id"),
        })
        created.append(ob)
    return created
