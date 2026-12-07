# Synthetic test projects (Milestone 2 §1, Milestone 6 §3, Milestone 7 §5.2)

Six generated projects with known ground truth, used to test the vector path
(`wenart/ingest`), the raster bake-off (`wenart/recognition`) and, from
Milestone 6, the one-command full runs (`wenart/run`): synthetic-01..03 were made
in Milestone 2, synthetic-04 and synthetic-05 in Milestone 6 (docs/milestone6.md §3),
synthetic-06 (a DWG drawn the way real CAD offices draw) in Milestone 7
(docs/milestone7.md §5.2, section [synthetic-06](#synthetic-06-the-cad-project) below).

```
python -m wenart.synthetic.generate --out projects --results results/synthetic
```

The command is deterministic and idempotent: fixed seeds, fixed DXF/PDF metadata,
byte-identical files on every run (`tests/test_synthetic.py::test_deterministic`
and `test_committed_projects_are_current` check this). After changing the
generator, run it again and commit `projects/`, `results/synthetic/` and
`tests/fixtures/synthetic-06-titled/` (`--only synthetic-05` regenerates one project).
synthetic-06's DWG needs LibreDWG's `dxf2dwg` (0.14, d9468ae; `scripts/cloud-setup.sh`
builds it into `~/.cache/wenart/libredwg/bin`); without it the generator writes
everything else and says that the DWG was not written.

## The five Level-based projects

| Project | Documents | Levels / rooms | Furniture in documents | Brief | Deliberate conflicts |
|---|---|---|---|---|---|
| `synthetic-01` | `zemin_kat.dxf` (L0), `1_kat.pdf` (L1, vector), `1_kat_scan.png` (scan of the PDF) | L0: Salon 24,50 m², Mutfak, Yatak Odası, Banyo, Hol; L1: Ebeveyn Yatak Odası, Çocuk Odası, Hol, Yatak Odası, Banyo | L0 only, in Salon, Yatak Odası, Banyo (13 pieces) | `brief.yaml`: one `style` | none (the Salon label matches the polygon exactly) |
| `synthetic-02` | `plan_scan.png` (scan), `plan_photo.jpg` (phone photo). The source vector PDF is hidden in `truth/plan.pdf` | L0: Salon, Mutfak, Antre, Banyo, Yatak Odası (1+1 flat) | all rooms (19 pieces) | none (defaults) | none |
| `synthetic-03` | `kat_planlari.pdf` (3 pages: Bodrum, Zemin, 1. Kat), `mobilya_plani.dxf` (furniture plan of Zemin Kat: walls, openings, furniture, no dimensions) | L-1: Kiler ×2, Hol, Yatak Odası, WC, Banyo; L0: Salon, Mutfak, Antre, Hol, Yatak Odası, WC, Kiler; L1: Ebeveyn Yatak Odası, Çocuk Odası, Hol, Yatak Odası, Banyo, Balkon | L0 only, DXF only (21 pieces incl. one `BLOK_A` of unknown type) | `brief.yaml`: `styles: [two prompts]` | `c_001` Salon label 24,00 m² vs 23,50 m² computed (2 %, within tolerance); `c_002` Bodrum left dimension prints `3,99` for 3,80 m (5 %); `c_003` the PDF Zemin page lacks the Mutfak window that the DXF has (count mismatch, DXF wins) |
| `synthetic-04` | `3_kat_plani.dxf` and `3_kat_plani_pdf.pdf` (vector): the same level twice, both with walls, openings, furniture and dimensions | L3 (`3. KAT PLANI`, elevation 9.0): Salon + Mutfak 39,05 m² (L-shaped, 6 vertices), Hol (L-shaped, 8.32 m²), Yatak Odası, Banyo, Çocuk Odası (2+1 flat) | Salon + Mutfak, Yatak Odası, Banyo (21 pieces, each on both documents; the armchair at 45°; a `KUVET` bathtub); Hol and Çocuk Odası empty | `brief.yaml`: `style` (Japandi, walnut floor, cream walls) | none |
| `synthetic-05` | `zemin_kat.dxf` (floor plan: walls, openings, dimensions, **no furniture**), `zemin_kat_mobilya.dxf` (furniture plan `ZEMİN KAT MOBİLYA PLANI`: walls, openings, furniture, no dimensions), `style_photos/salon_referans.jpg` (not a document) | L0: Salon 19,76 m², Ebeveyn Yatak Odası, Ebeveyn Banyo (en-suite), Mutfak, Hol, Antre, Banyo, Yatak Odası, Çalışma Odası (3+1 flat, notched outline) | furniture plan only (26 pieces incl. two `YATAK_TEK` single beds); Hol, Antre and Çalışma Odası empty | `brief.yaml`: `style` (Modern, white walls), `style_photos: [salon_referans.jpg]`, `polish: false` | none |

Footprints: 01 = 9.6 × 7.2 m, 02 = 8.4 × 6.6 m, 03 = 10.2 × 7.8 m (all levels of a
project share the outline), 04 = 12.0 × 8.0 m, 05 = 13.5 × 9.0 m with a 3.0 × 1.75 m
recess at the bottom right (six outer walls). Outer walls 0.25 m, inner walls 0.10 m,
ceiling 2.70 m assumed (no section: one warning per level).

### What synthetic-04 and synthetic-05 add

| Project | Purpose (what no earlier project covers) | Expected ingest result |
|---|---|---|
| `synthetic-04` | non-rectangular rooms (two L shapes); a single-level vector project on a level other than L-1/L0/L1; the same level as DXF and vector PDF, both with furniture (the PDF footprints carry no type and must match the typed DXF pieces); furniture at a non-right angle; the bathtub block; a combined `SALON + MUTFAK` label (room type `living`, its kitchen pieces stay kitchen pieces); a walnut floor and the Japandi family | status ok, 10 walls (4 exterior), 15 openings (5 doors, 10 windows), 5 rooms, 21 pieces with 2 evidence entries each (DXF `INSERT` + PDF `path`), 0 conflicts, 0 unverified, the 45° armchair (rotation 315°, front 225°) matched across DXF and PDF; 2 rooms for the AI layout (Hol, Çocuk Odası) |
| `synthetic-05` | a notched outline (`LevelBuilder(outline=...)`); the branch "floor plan without furniture + furniture plan = the furniture source" end to end; an en-suite labelled `EBEVEYN BANYO` (room type `bathroom`); two bathrooms on one level; room type `other` (`ÇALIŞMA ODASI`); single beds; a style photo; `polish: false` | status ok, 14 walls (6 exterior, each with evidence from both DXFs), 19 openings (9 doors, 10 windows), 9 rooms, 26 pieces (furniture-plan evidence only), 0 conflicts, 0 unverified, warning `Zemin Kat: furniture taken from zemin_kat_mobilya.dxf (26 pieces); zemin_kat.dxf draws none`; 3 rooms for the AI layout (Hol, Antre, Çalışma Odası); with the photo terms the floor becomes `concrete_polished` (photo), the walls stay white (the brief wins) |

The style photo of synthetic-05 is a byte copy of
`tests/fixtures/style_photo_synthetic-03_salon.jpg` (our own Milestone 4 render of
the synthetic-03 Salon, no third-party image), listed in `Project.style_photos` and
copied by `generate_project`. The ingest reads only the top level of a project
folder (`wenart/ingest/classify.py`), so `style_photos/` is never a document.

Room types come from `wenart.building.room_type_for` (also used for the truth): a
keyword matches at the start of a word (`banyosu` → `banyo`), and when several match
the type earliest in `wc > bathroom > storage > balcony > bedroom > living > kitchen >
hall > other` wins (`EBEVEYN BANYO` → bathroom, `SALON + MUTFAK` → living). The
Milestone 6 keywords `lavabo`/`tuvalet` → wc, `dus` → bathroom, `giris` → hall,
`teras` → balcony, `calisma` → other left the room types of synthetic-01..03
unchanged (`tests/test_building.py` pins every room of the five projects).

All layouts live in `wenart/synthetic/projects.py` as readable code; the room
polygons, IDs, door rotations and furniture-to-room links are derived from the
walls by `wenart/synthetic/model.py` (shapely union of the wall rectangles,
interior rings = rooms). The generator refuses inconsistent layouts (label in
no room, opening off its wall, furniture crossing a wall).

Outer walls: `LevelBuilder(title, width, height)` draws the four walls of the
rectangle (indices 0..3: bottom, right, top, left). `LevelBuilder(title,
outline=[(x, y), ...])` takes the outer face of a non-rectangular building
(axis-aligned edges, bounding box from the origin) and draws one outer wall per
edge, in edge order: each wall runs to the outer corner at a convex vertex and
on to the inner corner (one wall thickness past the vertex) at a reflex vertex,
so the wall rectangles overlap at every corner and their union is one closed
ring. The default rectangle is the same rule with four vertices.

## synthetic-06: the CAD project

A 2+1 flat (24'-0" × 30'-6") drawn "the real way" in **inches** with English names,
delivered as a **DWG only** — the case the generic DXF adapter
(`wenart/ingest/dxf_generic.py`) and LibreDWG (`wenart/ingest/dwg.py`) exist for. It
is a `CadProject` (`wenart/synthetic/projects.py: plan_06`, `project_06`), written by
`dxf_writer.write_cad_dxf` and `generate.generate_cad_project`.

| | |
|---|---|
| Folder | `synthetic-06.dwg` (the only document), `source/synthetic-06.dxf` (what the DWG is written from; not read by the pipeline, which reads the top level only), `brief.yaml` (Mid-century modern), `truth/building.json`, `truth/pages.json` |
| DWG | `dxf2dwg --as r2000` (AC1015, codepage ANSI_1252); deterministic, sha256 pinned in `projects.DWG_SHA256_06` (the generator refuses another hash) |
| Units | `$INSUNITS = 1` (inches), `$MEASUREMENT = 0`, `$LUNITS = 4`; the building sits at (480", 240") in the drawing, so `transform_to_building = [0.0254, 0, -12.192, 0, 0.0254, -6.096]` |
| Walls (`A-WALL`) | one SOLID HATCH, ACI 7, over the wall union: the outer loop (external path) and one island per room face (5), plus the same rings as closed outline polylines; exterior walls 9", interior 6"; the walls run on through doors and windows |
| Doors (`A-DOOR`) | an ARC (centre = hinge on the face of the wall it swings from, radius = clear width) and the open leaf as a LINE from the hinge to the arc end: entrance 3'-0", bath 2'-6", the bedroom and living doors 2'-8" |
| Windows (`A-GLAZ`) | three lines along the wall band (both faces and the glass) and two jamb lines; 8 windows |
| Furniture (`A-FURN`) | block inserts (`blocks.CAD_BLOCKS`, inches, front = −Y): `SOFA-3`, `DINING-6` (the table; its six chairs are nested `CHAIR` inserts, 2" clear of it), `BED-DOUBLE` (pillows at the head), `WC` (cistern + an ELLIPSE bowl), `BASIN` (a CIRCLE bowl); the bedroom and the lobby are empty |
| Labels (`A-ANNO`) | MTEXT `LIVING ROOM` + `14'-0" X 12'-0"` (the size line; the living face is exactly 14' × 12'), a `ROOMTAG` insert whose `NAME` attribute says `KITCHEN`, TEXT `LOBBY`, `BATH`, `BED ROOM`, `MASTER BED ROOM`; **no title** |
| Dimensions (`A-DIMS`) | feet-inch texts as the override (ezdxf cannot format architectural units): bottom chain 9'-0" + 15'-0" and 24'-0" as rotated dimensions; left chain 13'-0" + 5'-6" + 12'-0" and 30'-6" as **aligned** dimensions (dimtype 1); one **rotated vertical** 30'-6" on the right (its angle is lost in the DWG and recovered by the reader) |
| Open kitchen | the kitchen (8'-0" × 12'-0") is open to the living room beside a wall stub whose free end stops 6'-0" short of the outer wall: the expected **virtual separator** `o_L0_001` runs from the stub's end along its axis to the wall face (docs/milestone7.md §2.7.1) |

Truth (`build_cad_truth`, the §1.3 fields the generic core must reproduce):
`project.unit_system` and `documents[].unit_system` `imperial`, `documents[].source_kind`
`dxf`, the converter `libredwg dwg2dxf 0.14 d9468ae…`; page class `floor_plan` by
classifier `generic_labels` (confidence 0.6); level `L0` "Ground floor" with
`label_source: "assumed"` (evidence = the six room labels) and the warning `level title
missing: assumed L0 Ground floor`; 9 walls (4 exterior; true thicknesses 0.2286 / 0.1524 m,
the core rounds to 5 mm), evidence the hatch; 5 doors (`height` 2.10 `assumed`), 8 windows
(`sill_height` 0.90, `height` 1.20 `assumed`), the separator (`virtual`, `wall_id null`,
`line`, evidence `derived`); 6 rooms whose faces are the holes of the wall union with the
separator's band (the stub's band extended to the face) bridged — Kitchen (from the
attribute), Living Room (with `label_size` status `ok`), Bath, Lobby (hall), Bed Room,
Master Bed Room; 11 pieces typed by block name (`type_method: block_name`, `type_raw` =
the block chain, e.g. `DINING-6/CHAIR`), the table without a front (nothing drawn says
which side it is). The DWG and the DXF read the same (`tests/test_dwg.py`).

LibreDWG 0.14 workarounds in the writer (documented in `write_cad_dxf`): `dxf2dwg` stops on
an MTEXT rotation angle (code 50), so the upright texts of the rendered dimension blocks
carry a direction vector; it stores an MTEXT's DXF code 40 in the reference-rectangle width
(height 0 in the DWG), so the label MTEXT also states its height inline (`\H9;`); and it
drops the angle of rotated dimensions, which `dxf_generic` recovers from the dimension
block (`dimension_angle_from_block`).

The **titled variant** (`TEXT "GROUND FLOOR PLAN"`, 18", above the plan; written last, so
every other handle is the same) is a test fixture, not a project:
`tests/fixtures/synthetic-06-titled/synthetic-06-titled.dxf` + `truth/building.json`
(level "Ground Floor" from the title, `label_source: "title"`, classifier `title`). The
generator writes it when `--out` is the repository's `projects` folder (or `--fixtures DIR`).

## synthetic-07: one CAD sheet with every drawing kind

Milestone 10 test data for the `sheets` stage (docs/milestone10.md §3.4, acceptance row 5): a 10.0 × 8.0 m house with
a basement and its open-kitchen alternative, a ground floor and an attic under a 35° gable roof with a roof terrace,
drawn the way a CAD office draws it (like real02): **everything on one model-space sheet in centimetres**, drawings side
by side, titles below the drawings. It is a `SheetProject` (`wenart/synthetic/sheet.py`: the layout, `sheet_writer.py`:
the DXF, `sheet_truth.py`: the truth, `generate.generate_sheet_project`). The layout is data (`Prim` lists in one
metric frame per drawing, the sheet position of each frame), the drawing and every truth number come from it.

| | |
|---|---|
| Folder | `sheet.dxf` (the only document), `source/sheet.dwg` (a DWG copy, not a document), `brief.yaml`, `truth/building.json`, `truth/sheets_truth.json`, `truth/heights_truth.json`, `truth/exterior_truth.json` |
| DXF | R2000 (AC1015), `$INSUNITS = 5` (cm), `$MEASUREMENT = 1`, 25 layers, fixed metadata (byte-identical on every run). The file is cp1252: İ, Ş, Ğ ... are `\U+XXXX` escapes. `ezdxf.recover.readfile` (what the pipeline uses) decodes them, a plain `ezdxf.readfile` does not (`plain_text()` does not either) |
| DWG | `dxf2dwg --as r2000` from the DXF (LibreDWG 0.14 d9468ae, sha256 pinned in `projects.DWG_SHA256_07`; without `dxf2dwg` the generator does not write it and says so). It reads exactly like the DXF (same entities, layers, blocks, texts; only the MTEXT height field is lost, the height is also written inline as `\H20;`). It sits in `source/` because the pipeline reads the top level only: both files at the top level would be two documents holding the same sheet. A test of the DWG path copies it to a temporary project |
| Stray | one LINE on layer `0` at (−90000, 80000) – (−89900, 80400) cm, 1,175 m from the nearest drawing |

### The sheet (frame 11,000 × 5,600 cm, title block on its bottom-right edge)

The regions in reading order (top to bottom by box top, then left to right; the box tops all differ by ≥ 10 cm, the
generator refuses a tie). A region box is the box of its non-text entities (INSERTs by their block geometry), the texts
join the nearest region by their insertion point, the frame is not a region.

| id | class | title (below the drawing) | level / variant | box (cm) | registration `shift_m` | use |
|---|---|---|---|---|---|---|
| r1 | floor_plan | `BODRUM KAT PLANI` | L-1 basement, base | 600, 4200, 1600, 5000 | 34.0, −1.6 | read |
| r2 | alternative_floor_plan | `BODRUM KAT PLANI (AÇIK MUTFAK)` | L-1b, `Açık mutfak` (`acik-mutfak`, gloss open kitchen) | 2300, 4175, 3300, 4975 | 17.0, −1.35 | read |
| r3 | floor_plan | `ZEMİN KAT PLANI` (the reference) | L0 | 4000, 3910, 5000, 4950 | 0, 0 | read |
| r4 | floor_plan | `ÇATI KAT PLANI` | L1 attic | 5700, 4025, 6800, 4925 | −17.5, −0.35 | read |
| r5 | site_plan | `VAZİYET PLANI` | – | 7800, 2000, 10600, 4450 | −46.0, 13.4 (through its building outline) | exterior |
| r6 | section | `A-A KESİTİ` | – | 845, 1680, 2300, 2710.602 | – | heights |
| r7 | elevation | `GÜNEY GÖRÜNÜŞÜ` | – | 3700, 1990, 5300, 2700.602 | – | exterior |
| r8 | elevation | `DOĞU GÖRÜNÜŞÜ` | – | 5900, 1980, 7300, 2690.602 | – | exterior |
| r9 | legend | `LEJANT` | – | 8600, 800, 10400, 1550 | – | ignored |
| r10 | title_block | – (cells `PROJE`, `ÇİZEN`, `ÖLÇEK 1/100`, `TARİH`, `PAFTA`) | – | 5000, 0, 11000, 360 | – | ignored |

Plan titles are MTEXT, the others TEXT (height 30 cm). Each plan sits at its own offset (pure shifts, no rotation), so
`p_ref = p_source · 0.01 + shift_m` puts it on the ground-floor drawing and `transform_to_building` =
`[0.01, 0, −X0/100, 0, 0.01, −Y0/100]` (the building frame is the ground plan's frame in metres, origin at the min
corner of its outer faces; `(X0, Y0)` = the sheet position of the region's local origin). The same form holds for the
section (x → building y, y → z, **not flipped**: the cut line `A-A` on the ground plan runs along Y at x = 3.0 and looks
towards −X, so the section's left end is the south end; `cut_axis` y, `cut_at` 3.0, `flipped` false), for the elevations
(x → metres from the facade's left end seen from outside, y → z: that is the west end of the south facade and the south
end of the east facade, because a viewer outside the east facade looks west and has north on his right) and for the site
plan. The north arrow points up the sheet: building +Y is north (`north` 0.0), the south elevation looks north
(`view_bearing_deg` 90), the east elevation west (180). No unit conflict: the header says cm and every check agrees (area
labels `43.5M2` match the polygons, level marks match the slab spacing, door arcs 0.9 m, walls 0.10 / 0.25 m, text
20–30 cm).

### Drawing conventions

- **Plans** (`BODRUM`, `ZEMİN`, `ÇATI`): walls are **open two-point LWPOLYLINEs on layer `AR_w_sld`** (no wall word, like
  real02's `DBM_w_sld`): the rings of the wall union (outer faces, inner faces) cut at every opening; the gap is the
  opening's clear width. Columns: six closed 0.25 m squares on `S-BETON` per plan (four corners and the partition's two
  feet, inside the wall bands). Doors: INSERTs on `A_Kapi` (block `KAPI_80` / `KAPI_90`: leaf line + 90° arc; `KAPI_SURME_90`: a
  sliding leaf rectangle beside the wall plane with a travel arrow, no arc; `KAPI_CIFT_140`: two leaves, two quarter arcs);
  windows: INSERTs on `A_Pencere` (`PENCERE_60/120`: three lines across the 0.25 m band and two jambs). Furniture: INSERTs
  on `A_Mobilya` (`blocks.BLOCKS` names and sizes; `MERDIVEN`, 1.0 × 3.0 m, 12 risers and an arrow, the only new block).
  Room labels: MTEXT `SALON\P43.5M2` (height 20 cm, inline `\H20;`, top-left at a point inside the room). The attic plan
  adds the roof outline (closed polyline, `DASHED`, 0.5 m outside the outer faces) and the ridge line (`DASHED`, y = 4.0);
  the ground plan adds the cut line `A-A` (`DASHDOT`, arms and arrow heads pointing to −X, the letter `A` twice).
- **Building**: outer faces 0..10 × 0..8, outer walls 0.25 m, inner 0.10 m; a partition at x = 6.10 and one at y = 4.00 (the
  right side) cut the plan into a large room (5.80 × 7.50 m, 43.5 m²) and two 3.60 × 3.70 m rooms (13.3 m²). The open-kitchen
  alternative drops the partition below y = 3.95: one L-shaped room (57.2 m²).

| Level | Rooms (label → type) | Drawn furniture | Doors | Windows |
|---|---|---|---|---|
| L-1 `BODRUM` (−3.00) | Salon (living), Mutfak (kitchen), Hol (hall) | 3-seat sofa `KANEPE_3LU` in the Salon; the counter run along the Mutfak's east wall (`BUZDOLABI`, `TEZGAH`, `EVIYE`, `OCAK`); `MERDIVEN` in the Hol | outside door (north wall, into the Hol), **sliding** Hol → Salon, swing Hol → Mutfak | 7, sill 2.00 m, height 0.60 m (below the ground line) |
| L-1b (alternative) | Salon + Açık Mutfak (living, L-shaped, 57.2 m²), Hol (`same_as` r_L-1_hol) | as L-1, in the open room | as L-1 | as L-1 |
| L0 `ZEMİN` (0.00) | Yatak Odası (bedroom), Banyo (bathroom), Hol | the only bed `YATAK_CIFT` (Yatak Odası), `KLOZET`, `LAVABO`, `DUS` (Banyo), `MERDIVEN` | entrance on the north wall, **double** `KAPI_CIFT_140`; garden door on the south wall; swing Hol → Yatak, Hol → Banyo | 6 (south 1.5 / 8.0, west 4.0, north 1.5 / 4.5, east 3.0) |
| L1 `ÇATI` (+3.00) | Oyun Odası (other, empty), Teras (balcony, empty), Hol | `MERDIVEN` | two swing doors | west and east gable windows (sill 0.60 m above the attic floor) |

- **Section `A-A KESİTİ`** (looking west, x = 3.0): three slab bands of 0.20 m (closed rectangles, tops −3.00 / ±0.00 / +3.00),
  wall lines between the bands (outer and inner faces of the south and north walls), ground lines at ±0.00 on both outer
  sides, level marks `-3.00`, `±0.00`, `+3.00` (a triangle whose apex touches a level line at the slab top, the text to its
  left), and the roof as one closed 6-point polyline (top line, tip drop, underside back): 35°, eaves 0.50 m outside the
  outer faces, 0.25 m thick perpendicular to the slope. **Knee wall 1.00 m = the outer face line from the attic floor to the
  roof underside** (the underside meets the outer face 4.00 m above ±0.00). Nothing else is drawn (no stair, no openings:
  the cut passes between the windows).
- **Elevations**: ground line, wall outline, roof, one closed rectangle per window (`G_Pencere`) and door (`G_Kapi`, with a
  handle line) at its true position and height, leaders with `SIVA` (render), `TAŞ KAPLAMA` (stone cladding), `KİREMİT` (clay
  tiles). The south facade has the hatched stone plinth (HATCH `ANSI31`, z 0 .. 0.6 m, the whole width). **The elevations draw
  the roof envelope**: the terrace cut of the attic plan is not shown in them. The basement is below the ground line and not
  drawn: its openings exist on the plans only.
- **Site plan**: plot boundary (closed `DASHDOT` polyline, −6..18 × −7..13 m), plot walls (two closed rectangles 0.20 m
  apart, outer face 0.05 m inside the boundary), the building outline (the ground plan's outer faces), a parking rectangle with
  `OTOPARK`, `BAHÇE`, three trees (INSERT `AGAC`), a road polygon with `YOL`, the north arrow (INSERT `KUZEY` + the letter `N`).
- **Legend**: a box with five samples (wall, column, door, dashed line, hatch) and their words.

### Truth (`truth/`)

- `sheets_truth.json`: the field names of `sheets.json` (docs/milestone10.md §1.2) with plain values: `documents[].units`
  (cm, no conflict), `sheets[]` (box = the frame, `gap_units` = 1.5 % of its diagonal), `regions[]` as in the table above
  (`entities` = every entity of the region including its texts and title, split into `geometry_entities` and
  `text_entities`; `features`; `registration` with the reference, `shift_m`, residual 0, no method: the reader's choice),
  `stray[]`, `levels[]`, `variants[]`, `conflicts` []. `title.box` is the usual estimate (0.8 × height per character).
- `heights_truth.json`: `cut_axis`, `cut_at`, `flipped`, `datum`, per base level `floor_z` (−3, 0, 3), `ceiling_height`
  (2.80, 2.80; the attic has no flat part: 3.80083 = the underside at the ridge above the attic floor), `floor_to_floor`
  3.00 / 3.00 / null, `level_mark` and `level_mark_target_z` (equal), `slabs` (z_top, thickness 0.20), `ground` (south, north,
  east: 0.00), `roof` (`eaves_z` 3.95509 and `ridge_z` 7.106024 = the top line at the outline edge and at the ridge,
  `eaves_underside_z`, `ridge_underside_z`, pitch 35, `knee_wall` 1.00, `overhang` 0.50, `thickness` 0.25, `profile`) and the
  entity of every line.
- `exterior_truth.json`: roof gable (source section, also the elevation and the plan's roof lines), outline, ridge line, no
  break line, covering `clay_tiles` (label `KİREMİT`), the terrace opening (room `r_L1_teras`, parapet walls `w_L1_001`,
  `w_L1_002`); `facade` (south stone plinth from the hatch + label, render from the label `SIVA` on both elevations);
  `openings_seen` per facade with `positions_m` (kind, `x` = centre from the facade's left end seen from outside, `x_left`,
  width, sill and head in building z, the plan opening id and level): south 2 windows + 1 door, east 2 windows; the site (plot,
  plot walls, parking, trees, road, labels, all in building metres), `north` 0.0 and the `brief` words.
- `building.json`: the usual building truth of the plan levels, schema-valid: levels L-1, L-1b, L0, L1 with the M10 fields
  (kind, variant, `region_id`, `elevation_source` section, floor to floor with evidence), 24 walls (evidence = the face lines of
  that wall), 34 openings (`operation` on doors: swing, `sliding` ×2 = one per basement plan, `double` ×1; `operation_source`
  `geometry`; `height` and `sill_height` only for the openings an elevation draws, otherwise null), 11 rooms (area lines match
  the polygons; `same_as` on the alternative's Hol), 18 furniture pieces (the stair has no front), one page record per region
  that is read (`region_id`, `region_box`, `region_class`), the two variants (`rooms_changed` = the open room, `exterior_changed`
  false). Roof, slabs, facade and site of the building JSON are not part of this file: the pipeline derives them, `heights_truth`
  and `exterior_truth` hold their truth.
- Evidence entity strings (`LWPOLYLINE:3F`) are the DXF handles of `sheet.dxf`; the DWG has other handles.

### Expected readings

| Stage | What the reader must find |
|---|---|
| split | 10 regions and 1 stray; boxes within 0.01 cm of the table (an independent clustering reproduces them for every gap from 0.5 % to 3 % of the frame's diagonal, 62 to 370 cm: `tests/test_synthetic.py`); the frame is not a region |
| classify | classes by title; `r2` alternative of `r1` (same level, extra bracket); the title block by geometry; no AI needed |
| units | `$INSUNITS` 5 agrees with every check: `metres_per_unit` 0.01, no `unit_mismatch` |
| register | shifts as in the table (± 1 cm), residual 0, stairs aligned (the `MERDIVEN` sits at the same place on all four plans) |
| heights | slab tops −3.00 / 0.00 / 3.00, 0.20 thick, floor to floor 3.00, ceilings 2.80, marks equal the geometry (no `level_mark_mismatch`), ground 0.00, pitch 35°, eaves 3.95509, ridge 7.10602, knee wall 1.00, overhang 0.50, roof 0.25 thick |
| exterior | roof gable, facade materials (stone plinth on the south, render), the openings per facade at the positions in `exterior_truth.json` (they match the plans' openings: `elevation_opening_mismatch` must stay empty), site plan, north 0° |
| plans (A3) | walls from the face lines (no wall word in the layer name), the columns join the wall mask, doors with their `operation`, windows, 11 rooms, 18 pieces typed by block name |

Simplifications, on purpose: the roof terrace is on the attic plan only (the elevations draw the roof envelope and the
south facade carries the plinth, the east one does not); no DIMENSION entities and no flat ceiling part under the roof (the
unit evidence is area labels, level marks, door arcs, wall thicknesses and text heights); the basement is below the ground
line on every side (ground 0.00; its outside door and windows get terrain and light wells from the build, both assumed).

## synthetic-08 ... synthetic-22: the failure classes (4 Nov 2026, Milestone 14 track R7)

The user's goal: "I want structure recognition to be cumulatively better with the feedbacks I am giving". Each of
these projects is a small house or flat drawn the way Turkish CAD offices draw (one R2000 DXF `plan.dxf` in
centimetres, `$INSUNITS = 5`; layers `DUVAR` walls, `KAPI` doors, `PENCERE` windows, `YAZI` texts, `OLCU` dimensions,
`AKS` axes, `MERDIVEN` stairs, `KESIT` / `KOT` sections and level marks, `PAFTA` the sheet frame; Turkish labels; a
title and `ÖLÇEK 1/50` below each plan) carrying exactly **one** failure class the user found in the real drawings of
3 and 4 Nov 2026 (`docs/progress.md`, lessons UL261-UL323 in `wenart/blender/architect_lessons.json`), with its truth
written from the same layout data. Code: `wenart/synthetic/failure_classes.py` (the layout model, the DXF writer, the
truth), `wenart/synthetic/failure_projects.py` (one function per project); the generator command above writes them
too (`--only synthetic-12-mirrored-halves` for one). Tests: `tests/test_synthetic_failure_classes_20261104.py`
(determinism, currency, the truth's format and consistency, and a CPU reading of every project through
`wenart.ingest.pipeline.run_project(..., no_ai=True)` against the truth). Where the reader does not handle a class yet,
its test is a strict xfail naming the class and the lesson: a reader change that fixes the class makes it XPASS (a
failure), and the mark goes.

| | |
|---|---|
| Folder | `plan.dxf` (the only document), `brief.yaml` (one `style`), `truth/reading_truth.json`; the preview `results/synthetic/<project>_plan_p1.jpg` |
| Base flat | `failure_projects.base_house`: 12.0 × 9.0 m, outer walls 25 cm, inner walls 15 cm; SALON and YATAK ODASI below an 8.5 m corridor (HOL, the entrance on the left), MUTFAK, BANYO and an L-shaped ÇOCUK ODASI above it; 6 rooms, 6 doors, 9 windows. Deliberately not mirror-symmetric (its walls overlap their mirror about 85 %, under the reader's 90 % for "two mirrored halves") |
| Walls | the closed rings of the wall union with the opening gaps cut, as `LWPOLYLINE`s on `DUVAR` (what a drafter's wall outlines are); the truth's walls are the centre lines (`start`, `end`, `thickness`), the rooms the holes of the union of the uncut walls (walls run on through doors and windows) |
| Doors / windows | a door is a 90° swing `ARC` and the open leaf `LINE` on `KAPI`, hinged on the face of the side it swings to; a window four lines along the gap on `PENCERE`; a sliding door two leaf rectangles; a garage door a dashed overhead line |
| Truth | `truth/reading_truth.json`: `{project, source: synthetic, status: accepted, levels [{id, label, elevation, order}], per_level {L0: {rooms [{id, label, room_type, area, centroid, polygon}], doors, windows [{id, width, center, type}], openings, walls [{id, start, end, thickness}], stairs [{id, kind, center, risers, ...}]}}, failure_class, lesson, summary, drawing {file, insunits, plans [{key, origin_m, title, levels}]}}` plus the class's own keys (`site`, `open_air`, `typical_plan`, `roof`, `drawings`). Building metres: the outer wall faces of each plan from the origin (the reader's building frame); `drawing.plans[].origin_m` is where each plan sits on the sheet |

| Project | Class | Lesson | Levels | Rooms | Doors | Windows | Stairs | Reader today (rooms / doors / windows / stairs per level; doorless openings named) | Tests |
|---|---|---|---|---|---|---|---|---|---|
| `synthetic-08-spaced-labels` | spaced_labels | UL323 | 1 | 6 | 6 | 9 | 0 | 6 / 6 / 9 / 0 (labels `Yatakodası`, no pool) | counts, geometry pass; words, pool xfail |
| `synthetic-09-jamb-stubs` | jamb_stubs | UL301 | 1 | 6 | 6 | 9 | 0 | 6 / 6 / 9 / 0 | pass |
| `synthetic-10-glazed-facade` | glazed_facade | UL274 | 1 | 6 | 7 | 9 | 0 | 6 / 6 / 9 / 0 (the frames one 6.3 m window) | xfail |
| `synthetic-11-dimension-chains` | dimension_chains | UL261, UL296 | 1 | 6 | 6 | 9 | 0 | 6 / 6 / 9 / 0 | pass |
| `synthetic-12-mirrored-halves` | mirrored_halves | UL276 | 1 | 8 | 8 | 12 | 0 | 8 / 4 / 13 / 0 (+3 openings; 4 rooms `Oda`) | xfail |
| `synthetic-13-typical-floor` | typical_floor | UL278, UL303 | 7 | 6 each | L0 6, L1-L6 5 | L0 9, L1-L6 10 | 1 each | as the truth, 7 levels at the section's marks | pass |
| `synthetic-14-elevation-title` | elevation_title | UL271 | 2 | 6 + 6 | 6 + 5 | 9 + 10 | 1 + 1 | one level: 0 / 11 / 19 / 2 | xfail |
| `synthetic-15-winder-stair` | winder_stair | UL286 | 1 | 6 | 6 | 9 | 1 (17 risers) | 6 / 6 / 9 / 1 (a landing, no winders) | counts pass; winders xfail |
| `synthetic-16-open-recess` | open_recess | UL313 | 1 | 6 | 6 | 11 | 0 | 6 / 6 / 11 / 0 + 1 opening doubling a door | counts xfail; geometry, recess pass |
| `synthetic-17-garage-lift` | garage_lift | UL320, UL306 | 1 | 7 | 8 | 7 | 0 | 7 / 7 / 8 / 0 (the garage opening a window) | counts, garage xfail; lift pass |
| `synthetic-18-sheet-frame` | sheet_frame | UL268 | 2 | 6 + 6 | 6 + 5 | 9 + 10 | 1 + 1 | as the truth (heights assumed) | levels pass; section region xfail |
| `synthetic-19-symmetric-house` | symmetric_single_flat | UL276 | 1 | 6 | 6 | 9 | 0 | 6 / 10 / 12 / 0 (4 doors, 3 windows mirrored in) | counts, nothing-extra xfail; geometry pass |
| `synthetic-20-glazed-corner` | glazed_corner | UL274 | 1 | 6 | 7 | 10 | 0 | 6 / 7 / 7 / 0 (one 6.4 m window, one 3.9 m door for the L of frames) | xfail |
| `synthetic-21-parapet` | roof_terrace_parapet | UL304, UL317 | 3 | 6 + 6 + 2 | 6 + 5 + 1 | 9 + 10 + 2 | 1 each | as the truth; the terrace edge walls 3.0 m, no parapet | counts, geometry, levels pass; parapets xfail |
| `synthetic-22-curved-stair` | curved_stair | open (real07) | 1 | 6 | 6 | 9 | 1 (18 risers) | 6 / 6 / 9 / 0 (no stair) | counts, stair xfail; geometry pass |

### synthetic-08-spaced-labels (UL323)

Every room label is written letter by letter, one `TEXT` per letter 1.6 letter heights apart, a blank letter slot
between words (`S A L O N`, `Y A T A K   O D A S I`), and a site plan (`VAZİYET PLANI`, 1/200, 30 m right of the floor
plan) shows the plot, the house outline, a paved terrace, a 6 × 3 m pool with its coping and the road, the pool and the
road labelled the same way (`H A V U Z`, `Y O L`), as real07's site plan was. Truth: the six rooms with their labels
as words, one pool (`site.pools`, building metres: the outline round the HAVUZ label). Reader today: rooms, doors and
windows right and the room types right, but a two-word label loses its word gap (`Yatakodası`, `Çocukodası`), and the
site plan's spaced `H A V U Z` is not read, so there is no pool (with the same labels written whole, the pool is read:
the drawing is right) — both strict xfails. A third: the pool's outline and its coping are read as four 0.3 m plot
walls (strict xfail).

### synthetic-09-jamb-stubs (UL301)

The base flat with 16 cm inner walls; at every inner door the wall faces stop open, on the hinge side's far jamb two
short stubs stand side by side across the wall (7 cm and 3 cm, 5 cm long: the frame and its stop, on `DUVAR`) and on
the other jamb a frame cap closes the wall end (one 16 cm `LINE` on `KAPI`), as real10's drafter drew them. Reader
today: every door read at its place (passes).

### synthetic-10-glazed-facade (UL274)

The SALON's facade (the bottom wall from x = 0 to 7 m) has no wall faces: only its frames, a 2.2 m window, a 2.4 m
sliding door and a 1.1 m window, each a frame rectangle across the 25 cm wall band (windows on `PENCERE` with two glass
lines, the sliding door on `KAPI` with its two leaves), and short posts between them on `KOLON`. The truth keeps the
wall (`drawn: false`) with its door and two windows (7 doors, 9 windows). Reader today: the room closes, but the frames
become one 6.3 m inferred window plus a doubled side window; the sliding door and both windows are missing (strict
xfail).

### synthetic-11-dimension-chains (UL261, UL296)

The base flat with the notation real10 and real13 carry: exploded dimension chains on `OLCU` (one line, a 7 cm tick
circle and a 10 cm slash at every point, extension lines, the lengths in centimetres) 0.3 m outside the outer faces on
all four sides marking every window jamb and wall, the totals 0.9 m out, and two chains 0.3 m inside the walls (along
the SALON's facade and the ÇOCUK ODASI's right wall); and a grid of solid axis lines on `AKS` through the wall centres
with numbered (1-4) and lettered (A-C) bubbles at both ends. Truth: as the base flat. Reader today: right (passes; no
wall, window or room from the notation).

### synthetic-12-mirrored-halves (UL276)

Two flats mirrored about a 25 cm party wall (the building 14.0 × 9.0 m, the wall at x = 7.0): SALON below, YATAK ODASI,
HOL and BANYO above, the entrance from the top facade. The left flat carries the labels and the door swings; the right
flat has the same walls, door gaps and windows but no labels and no swings. Truth: 8 rooms (the right flat's named after
their twins), 8 doors, 12 windows. Reader today: the right flat's rooms stay `Oda` (type unknown), its three inner door
gaps are doorless openings and its entrance gap a window (strict xfails).

### synthetic-13-typical-floor (UL278, UL303)

One sheet: the ground floor plan (`ZEMİN KAT PLANI`), a plan titled `1-6. NORMAL KAT PLANI` standing for the six
storeys above it (a window where the ground floor has its entrance), both with the U stair (`MERDİVEN`, two flights of
9 treads and a landing in x 8.7..11.7, y 5.95..8.7, 5 cm clear of the room's faces), and a section `A-A KESİTİ` naming the storeys at their level marks (`ZEMİN KAT ±0.00`,
`1. NORMAL KAT +3.00` ... `6. NORMAL KAT +18.00`, `ÇATI +21.00`). Truth: 7 levels, L1 to L6 the typical plan at 3.00 m
steps, the roof at +21.00. Reader today: right (passes: 7 levels at the section's marks, the typical plan on each),
except the stair: the stair rule drops the first and last tread of each 9-tread flight (1.75 m read for 2.25 m; strict
xfail, the same in synthetic-18).

### synthetic-14-elevation-title (UL271)

Two plans of a two-storey house stacked on one sheet: `ZEMİN KAT PLANI` on top, and below it a plan titled only by its
elevation, `+3.00 KOTU KAT PLANI` (bedrooms and a study, no entrance); both with the U stair. Truth: L0 Zemin Kat ±0.00,
L1 at +3.00. Reader today: one level only and no rooms (with the title `1. KAT PLANI` the same sheet reads as two levels
with all rooms: the elevation title is the failure; strict xfails).

### synthetic-15-winder-stair (UL286)

The base flat with the stair hall: a U stair of six straight treads, five winders round the half turn (radial lines from
the well's end), six straight treads back, every tread numbered 1 to 17 on `MERDIVEN`, the walking line with its arrow.
Truth: one stair, 17 risers, its arms (`straight` 1-6, `winder` 7-11, `straight` 12-17). Reader today: the stair, the
rooms and the openings right, but the stair rule reads the turn as a flat 1.65 m landing and keeps its reading, so the
numbered-tread reader (`stair_numbers`: `steps_drawn`, `winders`) never takes the stair (strict xfail asserting
`steps_drawn` 17 and 5 winders). UL286 is the lesson: the core stair read as drawn, a U stair with winders round its
eye from its numbered treads (real10, 3 Nov 2026).

### synthetic-16-open-recess (UL313)

A 1.2 m wide, 3.0 m deep recess between the two bedrooms of the top row (EBEVEYN ODASI and ÇOCUK ODASI), open to the
facade (the outline steps in round it), the bedrooms' windows opening onto its sides, no label and no door inside.
Truth: 6 rooms, 11 windows; the recess is open air (`open_air`), not a room. Reader today: right (passes: the recess
stays outside, both windows onto it are read); but one doorless opening is read on top of the ÇOCUK ODASI's door at
the corridor's end (an invented opening: strict xfail on the counts, which include the doorless openings). An early draft of this drawing whose outer walls crossed at the corners ("+" corners, 12.5 cm
past the faces) made the reader close the recess mouth with a 3.85 m window and join the recess to the bedroom: the
open-recess rule depends on clean corners.

### synthetic-17-garage-lift (UL320, UL306)

The base flat with the bottom-right bedroom turned into a `GARAJ` with a 3.4 m opening in the outer wall (the gap and
the overhead door's dashed line on `KAPI`) and a door to the corridor, and an `ASANSÖR` shaft at the corridor's end
(about 1.65 × 1.75 m inside, the diagonal cross on `ASANSOR`) with a 0.9 m sliding landing door. Truth: 7 rooms (GARAJ
garage, ASANSÖR shaft), 8 doors (the garage door and the lift door among them), 7 windows. Reader today: the garage and
the shaft typed right and the lift door read, but the garage opening is read as a 3.4 m window (strict xfails on the
counts and the garage door).

### synthetic-18-sheet-frame (UL268)

One sheet frame (`PAFTA`, 47 × 18 m at drawing scale, a title block at its bottom right) holding three titled drawings
only 1.5 m apart: `ZEMİN KAT PLANI`, `1. KAT PLANI` (both with the U stair) and the section `A-A KESİTİ` naming
`ZEMİN KAT ±0.00`, `1. KAT +3.00`, `ÇATI +6.00`. Truth: two levels, three drawings (`drawings`). Reader today: both
plans and their levels right (from the titles), but the section 1.5 m beside the first floor plan is no region of its
own, so the heights are assumed (strict xfail on the three drawings).

### synthetic-19-symmetric-house (UL276, the other side)

One flat, not two: the base flat before it was made asymmetric (both corridor walls the full 12 m, the top-right
bedroom a plain rectangle), so its walls overlap their mirror about the middle by more than the reader's 90 % for a
plan of two mirrored halves. Every door and window is drawn where it stands; nothing is mirrored. Found while building
the base flat. Truth: as the base flat (6 rooms, 6 doors, 9 windows). Reader today: every drawn room and opening right,
but the mirror rule adds the mirror of four doors (one of them a second entrance on the right facade) and three windows
(strict xfails on the counts and on "nothing read where nothing is drawn"). Not one of the classes asked for; added as
an extra case of the set.

### synthetic-20-glazed-corner (UL274, the L at a corner)

The SALON's two facades round its bottom-left corner have no wall faces: along the bottom (x 0..7 m) a 2.3 m window,
a 2.4 m sliding door and a 1.1 m window, up the left side (y 0..4.4 m) two 1.8 m windows, each a frame rectangle across
the 25 cm wall band, an L-shaped corner column and posts between the frames on `KOLON`. Truth: both walls stand there
(`drawn: false`), 7 doors, 10 windows. Reader today: the room closes, but the L of frames becomes one inferred 6.4 m
window along the bottom and one 3.9 m door up the side (strict xfails on the counts, the geometry and the frames).

### synthetic-21-parapet (UL304, UL317)

A two-storey house with a roof terrace floor: `ZEMİN KAT PLANI`, `1. KAT PLANI` and `TERAS KATI PLANI` (the stair house
MERDİVEN in the top-right corner, 25 cm walls, the U stair, a door onto the terrace and two windows; every other edge a
20 cm parapet on `DUVAR` along the outer faces; the open `TERAS` inside), and `A-A KESİTİ` naming `ZEMİN KAT ±0.00`,
`1. KAT +3.00`, `TERAS KATI +6.00` with the parapet top `+6.90` and the stair house's roof `+9.00` (real10's roof
terrace: +23.50, parapet +24.40, stair house +26.50). Truth: three levels, on L2 the TERAS (balcony) and the stair
house, the four edge walls `parapet: true`, `height` 0.90 (`roof_terrace` in the truth: floor mark 6.00, parapet 0.90,
stair house 3.00). Reader today: the three levels and the roof terrace flag right, rooms and openings right, but the
terrace's edge walls stay full 3.0 m walls without the parapet flag (strict xfail).

### synthetic-22-curved-stair (open: real07)

No lesson is built for it yet: real07's curved stair (numbers 1-18) "matches none of the stair readers" (docs/progress.md,
4 Nov 2026, user: "Stairs are missing in the project"). The base flat's stair hall holds a half-turn curved stair of 18
treads round a 0.3 m eye (outer radius 1.3 m): two arcs, 19 radial tread lines, the treads numbered 1 to 18. Truth: one
stair, kind `curved`, 18 risers, its box and the arc's centre and radii. Reader today: rooms and openings right, no
stair at all (strict xfails on the counts and the stair).

With synthetic-20 to -22 every failure class R7 names in docs/milestone14.md has a case: letter-spaced labels (08),
two-stub jambs (09), glazed facades and corners (10, 20), dimension chains (11), mirrored halves (12, and 19 for the
other side), typical floors and sections naming storeys (13), plans titled by elevation (14), winder and curved stairs
(15, 22), open recesses (16), garages and lift shafts (17), sheet frames with several titles (18), parapets (21).

## The matrix of conventions and the seeded fuzz (7 Dec 2026, round P3, lesson UL715)

`wenart/synthetic/conventions.py` holds every convention the weak projects draw as a transform of a `Plan` or a
`FailureProject`, with its axes (the first value is the weak project's), the truth it implies, the base plans it can be drawn
on (`house`, `stair`, `upper`, `terrace`) and the pairs it cannot be combined with and why (`conflict`; `python -m
wenart.synthetic fuzz --matrix` prints them). The weak projects (24 to 44) call these transforms and stay byte-equal to
their committed files (`tests/test_roundP3_fuzz_20261207.py`). `python -m wenart.synthetic fuzz --seed S --count N --out W`
draws N seeded points of the matrix (`fuzz-<S>-<k>`), reads each with the regression set's reading and scores it with the
reading score's matcher against the generated truth; `--minimise <project>` drops conventions one at a time and writes the
smallest failing combination with its DXF (the next round's weak project); `--gate` / `--update` compare with and store
`results/fuzz/latest.json` (seed 20261207, count 100) and its report `results/fuzz/<date>.md`. The fuzz reports; a finding
is a cause for a later round, never fixed in the round that finds it. A plan-level convention changes only the first plan (p0), so on the
`upper` and `terrace` bases the stair kind can differ between the floors: the truth is consistent per level, the drawing is unrealistic.

## Coordinate conventions

| Frame | Units | Origin | Axes | Where |
|---|---|---|---|---|
| Building | metres | outer corner of the outer wall of L0 | X right, Y up, rotation CCW in degrees | `truth/building.json`, all `wenart.synthetic.model` data |
| DXF model space | millimetres (`$INSUNITS = 4`) | same as building | same | `*.dxf`; `building_to_page = [1000, 0, 0, 0, 1000, 0]` |
| PDF page | points, A3 landscape 1190.55 × 841.89 | bottom-left | Y up | `*.pdf`; 1 m = 28.3465 pt (1:100); the plan is centred, offset `(x0, y0)` is in the page transform |
| Raster | pixels, 2481 × 1754 at 150 dpi | top-left | Y down | `*_scan.png`, `*_photo.jpg` |

Transforms are stored per page in `truth/pages.json` as
`transform: {kind: "affine" | "homography", building_to_page: [...]}`. An affine
is six numbers `[a, b, c, d, e, f]` meaning `x' = a·x + b·y + c`,
`y' = d·x + e·y + f` (same layout as `transform_to_building` in the schema, which
holds the inverse). A homography is nine numbers row-major. Raster pages also
carry `H_building_to_pixels` as a 3×3 nested list. Helpers:
`wenart.geometry.apply_transform`, `transform_box`, `invert_affine`, `invert_homography`.

Scan = PDF page rasterised with `pdftoppm -r 150 -gray`, rotated by a seeded angle
in ±1.5°, Gaussian noise (σ = 4), slight blur (σ = 0.7). Photo = the scan warped by a
perspective transform (corners moved inward by up to 6 %), grey background outside
the paper, a brightness gradient, JPEG quality 80. Pixel boxes in the truth are the
axis-aligned boxes of the transformed corners; `tests/test_synthetic.py` checks that
every box sits on ink.

## Drawing conventions (what the extractors must read)

- Walls: closed 4-corner `LWPOLYLINE` on layer `DUVAR` (DXF) / closed path with
  line width 0.5 pt (PDF). Long axis = centre line, short side = thickness. Outer
  walls run corner to corner (they overlap at the corners); inner walls run face to
  face. `wenart.geometry.rectangle_to_centerline` does the conversion.
- Openings: block inserts `KAPI_80/90` on `KAPI`, `PENCERE_60/120/180` on `PENCERE`;
  the insert point is the opening centre on the wall centre line, the rotation is the
  wall direction, or the wall direction + 180° when the door swings to the other side.
  Door block: hinge at local (−w/2, 0), leaf line to (−w/2, w), swing arc of radius w
  from 0° to 90° around the hinge, so the door opens towards local +Y. Window block:
  two parallel lines 0.10 m apart plus the two end lines. In the PDF the same geometry
  is drawn with 0.35 pt lines (the door arc is the only curve on a page).
- Furniture: block inserts on `MOBILYA`; block names, types and sizes are in
  `wenart/synthetic/blocks.py: BLOCKS` (the only copy). Block local frame: rectangle
  centred at the origin, `size = [width (X), depth (Y)]`, front = −Y, so
  `front_deg = (270 + rotation) mod 360`. Each block draws its rectangle plus a short
  line parallel to the front edge (inset up to 50 mm). `BLOK_A` (1.2 × 0.5 m) has no known
  type: the truth lists it as `type: unknown`, `status: unverified`.
- Texts on `YAZI`: level title (`ZEMİN KAT PLANI`, `1. KAT PLANI`, `BODRUM KAT PLANI`,
  and `ZEMİN KAT MOBİLYA PLANI` for the furniture plan), `ÖLÇEK 1/100` to the right of
  the title, one room label per room inside the room (left baseline = insertion
  point). DXF text heights: labels 200 mm, title 500 mm, scale 300 mm, dimensions
  200 mm. PDF: 8 pt labels, 10 pt title, 9 pt scale, 8 pt dimensions.
- Dimensions on `OLCU`: a chain along the bottom and the left outer wall (segments
  between wall centre lines) plus the overall length further out. DXF: `DIMENSION`
  entities created with ezdxf's `add_aligned_dim` (stored as linear dimensions
  rotated to the direction of the two definition points, `dimtype` 0; the measurement
  is the distance between `defpoint2` and `defpoint3`), dimstyle `WENART`
  (`dimlfac 0.001`, `dimdec 2`, `dimdsep ","`, `dimzin 0`), `text = "<>"` except the
  deliberate override `3,99`. `wenart.synthetic.dxf_writer.dimension_printed_text`
  returns what a viewer prints. PDF: line, two extension lines, two 45° ticks and the
  text `5,30` (rotated 90° for vertical chains).

## Truth files

`truth/building.json` is schema-valid (`wenart.building.validate`) and holds what the
pipeline should produce. Rules used by the generator:

- Elements get one evidence entry per page that shows them. DXF: `layer` +
  `entity` (`LWPOLYLINE:<handle>`, `INSERT:<handle>`, `TEXT:<handle>`,
  `DIMENSION:<handle>`). PDF: `page` + `entity` (`path:<n>` or `char:<n>`). Rasters:
  `pixel_box` (+ `dpi` for scans) with `method: raster` for walls, openings and furniture
  footprints (deterministic image processing, Milestone 7; it was `ai` before), `method: ai` for furniture
  types and `method: ocr` for texts. The scan's scale is `dimension_text` from OCR-read dimension texts (the
  PNGs carry no dpi, so the `ÖLÇEK 1/100` note alone cannot give metres per pixel). Rooms get a second entry
  `method: derived`, `entity: derived-from:<wall ids>`.
- IDs follow docs/milestone2.md: `L-1`, `L0`, `L1`; `w_L0_001`; `d_L0_001`;
  `win_L0_001`; `r_L0_salon`, `r_L0_yatak_odasi`, `r_L-1_kiler_2`; `f_L0_001`; `c_001`.
  Room slugs use the whole normalised label (`wenart.building.room_id`).
- Heights, sill heights and furniture heights are `null` (not drawn). Wall `height`
  is the assumed ceiling height. `created_utc` and `pipeline_commit` are constants.
- For synthetic-03's Zemin Kat the DXF is the master: elements present in both
  documents carry both evidence entries; the window missing from the PDF has DXF
  evidence only and conflict `c_003`.

`truth/pages.json`: one entry per drawn page, including the hidden
`truth/plan.pdf` of synthetic-02 (`"hidden": true`; it is not a project document):
`{file, page, class, kind, level_id, level_label_raw, units, size, dpi,
scale_metres_per_unit, transform, H_building_to_pixels (rasters), texts, symbols,
walls, dimensions}`. Boxes are `[x0, y0, x1, y1]` in page units. `texts` carry
`role` (`title`, `scale`, `room_label`, `dimension`) and `symbols` carry `id`,
`type` (furniture type, `door` or `window`), `block`, `rotation_deg` and the entity.

## Known deviations and caveats

- PDF font is DejaVu Sans (embedded, from matplotlib's data folder), not Helvetica:
  reportlab's built-in Helvetica cannot encode `İ`, `Ş`, `Ğ`. Sizes follow the spec.
- `path:<n>` counts path drawing operations in emission order (border = 0, then
  walls, openings, furniture, dimensions). pdfplumber does not expose stream order
  and splits a path into `rects`, `lines` and `curves`, so match PDF elements by
  geometry (every box is in `pages.json`) and treat the index as a label.
  `char:<n>` is verified against `page.chars` order in the tests.
- The photo page has no single scale (`scale: null`, `transform_to_building: null`
  in building.json); use `H_building_to_pixels` from pages.json.
- Scans are ~1.4 MB each (noise does not compress well); the whole set is ~3.8 MB
  (synthetic-04 and -05 together ~0.5 MB, most of it the 78 KB style photo and the DXFs).
- real01 raster fixtures (Milestone 7 §4.4): `tests/fixtures/real01_raster/{real01-scan,real01-photo}/` are
  one-page projects made from the user's `projects/real01/real01.pdf` with
  `python -m wenart.synthetic.raster fixtures --pdf projects/real01/real01.pdf --page 1 --out
  tests/fixtures/real01_raster --name real01` (seeds 7101 scan, 7102 photo); `truth/raster.json` holds the
  PDF-points-to-pixels transform used to compare against the vector result.
- Previews: `results/synthetic/<project>_<file stem>_p<page>.jpg`, ≤ 1200 px wide,
  ≤ 300 KB (14 files for the six projects; synthetic-06's is rendered from its source DXF). The DXF previews are rendered from the
  written file with ezdxf's matplotlib backend. The names derive from the file stem,
  so two documents of one project need different stems: synthetic-04's PDF is
  `3_kat_plani_pdf.pdf` next to `3_kat_plani.dxf`.
- pdfplumber lists a straight-sided closed path that is not an axis-aligned
  rectangle under `curves` too: on synthetic-04's PDF page the 45° armchair is such
  a "curve"; the door arcs are the only paths with Bézier segments.
- Prototype record (2 Oct 2026, session scratch): synthetic-04/05 were prototyped
  end to end on CPU (ingest 0 problems against the truth, fit, decor, the AI-layout
  placer on the L-shaped Hol, a Blender CPU build of synthetic-04). Issues found
  there are fixed in Milestone 6 outside this generator (wall-face materials per
  room span, the windowless-room light position, searched cameras).
