/**
 * What floats over the rendered hall or moves by itself: the trays guests left behind, sale
 * amounts, steam, turning fans, and the light that is multiplied over the whole scene.
 */
import { getSeatLocations } from "@/src/game/core";

import { TILE_SIZE } from "../../world";
import type { RenderContext } from "../context";
import { boundsForObject, DEPTH_EFFECTS, DEPTH_TINT, DEPTH_WORLD, depth_for } from "../geometry";
import { SlotMap, type ImageFactory } from "../sprites";
import type { TextureStudio } from "../textures";
import { bare_name } from "./keys";
import {
  compute_hall_light,
  get_light_size,
  get_light_step,
  LIGHT_SAMPLES,
  paint_light,
  type Lamp,
} from "./light";
import { BUBBLE_LIFT } from "./people";
import type { Stage } from "./stage";
import { SURROUND_TILES } from "./surround";

/** Start of the names of the textures the light over the hall is painted into. */
const LIGHT_KEY = "baked:light";
/** How much further a fitting's light reaches than the pool it throws on the floor. */
const LAMP_REACH = 1.5;
/** Puffs in a plume of steam. */
const STEAM_PUFFS = 4;
/** Simulation steps a puff takes to rise and fade. */
const STEAM_STEPS = 26;
/** Simulation steps a sale amount floats for. */
const SALE_STEPS = 12;
/** The most sale amounts shown at once. */
const MAX_SALES = 16;
/** The colour of a sale amount. */
const SALE_INK = "#b9f0c4";
/** Simulation steps per second. */
const STEPS_PER_SECOND = 10;
/** The angle still fan blades rest at, in degrees. */
const RESTING_ANGLE = 20;

/**
 * Puts the trays guests have left behind on their tables.
 *
 * @param stage - The view's shared state.
 * @param context - The render context.
 */
export function sync_left_trays(stage: Stage, context: RenderContext): void {
  const keys = Object.keys(context.snapshot.unclearedTrays);
  if (keys.length === 0) return;
  const seats = getSeatLocations(context.state.objects, context.catalog);
  const points = new Map(seats.map((seat) => [seat.key, seat.point]));
  for (const key of keys) {
    const point = points.get(key);
    if (!point) continue;
    const x = (point.x + 0.5) * TILE_SIZE;
    const y = (point.y + 0.5) * TILE_SIZE;
    const at = stage.find_meal(context, x, y);
    const depth = depth_for(DEPTH_WORLD, at.sortY);
    stage.brush.draw(stage.objects, `left:${key}`, "prop/used", at.x, at.y, depth);
  }
}

/**
 * Draws the steam for one display frame.
 *
 * @param stage - The view's shared state.
 * @param clock - The moment to draw, in simulation steps.
 */
export function draw_steam(stage: Stage, clock: number): void {
  for (const plume of stage.plumes) {
    for (let puff = 0; puff < STEAM_PUFFS; puff += 1) {
      const turn = (clock + plume.seed) / STEAM_STEPS + puff / STEAM_PUFFS;
      const age = stage.is_reduced ? (puff + 0.5) / STEAM_PUFFS : turn - Math.floor(turn);
      // Each puff keeps its own drift for its whole life, so it never jumps sideways.
      const life = stage.is_reduced ? 0 : Math.floor(turn);
      const drift = Math.sin(life * 2.4 + puff * 1.7) * 7 * age;
      stage.brush.draw_effect(stage.moving, `${plume.id}:${puff}`, "steam", {
        x: plume.x + drift * plume.size,
        y: plume.y - age * 34 * plume.size,
        scale: (0.35 + age * 0.75) * plume.size,
        alpha: Math.sin(Math.PI * Math.min(1, age * 1.1)) * 0.4,
        depth: DEPTH_EFFECTS,
      });
    }
  }
}

/**
 * Draws the turning fan blades for one display frame.
 *
 * @param stage - The view's shared state.
 * @param clock - The moment to draw, in simulation steps.
 */
export function draw_fans(stage: Stage, clock: number): void {
  for (const { id, sprite, x, y, lift, depth, turns } of stage.spinners) {
    const blades = stage.brush.art.sprite(sprite);
    if (!blades) continue;
    const turned = ((clock / STEPS_PER_SECOND) * turns * 360) % 360;
    // The blades turn about their hub, which hangs above the anchor and is not their middle.
    stage.moving.draw(id, {
      key: blades.key,
      frame: blades.frame,
      x,
      y: y - lift,
      originX: -blades.x / blades.width,
      originY: (-lift - blades.y) / blades.height,
      scale: blades.scale,
      angle: stage.is_reduced ? RESTING_ANGLE : turned,
      depth,
    });
  }
}

/** A sale amount on its way up. */
interface Sale {
  readonly id: string;
  readonly x: number;
  readonly y: number;
  readonly tick: number;
  readonly amount: number;
}

/**
 * Floats the amount of every sale up from the guest who paid.
 */
export class SaleTags {
  private sales: readonly Sale[] = [];
  private last_tick = -1;

  /**
   * Takes in this step's sales and places the amounts still floating.
   *
   * @param stage - The view's shared state.
   * @param context - The render context.
   */
  sync(stage: Stage, context: RenderContext): void {
    const { tick } = context.snapshot;
    if (tick !== this.last_tick) {
      // The clock runs backwards when another save is loaded, whose sales are not these.
      const floating = tick < this.last_tick ? [] : this.sales;
      const fresh = find_sales(context).filter(({ id }) => floating.every((old) => old.id !== id));
      this.sales = [...floating, ...fresh]
        .filter((sale) => tick - sale.tick <= SALE_STEPS)
        .slice(-MAX_SALES);
      this.last_tick = tick;
    }
    for (const { x, y, tick: sold_at, amount } of this.sales) {
      const age = Math.max(0, tick - sold_at) / SALE_STEPS;
      const rise = stage.is_reduced ? 8 : age * 18;
      stage.labels.place(x, y - BUBBLE_LIFT - rise, `+$${amount}`, SALE_INK);
    }
  }
}

/** Lists the sales in a snapshot whose guest is still in the hall. */
function find_sales({ snapshot }: RenderContext): Sale[] {
  return snapshot.events.flatMap((event) => {
    if (event.type !== "sale-completed" || !event.entityId || !event.amount) return [];
    const customer = snapshot.customers.find(({ id }) => id === event.entityId);
    if (!customer) return [];
    return {
      id: `${event.entityId}:${event.tick}`,
      x: (customer.position.x + 0.5) * TILE_SIZE,
      y: (customer.position.y + 0.5) * TILE_SIZE,
      tick: event.tick,
      amount: event.amount,
    };
  });
}

/**
 * Multiplies the light of the hour over the scene.
 */
export class LightView {
  private readonly slots: SlotMap;
  private painted_key = "";
  private texture = "";

  /**
   * @param create_image - The scene's image factory.
   * @param studio - The texture studio the light is painted with.
   */
  constructor(
    create_image: ImageFactory,
    private readonly studio: TextureStudio,
  ) {
    this.slots = new SlotMap(create_image);
  }

  /**
   * Repaints the light when the clock, the map or a lamp has changed.
   *
   * @param stage - The view's shared state.
   * @param context - The render context.
   * @param street_lamps - The lamps along the street.
   */
  sync(stage: Stage, context: RenderContext, street_lamps: readonly Lamp[]): void {
    const { map, elapsedMs } = context.snapshot;
    const lamps = [...street_lamps, ...find_lamps(stage, context)];
    const step = get_light_step(elapsedMs);
    const places = lamps.map(({ x, y, radius }) => `${x},${y},${radius}`);
    const key = `${step}:${map.width}x${map.height}:${places.join("|")}`;
    const before = this.texture;
    if (key !== this.painted_key) {
      this.painted_key = key;
      const { width, height } = get_light_size(map);
      // A hall that grows gets a new texture, so the sprite never shows one that is gone.
      this.texture = `${LIGHT_KEY}:${width}x${height}`;
      this.studio.paint_canvas(this.texture, width, height, (pixels) =>
        paint_light(pixels, map, compute_hall_light(step), lamps),
      );
    }
    this.slots.draw("light", {
      key: this.texture,
      x: -SURROUND_TILES * TILE_SIZE,
      y: -SURROUND_TILES * TILE_SIZE,
      originX: 0,
      originY: 0,
      scale: TILE_SIZE / LIGHT_SAMPLES,
      depth: DEPTH_TINT,
      blend: "MULTIPLY",
    });
    if (before && before !== this.texture) this.studio.release_canvas(before);
  }

  /** Destroys the sprite and its texture. */
  destroy(): void {
    this.slots.destroy();
    if (this.texture) this.studio.release_canvas(this.texture);
  }
}

/** Lists the lamps among the placed objects, in tiles. */
function find_lamps(stage: Stage, context: RenderContext): Lamp[] {
  return context.snapshot.objects.flatMap((object) => {
    const facts = stage.brush.art.manifest.placeables[bare_name(object.definitionId)];
    const bounds = facts?.light ? boundsForObject(object, context.catalog) : undefined;
    if (!facts?.light || !bounds) return [];
    return {
      x: bounds.centreX / TILE_SIZE,
      y: bounds.centreY / TILE_SIZE,
      radius: (facts.light / TILE_SIZE) * LAMP_REACH,
    };
  });
}
