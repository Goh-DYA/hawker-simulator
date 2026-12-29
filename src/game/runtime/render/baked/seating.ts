/**
 * Pulls seats up to their tables in the rendered hall. The simulation puts a stool in the middle of
 * its tile, which leaves an arm's length of floor between a diner and a round table; this module
 * works out how far to slide each seat, and whoever sits on it, so that they can reach their food.
 *
 * It only changes where things are drawn. The tiles, the paths and the hit tests stay as they are.
 */
import { getSeatLocations, type PlacedObject } from "@/src/game/core";

import type { TableTop } from "../../art/furniture/tables";
import { TILE_SIZE } from "../../world";
import type { ObjectVisualBounds, RenderContext } from "../context";
import { nearest_table_meal_anchor } from "../world";
import { bare_name } from "./keys";
import type { ArtManifest } from "./manifest";

/** How far a seat's middle stays from the table's edge, in world pixels. */
const SITTING_REACH = 17;
/** The furthest a seat is moved towards its table, in world pixels. */
const MAX_PULL = 22;
/** How far a seat off a round table's middle moves sideways towards it, in world pixels. */
const MAX_LEAN = 6;

/** How far a cleaner steps to the side of the seat they clear, in world pixels. */
const WIPING_STEP = 21;

/** A drawing offset in world pixels. */
export interface SeatShift {
  readonly x: number;
  readonly y: number;
}

/** The offset of a seat that stays where it is. */
export const NO_SHIFT: SeatShift = { x: 0, y: 0 };

/**
 * Finds the top of a rendered table.
 *
 * @param manifest - The packed manifest, which records each table's top.
 * @param object - The placed table.
 * @param bounds - Its footprint.
 * @returns The top, or undefined when the art records none.
 */
export function rendered_table_top(
  manifest: ArtManifest,
  object: PlacedObject,
  bounds: ObjectVisualBounds,
): TableTop | undefined {
  const top = manifest.placeables[bare_name(object.definitionId)]?.top;
  if (!top) return undefined;
  const [shape, half_width, half_depth, lift] = top;
  const is_turned = object.rotation === 90 || object.rotation === 270;
  return {
    shape: shape === "rect" ? "rect" : "ellipse",
    centreX: bounds.centreX,
    centreY: bounds.centreY,
    halfWidth: is_turned ? half_depth : half_width,
    halfDepth: is_turned ? half_width : half_depth,
    lift,
  };
}

/**
 * Works out how far to slide one seat towards a table top.
 *
 * @param top - The table's top.
 * @param x - World x of the seat's middle.
 * @param y - World y of the seat's middle.
 * @param is_beside - True when the sitter faces the table from its west or east side.
 * @returns The offset.
 */
export function compute_seat_shift(
  top: TableTop,
  x: number,
  y: number,
  is_beside: boolean,
): SeatShift {
  const towards = is_beside ? top.centreX - x : top.centreY - y;
  const aside = is_beside ? top.centreY - y : top.centreX - x;
  const half_across = is_beside ? top.halfWidth : top.halfDepth;
  const half_along = is_beside ? top.halfDepth : top.halfWidth;
  const is_round = top.shape === "ellipse";
  // A round edge curves away from a seat off its middle, so that seat also moves sideways.
  const lean = is_round ? Math.sign(aside) * Math.min(MAX_LEAN, Math.abs(aside)) : 0;
  const share = Math.min(1, Math.abs(aside - lean) / half_along);
  const edge = is_round ? half_across * Math.sqrt(1 - share * share) : half_across;
  const gap = Math.abs(towards) - edge;
  const pull = Math.sign(towards) * Math.max(0, Math.min(MAX_PULL, gap - SITTING_REACH));
  if (pull === 0) return NO_SHIFT;
  return is_beside ? { x: pull, y: lean } : { x: lean, y: pull };
}

/**
 * Works out where a cleaner stands to wipe a table: beside the seat rather than behind it, and
 * close enough for the cloth to reach the top.
 *
 * @param top - The table's top.
 * @param x - World x of the middle of the cleaner's tile.
 * @param y - World y of the middle of the cleaner's tile.
 * @param is_beside - True when they face the table from its west or east side.
 * @returns The offset.
 */
export function compute_wiping_shift(
  top: TableTop,
  x: number,
  y: number,
  is_beside: boolean,
): SeatShift {
  const pull = compute_seat_shift(top, x, y, is_beside);
  // Towards the table's middle, where there is table to wipe whatever its shape.
  const side = (is_beside ? top.centreY - y : top.centreX - x) < 0 ? -1 : 1;
  return is_beside ? { x: pull.x, y: side * WIPING_STEP } : { x: side * WIPING_STEP, y: pull.y };
}

/**
 * Works out the offset of every placed seat. A bench moves as one piece, by the smallest pull any
 * of its places asks for, and stays put when its places face different ways.
 *
 * @param context - The render context; its placed objects, visuals and catalog are read.
 * @param manifest - The packed manifest.
 * @returns The offsets by the seat object's ID; seats that stay put are left out.
 */
export function plan_seat_shifts(
  context: Pick<RenderContext, "snapshot" | "state" | "visuals" | "catalog">,
  manifest: ArtManifest,
): ReadonlyMap<string, SeatShift> {
  const places = new Map<string, SeatShift[]>();
  for (const { objectId, point } of getSeatLocations(context.state.objects, context.catalog)) {
    const definition_id = context.state.objects[objectId]?.definitionId ?? "";
    if (context.visuals[definition_id]?.category !== "seat") continue;
    const x = (point.x + 0.5) * TILE_SIZE;
    const y = (point.y + 0.5) * TILE_SIZE;
    const { top, faceX, faceY } = nearest_table_meal_anchor(context, x, y, (object, bounds) =>
      rendered_table_top(manifest, object, bounds),
    );
    if (!top) continue;
    const shift = compute_seat_shift(top, x, y, Math.abs(faceX - x) > Math.abs(faceY - y));
    places.set(objectId, [...(places.get(objectId) ?? []), shift]);
  }
  const shifts = new Map<string, SeatShift>();
  for (const [object_id, wanted] of places) {
    const shift = join_shifts(wanted);
    if (shift !== NO_SHIFT) shifts.set(object_id, shift);
  }
  return shifts;
}

/** Finds the one offset that suits every place on a seat. */
function join_shifts(wanted: readonly SeatShift[]): SeatShift {
  const [first, ...others] = wanted;
  if (!first) return NO_SHIFT;
  if (others.length === 0) return first;
  const smallest = (axis: "x" | "y") => {
    const values = wanted.map((shift) => shift[axis]);
    if (values.every((value) => value > 0)) return Math.min(...values);
    if (values.every((value) => value < 0)) return Math.max(...values);
    return 0;
  };
  const joined = { x: smallest("x"), y: smallest("y") };
  return joined.x === 0 && joined.y === 0 ? NO_SHIFT : joined;
}
