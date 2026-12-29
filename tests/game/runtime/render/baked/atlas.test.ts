/**
 * Checks the committed art in `public/art/`: everything the content defines has its rendered
 * sprites, every page exists, and the people have every pose the view asks for. A new stall, item
 * or dish without a render fails here instead of leaving a hole in the hall.
 */
import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

import { DISHES, PLACEABLES, STALLS } from "@/src/content";
import { ROTATIONS, type AccessPoint } from "@/src/game/core";
import {
  bare_name,
  dish_key,
  person_key,
  placeable_key,
  stall_key,
} from "@/src/game/runtime/render/baked/keys";
import type { ArtManifest } from "@/src/game/runtime/render/baked/manifest";
import { WALK_FRAMES } from "@/src/game/runtime/render/baked/motion";
import { plan_surround } from "@/src/game/runtime/render/baked/surround";

const ART = path.resolve("public/art");
const manifest = JSON.parse(readFileSync(path.join(ART, "atlas.json"), "utf8")) as ArtManifest;
const keys = new Set(Object.values(manifest.groups).flatMap((group) => Object.keys(group.sprites)));
const has = (key: string) => keys.has(key);
const missing = (wanted: readonly string[]) => wanted.filter((key) => !has(key));
const walks = Array.from({ length: WALK_FRAMES }, (_, frame) => frame);

describe("the committed art", () => {
  it("has every page and ground picture its manifest names", () => {
    const pages = [
      ...Object.values(manifest.groups).flatMap((group) => group.pages),
      ...Object.values(manifest.ground),
    ];
    expect(pages.filter((page) => !existsSync(path.join(ART, "pages", page)))).toEqual([]);
  });

  it("has every piece of the building and the street, and a sun shadow for what stands outside", () => {
    const { props } = plan_surround({ width: 32, height: 20 }, [
      { id: "entrance-1", kind: "entrance", position: { x: 0, y: 7 } },
      { id: "exit-1", kind: "exit", position: { x: 31, y: 7 } },
      { id: "entrance-2", kind: "entrance", position: { x: 9, y: 0 } },
      { id: "exit-2", kind: "exit", position: { x: 9, y: 19 } },
    ] as AccessPoint[]);
    const sprites = props.map(({ sprite }) => sprite);
    const shaded = sprites.filter((sprite) => /tree|palm|shrub|lamp|bench|bike|pylon/.test(sprite));
    expect(missing([...sprites, ...shaded.map((sprite) => `${sprite}.shadow`)])).toEqual([]);
  });

  it("shows every stall from all sides, open, shut and lit", () => {
    const wanted = STALLS.flatMap((stall) =>
      ROTATIONS.flatMap((rotation) =>
        (["", ".front", ".glow", ".shut"] as const).map((layer) =>
          stall_key(stall.id, rotation, layer),
        ),
      ),
    );
    expect(missing(wanted)).toEqual([]);
    for (const stall of STALLS) expect(manifest.stalls[bare_name(stall.id)]).toHaveLength(4);
  });

  it("shows every placeable in every rotation, and every frame of the ones that move", () => {
    const wanted = PLACEABLES.flatMap((item) => {
      const frames = manifest.placeables[bare_name(item.id)]?.frames;
      return ROTATIONS.flatMap((rotation) => {
        const key = placeable_key(manifest, item.id, rotation);
        return frames ? Array.from({ length: frames }, (_, frame) => `${key}.${frame}`) : [key];
      });
    });
    expect(missing(wanted)).toEqual([]);
  });

  it("shows every dish full, half eaten and nearly finished", () => {
    const wanted = DISHES.flatMap((dish) =>
      ([0, 1, 2] as const).map((eaten) => dish_key(dish.id, undefined, eaten, has)),
    );
    expect(missing(wanted)).toEqual([]);
  });

  it("has a picture for every entry of the build, stall and dish menus", () => {
    const names = [
      ...PLACEABLES.map((item) => bare_name(item.id)),
      ...STALLS.map((stall) => stall.id),
      ...DISHES.map((dish) => `dish.${bare_name(dish.id)}`),
    ];
    const has_thumbnail = (name: string) => existsSync(path.join(ART, "thumb", `${name}.webp`));
    expect(names.filter((name) => !has_thumbnail(name))).toEqual([]);
  });

  it("gives every person each pose in the three rendered directions", () => {
    const strides = walks.flatMap((frame) => [`walk${frame}`, `carry-walk${frame}`]);
    const casts = [
      {
        people: manifest.guests,
        poses: ["stand", "glance", "phone", "sit", "eat0", "eat3", "carry", ...strides],
      },
      { people: manifest.crew, poses: ["stand", "wipe0", "wipe3", ...strides] },
      {
        people: STALLS.map((stall) => bare_name(stall.id)),
        poses: ["idle0", "idle1", "order0", "order1", "prepare0", "prepare3"],
      },
    ];
    const wanted = casts.flatMap(({ people, poses }) =>
      people.flatMap((person) =>
        (["south", "north", "east"] as const).flatMap((facing) =>
          poses.map((pose) => person_key(person, facing, pose)),
        ),
      ),
    );
    expect(missing(wanted)).toEqual([]);
    expect(manifest.guests.length).toBeGreaterThanOrEqual(24);
  });
});
