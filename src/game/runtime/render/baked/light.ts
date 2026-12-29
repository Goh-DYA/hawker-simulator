/**
 * The light over the rendered hall, as a small picture multiplied over the whole scene.
 *
 * By day the street and the garden are in full sun, the roof throws a hard shadow to the south
 * east, and the hall is a little darker towards its middle, with paler strips where the roof has
 * clear sheets. After sunset it turns round: the street goes blue, and the hall's lamps light the
 * floor and spill out over the footpath. Everything here is a pure function of the simulation
 * clock, the map and the lamps.
 */
import { OPERATING_DAY_MS } from "@/src/game/core";

import { SURROUND_TILES } from "./surround";

/** Light samples per tile; the renderer smooths between them. */
export const LIGHT_SAMPLES = 6;
/** The clock is read in this many steps a day, so the light is repainted a few times an hour. */
const LIGHT_STEPS_PER_DAY = 240;
/** Tiles between two girders, which is also the spacing of the clear roof sheets. */
const BAY = 4;
/** How far the roof reaches past the walls, in tiles. */
const OVERHANG = 1;
/** How far the sun moves the roof's shadow, in tiles east and south. */
const SHADOW_SHIFT = { x: 1.4, y: 1.2 };
/** Tiles over which daylight fades from the hall's open edge to its middle. */
const DAYLIGHT_REACH = 2.4;
/** Tiles over which lamplight fades outside the hall. */
const SPILL_REACH = 1.9;

type Colour = readonly [number, number, number];

/** A lamp, in tiles. */
export interface Lamp {
  readonly x: number;
  readonly y: number;
  readonly radius: number;
}

/** The colours of one moment of the day. */
export interface HallLight {
  /** Open ground in the sun, or under the evening sky. */
  readonly outdoors: Colour;
  /** Ground in the roof's shadow. */
  readonly shadow: Colour;
  /** The middle of the hall. */
  readonly indoors: Colour;
  /** How much of the light is lamplight, from 0 by day to 1 after dark. */
  readonly lamplight: number;
  /** How dark the sun's shadows are, from 1 by day to 0 once it has set. */
  readonly sunlight: number;
}

/** Light under the open sky through the day, from 10:30 to 20:30; the sun sets just after 19:00. */
const SKY_STOPS: readonly { readonly at: number; readonly colour: Colour }[] = [
  { at: 0, colour: [255, 249, 236] },
  { at: 0.3, colour: [255, 255, 252] },
  { at: 0.62, colour: [255, 248, 230] },
  { at: 0.76, colour: [255, 229, 190] },
  { at: 0.86, colour: [230, 174, 146] },
  { at: 0.93, colour: [126, 128, 174] },
  { at: 1, colour: [80, 90, 142] },
];
/** What the hall's middle keeps of the daylight. */
const INDOOR_SHARE: Colour = [0.865, 0.87, 0.875];
/** What ground in the roof's shadow keeps of the sunlight. */
const SHADOW_SHARE: Colour = [0.76, 0.8, 0.87];
/** The hall after dark, between its lamps. */
const LAMPLIT: Colour = [232, 219, 198];
/** Right under a lamp after dark. */
const LAMP_POOL: Colour = [255, 243, 220];
/** Lamplight that falls on the ground outside. */
const LAMP_SPILL: Colour = [238, 212, 172];

/** Mixes two colours. */
function mix(from: Colour, to: Colour, share: number): Colour {
  return [
    from[0] + (to[0] - from[0]) * share,
    from[1] + (to[1] - from[1]) * share,
    from[2] + (to[2] - from[2]) * share,
  ];
}

/** Rises smoothly from 0 at `from` to 1 at `to`. */
function ease(from: number, to: number, value: number): number {
  const t = Math.max(0, Math.min(1, (value - from) / (to - from)));
  return t * t * (3 - 2 * t);
}

/**
 * Finds which repaint of the light a clock reading belongs to.
 *
 * @param elapsed_ms - Simulated milliseconds since the first opening.
 * @returns The step within the day.
 */
export function get_light_step(elapsed_ms: number): number {
  const share = (Math.max(0, elapsed_ms) % OPERATING_DAY_MS) / OPERATING_DAY_MS;
  return Math.floor(share * LIGHT_STEPS_PER_DAY);
}

/**
 * Computes the light at one step of the day.
 *
 * @param step - A result of {@link get_light_step}.
 * @returns The colours to multiply the scene by.
 */
export function compute_hall_light(step: number): HallLight {
  const share = step / LIGHT_STEPS_PER_DAY;
  let outdoors = SKY_STOPS[0]!.colour;
  for (let index = 1; index < SKY_STOPS.length; index += 1) {
    const from = SKY_STOPS[index - 1]!;
    const to = SKY_STOPS[index]!;
    if (share >= from.at)
      outdoors = mix(from.colour, to.colour, Math.min(1, (share - from.at) / (to.at - from.at)));
  }
  const scaled = (by: Colour): Colour => [
    outdoors[0] * by[0],
    outdoors[1] * by[1],
    outdoors[2] * by[2],
  ];
  const lamplight = ease(0.74, 0.93, share);
  const sunlight = 1 - ease(0.7, 0.88, share);
  return {
    outdoors,
    // The shadow softens as the sun goes down and is gone at dusk.
    shadow: mix(scaled(SHADOW_SHARE), outdoors, 1 - sunlight),
    indoors: mix(scaled(INDOOR_SHARE), LAMPLIT, lamplight),
    lamplight,
    sunlight,
  };
}

/**
 * Computes the size of the light picture for a map.
 *
 * @param map - The map; only its size is read.
 * @returns The picture's width and height in samples.
 */
export function get_light_size(map: { readonly width: number; readonly height: number }): {
  width: number;
  height: number;
} {
  return {
    width: (map.width + SURROUND_TILES * 2) * LIGHT_SAMPLES,
    height: (map.height + SURROUND_TILES * 2) * LIGHT_SAMPLES,
  };
}

/**
 * Paints the light picture: one opaque colour per sample, covering the map and its surroundings.
 *
 * @param pixels - RGBA bytes of a picture of {@link get_light_size}.
 * @param map - The map; only its size is read.
 * @param light - The colours to use.
 * @param lamps - Lamps in the hall and along the street.
 */
export function paint_light(
  pixels: Uint8ClampedArray,
  map: { readonly width: number; readonly height: number },
  light: HallLight,
  lamps: readonly Lamp[],
): void {
  const { width, height } = get_light_size(map);
  const daylight = 1 - light.lamplight;
  for (let row = 0; row < height; row += 1) {
    const y = (row + 0.5) / LIGHT_SAMPLES - SURROUND_TILES;
    for (let column = 0; column < width; column += 1) {
      const x = (column + 0.5) / LIGHT_SAMPLES - SURROUND_TILES;
      // How deep inside the hall's walls the sample is; negative outside.
      const depth = Math.min(x, y, map.width - x, map.height - y);
      let colour: Colour;
      if (depth >= 0) {
        const near_edge = Math.exp(-depth / DAYLIGHT_REACH);
        const strip = Math.cos(((x - SHADOW_SHIFT.x - BAY / 2) / BAY) * Math.PI * 2);
        const inner = 1 + 0.035 * strip * daylight * (1 - near_edge);
        const edge = mix(light.outdoors, light.shadow, 0.35);
        const mixed = mix(light.indoors, edge, near_edge * daylight * 0.9);
        colour = [mixed[0] * inner, mixed[1] * inner, mixed[2] * inner];
      } else {
        const shaded =
          ease(-0.12, 0.12, x - SHADOW_SHIFT.x + OVERHANG) *
          ease(-0.12, 0.12, map.width + OVERHANG + SHADOW_SHIFT.x - x) *
          ease(-0.12, 0.12, y - SHADOW_SHIFT.y + OVERHANG) *
          ease(-0.12, 0.12, map.height + OVERHANG + SHADOW_SHIFT.y - y);
        colour = mix(light.outdoors, light.shadow, shaded);
        const away = Math.hypot(Math.max(0, -x, x - map.width), Math.max(0, -y, y - map.height));
        colour = mix(colour, LAMP_SPILL, light.lamplight * 0.72 * Math.exp(-away / SPILL_REACH));
      }
      const at = (row * width + column) * 4;
      pixels[at] = colour[0];
      pixels[at + 1] = colour[1];
      pixels[at + 2] = colour[2];
      pixels[at + 3] = 255;
    }
  }
  if (light.lamplight > 0) for (const lamp of lamps) paint_lamp(pixels, width, height, light, lamp);
}

/** Lightens the picture around a lamp. */
function paint_lamp(
  pixels: Uint8ClampedArray,
  width: number,
  height: number,
  light: HallLight,
  lamp: Lamp,
): void {
  const centre_x = (lamp.x + SURROUND_TILES) * LIGHT_SAMPLES;
  const centre_y = (lamp.y + SURROUND_TILES) * LIGHT_SAMPLES;
  const radius = lamp.radius * LIGHT_SAMPLES;
  const last_row = Math.min(height - 1, Math.ceil(centre_y + radius));
  const last_column = Math.min(width - 1, Math.ceil(centre_x + radius));
  for (let row = Math.max(0, Math.floor(centre_y - radius)); row <= last_row; row += 1) {
    for (
      let column = Math.max(0, Math.floor(centre_x - radius));
      column <= last_column;
      column += 1
    ) {
      const away = Math.hypot(column + 0.5 - centre_x, row + 0.5 - centre_y) / radius;
      if (away >= 1) continue;
      const share = light.lamplight * 0.85 * (1 - away * away) ** 2;
      const at = (row * width + column) * 4;
      for (let channel = 0; channel < 3; channel += 1) {
        const before = pixels[at + channel] ?? 0;
        pixels[at + channel] = before + ((LAMP_POOL[channel] ?? 255) - before) * share;
      }
    }
  }
}
