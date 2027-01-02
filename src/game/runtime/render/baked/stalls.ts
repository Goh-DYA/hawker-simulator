/**
 * The rendered stalls. An open stall is a stack of layers, from the back: the stall itself, the
 * stallholder's shadow, the stallholder, the counter in front of them, and the dishes on it. Its
 * lightbox is drawn once more over the evening light.
 */
import { STALL_BY_ID } from "@/src/content";
import type { PlacedObject } from "@/src/game/core";

import type { Facing } from "../../art/specs";
import { stableVisualHash } from "../../visuals/palette";
import type { ObjectVisualBounds, RenderContext } from "../context";
import { DEPTH_WORLD, depth_for } from "../geometry";
import { RENDERED_LABEL_INK, RENDERED_LABEL_WARNING } from "../labels";
import {
  displayDishIdsForStall,
  stallServiceVisualState,
  type StallServiceVisualState,
} from "../stall";
import { DEPTH_LIT, LAYER_STEP } from "./draw";
import { bare_name, dish_key, stall_key } from "./keys";
import type { KitchenFacts } from "./manifest";
import type { Stage } from "./stage";

/** Depth of each layer below the stall's own place in the sorting. */
const LAYERS = {
  stall: LAYER_STEP * 4,
  shade: LAYER_STEP * 3.5,
  vendor: LAYER_STEP * 3,
  counter: LAYER_STEP * 2,
  dishes: LAYER_STEP,
} as const;
/** The way the stallholder faces, by quarter turns of the stall. */
const VENDOR_FACINGS: readonly Facing[] = ["south", "west", "north", "east"];
/** Height of the steam over a working stallholder's feet, in world pixels. */
const STEAM_LIFT = 44;
/** Guests a stall can queue when the catalog does not say. */
const DEFAULT_QUEUE_CAPACITY = 7;

/**
 * Brings one stall in line with a render context.
 *
 * @param stage - The view's shared state.
 * @param context - The render context.
 * @param object - The placed stall.
 * @param bounds - Its footprint.
 * @param lamps - How much of the light is lamplight, from 0 to 1.
 */
export function sync_stall(
  stage: Stage,
  context: RenderContext,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
  lamps: number,
): void {
  const { brush, objects } = stage;
  const { definitionId, rotation } = object;
  const { centreX: x, centreY: y } = bounds;
  const depth = depth_for(DEPTH_WORLD, bounds.maxY);
  const kitchen = brush.art.manifest.stalls[bare_name(definitionId)]?.[rotation / 90];
  if (object.open && kitchen) {
    brush.draw(objects, object.id, stall_key(definitionId, rotation), x, y, depth - LAYERS.stall);
    const front = stall_key(definitionId, rotation, ".front");
    brush.draw(objects, `${object.id}:front`, front, x, y, depth - LAYERS.counter);
    // At dusk the lightbox stays bright while the tint darkens everything around it.
    const glow = stall_key(definitionId, rotation, ".glow");
    const alpha = Math.min(1, Math.max(0, (lamps - 0.35) / 0.4));
    brush.draw(objects, `${object.id}:glow`, glow, x, y, DEPTH_LIT, { alpha });
    const service = stallServiceVisualState(context.snapshot, object.id);
    draw_vendor(stage, context, object, bounds, kitchen, service, depth);
    draw_counter_dishes(stage, context, object, bounds, kitchen, service, depth - LAYERS.dishes);
  } else {
    const shut = stall_key(definitionId, rotation, ".shut");
    brush.draw(objects, object.id, shut, x, y, depth - LAYERS.stall);
  }
  if (context.state.neighbourhood?.writerPickStallIds.includes(definitionId)) {
    const place = { x: bounds.maxX - 20, y: bounds.minY - 20, scale: 0.6, depth: DEPTH_LIT };
    brush.draw_effect(objects, `${object.id}:plaque`, "writer-plaque", place);
  }
  label_queue(stage, context, object, bounds);
}

/** Draws the stallholder at work, and the steam of their cooking. */
function draw_vendor(
  stage: Stage,
  context: RenderContext,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
  kitchen: KitchenFacts,
  service: StallServiceVisualState,
  depth: number,
): void {
  const seed = stableVisualHash(object.id) % 60;
  const x = bounds.centreX + kitchen.vendor[0];
  const y = bounds.centreY + kitchen.vendor[1];
  stage.brush.draw_person(
    stage.objects,
    `${object.id}:vendor`,
    bare_name(object.definitionId),
    VENDOR_FACINGS[object.rotation / 90] ?? "south",
    get_vendor_pose(service.activity, context.snapshot.tick + seed, stage.is_reduced),
    x,
    y,
    depth - LAYERS.vendor,
    depth - LAYERS.shade,
  );
  if (service.activity === "prepare") {
    stage.plumes.push({ id: `${object.id}:steam`, x, y: y - STEAM_LIFT, size: 1, seed });
  }
}

/**
 * Chooses the stallholder's drawing.
 *
 * @param activity - What the stall is doing.
 * @param step - The simulation tick, moved by an offset of the stall's own.
 * @param is_reduced - Hold the first drawing of each activity.
 * @returns The pose name.
 */
export function get_vendor_pose(
  activity: StallServiceVisualState["activity"],
  step: number,
  is_reduced: boolean,
): string {
  if (activity === "prepare") return `prepare${is_reduced ? 0 : Math.floor(step / 2) % 4}`;
  if (activity === "order") return `order${is_reduced ? 0 : Math.floor(step / 7) % 2}`;
  // Every now and then an idle stallholder looks about.
  return `idle${!is_reduced && step % 80 > 56 ? 1 : 0}`;
}

/** Sets out the dish being cooked and some of the menu on the counter. */
function draw_counter_dishes(
  stage: Stage,
  context: RenderContext,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
  kitchen: KitchenFacts,
  service: StallServiceVisualState,
  depth: number,
): void {
  const stall = STALL_BY_ID.get(object.definitionId);
  if (!stall) return;
  const { brush, objects } = stage;
  const { preparingDishId, preparingVariantId } = service;
  const menu = context.stallMenus[object.definitionId] ?? [];
  const preferred = preparingDishId ? [preparingDishId, ...menu] : menu;
  const dish_ids = displayDishIdsForStall(stall, preferred, kitchen.slots.length);
  dish_ids.forEach((dish_id, index) => {
    const slot = kitchen.slots[index];
    if (!slot) return;
    const variant_id =
      dish_id === preparingDishId ? preparingVariantId : context.activeDishVariants[dish_id];
    const key = dish_key(dish_id, variant_id, 0, (candidate) => brush.art.has(candidate));
    const x = bounds.centreX + slot[0];
    const y = bounds.centreY + slot[1];
    brush.draw(objects, `${object.id}:dish:${index}`, key, x, y, depth);
  });
}

/** Says how long the line is, on a tag by the counter's corner, clear of the line and the menu. */
function label_queue(
  stage: Stage,
  context: RenderContext,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
): void {
  const { length } = context.snapshot.queues[object.id] ?? [];
  if (length === 0) return;
  const stall = context.catalog.placeables[object.definitionId]?.stall;
  const is_full = length >= (stall?.queueCapacity ?? DEFAULT_QUEUE_CAPACITY);
  const { minX, maxX, minY, maxY } = bounds;
  const [x, y] = {
    0: [minX + 28, maxY + 10] as const,
    90: [minX - 28, maxY - 12] as const,
    180: [maxX - 28, minY - 10] as const,
    270: [maxX + 28, maxY - 12] as const,
  }[object.rotation];
  stage.labels.place(
    x,
    y,
    is_full ? `${length} in line · full` : `${length} in line`,
    is_full ? RENDERED_LABEL_WARNING : RENDERED_LABEL_INK,
  );
}
