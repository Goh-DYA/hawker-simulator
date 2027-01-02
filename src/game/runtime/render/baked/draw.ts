/**
 * The brush the parts of the rendered view share: it draws library sprites, people and painted
 * effects into retained slots, and owns the layers that lie between two depth bands.
 */
import { EFFECT_SIZE, type EffectKind, type Facing } from "../../art/specs";
import { DEPTH_LIGHT_POOLS, DEPTH_TINT } from "../geometry";
import type { SlotMap } from "../sprites";
import { LOWER_END_PIXEL_RATIO, STANDARD_PIXEL_RATIO, type TextureStudio } from "../textures";
import { person_key } from "./keys";
import type { ArtLibrary, ArtSprite } from "./library";

/** Depth steps between the layers of one object, all below anything standing south of it. */
export const LAYER_STEP = 0.00001;
/** Depth just above the time-of-day tint, for things that give light of their own. */
export const DEPTH_LIT = DEPTH_TINT + 1;
/** Floor shadows of people and trees: over the floor markings, under everything that stands. */
export const DEPTH_SHADES = DEPTH_LIGHT_POOLS + 0.7;
/** The warm colour of lamplight. */
const LAMP_TINT = 0xffd08a;

/** How a sprite differs from its plain self. */
export interface Look {
  readonly alpha?: number;
  readonly is_flipped?: boolean;
  /** Size compared with the rendered model. */
  readonly scale?: number | undefined;
}

/**
 * Draws rendered and painted sprites.
 */
export class Brush {
  /** True on the lower-end quality mode, which paints the effects with less detail. */
  private is_low_detail = false;

  /**
   * @param art - The rendered art.
   * @param studio - The texture studio, for the painted effects.
   */
  constructor(
    readonly art: ArtLibrary,
    readonly studio: TextureStudio,
  ) {}

  /**
   * Chooses how finely effects are painted from now on.
   *
   * @param is_low_detail - True on the lower-end quality mode.
   */
  set_detail(is_low_detail: boolean): void {
    this.is_low_detail = is_low_detail;
    this.studio.set_pixel_ratio(is_low_detail ? LOWER_END_PIXEL_RATIO : STANDARD_PIXEL_RATIO);
  }

  /**
   * Draws a library sprite with its anchor at a world point.
   *
   * @param slots - The slots to draw into.
   * @param id - The slot's ID.
   * @param key - The sprite key.
   * @param x - World x of the anchor.
   * @param y - World y of the anchor.
   * @param depth - The depth it sorts at.
   * @param look - How it differs from the plain sprite.
   * @returns The sprite, or undefined when it is still loading or does not exist.
   */
  draw(
    slots: SlotMap,
    id: string,
    key: string,
    x: number,
    y: number,
    depth: number,
    look: Look = {},
  ): ArtSprite | undefined {
    const sprite = this.art.sprite(key);
    if (!sprite) return undefined;
    const size = look.scale ?? 1;
    const left = look.is_flipped ? -sprite.x - sprite.width : sprite.x;
    slots.draw(id, {
      key: sprite.key,
      frame: sprite.frame,
      x: x + left * size,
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

  /**
   * Draws a person over their floor shadow. A west view that was not rendered is the east one
   * mirrored. The shadow is a sprite of its own, so it always falls the same way and never darkens
   * whoever stands beside them.
   *
   * @param slots - The slots to draw into.
   * @param id - The person's slot ID.
   * @param person - The rendered person.
   * @param facing - The way they face.
   * @param pose - The pose name.
   * @param x - World x of their feet.
   * @param y - World y of their feet.
   * @param depth - The depth they sort at.
   * @param shade_depth - The depth of their shadow.
   */
  draw_person(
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

  /**
   * Draws a painted effect, such as a puff of steam or a status bubble, centred on a world point.
   *
   * @param slots - The slots to draw into.
   * @param id - The slot's ID.
   * @param effect - The effect.
   * @param at - Where and how large to draw it.
   */
  draw_effect(
    slots: SlotMap,
    id: string,
    effect: EffectKind,
    at: {
      readonly x: number;
      readonly y: number;
      readonly scale: number;
      readonly depth: number;
      readonly alpha?: number;
    },
  ): void {
    const painted = this.ensure_effect(effect);
    slots.draw(id, { ...at, key: painted.key, scale: at.scale * painted.scale });
  }

  /**
   * Adds a round glow of lamplight to whatever is under it.
   *
   * @param slots - The slots to draw into.
   * @param id - The slot's ID.
   * @param x - World x of its middle.
   * @param y - World y of its middle.
   * @param diameter - Width of the glow in world pixels.
   * @param depth - The depth it is added at.
   * @param alpha - Its strength.
   */
  draw_glow(
    slots: SlotMap,
    id: string,
    x: number,
    y: number,
    diameter: number,
    depth: number,
    alpha: number,
  ): void {
    const glow = this.ensure_effect("light-pool");
    slots.draw(id, {
      key: glow.key,
      x,
      y,
      scale: (diameter / EFFECT_SIZE) * glow.scale,
      depth,
      alpha,
      tint: LAMP_TINT,
      blend: "ADD",
    });
  }

  private ensure_effect(effect: EffectKind) {
    return this.studio.ensure({
      kind: "effect",
      effect,
      frame: { isHighContrast: false, isLowDetail: this.is_low_detail },
    });
  }
}
