"""Models of the building's edge and of what stands outside it.

Walls, columns, trusses, gates, planting, trees and street furniture. Wall pieces are centred on
the wall tiles they cover.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from functools import partial
from itertools import pairwise

import plants
import signage
from kit import (
    Build,
    Vec3,
    Vector,
    ball,
    bmesh,
    bpy,
    chrome,
    cylinder,
    from_bmesh,
    group,
    image_mat,
    lathe,
    mat,
    model,
    poster,
    slab,
    tiles,
    tube,
    wood,
)

BAY = 4  # tiles between columns
COLUMN_Z = 2.55
ORANGE = "#c9521c"
WALL = "#efe4cd"


def steelwork() -> bpy.types.Material:
    """The orange-painted steel of an older centre."""
    return mat(ORANGE, rough=0.42, coat=0.2, vary=0.06)


def coping() -> bpy.types.Material:
    """Terracotta coping on the low walls."""
    return mat("#a8583c", rough=0.55, vary=0.22, vary_scale=9, bump=0.12)


def i_column(x: float, y: float, height: float, is_cut: bool = False) -> None:
    """A steel column on a concrete plinth."""
    slab(x - 0.17, x + 0.17, y - 0.17, y + 0.17, 0, 0.3, mat("#b9b2a5", rough=0.75, vary=0.12, bump=0.2), 0.02)
    paint = steelwork()
    for dy in (-0.085, 0.085):
        slab(x - 0.095, x + 0.095, y + dy - 0.012, y + dy + 0.012, 0.3, height, paint, 0.003)
    slab(x - 0.012, x + 0.012, y - 0.08, y + 0.08, 0.3, height, paint, 0.002)
    slab(x - 0.13, x + 0.13, y - 0.13, y + 0.13, 0.3, 0.325, paint, 0.004)
    if is_cut:
        slab(x - 0.1, x + 0.1, y - 0.1, y + 0.1, height, height + 0.02, mat("#7d3212", rough=0.5), 0.004)


def truss_x(x0: float, x1: float, y: float, z: float, h: float = 0.42) -> None:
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


def truss_y(x: float, y0: float, y1: float, z: float, h: float = 0.42) -> None:
    """A lattice girder running south to north."""
    group(lambda: truss_x(-(y1 - y0) / 2, (y1 - y0) / 2, 0, z, h), (x, (y0 + y1) / 2, 0), math.pi / 2)


def low_wall_x(x0: float, x1: float, y: float = 0.0, h: float = 0.5) -> None:
    """A rendered dwarf wall with a tile skirting inside and a jointed coping."""
    slab(x0, x1, y - 0.1, y + 0.1, 0, h, mat(WALL, rough=0.7, vary=0.07, vary_scale=3, bump=0.08), 0)
    slab(x0 + 0.003, x1 - 0.003, y - 0.11, y + 0.11, 0, 0.2, tiles("#2f6b4c", "#d9d2c2", size=0.1, gap=0.05), 0)
    n = max(1, round((x1 - x0) / 0.5))
    for i in range(n):
        a, b = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        slab(a + 0.003, b - 0.003, y - 0.13, y + 0.13, h, h + 0.05, coping(), 0.008)


def low_wall_y(y0: float, y1: float, x: float = 0.0, h: float = 0.5) -> None:
    """A dwarf wall running south to north."""
    group(lambda: low_wall_x(-(y1 - y0) / 2, (y1 - y0) / 2, 0, h), (x, (y0 + y1) / 2, 0), math.pi / 2)


def hedge(x0: float, x1: float, y0: float, y1: float, seed: int, height: float = 0.42) -> None:
    """A clipped hedge of ixora in a kerbed bed, some of it in flower."""
    slab(x0, x1, y0, y1, 0, 0.1, mat("#b8b1a4", rough=0.8, vary=0.1), 0)
    slab(x0, x1, y0 + 0.05, y1 - 0.05, 0.09, 0.105, plants.soil(), 0)
    rng = random.Random(seed)
    inner = mat("#1d3216", rough=1.0)
    ya, yb = y0 + 0.09, y1 - 0.09
    slab(x0, x1, ya + 0.035, yb - 0.035, 0.1, height - 0.05, inner, 0.02)
    greens = [
        plants.leaf_mat(*pair) for pair in (("#35692a", "#6fa045"), ("#447a30", "#8bb552"), ("#2c5a2a", "#5a8f42"))
    ]
    young = plants.leaf_mat("#86a848", "#b9cf6a")
    leaves = {tone: bmesh.new() for tone in range(4)}

    def leaf(tone: int, point: Vec3, out: Vec3 | Vector, size: float) -> None:
        """Two triangles folded along the midrib, facing roughly outwards."""
        out = (
            Vector(out) + Vector((rng.uniform(-0.8, 0.8), rng.uniform(-0.8, 0.8), rng.uniform(-0.5, 0.7)))
        ).normalized()
        along = out.cross(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))).normalized()
        across = out.cross(along)
        p = Vector(point)
        bm = leaves[tone]
        a, b = bm.verts.new(p - along * size), bm.verts.new(p + along * size)
        c, d = (
            bm.verts.new(p + across * size * 0.42 + out * size * 0.18),
            bm.verts.new(p - across * size * 0.42 + out * size * 0.18),
        )
        bm.faces.new((a, b, c))
        bm.faces.new((b, a, d))

    def bump(x: float, y: float) -> float:
        """Return how far the clipped face strays from flat; shears never leave a perfect plane."""
        # The shears never leave a perfect plane.
        return 0.016 * math.sin(x * 5.1 + seed) + 0.012 * math.sin(x * 13.7 + y * 9 + seed * 2)

    length = x1 - x0
    for _ in range(int(1500 * length)):
        x, face = rng.uniform(x0, x1), rng.random()
        tone = 3 if rng.random() < 0.13 else rng.randrange(3)
        if face < 0.58:
            y = rng.uniform(ya, yb)
            leaf(tone, (x, y, height + bump(x, y) + rng.uniform(-0.03, 0.012)), (0, 0, 1), rng.uniform(0.02, 0.034))
        else:
            side = -1 if face < 0.9 else 1
            z = rng.uniform(0.12, height)
            leaf(
                tone,
                (x, (ya if side < 0 else yb) + side * (bump(x, z) + rng.uniform(-0.02, 0.012)), z),
                (0, side, 0.25),
                rng.uniform(0.02, 0.034),
            )
    for tone, bm in leaves.items():
        from_bmesh(bm, young if tone == 3 else greens[tone], is_smooth=False, name="hedge")
    petals = [mat(tone, rough=0.5, sss=0.1) for tone in ("#d8432a", "#e8702f", "#e0532c")]
    for _ in range(int(4.2 * length)):
        x, y = rng.uniform(x0 + 0.06, x1 - 0.06), rng.uniform(ya + 0.02, yb - 0.02)
        for _ in range(9):
            ball(
                (x + rng.gauss(0, 0.018), y + rng.gauss(0, 0.018), height + bump(x, y) + rng.uniform(0.008, 0.026)),
                0.0085,
                rng.choice(petals),
                1,
            )


PIECES: dict[str, Build] = {}


def piece(name: str) -> Callable[[Build], Build]:
    """Register a module."""

    def wrap(build: Build) -> Build:
        """Add the builder to ``PIECES``."""
        PIECES[name] = build
        return build

    return wrap


def north(length: float, seed: int) -> None:
    """A stretch of the north side: a dwarf wall with planting behind it."""
    half = length / 2
    low_wall_x(-half, half, 0.05, 0.55)
    hedge(-half, half, 0.2, 0.72, seed, 0.5)


def south(length: float, seed: int) -> None:
    """A stretch of the south side: a lower wall with planting outside it."""
    half = length / 2
    low_wall_x(-half, half, 0.05, 0.42)
    hedge(-half, half, -0.68, -0.12, seed, 0.4)


def side_wall(length: float, seed: int, outward: int) -> None:
    """A stretch of the west or east side: the wall with planting outside."""
    low_wall_y(-length / 2, length / 2, 0, 0.5)
    group(
        lambda: hedge(-length / 2, length / 2, -0.62, -0.12, seed, 0.44),
        turn=-math.pi / 2 if outward < 0 else math.pi / 2,
    )


for _n in (1, 2, 4):
    piece(f"north.{_n}")(partial(north, _n, 3 + _n))
    piece(f"south.{_n}")(partial(south, _n, 5 + _n))
for _side, _out in (("west", -1), ("east", 1)):
    for _n in (1, 2):
        piece(f"{_side}.{_n}")(partial(side_wall, _n, 4 + _n, _out))
piece("column.tall")(lambda: i_column(0, 0.05, COLUMN_Z))
piece("column.cut")(lambda: i_column(0, 0.05, 0.86, is_cut=True))
piece("truss")(lambda: truss_x(-BAY / 2, BAY / 2, 0.05, COLUMN_Z, 0.44))


def gate(outward: int) -> None:
    """An entrance: tiled piers, a clear threshold with a coir mat, a grated drain and a warning strip."""
    for y in (-0.56, 0.56):
        slab(-0.13, 0.13, y - 0.06, y + 0.06, 0, 0.5, mat(WALL, rough=0.7, vary=0.07, bump=0.08), 0.004)
        slab(-0.134, 0.134, y - 0.064, y + 0.064, 0, 0.2, tiles("#2f6b4c", "#d9d2c2", size=0.1, gap=0.05), 0)
        slab(-0.16, 0.16, y - 0.085, y + 0.085, 0.5, 0.55, coping(), 0.008)
    slab(-0.5, 0.5, -0.5, 0.5, 0, 0.008, mat("#a49d92", rough=0.75, vary=0.12, bump=0.12), 0.002)
    coir = mat("#4a3f34", rough=1.0, vary=0.35, vary_scale=60, bump=1.0, bump_scale=110)
    slab(-0.2 - outward * 0.12, 0.2 - outward * 0.12, -0.4, 0.4, 0.008, 0.024, coir, 0.004)
    grate, dark = mat("#7d8283", rough=0.5, metal=0.7), mat("#1c1d1d", rough=1.0)
    gx = outward * 0.37
    slab(gx - 0.075, gx + 0.075, -0.47, 0.47, 0.007, 0.0095, dark, 0)
    for i in range(24):
        slab(gx - 0.075, gx + 0.075, -0.465 + i * 0.0395, -0.446 + i * 0.0395, 0.009, 0.014, grate, 0)
    yellow = mat("#cfa02a", rough=0.75, vary=0.15, vary_scale=12)
    tx = outward * 0.7
    slab(tx - 0.15, tx + 0.15, -0.48, 0.48, 0, 0.006, yellow, 0)
    for i in range(6):
        for j in range(19):
            cylinder((tx - 0.125 + i * 0.05, -0.45 + j * 0.05, 0.005), 0.0165, 0.007, yellow, sides=10, top=0.011)


@piece("pylon")
def pylon() -> None:
    """The centre's name on a freestanding lit sign beside an entrance."""
    face = signage.panel(
        "pylon",
        520,
        760,
        "#f6efdf",
        [
            ("rect", (0, 0, 1, 0.1), ORANGE),
            ("rect", (0, 0.9, 1, 1), "#1b6b3b"),
            ("text", (0.08, 0.16, 0.92, 0.36), "HAWKER", "Inter-Black", "#8a2a14"),
            ("text", (0.08, 0.36, 0.92, 0.56), "BALANCE", "Inter-Black", "#8a2a14"),
            ("text", (0.12, 0.64, 0.88, 0.8), "FOOD CENTRE", "Inter-Bold", "#1b6b3b"),
        ],
    )
    slab(-0.5, 0.5, -0.12, 0.12, 0, 0.14, mat("#b9b2a5", rough=0.75, vary=0.12), 0.02)
    for x in (-0.44, 0.44):
        slab(x - 0.035, x + 0.035, -0.05, 0.05, 0.14, 1.72, steelwork(), 0.006)
    slab(-0.405, 0.405, -0.06, 0.06, 0.5, 1.68, mat("#33373a", rough=0.5), 0.01)
    poster((0, -0.063, 1.09), 0.78, 1.14, image_mat(face, emit=0.35))["glow"] = 1


def gate_across(outward: int) -> None:
    """The same entrance through the north or south wall."""
    group(lambda: gate(1), turn=math.pi / 2 * outward)


piece("west.gate")(lambda: gate(-1))
piece("east.gate")(lambda: gate(1))
piece("north.gate")(lambda: gate_across(1))
piece("south.gate")(lambda: gate_across(-1))


@piece("kerb")
def kerb() -> None:
    """Four tiles of kerb with the double yellow line of a road where nobody may park."""
    for i in range(4):
        slab(-2 + i, -1.006 + i, -0.09, 0.09, 0, 0.075, mat("#99938a", rough=0.85, vary=0.2, bump=0.2), 0.008)
    slab(-2, 2, 0.09, 0.36, 0, 0.012, mat("#8a857c", rough=0.85, vary=0.2), 0)
    paint = mat("#bf942b", rough=0.8, vary=0.35, vary_scale=14, second="#8f7640")
    for y in (-0.3, -0.44):
        slab(-2, 2, y - 0.03, y + 0.03, 0, 0.003, paint, 0)


@piece("kerb.far")
def far_kerb() -> None:
    """The other side of the street: the same double yellow line below a plain kerb."""
    for i in range(4):
        slab(-2 + i, -1.006 + i, 0, 0.18, 0, 0.075, mat("#99938a", rough=0.85, vary=0.2, bump=0.2), 0.008)
    paint = mat("#bf942b", rough=0.8, vary=0.35, vary_scale=14, second="#8f7640")
    for y in (0.36, 0.5):
        slab(-2, 2, y - 0.03, y + 0.03, 0, 0.003, paint, 0)


@piece("lane")
def lane() -> None:
    """One worn dash of the white line down the middle of the street."""
    slab(-1, 1, -0.05, 0.05, 0, 0.003, mat("#d8d6cf", rough=0.7, vary=0.3, vary_scale=18), 0)


@piece("inlet")
def inlet() -> None:
    """A cast-iron gully grating in the kerbside channel."""
    slab(-0.3, 0.3, 0.1, 0.34, 0.012, 0.018, mat("#5c5f60", rough=0.6, metal=0.6), 0.003)
    for i in range(9):
        slab(-0.255 + i * 0.06, -0.228 + i * 0.06, 0.13, 0.31, 0.0175, 0.019, mat("#161717", rough=1.0), 0)


@piece("manhole")
def manhole() -> None:
    """An iron cover set in the road."""
    model("water_manhole_cover", (0, 0, -0.012), width=0.62)


# --------------------------------------------------------------------------- outside


def crown(at: Vec3, height: float, turn: float, tilt: tuple[float, float] = (0, 0)) -> None:
    """A scanned crown without its own trunk, which the modelled limbs stand in for."""
    model("tree_small_02", at, height, turn=turn, tilt=tilt)
    material = bpy.data.materials.get("tree_small_02_trunk")
    if material:
        nodes, links = material.node_tree.nodes, material.node_tree.links
        links.new(
            nodes.new("ShaderNodeBsdfTransparent").outputs[0],
            next(n for n in nodes if n.type == "OUTPUT_MATERIAL").inputs[0],
        )


def street_tree(height: float, spread: float, limbs: int, seed: int) -> None:
    """A young rain tree: one trunk that forks above head height into a wide umbrella crown."""
    rng = random.Random(seed)
    bark = mat("#6e6354", rough=0.95, vary=0.25, vary_scale=40, bump=0.9, bump_scale=34)
    fork = height * 0.36
    bend = (rng.uniform(-0.1, 0.1), rng.uniform(-0.06, 0.06))
    tube([(0, 0, -0.05), (bend[0], bend[1], fork * 0.5), (0, 0, fork)], 0.15, bark, taper=(1.25, 0.95, 0.85))
    for k in range(5):
        way = k * math.tau / 5 + seed
        tube(
            [
                (0.06 * math.cos(way), 0.06 * math.sin(way), 0.2),
                (0.17 * math.cos(way), 0.17 * math.sin(way), 0.05),
                (0.36 * math.cos(way), 0.36 * math.sin(way), -0.03),
            ],
            0.06,
            bark,
            taper=(1.0, 0.9, 0.3),
        )
    for k in range(limbs):
        way = k * math.tau / limbs + rng.uniform(-0.2, 0.2) + seed
        reach = spread * rng.uniform(0.3, 0.42)
        tip = (reach * math.cos(way), reach * math.sin(way), fork + height * rng.uniform(0.1, 0.17))
        # The limb climbs into its crown, so no bare end shows below the leaves.
        tube(
            [
                (0, 0, fork - 0.12),
                (tip[0] * 0.22, tip[1] * 0.22, fork + height * 0.06),
                (tip[0] * 0.6, tip[1] * 0.6, tip[2] + height * 0.08),
            ],
            0.085,
            bark,
            taper=(1.0, 0.75, 0.2),
        )
        # Each limb carries a whole scanned crown, sunk so that its own bare stem is hidden.
        lean = rng.uniform(0.22, 0.4)
        sink = height * 0.18
        crown(
            (tip[0] * 0.8, tip[1] * 0.8, tip[2] - sink),
            height * rng.uniform(0.56, 0.66),
            way * 2.3,
            (-lean * math.sin(way), lean * math.cos(way)),
        )
    crown((0, 0, fork - height * 0.06), height * 0.7, seed * 1.3)


def palm(height: float, seed: int, count: int = 21) -> None:
    """A coconut palm: a leaning ringed trunk under a crown of long arching fronds."""
    rng = random.Random(seed)
    bark = mat("#8d7f6c", rough=0.95, vary=0.35, vary_scale=6, bump=0.7, bump_scale=26, second="#5d5143")
    lean = (rng.uniform(-0.35, 0.35), rng.uniform(-0.15, 0.2))
    path = [(lean[0] * t * t, lean[1] * t * t, height * t) for t in (0, 0.15, 0.4, 0.7, 1.0)]
    tube([(0, 0, -0.05), *path[1:]], 0.095, bark, taper=(1.75, 1.15, 1.0, 0.9, 0.85))
    for k in range(int(height / 0.1)):
        t = (k + 0.5) * 0.1 / height
        cylinder((lean[0] * t * t, lean[1] * t * t, height * t), 0.093 * (1.12 - 0.27 * t), 0.012, bark, sides=20)
    crown_at = (path[-1][0], path[-1][1], height)
    old, fresh, dry = (
        plants.leaf_mat("#3a5f26", "#6d8a3c"),
        plants.leaf_mat("#4a7a2e", "#86a548"),
        plants.leaf_mat("#8a6f3f", "#b79a5e"),
    )
    stem = mat("#9aa04c", rough=0.5)
    for k in range(count):
        share = k / count
        plants.frond(
            crown_at,
            k * 2.4 + rng.uniform(-0.2, 0.2),
            rng.uniform(1.45, 1.8) * (1 - 0.12 * share),
            dry if k < 2 else fresh if share > 0.5 else old,
            stem,
            rise=0.02 + 1.0 * share + rng.uniform(-0.08, 0.08),
            leaflets=46,
            leaf_length=0.5,
            seed=seed * 50 + k,
            slim=0.06,
        )
    for k in range(5):
        # The youngest fronds still stand almost upright in the middle.
        plants.frond(
            crown_at,
            k * 1.26 + 0.4,
            0.85,
            fresh,
            stem,
            rise=1.25,
            leaflets=26,
            leaf_length=0.26,
            seed=seed * 70 + k,
            slim=0.07,
        )
    for k in range(6):
        a = k * 1.05
        ball(
            (crown_at[0] + 0.13 * math.cos(a), crown_at[1] + 0.13 * math.sin(a), height - 0.1),
            (0.075, 0.075, 0.09),
            mat("#7f9a3a", rough=0.4, vary=0.3),
            2,
        )


def broadleaf(name: str, height: float, turn: float) -> None:
    """A whole scanned tree."""
    model(name, (0, 0, -0.03), height, turn=turn)


piece("tree.3")(lambda: broadleaf("jacaranda_tree", 5.4, 0.6))
piece("tree.4")(lambda: broadleaf("jacaranda_tree", 4.5, 3.4))
piece("palm.0")(lambda: palm(3.9, 3))
piece("palm.1")(lambda: palm(4.6, 8))
piece("tree.0")(lambda: street_tree(5.2, 3.6, 6, 1))
piece("tree.1")(lambda: street_tree(4.7, 3.2, 6, 11))
piece("tree.2")(lambda: street_tree(5.8, 4.2, 7, 12))


def shrub(seed: int) -> None:
    """A loose clump of tropical foliage growing in the grass."""
    rng = random.Random(seed)
    greens = (("#47803a", "#8ab562"), ("#5b8a34", "#a5c163"), ("#3b7440", "#79a65b"), ("#7f3a48", "#b06a6c"))
    for k in range(5):
        a, r = k * 2.4 + seed, 0.12 + 0.05 * k
        tone, tip = greens[3 if (k + seed) % 5 == 4 else (k + seed) % 3]
        plants.strap_clump(
            r * math.cos(a),
            r * math.sin(a) * 0.8,
            0,
            rng.uniform(0.34, 0.6),
            18,
            plants.leaf_mat(tone, tip),
            seed * 10 + k,
            rng.uniform(0.06, 0.11),
            0.75,
        )


for _i in range(4):
    piece(f"shrub.{_i}")(partial(shrub, _i + 1))


@piece("lamp")
def lamp() -> None:
    """A footpath lamp: a slim painted post under a frosted globe, as in many older estates."""
    paint = mat("#33413c", rough=0.45, metal=0.3, vary=0.08)
    slab(-0.12, 0.12, -0.12, 0.12, 0, 0.03, mat("#a39d91", rough=0.8), 0.01)
    lathe(
        [
            (0, 0),
            (0.075, 0.02),
            (0.075, 0.42),
            (0.05, 0.5),
            (0.04, 0.55),
            (0.032, 2.95),
            (0.05, 3.0),
            (0.05, 3.06),
            (0, 3.06),
        ],
        paint,
    )
    slab(-0.03, 0.03, -0.079, -0.07, 0.16, 0.36, mat("#53605b", rough=0.5, metal=0.4), 0.003)
    ball((0, 0, 3.22), 0.2, mat("#ece6d6", rough=0.28, sss=0.15, coat=0.4), 4)
    lathe([(0.0, 3.4), (0.07, 3.4), (0.06, 3.43), (0.015, 3.45), (0, 3.47)], paint)


@piece("bench")
def bench() -> None:
    """A park bench on the footpath."""
    timber = wood("#9a6a3a", "#6f4824")
    for i in range(4):
        slab(-0.65, 0.65, -0.2 + i * 0.105, -0.115 + i * 0.105, 0.4, 0.435, timber, 0.006)
    for x in (-0.5, 0.5):
        slab(x - 0.03, x + 0.03, -0.18, 0.2, 0, 0.4, mat("#2b2d2f", rough=0.5, metal=0.6), 0.008)


def bicycle(tone: str = "#2f7a6b") -> None:
    """A parked bicycle, side on."""
    black, frame = mat("#17181a", rough=0.6), mat(tone, rough=0.3, coat=0.6)
    for x in (-0.36, 0.36):
        tube(
            [(x + 0.24 * math.cos(a), 0, 0.26 + 0.24 * math.sin(a)) for a in [k * math.tau / 40 for k in range(40)]],
            0.017,
            black,
            is_closed=True,
        )
        for k in range(12):
            a = k * math.tau / 12
            tube(
                [(x, 0, 0.26), (x + 0.23 * math.cos(a), 0, 0.26 + 0.23 * math.sin(a))],
                0.0022,
                chrome(),
                is_smooth=False,
            )
    for low, high in (
        ((-0.36, 0.26), (-0.12, 0.58)),
        ((-0.36, 0.26), (-0.04, 0.27)),
        ((-0.04, 0.27), (-0.12, 0.62)),
        ((-0.04, 0.27), (0.24, 0.56)),
        ((-0.12, 0.57), (0.24, 0.6)),
        ((0.36, 0.26), (0.22, 0.72)),
    ):
        tube([(low[0], 0, low[1]), (high[0], 0, high[1])], 0.015, frame, is_smooth=False)
    ball((-0.13, 0, 0.66), (0.11, 0.06, 0.03), black)
    tube([(0.2, -0.2, 0.75), (0.23, -0.05, 0.75), (0.23, 0.05, 0.75), (0.2, 0.2, 0.75)], 0.012, chrome())
    slab(0.3, 0.52, -0.13, 0.13, 0.56, 0.74, mat("#a77b45", rough=0.8, bump=0.8, bump_scale=60), 0.02)


@piece("bike_rack")
def bike_rack() -> None:
    """Three galvanised hoops with two bicycles leaned against them."""
    hoop = mat("#a9b0b1", rough=0.4, metal=0.7)
    for x in (-0.75, 0.0, 0.75):
        tube(
            [(x, -0.32, 0), (x, -0.32, 0.5), (x, -0.22, 0.62), (x, 0.22, 0.62), (x, 0.32, 0.5), (x, 0.32, 0)],
            0.022,
            hoop,
        )
    group(bicycle, (-0.64, 0.0, 0), math.pi / 2 + 0.03, tilt=(0.0, 0.0))
    group(lambda: bicycle("#a8322a"), (0.1, 0.02, 0), math.pi / 2 - 0.05)


def ridge(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> None:
    """Corrugated roof sheeting that falls from ``y0`` to ``y1``, cut open along ``y0``."""
    sheet = mat("#a8aca6", rough=0.5, metal=0.35, vary=0.16, vary_scale=3, second="#8c8a7e")
    rows, pitch = 6, 0.125
    count = round((x1 - x0) / pitch) * 8
    bm = bmesh.new()
    grid = []
    for j in range(rows + 1):
        t = j / rows
        grid.append(
            [
                bm.verts.new(
                    (
                        x0 + (x1 - x0) * i / count,
                        y0 + (y1 - y0) * t,
                        z0 + (z1 - z0) * t + 0.026 * math.cos((x0 + (x1 - x0) * i / count) / pitch * math.tau),
                    )
                )
                for i in range(count + 1)
            ]
        )
    for one, two in pairwise(grid):
        for i in range(count):
            bm.faces.new((one[i], one[i + 1], two[i + 1], two[i]))
    from_bmesh(bm, sheet, name="sheet").modifiers.new("solid", "SOLIDIFY").thickness = 0.012


@piece("eave")
def eave() -> None:
    """A bay of the roof's northern edge beyond the cut: sheeting, purlins, fascia and gutter."""
    half = BAY / 2
    paint = steelwork()
    ridge(-half, half, 0.12, 1.5, COLUMN_Z + 0.62, COLUMN_Z + 0.3)
    # The section where the roof is cut away: insulation between two skins.
    slab(-half, half, 0.085, 0.12, COLUMN_Z + 0.52, COLUMN_Z + 0.6, mat("#5b5148", rough=0.9), 0)
    slab(-half, half, 0.075, 0.1, COLUMN_Z + 0.46, COLUMN_Z + 0.52, paint, 0.004)
    slab(-half, half, 1.48, 1.62, COLUMN_Z + 0.2, COLUMN_Z + 0.32, mat("#8b9190", rough=0.45, metal=0.5), 0.02)
    slab(-half, half, 1.5, 1.6, COLUMN_Z + 0.3, COLUMN_Z + 0.323, mat("#2e3130", rough=0.8), 0)


# Things that cast a sun shadow of their own.
STANDING = {"tree", "palm", "shrub", "lamp", "bench", "bike_rack", "pylon"}
# Pieces of the roof. The renderer lays one roof shadow over the whole floor instead of theirs.
AFLOAT = {"eave", "truss"}
# Pieces under the open sky, which take the crisp outdoor light.
OUTSIDE = STANDING | {"kerb", "lane", "inlet", "manhole", "eave"}
