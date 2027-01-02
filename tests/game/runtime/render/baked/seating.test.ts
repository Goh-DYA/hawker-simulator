/**
 * Tests for `runtime/render/baked/seating.ts`: seats are drawn pulled up to their table, from every
 * side, without ever reaching past its edge or leaving their own tile by far.
 */
import { describe, expect, it } from "vitest";

import type { TableTop } from "@/src/game/runtime/art/furniture/tables";
import {
  compute_seat_shift,
  compute_wiping_shift,
  NO_SHIFT,
} from "@/src/game/runtime/render/baked/seating";

const ROUND: TableTop = {
  shape: "ellipse",
  centreX: 96,
  centreY: 96,
  halfWidth: 32,
  halfDepth: 32,
  lift: 25,
};
const SQUARE: TableTop = { ...ROUND, shape: "rect", halfWidth: 19, halfDepth: 19 };

describe("compute_seat_shift", () => {
  it.each([
    ["north", 96, 24, false, 0, 1],
    ["south", 96, 168, false, 0, -1],
    ["west", 24, 96, true, 1, 0],
    ["east", 168, 96, true, -1, 0],
  ] as const)("pulls a seat on the %s side straight in", (_side, x, y, is_beside, way_x, way_y) => {
    const shift = compute_seat_shift(ROUND, x, y, is_beside);
    expect(Math.sign(shift.x)).toBe(way_x);
    expect(Math.sign(shift.y)).toBe(way_y);
    // The seat's middle stops short of the top's edge.
    expect(Math.hypot(x + shift.x - 96, y + shift.y - 96)).toBeGreaterThanOrEqual(32 + 16.9);
  });

  it("moves a seat off a round table's middle sideways as well", () => {
    const left = compute_seat_shift(ROUND, 72, 24, false);
    const right = compute_seat_shift(ROUND, 120, 24, false);
    expect(left.x).toBeGreaterThan(0);
    expect(right.x).toBe(-left.x);
    expect(right.y).toBe(left.y);
  });

  it("moves a seat at a straight edge only towards it", () => {
    expect(compute_seat_shift(SQUARE, 90, 48, false)).toEqual({ x: 0, y: 12 });
  });

  it("leaves a seat that is already close enough", () => {
    expect(compute_seat_shift({ ...SQUARE, halfDepth: 34 }, 96, 48, false)).toBe(NO_SHIFT);
  });

  it("never moves a seat by half a tile or more", () => {
    const shift = compute_seat_shift(ROUND, 96, -40, false);
    expect(Math.hypot(shift.x, shift.y)).toBeLessThan(24);
  });
});

describe("compute_wiping_shift", () => {
  it("puts a cleaner beside the seat, towards the middle of the table", () => {
    const seat = compute_seat_shift(ROUND, 72, 24, false);
    const cleaner = compute_wiping_shift(ROUND, 72, 24, false);
    expect(cleaner.y).toBe(seat.y);
    expect(cleaner.x).toBeGreaterThan(seat.x + 10);
  });

  it("still steps aside at a table one tile wide", () => {
    const cleaner = compute_wiping_shift(SQUARE, 144, 96, true);
    expect(Math.abs(cleaner.y)).toBeGreaterThan(10);
    expect(cleaner.x).toBeLessThan(0);
  });
});
