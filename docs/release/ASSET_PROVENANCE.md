# Asset Provenance Register

Status: Content `1.8.0` source inventory updated; its automated recipe validation passes; human visual, cultural, and legal review pending

## Policy

All shipped art and audio must be original and reproducible from repository source, or accompanied by explicit compatible license evidence. The rendered art of [ADR 0011](../decisions/0011-rendered-sprite-art.md) is original modelling built partly on CC0 sources, listed under [Third-party sources of the rendered art](#third-party-sources-of-the-rendered-art); nothing under another licence may enter it. Research/reference images are never copied into runtime assets. Cultural research links are references only and do not grant reuse rights. Real hawker brands, centre layouts, menu boards, certification marks, photos, logos, music, and recordings are excluded without written permission.

| Asset class | Intended source | Runtime form | License / rights | State |
|---|---|---|---|---|
| Rendered world: hall, surroundings, stalls, placeables, people, dishes, menu photographs, thumbnails and the welcome picture | Original models and scenes in `tools/bake/`, path-traced in Blender 5 through the `bpy` module, December 2026 | WebP pages, thumbnails and the manifest in `public/art/` | Project-original modelling over the CC0 sources listed below | Implemented; a test checks that every content item has its sprites; human visual, cultural and similarity review pending |
| Fallback view: world and expansion boundaries | Original TypeScript/Phaser procedural geometry following [ART_BIBLE.md](../design/ART_BIBLE.md) | Canvas-generated floors, walls, entrance, and exit | Project-original | Implemented; repeated-expansion development-browser evidence captured; exact-production review pending |
| Fallback view: stalls and placeables | Original semantic recipes in `src/game/runtime/visuals/` (`placeable.ts` and `vendor.ts`) and procedural renderers in `src/game/runtime/render/` | Canvas geometry plus CSS catalogue previews | Project-original | Content `1.8.0` defines 18 stall identities and 98 placeables, with automated recipe tests that pass ([TEST_REPORT.md](../TEST_REPORT.md)); exhaustive browser and human visual/cultural review remains open |
| Fallback view: characters and reactions | Original modular procedural recipes with archetype and lifecycle-state variants | Canvas geometry | Project-original | Exactly 12 archetype appearances and 11 state poses covered by automated tests; moving/reduced-motion signatures present; human visual review pending |
| Fallback view: food and vessels | Original dish recipes derived from authored food sprite, container, portion-colour, and steam metadata; factual reference only | Canvas geometry | Project-original | Content `1.8.0` defines 91 dishes with authored food/vessel metadata, including the cast-iron hot plate, with automated recipe tests that pass ([TEST_REPORT.md](../TEST_REPORT.md)); the complete browser gallery and human visual/cultural review remain open |
| Queue overlays and editor | Original runtime geometry and DOM controls | Canvas lines/cells/badges plus HTML controls | Project-original | Counts, automatic routes, cardinal directions, bends, and saved custom paths implemented; development-browser screenshots captured |
| UI icons | Original geometric SVG/CSS | SVG/CSS | Project-original | Implemented |
| App icon | Repository-authored SVG | public/icons/icon.svg | Project-original; final visual review pending | Present |
| Social share card | Original fictional hawker-centre illustration for social previews | public/og.png, 1731 × 908, SHA-256 `F372FE01C02080F235962DB6FD70C76D95970CBC51018C2927C13F13A2D10F06` | Project-original | Present; text/composition inspected, human similarity/brand/cultural review pending |
| Fallback view: environment/background | Original Community Courtyard kit | Canvas geometry | Project-original | Implemented; visual review pending |
| Adaptive music, ambience, and audio cues | Repository-authored deterministic synthesis in `src/game/audio/AudioDirector.ts`; filtered oscillators, seeded phrase cycle, state-aware layers, and bounded gain buses | Web Audio nodes generated at runtime; no recorded or downloaded assets | Project-original | Implemented; automated lifecycle checks and human browser/peak-level review pending |
| Fonts | System font stack for the interface; Inter and JetBrains Mono (SIL Open Font License 1.1) set the words on rendered signs | No bundled font; the lettering ships only as pixels in the art | Platform-provided; OFL | Implemented |
| Dependencies | npm lockfile packages | Bundled code | Package license files; before distribution, a complete license and attribution inventory must be generated from `package-lock.json` and bundled (see the [release checklist](RELEASE_CHECKLIST.md#security-privacy-culture-and-legal)) | Locked; npm audit results are recorded in [TEST_REPORT.md](../TEST_REPORT.md#dependency-audit); legal review pending |

Development-browser screenshots are verification artifacts rather than shipped art. They are retained in a local archive outside the repository and indexed under [Screenshot evidence](../TEST_REPORT.md#screenshot-evidence) in `TEST_REPORT.md`.

## Third-party sources of the rendered art

The sources are downloaded separately and are not redistributed; only renders of the finished models ship. No attribution is required for CC0 material; the credit is given anyway.

| Source | Used for | License | Items |
|---|---|---|---|
| [Poly Haven](https://polyhaven.com/license) models | Foliage and trees, and a few props in stalls, cleaning bays and the street | CC0 1.0 | `anthurium_botany_01`, `calathea_orbifolia_01`, `fern_02`, `jacaranda_tree`, `periwinkle_plant`, `tree_small_02`, `WetFloorSign_01`, `all_purpose_cleaner`, `bleach_bottle`, `plastic_bottle_gallon`, `cardboard_box_01`, `plastic_broom`, `plastic_crate_01`, `plastic_crate_02`, `plastic_crate_03`, `plastic_monobloc_chair_01`, `water_manhole_cover`, `wooden_bowl_01` |
| Poly Haven textures | Floor, road, grass and stone surfaces, recoloured and re-laid as tiles | CC0 1.0 | `clean_asphalt`, `concrete_pavement`, `granite_tile`, `leafy_grass`, `red_brick_pavers`, `terrazzo_tiles` |
| [MakeHuman](https://static.makehumancommunity.org/) base mesh, targets, skins, hair and clothes | Bodies, faces, hair and most garments, reshaped and recoloured; aprons, caps, headscarves, glasses and bags are project-original | CC0 1.0, checked in the licence line of each asset's own files; an asset whose files disagree is not used | The assets named in `tools/bake/cast.py` and `tools/bake/humans.py`. The community packs also hold assets under AGPL and CC BY, which must not be used |
| MPFB (MakeHuman Plugin for Blender) | Tool that assembles the bodies while baking | GPL-3.0-or-later code, used only as a tool; the base mesh it carries is CC0 | Not shipped |

Photographs of hawker centres were studied as references for materials, proportions and light. None was copied, traced or used as a texture.

## Per-asset required fields

Before an external or generated file is accepted, add:

- asset ID and exact path;
- creator/tool and creation date;
- source recipe/project file where applicable;
- source references and confirmation that no protected source was copied;
- license, attribution text, and license file/path;
- modifications;
- cultural/brand review status;
- final reviewer/date and runtime references.

## Release audit

- [ ] Every authored placeable, all 18 stalls, all 91 dishes, each archetype, and each lifecycle state expected by content `1.8.0` is represented in automated recipe inventories that pass on the supported runtime.
- [x] Development-browser captures exercise the starter scene, live service/food, queue overlays/editor, and repeated expansion geometry.
- [ ] Every runtime visual/audio path has a register row or is generated from registered code.
- [ ] No orphaned, test, debug, or starter asset ships.
- [ ] No real logo, certification mark, recognizable stall trade dress, or copied menu.
- [ ] A complete license and attribution inventory, including transitive dependencies, is generated from the frozen `package-lock.json`, and every required notice and full license text is bundled/published (tracked in the [release checklist](RELEASE_CHECKLIST.md#security-privacy-culture-and-legal)).
- [ ] Human cultural and visual review is recorded.
