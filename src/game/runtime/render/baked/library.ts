/**
 * The library of rendered art: loads the WebP pages and hands the renderer sprites by key.
 *
 * Pages load by group (one per stall, one per person, one for the furniture and so on), the first
 * time one of the group's sprites is asked for. Until a group has arrived its sprites are missing,
 * and the library reports each arrival so the view can draw again. All the art would fill several
 * hundred megabytes of graphics memory, so a stall or a person nobody has drawn for a while is
 * dropped and loaded again when needed. A group that fails to load is retried after a pause.
 */
import { TILE_SIZE } from "../../world";
import type { ArtManifest, SpriteEntry } from "./manifest";

/** A decoded page. */
export type PagePicture = HTMLImageElement | HTMLCanvasElement;

/** Loads one page; injected so tests need no browser. */
export type PageLoader = (url: string) => Promise<PagePicture>;

/** The part of Phaser's texture manager the library uses. */
export interface PageTextures {
  exists(key: string): boolean;
  addImage(key: string, source: HTMLImageElement): PageTexture | null;
  addCanvas(key: string, source: HTMLCanvasElement): PageTexture | null;
  remove(key: string): unknown;
}

/** The part of a Phaser texture the library uses. */
export interface PageTexture {
  add(name: string, source: number, x: number, y: number, width: number, height: number): unknown;
}

/** A sprite ready to draw. */
export interface ArtSprite {
  readonly key: string;
  readonly frame: string;
  /** World offset of the sprite's top-left corner from its anchor. */
  readonly x: number;
  readonly y: number;
  /** World pixels per page pixel. */
  readonly scale: number;
  /** World width of the sprite. */
  readonly width: number;
  /** World height of the sprite. */
  readonly height: number;
}

/** A piece of ground ready to draw. */
export interface GroundCut {
  readonly key: string;
  readonly frame: string;
  readonly scale: number;
}

/** How the library loads and keeps its pages. */
export interface LibraryOptions {
  /** Loads one page. */
  readonly loader: PageLoader;
  /** Size of the loaded pages compared with the files: 1, or 0.5 with {@link load_half_page}. */
  readonly page_scale: number;
  /** Reads a clock in milliseconds. */
  readonly now: () => number;
}

/** Side of a ground picture in tiles. */
export const GROUND_SPAN = 16;
/** Pause before the first retry of a group that failed to load; it doubles with every failure. */
export const FIRST_RETRY_MS = 2_000;
/** Longest pause between two tries. */
export const LONGEST_RETRY_MS = 60_000;
/** How long a stall or a person stays loaded after they were last drawn. */
export const KEEP_UNUSED_MS = 60_000;
/** Shortest gap between two searches for unused groups. */
const COLLECT_INTERVAL_MS = 1_000;
/** Start of the names of the ground pictures' groups. */
const GROUND_PREFIX = "ground:";

/**
 * Loads a page and waits until it is decoded.
 *
 * @param url - The image address.
 * @returns The decoded image.
 */
export async function load_page(url: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.decoding = "async";
  image.src = url;
  await image.decode();
  return image;
}

/**
 * Loads a page at half size, which takes a quarter of the graphics memory.
 *
 * @param url - The image address.
 * @returns A canvas holding the smaller picture.
 * @throws {Error} When the browser cannot give the canvas a drawing context.
 */
export async function load_half_page(url: string): Promise<HTMLCanvasElement> {
  const image = await load_page(url);
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(image.naturalWidth / 2));
  canvas.height = Math.max(1, Math.round(image.naturalHeight / 2));
  const context = canvas.getContext("2d");
  if (!context) throw new Error("This browser cannot resize the art");
  context.imageSmoothingQuality = "high";
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas;
}

/**
 * Works out how long to wait before the next try.
 *
 * @param failures - Failures in a row so far, from 1.
 * @returns The pause in milliseconds.
 */
export function get_retry_delay(failures: number): number {
  return Math.min(LONGEST_RETRY_MS, FIRST_RETRY_MS * 2 ** (failures - 1));
}

/** Pages that load together and what is known about them. */
interface Group {
  readonly name: string;
  readonly pages: readonly string[];
  /** The running download. */
  job?: Promise<void> | undefined;
  /** Downloaded pages that wait for a scene to turn them into textures. */
  pictures?: readonly PagePicture[] | undefined;
  /** Keys of the group's textures while it can be drawn. */
  textures: readonly string[];
  last_used: number;
  failures: number;
  retry_at: number;
}

/** A ground picture that can be cut into pieces. */
interface Surface {
  readonly texture: PageTexture;
  /** Pixels per tile. */
  readonly tile: number;
  readonly frames: Set<string>;
}

/**
 * Rendered sprites by key, loaded a group at a time.
 */
export class ArtLibrary {
  private readonly groups = new Map<string, Group>();
  private readonly group_by_sprite = new Map<string, Group>();
  private readonly sprites = new Map<string, ArtSprite>();
  private readonly surfaces = new Map<string, Surface>();
  private readonly options: LibraryOptions;
  private textures: PageTextures | undefined;
  private on_arrival: (() => void) | undefined;
  private collect_at = 0;

  /**
   * @param manifest - The packed manifest.
   * @param base_url - Folder the art is served from, without a trailing slash.
   * @param options - How to load and keep the pages; the browser's own ways when left out.
   */
  constructor(
    readonly manifest: ArtManifest,
    private readonly base_url: string,
    options: Partial<LibraryOptions> = {},
  ) {
    this.options = { loader: load_page, page_scale: 1, now: () => performance.now(), ...options };
    for (const [name, { pages, sprites }] of Object.entries(manifest.groups)) {
      const group = this.add_group(name, pages);
      for (const key of Object.keys(sprites)) this.group_by_sprite.set(key, group);
    }
    for (const [name, page] of Object.entries(manifest.ground)) {
      this.add_group(`${GROUND_PREFIX}${name}`, [page]);
    }
  }

  /**
   * Gives the library somewhere to put its textures. Attaching the same manager again only
   * replaces the callback.
   *
   * @param textures - The scene's texture manager.
   * @param on_arrival - Called whenever another group can be drawn.
   */
  attach(textures: PageTextures, on_arrival: () => void): void {
    this.textures = textures;
    this.on_arrival = on_arrival;
    for (const group of this.groups.values()) this.register(group);
  }

  /**
   * Takes every texture out of the scene again, when the scene goes or shows another look. The art
   * has to be loaded again before the library can draw.
   */
  detach(): void {
    const { textures } = this;
    for (const key of [...this.groups.values()].flatMap((group) => group.textures)) {
      if (textures?.exists(key)) textures.remove(key);
    }
    this.textures = undefined;
    this.on_arrival = undefined;
    this.sprites.clear();
    this.surfaces.clear();
    for (const group of this.groups.values()) group.textures = [];
  }

  /**
   * Tells whether the art has a sprite at all, loaded or not.
   *
   * @param key - The sprite key.
   * @returns True when it was packed.
   */
  has(key: string): boolean {
    return this.group_by_sprite.has(key);
  }

  /**
   * Finds a sprite, starting its download when it is not here yet.
   *
   * @param key - The sprite key, such as `placeable/stacking-stool@0`.
   * @returns The sprite, or undefined while it is loading or when it does not exist.
   */
  sprite(key: string): ArtSprite | undefined {
    const group = this.group_by_sprite.get(key);
    if (!group) return undefined;
    this.request(group);
    return this.sprites.get(key);
  }

  /**
   * Cuts a rectangle of whole tiles out of a ground picture.
   *
   * @param name - The surface name.
   * @param x - Left tile inside the picture, from 0 to {@link GROUND_SPAN}.
   * @param y - Top tile inside the picture.
   * @param width - Width in tiles.
   * @param height - Height in tiles.
   * @returns The piece, or undefined while the picture is loading or when it does not exist.
   */
  ground(name: string, x: number, y: number, width: number, height: number): GroundCut | undefined {
    const key = `${GROUND_PREFIX}${name}`;
    const group = this.groups.get(key);
    if (!group) return undefined;
    this.request(group);
    const surface = this.surfaces.get(key);
    if (!surface) return undefined;
    const { texture, tile, frames } = surface;
    const frame = `${x},${y},${width},${height}`;
    if (!frames.has(frame)) {
      texture.add(frame, 0, x * tile, y * tile, width * tile, height * tile);
      frames.add(frame);
    }
    return { key, frame, scale: TILE_SIZE / tile };
  }

  /**
   * Starts loading groups that are about to be needed, and keeps them loaded for a while.
   *
   * @param names - Group names; unknown names are ignored.
   */
  prepare(names: Iterable<string>): void {
    for (const name of names) {
      const group = this.groups.get(name);
      if (group) this.request(group);
    }
  }

  /**
   * Loads groups now, whether or not an earlier try has failed.
   *
   * @param names - Group names; unknown names are ignored.
   * @throws The first failure, once every group has either arrived or failed.
   */
  async preload(names: Iterable<string>): Promise<void> {
    const wanted = [...new Set(names)].flatMap((name) => this.groups.get(name) ?? []);
    const results = await Promise.allSettled(wanted.map((group) => this.load(group)));
    for (const result of results) if (result.status === "rejected") throw result.reason;
  }

  /**
   * Drops the stalls and people nobody has drawn for {@link KEEP_UNUSED_MS}. Call it between two
   * pictures, once every sprite on screen has been asked for.
   */
  collect_unused(): void {
    const { textures } = this;
    const now = this.options.now();
    if (!textures || now < this.collect_at) return;
    this.collect_at = now + COLLECT_INTERVAL_MS;
    for (const group of this.groups.values()) {
      if (group.textures.length === 0 || now - group.last_used < KEEP_UNUSED_MS) continue;
      if (!is_droppable(group.name)) continue;
      for (const key of Object.keys(this.manifest.groups[group.name]?.sprites ?? {})) {
        this.sprites.delete(key);
      }
      for (const key of group.textures) textures.remove(key);
      group.textures = [];
    }
  }

  private add_group(name: string, pages: readonly string[]): Group {
    const group: Group = { name, pages, textures: [], last_used: 0, failures: 0, retry_at: 0 };
    this.groups.set(name, group);
    return group;
  }

  /** Marks a group as in use and, unless it is here or on its way, starts its download. */
  private request(group: Group): void {
    const now = this.options.now();
    group.last_used = now;
    const is_here_or_coming = group.textures.length > 0 || group.pictures || group.job;
    if (is_here_or_coming || now < group.retry_at) return;
    // `load` has already logged the failure, and the next request after the pause tries again.
    this.load(group).catch(() => undefined);
  }

  private load(group: Group): Promise<void> {
    if (group.textures.length > 0 || group.pictures) return Promise.resolve();
    group.job ??= this.download(group).finally(() => {
      group.job = undefined;
    });
    return group.job;
  }

  private async download(group: Group): Promise<void> {
    const { loader, now } = this.options;
    try {
      group.pictures = await Promise.all(
        group.pages.map((page) => loader(`${this.base_url}/pages/${page}`)),
      );
    } catch (error) {
      group.failures += 1;
      group.retry_at = now() + get_retry_delay(group.failures);
      if (group.failures === 1) {
        console.warn(`[art] ${group.name} failed to load and will be tried again`, error);
      }
      throw error;
    }
    group.failures = 0;
    group.retry_at = 0;
    group.last_used = now();
    this.register(group);
    this.on_arrival?.();
  }

  /** Turns a group's downloaded pages into textures, after which the pages can be forgotten. */
  private register(group: Group): void {
    const { textures } = this;
    const { pictures } = group;
    if (!textures || !pictures) return;
    group.pictures = undefined;
    const is_ground = group.name.startsWith(GROUND_PREFIX);
    const keys = is_ground ? [group.name] : group.pages.map((page) => `art:${page}`);
    const added = pictures.map((picture, index) => add_page(textures, keys[index]!, picture));
    group.textures = keys;
    if (is_ground) {
      const [texture] = added;
      const [picture] = pictures;
      if (texture && picture) {
        const tile = picture.width / GROUND_SPAN;
        this.surfaces.set(group.name, { texture, tile, frames: new Set() });
      }
      return;
    }
    const { page_scale } = this.options;
    for (const [key, entry] of Object.entries(this.manifest.groups[group.name]?.sprites ?? {})) {
      const [page, x, y, width, height] = entry;
      const [left, top, across, down] = [x, y, width, height].map((side) => side * page_scale) as [
        number,
        number,
        number,
        number,
      ];
      added[page]?.add(key, 0, left, top, across, down);
      this.sprites.set(key, describe_sprite(key, entry, keys[page]!, page_scale));
    }
  }
}

/** Tells whether a group may be dropped while unused: one stall's or one person's sprites. */
function is_droppable(name: string): boolean {
  return name.startsWith("stall-") || (name.startsWith("person-") && name !== "person-shade");
}

/** Adds a page to the texture manager, replacing a leftover texture of the same name. */
function add_page(
  textures: PageTextures,
  key: string,
  picture: PagePicture,
): PageTexture | undefined {
  if (textures.exists(key)) textures.remove(key);
  const texture =
    "getContext" in picture ? textures.addCanvas(key, picture) : textures.addImage(key, picture);
  return texture ?? undefined;
}

/**
 * Turns a manifest entry into a drawable sprite.
 *
 * @param key - The sprite key, which is also its frame name.
 * @param entry - The manifest entry.
 * @param texture - The page's texture key.
 * @param page_scale - Size of the loaded page compared with the file.
 * @returns The sprite.
 */
function describe_sprite(
  key: string,
  entry: SpriteEntry,
  texture: string,
  page_scale: number,
): ArtSprite {
  const [, , , width, height, world_x, world_y, ratio] = entry;
  return {
    key: texture,
    frame: key,
    x: world_x,
    y: world_y,
    scale: 1 / (ratio * page_scale),
    width: width / ratio,
    height: height / ratio,
  };
}
