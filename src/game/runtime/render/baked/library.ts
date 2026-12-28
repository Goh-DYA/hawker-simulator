/**
 * The library of rendered art: loads the manifest and the WebP pages, and hands the renderer
 * sprites by key.
 *
 * Pages load by group (one per stall, one per person, one for the furniture and so on). A sprite
 * asked for before its group has arrived starts the download and returns nothing; the library
 * reports each arrival so the view can draw again. Images are decoded off the main thread and only
 * become GPU textures once the scene attaches its texture manager.
 */
import { TILE_SIZE } from "../../world";
import type { ArtManifest, SpriteEntry } from "./manifest";

/** Loads one image; injected so tests need no browser. */
export type ImageLoader = (url: string) => Promise<HTMLImageElement>;

/** The part of Phaser's texture manager the library uses. */
export interface PageTextures {
  exists(key: string): boolean;
  addImage(key: string, source: HTMLImageElement): PageTexture | null;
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

/** How many pages download at once while the rest of the library fills in. */
const PARALLEL_DOWNLOADS = 4;
/** Side of a ground picture in tiles. */
export const GROUND_SPAN = 16;

/**
 * Loads an image and waits until it is decoded.
 *
 * @param url - The image address.
 * @returns The decoded image.
 */
export async function load_image(url: string): Promise<HTMLImageElement> {
  const image = new Image();
  image.decoding = "async";
  image.src = url;
  await image.decode();
  return image;
}

/**
 * Rendered sprites by key, loaded a group at a time.
 */
export class ArtLibrary {
  private readonly images = new Map<string, HTMLImageElement>();
  private readonly loads = new Map<string, Promise<void>>();
  private readonly ready = new Set<string>();
  private readonly group_by_sprite = new Map<string, string>();
  private readonly sprites = new Map<string, ArtSprite>();
  private readonly surfaces = new Map<
    string,
    { readonly texture: PageTexture; readonly tile: number; readonly frames: Set<string> }
  >();
  private textures: PageTextures | undefined;
  private listener: (() => void) | undefined;

  /**
   * @param manifest - The packed manifest.
   * @param base_url - Folder the art is served from, without a trailing slash.
   * @param loader - Image loader.
   */
  constructor(
    readonly manifest: ArtManifest,
    private readonly base_url: string,
    private readonly loader: ImageLoader = load_image,
  ) {
    for (const [group, { sprites }] of Object.entries(manifest.groups)) {
      for (const key of Object.keys(sprites)) this.group_by_sprite.set(key, group);
    }
  }

  /**
   * Gives the library somewhere to put its textures.
   *
   * @param textures - The scene's texture manager.
   * @param on_arrival - Called whenever another group becomes drawable.
   */
  attach(textures: PageTextures, on_arrival: () => void): void {
    this.textures = textures;
    this.listener = on_arrival;
    for (const group of this.ready) this.register(group);
  }

  /** Forgets the texture manager, when its scene is destroyed. */
  detach(): void {
    this.textures = undefined;
    this.listener = undefined;
    this.sprites.clear();
    this.surfaces.clear();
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
   * @param key - The sprite key, such as `placeable/green-stool@0`.
   * @returns The sprite, or undefined while it is loading or when it does not exist.
   */
  sprite(key: string): ArtSprite | undefined {
    const found = this.sprites.get(key);
    if (found) return found;
    const group = this.group_by_sprite.get(key);
    if (group && !this.ready.has(group)) this.load(group).catch(() => undefined);
    return undefined;
  }

  /**
   * Cuts a rectangle of whole tiles out of a ground picture.
   *
   * @param name - The surface name.
   * @param x - Left tile inside the picture, from 0 to {@link GROUND_SPAN}.
   * @param y - Top tile inside the picture.
   * @param width - Width in tiles.
   * @param height - Height in tiles.
   * @returns The piece's texture, frame and scale, or undefined while the picture is loading.
   */
  ground(
    name: string,
    x: number,
    y: number,
    width: number,
    height: number,
  ): { key: string; frame: string; scale: number } | undefined {
    const group = `ground:${name}`;
    const surface = this.surfaces.get(group);
    if (!surface) {
      if (this.manifest.ground[name]) this.load(group).catch(() => undefined);
      return undefined;
    }
    const { texture, tile, frames } = surface;
    const frame = `${x},${y},${width},${height}`;
    if (!frames.has(frame)) {
      texture.add(frame, 0, x * tile, y * tile, width * tile, height * tile);
      frames.add(frame);
    }
    return { key: group, frame, scale: TILE_SIZE / tile };
  }

  /**
   * Loads groups now, all at once.
   *
   * @param groups - Group names; unknown names are ignored.
   */
  async preload(groups: Iterable<string>): Promise<void> {
    await Promise.all([...new Set(groups)].map((group) => this.load(group)));
  }

  /** Loads everything else, a few pages at a time, so play never waits and works offline. */
  async load_rest(): Promise<void> {
    const waiting = Object.keys(this.manifest.groups).filter((group) => !this.ready.has(group));
    const workers = Array.from({ length: PARALLEL_DOWNLOADS }, async () => {
      for (let group = waiting.shift(); group; group = waiting.shift()) {
        await this.load(group).catch(() => undefined);
      }
    });
    await Promise.all(workers);
  }

  private load(group: string): Promise<void> {
    const running = this.loads.get(group);
    if (running) return running;
    const pages = this.pages_of(group);
    const job = Promise.all(
      pages.map(async (page) => {
        this.images.set(page, await this.loader(`${this.base_url}/pages/${page}`));
      }),
    ).then(
      () => {
        this.ready.add(group);
        this.register(group);
        this.listener?.();
      },
      (error: unknown) => {
        // Forget the failure so the next request tries again.
        this.loads.delete(group);
        throw error;
      },
    );
    this.loads.set(group, job);
    return job;
  }

  private pages_of(group: string): readonly string[] {
    if (group.startsWith("ground:")) {
      const page = this.manifest.ground[group.slice("ground:".length)];
      return page ? [page] : [];
    }
    return this.manifest.groups[group]?.pages ?? [];
  }

  private register(group: string): void {
    const { textures } = this;
    if (!textures) return;
    const pages = this.pages_of(group);
    if (group.startsWith("ground:")) {
      const image = this.images.get(pages[0] ?? "");
      const texture =
        image && !textures.exists(group) ? textures.addImage(group, image) : undefined;
      if (image && texture) {
        this.surfaces.set(group, { texture, tile: image.width / GROUND_SPAN, frames: new Set() });
      }
      return;
    }
    const added = pages.map((page) => {
      const image = this.images.get(page);
      const key = `art:${page}`;
      if (!image || textures.exists(key)) return undefined;
      return textures.addImage(key, image) ?? undefined;
    });
    for (const [key, entry] of Object.entries(this.manifest.groups[group]?.sprites ?? {})) {
      const [page, x, y, width, height] = entry;
      added[page]?.add(key, 0, x, y, width, height);
      this.sprites.set(key, describe_sprite(key, entry, `art:${pages[page]}`));
    }
  }
}

/**
 * Turns a manifest entry into a drawable sprite.
 *
 * @param key - The sprite key, which is also its frame name.
 * @param entry - The manifest entry.
 * @param texture - The page's texture key.
 * @returns The sprite.
 */
function describe_sprite(key: string, entry: SpriteEntry, texture: string): ArtSprite {
  const [, , , width, height, world_x, world_y, ratio] = entry;
  return {
    key: texture,
    frame: key,
    x: world_x,
    y: world_y,
    scale: 1 / ratio,
    width: width / ratio,
    height: height / ratio,
  };
}
