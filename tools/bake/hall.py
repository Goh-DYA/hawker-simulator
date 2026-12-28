"""Models of the building's edge and what stands outside it: walls, columns, trusses, gates,
planting, trees and street furniture. Modules are centred on the wall tiles they cover."""

from __future__ import annotations

import math
import random
from collections.abc import Callable

import plants
import signage
from kit import *  # noqa: F403

BAY = 4  # tiles between columns
COLUMN_Z = 2.55
ORANGE = "#c9521c"
WALL = "#efe4cd"


def steelwork():
    """Maxwell's orange-painted steel."""
    return mat(ORANGE, rough=0.42, coat=0.2, vary=0.06)


def coping():
    """Terracotta coping on the low walls."""
    return mat("#a8583c", rough=0.55, vary=0.22, vary_scale=9, bump=0.12)


def i_column(x, y, height, is_cut=False):
    """A steel column on a concrete plinth."""
    slab(x - 0.17, x + 0.17, y - 0.17, y + 0.17, 0, 0.3, mat("#b9b2a5", rough=0.75, vary=0.12, bump=0.2), 0.02)
    paint = steelwork()
    for dy in (-0.085, 0.085):
        slab(x - 0.095, x + 0.095, y + dy - 0.012, y + dy + 0.012, 0.3, height, paint, 0.003)
    slab(x - 0.012, x + 0.012, y - 0.08, y + 0.08, 0.3, height, paint, 0.002)
    slab(x - 0.13, x + 0.13, y - 0.13, y + 0.13, 0.3, 0.325, paint, 0.004)
    if is_cut:
        slab(x - 0.1, x + 0.1, y - 0.1, y + 0.1, height, height + 0.02, mat("#7d3212", rough=0.5), 0.004)


def truss_x(x0, x1, y, z, h=0.42):
    """A lattice girder running west to east."""
    paint = steelwork()
    for dz in (0, h):
        for dy in (-0.05, 0.05):
            slab(x0, x1, y + dy - 0.028, y + dy + 0.028, z + dz - 0.02, z + dz + 0.02, paint, 0.003)
    n = max(2, round((x1 - x0) / 0.5))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        up = i % 2 == 0
        tube([(a, y, z if up else z + h), (b, y, z + h if up else z)], 0.022, paint, is_smooth=False)


def truss_y(x, y0, y1, z, h=0.42):
    """A lattice girder running south to north."""
    group(lambda: truss_x(-(y1 - y0) / 2, (y1 - y0) / 2, 0, z, h), (x, (y0 + y1) / 2, 0), math.pi / 2)


def low_wall_x(x0, x1, y=0.0, h=0.5):
    """A rendered dwarf wall with a tile skirting inside and a jointed coping."""
    slab(x0, x1, y - 0.1, y + 0.1, 0, h, mat(WALL, rough=0.7, vary=0.07, vary_scale=3, bump=0.08), 0)
    slab(x0 + 0.003, x1 - 0.003, y - 0.11, y + 0.11, 0, 0.2, tiles("#2f6b4c", "#d9d2c2", size=0.1, gap=0.05), 0)
    n = max(1, round((x1 - x0) / 0.5))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        slab(a + 0.003, b - 0.003, y - 0.13, y + 0.13, h, h + 0.05, coping(), 0.008)


def low_wall_y(y0, y1, x=0.0, h=0.5):
    """A dwarf wall running south to north."""
    group(lambda: low_wall_x(-(y1 - y0) / 2, (y1 - y0) / 2, 0, h), (x, (y0 + y1) / 2, 0), math.pi / 2)


def hedge(x0, x1, y0, y1, seed, height=0.42):
    """A bed of clipped shrubs and spiky accents in a kerbed strip."""
    soil = mat("#4a3524", rough=0.95, bump=0.5, bump_scale=30)
    slab(x0, x1, y0, y1, 0, 0.1, mat("#b8b1a4", rough=0.8, vary=0.1), 0)
    slab(x0, x1, y0 + 0.05, y1 - 0.05, 0.09, 0.105, soil, 0)
    rng = random.Random(seed)
    greens = (("#3c6f2a", "#7fae4a"), ("#2f6430", "#639a48"), ("#5d7f2c", "#a9bf58"), ("#7a2f3c", "#b0596a"))
    x = x0 + 0.12
    while x < x1 - 0.05:
        for y in [y0 + 0.16 + k * 0.21 for k in range(max(1, int((y1 - y0 - 0.16) / 0.21)))]:
            tone, tip = greens[0 if rng.random() < 0.55 else rng.randrange(len(greens))]
            leaf = plants.leaf_mat(tone, tip)
            cx, cy = x + rng.uniform(-0.05, 0.05), y + rng.uniform(-0.05, 0.05)
            size = rng.uniform(0.75, 1.15)
            for _ in range(20):
                a, up = rng.uniform(0, math.tau), rng.uniform(0.1, 1.3)
                reach = 0.15 * size * math.cos(up) + 0.03
                top = height * size * (0.35 + 0.65 * math.sin(up))
                plants.blade([(cx + reach * 0.4 * math.cos(a), cy + reach * 0.4 * math.sin(a), 0.1 + top * 0.35), (cx + reach * math.cos(a), cy + reach * math.sin(a), 0.1 + top * 0.85), (cx + reach * 1.6 * math.cos(a), cy + reach * 1.6 * math.sin(a), 0.1 + top)], 0.075 * size, leaf, 0.2, 5)
        x += 0.24


Build = Callable[[], None]
PIECES: dict[str, Build] = {}


def piece(name: str):
    """Register a module."""

    def wrap(build: Build) -> Build:
        PIECES[name] = build
        return build

    return wrap


def north(length, seed):
    """A stretch of the north side: a dwarf wall with planting behind it."""
    half = length / 2
    low_wall_x(-half, half, 0.05, 0.55)
    hedge(-half, half, 0.2, 0.72, seed, 0.5)


def south(length, seed):
    """A stretch of the south side: a lower wall with planting outside it."""
    half = length / 2
    low_wall_x(-half, half, 0.05, 0.42)
    hedge(-half, half, -0.68, -0.12, seed, 0.4)


def side_wall(length, seed, outward):
    """A stretch of the west or east side: the wall with planting outside."""
    low_wall_y(-length / 2, length / 2, 0, 0.5)
    group(lambda: hedge(-length / 2, length / 2, -0.62, -0.12, seed, 0.44), turn=-math.pi / 2 if outward < 0 else math.pi / 2)


for _n in (1, 2, 4):
    piece(f"north.{_n}")(lambda n=_n: north(n, 3 + n))
    piece(f"south.{_n}")(lambda n=_n: south(n, 5 + n))
for _side, _out in (("west", -1), ("east", 1)):
    for _n in (1, 2):
        piece(f"{_side}.{_n}")(lambda n=_n, out=_out: side_wall(n, 4 + n, out))
piece("column.tall")(lambda: i_column(0, 0.05, COLUMN_Z))
piece("column.cut")(lambda: i_column(0, 0.05, 0.86, is_cut=True))
piece("truss")(lambda: truss_x(-BAY / 2, BAY / 2, 0.05, COLUMN_Z, 0.44))


def gate(outward):
    """An entrance: two cut posts, a worn threshold and tactile paving outside."""
    for y in (-0.62, 0.62):
        i_column(0, y, 0.86, is_cut=True)
    slab(-0.5, 0.5, -0.5, 0.5, 0, 0.012, mat("#8f8a82", rough=0.8, vary=0.1), 0.004)
    slab(-0.36, 0.36, -0.44, 0.44, 0.012, 0.022, mat("#26282a", rough=0.95, bump=0.7, bump_scale=70), 0.004)
    yellow = mat("#dba61f", rough=0.6)
    slab(outward * 0.72 - 0.17, outward * 0.72 + 0.17, -0.45, 0.45, 0, 0.006, yellow, 0)
    for i in range(3):
        for j in range(9):
            cylinder((outward * 0.72 - 0.1 + i * 0.1, -0.4 + j * 0.1, 0.004), 0.03, 0.012, yellow, sides=14)


@piece("pylon")
def pylon():
    """The centre's name on a freestanding lit sign beside an entrance."""
    face = signage.panel("pylon", 520, 760, "#f6efdf", [("rect", (0, 0, 1, 0.1), ORANGE), ("rect", (0, 0.9, 1, 1), "#1b6b3b"), ("text", (0.08, 0.16, 0.92, 0.36), "HAWKER", "Inter-Black", "#8a2a14"), ("text", (0.08, 0.36, 0.92, 0.56), "BALANCE", "Inter-Black", "#8a2a14"), ("text", (0.12, 0.64, 0.88, 0.8), "FOOD CENTRE", "Inter-Bold", "#1b6b3b")])
    slab(-0.5, 0.5, -0.12, 0.12, 0, 0.14, mat("#b9b2a5", rough=0.75, vary=0.12), 0.02)
    for x in (-0.44, 0.44):
        slab(x - 0.035, x + 0.035, -0.05, 0.05, 0.14, 1.72, steelwork(), 0.006)
    slab(-0.405, 0.405, -0.06, 0.06, 0.5, 1.68, mat("#33373a", rough=0.5), 0.01)
    poster((0, -0.063, 1.09), 0.78, 1.14, image_mat(face, emit=0.35))["glow"] = 1


def gate_across(outward):
    """The same entrance through the north or south wall."""
    group(lambda: gate(1), turn=math.pi / 2 * outward)


piece("west.gate")(lambda: gate(-1))
piece("east.gate")(lambda: gate(1))
piece("north.gate")(lambda: gate_across(1))
piece("south.gate")(lambda: gate_across(-1))


@piece("kerb")
def kerb():
    """Four tiles of kerb with the double yellow line of a road where nobody may park."""
    for i in range(4):
        slab(-2 + i, -1.006 + i, -0.09, 0.09, 0, 0.075, mat("#b7b1a5", rough=0.8, vary=0.12, bump=0.2), 0.008)
    slab(-2, 2, 0.09, 0.36, 0, 0.012, mat("#a39d91", rough=0.8, vary=0.15), 0)
    for i in range(16):
        slab(-1.94 + i * 0.25, -1.86 + i * 0.25, 0.13, 0.32, 0.011, 0.016, mat("#36383a", rough=0.6), 0)
    paint = mat("#d9a92a", rough=0.7, vary=0.25, vary_scale=14)
    for y in (-0.3, -0.44):
        slab(-2, 2, y - 0.03, y + 0.03, 0, 0.003, paint, 0)


@piece("kerb.far")
def far_kerb():
    """The other side of the street: the same double yellow line below a plain kerb."""
    for i in range(4):
        slab(-2 + i, -1.006 + i, 0, 0.18, 0, 0.075, mat("#b7b1a5", rough=0.8, vary=0.12, bump=0.2), 0.008)
    paint = mat("#d9a92a", rough=0.7, vary=0.25, vary_scale=14)
    for y in (0.36, 0.5):
        slab(-2, 2, y - 0.03, y + 0.03, 0, 0.003, paint, 0)


@piece("lane")
def lane():
    """One worn dash of the white line down the middle of the street."""
    slab(-1, 1, -0.05, 0.05, 0, 0.003, mat("#d8d6cf", rough=0.7, vary=0.3, vary_scale=18), 0)


# --------------------------------------------------------------------------- outside


def crown(at, height, turn, tilt=(0, 0)):
    """A scanned crown without its own trunk, which the modelled limbs stand in for."""
    model("tree_small_02", at, height, turn=turn, tilt=tilt)
    for name in ("tree_small_02_trunk",):
        material = bpy.data.materials.get(name)
        if material:
            nodes, links = material.node_tree.nodes, material.node_tree.links
            links.new(nodes.new("ShaderNodeBsdfTransparent").outputs[0], next(n for n in nodes if n.type == "OUTPUT_MATERIAL").inputs[0])


def street_tree(height, spread, limbs, seed):
    """A young rain tree: one trunk that forks above head height into a wide umbrella crown."""
    rng = random.Random(seed)
    bark = mat("#6e6354", rough=0.95, vary=0.25, vary_scale=40, bump=0.9, bump_scale=34)
    fork = height * 0.36
    bend = (rng.uniform(-0.1, 0.1), rng.uniform(-0.06, 0.06))
    tube([(0, 0, -0.05), (bend[0], bend[1], fork * 0.5), (0, 0, fork)], 0.15, bark, taper=(1.25, 0.95, 0.85))
    for k in range(5):
        way = k * math.tau / 5 + seed
        tube([(0.06 * math.cos(way), 0.06 * math.sin(way), 0.2), (0.17 * math.cos(way), 0.17 * math.sin(way), 0.05), (0.36 * math.cos(way), 0.36 * math.sin(way), -0.03)], 0.06, bark, taper=(1.0, 0.9, 0.3))
    for k in range(limbs):
        way = k * math.tau / limbs + rng.uniform(-0.2, 0.2) + seed
        reach = spread * rng.uniform(0.3, 0.42)
        tip = (reach * math.cos(way), reach * math.sin(way), fork + height * rng.uniform(0.1, 0.17))
        # The limb climbs into its crown, so no bare end shows below the leaves.
        tube([(0, 0, fork - 0.12), (tip[0] * 0.22, tip[1] * 0.22, fork + height * 0.06), (tip[0] * 0.6, tip[1] * 0.6, tip[2] + height * 0.08)], 0.085, bark, taper=(1.0, 0.75, 0.2))
        # Each limb carries a whole scanned crown, sunk so that its own bare stem is hidden.
        lean = rng.uniform(0.22, 0.4)
        sink = height * 0.18
        crown((tip[0] * 0.8, tip[1] * 0.8, tip[2] - sink), height * rng.uniform(0.56, 0.66), way * 2.3, (-lean * math.sin(way), lean * math.cos(way)))
    crown((0, 0, fork - height * 0.06), height * 0.7, seed * 1.3)


piece("tree.0")(lambda: street_tree(5.2, 3.6, 6, 1))
piece("tree.1")(lambda: street_tree(4.7, 3.2, 6, 11))
piece("tree.2")(lambda: street_tree(5.8, 4.2, 7, 12))


def shrub(seed):
    """A loose clump of tropical foliage growing in the grass."""
    rng = random.Random(seed)
    greens = (("#47803a", "#8ab562"), ("#5b8a34", "#a5c163"), ("#3b7440", "#79a65b"), ("#7f3a48", "#b06a6c"))
    for k in range(5):
        a, r = k * 2.4 + seed, 0.12 + 0.05 * k
        tone, tip = greens[3 if (k + seed) % 5 == 4 else (k + seed) % 3]
        plants.strap_clump(r * math.cos(a), r * math.sin(a) * 0.8, 0, rng.uniform(0.34, 0.6), 18, plants.leaf_mat(tone, tip), seed * 10 + k, rng.uniform(0.06, 0.11), 0.75)


for _i in range(4):
    piece(f"shrub.{_i}")(lambda i=_i: shrub(i + 1))


@piece("lamp")
def lamp():
    """A plain galvanised lamp post with a flat LED head."""
    grey = mat("#5d6668", rough=0.5, metal=0.3)
    cylinder((0, 0, 0), 0.09, 0.05, mat("#a39d91", rough=0.8), sides=24)
    cylinder((0, 0, 0.05), 0.06, 0.5, grey, sides=20)
    cylinder((0, 0, 0.5), 0.042, 2.5, grey, sides=20)
    tube([(0, 0, 2.98), (0.12, 0, 3.08), (0.42, 0, 3.12)], 0.022, grey)
    slab(0.3, 0.78, -0.09, 0.09, 3.08, 3.13, mat("#6f7678", rough=0.4, metal=0.6), 0.02)


@piece("drain")
def drain():
    """A stretch of covered roadside drain."""
    slab(-1, 1, -0.2, 0.2, 0, 0.018, mat("#a39d91", rough=0.8, vary=0.15), 0.002)
    for i in range(20):
        slab(-0.975 + i * 0.1, -0.925 + i * 0.1, -0.13, 0.13, 0.017, 0.022, mat("#3a3a3a", rough=0.6, metal=0.5), 0.001)


@piece("bench")
def bench():
    """A park bench on the footpath."""
    timber = wood("#9a6a3a", "#6f4824")
    for i in range(4):
        slab(-0.65, 0.65, -0.2 + i * 0.105, -0.115 + i * 0.105, 0.4, 0.435, timber, 0.006)
    for x in (-0.5, 0.5):
        slab(x - 0.03, x + 0.03, -0.18, 0.2, 0, 0.4, mat("#2b2d2f", rough=0.5, metal=0.6), 0.008)


@piece("bicycle")
def bicycle():
    """A parked bicycle, side on."""
    black, frame = mat("#17181a", rough=0.6), mat("#2f7a6b", rough=0.3, coat=0.6)
    for x in (-0.36, 0.36):
        tube([(x + 0.24 * math.cos(a), 0, 0.26 + 0.24 * math.sin(a)) for a in [k * math.tau / 40 for k in range(40)]], 0.017, black, is_closed=True)
        for k in range(12):
            a = k * math.tau / 12
            tube([(x, 0, 0.26), (x + 0.23 * math.cos(a), 0, 0.26 + 0.23 * math.sin(a))], 0.0022, chrome(), is_smooth=False)
    for a, b in (((-0.36, 0.26), (-0.12, 0.58)), ((-0.36, 0.26), (-0.04, 0.27)), ((-0.04, 0.27), (-0.12, 0.62)), ((-0.04, 0.27), (0.24, 0.56)), ((-0.12, 0.57), (0.24, 0.6)), ((0.36, 0.26), (0.22, 0.72))):
        tube([(a[0], 0, a[1]), (b[0], 0, b[1])], 0.015, frame, is_smooth=False)
    ball((-0.13, 0, 0.66), (0.11, 0.06, 0.03), black)
    tube([(0.2, -0.2, 0.75), (0.23, -0.05, 0.75), (0.23, 0.05, 0.75), (0.2, 0.2, 0.75)], 0.012, chrome())
    slab(0.3, 0.52, -0.13, 0.13, 0.56, 0.74, mat("#a77b45", rough=0.8, bump=0.8, bump_scale=60), 0.02)
