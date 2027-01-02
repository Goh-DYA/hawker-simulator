/**
 * The rendered hall's surroundings: the ground, the walls and roof steel, the street, the trees
 * with their sun shadows, the lit street lamps and the guest-route stickers.
 */
import { TILE_SIZE } from "../../world";
import type { RenderContext } from "../context";
import { DEPTH_FLOOR, DEPTH_WORLD, depth_for } from "../geometry";
import { SlotMap, type ImageFactory } from "../sprites";
import { DEPTH_LIT, DEPTH_SHADES, type Brush } from "./draw";
import { compute_hall_light, get_light_step } from "./light";
import { plan_surround, type Prop, type SurroundPlan } from "./surround";

/** Depth of each ground picture over the one below it. */
const GROUND_LAYER_STEP = 0.1;
/** Depth of things that lie flat on the ground, over the pictures they lie on. */
const FLAT_DEPTHS = { paving: DEPTH_FLOOR + 0.5, ironwork: DEPTH_FLOOR + 0.6 } as const;
/** What is left of an outdoor shadow after dark; without any, everything would seem to float. */
const NIGHT_SHADOW = 0.12;
/** A lit lantern's glow: the haze around it and its bright middle, in world pixels. */
const LANTERN_GLOWS = [
  { name: "halo", diameter: 62, strength: 0.55 },
  { name: "head", diameter: 20, strength: 1 },
] as const;

/**
 * Draws everything around the hall's contents.
 */
export class SceneryView {
  private readonly slots: SlotMap;
  private plan: SurroundPlan | undefined;
  private plan_key = "";

  /**
   * @param create_image - The scene's image factory.
   * @param brush - The view's brush.
   */
  constructor(
    create_image: ImageFactory,
    private readonly brush: Brush,
  ) {
    this.slots = new SlotMap(create_image);
  }

  /** @returns Where the street lamps' light falls, in tiles; empty before the first sync. */
  get_lamps(): SurroundPlan["lamps"] {
    return this.plan?.lamps ?? [];
  }

  /**
   * Brings the surroundings in line with a render context.
   *
   * @param context - The render context.
   */
  sync(context: RenderContext): void {
    const plan = this.get_plan(context);
    const light = compute_hall_light(get_light_step(context.snapshot.elapsedMs));
    this.draw_ground(plan);
    for (const prop of plan.props) {
      this.draw_prop(prop, NIGHT_SHADOW + (1 - NIGHT_SHADOW) * light.sunlight);
    }
    if (light.lamplight > 0) {
      for (const lamp of plan.lamps) this.draw_lantern(lamp.x, lamp.head_y, light.lamplight);
    }
    for (const { x, y } of context.snapshot.routeGuidePoints) {
      const at_x = (x + 0.5) * TILE_SIZE;
      const at_y = (y + 0.5) * TILE_SIZE;
      this.brush.draw(
        this.slots,
        `route:${x},${y}`,
        "prop/route",
        at_x,
        at_y,
        FLAT_DEPTHS.ironwork,
      );
    }
    this.slots.sweep();
  }

  /** Destroys every sprite. */
  destroy(): void {
    this.slots.destroy();
  }

  /** Plans the surroundings again when the hall has grown or its entrances have changed. */
  private get_plan(context: RenderContext): SurroundPlan {
    const { map, accessPoints } = context.snapshot;
    const gates = accessPoints.map(({ id, position }) => `${id}@${position.x},${position.y}`);
    const key = `${map.width}x${map.height}|${gates.join("|")}`;
    if (key !== this.plan_key || !this.plan) {
      this.plan = plan_surround(map, accessPoints);
      this.plan_key = key;
    }
    return this.plan;
  }

  private draw_ground(plan: SurroundPlan): void {
    for (const piece of plan.ground) {
      const { surface, source_x, source_y, width, height } = piece;
      const cut = this.brush.art.ground(surface, source_x, source_y, width, height);
      if (!cut) continue;
      this.slots.draw(`ground:${piece.id}`, {
        ...cut,
        x: piece.x * TILE_SIZE,
        y: piece.y * TILE_SIZE,
        originX: 0,
        originY: 0,
        depth: DEPTH_FLOOR + piece.layer * GROUND_LAYER_STEP,
      });
    }
  }

  private draw_prop(prop: Prop, shadow_strength: number): void {
    const { brush, slots } = this;
    const { id, sprite, scale } = prop;
    const x = prop.x * TILE_SIZE;
    const y = prop.y * TILE_SIZE;
    if (brush.art.has(`${sprite}.shadow`)) {
      const look = { alpha: shadow_strength, scale };
      brush.draw(slots, `${id}:shadow`, `${sprite}.shadow`, x, y, DEPTH_SHADES, look);
    }
    const depth = prop.flat
      ? FLAT_DEPTHS[prop.flat]
      : depth_for(DEPTH_WORLD, (prop.sort_y ?? prop.y) * TILE_SIZE);
    brush.draw(slots, id, sprite, x, y, depth, { scale });
  }

  /** Lights a street lamp's lantern, brighter than the evening light around it. */
  private draw_lantern(x: number, y: number, lamplight: number): void {
    for (const { name, diameter, strength } of LANTERN_GLOWS) {
      this.brush.draw_glow(
        this.slots,
        `lantern:${x}:${name}`,
        x * TILE_SIZE,
        y * TILE_SIZE,
        diameter,
        DEPTH_LIT,
        strength * lamplight,
      );
    }
  }
}
