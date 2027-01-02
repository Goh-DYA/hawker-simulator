/**
 * Tests for `runtime/render/baked/startup.ts`: the art is ready once the opening groups are here, a
 * failed start is retried in the background until someone stops it, and thumbnails come from the
 * manifest.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ART_MANIFEST_NAME } from "@/src/config/art";
import { guest_name, person_group } from "@/src/game/runtime/render/baked/keys";
import { get_retry_delay, type PageLoader } from "@/src/game/runtime/render/baked/library";
import {
  create_art_source,
  definition_thumbnail,
  dish_thumbnail,
  get_opening_groups,
  type OpeningHall,
} from "@/src/game/runtime/render/baked/startup";
import { expect_console_warning } from "@/tests/console";

import { MANIFEST, PAGE } from "./fixtures";

const STALL_ID = "stall.cinder-wok";
/** A saved centre that has already served many guests. */
const HALL: OpeningHall = {
  stalls: [{ definitionId: STALL_ID, rotation: 90 }],
  next_guest: 238,
};

/** Sets up a source over a server that answers with the committed manifest. */
function create_source(loader = vi.fn<PageLoader>(async () => PAGE)) {
  const on_ready = vi.fn();
  const source = create_art_source({
    base_url: "/art",
    is_half_size: false,
    get_hall: () => HALL,
    on_ready,
    loader,
  });
  return { source, on_ready, loader };
}

const fetch_mock = vi.fn<(url: string) => Promise<Response>>(async () => Response.json(MANIFEST));

beforeEach(() => {
  vi.useFakeTimers();
  fetch_mock.mockClear();
  vi.stubGlobal("fetch", fetch_mock);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("create_art_source", () => {
  it("hands out the library once the opening groups have arrived", async () => {
    const { source, on_ready } = create_source();
    const started = source.start();
    expect(source.get_library()).toBeUndefined();
    await started;
    expect(fetch_mock.mock.calls.map(([url]) => url)).toEqual([`/art/${ART_MANIFEST_NAME}`]);
    expect(source.get_library()).toBeDefined();
    expect(on_ready).toHaveBeenCalledTimes(1);
  });

  it("loads once however often it is started", async () => {
    const { source, loader } = create_source();
    await Promise.all([source.start(), source.start()]);
    const urls = loader.mock.calls.map(([url]) => url);
    expect(new Set(urls).size).toBe(urls.length);
  });

  it("settles after a failed page, then fetches only that page again", async () => {
    expect_console_warning(/\[art\] \S+ failed to load/);
    expect_console_warning(/\[art\] the rendered hall is unavailable/);
    const loader = vi.fn<PageLoader>(async () => PAGE);
    loader.mockRejectedValueOnce(new Error("offline"));
    const { source, on_ready } = create_source(loader);
    await source.start();
    expect(source.get_library()).toBeUndefined();
    const first_try = loader.mock.calls.length;

    await vi.advanceTimersByTimeAsync(get_retry_delay(1));
    expect(on_ready).toHaveBeenCalledTimes(1);
    expect(source.get_library()).toBeDefined();
    // Every page of the group that failed is asked for again, and nothing else.
    expect(loader.mock.calls.length - first_try).toBe(MANIFEST.groups.hall!.pages.length);
  });

  it("reports a missing manifest once and keeps trying until it is stopped", async () => {
    expect_console_warning(/\[art\] the rendered hall is unavailable.*answered 404/);
    fetch_mock.mockImplementation(async () => new Response("", { status: 404 }));
    const { source, on_ready } = create_source();
    await source.start();
    await vi.advanceTimersByTimeAsync(get_retry_delay(1) + get_retry_delay(2));
    expect(fetch_mock).toHaveBeenCalledTimes(3);
    source.stop();
    await vi.advanceTimersByTimeAsync(600_000);
    expect(fetch_mock).toHaveBeenCalledTimes(3);
    expect(on_ready).not.toHaveBeenCalled();
    fetch_mock.mockImplementation(async () => Response.json(MANIFEST));
  });

  it("never announces art that arrives after it was stopped", async () => {
    const { source, on_ready } = create_source();
    const started = source.start();
    source.stop();
    await started;
    expect(on_ready).not.toHaveBeenCalled();
    expect(source.get_library()).toBeUndefined();
  });
});

describe("get_opening_groups", () => {
  it("names only groups and ground pictures that were packed", () => {
    const known = new Set([
      ...Object.keys(MANIFEST.groups),
      ...Object.keys(MANIFEST.ground).map((name) => `ground:${name}`),
    ]);
    const groups = get_opening_groups(MANIFEST, HALL);
    expect(groups.filter((name) => !known.has(name))).toEqual([]);
    expect(groups).toContain("stall-cinder-wok-90");
    expect(groups).toContain("person-cinder-wok");
  });

  it("loads the guests who walk in next, not the first ones of a new centre", () => {
    const groups = get_opening_groups(MANIFEST, HALL);
    for (const number of [238, 239]) {
      expect(groups).toContain(person_group(guest_name(MANIFEST, `customer-${number}`)));
    }
  });
});

describe("thumbnails", () => {
  it("finds an item, a stall and a dish by content ID", () => {
    expect(definition_thumbnail("/art", MANIFEST, "item.stacking-stool")).toMatch(
      /^\/art\/thumb\/stacking-stool\.[0-9a-f]{8}\.webp$/,
    );
    expect(definition_thumbnail("/art", MANIFEST, STALL_ID)).toMatch(
      /^\/art\/thumb\/stall\.cinder-wok\.[0-9a-f]{8}\.webp$/,
    );
    expect(definition_thumbnail("/art", MANIFEST, "item.unheard-of")).toBeUndefined();
  });

  it("shows a variant's own picture, or the plain dish when it looks the same", () => {
    // The plain name shares its file with the default variant, so another variant is needed here.
    const variant_name = Object.keys(MANIFEST.thumbs).find((name) => {
      const [dish_name, other] = name.split("--");
      return other && MANIFEST.thumbs[name] !== MANIFEST.thumbs[dish_name!];
    });
    const [dish, variant] = variant_name!.slice("dish.".length).split("--");
    const plain = dish_thumbnail("/art", MANIFEST, `dish.${dish}`, undefined);
    expect(plain).toBe(`/art/thumb/${MANIFEST.thumbs[`dish.${dish}`]}`);
    expect(dish_thumbnail("/art", MANIFEST, `dish.${dish}`, variant)).not.toBe(plain);
    expect(dish_thumbnail("/art", MANIFEST, `dish.${dish}`, "unheard-of")).toBe(plain);
  });
});
