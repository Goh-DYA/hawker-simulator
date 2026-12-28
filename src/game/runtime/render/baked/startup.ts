/**
 * Starts the rendered art: fetches the manifest and the pages the first picture needs, and names
 * the thumbnails the menus show.
 */
import { bare_name, guest_name } from "./keys";
import { ArtLibrary, type ImageLoader } from "./library";
import type { ArtManifest } from "./manifest";

/** Groups every hall needs. */
const SHARED_GROUPS = [
  "hall",
  "trees",
  "props",
  "person-shade",
  "furniture",
  "over",
  "dishes",
  "ground:hall",
  "ground:grass",
  "ground:asphalt",
  "ground:pavers",
];

/**
 * Loads the library and everything the opening view shows, then keeps filling it in the
 * background.
 *
 * @param base_url - Folder the art is served from.
 * @param stall_ids - Content IDs of the stalls standing in the hall.
 * @param loader - Image loader, for tests.
 * @returns The library, ready to draw the hall.
 * @throws {Error} When the manifest or one of the first pages cannot be loaded.
 */
export async function load_art(
  base_url: string,
  stall_ids: readonly string[],
  loader?: ImageLoader,
): Promise<ArtLibrary> {
  const response = await fetch(`${base_url}/atlas.json`);
  if (!response.ok) throw new Error(`The art manifest answered ${response.status}`);
  const manifest = (await response.json()) as ArtManifest;
  const library = new ArtLibrary(manifest, base_url, loader);
  const stalls = stall_ids.map(bare_name);
  // The simulation numbers its guests, so the first faces through the gate are known.
  const first_guests = Array.from({ length: 4 }, (_, index) =>
    guest_name(manifest, `customer-${index + 1}`),
  );
  await library.preload([
    ...SHARED_GROUPS,
    ...stalls.map((name) => `stall-${name}`),
    ...[...stalls, ...manifest.crew.slice(0, 1), ...first_guests].map((name) => `person-${name}`),
  ]);
  void library.load_rest();
  return library;
}

/**
 * Names the thumbnail of a buildable item or stall.
 *
 * @param base_url - Folder the art is served from.
 * @param definition_id - The content ID.
 * @returns The image address.
 */
export function definition_thumbnail(base_url: string, definition_id: string): string {
  const name = definition_id.startsWith("stall.") ? definition_id : bare_name(definition_id);
  return `${base_url}/thumb/${name}.webp`;
}

/**
 * Names the thumbnail of a dish as one of its variants serves it.
 *
 * @param base_url - Folder the art is served from.
 * @param library - The library, which knows the variants that look different.
 * @param dish_id - The dish.
 * @param variant_id - The variant, if any.
 * @returns The image address.
 */
export function dish_thumbnail(
  base_url: string,
  library: ArtLibrary,
  dish_id: string,
  variant_id: string | undefined,
): string {
  const name = bare_name(dish_id);
  const has_variant = variant_id !== undefined && library.has(`dish/${name}~${variant_id}.0`);
  return `${base_url}/thumb/dish.${name}${has_variant ? `--${variant_id}` : ""}.webp`;
}
