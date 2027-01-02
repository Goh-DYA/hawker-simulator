/**
 * Tests for `runtime/render/baked/world.ts` and the modules it is made of: the whole catalogue and a
 * busy service are drawn without asking for art that does not exist, and the details a player would
 * notice hold: the picture of a paused game, seated diners, the ring under a guest, reduced motion.
 */
import { describe, expect, it } from "vitest";

import { PLACEABLES, STALLS } from "@/src/content";
import {
  ROTATIONS,
  stepSimulation,
  type GameState,
  type PlacedObject,
  type Customer,
} from "@/src/game/core";
import { KEEP_UNUSED_MS } from "@/src/game/runtime/render/baked/library";
import { get_vendor_pose } from "@/src/game/runtime/render/baked/stalls";
import { TILE_SIZE } from "@/src/game/runtime/world";

import { add_objects, create_harness, open_stalls } from "./fixtures";

/** Simulation steps of the busy service, in which guests arrive, queue, eat and leave. */
const SERVICE_STEPS = 1_600;
/** Display frames drawn between two steps. */
const FRACTIONS = [0, 0.5, 1];
/** Sprites of people, without their shadows. */
const PERSON = /^person\/(?!shade)[^/]+\//;

/** Lists the guests of a centre, whose state keys them by ID. */
function list_guests(state: GameState): readonly Customer[] {
  return Object.values(state.customers);
}

type Harness = Awaited<ReturnType<typeof create_harness>>;

/** Records every sprite asked for that was never packed. */
function watch_missing({ art }: Harness): Set<string> {
  const missing = new Set<string>();
  const find = art.sprite.bind(art);
  art.sprite = (key) => {
    if (!art.has(key)) missing.add(key);
    return find(key);
  };
  return missing;
}

/** Runs the simulation until a condition holds. */
function run_until(state: GameState, is_reached: (state: GameState) => boolean): GameState {
  let current = state;
  for (let step = 0; step < SERVICE_STEPS; step += 1) {
    if (is_reached(current)) return current;
    current = stepSimulation(current);
  }
  throw new Error("The service never reached that point");
}

describe("BakedWorldView", () => {
  it("draws everything that can be built, in every rotation, open and shut", async () => {
    const harness = await create_harness();
    const missing = watch_missing(harness);
    const placed = [...PLACEABLES, ...STALLS].flatMap(({ id }) =>
      ROTATIONS.flatMap((rotation) =>
        [true, false].map((open): PlacedObject => ({
          id: `${id}@${rotation}-${open}`,
          definitionId: id,
          origin: { x: 4, y: 4 },
          rotation,
          open,
        })),
      ),
    );
    harness.show(add_objects(harness.session.state, placed), {}, 0.5);
    // These hang so high or edge-on that they throw no shadow worth a sprite; nothing else may be
    // missing, and losing another shadow is noticed.
    expect([...missing].sort()).toMatchInlineSnapshot(`
      [
        "placeable/accessible-wayfinding-sign@0.shadow",
        "placeable/ceiling-fan@0.shadow",
        "placeable/ceiling-tube-light@0.shadow",
        "placeable/ceiling-tube-light@90.shadow",
        "placeable/counter-task-light@0.shadow",
        "placeable/counter-task-light@90.shadow",
        "placeable/fabric-ceiling-bunting@0.shadow",
        "placeable/fabric-ceiling-bunting@90.shadow",
        "placeable/festive-string-lights@0.shadow",
        "placeable/festive-string-lights@90.shadow",
        "placeable/giant-ceiling-fan@0.shadow",
        "placeable/pendant-dining-light@0.shadow",
        "placeable/queue-etiquette-sign@90.shadow",
        "placeable/stall-row-marker@90.shadow",
        "placeable/tray-return-arrow-sign@90.shadow",
      ]
    `);
    expect(harness.scene.find(/^placeable\//).length).toBeGreaterThan(PLACEABLES.length * 4);
  });

  it("draws a busy service without a missing sprite, and nothing once it is destroyed", async () => {
    const harness = await create_harness();
    const missing = watch_missing(harness);
    let state = open_stalls(harness.session.state);
    let busiest = 0;
    for (let step = 0; step < SERVICE_STEPS; step += 1) {
      state = stepSimulation(state);
      const is_reduced = step % 400 > 340;
      harness.view.sync(harness.get_context(state, { is_reduced }));
      for (const fraction of FRACTIONS) harness.view.animate(fraction);
      busiest = Math.max(busiest, list_guests(state).length);
    }
    expect(busiest).toBeGreaterThan(5);
    expect([...missing]).toEqual([]);
    expect(harness.scene.find_orphans(harness.textures)).toEqual([]);

    harness.view.destroy();
    expect(harness.scene.images.size).toBe(0);
    expect(harness.canvases.size).toBe(0);
  });

  it("never shows a texture that was dropped, even after a long pause", async () => {
    const clock = { now: 0 };
    const harness = await create_harness({ now: () => clock.now });
    const loaded = harness.textures.frames.size;
    const state = run_until(
      open_stalls(harness.session.state),
      (now) => list_guests(now).length > 2,
    );
    harness.show(state);
    clock.now = KEEP_UNUSED_MS * 3;
    harness.view.animate(1);
    expect(harness.scene.find_orphans(harness.textures)).toEqual([]);
    harness.show(stepSimulation(state));
    expect(harness.scene.find_orphans(harness.textures)).toEqual([]);
    // The stalls and people who are not here have been let go.
    expect(harness.textures.frames.size).toBeLessThan(loaded / 2);
  });

  it("keeps the picture of a paused game still", async () => {
    const harness = await create_harness();
    const state = run_until(
      open_stalls(harness.session.state),
      (now) => list_guests(now).length > 2,
    );
    harness.show(state, {}, 0.4);
    const before = JSON.stringify([...harness.scene.images]);
    harness.show(state, {}, 0.4);
    expect(JSON.stringify([...harness.scene.images])).toBe(before);
  });

  it("shows a cleaner hired while the game is paused", async () => {
    const harness = await create_harness();
    const state = stepSimulation(harness.session.state);
    harness.show(state);
    const count_crew = () => harness.scene.find(/^person\/crew-\d+\//).length;
    const before = count_crew();
    const station: PlacedObject = {
      id: "station",
      definitionId: PLACEABLES.find(({ id }) => id.includes("dual-bay-tray-return"))!.id,
      origin: { x: 3, y: 3 },
      rotation: 0,
      open: false,
    };
    harness.show(add_objects(state, [station]));
    expect(count_crew()).toBeGreaterThan(before);
  });

  it("keeps the ring under a diner who has pulled up to the table", async () => {
    const harness = await create_harness();
    const is_eating = ({ status, stateElapsedMs }: Customer) =>
      status === "eating" && stateElapsedMs > 1_500;
    let state = open_stalls(harness.session.state);
    // Guests slide to their table over several steps, so the steps in between are drawn too.
    state = run_until(state, (now) => {
      harness.view.sync(harness.get_context(now));
      return list_guests(now).some(is_eating);
    });
    const diner = list_guests(state).find(is_eating)!;
    harness.show(state, { selectedCustomerId: diner.id });
    const [ring] = harness.scene.circles;
    const middle = {
      x: (diner.position.x + 0.5) * TILE_SIZE,
      y: (diner.position.y + 0.5) * TILE_SIZE,
    };
    expect(Math.hypot(ring!.x - middle.x, ring!.y - middle.y)).toBeGreaterThan(1);
    const art_sprite = harness.scene
      .find(PERSON)
      .map(({ frame, x, y, is_flipped }) => {
        const sprite = harness.art.sprite(frame!)!;
        return { x: x - (is_flipped ? -sprite.x - sprite.width : sprite.x), y: y - sprite.y };
      })
      .filter(({ x, y }) => Math.hypot(x - ring!.x, y - ring!.y) < 0.01);
    expect(art_sprite).toHaveLength(1);
  });

  it("moves people evenly when one picture covers several steps", async () => {
    const harness = await create_harness();
    const is_walking = ({ status, path, pathIndex }: Customer) =>
      status === "walking-to-seat" && path.length - pathIndex > 8;
    let state = run_until(open_stalls(harness.session.state), (now) =>
      list_guests(now).some(is_walking),
    );
    const walker = list_guests(state).find(is_walking)!;
    const places: { x: number; y: number }[] = [];
    // Ten times the speed at 60 frames a second: now one step to a picture, now two.
    for (let frame = 1, steps = 0; frame <= 9; frame += 1) {
      const now = (frame * 10) / 6;
      for (; steps < Math.floor(now); steps += 1) state = stepSimulation(state);
      harness.show(state, { selectedCustomerId: walker.id }, now % 1);
      places.push({ ...harness.scene.circles.at(-1)! });
    }
    const strides = places.slice(3).map(({ x, y }, index) => {
      const before = places[index + 2]!;
      return Math.hypot(x - before.x, y - before.y);
    });
    expect(Math.min(...strides)).toBeGreaterThan(Math.max(...strides) * 0.6);
  });

  it("holds everyone still at their place when motion is reduced", async () => {
    const harness = await create_harness();
    const state = run_until(open_stalls(harness.session.state), (now) =>
      list_guests(now).some(({ status }) => status === "walking-to-seat"),
    );
    harness.show(state, { is_reduced: true }, 0.2);
    const before = JSON.stringify([...harness.scene.images]);
    harness.view.animate(0.9);
    expect(JSON.stringify([...harness.scene.images])).toBe(before);
    expect(harness.scene.find(/walk\d/)).toEqual([]);
  });
});

describe("get_vendor_pose", () => {
  it("steps through each activity's drawings and holds the first when motion is reduced", () => {
    const poses = (activity: "prepare" | "order" | "idle", is_reduced: boolean) => [
      ...new Set(
        Array.from({ length: 160 }, (_, step) => get_vendor_pose(activity, step, is_reduced)),
      ),
    ];
    expect(poses("prepare", false)).toEqual(["prepare0", "prepare1", "prepare2", "prepare3"]);
    expect(poses("order", false)).toEqual(["order0", "order1"]);
    expect(poses("idle", false)).toEqual(["idle0", "idle1"]);
    for (const activity of ["prepare", "order", "idle"] as const) {
      expect(poses(activity, true)).toEqual([`${activity}0`]);
    }
  });
});
