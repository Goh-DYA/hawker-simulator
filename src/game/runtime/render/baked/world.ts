/**
 * The world view for rendered art: the hall, its street, the stalls, furniture, food and people as
 * path-traced sprites from the {@link ArtLibrary}.
 *
 * It takes the same render context as the painted `WorldView`, which stays as the fallback while
 * the art is missing and for high contrast. The work is split in two. {@link BakedWorldView.sync}
 * runs once per simulation step and decides what is in the picture; {@link BakedWorldView.animate}
 * runs on every display frame and only moves things: people between their last two steps, fan
 * blades, steam and light. Everything moves by the simulation clock, so pausing freezes the hall.
 */
import type Phaser from "phaser";

import { DISH_BY_ID, PLACEABLE_BY_ID, STALL_BY_ID } from "@/src/content";
import {
  getSeatLocations,
  getUtilityInfluence,
  mealConsumptionFraction,
  type PlacedObject,
  operatingMinuteOfDay,
} from "@/src/game/core";

import { has_backrest } from "../../art/furniture/seats";
import { EFFECT_SIZE, facing_for_direction, type EffectKind, type Facing } from "../../art/specs";
import { animationPoseForCustomer } from "../../visuals/customer";
import { stableVisualHash } from "../../visuals/palette";
import { visualRecipeForPlaceable } from "../../visuals/placeable";
import { TILE_SIZE } from "../../world";
import { lamp_pulse, lamp_strength } from "../atmosphere";
import type { ObjectVisualBounds, RenderContext } from "../context";
import { CrewMotion } from "../crew";
import {
  boundsForObject,
  DEPTH_EFFECTS,
  DEPTH_FLOOR,
  DEPTH_INDICATORS,
  DEPTH_LIGHT_POOLS,
  DEPTH_OVERHEAD,
  DEPTH_TINT,
  DEPTH_WORLD,
  depth_for,
  renderedCustomerPosition,
} from "../geometry";
import { RENDERED_LABEL_INK, RENDERED_LABEL_WARNING, type LabelPool } from "../labels";
import { SlotMap } from "../sprites";
import { displayDishIdsForStall, stallServiceVisualState } from "../stall";
import { STANDARD_PIXEL_RATIO, type TextureStudio } from "../textures";
import { nearest_table_meal_anchor, type WorldSceneSurface } from "../world";
import { bare_name, dish_key, guest_name, person_key, placeable_key, stall_key } from "./keys";
import type { ArtLibrary, ArtSprite } from "./library";
import {
  compute_hall_light,
  get_light_size,
  get_light_step,
  LIGHT_SAMPLES,
  paint_light,
  type Lamp,
} from "./light";
import { MotionTracks, walk_frame } from "./motion";
import {
  compute_wiping_shift,
  NO_SHIFT,
  plan_seat_shifts,
  rendered_table_top,
  type SeatShift,
} from "./seating";
import { plan_surround, SURROUND_TILES, type SurroundPlan } from "./surround";

/** Depth steps between the layers of one stall, all below anything standing south of it. */
const LAYER_STEP = 0.00001;
/** Depth just above the time-of-day tint, for things that give light of their own. */
const DEPTH_LIT = DEPTH_TINT + 1;
/** Start of the names of the textures the light over the hall is painted into. */
const LIGHT_KEY = "baked:light";
/** The furthest a diner slides towards their table in one simulation step, in world pixels. */
const SLIDE_STEP = 5;
/** The warm colour of lamplight on the floor. */
const LAMP_TINT = 0xffd08a;
/** Turns a ceiling fan makes per simulated second. */
const FAN_TURNS_PER_SECOND = 1.7;
/** Turns a giant ceiling fan makes per simulated second. */
const GIANT_FAN_TURNS_PER_SECOND = 0.7;
/** Drawings a small fan or a water jet shows per simulated second. */
const MOTION_FRAMES_PER_SECOND = 9;
/** Simulation steps per second. */
const STEPS_PER_SECOND = 10;
/** Puffs in a stall's plume. */
const STEAM_PUFFS = 4;
/** Steps a puff takes to rise and fade. */
const STEAM_STEPS = 26;
/** Steps a sale amount floats for. */
const SALE_STEPS = 12;
/** Height of a status bubble above the feet, in world pixels. */
const BUBBLE_LIFT = 86;
/** Eating drawings over one mouthful, and how many steps each is held. */
const MOUTHFUL = [0, 0, 0, 0, 0, 1, 2, 3, 3, 3, 2, 1, 0, 0, 0, 0] as const;
const MOUTHFUL_STEPS = 2;

/**
 * Status bubbles that say what the picture cannot. Walking, standing in line, eating and leaving
 * show in the figure itself, so those bubbles appear only over the selected guest.
 */
const TELLING_INDICATORS: ReadonlySet<string> = new Set([
  "question",
  "order",
  "clock",
  "seat",
  "return",
]);

/** How far upright surfaces are squashed on screen; the camera looks down at the hall. */
const FACE_SQUASH = 0.7;

/** Floor shadows of people: over the floor markings, under everything that stands. */
const DEPTH_SHADES = DEPTH_LIGHT_POOLS + 0.7;

/** Someone in the picture this step, drawn again on every display frame. */
interface Figure {
  readonly id: string;
  readonly person: string;
  readonly facing: Facing;
  /** What they are doing; walking picks its drawing from the ground covered. */
  readonly pose: "stand" | "walk" | "carry" | "carry-walk" | "eat" | "phone" | "glance" | "wipe";
  readonly seed: number;
  /** Food on the tray in their hands, or a used tray for the cleaning crew. */
  readonly carried?: string;
  readonly bubble?: EffectKind | undefined;
}

/** A plume of steam. */
interface Plume {
  readonly id: string;
  readonly x: number;
  readonly y: number;
  readonly size: number;
  readonly seed: number;
}

/** A fan's turning blades. */
interface Spinner {
  readonly id: string;
  readonly sprite: string;
  readonly x: number;
  readonly y: number;
  /** Height of the hub on screen. */
  readonly lift: number;
  readonly depth: number;
  readonly turns: number;
}

/**
 * Keeps the rendered hall in line with the simulation.
 */
export class BakedWorldView {
  private readonly scenery: SlotMap;
  private readonly objects: SlotMap;
  private readonly moving: SlotMap;
  private readonly light: SlotMap;
  /** The ring under the selected guest, redrawn with their motion. */
  private readonly ring: Phaser.GameObjects.Graphics;
  private readonly tracks = new MotionTracks();
  private readonly crew = new CrewMotion();
  private readonly facings = new Map<string, Facing>();
  private plan: SurroundPlan | undefined;
  private plan_key = "";
  private light_key = "";
  private light_texture = "";
  private seat_shifts: ReadonlyMap<string, SeatShift> = new Map();
  private seated_objects: unknown;
  /** How far each guest has slid towards their table, at the last two steps. */
  private slides = new Map<string, { from: SeatShift; to: SeatShift }>();
  private figures: Figure[] = [];
  private plumes: Plume[] = [];
  private spinners: Spinner[] = [];
  private sales: { id: string; x: number; y: number; tick: number; amount: number }[] = [];
  private last_tick = -1;
  private is_reduced = false;
  private selected_id: string | undefined;

  /**
   * @param scene - The scene's image and graphics factories.
   * @param art - The rendered art, attached to the scene's textures.
   * @param studio - The texture studio, for the status bubbles, steam and light pools.
   * @param labels - The scene's label pool.
   */
  constructor(
    scene: WorldSceneSurface,
    private readonly art: ArtLibrary,
    private readonly studio: TextureStudio,
    private readonly labels: LabelPool,
  ) {
    this.scenery = new SlotMap(scene.add.image);
    this.objects = new SlotMap(scene.add.image);
    this.moving = new SlotMap(scene.add.image);
    this.light = new SlotMap(scene.add.image);
    this.ring = scene.add.graphics();
    this.ring.setDepth(DEPTH_LIGHT_POOLS + 0.6);
  }

  /**
   * Brings the picture in line with a render context. Call {@link animate} afterwards to draw the
   * moving parts.
   *
   * @param context - The render context.
   */
  sync(context: RenderContext): void {
    this.studio.set_pixel_ratio(STANDARD_PIXEL_RATIO);
    this.is_reduced = context.frame.isReducedMotion;
    this.selected_id = context.selectedCustomerId;
    this.figures = [];
    this.plumes = [];
    this.spinners = [];
    this.sync_scenery(context);
    if (context.state.objects !== this.seated_objects) {
      this.seated_objects = context.state.objects;
      this.seat_shifts = plan_seat_shifts(context, this.art.manifest);
    }
    this.sync_objects(context);
    const is_new_step = context.snapshot.tick !== this.last_tick;
    if (is_new_step) this.tracks.begin_step();
    this.sync_guests(context, is_new_step);
    this.sync_crew(context, is_new_step);
    if (is_new_step) this.tracks.end_step();
    this.sync_left_trays(context);
    this.sync_sales(context, is_new_step);
    this.sync_light(context);
    this.objects.sweep();
    this.last_tick = context.snapshot.tick;
  }

  /**
   * Draws the moving parts for one display frame.
   *
   * @param fraction - How far the display is between the last two simulation steps, from 0 to 1.
   */
  animate(fraction: number): void {
    const clock = this.last_tick - 1 + (this.is_reduced ? 1 : fraction);
    for (const figure of this.figures)
      this.draw_figure(figure, clock, this.is_reduced ? 1 : fraction);
    for (const spinner of this.spinners) {
      const angle = this.is_reduced ? 20 : ((clock / STEPS_PER_SECOND) * spinner.turns * 360) % 360;
      const blades = this.art.sprite(spinner.sprite);
      if (!blades) continue;
      // The blades turn about their hub, which hangs above the anchor and is not their middle.
      this.moving.draw(spinner.id, {
        key: blades.key,
        frame: blades.frame,
        x: spinner.x,
        y: spinner.y - spinner.lift,
        originX: -blades.x / blades.width,
        originY: (-spinner.lift - blades.y) / blades.height,
        scale: blades.scale,
        angle,
        depth: spinner.depth,
      });
    }
    this.draw_steam(clock);
    this.moving.sweep();
    this.draw_ring(this.is_reduced ? 1 : fraction);
  }

  /** Destroys every sprite and releases the painted effect textures. */
  destroy(): void {
    this.scenery.destroy();
    this.objects.destroy();
    this.moving.destroy();
    this.light.destroy();
    this.studio.release_canvas(this.light_texture);
    this.ring.destroy();
    this.studio.release_all();
  }

  /** Draws a library sprite with its anchor at a world point; nothing while it is loading. */
  private draw(
    slots: SlotMap,
    id: string,
    key: string,
    x: number,
    y: number,
    depth: number,
    look: { alpha?: number; is_flipped?: boolean; scale?: number } = {},
  ): ArtSprite | undefined {
    const sprite = this.art.sprite(key);
    if (!sprite) return undefined;
    const size = look.scale ?? 1;
    slots.draw(id, {
      key: sprite.key,
      frame: sprite.frame,
      x: look.is_flipped ? x - sprite.x - sprite.width : x + sprite.x * size,
      y: y + sprite.y * size,
      originX: 0,
      originY: 0,
      scale: sprite.scale * size,
      depth,
      alpha: look.alpha,
      isFlipped: look.is_flipped,
    });
    return sprite;
  }

  private sync_scenery(context: RenderContext): void {
    const { map, accessPoints } = context.snapshot;
    const key = `${map.width}x${map.height}|${accessPoints.map(({ id, position }) => `${id}@${position.x},${position.y}`).join("|")}`;
    if (key !== this.plan_key || !this.plan) {
      this.plan = plan_surround(map, accessPoints);
      this.plan_key = key;
    }
    for (const piece of this.plan.ground) {
      const cut = this.art.ground(
        piece.surface,
        piece.source_x,
        piece.source_y,
        piece.width,
        piece.height,
      );
      if (!cut) continue;
      this.scenery.draw(`ground:${piece.id}`, {
        ...cut,
        x: piece.x * TILE_SIZE,
        y: piece.y * TILE_SIZE,
        originX: 0,
        originY: 0,
        depth: DEPTH_FLOOR + piece.layer * 0.1,
      });
    }
    const light = compute_hall_light(get_light_step(context.snapshot.elapsedMs));
    // A little is left after dark, or everything would seem to float.
    const shadow = { alpha: 0.12 + 0.88 * light.sunlight };
    for (const prop of this.plan.props) {
      const shadow_key = `${prop.sprite}.shadow`;
      if (this.art.has(shadow_key))
        this.draw(
          this.scenery,
          `${prop.id}:shadow`,
          shadow_key,
          prop.x * TILE_SIZE,
          prop.y * TILE_SIZE,
          DEPTH_SHADES,
          { ...shadow, scale: prop.scale },
        );
      this.draw(
        this.scenery,
        prop.id,
        prop.sprite,
        prop.x * TILE_SIZE,
        prop.y * TILE_SIZE,
        // Kerbs and road markings are flat on the ground, the ironwork just over them.
        prop.sort_y !== undefined && prop.sort_y <= -99
          ? DEPTH_FLOOR + 0.6 + (prop.sort_y + 99) * 0.1
          : depth_for(DEPTH_WORLD, (prop.sort_y ?? prop.y) * TILE_SIZE),
        { scale: prop.scale },
      );
    }
    if (light.lamplight > 0)
      for (const lamp of this.plan.lamps) this.draw_lamp_head(lamp.x, lamp.head_y, light.lamplight);
    for (const { x, y } of context.snapshot.routeGuidePoints) {
      this.draw(
        this.scenery,
        `route:${x},${y}`,
        "prop/route",
        (x + 0.5) * TILE_SIZE,
        (y + 0.5) * TILE_SIZE,
        DEPTH_FLOOR + 0.6,
      );
    }
    this.scenery.sweep();
  }

  /** Lights a street lamp's head, brighter than the evening light around it. */
  private draw_lamp_head(x: number, y: number, strength: number): void {
    const glow = this.studio.ensure({
      kind: "effect",
      effect: "light-pool",
      frame: { isHighContrast: false, isLowDetail: false },
    });
    for (const [name, size, alpha] of [
      ["halo", 62, 0.55],
      ["head", 20, 1],
    ] as const)
      this.scenery.draw(`lamp:${x}:${name}`, {
        key: glow.key,
        x: x * TILE_SIZE,
        y: y * TILE_SIZE,
        scale: (size / EFFECT_SIZE) * glow.scale,
        depth: DEPTH_LIT,
        alpha: alpha * strength,
        tint: LAMP_TINT,
        blend: "ADD",
      });
  }

  private sync_objects(context: RenderContext): void {
    const { snapshot, catalog, visuals } = context;
    const lamps = lamp_strength(snapshot.elapsedMs);
    for (const object of snapshot.objects) {
      const visual = visuals[object.definitionId];
      const bounds = boundsForObject(object, catalog);
      if (!visual || !bounds) continue;
      if (visual.category === "stall") {
        this.sync_stall(context, object, bounds, lamps);
        continue;
      }
      const name = bare_name(object.definitionId);
      const facts = this.art.manifest.placeables[name];
      if (!facts) continue;
      const key = placeable_key(this.art.manifest, object.definitionId, object.rotation);
      const shift = this.seat_shifts.get(object.id) ?? NO_SHIFT;
      const x = bounds.centreX + shift.x;
      const y = bounds.centreY + shift.y;
      const step = Math.floor((snapshot.tick / STEPS_PER_SECOND) * MOTION_FRAMES_PER_SECOND);
      const suffix = facts.frames ? `.${this.is_reduced ? 0 : step % facts.frames}` : "";
      if (facts.band === "over") {
        this.draw(
          this.objects,
          `${object.id}:shadow`,
          `${key}.shadow${suffix}`,
          x,
          y,
          DEPTH_LIGHT_POOLS - 0.5,
        );
        const depth = depth_for(DEPTH_OVERHEAD, bounds.maxY);
        this.draw(this.objects, object.id, `${key}${suffix}`, x, y, depth);
        if (facts.hub) {
          this.spinners.push({
            id: `${object.id}:blades`,
            sprite: `placeable/${name}.blades`,
            x,
            y,
            lift: facts.hub,
            depth: depth - LAYER_STEP,
            turns: name.startsWith("giant") ? GIANT_FAN_TURNS_PER_SECOND : FAN_TURNS_PER_SECOND,
          });
        }
      } else {
        const recipe = visualRecipeForPlaceable(
          object.definitionId,
          visual.category,
          PLACEABLE_BY_ID.get(object.definitionId)?.tags,
        );
        // A chair turned away from the camera has its back in front of whoever sits on it.
        const is_back_near =
          visual.category === "seat" && object.rotation === 180 && has_backrest(recipe);
        const sort =
          facts.band === "north" ? bounds.minY + 2 : bounds.maxY + (is_back_near ? 0.75 : 0);
        const depth = depth_for(DEPTH_WORLD, sort);
        this.draw(this.objects, object.id, `${key}${suffix}`, x, y, depth);
        if (facts.clock && object.rotation === 0) {
          this.draw_hands(
            object.id,
            x,
            y - facts.clock[0],
            facts.clock[1],
            depth,
            snapshot.elapsedMs,
          );
        }
      }
      if (facts.light)
        this.draw_pool(
          object.id,
          x,
          y + 4,
          facts.light,
          0.5 *
            lamps *
            lamp_pulse(snapshot.tick, stableVisualHash(object.id) % 97, this.is_reduced),
        );
    }
  }

  /** Turns a clock's hands to the time of day in the hall. */
  private draw_hands(
    id: string,
    x: number,
    y: number,
    radius: number,
    depth: number,
    elapsed_ms: number,
  ): void {
    const hand = this.art.sprite("prop/hand");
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
      this.objects.draw(`${id}:${name}`, {
        key: hand.key,
        frame: hand.frame,
        x,
        y,
        originX: -hand.x / hand.width,
        originY: 0.5,
        scale: ((radius * length * Math.hypot(dx, dy)) / (hand.width + hand.x)) * hand.scale,
        angle: (Math.atan2(dy, dx) * 180) / Math.PI,
        depth: depth + LAYER_STEP,
      });
    }
  }

  /** Lays a pool of lamplight on the floor. */
  private draw_pool(id: string, x: number, y: number, radius: number, alpha: number): void {
    const pool = this.studio.ensure({
      kind: "effect",
      effect: "light-pool",
      frame: { isHighContrast: false, isLowDetail: false },
    });
    this.objects.draw(`${id}:pool`, {
      key: pool.key,
      x,
      y,
      scale: (radius / EFFECT_SIZE) * 2 * pool.scale,
      depth: DEPTH_LIGHT_POOLS,
      alpha,
      tint: LAMP_TINT,
      blend: "ADD",
    });
  }

  private sync_stall(
    context: RenderContext,
    object: PlacedObject,
    bounds: ObjectVisualBounds,
    lamps: number,
  ): void {
    const { snapshot, stallMenus, activeDishVariants, catalog } = context;
    const { centreX: x, centreY: y } = bounds;
    const base = depth_for(DEPTH_WORLD, bounds.maxY);
    const name = bare_name(object.definitionId);
    const kitchen = this.art.manifest.stalls[name]?.[object.rotation / 90];
    const stall = STALL_BY_ID.get(object.definitionId);
    const badge_y = bounds.minY - 20;
    if (!object.open || !kitchen || !stall) {
      this.draw(
        this.objects,
        object.id,
        stall_key(object.definitionId, object.rotation, ".shut"),
        x,
        y,
        base - LAYER_STEP * 4,
      );
    } else {
      this.draw(
        this.objects,
        object.id,
        stall_key(object.definitionId, object.rotation),
        x,
        y,
        base - LAYER_STEP * 4,
      );
      this.draw(
        this.objects,
        `${object.id}:front`,
        stall_key(object.definitionId, object.rotation, ".front"),
        x,
        y,
        base - LAYER_STEP * 2,
      );
      // At dusk the lightbox stays bright while the tint darkens everything around it.
      this.draw(
        this.objects,
        `${object.id}:glow`,
        stall_key(object.definitionId, object.rotation, ".glow"),
        x,
        y,
        DEPTH_LIT,
        {
          alpha: Math.min(1, Math.max(0, (lamps - 0.35) / 0.4)),
        },
      );
      const service = stallServiceVisualState(snapshot, object.id);
      const seed = stableVisualHash(object.id) % 60;
      const step = snapshot.tick + seed;
      const pose =
        service.activity === "prepare"
          ? `prepare${this.is_reduced ? 0 : Math.floor(step / 2) % 4}`
          : service.activity === "order"
            ? `order${this.is_reduced ? 0 : Math.floor(step / 7) % 2}`
            : `idle${!this.is_reduced && step % 80 > 56 ? 1 : 0}`;
      const facing = (["south", "west", "north", "east"] as const)[object.rotation / 90] ?? "south";
      const [vendor_x, vendor_y] = kitchen.vendor;
      this.draw_person(
        this.objects,
        `${object.id}:vendor`,
        name,
        facing,
        pose,
        x + vendor_x,
        y + vendor_y,
        base - LAYER_STEP * 3,
        base - LAYER_STEP * 3.5,
      );
      const dish_ids = displayDishIdsForStall(
        stall,
        [service.preparingDishId, ...(stallMenus[object.definitionId] ?? [])].filter(
          (dish_id): dish_id is string => typeof dish_id === "string",
        ),
        kitchen.slots.length,
      );
      dish_ids.forEach((dish_id, index) => {
        const slot = kitchen.slots[index];
        if (!slot) return;
        const variant =
          dish_id === service.preparingDishId
            ? service.preparingVariantId
            : activeDishVariants[dish_id];
        const key = dish_key(dish_id, variant, 0, (candidate) => this.art.has(candidate));
        this.draw(
          this.objects,
          `${object.id}:dish:${index}`,
          key,
          x + slot[0],
          y + slot[1],
          base - LAYER_STEP,
        );
      });
      if (service.activity === "prepare") {
        this.plumes.push({
          id: `${object.id}:steam`,
          x: x + vendor_x,
          y: y + vendor_y - 44,
          size: 1,
          seed,
        });
      }
    }
    if (context.state.neighbourhood?.writerPickStallIds.includes(object.definitionId)) {
      const plaque = this.studio.ensure({
        kind: "effect",
        effect: "writer-plaque",
        frame: { isHighContrast: false, isLowDetail: false },
      });
      this.objects.draw(`${object.id}:plaque`, {
        key: plaque.key,
        x: bounds.maxX - 20,
        y: badge_y,
        scale: 0.6 * plaque.scale,
        depth: DEPTH_LIT,
      });
    }
    const queue = snapshot.queues[object.id] ?? [];
    if (queue.length > 0) {
      const capacity = catalog.placeables[object.definitionId]?.stall?.queueCapacity ?? 7;
      // A tag on the floor by the counter's corner, clear of the line and of the menu board.
      const [label_x, label_y] = {
        0: [bounds.minX + 28, bounds.maxY + 10],
        90: [bounds.minX - 28, bounds.maxY - 12],
        180: [bounds.maxX - 28, bounds.minY - 10],
        270: [bounds.maxX + 28, bounds.maxY - 12],
      }[object.rotation];
      this.labels.place(
        label_x ?? bounds.centreX,
        label_y ?? bounds.maxY,
        queue.length >= capacity ? `${queue.length} in line · full` : `${queue.length} in line`,
        queue.length >= capacity ? RENDERED_LABEL_WARNING : RENDERED_LABEL_INK,
      );
    }
  }

  private sync_guests(context: RenderContext, is_new_step: boolean): void {
    const { snapshot, state, catalog } = context;
    const present = new Set<string>();
    const seat_of = new Map(
      Object.entries(snapshot.seatReservations).map(([key, customer_id]) => [
        customer_id,
        key.slice(0, key.lastIndexOf(":")),
      ]),
    );
    for (const customer of snapshot.customers) {
      present.add(customer.id);
      const seed = stableVisualHash(customer.id);
      const { pose, carriesFood, indicator } = animationPoseForCustomer(
        customer.status,
        snapshot.tick,
        seed,
        this.is_reduced,
      );
      const position = renderedCustomerPosition(customer, this.is_reduced);
      if (is_new_step) this.tracks.update(customer.id, position, (seed % 97) / 97);
      const x = (position.x + 0.5) * TILE_SIZE;
      const y = (position.y + 0.5) * TILE_SIZE;
      const next = customer.path[customer.pathIndex];
      const is_eating = pose === "eat";
      if (is_new_step) {
        const seat = is_eating ? seat_of.get(customer.id) : undefined;
        this.slide_figure(customer.id, (seat && this.seat_shifts.get(seat)) || NO_SHIFT);
      }
      const before = this.facings.get(customer.id) ?? "south";
      let facing = before;
      if (next) {
        facing = facing_for_direction(
          Math.sign(next.x - customer.position.x),
          Math.sign(next.y - customer.position.y),
          before,
        );
      } else if (is_eating) {
        const meal = this.meal_anchor(context, x, y);
        const dx = meal.faceX - x;
        const dy = meal.faceY - y;
        const is_across = Math.abs(dx) > Math.abs(dy);
        facing = facing_for_direction(
          is_across ? Math.sign(dx) : 0,
          is_across ? 0 : Math.sign(dy),
          "south",
        );
        const dish = customer.orderedDishId ? catalog.dishes[customer.orderedDishId] : undefined;
        const share = dish
          ? mealConsumptionFraction(
              customer.stateElapsedMs,
              dish.eatingMs,
              getUtilityInfluence(state.objects, catalog, customer.position).eatingSpeed,
            )
          : 0;
        const eaten = share >= 0.66 ? 2 : share >= 0.33 ? 1 : 0;
        const depth = depth_for(DEPTH_WORLD, meal.sortY);
        this.draw(this.objects, `${customer.id}:tray`, "prop/tray", meal.x, meal.y, depth);
        if (customer.orderedDishId) {
          this.draw(
            this.objects,
            `${customer.id}:dish`,
            dish_key(customer.orderedDishId, customer.orderedNutritionVariantId, eaten, (key) =>
              this.art.has(key),
            ),
            meal.x,
            meal.y - 1,
            depth + LAYER_STEP,
          );
          const has_steam =
            (DISH_BY_ID.get(customer.orderedDishId)?.steamEffect ?? "none") !== "none";
          if (has_steam && eaten === 0) {
            this.plumes.push({
              id: `${customer.id}:steam`,
              x: meal.x,
              y: meal.y - 4,
              size: 0.5,
              seed: seed % 60,
            });
          }
        }
      }
      this.facings.set(customer.id, facing);
      const is_walking = pose === "walk" || pose === "leave";
      const is_carrying = carriesFood || (customer.hasTray && !is_eating);
      // People waiting do not stand like statues: some read their phone, some look about.
      const mood = (Math.floor((snapshot.tick + (seed % 400)) / 90) + seed) % 5;
      const resting = mood < 2 ? "phone" : mood === 2 ? "glance" : "stand";
      const carried = !is_carrying
        ? undefined
        : carriesFood && customer.orderedDishId
          ? dish_key(customer.orderedDishId, customer.orderedNutritionVariantId, 0, (key) =>
              this.art.has(key),
            )
          : "prop/used";
      this.figures.push({
        id: customer.id,
        person: guest_name(this.art.manifest, customer.id),
        facing,
        pose: is_eating
          ? "eat"
          : is_walking
            ? is_carrying
              ? "carry-walk"
              : "walk"
            : is_carrying
              ? "carry"
              : resting,
        seed,
        carried,
        bubble:
          TELLING_INDICATORS.has(indicator) || customer.id === context.selectedCustomerId
            ? (`indicator-${indicator}` as EffectKind)
            : undefined,
      });
    }
    for (const id of [...this.facings.keys()]) if (!present.has(id)) this.facings.delete(id);
    for (const id of [...this.slides.keys()])
      if (!present.has(id) && !id.startsWith("crew:")) this.slides.delete(id);
  }

  /** Moves someone one step towards where they are drawn off the grid, or back onto it. */
  private slide_figure(id: string, goal: SeatShift): void {
    const from = this.slides.get(id)?.to ?? NO_SHIFT;
    const dx = goal.x - from.x;
    const dy = goal.y - from.y;
    const distance = Math.hypot(dx, dy);
    if (distance === 0) {
      if (goal === NO_SHIFT || (goal.x === 0 && goal.y === 0)) this.slides.delete(id);
      else this.slides.set(id, { from: goal, to: goal });
      return;
    }
    const share = Math.min(1, SLIDE_STEP / distance);
    this.slides.set(id, { from, to: { x: from.x + dx * share, y: from.y + dy * share } });
  }

  private sync_crew(context: RenderContext, is_new_step: boolean): void {
    const { crew } = this.art.manifest;
    for (const member of this.crew.update(context.state)) {
      const id = `crew:${member.index}`;
      if (is_new_step) this.tracks.update(id, { x: member.x, y: member.y }, member.index * 0.31);
      let { facing } = member;
      let goal = NO_SHIFT;
      if (member.activity === "wipe") {
        const x = (member.x + 0.5) * TILE_SIZE;
        const y = (member.y + 0.5) * TILE_SIZE;
        const table = this.meal_anchor(context, x, y);
        const dx = table.faceX - x;
        const dy = table.faceY - y;
        const is_across = Math.abs(dx) > Math.abs(dy);
        facing = facing_for_direction(
          is_across ? Math.sign(dx) : 0,
          is_across ? 0 : Math.sign(dy),
          facing,
        );
        if (table.top) goal = compute_wiping_shift(table.top, x, y, is_across);
      }
      if (is_new_step) this.slide_figure(id, goal);
      this.figures.push({
        id,
        person: crew[member.index % crew.length] ?? "crew-0",
        facing,
        pose: member.activity === "idle" ? "stand" : member.activity,
        seed: member.index * 7,
        carried: member.activity === "carry-walk" ? "prop/used" : undefined,
      });
    }
  }

  /** Finds a diner's place on the rendered table nearest their seat. */
  private meal_anchor(context: RenderContext, x: number, y: number) {
    return nearest_table_meal_anchor(context, x, y, (object, bounds) =>
      rendered_table_top(this.art.manifest, object, bounds),
    );
  }

  private sync_left_trays(context: RenderContext): void {
    const keys = Object.keys(context.snapshot.unclearedTrays);
    if (keys.length === 0) return;
    const seats = new Map(
      getSeatLocations(context.state.objects, context.catalog).map((seat) => [seat.key, seat]),
    );
    for (const key of keys) {
      const seat = seats.get(key);
      if (!seat) continue;
      const at = this.meal_anchor(
        context,
        (seat.point.x + 0.5) * TILE_SIZE,
        (seat.point.y + 0.5) * TILE_SIZE,
      );
      this.draw(
        this.objects,
        `left:${key}`,
        "prop/used",
        at.x,
        at.y,
        depth_for(DEPTH_WORLD, at.sortY),
      );
    }
  }

  private sync_sales(context: RenderContext, is_new_step: boolean): void {
    const { snapshot } = context;
    const { tick } = snapshot;
    if (is_new_step) {
      if (tick < this.last_tick) this.sales = [];
      for (const event of snapshot.events) {
        if (event.type !== "sale-completed" || !event.entityId || !event.amount) continue;
        const customer = snapshot.customers.find(({ id }) => id === event.entityId);
        if (!customer) continue;
        this.sales.push({
          id: `${event.entityId}:${event.tick}`,
          x: (customer.position.x + 0.5) * TILE_SIZE,
          y: (customer.position.y + 0.5) * TILE_SIZE,
          tick: event.tick,
          amount: event.amount,
        });
      }
      this.sales = this.sales.filter((sale) => tick - sale.tick <= SALE_STEPS).slice(-16);
    }
    for (const sale of this.sales) {
      const age = Math.max(0, tick - sale.tick) / SALE_STEPS;
      this.labels.place(
        sale.x,
        sale.y - BUBBLE_LIFT - (this.is_reduced ? 8 : age * 18),
        `+$${sale.amount}`,
        "#b9f0c4",
      );
    }
  }

  /** Repaints the light over the scene when the clock, the map or a lamp has changed. */
  private sync_light(context: RenderContext): void {
    const { map, elapsedMs, objects } = context.snapshot;
    const lamps: Lamp[] = [...(this.plan?.lamps ?? [])];
    for (const object of objects) {
      const reach = this.art.manifest.placeables[bare_name(object.definitionId)]?.light;
      const bounds = reach && boundsForObject(object, context.catalog);
      if (!reach || !bounds) continue;
      lamps.push({
        x: bounds.centreX / TILE_SIZE,
        y: bounds.centreY / TILE_SIZE,
        radius: (reach / TILE_SIZE) * 1.5,
      });
    }
    const step = get_light_step(elapsedMs);
    const key = `${step}:${map.width}x${map.height}:${lamps.map(({ x, y, radius }) => `${x},${y},${radius}`).join("|")}`;
    const before = this.light_texture;
    if (key !== this.light_key) {
      this.light_key = key;
      const { width, height } = get_light_size(map);
      // A hall that grows gets a new texture, so the sprite never shows one that is gone.
      this.light_texture = `${LIGHT_KEY}:${width}x${height}`;
      this.studio.paint_canvas(this.light_texture, width, height, (pixels) =>
        paint_light(pixels, map, compute_hall_light(step), lamps),
      );
    }
    this.light.draw("light", {
      key: this.light_texture,
      x: -SURROUND_TILES * TILE_SIZE,
      y: -SURROUND_TILES * TILE_SIZE,
      originX: 0,
      originY: 0,
      scale: TILE_SIZE / LIGHT_SAMPLES,
      depth: DEPTH_TINT,
      blend: "MULTIPLY",
    });
    if (before && before !== this.light_texture) this.studio.release_canvas(before);
  }

  /**
   * Draws a person over their floor shadow; a west view that was not rendered is the east one
   * mirrored. The shadow is a sprite of its own, so it always falls the same way and never
   * darkens whoever stands beside them.
   */
  private draw_person(
    slots: SlotMap,
    id: string,
    person: string,
    facing: Facing,
    pose: string,
    x: number,
    y: number,
    depth: number,
    shade_depth = DEPTH_SHADES,
  ): void {
    const key = person_key(person, facing, pose);
    this.draw(slots, `${id}:shade`, person_key("shade", facing, pose), x, y, shade_depth);
    if (facing === "west" && !this.art.has(key)) {
      this.draw(slots, id, person_key(person, "east", pose), x, y, depth, { is_flipped: true });
      return;
    }
    this.draw(slots, id, key, x, y, depth);
  }

  private draw_figure(figure: Figure, clock: number, fraction: number): void {
    const at = this.tracks.sample(figure.id, fraction);
    if (!at) return;
    const { from, to } = this.slides.get(figure.id) ?? { from: NO_SHIFT, to: NO_SHIFT };
    const x = (at.x + 0.5) * TILE_SIZE + from.x + (to.x - from.x) * fraction;
    const row_y = (at.y + 0.5) * TILE_SIZE;
    const y = row_y + from.y + (to.y - from.y) * fraction;
    // Whoever has pulled up to a table still sorts with their own seat.
    const depth = depth_for(DEPTH_WORLD, row_y + TILE_SIZE / 2 + 0.5);
    let { pose } = figure as { pose: string };
    if (figure.pose === "walk" || figure.pose === "carry-walk") {
      pose = this.is_reduced
        ? figure.carried
          ? "carry"
          : "stand"
        : `${figure.pose}${walk_frame(at.covered, this.art.manifest.trays[figure.person]?.[2])}`;
    } else if (figure.pose === "wipe") {
      pose = `wipe${this.is_reduced ? 0 : Math.floor(clock / 2.5) % 4}`;
    } else if (figure.pose === "eat") {
      const beat = Math.floor((clock + (figure.seed % 61)) / MOUTHFUL_STEPS) % MOUTHFUL.length;
      pose = this.is_reduced ? "sit" : `eat${MOUTHFUL[beat] ?? 0}`;
    }
    this.draw_person(this.moving, figure.id, figure.person, figure.facing, pose, x, y, depth);
    if (figure.carried) {
      const [forward, lift] = this.art.manifest.trays[figure.person] ?? [20, 48];
      const [dx, dy] = {
        south: [0, forward],
        north: [0, -forward],
        east: [forward, 0],
        west: [-forward, 0],
      }[figure.facing];
      this.draw(
        this.moving,
        `${figure.id}:carried`,
        figure.carried,
        x + (dx ?? 0),
        y + (dy ?? 0) - lift,
        depth + (figure.facing === "north" ? -LAYER_STEP : LAYER_STEP),
      );
    }
    if (figure.bubble) {
      const bubble = this.studio.ensure({
        kind: "effect",
        effect: figure.bubble,
        frame: { isHighContrast: false, isLowDetail: false },
      });
      this.moving.draw(`${figure.id}:bubble`, {
        key: bubble.key,
        x: x + 13,
        y: y - (figure.pose === "eat" ? BUBBLE_LIFT - 14 : BUBBLE_LIFT),
        scale: 0.4 * bubble.scale,
        depth: DEPTH_INDICATORS,
      });
    }
  }

  private draw_ring(fraction: number): void {
    this.ring.clear();
    const at = this.selected_id ? this.tracks.sample(this.selected_id, fraction) : undefined;
    if (!at) return;
    const x = (at.x + 0.5) * TILE_SIZE;
    const y = (at.y + 0.5) * TILE_SIZE;
    this.ring.fillStyle(0x2d78d4, 0.22);
    this.ring.fillCircle(x, y, 20);
    this.ring.lineStyle(3, 0x2d78d4, 1);
    this.ring.strokeCircle(x, y, 20);
    this.ring.lineStyle(1.5, 0xfff7e5, 0.9);
    this.ring.strokeCircle(x, y, 17.5);
  }

  private draw_steam(clock: number): void {
    if (this.plumes.length === 0) return;
    const steam = this.studio.ensure({
      kind: "effect",
      effect: "steam",
      frame: { isHighContrast: false, isLowDetail: false },
    });
    for (const plume of this.plumes) {
      for (let puff = 0; puff < STEAM_PUFFS; puff += 1) {
        const turn = (clock + plume.seed) / STEAM_STEPS + puff / STEAM_PUFFS;
        const age = this.is_reduced ? (puff + 0.5) / STEAM_PUFFS : turn - Math.floor(turn);
        // Each puff keeps its own drift for its whole life, so it never jumps sideways.
        const drift = Math.sin(Math.floor(turn) * 2.4 + puff * 1.7) * 7 * age;
        this.moving.draw(`${plume.id}:${puff}`, {
          key: steam.key,
          x: plume.x + drift * plume.size,
          y: plume.y - age * 34 * plume.size,
          scale: (0.35 + age * 0.75) * plume.size * steam.scale,
          alpha: Math.sin(Math.PI * Math.min(1, age * 1.1)) * 0.4,
          depth: DEPTH_EFFECTS,
        });
      }
    }
  }
}
