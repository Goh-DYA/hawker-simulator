/**
 * Thumbnails for the HUD: what to ask the runtime for, and how to show it.
 *
 * The runtime controller finds the picture of a buildable definition or a dish serving
 * (`renderPreview` and `renderDishPreview`): the address of a rendered file, or a PNG data URL
 * from the canvas painters. The UI never imports render or art code. `collect_preview_requests`
 * lists the thumbnails the open panel shows, `preview_key` names each one in the cache that
 * `usePaintedPreviews` (in `hooks.ts`) fills, and `PaintedPreview` shows one as a decorative
 * image. A surface keeps its glyph or CSS preview while its thumbnail is missing or fails to load.
 */
import { useState, type ReactNode } from "react";

import { DISHES, STALLS, type PlaceableDefinition } from "@/src/content";
import type { RuntimeNutritionFamilySummary } from "@/src/game/runtime/types";
import type { Panel } from "./display";

/** A thumbnail the runtime can find: a placeable or stall definition, or a dish in one variant. */
export type PreviewRequest =
  | { readonly kind: "definition"; readonly id: string }
  | { readonly kind: "dish"; readonly id: string; readonly variantId?: string };

/**
 * Image addresses of thumbnails, keyed by {@link preview_key}. An empty string marks a thumbnail
 * that could not be painted, which keeps its fallback.
 */
export type PreviewUrls = Readonly<Record<string, string>>;

/** The empty thumbnail cache. */
export const NO_PREVIEWS: PreviewUrls = Object.freeze({});

/** What the open panel shows, which decides the thumbnails worth painting. */
export interface PreviewView {
  /** The open management panel. */
  readonly panel: Panel;
  /** The placeables the Build catalogue shows after its search and category filter. */
  readonly visiblePlaceables: readonly PlaceableDefinition[];
  /** The stall whose menu the Dishes panel shows. */
  readonly menuStallId: string;
  /** The dish variant families, whose active variants the Dishes panel shows. */
  readonly nutritionFamilies: readonly RuntimeNutritionFamilySummary[];
  /** The family open in the Variant Lab, if any. */
  readonly variantLabFamily: RuntimeNutritionFamilySummary | undefined;
  /** The build item the selection card describes, if any. */
  readonly selectedId: string | undefined;
}

/**
 * Name a thumbnail in the cache.
 *
 * Content IDs are namespaced (`item.`, `stall.`, `dish.`), so a definition is keyed by its ID
 * and a dish by its ID plus the variant it is painted in.
 *
 * @param request - The thumbnail.
 * @returns Its cache key.
 */
export function preview_key(request: PreviewRequest): string {
  if (request.kind === "dish" && request.variantId) return `${request.id}@${request.variantId}`;
  return request.id;
}

/**
 * List the thumbnails the open panel, the Variant Lab and the selection card show.
 *
 * Only what is on screen is requested, so opening the Build catalogue paints its cards and the
 * Dishes panel paints one stall's menu in the variants it serves.
 *
 * @param view - The open panel and the content it shows.
 * @returns The thumbnail requests, without duplicates, in display order.
 */
export function collect_preview_requests(view: PreviewView): PreviewRequest[] {
  const requests: PreviewRequest[] = [];
  if (view.panel === "build") {
    for (const item of view.visiblePlaceables) requests.push({ kind: "definition", id: item.id });
  } else if (view.panel === "stalls") {
    for (const stall of STALLS) requests.push({ kind: "definition", id: stall.id });
  } else if (view.panel === "dishes") {
    for (const dish of DISHES) {
      if (!dish.stallIds.includes(view.menuStallId)) continue;
      const family = view.nutritionFamilies.find((candidate) => candidate.dishId === dish.id);
      const active = family?.variants.find((variant) => variant.id === family.activeVariantId);
      requests.push({ kind: "dish", id: dish.id, variantId: active?.id });
    }
  }
  const lab_family = view.variantLabFamily;
  if (lab_family) {
    for (const variant of lab_family.variants) {
      requests.push({ kind: "dish", id: lab_family.dishId, variantId: variant.id });
    }
  }
  if (view.selectedId) requests.push({ kind: "definition", id: view.selectedId });
  const seen = new Set<string>();
  return requests.filter((request) => {
    const key = preview_key(request);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

/** The props of {@link PaintedPreview}. */
export interface PaintedPreviewProps {
  /** The image address: a rendered file or a painted PNG data URL. */
  readonly src: string;
  /** Shown instead when the image cannot be loaded; nothing when left out. */
  readonly fallback?: ReactNode;
}

/**
 * Show a thumbnail as a decorative image, or its fallback when the image cannot be loaded; the surrounding control carries the name.
 *
 * @param props - See {@link PaintedPreviewProps}.
 * @returns The image or the fallback.
 */
export function PaintedPreview({ src, fallback }: PaintedPreviewProps) {
  const [failed_src, set_failed_src] = useState<string>();
  if (failed_src === src) return fallback;
  return (
    // Every thumbnail is already sized for the HUD, so next/image would only add a wrapper.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      className="painted-preview"
      src={src}
      alt=""
      draggable={false}
      decoding="async"
      onError={() => set_failed_src(src)}
    />
  );
}
