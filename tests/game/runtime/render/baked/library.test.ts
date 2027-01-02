/**
 * Tests for `runtime/render/baked/library.ts`: groups load on demand and once, a failure is logged
 * and retried after a pause, pictures become textures only while a scene is attached, and stalls
 * and people nobody draws are dropped.
 */
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ArtLibrary,
  get_retry_delay,
  KEEP_UNUSED_MS,
  load_half_page,
  LONGEST_RETRY_MS,
  type PageLoader,
  type PagePicture,
} from "@/src/game/runtime/render/baked/library";
import type { ArtManifest } from "@/src/game/runtime/render/baked/manifest";
import { expect_console_warning } from "@/tests/console";

import { FakeTextures } from "./fixtures";

const ENTRY = [0, 4, 8, 60, 40, -15, -10, 2] as const;
const TEST_MANIFEST: ArtManifest = {
  groups: {
    props: { pages: ["props-0.webp"], sprites: { "prop/tray": ENTRY } },
    "person-wei": { pages: ["person-wei-0.webp"], sprites: { "person/wei/south-stand": ENTRY } },
  },
  ground: { hall: "ground-hall.webp" },
  thumbs: {},
  placeables: {},
  stalls: {},
  trays: {},
  guests: ["wei"],
  crew: ["crew-0"],
};
const PAGE = { width: 1024, height: 1024 } as PagePicture;

/** Builds an attached library whose clock the test moves. */
function create_library(loader = vi.fn<PageLoader>(async () => PAGE), page_scale = 1) {
  const clock = { now: 0 };
  const textures = new FakeTextures();
  const library = new ArtLibrary(TEST_MANIFEST, "/art", {
    loader,
    page_scale,
    now: () => clock.now,
  });
  const on_arrival = vi.fn();
  library.attach(textures, on_arrival);
  return { library, textures, loader, clock, on_arrival };
}

describe("ArtLibrary", () => {
  it("starts one download for a missing sprite and announces its arrival", async () => {
    const { library, loader, on_arrival } = create_library();
    expect(library.sprite("prop/tray")).toBeUndefined();
    expect(library.sprite("prop/tray")).toBeUndefined();
    await vi.waitFor(() => expect(on_arrival).toHaveBeenCalledTimes(1));
    expect(loader).toHaveBeenCalledExactlyOnceWith("/art/pages/props-0.webp");
    expect(library.sprite("prop/tray")).toEqual({
      key: "art:props-0.webp",
      frame: "prop/tray",
      x: -15,
      y: -10,
      scale: 0.5,
      width: 30,
      height: 20,
    });
  });

  it("draws half-size pages as large as full ones", async () => {
    const { library, textures } = create_library(undefined, 0.5);
    await library.preload(["props"]);
    expect(library.sprite("prop/tray")).toMatchObject({ scale: 1, width: 30, height: 20 });
    expect(textures.frames.get("art:props-0.webp")?.get("prop/tray")).toEqual([2, 4, 30, 20]);
  });

  it("logs a failure once and tries again only after a growing pause", async () => {
    expect_console_warning(/\[art\] props failed to load .*offline/);
    const { library, loader, clock } = create_library(
      vi.fn(async () => Promise.reject(new Error("offline"))),
    );
    const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
    library.sprite("prop/tray");
    await settle();
    library.sprite("prop/tray");
    await settle();
    expect(loader).toHaveBeenCalledTimes(1);

    clock.now = get_retry_delay(1);
    library.sprite("prop/tray");
    await settle();
    expect(loader).toHaveBeenCalledTimes(2);

    clock.now += get_retry_delay(1);
    library.sprite("prop/tray");
    await settle();
    expect(loader).toHaveBeenCalledTimes(2);
  });

  it("lets a preload try again at once after a failure", async () => {
    expect_console_warning(/\[art\] props failed to load/);
    const loader = vi.fn<PageLoader>(async () => PAGE);
    loader.mockRejectedValueOnce(new Error("offline"));
    const { library } = create_library(loader);
    await expect(library.preload(["props"])).rejects.toThrow("offline");
    await library.preload(["props"]);
    expect(library.sprite("prop/tray")).toBeDefined();
  });

  it("knows which sprites were packed without loading them", () => {
    const { library, loader } = create_library();
    expect([library.has("prop/tray"), library.has("prop/pizza")]).toEqual([true, false]);
    expect(loader).not.toHaveBeenCalled();
  });

  it("cuts each ground piece once and scales it to the tile size", async () => {
    const { library, textures } = create_library();
    await library.preload(["ground:hall"]);
    const first = library.ground("hall", 0, 0, 8, 8);
    expect(first).toEqual({ key: "ground:hall", frame: "0,0,8,8", scale: 48 / 64 });
    expect(library.ground("hall", 0, 0, 8, 8)).toEqual(first);
    expect([...(textures.frames.get("ground:hall")?.keys() ?? [])]).toEqual(["0,0,8,8"]);
  });

  it("keeps downloads that finish before a scene is attached", async () => {
    const library = new ArtLibrary(TEST_MANIFEST, "/art", { loader: async () => PAGE });
    await library.preload(["props"]);
    expect(library.sprite("prop/tray")).toBeUndefined();
    library.attach(new FakeTextures(), () => undefined);
    expect(library.sprite("prop/tray")).toBeDefined();
  });

  it("forgets its textures when the scene goes and loads them again for the next one", async () => {
    const { library, loader, textures } = create_library();
    await library.preload(["props"]);
    library.detach();
    expect(textures.frames.size).toBe(0);
    expect(library.sprite("prop/tray")).toBeUndefined();
    const next = new FakeTextures();
    library.attach(next, () => undefined);
    await library.preload(["props"]);
    expect(next.exists("art:props-0.webp")).toBe(true);
    expect(loader).toHaveBeenCalledTimes(2);
  });

  it("drops a person nobody has drawn for a while, and keeps what every hall needs", async () => {
    const { library, textures, clock, loader } = create_library();
    await library.preload(["props", "person-wei"]);
    clock.now = KEEP_UNUSED_MS - 1;
    library.collect_unused();
    expect(textures.exists("art:person-wei-0.webp")).toBe(true);

    clock.now = KEEP_UNUSED_MS + 5_000;
    library.collect_unused();
    expect(textures.exists("art:person-wei-0.webp")).toBe(false);
    expect(textures.exists("art:props-0.webp")).toBe(true);

    expect(library.sprite("person/wei/south-stand")).toBeUndefined();
    await vi.waitFor(() => expect(library.sprite("person/wei/south-stand")).toBeDefined());
    expect(loader).toHaveBeenCalledTimes(3);
  });

  it("keeps a person who is still being drawn", async () => {
    const { library, textures, clock } = create_library();
    await library.preload(["person-wei"]);
    clock.now = KEEP_UNUSED_MS + 5_000;
    library.sprite("person/wei/south-stand");
    library.collect_unused();
    expect(textures.exists("art:person-wei-0.webp")).toBe(true);
  });
});

describe("get_retry_delay", () => {
  it("doubles with every failure up to a limit", () => {
    expect([1, 2, 3, 40].map(get_retry_delay)).toEqual([2_000, 4_000, 8_000, LONGEST_RETRY_MS]);
  });
});

describe("load_half_page", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("draws the whole page at half its size", async () => {
    vi.stubGlobal(
      "Image",
      class {
        naturalWidth = 1024;
        naturalHeight = 301;
        decode = async () => undefined;
      },
    );
    const drawImage = vi.fn();
    vi.stubGlobal("document", {
      createElement: () => ({ width: 0, height: 0, getContext: () => ({ drawImage }) }),
    });
    const page = await load_half_page("/art/pages/props-0.webp");
    expect([page.width, page.height]).toEqual([512, 151]);
    expect(drawImage.mock.calls[0]?.slice(1)).toEqual([0, 0, 512, 151]);
  });
});
