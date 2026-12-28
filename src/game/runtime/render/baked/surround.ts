/**
 * Plans the building and its street for a map: which ground picture covers which tiles, and where
 * the rendered walls, columns, girders, gates, kerbs, trees and lamps stand.
 *
 * It is a pure function of the map size and the access points, so a hall that grows or gains an
 * entrance is replanned as a whole. The outer ring of map tiles is the wall; everything beyond it
 * is scenery the simulation knows nothing about.
 */
import type { AccessPoint, GridMap } from "@/src/game/core";

import { TILE_SIZE } from "../../world";
import { GROUND_SPAN } from "./library";

/** How far the painted ground reaches beyond the map on every side, in tiles. */
export const SURROUND_TILES = 14;
/** Tiles between two columns, which is also the length of a girder and of a kerb piece. */
const BAY = 4;
/** Tiles of footpath around the building. */
const PATH_TILES = 2;
/** Tiles from the south wall to the kerb. */
const KERB_OFFSET = 3;
/** Tiles from kerb to kerb across the street. */
const ROAD_TILES = 6;
/** Tiles of footpath on the far side of the street. */
const FAR_PATH_TILES = 2;

/** A whole-tile piece of ground cut from a repeating picture. */
export interface GroundPiece {
  readonly id: string;
  readonly surface: string;
  readonly x: number;
  readonly y: number;
  readonly width: number;
  readonly height: number;
  /** Where the piece starts inside the picture, in tiles. */
  readonly source_x: number;
  readonly source_y: number;
  readonly layer: number;
}

/** A rendered model standing at a point, in tiles. */
export interface Prop {
  readonly id: string;
  readonly sprite: string;
  readonly x: number;
  readonly y: number;
  /** Tile row it sorts at; its own `y` when absent. */
  readonly sort_y?: number;
  /** True for steelwork above everyone's heads. */
  readonly is_overhead?: boolean;
}

/** Everything around the hall's contents. */
export interface SurroundPlan {
  readonly ground: readonly GroundPiece[];
  readonly props: readonly Prop[];
}

/**
 * Finds the zoom at which the scenery just fills a window, so that its outer edge never shows.
 *
 * @param map - The map; only its size is read.
 * @param view_width - Window width in CSS pixels.
 * @param view_height - Window height in CSS pixels.
 * @returns The smallest zoom that leaves no gap on either axis.
 */
export function get_fill_zoom(
  map: Pick<GridMap, "width" | "height">,
  view_width: number,
  view_height: number,
): number {
  return Math.max(
    view_width / ((map.width + SURROUND_TILES * 2) * TILE_SIZE),
    view_height / ((map.height + SURROUND_TILES * 2) * TILE_SIZE),
  );
}

/**
 * Covers a rectangle with pieces of a repeating ground picture.
 *
 * @param surface - The picture's name.
 * @param x0 - First tile column.
 * @param y0 - First tile row.
 * @param x1 - Column after the last.
 * @param y1 - Row after the last.
 * @param layer - Drawing order among the surfaces.
 * @returns The pieces.
 */
export function cover(
  surface: string,
  x0: number,
  y0: number,
  x1: number,
  y1: number,
  layer: number,
): GroundPiece[] {
  const pieces: GroundPiece[] = [];
  const floor = (value: number) => Math.floor(value / GROUND_SPAN) * GROUND_SPAN;
  for (let block_y = floor(y0); block_y < y1; block_y += GROUND_SPAN) {
    for (let block_x = floor(x0); block_x < x1; block_x += GROUND_SPAN) {
      const x = Math.max(x0, block_x);
      const y = Math.max(y0, block_y);
      pieces.push({
        id: `${surface}:${x}:${y}`,
        surface,
        x,
        y,
        width: Math.min(x1, block_x + GROUND_SPAN) - x,
        height: Math.min(y1, block_y + GROUND_SPAN) - y,
        source_x: x - block_x,
        source_y: y - block_y,
        layer,
      });
    }
  }
  return pieces;
}

/**
 * Splits a run of wall into the longest rendered lengths that fit between its openings.
 *
 * @param length - Number of tiles along the side.
 * @param openings - Tile positions of the gates.
 * @param sizes - Rendered lengths, longest first.
 * @returns The stretches, each with its first tile and its length.
 */
export function split_wall(
  length: number,
  openings: ReadonlySet<number>,
  sizes: readonly number[],
): { start: number; size: number }[] {
  const stretches: { start: number; size: number }[] = [];
  let at = 0;
  while (at < length) {
    if (openings.has(at)) {
      at += 1;
      continue;
    }
    let free = 0;
    while (at + free < length && !openings.has(at + free)) free += 1;
    const size = sizes.find((candidate) => candidate <= free) ?? 1;
    stretches.push({ start: at, size });
    at += size;
  }
  return stretches;
}

/**
 * Plans the hall's edge and the street around it.
 *
 * @param map - The map; only its size is read.
 * @param access_points - The entrances and exits in the outer wall.
 * @returns The ground pieces and the props.
 */
export function plan_surround(
  map: Pick<GridMap, "width" | "height">,
  access_points: readonly AccessPoint[],
): SurroundPlan {
  const { width, height } = map;
  const far = SURROUND_TILES;
  const kerb_y = height + KERB_OFFSET;
  const far_kerb_y = kerb_y + ROAD_TILES;
  const far_path_y = far_kerb_y + FAR_PATH_TILES;
  const ground = [
    ...cover("grass", -far, -far, width + far, kerb_y, 0),
    ...cover("asphalt", -far, kerb_y, width + far, far_kerb_y, 0),
    ...cover("pavers", -far, far_kerb_y, width + far, far_path_y, 0),
    ...cover("grass", -far, far_path_y, width + far, height + far, 0),
    ...cover("pavers", -PATH_TILES, -PATH_TILES, width + PATH_TILES, kerb_y, 1),
    ...cover("hall", 0, 0, width, height, 2),
  ];
  const props: Prop[] = [];
  const gates = {
    north: new Set<number>(),
    south: new Set<number>(),
    west: new Set<number>(),
    east: new Set<number>(),
  };
  for (const { id, position } of access_points) {
    const { x, y } = position;
    const side = x === 0 ? "west" : x === width - 1 ? "east" : y === 0 ? "north" : "south";
    const is_side = side === "west" || side === "east";
    gates[side].add(is_side ? y : x);
    // A gate through the outer path on the west or east carries on across the grass.
    if (is_side) {
      const [from, to] = side === "west" ? [-far, -PATH_TILES] : [width + PATH_TILES, width + far];
      ground.push(...cover("pavers", from, y - 1, to, y + 2, 1));
    }
    props.push({
      id: `gate:${id}`,
      sprite: `hall/${side}.gate`,
      x: x + 0.5,
      y: y + 0.5,
      sort_y: y + 0.99,
    });
  }
  for (const side of ["north", "south"] as const) {
    const y = side === "north" ? 0 : height - 1;
    for (const { start, size } of split_wall(width, gates[side], [4, 2, 1])) {
      props.push({
        id: `${side}:${start}`,
        sprite: `hall/${side}.${size}`,
        x: start + size / 2,
        y: y + 0.5,
      });
    }
  }
  for (const side of ["west", "east"] as const) {
    const x = side === "west" ? 0 : width - 1;
    // The corner tiles belong to the north and south walls.
    const openings = new Set([...gates[side]].map((y) => y - 1));
    for (const { start, size } of split_wall(height - 2, openings, [2, 1])) {
      props.push({
        id: `${side}:${start}`,
        sprite: `hall/${side}.${size}`,
        x: x + 0.5,
        y: start + 1 + size / 2,
        sort_y: start + 1 + size,
      });
    }
  }
  // Columns stand on the wall lines between tiles, so they never fill a gate.
  for (let x = 0; x <= width; x += BAY) {
    const at = Math.min(Math.max(x, 0.5), width - 0.5);
    props.push({ id: `column:n:${x}`, sprite: "hall/column.tall", x: at, y: 0.5, sort_y: 0.95 });
    props.push({
      id: `column:s:${x}`,
      sprite: "hall/column.cut",
      x: at,
      y: height - 0.5,
      sort_y: height,
    });
    if (x + BAY <= width) {
      props.push({ id: `truss:${x}`, sprite: "hall/truss", x: x + BAY / 2, y: 0.5, sort_y: 0.9 });
    }
  }
  for (let x = -far; x < width + far; x += BAY) {
    const middle = x + BAY / 2;
    const lane_y = kerb_y + ROAD_TILES / 2;
    props.push(
      { id: `kerb:${x}`, sprite: "hall/kerb", x: middle, y: kerb_y, sort_y: -100 },
      { id: `lane:${x}`, sprite: "hall/lane", x: middle, y: lane_y, sort_y: -100 },
      { id: `far:${x}`, sprite: "hall/kerb.far", x: middle, y: far_kerb_y, sort_y: -100 },
    );
  }
  props.push(...plan_planting(width, height, gates));
  return { ground, props };
}

/**
 * Places trees, shrubs, lamps and street furniture on the grass and the footpath.
 *
 * @param width - Map width in tiles.
 * @param height - Map height in tiles.
 * @param gates - Gate positions on the west and east sides, whose paths stay clear.
 * @returns The props.
 */
function plan_planting(
  width: number,
  height: number,
  gates: Readonly<Record<"west" | "east", ReadonlySet<number>>>,
): Prop[] {
  const props: Prop[] = [];
  // A fixed pattern of uneven steps reads as planted by hand without needing randomness.
  const steps = [4.6, 5.4, 4.2, 5.9, 4.9];
  let index = 0;
  for (let x = -5; x < width + 7; x += steps[index % steps.length] ?? 5) {
    props.push({
      id: `tree:n:${index}`,
      sprite: `hall/tree.${index % 3}`,
      x,
      y: -3.1 - (index % 2) * 0.7,
    });
    props.push({ id: `shrub:n:${index}`, sprite: `hall/shrub.${index % 4}`, x: x + 2.1, y: -2.7 });
    index += 1;
  }
  for (const [side, x] of [
    ["west", -4.2],
    ["east", width + 4.2],
  ] as const) {
    for (let y = 2.4, row = 0; y < height + 1; y += 4.7, row += 1) {
      const is_on_path = [...gates[side]].some((gate) => Math.abs(gate + 0.5 - y) < 2.2);
      if (is_on_path) continue;
      props.push({
        id: `tree:${side}:${row}`,
        sprite: `hall/tree.${(row + (side === "west" ? 1 : 2)) % 3}`,
        x,
        y,
      });
      props.push({
        id: `shrub:${side}:${row}`,
        sprite: `hall/shrub.${row % 4}`,
        x: x + 1.4,
        y: y + 1.9,
      });
    }
    for (const gate of gates[side]) {
      props.push({
        id: `pylon:${side}:${gate}`,
        sprite: "hall/pylon",
        x: side === "west" ? -1.35 : width + 1.35,
        y: gate - 0.9,
      });
      props.push({
        id: `bench:${side}:${gate}`,
        sprite: "hall/bench",
        x: side === "west" ? -1.3 : width + 1.3,
        y: gate + 3.1,
      });
    }
  }
  for (let x = 1.5, lamp = 0; x < width + 4; x += 8, lamp += 1) {
    props.push({ id: `lamp:${lamp}`, sprite: "hall/lamp", x, y: height + KERB_OFFSET - 0.5 });
  }
  // A second, looser belt behind the first fills the park for wide windows.
  for (let x = -11.3, index = 0; x < width + 13; x += steps[(index + 3) % steps.length] ?? 5) {
    const y = -8.4 - (index % 3) * 0.9;
    props.push({ id: `tree:n2:${index}`, sprite: `hall/tree.${(index + 2) % 3}`, x, y });
    index += 1;
  }
  for (const [side, x] of [
    ["west", -9.6],
    ["east", width + 9.6],
  ] as const) {
    for (let y = -1.2, row = 0; y < height + 1.6; y += 5.6, row += 1) {
      const is_on_path = [...gates[side]].some((gate) => Math.abs(gate + 0.5 - y) < 2.2);
      if (is_on_path) continue;
      const step = (row % 2) * (side === "west" ? -1.8 : 1.8);
      props.push({
        id: `tree:${side}2:${row}`,
        sprite: `hall/tree.${(row + 2) % 3}`,
        x: x + step,
        y,
      });
    }
  }
  // The far side of the street, a little out of step with the near one.
  for (let x = -7.5, index = 0; x < width + 11; x += steps[(index + 2) % steps.length] ?? 5) {
    const y = height + KERB_OFFSET + ROAD_TILES + FAR_PATH_TILES;
    props.push({
      id: `tree:s:${index}`,
      sprite: `hall/tree.${(index + 1) % 3}`,
      x,
      y: y + 1.3 + (index % 2) * 0.5,
    });
    props.push({
      id: `shrub:s:${index}`,
      sprite: `hall/shrub.${(index + 2) % 4}`,
      x: x + 2.3,
      y: y + 0.8,
    });
    index += 1;
  }
  props.push({ id: "bicycle", sprite: "hall/bicycle", x: width * 0.58, y: height + 1.4 });
  return props;
}
