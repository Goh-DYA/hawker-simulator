/**
 * What the parts of the rendered view share while one simulation step is brought into the picture:
 * the slots, the moving things they hand to each other, and where tables and seats are drawn.
 */
import type { PlacedObject } from "@/src/game/core";
import type { ObjectVisualBounds, RenderContext } from "../context";
import { nearest_table_meal_anchor } from "../world";
import type { LabelPool } from "../labels";
import { SlotMap, type ImageFactory } from "../sprites";
import type { Brush } from "./draw";
import { NO_SHIFT, plan_seat_shifts, rendered_table_top, type SeatShift } from "./seating";

/** A plume of steam. */
export interface Plume {
  readonly id: string;
  readonly x: number;
  readonly y: number;
  readonly size: number;
  /** Offset into the loop, so plumes do not puff in time with each other. */
  readonly seed: number;
}

/** A fan's turning blades. */
export interface Spinner {
  readonly id: string;
  readonly sprite: string;
  readonly x: number;
  readonly y: number;
  /** Height of the hub on screen. */
  readonly lift: number;
  readonly depth: number;
  /** Turns per simulated second. */
  readonly turns: number;
}

/**
 * The shared state of one rendered view.
 */
export class Stage {
  /** Things that change at most once per simulation step. */
  readonly objects: SlotMap;
  /** Things drawn again on every display frame. */
  readonly moving: SlotMap;
  /** The steam and the fans of this step. */
  plumes: Plume[] = [];
  spinners: Spinner[] = [];
  /** True when the player asked for less motion. */
  is_reduced = false;
  /** Length of a simulation step, in simulated seconds. */
  step_seconds = 0.1;
  private seat_shifts: ReadonlyMap<string, SeatShift> = new Map();
  private planned_objects: unknown;

  /**
   * @param create_image - The scene's image factory.
   * @param brush - The view's brush.
   * @param labels - The scene's label pool.
   */
  constructor(
    create_image: ImageFactory,
    readonly brush: Brush,
    readonly labels: LabelPool,
  ) {
    this.objects = new SlotMap(create_image);
    this.moving = new SlotMap(create_image);
  }

  /**
   * Starts a sync: forgets the last step's steam and fans, and plans the seats again when the
   * layout has changed.
   *
   * @param context - The render context.
   */
  begin(context: RenderContext): void {
    this.plumes = [];
    this.spinners = [];
    this.is_reduced = context.frame.isReducedMotion;
    this.step_seconds = context.state.config.fixedStepMs / 1_000;
    this.brush.set_detail(context.frame.qualityMode !== "standard");
    if (context.state.objects !== this.planned_objects) {
      this.planned_objects = context.state.objects;
      this.seat_shifts = plan_seat_shifts(context, this.brush.art.manifest);
    }
  }

  /**
   * Finds how far a placed object is drawn from its place on the grid.
   *
   * @param object_id - The object.
   * @returns The offset; {@link NO_SHIFT} for anything but a seat pulled up to a table.
   */
  get_seat_shift(object_id: string): SeatShift {
    return this.seat_shifts.get(object_id) ?? NO_SHIFT;
  }

  /**
   * Finds a diner's place on the rendered table nearest their seat.
   *
   * @param context - The render context.
   * @param x - World x of the middle of the seat's tile.
   * @param y - World y of the middle of the seat's tile.
   * @returns Where the tray goes, what the diner faces and the table's top, if there is one.
   */
  find_meal(context: RenderContext, x: number, y: number) {
    const get_top = (object: PlacedObject, bounds: ObjectVisualBounds) =>
      rendered_table_top(this.brush.art.manifest, object, bounds);
    return nearest_table_meal_anchor(context, x, y, get_top);
  }

  /** Destroys every sprite. */
  destroy(): void {
    this.objects.destroy();
    this.moving.destroy();
  }
}
