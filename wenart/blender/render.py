"""Render the cameras of a built scene with Cycles (run inside Blender).

    blender -b outputs/<p>/scene/scene.blend --python wenart/blender/render.py -- \
        --cameras all|cam_a,cam_b --samples 256 --res 1920x1080 --out outputs/<p>/renders [--force] \
        [--exposure auto|off|<EV>] [--exposure-target 0.9] [--white-balance auto|off|fixed:r,g,b] \
        [--look-from <render_manifest.json>] [--hide ID[,ID] [--plug]] [--hide-sets 'cam:id;cam:id+plug'] \
        [--alt-look None] [--max-bounces N] [--no-denoise] [--ev-offset X] [--preview-quality Q]

Device: OPTIX, then CUDA, then CPU (printed as ``DEVICE=...``). Passes:
Combined, Depth (Z), Normal, Object Index (every proxy and opening has a
unique ``pass_index`` from the scene manifest) and Diffuse Color (Milestone
6, the pane mask of the window pull). Files per camera:
``<cam>.png`` (display-referred RGB8: AgX, look ``LOOK``, the camera's exposure
and white balance), ``<cam>_passes.exr`` (multilayer, half float, ZIP,
scene-linear: exposure and white balance never reach it),
``<cam>_preview.jpg`` (<= 300 KB), and the helper maps written with the
``wenart.views`` encoders (docs/milestone5.md §2.5): ``<cam>_index.png``
(uint16, pixel = pass index), ``<cam>_depth_mm.png`` (uint16 planar depth in
mm, 0 = no surface), ``<cam>_normal.png`` (RGB8 world normal, (0, 0, 0) =
no surface) and the legacy ``<cam>_depth.png`` (16-bit, per-view min..max,
near = dark). ``render_manifest.json`` lists per camera the samples, device
time, depth range, index values, ``index_stats`` (pixels and box per index),
the exposure record, the ``render_key`` and the camera's ``lens_mm`` /
``sensor_mm`` as rendered (Milestone 8: 18 or 16 mm for searched cameras;
a lens change is a scene change, so ``scene_sha256`` re-renders it); the pass index table keyed by
wenart id (identical to the scene manifest's) and the scene fingerprint
(``scene_sha256`` of ``scene.blend``).

Per-camera exposure and white balance (§2.4): before the final render a
metering pre-render at 1/8 resolution, 16 samples, no denoiser, no adaptive
sampling, with the Diffuse Direct / Indirect / Color passes on (off again
afterwards), written to a temporary EXR and read with Blender's
OpenImageIO. Interior pixels (not a window index, a surface hit, diffuse
albedo luminance >= 0.02) give the incident light Y = luminance(direct +
indirect), the colour-free light a grey card would meter; block means over
``width // 40`` px blocks, Y50 = median of the blocks that are >= 75 %
interior. ``view_settings.exposure = clamp(log2(target / Y50), -2, +8)``
rounded to 1/6 stop. White balance: the illuminant (sum of direct + indirect
over the interior, G = 1) raised to ``1 - residual`` (the residual keeps
part of the mood's colour: warm daylight 0.35, golden evening 0.5, cool
daylight 0, overcast 0, night 0.5) and normalised to luminance 1 becomes
``white_balance_whitepoint``. The mood is the scene property
``wenart_mood`` written by build.py. ``--look-from`` copies the EV and
whitepoint of another render manifest's entry instead (controls use it so a
hidden-object render has the look of the normal one).

Hidden-object controls (§2.6): ``--hide`` hides the objects with a pass
index whose wenart id (``proxy:`` dropped) is listed (a door's frame and
leaf, a window's frame and glass, a piece with its decor); ``--plug`` closes
the wall hole of a hidden door or window with a box (pass index 0) that
carries the wall's material slots, each face with the slot of the wall face
around the hole on its side (wet-room tiles, exterior plaster;
``plug_face_slots``), and switches its portal off. ``--hide-sets`` renders
several controls in one Blender process, each set into ``<out>/hide_<id>/``.
An unknown id, an unknown camera or a ``--look-from`` manifest without the
camera exits with 2 before anything is rendered.

Idempotent and resumable: the manifest is rewritten after every camera, so a
killed run keeps what it rendered. A camera is reused ("skipped") only when
its PNG, EXR, preview and helper maps exist, and its manifest entry carries
the fingerprint of the current scene.blend and the same ``render_key``
(first 16 hex of sha256 over samples, resolution, denoiser, exposure mode,
target, limits or look-from values, white-balance mode, passes, hidden and
plugged ids and ``RENDER_CODE_VERSION``); an entry without a render key
(Milestone 4) is stale. A reused camera's statistics are read again from
the EXR and its measured seconds and exposure are kept. Anything else is
rendered again and the reason is printed. A ``--cameras`` subset merges into
the previous manifest; entries of cameras that no longer exist in the scene
are dropped with a warning and listed under ``dropped_stale`` (camera,
reason, the entry's ``scene_sha256`` and ``render_key``, the names of its
files). The files are never deleted; ``dropped_stale`` is
carried over by later runs while files of the camera remain and it has no
entry again; readers take views from ``renders`` only. Looks round L8 (15 Dec
2026, real13 / real19 of the run of 15 Dec: the dropped cameras' files lay
beside today's renders under the same names and a sheet showed them as
today's): before anything is rendered the files of every dropped camera move
into ``<out>/stale/<camera>/`` with a ``stale.json`` (reason, scene hash,
render key, the run it came from when the item names it, the job that moved them (``WENART_RUN_ID``), the files),
the manifest item says where (``stale_dir``), and a results folder holds only
the run's own renders (``wenart.stale_renders``; contract
``contracts.check_render_stale``). ``--force``
re-renders everything asked.

Why no compositor: Blender 5.x replaced ``scene.node_tree`` by
``compositing_node_group`` and reworked the File Output node; the multilayer
EXR output needs none of that, and the passes are read back with the OpenImageIO
module bundled with Blender (3.1 in 5.2.2). Render Result pixels cannot be
read in background mode (5.2.2), so metering also goes through an EXR.

Milestone 6 (docs/milestone6.md §5 rows 7, 10-12; ``RENDER_CODE_VERSION``
``m6.1``):

- Window pull: the final render also writes the Diffuse Color pass (the EXR
  gains the layer Blender 5.2.2 names ``Diffuse Color``, older builds
  ``DiffCol``; the other passes are unchanged). After the render the Render
  Result is saved again at EV - k (Blender applies the view transform at
  save time: no second render) to a temporary PNG and read back with OIIO.
  Pane mask = window index and Diffuse Color luminance < 0.05 (the glass, not
  the frame), feathered over 3 px inwards (numpy, ``views.erode``). k = the
  smallest of 1..4 with pane clip <= 1 % and pane median > wall median (walls
  = ``views.regions`` ``struct:walls`` of the view); if none qualifies, the k
  with the lowest clip that keeps the panes brighter than the walls; with no
  wall pixels the clip rule alone; when no k keeps the panes brighter, no
  pull. The pulled panes are blended into ``<cam>.png`` and the preview
  (pixels outside the mask stay exactly as saved) and recorded as
  ``window_pull: {ev (-k), k, pane_ev, clip_before, clip_after, pane_px,
  pane_median, wall_median, rule}``, ``null`` when no pane is in view.
- ``--alt-look <look>`` (Milestone 6: ``"AgX - Punchy"``; Milestone 7: ``None``):
  also ``<cam>_alt_preview.jpg``, the Render
  Result saved with that look at the EV and, when the panes were pulled, at
  EV - k with the main image's k, blended with the same mask.
- Control and A/B flags (§6): ``--max-bounces N``, ``--no-denoise``,
  ``--ev-offset X`` (added to the auto, fixed or ``--look-from`` EV) and
  ``--preview-quality Q`` (one fixed JPEG quality, no size step-down); every
  one is part of the render key. ``--max-bounces N`` (the ``ctl_direct``
  control) sets N diffuse, glossy and volume bounces (``bounce_settings``);
  transmission and the total stay at >= 2 so a camera ray still passes both
  faces of the window glass (a Glass BSDF for camera rays: with
  ``max_bounces = 0`` every pane rendered black, review L1). The applied
  values are in the render key and the manifest (``bounces``).
- Deadline: once ``WENART_DEADLINE`` (epoch seconds, environment) is past,
  no new camera is rendered (cameras whose files can be reused still are);
  the manifest says ``incomplete: true`` and lists ``not_rendered``; exit 3.
  A not-rendered camera whose carried-over entry was rendered from another
  scene build loses that entry (listed under ``dropped_stale``, files kept),
  so no reader takes an older build's image for a view of this scene
  (review L2).
  Previews with a pull are written by Blender's JPEG writer from the
  blended PNG (``encode_preview``), the same encoder and quality as a direct
  save (decoded pixels equal).

Milestone 7 (docs/milestone7.md §6.1, user decision 6; ``RENDER_CODE_VERSION``
``m7.1``): the default look is ``AgX - Punchy`` (``LOOK``; Milestones 5-6 used
``None``). The view transform and the look are part of the render key, so a
render of another look is never reused. The window pull saves its EV - k
images with the same look (``save_display(..., look=LOOK)``), so the pulled
panes blend into a picture of one look. The A/B alternative is now the old
look: ``--alt-look None`` (``stages.ALT_LOOK``). EV and white balance are
metered scene-linear (before the view transform) and do not change.

Milestone 10 (docs/milestone10.md §3.3): an exterior camera (custom property
``wenart_camera_kind = exterior``, ``exterior.create_cameras``) meters its
facades: the meter mask keeps the surfaces whose world normal is nearly
horizontal (walls, not the ground, the roof or the sky; ``meter_stats``
``normal_z``) when they fill at least 2 % of the frame; the record says
``meter.metered``. Interior cameras are metered as before; render entries
carry ``room_id`` / ``level_id`` None for exterior views.

Milestone 13 (docs/milestone13.md §13.2 render.py, K5; ``RENDER_CODE_VERSION`` ``m13.1``):

- ``EXPOSURE_LIMITS = (-2.0, 3.0)``: the auto exposure never pushes a view more than +3 EV (the +6..+8 pushes of
  Milestone 11 smeared the denoiser and hid dark rooms). When the metered EV would pass the cap the render keeps
  +3 and writes a ``lighting_dark`` entry (the ``Violation`` shape: check ``lighting_dark``, severity major, or
  critical 2 stops over the cap, target the camera, ``room_id``, ``metrics`` ev_wanted / ev_used / ev_cap /
  incident_p50) on the camera's manifest entry and in the manifest's ``lighting_dark`` list, for the report (T8)
  and the agent. The A/B variants without the cap lever (``WENART_LIGHT_VARIANT`` ``m11`` and the single ``sun*`` /
  ``rig`` / ``shell`` levers, ``lighting.light_levers``; ``base`` before round 3) keep the Milestone 11 limits
  ``EXPOSURE_LIMITS_M11`` (-2..+8); production, ``base`` (round 3) and every run with ``evcap`` use the cap
  (``exposure_limits_for``). Pre-flight of pod P3: the floor (-2) was set under the M11 sun of 3 W/m²; it moves down
  by ``sun_floor_shift`` (log2 of the scene's sun lamp over 3 W/m², 8.4 stops at 1000 W/m²) so a sunlit facade or
  room is not held stops too bright; each entry's ``exposure.limits`` are the limits it was metered against and
  the manifest's ``exposure_floor`` records the sun and the shift (``exposure_limits`` stays the run's cap).
- ``--white-balance project``: one whitepoint for every view of a project. It comes from the previous render
  manifest of the folder (``white_balance_project``, so a re-render keeps it), else it is metered once before the
  loop; ``kelvin:<K>`` sets it from a colour temperature (the brief's ``render.white_balance_k``, wired through
  stages.render) through Blender's own conversion. The record says ``wb_mode: project`` and ``wb_source``; the
  render key carries the whitepoint, so a changed one re-renders. ``auto`` (per view) and ``off`` stay for the
  controls and the previews.
  Round 3 (docs/milestone13.md §14.3; P1 metered the rig-lit real02 bathroom at 3,422 K and turned every daylight
  view blue-grey, the Milestone 11 daylight white point was 5,408 K): the project white point is metered on
  daylight only. The metering pass hides every rig object (the lights and the emissive shades, ``wenart_rig``), so
  the illuminant is the sun, the sky and the HDRI. The candidates are the interior cameras of rooms whose window
  faces the sun (``sunlit_rooms``), then of the other rooms with a window portal (``daylight_rooms``), name order
  (``wb_camera_order``); up to ``WB_METER_MAX_CAMERAS`` are metered and the one with the most incident light sets
  the white point (``pick_wb_candidate``: the sun, not a sky-lit window; round-3 review, synthetic-01's sky-lit
  bath read 9,068 K and cast the sunlit living room orange). The record ``white_balance_project`` carries
  ``kelvin`` (Blender's temperature of the whitepoint), ``metered_on``, ``daylight_only: true``, ``tried``,
  ``candidates`` and the hidden rig count; a previous record is reused only when it was metered that way (or came
  from ``kelvin:``).
- ``select_world``: under the exterior world with a sun disc for every ray (``wenart_world_exterior_sun_disc``
  without ``wenart_world_exterior_disc_camera_only``, the P1 world) the sun lamp is hidden, so the sky's disc is
  the one direct sun. Round 3: the exterior world shows the disc to camera rays only (``materials.
  exterior_world_nodes``), so the lamp stays shown under it (``sun_hidden_for``) and is the one direct sun.

Fix round after P3 (16-17 Oct 2026, docs/milestone13.md §14.8; ``RENDER_CODE_VERSION`` ``m13.2``). What: four
changes to the light and colour of the views. Why: pod P3 (real04) rendered 24 of 48 views with an orange cast, the
roof terraces under the interior HDRI (a black or dusk sky), the exteriors 3.7 stops apart and every window as a
blank pale plane. How:

- Looks round L1 (13 Dec 2026; ``RENDER_CODE_VERSION`` ``m13.7``; pod 9cptbj0ife95m0, real13 blue-cyan exteriors): the
  interior meter takes its cameras by storey (``wb_camera_order``: above the ground, sun-facing glass, the storey nearest
  the ground), a candidate needs ``WB_MIN_INCIDENT_P50`` of light and a reading inside ``WB_KELVIN_RANGE``
  (``wb_candidate_verdict``), a stored record that fails this is metered again (``previous_whitepoint_usable``), and a
  view under the exterior sky takes the white point of the scene's own daylight (``exterior_daylight_record``: the
  exterior views' light, else the sun lamp's colour; the record ``white_balance_project.exterior_daylight``, the views in
  ``exterior_daylight_views``, the camera that set the project point and why in ``decision``).
- White balance per view (``mixed_whitepoint``): the project white point stays the anchor (metered on daylight, the
  rig hidden, as round 3). For every interior view a second metering pass with the rig hidden gives the view's
  daylight; ``rig_share`` = 1 - daylight / all light (luminance of the metered illuminants). The view's white point
  is the project's daylight colour mixed with the rig's light colour by that share (light adds linearly) and
  corrected with the mood's residual, as the project white point is: a daylight view (share < ``WB_RIG_SHARE_MIN``)
  keeps the project white point exactly, a room lit only by the rig gets the rig's own white point (the 2700 K rig
  under the 5,635 K daylight point turned P3's windowless baths and halls orange), a mixed room (P3's basement
  kitchen: daylight + strips + a ceiling fixture) moves part of the way. The rig's light colour is Blender's white
  point at the rig's temperature and tint 0 (``kelvin_whitepoint``; measured on bpy 5.2.2: a white plane under a
  2700 K point light gave G-normalised (2.4082, 1, 0.2386), the white point at 2700 K (2.4086, 1, 0.2393)). Wall
  bounce colours do not move the white point (only the luminance share and the two light colours do). The record
  keeps ``wb_mode: project`` and adds ``wb_project_whitepoint``, ``wb_rig_share``, ``wb_rig_kelvin``,
  ``wb_rig_whitepoint``, ``wb_view_rule`` and ``wb_view_shift_mired``; exterior and open-air views keep the
  project white point.
- Open-air rooms (``open_air``: ``shell.OUTDOOR_ROOM_TYPES``, the roof terraces and balconies of real02 / real04)
  render under the exterior world and follow its sun-lamp rule (``world_for`` / ``sun_hidden_for`` take the room
  type). The type comes from the camera's ``wenart_room_type`` (``cameras.create_cameras``), else from the scene
  manifest's room floors (``room_types_from_manifest``). The project white point is still metered under the interior
  world (``lock_project_whitepoint`` passes no room type), so P3's 5,635 K does not move.
  Fix round part 2 (17 Oct 2026): such a view also takes the exterior views' clip end (``view_clip_end``:
  ``exterior.CLIP_END``, 3000 m, for metering and render; the room cameras are built with 200 m, which ended the
  ground 1.3 degrees under the horizon and left a dark band of below-horizon sky there). The entry records it as
  ``clip`` (``start_m``, ``end_m``, ``built_end_m``, ``rule``); the camera gets its built clip end back after the
  render.
- Sky pull (``choose_sky_pull``): a view under the exterior sky meters its facades (Milestone 10) and keeps that
  exposure; the sky (no surface hit in the depth pass) is saved again at EV - k like the window panes, k the smallest
  of ``SKY_PULL_STEPS`` whose sky median is at most ``SKY_PULL_MEDIAN_MAX`` (under the AgX shoulder) and whose median
  saturation is at least ``SKY_PULL_SAT_MIN``; none qualifies or the sky already does: no pull. Recorded as
  ``sky_pull``. No state is shared between cameras, so subset renders, agent previews and variants agree.
  Fix round part 3 (17 Oct 2026): the haze volume's shell (``site.haze_box``) is sky too. Cycles writes the shell into
  the depth and index passes at sample 0 on a random half of the rays that cross it, with no normal (bpy 5.2.2,
  real02's terrace and ext_2 at 16 and 128 spp), so the depth-only mask marked a random half of the sky, the feather
  gave every masked pixel a third of the pull and the sky came out salt-and-pepper (luminance 184 / 223). The haze
  objects carry ``site.HAZE_PASS_INDEX`` (``reserve_haze_index`` gives it to a scene built before), and
  ``sky_mask`` adds the hits with that index and a zero Normal pass (``haze_sky``: nothing with a normal behind the
  shell; far ground or a far tree behind it adds its normal in the samples that pass the shell). The record adds
  ``haze_px`` and ``full_weight_share`` (the share of the sky at full feather weight; a speckled mask has none). The
  reserved index stays out of the index map, the index statistics and the pass index table.
- Window pull down to 10 stops (``PULL_STEPS``) with a pane target: a k qualifies when the pane clip is at most 1 %
  and the pane highlights are under the shoulder (pane p90 <= ``PULL_P90_MAX``) or the pane median has reached
  ``PULL_MEDIAN_TARGET``, and the panes stay brighter than the walls. P3 stopped at k 1-2 with pane medians of
  0.86-0.97 (the sunlit outside 5-8 stops over), the blank pale windows. The pairing of the interior HDRI with the
  sun stays an A/B lever (off).

Fix round after P4a (17 Oct 2026; ``RENDER_CODE_VERSION`` ``m13.3``). What: five changes to the colour of the views,
the sky pull and the windows. Why: pod P4a (real02, the M11 cameras replayed) rendered all 12 rig-lit halls orange
(wall R/B 1.64-1.81 against the 1.5 pin), white rims round the leaves, the ridge and the chimney of every pulled sky, a
flat dark slate sky on the terrace (k 4), white skies in ext_1 / ext_5 and every window as a flat grey card. How:

- White point (``mixed_whitepoint``): every view keeps the residual cast of the project's daylight (the mood's
  residual applied to the daylight colour), whatever its rig share; P4a applied the residual to the 2700 K rig's own
  colour (2700 K ^ 0.35 kept: linear R/B 2.24 on a white wall against 1.145 in the daylight rooms). The optional extra
  warmth of the rig part is ``WB_RIG_RESIDUAL`` (0), recorded as ``wb_rig_residual``. Share 0 is still the anchor
  exactly; the white point moves with the share continuously (no step at the kitchens' 0.70-0.79).
- Sky pull weights (``sky_pull_weights``): every pixel of the sky mask and of a ring of ``SKY_RING_PX`` outside it is
  blended by its sky coverage from the Normal pass (Cycles averages the normal over the samples; the background and
  the haze add none): ``1 - |N|`` on the mask, ``1 - |N| / ref`` in the ring with ``ref`` the normal a fully covered
  pixel of that surface keeps nearby (``local_max`` over ``SKY_REF_PX``: foliage and the far ground behind the haze
  keep less than 1). A pure sky pixel gets the full pull, an anti-aliased edge pixel its share of it, a covered pixel
  none. P4a fed the binary mask's inward feather: the edge pixels kept the bright unpulled sky and the first two sky
  pixels got 1/3 and 2/3 of the pull (rims of 177-223 against a sky of 109-168). A bpy 5.2.2 shim re-render of P4a's
  five pulled views at P4a's EV: pixels 25 levels over the sky in the 3 px band round the sky 27-71 % with the
  feather, 4-21 % now (the rest are bright walls and the white far ground). ``full_weight_share`` keeps the feather's
  meaning (the coherence of the mask for the GPU check).
- Sky pull steps and target: up to ``SKY_PULL_STEPS`` 6 stops (P4a's ext_1 reached saturation 0.115 at k 4); a k also
  qualifies at a mid-tone median (``SKY_PULL_MEDIAN_TARGET``) with a near-floor saturation (``SKY_PULL_SAT_NEAR``), so
  a hazy sky stops at mid-tone (teras_1: k 3, median 0.58, instead of k 4, median 0.43, a flat dark slate). A white
  sky beside the sun still never qualifies. The record says ``sun_offset_deg`` and ``into_sun`` (``sun_offset_deg``,
  ``SKY_INTO_SUN_DEG``): P4a's ext_1 and ext_5 look 6 degrees off the sun, so the report can name them. The exposure
  stays metered per view on the facade (the verifier's analysis of P4a: the 3.5-stop spread is physical, a locked
  exterior EV would leave the shaded facades under a still white sky).
- Windows (``haze_hidden_for``): a view under the interior world renders with the haze volume hidden from the camera
  and transmission rays (``hide_haze_from_view``, restored after the render), so the camera sees the interior HDRI
  through the glass instead of up to 1200 m of haze; diffuse and glossy rays still see the haze, so metering and
  light do not change. The entry records ``haze_hidden`` (null without haze) and the window pull its
  ``pane_saturation`` before and after.
- ``RENDER_CODE_VERSION`` ``m13.3``: the render key changes, so P4a's views are rendered again.

Fix round after P4b (17 Oct 2026; pod P4b, real03; still ``m13.3``: no pod has rendered m13.3 yet, so its key keeps
P4a's and P4b's views from being reused). What: five changes. Why: P4b's real03 has many windows between rooms, bright
greige walls and a shaded back facade, and showed amber halls through the glass, clipped panes in 10 views, a cream
lawn in ext_3 / ext_4 and re-lit rooms 0.01-0.04 stops over the cap. How:

- Interior glazing (``interior_window_ids``): a window whose ``room_ids`` name two indoor rooms is never pulled (the
  pull is for the sunlit outside; P4b pulled the neighbouring room a stop darker); its panes are recorded as
  ``interior_glazing`` (``pane_rb`` / ``wall_rb`` / ``delta_rb``, ``interior_glazing_record``) for the GPU check of
  two white points in one frame, and the pull record counts them (``interior_pane_px``).
- White point by room (``room_rig_kelvin``): a view is balanced for the rig lights of its own room (the scene's first
  rig light only when its room has none), so a neutral hall, stair or bath rig (the verifier's 4000 K; the build
  side is lighting.py's) is not corrected as if lit by a 2700 K bedside lamp. ``mixed_whitepoint`` and ``rig_share``
  are unchanged (the verifier refuted a share change); ``wb_rig_share_p50`` (``rig_share_p50``) is recorded for
  diagnosis only and ``wb_rig_kelvin_source`` says ``room`` or ``scene``.
- Window pull (``choose_pull``): an unclipped k whose panes are at least ``PULL_WALL_RATIO_MIN`` of the wall median
  ("panes slightly darker than the walls") comes before a clipped k that keeps the panes brighter (P4b: yasama_8_3
  13.9 % clipped at k 1 although k 2 was clip-free at 96 % of the walls); the search stops at ``pull_search_done``.
- Exterior exposure (``exterior_exposure``): the facade exposure is capped so the sunlit ground in front of the haze
  (``meter_stats`` ``ground_p50``) is at most ``EXTERIOR_GROUND_HEADROOM_STOPS`` over the target; per view, no
  shared state; a sunlit-facade view does not change. The record adds ``ev_facade``, ``ev_ground``, ``ground_p50``,
  ``ground_headroom_stops``, ``ground_cap`` and ``ground_rule``; the entry records the view's ``lawn`` as written
  (``lawn_mask``: green albedo facing up in front of the haze shell) for the GPU pin. The facade colour and the
  into-sun haze are left alone (the verifier's analysis); lead decision (4): real02's assumed north stays and the
  views into the sun are only listed.
- ``lighting_dark`` under one exposure step over the cap is ``minor`` with ``metrics.below_exposure_step`` (the view
  renders at the cap; ``critic_code.lighting_items`` gives it no tool).

Pass before P5 (17 Oct 2026; the review of the fix round after P4b; still ``m13.3``: no pod has rendered it). What: two
changes to the window pull. Why: the replay of P4a's and P4b's pull records showed panes that were fine taken under
their walls, and the interior glazing's clipped panes left clipped and unmeasured. How:

- ``choose_pull``'s second rule (an unclipped k slightly darker than the walls) applies only when the panes as rendered
  need a pull (``pull_needed``: clipped, or off the pane target); ``window_pull`` passes the as-rendered pane median
  and p90. P4a real02 cam_r_L1_teras_2_2 and P4b real03 yasama_3 / yasama_4_1 keep k 0; yasama_8_3,
  ebeveyn_odasi_5_3 / 6_2, ruzgarlik_2 and real02 mutfak_1 (clipped as rendered) keep the new k. P3's real04 records
  do not change.
- The interior glazing is pulled when its panes clip (``interior_pull``, ``choose_interior_pull``: the smallest k
  that unclips them with the panes at least ``PULL_WALL_RATIO_MIN`` of the walls, else the lowest clip at that
  bound, else none); unclipped interior panes stay at the view's exposure. ``interior_glazing`` records the panes'
  ``clip`` as written and the pull (``pull``). The window and interior pulls share their EV - k saves. P4b real03:
  giris_holu_1 / 2 / 3_1 (only interior glazing, 8-13 % clipped) are pulled again; P3's real04 interior glazing
  (win_L0_005 in yatak_odasi_4_1..3, clip 0.0) is not.

Fix round after P5 (22 Oct 2026; pod P5, real04; ``RENDER_CODE_VERSION`` ``m13.4``). What: two changes. Why: P5's
sky-pulled ext_1 and teras_2_1 had a dotted white line along every roof, gutter and pergola edge, and its six sunlit
L0 bedroom views read olive. How (both measured on bpy 5.2.2 shim renders of P4a's real02 and of real04's P3
pre-flight scene at P5's anchor and k; the numbers are in the docstrings):

- Sky pull weights (``sky_pull_weights``, ``shell_edge_pixels``): a haze-shell hit with a normal at a near surface's
  edge (sample 0 crossed the shell, the other samples hit the roof) takes the near surface's reference instead of the
  other edge pixels', so it gets its sky share instead of 0 and no edge pixel keeps the unpulled sky. The sky pull
  records ``edge_dot_px`` / ``edge_px`` (``sky_edge_dots``) for the GPU check. Left as it is: a soft light line along
  a dark edge (the blend is in display values; blending by the light's share drew dark outlines on the same renders).
- View tint (``view_tint_gain``, ``tinted_whitepoint``, ``Look._view_tint``): an interior view's white point takes the
  green-magenta tint of its own daylight (its G only, by its daylight share; the temperature and the mood's residual
  stay the project's), recorded as ``wb_day_green`` and ``wb_view_tint_gain``. The cause of the green daylight is the
  interior HDRI 5.2 stops under the sun (``materials.world_nodes``: a lever for an A/B, not changed here): the sunlit
  ground outside lights the room more than the sky does. The same balance leaves the window panes with a dark sky
  over a near-white ground band that one pull k cannot hold both of; the pull is unchanged (a decision for the user).
- Not changed (lead decision 4): views into the sun (ext_5's flat white sky) are only listed (``into_sun``).

Fix round after P6a (22 Oct 2026; pod P6a, real04; ``RENDER_CODE_VERSION`` ``m13.5``). What: three changes and one
record. Why: P6a's ext_5 got a near-black sky band, three sunlit views still read olive, and the interior-sky A/B found
Cycles' indirect clamp never set. How:

- Sky pull floor (``SKY_PULL_MEDIAN_MIN`` 0.4, ``sky_pull_candidate_ok``): a pulled save qualifies only with its median
  at least the floor, under both rules; the search stops at the first save under it. P6a's ext_5 (5.4 degrees off the
  sun) qualified at k 6 with the median at 0.109. Its saturation crossed 0.10 there not because of m13.4's edge weights
  (they only blend; the tried saves are the whole EV - k image over an unchanged mask) but because its EV rounded 1/6
  stop darker than P5's (``EXPOSURE_STEP``: ev_raw -5.915 -> -5.8333 on P5, -5.9173 -> -6.0 on P6a), so the m13.4
  note above held only by chance. Replayed on every recorded pull of P4a real02, P4b real03, P5 and P6a real04 (85
  records, variants and agent previews included): only P6a's ext_5 changes (k 6 -> 0) and, under the current rules,
  P4a's m13.2 agent preview of teras_2_1 (k 2 at median 0.373 -> no pull, its sky as rendered at 0.66).
- View tint (``daylight_green``, ``WB_TINT_METER``, ``WB_TINT_KEEP_GREEN_RESIDUAL``): the daylight-only pass also
  meters the light on the walls (``meter_stats`` ``wall_illuminant``) and the view's tint follows the walls' green,
  greener than the room's where the lawn bounce lights the upper walls (P6a's olive bedrooms); the gain keeps m13.4's
  rule (the mood's residual of the view's green). The verifier's rule without the residual over-corrected on the bpy
  5.2.2 shim of P6a's own scene and of real02 (pink lower walls and whites); every rule's numbers are at
  ``WB_TINT_METER``, each one constant away, and every view records which it took.
- Clamps (``CLAMP_DIRECT``, ``CLAMP_INDIRECT``, ``clamp_record``): set explicitly at Cycles' defaults and recorded in
  the manifest (``clamp``); another value (``--clamp-indirect``, a clamp A/B) enters the render key. No render changes.
- Not changed: P6a's shaded teras_2 views (11.7-21.7 % black). Their EV is metered on the sunlit facade that fills
  most of the frame (incident p50 167-179, EV -7.5 / -7.67); the black is the dark room behind the glass seen at that
  sunlit facade's EV and the terrace floor in the shade of the parapet (the sun : sky balance of ``lighting``), not
  the exposure rule. Fix round after P6b (23 Oct 2026; review finding of the fix round after P6a): this note named a
  missing sky reflection on the camera ray (``materials.window_glass_material``) as the panes' cause, which the same
  round measured to be wrong: on bpy 5.2.2 the camera-ray Glass BSDF already reflects the sky by Fresnel, 6.6 % head
  on and 13.5 % at 60 degrees (I2's shim), which is what single glass gives. A brighter pane is a look decision
  (double glazing or a coating, or accept the black), open as docs/milestone13.md §14.14 decision 11; the glass
  material is not the place to change.

Fix round after P6b (23 Oct 2026; pod P6b, real03 on 8e8cc97; ``RENDER_CODE_VERSION`` stays ``m13.5``: no pixel
changes). What: one record. Why: P6b's halls and stairs failed the GPU orange check at 1.486-1.599 (bound 1.455) and
the analyst's fix (full adaptation to the rig from a rig share of 0.8) was refuted by its verifier: 9 of the 10 views
sit at 0.57-0.76, the wall R/B does not rise with the frame's rig share (the views lit by the rig alone read
1.363-1.442) and the step at 0.8 would undo the P4a daylight cast (lead decision). How (the verifier's step 1,
measure first): ``Look._view_white`` records ``wb_walls`` (``wall_rig_record``): the walls' own rig share from the two
metering passes it already runs (both meter the walls since the fix round after P6a), the colour of the rig light
measured on the walls (all-light minus daylight) with Blender's reading of it, and the lamp's R/B. No white point
reads it; the GPU orange check keeps it with its values for the decision after P6c. The verifier's step 2, a bpy
5.2.2 shim of P6b's real03.blend (final/real03/3d; the two metering passes at 240 x 135, 16 spp, CPU, with this
record) on 11 views answers its test case. (a) The walls' rig share is not near 1 in the halls: it differs from the
frame's by 0.05 at most (giris_holu_2 0.594 / 0.594, giris_holu_1 0.503 / 0.554, kat_merdiveni_3 0.799 / 0.766,
yangin_merdiveni_1 0.903 / 0.886), so the share is not what leaves the halls warm. (b) The light is: the rig light
reaches every hall and stair wall warmer than the 4000 K lamp (linear R/B 2.65), the entrance halls most (giris_holu_1,
2, 4_2: 3,266-3,284 K, R/B 4.17-4.22; yangin_merdiveni_1 4.28) and the stair and the small hall the rig alone lights
least (yangin_merdiveni_3, oda_7_1: 3,589-3,614 K, R/B 3.35-3.37; kat_merdiveni_3 3.54; the white tiled banyo_5_1
3,854 K, 2.91). Their daylight is warmed as much: R/B 2.65-3.33 on those walls against the anchor's metered 1.98 (1.95
on the walls of the anchor's own room), both by the oak floors and treads and the greige paint. The daylight-only
oda_01_2 gets the same warm light (R/B 3.35) and reads 1.582, the halls 1.49-1.60 at a light R/B of 3.35-4.09
(tests/test_m13_p6b_render.py keeps giris_holu_2's record). A white point from the rig light measured on the walls
is the candidate next rule (a look decision: it would take the bounce warmth out of the rig-lit rooms only, so the
halls would read cooler than the daylight bedrooms of the same paint).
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

DEFAULT_SAMPLES = 256
DEFAULT_RES = (1920, 1080)
PREVIEW_MAX_BYTES = 300_000
DEPTH_BACKGROUND = 1e9  # Blender writes a huge value where no surface was hit
# Part of every render_key: bump when the pixels a camera gets change for the same settings.
# m5.2: plugs take the wall faces' materials (wet-room tiles). The window glass of the same
# day (both faces refract) is a build change: the build fingerprint and scene_sha256 cover it.
# m6.1: the Diffuse Color pass in the final render and the window pull (docs/milestone6.md §5).
# m7.1: the look AgX - Punchy (docs/milestone7.md §6.1); view transform and look also enter the key.
# m13.1: the EV cap +3 with the lighting_dark record, the project white balance, the sun lamp hidden under the
# exterior sky with a sun disc (docs/milestone13.md §13.2).
# m13.2 (fix round after P3, 16-17 Oct 2026): the view's white point mixed from the project's daylight and the rig by
# the view's rig share, open-air rooms under the exterior world, the sky pull, the window pull to 10 stops; part 2
# (17 Oct 2026, before any pod rendered m13.2): the open-air views with the exterior clip end; part 3 (17 Oct 2026,
# still before any pod rendered m13.2): the sky pull's mask counts the haze shell as sky (haze_sky).
# m13.3 (fix round after P4a, 17 Oct 2026): every view keeps the project's daylight cast (mixed_whitepoint), the sky
# pull blends by the sky's coverage with no inward feather and a ring outside the mask (sky_pull_weights), tries up to
# 6 stops and stops at a mid-tone median, the haze is hidden from the camera and transmission rays of the views under
# the interior world (the windows), the pane saturation is recorded. Without the bump the render key would reuse P4a's
# corridor and bath views. The fix round after P4b (17 Oct 2026: interior glazing not pulled, the white point by the
# camera room's rig, the unclipped pull near the walls, the exterior ground cap) keeps m13.3: no pod has rendered m13.3.
# m13.4 (fix round after P5, 22 Oct 2026; P5 rendered m13.3): the sky pull gives the haze-shell hits at a near
# surface's edge that surface's reference (no dotted white edges), and an interior view's white point takes the tint
# of its own daylight (view_tint_gain). Without the bump a re-run on an unchanged scene would reuse P5's views.
# m13.5 (fix round after P6a, 22 Oct 2026; P6a rendered m13.4): a pulled sky never goes under SKY_PULL_MEDIAN_MIN
# (P6a's ext_5 went to k 6, median 0.109: a near-black band) and an interior view's tint follows the green of the
# daylight on its walls (daylight_green). Without the bump a re-run on an unchanged scene would reuse P6a's ext_5 and
# its olive bedrooms. The fix round after P6b (23 Oct 2026; P6b rendered m13.4) keeps m13.5: it adds a record only
# (the exposure record's wb_walls, wall_rig_record) and no pod has rendered m13.5.
# m13.6 (30 Oct 2026; real04 run 20261029-201533-full rendered m13.5): the rig part of an interior view's white point is
# the rig light as its walls get it (wall_rig_mix: the corridors' orange cast); without the bump a re-run on an unchanged
# scene would reuse the orange corridors
# m13.7 (13 Dec 2026, looks round L1; pod 9cptbj0ife95m0 rendered m13.6): an exterior view takes the white point of the scene's
# own daylight (``exterior_daylight_record``), not the interior meter's, and the interior meter skips dark and out-of-range
# candidates; without the bump a re-run on an unchanged scene would reuse the blue real13 exteriors
# m13.8 (13 Dec 2026, looks round L1 part 2): the exterior exposure aims the sunlit white wall at EXTERIOR_TARGET, the lawn on a
# bank counts as ground (lawn objects only); without the bump a re-run on an unchanged scene would reuse the grey exteriors
# of pod 9cptbj0ife95m0
# m13.9 (14 Dec 2026, looks round L5): the sunlit wall is metered on a facade view of EXTERIOR_WALL_MIN_BLOCKS = 8 blocks or more
# (was 20: real13 ext_6 had 13 facade blocks, fell back to the interior target 0.9 on the facade median and came out at EV -7.8,
# 1.6 stops under the lawn cap, a grey wall and a dark olive lawn); without the bump a re-run on an unchanged scene would reuse
# the dark small-facade views
# m13.10 (15 Dec 2026, looks round L7): an exterior view is rendered under its own hour of day (the lamp, the sky's sun and the cloud
# layer's turn follow the view's ``daylight`` record), and a view whose sky misses the sunny targets is rendered again with the next
# candidate; without the bump a re-run on an unchanged scene would reuse the grey-sky views of m13.9
RENDER_CODE_VERSION = "m13.10"
PASSES = ("combined", "z", "normal", "object_index", "diffuse_color")
VIEW_TRANSFORM = "AgX"
LOOK = "AgX - Punchy"
PREVIEW_QUALITIES = (85, 70, 55, 40, 30, 20)

# Window pull (docs/milestone6.md §5 row 7). Fix round after P3 (16-17 Oct 2026): up to 10 stops (P3's interiors
# metered +0.3..+2.5 EV, the sunlit outside -4..-7.7: k 1-2 left the panes at medians 0.86-0.97, a blank pale plane);
# a k qualifies when the pane highlights are under the AgX shoulder (p90 <= PULL_P90_MAX) or the pane median has
# reached PULL_MEDIAN_TARGET (a deeper pull would only darken the outside), with the clip and wall rules as before.
PULL_STEPS = tuple(range(1, 11))   # stops tried, smallest first
PULL_MAX_CLIP = 0.01               # pane clip share a pull should reach
PULL_P90_MAX = 0.85                # pane display luminance p90 a pull should reach (the AgX shoulder)
PULL_MEDIAN_TARGET = 0.65          # ... or the pane median at mid-tone: stop pulling there
# Fix round after P4b (17 Oct 2026): when no k keeps the panes brighter than the walls without clipping, the smallest
# unclipped k whose pane median is at least this share of the wall median is taken ("panes slightly darker than the
# walls"). P4b's real03 has bright greige walls (wall medians 0.45-0.58): yasama_8_3 kept 13.9 % clipped panes at k 1
# (median 0.61) although k 2 was clip-free at 0.467 against walls of 0.486 (96 %).
PULL_WALL_RATIO_MIN = 0.8
# Sky pull (fix round after P3): a view under the exterior sky keeps its facade exposure; its sky is pulled by the
# smallest k whose median is under the shoulder and whose median saturation reaches the floor (P3: ext_1/2/4 skies
# 0.92 / 0.84 / 0.81 at saturation 0.03-0.13, ext_3 0.27 and ext_7 0.20 read blue).
# Fix round after P4a (17 Oct 2026): up to 6 stops (P4a's ext_1 reached saturation 0.115 at k 4, median 0.58), and a
# k also qualifies at a mid-tone median with a near-floor saturation (SKY_PULL_MEDIAN_TARGET, SKY_PULL_SAT_NEAR): a
# hazy, pale sky reaches the 0.12 floor only far down (P4a's teras_1: k 4, median 0.43, saturation 0.17, a flat dark
# slate sky), so it stops at mid-tone instead (teras_1 k 3: median 0.58, saturation 0.118). A white sky beside the
# sun (ext_5: saturation 0.04 at k 4) still never qualifies and stays as rendered.
# Fix round after P6a (22 Oct 2026): a pulled save qualifies only with its median at least SKY_PULL_MEDIAN_MIN, under
# both rules (``sky_pull_candidate_ok``; the sky as rendered keeps ``sky_pull_qualifies``). P6a's ext_5, 5.4 degrees
# off the sun, reached saturation 0.1034 only at k 6 with the median at 0.109 (a near-black band over the aerial view;
# P4a's teras_1 at k 4, median 0.43, was already a flat dark slate sky); P5's k 6 had stopped at 0.0968 because its
# EV rounded 1/6 stop brighter (ev_raw -5.915 -> -5.8333, P6a -5.9173 -> -6.0). Every other pull of P4a real02, P4b
# real03, P5 and P6a real04 and their variants chosen by these rules has a median of 0.444 or more.
SKY_PULL_STEPS = (1, 2, 3, 4, 5, 6)
SKY_PULL_MEDIAN_MAX = 0.8
SKY_PULL_SAT_MIN = 0.12
SKY_PULL_MEDIAN_TARGET = 0.6       # ... or the median at mid-tone ...
SKY_PULL_SAT_NEAR = 0.10           # ... with at least this saturation (the GPU check's allowance under the floor)
SKY_PULL_MEDIAN_MIN = 0.4          # fix round after P6a: no pulled sky darker than this median (both rules)
SKY_PULL_MIN_SHARE = 0.005         # a sky smaller than this share of the frame is not pulled
SKY_RING_PX = 2                    # fix round after P4a: the pull also reaches this many pixels outside the sky mask
SKY_REF_PX = 4                     # ... where the full-coverage normal is the largest |N| outside the mask this close
SKY_REF_MIN = 0.05                 # ... and at least this (a ring pixel with only sky round it)
SKY_FAR_MARGIN_M = 100.0           # surfaces this far beyond the nearest haze-shell hit are seen through the haze
# Fix round after P5 (22 Oct 2026): the dot check of the blended sky's edge (``sky_edge_dots``, recorded as
# ``edge_dot_px``): a pixel of the mask or the ring more than this much display luminance over the fully pulled sky
# and the surfaces the pull left alone within ``SKY_EDGE_NEAR_PX`` and over the edge pixels next to it is a dot.
SKY_EDGE_DOT_MARGIN = 0.05
SKY_EDGE_NEAR_PX = 3               # SKY_RING_PX + 1: a dot between two mask pixels has the surface 3 px away
# Merge round M2 (finding 8): this angle only RECORDS a rendered view as looking into the sun (``sky_pull.into_sun``, for the report);
# it refuses nothing. The choice of the exterior views refuses a view within ``exterior.BUILTIN["min_offset_deg"]`` (45) of the sun
# (looks round L2), the fixed views (entrance, drawn elevation) exempt: such a view 30 to 45 degrees off the sun is ``into_sun`` in
# the choice's log but not here. Two purposes, two values; ``exterior.BUILTIN["sun_to_main_facade_deg"]`` (45) aims the sun.
SKY_INTO_SUN_DEG = 30.0            # a view whose azimuth is this close to the sun's looks into the sun (recorded)
HAZE_NORMAL_EPS = 1e-6             # fix round part 3: a Normal pass component above this is a surface behind the haze
PANE_ALBEDO_MAX = 0.05             # pane = window index and Diffuse Color luminance below this (glass, not frame)
PULL_FEATHER_PX = 3                # the mask edge blends over this many pixels, inside the mask
DISPLAY_PNG_LEVEL = 1              # zlib level of the pulled display PNGs (OIIO)
DEADLINE_ENV = "WENART_DEADLINE"
EXIT_INCOMPLETE = 3
# --max-bounces N (docs/milestone6.md §6.2 ctl_direct): transmission and the total never go below this, so
# a camera ray passes both faces of the window glass (review L1).
MIN_GLASS_BOUNCES = 2
# Fix round after P6a (22 Oct 2026; the interior-sky A/B review): Cycles' per-sample clamps, set explicitly and recorded
# (``clamp_record``) instead of left at the add-on defaults, which are these values (Cycles ``addon/properties.py``:
# ``sample_clamp_direct`` 0 = off, ``sample_clamp_indirect`` 10; read back as 0.0 / 10.0 from P6a's real04.blend), so
# no render changes. How Cycles applies them (``scene/integrator.cpp``, ``film_clamp_light``): the RGB sum of one
# sample's contribution against 3 x the value; background and emission are clamped at bounce - 1 and a light sample at
# its shadow path's bounce, and the singular glass refraction counts as a bounce. So the outside seen through the
# two-face window pane (``materials.window_glass_material``: the sky and the sunlit lawn are reached at bounce 2) is
# clamped with the indirect value, as is the sun bounced inside the rooms and the metering pass's Diffuse Indirect. A
# value other than CLAMP_INDIRECT (``--clamp-indirect``, for the clamp A/B) enters the render key; the default does not,
# so no render key changes.
CLAMP_DIRECT = 0.0
CLAMP_INDIRECT = 10.0

# Metering and exposure (docs/milestone5.md §2.4; calibrated in pod runs 0/1).
METER_RES_DIV = 8
METER_MIN_RES = (16, 9)
METER_SAMPLES = 16
METER_BLOCKS_ACROSS = 40          # block size = width // 40 px
METER_BLOCK_COVERAGE = 0.75       # a block counts when this share of it is interior
METER_MIN_ALBEDO = 0.02           # diffuse albedo luminance below this is not metered
EXPOSURE_TARGET = 0.9
# Milestone 13: the cap (docs/milestone13.md §13.2); the Milestone 11 limits stay for the A/B's m11 variant (round 3).
EXPOSURE_LIMITS = (-2.0, 3.0)
EXPOSURE_LIMITS_M11 = (-2.0, 8.0)
# Pre-flight of pod P3 (16 Oct 2026): the floor EXPOSURE_LIMITS[0] was set under the Milestone 5-11 sun of 3 W/m²
# (lighting.SUN_STRENGTH_M11_WM2). Round 3 made the sun 1000 W/m², so a sunlit facade wants about -7.6 EV (real04
# ext_7 on the CPU: incident p50 180, wanted -7.64) and a sunlit room about -4.5 (real04 terrace); the -2 floor kept
# them 2.5-5.6 stops too bright (a washed-out, near white exterior). The floor moves down by the stops the scene's
# sun lamp adds over that reference (``sun_floor_shift``); the +3 cap and the lighting_dark finding stay as they are.
SUN_FLOOR_REFERENCE_WM2 = 3.0
EXPOSURE_STEP = 1.0 / 6.0
LIGHTING_DARK_CHECK = "lighting_dark"
LIGHTING_DARK_CRITICAL_STOPS = 2.0     # this many stops over the cap: critical, else major
# Fix round after P4b (17 Oct 2026): a view less than one exposure step over the cap is a minor, report-only finding
# (the EV is rounded to EXPOSURE_STEP, so it renders at the cap anyway; P4b re-lit three rooms 0.01-0.04 stops over).
LIGHTING_DARK_MINOR_STOPS = EXPOSURE_STEP
# Fix round after P4b (17 Oct 2026): an exterior view is metered on its facade (Milestone 10) but never shows the sunlit
# ground more than this many stops over the exposure target: ev = min(ev_facade, ev_ground + headroom). P4b's real03
# ext_3 / ext_4 metered the shaded back facade (incident 19-22 against 79-123 in the sunlit views) and the sunlit
# lawn came out cream (lightness 172-188, saturation 0.12-0.20 against 0.37-0.45). The ground is the surface pixels
# facing up (world normal z above GROUND_NZ_MIN) nearer than the first haze-shell hit. 1.5 stops: the sunlit lawn of
# real03's good views (ext_1/2/6/7) sits about 1.0-1.7 stops over the target (saturation 0.35-0.42 on the previews),
# ext_3 / ext_4 about 3.5-3.9 (0.11-0.19); about 0.25 is reached near 2.7 stops. CPU bpy 5.2.2 shim re-meter of P4a's
# real02 scene (240 x 135, 16 spp; facade p50 within 10 % of the pod's): ground p50 176-213; ext_3 / ext_4 / ext_6 /
# ext_6.001 (sunlit facades, -7.5 / -6.67) do not change, ext_1 -4.0 -> -6.17, ext_2 and ext_5 -4.33 -> -6.33.
EXTERIOR_GROUND_HEADROOM_STOPS = 1.5
GROUND_NZ_MIN = 0.9
# ... and every exterior view records its lawn as written (``lawn_mask``: the ground facing up whose albedo is green,
# in front of the haze shell; ``lawn``), for the GPU pin of the lawn's saturation (P4b ext_3 / ext_4: 0.11 / 0.19).
LAWN_GREEN_RATIO = 1.05            # albedo G at least this times max(R, B)
LAWN_MIN_ALBEDO = 0.02             # albedo luminance below this is not judged
WB_MODES = ("auto", "off", "fixed", "project", "kelvin")
WB_RESIDUAL = {"warm daylight": 0.35, "golden evening": 0.5, "cool daylight": 0.0, "overcast": 0.0, "night": 0.5}
# Round 3: the project white point is metered on daylight (rig hidden). Up to this many candidate cameras are
# metered (rooms whose window faces the sun first, then the other rooms with a window, name order) and the daylight
# candidate with the most incident light gives the white point: the sun, not a sky-lit window, sets the project's
# white (round-3 review, 16 Oct 2026: synthetic-01's bath, the first windowed room in name order, gets skylight only
# and metered 9,068 K under the 1000 W/m2 sun, which cast its sunlit living room orange; P1's real02 kitchen was
# sky-lit at 3 W/m2 too, M11 auto WB 7,672 K). A windowless candidate is metered only when no daylight one gave light.
WB_METER_MAX_CAMERAS = 3
# Looks round L1 (13 Dec 2026, user: "Terrible renders continues you need to fix them"; pod 9cptbj0ife95m0, real13): the
# project white point was metered on cameras ordered by NAME, so a car park three storeys under the ground (incident p50
# 0.0108, 157x under real19's pick) set 2,890.7 K and every real13 exterior came out blue-cyan (brightest whites B/R
# 1.21-1.37; real19's 5,434 K gave 0.96-1.08). Rule: the interior meter orders its cameras by storey (above ground
# first, then the sun-facing glass, then the storey nearest the ground), a candidate needs ``wb_min_incident_p50`` of
# light and a daylight reading inside ``wb_kelvin_range``, a stored record outside that range or metered on a dark
# camera is measured again (``previous_whitepoint_usable``), and an exterior view does not use the interior meter at
# all: it takes the white point of the scene's own daylight (``exterior_daylight_record``). The values are
# ``wenart/defaults.yaml`` ``looks:`` (Blender's Python has no PyYAML; tests/test_looks_L1_20261213.py pins the copy).
LOOKS_BUILTIN = {
    "wb_min_incident_per_wm2": 1.0e-4,       # a candidate needs this much incident p50 per W/m2 of the scene's sun (0.1 at 1000)
    "wb_reference_sun_wm2": 1000.0,          # ... and the sun of a scene without a sun lamp counts as this
    "wb_kelvin_range": [4500.0, 6500.0],     # the daylight reading a candidate must be inside when the scene has no sun lamp to centre on
    "wb_kelvin_mired_tolerance": 60.0,       # ... else this many mired either side of the reading of the scene's own sun (mood residual included)
    "wb_meter_max_tries": 8,                 # candidates metered in all, while fewer than WB_METER_MAX_CAMERAS qualify
    "wb_above_ground_z_m": 0.0,              # a camera whose eye is at or above this height is on a storey above the ground
    "wb_exterior_meter_max_cameras": 6,      # exterior views metered for the scene's own daylight
    # looks round L1, part 2 (exposure and sky of the exterior views)
    "exterior_wall_display_srgb": 230.0,     # the display value (sRGB 0-255, Rec.709 luma) the sunlit white wall is aimed at
    "exterior_target": 7.5,                  # the incident-equivalent of that value: log2(EXTERIOR_TARGET / sunlit wall incident) is the EV
    "exterior_wall_quantile": 0.9,           # the sunlit wall = this quantile of the facade blocks' incident light (the median is a shaded wall)
    "exterior_wall_albedo": 0.91,            # the off-white render of the facades (materials.render 0.392 x tint 2.5): the white wall of the target
    "exterior_ground_target": 0.9,           # the target the lawn is judged against by the ground cap (EXPOSURE_TARGET)
    "ground_bank_nz_min": 0.5,               # a lawn (by its green albedo) facing up more than sideways is ground: a bank, not only a flat lawn
    "exterior_wall_min_blocks": 8,           # the sunlit wall (the quantile) is judged only on a facade view with at least this many blocks (20 until round L5: a 13-block facade view fell to the interior target and came out 1.6 stops dark)
}
WB_MIN_INCIDENT_PER_WM2 = LOOKS_BUILTIN["wb_min_incident_per_wm2"]
WB_REFERENCE_SUN_WM2 = LOOKS_BUILTIN["wb_reference_sun_wm2"]
WB_MIN_INCIDENT_P50 = WB_MIN_INCIDENT_PER_WM2 * WB_REFERENCE_SUN_WM2     # the minimum under the reference sun (0.1)
WB_KELVIN_RANGE = tuple(LOOKS_BUILTIN["wb_kelvin_range"])
WB_KELVIN_MIRED_TOLERANCE = LOOKS_BUILTIN["wb_kelvin_mired_tolerance"]
WB_METER_MAX_TRIES = LOOKS_BUILTIN["wb_meter_max_tries"]
WB_ABOVE_GROUND_Z_M = LOOKS_BUILTIN["wb_above_ground_z_m"]
WB_EXTERIOR_METER_MAX_CAMERAS = LOOKS_BUILTIN["wb_exterior_meter_max_cameras"]
# Looks round L1, part 2 (13 Dec 2026): pod 9cptbj0ife95m0 showed a sunlit off-white wall at 168-173 sRGB (grey) and real13 ext_6's
# sloped lawn washed out (lawn median 0.72, saturation 0.25). Causes: EXPOSURE_TARGET 0.9 is an interior target and the facade
# median meters a shaded wall; GROUND_NZ_MIN 0.9 skips a lawn bank (no ground to meter, so no ground cap). The sky is NOT a cause
# (review pass 1, measured on the pod's previews: the sky of a view that faces away from the sun is already 2.2-2.4 display
# stops under its sunlit wall; it only looked navy because the whole view was exposed 1.3-2 stops dark: the sky median was
# 84-99 of 255 where the wall was 170-185), so there is no sky gain. Rule: an exterior view's
# facade exposure meters the sunlit wall (``EXTERIOR_WALL_QUANTILE`` of the facade blocks, at least ``EXTERIOR_WALL_MIN_BLOCKS``
# of them, else the median as before and the record says so) against ``EXTERIOR_TARGET`` (the
# incident-equivalent of ``EXTERIOR_WALL_DISPLAY_SRGB`` for the off-white wall, measured by rendering one: tests/fixtures/
# looks_tiny_exterior.py, AgX Punchy: EV -5.0 at a sunlit-wall incident of 239.9 gives luma 229.7), the ground cap judges the lawn against its
# own target (``EXTERIOR_GROUND_TARGET``) and counts a green lawn on a bank as ground (``GROUND_BANK_NZ_MIN``; only on objects
# without a pass index: the terrain, not a tree crown or a hedge top). MEASURED TRADE-OFF (tiny render, AgX Punchy, an off-white wall and a green lawn): a wall at luma 230 needs EV -5.0, where
# the lawn saturation is 0.20; at the ground cap (EV -6.3) the wall is 205 and the lawn saturation 0.34; the old p50 target gave
# 160 and 0.50. The ground cap keeps the lawn, so a sunlit view lands near the cap and says so (``ground_cap``,
# ``stops_capped``); raising EXTERIOR_GROUND_HEADROOM_STOPS or lowering EXTERIOR_WALL_DISPLAY_SRGB moves that balance.
EXTERIOR_WALL_DISPLAY_SRGB = LOOKS_BUILTIN["exterior_wall_display_srgb"]
EXTERIOR_TARGET = LOOKS_BUILTIN["exterior_target"]
EXTERIOR_WALL_QUANTILE = LOOKS_BUILTIN["exterior_wall_quantile"]
EXTERIOR_WALL_ALBEDO = LOOKS_BUILTIN["exterior_wall_albedo"]
EXTERIOR_GROUND_TARGET = LOOKS_BUILTIN["exterior_ground_target"]
GROUND_BANK_NZ_MIN = LOOKS_BUILTIN["ground_bank_nz_min"]
EXTERIOR_WALL_MIN_BLOCKS = LOOKS_BUILTIN["exterior_wall_min_blocks"]
# A window faces the sun when the sun's travel direction and the portal's inward axis (unit vectors) have at least
# this dot product: about 87 degrees between them, grazing sun excluded.
SUNLIT_DOT_MIN = 0.05
# Fix round after P3 (16-17 Oct 2026): the white point of a view moves from the project's daylight white toward the
# rig's white by the view's rig share (``mixed_whitepoint``); below this share (metering noise, a pendant in a sunlit
# living room) the view keeps the project white point exactly.
WB_RIG_SHARE_MIN = 0.02
# Fix round after P4a (17 Oct 2026): the cast a view keeps is the project's daylight cast (the mood's residual applied
# to the daylight colour), whatever its rig share; P4a applied the residual to the 2700 K rig's own colour, so rooms lit
# by the rig kept 2700 K ^ 0.35 (linear R/B 2.24 on white against 1.145 in the daylight rooms) and every real02 hall
# turned orange. WB_RIG_RESIDUAL is the optional extra warmth of the rig part (a share of the rig's colour over the
# daylight's, never more than the mood's residual). A bpy 5.2.2 shim re-render of P4a's real02 scene at P4a's EV (its
# m13.2 halls matched the pod's display wall R/B within 0.04): with 0 the 12 halls read 1.26-1.36 and the baths
# 1.02-1.08 against the painted daylight walls' 1.30-1.55 (median 1.36); with 0.1 the halls read 1.35-1.46, close to
# the 1.5 pin. 0 until a look decision asks for lamp-lit warmth. 2 Nov 2026 (house-score item 4, user: "start with the
# score-budget table, then items 1-6"; the judge: "a single pendant", "flat"): 0.1, the measured value above: a lamp-lit
# room keeps a little of its lamps' warmth
WB_RIG_RESIDUAL = 0.1
WB_VIEW_RULE = ("the project's daylight colour and the rig's light colour mixed by the view's rig share (1 - "
                "daylight / all metered light), with the residual cast of the project's daylight kept for every view")
# 30 Oct 2026 (m13.6, ``wall_rig_mix``): the rig part of the mix is the rig light as the view's walls get it (the oak
# and the paint warm it on its way), by the walls' own rig share, when the walls cover this share of the metering frame
WB_RIG_FROM_WALLS = True
WB_WALLS_MIN_SHARE = 0.05             # = WB_TINT_WALL_MIN_SHARE: the walls' light is metered from this share
WB_WALLS_RULE = ("the project's daylight colour and the rig light as the view's walls get it (all light minus "
                 "daylight on the walls) mixed by the walls' rig share, with the residual cast of the project's "
                 "daylight kept for every view")
# Fix round after P5 (22 Oct 2026): an interior view's white point takes the green-magenta tint of its own daylight
# (``view_tint_gain``: the white point's G times this gain, the temperature stays the project's), clamped to
# 1 / WB_TINT_GAIN_MAX .. WB_TINT_GAIN_MAX. P5 real04's sunlit L0 bedrooms read olive (wall display G/((R+B)/2)
# 1.048-1.066 against M12's 1.007-1.017): their daylight is mostly sunlight bounced off the green ground outside
# (the interior HDRI sits 5.2 stops under the sun, materials.world_nodes), green ratio G/sqrt(RB) 1.32-1.40 in the
# bpy 5.2.2 shim of real04 against 1.00 on the terrace the anchor is metered on; the largest gain measured is 1.243.
WB_TINT_GAIN_MAX = 1.3
# Fix round after P6a (22 Oct 2026; the P6a verifier's fix, checked first on a bpy 5.2.2 shim as it asked): the
# daylight-only pass also meters the light on the walls (``meter_stats`` ``wall_illuminant``) and the view's tint follows
# the walls' green (WB_TINT_METER ``walls``, ``daylight_green``: the walls' light when they cover at least
# WB_TINT_WALL_MIN_SHARE of the metering frame, else every interior surface as in m13.4). P6a real04's olive views got
# their green from the lawn bounce on the upper walls, which the all-surface meter (the sunlit floor and bed dominate it)
# under-read: the walls' green ratio 1.17-1.44 against the room's 1.06-1.27 in the sunlit rooms. The verifier also asked
# to leave no green on white (WB_TINT_KEEP_GREEN_RESIDUAL False: the view's green over the anchor's, no mood residual on
# the green-magenta axis); with the walls' green that over-corrects. Shim of P6a's real04.blend (its 18 painted daylight
# views, 480 x 270, meter 240 x 135 as on the pod, P6a's anchor; m13.4's wall means within 0.01 of the pod's GPU
# values) and of real02's pre-flight scene (8 views, P4a's anchor); display G/((R+B)/2) of the wall mean, the lower half
# of the walls and the near-white objects:
#   m13.4: every surface, residual kept      real04 walls <= 1.064 (2 over 1.06), lower >= 0.979; real02 <= 1.091 (2 over)
#   every surface, no residual               real04 walls <= 1.052, lower >= 0.965, whites >= 0.974; real02 <= 1.074 (2 over)
#   walls, residual kept (m13.5)             real04 walls <= 1.029, lower >= 0.962, whites >= 0.962; real02 <= 1.051,
#                                            lower >= 0.981, whites >= 0.986
#   walls, no residual (the verifier's)      real04 walls <= 1.014, lower >= 0.947 (7 views under 0.97), whites >= 0.947;
#                                            real02 lower >= 0.952 (2 under 0.97)
# So the walls' green with the mood's residual kept (the m13.4 gain); each of the other rules is one constant away and
# every view records which one it took (``wb_day_green_source``, ``wb_tint_green_residual``).
WB_TINT_METER = "walls"
WB_TINT_METERS = ("surfaces", "walls")
WB_TINT_WALL_MIN_SHARE = 0.05
WB_TINT_KEEP_GREEN_RESIDUAL = True
WB_TINT_RULE = ("the view's own daylight tint (the green ratio of its daylight, on its walls, to the power 1 - residual "
                "over the anchor's), by its daylight share; the temperature stays the project's")
# Fix round part 2 (17 Oct 2026): the clip rule of an open-air view under the exterior world (view_clip_end).
OPEN_AIR_CLIP_RULE = ("open-air room under the exterior world: the exterior views' clip end (exterior.CLIP_END), so "
                      "the far ground and the backdrop close the horizon")
# The scene properties of the worlds (build.py / materials.exterior_world_nodes) that select_world reads.
WORLD_PROPS = ("wenart_world_exterior", "wenart_world_interior", "wenart_world_exterior_sun_disc",
               "wenart_world_exterior_disc_camera_only",
               # 2 Nov 2026: the sky the exterior camera sees (materials.EXTERIOR_SKY_PROP: a pure-sky HDRI id with
               # clouds, or "physical"), recorded per view as ``exterior_sky`` (exterior_sky_for)
               "wenart_world_exterior_sky",
               # 14 Dec 2026 (looks round L5): the exterior look's decisions as JSON (build.exterior_light_record),
               # recorded per exterior view as ``exterior_light`` (exterior_light_for)
               "wenart_exterior_light")
WINDOW_CLIP_LEVEL = 0.98          # a window pixel is clipped when every display channel reaches this
LUMA = (0.2126, 0.7152, 0.0722)
PLUG_EXTRA_M = 0.002              # a plug is the wall thickness + 2 x 2 mm (no coplanar faces)


# --------------------------------------------------------------------------
# Arguments (pure)
# --------------------------------------------------------------------------

class UsageError(ValueError):
    """A bad flag value: render.py prints it and exits with 2."""


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="render.py")
    parser.add_argument("--out", required=True)
    parser.add_argument("--cameras", default="all")
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    parser.add_argument("--res", default=f"{DEFAULT_RES[0]}x{DEFAULT_RES[1]}")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--device", default="auto", choices=["auto", "cpu"])
    parser.add_argument("--no-denoise", action="store_true")
    parser.add_argument("--exposure", default="auto", help="auto | off | <EV> (fixed stops)")
    parser.add_argument("--exposure-target", type=float, default=EXPOSURE_TARGET,
                        help="scene-linear incident light the metered median is mapped to")
    parser.add_argument("--white-balance", default="auto", help="auto | off | fixed:r,g,b (whitepoint)")
    parser.add_argument("--look-from", help="render_manifest.json whose per-camera EV and whitepoint are used")
    parser.add_argument("--hide", help="wenart ids to hide (comma separated)")
    parser.add_argument("--plug", action="store_true", help="close the wall holes of hidden doors/windows")
    parser.add_argument("--hide-sets", help="'cam:id[,id][+plug];...': one control render per set")
    parser.add_argument("--alt-look", help="also save <cam>_alt_preview.jpg with this AgX look (e.g. 'None')")
    parser.add_argument("--max-bounces", type=int,
                        help="N indirect diffuse/glossy/volume bounces (0 = direct light only); window glass "
                             "still transmits (transmission and total bounces >= 2)")
    parser.add_argument("--ev-offset", type=float, default=0.0, help="stops added to the auto/fixed/look-from EV")
    parser.add_argument("--preview-quality", type=int, help="fixed JPEG quality of the previews (no step-down)")
    # fix round after P6a (22 Oct 2026): the indirect clamp of a clamp A/B (CLAMP_INDIRECT when absent; 0 = off)
    parser.add_argument("--clamp-indirect", type=float,
                        help=f"Cycles' indirect sample clamp (default {CLAMP_INDIRECT:g}, 0 = off); another value "
                             f"enters the render key")
    return parser.parse_args(argv)


def check_control_flags(args: argparse.Namespace) -> None:
    """Range checks of the Milestone 6 control flags (``UsageError``)."""
    if args.max_bounces is not None and args.max_bounces < 0:
        raise UsageError(f"--max-bounces must be 0 or more, not {args.max_bounces}")
    if not math.isfinite(float(args.ev_offset)):
        raise UsageError(f"--ev-offset {args.ev_offset!r} is not finite")
    if args.preview_quality is not None and not 1 <= args.preview_quality <= 100:
        raise UsageError(f"--preview-quality must be 1..100, not {args.preview_quality}")
    if args.alt_look is not None and not str(args.alt_look).strip():
        raise UsageError("--alt-look needs a look name such as 'None' or 'AgX - Punchy'")
    clamp = getattr(args, "clamp_indirect", None)
    if clamp is not None and not (math.isfinite(float(clamp)) and float(clamp) >= 0.0):
        raise UsageError(f"--clamp-indirect must be 0 (off) or more, not {clamp}")


def deadline_from_env(env=None) -> tuple[float | None, str | None]:
    """``(deadline, note)``: ``WENART_DEADLINE`` as epoch seconds, or None
    (unset, or not a finite number: then ``note`` says it was ignored)."""
    text = (os.environ if env is None else env).get(DEADLINE_ENV)
    if text is None or not str(text).strip():
        return None, None
    try:
        value = float(text)
    except ValueError:
        value = float("nan")
    if not math.isfinite(value):
        return None, f"{DEADLINE_ENV}={text!r} is not a number of epoch seconds: ignored"
    return value, None


def deadline_passed(deadline: float | None, now: float | None = None) -> bool:
    """True once ``deadline`` (epoch seconds) is reached; never without a deadline."""
    return deadline is not None and (time.time() if now is None else float(now)) >= deadline


def parse_exposure(text: str) -> tuple[str, float | None]:
    """``auto`` -> ("auto", None), ``off`` -> ("off", None), a number -> ("fixed", ev)."""
    t = str(text).strip().lower()
    if t in ("auto", "off"):
        return t, None
    try:
        ev = float(t)
    except ValueError:
        raise UsageError(f"--exposure must be auto, off or a number of stops, not {text!r}") from None
    if not math.isfinite(ev):
        raise UsageError(f"--exposure {text!r} is not finite")
    return "fixed", ev


def parse_white_balance(text: str) -> tuple[str, list[float] | None]:
    """``auto`` | ``off`` | ``project`` | ``fixed:r,g,b`` | ``kelvin:K`` -> (mode, value): the whitepoint
    normalised to luminance 1 for ``fixed``, the temperature (1800-100000 K, Blender's range) as ``[K]`` for
    ``kelvin``, None otherwise. ``project`` (Milestone 13): one whitepoint for every view, see the module."""
    t = str(text).strip().lower()
    if t in ("auto", "off", "project"):
        return t, None
    if t.startswith("fixed:"):
        try:
            rgb = [float(v) for v in t[len("fixed:"):].split(",")]
        except ValueError:
            rgb = []
        if len(rgb) == 3 and all(math.isfinite(v) and v > 0 for v in rgb):
            return "fixed", normalise_whitepoint(rgb)
    if t.startswith("kelvin:"):
        try:
            kelvin = float(t[len("kelvin:"):])
        except ValueError:
            kelvin = float("nan")
        if math.isfinite(kelvin) and 1800.0 <= kelvin <= 100000.0:
            return "kelvin", [kelvin]
    raise UsageError(f"--white-balance must be auto, off, project, fixed:r,g,b with three positive numbers or "
                     f"kelvin:K (1800-100000), not {text!r}")


def exposure_limits_for(levers: dict | None = None) -> tuple[float, float]:
    """The EV limits of a run (pure; Milestone 13): ``EXPOSURE_LIMITS`` (the cap) unless the levers say the cap is
    off (``lighting.light_levers``: the ``m11``, ``sun*``, ``rig`` and ``shell`` variants of the A/B keep the
    Milestone 11 limits ``EXPOSURE_LIMITS_M11``; production and ``base`` use the cap, round 3)."""
    if levers is None:
        try:
            from wenart.blender.lighting import light_levers
            levers = light_levers()
        except Exception:  # noqa: BLE001 - the cap is the default
            levers = {"ev_cap": True}
    return tuple(EXPOSURE_LIMITS) if levers.get("ev_cap", True) else tuple(EXPOSURE_LIMITS_M11)


def sun_floor_shift(sun_wm2, reference_wm2: float = SUN_FLOOR_REFERENCE_WM2) -> float:
    """Stops the EV floor moves down for the scene's sun (pure; pre-flight of pod P3): ``log2(sun / reference)``
    for a sun lamp stronger than the 3 W/m² the floor was set under, else 0 (no sun, the M11 sun, a bad value)."""
    try:
        sun = float(sun_wm2)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(sun) or sun <= float(reference_wm2):
        return 0.0
    return round(math.log2(sun / float(reference_wm2)), 4)


def view_limits(limits, floor_shift: float = 0.0) -> tuple[float, float]:
    """The EV limits a view is metered against (pure): the run's ``limits`` with the floor moved down by
    ``floor_shift`` stops (``sun_floor_shift``); the cap (the upper limit) never moves."""
    lo, hi = limits
    return (round(float(lo) - float(floor_shift or 0.0), 4), float(hi))


def scene_sun_wm2(scene) -> float | None:
    """The W/m² of the built scene's sun lamp (bpy objects; ``lighting.build_lighting`` names it ``sun``), None when
    the scene has none."""
    ob = scene.objects.get("sun")
    if ob is None or ob.type != "LIGHT" or getattr(ob.data, "type", None) != "SUN":
        return None
    return float(ob.data.energy)


# 28 Oct 2026: the EV of an exterior view the meter cannot read (no facade in its frame), when no exterior view was
# metered before it: a sunny exterior's facade exposure (real06 ext_1 -6.17, real02 ext_1 -6.17)
EXTERIOR_FALLBACK_EV = -6.0


def exterior_fallback_ev(evs) -> tuple[float, str]:
    """``(ev, how)`` of an exterior view with no facade to meter (pure; 28 Oct 2026): the median EV of the exterior views
    metered before it, else ``EXTERIOR_FALLBACK_EV``; on the 1/6-stop grid of the other exposures."""
    vals = sorted(float(v) for v in evs or [])
    if vals:
        n = len(vals)
        med = vals[n // 2] if n % 2 else (vals[n // 2 - 1] + vals[n // 2]) / 2.0
        return round(round(med * 6.0) / 6.0, 6), f"the median of {n} metered exterior view(s)"
    return EXTERIOR_FALLBACK_EV, "the sunny exterior default"


def lighting_dark_entry(camera: str, room_id, ev_raw: float | None, ev: float, limits, incident_p50=None,
                        target: float = EXPOSURE_TARGET) -> dict | None:
    """The ``lighting_dark`` finding of a view whose metered EV would pass the cap (pure; the ``Violation`` shape
    of docs/milestone13.md §13.2): None when the wanted EV is within ``limits``. Severity ``major``, or
    ``critical`` from ``LIGHTING_DARK_CRITICAL_STOPS`` over the cap. Fix round after P4b (17 Oct 2026): less than
    ``LIGHTING_DARK_MINOR_STOPS`` (one exposure step) over the cap is ``minor`` with ``metrics.below_exposure_step``
    and a message that says it is reported only: the EV is rounded to the step, so the view renders at the cap
    anyway (P4b re-lit and re-rendered giris_holu_2_1, 0.01 stops over, and giris_holu_4_2 / yasama_7_1, 0.04).
    The agent's ``critic_code.lighting_items`` gives such a view no tool."""
    if ev_raw is None or not math.isfinite(float(ev_raw)):
        return None
    hi = float(limits[1])
    over = float(ev_raw) - hi
    if over <= 1e-9:
        return None
    below_step = over < LIGHTING_DARK_MINOR_STOPS - 1e-9
    severity = "minor" if below_step else ("critical" if over >= LIGHTING_DARK_CRITICAL_STOPS else "major")
    tail = (f"; {over:.2f} stops is less than one exposure step ({LIGHTING_DARK_MINOR_STOPS:.2f} stop): the view "
            f"renders at the cap, reported only" if below_step else "")
    entry = {"check": LIGHTING_DARK_CHECK, "severity": severity,
             "target": camera, "room_id": room_id,
             "message": (f"{camera}: the metered exposure wanted {float(ev_raw):+.2f} EV, the cap is {hi:+.2f} EV "
                         f"({over:.2f} stops over); the room is too dark for the camera (incident p50 "
                         f"{float(incident_p50):.5f} at target {target:g})" if incident_p50 is not None else
                         f"{camera}: the metered exposure wanted {float(ev_raw):+.2f} EV, the cap is {hi:+.2f} EV "
                         f"({over:.2f} stops over); the room is too dark for the camera") + tail,
             "metrics": {"ev_wanted": round(float(ev_raw), 4), "ev_used": round(float(ev), 6), "ev_cap": hi,
                         "stops_over_cap": round(over, 4),
                         "incident_p50": None if incident_p50 is None else round(float(incident_p50), 6)}}
    if below_step:
        entry["metrics"]["below_exposure_step"] = True
    return entry


def wb_camera_order(cameras: list, daylight_rooms=None, sunlit_rooms=None,
                    above_ground_z: float = WB_ABOVE_GROUND_Z_M) -> list[str]:
    """The cameras to meter the project whitepoint on, in order (pure; round 3, looks round L1): entries ``(name,
    kind)``, ``(name, kind, room_id)`` or ``(name, kind, room_id, z)`` with ``z`` the camera's height in the scene (m).
    Interior cameras first, those on a storey above the ground (``z >= above_ground_z``; a camera without a height
    counts as above) before those under it; within each, the cameras of rooms with a window facing the sun
    (``sunlit_rooms``), then those of the other rooms with a window (``daylight_rooms``), then the rest; within that
    the storey nearest the ground first (the lowest storey above it, the highest under it), then name order. The
    exterior cameras come last. Why the storey: the order was by name and ``cam_r_L-3_...`` (a car park under three
    storeys) sorted before ``cam_r_L0_...`` ('-' < '0'), so a basement set real13's white point."""
    rows = sorted(((str(r[0]), r[1], r[2] if len(r) > 2 else None, r[3] if len(r) > 3 else None) for r in cameras),
                  key=lambda r: r[0])
    daylight = {str(r) for r in (daylight_rooms or ())}
    sunlit = {str(r) for r in (sunlit_rooms or ())} & daylight if daylight_rooms is not None else \
        {str(r) for r in (sunlit_rooms or ())}

    def rank(kind, room, z) -> tuple:
        if kind == "exterior":
            return (1, 0, 3, 0.0)
        room = None if room is None else str(room)
        light = 0 if room in sunlit else 1 if room in daylight else 2
        if z is None:
            return (0, 0, light, 0.0)
        z = float(z)
        under = z < float(above_ground_z)
        return (0, 1 if under else 0, light, -z if under else z)

    return [n for _, n in sorted(((rank(k, room, z), n) for n, k, room, z in rows), key=lambda r: (r[0], r[1]))]


def project_wb_camera(cameras: list, daylight_rooms=None, sunlit_rooms=None,
                      above_ground_z: float = WB_ABOVE_GROUND_Z_M) -> str | None:
    """The first camera to meter the project whitepoint on (pure; Milestone 13): the first of ``wb_camera_order``
    (a camera of a sunlit room, else of a room with a window, else the first interior camera, else the first
    camera), None for none."""
    order = wb_camera_order(cameras, daylight_rooms, sunlit_rooms, above_ground_z)
    return order[0] if order else None


def sunlit_rooms_from(portals: list, sun_travel, min_dot: float = SUNLIT_DOT_MIN) -> set[str]:
    """The rooms whose window lets the sun in (pure; round-3 review): ``portals`` = ``[(room_id, inward xyz)]`` (the
    portal light's emission axis points into the room), ``sun_travel`` = the sun's light direction (xyz, from the
    sun into the scene) or None (no sun: no room). A room is sunlit when one of its portals has
    ``inward . travel >= min_dot`` (unit vectors); obstruction is not checked here, the metering is."""
    if sun_travel is None:
        return set()

    def unit(v):
        n = math.sqrt(sum(float(c) * float(c) for c in v))
        return [float(c) / n for c in v] if n > 0 else None

    travel = unit(sun_travel)
    if travel is None:
        return set()
    out = set()
    for room, inward in portals:
        u = unit(inward)
        if room and u is not None and sum(a * b for a, b in zip(u, travel)) >= float(min_dot):
            out.add(str(room))
    return out


def wb_min_incident(sun_wm2=None, per_wm2: float = WB_MIN_INCIDENT_PER_WM2,
                    reference_wm2: float = WB_REFERENCE_SUN_WM2) -> float:
    """The incident p50 a candidate needs to set the project white point (pure; looks round L1): ``per_wm2`` of the
    scene's sun lamp (``sun_wm2``, the reference sun when the scene has none). Why per W/m2: the metered light scales with
    the sun (real19's pick 1.69 and real13's car park 0.0108 at 1000 W/m2; an older scene under 3 W/m2 meters 330 times
    less in every room), so one absolute number would reject every room of a dim scene."""
    try:
        sun = float(sun_wm2)
    except (TypeError, ValueError):
        sun = float("nan")
    if not math.isfinite(sun) or sun <= 0.0:
        sun = float(reference_wm2)
    return float(per_wm2) * sun


def wb_kelvin_window(centre_kelvin, tolerance_mired: float = WB_KELVIN_MIRED_TOLERANCE,
                     fallback=WB_KELVIN_RANGE) -> tuple[float, float]:
    """The Kelvin window a metered candidate's reading must be inside (pure; looks round L1 review): ``tolerance_mired`` either side
    of ``centre_kelvin``, Blender's reading of the scene's own daylight (the sun lamp's colour through the mood's residual,
    ``whitepoint_from``), so the window follows the mood: a golden evening (3,200 K sun, residual 0.5) reads 4,311 K, overcast
    6,900 K, warm daylight about 5,600 K, and none of them is judged by a fixed 4,500-6,500 K. ``fallback`` (the named range) when the
    scene has no sun lamp (``centre_kelvin`` None). Mired is the scale of a colour temperature's visible effect, so the window
    is wider in Kelvin for a cool sun and narrower for a warm one."""
    try:
        centre = float(centre_kelvin)
    except (TypeError, ValueError):
        centre = float("nan")
    if not math.isfinite(centre) or centre <= 0.0:
        return float(fallback[0]), float(fallback[1])
    mired = 1e6 / centre
    tol = float(tolerance_mired)
    hi_mired, lo_mired = mired + tol, max(mired - tol, 1e6 / 100000.0)         # Blender's range ends at 100,000 K
    return round(1e6 / hi_mired, 1), round(1e6 / lo_mired, 1)


def wb_candidate_verdict(row: dict, min_incident: float = WB_MIN_INCIDENT_P50,
                         kelvin_range=WB_KELVIN_RANGE) -> str | None:
    """Why a metered candidate may not set the project white point (pure; looks round L1), None when it may: it has no
    white point (no light on its surfaces); its block-median incident light is under ``min_incident`` (a room with next
    to no light, real13's car park at 0.0108, reads a colour that is noise and bounce); or Blender's reading of its
    white point (``row["kelvin"]``, None = not read) is outside ``kelvin_range`` (a daylight white point is 4500-6500 K;
    the car park read 2,890.7 K and turned every exterior blue)."""
    if not row.get("whitepoint"):
        return "no light on its surfaces"
    incident = row.get("incident_p50")
    if incident is None or float(incident) < float(min_incident):
        return (f"incident p50 {float(incident):.4g} is under the minimum {float(min_incident):g}"
                if incident is not None else "no incident light measured")
    kelvin = row.get("kelvin")
    if kelvin is not None and kelvin_range and not float(kelvin_range[0]) <= float(kelvin) <= float(kelvin_range[1]):
        return f"{float(kelvin):.0f} K is outside the daylight range {float(kelvin_range[0]):.0f}-{float(kelvin_range[1]):.0f} K"
    return None


def pick_wb_candidate(rows: list, min_incident: float = WB_MIN_INCIDENT_P50, kelvin_range=WB_KELVIN_RANGE) -> dict | None:
    """The metered candidate that sets the project white point (pure; round-3 review, looks round L1): ``rows`` =
    ``[{"camera", "daylight", "incident_p50", "whitepoint", "kelvin", ...}]``. Candidates ``wb_candidate_verdict``
    refuses (too dark, outside the daylight range, no white point) are left out. Among the others a daylight row wins
    over any other; among those the most incident light (a sunlit room over a sky-lit one: the sun sets the white),
    name order on a tie. None when no row is left: the caller then takes the scene's own daylight."""
    usable = [r for r in rows if wb_candidate_verdict(r, min_incident, kelvin_range) is None]
    if not usable:
        return None
    return sorted(usable, key=lambda r: (not r.get("daylight"), -float(r.get("incident_p50") or 0.0),
                                         str(r.get("camera"))))[0]


def parse_ids(text: str | None) -> list[str]:
    """``"a, b,proxy:c"`` -> ``["a", "b", "c"]`` (order kept, duplicates and ``proxy:`` dropped)."""
    out: list[str] = []
    for part in str(text or "").split(","):
        part = part.strip()
        if part.startswith("proxy:"):
            part = part[len("proxy:"):]
        if part and part not in out:
            out.append(part)
    return out


def parse_hide_sets(text: str) -> list[dict]:
    """``'cam:idA;cam:idB+plug'`` -> ``[{"camera", "ids", "plug", "dir"}]``.

    A set is ``<camera>:<id>[,<id>...][+plug]``; its renders go to
    ``hide_<ids joined by _>`` (``hide_<id>`` for the usual single id)."""
    sets = []
    for raw in str(text or "").split(";"):
        raw = raw.strip()
        if not raw:
            continue
        plug = False
        if raw.endswith("+plug"):
            plug, raw = True, raw[: -len("+plug")]
        camera, sep, ids_text = raw.partition(":")
        ids = parse_ids(ids_text)
        if not sep or not camera.strip() or not ids:
            raise UsageError(f"--hide-sets entry {raw!r} is not 'camera:id[,id][+plug]'")
        sets.append({"camera": camera.strip(), "ids": ids, "plug": plug, "dir": "hide_" + "_".join(ids)})
    if not sets:
        raise UsageError("--hide-sets lists no set")
    return sets


def group_hide_sets(sets: list[dict]) -> list[dict]:
    """Sets grouped by output folder: ``[{"dir", "ids", "plug", "cameras": [...]}]`` in first-seen order.

    One folder holds one control (the same ids, plugged or not) for any
    number of cameras; the same ids asked once with and once without
    ``+plug`` would write two different renders into one folder, so that is
    a usage error. A repeated set is listed once."""
    groups: dict[str, dict] = {}
    for s in sets:
        g = groups.setdefault(s["dir"], {"dir": s["dir"], "ids": s["ids"], "plug": s["plug"], "cameras": []})
        if g["plug"] != s["plug"]:
            raise UsageError(f"--hide-sets asks for {s['dir']} both with and without +plug")
        if s["camera"] not in g["cameras"]:
            g["cameras"].append(s["camera"])
    return list(groups.values())


# --------------------------------------------------------------------------
# Metering, exposure and white balance (pure numpy)
# --------------------------------------------------------------------------

def luminance(rgb):
    """Rec.709 luminance of an ... x 3 array (or a 3-sequence)."""
    import numpy as np

    a = np.asarray(rgb, dtype=np.float64)
    return a[..., 0] * LUMA[0] + a[..., 1] * LUMA[1] + a[..., 2] * LUMA[2]


FACADE_NZ_MAX = 0.3               # Milestone 10: an exterior view meters the facade (|normal z| below this)
FACADE_MIN_SHARE = 0.02           # ... when that leaves at least this share of the frame, else every surface


def meter_stats(light, albedo, index, depth, window_indices, blocks_across: int = METER_BLOCKS_ACROSS,
                min_coverage: float = METER_BLOCK_COVERAGE, min_albedo: float = METER_MIN_ALBEDO,
                normal_z=None, haze_indices=(), wall_normal_z=None, terrain_indices=None, building_indices=()) -> dict:
    """Incident-light statistics of a metering render.

    ``light`` = Diffuse Direct + Indirect (H x W x 3, colour-free), ``albedo``
    = Diffuse Color, ``index`` = object index, ``depth`` = Cycles Z. Interior
    mask: not a window index, a surface hit (depth < 1e9) and albedo
    luminance >= ``min_albedo``. Returns ``{"incident_p50": Y50 or None,
    "illuminant": [r, g, b] (sum over the mask) or None, "interior_frac",
    "blocks", "blocks_used", "block_px"}``; Y50 is the median of the block
    means of blocks that are at least ``min_coverage`` interior (block side
    ``width // blocks_across`` px). A per-pixel median at a few samples is 0
    (most paths find no light), block means are not.

    Milestone 10: ``normal_z`` (the world normal's Z, given for an exterior
    view) narrows the mask to the facades (``|z| < FACADE_NZ_MAX``: walls, not
    the ground, the roof or the sky) when they cover at least
    ``FACADE_MIN_SHARE`` of the frame; ``metered`` says ``facade`` or
    ``surfaces``.

    Fix round after P4b (17 Oct 2026): with ``normal_z`` the same pass also
    gives ``ground_p50`` (the block median of the incident light on the
    surface pixels facing up, ``normal_z > GROUND_NZ_MIN``, nearer than the
    first hit on the haze shell, the objects of ``haze_indices``; every
    ground pixel without haze) and ``ground_blocks_used``, for the ground cap
    of ``exterior_exposure``. ``incident_p50``, the mask and ``metered`` do
    not change.

    Fix round after P6a (22 Oct 2026): with ``wall_normal_z`` (the world
    normal's Z of an interior view's metering pass) the stats also give
    ``wall_illuminant`` (the light summed over the wall pixels: the interior
    mask, pass index 0 and ``|z| < views.WALL_NZ_ABS_MAX``, the walls of
    ``views.regions`` and of the GPU wall checks; None without light there) and
    ``wall_frac`` (their share of the frame), for the view's tint
    (``daylight_green``). Nothing else changes."""
    import numpy as np

    light = np.nan_to_num(np.asarray(light, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    albedo = np.nan_to_num(np.asarray(albedo, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    idx = np.rint(np.nan_to_num(np.asarray(index, dtype=np.float64))).astype(np.int64)
    d = np.nan_to_num(np.asarray(depth, dtype=np.float64), nan=DEPTH_BACKGROUND, posinf=DEPTH_BACKGROUND)
    if terrain_indices is None:                       # the terrain's reserved pass index (site.TERRAIN_PASS_INDEX)
        terrain_indices = (_terrain_index(),)
    surfaces = (~np.isin(idx, sorted(int(v) for v in window_indices))) & (d < DEPTH_BACKGROUND) & \
        (luminance(albedo) >= min_albedo)
    mask = surfaces
    metered = "surfaces"
    ground = None
    if normal_z is not None:
        nz = np.nan_to_num(np.asarray(normal_z, dtype=np.float64), nan=1.0)
        facade = mask & (np.abs(nz) < FACADE_NZ_MAX)
        # looks round L5 (review pass 1, item 9): the facade is the own building's walls (``building_indices``: the index the
        # metering pre-render gave them), never a fence, a plot wall or a neighbouring house's wall; where the own walls fill
        # too little of the frame the view meters every vertical surface as before (``facade_scope`` says which)
        scope = "vertical surfaces"
        if building_indices:
            own = facade & np.isin(idx, sorted(int(v) for v in building_indices))
            if own.size and float(own.mean()) >= FACADE_MIN_SHARE:
                facade, scope = own, "own building"
        if facade.size and float(facade.mean()) >= FACADE_MIN_SHARE:
            mask, metered = facade, "facade"
        # fix round after P4b: the sunlit ground in front of the haze shell (the ground cap of exterior_exposure).
        # Looks round L1: ground by material, not only by flatness: a green (lawn) albedo facing up more than sideways
        # (``GROUND_BANK_NZ_MIN``) is ground too, so a lawn bank is metered and capped like a flat lawn
        alb = albedo[..., :3]
        green = (alb[..., 1] >= LAWN_GREEN_RATIO * np.maximum(alb[..., 0], alb[..., 2])) & \
            (luminance(alb) >= LAWN_MIN_ALBEDO)
        # (review passes 1 and 2: only on the terrain objects, the reserved ``site.TERRAIN_PASS_INDEX`` of
        # ``terrain_indices``; trees, hedges, cars and plot walls keep index 0 and are no lawn bank)
        flat = surfaces & (nz > GROUND_NZ_MIN)
        bank = surfaces & (nz > GROUND_BANK_NZ_MIN) & green & np.isin(idx, sorted(int(v) for v in terrain_indices or ())) & ~flat
        ground = flat | bank
        shell = (d < DEPTH_BACKGROUND) & np.isin(idx, sorted(int(v) for v in haze_indices or ()))
        if shell.any():
            ground &= d < float(d[shell].min())
        ground_px = (int((ground & flat).sum()), int((ground & bank).sum()))        # counted after the haze-shell cut
    y = luminance(light)
    h, w = mask.shape
    b = max(1, w // max(1, blocks_across))
    hh, ww = (h // b) * b, (w // b) * b
    stats = {"incident_p50": None, "illuminant": None, "interior_frac": round(float(mask.mean()), 4) if mask.size else 0.0,
             "blocks": 0, "blocks_used": 0, "block_px": b}
    if normal_z is not None:
        stats.update(metered=metered, facade_scope=scope if metered == "facade" else None, ground_p50=None, ground_blocks_used=0, incident_hi=None, incident_hi_blocks=0,
                     ground_basis=None)

    def block_median(sel, q: float = 0.5):
        shape = (hh // b, b, ww // b, b)
        m = sel[:hh, :ww]
        count = m.reshape(shape).sum(axis=(1, 3))
        ysum = np.where(m, y[:hh, :ww], 0.0).reshape(shape).sum(axis=(1, 3))
        good = count >= min_coverage * b * b
        if not good.any():
            return int(count.size), 0, None
        means = ysum[good] / count[good]
        return int(count.size), int(good.sum()), float(np.median(means) if q == 0.5 else np.quantile(means, q))
    if hh and ww:
        stats["blocks"], stats["blocks_used"], stats["incident_p50"] = block_median(mask)
        if normal_z is not None:
            # looks round L1: the sunlit wall, the EXTERIOR_WALL_QUANTILE of the same blocks (the median of a view that
            # sees a sunlit and a shaded wall is the shaded one). Review pass 1: only on a facade metering with at least
            # EXTERIOR_WALL_MIN_BLOCKS blocks: a quantile of a few blocks is a sliver, a fence or a leaf in the sun
            stats["incident_hi_blocks"] = stats["blocks_used"]
            if metered == "facade" and stats["blocks_used"] >= EXTERIOR_WALL_MIN_BLOCKS:
                stats["incident_hi"] = block_median(mask, EXTERIOR_WALL_QUANTILE)[2]
            stats["ground_basis"] = {"flat_px": ground_px[0], "lawn_bank_px": ground_px[1]}
        if ground is not None:
            _n, stats["ground_blocks_used"], stats["ground_p50"] = block_median(ground)
    if mask.any():
        total = light[mask].sum(axis=0)
        if float(total.sum()) > 0:
            stats["illuminant"] = [float(v) for v in total]
    if wall_normal_z is not None:
        # fix round after P6a: the light on the walls the GPU olive check judges (views.regions' struct:walls)
        from wenart.views import WALL_NZ_ABS_MAX

        wnz = np.nan_to_num(np.asarray(wall_normal_z, dtype=np.float64), nan=1.0)
        unindexed = (idx == 0) | np.isin(idx, sorted(int(v) for v in terrain_indices or ()))
        walls = surfaces & unindexed & (np.abs(wnz) < WALL_NZ_ABS_MAX)
        stats["wall_frac"] = round(float(walls.mean()), 4) if walls.size else 0.0
        stats["wall_illuminant"] = None
        if walls.any():
            wall_total = light[walls].sum(axis=0)
            if float(wall_total.sum()) > 0:
                stats["wall_illuminant"] = [float(v) for v in wall_total]
    return stats


def exposure_from(y50: float, target: float = EXPOSURE_TARGET, limits: tuple[float, float] = EXPOSURE_LIMITS,
                  step: float = EXPOSURE_STEP) -> tuple[float, float, bool]:
    """``(ev, ev_raw, at_limit)``: ``ev_raw = log2(target / y50)``, clamped to
    ``limits`` and rounded to ``step`` stops (1/6: reruns land on the same value)."""
    lo, hi = limits
    raw = math.log2(float(target) / max(float(y50), 1e-9))
    clamped = min(hi, max(lo, raw))
    ev = round(round(clamped / step) * step, 6)
    return ev, round(raw, 4), bool(raw < lo or raw > hi)


def exterior_exposure(facade_p50: float, ground_p50, target: float = EXPOSURE_TARGET,
                      limits: tuple[float, float] = EXPOSURE_LIMITS,
                      headroom: float = EXTERIOR_GROUND_HEADROOM_STOPS,
                      ground_target: float | None = None) -> tuple[float, float, bool, dict]:
    """``(ev, ev_raw, at_limit, record)`` of an exterior view (pure; fix round after P4b, 17 Oct 2026). What: the
    facade exposure (Milestone 10, ``exposure_from(facade_p50)``) capped so the sunlit ground is never more than
    ``headroom`` stops over the target: ``ev_raw = min(raw_facade, raw_ground + headroom)``, then the limits and the
    1/6-stop rounding of ``exposure_from``. Why: P4b's real03 ext_3 / ext_4 metered the shaded back facade 2.5 stops
    over the sunlit views and the sunlit lawn came out cream. How: per view, no state shared between cameras (subset
    renders, agent previews and variants keep agreeing; the lead's rule "metered per view on the facade" stays, the
    ground only caps it). A sunlit-facade view has ``raw_facade <= raw_ground + headroom`` and does not change; no
    ground blocks (``ground_p50`` None) means no cap. ``record`` = ``{"ev_facade", "ev_ground", "ground_p50",
    "ground_headroom_stops", "ground_cap", "ground_rule"}`` for the exposure record. Looks round L1: ``ground_target``
    (None = ``target``) is what the lawn is judged against when the facade is aimed at another value (the sunlit wall of
    ``EXTERIOR_TARGET``): ``ev_raw = min(log2(target / facade), log2(ground_target / ground) + headroom)``."""
    ev_f, raw_f, _lim = exposure_from(facade_p50, target, limits)
    rec = {"ev_facade": ev_f, "ev_ground": None, "ground_p50": None, "ground_headroom_stops": float(headroom),
           "ground_cap": False, "ground_rule": "no ground in front of the haze to meter: the facade exposure"}
    try:
        ground = float(ground_p50)
    except (TypeError, ValueError):
        ground = float("nan")
    if not math.isfinite(ground) or ground <= 0.0:
        return (*exposure_from(facade_p50, target, limits), rec)
    gtarget = float(target if ground_target is None else ground_target)
    raw_g = math.log2(gtarget / ground)
    rec.update(ev_ground=round(raw_g, 4), ground_p50=round(ground, 6), ground_target=gtarget)
    capped = raw_g + float(headroom)
    if capped < raw_f:
        rec.update(ground_cap=True,
                   ground_rule=(f"the facade exposure would show the sunlit ground {raw_f - raw_g:.2f} stops over the "
                                f"target (more than {float(headroom):g}): the ground exposure + {float(headroom):g} "
                                f"stops"), stops_capped=round(raw_f - capped, 4))
        lo, hi = limits
        ev = round(round(min(hi, max(lo, capped)) / EXPOSURE_STEP) * EXPOSURE_STEP, 6)
        return ev, round(capped, 4), bool(capped < lo or capped > hi), rec
    rec["ground_rule"] = f"the ground within {float(headroom):g} stops of the target: the facade exposure"
    return (*exposure_from(facade_p50, target, limits), rec)


def normalise_whitepoint(rgb) -> list[float]:
    """Scale an RGB whitepoint to luminance 1 (Blender reads it back unchanged then)."""
    lum = float(luminance(rgb))
    return [round(float(v) / lum, 6) for v in rgb]


def whitepoint_from(illuminant, residual: float) -> list[float] | None:
    """Whitepoint of the grey-card white balance: the illuminant normalised to
    G = 1, raised to ``1 - residual`` (0 = full correction, 1 = none) and
    normalised to luminance 1. None when a channel has no light."""
    ill = [float(v) for v in illuminant]
    if len(ill) != 3 or min(ill) <= 0 or not all(math.isfinite(v) for v in ill):
        return None
    g = ill[1]
    k = 1.0 - float(residual)
    return normalise_whitepoint([(v / g) ** k for v in ill])


def exterior_daylight_record(illuminants, residual: float, sun_lamp_rgb=None, sun_lamp_kelvin=None,
                             metered_on=()) -> dict | None:
    """The white point of the scene's own daylight, the one an exterior view takes (pure; looks round L1, 13 Dec 2026):
    ``whitepoint_from`` of the light the exterior views meter (``illuminants``: the ``illuminant`` of each exterior
    view's metering pass, summed: the sun and the sky on the facades as the camera sees them, the sunlit facades
    carrying most of it) with the mood's ``residual``, else of the sun lamp's own colour (``sun_lamp_rgb``, its
    temperature ``sun_lamp_kelvin``) when no exterior view gave light, else None. Why: the interior meter reads the
    light of one room (a car park read 2,890.7 K and turned every real13 exterior blue); the sky and the sun of the
    scene are what an exterior view is lit by. The record keeps ``source``, ``metered_on``, the lamp's colour and
    temperature for diagnosis; ``kelvin`` and ``tint`` are added by the caller (Blender's reading)."""
    total = [0.0, 0.0, 0.0]
    used = 0
    for ill in illuminants or ():
        if ill is not None and len(ill) == 3 and all(math.isfinite(float(v)) and float(v) >= 0.0 for v in ill):
            total = [a + float(b) for a, b in zip(total, ill)]
            used += 1
    wp = whitepoint_from(total, residual) if used else None
    if wp is not None:
        source = (f"the light of {used} exterior view(s) (the sun and the sky on the facades), residual {float(residual):g}")
    elif sun_lamp_rgb is not None:
        wp = whitepoint_from(sun_lamp_rgb, residual)
        source = (f"the sun lamp's colour ({float(sun_lamp_kelvin):.0f} K), residual {float(residual):g}: no exterior "
                  f"view gave light to meter" if sun_lamp_kelvin is not None else
                  f"the sun lamp's colour, residual {float(residual):g}: no exterior view gave light to meter")
    if wp is None:
        return None
    return {"whitepoint": wp, "residual": float(residual), "source": source,
            "metered_on": [str(n) for n in metered_on] if used else [],
            "sun_lamp_kelvin": None if sun_lamp_kelvin is None else float(sun_lamp_kelvin),
            "sun_lamp_whitepoint": None if sun_lamp_rgb is None else whitepoint_from(sun_lamp_rgb, residual)}


def rig_share(all_illuminant, day_illuminant) -> float | None:
    """The share of a view's metered light that comes from the room-light rig (pure; fix round after P3, 16-17 Oct
    2026): ``1 - luminance(day) / luminance(all)``, clamped to 0..1, where ``all_illuminant`` is the metering pass's
    illuminant (``meter_stats``) with everything lit and ``day_illuminant`` the same view metered with every rig
    object hidden. None when the view has no light to meter; 1 when nothing is left without the rig."""
    if all_illuminant is None or len(all_illuminant) != 3:
        return None
    total = float(luminance([float(v) for v in all_illuminant]))
    if not math.isfinite(total) or total <= 0.0:
        return None
    day = 0.0 if day_illuminant is None or len(day_illuminant) != 3 else \
        float(luminance([float(v) for v in day_illuminant]))
    if not math.isfinite(day):
        return None
    return round(min(1.0, max(0.0, 1.0 - day / total)), 6)


def rig_share_p50(all_p50, day_p50) -> float | None:
    """A second rig share for diagnosis only (pure; fix round after P4b, 17 Oct 2026, the verifier's better fix of the
    "orange cast does not rise with the share" finding): ``clamp(1 - day_p50 / all_p50, 0, 1)`` from the block
    medians of the two metering passes, recorded as ``wb_rig_share_p50`` next to ``wb_rig_share`` (the ratio of
    sums, an incident-light-weighted mean of the block shares, which sets the white point). It never moves the white
    point; it gives the data to decide later whether the share should be measured differently. None without light."""
    try:
        total, day = float(all_p50), float(day_p50 if day_p50 is not None else 0.0)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(total) and math.isfinite(day)) or total <= 0.0:
        return None
    return round(min(1.0, max(0.0, 1.0 - day / total)), 6)


WALL_RIG_RULE = "measured only (fix round after P6b): the white point still mixes by the frame's rig share"


def wall_rig_record(all_stats: dict | None, day_stats: dict | None, lamp_rgb=None) -> dict | None:
    """The light on a view's walls in its two metering passes (pure; fix round after P6b, 23 Oct 2026; the P6b
    verifier's better fix of the orange finding, step 1: measure first). What: ``share`` (the walls' share of the
    all-light metering frame, ``meter_stats`` ``wall_frac``), ``rig_share`` (``rig_share`` of the walls' light with
    everything lit and with the rig hidden), ``light_rgb`` / ``day_rgb`` (the colour of the walls' light in each pass,
    luminance 1), ``rig_rgb`` (the colour of the rig light measured on the walls: all-light minus daylight, luminance 1;
    None under a walls' rig share of ``WB_RIG_SHARE_MIN`` or with a channel not positive, metering noise), ``rig_rb``
    (its linear R/B), ``lamp_rb`` (the linear R/B of ``lamp_rgb``, the rig lamp's colour the white point mixes,
    ``kelvin_whitepoint``), ``rig_kelvin`` (None here; ``Look._view_white`` sets Blender's reading of ``rig_rgb``) and
    ``rule``. Why: P6b's mid-share halls read warmer than their frame-wide rig share explains (giris_holu_2: frame
    share 0.62, block-median share 0.74; a wall lit by the bare 4000 K lamp alone would read about 1.50 under its white
    point, it read 1.599) and the walls are what the GPU orange check judges; whether their own share is near 1 or
    their rig light warmer than the lamp (the bounce off the oak floors and the greige paint) decides the next rule
    (the shim of P6b's scene: the latter, module docstring). No white point reads it. None when the all-light pass
    metered no walls (no ``wall_illuminant``: an exterior view, a meter without ``walls``); no ``rig_share`` without
    light on the walls or without a wall metering of the daylight pass (a daylight pass whose walls got no light
    gives 1)."""
    if not all_stats or "wall_illuminant" not in all_stats:
        return None
    day_stats = day_stats or {}
    rec = {"share": all_stats.get("wall_frac"), "rig_share": None, "light_rgb": None, "day_rgb": None,
           "rig_rgb": None, "rig_rb": None, "lamp_rb": None, "rig_kelvin": None, "rule": WALL_RIG_RULE}
    lamp = [float(v) for v in lamp_rgb] if lamp_rgb is not None and len(lamp_rgb) == 3 else None
    if lamp and lamp[2] > 0.0 and all(math.isfinite(v) for v in lamp):
        rec["lamp_rb"] = round(lamp[0] / lamp[2], 4)

    def unit(rgb):
        vals = [float(v) for v in rgb or ()]
        if len(vals) != 3 or min(vals) <= 0.0 or not all(math.isfinite(v) for v in vals):
            return None
        return normalise_whitepoint(vals)
    all_wall, day_wall = all_stats.get("wall_illuminant"), day_stats.get("wall_illuminant")
    if all_wall is None or "wall_illuminant" not in day_stats:      # no wall light, or a daylight pass without walls
        rec["light_rgb"] = None if all_wall is None else unit(all_wall)
        return rec
    rec["rig_share"] = rig_share(all_wall, day_wall)
    rec["light_rgb"], rec["day_rgb"] = unit(all_wall), unit(day_wall)
    if rec["rig_share"] is None or rec["rig_share"] < WB_RIG_SHARE_MIN:
        return rec
    day = [float(v) for v in day_wall] if day_wall is not None and len(day_wall) == 3 else [0.0, 0.0, 0.0]
    rig = unit([float(a) - d for a, d in zip(all_wall, day)])
    # fix round after P6b (23 Oct 2026), review: normalise_whitepoint rounds to 6 places, so a channel under 5e-7 of
    # the luminance reads 0 (no rig colour then, as for a channel not positive; R/B would divide by 0)
    if rig is not None and min(rig) > 0.0:
        rec["rig_rgb"], rec["rig_rb"] = rig, round(rig[0] / rig[2], 4)
    return rec


def wall_rig_mix(walls: dict | None, lamp_rgb, share) -> tuple[list, float | None, str]:
    """``(rig colour, share, source)`` the view's white point mixes (pure; 30 Oct 2026, ``RENDER_CODE_VERSION``
    m13.6): the rig light as the view's walls get it (``walls``: ``wall_rig_record``'s ``rig_rgb``, the all-light
    minus the daylight on the walls) by the walls' own rig share, when ``WB_RIG_FROM_WALLS`` and the walls cover at
    least ``WB_WALLS_MIN_SHARE`` of the metering frame with a measured rig colour; else the lamp's colour
    (``lamp_rgb``, ``kelvin_whitepoint``) by the frame's ``share``. Why: real04 run 20261029-201533-full, GPU test
    test_rig_lit_rooms_have_no_orange_cast: the corridors cam_r_L1_koridor_1 (rig share 0.53) and
    cam_r_L-1_koridor_2_1 (0.71) read wall R/B 1.465 and 1.348 against a bound of 1.343; the rig light reached their
    walls at 3,600 K and 3,533 K (linear R/B 3.40 and 3.56) from 4,000 K lamps (2.65): the oak floors and greige walls
    warm it on its way, which the lamp's colour in the mix never took out (the P6b shim of real03 measured the same,
    3,266-3,614 K; render docstring, fix round after P6b). The daylight part keeps the project's daylight colour, so a
    room keeps the warmth its daylight brings, as the daylight rooms do."""
    lamp = [float(v) for v in lamp_rgb]
    if not WB_RIG_FROM_WALLS or not isinstance(walls, dict):
        return lamp, share, "lamp"
    rgb, wshare, frac = walls.get("rig_rgb"), walls.get("rig_share"), walls.get("share")
    try:
        ok = (rgb is not None and len(rgb) == 3 and min(float(v) for v in rgb) > 0.0 and wshare is not None
              and float(wshare) >= WB_RIG_SHARE_MIN and frac is not None and float(frac) >= WB_WALLS_MIN_SHARE)
    except (TypeError, ValueError):
        ok = False
    if not ok:
        return lamp, share, "lamp"
    return [float(v) for v in rgb], float(wshare), "walls"


def room_rig_kelvin(lights, room_id) -> tuple[float | None, str | None]:
    """``(kelvin, source)``: the colour temperature of the rig light a view of ``room_id`` is balanced for (pure; fix
    round after P4b, 17 Oct 2026). ``lights`` = ``[(room_id, kelvin, energy)]`` of the shown rig lights with a
    temperature, in scene order. The camera room's own lights give it (``source`` ``room``; lights of several
    temperatures in one room: their energy-weighted mean in mired); a room without rig lights falls back to the first
    light of the scene (``scene``); no light: ``(None, None)``. Why: the rig may light halls, stairs and baths at a
    neutral temperature and bedrooms and living rooms at 2700 K (the P4b interior glazing finding: a 2700 K hall seen
    through the glass from a daylight room reads amber); the scene-wide first light (P4b: a 2700 K bedside lamp)
    would balance a 4000 K hall as if lit at 2700 K, a white wall at share 1 at linear R/B 0.33 (blue)."""
    rows = [(None if r is None else str(r), float(k), max(0.0, float(e or 0.0))) for r, k, e in lights or ()
            if k is not None and math.isfinite(float(k)) and float(k) > 0.0]
    if not rows:
        return None, None
    own = [(k, e) for r, k, e in rows if room_id is not None and r == str(room_id)]
    if not own:
        return round(rows[0][1], 1), "scene"
    if len({k for k, _e in own}) == 1:
        return round(own[0][0], 1), "room"
    total = sum(e for _k, e in own)
    weights = [e if total > 0.0 else 1.0 for _k, e in own]
    mired = sum(w * 1e6 / k for w, (k, _e) in zip(weights, own)) / sum(weights)
    return round(1e6 / mired, 1), "room"


def mixed_whitepoint(project_wp, rig_rgb, share, residual, rig_residual: float | None = None) -> list[float]:
    """The white point of one view (pure; fix round after P3, 16-17 Oct 2026; fix round after P4a, 17 Oct 2026).
    What: the project white point ``project_wp`` (metered on daylight, the anchor) moved toward the rig by the view's
    ``share`` of rig light. Why: P3 applied the 5,635 K daylight point to rooms lit only by the 2700 K rig (24 of 48
    views orange). How: the project's daylight colour is recovered from its white point (``whitepoint_from`` is
    ``normalise((ill / G) ^ (1 - residual))``, so the illuminant is the white point to the power ``1 / (1 -
    residual)``), both light colours are scaled to luminance 1 and mixed linearly by ``share`` (light adds; the share
    is a luminance share). The white point is that light divided by the cast the view keeps: the project's daylight
    colour to the power ``residual`` (the mood's cast of the daylight rooms) times ``(rig / day) ^ (share x
    rig_residual)``, the optional extra warmth of the rig part (``WB_RIG_RESIDUAL`` when None, at most ``residual``).
    So a white surface lit by the view's own light keeps the daylight rooms' cast at every share (P4a: the residual
    applied to the rig's own colour left 2700 K ^ 0.35 in every rig-lit hall, linear R/B 2.24 on white against
    1.145 in the daylight rooms). ``share`` 0 (or a residual of 1: no correction at all) gives the project white
    point, ``share`` 1 ``normalise(rig / day ^ residual)`` with no extra warmth. ``rig_rgb`` is the rig's light colour
    (``kelvin_whitepoint`` at the rig temperature)."""
    wp = normalise_whitepoint([float(v) for v in project_wp])
    try:
        s = min(1.0, max(0.0, float(share)))
    except (TypeError, ValueError):
        return wp
    r = float(residual or 0.0)
    k = 1.0 - r
    if s <= 0.0 or k <= 1e-6 or not math.isfinite(s):
        return wp
    extra = WB_RIG_RESIDUAL if rig_residual is None else float(rig_residual)
    extra = min(max(r, 0.0), max(0.0, extra)) if math.isfinite(extra) else 0.0
    day = normalise_whitepoint([max(v, 1e-9) ** (1.0 / k) for v in wp])
    rig = normalise_whitepoint([max(float(v), 1e-9) for v in rig_rgb])
    light = [(1.0 - s) * d + s * q for d, q in zip(day, rig)]
    cast = [d ** r * (q / d) ** (s * extra) for d, q in zip(day, rig)]
    return normalise_whitepoint([v / c for v, c in zip(light, cast)])


def green_ratio(rgb) -> float | None:
    """``G / sqrt(R x B)`` of a light colour or a white point (pure; fix round after P5, 22 Oct 2026): 1 for a grey,
    over 1 for a green light, under 1 for a magenta one; the axis a white point's tint moves along with its R/B (the
    temperature) kept. None without a positive, finite value in every channel."""
    try:
        r, g, b = (float(v) for v in rgb)
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(v) and v > 0.0 for v in (r, g, b)):
        return None
    return g / math.sqrt(r * b)


def daylight_green(stats: dict | None, meter: str | None = None,
                   min_share: float = WB_TINT_WALL_MIN_SHARE) -> tuple[float | None, str | None]:
    """``(green ratio, source)`` of a view's daylight from its metering stats (pure; fix round after P6a, 22 Oct 2026).
    What: with ``meter`` (``WB_TINT_METER`` when None) ``surfaces`` ``green_ratio`` of the light on every interior
    surface (``illuminant``, source ``surfaces``, as m13.4 metered it); with ``walls`` that of the light on the walls
    (``wall_illuminant``, source ``walls``) when they cover at least ``min_share`` of the metering frame
    (``wall_frac``), else the surfaces' green; ``(None, None)`` without light. Why: the walls are what the GPU olive
    check judges and their light is greener than the room's (the lawn bounce on the upper walls; P6a's olive bedrooms
    1.38-1.44 on the walls against 1.22-1.24 over every surface, ``WB_TINT_METER``). Stats without the wall keys (a
    meter without ``walls``) give the surfaces' green."""
    meter = WB_TINT_METER if meter is None else meter
    if meter not in WB_TINT_METERS:
        raise ValueError(f"daylight_green: meter {meter!r} is not one of {WB_TINT_METERS}")
    if not stats:
        return None, None
    if meter == "walls":
        try:
            wall_share = float(stats.get("wall_frac") or 0.0)
        except (TypeError, ValueError):
            wall_share = 0.0
        wall = green_ratio(stats.get("wall_illuminant")) if stats.get("wall_illuminant") else None
        if wall is not None and wall_share >= min_share:
            return wall, "walls"
    every = green_ratio(stats.get("illuminant")) if stats.get("illuminant") else None
    return (every, "surfaces") if every is not None else (None, None)


def view_tint_gain(anchor, day_green, residual, share=0.0, gain_max: float = WB_TINT_GAIN_MAX,
                   keep_green_residual: bool | None = None) -> float:
    """The factor on a view's white point's G that gives it the green-magenta tint of its own daylight (pure; fix
    round after P5, 22 Oct 2026). What: ``(day_green ^ (1 - residual) / green_ratio(anchor)) ^ (1 - share)``, clamped
    to ``1 / gain_max .. gain_max``; 1.0 without the view's daylight (``day_green`` None: a windowless room) or with
    an anchor that has no green ratio. ``day_green`` is ``green_ratio`` of the view's daylight illuminant (metered with
    the rig hidden), ``share`` the view's rig share (the rig part keeps the rig's own colour, ``mixed_whitepoint``).
    Why: P5 real04's sunlit L0 bedrooms read olive under the project anchor (metered on the terrace, green ratio 1.00):
    their daylight is mostly sunlight bounced off the green ground (green ratio 1.32-1.40 in the bpy 5.2.2 shim).
    How: the anchor is ``whitepoint_from(day, residual)``, so its green ratio is the project daylight's to the power
    ``1 - residual``; the view's daylight to the same power over it is the tint the anchor leaves in the view; the
    view keeps the mood's residual of its own tint, as of the project's cast. The temperature (R/B of the white
    point) does not change (``tinted_whitepoint``): Blender reads 5,635 K -> 5,725 K and tint 5.3 -> 42.1 at the
    largest gain measured (1.243).

    Fix round after P6a (22 Oct 2026): ``day_green`` is ``daylight_green`` of the daylight-only pass (the walls' light,
    ``WB_TINT_METER``), and ``keep_green_residual`` (``WB_TINT_KEEP_GREEN_RESIDUAL`` when None) chooses the rule:
    True keeps the mood's residual of the view's green (the formula above, m13.4's); False leaves no green on white,
    ``(day_green / green_ratio(anchor)) ^ (1 - share)`` (the P6a verifier's rule: P6a's e_yatak_odasi_2 kept 1.2154 ^
    0.35 = 1.070 on white; it also puts no anchor green on another view, as real03's green anchor would under the
    analyst's division by the anchor's daylight). The shim numbers of both are at ``WB_TINT_METER``. A residual of 1
    (no correction) gives 1.0 under both."""
    g_anchor = green_ratio(anchor)
    try:
        day = float(day_green)
    except (TypeError, ValueError):
        return 1.0
    if g_anchor is None or not math.isfinite(day) or day <= 0.0:
        return 1.0
    k = 1.0 - float(residual or 0.0)
    try:
        s = min(1.0, max(0.0, float(share or 0.0)))
    except (TypeError, ValueError):
        s = 0.0
    if k <= 1e-6 or not math.isfinite(s):
        return 1.0
    keep = WB_TINT_KEEP_GREEN_RESIDUAL if keep_green_residual is None else bool(keep_green_residual)
    gain = ((day ** k if keep else day) / g_anchor) ** (1.0 - s)
    hi = max(1.0, float(gain_max))
    return round(min(hi, max(1.0 / hi, gain)), 6)


def tinted_whitepoint(wp, gain: float) -> list[float]:
    """``wp`` with its G times ``gain``, normalised to luminance 1 (pure; fix round after P5): the white point's R/B
    (its temperature) is unchanged, its tint moves (``view_tint_gain``). A gain of 1 gives ``normalise_whitepoint``."""
    w = [float(v) for v in wp]
    return normalise_whitepoint([w[0], w[1] * float(gain), w[2]])


def wb_residual(mood: str | None) -> tuple[float, str | None]:
    """``(residual, note)`` for a light mood: ``WB_RESIDUAL`` (the Milestone 5 moods), else the mood's
    ``wb_residual`` in the vocabulary's ``LIGHTING`` table (Milestone 10's moods of ``wenart/style/finishes.py``:
    blue hour, interior evening, ...; review #37); unknown moods get 0 and a note."""
    key = str(mood or "").strip().lower()
    if key in WB_RESIDUAL:
        return WB_RESIDUAL[key], None
    try:
        from wenart.style.vocabulary import LIGHTING
        value = (LIGHTING.get(key) or {}).get("wb_residual")
    except ImportError:
        value = None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value), None
    return 0.0, f"mood {mood!r} has no white-balance residual (scene built before Milestone 5?): full correction"


def window_clip_frac(display_rgb, index, window_indices, level: float = WINDOW_CLIP_LEVEL) -> float | None:
    """Share of window pixels whose display channels are all >= ``level``
    (0..1 floats, or uint8 scaled by 255); None when no window is in view."""
    import numpy as np

    rgb = np.asarray(display_rgb)
    rgb = rgb.astype(np.float64) / 255.0 if rgb.dtype == np.uint8 else rgb.astype(np.float64)
    idx = np.asarray(index)
    win = np.isin(idx, sorted(int(v) for v in window_indices))
    if not win.any():
        return None
    clipped = (rgb[..., :3] >= level).all(axis=-1) & win
    return round(float(clipped.sum()) / float(win.sum()), 4)


def bounce_settings(max_bounces: int) -> dict:
    """The Cycles bounce limits of ``--max-bounces N`` (the ``ctl_direct`` control, docs/milestone6.md
    §6.2): N diffuse, glossy and volume bounces, so the room gets no more than N bounces of indirect
    light (0 = direct light only); transmission and the total stay at ``MIN_GLASS_BOUNCES`` or more so
    a camera ray still passes both faces of the window glass and the panes show the sky. A plain
    ``max_bounces = N`` turned every pane black with N = 0 (review L1)."""
    n = int(max_bounces)
    keep = max(n, MIN_GLASS_BOUNCES)
    return {"max_bounces": keep, "diffuse_bounces": n, "glossy_bounces": n, "volume_bounces": n,
            "transmission_bounces": keep}


def clamp_record(clamp_indirect: float | None = None) -> dict:
    """The per-sample clamps a render sets (pure; fix round after P6a, 22 Oct 2026): ``{"direct", "indirect"}``,
    ``CLAMP_DIRECT`` and ``clamp_indirect`` (``CLAMP_INDIRECT`` when None), for ``configure_render`` and the render
    manifest's ``clamp``. 0 means no clamp."""
    return {"direct": float(CLAMP_DIRECT),
            "indirect": float(CLAMP_INDIRECT if clamp_indirect is None else clamp_indirect)}


def camera_lens(cam) -> dict:
    """``{"lens_mm", "sensor_mm"}`` of a Blender camera object as rendered (Milestone 8: every entry of the
    render manifest records the lens its pixels were taken with; the scene manifest's plan has the same)."""
    return {"lens_mm": round(float(cam.data.lens), 4), "sensor_mm": round(float(cam.data.sensor_width), 4)}


def render_key(settings: dict) -> str:
    """First 16 hex of sha256 over the canonical JSON of the render settings."""
    blob = json.dumps(settings, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def key_settings(samples: int, resolution, denoiser, exposure_mode: str, exposure_value, target: float,
                 wb_mode: str, wb_fixed, hidden, plugged, look_from_values: dict | None = None,
                 alt_look: str | None = None, max_bounces: int | None = None, ev_offset: float = 0.0,
                 preview_quality: int | None = None, limits=None, project_whitepoint=None,
                 clamp_indirect: float | None = None, daylight_whitepoint=None) -> dict:
    """What the render key covers (docs/milestone5.md §2.5, docs/milestone6.md
    §5 rows 10-11, docs/milestone7.md §6.1). With ``look_from_values``
    (``{"ev", "whitepoint"}`` of the source entry) the exposure and white
    balance are mode ``from`` with those values; ``alt_look``, ``max_bounces``,
    ``ev_offset`` and ``preview_quality`` are the Milestone 6 control flags;
    ``view_transform`` and ``look`` are the display transform of the PNG and
    the preview (Milestone 7: a change of the default look re-renders).
    Milestone 13: ``limits`` (the EV limits of the run, ``EXPOSURE_LIMITS`` when None) and the project whitepoint
    (``project_whitepoint`` for mode ``project``; the kelvin value for mode ``kelvin``) are part of the key. Fix round
    after P6a (22 Oct 2026): an indirect clamp other than ``CLAMP_INDIRECT`` is part of the key (``clamp_indirect``);
    the default is not, so the keys of the renders before it do not change. Looks round L1 (13 Dec 2026): a view that
    takes the scene's own daylight white point (``daylight_whitepoint``) has it in the key."""
    if look_from_values is not None:
        exposure = {"mode": "from", "ev": look_from_values.get("ev"), "whitepoint": look_from_values.get("whitepoint")}
        wb = "from"
    else:
        if exposure_mode == "auto":
            exposure = {"mode": "auto", "target": float(target),
                        "limits": list(EXPOSURE_LIMITS if limits is None else limits)}
        elif exposure_mode == "fixed":
            exposure = {"mode": "fixed", "ev": float(exposure_value)}
        else:
            exposure = {"mode": "off"}
        if wb_mode == "fixed":
            wb = "fixed:" + ",".join(f"{v:.6f}" for v in wb_fixed)
        elif wb_mode == "kelvin":
            wb = f"kelvin:{float(wb_fixed[0]):g}"
        elif wb_mode == "project":
            wb = "project:" + (",".join(f"{float(v):.6f}" for v in project_whitepoint) if project_whitepoint else "none")
            if daylight_whitepoint:
                # looks round L1: a view under the exterior sky is balanced on the scene's own daylight
                wb += "|daylight:" + ",".join(f"{float(v):.6f}" for v in daylight_whitepoint)
        else:
            wb = wb_mode
    settings = {"samples": int(samples), "resolution": [int(v) for v in resolution], "denoiser": denoiser,
                "exposure": exposure, "white_balance": wb, "passes": list(PASSES),
                "hidden": sorted(hidden), "plugged": sorted(plugged), "code": RENDER_CODE_VERSION,
                "view_transform": VIEW_TRANSFORM, "look": LOOK, "alt_look": alt_look or None, "max_bounces": None if max_bounces is None else int(max_bounces),
                "ev_offset": round(float(ev_offset or 0.0), 6),
                "preview_quality": None if preview_quality is None else int(preview_quality)}
    if max_bounces is not None:
        # The applied limits (review L1): a --max-bounces render of the old rule (max_bounces only, black
        # panes) gets another key. Absent for a normal render, so its key is unchanged.
        settings["bounces"] = bounce_settings(max_bounces)
    clamp = clamp_record(clamp_indirect)["indirect"]
    if clamp != CLAMP_INDIRECT:
        # fix round after P6a: a clamp A/B render gets another key; absent at the default, so the key is unchanged
        settings["clamp_indirect"] = clamp
    return settings


# --------------------------------------------------------------------------
# Window pull (numpy; docs/milestone6.md §5 row 7)
# --------------------------------------------------------------------------

def pane_mask(index, albedo, window_indices, albedo_max: float = PANE_ALBEDO_MAX):
    """bool H x W: window pixels (pass index of a window) whose Diffuse Color
    luminance is below ``albedo_max``: the glass, not the painted frame."""
    import numpy as np

    idx = np.rint(np.nan_to_num(np.asarray(index, dtype=np.float64))).astype(np.int64)
    win = np.isin(idx, sorted(int(v) for v in window_indices))
    alb = luminance(np.nan_to_num(np.asarray(albedo, dtype=np.float64)))
    return win & (alb < albedo_max)


def interior_pane_mask(channels: dict, products: dict, interior_windows):
    """bool H x W: the glass pixels of the interior windows in view (``pane_mask`` of the window indices
    ``interior_windows``, ``Context.interior_windows``); None without interior glazing in the scene or without the
    index or the Diffuse Color pass (pass before P5, 17 Oct 2026: shared by ``RenderRun.interior_pull`` and
    ``RenderRun.interior_glazing``)."""
    interior = set(interior_windows or ())
    if not interior or products.get("index") is None:
        return None
    albedo = find_rgb(channels, "Diffuse Color", "DiffCol")
    if albedo is None:
        return None
    return pane_mask(products["index"], albedo, interior)


def interior_window_ids(manifest: dict | None) -> set[str]:
    """The wenart ids of the interior glazing of a scene manifest (pure; fix round after P4b, 17 Oct 2026): the
    window entries whose ``room_ids`` (``cameras.opening_rooms``: the rooms whose outline carries the opening) name
    two or more rooms, none of them open-air (``open_air``: a window onto a roof terrace looks outside). Why: the
    window pull is meant for the sunlit outside; real03 has 19 windows between halls, stairs, studios and bedrooms and
    P4b pulled them like outside windows (yasama_8_3, giris_holu_3_1 and yangin_merdiveni_1 at k 1: the neighbouring
    room a stop darker and more saturated; 13.9 % clipped panes in yasama_8_3). The walls' ``exterior`` flags are not
    used: real03 flags 8 of these walls exterior."""
    types = room_types_from_manifest(manifest)
    out: set[str] = set()
    for o in (manifest or {}).get("objects") or []:
        rooms = [str(r) for r in o.get("room_ids") or [] if r]
        if o.get("kind") == "window" and o.get("wenart_id") and len(set(rooms)) >= 2 \
                and not any(open_air(types.get(r)) for r in rooms):
            out.add(str(o["wenart_id"]))
    return out


def interior_window_indices(window_objects, manifest: dict | None) -> set[int]:
    """Pass indices of the interior glazing (pure; fix round after P4b): ``window_objects`` = ``[(wenart_id,
    pass_index)]`` of the scene's window objects (frame and glass share the index), ``interior_window_ids`` of the
    scene manifest. Empty without a manifest (every window is pulled, as before)."""
    ids = interior_window_ids(manifest)
    return {int(p) for w, p in window_objects or () if w is not None and str(w) in ids and int(p) > 0}


def lawn_mask(albedo, normal, depth, index=None, haze_indices=(), terrain_indices=None):
    """bool H x W: the lawn of an exterior view (pure; fix round after P4b, 17 Oct 2026): surface hits facing up
    (world normal z above ``GROUND_NZ_MIN``) whose Diffuse Color is green (G at least ``LAWN_GREEN_RATIO`` times the
    larger of R and B, luminance at least ``LAWN_MIN_ALBEDO``), nearer than the first hit on the haze shell (the
    objects of ``haze_indices``; the far ground behind the shell is haze-whitened by design). The lawn has no pass
    index of its own (the terrain is index 0), so its albedo picks it out."""
    import numpy as np

    alb = np.nan_to_num(np.asarray(albedo, dtype=np.float64))[..., :3]
    n = np.nan_to_num(np.asarray(normal, dtype=np.float64))
    d = np.nan_to_num(np.asarray(depth, dtype=np.float64), nan=DEPTH_BACKGROUND, posinf=DEPTH_BACKGROUND)
    hit = d < DEPTH_BACKGROUND
    green = (alb[..., 1] >= LAWN_GREEN_RATIO * np.maximum(alb[..., 0], alb[..., 2])) & \
        (luminance(alb) >= LAWN_MIN_ALBEDO)
    # looks round L1: a lawn bank counts (by material), on the terrain objects only (``terrain_indices``, the reserved terrain
    # index: not a tree crown or a hedge top, which keep index 0)
    up = n[..., 2] > GROUND_NZ_MIN
    if terrain_indices is None:
        terrain_indices = (_terrain_index(),)
    if index is not None and terrain_indices:
        on_terrain = np.isin(np.rint(np.nan_to_num(np.asarray(index, dtype=np.float64))).astype(np.int64),
                             sorted(int(v) for v in terrain_indices))
        up = up | ((n[..., 2] > GROUND_BANK_NZ_MIN) & on_terrain)
    out = hit & green & up
    if index is not None and haze_indices:
        idx = np.rint(np.nan_to_num(np.asarray(index, dtype=np.float64))).astype(np.int64)
        shell = hit & np.isin(idx, sorted(int(v) for v in haze_indices))
        if shell.any():
            out &= d < float(d[shell].min())
    return out


def lawn_record(image, mask) -> dict | None:
    """``{"px_share", "saturation", "median"}`` of the lawn pixels of a written exterior view (fix round after P4b;
    ``masked_saturation`` / ``masked_median`` of the display image), None without lawn in view."""
    import numpy as np

    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return None
    return {"px_share": round(float(m.mean()), 4), "saturation": round(masked_saturation(image, m), 4),
            "median": round(masked_median(image, m), 4)}


def display_rb(rgb, mask) -> float | None:
    """Display R/B of the mean colour of the ``mask`` pixels of ``rgb`` (fix round after P4b; the measure of the GPU
    wall checks), None for an empty mask."""
    import numpy as np

    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return None
    mean = np.asarray(rgb)[m][:, :3].astype(np.float64).mean(axis=0)
    return round(float(mean[0] / max(float(mean[2]), 1e-6)), 3)


INTERIOR_GLAZING_WALL_MIN = 0.01   # wall pixels below this share of the frame: no wall R/B (the GPU wall checks' rule)


def interior_glazing_record(image, pane, walls, window_ids=(), pull: dict | None = None) -> dict | None:
    """The ``interior_glazing`` record of a view (pure; fix round after P4b): the panes of the interior windows in
    view (``pane``: their glass pixels, left out of the window pull) against the camera room's walls (``walls``:
    ``views.regions`` walls), display R/B of each (``display_rb``) and their difference, for the GPU check of two
    white points in one frame (P4b: a 2700 K hall seen at R/B 1.8-2.15 from daylight rooms whose walls read
    1.26-1.29). None when no interior pane is in view. Pass before P5 (17 Oct 2026): ``clip`` is the panes' clip share
    of ``image`` as written (``clip_share``) and ``pull`` the interior pull's record (``RenderRun.interior_pull``,
    ``choose_interior_pull``: only clipped interior panes are pulled), so clipped interior panes are measured and
    pinned (P4b real03's giris_holu_1 / 2 / 3_1 look through a daylit room to the sunlit outside: 8-13 % clipped)."""
    import numpy as np

    p = np.asarray(pane, dtype=bool)
    if not p.any():
        return None
    w = None if walls is None else np.asarray(walls, dtype=bool)
    pane_rb = display_rb(image, p)
    wall_rb = display_rb(image, w) if w is not None and w.sum() >= INTERIOR_GLAZING_WALL_MIN * w.size else None
    pulled = bool(pull and pull.get("k"))
    return {"windows": sorted(str(i) for i in window_ids), "pane_px": int(np.count_nonzero(p)), "pane_rb": pane_rb,
            "wall_rb": wall_rb,
            "delta_rb": None if pane_rb is None or wall_rb is None else round(pane_rb - wall_rb, 3),
            "clip": clip_share(image, p), "pull": pull,
            "rule": "interior glazing (a window between two indoor rooms): pulled only to remove clipped panes, else "
                    "the neighbouring room at the view's exposure" + (f" (pulled k {pull['k']})" if pulled else "")}


def feather_weights(mask, px: int = PULL_FEATHER_PX):
    """float H x W in 0..1: 0 outside ``mask``; inside, k / px for a pixel at
    chessboard distance k (< px) from the nearest pixel outside it, else 1
    (``views.erode``; the image border does not count as outside). The pull
    is blended with these weights, so nothing outside the mask changes."""
    import numpy as np

    from wenart import views

    m = np.asarray(mask, dtype=bool)
    weights = np.zeros(m.shape, dtype=np.float64)
    level = m.copy()
    for _ in range(max(1, int(px))):
        weights += level
        level = views.erode(level, 1)
    return weights / float(max(1, int(px)))


def display_luminance(rgb):
    """Rec.709 luminance of display RGB (uint8 scaled by 255, or 0..1 floats)."""
    import numpy as np

    a = np.asarray(rgb)
    a = a.astype(np.float64) / 255.0 if a.dtype == np.uint8 else a.astype(np.float64)
    return luminance(a[..., :3])


def clip_share(rgb, mask, level: float = WINDOW_CLIP_LEVEL) -> float | None:
    """Share of ``mask`` pixels whose display channels are all >= ``level``; None for an empty mask."""
    import numpy as np

    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return None
    a = np.asarray(rgb)[m][:, :3]                       # the masked pixels only (fast on a 1080p view)
    a = a.astype(np.float64) / 255.0 if a.dtype == np.uint8 else a.astype(np.float64)
    clipped = (a >= level).all(axis=-1)
    return round(float(clipped.sum()) / float(m.sum()), 4)


def masked_median(rgb, mask) -> float:
    """Median display luminance of the ``mask`` pixels of ``rgb``."""
    import numpy as np

    return float(np.median(display_luminance(np.asarray(rgb)[np.asarray(mask, dtype=bool)])))


def masked_percentile(rgb, mask, q: float) -> float:
    """The ``q``-th percentile (0-100) of the display luminance of the ``mask`` pixels of ``rgb``."""
    import numpy as np

    return float(np.percentile(display_luminance(np.asarray(rgb)[np.asarray(mask, dtype=bool)]), float(q)))


def masked_saturation(rgb, mask) -> float:
    """Median HSV saturation ``(max - min) / max`` of the ``mask`` pixels of display ``rgb`` (0 for black pixels);
    the sky check of the sky pull (fix round after P3)."""
    import numpy as np

    a = np.asarray(rgb)[np.asarray(mask, dtype=bool)][:, :3]
    a = a.astype(np.float64) / 255.0 if a.dtype == np.uint8 else a.astype(np.float64)
    hi, lo = a.max(axis=-1), a.min(axis=-1)
    sat = np.where(hi > 0, (hi - lo) / np.where(hi > 0, hi, 1.0), 0.0)
    return float(np.median(sat))


def pull_reaches_target(candidate: dict, p90_max: float = PULL_P90_MAX,
                        median_target: float = PULL_MEDIAN_TARGET) -> bool:
    """The pane target of a pull (pure; fix round after P3): the pane highlights under the AgX shoulder
    (``p90 <= p90_max``) or the pane median down to ``median_target``. A candidate without ``p90`` (a record of the
    Milestone 6-13.1 rule) meets the target by its clip alone."""
    if candidate.get("p90") is None:
        return True
    return candidate["p90"] <= p90_max or candidate["median"] <= median_target


def pull_qualifies(candidate: dict, wall_median: float | None, max_clip: float = PULL_MAX_CLIP) -> bool:
    """A pull of ``candidate["k"]`` stops is enough: pane clip <= ``max_clip``, the pane target reached
    (``pull_reaches_target``; fix round after P3: the clip rule alone stopped P3's pulls at pane medians of
    0.86-0.97) and the pane median above the wall median (no wall: the clip and target rules alone)."""
    return candidate["clip"] <= max_clip and pull_reaches_target(candidate) and \
        (wall_median is None or candidate["median"] > wall_median)


def pull_near_walls(candidate: dict, wall_median: float | None, ratio: float = PULL_WALL_RATIO_MIN) -> bool:
    """The panes of ``candidate`` are at least ``ratio`` of the wall median (pure; fix round after P4b): "slightly
    darker than the walls" is accepted for an unclipped pull. False without walls (the clip rule alone applies)."""
    return wall_median is not None and candidate["median"] >= float(ratio) * float(wall_median)


def pull_needed(clip_before: float | None, pane_median: float | None = None, pane_p90: float | None = None,
                max_clip: float = PULL_MAX_CLIP) -> bool:
    """Whether the panes as rendered need a pull (pure; pass before P5, 17 Oct 2026): they clip (``clip_before`` over
    ``max_clip``) or miss the pane target (``pull_reaches_target`` of the as-rendered ``pane_median`` and
    ``pane_p90``; a p90 of None meets it, as for a candidate). True when ``clip_before`` is not given (a caller of the
    rules before this pass), False for unclipped panes without a median (nothing says they miss the target).
    Why: ``choose_pull``'s second rule took panes that were unclipped and on target a stop under their walls (P4a
    real02 cam_r_L1_teras_2_2: 0.4787 against walls of 0.37, p90 0.65, to 0.3348 at k 1; P4b real03 yasama_3 and
    yasama_4_1 the same way)."""
    if clip_before is None or clip_before > max_clip:
        return True
    if pane_median is None:
        return False
    return not pull_reaches_target({"median": pane_median, "p90": pane_p90})


def pull_search_done(candidate: dict, wall_median: float | None, max_clip: float = PULL_MAX_CLIP,
                     ratio: float = PULL_WALL_RATIO_MIN) -> bool:
    """Whether ``RenderRun.window_pull`` can stop trying deeper k after ``candidate`` (pure; fix round after P4b): it
    qualifies (``pull_qualifies``), or it is unclipped with the pane target and near the walls (``choose_pull``'s
    second rule, the smallest such k), or its panes are under ``ratio`` of the walls (a deeper k is darker still and
    never chosen). Pass before P5 (17 Oct 2026): the stop at a second-rule k holds also when the panes as rendered
    need no pull (``pull_needed`` False, the second rule off): such a k is not brighter than the walls (else it would
    qualify), so no deeper k can be chosen either (rules 1, 3 and 5 want panes brighter than the walls, rule 4 clipped
    panes as rendered)."""
    if pull_qualifies(candidate, wall_median, max_clip):
        return True
    if wall_median is None:
        return False
    if candidate["clip"] <= max_clip and pull_reaches_target(candidate) and pull_near_walls(candidate, wall_median,
                                                                                            ratio):
        return True
    return candidate["median"] < float(ratio) * float(wall_median)


def choose_pull(candidates: list[dict], wall_median: float | None,
                max_clip: float = PULL_MAX_CLIP, clip_before: float | None = None,
                pane_median: float | None = None, pane_p90: float | None = None) -> tuple[int, str]:
    """``(k, rule)`` from ``[{"k", "clip", "median", "p90"}]`` (the EV - k saves,
    ``clip``, ``median`` and ``p90`` over the pane mask), in this order:

    1. the smallest k that ``pull_qualifies`` (clip <= 1 %, the pane target, panes brighter than the walls);
    2. fix round after P4b (17 Oct 2026): the smallest unclipped k with the pane target whose panes are at least
       ``PULL_WALL_RATIO_MIN`` of the wall median ("panes slightly darker than the walls"; P4b's real03 bright greige
       walls left 10 views with clipped panes, yasama_8_3 13.9 % at k 1 although k 2 was clip-free at 96 % of the
       walls). Pass before P5 (17 Oct 2026): only when the panes as rendered need a pull (``pull_needed`` of
       ``clip_before``, ``pane_median`` and ``pane_p90``: clipped or off the pane target); panes that are unclipped and
       on target as rendered are not taken under their walls (P4a real02 cam_r_L1_teras_2_2 and P4b real03 yasama_3 /
       yasama_4_1 went to k 1 at 0.69-0.84 of their walls although k 0 was fine);
    3. the unclipped k that keeps the panes brighter than the walls, the lowest p90 first (the deepest);
    4. fix round after P4b: the smallest unclipped k near the walls without the pane target, only when the panes as
       rendered are clipped (``clip_before`` over ``max_clip``, or not given): it removes clipping, nothing else;
    5. the k with the lowest clip, then the lowest p90, that keeps the panes brighter than the walls (the rule before
       P4b); with no wall (``wall_median`` None) the lowest clip and p90;
    6. ``(0, ...)`` = no pull (nothing kept the panes near the walls, or nothing was tried)."""
    cands = sorted(candidates, key=lambda c: c["k"])
    for c in cands:
        if pull_qualifies(c, wall_median, max_clip):
            return int(c["k"]), ("smallest k with pane clip <= 1 %, the pane target and panes brighter than the walls"
                                 if wall_median is not None else
                                 "smallest k with pane clip <= 1 % and the pane target (no wall in view)")
    ratio_text = f"{PULL_WALL_RATIO_MIN:g} x the wall median"
    needed = pull_needed(clip_before, pane_median, pane_p90, max_clip)
    for c in cands if needed else ():
        if c["clip"] <= max_clip and pull_reaches_target(c) and pull_near_walls(c, wall_median):
            return int(c["k"]), (f"smallest k with pane clip <= 1 % and the pane target; panes slightly darker than "
                                 f"the walls (median >= {ratio_text})")
    bright = [c for c in cands if wall_median is None or c["median"] > wall_median]
    unclipped = [c for c in bright if c["clip"] <= max_clip]
    if unclipped and wall_median is not None:
        best = min(unclipped, key=lambda c: (c["p90"] if c.get("p90") is not None else 0.0, c["k"]))
        return int(best["k"]), ("unclipped panes brighter than the walls, the lowest highlights (no k reached the "
                                "target)")
    clipped = clip_before is None or clip_before > max_clip
    for c in cands if clipped else ():
        if c["clip"] <= max_clip and pull_near_walls(c, wall_median):
            return int(c["k"]), (f"smallest k with pane clip <= 1 %; panes slightly darker than the walls (median >= "
                                 f"{ratio_text}; no k reached the target)")
    if bright:
        best = min(bright, key=lambda c: (c["clip"], c["p90"] if c.get("p90") is not None else 0.0, c["k"]))
        return int(best["k"]), ("lowest pane clip and highlights that keep the panes brighter than the walls"
                                if wall_median is not None else "lowest pane clip and highlights (no wall in view)")
    return 0, "no k keeps the panes brighter than the walls: no pull"


def interior_pull_search_done(candidate: dict, wall_median: float | None, max_clip: float = PULL_MAX_CLIP,
                              ratio: float = PULL_WALL_RATIO_MIN) -> bool:
    """Whether ``RenderRun.interior_pull`` can stop trying deeper k after ``candidate`` (pure; pass before P5,
    17 Oct 2026): its interior panes are unclipped (``choose_interior_pull`` takes the smallest such k), or they are
    under ``ratio`` of the wall median (a deeper k is darker still and never chosen)."""
    if candidate["clip"] is not None and candidate["clip"] <= max_clip:
        return True
    return wall_median is not None and candidate["median"] < float(ratio) * float(wall_median)


def choose_interior_pull(candidates: list[dict], wall_median: float | None, clip_before: float | None,
                         max_clip: float = PULL_MAX_CLIP, ratio: float = PULL_WALL_RATIO_MIN) -> tuple[int, str]:
    """``(k, rule)`` of the pull of the interior glazing's panes (pure; pass before P5, 17 Oct 2026) from
    ``[{"k", "clip", "median"}]`` (the EV - k saves over the interior pane mask). It removes clipping, nothing else:

    1. panes unclipped as rendered (``clip_before`` at most ``max_clip``, or not measured): no pull (the verifier's
       point of the fix round after P4b: the neighbouring room stays at the view's exposure, not a stop darker and
       more saturated);
    2. the smallest k whose interior panes are unclipped and at least ``ratio`` of the wall median (any k without a
       wall in view);
    3. with walls: the k with the lowest clip, at least ``ratio`` of the walls, when it is under ``clip_before``
       (P4b's giris_holu_3_1: 13.2 % to 3.9 % at k 1, k 2 clip-free at 0.70 of the walls);
    4. else no pull (a lamp seen through the glass that clips at any k must not take the neighbouring room many stops
       down: P4b's yangin_merdiveni_2, 1.4 % clipped panes whose k 1 median was 0.02 against walls of 0.48).

    Why: the fix round after P4b left the interior glazing out of the window pull, so a hall that looks through a
    daylit room to the sunlit outside went back to clipped panes (P4b real03 giris_holu_1 12.7 %, giris_holu_2 8.4 %,
    giris_holu_3_1 13.2 %, the interior panes of ebeveyn_odasi_5_3 / 6_2 at 0.34-0.37) with nothing recording it."""
    if clip_before is None or clip_before <= max_clip:
        return 0, "interior panes unclipped as rendered: no pull (the neighbouring room at the view's exposure)"
    cands = sorted(candidates, key=lambda c: c["k"])
    near = [c for c in cands if wall_median is None or c["median"] >= float(ratio) * float(wall_median)]
    ratio_text = f"{float(ratio):g} x the wall median"
    for c in near:
        if c["clip"] is not None and c["clip"] <= max_clip:
            return int(c["k"]), (f"smallest k with interior pane clip <= 1 % (panes >= {ratio_text}): removes the "
                                 f"clipping only" if wall_median is not None else
                                 "smallest k with interior pane clip <= 1 % (no wall in view): removes the clipping "
                                 "only")
    measured = [c for c in near if c["clip"] is not None]
    if wall_median is not None and measured:
        best = min(measured, key=lambda c: (c["clip"], c["k"]))
        if best["clip"] < clip_before:
            return int(best["k"]), (f"lowest interior pane clip with the panes >= {ratio_text} (no k reached 1 %)")
    return 0, (f"no k lowers the interior pane clip with the panes >= {ratio_text}: no pull"
               if wall_median is not None else "no k unclips the interior panes (no wall in view): no pull")


def haze_sky(depth, index, normal, haze_indices):
    """bool H x W: the depth hits on the haze volume's shell with nothing behind it (fix round part 3, 17 Oct 2026):
    a surface hit whose object index is one of ``haze_indices`` (``site.HAZE_PASS_INDEX``) and whose Normal pass is
    zero. Cycles writes the depth and the index at sample 0 only, and the shell on a random half of the rays that
    cross it, with no normal (bpy 5.2.2); a surface behind the shell (the far ground, the backdrop, a far tree) adds
    its normal in the samples that pass the shell, so a hit with the haze index and a normal is not sky. All False
    without ``haze_indices`` or without the index or normal pass."""
    import numpy as np

    d = np.asarray(depth, dtype=np.float64)
    if index is None or normal is None or not haze_indices:
        return np.zeros(d.shape, dtype=bool)
    with np.errstate(invalid="ignore"):
        hit = np.isfinite(d) & (d < DEPTH_BACKGROUND)
    idx = np.rint(np.nan_to_num(np.asarray(index, dtype=np.float64))).astype(np.int64)
    n = np.nan_to_num(np.asarray(normal, dtype=np.float64))
    no_normal = ~(np.abs(n) > HAZE_NORMAL_EPS).any(axis=-1)
    return hit & np.isin(idx, sorted(int(v) for v in haze_indices)) & no_normal


def sky_mask(depth, index=None, normal=None, haze_indices=()):
    """bool H x W: the world-background pixels (no surface hit in the Cycles depth pass: not finite or at
    ``DEPTH_BACKGROUND``), the sky of a view under the exterior world (fix round after P3). Fix round part 3
    (17 Oct 2026): with the index and normal passes and the haze objects' ``haze_indices``, the hits on the haze shell
    with nothing behind it (``haze_sky``) are sky too; the depth alone marked a random half of the sky."""
    import numpy as np

    d = np.asarray(depth, dtype=np.float64)
    with np.errstate(invalid="ignore"):
        background = ~(np.isfinite(d) & (d < DEPTH_BACKGROUND))
    return background | haze_sky(d, index, normal, haze_indices)


def sun_offset_deg(view_dir, travel) -> float | None:
    """Degrees (0..180) between a camera's view azimuth and the sun's azimuth (pure; fix round after P4a): ``view_dir``
    the camera's forward axis in the world, ``travel`` the sun lamp's light direction (``sun_travel``; the sun lies
    at ``-travel``), both projected on the ground plane. None without one of them or for a vertical one. P4a's ext_1
    and ext_5 look 6 degrees off the sun (azimuth 45 degrees): their skies stay white at any EV (circumsolar and hazy
    horizon sky), so the record names them (``SKY_INTO_SUN_DEG``) for the report instead of a pin."""
    if view_dir is None or travel is None:
        return None
    vx, vy = float(view_dir[0]), float(view_dir[1])
    sx, sy = -float(travel[0]), -float(travel[1])
    if math.hypot(vx, vy) < 1e-9 or math.hypot(sx, sy) < 1e-9:
        return None
    diff = abs(math.degrees(math.atan2(vy, vx) - math.atan2(sy, sx))) % 360.0
    return round(min(diff, 360.0 - diff), 2)


def local_max(values, radius: int):
    """float H x W: the maximum of ``values`` over the (2r+1) x (2r+1) square round each pixel (numpy, separable;
    outside the image counts as 0)."""
    import numpy as np

    a = np.asarray(values, dtype=np.float64)
    r = max(0, int(radius))
    if r == 0:
        return a.copy()
    h, w = a.shape
    pad = np.pad(a, r, constant_values=0.0)
    rows = np.zeros((h + 2 * r, w))
    for s in range(2 * r + 1):
        np.maximum(rows, pad[:, s:s + w], out=rows)
    out = np.zeros((h, w))
    for s in range(2 * r + 1):
        np.maximum(out, rows[s:s + h, :], out=out)
    return out


def sky_pull_weights(mask, normal=None, ring_px: int = SKY_RING_PX, ref_px: int = SKY_REF_PX, depth=None, index=None,
                     haze_indices=()):
    """``(weights, ring)`` of the sky pull (numpy; fix round after P4a, 17 Oct 2026). What: float H x W blend weights
    and the bool ring, the pixels within ``ring_px`` (chessboard) outside ``mask``. Why: P4a's pull feathered inwards
    from a binary mask, so the anti-aliased edge pixels kept the unpulled sky and the first two sky pixels got 1/3 and
    2/3 of the pull: white rims of 2-4 px round the leaves, the roof ridge and the chimney of every pulled view. How:
    the weight is the pixel's sky coverage from the Normal pass (Cycles averages the normal over the samples; the
    background and the haze add none, ``haze_sky`` relies on it): on the mask ``1 - |N|``, in the ring ``1 - |N| /
    ref`` with ``ref`` the largest ``|N|`` of the pixels outside the mask within ``ref_px`` (the normal a fully covered
    pixel of that surface keeps: about 1 for a roof or a near tree, less for foliage whose leaf normals partly cancel
    and for the far ground and the backdrop behind the haze, whose samples that scatter in it add no normal either; the
    3 km backdrop behind 1200 m of haze keeps about a third). With ``depth``, ``index`` and the haze objects'
    ``haze_indices`` the reference is taken within three groups so a roof does not set the far ground's: the hits on
    the haze shell, the surfaces more than ``SKY_FAR_MARGIN_M`` beyond the nearest shell hit (seen through the haze),
    the rest. So a pure sky pixel gets the full pull, an edge pixel its sky share and a covered pixel none; 0
    everywhere else. Without a Normal pass the mask gets weight 1 and the ring is empty.

    Fix round after P5 (22 Oct 2026). What: a shell hit outside the mask whose nearer surface group (chessboard
    distance up to ``ref_px``) is the near surfaces and not the far ones takes the near surfaces' reference
    (``shell_edge_pixels``). Why: P5 real04's sky-pulled ext_1 (k 3) and teras_2_1 (k 4) had a dotted white line
    along every roof, gutter and pergola edge (isolated bright pixels 1.74 and 1.48 per 1000 against 0.35 / 0.12 in
    M12). An edge pixel whose sample 0 crossed the haze shell while its other samples hit the roof is a shell hit with
    a normal (not sky, not the roof's group); its reference was the largest ``|N|`` of the other such edge pixels,
    about its own, so it got weight 0 and kept its unpulled sky. Whether sample 0 hits the shell is random, so every
    second edge pixel stayed white. Measured on the bpy 5.2.2 shim renders of P4a's real02 (480 x 270, 64 spp):
    dots on the sky's edge (``sky_edge_dots``) teras_1 17 -> 0, teras_2_1 11 -> 0, teras_2_2 11 -> 0, ext_2 52 -> 0,
    ext_1 85 -> 9 (its trees); real04's P3 pre-flight scene at P5's k: ext_1 63 -> 4, teras_2_1 26 -> 1; no edge
    pixel turned darker than the sky and the surface round it. Left: a soft light line along a dark edge against a
    bright sky (the blend is in display values, so an edge pixel weighted by its sky coverage keeps more light than
    its share: AgX compresses the bright sky part); blending by the light's share instead was tried on the same
    renders and drew dark outlines and black squares in the trees, so it is not used. How: the shell pixels keep
    their own group (the far ground and the backdrop seen where sample 0 hit the shell, about a third of the normal)
    unless a near surface is strictly nearer than any far one."""
    import numpy as np

    from wenart import views

    m = np.asarray(mask, dtype=bool)
    ring = ~m & ~views.erode(~m, max(1, int(ring_px)))
    if normal is None:
        return m.astype(np.float64), np.zeros(m.shape, dtype=bool)
    n = np.nan_to_num(np.asarray(normal, dtype=np.float64))
    mag = np.sqrt((n[..., :3] ** 2).sum(axis=-1))
    groups = [~m]
    if depth is not None and index is not None and haze_indices:
        d = np.asarray(depth, dtype=np.float64)
        idx = np.rint(np.nan_to_num(np.asarray(index, dtype=np.float64))).astype(np.int64)
        with np.errstate(invalid="ignore"):
            hit = np.isfinite(d) & (d < DEPTH_BACKGROUND)
        shell = hit & np.isin(idx, sorted(int(v) for v in haze_indices))
        far = np.zeros(m.shape, dtype=bool)
        if shell.any():
            far = hit & ~shell & (d >= float(d[shell].min()) + SKY_FAR_MARGIN_M)
        near = ~m & ~shell & ~far
        # fix round after P5: the shell hits at a near surface's edge take that surface's reference
        edge = shell_edge_pixels(~m & shell & ring, near, far, ref_px)
        groups = [~m & shell & ~edge, ~m & far, near | edge]
    ref = np.full(m.shape, SKY_REF_MIN)
    for g in groups:
        sel = ring & g
        if sel.any():
            ref[sel] = np.maximum(local_max(np.where(g, mag, 0.0), ref_px)[sel], SKY_REF_MIN)
    weights = np.where(m, np.clip(1.0 - mag, 0.0, 1.0), np.where(ring, np.clip(1.0 - mag / ref, 0.0, 1.0), 0.0))
    return weights, ring


def shell_edge_pixels(candidates, near, far, max_px: int = SKY_REF_PX):
    """bool H x W: the ``candidates`` (shell hits with a normal in the sky ring) whose nearest surface pixel, by
    chessboard distance up to ``max_px``, is a ``near`` one and no ``far`` one is as near (numpy; fix round after P5,
    22 Oct 2026; ``sky_pull_weights``). A candidate with a near and a far surface at the same distance, or none within
    ``max_px``, stays in the shell group."""
    import numpy as np

    c = np.asarray(candidates, dtype=bool)
    out = np.zeros(c.shape, dtype=bool)
    if not c.any():
        return out
    near_f = np.asarray(near, dtype=bool).astype(np.float64)
    far_f = np.asarray(far, dtype=bool).astype(np.float64)
    open_ = c.copy()
    for dist in range(1, max(1, int(max_px)) + 1):
        at_near = local_max(near_f, dist) > 0.0
        at_far = local_max(far_f, dist) > 0.0
        out |= open_ & at_near & ~at_far
        open_ &= ~(at_near | at_far)
        if not open_.any():
            break
    return out


def sky_edge_dots(image, mask, weights, ring, margin: float = SKY_EDGE_DOT_MARGIN,
                  near_px: int = SKY_EDGE_NEAR_PX) -> tuple[int, int]:
    """``(dots, edge)`` pixel counts of a blended sky (numpy; fix round after P5, 22 Oct 2026). What: ``edge`` = the
    pixels of the mask or the ring that got less than the full pull (weight under 0.99) with both a fully pulled sky
    pixel (mask, weight at least 0.99) and a surface the pull left alone (outside the mask and the ring) within
    ``near_px``; ``dots`` = those whose display luminance in ``image`` is more than ``margin`` over the brightest of
    both and over every other edge pixel of their 3 x 3 neighbourhood. Why: the P5 look finding "dotted bright halos
    on sky edges": a fringe pixel brighter than the sky and the roof on either side of it and than the edge pixels
    next to it is a dot (a thin sunlit coping or the soft light line of an anti-aliased dark edge stays connected and
    is not counted). Measured on the bpy 5.2.2 shim renders (480 x 270, 64 spp; P4a's real02 at its k, real04's P3
    pre-flight scene at P5's k): 0.9-3.3 % of the edge pixels with the m13.3 weights, 0-0.35 % now. The sky pull
    records both for the GPU check. Without a mask both are 0."""
    import numpy as np

    m = np.asarray(mask, dtype=bool)
    r = np.asarray(ring, dtype=bool)
    if not m.any():
        return 0, 0
    lum = display_luminance(image)
    w = np.asarray(weights, dtype=np.float64)
    sky = m & (w >= 0.99)
    surface = ~m & ~r
    # +1 so a black pixel still counts as a neighbour (local_max pads with 0)
    sky_max = local_max(np.where(sky, lum + 1.0, 0.0), near_px)
    surface_max = local_max(np.where(surface, lum + 1.0, 0.0), near_px)
    partial = (m | r) & (w < 0.99)
    edge = partial & (sky_max > 0.0) & (surface_max > 0.0)
    bright = edge & (lum + 1.0 > np.maximum(sky_max, surface_max) + float(margin))
    h, wd = lum.shape
    pad = np.pad(np.where(partial, lum, -9.0), 1, constant_values=-9.0)
    neighbours = np.full(lum.shape, -9.0)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                np.maximum(neighbours, pad[1 + dy:1 + dy + h, 1 + dx:1 + dx + wd], out=neighbours)
    dots = bright & (lum > neighbours + float(margin))
    return int(np.count_nonzero(dots)), int(np.count_nonzero(edge))


def full_weight_share(mask, weights) -> float | None:
    """Share of the ``mask`` pixels whose feather weight (``feather_weights``) is 1 (fix round part 3): a coherent sky
    is mostly at full weight, a speckled mask (every pixel within the feather of a hole) has none. None for an empty
    mask."""
    import numpy as np

    m = np.asarray(mask, dtype=bool)
    if not m.any():
        return None
    return round(float(np.count_nonzero(np.asarray(weights)[m] >= 1.0)) / float(np.count_nonzero(m)), 4)


def sky_pull_saturated(candidate: dict, sat_min: float = SKY_PULL_SAT_MIN) -> bool:
    """The sky's median saturation reaches the floor ``sat_min`` (pure; fix round after P4a)."""
    return candidate["saturation"] >= sat_min


def sky_pull_qualifies(candidate: dict, median_max: float = SKY_PULL_MEDIAN_MAX,
                       sat_min: float = SKY_PULL_SAT_MIN, median_target: float = SKY_PULL_MEDIAN_TARGET,
                       sat_near: float = SKY_PULL_SAT_NEAR) -> bool:
    """A sky reads as sky (pure): median display luminance at most ``median_max`` (under the AgX shoulder) and median
    saturation at least ``sat_min``. Fix round after P4a (17 Oct 2026): or, at a mid-tone median (at most
    ``median_target``), a saturation of at least ``sat_near``: a hazy sky that reaches the floor only far down
    stops there (P4a's teras_1 went to k 4, median 0.43: a flat dark slate sky)."""
    if candidate["median"] > median_max:
        return False
    return sky_pull_saturated(candidate, sat_min) or (candidate["median"] <= median_target
                                                       and candidate["saturation"] >= sat_near)


def sky_pull_floor(candidate: dict) -> float:
    """The saturation a pull of ``candidate`` was chosen against (pure; fix round after P4a): ``SKY_PULL_SAT_MIN``
    when it reaches it, else ``SKY_PULL_SAT_NEAR`` (the mid-tone rule of ``sky_pull_qualifies``)."""
    return SKY_PULL_SAT_MIN if sky_pull_saturated(candidate) else SKY_PULL_SAT_NEAR


def sky_pull_candidate_ok(candidate: dict, median_min: float = SKY_PULL_MEDIAN_MIN) -> bool:
    """A pulled save (k >= 1) the sky pull may take (pure; fix round after P6a, 22 Oct 2026). What: its median is at
    least ``median_min`` and it reads as sky (``sky_pull_qualifies``, either rule). Why: a hazy sky beside the sun
    gains saturation only when crushed: P6a's ext_5 qualified at k 6 with the median at 0.109 (a near-black band
    over the aerial view). How: only the EV - k saves are held to the floor; the sky as rendered keeps
    ``sky_pull_qualifies`` (a dark but blue sky as rendered, blue hour or night, needs no pull)."""
    return candidate["median"] >= median_min and sky_pull_qualifies(candidate)


def choose_sky_pull(before: dict, candidates: list[dict]) -> tuple[int, str]:
    """``(k, rule)`` of the sky pull (pure; fix round after P3): ``before`` = ``{"median", "saturation"}`` of the
    sky as rendered, ``candidates`` = ``[{"k", "median", "saturation"}]`` of the EV - k saves. 0 when the sky already
    qualifies (``sky_pull_qualifies``); else the smallest qualifying k; else 0 (no k gives a blue sky under the
    shoulder: a near-white sky beside the sun stays as rendered rather than turning grey). Fix round after P6a (22 Oct
    2026): a candidate qualifies only with its median at least ``SKY_PULL_MEDIAN_MIN`` (``sky_pull_candidate_ok``):
    P6a's ext_5 (k 6, median 0.109) stays as rendered."""
    if sky_pull_qualifies(before):
        return 0, "the sky is under the shoulder and saturated as rendered: no pull"
    for c in sorted(candidates, key=lambda c: c["k"]):
        if sky_pull_candidate_ok(c):
            if sky_pull_saturated(c):
                return int(c["k"]), (f"smallest k with the sky median <= {SKY_PULL_MEDIAN_MAX:g} and saturation >= "
                                     f"{SKY_PULL_SAT_MIN:g}")
            return int(c["k"]), (f"smallest k with the sky median <= {SKY_PULL_MEDIAN_TARGET:g} (mid-tone) and "
                                 f"saturation >= {SKY_PULL_SAT_NEAR:g}")
    return 0, (f"no k brings the sky under the shoulder with saturation above the median floor "
               f"{SKY_PULL_MEDIAN_MIN:g}: no pull")


def blend_pull(main, pulled, weights):
    """uint8 H x W x 3: ``main * (1 - w) + pulled * w`` rounded; exactly ``main`` where w = 0."""
    import numpy as np

    w = np.asarray(weights, dtype=np.float64)
    out = np.array(np.asarray(main)[..., :3], dtype=np.uint8, copy=True)
    sel = w > 0                                          # only the masked pixels are computed
    if sel.any():
        ws = w[sel][:, None]
        a = out[sel].astype(np.float64)
        b = np.asarray(pulled)[..., :3][sel].astype(np.float64)
        out[sel] = np.clip(np.rint(a * (1.0 - ws) + b * ws), 0, 255).astype(np.uint8)
    return out


# --------------------------------------------------------------------------
# Pass products (numpy; the encoders of wenart.views)
# --------------------------------------------------------------------------

def find_channel(channels: dict, *suffixes: str):
    for n, values in channels.items():
        if n.endswith(suffixes):
            return values
    return None


def find_rgb(channels: dict, *names: str):
    """H x W x 3 of the first pass in ``names`` that has R, G, B (or X, Y, Z) channels."""
    import numpy as np

    for name in names:
        for comps in (("R", "G", "B"), ("X", "Y", "Z")):
            parts = [find_channel(channels, f"{name}.{c}") for c in comps]
            if all(p is not None for p in parts):
                return np.stack(parts, axis=-1)
    return None


def pass_products(channels: dict, haze_indices=()) -> dict:
    """Statistics and helper maps from the EXR channels of one camera:
    ``depth`` stats ``{min, max, mean, coverage}`` (None without a depth
    pass), ``index_values``, ``index_stats`` (``{str(index): {pixels, box}}``)
    and the arrays ``index`` (uint16), ``depth_mm`` (uint16), ``normal``
    (uint8 RGB) and ``depth_legacy`` (uint16, per-view min..max, near = dark).
    Fix round part 3 (17 Oct 2026): the haze objects' ``haze_indices`` (``site.HAZE_PASS_INDEX``) are written as 0 in
    the index map and its statistics, as before the haze had an index (the haze is no object in view)."""
    import numpy as np

    from wenart import views

    out: dict = {"depth": None, "index_values": [], "index_stats": {}, "index": None, "depth_mm": None,
                 "normal": None, "depth_legacy": None}
    depth = find_channel(channels, "Depth.Z")
    # Blender 5.2 names the pass "Object Index.X"; older builds wrote "IndexOB.X".
    index = find_channel(channels, "Object Index.X", "IndexOB.X")
    normal = find_rgb(channels, "Normal")
    valid = None
    if depth is not None:
        valid = np.isfinite(depth) & (depth < DEPTH_BACKGROUND)
        if valid.any():
            d = depth[valid]
            out["depth"] = {"min": float(d.min()), "max": float(d.max()), "mean": float(d.mean()),
                            "coverage": float(valid.mean())}
            lo, hi = out["depth"]["min"], max(out["depth"]["max"], out["depth"]["min"] + 1e-6)
            legacy = np.full(depth.shape, 65535, dtype=np.uint16)
            legacy[valid] = np.clip((d - lo) / (hi - lo) * 65535.0, 0, 65535).astype(np.uint16)
            out["depth_legacy"] = legacy
        else:
            out["depth"] = {"min": 0.0, "max": 0.0, "mean": 0.0, "coverage": 0.0}
        out["depth_mm"] = views.encode_depth_mm(depth)
    if index is not None:
        idx16 = views.encode_index(index)
        hidden = sorted({int(v) for v in haze_indices} | {_terrain_index()})
        if hidden:                                     # the reserved indices are no object in view (looks round L1: terrain too)
            idx16[np.isin(idx16, hidden)] = 0
        out["index"] = idx16
        stats = views.compute_index_stats(idx16)
        out["index_values"] = sorted(stats)
        out["index_stats"] = {str(k): v for k, v in sorted(stats.items())}
    if normal is not None:
        out["normal"] = views.encode_normal(normal, valid)
    return out


# --------------------------------------------------------------------------
# Plug geometry (pure)
# --------------------------------------------------------------------------

def plug_box(wall: dict, points, extra: float = PLUG_EXTRA_M) -> tuple[list, list, dict]:
    """Box that closes the hole of a hidden door/window in ``wall``.

    ``wall`` is the scene-manifest wall entry (``start``, ``end``,
    ``thickness``); ``points`` are the world vertices of the hidden opening
    objects (frame, leaf, glass). The box spans the points along the wall
    axis and in height, and the wall thickness + 2 x ``extra`` across,
    centred on the wall centre line (the hole was cut there). Returns
    ``(verts, faces, info)`` with outward normals (``geom2d.box``)."""
    from wenart.blender import geom2d

    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1e-9:
        raise ValueError(f"wall {wall.get('wenart_id')} has no length")
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in points]
    if not pts:
        raise ValueError("no vertices to plug")
    along = [(x - x0) * ux + (y - y0) * uy for x, y, _ in pts]
    zs = [z for _, _, z in pts]
    a0, a1, z0, z1 = min(along), max(along), min(zs), max(zs)
    am = (a0 + a1) / 2.0
    cx, cy = x0 + ux * am, y0 + uy * am
    thickness = float(wall["thickness"]) + 2.0 * extra
    angle = math.degrees(math.atan2(uy, ux))
    verts, faces = geom2d.box((cx, cy, (z0 + z1) / 2.0), (a1 - a0, thickness, z1 - z0), angle)
    info = {"along_m": [round(a0, 4), round(a1, 4)], "z_m": [round(z0, 4), round(z1, 4)],
            "thickness_m": round(thickness, 4), "center": [round(cx, 4), round(cy, 4), round((z0 + z1) / 2.0, 4)]}
    return verts, faces, info


PLUG_PROBE_M = 0.05               # probe points this far beyond the plug's edges, on the wall face


def _face_side(normal, left) -> str:
    """``left`` / ``right`` of the wall axis for a face across the wall, else ``ends`` (top,
    bottom, jamb and end faces; the limits of shell._assign_wall_face_materials)."""
    n = [float(c) for c in normal]
    size = math.sqrt(sum(c * c for c in n)) or 1.0
    across = (n[0] * left[0] + n[1] * left[1]) / size
    if abs(n[2] / size) > 0.5 or abs(across) < 0.5:
        return "ends"
    return "left" if across > 0 else "right"


def plug_face_sides(wall: dict, verts, faces) -> list[str]:
    """``left`` / ``right`` / ``ends`` per plug face (left of the wall's start -> end axis)."""
    from wenart import geometry as G
    from wenart.blender import geom2d

    left = G.unit_normal_left(wall["start"][:2], wall["end"][:2])
    return [_face_side(geom2d.face_normal(verts, f), left) for f in faces]


def plug_face_slots(wall: dict, verts, faces, wall_faces) -> list[int]:
    """Material slot per plug face, copied from the wall faces around the hole.

    The plug carries the wall's slot list (``[wall, exterior, wet]``,
    shell.py); it must read as the wall around it. ``wall_faces`` are the
    wall mesh's faces in world space as ``(normal, vertices, material_index)``:
    their slots are the build's classification (``shell._assign_wall_face_materials``:
    room-side faces of a bathroom / wc / kitchen use the wet slot, outer faces of
    an exterior wall the exterior slot). Top, bottom and end faces of the plug
    take slot 0, as the wall's top, bottom and jamb faces do. A face across the
    wall takes the slot of the wall face on the same side that holds a point
    ``PLUG_PROBE_M`` beyond the plug's edge (above, below, before, after along
    the wall; the most frequent slot, ties to the first); without such a face
    the slot of the nearest face of that side, else 0."""
    from collections import Counter

    from wenart import geometry as G

    (x0, y0), (x1, y1) = wall["start"][:2], wall["end"][:2]
    length = math.hypot(x1 - x0, y1 - y0)
    if length < 1e-9:
        raise ValueError(f"wall {wall.get('wenart_id')} has no length")
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    left = G.unit_normal_left((x0, y0), (x1, y1))

    def plane(p):                                      # (along the wall, height)
        return ((p[0] - x0) * ux + (p[1] - y0) * uy, p[2])

    def centre(poly):
        return (sum(a for a, _ in poly) / len(poly), sum(z for _, z in poly) / len(poly))

    by_side: dict[str, list] = {"left": [], "right": [], "ends": []}
    for normal, face_verts, slot in wall_faces:
        by_side[_face_side(normal, left)].append(([plane(v) for v in face_verts], int(slot)))

    slots = []
    for face, side in zip(faces, plug_face_sides(wall, verts, faces)):
        if side == "ends":
            slots.append(0)
            continue
        polys = by_side[side]
        pts = [plane(verts[i]) for i in face]
        a0, a1 = min(a for a, _ in pts), max(a for a, _ in pts)
        z0, z1 = min(z for _, z in pts), max(z for _, z in pts)
        am, zm, d = (a0 + a1) / 2.0, (z0 + z1) / 2.0, PLUG_PROBE_M
        probes = [(am, z1 + d), (am, z0 - d), (a0 - d, zm), (a1 + d, zm)]
        hits = [next((slot for poly, slot in polys if G.point_in_polygon(p, poly)), None) for p in probes]
        hits = [h for h in hits if h is not None]
        if hits:
            slots.append(Counter(hits).most_common(1)[0][0])
        elif polys:
            slots.append(min(polys, key=lambda ps: math.dist(centre(ps[0]), (am, zm)))[1])
        else:
            slots.append(0)
    return slots


# --------------------------------------------------------------------------
# Manifest bookkeeping (pure)
# --------------------------------------------------------------------------

def scene_fingerprint(blend_path: str) -> str | None:
    """sha256 of the scene file; None when the scene is unsaved (no file to fingerprint)."""
    if not blend_path or not Path(blend_path).is_file():
        return None
    digest = hashlib.sha256()
    with open(blend_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_previous(manifest_path: Path) -> dict[str, dict]:
    """Entries of the last render manifest keyed by camera; empty when absent or unreadable."""
    if not manifest_path.exists():
        return {}
    try:
        return {r["camera"]: r for r in json.loads(manifest_path.read_text(encoding="utf-8")).get("renders", [])}
    except (ValueError, KeyError, TypeError):
        return {}


def load_project_whitepoint(manifest_path: Path) -> dict | None:
    """The ``white_balance_project`` record of the last render manifest (Milestone 13: the locked whitepoint of a
    re-render), None when absent or unusable."""
    if not manifest_path.exists():
        return None
    try:
        rec = json.loads(manifest_path.read_text(encoding="utf-8")).get("white_balance_project")
    except (ValueError, AttributeError):
        return None
    wp = (rec or {}).get("whitepoint") if isinstance(rec, dict) else None
    if not isinstance(wp, list) or len(wp) != 3 or not all(isinstance(v, (int, float)) and v > 0 for v in wp):
        return None
    return dict(rec)


def load_dropped(manifest_path: Path) -> dict[str, dict]:
    """``dropped_stale`` items of the last render manifest keyed by camera; empty when absent or unreadable."""
    if not manifest_path.exists():
        return {}
    try:
        items = json.loads(manifest_path.read_text(encoding="utf-8")).get("dropped_stale") or []
        return {d["camera"]: d for d in items if isinstance(d, dict) and d.get("camera")}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}


def stale_item(camera: str, entry: dict, reason: str) -> dict:
    """A ``dropped_stale`` item (``files`` is filled in when the manifest is written)."""
    return {"camera": camera, "reason": reason, "scene_sha256": entry.get("scene_sha256"),
            "render_key": entry.get("render_key"), "files": []}


def reuse_reason(cam_name: str, previous: dict | None, fingerprint: str | None, files: list[Path],
                 key: str | None = None) -> str | None:
    """Why a camera must be rendered again, or None when its files can be reused."""
    missing = [p.name for p in files if not p.exists()]
    if missing:
        return f"missing {', '.join(missing)}"
    if previous is None:
        return "no manifest entry for its files (run cut before the manifest was written?)"
    if fingerprint is None:
        return "scene file not fingerprinted"
    if previous.get("scene_sha256") != fingerprint:
        return "scene.blend changed since the render (stale files)"
    if key is not None:
        if not previous.get("render_key"):
            return "no render_key (rendered before Milestone 5: stale)"
        if previous["render_key"] != key:
            return f"render settings changed (render_key {previous['render_key']} -> {key})"
    return None


def relative_posix(path: Path | str, base: Path | str) -> str:
    """``path`` relative to the folder ``base`` in POSIX form (M5 JSON paths, §1.1)."""
    return Path(os.path.relpath(os.path.abspath(path), os.path.abspath(base))).as_posix()


def look_from_values(entry: dict | None) -> dict | None:
    """``{"ev", "whitepoint"}`` of a source manifest entry, or None when it has no usable exposure record."""
    exposure = (entry or {}).get("exposure") or {}
    ev = exposure.get("ev")
    if not isinstance(ev, (int, float)) or not math.isfinite(float(ev)):
        return None
    wp = exposure.get("whitepoint")
    if wp is not None and (len(wp) != 3 or not all(isinstance(v, (int, float)) and v > 0 for v in wp)):
        return None
    return {"ev": float(ev), "whitepoint": [float(v) for v in wp] if wp is not None else None}


# --------------------------------------------------------------------------
# Blender side
# --------------------------------------------------------------------------

def open_air(room_type) -> bool:
    """Whether a room type is open to the sky (pure; fix round after P3, 16-17 Oct 2026): the types of
    ``shell.OUTDOOR_ROOM_TYPES`` (``balcony``: the TERAS / BALKON rooms of real02, real04 and the synthetic
    projects). A camera of such a room renders under the exterior world (``world_for``)."""
    from wenart.blender.shell import OUTDOOR_ROOM_TYPES

    return bool(room_type) and str(room_type) in OUTDOOR_ROOM_TYPES


def world_for(scene_props: dict, camera_kind: str | None, room_type: str | None = None) -> str | None:
    """The world name a camera renders under (pure; Milestone 11, docs/milestone11.md §1.1 E13): an exterior camera
    the build's exterior world (``wenart_world_exterior``: a physical sky matched to the sun lamp), any other the
    interior one (``wenart_world_interior``: the style's HDRI); None when the scene has no such property (a scene
    built before Milestone 11 keeps its one world). Fix round after P3 (16-17 Oct 2026): a camera of an open-air room
    (``open_air(room_type)``: a roof terrace) is outdoors too and gets the exterior world (P3: real04's terrace views
    under the interior HDRI, 5.2 stops under the sun, had a black sky at the sunlit EV -7.5); without an exterior
    world in the scene it keeps the interior one."""
    outdoors = camera_kind == "exterior" or open_air(room_type)
    name = scene_props.get("wenart_world_exterior") if outdoors else None
    if not name:
        name = None if camera_kind == "exterior" else scene_props.get("wenart_world_interior")
    return str(name) if name else None


def under_exterior_sky(scene_props: dict, camera_kind: str | None, room_type: str | None = None) -> bool:
    """Whether a camera renders under the exterior world (pure; fix round after P3): its sky gets the sky pull and
    its white point stays the project's."""
    name = scene_props.get("wenart_world_exterior")
    return bool(name) and world_for(scene_props, camera_kind, room_type) == str(name)


def exterior_sky_for(scene_props: dict, camera_kind: str | None, room_type: str | None = None) -> str | None:
    """The sky a camera sees under the exterior world (pure; 2 Nov 2026): the scene's ``wenart_world_exterior_sky``
    (the pure-sky HDRI id of the cloud layer, ``materials.exterior_sky_clouds``, or ``physical``; ``physical`` for a
    scene built before it), None for a camera under the interior world. The sky pull below works on the rendered
    sky, clouds included (a cloudy sky has a lower median saturation, so it may take a deeper pull or none; the
    median floor ``SKY_PULL_MEDIAN_MIN`` keeps it from going dark)."""
    if not under_exterior_sky(scene_props, camera_kind, room_type):
        return None
    return str(scene_props.get("wenart_world_exterior_sky") or "physical")


def exterior_light_for(scene_props: dict, camera_kind: str | None, camera_name: str | None,
                      room_type: str | None = None) -> dict | None:
    """The exterior look of one view (pure; looks round L5): the build's ``wenart_exterior_light`` record (sky class and HDRI,
    the sun and its turn, the haze) with this camera's own ``view`` (how the sun stands on the facades it shows), all
    ``inferred``; None for a camera under the interior world or a scene built before the record."""
    if not under_exterior_sky(scene_props, camera_kind, room_type):
        return None
    raw = scene_props.get("wenart_exterior_light")
    if not raw:
        return None
    try:
        rec = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        return None
    views = rec.pop("views", None) or {}
    rec["view"] = views.get(camera_name) if camera_name else None
    # looks round L7 (review F11): a view timed by the build is rendered under its own sun; its ``sun`` shows that sun (building frame,
    # as the project's), the project's own stays as ``project_sun``
    day_sun = (((rec["view"] or {}).get("daylight") or {}).get("sun")) if camera_name else None
    if isinstance(day_sun, dict) and isinstance(rec.get("sun"), dict) and isinstance(day_sun.get("azimuth_deg"), (int, float)):
        project = dict(rec["sun"])
        rec["sun"] = dict(project, azimuth_deg=day_sun["azimuth_deg"], elevation_deg=day_sun["elevation_deg"], hour=day_sun.get("hour"),
                          clock=day_sun.get("clock"), source="daylight (looks round L7): the sun this view is rendered under",
                          project_sun={k: project.get(k) for k in ("azimuth_deg", "elevation_deg")})
    return rec


def daylight_view_for(scene_props: dict, camera_kind: str | None, camera_name: str | None,
                      room_type: str | None = None) -> dict | None:
    """The daylight record of one exterior view (pure; looks round L7, ``build.apply_daylight`` / ``apply_daylight_skies``): its
    ``sun`` (azimuth and elevation in the building frame, the hour), ``world`` numbers and ``sky.candidates``. None for any camera
    that is not an exterior view under the exterior sky, a scene built before round L7 and a view the build did not time."""
    if camera_kind != "exterior" or not camera_name:
        return None
    rec = exterior_light_for(scene_props, camera_kind, camera_name, room_type)
    day = ((rec or {}).get("view") or {}).get("daylight")
    return day if isinstance(day, dict) and isinstance(day.get("sun"), dict) else None


TRY_STASH_DIR = "stale"                 # the folder of files that are not the run's renders (the pod copy and round L8's sweep leave it)
TRY_STASH_PREFIX = ".daylight_tries_"


def sweep_try_stashes(out: Path) -> list[str]:
    """Remove the temporary try folders a killed render run left (looks round L7, review N2): ``<out>/stale/.daylight_tries_*`` and, from
    the first version of the rule, ``<out>/.daylight_tries_*``. Returns one log line per folder removed."""
    import shutil

    lines = []
    for base in (out / TRY_STASH_DIR, out):
        if not base.is_dir():
            continue
        for d in sorted(base.glob(TRY_STASH_PREFIX + "*")):
            if d.is_dir():
                shutil.rmtree(d, ignore_errors=True)
                lines.append(f"DAYLIGHT: removed the leftover try folder {d.relative_to(out)} of a run that was stopped")
    return lines


def best_try(tries: list[dict]) -> dict | None:
    """The try of a view to keep (pure): the first that meets the sunny targets (``meter.ok``), else the highest ``score`` (an
    earlier try wins a tie); None for no try (looks round L7, review F7)."""
    for t in tries:
        if t["meter"]["ok"]:
            return t
    return max(tries, key=lambda t: (t["score"], -t["try"])) if tries else None


def stash_try_files(files: dict, stash: Path) -> list[str]:
    """Copy the files a try wrote (``RenderRun.files``) that exist into ``stash`` (a fresh directory; an older copy is replaced);
    returns the names kept (looks round L7, review F7: the best try's files stay when a later try renders over them)."""
    import shutil

    if stash.exists():
        shutil.rmtree(stash)
    stash.mkdir(parents=True)
    kept = []
    for path in files.values():
        if path.exists():
            shutil.copy2(path, stash / path.name)
            kept.append(path.name)
    return kept


def restore_try_files(files: dict, stash: Path) -> list[str]:
    """Put the stashed files back as the view's files; a file the stash lacks (a try wrote it, the kept one did not: the alternative
    preview, the legacy depth) is removed so the view's files are those of the kept try alone. Returns the names restored."""
    import shutil

    back = []
    for path in files.values():
        saved = stash / path.name
        if saved.exists():
            shutil.copy2(saved, path)
            back.append(path.name)
        elif path.exists():
            path.unlink()
    return back


def sunny_meter_of(entry: dict) -> dict:
    """The sunny-sky meter (``daylight.sunny_meter``) of a rendered view's manifest entry (pure): its sky pull's median and
    saturation as written (after the pull) and the sky's share of the frame; a view without a sky pull record has no sky to judge."""
    from wenart.blender import daylight as DL

    sp = entry.get("sky_pull") or {}
    if not sp:
        return dict(DL.sunny_meter(0.0, 0.0, 0.0), reason="no sky pull record (the sky covers under the pull's minimum share): not judged")
    return DL.sunny_meter(float(sp.get("median_after", sp.get("median_before", 0.0))),
                          float(sp.get("saturation_after", sp.get("saturation_before", 0.0))), float(sp.get("sky_share") or 0.0))


def sun_hidden_for(scene_props: dict, camera_kind: str | None, room_type: str | None = None) -> bool:
    """Whether the sun lamp is hidden for a camera (pure; Milestone 13): under the exterior world whose sky carries
    the sun disc for every ray (``wenart_world_exterior_sun_disc``, the P1 world) the disc is the one direct sun.
    Round 3: with ``wenart_world_exterior_disc_camera_only`` the disc is in the image only and the lamp stays (it
    is the one direct sun outdoors). Fix round after P3: a camera of an open-air room follows the exterior rule."""
    return under_exterior_sky(scene_props, camera_kind, room_type) \
        and bool(scene_props.get("wenart_world_exterior_sun_disc")) \
        and not bool(scene_props.get("wenart_world_exterior_disc_camera_only"))


def haze_hidden_for(scene_props: dict, camera_kind: str | None, room_type: str | None = None) -> bool:
    """Whether a camera renders with the haze volume hidden from the camera and transmission rays (pure; fix round
    after P4a, 17 Oct 2026): every view that is not under the exterior sky (an interior camera of a room that is not
    open-air). Why: P4a's windows showed a flat grey card (pane saturation 0.00-0.07 against M11's clouds at
    0.13-0.25): the camera's ray through the glass (a singular transmission ray, ``materials.window_glass_material``)
    crossed up to 1200 m of haze (``site.HAZE``, optical depth up to about 1) before it reached the interior world's
    HDRI. The haze keeps lighting the room (diffuse and glossy rays still see it; it casts no shadow), so the meter
    and the white point do not move."""
    return camera_kind != "exterior" and not under_exterior_sky(scene_props, camera_kind, room_type)


def room_types_from_manifest(manifest: dict | None) -> dict[str, str]:
    """``{room id: room type}`` from a scene manifest (pure; fix round after P3): the room floors (kind ``floor``,
    ``wenart_id`` = the room id, no ``room_id`` of their own; door thresholds carry the room they open into and are
    left out) record the room's ``room_type``. The fallback of ``camera_room_type`` for scenes whose cameras carry no
    ``wenart_room_type``."""
    out: dict[str, str] = {}
    for o in (manifest or {}).get("objects") or []:
        if isinstance(o, dict) and o.get("kind") == "floor" and o.get("room_type") and o.get("wenart_id") \
                and not o.get("room_id"):
            out.setdefault(str(o["wenart_id"]), str(o["room_type"]))
    return out


def camera_room_type(prop_room_type, room_id, manifest_types: dict | None = None) -> str | None:
    """The room type of a camera (pure; fix round after P3): its ``wenart_room_type`` property (set by
    ``cameras.create_cameras``), else the scene manifest's type of its room (``room_types_from_manifest``), else
    None (an exterior camera, or a scene built before the property and without room floors)."""
    if prop_room_type:
        return str(prop_room_type)
    if room_id and manifest_types:
        return manifest_types.get(str(room_id))
    return None


def select_world(scene, cam, room_type: str | None = None) -> str | None:
    """Switch ``scene.world`` to the world of ``cam`` (``world_for``); returns the world's name. Milestone 13: the
    sun lamp (``wenart_id`` ``sun``) is hidden under the exterior world with a sun disc for every ray
    (``sun_hidden_for``) and shown again for every other camera (round 3: always shown under the camera-only disc).
    Fix round after P3: ``room_type`` (``camera_room_type``) puts the camera of an open-air room under the exterior
    world; the project white-point metering passes none, so those candidates are metered under the interior world as
    on P3 (5,635 K on real04: under the 5.2 stops brighter sky the half-shaded terrace would read blue and warm
    every room view)."""
    import bpy

    props = {k: scene.get(k) for k in WORLD_PROPS}
    want = world_for(props, cam.get("wenart_camera_kind"), room_type)
    world = bpy.data.worlds.get(want) if want else None
    if world is not None:
        scene.world = world
    hide = sun_hidden_for(props, cam.get("wenart_camera_kind"), room_type)
    for ob in scene.objects:
        if ob.type == "LIGHT" and ob.data.type == "SUN" and ob.get("wenart_id") == "sun":
            ob.hide_render = hide
    return scene.world.name if scene.world is not None else None


def view_clip_end(clip_end, scene_props: dict, camera_kind: str | None, room_type: str | None = None
                  ) -> tuple[float, str | None]:
    """``(clip end, rule)`` a camera renders with (pure; fix round part 2, 17 Oct 2026). What: the camera of an
    open-air room (``open_air``) under the exterior world (``under_exterior_sky``) renders with at least
    ``exterior.CLIP_END`` (3000 m, the exterior views' clip end); every other camera keeps its own clip end and the
    rule is None. Why: the room cameras are built with ``cameras.CLIP_END_M`` = 200 m (P3's terrace views: depth max
    196.97-199.62 m). Under the exterior world (fix round part 1) the ground then ends 200 m out, about 1.3 degrees
    under the horizon from a terrace camera 4.4 m up (some 19 rows at 16 mm and 1920 px), and the rays between the
    clipped ground and the horizon show the sky's colour under the horizon (0.004-0.023 against 20-80 above it,
    bpy 5.2.2): a dark band along the horizon of every terrace view, which the sky pull darkens further. How: the
    exterior clip end lets those rays reach the far ground (``site.HORIZON_M``), the skirt and the backdrop ring,
    which close the horizon as they do for the exterior views (Milestone 13 T6)."""
    from wenart.blender.exterior import CLIP_END

    end = float(clip_end)
    if camera_kind != "exterior" and open_air(room_type) and under_exterior_sky(scene_props, camera_kind, room_type):
        return max(end, float(CLIP_END)), OPEN_AIR_CLIP_RULE
    return end, None


def set_view_clip(cam, scene_props: dict, room_type: str | None = None) -> tuple[dict, float]:
    """Set the clip end ``cam`` renders with (``view_clip_end``; fix round part 2, 17 Oct 2026). Returns ``(record,
    built clip end)``: the record ``{"start_m", "end_m", "built_end_m", "rule"}`` goes into the render entry
    (``end_m`` read back from Blender after the change), and the caller puts the built clip end back after the
    render, so the next camera, a re-meter and the project white point (metered under the interior world with the
    built clip) see the build's camera."""
    built = float(cam.data.clip_end)
    end, rule = view_clip_end(built, scene_props, cam.get("wenart_camera_kind"), room_type)
    if end != built:
        cam.data.clip_end = end
    record = {"start_m": round(float(cam.data.clip_start), 4), "end_m": round(float(cam.data.clip_end), 4),
              "built_end_m": round(built, 4), "rule": rule}
    return record, built


def rig_objects(scene) -> list:
    """The light-rig objects of the scene (round 3): the emissive shades and their lights, tagged ``wenart_rig`` by
    ``lighting.build_room_rig``; hidden while the project white point is metered on daylight."""
    return [ob for ob in scene.objects if ob.get("wenart_rig")]


def window_portals(scene) -> list:
    """``[(room_id, inward xyz)]`` of the window portals (round 3): ``lighting.build_portals`` tags every portal
    light with the room it faces (``wenart_room``) and points its emission axis (local -Z) into that room."""
    from mathutils import Vector

    out = []
    for ob in scene.objects:
        if ob.type == "LIGHT" and ob.data.type == "AREA" and ob.get("wenart_room") and ob.data.cycles.is_portal:
            inward = ob.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))
            out.append((str(ob["wenart_room"]), tuple(float(c) for c in inward)))
    return out


def daylight_rooms(scene) -> set[str]:
    """The rooms with a window portal (round 3): these rooms get daylight; the project white point is metered in
    one of them."""
    return {room for room, _ in window_portals(scene)}


def sun_travel(scene) -> tuple | None:
    """The sun lamp's light direction (its local -Z in the world, xyz), None without a shown sun lamp of strength
    > 0 (``wenart_id`` ``sun``, ``lighting.build_lighting``)."""
    from mathutils import Vector

    for ob in scene.objects:
        if ob.type == "LIGHT" and ob.data.type == "SUN" and ob.get("wenart_id") == "sun" \
                and float(ob.data.energy) > 0.0:
            return tuple(float(c) for c in ob.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0)))
    return None


def sun_lamp_colour(scene) -> tuple[list[float], float | None] | None:
    """``(rgb, kelvin)`` of the scene's sun lamp (``wenart_id`` ``sun``, ``lighting.build_lighting``): the colour of its
    blackbody temperature through Blender's own white balance (``kelvin_whitepoint``; ``kelvin`` None for a lamp with a
    plain colour), None without a sun lamp of strength > 0 (looks round L1: the fallback of ``exterior_daylight_record``)."""
    for ob in scene.objects:
        if ob.type == "LIGHT" and ob.data.type == "SUN" and ob.get("wenart_id") == "sun" \
                and float(ob.data.energy) > 0.0:
            if getattr(ob.data, "use_temperature", False):
                kelvin = float(ob.data.temperature)
                return kelvin_whitepoint(scene, kelvin), kelvin
            return [max(float(c), 1e-6) for c in ob.data.color], None
    return None


def camera_forward(cam) -> tuple | None:
    """The camera's view direction (its local -Z in the world, xyz; fix round after P4a), None for an object without a
    world matrix (the CPU tests' stand-ins)."""
    mw = getattr(cam, "matrix_world", None)
    if mw is None:
        return None
    from mathutils import Vector

    return tuple(float(c) for c in mw.to_3x3() @ Vector((0.0, 0.0, -1.0)))


def sunlit_rooms(scene) -> set[str]:
    """The rooms with a window facing the sun (round-3 review, ``sunlit_rooms_from``): metered first for the
    project white point."""
    return sunlit_rooms_from(window_portals(scene), sun_travel(scene))


def hide_objects(objects) -> list:
    """Hide ``objects`` from rendering; returns ``[(object, previous hide_render)]`` for ``unhide_objects``."""
    saved = []
    for ob in objects:
        saved.append((ob, bool(ob.hide_render)))
        ob.hide_render = True
    return saved


def unhide_objects(saved) -> None:
    """Undo ``hide_objects``."""
    for ob, previous in saved:
        ob.hide_render = previous


def whitepoint_kelvin(scene, whitepoint) -> tuple[float, float]:
    """``(kelvin, tint)`` of a whitepoint through Blender's own white balance (``ColorManagedViewSettings
    .white_balance_whitepoint`` -> ``white_balance_temperature`` / ``white_balance_tint``); the view settings are
    restored."""
    vs = scene.view_settings
    saved = (vs.use_white_balance, tuple(vs.white_balance_whitepoint))
    try:
        vs.use_white_balance = True
        vs.white_balance_whitepoint = tuple(float(v) for v in whitepoint)
        return round(float(vs.white_balance_temperature), 1), round(float(vs.white_balance_tint), 2)
    finally:
        vs.use_white_balance, vs.white_balance_whitepoint = saved


def kelvin_whitepoint(scene, kelvin: float, tint: float = 0.0) -> list[float]:
    """The white point (luminance 1) Blender's white balance uses for ``kelvin`` / ``tint``
    (``white_balance_temperature`` / ``white_balance_tint`` -> ``white_balance_whitepoint``); the view settings are
    restored. Fix round after P3: at tint 0 it is the colour of a lamp at that temperature (bpy 5.2.2, 16 Oct 2026: a
    white plane under a 2700 K point light, Diffuse Direct G-normalised (2.4082, 1, 0.2386); the white point at
    2700 K, tint 0: (2.4086, 1, 0.2393)), so ``mixed_whitepoint`` takes it as the rig's light colour."""
    vs = scene.view_settings
    saved = (vs.use_white_balance, tuple(vs.white_balance_whitepoint))
    try:
        vs.use_white_balance = True
        vs.white_balance_temperature = float(kelvin)
        vs.white_balance_tint = float(tint)
        return normalise_whitepoint([float(v) for v in vs.white_balance_whitepoint])
    finally:
        vs.use_white_balance, vs.white_balance_whitepoint = saved


def rig_lights(scene) -> list[tuple]:
    """``[(room_id, kelvin, energy)]`` of the shown rig lights with a temperature (``use_temperature``,
    ``lighting.build_room_rig`` tags each with ``wenart_room``), in scene order (fix round after P4b)."""
    return [(ob.get("wenart_room"), float(ob.data.temperature), float(getattr(ob.data, "energy", 0.0) or 0.0))
            for ob in rig_objects(scene)
            if ob.type == "LIGHT" and not ob.hide_render and getattr(ob.data, "use_temperature", False)]


def rig_temperature(scene, room_id=None) -> float | None:
    """The colour temperature of the room-light rig a view is balanced for (the rig lights carry
    ``use_temperature``, ``lighting.build_room_rig``), None without a shown rig light with a temperature. Fix round
    after P4b (17 Oct 2026): the lights of the camera's room ``room_id`` (``room_rig_kelvin``), else the first rig
    light of the scene (the rule before, when every fixture of a build had ``lighting.rig_temperature_k``)."""
    return room_rig_kelvin(rig_lights(scene), room_id)[0]


def previous_whitepoint_usable(previous: dict | None, min_incident: float = WB_MIN_INCIDENT_P50,
                               kelvin_range=WB_KELVIN_RANGE) -> bool:
    """Whether a previous manifest's ``white_balance_project`` record is kept for this render (pure; round 3, looks round
    L1): it needs a whitepoint and must have been metered on daylight (``daylight_only``) or set from ``kelvin:<K>`` (the
    user's own lock is kept whatever its value). A record metered with the rig lit (the P1 runs) is metered again, and so
    is a metered one that would not pass today's rule: its Kelvin (when recorded) outside ``kelvin_range`` (the window of
    ``wb_kelvin_window``), or the incident light of the camera it was metered on (read from its ``candidates``, when listed)
    under ``min_incident`` (real13's 2,890.7 K from a car park stayed locked from the 9 Dec pod to the 13 Dec one). A record
    that breaks ``contracts.check_white_balance_project`` (a stored record has no ``decision`` to require: older runs) is not
    kept either. A record set from the scene's own daylight (``metered_on`` None) is judged by the same Kelvin window (a mood
    change re-sets it) but not by the light minimum: it was never an interior reading."""
    if not previous or not isinstance(previous.get("whitepoint"), list) or len(previous["whitepoint"]) != 3:
        return False
    if str(previous.get("source") or "").startswith("kelvin:"):
        return True
    if not previous.get("daylight_only"):
        return False
    from wenart.schema.contracts import check_white_balance_project

    if check_white_balance_project(previous, require_decision=False):      # a record that breaks the contract is metered again
        return False
    # a record set from the scene's own daylight (``metered_on`` None, no interior candidate qualified) is judged by the current
    # mood window too (review pass 2: a scene rebuilt from golden evening to warm daylight must not keep the evening's white
    # point); only the light minimum is skipped, since it was never an interior reading
    if previous.get("metered_on") is None:
        return wb_candidate_verdict({"whitepoint": previous["whitepoint"], "kelvin": previous.get("kelvin"),
                                     "incident_p50": float("inf")}, min_incident, kelvin_range) is None
    row = {"whitepoint": previous["whitepoint"], "kelvin": previous.get("kelvin")}
    for c in previous.get("candidates") or ():
        if isinstance(c, dict) and c.get("camera") == previous.get("metered_on") and c.get("incident_p50") is not None:
            row["incident_p50"] = c["incident_p50"]
    row.setdefault("incident_p50", float("inf"))          # not listed: nothing to judge by
    return wb_candidate_verdict(row, min_incident, kelvin_range) is None


def configure_device(scene, requested: str = "auto") -> str:
    """Cycles device: OPTIX, then CUDA, then CPU. Returns the one in use."""
    import bpy

    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device = "CPU"
    if requested != "cpu":
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == dev_type
                    scene.cycles.device = "GPU"
                    device = dev_type
                    break
            except Exception as exc:  # noqa: BLE001 - no such backend on this machine
                print(f"{dev_type} not usable: {exc}")
    if device == "CPU":
        scene.cycles.device = "CPU"
    print(f"DEVICE={device}")
    return device


def configure_render(scene, samples: int, res: tuple[int, int], device: str, denoise: bool,
                     max_bounces: int | None = None, clamp_indirect: float | None = None) -> str | None:
    """Samples, resolution, denoiser, the pass toggles (``PASSES``: combined,
    depth, normal, object index and, since Milestone 6, Diffuse Color for the
    window pull) and, for a control render, the bounce limits of
    ``max_bounces`` (``bounce_settings``). Returns the denoiser name. Fix round after P6a (22 Oct 2026): the
    per-sample clamps of ``clamp_record`` (``CLAMP_DIRECT``, and ``clamp_indirect`` or ``CLAMP_INDIRECT``), set
    explicitly; the defaults are Cycles' own, so a production render does not change."""
    scene.cycles.samples = samples
    clamp = clamp_record(clamp_indirect)
    scene.cycles.sample_clamp_direct = clamp["direct"]
    scene.cycles.sample_clamp_indirect = clamp["indirect"]
    if max_bounces is not None:
        for name, value in bounce_settings(max_bounces).items():
            setattr(scene.cycles, name, value)
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.use_denoising = denoise
    denoiser = None
    if denoise:
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
            scene.cycles.denoising_use_gpu = device != "CPU"
            denoiser = "OPENIMAGEDENOISE"
        except TypeError:
            denoiser = scene.cycles.denoiser
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.render.film_transparent = False
    vl = bpy_view_layer(scene)
    vl.use_pass_combined = True
    vl.use_pass_z = True
    vl.use_pass_normal = True
    vl.use_pass_object_index = True
    vl.use_pass_diffuse_color = True          # the pane mask of the window pull (Milestone 6)
    _light_passes(scene, False)
    # Data passes (depth, normal, index) are written at the first surface whose
    # alpha reaches this threshold: thin glass (alpha = Fresnel) is seen through.
    vl.pass_alpha_threshold = 0.5
    return denoiser


def bpy_view_layer(scene):
    return scene.view_layers[0]


def _light_passes(scene, on: bool) -> None:
    """Diffuse Direct / Indirect: on only for the metering pre-render (Diffuse Color stays on)."""
    vl = bpy_view_layer(scene)
    vl.use_pass_diffuse_direct = on
    vl.use_pass_diffuse_indirect = on
    vl.use_pass_diffuse_color = True


def set_output(scene, fmt: str, quality: int = 90) -> None:
    """Output format. Blender 5.x selects multilayer EXR through
    ``media_type = 'MULTI_LAYER_IMAGE'`` (``file_format`` then only offers
    OPEN_EXR_MULTILAYER); plain images need ``media_type = 'IMAGE'``."""
    s = scene.render.image_settings
    if fmt == "OPEN_EXR_MULTILAYER":
        s.media_type = "MULTI_LAYER_IMAGE"
        s.file_format = fmt
        s.color_mode = "RGBA"
        s.color_depth = "16"
        s.exr_codec = "ZIP"
        # Single-part file: every reader (and OIIO's subimage 0) sees all channels.
        s.use_exr_interleave = True
        return
    s.media_type = "IMAGE"
    s.file_format = fmt
    if fmt == "PNG":
        s.color_mode = "RGB"
        s.color_depth = "8"
        s.compression = 15
    elif fmt == "JPEG":
        s.color_mode = "RGB"
        s.quality = quality


def save_preview(scene, result, path: Path, quality: int | None = None) -> int:
    """JPEG preview of the Render Result: under PREVIEW_MAX_BYTES (quality
    steps down until it fits), or at the one fixed ``quality``
    (``--preview-quality``, no step-down). Returns the file size."""
    size = 0
    for q in ([int(quality)] if quality else PREVIEW_QUALITIES):
        set_output(scene, "JPEG", q)
        result.save_render(str(path), scene=scene)
        size = path.stat().st_size
        if quality or size <= PREVIEW_MAX_BYTES:
            break
    return size


def encode_preview(scene, png: Path, path: Path, quality: int | None = None) -> int:
    """JPEG preview of a display PNG (a pulled image) with Blender's own JPEG
    writer and the qualities of ``save_preview``: the PNG is loaded as an
    image and saved with ``Image.save_render`` under the Standard view
    transform (no look, exposure 0, gamma 1, no white balance, no dither),
    which leaves its sRGB bytes as they are. Checked on Blender 5.2.2: the
    decoded JPEG equals a direct ``save_render`` of the same pixels at the
    same quality (max difference 0); ``Image.save`` ignores ``quality``.
    The scene's settings are restored. Returns the file size."""
    import bpy

    vs, r = scene.view_settings, scene.render
    saved = (vs.view_transform, vs.look, vs.exposure, vs.gamma, vs.use_white_balance, r.dither_intensity)
    image = bpy.data.images.load(str(png), check_existing=False)
    size = 0
    try:
        vs.view_transform = "Standard"
        vs.look, vs.exposure, vs.gamma, vs.use_white_balance = "None", 0.0, 1.0, False
        r.dither_intensity = 0.0
        for q in ([int(quality)] if quality else PREVIEW_QUALITIES):
            set_output(scene, "JPEG", q)
            image.save_render(str(path), scene=scene, quality=q)
            size = path.stat().st_size
            if quality or size <= PREVIEW_MAX_BYTES:
                break
    finally:
        bpy.data.images.remove(image)
        (vs.view_transform, vs.look, vs.exposure, vs.gamma, vs.use_white_balance, r.dither_intensity) = saved
    return size


def save_display(scene, result, path: Path, ev: float, look: str = LOOK):
    """The Render Result saved as a display PNG at ``ev`` with ``look`` (the
    view transform is applied at save time) and read back (uint8 H x W x 3);
    the file is removed again. The scene's exposure and look are restored."""
    vs = scene.view_settings
    saved = (vs.exposure, vs.look)
    try:
        vs.exposure = float(ev)
        vs.look = look
        set_output(scene, "PNG")
        scene.render.image_settings.compression = 0          # a temporary file: no zlib (same pixels, faster)
        result.save_render(str(path), scene=scene)
        return read_display_png(path)
    finally:
        vs.exposure, vs.look = saved
        Path(path).unlink(missing_ok=True)


def read_exr(exr_path: Path) -> dict:
    """``{channel name: H x W float array}`` of every subimage of an EXR (Blender's OpenImageIO)."""
    import numpy as np
    import OpenImageIO as oiio

    inp = oiio.ImageInput.open(str(exr_path))
    if inp is None:
        raise RuntimeError(f"cannot read {exr_path}: {oiio.geterror()}")
    channels: dict = {}
    part = 0
    # A multi-part EXR keeps each layer in its own part; a single-part file has them all in part 0.
    while inp.seek_subimage(part, 0):
        spec = inp.spec()
        names = list(spec.channelnames)
        data = inp.read_image("float")
        if data is not None:
            data = np.asarray(data).reshape(spec.height, spec.width, len(names))
            for i, n in enumerate(names):
                channels[n] = data[:, :, i]
        part += 1
    inp.close()
    return channels


def read_display_png(path: Path):
    """uint8 H x W x 3 of a PNG (Blender's OpenImageIO; Pillow is not in Blender's Python)."""
    import numpy as np
    import OpenImageIO as oiio

    buf = oiio.ImageBuf(str(path))
    px = buf.get_pixels(oiio.UINT8)
    if px is None:
        raise RuntimeError(f"cannot read {path}: {buf.geterror()}")
    return np.asarray(px)[:, :, :3]


def write_png(path: Path, array, compression: int | None = None) -> None:
    """Write a uint16 H x W (grey) or uint8 H x W x 3 (RGB) array as PNG with OpenImageIO.

    ``compression`` = zlib level 0-9 (``png:compressionLevel``; OIIO's
    default otherwise): the pulled display images use 1 (3x faster at 1080p,
    the same pixels). Raises RuntimeError when the file cannot be written:
    these maps are part of a finished render, a missing one must not pass
    unnoticed."""
    import numpy as np
    import OpenImageIO as oiio

    a = np.ascontiguousarray(array)
    if a.ndim == 2:
        a = a.reshape(a.shape[0], a.shape[1], 1)
    h, w, c = a.shape
    fmt = {np.dtype(np.uint16): "uint16", np.dtype(np.uint8): "uint8"}.get(a.dtype)
    if fmt is None:
        raise ValueError(f"write_png: uint8 or uint16 expected, got {a.dtype}")
    out = oiio.ImageOutput.create(str(path))
    if out is None:
        raise RuntimeError(f"cannot create {path}: {oiio.geterror()}")
    spec = oiio.ImageSpec(w, h, c, fmt)
    if compression is not None:
        spec.attribute("png:compressionLevel", int(compression))
    # OIIO wants (height, width, channels); a 2-D array is read with the wrong stride.
    if not out.open(str(path), spec) or not out.write_image(a):
        err = out.geterror()
        out.close()
        raise RuntimeError(f"cannot write {path}: {err}")
    out.close()


def vram_used_mib() -> int | None:
    """The GPU memory in use (MiB, ``nvidia-smi --query-gpu=memory.used``), None without nvidia-smi or on the CPU.
    Milestone 13: read after every view's render (Cycles keeps the scene resident with persistent data, so the
    value after a view is close to its peak); the lever A/B job samples nvidia-smi for the peak as well."""
    import subprocess

    try:
        proc = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    values = [int(float(line.strip())) for line in proc.stdout.splitlines() if line.strip().replace(".", "").isdigit()]
    return max(values) if values else None


def _haze_index() -> int:
    from wenart.blender.site import HAZE_PASS_INDEX

    return HAZE_PASS_INDEX


def is_haze(o) -> bool:
    """The haze volume's object (fix round part 3): ``wenart_id`` ``haze`` (``site.build_site``) or a material flagged
    ``wenart_haze`` (``site.haze_material``)."""
    if o.get("wenart_id") == "haze":
        return True
    return any(getattr(s, "material", None) is not None and s.material.get("wenart_haze")
               for s in getattr(o, "material_slots", None) or ())


def hide_haze_from_view(objects) -> list:
    """Hide the haze objects from camera and transmission rays (fix round after P4a, ``haze_hidden_for``); returns
    ``[(object, visible_camera, visible_transmission)]`` for ``restore_haze``."""
    saved = []
    for o in objects:
        saved.append((o, bool(o.visible_camera), bool(o.visible_transmission)))
        o.visible_camera = False
        o.visible_transmission = False
    return saved


def restore_haze(saved) -> None:
    for o, camera, transmission in saved:
        o.visible_camera, o.visible_transmission = camera, transmission


def reserve_haze_index(scene) -> set[int]:
    """Give every haze object ``site.HAZE_PASS_INDEX`` (fix round part 3, 17 Oct 2026; a scene built before has it at 0,
    and the render never saves the scene) and return ``{HAZE_PASS_INDEX}``, or an empty set when the scene has no
    haze (``sky_mask`` then reads the depth alone)."""
    reserved = _haze_index()
    found = False
    for o in scene.objects:
        if is_haze(o):
            if o.pass_index != reserved:
                o.pass_index = reserved
            found = True
    return {reserved} if found else set()


def _terrain_index() -> int:
    from wenart.blender.site import TERRAIN_PASS_INDEX

    return TERRAIN_PASS_INDEX


def reserve_terrain_index(scene) -> set[int]:
    """Looks round L1 (review pass 2): give every terrain object (``wenart_kind`` ``terrain``: the ground, its skirt and
    backdrop; the lawn is its albedo) ``site.TERRAIN_PASS_INDEX`` and return ``{TERRAIN_PASS_INDEX}``, or an empty set when
    the scene has none. Trees, hedges, cars and plot walls keep index 0, so only the terrain can be a lawn bank in
    ``meter_stats`` and ``lawn_mask``; the render keeps the index out of its helper maps and its table, as the haze's."""
    reserved = _terrain_index()
    found = False
    for o in scene.objects:
        if o.get("wenart_kind") == "terrain":
            if o.pass_index != reserved:
                o.pass_index = reserved
            found = True
    return {reserved} if found else set()


def _indexed(o) -> bool:
    """An object with a pass index of its own: the reserved haze and terrain indices are no object (fix round part 3)."""
    return o.pass_index > 0 and o.pass_index not in (_haze_index(), _terrain_index())


def pass_index_table(scene) -> dict[str, int]:
    """``{wenart_id: pass_index}`` of every object with an index, the table of the scene
    manifest (a door's frame and leaf share the id and the index, so one key each). The haze's reserved index is
    not in it (fix round part 3: the build's table has no haze)."""
    table: dict[str, int] = {}
    for o in scene.objects:
        if _indexed(o):
            key = o.get("wenart_id") or o.name
            table[key] = int(o.pass_index)
    return table


def window_indices(scene) -> set[int]:
    """Pass indices of the window objects (frame and glass), left out of the metering."""
    return {int(o.pass_index) for o in scene.objects if o.pass_index > 0 and o.get("wenart_kind") == "window"}


def indexed_objects(scene) -> dict[str, list]:
    """``{wenart id without proxy:: [objects with a pass index]}`` (what --hide can hide)."""
    out: dict[str, list] = {}
    for o in scene.objects:
        if _indexed(o) and o.get("wenart_id"):
            key = str(o["wenart_id"])
            if key.startswith("proxy:"):
                key = key[len("proxy:"):]
            out.setdefault(key, []).append(o)
    return out


class Look:
    """Decides and applies the exposure and white balance of one camera."""

    def __init__(self, scene, args, mood: str | None, windows: set[int], look_from: dict | None,
                 look_from_path: Path | None, limits=None, project: dict | None = None):
        self.scene = scene
        self.exposure_mode, self.exposure_value = parse_exposure(args.exposure)
        self.target = float(args.exposure_target)
        self.wb_mode, self.wb_fixed = parse_white_balance(args.white_balance)
        self.mood = mood
        self.windows = windows
        self.look_from = look_from            # {camera: {"ev", "whitepoint"}} or None
        self.look_from_path = look_from_path
        self.ev_offset = float(getattr(args, "ev_offset", 0.0) or 0.0)
        # Milestone 13: the EV limits of this run (the cap, or the Milestone 11 limits for the A/B's m11) and the
        # project whitepoint ({"whitepoint", "from_camera", "source", ...}; set by lock_project_whitepoint).
        self.limits = tuple(EXPOSURE_LIMITS if limits is None else limits)
        self.project = project
        self.variant = None                   # the light variant of this render (main sets it)
        # pre-flight of P3: the stops the floor moves down for the scene's sun (main sets it, sun_floor_shift)
        self.floor_shift = 0.0
        self.sun_wm2 = None
        # fix round after P3: the scene manifest's room types (main sets them, room_types_from_manifest), the
        # fallback of a camera without ``wenart_room_type``
        self.room_types: dict[str, str] = {}
        # fix round after P4b: the haze's reserved pass index (main sets it, reserve_haze_index), so the metering of
        # an exterior view finds its ground in front of the haze shell (meter_stats ground_p50)
        self.haze: set[int] = set()
        # looks round L1: the views that took the scene's own daylight white point (recorded in the project record)
        self.daylight_views: list[str] = []

    def room_type(self, cam) -> str | None:
        """The room type of ``cam`` (``camera_room_type``: its property, else the scene manifest's)."""
        return camera_room_type(cam.get("wenart_room_type"), cam.get("wenart_room"), self.room_types)

    def takes_daylight(self, cam) -> bool:
        """Whether a view is balanced on the scene's own daylight (looks round L1): it renders under the exterior sky
        (an exterior camera, or a camera of an open-air room), not under a room's light."""
        return bool(cam.get("wenart_camera_kind") == "exterior" or under_exterior_sky(
            {k: self.scene.get(k) for k in WORLD_PROPS}, cam.get("wenart_camera_kind"), self.room_type(cam)))

    def daylight_whitepoint_for(self, cam_name: str):
        """The white point the camera ``cam_name`` takes from the scene's own daylight (``exterior_daylight_record``), None
        when it does not (an interior view, mode ``kelvin``, no daylight record)."""
        day = (self.project or {}).get("exterior_daylight")
        if self.wb_mode != "project" or not isinstance(day, dict) or not day.get("whitepoint"):
            return None
        cam = self.scene.objects.get(cam_name)
        return list(day["whitepoint"]) if cam is not None and self.takes_daylight(cam) else None

    def view_limits(self) -> tuple[float, float]:
        """The limits a view is metered against: the run's limits, the floor moved for the sun (``view_limits``)."""
        return view_limits(self.limits, self.floor_shift)

    def key_settings(self, cam_name: str, samples: int, res, denoiser, hidden, plugged, alt_look=None,
                     max_bounces=None, preview_quality=None, clamp_indirect=None) -> dict:
        values = self.look_from[cam_name] if self.look_from is not None else None
        return key_settings(samples, res, denoiser, self.exposure_mode, self.exposure_value, self.target,
                            self.wb_mode, self.wb_fixed, hidden, plugged, values, alt_look=alt_look,
                            max_bounces=max_bounces, ev_offset=self.ev_offset, preview_quality=preview_quality,
                            limits=self.view_limits(),
                            project_whitepoint=(self.project or {}).get("whitepoint") if self.wb_mode == "project" else None,
                            clamp_indirect=clamp_indirect, daylight_whitepoint=self.daylight_whitepoint_for(cam_name))

    def decide(self, cam, out_dir: Path, res: tuple[int, int]) -> dict:
        """The exposure record of a camera before its final render
        (``window_clip_frac`` comes later); ``--ev-offset`` is added to the EV
        of every mode and recorded as ``ev_offset``."""
        rec = self._decide(cam, out_dir, res)
        rec["ev_offset"] = self.ev_offset
        if self.ev_offset:
            rec["ev"] = round(float(rec["ev"]) + self.ev_offset, 6)
        return rec

    def _decide(self, cam, out_dir: Path, res: tuple[int, int]) -> dict:
        rec = {"mode": self.exposure_mode, "ev": 0.0, "ev_raw": None, "at_limit": False, "target": None,
               "limits": None, "incident_p50": None, "whitepoint": None, "wb_mode": self.wb_mode,
               "wb_temperature": None, "wb_tint": None, "residual": None, "window_clip_frac": None,
               "meter_seconds": 0.0, "meter": None, "mood": self.mood, "source": None, "notes": [],
               "lighting_dark": None}
        if self.look_from is not None:
            values = self.look_from[cam.name]
            rec.update(mode="from", wb_mode="from", ev=values["ev"], whitepoint=values["whitepoint"],
                       source=relative_posix(self.look_from_path, out_dir))
            return rec
        meter = None
        if self.exposure_mode == "auto" or self.wb_mode == "auto":
            # fix round after P6a: a project-balanced interior view meters the light on its walls too (the tint of a
            # scene without a rig, daylight_green); the exposure and the stats it records do not change
            walls = self.wb_mode == "project" and cam.get("wenart_camera_kind") != "exterior"
            meter = meter_camera(self.scene, cam, out_dir, res, self.windows, self.haze, **({"walls": True} if walls
                                                                                            else {}))
            rec["meter_seconds"] = meter.pop("seconds")
            rec["meter"] = {k: meter[k] for k in ("resolution", "samples", "blocks", "blocks_used", "block_px",
                                                   "interior_frac")}
            if "metered" in meter:               # Milestone 10: an exterior view meters its facades
                rec["meter"]["metered"] = meter["metered"]
                rec["meter"]["facade_scope"] = meter.get("facade_scope")     # looks round L5: the own building or every vertical surface
                rec["meter"]["ground_blocks_used"] = meter.get("ground_blocks_used", 0)    # fix round after P4b
            rec["incident_p50"] = None if meter["incident_p50"] is None else round(meter["incident_p50"], 6)
        if self.exposure_mode == "auto":
            limits = self.view_limits()
            rec.update(target=self.target, limits=list(limits))
            if self.floor_shift:
                rec["floor_shift_stops"] = self.floor_shift
            if meter["incident_p50"] is None or meter["incident_p50"] <= 0:
                if cam.get("wenart_camera_kind") == "exterior":
                    # 28 Oct 2026 (real06 ext_4, a view of the roof alone: white at EV 0): an exterior view with no
                    # facade to meter takes the exposure of the exterior views metered before it
                    ev, how = exterior_fallback_ev(getattr(self, "_exterior_evs", []))
                    rec.update(ev=ev, source=how, fallback="exterior")
                    rec["notes"].append(f"no facade to meter: EV {ev:+.2f} ({how})")
                else:
                    rec["notes"].append("no interior block to meter: EV 0 used")
            elif "ground_p50" in meter:
                # fix round after P4b (17 Oct 2026): an exterior view's facade exposure, capped by its sunlit ground.
                # Looks round L1: the facade is the sunlit wall (``incident_hi``) aimed at EXTERIOR_TARGET (scaled by
                # --exposure-target as the interior target is), the lawn is judged against its own target
                hi = meter.get("incident_hi")
                scale = self.target / EXPOSURE_TARGET
                wall_target = EXTERIOR_TARGET * scale
                rec["ground_basis"] = meter.get("ground_basis")
                if hi is None or hi <= 0:
                    ev, raw, at_limit, ground = exterior_exposure(meter["incident_p50"], meter["ground_p50"],
                                                                  self.target, limits)
                    why = ("the frame is not a facade view" if meter.get("metered") != "facade" else
                           f"{meter.get('incident_hi_blocks', 0)} facade blocks, under the {EXTERIOR_WALL_MIN_BLOCKS} the sunlit wall "
                           f"needs")
                    rec.update(facade_basis=f"median of the {meter.get('metered', 'surface')} blocks, the interior target ({why})")
                else:
                    ev, raw, at_limit, ground = exterior_exposure(hi, meter["ground_p50"], wall_target, limits,
                                                                  ground_target=EXTERIOR_GROUND_TARGET * scale)
                    rec.update(target=wall_target, facade_basis=f"sunlit wall (p{EXTERIOR_WALL_QUANTILE * 100:g} of the "
                                                                 f"{meter.get('incident_hi_blocks')} facade blocks)",
                               incident_hi=round(float(hi), 6), wall_display_srgb=EXTERIOR_WALL_DISPLAY_SRGB,
                               wall_albedo=EXTERIOR_WALL_ALBEDO)
                rec.update(ev=ev, ev_raw=raw, at_limit=at_limit, **ground)
                self._exterior_evs = list(getattr(self, "_exterior_evs", [])) + [float(ev)]
            else:
                ev, raw, at_limit = exposure_from(meter["incident_p50"], self.target, limits)
                rec.update(ev=ev, ev_raw=raw, at_limit=at_limit)
            if rec["ev_raw"] is not None:
                rec["lighting_dark"] = lighting_dark_entry(cam.name, cam.get("wenart_room"), raw, ev, limits,
                                                           meter["incident_p50"], self.target)
        elif self.exposure_mode == "fixed":
            rec["ev"] = float(self.exposure_value)
        if self.wb_mode == "auto":
            residual, note = wb_residual(self.mood)
            rec["residual"] = residual
            if note:
                rec["notes"].append(note)
            wp = whitepoint_from(meter["illuminant"], residual) if meter["illuminant"] else None
            if wp is None:
                rec["notes"].append("no light on interior surfaces to balance: white balance off")
            rec["whitepoint"] = wp
        elif self.wb_mode == "fixed":
            rec["whitepoint"] = list(self.wb_fixed)
        elif self.wb_mode in ("project", "kelvin"):
            project = self.project or {}
            rec["whitepoint"] = list(project["whitepoint"]) if project.get("whitepoint") else None
            rec["residual"] = project.get("residual")
            rec["wb_source"] = project.get("source")
            if project.get("from_camera"):
                rec["wb_from_camera"] = project["from_camera"]
            if rec["whitepoint"] is None:
                rec["notes"].append("no project whitepoint (nothing to meter): white balance off")
            elif self.wb_mode == "project":
                self._view_white(cam, rec, meter, out_dir, res)
        return rec

    def _view_white(self, cam, rec: dict, meter: dict | None, out_dir: Path, res: tuple[int, int]) -> None:
        """Fix round after P3 (16-17 Oct 2026): the view's own white point from the project anchor and the view's rig
        share (``mixed_whitepoint``, module docstring). A second metering pass with every rig object hidden gives the
        view's daylight; exterior and open-air views, views without a metering pass and scenes without a rig keep
        the project white point. Every case records ``wb_project_whitepoint`` and ``wb_view_rule``. Fix round after
        P5 (22 Oct 2026): an interior view's white point then takes the green-magenta tint of its own daylight
        (``_view_tint``: ``view_tint_gain`` by its daylight share, ``tinted_whitepoint``; the light metered with the
        rig hidden, or the metered light of a scene without a rig); every interior view records ``wb_day_green`` and
        ``wb_view_tint_gain`` (1.0 without a metered daylight), the exterior and open-air views stay at the anchor. Fix
        round after P6b (23 Oct 2026): a view metered with the rig hidden also records ``wb_walls``
        (``wall_rig_record`` of the two passes' wall light, with ``rig_kelvin`` Blender's reading of the rig light
        measured on the walls; None without a wall metering); no white point reads it."""
        anchor = [float(v) for v in rec["whitepoint"]]
        rec.update(wb_project_whitepoint=anchor, wb_rig_share=None, wb_rig_kelvin=None, wb_rig_whitepoint=None)
        if self.takes_daylight(cam):
            # looks round L1: the white point of the scene's own daylight, never the interior meter's (real13's
            # car park read 2,890.7 K and every exterior came out blue); the project one when no daylight record
            day = (self.project or {}).get("exterior_daylight")
            if isinstance(day, dict) and day.get("whitepoint"):
                rec["whitepoint"] = [float(v) for v in day["whitepoint"]]
                rec["wb_daylight_whitepoint"] = rec["whitepoint"]
                rec["wb_view_rule"] = f"under the exterior sky: the white point of the scene's own daylight ({day.get('source')})"
                self.daylight_views.append(cam.name)
            else:
                rec["wb_view_rule"] = "under the exterior sky (daylight): the project white point (no daylight record)"
            return
        # fix round after P5: every interior view records its daylight tint (none without a metered daylight)
        rec.update(wb_day_green=None, wb_view_tint_gain=1.0)
        if meter is None or not meter.get("illuminant"):
            rec["wb_view_rule"] = "no metering pass with light: the project white point"
            return
        residual = (self.project or {}).get("residual") or 0.0
        rigs = rig_objects(self.scene)
        # fix round after P4b (17 Oct 2026): the temperature of the camera room's rig lights (room_rig_kelvin), so a
        # neutral hall rig is not balanced as if lit by the 2700 K bedside lamp that comes first in the scene
        kelvin, kelvin_source = room_rig_kelvin(rig_lights(self.scene), cam.get("wenart_room"))
        if not rigs or kelvin is None:
            # fix round after P5: without a rig the metered light is the view's daylight
            if not self._view_tint(rec, anchor, meter, residual, 0.0):
                rec["wb_view_rule"] = "no rig light in the scene: the project white point"
            else:
                rec["wb_view_rule"] = f"no rig light in the scene: the project white point with {WB_TINT_RULE}"
            return
        hidden = hide_objects(rigs)
        try:
            # fix round after P6a: the daylight on the walls too (daylight_green)
            day = meter_camera(self.scene, cam, out_dir, res, self.windows, self.haze, walls=True)
        finally:
            unhide_objects(hidden)
        rec["meter_seconds"] = round(float(rec["meter_seconds"] or 0.0) + float(day.pop("seconds", 0.0)), 3)
        share = rig_share(meter["illuminant"], day.get("illuminant"))
        rig_rgb = kelvin_whitepoint(self.scene, kelvin)
        rec.update(wb_rig_share=share, wb_rig_kelvin=kelvin, wb_rig_whitepoint=rig_rgb,
                   wb_rig_kelvin_source=kelvin_source,
                   wb_day_incident_p50=None if day.get("incident_p50") is None else round(day["incident_p50"], 6),
                   # fix round after P4b: the block-median share, for diagnosis only (rig_share_p50)
                   wb_rig_share_p50=rig_share_p50(meter.get("incident_p50"), day.get("incident_p50")))
        # fix round after P6b: the walls' own rig share and rig light (wall_rig_record), recorded only
        walls = wall_rig_record(meter, day, rig_rgb)
        if walls is not None and walls["rig_rgb"] is not None:
            walls["rig_kelvin"] = whitepoint_kelvin(self.scene, walls["rig_rgb"])[0]
        rec["wb_walls"] = walls
        if share is None or share < WB_RIG_SHARE_MIN:
            tinted = self._view_tint(rec, anchor, day, residual, 0.0)
            rec["wb_view_rule"] = f"rig share below {WB_RIG_SHARE_MIN:g}: the project white point" + \
                (f" with {WB_TINT_RULE}" if tinted else "")
            return
        # 30 Oct 2026 (m13.6): the rig light as the view's walls get it (wall_rig_mix), else the lamp's colour
        mix_rgb, mix_share, source = wall_rig_mix(walls, rig_rgb, share)
        rec.update(wb_rig_source=source, wb_rig_mix_share=None if mix_share is None else round(float(mix_share), 6))
        rec["whitepoint"] = mixed_whitepoint(anchor, mix_rgb, mix_share, residual, WB_RIG_RESIDUAL)
        rec["wb_view_rule"] = WB_VIEW_RULE if source == "lamp" else WB_WALLS_RULE
        rec["wb_rig_residual"] = WB_RIG_RESIDUAL     # fix round after P4a: the rig part's extra warmth (0: none)
        if self._view_tint(rec, anchor, day, residual, share):
            rec["wb_view_rule"] = f"{rec['wb_view_rule']}; {WB_TINT_RULE}"

    @staticmethod
    def _view_tint(rec: dict, anchor, day_stats: dict | None, residual, share) -> bool:
        """Fix round after P5 (22 Oct 2026): the view's white point (``rec["whitepoint"]``) takes the tint of its own
        daylight (``view_tint_gain``, ``tinted_whitepoint``). Records ``wb_day_green`` (the green ratio of the
        view's daylight, None without daylight) and ``wb_view_tint_gain``; True when the white point changed (a gain
        of 1 keeps it exactly). Fix round after P6a (22 Oct 2026): ``day_stats`` is the daylight metering pass's stats
        and the green is ``daylight_green`` of them (``WB_TINT_METER``: the walls' light); the record also says
        ``wb_day_green_source`` (``walls`` | ``surfaces``), ``wb_day_green_all`` (the green of every interior surface,
        m13.4's meter, for diagnosis), ``wb_day_wall_share`` (the walls' share of the metering frame) and
        ``wb_tint_green_residual`` (``WB_TINT_KEEP_GREEN_RESIDUAL``: the rule the gain took)."""
        stats = day_stats or {}
        day_green, source = daylight_green(stats)
        day_green = None if day_green is None else round(day_green, 6)     # the record reproduces the gain exactly
        every = green_ratio(stats.get("illuminant")) if stats.get("illuminant") else None
        keep = bool(WB_TINT_KEEP_GREEN_RESIDUAL)
        gain = view_tint_gain(anchor, day_green, residual, share, keep_green_residual=keep)
        rec["wb_day_green"] = day_green
        rec["wb_day_green_source"] = source
        rec["wb_day_green_all"] = None if every is None else round(every, 6)
        rec["wb_day_wall_share"] = stats.get("wall_frac")
        rec["wb_tint_green_residual"] = keep
        rec["wb_view_tint_gain"] = gain
        if gain == 1.0:
            return False
        rec["whitepoint"] = tinted_whitepoint(rec["whitepoint"], gain)
        return True

    def apply(self, rec: dict) -> None:
        """Set view transform, look, exposure and white balance; read back temperature and tint. Fix round after P3:
        a view with a ``wb_project_whitepoint`` records ``wb_view_shift_mired``, its white point's mired minus the
        project's (0 for a view that kept the project white point, > 0 toward the warm rig)."""
        vs = self.scene.view_settings
        vs.view_transform = VIEW_TRANSFORM
        vs.look = LOOK
        vs.exposure = float(rec["ev"])
        if rec.get("whitepoint"):
            vs.use_white_balance = True
            vs.white_balance_whitepoint = tuple(float(v) for v in rec["whitepoint"])
            rec["wb_temperature"] = round(float(vs.white_balance_temperature), 1)
            rec["wb_tint"] = round(float(vs.white_balance_tint), 2)
            project_k = (self.project or {}).get("kelvin")
            if rec.get("wb_project_whitepoint") and project_k and rec["wb_temperature"]:
                rec["wb_view_shift_mired"] = round(1e6 / float(rec["wb_temperature"]) - 1e6 / float(project_k), 2)
        else:
            vs.use_white_balance = False
            rec["wb_temperature"] = rec["wb_tint"] = None

    def lock_project_whitepoint(self, cameras: list, out_dir: Path, res: tuple[int, int], previous: dict | None) -> dict:
        """Milestone 13: the one whitepoint of the project for mode ``project`` or ``kelvin``: the previous
        manifest's ``white_balance_project`` (locked across re-renders, ``previous_whitepoint_usable``), else
        ``kelvin:K`` through Blender's conversion (``white_balance_temperature`` -> ``white_balance_whitepoint``),
        else the metered illuminant with the mood's residual. Round 3 (docs/milestone13.md §14.3): the metering is
        daylight only: every rig object is hidden (``rig_objects``), the cameras are taken in ``wb_camera_order``
        (rooms whose window faces the sun first, ``sunlit_rooms``, then the other rooms with a window,
        ``daylight_rooms``), up to ``WB_METER_MAX_CAMERAS`` daylight candidates are metered (a windowless one only
        when no daylight candidate gave light) and ``pick_wb_candidate`` keeps the daylight candidate with the most
        incident light, so the sun and not a sky-lit window sets the white. The record carries ``kelvin`` /
        ``tint`` (Blender's reading of the whitepoint), ``metered_on``, ``daylight_only``, ``tried``,
        ``candidates`` (camera, room, daylight, sunlit, incident, kelvin) and ``rig_objects_hidden``.

        Looks round L1 (13 Dec 2026): (1) the cameras are taken storey by storey, above the ground first
        (``wb_camera_order``), and metering goes on past ``WB_METER_MAX_CAMERAS`` tries until that many candidates
        qualify (at most ``WB_METER_MAX_TRIES``); a candidate with less than ``WB_MIN_INCIDENT_P50`` of light or a
        reading outside the Kelvin window of the scene's own sun (``wb_kelvin_window``) is rejected with the reason (``candidates[].rejected``), and a stored
        record that would be rejected is metered again. (2) The scene's own daylight is recorded as
        ``exterior_daylight`` (``exterior_daylight_record``: the exterior views' light, else the sun lamp's colour);
        the views under the exterior sky take it (``_view_white``), and so does the project white point when no
        interior candidate qualifies (``decision`` says which camera set it and why). Returns the record (also kept
        in ``self.project``)."""
        record: dict
        residual, _note = wb_residual(self.mood)
        # the Kelvin window follows the scene's own sun and the mood (``wb_kelvin_window``), not a fixed range
        lamp = sun_lamp_colour(self.scene)
        centre = None
        if lamp is not None and whitepoint_from(lamp[0], residual) is not None:
            centre = whitepoint_kelvin(self.scene, whitepoint_from(lamp[0], residual))[0]
        window = wb_kelvin_window(centre)
        if self.wb_mode == "kelvin":
            vs = self.scene.view_settings
            saved = (vs.use_white_balance, tuple(vs.white_balance_whitepoint))
            vs.use_white_balance = True
            vs.white_balance_temperature = float(self.wb_fixed[0])
            wp = normalise_whitepoint([float(v) for v in vs.white_balance_whitepoint])
            vs.use_white_balance, vs.white_balance_whitepoint = saved
            record = {"whitepoint": wp, "from_camera": None, "source": f"kelvin:{float(self.wb_fixed[0]):g}",
                      "residual": None, "kelvin": float(self.wb_fixed[0]), "metered_on": None, "daylight_only": False,
                      "decision": "the user's own colour temperature: every view, exterior ones too"}
        elif previous_whitepoint_usable(previous, wb_min_incident(self.sun_wm2), window):
            record = dict(previous, source=f"previous manifest ({previous.get('source')})")
            record["decision"] = (f"the stored white point ({previous.get('kelvin')} K, "
                                  f"{'metered on ' + str(previous.get('metered_on')) if previous.get('metered_on') else 'the scene' + chr(39) + 's own daylight'}"
                                  f") passes today's rule (light, {window[0]:.0f}-{window[1]:.0f} K): reused")
            day = record.get("exterior_daylight")
            if not isinstance(day, dict) or not day.get("whitepoint"):
                record["exterior_daylight"] = self.exterior_daylight(cameras, out_dir, res, residual)
        else:
            if previous and previous.get("whitepoint"):
                why_again = (f"the stored white point ({previous.get('kelvin')} K, metered on "
                             f"{previous.get('metered_on')}) failed today's rule, metered again")
            else:
                why_again = None
            min_incident = wb_min_incident(self.sun_wm2)
            daylight = daylight_rooms(self.scene)
            sunlit = sunlit_rooms(self.scene)
            interior = [o for o in cameras if o.get("wenart_camera_kind") != "exterior"]
            order = wb_camera_order([(o.name, o.get("wenart_camera_kind"), o.get("wenart_room"), camera_height(o))
                                     for o in interior], daylight, sunlit)
            by_name = {o.name: o for o in interior}
            rows: list[dict] = []
            exterior_day = self.exterior_daylight(cameras, out_dir, res, residual)
            hidden = hide_objects(rig_objects(self.scene))
            try:
                for cam_name in order:
                    cam = by_name[cam_name]
                    room = cam.get("wenart_room")
                    is_day = room is not None and str(room) in daylight
                    qualified = [r for r in rows if r["rejected"] is None]
                    if len(rows) >= WB_METER_MAX_TRIES or len(qualified) >= WB_METER_MAX_CAMERAS or (
                            not is_day and any(r["daylight"] for r in qualified)):
                        break
                    # the camera's own world (every render selects its world again, so nothing needs restoring). Fix round
                    # after P3: no room type here, so an open-air room's candidate is metered under the interior world as
                    # on P3 (its render takes the exterior world): the project white point does not move.
                    select_world(self.scene, cam)
                    meter = meter_camera(self.scene, cam, out_dir, res, self.windows, self.haze)
                    wp_c = whitepoint_from(meter["illuminant"], residual) if meter["illuminant"] else None
                    row = {"camera": cam_name, "room_id": None if room is None else str(room), "daylight": is_day,
                           "sunlit": is_day and str(room) in sunlit, "incident_p50": meter.get("incident_p50"),
                           "whitepoint": wp_c, "z": camera_height(cam),
                           "kelvin": whitepoint_kelvin(self.scene, wp_c)[0] if wp_c else None}
                    row["rejected"] = wb_candidate_verdict(row, min_incident, window)
                    rows.append(row)
            finally:
                unhide_objects(hidden)
            best = pick_wb_candidate(rows, min_incident, window)
            if best is not None:
                wp = best["whitepoint"]
                name = best["camera"]
                decision = (f"{name} (z {best['z'] if best['z'] is None else round(best['z'], 2)} m, "
                            f"{'sunlit' if best['sunlit'] else 'daylight' if best['daylight'] else 'windowless'}) gave the "
                            f"most incident light ({float(best['incident_p50']):.4g}) of {len([r for r in rows if r['rejected'] is None])} "
                            f"qualifying candidate(s) in storey order; {len([r for r in rows if r['rejected']])} rejected")
            else:
                wp = (exterior_day or {}).get("whitepoint")
                name = None
                reasons = "; ".join(f"{r['camera']}: {r['rejected']}" for r in rows if r["rejected"]) or "no interior camera"
                decision = ("no interior candidate qualified (" + reasons + "): the white point of the scene's own daylight"
                            if wp else "no interior candidate qualified and no daylight to meter: no white point")
            if why_again:
                decision = why_again + "; " + decision
            candidates = []
            for r in rows:
                c = {k: r[k] for k in ("camera", "room_id", "daylight", "sunlit")}
                c["incident_p50"] = None if r["incident_p50"] is None else round(float(r["incident_p50"]), 6)
                c["kelvin"] = r["kelvin"]
                c["z"] = None if r["z"] is None else round(float(r["z"]), 3)
                c["rejected"] = r["rejected"]
                candidates.append(c)
            if best is not None:
                source = (f"metered on {name} (daylight only: {len(hidden)} rig objects hidden; the most incident light "
                          f"of {len(rows)} candidates)")
            else:
                source = (f"the scene's own daylight ({(exterior_day or {}).get('source')}); {decision}" if wp
                          else "no light to meter")
            record = {"whitepoint": wp, "from_camera": name, "source": source,
                      "residual": residual, "metered_on": name if wp else None, "daylight_only": True,
                      "tried": [r["camera"] for r in rows], "candidates": candidates, "decision": decision,
                      "rig_objects_hidden": len(hidden), "daylight_rooms": sorted(daylight),
                      "sunlit_rooms": sorted(sunlit), "daylight_camera": bool(best and best["daylight"]),
                      "sunlit_camera": bool(best and best["sunlit"]), "exterior_daylight": exterior_day,
                      "min_incident_p50": round(min_incident, 6), "sun_wm2": self.sun_wm2,
                      "kelvin_range": list(window), "kelvin_centre": centre}
            if wp is not None:
                record["kelvin"], record["tint"] = whitepoint_kelvin(self.scene, wp)
        from wenart.schema.contracts import check_white_balance_project, enforce
        enforce(check_white_balance_project(record), "white_balance_project")
        self.project = record
        return record

    def exterior_daylight(self, cameras: list, out_dir: Path, res: tuple[int, int], residual: float) -> dict | None:
        """The scene's own daylight white point (looks round L1, ``exterior_daylight_record``): the light of up to
        ``WB_EXTERIOR_METER_MAX_CAMERAS`` exterior views metered under their own world with every rig object hidden, else
        the sun lamp's colour, else None (a scene with neither: its exterior views keep the project white point). Adds
        Blender's reading as ``kelvin`` and ``tint``."""
        ext = sorted((o for o in cameras if o.get("wenart_camera_kind") == "exterior"), key=lambda o: o.name)
        ext = ext[:WB_EXTERIOR_METER_MAX_CAMERAS]
        illuminants, names = [], []
        hidden = hide_objects(rig_objects(self.scene))
        try:
            for cam in ext:
                select_world(self.scene, cam)
                meter = meter_camera(self.scene, cam, out_dir, res, self.windows, self.haze)
                if meter.get("illuminant"):
                    illuminants.append(meter["illuminant"])
                    names.append(cam.name)
        finally:
            unhide_objects(hidden)
        lamp = sun_lamp_colour(self.scene)
        rec = exterior_daylight_record(illuminants, residual, None if lamp is None else lamp[0],
                                       None if lamp is None else lamp[1], names)
        if rec is not None:
            rec["kelvin"], rec["tint"] = whitepoint_kelvin(self.scene, rec["whitepoint"])
        return rec


def camera_height(cam) -> float | None:
    """The camera's height in the scene (m; its world position's Z), None for an object without a world matrix (the CPU
    tests' stand-ins): ``wb_camera_order`` puts the storeys above the ground first."""
    mw = getattr(cam, "matrix_world", None)
    if mw is None:
        return None
    return float(mw.translation[2])


def _own_building_objects(scene) -> list:
    """The objects of the own building's walls that carry no pass index (pure bpy read; looks round L5): kinds
    ``site.BUILDING_METER_KINDS`` with index 0. Fences, plot walls and neighbouring houses are other kinds."""
    from wenart.blender.site import BUILDING_METER_KINDS

    return [o for o in scene.objects if o.get("wenart_kind") in BUILDING_METER_KINDS and o.pass_index == 0]


def meter_camera(scene, cam, out_dir: Path, res: tuple[int, int], windows: set[int], haze=(),
                 walls: bool = False) -> dict:
    """Metering pre-render of ``cam`` (1/8 resolution, 16 samples, no denoiser,
    no adaptive sampling, diffuse light passes on), read back and measured
    with ``meter_stats``. Every changed setting is restored. Fix round after
    P4b: ``haze`` (the haze's reserved pass index) bounds the ground of an
    exterior view (``meter_stats`` ``ground_p50``). Fix round after P6a: with
    ``walls`` the stats also give the light on the wall pixels
    (``wall_illuminant``, ``wall_frac``) from the same pass's Normal."""
    import bpy

    r, c = scene.render, scene.cycles
    saved = (r.resolution_x, r.resolution_y, c.samples, c.use_denoising, c.use_adaptive_sampling, r.filepath)
    w = max(METER_MIN_RES[0], res[0] // METER_RES_DIV)
    h = max(METER_MIN_RES[1], res[1] // METER_RES_DIV)
    tmp = out_dir / f".meter_{cam.name}.exr"
    t0 = time.time()
    exterior = cam.get("wenart_camera_kind") == "exterior"
    own_walls = _own_building_objects(scene) if exterior else []
    from wenart.blender.site import BUILDING_METER_INDEX

    try:
        for o in own_walls:                  # looks round L5: the own building's walls carry a metering index for this pass only
            o.pass_index = BUILDING_METER_INDEX
        scene.camera = cam
        r.resolution_x, r.resolution_y = w, h
        c.samples, c.use_denoising, c.use_adaptive_sampling = METER_SAMPLES, False, False
        r.use_persistent_data = True
        _light_passes(scene, True)
        set_output(scene, "OPEN_EXR_MULTILAYER")
        r.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)
        channels = read_exr(tmp)
    finally:
        for o in own_walls:
            o.pass_index = 0
        _light_passes(scene, False)
        r.resolution_x, r.resolution_y, c.samples, c.use_denoising, c.use_adaptive_sampling, r.filepath = saved
        if tmp.exists():
            tmp.unlink()
    direct = find_rgb(channels, "Diffuse Direct", "DiffDir")
    indirect = find_rgb(channels, "Diffuse Indirect", "DiffInd")
    albedo = find_rgb(channels, "Diffuse Color", "DiffCol")
    index = find_channel(channels, "Object Index.X", "IndexOB.X")
    depth = find_channel(channels, "Depth.Z")
    if any(a is None for a in (direct, indirect, albedo, index, depth)):
        raise RuntimeError(f"metering EXR of {cam.name} lacks a pass: {sorted(channels)}")
    normal_z = wall_z = None
    if cam.get("wenart_camera_kind") == "exterior" or walls:
        normal = find_rgb(channels, "Normal")
        if cam.get("wenart_camera_kind") == "exterior":    # Milestone 10: meter the facades
            normal_z = None if normal is None else normal[..., 2]
        if walls:                                          # fix round after P6a: the light on the walls
            wall_z = None if normal is None else normal[..., 2]
    stats = meter_stats(direct + indirect, albedo, index, depth, windows, normal_z=normal_z, haze_indices=haze,
                        wall_normal_z=wall_z, building_indices=(BUILDING_METER_INDEX,) if own_walls else ())
    stats.update(resolution=[w, h], samples=METER_SAMPLES, seconds=round(time.time() - t0, 3))
    return stats


# --------------------------------------------------------------------------
# Hide and plug
# --------------------------------------------------------------------------

class Hider:
    """Hides objects by wenart id, plugs the holes of hidden openings and undoes both."""

    def __init__(self, scene, scene_manifest: dict | None):
        self.scene = scene
        self.manifest = scene_manifest
        self.by_id = indexed_objects(scene)
        self.hidden_objects: list = []
        self.plugs: list = []
        self.info: dict = {}

    def unknown(self, ids) -> list[str]:
        return [i for i in ids if i not in self.by_id]

    def kind_of(self, wenart_id: str) -> str | None:
        objs = self.by_id.get(wenart_id) or []
        return objs[0].get("wenart_kind") if objs else None

    def apply(self, ids: list[str], plug: bool) -> list[str]:
        """Hide ``ids``; with ``plug`` close the holes of hidden doors/windows. Returns the plugged ids."""
        plugged = []
        for wenart_id in ids:
            objs = self.by_id[wenart_id]
            for o in objs:
                if not o.hide_render:
                    o.hide_render = True
                    self.hidden_objects.append(o)
            if plug and self.kind_of(wenart_id) in ("door", "window"):
                self.info[wenart_id] = self._plug(wenart_id, objs)
                plugged.append(wenart_id)
        return plugged

    def _plug(self, wenart_id: str, objs: list) -> dict:
        from wenart.blender import common

        if self.manifest is None:
            raise RuntimeError("--plug needs scene_manifest.json next to the scene")
        objects = self.manifest.get("objects") or []
        entry = next((o for o in objects if o.get("wenart_id") == wenart_id and o.get("kind") in ("door", "window")),
                     None)
        if entry is None or not entry.get("wall_id"):
            raise RuntimeError(f"{wenart_id}: no door/window entry with a wall_id in the scene manifest")
        wall = next((o for o in objects if o.get("kind") == "wall" and o.get("wenart_id") == entry["wall_id"]), None)
        if wall is None or "start" not in wall or "thickness" not in wall:
            raise RuntimeError(f"{wenart_id}: wall {entry['wall_id']} not in the scene manifest")
        points = [tuple(o.matrix_world @ v.co) for o in objs if o.type == "MESH" for v in o.data.vertices]
        verts, faces, info = plug_box(wall, points)
        wall_ob = next((o for o in self.scene.objects if o.get("wenart_id") == wall["wenart_id"]
                        and o.get("wenart_kind") == "wall"), None)
        if wall_ob is None or not wall_ob.data.materials:
            raise RuntimeError(f"{wenart_id}: wall object {wall['wenart_id']} has no material")
        # The wall's slots, each face as the wall around the hole (wet-room tiles, exterior plaster).
        mw = wall_ob.matrix_world
        m3 = mw.to_3x3()
        wall_faces = [(tuple(m3 @ p.normal), [tuple(mw @ wall_ob.data.vertices[i].co) for i in p.vertices],
                       p.material_index) for p in wall_ob.data.polygons]
        slots = plug_face_slots(wall, verts, faces, wall_faces)
        materials = list(wall_ob.data.materials)
        slots = [s if s < len(materials) else 0 for s in slots]
        ob = common.new_mesh_object(f"plug_{wenart_id}", verts, faces, collection=self.scene.collection,
                                    wenart_id=f"plug:{wenart_id}", kind="wall", status="assumed",
                                    materials=materials, face_material_indices=slots)
        ob.pass_index = 0
        self.plugs.append(ob)
        # A plugged window lets no sky in: its portal would only waste samples.
        for o in self.scene.objects:
            if o.type == "LIGHT" and o.get("wenart_opening") == wenart_id and not o.hide_render:
                o.hide_render = True
                self.hidden_objects.append(o)
        names: dict[str, str] = {}
        for side, slot in zip(plug_face_sides(wall, verts, faces), slots):
            names.setdefault(side, materials[slot].name)
        info.update(wall_id=wall["wenart_id"], materials=names)
        return info

    def undo(self) -> None:
        from wenart.blender import common

        for ob in self.plugs:
            common.delete_object(ob)
        for o in self.hidden_objects:
            o.hide_render = False
        self.plugs, self.hidden_objects, self.info = [], [], {}


# --------------------------------------------------------------------------
# One output folder
# --------------------------------------------------------------------------

def view_walls(products: dict):
    """bool H x W: the wall pixels of a view (``views.regions`` ``struct:walls`` from the index, depth and normal
    maps), the reference of the window pull and of the interior glazing; None when the maps give none."""
    from wenart import views

    if products.get("index") is None or products.get("depth_mm") is None or products.get("normal") is None:
        return None
    return views.regions(products["index"], products["depth_mm"], products["normal"], {}).masks.get(
        views.STRUCT_WALLS)


class RenderRun:
    """Renders cameras into one folder and keeps its ``render_manifest.json``."""

    def __init__(self, ctx: "Context", out_dir: Path, cameras: list, hidden: list[str], plugged: list[str]):
        self.ctx = ctx
        self.out = out_dir
        self.out.mkdir(parents=True, exist_ok=True)
        self.cameras = cameras
        self.hidden = list(hidden)
        self.plugged = list(plugged)
        self.manifest_path = self.out / "render_manifest.json"
        self.previous = load_previous(self.manifest_path)
        self.warnings: list[str] = []
        for line in sweep_try_stashes(self.out):         # review L7 N2: a killed run's temporary try folders
            print(line, flush=True)
        if ctx.fingerprint is None:
            self.warnings.append("scene has no file on disk: no fingerprint, every camera is rendered")
        # The manifest is cumulative: entries of cameras not asked for in this run are
        # carried over (a --cameras subset must not forget the others), entries of cameras
        # that no longer exist in the scene are dropped, and each one says what it is.
        # Dropped entries are listed under dropped_stale (their files stay on disk, review L2);
        # earlier items are carried over while the camera has no entry and files of it remain.
        run_names = {o.name for o in cameras}
        self.entries: dict[str, dict] = {}
        self.dropped: dict[str, dict] = dict(load_dropped(self.manifest_path))
        self.carried = set(self.dropped)     # items of earlier runs (kept only while files remain)
        for name, entry in self.previous.items():
            if name not in ctx.camera_names:
                self.warnings.append(f"{name}: no such camera in the scene, manifest entry dropped "
                                     f"(listed under dropped_stale, files kept)")
                self.dropped[name] = stale_item(name, entry, "no such camera in the scene (a camera of an "
                                                             "earlier build or camera policy)")
                self.carried.discard(name)
                continue
            entry = {k: v for k, v in entry.items() if k != "stale_build"}
            if name not in run_names and entry.get("scene_sha256") != ctx.fingerprint:
                self.warnings.append(f"{name}: rendered from another scene build and not asked for in this run")
                # 26 Nov 2026 (audit rule R26, real10: the structure run rendered the exteriors only and the final
                # report published 29 interiors of a build three weeks older): the carried entry is marked; the report
                # leaves it out of the final views (wenart.report.final.stale_view_reason)
                if ctx.fingerprint is not None:
                    entry["stale_build"] = {"scene_sha256": entry.get("scene_sha256"),
                                            "reason": "rendered from another scene build and not rendered again in "
                                                      "this run: not a view of the current building"}
            if name not in run_names and not entry.get("render_key"):
                self.warnings.append(f"{name}: stale entry (no render_key, rendered before Milestone 5) kept; "
                                     f"re-render it")
            self.entries[name] = entry
        self.rendered = self.skipped = 0
        self.not_rendered: list[str] = []      # cameras the deadline stopped (docs/milestone6.md §5 row 12)
        # Looks round L8: the files of every dropped camera leave the renders before anything is rendered
        for name in sorted(self.dropped):
            if name not in self.entries and name not in ctx.camera_names:
                self.stash_stale(name)

    @property
    def incomplete(self) -> bool:
        return bool(self.not_rendered)

    def cut(self, cam) -> None:
        """Past the deadline: ``cam`` goes on ``not_rendered``. A carried-over entry of it that was
        rendered from another scene build is dropped (``dropped_stale``, files kept): it is not a view
        of this scene, and readers would take it for one (review L2)."""
        self.not_rendered.append(cam.name)
        entry = self.entries.get(cam.name)
        fingerprint = self.ctx.fingerprint
        if entry is None or fingerprint is None or entry.get("scene_sha256") == fingerprint:
            return
        del self.entries[cam.name]
        old = str(entry.get("scene_sha256") or "none")[:12]
        self.dropped[cam.name] = stale_item(cam.name, entry, f"not re-rendered before {DEADLINE_ENV}; the entry "
                                                             f"was rendered from another scene build ({old})")
        self.carried.discard(cam.name)
        self.stash_stale(cam.name)
        self.warnings.append(f"{cam.name}: not re-rendered before {DEADLINE_ENV}; its entry from another scene "
                             f"build was dropped (listed under dropped_stale, files moved to stale/)")

    def stash_stale(self, name: str) -> None:
        """Looks round L8: move the files of the dropped camera ``name`` into ``stale/<name>/`` (``stale.json``),
        record where they went in its ``dropped_stale`` item; nothing is deleted."""
        from wenart import stale_renders as SR

        item = self.dropped.get(name)
        if item is None:
            return
        got = SR.stash(self.out, name, reason=str(item.get("reason") or "dropped"), scene_sha256=item.get("scene_sha256"),
                       render_key=item.get("render_key"), from_run=item.get("from_run"))
        if got is not None:
            item.update(got)
            self.warnings.append(f"{name}: {len(got['files'])} file(s) of a dropped camera moved to "
                                 f"{got['stale_dir']}/ (not a view of this run)")

    def dropped_stale(self) -> list[dict]:
        """The ``dropped_stale`` list: cameras without an entry, with their files (in ``stale/<camera>/``, looks round L8)."""
        from wenart import stale_renders as SR

        out = []
        for name in sorted(self.dropped):
            if name in self.entries:
                continue                     # rendered (or reused) again in this run
            item = dict(self.dropped[name])
            item["files"] = SR.stale_files(self.out, item)
            if item["files"] or name not in self.carried:
                out.append(item)             # a carried item without files left is not stale any more
        return out

    def write_manifest(self) -> None:
        ctx = self.ctx
        args = ctx.args
        manifest = {
            "schema_version": "0.1",
            "scene": relative_posix(ctx.blend_path, self.out) if ctx.blend_path else None,
            "scene_sha256": ctx.fingerprint,
            "device": ctx.device,
            "device_requested": ctx.args.device,
            "blender_version": ctx.blender_version,
            "samples": ctx.args.samples,
            "resolution": list(ctx.res),
            "denoiser": ctx.denoiser,
            "render_code_version": RENDER_CODE_VERSION,
            "view_transform": VIEW_TRANSFORM,
            "look": LOOK,
            "exposure_mode": "from" if ctx.look.look_from is not None else ctx.look.exposure_mode,
            "exposure_target": ctx.look.target,
            "exposure_limits": list(ctx.look.limits),
            # pre-flight of P3: the floor the views were metered against (the cap stays exposure_limits[1])
            "exposure_floor": {"sun_wm2": getattr(ctx.look, "sun_wm2", None), "reference_wm2": SUN_FLOOR_REFERENCE_WM2,
                               "shift_stops": ctx.look.floor_shift, "view_limits": list(ctx.look.view_limits())},
            "white_balance_mode": "from" if ctx.look.look_from is not None else ctx.look.wb_mode,
            # Milestone 13 (docs/milestone13.md §13.2): the project whitepoint, the light variant of the build and
            # the render, the views whose metered EV passed the cap
            # looks round L1: the views that took the scene's own daylight white point are listed with the record
            "white_balance_project": None if ctx.look.project is None else dict(
                ctx.look.project, exterior_daylight_views=sorted(set(ctx.look.daylight_views))),
            "light_variant": ctx.light_variant,
            "lighting_dark": [self.entries[name]["exposure"]["lighting_dark"] for name in sorted(self.entries)
                              if (self.entries[name].get("exposure") or {}).get("lighting_dark")],
            "look_from": relative_posix(ctx.look.look_from_path, self.out) if ctx.look.look_from_path else None,
            "hidden": self.hidden,
            "plugged": self.plugged,
            "alt_look": args.alt_look or None,
            "max_bounces": args.max_bounces,
            "bounces": None if args.max_bounces is None else bounce_settings(args.max_bounces),
            # fix round after P6a: the per-sample clamps the render set (clamp_record; the defaults are Cycles' own)
            "clamp": clamp_record(getattr(args, "clamp_indirect", None)),
            "ev_offset": float(args.ev_offset or 0.0),
            "preview_quality": args.preview_quality,
            "pass_index": ctx.pass_index,
            "renders": [self.entries[name] for name in sorted(self.entries)],
            # Milestone 12 (pod P7): a --cameras re-render after an edit renders the changed rooms' views only;
            # the other views keep their files from the earlier build (not asked for in this run), listed here
            "carried_from_earlier_build": sorted(
                name for name, e in self.entries.items()
                if name not in {o.name for o in self.cameras} and e.get("scene_sha256") != ctx.fingerprint),
            "dropped_stale": self.dropped_stale(),
            "incomplete": self.incomplete,
            "not_rendered": list(self.not_rendered),
            "deadline": ctx.deadline,
            "warnings": self.warnings,
        }
        # looks round L8: the contract of the dropped cameras (no live file of a dropped camera beside the renders);
        # a problem is a warning of the manifest and a line in the log, never a stop of the render
        from wenart.schema import contracts

        manifest["warnings"] = list(self.warnings)
        for problem in contracts.check_render_stale(manifest, self.out):
            manifest["warnings"].append(f"render contract: {problem}")
            print(f"render contract: {problem}", file=sys.stderr)
        self.manifest_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")

    def files(self, cam_name: str) -> dict[str, Path]:
        o = self.out
        return {"png": o / f"{cam_name}.png", "exr": o / f"{cam_name}_passes.exr",
                "preview": o / f"{cam_name}_preview.jpg", "depth": o / f"{cam_name}_depth.png",
                "index": o / f"{cam_name}_index.png", "depth_mm": o / f"{cam_name}_depth_mm.png",
                "normal": o / f"{cam_name}_normal.png", "alt_preview": o / f"{cam_name}_alt_preview.jpg"}

    def key(self, cam) -> str:
        ctx = self.ctx
        return render_key(ctx.look.key_settings(cam.name, ctx.args.samples, ctx.res, ctx.denoiser,
                                                self.hidden, self.plugged, alt_look=ctx.args.alt_look,
                                                max_bounces=ctx.args.max_bounces,
                                                preview_quality=ctx.args.preview_quality,
                                                clamp_indirect=getattr(ctx.args, "clamp_indirect", None)))

    def check(self, cam) -> tuple[str | None, str]:
        """``(reason to render or None, render_key)``."""
        key = self.key(cam)
        f = self.files(cam.name)
        if self.ctx.args.force:
            return "--force", key
        needed = [f["png"], f["exr"], f["preview"], f["index"], f["depth_mm"], f["normal"]]
        if self.ctx.args.alt_look:
            needed.append(f["alt_preview"])
        return reuse_reason(cam.name, self.previous.get(cam.name), self.ctx.fingerprint, needed, key), key

    def reuse(self, cam, key: str) -> None:
        """Keep the files; statistics come from the EXR on disk (cheap), time and exposure from the run that made it."""
        prev = self.previous[cam.name]
        f = self.files(cam.name)
        try:
            products = pass_products(read_exr(f["exr"]), self.ctx.haze)
        except Exception as exc:  # noqa: BLE001 - fall back to the stored statistics, loudly
            products = None
            self.warnings.append(f"{cam.name}: pass readback failed ({exc}); statistics copied from the previous "
                                 f"manifest")
        entry = dict(prev)
        entry.pop("stale_build", None)          # R26: reused from this very scene: a view of the current building
        entry.update(skipped=True, scene_sha256=self.ctx.fingerprint, render_key=key,
                     preview_bytes=f["preview"].stat().st_size, hidden=self.hidden, plugged=self.plugged,
                     **camera_lens(cam))
        if self.ctx.args.alt_look:
            entry["alt_preview_bytes"] = f["alt_preview"].stat().st_size
        if products is not None and products["depth"] is not None:
            entry.update(depth=products["depth"], index_values=products["index_values"],
                         index_stats=products["index_stats"])
        self.entries[cam.name] = entry
        self.skipped += 1
        self.write_manifest()
        print(f"SKIP {cam.name} (rendered from this scene with these settings, {prev['seconds']}s) "
              f"depth={entry.get('depth')} indices={entry.get('index_values')}")

    def render(self, cam, key: str, reason: str) -> None:
        """Render one camera. Looks round L7: an exterior view that the build timed (``daylight_view_for``) is rendered under its
        own sun and sky candidate (``daylight.apply_view``); when its sky misses the sunny targets (``sunny_meter_of``) it is
        rendered again with the next candidate, at most ``daylight.MAX_TRIES`` renders. The best try (``best_try``) keeps its files
        (copied aside after the try, ``stash_try_files``) and its manifest entry: when it is not the last try they are put back
        (``restore_try_files``), no render is repeated (review L7 F7). Every try is recorded in the entry's
        ``exterior_light.daylight_applied``; the scene is restored after each render (an interior camera later in the run sees the
        build's lamp). ``RenderRun`` is this class."""
        import copy
        import shutil

        from wenart.blender import daylight as DL

        scene = self.ctx.scene
        props = {k: scene.get(k) for k in WORLD_PROPS}
        day = daylight_view_for(props, cam.get("wenart_camera_kind"), cam.name, self.ctx.look.room_type(cam))
        if not day:
            return self._render_view(cam, key, reason)
        n = max(1, min(DL.MAX_TRIES, len((day.get("sky") or {}).get("candidates") or [])))
        tries: list[dict] = []
        before = self.rendered
        warned = len(self.warnings)
        stash = self.out / TRY_STASH_DIR / f"{TRY_STASH_PREFIX}{cam.name}"       # review L7 N2: under stale/, not among the renders
        kept: dict = {}                                   # the best try so far: its entry, its warnings, its stashed files

        def attempt(k: int, why: str) -> dict:
            start = len(self.warnings)
            saved = DL.apply_view(scene, day, k)
            try:
                self._render_view(cam, key, why)
            finally:
                DL.restore_view(scene, saved)
            meter = sunny_meter_of(self.entries[cam.name])
            cand = ((day.get("sky") or {}).get("candidates") or [None] * (k + 1))[k]
            rec = {"try": len(tries) + 1, "candidate": k, "hdri": (cand or {}).get("hdri"),
                   "rotation_deg": (cand or {}).get("rotation_deg"), "meter": meter, "score": DL.meter_score(meter),
                   "measured": saved["measured"], "decided_by": "code"}
            tries.append(rec)
            if best_try(tries) is rec:                    # a new best (or the first): its files and entry stay
                stash_try_files(self.files(cam.name), stash)
                kept.update(entry=copy.deepcopy(self.entries[cam.name]), warnings=list(self.warnings[start:]), rec=rec)
            return rec

        try:
            rec = attempt(0, reason)
            k = 1
            while not rec["meter"]["ok"] and k < n:
                why = (f"daylight try {k + 1}: the sky missed the sunny targets ({tries[-1]['meter']['reason']}); next candidate "
                       f"{((day.get('sky') or {}).get('candidates') or [{}] * (k + 1))[k].get('hdri')}")
                print(f"DAYLIGHT {cam.name}: {why}", flush=True)
                rec = attempt(k, why)
                k += 1
            chosen = best_try(tries)
            if chosen is not tries[-1]:
                print(f"DAYLIGHT {cam.name}: no try met the sunny targets; the best (try {chosen['try']}) keeps its files "
                      f"(no render is repeated)", flush=True)
                restore_try_files(self.files(cam.name), stash)
                self.entries[cam.name] = kept["entry"]
            # the warnings of the kept try only (a view of four tries does not repeat its exposure warnings four times)
            self.warnings[warned:] = kept["warnings"]
        finally:
            shutil.rmtree(stash, ignore_errors=True)
        entry = self.entries[cam.name]
        light = entry.get("exterior_light")
        if isinstance(light, dict):
            light["daylight_applied"] = {"candidate": chosen["candidate"], "hdri": chosen["hdri"], "rotation_deg": chosen["rotation_deg"],
                                         "measured": chosen["measured"], "meter": chosen["meter"], "tries": tries, "chosen_try": chosen["try"],
                                         "max_tries": DL.MAX_TRIES, "decided_by": "code", "inferred": True}
            from wenart.schema.contracts import check_daylight_applied

            for problem in check_daylight_applied(light["daylight_applied"]):       # a bookkeeping slip must not cost the render run
                self.warnings.append(f"{cam.name}: {problem}")
        self.rendered = before + 1                       # one view, however many tries
        self.write_manifest()

    def _render_view(self, cam, key: str, reason: str) -> None:
        import bpy

        ctx = self.ctx
        f = self.files(cam.name)
        if f["png"].exists():
            print(f"RERENDER {cam.name}: {reason}")
        scene = ctx.scene
        scene.camera = cam
        # Milestone 11 E13: the exterior views under the physical sky; fix round after P3: the open-air rooms too
        room_type = ctx.look.room_type(cam)
        world = select_world(scene, cam, room_type)
        props = {k: scene.get(k) for k in WORLD_PROPS}
        under_sky = under_exterior_sky(props, cam.get("wenart_camera_kind"), room_type)
        # fix round part 2 (17 Oct 2026): an open-air view under the exterior world meters and renders with the
        # exterior clip range (view_clip_end); the build's clip end is back on the camera after the render
        clip, built_end = set_view_clip(cam, props, room_type)
        # fix round after P4a (17 Oct 2026): a view under the interior world sees the outside without the haze (the
        # camera's rays through the windows; haze_hidden_for); metering and lighting are unchanged
        haze_hidden = haze_hidden_for(props, cam.get("wenart_camera_kind"), room_type) if ctx.haze_objects else None
        haze_saved = hide_haze_from_view(ctx.haze_objects) if haze_hidden else []
        try:
            look = ctx.look.decide(cam, self.out, ctx.res)
            ctx.look.apply(look)
            set_output(scene, "OPEN_EXR_MULTILAYER")
            scene.render.filepath = str(f["exr"])
            t0 = time.time()
            bpy.ops.render.render(write_still=True)
            seconds = time.time() - t0
        finally:
            cam.data.clip_end = built_end
            restore_haze(haze_saved)
        result = bpy.data.images.get("Render Result")
        set_output(scene, "PNG")
        result.save_render(str(f["png"]), scene=scene)
        channels = read_exr(f["exr"])
        products = pass_products(channels, ctx.haze)
        if products["index"] is None or products["depth_mm"] is None or products["normal"] is None:
            raise RuntimeError(f"{cam.name}: the EXR lacks the index, depth or normal pass")
        quality = ctx.args.preview_quality
        main_img = read_display_png(f["png"])
        # fix round after P4b: the walls of the window pull and of the interior glazing, measured once (only for a view
        # with a window in it)
        walls = view_walls(products) if set(products["index_values"]) & set(ctx.windows) else None
        saves = {}                       # pass before P5: the EV - k saves, shared by the window and interior pulls
        pull, weights, final = self.window_pull(cam, look, result, main_img, channels, products, walls, saves)
        # pass before P5 (17 Oct 2026): the interior glazing's panes, pulled only when they clip (interior_pull)
        ipull, iweights, ifinal = self.interior_pull(cam, look, result, final if final is not None else main_img,
                                                     channels, products, walls, saves)
        if ifinal is not None:
            final = ifinal
        saves.clear()
        sky = sky_weights = None
        if under_sky:
            # fix round after P3: the sky of a view under the exterior world (the panes and the sky never overlap:
            # a pane is a surface hit, the sky none)
            sky, sky_weights, sky_img = self.sky_pull(cam, look, result, final if final is not None else main_img,
                                                      channels)
            if sky_img is not None:
                final = sky_img
        # fix round after P4b: the interior glazing in view against the room's walls, as written (pass before P5: with
        # its clip as written and the interior pull's record)
        glazing = self.interior_glazing(final if final is not None else main_img, channels, products, walls, ipull)
        # fix round after P4b: an exterior view's lawn as written (the GPU pin of its saturation)
        lawn = self.lawn(cam, final if final is not None else main_img, channels)
        if final is not None:
            write_png(f["png"], final, DISPLAY_PNG_LEVEL)    # the pulled panes and sky, everything else as saved
            preview_bytes = encode_preview(scene, f["png"], f["preview"], quality)
        else:
            preview_bytes = save_preview(scene, result, f["preview"], quality)
        pulls = [(int(p["k"]), w) for p, w in ((pull, weights), (ipull, iweights), (sky, sky_weights))
                 if p and w is not None]
        alt_bytes = self.alt_preview(cam, look, result, pulls, f["alt_preview"]) if ctx.args.alt_look else None
        write_png(f["index"], products["index"])
        write_png(f["depth_mm"], products["depth_mm"])
        write_png(f["normal"], products["normal"])
        if products["depth_legacy"] is not None:
            write_png(f["depth"], products["depth_legacy"])
        look["window_clip_frac"] = window_clip_frac(final if final is not None else read_display_png(f["png"]),
                                                    products["index"], ctx.windows)
        if look["at_limit"]:
            self.warnings.append(f"{cam.name}: exposure at the limit ({look['ev_raw']:+.2f} EV wanted, "
                                 f"{look['ev']:+.2f} used)")
        if look.get("lighting_dark"):
            self.warnings.append(f"{cam.name}: {LIGHTING_DARK_CHECK} ({look['lighting_dark']['severity']}): "
                                 f"{look['lighting_dark']['message']}")
        for note in look["notes"]:
            self.warnings.append(f"{cam.name}: {note}")
        self.entries[cam.name] = {
            "camera": cam.name, "room_id": cam.get("wenart_room"), "level_id": cam.get("wenart_level"),
            **camera_lens(cam),
            "lighting_dark": look.get("lighting_dark"),
            "sun_hidden": sun_hidden_for(props, cam.get("wenart_camera_kind"), room_type),
            # fix round after P3: the room type the world was chosen by, and the sky pull of a view under the sky
            "room_type": room_type, "open_air": open_air(room_type), "sky_pull": sky,
            "clip": clip,                   # fix round part 2: the clip range the view was rendered with
            "haze_hidden": haze_hidden,     # fix round after P4a: haze hidden from the camera's rays (None: no haze)
            "vram_mib": vram_used_mib() if ctx.device != "CPU" else None,
            "png": f["png"].name, "exr": f["exr"].name, "preview": f["preview"].name,
            "depth_png": f["depth"].name if f["depth"].exists() else None, "index_png": f["index"].name,
            "files": {"index": f["index"].name, "depth_mm": f["depth_mm"].name, "normal": f["normal"].name,
                      "depth": f["depth"].name if f["depth"].exists() else None},
            "preview_bytes": preview_bytes, "seconds": round(seconds, 2), "samples": ctx.args.samples,
            "resolution": list(ctx.res), "depth": products["depth"], "index_values": products["index_values"],
            "index_stats": products["index_stats"], "skipped": False, "scene_sha256": ctx.fingerprint,
            "render_key": key, "exposure": look, "hidden": self.hidden, "plugged": self.plugged,
            "window_pull": pull,
            "interior_glazing": glazing,    # fix round after P4b: the panes of the windows between two rooms
            "lawn": lawn,                   # fix round after P4b: an exterior view's lawn (lawn_mask), else None
            "alt_preview": f["alt_preview"].name if alt_bytes is not None else None,
            "alt_preview_bytes": alt_bytes,
            "world": world,
            "exterior_sky": exterior_sky_for(props, cam.get("wenart_camera_kind"), room_type),   # 2 Nov 2026
            "exterior_light": exterior_light_for(props, cam.get("wenart_camera_kind"), cam.name, room_type),   # 14 Dec 2026 (L5)
        }
        self.rendered += 1
        self.write_manifest()   # after every camera: a killed run keeps what it rendered
        pull_text = "none" if pull is None else f"{pull['ev']:+g}EV clip {pull['clip_before']}->{pull['clip_after']}"
        sky_text = "none" if sky is None else f"k={sky['k']} sat {sky['saturation_before']}->{sky['saturation_after']}"
        ipull_text = "none" if ipull is None else f"k={ipull['k']} clip {ipull['clip_before']}->{ipull['clip_after']}"
        print(f"RENDERED {cam.name} in {seconds:.1f}s ev={look['ev']:+.3f} wb={look['wb_temperature']} "
              f"rig_share={look.get('wb_rig_share')} meter={look['meter_seconds']}s pull={pull_text} "
              f"interior_pull={ipull_text} sky={sky_text} "
              f"world={world} depth={products['depth']} indices={products['index_values']}")

    def window_pull(self, cam, look: dict, result, main, channels: dict, products: dict, walls=None,
                    saves: dict | None = None):
        """``(record, weights, final)`` of the window pull of one camera
        (module docstring): ``record`` None when no pane is in view (or the EXR
        has no Diffuse Color pass), ``final`` None when no k was chosen (the
        PNG stays as saved). Fix round after P4b (17 Oct 2026): the panes of the
        interior glazing (``Context.interior_windows``) are not in the mask
        (``interior_pane_px`` counts them; ``interior_pull`` pulls them only
        when they clip, ``interior_glazing`` records them), the k follows
        ``choose_pull``'s rules (an unclipped k with the panes slightly darker
        than the walls before a clipped one) and the search stops at
        ``pull_search_done``. ``walls`` = the view's wall mask when the caller
        has it (``view_walls``). Pass before P5 (17 Oct 2026): ``choose_pull``
        gets the as-rendered pane median and p90 (``pull_needed``), and the
        EV - k saves go into ``saves`` (``{k: image}``) for ``interior_pull``."""
        import numpy as np

        albedo = find_rgb(channels, "Diffuse Color", "DiffCol")
        if albedo is None:
            self.warnings.append(f"{cam.name}: the EXR has no Diffuse Color pass: no window pull")
            return None, None, None
        interior = set(getattr(self.ctx, "interior_windows", None) or ())
        mask = pane_mask(products["index"], albedo, set(self.ctx.windows) - interior)
        if not mask.any():
            return None, None, None
        t0 = time.time()
        if walls is None:
            walls = view_walls(products)
        wall_median = masked_median(main, walls) if walls is not None and walls.any() else None
        tmp = self.out / f".pull_{cam.name}.png"
        candidates, images = [], {} if saves is None else saves
        for k in PULL_STEPS:
            img = images.get(k)
            if img is None:
                img = save_display(self.ctx.scene, result, tmp, float(look["ev"]) - k, look=LOOK)
            cand = {"k": k, "clip": clip_share(img, mask), "median": masked_median(img, mask),
                    "p90": masked_percentile(img, mask, 90.0)}
            candidates.append(cand)
            images[k] = img
            if pull_search_done(cand, wall_median):
                break                    # the smallest k of its rule, or darker than the walls allow
        clip_before = clip_share(main, mask)
        pane_median, pane_p90 = masked_median(main, mask), masked_percentile(main, mask, 90.0)
        # pass before P5: the as-rendered panes tell choose_pull whether they need a pull at all (pull_needed)
        k, rule = choose_pull(candidates, wall_median, clip_before=clip_before, pane_median=pane_median,
                              pane_p90=pane_p90)
        record = {"ev": -float(k) if k else 0.0, "k": k, "pane_ev": round(float(look["ev"]) - k, 6),
                  "clip_before": clip_before, "clip_after": clip_before, "pane_px": int(np.count_nonzero(mask)),
                  "pane_median": round(pane_median, 4),
                  "pane_p90": round(pane_p90, 4),
                  # fix round after P4a: the panes' median saturation (P4a's grey cards 0.00-0.07, M11's sky 0.13-0.25)
                  "pane_saturation": round(masked_saturation(main, mask), 4),
                  "wall_median": None if wall_median is None else round(wall_median, 4), "rule": rule,
                  # fix round after P4b: the interior glazing's panes left out of the pull
                  "interior_pane_px": int(np.count_nonzero(pane_mask(products["index"], albedo, interior)))
                  if interior else 0,
                  "targets": {"p90_max": PULL_P90_MAX, "median_target": PULL_MEDIAN_TARGET, "max_clip": PULL_MAX_CLIP,
                              "wall_ratio_min": PULL_WALL_RATIO_MIN},
                  "tried": [{"k": c["k"], "clip": c["clip"], "median": round(c["median"], 4),
                             "p90": round(c["p90"], 4)} for c in candidates]}
        if k == 0:
            record["seconds"] = round(time.time() - t0, 3)
            return record, None, None
        weights = feather_weights(mask)
        final = blend_pull(main, images[k], weights)
        record["clip_after"] = clip_share(final, mask)
        record["pane_median_after"] = round(masked_median(final, mask), 4)
        record["pane_p90_after"] = round(masked_percentile(final, mask, 90.0), 4)
        record["pane_saturation_after"] = round(masked_saturation(final, mask), 4)
        record["seconds"] = round(time.time() - t0, 3)
        return record, weights, final

    def lawn(self, cam, image, channels: dict) -> dict | None:
        """The ``lawn`` record of an exterior view (fix round after P4b; ``lawn_mask``, ``lawn_record``) measured on
        the image as written; None for the other views or without the Diffuse Color, Normal or depth pass."""
        if cam.get("wenart_camera_kind") != "exterior":
            return None
        albedo = find_rgb(channels, "Diffuse Color", "DiffCol")
        normal = find_rgb(channels, "Normal")
        depth = find_channel(channels, "Depth.Z")
        if albedo is None or normal is None or depth is None:
            return None
        index = find_channel(channels, "Object Index.X", "IndexOB.X")
        return lawn_record(image, lawn_mask(albedo, normal, depth, index, self.ctx.haze))

    def interior_pull(self, cam, look: dict, result, main, channels: dict, products: dict, walls=None,
                      saves: dict | None = None):
        """``(record, weights, final)`` of the pull of the interior glazing's panes (pass before P5, 17 Oct 2026;
        ``choose_interior_pull``): ``record`` None without interior panes in view, ``final`` None when no k is chosen.
        Only clipped interior panes are pulled (``clip_before`` over ``PULL_MAX_CLIP``), by the smallest k that
        unclips them while they stay at least ``PULL_WALL_RATIO_MIN`` of the wall median; unclipped ones keep the
        neighbouring room at the view's exposure (the fix round after P4b). ``main`` is the image after the window
        pull (its mask never touches the interior panes); ``saves`` = ``{k: EV - k save}`` shared with
        ``window_pull``, so a k it saved is not saved again. Why: P4b real03's giris_holu_1 / 2 / 3_1 see only an
        interior window that looks through a daylit room to the sunlit outside (8-13 % clipped panes)."""
        import numpy as np

        mask = interior_pane_mask(channels, products, getattr(self.ctx, "interior_windows", None))
        if mask is None or not mask.any():
            return None, None, None
        t0 = time.time()
        if walls is None:
            walls = view_walls(products)
        wall_median = masked_median(main, walls) if walls is not None and walls.any() else None
        clip_before = clip_share(main, mask)
        images = {} if saves is None else saves
        candidates = []
        if clip_before is not None and clip_before > PULL_MAX_CLIP:
            tmp = self.out / f".ipull_{cam.name}.png"
            for k in PULL_STEPS:
                img = images.get(k)
                if img is None:
                    img = save_display(self.ctx.scene, result, tmp, float(look["ev"]) - k, look=LOOK)
                    images[k] = img
                cand = {"k": k, "clip": clip_share(img, mask), "median": masked_median(img, mask)}
                candidates.append(cand)
                if interior_pull_search_done(cand, wall_median):
                    break                # unclipped, or darker than the walls allow
        k, rule = choose_interior_pull(candidates, wall_median, clip_before)
        record = {"ev": -float(k) if k else 0.0, "k": k, "pane_ev": round(float(look["ev"]) - k, 6),
                  "clip_before": clip_before, "clip_after": clip_before, "pane_px": int(np.count_nonzero(mask)),
                  "pane_median": round(masked_median(main, mask), 4),
                  "wall_median": None if wall_median is None else round(wall_median, 4), "rule": rule,
                  "targets": {"max_clip": PULL_MAX_CLIP, "wall_ratio_min": PULL_WALL_RATIO_MIN},
                  "tried": [{"k": c["k"], "clip": c["clip"], "median": round(c["median"], 4)} for c in candidates]}
        if k == 0:
            record["seconds"] = round(time.time() - t0, 3)
            return record, None, None
        weights = feather_weights(mask)
        final = blend_pull(main, images[k], weights)
        record["clip_after"] = clip_share(final, mask)
        record["pane_median_after"] = round(masked_median(final, mask), 4)
        record["seconds"] = round(time.time() - t0, 3)
        return record, weights, final

    def interior_glazing(self, image, channels: dict, products: dict, walls=None, pull: dict | None = None) \
            -> dict | None:
        """The ``interior_glazing`` record of a view (fix round after P4b, ``interior_glazing_record``): the glass
        pixels of the interior windows in view (``interior_pane_mask``) against the camera room's walls, measured on
        the image as written. None without interior glazing in view or without a Diffuse Color pass. Pass before P5
        (17 Oct 2026): the record adds the panes' ``clip`` as written and ``pull``, the ``interior_pull`` record."""
        import numpy as np

        pane = interior_pane_mask(channels, products, getattr(self.ctx, "interior_windows", None))
        if pane is None or not pane.any():
            return None
        if walls is None:
            walls = view_walls(products)
        by_index = {int(v): k for k, v in (getattr(self.ctx, "pass_index", None) or {}).items()}
        seen = {int(v) for v in np.unique(np.asarray(products["index"])[pane])}
        return interior_glazing_record(image, pane, walls, [by_index.get(i, str(i)) for i in sorted(seen)], pull)

    def sky_pull(self, cam, look: dict, result, main, channels: dict):
        """``(record, weights, final)`` of the sky pull of a view under the exterior sky (fix round after P3, module
        docstring; ``choose_sky_pull``): ``record`` None when the depth pass is missing or the sky covers less than
        ``SKY_PULL_MIN_SHARE`` of the frame, ``final`` None when no k is chosen. ``main`` is the display image after
        the window pull; only sky pixels change (feathered inwards like the panes). Fix round part 3: the sky is
        ``sky_mask`` with the haze shell (``haze_sky``; ``haze_px`` of them) and the record says its
        ``full_weight_share``. Fix round after P4a (17 Oct 2026): the blend weights are the sky's coverage on the mask
        and a ring of ``SKY_RING_PX`` outside it (``sky_pull_weights``: no white rims round the silhouettes; only the
        mask and the ring change), ``ring_px`` counts the ring pixels that got part of the pull, ``full_weight_share``
        stays the feather's (the coherence of the mask, as the GPU check reads it) and ``sun_offset_deg`` /
        ``into_sun`` say whether the view looks into the sun (``sun_offset_deg``, ``SKY_INTO_SUN_DEG``). Fix round
        after P6a (22 Oct 2026): a save qualifies only with its median at least ``SKY_PULL_MEDIAN_MIN``
        (``sky_pull_candidate_ok``), the search ends at the first save under it, and ``targets`` carries
        ``median_min``."""
        import numpy as np

        depth = find_channel(channels, "Depth.Z")
        if depth is None:
            self.warnings.append(f"{cam.name}: the EXR has no depth pass: no sky pull")
            return None, None, None
        # fix round part 3: the haze shell with nothing behind it is sky (the depth alone marked a random half of it)
        index = find_channel(channels, "Object Index.X", "IndexOB.X")
        normal = find_rgb(channels, "Normal")
        haze = haze_sky(depth, index, normal, self.ctx.haze)
        mask = sky_mask(depth) | haze
        share = float(mask.mean()) if mask.size else 0.0
        if share < SKY_PULL_MIN_SHARE:
            return None, None, None
        t0 = time.time()
        before = {"median": masked_median(main, mask), "saturation": masked_saturation(main, mask)}
        tmp = self.out / f".sky_{cam.name}.png"
        candidates, images = [], {}
        if not sky_pull_qualifies(before):
            for k in SKY_PULL_STEPS:
                img = save_display(self.ctx.scene, result, tmp, float(look["ev"]) - k, look=LOOK)
                cand = {"k": k, "median": masked_median(img, mask), "saturation": masked_saturation(img, mask)}
                candidates.append(cand)
                images[k] = img
                # the smallest qualifying k; fix round after P6a: a save under the median floor ends the search (a
                # deeper k is only darker)
                if sky_pull_candidate_ok(cand) or cand["median"] < SKY_PULL_MEDIAN_MIN:
                    break
        k, rule = choose_sky_pull(before, candidates)
        weights, ring = sky_pull_weights(mask, normal, SKY_RING_PX, SKY_REF_PX, depth, index, self.ctx.haze)
        # lead decision (4) of 17 Oct 2026: real02's assumed north stays; the views into the sun are only listed (the
        # report's into_sun_views), never pinned or turned
        offset = sun_offset_deg(camera_forward(cam), None if self.ctx.scene is None else sun_travel(self.ctx.scene))
        into_sun = offset is not None and offset <= SKY_INTO_SUN_DEG
        if k == 0 and into_sun and candidates:
            rule += f" (the view looks into the sun: {offset:g} degrees off its azimuth)"
        record = {"ev": -float(k) if k else 0.0, "k": k, "sky_ev": round(float(look["ev"]) - k, 6),
                  "sky_px": int(np.count_nonzero(mask)), "sky_share": round(share, 4),
                  "haze_px": int(np.count_nonzero(haze)),
                  "full_weight_share": full_weight_share(mask, feather_weights(mask)),
                  "ring_px": int(np.count_nonzero(ring & (weights > 0.0))),
                  "sun_offset_deg": offset, "into_sun": into_sun,
                  "median_before": round(before["median"], 4), "saturation_before": round(before["saturation"], 4),
                  "median_after": round(before["median"], 4), "saturation_after": round(before["saturation"], 4),
                  "rule": rule, "targets": {"median_max": SKY_PULL_MEDIAN_MAX, "saturation_min": SKY_PULL_SAT_MIN,
                                            "median_target": SKY_PULL_MEDIAN_TARGET,
                                            "saturation_near": SKY_PULL_SAT_NEAR, "ring_px": SKY_RING_PX,
                                            "median_min": SKY_PULL_MEDIAN_MIN},     # fix round after P6a
                  "tried": [{"k": c["k"], "median": round(c["median"], 4), "saturation": round(c["saturation"], 4)}
                            for c in candidates]}
        if k == 0:
            record["seconds"] = round(time.time() - t0, 3)
            return record, None, None
        final = blend_pull(main, images[k], weights)
        record["median_after"] = round(masked_median(final, mask), 4)
        record["saturation_after"] = round(masked_saturation(final, mask), 4)
        # fix round after P5: the fringe dots of the blended sky's edge (sky_edge_dots), for the GPU check
        record["edge_dot_px"], record["edge_px"] = sky_edge_dots(final, mask, weights, ring)
        record["seconds"] = round(time.time() - t0, 3)
        return record, weights, final

    def alt_preview(self, cam, look: dict, result, pulls: list, path: Path) -> int:
        """``<cam>_alt_preview.jpg``: the Render Result with ``--alt-look`` at the
        camera's EV; with a window pull the alt look is also saved at EV - k
        (the main image's k) and blended with the main image's weights. Fix round after P3: ``pulls`` =
        ``[(k, weights)]`` of every pull the main image got (the panes, the sky), blended in that order."""
        scene, quality = self.ctx.scene, self.ctx.args.preview_quality
        alt = self.ctx.args.alt_look
        if not pulls:
            vs = scene.view_settings
            saved = (vs.look, vs.exposure)
            try:
                vs.look, vs.exposure = alt, float(look["ev"])
                return save_preview(scene, result, path, quality)
            finally:
                vs.look, vs.exposure = saved
        tmp = self.out / f".alt_{cam.name}.png"
        image = save_display(scene, result, tmp, float(look["ev"]), look=alt)
        for k, weights in pulls:
            pulled = save_display(scene, result, tmp, float(look["ev"]) - int(k), look=alt)
            image = blend_pull(image, pulled, weights)
        try:
            write_png(tmp, image, DISPLAY_PNG_LEVEL)
            return encode_preview(scene, tmp, path, quality)
        finally:
            tmp.unlink(missing_ok=True)


class Context:
    """What every output folder of one Blender process shares."""

    def __init__(self, scene, args, device, denoiser, res, look: Look, camera_names: set[str],
                 deadline: float | None = None, scene_manifest: dict | None = None):
        import bpy

        self.scene = scene
        self.args = args
        self.device = device
        self.denoiser = denoiser
        self.res = res
        self.look = look
        self.camera_names = camera_names
        self.deadline = deadline
        self.blend_path = bpy.data.filepath or None
        self.fingerprint = scene_fingerprint(bpy.data.filepath)
        self.blender_version = bpy.app.version_string
        # fix round part 3: the haze's reserved index (main reserved it already; idempotent), kept out of the table
        self.haze = reserve_haze_index(scene)
        reserve_terrain_index(scene)                   # looks round L1 (review pass 2): idempotent, as the haze's
        # fix round after P4a: the haze objects a view under the interior world hides from its camera rays
        self.haze_objects = [o for o in scene.objects if is_haze(o)]
        self.pass_index = pass_index_table(scene)
        self.windows = window_indices(scene)
        # fix round after P4b: the pass indices of the interior glazing (windows between two indoor rooms of the
        # scene manifest, interior_window_ids): never pulled, recorded as interior_glazing
        self.interior_windows = interior_window_indices(
            [(o.get("wenart_id"), int(o.pass_index)) for o in scene.objects
             if o.pass_index > 0 and o.get("wenart_kind") == "window"], scene_manifest)
        # Milestone 13: the variant the render runs under (the build's is in the scene, wenart_light_variant)
        self.light_variant = {"render": look.variant, "build": scene.get("wenart_light_variant") or None}


def _load_scene_manifest() -> dict | None:
    import bpy

    if not bpy.data.filepath:
        return None
    path = Path(bpy.data.filepath).parent / "scene_manifest.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    import bpy

    args = parse_args(argv)
    out = Path(args.out)
    try:
        width, height = (int(v) for v in args.res.lower().split("x"))
        parse_exposure(args.exposure)      # bad look flags fail before any work
        if not (math.isfinite(args.exposure_target) and args.exposure_target > 0):
            raise UsageError(f"--exposure-target must be a positive number, not {args.exposure_target}")
        parse_white_balance(args.white_balance)
        sets = group_hide_sets(parse_hide_sets(args.hide_sets)) if args.hide_sets else None
        hide_ids = parse_ids(args.hide)
        if sets is not None and (hide_ids or args.plug):
            raise UsageError("--hide-sets cannot be combined with --hide / --plug")
        if args.plug and not hide_ids and sets is None:
            raise UsageError("--plug needs --hide")
        check_control_flags(args)
    except (UsageError, ValueError) as exc:
        print(f"usage error: {exc}")
        return 2
    scene = bpy.context.scene
    if args.alt_look:
        # The look list depends on the view transform (AgX here); an unknown name raises TypeError.
        scene.view_settings.view_transform = VIEW_TRANSFORM
        try:
            scene.view_settings.look = args.alt_look
        except TypeError:
            print(f"usage error: --alt-look {args.alt_look!r} is not a look of {VIEW_TRANSFORM}")
            return 2
        finally:
            scene.view_settings.look = LOOK
    deadline, deadline_note = deadline_from_env()
    if deadline_note:
        print(f"WARNING: {deadline_note}")

    all_cameras = sorted((o for o in scene.objects if o.type == "CAMERA" and o.get("wenart_kind") == "camera"),
                         key=lambda o: o.name)
    by_name = {o.name: o for o in all_cameras}
    if sets is not None:
        missing = sorted({c for s in sets for c in s["cameras"]} - set(by_name))
        cameras = [by_name[c] for c in dict.fromkeys(c for s in sets for c in s["cameras"]) if c in by_name]
    elif args.cameras != "all":
        wanted = [c for c in args.cameras.split(",") if c]
        missing = sorted(set(wanted) - set(by_name))
        cameras = [o for o in all_cameras if o.name in set(wanted)]
    else:
        missing, cameras = [], all_cameras
    if missing:
        print(f"unknown cameras: {missing}")
        return 2
    if not cameras:
        print("no cameras to render")
        return 2

    # fix round part 3 (17 Oct 2026): the haze shell under its reserved index before any render (the sky mask)
    haze = reserve_haze_index(scene)
    reserve_terrain_index(scene)           # looks round L1 (review pass 2): the terrain's reserved index (a lawn bank is found by it)
    if haze:
        print(f"HAZE pass index {sorted(haze)}: the haze shell with nothing behind it is sky in the sky pull")
    hider = Hider(scene, _load_scene_manifest())
    asked = hide_ids + [i for s in (sets or []) for i in s["ids"]]
    unknown = hider.unknown(asked)
    if unknown:
        print(f"unknown id: {sorted(set(unknown))} (no object with a pass index carries it)")
        return 2
    if (args.plug or any(s["plug"] for s in sets or [])) and hider.manifest is None:
        print("--plug needs scene_manifest.json next to the scene file")
        return 2

    look_from = None
    look_from_path = None
    if args.look_from:
        look_from_path = Path(args.look_from)
        if not look_from_path.is_file():
            print(f"--look-from {look_from_path} does not exist")
            return 2
        source = load_previous(look_from_path)
        look_from, bad = {}, []
        for cam in cameras:
            values = look_from_values(source.get(cam.name))
            if values is None:
                bad.append(cam.name)
            else:
                look_from[cam.name] = values
        if bad:
            print(f"--look-from {look_from_path}: no exposure record for camera(s) {sorted(set(bad))}")
            return 2

    device = configure_device(scene, args.device)
    denoiser = configure_render(scene, args.samples, (width, height), device, not args.no_denoise, args.max_bounces,
                                args.clamp_indirect)
    scene.view_settings.view_transform = VIEW_TRANSFORM
    scene.view_settings.look = LOOK
    mood = scene.get("wenart_mood") or None
    windows = window_indices(scene)
    # Milestone 13: the EV limits of this run from the light variant (the A/B's m11 keeps the Milestone 11 limits).
    try:
        from wenart.blender.lighting import light_levers
        levers = light_levers()
    except ValueError as exc:
        print(f"usage error: {exc}")
        return 2
    look = Look(scene, args, mood, windows, look_from, look_from_path, limits=exposure_limits_for(levers))
    look.variant = levers["variant"]
    # fix round after P3: the room types of the scene manifest, for cameras built without wenart_room_type
    look.room_types = room_types_from_manifest(hider.manifest)
    # fix round after P4b: the haze's reserved index bounds the ground an exterior view is capped by (ground_p50)
    look.haze = set(haze)
    # pre-flight of P3: the EV floor follows the built scene's sun lamp (sun_floor_shift; 0 under the M11 sun)
    look.sun_wm2 = scene_sun_wm2(scene)
    look.floor_shift = sun_floor_shift(look.sun_wm2)
    if look.wb_mode in ("project", "kelvin") and look_from is None:
        # One whitepoint for the project: the previous manifest's (if metered on daylight), else metered once on
        # daylight (round 3: rig hidden, a camera of a room with a window first).
        previous = load_project_whitepoint(out / "render_manifest.json") if sets is None else None
        record = look.lock_project_whitepoint(all_cameras, out, (width, height), previous)
        print(f"WHITE_BALANCE project: {record['source']} whitepoint={record['whitepoint']}")
    ctx = Context(scene, args, device, denoiser, (width, height), look, set(by_name), deadline, hider.manifest)
    if ctx.interior_windows:
        print(f"INTERIOR_GLAZING {len(ctx.interior_windows)} window pass indices between two rooms: left out of the "
              f"window pull, pulled only where their panes clip (interior_pull; recorded as interior_glazing)")
    print(f"LIGHT_VARIANT render={levers['variant'] or 'none'} build={scene.get('wenart_light_variant') or 'none'} "
          f"ev_limits={list(look.limits)} view_limits={list(look.view_limits())} sun_wm2={look.sun_wm2}")
    if mood is None:
        print("WARNING: scene has no wenart_mood (built before Milestone 5): white-balance residual 0")

    if sets is None:
        # One hide for the whole run (the scene file is never saved, nothing to undo).
        plugged = hider.apply(hide_ids, args.plug) if hide_ids else []
        runs = [(RenderRun(ctx, out, cameras, hide_ids, plugged), None)]
    else:
        # Per set: reuse check, then hide -> plug -> render -> undo (only when it renders).
        runs = []
        for s in sets:
            plugged = [i for i in s["ids"] if s["plug"] and hider.kind_of(i) in ("door", "window")]
            runs.append((RenderRun(ctx, out / s["dir"], [by_name[c] for c in s["cameras"]], s["ids"], plugged), s))

    total = {"rendered": 0, "skipped": 0, "not_rendered": 0}
    for run, hide_set in runs:
        run.write_manifest()
        for cam in run.cameras:
            reason, key = run.check(cam)
            if reason is None:
                run.reuse(cam, key)
                continue
            if deadline_passed(deadline):
                # Past the deadline: no new camera (docs/milestone6.md §5 row 12); reusable ones still count.
                run.cut(cam)
                continue
            if hide_set is not None:
                hider.apply(hide_set["ids"], hide_set["plug"])
            try:
                run.render(cam, key, reason)
            finally:
                if hide_set is not None:
                    hider.undo()
        if run.incomplete:
            run.warnings.append(f"{DEADLINE_ENV} passed: {len(run.not_rendered)} camera(s) not rendered")
            run.write_manifest()
        total["rendered"] += run.rendered
        total["skipped"] += run.skipped
        total["not_rendered"] += len(run.not_rendered)
        print(f"RENDER_DONE {run.out} cameras={len(run.cameras)} rendered={run.rendered} skipped={run.skipped} "
              f"not_rendered={len(run.not_rendered)} listed={len(run.entries)} device={device} hidden={run.hidden} "
              f"plugged={run.plugged}")
    if sets is not None:
        print(f"HIDE_SETS_DONE sets={len(sets)} rendered={total['rendered']} skipped={total['skipped']} "
              f"not_rendered={total['not_rendered']}")
    if total["not_rendered"]:
        print(f"RENDER_INCOMPLETE {total['not_rendered']} camera(s) not rendered: {DEADLINE_ENV} passed")
        return EXIT_INCOMPLETE
    return 0


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    code = main(argv)
    if code:
        sys.exit(code)
