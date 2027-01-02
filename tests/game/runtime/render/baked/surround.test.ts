/**
 * Tests for `runtime/render/baked/surround.ts`: the hall's edge is closed except at its gates, the
 * ground pieces tile without gaps or overlaps, and scenery never stands inside the hall.
 */
import { describe, expect, it } from "vitest";

import type { AccessPoint } from "@/src/game/core";
import {
  cover,
  get_fill_zoom,
  plan_surround,
  split_wall,
  SURROUND_TILES,
  type GroundPiece,
} from "@/src/game/runtime/render/baked/surround";

const SIZES = [
  { width: 24, height: 16 },
  { width: 28, height: 18 },
  { width: 32, height: 20 },
];

/** The launch entrances for a map size. */
function gates_for(width: number): AccessPoint[] {
  return [
    { id: "entrance-1", kind: "entrance", position: { x: 0, y: 7 } },
    { id: "exit-1", kind: "exit", position: { x: width - 1, y: 7 } },
  ] as AccessPoint[];
}

/** Counts how many pieces of a surface cover a tile. */
function covering(pieces: readonly GroundPiece[], surface: string, x: number, y: number): number {
  return pieces.filter(
    (piece) =>
      piece.surface === surface &&
      x >= piece.x &&
      x < piece.x + piece.width &&
      y >= piece.y &&
      y < piece.y + piece.height,
  ).length;
}

describe("cover", () => {
  it("covers every tile exactly once, across picture edges and negative coordinates", () => {
    const pieces = cover("grass", -12, -12, 30, 20, 0);
    for (let x = -12; x < 30; x += 1)
      for (let y = -12; y < 20; y += 1) expect(covering(pieces, "grass", x, y)).toBe(1);
  });

  it("cuts pieces that stay inside the picture and keep the pattern aligned", () => {
    for (const piece of cover("hall", -5, 3, 40, 33, 0)) {
      expect(piece.source_x + piece.width).toBeLessThanOrEqual(16);
      expect(piece.source_y + piece.height).toBeLessThanOrEqual(16);
      expect((((piece.x - piece.source_x) % 16) + 16) % 16).toBe(0);
    }
  });
});

describe("split_wall", () => {
  it("fills everything between the openings with rendered lengths", () => {
    const stretches = split_wall(23, new Set([7, 8, 15]), [4, 2, 1]);
    const built = stretches.flatMap(({ start, size }) =>
      Array.from({ length: size }, (_, step) => start + step),
    );
    const expected = Array.from({ length: 23 }, (_, at) => at).filter(
      (at) => ![7, 8, 15].includes(at),
    );
    expect(built).toEqual(expected);
  });
});

describe("get_fill_zoom", () => {
  it.each([
    [800, 630],
    [2600, 1300],
    [390, 1400],
  ])("leaves no gap around the scenery in a %i x %i window", (width, height) => {
    const map = SIZES[0]!;
    const zoom = get_fill_zoom(map, width, height);
    const far = SURROUND_TILES * 2;
    const across = (map.width + far) * 48 * zoom;
    const down = (map.height + far) * 48 * zoom;
    expect(across).toBeGreaterThanOrEqual(width - 0.001);
    expect(down).toBeGreaterThanOrEqual(height - 0.001);
    expect(Math.min(across - width, down - height)).toBeCloseTo(0, 3);
  });
});

describe("plan_surround", () => {
  it.each(SIZES)("lays the hall floor over the whole $width x $height map", (map) => {
    const { ground } = plan_surround(map, gates_for(map.width));
    for (let x = 0; x < map.width; x += 1)
      for (let y = 0; y < map.height; y += 1) expect(covering(ground, "hall", x, y)).toBe(1);
  });

  it.each(SIZES)("reaches the camera margin on every side of $width x $height", (map) => {
    const { ground } = plan_surround(map, gates_for(map.width));
    const far = SURROUND_TILES;
    for (const [x, y] of [
      [-far, -far],
      [map.width + far - 1, -far],
      [-far, map.height + far - 1],
      [map.width + far - 1, map.height + far - 1],
    ] as const) {
      expect(ground.some((piece) => covering([piece], piece.surface, x, y) === 1)).toBe(true);
    }
  });

  it("puts a gate at every access point and leaves the wall open there", () => {
    const { props } = plan_surround(SIZES[0]!, gates_for(24));
    expect(props.find(({ id }) => id === "gate:entrance-1")?.sprite).toBe("hall/west.gate");
    expect(props.find(({ id }) => id === "gate:exit-1")?.sprite).toBe("hall/east.gate");
    const west = props.filter(({ sprite }) => /^hall\/west\.\d$/.test(sprite));
    for (const { sprite, y } of west) {
      const half = Number(sprite.at(-1)) / 2;
      expect(y + half <= 7 || y - half >= 8).toBe(true);
    }
  });

  it("gives every prop and every piece of ground its own ID, wherever the gates are", () => {
    const map = SIZES[2]!;
    const west_gates = Array.from({ length: map.height - 2 }, (_, index) => ({
      id: `exit-${index + 2}`,
      kind: "exit",
      position: { x: 0, y: index + 1 },
    })) as AccessPoint[];
    const { props, ground } = plan_surround(map, [...west_gates, ...gates_for(map.width).slice(1)]);
    for (const pieces of [props, ground]) {
      const ids = pieces.map(({ id }) => id);
      expect(new Set(ids).size).toBe(ids.length);
    }
  });

  it("keeps trees off the footpaths that lead to the gates", () => {
    const map = SIZES[2]!;
    const { props } = plan_surround(map, gates_for(map.width));
    const trees = props.filter(({ sprite }) => /^hall\/(tree|palm)/.test(sprite));
    const beside = trees.filter(({ x }) => x < 0 || x > map.width);
    for (const { y } of beside) expect(Math.abs(y - 7.5)).toBeGreaterThan(2);
  });

  it("keeps trees, shrubs and street furniture outside the hall", () => {
    const map = SIZES[1]!;
    const planted = plan_surround(map, gates_for(map.width)).props.filter(({ sprite }) =>
      /tree|palm|shrub|lamp|bench|bike|pylon/.test(sprite),
    );
    expect(planted.length).toBeGreaterThan(8);
    for (const { x, y } of planted) {
      const is_inside = x > 0 && x < map.width && y > 0 && y < map.height;
      expect(is_inside).toBe(false);
    }
  });

  it("never plants two trees of one kind and size next to each other", () => {
    const { props } = plan_surround(SIZES[2]!, gates_for(32));
    const row = props.filter(({ id }) => id.startsWith("tree:n:"));
    row.slice(1).forEach((tree, index) => {
      expect(`${tree.sprite}@${tree.scale}`).not.toBe(`${row[index]?.sprite}@${row[index]?.scale}`);
    });
  });

  it("lights the ground under every street lamp and its own lantern above it", () => {
    const { props, lamps } = plan_surround(SIZES[0]!, gates_for(24));
    expect(lamps).toHaveLength(props.filter(({ sprite }) => sprite === "hall/lamp").length);
    for (const { y, head_y } of lamps) {
      expect(y).toBeGreaterThan(SIZES[0]!.height + 1);
      expect(head_y).toBeLessThan(y - 2);
    }
  });
});
