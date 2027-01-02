# ADR 0011: Rendered Sprite Art

Date: 2026-12-28
Status: Accepted

## Context

ADR 0005 painted every sprite in the browser with Canvas 2D gradients. The result reads clearly but stays an illustration: materials are suggested rather than lit, people are assembled from rounded shapes, and motion advances once per simulation tick. The owner asked for graphics that reflect real life, at a level that would impress someone who makes such art for a living, and chose two things when asked: art rendered from 3D models, over refining the painters or moving to a live 3D engine, and a classic hawker centre look (round coloured tables, yellow stools on black posts, terracotta and grey tiles, lightbox signs, orange roof steel) over the previous teal hall.

## Decision

Draw the world from **sprites rendered ahead of time from 3D models**, and keep the painters as the fallback. This reverses the medium of ADR 0005 and its rule that no art files ship. The oblique view, the grid, footprints, hit testing, saves and content IDs are unchanged.

- **Pipeline.** `tools/bake/` models every stall, placeable, person, dish and piece of the hall in Python and path-traces it in Blender with one camera and one sun, soft under the roof and crisp outdoors. `pack.py` crops the results into WebP pages and a manifest, `public/art/atlas.<hash>.json`. Every file the game loads from the manifest is named after its content, so the service worker can keep it from one release to the next; only the welcome card's picture, which the style sheet names, is not. Baking is an authoring step on a workstation: neither the build nor CI needs Blender, and the packed output is committed.
- **Runtime.** `src/game/runtime/render/baked/` holds the art library (`library.ts`, `manifest.ts`, `keys.ts`, `startup.ts`), smooth motion between simulation ticks (`motion.ts`), the building around the hall (`surround.ts`), the light through the day (`light.ts`), seats pulled in to their tables (`seating.ts`) and `BakedWorldView` (`world.ts`, with the scenery, objects, stalls, people and effects in modules of their own), a sibling of `WorldView` with the same contract. The hall opens painted if the art takes longer than eight seconds; loading is tried again in the background, and the scene changes over when it succeeds. The pages of stalls and people who are no longer drawn leave memory after a minute, and the high-contrast view, which is painted, holds none of them. Lower-end mode loads every page at half size; changing the quality mode fetches the other size and swaps it in, while the canvas keeps the pixel density it started with until the page is reloaded.
- **Fallback.** The Canvas 2D painters stay. They draw the world when the art cannot be loaded, when the high-contrast setting is on (flat, outlined shapes serve it better than photographic ones), and in the headless tests.
- **Motion.** People glide between ticks at the display's frame rate, and their stride follows the ground they cover, so feet do not slide. This is presentation only: the simulation stays at its fixed 10 Hz step and never reads it.
- **Third-party sources.** Some models are built on scans and base meshes released under CC0. Only CC0 material may be used, checked per asset, and each source is listed in [ASSET_PROVENANCE.md](../release/ASSET_PROVENANCE.md). The sources themselves are not redistributed.

## Rationale

Path-traced sprites give real light, contact shadows and materials at the cost of drawing one image, so a phone shows the same picture as a desktop. A live 3D engine would add a renderer, larger downloads and a lower ceiling on image quality for a camera that never turns. Keeping the painters costs little, keeps the high-contrast mode honest, and lets the game start when the art is missing.

## Consequences

- The download grows by the size of `public/art/`, recorded in [TEST_REPORT.md](../TEST_REPORT.md). The game waits only for the pages its first view needs and loads the rest when they are first drawn. Once the game itself is ready for offline play, the service worker downloads the rest of the art in the background into a cache that outlives updates; a player who goes offline before that finishes may miss some art, and sees the painted hall if the first view's pages are not there.
- New content needs a model as well as an authored record. A test checks that every stall, placeable rotation and dish has its sprites, so a missing one fails in CI rather than in play.
- The art is no longer reproducible from the repository alone, because the CC0 sources are downloaded separately.
- Human visual, cultural and similarity review of the new art remains open, as before.
