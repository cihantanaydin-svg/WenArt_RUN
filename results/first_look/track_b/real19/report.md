# First look 1B: real19

| step | count |
|---|---|
| views inspected (one inspector each) | 8 |
| differences a client would notice | 27 (11 major, 16 minor) |
| typed edits proposed by the view inspectors | 4 |
| differences with no kind or id to express them | 26 |
| edits after the building-level pass | 7 (dropped or merged: 1) |
| accepted by code (verify) | 3 |
| rejected by code (verify) | 4 |

## Differences, by view (worst first)

| view | rank | severity | difference | where | edit |
|---|---|---|---|---|---|
| facade_east | 1 | minor | The roof is cut back over the two recessed kitchen balconies of L3, which leaves a jagged, stepped eaves line in the middle of the east facade. The drawn outer line of the storey runs straight past those balconies. | east facade, roof over L3, middle two bays (kitchen balconies BALKON a:2.4m2) | i1 |
| facade_east | 2 | minor | The east walls of both corner living rooms (SALON a:21.13m2 and a:20.92m2) are built blank on L1-L3. The plans draw no opening symbols in any outer wall, so this cannot be checked. | east facade, L1-L3, the two wide bays between the corner and kitchen balconies | none |
| facade_east | 3 | minor | The ground floor (main entrance door d_L0_004, glazed opening win_L0_002, brown cladding, columns) is entirely inferred: no ground-floor plan is drawn, and only the footprint text OTURUM 172 M2 supports its set-back. | east facade, L0 | none |
| facade_east | 4 | minor | A chimney stands on the roof, but no drawing shows it. | roof | none |
| facade_north | 1 | minor | The ground floor's north front (four tall French windows with a 0.2 m sill, brown cladding and pilasters) is built from the typical plan. Block A has no ground-floor plan of its own (r3 was left out), so no drawing confirms or contradicts this front. | L0, north facade | none |
| facade_north | 2 | minor | Over the NE corner balcony at L3 the model builds a separate lower lean-to roof piece. In the plan the balcony lies inside the outer outline, so the main hip roof eaves would be expected to run over it. | L3, NE corner balcony (BALKON a:4.27m2), roof | none |
| facade_north | 3 | minor | The site has roads on the north and east sides only. The plan also names Asik Mahzuni Sokagi on the south side, and the model has no street there (seen on the bird's-eye views, outside this facade). | site, south side | none |
| facade_south | 1 | minor | The ground floor cannot be checked: no plan of its own is in the pack, so it was built from the typical floor, shrunk to the OTURUM 172 m2 footprint (set back 1.5 m on the south). It has brown cladding and four glazed doors with a 0.2 m sill under the overhan… | L0, south facade | none |
| facade_south | 2 | minor | The L1 corner balcony slabs have no dark slab edge, while the L2 and L3 balconies do, so the bottom balcony row looks different from the two above it. | L1, south-west and south-east corner balconies | none |
| facade_west | 1 | major | Over the south-west corner balcony the roof does not carry on as one hip: the main eaves stop at the recess and the top balcony gets a lower, separate dark roof piece (the bird's-eye views show the roof edge cut in around the balcony recesses). The drawn oute… | west facade, south end, above L3 (BALKON a:2.21m2) | i1 |
| facade_west | 2 | minor | The long west wall of the SALON (a:21.79m2) between the kitchen window and the balcony recess is blank on all three upper storeys, while every other room on this side has an opening. | west facade, L1-L3, Salon | none |
| facade_west | 3 | minor | The ground floor stands 1.06 m back from the upper storeys on the west (the neighbour side, with no street named on it). The area texts (OTURUM 172 M2 against NORMAL 253 M2) confirm an overhang overall, but not which sides it is on. | west facade, L0 under L1 | none |
| storey_L0 | 1 | major | L0 has no plan of its own. It is the typical plan r6 cut to the smaller ground footprint, which is right in size (172.6 m2 built against OTURUM 172 M2), so every room along the facade is about half its drawn size (SE salon 11.4 m2 against 20.92 m2, rooms of 5… | L0, whole storey, all four facades | none |
| storey_L0 | 2 | major | No room inside the three flats has a door. The west flat has no entrance from the stair hall, and bedrooms, bathrooms and kitchens are closed boxes, so the storey cannot be walked through. | L0 (and L1-L3, same region r6): west, NE and SE flats | none |
| storey_L0 | 3 | major | The kitchen run of the west Mutfak (sink, hob, tall unit) keeps its typical-floor length and pushes about 0.8 m out through the set-back west facade wall. From outside it shows as a white box standing out of the ground-floor facade. | L0, r_L0_mutfak_3, west facade | none |
| storey_L0 | 4 | minor | A flat black slab of about 1.2 x 1.8 m lies in front of the main entrance door d_L0_004. It is darker than any shadow and looks like a missing material. | L0, east facade at the entrance (Birey Sokagi) | none |
| storey_L0 | 5 | minor | The build put the building entrance hall (Bina Giris Holu) in place of the SE flat's drawn MUTFAK 10.86 m2, so that ground-floor flat has no kitchen. | L0, r_L0_mutfak (east side) | none |
| storey_L0 | 6 | minor | Pale paving pads sit on the ground: square ones at the four corners and the NE east side, under the upper balconies (sa_L0_balkon), and strips in front of each ground-floor window. Neither shows on the drawing for the ground floor. | L0, all facades at grade | none |
| storey_L1 | 1 | major | Dark strips about 10 cm wide run across the L1 floor and through most rooms along the ground-floor outline. In the drawing that line is only a thin projected outline of the smaller ground floor (OTURUM 172 M2 against NORMAL 253 M2), and the storey floor is on… | L1, all around the plate about 1.5 m inside the outer walls (oda_7, banyo_wc_3, mutfak_3,… | i1 |
| storey_L1 | 2 | major | The west flat (antre_2, oda_7, oda_5, dus, banyo_wc_3, mutfak_3, salon_2) has no entrance door from the stair hall, so it cannot be reached. The drawing does not draw this door either; only the two east flat doors (100/210) are drawn. | L1, west wall of the core between Kat Holü and antre_2 | none |
| storey_L1 | 3 | major | There are no interior doors: every bedroom, bathroom, kitchen and living room is sealed off from its entrance hall. The drawing draws no door openings in the interior walls either (a schematic sales plan). | L1, all three flats | none |
| storey_L2 | 1 | major | The west flat (Antre 7.14 m2, Mutfak 10.73, Salon 21.79, Oda 11.49, Oda 8.59) has no entrance door from the stair hall. The drawing draws the 100/210 entrance door only for the two east flats, and the model copies this, so the west flat cannot be entered. | L2, west flat, wall between Kat Holü (r_L2_oda_3_hall) and Antre (r_L2_antre_2) | none |
| storey_L2 | 2 | major | No room has an interior door. Every Oda, Salon, Mutfak and Banyo is closed off from its Antre, so nobody can walk from a flat's hall into its rooms. The drawing also draws closed double wall lines with no door gaps or swings. | L2, all three flats | none |
| storey_L2 | 3 | minor | The roof eaves follow the balcony notches of the upper floor plate (NE, east, SE and SW corners), which gives a jagged hip roof over the balconies. The plan does not draw this. | building roof above L3, east and south-west sides | none |
| storey_L3 | 1 | major | The west flat (Antre 7.14 m2, Mutfak 10.73, Salon 21.79) has no entrance from the stair hall. The hall corridor runs west and ends at a solid wall. The two east flats each have a drawn 100/210 entrance door. | L3, west end of the Kat Holü corridor next to Antre r_L3_antre_2 | i1 |
| storey_L3 | 2 | major | No room inside any of the three flats has a door or opening: bedrooms, bathrooms, kitchens and salons are sealed boxes. The drawing draws no interior doors either. | L3, all three flats | none |
| storey_L3 | 3 | minor | The stair on this top storey is built as a winder that climbs up ('to None'), but no storey or roof access is built above it. | L3, stair core f_L3_005 | none |

## The edits after the building-level pass

| id | kind | points at | answer | reason | confidence |
|---|---|---|---|---|---|
| storey_L1__i1 | completion | L1 | {"completion": "slab_cover"} | The L1 floor is split by dark gaps along the thin projected outline of the smaller ground floor (OTURUM 172 M2 against NORMAL 253 M2). The typical plan draws one continuous plate. Only L1 sits over that outline, and L2 and L3 show no such … | 0.4 |
| facade_west__i1 | completion | L3 | {"completion": "roof_outline"} | Inferred: the typical plan's outer line runs straight past the corner balconies (SW, NE, SE) and the east kitchen balconies, but the hip roof is notched around them, which gives a jagged eaves line on every side in both bird's-eye views. | 0.45 |
| storey_L3__i1 | completion | r_L3_antre_2 | {"completion": "door_from_twin"} | Inferred: the west flat (Antre 7.14) has no way in from the Kat Holu. The east flats' Antre rooms have drawn doors from the same hall, so the west flat's entrance belongs in the hall wall beside its Antre. | 0.35 |
| b1 | stair_route | f_L3_005 | {"from": "L3", "to": "none", "direction": "up", "top_of": "f_L2_005"} | L3 is the top storey and no storey or roof access stands above it, but the repeated typical stair climbs up into nothing. On L3 it is only the top flight of the stair from L2. | 0.4 |
| b2 | completion | r_L2_antre_2 | {"completion": "door_from_twin"} | Inferred, the same plan r6 as L3: the storey_L2 view finds the west flat unreachable from the Kat Holu (its no_edit asks for exactly this door_from_twin). The east flats' drawn entrance doors are the twin. | 0.35 |
| b3 | completion | r_L1_antre_2 | {"completion": "door_from_twin"} | Inferred, the same plan r6 as L3: the storey_L1 view finds no entrance from the stair hall into the west flat's Antre. The east flats' drawn entrance doors are the twin. | 0.35 |
| b4 | completion | r_L0_antre_2 | {"completion": "door_from_twin"} | Inferred, the same plan r6 as L3: the storey_L0 view finds that the west flat has no entrance from the stair hall. The east flats' drawn entrance doors are the twin. | 0.3 |

Dropped or merged by the building-level inspector:

- `facade_east` `i1`: The same kind and the same id (completion roof_outline on L3) as the facade_west proposal, which covers the east kitchen-balcony notches too. (merged into `facade_west__i1`)

Notes of the building-level inspector:

- r3 decided NOT to be block A's ground floor, so nothing is proposed for it. It names a street (temel sokak) that block A does not front (A fronts Turku, Birey and Asik Mahzuni, with block B on its west). Its lift stands east of the stair and its core sits in the east third, while A's lift stands west of a central stair, so the cores could not stack. It draws two flats and a large empty bay to its east instead of A's…
- No contradictions between views. Every storey view and facade view agrees that L0 is the typical plan cut to the OTURUM 172 M2 footprint, and the area texts support the upper storeys overhanging it.
- The west-flat entrance door is missing on every storey because they all read r6. Only storey_L3 found a kind for it, so b2, b3 and b4 apply the same door_from_twin to L2, L1 and L0 with each level's own room ids. Each points at the west flat's Antre, the room that has no door; the hall already has its doors to the east flats.
- These stay in the views' no_edit because no kind carries them: the missing interior doors (r6 draws none), the L0 kitchen run through the set-back west wall (furniture fit), the black slab at d_L0_004 (material), the L0 entrance hall in place of the SE kitchen, the pads under the balconies (sa_L0_balkon has no os_ id), the chimney, the missing street on the south side, and the balcony edge finish.

## What code did with them (verify, apply)

| edit | kind | verdict | code's message | views |
|---|---|---|---|---|
| v001 | completion | accepted | slab_cover at L1 [accepted, not applied in this round (recorded)] | storey_L1 |
| v002 | completion | accepted | L3 is the top storey: a roof is completed [accepted, not applied in this round (recorded)] | facade_west, facade_east, storey_L3 |
| v004 | stair_route | accepted | f_L2_005 of L2 arrives where f_L3_005 stands (100% of the footprints shared, 1.42 m from the foot); L3 is the top storey: the stair has nothing above to go on to: f_L3_005 is the top of the stair from L2 (L3 is the top storey: no level above can draw a room over it; f_L2_005 of L2 arrives where f_L… | storey_L2, storey_L3 |
| v003 | completion | rejected | no room of a level that draws doors lies on r_L3_antre_2 (same type, overlap 90%, area within 8%) | storey_L3 |
| v005 | completion | rejected | no room of a level that draws doors lies on r_L2_antre_2 (same type, overlap 90%, area within 8%) | - |
| v006 | completion | rejected | no room of a level that draws doors lies on r_L1_antre_2 (same type, overlap 90%, area within 8%) | - |
| v007 | completion | rejected | no room of a level that draws doors lies on r_L0_antre_2 (same type, overlap 90%, area within 8%) | - |

## The blind judges

| comparison | votes for before | votes for after | tie | verdict |
|---|---|---|---|---|
| v001__storey_L1 | 0 | 0 | 1 | tie (1 vote(s) not taken) |
| v002__storey_L3 | 0 | 0 | 1 | tie (1 vote(s) not taken) |
| v004__storey_L2 | 0 | 0 | 1 | tie (1 vote(s) not taken) |
| v004__storey_L3 | 0 | 0 | 1 | tie (1 vote(s) not taken) |

## Differences the inspectors could not turn into an edit

| view | difference | why no edit | kind it would need |
|---|---|---|---|
| facade_east | Blank east walls of the two corner SALON rooms on L1-L3 | The plans draw no window or door symbol in any outer wall, and view.json has no gap or line-set id at those walls. A window there would be a guess, not drawn evidence. | opening_add (needs a gap id or a drawn window symbol) |
| facade_east | Ground-floor entrance placed on the east street side (Birey Sokagi), with a glazed opening beside it | L0 has no plan of its own: the typical plan stands for it, and a separate plan (r3) was left out. Nothing in this packet confirms or contradicts the entrance side. | storey / repeat_of on a ground-floor plan region (not in this packet) |
| facade_east | Chimney on the roof | No drawing shows it, and no kind in kinds.md removes a roof element. | a roof-element removal kind (none exists) |
| facade_east | Facade materials (brown ground floor, white upper floors, dark slab edges on L2/L3 against a light L1 edge) | No elevation of this side is drawn, so there is no evidence for or against the materials. | none (material choice) |
| facade_north | L0 north front (openings, entrance, material) is inferred from the typical floor | Every plan in the pack is the same typical plan and none draws windows or doors on the north outer wall. No elevation or ground-floor plan is in the pack, so no drawn id contradicts the built L0 front. The upper storeys standing out by about 1.5 m agrees with… | region_block or storey on the ground-floor plan region r3 (not in this packet's ids) |
| facade_north | Lower lean-to roof piece over the NE corner balcony instead of the main hip eaves | No roof plan or elevation is drawn, and roof edits are building-wide (building session only). There is no roof id in view.json to point at. | completion roof_outline at building level |
| facade_north | No street on the south side, although the plan names Asik Mahzuni Sokagi there | This is a site edit outside this facade and only the building session may make it. view.json has no site or street id. | site / street placement (building session) |
| facade_south | The look of the ground floor and how far it is set back on the south (1.5 m) are not drawn: plan_L0 in the pack is the same typical plan as L1 to L3, and the only support is the OTURUM 172 M2 against NORMAL 253 M2 text. | The OTURUM and NORMAL texts do support upper storeys that overhang a smaller ground floor. But no drawing shows where the ground floor walls, openings or materials are. The left-out region r3 might be the real ground floor plan, but it is not an id in view.js… | repeat_of or region_block on the ground floor plan region (r3), if it is the ground floor of block A |
| facade_south | The L1 corner balcony slabs lack the dark slab edge that the L2 and L3 balconies have. | This is only how the slab edge looks, and the plans show no material. No kind in kinds.md covers a balcony slab finish. | none (a material or detail change, not a reading edit) |
| facade_south | On every storey the four south windows (win_L*_004, _005, _010, _011) are built as French windows with glass railings. The plans draw no window symbols in the outer walls. | Each window sits in the middle of its drawn room (Salon 21.79, Oda 11.41, Oda 9.68, Salon 20.92). Their places match the plan to within a few tens of cm, and no drawing gives their type or size, so there is nothing to correct against. | none |
| facade_west | The Salon's west wall has no window on L1-L3. | The plans draw no window symbols or gaps in any outer wall, so every opening on this side is inferred. There is no gap id, wall id or tag in view.json to point at, and nothing in the drawing asks for a window there. The balcony door already lights the room. | opening_add |
| facade_west | The ground floor is set back 1.06 m on the west, the neighbour side. | There is no plan of the ground floor. OTURUM 172 M2 matches the built 172.6 m2 plate, and no drawn line or level id says on which sides the set-back should be. I cannot tell from the drawings whether the overhang is right. | completion (hull_wall on L0) with a drawn ground-floor outline |
| facade_west | The ground floor's openings, its brown cladding and its piers are all inferred. | The ground floor has no plan or elevation of its own (the typical plan is repeated), so there is nothing drawn to compare them with. | none |
| storey_L0 | L0 is a cut-down copy of the typical floor and its rooms are about half the drawn size. | The drawing has no ground-floor plan here, and the cut follows the thin footprint line, which matches OTURUM 172 M2, so the outline is right. Only the room layout is a guess. Plan r3 was left out as fitting no block and could be the real ground floor, but r3 … | region_block or repeat_of on r3 (from the building session), if r3 is the Zemin Kat plan |
| storey_L0 | No doors inside the flats, and no entrance door for the west flat. | The plan draws only the two door swings at the core (100/210). Its interior walls are continuous double lines, and the listed gaps are corridor cross-gaps that were rightly dropped, so no gap or door symbol could carry an opening_add. The change would also re… | a door completion where the drawing draws none (no such completion value exists) |
| storey_L0 | The west kitchen run goes through the west facade wall. | This comes from the furniture fit: a drawn piece keeps the typical-floor footprint against the inset L0 hull. No structure kind fixes it. The tefris lines of the counter are already not built as walls. | furniture fit check on L0 (drawn piece through a wall: move or shrink, adjusted_by_ai) |
| storey_L0 | Black slab at the entrance door. | This is a material or asset problem in the build. There is no drawn line or id for it apart from d_L0_004, which itself is right. | none (build material fix) |
| storey_L0 | The SE flat's kitchen became the building entrance hall. | The build adds the ground-floor entrance on its own. There is no drawn ground plan to confirm or reject where it goes, and an edit on r6 ids would also change L1-L3. | none (building-session decision on the entrance placement) |
| storey_L0 | Ground pads under the balconies and in front of the windows. | The site areas carry the repeated id sa_L0_balkon rather than an os_ id, so outdoor_kind cannot point at them. I cannot tell from the pictures which stage made the window pads. | outdoor_kind not_outdoor (needs os_ ids for the L0 balcony areas) |
| storey_L1 | The west flat has no entrance door from the stair hall (Kat Holü) into antre_2. | The drawing draws the core's west wall as a continuous pair with no gap, swing or size tag there. No gap id or opening id stands at that place, and no kind adds a door where nothing is drawn. The flat cannot be entered, so a later inference stage or the archi… | opening_add on an undrawn door (a pixel box with no drawn gap), or a door completion for an unreachable flat |
| storey_L1 | No interior doors: the rooms of all three flats are closed off from their antre. | The plan draws no door openings in the interior walls. The listed gaps (gp_L0_0xx) are line-end gaps inside rooms or corridors, not doorways, so making them openings would be wrong. Doors need an inference rule (one door per room onto its hall), not a drawing… | a per-room door completion (no current kind fits) |
| storey_L2 | West flat has no entrance door from the Kat Holü | The drawing has no gap, swing or 100/210 tag in the double wall between the hall and Antre 7.14. The listed gaps near it (gp_L0_020, gp_L0_031) cross the corridor and are not doors, so an opening_add would have nothing drawn to resolve to. It is a drawing omi… | an inferred door completion on a wall with no drawn gap (e.g. completion door_from_twin that copies the drawn… |
| storey_L2 | No interior doors between halls and rooms | The plan is a simplified sketch with continuous wall pairs and no door gaps or symbols. The view's gaps (gp_L0_018 to gp_L0_045) are collinear-line breaks across corridors or room faces, not doors. opening_add needs a drawn gap or symbol, so no id can carry i… | a completion kind for inferred interior doors (one door from each Antre into each room it bounds) |
| storey_L2 | Roof notched over the balconies | Building-wide roof edits come only from the building session, and the storey plan gives no roof evidence. | completion roof_outline in the building session |
| storey_L3 | The flats have no interior doors, so every room is sealed (model and drawing agree, but the flats cannot be walked through). | The typical plan draws no interior door, swing or gap. The listed gaps (gp_L0_018..045) are spans inside rooms between wall ends, not doorways, so no id marks where a door belongs. | opening_add (an inferred interior door per room, with no drawn gap to point at) |
| storey_L3 | On the top storey the stair climbs up with nothing above it. | The stair_route top-of form needs the id of the L2 stair, which is not in this view's id list. I also cannot see whether the stair cuts into the roof (the plan is cut at 1.2 m). | stair_route (from L3, to none, top_of the L2 stair) |
