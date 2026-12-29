/**
 * Checks who a guest looks like: the choice depends on the ID alone, and the whole rendered cast
 * comes through the gate before anyone is seen twice.
 */
import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

import { guest_name } from "@/src/game/runtime/render/baked/keys";
import type { ArtManifest } from "@/src/game/runtime/render/baked/manifest";

const manifest = JSON.parse(
  readFileSync(path.resolve("public/art/atlas.json"), "utf8"),
) as ArtManifest;
const cast_size = manifest.guests.length;

describe("guest_name", () => {
  it.each([1, 40, 1234])("brings in the whole cast from guest %i before repeating", (first) => {
    const names = Array.from({ length: cast_size }, (_, index) =>
      guest_name(manifest, `customer-${first + index}`),
    );
    expect(new Set(names).size).toBe(cast_size);
  });

  it("gives a guest the same look every time, whatever the ID looks like", () => {
    for (const id of ["customer-17", "customer-000017", "someone"]) {
      expect(guest_name(manifest, id)).toBe(guest_name(manifest, id));
      expect(manifest.guests).toContain(guest_name(manifest, id));
    }
  });
});
