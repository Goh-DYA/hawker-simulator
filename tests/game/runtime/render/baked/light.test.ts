/**
 * Tests for `runtime/render/baked/light.ts`: the hall is shaded by day and lit after dark, the
 * street does the opposite, and the light never jumps from one repaint to the next.
 */
import { describe, expect, it } from "vitest";

import { OPERATING_DAY_MS } from "@/src/game/core";
import {
  compute_hall_light,
  get_light_size,
  get_light_step,
  LIGHT_SAMPLES,
  paint_light,
  type Lamp,
} from "@/src/game/runtime/render/baked/light";
import { SURROUND_TILES } from "@/src/game/runtime/render/baked/surround";

const MAP = { width: 24, height: 16 };
const NOON = Math.floor(OPERATING_DAY_MS * 0.3);
const LATE = OPERATING_DAY_MS - 1;

/** Paints a moment and returns a reader of its brightness at a tile position. */
function paint_at(elapsed_ms: number, lamps: readonly Lamp[] = []) {
  const { width, height } = get_light_size(MAP);
  const pixels = new Uint8ClampedArray(width * height * 4);
  paint_light(pixels, MAP, compute_hall_light(get_light_step(elapsed_ms)), lamps);
  return (x: number, y: number) => {
    const column = Math.floor((x + SURROUND_TILES) * LIGHT_SAMPLES);
    const row = Math.floor((y + SURROUND_TILES) * LIGHT_SAMPLES);
    const at = (row * width + column) * 4;
    return [...pixels.slice(at, at + 4)] as [number, number, number, number];
  };
}

/** Adds up a colour's channels. */
function brightness([red, green, blue]: readonly number[]): number {
  return (red ?? 0) + (green ?? 0) + (blue ?? 0);
}

describe("paint_light", () => {
  it("covers every sample with an opaque colour", () => {
    const { width, height } = get_light_size(MAP);
    const pixels = new Uint8ClampedArray(width * height * 4);
    paint_light(pixels, MAP, compute_hall_light(0), []);
    for (let at = 3; at < pixels.length; at += 4) expect(pixels[at]).toBe(255);
  });

  it("makes the garden brighter than the hall at noon", () => {
    const read = paint_at(NOON);
    expect(brightness(read(-6, 8))).toBeGreaterThan(brightness(read(12, 8)) + 60);
  });

  it("throws the roof's shadow to the south east", () => {
    const read = paint_at(NOON);
    expect(brightness(read(12, 17))).toBeLessThan(brightness(read(12, -1.5)) - 60);
    expect(brightness(read(25, 8))).toBeLessThan(brightness(read(-1, 8)) - 60);
  });

  it("makes the hall brighter than the garden after dark", () => {
    const read = paint_at(LATE);
    expect(brightness(read(12, 8))).toBeGreaterThan(brightness(read(-8, 8)) + 200);
  });

  it("lights the ground under a lamp only after dark", () => {
    const lamps = [{ x: 12, y: 21, radius: 3 }];
    expect(paint_at(NOON, lamps)(12, 21)).toEqual(paint_at(NOON)(12, 21));
    expect(brightness(paint_at(LATE, lamps)(12, 21))).toBeGreaterThan(
      brightness(paint_at(LATE)(12, 21)) + 100,
    );
  });
});

describe("compute_hall_light", () => {
  it("never changes by more than a few shades between repaints", () => {
    const last = get_light_step(LATE);
    for (let step = 1; step <= last; step += 1) {
      const before = compute_hall_light(step - 1);
      const after = compute_hall_light(step);
      for (const part of ["outdoors", "shadow", "indoors"] as const)
        for (const channel of [0, 1, 2] as const)
          expect(Math.abs(after[part][channel] - before[part][channel])).toBeLessThan(7);
    }
  });
});
