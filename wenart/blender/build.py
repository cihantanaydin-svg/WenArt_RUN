"""Build the Blender scene from a building JSON (run inside Blender).

    blender -b --python wenart/blender/build.py -- --building outputs/<p>/building.json \
        --style outputs/<p>/style.json --assets assets --out outputs/<p>/scene \
        [--level L0] [--no-textures] [--preview-samples 16] [--proxies] [--camera-policy m5|search]

Writes into ``--out``: ``scene.blend``, ``scene.glb``, ``scene_manifest.json``
(every object with its wenart id, kind, status, the element evidence copied
from the JSON, material, textured/flat, assumed defaults; furniture pieces
with ``asset``, ``fit_scale``, ``method``, ``bbox_m`` and ``decor``; cameras
with the ids in their frustum; the pass-index table; door ray checks) and one
top-down orthographic PNG per level at 100 px/m (``level_<id>_top.png``).

Furniture (docs/milestone4.md §2): fitted library glTF assets from
``--assets`` on the drawn footprints, the parametric mesh when a piece has
no usable asset (``method: parametric (fallback: <reason>)``), the Milestone
3 proxy box for ``unknown`` pieces and for every piece with ``--proxies``;
decor items (``building.decor``) on their host pieces.

Nothing is added, moved or removed relative to the JSON: walls, openings,
rooms, furniture and decor come from the building file one to one; cameras
and lights are the only objects that are not elements and they carry
``wenart_status = assumed``.

Milestone 5 additions (docs/milestone5.md §2.7):

- ``build_fingerprint``: sha256 over the building file, the style file, the
  asset-manifest entries this build uses (without fetch times), the code
  that shapes the scene (``wenart/blender/*.py``, ``wenart/style/vocabulary.py``,
  ``wenart/geometry.py``, ``wenart/furniture/catalog.json``) and the build
  arguments. It is pure Python (no bpy) so ``cli build --reuse`` can check it
  without starting Blender, and it is written to the manifest.
- the scene property ``wenart_mood`` (the style's light mood; render.py
  picks the white-balance residual from it);
- ``preview_maps``: per level the top-down PNG with the area it covers
  (pixel ``u = (x - x0) / m``, ``v = (y1 - y) / m``);
- ``room_ids`` on every door, window and plain-opening entry (the rooms
  whose polygon edge carries the opening) and ``box3d`` (``{center, size,
  rotation_deg}``, the world box of the mesh as built) on every furniture,
  proxy and decor entry;
- one light portal per window (lighting.py) and camera-only window glass
  (materials.py).

Milestone 6 (docs/milestone6.md §4.2, §5):

- ``--camera-policy m5|search`` (default ``m5``, the Milestone 3-5 rules;
  ``search`` is the ray-cast camera search of ``cameras.plan_cameras``),
  part of the fingerprint and recorded as ``camera_policy``;
- the building and the style file enter the fingerprint as
  ``wenart.canonical.canonical_sha256`` (no volatile keys such as
  ``created_utc``), so a re-run pipeline that only changed a time stamp
  never rebuilds the scene; the furniture texture ids
  (``vocabulary.furniture_textures``) are referenced assets;
- the look package of §5: wall faces split at room corners, procedural wet
  tiles, soft bedding, veneer, bevel, door handles, skirting (shell.py),
  dim-room lights at the pole of inaccessibility (lighting.py); every new
  design-detail object or light has an ``assumed`` entry with ``parent``,
  ``kind`` and ``reason``.

Milestone 7 (docs/milestone7.md §6.4):

- stairs are fixed equipment: ``shell.plan_stairs`` / ``shell.build_stairs``
  build them (steps from the drawn lines, landing, rails, the ceiling
  opening and its capped shaft) and furniture.py never sees them
  (``furniture_building``); they count as parametric pieces in the
  ``furniture`` summary and are listed under ``stairs``;
- pieces with ``build: false`` are not built (furniture.py and
  ``build_stairs``); the summary lists them under ``not_built``;
- the building's ``site`` (plot walls, exterior areas, site decor) is never
  built; the manifest's ``site`` records what was left out
  (``site_summary``);
- virtual separators and doorless openings: see shell.py;
- §6.2: the rooms the camera policy gives no view (``search``: empty rooms
  below 2.5 m2, ``cameras.rooms_without_view``) are listed in the
  manifest's ``rooms_without_view`` with the reason and in ``warnings``;
- ``load_style`` never fills the profile's ``family`` from the default (only
  refit's library style filter reads it).

Milestone 8 (docs/milestone8.md §5): ``--lens-mm L`` (the brief's
``render.lens_mm``, 14-35; the orchestrator passes it when the brief sets a
number) gives every searched camera that lens; without it each room gets
``cameras.room_lens`` (18 mm, 16 mm in rooms narrower than 2.2 m). Part of
the fingerprint and recorded as ``lens_mm`` (null = the automatic rule);
every camera plan carries its own ``lens_mm`` and ``lens_rule``. The ``m5``
policy refuses it (its cameras keep the M5 24 mm lens).

Milestone 10 (docs/milestone10.md §1.6, §3.2, §3.3): the whole building.

- ``--variant <id>`` (default ``base``, part of the fingerprint): only the
  variant's levels are built (``views.variant_building``: an alternative
  level replaces its base level; slabs, roof and facade faces follow);
  cameras only for the rooms ``views.views_for`` renders (the base: every
  room but a second twin with ``render.twin_rooms: one``; an alternative:
  its ``rooms_changed``), the others listed in ``rooms_without_view`` with
  the reason; the manifest's ``variant`` holds ``rooms_changed`` /
  ``exterior_changed`` (the building's, else computed) and ``variants`` the
  same for every variant. ``--out`` stays explicit (the scheduler picks
  ``outputs/<p>/variants/<id>/scene`` for an alternative, §1.6b row 9).
- ``--brief <file>`` (a ``wenart.brief.load_brief`` result as JSON, or a
  values dict; ``cli build --brief`` writes it from ``brief.yaml``): the
  brief keys the build reads (``views.BUILD_BRIEF_KEYS``: ``site``,
  ``slab_thickness``, ``exterior``, ``render.exterior_views``,
  ``render.twin_rooms``); without it the building's stored brief and
  ``views.BRIEF_DEFAULTS`` (assumed). Their values (``brief_args``) are part
  of the fingerprint, and ``FINGERPRINT_CODE`` covers the build's import
  closure (tests/test_blender_build.py checks it).
- A building with ``slabs``, ``roof`` or ``variants`` (``is_whole_building``)
  is built whole: slab objects (``shell.slab_plan`` / ``build_slabs``:
  outline minus the stair openings, the brief's ``slab_thickness`` where
  none is given, assumed), walls running to the next floor, the floors above
  a stair cut so the stair arrives (no capped shaft), the roof
  (``roof.roof_model`` / ``build_roof``: the drawn planes, else
  ``roof.planes_for``; ``roof: null`` = ``roof.flat_roof``, assumed;
  terraces cut out, their walls ending at the parapet, ``roof.parapet_cuts``;
  29 Oct 2026: its chimneys, ``chimney.plan`` / ``build_chimneys``: the drawn
  fireplaces and flues first, else the style family's inferred one),
  the walls under it cut by its underside (knee walls, gable ends) and the
  ceilings there sloped, the outside looks (``exterior.resolve_looks``:
  documents > brief ``exterior:`` words > style > ``style.exterior_fallback``;
  the manifest's ``exterior_looks``), the drawn facade parts on the walls of
  their side (``facade_faces``), sills and balcony railings
  (``shell.build_outside_details``), the site (``site.site_plan`` /
  ``build_site``, brief ``site: full`` / ``ground``; the basement-door
  terrain and the light wells in the manifest's ``site``), the sun turned by
  the building's north and the exterior cameras ``ext_<n>``
  (``exterior.plan_exterior``; kind ``exterior`` in the manifest's camera
  list, the dropped ones in ``cameras_dropped`` with their
  ``dropped_reason``) when ``views_for`` says so. Every camera record has
  ``kind``, ``variant``, ``view``, ``sides``, ``region_id`` and
  ``dropped_reason`` (§1.6b row 11). Every value no drawing gives is in
  ``assumed``. The top-down previews hide the roof, the site and the
  exterior cameras. Other buildings keep the M3-M9 scene.

29 Oct 2026 (lesson UL112, user: "Also includes some power sockets and light on offs"): every level's light switches
beside the room doors and power sockets where they are used (``wall_plates.plan_level`` / ``build_wall_plates``: one
mesh object ``wall_plates_<level>`` per level, every plate inferred with its reason in ``assumed``; the manifest's
``wall_plates`` has the counts per room and what found no place).

Milestone 13 (docs/milestone13.md §13.2 build.py, K8 camera replay; the camera policy itself stays, D8):

- ``--cameras-from <scene_manifest.json>`` recreates the cameras of that manifest (``cameras.replay_cameras``:
  name, room, level, position, target or rotation, lens, sensor, shift, clip) with ``source: "replayed"`` in the
  scene manifest's ``cameras``; the search runs only for the rooms (and the exterior set) that have no camera in
  the file. ``--cameras-extra`` runs the search for every room as well and adds those cameras with the suffix
  ``_s`` (``cam_<room>_<n>_s``, ``ext_<n>_s``), so a build carries the baseline views and the searched set
  together. The environment variable ``WENART_CAMERAS_FROM`` (the orchestrated run; ``{name}`` = the project id,
  e.g. ``results/renders/{name}/scene_manifest.json``) stands in for the flag, ``WENART_CAMERAS_EXTRA=1`` for
  ``--cameras-extra``. A file without camera records (real04's run committed none) falls back to the search with
  a log line and the manifest's ``cameras_from.reason``. The file's content (sha256) and the extra flag are part
  of the build fingerprint, so a changed camera file rebuilds the scene.
- The scene manifest's ``lighting`` block carries the light variant and the levers (``lighting.build_lighting``);
  the material library gets the style and the levers for the shell material table (``materials.MaterialLibrary``).

Fix round part 2 (17 Oct 2026; the lead's decision on the review of part 1: the CLAUDE.md rule "the sky, the sun and
the horizon are always in the image" wins over the frozen Milestone 11 view): a replayed exterior record of view
``aerial`` (not the site view) whose horizon lies at or above the top of its frame (``copies.horizon_fraction`` >= 1;
real02's M11 ext_5: 30 degrees down at 28.54 mm, the horizon at 1.31 of the frame height, no sky) is re-pitched
about its target at the same distance (``repitch_replayed_aerials``): the pitch of the planner's aerial,
``copies.pitch_for_horizon(exterior.AERIAL_HORIZON_FRAC, min(lens, exterior.AERIAL_LENS_MM),
exterior.AERIAL_PITCH_DEG)``, and its lens at most ``AERIAL_LENS_MM``. The camera record says ``replay: {"status":
"repitched", ...}`` with the old and new pitch, lens, horizon and position and the reason, the build log has a
warning line and ``cameras_from.repitched`` names the cameras.

Fix round after P4a (17 Oct 2026; pod P4a, real02 with the M11 cameras replayed): the agent's camera entries are
applied after the replayed and the planned cameras are merged (``merge_agent_cameras``), inside and outside. P4a
applied its three ``set ext_6`` to the empty planned exterior set (the replayed set stands in for it), so ``ext_6``
was added a second time; Blender named the object ``ext_6.001``, the agent's move never reached the view it judged,
and two GPU tests failed on the unknown name. Now a ``set`` on a replayed name replaces that record: the camera has
``policy: agent`` and ``source: searched`` (the frozen ``CAMERA_SOURCES``) and keeps the replaced record in
``replaced_replayed``; ``cameras_from`` lists ``agent`` and ``agent_replaced``; a ``remove`` of a replayed camera is
listed in ``cameras_from.dropped`` with the agent's reason. An agent exterior camera keeps the view it took over
only while its pose still is that view (``agent_exterior_view``: P4a's corner pose was recorded as the frontal view
of the back facade, which hid X6's "no frontal view of the entrance"); else its view is ``agent`` with the side of
its nearest axis, and the build log says so. Never two cameras with one name: a clash is renamed ``<name>_dup<k>``
with a log line (``dedupe_camera_names``), and the build stops when Blender renames a camera object
(``check_camera_objects``). Each exterior camera object carries ``wenart_camera_source``, as the interior ones.

Fix round after P4b (17 Oct 2026): an agent exterior camera whose view is not aerial / site after
``agent_exterior_view`` loses the ``aerial_allowed`` and ``site_view`` flags it copied from the camera it replaced,
and its ``horizon_frac`` is measured from its own pose (``plan_horizon_fraction``; review of the P4a fix round: an
eye-level pose kept "the aerial view the policy allows, not a finding" for the vision critic). A flat_cut roof's slab
edge and parapet (roof slot 2) take the facade look, not the roof covering (``roof_slot_looks``; P4b's real03 parapet
read as a tiled mansard on a flat roof). The lead's decisions of 17 Oct 2026 recorded here: replayed cameras (set 1)
are frozen and the frontal view X6 asks for is never turned into a non-frontal pose by the agent (both are rules of
the agent's camera tool, wenart/agent/tools.py; the build's view check stays the record of what a pose is).
Integration of the fix round after P4b: an agent pose on an ``entrance`` view keeps ``entrance`` while it still
frames its door (``exterior_checks.entrance_view_problem``: at most 14 m from the door face, within 30 degrees
of its axis, the door in the frame; ``site.entrances``), else it becomes ``agent`` with ``view_was`` (``agent_exterior_view``; the
door id is kept through ``overrides.CAMERA_KEEP_KEYS``). The sun from the main facade (no north arrow) also applies
when the agent's sun override gives no ``azimuth_deg`` (``facade_sun_applies``: an elevation-only override skipped it
and the style's 210 degrees lit real02's back).

Fix round after P6b (23 Oct 2026; pod P6b, real03 with the M11 cameras replayed; docs/milestone13.md §7 "a frozen
camera that ends up inside a newly built piece is moved by the free-floor rule and marked"): every build moves the
replayed interior cameras of a level that a piece of this build blocks or contains (``replayed_moves``,
``camsearch.move_blocked_replayed``, on ``camera_building``) before the search and ``merge_agent_cameras``: same yaw,
pitch, height, lens, shift and name, ``source: replayed`` (frozen for the agent), ``replay: {"status": "moved", ...}``,
a warning line and ``cameras_from.moved``. P6b's yasama_2_2, 3_2, 5_2 and 6_1 stood inside or against the 2.02 m
fridges the reading typed at the end of the kitchen runs; they move 0.66-0.88 m.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path


def _repo_root() -> Path:
    env = os.environ.get("WENART_REPO_ROOT")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2]


sys.path.insert(0, str(_repo_root()))

from wenart.drawn import keep_drawn  # noqa: E402  (after the path: Blender runs this file as a script)

PREVIEW_PX_PER_M = 100
PREVIEW_MARGIN_M = 0.5
DEFAULT_PREVIEW_SAMPLES = 16

REPO_ROOT = _repo_root()
# Files whose content shapes scene.blend besides the inputs (docs/milestone5.md §2.7): the build script's import
# closure (tests/test_blender_build.py checks every wenart module it may import is covered) and the data files it
# reads. Milestone 10: the variants and views (views.py), the brief loader and its defaults (the values enter the
# fingerprint through brief_args too), the style package (vocabulary + track C's finishes and colours).
FINGERPRINT_CODE = ("wenart/blender/*.py", "wenart/style/*.py", "wenart/geometry.py", "wenart/canonical.py",
                    "wenart/furniture/catalog.json", "wenart/__init__.py", "wenart/views.py", "wenart/brief.py",
                    "wenart/defaults.yaml",
                    # Milestone 12 (track L): the terrain surface of site.ground (wenart.levels.terrain); track S: the
                    # catalogue rule and the size table the furniture build imports (lead note of 10 Oct 2026)
                    "wenart/levels/__init__.py", "wenart/levels/terrain.py", "wenart/furniture/__init__.py",
                    "wenart/furniture/catalog.py", "wenart/furniture/sizes.py", "wenart/recognition/size_table.yaml",
                    # 27 Oct 2026: the architect's cover_space plans a light roof with the outdoor spaces' rules
                    "wenart/levels/outdoor.py", "wenart/building.py", "wenart/textfold.py", "wenart/units.py", "wenart/furniture/fixture_seat.py",
                    # 30 Oct 2026 (UL209, UL214): columns joined through a slab, slender round steel posts
                    "wenart/levels/columns.py",
                    # 7 Dec 2026 (round D1): keep_drawn records the drawn values the build's edits change
                    "wenart/drawn.py",
                    # 7 Dec 2026 (round P2): the record contracts (stair_access checks its rows, building.save the building)
                    "wenart/schema/contracts.py",
                    # 27 Oct 2026: the stairs' walk check (stair_access.walk_graph) reads the fixed equipment types
                    "wenart/furniture/schemas.py", "wenart/furniture/placer.py", "wenart/furniture/doorway.py",   # 2 Nov 2026: F2's doorway measure
                    "wenart/synthetic/__init__.py", "wenart/synthetic/blocks.py",
                    # 28 Oct 2026: catalog.usable reads the model rules (model_title -> the audit's title words, whose
                    # package init imports the asset fetchers: standard library only, fine inside Blender)
                    "wenart/furniture/model_title.py", "wenart/assets/__init__.py", "wenart/assets/ambientcg.py",
                    # 31 Oct 2026 (UL217): catalog.usable reads the user's ranks
                    "wenart/furniture/user_ranks.py",
                    # 31 Oct 2026: feature_walls reads the schemes' panel features; the build the small items' picks
                    "wenart/furniture/room_schemes.py", "wenart/furniture/small_items.py",
                    "wenart/furniture/photo_cards.py", "results/library/photo_cards.json",   # UL237: the photo cards
                    "wenart/assets/fetch.py", "wenart/assets/polyhaven.py", "wenart/assets/web.py",
                    "wenart/assets/audit/__init__.py", "wenart/assets/audit/keywords.py",
                    # 28 Oct 2026: the site grading's garden flights and ramps follow the levels' step rules
                    "wenart/levels/rules.py",
                    # 29 Oct 2026: the architect's F4 / H2 and the model review's M19 / M22 read the fixtures' fronts,
                    # backs and basin walls (pure)
                    "wenart/furniture/fixture_use.py",
                    # 30 Oct 2026 (UL131, UL140): the soft seats' fabric slots read the material-name rules
                    "wenart/assets/material_names.py",
                    # 4 Nov 2026 (UL305, UL316): the shell's and the looks' common areas (shared hall, fire stair)
                    "wenart/common_areas.py",
                    # 26 Nov 2026 (audit rules R03 e, R05): the door checks before the build, a column's layer role
                    "wenart/ingest/__init__.py", "wenart/ingest/door_validity.py", "wenart/ingest/generic/__init__.py",
                    "wenart/ingest/generic/layer_names.py")
# Asset-manifest keys that change on every fetch without changing the asset.
FINGERPRINT_VOLATILE_KEYS = ("fetched_utc",)
STYLE_ASSET_SLOTS = ("floor", "walls", "ceiling", "wet_floor", "wet_walls", "trim", "door", "window_frame",
                     "textiles")
# docs/milestone6.md §4.2 (the same names as cameras.CAMERA_POLICIES; repeated here so
# the fingerprint helpers need no camera code).
CAMERA_POLICIES = ("m5", "search")
DEFAULT_CAMERA_POLICY = "m5"


def search_seconds(camera_plans: list[dict], policy: str) -> float | None:
    """The scene manifest's ``search_seconds``: the camera search wall time summed over the
    levels (§4.1 budget), None for the ``m5`` policy (no search)."""
    if policy != "search":
        return None
    from wenart.blender import camsearch  # numpy only; also runs inside Blender's Python
    return round(sum(camsearch.level_search_seconds(camera_plans).values()), 3)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="build.py")
    parser.add_argument("--building", required=True)
    parser.add_argument("--style")
    parser.add_argument("--assets")
    parser.add_argument("--out", required=True)
    parser.add_argument("--level", help="build only this level id")
    parser.add_argument("--no-textures", action="store_true", help="flat colours only")
    parser.add_argument("--preview-samples", type=int, default=DEFAULT_PREVIEW_SAMPLES)
    parser.add_argument("--no-preview", action="store_true")
    parser.add_argument("--no-glb", action="store_true")
    parser.add_argument("--proxies", action="store_true",
                        help="Milestone 3 proxy boxes for every furniture piece instead of assets")
    parser.add_argument("--camera-policy", default=DEFAULT_CAMERA_POLICY, choices=CAMERA_POLICIES,
                        help="m5 = the fixed camera rules of Milestones 3-5 (default); search = ray-cast search")
    parser.add_argument("--lens-mm", type=float, default=None,
                        help="lens of every searched camera (the brief's render.lens_mm, 14-35 mm); default: 18 mm, "
                             "16 mm in rooms narrower than 2.2 m")
    parser.add_argument("--variant", default="base",
                        help="the building variant to build (Milestone 10; base = the M9 scene)")
    parser.add_argument("--brief", default=None,
                        help="JSON of the project brief (a wenart.brief.load_brief result or a values dict; "
                             "Milestone 10); default: the building's stored brief and the defaults")
    parser.add_argument("--markers", action="store_true",
                        help="debug: draw the unverified stripes (Milestone 11 D3: the brief's markers_in_final, "
                             "default false = no stripes in any render)")
    parser.add_argument("--cameras-from", default=None,
                        help="Milestone 13: a scene_manifest.json whose cameras are recreated (source: replayed); the "
                             "search runs only for rooms without a camera in it (env WENART_CAMERAS_FROM)")
    parser.add_argument("--cameras-extra", action="store_true",
                        help="Milestone 13: with --cameras-from also run the search for every room and add those "
                             "cameras with the suffix _s (env WENART_CAMERAS_EXTRA=1)")
    args = parser.parse_args(argv)
    # 7 Dec 2026 (round P1, the CPU pre-flight): ``WENART_BUILD_NO_PREVIEW=1`` leaves the build's own top-down previews
    # out (a building of 14 levels took 5 min a preview on a CPU; on a pod they are GPU work)
    if str(os.environ.get("WENART_BUILD_NO_PREVIEW") or "").strip().lower() in ("1", "true", "yes", "on"):
        args.no_preview = True
    return args


# --------------------------------------------------------------------------
# Milestone 13: the camera file of --cameras-from (pure)
# --------------------------------------------------------------------------

CAMERAS_FROM_ENV = "WENART_CAMERAS_FROM"
CAMERAS_EXTRA_ENV = "WENART_CAMERAS_EXTRA"
EXTRA_CAMERA_SUFFIX = "_s"
_ENV = object()                      # "resolve from the environment" (fingerprint_args, build.main)


def cameras_from_spec(value, project_id: str | None = None, env=None) -> str | None:
    """The camera file of a build (pure): ``value`` (the flag), else ``env[CAMERAS_FROM_ENV]`` (``os.environ``
    when None); ``{name}`` in it is the project id. None without either, or for an empty value."""
    text = value if value not in (None, "") else (os.environ if env is None else env).get(CAMERAS_FROM_ENV)
    if text in (None, ""):
        return None
    text = str(text)
    if "{name}" in text:
        if not project_id:
            return text
        text = text.replace("{name}", str(project_id))
    return text


BARE_ENV = "WENART_BARE_BUILD"       # 3 Nov 2026: the structure profile builds the bare building (scripts/jobs/full.sh)
BARE_DECOR_KEYS = ("decor", "bath_details", "dressing", "salon_details", "bedding", "seat_cushions", "wall_items")


def bare_build_flag(env=None) -> bool:
    """3 Nov 2026 (user, real04 structure run: "why there are furnitures inside in the last pod run?"): whether this
    build is the bare building of a structure check (``env[BARE_ENV]`` in ``1 / true / yes / on``)."""
    text = str((os.environ if env is None else env).get(BARE_ENV) or "").strip().lower()
    return text in ("1", "true", "yes", "on")


def bare_building(building: dict) -> tuple[dict, int, int]:
    """``(building, left out, kept)`` (pure): the building of a structure check: the fixed equipment drawn in the
    documents (``fixture_use.FIXED_TYPES``: stairs, kitchen runs and appliances, sanitary ware; CLAUDE.md treats it
    like walls) stays; every other piece (drawn movable furniture, the AI's added pieces) and the decor go. The drawn
    pieces stay in the building JSON for the full run; only this build leaves them out."""
    from wenart.furniture.fixture_use import bare_keeps

    keep, out = [], 0
    for f in building.get("furniture") or []:
        if bare_keeps(f):
            keep.append(f)
        else:
            out += 1
    bare = dict(building, furniture=keep)
    for k in BARE_DECOR_KEYS:
        if k in bare:
            bare[k] = type(bare[k])() if isinstance(bare[k], (list, dict)) else None
    return bare, out, len(keep)


def cameras_extra_flag(value=None, env=None) -> bool:
    """``--cameras-extra`` (pure): the flag, else ``env[CAMERAS_EXTRA_ENV]`` in ``1 / true / yes / on``."""
    if value:
        return True
    text = str((os.environ if env is None else env).get(CAMERAS_EXTRA_ENV) or "").strip().lower()
    return text in ("1", "true", "yes", "on")


def camera_file_record(path: str | None) -> dict | None:
    """What the fingerprint and the manifest keep of the camera file (pure): ``{"path", "sha256", "cameras",
    "build_fingerprint"}``; ``{"path", "missing": True}`` when it does not exist or is not JSON; None without a
    path. ``cameras`` counts the records ``cameras.replay_cameras`` would take."""
    if not path:
        return None
    p = Path(path)
    if not p.is_file():
        return {"path": str(path), "missing": True}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return {"path": str(path), "missing": True, "reason": "not a JSON file"}
    from wenart.blender.cameras import replay_cameras
    replay = replay_cameras(data if isinstance(data, dict) else {})
    return {"path": str(path), "sha256": _sha256_file(p), "cameras": len(replay["plans"]),
            "build_fingerprint": replay["fingerprint"], "camera_policy": replay["policy"]}


def _project_id_of(building_path: str) -> str | None:
    try:
        data = json.loads(Path(building_path).read_text(encoding="utf-8"))
        return str((data.get("project") or {}).get("id") or "") or None
    except (OSError, ValueError, AttributeError):
        return None


# --------------------------------------------------------------------------
# Build fingerprint (pure Python: cli.py checks it without Blender)
# --------------------------------------------------------------------------

def fingerprint_args(building: str, style: str | None = None, assets: str | None = None, level: str | None = None,
                     no_textures: bool = False, preview_samples: int | None = None, no_preview: bool = False,
                     no_glb: bool = False, proxies: bool = False, camera_policy: str = DEFAULT_CAMERA_POLICY,
                     lens_mm: float | None = None, variant: str = "base", brief: dict | None = None,
                     cameras_from=_ENV, cameras_extra=_ENV) -> dict:
    """The build arguments that enter the fingerprint, in one canonical form
    (``--out`` is left out: where the scene is written does not change it).
    ``lens_mm`` None = the automatic lens rule (Milestone 8); ``variant``
    (Milestone 10) the building variant; ``brief`` the brief values the
    build uses (``brief_args``; the file path is not part of it).

    Milestone 13: ``cameras_from`` (the camera file of ``--cameras-from``; left out = the environment's
    ``WENART_CAMERAS_FROM``, ``{name}`` = the building's project id) enters as ``camera_file_record`` (its sha256,
    so a changed file rebuilds), ``cameras_extra`` as a flag; the light variant (``WENART_LIGHT_VARIANT``) enters
    too, so an A/B build of another variant never reuses this one."""
    path = cameras_from_spec(None if cameras_from is _ENV else cameras_from,
                             _project_id_of(building) if cameras_from is _ENV or "{name}" in str(cameras_from or "")
                             else None, env=None if cameras_from is _ENV else {})
    extra = cameras_extra_flag(None if cameras_extra is _ENV else cameras_extra,
                               env=None if cameras_extra is _ENV else {})
    record = camera_file_record(path)
    if record is not None and record.get("missing"):
        record = {"path": record["path"], "missing": True}
    try:
        from wenart.blender.lighting import light_levers
        variant_name = light_levers()["variant"]
    except Exception:  # noqa: BLE001 - the fingerprint must not die over the lever table
        variant_name = None
    return {"building": str(building), "style": str(style) if style else None,
            "assets": str(assets) if assets else None, "level": level, "no_textures": bool(no_textures),
            "preview_samples": DEFAULT_PREVIEW_SAMPLES if preview_samples is None else int(preview_samples),
            "no_preview": bool(no_preview), "no_glb": bool(no_glb), "proxies": bool(proxies),
            "camera_policy": str(camera_policy or DEFAULT_CAMERA_POLICY),
            "lens_mm": None if lens_mm is None else float(lens_mm), "variant": str(variant or "base"),
            "brief": brief or {},
            "cameras_from": None if record is None else {k: record[k] for k in ("path", "sha256", "missing") if k in record},
            "cameras_extra": bool(extra) if record is not None else False,
            "light_variant": variant_name, "bare": bare_build_flag()}


def load_brief_file(path: str | None) -> dict | None:
    """The ``--brief`` JSON (a ``load_brief`` result or a values dict), None without one."""
    if not path:
        return None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"--brief {path}: not a JSON object")
    return data


def brief_args(building: dict, brief: dict | None = None) -> dict:
    """``{key: {"value", "assumed"}}`` of the brief keys the build reads (``views.BUILD_BRIEF_KEYS``; pure):
    from ``brief`` (``load_brief_file``), else the building's stored brief, else ``views.BRIEF_DEFAULTS``. The
    fingerprint holds them, so a changed brief rebuilds the scene."""
    from wenart import views as V

    out = {}
    for key in V.BUILD_BRIEF_KEYS:
        value, assumed = V.brief_value(building, brief, key)
        out[key] = {"value": value, "assumed": bool(assumed)}
    # Milestone 11 (docs/milestone11.md §17): the keys of decisions D3, D5 and D6 (wenart/views.py is another
    # track's file, so their defaults live here: M11_BRIEF_DEFAULTS, kept equal to wenart/defaults.yaml by
    # tests/test_m11_exterior.py).
    for key, default in M11_BRIEF_DEFAULTS.items():
        value, assumed = V.brief_value(building, brief, key)
        if value is None:
            value, assumed = default, True
        if key == "site_options.front_court" and isinstance(value, bool):
            value = "yes" if value else "no"                 # YAML reads a bare yes / no as a boolean
        if value not in M11_BRIEF_CHOICES.get(key, (value,)):
            value, assumed = default, True
        out[key] = {"value": value, "assumed": bool(assumed)}
    # 25 Oct 2026: the user's answers to the architect's questions (the brief's ``architect_answers``, else the
    # project's ``architect_answers.json``): in the fingerprint, so a new answer rebuilds the scene
    from wenart.blender import architect_actions as AA
    given = (brief or {}).get("architect_answers") if isinstance(brief, dict) else None
    out["architect_answers"] = {"value": given if isinstance(given, dict) else AA.project_answers(building),
                                "assumed": False}
    return out


# Milestone 11 (docs/milestone11.md §17, decisions D3, D5, D6): the brief keys and their defaults (wenart/defaults.yaml).
M11_BRIEF_DEFAULTS = {"markers_in_final": False, "roof_terraces": "auto", "site_options.front_court": "auto",
                      "roof_default": "auto"}         # roof_default: round S8 (14 Dec 2026)
M11_BRIEF_CHOICES = {"markers_in_final": (True, False), "roof_terraces": ("auto", "cut", "closed"),
                     "site_options.front_court": ("auto", "yes", "no"), "roof_default": ("auto", "flat", "pitched")}


def _sha256_file(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _style_for_fingerprint(style_path: str | None) -> dict:
    """The style a build would use (the file, else the default profile), quietly."""
    if style_path and Path(style_path).is_file():
        style = json.loads(Path(style_path).read_text(encoding="utf-8"))
        if isinstance(style, list):
            style = style[0] if style else {}
        return style
    return default_style()


def referenced_asset_ids(building: dict, style: dict) -> list[str]:
    """Asset ids a build of ``building`` with ``style`` reads from the asset
    manifest: the textures named by the style slots, its HDRI, and the
    furniture and decor models of the building; since Milestone 13 the shell
    slots' sets and (fix round after P3) the sets of the outside finishes the
    build puts on by itself (``exterior.build_finish_slugs``)."""
    ids: set[str] = set()
    for slot in STYLE_ASSET_SLOTS:
        entry = style.get(slot)
        if isinstance(entry, dict) and entry.get("asset"):
            ids.add(str(entry["asset"]))
    # Milestone 10 (track F): every texture the profile uses (accent wall, outside frames, cabinet and furniture
    # woods, worktops, handles, pots, the exterior looks; wenart.style.profile.assets_in_profile).
    try:
        from wenart.style.profile import assets_in_profile
        ids.update(str(asset_id) for _src, asset_id, _slug in assets_in_profile(style)["textures"])
    except (ImportError, AttributeError, TypeError):
        pass
    hdri = (style.get("lighting") or {}).get("hdri")
    if hdri:
        ids.add(str(hdri))
    # 2 Nov 2026: the pure sky of the exterior views' cloud layer (a build cached before it was on the volume is
    # redone)
    try:
        from wenart.blender import materials as M
        # looks round L5 (review pass 2): every sky the build may pick for this lamp or an agent's / the elevation step's
        # (``exterior_sky_candidates``), so the fingerprint follows the sky the build shows
        ids.update(str(h) for h in M.exterior_sky_candidates(style.get("lighting") or {}))
    except (ImportError, AttributeError, KeyError, TypeError, ValueError):
        pass
    items = list(building.get("furniture") or []) + list(building.get("decor") or [])
    for piece in building.get("furniture") or []:
        items.extend(piece.get("decor") or [])
    for item in items:
        asset = item.get("asset") if isinstance(item, dict) else None
        if isinstance(asset, dict) and asset.get("asset_id"):
            ids.add(str(asset["asset_id"]))
    # Milestone 13 (round 4 review, 16 Oct 2026): the shell slots' texture sets (worktop marble_01, handles Metal032,
    # ...): a build cached before a set reached the volume must be redone once it is there, so the fingerprint follows
    # them. The ids are read from the slot table itself, as the assets stage's wenart.assets.fetch.shell_texture_rows
    # does (that module is outside the build's import closure, FINGERPRINT_CODE).
    try:
        from wenart.blender import materials as M
        for slot in M.SHELL_SLOT_NAMES:
            for asset_id in (M.SHELL_SLOTS[slot].get("asset"), M.shell_slot_spec(slot, style).get("asset")):
                if asset_id:
                    ids.add(str(asset_id))
    except (ImportError, AttributeError, KeyError, TypeError):
        pass
    # Fix round after P3 (16-17 Oct 2026): the sets of the finishes the outside build puts on by itself (retaining
    # walls and kerbs concrete_exposed -> concrete_wall_001, the family's plinth, the site fallbacks), the same ids the
    # assets stage fetches (wenart.assets.fetch.site_texture_rows reads the same exterior.build_finish_slugs): a build
    # cached before concrete_wall_001 reached the volume (P3) is redone once it is there.
    try:
        from wenart.blender import exterior as E
        from wenart.style import vocabulary as V
        for slug, _part in E.build_finish_slugs(style):
            entry = V.MATERIALS.get(slug) or V.FURNITURE_MATERIALS.get(slug) or {}
            if entry.get("asset"):
                ids.add(str(entry["asset"]))
    except (ImportError, AttributeError, KeyError, TypeError):
        pass
    # The furniture texture maps (veneers, linen; Milestone 6): every build may use them.
    try:
        from wenart.style.vocabulary import furniture_textures
        ids.update(asset_id for _, asset_id, _ in furniture_textures())
    except ImportError:
        pass
    return sorted(ids)


def asset_entries_for(assets_dir: str | None, ids: list[str]) -> dict:
    """``{section: {id: entry}}`` of the asset manifest for ``ids``, without fetch times."""
    if not assets_dir:
        return {}
    path = Path(assets_dir) / "manifest.json"
    if not path.is_file():
        return {"manifest": None}
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict = {}
    for section in ("textures", "hdris", "models"):
        for asset_id, entry in (data.get(section) or {}).items():
            if asset_id in ids and isinstance(entry, dict):
                clean = {k: v for k, v in entry.items() if k not in FINGERPRINT_VOLATILE_KEYS}
                out.setdefault(section, {})[asset_id] = clean
    return out


def code_hashes(repo_root: Path | None = None) -> dict[str, str | None]:
    """sha256 per file of ``FINGERPRINT_CODE``, keyed by the repo-relative POSIX path."""
    root = Path(repo_root or REPO_ROOT)
    out: dict[str, str | None] = {}
    for pattern in FINGERPRINT_CODE:
        matches = sorted(root.glob(pattern)) if any(c in pattern for c in "*?[") else [root / pattern]
        for p in matches:
            out[p.relative_to(root).as_posix()] = _sha256_file(p)
    return out


def build_fingerprint(args: dict, repo_root: Path | None = None) -> str:
    """sha256 (hex) of everything that decides what the build writes:
    the building and style files (``canonical_sha256``: without volatile keys
    such as ``created_utc``), their asset entries, the scene code and the
    canonical build arguments (``fingerprint_args``)."""
    from wenart.canonical import canonical_sha256

    building_path = Path(args["building"])
    building = json.loads(building_path.read_text(encoding="utf-8")) if building_path.is_file() else {}
    style = _style_for_fingerprint(args.get("style"))
    ids = referenced_asset_ids(building, style)
    payload = {
        "building_sha256": canonical_sha256(building_path),
        "style_sha256": canonical_sha256(Path(args["style"])) if args.get("style") else None,
        "assets": asset_entries_for(None if args.get("no_textures") else args.get("assets"), ids),
        "code": code_hashes(repo_root),
        "args": args,
    }
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def reusable_build(out: Path, fingerprint: str) -> tuple[bool, str]:
    """``(True, "")`` when ``out`` holds a finished build with this fingerprint,
    else ``(False, why)``. Finished = scene.blend, scene_manifest.json and the
    files and previews the manifest lists all exist."""
    out = Path(out)
    manifest_path = out / "scene_manifest.json"
    if not (out / "scene.blend").is_file():
        return False, "no scene.blend"
    if not manifest_path.is_file():
        return False, "no scene_manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        return False, f"scene_manifest.json unreadable: {exc}"
    if manifest.get("build_fingerprint") != fingerprint:
        return False, f"fingerprint changed ({manifest.get('build_fingerprint')} -> {fingerprint})"
    names = list((manifest.get("files") or {}).values()) + list((manifest.get("previews") or {}).values())
    missing = [n for n in names if not (out / n).is_file()]
    if missing:
        return False, f"files missing: {', '.join(sorted(missing))}"
    return True, ""


SITE_KEYS = ("boundary_walls", "areas", "decor", "openings")
SITE_REASON = "site elements are recorded in the building JSON and reported, never built (docs/milestone7.md §6.4)"


def assets_dir_record(env_value: str | None, arg_value: str | None, resolved) -> dict:
    """Where the vegetation module found the assets folder (pure; Milestone 13 T6): ``{"path", "source"}`` with
    ``source`` ``env`` (``WENART_ASSETS``, read first by ``vegetation.assets_dir``), ``build --assets`` (the build's
    own flag, handed over as the scene property ``wenart_assets_dir``), ``default`` (``vegetation.ASSET_CANDIDATES``)
    or None when no folder with a manifest was found (the leaf atlases, hero models and grass clumps then fall back
    to procedural cards)."""
    if resolved is None:
        return {"path": None, "source": None}
    path = Path(str(resolved))
    if env_value and Path(env_value) == path:
        source = "env"
    elif arg_value and Path(arg_value) == path:
        source = "build --assets"
    else:
        source = "default"
    return {"path": str(path), "source": source}


def site_manifest_block(site: dict | None, assets: dict | None = None, realized: dict | None = None) -> dict | None:
    """The manifest's ``site`` block with the Milestone 13 records (pure): ``assets`` (``assets_dir_record``) and
    ``realized_instances`` (``site.realize_site_instances`` before the scene.glb export; None when the glb was not
    written). A building without a site (``site`` None) keeps None. A site that is not built (``built: false``,
    ``site_summary``: an interior-only build) keeps its block as it is: no vegetation is built then, and the
    scene-manifest schema (``schemas.SITE_LEFT_OUT``) allows only ``{count, ids}`` objects next to ``built`` and
    ``reason`` (round-2 review, 15 Oct 2026: the two records broke ``validate_scene_manifest`` there)."""
    if not isinstance(site, dict) or not site.get("built"):
        return site
    out = dict(site)
    if assets is not None:
        out["assets"] = assets
    out["realized_instances"] = realized
    return out


def recolour_parts_of(manifest_objects: list) -> int:
    """Milestone 13 (T8 metric 10): every scene object's ``recolour`` record gets its per-part keys
    (``materials.recolour_parts``: ``fabric``, ``wood``, ...) in place; returns how many records changed."""
    from wenart.blender.materials import recolour_parts

    n = 0
    for o in manifest_objects:
        rec = o.get("recolour")
        if isinstance(rec, dict) and isinstance(rec.get("applied"), list):
            new = recolour_parts(rec)
            if new != rec:
                o["recolour"] = new
                n += 1
    return n


def site_summary(building: dict) -> dict | None:
    """What the scene leaves out of the building's ``site`` (pure): counts
    per kind and the ids, ``built: false``; None without a site."""
    site = building.get("site")
    if not isinstance(site, dict):
        return None
    out = {"built": False, "reason": SITE_REASON}
    for key in SITE_KEYS:
        items = [i for i in site.get(key) or [] if isinstance(i, dict)]
        out[key] = {"count": len(items), "ids": [str(i["id"]) for i in items if i.get("id") is not None]}
    return out


def _stair_access_rows(out: dict) -> None:
    """The build's reading of the stair walk check (``out["stair_access"]["stairs"]``): a fixed stair is a warning
    and an assumed item, an open one a warning. 7 Dec 2026 (round R26-C): a row without a key never kills the build
    (an open row without ``reason`` did, in a pod): the missing key is a warning naming the stair, the row's
    ``found`` text stands in."""
    for problem in (out.get("stair_access") or {}).get("contract_problems") or []:   # round P2: the writer's own check
        out["warnings"].append(f"stair access: contract: {problem}")
    for row in (out.get("stair_access") or {}).get("stairs") or []:
        status = row.get("status")
        if status not in ("fixed", "open", "arrives_on_floor"):
            if status not in ("ok", "not judged", "steps"):
                out["warnings"].append(f"stair access: row of stair {row.get('stair')} has status {status!r}: "
                                       f"not read")
            continue
        stair = row.get("stair")
        found = row.get("found") or row.get("change") or f"stair {stair}"
        reason = row.get("reason")
        if not reason:
            out["warnings"].append(f"stair access: the {status} row of stair {stair} has no reason (a gap in "
                                   f"wenart/blender/stair_access.py; the found text stands in)")
            reason = row.get("found") or row.get("change") or "no reason recorded"
        if status == "arrives_on_floor":      # F1 review: a floor of its own is judged, nothing is built or changed
            out["warnings"].append(f"architect K4: {found}; {reason}")
            out["assumed"].append({"object": stair, "field": "stair_floor", "value": "a floor of its own",
                                   "reason": reason, "kind": "stair_access", "parent": stair})
        elif status == "fixed":
            change = row.get("change") or found
            out["warnings"].append(f"architect K4: {change}")
            out["assumed"].append({"object": stair, "field": "stair_reading", "value": change,
                                   "reason": reason, "kind": "stair_access", "parent": stair})
        else:
            out["warnings"].append(f"architect K4: {found}; {reason}")


def clear_wall_items(building: dict, assumed: list, warnings: list) -> dict:
    """30 Oct 2026 (lessons UL134 "These things in front of a window needs fixing", UL139 "TV hiding the picture not
    making sense"; real04 run 20261029-201533-full): the build's pass of ``wall_items.resolve`` on the building it
    builds (in place: the decor the shell and the furniture steps read; ``building_built.json`` keeps it): every wall
    item over an opening the build cut (the architect's ``enlarge_windows`` window behind r_L0_yatak_odasi_3's desk
    unit and picture), over another wall item or behind what stands in front of its wall (the TV on r_L-1_salon's unit
    over the picture) is raised, moved or left out. Each change is an ``assumed`` row (kind ``wall_item_clear``, its
    item the parent), each item left out a warning; hung furniture over an opening is a warning only (drawn pieces
    never move). Returns the record of the scene manifest's ``wall_items``."""
    from wenart.blender import wall_items as WI

    try:
        res = WI.resolve(building, stage="build")
    except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError) as exc:
        warnings.append(f"wall items not checked: {type(exc).__name__}: {exc}")
        return {"error": f"{type(exc).__name__}: {exc}"}
    by_id = {d.get("id"): d for d in building.get("decor") or []}
    for how in ("raised", "moved"):
        for row in res[how]:
            rec = (by_id.get(row["id"]) or {}).get("wall_clear") or {}
            assumed.append({"object": row["id"], "field": "wall_clear", "value": how, "kind": "wall_item_clear",
                            "parent": row["id"], "reason": rec.get("reason") or f"{row['kind']} {row['other']}"})
    for row in res["dropped"]:
        warnings.append(f"wall item {row['type']} {row['id']} left out: {row['reason']}")
    for c in res["furniture"]:
        warnings.append(f"wall items: {c['message']}")
    return {"raised": res["raised"], "moved": res["moved"], "dropped": res["dropped"],
            "furniture": [{k: c.get(k) for k in ("target", "other", "kind", "severity")} for c in res["furniture"]]}


def furniture_building(building: dict) -> dict:
    """The building furniture.create_furniture gets (pure): every piece but the
    fixed equipment that shell.build_stairs builds (``parametric.SHELL_TYPES``),
    so nothing is built twice."""
    from wenart.blender.parametric import SHELL_TYPES

    return dict(building, furniture=[front_framed(p) for p in building.get("furniture") or []
                                     if p.get("type") not in SHELL_TYPES])


def front_framed(piece: dict) -> dict:
    """A piece with its footprint in the frame of its front (pure; ``geometry.front_frame``, the frame every furniture
    stage reads): the same rectangle, turned by whole quarter turns so that the model's front (local -Y) faces
    ``front_deg``, the size swapped on an odd turn. 29 Oct 2026 (real06 run 100801, a dressing room wardrobe with its
    back to the room): the fit turned a drawn wardrobe to face its room (``front_deg`` 180) and kept its drawn
    footprint (rotation 90, a frozen key); the build turned the model by the rotation alone. The drawn record rides
    along as ``footprint_drawn`` when the frame changes it; a piece without ``front_deg`` is returned as it is."""
    fp = piece.get("footprint") or {}
    if piece.get("front_deg") is None or fp.get("rotation_deg") is None or len(fp.get("size") or []) < 2:
        return piece
    from wenart import geometry as G

    rot, size = G.front_frame(fp, piece["front_deg"])
    if abs(G.normalise_angle(rot - float(fp["rotation_deg"]) + 180.0) - 180.0) < 1e-6:
        return piece
    return dict(piece, footprint=dict(fp, rotation_deg=rot, size=[size[0], size[1]] + list(fp["size"][2:])),
                footprint_drawn=fp)


def add_furniture_summary(total: dict, summary: dict) -> None:
    """Add one level's furniture (or stair) summary to the build total (pure):
    counts, methods, fallbacks, ``not_built``, the stair ids and (Milestone 8)
    ``decor_skipped`` (wall art without a library model, or with no room to hang)."""
    for key in ("pieces", "proxies", "decor"):
        total[key] += summary.get(key, 0)
    for method, count in (summary.get("by_method") or {}).items():
        total["by_method"][method] = total["by_method"].get(method, 0) + count
    total["fallbacks"].extend(summary.get("fallbacks") or [])
    total["not_built"].extend(summary.get("not_built") or [])
    if summary.get("decor_skipped"):
        total.setdefault("decor_skipped", []).extend(summary["decor_skipped"])
    if summary.get("bedding"):                              # 29 Oct 2026 (UL121): each dressed bed's set and seconds
        total.setdefault("bedding", []).extend(summary["bedding"])
    if summary.get("slowest"):                              # 29 Oct 2026: the slowest pieces and decor items
        rows = sorted(list(total.get("slowest") or []) + list(summary["slowest"]), key=lambda r: -r["seconds"])
        total["slowest"] = rows[:15]
    if summary.get("ids"):                                  # shell.build_stairs: parametric fixed equipment
        total["by_method"]["parametric"] = total["by_method"].get("parametric", 0) + len(summary["ids"])
        total["stairs"].extend(summary["ids"])


def default_style() -> dict:
    """The default profile of wenart.style (docs/milestone3.md §1): the default
    style text run through the vocabulary, so the asset ids are the ones the
    fetcher downloads. No private copy here, so the two cannot drift."""
    from wenart.style.profile import default_profile

    return default_profile()


def _loud(message: str, warnings: list[str]) -> None:
    """A warning the manifest keeps and the build log shows at a glance."""
    warnings.append(message)
    print(f"WARNING: {message}", file=sys.stderr, flush=True)


def load_style(path: str | None, warnings: list[str], assumed: list[dict] | None = None) -> tuple[dict, str | None]:
    """``(style, path)``: the style file, or the default profile when none is
    given or the file is missing (a loud warning plus an ``assumed`` entry).
    Slots a partial style file leaves out are filled from the default profile
    and each fill is recorded in ``assumed`` and ``warnings``; ``family``
    (Milestone 7) is never filled: a pre-M7 style file has none, and the scene
    does not read it."""
    assumed = assumed if assumed is not None else []
    default = default_style()
    if not path or not Path(path).exists():
        why = "no --style given" if not path else f"style file {path} missing"
        _loud(f"{why}: default style profile assumed ({default['source_text']!r})", warnings)
        assumed.append({"object": "style", "field": "profile", "value": default["source_text"],
                        "reason": f"{why}; default profile of wenart.style used"})
        return default, None
    p = Path(path)
    style = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(style, list):  # profiles_from_brief output: render the first, note the others
        if len(style) > 1:
            warnings.append(f"style file lists {len(style)} profiles; the first is used")
        style = style[0]
    for key, value in default.items():
        if key in style:
            continue
        if key == "family":
            continue  # Milestone 7: only refit's library style filter reads it; never filled from the default
        style[key] = value
        if key in ("matched_terms", "unmatched_terms", "warnings"):
            continue  # bookkeeping lists, not a styling choice
        _loud(f"style file {p} has no {key!r}: default {json.dumps(value)} assumed", warnings)
        assumed.append({"object": "style", "field": key, "value": value,
                        "reason": f"missing in {p}; default profile of wenart.style used"})
    walls = style.get("walls")
    if isinstance(walls, dict) and walls.get("tint") is not None:
        # Milestone 3/4 style files carry walls.tint; the wall colour now comes from
        # the flat albedo mode (docs/milestone5.md §2.2) and a tint would darken twice.
        _loud(f"style file {p}: walls.tint {walls['tint']} ignored (Milestone 5 albedo modes; "
              f"regenerate the style with python -m wenart.style)", warnings)
    family_wet_tiles(style, assumed)
    return style, str(p)


WET_WALLS_BRIEF = "wet_walls_brief"   # the brief's wet walls, kept for the kitchen splashback (shell.build_splashbacks)


def family_wet_tiles(style: dict, assumed: list[dict]) -> dict:
    """In place (29 Oct 2026, lesson UL114 B8; ``bath_parts.wet_tile_look``): the wet rooms' walls in the style
    family's large-format stone-look porcelain where the brief chose no wet-room tiles, an ``assumed`` record, so the
    scene's style profile (the gate, the polish words) names the tiles it shows; the brief's slot stays in
    ``WET_WALLS_BRIEF`` for the kitchen's splashback (the kitchen is not a wet room's wall). The bathroom's and WC's
    floor tile is the shell's (``shell.floor_style``: a kitchen's wet floor stays the style's)."""
    from wenart.blender import bath_parts as BT

    tile = BT.wet_tile_look(style, "walls")
    if tile is None:
        return style
    params = tile["params"]
    style[WET_WALLS_BRIEF] = style.get("wet_walls")
    style["wet_walls"] = {"material": tile["material"], "asset": None, "colour": tile["colour"],
                          "tile_size_m": list(params["tile_size_m"]), "pattern": params["pattern"],
                          "grout_colour": params["grout_colour"]}
    assumed.append({"object": "style", "field": "wet_walls", "value": f"{tile['material']} {tile['colour']}",
                    "reason": tile["reason"]})
    return style


def load_assets(assets_dir: str | None, no_textures: bool, warnings: list[str]) -> tuple[dict, dict, dict]:
    """``(textures, hdris, refused)`` from ``<assets>/manifest.json`` (empty when absent).

    Every entry must be CC0 from a known source (docs/milestone3.md §2);
    anything else is left out of ``textures`` / ``hdris`` with a warning, so
    it is neither rendered nor recorded as used; ``refused`` maps its id to
    the reason so the material record can say why it is flat."""
    from wenart.blender.materials import licence_problem

    if no_textures or not assets_dir:
        if not no_textures:
            warnings.append("no --assets given: flat colours and sky lighting")
        return {}, {}, {}
    manifest = Path(assets_dir) / "manifest.json"
    if not manifest.exists():
        warnings.append(f"assets manifest {manifest} missing: flat colours and sky lighting")
        return {}, {}, {}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    accepted = {"textures": {}, "hdris": {}}
    refused = {}
    for kind in accepted:
        for asset_id, entry in (data.get(kind) or {}).items():
            problem = licence_problem(entry or {}, asset_id)
            if problem:
                _loud(f"{manifest} {kind}: {problem}", warnings)
                refused[asset_id] = problem
                continue
            accepted[kind][asset_id] = entry
    return accepted["textures"], accepted["hdris"], refused


def hdri_file(hdris: dict, assets_dir: str | None, style: dict) -> str | None:
    wanted = (style.get("lighting") or {}).get("hdri")
    entry = hdris.get(wanted) if wanted else None
    if not entry:
        return None
    path = Path(entry.get("file", ""))
    if not path.is_absolute() and assets_dir:
        path = Path(assets_dir) / path
    return str(path) if path.exists() else None


def exterior_sky_file(hdris: dict, assets_dir: str | None, style: dict) -> tuple[dict, str | None]:
    """``(choice, path)`` of the pure sky the exterior views show over the physical sky (2 Nov 2026; pure):
    ``materials.exterior_cloud_sky`` of the style's lighting and its file on the volume (``hdri_file``), None when
    no pure sky is chosen or the file is not in the assets manifest (the physical sky stays; ``main`` warns)."""
    from wenart.blender import materials as M

    choice = M.exterior_cloud_sky(style.get("lighting") or {})
    path = hdri_file(hdris, assets_dir, {"lighting": {"hdri": choice["hdri"]}}) if choice.get("hdri") else None
    return choice, path


def is_whole_building(building: dict) -> bool:
    """Milestone 10: a building with slabs, a roof or variants is built whole (slabs, roof, facade, site,
    exterior views); any other keeps the M3-M9 scene."""
    return bool(building.get("slabs") or isinstance(building.get("roof"), dict) or building.get("variants"))


def ground_outline(building: dict, outlines: dict[str, list]) -> list:
    """The outline the ground is cut around: the largest outline of the levels at or below the highest
    drawn ground level (else the lowest level's)."""
    site = building.get("site") if isinstance(building.get("site"), dict) else {}
    zs = [((g.get("z") or {}).get("value")) for g in ((site.get("ground") or {}).get("levels") or [])
          if isinstance(g, dict)]
    top = max([float(z) for z in zs if z is not None] or [0.0])
    levels = sorted(building["levels"], key=lambda lv: float(lv["elevation"]))
    touching = [lv for lv in levels if float(lv["elevation"]) <= top + 0.5 and len(outlines.get(lv["id"]) or []) >= 3]
    if not touching:
        touching = [lv for lv in levels if len(outlines.get(lv["id"]) or []) >= 3][:1]
    if not touching:
        return []
    from wenart import geometry as G

    return max((outlines[lv["id"]] for lv in touching), key=G.polygon_area)


def facade_faces(building: dict, outlines: dict[str, list]) -> tuple[dict[str, list[dict]], list[str]]:
    """``({wall id: [face]}, warnings)``: the drawn facade parts (``facade.faces``, §1.6b row 12) on the walls
    they cover (pure). A face with a ``wall_id`` covers that wall; any other the outer walls of its level (every
    level when it names none) whose outward side (``shell.outward_side`` against the level outline) lies within
    45 degrees of the face's side (``site.side_direction``: compass with the building's north, or drawing-
    relative; ``all`` = every side). Each face gets ``direction`` (its side's unit vector, None for ``all``) so
    only the wall faces turned that way take it; its ``z_range`` (building z) bands it."""
    from wenart import geometry as G
    from wenart.blender import shell
    from wenart.blender import site as S

    north, _ = S.north_deg(building)
    walls = list(building.get("walls") or [])
    level_ids = {lv["id"] for lv in building.get("levels") or []}
    out: dict[str, list[dict]] = {}
    warnings = []
    cos45 = math.cos(math.radians(45.0)) - 1e-9
    for face in (building.get("facade") or {}).get("faces") or []:
        if not isinstance(face, dict) or not face.get("material"):
            continue
        direction = S.side_direction(face.get("side"), north)
        rec = dict(face, direction=list(direction) if direction else None)
        if face.get("wall_id"):
            if any(w["id"] == face["wall_id"] for w in walls):
                out.setdefault(face["wall_id"], []).append(rec)
            continue
        if face.get("level_id") and face["level_id"] not in level_ids:
            continue                                     # a level this variant does not build
        hit = 0
        for w in walls:
            if face.get("level_id") and w.get("level_id") != face["level_id"]:
                continue
            outline = outlines.get(w.get("level_id")) or []
            if len(outline) < 3:
                continue
            side = shell.outward_side(w, outline, G.segment_midpoint(w["start"], w["end"]))
            if side is None or (direction is not None and side[0] * direction[0] + side[1] * direction[1] < cos45):
                continue
            out.setdefault(w["id"], []).append(rec)
            hit += 1
        if not hit:
            warnings.append(f"facade face {face.get('material')} ({face.get('side')}, level {face.get('level_id')}): "
                            f"no outer wall on that side; not used")
    return out, warnings


LIBRARY_OPENINGS_ENV = "WENART_LIBRARY_OPENINGS"      # "off": the parametric doors and windows (A/B)
LIBRARY_INSIDE_DOORS_ENV = "WENART_LIBRARY_INSIDE_DOORS"   # "off": the parametric inside doors (A/B, 28 Oct 2026)


def _plan_notes(notes: list, warnings: list, assumed: Optional[list], what: str = "opening") -> None:
    """The parametric, left-out and shared-family records of ``opening_models.plan`` / ``plan_inside`` as warnings
    and assumed records."""
    for n in notes:
        if n.get("kind") == "parametric":
            warnings.append(f"{what} {n.get('id')}: parametric in the style's finish ({n.get('reason')})")
            if assumed is not None:
                assumed.append({"object": n.get("id"), "field": "opening_model", "value": "parametric",
                                "reason": str(n.get("reason") or "no model of the building's family fits")})
        elif n.get("kind") == "left_out" and assumed is not None:
            assumed.append({"object": "openings", "field": f"left_out:{n.get('category')}",
                            "value": len(n.get("models") or {}), "reason": "models out of the style's look: "
                            + "; ".join(f"{k}: {v}" for k, v in list((n.get("models") or {}).items())[:8])})
        elif n.get("kind") == "shared_family" and assumed is not None:
            assumed.append({"object": "openings", "field": f"shared_family:{n.get('category')}",
                            "value": n.get("family"), "reason": str(n.get("reason"))})


def doors_as_designed(building: dict, style: Optional[dict], cameras=()) -> dict:
    """29 Oct 2026 (lessons UL116, UL117, UL120, UL122, UL125; docs/reference_details_20261029.md D1-D5, R31, R37): the
    doors and wardrobes as a designer shows them, on the building before any geometry is made (pure, in place):
    ``door_states.apply_sizes`` (D5: the entrance taller and wider, full-height day-room doors in the modern families,
    product widths), ``wardrobe_fronts.apply`` (see-through fronts: every walk-in dressing room on every side, the
    master bedroom's run), ``door_states.apply_states`` (D1: every door's leaf; ``cameras``: the replayed cameras a
    door they look through opens for) and the walk-ins' bench and full-height mirror (``walk_in_extras``: the bench a
    piece of the building, the mirrors built after the level's furniture). ``{"assumed", "warnings", "mirrors",
    "states", "sizes", "fronts"}``; nothing for a style without a family."""
    from wenart.blender import door_states as DS
    from wenart.blender import wardrobe_fronts as WF

    out = {"assumed": [], "warnings": [], "mirrors": [], "states": {}, "sizes": [], "fronts": {}, "under_roof": []}
    # 27 Nov 2026 (round 3b, item 14): a door's own size tag gives its height, whatever the style (``prepare_once`` did
    # it for a whole building already: nothing changes twice)
    out["assumed"] += DS.tag_heights(building)
    if not DS.active(style):
        # 30 Oct 2026 (UL128): a door under the roof fits under the ceiling at its wall, whatever the style
        out["under_roof"], got, warned = DS.apply_under_roof(building)
        out["assumed"] += got
        out["warnings"] += warned
        return out
    out["sizes"], got = DS.apply_sizes(building, style)
    out["assumed"] += got
    # 30 Oct 2026 (UL128, UL132; user: "Some frames coming out of the roof it needs fixing", "Door frame needs fixing"):
    # after the sizes, every door under a sloped ceiling fits under it at its wall (lowered, else slid along its wall,
    # else lowered with a finding), so its opening, leaf, lining, head and architrave share one height under the roof;
    # its open leaf is then tried under the ceiling over it (``apply_states``: ``leaf_frame``'s head)
    out["under_roof"], got, warned = DS.apply_under_roof(building)
    out["assumed"] += got
    out["warnings"] += warned
    out["fronts"], got = WF.apply(building, style)
    out["assumed"] += got
    out["states"], got = DS.apply_states(building, style, cameras)
    out["assumed"] += got
    rooms = {r.get("id"): r for r in building.get("rooms") or []}
    for rid in sorted({rec["room_id"] for rec in out["fronts"].values() if rec.get("walk_in")}):
        extra = WF.walk_in_extras(building, rooms[rid])
        if extra["bench"] is not None:
            building.setdefault("furniture", []).append(extra["bench"])
            out["assumed"].append({"object": f"furn_{extra['bench']['id']}", "field": "walk_in_seat",
                                   "value": extra["bench"]["type"], "reason": extra["bench"]["added_by_ai"]["reason"],
                                   "parent": rid, "kind": "walk_in_seat"})
        if extra["mirror"] is not None:
            out["mirrors"].append(extra["mirror"])
        for note in extra["notes"]:
            print(f"walk-in {rid}: {note}")
    counts: dict = {}
    for rec in out["states"].values():
        counts[rec["state"]] = counts.get(rec["state"], 0) + 1
    print(f"DOORS {counts} ({len(out['sizes'])} resized, {len(out['under_roof'])} under the roof); see-through "
          f"wardrobes {len(out['fronts'])}; walk-in mirrors {len(out['mirrors'])}")
    return out


def library_openings(building: dict, levels: list, prep: dict, brief, warnings: list, assets_dir=None,
                     style=None, assumed: Optional[list] = None) -> dict:
    """``opening_models.plan`` for the outer doors and windows of a whole-building build (24 Oct 2026), in the
    run's licence mode; {} when ``WENART_LIBRARY_OPENINGS=off`` or the catalogue has no extras. 28 Oct 2026 (user: "I
    want better doors inside the house and the outside ... some variation is needed"): ``opening_models.plan_inside``
    adds the interior doors (``inside_records``: one family per role, never a facade family) unless
    ``WENART_LIBRARY_INSIDE_DOORS=off``; a door no model fits stays the parametric door (warned, assumed)."""
    from wenart.blender import opening_models as OM
    from wenart.blender import site as S

    if str(os.environ.get(LIBRARY_OPENINGS_ENV) or "").strip().lower() in ("off", "0", "no", "false"):
        return {}
    try:
        from wenart.furniture.catalog import licence_mode_from
        mode = licence_mode_from(brief)[0]
    except Exception:  # the Blender Python without the fit's dependencies
        mode = str(os.environ.get("WENART_LICENCE_MODE") or "relaxed").strip().lower()
    extras = OM.load_extras(REPO_ROOT / "wenart" / "furniture" / "catalog_library.json")
    if not extras:
        return {}
    outer = S.outer_openings(building, levels, prep.get("ground_outline") or [], prep.get("outlines"))
    # 25 Oct 2026 (architect A3): the doors to terrace and balcony rooms are outside doors too
    from wenart.blender import architect as AR
    ids = {lv["id"] for lv in levels}
    taken = {r["opening"]["id"] for r in outer}
    outer = list(outer) + [r for r in AR.open_air_doors(building) if r["level"]["id"] in ids
                           and r["opening"]["id"] not in taken and r["opening"].get("outside_door")]
    # 26 Oct 2026 (user: "the house ... needs to look very stylish"): the style picks the look, one door and window
    # language per building; what was left out and what stays parametric is listed (opening_models.plan's notes)
    notes: list = []
    plan = OM.plan(building, outer, extras, mode, assets_dir=assets_dir, style=style, notes=notes)
    _plan_notes(notes, warnings, assumed)
    cats: dict = {}
    for v in plan.values():
        cats.setdefault(v["category"], set()).add(v["asset"]["asset_id"])
    print(f"LIBRARY_OPENINGS {len(plan)} of {len(outer)} outer openings ({mode}): "
          + ", ".join(f"{k} {sorted(v)}" for k, v in sorted(cats.items())))
    if str(os.environ.get(LIBRARY_INSIDE_DOORS_ENV) or "").strip().lower() in ("off", "0", "no", "false"):
        return plan
    inside = OM.inside_records(building, levels, {r["opening"]["id"] for r in outer})
    facade = {v["family"] for v in plan.values() if v.get("category") in OM.FACADE_CATEGORIES}
    in_notes: list = []
    inner = OM.plan_inside(building, inside, extras, mode, assets_dir=assets_dir, style=style, notes=in_notes,
                           exclude_families=facade)
    _plan_notes(in_notes, warnings, assumed, "inside door")
    roles: dict = {}
    for v in inner.values():
        roles.setdefault(str(v.get("role")), set()).add(v["asset"]["asset_id"])
    print(f"LIBRARY_INSIDE_DOORS {len(inner)} of {len(inside)} inside doors ({mode}): "
          + ", ".join(f"{k} {sorted(v)}" for k, v in sorted(roles.items())))
    return dict(plan, **inner)


def style_family_of(style_path) -> Optional[str]:
    """The ``family`` of a style file (pure; None when there is none or it cannot be read): the architect's
    balustrade kind follows it (``details.balustrade_kind``)."""
    try:
        data = json.loads(Path(style_path).read_text(encoding="utf-8")) if style_path else None
    except (OSError, ValueError):
        return None
    if isinstance(data, list):
        data = data[0] if data else None
    return str(data.get("family")) if isinstance(data, dict) and data.get("family") else None


# 26 Nov 2026 (re-render of real10, pod 5n9vsxfitko5jf: the two roof terraces of the top floor, typed balcony, lay
# outside the small flat roof over the stair core and got the level's flat ceiling, two dark plates floating over the
# open terraces): an open-air room (``outdoor.open_air_room``; never a covered kind: a loggia, veranda or porch keeps its
# cover) that neither the roof nor the slab of a level above covers over at least half of its area is open to the sky
# like a roof terrace cut into the roof: no ceiling is built over it.
OPEN_SKY_COVER_MIN = 0.5                 # share of the room's area a roof or a slab above must cover to give it a ceiling
OPEN_SKY_STEP_M = 0.5                    # the sample grid over the room's polygon
OPEN_SKY_RULE = "build.open_sky_rooms"


def _poly_samples(poly, step: float = OPEN_SKY_STEP_M, cap: int = 400) -> list[tuple[float, float]]:
    """Points of a grid inside ``poly`` (pure); the centroid when the grid finds none."""
    from wenart import geometry as G
    xs, ys = [float(p[0]) for p in poly], [float(p[1]) for p in poly]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    while step > 0.05 and (w / step + 1) * (h / step + 1) > cap:
        step *= 1.5
    pts = []
    y = min(ys) + step / 2
    while y < max(ys):
        x = min(xs) + step / 2
        while x < max(xs):
            if G.point_in_polygon((x, y), poly):
                pts.append((x, y))
            x += step
        y += step
    if not pts:
        pts = [(sum(xs) / len(xs), sum(ys) / len(ys))]
    return pts


def open_sky_rooms(building: dict, roof: Optional[dict], slabs: Optional[dict]) -> list[dict]:
    """The open-air rooms nothing covers (pure): ``[{"room_id", "level_id", "covered", "reason"}]``. A point of a room
    on level L is covered by the slab under any level above L (outside the slab's openings) or by the roof
    (``roof.covers``) when the roof stands over L or a level above it."""
    from wenart import geometry as G
    from wenart.blender import outdoor as OD
    from wenart.blender import roof as R
    from wenart.blender.outdoor_review import COVERED_KINDS
    levels = sorted(building.get("levels") or [], key=lambda lv: float(lv.get("elevation") or 0.0))
    elev = {lv["id"]: float(lv.get("elevation") or 0.0) for lv in levels}
    by_level = (slabs or {}).get("by_level") or {}
    roof_ok = isinstance(roof, dict) and len(roof.get("outline") or []) >= 3
    roof_elev = elev.get((roof or {}).get("over_level_id")) if roof_ok else None
    out = []
    for room in building.get("rooms") or []:
        poly = room.get("polygon") or []
        lid = room.get("level_id")
        if len(poly) < 3 or lid not in elev or not OD.open_air_room(room) \
                or str(room.get("room_type") or "").lower() in COVERED_KINDS:
            continue
        covers = []
        for lv in levels:
            rec = (by_level.get(lv["id"]) or {}).get("under")
            if elev[lv["id"]] > elev[lid] + 1e-6 and rec and len(rec.get("outline") or []) >= 3:
                covers.append((rec["outline"], [v for v in rec.get("voids") or [] if len(v) >= 3]))
        # the floor of every room of a level above covers too (a balcony under the balcony of the floor above, which
        # the slab drawn from the upper level's walls leaves out)
        covers += [(r["polygon"], []) for r in building.get("rooms") or []
                   if len(r.get("polygon") or []) >= 3 and elev.get(r.get("level_id"), -1e9) > elev[lid] + 1e-6]
        roof_over = roof_ok and roof_elev is not None and roof_elev >= elev[lid] - 1e-6
        pts = _poly_samples(poly)
        hit = 0
        for x, y in pts:
            if roof_over and R.covers(roof, x, y):
                hit += 1
            elif any(G.point_in_polygon((x, y), o) and not any(G.point_in_polygon((x, y), v) for v in vs)
                     for o, vs in covers):
                hit += 1
        share = hit / len(pts)
        if share < OPEN_SKY_COVER_MIN:
            out.append({"room_id": room["id"], "level_id": lid, "covered": round(share, 3),
                        "reason": (f"an open-air room ({room.get('room_type')}) that no roof or slab above covers "
                                   f"({share:.0%} of its area covered): open to the sky, no ceiling ({OPEN_SKY_RULE})")})
    return out


# 30 Oct 2026 (UL200, real04 run 20261030-181158-full: the bath-to-shower swap turned two L1 bathtubs under the roof into
# 2.08 m walk-in showers where the sloped ceiling is 0.81 m high: M31 and X2 found them through the roof): a walk-in
# shower needs its standing height over its tray (a 2.0 m enclosure and the rain head under the ceiling); a shower the
# code swap made from a bathtub where the ceiling over it is lower becomes the bathtub again (a bath fits under a slope)
SHOWER_HEADROOM_M = 2.10
BATH_OR_SHOWER_RULE = "infer.bath_or_shower"             # = wenart.furniture.infer.BATH_OR_SHOWER_RULE


def shower_headroom(building: dict) -> list[dict]:
    """In place (pure): the code-swapped walk-in showers (``BATH_OR_SHOWER_RULE``) with less than ``SHOWER_HEADROOM_M``
    over their footprint (``wardrobe_fronts.ceiling_over``: the level's ceiling, the roof's planes) are bathtubs again,
    the swap's record kept under ``previous``; returns ``[{"id", "reason"}]``."""
    from wenart.blender import wardrobe_fronts as WF

    out = []
    for f in building.get("furniture") or []:
        adj = f.get("adjusted_by_ai") if isinstance(f.get("adjusted_by_ai"), dict) else {}
        records = [adj] + [r for r in adj.get("previous") or [] if isinstance(r, dict)]
        if f.get("type") != "shower" or not any(BATH_OR_SHOWER_RULE in (list(r.get("rules") or []) + [r.get("rule")])
                                                for r in records):
            continue
        room = WF.ceiling_over(building, f)
        if room is None or room >= SHOWER_HEADROOM_M - 1e-6:
            continue
        reason = (f"{f['id']}: the ceiling over it is {room:.2f} m high, under the {SHOWER_HEADROOM_M:.2f} m a walk-in "
                  f"shower stands in: the bathtub of the drawing again (a bath fits under a slope; UL200)")
        prev = [r for r in adj.get("previous") or [] if isinstance(r, dict)]
        f["adjusted_by_ai"] = {"by": "code", "stage": "build", "rule": "build.shower_headroom", "reason": reason,
                               "changed": {"type": "shower"}, "previous": prev + [{k: v for k, v in adj.items()
                                                                                   if k != "previous"}]}
        f["type"] = "bathtub"
        f.pop("shower_kind", None)
        # 1 Nov 2026 (real04 run 20261031-194116-full, GPU test M31: two such bathtubs kept the shower's own model,
        # module:shower:bath_set, 2.10 m tall, through a 0.81 m slope): a piece the build retypes never keeps a model of
        # its old type; the bathtub is built as a bathtub (the shower's model kept in the record)
        asset = f.get("asset") if isinstance(f.get("asset"), dict) else None
        if asset is not None and not _asset_fits_type(asset, "bathtub"):
            f["adjusted_by_ai"]["previous_asset"] = asset.get("asset_id")
            f.pop("asset", None)
            reason += f"; its shower model {asset.get('asset_id')} left out (the bathtub is built as a bathtub)"
            f["adjusted_by_ai"]["reason"] = reason
        out.append({"id": f["id"], "reason": reason})
    return out


def _asset_fits_type(asset: dict, ftype: str) -> bool:
    """A fitted asset that belongs to ``ftype`` (pure): its module or parametric id names the type
    (``module:<type>:...``, ``parametric:<type>...``) or its recorded ``type``/``decor_type`` is the type; a library
    model without such a record counts as the type's only when nothing says otherwise."""
    aid = str(asset.get("asset_id") or "")
    for prefix in ("module:", "parametric:"):
        if aid.startswith(prefix):
            return aid[len(prefix):].split(":", 1)[0] == ftype
    named = asset.get("type") or asset.get("furniture_type")
    return named in (None, ftype)


DOOR_UNDER_ROOF_TARGET_M = 2.00   # 1 Nov 2026 (UL234): the head room a raised slope gives a drawn door


def raise_slopes_for_doors(building: dict, level: Optional[dict], roof: Optional[dict]) -> list[dict]:
    """In place (``prepare``, after the doors that can move have moved and before the clip; lesson UL234, the user's
    choices "Raise knee wall slightly", then "North slopes, 2.0 m doors"): every drawn door of the level under the roof
    that the slopes leave under ``door_states.MIN_CLEAR_M``, with no slide or move that fixes it (found before any
    raise), takes the spot of its slide range with the most head room (``ROOF_SLIDE_MAX_M``) and the roof planes over
    it rise, each parallel to itself (``roof.raise_slope``: its pitch stays; the plane over the door's lowest frame
    corner first, which is the knee wall's slope, then the one above), until the door has ``DOOR_UNDER_ROOF_TARGET_M``
    (or its own height if lower); the level's ceiling planes follow. Returns ``[{"door", "plane", "delta",
    "head_room", "reason"}]``."""
    if not level or not roof or not roof.get("equations") or not level.get("ceiling_planes"):
        return []
    from wenart.blender import door_states as DS
    from wenart.blender import roof as RF

    walls = {w["id"]: w for w in building.get("walls") or []}
    openings = list(building.get("openings") or [])
    rooms = DS._rooms(building, level["id"])
    todo = []
    for o in openings:                               # the doors that need it, found before any raise
        if o.get("type") != "door" or o.get("level_id") != level.get("id") or not o.get("center") or o.get("virtual"):
            continue
        wall = walls.get(o.get("wall_id"))
        if wall is None:
            continue
        room = DS.head_room(o, wall, level)
        if room is None or room >= DS.MIN_CLEAR_M - 1e-9 or DS.slide_spot(building, o, wall, level, openings):
            continue
        todo.append((o, wall, room))
    out = []
    for o, wall, room in todo:
        a, u, _l = DS._axis(wall)
        ids = [r.get("id") if r else None for r in DS.sides(o, wall, rooms)]
        jamb = max(0.0, float(o.get("width") or 0.0) / 2.0 - DS.FRAME_W_M)
        _cx, _cy, t0 = DS.centre_on_wall(o, wall)
        target = min(DOOR_UNDER_ROOF_TARGET_M, DS.door_height_of(o))

        def room_at(x):
            return DS.head_room(dict(o, center=[a[0] + u[0] * x, a[1] + u[1] * x]), wall, level) or 0.0

        # 2 Nov 2026 (real04 run 20261101-093151-full: the door slid onto the drawn washbasin): a slide keeps its
        # doorway clear of the fixed equipment (door_states.doorway_clear); the drawn place stays a candidate
        spots = [t0] + [x for x in DS._slide_spots(o, wall, openings)
                        if all([r.get("id") if r else None for r in DS.sides(
                            dict(o, center=[a[0] + u[0] * y, a[1] + u[1] * y]), wall, rooms)] == ids
                            for y in (x - jamb, x, x + jamb)) and DS.doorway_clear(building, o, wall, x)]
        t = max(spots, key=lambda x: (round(room_at(x), 3), -abs(x - t0)))
        centre = [a[0] + u[0] * t, a[1] + u[1] * t]
        raised = []
        for _round in range(4):                       # a raise may hand the limit to the next plane over the door
            there = dict(o, center=centre)
            have = DS.head_room(there, wall, level)
            if have is None or have >= target - 1e-6:
                break
            corners = DS.frame_corners(there, wall)
            low = min(corners, key=lambda q: RF.surface_z(RF.underside(roof), q[0], q[1]))
            idx = RF.plane_over(roof, low[0], low[1])
            if idx is None:
                break
            reason = (f"the roof slope over door {o['id']} rises {target - have:.2f} m, parallel to itself (its pitch "
                      f"stays; the knee wall on that side rises with it), so the drawn door gets {target:.2f} m of head "
                      f"room (it had {room:.2f} m); the other side of the roof stays (UL234, the user's choice: the "
                      "slopes on that side rise, 2.0 m doors)")
            done = next((float(r["delta"]) for r in roof.get("slopes_raised") or [] if r["plane"] == idx), 0.0)
            raised.append(RF.raise_slope(roof, idx, done + target - have, reason))   # the plane's total raise
            level["ceiling_planes"] = [list(p) for p in RF.ceiling_planes(roof, level)]
        slid = abs(t - t0) > 1e-6
        reached = (DS.head_room(dict(o, center=centre), wall, level) or 0.0) >= target - 1e-6
        if not raised and not (slid and reached):
            continue
        if slid:
            keep_drawn(o, "center", list(o["center"]))
            o["center"] = [round(centre[0], 4), round(centre[1], 4)] + list(o["center"][2:])
        got = DS.head_room(dict(o), wall, level)
        if not raised:                                # the slopes another door raised already serve it
            out.append({"door": o["id"], "plane": None, "delta": 0.0, "head_room": got,
                        "reason": f"door {o['id']} slid {t - t0:+.2f} m along its wall to where the raised slope gives "
                                  f"it {got:.2f} m (it had {room:.2f} m; UL234)"})
            continue
        for rec in raised:
            out.append({"door": o["id"], "plane": rec["plane"], "delta": rec["delta"], "head_room": got,
                        "reason": rec["reason"] + (f"; the door slid {t - t0:+.2f} m along its wall first (the most "
                                                   f"head room within {DS.ROOF_SLIDE_MAX_M:.1f} m)"
                                                   if abs(t - t0) > 1e-6 else "")})
    return out


def prepare(building_all: dict, variant: str = "base", brief: dict | None = None,
            style_family: Optional[str] = None, *, replay: Optional[dict] = None,
            rounds: Optional[list] = None) -> dict:
    """``prepare_once`` with the architect's defaults carried out (26 Oct 2026, user: "I need ai models to see
    understand and fix everything before even I look at it"): the review's open points that have a safe default
    (``architect.defaults_of``) are answered ``by: architect`` and the plan is made again, at most
    ``architect.DEFAULT_ROUNDS`` times; the AI architect's and the user's answers win over a default
    (``architect_actions.answers_of``). ``out["architect_defaults"]`` lists them.

    26 Oct 2026 (user: "make the AI architect a lot more smart and let it take decisions more"): a point whose choice
    could not be carried out gets the next choice of its chain (``architect.chain_of``) the next round; a default
    that opens a major point that was not open before and has no safe fix of its own (a point the architect settles
    by itself the next round does not count) is refused (when several came in one round, they are tried in halves,
    the copies of a typical floor's point with it: ``typical_units``, ``refused_units``) and the next choice is tried
    instead (``out["architect_refused_defaults"]``: key -> the choice and the points it opened).

    27 Nov 2026 (audit fix round 3b): every prepare decides its own replay gate (item 11: a gate a planned building
    carries, ``prep["building"]`` or ``building_built.json``, is dropped, never reused); ``replay`` (internal: the
    answer-free default chain of ``raised_review``) gives one instead; ``rounds`` (internal) collects the keys each
    kept plan raises. After the default search, a stored answer the gate left waiting (its question not raised in the
    answer-free default chain) whose question this plan raises for its element is admitted and the search goes on
    (``late`` in the gate), so the gate and the plan's review never disagree."""
    building_all = {k: v for k, v in building_all.items() if k != "architect_replay"}
    if replay is not None:
        building_all, out = dict(building_all, architect_replay=replay), None
    else:
        building_all, out = replay_gate(building_all, variant, brief, style_family)
    if out is None:
        out = prepare_once(building_all, variant, brief, style_family)
    if not out.get("whole") or out.get("architect") is None:
        return _gate_out(out, building_all)
    from wenart.blender import architect as AR

    defaults = dict(building_all.get("architect_defaults") or {})
    # 2 Nov 2026 (wenart/agent/architect_ai.prep_of): a plan seeded with an earlier search of the same building also
    # carries the defaults that search refused; they are not tried again (the next choice of their chain is)
    refused: dict = dict(building_all.get("architect_refused_defaults") or {})
    tried: dict = {k: [v.get("choice")] for k, v in refused.items() if isinstance(v, dict)}
    for _pass in range(REPLAY_ROUNDS + 1):
        out, defaults = _default_search(building_all, out, defaults, refused, tried, variant, brief, style_family,
                                        rounds)
        gate = building_all.get("architect_replay") or {}
        waiting = dict(gate.get("waiting") or {})
        if not waiting or _pass == REPLAY_ROUNDS:
            break
        raised = AR.raised_keys(out["architect"])
        late = {k: t for k, t in waiting.items() if f"{k.partition(':')[0]}:{t}" in raised}
        if not late:
            break
        targets = {f"{k.partition(':')[0]}:{t}" for k, t in late.items()}
        why = {n: [k for k in v if k not in late] for n, v in (gate.get("why") or {}).items()}
        gate = dict(gate, admitted=dict(gate.get("admitted") or {}, **late),
                    stale={k: v for k, v in (gate.get("stale") or {}).items() if k not in late},
                    waiting={k: t for k, t in waiting.items() if k not in late},
                    late=sorted(set(gate.get("late") or ()) | set(late)), why=why)
        building_all = dict(building_all, architect_replay=gate)
        defaults = {k: v for k, v in defaults.items() if k not in targets}
        out = prepare_once(dict(building_all, architect_defaults=defaults), variant, brief, style_family)
    out["architect_defaults"] = defaults
    out["architect_refused_defaults"] = refused
    return _gate_out(out, building_all)


def _gate_out(out: dict, building_all: dict) -> dict:
    """The plan with its replay gate as a record (``out["architect_replay"]``) and none in its building (round 3b,
    item 11: a planned building never hands an old gate to a later prepare)."""
    if building_all.get("architect_replay") is not None:
        out["architect_replay"] = building_all["architect_replay"]
    if isinstance(out.get("building"), dict):
        out["building"].pop("architect_replay", None)
    return out


def _default_search(building_all: dict, out: dict, defaults: dict, refused: dict, tried: dict, variant: str,
                    brief: dict | None, style_family: Optional[str], rounds: Optional[list] = None) -> tuple[dict, dict]:
    """``(plan, defaults)``: the architect's default search of ``prepare`` from the plan ``out`` (``defaults``,
    ``refused`` and ``tried`` carried on, the last two in place); ``rounds`` collects the keys each kept plan raises
    (``architect.raised_keys``)."""
    from wenart.blender import architect as AR

    def again(defs: dict) -> dict:
        return prepare_once(dict(building_all, architect_defaults=defs), variant, brief, style_family)

    defaults = dict(defaults)
    if rounds is not None:
        rounds.append(AR.raised_keys(out["architect"]))
    for _ in range(AR.DEFAULT_ROUNDS):
        new = {k: v for k, v in AR.defaults_of(out["architect"], out.get("architect_answers") or {}, tried).items()
               if (defaults.get(k) or {}).get("choice") != v.get("choice")}
        if not new:
            break
        for k, v in new.items():
            tried.setdefault(k, []).append(v.get("choice"))
        majors = AR.open_keys(out["architect"], "major")
        got = again(dict(defaults, **new))
        opened = AR.open_keys(got["architect"], "major", undecided=True) - majors - set(new)
        if opened:
            # 2 Nov 2026 (real10 run 20261101-233829-full: 637 defaults, one plan each when they were tried alone, the
            # build still at it after three hours): the same point on a typical floor and its copies is one unit
            # (typical_units), and the units are tried in halves: a half that opens nothing is kept whole, a half
            # that does is split again, a single unit that does is refused (every key of it)
            units = typical_units(building_all, new)

            def opens(names: list) -> set:
                keys = {k for u in names for k in units[u]}
                return AR.open_keys(again(dict(defaults, **{k: new[k] for k in keys}))["architect"], "major",
                                    undecided=True) - majors - keys

            bad = refused_units(sorted(units), opens, opened)
            keep = {k: new[k] for u in units if u not in bad for k in units[u]}
            for u, more in bad.items():
                for k in units[u]:
                    refused[k] = {"choice": new[k].get("choice"), "opened": sorted(more)}
            if not keep:
                continue
            new = keep
            got = again(dict(defaults, **new))
        defaults.update(new)
        out = got
        if rounds is not None:
            rounds.append(AR.raised_keys(out["architect"]))
    return out, defaults


# --------------------------------------------------------------------------
# 27 Nov 2026 (audit rule R02, lesson UL396): the replay gate. An answer that is not the architect's own default of this
# run (the AI's, Argus', the user's, from earlier readings too) is carried out only when this run's review raises its
# question for the element it resolves to (and its signature matches: architect_actions.replay_check); every other one
# is recorded stale, not carried out, and its point (if open) waits for the AI architect
# --------------------------------------------------------------------------

REPLAY_ROUNDS = 3               # rounds that admit answers whose question an earlier admitted answer raised (a chain)
RAISED_KEEP = 8                 # buildings whose answer-free default chain is kept in this process
RAISED_VERSION = 2              # 27 Nov 2026 (round 3b): the union over the answer-free default chain
RAISED_FILE = "architect_raised.json"   # beside the building: its answer-free default chains, by content
RAISED_PATH: Optional[Path] = None      # set by the build (beside its building) and the AI architect (use_seed_file)
AI_SESSION_KEY = "architect_ai_session"  # set by the AI architect's own plans (architect_ai.prep_of): no fallbacks
_RAISED: dict = {}


def replay_candidates(building_all: dict, brief: dict | None) -> dict:
    """The answers the gate checks (pure): every stored answer of the building, the AI's, Argus', the user's and a
    stored default of an earlier search (``answers_of`` without this run's own ``architect_defaults``)."""
    from wenart.blender import architect_actions as AA

    given = brief_args(building_all, brief)["architect_answers"]["value"]
    return AA.answers_of(dict(building_all, architect_defaults={}), given)


def raised_key(building_all: dict, brief: dict | None, variant: str, style_family: Optional[str]) -> str:
    """The key of a building's answer-free default chain: its content without any answer (round 3b, item 10: only the
    architect's answers leave ``agent_overrides``; the agent's other overrides change the plan), the brief without its
    answers, the variant and the style family."""
    drop = SEED_DROP_KEYS + ("architect_answers",)
    content = {k: v for k, v in building_all.items() if k not in drop}
    others = {k: v for k, v in (building_all.get("agent_overrides") or {}).items() if k != "architect"} \
        if isinstance(building_all.get("agent_overrides"), dict) else {}
    if others:
        content["agent_overrides"] = others
    h = hashlib.sha256(json.dumps(content, sort_keys=True, default=str).encode("utf-8"))
    rest = {k: v for k, v in brief.items() if k != "architect_answers"} if isinstance(brief, dict) else brief
    h.update(json.dumps(rest, sort_keys=True, default=str).encode("utf-8"))
    h.update(f"{variant}|{style_family}|v{RAISED_VERSION}".encode("utf-8"))
    return h.hexdigest()


def load_raised(path, key: str) -> Optional[dict]:
    """The answer-free default chain stored under ``key`` in ``path`` (``RAISED_FILE``), or None."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    rec = (data.get("chains") or {}).get(key) if isinstance(data, dict) else None
    return rec if isinstance(rec, dict) and isinstance(rec.get("open"), list) else None


def save_raised(path, key: str, rec: dict) -> None:
    """Stores an answer-free default chain under ``key`` in ``path`` (the last ``RAISED_KEEP`` kept; atomic; never
    raises)."""
    try:
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        chains = dict((data.get("chains") or {}) if isinstance(data, dict) else {})
        chains.pop(key, None)
        chains[key] = dict(rec, saved_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        while len(chains) > RAISED_KEEP:
            chains.pop(next(iter(chains)))
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"note": "the architect's answer-free default chains of this building (wenart/blender/"
                                           "build.py raised_review): the points they raise decide the replay gate",
                                   "chains": chains}, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:  # noqa: BLE001 - a stored chain is only a shortcut
        pass


def raised_review(building_all: dict, variant: str, brief: dict | None, style_family: Optional[str],
                  keys=()) -> dict:
    """``{"open": keys, "rules": question ids, "defaults": {key: default}}`` of the answer-free default chain (pure
    apart from the caches): ``prepare`` with every stored answer withheld (``keys``: the gate's candidates, a stored
    default among them) and no seed; ``open`` is the union of the points each of its kept plans raises
    (``architect.raised_keys``), ``rules`` the questions its reviews ask, ``defaults`` the defaults it carried out.

    27 Nov 2026 (audit fix round 3b, item 1; the reviewer's exp2: a point that opens only after a default ran was "not
    raised" on a plan not seeded with the defaults and raised on a seeded one, so the same AI answer was stale in the
    build and carried out in the AI architect's plans): the chain depends on the building's content only (no answer,
    no seed), so the gate gives the same verdict whether or not the plan is seeded. Kept per building in this process
    and in ``RAISED_PATH`` (the build and the AI architect plan the same building many times)."""
    key = raised_key(building_all, brief, variant, style_family)
    if key in _RAISED:
        return _RAISED[key]
    rec = load_raised(RAISED_PATH, key) if RAISED_PATH is not None else None
    if rec is None:
        trial = {k: v for k, v in building_all.items()
                 if k not in ("architect_defaults", "architect_refused_defaults", "architect_replay")}
        rounds: list = []
        got = prepare(trial, variant, brief, style_family, rounds=rounds,
                      replay={"withhold": True, "admitted": {}, "stale": {}, "keys": sorted(keys)})
        recs = got.get("architect") or {}
        rec = {"open": sorted(set().union(*rounds)) if rounds else [],
               "rules": sorted({q["id"] for q in recs.get("questions") or []}),
               "defaults": got.get("architect_defaults") or {}}
        if RAISED_PATH is not None:
            save_raised(RAISED_PATH, key, rec)
    if len(_RAISED) >= RAISED_KEEP:
        _RAISED.pop(next(iter(_RAISED)))
    _RAISED[key] = rec
    return rec


def not_raised_text(key: str, target: str) -> str:
    rule = key.partition(":")[0]
    return (f"the question {rule} is not raised for {target} in this reading, with no answer or after its defaults "
            f"(what it answered is no longer found there)")


def not_run_text(key: str) -> str:
    rule = key.partition(":")[0]
    return (f"not checked: its rule {rule} did not run in this review (no such question was asked of this building), "
            f"so it is not carried out")


def replay_gate(building_all: dict, variant: str = "base", brief: dict | None = None,
                style_family: Optional[str] = None) -> tuple[dict, Optional[dict]]:
    """``(building, plan)``: ``building_all`` with its replay gate (``architect_replay``: ``{"keys": the answers it
    checked, "admitted": {key: element}, "stale": {key: why}, "waiting": {key: element}, "why": {"unsigned",
    "unchecked", "not_raised": keys}}``, read by ``architect_actions.apply_answers``) and the plan made with it (None
    when there is nothing to gate: no stored answer or a gate given already; a building not built whole gets its gate
    and no plan).

    An answer is admitted when it resolves to an element (``replay_check``: by id, or by place with a matching
    signature), and its question is raised for that element by the answer-free default chain (``raised_review``: the
    review with no answer, then after each of its defaults) or, for a chain of answers, by a round with the answers
    admitted so far and the chain's defaults (at most ``REPLAY_ROUNDS``); an answer of a rule that asks no question (the
    AI's own decisions ``AI.<action>``) needs only the first. The others are stale. The architect's defaults of the
    answered elements are left out (the answer wins).

    27 Nov 2026 (audit fix round 3b): the verdict depends on the building's content only, never on a seed (item 1: the
    chain and its defaults, not the seeded ones); a machine answer (not the user's) without a signature is stale (item
    8: never replayed by id alone; ``why["unsigned"]``); an answer of a rule that did not run in this review (a site
    rule without a site plan, N1, A1) is not carried out unless it is the user's (item 9: "not checked",
    ``why["unchecked"]``); an answer whose question the chain does not raise waits (``waiting``: ``prepare`` admits it
    when its plan raises the question after all). A building that is not built whole has no review: its answers pass
    the answer checks only."""
    from wenart import views as V
    from wenart.blender import architect as AR
    from wenart.blender import architect_actions as AA

    if building_all.get("architect_replay") is not None:
        return building_all, None
    cands = replay_candidates(building_all, brief)
    if not cands:
        return building_all, None
    plan0 = AA.Plan(V.variant_building(building_all, variant))
    checks = {k: AA.replay_check(plan0, k, v, retire_unsigned=True) for k, v in cands.items()}
    keys = sorted(k for k, c in checks.items() if c["target"] is not None)
    stale = {k: c["stale"] for k, c in checks.items() if c["target"] is not None and c["stale"]}
    unsigned = sorted(k for k in stale if not isinstance(cands[k].get("signature"), dict)
                      and cands[k].get("by", "user") != "user")
    pending = {k: c["target"] for k, c in checks.items() if c["target"] is not None and not c["stale"]}
    # what every checked answer resolved to on this reading before any answer was carried out (apply_answers keeps
    # the gate's verdict on that element, whatever an earlier answer of the plan did to it)
    targets = {k: checks[k]["target"] for k in keys}
    how = {k: checks[k]["how"] for k in keys}
    if not is_whole_building(building_all):
        gate = {"keys": keys, "admitted": dict(pending), "stale": stale, "waiting": {}, "targets": targets, "how": how,
                "why": {"unsigned": unsigned, "unchecked": [], "not_raised": []}}
        return dict(building_all, architect_replay=gate), None
    # 30 Nov 2026 (round 5c-A, A1, lesson UL570; real10's structure build: 317 stored machine answers, every one stale
    # (unsigned) or gone, yet the answer-free default chain ran a whole default search, about 5 min on the pod and once
    # more in the review after the build): the chain decides only the answers that passed the answer checks
    # (``pending``); with none it decides nothing, so it is not searched and the gate is the same
    if not pending:
        r0 = {"open": [], "rules": [], "defaults": {}}
    else:
        r0 = raised_review(building_all, variant, brief, style_family, keys)
    raised, rules = set(r0["open"]), set(r0["rules"])

    def rule_of(k: str) -> str:
        return k.partition(":")[0]

    unchecked = sorted(k for k in pending if not rule_of(k).startswith("AI.") and rule_of(k) not in rules
                       and cands[k].get("by", "user") != "user")
    admitted = {k: t for k, t in pending.items() if k not in unchecked and (
        rule_of(k).startswith("AI.") or rule_of(k) not in rules or f"{rule_of(k)}:{t}" in raised)}
    # the elements the answers resolve to: an admitted answer wins over their default, a stale one leaves their point
    # to the AI architect (an old id that now names another element keeps its own default)
    answered = {f"{rule_of(k)}:{c['target']}" for k, c in checks.items() if c["target"] is not None}

    def gate_now() -> dict:
        waiting = {k: t for k, t in pending.items() if k not in admitted and k not in unchecked}
        return {"keys": keys, "admitted": dict(admitted), "waiting": waiting, "targets": targets, "how": how,
                "stale": dict(stale, **{k: not_run_text(k) for k in unchecked},
                              **{k: not_raised_text(k, t) for k, t in waiting.items()}),
                "why": {"unsigned": unsigned, "unchecked": unchecked, "not_raised": sorted(waiting)}}

    # a chain of answers: a round with the answers admitted so far and the chain's own defaults (never the seed's)
    chain_defaults = dict(r0.get("defaults") or {})
    for _round in range(REPLAY_ROUNDS):
        if not gate_now()["waiting"]:
            break
        trial = dict(building_all, architect_defaults={k: v for k, v in chain_defaults.items()
                                                       if k not in answered | set(admitted)},
                     architect_refused_defaults={}, architect_replay=gate_now())
        got = prepare_once(trial, variant, brief, style_family)
        if not got.get("whole") or got.get("architect") is None:
            break
        now = AR.raised_keys(got["architect"])
        new = {k: t for k, t in gate_now()["waiting"].items() if f"{rule_of(k)}:{t}" in now}
        if not new:
            break
        admitted.update(new)
    answered |= set(admitted)
    seeded = dict(building_all.get("architect_defaults") or {})
    base = dict(building_all, architect_defaults={k: v for k, v in seeded.items() if k not in answered},
                architect_replay=gate_now())
    return base, prepare_once(base, variant, brief, style_family)


SEED_FILE = "architect_seed.json"   # beside the building: its default searches, by content (2 Nov 2026)
SEED_KEEP = 6
SEED_DROP_KEYS = ("agent_overrides", "architect_defaults", "architect_refused_defaults", "architect_replay",
                  AI_SESSION_KEY)


def seed_key(building_all: dict, brief: Optional[dict] = None, variant: str = "base",
             style_family: Optional[str] = None) -> str:
    """The key of a building's default search (pure; 2 Nov 2026, user OK: "implement the optimizations 1-3"): its
    content without the answers and the seed itself (``SEED_DROP_KEYS``), the brief and the variant. 30 Nov 2026
    (round 5c-A, A6, lesson UL578): and the style family the search ran with (the style rules W5, D7, D8 and D9 are
    raised only with one), so a search without a family never seeds a build with one; no family keeps the old key."""
    h = hashlib.sha256(json.dumps({k: v for k, v in building_all.items() if k not in SEED_DROP_KEYS},
                                  sort_keys=True, default=str).encode("utf-8"))
    h.update(json.dumps(brief, sort_keys=True, default=str).encode("utf-8"))
    h.update(str(variant).encode("utf-8"))
    if style_family:
        h.update(f"|family:{style_family}".encode("utf-8"))
    return h.hexdigest()


def load_seed(path, key: str) -> Optional[dict]:
    """``{"defaults", "refused"}`` of the default search stored under ``key`` in ``path`` (``SEED_FILE``), or None."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    rec = (data.get("seeds") or {}).get(key) if isinstance(data, dict) else None
    return rec if isinstance(rec, dict) and isinstance(rec.get("defaults"), dict) else None


def save_seed(path, key: str, defaults: dict, refused: dict) -> None:
    """Stores a default search under ``key`` in ``path`` (the last ``SEED_KEEP`` kept; written atomically; never
    raises)."""
    try:
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        seeds = dict((data.get("seeds") or {}) if isinstance(data, dict) else {})
        seeds.pop(key, None)
        seeds[key] = {"defaults": defaults or {}, "refused": refused or {},
                      "saved_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        while len(seeds) > SEED_KEEP:
            seeds.pop(next(iter(seeds)))
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"note": "the architect's default searches of this building (wenart/blender/build.py "
                                           "seed_key); a later plan of the same building starts from them",
                                   "seeds": seeds}, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:  # noqa: BLE001 - a seed is only a shortcut
        pass


TYPICAL_UNIT_TOL_M = 0.01      # a copy's element and its typical floor's element at the same place (1 cm)


def _element_spot(el: dict) -> Optional[tuple]:
    """Where an element of the building JSON stands in plan (pure): a wall's middle, an opening's or a decor item's
    centre, a piece's footprint centre, a polygon's box centre; None when it has no place."""
    try:
        if el.get("start") is not None and el.get("end") is not None:
            return ((float(el["start"][0]) + float(el["end"][0])) / 2.0,
                    (float(el["start"][1]) + float(el["end"][1])) / 2.0)
        if el.get("center") is not None:
            return float(el["center"][0]), float(el["center"][1])
        fp = el.get("footprint")
        if isinstance(fp, dict) and fp.get("center") is not None:
            return float(fp["center"][0]), float(fp["center"][1])
        poly = el.get("polygon")
        if poly and len(poly) >= 3:
            xs, ys = [float(p[0]) for p in poly], [float(p[1]) for p in poly]
            return (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    except (TypeError, ValueError, IndexError, KeyError):
        return None
    return None


def typical_units(building: dict, keys) -> dict[str, list[str]]:
    """The architect's default keys (``rule:element``) grouped in units (pure; 2 Nov 2026, real10): a key on a level
    that is a typical floor's copy (``typical_of``) joins the key of the same rule on the typical floor's element of
    the same id pattern (``_<copy>_`` read as ``_<typical>_``) at the same place (``TYPICAL_UNIT_TOL_M``), or on the
    typical floor itself (a level key); every other key is a unit of its own. ``{unit: [keys]}``, the keys sorted.
    Why: an apartment block's typical floor is read once and copied (real10: L1-L6 copies of L0); its open points come
    back on every copy, and the copies take the same decision as the floor they copy."""
    from wenart.blender import typical_copies as TC     # G3 fix round (F6): the copies of the one answer
    base_of = TC.copy_of(building)
    units: dict[str, list[str]] = {}
    spots: Optional[dict] = None
    for k in sorted(keys):
        rule, _, el = str(k).partition(":")
        unit = k
        for copy_id, base in base_of.items():
            if el == copy_id:
                unit = f"{rule}:{base}"
                break
            tag = f"_{copy_id}_"
            if tag not in el:
                continue
            if spots is None:
                spots = {e["id"]: _element_spot(e) for v in building.values() if isinstance(v, list)
                         for e in v if isinstance(e, dict) and isinstance(e.get("id"), str)}
            twin = el.replace(tag, f"_{base}_", 1)
            a, b = spots.get(el), spots.get(twin)
            if a is not None and b is not None and math.hypot(a[0] - b[0], a[1] - b[1]) <= TYPICAL_UNIT_TOL_M:
                unit = f"{rule}:{twin}"
            break
        units.setdefault(unit, []).append(k)
    return units


def refused_units(names: list, opens, opened_by_all: Optional[set] = None) -> dict[str, set]:
    """The units that open a new point, found by halving (pure apart from ``opens``; 2 Nov 2026, real10):
    ``opens(names)`` -> the new major points the defaults of those units open together; ``opened_by_all`` the points
    all of them opened (known: not asked again). A group that opens nothing is kept whole, one that does is split in
    two halves, a single unit that does is refused with what it opened. ``{unit: opened}``. Why: trying every default
    alone cost one plan each (637 on real10); halving costs about two plans per refused unit and level of halving."""
    out: dict[str, set] = {}

    def visit(group: list, more: Optional[set] = None) -> None:
        if not group:
            return
        more = opens(group) if more is None else more
        if not more:
            return
        if len(group) == 1:
            out[group[0]] = set(more)
            return
        mid = len(group) // 2
        visit(group[:mid])
        visit(group[mid:])

    visit(list(names), opened_by_all)
    return out


def _stair_heads(vb: dict, slabs: dict):
    """27 Nov 2026 (audit O4): ``stair_z(level_id, point)`` for ``door_validity.voids_check``: the top of the stairs of
    the level below ``level_id`` that pass its slab (``shell.plan_stairs`` with ``slab_void``, ``stair_rails.surface_z``)
    at a plan point, measured from ``level_id``'s floor (negative under it); None where no stair stands (pure)."""
    from wenart.blender import shell
    from wenart.blender import stair_rails as SR

    levels = {lv["id"]: lv for lv in vb.get("levels") or []}
    plans: dict = {}
    for lid, row in ((slabs or {}).get("by_level") or {}).items():
        below = levels.get(((row or {}).get("under") or {}).get("below_level_id"))
        if below is None:
            continue
        try:
            plans[lid] = [it["plan"] for it in shell.plan_stairs(vb, below, slab_void=True) if it.get("plan")]
        except Exception:  # noqa: BLE001 - a stair that cannot be planned gives no head; the check stays strict there
            plans[lid] = []

    def stair_z(lid, p):
        best = None
        for pl in plans.get(lid) or []:
            try:
                z = SR.surface_z(pl, p)
            except (KeyError, TypeError, ValueError, ZeroDivisionError):
                z = None
            if z is not None:
                v = float(z) - float(pl.get("rise_m") or 0.0)
                best = v if best is None else max(best, v)
        return best
    return stair_z


def prepare_once(building_all: dict, variant: str = "base", brief: dict | None = None,
                 style_family: Optional[str] = None) -> dict:
    """What the build decides before Blender (pure; Milestone 10): the variant's building
    (``views.variant_building``), its ``views_for`` and ``variant_changes``, the brief values
    (``brief_args``), and for a whole building the slab plan, the roof model (``roof: null`` = an assumed flat
    roof; the level under it gets ``ceiling_planes``), the roof terraces, the level outlines, the site plan and
    the drawn facade parts per wall (``facade_faces``). Raises KeyError for an unknown variant.

    Milestone 11 (docs/milestone11.md §1.1 E6-E9, E11, §17): the agent's roof override (``roof.apply_override``),
    the roof terraces by the brief's ``roof_terraces`` (D5, ``roof.terrace_decisions``; the conflicts with the
    section are warnings), the doors and windows of assumed height clipped under the roof (E8,
    ``roof.clip_openings_to_roof``; the building copy gets them), the site options (``overrides.site_options``:
    the brief's ``site_options.front_court``, D6, and the agent's site keys) for the front courts and the inferred
    site. ``overrides_applied`` records what the agent's overrides changed (None without them).

    Fix round after P5 (22 Oct 2026): every level of a whole building gets ``open_rooms`` (its rooms in
    ``open_rooms``, sorted), so the camera search leaves the sloped ceiling out of the roof terraces open to the sky
    (``camsearch.sloped_level``; P5's real04 terraces got one view each, framed on the parapet corner)."""
    from wenart import views as V
    from wenart.blender import geom2d, shell
    from wenart.blender import overrides as O
    from wenart.blender import roof as R
    from wenart.blender import site as S

    whole = is_whole_building(building_all)
    vb = V.variant_building(building_all, variant)
    # 25 Oct 2026: the architect's answers and the clash resolver change rooms, openings, furniture and decor: the
    # plan works on its own copies (the variant's lists share their items with the caller's building)
    import copy as _copy
    # 30 Oct 2026: and the site (UL202's walkways move a drawn plant out of the only way: site.decor)
    # 30 Nov 2026 (round 5c-A, A1, lesson UL570; real10: the answers' merged and closed openings are appended to
    # ``openings_merged`` / ``openings_closed`` in place, lists the plan shared with its caller's building, so every
    # earlier plan of the same building in the process added its records again: 124 read, 187 after one default search,
    # 250 after two): the plan works on its own copies of those lists too, so a plan never depends on the plans before it
    vb = dict(vb, **{k: _copy.deepcopy(vb[k]) for k in ("rooms", "openings", "furniture", "decor", "site",
                                                       "openings_merged", "openings_closed") if k in vb})
    own = building_all if whole else dict(building_all, **{k: _copy.deepcopy(building_all[k])
                                                           for k in ("furniture", "decor", "site")
                                                           if k in building_all})
    out = {"whole": whole, "variant": variant, "building": vb if whole else own,
           "views": V.views_for(building_all, variant, brief=brief), "changes": V.variant_changes(building_all, variant),
           "warnings": list(vb["_variant"]["warnings"]), "assumed": [], "slabs": None, "roof": None,
           "open_rooms": set(), "outlines": {}, "ground_outline": [], "site": None, "faces": {},
           "brief": brief_args(building_all, brief), "terraces": [], "clips": [], "site_options": None,
           "overrides_applied": None, "stair_access": None, "chimneys": None, "dormers": None,
           "typical_copies": {}}
    # 26 Nov 2026 (audit rule R05): every door checked again before it is built (wenart/ingest/door_validity.py): inside
    # its wall (else re-seated at its mirror twin's place or not built), between two spaces, its passage free
    from wenart.ingest import door_validity as DV
    vb["needs_review"] = list(vb.get("needs_review") or [])
    vb["openings_not_built"] = list(vb.get("openings_not_built") or [])
    out["door_checks"] = DV.check(vb, "build", lambda m: out["warnings"].append(m))
    # 27 Nov 2026 (audit fix round 3b, item 14): a door whose own size tag gives another height than the one the reading
    # assumed is built at the tag's height (door_states.tag_heights), before the roof and the architect see it
    if whole:
        from wenart.blender import door_states as _DS
        out["assumed"] += _DS.tag_heights(vb)
    # 2 Nov 2026 (real10): a typical floor's copies furnished as the typical floor (furnish_typical_copies), before
    # anything is planned on the pieces (the clash resolver and the architect see the copies as they will be built)
    if whole:
        from wenart.blender.typical_copies import furnish_typical_copies
        for rec in furnish_typical_copies(vb):
            out["assumed"].append(rec)
            if rec["value"] == "own":                   # G3 (item 4): a floor of its own rooms, furnished on its own
                continue
            if rec["value"].startswith("as "):          # furnished as the typical floor: built as linked duplicates
                out["typical_copies"][rec["object"][len("level_"):]] = rec["value"][len("as "):]
            else:                                       # left unfurnished (more than 3 identical floors)
                out.setdefault("unfurnished_copies", []).append(rec["object"][len("level_"):])
                if rec["value"].startswith("fixed as "):
                    # 26 Nov 2026 (audit rule R13): its stairs and drawn fixed equipment, linked duplicates of the
                    # typical floor's objects (``typical_copies.copy_furniture`` with ``only``)
                    out["typical_copies"][rec["object"][len("level_"):]] = rec["value"][len("fixed as "):]
                    out.setdefault("typical_fixed_only", {})[rec["object"][len("level_"):]] = \
                        list(rec.get("kept_of_typical") or [])
    # 27 Oct 2026 (real06's first floor: the stair arrived on a strip by the outer wall that its floor opening cut off
    # from the hall; user: "Needs a pathway here, how will the people go up to 2nd floor otherwise?"): before anything
    # is planned, every stair of a whole building must lead into its floors; an assumed stair that does not takes the
    # reading that does and its opening is cut again (wenart/blender/stair_access.py; the architect's K4 reports it)
    if whole:
        from wenart.blender import stair_access as SA
        try:
            out["stair_access"] = SA.fix_arrivals(vb)
        except Exception as exc:  # noqa: BLE001 - shapely's errors too: the check is reported, the build goes on
            out["stair_access"] = {"stairs": [], "fixed": 0, "open": 0, "error": f"{type(exc).__name__}: {exc}"}
            out["warnings"].append(f"the stairs' walk check could not run: {type(exc).__name__}: {exc}")
        _stair_access_rows(out)
    agent = O.overrides_of(building_all)
    if agent is not None:
        out["overrides_applied"] = {"round": agent.get("round"), "roof": [], "cameras": [], "materials": [],
                                    "sun": None, "site": None}
    # 25 Oct 2026 (user: "it's unacceptable to see clashing furniture at this stage"): every clash of two pieces is
    # planned apart before the build, for a whole building and a variant alike (wenart/blender/clashes.py; the
    # architect reports it as F5)
    from wenart.blender import clashes as CL
    out["clashes"] = CL.resolve(out["building"])
    out["warnings"] += [f"furniture clash left: {c['id']} and {c['other']} overlap {c['depth_m']:.2f} m"
                        for c in out["clashes"]["left"]]
    out["warnings"] += [f"seat in a table's legs: {c['id']} stands {c['depth_m']:.2f} m into a corner leg of "
                        f"{c['other']} (no leg-free place within the move limit, UL178)"
                        for c in out["clashes"].get("legs") or []]
    if not whole:
        return out
    slab_t, slab_assumed = out["brief"]["slab_thickness"]["value"], out["brief"]["slab_thickness"]["assumed"]
    site_mode, site_assumed = out["brief"]["site"]["value"], out["brief"]["site"]["assumed"]
    if site_assumed:          # (slab_thickness: slab_plan lists it on every slab that uses it)
        out["assumed"].append({"object": "brief", "field": "site", "value": site_mode,
                               "reason": "not in the brief: the default of wenart/defaults.yaml"})
    # 20 Nov 2026 (pre-pod review R03-02 / BP-02): every building of more than one level gets its slabs planned
    # (slab_plan derives a missing slab from the level's wall outline, assumed, with its stair openings)
    if building_all.get("slabs") or len(vb.get("levels") or []) > 1:
        # 8 Dec 2026 (round F1, phase 1 of docs/roadmap_structure.md: complete, don't refuse): a slab under every room,
        # balcony and terrace of every level, before the slabs are planned (wenart/blender/complete/slabs.py)
        from wenart.blender import complete as CO
        CO.run(vb, out, "slabs")
        out["slabs"] = shell.slab_plan(vb, vb["levels"], float(slab_t), bool(slab_assumed))
        out["warnings"] += out["slabs"]["warnings"]
        out["assumed"] += out["slabs"]["assumed"]
        # 26 Nov 2026 (audit rule R05, real06's d_L1_009): a door opening onto a floor void is not built. 27 Nov 2026
        # (audit O4: real14's fire-stair door at the top of its flight, real18's bathroom doors and real19's hall doors
        # were dropped by stair openings the levels below put under their rooms): the stairs' heads are floor
        out["door_checks"]["over_void"] = DV.voids_check(vb, out["slabs"], "build",
                                                         lambda m: out["warnings"].append(m),
                                                         stair_z=_stair_heads(vb, out["slabs"]))
    # 8 Dec 2026 (round F1, item 3, f1_roof_cover): a roof over the top storey where none is read (wenart/blender/complete/roofs.py)
    from wenart.blender import complete as CO
    CO.run(vb, out, "roof")
    roof_in = vb.get("roof") if isinstance(vb.get("roof"), dict) else R.flat_roof(vb)
    if not isinstance(vb.get("roof"), dict):
        out["warnings"].append("roof: null (no roof evidence): a flat roof over the top level, assumed")
    roof_in, changes = R.apply_override(roof_in, O.roof_override(building_all))
    if changes:
        out["overrides_applied"]["roof"] = changes
        out["warnings"] += [f"roof {c['field']}: {c['was']} -> {c['value']} ({c['reason']})" for c in changes]
    for c in (roof_in or {}).get("override_refused") or []:
        out["warnings"].append(f"roof {c['field']}: agent value {c['value']} not applied ({c['reason']})")
        if out["overrides_applied"] is not None:
            out["overrides_applied"].setdefault("roof_refused", []).append(c)
    roof_in, out["terraces"], warnings = R.terrace_decisions(roof_in, vb, out["brief"]["roof_terraces"]["value"])
    out["warnings"] += warnings
    for d in out["terraces"]:
        out["assumed"].append({"object": "roof", "field": f"terrace:{d['opening_id']}", "value": d["decision"],
                               "reason": d["reason"]})
    roof = R.roof_model(roof_in, vb)
    out["roof"] = roof
    out["warnings"] += roof["warnings"]
    for lv in vb["levels"]:
        if roof["convex"] and roof["equations"] and lv["id"] == roof["over_level_id"]:
            lv["ceiling_planes"] = [list(p) for p in R.ceiling_planes(roof, lv)]
    out["open_rooms"] = {o["room_id"] for o in roof["openings"] if o.get("room_id")}
    for rec in open_sky_rooms(vb, roof, out.get("slabs")):      # 26 Nov 2026: an uncovered terrace has no ceiling
        if rec["room_id"] not in out["open_rooms"]:
            out["open_rooms"].add(rec["room_id"])
            out["assumed"].append({"object": rec["room_id"], "field": "open_to_sky", "value": True,
                                   "reason": rec["reason"], "kind": "open_sky_room", "parent": rec["room_id"]})
    for rec in shower_headroom(vb):               # UL200: a walk-in shower only where it stands up
        out["assumed"].append({"object": f"furn_{rec['id']}", "field": "type", "value": "bathtub",
                               "reason": rec["reason"], "kind": "shower_headroom", "parent": rec["id"]})
    over = next((lv for lv in vb["levels"] if lv["id"] == roof.get("over_level_id")), None)
    # 25 Oct 2026 (user: "ai on the pod needs to be clever and able to answer the questions and make modifications
    # accordingly"): the answers to the architect's questions (the user's project file through the brief, the AI
    # architect's through the agent overrides) are carried out before the openings are clipped and anything else
    # is planned; a window is sized under the roof as the clip will cut it (``roof.opening_head_limit``)
    from wenart.blender import architect_actions as AA
    walls_by_id = {w["id"]: w for w in vb["walls"]}

    def head_limit(o):
        wall = walls_by_id.get(o.get("wall_id"))
        if over is None or wall is None or o.get("level_id") != over["id"]:
            return None
        return R.opening_head_limit(roof, over, wall, o)
    out["architect_answers"] = AA.answers_of(vb, out["brief"]["architect_answers"]["value"])
    out["architect_applied"] = AA.apply_answers(vb, out["architect_answers"], head_limit=head_limit)
    # 27 Nov 2026 (R02): a stale or withheld answer answers nothing in this reading (its key's point is asked again)
    idle = {r["key"] for r in out["architect_applied"] if r.get("stale") or r.get("withheld")}
    if idle:
        out["architect_answers"] = {k: v for k, v in out["architect_answers"].items() if k not in idle}
    # 27 Oct 2026: an answer that read a stair the other way (``flip_stair``) cut its floor opening again: the slabs are
    # planned again with it (their new notes only; the first plan's are listed already)
    # 8 Dec 2026 (round F1, review of item 6): a landing an answer (E1's ``door_landing``) made is logged and floored first
    landed = any(r.get("ok") and r.get("option") == "door_landing" and r.get("change") for r in out["architect_applied"])
    if landed:
        from wenart.blender import complete as CO
        CO.run(vb, out, "landing_slabs")
    if (building_all.get("slabs") or len(vb.get("levels") or []) > 1) and (landed or any(
            r.get("ok") and r.get("option") == "flip_stair" and r.get("change") for r in out["architect_applied"])):
        out["slabs"] = shell.slab_plan(vb, vb["levels"], float(slab_t), bool(slab_assumed))
        out["warnings"] += [w for w in out["slabs"]["warnings"] if w not in out["warnings"]]
        out["assumed"] += [a for a in out["slabs"]["assumed"] if a not in out["assumed"]]
    # 31 Oct 2026 (user on real04 run 20261030-181158-full, the attic bathroom: "There is something seriously wrong
    # here, investigate what happened and fix it, the door the toilet not making sense at all"): a drawn door (or
    # window) the inferred roof leaves too low, that no slide of at most 0.5 m along its wall fixes, gets a shed dormer
    # over it instead of a 1 m hatch (wenart/blender/dormers.py): the roof model, the level's raised ceiling and the
    # opening carry it before the clip, the door sizes and rules, the walls, the ceilings and the checks read them
    # 1 Nov 2026 (lesson UL234, user on real04 run 20261031-194116-full: "the roof must stays the same as before, fix
    # it"): the roof is never changed to fit a door; such a door moves to the spot with the most head room on a wall
    # between the same two rooms (``door_states.relocate_doors_under_roof``, before the clip). The dormers stay
    # available only when a brief asks for them (``roof_dormers: true``)
    from wenart.blender import door_states as DS
    from wenart.blender import dormers as DM
    out["doors_moved_under_roof"] = DS.relocate_doors_under_roof(vb, over) if over is not None else []
    for rec in out["doors_moved_under_roof"]:
        out["assumed"].append({"object": rec["id"], "field": "wall_id", "value": rec["to_wall"], "reason": rec["reason"],
                               "kind": "door_moved_under_roof", "parent": rec["id"], "by": "architect"})
    out["slopes_raised"] = raise_slopes_for_doors(vb, over, roof) if over is not None else []
    for rec in out["slopes_raised"]:
        if rec["plane"] is None:                      # a door slid under a slope another door raised
            out["assumed"].append({"object": rec["door"], "field": "center", "value": None, "reason": rec["reason"],
                                   "kind": "door_slid_under_roof", "parent": rec["door"], "by": "architect"})
            continue
        out["assumed"].append({"object": "roof", "field": f"slope:{rec['plane']}", "value": rec["delta"],
                               "reason": rec["reason"], "kind": "roof_slope_raised", "parent": rec["door"],
                               "by": "architect"})
        out["warnings"].append(f"roof: {rec['reason']}")
    want_dormers = bool((out.get("brief") or {}).get("roof_dormers", {}).get("value")
                        if isinstance((out.get("brief") or {}).get("roof_dormers"), dict)
                        else (out.get("brief") or {}).get("roof_dormers"))
    out["dormers"] = (DM.raise_dormers(vb, over, roof) if over is not None and want_dormers
                      else {"dormers": [], "refused": [], "assumed": [], "warnings": [],
                            "off": "the roof stays as planned (UL234): no dormers unless the brief asks (roof_dormers)"})
    out["assumed"] += out["dormers"]["assumed"]
    out["warnings"] += out["dormers"]["warnings"]
    out["clips"] = R.clip_openings_to_roof(vb, over, roof) if over is not None else []
    if out["clips"]:
        variant_meta = vb.get("_variant")
        vb = R.apply_clips(vb, out["clips"])
        if variant_meta is not None:
            vb["_variant"] = variant_meta
        out["building"] = vb
        for c in out["clips"]:
            out["assumed"].append({"object": c["opening_id"], "field": "height", "value": c["height"],
                                   "reason": c["reason"], "kind": "opening_clipped_by_roof", "parent": c["opening_id"]})
            if not c["fits"]:
                out["warnings"].append(f"{c['opening_id']}: {c['reason']}")
    # 30 Oct 2026 (lessons UL211, UL210, user on real06: "This window all the way to the edge of a wall not making any
    # sense", "Big windows next to small windows not making any sense"): a window keeps a pier to its facade's corner,
    # then the windows side by side on one facade line take one sill and one head (window_order); the curtains follow
    from wenart.blender import window_order as WO
    out["window_piers"] = WO.piers(vb, style_family)
    out["window_groups"] = WO.compose(vb, head_limit=head_limit)
    for kind in ("window_pier", "window_group"):
        for r in out["window_piers" if kind == "window_pier" else "window_groups"]:
            if r["action"] == "kept":
                out["warnings"].append(r["why"])
            else:
                out["assumed"].append({"object": r["id"], "field": kind, "value": r["action"], "reason": r["why"],
                                       "kind": kind, "parent": r["id"]})
    # 30 Oct 2026 (lesson UL181, user on real04's play room: "This window and curtain arrangement needs a rework"): the
    # curtains and blinds follow their windows as the answers and the clips leave them (the decor stage fitted them to
    # the drawn windows; an answer widened the play room's to 4 m and the curtain hung mid-glass)
    from wenart.blender import window_decor as WD
    out["window_decor"] = WD.refit(vb)
    for r in out["window_decor"]:
        out["assumed"].append({"object": r["id"], "field": "window_fit", "value": r["now"], "reason": r["why"],
                               "kind": "window_decor_refit", "parent": r["window_id"]})
    for lv in vb["levels"]:
        out["outlines"][lv["id"]], method = geom2d.wall_outline([w for w in vb["walls"] if w["level_id"] == lv["id"]])
        if method == "convex_hull":               # review #24: an approximate outline is never silent
            reason = (f"the outline of {lv['id']}'s walls could not be traced: their convex hull stands in for the "
                      f"terrain cut, the light wells, the facade and sill sides and a derived slab or roof outline")
            out["warnings"].append(f"{lv['id']}: {reason}")
            out["assumed"].append({"object": f"level_{lv['id']}", "field": "outline", "value": "convex_hull",
                                   "reason": reason})
    # fix round after P5 (22 Oct 2026): each level lists its rooms open to the sky (the decided roof openings, as the
    # shell leaves their ceiling out) for the camera search (camsearch.sloped_level); a list, not a set (JSON)
    for lv in vb["levels"]:
        lv["open_rooms"] = sorted(r["id"] for r in vb["rooms"]
                                  if r["level_id"] == lv["id"] and r["id"] in out["open_rooms"])
    out["ground_outline"] = ground_outline(vb, out["outlines"])
    if out["ground_outline"]:
        mode = site_mode if site_mode in ("full", "ground") else "full"
        if mode != site_mode:
            out["warnings"].append(f"brief site {site_mode!r} unknown: full used")
        out["site_options"] = O.site_options(building_all, out["brief"]["site_options.front_court"]["value"])
        if agent is not None and O.exterior_of(building_all).get("site"):
            out["overrides_applied"]["site"] = {k: v for k, v in out["site_options"]["source"].items() if v == "agent"}
        # looks round L6: the neighbouring houses take the style family's colours, roofs and windows
        out["site"] = S.site_plan(vb, vb["levels"], out["ground_outline"], mode, outlines=out["outlines"],
                                  options=dict(out["site_options"], style_family=style_family))
        # 28 Oct 2026 (wenart/blender/grading.py): the site's floors by the style family and its walls in the house's
        # base stone (build_site and the model review's M13 read them)
        from wenart.blender import grading as GR
        out["site"]["style_family"] = style_family
        out["site"]["wall_look"] = GR.wall_look(vb, style_family)
        # 30 Oct 2026 (lesson UL214, user: "columns up to the roof is too thick", then chose slender steel posts): the
        # outdoor spaces' columns in the house's family (slender round steel posts, wenart.levels.columns); the
        # platforms share the spaces' post records (a second pass leaves a slender post as it is)
        from wenart.levels import columns as LC
        site_spaces = [s for s in out["site"].get("outdoor_spaces") or [] if isinstance(s, dict)]
        site_pfs = [p for p in out["site"].get("platforms") or [] if isinstance(p, dict)
                    and (p.get("posts") or p.get("through_posts"))]
        LC.design_columns(site_spaces + site_pfs, style_family)
        seen = set()
        for q in (q for s in site_spaces + site_pfs for q in s.get("posts") or []):
            why = (q.get("adjusted_by_ai") or {}).get("reason") if q.get("finish") == "steel" else None
            if why and why not in seen:                  # each column once (a second round finds it made)
                seen.add(why)
                out["assumed"].append({"object": "site_columns", "field": "column_design", "value": "slender",
                                       "reason": why})
        out["warnings"] += out["site"]["warnings"]
        # 13 Dec 2026 (looks round L3): the one main-facade decision, made once by the site plan (with the outlines)
        # and read by the street, the sun and ``exterior.plan_exterior``
        out["main_facade"] = out["site"].get("main_facade") or S.main_facade(
            vb, vb["levels"], out["site"]["terrain"], out["ground_outline"], out["outlines"])
    out["faces"], warnings = facade_faces(vb, out["outlines"])
    out["warnings"] += warnings
    # 29 Oct 2026 (lesson UL109, user: "There are no chimneys there could be some chimney in the projects"): the
    # chimneys on the roof: every drawn fireplace, stove, flue or boiler room first, else the style family's inferred
    # one over the living room's fireplace wall (wenart/blender/chimney.py); a drawn one left out is a warning
    from wenart.blender import chimney as CH
    try:
        out["chimneys"] = CH.plan(vb, roof, style_family)
    except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError) as exc:
        # a plan that cannot run is listed (Argus reads the warnings, U27 finds the roof without one), never a stop
        out["chimneys"] = {"chimneys": [], "decision": "none", "reason": f"the chimney plan failed: "
                           f"{type(exc).__name__}: {exc}", "family": style_family, "notes": [], "sources": []}
        out["warnings"].append(out["chimneys"]["reason"])
    out["warnings"] += [f"chimney: {n}" for n in out["chimneys"]["notes"] if str(n).startswith("the drawn")]
    if out["whole"]:
        # 25 Oct 2026: the architect's review (wenart/blender/architect.py) asks its questions and fixes the plan
        from wenart.blender import architect as AR
        out["style_family"] = style_family
        # 27 Nov 2026 (round 3b, item 7): the AI architect's own plans keep a stale answer's point for the AI (no fallback)
        out["architect_ai_session"] = bool(building_all.get(AI_SESSION_KEY))
        out["architect"] = AR.review(vb, out)
        # the openings the answers moved, resized or added, as built (the top-down labels draw them there)
        out["architect"]["openings_changed"] = [
            o for o in vb.get("openings") or []
            if any(k in o for k in ("corrected_by_ai", "adjusted_by_ai", "added_by_ai")) and isinstance(
                o.get("corrected_by_ai") or o.get("adjusted_by_ai") or o.get("added_by_ai"), dict)
            and (o.get("corrected_by_ai") or o.get("adjusted_by_ai") or o.get("added_by_ai")).get("by") == "architect"]
    if isinstance(out.get("site"), dict) and out["site"].get("mode") == "full":
        # 1 Nov 2026 (lessons UL248, UL249, user on real04: "too plain front of the house", "Outside areas needs a touch
        # up"): the landscape on the site as the architect left it (its paths in): planted banks and planting steps,
        # beds, edges, planters, lights, a lawn tree (wenart/blender/landscape.py)
        from wenart.blender import copies as CP
        from wenart.blender import landscape as LS
        # the other houses on the plot (their facades and entrances get the same planting)
        out["site"]["copies"] = [{k: c.get(k) for k in ("id", "footprint", "rotation_deg", "translate")}
                                 for c in CP.copies_of(vb) if len(c.get("footprint") or []) >= 3]
        try:
            LS.plan(out["site"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError) as exc:
            why = f"the landscape plan failed: {type(exc).__name__}: {exc}"
            out["site"]["trees"] = [t for t in out["site"].get("trees") or [] if t.get("source") != LS.SOURCE]
            out["site"]["landscape"] = {"error": why, "notes": [why], "banks": [], "beds": [], "planters": [],
                                        "lights": [], "boulders": [], "borders": [], "edges": [], "plants": []}
            out["warnings"].append(why)
    return out


def main(argv: list[str]) -> int:
    import bpy

    from wenart.blender import cameras as cams
    from wenart.blender import common, furniture, lighting, materials, shell
    from wenart.blender import exterior as E
    from wenart.blender import overrides as O
    from wenart.blender import roof as R
    from wenart.blender import site as S
    from wenart.blender.materials import MaterialLibrary
    from wenart.blender.render import configure_device

    args = parse_args(argv)
    t0 = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.lens_mm is not None:
        try:
            cams.check_lens(args.lens_mm)
            if args.camera_policy != "search":
                raise ValueError(f"--lens-mm is for the search policy; the {args.camera_policy} cameras keep "
                                 f"{cams.M5_LENS_MM:g} mm")
        except ValueError as exc:
            print(f"--lens-mm {args.lens_mm:g}: {exc}")
            return 2
    building_all = json.loads(Path(args.building).read_text(encoding="utf-8"))
    if bare_build_flag():
        building_all, left_out, kept = bare_building(building_all)
        print(f"BARE_BUILD: structure check: {left_out} furniture piece(s) and the decor left out, {kept} piece(s) of "
              f"drawn fixed equipment kept ({BARE_ENV})")
    try:
        brief = load_brief_file(args.brief)
    except (OSError, ValueError) as exc:
        print(f"--brief {args.brief}: {exc}")
        return 2
    fp_brief = brief_args(building_all, brief)
    if args.markers:                      # M11 D3: the debug flag turns the stripes on whatever the brief says
        fp_brief["markers_in_final"] = {"value": True, "assumed": False, "flag": "--markers"}
    # Milestone 13: the camera file (the flag, else the environment) and the light levers of this build.
    cameras_from = cameras_from_spec(args.cameras_from, str((building_all.get("project") or {}).get("id") or ""))
    cameras_extra = cameras_extra_flag(args.cameras_extra)
    try:
        levers = lighting.light_levers()
    except ValueError as exc:
        print(f"usage error: {exc}")
        return 2
    fp_args = fingerprint_args(args.building, args.style, args.assets, args.level, args.no_textures,
                               args.preview_samples, args.no_preview, args.no_glb, args.proxies, args.camera_policy,
                               args.lens_mm, args.variant, fp_brief, cameras_from=cameras_from,
                               cameras_extra=cameras_extra)
    fingerprint = build_fingerprint(fp_args)
    markers = bool(fp_brief["markers_in_final"]["value"])
    materials.set_markers(markers)
    if building_all.get("status") != "ok":
        print(f"building status is {building_all.get('status')!r}: nothing to build (needs review first)")
        return 2
    camera_file = camera_file_record(cameras_from)
    replay = {"plans": [], "dropped": [], "fingerprint": None, "policy": None}
    if camera_file is not None:
        if camera_file.get("missing"):
            print(f"--cameras-from {cameras_from}: no such file; the camera search runs for every room")
        else:
            replay = cams.replay_cameras(json.loads(Path(cameras_from).read_text(encoding="utf-8")))
            if not replay["plans"]:
                print(f"--cameras-from {cameras_from}: no camera records in the file; the camera search runs for "
                      f"every room")
            else:
                print(f"--cameras-from {cameras_from}: {len(replay['plans'])} cameras replayed "
                      f"({len(replay['dropped'])} records dropped); the search runs for the rooms without one"
                      + (" and for every room as extra cameras (--cameras-extra)" if cameras_extra else ""))
    print(f"LIGHT_VARIANT build={levers['variant'] or 'none'} sun_wm2={levers['sun_wm2']} ev_cap={levers['ev_cap']} "
          f"rig={levers['rig']} shell={levers['shell']}")
    # 2 Nov 2026 (user OK: "implement the optimizations 1-3"): the default search of this building is kept beside it
    # (SEED_FILE); a later build of the same building (the agent's rounds, the final round) starts from it
    seed_path = Path(args.building).with_name(SEED_FILE)
    # 27 Nov 2026 (round 3b, item 1): the replay gate's answer-free default chains are kept beside the building too
    global RAISED_PATH
    RAISED_PATH = Path(args.building).with_name(RAISED_FILE)
    skey = seed_key(building_all, brief, args.variant, style_family_of(args.style))
    seed = None if building_all.get("architect_defaults") else load_seed(seed_path, skey)
    building_prep = dict(building_all, architect_defaults=seed["defaults"],
                         architect_refused_defaults=seed.get("refused") or {}) if seed else building_all
    if seed:
        print(f"architect seed: {len(seed['defaults'])} default(s) from {seed_path.name}")
    t_prep = time.time()
    try:
        prep = prepare(building_prep, args.variant, brief, style_family=style_family_of(args.style))
    except KeyError as exc:
        print(f"--variant {args.variant}: {exc}")
        return 2
    print(f"PREPARE {time.time() - t_prep:.1f} s (the plan: the replay gate, the default search)")   # round 5c-A
    if seed is None and prep.get("architect_defaults") is not None:
        save_seed(seed_path, skey, prep.get("architect_defaults") or {}, prep.get("architect_refused_defaults") or {})
    building = prep["building"]
    whole = prep["whole"]
    views = prep["views"]
    # A build killed half-way must never look finished to `cli build --reuse`:
    # the manifest of the previous build goes first and is written last.
    (out / "scene_manifest.json").unlink(missing_ok=True)
    warnings: list[str] = list(building_all.get("warnings", [])) + prep["warnings"] + list(views["warnings"])
    assumed: list[dict] = list(prep["assumed"])
    if materials.VOCABULARY_IMPORT_ERROR:
        _loud(f"style vocabulary not importable ({materials.VOCABULARY_IMPORT_ERROR}): "
              "flat colours from the local table of materials.py", warnings)
    style, style_path = load_style(args.style, warnings, assumed)
    # Milestone 11 (docs/milestone11.md §17.3): the agent's material slots and sun over the style; the sun of an
    # exterior view from the main facade's side when the north is unknown (§4.1 X7)
    agent_materials = O.materials_of(building_all)
    style, applied = O.apply_style(style, agent_materials)
    style, sun_applied = O.apply_sun(style, building_all)
    if prep["overrides_applied"] is not None:
        prep["overrides_applied"]["materials"] += applied
        prep["overrides_applied"]["sun"] = sun_applied
    if whole and facade_sun_applies(sun_applied):
        style, sun_rule = sun_from_main_facade(style, main_facade_of(prep), building)
        if sun_rule:
            assumed.append({"object": "sun", "field": "azimuth_deg", "value": sun_rule["azimuth_deg"],
                            "reason": sun_rule["reason"]})
    sunny_log: dict = {}
    if whole:
        # looks round L5: the sun stands 30-50 degrees up where the brief named no mood (a sun that models a facade)
        style, elev_rec = apply_sun_elevation(style, sun_applied)
        if elev_rec is not None:
            sunny_log["elevation"] = elev_rec
            if elev_rec["changed"]:
                assumed.append({"object": "sun", "field": "elevation_deg", "value": elev_rec["elevation_deg"],
                                "reason": elev_rec["reason"]})
    # 29 Oct 2026 (lessons UL116, UL117, UL120, UL122, UL125): the doors' sizes by role and family, the see-through
    # wardrobes and walk-in dressing rooms, then every door's leaf (open by default), before any geometry is made
    doors = doors_as_designed(building, style, replay["plans"])
    assumed.extend(doors["assumed"])
    warnings.extend(doors["warnings"])
    # 30 Oct 2026 (real04 run 201533: every flush plate inside its wall): the made-to-measure bath pieces' backs on
    # their walls' faces, for a building planned before the layout stage did it (idempotent)
    from wenart.blender import bath_parts as BT
    for rec in BT.seat_on_walls(building):
        assumed.append({"object": f"furn_{rec['id']}", "field": "wall_gap_m", "value": rec["gap_m"],
                        "reason": rec["reason"], "parent": rec["id"], "kind": "bath_details"})
    textures, hdris, refused = load_assets(args.assets, args.no_textures, warnings)
    hdri = hdri_file(hdris, args.assets, style)
    if (style.get("lighting") or {}).get("hdri") and hdri is None and not args.no_textures:
        warnings.append(f"HDRI {style['lighting'].get('hdri')} not available: physical sky used")

    levels = [lv for lv in building["levels"] if args.level is None or lv["id"] == args.level]
    if not levels:
        print(f"no level {args.level!r} in {args.building}")
        return 2

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = building["project"]["id"]
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    # Milestone 13 (T6): the vegetation module (leaf atlases, Poly Haven hero models, grass clumps) finds the assets
    # folder through WENART_ASSETS first, then this scene property: the build's own --assets stands in for a job
    # that exports no WENART_ASSETS (scripts/jobs/full.sh does). Recorded in the manifest's site block (assets).
    from wenart.blender import vegetation as VG
    if args.assets:
        scene["wenart_assets_dir"] = str(args.assets)
    assets_record = assets_dir_record(os.environ.get("WENART_ASSETS"), args.assets, VG.assets_dir())
    library = MaterialLibrary(textures, args.assets, use_textures=not args.no_textures, refused=refused, style=style,
                              levers=levers)

    manifest_objects: list[dict] = []
    pass_indices: dict[str, int] = {}
    camera_plans: list[dict] = []
    checks: dict = {"door_rays": []}
    level_collections = {}
    furniture_summary = {"pieces": 0, "by_method": {}, "fallbacks": [], "proxies": 0, "decor": 0,
                         "proxies_forced": bool(args.proxies), "not_built": [], "stairs": [], "decor_skipped": []}
    # 30 Oct 2026 (lessons UL134, UL139): every wall item clear of the openings the build cuts (the architect's
    # windows come after the decor stage), of the other wall items and of what stands in front of its wall
    wall_items_info = clear_wall_items(building, assumed, warnings)
    loose_furniture = furniture_building(building)            # stairs are built with the shell
    # 29 Oct 2026 (UL106): the style's plank floor laid in herringbone or chevron in its rooms (room["floor_pattern"],
    # read by shell.floor_style; the building as built keeps it)
    from wenart.blender import ceiling_beams as CB
    from wenart.blender import feature_walls as FW
    from wenart.blender import parquet as PQ
    from wenart.blender import wall_plates as WP
    assumed.extend(PQ.annotate(building, style))
    plates_info: dict = {}                                    # 29 Oct 2026 (UL112): the wall plates per level
    rooms_without_view: list[dict] = []                       # Milestone 7 §6.2: empty rooms the cameras skip
    cameras_dropped: list[dict] = []                          # Milestone 10: exterior views no place worked for
    looks = E.resolve_looks(building, style, brief) if whole else None
    looks, applied = O.apply_looks(looks, agent_materials)
    if prep["overrides_applied"] is not None:
        prep["overrides_applied"]["materials"] += applied
    for slot, look in (looks or {}).items():
        warnings.extend(look.get("warnings") or [])
        if look.get("assumed") and slot in E.EXTERIOR_SLOTS:
            assumed.append({"object": "exterior", "field": slot, "value": look["material"], "reason": look["reason"]})
    if whole and looks and (looks.get("facade") or {}).get("scheme"):
        # The facade scheme of the style family (user request of 24 Oct 2026): base and accent claddings where no
        # drawing and no brief name the facade, after the drawn parts.
        from wenart.blender import facade as FA

        scheme = FA.scheme_faces(building, style, levels, prep["outlines"])
        # 13 Dec 2026 (looks round L4): the top storey's own cladding follows its volume; the decision is logged either way
        upper = FA.upper_storey(building, FA.scheme_of(style), sorted(levels, key=lambda lv: float(lv["elevation"])),
                                prep["outlines"])
        if upper is not None and not upper["clad"]:
            assumed.append({"object": upper["level_id"], "field": "facade_upper_storey", "value": "same as below",
                            "reason": upper["reason"], "rule": "facade_upper_storey", "same_as": upper["same_as"]})
        mapped, scheme_warnings = facade_faces(dict(building, facade={"faces": scheme}), prep["outlines"])
        warnings.extend(scheme_warnings)
        for wid, faces in mapped.items():
            prep["faces"].setdefault(wid, []).extend(faces)
        for face in scheme:
            assumed.append({"object": face.get("wall_id") or face.get("level_id"), "field": "facade_scheme",
                            "value": face["material"], "reason": face["reason"]})
    if whole and looks:
        # 1 Nov 2026 (lesson UL235, "this was nice wall it can be used all around the same floor"): a cladding the
        # facade puts on some outside walls of a floor (an inferred face, or the plinth rising from the ground to the
        # floor above on a sloped site) goes on every outside wall of that floor
        from wenart.blender import facade as FA

        site_plan = prep["site"] or {}
        stretches = FA.plinth_storeys(building, levels, prep["outlines"], prep["ground_outline"],
                                      site_plan.get("terrain"), site_plan.get("wells") or [])
        storey, records = FA.storey_claddings(building, levels, prep["outlines"], prep["faces"], stretches,
                                              FA.plinth_look(style, looks), looks.get("facade"))
        mapped, storey_warnings = facade_faces(dict(building, facade={"faces": storey}), prep["outlines"])
        warnings.extend(storey_warnings)
        for wid, faces in mapped.items():
            prep["faces"].setdefault(wid, []).extend(faces)
        for rec in records:
            assumed.append({"object": rec["level_id"], "field": "facade_scheme", "value": rec["material"],
                            "reason": rec["reason"], "kind": "storey_cladding", "parent": rec["level_id"],
                            "walls": rec["walls"], "seen_on": rec["seen_on"]})
    lib_openings = library_openings(building, levels, prep, brief, warnings, assets_dir=args.assets, style=style,
                                    assumed=assumed) if whole else {}
    geo_cache: dict = {}
    slabs = prep["slabs"]
    roof = prep["roof"]
    render_rooms = set(views["rooms"])
    room_levels = {r["id"]: r["level_id"] for r in building["rooms"]}
    # 2 Nov 2026 (real10): the typical floors whose furniture objects their copies duplicate (typical_copies.py)
    from wenart.blender import typical_copies as TC
    typical_bases = set((prep.get("typical_copies") or {}).values())
    typical_src: dict = {}
    for skip in views["skipped"]:
        if room_levels.get(skip["room_id"]) in {lv["id"] for lv in levels}:
            rooms_without_view.append({"room_id": skip["room_id"], "level_id": room_levels[skip["room_id"]],
                                       "reason": skip["reason"],
                                       **({"same_as": skip["same_as"]} if skip.get("same_as") else {}),
                                       **({"twin_of": skip["twin_of"]} if skip.get("twin_of") else {})})
    outside = {"sills": 0, "railings": 0, "frames_outside": 0, "sills_left_out": 0}

    # pod P8 (11 Oct 2026): real03's build took 446 s, P5's 232 s, and the manifest could not say where: the time of
    # each phase (summed over the levels) goes to ``phase_seconds``
    phases: dict = {}
    mark = [t0]                                    # "setup": reading, assets, styles, scene reset

    def lap(name: str) -> None:
        now = time.time()
        phases[name] = round(phases.get(name, 0.0) + now - mark[0], 2)
        mark[0] = now

    lap("setup")
    for level in levels:
        col = common.get_or_make_collection(f"level_{level['id']}")
        level_collections[level["id"]] = col
        under = slabs["by_level"][level["id"]]["under"] if slabs else None
        above = slabs["by_level"][level["id"]]["above"] if slabs else None
        arrives = bool(above and above["voids"])
        stairs = shell.plan_stairs(building, level, slab_void=arrives)
        wall_whole = None
        if whole:
            roof_cut = R.wall_cut(roof, [w for w in building["walls"] if w["level_id"] == level["id"]]) \
                if roof and roof["over_level_id"] == level["id"] else None
            if roof_cut is not None:          # walls under a roof terrace end at the parapet (§1.6b row 13)
                roof_cut["parapets"] = R.parapet_cuts(roof, building, level)
            wall_whole = {"slab_above": above, "looks": looks, "outline": prep["outlines"].get(level["id"]),
                          "faces": prep["faces"], "open_rooms": prep["open_rooms"], "roof_cut": roof_cut}
            warnings.extend(openings_through_roof(building, level, wall_whole["roof_cut"]))
            warnings.extend(pieces_above_ceiling(building, level))
        lap("setup")
        level_furniture = loose_furniture
        fit_not_built: list[dict] = []
        if whole and level.get("ceiling_planes"):     # decor under the roof stays inside it
            decor, fit_warnings, fit_not_built = decor_under_roof(loose_furniture, level)
            level_furniture = dict(loose_furniture, decor=decor)
            warnings.extend(fit_warnings)
            furniture_summary["not_built"].extend(fit_not_built)
        # 29 Oct 2026 (UL126, user: "You can leave the right door open and show the dressing room"): the level's
        # cameras are planned (pure, on the building) before its doors are built, so a door a view sees that leads to
        # a room worth showing opens, its leaf clear of that view (door_states.revise_for_cameras); the camera objects
        # are made after the level's geometry as before.
        # Milestone 13 (K8): the replayed cameras of this level first; the search for the rooms without one (every
        # room with --cameras-extra, those cameras renamed with the suffix EXTRA_CAMERA_SUFFIX).
        level_room_ids = {r["id"] for r in building["rooms"] if r["level_id"] == level["id"]}
        replayed = [p for p in replay["plans"] if p["kind"] == "interior" and p.get("level_id") == level["id"]
                    and p.get("room_id") in render_rooms and p.get("room_id") in level_room_ids]
        covered = cams.replayed_rooms(replayed)
        # fix round after P6b (23 Oct 2026; docs/milestone13.md §7): a replayed camera a piece of this build blocks or
        # contains moves to the nearest free point with the same frame (camsearch.move_blocked_replayed); every build
        # (the agent's previews too), so a piece the agent moves onto a frozen camera is caught by the next build
        for line in replayed_moves(replayed, camera_building(building, fit_not_built)):
            print(f"camera replay: {line}")
        # fix round after P5 (22 Oct 2026): the search sees the decor that is built (camera_building)
        # 2 Nov 2026 (real10: 7 identical floors, one rendered): a level with no room to render needs no search (its
        # plans would all be dropped by the filter below)
        searched = level_room_ids & render_rooms
        plans = [p for p in cams.plan_cameras(camera_building(building, fit_not_built), level["id"],
                                              policy=args.camera_policy, lens_mm=args.lens_mm)
                 if p.get("room_id") in render_rooms] if searched else []
        if covered and not cameras_extra:
            plans = [p for p in plans if p.get("room_id") not in covered]
        elif covered:
            for p in plans:
                if p.get("room_id") in covered:
                    p["name"] = p["name"] + EXTRA_CAMERA_SUFFIX
                    p["extra"] = True
        no_view = [r for r in cams.rooms_without_view(building, level["id"], policy=args.camera_policy)
                   if r.get("room_id") in render_rooms and r.get("room_id") not in covered] if searched else []
        rooms_without_view.extend(no_view)
        warnings.extend(f"{r['room_id']}: no view ({r['reason']})" for r in no_view)
        for plan in plans:
            plan.setdefault("policy", args.camera_policy)
            plan.setdefault("source", "searched")
        # Milestone 11 §17.3: the agent's fixed cameras. Fix round after P4a (17 Oct 2026): applied to the replayed
        # and the searched cameras together (merge_agent_cameras), so a set on a replayed name replaces it
        entries = O.camera_entries(building_all, "interior")
        plans, applied = merge_agent_cameras(replayed, plans, entries, level["id"], level_room_ids, replay)
        if entries:
            prep["overrides_applied"]["cameras"] += applied
            seen_by_search = camera_building(building, fit_not_built)
            # 30 Oct 2026: an agent pose the search's rules refuse takes the nearest searched pose (real04 201533)
            for line in check_agent_interior_plans(plans, seen_by_search):
                print(f"camera agent: {line}")
                warnings.append(f"camera agent: {line}")
            for line in finish_agent_interior_plans(plans, seen_by_search):
                print(f"camera agent: {line}")
        for plan in plans:
            interior_camera_fields(plan, prep["variant"])
        for line in dedupe_camera_names(plans, {p["name"] for p in camera_plans}):
            print(f"camera name: {line}")
            warnings.append(line)
        if doors["states"]:
            from wenart.blender import door_states as DS
            assumed.extend(DS.revise_for_cameras(building, style, plans, level["id"]))
        lap("cameras")
        shell.build_walls(building, level, col, library, style, manifest_objects, assumed, warnings, whole=wall_whole)
        # 15 Dec 2026 (structure round S12): the drawn columns of the level (a wall piece of the same square is left out)
        from wenart.blender import columns as COLS
        COLS.build_columns(building, level, col, library, style, manifest_objects, assumed, warnings, whole=wall_whole)
        lap("walls")
        shell.build_openings(building, level, col, library, style, pass_indices, manifest_objects, assumed, warnings,
                             library_openings=lib_openings, assets_dir=args.assets, geo_cache=geo_cache)
        shell.build_skirting(building, level, col, library, style, manifest_objects, assumed)
        # 29 Oct 2026 (UL106): the fluted panel or wainscot on the accent wall of the bedrooms and living rooms
        fw_plans = FW.build_feature_walls(building, level, col, library, style, manifest_objects, assumed, warnings)
        # 29 Oct 2026 (UL113, G2): exposed timber rafters under the sloped ceilings of the families that show them
        CB.build_ceiling_beams(building, level, col, library, style, manifest_objects, assumed, warnings)
        floor_whole = None
        if whole:
            from wenart.blender import grading as GR
            floor_whole = {"floor_voids": under["voids"] if under else [],
                           "ceiling_voids": above["voids"] if above else None,
                           "ceiling_planes": level.get("ceiling_planes"), "open_rooms": prep["open_rooms"],
                           # 31 Oct 2026: the dormers' ceilings in the rooms under the roof (dormers.py)
                           "ceiling_dormers": level.get("ceiling_dormers"),
                           # 30 Oct 2026 (UL159): the family's terrace floor, never the garden paving
                           "terrace_floor": GR.raised_floor(looks, (style or {}).get("family"))}
        shell.build_floors_ceilings(building, level, col, library, style, manifest_objects, warnings, stairs=stairs,
                                    whole=floor_whole, assumed=assumed)
        if whole and prep["outlines"].get(level["id"]):
            counts = shell.build_outside_details(building, level, col, library, looks, prep["outlines"][level["id"]],
                                                 pass_indices, manifest_objects, assumed, style=style)
            for k, v in counts.items():
                outside[k] += v
        lap("openings_floors_outside")
        if fw_plans:                                  # UL106: wall art on a panel stands off it, never in the slats
            stood, fw_notes = FW.standoff_decor(level_furniture.get("decor") or [], fw_plans)
            level_furniture = dict(level_furniture, decor=stood)
            # (a design detail record names its parent: the decor item, GPU test test_assumed_entries_of_...)
            assumed.extend({"object": line.split(":")[0], "field": "feature_wall_standoff", "value": True,
                            "reason": line, "kind": "decor", "parent": line.split(":")[0].split()[-1]}
                           for line in fw_notes)
        # 2 Nov 2026 (real10; wenart/blender/typical_copies.py): a typical floor's furniture in its own collection, its
        # copies (furnished as it by prepare_once) as linked duplicates of those objects
        copy_src = typical_src.get((prep.get("typical_copies") or {}).get(level["id"]) or "")
        copied = None
        if copy_src is not None and not level.get("ceiling_planes") and not copy_src["level"].get("ceiling_planes"):
            try:
                copied = TC.copy_furniture(copy_src, level, col, manifest_objects,
                                           (prep.get("typical_fixed_only") or {}).get(level["id"]))
                print(f"level {level['id']}: {copied['objects']} furniture and decor objects copied from the typical "
                      f"floor {copy_src['level']['id']} (linked duplicates)")
            except Exception as exc:  # noqa: BLE001 - any bpy error: the pieces are built on their own instead
                copied = None
                warnings.append(f"level {level['id']}: the typical floor's furniture could not be copied "
                                f"({type(exc).__name__}: {exc}); built on its own")
        if copied is not None:
            summary = copied["summary"]
        else:
            fcol = common.get_or_make_collection(f"furniture_{level['id']}", parent=col) \
                if level["id"] in typical_bases else col
            first_entry = len(manifest_objects)
            summary = furniture.create_furniture(level_furniture, level, fcol, library, style, args.assets,
                                                 pass_indices, manifest_objects, assumed, warnings,
                                                 use_proxies=args.proxies)
            if level["id"] in typical_bases:
                typical_src[level["id"]] = {"level": level, "collection": fcol, "summary": summary,
                                            "entries": manifest_objects[first_entry:], "scene_report": None}
        add_furniture_summary(furniture_summary, summary)
        if doors["mirrors"]:
            # 29 Oct 2026 (UL125): the walk-in dressing rooms' full-height mirrors (one mesh each)
            from wenart.blender import wardrobe_fronts as WF
            WF.build_mirrors(doors["mirrors"], level, col, furniture._Materials(library, style, []),
                             manifest_objects, assumed)
        lap("furniture")
        # Milestone 12 (docs/milestone12.md §4.6-§4.7, contract §13.3; hook owned by track S): the scene checks S1-S6
        # of this level's built furniture and decor (``summary["objects"]``: {piece or decor id: object}).
        from wenart.blender import scene_checks as SC
        if copied is not None and level["id"] not in (prep.get("typical_fixed_only") or {}):
            # a typical floor's copy: the same meshes one storey up (its report); a copy that keeps only the fixed
            # equipment (R13) is checked on its own objects below
            scene_report = TC.copy_scene_report(copy_src["scene_report"], copy_src["level"]["id"], level["id"])
            SC.write_report(scene_report, out / "checks" / f"scene_{level['id']}.json")
        else:
            scene_report = SC.run_scene_checks(level_furniture, summary.get("objects") or {},
                                               out / "checks" / f"scene_{level['id']}.json")
            if level["id"] in typical_src:
                typical_src[level["id"]]["scene_report"] = scene_report
        furniture_summary.setdefault("scene_checks", {})[level["id"]] = scene_report.get("counts") or {}
        # decor not built (S5 twice), dressed beds; fix round after P3 (16-17 Oct 2026): the pieces built into a
        # kitchen run (a drawn sink in its counter: furniture.built_in_ids), [{id, type, host, reason}]
        for key in ("decor_not_rested", "dressed_beds", "built_in"):
            furniture_summary.setdefault(key, []).extend(summary.get(key) or [])
        if (scene_report.get("counts") or {}).get("failed_build"):
            # a built item failing S5 cannot happen by construction (rest.plan_decor checks it); recorded as a failed
            # build (critical violations in checks/scene_<level>.json, read by the critic), the render goes on
            furniture_summary["scene_checks_failed"] = True
            warnings.append(f"level {level['id']}: scene check S5 failed for a built decor item; see "
                            f"checks/scene_{level['id']}.json")
        lap("scene_checks")
        # Milestone 11 (docs/milestone11.md §1.3 M2): the kitchens' tiled splashback behind the counter runs
        splash = shell.build_splashbacks(building, level, col, library, style, manifest_objects, assumed)
        furniture_summary["splashbacks"] = furniture_summary.get("splashbacks", 0) + splash
        # 28 Oct 2026: the floor's openings and the slab's above shape the stair's guards and structure
        add_furniture_summary(furniture_summary, shell.build_stairs(building, level, col, library, style, pass_indices,
                                                                    manifest_objects, assumed, warnings, plans=stairs,
                                                                    shaft=not arrives,
                                                                    floor_voids=under["voids"] if under else [],
                                                                    ceiling_voids=above["voids"] if above else None))
        lap("splashbacks_stairs")
        # 29 Oct 2026 (lesson UL112, user: "Also includes some power sockets and light on offs"): a light switch
        # beside every room's door and power sockets where they are used (wenart/blender/wall_plates.py: a pure plan
        # from the walls, openings, built pieces and the level's wall decor, no ray casts), all plates of the level ONE
        # mesh object from vertex / face lists (no operator, modifier or boolean per plate)
        try:
            plate_plan = WP.plan_level(building, level, style, decor=level_furniture.get("decor"))
            WP.build_wall_plates(plate_plan, level, col, library, manifest_objects, assumed)
            plates_info[level["id"]] = WP.summary(plate_plan)
        except (KeyError, TypeError, ValueError, ZeroDivisionError, IndexError, AttributeError) as exc:
            # a plan that cannot run is listed (the model review's M25 finds the rooms without switches), never a stop
            plates_info[level["id"]] = {"error": f"{type(exc).__name__}: {exc}"}
            warnings.append(f"level {level['id']}: the wall plates failed: {type(exc).__name__}: {exc}")
        lap("wall_plates")
        # fix round after P3 (16-17 Oct 2026): every room camera, replayed ones included, carries its room type
        # (wenart_room_type), so render.py puts the views of open-air rooms (terraces) under the exterior world
        check_camera_objects(cams.create_cameras(plans, col, manifest_objects,
                                                 room_types={r["id"]: r.get("room_type") for r in building["rooms"]}),
                             plans)
        camera_plans.extend(plans)
        for plan in plans:
            if plan.get("warning"):
                warnings.append(f"{plan['name']}: {plan['warning']}")
        lap("cameras")
        bpy.context.view_layer.update()
        rays = shell.door_ray_checks(building, level, scene)
        checks["door_rays"].extend(rays)
        for ray in rays:  # a ray through a door centre must cross the wall unhindered
            if ray["hit"]:
                # 26 Oct 2026: name what blocks it; a wall hit is an uncut opening, anything else covers a cut one
                # (real06: a splashback over the pass-through o_L0_001; finishes are now cut at openings, split_band)
                what = ("the opening is not cut through its wall" if ray["hit_kind"] in ("wall", None)
                        else f"a {ray['hit_kind']} covers the opening")
                warnings.append(f"{ray['opening_id']}: door ray hits {ray['hit_object']} ({ray['hit_kind']}); {what}")
        if level.get("ceiling_height_source") == "assumed_default":
            assumed.append({"object": f"level_{level['id']}", "field": "ceiling_height",
                            "value": level["ceiling_height"], "reason": "building JSON: assumed_default"})
        add_room_ids(manifest_objects, cams.opening_rooms(building, level["id"]), level["id"])
        lap("door_rays")

    whole_info = None
    extra_collections = []
    if whole:
        whole_info = {"slabs": [], "roof": None, "site": None, "outside": outside, "exterior_cameras": None}
        built_ids = {lv["id"] for lv in levels}
        if slabs:
            plan = dict(slabs, slabs=[s for s in slabs["slabs"] if s["above_level_id"] in built_ids])
            shell.build_slabs(plan, level_collections, library, style, manifest_objects, assumed)
            # 13 Dec 2026 (looks round L4): the part of a slab no storey above stands on is the lower storey's flat roof:
            # the style's flat covering with a parapet and a coping, not the slab's bare plaster
            from wenart.blender import exposed_roof as XR
            from wenart.blender import facade as FA_
            xr_plan = XR.plan(building, levels, plan, prep["outlines"], platforms=(prep["site"] or {}).get("platforms"),
                              roof=roof)
            gm, gc, _gw = FA_.KIT_LOOKS["gutter"]
            xr_coping = {"material": gm, "colour": gc, "rgb": None, "asset": None, "source": "build", "assumed": True,
                         "reason": "coping of an exposed flat roof: slim anthracite aluminium, like a flat roof's fascia",
                         "evidence": []}
            whole_info["exposed_roofs"] = XR.build(
                xr_plan, level_collections, building, prep["outlines"], flat_covering(looks["roof"]),
                looks.get("facade") if isinstance(looks.get("facade"), dict) else {"material": "render", "colour": "white"},
                xr_coping, lambda look: shell.look_material(library, look), manifest_objects, assumed)
            whole_info["slabs"] = [{"id": s["id"], "z_top": s["z_top"], "thickness": s["thickness"],
                                    "source": s["source"], "openings": len(s["voids"]), "stairs": s["stairs"],
                                    "assumed": s["assumed"]} for s in plan["slabs"]]
        if roof is not None and roof["equations"] and roof["over_level_id"] in built_ids:
            roof_col = common.get_or_make_collection("roof")
            extra_collections.append(roof_col)
            ceiling_style = style.get("ceiling") or {"material": "plaster_white"}
            # fix round after P4b (17 Oct 2026): a flat_cut roof's slab edge and parapet carry the facade look
            covering, fascia, fascia_note = roof_slot_looks(roof, looks)
            mats = [shell.look_material(library, covering),
                    library.get(ceiling_style["material"], ceiling_style.get("asset")),
                    shell.look_material(library, fascia)]
            if fascia_note is not None:
                assumed.append(fascia_note)
            end_look = looks.get("facade") if isinstance(looks.get("facade"), dict) else None
            R.build_roof(roof, roof_col, mats, manifest_objects, assumed,
                         end_wall_material=shell.look_material(library, end_look) if end_look and roof.get("end_walls") else None)
            # 31 Oct 2026 (user on real04 run 20261030-181158-full: "the door the toilet not making sense at all"): the
            # dormers over the drawn doors and windows the roof left too low (wenart/blender/dormers.py; the roof above
            # is cut where they sit), one object each, kind roof, detail dormer
            from wenart.blender import dormers as DM
            whole_info["dormers"] = DM.build_dormers(roof, roof_col, looks,
                                                     lambda look: shell.look_material(library, look), mats,
                                                     manifest_objects, assumed,
                                                     refused=(prep.get("dormers") or {}).get("refused") or [])
            over = next(lv for lv in levels if lv["id"] == roof["over_level_id"])
            parapets = R.parapet_cuts(roof, building, over)
            for o in roof["openings"]:
                reason = (f"roof terrace {o['id']}: its walls end at a {o['parapet_height']} m parapet "
                          f"({'drawn' if o['parapet_source'] == 'drawn' else 'height assumed'})")
                walls = sorted(w for w, cuts in parapets.items() if any(c["opening_id"] == o["id"] for c in cuts))
                if not walls:
                    warnings.append(f"roof opening {o['id']}: no outer wall runs under it; no parapet")
                elif o["parapet_source"] != "drawn":
                    assumed.append({"object": ",".join(walls), "field": "parapet", "value": o["parapet_height"],
                                    "reason": reason, "parent": str(o.get("room_id") or o["id"]), "kind": "parapet"})
                for w in walls:                       # 30 Nov 2026 (round 5c-A, A3 b): the gable kept over the terrace
                    for c in parapets.get(w) or []:
                        if c["opening_id"] == o["id"] and c.get("gable_from") is not None:
                            assumed.append({"object": w, "field": "gable_closure", "value": c["gable_from"],
                                            "reason": c["gable_reason"], "parent": str(o.get("room_id") or o["id"]),
                                            "kind": "gable_closure"})
            from wenart.blender import details as DT
            terrace_railings(roof, building, over, parapets, roof_col, library, manifest_objects, assumed,
                             kind=DT.balustrade_kind(style))
            # 29 Oct 2026 (lesson UL109): the chimneys of the plan on the roof (kind roof, detail chimney; their
            # records are what the model review's M24 and Argus U27 measure)
            from wenart.blender import chimney as CH
            whole_info["chimneys"] = CH.build_chimneys(prep.get("chimneys"), roof, roof_col, looks,
                                                       lambda look: shell.look_material(library, look),
                                                       manifest_objects, assumed)
            whole_info["roof"] = {"type": roof["type"], "planes_source": roof["planes_source"],
                                  "planes": roof["planes"], "derived_check": roof["derived_check"],
                                  "knee_wall_check": roof.get("knee_wall_check"), "profile": roof.get("profile"),
                                  "section_fit": roof.get("section_fit"),
                                  "follows_section": bool(roof.get("follows_section")),
                                  "eaves_z": roof["eaves_z"], "ridge_z": roof["ridge_z"], "thickness": roof["thickness"],
                                  "openings": [o["id"] for o in roof["openings"]], "parapets": parapets,
                                  "flat_assumed": not isinstance(building.get("roof"), dict),
                                  "notes": roof["notes"], "assumed": roof["assumed"]}
        if prep["site"] is not None:
            site_col = common.get_or_make_collection("site")
            extra_collections.append(site_col)
            from wenart.blender import details as DT
            prep["site"]["balustrade"] = DT.balustrade_kind(style)
            whole_info["site"] = S.build_site(prep["site"], site_col, looks,
                                              lambda look: shell.look_material(library, look), manifest_objects,
                                              assumed, glass=library.thin_glass())
        if prep["outlines"]:                           # Milestone 11 E10: plinth, slab bands, coping, surrounds
            from wenart.blender import facade as FA
            fac_col = common.get_or_make_collection("facade_details")
            extra_collections.append(fac_col)
            fplan = FA.articulation_plan(building, levels, prep["outlines"], prep["ground_outline"],
                                         (prep["site"] or {}).get("terrain"), roof, style, looks,
                                         (prep["site"] or {}).get("wells") or [],
                                         (prep["site"] or {}).get("platforms"))
            whole_info["facade_details"] = FA.build_articulation(fplan, fac_col,
                                                                 lambda look: library.thin_glass()
                                                                 if look.get("material") == "glass_guard"
                                                                 else shell.look_material(library, look),
                                                                 manifest_objects, assumed)
            if prep.get("architect") is not None:          # 25 Oct 2026: the architect's question about the rain
                from wenart.blender import architect as AR
                changed = prep["architect"].get("openings_changed")
                prep["architect"] = AR.summary([q for q in prep["architect"]["questions"] if q["id"] != "A1"]
                                               + [AR.drainage_answer(fplan.get("kit"), fplan.get("boxes") or [])],
                                               prep["architect"].get("applied"))
                prep["architect"]["openings_changed"] = changed
        # 11 Oct 2026 (real04): every other building on the plot, an instance of this one (wenart/blender/copies.py)
        from wenart.blender import copies as CP
        if CP.copies_of(building):
            copy_col = common.get_or_make_collection("building_copies")
            extra_collections.append(copy_col)            # hidden in the top-down previews like the roof
            built_cols = list(level_collections.values()) + [c for c in extra_collections
                                                              if c.name in ("roof", "facade_details")]
            whole_info["copies"] = CP.place_copies(building, built_cols, copy_col, manifest_objects, assumed)
        whole_info["terraces"] = prep["terraces"]
        whole_info["openings_clipped"] = prep["clips"]
        whole_info["main_facade"] = prep.get("main_facade")
        dropped = []
        if views["exterior"]:
            ext_col = common.get_or_make_collection("exterior")
            extra_collections.append(ext_col)
            model = E.build_model(building, levels, roof, prep["site"])
            # Milestone 13 (K8): the replayed exterior cameras stand in for the planned set (both with --cameras-extra)
            ext_replayed = [p for p in replay["plans"] if p["kind"] == "exterior"]
            # T5 review (15 Oct 2026): E.create_cameras aims an exterior camera at its target (exterior.py, T6);
            # a rotation-only record cannot be replayed there and is dropped with the reason (none in the M11 runs).
            for p in [p for p in ext_replayed if p.get("target") is None]:
                replay["dropped"].append({"name": p["name"], "reason": "exterior record without a target: the "
                                                                         "exterior camera needs one"})
                warnings.append(f"{p['name']}: replayed exterior camera dropped (no target in the record)")
            ext_replayed = [p for p in ext_replayed if p.get("target") is not None]
            # fix round part 2 (17 Oct 2026): a replayed aerial without sky keeps its target and distance, re-pitched
            # so the horizon is in its frame (CLAUDE.md: the sky, the sun and the horizon are always in the image)
            for name in repitch_replayed_aerials(ext_replayed):
                rp = next(p for p in ext_replayed if p["name"] == name)["replay"]
                warnings.append(f"{name}: replayed aerial re-pitched from {-rp['pitch_deg_old']:.1f} to "
                                f"{-rp['pitch_deg']:.1f} degrees down at {rp['lens_mm']:g} mm (its horizon lay at "
                                f"{rp['horizon_frac_old']:.2f} of the frame height, now {rp['horizon_frac']:.2f})")
            for p in ext_replayed:
                p.setdefault("view", None)
                p.setdefault("variant", prep["variant"])
                p.setdefault("sides", [])
                p.setdefault("region_id", None)
                p.setdefault("dropped_reason", None)
            if ext_replayed and not cameras_extra:
                ext_plans, dropped = [], []
            else:
                # looks round L2 (13 Dec 2026): the set is chosen with the sun the build lights the scene with, and on
                # the main facade the sun was turned to (one main facade for the sun and the views)
                ext_sun = exterior_sun_of(style, building)
                ext_sun_log: dict = {}
                ext_plans, dropped = E.plan_exterior(model, building, levels, (prep["site"] or {}).get("plot") or [],
                                                     variant=prep["variant"], sun=ext_sun,
                                                     main=main_facade_of(prep), log=ext_sun_log,
                                                     daylight=daylight_plan_input(style, building, sun_applied))
                if ext_sun_log:
                    from wenart.schema import contracts as K
                    K.enforce(K.check_exterior_sun(ext_sun_log), "exterior_sun")
                    for d in dropped:           # looks round L9: the best hour a slot lost to shade was tried at
                        if d.get("best_hour_tried") is not None:
                            K.enforce(K.check_best_hour_tried(d["best_hour_tried"], f"{d['name']} best_hour_tried"), "dropped exterior view")
                    for p in ext_plans:         # looks round L9: the hour the planner chose is read by apply_daylight
                        if p.get("sun_hour"):
                            K.enforce(K.check_sun_hour(p["sun_hour"], f"{p['name']} sun_hour"), "exterior view sun_hour")
                    whole_info["exterior_sun"] = ext_sun_log
                    for name, text in ext_sun_log["kept"].items():
                        if text.startswith(("replaces", "kept")):
                            warnings.append(f"{name}: exterior view chosen with the sun: {text}")
                    warnings.extend(f"exterior views and the sun: {t}" for t in ext_sun_log.get("notes") or [])
                    print(f"EXTERIOR_SUN azimuth {ext_sun_log['sun']['azimuth_deg']:g} deg, main facade "
                          f"{ext_sun_log['main_facade']['axis']}: {len(ext_sun_log['kept'])} view(s) kept, "
                          f"{len(ext_sun_log['replaced'])} replaced, {ext_sun_log['shaded_views']} shaded; "
                          f"{ext_sun_log['candidates_planned']} candidate(s) planned in {ext_sun_log['elapsed_s']:g} s",
                          flush=True)
                    for line in exterior_hour_lines(ext_sun_log.get("daylight")):
                        print(line, flush=True)
                if ext_replayed:
                    for p in ext_plans:
                        p["name"] = p["name"] + EXTRA_CAMERA_SUFFIX
                        p["extra"] = True
            for p in ext_plans:
                p.setdefault("source", "searched")
            # Milestone 11 §17.3: the agent's fixed exterior cameras. Fix round after P4a (17 Oct 2026): applied to the
            # replayed and the planned set together (merge_agent_cameras): P4a's three "set ext_6" went to an empty
            # planned set, added a second ext_6 and Blender rendered the agent's pose as ext_6.001
            entries = O.camera_entries(building_all, "exterior")
            ext_plans, applied = merge_agent_cameras(ext_replayed, ext_plans, entries, replay=replay)
            if entries:
                north, src = S.north_deg(building)
                ext_points = E.building_points(model)        # fix round after P6a: the agent plans' frame
                lines = finish_agent_exterior_plans(
                    ext_plans, prep["variant"], geom_centre(model.outline), north, not src.startswith("assumed"),
                    visible=lambda p: E.visible_openings(model, building, levels, p["position"], p["target"],
                                                         p["lens_mm"], 0.0),
                    entrances=(building.get("site") or {}).get("entrances"),
                    frame=lambda p: E.frame_check(model, p["position"], p["target"], float(p["lens_mm"]), ext_points,
                                                  float(p.get("shift_y") or 0.0)))
                for line in lines:
                    print(f"agent camera: {line}")
                    warnings.append(line)
                prep["overrides_applied"]["cameras"] += applied
            for line in dedupe_camera_names(ext_plans, {p["name"] for p in camera_plans}):
                print(f"camera name: {line}")
                warnings.append(line)
            if ext_plans:
                # looks round L5: how the sun stands on the facades each view shows; turned where none is modelled
                style, sunny_rec = apply_sun_modelling(model, ext_plans, style, building, sun_applied)
                sunny_log.update({k: v for k, v in sunny_rec.items()})
                if sunny_rec["turn"]["accepted"]:
                    if whole_info.get("exterior_sun"):
                        from wenart.schema import contracts as K
                        K.enforce(K.check_exterior_sun(update_exterior_sun_log(whole_info["exterior_sun"], sunny_rec, ext_plans)),
                                  "exterior_sun after the sun's turn")
                    assumed.append({"object": "sun", "field": "azimuth_deg", "value": sunny_rec["sun"]["azimuth_deg"],
                                    "reason": sunny_rec["turn"]["reason"]})
                if not sunny_rec["ok_views"]:
                    warnings.append(f"exterior light: {sunny_rec['turn']['reason']}")
                # looks round L7: the hour of day per view (the sun path of the drawn north), checked on the model
                sunny_log["daylight"] = apply_daylight(model, ext_plans, style, building, sun_applied, sunny_rec)
                for line in daylight_lines(sunny_log["daylight"]):
                    print(line, flush=True)
                warnings.extend(daylight_warnings(sunny_log["daylight"]))
                print(f"EXTERIOR_SUN_MODELLING {len(sunny_rec['ok_views'])} of {len(sunny_rec['views'])} view(s) show a "
                      f"facade the sun models; turn: {sunny_rec['turn']['reason']}", flush=True)
            created = E.create_cameras(ext_plans, ext_col, manifest_objects)
            check_camera_objects(created, ext_plans)
            for p, ob in zip(ext_plans, created):      # each camera's source, as for the interior cameras
                ob["wenart_camera_source"] = p.get("source") or "searched"
            camera_plans.extend(ext_plans)
            for d in dropped:
                warnings.append(f"{d['name']}: exterior view dropped ({d['dropped_reason']})")
            for p in ext_plans:
                if p.get("warning"):
                    warnings.append(f"{p['name']}: {p['warning']}")
        cameras_dropped.extend(dropped)
        from wenart.schema import contracts as K
        K.enforce(K.check_exterior_light(sunny_log), "exterior_light")     # looks round L5: checked where it is written (review pass 2)
        whole_info["exterior_light"] = sunny_log           # looks round L5: the sun on the seen facades (inferred)
        whole_info["exterior_cameras"] = {"planned": [p["name"] for p in camera_plans if p.get("kind") == E.KIND],
                                          "dropped": [d["name"] for d in dropped], "reason": views["exterior_reason"],
                                          "from": views["exterior_from"]}
        # looks round L8 (15 Dec 2026): a view that only an inferred neighbouring house refused changed that house
        # (exterior.relax_neighbours, in the site plan's records): the object built before the planning is built again
        relaxed_nb = ((prep["site"] or {}).get("neighbour_houses") or {}).get("relaxed")
        if relaxed_nb and whole_info.get("site"):
            S.rebuild_neighbour_object(prep["site"], site_col, lambda look: shell.look_material(library, look),
                                       manifest_objects, assumed, whole_info["site"], glass=library.thin_glass())
            for rec in relaxed_nb:
                warnings.append(f"neighbouring house changed for an exterior view: {rec['reason']}")
            # review pass 1 (F7): the relaxed street goes into the built building, so the CPU models made after the build
            # (exterior checks, agent tools, critic) read it (``site.apply_neighbour_relax`` in ``site_plan``)
            stored = S.neighbour_relax_record(prep["site"]["neighbour_houses"])
            if stored is not None and isinstance(prep.get("building"), dict):
                if not isinstance(prep["building"].get("site"), dict):
                    prep["building"]["site"] = {}
                prep["building"]["site"]["neighbour_houses_relaxed"] = stored
        # review pass 1 (F4): every step tried for a neighbouring house, kept or undone, with the measure after it
        tries = list(getattr(model, "relax_tries", [])) if views["exterior"] else []
        if tries:
            whole_info["exterior_neighbour_tries"] = tries
            for view in sorted({str(t["view"]) for t in tries}):
                mine = [t for t in tries if str(t["view"]) == view]
                warnings.append(f"{view}: {len(mine)} neighbouring-house step(s) tried: " + "; ".join(
                    f"{t['house']} {t['step']} {t['status']}" for t in mine))
        # and the set of exterior views is never cut below ``exterior_views_min`` without a finding that names why
        finding = E.exterior_views_finding(ext_plans, dropped) if views["exterior"] else None
        if finding is not None:
            from wenart.schema import contracts as K
            K.enforce(K.check_exterior_views_finding(finding), "exterior_views_short finding")
            whole_info["exterior_views"] = finding
            warnings.append(f"exterior_views_short: {finding['reason']}")

    # pre-flight of pod P3: a camera record the build did not replay (its room is not a rendered room of this
    # building or level, or the build has no exterior views) is listed with the reason, never lost silently
    unused = unused_replayed(replay["plans"], camera_plans, replay["dropped"])
    replay["dropped"].extend(unused)
    warnings.extend(f"{u['name']}: replayed camera not used ({u['reason']})" for u in unused)
    lap("exterior")
    light_col = common.get_or_make_collection("lighting")
    if whole:
        north, north_source = S.north_deg(building)

        def ceiling_at(level, x, y):
            planes = level.get("ceiling_planes")
            flat = float(level["elevation"]) + float(level["ceiling_height"])
            if planes and level.get("ceiling_dormers"):        # 31 Oct 2026: under a dormer its ceiling (dormers.py)
                from wenart.blender import geom2d as G2
                return min(flat, G2.level_ceiling_z(level, x, y))
            return min([flat] + [a * x + b * y + c for a, b, c in planes or []])

        light_info = lighting.build_lighting(building, levels, style, hdri, light_col, manifest_objects, assumed,
                                             north_deg=north, north_source=north_source, ceiling_at=ceiling_at,
                                             exterior=bool(views["exterior"]), ceiling_voids=ceiling_voids(slabs))
        if north_source.startswith("assumed"):
            assumed.append({"object": "sun", "field": "north_deg", "value": north, "reason": north_source})
    else:
        light_info = lighting.build_lighting(building, levels, style, hdri, light_col, manifest_objects, assumed)
    if light_info.get("world_exterior"):
        # 2 Nov 2026: clouds in the exterior sky, a pure-sky HDRI on camera rays only; the lighting keeps the
        # physical sky (materials.exterior_sky_clouds). A missing file keeps the cloudless sky, with a warning.
        from wenart.blender import materials as M
        sky_choice, sky_file = exterior_sky_file(hdris, args.assets, style)
        light_info["world_exterior"] = M.exterior_sky_clouds(scene, light_info["world_exterior"], sky_file, sky_choice)
        clouds = light_info["world_exterior"]["clouds"]
        if sky_choice.get("hdri") and not clouds["used"] and not args.no_textures:
            warnings.append(f"exterior sky: {clouds['reason']}")
        if whole and sunny_log.get("daylight"):
            # looks round L7: per view the pure skies near its sun, each turned to show its blue part (the HDRI is measured on itself)
            apply_daylight_skies(sunny_log["daylight"], light_info["world_exterior"], sky_choice, hdris, args.assets)
            for line in daylight_lines(sunny_log["daylight"], skies=True):
                print(line, flush=True)
    if whole and light_info.get("world_exterior"):
        # looks round L5: the exterior look's decisions, read back by render.py into each exterior view's manifest entry
        from wenart.schema import contracts as K
        look_rec = exterior_light_record(sunny_log, light_info.get("world_exterior"))
        K.enforce(K.check_exterior_light_record(look_rec), "wenart_exterior_light")
        scene["wenart_exterior_light"] = json.dumps(look_rec, default=str)
    bpy.context.view_layer.update()
    add_box3d(manifest_objects, warnings)
    # fix round after P5 (22 Oct 2026): a searched interior camera whose lens touches a built box (decor, the rig's
    # meshes, furniture) is named with the object; warning only, no camera moves (camsearch.lens_clearance)
    from wenart.blender import camsearch
    warnings.extend(hit["warning"] for hit in camsearch.lens_clearance(camera_plans, manifest_objects))
    mood = (style.get("lighting") or {}).get("mood")
    # render.py reads the mood here to pick the white-balance residual (§2.4).
    scene["wenart_mood"] = str(mood or "")

    lap("lighting")
    previews = {}
    preview_maps = {}
    if not args.no_preview:
        configure_device(scene, "cpu" if os.environ.get("WENART_PREVIEW_CPU") else "auto")
        for level in levels:
            png = out / f"level_{level['id']}_top.png"
            mapping = render_top_down(scene, building, level, level_collections, png, args.preview_samples,
                                      hide_collections=extra_collections)
            if mapping is not None:
                previews[level["id"]] = png.name
                preview_maps[level["id"]] = mapping

    if camera_plans:
        scene.camera = bpy.data.objects.get(camera_plans[0]["name"])
    scene.render.resolution_x, scene.render.resolution_y = cams.RESOLUTION
    scene.render.resolution_percentage = 100

    lap("previews")
    blend = out / "scene.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    lap("save")
    files = {"blend": blend.name}
    realized = None
    if not args.no_glb:
        glb = out / "scene.glb"
        # Milestone 13 (T6): the vegetation instances (leaf cards, grass clumps) reach the .glb only when realized;
        # after the .blend save, so the renders keep the light instances (site.realize_site_instances, polygon cap).
        try:
            realized = S.realize_site_instances()
        except Exception as exc:  # noqa: BLE001 - the glb is still written, with the cores and cards only
            warnings.append(f"vegetation instances not realized for scene.glb: {type(exc).__name__}: {exc}")
        try:
            bpy.ops.export_scene.gltf(filepath=str(glb), export_format="GLB", export_apply=True,
                                      export_extras=True, export_cameras=True, export_lights=True,
                                      export_image_format="JPEG", export_yup=True)
            files["glb"] = glb.name
        except Exception as exc:  # noqa: BLE001 - the export must not break the build
            warnings.append(f"glTF export failed: {exc}")
    lap("glb")
    recolour_parts_of(manifest_objects)          # Milestone 13 (T8 metric 10): recolour.fabric per object
    from wenart.blender import site as _site_check   # looks round L1 (review pass 3): no running index may reach the reserved terrain one
    _site_check.check_running_pass_indices(pass_indices)

    manifest = {
        "schema_version": "0.1",
        "project": building["project"]["id"],
        "building": str(Path(args.building)),
        "style": style_path,
        "style_profile": style,
        "blender_version": bpy.app.version_string,
        "textures_enabled": not args.no_textures,
        "assets_dir": args.assets,
        "levels": [{"id": lv["id"], "label": lv.get("label"), "elevation": lv["elevation"],
                    "ceiling_height": lv["ceiling_height"], "ceiling_height_source": lv.get("ceiling_height_source")}
                   for lv in levels],
        "objects": manifest_objects,
        "camera_policy": args.camera_policy,
        "lens_mm": args.lens_mm,                              # Milestone 8: the brief's lens, None = automatic
        "search_seconds": search_seconds(camera_plans, args.camera_policy),
        "cameras": camera_plans,
        # Milestone 13 (K8): the camera file of the replay and what came of it
        "cameras_from": cameras_from_summary(camera_file, replay, camera_plans, cameras_extra),
        "light_variant": levers["variant"],
        "rooms_without_view": rooms_without_view,
        "materials": library.records,
        "lighting": light_info,
        "pass_index": pass_indices,
        "assumed": assumed,
        "warnings": warnings,
        "checks": checks,
        "previews": previews,
        "preview_maps": preview_maps,
        "wenart_mood": scene["wenart_mood"],
        "build_fingerprint": fingerprint,
        "build_args": fp_args,
        "files": files,
        "furniture": furniture_summary,
        "site": site_manifest_block((whole_info or {}).get("site") or site_summary(building), assets_record, realized),
        "variant": variant_summary(building_all, prep),
        "variants": variants_summary(building_all),
        "whole_building": whole_info,
        # 29 Oct 2026 (UL112): the light switches and sockets per level (counts per room, what found no place)
        "wall_plates": plates_info,
        # 30 Oct 2026 (UL134, UL139): the wall items the build raised, moved or left out (wall_items.resolve)
        "wall_items": wall_items_info,
        # Milestone 10 (docs/milestone10.md §1.6b rows 9, 11, 12): the exterior cameras no place worked for, the
        # resolved outside looks (never written back to the building) and the brief values used.
        "cameras_dropped": cameras_dropped,
        "exterior_looks": looks,
        "brief": prep["brief"],
        # Milestone 11 (docs/milestone11.md §17): D3 (no stripes in the renders unless asked; the items they would
        # mark, for the report and the debug images) and the agent's overrides as the build applied them.
        "markers_in_final": markers,
        "unverified_items": unverified_items(building),
        "agent_overrides": prep.get("overrides_applied"),
        "seconds": round(time.time() - t0, 1),
        "phase_seconds": phases,
        "architect": architect_compact(prep.get("architect")),
        # 25 Oct 2026: the building as built (the architect's answers and the clash moves carried out): the checks
        # and reports that compare with the scene read it (views.scene_building_path)
        "building_built": str(out / BUILT_BUILDING),
    }
    (out / BUILT_BUILDING).write_text(json.dumps(prep["building"], indent=1, ensure_ascii=False,
                                                 default=lambda v: sorted(v) if isinstance(v, set) else str(v)),
                                      encoding="utf-8")
    if whole and not args.level:
        # 30 Nov 2026 (round 5c-A, A1): the plan as built, for the review after the build (cli.refresh_model_review)
        why = save_prep_for_review(out, prep, fingerprint)
        if why:
            print(f"PREP_FOR_REVIEW not kept ({why}): the review after the build plans again")
    (out / "scene_manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    if prep.get("architect") is not None:          # 25 Oct 2026: the architect's review as the architect hands it over
        from wenart.blender import architect as AR
        (out / "architect.md").write_text(AR.report_md(prep["architect"], Path(args.building).parent.name),
                                          encoding="utf-8")
        (out / "architect.json").write_text(json.dumps(prep["architect"], indent=1, ensure_ascii=False),
                                            encoding="utf-8")
    if whole:
        # 26 Oct 2026 (user: "reviewing the 3d model itself could be better ... than individual renders"): every
        # element of the model as built, measured (wenart/blender/model_review.py); the agent's code critic reads
        # the same review each round, the inspector's report lists it
        from wenart.blender import model_review as MR
        try:
            t_review = time.time()
            review = MR.review(prep["building"], manifest, prep)
            (out / MR.REVIEW_JSON).write_text(json.dumps(review, indent=1, ensure_ascii=False), encoding="utf-8")
            (out / MR.REVIEW_MD).write_text(MR.report_md(review, Path(args.building).parent.name), encoding="utf-8")
            print(f"MODEL_REVIEW {sum(1 for f in review['findings'] if f['severity'] == 'critical')} critical, "
                  f"{sum(1 for f in review['findings'] if f['severity'] == 'major')} major in "
                  f"{time.time() - t_review:.1f} s")
        except Exception as exc:  # noqa: BLE001 - the review is a record; it never stops a build
            warnings.append(f"model review failed: {type(exc).__name__}: {exc}")
    kinds = {}
    for o in manifest_objects:
        kinds[o["kind"]] = kinds.get(o["kind"], 0) + 1
    # 29 Oct 2026 (user: "make the pod use the GPU fully"): where the build's furniture time went (the log's tail)
    print("BUILD_PHASES " + json.dumps(phases) + " SLOWEST " + json.dumps(furniture_summary.get("slowest") or []))
    print(f"BUILD_DONE {out} objects={kinds} cameras={len(camera_plans)} furniture={furniture_summary['by_method']} "
          f"decor={furniture_summary['decor']} warnings={len(warnings)} seconds={manifest['seconds']}")
    return 0


BUILT_BUILDING = "building_built.json"

# 30 Nov 2026 (round 5c-A, A1, lesson UL571; real10's structure build on the pod: 1,546 s, of which about 560 s after
# Blender's own build: ``cli.refresh_model_review`` planned the building once more in the pipeline's Python, with no
# seed, no stored answer-free chain and not as the bare building of a structure run, so it reviewed another plan than
# the one built): the build keeps the plan it built (the same ``prep`` its own model review reads, after the build's
# door, decor and wall-item passes) beside the scene manifest, under the build's fingerprint; the review after the
# build reads it and plans again only when it is missing, from another build or unreadable (said in the review). The
# file is the review's input only: the refresh deletes it after reading it.
PREP_FILE = "prep_for_review.pkl"
PREP_PICKLE_PROTOCOL = 4                  # Blender's Python and the pipeline's may differ in their minor version


def shapely_available() -> bool:
    """True when this Python plans with shapely. Round 5c-A review (m4, lesson UL576): several plan steps take another
    route without shapely (light wells, unions), so a plan kept by a Blender without it is not the plan the pipeline's
    Python would make: the kept plan records it and the review plans again when it differs."""
    try:
        import shapely  # noqa: F401
    except ImportError:
        return False
    return True


def save_prep_for_review(out: Path, prep: dict, fingerprint: str) -> Optional[str]:
    """Keeps ``prep`` (the plan as built) in ``out / PREP_FILE`` under ``fingerprint`` (atomic); None when kept, else
    why not (the file is then absent). Never raises."""
    import pickle

    path = Path(out) / PREP_FILE
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "wb") as fh:
            pickle.dump({"fingerprint": fingerprint, "prep": prep, "shapely": shapely_available()}, fh,
                        protocol=PREP_PICKLE_PROTOCOL)
        os.replace(tmp, path)
        return None
    except Exception as exc:  # noqa: BLE001 - only a shortcut for the review after the build
        for p in (tmp, path):
            try:
                p.unlink()
            except OSError:
                pass
        return f"{type(exc).__name__}: {exc}"


def load_prep_for_review(out: Path, fingerprint: Optional[str], remove: bool = True) -> tuple[Optional[dict], str]:
    """``(prep, how)``: the plan the build in ``out`` kept (``save_prep_for_review``) when its fingerprint is
    ``fingerprint`` (the scene manifest's ``build_fingerprint``), else ``(None, why not)``. ``remove``: the file is
    deleted after reading (whatever it held). Never raises."""
    import pickle

    path = Path(out) / PREP_FILE
    if not path.is_file():
        return None, f"no {PREP_FILE} beside the scene"
    try:
        with open(path, "rb") as fh:
            rec = pickle.load(fh)
    except Exception as exc:  # noqa: BLE001
        rec, why = None, f"{PREP_FILE} unreadable ({type(exc).__name__}: {exc})"
    else:
        why = ""
    finally:
        if remove:
            try:
                path.unlink()
            except OSError:
                pass
    if rec is None:
        return None, why
    if not isinstance(rec, dict) or not isinstance(rec.get("prep"), dict):
        return None, f"{PREP_FILE} holds no plan"
    if not fingerprint or rec.get("fingerprint") != fingerprint:
        return None, f"{PREP_FILE} is of another build (fingerprint {str(rec.get('fingerprint'))[:12]})"
    here = shapely_available()
    if rec.get("shapely") is not here:
        said = {True: "with shapely", False: "without shapely"}.get(rec.get("shapely"), "with no shapely record")
        return None, (f"{PREP_FILE} was planned {said}, this review plans {'with' if here else 'without'} it: planned "
                      f"again")
    return rec["prep"], "the plan the build built (its fingerprint)"


def architect_compact(rec: dict | None) -> dict | None:
    """The architect's review for the scene manifest: without the answers that passed (``architect.json`` keeps
    every answer; a big building has thousands)."""
    if rec is None:
        return None
    from wenart.blender import architect as AR
    return AR.compact(rec)


PITCHED_FASCIA_TYPES = ("gable", "hip", "mansard", "gambrel", "shed", "vault")
PITCHED_FASCIA_REASON = ("pitched roof: the eaves and verge edges are a fascia board in the gutter's {material} (not "
                         "drawn; the roof covering stretched over a 0.2 m edge read as a paper-thin sheet)")
VAULT_COVERING_REASON = ("vault roof: a standing seam metal sheet follows the curve (a tile covering does not bend over a "
                         "barrel; the covering is not drawn)")
FLAT_CUT_FASCIA_REASON = ("flat_cut roof: the slab edge and the {h:.2f} m parapet are walling finished like the "
                          "facade ({material}), with the coping on top, not the roof covering ({covering})")


def terrace_railing_runs(roof: dict, building: dict, level: dict, parapets: dict) -> list[dict]:
    """The railings on the lowered parapets of the roof terraces (pure; 24 Oct 2026): per parapet stretch of an
    opening with a ``guard_height`` over its ``parapet_height`` ``{"opening_id", "p", "q", "z", "height"}`` (the wall's
    centre line, standing on the parapet top, up to the guard height over the terrace floor)."""
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") == level["id"]}
    guards = {o["id"]: o for o in roof.get("openings") or [] if o.get("guard_height")}
    out = []
    for wid, cuts in sorted(parapets.items()):
        w = walls.get(wid)
        for c in cuts:
            o = guards.get(c["opening_id"])
            if w is None or o is None:
                continue
            (x0, y0), (x1, y1) = w["start"][:2], w["end"][:2]
            p = (x0 + (x1 - x0) * c["t0"], y0 + (y1 - y0) * c["t0"])
            q = (x0 + (x1 - x0) * c["t1"], y0 + (y1 - y0) * c["t1"])
            h = float(o["guard_height"]) - float(o["parapet_height"])
            if math.dist(p, q) > 0.3 and h > 0.05:
                out.append({"opening_id": o["id"], "wall_id": wid, "p": p, "q": q, "z": c["z_top"], "height": h})
    return out


def terrace_railings(roof: dict, building: dict, level: dict, parapets: dict, collection, library,
                     manifest_objects: list, assumed: list, kind: str = "glass_channel") -> list:
    """The railing objects of ``terrace_railing_runs`` (bpy): a stone coping on the parapet and a balustrade on it
    (``details.balustrade`` of ``kind``: 25 Oct 2026, user: "better finishes in the fences on top of the parapets"),
    one object per opening (kind ``railing``, assumed; slots metal, glass, coping)."""
    from wenart.blender import common
    from wenart.blender import details as D

    runs = terrace_railing_runs(roof, building, level, parapets)
    walls = {w["id"]: w for w in building.get("walls") or [] if w.get("level_id") == level["id"]}
    made = []
    for oid in sorted({r["opening_id"] for r in runs}):
        parts, slots = [], []
        for r in (x for x in runs if x["opening_id"] == oid):
            width = float((walls.get(r["wall_id"]) or {}).get("thickness") or 0.2)
            cap = D.coping(r["p"], r["q"], r["z"], width)
            z = r["z"] + D.DIMS["coping_t"]
            metal, panes = D.balustrade(r["p"], r["q"], z, max(0.3, r["height"] - D.DIMS["coping_t"]), kind)
            parts += metal + panes + [cap]
            slots += [0] * sum(len(f) for _v, f in metal) + [1] * sum(len(f) for _v, f in panes) + [2] * len(cap[1])
        verts, faces = [], []
        for v, f in parts:
            base = len(verts)
            verts += list(v)
            faces += [[base + i for i in face] for face in f]
        name = f"roof_terrace_railing_{oid}"
        ob = common.new_mesh_object(name, verts, faces, collection=collection, wenart_id=name, kind="railing",
                                    status="assumed", materials=[library.get("steel_brushed"), library.guard_glass(),
                                                                 library.get("concrete_polished")],
                                    face_material_indices=slots)
        reason = (f"roof terrace {oid}: the parapet stops at the eaves line; a {D.DIMS['coping_t']:.2f} m coping on it "
                  f"and a {kind.replace('_', ' ')} balustrade reach the guard height (not drawn; the kind follows the "
                  f"style)")
        manifest_objects.append({"name": ob.name, "wenart_id": name, "kind": "railing", "status": "assumed",
                                 "level_id": level["id"], "element_id": oid, "evidence": [], "material": None,
                                 "textured": False, "pass_index": None, "assumed": {"detail": "terrace_railing",
                                                                                    "reason": reason}})
        assumed.append({"object": ob.name, "field": "terrace_railing", "value": oid, "reason": reason,
                        "parent": str(oid), "kind": "railing"})
        made.append(ob)
    return made


def roof_slot_looks(roof: dict, looks: dict) -> tuple[dict, dict, dict | None]:
    """``(covering, fascia, assumed entry or None)``: the looks of the roof's slot 0 (``roof.SLOT_COVERING``) and slot
    2 (``roof.SLOT_FASCIA``: the eaves fascia, the edges of roof terraces and, on a ``flat_cut`` roof, the slab edge and
    the parapet ring; pure; fix round after P4b, 17 Oct 2026). Pod P4b (real03, a single drawn ground floor): the
    0.30 m parapet and the slab edge under it carried the roof covering (``concrete_tiles``), so the 0.6 m band read
    as a tiled mansard on a flat roof. A ``flat_cut`` roof's fascia slot now takes ``looks["facade"]`` (the parapet is
    a wall; ``facade.py`` adds the coping on top) and the build lists it as assumed with the reason; every other roof
    (real02 pitched, real04 mansard) keeps the roof look on both slots."""
    covering = looks["roof"]
    if (roof.get("kind") == "flat_cut" or (roof.get("type") == "flat" and float(roof.get("parapet") or 0.0) > 0.0)) \
            and isinstance(looks.get("facade"), dict):
        facade = looks["facade"]
        note = {"object": "roof", "field": "parapet_material", "value": facade.get("material"),
                "reason": FLAT_CUT_FASCIA_REASON.format(h=float(roof.get("parapet") or 0.0),
                                                        material=facade.get("material"),
                                                        covering=covering.get("material"))}
        return covering, facade, note
    if roof.get("type") == "vault":
        # round S8 (14 Dec 2026): a vault is covered with a sheet (standing seam metal in the style's roof colour, the
        # drawn covering when one is named), its eaves and verges edged by a fascia in the gutter's look
        from wenart.blender import facade as FA
        if str(covering.get("material") or "") not in FLAT_COVERINGS and covering.get("source") != "documents":
            covering = dict(covering, material="standing_seam", assumed=True, source="build",
                            reason=VAULT_COVERING_REASON)       # review 1 (S1): a drawn covering is never replaced
        material, colour, _why = FA.KIT_LOOKS["gutter"]
        fascia = {"material": material, "colour": colour, "rgb": None, "asset": None, "source": "build",
                  "assumed": True, "reason": PITCHED_FASCIA_REASON.format(material=material), "evidence": []}
        note = {"object": "roof", "field": "fascia_material", "value": material,
                "reason": PITCHED_FASCIA_REASON.format(material=material)}
        return covering, fascia, note
    if roof.get("type") in PITCHED_FASCIA_TYPES:
        # 24 Oct 2026 (real04): the 0.2 m roof edge carried the tile texture stretched over it and read as a paper-thin
        # sheet; a pitched roof's eaves and verges get a fascia board in the gutter's look (facade.KIT_LOOKS)
        from wenart.blender import facade as FA
        material, colour, _why = FA.KIT_LOOKS["gutter"]
        fascia = {"material": material, "colour": colour, "rgb": None, "asset": None, "source": "build",
                  "assumed": True, "reason": PITCHED_FASCIA_REASON.format(material=material), "evidence": []}
        note = {"object": "roof", "field": "fascia_material", "value": material,
                "reason": PITCHED_FASCIA_REASON.format(material=material)}
        return covering, fascia, note
    if roof.get("type") == "flat":
        # 4 Nov 2026 (real07, user: "I did not like these outside details, give some more modern details"): a flat
        # roof wore the style's concrete tiles, its edge a row of tile teeth like a classical dentil course. A flat
        # roof takes a flat covering (gravel on the membrane, unless the style names a flat one) and a slim
        # anthracite aluminium fascia on its edge, the modern coping
        from wenart.blender import facade as FA
        covering = flat_covering(covering)
        material, colour, _why = FA.KIT_LOOKS["gutter"]
        fascia = {"material": material, "colour": colour, "rgb": None, "asset": None, "source": "build",
                  "assumed": True, "reason": FLAT_FASCIA_REASON.format(material=material), "evidence": []}
        note = {"object": "roof", "field": "fascia_material", "value": material,
                "reason": FLAT_FASCIA_REASON.format(material=material)}
        return covering, fascia, note
    return covering, covering, None


def flat_covering(covering: dict) -> dict:
    """The covering of a flat surface: the style's roof look when it is a flat covering, else gravel on the membrane
    (pure; shared by a flat roof and, since looks round L4 of 13 Dec 2026, the exposed flat slab of a set-back storey)."""
    if str((covering or {}).get("material") or "") in FLAT_COVERINGS:
        return covering
    return {"material": "gravel", "colour": "grey", "rgb": None, "asset": None, "source": "build",
            "assumed": True, "reason": FLAT_ROOF_REASON, "evidence": []}


FLAT_COVERINGS = ("gravel", "green_roof", "concrete_exposed", "concrete_polished", "standing_seam", "decking", "paving",
                  "paving_stone", "microcement")
FLAT_ROOF_REASON = "flat roof: gravel on the membrane (a tile covering is for a pitched roof; not drawn)"
FLAT_FASCIA_REASON = ("flat roof: its edge a slim {material} fascia, the modern coping (no tile edge, no dentils; "
                      "not drawn)")


def unused_replayed(plans: list[dict], camera_plans: list[dict], dropped: list[dict] | None = None) -> list[dict]:
    """The replayed camera plans the build did not create (pure; pre-flight of pod P3): ``[{"name", "reason"}]`` for
    every plan of ``plans`` (``cameras.replay_cameras``) whose name is not among ``camera_plans`` and not already in
    ``dropped``: an interior camera whose room is not a rendered room of this build (another room id after a new
    ingest, a twin, a level left out by ``--level``, another variant), an exterior camera of a build without exterior
    views."""
    made = {p.get("name") for p in camera_plans}
    gone = {d.get("name") for d in dropped or []}
    out = []
    for p in plans or []:
        name = p.get("name")
        if name in made or name in gone:
            continue
        if p.get("kind") == "exterior":
            reason = "the build has no exterior views to replay it into"
        else:
            reason = (f"room {p.get('room_id')} on level {p.get('level_id')} is not a rendered room of this build "
                      f"(not in the building, a twin, another level or variant); the search covers this build's "
                      f"rendered rooms without a replayed camera")
        out.append({"name": name, "reason": reason})
    return out


REPITCH_REASON = ("CLAUDE.md: the sky, the sun and the horizon are always in the image; the replayed aerial's horizon "
                  "lay at {old:.2f} of the frame height (at or above its top: no sky), so it is re-pitched about its "
                  "target at the same distance to the planner's aerial pitch (exterior.AERIAL_HORIZON_FRAC, lens at "
                  "most exterior.AERIAL_LENS_MM); the lead's decision of 17 Oct 2026 (fix round part 2)")


def _down_pitch_deg(position, target) -> float:
    """The downward pitch of a camera at ``position`` aimed at ``target`` in degrees (pure; positive = down)."""
    dx, dy, dz = (float(target[k]) - float(position[k]) for k in range(3))
    return math.degrees(math.atan2(-dz, math.hypot(dx, dy)))


def repitch_replayed_aerials(plans: list[dict]) -> list[str]:
    """Re-pitch the replayed aerials without sky (pure; fix round part 2, 17 Oct 2026; the lead's decision): every
    exterior plan of view ``aerial`` with a target that is not the site view (``site_view``) and whose horizon lies
    at or above the top of its frame (``copies.horizon_fraction`` of its downward pitch, lens, sensor and aspect, less
    its vertical shift, >= 1) keeps its target and its distance to it and its compass direction; its pitch becomes
    ``copies.pitch_for_horizon(exterior.AERIAL_HORIZON_FRAC, min(lens, exterior.AERIAL_LENS_MM),
    exterior.AERIAL_PITCH_DEG)``, its lens at most ``AERIAL_LENS_MM``, its vertical shift 0. The plan gets
    ``position``, ``lens_mm``, ``shift_y``, ``pitch_deg`` (negative = down, as the planner's), ``horizon_frac`` and
    ``replay``: ``{"status": "repitched", "pitch_deg_old", "pitch_deg", "lens_mm_old", "lens_mm", "horizon_frac_old",
    "horizon_frac", "shift_y_old", "position_old", "distance_m", "reason"}``. Returns the names re-pitched."""
    from wenart.blender import copies as CP
    from wenart.blender import exterior as E

    done = []
    for p in plans or []:
        if p.get("kind") != "exterior" or p.get("view") != "aerial" or p.get("site_view"):
            continue
        pos, tgt = p.get("position"), p.get("target")
        if pos is None or tgt is None:
            continue
        pos, tgt = [float(v) for v in pos], [float(v) for v in tgt]
        dist = math.dist(pos, tgt)
        if dist <= 1e-6:
            continue
        sensor = float(p.get("sensor_mm") or CP.SENSOR_MM)
        res = p.get("resolution") or [1920, 1080]
        aspect = float(res[1]) / float(res[0]) if res and float(res[0]) > 0 else CP.ASPECT
        lens = float(p["lens_mm"])
        shift = float(p.get("shift_y") or 0.0)
        down = _down_pitch_deg(pos, tgt)
        frac = CP.horizon_fraction(down, lens, sensor, aspect) - shift / aspect
        if frac < 1.0:
            continue
        new_lens = min(lens, E.AERIAL_LENS_MM)
        new_down = CP.pitch_for_horizon(E.AERIAL_HORIZON_FRAC, new_lens, E.AERIAL_PITCH_DEG)
        hx, hy = pos[0] - tgt[0], pos[1] - tgt[1]
        h = math.hypot(hx, hy)
        ux, uy = (hx / h, hy / h) if h > 1e-9 else (1.0, 0.0)       # from the target to the camera, in plan
        a = math.radians(new_down)
        new_pos = [round(tgt[0] + ux * dist * math.cos(a), 4), round(tgt[1] + uy * dist * math.cos(a), 4),
                   round(tgt[2] + dist * math.sin(a), 4)]
        new_frac = CP.horizon_fraction(new_down, new_lens, sensor, aspect)
        p["replay"] = {"status": "repitched", "pitch_deg_old": round(-down, 3), "pitch_deg": round(-new_down, 3),
                       "lens_mm_old": lens, "lens_mm": new_lens, "horizon_frac_old": round(frac, 4),
                       "horizon_frac": round(new_frac, 4), "shift_y_old": shift, "position_old": pos,
                       "distance_m": round(dist, 4), "reason": REPITCH_REASON.format(old=frac)}
        p.update(position=new_pos, lens_mm=new_lens, shift_y=0.0, pitch_deg=round(-new_down, 3),
                 horizon_frac=round(new_frac, 4))
        done.append(p["name"])
    return done


def replayed_moves(plans: list[dict], building: dict) -> list[str]:
    """Fix round after P6b (23 Oct 2026; docs/milestone13.md §7, "a frozen camera that ends up inside a newly built
    piece is moved by the free-floor rule and marked"): ``camsearch.move_blocked_replayed`` on a level's replayed
    interior plans against ``building`` (the build passes ``camera_building``: what the search sees), run before the
    search and ``merge_agent_cameras``. A moved plan keeps ``source: replayed`` (frozen for the agent) with
    ``replay: {"status": "moved", ...}`` and its warning (the build's warning list takes it from the plan, as every
    camera warning); a camera with no free point keeps its pose with ``camsearch.BLOCKED_WARNING``. Returns one log
    line per camera the rule fired on. P6b's real03: yasama_2_2, 3_2, 5_2, 6_1 stood inside or against the 2.02 m
    fridges the reading typed at the end of the kitchen runs (3 black finals)."""
    from wenart.blender import camsearch

    return [f"{hit['name']}: {hit['warning']}" for hit in camsearch.move_blocked_replayed(plans, building)]


def cameras_from_summary(camera_file: dict | None, replay: dict, camera_plans: list[dict], extra: bool) -> dict | None:
    """The scene manifest's ``cameras_from`` (pure): the file record, the counts of replayed and searched cameras
    of the build, the dropped records and a ``reason`` when the search ran for everything (no file, a missing file,
    a file without camera records, real04's case). Fix round part 2 (17 Oct 2026): ``repitched``, the replayed
    aerials ``repitch_replayed_aerials`` re-pitched (none: an empty list). Fix round after P4a (17 Oct 2026):
    ``agent``, this build's agent cameras (``policy: agent``, source ``searched``: counted in ``searched``), and
    ``agent_replaced``, those that replace a replayed record (``replaced_replayed``). Fix round after P6b (23 Oct
    2026): ``moved``, the replayed interior cameras the build moved off a piece of this build (``replayed_moves``)."""
    if camera_file is None:
        return None
    replayed = [p["name"] for p in camera_plans if p.get("source") == "replayed"]
    searched = [p["name"] for p in camera_plans if p.get("source") != "replayed"]
    out = dict(camera_file, replayed=len(replayed), searched=len(searched), extra=bool(extra),
               dropped=list(replay.get("dropped") or []),
               repitched=[p["name"] for p in camera_plans
                          if (p.get("replay") or {}).get("status") == "repitched"],
               # fix round after P6b (23 Oct 2026): the replayed cameras moved off a piece of this build (§7)
               moved=[p["name"] for p in camera_plans if p.get("source") == "replayed"
                      and (p.get("replay") or {}).get("status") == "moved"],
               # fix round after P4a (17 Oct 2026): this build's agent cameras (counted with the searched ones) and
               # those of them that replace a replayed record (``replaced_replayed``: the baseline pose is gone)
               agent=[p["name"] for p in camera_plans if p.get("policy") == "agent" and p.get("source") != "replayed"],
               agent_replaced=[p["name"] for p in camera_plans if isinstance(p.get("replaced_replayed"), dict)])
    if camera_file.get("missing"):
        out["reason"] = "the camera file does not exist: the camera search ran for every room"
    elif not replay.get("plans"):
        out["reason"] = "no camera records in the file: the camera search ran for every room"
    elif not replayed:
        out["reason"] = "no replayed camera matched a rendered room of this variant: the camera search ran"
    return out


# Fix round after P4a (17 Oct 2026): the agent's cameras over the replayed ones (module docstring).
AGENT_REMOVED_REASON = "removed by the agent{seq}: {reason}"
AGENT_FRONTAL_MAX_DEG = 30.0       # a frontal / elevation view looks square at its facade (exterior_checks._faces)
AGENT_CORNER_MAX_DEG = 80.0        # a corner view looks at each of its two facades less than this off its normal
AGENT_AERIAL_MIN_DOWN_DEG = 5.0    # an aerial / site view looks down at least this much (eye-level views are level)
AGENT_AERIAL_VIEWS = ("aerial", "site")
AGENT_AERIAL_FLAGS = ("aerial_allowed", "site_view")   # fix round after P4b: only on a plan of an aerial / site view
DUPLICATE_CAMERA_SUFFIX = "_dup"


def merge_agent_cameras(replayed: list[dict], planned: list[dict], entries, level_id: str | None = None,
                        rooms: set | None = None, replay: dict | None = None) -> tuple[list[dict], list[dict]]:
    """``(plans, applied)`` (pure; fix round after P4a, 17 Oct 2026): the replayed cameras and the planned ones
    merged first (``replayed + planned``: the order the build creates them in), then the agent's camera ``entries``
    applied to the merged list (``overrides.apply_cameras``), so a ``set`` on a replayed name replaces that record
    instead of adding a second camera of that name (P4a: ``ext_6`` twice, Blender's ``ext_6.001``). Every agent
    plan gets ``source: searched`` (the frozen ``CAMERA_SOURCES``: searched | replayed; an agent camera is told by
    ``policy: agent``, the replaced record is kept in ``replaced_replayed``). A ``remove`` of a replayed camera goes
    to ``replay["dropped"]`` with the agent's reason (``AGENT_REMOVED_REASON``), so ``unused_replayed`` gives no
    false reason for it. Without entries the result is the merged list itself."""
    from wenart.blender import overrides as O

    plans = list(replayed) + list(planned)
    if not entries:
        return plans, []
    plans, applied = O.apply_cameras(plans, entries, level_id, rooms)
    for p in plans:
        if p.get("policy") == "agent" and p.get("source") != "replayed":
            p["source"] = "searched"
    if replay is not None:
        for rec in applied:
            if rec.get("result") == "removed" and rec.get("replayed"):
                seq = f" (overrides seq {rec['seq']})" if rec.get("seq") is not None else ""
                replay.setdefault("dropped", []).append(
                    {"name": rec["view_id"], "reason": AGENT_REMOVED_REASON.format(
                        seq=seq, reason=rec.get("reason") or "no reason given")})
    return plans, applied


def _look_dir(plan: dict) -> tuple[float, float] | None:
    """The plan's horizontal view direction (unit; pure), None without a target or when it looks straight down."""
    pos, tgt = plan.get("position"), plan.get("target")
    if pos is None or tgt is None:
        return None
    dx, dy = float(tgt[0]) - float(pos[0]), float(tgt[1]) - float(pos[1])
    n = math.hypot(dx, dy)
    return (dx / n, dy / n) if n > 1e-9 else None


def agent_exterior_view(plan: dict, centre, north: float = 0.0, north_known: bool = False,
                        entrances=None) -> dict | None:
    """Check an agent exterior plan's ``view`` and ``sides`` against its own pose (pure; fix round after P4a, 17 Oct
    2026). ``overrides.fixed_plan`` copies them from the camera the agent replaces, so P4a's corner pose for ext_6
    stayed "frontal, back", which hid the code finding X6 "no frontal view of the entrance". The copied view stays
    when the pose still is one: ``frontal`` / ``elevation`` look square (within ``AGENT_FRONTAL_MAX_DEG``) at the
    facade of their side, ``corner`` looks at each of its sides within ``AGENT_CORNER_MAX_DEG`` of its normal,
    ``aerial`` / ``site`` look down at least ``AGENT_AERIAL_MIN_DOWN_DEG``. Otherwise the view becomes ``agent``
    (exterior_checks then judges the frontal view by the pose itself) and the sides are re-derived; the plan's
    ``agent`` record keeps ``view_was`` and ``sides_was``. A plan without sides gets the side of its nearest axis
    from ``centre`` (as the build did for an added agent camera). Returns ``{"view_was", "sides_was", "view",
    "sides"}`` when the view changed, else None.

    Fix round after P4b (17 Oct 2026; review of the P4a fix round): ``fixed_plan`` also copies ``aerial_allowed``,
    ``site_view`` and ``horizon_frac`` (``overrides.CAMERA_KEEP_KEYS``) from the camera it replaces. A plan whose view
    is not ``aerial`` / ``site`` after the check (an aerial or site pose the agent brought to eye level, real04's
    ext_5 / ext_7) loses ``aerial_allowed`` and ``site_view`` (kept in the ``agent`` record as ``flags_was``, and in
    the returned dict as ``flags_dropped``): the vision critic was told "the aerial view the policy allows, not a
    finding" for an eye-level camera. ``horizon_frac`` is measured again from the plan's own pose
    (``plan_horizon_fraction``; the copied value was the replaced camera's, e.g. 0.78 for a level pose at 0.5); the
    old value is kept as ``horizon_frac_was``. The lead's decisions of 17 Oct 2026: (1) a replayed camera (set 1) is
    frozen and (2) the one frontal view X6 asks for is never turned into a non-frontal pose by the agent; both are
    rules of the agent's camera tool (wenart/agent/tools.py), this check stays the build's record of what a pose
    really is.

    Integration of the fix round after P4b: an ``entrance`` view stays ``entrance`` while the pose still frames its
    door (``entrances``: the ``site.entrances`` records; ``exterior_checks.entrance_view_problem``: at most 14 m from
    the door face, within 30 degrees of its axis, the door in the frame), else it becomes ``agent`` with
    ``view_was``. Without
    entrance records nothing can be judged and the view stays."""
    from wenart.blender import site as S

    view, sides = plan.get("view"), list(plan.get("sides") or [])
    look = _look_dir(plan)
    keep = True
    if view in ("frontal", "elevation", "corner") and look is not None:
        limit = AGENT_FRONTAL_MAX_DEG if view != "corner" else AGENT_CORNER_MAX_DEG
        wanted = sides[:1] if view != "corner" else sides
        normals = [S.side_direction(side, north) for side in wanted]
        keep = bool(normals) and all(
            n is not None and -(look[0] * n[0] + look[1] * n[1]) > math.cos(math.radians(limit)) for n in normals)
    elif view in ("aerial", "site") and plan.get("target") is not None:
        keep = _down_pitch_deg(plan["position"], plan["target"]) >= AGENT_AERIAL_MIN_DOWN_DEG
    elif view == "entrance" and look is not None and entrances:
        from wenart.blender import exterior_checks as X        # integration after P4b (docstring)

        rec = X.entrance_record({"site": {"entrances": list(entrances)}}, plan)
        keep = X.entrance_view_problem(rec, plan["position"], plan["target"], plan.get("lens_mm")) is None
    change = None
    if not keep:
        change = {"view_was": view, "sides_was": sides}
        plan["view"], plan["sides"] = "agent", []
    if not plan.get("sides"):
        d = (float(plan["position"][0]) - float(centre[0]), float(plan["position"][1]) - float(centre[1]))
        plan["sides"] = [S.side_of(S.AXES[S.nearest_axis(d)], north, north_known)]
    # fix round after P4b (docstring): the aerial / site flags only on an aerial / site pose, the horizon of this pose
    flags = {}
    if plan.get("view") not in AGENT_AERIAL_VIEWS:
        flags = {k: plan.pop(k) for k in AGENT_AERIAL_FLAGS if k in plan}
    frac_was = plan.get("horizon_frac")
    if frac_was is not None:
        frac = plan_horizon_fraction(plan)
        if frac is None:
            plan.pop("horizon_frac")
        else:
            plan["horizon_frac"] = frac
    if flags or (frac_was is not None and plan.get("horizon_frac") != frac_was):
        plan["agent"] = dict(plan.get("agent") or {})
        if flags:
            plan["agent"]["flags_was"] = flags
        if frac_was is not None and plan.get("horizon_frac") != frac_was:
            plan["agent"]["horizon_frac_was"] = frac_was
    if change is not None:
        change.update(view=plan["view"], sides=list(plan["sides"]))
        if flags:
            change["flags_dropped"] = sorted(flags)
        plan["agent"] = dict(plan.get("agent") or {}, view_was=change["view_was"], sides_was=change["sides_was"])
    return change


def plan_horizon_fraction(plan: dict) -> float | None:
    """Where the horizon lies in the frame of ``plan``'s own pose (pure; fix round after P4b, 17 Oct 2026):
    ``copies.horizon_fraction`` of the downward pitch from ``position`` to ``target``, the lens, the sensor and the
    aspect of the resolution, less the vertical shift (as ``repitch_replayed_aerials``), rounded to 4 places. None
    without a target or with the target on the camera."""
    from wenart.blender import copies as CP

    pos, tgt = plan.get("position"), plan.get("target")
    if pos is None or tgt is None or math.dist([float(v) for v in pos], [float(v) for v in tgt]) <= 1e-6:
        return None
    res = plan.get("resolution") or [1920, 1080]
    aspect = float(res[1]) / float(res[0]) if res and float(res[0]) > 0 else CP.ASPECT
    sensor = float(plan.get("sensor_mm") or CP.SENSOR_MM)
    frac = CP.horizon_fraction(_down_pitch_deg(pos, tgt), float(plan["lens_mm"]), sensor, aspect)
    return round(frac - float(plan.get("shift_y") or 0.0) / aspect, 4)


AGENT_POSE_REFUSED = ("agent override refused by the camera search's rules ({why}); the nearest searched pose of the "
                      "room instead (moved {moved:.2f} m)")


def check_agent_interior_plans(plans: list[dict], building: dict) -> list[str]:
    """30 Oct 2026 (real04 run 20261029-201533-full: Argus's cam_r_L1_banyo_1 stood 0.21 m over the sloped attic
    ceiling and rendered black; GPU tests: near share 0.746, depth 0.066 m, no interior block to meter): every agent
    interior plan of this build (``policy: agent``, not replayed) is held to the search's own rules on ``building`` (the
    building the search sees, with its roof's ceilings: ``camsearch.pose_problems``: inside its room, eye height,
    headroom over the lens, a frame that is not blocked, the room's main pieces in the frame). A plan that fails takes
    the nearest searched pose of its room (``camsearch.nearest_searched_pose``, distinct from the room's other views):
    its position, target, lens and lens shift, ``policy: search`` (the pose is the search's), the search's warning,
    ``placement`` saying why and ``agent_refused`` (the refused pose and the reasons); without such a pose it stays and
    its warning names the problems. Overrides from an earlier run or a path the tool's own check missed are caught here
    (the agent's tool checks a pose with the same rules, ``tools.searched_fallback``). Returns the log lines."""
    from wenart.blender import camsearch as CSR

    lines = []
    # 30 Oct 2026 (real04 run 20261030-043021-full: an agent round's build took 31-38 min, every pose rebuilding its
    # room's ray model and search): one cache of models and searches for this unchanged building
    cache: dict = {}
    for p in plans:
        if p.get("policy") != "agent" or p.get("source") == "replayed" or not p.get("room_id"):
            continue
        try:
            problems = CSR.pose_problems(building, p, cache=cache)
        except (ValueError, ZeroDivisionError, FloatingPointError, IndexError, KeyError, StopIteration) as exc:
            lines.append(f"{p['name']}: pose not checked ({type(exc).__name__}: {exc})")
            continue
        if not problems:
            continue
        why = "; ".join(q["message"] for q in problems[:3])
        others = [o for o in plans if o is not p and o.get("room_id") == p["room_id"]]
        try:
            best = CSR.nearest_searched_pose(building, dict(p, shift_y=CSR.SHIFT_Y), others,   # the search's shift
                                             cache=cache)
        except (ValueError, ZeroDivisionError, FloatingPointError, IndexError, KeyError, StopIteration):
            best = None
        if best is None:
            p["warning"] = "; ".join(w for w in (p.get("warning"), f"agent pose kept: {why}") if w)
            lines.append(f"{p['name']}: agent pose fails the search's rules and no searched pose is left ({why})")
            continue
        p["agent_refused"] = {"position": p.get("position"), "target": p.get("target"), "lens_mm": p.get("lens_mm"),
                              "shift_y": p.get("shift_y"), "problems": [q["message"] for q in problems]}
        p.update(position=best["position"], target=best["target"], lens_mm=float(best["lens_mm"]),
                 shift_x=0.0, shift_y=float(best["shift_y"]), pitch_deg=0.0, policy=CSR.POLICY, source="searched",
                 score=best.get("score_record") or {"total": best["score"]}, warning=best.get("warning"),
                 placement=AGENT_POSE_REFUSED.format(why=why, moved=best["moved_m"]))
        p.pop("levelled", None)
        try:
            rec = CSR.frame_lists(building, p)
        except (ValueError, ZeroDivisionError, FloatingPointError, IndexError, KeyError, StopIteration):
            rec = None
        if rec:
            p.update(rec)
        lines.append(f"{p['name']}: {p['placement']}")
    return lines


def finish_agent_interior_plans(plans: list[dict], building: dict) -> list[str]:
    """28 Oct 2026 (real06 run 222248): the agent's interior plans (``policy: agent``, not replayed) get the lists the
    search records for its own (``camsearch.frame_lists``: visible openings and pieces, anchors and set pieces in the
    frame), measured from their pose; ``overrides.fixed_plan`` leaves them empty, so the depth check, the judge's
    context and Argus read an agent view as framing nothing. A pose that cannot be measured keeps its empty lists
    (logged). Returns the log lines."""
    from wenart.blender import camsearch as CSR

    lines = []
    for p in plans:
        if p.get("policy") != "agent" or p.get("source") == "replayed" or not p.get("room_id"):
            continue
        try:
            rec = CSR.frame_lists(building, p)
        except (ValueError, ZeroDivisionError, FloatingPointError, IndexError, KeyError, StopIteration) as exc:
            lines.append(f"{p['name']}: frame not measured ({type(exc).__name__}: {exc})")
            continue
        if rec is None:
            lines.append(f"{p['name']}: frame not measured (no room or pose)")
            continue
        p.update(rec)
        lines.append(f"{p['name']}: frames {len(rec['visible_openings'])} openings, "
                     f"{len(rec['visible_furniture'])} pieces")
    return lines


def finish_agent_exterior_plans(plans: list[dict], variant, centre, north: float = 0.0, north_known: bool = False,
                                visible=None, entrances=None, frame=None) -> list[str]:
    """The build's fields of this build's agent exterior plans (``policy: agent``, not replayed; pure but for
    ``visible``, ``plan -> visible opening ids``): ``index`` from the name's number (else the plan's own, at least
    1: ``ext_6_s`` gave 0 before, under the schema's minimum), ``variant``, ``visible_openings`` and the view check
    of ``agent_exterior_view`` (``entrances``: the ``site.entrances`` records, integration after P4b). Returns the
    log lines of the views it changed (fix round after P4a).

    Fix round after P6a (22 Oct 2026; pod P6a, real04): ``frame`` (``plan -> {"fill", "fits", "frame_target",
    "sky_share"}``, the build passes ``exterior.frame_check`` on its exterior model) records the plan's frame
    (``FRAME_KEYS`` of ``exterior_checks`` and the re-centred ``frame_target``): code X6, the vision critic's camera
    role and the report read what the agent's camera frames instead of its pose alone (P6a's ext_front_entrance: fill
    2.34, fits False, sky_share 0.0, counted as the frontal view). A frame that cannot be measured (``frame`` returns
    None or raises a ValueError, ZeroDivisionError, FloatingPointError or IndexError) is not recorded."""
    from wenart.blender import exterior_checks as X

    lines = []
    for p in plans:
        if p.get("policy") != "agent" or p.get("source") == "replayed":
            continue
        tail = str(p["name"]).rsplit("_", 1)[-1]
        p["index"] = int(tail) if tail.isdigit() and int(tail) >= 1 else max(1, int(p.get("index") or 1))
        p["variant"] = variant
        if visible is not None:
            p["visible_openings"] = visible(p)
        if frame is not None and p.get("position") and p.get("target"):
            try:
                rec = frame(p)
            except (ValueError, ZeroDivisionError, FloatingPointError, IndexError):
                rec = None                      # a measure only: the camera is built without it
            if isinstance(rec, dict) and all(k in rec for k in X.FRAME_KEYS):
                p.update(fill=round(float(rec["fill"]), 4), fits=bool(rec["fits"]),
                         sky_share=round(float(rec["sky_share"]), 4))
                if rec.get("frame_target") is not None:
                    p["frame_target"] = [round(float(v), 4) for v in rec["frame_target"]]
        change = agent_exterior_view(p, centre, north, north_known, entrances)
        if change is not None:
            lines.append(f"{p['name']}: the agent's pose is no longer the {change['view_was']} view of "
                         f"{', '.join(change['sides_was']) or 'no side'}; recorded as view agent "
                         f"({', '.join(change['sides'])})"
                         + (f"; {', '.join(change['flags_dropped'])} dropped" if change.get("flags_dropped") else ""))
    return lines


def dedupe_camera_names(plans: list[dict], taken=()) -> list[str]:
    """Never two cameras with one name (pure; fix round after P4a, 17 Oct 2026): Blender renames a second object of
    a name silently (``ext_6.001``) while the scene manifest keeps the name twice, so the render, the tests and the
    report lose the camera. Every plan whose name an earlier camera of the build (``taken``) or an earlier plan of
    ``plans`` already holds is renamed ``<name>_dup<k>`` (the first free k from 2) with ``renamed_from``; returns
    one log line per rename (the build's warnings)."""
    seen = set(taken or ())
    lines = []
    for p in plans:
        name = str(p["name"])
        if name in seen:
            k = 2
            while f"{name}{DUPLICATE_CAMERA_SUFFIX}{k}" in seen or any(
                    q.get("name") == f"{name}{DUPLICATE_CAMERA_SUFFIX}{k}" for q in plans):
                k += 1
            new = f"{name}{DUPLICATE_CAMERA_SUFFIX}{k}"
            p["renamed_from"], p["name"] = name, new
            lines.append(f"{name}: a second camera of this name ({p.get('policy') or p.get('source') or 'planned'}) "
                         f"renamed {new}; never two cameras with one name")
        seen.add(p["name"])
    return lines


def check_camera_objects(created, plans: list[dict]) -> None:
    """Every camera object carries its plan's name (fix round after P4a): raises RuntimeError naming the plans
    whose object Blender renamed (an object of that name existed: ``ext_6`` became ``ext_6.001`` in P4a), so the
    build stops before any render instead of writing a manifest the render cannot follow."""
    created = list(created or [])
    bad = [(p["name"], getattr(ob, "name", None)) for p, ob in zip(plans, created) if getattr(ob, "name", None)
           != p["name"]]
    if len(created) != len(plans):
        bad.append((f"{len(plans)} plans", f"{len(created)} camera objects"))
    if bad:
        raise RuntimeError("camera objects not named as their plans (plan, object): "
                           + ", ".join(f"{a} -> {b}" for a, b in bad))


def geom_centre(outline) -> tuple[float, float]:
    """The centre of an outline's bounding box (pure)."""
    xs, ys = [float(p[0]) for p in outline], [float(p[1]) for p in outline]
    return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0) if xs else (0.0, 0.0)




def facade_sun_applies(sun_applied: dict | None) -> bool:
    """True when the build turns the sun to the main facade (``sun_from_main_facade``; pure; integration after
    P4b): no agent sun override, or one without ``azimuth_deg`` (an elevation-only override keeps the facade rule;
    it skipped it before and the style's azimuth lit real02's back)."""
    return sun_applied is None or "azimuth_deg" not in sun_applied


def main_facade_of(prep: dict) -> dict | None:
    """The one main (entrance) facade of a build (looks round L2): ``prep["main_facade"]`` as ``prepare`` stored it;
    where the plan has none (a prep made without it) ``site.main_facade`` is called once, with the level outlines, and
    stored. The sun's aim (``sun_from_main_facade``) and the exterior cameras (``exterior.plan_exterior(main=...)``) both
    read it, never a decision of their own (real19: the sun said -y, every camera +y)."""
    from wenart.blender import site as S

    main = prep.get("main_facade")
    site = prep.get("site")
    if main is None and prep.get("ground_outline") and isinstance(site, dict) and site.get("terrain") is not None:
        building = prep["building"]
        main = S.main_facade(building, building["levels"], site["terrain"], prep["ground_outline"], prep.get("outlines"))
        prep["main_facade"] = main
    return main


def exterior_sun_of(style: dict, building: dict) -> dict:
    """The sun the exterior set is chosen with (pure; looks round L2): ``{"azimuth_deg": clockwise from the building's
    +Y, "elevation_deg"}`` of the style's lighting after ``sun_from_main_facade`` and the agent's sun, in the building
    frame like the lamp (``lighting.building_azimuth``, with its defaults 210 / 35)."""
    from wenart.blender import lighting as LI
    from wenart.blender import site as S

    from wenart.blender import materials as M

    light = (style or {}).get("lighting") or {}
    north, _src = S.north_deg(building)
    return {"azimuth_deg": LI.building_azimuth(float(light.get("sun_azimuth_deg", 210.0)), north),
            "elevation_deg": float(light.get("sun_elevation_deg", M.EXTERIOR_SKY_LOOK["default_elevation_deg"]))}


def sun_from_main_facade(style: dict, main: dict | None, building: dict) -> tuple[dict, dict | None]:
    """``(style, rule)``: with no north arrow (``site.north_deg`` unknown, so the compass means nothing) the sun
    comes from the main (entrance) facade's side, ``exterior.SUN_TO_MAIN_FACADE_DEG`` off its normal, at the style's
    elevation (pure; docs/milestone11.md §4.1 X7, §7: the facade the views show is lit, with shadows); with a known
    north the style's sun stays. ``rule``: ``{"azimuth_deg", "reason"}`` or None."""
    from wenart.blender import exterior as E
    from wenart.blender import site as S

    north, source = S.north_deg(building)
    if not main or not source.startswith("assumed"):
        return style, None
    dx, dy = main["direction"]
    facade_az = math.degrees(math.atan2(dx, dy)) % 360.0           # clockwise from +Y (= north, assumed)
    az = round((facade_az + E.SUN_TO_MAIN_FACADE_DEG) % 360.0, 3)
    lighting = dict(style.get("lighting") or {}, sun_azimuth_deg=az)
    return dict(style, lighting=lighting), {
        "azimuth_deg": az, "reason": f"no north arrow: the sun {E.SUN_TO_MAIN_FACADE_DEG:g} degrees off the main "
                                     f"({main['axis']}) facade, so the views of it show light and shadows "
                                     f"(docs/milestone11.md §4.1 X7; was {(style.get('lighting') or {}).get('sun_azimuth_deg')})"}


def mood_is_default(style: dict) -> bool:
    """True when the brief named no lighting mood (pure; looks round L5): the style profile's typed
    ``lighting.mood_source`` (``family`` or ``default``; ``profile.build_profile``). A style without it (stored before
    round L5, a test's) counts as named: its mood stays as it is."""
    return str(((style or {}).get("lighting") or {}).get("mood_source") or "brief") in ("family", "default")


def apply_sun_elevation(style: dict, sun_applied: Optional[dict] = None) -> tuple[dict, dict | None]:
    """``(style, record)`` (pure; looks round L5): a style whose brief named no mood has its sun elevation moved into the
    band that models a facade (``sunny.sun_elevation``, 30-50 degrees). Kept as it is (the record says why): an agent's sun
    (``sun_applied`` carries ``elevation_deg``: the agent's weight), a mood the brief named, a mood with a sky of its own
    (``materials.EXTERIOR_CLOUD_SKIES``: the golden evening a style family brings stands low on purpose, and its sunset sky
    is chosen for that sun) and a sunless style (record None). ``record`` is the ``sunny.sun_elevation`` record with
    ``mood_named``."""
    from wenart.blender import materials as M
    from wenart.blender import sunny as SU

    light = (style or {}).get("lighting") or {}
    el = light.get("sun_elevation_deg")
    if el is None or float(el) <= 0.0 or float(light.get("sun_strength", 1.0) or 0.0) <= 0.0:
        return style, None
    named = not mood_is_default(style)
    rec = dict(SU.sun_elevation(float(el), named), mood_named=named)
    keep = None
    if "elevation_deg" in (sun_applied or {}):
        keep = "the agent's sun elevation keeps its weight (logged only)"
    elif str(light.get("mood") or "").strip().lower() in M.EXTERIOR_CLOUD_SKIES:
        keep = (f"the {light.get('mood')} mood has a sky of its own, chosen for its sun: the elevation stays")
    if keep and rec["changed"]:
        rec = dict(rec, elevation_deg=rec["from_deg"], changed=False, in_band=False, reason=keep)
    if not rec["changed"]:
        return style, rec
    return dict(style, lighting=dict(light, sun_elevation_deg=rec["elevation_deg"])), rec


def apply_sun_modelling(model, plans: list[dict], style: dict, building: dict,
                        sun_applied: Optional[dict] = None) -> tuple[dict, dict]:
    """``(style, record)`` (looks round L5): how the sun stands on the facades each exterior view shows
    (``sunny.view_facades`` / ``modelling_record``) and, where no view of the set shows a facade the sun models, the sun turned
    the least angle that does (``sunny.turn_sun``: up to ``turn_max_deg`` where no north is drawn; a drawn north keeps the sun,
    ``turn_max_deg_north_drawn`` is 0, and the reason names it); the turn is kept only when every view
    that was sunlit stays sunlit (``exterior.sun_view_record``, the L2 check). An agent's azimuth (``sun_applied`` carries
    ``azimuth_deg``) keeps its weight like a drawn north: logged only (review pass 1, item 2). The record (``inferred``): ``north_drawn``,
    ``sun`` (building-frame azimuth, elevation), ``turn`` (``turn_sun``'s reason, ``accepted``), ``views`` {name: the
    view's modelling record with its ``status`` and ``sunlit_share``}. The style's compass azimuth follows a turn."""
    from wenart.blender import exterior as E
    from wenart.blender import lighting as LI
    from wenart.blender import materials as M
    from wenart.blender import site as S
    from wenart.blender import sunny as SU

    north, source = S.north_deg(building)
    drawn = not source.startswith("assumed")
    light = (style or {}).get("lighting") or {}
    elevation = float(light.get("sun_elevation_deg", M.EXTERIOR_SKY_LOOK["default_elevation_deg"]))
    az = LI.building_azimuth(float(light.get("sun_azimuth_deg", 210.0)), north)
    views = {p["name"]: {"facades": SU.view_facades(model, p), "view_az": SU.view_direction_az(p)} for p in plans
             if p.get("position") is not None and p.get("target") is not None}
    agent = "azimuth_deg" in (sun_applied or {})
    plan_of = {p["name"]: p for p in plans}
    checks_of: dict = {}

    def sunlit_guard(candidate_az: float) -> Optional[str]:
        """None when every view that was sunlit stays sunlit under the candidate sun (the L2 ``sun_view_record``), else why not."""
        new_sun = {"azimuth_deg": candidate_az, "elevation_deg": elevation}
        checks = {n: E.sun_view_record(model, plan_of[n], new_sun) for n in views}
        worse = [n for n, r in checks.items() if (plan_of[n].get("sun") or {}).get("status") == "sunlit"
                 and not plan_of[n].get("sun_hour") and r["status"] != "sunlit"]      # round L9: a view with its own hour is not lit by the project sun
        if worse:
            return f"{', '.join(worse)} would no longer be sunlit"
        checks_of[round(candidate_az, 3)] = checks
        return None

    res = SU.turn_sun(views, az, drawn, min_offset_deg=E.SUN_MIN_OFFSET_DEG,
                      locked_by="the agent's sun azimuth" if agent else None, accept=sunlit_guard)
    accepted = bool(res["turned"])
    final_az = float(res["azimuth_deg"]) if accepted else az
    records = res["views"]
    if accepted:
        checks = checks_of[round(final_az, 3)]
        for p in plans:
            if p["name"] in checks and not p.get("sun_hour"):           # round L9: a planned hour's record stays as measured
                p["sun"] = dict(p.get("sun") or {}, **{k: checks[p["name"]][k] for k in
                                                      ("azimuth_deg", "offset_deg", "sunlit_share", "status")})
        style = dict(style, lighting=dict(light, sun_azimuth_deg=round((final_az + north) % 360.0, 3)))
    lit = {p["name"]: p.get("sun") or {} for p in plans}
    out_views = {n: dict(r, status=lit.get(n, {}).get("status"), sunlit_share=lit.get(n, {}).get("sunlit_share"))
                 for n, r in records.items()}
    return style, {"inferred": True, "north_drawn": drawn, "north_source": source, "agent_sun": agent,
                   "sun": {"azimuth_deg": round(final_az, 3), "elevation_deg": elevation},
                   "turn": {"turned": accepted, "accepted": accepted, "from_deg": res["from_deg"], "reason": res["reason"],
                            "max_turn_deg": res["max_turn_deg"], "refused": res["refused"]},
                   "views": out_views, "ok_views": [n for n, r in out_views.items() if r["ok"]],
                   "bands": {"elevation_deg": list(SU.ELEVATION_DEG), "modelling_deg": list(SU.MODELLING_DEG)}}


def update_exterior_sun_log(log: dict, sunny_rec: dict, plans: list[dict]) -> dict:
    """The L2 ``exterior_sun`` log after an accepted turn of the sun (pure; looks round L5, review pass 1 item 4): the log was
    written from ``plan_exterior`` under the sun the set was chosen with; a turn moves the sun, so its ``sun`` (azimuth and
    ``direction``) follows, ``sun_before_turn`` keeps the old azimuth, ``views_after_turn`` holds each kept view's offset,
    sunlit share and status under the new sun, and a note says so (the inspector prints the sun and the notes). A turn that
    was not accepted leaves the log as it is. Returns the log."""
    from wenart.blender import exterior as E

    turn = (sunny_rec or {}).get("turn") or {}
    if not log or not turn.get("accepted"):
        return log
    sun = dict(log.get("sun") or {})
    new_az = float((sunny_rec.get("sun") or {}).get("azimuth_deg"))
    before = sun.get("azimuth_deg")
    vec = E.sun_vector({"azimuth_deg": new_az, "elevation_deg": sun.get("elevation_deg")})
    log["sun"] = dict(sun, azimuth_deg=round(new_az, 3), direction=[round(float(c), 4) for c in vec])
    log["sun_before_turn"] = before
    kept = set(log.get("kept") or {})
    log["views_after_turn"] = {p["name"]: {k: (p.get("sun") or {}).get(k) for k in ("offset_deg", "sunlit_share", "status")}
                               for p in plans if p["name"] in kept and p.get("sun")}
    log.setdefault("notes", []).append(f"looks round L5: the sun turned from {before} to {new_az:g} degrees ({turn.get('reason')}); "
                                       f"the candidates above were judged under the sun of {before}, views_after_turn holds the "
                                       f"kept views under the new sun")
    return log


def daylight_unapplied_reason(style: dict, sun_applied: Optional[dict]) -> Optional[str]:
    """Why round L7 leaves the sun of a build as it is (pure), else None: the switch is off, the agent set the sun, the brief
    named a mood that is not a daylight mood of ``materials.EXTERIOR_SKY_CLASSES_BY_MOOD`` with its sun inside the hours' elevation
    range (a bright noon at 65 degrees keeps its sun; the real projects' "warm daylight" at 35 is a sunny day and is re-timed), the
    mood has a sky of its own (a golden evening) or the style has no sun."""
    from wenart.blender import daylight as DL
    from wenart.blender import materials as M

    light = (style or {}).get("lighting") or {}
    if not DL.ENABLED:
        return "daylight.enabled is false: the sun and the sky of round L5 for every view"
    if "azimuth_deg" in (sun_applied or {}) or "elevation_deg" in (sun_applied or {}):
        return "the agent's sun keeps its weight: no hour is chosen (logged only)"
    el = light.get("sun_elevation_deg")
    if el is None or float(el) <= 0.0 or float(light.get("sun_strength", 1.0) or 0.0) <= 0.0:
        return "the style has no sun: nothing to time"
    mood = str(light.get("mood") or "").strip().lower()
    if mood in M.EXTERIOR_CLOUD_SKIES:
        return f"the {light.get('mood')} mood has a sky of its own, chosen for its sun: no hour is chosen"
    if not mood_is_default(style):
        # a named DAYLIGHT mood (warm daylight, cool daylight: the mood of the real projects' styles, ``mood_source`` brief) is a
        # sunny day: re-timing it keeps its meaning while its sun stays in the hours' elevation range; any other named mood
        # (a bright noon at 65 degrees) keeps its own sun
        el = float(light.get("sun_elevation_deg"))
        if mood not in M.EXTERIOR_SKY_CLASSES_BY_MOOD or not DL.SUN_ELEVATION_MIN_DEG <= el <= DL.SUN_ELEVATION_MAX_DEG:
            return (f"the brief names the mood {light.get('mood')!r} at {el:g} degrees: it keeps its own sun (only a daylight mood "
                    f"with its sun inside {DL.SUN_ELEVATION_MIN_DEG:g}-{DL.SUN_ELEVATION_MAX_DEG:g} degrees is re-timed)")
    return None


def daylight_plan_input(style: dict, building: dict, sun_applied: Optional[dict], cfg: Optional[dict] = None) -> dict:
    """Looks round L9 (pure): what ``exterior.plan_exterior(daylight=...)`` needs to make its shade test with the hour search of
    round L7: ``{"applied", "reason", "cfg" (the ``daylight:`` block), "latitude_deg", "latitude_source", "climate", "north_deg",
    "north_drawn"}``. ``applied`` is False (the one-sun test of round L2 stays; ``reason`` says why) where round L7 does not time the
    build (``daylight_unapplied_reason``: the switch is off, an agent or a mood keeps the sun, no sun), where a drawn north keeps
    round L5's sun (``daylight.retime_north_drawn`` off; review L7 R1) or where ``exterior_sun.hour_search`` is off."""
    from wenart.blender import daylight as DL
    from wenart.blender import exterior as E
    from wenart.blender import site as S

    c = DL.cfg_of(cfg)
    north, source = S.north_deg(building)
    drawn = not source.startswith("assumed")
    climate = (S.climate_of(building) or {}).get("climate")
    lat, lat_src = DL.latitude_of(climate, c)
    base = {"applied": False, "cfg": c, "latitude_deg": lat, "latitude_source": lat_src, "climate": climate, "north_deg": float(north),
            "north_drawn": drawn}
    why = daylight_unapplied_reason(style, sun_applied)
    if why:
        return dict(base, reason=why)
    if drawn and not c["retime_north_drawn"]:
        return dict(base, reason="the north is drawn: round L5 keeps its sun (daylight.retime_north_drawn is off), so the views are "
                                 "judged under that one sun")
    if not E.hour_search_params()["enabled"]:
        return dict(base, reason="exterior_sun.hour_search is off: the views are judged under the one project sun")
    return dict(base, applied=True, reason=f"the views are judged at their own best hour of the day (latitude {lat:g}, {lat_src})")


def exterior_hour_lines(rec: Optional[dict]) -> list[str]:
    """The build log lines of the planner's hour search (pure; looks round L9): one summary, one per view kept and one per slot
    lost, each with the hour and the sunlit share (before: under the project sun)."""
    if not rec or not rec.get("applied"):
        return []
    out = [f"EXTERIOR_SUN_HOURS latitude {rec['latitude_deg']:g}, sun path turned {rec['north_turn_deg']:g} degrees "
           f"({'north drawn' if rec['north_drawn'] else 'no north drawn'}): {rec['views_searched']} view(s) searched, "
           f"{rec['hours_measured']} hour(s) measured"]
    for n, v in sorted(rec["kept"].items()):
        before = v.get("project_sun_share")
        out.append(f"EXTERIOR_SUN_HOURS {n}: {v['clock']} solar time, {v['sunlit_share']:.0%} sunlit"
                   + (f" (under the project sun {before:.0%})" if before is not None else ""))
    for n, v in sorted(rec["lost"].items()):
        out.append(f"EXTERIOR_SUN_HOURS {n}: dropped, best hour tried {v['clock']}, {v['sunlit_share']:.0%} sunlit"
                   + (f" (under the project sun {v['project_sun_share']:.0%})" if v.get("project_sun_share") is not None else ""))
    return out


def apply_daylight(model, plans: list[dict], style: dict, building: dict, sun_applied: Optional[dict],
                   sunny_rec: dict, cfg: Optional[dict] = None) -> dict:
    """Looks round L7 (``daylight.py``): the hour of day of every exterior view (needs the exterior model for the sunlit check).
    Returns ``{"enabled", "applied", "reason", "latitude_deg", "latitude_source", "declination_deg", "north_*", "views": {name:
    {"sun": {azimuth_deg, elevation_deg (building frame), hour, clock, compass_azimuth_deg}, "hour": the ``choose_hour`` record,
    "window": ``daylight.view_sky_window``, "sunlit": ``exterior.sun_view_record``, "decided_by": "code", "inferred": True}}}``.
    A build it does not apply to (``daylight_unapplied_reason``) gets ``applied`` False, the reason and no views. The facades a
    view shows are those of ``apply_sun_modelling`` (``sunny_rec["views"]``: the sun does not enter them)."""
    from wenart.blender import daylight as DL
    from wenart.blender import exterior as E
    from wenart.blender import site as S
    from wenart.blender import sunny as SU

    c = DL.cfg_of(cfg)
    base = {"enabled": bool(c["enabled"]), "applied": False, "inferred": True, "decided_by": "code", "views": {},
            "config": {k: c[k] for k in ("hour_range", "hour_step", "declination_deg", "sun_behind_camera_max_deg",
                                         "sun_elevation_min_deg", "sun_elevation_max_deg", "retime_north_drawn")}}
    why = daylight_unapplied_reason(style, sun_applied)
    if why:
        return dict(base, reason=why)
    north, source = S.north_deg(building)
    drawn = not source.startswith("assumed")
    climate = (S.climate_of(building) or {}).get("climate")
    lat, lat_src = DL.latitude_of(climate, c)
    by_name = {p["name"]: p for p in plans if p.get("position") is not None and p.get("target") is not None}
    views = {n: {"facades": [{"normal_az": f["normal_az"], "share": f["share"]} for f in r.get("facades") or []],
                 "view_az": float(r["view_azimuth_deg"])}
             for n, r in (sunny_rec.get("views") or {}).items() if n in by_name}

    def accept(name: str, cand: dict) -> Optional[str]:
        rec = E.sun_view_record(model, by_name[name], {"azimuth_deg": cand["azimuth_deg"], "elevation_deg": cand["elevation_deg"]})
        return None if rec["status"] == "sunlit" else f"{rec['status']} (sunlit share {rec['sunlit_share']})"

    l5_sun = {"azimuth_deg": float(sunny_rec["sun"]["azimuth_deg"]), "elevation_deg": float(sunny_rec["sun"]["elevation_deg"])}
    if drawn and not c["retime_north_drawn"]:
        # review L7 R1: round L5 keeps a drawn north's sun (``sunny.TURN_MAX_DEG_NORTH_DRAWN`` 0, raising it is the user's decision);
        # no hour is chosen (``daylight.retime_north_drawn`` off), the views keep that sun, the sky candidates and the meter still act
        why = (f"the north is drawn: round L5 keeps its sun (sunny.turn_max_deg_north_drawn {SU.TURN_MAX_DEG_NORTH_DRAWN:g}); "
               f"daylight.retime_north_drawn is off, no hour is chosen")
        held_views = {n: DL.held_hour(v["view_az"], v["facades"], l5_sun["azimuth_deg"], l5_sun["elevation_deg"], why, "north_drawn", c)
                      for n, v in views.items()}
        res = {"north_turn_deg": 0.0, "frame_offset_deg": round((-float(north)) % 360.0, 3), "declination_deg": float(c["declination_deg"]),
               "views": held_views, "feasible_views": [], "held_views": list(held_views)}
        summary = (f"a drawn north keeps round L5's sun for {len(held_views)} view(s) (no hour chosen: daylight.retime_north_drawn "
                   f"is off); sun path of latitude {lat:g} ({lat_src}) not used")
    else:
        # round L9: the hours the exterior planner chose (with the sunlit share of the model) are the first try, on the planner's one
        # sun-path turn: no second search; a view without one (site view, an agent's camera) is searched as before
        planned = {n: by_name[n]["sun_hour"] for n in views if (by_name[n].get("sun_hour") or {}).get("hour") is not None}
        from wenart.schema import contracts as K
        for n, h in planned.items():
            K.enforce(K.check_sun_hour(h, f"{n} sun_hour"), "exterior view sun_hour")
        turns = {h.get("north_turn_deg") for h in planned.values() if h.get("north_turn_deg") is not None}
        res = DL.choose_project(views, north, drawn, lat, c, accept=accept, held=l5_sun,
                                turn_deg=(sorted(turns)[0] if turns else None),
                                first_hours={n: h["hour"] for n, h in planned.items()},
                                first_measured=[n for n, h in planned.items() if h.get("status") != "sunlit"])
        held = res.get("held_views") or []
        took = [n for n, h in res["views"].items() if h.get("planned")]
        summary = (f"{len(res['feasible_views'])} of {len(views)} view(s) have an hour with the sun behind the "
                   f"camera" + (f"; {len(held)} kept round L5's sun (every hour tried was refused by the sunlit check)" if held else "")
                   + (f"; {len(took)} took the hour the exterior view planner chose (round L9)" if took else "")
                   + f"; sun path of latitude {lat:g} ({lat_src}), design day declination {res['declination_deg']:g}")
    out_views = {}
    for n, h in res["views"].items():
        sun = {"azimuth_deg": h["azimuth_deg"], "elevation_deg": h["elevation_deg"], "hour": h["hour"], "clock": h["clock"],
               "compass_azimuth_deg": h["compass_azimuth_deg"], "behind_deg": h["behind_deg"]}
        out_views[n] = {"sun": sun, "hour": h, "window": DL.view_sky_window(by_name[n], E.SENSOR_MM,
                                                                           E.RESOLUTION[1] / E.RESOLUTION[0], c),
                        "sunlit": E.sun_view_record(model, by_name[n], sun), "feasible": h["feasible"],
                        "decided_by": "code", "inferred": True}
    return dict(base, applied=True, reason=summary, retimed=not (drawn and not c["retime_north_drawn"]),
                latitude_deg=lat, latitude_source=lat_src, climate=climate, declination_deg=res["declination_deg"],
                north_deg=float(north), north_drawn=drawn, north_turn_deg=res["north_turn_deg"],
                frame_offset_deg=res["frame_offset_deg"], views=out_views, feasible_views=res["feasible_views"],
                held_views=res.get("held_views") or [])


def daylight_warnings(rec: Optional[dict]) -> list[str]:
    """The build warnings of a daylight record (pure): a view with no hour that puts the sun behind the camera (the nearest hour
    was taken) and a view whose every hour the sunlit check refused (review L7 R2: the next hour or round L5's sun was taken). A drawn
    north's kept sun is a decision, not a warning. Looks round L9 (review R5): a view whose planned hour was refused, missing from the
    ranking or kept as measured (``hour.planned_note``) is a warning too."""
    out = []
    for n, v in ((rec or {}).get("views") or {}).items():
        h = v.get("hour") or {}
        if h.get("note") and (h.get("fallback") in ("refused", "next_hour") or (not h.get("fallback") and not v.get("feasible"))
                              or h.get("planned_note")):
            out.append(f"exterior daylight {n}: {h['note']}")
    return out


def daylight_lines(rec: Optional[dict], skies: bool = False) -> list[str]:
    """The build log lines of a daylight record (pure): one summary and one per view (the hour, or the nearest hour and its
    note; with ``skies`` the first sky candidate's turn)."""
    if not rec:
        return []
    if not rec.get("applied"):
        return [f"EXTERIOR_DAYLIGHT not applied: {rec.get('reason')}"] if not skies else []
    out = []
    if not skies:
        out.append(f"EXTERIOR_DAYLIGHT latitude {rec['latitude_deg']:g} ({rec['latitude_source']}), north "
                   f"{'drawn' if rec['north_drawn'] else 'assumed, path turned ' + format(rec['north_turn_deg'], 'g') + ' degrees'}: "
                   f"{rec['reason']}")
    for n, v in rec["views"].items():
        if not skies:
            h = v["hour"]
            out.append(f"EXTERIOR_DAYLIGHT {n}: {h['rule']}" + (f"; note: {h['note']}" if h.get("note") else ""))
        else:
            cands = (v.get("sky") or {}).get("candidates") or []
            if cands:
                out.append(f"EXTERIOR_DAYLIGHT {n}: sky {cands[0]['hdri']} turned {cands[0]['rotation_deg']:+g} degrees "
                           f"(blue score {cands[0]['score']:.2f}; {len(cands)} candidate(s))")
            else:
                out.append(f"EXTERIOR_DAYLIGHT {n}: no pure sky candidate ({(v.get('sky') or {}).get('reason')})")
    return out


def load_pure_sky(path: str) -> dict:
    """The measures of one pure-sky HDRI file (bpy): ``{"stats": materials.puresky_stats, "sample": the low-resolution copy
    (``daylight.downsample``), "file"}``; raises on an unreadable image."""
    import bpy
    import numpy as np

    from wenart.blender import daylight as DL
    from wenart.blender import materials as M

    image = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    w, h = (int(v) for v in image.size)
    if w <= 0 or h <= 0:
        raise ValueError(f"{path}: empty image")
    px = np.empty(w * h * int(image.channels), dtype=np.float32)
    image.pixels.foreach_get(px)
    pix = px.reshape(h, w, int(image.channels))
    return {"stats": M.puresky_stats(pix), "sample": DL.downsample(pix), "file": os.path.abspath(path)}


def apply_daylight_skies(rec: dict, world: dict, sky_choice: dict, hdris: dict, assets_dir: Optional[str],
                         loader=None) -> dict:
    """Looks round L7: per view the pure skies it may be given and the world numbers of its sun (changes ``rec`` in place and
    returns it). The skies are those of the mood's classes whose sun stands within ``sun_elevation_tol_deg`` of the view's sun
    elevation that are on the volume (``hdri_file``); each is measured on itself (``daylight.sky_profile``) and turned
    (``daylight.choose_rotation``); the list is ranked (``daylight.rank_candidates``) and every view keeps it as
    ``sky.candidates`` (best first) with ``sky.reason``. ``world``: the exterior world record (the sun lamp's strength and the
    sky calibration give the per-elevation Background strength and disc intensity). A world whose cloud layer is not built has no
    candidates (the physical sky stays) but its views still get the sun's numbers. ``loader(path)`` replaces ``load_pure_sky``."""
    from wenart.blender import daylight as DL
    from wenart.blender import materials as M

    if not rec.get("applied"):
        return rec
    clouds = (world or {}).get("clouds") or {}
    classes = tuple(sky_choice.get("classes") or M.EXTERIOR_SKY_LOOK["default_classes"])
    tol = float(M.EXTERIOR_SKY_LOOK["sun_elevation_tol_deg"])
    load = loader or load_pure_sky
    cal = (world or {}).get("sky_calibration") or {}
    lamp = (world or {}).get("sun_lamp_wm2")
    cache: dict = {}

    def loaded(hid: str) -> Optional[dict]:
        if hid not in cache:
            path = hdri_file(hdris, assets_dir, {"lighting": {"hdri": hid}})
            try:
                cache[hid] = load(path) if path else None
            except Exception as exc:  # noqa: BLE001 - one unreadable sky leaves the others
                cache[hid] = None
                rec.setdefault("skipped_skies", {})[hid] = f"{type(exc).__name__}: {exc}"
        return cache[hid]

    for name, v in rec["views"].items():
        el, az = float(v["sun"]["elevation_deg"]), float(v["sun"]["azimuth_deg"])
        strength = M.exterior_sky_strength(lamp, el, cal.get("mood_strength", 1.0), cal.get("mood_factor", 1.0))["strength"]
        v["world"] = {"strength": strength, "elevation_deg": el,
                      "sun_intensity": M.sky_sun_intensity(lamp, world_strength=strength) if world.get("sun_disc") else None}
        v["sky"] = {"candidates": [], "reason": None}
        if not clouds.get("used"):
            v["sky"]["reason"] = f"no cloud layer in the world ({clouds.get('reason') or 'none chosen'}): the physical sky"
            continue
        cands = []
        for choice in DL.sky_choices(classes, el, tol):
            ld = loaded(choice["hdri"])
            if ld is None:
                continue
            profile = DL.sky_profile(ld["sample"], v["window"]["band_deg"])
            turn = DL.choose_rotation(profile, ld["stats"]["sun_u"], az, v["window"])
            plan = M.exterior_cloud_plan(dict(world, sun_elevation_deg=el, sun_azimuth_deg=az), ld["stats"])
            base = dict(choice, rotation_deg=turn["rotation_deg"], score=turn["score"], consistent=turn["consistent"],
                        consistent_score=turn["consistent_score"], consistent_rotation_deg=turn["consistent_rotation_deg"],
                        hdri_sun_azimuth_deg=turn["hdri_sun_azimuth_deg"], rule=turn["rule"], sun_u=ld["stats"]["sun_u"],
                        gain=plan["gain"], clip=plan["clip"], file=ld["file"])
            cands.append(base)
            if not turn["consistent"]:      # the sun-consistent turn of the same sky stays as a later try
                cands.append(dict(base, rotation_deg=turn["consistent_rotation_deg"], score=turn["consistent_score"], consistent=True,
                                  rule="the sun-consistent turn (the HDRI's sun at the lamp's azimuth)",
                                  hdri_sun_azimuth_deg=round(az, 3)))
        v["sky"]["candidates"] = DL.rank_candidates(cands)
        v["sky"]["reason"] = (f"{len(v['sky']['candidates'])} candidate(s) of classes {'/'.join(classes)} within {tol:g} degrees of the "
                              f"sun's {el:.1f} degrees elevation" if cands else
                              f"no pure sky of class {'/'.join(classes)} within {tol:g} degrees of the sun's {el:.1f} degrees "
                              f"elevation is on the volume: the physical sky")
    return rec


def exterior_light_record(sunny_log: dict, world: Optional[dict]) -> dict:
    """What the exterior look of a build decided (pure; looks round L5), for the render manifest's per-view
    ``exterior_light`` (``render.exterior_light_for``): ``{"sky": {hdri, shown, class, classes, sun_deg, sun_offset_deg, used, reason,
    azimuth_error_deg}, "sun": {azimuth_deg, elevation_deg, turn, north_drawn}, "views": {name: modelling record}, "haze":
    {density_per_m, reach_m, transmittance_over_reach}, "inferred": True}``. Every part is inferred (the documents draw
    no sky, no sun disc and no haze)."""
    from wenart.blender import site as S

    world = world or {}
    clouds = world.get("clouds") or {}
    # the choice's own fields are in ``clouds`` (``materials.exterior_sky_clouds`` keeps them there): ``hdri`` is the sky the
    # choice wanted (also when it is refused or its file is missing), ``shown`` the one the camera sees ("physical" then)
    sky = {"hdri": clouds.get("hdri"), "shown": world.get("exterior_sky") or "physical", "class": clouds.get("class"),
           "classes": clouds.get("classes"), "sun_deg": clouds.get("sun_deg"), "sun_offset_deg": clouds.get("sun_offset_deg"),
           "used": bool(clouds.get("used")), "reason": clouds.get("reason") or "no sky decision recorded",
           "azimuth_error_deg": clouds.get("azimuth_error_deg")}
    sun = dict(sunny_log.get("sun") or {})
    if sunny_log.get("elevation"):
        sun.setdefault("elevation_deg", sunny_log["elevation"].get("elevation_deg"))
        sun["elevation_step"] = sunny_log["elevation"].get("reason")
    sun.update(turn=sunny_log.get("turn"), north_drawn=sunny_log.get("north_drawn"), inferred=True)
    views = dict(sunny_log.get("views") or {})
    daylight = dict(sunny_log.get("daylight") or {})
    day_views = daylight.pop("views", None) or {}
    for name, d in day_views.items():            # looks round L7: each view's hour and its sky candidates
        views[name] = dict(views.get(name) or {}, daylight=d)
    return {"sky": sky, "sun": sun, "views": views, "daylight": daylight or None,
            "haze": {"density_per_m": S.HAZE["density"], "reach_m": S.HAZE["reach_m"],
                     "transmittance_over_reach": S.AERIAL["reach_transmittance"]},
            "inferred": True}


def unverified_items(building: dict) -> list[dict]:
    """The rooms and pieces the unverified stripes mark (pure; Milestone 11 decision D3): ``[{"id", "kind": room |
    furniture, "level_id"}]``. With ``markers_in_final: false`` (the default) the renders show no stripes; the
    scene manifest lists these items so the report and the debug images can name them."""
    out = []
    for room in building.get("rooms") or []:
        if room.get("status") == "unverified":
            out.append({"id": room["id"], "kind": "room", "level_id": room.get("level_id")})
    from wenart.blender.shell import piece_built     # M12: unknown / no-model pieces are not built either

    for piece in building.get("furniture") or []:
        if piece.get("status") == "unverified" and piece_built(piece):
            out.append({"id": piece["id"], "kind": "furniture", "level_id": piece.get("level_id")})
    return out


def openings_through_roof(building: dict, level: dict, cut: dict | None) -> list[str]:
    """Warnings for the doors and windows of the level under the roof whose top lies above the roof
    underside at their wall (pure): the drawings disagree (a window drawn higher than the knee wall); the
    opening is built as drawn and shows through the roof."""
    from wenart.blender import geom2d, shell
    from wenart.blender import roof as R

    if not cut:
        return []
    walls = {w["id"]: w for w in building["walls"] if w["level_id"] == level["id"]}
    out = []
    for o in building["openings"]:
        wall = walls.get(o.get("wall_id"))
        if o["level_id"] != level["id"] or wall is None or o.get("type") not in ("door", "window"):
            continue
        cx, cy, _ = shell.opening_centre_on_wall(o, wall)
        _bottom, top, _ = shell.opening_vertical(o, level, False)
        under = geom2d.surface_z(R.cut_planes_for(cut, wall["id"], wall, (cx, cy)), cx, cy)   # 27 Oct: stepped roofs
        if top > under + 1e-3:
            out.append(f"{o['id']}: its top ({top:.2f} m) is above the roof underside at its wall ({under:.2f} m); "
                       f"built as drawn, it shows through the roof")
    return out


def pieces_above_ceiling(building: dict, level: dict) -> list[str]:
    """Warnings for the furniture of a level under the roof that is taller than its sloped ceiling at a
    footprint corner (pure; ``level["ceiling_planes"]``): the piece is built as given and shows through the
    ceiling; the layout and fit stages decide sizes."""
    from wenart import geometry as G
    from wenart.blender import geom2d
    from wenart.blender import shell as SH
    from wenart.blender.parametric import piece_bbox

    planes = level.get("ceiling_planes")
    if not planes:
        return []
    out = []
    for piece in building.get("furniture") or []:
        if piece.get("level_id") != level["id"] or not SH.piece_built(piece) or piece.get("type") == "stair":
            continue
        fp = piece["footprint"]
        # a wall-hung piece (mount_bottom_m, §1.6b row 15) hangs that high above the floor
        top = float(level["elevation"]) + float(piece.get("mount_bottom_m") or 0.0) + float(piece_bbox(piece)[2])
        corners = G.rotated_rectangle(fp["center"], fp["size"], float(fp.get("rotation_deg") or 0.0))
        # 31 Oct 2026: under a dormer its ceiling (the level's ``ceiling_dormers``, dormers.py)
        low = min(geom2d.raised_surface_z(planes, x, y, level.get("ceiling_dormers")) for x, y in corners)
        if top > low + 1e-3:
            out.append(f"{piece['id']}: {piece.get('type')} with its top {top - float(level['elevation']):.2f} m "
                       f"above the floor stands where the sloped ceiling is {low - float(level['elevation']):.2f} m "
                       f"high; it shows through the ceiling")
    return out


# Hostless decor that stands on the floor (a piece taller than the sloped ceiling over it would show through the
# roof) and decor hung flush under the ceiling.
FLOOR_DECOR_TYPES = ("plant_large", "plant", "sculpture", "basket")
# M11: a ceiling light under a slope hangs no lower than this above the floor. Fix round after P5: the copy of
# wenart.furniture.decor.MIN_LIGHT_BOTTOM_M (that module imports shapely, which Blender's Python has not; pinned equal
# in tests/test_m13_p5_fixround.py), checked for every hostless ceiling light under the roof, flush or not.
MIN_LIGHT_BOTTOM_M = 2.0
# Fix round after P6a, part I2 (22-23 Oct 2026; D_decor's ask, verify:look:1 step 5): curtains and blinds under the
# roof stay under the slope. The copies of wenart.furniture.decor.WINDOW_DECOR_TYPES and WINDOW_DECOR_CEILING_CLEAR_M
# (pinned equal in tests/test_m13_p6a_sky.py) and the decor stage's smallest curtain (decor_ai: a curtain 0.3 m tall
# or less is left out).
WINDOW_DECOR_TYPES = ("curtain", "blind")
WINDOW_DECOR_CEILING_CLEAR_M = 0.02
WINDOW_DECOR_MIN_H_M = 0.3
# Fix round after P6a (23 Oct 2026), review: the decor stage's rounding (decor_ai.window_items writes center[2] and
# size[2] to the millimetre from a ceiling read to 0.1 mm), so a curtain or blind it sized under the slope may stand up
# to 1 mm over the bound; such an item is kept as placed (P6a's dec_L1_005 / 014: size 1.009 against 1.0086).
WINDOW_DECOR_ROUND_TOL_M = 1e-3


def camera_building(building: dict, not_built) -> dict:
    """The building the camera search of a level sees (pure; fix round after P5, 22 Oct 2026): ``building`` without
    the decor ``decor_under_roof`` left out (``not_built``: [{id, ...}], a ceiling light under a low slope, a floor
    plant taller than the slope), so a fallback camera does not keep away from a light that is not built
    (``camsearch.floor_decor_rects``). P5's committed building still lists ``dec_L1_011`` (bottom 1.155 m): searched
    with it, ``cam_r_L1_banyo_1`` would stand at (7.02, 10.43) instead of (7.02, 10.63). ``building`` itself when
    nothing was left out."""
    ids = {n.get("id") for n in not_built or () if n.get("id") is not None}
    if not ids:
        return building
    return dict(building, decor=[d for d in building.get("decor") or [] if d.get("id") not in ids])


def ceiling_voids(slabs: dict | None) -> dict:
    """``{level id: [polygons]}``: the openings of the slab above each level of the slab plan (pure; fix round after
    P5, 22 Oct 2026), the ceiling openings the shell cuts (``shell.build_floors_ceilings``' ``ceiling_voids``), for
    the light rig's ceiling fixtures (``lighting.build_lighting``). P5's open stair core r_L0_merdiven had its
    ceiling fixture in the slab's opening, under no ceiling. ``{}`` without a slab plan."""
    out: dict = {}
    for level_id, entry in ((slabs or {}).get("by_level") or {}).items():
        above = (entry or {}).get("above")
        out[level_id] = [[list(p[:2]) for p in v] for v in (above or {}).get("voids") or [] if len(v) >= 3]
    return out


# 30 Oct 2026 (lesson UL128, user: "Some frames coming out of the roof it needs fixing"; real04 run 20261029-201533-full:
# the bathroom's towel rails and shelves under a 0.81 m slope, its floor-to-ceiling terrazzo panels 2.45 m under a
# 1.87 m one, all through the roof): every hostless decor type is held under the slope by ``decor_under_roof``, but
# the ones placed elsewhere: a pendant (``furniture.pendant_hang``), a rug (flat), wall art and mirrors (hung by
# ``furniture.wall_art_placement`` under the slope over them).
UNDER_ROOF_PLACED_TYPES: tuple[str, ...] = ("pendant_light", "rug", "wall_art", "mirror")
# ... and a floor-to-ceiling item follows the slope: shorter from the top (its bottom kept) down to this height
STRETCH_UNDER_ROOF: dict[str, float] = {"feature_panel": 0.60}


def decor_under_roof(building: dict, level: dict) -> tuple[list[dict], list[str], list[dict]]:
    """``(decor, warnings, not_built)``: the building's decor list with the hostless decor of a level under the roof
    fitted to its sloped ceiling (pure; ``level["ceiling_planes"]``, ``furniture.ceiling_above``). 30 Oct 2026 (UL128):
    every hostless type but ``UNDER_ROOF_PLACED_TYPES``, not only the floor plants and the ceiling lights: a wall item
    with its bottom given (a towel rail, a shelf, a paper holder, an intercom) whose top would reach over the slope is
    not built (``not_built``, with the reason), a ``STRETCH_UNDER_ROOF`` panel is made shorter from the top. real02's exterior
    views showed attic decor outside the roof: ceiling lights placed at the flat ceiling height (``center[2]``) hung
    above the roof, and 1.6 m floor plants stood where the sloped ceiling is under 0.9 m high. A ceiling light whose given
    height reaches over the ceiling loses ``center[2]`` (the builder then hangs it flush under the slope); a floor
    piece taller than the ceiling over it is not built (``not_built``, with the reason). Pendants already lower
    themselves (``furniture._create_decor``). The decor placer should respect the slope in the first place.

    Fix round after P5 (22 Oct 2026): every hostless ceiling light is held to ``MIN_LIGHT_BOTTOM_M`` before it is
    kept, not only one that reaches over the ceiling: its bottom is its given height when it fits under the slope,
    else the flush height (the ceiling over it minus its height). A light with no height counts as flush (the
    builder hangs it flush), never as 0. Since the fix round after P4a the decor stage hangs its lights flush under
    the slope, so P5's ``dec_L1_011`` (1.155 m above the floor, 1.5 cm under the lens of ``cam_r_L1_banyo_1``),
    ``dec_L1_009`` (1.716 m) and ``dec_L1_013`` (1.155 m) passed the old "fits" keep and were built.

    Fix round after P6a, part I2 (22-23 Oct 2026; verify:look:1 step 5): a hostless curtain or blind
    (``WINDOW_DECOR_TYPES``) with its bottom given (``center[2]``) keeps its top ``WINDOW_DECOR_CEILING_CLEAR_M`` under
    the sloped ceiling over its footprint: a taller one is made shorter from the top (``size[2]``, its bottom kept;
    a warning), and one with ``WINDOW_DECOR_MIN_H_M`` or less left is not built (``not_built``, with the reason). The
    decor stage sizes them under the slope since this round (``wenart.furniture.decor_ai.window_items``); this is the
    builder's bound for any other source, e.g. an agent roof override applied after the decor stage (the committed
    real04 building carries a 45 degree one). P6a hung dec_L1_005 / dec_L1_014 (top 2.25 m) under a 1.83 m slope:
    both showed 0.4 m through the mansard roof."""
    from wenart.blender import furniture as F
    from wenart.blender import parametric as P

    decor = list(building.get("decor") or [])
    if not level.get("ceiling_planes"):
        return decor, [], []
    out, warnings, not_built = [], [], []
    for item in decor:
        dtype = item.get("type")
        center = list(item.get("center") or [])
        if item.get("level_id") == level["id"] and item.get("host_id") is None and dtype in WINDOW_DECOR_TYPES \
                and len(center) > 2 and center[2] is not None:
            kept, warning, dropped = _window_decor_under_roof(item, level, F, P)
            if kept is not None:
                out.append(kept)
            if warning:
                warnings.append(warning)
            if dropped is not None:
                not_built.append(dropped)
            continue
        if item.get("level_id") != level["id"] or item.get("host_id") is not None or len(center) < 2 \
                or dtype in UNDER_ROOF_PLACED_TYPES or dtype not in P.DECOR_TYPES \
                or F.under_sky(level, item.get("room_id")):          # 30 Oct 2026: a terrace has no ceiling
            out.append(item)
            continue
        w, d, h = P.decor_size(dtype, item.get("size") or [0.4, 0.4])
        ceiling, _how = F.ceiling_above(level, center, (w, d), float(item.get("rotation_deg") or 0.0))
        has_z = len(center) > 2 and center[2] is not None
        z = float(center[2]) if has_z else 0.0
        fits = z + h <= ceiling + 1e-3
        if not fits and dtype in STRETCH_UNDER_ROOF and dtype != "ceiling_light":
            # 30 Oct 2026 (UL128): a floor-to-ceiling panel follows the slope: shorter from the top, its bottom kept
            room = round(ceiling - WINDOW_DECOR_CEILING_CLEAR_M - z, 4)
            if room >= STRETCH_UNDER_ROOF[dtype] - 1e-9:
                out.append(dict(item, size=list(item.get("size") or [w, d])[:2] + [room]))
                warnings.append(f"{item.get('id')}: {dtype} top {z + h:.2f} m above the floor, the sloped ceiling "
                                f"over it is {ceiling:.2f} m high: made {h - room:.2f} m shorter from the top "
                                f"({room:.2f} m tall, its bottom kept; UL128)")
                continue
        if dtype == "ceiling_light":
            # M11 pod G2b (real02 attic bathroom, ceiling 1.45 m) and P5 (real04 L1 bathroom, 1.27 m): a light hung
            # under such a low slope hangs at eye height, in front of the camera (depth 0.05 m); it is not built.
            # Fix round after P5: checked before the "fits" keep; a light with no height hangs flush.
            bottom = z if (has_z and fits) else ceiling - h
            if bottom < MIN_LIGHT_BOTTOM_M - 1e-9:
                reason = (f"ceiling light: the sloped ceiling over it is {ceiling:.2f} m high, its bottom "
                          f"{'is' if has_z and fits else 'would be'} {bottom:.2f} m above the floor "
                          f"(< {MIN_LIGHT_BOTTOM_M} m)")
                warnings.append(f"{item.get('id')}: {reason}; not built")
                not_built.append({"id": item.get("id"), "type": dtype, "reason": reason})
                continue
        if fits:
            out.append(item)
            continue
        if dtype == "ceiling_light":
            out.append(dict(item, center=center[:2]))
            warnings.append(f"{item.get('id')}: ceiling light at {z:.2f} m above the floor, the sloped ceiling over it "
                            f"is {ceiling:.2f} m high: hung flush under the slope instead")
            continue
        reason = (f"{dtype} {z + h:.2f} m high where the sloped ceiling is {ceiling:.2f} m high: it would show "
                  f"through the roof")
        warnings.append(f"{item.get('id')}: {reason}; not built")
        not_built.append({"id": item.get("id"), "type": dtype, "reason": reason})
    return out, warnings, not_built


def _window_decor_under_roof(item: dict, level: dict, F, P) -> tuple[dict | None, str | None, dict | None]:
    """``(item to build or None, warning or None, not_built record or None)`` of one hostless curtain or blind under
    the roof (``decor_under_roof``, fix round after P6a part I2; pure): its top at most ``WINDOW_DECOR_CEILING_CLEAR_M``
    under the lowest ceiling over its footprint (``furniture.ceiling_above``), its bottom (``center[2]``) kept. Fix
    round after P6a (23 Oct 2026), review: an item at most ``WINDOW_DECOR_ROUND_TOL_M`` over that bound (the decor
    stage's millimetre rounding) is kept as placed, with no warning: with the old 1e-6 every attic curtain the decor
    stage sized under the slope (real04 P6a dec_L1_005 / 014, real02 P4a dec_L1_005 / 018) was "made 0.00 m shorter",
    and a roller blind of 0.3 m or less sized right would not have been built."""
    dtype = item.get("type")
    w, d, h = P.decor_size(dtype, item.get("size") or [0.4, 0.4])
    center = list(item["center"])
    ceiling, _how = F.ceiling_above(level, center, (w, d), float(item.get("rotation_deg") or 0.0))
    bottom = float(center[2])
    room = ceiling - WINDOW_DECOR_CEILING_CLEAR_M - bottom
    if bottom + h <= ceiling - WINDOW_DECOR_CEILING_CLEAR_M + WINDOW_DECOR_ROUND_TOL_M + 1e-9:
        return item, None, None
    if room <= WINDOW_DECOR_MIN_H_M + 1e-9:
        reason = (f"{dtype}: the sloped ceiling over it is {ceiling:.2f} m high; from its bottom at {bottom:.2f} m "
                  f"only {max(0.0, room):.2f} m are left {WINDOW_DECOR_CEILING_CLEAR_M} m under the slope "
                  f"(<= {WINDOW_DECOR_MIN_H_M} m)")
        return None, f"{item.get('id')}: {reason}; not built", {"id": item.get("id"), "type": dtype, "reason": reason}
    size = list(item.get("size") or [w, d])[:2] + [round(room, 4)]
    warning = (f"{item.get('id')}: {dtype} top {bottom + h:.2f} m above the floor, the sloped ceiling over it is "
               f"{ceiling:.2f} m high: made {h - room:.2f} m shorter from the top ({room:.2f} m tall, its bottom kept)")
    return dict(item, size=size), warning, None


def interior_camera_fields(plan: dict, variant: str) -> dict:
    """The Milestone 10 camera fields of an interior camera plan (pure; §1.6b row 11): ``kind`` interior,
    ``variant``, ``view`` null, ``sides`` [], ``region_id`` null, ``dropped_reason`` null. Returns ``plan``."""
    plan.setdefault("kind", "interior")
    plan["variant"] = variant
    for key, value in (("view", None), ("sides", []), ("region_id", None), ("dropped_reason", None)):
        plan.setdefault(key, value)
    return plan


def variant_summary(building_all: dict, prep: dict) -> dict:
    """The scene manifest's ``variant`` (pure): the built variant with its ``rooms_changed`` /
    ``exterior_changed`` (filled by the build: the building's, else computed; their source) and what it
    renders (``views_for``)."""
    from wenart import views as V

    rec = V.variant_record(building_all, prep["variant"])
    changes = prep["changes"]
    return {"id": rec["id"], "label": rec.get("label"), "base": V.is_base_variant(rec),
            "levels": list(rec.get("levels") or []), "changes": rec.get("changes") or [],
            "rooms_changed": changes["rooms_changed"], "exterior_changed": changes["exterior_changed"],
            "source": changes["source"], "computed": changes["computed"], "same_as": changes["same_as"],
            "views": prep["views"]}


def variants_summary(building_all: dict) -> list[dict]:
    """Every variant of the building with its ``rooms_changed`` / ``exterior_changed`` (pure)."""
    from wenart import views as V

    out = []
    for rec in V.building_variants(building_all):
        ch = V.variant_changes(building_all, rec["id"])
        out.append({"id": rec["id"], "label": rec.get("label"), "base": V.is_base_variant(rec),
                    "levels": list(rec.get("levels") or []), "rooms_changed": ch["rooms_changed"],
                    "exterior_changed": ch["exterior_changed"], "source": ch["source"]})
    return out


def add_room_ids(manifest_objects: list[dict], rooms_by_opening: dict[str, list[str]], level_id: str) -> None:
    """``room_ids`` on every door, window and plain-opening entry of the level
    (the rooms whose polygon edge carries it, ``cameras.opening_rooms``)."""
    for entry in manifest_objects:
        if entry.get("kind") in ("door", "window", "opening") and entry.get("level_id") == level_id:
            entry["room_ids"] = list(rooms_by_opening.get(entry["wenart_id"], []))


BOX3D_KINDS: tuple[str, ...] = ("furniture", "furniture_proxy", "decor")
# 30 Oct 2026 (UL128): the door parts too (frame, leaf, handle, a library door's model), so the roof checks
# (exterior_checks X2, model review M31) measure them; a door part without a mesh is no warning
BOX3D_OPENING_KINDS: tuple[str, ...] = ("door",)


def add_box3d(manifest_objects: list[dict], warnings: list[str]) -> None:
    """``box3d`` on every furniture, proxy and decor entry: the world box of
    the object's mesh as built, in the piece frame (``rotation_deg`` of the
    entry), see ``geom2d.oriented_box``. 30 Oct 2026: and on every door part
    (``BOX3D_OPENING_KINDS``), in its tightest plan frame (``tight_rotation``). 30 Oct 2026 (real04 run 201533: a
    freestanding library tub's fitted box seen in a frame corner its rounded end leaves empty): a furniture entry's box
    also carries the mesh's convex plan ``outline`` (``geom2d.plan_outline``, in the box frame about its centre), the
    shape the GPU index-pass test models the piece with."""
    import bpy

    from wenart.blender import geom2d

    for entry in manifest_objects:
        opening = entry.get("kind") in BOX3D_OPENING_KINDS
        if entry.get("kind") not in BOX3D_KINDS and not opening:
            continue
        ob = bpy.data.objects.get(entry["name"])
        if ob is None or ob.type != "MESH" or not len(ob.data.vertices):
            if not opening:
                warnings.append(f"{entry['name']}: no mesh object to measure; box3d left out")
            continue
        mw = ob.matrix_world
        points = [tuple(mw @ v.co) for v in ob.data.vertices]
        rot = tight_rotation(points) if opening else float(entry.get("rotation_deg") or 0.0)
        entry["box3d"] = geom2d.oriented_box(points, rot)
        if entry.get("kind") == "furniture":
            entry["box3d"]["outline"] = geom2d.plan_outline(points, rot, entry["box3d"]["center"][:2])


def tight_rotation(points, step_deg: int = 5) -> float:
    """The plan angle (degrees, a multiple of ``step_deg`` in 0-175) whose box round ``points`` has the smallest
    plan area (pure; 30 Oct 2026): a door part in a wall at any angle, its leaf open or closed, gets a tight box."""
    pts = [(float(p[0]), float(p[1])) for p in points]
    if len(pts) < 2:
        return 0.0
    pts = pts[::max(1, len(pts) // 2000)]         # the angle from a sample; the box itself takes every point
    best, best_area = 0.0, None
    for deg in range(0, 180, int(step_deg)):
        r = math.radians(deg)
        c, s = math.cos(r), math.sin(r)
        us = [c * x + s * y for x, y in pts]
        vs = [-s * x + c * y for x, y in pts]
        area = (max(us) - min(us)) * (max(vs) - min(vs))
        if best_area is None or area < best_area - 1e-12:
            best, best_area = float(deg), area
    return best


def preview_mapping(x0: float, y0: float, x1: float, y1: float, px_per_m: float = PREVIEW_PX_PER_M) -> dict:
    """Resolution, orthographic scale and covered area of a top-down preview
    of the box ``x0, y0, x1, y1`` (metres) at ``px_per_m`` (pure).

    The resolution rounds the box up to whole pixels and the ortho scale is
    set so a pixel is exactly ``1 / px_per_m`` metres; the covered area is
    centred on the box. Pixel ``u = (x - bx0) / m``, ``v = (by1 - y) / m``
    with ``bbox_m = [bx0, by0, bx1, by1]`` and ``m = m_per_px``."""
    m = 1.0 / float(px_per_m)
    res_x = max(16, int(math.ceil(round((x1 - x0) * px_per_m, 6))))
    res_y = max(16, int(math.ceil(round((y1 - y0) * px_per_m, 6))))
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    half_w, half_h = res_x * m / 2.0, res_y * m / 2.0
    return {"resolution": [res_x, res_y], "m_per_px": m, "ortho_scale": max(res_x, res_y) * m,
            "bbox_m": [round(cx - half_w, 6), round(cy - half_h, 6), round(cx + half_w, 6), round(cy + half_h, 6)]}


def render_top_down(scene, building: dict, level: dict, level_collections: dict, png: Path,
                    samples: int, hide_collections=()) -> dict | None:
    """Orthographic top view of one level at 100 px/m: ceilings and other
    levels hidden for the shot, then restored. Returns the ``preview_maps``
    entry ``{png, bbox_m, m_per_px, resolution}`` (None when the level has
    no geometry). ``hide_collections`` (Milestone 10: roof, site, exterior)
    are hidden for the shot as well."""
    import bpy

    from wenart import geometry as G
    from wenart.blender import common

    walls = [w for w in building["walls"] if w["level_id"] == level["id"]]
    pts = [w["start"] for w in walls] + [w["end"] for w in walls]
    for r in building["rooms"]:
        if r["level_id"] == level["id"]:
            pts.extend(r["polygon"])
    if not pts:
        return None
    x0, y0, x1, y1 = G.bbox(pts)
    x0 -= PREVIEW_MARGIN_M
    y0 -= PREVIEW_MARGIN_M
    x1 += PREVIEW_MARGIN_M
    y1 += PREVIEW_MARGIN_M
    mapping = preview_mapping(x0, y0, x1, y1)
    cam = bpy.data.cameras.new("top_preview")
    cam.type = "ORTHO"
    cam.sensor_fit = "AUTO"     # ortho_scale spans the larger image side
    cam.ortho_scale = mapping["ortho_scale"]
    cam.clip_start = 0.1
    cam.clip_end = 100.0
    ob = bpy.data.objects.new("top_preview", cam)
    top_z = float(level["elevation"]) + float(level["ceiling_height"])
    ob.location = ((x0 + x1) / 2.0, (y0 + y1) / 2.0, top_z + 10.0)
    ob.rotation_euler = (0.0, 0.0, 0.0)  # looking down -Z, image up = +Y (north)
    scene.collection.objects.link(ob)

    hidden = []
    for lid, col in level_collections.items():
        for o in col.objects:
            if lid != level["id"] or o.get("wenart_kind") == "ceiling":
                if not o.hide_render:
                    o.hide_render = True
                    hidden.append(o)
    for col in hide_collections:
        for o in col.objects:
            if not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    old = (scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath,
           scene.cycles.samples, scene.render.image_settings.file_format, scene.render.image_settings.color_mode)
    scene.camera = ob
    scene.render.resolution_x, scene.render.resolution_y = mapping["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.engine = "CYCLES"
    scene.cycles.samples = max(1, samples)
    scene.cycles.use_denoising = samples >= 8
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    (scene.camera, scene.render.resolution_x, scene.render.resolution_y, scene.render.filepath,
     scene.cycles.samples, scene.render.image_settings.file_format, scene.render.image_settings.color_mode) = old
    for o in hidden:
        o.hide_render = False
    common.delete_object(ob)
    return {"png": png.name, "bbox_m": mapping["bbox_m"], "m_per_px": mapping["m_per_px"],
            "resolution": mapping["resolution"]}


def profiled_main(argv: list[str], path: str) -> int:
    """``main`` under cProfile (29 Oct 2026: real06's furniture phase took 1,023 s a build on the pod and 4 s here,
    the library models live on the volume only): the stats go to ``path`` (``pstats``), the 60 heaviest functions by
    cumulative and by own time to ``path + ".txt"``. Set by ``$WENART_PROFILE`` (scripts/jobs/profile_build.sh)."""
    import cProfile
    import io
    import pstats

    prof = cProfile.Profile()
    try:
        return prof.runcall(main, argv)
    finally:
        prof.dump_stats(path)
        text = io.StringIO()
        for key in ("cumulative", "tottime"):
            pstats.Stats(prof, stream=text).sort_stats(key).print_stats(60)
        Path(path + ".txt").write_text(text.getvalue(), encoding="utf-8")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    code = profiled_main(argv, os.environ["WENART_PROFILE"]) if os.environ.get("WENART_PROFILE") else main(argv)
    if code:
        sys.exit(code)
