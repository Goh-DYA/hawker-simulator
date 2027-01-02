/**
 * Starts the rendered art: fetches the manifest and the pages the first picture needs, keeps
 * trying in the background when that fails, and finds the thumbnails the menus show.
 */
import { ART_MANIFEST_NAME } from "@/src/config/art";
import type { GameState, PlacedObject } from "@/src/game/core";

import { bare_name, guest_name, person_group, stall_group } from "./keys";
import { ArtLibrary, get_retry_delay, load_half_page, load_page, type PageLoader } from "./library";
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
/** Guests whose sprites load before the hall is shown. */
const FIRST_GUESTS = 4;

/** A stall in the hall: what it is and which side faces the viewer. */
export type OpeningStall = Pick<PlacedObject, "definitionId" | "rotation">;

/** What the opening picture shows. */
export interface OpeningHall {
  readonly stalls: readonly OpeningStall[];
  /** The number the simulation gives the next guest, which decides who walks in first. */
  readonly next_guest: GameState["nextCustomerSequence"];
}

/** What the art needs to know to load. */
export interface ArtSourceOptions {
  /** Folder the art is served from. */
  readonly base_url: string;
  /** Load every page at half size, for devices with little graphics memory. */
  readonly is_half_size: boolean;
  /** @returns The hall as it is now. */
  get_hall(): OpeningHall;
  /** Called once, when the hall can be drawn from the art. */
  on_ready(): void;
  /** Page loader, for tests. */
  readonly loader?: PageLoader;
}

/** Rendered art that is loading or has loaded. */
export interface ArtSource {
  /** @returns The library, once it holds everything the opening picture needs. */
  get_library(): ArtLibrary | undefined;
  /**
   * Starts loading, unless that has been done.
   *
   * @returns A promise that settles after the first try, whether or not it worked.
   */
  start(): Promise<void>;
  /** Gives up loading and lets go of what has been loaded. A stopped source cannot start again. */
  stop(): void;
}

/**
 * Sets up the rendered art without loading anything yet.
 *
 * @param options - Where the art is and who wants to hear about it.
 * @returns The source.
 */
export function create_art_source(options: ArtSourceOptions): ArtSource {
  const { base_url, is_half_size, get_hall, on_ready } = options;
  const loader = options.loader ?? (is_half_size ? load_half_page : load_page);
  const abort = new AbortController();
  let manifest: ArtManifest | undefined;
  let library: ArtLibrary | undefined;
  let is_ready = false;
  let first_try: Promise<void> | undefined;
  let retry: ReturnType<typeof setTimeout> | undefined;

  /** Loads what is still missing; a later try keeps whatever an earlier one brought in. */
  async function load_opening(): Promise<void> {
    manifest ??= await fetch_manifest(base_url, abort.signal);
    library ??= new ArtLibrary(manifest, base_url, { loader, page_scale: is_half_size ? 0.5 : 1 });
    await library.preload(get_opening_groups(manifest, get_hall()));
  }

  async function attempt(failures: number): Promise<void> {
    try {
      await load_opening();
    } catch (error) {
      if (abort.signal.aborted) return;
      if (failures === 0) {
        console.warn("[art] the rendered hall is unavailable and will be tried again", error);
      }
      retry = setTimeout(() => void attempt(failures + 1), get_retry_delay(failures + 1));
      return;
    }
    if (abort.signal.aborted) return;
    is_ready = true;
    on_ready();
  }

  return {
    get_library: () => (is_ready ? library : undefined),
    start: () => (first_try ??= attempt(0)),
    stop() {
      abort.abort();
      clearTimeout(retry);
      library?.detach();
    },
  };
}

/**
 * Fetches the manifest.
 *
 * @param base_url - Folder the art is served from.
 * @param signal - Aborts the request.
 * @returns The manifest.
 * @throws {Error} When the server does not answer with it.
 */
async function fetch_manifest(base_url: string, signal: AbortSignal): Promise<ArtManifest> {
  const response = await fetch(`${base_url}/${ART_MANIFEST_NAME}`, { signal });
  if (!response.ok) throw new Error(`The art manifest answered ${response.status}`);
  return (await response.json()) as ArtManifest;
}

/**
 * Lists the groups the opening picture shows.
 *
 * @param manifest - The packed manifest.
 * @param hall - The hall as it opens.
 * @returns The group names.
 */
export function get_opening_groups(
  manifest: ArtManifest,
  { stalls, next_guest }: OpeningHall,
): string[] {
  // A guest's number decides their looks, so the next faces through the gate are known.
  const first_guests = Array.from({ length: FIRST_GUESTS }, (_, index) =>
    guest_name(manifest, `customer-${next_guest + index}`),
  );
  const vendors = stalls.map(({ definitionId }) => bare_name(definitionId));
  const people = [...vendors, ...manifest.crew.slice(0, 1), ...first_guests];
  return [
    ...SHARED_GROUPS,
    ...stalls.map(({ definitionId, rotation }) => stall_group(definitionId, rotation)),
    ...people.map(person_group),
  ];
}

/**
 * Finds the thumbnail of a buildable item or stall.
 *
 * @param base_url - Folder the art is served from.
 * @param manifest - The packed manifest.
 * @param definition_id - The content ID.
 * @returns The image address, or undefined when the art has no picture of it.
 */
export function definition_thumbnail(
  base_url: string,
  manifest: ArtManifest,
  definition_id: string,
): string | undefined {
  const name = definition_id.startsWith("stall.") ? definition_id : bare_name(definition_id);
  return thumbnail_url(base_url, manifest, name);
}

/**
 * Finds the thumbnail of a dish as one of its variants serves it.
 *
 * @param base_url - Folder the art is served from.
 * @param manifest - The packed manifest, which knows the variants that look different.
 * @param dish_id - The dish.
 * @param variant_id - The variant, if any.
 * @returns The image address, or undefined when the art has no picture of it.
 */
export function dish_thumbnail(
  base_url: string,
  manifest: ArtManifest,
  dish_id: string,
  variant_id: string | undefined,
): string | undefined {
  const name = `dish.${bare_name(dish_id)}`;
  return (
    thumbnail_url(base_url, manifest, `${name}--${variant_id}`) ??
    thumbnail_url(base_url, manifest, name)
  );
}

/** Turns a thumbnail's name into its address. */
function thumbnail_url(base_url: string, manifest: ArtManifest, name: string): string | undefined {
  const file = manifest.thumbs[name];
  return file && `${base_url}/thumb/${file}`;
}
