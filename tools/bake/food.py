"""Models of every dish and nutrition variant, in metres, sitting on the floor at the origin.

A dish is a vessel and its food. ``serve`` is the way in: it builds a dish by name, in its stall's
ware and with any share of it still uneaten, so one builder gives the fresh serving and the
half-eaten plates seen during a meal.
"""

from __future__ import annotations

import colorsys
import math
import os
import random
from collections.abc import Callable, Sequence
from functools import partial
from typing import Any, TypeVar

import numpy as np

import kit
from kit import (
    Euler,
    Vec3,
    ball,
    box,
    bpy,
    chrome,
    created_since,
    cylinder,
    glass,
    group,
    lathe,
    plastic,
    prism,
    rounded,
    steel,
    tube,
    wood,
)
from paths import OUT
from plants import blade, leaf_mat

# The share still uneaten of the dish being built; set by ``serve``.
LEFT = 1.0
# Colour of the melamine for the dish being built; None keeps the builder's own; set by ``serve``.
WARE: str | None = None
WHITE = "#f4f1ea"
TAU = 2 * math.pi

# --------------------------------------------------------------------------- vessels


def mat(colour: kit.Colour, **finish: Any) -> bpy.types.Material:
    """The kit's material, richer in colour and less mirror-like.

    Small wet food under a bright roof otherwise reflects so much sky that gravies turn pink.
    """

    def rich(value: kit.Colour) -> kit.Colour:
        """Saturate a ``#rrggbb`` colour a little; near-greys and colour triples pass through unchanged."""
        if not isinstance(value, str):
            return value
        h, sat, val = colorsys.rgb_to_hsv(*(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)))
        boost = 1.0 if sat < 0.22 else 1.14
        return "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hsv_to_rgb(h, min(1, sat * boost), val))

    finish["coat"] = finish.get("coat", 0.0) * 0.4
    finish["rough"] = max(0.14, finish.get("rough", 0.5))
    if finish.get("second"):
        finish["second"] = rich(finish["second"])
    material = kit.mat(rich(colour), **finish)
    material.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.22
    return material


def deep(colour: str, by: float = 0.84) -> str:
    """A liquid's colour seen in depth: a little darker than a thin smear of it."""
    return "#" + "".join(f"{round(int(colour[i : i + 2], 16) * by):02x}" for i in (1, 3, 5))


def ceramic(colour: str = WHITE) -> bpy.types.Material:
    """Glazed ceramic or melamine."""
    return kit.mat(colour, rough=0.16, coat=0.6)


def plate(colour: str = WHITE, r: float = 0.128, rim: str | None = None) -> float:
    """A shallow round plate; returns the height food sits at."""
    colour, rim, r = WARE or colour, None if WARE else rim, r * 0.88
    lathe(
        [
            (0, 0),
            (r * 0.6, 0),
            (r * 0.66, 0.004),
            (r, 0.018),
            (r * 0.985, 0.022),
            (r * 0.7, 0.009),
            (r * 0.62, 0.006),
            (0, 0.006),
        ],
        ceramic(colour),
        sides=72,
    )
    if rim:
        ring_line(r * 0.95, 0.0205, 0.0014, rim)
        ring_line(r * 0.885, 0.0175, 0.0009, rim)
    return 0.007


def ring_line(r: float, z: float, thick: float, colour: str) -> None:
    """A painted line round a vessel."""
    tube(
        [(r * math.cos(a), r * math.sin(a), z) for a in [i * TAU / 40 for i in range(40)]],
        thick,
        mat(colour, rough=0.2),
        is_closed=True,
    )


def oval(colour: str = WHITE, a: float = 0.15, b: float = 0.105, rim: str | None = None) -> float:
    """An oval zi char plate."""
    colour, rim, a, b = WARE or colour, None if WARE else rim, a * 0.9, b * 0.9
    obj = lathe(
        [(0, 0), (0.6, 0), (0.66, 0.004), (1, 0.018), (0.985, 0.022), (0.72, 0.009), (0.62, 0.006), (0, 0.006)],
        ceramic(colour),
        sides=72,
    )
    obj.scale = (a, b, 1)
    if rim:
        line = tube(
            [(0.95 * math.cos(t), 0.95 * math.sin(t), 0) for t in [i * TAU / 40 for i in range(40)]],
            0.013,
            mat(rim, rough=0.2),
            is_closed=True,
        )
        line.scale = (a, b, 0.11)
        line.location.z = 0.0205
    return 0.007


def bowl(
    colour: str = WHITE, r: float = 0.098, h: float = 0.066, rim: str | None = None, inside: str | None = None
) -> float:
    """A deep noodle bowl; returns the level a broth fills to."""
    if WARE and r > 0.06:
        colour, rim = WARE, None
    lathe(
        [
            (0, 0),
            (r * 0.45, 0),
            (r * 0.47, 0.006),
            (r * 0.8, h * 0.42),
            (r, h),
            (r * 0.965, h),
            (r * 0.77, h * 0.45),
            (r * 0.4, 0.012),
            (0, 0.012),
        ],
        ceramic(colour),
        sides=72,
    )
    if inside:
        lathe([(r * 0.955, h * 0.985), (r * 0.76, h * 0.46), (r * 0.4, 0.013), (0, 0.013)], ceramic(inside), sides=72)
    if rim:
        ring_line(r * 0.985, h + 0.0005, 0.0022, rim)
    return h


def level(h: float) -> float:
    """Surface height of the food left in a bowl of rim height ``h``."""
    return h * (0.42 + 0.44 * LEFT)


def broth(
    colour: str, r: float = 0.098, h: float = 0.066, clear: float = 0.0, oil: str | None = None, seed: int = 1
) -> float:
    """A liquid surface; ``oil`` adds glistening droplets of a colour."""
    z = level(h)
    reach = r * (0.62 + 0.38 * min(1, (z / h - 0.42) / 0.58)) * 0.97
    slop = mat(deep(colour), rough=0.05, coat=1.0, alpha=1 - clear, vary=0.12, vary_scale=14)
    cylinder((0, 0, z - 0.004), reach, 0.004, slop, bevel=0.001, sides=64)
    if clear:
        cylinder((0, 0, z - 0.02), reach * 0.93, 0.004, mat(colour, rough=0.4), bevel=0.001)
    if oil:
        rng = random.Random(seed)
        for _ in range(26):
            a, d = rng.uniform(0, TAU), reach * math.sqrt(rng.random()) * 0.94
            s = rng.uniform(0.0015, 0.005)
            ball((d * math.cos(a), d * math.sin(a), z), (s, s, 0.0006), mat(oil, rough=0.05, coat=1.0), 2)
    return z


def basket() -> float:
    """A bamboo steamer with a paper liner."""
    cane = mat("#d2a566", rough=0.6, vary=0.2, vary_scale=30, second="#b07f42")
    lathe([(0, 0), (0.1, 0), (0.1, 0.045), (0.092, 0.045), (0.092, 0.012), (0, 0.012)], cane, sides=64)
    for z in (0.008, 0.038):
        tube(
            [(0.101 * math.cos(a), 0.101 * math.sin(a), z) for a in [i * TAU / 40 for i in range(40)]],
            0.003,
            mat("#b07f42", rough=0.6),
            is_closed=True,
        )
    for i in range(-8, 9):
        x = i * 0.0108
        half = math.sqrt(max(0, 0.091**2 - x * x))
        box((x, 0, 0.015), (0.0085, 2 * half, 0.003), cane, 0.001)
    cylinder((0, 0, 0.017), 0.078, 0.0008, mat("#f3ead6", rough=0.9), bevel=0.0002)
    return 0.018


def leaf_liner(rx: float = 0.118, ry: float = 0.085, z: float = 0.008, turn: float = 0.2) -> None:
    """A cut piece of banana leaf."""
    green = mat("#3f7d33", rough=0.35, coat=0.25, vary=0.25, vary_scale=60, second="#5f9d45", streak=(1, 14, 1))
    obj = prism(rounded(rx * 2, ry * 2, ry * 0.8), z, z + 0.0012, green, 0.0003)
    obj.rotation_euler.z = turn
    rib = box((0, 0, z + 0.0016), (rx * 1.95, 0.003, 0.0014), mat("#8fbb63", rough=0.5), 0.0006)
    rib.rotation_euler.z = turn


def steel_plate(r: float = 0.13) -> float:
    """A round stainless plate with a banana leaf."""
    lathe([(0, 0), (r * 0.93, 0), (r, 0.016), (r * 0.985, 0.017), (r * 0.9, 0.004), (0, 0.004)], steel(0.22), sides=72)
    leaf_liner(r * 0.82, r * 0.66, 0.005, 0.0)
    return 0.0075


def claypot() -> float:
    """A glazed clay pot with a wire-bound rim and a stub handle."""
    clay = mat("#6a4128", rough=0.45, coat=0.3, vary=0.25, vary_scale=12)
    lathe(
        [(0, 0), (0.065, 0), (0.1, 0.035), (0.103, 0.06), (0.096, 0.06), (0.092, 0.036), (0.055, 0.01), (0, 0.01)],
        clay,
        sides=64,
    )
    ring_line(0.1, 0.0605, 0.0028, "#3b2417")
    tube([(0.1, 0, 0.045), (0.14, 0, 0.056), (0.165, 0, 0.06)], 0.011, clay)
    return 0.06


def hot_plate() -> float:
    """A cast-iron oval hot plate on a timber underliner."""
    prism(
        [(0.168 * math.cos(t), 0.115 * math.sin(t)) for t in [i * TAU / 64 for i in range(64)]],
        0,
        0.014,
        wood("#9a6636", "#6b4320"),
        0.004,
    )
    obj = lathe(
        [(0, 0.014), (0.9, 0.014), (1, 0.027), (0.975, 0.029), (0.88, 0.019), (0, 0.019)],
        mat("#1f2022", rough=0.45, metal=0.5, bump=0.2, bump_scale=60),
        sides=72,
    )
    obj.scale = (0.152, 0.1, 1)
    return 0.02


def spoon(x: float, y: float, z: float, turn: float = 0.6, colour: str = "#f3efe6") -> None:
    """A Chinese soup spoon resting in a bowl."""

    def build() -> None:
        """Model the spoon around the origin."""
        ball((0, 0, 0), (0.021, 0.015, 0.007), ceramic(colour))
        tube([(0.015, 0, 0.002), (0.04, 0, 0.018), (0.075, 0, 0.036)], 0.005, ceramic(colour))

    group(build, (x, y, z), turn)


def dip(
    x: float,
    y: float,
    z: float,
    colour: str,
    r: float = 0.026,
    rim: str = WHITE,
    h: float = 0.018,
    bits: str | None = None,
) -> None:
    """A saucer of chilli, curry or gravy."""
    obj = lathe(
        [(0, 0), (r * 0.7, 0), (r, h), (r * 0.93, h), (r * 0.66, 0.003), (0, 0.003)],
        steel(0.2) if rim == "steel" else ceramic(rim),
        sides=36,
    )
    obj.location = (x, y, z)
    cylinder(
        (x, y, z + h * 0.62), r * 0.86, 0.002, mat(colour, rough=0.12, coat=0.8, vary=0.25, vary_scale=60), bevel=0.0005
    )
    if bits:
        rng = random.Random(3)
        for _ in range(14):
            a, d = rng.uniform(0, TAU), rng.uniform(0, r * 0.7)
            ball((x + d * math.cos(a), y + d * math.sin(a), z + h * 0.72), 0.0022, mat(bits, rough=0.4), 1)


# --------------------------------------------------------------------------- ingredients


def strew(
    shapes: Sequence[Callable[[], object]],
    places: Sequence[Vec3],
    seed: int = 1,
    size: tuple[float, float] = (0.85, 1.15),
    lie: float = 0.5,
) -> None:
    """Copy small shapes to many places with random turns, merged into one mesh per shape."""
    rng = random.Random(seed)
    chosen = [rng.randrange(len(shapes)) for _ in places]
    for index, shape in enumerate(shapes):
        spots = [place for place, pick in zip(places, chosen, strict=True) if pick == index]
        before = set(bpy.data.objects)
        shape()
        proto = created_since(before)[0]
        if not spots:
            bpy.data.objects.remove(proto)
            continue
        # Tubes are curves; their evaluated mesh keeps the material.
        mesh = proto.data if proto.type == "MESH" else bpy.data.meshes.new_from_object(proto)
        count = len(mesh.vertices)
        base = np.empty(count * 3, np.float64)
        mesh.vertices.foreach_get("co", base)
        base = base.reshape(-1, 3) * np.asarray(proto.scale)
        loops = np.empty(len(mesh.loops), np.int64)
        mesh.loops.foreach_get("vertex_index", loops)
        starts, sizes = np.empty(len(mesh.polygons), np.int64), np.empty(len(mesh.polygons), np.int64)
        mesh.polygons.foreach_get("loop_start", starts)
        mesh.polygons.foreach_get("loop_total", sizes)
        parts = []
        for spot in spots:
            turn = np.asarray(Euler((rng.uniform(-lie, lie), rng.uniform(-lie, lie), rng.uniform(0, TAU))).to_matrix())
            parts.append((base * rng.uniform(*size)) @ turn.T + np.asarray(spot))
        number = len(spots)
        merged = bpy.data.meshes.new("strewn")
        merged.vertices.add(count * number)
        merged.vertices.foreach_set("co", np.concatenate(parts).ravel())
        merged.loops.add(len(loops) * number)
        merged.loops.foreach_set("vertex_index", (loops[None, :] + np.arange(number)[:, None] * count).ravel())
        merged.polygons.add(len(starts) * number)
        merged.polygons.foreach_set("loop_start", (starts[None, :] + np.arange(number)[:, None] * len(loops)).ravel())
        merged.polygons.foreach_set("use_smooth", np.ones(len(starts) * number, bool))
        merged.update(calc_edges=True)
        for material in mesh.materials:
            merged.materials.append(material)
        obj = bpy.data.objects.new("strewn", merged)
        bpy.context.scene.collection.objects.link(obj)
        bpy.data.objects.remove(proto)


def heap(
    cx: float, cy: float, z: float, rx: float, ry: float, h: float, count: int, seed: int = 1, jitter: float = 0.002
) -> list[tuple[float, float, float]]:
    """Points over a mound's surface."""
    rng = random.Random(seed)
    out = []
    for _ in range(count):
        a, d = rng.uniform(0, TAU), math.sqrt(rng.random())
        out.append(
            (
                cx + rx * d * math.cos(a),
                cy + ry * d * math.sin(a),
                z + h * math.sqrt(max(0, 1 - d * d)) + rng.uniform(-jitter, jitter),
            )
        )
    return out


def flat(
    cx: float, cy: float, z: float, rx: float, ry: float, count: int, seed: int = 1, jitter: float = 0.002
) -> list[tuple[float, float, float]]:
    """Points scattered over a level patch."""
    return heap(cx, cy, z, rx, ry, 0.0, count, seed, jitter)


def mound(
    cx: float,
    cy: float,
    z: float,
    rx: float,
    ry: float,
    h: float,
    material: bpy.types.Material,
    lumps: float = 0.05,
    seed: int = 2,
) -> None:
    """A soft heap that individual pieces are strewn over."""
    ball((cx, cy, z), (rx, ry, h), material, 4, lumps, seed)


def rice(
    cx: float,
    cy: float,
    z: float,
    rx: float = 0.05,
    ry: float | None = None,
    h: float = 0.034,
    colour: str = "#f7f3e8",
    bits: Sequence[tuple[str, int]] = (),
    seed: int = 1,
    count: int = 420,
) -> None:
    """A mound of rice with separate grains; ``bits`` are (colour, count) flecks."""
    ry = ry or rx
    mound(cx, cy, z, rx * 0.97, ry * 0.97, h * 0.96, mat(colour, rough=0.6, sss=0.1), 0.04, seed)
    strew(
        [lambda: ball((0, 0, 0), (0.0042, 0.0013, 0.0012), mat(colour, rough=0.45, sss=0.15), 1)],
        heap(cx, cy, z, rx, ry, h, count, seed),
        seed,
    )
    for k, (tone, number) in enumerate(bits):
        strew(
            [partial(box, (0, 0, 0), (0.005, 0.0035, 0.003), mat(tone, rough=0.4), 0.0008)],
            heap(cx, cy, z + 0.001, rx, ry, h, number, seed + 7 + k),
            seed + k,
        )


def noodles(
    cx: float,
    cy: float,
    z: float,
    rx: float,
    ry: float,
    h: float,
    colour: str,
    count: int = 60,
    thick: float = 0.0016,
    seed: int = 1,
    squash: float = 1.0,
    gloss: float = 0.4,
    swirl: float = 0.5,
    second: str | None = None,
) -> None:
    """A tangle of noodles; ``squash`` below 1 makes flat ones."""
    rng = random.Random(seed)
    strand = mat(colour, rough=0.3, coat=gloss, vary=0.12, vary_scale=40, second=second)
    mound(cx, cy, z, rx * 0.86, ry * 0.86, h * 0.8, strand, 0.06, seed)
    for _ in range(count):
        a = rng.uniform(0, TAU)
        d = math.sqrt(rng.random()) * 0.55
        ox, oy = d * math.cos(a), d * math.sin(a)
        heading = rng.uniform(0, TAU)
        bend = rng.uniform(-1.3, 1.3) * swirl * 2
        points = []
        px, py = ox - 0.45 * math.cos(heading), oy - 0.45 * math.sin(heading)
        for _ in range(11):
            heading += bend * 0.28 + rng.uniform(-0.25, 0.25)
            px, py = px + 0.13 * math.cos(heading), py + 0.13 * math.sin(heading)
            reach = math.hypot(px, py)
            if reach > 0.97:
                px, py = px / reach * 0.97, py / reach * 0.97
                heading += 1.0
            lift = math.sqrt(max(0, 1 - min(1, px * px + py * py)))
            points.append((px * rx, py * ry, h * lift / squash + rng.uniform(-0.0006, 0.0025) / squash))
        obj = tube(points, thick, strand)
        obj.scale = (1, 1, squash)
        obj.location = (cx, cy, z)


def slices(
    x: float,
    y: float,
    z: float,
    count: int,
    material: bpy.types.Material,
    edge: bpy.types.Material | None = None,
    size: tuple[float, float] = (0.036, 0.016),
    step: tuple[float, float] = (0.0085, 0.0),
    turn: float = 0.0,
    thick: float = 0.004,
    lean: float = 0.5,
) -> None:
    """Overlapping slices of meat; ``edge`` is the skin or glaze along one side."""

    def build() -> None:
        """Lay the slices along the step, each tilted onto the one before."""
        for i in range(count):

            def one(i: int = i) -> None:
                """Model one slice with its edge."""
                prism(rounded(size[1], size[0], size[1] * 0.42, 5), 0, thick, material, 0.0008)
                if edge:
                    prism(
                        rounded(size[1] * 0.3, size[0] * 0.98, size[1] * 0.14, 4, cx=size[1] * 0.42),
                        0.0002,
                        thick + 0.0006,
                        edge,
                        0.0006,
                    )

            group(
                one,
                ((i - count / 2) * step[0], (i - count / 2) * step[1], 0.003 + (i % 2) * 0.0006),
                0.06 * math.sin(i * 2.1),
                tilt=(0, lean),
            )

    group(build, (x, y, z), turn)


def lumps(
    places: Sequence[Vec3],
    material: bpy.types.Material,
    size: float = 0.012,
    seed: int = 1,
    rough: float = 0.14,
    flatten: float = 0.75,
) -> None:
    """Irregular chunks (braised meat, fried pieces, potatoes)."""
    rng = random.Random(seed)
    for i, (x, y, z) in enumerate(places):
        s = size * rng.uniform(0.8, 1.2)
        obj = ball((x, y, z), (s * rng.uniform(0.85, 1.25), s, s * flatten), material, 3, rough, seed * 31 + i)
        obj.rotation_euler = (rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0, TAU))


def cucumber(x: float, y: float, z: float, count: int = 4, step: float = 0.012, turn: float = 0.0) -> None:
    """A row of cucumber slices."""

    def build() -> None:
        """Lay the slices in a leaning row."""
        for i in range(count):

            def one() -> None:
                """Model one slice: green skin, pale flesh and a seeded middle."""
                cylinder((0, 0, 0), 0.0145, 0.003, mat("#3f8a3a", rough=0.3, coat=0.3), bevel=0.0005, sides=28)
                cylinder(
                    (0, 0, 0.0004), 0.0132, 0.003, mat("#d6e9ae", rough=0.25, coat=0.4, sss=0.2), bevel=0.0005, sides=28
                )
                cylinder(
                    (0, 0, 0.0007),
                    0.0072,
                    0.003,
                    mat("#e6f0c4", rough=0.25, coat=0.4, vary=0.2, vary_scale=300),
                    bevel=0.0005,
                    sides=24,
                )

            group(one, (i * step, 0, 0.002), tilt=(0, 0.45))

    group(build, (x, y, z), turn)


def egg_half(
    x: float,
    y: float,
    z: float,
    turn: float = 0.0,
    is_braised: bool = False,
    is_soft: bool = False,
    size: float = 0.021,
) -> None:
    """Half a boiled egg, cut side up."""

    def build() -> None:
        """Model the white, its braised face if it has one, and the yolk."""
        white = mat("#c79462" if is_braised else "#fbf9f2", rough=0.25, coat=0.3, sss=0.1)
        lathe([(0, -0.6), (0.5, -0.48), (0.86, -0.2), (1, 0.04), (0, 0.04)], white, sides=36).scale = (
            size,
            size * 0.76,
            size * 0.7,
        )
        if is_braised:
            cylinder((0, 0, 0.001), size * 0.72, 0.0008, mat("#f3e6d0", rough=0.3), bevel=0.0002).scale = (1, 0.76, 1)
        ball(
            (size * 0.06, 0, 0.0008),
            (size * 0.5, size * 0.46, size * 0.16),
            mat("#ee8f1c" if is_soft else "#f1b432", rough=0.2 if is_soft else 0.5, coat=0.6 if is_soft else 0.0),
            3,
        )

    group(build, (x, y, z + size * 0.42), turn)


def fried_egg(x: float, y: float, z: float, r: float = 0.036) -> None:
    """A sunny-side-up egg with crisp brown edges."""
    ball((x, y, z), (r, r * 0.92, 0.0045), mat("#c98a3a", rough=0.4), 4, 0.11, 5)
    ball((x, y, z + 0.0012), (r * 0.94, r * 0.86, 0.005), mat("#fbf8ef", rough=0.22, coat=0.4), 4, 0.1, 5)
    ball((x + 0.003, y, z + 0.004), (r * 0.36, r * 0.36, 0.0085), mat("#f4a21c", rough=0.12, coat=0.8, sss=0.1), 3)


def prawn(
    x: float,
    y: float,
    z: float,
    turn: float = 0.0,
    size: float = 0.024,
    colour: str = "#ee7a3e",
    is_whole: bool = False,
) -> None:
    """A cooked prawn: a banded curl with a fan tail."""

    def build() -> None:
        """Curl the shell from overlapping bands, then add the tail and any head."""
        shell, pale = mat(colour, rough=0.2, coat=0.5, sss=0.1), mat("#fbd9c0", rough=0.25, coat=0.4, sss=0.15)
        steps = 9
        for i in range(steps):
            a = math.radians(-20 + i * 235 / steps)
            r = size * 0.62
            w = size * (0.3 - 0.018 * i)
            ball((r * math.cos(a), r * math.sin(a), w * 0.7), (w, w, w * 0.92), shell if i % 2 == 0 else pale, 2)
        a = math.radians(-20 + 235)
        tx, ty = size * 0.62 * math.cos(a), size * 0.62 * math.sin(a)
        for s in (-0.5, 0.5):
            blade(
                [
                    (tx, ty, 0.003),
                    (tx + size * 0.35 * math.cos(a + 1.4 + s), ty + size * 0.35 * math.sin(a + 1.4 + s), 0.005),
                    (tx + size * 0.62 * math.cos(a + 1.4 + s), ty + size * 0.62 * math.sin(a + 1.4 + s), 0.004),
                ],
                size * 0.34,
                shell,
                0.1,
                5,
            )
        if is_whole:
            hx, hy = size * 0.62 * math.cos(math.radians(-38)), size * 0.62 * math.sin(math.radians(-38))
            ball(
                (hx + 0.004, hy - size * 0.2, size * 0.22),
                (size * 0.3, size * 0.42, size * 0.27),
                mat("#d9562a", rough=0.2, coat=0.6),
                2,
            )
            for s in (-1, 1):
                tube(
                    [
                        (hx, hy - size * 0.5, 0.006),
                        (hx + s * 0.02, hy - size * 1.1, 0.012),
                        (hx + s * 0.035, hy - size * 1.4, 0.006),
                    ],
                    0.0007,
                    shell,
                )

    group(build, (x, y, z), turn)


def fishballs(places: Sequence[Vec3], size: float = 0.0135) -> None:
    """Smooth white fishballs."""
    for x, y, z in places:
        ball((x, y, z), size, mat("#f3f0e6", rough=0.22, coat=0.5, sss=0.2), 3, 0.015)


def greens(
    cx: float,
    cy: float,
    z: float,
    count: int = 6,
    size: float = 0.05,
    seed: int = 1,
    colour: str = "#3f8a34",
    stem: str = "#a9cf7a",
) -> None:
    """Blanched leafy greens (chye sim)."""
    rng = random.Random(seed)
    for i in range(count):
        a = rng.uniform(-0.5, 0.5) + (0 if i % 2 else 0.3)
        x, y = cx + rng.uniform(-0.008, 0.008), cy + (i - count / 2) * 0.006
        dx, dy = math.cos(a) * size, math.sin(a) * size
        tube(
            [(x - dx * 0.6, y - dy * 0.6, z + 0.002), (x, y, z + 0.004), (x + dx * 0.2, y + dy * 0.2, z + 0.005)],
            0.0026,
            mat(stem, rough=0.3, coat=0.4),
        )
        blade(
            [(x, y, z + 0.004), (x + dx * 0.4, y + dy * 0.4, z + 0.009), (x + dx * 0.85, y + dy * 0.85, z + 0.004)],
            size * 0.42,
            leaf_mat(colour, "#5da545", 0.25),
            0.25,
            7,
        )


def rings(places: Sequence[Vec3], seed: int = 1) -> None:
    """Sliced spring onion."""
    strew(
        [
            lambda: lathe(
                [(0.0016, 0), (0.0028, 0), (0.0028, 0.002), (0.0016, 0.002), (0.0016, 0)],
                mat("#5fae3c", rough=0.35, coat=0.3),
                sides=12,
            ),
            lambda: box((0, 0, 0), (0.007, 0.0018, 0.0012), mat("#3f8f34", rough=0.35), 0.0004),
        ],
        places,
        seed,
    )


def shallots(places: Sequence[Vec3], seed: int = 1) -> None:
    """Crisp fried shallots."""
    strew(
        [
            lambda: tube([(-0.004, 0, 0), (0, 0.003, 0.001), (0.004, 0, 0)], 0.0009, mat("#b36b25", rough=0.5)),
            lambda: tube([(-0.003, 0, 0), (0, -0.002, 0.001), (0.003, 0.001, 0)], 0.0011, mat("#8a4a18", rough=0.5)),
        ],
        places,
        seed,
    )


def chillies(places: Sequence[Vec3], seed: int = 1, colour: str = "#d3261a") -> None:
    """Rings of red chilli."""
    strew(
        [
            lambda: lathe(
                [(0.0016, 0), (0.0036, 0), (0.0036, 0.0018), (0.0016, 0.0018), (0.0016, 0)],
                mat(colour, rough=0.15, coat=0.7),
                sides=14,
            )
        ],
        places,
        seed,
    )


def coriander(places: Sequence[Vec3], seed: int = 1) -> None:
    """Small leaves."""
    strew(
        [lambda: blade([(-0.004, 0, 0), (0, 0, 0.0016), (0.005, 0, 0)], 0.006, leaf_mat("#3f8a30", "#6ab04a"), 0.2, 4)],
        places,
        seed,
    )


def sprouts(places: Sequence[Vec3], seed: int = 1) -> None:
    """Bean sprouts."""
    strew(
        [
            lambda: tube(
                [(-0.011, 0, 0), (0, 0.003, 0.002), (0.011, -0.001, 0)],
                0.0013,
                mat("#f6f3e6", rough=0.2, coat=0.5, sss=0.2),
            )
        ],
        places,
        seed,
    )


def peanuts(places: Sequence[Vec3], seed: int = 1, colour: str = "#b9763a") -> None:
    """Roasted peanuts."""
    strew([lambda: ball((0, 0, 0), (0.0044, 0.003, 0.0028), mat(colour, rough=0.45, coat=0.1), 2)], places, seed)


def anchovies(places: Sequence[Vec3], seed: int = 1) -> None:
    """Fried ikan bilis."""
    strew(
        [
            lambda: tube(
                [(-0.008, 0, 0), (0, 0.001, 0.001), (0.008, 0, 0)],
                0.0013,
                mat("#b98a52", rough=0.35, metal=0.2),
                taper=[1, 1.2, 0.3],
            )
        ],
        places,
        seed,
    )


def cubes(
    places: Sequence[Vec3], colour: str, size: float = 0.006, seed: int = 1, rough: float = 0.3, coat: float = 0.3
) -> None:
    """Diced pieces."""
    strew(
        [
            lambda: box(
                (0, 0, 0),
                (size, size * 0.9, size * 0.75),
                mat(colour, rough=rough, coat=coat, vary=0.1, vary_scale=60),
                size * 0.14,
            )
        ],
        places,
        seed,
    )


def puddle(
    cx: float,
    cy: float,
    z: float,
    rx: float,
    ry: float,
    colour: str,
    h: float = 0.0035,
    seed: int = 1,
    vary: float = 0.2,
) -> None:
    """A glossy pool or drizzle of sauce."""
    ball((cx, cy, z), (rx, ry, h), mat(colour, rough=0.08, coat=1.0, vary=vary, vary_scale=50), 4, 0.09, seed)


def sambal(x: float, y: float, z: float, r: float = 0.017, colour: str = "#a8200f") -> None:
    """A dollop of sambal."""
    ball(
        (x, y, z),
        (r, r * 0.85, r * 0.5),
        mat(colour, rough=0.18, coat=0.8, vary=0.45, vary_scale=120, bump=1.0, bump_scale=160),
        4,
        0.1,
        3,
    )


def lime(x: float, y: float, z: float, turn: float = 0.0) -> None:
    """Half a calamansi lime, cut side up."""

    def build() -> None:
        """Model the rind, the cut face and its eight segments."""
        ball((0, 0, 0), (0.0125, 0.0125, 0.01), mat("#4f9a2f", rough=0.3, coat=0.4), 3)
        cylinder((0, 0, 0.004), 0.0118, 0.0062, mat("#e8c25a", rough=0.15, coat=0.7, sss=0.2), bevel=0.0006)
        for i in range(8):
            a = i * TAU / 8
            box(
                (0.0055 * math.cos(a), 0.0055 * math.sin(a), 0.0104),
                (0.0095, 0.0007, 0.0005),
                mat("#fbf3d8", rough=0.4),
                0,
                a,
            )

    group(build, (x, y, z), turn, tilt=(-0.2, 0.15))


def tofu_puffs(places: Sequence[Vec3], size: float = 0.017, seed: int = 1, colour: str = "#c98f3f") -> None:
    """Fried tofu with a wrinkled skin."""
    rng = random.Random(seed)
    skin = mat(colour, rough=0.45, coat=0.15, vary=0.3, vary_scale=70, bump=0.6, bump_scale=90, second="#a4682a")
    for x, y, z in places:
        box((x, y, z), (size * 1.2, size, size * 0.75), skin, size * 0.2, rng.uniform(0, 3))


def satay(z: float, meat: str, char: str, count: int = 10, cx: float = 0.0, cy: float = 0.0, turn: float = 0.0) -> None:
    """Skewers laid side by side: marinated meat with charred edges on bamboo sticks."""

    def build() -> None:
        """Lay the skewers in rows of five, each threaded with four pieces."""
        rng = random.Random(4)
        for i in range(count):
            row, k = divmod(i, 5) if count > 6 else (0, i)
            y = (k - 2) * 0.0155 + rng.uniform(-0.001, 0.001) + row * 0.006
            z0 = row * 0.011 + 0.006
            lean = rng.uniform(-0.05, 0.05)
            tube(
                [(-0.075, y - 0.075 * lean, z0), (0.085, y + 0.085 * lean, z0)],
                0.0014,
                mat("#d9b57a", rough=0.6),
                is_smooth=False,
            )
            for j in range(4):
                x = -0.056 + j * 0.0205
                piece = ball(
                    (x, y + x * lean, z0),
                    (0.012, 0.0072, 0.006),
                    mat(meat, rough=0.28, coat=0.5, vary=0.6, vary_scale=80, second=char),
                    3,
                    0.13,
                    i * 7 + j,
                )
                piece.rotation_euler.x = rng.uniform(-0.3, 0.3)

    group(build, (cx, cy, z), turn)


def ketupat(places: Sequence[Vec3], seed: int = 1) -> None:
    """Cubes of pressed rice."""
    strew(
        [
            lambda: box(
                (0, 0, 0),
                (0.016, 0.015, 0.012),
                mat("#eef0dc", rough=0.35, coat=0.25, sss=0.15, bump=0.3, bump_scale=200),
                0.002,
            )
        ],
        places,
        seed,
        lie=0.25,
    )


def fillet(
    x: float,
    y: float,
    z: float,
    rx: float,
    ry: float,
    h: float,
    colour: str,
    char: str,
    turn: float = 0.0,
    seed: int = 1,
    crumb: float = 0.0,
) -> None:
    """A pan-fried or battered piece of meat or fish."""
    obj = ball(
        (x, y, z + h * 0.7),
        (rx, ry, h),
        mat(colour, rough=0.42, coat=0.25, vary=0.5, vary_scale=45, bump=0.7 + crumb, bump_scale=110, second=char),
        4,
        0.07,
        seed,
    )
    obj.rotation_euler.z = turn


def grill_marks(x: float, y: float, z: float, length: float, count: int, turn: float, step: float = 0.011) -> None:
    """Dark sear lines on a steak or chop."""

    def build() -> None:
        """Lay the lines side by side, the outer ones shorter."""
        for i in range(count):
            box(
                (0, (i - (count - 1) / 2) * step, 0),
                (length * (1 - abs(i - (count - 1) / 2) * 0.12), 0.0022, 0.0012),
                mat("#2a150b", rough=0.5),
                0.0005,
            )

    group(build, (x, y, z), turn)


def fries(cx: float, cy: float, z: float, count: int = 26, seed: int = 1) -> None:
    """Golden chips."""
    rng = random.Random(seed)
    for i in range(count):
        obj = box(
            (cx + rng.uniform(-0.024, 0.024), cy + rng.uniform(-0.02, 0.02), z + 0.004 + i * 0.0008),
            (0.045 * rng.uniform(0.7, 1.1), 0.0068, 0.0065),
            mat("#e8b648", rough=0.45, coat=0.15, vary=0.2, vary_scale=60, second="#c98a28"),
            0.0012,
            rng.uniform(0, 3.1),
        )
        obj.rotation_euler.x = rng.uniform(-0.3, 0.3)
        obj.rotation_euler.y = rng.uniform(-0.2, 0.2)


def coleslaw(cx: float, cy: float, z: float, seed: int = 1) -> None:
    """Shredded cabbage and carrot in dressing."""
    mound(cx, cy, z, 0.024, 0.021, 0.013, mat("#eef0d8", rough=0.35, coat=0.3), 0.1, seed)
    strew(
        [
            lambda: tube(
                [(-0.009, 0, 0), (0, 0.002, 0.002), (0.009, 0, 0)], 0.0012, mat("#f2f3dd", rough=0.3, coat=0.4)
            ),
            lambda: tube(
                [(-0.008, 0, 0), (0, 0.002, 0.002), (0.008, 0, 0)], 0.0011, mat("#e8842c", rough=0.3, coat=0.4)
            ),
            lambda: tube(
                [(-0.008, 0, 0), (0, -0.002, 0.002), (0.008, 0, 0)], 0.0011, mat("#b7d28a", rough=0.3, coat=0.4)
            ),
        ],
        heap(cx, cy, z, 0.026, 0.022, 0.015, 90, seed),
        seed,
    )


def crab(z: float, gravy: bpy.types.Material, seed: int = 1) -> None:
    """A quarter crab: shell piece, claw and jointed legs."""
    shell = mat("#d8481f", rough=0.2, coat=0.7, vary=0.3, vary_scale=30, bump=0.3, bump_scale=70, second="#f0803c")
    ball((-0.02, 0.016, z + 0.018), (0.052, 0.036, 0.022), shell, 4, 0.05, seed)
    for i in range(7):
        a = 2.0 + i * 0.32
        ball((-0.02 + 0.051 * math.cos(a), 0.016 + 0.035 * math.sin(a), z + 0.016), (0.006, 0.004, 0.004), shell, 1)
    ball((0.03, 0.0, z + 0.012), (0.024, 0.02, 0.013), mat("#fbeede", rough=0.3, coat=0.4, sss=0.2), 3, 0.08, 2)
    # Claw: a swollen palm with two fingers tipped black.
    group(
        lambda: (
            ball((0, 0, 0.014), (0.03, 0.019, 0.015), shell, 3, 0.03),
            tube(
                [(0.02, 0.008, 0.016), (0.042, 0.014, 0.018), (0.058, 0.004, 0.017)],
                0.0085,
                shell,
                taper=[1, 0.8, 0.25],
            ),
            tube(
                [(0.02, -0.009, 0.013), (0.042, -0.012, 0.013), (0.056, -0.004, 0.014)],
                0.0065,
                shell,
                taper=[1, 0.8, 0.25],
            ),
            ball((0.057, 0.0035, 0.017), 0.003, mat("#241510", rough=0.2, coat=0.6), 1),
            tube([(-0.024, 0, 0.012), (-0.045, 0.006, 0.012)], 0.009, shell, is_smooth=False),
        ),
        (0.035, -0.036, z),
        0.35,
    )
    for i in range(4):
        a = 0.35 + i * 0.36
        x, y = 0.012 + 0.01 * i, 0.034
        tube(
            [
                (x, y, z + 0.012),
                (x + 0.03 * math.cos(a), y + 0.022 * math.sin(a), z + 0.024),
                (x + 0.062 * math.cos(a - 0.4), y + 0.032 * math.sin(a), z + 0.006),
            ],
            0.0055,
            shell,
            taper=[1.0, 0.8, 0.25],
        )
    rng = random.Random(seed)
    for _ in range(9):
        a, d = rng.uniform(0, TAU), rng.uniform(0.01, 0.055)
        ball(
            (d * math.cos(a), d * 0.7 * math.sin(a), z + 0.02 + rng.uniform(0, 0.014)),
            (0.012, 0.009, 0.004),
            gravy,
            3,
            0.12,
            rng.randrange(99),
        )


def bone_ribs(places: Sequence[Vec3], colour: str, seed: int = 1) -> None:
    """Short pork ribs with bone ends."""
    rng = random.Random(seed)
    for i, (x, y, z) in enumerate(places):
        a = rng.uniform(0, 3.1)

        def rib(i: int = i) -> None:
            """Model one rib with its bone sticking out at both ends."""
            ball(
                (0, 0, 0),
                (0.026, 0.0125, 0.011),
                mat(colour, rough=0.35, coat=0.35, vary=0.35, vary_scale=60),
                3,
                0.09,
                i + 3,
            )
            tube([(-0.031, 0, 0.001), (0.031, 0, 0.001)], 0.0052, mat("#efe3cf", rough=0.5), is_smooth=False)

        group(rib, (x, y, z), a)


def glass_cup(
    liquid: str,
    h: float = 0.115,
    r: float = 0.034,
    fill: float = 0.88,
    layers: Sequence[tuple[float, str]] | None = None,
    ice: int = 0,
    straw: str | None = None,
    foam: str | None = None,
    seed: int = 1,
) -> None:
    """A tall glass drink."""
    lathe([(0, 0), (r * 0.82, 0), (r, h), (r * 0.95, h), (r * 0.79, 0.008), (0, 0.008)], glass("#e6f1f0"), sides=48)
    top = 0.008 + (h - 0.008) * fill * (0.25 + 0.75 * LEFT)
    if layers:
        z = 0.008
        for share, colour in layers:
            z2 = 0.008 + (top - 0.008) * share
            cylinder(
                (0, 0, z),
                r * (0.8 + 0.13 * z / h),
                z2 - z,
                mat(colour, rough=0.08, coat=0.5),
                top=r * (0.8 + 0.13 * z2 / h),
                bevel=0,
            )
            z = z2
    else:
        cylinder(
            (0, 0, 0.008),
            r * 0.79,
            top - 0.008,
            mat(liquid, rough=0.08, coat=0.6),
            top=r * (0.8 + 0.14 * top / h),
            bevel=0.0004,
        )
    rng = random.Random(seed)
    for _ in range(ice):
        a, d = rng.uniform(0, TAU), rng.uniform(0, r * 0.55)
        cube = box(
            (d * math.cos(a), d * math.sin(a), top + rng.uniform(-0.003, 0.004)),
            (0.017,) * 3,
            mat("#f2fafb", rough=0.05, alpha=0.6, coat=1),
            0.003,
            rng.uniform(0, 3),
        )
        cube.rotation_euler.x = rng.uniform(0, 1)
    if foam:
        bubbles(foam, r * 0.88, top)
    if straw:
        tube([(0.01, 0.006, 0.02), (-0.012, -0.004, h + 0.05)], 0.003, plastic(straw), is_smooth=False)


def bubbles(colour: str, r: float, z: float) -> None:
    """A head of foam."""
    cylinder((0, 0, z), r, 0.006, mat(colour, rough=0.6), bevel=0.002)
    strew(
        [lambda: ball((0, 0, 0), 0.0024, mat(colour, rough=0.3, coat=0.4), 1)],
        flat(0, 0, z + 0.006, r * 0.9, r * 0.9, 90, 3),
        3,
        (0.5, 1.5),
    )


def kopi_cup(liquid: str, foam: str | None = None) -> None:
    """The kopitiam cup: thick white ceramic with a green floral band, on a saucer with a spoon."""
    lathe(
        [(0, 0), (0.045, 0), (0.07, 0.012), (0.068, 0.0145), (0.044, 0.004), (0, 0.004)], ceramic("#f1efe6"), sides=56
    )
    lathe(
        [
            (0, 0.004),
            (0.026, 0.004),
            (0.028, 0.01),
            (0.042, 0.035),
            (0.044, 0.066),
            (0.0395, 0.066),
            (0.037, 0.036),
            (0.022, 0.012),
            (0, 0.012),
        ],
        ceramic("#f1efe6"),
        sides=56,
    )
    green = mat("#2f7a4a", rough=0.2)
    for i in range(12):
        a = i * TAU / 12
        ball(
            (0.0435 * math.cos(a), 0.0435 * math.sin(a), 0.05),
            (0.0035, 0.0035, 0.004),
            green if i % 2 else mat("#c4473a", rough=0.2),
            1,
        )
    ring_line(0.0445, 0.0655, 0.0011, "#2f7a4a")
    tube([(0.041, 0, 0.055), (0.063, 0, 0.056), (0.066, 0, 0.038), (0.041, 0, 0.026)], 0.0045, ceramic("#f1efe6"))
    top = 0.026 + 0.033 * LEFT
    cylinder((0, 0, 0.014), 0.024, top - 0.014, mat(liquid, rough=0.06, coat=0.8), top=0.0385, bevel=0.0005)
    if foam:
        bubbles(foam, 0.0365, top - 0.002)
    else:
        strew(
            [lambda: ball((0, 0, 0), (0.002, 0.002, 0.0008), mat(liquid, rough=0.2, coat=0.6), 1)],
            flat(0, 0, top, 0.034, 0.034, 16, 2),
            2,
        )
    tube([(-0.02, -0.056, 0.014), (0.03, -0.05, 0.014)], 0.0022, chrome(), is_smooth=False)
    ball((0.037, -0.049, 0.0145), (0.011, 0.007, 0.002), chrome())


def ribbon(points: Sequence[Vec3], width: float, colour: str) -> None:
    """A flat ribbon of cream or sauce."""
    tube(points, width, mat(colour, rough=0.12, coat=0.8))


def swirl(z: float, r0: float, r1: float, turns: float, width: float, colour: str) -> None:
    """A spiral of cream."""
    n = 30
    tube(
        [
            (
                (r0 + (r1 - r0) * i / n) * math.cos(turns * TAU * i / n),
                (r0 + (r1 - r0) * i / n) * math.sin(turns * TAU * i / n),
                z,
            )
            for i in range(n + 1)
        ],
        width,
        mat(colour, rough=0.12, coat=0.8),
    )


# --------------------------------------------------------------------------- dishes

# Either kind of dish builder: one that takes no arguments or one that takes the variant.
BuildT = TypeVar("BuildT", bound=Callable[..., None])
DISHES: dict[str, kit.Build] = {}


def dish(name: str, *variants: str) -> Callable[[BuildT], BuildT]:
    """Register a dish, or a dish with the listed variant IDs, which the builder receives."""

    def wrap(build: BuildT) -> BuildT:
        """Add the builder to ``DISHES``, once for each variant."""
        if variants:
            for variant in variants:
                DISHES[f"{name}~{variant}"] = partial(build, variant)
        else:
            DISHES[name] = build
        return build

    return wrap


# Stalls that serve on coloured melamine, as many older centres do.
STALL_WARE = {
    "bak-chor-mee": "#e4601c",
    "fishball-mee-pok": "#e4601c",
    "fried-carrot-cake": "#3f9a4c",
    "char-kway-teow": "#e79fb0",
    "economic-rice": "#f3c22e",
    "mee-goreng-mamak": "#2f8fc4",
    "mee-soto": "#5fb36a",
    "ban-mian": "#f3c22e",
    "prawn-noodle-soup": "#2f8fc4",
    "nasi-goreng": "#7cc0a0",
    "wanton-mee": "#e79fb0",
    "gado-gado": "#f3c22e",
}


def serve(name: str, left: float = 1.0) -> None:
    """Model a dish at the origin, in the ware its stall uses.

    Args:
        name: A key of ``DISHES``.
        left: The share still uneaten.
    """
    global LEFT, WARE
    LEFT, WARE = left, STALL_WARE.get(name.split("~")[0])
    try:
        DISHES[name]()
    finally:
        LEFT, WARE = 1.0, None


def photo_of(dish: str) -> str:
    """Find the render of a full plate, which menus and signs reuse as food photography.

    Args:
        dish: The dish, without a variant; the first variant stands for a dish that has several.

    Returns:
        The path of the picture.

    Raises:
        FileNotFoundError: If the dish has not been baked yet.
    """
    for name in DISHES:
        if name.split("~")[0] == dish:
            path = os.path.join(OUT, "dish", f"{name}.0.png")
            if os.path.exists(path):
                return path
    raise FileNotFoundError(f"no render of {dish}; run bake_food.py before the signs that show it")


def chicken_rice(meat: str, skin: str, seed: int) -> None:
    """Chicken rice: a rice mound, fanned chicken with skin, cucumber and chilli."""
    z = plate(rim="#2f7a4a")
    rice(-0.045, 0.02, z, 0.045, 0.043, 0.036, "#f3e6c0", seed=seed)
    cucumber(-0.012, -0.05, z, 6, 0.012, 0.1)
    slices(
        0.045,
        0.0,
        z + 0.005,
        8,
        mat(meat, rough=0.3, coat=0.35, vary=0.12, vary_scale=60),
        mat(skin, rough=0.2, coat=0.7, vary=0.3, vary_scale=40),
        (0.052, 0.022),
        (0.0088, 0.002),
        -0.25,
    )
    puddle(0.05, -0.004, z + 0.001, 0.045, 0.034, "#7a4a20", 0.0025)
    coriander(flat(0.05, 0.004, z + 0.02, 0.018, 0.014, 9, seed), seed)
    dip(-0.07, -0.05, z + 0.004, "#cf3a16", 0.021, bits="#f3c98a")


dish("poached-chicken-rice")(lambda: chicken_rice("#f6e9d3", "#f0d48e", 1))
dish("roast-chicken-rice")(lambda: chicken_rice("#efd6b4", "#a8521a", 2))


@dish("soya-tofu-rice")
def soya_tofu_rice() -> None:
    """Vegetarian rice: fanned soya-braised tofu beside seasoned rice, with cucumber and greens."""
    z = plate(rim="#2f7a4a")
    rice(-0.045, 0.02, z, 0.045, 0.043, 0.036, "#f3e6c0", seed=3)
    slices(
        0.045,
        0.0,
        z + 0.005,
        7,
        mat("#d9a866", rough=0.45, vary=0.2, vary_scale=60, bump=0.4),
        mat("#9a5a20", rough=0.35, coat=0.4),
        (0.048, 0.024),
        (0.01, 0.001),
        -0.2,
    )
    puddle(0.05, -0.006, z + 0.001, 0.042, 0.03, "#6b3d18", 0.0025)
    cucumber(-0.015, -0.052, z, 6, 0.012, 0.05)
    greens(0.03, 0.06, z, 4, 0.045, 2)


def congee(tone: str = "#f4efe0") -> float:
    """A bowl of smooth congee; returns its surface height."""
    h = bowl("#eef1f2", rim="#2b5c9a")
    z = broth(tone, h=h)
    ball(
        (0, 0, z - 0.004),
        (0.084, 0.084, 0.007),
        mat(tone, rough=0.22, coat=0.4, sss=0.1, bump=0.5, bump_scale=90),
        4,
        0.03,
    )
    return z + 0.002


@dish("chicken-congee")
def chicken_congee() -> None:
    """Chicken congee: shredded chicken, spring onion and fried shallots."""
    z = congee()
    strew(
        [lambda: tube([(-0.013, 0, 0), (0, 0.003, 0.002), (0.013, 0, 0)], 0.003, mat("#ecd9b8", rough=0.4))],
        heap(0, 0, z, 0.036, 0.03, 0.008, 26, 2),
        2,
    )
    rings(flat(0.01, -0.01, z + 0.007, 0.035, 0.03, 24, 3))
    shallots(flat(-0.02, 0.016, z + 0.007, 0.02, 0.018, 20, 4))
    spoon(0.045, -0.045, z + 0.008, -0.7)


@dish("century-egg-porridge")
def century_egg_porridge() -> None:
    """Century egg porridge: dark wedges of preserved egg and minced pork."""
    z = congee()
    for i in range(5):
        a = i * 1.1 + 0.3
        egg = ball(
            (0.034 * math.cos(a), 0.03 * math.sin(a), z + 0.006),
            (0.015, 0.009, 0.009),
            mat("#2f3a35", rough=0.1, coat=0.9, vary=0.4, vary_scale=60, second="#6d5a2c"),
            3,
        )
        egg.rotation_euler.z = a
    lumps(flat(0, 0, z + 0.004, 0.02, 0.02, 9, 2), mat("#c9a48a", rough=0.5), 0.0062, 2)
    rings(flat(0, 0, z + 0.008, 0.05, 0.045, 30, 3))
    spoon(0.048, -0.045, z + 0.008, -0.7)


@dish("fish-porridge", "fish-porridge-fried", "fish-porridge-sliced")
def fish_porridge(v: str) -> None:
    """Fish porridge with sliced or battered fish, by the variant."""
    z = congee()
    if v.endswith("fried"):
        lumps(
            heap(0, 0.004, z + 0.002, 0.036, 0.032, 0.012, 9, 3),
            mat("#cf8f3a", rough=0.5, vary=0.4, vary_scale=60, bump=0.8, bump_scale=110, second="#a3621f"),
            0.0145,
            3,
            0.16,
            0.6,
        )
    else:
        slices(
            0,
            0,
            z + 0.003,
            7,
            mat("#f7f2ea", rough=0.25, coat=0.4, sss=0.2),
            mat("#b9b2ab", rough=0.3),
            (0.034, 0.018),
            (0.011, 0.002),
            0.4,
        )
        slices(
            0.004,
            0.024,
            z + 0.002,
            4,
            mat("#f7f2ea", rough=0.25, coat=0.4, sss=0.2),
            mat("#b9b2ab", rough=0.3),
            (0.03, 0.016),
            (0.011, 0.002),
            -0.3,
        )
    rings(flat(0, 0, z + 0.013, 0.05, 0.045, 26, 3))
    shallots(flat(0.0, -0.01, z + 0.013, 0.03, 0.025, 22, 5))
    spoon(0.05, -0.045, z + 0.008, -0.7)


@dish("minced-pork-porridge")
def minced_pork_porridge() -> None:
    """Minced pork porridge with rings of fried dough stick."""
    z = congee()
    lumps(
        heap(-0.01, 0.0, z, 0.034, 0.03, 0.008, 22, 4),
        mat("#b98c70", rough=0.5, vary=0.3, vary_scale=70),
        0.0075,
        4,
        0.18,
    )
    for i in range(7):
        a = i * 0.9 + 0.4
        ring = lathe(
            [(0.004, 0), (0.0105, 0), (0.0105, 0.006), (0.004, 0.006), (0.004, 0)],
            mat("#d69a3e", rough=0.5, vary=0.3, vary_scale=70, second="#a8661f"),
            sides=20,
        )
        ring.location = (0.05 * math.cos(a), 0.046 * math.sin(a), z + 0.003)
        ring.rotation_euler = (0.4 * math.sin(a), 0.3, a)
    rings(flat(0, 0, z + 0.01, 0.04, 0.035, 28, 3))
    spoon(0.05, -0.045, z + 0.008, -0.7)


@dish(
    "nasi-lemak",
    "nasi-lemak-chicken-wing",
    "nasi-lemak-chicken-cutlet",
    "nasi-lemak-wing-cutlet",
    "nasi-lemak-egg-ikan-bilis-peanut",
    "nasi-lemak-fish",
    "nasi-lemak-rice-only",
)
def nasi_lemak(v: str) -> None:
    """Nasi lemak on banana leaf: coconut rice, sambal, ikan bilis, peanuts and the variant's sides."""
    z = plate("#f0ede2", 0.13)
    leaf_liner(0.112, 0.092, z, 0.15)
    z += 0.003
    rice(-0.02, 0.028, z, 0.043, 0.041, 0.038, "#fbf8ee", seed=4)
    if v.endswith("rice-only"):
        cucumber(-0.01, -0.05, z, 4, 0.012)
        return
    sambal(0.052, 0.045, z + 0.003, 0.019)
    cucumber(-0.09, -0.028, z, 4, 0.0115, 0.7)
    anchovies(heap(-0.03, -0.055, z, 0.026, 0.018, 0.009, 46, 5), 5)
    peanuts(heap(-0.05, -0.048, z + 0.002, 0.018, 0.014, 0.007, 20, 6), 6)
    fry = mat("#b86a22", rough=0.4, coat=0.35, vary=0.5, vary_scale=50, bump=0.8, bump_scale=110, second="#7c3c10")
    has_wing = "wing" in v
    if has_wing:
        wing(0.05, -0.02, z, fry, -0.5)
    if "cutlet" in v:
        slices(
            0.05 if not has_wing else 0.02,
            -0.055 if has_wing else -0.012,
            z + 0.006,
            6,
            mat("#f3e2c4", rough=0.45),
            fry,
            (0.05 if not has_wing else 0.036, 0.016),
            (0.012, 0.002),
            0.1,
            0.009,
            0.25,
        )
    if "fish" in v:
        fillet(0.05, -0.02, z, 0.044, 0.02, 0.0085, "#c98a3a", "#8a4e18", -0.5, 5, 0.3)
    if "egg" in v or has_wing or "fish" in v:
        fried_egg(0.03 if "egg" in v else 0.0, -0.01 if "egg" in v else 0.07, z + 0.004, 0.033 if "egg" in v else 0.027)


def wing(x: float, y: float, z: float, skin: bpy.types.Material, turn: float = 0.0, size: float = 1.0) -> None:
    """A whole fried or grilled chicken wing: drumette, flat and tip."""

    def build() -> None:
        """Join the drumette, flat and tip, with the bare bone at the end."""
        tube(
            [(-0.04, 0.012, 0.012), (-0.012, -0.006, 0.013), (-0.002, -0.012, 0.012)],
            0.0135,
            skin,
            taper=[0.75, 1.15, 0.8],
        )
        tube(
            [(-0.002, -0.012, 0.012), (0.016, 0.002, 0.013), (0.032, 0.018, 0.011)],
            0.0115,
            skin,
            taper=[0.8, 1.15, 0.7],
        )
        tube([(0.032, 0.018, 0.011), (0.042, 0.01, 0.01), (0.054, 0.004, 0.007)], 0.0065, skin, taper=[1, 0.9, 0.3])
        ball((-0.043, 0.0135, 0.012), 0.0062, mat("#efe0c8", rough=0.5), 2)

    group(build, (x, y, z), turn, size)


def soup_noodles(
    noodle: str,
    soup: str,
    thick: float,
    squash: float = 1.0,
    clear: float = 0.0,
    oil: str | None = None,
    count: int = 46,
    seed: int = 1,
    colour: str = WHITE,
    rim: str | None = "#c23a22",
    inside: str | None = None,
) -> float:
    """A bowl with a nest of noodles breaking the surface of a broth."""
    h = bowl(colour, rim=rim, inside=inside)
    z = broth(soup, h=h, clear=clear, oil=oil, seed=seed)
    noodles(0, 0, z - 0.006, 0.074, 0.074, 0.013, noodle, count, thick, seed, squash)
    return z + 0.004


@dish("mee-rebus")
def mee_rebus() -> None:
    """Mee rebus: yellow noodles in thick sweet-potato gravy with egg, tofu puffs and green chilli."""
    z = soup_noodles("#efc23c", "#a8601c", 0.0022, count=40, seed=3)
    puddle(0, 0, z + 0.004, 0.05, 0.045, "#b06a20", 0.005, 4)
    egg_half(-0.03, 0.02, z + 0.006, 0.4)
    tofu_puffs(heap(0.024, 0.026, z, 0.02, 0.016, 0.006, 6, 3), 0.012)
    chillies(flat(0.01, -0.025, z + 0.008, 0.03, 0.02, 12, 4), 4, "#4f9a2f")
    shallots(flat(0.0, 0.0, z + 0.01, 0.025, 0.02, 22, 5))
    lime(0.04, -0.022, z + 0.004)


@dish("soto-ayam")
def soto_ayam() -> None:
    """Soto ayam: shredded chicken and pressed rice in a clear turmeric broth."""
    h = bowl(rim="#2f7a4a")
    z = broth("#d9a52e", h=h, clear=0.35, oil="#f0c23c")
    ketupat(heap(0, 0, z - 0.006, 0.055, 0.05, 0.007, 11, 4), 4)
    strew(
        [lambda: tube([(-0.013, 0, 0), (0, 0.004, 0.002), (0.013, 0, 0)], 0.003, mat("#f0dcb2", rough=0.4))],
        heap(0, 0.004, z + 0.002, 0.034, 0.03, 0.01, 30, 2),
        2,
    )
    sprouts(flat(-0.03, -0.02, z + 0.003, 0.022, 0.018, 14, 3))
    shallots(flat(0, 0, z + 0.013, 0.028, 0.024, 24, 5))
    coriander(flat(0.01, 0.01, z + 0.014, 0.03, 0.028, 14, 6), 6)
    spoon(0.05, -0.045, z + 0.006, -0.7)


@dish("mee-soto")
def mee_soto() -> None:
    """Mee soto: yellow noodles and shredded chicken in a turmeric broth."""
    z = soup_noodles("#f0c544", "#d39a2a", 0.0022, clear=0.3, oil="#f0c23c", seed=8, rim="#2f7a4a")
    strew(
        [lambda: tube([(-0.014, 0, 0), (0, 0.004, 0.002), (0.014, 0, 0)], 0.003, mat("#f0dcb2", rough=0.4))],
        heap(0, 0.006, z, 0.032, 0.026, 0.012, 34, 2),
        2,
    )
    sprouts(flat(-0.034, -0.02, z + 0.004, 0.02, 0.018, 16, 3))
    shallots(flat(0, 0, z + 0.014, 0.026, 0.02, 24, 5))
    coriander(flat(0.01, 0.01, z + 0.014, 0.03, 0.028, 14, 6), 6)
    lime(0.044, -0.026, z + 0.004)


@dish("lontong-sayur")
def lontong() -> None:
    """Lontong sayur: pressed rice and vegetables in coconut gravy."""
    h = bowl(rim="#2f7a4a")
    z = broth("#e9b44c", h=h, oil="#d9691c")
    ketupat(heap(-0.01, 0.01, z - 0.004, 0.048, 0.04, 0.008, 10, 4), 4)
    greens(0.02, -0.022, z, 5, 0.034, 3, "#8fb86a", "#e2edbf")
    tofu_puffs([(0.036, 0.024, z + 0.004), (0.046, 0.0, z + 0.003), (0.02, 0.04, z + 0.003)], 0.015)
    strew(
        [
            lambda: tube([(-0.012, 0, 0), (0.012, 0, 0)], 0.0025, mat("#5c9a3a", rough=0.3, coat=0.4), is_smooth=False),
            lambda: box((0, 0, 0), (0.018, 0.005, 0.004), mat("#ea8528", rough=0.3, coat=0.4), 0.001),
        ],
        flat(0, 0, z + 0.005, 0.045, 0.04, 16, 5),
        5,
    )
    egg_half(-0.044, -0.024, z + 0.003, 0.4)
    sambal(0.0, 0.0, z + 0.009, 0.013)


@dish("nyonya-laksa")
def laksa() -> None:
    """Laksa: thick rice noodles in coconut curry with prawns, tofu puffs, fishcake and laksa leaf."""
    z = soup_noodles("#f6efe0", "#cf641a", 0.0024, oil="#c23a10", count=34, seed=5, colour="#eef1f2", rim="#2b5c9a")
    prawn(-0.026, 0.022, z + 0.004, 0.4)
    prawn(0.018, 0.034, z + 0.004, -0.7)
    tofu_puffs([(0.036, 0.004, z + 0.005), (0.026, -0.022, z + 0.006), (-0.044, -0.012, z + 0.004)], 0.016)
    slices(
        -0.012,
        -0.024,
        z + 0.006,
        4,
        mat("#f3ecdc", rough=0.3, coat=0.3),
        mat("#d99a4a", rough=0.4),
        (0.03, 0.013),
        (0.011, 0.001),
        0.3,
    )
    sprouts(flat(0, 0, z + 0.004, 0.05, 0.045, 18, 3))
    coriander(flat(0, 0, z + 0.012, 0.022, 0.018, 34, 6), 6)
    sambal(0.006, 0.004, z + 0.011, 0.01)
    spoon(0.054, -0.044, z + 0.006, -0.7)


def drink_tone(v: str, base: tuple[str, str, str]) -> str:
    """Colour of a kopi or teh order: o is black, c is evaporated milk, plain is condensed milk."""
    black, evaporated, condensed = base
    parts = v.split("-")
    if "o" in parts:
        return black
    return evaporated if "c" in parts else condensed


@dish(
    "kopi",
    "kopi-default",
    "kopi-siu-dai",
    "kopi-c",
    "kopi-c-kosong",
    "kopi-o",
    "kopi-o-kosong",
    "kopi-c-siu-dai",
    "kopi-o-siu-dai",
)
def kopi(v: str) -> None:
    """Kopi in a kopitiam cup, coloured by the milk in the variant."""
    kopi_cup(drink_tone(v, ("#1f0f08", "#8a5530", "#754020")))


@dish(
    "teh-tarik",
    "teh-tarik",
    "teh",
    "teh-siu-dai",
    "teh-c",
    "teh-c-kosong",
    "teh-o",
    "teh-o-kosong",
    "teh-c-siu-dai",
    "teh-o-siu-dai",
    "teh-halia",
)
def teh(v: str) -> None:
    """Teh by the variant: pulled tea in a glass, otherwise a cup, with ginger for teh halia."""
    if v == "teh-tarik":
        glass_cup("#c07a42", 0.1, 0.036, foam="#efd9bb")
        return
    kopi_cup(drink_tone(v, ("#7a2a0c", "#c98a55", "#b86f3c")), foam="#efd2ad" if v == "teh-halia" else None)
    if v == "teh-halia":
        strew(
            [lambda: box((0, 0, 0), (0.007, 0.0016, 0.0016), mat("#f1dc9a", rough=0.4), 0.0003)],
            flat(0, 0, 0.066, 0.022, 0.022, 14, 3),
            3,
        )


dish("sugarcane-juice")(lambda: glass_cup("#c8c95a", ice=6, straw="#d8462c", foam=None))


@dish("barley-drink")
def barley_drink() -> None:
    """Iced barley water with a few grains at the bottom of the glass."""
    glass_cup("#e9e4d2", ice=5, straw="#3a8f5a")
    strew(
        [lambda: ball((0, 0, 0), (0.0036, 0.0028, 0.0024), mat("#f7f2e4", rough=0.3), 1)],
        flat(0, 0, 0.012, 0.022, 0.022, 26, 2),
        2,
    )


@dish("soya-bean-milk", "soy-milk-regular", "soy-milk-less-sugar", "soy-milk-grass-jelly", "soy-milk-no-sugar")
def soya_milk(v: str) -> None:
    """Soya bean milk by sweetness, or with cubes of grass jelly."""
    if "grass" in v:
        glass_cup("#f3ead2", straw="#2b2f33")
        top = 0.008 + 0.107 * 0.88 * (0.25 + 0.75 * LEFT)
        strew(
            [lambda: box((0, 0, 0), (0.007, 0.006, 0.006), mat("#1c1512", rough=0.06, coat=1), 0.001)],
            flat(0, 0, top, 0.024, 0.024, 26, 2),
            2,
        )
        strew(
            [lambda: box((0, 0, 0), (0.008, 0.007, 0.007), mat("#1c1512", rough=0.06, coat=1), 0.001)],
            [
                (0.0305 * math.cos(a), 0.0305 * math.sin(a), 0.02 + (i % 5) * 0.008)
                for i, a in enumerate([k * 0.7 for k in range(26)])
            ],
            3,
        )
    else:
        glass_cup(
            {"soy-milk-regular": "#f1e6c8", "soy-milk-less-sugar": "#f3ebd3", "soy-milk-no-sugar": "#f6f0df"}[v],
            ice=4 if v != "soy-milk-no-sugar" else 0,
            straw="#d8462c" if v == "soy-milk-regular" else "#3a8f5a",
        )


@dish("ice-kacang")
def ice_kacang() -> None:
    """Ice kacang: a dome of shaved ice in four syrup colours over beans, corn and jelly."""
    h = bowl("#dfe9ea", r=0.09, h=0.05)
    k = 0.35 + 0.65 * LEFT
    ice = mat("#f6fbfc", rough=0.35, sss=0.2, bump=1.0, bump_scale=140)
    ball((0, 0, h * 0.6), (0.07, 0.07, 0.075 * k), ice, 4, 0.03, 3)
    for i, tone in enumerate(("#d8263a", "#3aa648", "#e8b43a", "#7a3a1c")):
        a0 = i * TAU / 4
        strew(
            [partial(ball, (0, 0, 0), (0.006, 0.006, 0.0035), mat(tone, rough=0.12, coat=0.8, alpha=0.85), 2)],
            [
                (
                    0.07 * d * math.cos(a0 + t),
                    0.07 * d * math.sin(a0 + t),
                    h * 0.6 + 0.0755 * k * math.sqrt(max(0, 1 - d * d)),
                )
                for d, t in [
                    (random.Random(i * 50 + n).random() ** 0.6 * 0.93, random.Random(i * 77 + n).random() * 1.45)
                    for n in range(80)
                ]
            ],
            i,
            lie=0.9,
        )
    strew(
        [
            lambda: ball((0, 0, 0), (0.0046, 0.0035, 0.0035), mat("#7a2a20", rough=0.3, coat=0.4), 1),
            lambda: ball((0, 0, 0), (0.0042, 0.0036, 0.003), mat("#f4cf3e", rough=0.2, coat=0.5), 1),
            lambda: box((0, 0, 0), (0.007, 0.006, 0.006), mat("#2f8a4a", rough=0.08, coat=1), 0.001),
        ],
        [(0.066 * math.cos(a), 0.066 * math.sin(a), h * 0.72) for a in [n * 0.21 for n in range(60)]]
        + heap(0, 0, h * 0.6 + 0.07 * k, 0.016, 0.016, 0.008, 22, 4),
        4,
    )
    spoon(0.055, -0.05, h * 0.9, -0.7)


@dish("chendol")
def chendol() -> None:
    """Chendol: shaved ice, green pandan strands, red beans and gula melaka in coconut milk."""
    h = bowl("#eef1f2", r=0.092, h=0.055, rim="#2f7a4a")
    z = broth("#f3ead6", 0.092, h)
    ball(
        (0, 0, z - 0.004),
        (0.05, 0.05, 0.034 * (0.3 + 0.7 * LEFT)),
        mat("#f8f8f3", rough=0.35, bump=1.0, bump_scale=140),
        4,
        0.05,
    )
    strew(
        [
            lambda: tube(
                [(-0.013, 0, 0), (0, 0.004, 0.001), (0.013, 0, 0)],
                0.0027,
                mat("#3f9a3a", rough=0.12, coat=0.9),
                taper=[0.4, 1, 0.4],
            )
        ],
        heap(-0.014, -0.004, z, 0.045, 0.045, 0.03 * LEFT, 44, 3),
        3,
    )
    strew(
        [lambda: ball((0, 0, 0), (0.0055, 0.004, 0.004), mat("#7a2a22", rough=0.25, coat=0.5), 1)],
        heap(0.032, -0.016, z, 0.022, 0.022, 0.014, 26, 4),
        4,
    )
    puddle(0.0, 0.012, z + 0.03 * LEFT, 0.026, 0.02, "#3a1a0a", 0.004, 5)
    for i in range(5):
        a = 0.4 + i * 0.55
        ribbon(
            [
                (0.02 * math.cos(a), 0.012 + 0.018 * math.sin(a), z + 0.03 * LEFT),
                (0.045 * math.cos(a), 0.04 * math.sin(a), z + 0.014),
                (0.068 * math.cos(a), 0.06 * math.sin(a), z + 0.001),
            ],
            0.003,
            "#4a200c",
        )
    spoon(0.056, -0.046, z + 0.006, -0.7)


@dish("tau-huay")
def tau_huay() -> None:
    """Tau huay: soft beancurd curds in syrup with peanuts, pearls and glutinous rice balls."""
    h = bowl("#eef1f2", r=0.088, h=0.052, rim="#2b5c9a")
    z = broth("#c98a3a", 0.088, h, clear=0.3)
    for i in range(8):
        a = i * 2.4
        d = 0.011 * math.sqrt(i) * 1.7
        ball(
            (d * math.cos(a), d * math.sin(a), z + 0.002),
            (0.026, 0.02, 0.006),
            mat("#fbf6e8", rough=0.12, coat=0.6, sss=0.3),
            3,
            0.05,
            i,
        )
    peanuts(flat(-0.02, 0.012, z + 0.008, 0.016, 0.014, 12, 2), 2, "#e2c193")
    strew(
        [lambda: ball((0, 0, 0), 0.0042, mat("#2a1410", rough=0.08, coat=1), 2)],
        flat(0.022, -0.01, z + 0.009, 0.018, 0.016, 16, 3),
        3,
    )
    strew(
        [
            lambda: ball((0, 0, 0), 0.0055, mat("#e8b9c4", rough=0.2, coat=0.5), 2),
            lambda: ball((0, 0, 0), 0.0055, mat("#a7cf8a", rough=0.2, coat=0.5), 2),
        ],
        flat(0, 0.026, z + 0.008, 0.024, 0.01, 7, 4),
        4,
    )


def char_fry(
    noodle: str,
    thick: float,
    squash: float,
    seed: int,
    second: str | None = None,
    count: int = 70,
    rim: str = "#2b5c9a",
    make: Callable[..., float] = oval,
) -> float:
    """A plate of stir-fried noodles; returns the height of the top."""
    z = make(rim=rim)
    noodles(0, 0, z, 0.108, 0.072, 0.022, noodle, count, thick, seed, squash, 0.6, second=second)
    return z + 0.018


@dish("char-kway-teow")
def char_kway_teow() -> None:
    """Char kway teow: flat and yellow noodles fried dark with prawns, cockles and lap cheong."""
    z = char_fry("#5a2f14", 0.0042, 0.32, 3, "#7c4620", 60)
    noodles(0, 0, z - 0.017, 0.1, 0.066, 0.022, "#b97a2c", 14, 0.0018, 8)
    prawn(-0.034, 0.014, z + 0.002, 0.5)
    prawn(0.044, 0.01, z, -0.8)
    strew(
        [lambda: ball((0, 0, 0), (0.0065, 0.0055, 0.004), mat("#b2542c", rough=0.2, coat=0.7), 2)],
        flat(0.0, 0.0, z + 0.002, 0.07, 0.04, 9, 4),
        4,
    )
    slices(
        0.0,
        0.03,
        z + 0.001,
        5,
        mat("#a8301e", rough=0.25, coat=0.5, vary=0.3, vary_scale=120, second="#e8a08a"),
        None,
        (0.022, 0.01),
        (0.012, 0.001),
        0.2,
        0.003,
        0.1,
    )
    sprouts(flat(0, -0.006, z + 0.002, 0.075, 0.045, 22, 3))
    strew(
        [lambda: tube([(-0.014, 0, 0), (0, 0.002, 0.002), (0.014, 0, 0)], 0.0018, mat("#3f8a30", rough=0.3, coat=0.4))],
        flat(0, 0, z + 0.003, 0.078, 0.046, 20, 6),
        6,
    )
    lumps(flat(0, 0, z, 0.06, 0.04, 8, 7), mat("#e8b23c", rough=0.45), 0.0075, 5, 0.2, 0.5)


@dish("hokkien-prawn-mee")
def hokkien_mee() -> None:
    """Hokkien prawn mee: two kinds of noodle braised in prawn stock, with prawns, squid, lime and sambal."""
    z = char_fry("#efcf6e", 0.0021, 1, 4, "#f7efdc", 80)
    puddle(0, 0, 0.012, 0.11, 0.074, "#c98f3a", 0.006)
    noodles(0, 0, z - 0.017, 0.1, 0.066, 0.021, "#f8f3e6", 30, 0.0013, 9)
    for x, y, a in ((-0.045, 0.015, 0.5), (0.0, 0.026, -0.3), (0.045, 0.01, -1.0)):
        prawn(x, y, z + 0.002, a)
    strew(
        [
            lambda: lathe(
                [(0.0055, 0), (0.0085, 0), (0.0085, 0.004), (0.0055, 0.004), (0.0055, 0)],
                mat("#f6ece6", rough=0.2, coat=0.6),
                sides=20,
            )
        ],
        flat(0, -0.01, z + 0.002, 0.06, 0.03, 9, 4),
        4,
    )
    strew(
        [lambda: tube([(-0.013, 0, 0), (0, 0.002, 0.002), (0.013, 0, 0)], 0.0017, mat("#4f9a3a", rough=0.3, coat=0.4))],
        flat(0, 0, z + 0.003, 0.07, 0.045, 18, 6),
        6,
    )
    lime(0.075, -0.045, 0.02)
    sambal(-0.085, -0.03, 0.02, 0.015, "#8a1c0e")


@dish("fried-carrot-cake", "carrot-cake-black", "carrot-cake-white")
def carrot_cake(v: str) -> None:
    """Fried carrot cake, black with sweet soy sauce or white, by the variant."""
    z = plate(rim="#2b5c9a")
    is_black = v.endswith("black")
    tone, second = ("#4a2410", "#8a4c1e") if is_black else ("#f3e6bf", "#d9a24a")
    cake = mat(
        tone,
        rough=0.25 if is_black else 0.4,
        coat=0.6 if is_black else 0.2,
        vary=0.6,
        vary_scale=60,
        bump=0.4,
        bump_scale=90,
        second=second,
    )
    mound(0, 0, z, 0.08, 0.075, 0.017, cake, 0.12, 3)
    strew(
        [
            lambda: box((0, 0, 0), (0.017, 0.013, 0.01), cake, 0.002),
            lambda: box((0, 0, 0), (0.013, 0.012, 0.009), cake, 0.002),
        ],
        heap(0, 0, z + 0.002, 0.084, 0.078, 0.02, 90, 3),
        3,
    )
    lumps(
        heap(0, 0, z + 0.004, 0.075, 0.068, 0.021, 26, 5),
        mat("#e8b13e" if not is_black else "#b9762a", rough=0.4, coat=0.3),
        0.0105,
        5,
        0.2,
        0.4,
    )
    rings(heap(0, 0, z + 0.006, 0.07, 0.065, 0.022, 46, 6))
    if not is_black:
        sambal(0.078, -0.052, z + 0.01, 0.015)


@dish("oyster-omelette")
def oyster_omelette() -> None:
    """Oyster omelette: a crisp, starchy egg base with plump oysters and a chilli dip."""
    z = plate(rim="#2b5c9a")
    fillet(0, 0, z, 0.094, 0.082, 0.008, "#e9b644", "#b9742a", 0.3, 4)
    ball((0.01, 0.0, z + 0.012), (0.06, 0.05, 0.006), mat("#f3e3b0", rough=0.12, coat=0.7, alpha=0.8), 4, 0.12, 6)
    for x, y in ((-0.03, 0.02), (0.02, 0.03), (0.04, -0.012), (-0.012, -0.03), (0.004, 0.0), (-0.05, -0.012)):
        ball(
            (x, y, z + 0.016),
            (0.0145, 0.0105, 0.007),
            mat("#b7a98f", rough=0.12, coat=0.9, vary=0.4, vary_scale=80, second="#6f6a58"),
            3,
            0.09,
            int(x * 999),
        )
    coriander(flat(0, 0, z + 0.021, 0.06, 0.05, 20, 5), 5)
    dip(0.092, -0.062, z + 0.004, "#d2401a", 0.02)


@dish("mee-goreng-mamak")
def mee_goreng() -> None:
    """Mee goreng mamak: red fried noodles with tofu, egg, greens and tomato."""
    z = char_fry("#c0451a", 0.0024, 1, 6, "#d9702a", 78, "#c23a22")
    cubes(heap(0, 0, z - 0.004, 0.08, 0.05, 0.006, 14, 3), "#d9a24a", 0.011)
    lumps(flat(0.01, 0.008, z + 0.001, 0.06, 0.035, 9, 4), mat("#ecc14c", rough=0.45), 0.009, 4, 0.2, 0.5)
    greens(-0.03, -0.012, z, 4, 0.036, 5)
    cubes(flat(0, 0, z + 0.002, 0.07, 0.04, 10, 6), "#d8301c", 0.008)
    lime(0.078, -0.042, 0.02)
    cucumber(-0.11, -0.04, 0.02, 4, 0.0105, 0.5)


@dish("nasi-goreng")
def nasi_goreng() -> None:
    """Nasi goreng: fried rice flecked with vegetables under a fried egg."""
    z = plate(rim="#c23a22")
    rice(0, 0.006, z, 0.066, 0.06, 0.036, "#c98a48", (("#4f9a3a", 34), ("#ea8528", 34), ("#f0c84a", 20)), 5, 620)
    fried_egg(0.004, 0.012, z + 0.036, 0.034)
    cucumber(-0.07, -0.056, z, 5, 0.0115, 0.15)
    chillies(flat(0.03, -0.03, z + 0.03, 0.02, 0.012, 7, 3), 3)
    shallots(flat(0.0, 0.0, z + 0.042, 0.04, 0.034, 16, 5))


@dish("beef-hor-fun")
def beef_hor_fun() -> None:
    """Beef hor fun: wide rice noodles under glossy egg gravy with sliced beef and greens."""
    z = char_fry("#efe0c0", 0.0052, 0.26, 8, "#c99a5a", 46)
    puddle(0, 0, z - 0.004, 0.1, 0.064, "#8a5220", 0.009, 3)
    noodles(0.01, 0, z - 0.012, 0.09, 0.058, 0.02, "#f0e2c4", 16, 0.0052, 12, 0.26)
    slices(
        -0.018,
        0.012,
        z + 0.006,
        6,
        mat("#7d4a34", rough=0.3, coat=0.5, vary=0.25, vary_scale=70),
        None,
        (0.034, 0.018),
        (0.014, 0.001),
        0.3,
        0.003,
        0.3,
    )
    slices(
        0.028,
        -0.012,
        z + 0.006,
        5,
        mat("#7d4a34", rough=0.3, coat=0.5, vary=0.25, vary_scale=70),
        None,
        (0.032, 0.017),
        (0.013, 0.001),
        -0.4,
        0.003,
        0.3,
    )
    greens(0.05, 0.03, z - 0.002, 5, 0.042, 4)
    lumps(flat(0, 0, z + 0.004, 0.07, 0.045, 9, 7), mat("#f3dc94", rough=0.2, coat=0.6), 0.008, 5, 0.2, 0.35)


@dish("bak-chor-mee", "bak-chor-mee-dry", "bak-chor-mee-soup")
def bak_chor_mee(v: str) -> None:
    """Bak chor mee, tossed dry or in soup by the variant, with minced and sliced pork and mushrooms."""
    if v.endswith("soup"):
        z = soup_noodles("#f0d27a", "#d9bd8a", 0.0024, 0.4, 0.4, "#e8cf8a", 44, 6)
    else:
        h = bowl(rim="#c23a22")
        z = level(h) - 0.01
        noodles(0, 0, z - 0.004, 0.074, 0.074, 0.016, "#d99a4a", 60, 0.0026, 6, 0.4, 0.7, second="#a85a22")
        z += 0.011
    lumps(
        heap(-0.022, 0.008, z, 0.026, 0.024, 0.007, 26, 4),
        mat("#9c6a4a", rough=0.45, vary=0.3, vary_scale=80),
        0.0062,
        4,
        0.2,
    )
    slices(
        0.026,
        0.018,
        z + 0.002,
        5,
        mat("#4a2a18", rough=0.2, coat=0.7),
        None,
        (0.026, 0.012),
        (0.009, 0.001),
        0.4,
        0.003,
        0.3,
    )
    slices(
        0.022,
        -0.022,
        z + 0.002,
        4,
        mat("#d9b09a", rough=0.35, coat=0.3),
        None,
        (0.03, 0.018),
        (0.012, 0.001),
        -0.3,
        0.003,
        0.3,
    )
    fishballs([(-0.02, -0.032, z + 0.005), (0.0, -0.036, z + 0.005)], 0.0125)
    lumps(flat(0.0, 0.034, z + 0.004, 0.02, 0.01, 8, 3), mat("#f0d9a0", rough=0.3, coat=0.4), 0.0045, 3)
    rings(flat(0, 0, z + 0.01, 0.045, 0.04, 26, 5))


@dish("fishball-mee-pok")
def fishball_mee_pok() -> None:
    """Fishball mee pok: flat noodles tossed in chilli with fishballs and fishcake."""
    h = bowl(rim="#c23a22")
    z = level(h) - 0.01
    noodles(0, 0, z - 0.004, 0.074, 0.074, 0.016, "#e9b858", 56, 0.0034, 9, 0.3, 0.7, second="#c96a2a")
    z += 0.011
    fishballs(
        [(-0.03, 0.022, z + 0.006), (-0.004, 0.034, z + 0.006), (-0.042, -0.004, z + 0.005), (0.022, 0.026, z + 0.006)]
    )
    slices(
        0.024,
        -0.012,
        z + 0.003,
        6,
        mat("#f5efe0", rough=0.3, coat=0.3),
        mat("#d9a552", rough=0.4),
        (0.032, 0.012),
        (0.0095, 0.001),
        -0.4,
    )
    greens(-0.012, -0.034, z, 4, 0.036, 5)
    lumps(flat(0.0, 0.004, z + 0.004, 0.016, 0.012, 8, 3), mat("#9c6a4a", rough=0.45), 0.0055, 3)
    rings(flat(0, 0, z + 0.01, 0.04, 0.036, 20, 5))
    sambal(0.05, 0.022, z + 0.001, 0.01)


@dish("lor-mee")
def lor_mee() -> None:
    """Lor mee: thick noodles in dark starchy gravy with braised egg, pork belly and fried fish."""
    z = soup_noodles("#e3b24a", "#4e2a12", 0.0032, 0.45, 0, None, 34, 7)
    puddle(0, 0, z + 0.003, 0.055, 0.05, "#5a3016", 0.006, 6)
    egg_half(-0.03, 0.02, z + 0.006, 0.6, True)
    slices(
        0.024,
        0.02,
        z + 0.006,
        5,
        mat("#a8694a", rough=0.3, coat=0.5),
        mat("#e8cfb0", rough=0.3, coat=0.4),
        (0.032, 0.014),
        (0.0095, 0.001),
        0.3,
    )
    lumps(
        [(-0.02, -0.026, z + 0.008), (0.008, -0.03, z + 0.008), (0.034, -0.014, z + 0.007)],
        mat("#c98638", rough=0.5, vary=0.4, vary_scale=60, bump=0.8, bump_scale=110),
        0.0125,
        4,
        0.15,
    )
    strew(
        [lambda: ball((0, 0, 0), (0.0022, 0.0018, 0.0015), mat("#f7f0dc", rough=0.4), 1)],
        flat(0.004, 0.0, z + 0.011, 0.012, 0.01, 40, 5),
        5,
    )
    coriander(flat(0, 0, z + 0.012, 0.04, 0.035, 12, 6), 6)
    chillies(flat(0.0, 0.0, z + 0.012, 0.03, 0.03, 5, 3), 3)


@dish("teochew-fish-dumpling-soup")
def fishball_tang_hoon() -> None:
    """Fishballs, fishcake and glass noodles in a clear soup."""
    z = soup_noodles("#e4e8e2", "#e3dcc2", 0.0011, 1, 0.5, "#efe3b0", 60, 7, "#eef1f2", "#2b5c9a")
    fishballs(
        [
            (-0.028, 0.022, z + 0.006),
            (0.002, 0.034, z + 0.006),
            (-0.04, -0.008, z + 0.005),
            (0.024, 0.018, z + 0.006),
            (-0.012, -0.004, z + 0.008),
        ]
    )
    slices(
        0.018,
        -0.024,
        z + 0.004,
        5,
        mat("#f5efe0", rough=0.3, coat=0.3),
        mat("#d9a552", rough=0.4),
        (0.03, 0.012),
        (0.0095, 0.001),
        0.2,
    )
    greens(-0.022, -0.034, z, 3, 0.034, 5)
    rings(flat(0, 0, z + 0.01, 0.045, 0.04, 26, 5))
    spoon(0.054, -0.042, z + 0.006, -0.7)


def flatbread(
    x: float,
    y: float,
    z: float,
    r: float = 0.056,
    tone: str = "#e0b266",
    char: str = "#a8661f",
    fold: float = 0.0,
    seed: int = 1,
    layers: int = 4,
) -> None:
    """A crisp, flaky griddled bread."""
    crust = mat(tone, rough=0.45, coat=0.2, vary=0.7, vary_scale=42, bump=0.7, bump_scale=60, second=char)
    for i in range(layers):
        k = 1 - i * 0.05
        obj = ball(
            (x + 0.002 * math.sin(i * 2), y + 0.002 * math.cos(i * 3), z + 0.003 + i * 0.0025),
            (r * k, r * k * (1 - fold), 0.0032),
            crust,
            4,
            0.07,
            seed + i,
        )
        obj.rotation_euler.z = i * 0.7


@dish("roti-prata", "prata-two-plain-curry", "prata-plain", "prata-egg", "prata-egg-onion", "prata-egg-onion-cheese")
def prata(v: str) -> None:
    """Roti prata with curry; the variant adds egg, onion or cheese, or makes it two plain ones."""
    z = plate("#e9ece9", 0.13)
    if v == "prata-two-plain-curry":
        flatbread(-0.03, 0.024, z, 0.06, seed=2)
        flatbread(0.012, -0.012, z + 0.007, 0.06, seed=7)
        dip(0.078, 0.055, z + 0.003, "#b0521a", 0.034, "steel", 0.024, "#7a2a10")
        return
    flatbread(0, 0.004, z, 0.072, seed=3, layers=3 if v == "prata-plain" else 5)
    if "egg" in v:
        lumps(
            heap(0, 0.004, z + 0.012, 0.03, 0.028, 0.003, 7, 3),
            mat("#f0b93a", rough=0.35, coat=0.3),
            0.012,
            3,
            0.15,
            0.35,
        )
    if "onion" in v:
        strew(
            [
                lambda: tube(
                    [(-0.006, 0, 0), (0, 0.004, 0.001), (0.006, 0, 0)], 0.0013, mat("#b06a8a", rough=0.3, coat=0.4)
                )
            ],
            flat(0, 0.004, z + 0.017, 0.045, 0.04, 26, 4),
            4,
        )
    if "cheese" in v:
        puddle(0.0, 0.0, z + 0.017, 0.034, 0.026, "#f4c542", 0.004, 5, 0.05)
    dip(0.088, -0.05, z + 0.003, "#b0521a", 0.026, "steel", 0.02)


@dish(
    "chicken-murtabak",
    "murtabak-chicken",
    "murtabak-chicken-half",
    "murtabak-chicken-mushroom-cheese",
    "murtabak-mutton",
    "murtabak-vegetable",
)
def murtabak(v: str) -> None:
    """Murtabak cut into squares, coloured by the variant's filling, with curry and pickled onion."""
    z = plate("#e9ece9", 0.132)
    leaf_liner(0.11, 0.09, z, 0.1)
    z += 0.002
    crust = mat("#dba650", rough=0.45, coat=0.25, vary=0.7, vary_scale=42, bump=0.6, bump_scale=60, second="#9c5a1c")
    fill = {"murtabak-mutton": "#6b3420", "murtabak-vegetable": "#6f9a3e"}.get(v, "#c9954a")
    cols = 2 if v.endswith("half") else 4
    for i in range(cols):
        for j in range(2):
            x, y = (i - (cols - 1) / 2) * 0.036 - 0.012, (j - 0.5) * 0.05 + 0.006
            box(
                (x, y, z + 0.008),
                (0.033, 0.046, 0.013),
                mat(fill, rough=0.5, vary=0.5, vary_scale=80, bump=0.8, bump_scale=120),
                0.002,
            )
            box((x, y, z + 0.0155), (0.0345, 0.048, 0.004), crust, 0.0016)
            box((x, y, z + 0.002), (0.0345, 0.048, 0.003), crust, 0.0012)
    if "cheese" in v:
        puddle(-0.01, 0.006, z + 0.018, 0.045, 0.03, "#f6cf52", 0.003, 4, 0.05)
        slices(
            -0.01, 0.0, z + 0.019, 5, mat("#cdb393", rough=0.4), None, (0.016, 0.012), (0.016, 0.001), 0.3, 0.003, 0.1
        )
    dip(0.092, -0.035, z + 0.003, "#b0521a", 0.026, "steel", 0.02)
    strew(
        [lambda: tube([(-0.007, 0, 0), (0, 0.004, 0.001), (0.007, 0, 0)], 0.0014, mat("#c4527a", rough=0.3, coat=0.4))],
        flat(-0.03, -0.062, z + 0.003, 0.03, 0.012, 24, 4),
        4,
    )


@dish("nasi-briyani", "briyani-chicken", "briyani-fish-prawn", "briyani-mutton", "briyani-vegetable")
def briyani(v: str) -> None:
    """Nasi briyani: rice in three colours with the variant's meat, seafood or vegetables."""
    z = plate("#f0ede2", 0.132, "#8a5a1c")
    rice(-0.018, 0.012, z, 0.07, 0.06, 0.034, "#f2dc9a", (("#e8792a", 50), ("#e9b01c", 50), ("#b3541c", 16)), 6, 640)
    if v == "briyani-chicken":
        drumstick(
            0.034, -0.02, z + 0.012, mat("#a8481a", rough=0.3, coat=0.5, vary=0.5, vary_scale=50, second="#6b2a0e"), 0.4
        )
    elif v == "briyani-mutton":
        lumps(
            heap(0.03, -0.012, z + 0.014, 0.028, 0.022, 0.012, 7, 4),
            mat("#5a2a16", rough=0.3, coat=0.5, vary=0.4, vary_scale=60),
            0.0145,
            4,
            0.14,
        )
    elif v == "briyani-fish-prawn":
        fillet(0.036, -0.022, z + 0.012, 0.036, 0.018, 0.009, "#c97a30", "#8a4418", 0.3, 4)
        prawn(0.0, -0.012, z + 0.034, 0.3)
        prawn(-0.03, 0.0, z + 0.034, -0.4)
    else:
        cubes(heap(0.02, -0.008, z + 0.016, 0.034, 0.028, 0.012, 12, 4), "#ea8528", 0.012)
        lumps(heap(0.024, -0.004, z + 0.02, 0.03, 0.026, 0.012, 9, 5), mat("#f1ead2", rough=0.5), 0.0095, 5, 0.2)
        strew(
            [
                lambda: tube(
                    [(-0.012, 0, 0), (0.012, 0, 0)], 0.0026, mat("#4f9a3a", rough=0.3, coat=0.4), is_smooth=False
                )
            ],
            heap(0.02, -0.004, z + 0.02, 0.034, 0.026, 0.012, 12, 6),
            6,
        )
    coriander(flat(0, 0.0, z + 0.036, 0.04, 0.03, 14, 6), 6)
    shallots(flat(-0.03, 0.02, z + 0.035, 0.025, 0.02, 18, 5))
    dip(0.092, 0.05, z + 0.004, "#a8571c", 0.028, "steel", 0.02)
    cucumber(-0.08, -0.062, z + 0.002, 4, 0.0115, 0.3)


def drumstick(x: float, y: float, z: float, skin: bpy.types.Material, turn: float = 0.0, size: float = 1.0) -> None:
    """A chicken leg quarter."""

    def build() -> None:
        """Join the thigh, the leg and the bare knuckle of bone."""
        tube([(-0.034, 0.004, 0.014), (-0.006, 0, 0.016), (0.03, -0.004, 0.01)], 0.021, skin, taper=[0.7, 1.1, 0.35])
        ball((-0.026, 0.008, 0.012), (0.026, 0.022, 0.016), skin, 3, 0.06)
        tube([(0.026, -0.0035, 0.0105), (0.05, -0.006, 0.0095)], 0.0055, mat("#efe0c8", rough=0.5), is_smooth=False)
        ball((0.051, -0.006, 0.0095), 0.0075, mat("#efe0c8", rough=0.5), 2)

    group(build, (x, y, z), turn, size)


@dish(
    "masala-thosai",
    "thosai-plain",
    "thosai-masala",
    "thosai-egg",
    "thosai-ghee",
    "thosai-rawa",
    "thosai-paper",
    "thosai-cheese",
)
def thosai(v: str) -> None:
    """Thosai on a steel plate with three chutneys; the variant sets its fold, colour and filling."""
    z = steel_plate(0.135)
    tone, char = ("#e6bd76", "#b06f28")
    if v == "thosai-rawa":
        tone, char = "#efd9ac", "#b9803c"
    if v == "thosai-ghee":
        tone, char = "#dc9a3e", "#9a5216"
    crepe = mat(
        tone,
        rough=0.35 if v == "thosai-ghee" else 0.5,
        coat=0.6 if v == "thosai-ghee" else 0.1,
        vary=0.6,
        vary_scale=70,
        bump=0.5,
        bump_scale=120,
        second=char,
    )
    if v == "thosai-paper":
        cone = lathe(
            [(0.056, 0), (0.004, 0.13 * (0.4 + 0.6 * LEFT)), (0.002, 0.13 * (0.4 + 0.6 * LEFT)), (0.053, 0)],
            crepe,
            sides=40,
        )
        cone.location = (-0.02, 0.01, z)
    elif v in ("thosai-plain", "thosai-ghee"):
        roll = group(
            lambda: lathe(
                [
                    (0.0225, -0.1),
                    (0.026, -0.05),
                    (0.026, 0.05),
                    (0.0225, 0.1),
                    (0.019, 0.1),
                    (0.019, -0.1),
                    (0.0225, -0.1),
                ],
                crepe,
                sides=36,
            ),
            (-0.004, 0.01, z + 0.014),
        )
        roll.rotation_euler = (0, math.pi / 2, 0.08)
        roll.scale = (0.6, 1.1, 1)
    else:
        ball((-0.01, 0.01, z + 0.004), (0.095, 0.052, 0.005), crepe, 4, 0.05, 3)
        ball((-0.01, 0.014, z + 0.009), (0.09, 0.044, 0.006), crepe, 4, 0.05, 5)
        if v == "thosai-masala":
            lumps(heap(0.06, -0.006, z + 0.006, 0.024, 0.02, 0.008, 14, 4), mat("#e0b23a", rough=0.5), 0.0095, 4, 0.18)
        if v == "thosai-egg":
            fried_egg(-0.01, 0.01, z + 0.014, 0.036)
        if v == "thosai-cheese":
            puddle(-0.01, 0.008, z + 0.014, 0.06, 0.028, "#f6cf52", 0.004, 4, 0.05)
        if v == "thosai-rawa":
            strew(
                [lambda: ball((0, 0, 0), (0.003, 0.003, 0.0012), mat("#7a4a1c", rough=0.5), 1)],
                flat(-0.01, 0.012, z + 0.0145, 0.08, 0.036, 60, 4),
                4,
            )
    dip(-0.06, -0.066, z, "#f1ede0", 0.023, "steel", 0.016, "#4f8a30")
    dip(-0.008, -0.076, z, "#c06a22", 0.023, "steel", 0.016)
    dip(0.044, -0.066, z, "#b8371c", 0.023, "steel", 0.016)


@dish("idli-sambar")
def idli() -> None:
    """Three steamed idli with sambar and coconut chutney."""
    z = steel_plate(0.13)
    for x, y in ((-0.04, 0.026), (0.03, 0.034), (-0.004, -0.018)):
        ball(
            (x, y, z + 0.007),
            (0.036, 0.036, 0.0145),
            mat("#faf7ee", rough=0.6, sss=0.2, bump=0.4, bump_scale=140),
            4,
            0.01,
        )
    dip(0.074, -0.03, z, "#c8781f", 0.031, "steel", 0.022, "#a8321c")
    dip(-0.066, -0.05, z, "#f1ede0", 0.024, "steel", 0.016, "#4f8a30")


@dish("vadai-set")
def vadai() -> None:
    """Two ring-shaped vadai with green chillies, coconut chutney and sambar."""
    z = steel_plate(0.122)
    for x, y, s in ((-0.036, 0.022, 1), (0.03, 0.03, 2)):
        ring = lathe(
            [
                (0.009, 0.004),
                (0.014, 0),
                (0.03, 0),
                (0.037, 0.009),
                (0.033, 0.018),
                (0.018, 0.02),
                (0.009, 0.015),
                (0.009, 0.004),
            ],
            mat("#b36a22", rough=0.55, vary=0.5, vary_scale=60, bump=1.0, bump_scale=110, second="#7a3f10"),
            sides=40,
        )
        ring.location = (x, y, z)
        ring.rotation_euler.z = s
    chillies(flat(0, 0.026, z + 0.02, 0.05, 0.014, 6, 3), 3, "#4f9a2f")
    dip(-0.03, -0.05, z, "#f1ede0", 0.025, "steel", 0.018, "#4f8a30")
    dip(0.032, -0.048, z, "#c8781f", 0.025, "steel", 0.018)


@dish("lemon-rice")
def lemon_rice() -> None:
    """Lemon rice with peanuts, pickle, chutney and a papadum."""
    z = steel_plate(0.13)
    rice(-0.01, 0.02, z, 0.058, 0.05, 0.034, "#f1cf3c", (("#3a7a2a", 16), ("#b3541c", 14)), 4, 560)
    peanuts(heap(-0.01, 0.02, z + 0.002, 0.045, 0.04, 0.034, 20, 5), 5)
    lumps(flat(0.068, -0.02, z + 0.005, 0.016, 0.014, 6, 3), mat("#d98a2a", rough=0.4, coat=0.3), 0.0095, 3)
    dip(-0.055, -0.058, z, "#b8371c", 0.022, "steel", 0.016)
    cylinder((0.02, -0.062, z), 0.027, 0.0014, mat("#e9c572", rough=0.5, vary=0.3, vary_scale=60), bevel=0.0004)


def braise(meat: bpy.types.Material, sauce: str, seed: int, extras: Callable[[float], None]) -> None:
    """A side plate of braised meat in dark gravy; ``extras`` adds what sits on it, given its height."""
    z = plate("#dfe8e4", 0.112, "#3a8f86")
    puddle(0, 0, z + 0.001, 0.072, 0.066, sauce, 0.007, seed)
    lumps(heap(0, 0, z + 0.006, 0.048, 0.042, 0.012, 10, seed), meat, 0.017, seed, 0.13)
    extras(z + 0.012)
    coriander(flat(0, 0, z + 0.028, 0.03, 0.026, 12, 6), 6)


@dish("ayam-buah-keluak")
def ayam_buah_keluak() -> None:
    """Chicken braised with potatoes and black keluak nuts."""

    def garnish(z: float) -> None:
        """Add the potatoes and the nuts."""
        lumps(flat(0.01, 0, z, 0.045, 0.038, 6, 9), mat("#e0b45c", rough=0.4, coat=0.3), 0.0145, 6, 0.08)
        nut = mat("#4a2a18", rough=0.2, coat=0.7)
        slices(-0.02, 0.02, z + 0.008, 3, nut, None, (0.024, 0.02), (0.014, 0), 0.4, 0.004, 0.2)

    chicken = mat("#a8602c", rough=0.28, coat=0.6, vary=0.35, vary_scale=50, second="#6b3214")
    braise(chicken, "#4a2410", 3, garnish)


@dish("babi-pongteh")
def babi_pongteh() -> None:
    """Pork belly braised with potatoes in fermented soybean gravy."""

    def garnish(z: float) -> None:
        """Add the potatoes and the green chillies."""
        lumps(flat(0.01, 0, z, 0.045, 0.038, 5, 9), mat("#e0b45c", rough=0.4, coat=0.3), 0.0155, 6, 0.08)
        chillies(flat(0, 0, z + 0.012, 0.03, 0.02, 4, 3), 3, "#4f9a2f")

    pork = mat("#7a3a1c", rough=0.22, coat=0.7, vary=0.5, vary_scale=60, second="#c98a68")
    braise(pork, "#3f1d0c", 5, garnish)


@dish("chap-chye")
def chap_chye() -> None:
    """Chap chye: braised cabbage with carrot, glass noodles and black fungus."""
    z = plate("#dfe8e4", 0.112, "#3a8f86")
    puddle(0, 0, z + 0.001, 0.07, 0.064, "#a87838", 0.005, 2)
    greens(-0.01, 0.0, z + 0.004, 9, 0.052, 3, "#b7cf86", "#eef3d2")
    greens(0.012, 0.016, z + 0.01, 6, 0.045, 7, "#cfe0a4", "#f3f6e0")
    slices(
        0.02,
        -0.02,
        z + 0.014,
        5,
        mat("#ea7f24", rough=0.25, coat=0.5),
        None,
        (0.018, 0.018),
        (0.012, 0.002),
        0.3,
        0.003,
        0.3,
    )
    for x, y, a in ((-0.03, 0.022, 0.4), (0.026, 0.026, -0.5), (-0.034, -0.02, 1.4)):
        tube(
            [
                (x - 0.02 * math.cos(a), y - 0.02 * math.sin(a), z + 0.014),
                (x, y, z + 0.018),
                (x + 0.02 * math.cos(a), y + 0.02 * math.sin(a), z + 0.014),
            ],
            0.0062,
            mat("#f1d264", rough=0.3, coat=0.3, bump=0.6, bump_scale=200),
            taper=[1, 0.9, 0.35],
        )
    lumps(flat(0, 0, z + 0.016, 0.042, 0.036, 7, 5), mat("#2a1a14", rough=0.12, coat=0.9), 0.0115, 8, 0.3, 0.35)


@dish("sambal-stingray")
def sambal_stingray() -> None:
    """Stingray grilled on banana leaf under a thick coat of sambal."""
    z = oval(rim="#2b5c9a")
    leaf_liner(0.13, 0.085, z, 0.05)
    z += 0.002
    outline = [
        (-0.1, -0.03),
        (-0.04, -0.056),
        (0.03, -0.052),
        (0.088, -0.02),
        (0.1, 0.012),
        (0.05, 0.05),
        (-0.02, 0.056),
        (-0.08, 0.03),
    ]
    prism(outline, z, z + 0.012, mat("#8a7a6a", rough=0.4, vary=0.3, vary_scale=40), 0.004)
    ball(
        (0, 0, z + 0.012),
        (0.088, 0.046, 0.008),
        mat("#8f1a0c", rough=0.15, coat=0.9, vary=0.6, vary_scale=70, bump=1.0, bump_scale=130, second="#c8401a"),
        4,
        0.07,
        3,
    )
    strew(
        [lambda: tube([(-0.007, 0, 0), (0, 0.004, 0.001), (0.007, 0, 0)], 0.0014, mat("#c4527a", rough=0.3, coat=0.4))],
        flat(0.02, 0.0, z + 0.021, 0.05, 0.026, 18, 4),
        4,
    )
    lime(0.088, -0.05, z + 0.004)
    dip(-0.106, 0.044, z, "#8a3a10", 0.02, bits="#f3efe0")


@dish(
    "sliced-fish-soup",
    "fish-soup-fried-beehoon-no-milk",
    "fish-soup-beehoon-no-milk",
    "fish-soup-beehoon-milk",
    "fish-soup-sliced-no-milk",
    "fish-soup-sliced-milk",
)
def fish_soup(v: str) -> None:
    """Fish soup by the variant: milky or clear, sliced or fried fish, with or without bee hoon."""
    is_milk = not v.endswith("no-milk")
    soup, clear = ("#f3ead8", 0) if is_milk else ("#dccfa4", 0.5)
    if "beehoon" in v:
        z = soup_noodles("#f6f2e6", soup, 0.0022, 1, clear, "#efe3b0", 38, 5, "#eef1f2", "#2b5c9a")
    else:
        h = bowl("#eef1f2", rim="#2b5c9a")
        z = broth(soup, h=h, clear=clear, oil="#efe3b0") + 0.002
        greens(-0.02, -0.02, z - 0.002, 5, 0.044, 3)
    is_fried = v == "fish-soup-fried-beehoon-no-milk" or v == "fish-soup-beehoon-milk"
    if is_fried:
        lumps(
            heap(0, 0.006, z, 0.036, 0.03, 0.012, 9, 3),
            mat("#cf8f3a", rough=0.5, vary=0.4, vary_scale=60, bump=0.8, bump_scale=110, second="#a3621f"),
            0.015,
            3,
            0.16,
            0.6,
        )
    else:
        for k, (x, y, a) in enumerate(((-0.004, 0.018, 0.3), (0.012, -0.012, -0.4))):
            slices(
                x,
                y,
                z + 0.004 + k * 0.003,
                5,
                mat("#f8f4ee", rough=0.25, coat=0.4, sss=0.2),
                mat("#a9a29a", rough=0.3),
                (0.036, 0.019),
                (0.0135, 0.001),
                a,
                0.0045,
                0.35,
            )
    greens(-0.036, -0.022, z, 3, 0.036, 5)
    slices(
        0.044,
        0.01,
        z + 0.003,
        3,
        mat("#d8402a", rough=0.2, coat=0.6),
        None,
        (0.024, 0.013),
        (0.009, 0.001),
        1.2,
        0.004,
        0.3,
    )
    shallots(flat(0, 0.0, z + 0.016, 0.03, 0.025, 16, 5))
    rings(flat(0, 0, z + 0.014, 0.045, 0.04, 14, 6))


@dish("black-pepper-crab")
def black_pepper_crab() -> None:
    """Crab in a dry black pepper sauce."""
    oval(rim="#2b5c9a", a=0.158, b=0.112)
    puddle(0, 0, 0.009, 0.1, 0.066, "#1c1009", 0.006, 3, 0.6)
    crab(
        0.01,
        mat("#1f120a", rough=0.15, coat=0.9, vary=0.6, vary_scale=120, bump=1.0, bump_scale=160, second="#5a3a1c"),
        3,
    )
    coriander(flat(0, 0, 0.045, 0.04, 0.03, 12, 6), 6)


@dish("chilli-crab")
def chilli_crab() -> None:
    """Crab in chilli gravy with ribbons of egg."""
    oval(rim="#2b5c9a", a=0.158, b=0.112)
    puddle(0, 0, 0.009, 0.112, 0.076, "#c8340e", 0.009, 4, 0.35)
    crab(0.012, mat("#d0420f", rough=0.12, coat=0.9, vary=0.3, vary_scale=50), 5)
    for a in [k * 0.9 for k in range(7)]:
        ribbon(
            [
                (0.1 * math.cos(a), 0.06 * math.sin(a), 0.016),
                (0.085 * math.cos(a + 0.4), 0.052 * math.sin(a + 0.4), 0.019),
                (0.1 * math.cos(a + 0.8), 0.062 * math.sin(a + 0.8), 0.015),
            ],
            0.0028,
            "#f3d98a",
        )
    coriander(flat(0, 0, 0.045, 0.045, 0.035, 14, 6), 6)


@dish("pulut-hitam")
def pulut_hitam() -> None:
    """Pulut hitam: black glutinous rice porridge with a swirl of coconut cream."""
    h = bowl("#f1efe6", r=0.086, h=0.05, rim="#8a2f5a")
    z = broth("#2a0f1c", 0.086, h)
    strew(
        [lambda: ball((0, 0, 0), (0.0042, 0.002, 0.0018), mat("#3a1426", rough=0.12, coat=0.8), 1)],
        flat(0, 0, z, 0.074, 0.074, 260, 3),
        3,
    )
    swirl(z + 0.003, 0.006, 0.042, 1.7, 0.0042, "#fbf6ea")
    puddle(0, 0, z + 0.002, 0.013, 0.012, "#fbf6ea", 0.004, 2, 0.02)


dish("chicken-satay-set")(lambda: satay_set("#d18a2c", "#6b3410", 3))
dish("beef-satay-set")(lambda: satay_set("#8a4a22", "#331508", 5))
dish("mutton-satay-set")(lambda: satay_set("#6f3216", "#220d05", 7))


def satay_set(meat: str, char: str, seed: int) -> None:
    """Ten sticks with peanut sauce, cucumber, onion and pressed rice."""
    z = oval("#eef0ea", 0.16, 0.112, "#c23a22")
    leaf_liner(0.135, 0.09, z, 0.03)
    z += 0.002
    satay(z, meat, char, 10, -0.012, 0.022, 0.08)
    dip(0.092, -0.044, z, "#a8642a", 0.031, h=0.02, bits="#7a3c14")
    ketupat(flat(-0.066, -0.056, z + 0.006, 0.024, 0.014, 5, seed), seed)
    cubes(flat(0.0, -0.062, z + 0.005, 0.026, 0.01, 9, seed + 1), "#a9cf7a", 0.012)
    strew(
        [
            lambda: blade(
                [(-0.008, 0, 0), (0, 0, 0.004), (0.008, 0, 0)], 0.01, mat("#b85a86", rough=0.25, coat=0.4), 0.4, 5
            )
        ],
        flat(0.03, -0.058, z + 0.006, 0.018, 0.01, 6, seed),
        seed,
    )


@dish("bbq-chicken-wings")
def bbq_wings() -> None:
    """Three glazed barbecued wings with cucumber, chilli and lime."""
    z = oval("#eef0ea", 0.15, 0.108, "#c23a22")
    glaze = mat("#a8481a", rough=0.18, coat=0.9, vary=0.6, vary_scale=40, second="#4e1c08")
    wing(-0.05, 0.012, z, glaze, 1.0, 1.15)
    wing(0.0, 0.016, z + 0.004, glaze, 0.9, 1.15)
    wing(0.05, 0.012, z, glaze, 0.8, 1.15)
    cucumber(-0.075, -0.06, z, 5, 0.0115, 0.2)
    dip(0.092, -0.05, z + 0.004, "#d2401a", 0.024, bits="#f3c98a")
    lime(0.04, -0.066, z + 0.006)


@dish("sambal-grilled-squid")
def grilled_squid() -> None:
    """A grilled squid cut into rings, the tentacles at its end, with sambal."""
    z = oval(rim="#2b5c9a")
    leaf_liner(0.13, 0.085, z, 0.05)
    z += 0.003
    flesh = mat("#c8562c", rough=0.2, coat=0.7, vary=0.5, vary_scale=40, second="#8a2a10")
    for i in range(7):
        ring = group(
            lambda: lathe(
                [(0.013, -0.0055), (0.0195, -0.0055), (0.0195, 0.0055), (0.013, 0.0055), (0.013, -0.0055)],
                flesh,
                sides=32,
            ),
            (-0.056 + i * 0.0165, 0.014 + 0.004 * math.sin(i), z + 0.012),
        )
        ring.rotation_euler = (0, math.pi / 2 - 0.35, 0.1)
        ring.scale = (0.7, 1.15, 1)
    for i in range(8):
        a = -0.9 + i * 0.25
        tube(
            [
                (0.062, 0.012, z + 0.01),
                (0.08 + 0.01 * math.cos(a), 0.012 + 0.03 * math.sin(a), z + 0.014),
                (0.1 + 0.006 * math.cos(a), 0.012 + 0.05 * math.sin(a), z + 0.005),
            ],
            0.0042,
            flesh,
            taper=[1, 0.8, 0.25],
        )
    grill_marks(-0.006, 0.014, z + 0.0255, 0.03, 7, math.pi / 2, 0.0165)
    sambal(-0.07, -0.05, z + 0.004, 0.018)
    lime(0.07, -0.052, z + 0.004)
    strew(
        [lambda: tube([(-0.007, 0, 0), (0, 0.004, 0.001), (0.007, 0, 0)], 0.0014, mat("#c4527a", rough=0.3, coat=0.4))],
        flat(0.0, -0.044, z + 0.004, 0.03, 0.01, 16, 4),
        4,
    )


@dish(
    "yong-tau-foo",
    "ytf-clear-noodles",
    "ytf-clear-mixed",
    "ytf-clear-fried",
    "ytf-laksa-boiled",
    "ytf-laksa-fried",
    "ytf-laksa-mixed",
    "ytf-laksa-noodles",
)
def yong_tau_foo(v: str) -> None:
    """Yong tau foo by the variant: boiled, fried or mixed pieces in clear or laksa soup."""
    is_laksa = "laksa" in v
    soup = "#cf641a" if is_laksa else "#dccfa4"
    oil = "#c23a10" if is_laksa else "#efe3b0"
    if v.endswith("noodles"):
        z = soup_noodles("#f6f2e6", soup, 0.0022, 1, 0 if is_laksa else 0.5, oil, 36, 5, "#eef1f2", "#2f7a4a")
    else:
        h = bowl("#eef1f2", rim="#2f7a4a")
        z = broth(soup, h=h, clear=0 if is_laksa else 0.5, oil=oil) + 0.002
    paste = mat("#ecdcc4", rough=0.35, coat=0.3)
    is_fried = v.endswith(("fried", "mixed"))
    is_boiled = not v.endswith("fried")
    if is_boiled:
        for x, y in ((-0.032, 0.022), (0.0, 0.036)):
            box((x, y, z + 0.006), (0.023, 0.02, 0.015), mat("#faf6ea", rough=0.25, coat=0.3, sss=0.2), 0.003, 0.3)
            ball((x, y, z + 0.0135), (0.0075, 0.007, 0.0045), paste, 2, 0.08)
        fishballs([(0.03, 0.026, z + 0.006), (0.0, 0.004, z + 0.007)], 0.013)
    if is_fried:
        tofu_puffs(
            [(-0.034, -0.008, z + 0.006), (0.026, -0.024, z + 0.006), (0.0, -0.034 if is_boiled else 0.02, z + 0.006)],
            0.0195,
        )
        slices(
            0.03,
            0.012,
            z + 0.006,
            3,
            mat("#c98a3a", rough=0.5, bump=0.8, bump_scale=110),
            None,
            (0.03, 0.014),
            (0.012, 0.001),
            0.5,
            0.006,
            0.2,
        )
    # Stuffed chilli and bitter gourd.
    for x, y, a, tone in ((0.043, -0.004, 1.2, "#cf2a1a"), (-0.014, -0.02, 0.2, "#5f9d3a")):

        def stuffed(skin: str = tone) -> None:
            """Model one vegetable with a strip of fish paste along it."""
            tube(
                [(-0.018, 0, 0), (0, 0, 0.002), (0.02, 0, 0)],
                0.0078,
                mat(skin, rough=0.15, coat=0.7),
                taper=[1, 1, 0.5],
            )
            ball((-0.002, 0, 0.005), (0.013, 0.0055, 0.0045), paste, 2)

        group(stuffed, (x, y, z + 0.006), a)
    greens(-0.04, -0.03, z, 4, 0.036, 5)
    rings(flat(0, 0, z + 0.012, 0.04, 0.036, 12, 6))


@dish(
    "ban-mian",
    "ban-mian-soup",
    "ban-mian-dry",
    "chilli-ban-mian",
    "pork-dumpling-ban-mian",
    "seafood-tom-yum-ban-mian",
    "vegetable-ban-mian",
    "mee-hoon-kway-dry",
    "mee-hoon-kway-soup",
)
def ban_mian(v: str) -> None:
    """Ban mian by the variant: the cut of noodle, soup or dry, and its toppings."""
    is_kway = "kway" in v
    is_dry = v.endswith("dry") or v == "chilli-ban-mian"
    thick, squash = (0.0085, 0.18) if is_kway else (0.0036, 0.4)
    count = 24 if is_kway else 40
    if is_dry:
        h = bowl(rim="#c23a22")
        z = level(h) - 0.01
        noodles(
            0,
            0,
            z - 0.004,
            0.074,
            0.074,
            0.016,
            "#d9a55a" if v != "chilli-ban-mian" else "#dc8a4a",
            count,
            thick,
            6,
            squash,
            0.7,
            second="#a8642a",
        )
        z += 0.011
    else:
        soup = "#cf4a1a" if "tom-yum" in v else "#dcc894"
        z = soup_noodles(
            "#f3e4bf",
            soup,
            thick,
            squash,
            0 if "tom-yum" in v else 0.4,
            "#e89a3c" if "tom-yum" in v else "#efdf9a",
            count,
            6,
        )
    greens(-0.03, -0.022, z, 5, 0.042, 5, "#2f7a30")
    if v == "vegetable-ban-mian":
        greens(0.02, 0.02, z, 5, 0.04, 9)
        slices(
            0.026,
            -0.018,
            z + 0.003,
            5,
            mat("#6b4226", rough=0.25, coat=0.5),
            None,
            (0.026, 0.015),
            (0.01, 0.001),
            0.3,
            0.004,
            0.3,
        )
        cubes(flat(0, 0.03, z + 0.004, 0.02, 0.01, 6, 3), "#ea8528", 0.01)
    elif "tom-yum" in v:
        prawn(-0.014, 0.024, z + 0.004, 0.4)
        prawn(0.026, 0.016, z + 0.004, -0.7)
        strew(
            [
                lambda: lathe(
                    [(0.0055, 0), (0.0085, 0), (0.0085, 0.004), (0.0055, 0.004), (0.0055, 0)],
                    mat("#f6ece6", rough=0.2, coat=0.6),
                    sides=20,
                )
            ],
            flat(0.01, -0.016, z + 0.004, 0.03, 0.02, 7, 4),
            4,
        )
        chillies(flat(0, 0, z + 0.008, 0.035, 0.03, 8, 3), 3)
    elif "dumpling" in v:
        for x, y, a in ((-0.02, 0.022, 0.3), (0.018, 0.026, -0.4), (0.03, -0.006, 1.2)):
            dumpling(x, y, z + 0.003, a)
    else:
        lumps(
            heap(0.018, 0.012, z, 0.026, 0.022, 0.006, 22, 4),
            mat("#a67454", rough=0.45, vary=0.3, vary_scale=80),
            0.0062,
            4,
            0.2,
        )
        egg_half(-0.018, 0.026, z + 0.004, 0.4, is_soft=True)
        slices(
            0.03,
            -0.02,
            z + 0.003,
            4,
            mat("#4a2a18", rough=0.2, coat=0.7),
            None,
            (0.024, 0.012),
            (0.009, 0.001),
            0.4,
            0.003,
            0.3,
        )
    anchovies(flat(0.0, 0.0, z + 0.01, 0.028, 0.024, 26, 5), 5)
    if v == "chilli-ban-mian":
        sambal(0.004, 0.0, z + 0.008, 0.016)


def dumpling(x: float, y: float, z: float, turn: float = 0.0, skin: str = "#f3e6c8", size: float = 0.021) -> None:
    """A pleated soup dumpling."""

    def build() -> None:
        """Model the filled parcel and the pleats along its edge."""
        dough = mat(skin, rough=0.2, coat=0.5, sss=0.2, alpha=1)
        ball((0, 0, 0.006), (size, size * 0.62, size * 0.5), dough, 3, 0.05)
        for i in range(6):
            a = -0.6 + i * 0.24
            ball((size * 0.86 * math.sin(a * 1.5), size * 0.52, 0.007), (0.0042, 0.005, 0.0022), dough, 1)

    group(build, (x, y, z), turn)


@dish("har-gow")
def prawn_dumpling_soup() -> None:
    """Four prawn dumplings and greens in a clear soup."""
    h = bowl("#eef1f2", rim="#2b5c9a")
    z = broth("#dcc894", h=h, clear=0.5, oil="#efdf9a") + 0.002
    greens(-0.026, -0.026, z - 0.001, 6, 0.046, 5)
    for x, y, a in ((-0.026, 0.02, 0.3), (0.012, 0.032, -0.3), (0.034, 0.0, 1.0), (0.002, -0.004, 0.1)):
        dumpling(x, y, z + 0.002, a, "#f6e2cf", 0.026)
    rings(flat(0, 0, z + 0.012, 0.045, 0.04, 22, 6))
    spoon(0.054, -0.042, z + 0.006, -0.7)


@dish("siew-mai")
def siew_mai() -> None:
    """Four siew mai topped with fish roe in a bamboo steamer."""
    z = basket()
    for x, y in ((-0.028, 0.028), (0.028, 0.028), (-0.028, -0.026), (0.028, -0.026)):
        cup = lathe(
            [(0, 0), (0.0165, 0), (0.0195, 0.012), (0.0225, 0.026), (0.0205, 0.026), (0.018, 0.02), (0, 0.02)],
            mat("#edc24a", rough=0.3, coat=0.4, sss=0.1),
            sides=22,
        )
        cup.location = (x, y, z)
        ball(
            (x, y, z + 0.021),
            (0.0185, 0.0185, 0.0085),
            mat("#dba98a", rough=0.35, coat=0.3, vary=0.3, vary_scale=120),
            3,
            0.08,
        )
        strew(
            [lambda: ball((0, 0, 0), 0.0017, mat("#ee6a1c", rough=0.12, coat=0.9), 1)],
            heap(x, y, z + 0.027, 0.0065, 0.0065, 0.003, 26, 3),
            3,
        )


@dish("char-siew-bao")
def char_siew_bao() -> None:
    """Three steamed buns, split open over their red pork filling."""
    z = basket()
    for i, (x, y) in enumerate(((-0.0, 0.032), (-0.03, -0.018), (0.032, -0.018))):
        ball((x, y, z + 0.013), (0.031, 0.031, 0.023), mat("#fcf9f2", rough=0.65, sss=0.25), 4, 0.015)
        for k in range(3):
            a = k * TAU / 3 + i
            ball(
                (x + 0.011 * math.cos(a), y + 0.011 * math.sin(a), z + 0.033),
                (0.0125, 0.0095, 0.0085),
                mat("#fcf9f2", rough=0.65, sss=0.25),
                3,
                0.08,
                k,
            )
        ball(
            (x, y, z + 0.035),
            (0.0095, 0.0095, 0.0055),
            mat("#8f2a14", rough=0.2, coat=0.8, vary=0.4, vary_scale=120),
            3,
            0.15,
            i,
        )


@dish("lotus-leaf-rice")
def lotus_leaf_rice() -> None:
    """Glutinous rice with chicken, lap cheong and salted yolk on an opened lotus leaf."""
    z = plate(rim="#2f7a4a")
    leaf = mat("#6b7a35", rough=0.5, vary=0.35, vary_scale=20, second="#46561f")
    for i in range(7):
        a = i * TAU / 7
        blade(
            [
                (0.02 * math.cos(a), 0.02 * math.sin(a), z),
                (0.075 * math.cos(a), 0.075 * math.sin(a), z + 0.008),
                (0.118 * math.cos(a), 0.118 * math.sin(a), z + 0.02),
            ],
            0.1,
            leaf,
            0.12,
            8,
        )
    rice(0, 0, z + 0.004, 0.056, 0.05, 0.032, "#b98448", seed=5)
    lumps(heap(0, 0, z + 0.012, 0.034, 0.03, 0.026, 6, 3), mat("#8a4a2a", rough=0.3, coat=0.5), 0.0115, 3)
    slices(
        0.014,
        0.01,
        z + 0.038,
        4,
        mat("#a8301e", rough=0.25, coat=0.5, vary=0.3, vary_scale=120, second="#e8a08a"),
        None,
        (0.022, 0.011),
        (0.01, 0.001),
        0.3,
        0.003,
        0.2,
    )
    ball((-0.02, -0.008, z + 0.036), (0.0105, 0.0105, 0.009), mat("#ee9a24", rough=0.3, coat=0.3), 3)
    rings(heap(0, 0, z + 0.008, 0.04, 0.036, 0.034, 18, 6))


@dish("thunder-tea-rice")
def thunder_tea_rice() -> None:
    """Thunder tea rice: six wedges of chopped vegetables and tofu round peanuts, with its green tea."""
    h = bowl(r=0.105, h=0.05, rim="#2f7a4a")
    z = h * (0.5 + 0.25 * LEFT)
    rice(0, 0, z - 0.012, 0.088, 0.088, 0.018, "#f3efe2", seed=4, count=700)
    sectors = (
        ("#3f8a34", 0.0072),
        ("#e4d9b0", 0.0095),
        ("#8a5a2a", 0.0072),
        ("#5fae3c", 0.006),
        ("#c98f3f", 0.0095),
        ("#cfe0a4", 0.0072),
    )
    for i, (tone, s) in enumerate(sectors):
        a = i * TAU / 6
        cubes(heap(0.05 * math.cos(a), 0.05 * math.sin(a), z - 0.002, 0.026, 0.024, 0.01, 34, i), tone, s, i)
    peanuts(heap(0, 0, z + 0.003, 0.02, 0.02, 0.006, 24, 5), 5, "#d9a868")
    dip(0.1, -0.075, 0.0, "#4f7a2a", 0.036, h=0.03)


@dish("popiah")
def popiah() -> None:
    """Two popiah rolls, each cut into five pieces that show the filling."""
    z = plate(rim="#c23a22")
    skin = mat("#f6eedd", rough=0.4, sss=0.2, vary=0.06, bump=0.15)
    for row, y in enumerate((0.028, -0.026)):
        for i in range(5):
            x = -0.062 + i * 0.031

            def piece(i: int = i) -> None:
                """Model one piece lying along z: the skin, the cut face and its flecks of filling."""
                lathe(
                    [(0.0165, -0.0125), (0.0195, -0.0115), (0.0195, 0.0115), (0.0165, 0.0125), (0.0165, -0.0125)],
                    skin,
                    sides=28,
                )
                cylinder(
                    (0, 0, -0.012),
                    0.0168,
                    0.0235,
                    mat(
                        "#c98f4a",
                        rough=0.4,
                        coat=0.3,
                        vary=0.7,
                        vary_scale=130,
                        bump=0.8,
                        bump_scale=160,
                        second="#7a4a20",
                    ),
                    bevel=0.001,
                )
                strew(
                    [
                        lambda: box((0, 0, 0), (0.004, 0.0022, 0.0015), mat("#3f8a34", rough=0.4), 0.0003),
                        lambda: box((0, 0, 0), (0.004, 0.0022, 0.0015), mat("#ee7a3e", rough=0.4), 0.0003),
                        lambda: box((0, 0, 0), (0.004, 0.0024, 0.0015), mat("#f3d05a", rough=0.4), 0.0003),
                    ],
                    flat(0, 0, 0.0122, 0.0145, 0.0145, 26, i),
                    i,
                )

            holder = group(piece, (x, y, z + 0.0165))
            holder.rotation_euler = (0.95, 0, 0.12 * (1 if row else -1))
    puddle(0.0, 0.0, z + 0.001, 0.085, 0.05, "#5a2410", 0.002, 4)


@dish("bak-kut-teh", "bak-kut-teh-rice-you-tiao", "bak-kut-teh-soup", "bak-kut-teh-herbal", "bak-kut-teh-dry")
def bak_kut_teh(v: str) -> None:
    """Bak kut teh by the variant: peppery, herbal, or dry in a clay pot, with a bowl of rice."""
    if v.endswith("dry"):
        claypot()
        z = 0.03 + 0.012 * LEFT
        puddle(0, 0, z, 0.085, 0.085, "#22100a", 0.008, 3)
        bone_ribs(heap(0, 0, z + 0.006, 0.05, 0.046, 0.012, 7, 4), "#5a2814", 4)
        chillies(flat(0, 0, z + 0.024, 0.045, 0.04, 12, 3), 3)
        slices(
            0.0,
            -0.03,
            z + 0.018,
            5,
            mat("#4a2a18", rough=0.2, coat=0.7),
            None,
            (0.022, 0.012),
            (0.013, 0.001),
            0.2,
            0.003,
            0.3,
        )
    else:
        is_herbal = "herbal" in v
        h = bowl("#eef1f2", rim="#2b5c9a")
        z = broth("#4e2812" if is_herbal else "#c9a878", h=h, clear=0.15 if is_herbal else 0.45, oil="#d9b878")
        bone_ribs(heap(0, 0, z - 0.001, 0.042, 0.038, 0.007, 5, 4), "#b98a6c" if not is_herbal else "#8a5638", 4)
        lumps(
            [(-0.036, 0.03, z + 0.003), (0.034, 0.034, z + 0.003), (0.05, -0.016, z + 0.002)],
            mat("#f0e2c4", rough=0.35, coat=0.3),
            0.0105,
            5,
            0.08,
        )
        if is_herbal:
            strew(
                [lambda: ball((0, 0, 0), (0.005, 0.0032, 0.003), mat("#c2371c", rough=0.2, coat=0.6), 1)],
                flat(0, 0, z + 0.004, 0.06, 0.055, 12, 3),
                3,
            )
        coriander(flat(0, 0, z + 0.012, 0.03, 0.028, 10, 6), 6)
        if "you-tiao" in v:
            group(lambda: dough_stick(0.075), (0.012, 0.074, h + 0.006), 0.25)

    def side() -> None:
        """Model the small bowl of rice."""
        bowl("#f4f1ea", 0.05, 0.036)
        rice(0, 0, 0.022, 0.043, 0.043, 0.022, "#fbf8ee", seed=6, count=220)

    group(side, (0.118, -0.07, 0))


def dough_stick(half: float = 0.06) -> None:
    """A pair of joined golden dough sticks."""
    crust = mat("#d69a3e", rough=0.5, coat=0.15, vary=0.5, vary_scale=40, bump=0.7, bump_scale=70, second="#9c5e1c")
    for y in (-0.0085, 0.0085):
        tube(
            [(-half, y, 0.008), (-half * 0.4, y * 1.15, 0.0105), (half * 0.3, y * 1.05, 0.01), (half, y, 0.008)],
            0.0115,
            crust,
            taper=[0.75, 1.08, 1.0, 0.75],
        )


@dish("you-tiao")
def you_tiao() -> None:
    """Two pairs of fried dough sticks."""
    z = plate(r=0.115, rim="#c23a22")
    group(lambda: dough_stick(0.088), (-0.004, 0.02, z), 0.2)
    group(lambda: dough_stick(0.088), (0.004, -0.022, z), 0.14)


@dish("duck-rice", "duck-rice-braised", "duck-rice-roasted", "duck-rice-rice-only", "duck-noodles-dry")
def duck_rice(v: str) -> None:
    """Duck rice by the variant: braised or roast duck with rice or noodles, or the rice alone."""
    z = plate(rim="#2b5c9a")
    if "noodles" in v:
        noodles(-0.03, 0.02, z, 0.056, 0.05, 0.024, "#c98a3c", 50, 0.002, 4, 1, 0.6)
    else:
        rice(-0.04, 0.02, z, 0.047, 0.045, 0.034, "#e9dcc0" if v != "duck-rice-rice-only" else "#c9a878", seed=5)
    if v == "duck-rice-rice-only":
        cucumber(0.02, -0.02, z, 5, 0.012, 0.2)
        dip(0.06, 0.03, z + 0.002, "#4a2410", 0.026)
        return
    is_roast = "roasted" in v
    slices(
        0.042,
        0.004,
        z + 0.005,
        8,
        mat("#8a5638" if not is_roast else "#b98058", rough=0.3, coat=0.4, vary=0.2, vary_scale=60),
        mat("#3a1c0e" if not is_roast else "#8a3210", rough=0.15, coat=0.8),
        (0.05, 0.02),
        (0.0088, 0.002),
        -0.2,
    )
    puddle(0.04, 0.0, z + 0.001, 0.048, 0.038, "#3a1a0a", 0.003, 3)
    cucumber(-0.02, -0.055, z, 5, 0.012, 0.05)
    if v == "duck-rice-braised":
        egg_half(0.05, -0.05, z + 0.002, 0.3, True)
        slices(
            0.02,
            0.06,
            z + 0.004,
            4,
            mat("#d9b890", rough=0.4),
            mat("#8a5226", rough=0.4),
            (0.026, 0.013),
            (0.011, 0.001),
            0.1,
        )
    peanuts(flat(0.08, -0.034, z + 0.006, 0.012, 0.01, 7, 5), 5)


@dish("kway-chap")
def kway_chap() -> None:
    """Kway chap: broad rice sheets in dark broth with pork belly, tofu, egg and intestine."""
    h = bowl("#eef1f2", rim="#2b5c9a")
    z = broth("#5a3018", h=h, clear=0.2, oil="#b9803c")
    noodles(-0.012, 0, z - 0.006, 0.066, 0.066, 0.01, "#f1e8d6", 18, 0.0125, 5, 0.12)
    z += 0.004
    slices(
        0.022,
        0.016,
        z + 0.003,
        5,
        mat("#8a4e30", rough=0.25, coat=0.6),
        mat("#f0d9bf", rough=0.3, coat=0.4),
        (0.034, 0.014),
        (0.01, 0.001),
        0.3,
    )
    tofu_puffs([(-0.034, 0.024, z + 0.005), (-0.014, 0.036, z + 0.005)], 0.0165)
    egg_half(-0.026, -0.022, z + 0.003, 0.5, True)
    strew(
        [
            lambda: lathe(
                [(0.004, 0), (0.009, 0), (0.009, 0.006), (0.004, 0.006), (0.004, 0)],
                mat("#b9805c", rough=0.3, coat=0.5),
                sides=16,
            )
        ],
        flat(0.018, -0.024, z + 0.004, 0.022, 0.012, 5, 3),
        3,
    )
    coriander(flat(0, 0, z + 0.012, 0.04, 0.036, 14, 6), 6)


@dish("claypot-chicken-rice")
def claypot_rice() -> None:
    """Claypot rice with chicken, lap cheong, mushrooms and greens."""
    claypot()
    z = 0.026 + 0.012 * LEFT
    rice(0, 0, z, 0.088, 0.088, 0.014, "#c08a48", seed=5, count=620)
    lumps(
        heap(0.0, 0.01, z + 0.01, 0.048, 0.044, 0.01, 10, 3),
        mat("#a8562a", rough=0.22, coat=0.6, vary=0.4, vary_scale=50, second="#6b2c10"),
        0.0155,
        3,
    )
    slices(
        -0.02,
        -0.03,
        z + 0.014,
        6,
        mat("#a8301e", rough=0.22, coat=0.6, vary=0.4, vary_scale=120, second="#e8a08a"),
        None,
        (0.022, 0.011),
        (0.011, 0.001),
        0.2,
        0.004,
        0.3,
    )
    slices(
        0.038,
        0.02,
        z + 0.014,
        4,
        mat("#4a2a18", rough=0.2, coat=0.7),
        None,
        (0.03, 0.015),
        (0.011, 0.001),
        0.8,
        0.004,
        0.3,
    )
    greens(-0.046, 0.034, z + 0.012, 4, 0.04, 5)
    rings(flat(0, 0, z + 0.026, 0.05, 0.045, 26, 6))


@dish("char-siew-rice")
def char_siew_rice() -> None:
    """Char siew rice: fanned barbecued pork and gravy beside white rice."""
    z = plate(rim="#c23a22")
    rice(-0.042, 0.02, z, 0.046, 0.044, 0.035, "#f8f4e8", seed=4)
    slices(
        0.044,
        0.002,
        z + 0.005,
        8,
        mat("#c98a72", rough=0.3, coat=0.4, vary=0.2, vary_scale=60),
        mat("#a01c10", rough=0.12, coat=0.9),
        (0.044, 0.02),
        (0.009, 0.002),
        -0.22,
    )
    puddle(0.02, 0.0, z + 0.001, 0.056, 0.036, "#5a1c0c", 0.003, 3)
    cucumber(-0.03, -0.054, z, 6, 0.012, 0.08)


def padang_plate() -> float:
    """Lay out what every nasi padang shares, on banana leaf; returns the height food sits at."""
    z = plate("#f0ede2", 0.13)
    leaf_liner(0.112, 0.092, z, 0.1)
    z += 0.003
    rice(-0.036, 0.024, z, 0.045, 0.043, 0.034, "#fbf8ee", seed=4)
    greens(-0.03, -0.054, z, 6, 0.036, 6, "#3a7a34")
    sambal(0.07, 0.05, z + 0.003, 0.016)
    return z


@dish("nasi-padang", "nasi-padang-beef", "nasi-padang-sambal-goreng", "nasi-padang-chicken", "nasi-padang-assam-pedas")
def nasi_padang(v: str) -> None:
    """Nasi padang with the variant's main dish."""
    z = padang_plate()
    if v.endswith("beef"):
        puddle(0.044, -0.01, z + 0.001, 0.038, 0.034, "#5a2a10", 0.004, 3)
        lumps(
            heap(0.044, -0.01, z + 0.006, 0.026, 0.024, 0.01, 7, 4),
            mat("#4a2210", rough=0.3, coat=0.5, vary=0.5, vary_scale=70, bump=0.6, bump_scale=120, second="#7a4420"),
            0.0145,
            4,
        )
    elif v.endswith("goreng"):
        cubes(heap(0.044, -0.01, z + 0.002, 0.036, 0.03, 0.012, 24, 3), "#d9a24a", 0.0105)
        strew(
            [
                lambda: tube(
                    [(-0.011, 0, 0), (0.011, 0, 0)], 0.0026, mat("#5a9a3a", rough=0.3, coat=0.4), is_smooth=False
                )
            ],
            heap(0.044, -0.01, z + 0.004, 0.034, 0.03, 0.013, 24, 4),
            4,
        )
        puddle(0.044, -0.01, z + 0.008, 0.024, 0.02, "#b8301a", 0.004, 3)
    elif v.endswith("chicken"):
        puddle(0.044, -0.01, z + 0.001, 0.04, 0.034, "#b8641c", 0.004, 3)
        drumstick(
            0.042,
            -0.012,
            z + 0.002,
            mat("#c0672a", rough=0.28, coat=0.6, vary=0.5, vary_scale=50, second="#7a3210"),
            0.6,
        )
    else:
        puddle(0.044, -0.01, z + 0.001, 0.042, 0.036, "#c8451a", 0.005, 3)
        fillet(0.044, -0.01, z + 0.002, 0.034, 0.02, 0.009, "#d9b49a", "#a86a4a", 0.6, 4)
        cubes(flat(0.04, -0.012, z + 0.016, 0.028, 0.02, 5, 3), "#5f9d3a", 0.009)


@dish("kaya-toast")
def kaya_toast() -> None:
    """Kaya toast: four thin sandwiches with kaya and slabs of cold butter."""
    z = plate("#f1efe6", 0.112, "#2f7a4a")
    crumb = mat("#8a4e22", rough=0.65, vary=0.4, vary_scale=60, bump=0.5, bump_scale=120, second="#c58a48")
    for i in range(4):
        x, y = (-0.03 if i % 2 == 0 else 0.03), (0.026 if i < 2 else -0.028)
        box((x, y, z + 0.0035), (0.053, 0.044, 0.006), crumb, 0.0016)
        box(
            (x, y, z + 0.0078),
            (0.051, 0.042, 0.003),
            mat("#6f7a2c", rough=0.15, coat=0.7, vary=0.3, vary_scale=60, second="#9a7a2c"),
            0.001,
        )
        box((x + 0.004, y, z + 0.0105), (0.03, 0.036, 0.0032), mat("#f7e08a", rough=0.25, coat=0.4), 0.0008)
        box((x, y, z + 0.0148), (0.053, 0.044, 0.006), crumb, 0.0016)


@dish("chwee-kueh")
def chwee_kueh() -> None:
    """Five chwee kueh heaped with preserved radish, with chilli in the middle."""
    z = plate(rim="#2b5c9a", r=0.12)
    for i in range(5):
        a = i * TAU / 5 + 0.3
        x, y = (0.05 * math.cos(a), 0.05 * math.sin(a))
        cup = lathe(
            [(0, 0), (0.024, 0), (0.0285, 0.013), (0.0265, 0.0145), (0.016, 0.0105), (0, 0.0098)],
            mat("#fbfaf4", rough=0.2, coat=0.4, sss=0.3),
            sides=32,
        )
        cup.location = (x, y, z)
        strew(
            [
                lambda: ball((0, 0, 0), (0.003, 0.0024, 0.0019), mat("#7a4316", rough=0.25, coat=0.7), 1),
                lambda: ball((0, 0, 0), (0.0026, 0.0022, 0.0019), mat("#a8651f", rough=0.25, coat=0.7), 1),
            ],
            heap(x, y, z + 0.0105, 0.016, 0.016, 0.006, 62, i),
            i,
        )
    sambal(0, 0, z + 0.004, 0.015)


@dish("roti-john")
def roti_john() -> None:
    """Roti john: a sliced omelette loaf with mince and lines of sauce."""
    z = oval("#eef0ea", 0.155, 0.1, "#c23a22")
    for i in range(6):
        x = -0.082 + i * 0.033
        box((x, 0, z + 0.008), (0.03, 0.075, 0.015), mat("#e3bd80", rough=0.6, vary=0.2, vary_scale=60), 0.004)
        box(
            (x, 0, z + 0.0175),
            (0.031, 0.077, 0.007),
            mat("#e0a23a", rough=0.4, coat=0.2, vary=0.6, vary_scale=60, bump=0.6, bump_scale=90, second="#8a4a1c"),
            0.003,
        )
    lumps(flat(0, 0, z + 0.022, 0.088, 0.026, 26, 4), mat("#8a4e2c", rough=0.45), 0.0048, 4)
    for k in range(2):
        tube(
            [(-0.09 + i * 0.018, 0.012 * (1 if i % 2 else -1) + (k - 0.5) * 0.02, z + 0.0235) for i in range(11)],
            0.0019,
            mat(("#d2321a", "#f7efd8")[k], rough=0.15, coat=0.8),
        )
    cucumber(-0.05, -0.068, z, 6, 0.0118, 0.05)


@dish(
    "economic-rice",
    "economic-rice-veg-meat",
    "economic-rice-veg-fish",
    "economic-rice-two-veg",
    "economic-rice-veg-fried-meat",
)
def economic_rice(v: str) -> None:
    """Economic rice: white rice, one vegetable dish and the variant's second choice."""
    z = plate(rim="#2f7a4a")
    rice(-0.044, 0.012, z, 0.047, 0.05, 0.033, "#fbf8ee", seed=4)
    greens(0.036, 0.046, z + 0.002, 8, 0.04, 6)
    puddle(0.036, 0.04, z + 0.001, 0.034, 0.024, "#b98f4a", 0.002, 3)
    x, y = 0.044, -0.026
    if v.endswith("fried-meat"):
        lumps(
            heap(x, y, z + 0.002, 0.036, 0.03, 0.014, 11, 4),
            mat("#b8421c", rough=0.2, coat=0.7, vary=0.5, vary_scale=50, second="#7a220c"),
            0.0125,
            4,
            0.16,
        )
        cubes(heap(x, y, z + 0.006, 0.034, 0.028, 0.014, 9, 5), "#4f9a3a", 0.01)
    elif v.endswith("fish"):
        fillet(x, y, z, 0.044, 0.024, 0.009, "#c98a3a", "#8a4e18", 0.2, 4, 0.3)
        puddle(x, y, z + 0.016, 0.026, 0.012, "#a8330f", 0.003, 3)
    elif v.endswith("two-veg"):
        cubes(heap(x, y, z + 0.002, 0.034, 0.028, 0.01, 20, 3), "#f0d064", 0.0115)
        cubes(heap(x, y, z + 0.004, 0.034, 0.028, 0.011, 12, 4), "#d8402a", 0.0095)
        slices(
            x,
            y - 0.006,
            z + 0.01,
            5,
            mat("#6b3f7a", rough=0.2, coat=0.6),
            mat("#3a1c4a", rough=0.2),
            (0.026, 0.013),
            (0.012, 0.001),
            0.2,
            0.005,
            0.2,
        )
    else:
        lumps(
            heap(x, y, z + 0.002, 0.034, 0.028, 0.012, 9, 4),
            mat("#7a3c1e", rough=0.22, coat=0.7, vary=0.5, vary_scale=60, second="#b97a52"),
            0.013,
            4,
        )
        puddle(x, y, z + 0.001, 0.042, 0.034, "#3f1d0c", 0.003, 3)


@dish("wanton-mee", "wanton-mee-dry", "sui-kow-mee-soup", "wanton-mee-soup")
def wanton_mee(v: str) -> None:
    """Wanton mee, dry with soup on the side, or in soup with wantons or larger sui kow."""
    if v == "wanton-mee-dry":
        z = plate(rim="#c23a22")
        noodles(-0.012, 0.004, z, 0.07, 0.062, 0.026, "#e3ae4a", 76, 0.0014, 5, 1, 0.6, second="#b9702a")
        z += 0.02
        dip(0.09, -0.062, 0.008, "#d9b98a", 0.034, h=0.026)
        dumpling(0.09, -0.06, 0.024, 0.4, "#f0dcae", 0.017)
    else:
        z = soup_noodles("#f0cd6a", "#dcc08a", 0.0013, 1, 0.45, "#efdf9a", 66, 5)
    slices(
        0.012,
        0.014,
        z + 0.003,
        6,
        mat("#d09880", rough=0.3, coat=0.4),
        mat("#a01c10", rough=0.12, coat=0.9),
        (0.032, 0.015),
        (0.0085, 0.001),
        -0.2,
    )
    greens(-0.036, -0.006, z, 5, 0.044, 5)
    big = 0.024 if "sui-kow" in v else 0.019
    for x, y, a in ((0.018, -0.026, 0.3), (-0.012, -0.034, -0.4), (0.042, -0.008, 1.0))[
        : 3 if v != "wanton-mee-dry" else 2
    ]:
        dumpling(x, y, z + 0.001, a, "#f0dcae", big)


@dish("mee-siam", "mee-siam-gravy", "mee-siam-fried")
def mee_siam(v: str) -> None:
    """Mee siam, in tangy gravy or fried dry, by the variant."""
    if v.endswith("fried"):
        z = char_fry("#d9652a", 0.0012, 1, 5, "#e88a42", 110, "#c23a22")
    else:
        z = plate("#f1efe6", 0.128, "#c23a22")
        puddle(0, 0, z + 0.002, 0.094, 0.09, "#b8461a", 0.008, 3)
        noodles(0, 0.004, z + 0.003, 0.068, 0.06, 0.022, "#f0c9a0", 96, 0.0012, 5, second="#e08a4a")
        z += 0.022
    egg_half(-0.024, 0.02, z + 0.001, 0.4)
    egg_half(0.018, 0.028, z + 0.001, -0.3)
    cubes(flat(0.02, -0.01, z + 0.003, 0.035, 0.02, 9, 3), "#d9a24a", 0.0095)
    rings(flat(0, 0, z + 0.006, 0.045, 0.036, 26, 6))
    lime(0.07, -0.05, z - 0.01)
    if v.endswith("fried"):
        prawn(-0.034, -0.012, z + 0.002, 0.5)


@dish("kueh-pie-tee")
def kueh_pie_tee() -> None:
    """Five crisp pie tee cups of shredded turnip, each with a prawn."""
    z = oval("#eef0ea", 0.145, 0.1, "#3a8f86")
    for i, (x, y) in enumerate(((-0.06, 0.02), (0.0, 0.032), (0.06, 0.02), (-0.032, -0.034), (0.032, -0.034))):
        cup = lathe(
            [
                (0, 0),
                (0.0165, 0),
                (0.0195, 0.028),
                (0.03, 0.0325),
                (0.029, 0.0345),
                (0.0175, 0.03),
                (0.0145, 0.003),
                (0, 0.003),
            ],
            mat("#d99b3a", rough=0.4, coat=0.2, vary=0.3, vary_scale=60, second="#a8661f"),
            sides=28,
        )
        cup.location = (x, y, z)
        strew(
            [
                lambda: tube(
                    [(-0.006, 0, 0), (0, 0.002, 0.001), (0.006, 0, 0)], 0.0014, mat("#e8cf9a", rough=0.35, coat=0.3)
                ),
                lambda: tube(
                    [(-0.005, 0, 0), (0, 0.002, 0.001), (0.005, 0, 0)], 0.0013, mat("#e8842c", rough=0.35, coat=0.3)
                ),
            ],
            heap(x, y, z + 0.029, 0.015, 0.015, 0.0085, 36, i),
            i,
        )
        prawn(x, y, z + 0.037, i * 1.1, 0.013)
        coriander([(x + 0.005, y - 0.006, z + 0.042)], i)
    dip(0.112, -0.046, z + 0.003, "#d2401a", 0.018)


@dish("prawn-noodle-soup", "prawn-noodles-soup", "prawn-noodles-dry")
def prawn_noodles(v: str) -> None:
    """Prawn noodles in rich stock or tossed dry, by the variant, with whole prawns."""
    if v.endswith("dry"):
        h = bowl(rim="#c23a22")
        z = level(h) - 0.01
        noodles(0, 0, z - 0.004, 0.074, 0.074, 0.016, "#e0983a", 56, 0.0022, 6, 1, 0.7, second="#b84a1c")
        z += 0.012
    else:
        z = soup_noodles("#efc544", "#a8421a", 0.0022, 1, 0.2, "#e8641c", 44, 6)
    prawn(-0.024, 0.02, z + 0.004, 0.4, 0.029, is_whole=True)
    prawn(0.026, 0.026, z + 0.004, -0.6, 0.029, is_whole=True)
    slices(
        0.022,
        -0.02,
        z + 0.004,
        5,
        mat("#d9b09a", rough=0.35, coat=0.3),
        None,
        (0.03, 0.016),
        (0.0105, 0.001),
        0.2,
        0.0035,
        0.3,
    )
    strew(
        [lambda: tube([(-0.013, 0, 0), (0, 0.003, 0.002), (0.013, 0, 0)], 0.002, mat("#3f8a30", rough=0.3, coat=0.4))],
        flat(-0.026, -0.024, z + 0.004, 0.022, 0.014, 15, 6),
        6,
    )
    sprouts(flat(0, 0, z + 0.004, 0.05, 0.045, 14, 3))
    shallots(flat(0, 0, z + 0.012, 0.03, 0.026, 22, 5))


@dish("chee-cheong-fun")
def chee_cheong_fun() -> None:
    """Chee cheong fun: rolled rice sheets with sweet sauce and sesame."""
    z = plate(rim="#2b5c9a", r=0.12)
    for i in range(3):
        for j in range(4):
            tube(
                [
                    (-0.062 + j * 0.032, 0.034 - i * 0.034, z + 0.009),
                    (-0.062 + j * 0.032 + 0.028, 0.034 - i * 0.034, z + 0.009),
                ],
                0.0125,
                mat("#fbf8f0", rough=0.12, coat=0.7, sss=0.3),
                is_smooth=False,
            )
    for k in range(3):
        tube(
            [(-0.07 + n * 0.014, 0.034 - k * 0.034 + 0.008 * math.sin(n * 1.7 + k), z + 0.0225) for n in range(11)],
            0.003,
            mat("#6b2410", rough=0.1, coat=0.9),
        )
    strew(
        [lambda: ball((0, 0, 0), (0.0018, 0.0012, 0.0008), mat("#f0dfae", rough=0.4), 1)],
        flat(0, 0, z + 0.024, 0.07, 0.045, 80, 4),
        4,
    )
    shallots(flat(0, 0, z + 0.024, 0.055, 0.038, 18, 5))


@dish("appam")
def appam() -> None:
    """Two lacy appam with coconut milk and orange sugar."""
    z = steel_plate(0.135)
    for x, y in ((-0.05, 0.026), (0.052, 0.02)):
        cake = lathe(
            [
                (0, 0.004),
                (0.02, 0.0035),
                (0.038, 0.006),
                (0.052, 0.018),
                (0.0555, 0.0225),
                (0.054, 0.0232),
                (0.05, 0.0195),
                (0.036, 0.0095),
                (0.02, 0.012),
                (0, 0.0145),
            ],
            mat("#fbf6e8", rough=0.5, sss=0.2, vary=0.15, vary_scale=60, bump=0.6, bump_scale=140, second="#e8d2a2"),
            sides=48,
        )
        cake.location = (x, y, z)
        tube(
            [
                (
                    x + 0.0545 * math.cos(a) * (1 + 0.02 * math.sin(a * 13)),
                    y + 0.0545 * math.sin(a) * (1 + 0.02 * math.sin(a * 13)),
                    z + 0.0225 + 0.0015 * math.sin(a * 9),
                )
                for a in [i * TAU / 48 for i in range(48)]
            ],
            0.0014,
            mat("#b9772c", rough=0.5),
            is_closed=True,
        )
    dip(-0.012, -0.066, z, "#fdf9ee", 0.024, "steel", 0.016)
    mound(0.052, -0.064, z, 0.02, 0.016, 0.011, mat("#d9782a", rough=0.6, bump=0.8, bump_scale=200), 0.05)


def sweet_soup(colour: str, clear: float = 0.0, rim: str = "#8a2f5a") -> float:
    """Fill a dessert bowl with a sweet soup; returns the height toppings sit at."""
    h = bowl("#f1efe6", r=0.086, h=0.05, rim=rim)
    return broth(colour, 0.086, h, clear=clear) + 0.001


@dish("cheng-tng")
def cheng_tng() -> None:
    """Cheng tng: longans, ginkgo nuts, lotus seeds and barley in clear syrup."""
    z = sweet_soup("#c98a3c", 0.45)
    for x, y in ((-0.03, 0.022), (0.004, 0.034), (0.034, 0.012), (-0.01, -0.006)):
        ball((x, y, z + 0.002), (0.0115, 0.0105, 0.0085), mat("#e2c79a", rough=0.08, coat=0.9, alpha=0.85), 3)
    lumps(
        [(0.02, -0.026, z + 0.002), (-0.032, -0.02, z + 0.002), (0.044, -0.01, z + 0.001)],
        mat("#f7f2de", rough=0.15, coat=0.6, sss=0.3),
        0.0145,
        6,
        0.4,
        0.4,
    )
    strew(
        [
            lambda: ball((0, 0, 0), (0.0062, 0.0055, 0.0045), mat("#f0e2bf", rough=0.3, coat=0.3), 2),
            lambda: ball((0, 0, 0), (0.0065, 0.005, 0.0045), mat("#a8321c", rough=0.2, coat=0.6), 2),
        ],
        flat(0, 0, z + 0.003, 0.06, 0.055, 14, 3),
        3,
    )


@dish("orh-nee")
def orh_nee() -> None:
    """Orh nee: smooth yam paste with ginkgo nuts and pumpkin."""
    z = sweet_soup("#a58ab0")
    ball((0, 0, z), (0.074, 0.074, 0.009), mat("#a88db5", rough=0.18, coat=0.6, vary=0.1, vary_scale=30), 4, 0.04)
    swirl(z + 0.009, 0.01, 0.05, 2.0, 0.003, "#bda3c8")
    for i in range(7):
        a = i * 0.9
        ball(
            (0.036 * math.cos(a), 0.036 * math.sin(a), z + 0.012),
            (0.0085, 0.0062, 0.006),
            mat("#efc93c", rough=0.2, coat=0.6),
            2,
        )
    cubes(flat(0, 0, z + 0.013, 0.02, 0.018, 7, 3), "#ea8a24", 0.0105)


@dish("tau-suan")
def tau_suan() -> None:
    """Tau suan: split mung beans in thick syrup with fried dough rings."""
    z = sweet_soup("#cf9a2c")
    strew(
        [lambda: ball((0, 0, 0), (0.004, 0.0032, 0.0022), mat("#f1cf4a", rough=0.2, coat=0.6), 1)],
        flat(0, 0, z, 0.072, 0.072, 230, 3),
        3,
    )
    for i in range(8):
        a = i * 0.8 + 0.2
        ring = lathe(
            [(0.003, 0), (0.0105, 0), (0.0105, 0.007), (0.003, 0.007), (0.003, 0)],
            mat("#d69a3e", rough=0.5, vary=0.3, vary_scale=70, second="#a8661f"),
            sides=18,
        )
        ring.location = (0.03 * math.cos(a), 0.028 * math.sin(a), z + 0.001)
        ring.rotation_euler = (0.4 * math.sin(a), 0.3 * math.cos(a), a)


@dish("green-bean-soup")
def green_bean_soup() -> None:
    """Green bean soup with a few sago pearls."""
    z = sweet_soup("#5a5a24")
    strew(
        [
            lambda: ball((0, 0, 0), (0.0042, 0.0033, 0.003), mat("#7a8a34", rough=0.3, coat=0.4), 1),
            lambda: ball((0, 0, 0), (0.0042, 0.0033, 0.003), mat("#a8a24e", rough=0.3, coat=0.4), 1),
        ],
        flat(0, 0, z, 0.072, 0.072, 280, 3),
        3,
    )
    strew(
        [lambda: ball((0, 0, 0), 0.0045, mat("#f7f4ea", rough=0.1, coat=0.8, alpha=0.8), 2)],
        flat(0, 0, z + 0.003, 0.05, 0.05, 16, 4),
        4,
    )


@dish("black-sesame-paste")
def black_sesame() -> None:
    """Black sesame paste with a pale swirl and sesame seeds."""
    z = sweet_soup("#17130f")
    ball((0, 0, z - 0.002), (0.076, 0.076, 0.005), mat("#1a1512", rough=0.08, coat=1.0), 4, 0.02)
    swirl(z + 0.003, 0.004, 0.05, 2.2, 0.002, "#4a423a")
    strew(
        [lambda: ball((0, 0, 0), (0.002, 0.0013, 0.0009), mat("#efe3c0", rough=0.4), 1)],
        flat(0, 0, z + 0.004, 0.024, 0.022, 30, 4),
        4,
    )


@dish("ayam-penyet")
def ayam_penyet() -> None:
    """Ayam penyet: smashed fried chicken under crisp crumbs, with rice, sambal and tofu."""
    z = plate("#e9ece9", 0.132)
    leaf_liner(0.114, 0.094, z, 0.1)
    z += 0.003
    rice(-0.042, 0.03, z, 0.041, 0.04, 0.033, "#fbf8ee", seed=4)
    crisp = mat("#c07a28", rough=0.5, coat=0.2, vary=0.6, vary_scale=45, bump=1.0, bump_scale=110, second="#7a3c10")
    drumstick(0.034, 0.012, z, crisp, 0.4, 1.12)
    strew(
        [lambda: ball((0, 0, 0), 0.0024, mat("#e0a640", rough=0.5), 1)],
        heap(0.034, 0.014, z + 0.004, 0.044, 0.034, 0.02, 150, 5),
        5,
        (0.6, 1.8),
    )
    sambal(-0.036, -0.046, z + 0.004, 0.02, "#b8200f")
    tofu_puffs([(0.012, -0.056, z + 0.008), (0.036, -0.05, z + 0.008)], 0.02)
    cucumber(0.058, -0.04, z, 3, 0.0115, 0.5)
    greens(-0.076, -0.016, z, 3, 0.03, 4, "#8fc262", "#dcedb4")


@dish("ayam-panggang")
def ayam_panggang() -> None:
    """Ayam panggang: a glazed, charred chicken leg with rice, cucumber and sambal."""
    z = plate("#e9ece9", 0.132, "#c23a22")
    rice(-0.036, 0.024, z, 0.046, 0.044, 0.034, "#f8f4e8", seed=4)
    drumstick(
        0.036,
        -0.004,
        z + 0.002,
        mat("#a03e12", rough=0.14, coat=0.9, vary=0.6, vary_scale=40, second="#4a1606"),
        0.5,
        1.2,
    )
    grill_marks(0.028, 0.0, z + 0.0375, 0.026, 4, 1.7, 0.012)
    cucumber(-0.05, -0.054, z, 5, 0.0118, 0.1)
    sambal(0.07, 0.05, z + 0.003, 0.015)


@dish("gado-gado")
def gado_gado() -> None:
    """Gado-gado: pressed rice, bean sprouts, long beans, tofu and egg under peanut sauce."""
    z = plate("#e9ece9", 0.13, "#2f7a4a")
    ketupat(heap(-0.05, 0.02, z + 0.004, 0.03, 0.03, 0.006, 7, 4), 4)
    sprouts(heap(0.01, 0.046, z + 0.002, 0.034, 0.024, 0.01, 40, 3))
    strew(
        [lambda: tube([(-0.017, 0, 0), (0, 0.002, 0.001), (0.017, 0, 0)], 0.0027, mat("#4f9a3a", rough=0.3, coat=0.4))],
        heap(0.054, 0.02, z + 0.002, 0.026, 0.024, 0.009, 22, 5),
        5,
    )
    tofu_puffs(heap(0.044, -0.034, z + 0.006, 0.028, 0.02, 0.006, 7, 3), 0.0165)
    egg_half(-0.022, -0.048, z + 0.002, 0.3)
    egg_half(0.006, -0.056, z + 0.002, -0.3)
    cucumber(-0.09, -0.03, z, 4, 0.0112, 0.9)
    puddle(0.0, 0.0, z + 0.016, 0.052, 0.042, "#a8662c", 0.008, 4, 0.35)
    peanuts(flat(0, 0, z + 0.024, 0.035, 0.028, 16, 5), 5)


@dish("watercress-pork-rib-soup")
def watercress_soup() -> None:
    """Watercress and pork rib soup with wolfberries and red dates."""
    h = bowl("#eef1f2", rim="#2f7a4a")
    z = broth("#b9a468", h=h, clear=0.45, oil="#d9cf9a")
    rng = random.Random(4)
    for _ in range(26):
        a, d = rng.uniform(0, TAU), rng.uniform(0.01, 0.055)
        x, y = d * math.cos(a), d * math.sin(a)
        blade(
            [(x - 0.009, y, z), (x, y + 0.002, z + 0.005), (x + 0.01, y, z + 0.001)],
            0.014,
            leaf_mat("#2f6b28", "#4f8f3a", 0.25),
            0.25,
            5,
        )
    bone_ribs([(-0.02, 0.016, z + 0.004), (0.022, 0.018, z + 0.004), (0.004, -0.022, z + 0.005)], "#b98a6c", 4)
    strew(
        [lambda: ball((0, 0, 0), (0.005, 0.0032, 0.003), mat("#d8351c", rough=0.2, coat=0.6), 1)],
        flat(0, 0, z + 0.006, 0.055, 0.05, 14, 3),
        3,
    )
    lumps(
        [(0.044, -0.014, z + 0.003), (-0.042, -0.016, z + 0.003)], mat("#7a1f14", rough=0.25, coat=0.5), 0.0098, 3, 0.08
    )


@dish("chicken-chop", "chicken-chop-fries-coleslaw", "chicken-chop-spaghetti", "chicken-chop-fries-mash")
def chicken_chop(v: str) -> None:
    """Chicken chop on a hot plate, with the variant's two sides."""
    z = hot_plate()
    fillet(-0.044, 0.006, z, 0.058, 0.046, 0.0115, "#b8722c", "#6b3410", 0.3, 4)
    grill_marks(-0.044, 0.006, z + 0.02, 0.06, 5, 0.8, 0.014)
    puddle(-0.036, -0.004, z + 0.018, 0.038, 0.024, "#3a1c0c", 0.005, 5, 0.4)
    if "spaghetti" in v:
        noodles(0.066, 0.02, z, 0.044, 0.04, 0.02, "#e6bf62", 46, 0.0017, 5)
        puddle(0.066, 0.02, z + 0.017, 0.022, 0.018, "#b8301a", 0.005, 3)
    else:
        fries(0.066, 0.03, z, 24, 3)
    if "mash" in v:
        ball((0.062, -0.034, z + 0.004), (0.025, 0.022, 0.014), mat("#f3e2a8", rough=0.4, sss=0.1), 4, 0.05)
        puddle(0.062, -0.034, z + 0.017, 0.013, 0.011, "#4a2410", 0.003, 4)
    else:
        coleslaw(0.062, -0.034, z)


@dish("aglio-olio")
def aglio_olio() -> None:
    """Spaghetti aglio olio with mushrooms, sliced garlic and chilli."""
    z = plate("#fbfaf6", 0.132)
    noodles(0, 0, z, 0.07, 0.066, 0.03, "#ecc86a", 84, 0.0017, 5, 1, 0.7)
    slices(
        -0.012,
        0.012,
        z + 0.027,
        5,
        mat("#c0a07c", rough=0.35, coat=0.3),
        mat("#6b4a30", rough=0.4),
        (0.026, 0.014),
        (0.013, 0.001),
        0.4,
        0.004,
        0.3,
    )
    slices(
        0.022,
        -0.018,
        z + 0.024,
        4,
        mat("#c0a07c", rough=0.35, coat=0.3),
        mat("#6b4a30", rough=0.4),
        (0.024, 0.013),
        (0.013, 0.001),
        -0.5,
        0.004,
        0.3,
    )
    chillies(heap(0, 0, z + 0.004, 0.05, 0.046, 0.029, 14, 3), 3)
    coriander(heap(0, 0, z + 0.005, 0.055, 0.05, 0.029, 34, 6), 6)
    strew(
        [lambda: box((0, 0, 0), (0.0055, 0.004, 0.0012), mat("#f0dca0", rough=0.4), 0.0004)],
        heap(0, 0, z + 0.004, 0.05, 0.046, 0.029, 22, 7),
        7,
    )


@dish("spaghetti-bolognese")
def bolognese() -> None:
    """Spaghetti bolognese with grated cheese."""
    z = plate("#fbfaf6", 0.132)
    noodles(0, 0, z, 0.074, 0.07, 0.024, "#ecc86a", 80, 0.0018, 5, 1, 0.5)
    puddle(0, 0.002, z + 0.02, 0.044, 0.04, "#a02a12", 0.009, 4, 0.4)
    lumps(
        heap(0, 0.002, z + 0.022, 0.04, 0.036, 0.009, 60, 4),
        mat("#7a2a16", rough=0.35, coat=0.5, vary=0.4, vary_scale=90),
        0.0055,
        4,
        0.2,
    )
    strew(
        [lambda: tube([(-0.003, 0, 0), (0, 0.001, 0.001), (0.003, 0, 0)], 0.0009, mat("#f8e9b4", rough=0.5))],
        heap(0, 0.002, z + 0.026, 0.022, 0.02, 0.008, 60, 5),
        5,
    )
    coriander(flat(0, 0, z + 0.034, 0.018, 0.016, 8, 6), 6)


@dish("fish-and-chips", "fish-and-chips", "grilled-fish-set")
def fish_and_chips(v: str) -> None:
    """Battered fish and chips, or the grilled fish set, by the variant."""
    z = oval("#fbfaf6", 0.155, 0.112)
    if v == "fish-and-chips":
        fillet(-0.036, 0.012, z, 0.076, 0.03, 0.0135, "#d99c3a", "#a8641c", 0.35, 4, 0.5)
        fries(0.066, 0.02, z, 30, 3)
        dip(0.03, -0.06, z, "#f6f3e2", 0.023, h=0.016, bits="#6f9a3e")
    else:
        fillet(-0.036, 0.012, z, 0.072, 0.032, 0.0095, "#f0dcc0", "#b9773a", 0.35, 4)
        grill_marks(-0.036, 0.012, z + 0.0165, 0.05, 6, 1.3, 0.017)
        lumps(
            heap(0.07, 0.03, z + 0.002, 0.026, 0.022, 0.01, 11, 3), mat("#f3e3a8", rough=0.4, coat=0.2), 0.0115, 4, 0.08
        )
        strew(
            [lambda: ball((0, 0, 0), (0.0042, 0.0034, 0.0032), mat("#f4cf3e", rough=0.2, coat=0.5), 1)],
            heap(0.058, -0.036, z, 0.026, 0.018, 0.009, 90, 5),
            5,
        )
        greens(0.004, -0.06, z, 4, 0.034, 4)
    group(
        lambda: prism(
            [(0, 0), (0.026, -0.011), (0.03, 0), (0.026, 0.011)],
            0,
            0.014,
            mat("#f4d63c", rough=0.2, coat=0.5, sss=0.2),
            0.002,
        ),
        (-0.075, -0.054, z + 0.002),
        0.5,
    )


@dish("black-pepper-steak")
def black_pepper_steak() -> None:
    """A seared steak on a hot plate with potato, vegetables and pepper sauce."""
    z = hot_plate()
    fillet(-0.044, 0.006, z, 0.06, 0.044, 0.0145, "#5a2c18", "#2a1008", 0.25, 6)
    grill_marks(-0.044, 0.006, z + 0.0245, 0.064, 5, 0.7, 0.014)
    ball((0.066, 0.032, z + 0.008), (0.03, 0.022, 0.016), mat("#c98f4a", rough=0.6, vary=0.3, vary_scale=40), 4, 0.05)
    ball((0.066, 0.032, z + 0.021), (0.014, 0.009, 0.005), mat("#f7f0dc", rough=0.3), 3, 0.08)
    cubes(heap(0.066, -0.02, z, 0.022, 0.016, 0.006, 9, 3), "#ea7f24", 0.0105)
    lumps(
        heap(0.056, -0.028, z + 0.003, 0.026, 0.018, 0.008, 8, 5),
        mat("#3a8030", rough=0.5, vary=0.3, vary_scale=120, bump=1.0, bump_scale=160),
        0.0105,
        5,
        0.3,
    )
    dip(-0.004, -0.058, z, "#1c100a", 0.026, h=0.02, bits="#5a3a20")
