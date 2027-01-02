/**
 * The guests and the cleaning crew of the rendered hall, with the trays and plates they carry,
 * their status bubbles and the ring under the selected guest. Once per simulation step the view
 * decides what everyone is doing; on every display frame it draws them between their last two
 * positions.
 */
import type Phaser from "phaser";

import { DISH_BY_ID } from "@/src/content";
import { getUtilityInfluence, mealConsumptionFraction, type Customer } from "@/src/game/core";

import { facing_for_direction, type EffectKind, type Facing } from "../../art/specs";
import { animationPoseForCustomer } from "../../visuals/customer";
import { stableVisualHash } from "../../visuals/palette";
import { TILE_SIZE } from "../../world";
import type { RenderContext } from "../context";
import { CrewMotion } from "../crew";
import {
  DEPTH_INDICATORS,
  DEPTH_LIGHT_POOLS,
  DEPTH_WORLD,
  depth_for,
  renderedCustomerPosition,
} from "../geometry";
import { LAYER_STEP } from "./draw";
import { dish_key, guest_name, person_group } from "./keys";
import { MotionTracks, walk_frame, type FloorPoint } from "./motion";
import { compute_wiping_shift, NO_SHIFT, type SeatShift } from "./seating";
import type { Stage } from "./stage";

/** The furthest a diner slides towards their table in one simulation step, in world pixels. */
const SLIDE_STEP = 5;
/** Height of a status bubble above the feet, in world pixels. */
export const BUBBLE_LIFT = 86;
/** How much lower the bubble of someone sitting down hangs. */
const SITTING_DROP = 14;
/** Eating drawings over one mouthful, from resting to the spoon at the mouth and back. */
const MOUTHFUL = [0, 0, 0, 0, 0, 1, 2, 3, 3, 3, 2, 1, 0, 0, 0, 0] as const;
/** Simulation steps each drawing of a mouthful is held for. */
const MOUTHFUL_STEPS = 2;
/** Simulation steps each drawing of a cleaner's wiping stroke is held for. */
const WIPE_STEPS = 2.5;
/** Simulation steps a waiting guest keeps doing the same thing. */
const MOOD_STEPS = 90;
/** Reach and height of a tray in the hands of someone the art has no measure for. */
const DEFAULT_TRAY = [20, 48] as const;
/** How many guests ahead of the door the pages are fetched, so nobody arrives unseen. */
const EXPECTED_GUESTS = 3;
/** The colours of the ring under the selected guest. */
const RING = { blue: 0x2d78d4, cream: 0xfff7e5 } as const;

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

/** What someone is doing; the drawing of it is picked anew on every display frame. */
type Activity = "stand" | "walk" | "carry" | "carry-walk" | "eat" | "phone" | "glance" | "wipe";

/** Someone in the picture this step. */
interface Figure {
  readonly id: string;
  readonly person: string;
  readonly facing: Facing;
  readonly activity: Activity;
  /** A number of their own, so people eating side by side do not move together. */
  readonly seed: number;
  /** Sprite of the food or the used tray in their hands. */
  readonly carried?: string | undefined;
  readonly bubble?: EffectKind | undefined;
}

/** Where someone is drawn, in world pixels. */
interface Place {
  readonly x: number;
  readonly y: number;
  /** World y of their own tile, which they sort by even when pulled up to a table. */
  readonly row_y: number;
  /** Ground walked so far, in tiles. */
  readonly covered: number;
}

/**
 * Draws everyone who moves through the hall.
 */
export class PeopleView {
  private readonly ring: Phaser.GameObjects.Graphics;
  private readonly tracks = new MotionTracks();
  private readonly crew = new CrewMotion();
  private readonly facings = new Map<string, Facing>();
  /** How far each person has slid towards their table, at the last two updates. */
  private readonly slides = new Map<string, { from: SeatShift; to: SeatShift }>();
  private figures: Figure[] = [];
  private selected_id: string | undefined;

  /**
   * @param stage - The view's shared state.
   * @param create_graphics - The scene's graphics factory, for the selection ring.
   */
  constructor(
    private readonly stage: Stage,
    create_graphics: () => Phaser.GameObjects.Graphics,
  ) {
    this.ring = create_graphics();
    this.ring.setDepth(DEPTH_LIGHT_POOLS + 0.6);
  }

  /**
   * Decides who is in the picture and what they are doing.
   *
   * @param context - The render context.
   * @param steps - Simulation steps since the last sync; 0 when the simulation has not moved on.
   */
  sync(context: RenderContext, steps: number): void {
    this.selected_id = context.selectedCustomerId;
    this.figures = [];
    if (steps > 0) this.tracks.begin_update(steps);
    const seat_ids = new Map(
      Object.entries(context.snapshot.seatReservations).map(([key, customer_id]) => [
        customer_id,
        key.slice(0, key.lastIndexOf(":")),
      ]),
    );
    for (const customer of context.snapshot.customers) {
      this.sync_guest(context, customer, seat_ids.get(customer.id), steps);
    }
    this.sync_crew(context, steps);
    if (steps > 0) this.tracks.end_update();
    this.forget_departed();
    this.expect_guests(context);
  }

  /**
   * Draws everyone for one display frame.
   *
   * @param clock - The moment to draw, in simulation steps.
   * @param fraction - How far that is between the last two syncs that moved on, from 0 to 1.
   */
  animate(clock: number, fraction: number): void {
    for (const figure of this.figures) this.draw_figure(figure, clock, fraction);
    this.draw_ring(fraction);
  }

  /** Destroys the ring; everything else lives in the stage's slots. */
  destroy(): void {
    this.ring.destroy();
  }

  private sync_guest(
    context: RenderContext,
    customer: Customer,
    seat_id: string | undefined,
    steps: number,
  ): void {
    const { id } = customer;
    const { art } = this.stage.brush;
    const { tick } = context.snapshot;
    const seed = stableVisualHash(id);
    const is_reduced = this.stage.is_reduced;
    const look = animationPoseForCustomer(customer.status, tick, seed, is_reduced);
    const is_eating = look.pose === "eat";
    const position = renderedCustomerPosition(customer, is_reduced);
    const goal = is_eating && seat_id ? this.stage.get_seat_shift(seat_id) : NO_SHIFT;
    this.move(id, position, (seed % 97) / 97, goal, steps);

    let facing = this.facings.get(id) ?? "south";
    const next = customer.path[customer.pathIndex];
    if (next) {
      const dx = Math.sign(next.x - customer.position.x);
      const dy = Math.sign(next.y - customer.position.y);
      facing = facing_for_direction(dx, dy, facing);
    } else if (is_eating) {
      facing = this.serve_meal(context, customer, position, seed);
    }
    this.facings.set(id, facing);

    const is_carrying = look.carriesFood || (customer.hasTray && !is_eating);
    const is_walking = look.pose === "walk" || look.pose === "leave";
    const has_bubble = TELLING_INDICATORS.has(look.indicator) || id === this.selected_id;
    this.figures.push({
      id,
      person: guest_name(art.manifest, id),
      facing,
      activity: get_guest_activity({ is_eating, is_walking, is_carrying }, tick, seed),
      seed,
      carried: is_carrying
        ? look.carriesFood
          ? this.get_dish(customer, 0)
          : "prop/used"
        : undefined,
      bubble: has_bubble ? (`indicator-${look.indicator}` as EffectKind) : undefined,
    });
  }

  /**
   * Puts a diner's tray and dish on the table in front of them.
   *
   * @returns The way they face to eat.
   */
  private serve_meal(
    context: RenderContext,
    customer: Customer,
    position: FloorPoint,
    seed: number,
  ): Facing {
    const { brush, objects, plumes } = this.stage;
    const x = (position.x + 0.5) * TILE_SIZE;
    const y = (position.y + 0.5) * TILE_SIZE;
    const meal = this.stage.find_meal(context, x, y);
    const eaten = get_eaten_stage(context, customer);
    const depth = depth_for(DEPTH_WORLD, meal.sortY);
    brush.draw(objects, `${customer.id}:tray`, "prop/tray", meal.x, meal.y, depth);
    if (customer.orderedDishId) {
      const dish = this.get_dish(customer, eaten);
      brush.draw(objects, `${customer.id}:dish`, dish, meal.x, meal.y - 1, depth + LAYER_STEP);
      const steam = DISH_BY_ID.get(customer.orderedDishId)?.steamEffect ?? "none";
      if (steam !== "none" && eaten === 0) {
        const id = `${customer.id}:steam`;
        plumes.push({ id, x: meal.x, y: meal.y - 4, size: 0.5, seed: seed % 60 });
      }
    }
    return face_towards(meal.faceX - x, meal.faceY - y, "south");
  }

  /** Names the sprite of a guest's order; the used tray when they have none. */
  private get_dish(customer: Customer, eaten: 0 | 1 | 2): string {
    const { orderedDishId, orderedNutritionVariantId } = customer;
    if (!orderedDishId) return "prop/used";
    const { art } = this.stage.brush;
    return dish_key(orderedDishId, orderedNutritionVariantId, eaten, (key) => art.has(key));
  }

  private sync_crew(context: RenderContext, steps: number): void {
    const { crew } = this.stage.brush.art.manifest;
    for (const member of this.crew.update(context.state)) {
      const id = `crew:${member.index}`;
      let { facing } = member;
      let goal = NO_SHIFT;
      if (member.activity === "wipe") {
        const x = (member.x + 0.5) * TILE_SIZE;
        const y = (member.y + 0.5) * TILE_SIZE;
        const { top, faceX, faceY } = this.stage.find_meal(context, x, y);
        facing = face_towards(faceX - x, faceY - y, facing);
        const is_beside = Math.abs(faceX - x) > Math.abs(faceY - y);
        if (top) goal = compute_wiping_shift(top, x, y, is_beside);
      }
      this.move(id, member, member.index * 0.31, goal, steps);
      this.figures.push({
        id,
        person: crew[member.index % crew.length] ?? "crew-0",
        facing,
        activity: member.activity === "idle" ? "stand" : member.activity,
        seed: member.index * 7,
        carried: member.activity === "carry-walk" ? "prop/used" : undefined,
      });
    }
  }

  /**
   * Records where someone is now. Someone who appears between two steps, such as a cleaner
   * hired while the game is paused, is put in their place at once.
   */
  private move(
    id: string,
    { x, y }: FloorPoint,
    phase: number,
    goal: SeatShift,
    steps: number,
  ): void {
    if (steps === 0 && this.tracks.has(id)) return;
    this.tracks.update(id, { x, y }, phase);
    const from = this.slides.get(id)?.to ?? NO_SHIFT;
    const dx = goal.x - from.x;
    const dy = goal.y - from.y;
    const reach = SLIDE_STEP * Math.max(1, steps);
    const share = Math.min(1, reach / Math.max(reach, Math.hypot(dx, dy)));
    this.slides.set(id, { from, to: { x: from.x + dx * share, y: from.y + dy * share } });
  }

  /** Drops what is remembered about people who have left. */
  private forget_departed(): void {
    const present = new Set(this.figures.map(({ id }) => id));
    for (const remembered of [this.facings, this.slides]) {
      for (const id of remembered.keys()) if (!present.has(id)) remembered.delete(id);
    }
  }

  /** Fetches the pages of the guests who will arrive next. */
  private expect_guests(context: RenderContext): void {
    const { art } = this.stage.brush;
    const next = context.state.nextCustomerSequence;
    for (let ahead = 0; ahead < EXPECTED_GUESTS; ahead += 1) {
      art.prepare([person_group(guest_name(art.manifest, `customer-${next + ahead}`))]);
    }
  }

  /** Finds where to draw someone in this display frame, pulled up to their table and all. */
  private locate(id: string, fraction: number): Place | undefined {
    const at = this.tracks.sample(id, fraction);
    if (!at) return undefined;
    const { from, to } = this.slides.get(id) ?? { from: NO_SHIFT, to: NO_SHIFT };
    const row_y = (at.y + 0.5) * TILE_SIZE;
    return {
      x: (at.x + 0.5) * TILE_SIZE + from.x + (to.x - from.x) * fraction,
      y: row_y + from.y + (to.y - from.y) * fraction,
      row_y,
      covered: at.covered,
    };
  }

  private draw_figure(figure: Figure, clock: number, fraction: number): void {
    const place = this.locate(figure.id, fraction);
    if (!place) return;
    const { brush, moving } = this.stage;
    const { id, person, facing } = figure;
    const { x, y } = place;
    const depth = depth_for(DEPTH_WORLD, place.row_y + TILE_SIZE / 2 + 0.5);
    const pose = this.get_pose(figure, clock, place.covered);
    brush.draw_person(moving, id, person, facing, pose, x, y, depth);
    if (figure.carried) {
      const [reach, lift] = brush.art.manifest.trays[person] ?? DEFAULT_TRAY;
      const dx = facing === "east" ? reach : facing === "west" ? -reach : 0;
      const dy = facing === "south" ? reach : facing === "north" ? -reach : 0;
      // Someone walking away from the camera hides what they carry.
      const tray_depth = depth + (facing === "north" ? -LAYER_STEP : LAYER_STEP);
      brush.draw(moving, `${id}:carried`, figure.carried, x + dx, y + dy - lift, tray_depth);
    }
    if (figure.bubble) {
      const lift = BUBBLE_LIFT - (figure.activity === "eat" ? SITTING_DROP : 0);
      const at = { x: x + 13, y: y - lift, scale: 0.4, depth: DEPTH_INDICATORS };
      brush.draw_effect(moving, `${id}:bubble`, figure.bubble, at);
    }
  }

  /** Picks the drawing of what someone is doing at this moment. */
  private get_pose(figure: Figure, clock: number, covered: number): string {
    const { activity, person, seed } = figure;
    const { is_reduced, brush } = this.stage;
    switch (activity) {
      case "walk":
      case "carry-walk": {
        if (is_reduced) return activity === "walk" ? "stand" : "carry";
        return `${activity}${walk_frame(covered, brush.art.manifest.trays[person]?.[2])}`;
      }
      case "wipe":
        return `wipe${is_reduced ? 0 : Math.floor(clock / WIPE_STEPS) % 4}`;
      case "eat": {
        if (is_reduced) return "sit";
        const beat = Math.floor((clock + (seed % 61)) / MOUTHFUL_STEPS) % MOUTHFUL.length;
        return `eat${MOUTHFUL[beat] ?? 0}`;
      }
      default:
        return activity;
    }
  }

  private draw_ring(fraction: number): void {
    this.ring.clear();
    const place = this.selected_id ? this.locate(this.selected_id, fraction) : undefined;
    if (!place) return;
    const { x, y } = place;
    this.ring.fillStyle(RING.blue, 0.22);
    this.ring.fillCircle(x, y, 20);
    this.ring.lineStyle(3, RING.blue, 1);
    this.ring.strokeCircle(x, y, 20);
    this.ring.lineStyle(1.5, RING.cream, 0.9);
    this.ring.strokeCircle(x, y, 17.5);
  }
}

/** Turns someone towards a point, along whichever axis it is further away on. */
function face_towards(dx: number, dy: number, otherwise: Facing): Facing {
  const is_across = Math.abs(dx) > Math.abs(dy);
  return facing_for_direction(
    is_across ? Math.sign(dx) : 0,
    is_across ? 0 : Math.sign(dy),
    otherwise,
  );
}

/** Works out what a guest is doing. People waiting read their phone, look about or just stand. */
function get_guest_activity(
  {
    is_eating,
    is_walking,
    is_carrying,
  }: {
    readonly is_eating: boolean;
    readonly is_walking: boolean;
    readonly is_carrying: boolean;
  },
  tick: number,
  seed: number,
): Activity {
  if (is_eating) return "eat";
  if (is_walking) return is_carrying ? "carry-walk" : "walk";
  if (is_carrying) return "carry";
  const mood = (Math.floor((tick + (seed % 400)) / MOOD_STEPS) + seed) % 5;
  if (mood < 2) return "phone";
  return mood === 2 ? "glance" : "stand";
}

/** Chooses how much of a diner's food is gone: none, about half or nearly all. */
function get_eaten_stage(context: RenderContext, customer: Customer): 0 | 1 | 2 {
  const { catalog, state } = context;
  const dish = customer.orderedDishId ? catalog.dishes[customer.orderedDishId] : undefined;
  if (!dish) return 0;
  const { eatingSpeed } = getUtilityInfluence(state.objects, catalog, customer.position);
  const share = mealConsumptionFraction(customer.stateElapsedMs, dish.eatingMs, eatingSpeed);
  if (share >= 0.66) return 2;
  return share >= 0.33 ? 1 : 0;
}
