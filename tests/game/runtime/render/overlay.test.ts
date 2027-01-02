/**
 * Tests for the overlay over rendered art (`runtime/render/overlay.ts`): the placement ghost is the
 * item's own sprite and never outlives its use, because its picture may be dropped meanwhile, and
 * the tile cursor shows once the player has reached for the map. The painted overlay is pinned by
 * the render digests.
 */
import { describe, expect, it } from "vitest";

import { PLACEABLES } from "@/src/content";
import type { PlacedObject } from "@/src/game/core";
import { NO_SHIFT } from "@/src/game/runtime/render/baked/seating";
import { DEPTH_OVERLAY } from "@/src/game/runtime/render/geometry";
import { OverlayView } from "@/src/game/runtime/render/overlay";

import { create_harness } from "./baked/fixtures";

const BUILD_ID = "item.stacking-stool";
const CANDIDATE: PlacedObject = {
  id: "ghost",
  definitionId: BUILD_ID,
  origin: { x: 6, y: 6 },
  rotation: 0,
  open: false,
};

/** Builds an overlay over the rendered hall and the contexts of placing and not placing. */
async function create_overlay() {
  const harness = await create_harness();
  const overlay = new OverlayView(harness.scene.surface, harness.studio, {
    art: harness.art,
    get_seat_shift: () => NO_SHIFT,
  });
  const placing = (candidate = CANDIDATE) =>
    harness.get_context(harness.session.state, {
      buildTool: "place",
      selectedBuildId: candidate.definitionId,
      placementCandidate: () => candidate,
    });
  const idle = harness.get_context(harness.session.state);
  return { harness, overlay, placing, idle };
}

describe("OverlayView over rendered art", () => {
  it("shows the item's own sprite where it would stand", async () => {
    const { harness, overlay, placing } = await create_overlay();
    overlay.draw(placing());
    const [ghost] = harness.scene.find(/stacking-stool/);
    const sprite = harness.art.sprite(ghost!.frame!)!;
    expect(ghost).toMatchObject({
      x: 6.5 * 48 + sprite.x,
      y: 6.5 * 48 + sprite.y,
      scale: sprite.scale,
    });
  });

  it("shows the first drawing of an item that moves", async () => {
    const { harness, overlay, placing } = await create_overlay();
    const { placeables } = harness.art.manifest;
    const moving = PLACEABLES.find(({ id }) => placeables[id.slice("item.".length)]?.frames)!;
    overlay.draw(placing({ ...CANDIDATE, definitionId: moving.id }));
    expect([...harness.scene.images].map(({ frame }) => frame)).toEqual([
      `placeable/${moving.id.slice("item.".length)}@0.0`,
    ]);
  });

  it("lets go of the ghost as soon as nothing is being placed", async () => {
    const { harness, overlay, placing, idle } = await create_overlay();
    overlay.draw(placing());
    overlay.draw(idle);
    expect(harness.scene.images.size).toBe(0);
    overlay.draw(placing());
    expect(harness.scene.images.size).toBe(1);
    overlay.destroy();
    expect(harness.scene.images.size).toBe(0);
  });

  it("outlines no tile until the player points at one or moves to the map", async () => {
    const { harness, overlay, idle } = await create_overlay();
    overlay.draw(idle);
    expect(harness.scene.outlines).toEqual([]);
    overlay.draw({ ...idle, isMapFocused: true });
    expect(harness.scene.outlines).toEqual([{ x: 5 * 48 + 3, y: 5 * 48 + 3 }]);
    overlay.draw({ ...idle, hoverTile: { x: 7, y: 2 } });
    expect(harness.scene.outlines).toEqual([{ x: 7 * 48 + 3, y: 2 * 48 + 3 }]);
  });

  it("draws the cursor over the furniture, where the player can see it", async () => {
    const { harness, idle } = await create_overlay();
    const layers: { depth: number; has_outline: boolean }[] = [];
    const graphics = () => {
      const layer = { depth: 0, has_outline: false };
      layers.push(layer);
      const methods: Record<string, (value: number) => void> = {
        setDepth: (depth) => void (layer.depth = depth),
        strokeRoundedRect: () => void (layer.has_outline = true),
      };
      return new Proxy({}, { get: (_target, name: string) => methods[name] ?? (() => undefined) });
    };
    const surface = { add: { ...harness.scene.surface.add, graphics } };
    const look = { art: harness.art, get_seat_shift: () => NO_SHIFT };
    new OverlayView(surface as unknown as typeof harness.scene.surface, harness.studio, look).draw({
      ...idle,
      isMapFocused: true,
    });
    const outlined = layers.filter(({ has_outline }) => has_outline).map(({ depth }) => depth);
    expect(outlined).toEqual([DEPTH_OVERLAY]);
  });
});
