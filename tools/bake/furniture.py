"""Models of every placeable, built around the centre of its unrotated footprint.

Each builder draws the piece facing south, in tiles. ``ITEMS`` records what the renderer needs
besides the picture: the footprint, how many of the four rotations differ, the height of a seat,
the shape of a table top and the band the sprite sorts in.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from itertools import pairwise
from typing import Any

import food
import plants
import signage
from kit import (
    Build,
    Colour,
    ball,
    bmesh,
    box,
    bpy,
    chrome,
    cylinder,
    disc,
    from_bmesh,
    glass,
    group,
    image_mat,
    lathe,
    mat,
    model,
    plastic,
    poster,
    prism,
    rounded,
    scanned,
    scatter,
    sheet,
    slab,
    steel,
    tiles,
    tube,
    wood,
)

HANG = 1.95
ORANGE = "#d4581c"
GREEN = "#1b6b3b"
YELLOW = "#f2b01a"
BLACK = "#1b1c1e"


@dataclass
class Item:
    """One placeable and its rendering facts.

    Attributes:
        name: The content ID.
        width: Footprint from west to east in tiles.
        depth: Footprint from south to north in tiles.
        build: Models the item standing on the floor around the origin.
        spins: Distinct rotations to render; 1 for an item that looks the same from every side.
        top: Shape (``round`` or ``rect``), half width, half depth and height of a table top.
        band: What the item sorts with: ``floor`` (its near edge), ``north`` (its far edge, for
            things fixed to a wall) or ``over`` (everything; it hangs overhead).
        frames: Drawings in the item's loop.
        spinner: Models a part that the game turns itself, such as fan blades.
        spinner_at: Where that part's hub is.
        light: Position of a lamp and the reach of its light, in tiles.
    """

    name: str
    width: int
    depth: int
    build: Build
    spins: int = 4
    top: tuple[str, float, float, float] | None = None
    band: str = "floor"
    frames: int = 1
    spinner: Build | None = None
    spinner_at: tuple[float, float, float] = (0, 0, 0)
    light: tuple[float, float, float] | None = None


ITEMS: dict[str, Item] = {}


def item(name: str, width: int, depth: int, **facts: Any) -> Callable[[Build], Build]:
    """Register a builder."""

    def wrap(build: Build) -> Build:
        """Add the builder to ``ITEMS``."""
        ITEMS[name] = Item(name, width, depth, build, **facts)
        return build

    return wrap


def build_frame(item: Item, frame: int) -> None:
    """Model an item at one drawing of its loop.

    Args:
        item: The item; one that does not move has a single frame.
        frame: The drawing, from 0 to ``item.frames - 1``.
    """
    global FAN_PHASE
    # Three-bladed fans look the same after a third of a turn; the fountain's loop counts from 0 to 1.
    loop = 1.0 if item.name == "courtyard-water-feature" else 2 * math.pi / 3
    FAN_PHASE = frame / item.frames * loop
    try:
        item.build()
    finally:
        FAN_PHASE = 0.0


def iron() -> bpy.types.Material:
    """Black powder-coated steel."""
    return mat(BLACK, rough=0.42, bump=0.05)


def laminate(colour: str, vary: float = 0.04) -> bpy.types.Material:
    """Wipe-clean table laminate with a soft sheen."""
    return mat(colour, rough=0.24, coat=0.35, vary=vary, vary_scale=2.5)


def terrazzo(base: str = "#d9d4c8") -> bpy.types.Material:
    """Polished terrazzo."""
    return scanned(
        "terrazzo_tiles", 1.6, tint=base, tint_amount=0.35, rough_shift=0.05, bump=0.0, value=1.25, saturation=0.7
    )


def granite() -> bpy.types.Material:
    """Speckled polished granite."""
    return mat("#8d8a87", rough=0.16, coat=0.5, vary=0.6, vary_scale=60, second="#4d4b4c")


def pedestal(height: float, spread: float = 0.3, arms: int = 4) -> None:
    """A cast-iron post with upswept arms and a bolted foot plate, as fixed hawker tables have."""
    cylinder((0, 0, 0), 0.17, 0.018, iron())
    cylinder((0, 0, 0), 0.048, height - 0.03, iron())
    for i in range(arms):
        a = math.pi / arms + i * 2 * math.pi / arms
        x, y = math.cos(a), math.sin(a)
        tube(
            [
                (x * 0.03, y * 0.03, height - 0.36),
                (x * spread * 0.45, y * spread * 0.45, height - 0.22),
                (x * spread, y * spread, height - 0.045),
            ],
            0.024,
            iron(),
        )
        cylinder((x * 0.125, y * 0.125, 0.016), 0.014, 0.012, chrome())


def legs(
    xs: Sequence[float], ys: Sequence[float], height: float, material: bpy.types.Material, radius: float = 0.022
) -> None:
    """Four straight tube legs with rubber feet."""
    for x in xs:
        for y in ys:
            cylinder((x, y, 0), radius, height, material)
            cylinder((x, y, 0), radius * 1.25, 0.03, mat("#26272a", rough=0.8))


def table_number(x: float, y: float, z: float, number: int) -> None:
    """The round white sticker with the table number."""
    art = signage.panel(
        f"table-{number}",
        96,
        96,
        "#00000000",
        [
            ("oval", (0.04, 0.04, 0.96, 0.96), "#f7f5ee"),
            ("text", (0.22, 0.25, 0.78, 0.75), str(number), "Inter-Bold", "#22262a"),
        ],
    )
    poster((x, y, z + 0.0015), 0.11, 0.11, image_mat(art, rough=0.4), face="up")


# --------------------------------------------------------------------------- tables


@item("compact-square-table", 1, 1, spins=1, top=("rect", 0.4, 0.4, 0.75))
def compact_square_table() -> None:
    """A square orange laminate table for two on one iron post."""
    prism(rounded(0.82, 0.82, 0.07), 0.715, 0.75, laminate(ORANGE), 0.01)
    prism(rounded(0.835, 0.835, 0.075), 0.722, 0.742, mat("#2a1a12", rough=0.5), 0.004)
    pedestal(0.72, 0.27)
    table_number(0.29, -0.29, 0.75, 27)


@item("round-cafe-table", 2, 2, spins=1, top=("round", 0.68, 0.68, 0.75))
def round_cafe_table() -> None:
    """The round green table of a classic centre, with its number twice."""
    prism(disc(0.7, 0.7), 0.71, 0.75, laminate(GREEN), 0.014)
    prism(disc(0.712, 0.712), 0.72, 0.74, mat("#0d2f1b", rough=0.45), 0.004)
    pedestal(0.71, 0.42)
    table_number(0.38, -0.42, 0.75, 96)
    table_number(-0.46, 0.3, 0.75, 96)


@item("long-communal-table", 4, 1, spins=2, top=("rect", 1.9, 0.38, 0.75))
def long_communal_table() -> None:
    """Two orange tables end to end, seating eight."""
    for i in range(2):
        x = -0.96 + i * 1.92
        prism(rounded(1.9, 0.8, 0.09, cx=x), 0.71, 0.75, laminate(ORANGE), 0.012)
        prism(rounded(1.915, 0.815, 0.095, cx=x), 0.72, 0.742, mat("#3a1b0d", rough=0.5), 0.004)
        for dx in (-0.62, 0.62):
            group(lambda: pedestal(0.71, 0.26), (x + dx, 0, 0))
        table_number(x + 0.8, -0.27, 0.75, 41 + i)


@item("family-trestle-table", 3, 2, spins=2, top=("rect", 1.4, 0.72, 0.75))
def family_trestle_table() -> None:
    """A plank table on splayed timber trestles."""
    planks = 6
    for i in range(planks):
        y = -0.72 + 1.44 * (i + 0.5) / planks
        tone = ("#b07a45", "#a66f3c", "#b98350")[i % 3]
        slab(-1.42, 1.42, y - 0.114, y + 0.114, 0.7, 0.75, wood(tone, "#7e5029"), 0.008)
    timber = wood("#8f5e34", "#5f3b1e", axis="z")
    for x in (-1.05, 1.05):
        for y in (-0.5, 0.5):
            group(lambda: box((0, 0, 0.35), (0.08, 0.08, 0.76), timber), (x, y, 0), tilt=(0.12 if y > 0 else -0.12, 0))
        slab(x - 0.04, x + 0.04, -0.62, 0.62, 0.62, 0.7, wood("#8f5e34", "#5f3b1e", axis="y"))
        slab(x - 0.03, x + 0.03, -0.5, 0.5, 0.22, 0.29, wood("#8f5e34", "#5f3b1e", axis="y"))
    slab(-1.05, 1.05, -0.03, 0.03, 0.24, 0.31, wood("#8f5e34", "#5f3b1e"))


@item("accessible-end-table", 2, 1, spins=4, top=("rect", 0.88, 0.4, 0.78))
def accessible_end_table() -> None:
    """A table set high, its legs kept to one end so that a wheelchair fits under the other."""
    prism(rounded(1.82, 0.82, 0.1), 0.745, 0.78, laminate("#e9e2d0"), 0.01)
    prism(rounded(1.835, 0.835, 0.105), 0.752, 0.772, mat("#1f5d8f", rough=0.4), 0.004)
    for y in (-0.27, 0.27):
        cylinder((-0.72, y, 0), 0.035, 0.75, steel())
        cylinder((0.1, y, 0), 0.035, 0.75, steel())
    slab(-0.72, 0.1, -0.03, 0.03, 0.66, 0.72, steel())
    poster((0.6, 0, 0.7825), 0.38, 0.38, image_mat(accessible_art(), rough=0.35), face="up")


def accessible_art() -> str:
    """The international wheelchair symbol, redrawn."""
    white = "#ffffff"
    return signage.panel(
        "accessible",
        256,
        256,
        "#1d5fa8",
        [
            ("oval", (0.4, 0.1, 0.53, 0.23), white),
            ("line", [(0.465, 0.27), (0.49, 0.52), (0.68, 0.52), (0.77, 0.77)], white, 22),
            ("line", [(0.475, 0.38), (0.64, 0.38)], white, 16),
            ("ring", (0.26, 0.42, 0.66, 0.86), white, 17),
        ],
        radius=30,
    )


@item("standing-snack-ledge", 2, 1, spins=2, top=("rect", 0.9, 0.2, 1.08))
def standing_snack_ledge() -> None:
    """A narrow timber ledge at standing height with a foot rail."""
    prism(rounded(1.86, 0.44, 0.08), 1.04, 1.08, wood("#a56a38", "#6e4220"), 0.01)
    for x in (-0.62, 0.62):
        cylinder((x, 0, 0), 0.16, 0.02, iron())
        cylinder((x, 0, 0), 0.04, 1.05, iron())
        tube([(x - 0.2, 0, 1.02), (x, 0, 0.86), (x + 0.2, 0, 1.02)], 0.016, iron())
    tube([(-0.62, 0, 0.24), (0.62, 0, 0.24)], 0.018, chrome())


@item("folding-overflow-table", 2, 1, spins=2, top=("rect", 0.9, 0.36, 0.74))
def folding_overflow_table() -> None:
    """A moulded folding table on crossed tube legs."""
    prism(rounded(1.86, 0.76, 0.05), 0.7, 0.74, mat("#e8e9e6", rough=0.42, bump=0.12, bump_scale=70), 0.012)
    slab(-0.006, 0.006, -0.37, 0.37, 0.738, 0.7415, mat("#7c7f80", rough=0.6), 0)
    grey = mat("#74797c", rough=0.35, metal=0.7)
    for x in (-0.66, 0.66):
        for s in (-1, 1):
            tube([(x, -0.3 * s, 0.7), (x, 0.3 * s, 0.01)], 0.016, grey)
        tube([(x, -0.32, 0.015), (x, 0.32, 0.015)], 0.018, grey)
        tube([(x, -0.32, 0.68), (x, 0.32, 0.68)], 0.018, grey)


@item("terrazzo-feature-table", 2, 2, spins=1, top=("round", 0.76, 0.76, 0.76))
def terrazzo_feature_table() -> None:
    """A terrazzo pedestal table with a brass line round its edge."""
    prism(disc(0.78, 0.78), 0.68, 0.76, terrazzo("#e6d9c6"), 0.02)
    lathe(
        [(0.0, 0), (0.42, 0), (0.42, 0.05), (0.2, 0.16), (0.16, 0.4), (0.24, 0.62), (0.4, 0.69), (0, 0.69)],
        terrazzo("#cbb9a0"),
    )
    prism(disc(0.786, 0.786), 0.71, 0.728, mat("#c9a24a", rough=0.25, metal=1), 0.003)


@item("granite-chess-table", 1, 1, spins=1, top=("rect", 0.41, 0.41, 0.75))
def granite_chess_table() -> None:
    """A granite void-deck table with a chessboard set into the top."""
    prism(rounded(0.84, 0.84, 0.03), 0.67, 0.75, granite(), 0.012)
    for i in range(8):
        for j in range(8):
            tone = "#26282b" if (i + j) % 2 else "#e6e1d4"
            slab(
                -0.24 + i * 0.06,
                -0.18 + i * 0.06,
                -0.24 + j * 0.06,
                -0.18 + j * 0.06,
                0.749,
                0.7515,
                mat(tone, rough=0.2, coat=0.4),
                0,
            )
    lathe(
        [(0, 0), (0.27, 0), (0.27, 0.07), (0.17, 0.12), (0.14, 0.5), (0.2, 0.67), (0, 0.67)],
        granite(),
        sides=8,
        angle=20,
    )


@item("banquet-turntable-table", 3, 3, spins=1, top=("round", 1.22, 1.22, 0.78))
def banquet_turntable_table() -> None:
    """A banquet table in pleated red cloth with a glass turntable and flowers."""
    cloth = mat("#b3262b", rough=0.75, vary=0.08, bump=0.1, bump_scale=90)
    over = mat("#f4efe4", rough=0.8, bump=0.1, bump_scale=90)
    bm = bmesh.new()
    sides, rings = 144, 14
    grid = []
    for r in range(rings + 1):
        t = r / rings
        row = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            fold = math.sin(a * 18) * 0.045 * t + math.sin(a * 7 + 1) * 0.02 * t
            radius = 1.27 + 0.03 * t + fold
            row.append(bm.verts.new((radius * math.cos(a), radius * math.sin(a), 0.775 - 0.7 * t)))
        grid.append(row)
    for upper, lower in pairwise(grid):
        for i in range(sides):
            j = (i + 1) % sides
            bm.faces.new((lower[i], lower[j], upper[j], upper[i]))
    from_bmesh(bm, cloth)
    prism(disc(1.275, 1.275, 96), 0.75, 0.778, cloth, 0.015)
    prism([(1.1 * math.cos(a), 1.1 * math.sin(a)) for a in [math.pi / 4 * i for i in range(8)]], 0.778, 0.782, over, 0)
    cylinder((0, 0, 0.78), 0.12, 0.03, chrome())
    prism(disc(0.56, 0.56), 0.808, 0.82, mat("#cfe3df", rough=0.05, alpha=0.55, coat=1), 0.004)
    group(plants.vase_flowers, (0, 0, 0.82), scale=0.8)


# --------------------------------------------------------------------------- seats


def stool(colour: str = YELLOW) -> None:
    """The fixed hawker stool: a round moulded seat on a black post."""
    cylinder((0, 0, 0), 0.085, 0.014, iron())
    cylinder((0, 0, 0), 0.036, 0.42, iron())
    # The seat is a shallow bowl with a rolled rim, scuffed dull where people sit.
    seat = plastic(colour, 0.24)
    lathe(
        [
            (0, 0.405),
            (0.15, 0.405),
            (0.174, 0.416),
            (0.178, 0.436),
            (0.17, 0.452),
            (0.156, 0.458),
            (0.142, 0.454),
            (0.12, 0.442),
            (0.07, 0.433),
            (0.012, 0.431),
            (0.01, 0.42),
            (0, 0.42),
        ],
        seat,
    )
    cylinder((0, 0, 0.4205), 0.009, 0.004, iron())


@item("stacking-stool", 1, 1, spins=1)
def stacking_stool() -> None:
    """The fixed stool as a placeable."""
    stool()


def shell_chair(
    colour: Colour | bpy.types.Material,
    leg: bpy.types.Material,
    has_arms: bool = False,
    cushion: bpy.types.Material | None = None,
    scale: float = 1.0,
) -> None:
    """A moulded shell on tube legs; the back is to the north."""
    shell = colour if isinstance(colour, bpy.types.Material) else plastic(colour)
    bm = bmesh.new()
    cols, profile = (
        12,
        [
            (-0.2, 0.445),
            (-0.17, 0.46),
            (-0.05, 0.45),
            (0.08, 0.442),
            (0.15, 0.45),
            (0.185, 0.49),
            (0.2, 0.56),
            (0.21, 0.68),
            (0.225, 0.8),
            (0.235, 0.86),
        ],
    )
    grid = []
    for k, (y, z) in enumerate(profile):
        row = []
        for i in range(cols + 1):
            u = i / cols * 2 - 1
            half = 0.21 - (0.02 if k == 0 else 0) - max(0, k - 7) * 0.012
            curl = abs(u) ** 3 * (0.025 if k < 5 else 0.0)
            wrap = -(abs(u) ** 2.5) * (0.04 if k >= 5 else 0)
            row.append(bm.verts.new((u * half, y + wrap, z + curl)))
        grid.append(row)
    for a, b in pairwise(grid):
        for i in range(cols):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    obj = from_bmesh(bm, shell)
    solid = obj.modifiers.new("solid", "SOLIDIFY")
    solid.thickness = 0.014
    obj.modifiers.new("smooth", "SUBSURF").render_levels = 2
    for x in (-0.17, 0.17):
        tube([(x, -0.15, 0.44), (x * 1.12, -0.19, 0.0)], 0.013, leg, is_smooth=False)
        tube([(x, 0.15, 0.44), (x * 1.12, 0.21, 0.0)], 0.013, leg, is_smooth=False)
    if has_arms:
        for x in (-0.235, 0.235):
            tube([(x, -0.16, 0.44), (x, -0.17, 0.62), (x, -0.12, 0.67), (x, 0.14, 0.68), (x, 0.2, 0.66)], 0.014, leg)
            box((x, -0.0, 0.685), (0.05, 0.28, 0.024), wood("#9a673a", "#6c4323", axis="y"), 0.01)
    if cushion:
        ball((0, -0.02, 0.475), (0.18, 0.17, 0.035), cushion)
        group(lambda: ball((0, 0, 0), (0.16, 0.03, 0.14), cushion), (0, 0.185, 0.69), tilt=(-0.12, 0))


@item("moulded-back-chair", 1, 1)
def moulded_back_chair() -> None:
    """A red moulded chair on chrome legs."""
    shell_chair("#c9391f", chrome())


@item("two-person-bench", 2, 1, spins=2)
def two_person_bench() -> None:
    """A yellow moulded bench on two posts."""
    prism(rounded(1.7, 0.34, 0.12), 0.41, 0.45, plastic(YELLOW, 0.3), 0.014)
    for x in (-0.52, 0.52):
        cylinder((x, 0, 0), 0.1, 0.014, iron())
        cylinder((x, 0, 0), 0.036, 0.41, iron())
    slab(-0.6, 0.6, -0.03, 0.03, 0.375, 0.41, iron())


@item("easy-rise-arm-chair", 1, 1)
def easy_rise_arm_chair() -> None:
    """A cushioned armchair with timber armrests to push up from."""
    shell_chair(plastic("#1f6f66"), steel(), has_arms=True, cushion=mat("#2b8c80", rough=0.6, bump=0.1))


@item("high-counter-stool", 1, 1, spins=1)
def high_counter_stool() -> None:
    """A turned timber stool for the standing ledge, with a foot ring."""
    lathe([(0, 0.7), (0.15, 0.7), (0.17, 0.715), (0.17, 0.735), (0.15, 0.75), (0, 0.742)], wood("#a66b38", "#744521"))
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        x, y = math.cos(a), math.sin(a)
        tube([(x * 0.09, y * 0.09, 0.7), (x * 0.2, y * 0.2, 0.0)], 0.014, iron(), is_smooth=False)
    tube(
        [(0.165 * math.cos(a), 0.165 * math.sin(a), 0.26) for a in [i * math.pi / 8 for i in range(16)]],
        0.01,
        chrome(),
        is_closed=True,
    )


@item("booster-family-chair", 1, 1)
def booster_family_chair() -> None:
    """A timber chair with a yellow booster seat and its harness strapped in."""
    timber = wood("#b98550", "#875628", axis="z")
    for x in (-0.19, 0.19):
        slab(x - 0.02, x + 0.02, -0.2, -0.16, 0, 0.66, timber)
        slab(x - 0.02, x + 0.02, 0.16, 0.2, 0, 0.92, timber)
        slab(x - 0.02, x + 0.02, -0.2, 0.2, 0.63, 0.66, wood("#b98550", "#875628", axis="y"))
    slab(-0.21, 0.21, -0.21, 0.19, 0.42, 0.45, wood("#b98550", "#875628"))
    for z in (0.7, 0.8, 0.89):
        slab(-0.19, 0.19, 0.17, 0.195, z - 0.025, z + 0.025, wood("#b98550", "#875628"))
    box((0, -0.01, 0.49), (0.32, 0.33, 0.09), plastic("#f0c22e"), 0.03)
    box((0, 0.13, 0.62), (0.3, 0.05, 0.24), plastic("#f0c22e"), 0.025)
    slab(-0.02, 0.02, -0.18, 0.1, 0.533, 0.54, mat("#2c3e63", rough=0.7))
    slab(-0.16, 0.16, -0.03, 0.0, 0.533, 0.545, mat("#2c3e63", rough=0.7))


@item("cushioned-dining-chair", 1, 1)
def cushioned_dining_chair() -> None:
    """A dark timber dining chair with an upholstered seat and back."""
    timber = wood("#6e4224", "#432411", axis="z")
    for x in (-0.18, 0.18):
        slab(x - 0.02, x + 0.02, -0.2, -0.16, 0, 0.44, timber)
        slab(x - 0.02, x + 0.02, 0.17, 0.21, 0, 0.93, timber)
    slab(-0.21, 0.21, -0.21, 0.2, 0.4, 0.44, wood("#6e4224", "#432411"))
    cloth = mat("#9b3a2c", rough=0.75, vary=0.06, bump=0.25, bump_scale=120)
    prism(rounded(0.4, 0.39, 0.06), 0.44, 0.51, cloth, 0.03)
    box((0, 0.17, 0.75), (0.34, 0.06, 0.3), cloth, 0.028)


@item("three-person-communal-bench", 3, 1, spins=2)
def three_person_communal_bench() -> None:
    """A slatted timber bench on three iron posts."""
    for i, y in enumerate((-0.12, 0, 0.12)):
        slab(
            -1.38, 1.38, y - 0.055, y + 0.055, 0.41, 0.45, wood(("#b27b46", "#a87140", "#bb8650")[i], "#805128"), 0.008
        )
    for x in (-1.0, 0, 1.0):
        slab(x - 0.03, x + 0.03, -0.17, 0.17, 0.37, 0.41, iron())
        cylinder((x, 0, 0), 0.034, 0.38, iron())
        cylinder((x, 0, 0), 0.1, 0.014, iron())


@item("acoustic-booth-seat", 2, 1)
def acoustic_booth_seat() -> None:
    """A padded booth for two inside a felt surround."""
    felt = mat("#20524a", rough=0.9, vary=0.1, vary_scale=40, bump=0.3, bump_scale=150)
    seat = mat("#c06a2b", rough=0.5, coat=0.1, vary=0.06, bump=0.12)
    slab(-0.95, 0.95, 0.28, 0.42, 0, 1.25, felt, 0.05)
    for x in (-0.9, 0.9):
        slab(x - 0.06, x + 0.06, -0.24, 0.4, 0, 1.0, felt, 0.05)
    slab(-0.84, 0.84, -0.24, 0.28, 0.06, 0.36, mat("#17352f", rough=0.6))
    for x in (-0.42, 0.42):
        box((x, -0.0, 0.42), (0.81, 0.5, 0.12), seat, 0.045)
        for k in range(4):
            box((x - 0.3 + k * 0.2, 0.25, 0.74), (0.195, 0.09, 0.5), seat, 0.04)


@item("swivel-perch-seat", 1, 1)
def swivel_perch_seat() -> None:
    """A vinyl bar seat with a low back on a chrome post."""
    cylinder((0, 0, 0), 0.17, 0.022, chrome())
    cylinder((0, 0, 0), 0.03, 0.56, chrome())
    tube(
        [(0.13 * math.cos(a), 0.13 * math.sin(a), 0.22) for a in [i * math.pi / 8 for i in range(16)]],
        0.009,
        chrome(),
        is_closed=True,
    )
    vinyl = mat("#a62f23", rough=0.35, coat=0.3)
    lathe([(0, 0.56), (0.16, 0.56), (0.18, 0.585), (0.17, 0.62), (0, 0.63)], vinyl)
    tube(
        [(-0.15, 0.09, 0.78), (-0.1, 0.17, 0.79), (0, 0.195, 0.79), (0.1, 0.17, 0.79), (0.15, 0.09, 0.78)], 0.045, vinyl
    )
    tube([(0, 0.12, 0.57), (0, 0.2, 0.62), (0, 0.2, 0.78)], 0.014, chrome())


@item("companion-transfer-bench", 2, 1)
def companion_transfer_bench() -> None:
    """A bench of one blue and one pale seat with a grab rail for moving across from a wheelchair."""
    for x, colour in ((-0.44, "#2269a8"), (0.44, "#d8d4c8")):
        box((x, -0.02, 0.45), (0.82, 0.42, 0.06), mat(colour, rough=0.45, coat=0.15), 0.025)
        box((x, 0.19, 0.72), (0.82, 0.05, 0.3), mat(colour, rough=0.45, coat=0.15), 0.022)
    legs((-0.75, 0, 0.75), (-0.18, 0.17), 0.43, steel(), 0.02)
    tube(
        [
            (-0.92, -0.2, 0),
            (-0.92, -0.2, 0.68),
            (-0.92, -0.14, 0.75),
            (-0.92, 0.12, 0.75),
            (-0.92, 0.18, 0.7),
            (-0.92, 0.18, 0),
        ],
        0.02,
        chrome(),
    )
    poster((-0.44, -0.02, 0.4815), 0.2, 0.2, image_mat(accessible_art(), rough=0.4), face="up")


@item("four-person-teak-bench", 4, 1)
def four_person_teak_bench() -> None:
    """A long teak garden bench with a slatted back."""
    for i in range(4):
        y = -0.17 + i * 0.105
        slab(
            -1.9,
            1.9,
            y - 0.045,
            y + 0.045,
            0.42,
            0.45,
            wood(("#8a5328", "#7d4a22", "#94602f", "#84502a")[i], "#55300f", rough=0.35),
            0.008,
        )
    for z in (0.62, 0.72, 0.82):
        slab(-1.9, 1.9, 0.2, 0.225, z - 0.036, z + 0.036, wood("#8a5328", "#55300f", rough=0.35), 0.008)
    timber = wood("#7a4822", "#4c2a10", axis="z")
    for x in (-1.8, -0.6, 0.6, 1.8):
        slab(x - 0.03, x + 0.03, -0.2, -0.14, 0, 0.42, timber)
        slab(x - 0.03, x + 0.03, 0.17, 0.225, 0, 0.88, timber)
    for x in (-1.86, 1.86):
        slab(x - 0.035, x + 0.035, -0.22, 0.2, 0.62, 0.655, wood("#8a5328", "#55300f", axis="y"))
        slab(x - 0.025, x + 0.025, -0.2, -0.15, 0.42, 0.62, timber)


@item("rattan-lounge-chair", 1, 1)
def rattan_lounge_chair() -> None:
    """A woven cane tub chair with cream cushions."""
    cane = mat("#b98a4e", rough=0.6, vary=0.25, vary_scale=30, bump=0.8, bump_scale=60, second="#8b6230")
    rail = mat("#a67439", rough=0.45, coat=0.2)
    for k in range(9):
        z = 0.12 + k * 0.055
        span = [
            (0.33 * math.cos(a), 0.3 * math.sin(a) + 0.02, z + max(0, math.sin(a)) * 0.012 * k)
            for a in [math.radians(-28 + i * 236 / 16) for i in range(17)]
        ]
        tube(span, 0.02, cane)
    for i in range(13):
        a = math.radians(-20 + i * 220 / 12)
        lift = max(0, math.sin(a)) * 0.26
        tube(
            [
                (0.34 * math.cos(a), 0.31 * math.sin(a) + 0.02, 0.05),
                (0.34 * math.cos(a), 0.31 * math.sin(a) + 0.02, 0.6 + lift),
            ],
            0.009,
            rail,
            is_smooth=False,
        )
    tube(
        [
            (0.35 * math.cos(a), 0.32 * math.sin(a) + 0.02, 0.61 + max(0, math.sin(a)) * 0.26)
            for a in [math.radians(-28 + i * 236 / 20) for i in range(21)]
        ],
        0.03,
        rail,
    )
    cushion = mat("#e9dfc8", rough=0.85, bump=0.15, bump_scale=120)
    prism(rounded(0.52, 0.5, 0.12), 0.32, 0.43, cushion, 0.045)
    group(lambda: box((0, 0, 0), (0.44, 0.1, 0.34), cushion, 0.045), (0, 0.2, 0.6), tilt=(-0.25, 0))


# --------------------------------------------------------------------------- service pieces


def cabinet(
    width: float,
    depth: float,
    height: float,
    body: bpy.types.Material,
    top: bpy.types.Material | None = None,
    doors: int = 2,
    kick: float = 0.08,
    front: bpy.types.Material | None = None,
    handle: bpy.types.Material | None = None,
) -> None:
    """A base cabinet with a recessed kick, doors and a worktop."""
    slab(-width / 2 + 0.03, width / 2 - 0.03, -depth / 2 + 0.05, depth / 2, 0, kick, mat("#26282a", rough=0.7))
    slab(-width / 2, width / 2, -depth / 2 + 0.01, depth / 2, kick, height, body, 0.008)
    pitch = width / doors
    for i in range(doors):
        x = -width / 2 + pitch * (i + 0.5)
        box((x, -depth / 2, (kick + height) / 2), (pitch - 0.03, 0.02, height - kick - 0.04), front or body, 0.006)
        side = 1 if i % 2 == 0 else -1
        box(
            (x + side * (pitch / 2 - 0.07), -depth / 2 - 0.018, height - 0.17),
            (0.016, 0.016, 0.14),
            handle or chrome(),
            0.006,
        )
    if top:
        slab(
            -width / 2 - 0.015,
            width / 2 + 0.015,
            -depth / 2 - 0.02,
            depth / 2 + 0.005,
            height,
            height + 0.035,
            top,
            0.01,
        )


def bottle(
    x: float, y: float, z: float, colour: str, height: float = 0.2, radius: float = 0.03, cap: str = "#d8d8d2"
) -> None:
    """A sauce bottle."""
    obj = lathe(
        [
            (0, 0),
            (radius, 0),
            (radius, height * 0.6),
            (radius * 0.45, height * 0.78),
            (radius * 0.42, height * 0.9),
            (0, height * 0.9),
        ],
        mat(colour, rough=0.15, coat=0.6),
        sides=20,
    )
    obj.location = (x, y, z)
    cylinder((x, y, z + height * 0.88), radius * 0.5, height * 0.12, plastic(cap), sides=16)


def tub(
    x: float, y: float, z: float, radius: float, height: float, body: bpy.types.Material, fill: bpy.types.Material
) -> bpy.types.Object:
    """An open round tub with something in it."""
    obj = lathe(
        [
            (0, 0),
            (radius * 0.85, 0),
            (radius, height),
            (radius * 0.92, height),
            (radius * 0.9, height * 0.8),
            (0, height * 0.8),
        ],
        body,
        sides=28,
    )
    obj.location = (x, y, z)
    lid = ball((x, y, z + height * 0.72), (radius * 0.88, radius * 0.88, height * 0.16), fill, 3, 0.06)
    return lid


def chopsticks(
    x: float, y: float, z: float, count: int = 14, seed: int = 1, colour: str = "#b3302a", height: float = 0.24
) -> None:
    """A cylinder of chopsticks."""
    lathe_obj = lathe([(0, 0), (0.05, 0), (0.052, 0.13), (0.045, 0.13), (0.043, 0.02), (0, 0.02)], steel(), sides=24)
    lathe_obj.location = (x, y, z)

    def place(rng: random.Random, _: int) -> None:
        """Lean one chopstick outwards at random."""
        a, r = rng.uniform(0, 6.28), rng.uniform(0, 0.028)
        tube(
            [
                (x + r * math.cos(a), y + r * math.sin(a), z + 0.02),
                (x + r * 1.7 * math.cos(a), y + r * 1.7 * math.sin(a), z + height),
            ],
            0.0045,
            mat(colour, rough=0.4),
            is_smooth=False,
        )

    scatter(count, place, seed)


def plate_stack(x: float, y: float, z: float, count: int, radius: float = 0.11, colour: str = "#f2f1ec") -> None:
    """A stack of melamine plates."""
    material = mat(colour, rough=0.2, coat=0.5)
    for i in range(count):
        obj = lathe(
            [(0, 0), (radius * 0.6, 0), (radius, 0.018), (radius * 0.98, 0.022), (radius * 0.6, 0.007), (0, 0.007)],
            material,
            sides=32,
        )
        obj.location = (x + (i % 3 - 1) * 0.002, y, z + i * 0.011)


def bowl_stack(x: float, y: float, z: float, count: int, radius: float = 0.085, colour: str = "#f2f1ec") -> None:
    """A stack of bowls."""
    material = mat(colour, rough=0.2, coat=0.5)
    for i in range(count):
        obj = lathe(
            [
                (0, 0),
                (radius * 0.45, 0),
                (radius * 0.85, 0.035),
                (radius, 0.07),
                (radius * 0.95, 0.07),
                (radius * 0.8, 0.036),
                (0, 0.012),
            ],
            material,
            sides=32,
        )
        obj.location = (x, y, z + i * 0.017)


def tray_stack(
    x: float, y: float, z: float, count: int, colour: str = "#3a231a", width: float = 0.42, depth: float = 0.3
) -> None:
    """A stack of brown fibreglass trays."""
    for i in range(count):
        prism(
            rounded(width, depth, 0.04, cx=x + (i * 7 % 5 - 2) * 0.002, cy=y),
            z + i * 0.017,
            z + i * 0.017 + 0.012,
            mat(colour, rough=0.45),
            0.004,
        )


@item("queue-ticket-dispenser", 1, 1)
def queue_ticket_dispenser() -> None:
    """A red queue-number machine on a post, its ticket hanging out."""
    cylinder((0, 0, 0), 0.17, 0.022, steel())
    cylinder((0, 0, 0), 0.032, 0.98, steel())
    box((0, 0, 1.1), (0.26, 0.15, 0.32), plastic("#c0341f"), 0.04)
    art = signage.panel(
        "ticket",
        256,
        256,
        "#fff7e2",
        [
            ("text", (0.08, 0.06, 0.92, 0.3), "TAKE A NO.", "Inter-Black", "#a92c1a"),
            ("rect", (0.14, 0.38, 0.86, 0.9), "#1a1f22", 0.05),
            ("text", (0.2, 0.44, 0.8, 0.84), "047", "JetBrainsMono-ExtraBold", "#ff6a3c"),
        ],
    )
    poster((0, -0.077, 1.12), 0.2, 0.2, image_mat(art, emit=0.5))
    sheet(
        [(-0.05, -0.08, 0.98), (0.05, -0.08, 0.98), (0.05, -0.13, 0.93), (-0.05, -0.13, 0.93)],
        mat("#ffffff", rough=0.9),
    )


@item("condiment-counter", 2, 1)
def condiment_counter() -> None:
    """A sauce counter: tubs with ladles, bottles, chopsticks and tissues behind a sneeze guard."""
    cabinet(1.8, 0.62, 0.86, wood("#a56b38", "#6d4120"), steel(), 3)
    steel_tub = steel(0.2)
    for i, colour in enumerate(("#b3200f", "#3f7a2a", "#5a2410", "#e3b23c", "#8f1d12")):
        tub(
            -0.7 + i * 0.19,
            0.08,
            0.895,
            0.075,
            0.075,
            steel_tub,
            mat(colour, rough=0.25, coat=0.6, vary=0.4, vary_scale=50, bump=0.5, bump_scale=60),
        )
        tube([(-0.69 + i * 0.19, 0.06, 0.95), (-0.66 + i * 0.19, 0.0, 1.05)], 0.006, chrome())
    for i, colour in enumerate(("#1e120c", "#7a1d10", "#d9801a")):
        bottle(0.3 + i * 0.09, 0.16, 0.895, colour, 0.24)
    chopsticks(0.62, 0.12, 0.895)
    chopsticks(0.75, 0.12, 0.895, 8, 3, "#c9cccf", 0.2)
    box((0.68, -0.12, 0.94), (0.2, 0.13, 0.09), plastic("#ffffff"), 0.015)
    box((0.68, -0.12, 0.988), (0.12, 0.07, 0.02), mat("#fbfbf8", rough=0.95), 0.004)
    slab(-0.88, 0.88, 0.24, 0.26, 0.9, 1.18, glass(), 0.002)


@item("cutlery-napkin-station", 1, 1)
def cutlery_napkin_station() -> None:
    """A green cabinet with chopsticks, cutlery, a napkin dispenser and small trays."""
    cabinet(0.78, 0.5, 0.88, mat("#1f6e4a", rough=0.4, coat=0.2), steel(), 2)
    for i, (n, colour, h) in enumerate(((14, "#b3302a", 0.24), (10, "#c9cccf", 0.2), (12, "#d8b98a", 0.24))):
        chopsticks(-0.25 + i * 0.13, 0.1, 0.915, n, i + 2, colour, h)
    box((0.23, 0.06, 0.985), (0.18, 0.2, 0.14), steel(), 0.02)
    box((0.23, -0.045, 0.97), (0.12, 0.02, 0.05), mat("#fbfbf8", rough=0.95), 0.004)
    tray_stack(-0.12, -0.11, 0.915, 3, "#efece2", 0.3, 0.15)


@item("water-carafe-station", 2, 1)
def water_carafe_station() -> None:
    """A cabinet with two carafes, a water urn and rows of glasses."""
    cabinet(1.8, 0.6, 0.86, mat("#d8d2c0", rough=0.45), wood("#a56b38", "#6d4120"), 3)
    water = mat("#a9d6dd", rough=0.03, alpha=0.5, coat=1)
    for x in (-0.6, -0.36):
        obj = lathe(
            [
                (0, 0),
                (0.085, 0),
                (0.09, 0.15),
                (0.05, 0.25),
                (0.06, 0.32),
                (0.054, 0.32),
                (0.045, 0.25),
                (0.08, 0.15),
                (0, 0.02),
            ],
            glass("#dff1f3"),
        )
        obj.location = (x, 0.05, 0.895)
        cylinder((x, 0.05, 0.905), 0.076, 0.14, water)
        for k in range(3):
            ball(
                (x + 0.03 * math.cos(k * 2), 0.05 + 0.03 * math.sin(k * 2), 1.03),
                (0.022, 0.022, 0.006),
                mat("#e9d64a", rough=0.4),
            )
    cylinder((0.05, 0.08, 0.895), 0.12, 0.34, steel(0.2))
    ball((0.05, 0.08, 1.235), (0.12, 0.12, 0.05), steel(0.2))
    tube([(0.05, -0.04, 0.95), (0.05, -0.1, 0.95), (0.05, -0.1, 0.92)], 0.012, chrome())
    for i in range(4):
        for j in range(3):
            obj = lathe(
                [(0, 0), (0.027, 0), (0.034, 0.09), (0.03, 0.09), (0.024, 0.01), (0, 0.01)], glass("#dfe9ea"), sides=20
            )
            obj.location = (0.38 + i * 0.1, -0.12 + j * 0.12, 0.895)
    art = signage.panel(
        "water",
        512,
        160,
        "#1c6b86",
        [("text", (0.08, 0.2, 0.92, 0.8), "DRINKING WATER", "Inter-Bold", "#ffffff")],
        radius=16,
    )
    poster((0, -0.32, 0.62), 0.9, 0.24, image_mat(art))


@item("order-pickup-shelf", 2, 1)
def order_pickup_shelf() -> None:
    """A lit collection shelf holding paper bags and takeaway boxes."""
    frame = iron()
    for x in (-0.86, 0, 0.86):
        for y in (-0.2, 0.2):
            slab(x - 0.018, x + 0.018, y - 0.018, y + 0.018, 0, 1.4, frame, 0.004)
    timber = wood("#b27c48", "#80522a")
    for z in (0.3, 0.72, 1.12):
        slab(-0.88, 0.88, -0.22, 0.22, z, z + 0.03, timber, 0.006)
    art = signage.panel(
        "pickup",
        640,
        110,
        "#d4581c",
        [("text", (0.05, 0.18, 0.95, 0.82), "ORDER PICK-UP", "Inter-Black", "#fff6df")],
        radius=10,
    )
    box((0, -0.21, 1.4), (1.76, 0.03, 0.2), frame)
    poster((0, -0.228, 1.4), 1.66, 0.18, image_mat(art, emit=0.35))
    paper, foam = mat("#c59a63", rough=0.85, vary=0.08), mat("#f4f3ee", rough=0.6)
    for i, (x, z) in enumerate(
        ((-0.62, 0.75), (-0.3, 0.75), (0.5, 0.75), (-0.5, 0.33), (0.3, 0.33), (0.62, 0.33), (-0.6, 1.15), (0.36, 1.15))
    ):
        if i % 3 == 0:
            box((x, 0, z + 0.05), (0.2, 0.2, 0.09), foam, 0.012)
            box((x, 0, z + 0.14), (0.2, 0.2, 0.09), foam, 0.012)
        else:
            box((x, 0, z + 0.11), (0.19, 0.13, 0.22), paper, 0.006)
            tube(
                [
                    (x - 0.05, -0.065, z + 0.21),
                    (x - 0.03, -0.065, z + 0.28),
                    (x + 0.03, -0.065, z + 0.28),
                    (x + 0.05, -0.065, z + 0.21),
                ],
                0.005,
                paper,
            )


def display_case(tone: str, glow: str, goods: Callable[[], None], name: str) -> None:
    """A glass-fronted display cabinet."""
    cabinet(1.8, 0.66, 0.62, steel(), None, 3)
    slab(-0.9, 0.9, -0.33, 0.33, 0.62, 0.66, steel())
    for z in (0.66, 0.9):
        slab(-0.86, 0.86, -0.24, 0.3, z, z + 0.012, steel(0.18), 0.002)
    slab(-0.9, 0.9, 0.3, 0.33, 0.66, 1.22, steel())
    slab(-0.9, 0.9, -0.16, 0.33, 1.18, 1.22, steel())
    for x in (-0.895, 0.895):
        slab(x - 0.006, x + 0.006, -0.3, 0.3, 0.66, 1.18, glass(), 0)
    sheet([(-0.89, -0.32, 0.67), (0.89, -0.32, 0.67), (0.89, -0.16, 1.18), (-0.89, -0.16, 1.18)], glass())
    slab(-0.84, 0.84, -0.12, -0.08, 1.155, 1.178, mat(glow, emit=5), 0.004)
    goods()
    art = signage.panel(
        name,
        640,
        90,
        tone,
        [("text", (0.05, 0.15, 0.95, 0.85), name.replace("-", " ").upper(), "Inter-ExtraBold", "#fff8e8")],
    )
    poster((0, -0.345, 0.5), 1.2, 0.17, image_mat(art))


@item("heated-display-case", 2, 1)
def heated_display_case() -> None:
    """A warm display case of fried food."""

    def goods() -> None:
        """Pile the fried pieces on both shelves."""
        fry = mat("#c5792a", rough=0.5, coat=0.2, vary=0.4, vary_scale=14, bump=0.6, bump_scale=40, second="#7d3f12")

        def place(rng: random.Random, i: int) -> None:
            """Drop one fried piece onto its place on the upper or lower shelf."""
            shelf = i % 2
            ball(
                (-0.76 + (i // 2) * 0.118, rng.uniform(-0.14, 0.16), (0.69 if shelf else 0.94) + 0.02),
                (0.05, 0.036, 0.03),
                fry,
                2,
                0.1,
                i,
            )

        scatter(52, lambda rng, i: place(rng, i % 28), 4)
        for x in (-0.5, 0.1, 0.6):
            slab(x - 0.2, x + 0.2, -0.18, 0.2, 0.912, 0.922, steel(0.2))

    display_case("#b23a1c", "#ffc16b", goods, "hot-food")


@item("chilled-display-case", 2, 1)
def chilled_display_case() -> None:
    """A lit chiller of canned drinks, bottles and cut fruit."""

    def goods() -> None:
        """Line up the cans, bottles and tubs."""
        colours = ("#c8262b", "#2f7d3a", "#e6a11d", "#2e62ad", "#efe9da", "#7a3b1d")
        for i in range(12):
            colour = colours[(i // 2) % 6]
            for y in (-0.1, 0.05, 0.2):
                cylinder(
                    (-0.77 + i * 0.07, y, 0.672), 0.029, 0.11, mat(colour, rough=0.25, metal=0.4, coat=0.5), sides=20
                )
        for i in range(6):
            bottle(0.2 + i * 0.115, 0.06, 0.672, colours[(i + 2) % 6], 0.2, 0.034, "#ffffff")
        for i in range(8):
            tub(
                -0.74 + i * 0.21,
                0.04,
                0.912,
                0.07,
                0.06,
                mat("#f7f7f2", rough=0.3),
                mat(("#6fae5a", "#e7dcc3", "#74415f", "#d95a4e")[i % 4], rough=0.3, coat=0.5),
            )

    display_case("#1f5f86", "#d8f1ff", goods, "cold-drinks")


@item("mobile-prep-cart", 2, 1)
def mobile_prep_cart() -> None:
    """A wheeled steel cart with a chopping board, a knife, herbs and crates."""
    metal = steel()
    for z in (0.22, 0.86):
        slab(-0.82, 0.82, -0.28, 0.28, z, z + 0.03, metal)
    for x in (-0.78, 0.78):
        for y in (-0.24, 0.24):
            cylinder((x, y, 0.08), 0.018, 0.8, metal)
            box((x, y, 0.045), (0.03, 0.09, 0.09), mat("#222427", rough=0.7), 0.014)
    tube([(0.82, -0.22, 0.88), (0.94, -0.2, 0.95), (0.94, 0.2, 0.95), (0.82, 0.22, 0.88)], 0.014, chrome())
    model("wooden_bowl_01", (-0.55, 0.05, 0.89), width=0.26)
    slab(-0.25, 0.25, -0.18, 0.16, 0.89, 0.915, wood("#c79a62", "#a4743d"))
    leaf = mat("#4f9b3a", rough=0.5, vary=0.3)
    scatter(
        26,
        lambda rng, i: ball((rng.uniform(-0.2, 0.05), rng.uniform(-0.12, 0.1), 0.925), (0.02, 0.012, 0.007), leaf, 1),
        5,
    )
    box((0.14, -0.02, 0.922), (0.2, 0.03, 0.006), steel(0.15), 0.002)
    box((0.27, -0.02, 0.924), (0.1, 0.022, 0.018), mat("#1f1f20", rough=0.5), 0.006)
    model("plastic_crate_01", (-0.4, 0, 0.25), width=0.5)
    tub(0.5, 0.05, 0.89, 0.12, 0.13, metal, mat("#e9c14c", rough=0.4, vary=0.2))
    plate_stack(0.35, 0.0, 0.25, 12)


@item("self-order-kiosk", 1, 1)
def self_order_kiosk() -> None:
    """A self-order touch screen with a card reader below it."""
    box((0, 0.02, 0.03), (0.5, 0.4, 0.06), mat("#26292c", rough=0.4), 0.02)
    box((0, 0.06, 0.55), (0.34, 0.14, 1.0), mat("#eef0ee", rough=0.3, coat=0.3), 0.03)
    dishes = ("poached-chicken-rice", "nyonya-laksa", "chicken-satay-set", "chendol")
    parts: list[signage.Part] = [
        ("rect", (0, 0, 1, 0.14), "#d4581c"),
        ("text", (0.1, 0.03, 0.9, 0.11), "ORDER HERE", "Inter-Black", "#fff6df"),
    ]
    for i, dish in enumerate(dishes):
        x, y = 0.06 + (i % 2) * 0.46, 0.18 + (i // 2) * 0.32
        parts += [
            ("rect", (x, y, x + 0.42, y + 0.28), "#ffffff", 0.03),
            ("oval", (x + 0.09, y + 0.03, x + 0.33, y + 0.17), ("#c9812e", "#d75c22", "#8a4a1e", "#4f9c57")[i]),
            ("image", (x + 0.04, y + 0.01, x + 0.38, y + 0.2), food.photo_of(dish)),
            ("rect", (x + 0.08, y + 0.22, x + 0.34, y + 0.25), "#3c4448"),
        ]
    parts += [
        ("rect", (0.1, 0.85, 0.9, 0.95), "#1b6b3b", 0.03),
        ("text", (0.2, 0.87, 0.8, 0.93), "PAY", "Inter-Bold", "#ffffff"),
    ]
    art = signage.panel("kiosk", 360, 640, "#f3efe6", parts)

    def head() -> None:
        """Model the screen, which leans back as one piece."""
        box((0, 0, 0), (0.46, 0.05, 0.78), mat("#202326", rough=0.3, coat=0.4), 0.02)
        poster((0, -0.027, 0), 0.41, 0.72, image_mat(art, rough=0.1, emit=0.9))

    group(head, (0, -0.02, 1.22), tilt=(-0.18, 0))
    box((0.12, -0.05, 0.75), (0.09, 0.07, 0.14), mat("#2b2f33", rough=0.4), 0.012)


# --------------------------------------------------------------------------- trays and waste


def label_board(
    name: str,
    text: str,
    width: float,
    z: float,
    y: float,
    back: str = "#1b6b3b",
    height: float = 0.2,
    fill: str = "#ffffff",
    emit: float = 0.25,
    icon: bool = False,
) -> None:
    """A long printed board facing south."""
    parts = []
    w, h = int(width * 420), int(height * 420)
    if icon:
        parts += signage.tray_icon(0.1, 0.5, 0.045, fill, w / h)
    parts.append(("text", (0.2 if icon else 0.05, 0.2, 0.96, 0.8), text, "Inter-Black", fill))
    art = signage.panel(name, w, h, back, parts)
    box((0, y + 0.014, z), (width + 0.03, 0.03, height + 0.03), iron(), 0.006)
    poster((0, y - 0.003, z), width, height, image_mat(art, emit=emit))


def tray_rack(x: float, width: float, mess: int = 1) -> None:
    """One bay of a tray-return rack: runners with used trays, cups and bowls."""
    metal = steel()
    for sx in (-1, 1):
        slab(x + sx * width / 2 - 0.018, x + sx * width / 2 + 0.018, -0.3, 0.32, 0.05, 1.3, metal, 0.006)
    slab(x - width / 2, x + width / 2, 0.29, 0.32, 0.05, 1.3, mat("#8f979a", rough=0.4, metal=0.9))
    for k, z in enumerate((0.16, 0.4, 0.64, 0.88)):
        slab(x - width / 2, x + width / 2, -0.28, 0.3, z, z + 0.018, metal, 0.003)
        if (k + mess) % 4 == 3:
            continue
        for s in (-1, 1) if width > 0.9 else (0,):
            tx = x + s * width * 0.24
            prism(rounded(0.42, 0.42, 0.05, cx=tx, cy=-0.04), z + 0.02, z + 0.035, mat("#4a2a1c", rough=0.4), 0.005)
            if (k + s + mess) % 2:
                bowl_stack(
                    tx - 0.08, -0.07, z + 0.035, 1 + k % 3, 0.085, ("#e8641f", "#f2f1ec", "#e8bb2c")[(k + s) % 3]
                )
                plate_stack(tx + 0.1, -0.02, z + 0.035, 2)
            else:
                plate_stack(tx - 0.05, -0.05, z + 0.035, 3, 0.12, "#f2f1ec")
                cylinder((tx + 0.14, 0.02, z + 0.035), 0.035, 0.1, glass("#e9d3b0"), top=0.045, sides=20)


@item("single-bay-tray-return", 2, 1)
def single_bay_tray_return() -> None:
    """One bay of tray runners under a sign, with crockery stacked on top."""
    tray_rack(0, 1.7)
    slab(-0.88, 0.88, -0.32, 0.34, 1.12, 1.16, steel())
    label_board("tray-single", "TRAY RETURN", 1.7, 1.3, -0.3, icon=True)
    slab(-0.88, 0.88, -0.3, 0.33, 0, 0.06, mat("#2b2e30", rough=0.7))
    bowl_stack(0.5, 0.05, 1.16, 5, 0.085, "#e8641f")
    plate_stack(-0.45, 0.05, 1.16, 7)


@item("dual-bay-tray-return", 3, 1)
def dual_bay_tray_return() -> None:
    """Two bays of tray runners under one long sign."""
    for x, m in ((-0.72, 1), (0.72, 2)):
        tray_rack(x, 1.36, m)
    slab(-1.42, 1.42, -0.32, 0.34, 1.12, 1.16, steel())
    slab(-1.42, 1.42, -0.3, 0.33, 0, 0.06, mat("#2b2e30", rough=0.7))
    label_board("tray-dual", "TRAY RETURN STATION", 2.7, 1.31, -0.3, height=0.22, icon=True)
    for x, n, c in ((-1.1, 6, "#e8641f"), (-0.4, 4, "#e8bb2c"), (0.5, 7, "#f2f1ec"), (1.1, 5, "#e8641f")):
        bowl_stack(x, 0.05, 1.16, n, 0.085, c)


@item("dish-drop-counter", 3, 1)
def dish_drop_counter() -> None:
    """A steel counter with colour-coded wells for bowls, plates and cutlery."""
    cabinet(2.8, 0.7, 0.84, steel(), steel(0.2), 4)
    for i, (label, colour) in enumerate((("BOWLS", "#2f64a5"), ("PLATES", "#c23a22"), ("CUTLERY", "#1b6b3b"))):
        x = -0.92 + i * 0.92
        tone = plastic(colour)
        for sx in (-1, 1):
            slab(x + sx * 0.36 - 0.012, x + sx * 0.36 + 0.012, -0.2, 0.24, 0.875, 1.02, tone, 0.005)
        slab(x - 0.36, x + 0.36, -0.22, -0.19, 0.875, 1.02, tone, 0.005)
        slab(x - 0.36, x + 0.36, 0.22, 0.25, 0.875, 1.02, tone, 0.005)
        art = signage.panel(
            f"drop-{i}", 380, 90, colour, [("text", (0.1, 0.15, 0.9, 0.85), label, "Inter-Black", "#ffffff")]
        )
        poster((x, -0.362, 0.62), 0.6, 0.15, image_mat(art))
        if i == 0:
            for k in range(6):
                bowl_stack(
                    x - 0.24 + (k % 3) * 0.22,
                    -0.08 + (k // 3) * 0.2,
                    0.88,
                    2 + k % 3,
                    0.085,
                    ("#f2f1ec", "#e8641f")[k % 2],
                )
        elif i == 1:
            for k in range(4):
                plate_stack(x - 0.2 + (k % 2) * 0.32, -0.08 + (k // 2) * 0.2, 0.88, 4 + k * 2, 0.11)
        else:

            def cutlery(rng: random.Random, _: int, x: float = x) -> bpy.types.Object:
                """Drop one piece of steel cutlery into the tray."""
                return group(
                    lambda: box((0, 0, 0), (0.17, 0.014, 0.006), chrome(), 0.002),
                    (x + rng.uniform(-0.24, 0.24), rng.uniform(-0.12, 0.16), 0.9 + rng.uniform(0, 0.06)),
                    rng.uniform(0, 3.1),
                )

            scatter(46, cutlery, 8)


@item("recycling-sorter", 3, 1)
def recycling_sorter() -> None:
    """Four coloured bins in a row, each with the opening its waste needs."""
    for i, (label, colour) in enumerate(
        (("CANS", "#c9952a"), ("BOTTLES", "#2f64a5"), ("PAPER", "#1b6b3b"), ("WASTE", "#3b4044"))
    ):
        x = -1.05 + i * 0.7
        box((x, 0.02, 0.48), (0.64, 0.6, 0.92), plastic(colour, 0.4), 0.04)
        box((x, 0.02, 0.98), (0.66, 0.62, 0.1), mat("#24272a", rough=0.4), 0.04)
        if i == 2:
            slab(x - 0.2, x + 0.2, -0.02, 0.03, 1.02, 1.034, mat("#060606", rough=0.9), 0)
        else:
            cylinder((x, 0, 1.022), 0.13, 0.012, chrome())
            cylinder((x, 0, 1.026), 0.105, 0.0105, mat("#050505", rough=0.95))
        art = signage.panel(
            f"recycle-{i}",
            256,
            200,
            "#f7f5ee",
            [
                ("text", (0.08, 0.62, 0.92, 0.92), label, "Inter-Black", colour),
                ("ring", (0.32, 0.08, 0.68, 0.54), colour, 14),
                ("poly", [(0.62, 0.2), (0.76, 0.22), (0.66, 0.36)], colour),
            ],
        )
        poster((x, -0.283, 0.6), 0.44, 0.34, image_mat(art))


def pedal_bin(colour: str, label: str, name: str) -> None:
    """A round-shouldered pedal bin."""
    prism(rounded(0.52, 0.48, 0.09), 0.03, 0.78, plastic(colour, 0.4), 0.02)
    prism(rounded(0.55, 0.51, 0.1), 0.78, 0.87, mat("#22262a", rough=0.4), 0.035)
    box((0, -0.28, 0.05), (0.16, 0.1, 0.025), iron())
    slab(-0.1, 0.1, 0.24, 0.28, 0.76, 0.84, iron())
    art = signage.panel(
        name,
        256,
        256,
        "#f7f5ee",
        [
            ("text", (0.08, 0.5, 0.92, 0.9), label, "Inter-Black", colour),
            ("rect", (0.36, 0.17, 0.64, 0.46), colour, 0.03),
            ("rect", (0.3, 0.1, 0.7, 0.15), colour, 0.02),
        ],
        radius=14,
    )
    poster((0, -0.243, 0.5), 0.32, 0.32, image_mat(art))


@item("covered-food-waste-bin", 1, 1)
def covered_food_waste_bin() -> None:
    """The green pedal bin for food waste."""
    pedal_bin("#2b7a3c", "FOOD\nWASTE", "bin-food")


@item("general-waste-bin", 1, 1)
def general_waste_bin() -> None:
    """The grey pedal bin for general waste."""
    pedal_bin("#4a5157", "GENERAL\nWASTE", "bin-general")


@item("cleaning-trolley-bay", 2, 1)
def cleaning_trolley_bay() -> None:
    """A cleaner's trolley with bottles and cloths, beside a mop bucket and a wet-floor sign."""
    yellow = plastic("#efc02a")
    slab(-0.95, 0.95, 0.4, 0.46, 0, 1.15, mat("#dfe3df", rough=0.5), 0.01)
    box((-0.42, 0.02, 0.16), (0.86, 0.46, 0.1), mat("#6c7276", rough=0.5), 0.03)
    for x in (-0.8, -0.06):
        for y in (-0.17, 0.2):
            cylinder((x, y, 0.1), 0.014, 0.85, chrome())
            ball((x, y, 0.05), 0.045, mat("#222222", rough=0.7))
    box((-0.42, 0.02, 0.6), (0.78, 0.42, 0.03), mat("#6c7276", rough=0.5))
    box((-0.12, 0.02, 0.52), (0.1, 0.44, 0.7), yellow, 0.03)
    model("all_purpose_cleaner", (-0.68, 0.02, 0.62), height=0.26)
    model("bleach_bottle", (-0.5, 0.05, 0.62), height=0.26)
    box((-0.6, 0, 0.27), (0.3, 0.3, 0.13), mat("#3f7fb8", rough=0.9, bump=0.4), 0.04)
    lathe_obj = lathe([(0, 0), (0.17, 0), (0.21, 0.32), (0.195, 0.32), (0.16, 0.03), (0, 0.03)], yellow)
    lathe_obj.location = (0.42, -0.06, 0.02)
    cylinder((0.42, -0.06, 0.2), 0.175, 0.01, mat("#6f8f95", rough=0.05, coat=1))
    tube([(0.48, -0.02, 0.1), (0.62, 0.34, 1.3)], 0.013, wood("#c79a62", "#a4743d", axis="z"), is_smooth=False)
    scatter(
        26,
        lambda rng, _: tube(
            [(0.47, -0.03, 0.32), (0.45 + rng.uniform(-0.08, 0.08), -0.05 + rng.uniform(-0.08, 0.08), 0.21)],
            0.009,
            mat("#e9e6da", rough=0.95),
        ),
        3,
    )
    model("WetFloorSign_01", (0.78, -0.05, 0), height=0.6)


@item("clean-tray-stack-rack", 1, 1)
def clean_tray_stack_rack() -> None:
    """A three-shelf rack of clean trays."""
    for x in (-0.33, 0.33):
        for y in (-0.22, 0.24):
            cylinder((x, y, 0), 0.016, 1.12, chrome())
    for z in (0.12, 0.5, 0.86):
        slab(-0.34, 0.34, -0.23, 0.25, z, z + 0.015, steel())
    tray_stack(0, 0, 0.14, 16, "#4a2a1c", 0.54, 0.38)
    tray_stack(0, 0, 0.52, 13, "#4a2a1c", 0.54, 0.38)
    tray_stack(0, 0, 0.88, 9, "#a63a20", 0.54, 0.38)


@item("tray-return-conveyor", 4, 1)
def tray_return_conveyor() -> None:
    """A belt that carries used trays into a washing hatch."""
    metal = steel()
    slab(-1.92, 1.92, -0.32, 0.36, 0.08, 0.76, metal, 0.01)
    for i in range(6):
        box((-1.6 + i * 0.64, -0.325, 0.42), (0.6, 0.012, 0.6), steel(0.34, "#b8bdc0"), 0.006)
    slab(-1.92, 1.92, -0.3, 0.3, 0, 0.09, mat("#2b2e30", rough=0.7))
    slab(-1.9, 1.9, -0.22, 0.26, 0.76, 0.775, mat("#1d1f21", rough=0.6), 0.002)
    for i in range(48):
        slab(-1.88 + i * 0.079, -1.872 + i * 0.079, -0.22, 0.26, 0.775, 0.782, mat("#3a3d40", rough=0.6), 0)
    for y in (-0.27, 0.31):
        slab(-1.92, 1.92, y - 0.04, y + 0.04, 0.76, 0.84, metal)
    for k, x in enumerate((-1.45, -0.75, 0.2, 0.95)):
        prism(rounded(0.46, 0.36, 0.05, cx=x, cy=0.02), 0.785, 0.8, mat("#4a2a1c", rough=0.4), 0.005)
        bowl_stack(x - 0.09, 0.03, 0.8, 1 + k % 3, 0.085, ("#e8641f", "#f2f1ec", "#e8bb2c")[k % 3])
        plate_stack(x + 0.1, 0.0, 0.8, 2 + k % 2)
    slab(1.35, 1.94, -0.34, 0.38, 0.76, 1.3, metal, 0.02)
    slab(1.34, 1.352, -0.2, 0.24, 0.78, 1.08, mat("#101214", rough=0.9), 0)
    for k in range(7):
        slab(1.33, 1.338, -0.2 + k * 0.063, -0.147 + k * 0.063, 0.82, 1.08, mat("#c23a22", rough=0.6), 0)
    for x in (-1.75, 1.2):
        cylinder((x, 0.36, 0.8), 0.02, 0.58, metal)
    label_board("tray-belt", "PLACE TRAYS ON BELT", 2.6, 1.32, 0.34, height=0.2, icon=True)


# --------------------------------------------------------------------------- lights


def lamp_glow(colour: str = "#ffd9a0", strength: float = 9.0) -> bpy.types.Material:
    """A lit diffuser."""
    return mat(colour, emit=strength)


def cable(x: float, y: float, z0: float, z1: float | None = None) -> None:
    """A drop wire; without an upper end it runs up towards the cut-away roof and fades out."""
    if z1:
        tube([(x, y, z0), (x, y, z1)], 0.006, mat("#2a2c2e", rough=0.6), is_smooth=False)
    else:
        fading_rod(x, y, z0, 0.007, "#2a2c2e")


def fading_rod(x: float, y: float, z0: float, radius: float, colour: str, length: float = 1.5) -> None:
    """A thin rod whose upper two thirds fade away, so a fitting reads as hung from above."""
    parts = 12
    for i in range(parts):
        share = i / parts
        clear = min(1.0, (1 - share) * 1.45)
        tube(
            [(x, y, z0 + share * length), (x, y, z0 + (share + 1 / parts) * length)],
            radius,
            mat(colour, rough=0.6, alpha=round(clear, 2)),
            is_smooth=False,
        )


@item("ceiling-tube-light", 2, 1, spins=2, band="over", light=(0, 0, 1.6))
def ceiling_tube_light() -> None:
    """A twin-tube batten hung on two wires."""
    slab(-0.85, 0.85, -0.09, 0.09, HANG + 0.03, HANG + 0.09, mat("#e9ebe8", rough=0.35), 0.02)
    for y in (-0.045, 0.045):
        tube([(-0.8, y, HANG + 0.012), (0.8, y, HANG + 0.012)], 0.018, lamp_glow("#f4fbff", 12), is_smooth=False)
    for x in (-0.6, 0.6):
        cable(x, 0, HANG + 0.09)


@item("pendant-dining-light", 1, 1, spins=1, band="over", light=(0, 0, 1.5))
def pendant_dining_light() -> None:
    """A red enamel pendant with a warm bulb."""
    lathe(
        [
            (0.03, HANG + 0.24),
            (0.05, HANG + 0.22),
            (0.08, HANG + 0.17),
            (0.24, HANG + 0.02),
            (0.25, HANG),
            (0.235, HANG),
            (0.07, HANG + 0.15),
            (0.03, HANG + 0.19),
        ],
        mat("#c1481c", rough=0.3, coat=0.4),
    )
    ball((0, 0, HANG + 0.06), 0.065, lamp_glow("#ffd9a0", 16))
    cable(0, 0, HANG + 0.22)


@item("woven-lantern-cluster", 2, 2, spins=1, band="over", light=(0, 0, 2.2))
def woven_lantern_cluster() -> None:
    """Three cane lanterns at different heights."""
    cane = mat("#c99a58", rough=0.7, vary=0.3, bump=0.5)
    for x, y, z, r in ((-0.4, 0.12, 0.1, 0.27), (0.38, 0.24, 0.24, 0.22), (0.08, -0.36, 0.0, 0.3)):
        centre = HANG + z
        ball((x, y, centre), (r * 0.4, r * 0.4, r * 0.4), lamp_glow("#ffce86", 14))
        for i in range(14):
            a = i * math.pi / 14
            pts = [
                (x + r * math.cos(t) * math.cos(a), y + r * math.cos(t) * math.sin(a), centre + r * 0.82 * math.sin(t))
                for t in [k * 2 * math.pi / 20 for k in range(20)]
            ]
            tube(pts, 0.006, cane, is_closed=True)
        for k in range(-3, 4):
            t = k * 0.38
            tube(
                [
                    (
                        x + r * 1.01 * math.cos(t) * math.cos(b),
                        y + r * 1.01 * math.cos(t) * math.sin(b),
                        centre + r * 0.82 * math.sin(t),
                    )
                    for b in [j * math.pi / 10 for j in range(20)]
                ],
                0.007,
                cane,
                is_closed=True,
            )
        cable(x, y, centre + r * 0.8)


@item("counter-task-light", 2, 1, spins=2, band="over", light=(0, 0, 1.2))
def counter_task_light() -> None:
    """A slim strip lamp for a serving counter."""
    slab(-0.82, 0.82, -0.05, 0.05, 1.5, 1.55, mat("#2b2e31", rough=0.35, metal=0.5), 0.015)
    slab(-0.78, 0.78, -0.03, 0.03, 1.492, 1.502, lamp_glow("#fff0d2", 12), 0.002)
    for x in (-0.76, 0.76):
        cable(x, 0, 1.55, 1.85)


@item("low-path-light", 1, 1, spins=1, light=(0, 0, 0.9))
def low_path_light() -> None:
    """A bollard light at knee height."""
    cylinder((0, 0, 0), 0.1, 0.02, iron())
    cylinder((0, 0, 0), 0.065, 0.5, mat("#3a4044", rough=0.35, metal=0.6))
    cylinder((0, 0, 0.5), 0.06, 0.09, lamp_glow("#ffdca6", 9))
    cylinder((0, 0, 0.59), 0.085, 0.03, mat("#3a4044", rough=0.35, metal=0.6))


@item("skylight-diffuser", 3, 3, spins=1, band="over", light=(0, 0, 3.0))
def skylight_diffuser() -> None:
    """A three-by-three grid of translucent roof panels."""
    frame = mat("#d9dcd8", rough=0.4)
    z = HANG + 0.1
    for i in range(4):
        v = -1.35 + i * 0.9
        slab(v - 0.025, v + 0.025, -1.37, 1.37, z, z + 0.06, frame)
        slab(-1.37, 1.37, v - 0.025, v + 0.025, z, z + 0.06, frame)
    slab(-1.35, 1.35, -1.35, 1.35, z + 0.012, z + 0.02, mat("#eef8ff", rough=0.4, alpha=0.16, emit=0.4), 0)


@item("festive-string-lights", 4, 1, spins=2, band="over", light=(0, 0, 2.4))
def festive_string_lights() -> None:
    """Two swags of warm bulbs."""
    pts = []
    for i in range(41):
        u = i / 40
        sag = math.sin((u * 2 % 1) * math.pi) * 0.24
        pts.append((-1.95 + u * 3.9, 0, HANG + 0.42 - sag))
    tube(pts, 0.007, mat("#1f2224", rough=0.6))
    colours = ("#ffcf83", "#ffb766", "#ffe0a8")
    for i in range(2, 40, 3):
        x, y, z = pts[i]
        cylinder((x, y, z - 0.05), 0.014, 0.045, mat("#1f2224", rough=0.6), sides=12)
        ball((x, y, z - 0.085), (0.034, 0.034, 0.045), lamp_glow(colours[i % 3], 14), 2)


@item("heritage-lamp-post", 1, 1, spins=1, light=(0, 0, 2.2))
def heritage_lamp_post() -> None:
    """A green cast-iron lamp post with a six-sided lantern."""
    metal = mat("#16342b", rough=0.4, metal=0.3, coat=0.2)
    lathe(
        [
            (0, 0),
            (0.17, 0),
            (0.17, 0.05),
            (0.11, 0.1),
            (0.1, 0.26),
            (0.06, 0.32),
            (0.045, 0.42),
            (0.04, 1.5),
            (0.065, 1.54),
            (0.035, 1.6),
            (0.06, 1.68),
            (0, 1.68),
        ],
        metal,
    )
    lathe(
        [(0.055, 1.68), (0.13, 2.0), (0.12, 2.0), (0.05, 1.68)], mat("#ffe3b4", emit=3.2, rough=0.2), sides=6, angle=10
    )
    for i in range(6):
        a = i * math.pi / 3
        tube(
            [(0.058 * math.cos(a), 0.058 * math.sin(a), 1.68), (0.133 * math.cos(a), 0.133 * math.sin(a), 2.0)],
            0.008,
            metal,
            is_smooth=False,
        )
    lathe([(0.15, 2.0), (0.15, 2.02), (0.05, 2.11), (0.02, 2.17), (0, 2.2)], metal, sides=6, angle=10)
    tube([(-0.18, 0, 1.5), (0.18, 0, 1.5)], 0.012, metal)


# --------------------------------------------------------------------------- fans


def blades(count: int, length: float, width: float, colour: str, z: float = 0.0, pitch: float = 0.22) -> None:
    """Flat fan blades around the origin."""
    tone = mat(colour, rough=0.4, coat=0.1)
    for i in range(count):
        a = i * 2 * math.pi / count

        def blade() -> None:
            """Model one pitched blade pointing east."""
            obj = prism(
                [
                    (0.1, -width * 0.3),
                    (length * 0.35, -width * 0.5),
                    (length * 0.96, -width * 0.42),
                    (length, -width * 0.2),
                    (length, width * 0.2),
                    (length * 0.96, width * 0.42),
                    (length * 0.35, width * 0.5),
                    (0.1, width * 0.3),
                ],
                -0.008,
                0.008,
                tone,
                0.004,
            )
            obj.rotation_euler.x = pitch

        group(blade, (0, 0, z), a)


def ceiling_fan_blades() -> None:
    """The turning part of the three-blade fan."""
    blades(3, 1.05, 0.17, "#ece8dc")


@item("ceiling-fan", 3, 3, spins=1, band="over", spinner=ceiling_fan_blades, spinner_at=(0, 0, HANG))
def ceiling_fan() -> None:
    """The fixed part of a three-blade fan; the game spins the blades itself."""
    white = mat("#e7e4da", rough=0.35, coat=0.2)
    lathe(
        [
            (0, HANG - 0.05),
            (0.09, HANG - 0.03),
            (0.12, HANG + 0.03),
            (0.1, HANG + 0.1),
            (0.03, HANG + 0.14),
            (0, HANG + 0.14),
        ],
        white,
    )
    fading_rod(0, 0, HANG + 0.12, 0.016, "#d9d6cc")


@item(
    "giant-ceiling-fan",
    4,
    4,
    spins=1,
    band="over",
    spinner=lambda: blades(6, 1.85, 0.2, "#c9ced0", pitch=0.16),
    spinner_at=(0, 0, HANG),
)
def giant_ceiling_fan() -> None:
    """The fixed part of a large six-blade fan; the game spins the blades itself."""
    metal = mat("#8f979b", rough=0.3, metal=0.8)
    lathe(
        [
            (0, HANG - 0.06),
            (0.16, HANG - 0.05),
            (0.2, HANG),
            (0.2, HANG + 0.05),
            (0.09, HANG + 0.1),
            (0.07, HANG + 0.24),
            (0, HANG + 0.24),
        ],
        metal,
    )
    fading_rod(0, 0, HANG + 0.2, 0.03, "#8d9294")
    lathe([(0, HANG - 0.075), (0.09, HANG - 0.07), (0.1, HANG - 0.05), (0, HANG - 0.05)], mat(ORANGE, rough=0.4))


# How far into its loop the item being built is; set by ``build_frame``.
FAN_PHASE = 0.0


def cage(radius: float, depth: float, tone: bpy.types.Material, count: int = 16) -> None:
    """A wire guard in the xz plane, facing south."""
    front, back = -depth / 2, depth / 2
    for r, y, thick in (
        (1.0, front, 0.011),
        (1.0, back, 0.009),
        (0.62, front - 0.022, 0.005),
        (0.22, front - 0.04, 0.006),
    ):
        tube(
            [(radius * r * math.cos(a), y, radius * r * math.sin(a)) for a in [i * math.pi / 18 for i in range(36)]],
            thick,
            tone,
            is_closed=True,
        )
    for i in range(count):
        a = i * 2 * math.pi / count
        c, s = math.cos(a), math.sin(a)
        tube(
            [
                (radius * 0.22 * c, front - 0.04, radius * 0.22 * s),
                (radius * 0.62 * c, front - 0.022, radius * 0.62 * s),
                (radius * c, front, radius * s),
                (radius * c, back, radius * s),
            ],
            0.0042,
            tone,
        )


def upright_fan(radius: float, tone: bpy.types.Material, blade: bpy.types.Material, count: int = 3) -> None:
    """A caged fan head facing south around the origin, its blades blurred by their speed."""
    cage(radius, 0.12, tone)
    colour = tuple(blade.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value[:3])
    # At speed the blades smear into a see-through disc with a few brighter sweeps.
    for reach, share, alpha, y in ((0.93, 1.0, 0.42, 0.012), (0.9, 0.3, 0.3, 0.0), (0.9, 0.12, 0.3, -0.008)):
        haze = mat("#ffffff", rough=0.5, alpha=alpha)
        haze.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*colour, 1)
        for i in range(1 if share == 1.0 else count):
            start = FAN_PHASE + i * 2 * math.pi / count
            span = 2 * math.pi * share
            rim = [
                (radius * reach * math.cos(start + span * k / 40), radius * reach * math.sin(start + span * k / 40))
                for k in range(41 if share < 1 else 40)
            ]
            outline = rim if share == 1.0 else [(0.0, 0.0), *rim]
            petal = group(partial(prism, outline, -0.001, 0.001, haze, 0), (0, y, 0))
            petal.rotation_euler.x = math.pi / 2
    hub = group(lambda: cylinder((0, 0, -0.05), 0.055, 0.1, blade))
    hub.rotation_euler.x = math.pi / 2
    motor = group(lambda: cylinder((0, 0, 0), 0.075, 0.16, tone))
    motor.rotation_euler.x = -math.pi / 2


@item("wall-circulation-fan", 1, 1, band="north", frames=4)
def wall_circulation_fan() -> None:
    """A caged fan looking down from a post at the north edge."""
    metal = mat("#31363a", rough=0.4, metal=0.4)
    cylinder((0, 0.36, 0), 0.03, 1.75, metal)
    cylinder((0, 0.36, 0), 0.13, 0.02, metal)
    tube([(0, 0.36, 1.6), (0, 0.24, 1.66), (0, 0.1, 1.68)], 0.022, metal)
    group(
        lambda: upright_fan(0.29, mat("#d9dcda", rough=0.3, metal=0.5), mat(ORANGE, rough=0.4)),
        (0, 0.06, 1.68),
        tilt=(0.18, 0),
    )


@item("column-fan", 1, 1, frames=4)
def column_fan() -> None:
    """A pedestal fan with blue blades."""
    dark = mat("#2c3135", rough=0.4)
    lathe([(0, 0), (0.2, 0), (0.2, 0.03), (0.06, 0.06), (0, 0.06)], dark)
    cylinder((0, 0, 0.04), 0.022, 1.0, chrome())
    group(
        lambda: upright_fan(0.27, mat("#cfd3d2", rough=0.3, metal=0.5), mat("#2d6f8f", rough=0.3, alpha=0.85)),
        (0, -0.04, 1.2),
    )


@item("high-volume-air-fan", 2, 2, frames=4)
def high_volume_air_fan() -> None:
    """A large yellow drum fan on a floor frame."""
    yellow = mat("#e3a81f", rough=0.4, coat=0.1)
    for x in (-0.55, 0.55):
        tube([(x, -0.36, 0.03), (x, 0.36, 0.03)], 0.028, iron())
        tube([(x, 0, 0.03), (x, 0, 0.78)], 0.026, iron(), is_smooth=False)
    tube([(-0.55, 0.3, 0.03), (0.55, 0.3, 0.03)], 0.024, iron())
    drum = group(
        lambda: lathe(
            [(0.6, -0.2), (0.62, -0.22), (0.63, 0), (0.62, 0.22), (0.6, 0.2), (0.585, 0), (0.6, -0.2)], yellow, sides=64
        ),
        (0, 0, 0.78),
    )
    drum.rotation_euler.x = math.pi / 2
    group(
        lambda: upright_fan(0.56, mat("#33383c", rough=0.4, metal=0.5), mat("#9aa1a5", rough=0.3, metal=0.8), 4),
        (0, -0.1, 0.78),
    )


@item("quiet-corner-fan", 1, 1)
def quiet_corner_fan() -> None:
    """A white bladeless fan: a tall ring on a filter base."""
    white = mat("#f0f1ef", rough=0.2, coat=0.5)
    lathe([(0, 0), (0.13, 0), (0.13, 0.3), (0.1, 0.34), (0, 0.34)], white)
    lathe([(0.132, 0.06), (0.134, 0.06), (0.134, 0.2), (0.132, 0.2)], mat("#9ba4a8", rough=0.4, metal=0.8))
    pts = [(0.14 * math.cos(a), 0, 0.72 + 0.36 * math.sin(a)) for a in [i * math.pi / 16 for i in range(32)]]
    ring = tube(pts, 0.032, white, is_closed=True)
    ring.scale = (1, 1.9, 1)
    tube(
        [(p[0] * 0.84, -0.045, 0.72 + (p[2] - 0.72) * 0.93) for p in pts],
        0.006,
        mat("#7bc4d8", rough=0.2, emit=0.8),
        is_closed=True,
    )


@item("stall-exhaust-booster", 2, 1, spins=2, band="over")
def stall_exhaust_booster() -> None:
    """A length of zinc duct with a fan housing in the middle."""
    zinc = mat("#a9b0b2", rough=0.35, metal=0.9, vary=0.12, vary_scale=9)
    duct = group(
        lambda: lathe(
            [(0.0, -0.9), (0.2, -0.9), (0.2, -0.35), (0.27, -0.28), (0.27, 0.28), (0.2, 0.35), (0.2, 0.9), (0, 0.9)],
            zinc,
        ),
        (0, 0, HANG + 0.1),
    )
    duct.rotation_euler.y = math.pi / 2
    for x in (-0.86, -0.6, -0.3, 0.3, 0.6, 0.86):
        band = group(lambda: lathe([(0.205, -0.012), (0.215, 0), (0.205, 0.012)], steel()), (x, 0, HANG + 0.1))
        band.rotation_euler.y = math.pi / 2
    box((0, -0.26, HANG + 0.16), (0.2, 0.1, 0.14), mat("#d4581c", rough=0.4), 0.02)
    for x in (-0.7, 0.7):
        cable(x, 0, HANG + 0.3)


@item("misting-fan", 1, 1, frames=4)
def misting_fan() -> None:
    """A pedestal fan with a misting ring on a water tank."""
    dark = mat("#264b5e", rough=0.4)
    lathe([(0, 0), (0.21, 0), (0.21, 0.05), (0.19, 0.3), (0.12, 0.34), (0, 0.34)], dark)
    cylinder((0, 0, 0.3), 0.028, 0.72, chrome())
    group(
        lambda: upright_fan(0.29, mat("#dfe5e6", rough=0.3, metal=0.5), mat("#cfe6ee", rough=0.3, alpha=0.85)),
        (0, -0.04, 1.2),
    )
    tube(
        [(0.2 * math.cos(a), -0.14, 1.2 + 0.2 * math.sin(a)) for a in [i * math.pi / 10 for i in range(20)]],
        0.008,
        chrome(),
        is_closed=True,
    )


# --------------------------------------------------------------------------- plants

for _name, _w, _d, _build, _facts in plants.PLACEABLES:
    ITEMS[_name] = Item(_name, _w, _d, _build, **_facts)


# --------------------------------------------------------------------------- signs


def hanging_box(
    name: str,
    width: float,
    height: float,
    depth: float,
    art_front: str,
    art_back: str | None = None,
    z: float = HANG + 0.1,
    emit: float = 1.1,
    rim: bpy.types.Material | None = None,
) -> None:
    """A lightbox hung from the roof, printed on its south and north faces."""
    box((0, 0, z + height / 2), (width, depth, height), rim or mat("#2a2d30", rough=0.4), 0.015)
    poster(
        (0, -depth / 2 - 0.003, z + height / 2),
        width - 0.05,
        height - 0.05,
        image_mat(art_front, rough=0.25, emit=emit),
    )
    poster(
        (0, depth / 2 + 0.003, z + height / 2),
        width - 0.05,
        height - 0.05,
        image_mat(art_back or art_front, rough=0.25, emit=emit),
        face="north",
    )
    for x in (-width * 0.38, width * 0.38):
        cable(x, 0, z + height)


@item("entrance-directory", 2, 1)
def entrance_directory() -> None:
    """A tilted map board of the centre on two posts."""
    parts: list[signage.Part] = [
        ("rect", (0, 0, 1, 0.17), GREEN),
        ("text", (0.05, 0.03, 0.95, 0.14), "FOOD CENTRE DIRECTORY", "Inter-Black", "#fff6df"),
    ]
    for row in range(3):
        for col in range(9):
            tone = ("#d4581c", "#f2b01a", "#1b6b3b", "#8f2f22")[(row * 2 + col) % 4]
            if row == 1:
                parts.append(("oval", (0.07 + col * 0.095, 0.45, 0.115 + col * 0.095, 0.53), "#b9b09c"))
            else:
                parts.append(
                    (
                        "rect",
                        (0.06 + col * 0.097, 0.24 + row * 0.23, 0.145 + col * 0.097, 0.36 + row * 0.23),
                        tone,
                        0.01,
                    )
                )
    parts += [
        ("rect", (0.06, 0.88, 0.3, 0.92), "#5d564a"),
        ("rect", (0.36, 0.88, 0.6, 0.92), "#5d564a"),
        ("rect", (0.66, 0.88, 0.9, 0.92), "#5d564a"),
        ("oval", (0.47, 0.58, 0.52, 0.66), "#d2241c"),
    ]
    art = signage.panel("directory", 900, 560, "#f4eeda", parts)
    for x in (-0.8, 0.8):
        cylinder((x, 0, 0), 0.03, 1.62, steel())
        cylinder((x, 0, 0), 0.1, 0.015, steel())
    group(
        lambda: (
            box((0, 0, 0), (1.66, 0.05, 1.05), mat("#23372b", rough=0.4), 0.015),
            poster((0, -0.028, 0), 1.58, 0.98, image_mat(art, rough=0.2)),
        ),
        (0, 0, 1.08),
        tilt=(-0.08, 0),
    )


@item("stall-row-marker", 2, 1, spins=2, band="over")
def stall_row_marker() -> None:
    """A hanging lightbox with the row's letter and stall numbers."""
    art = signage.panel(
        "row",
        720,
        240,
        GREEN,
        [
            ("rect", (0.04, 0.12, 0.3, 0.88), "#f2b01a", 0.05),
            ("text", (0.08, 0.18, 0.26, 0.82), "A", "Inter-Black", "#16382a"),
            ("text", (0.35, 0.18, 0.77, 0.48), "STALLS", "Inter-Bold", "#ffffff"),
            ("text", (0.35, 0.54, 0.77, 0.84), "01 - 24", "Inter-Bold", "#f7e3ad"),
            (
                "poly",
                [(0.8, 0.36), (0.88, 0.36), (0.88, 0.22), (0.97, 0.5), (0.88, 0.78), (0.88, 0.64), (0.8, 0.64)],
                "#ffffff",
            ),
        ],
    )
    hanging_box("row", 1.5, 0.5, 0.12, art)


@item("tray-return-arrow-sign", 1, 1, spins=2, band="over")
def tray_return_arrow_sign() -> None:
    """A hanging red lightbox that points to the tray return."""
    art = signage.panel(
        "tray-arrow",
        420,
        420,
        "#c23a22",
        [
            *signage.tray_icon(0.5, 0.26, 0.22, "#ffffff", 1),
            ("text", (0.08, 0.46, 0.92, 0.64), "TRAY RETURN", "Inter-Black", "#ffffff"),
            (
                "poly",
                [(0.4, 0.7), (0.6, 0.7), (0.6, 0.82), (0.72, 0.82), (0.5, 0.96), (0.28, 0.82), (0.4, 0.82)],
                "#ffe08a",
            ),
        ],
    )
    hanging_box("tray-arrow", 0.72, 0.72, 0.1, art)


@item("accessible-wayfinding-sign", 1, 1, spins=2, band="over")
def accessible_wayfinding_sign() -> None:
    """A hanging lightbox with the wheelchair symbol."""
    art = accessible_art()
    hanging_box("accessible", 0.66, 0.66, 0.1, art)


@item("queue-etiquette-sign", 1, 1, spins=2, band="over")
def queue_etiquette_sign() -> None:
    """A hanging yellow lightbox that asks people to queue."""
    people = []
    for i in range(3):
        x = 0.24 + i * 0.26
        people += [
            ("oval", (x - 0.055, 0.12, x + 0.055, 0.23), "#16382a"),
            ("rect", (x - 0.075, 0.25, x + 0.075, 0.52), "#16382a", 0.05),
        ]
    art = signage.panel(
        "queue",
        420,
        420,
        "#f2b01a",
        [
            *people,
            ("text", (0.08, 0.6, 0.92, 0.76), "PLEASE", "Inter-Bold", "#16382a"),
            ("text", (0.08, 0.76, 0.92, 0.94), "QUEUE HERE", "Inter-Black", "#16382a"),
        ],
    )
    hanging_box("queue", 0.72, 0.72, 0.1, art)


@item("menu-preview-board", 1, 1)
def menu_preview_board() -> None:
    """A folding pavement board of the day's dishes, printed on both faces."""
    parts: list[signage.Part] = [("text", (0.1, 0.03, 0.9, 0.13), "TODAY'S MENU", "Inter-Black", "#ffd257")]
    for i, (dish, price, tone) in enumerate(
        (
            ("roast-chicken-rice", "$4", "#c98a4a"),
            ("nyonya-laksa", "$6", "#d86a2c"),
            ("char-kway-teow", "$5", "#4a2c1a"),
        )
    ):
        y = 0.17 + i * 0.27
        parts += [
            ("oval", (0.1, y + 0.02, 0.52, y + 0.22), "#f4f1e8"),
            ("oval", (0.17, y + 0.05, 0.45, y + 0.19), tone),
            ("image", (0.06, y - 0.01, 0.56, y + 0.25), food.photo_of(dish)),
            ("text", (0.62, y + 0.05, 0.92, y + 0.19), price, "Inter-Black", "#ffffff"),
        ]
    art = signage.panel("menu-board", 400, 620, "#23201d", parts)
    for lean, side in ((-0.2, -1), (0.2, 1)):

        def leaf(side: int = side) -> None:
            """Model one leaf of the board."""
            box((0, 0, 0.52), (0.6, 0.025, 1.0), wood("#8a5328", "#5a3214", axis="z"), 0.008)
            poster(
                (0, side * 0.0145, 0.54), 0.52, 0.88, image_mat(art, rough=0.5), face="south" if side < 0 else "north"
            )

        group(leaf, (0, side * 0.2, 0), tilt=(lean, 0))


@item("centre-identity-sign", 4, 1, spins=2, band="over")
def centre_identity_sign() -> None:
    """The centre's name on a large hanging lightbox."""
    art = signage.panel(
        "identity",
        1400,
        330,
        "#fff4d8",
        [
            ("rect", (0, 0, 1, 0.12), ORANGE),
            ("rect", (0, 0.88, 1, 1), GREEN),
            ("text", (0.05, 0.2, 0.95, 0.6), "HAWKER BALANCE", "Inter-Black", "#8e2716"),
            ("text", (0.2, 0.64, 0.8, 0.82), "COMMUNITY FOOD CENTRE", "Inter-SemiBold", "#1b6b3b"),
        ],
    )
    hanging_box("identity", 3.6, 0.85, 0.16, art, rim=mat(ORANGE, rough=0.4))


@item("order-ready-board", 2, 1, spins=2, band="over")
def order_ready_board() -> None:
    """A hanging display of the order numbers being served."""
    cells = [
        ("rect", (0, 0, 1, 0.24), "#c23a22"),
        ("text", (0.05, 0.04, 0.95, 0.2), "NOW SERVING", "Inter-Black", "#ffffff"),
    ]
    for i, number in enumerate(("041", "043", "044", "046", "047", "050")):
        x, y = 0.04 + (i % 3) * 0.32, 0.3 + (i // 3) * 0.34
        cells.append(
            ("text", (x, y, x + 0.28, y + 0.28), number, "JetBrainsMono-ExtraBold", "#ffb03a" if i % 2 else "#7dff9b")
        )
    art = signage.panel("ready", 720, 330, "#0d1013", cells)
    hanging_box("ready", 1.5, 0.68, 0.1, art, emit=1.8)


# --------------------------------------------------------------------------- dividers


@item("low-timber-screen", 3, 1, spins=2)
def low_timber_screen() -> None:
    """A waist-high screen of upright timber slats."""
    for x in (-1.42, 0, 1.42):
        slab(x - 0.035, x + 0.035, -0.045, 0.045, 0, 0.98, wood("#7a4822", "#4c2a10", axis="z"), 0.006)
    for z in (0.08, 0.93):
        slab(-1.42, 1.42, -0.03, 0.03, z, z + 0.05, wood("#8a5328", "#55300f"), 0.006)
    for i in range(34):
        x = -1.35 + i * 0.0818
        if abs(x) > 0.04:
            slab(x - 0.016, x + 0.016, -0.014, 0.014, 0.12, 0.94, wood("#a2683a", "#6f4320", axis="z"), 0.003)


@item("tiled-half-wall", 3, 1, spins=2)
def tiled_half_wall() -> None:
    """A cream tiled wall with a green band and a terrazzo cap."""
    slab(-1.45, 1.45, -0.12, 0.12, 0, 0.95, tiles("#f1ece0", "#b7ad9a", 0.12, "#e7e0d0"), 0.004)
    slab(-1.452, 1.452, -0.124, 0.124, 0.6, 0.72, tiles("#2f7d4f", "#b7ad9a", 0.12, "#246a41"), 0.004)
    slab(-1.47, 1.47, -0.15, 0.15, 0.95, 1.0, terrazzo("#d8ccb6"), 0.015)
    slab(-1.455, 1.455, -0.128, 0.128, 0, 0.08, mat("#7a3b26", rough=0.35), 0.004)


@item("clear-wind-screen", 3, 1, spins=2)
def clear_wind_screen() -> None:
    """Three glass panels in a dark frame, dotted so that nobody walks into them."""
    for x in (-1.42, -0.47, 0.47, 1.42):
        slab(x - 0.025, x + 0.025, -0.03, 0.03, 0, 1.5, mat("#2d3236", rough=0.35, metal=0.6), 0.006)
    for x in (-0.945, 0, 0.945):
        slab(x - 0.43, x + 0.43, -0.006, 0.006, 0.14, 1.46, mat("#d5ebe8", rough=0.03, alpha=0.2, coat=1), 0.002)
        for k in range(8):
            slab(x - 0.38 + k * 0.1, x - 0.34 + k * 0.1, -0.008, -0.006, 0.94, 0.98, mat("#ffffff", rough=0.7), 0)
    slab(-1.42, 1.42, -0.03, 0.03, 1.46, 1.5, mat("#2d3236", rough=0.35, metal=0.6), 0.006)


@item("integrated-planter-divider", 3, 1, spins=2)
def integrated_planter_divider() -> None:
    """A terracotta-tiled planter wall with mixed foliage."""
    slab(-1.45, 1.45, -0.2, 0.2, 0, 0.55, tiles("#b8512b", "#d9c6ad", 0.24, "#a34423", height=0.09), 0.006)
    slab(-1.47, 1.47, -0.22, 0.22, 0.55, 0.6, mat("#d9cfbb", rough=0.6, bump=0.2), 0.012)
    slab(-1.4, 1.4, -0.16, 0.16, 0.58, 0.602, plants.soil(), 0)
    plants.mixed_row(-1.3, 1.3, 0.6, 9, 0.5, 11)


@item("retractable-queue-rail", 3, 1, spins=2)
def retractable_queue_rail() -> None:
    """Three chrome posts joined by red belts."""
    for x in (-1.35, 0, 1.35):
        lathe_obj = lathe(
            [
                (0, 0),
                (0.17, 0),
                (0.17, 0.02),
                (0.05, 0.05),
                (0.03, 0.08),
                (0.028, 0.86),
                (0.045, 0.87),
                (0.045, 0.97),
                (0.03, 0.99),
                (0, 0.99),
            ],
            chrome(),
        )
        lathe_obj.location = (x, 0, 0)
    for x in (-0.675, 0.675):
        slab(x - 0.64, x + 0.64, -0.003, 0.003, 0.885, 0.945, mat("#b52a1c", rough=0.7, bump=0.2, bump_scale=120), 0)


@item("acoustic-screen", 2, 1, spins=2)
def acoustic_screen() -> None:
    """A felt-covered panel with timber ribs."""
    slab(
        -0.93,
        0.93,
        -0.06,
        0.06,
        0.08,
        1.6,
        mat("#b9622f", rough=0.95, vary=0.12, vary_scale=60, bump=0.4, bump_scale=160),
        0.03,
    )
    for i in range(14):
        x = -0.85 + i * 0.131
        slab(x - 0.012, x + 0.012, -0.075, -0.055, 0.14, 1.54, wood("#8a5328", "#55300f", axis="z"), 0.004)
    for x in (-0.7, 0.7):
        box((x, 0, 0.03), (0.08, 0.46, 0.05), iron(), 0.012)


@item("breeze-block-screen", 3, 1, spins=2)
def breeze_block_screen() -> None:
    """A wall of pierced ventilation blocks, each a crossed square with a ring."""
    clay = mat("#e6dcc8", rough=0.85, vary=0.08, bump=0.3, bump_scale=70)
    size = 0.29
    for i in range(10):
        for j in range(5):
            cx, cz = -1.305 + i * size, 0.145 + j * size
            t = 0.022
            for dx in (-1, 1):
                slab(
                    cx + dx * size / 2 - t * (dx > 0),
                    cx + dx * size / 2 + t * (dx < 0),
                    -0.07,
                    0.07,
                    cz - size / 2,
                    cz + size / 2,
                    clay,
                    0.003,
                )
            for dz in (-1, 1):
                slab(
                    cx - size / 2,
                    cx + size / 2,
                    -0.07,
                    0.07,
                    cz + dz * size / 2 - t * (dz > 0),
                    cz + dz * size / 2 + t * (dz < 0),
                    clay,
                    0.003,
                )
            for a in (math.pi / 4, -math.pi / 4):
                bar = box((cx, 0, cz), (size * 1.2, 0.12, 0.024), clay, 0.003)
                bar.rotation_euler.y = a
            ring = group(
                lambda: lathe(
                    [(0.055, -0.065), (0.08, -0.065), (0.08, 0.065), (0.055, 0.065), (0.055, -0.065)], clay, sides=24
                ),
                (cx, 0, cz),
            )
            ring.rotation_euler.x = math.pi / 2


# --------------------------------------------------------------------------- facilities


def tap(x: float, y: float, z: float) -> None:
    """A lever tap."""
    cylinder((x, y, z), 0.018, 0.05, chrome(), sides=20)
    tube([(x, y, z + 0.04), (x, y, z + 0.2), (x, y - 0.06, z + 0.24), (x, y - 0.13, z + 0.2)], 0.012, chrome())


def basin(x: float, y: float, z: float, rx: float, ry: float, material: bpy.types.Material) -> None:
    """A bowl sunk into a counter top (drawn as a dark-shaded dish just above it)."""
    obj = lathe([(1.0, 0.012), (0.94, 0.014), (0.9, 0.004), (0.7, -0.05), (0.2, -0.07), (0, -0.07)], material, sides=48)
    obj.scale = (rx, ry, 1)
    obj.location = (x, y, z + 0.075)
    rim = lathe([(1.02, 0), (1.02, 0.088), (0.98, 0.088), (0.98, 0)], material, sides=48)
    rim.scale = (rx, ry, 1)
    rim.location = (x, y, z)
    cylinder((x, y, z + 0.006), 0.02, 0.004, chrome(), sides=20)


@item("public-handwash-sink", 2, 1)
def public_handwash_sink() -> None:
    """Two basins in a steel trough against a tiled splashback."""
    slab(-0.92, 0.92, 0.28, 0.4, 0, 1.45, tiles("#f4f1e8", "#bdb6a8", 0.11, "#eae5d8"), 0.004)
    slab(-0.925, 0.925, 0.276, 0.404, 1.02, 1.13, tiles("#d4581c", "#bdb6a8", 0.11, "#c04c14"), 0.004)
    slab(-0.9, 0.9, -0.26, 0.28, 0.7, 0.8, steel(0.22), 0.012)
    for x in (-0.45, 0.45):
        basin(x, -0.02, 0.8, 0.26, 0.17, steel(0.16))
        tap(x, 0.2, 0.8)
        cylinder((x, -0.02, 0.32), 0.03, 0.4, chrome())
    box((0, 0.25, 1.0), (0.1, 0.07, 0.2), mat("#f3f4f1", rough=0.3), 0.02)
    art = signage.panel(
        "wash", 600, 130, "#1c6b86", [("text", (0.06, 0.2, 0.94, 0.8), "WASH YOUR HANDS", "Inter-Bold", "#ffffff")]
    )
    poster((0, 0.274, 1.3), 1.1, 0.23, image_mat(art))


@item("drinking-water-fountain", 1, 1)
def drinking_water_fountain() -> None:
    """A steel water cooler with a sensor panel."""
    metal = steel(0.24)
    box((0, 0.06, 0.45), (0.44, 0.38, 0.9), metal, 0.03)
    box((0, 0.2, 1.12), (0.44, 0.12, 0.5), metal, 0.03)
    basin(0, -0.02, 0.87, 0.19, 0.14, steel(0.15))
    tube([(0.1, 0.08, 0.95), (0.1, 0.06, 1.01), (0.07, 0.02, 1.03)], 0.012, chrome())
    box((0, 0.135, 1.16), (0.24, 0.02, 0.3), mat("#11181c", rough=0.2), 0.01)
    box((0, 0.12, 1.29), (0.12, 0.02, 0.05), mat("#58c7ef", emit=2.5), 0.006)
    art = signage.panel(
        "fountain",
        200,
        200,
        "#1c6b86",
        [("poly", [(0.5, 0.12), (0.72, 0.55), (0.28, 0.55)], "#ffffff"), ("oval", (0.27, 0.4, 0.73, 0.86), "#ffffff")],
        radius=20,
    )
    poster((0, -0.132, 0.55), 0.22, 0.22, image_mat(art))


@item("locked-cleaning-cupboard", 2, 1)
def locked_cleaning_cupboard() -> None:
    """A padlocked steel cupboard marked for staff."""
    body = mat("#8fa3a0", rough=0.45, coat=0.1, vary=0.04)
    slab(-0.88, 0.88, -0.2, 0.36, 0.06, 1.6, body, 0.012)
    slab(-0.85, 0.85, -0.18, 0.34, 0, 0.07, iron())
    for x in (-0.44, 0.44):
        box((x, -0.205, 0.84), (0.85, 0.02, 1.46), mat("#9db1ae", rough=0.45, coat=0.1), 0.008)
        for k in range(5):
            slab(x - 0.2, x + 0.2, -0.218, -0.214, 1.32 + k * 0.03, 1.335 + k * 0.03, mat("#3b4745", rough=0.8), 0)
    box((0.05, -0.225, 0.85), (0.03, 0.02, 0.14), chrome())
    box((0, -0.23, 0.72), (0.07, 0.03, 0.08), mat("#c79a2c", rough=0.3, metal=1), 0.012)
    art = signage.panel(
        "staff",
        420,
        170,
        "#f2b01a",
        [
            ("text", (0.08, 0.14, 0.92, 0.5), "STAFF ONLY", "Inter-Black", "#1d2224"),
            ("text", (0.08, 0.56, 0.92, 0.86), "Cleaning store", "Inter-Medium", "#1d2224"),
        ],
    )
    poster((-0.44, -0.217, 1.08), 0.5, 0.2, image_mat(art))


@item("staff-mop-sink", 2, 1)
def staff_mop_sink() -> None:
    """A floor sink with mops and a broom hung above it."""
    slab(-0.92, 0.92, 0.3, 0.4, 0, 1.4, tiles("#e6ebe8", "#aeb5b0", 0.11, "#dbe2de"), 0.004)
    metal = steel(0.25)
    for sx in (-1, 1):
        slab(-0.35 + sx * 0.4 - 0.015, -0.35 + sx * 0.4 + 0.015, -0.26, 0.28, 0.1, 0.5, metal)
    slab(-0.75, 0.05, -0.27, -0.24, 0.1, 0.5, metal)
    slab(-0.75, 0.05, 0.26, 0.29, 0.1, 0.56, metal)
    slab(-0.75, 0.05, -0.26, 0.28, 0.1, 0.13, steel(0.3, "#9da3a6"))
    tap(-0.35, 0.3, 0.78)
    for i, (x, tone) in enumerate(((0.3, "#c23a22"), (0.5, "#2f64a5"), (0.7, "#e2b323"))):
        tube([(x, 0.24, 0.06), (x, 0.27, 1.25)], 0.013, wood("#c79a62", "#a4743d", axis="z"), is_smooth=False)
        box((x, 0.28, 1.05), (0.06, 0.03, 0.04), iron())
        if i == 1:
            box((x, 0.2, 0.06), (0.2, 0.06, 0.08), plastic(tone), 0.02)
        else:

            def strand(rng: random.Random, _: int, x: float = x) -> bpy.types.Object:
                """Hang one strand of the mop head."""
                return tube(
                    [(x, 0.24, 0.2), (x + rng.uniform(-0.09, 0.09), 0.2 + rng.uniform(-0.07, 0.05), 0.02)],
                    0.01,
                    mat("#e4e1d4", rough=0.95),
                )

            scatter(20, strand, i)
    model("plastic_bottle_gallon", (0.35, -0.08, 0), height=0.3)


@item("first-aid-cabinet", 1, 1, band="north")
def first_aid_cabinet() -> None:
    """A white first-aid box with the green cross, on a post."""
    cylinder((0, 0.38, 0), 0.028, 1.75, steel())
    cylinder((0, 0.38, 0), 0.12, 0.018, steel())
    box((0, 0.3, 1.42), (0.5, 0.16, 0.5), mat("#f5f6f3", rough=0.35, coat=0.2), 0.02)
    art = signage.panel(
        "aid",
        256,
        256,
        "#1b8a4b",
        [("rect", (0.4, 0.16, 0.6, 0.84), "#ffffff"), ("rect", (0.16, 0.4, 0.84, 0.6), "#ffffff")],
        radius=20,
    )
    poster((0, 0.217, 1.42), 0.36, 0.36, image_mat(art))


@item("accessible-wash-basin", 2, 1)
def accessible_wash_basin() -> None:
    """A wall basin with grab rails and a mirror, clear underneath for a wheelchair."""
    slab(-0.92, 0.92, 0.3, 0.4, 0, 1.4, tiles("#eef0ea", "#b9bcb2", 0.11, "#e2e5dd"), 0.004)
    ceramic = mat("#fbfbf8", rough=0.12, coat=0.8)
    slab(-0.4, 0.4, -0.22, 0.3, 0.62, 0.72, ceramic, 0.05)
    basin(0, 0.0, 0.7, 0.27, 0.17, ceramic)
    tap(0, 0.22, 0.72)
    for x in (-0.56, 0.56):
        tube([(x, 0.29, 0.82), (x, -0.16, 0.82), (x, -0.2, 0.76), (x, -0.16, 0.7), (x, 0.29, 0.7)], 0.018, chrome())
    poster((-0.62, 0.297, 1.18), 0.26, 0.26, image_mat(accessible_art()))
    box((0, 0.29, 1.12), (0.5, 0.012, 0.42), mat("#cfdadb", rough=0.03, metal=1), 0.004)
    box((0.62, 0.26, 1.02), (0.12, 0.08, 0.2), mat("#f3f4f1", rough=0.3), 0.02)


@item("protected-utility-point", 1, 1)
def protected_utility_point() -> None:
    """A weatherproof power pillar with a voltage warning."""
    box((0, 0.02, 0.44), (0.34, 0.26, 0.86), mat("#5d6b70", rough=0.4, metal=0.3), 0.025)
    box((0, 0.02, 0.89), (0.38, 0.3, 0.05), mat("#424d51", rough=0.4, metal=0.3), 0.015)
    box((0, -0.115, 0.6), (0.24, 0.02, 0.26), mat("#e9ebe7", rough=0.4), 0.01)
    for x in (-0.055, 0.055):
        for z in (0.66, 0.55):
            box((x, -0.127, z), (0.07, 0.01, 0.07), mat("#23282b", rough=0.5), 0.008)
    art = signage.panel(
        "volt",
        200,
        200,
        "#f2c21a",
        [("poly", [(0.56, 0.1), (0.28, 0.55), (0.47, 0.55), (0.42, 0.9), (0.72, 0.42), (0.53, 0.42)], "#1a1c1e")],
        border="#1a1c1e",
        edge=10,
        radius=10,
    )
    poster((0, -0.115, 0.3), 0.17, 0.17, image_mat(art))


@item("family-care-room", 2, 2)
def family_care_room() -> None:
    """A small room with low front walls: a changing table and a nursing chair."""
    wall = mat("#efe3cc", rough=0.7, vary=0.03)
    accent = mat("#2f7d6b", rough=0.6)
    slab(-0.94, 0.94, -0.94, 0.94, 0, 0.03, wood("#c49a63", "#a4743d"), 0)
    slab(-0.95, 0.95, 0.87, 0.95, 0, 1.5, wall, 0.008)
    slab(-0.95, -0.87, -0.87, 0.87, 0, 1.5, wall, 0.004)
    slab(0.87, 0.95, -0.87, 0.87, 0, 1.5, wall, 0.004)
    slab(-0.95, -0.2, -0.95, -0.87, 0, 0.7, wall, 0.008)
    slab(0.55, 0.95, -0.95, -0.87, 0, 0.7, wall, 0.008)
    for x0, x1, y0, y1 in ((-0.96, 0.96, 0.86, 0.96), (-0.96, -0.86, -0.87, 0.86), (0.86, 0.96, -0.87, 0.86)):
        slab(x0, x1, y0, y1, 1.5, 1.54, accent, 0.006)
    for x0, x1 in ((-0.96, -0.2), (0.55, 0.96)):
        slab(x0, x1, -0.96, -0.86, 0.7, 0.73, accent, 0.006)
    slab(-0.82, -0.1, 0.42, 0.84, 0.62, 0.7, mat("#f6f6f1", rough=0.4), 0.02)
    prism(rounded(0.64, 0.34, 0.08, cx=-0.46, cy=0.62), 0.7, 0.76, mat("#79c0b2", rough=0.6), 0.03)
    slab(-0.8, -0.12, 0.46, 0.82, 0.03, 0.6, wood("#b98550", "#8c5d30"), 0.01)
    group(rattan_lounge_chair, (0.45, 0.4, 0), 0.0)
    art = signage.panel(
        "care",
        420,
        170,
        "#2f7d6b",
        [("text", (0.08, 0.2, 0.92, 0.8), "FAMILY ROOM", "Inter-Black", "#ffffff")],
        radius=12,
    )
    poster((0.3, 0.866, 1.2), 0.7, 0.28, image_mat(art))
    poster((-0.58, -0.953, 0.42), 0.5, 0.2, image_mat(art))


# --------------------------------------------------------------------------- decor


def hung_panel(
    width: float,
    height: float,
    z: float,
    draw_face: Callable[[float, float], object],
    thickness: float = 0.05,
    tone: bpy.types.Material | None = None,
) -> None:
    """A panel hung from the roof along the north edge of its footprint, above people's heads."""
    y = 0.38
    box((0, y, z + height / 2), (width, thickness, height), tone or wood("#7a4822", "#4c2a10"), 0.01)
    draw_face(y - thickness / 2 - 0.003, z + height / 2)
    for x in (-width * 0.42, width * 0.42):
        cable(x, y, z + height, z + height + 0.3)
        cylinder((x, y, 0), 0.02, z, iron())
        cylinder((x, y, 0), 0.09, 0.014, iron())


@item("geometric-tile-mural", 4, 1, band="north")
def geometric_tile_mural() -> None:
    """A long hanging panel of patterned tile."""
    art = signage.mural("mural")
    hung_panel(3.7, 1.15, 0.5, lambda y, z: poster((0, y, z), 3.6, 1.06, image_mat(art, rough=0.18, coat=0.5)))


@item("community-noticeboard", 2, 1, band="north")
def community_noticeboard() -> None:
    """A cork board of pinned notices."""

    def face(y: float, z: float) -> None:
        """Pin the cork and its notices onto the panel."""
        poster((0, y, z), 1.6, 0.78, mat("#b98a55", rough=0.9, vary=0.25, vary_scale=60, bump=0.3))
        notes = (
            ("LION DANCE\nSAT 7PM", "#c23a22"),
            ("FREE BP\nCHECK", "#1c6b86"),
            ("Lost: blue\numbrella", "#ffffff"),
            ("CHESS CLUB\nTUES", "#1b6b3b"),
            ("OPENING\n10:30-20:30", "#f2b01a"),
            ("Tuition\nMaths P5", "#ffffff"),
        )
        for i, (words, tone) in enumerate(notes):
            dark = tone in ("#ffffff", "#f2b01a")
            art = signage.panel(
                f"note-{i}",
                220,
                220,
                tone,
                [("text", (0.08, 0.2, 0.92, 0.7), words, "Inter-Bold", "#22282a" if dark else "#ffffff")],
            )
            x = -0.6 + (i % 3) * 0.55 + (i * 7 % 5 - 2) * 0.02
            note = poster(
                (x, y - 0.004 - i * 0.0006, z + (0.17 if i < 3 else -0.19)), 0.32, 0.32, image_mat(art, rough=0.8)
            )
            note.rotation_euler.y = (i * 5 % 7 - 3) * 0.02
            ball((x, y - 0.012, z + (0.31 if i < 3 else -0.05)), 0.014, plastic("#d8241c"))

    hung_panel(1.75, 0.92, 0.72, face)


@item("fabric-ceiling-bunting", 4, 1, spins=2, band="over")
def fabric_ceiling_bunting() -> None:
    """Two swags of cloth flags in the centre's colours."""
    pts = [(-1.95 + i * 0.0975, 0, HANG + 0.42 - math.sin((i / 40 * 2 % 1) * math.pi) * 0.2) for i in range(41)]
    tube(pts, 0.006, mat("#efe7d6", rough=0.8))
    colours = ("#d4581c", "#1b6b3b", "#f2b01a", "#f5efe0")
    for i in range(1, 40, 2):
        x, _, z = pts[i]
        cloth = mat(colours[i // 2 % 4], rough=0.85, bump=0.2, bump_scale=120)
        sway = math.sin(i * 1.7) * 0.03
        flag = sheet([(x, sway, z - 0.24), (x + 0.001, sway, z - 0.24), (x + 0.085, 0, z), (x - 0.085, 0, z)], cloth)
        flag.modifiers.new("solid", "SOLIDIFY").thickness = 0.004


@item("tabletop-flower-vase", 1, 1, spins=1)
def tabletop_flower_vase() -> None:
    """A vase of flowers standing at table height."""
    group(plants.vase_flowers, (0, 0, 0.75))


# Middle of the clock's face (y, z), where the renderer pins the hands.
CLOCK_AT = (0.247, 1.42)


@item("feature-centre-clock", 2, 1, band="north")
def feature_centre_clock() -> None:
    """A round clock on a post; the game draws the hands itself."""
    marks = []
    for i in range(12):
        a = i * math.pi / 6
        marks.append(
            (
                "line",
                [
                    (0.5 + 0.4 * math.sin(a), 0.5 - 0.4 * math.cos(a)),
                    (0.5 + 0.45 * math.sin(a), 0.5 - 0.45 * math.cos(a)),
                ],
                "#1c1f21",
                14 if i % 3 == 0 else 7,
            )
        )
    art = signage.panel("clock", 420, 420, "#00000000", [("oval", (0.01, 0.01, 0.99, 0.99), "#fbf6e8"), *marks])
    y, z = 0.32, 1.42
    cylinder((0, 0.38, 0), 0.05, 1.2, mat("#16342b", rough=0.4, metal=0.3))
    lathe([(0, 0), (0.2, 0), (0.2, 0.05), (0.07, 0.12), (0, 0.12)], mat("#16342b", rough=0.4, metal=0.3)).location = (
        0,
        0.38,
        0,
    )
    rim = group(
        lambda: lathe(
            [(0, -0.07), (0.47, -0.07), (0.5, -0.05), (0.5, 0.05), (0.47, 0.07), (0, 0.07)],
            mat("#16342b", rough=0.35, metal=0.4),
            sides=72,
        ),
        (0, y, z),
    )
    rim.rotation_euler.x = math.pi / 2
    poster((0, y - 0.073, z), 0.9, 0.9, image_mat(art, rough=0.3, emit=0.25))


@item("heritage-photo-wall", 4, 1, band="north")
def heritage_photo_wall() -> None:
    """Eight framed old photographs on a red panel."""

    def face(y: float, z: float) -> None:
        """Hang the framed photographs on the panel."""
        for i in range(8):
            x = -1.52 + i * 0.434
            w, h = ((0.36, 0.3), (0.3, 0.38))[i % 2]
            dz = (0.06, -0.05, 0.03, -0.02)[i % 4]
            box((x, y - 0.008, z + dz), (w + 0.05, 0.02, h + 0.05), mat("#241a12", rough=0.4), 0.005)
            poster((x, y - 0.02, z + dz), w + 0.01, h + 0.01, mat("#f3eddf", rough=0.8))
            poster(
                (x, y - 0.0215, z + dz),
                w - 0.05,
                h - 0.05,
                image_mat(signage.old_photo(f"photo-{i}", i + 1), rough=0.25, coat=0.4),
            )

    hung_panel(3.7, 0.8, 0.8, face, tone=mat("#8e3c25", rough=0.7))


@item("paper-umbrella-canopy", 3, 3, spins=1, band="over")
def paper_umbrella_canopy() -> None:
    """Seven oiled-paper umbrellas hung at different heights and tilts."""
    colours = ("#c9301f", "#efb21f", "#2f7f52", "#e6dcc4", "#2b6d93", "#d4702b", "#b8315a")
    spots = (
        (-0.9, 0.75, 0.2),
        (0.05, 0.95, 0.05),
        (0.95, 0.7, 0.25),
        (-0.95, -0.35, 0.02),
        (0.05, -0.05, 0.3),
        (1.0, -0.35, 0.08),
        (0.1, -1.0, 0.16),
    )
    for i, (x, y, z) in enumerate(spots):

        def umbrella(i: int = i) -> None:
            """Model one open umbrella: paper, bamboo ribs and handle."""
            paper = mat(colours[i], rough=0.55, sss=0.2, vary=0.05)
            lathe(
                [(0, 0.0), (0.12, 0.015), (0.3, 0.075), (0.46, 0.17), (0.455, 0.175), (0.29, 0.083), (0, 0.01)],
                paper,
                sides=24,
                angle=12,
            )
            bamboo = mat("#c79a55", rough=0.6)
            for k in range(12):
                a = k * math.pi / 6
                tube(
                    [
                        (0, 0, 0.012),
                        (0.3 * math.cos(a), 0.3 * math.sin(a), 0.087),
                        (0.455 * math.cos(a), 0.455 * math.sin(a), 0.178),
                    ],
                    0.005,
                    bamboo,
                )
            tube([(0, 0, 0), (0, 0, 0.5)], 0.011, bamboo, is_smooth=False)

        group(umbrella, (x, y, HANG + z), i * 0.4, tilt=((i % 3 - 1) * 0.12, (i % 2) * 0.14 - 0.07))


@item("courtyard-water-feature", 2, 2, spins=1, frames=8)
def courtyard_water_feature() -> None:
    """The tiled fountain, caught at one moment of its loop."""
    plants.water_feature(FAN_PHASE)
