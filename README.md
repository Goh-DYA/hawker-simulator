# Hawker Balance

Hawker Balance is a local-first desktop browser game about building and operating an original Singapore-inspired community dining hall while learning to compare nutrition trade-offs. Players arrange stalls and facilities, plan menus and reviewed recipe variants, then watch a deterministic customer simulation reveal service and nutrition decisions without labelling dishes good or bad.

The current release candidate is fully free and contains no accounts, advertising, analytics, payments, loot boxes, energy systems, or server-dependent mechanics.

## Key features

### Build and manage the hall

The main workspace combines a tile-based centre, live operational readouts, and a catalogue of visually distinct furniture and facilities.

### Watch a live service

Customers choose stalls, form separate queues, carry visible meals, find reserved seats, eat, return trays, and leave through the active exit. The light follows the clock from a sunlit morning to a lamplit evening.

![A full-size hall seen close up, with guests queueing at the stalls and a table cleaner at the tray return](docs/images/rendered-close-up.webp)

![A full-size hall after dark, lit by its own lamps, with the street lamps on outside](docs/images/rendered-closing.webp)

![Hawker Balance planning view with the centre map, management dashboard, and furniture catalogue](docs/images/hawker-overview.webp)


### Manage each food stall

Every operating stall displays its queue count. Players can select a cardinal automatic route or draw a custom obstacle-safe line with bends. Players can also curate each menu, compare values for listed servings, and tune reviewed recipe variants while price and service timing remain stable.

![The stall management panel and an L-shaped custom queue route in the game world](docs/images/hawker-custom-queue.webp)

### Plan for a different day every day

Each day after the opening day brings a fictional neighbourhood happening, such as an office move-in week, a school sports day, a community football final or a monsoon shower, drawn from a seeded shuffle bag so no day repeats the one before. The Today strip shows the card, the day's lunch and dinner rushes, last orders and tomorrow's forecast. At rush hour, seats and tray returns matter: guests leave trays behind when no return is close, and a table-cleaning crew clears them. From day 3 a food writer may visit to review one stall and award a Writer's Pick plaque.

![The Today strip with the lunch rush under way, queues forming at both stalls, and tomorrow's forecast of a heatwave afternoon](docs/images/hawker-lunch-rush.webp)

At the end of each day, the Service Review names why guests left early and one thing to try tomorrow.

![The Service Review after the opening day, with guests served, guests who left early and why, and the tip to add queue capacity](docs/images/hawker-service-review.png)

### Guide guest movement

The Route editor lets players paint preferred walking lanes across clear floor tiles. Guests use the guides for every leg of a visit when practical, while obstacle-safe fallback routing keeps incomplete lanes from trapping them. Route guides are saved, undoable, and reserved from blocking furniture and stall queues.


## Launch content

- Original operational stalls, each with its own menu
- Named dishes, each with a released source nutrition profile and separate Health and Star ratings
- Reviewed nutrition variant families that expose selectable recipe preparations
- Meaningfully distinct placeable catalogue items
- Customer archetypes described by visit goals
- 1 top-down neighbourhood-hall map theme
- English localization for every record

The current counts are in the [content catalogue](docs/design/CONTENT_CATALOGUE.md#roster-counts).

The validator counts catalogue entries by distinct gameplay definition, not by recolour. It checks links, IDs, assets, localization, collisions, rotations, unlocks, affordability, and behavioural uniqueness.

## Technology and direction

- TypeScript 5.9, React 19, Next 16, Vinext/Vite 8
- Phaser 4.2.1 for the world, camera, input, and rendering
- Pure deterministic TypeScript simulation core
- IndexedDB journal + backup saves through `idb`
- Versioned service worker and install manifest
- Vitest unit, integration, content, soak, and simulation-budget tests
- Square grid seen in a 3/4 oblique view at real-world scale
- Painted, illustrated 2D sprites generated from code-native recipes (see [docs/design/VISUAL_OVERHAUL_PLAN.md](docs/design/VISUAL_OVERHAUL_PLAN.md))

The UI remains semantic HTML around the game canvas so essential controls, settings, menus, status, focus, and text scaling remain accessible.

## Requirements

- Node.js 22.15 or newer
- npm 10 or newer
- A current desktop browser

## Run

```powershell
npm ci
npm run dev
```

Open `http://localhost:3000`.

Controls:

- Drag the map to pan; wheel or `+`/`-` to zoom.
- Arrow keys move and follow the keyboard build cursor.
- `Enter` places, selects, or toggles a preferred route tile; `R` rotates, `Esc` finishes/cancels, and `U` undoes.
- Choose **Route** to paint or erase preferred guest lanes with the pointer or keyboard cursor.
- `Space` pauses while the world has focus.
- The HTML controls expose build, stall, menu-planning, nutrition, insight, speed, save, and settings actions.

## Validate

```powershell
npm run typecheck
npm run lint
npm test
npm run validate:content
npm run build
npm run test:ssr
```

The single release gate runs the complete sequence:

```powershell
npm run test:release
```

The repeatable 80-agent benchmark is part of `npm test` and prints a `BENCHMARK_RESULT` JSON record. Browser FPS, memory, and offline restart claims must still be measured on described hardware; the Node benchmark is not a substitute for browser profiling.

## Production

```powershell
npm run dev          # development
npm run test:release # full release gate
npm run build        # Cloudflare Worker build
npm run build:vercel # native Next.js build for Vercel
npm run start        # serve the Vinext production build
```

GitHub Actions verifies both production targets, publishes pull-request previews to Vercel, stages `main` as an immutable Production deployment, and waits for a protected approval before promotion. The Cloudflare Worker output is written to `dist/`; Vercel packages the native Next.js build separately. Both paths stamp the service worker with a deterministic content hash so code, content, and cached assets move together.

Before enabling deployments, follow every **User action** in the [deployment and rollback runbook](docs/DEPLOYMENT.md). Also review the [release checklist](docs/release/RELEASE_CHECKLIST.md) and [known issues](docs/KNOWN_ISSUES.md).

## Offline and saves

The first successful production load installs an application shell and warms every observed runtime chunk, including Phaser, through an acknowledged service-worker cache transaction. A waiting update is warmed and verified before the game offers “Save & update.” Player progress is stored separately in IndexedDB with versioning, checksums, serialized writes, an active slot, a backup slot, core migrations, and export/import tools.

Private browsing, denied storage, or quota failures can make persistence temporary. The game degrades to unsaved play and reports the limitation without collecting any personal information.

## Project documentation

The [documentation index](docs/README.md) lists every document and the facts each one owns. Start with:

- [Project status](docs/KNOWN_ISSUES.md#project-status)
- [Game design](docs/design/GAME_DESIGN.md)
- [Technical design](docs/TECHNICAL_DESIGN.md)
- [Art bible](docs/design/ART_BIBLE.md)
- [Content catalogue](docs/design/CONTENT_CATALOGUE.md)
- [Nutrition data and educational-use policy](docs/design/NUTRITION_DATA.md)
- [Cultural review checklist](docs/release/CULTURAL_REVIEW.md)
- [Accessibility](docs/release/ACCESSIBILITY.md)
- [Test plan](docs/TEST_PLAN.md) and [test report](docs/TEST_REPORT.md)
- [Performance budget](docs/TEST_PLAN.md#performance-budget) and [performance evidence](docs/TEST_REPORT.md#performance-evidence)
- [Security and privacy](docs/SECURITY_AND_PRIVACY.md)
- [Changelog](docs/CHANGELOG.md)

## Release status

The working content `1.7.0` source expands the stall, dish, and nutrition catalogue ([counts](docs/design/CONTENT_CATALOGUE.md#roster-counts)), with condition-aware Health ratings alongside taste-and-popularity Star ratings. Its supported-runtime working-source gate and both local production builds pass ([test report](docs/TEST_REPORT.md)), and the remaining blockers are in [known issues](docs/KNOWN_ISSUES.md). The project must not be described as production-approved until the current source/artifact publication record and exact Chrome/Edge/Firefox, offline restart/update, render performance, long-soak, accessibility, cultural, security, and qualified legal/privacy review evidence are complete. The Node benchmark does not measure the renderer's full-frame redraw and per-frame text recreation, and no human or external approval is implied by the internal checklists.

## License and provenance

All game identity, procedural audio cues, copy, and stall names are original project work. The world's art is rendered from original 3D models, some of them built on CC0 models, textures and character assets that are not redistributed. Generated nutrition content is a reviewed transformation of operator-supplied source snapshots; the raw datasets are not redistributed. Dependency versions and licenses come from `package-lock.json` and each package's license file; before distribution, a complete license and attribution inventory must be generated from the lockfile and bundled, as the [release checklist](docs/release/RELEASE_CHECKLIST.md#security-privacy-culture-and-legal) requires. Asset provenance is in [docs/release/ASSET_PROVENANCE.md](docs/release/ASSET_PROVENANCE.md).
