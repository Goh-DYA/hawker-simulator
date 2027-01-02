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
/** The clock is read in this many steps a day, so the light is repainted every 2.5 game minutes. */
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
  const columns = survey_axis(width, map.width, SHADOW_SHIFT.x);
  const rows = survey_axis(height, map.height, SHADOW_SHIFT.y);
  const edge = mix(light.outdoors, light.shadow, 0.35);
  // Paler strips where the roof has clear sheets, which only daylight comes through.
  const strips = Float32Array.from({ length: width }, (_, column) => {
    const turn = (to_tiles(column) - SHADOW_SHIFT.x - BAY / 2) / BAY;
    return 0.035 * daylight * Math.cos(turn * Math.PI * 2);
  });
  // Plain numbers from here on: this runs for every sample of the picture while the game plays.
  for (let row = 0, at = 0; row < height; row += 1) {
    const row_inside = rows.inside[row]!;
    const row_edge = rows.near_edge[row]!;
    for (let column = 0; column < width; column += 1, at += 4) {
      pixels[at + 3] = 255;
      if (row_inside >= 0 && columns.inside[column]! >= 0) {
        const near_edge = Math.max(row_edge, columns.near_edge[column]!);
        const share = near_edge * daylight * 0.9;
        const strength = 1 + strips[column]! * (1 - near_edge);
        for (let channel = 0; channel < 3; channel += 1) {
          const middle = light.indoors[channel]!;
          pixels[at + channel] = (middle + (edge[channel]! - middle) * share) * strength;
        }
        continue;
      }
      const shaded = rows.shaded[row]! * columns.shaded[column]!;
      let spill = 0;
      if (light.lamplight > 0) {
        const away_x = Math.min(0, columns.inside[column]!);
        const away_y = Math.min(0, row_inside);
        const away = Math.sqrt(away_x * away_x + away_y * away_y);
        spill = light.lamplight * 0.72 * Math.exp(-away / SPILL_REACH);
      }
      for (let channel = 0; channel < 3; channel += 1) {
        const open = light.outdoors[channel]!;
        const ground = open + (light.shadow[channel]! - open) * shaded;
        pixels[at + channel] = ground + (LAMP_SPILL[channel]! - ground) * spill;
      }
    }
  }
  if (light.lamplight > 0) for (const lamp of lamps) paint_lamp(pixels, width, height, light, lamp);
}

/** What the light depends on along one axis of the picture, one value for every sample. */
interface AxisSurvey {
  /** Tiles from the nearer wall, negative outside the hall. */
  readonly inside: Float64Array;
  /** How much of the daylight at the hall's edge reaches this far in, from 1 at a wall. */
  readonly near_edge: Float64Array;
  /** Whether the roof's shadow covers it, from 0 to 1 with a short soft edge. */
  readonly shaded: Float64Array;
}

/** Turns a sample's index into the tile coordinate of its middle. */
function to_tiles(index: number): number {
  return (index + 0.5) / LIGHT_SAMPLES - SURROUND_TILES;
}

/**
 * Works out the parts of the light that depend on one axis alone.
 *
 * @param samples - Samples along the axis.
 * @param size - Size of the hall along the axis, in tiles.
 * @param shift - How far the roof's shadow is moved along the axis, in tiles.
 * @returns The values for every sample.
 */
function survey_axis(samples: number, size: number, shift: number): AxisSurvey {
  const inside = new Float64Array(samples);
  const near_edge = new Float64Array(samples);
  const shaded = new Float64Array(samples);
  for (let index = 0; index < samples; index += 1) {
    const at = to_tiles(index);
    inside[index] = Math.min(at, size - at);
    near_edge[index] = Math.exp(-inside[index]! / DAYLIGHT_REACH);
    shaded[index] =
      ease(-0.12, 0.12, at - shift + OVERHANG) * ease(-0.12, 0.12, size + OVERHANG + shift - at);
  }
  return { inside, near_edge, shaded };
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
