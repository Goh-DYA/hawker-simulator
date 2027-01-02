/**
 * Tests for the overlay over rendered art (`runtime/render/overlay.ts`): the placement ghost is the
 * item's own sprite and never outlives its use, because its picture may be dropped meanwhile. The
 * painted overlay is pinned by the render digests.
 */
import { describe, expect, it } from "vitest";

import { PLACEABLES } from "@/src/content";
import type { PlacedObject } from "@/src/game/core";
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
  const overlay = new OverlayView(harness.scene.surface, harness.studio, harness.art);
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
});
