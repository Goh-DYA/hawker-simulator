/**
 * Names of the rendered sprites: how content IDs, rotations and poses map to manifest keys, and
 * which rendered person plays a guest. Pure helpers shared by the view, the placement ghost, the
 * start-up preload and the thumbnails.
 */
import type { Rotation } from "@/src/game/core";

import type { Facing } from "../../art/specs";
import { stableVisualHash } from "../../visuals/palette";
import type { ArtManifest } from "./manifest";

/**
 * Drops the namespace from a content ID.
 *
 * @param content_id - An ID such as `item.green-stool`.
 * @returns The bare name, such as `green-stool`.
 */
export function bare_name(content_id: string): string {
  return content_id.slice(content_id.indexOf(".") + 1);
}

/**
 * Names a placeable's sprite.
 *
 * @param manifest - The art manifest, which knows how many rotations were rendered.
 * @param definition_id - The placeable content ID.
 * @param rotation - The placement rotation.
 * @returns The key, without a layer or frame suffix.
 */
export function placeable_key(
  manifest: ArtManifest,
  definition_id: string,
  rotation: Rotation,
): string {
  const name = bare_name(definition_id);
  const spins = manifest.placeables[name]?.spins ?? 1;
  return `placeable/${name}@${((rotation / 90) % spins) * 90}`;
}

/**
 * Names a stall's sprite.
 *
 * @param definition_id - The stall content ID.
 * @param rotation - The placement rotation.
 * @param layer - Empty for the whole stall, or one of its layers.
 * @returns The key.
 */
export function stall_key(
  definition_id: string,
  rotation: Rotation,
  layer: "" | ".front" | ".glow" | ".shut" = "",
): string {
  return `stall/${bare_name(definition_id)}@${rotation}${layer}`;
}

/**
 * Names a dish's sprite.
 *
 * @param dish_id - The dish content ID.
 * @param variant_id - The recipe variant served, if any.
 * @param eaten - 0 for a full plate, 1 for half eaten, 2 for nearly finished.
 * @param has - Tells whether a key was rendered.
 * @returns The variant's key, or the plain dish's when the variant looks the same.
 */
export function dish_key(
  dish_id: string,
  variant_id: string | undefined,
  eaten: 0 | 1 | 2,
  has: (key: string) => boolean,
): string {
  const name = bare_name(dish_id);
  const variant = `dish/${name}~${variant_id}.${eaten}`;
  return variant_id && has(variant) ? variant : `dish/${name}.${eaten}`;
}

/**
 * Names a person's sprite.
 *
 * @param person - The rendered person.
 * @param facing - The way they face.
 * @param pose - The pose name.
 * @returns The key.
 */
export function person_key(person: string, facing: Facing, pose: string): string {
  return `person/${person}/${facing}-${pose}`;
}

/**
 * Names the group of pages one side of a stall loads with.
 *
 * @param definition_id - The stall content ID.
 * @param rotation - The way the stall is turned.
 * @returns The group name.
 */
export function stall_group(definition_id: string, rotation: Rotation): string {
  return `stall-${bare_name(definition_id)}-${rotation}`;
}

/**
 * Names the group of pages a person's sprites load with.
 *
 * @param person - The rendered person.
 * @returns The group name.
 */
export function person_group(person: string): string {
  return `person-${person}`;
}

/** How far along the cast each new guest is from the last; sharing no factor with its size. */
const CAST_STRIDE = 7;

/**
 * Chooses which rendered person a guest is. It depends on the guest's ID alone, so looks never
 * say anything about a persona or a health condition.
 *
 * Guests are numbered as they arrive, so the choice walks the cast in even strides: everyone in
 * the cast comes in once before anyone comes in again, and lookalikes are rarely in sight of each
 * other. A hash would often seat the same person twice at one table.
 *
 * @param manifest - The art manifest, which lists the guests.
 * @param customer_id - The guest.
 * @returns The rendered person's name.
 */
export function guest_name(manifest: ArtManifest, customer_id: string): string {
  const { guests } = manifest;
  const number = /(\d+)$/.exec(customer_id)?.[1];
  const place = number ? Number(number) * CAST_STRIDE : stableVisualHash(customer_id);
  return guests[place % guests.length] ?? "wei";
}
