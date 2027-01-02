/**
 * Shared helpers for the rendered view's suites: the committed manifest, a texture manager and a
 * scene that remember what is on screen, and a harness that drives `BakedWorldView` with the real
 * content and art but no browser.
 */
import { readFileSync } from "node:fs";
import path from "node:path";

import { ART_MANIFEST_NAME } from "@/src/config/art";
import { createSnapshot, type GameState, type PlacedObject } from "@/src/game/core";
import { buildCatalog, effectiveCatalog } from "@/src/game/runtime/catalog";
import {
  ArtLibrary,
  type LibraryOptions,
  type PagePicture,
  type PageTextures,
} from "@/src/game/runtime/render/baked/library";
import type { ArtManifest } from "@/src/game/runtime/render/baked/manifest";
import { BakedWorldView } from "@/src/game/runtime/render/baked/world";
import type { OverlayContext } from "@/src/game/runtime/render/context";
import { LabelPool, type PoolText } from "@/src/game/runtime/render/labels";
import type { SlotImage } from "@/src/game/runtime/render/sprites";
import type { TextureStudio } from "@/src/game/runtime/render/textures";
import type { WorldSceneSurface } from "@/src/game/runtime/render/world";
import { create_fresh_session } from "@/src/game/runtime/world";

/** The committed art. */
export const ART_FOLDER = path.resolve("public/art");
/** The committed manifest. */
export const MANIFEST = JSON.parse(
  readFileSync(path.join(ART_FOLDER, ART_MANIFEST_NAME), "utf8"),
) as ArtManifest;

/** A page as large as the packed ones. */
export const PAGE = { width: 2048, height: 2048 } as PagePicture;

/** A texture manager that remembers its textures and the frames cut from them. */
export class FakeTextures implements PageTextures {
  readonly frames = new Map<string, Map<string, readonly number[]>>();

  exists(key: string): boolean {
    return this.frames.has(key);
  }

  addImage(key: string) {
    const frames = new Map<string, readonly number[]>();
    this.frames.set(key, frames);
    return {
      add: (name: string, _source: number, ...area: number[]) => frames.set(name, area),
    };
  }

  addCanvas(key: string) {
    return this.addImage(key);
  }

  remove(key: string): void {
    this.frames.delete(key);
  }
}

/** One image on screen, as its last setter calls left it. */
export interface ShownImage {
  key: string;
  frame: string | undefined;
  x: number;
  y: number;
  scale: number;
  angle: number;
  depth: number;
  alpha: number;
  is_flipped: boolean;
}

/** The status-effect textures the fake studio hands out start with this. */
const EFFECT_PREFIX = "effect:";

/** A scene whose images can be looked at, and which objects to anything Phaser would choke on. */
export class FakeScene {
  readonly images = new Set<ShownImage>();
  /** Centres of the circles drawn since the last `clear`, in order. */
  readonly circles: { x: number; y: number }[] = [];
  /** Top left corners of the outlines drawn since the last `clear`, in order. */
  readonly outlines: { x: number; y: number }[] = [];
  readonly labels: { text: string; x: number; y: number }[] = [];
  readonly surface: WorldSceneSurface;

  constructor() {
    const graphics = new Proxy(
      {},
      {
        get: (_target, method) => (x: number, y: number) => {
          if (method === "clear") this.circles.length = this.outlines.length = 0;
          if (method === "strokeRoundedRect") this.outlines.push({ x, y });
          if (method === "strokeCircle") this.circles.push({ x, y });
        },
      },
    );
    this.surface = {
      add: {
        image: (x: number, y: number, key: string, frame?: string) =>
          this.create_image(x, y, key, frame),
        graphics: () => graphics,
      },
    } as unknown as WorldSceneSurface;
  }

  /** @returns The images whose frame matches a pattern. */
  find(pattern: RegExp): ShownImage[] {
    return [...this.images].filter(({ frame }) => frame !== undefined && pattern.test(frame));
  }

  /** @returns Frames of images that show a texture which no longer exists. */
  find_orphans(textures: FakeTextures): string[] {
    return [...this.images]
      .filter(({ key }) => key.startsWith("art:") || key.startsWith("ground:"))
      .filter(({ key, frame }) => !textures.frames.get(key)?.has(frame ?? ""))
      .map(({ key, frame }) => `${key} ${frame}`);
  }

  private create_image(x: number, y: number, key: string, frame?: string): SlotImage {
    const shown: ShownImage = {
      ...{ key, frame, x, y },
      ...{ scale: 1, angle: 0, depth: 0, alpha: 1, is_flipped: false },
    };
    this.images.add(shown);
    const set = (change: Partial<ShownImage>) => {
      if (!this.images.has(shown)) throw new Error(`${shown.frame} was used after its end`);
      for (const [name, value] of Object.entries(change)) {
        if (typeof value === "number" && !Number.isFinite(value)) {
          throw new Error(`${shown.frame} got ${value} for its ${name}`);
        }
      }
      Object.assign(shown, change);
    };
    return {
      setTexture: (next_key, next_frame) => set({ key: next_key, frame: next_frame }),
      setFrame: (next) => set({ frame: next }),
      setPosition: (next_x, next_y) => set({ x: next_x, y: next_y }),
      setOrigin: () => undefined,
      setScale: (scale) => set({ scale }),
      setAngle: (angle) => set({ angle }),
      setDepth: (depth) => set({ depth }),
      setAlpha: (alpha) => set({ alpha }),
      setTint: () => undefined,
      clearTint: () => undefined,
      setBlendMode: () => undefined,
      setVisible: () => undefined,
      setFlipX: (is_flipped) => set({ is_flipped }),
      destroy: () => this.images.delete(shown),
    };
  }
}

/** A studio that hands out named effect textures and remembers the painted canvases. */
export function create_fake_studio() {
  const canvases = new Set<string>();
  const studio = {
    set_pixel_ratio: () => undefined,
    ensure: (spec: { effect?: string }) => ({
      ...{ key: `${EFFECT_PREFIX}${spec.effect}`, scale: 1, width: 64, height: 64 },
    }),
    release_all: () => undefined,
    paint_canvas: (key: string) => canvases.add(key),
    release_canvas: (key: string) => canvases.delete(key),
  } as unknown as TextureStudio;
  return { studio, canvases };
}

/** How a harness's render contexts differ from the plain one. */
export type ContextChanges = Partial<Omit<OverlayContext, "frame">> & {
  readonly is_reduced?: boolean;
  readonly is_high_contrast?: boolean;
};

/**
 * Builds the rendered view over a fresh centre with every page loaded.
 *
 * @param options - Library options that differ from the defaults.
 * @returns The view and everything it draws into.
 */
export async function create_harness(options: Partial<LibraryOptions> = {}) {
  const { catalog: authored, visuals } = buildCatalog();
  const session = create_fresh_session(authored, 7);
  const scene = new FakeScene();
  const textures = new FakeTextures();
  const { studio, canvases } = create_fake_studio();
  const art = new ArtLibrary(MANIFEST, "/art", { loader: async () => PAGE, ...options });
  art.attach(textures, () => undefined);
  await art.preload([
    ...Object.keys(MANIFEST.groups),
    ...Object.keys(MANIFEST.ground).map((name) => `ground:${name}`),
  ]);
  const labels = new LabelPool((x, y, text) => {
    scene.labels.push({ text, x, y });
    return new Proxy({}, { get: () => () => undefined }) as PoolText;
  });
  const view = new BakedWorldView(scene.surface, art, studio, labels);

  /** Builds the render context of a state. */
  function get_context(state: GameState, changes: ContextChanges = {}): OverlayContext {
    const { is_reduced = false, is_high_contrast = false, ...rest } = changes;
    const snapshot = createSnapshot(state);
    return {
      frame: {
        tick: snapshot.tick,
        qualityMode: "standard",
        isReducedMotion: is_reduced,
        isHighContrast: is_high_contrast,
      },
      snapshot,
      state,
      catalog: session.catalog,
      visuals,
      stallMenus: session.stallMenus,
      activeDishVariants: session.activeDishVariants,
      selectedObjectId: undefined,
      selectedCustomerId: undefined,
      isDebugOverlay: false,
      addLabel: () => undefined,
      effectiveCatalog: effectiveCatalog(state, session.catalog),
      buildTool: "select",
      selectedBuildId: undefined,
      hoverTile: { x: 5, y: 5 },
      isMapFocused: false,
      placementCandidate: () => undefined,
      ...rest,
    };
  }

  /** Draws a state as the scene does: one sync and one display frame. */
  function show(state: GameState, changes?: ContextChanges, fraction = 1): void {
    view.sync(get_context(state, changes));
    view.animate(fraction);
  }

  return { view, scene, textures, canvases, art, studio, session, get_context, show };
}

/**
 * Opens every stall of a centre.
 *
 * @param state - The centre.
 * @returns The same centre with its shutters up.
 */
export function open_stalls(state: GameState): GameState {
  const objects = Object.fromEntries(
    Object.entries(state.objects).map(([id, object]) => [id, { ...object, open: true }]),
  );
  return { ...state, objects };
}

/**
 * Adds placed objects to a centre without asking the build rules.
 *
 * @param state - The centre.
 * @param placed - The objects to add.
 * @returns The centre with them in it.
 */
export function add_objects(state: GameState, placed: readonly PlacedObject[]): GameState {
  return {
    ...state,
    objects: { ...state.objects, ...Object.fromEntries(placed.map((one) => [one.id, one])) },
  };
}
