/**
 * The Phaser scene that hosts the hawker centre, and the game that runs it.
 *
 * Phaser is imported dynamically by the runtime root, so the scene class is built at run time
 * from the namespace it is handed (`create_scene_class`). The scene owns only presentation
 * state: the texture studio, the views of the current look (world, overlay and labels), the
 * drag-to-pan gesture, the frame clock and the last tick it drew. Everything about the game
 * itself comes through {@link SceneBindings}: the root steps the simulation, handles tiles and
 * keys, and builds the render context. Phaser is imported as a type only.
 */
import type Phaser from "phaser";

import { has_dev_query_flag, IS_PRODUCTION_BUILD } from "@/src/config/env";
import { tileToWorld, worldToTile, type GridMap, type GridPoint } from "@/src/game/core";

import type { RuntimeSettings } from "../types";
import { TILE_SIZE } from "../world";
import type { LabelSink, OverlayContext } from "./context";
import {
  get_rendered_label_scale,
  LABEL_STYLE,
  LabelPool,
  RENDERED_LABEL_STYLE,
} from "./labels";
import { OverlayView } from "./overlay";
import { LOWER_END_PIXEL_RATIO, STANDARD_PIXEL_RATIO, TextureStudio } from "./textures";
import { BakedWorldView } from "./baked/world";
import type { ArtLibrary } from "./baked/library";
import { get_fill_zoom } from "./baked/surround";
import { WorldView, type WorldSceneSurface } from "./world";

/** Longest frame delta fed to the simulation, so a stalled tab does not jump ahead. */
const MAX_FRAME_DELTA_MS = 250;
/** How far the camera may look past the painted hall, in world pixels. */
const CAMERA_MARGIN = 80;
/** How far the camera may look past the rendered hall, into its street, in world pixels. */
const BAKED_CAMERA_MARGIN = 190;
/** Smallest camera zoom reachable with the wheel or the zoom controls. */
const CAMERA_MIN_ZOOM = 0.48;
/** Largest camera zoom reachable with the wheel or the zoom controls. */
const CAMERA_MAX_ZOOM = 1.55;
/** The camera zoom when the scene is created. */
const CAMERA_INITIAL_ZOOM = 0.78;
/** The zoom change for one wheel notch. */
const CAMERA_WHEEL_ZOOM_STEP = 0.08;
/** The frame rate Phaser aims for. */
const TARGET_FPS = 60;
/** The frame-rate cap on the standard quality mode. */
export const STANDARD_FPS_LIMIT = 60;
/** The frame-rate cap on the lower-end quality mode. */
export const LOWER_END_FPS_LIMIT = 30;
/** The canvas colour behind the painted floor, the concrete apron tone. */
const BACKDROP_COLOUR = "#b9b4a6";

/** What the root exposes of the scene once it exists. */
export interface HawkerSceneHandle extends Phaser.Scene {
  /**
   * Redraws the world and the overlay.
   *
   * @param force - Redraw even when the simulation tick has not changed since the last draw.
   */
  render(force?: boolean): void;
  /**
   * Fits the camera bounds to the current map size.
   *
   * @param centre - Also centre the camera on the map.
   */
  syncWorldBounds(centre?: boolean): void;
  /**
   * Zooms the camera within its limits.
   *
   * @param delta - Change of the zoom; positive moves closer.
   */
  zoom_by(delta: number): void;
  /**
   * Paints a texture and returns it as a PNG data URL, for interface thumbnails.
   *
   * @param spec - The paint spec.
   * @returns The data URL, or undefined before the studio exists.
   */
  previewDataUrl(spec: Parameters<TextureStudio["data_url"]>[0]): string | undefined;
}

/** Most canvas pixels drawn per CSS pixel; beyond this a denser screen gains nothing visible. */
const MAX_RENDER_SCALE = 2;

/**
 * Decides how many canvas pixels to draw per CSS pixel: the screen's own density on the standard
 * quality mode, so the art is sharp on phones and high-density screens, and one on lower-end.
 *
 * @param settings - The player's settings; only the quality mode is read.
 * @returns The scale, from 1 to {@link MAX_RENDER_SCALE}.
 */
export function get_render_scale(settings: Pick<RuntimeSettings, "quality">): number {
  const density = typeof devicePixelRatio === "number" ? devicePixelRatio : 1;
  return settings.quality === "standard" ? Math.min(MAX_RENDER_SCALE, Math.max(1, density)) : 1;
}

/** What draws one look of the hall, built together and replaced together. */
interface SceneViews {
  /** The rendered art the hall is drawn from; undefined when the painters draw it. */
  readonly art: ArtLibrary | undefined;
  readonly world: WorldView | BakedWorldView;
  readonly overlay: OverlayView;
  readonly labels: LabelPool;
}

/** The root's side of the scene: the game state and actions the scene delegates to. */
export interface SceneBindings {
  /** The game's host element: focused on pointer down, and keys count only while focus is inside. */
  readonly parent: HTMLElement;
  /** The `performance.now()` reading taken when the runtime was created, the first frame origin. */
  readonly initialFrameAt: number;
  /** @returns The current map, for pointer and cursor tile conversion and the camera bounds. */
  getMap(): GridMap;
  /** @returns The tile under the pointer or keyboard cursor. */
  getHoverTile(): GridPoint;
  /**
   * Moves the pointer or keyboard cursor tile.
   *
   * @param point - The new hover tile.
   */
  setHoverTile(point: GridPoint): void;
  /**
   * Applies the current tool to a tile, as a click or Enter does.
   *
   * @param point - The tile that was chosen.
   */
  handleTile(point: GridPoint): void;
  /**
   * Handles a key press that reached the game area.
   *
   * @param key - The pressed key, lowercased.
   */
  handleKey(key: string): void;
  /**
   * Advances the simulation by one frame.
   *
   * @param frameDeltaMs - The capped real time since the previous frame.
   * @param now - The frame's `performance.now()` reading.
   * @returns The simulation tick after the frame.
   */
  advanceFrame(frameDeltaMs: number, now: number): number;
  /**
   * Builds the context for one render.
   *
   * @param addLabel - Places a world label through the scene.
   * @returns The render context, extended with the build interaction state for the overlay.
   */
  getRenderContext(addLabel: LabelSink): OverlayContext;
  /** @returns How far real time is between the last simulation step and the next, from 0 to 1. */
  getStepFraction(): number;
  /**
   * @returns The rendered art to draw the hall from now, or undefined for the canvas painters: while
   * the art is loading, when it is unavailable and in the high-contrast view.
   */
  getArt(): ArtLibrary | undefined;
  /**
   * Pushes a HUD snapshot.
   *
   * @param force - Push even when the HUD interval has not elapsed.
   */
  emitHud(force?: boolean): void;
  /**
   * Called first in the scene's `create()`, so the root can reach the scene.
   *
   * @param scene - The scene being created.
   */
  onCreated(scene: HawkerSceneHandle): void;
}

/**
 * Builds the hawker centre scene class on the given Phaser namespace.
 *
 * @param phaser - The dynamically imported Phaser namespace.
 * @param bindings - The root's state and actions the scene delegates to.
 * @param settings - The player's settings; the quality mode picks the initial texture scale.
 * @returns The scene class (scene key `hawker-centre`), for the game config.
 */
export function create_scene_class(
  phaser: typeof Phaser,
  bindings: SceneBindings,
  settings: Pick<RuntimeSettings, "quality">,
): new () => HawkerSceneHandle {
  const render_scale = get_render_scale(settings);
  return class HawkerScene extends phaser.Scene {
    private studio?: TextureStudio;
    private views?: SceneViews;
    private is_following_size = false;
    private dragged = false;
    private dragOrigin = { x: 0, y: 0 };
    private cameraOrigin = { x: 0, y: 0 };
    private lastFrameAt = bindings.initialFrameAt;
    private lastRenderTick = -1;

    constructor() {
      super({ key: "hawker-centre" });
    }

    create() {
      bindings.onCreated(this);
      this.studio = new TextureStudio(
        this.textures,
        settings.quality === "standard" ? STANDARD_PIXEL_RATIO : LOWER_END_PIXEL_RATIO,
      );
      this.views = this.create_views(this.studio);
      // The leading constant lets Vite drop this developer-only hook from production builds.
      if (!IS_PRODUCTION_BUILD && has_dev_query_flag("debug")) {
        (globalThis as { __hawkerScene?: unknown }).__hawkerScene = this;
      }
      this.syncWorldBounds(true);
      this.cameras.main.setZoom(CAMERA_INITIAL_ZOOM * render_scale);
      if (this.views.art) this.syncWorldBounds(true);
      this.input.on("pointermove", (pointer: Phaser.Input.Pointer) => {
        const camera = this.cameras.main;
        const worldPoint = camera.getWorldPoint(pointer.x, pointer.y);
        bindings.setHoverTile(worldToTile(bindings.getMap(), worldPoint));
        if (pointer.isDown) {
          const distance = Math.hypot(pointer.x - this.dragOrigin.x, pointer.y - this.dragOrigin.y);
          if (distance > 6 * render_scale) this.dragged = true;
          if (this.dragged) {
            camera.scrollX = this.cameraOrigin.x - (pointer.x - this.dragOrigin.x) / camera.zoom;
            camera.scrollY = this.cameraOrigin.y - (pointer.y - this.dragOrigin.y) / camera.zoom;
          }
        }
        this.render(true);
      });
      this.input.on("pointerdown", (pointer: Phaser.Input.Pointer) => {
        bindings.parent.focus();
        this.dragged = false;
        this.dragOrigin = { x: pointer.x, y: pointer.y };
        this.cameraOrigin = { x: this.cameras.main.scrollX, y: this.cameras.main.scrollY };
      });
      this.input.on("pointerup", (pointer: Phaser.Input.Pointer) => {
        if (this.dragged) return;
        const point = this.cameras.main.getWorldPoint(pointer.x, pointer.y);
        bindings.handleTile(worldToTile(bindings.getMap(), point));
      });
      this.input.on(
        "wheel",
        (
          _pointer: Phaser.Input.Pointer,
          _objects: unknown[],
          _deltaX: number,
          deltaY: number,
        ) => {
          this.zoom_by(-Math.sign(deltaY) * CAMERA_WHEEL_ZOOM_STEP);
        },
      );
      this.input.keyboard?.on("keydown", (event: KeyboardEvent) => {
        const target = event.target;
        if (
          target instanceof HTMLInputElement ||
          target instanceof HTMLTextAreaElement ||
          target instanceof HTMLSelectElement ||
          !bindings.parent.contains(document.activeElement)
        ) {
          return;
        }
        const key = event.key.toLocaleLowerCase();
        if (["arrowup", "arrowdown", "arrowleft", "arrowright", " "].includes(key)) {
          event.preventDefault();
        }
        const movedCursor = key.startsWith("arrow");
        bindings.handleKey(key);
        if (movedCursor) this.followBuildCursor();
        this.render(true);
      });
      // The cursor shows while the game area has the keyboard, also when the game is paused.
      const refresh = () => this.render(true);
      for (const type of ["focusin", "focusout"]) bindings.parent.addEventListener(type, refresh);
      this.events.once("shutdown", () => {
        for (const type of ["focusin", "focusout"]) {
          bindings.parent.removeEventListener(type, refresh);
        }
      });
      this.render(true);
      bindings.emitHud(true);
    }

    /** Builds the views for the look wanted now: rendered art, or the painters without it. */
    create_views(studio: TextureStudio): SceneViews {
      const art = bindings.getArt();
      const label_style = art ? RENDERED_LABEL_STYLE : LABEL_STYLE;
      const labels = new LabelPool((x, y, text, colourValue) =>
        this.add.text(x, y, text, { ...label_style, color: colourValue }),
      );
      const surface: WorldSceneSurface = {
        add: {
          image: (x: number, y: number, key: string, frame?: string) => this.add.image(x, y, key, frame),
          graphics: () => this.add.graphics(),
        },
      };
      if (art) {
        art.attach(this.textures, () => this.render(true));
        this.follow_size();
      }
      if (!art) {
        const world = new WorldView(surface, studio, labels);
        return { art, world, overlay: new OverlayView(surface, studio), labels };
      }
      const world = new BakedWorldView(surface, art, studio, labels);
      const get_seat_shift = (object_id: string) => world.get_seat_shift(object_id);
      const overlay = new OverlayView(surface, studio, { art, get_seat_shift });
      return { art, world, overlay, labels };
    }

    /** Keeps the rendered scenery filling the window when its size changes. */
    follow_size() {
      if (this.is_following_size) return;
      this.is_following_size = true;
      const refit = () => this.syncWorldBounds();
      this.scale.on("resize", refit);
      this.events.once("shutdown", () => this.scale.off("resize", refit));
    }

    zoom_by(delta: number) {
      this.set_zoom(this.cameras.main.zoom / render_scale + delta);
      // The labels over rendered art change size with the zoom.
      if (this.views?.art) this.render(true);
    }

    /** Sets the zoom within its limits, and never so far out that the scenery's edge shows. */
    set_zoom(zoom: number) {
      const camera = this.cameras.main;
      const is_rendered = this.views?.art !== undefined;
      const fill = is_rendered
        ? get_fill_zoom(bindings.getMap(), camera.width / render_scale, camera.height / render_scale)
        : 0;
      const smallest = Math.min(Math.max(CAMERA_MIN_ZOOM, fill), CAMERA_MAX_ZOOM);
      camera.setZoom(phaser.Math.Clamp(zoom, smallest, CAMERA_MAX_ZOOM) * render_scale);
      if (is_rendered) this.set_bounds();
    }

    syncWorldBounds(centre = false) {
      const camera = this.cameras.main;
      // A hall that has shrunk may need a closer zoom to keep the scenery's edge out of sight.
      if (this.views?.art) this.set_zoom(camera.zoom / render_scale);
      else this.set_bounds();
      const { width, height } = bindings.getMap();
      if (centre) camera.centerOn((width * TILE_SIZE) / 2, (height * TILE_SIZE) / 2);
    }

    /** Fits the camera bounds to the map at the current zoom. */
    set_bounds() {
      const camera = this.cameras.main;
      const map = bindings.getMap();
      const worldWidth = map.width * TILE_SIZE;
      const worldHeight = map.height * TILE_SIZE;
      let margin_x = CAMERA_MARGIN;
      let margin_y = CAMERA_MARGIN;
      if (this.views?.art) {
        // A window wider than the hall and its margin gets more margin, so the hall stays centred.
        margin_x = Math.max(BAKED_CAMERA_MARGIN, (camera.width / camera.zoom - worldWidth) / 2);
        margin_y = Math.max(BAKED_CAMERA_MARGIN, (camera.height / camera.zoom - worldHeight) / 2);
      }
      camera.setBounds(-margin_x, -margin_y, worldWidth + margin_x * 2, worldHeight + margin_y * 2);
    }

    followBuildCursor() {
      const point = tileToWorld(bindings.getMap(), bindings.getHoverTile());
      const view = this.cameras.main.worldView;
      const margin = TILE_SIZE * 1.5;
      if (
        point.x < view.left + margin ||
        point.x > view.right - margin ||
        point.y < view.top + margin ||
        point.y > view.bottom - margin
      ) {
        this.cameras.main.centerOn(point.x, point.y);
      }
    }

    override update(_time: number, delta: number) {
      const now = performance.now();
      const frameDelta = Math.min(MAX_FRAME_DELTA_MS, delta || now - this.lastFrameAt);
      this.lastFrameAt = now;
      const tick = bindings.advanceFrame(frameDelta, now);
      if (tick !== this.lastRenderTick) this.render();
      // A new step has only been synced so far; its moving parts are drawn here, once per frame.
      const world = this.views?.world;
      if (world instanceof BakedWorldView) world.animate(bindings.getStepFraction());
      bindings.emitHud();
    }

    render(force = false) {
      if (!this.studio || !this.views) return;
      const context = bindings.getRenderContext((x, y, text, colourValue) =>
        this.views?.labels.place(x, y, text, colourValue),
      );
      if (!force && context.snapshot.tick === this.lastRenderTick) return;
      this.lastRenderTick = context.snapshot.tick;
      if (bindings.getArt() !== this.views.art) {
        const { art, world, overlay, labels } = this.views;
        world.destroy();
        overlay.destroy();
        labels.destroy();
        art?.detach();
        this.views = this.create_views(this.studio);
        this.syncWorldBounds();
      }
      const { art, world, overlay, labels } = this.views;
      const zoom = this.cameras.main.zoom / render_scale;
      labels.begin(art ? get_rendered_label_scale(zoom) : 1);
      world.sync(context);
      overlay.draw(context);
      labels.end();
    }

    previewDataUrl(spec: Parameters<TextureStudio["data_url"]>[0]) {
      return this.studio?.data_url(spec);
    }
  };
}

/**
 * Constructs the Phaser game that runs the scene in the host element, with the renderer and frame
 * rate chosen by the quality setting.
 *
 * @param phaser - The dynamically imported Phaser namespace.
 * @param parent - The host element the canvas goes in, which also receives keyboard input.
 * @param settings - The player's settings; only the quality mode is read.
 * @param scene_class - The scene class from {@link create_scene_class}.
 * @returns The game, which boots the scene on its own schedule.
 */
export function create_game(
  phaser: typeof Phaser,
  parent: HTMLElement,
  settings: RuntimeSettings,
  scene_class: new () => HawkerSceneHandle,
): Phaser.Game {
  const render_scale = get_render_scale(settings);
  const game = new phaser.Game({
    type: phaser.AUTO,
    parent,
    backgroundColor: BACKDROP_COLOUR,
    transparent: false,
    render: {
      antialias: true,
      pixelArt: false,
      roundPixels: false,
      mipmapFilter: "LINEAR_MIPMAP_LINEAR",
      // Phaser picks a batch's texture by comparing an interpolated number exactly, so parts of a
      // turning sprite (fan blades) can vanish. One texture per batch leaves nothing to compare.
      maxTextures: 1,
      powerPreference: settings.quality === "standard" ? "high-performance" : "low-power",
    },
    scale:
      render_scale === 1
        ? {
            mode: phaser.Scale.RESIZE,
            width: parent.clientWidth,
            height: parent.clientHeight,
            autoCenter: phaser.Scale.CENTER_BOTH,
          }
        : {
            // Phaser's own resize mode always draws at CSS resolution, so size the canvas by hand.
            mode: phaser.Scale.NONE,
            width: parent.clientWidth * render_scale,
            height: parent.clientHeight * render_scale,
            zoom: 1 / render_scale,
          },
    fps: {
      target: TARGET_FPS,
      limit: settings.quality === "standard" ? STANDARD_FPS_LIMIT : LOWER_END_FPS_LIMIT,
      forceSetTimeOut: false,
    },
    scene: scene_class,
    input: {
      keyboard: { target: parent },
      mouse: { preventDefaultWheel: true },
    },
    audio: { noAudio: true },
  });
  if (render_scale !== 1) {
    const observer = new ResizeObserver(() => {
      if (parent.clientWidth === 0 || parent.clientHeight === 0) return;
      game.scale.resize(parent.clientWidth * render_scale, parent.clientHeight * render_scale);
    });
    observer.observe(parent);
    game.events.once("destroy", () => observer.disconnect());
  }
  return game;
}
