# Edits the first-look inspectors could not express (kind or id gaps), for B3 after the first look

| project / view | difference | what was missing |
|---|---|---|
| real19 L1 | wall strips built on the thin ground-floor footprint rectangle across every perimeter room | the line sets of a shared plan region were not listed for L1-L3 (pack gap, being fixed) |
| real19 L1, L2 | the west flat has no entrance door from the stair hall; the drawing draws the wall unbroken | a door between two rooms where the drawing draws no gap: `opening_add` needs a gap id; a completion "door between room A and room B" (points at two room ids, inferred, code places it) |
| real19 L2 | no interior door in any flat (schematic plan: every interior wall is an unbroken double line) | the same completion, for every room with no access |
| real19 L0 | the lower east kitchen is built as an entrance hall | retype a room (room ids, type from a text id) |
| real19 L0 | the building entrance sits where a balcony is drawn | a building-wide entrance decision |
| real19 L0 (pack 2) | L0 is the typical plan cut to the ground footprint (right size, OTURUM 172 m2); plan region r3 was left out by the reader and may be the real ground-floor plan | a building-level look at left-out regions (`region_block` / `storey` on r3): the per-storey pack does not show r3 |
| real19 L0 | the west kitchen run pushes 0.8 m through the set-back facade wall | a furniture fit check on a storey derived from a typical plan (a drawn piece through a wall) |
| real19 L0 | a black slab in front of the entrance door | a build material fix (no id) |
| real19 L0 | pale ground pads under the balconies and in front of windows | the L0 balcony site areas carry `sa_` ids, not `os_` ids, so `outdoor_kind` cannot point at them |
| real13 east facade | one giant pointed-arch glazing over four storeys is built as stacked rectangular windows; round-headed windows are built rectangular | the head shape of an opening (arched, pointed) and a glazing that runs over several storeys |
| real13 east facade | arched shop windows glazed down to the ground are built with a high sill and a flat head | resize an opening (sill and head: the new `window_heights` kind covers part of it) and its head shape |
| real13 east facade | two chimneys where one is drawn; a drawn roof dormer is not built | roof elements (chimney, dormer): add, remove |
| real19 east facade | a chimney no drawing shows | the same |
| real13 north facade | every main window is drawn with a round-arched head and built rectangular; round windows (oculi) are built square | the same head-shape / shape kind for openings |
| real13 north facade | the tall arched frame round the stair bay is missing; the model has pilasters and bands the drawing does not show | facade relief (frames, pilasters, bands): add, remove |
| real13 north and south facades | wood cladding in the attic where the drawing shows plain render | `facade_material` (now built in B3) |
| real13 south facade | two tower bays with full-height glazing and arched tops above the roof are built as flat wall with a small window | a projecting bay / tower, or resizing an opening over a storey |
| real13 south facade | the roof starts at the attic floor instead of the top of the +14.20 cornice box | the facade pack lists no level-mark text ids, so `roof_spring` could not point at the +14.20 mark (pack gap) |
| real13 south facade | a balcony door drawn at another place than built; an extra narrow door | the facade pack has no plan crop to settle a plan-against-elevation conflict (pack gap) |
| real13 south facade | the shopfront's four arched bays are built as plain rectangular glazing | a shopfront style / bay shape |
| real13 west facade | the four-storey pointed-arch glazing built as separate windows per floor (breaker) | a glazing that spans storeys, with its head shape, read from the elevation |
| real13 west facade | the roof-storey edge overhangs the facade where the drawing is flush | a storey outline edit on the top storey (flush / no overhang) |
| real13 L-1 | free-standing structural columns drawn inside the shop are not built | a `column` role for a drawn closed outline (line_role answer) |
| real13 L-1 | a service shaft read as a stair room | retype a room |
