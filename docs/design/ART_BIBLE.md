# Art Bible

Status: rendered-sprite direction implemented (December 2026, [ADR 0011](../decisions/0011-rendered-sprite-art.md)); human visual, cultural and similarity review pending
Selected direction: sprites rendered from 3D models of a classic hawker centre, in a 3/4 oblique view over the square grid. The painted sprites of [ADR 0005](../decisions/0005-painted-sprite-rendering.md) remain as the fallback and the high-contrast view

## Decision comparison

Scores are 1 (poor) to 5 (strong) for a solo-developed browser game.

| Style | Clarity | 80-item effort | Animation effort | Performance | Consistency | Distinctiveness | Total / 30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Shape-led vector-like 2D | 5 | 5 | 4 | 5 | 5 | 4 | 28 |
| High-resolution painted sprites | 4 | 2 | 2 | 3 | 2 | 5 | 18 |
| Isometric pixel art | 3 | 2 | 2 | 4 | 3 | 4 | 18 |

| Perspective | Placement | Seat visibility | Occlusion | Depth complexity | Animation workload | Accessibility | Total / 30 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Orthographic top-down | 5 | 5 | 5 | 5 | 5 | 5 | 30 |
| Isometric | 3 | 3 | 2 | 2 | 3 | 3 | 16 |
| Three-quarter/dimetric | 3 | 3 | 3 | 3 | 2 | 3 | 17 |

The selected pairing gives unambiguous footprints and interaction cells, minimal occlusion, reusable geometry, and consistent production without licensed sprite packs. Distinctiveness comes from color, silhouette, local architectural cues, signage rhythm, food vessels, and animated activity rather than perspective tricks.

## Visual principles

- Read the function before the detail: tables, seats, stalls, bins, tray returns, and paths have distinct silhouettes.
- Use shape plus color for selection, validity, cleanliness, and state.
- Keep floors low-contrast; interactive objects have stronger edge/value separation.
- Avoid faux-Chinese type, generic “Asian” motifs, caricature, flags as cuisine shorthand, and borrowed brand trade dress.
- Depict a contemporary, cared-for communal space with practical infrastructure.
- Rendered sprites are the final medium, and the code-painted view is an intentional second one for high contrast and as the fallback; debug boxes and text labels are not final art.

## Rendered sprite medium

Every stall, placeable, person, dish and piece of the building is a 3D model in `tools/bake/`, path-traced in Blender into a sprite and packed into `public/art/`. The rules the models follow:

- **Scale.** One Blender unit is one tile, about one metre. Furniture keeps real sizes; people stand 1.2 to 1.4 times life size and dishes about 1.4 times, so both read at play zoom.
- **Projection.** The camera is orthographic and looks north from 55 degrees above the floor. A square tile stays square on screen, and a point `z` tiles high is drawn `0.7 z` tiles further up (`HEIGHT_SCALE`). Footprints stay exact on the grid.
- **Light.** One sun from the north-west, rendered two ways: broad and soft for everything under the roof, high and crisp for the street and the garden. Shadows fall to the south-east and are part of the sprite, except those of people, of things hung from the roof and of whatever stands outdoors, which are separate sprites on the floor; the outdoor ones fade as the sun sets. Shiny surfaces reflect a dim hall rather than an open sky, which is what keeps stainless steel grey.
- **Time of day.** `light.ts` paints a small picture of the light that is multiplied over the scene. By day the garden is in full sun, the roof throws its shadow to the south-east, and the hall darkens a little towards its middle, with paler strips under its clear roof sheets. From about 18:00 the sky turns gold and then blue, while the hall's fittings and the street lamps light the floor and spill out over the footpath. The change is smooth and follows the simulation clock.
- **Materials.** Laminate, melamine, stainless steel, zinc, glazed and quarry tile, teak, rattan, moulded plastic, cloth and foliage each have a recipe, the common ones in `kit.py` and the rest beside the models that use them. Colour varies slightly within a surface; nothing real is one flat tone.
- **Setting.** A classic centre: green and orange laminate tables, yellow stools on black posts, terracotta walkways between grey seating bays, lightbox signs with food photographs, tiled low walls with terracotta coping, orange roof steel under a cut-away roof edge, and trees, coconut palms, flowering hedges, footpaths and a road outside. It is built from features shared by many centres and copies no single one; every name on a sign is fictional.
- **Seating.** The grid keeps a seat in the middle of its tile, but the picture pulls it, its diner and its reserved ring in to the nearest table (`seating.ts`), so people can reach their food. This changes the drawing only.
- **People.** Twenty-six guests, eighteen stallholders and three cleaners, varied in age, build, skin tone, hair and dress. Who a guest is depends on their ID alone, never on their persona, spending or health condition.
- **Food.** Each dish is modelled from its ingredients in the ware it is served in, at three stages from full to nearly finished. The menu boards and the HUD use photographs of the same models.
- **Motion.** People move between simulation ticks at the display's frame rate, with a twelve-frame walk whose stride follows the ground covered. Fans, water, steam and the light on the hall move by the simulation clock, so pausing freezes them, and reduced motion holds them still.
- **On-map guidance.** Queue lines, reserved seats and waiting times are drawn on the floor, as tape and rings under people's feet. Only the symbols that ask something of the player float above a guest's head; selecting a guest shows theirs at any time.
- **Rotation.** Every rotation that looks different is rendered on its own, because the light does not turn with the object. A round stool has one picture and a plain bench two.

`tools/bake/README.md` explains how to bake and pack. The rest of this document describes the painted view where it says so, and both views otherwise; where it gives sizes or frame counts for people, they are the painted view's.

## Painted sprite medium (fallback and high contrast)

The art is painted once per texture by pure Canvas 2D painters (`src/game/runtime/art/`) and drawn as retained Phaser sprites, instead of being redrawn from vector primitives every tick. The audit, direction, palette and work packages are in [VISUAL_OVERHAUL_PLAN.md](VISUAL_OVERHAUL_PLAN.md). The rules the painters follow:

- One key light from the north-west: lit top-left edges, shaded bottom-right, a soft contact shadow offset to the south-east.
- A 3/4 oblique view: horizontal surfaces are seen from above, the south faces of everything are visible below them, and height rises upwards from the footprint into up to 16 px of overhang above it. Footprints stay exact on the grid; nothing is painted outside a footprint's sides or bottom.
- Real-world scale inside the footprint: a stool seat is about 18 px across, a chair about 24 px, a 1×1 table top about 40 px. Seats are centred `SEAT_HEIGHT` above their tile centre and table tops lifted by `TABLE_TOP_LIFT`, so a diner drawn at the seat sits on it with the plate on the table top.
- Textures are painted per rotation; sprites are never rotated, so light and front faces stay consistent. Stalls are cutaway buildings in a back and a front layer around the vendor.
- Materials over outlines: terrazzo, laminate with a chrome edge, brushed stainless steel, zinc roofing, timber grain, moulded plastic and foliage each have a recipe; outlines are thin and tinted, and become thick ink only in high contrast.
- Sprite sheets carry the animation: customers have four facings by nine poses (stand, three walk frames, sit, carry and three carrying walk frames), vendors eight south-facing poses, the table-cleaning crew ten poses (the guests' stand, walk and carries plus two frames wiping a table, in a shared teal-and-amber uniform so staff never read as guests), fans six blade positions. The simulation tick selects the frame; reduced motion holds the still frame.
- Atmosphere is additive presentation: a multiply tint follows the operating-day clock, lamp pools pulse over the floor, steam rises from preparing stalls and hot meals, and a sparkle marks each sale. None of it feeds the simulation.
- Textures are painted at the device pixel ratio of the quality mode (2 on standard, 1 on lower-end) and reviewed with `tools/paint-gallery.ts`.

## Canvas and grid rules

- Logical tile: 48 × 48 pixels at 100% camera scale.
- Character standing footprint: one tile. A painted body stays inside roughly 28 × 40 pixels; a rendered one stands 57 to 72 pixels tall and overlaps the tile behind it.
- Geometry aligns to whole or half pixels at the reference scale.
- Pivot: footprint bottom-center for objects; feet center for people.
- Depth order: floor → markings → low furniture → agents/props → tall fixtures → effects → selection overlays.
- Objects may show height and an upper surface, but never imply an isometric footprint.
- Interaction cells use external overlays, not permanent markings baked into art.

## Palette and contrast

Core environment:

| Role | Hex |
|---|---|
| Warm plaster | #F4E7D3 |
| Cool tile | #D8E4DF |
| Ink | #263238 |
| Teal | #167D7F |
| Vermilion accent | #D95D39 |
| Mustard accent | #D5A021 |
| Leaf | #4F7D4A |
| Deep shadow | #18323B |

State colors are provisional and must pass contrast checks:

- Valid: teal plus check/solid outline.
- Invalid: vermilion plus cross/hatched footprint.
- Warning: mustard plus triangle/dashed outline.
- Selected: high-luminance cream plus double outline.

Never encode cuisine, customer identity, satisfaction, or accessibility need through skin tone or a single color.

## Shape language

- Stalls: strong rectangular canopy/lightbox silhouette, open service edge, unique two-shape emblem, no real logos.
- Tables: broad horizontal top with leg cues; seats remain visually detached.
- Facilities: industrial rounded rectangles, explicit opening/handle symbols.
- Plants/decor: organic clusters and asymmetry, secondary to navigation.
- UI icons: 2-pixel-equivalent rounded stroke, solid state fill, 24-pixel minimum source box.
- Food: vessel first, then the two or three ingredients that identify the dish, and steam or a highlight.

## Character system

Characters are modular: body/base, skin-tone palette, hair/head covering, top, bottom, optional accessory, carried tray/food, and reaction mark. Variation rules deliberately mix components without tying clothing, age, spending, patience, or food preference to ethnicity.

Use four cardinal facings. Walking may mirror east/west only if asymmetric accessories remain correct. Seat alignment uses the authored seat point and facing. Carry props attach at a shared chest/hand anchor; trays stay level. Walking aids are optional visual components and must not reduce service logic to a stereotype.

## Animation contract

The table is the painted view's contract. The rendered view walks in twelve frames tied to the ground covered, and holds the other poses as `tools/bake/bake_people.py` lists them.

| Animation | Frames | FPS | Loop | Interrupt rule |
|---|---:|---:|---|---|
| idle / queue idle / seated idle | 2 | 2 | yes | any safe state transition |
| walk | 4 | 8 | yes | on tile arrival or replan |
| order / wait | 3 / 2 | 6 / 2 | order no, wait yes | after transaction / target loss |
| carry food | 4 | 8 | yes | preserve tray attachment |
| sit down / stand up | 3 / 3 | 6 | no | atomic except target invalidation |
| eat / drink | 4 / 3 | 6 / 5 | bounded loop | on meal timer completion |
| positive / negative reaction | 3 | 6 | no | may skip in reduced motion |
| return tray / leave | 3 / walk set | 6 / 8 | no / yes | release prop then path |
| stall idle / prepare / cook / serve | 2 / 4 / 4 / 3 | 2 / 6 / 6 / 6 | yes / bounded / bounded / no | service state boundary |

All runtime animation definitions must additionally specify facing, pivot, prop anchor, transition, and asset reference. Reduced-motion mode substitutes static state poses and removes bobbing, flashes, and large reaction movement while preserving timing.

## Environment theme: Community Courtyard

A fictional sheltered neighbourhood centre uses terracotta and grey floor tiles, orange roof steel, tiled low walls, warm stall fronts, communal tables, ceiling fans, practical lighting, tray-return stations, hand-wash points, plants, and expansion bays suggested by shuttered perimeter panels. It references functions and spatial patterns, not a specific real centre.

Starting, early, mid, and late layouts reuse the same kit. The tutorial starts with two stalls, a small communal seating cluster, clear entrance spine, tray return, bin, and hand-wash cue. Early layouts add one bay and a second seating pattern; midgame introduces cross-aisles, queue shaping, and ambience zones; late layouts use the full perimeter while retaining multiple exits and readable service lanes. Expansion changes boundary treatment rather than introducing another theme.

## Audio direction

Audio is warm, useful, and low-fatigue: a restrained room-tone bed, occasional crockery and fan texture, short original stall loops keyed to prepare/cook/serve, soft footsteps, distinct build/invalid/undo/save cues, and sparse customer reactions. Do not use stereotyped musical shorthand or source recordings copied from real centres.

Mix buses are Master, Music, Ambience, Effects, and UI. Music is optional and never required for rhythm or progression. Spatial panning is gentle; critical cues also have visual/text equivalents. Standard mode allows up to 16 voices and lower-end mode 8. Reduced-motion does not alter timing; mute never blocks feedback. Every file or synthesized recipe needs a provenance row, loop-point check, peak/normalization check, and license review.

## Asset delivery and review

Each asset needs a stable source recipe, runtime reference, footprint, pivot/depth anchor, license/provenance row, contrast inspection, and screenshot at reference and minimum viewport. Before release, remove debug geometry, broken references, accidental brand resemblance, illegible text, and mixed visual conventions. Final approval requires human visual and cultural review; neither is complete.
