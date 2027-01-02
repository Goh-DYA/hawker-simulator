# Test Report

Report date: 2027-01-02
Build/commit: Content `1.8.0` working source with the rendered art; working source validated with Node.js `v22.24.0`; commit/publication record pending
Release verdict: **NO-GO pending exact-production browser/offline QA and required human reviews**

This document owns the dated test and gate evidence; other documents link here instead of restating results (see the [documentation index](README.md)). Release blockers are listed in [KNOWN_ISSUES.md](KNOWN_ISSUES.md), and content counts in [CONTENT_CATALOGUE.md](design/CONTENT_CATALOGUE.md#roster-counts).

Scope note: this report records the content `1.8.0` working-source gate, retains the content `1.7.0`, `1.6.0`, `1.5.0`, `1.4.0` and `1.3.0` gates as previous records, and retains the earlier content `1.2.0` evidence below as a labelled historical baseline. Working-source builds and a targeted development-browser pass are not exact-production, offline, performance, or human-review evidence.

## Rendered-art validation

The hall, stalls, furniture, food and people are drawn from sprites rendered in 3D ([ADR 0011](decisions/0011-rendered-sprite-art.md)). Content, saves and the simulation are unchanged.

| Check | Result |
|---|---|
| Date and Node.js version | 2027-01-02, Node.js `v22.24.0` (Linux) |
| `npm run typecheck`, `npm run lint`, `CI=true npx vitest run`, `npm run build`, `npm run test:ssr` (the steps of `test:release`) | **Pass**: typecheck, lint with no warnings, 127 Vitest files / 1,646 tests (1 skipped: the gallery-fixture generator), Vinext build, 2 rendered-output/offline-shell assertions |
| `npm run build:vercel` (native Next.js Vercel build) | **Pass on the second run**. The first run compiled, then Next.js 16.4.3 exited with an error to announce its own security advisories |
| `npm audit --omit=dev --audit-level=high` | **Pass**, with two moderate findings: `next` 16.4.3 (fixed in 16.5.3) and the `semver` inside `sharp` |
| `ruff check`, `ruff format --check` and `mypy` on `tools/bake/` | **Pass** |
| Service-worker build ID (Linux build) | `c87a4b9bd2d2` |
| `benchmark-80-agents` mean and p95 per fixed step | 0.111 ms and 0.125 ms |
| Size of `public/art/` | 19.6 MB in 126 sprite groups |
| Art loaded before the starter hall opens | 6.9 MB, against a budget of 2 MB |
| Texture pixels in use on standard quality | 42 million in the starter hall and 67 million in a full hall with 16 stalls, about 220 MB and 360 MB with mipmaps, against a budget of 128 MB; lower-end mode uses a quarter of the art's share, and the high-contrast view holds none of it |

The download and memory figures exceed the [budgets](TEST_PLAN.md#budgets), which were set when the world was painted in the browser. Whether they hold on real devices is unmeasured.

A development-browser pass (Chromium with a software renderer) looked at the small and the full-size hall at midday, dusk and night, at 1x and 2x pixel density, and at a phone-sized viewport; played the tutorial, building and an open centre; and compared bursts of 40 consecutive frames for flicker. The only abrupt change found was a guest turning a quarter in one frame. A second pass on 2027-01-02 switched high contrast on and off in a full hall, changed the quality mode while playing, blocked the art at the start and let it recover, moved the tile cursor with the keyboard, and found no missing texture. That renderer ran at 3 to 15 frames a second, which says nothing about real hardware: the frame rate on a graphics card or a phone and offline play in a real browser remain unmeasured, and no person has reviewed the art.

## Content `1.8.0` working-source validation

Content `1.8.0` expands the furniture catalogue to 98 placeables unlocking across levels 1 to 30, tapers the seat comfort, ambience and cleanliness ratings instead of capping them, and runs the operating day from 10:30 to 20:30 with a closing wind-down and core save schema V6 ([ADR 0010](decisions/0010-ten-hour-day-closing-and-save-v6.md)).

Gate results on the landed source:

| Check | Result |
|---|---|
| Date and Node.js version | 2026-11-02, Node.js `v22.23.4` (Linux) |
| `CI=true npm run test:release`: typecheck, lint with no warnings, Vitest files / tests, Vinext build, rendered-output/offline-shell assertions | **Pass**: typecheck, lint with no warnings, 113 Vitest files / 1,519 tests (1 skipped: the gallery-fixture generator, which runs only with `GALLERY_REGENERATE=1`), Vinext build, 2 rendered-output/offline-shell assertions |
| `npm run validate:content` | **Pass** (17 tests) |
| `npm run build:vercel` (native Next.js Vercel build) | **Pass** |
| Service-worker build ID (Linux build) | `193910db9e0d` |
| `benchmark-80-agents` mean and p95 per fixed step | 0.097 ms and 0.102 ms |

Seeded runs of the real starter centre (3 world seeds × 8 days, plus a high-reputation variant) on the ten-hour day sent no guest home at closing, left nobody in the hall at 20:29.9, and had the last guest arrive around 19:11.

## Content `1.7.0` working-source validation

Content `1.7.0` re-weights the meal Health ratings ([ADR 0009](decisions/0009-whole-profile-overall-health-rating.md)) and makes plain thosai the thosai family's default.

Gate results on the landed source:

| Check | Result |
|---|---|
| Date and Node.js version | 2026-10-20, Node.js `v22.22.0` (Linux) |
| `CI=true npm run test:release`: typecheck, lint with no warnings, Vitest files / tests, Vinext build, rendered-output/offline-shell assertions | **Pass**: typecheck, lint with no warnings, 108 Vitest files / 1,365 tests (1 skipped: the gallery-fixture generator, which runs only with `GALLERY_REGENERATE=1`), the Vinext build, and 2/2 rendered-output/offline-shell assertions |
| `npm run build:vercel` (native Next.js Vercel build) | **Pass** |
| Service-worker build ID (Linux build) | `7003e02fa6cd` |
| `benchmark-80-agents` mean and p95 per fixed step | 0.117 ms and 0.127 ms |

The generated nutrition snapshot is review revision 5, `dataVersion` `sg-1bc212db6eda-c87987b4281c-r5` (sha256 `4e3c59f186f78cd157472a954b0bd38eb5c1771c75d014883d65bd038f41d07e`): 171 released profiles (0 quarantined) across 23 variant families for 91 dishes, with two or three `healthReasons` on every profile and a top-level `dailyReference`. Its ratings differ from the round-3 panel chair's reference output (sha256 `87a66486f93bf47d22ba3ffc49d898ac351f4e90890f2fb25d75bf4e7fd63d5d`) only in the thosai family, where the plain and masala thosai profiles exchange their profile IDs, variant IDs and review notes; every rating and other profile is identical, and the reference's meal rating parts have since been replaced by the health reasons. The goldens moved intentionally, each in the commit that moved it, with the reason in its message: the generated nutrition sha, the content goldens, the importer's varied-fixture sha, the runtime fresh-export, re-import, open-run, multi-day and pressure core hashes and the input test's core hash (guests' outcome snapshots copy `healthRating`), the runtime and Dishes-panel snapshots, the gallery save's data version and stored thosai default, the gallery-variants render digest (the plain thosai painting) and the content version.

**Plain thosai is the default (owner decision).** Under the new rating, masala thosai, then the default, rated 3.8 (3.794 unrounded) against plain thosai's 3.7 (3.711), so its family broke the rule that a default rates strictly below another option. The panel proposed a closed test exception; the owner instead made plain thosai the default: the dish keeps `dish.masala-thosai` but is named Thosai, maps to the plain 'Thosai' row (Lab, 1 piece, 156 g), lists masala thosai as the rank-2 option and costs $3 (plain thosai $2.50 at Rajarani, Daniel Food Diary, April 2026; [DISH_PRICE_SOURCES.csv](design/DISH_PRICE_SOURCES.csv)). The test has no exception mechanism, and all 23 families pass it.

### Review panel verification

The results below come from the round-3 review panel: five AI agents (a clinical dietitian, a nutrient-profiling methodologist, a Singapore food culture and consumer reviewer, a public-health evidence reviewer, and a game economist and player-experience lead) whose 76 proposals a chair agent ruled on. They are internal checks on the chair's reference worktree, made before the plain-thosai decision, not the landed-source gate above, and not a qualified nutrition review or a human Singapore cultural review, both of which remain release gates. No browser pass was run for this change.

Verified by the panel chair on the reference worktree:

- The full Vitest suite in CI mode passed (108 files, 1,352 tests passed, 1 skipped), including the 80-agent benchmark; `npm run typecheck` and `npm run lint` were clean and `npm run validate:content` passed.
- All 147 meal ratings matched an independent recomputation of the model, with no mismatch. All 24 drink profiles, every condition rating and every intent fit were unchanged.
- **No guest behaviour moves.** Some runtime core hashes move only because guests' outcome snapshots copy `healthRating` into the state. With every `healthRating` key stripped, the open run, the two-day run at speed 10 and input tests (11) and (14) produced 14 checkpoint hashes identical to those under the previous ratings. The core goldens did not move.
- **The owner's pair**: chicken congee 3.9 (3.871; previously 3.3) and char siew rice 3.8 (3.758; previously 3.7).
- **Locked orderings**: no meal holding 2,000 mg of sodium or more rates above congee (the highest is Teochew fish dumpling soup, 3.831 at 2,029 mg); the 23 meals holding two limit nutrients at two thirds of a day or more rate at most 2.2; every meal rates at or above its lowest condition and at most 2.2 above it on displayed values; the 30 local swaps hold (thinnest: cheng tng above green bean soup by 0.349); and tau huay > ice kacang > chendol, poached ≥ roast chicken rice, clear above milky fish bee hoon and chap chye above babi pongteh still hold.
- **Synthetic anchors**: the lean serving 4.6 (4.5887), the on-budget serving 2.6 (2.5719), the lean serving with ⅔, 1, 1.5, 2 and 3 days of sodium 3.8, 3.5, 2.7, 2.2 and 1.2, and the on-budget serving with 2 days of sodium 1.0 against 2.2 for the lean one. Raising any limit nutrient of a released meal by ×1.05 to ×3 never raised its rating, and raising fibre or protein by ×1.2 to ×4 never lowered it.

Re-computed on the working source after the plain-thosai decision, with the importer's own rating module (by the implementing agent, not the panel):

- Every meal rating, condition rating and the distribution below are unchanged by the decision, which moves no profile's values.
- **Defaults**: 23 of 23 families pass both parts of the default rule. Thosai's margin (masala thosai 3.794 against plain thosai 3.711, 0.083 unrounded) is now the thinnest, ahead of chicken chop (0.089), ban mian (0.110) and bak chor mee (0.152). The weight grid in [ADR 0009](decisions/0009-whole-profile-overall-health-rating.md#documented-properties) was re-run with plain thosai as the default.
- **Price-health**, across the 91 dish defaults: the Spearman correlation between price and Health rating is −0.366 (−0.421 under content `1.6.0`; the check requires at most zero). 29 dishes rate 3.5 or above, and 26 of them cost no more than the Student Saver's $6.50 mid budget; the three above it are protein-led seafood plates with little sugar: sambal grilled squid $10 (4.2), black pepper crab $20 (3.6) and sambal stingray $12 (3.5).

Distribution of the 147 meal ratings, before (content `1.6.0`) and after:

| | Before | After |
|---|---|---|
| Mean / standard deviation | 2.32 / 0.89 | 2.74 / 0.93 |
| Range | 1.0-4.5 | 1.0-4.8 |
| At 4.5 or above / 3.5 or above / below 3.0 / 1.5 or below / at 1.0 | 1 / 17 / 107 / 34 / 17 | 3 / 36 / 88 / 19 / 9 |
| Moves | – | 43 rise by more than 0.5 (the largest by 0.8), 90 by 0.1-0.5, 11 unchanged, 3 fall (mee soto −0.4, prawn noodle soup −0.1, seafood tom yum ban mian −0.6) |
| Kendall τ against before | 1.00 | 0.90 |

Calibration against front-of-pack systems, Spearman over the 147 meals (the panel's figures; reported, not tuned to, and not a validation claim):

| Comparator | Before | After |
|---|---|---|
| FSA traffic lights (per 100 g; portion criteria only above 100 g) | 0.783 | 0.728 |
| FSA per-portion reds | 0.788 | 0.752 |
| Nutri-Score 2023 points (per 100 g; fruit, vegetable and legume share unknown, so 0 points) | 0.341 | 0.291 |
| LIM per serving (saturated fat/22 + sugar/50 + sodium/2,000, uncapped) | 0.832 | 0.877 |
| LIM plus energy/2,000 | 0.855 | 0.899 |
| Mean of the condition ratings | 0.958 | 0.964 |

The mean rating falls monotonically across the Nutri-Score grades (A 4.10 → 4.30, B 2.90 → 3.32, C 2.26 → 2.64, D 1.95 → 2.52, E 1.75 → 2.17) and the FSA per-portion red counts (none 3.29 → 3.71, one 3.03 → 3.40, two 2.42 → 2.89, three 1.61 → 2.04).

Tracked player metrics (reported, not locked):

| Metric | Before | After |
|---|---|---|
| Meals rated above all four of their condition ratings / below all four | 0 / 16 | 6 / 0 |
| Condition-dominance inversions (panel figure) | 17 | 9 |
| Rated 3.5 or above with a condition rating below 2 | 0 | 6: soto ayam, black pepper crab, Teochew fish dumpling soup, bak chor mee soup, sui kow mee soup, sliced fish porridge |
| Match rate for a condition guest at a dish rated 3.5 or above (panel figure; n) | 0.81 (17) | 0.71 (36) |
| Rated 3.5 or above while holding at least a full day of a limit nutrient | 0 | 3: soto ayam 3.6, Teochew fish dumpling soup 3.8, bak chor mee soup 3.5 |
| Per-serving dominance inversions (panel figure) | 76 | 68 |
| Meals at 1.0; families with two or more options at 1.0 | 17; – | 9; 1 (yong tau foo, 5 of 7) |
| Stalls with a default dish rated 3.5 or above / with any option at 3.5 or above | 12 / 14 | 14 / 15 |
| Families keeping a previous top option among their top options | – | 22 of 23; only thosai's top option changes, from plain thosai (now the default) to masala thosai (rank 2) |

The match-rate fall is mitigated by the "Health rating by condition" disclosure, which shows each condition's rating, and by the tooltip, which names the nutrient behind a low one, such as "High in sodium" ([NUTRITION_DATA.md](design/NUTRITION_DATA.md#health-reasons)).

## Content `1.6.0` working-source validation

Gate results on the landed source:

| Check | Result |
|---|---|
| Date and Node.js version | 2026-10-20, Node.js `v22.22.0` (Linux) |
| `CI=true npm run test:release`: typecheck, lint with no warnings, Vitest files / tests, Vinext build, rendered-output/offline-shell assertions | **Pass**: typecheck, lint with no warnings, 107 Vitest files / 1,304 tests (1 skipped: the gallery-fixture generator, which runs only with `GALLERY_REGENERATE=1`), the Vinext build, and 2/2 rendered-output/offline-shell assertions |
| `npm run build:vercel` (native Next.js Vercel build) | **Pass** |
| Service-worker build ID (Linux build) | `21d2a5947bb9` (after the alternate-level respacing; `846bf8405a46` before it) |
| `benchmark-80-agents` mean and p95 per fixed step | 0.095 ms and 0.082 ms (0.101 ms and 0.112 ms before the respacing) |
| Landed `src/content/nutrition.generated.json` byte-identical to the panel chair's reference (sha256 `b0cd79d05beb67303add9b0f9bc8a28b63b756305203d0470a12737ef7016b9b`) | **Byte-identical** |
| Re-pinned in the commit that moved each one, with the reason in its message: the fried-fish keys and art; the content, nutrition and importer pins; the runtime export, core and input hashes (data version, defaults and the intent-fit re-rank); the runtime and app snapshots; the gallery, gallery-variants and day-2 render digests; and the content version |

The generated nutrition snapshot is review revision 4, `dataVersion` `sg-1bc212db6eda-c87987b4281c-r4`: 171 released profiles (0 quarantined) across 23 variant families for 91 dishes, rated by the unchanged guideline-anchored model of [ADR 0007](decisions/0007-guideline-anchored-nutrition-ratings.md) and [ADR 0008](decisions/0008-snack-basis-edible-density-and-source-plausibility.md). The goldens that moved are the nutrition snapshot and importer pins (171 profiles, 23 families), the ratings fixture, the content golden, the stall, vendor, art-table, food and dish-visual pins, the render digests (an intentional art change) and the runtime and app snapshots (visual keys and counts).

### Review panel verification

The results below come from the round-2 review panel, five AI agents (a clinical dietitian, a methodologist and data auditor, a Singapore food culture reviewer, a game economist and an art and integration lead) whose 140 proposals a chair ruled on. They are internal checks on the chair's reference worktree, not the landed-source gate above, and not a qualified nutrition review or a human Singapore cultural review, both of which remain release gates. No browser pass was run for this change.

Verified by the panel chair on the reference worktree:

- `npm run validate:content` passed 17 of 17 checks; `tsc --noEmit` was clean; ESLint with `--max-warnings=0` was clean on `src/content`, `tools/nutrition`, `tests/content` and `src/game/runtime/rules.ts`.
- **Price-health**, across the 91 dishes: the Spearman correlation between price and Health rating is −0.421 (the check requires at most zero). 16 dishes rate 3.5 or above, and 15 of them cost no more than the Student Saver's $6.50 mid budget; the exception is sotong panggang at $10, as in content `1.5.0`. Every dessert ($2-3) costs less than the cheapest noodle dish ($4), and the $2 floor binds only for kopi and you tiao.
- **Defaults**: 23 of 23 variant families pass both parts of the default rule (the default rates strictly below another option, and some option is at least 0.3 higher overall or no lower overall and at least 0.5 higher on one condition), run over the generated families.
- **Star ratings**: all 91 equal round1(1 + 4 × (0.65 × quality + 0.35 × demand)).
- **Starter probe** (not committed): five world seeds, seven operating days, speed 10, re-run on the final content; the result is identical to the economist's integrated run, and day-5 and day-7 XP are within −0.88% to +2.20% of content `1.5.0`.

  | Seed | Day 5 XP / level | Day 7 XP / level |
  |---|---|---|
  | default | 4,422 / L7 | 5,818 / L8 |
  | 11 | 4,435 / L7 | 5,806 / L8 |
  | 222 | 4,412 / L7 | 5,803 / L8 |
  | 3333 | 4,424 / L7 | 5,872 / L8 |
  | 44444 | 4,613 / L7 | 6,172 / L8 |

From the economist's integrated career runs, accepted by the chair but not re-run by it:

- **Unlock reach**: greedy and moderate builders unlock and buy every tendered stall on its tender day. The late level gates are reached around level 14 on days 11-12, level 16 on days 14-15, level 18 on days 17-18, level 20 on days 20-21, level 22 on days 22-24, level 24 on days 25-27 and level 26 on days 29-30, so the tender, not the level, set when an engaged builder's late stalls arrived on the panel's schedule. That schedule was later respaced so that every stall after the first five unlocks on alternate levels (6 to 30, level cap 32); these career runs were not repeated on it ([KNOWN_ISSUES.md](KNOWN_ISSUES.md#open-gameplay-balance-issues)).
- **Light builder** (about two seats per stall): the Straits Hearth chain may wait on reputation, and Harbour Ember was not reached by day 40 on three seeds; [KNOWN_ISSUES.md](KNOWN_ISSUES.md#open-gameplay-balance-issues) records it.

## Content `1.5.0` working-source validation

On 2026-10-19, Node.js `v22.22.0` passed `CI=true npm run test:release` (typecheck, lint with no warnings, 107 Vitest files / 1,199 tests, the Vinext build, and 2/2 rendered-output/offline-shell assertions) and the native Next.js Vercel build. The deterministic generated nutrition snapshot (review revision 3, `dataVersion` `sg-1bc212db6eda-c87987b4281c-r3`) contains 116 released profiles across 14 variant families for 67 dishes, rated by the guideline-anchored model with the snack basis, edible-portion density, gated credits and source plausibility rules ([ADR 0008](decisions/0008-snack-basis-edible-density-and-source-plausibility.md)); it matches the review panel chair's reference output on every rating, intent fit, nutrient value and serving amount. The Linux build stamps service-worker build ID `0a6468deeee5`. The `benchmark-80-agents` Node run reported a mean of 0.087 ms and a p95 of 0.103 ms per fixed step.

The goldens moved intentionally, one change per commit: the nutrition snapshot and importer pins (revision 3), the content and app snapshots (the 2025-26 street prices, four dish names, copy, tags and three Star inputs, and the removed unused economy fields), the seeded-simulation, runtime and render digests (prices and the two service XP per sale), and the content golden for the `1.5.0` version. `tests/content/prices.test.ts` checks every price against [DISH_PRICE_SOURCES.csv](design/DISH_PRICE_SOURCES.csv) and the two price-health checks: a Spearman correlation of −0.33 between price and Health rating, and 10 of the 11 dishes rated 3.5 or above within a Student Saver's $6.50 mid budget.

A seeded economy probe (not committed) ran the landed state at speed 10 for seven operating days on five world seeds (the default and 11, 222, 3333 and 44444). Every seed reached level 7 on day 5 and level 8 on day 7. Day-5 XP was 4,317-4,654 (mean +3.9% against the previous prices), day-5 takings were 1,868-1,917, and price turn-aways on day 5 fell from about 100 to 1-3. Cash runs about 6% behind on day 5 and 9% behind on day 7; [KNOWN_ISSUES.md](KNOWN_ISSUES.md#open-gameplay-balance-issues) records it. The four-member review panel's checks were made by AI agents and are internal; no browser pass, qualified nutrition review or human cultural review was run for this change.

## Content `1.4.0` working-source validation

On 2026-10-19, Node.js `v22.22.0` passed `npm run test:release` (typecheck, lint, 105 Vitest files / 1,183 tests with `CI=true`, the Vinext build, and 2/2 rendered-output/offline-shell assertions) and the native Next.js Vercel build. The deterministic generated nutrition snapshot (review revision 2, `dataVersion` `sg-1bc212db6eda-c87987b4281c-r2`) contains 116 released profiles across 14 variant families for 67 dishes, rated by the guideline-anchored model ([ADR 0007](decisions/0007-guideline-anchored-nutrition-ratings.md)); the generated service-worker build ID is `878719bdd051`. The `benchmark-80-agents` Node run reported a mean of 0.069 ms and a p95 of 0.076 ms per fixed step.

Seeded runtime runs at speed 10 compared the content with the base commit: five operating days earned 2,786 revenue (2,764 before) and reached level 7 in both, so the content change leaves the economy's pace in place. Two independent internal reviews (clinical-style and Singapore cultural) checked the final ratings and roster; their remaining findings are in [KNOWN_ISSUES.md](KNOWN_ISSUES.md#open-nutrition-data-and-rating-issues). No browser pass was run for this change.

## Content `1.3.0` working-source validation

On 2026-07-20, the supported bundled Node.js `v24.14.0` runtime passed typecheck, lint, 29 Vitest files / 181 tests, the five-environment Vinext build, 2/2 rendered-output/offline-shell assertions, and the native Next.js Vercel build. The deterministic generated nutrition snapshot contains 104 released profiles across 14 variant families, and the generated service-worker build ID is `7d3da6d67b11`.

A targeted 1280 x 720 development-browser pass inspected the Nutrition Lens, separate Health and Star badges, all 12 nutrient fields including `Trace`, four condition-specific ratings, six Nasi Lemak variants and their trade-off summaries, and a selected high-cholesterol guest with personalized fit and a `+0.06` satisfaction effect. The browser recorded no warning or error console messages. This pass did not cover every stall or dish presentation, 1024 x 640, secondary browsers, offline restart/update, storage faults, accessibility assistive technology, performance profiling, or human cultural review.

## Structural refactor validation

On 2026-10-17, the behaviour-preserving structural refactor (branch `refactor/structural-tech-debt`) passed on Node.js `v22.22.0` (Linux): typecheck, lint, 70 Vitest files / 764 tests including the seeded-simulation, save, runtime, draw-call, input, save-store, server-rendered markup, content and nutrition-importer goldens, the five-environment Vinext build, 2/2 rendered-output/offline-shell tests, and the native Next.js Vercel build. The goldens, which pin the pre-refactor behaviour, pass unchanged. The Linux build stamps a different service-worker build ID from a Windows build, because the stamp hash depends on the platform (see [KNOWN_ISSUES.md](KNOWN_ISSUES.md#deferred-engineering-debt)), so no build ID is recorded here. This is automated working-source evidence only; it is not exact-production, browser, offline or human-review evidence.

## Painted-sprite overhaul validation

On 2026-10-18, the graphical overhaul of [ADR 0005](decisions/0005-painted-sprite-rendering.md) passed `npm run test:release` on Node.js `v24.19.0` (Windows): typecheck, lint with no warnings, 95 Vitest files / 1,019 tests, the five-environment Vinext build and 2/2 rendered-output/offline-shell tests; the native `npm run build:vercel` build also passed. The draw-call goldens in `tests/game/runtime/createHawkerRuntime.render.test.ts` were re-baselined once, intentionally, because every texture is now painted by the new painters and stall names, gate labels and the closed sign are painted into textures instead of drawn as labels; all other goldens, including the seeded-simulation and save goldens, pass unchanged, so no game rule or save changed. The painter suites under `tests/game/runtime/art/` check that every stall, placeable, dish, variant and person paints at every rotation and frame, deterministically and distinctly, inside its texture, with meals inside each table's top, vendors opposite the service tile and seats smaller than tables. A 1440 x 900 development-browser pass covered the planning and open centre, a custom L-shaped queue, seated diners with meals on the table tops, the painted catalogue thumbnails and the tutorial; the README screenshots were refreshed from it. The Windows build stamps service-worker build ID `9e01025680f8` (platform-dependent, see [KNOWN_ISSUES.md](KNOWN_ISSUES.md#deferred-engineering-debt)). This is working-source and development-browser evidence only; browser performance profiling, exact-production checks and the human visual and cultural review remain open.

## Dependency audit

This section is the single record of dependency-audit results; other documents link here instead of restating them.

On 2026-10-18, after the security dependency updates recorded in [CHANGELOG.md](CHANGELOG.md), the production-only audit passed and the all-dependencies audit still failed at the `--audit-level=high` threshold:

| Audit | Command | Result on 2026-10-18 |
|---|---|---|
| All dependencies | `npm audit --audit-level=high` | **Fail** (exit 1): 10 vulnerabilities (8 high, 2 moderate, 0 critical) |
| Production only | `npm audit --omit=dev --audit-level=high` | **Pass** (exit 0): 0 vulnerabilities |

All eight high findings come from one advisory, [GHSA-vfj7-8cjw-p6xm](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm) in `braces` (stack exhaustion on deeply nested brace patterns), which affects every published version up to the latest, 3.0.3, so no patched release exists. It reaches the tree only through development tooling: `eslint-config-next` → `@next/eslint-plugin-next` → `fast-glob` → `micromatch` → `braces`, and `vinext` → `vite-plugin-commonjs` → `vite-plugin-dynamic-import` → `fast-glob`. No released version of `eslint-config-next` 16.x or `vinext` drops `fast-glob`, and `npm audit fix --force` would downgrade `eslint-config-next` to 14.x, which does not support this setup. The two moderate findings are `vitest` and `@vitest/mocker` 4.1.10 (GHSA-82fw-gwwq-j7x9, fixed in 4.1.11), left open because npm 10.9 fails to resolve the 4.1.11 upgrade (an Arborist peer-set error). Because these findings reach only development tooling, CI gates on the production-only audit (`npm audit --omit=dev --audit-level=high` in `.github/workflows/vercel.yml`), which passes; the all-dependencies result is recorded here until `braces` publishes a fix or the two dependents stop using it.

The refactor with the updated lockfile passed `CI=true npm run test:release` on Node.js `v22.22.0` (typecheck, lint with no warnings, 73 Vitest files / 771 tests with all goldens unchanged, the Vinext build, and 2/2 rendered-output/offline-shell tests), the native `npm run build:vercel` build, and the full Vitest suite (73 files / 771 tests) on Node.js `v22.15.0`. The built Vinext stylesheet keeps the same content-hash file name and size as before the updates (`index-DQ7IifU3.css`, 91,261 bytes). Earlier audit records, including the 2026-10-17 result of 30 vulnerabilities (1 critical, 23 high, 6 moderate) for all dependencies and 6 (1 critical, 4 high, 1 moderate) for production only, are superseded by this result.

## Evidence status

The content `1.2.0` source snapshot integrated the queue, preferred-route editor, expansion, graphics, food, animation, and utility changes alongside 12 stalls, 46 dishes, 80 placeables, 12 archetypes, and 300 English localization entries. Every stall and dish in that snapshot had a unique primary visual reference. Its local-browser passes inspected the expandable 12-persona roster, seven live mixed visitors, and the route editor at 1024 × 640 with no client-console errors. A 1280 × 720 stall pass also inspected compact and 5 × 3 facades, four simultaneously operating vendors, closed shutters, active-menu food changes, reduced motion, high contrast, and standard/lower-end quality without game console warnings or errors. These are targeted development-runtime checks, not exhaustive human or exact-production review.

The route-efficiency correction was also checked in a deterministic 360-second production starter-layout run. The retained 50 ratings averaged 88.2, ranged from 75.83 to 95.83, and contained no score below 50; average travelled distance was 34.16 tiles. This run separately exposed that the 120-second visit cap can interrupt served guests during eating or tray return, which remains an open balance issue rather than part of the route score.

Recorded content `1.2.0` supported-runtime evidence: the complete release-equivalent gate passed on bundled Node.js `v24.14.0`, including typecheck, lint, 24 Vitest files / 131 tests, the five-environment Vinext build, and 2/2 rendered-output/offline-shell tests. The native Next.js Vercel build also passed. The generated service-worker build ID was `c5ed3679ba56`. These automated results do not validate content `1.3.0` or establish exact-production browser/offline behavior or human visual, accessibility, cultural, security, or legal approval.

## Gate record

| Gate | Recorded `1.2.0` result | Evidence / required update |
|---|---|---|
| Typecheck | **Pass** | `npm run test:release` on bundled Node.js `v24.14.0`, exit 0 |
| Vitest unit/integration/content/performance/hosting | **Pass** | 24 files / 131 tests passed |
| Content validator | **Pass** | Exact 12 stalls / 46 dishes / 80 placeables / 12 archetypes / 300 localization entries, reciprocal references, opening menus, unique primary stall/food visuals, unlock graph, categories, and copy checks |
| Visual-recipe validator | **Pass, automated scope** | 80 unique placeable semantic contracts, 46 distinct dish profiles, and 12 unique vendor identities/tools/actions passed alongside 12 archetypes, all 11 lifecycle states, reduced-motion invariants, and the exact indicator legend; active-menu prop selection is reciprocal, ordered, deduplicated, bounded, and deterministic |
| Queue selection/routing/expansion | **Pass** | Balanced selection, furniture avoidance, globally unique cells/anchors, custom-route conflicts, closed stalls, live-order preservation, geometry/undo reflow, persistence, admitted-customer walkability, perimeter migration, and old-exit continuity are covered |
| Preferred guest routes | **Pass** | Weighted deterministic corridor shifts, fallback paths, canonical validation, live rerouting, blocking-placement protection, undo, and schema-v3 round-trip/backward defaults are covered |
| Utility mechanics | **Pass** | All 14 signage/facility definitions expose nonzero utility; spatial falloff, global wayfinding, and bounded satisfaction effects are covered |
| Deterministic lifecycle and target recovery | **Pass** | Full visit lifecycle, fixed-step chunking, low-end cap, stall/tray/seat target removal, route-efficiency scoring, and invariant checks are covered |
| Build/economy/progression | **Pass** | Place/move/rotate/remove/refund/undo/expansion, operated-stall undo safety, path blocking, thresholds, sales, XP, and reputation are covered |
| Seeded simulation benchmark | **Pass, automated scope** | `benchmark-80-agents` completed 1,200 fixed steps with a peak of 80 active agents within budget; this does not establish Phaser FPS or the required two-hour browser soak |
| Development-browser visual pass | **Content `1.2.0` targeted pass** | The persona inspector, Settings guide, and route editor passed targeted checks; the stall upgrade was checked at 1280 × 720 with compact and large stalls, live menu changes, full/open and opaque-closed scenes, reduced motion, high contrast, and both quality modes. This evidence predates the 14-stall / 54-dish `1.3.0` gallery; see [Graphics and gameplay verification](#graphics-and-gameplay-verification) |
| Lint | **Pass** | `npm run test:release` on bundled Node.js `v24.14.0`, exit 0 |
| Production build | **Pass** | Vinext completed all five environments; generated service-worker build ID `c5ed3679ba56` |
| Vercel build | **Pass** | `npm run build:vercel` completed the native Next.js 16 build |
| Vercel Preview/stage/promotion | **Not run** | Requires the documented Vercel project, GitHub secrets, protected `production` Environment, and user approval |
| Rendered production output/PWA | **Pass, automated scope** | 2/2 Node assertions passed; real-browser offline restart/update remains open |
| Dependency audit | **Production pass (CI gate), all-dependencies fail (2026-10-18)** | The production-only audit, which CI gates on, reports no findings; the all-dependencies audit reports 8 high findings from one unpatched `braces` advisory reached only through development tooling, and 2 moderate; see [Dependency audit](#dependency-audit) |
| Active/backup IndexedDB and quota/private mode | Implementation present; browser not verified | Requires exact-production storage fault injection, reload, and recovery evidence |
| Chrome exact-production critical path | **Not complete** | Exact stable browser/OS, viewport/zoom, console, network, save/reload, and responsive evidence required |
| Offline first load/reload/restart/save/update | **Not run on replacement artifact** | Static worker assertions from the earlier build are not sufficient |
| Edge and Firefox smoke | **Not run** | Exact versions and limitations required |
| Accessibility matrix | **Not run in an exact production browser** | Keyboard, focus, zoom/reflow, contrast, reduced motion, audio equivalents, screen reader, and human audit required |
| Cultural/legal/security review | **Not performed** | Required external review records remain release blockers |

## Automated suites in recorded source snapshot

The content `1.2.0` source snapshot contained the suites below. Content, spawn weighting, and visual-recipe coverage included the complete 12-persona roster in the recorded full-gate execution. The paths are those of the current tree, which mirrors the source layout; the stall-visual suite now lives under `render/`, and the single visual-recipe suite is split by recipe domain under `visuals/`.

- `tests/content/content.test.ts`: exact expanded launch counts, category minimums, reciprocal links, opening-dish availability, unique primary stall/food references, localization completeness, duplicate IDs, missing references, unreachable unlocks, and prerequisite cycles.
- `tests/game/core/grid-pathfinding.test.ts`: grid conversion, rotations/footprints, invalid placement, deterministic A*, and unreachable routes.
- `tests/game/core/guest-routing.test.ts`: weighted preferred corridors and fallback, canonical/atomic route commands, live rerouting, placement protection, undo, and save compatibility.
- `tests/game/core/commands-economy.test.ts`: build commands, undo safety/expiry, trusted expansion price, service-after-undo behavior, route protection, and economy/progression formulas.
- `tests/game/core/lifecycle.test.ts`: end-to-end simulated visit, fixed-step determinism, low-end budgets, and live target/reservation recovery.
- `tests/game/core/persistence-soak.test.ts`: save round trip, migration/recovery, catalogue validation, deterministic soak, and leak checks.
- `tests/game/core/walking-satisfaction.test.ts`: distance-based score anchors, preparation/eating independence, exit-leg inclusion, and open-versus-serpentine route scoring.
- `tests/game/core/customer-personas.test.ts`: progression gates, visit-window weighting, and locked-persona spawn exclusion.
- `tests/game/core/queue-selection-expansion.test.ts`: stall-choice balancing, queue-direction/custom-path behavior, obstacle avoidance, persistence, perimeter migration, and exit-path continuity.
- `tests/game/core/queue-layout-overlap.test.ts`: insertion-order-independent global planning, unique cells, protected foreign anchors, crossing custom paths, closed stalls, and custom-first automatic rerouting.
- `tests/game/runtime/utility-effects.test.ts`: meaningful signage/facility mappings and bounded spatial/global effects.
- `tests/game/runtime/render/stall.test.ts`: active-menu food-prop reciprocity, order, deduplication, caps, tamper rejection, fallback, and deterministic menu-change behavior.
- `tests/game/runtime/visuals/placeable.test.ts`, `tests/game/runtime/visuals/dish.test.ts`, `tests/game/runtime/visuals/vendor.test.ts`, and `tests/game/runtime/visuals/customer.test.ts`: exhaustive 80-placeable semantic contracts, 46 distinct dish profiles, 12 unique vendor recipes/actions, archetype, animation-state, tick, reduced-motion, and customer-status legend visual contracts.
- `tests/game/core/performance.test.ts`: repeatable 80-agent Node simulation budget with queue reservations active.
- `tests/game/runtime/queue-insight.test.ts`: geometry-aware queue-flow messaging, route-capacity warnings, demand imbalance, and calm-state recovery.

## Recorded supported-runtime execution

Executed from the content `1.2.0` source snapshot with the bundled Node.js `v24.14.0` binary using the release-script equivalents:

```powershell
node node_modules/typescript/bin/tsc --noEmit
node node_modules/eslint/bin/eslint.js . --ignore-pattern dist --ignore-pattern .next
node node_modules/vitest/vitest.mjs run --config vitest.config.ts
node tools/stamp-service-worker.mjs; node node_modules/vinext/dist/cli.js build
node --test tests/rendered-html.test.mjs
node tools/stamp-service-worker.mjs; node node_modules/next/dist/bin/next build
```

Both release targets exited 0. Typecheck and lint passed; Vitest reported 24 files / 131 tests; the five-environment Vinext build and native Vercel build completed; 2/2 rendered-output/offline-shell tests passed; and the service worker was stamped `c5ed3679ba56`. Dependency audits were not part of this validation update. The benchmark details are recorded under [Performance evidence](#performance-evidence).

For the exact-production browser tests, record browser/OS version, viewport, DPR/zoom, production URL, scenario results, screenshots, console/network findings, save/reload, and offline/update steps.

See [TEST_PLAN.md](TEST_PLAN.md) for the current matrix, [Graphics and gameplay verification](#graphics-and-gameplay-verification) for the retained visual evidence and current target, [Performance evidence](#performance-evidence) for benchmark evidence, and [KNOWN_ISSUES.md](KNOWN_ISSUES.md) for the remaining gates.

## Performance evidence

Section date: 2026-07-20
Verdict: **The content `1.3.0` Node simulation budget and both local production builds pass; browser rendering performance remains unverified**

The budgets these results are measured against are in the [performance budget](TEST_PLAN.md#performance-budget) of `TEST_PLAN.md`.

Scope note: the current working-source evidence below is not an exact-production browser performance result. The retained content `1.2.0` measurements remain labelled as historical baselines.

### Automated simulation evidence

The Vitest benchmark (`tests/game/core/performance.test.ts`) starts 80 active customers and advances 1,200 deterministic fixed steps with periodic invariant checks. The recorded baseline includes queue-reservation and obstacle-safe route behavior. It is useful for regression detection in the pure simulation core; it does not include Phaser rendering, browser scheduling, expanded stall/food drawing, audio, IndexedDB, service workers, or DOM work.

Current content `1.3.0` result from the passing working-source Vitest run on bundled Node.js `v24.14.0` (the gate record is under [Content `1.3.0` working-source validation](#content-130-working-source-validation)):

| Metric | Recorded value |
|---|---:|
| Seed | `benchmark-80-agents` |
| Fixed steps | 1,200 |
| Peak active customers | 80 |
| Mean simulation step | 0.12040941666666943 ms |
| p95 simulation step | 0.18669999999974607 ms |
| Maximum simulation step | 21.50839999999971 ms |
| Total measured duration | 150.4032000000002 ms |
| Heap delta during sample | 2,526,152 bytes |
| Test budget | mean < 4 ms; p95 < 10 ms |
| Result | Pass in content `1.3.0` supported-runtime run |

Sub-millisecond timing is noisy and machine-dependent; do not compare a single Node run to a browser frame budget.

#### Retained content `1.2.0` baseline

Retained result from the passing content `1.2.0` Vitest run on bundled Node.js `v24.14.0` (recorded under [Evidence status](#evidence-status)):

| Metric | Recorded value |
|---|---:|
| Seed | `benchmark-80-agents` |
| Fixed steps | 1,200 |
| Peak active customers | 80 |
| Mean simulation step | 0.07882491666666842 ms |
| p95 simulation step | 0.12440000000003693 ms |
| Maximum simulation step | 10.32120000000009 ms |
| Total measured duration | 98.13689999999997 ms |
| Heap delta during sample | 6,044,872 bytes |
| Test budget | mean < 4 ms; p95 < 10 ms |
| Result | Pass in recorded content `1.2.0` supported-runtime run |

### Production-build evidence

The content `1.3.0` working-source gate completed the five-environment Vinext build and generated service-worker build ID `7d3da6d67b11`. The native Next.js Vercel build also passed. Raw/gzip payload totals, file count, and deterministic artifact-manifest hash were not retained in this validation output.

The recorded content `1.2.0` release-equivalent gate also completed both builds and generated service-worker build ID `c5ed3679ba56`. That older result is retained only as a baseline.

The following payload snapshot is retained only as a pre-expansion transport baseline. Gzip values are per-file gzip sums, not current payload or browser TTI evidence:

| Payload group | Raw | Gzip |
|---|---:|---:|
| Initial client JS/CSS, excluding dynamically loaded Phaser/runtime/visual recipes | 358,302 B | 107,914 B |
| Deferred Phaser/runtime/visual recipes | 1,627,126 B | 425,765 B |
| Total client JS/CSS | 1,985,428 B | 533,679 B |

Pre-expansion `dist/`: 13,772,093 bytes across 35 files, including the 2,897,161-byte social-share PNG. Historical service-worker build ID: `3e25823ed59c`. Historical deterministic SHA-256 of the sorted `relative-path<TAB>file-sha256` manifest: `3fbd941195ed69d51198940b64ce8007aa5d8133d8f9777fa4174c24d067d2db`. These are historical artifact/transport measurements only; time to interactive was not measured.

### Browser metrics still required

| Metric | Standard | Lower-end | Status |
|---|---:|---:|---|
| Time to interactive | Budget in [`TEST_PLAN.md`](TEST_PLAN.md#performance-budget) | Budget in [`TEST_PLAN.md`](TEST_PLAN.md#performance-budget) | Not measured |
| FPS and frame-time distribution | 60 FPS target | 30 FPS target | Not measured |
| Simulation/render p95 | Budgeted | Budgeted | Node simulation only; render unmeasured |
| Draw calls / active sprites | Budgeted | Budgeted | Not measured |
| Path requests | Budgeted | Budgeted | Not measured in browser |
| Texture / total memory | Budgeted | Budgeted | Not measured |
| Save duration | Budgeted | Budgeted | Not measured in browser |
| Audio voices | Budgeted | Budgeted | Not measured |
| Two-hour soak trend | Required | Required | Not run |
| Supported active customers | Unknown | Unknown | Must not be claimed before browser sweep |

The 120 standard / 60 lower-end figures in the [performance budget](TEST_PLAN.md#performance-budget) remain provisional sweep values, not support claims. The runtime currently applies separate quality/FPS limits, but that implementation fact is not proof of delivered frame rate.

The current renderer still performs a full-frame redraw and recreates text objects during frame rendering. The Node benchmark does not exercise that path. Browser profiling must measure its CPU, allocation, frame-time, and memory impact before any supported FPS or customer-cap claim; optimization remains required if the documented budgets are missed.

### Required production measurement

Use the frozen production artifact and record:

- commit, service-worker build ID, artifact hash, raw/gzip payloads;
- exact browser/OS version, CPU/RAM/GPU, power mode, viewport, DPR, and quality setting;
- benchmark seed/snapshot, warm-up, sample length, and run count;
- late-game unlocked layout with every stall plus representative placeable and complete dish renderer coverage (the current roster is in [CONTENT_CATALOGUE.md](design/CONTENT_CATALOGUE.md#roster-counts));
- FPS distribution, simulation/render p95, path work, save duration, audio voices, and memory trend;
- customer count sweep, completed visits, failures/throttling, and the final supported cap;
- retained trace, JSON, and screenshot paths.

Development-server impressions and the Node benchmark are not substitutes for this browser evidence.

## Graphics and gameplay verification

Retained evidence date: 2026-07-16 (content `1.2.0`)
Current scope aligned: 2026-07-20 (content `1.3.0`)

Status: **The content `1.3.0` layered-stall and food contracts pass automated coverage, and its nutrition surfaces pass a targeted 1280 x 720 development-browser inspection. The exact-production all-stall/all-dish gallery and human review remain open.**

### Evidence boundary

- Content `1.3.0` defines a stall identity for every stall and a presentation for every dish, alongside a contract for every placeable and every customer archetype ([current counts](design/CONTENT_CATALOGUE.md#roster-counts)). Source contracts do not establish realism, cultural accuracy, successful rendering, or human approval.
- The stall upgrade targets layered code-native roof, fascia, sign, wall, service-window, counter, equipment, and trim treatments; food and drink props must come from each placed stall's active menu rather than a generic cuisine-colour substitute.
- Every open stall is intended to contain a code-native vendor whose deterministic idle and cuisine-appropriate preparation/serving actions remain behind the counter. Closing the centre must replace the service scene with an opaque shutter, and reduced motion must freeze the vendor in a readable static work pose without changing service timing.
- Content `1.3.0` automated coverage verifies a vendor identity, tools and emblem for every stall, deterministic idle/order/preparation poses, reduced-motion invariants, active-menu prop selection, and a food/vessel recipe for every dish ([current counts](design/CONTENT_CATALOGUE.md#roster-counts)). Its retained `1.2.0` 1280 × 720 development-browser pass inspected Sunrise Roost, Coconut & Lime, compact Kopi Canopy, and 5 × 3 Harbour Ember together, including a one-to-three dish live menu change, open and opaque-closed states, standard/lower-end quality, normal/high contrast, and full/reduced motion.
- The content `1.3.0` working source passes the automated gate (typecheck, lint, Vitest, both production builds, and the rendered-output/offline-shell tests); the dated results are under [Content `1.3.0` working-source validation](#content-130-working-source-validation).
- The retained local-browser passes inspected the expanded persona roster, seven live mixed visitors, the Settings customer-status guide, and the preferred-route editor with no client-console errors. At 1024 × 640, the route editor exposed its legend and controls, paused and resumed correctly, accepted keyboard painting, cleared and undid the guide, and restored it after reload. Eight retained screenshots sample earlier queue and expansion behavior but do not cover every current stall or dish.
- A content `1.3.0` 1280 x 720 development-browser pass inspected separate Health and Star badges, all 12 nutrient fields, condition-specific ratings, the six-option Nasi Lemak Variant Lab, and a high-cholesterol customer's personalized fit and satisfaction effect. No browser warning or error messages were recorded. This targeted pass is not the complete stall/dish gallery or an exact-production review.
- The screenshots also predate the final audit fixes for globally unique queue anchors, live-order-preserving reroutes, utility-adjusted meal depletion, and the restored route overlay. They are targeted evidence, not performance, accessibility, cultural, or exhaustive graphics approval.
- The content `1.3.0` local builds generated service-worker build ID `7d3da6d67b11`. Payload totals and a deterministic artifact-manifest hash still need to be recorded; older measurements remain explicitly historical under [Performance evidence](#performance-evidence).
- Since the painted-sprite overhaul ([ADR 0005](decisions/0005-painted-sprite-rendering.md)), textures are painted once and drawn as retained sprites with pooled labels; see [Painted-sprite overhaul validation](#painted-sprite-overhaul-validation). Automated painter tests and the Node simulation benchmark do not measure browser FPS, texture memory or the one-off painting cost.

### Verification matrix

| Artifact or behavior | Implementation or target contract | Current evidence | Status / remaining visual gate |
|---|---|---|---|
| Every placeable and furniture variety | Per-ID semantic recipe, motif, form, real-world material, multiple detail cues, accent, maker mark, silhouette treatment, world renderer, and catalogue preview | `tests/game/runtime/visuals/placeable.test.ts` passes one unique deterministic contract/motif per placeable plus populated forms, materials, and at least two detail cues; the pre-expansion starter capture shows varied previews | **Pass automated contracts;** exhaustive human inspection of every placed item on the expanded artifact remains open |
| Layered stall identities and active-menu displays | Each fictional stall uses a materially distinct layered facade and workstation. Its visible food/drink vessels and ingredients are selected from the current active menu, update after menu changes, stay inside compact and large footprints, and remain legible without relying on colour alone | Current automated tests cover every vendor/stall contract and reciprocal menu-prop selection; retained development-browser evidence samples four stalls | **Pass automated contracts;** exact-production all-stall gallery and human visual/cultural review remain open |
| Animated stall vendors | Every open stall shows a deterministic vendor with cuisine-appropriate idle, preparation, utensil, and serving cues. The vendor stays behind the counter, the closed shutter fully hides the work scene, and reduced motion removes bob/arm/prop offsets while preserving a static pose | Current tests cover a unique profile for every stall and retained development-browser evidence covers four simultaneous vendors | **Pass automated contracts;** exact-production motion comparison and all-stall inspection remain open |
| Dishes, vessels, and food while eating | Dish recipes consume unique authored food references plus container, portion colour, garnish/steam, carried tray, seated meal, tableware, and depletion states; renderer rules use dish-specific or closely related real-food forms with a semantic fallback | Current content and visual-recipe tests cover every dish, including the eight new recipes; the complete browser gallery remains open | **Pass automated contracts;** exhaustive human visual/cultural review of every rendered dish remains open |
| Customer archetypes | Archetype visual rules vary outfit silhouette, garment pattern, and optional carry prop; skin and clothing colours vary independently per customer | Retained visual-recipe tests assert a unique ID-free render signature per archetype and independent appearance variation; the retained local-browser pass sampled seven live visitors and the roster inspector | **Pass in retained automated and sampled visual evidence** |
| 11 lifecycle states and animation | `choosing-stall`, `walking-to-queue`, `queued`, `ordering`, `waiting-for-food`, `seeking-seat`, `walking-to-seat`, `eating`, `seeking-tray-return`, `walking-to-tray-return`, and `walking-to-exit` map to distinct poses/cues; tick changes motion and reduced-motion freezes it | Visual-recipe test asserts all 11 signatures, tick variation, and reduced-motion determinism; live captures sample movement, queueing, seating, and eating | **Pass automated and sampled visually;** recorded exact-production reduced-motion comparison remains open |
| Balanced stall choice | Preference, quality, price, queue load/preparation, novelty, scaled distance, and wayfinding contribute to deterministic selection | Core regression balances comparable stalls and confirms preferences can beat modest distance | **Pass automated;** long crowd-distribution playtest remains open |
| Queue overlay and count | Renderer uses the exact core queue cells and draws connected lines, reserved cells, direction, and per-stall count badges including zero | Queue-routing/live captures plus queue core tests | **Pass automated and visually sampled** |
| Queue editor and bends | Stall panel exposes cardinal automatic directions and `Bend line`; world edit mode appends/trims adjacent custom cells and persists them | Custom-path acceptance/rejection/persistence tests; queue-editing and custom-queue captures | **Pass automated and visually sampled** |
| Queue and customer obstacle avoidance | Automatic queue routes self-avoid around blocked/reserved tiles; customers reserve a queue position before walking and advance cell by cell | Core test places furniture in the nominal line and asserts the bend; every admitted customer's queue route is asserted walkable | **Pass automated;** extreme player-layout soak remains open |
| Cross-stall queue ownership | Global planning protects every open stall anchor, validates custom paths first, allocates automatic tails by stable ID, ignores closed stalls, and reconciles all live queues after any geometry mutation | Reversed insertion, crossing custom routes, foreign-anchor claims, closed stalls, custom-first reroutes, live queue shortening, active orders, undo, and placement-driven reflow have regressions | **Pass automated** |
| Expansion seams, walls, entry, and exit | Expansion removes the former right/bottom seam, moves the perimeter outward, projects entrance/exit to the live boundary, refreshes leaving routes, and restores endpoints on undo | Core tests cover perimeter/endpoint migration and old-exit non-despawn; first/wide/repeated expansion captures show the live enlarged hall | **Pass automated and visually sampled;** exact-production save/reload and repeated-expansion play remain open |
| Signage/facility utility | Authored modifiers/roles/tags map to spatial/global wayfinding, patience, movement, turnover, cleanliness, ambience, satisfaction, tray-return, water/waste, first-aid, power, and cleaning effects; catalogue surfaces the primary effect | `tests/game/runtime/utility-effects.test.ts` asserts every signage/facility definition has nonzero utility, all signs provide wayfinding, spatial falloff works, and satisfaction remains bounded | **Pass automated;** full-progression balance tuning remains open |
| Game-state UI and movement cues | Planning/open state, queue edit state, stall queue panel, expansion action, customer pose/status cues, carried food, table meals, and a Settings guide for all customer bubbles and the patience ring are connected to the simulation snapshot | Starter, live-service, custom-queue, queue-editing, and expansion captures; exact indicator-mapping regression; retained local-browser guide inspection; lifecycle/core invariant tests | **Pass retained targeted review;** exact-production responsive/accessibility review remains open |
| Preferred guest routes and prediction | Route editor paints patterned teal, saved, undoable keep-clear tiles; weighted A* applies the same preference to actual guests, exit choice, queue insight, and the dashed predicted path while retaining obstacle-safe fallback | Seven focused core regressions plus the 1024 × 640 local-browser keyboard/clear/undo/reload pass | **Pass automated and targeted development-browser review;** fresh exact-production capture remains open |

### Screenshot evidence

All captures are stored outside the shipped repository in a local archive.

| Capture | Evidence focus |
|---|---|
| `hawker-starter.png` | Planning state, starter hall, two distinct stall identities, varied furniture/catalogue previews, queue overlay legend |
| `hawker-live-service.png` | Open-centre state, 24 active visitors, both stall queues, mixed customer poses, occupied seating, meal/service graphics |
| `hawker-queue-routing.png` | Automatic queue-cell routing and live movement around the furnished hall |
| `hawker-queue-editing.png` | In-world queue edit mode and connected editable cells |
| `hawker-custom-queue.png` | Per-stall queue counts, cardinal controls, custom-path status, and bend controls |
| `hawker-expanded.png` | First expansion with updated floor/perimeter composition |
| `hawker-expanded-wide.png` | Enlarged hall framing and projected boundary after further expansion |
| `hawker-expanded-twice.png` | Repeated expansion state, live customers, and expansion control/insight context |

### Exact-production checks still required

1. Record the validated source commit plus current payload/hash, then repeat the visual smoke on that artifact at 1280 x 720 and 1024 x 640, plus required zoom/text-scaling levels.
2. Record browser/OS/GPU, DPR, console errors/warnings, unexpected network activity, resize/suspension/WebGL recovery, and save/reload results.
3. Build an in-world gallery containing every stall ([current counts](design/CONTENT_CATALOGUE.md#roster-counts)). Capture every facade open and closed, with labels readable and shutters fully covering vendors, props, utensils, and service-window activity.
4. For each stall, record the active menu, capture its food/drink display, change at least one enabled dish, and verify the display updates only to dishes that stall actually sells. Include the compact 3 x 2 Kopi Canopy and Sweet Monsoon footprints and the large 5 x 3 Satay Meridian, Straits Hearth, Herbal Cauldron, and Harbour Ember footprints, plus representative rotated placements.
5. Observe vendor idle, preparation, and serving cycles at full motion, then enable reduced motion while the centre is open and while paused. Verify body, arm, utensil, prop, and steam offsets freeze immediately in a stable pose, no information depends on motion, and no flashing exceeds three changes per second.
6. Repeat the stall gallery at standard and lower quality, normal and high contrast, 1280 x 720 and 1024 x 640, and the required zoom/text-scaling levels. Check silhouette separation, counter/vendor layering, menu-prop recognition, name readability, clipping, and non-colour differentiation.
7. Run the all-stall gallery with a representative 80-guest crowd while profiling frame-time, allocation, and memory. The renderer's full-frame redraw and text recreation require browser evidence; visual completeness alone is not a performance pass.
8. Run repeated expansion plus queue edits through save/reload and a long crowd soak; verify customers leave only at the live exit and never traverse furniture.
9. Complete the human visual, accessibility, and Singapore cultural reviews before production approval.
