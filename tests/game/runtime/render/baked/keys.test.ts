/**
 * Checks who a guest looks like: the choice depends on the ID alone, and the whole rendered cast
 * comes through the gate before anyone is seen twice.
 */
import { describe, expect, it } from "vitest";

import { dish_key, guest_name, placeable_key } from "@/src/game/runtime/render/baked/keys";

import { MANIFEST } from "./fixtures";

const cast_size = MANIFEST.guests.length;
/** A small cast, so that the expected faces do not change when the real one grows. */
const SMALL_CAST = { ...MANIFEST, guests: ["ana", "ben", "cai", "dee", "eli"] };

describe("guest_name", () => {
  it.each([1, 40, 1234])("brings in the whole cast from guest %i before repeating", (first) => {
    const names = Array.from({ length: cast_size }, (_, index) =>
      guest_name(MANIFEST, `customer-${first + index}`),
    );
    expect(new Set(names).size).toBe(cast_size);
  });

  it.each([
    ["customer-1", "cai"],
    ["customer-2", "eli"],
    ["customer-6", "cai"],
    ["someone", "dee"],
  ])("always gives %s the same face", (id, face) => {
    expect(guest_name(SMALL_CAST, id)).toBe(face);
  });
});

describe("sprite names", () => {
  it("falls back to the plain dish for a version that looks the same", () => {
    const has = (key: string) => key === "dish/kopi~iced.0";
    expect(dish_key("dish.kopi", "iced", 0, has)).toBe("dish/kopi~iced.0");
    expect(dish_key("dish.kopi", "iced", 2, has)).toBe("dish/kopi.2");
    expect(dish_key("dish.kopi", undefined, 0, has)).toBe("dish/kopi.0");
  });

  it("turns an item only as far as it was rendered", () => {
    const manifest = {
      ...MANIFEST,
      placeables: { stool: { spins: 1 }, bench: { spins: 2 } },
    } as unknown as typeof MANIFEST;
    expect(placeable_key(manifest, "item.stool", 270)).toBe("placeable/stool@0");
    expect(placeable_key(manifest, "item.bench", 270)).toBe("placeable/bench@90");
  });
});
