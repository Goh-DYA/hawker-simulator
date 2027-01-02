/**
 * Tests for how the runtime takes up the rendered art, run headless on the Phaser stub: the hall
 * opens painted when the art is late or missing, changes over when it arrives, and changes back and
 * forth with the high-contrast setting, labels and camera limits included.
 */
import { readFileSync } from "node:fs";
import path from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ART_BASE_URL, ART_MANIFEST_NAME } from "@/src/config/art";
import { LABEL_STYLE, RENDERED_LABEL_STYLE } from "@/src/game/runtime/render/labels";
import { expect_console_warning } from "@/tests/console";

import {
  create_test_runtime,
  install_runtime_stubs,
  restore_runtime_stubs,
  TEST_SETTINGS,
  type RuntimeScene,
  type TestRuntime,
} from "./fixtures";

vi.mock("phaser", async () => (await import("./fixtures")).PHASER_STUB_MODULE);

const STOOL_ID = "item.stacking-stool";
const MANIFEST_TEXT = readFileSync(
  path.resolve("public", ART_BASE_URL.slice(1), ART_MANIFEST_NAME),
  "utf8",
);

/** Whether the stub server answers; a test turns it off to play offline. */
let is_online = true;
/** Part of the address of the pages it has lost. */
let lost_pages: string | undefined;

/** Stands in for the browser's image element. */
class StubImage {
  decoding = "";
  src = "";
  readonly width = 2048;
  readonly height = 2048;

  async decode(): Promise<void> {
    if (!is_online || (lost_pages && this.src.includes(lost_pages))) throw new Error("offline");
  }
}

beforeEach(() => {
  install_runtime_stubs();
  is_online = true;
  lost_pages = undefined;
  vi.stubGlobal("Image", StubImage);
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => {
      if (!is_online) throw new Error("offline");
      return new Response(MANIFEST_TEXT);
    }),
  );
});

afterEach(() => {
  vi.useRealTimers();
  restore_runtime_stubs();
});

/**
 * Tells which look the scene shows, from the textures it holds, and checks that the catalogue
 * shows its thumbnails in the same one.
 */
function is_rendered(runtime: TestRuntime, scene: RuntimeScene): boolean {
  const has_art = scene.textures.exists("ground:hall");
  const thumbnail = runtime.controller.renderPreview(STOOL_ID);
  expect(thumbnail?.startsWith(ART_BASE_URL)).toBe(has_art);
  return has_art;
}

/** Plays until a label floats over the hall, then reads what it is printed on. */
function read_label_background(runtime: TestRuntime, scene: RuntimeScene): unknown {
  for (let frame = 0; frame < 900; frame += 1) {
    const label = scene.texts.find(({ isDestroyed, isVisible }) => isVisible && !isDestroyed);
    if (label) return (label.style as { backgroundColor?: unknown }).backgroundColor;
    runtime.step_frame(100);
  }
  throw new Error("No label came up");
}

describe("rendered art in the runtime", () => {
  it("opens the hall from the art when it loads in time", async () => {
    const on_ready = vi.fn();
    const runtime = await create_test_runtime(undefined, {
      artBaseUrl: ART_BASE_URL,
      onArtReady: on_ready,
    });
    const scene = runtime.boot();
    expect(on_ready).toHaveBeenCalledTimes(1);
    expect(is_rendered(runtime, scene)).toBe(true);
    runtime.controller.destroy();
  });

  it("opens painted without the art, and changes over when it arrives", async () => {
    vi.useFakeTimers();
    expect_console_warning(/\[art\] the rendered hall is unavailable/);
    is_online = false;
    const on_ready = vi.fn();
    const runtime = await create_test_runtime(undefined, {
      artBaseUrl: ART_BASE_URL,
      onArtReady: on_ready,
    });
    const scene = runtime.boot();
    expect(is_rendered(runtime, scene)).toBe(false);

    is_online = true;
    await vi.advanceTimersByTimeAsync(5_000);
    expect(on_ready).toHaveBeenCalledTimes(1);
    expect(is_rendered(runtime, scene)).toBe(true);
    runtime.controller.destroy();
  });

  it("opens painted when the art takes too long", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise(() => undefined)),
    );
    const creating = create_test_runtime(undefined, { artBaseUrl: ART_BASE_URL });
    await vi.dynamicImportSettled();
    await vi.advanceTimersByTimeAsync(10_000);
    const runtime = await creating;
    const scene = runtime.boot();
    expect(is_rendered(runtime, scene)).toBe(false);
    runtime.controller.destroy();
  });

  it("gives each look its own labels, so their text stays readable", async () => {
    const runtime = await create_test_runtime(undefined, { artBaseUrl: ART_BASE_URL });
    const scene = runtime.boot();
    runtime.controller.toggleOpen();
    expect(read_label_background(runtime, scene)).toBe(RENDERED_LABEL_STYLE.backgroundColor);
    runtime.controller.setHighContrast(true);
    expect(is_rendered(runtime, scene)).toBe(false);
    expect(read_label_background(runtime, scene)).toBe(LABEL_STYLE.backgroundColor);
    runtime.controller.setHighContrast(false);
    await vi.waitFor(() => expect(is_rendered(runtime, scene)).toBe(true));
    expect(read_label_background(runtime, scene)).toBe(RENDERED_LABEL_STYLE.backgroundColor);
    runtime.controller.destroy();
  });

  it("stays painted, thumbnails included, while pages are missing", async () => {
    vi.useFakeTimers();
    expect_console_warning(/\[art\] props failed to load/);
    expect_console_warning(/\[art\] the rendered hall is unavailable/);
    lost_pages = "/pages/props-";
    const runtime = await create_test_runtime(undefined, { artBaseUrl: ART_BASE_URL });
    const scene = runtime.boot();
    expect(is_rendered(runtime, scene)).toBe(false);
    runtime.controller.destroy();
  });

  it("lets go of the art's memory in the high-contrast view", async () => {
    const runtime = await create_test_runtime(undefined, { artBaseUrl: ART_BASE_URL });
    const scene = runtime.boot();
    const count_art = () =>
      [...scene.textures.textures.keys()].filter((key) => /^(art|ground):/.test(key)).length;
    expect(count_art()).toBeGreaterThan(10);
    runtime.controller.setHighContrast(true);
    expect(count_art()).toBe(0);
    runtime.controller.destroy();
  });

  it("swaps to half-size art when the player picks lower-end, keeping the hall meanwhile", async () => {
    const runtime = await create_test_runtime(undefined, { artBaseUrl: ART_BASE_URL });
    const scene = runtime.boot();
    const drawImage = vi.fn();
    vi.stubGlobal("document", {
      activeElement: null,
      createElement: () => ({ width: 0, height: 0, getContext: () => ({ drawImage }) }),
    });
    const full_size = scene.textures.textures.get("ground:hall");
    runtime.controller.setQuality("lower-end");
    expect(scene.textures.textures.get("ground:hall")).toBe(full_size);
    await vi.waitFor(() => {
      expect(is_rendered(runtime, scene)).toBe(true);
      expect(scene.textures.textures.get("ground:hall")).not.toBe(full_size);
    });
    expect(drawImage).toHaveBeenCalled();
    runtime.controller.destroy();
  });

  it("downloads no art for a high-contrast player until they leave that view", async () => {
    const runtime = await create_test_runtime(undefined, {
      artBaseUrl: ART_BASE_URL,
      settings: { ...TEST_SETTINGS, highContrast: true },
    });
    const scene = runtime.boot();
    expect(fetch).not.toHaveBeenCalled();
    runtime.controller.setHighContrast(false);
    await vi.waitFor(() => expect(is_rendered(runtime, scene)).toBe(true));
    runtime.controller.destroy();
  });

  it("zooms in when the hall shrinks, so the scenery still fills the window", async () => {
    const runtime = await create_test_runtime(undefined, { artBaseUrl: ART_BASE_URL });
    const scene = runtime.boot();
    const camera = scene.cameras.main;
    const full_hall = runtime.controller.exportState() as { core: { map: { width: number } } };
    expect(full_hall.core.map.width).toBeGreaterThan(0);
    runtime.controller.zoomBy(-5);
    const furthest = camera.zoom;
    // What the camera shows never reaches past the scenery, whose size follows the map's.
    camera.zoom = furthest / 4;
    runtime.controller.reset();
    expect(camera.zoom).toBe(furthest);
    runtime.controller.destroy();
  });
});
