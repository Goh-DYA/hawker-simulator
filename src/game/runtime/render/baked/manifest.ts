/**
 * The shape of `public/art/atlas.<hash>.json`, which `tools/bake/pack.py` writes: where every rendered
 * sprite sits in the WebP pages, and the facts about the models the renderer needs. Distances are
 * in world pixels (48 per tile), measured from the middle of an object's footprint with y down.
 */

/** A sprite: page index, x, y, width and height in the page, world x and y of its corner, ratio. */
export type SpriteEntry = readonly [
  page: number,
  x: number,
  y: number,
  width: number,
  height: number,
  world_x: number,
  world_y: number,
  ratio: number,
];

/** Sprites that load together. */
export interface ArtGroup {
  readonly pages: readonly string[];
  readonly sprites: Readonly<Record<string, SpriteEntry>>;
}

/** Where a sprite sorts: on the floor, against the wall behind it, or above people. */
export type SortBand = "floor" | "north" | "over";

/** What the renderer needs to know about a placeable's model. */
export interface PlaceableFacts {
  /** How many of the four rotations were rendered; the rest repeat them. */
  readonly spins: number;
  readonly band: SortBand;
  /** Number of motion frames, when it moves. */
  readonly frames?: number;
  /** Table top: shape, half width, half depth, height on screen. */
  readonly top?: readonly [
    shape: "round" | "rect",
    half_width: number,
    half_depth: number,
    lift: number,
  ];
  /** Height on screen of the hub that turning blades hang from. */
  readonly hub?: number;
  /** Height on screen of a clock face's middle, and the face's radius. */
  readonly clock?: readonly [lift: number, radius: number];
  /** Radius of the pool of light a lamp throws. */
  readonly light?: number;
}

/** Where things go in a stall, for one rotation. */
export interface KitchenFacts {
  readonly vendor: readonly [x: number, y: number];
  readonly slots: readonly (readonly [x: number, y: number])[];
}

/** The whole manifest. */
export interface ArtManifest {
  readonly groups: Readonly<Record<string, ArtGroup>>;
  readonly ground: Readonly<Record<string, string>>;
  /** Catalogue pictures in the `thumb` folder, by item, `stall.<name>` or `dish.<name>[--<variant>]`. */
  readonly thumbs: Readonly<Record<string, string>>;
  readonly placeables: Readonly<Record<string, PlaceableFacts>>;
  readonly stalls: Readonly<Record<string, readonly KitchenFacts[]>>;
  /**
   * Each walking person's tray position (distance in front of the feet and height on screen) and
   * the ground one full walking cycle of theirs covers, in tiles.
   */
  readonly trays: Readonly<Record<string, readonly [forward: number, lift: number, cycle: number]>>;
  readonly guests: readonly string[];
  readonly crew: readonly string[];
}
