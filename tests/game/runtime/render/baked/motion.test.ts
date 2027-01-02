/**
 * Tests for `runtime/render/baked/motion.ts`: people glide between simulation steps without jumps,
 * their legs follow the ground they cover, and those walking opposite ways keep apart.
 */
import { describe, expect, it } from "vitest";

import {
  MotionTracks,
  WALK_CYCLE_TILES,
  WALK_FRAMES,
  walk_frame,
} from "@/src/game/runtime/render/baked/motion";

/** Ground an average person walks in one step, in tiles. */
const PACE = 0.12;

/** Walks someone east from the origin for a number of steps. */
function walk_east(tracks: MotionTracks, steps: number, pace = PACE): void {
  for (let step = 0; step <= steps; step += 1) {
    tracks.begin_update(1);
    tracks.update("guest", { x: step * pace, y: 5 }, 0);
    tracks.end_update();
  }
}

describe("MotionTracks", () => {
  it("joins one step to the next without a jump", () => {
    const tracks = new MotionTracks();
    walk_east(tracks, 6);
    const end = tracks.sample("guest", 1)!;
    tracks.begin_update(1);
    tracks.update("guest", { x: 7 * 0.12, y: 5 }, 0);
    tracks.end_update();
    expect(tracks.sample("guest", 0)).toEqual(end);
  });

  it("moves evenly within a step", () => {
    const tracks = new MotionTracks();
    walk_east(tracks, 20);
    const at = [0, 0.25, 0.5, 0.75, 1].map((fraction) => tracks.sample("guest", fraction)!.x);
    const strides = at.slice(1).map((x, index) => x - at[index]!);
    for (const stride of strides) expect(stride).toBeCloseTo(0.03, 5);
  });

  it("walks as far in an update of several steps as in several updates", () => {
    const [often, seldom] = [new MotionTracks(), new MotionTracks()];
    walk_east(often, 12);
    walk_east(seldom, 0);
    for (const at of [4, 8, 12]) {
      seldom.begin_update(4);
      seldom.update("guest", { x: at * PACE, y: 5 }, 0);
      seldom.end_update();
    }
    expect(seldom.sample("guest", 1)!.x).toBeCloseTo(often.sample("guest", 1)!.x, 5);
    expect(seldom.sample("guest", 1)!.y).toBeCloseTo(often.sample("guest", 1)!.y, 5);
  });

  it("does not take a long update for a teleport", () => {
    const tracks = new MotionTracks();
    walk_east(tracks, 0);
    tracks.begin_update(40);
    tracks.update("guest", { x: 40 * PACE, y: 5 }, 0);
    tracks.end_update();
    expect(tracks.sample("guest", 0)).toMatchObject({ x: 0, y: 5 });
  });

  it("keeps opposite walkers on opposite sides of the same line", () => {
    const tracks = new MotionTracks();
    for (let step = 0; step < 20; step += 1) {
      tracks.begin_update(1);
      tracks.update("east", { x: step * 0.12, y: 5 }, 0);
      tracks.update("west", { x: 3 - step * 0.12, y: 5 }, 0);
      tracks.end_update();
    }
    expect(tracks.sample("east", 1)!.y).toBeLessThan(4.9);
    expect(tracks.sample("west", 1)!.y).toBeGreaterThan(5.1);
  });

  it("places a teleported person at once instead of sliding them across the hall", () => {
    const tracks = new MotionTracks();
    walk_east(tracks, 3);
    tracks.begin_update(1);
    tracks.update("guest", { x: 12, y: 9 }, 0);
    tracks.end_update();
    expect(tracks.sample("guest", 0)).toMatchObject({ x: 12, y: 9 });
  });

  it("forgets people who have left", () => {
    const tracks = new MotionTracks();
    walk_east(tracks, 2);
    tracks.begin_update(1);
    tracks.end_update();
    expect(tracks.sample("guest", 1)).toBeUndefined();
  });
});

describe("walk_frame", () => {
  it("shows every drawing once over one cycle, in order", () => {
    const shown = Array.from({ length: WALK_FRAMES }, (_, index) =>
      walk_frame(((index + 0.5) / WALK_FRAMES) * WALK_CYCLE_TILES),
    );
    expect(shown).toEqual(Array.from({ length: WALK_FRAMES }, (_, index) => index));
  });

  it("takes fewer steps over the same ground for someone with a longer stride", () => {
    expect(walk_frame(0.4, 0.8)).toBe(WALK_FRAMES / 2);
    expect(walk_frame(0.4, 1.6)).toBe(WALK_FRAMES / 4);
  });
});
