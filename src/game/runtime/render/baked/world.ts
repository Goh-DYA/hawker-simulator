/**
 * The rendered hawker centre: the same hall as `WorldView`, drawn from sprites that were modelled
 * and lit in 3D (`tools/bake`).
 *
 * `sync` runs once per simulation step and decides what is in the picture; `animate` runs on every
 * display frame and only moves what moves. Both read the simulation clock alone, so pausing the
 * game freezes the picture. Each part of it lives in a module of its own: the scenery, the placed
 * objects, the people and the effects.
 */
import type { RenderContext } from "../context";
import type { LabelPool } from "../labels";
import type { TextureStudio } from "../textures";
import type { WorldSceneSurface } from "../world";
import { Brush } from "./draw";
import { draw_fans, draw_steam, LightView, SaleTags, sync_left_trays } from "./effects";
import type { ArtLibrary } from "./library";
import { sync_objects } from "./objects";
import { PeopleView } from "./people";
import { SceneryView } from "./scenery";
import type { SeatShift } from "./seating";
import { Stage } from "./stage";

/**
 * Keeps the rendered hall in line with the simulation.
 */
export class BakedWorldView {
  private readonly stage: Stage;
  private readonly scenery: SceneryView;
  private readonly people: PeopleView;
  private readonly sales = new SaleTags();
  private readonly light: LightView;
  private last_tick = -1;
  /** Simulation steps between the last two syncs that moved on: several at high game speed. */
  private span = 1;
  /** True after a sync, until the art it no longer needs has been let go. */
  private is_collection_due = false;

  /**
   * @param scene - The scene's image and graphics factories.
   * @param art - The rendered art, attached to the scene's textures.
   * @param studio - The texture studio, for the status bubbles, steam and light.
   * @param labels - The scene's label pool.
   */
  constructor(
    scene: WorldSceneSurface,
    private readonly art: ArtLibrary,
    private readonly studio: TextureStudio,
    labels: LabelPool,
  ) {
    const brush = new Brush(art, studio);
    this.stage = new Stage(scene.add.image, brush, labels);
    this.scenery = new SceneryView(scene.add.image, brush);
    this.people = new PeopleView(this.stage, scene.add.graphics);
    this.light = new LightView(scene.add.image, studio);
  }

  /**
   * Brings the picture in line with a render context. Call {@link animate} afterwards to draw the
   * moving parts.
   *
   * @param context - The render context.
   */
  sync(context: RenderContext): void {
    const { tick } = context.snapshot;
    this.stage.begin(context);
    this.scenery.sync(context);
    sync_objects(this.stage, context);
    // A clock that runs backwards belongs to another game, which starts afresh.
    const steps = this.last_tick < 0 || tick < this.last_tick ? 1 : tick - this.last_tick;
    if (steps > 0) this.span = steps;
    this.people.sync(context, steps);
    sync_left_trays(this.stage, context);
    this.sales.sync(this.stage, context);
    this.light.sync(this.stage, context, this.scenery.get_lamps());
    this.stage.objects.sweep();
    this.last_tick = tick;
    this.is_collection_due = true;
  }

  /**
   * Draws the moving parts for one display frame.
   *
   * @param fraction - How far the display is between the last two simulation steps, from 0 to 1.
   */
  animate(fraction: number): void {
    const share = this.stage.is_reduced ? 1 : fraction;
    const clock = this.last_tick - 1 + share;
    this.people.animate(clock, 1 - (1 - share) / this.span);
    draw_fans(this.stage, clock);
    draw_steam(this.stage, clock);
    this.stage.moving.sweep();
    // Only now has everything in the picture been asked for since the sync.
    if (this.is_collection_due) this.art.collect_unused();
    this.is_collection_due = false;
  }

  /**
   * Finds how far a placed object is drawn from its place on the grid.
   *
   * @param object_id - The object.
   * @returns The offset, in world pixels.
   */
  get_seat_shift(object_id: string): SeatShift {
    return this.stage.get_seat_shift(object_id);
  }

  /** Destroys every sprite and releases the painted textures. */
  destroy(): void {
    this.scenery.destroy();
    this.people.destroy();
    this.light.destroy();
    this.stage.destroy();
    this.studio.release_all();
  }
}
