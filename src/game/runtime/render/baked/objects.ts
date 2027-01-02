/**
 * The rendered placeables: tables, seats, plants, lamps, fans, clocks and signs. Stalls have their
 * own module, because they are built up from several layers.
 */
import { PLACEABLE_BY_ID } from "@/src/content";
import { operatingMinuteOfDay, type PlacedObject } from "@/src/game/core";

import { has_backrest } from "../../art/furniture/seats";
import { stableVisualHash } from "../../visuals/palette";
import { visualRecipeForPlaceable } from "../../visuals/placeable";
import { lamp_pulse, lamp_strength } from "../atmosphere";
import type { ObjectVisualBounds, RenderContext } from "../context";
import {
  boundsForObject,
  DEPTH_LIGHT_POOLS,
  DEPTH_OVERHEAD,
  DEPTH_WORLD,
  depth_for,
} from "../geometry";
import { LAYER_STEP } from "./draw";
import { bare_name, placeable_key } from "./keys";
import type { PlaceableFacts } from "./manifest";
import type { Stage } from "./stage";
import { sync_stall } from "./stalls";

/** Turns a ceiling fan makes per simulated second. */
const FAN_TURNS_PER_SECOND = 1.7;
/** Turns a giant ceiling fan makes per simulated second. */
const GIANT_FAN_TURNS_PER_SECOND = 0.7;
/** Drawings a small fan or a water jet shows per simulated second. */
const MOTION_FRAMES_PER_SECOND = 9;
/** Simulation steps per second. */
const STEPS_PER_SECOND = 10;
/** Strength of a fitting's pool of light on the floor after dark. */
const POOL_STRENGTH = 0.5;
/** How far upright surfaces are squashed on screen; the camera looks down at the hall. */
const FACE_SQUASH = 0.7;

/**
 * Brings every placed object in line with a render context.
 *
 * @param stage - The view's shared state.
 * @param context - The render context.
 */
export function sync_objects(stage: Stage, context: RenderContext): void {
  const lamps = lamp_strength(context.snapshot.elapsedMs);
  for (const object of context.snapshot.objects) {
    const visual = context.visuals[object.definitionId];
    const bounds = boundsForObject(object, context.catalog);
    if (!visual || !bounds) continue;
    if (visual.category === "stall") sync_stall(stage, context, object, bounds, lamps);
    else sync_placeable(stage, context, object, bounds, lamps);
  }
}

function sync_placeable(
  stage: Stage,
  context: RenderContext,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
  lamps: number,
): void {
  const { brush, objects } = stage;
  const { tick, elapsedMs } = context.snapshot;
  const facts = brush.art.manifest.placeables[bare_name(object.definitionId)];
  if (!facts) return;
  const shift = stage.get_seat_shift(object.id);
  const x = bounds.centreX + shift.x;
  const y = bounds.centreY + shift.y;
  const key = placeable_key(brush.art.manifest, object.definitionId, object.rotation);
  const frame = get_motion_frame(facts, tick, stage.is_reduced);
  if (facts.band === "over") {
    const depth = depth_for(DEPTH_OVERHEAD, bounds.maxY);
    const shadow_depth = DEPTH_LIGHT_POOLS - 0.5;
    brush.draw(objects, `${object.id}:shadow`, `${key}.shadow${frame}`, x, y, shadow_depth);
    brush.draw(objects, object.id, `${key}${frame}`, x, y, depth);
    if (facts.hub) add_fan(stage, object, x, y, facts.hub, depth - LAYER_STEP);
  } else {
    const depth = depth_for(DEPTH_WORLD, get_sort_y(context, object, bounds, facts));
    brush.draw(objects, object.id, `${key}${frame}`, x, y, depth);
    if (facts.clock && object.rotation === 0) {
      const [lift, radius] = facts.clock;
      draw_hands(stage, object.id, x, y - lift, radius, depth + LAYER_STEP, elapsedMs);
    }
  }
  if (facts.light) {
    const pulse = lamp_pulse(tick, stableVisualHash(object.id) % 97, stage.is_reduced);
    const strength = POOL_STRENGTH * lamps * pulse;
    const diameter = facts.light * 2;
    brush.draw_glow(objects, `${object.id}:pool`, x, y + 4, diameter, DEPTH_LIGHT_POOLS, strength);
  }
}

/** Names the drawing of its loop a moving item shows now; empty for an item that does not move. */
function get_motion_frame(facts: PlaceableFacts, tick: number, is_reduced: boolean): string {
  if (!facts.frames) return "";
  const step = Math.floor((tick / STEPS_PER_SECOND) * MOTION_FRAMES_PER_SECOND);
  return `.${is_reduced ? 0 : step % facts.frames}`;
}

/** Finds the world y an object that stands on the floor sorts at. */
function get_sort_y(
  context: RenderContext,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
  facts: PlaceableFacts,
): number {
  if (facts.band === "north") return bounds.minY + 2;
  const category = context.visuals[object.definitionId]?.category;
  if (category !== "seat" || object.rotation !== 180) return bounds.maxY;
  const tags = PLACEABLE_BY_ID.get(object.definitionId)?.tags;
  const recipe = visualRecipeForPlaceable(object.definitionId, category, tags);
  // A chair turned away from the camera has its back in front of whoever sits on it.
  return bounds.maxY + (has_backrest(recipe) ? 0.75 : 0);
}

/** Hands a ceiling fan's blades to the moving parts. */
function add_fan(
  stage: Stage,
  object: PlacedObject,
  x: number,
  y: number,
  lift: number,
  depth: number,
): void {
  const name = bare_name(object.definitionId);
  stage.spinners.push({
    id: `${object.id}:blades`,
    sprite: `placeable/${name}.blades`,
    x,
    y,
    lift,
    depth,
    turns: name.startsWith("giant") ? GIANT_FAN_TURNS_PER_SECOND : FAN_TURNS_PER_SECOND,
  });
}

/** Turns a clock's hands to the time of day in the hall. */
function draw_hands(
  stage: Stage,
  id: string,
  x: number,
  y: number,
  radius: number,
  depth: number,
  elapsed_ms: number,
): void {
  const hand = stage.brush.art.sprite("prop/hand");
  if (!hand) return;
  const minute = operatingMinuteOfDay(elapsed_ms);
  const hands = [
    { name: "hour", turn: minute / 720, length: 0.5 },
    { name: "minute", turn: minute / 60, length: 0.78 },
  ];
  for (const { name, turn, length } of hands) {
    const way = turn * Math.PI * 2 - Math.PI / 2;
    // The face stands upright, so everything on it is squashed to the scene's height scale.
    const dx = Math.cos(way);
    const dy = Math.sin(way) * FACE_SQUASH;
    stage.objects.draw(`${id}:${name}`, {
      key: hand.key,
      frame: hand.frame,
      x,
      y,
      originX: -hand.x / hand.width,
      originY: 0.5,
      scale: ((radius * length * Math.hypot(dx, dy)) / (hand.width + hand.x)) * hand.scale,
      angle: (Math.atan2(dy, dx) * 180) / Math.PI,
      depth,
    });
  }
}
