/**
 * Checks the committed art in `public/art/`: everything the content defines has its rendered
 * sprites, every page exists, and the people have every pose the view asks for. A new stall, item
 * or dish without a render fails here instead of leaving a hole in the hall.
 */
import { readdirSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";

import { DISHES, getNutritionVariantFamily, PLACEABLES, STALLS } from "@/src/content";
import { ROTATIONS, type AccessPoint } from "@/src/game/core";
import { ART_MANIFEST_NAME } from "@/src/config/art";
import {
  bare_name,
  dish_key,
  person_key,
  placeable_key,
  stall_key,
} from "@/src/game/runtime/render/baked/keys";
import { WALK_FRAMES } from "@/src/game/runtime/render/baked/motion";
import { definition_thumbnail, dish_thumbnail } from "@/src/game/runtime/render/baked/startup";
import { plan_surround } from "@/src/game/runtime/render/baked/surround";

import { ART_FOLDER, MANIFEST } from "./fixtures";

const manifest = MANIFEST;
const keys = new Set(Object.values(manifest.groups).flatMap((group) => Object.keys(group.sprites)));
const has = (key: string) => keys.has(key);
const missing = (wanted: readonly string[]) => wanted.filter((key) => !has(key));

describe("the committed art", () => {
  it("holds exactly the files its manifest names", () => {
    const pages = [
      ...Object.values(manifest.groups).flatMap((group) => group.pages),
      ...Object.values(manifest.ground),
    ];
    const list = (folder: string) => readdirSync(path.join(ART_FOLDER, folder)).sort();
    expect(list("pages")).toEqual(pages.sort());
    expect(list("thumb")).toEqual([...new Set(Object.values(manifest.thumbs))].sort());
    expect(list(".")).toEqual([ART_MANIFEST_NAME, "pages", "thumb", "welcome.webp"]);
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

  it("has the loose pieces the view adds: trays, guest-route stickers, hands and fan blades", () => {
    const fans = PLACEABLES.map((item) => bare_name(item.id)).filter(
      (name) => manifest.placeables[name]?.hub,
    );
    const wanted = [
      ...["prop/tray", "prop/used", "prop/route", "prop/hand"],
      ...fans.map((name) => `placeable/${name}.blades`),
    ];
    expect(fans.length).toBeGreaterThan(0);
    expect(missing(wanted)).toEqual([]);
  });

  it("shows every dish full, half eaten and nearly finished, in every version that looks different", () => {
    const stages = (stem: string) => [0, 1, 2].map((eaten) => `dish/${stem}.${eaten}`);
    const names = new Set(DISHES.map((dish) => bare_name(dish.id)));
    const variants = [...keys].flatMap((key) => /^dish\/(.+~.+)\.0$/.exec(key)?.[1] ?? []);
    expect(missing([...names, ...variants].flatMap(stages))).toEqual([]);
    // A version's name has to match the content, or the view would never ask for it.
    const known = DISHES.flatMap(({ id: dish_id }) =>
      (getNutritionVariantFamily(dish_id)?.variants ?? []).map(({ id }) =>
        dish_key(dish_id, id, 0, () => true),
      ),
    );
    expect(variants.length).toBeGreaterThan(0);
    expect(variants.filter((stem) => !known.includes(`dish/${stem}.0`))).toEqual([]);
  });

  it("has a picture for every entry of the build, stall and dish menus", () => {
    const menus = [
      ...[...PLACEABLES, ...STALLS].map(({ id }) => definition_thumbnail("/art", manifest, id)),
      ...DISHES.map(({ id }) => dish_thumbnail("/art", manifest, id, undefined)),
    ];
    expect(menus.filter((url) => url === undefined)).toEqual([]);
  });

  it("gives every person each pose in the three rendered directions, and a shadow for it", () => {
    const frames = (pose: string, count: number) =>
      Array.from({ length: count }, (_, frame) => `${pose}${frame}`);
    const strides = [...frames("walk", WALK_FRAMES), ...frames("carry-walk", WALK_FRAMES)];
    const guest_poses = ["stand", "glance", "phone", "sit", "carry", ...frames("eat", 4)];
    const casts = [
      { people: manifest.guests, poses: [...guest_poses, ...strides] },
      { people: manifest.crew, poses: ["stand", "carry", ...frames("wipe", 4), ...strides] },
      {
        people: STALLS.map((stall) => bare_name(stall.id)),
        poses: [...frames("idle", 2), ...frames("order", 2), ...frames("prepare", 4)],
      },
    ];
    const facings = ["south", "north", "east"] as const;
    const wanted = casts.flatMap(({ people, poses }) =>
      people.flatMap((person) =>
        facings.flatMap((facing) => poses.map((pose) => person_key(person, facing, pose))),
      ),
    );
    // The shadow is never mirrored, so it has all four.
    const shades = casts.flatMap(({ poses }) =>
      ROTATIONS.map((_, side) => (["south", "west", "north", "east"] as const)[side]!).flatMap(
        (facing) => poses.map((pose) => person_key("shade", facing, pose)),
      ),
    );
    expect(missing([...wanted, ...shades])).toEqual([]);
    expect(manifest.guests.length).toBeGreaterThanOrEqual(24);
  });
});
