/**
 * Tests for how `runtime/render/scene.ts` sizes the canvas: sharp on a high-density screen, plain on
 * lower-end, and following its host element either way.
 */
import type Phaser from "phaser";
import { afterEach, describe, expect, it, vi } from "vitest";

import { create_game, get_render_scale } from "@/src/game/runtime/render/scene";

import { TEST_SETTINGS } from "../fixtures";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("get_render_scale", () => {
  it.each([
    [1, "standard", 1],
    [1.5, "standard", 1.5],
    [3, "standard", 2],
    [0.5, "standard", 1],
    [3, "lower-end", 1],
  ] as const)("draws a density of %f on %s at %f", (density, quality, scale) => {
    vi.stubGlobal("devicePixelRatio", density);
    expect(get_render_scale({ quality })).toBe(scale);
  });
});

/** Starts a game on a Phaser that only remembers what it was asked for. */
function start_game(density: number) {
  vi.stubGlobal("devicePixelRatio", density);
  const observers: { notify: () => void; disconnect: ReturnType<typeof vi.fn> }[] = [];
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = vi.fn();
      disconnect = vi.fn();
      constructor(readonly notify: () => void) {
        observers.push(this);
      }
    },
  );
  const resize = vi.fn();
  const listeners = new Map<string, () => void>();
  const configs: { scale: Record<string, unknown> }[] = [];
  const phaser = {
    AUTO: 0,
    Scale: { RESIZE: "resize", NONE: "none", CENTER_BOTH: "centre" },
    Game: class {
      scale = { resize };
      events = { once: (name: string, listener: () => void) => listeners.set(name, listener) };
      constructor(config: { scale: Record<string, unknown> }) {
        configs.push(config);
      }
    },
  } as unknown as typeof Phaser;
  const parent = { clientWidth: 800, clientHeight: 600 };
  create_game(phaser, parent as HTMLElement, TEST_SETTINGS, class {} as never);
  return { scale: configs[0]!.scale, parent, observers, resize, listeners };
}

describe("create_game", () => {
  it("leaves the size to Phaser on an ordinary screen", () => {
    const { scale, observers } = start_game(1);
    expect(scale).toMatchObject({ mode: "resize", width: 800, height: 600 });
    expect(observers).toEqual([]);
  });

  it("draws more pixels on a dense screen and follows its host until the game ends", () => {
    const { scale, parent, observers, resize, listeners } = start_game(2);
    expect(scale).toMatchObject({ mode: "none", width: 1600, height: 1200, zoom: 0.5 });
    const [observer] = observers;
    Object.assign(parent, { clientWidth: 390, clientHeight: 700 });
    observer!.notify();
    expect(resize).toHaveBeenLastCalledWith(780, 1400);
    // A hidden host has no size, which would leave the camera dividing by zero.
    Object.assign(parent, { clientWidth: 0 });
    observer!.notify();
    expect(resize).toHaveBeenCalledTimes(1);
    listeners.get("destroy")!();
    expect(observer!.disconnect).toHaveBeenCalledTimes(1);
  });
});
