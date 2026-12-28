/**
 * Tests for `runtime/render/baked/library.ts`: groups load on demand, once, retry after a failure,
 * and only become textures while a scene is attached.
 */
import { describe, expect, it, vi } from "vitest";

import { ArtLibrary, type PageTextures } from "@/src/game/runtime/render/baked/library";
import type { ArtManifest } from "@/src/game/runtime/render/baked/manifest";

const MANIFEST: ArtManifest = {
  groups: {
    props: {
      pages: ["props-0.webp"],
      sprites: { "prop/tray": [0, 4, 8, 60, 40, -15, -10, 2] },
    },
    dishes: { pages: ["dishes-0.webp"], sprites: { "dish/kopi.0": [0, 0, 0, 20, 20, -5, -5, 2] } },
  },
  ground: { hall: "ground-hall.webp" },
  placeables: {},
  stalls: {},
  trays: {},
  guests: ["wei"],
  crew: ["crew-0"],
};

/** A texture manager that records what it is given. */
function fake_textures() {
  const keys = new Set<string>();
  const frames: string[] = [];
  const textures: PageTextures = {
    exists: (key) => keys.has(key),
    addImage: (key) => {
      keys.add(key);
      return { add: (name) => frames.push(name) };
    },
  };
  return { textures, keys, frames };
}

const image = { width: 1024, height: 1024 } as HTMLImageElement;

describe("ArtLibrary", () => {
  it("starts a download for a missing sprite and announces its arrival", async () => {
    const loader = vi.fn(async () => image);
    const library = new ArtLibrary(MANIFEST, "/art", loader);
    const on_arrival = vi.fn();
    library.attach(fake_textures().textures, on_arrival);
    expect(library.sprite("prop/tray")).toBeUndefined();
    expect(library.sprite("prop/tray")).toBeUndefined();
    await vi.waitFor(() => expect(on_arrival).toHaveBeenCalledTimes(1));
    expect(loader).toHaveBeenCalledExactlyOnceWith("/art/pages/props-0.webp");
    expect(library.sprite("prop/tray")).toMatchObject({
      key: "art:props-0.webp",
      frame: "prop/tray",
      x: -15,
      y: -10,
      scale: 0.5,
      width: 30,
      height: 20,
    });
  });

  it("tries again after a failed download", async () => {
    const loader = vi.fn(async () => image);
    loader.mockRejectedValueOnce(new Error("offline"));
    const library = new ArtLibrary(MANIFEST, "/art", loader);
    await expect(library.preload(["props"])).rejects.toThrow("offline");
    await library.preload(["props"]);
    library.attach(fake_textures().textures, () => undefined);
    expect(library.sprite("prop/tray")).toBeDefined();
  });

  it("knows which sprites were packed without loading them", () => {
    const library = new ArtLibrary(MANIFEST, "/art", async () => image);
    expect(library.has("dish/kopi.0")).toBe(true);
    expect(library.has("dish/pizza.0")).toBe(false);
  });

  it("cuts each ground piece once and scales it to the tile size", async () => {
    const library = new ArtLibrary(MANIFEST, "/art", async () => image);
    const { textures, frames } = fake_textures();
    library.attach(textures, () => undefined);
    await library.preload(["ground:hall"]);
    const first = library.ground("hall", 0, 0, 8, 8);
    expect(first).toEqual({ key: "ground:hall", frame: "0,0,8,8", scale: 48 / 64 });
    expect(library.ground("hall", 0, 0, 8, 8)).toEqual(first);
    expect(frames).toEqual(["0,0,8,8"]);
  });

  it("gives up its textures when the scene goes and hands them to the next scene", async () => {
    const library = new ArtLibrary(MANIFEST, "/art", async () => image);
    library.attach(fake_textures().textures, () => undefined);
    await library.preload(["props"]);
    library.detach();
    expect(library.sprite("prop/tray")).toBeUndefined();
    const next = fake_textures();
    library.attach(next.textures, () => undefined);
    expect(next.keys.has("art:props-0.webp")).toBe(true);
    expect(library.sprite("prop/tray")).toBeDefined();
  });
});
