"""Plants, planters and the water feature, built from scanned CC0 plants where one fits."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from itertools import pairwise

from kit import (
    Vec3,
    Vector,
    ball,
    bmesh,
    bpy,
    cylinder,
    from_bmesh,
    group,
    lathe,
    mat,
    model,
    prism,
    scanned,
    slab,
    tiles,
    tube,
    wood,
)


def soil() -> bpy.types.Material:
    """Potting mix."""
    return mat("#3a281c", rough=0.95, vary=0.5, vary_scale=40, bump=1.0, bump_scale=60, second="#1f140d")


def leaf_mat(
    colour: str = "#3c7a2c", back: str = "#6fa04a", rough: float = 0.38, vary: float = 0.35
) -> bpy.types.Material:
    """Glossy tropical leaf that lets some light through."""
    return mat(colour, rough=rough, sss=0.12, coat=0.12, vary=vary, vary_scale=5, second=back)


def terracotta() -> bpy.types.Material:
    """Fired clay."""
    return mat("#b5562f", rough=0.8, vary=0.15, vary_scale=8, bump=0.25, bump_scale=50)


def pot(radius: float, height: float, material: bpy.types.Material, rim: float = 0.03) -> None:
    """A tapered pot with a rolled rim, filled with soil."""
    lathe(
        [
            (0, 0),
            (radius * 0.68, 0),
            (radius * 0.94, height - rim * 1.4),
            (radius, height - rim * 1.3),
            (radius * 1.02, height),
            (radius * 0.9, height),
            (radius * 0.86, height - 0.05),
            (0, height - 0.05),
        ],
        material,
    )
    cylinder((0, 0, height - 0.055), radius * 0.86, 0.012, soil())


def blade(
    points: Sequence[Vec3],
    width: float,
    material: bpy.types.Material,
    fold: float = 0.25,
    segments: int = 10,
    droop_tip: bool = True,
) -> bpy.types.Object:
    """A single leaf along a centre line, folded at the midrib and tapering at both ends."""
    curve = [Vector(p) for p in points]

    def at(t: float) -> Vector:
        """Return the point a share of the way along the centre line, on a Catmull-Rom curve."""
        n = len(curve) - 1
        i = min(int(t * n), n - 1)
        f = t * n - i
        p0, p1, p2, p3 = curve[max(i - 1, 0)], curve[i], curve[i + 1], curve[min(i + 2, n)]
        return 0.5 * (
            (2 * p1) + (-p0 + p2) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f**3
        )

    bm = bmesh.new()
    rows = []
    for k in range(segments + 1):
        t = k / segments
        here, ahead = at(t), at(min(1, t + 0.02)) - at(max(0, t - 0.02))
        ahead.normalize()
        side = ahead.cross(Vector((0, 0, 1)))
        if side.length < 1e-3:
            side = Vector((1, 0, 0))
        side.normalize()
        up = side.cross(ahead)
        half = width / 2 * max(0.03, math.sin(math.pi * (0.06 + 0.94 * t) ** 0.8))
        rows.append(
            [
                bm.verts.new(here - side * half + up * half * fold),
                bm.verts.new(here),
                bm.verts.new(here + side * half + up * half * fold),
            ]
        )
    for a, b in pairwise(rows):
        for i in range(2):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    return from_bmesh(bm, material)


def frond(
    origin: Vec3,
    angle: float,
    length: float,
    material: bpy.types.Material,
    stem: bpy.types.Material,
    rise: float = 0.55,
    leaflets: int = 16,
    leaf_length: float = 0.2,
    seed: int = 0,
    slim: float = 0.17,
) -> None:
    """A feathered palm frond arching out from a crown."""
    rng = random.Random(seed)
    c, s = math.cos(angle), math.sin(angle)
    ox, oy, oz = origin
    spine = []
    for k in range(13):
        t = k / 12
        out = length * (t - 0.12 * t * t)
        spine.append((ox + c * out, oy + s * out, oz + length * (rise * t * 1.5 - 1.05 * t * t * (0.9 - rise * 0.3))))
    tube(spine, 0.008, stem, taper=[1 - 0.8 * k / 12 for k in range(13)])
    for k in range(leaflets):
        t = 0.16 + 0.82 * k / (leaflets - 1)
        i = min(int(t * 12), 11)
        f = t * 12 - i
        base = Vector(spine[i]).lerp(Vector(spine[i + 1]), f)
        size = leaf_length * math.sin(math.pi * (0.18 + 0.75 * t)) * rng.uniform(0.9, 1.1)
        for side in (-1, 1):
            dx, dy = c * 0.75 - s * side, s * 0.75 + c * side
            norm = math.hypot(dx, dy)
            dx, dy = dx / norm, dy / norm
            blade(
                [
                    base,
                    base + Vector((dx * size * 0.5, dy * size * 0.5, size * 0.1)),
                    base + Vector((dx * size, dy * size, -size * 0.32)),
                ],
                size * slim,
                material,
                0.2,
                5,
            )


def areca(height: float = 1.5, seed: int = 2) -> None:
    """An areca palm: several ringed canes with arching fronds."""
    rng = random.Random(seed)
    green, light = leaf_mat("#3f8a2e", "#7db045"), leaf_mat("#6aa83a", "#a6c552")
    cane = mat("#9aa848", rough=0.5, vary=0.3, vary_scale=20, second="#6f8a35")
    for i in range(5):
        a = i * 1.26 + 0.3
        x, y = 0.08 * math.cos(a), 0.08 * math.sin(a)
        top = height * rng.uniform(0.32, 0.55)
        tx, ty = x * 2.1, y * 2.1
        tube([(x, y, 0), (x * 1.4, y * 1.4, top * 0.5), (tx, ty, top)], 0.018, cane)
        for k in range(5):
            frond(
                (tx, ty, top),
                a + k * 1.32 + rng.uniform(-0.3, 0.3),
                height * rng.uniform(0.3, 0.42),
                light if (i + k) % 3 == 0 else green,
                cane,
                rise=rng.uniform(0.75, 1.15),
                leaflets=13,
                leaf_length=height * 0.15,
                seed=i * 9 + k,
            )


def strap_clump(
    x: float,
    y: float,
    z: float,
    height: float,
    count: int,
    material: bpy.types.Material,
    seed: int,
    width: float = 0.045,
    spread: float = 0.5,
) -> None:
    """A rosette of arching strap leaves (pandan, spider lily)."""
    rng = random.Random(seed)
    for k in range(count):
        a = k * 2.4 + rng.uniform(-0.2, 0.2)
        lean = spread * (0.25 + 0.75 * k / count) * rng.uniform(0.85, 1.15)
        tall = height * (1.0 - 0.45 * k / count) * rng.uniform(0.85, 1.1)
        c, s = math.cos(a), math.sin(a)
        blade(
            [
                (x, y, z),
                (x + c * lean * height * 0.4, y + s * lean * height * 0.4, z + tall * 0.65),
                (x + c * lean * height * 0.85, y + s * lean * height * 0.85, z + tall * 0.95),
                (x + c * lean * height * 1.25, y + s * lean * height * 1.25, z + tall * 0.75),
            ],
            width * rng.uniform(0.85, 1.1),
            material,
            0.45,
            9,
        )


def banana(x: float, y: float, z: float, height: float, seed: int = 1, count: int = 10) -> None:
    """A banana plant: long paddles that arch out of one stem and hang at their tips."""
    rng = random.Random(seed)
    stem = mat("#8fa04a", rough=0.5, vary=0.35, vary_scale=8, second="#6a5a2e")
    tube([(x, y, z), (x + 0.02, y, z + height * 0.28), (x, y, z + height * 0.46)], 0.055, stem, taper=[1.2, 1.0, 0.7])
    for k in range(count):
        a = k * 2.4 + rng.uniform(-0.25, 0.25)
        c, s = math.cos(a), math.sin(a)
        youth = k / count
        reach = height * rng.uniform(0.5, 0.62) * (1.05 - 0.35 * youth)
        lift = height * (0.26 + 0.34 * youth)
        tone = leaf_mat(*(("#3c7f2b", "#79ae45"), ("#4c9134", "#8bbd50"), ("#356f2a", "#6a9d40"))[k % 3], 0.34)
        base = Vector((x, y, z + height * 0.44))

        def at(
            out: float,
            up: float,
            base: Vector = base,
            c: float = c,
            s: float = s,
            reach: float = reach,
            lift: float = lift,
        ) -> tuple[float, float, float]:
            """Return the point a share of the leaf's reach out and a share of its lift up."""
            return (base.x + c * reach * out, base.y + s * reach * out, base.z + lift * up)

        # A bare stalk first, then the paddle; its two halves fold up a little along the midrib.
        tube(
            [tuple(base), at(0.12, 0.45), at(0.26, 0.78), at(0.6, 1.0), at(0.96, 0.62)],
            0.009,
            mat("#b9cc74", rough=0.5),
            taper=[1.8, 1.5, 1.1, 0.7, 0.3],
        )
        blade([at(0.2, 0.68), at(0.42, 0.95), at(0.72, 0.95), at(1.0, 0.5)], height * 0.17, tone, 0.2, 18)


def flower(
    x: float,
    y: float,
    z: float,
    size: float,
    petals: bpy.types.Material,
    centre: bpy.types.Material,
    count: int = 5,
    tilt: tuple[float, float] = (0.0, 0.0),
    turn: float = 0.0,
    cup: float = 0.35,
) -> bpy.types.Object:
    """An open five-petal flower."""

    def build() -> None:
        """Model the petals round the centre."""
        for k in range(count):
            a = k * 2 * math.pi / count
            c, s = math.cos(a), math.sin(a)
            blade(
                [(0, 0, 0), (c * size * 0.4, s * size * 0.4, size * cup * 0.6), (c * size, s * size, size * cup)],
                size * 0.85,
                petals,
                0.1,
                6,
            )
        ball((0, 0, size * 0.1), size * 0.2, centre, 1)

    return group(build, (x, y, z), turn, tilt=tilt)


def bush_leaves(
    points: Sequence[Vec3],
    size: float,
    material: bpy.types.Material,
    seed: int,
    second: bpy.types.Material | None = None,
) -> None:
    """Loose leaves pointing outwards at each point; shared meshes keep it light."""
    rng = random.Random(seed)
    protos = []
    for tone in (material, second or material):
        obj = blade([(0, 0, 0), (0.5, 0, 0.12), (1, 0, -0.08)], 0.55, tone, 0.18, 6)
        obj.location = (0, 0, -50)
        protos.append(obj)
    for x, y, z in points:
        source = protos[rng.random() < 0.35]
        leaf = bpy.data.objects.new("leaf", source.data)
        bpy.context.scene.collection.objects.link(leaf)
        leaf.location = (x, y, z)
        leaf.rotation_euler = (rng.uniform(-0.7, 0.7), rng.uniform(-0.6, 0.5), rng.uniform(0, 6.28))
        leaf.scale = (size * rng.uniform(0.75, 1.25),) * 3


def mixed_row(x0: float, x1: float, z: float, count: int, height: float, seed: int) -> None:
    """A lush planted strip of ferns, calathea, anthurium and pandan."""
    rng = random.Random(seed)
    for i in range(count):
        x = x0 + (x1 - x0) * (i + 0.5) / count + rng.uniform(-0.03, 0.03)
        y = rng.uniform(-0.05, 0.05)
        kind = i % 4
        if kind == 0:
            model("fern_02", (x, y, z), height=height * 0.85, turn=rng.uniform(0, 6), only=_single)
        elif kind == 1:
            strap_clump(x, y, z, height * 0.8, 15, leaf_mat("#3f7d3a", "#8cb86a"), seed + i, 0.095, 0.75)
        elif kind == 2:
            strap_clump(x, y, z, height * 0.95, 16, leaf_mat("#4b8f34", "#86b552"), seed + i, 0.035, 0.55)
        else:
            strap_clump(x, y, z, height * 0.75, 14, leaf_mat("#7a3346", "#a85a5f"), seed + i, 0.08, 0.7)


def _single(name: str) -> bool:
    """Keep the first plant of a scanned set (its lowest letter suffix)."""
    lowered = name.lower()
    return not any(lowered.endswith(f"_{c}") or f"_{c}_" in lowered for c in "bcdefgh")


def _first_periwinkle(name: str) -> bool:
    """Keep the most detailed copy of the first periwinkle plant."""
    return "_01_LOD0" in name


def vase_flowers() -> None:
    """A small glass vase of gerbera-like flowers."""
    lathe(
        [(0, 0), (0.035, 0), (0.045, 0.05), (0.028, 0.12), (0.034, 0.15), (0.028, 0.15), (0.022, 0.12), (0, 0.02)],
        mat("#4f8fa6", rough=0.1, coat=0.8),
    )
    stem = mat("#4f8a35", rough=0.5)
    colours = ("#e2462f", "#f3b52a", "#ef7da0", "#f6efe2", "#e8752c")
    for i in range(7):
        a = i * 2.4
        r = 0.03 + 0.012 * i
        x, y, z = r * math.cos(a), r * math.sin(a), 0.33 - 0.014 * i
        tube([(0, 0, 0.1), (x * 0.5, y * 0.5, 0.22), (x, y, z)], 0.003, stem)
        flower(
            x,
            y,
            z,
            0.04,
            mat(colours[i % 5], rough=0.6, sss=0.2),
            mat("#6b4516", rough=0.8),
            9,
            (0.3 * math.sin(a), 0.3 * math.cos(a)),
            a,
        )
    for i in range(6):
        a = i * 1.05 + 0.4
        blade(
            [(0, 0, 0.13), (0.05 * math.cos(a), 0.05 * math.sin(a), 0.2), (0.1 * math.cos(a), 0.1 * math.sin(a), 0.19)],
            0.03,
            leaf_mat(),
        )


# --------------------------------------------------------------------------- placeables


def table_herb_planter() -> None:
    """Potted herbs in a timber box on a slim stand, with a clay pot on the shelf below."""
    timber, turned = wood("#b98550", "#85582c"), wood("#b98550", "#85582c", axis="y")
    for x in (-0.29, 0.29):
        for y in (-0.13, 0.13):
            slab(x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0, 0.6, timber, 0.004)
        slab(x - 0.012, x + 0.012, -0.112, 0.112, 0.2, 0.235, turned, 0.003)
    for k in range(3):
        slab(-0.27, 0.27, -0.115 + k * 0.08, -0.045 + k * 0.08, 0.237, 0.252, timber, 0.003)
    for y in (-0.15, 0.15):
        slab(-0.33, 0.33, y - 0.014, y + 0.014, 0.58, 0.76, timber, 0.005)
    for x in (-0.33, 0.33):
        slab(x - 0.014, x + 0.014, -0.135, 0.135, 0.581, 0.759, turned, 0.005)
    slab(-0.315, 0.315, -0.135, 0.135, 0.585, 0.73, soil(), 0)
    rng = random.Random(4)
    points = [
        (
            max(-0.3, min(0.3, rng.gauss(0, 0.15))),
            max(-0.13, min(0.13, rng.gauss(0, 0.065))),
            0.75 + abs(rng.gauss(0.06, 0.05)),
        )
        for _ in range(260)
    ]
    bush_leaves(points, 0.075, leaf_mat("#4f9a3a", "#83b850"), 5, leaf_mat("#3b7d2e", "#6fa04a"))
    for _ in range(8):
        ball(
            (rng.uniform(-0.24, 0.24), rng.uniform(-0.1, 0.06), 0.86),
            (0.013, 0.013, 0.036),
            mat("#d2281c", rough=0.2, coat=0.6),
            2,
        )
    small = group(lambda: pot(0.085, 0.13, terracotta()), (-0.12, 0, 0.252))
    small.name = "shelf pot"
    strap_clump(-0.12, 0, 0.36, 0.17, 12, leaf_mat("#5c9b3f", "#8fbd5c"), 6, 0.02, 0.6)


def tall_areca_planter() -> None:
    """An areca palm in a pale glazed pot."""
    pot(0.25, 0.42, mat("#e4ded0", rough=0.35, coat=0.3))
    group(lambda: areca(1.65), (0, 0, 0.36))


def trough(width: float, depth: float, height: float, material: bpy.types.Material) -> None:
    """A straight-sided trough filled with soil."""
    slab(-width / 2, width / 2, -depth / 2, depth / 2, 0, height, material, 0.012)
    slab(
        -width / 2 + 0.04,
        width / 2 - 0.04,
        -depth / 2 + 0.04,
        depth / 2 - 0.04,
        height - 0.005,
        height + 0.006,
        soil(),
        0,
    )


def fern_trough() -> None:
    """A row of ferns in a long stone-coloured trough."""
    trough(2.8, 0.44, 0.34, mat("#6d7a78", rough=0.55, vary=0.08, bump=0.15))
    for i in range(7):
        model(
            "fern_02",
            (-1.18 + i * 0.393, 0.02 * (i % 3 - 1), 0.34),
            height=0.5 + 0.05 * (i % 3),
            turn=i * 1.1,
            only=_single,
        )


def vine_trellis() -> None:
    """A climbing vine in flower on a diamond lattice over a timber trough."""
    trough(1.8, 0.34, 0.3, wood("#8a5a32", "#5a3719"))
    timber = wood("#9a6a3d", "#6c4522", axis="z")
    for x in (-0.82, 0.82):
        slab(x - 0.025, x + 0.025, -0.02, 0.03, 0.2, 1.75, timber, 0.005)
    slab(-0.84, 0.84, -0.02, 0.03, 1.7, 1.75, wood("#9a6a3d", "#6c4522"), 0.005)
    # Two sets of laths cross at forty-five degrees, each clipped to the width between the posts.
    left, right, foot, rise = -0.8, 0.8, 0.34, 1.35
    for i in range(-3, 12):
        for sign in (1, -1):
            start = left + i * 0.2
            run = sign * rise
            crossings = sorted(((left - start) / run, (right - start) / run))
            low, high = max(0.0, crossings[0]), min(1.0, crossings[1])
            if high > low:
                ends = [(start + run * t, 0.005, foot + rise * t) for t in (low, high)]
                tube(ends, 0.009, timber, is_smooth=False)
    rng = random.Random(8)
    points = []
    for v in range(8):
        x = -0.72 + v * 0.205
        line = [(x + 0.05 * math.sin(k * 0.9 + v), -0.02, 0.32 + k * 0.14) for k in range(11)]
        tube(line, 0.008, mat("#5c4a2a", rough=0.8))
        for px, py, pz in line:
            for _ in range(7):
                points.append((px + rng.gauss(0, 0.07), py + rng.uniform(-0.07, 0.03), pz + rng.gauss(0, 0.06)))
    bush_leaves(points, 0.1, leaf_mat("#3f8431", "#79ad4b"), 3, leaf_mat("#5b9e3c", "#93c25a"))
    for _ in range(22):
        flower(
            rng.uniform(-0.7, 0.7),
            -0.08,
            rng.uniform(0.7, 1.65),
            0.035,
            mat("#e85a9b", rough=0.6, sss=0.2),
            mat("#f6e08a", rough=0.6),
            5,
            (1.2, 0),
            rng.uniform(0, 6),
        )


def rain_garden_pot() -> None:
    """A wide glazed pot holding a small pond, with foliage and lily pads."""
    glaze = mat("#2c5a63", rough=0.18, coat=0.8, vary=0.3, vary_scale=4, second="#1b3940")
    lathe([(0, 0), (0.5, 0), (0.72, 0.36), (0.78, 0.4), (0.78, 0.44), (0.7, 0.44), (0.66, 0.36), (0, 0.36)], glaze)
    cylinder((0, 0, 0.35), 0.66, 0.012, mat("#23403a", rough=0.03, coat=1))
    model("calathea_orbifolia_01", (-0.2, 0.22, 0.35), height=0.75, only=_single)
    strap_clump(0.26, 0.24, 0.35, 0.85, 16, leaf_mat("#4b8f34", "#86b552"), 4, 0.045, 0.5)
    model("fern_02", (0.36, -0.2, 0.35), height=0.42, only=_single)
    model("anthurium_botany_01", (-0.34, -0.16, 0.35), height=0.48, only=_single)
    rng = random.Random(3)
    for _ in range(9):
        a, r = rng.uniform(0, 6.28), rng.uniform(0.1, 0.55)
        pad = prism(
            [(0.075 * math.cos(t), 0.075 * math.sin(t)) for t in [0.3 + k * 5.7 / 16 for k in range(17)]] + [(0, 0)],
            0,
            0.004,
            leaf_mat("#4f8f3c", "#7fb35a"),
            0,
        )
        pad.location = (r * math.cos(a), r * math.sin(a) - 0.05, 0.364)
        pad.rotation_euler.z = a
    flower(0.05, -0.3, 0.37, 0.08, mat("#f2a9c4", rough=0.5, sss=0.3), mat("#f3c33a", rough=0.6), 11, cup=0.8)


def hanging_pothos() -> None:
    """A pothos trailing from a basket on a cord that fades out towards the roof."""
    z = 2.05
    lathe(
        [(0, z - 0.2), (0.1, z - 0.19), (0.17, z - 0.08), (0.19, z), (0.175, z), (0.15, z - 0.08), (0, z - 0.1)],
        mat("#a9713a", rough=0.8, vary=0.3, bump=0.8, bump_scale=40),
    )
    for i in range(3):
        a = i * 2.09
        tube(
            [(0.18 * math.cos(a), 0.18 * math.sin(a), z), (0, 0, z + 0.38)],
            0.004,
            mat("#d9cdb2", rough=0.9),
            is_smooth=False,
        )
    for i in range(12):
        # One cord up to the roof, fading out with it.
        tube(
            [(0, 0, z + 0.38 + i * 0.11), (0, 0, z + 0.49 + i * 0.11)],
            0.005,
            mat("#d9cdb2", rough=0.9, alpha=round(min(1.0, (1 - i / 12) * 1.4), 2)),
            is_smooth=False,
        )
    rng = random.Random(6)
    points = [(rng.gauss(0, 0.11), rng.gauss(0, 0.11), z + abs(rng.gauss(0.03, 0.05))) for _ in range(70)]
    for v in range(9):
        a = v * 0.7
        length = rng.uniform(0.3, 0.7)
        for k in range(9):
            t = k / 8
            points.append(
                (
                    (0.19 + 0.03 * math.sin(t * 5 + v)) * math.cos(a) + rng.gauss(0, 0.012),
                    (0.19 + 0.03 * math.sin(t * 5 + v)) * math.sin(a),
                    z - t * length,
                )
            )
        tube(
            [
                (0.19 * math.cos(a), 0.19 * math.sin(a), z),
                (0.21 * math.cos(a), 0.21 * math.sin(a), z - length * 0.5),
                (0.19 * math.cos(a), 0.19 * math.sin(a), z - length),
            ],
            0.004,
            mat("#7da04b", rough=0.6),
        )
    bush_leaves(points, 0.12, leaf_mat("#5c9f3a", "#b9cf6c"), 7, leaf_mat("#8dbb50", "#d3de8d"))


def dwarf_banana_planter() -> None:
    """Two banana plants over ferns in a round concrete pot."""
    pot(0.5, 0.5, mat("#7d8a86", rough=0.6, vary=0.1, bump=0.2))
    banana(0.0, 0.05, 0.44, 1.75, 3, 9)
    banana(-0.2, -0.12, 0.44, 0.95, 5, 6)
    for i in range(5):
        a = 3.5 + i * 0.6
        model("fern_02", (0.34 * math.cos(a), 0.34 * math.sin(a), 0.44), height=0.28, turn=i, only=_single)


def pandan_border_bed() -> None:
    """A tiled bed with a row of pandan clumps."""
    trough(3.8, 0.56, 0.3, tiles("#b8512b", "#d9c6ad", 0.22, "#a34423", height=0.075))
    slab(-1.92, 1.92, -0.3, -0.24, 0.3, 0.33, mat("#d9cfbb", rough=0.6, bump=0.2), 0.01)
    slab(-1.92, 1.92, 0.24, 0.3, 0.3, 0.33, mat("#d9cfbb", rough=0.6, bump=0.2), 0.01)
    for i in range(11):
        strap_clump(
            -1.72 + i * 0.344,
            0.03 * (i % 3 - 1),
            0.3,
            0.62 + 0.08 * (i % 3),
            20,
            leaf_mat("#4a9333", "#93c25a") if i % 2 else leaf_mat("#5fa83c", "#a5cf66"),
            i,
            0.05,
            0.5,
        )


def frangipani_tree_planter() -> None:
    """A frangipani in flower in a square planter, with ferns at its foot."""
    trough(1.2, 1.2, 0.4, mat("#cfc6b3", rough=0.7, vary=0.06, bump=0.25))
    bark = mat("#8d857a", rough=0.8, vary=0.25, vary_scale=14, bump=0.4)
    rng = random.Random(12)
    tips = []

    def branch(base: Vector, direction: Vector, length: float, radius: float, depth: int) -> None:
        """Grow one branch and, until ``depth`` runs out, the forks at its end."""
        end = base + direction * length
        middle = base + direction * length * 0.5 + Vector((rng.uniform(-0.03, 0.03), rng.uniform(-0.03, 0.03), -0.02))
        tube([base, middle, end], radius, bark, taper=[1, 0.88, 0.8])
        if depth == 0:
            tips.append(end)
            return
        for k in range(2 + (depth == 3)):
            a = rng.uniform(0, 1) + k * 2 * math.pi / (2 + (depth == 3))
            turned = (direction * 0.75 + Vector((math.cos(a), math.sin(a), 0.25)) * 0.75).normalized()
            branch(end, turned, length * 0.72, radius * 0.72, depth - 1)

    branch(Vector((0, 0, 0.36)), Vector((0.05, 0, 1)).normalized(), 0.5, 0.05, 3)
    for end in tips:
        for k in range(11):
            a = k * 2.4
            c, s = math.cos(a), math.sin(a)
            size = rng.uniform(0.2, 0.3)
            blade(
                [
                    end,
                    end + Vector((c * size * 0.5, s * size * 0.5, 0.07)),
                    end + Vector((c * size, s * size, -0.0 + rng.uniform(-0.04, 0.05))),
                ],
                size * 0.3,
                leaf_mat("#3f8a34", "#7bb050"),
                0.18,
                7,
            )
        for k in range(5):
            a = k * 1.256 + rng.uniform(0, 1)
            flower(
                end.x + 0.055 * math.cos(a),
                end.y + 0.055 * math.sin(a),
                end.z + 0.07,
                0.048,
                mat("#fdf6df", rough=0.5, sss=0.3, second="#f5c93f", vary=0.2),
                mat("#f0b01e", rough=0.6),
                5,
                (0.35 * math.sin(a), 0.35 * math.cos(a)),
                a,
            )
    for i in range(6):
        model(
            "periwinkle_plant" if i % 2 else "fern_02",
            (rng.uniform(-0.42, 0.42), rng.uniform(-0.45, -0.1), 0.4),
            height=0.2,
            only=_first_periwinkle if i % 2 else _single,
        )


def bougainvillea_arch() -> None:
    """A steel arch smothered in magenta bougainvillea, rooted in two clay pots."""
    steel_tone = mat("#2a3a33", rough=0.4, metal=0.5)
    for y in (-0.16, 0.16):
        arc = [(-1.3, y, 0), (-1.3, y, 1.0), (-1.05, y, 1.6), (0, y, 1.95), (1.05, y, 1.6), (1.3, y, 1.0), (1.3, y, 0)]
        tube(arc, 0.018, steel_tone)
    rng = random.Random(9)
    leaves: list[Vec3] = []
    blooms: list[Vec3] = []
    for _ in range(620):
        t = rng.random()
        a = math.pi * t
        x, z = -1.3 * math.cos(a), 0.55 + 1.38 * math.sin(a) ** 0.75
        if z < 0.75 and rng.random() < 0.55:
            continue
        point = (x + rng.gauss(0, 0.09), rng.gauss(0, 0.15), z + rng.gauss(0.03, 0.09))
        (blooms if rng.random() < 0.56 else leaves).append(point)
    bush_leaves(leaves, 0.1, leaf_mat("#3c7d30", "#6fa84a"), 2)
    bract = mat("#d42a83", rough=0.65, sss=0.25, vary=0.2, second="#a8196a")
    pale = mat("#ec5aa6", rough=0.65, sss=0.25, vary=0.1)
    bush_leaves(blooms, 0.095, bract, 3, pale)
    bush_leaves([(p[0] + 0.02, p[1] - 0.02, p[2] + 0.03) for p in blooms], 0.085, bract, 4, pale)
    for x in (-1.3, 1.3):
        group(lambda: pot(0.17, 0.3, terracotta()), (x, 0, 0))
        tube([(x, 0, 0.25), (x + 0.03, 0.02, 0.6), (x, 0, 1.0)], 0.02, mat("#6b563a", rough=0.9))


def water_feature(phase: float) -> None:
    """A tiled pool round a granite sphere that water wells out of; ``phase`` (0-1) is one loop."""
    turn = phase * 2 * math.pi
    slab(-0.93, 0.93, -0.93, 0.93, 0, 0.12, tiles("#3f8a8c", "#c9d6d0", 0.12, "#2f7479"), 0.004)
    for x0, x1, y0, y1 in (
        (-0.93, 0.93, 0.8, 0.93),
        (-0.93, 0.93, -0.93, -0.8),
        (-0.93, -0.8, -0.8, 0.8),
        (0.8, 0.93, -0.8, 0.8),
    ):
        slab(x0, x1, y0, y1, 0.12, 0.34, tiles("#2f7479", "#c9d6d0", 0.077, "#28666c"), 0)
    coping = mat("#cfc6b3", rough=0.6, vary=0.1, bump=0.25)
    for x0, x1, y0, y1 in (
        (-0.96, 0.96, 0.78, 0.96),
        (-0.96, 0.96, -0.96, -0.78),
        (-0.96, -0.78, -0.775, 0.775),
        (0.78, 0.96, -0.775, 0.775),
    ):
        slab(x0, x1, y0, y1, 0.34, 0.4, coping, 0.012)
    rng = random.Random(4)
    # Crossing wavelets of whole cycles per loop, so the last frame runs into the first.
    waves = [
        (rng.uniform(0, 6.28), rng.uniform(9, 24), rng.choice((-2, -1, 1, 2)), rng.uniform(0, 6.28)) for _ in range(9)
    ]
    steps = 130
    bm = bmesh.new()
    grid = []
    for i in range(steps + 1):
        row = []
        for j in range(steps + 1):
            x, y = -0.8 + 1.6 * i / steps, -0.8 + 1.6 * j / steps
            r = math.hypot(x, y)
            swell = 0.0042 * math.sin((r * 7.0 - 2 * phase) * 2 * math.pi) * math.exp(-max(0.0, r - 0.3) * 3.2)
            chop = (
                sum(
                    math.sin((x * math.cos(way) + y * math.sin(way)) * size + beat * turn + shift) / size
                    for way, size, beat, shift in waves
                )
                * 0.0075
            )
            row.append(bm.verts.new((x, y, 0.29 + swell + chop)))
        grid.append(row)
    for a, b in pairwise(grid):
        for j in range(steps):
            face = bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
            face.smooth = True
    from_bmesh(bm, mat("#1f6a70", rough=0.03, coat=1.0, alpha=0.42))
    cylinder((0, 0, 0.12), 0.2, 0.16, mat("#6f6c66", rough=0.4, vary=0.2, bump=0.2))
    group(
        lambda: ball(
            (0, 0, 0),
            0.33,
            scanned("granite_tile", 0.8, tint="#6d6a66", tint_amount=0.45, rough_shift=-0.35, bump=0.0, value=0.9),
            5,
        ),
        (0, 0, 0.5),
    )
    # The film of water running down the stone: a skin whose thickness ripples as it slides.
    film = bmesh.new()
    bmesh.ops.create_uvsphere(film, u_segments=96, v_segments=64, radius=1)
    for vert in film.verts:
        way, down = math.atan2(vert.co.y, vert.co.x), math.acos(max(-1, min(1, vert.co.z)))
        ripple = math.sin(down * 17 - turn * 2 + 1.3 * math.sin(way * 3)) + 0.7 * math.sin(way * 11 + down * 5 - turn)
        vert.co *= 0.337 + 0.0028 * ripple * min(1, down * 1.5)
    for face in film.faces:
        face.smooth = True
    skin = from_bmesh(film, mat("#dceef0", rough=0.02, coat=1.0, alpha=0.2))
    skin.location = (0, 0, 0.5)
    water = mat("#e9f5f6", rough=0.04, coat=1.0, alpha=0.5)
    ball((0, 0, 0.835), (0.085, 0.085, 0.022 + 0.005 * math.sin(turn)), water, 3)
    foam = mat("#f4fafa", rough=0.35, alpha=0.75)
    for _ in range(120):
        way = rng.uniform(0, 6.28)
        # Bubbles drift out from the stone and burst within the loop.
        age = (rng.random() + phase) % 1
        r = 0.27 + 0.1 * age + rng.uniform(-0.015, 0.02)
        size = rng.uniform(0.004, 0.011) * (1 - age * 0.8)
        ball((r * math.cos(way), r * math.sin(way), 0.294), (size, size, size * 0.6), foam, 1)
    for x, y, s, way in (
        (0.56, 0.6, 1.0, 0.4),
        (0.42, 0.68, 0.7, 2.1),
        (0.68, 0.44, 0.75, 4.0),
        (-0.62, -0.5, 0.9, 1.2),
        (-0.5, -0.66, 0.6, 5.2),
    ):
        bob = 0.008 * math.sin(turn + way)
        pad = prism(
            [(0.1 * s * math.cos(t), 0.1 * s * math.sin(t)) for t in [0.3 + q * 5.7 / 22 for q in range(23)]]
            + [(0, 0)],
            0,
            0.004,
            leaf_mat("#3f7a35", "#79a852"),
            0,
        )
        pad.location = (x + bob, y, 0.302)
        pad.rotation_euler.z = way
    flower(0.5, 0.57, 0.31, 0.065, mat("#f2b6cb", rough=0.5, sss=0.3), mat("#f3c33a", rough=0.6), 11, cup=0.8)


PLACEABLES = (
    ("table-herb-planter", 1, 1, table_herb_planter, {"spins": 2}),
    ("tall-areca-planter", 1, 1, tall_areca_planter, {"spins": 1}),
    ("fern-trough", 3, 1, fern_trough, {"spins": 2}),
    ("vine-trellis", 2, 1, vine_trellis, {"spins": 4}),
    ("rain-garden-pot", 2, 2, rain_garden_pot, {"spins": 1}),
    ("hanging-pothos", 1, 1, hanging_pothos, {"spins": 1, "band": "over"}),
    ("dwarf-banana-planter", 2, 2, dwarf_banana_planter, {"spins": 1}),
    ("pandan-border-bed", 4, 1, pandan_border_bed, {"spins": 2}),
    ("frangipani-tree-planter", 2, 2, frangipani_tree_planter, {"spins": 1}),
    ("bougainvillea-arch", 3, 1, bougainvillea_arch, {"spins": 2, "band": "over"}),
)
