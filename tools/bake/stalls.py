"""Models of the eighteen stalls, open and shut, for each of the four rotations.

A stall is a cutaway: its roof and front fascia are left off so the kitchen shows, and the sign
leans back over the rear wall where the camera can read it. The kitchen is modelled once, facing
south, and turned with the stall; the walls and the sign are arranged for each rotation.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial

import food
import signage
from furniture import bottle, bowl_stack, chopsticks, plate_stack, tray_stack, tub
from kit import (
    ball,
    box,
    bpy,
    chrome,
    cylinder,
    glass,
    group,
    image_mat,
    lathe,
    mat,
    model,
    plastic,
    poster,
    slab,
    steel,
    tiles,
    tube,
    wood,
)

SIDES = ("south", "west", "north", "east")
COUNTER_Z = 0.9
COUNTER_DEEP = 0.56
BENCH_Z = 0.88
WALL_Z = 1.18
VENDOR_BACK = 0.36  # how far behind the counter the stallholder stands
SLOT_STEP = 0.36
SLOTS = 5


# Builds what stands on the counter between two x positions, along the line ``y``.
CounterBuild = Callable[[float, float, float], None]


@dataclass(frozen=True)
class Stall:
    """One stall: its size, its colours, what the sign says and what the kitchen holds."""

    id: str
    name: str
    line: str
    unit: str
    width: int
    depth: int
    service: int
    colours: tuple[str, str, str]
    dishes: tuple[str, ...]
    case: CounterBuild
    bench: Callable[[float], None]

    @property
    def service_x(self) -> float:
        """Where the stallholder stands along the counter."""
        return self.service + 0.5 - self.width / 2


# --------------------------------------------------------------------------- kitchen gear


def pot(
    x: float,
    y: float,
    z: float,
    r: float = 0.15,
    h: float = 0.17,
    fill: str | None = None,
    lid: bool = False,
    body: bpy.types.Material | None = None,
) -> None:
    """A stainless stock pot, open with something in it or lidded."""
    body = body or steel(0.24)
    obj = lathe(
        [
            (0, 0),
            (r * 0.97, 0),
            (r, 0.012),
            (r, h),
            (r * 1.04, h + 0.006),
            (r * 0.95, h + 0.006),
            (r * 0.94, h - 0.03),
            (0, h - 0.03),
        ],
        body,
        sides=40,
    )
    obj.location = (x, y, z)
    for s in (-1, 1):
        tube(
            [
                (x + s * r, y - 0.03, z + h * 0.75),
                (x + s * (r + 0.035), y - 0.03, z + h * 0.78),
                (x + s * (r + 0.035), y + 0.03, z + h * 0.78),
                (x + s * r, y + 0.03, z + h * 0.75),
            ],
            0.007,
            body,
        )
    if lid:
        ball((x, y, z + h), (r * 0.99, r * 0.99, r * 0.22), body, 3)
        cylinder((x, y, z + h + r * 0.2), 0.02, 0.025, plastic("#1c1d1f"), sides=16)
    elif fill:
        cylinder(
            (x, y, z + h - 0.045),
            r * 0.93,
            0.02,
            food.mat(fill, rough=0.14, coat=0.8, vary=0.25, vary_scale=16),
            bevel=0.002,
        )


def ladle(x: float, y: float, z: float, lean: float = 0.4, turn: float = 0.0) -> None:
    """A ladle resting in a pot."""
    group(
        lambda: (
            tube([(0, 0, 0), (0.05, 0, 0.13), (0.1, 0, 0.27)], 0.007, steel()),
            ball((0, 0, -0.005), (0.03, 0.03, 0.02), steel()),
        ),
        (x, y, z),
        turn,
        tilt=(lean * 0.3, 0),
    )


def gn_tray(
    x: float, y: float, z: float, w: float, d: float, heap_of: Callable[[float, float, float], None] | None = None
) -> None:
    """A gastronorm tray with food in it."""
    metal = steel(0.2)
    slab(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + 0.012, metal, 0.003)
    for x0, x1, y0, y1 in (
        (-w / 2, w / 2, d / 2 - 0.012, d / 2),
        (-w / 2, w / 2, -d / 2, -d / 2 + 0.012),
        (-w / 2, -w / 2 + 0.012, -d / 2, d / 2),
        (w / 2 - 0.012, w / 2, -d / 2, d / 2),
    ):
        slab(x + x0, x + x1, y + y0, y + y1, z, z + 0.05, metal, 0.002)
    if heap_of:
        heap_of(x, y, z + 0.02)


def range_top(x: float, y: float, w: float = 0.9, d: float = 0.56, burners: int = 2, has_flame: bool = True) -> None:
    """A steel wok range with ring burners."""
    slab(x - w / 2, x + w / 2, y - d / 2, y + d / 2, 0.08, 0.84, steel(0.3), 0.012)
    slab(x - w / 2 - 0.01, x + w / 2 + 0.01, y - d / 2 - 0.015, y + d / 2, 0.84, 0.88, steel(0.22), 0.008)
    slab(x - w / 2, x + w / 2, y + d / 2 - 0.05, y + d / 2, 0.88, 1.06, steel(0.26), 0.006)
    for i in range(burners):
        bx = x - w / 2 + w * (i + 0.5) / burners
        ring = lathe(
            [(0.11, 0), (0.165, 0), (0.165, 0.035), (0.12, 0.045), (0.11, 0)],
            mat("#1a1b1d", rough=0.6, metal=0.4),
            sides=36,
        )
        ring.location = (bx, y - 0.02, 0.88)
        if has_flame:
            for k in range(14):
                a = k * math.tau / 14
                blade_tip = cylinder(
                    (bx + 0.115 * math.cos(a), y - 0.02 + 0.115 * math.sin(a), 0.905),
                    0.011,
                    0.05,
                    mat("#4a8dff", emit=2.2, alpha=0.75),
                    top=0.001,
                    sides=8,
                )
                del blade_tip
        for s in (-1, 1):
            knob = cylinder((bx + s * 0.09, y - d / 2 - 0.03, 0.74), 0.022, 0.03, plastic("#1b1c1e"), sides=16)
            knob.rotation_euler.x = math.pi / 2


def wok(x: float, y: float, z: float, r: float = 0.21, fill: Callable[[], None] | None = None) -> None:
    """A seasoned carbon-steel wok with a handle."""
    iron = mat("#1b1a1a", rough=0.38, metal=0.7, vary=0.3, vary_scale=8)
    obj = lathe(
        [
            (0, 0),
            (r * 0.5, 0.02),
            (r * 0.85, 0.065),
            (r, 0.105),
            (r * 0.975, 0.108),
            (r * 0.82, 0.072),
            (r * 0.48, 0.03),
            (0, 0.012),
        ],
        iron,
        sides=56,
    )
    obj.location = (x, y, z)
    tube(
        [(x + r * 0.95, y - 0.05, z + 0.1), (x + r + 0.2, y - 0.14, z + 0.15)],
        0.014,
        wood("#7a4d28", "#54331a"),
        is_smooth=False,
    )
    if fill:
        group(fill, (x, y, z + 0.045), scale=1.35)


def noodle_boiler(x: float, y: float) -> None:
    """A steel noodle boiler with strainer baskets hanging in the water."""
    slab(x - 0.32, x + 0.32, y - 0.27, y + 0.27, 0.06, 0.94, steel(0.26), 0.014)
    slab(x - 0.28, x + 0.28, y - 0.22, y + 0.2, 0.94, 0.945, food.mat("#cfd2c4", rough=0.14, coat=1.0), 0)
    for i in range(4):
        bx, by = x - 0.14 + (i % 2) * 0.28, y - 0.12 + (i // 2) * 0.21
        obj = lathe(
            [(0, 0), (0.05, 0), (0.075, 0.07), (0.07, 0.07), (0.046, 0.006), (0, 0.006)],
            mat("#c4c8c8", rough=0.35, metal=0.9),
            sides=24,
        )
        obj.location = (bx, by, 0.93)
        if i % 2:
            food.noodles(bx, by, 0.96, 0.055, 0.055, 0.02, "#efcf7a", 24, 0.004)
        tube([(bx + 0.07, by - 0.03, 0.99), (bx + 0.17, by - 0.15, 1.05)], 0.009, wood("#a5703f"), is_smooth=False)


def bench_top(w: float, y: float, d: float = 0.56, z: float = BENCH_Z) -> None:
    """A stainless work bench with an under-shelf holding tubs and sacks."""
    slab(-w / 2, w / 2, y - d / 2, y + d / 2, z - 0.045, z, steel(0.34, "#adb2b4"), 0.008)
    for x in (-w / 2 + 0.04, w / 2 - 0.04):
        for dy in (-d / 2 + 0.05, d / 2 - 0.05):
            cylinder((x, y + dy, 0), 0.018, z - 0.04, chrome(), sides=14)
    slab(-w / 2 + 0.03, w / 2 - 0.03, y - d / 2 + 0.05, y + d / 2 - 0.03, 0.22, 0.245, steel(0.3), 0.004)
    rng = random.Random(int(w * 100))
    x = -w / 2 + 0.22
    while x < w / 2 - 0.2:
        kind = rng.randrange(4)
        if kind == 0:
            tub(
                x,
                y - 0.03,
                0.245,
                0.14,
                0.2,
                plastic(rng.choice(("#c0341f", "#2f6db0", "#2f8a5a"))),
                mat("#efe9da", rough=0.8),
            )
        elif kind == 1:
            ball((x, y, 0.37), (0.15, 0.12, 0.15), mat("#e6ddc8", rough=0.9, bump=0.4, bump_scale=60), 3, 0.05, 3)
        elif kind == 2:
            slab(
                x - 0.15,
                x + 0.15,
                y - 0.15,
                y + 0.12,
                0.245,
                0.46,
                plastic(rng.choice(("#d9a02b", "#2f6db0", "#cfd3d4"))),
                0.014,
            )
        else:
            pot(x, y - 0.02, 0.245, 0.13, 0.2, lid=True)
        x += 0.36


def sink(x: float, y: float, z: float = BENCH_Z) -> None:
    """A basin with a swan-neck tap and drying plates."""
    slab(x - 0.2, x + 0.2, y - 0.19, y + 0.15, z - 0.002, z + 0.004, mat("#3c4043", rough=0.25, metal=0.9), 0.03)
    slab(x - 0.17, x + 0.17, y - 0.16, y + 0.12, z + 0.004, z + 0.006, mat("#73797c", rough=0.2, metal=0.9), 0.03)
    tube([(x, y + 0.2, z), (x, y + 0.2, z + 0.26), (x, y + 0.12, z + 0.31), (x, y + 0.04, z + 0.25)], 0.012, chrome())
    bottle(x + 0.24, y + 0.16, z, "#e8c62a", 0.18)


def shelf_ware(
    x: float, y: float, z: float, seed: int = 1, tones: Sequence[str] = ("#f2f1ec", "#e4601c", "#3f9a4c")
) -> None:
    """Stacks of plates and bowls."""
    rng = random.Random(seed)
    for i in range(3):
        if i % 2 == 0:
            plate_stack(x + i * 0.24, y, z, rng.randint(9, 15), 0.105, tones[i % len(tones)])
        else:
            bowl_stack(x + i * 0.24, y, z, rng.randint(6, 9), 0.09, tones[i % len(tones)])


def rice_cooker(x: float, y: float, z: float, is_open: bool = False) -> None:
    """A big commercial rice cooker."""
    cylinder((x, y, z), 0.17, 0.2, mat("#d9dcdd", rough=0.3, metal=0.5), bevel=0.02)
    if is_open:
        food.rice(x, y, z + 0.19, 0.145, 0.145, 0.035, count=500)
    else:
        ball((x, y, z + 0.2), (0.165, 0.165, 0.055), steel(0.22), 3)
        box((x, y, z + 0.265), (0.1, 0.03, 0.025), plastic("#1b1c1e"), 0.01)
    box((x, y - 0.17, z + 0.06), (0.09, 0.02, 0.05), plastic("#b03020"), 0.006)


def fridge(
    x: float, y: float, glow: str = "#dff3ff", rows: Sequence[str] = ("#d23a2a", "#2f8a4a", "#e8a02a", "#4a7fc0")
) -> None:
    """A glass-door drinks chiller, cut down to stay below the sign."""
    slab(x - 0.3, x + 0.3, y - 0.26, y + 0.28, 0.0, 1.32, mat("#e9ebec", rough=0.35), 0.02)
    slab(x - 0.26, x + 0.26, y - 0.27, y - 0.25, 0.14, 1.22, mat(glow, emit=0.9), 0)
    for r in range(4):
        z = 0.17 + r * 0.26
        slab(x - 0.26, x + 0.26, y - 0.29, y - 0.26, z - 0.02, z - 0.008, chrome(), 0)
        for k in range(7):
            cylinder(
                (x - 0.225 + k * 0.075, y - 0.285, z - 0.008),
                0.028,
                0.15,
                mat(rows[(r + k // 3) % 4], rough=0.2, metal=0.3, coat=0.5),
                sides=14,
            )
    slab(x - 0.27, x + 0.27, y - 0.33, y - 0.322, 0.12, 1.24, glass(), 0)


def glass_case(
    x0: float, x1: float, y: float, z: float, h: float = 0.52, d: float = 0.4, tone: str = "#ffe2b0"
) -> None:
    """A steel-framed glass cabinet on the counter, lit from inside."""
    frame = steel(0.2)
    slab(x0, x1, y - d / 2, y + d / 2, z, z + 0.03, frame, 0.004)
    # The top is glass in a steel rim, so the food shows from above.
    slab(x0, x1, y + d / 2 - 0.03, y + d / 2, z + h - 0.025, z + h, frame, 0.004)
    slab(x0, x1, y - d / 2, y - d / 2 + 0.022, z + h - 0.025, z + h, frame, 0.004)
    for x in (x0 + 0.012, x1 - 0.012):
        for dy in (-d / 2 + 0.012, d / 2 - 0.012):
            slab(x - 0.011, x + 0.011, y + dy - 0.011, y + dy + 0.011, z, z + h, frame, 0.002)
    slab(
        x0 + 0.02,
        x1 - 0.02,
        y + d / 2 - 0.06,
        y + d / 2 - 0.035,
        z + h - 0.045,
        z + h - 0.026,
        mat(tone, emit=4),
        0.004,
    )


def roast_bird(x: float, y: float, z: float, tone: str, dark: str, size: float = 1.0, is_duck: bool = False) -> None:
    """A whole roast bird hung by the neck from a steel hook over the rail at ``z``."""
    skin = mat(tone, rough=0.2, coat=0.8, vary=0.55, vary_scale=11, second=dark)
    long = 0.13 if is_duck else 0.09

    def build() -> None:
        """Model the hook, neck, body, wings and legs, hanging from the origin."""
        # A butcher's hook, bright against the skin, is what says the bird hangs.
        tube(
            [(0, 0.012, 0.03), (0, -0.012, 0.045), (0, -0.02, 0.02), (0, 0, -0.03), (0.012, -0.01, -0.055)],
            0.0055,
            chrome(),
        )
        tube(
            [(0.012, -0.012, -0.05), (0.02, -0.006, -0.05 - long * 0.5), (0, 0, -0.05 - long)],
            0.017,
            skin,
            taper=[0.8, 0.9, 1.5],
        )
        top = -0.03 - long
        profile = [
            (0, 0.012),
            (0.024, 0.004),
            (0.045, -0.035),
            (0.062, -0.085),
            (0.068, -0.13),
            (0.058, -0.17),
            (0.034, -0.2),
            (0.012, -0.215),
            (0, -0.216),
        ]
        body = lathe([(r, z0) for r, z0 in reversed(profile)], skin, sides=28)
        body.location, body.scale = (0, 0, top), (1, 0.86, 1)
        for s in (-1, 1):
            # Wings folded flat along the breast and drumsticks tucked in below.
            tube(
                [(s * 0.04, -0.028, top - 0.03), (s * 0.067, -0.035, top - 0.09), (s * 0.05, -0.052, top - 0.125)],
                0.013,
                skin,
                taper=[1.1, 1.2, 0.5],
            )
            tube(
                [(s * 0.036, -0.045, top - 0.15), (s * 0.026, -0.05, top - 0.195), (s * 0.014, -0.036, top - 0.235)],
                0.018,
                skin,
                taper=[1.3, 0.95, 0.4],
            )

    group(build, (x, y, z), 0.35 * math.sin(x * 40), size)


def char_siew_strip(x: float, y: float, z: float) -> None:
    """A glazed strip of barbecued pork on a hook."""
    tube(
        [(x, y, z), (x + 0.004, y - 0.005, z - 0.12), (x, y, z - 0.24)],
        0.024,
        mat("#8e1c10", rough=0.16, coat=0.9, vary=0.5, vary_scale=14, second="#3a0c06"),
        taper=[0.7, 1.1, 0.8],
    )


def chopping_block(x: float, y: float, z: float) -> None:
    """A round butcher's block with a cleaver and a chopped bird."""
    cylinder((x, y, z), 0.15, 0.07, wood("#c99a62", "#8e6434", axis="z"), bevel=0.01)
    group(
        lambda: (
            box((0, 0, 0.004), (0.17, 0.085, 0.006), steel(0.15), 0.002),
            tube([(0.085, 0, 0.006), (0.18, 0, 0.012)], 0.013, wood("#5a3a20"), is_smooth=False),
        ),
        (x + 0.03, y - 0.04, z + 0.07),
        0.5,
    )


def sambal_row(
    x: float,
    y: float,
    z: float,
    tones: Sequence[str] = ("#a8200f", "#5f8a2a", "#3a1a0a", "#c98a2c"),
    step: float = 0.12,
) -> None:
    """Small steel tubs of sauces with spoons."""
    for i, tone in enumerate(tones):
        pot(x + i * step, y, z, 0.05, 0.065, tone)


def display_trays(x0: float, x1: float, y: float, z: float, dishes: list[tuple[str, str]], rows: int = 2) -> None:
    """Heaped trays of cooked food behind glass."""
    cols = max(1, len(dishes) // rows)
    w, d = (x1 - x0) / cols, 0.2
    for i, (kind, tone) in enumerate(dishes[: cols * rows]):
        x, ty = x0 + w * (i % cols + 0.5), y - 0.1 + (i // cols) * d
        tz = z + (i // cols) * 0.05

        def fill(cx: float, cy: float, cz: float, kind: str = kind, tone: str = tone, i: int = i) -> None:
            """Heap one tray with the kind of food it holds."""
            rx, ry = w * 0.4, d * 0.36
            if kind == "greens":
                for k in range(2):
                    food.greens(cx - 0.04 + k * 0.08, cy, cz + 0.01, 7, 0.07, i + k, tone)
            elif kind == "cubes":
                food.cubes(food.heap(cx, cy, cz, rx, ry, 0.045, 60, i), tone, 0.022)
            elif kind == "noodles":
                food.noodles(cx, cy, cz, rx, ry, 0.05, tone, 50, 0.0042, i)
            elif kind == "fish":
                for k in range(3):
                    food.fillet(
                        cx, cy - 0.045 + k * 0.045, cz + 0.008, w * 0.34, 0.03, 0.015, tone, "#7a3f14", 0.1, k, 0.2
                    )
            elif kind == "curry":
                slab(
                    cx - rx,
                    cx + rx,
                    cy - ry,
                    cy + ry,
                    cz,
                    cz + 0.022,
                    food.mat(tone, rough=0.14, coat=0.9, vary=0.3, vary_scale=30),
                    0.004,
                )
                food.lumps(
                    food.flat(cx, cy, cz + 0.024, rx * 0.8, ry * 0.8, 7, i),
                    food.mat("#b9743a", rough=0.35, coat=0.4),
                    0.022,
                    i,
                )
            else:
                food.lumps(
                    food.heap(cx, cy, cz, rx, ry, 0.04, 26, i),
                    food.mat(tone, rough=0.35, coat=0.4, vary=0.5, vary_scale=20),
                    0.024,
                    i,
                    0.16,
                )

        gn_tray(x, ty, tz, w - 0.015, d - 0.012, fill)


def steamer_stack(x: float, y: float, z: float, levels: int, r: float = 0.17) -> float:
    """Bamboo steamers stacked over a pot, the top one open."""
    cane = mat("#cfa262", rough=0.6, vary=0.25, vary_scale=16, second="#a87a3f")
    band = mat("#9c6f35", rough=0.6)
    for i in range(levels):
        z0 = z + i * 0.085
        cylinder((x, y, z0), r, 0.08, cane, bevel=0.006)
        for dz in (0.012, 0.066):
            tube(
                [
                    (x + (r + 0.002) * math.cos(a), y + (r + 0.002) * math.sin(a), z0 + dz)
                    for a in [k * math.tau / 36 for k in range(36)]
                ],
                0.005,
                band,
                is_closed=True,
            )
    top = z + levels * 0.085
    return top


def bao_tray(x: float, y: float, z: float, r: float = 0.15, tone: str = "#fbf8f0") -> None:
    """Buns showing in an open steamer."""
    cylinder((x, y, z - 0.012), r, 0.012, mat("#efe3c8", rough=0.9), bevel=0.001)
    for k in range(6):
        a = k * math.tau / 5
        d = 0 if k == 5 else r * 0.6
        ball(
            (x + d * math.cos(a), y + d * math.sin(a), z + 0.02),
            (0.042, 0.042, 0.032),
            mat(tone, rough=0.6, sss=0.2),
            3,
            0.02,
            k,
        )


def claypot_burners(x: float, y: float, count: int = 3) -> None:
    """Clay pots on a row of small gas rings."""
    for i in range(count):
        px = x + i * 0.27
        cylinder((px, y, 0.88), 0.1, 0.03, mat("#1a1b1d", rough=0.6, metal=0.4))

        def claypot(seed: int = i) -> None:
            """Model one pot of braised meat."""
            food.claypot()
            food.lumps(
                food.heap(0, 0, 0.05, 0.05, 0.05, 0.012, 9, seed),
                food.mat("#7a3a1c", rough=0.3, coat=0.6, vary=0.4, vary_scale=50),
                0.016,
                seed,
            )

        group(claypot, (px, y, 0.91), 0.5 * i, 1.15)


def charcoal_grill(x: float, y: float, w: float = 1.2, sticks: int = 22) -> None:
    """A trough of glowing charcoal with satay across it and a palm-leaf fan."""
    slab(x - w / 2, x + w / 2, y - 0.17, y + 0.17, 0.62, 0.86, steel(0.3), 0.01)
    for s in (-1, 1):
        slab(
            x + s * (w / 2 - 0.03) - 0.02,
            x + s * (w / 2 - 0.03) + 0.02,
            y - 0.13,
            y + 0.13,
            0.601,
            0.62,
            steel(0.3),
            0.004,
        )
    slab(x - w / 2 + 0.03, x + w / 2 - 0.03, y - 0.14, y + 0.14, 0.85, 0.866, mat("#2a1a14", rough=0.9), 0)
    rng = random.Random(3)
    for i in range(90):
        hot = rng.random()
        food.ball(
            (x + rng.uniform(-w / 2 + 0.06, w / 2 - 0.06), y + rng.uniform(-0.12, 0.12), 0.868),
            (0.024, 0.018, 0.014),
            mat("#ff5a18", emit=2.4) if hot < 0.2 else mat("#2b2624" if hot < 0.65 else "#8a8480", rough=0.95),
            1,
            0.2,
            i,
        )
    for i in range(sticks):
        sx = x - w / 2 + 0.08 + i * (w - 0.16) / (sticks - 1)
        tube([(sx, y - 0.27, 0.905), (sx, y + 0.16, 0.905)], 0.0032, mat("#d9b57a", rough=0.6), is_smooth=False)
        for j in range(4):
            food.ball(
                (sx, y - 0.1 + j * 0.062, 0.909),
                (0.021, 0.033, 0.017),
                food.mat("#a85f22", rough=0.25, coat=0.6, vary=0.6, vary_scale=40, second="#4a2008"),
                2,
                0.12,
                i * 5 + j,
            )


def grill_stand(x: float, y: float, w: float) -> None:
    """The steel legs and shelf under a floor-standing charcoal trough."""
    for s in (-1, 1):
        for dy in (-0.12, 0.12):
            cylinder((x + s * (w / 2 - 0.05), y + dy, 0), 0.018, 0.62, steel(0.3), sides=14)
    slab(x - w / 2 + 0.04, x + w / 2 - 0.04, y - 0.14, y + 0.14, 0.2, 0.215, steel(0.34), 0.003)


def satay_trays(x: float, y: float, z: float) -> None:
    """Raw satay threaded and waiting in steel trays."""
    for i, tone in enumerate(("#d99a3a", "#a8482c", "#7a3a24")):

        def sticks(cx: float, cy: float, cz: float, tone: str = tone, i: int = i) -> None:
            """Lay eleven raw skewers across one tray."""
            for k in range(11):
                sx = cx - 0.12 + k * 0.024
                tube(
                    [(sx, cy - 0.17, cz + 0.02), (sx, cy + 0.16, cz + 0.02)],
                    0.003,
                    mat("#d9b57a", rough=0.6),
                    is_smooth=False,
                )
                food.ball(
                    (sx, cy + 0.03, cz + 0.024),
                    (0.013, 0.1, 0.013),
                    food.mat(tone, rough=0.3, coat=0.4, vary=0.5, vary_scale=40),
                    2,
                    0.12,
                    k + i * 11,
                )

        gn_tray(x + i * 0.35, y, z, 0.32, 0.4, sticks)


def grill_case(dishes: list[tuple[str, str]], sticks: int = 20, share: float = 0.56) -> CounterBuild:
    """A charcoal trough on the counter, where satay stalls grill in front of their customers."""

    def build(x0: float, x1: float, y: float) -> None:
        """Fit the grill to its share of the counter and the trays to the rest."""
        middle = x0 + (x1 - x0) * share
        group(lambda: charcoal_grill(0, 0, middle - x0 - 0.04, sticks), ((x0 + middle) / 2, y - 0.02, COUNTER_Z - 0.6))
        tray_case(dishes)(middle + 0.03, x1, y)

    return build


def griddle(x: float, y: float, w: float = 0.95) -> None:
    """A flat iron griddle with breads on it."""
    slab(x - w / 2, x + w / 2, y - 0.28, y + 0.28, 0.08, 0.86, steel(0.3), 0.012)
    slab(
        x - w / 2 + 0.02,
        x + w / 2 - 0.02,
        y - 0.25,
        y + 0.22,
        0.86,
        0.885,
        mat("#26262a", rough=0.32, metal=0.6, vary=0.3, vary_scale=10),
        0.004,
    )


def coffee_station(x: float, y: float) -> None:
    """The kopi uncle's corner: hot-water urn, long-spouted pots, sock filters and cups."""
    urn = steel(0.18)
    cylinder((x, y, 0.88), 0.16, 0.34, urn, bevel=0.012)
    ball((x, y, 1.22), (0.155, 0.155, 0.05), urn, 3)
    tube([(x, y - 0.15, 0.95), (x, y - 0.21, 0.95), (x, y - 0.21, 0.91)], 0.013, chrome())
    for i in range(3):
        px = x + 0.3 + i * 0.2
        obj = lathe(
            [(0, 0), (0.06, 0), (0.066, 0.02), (0.05, 0.16), (0.055, 0.17), (0.046, 0.17), (0, 0.15)],
            steel(0.16),
            sides=28,
        )
        obj.location = (px, y - 0.02, 0.88)
        tube([(px + 0.05, y - 0.04, 0.92), (px + 0.09, y - 0.1, 1.0), (px + 0.1, y - 0.12, 1.05)], 0.009, steel(0.16))
        tube([(px - 0.05, y, 0.93), (px - 0.1, y + 0.02, 0.96), (px - 0.06, y + 0.01, 1.03)], 0.007, steel(0.16))
        if i < 2:
            sock = lathe(
                [(0.012, -0.1), (0.035, -0.05), (0.047, 0), (0.044, 0), (0, -0.09)],
                mat("#6b4428", rough=0.9, vary=0.3),
                sides=24,
            )
            sock.location = (px, y - 0.02, 1.06)
            tube(
                [
                    (px + 0.047 * math.cos(a), y - 0.02 + 0.047 * math.sin(a), 1.06)
                    for a in [k * math.tau / 24 for k in range(24)]
                ],
                0.003,
                chrome(),
                is_closed=True,
            )
            tube([(px + 0.045, y - 0.02, 1.06), (px + 0.15, y - 0.06, 1.075)], 0.006, wood("#a5703f"), is_smooth=False)


def kopi_cups(x0: float, x1: float, y: float, z: float) -> None:
    """Rows of kopitiam cups upside down on a tray."""
    slab(x0, x1, y - 0.1, y + 0.1, z, z + 0.012, steel(), 0.003)
    n = int((x1 - x0) / 0.095)
    for i in range(n):
        for k in range(2):
            cylinder(
                (x0 + 0.05 + i * 0.095, y - 0.048 + k * 0.095, z + 0.012),
                0.043,
                0.06,
                food.ceramic("#f1efe6"),
                top=0.028,
                sides=24,
            )


def ice_shaver(x: float, y: float, z: float) -> None:
    """A hand-cranked ice shaver painted green, with a block of ice."""
    green = mat("#1f6b45", rough=0.35, coat=0.5, metal=0.2)
    slab(x - 0.12, x + 0.12, y - 0.12, y + 0.12, z, z + 0.03, green, 0.008)
    for s in (-1, 1):
        slab(x + s * 0.1 - 0.012, x + s * 0.1 + 0.012, y - 0.02, y + 0.05, z, z + 0.34, green, 0.006)
    box((x, y, z + 0.2), (0.13, 0.13, 0.13), mat("#dff1f6", rough=0.08, alpha=0.75, coat=0.9), 0.02)
    slab(x - 0.12, x + 0.12, y - 0.04, y + 0.06, z + 0.3, z + 0.34, green, 0.008)
    wheel = lathe(
        [(0.08, -0.008), (0.095, -0.008), (0.095, 0.008), (0.08, 0.008), (0.08, -0.008)],
        mat("#c0341f", rough=0.35),
        sides=32,
    )
    wheel.location, wheel.rotation_euler = (x + 0.15, y + 0.01, z + 0.3), (0, math.pi / 2, 0)


def topping_jars(x0: float, x1: float, y: float, z: float, tones: Sequence[str]) -> None:
    """Glass jars of dessert toppings."""
    step = (x1 - x0) / len(tones)
    for i in range(len(tones)):
        x = x0 + step * (i + 0.5)
        for row in range(2):
            t = tones[(i + row * 3) % len(tones)]
            jy = y - 0.06 + row * 0.14
            cylinder(
                (x, jy, z),
                0.053,
                0.1 + row * 0.03,
                mat(t, rough=0.25, coat=0.5, vary=0.35, vary_scale=70),
                bevel=0.008,
                sides=24,
            )
            cylinder((x, jy, z), 0.058, 0.13 + row * 0.03, glass(), bevel=0.006, sides=24)
            cylinder(
                (x, jy, z + 0.13 + row * 0.03),
                0.06,
                0.018,
                plastic("#c0341f" if (i + row) % 2 else "#2f6db0"),
                sides=24,
            )


def ice_bed(x0: float, x1: float, y: float, z: float) -> None:
    """A tray of crushed ice with whole fish, prawns and crabs on it."""
    slab(x0, x1, y - 0.2, y + 0.2, z, z + 0.05, steel(0.22), 0.006)
    ice = mat("#e6f3f7", rough=0.12, coat=0.6, sss=0.2)
    food.cubes(
        food.flat((x0 + x1) / 2, y, z + 0.05, (x1 - x0) / 2 - 0.02, 0.18, 420, 3, 0.006), "#e9f5f8", 0.024, 3, 0.12, 0.8
    )
    slab(x0 + 0.01, x1 - 0.01, y - 0.19, y + 0.19, z + 0.03, z + 0.05, ice, 0.004)
    for i, (tone, back) in enumerate((("#c4584a", "#8a2f28"), ("#b9c0c2", "#55606a"), ("#c4584a", "#8a2f28"))):
        fx = x0 + 0.17 + i * 0.2
        fish = ball(
            (fx, y + 0.02, z + 0.085),
            (0.052, 0.14, 0.026),
            mat(tone, rough=0.2, coat=0.8, vary=0.4, vary_scale=30, second=back),
            3,
            0.02,
        )
        fish.rotation_euler.z = 0.15
        food.blade(
            [(fx - 0.02, y + 0.14, z + 0.085), (fx - 0.028, y + 0.19, z + 0.09), (fx - 0.032, y + 0.215, z + 0.09)],
            0.07,
            mat(back, rough=0.3),
            0.1,
            4,
        )
        ball((fx + 0.03, y - 0.075, z + 0.105), 0.008, mat("#141414", rough=0.1, coat=1), 2)
    for i in range(7):
        food.prawn(x1 - 0.1 - (i % 3) * 0.075, y - 0.12 + (i // 3) * 0.1, z + 0.07, i * 0.7, 0.042, is_whole=True)


def mortar(x: float, y: float, z: float) -> None:
    """A granite batu lesung with sambal in it."""
    stone = mat("#5d605f", rough=0.85, vary=0.35, vary_scale=70, bump=0.5, bump_scale=120)
    obj = lathe(
        [(0, 0), (0.085, 0), (0.11, 0.05), (0.13, 0.12), (0.095, 0.12), (0.07, 0.06), (0, 0.045)], stone, sides=36
    )
    obj.location = (x, y, z)
    ball(
        (x, y, z + 0.065),
        (0.075, 0.075, 0.018),
        food.mat("#a8200f", rough=0.25, coat=0.7, vary=0.4, vary_scale=60),
        3,
        0.08,
    )
    tube([(x + 0.01, y, z + 0.07), (x + 0.06, y - 0.04, z + 0.2)], 0.024, stone, taper=[1.2, 0.85])


def fryer(x: float, y: float) -> None:
    """A twin-tank deep fryer with baskets of fries."""
    slab(x - 0.26, x + 0.26, y - 0.27, y + 0.27, 0.06, 0.92, steel(0.27), 0.012)
    slab(x - 0.26, x + 0.26, y + 0.2, y + 0.27, 0.92, 1.08, steel(0.27), 0.006)
    for s in (-1, 1):
        cx = x + s * 0.125
        slab(cx - 0.1, cx + 0.1, y - 0.2, y + 0.16, 0.92, 0.925, food.mat("#8a5a18", rough=0.14, coat=1.0), 0)
        group(lambda: food.fries(0, 0, 0, 34, 3), (cx, y - 0.02, 0.93), 1.2 * s, 2.0)
        tube([(cx, y - 0.2, 1.0), (cx, y - 0.36, 1.05)], 0.011, plastic("#1b1c1e"), is_smooth=False)


# --------------------------------------------------------------------------- shell


def counter(stall: Stall, w: float, d: float) -> None:
    """The serving counter with its menu photographs, tiled front and till-side clutter."""
    main, second, accent = stall.colours
    y0 = -d / 2 + 0.03
    y1 = y0 + COUNTER_DEEP
    slab(-w / 2 + 0.06, w / 2 - 0.06, y0 + 0.05, y1, 0.0, 0.1, mat("#26282a", rough=0.7), 0)
    slab(-w / 2 + 0.04, w / 2 - 0.04, y0 + 0.02, y0 + 0.16, 0.1, COUNTER_Z - 0.04, steel(0.3), 0.006)
    under_counter(w, y0 + 0.16, y1, sum(map(ord, stall.id)))
    slab(-w / 2 + 0.02, w / 2 - 0.02, y0 - 0.03, y1 + 0.02, COUNTER_Z - 0.04, COUNTER_Z, steel(0.36, "#a9aeb0"), 0.012)
    # Menu photographs along the customers' side, each lit like the lightboxes they are.
    count = len(stall.dishes)
    pitch = (w - 0.24) / count
    for i, dish in enumerate(stall.dishes):
        x = -w / 2 + 0.12 + pitch * (i + 0.5)
        name = dish.split("~")[0]
        art = menu_photo(stall, dish, i)
        poster((x, y0 + 0.012, 0.49), pitch - 0.03, 0.62, image_mat(art, emit=0.16, rough=0.3))
        del name
    slab(-w / 2 + 0.04, w / 2 - 0.04, y0 - 0.004, y0 + 0.022, 0.81, 0.86, mat(accent, rough=0.35), 0.004)
    del main, second


def under_counter(w: float, y0: float, y1: float, seed: int) -> None:
    """The cook's side of the counter: open steel shelves crammed with what the stall runs on."""
    frame, dark = steel(0.34, "#b4b8ba"), mat("#3b3d3f", rough=0.7)
    slab(-w / 2 + 0.05, w / 2 - 0.05, y0, y0 + 0.012, 0.1, COUNTER_Z - 0.04, dark, 0)
    posts = max(2, round(w / 1.0))
    for i in range(posts + 1):
        x = -w / 2 + 0.06 + (w - 0.12) * i / posts
        slab(x - 0.018, x + 0.018, y0, y1, 0.0, COUNTER_Z - 0.04, frame, 0.003)
    rng = random.Random(seed)
    for z in (0.12, 0.5):
        slab(-w / 2 + 0.05, w / 2 - 0.05, y0, y1 - 0.01, z - 0.02, z, frame, 0.003)
        x = -w / 2 + 0.2
        y = y1 - 0.15
        while x < w / 2 - 0.16:
            kind = rng.randrange(7)
            tone = rng.choice(("#c0341f", "#2f6db0", "#efe6d2", "#3a8a4a", "#e8b23a", "#d6d9da"))
            if kind == 0:
                plate_stack(x, y, z, rng.randint(8, 13), 0.1, rng.choice(("#f2f1ec", "#e4601c", "#3f9a4c")))
            elif kind == 1:
                bowl_stack(x, y, z, rng.randint(3, 5), 0.085, rng.choice(("#f2f1ec", "#e79fb0", "#e4601c")))
            elif kind == 2:
                slab(
                    x - 0.11,
                    x + 0.11,
                    y - 0.09,
                    y + 0.11,
                    z,
                    z + rng.uniform(0.16, 0.24),
                    mat("#b98d5a", rough=0.85, vary=0.1),
                    0.006,
                )
            elif kind == 3:
                # A bale of takeaway boxes in clear film.
                for k in range(5):
                    slab(
                        x - 0.1,
                        x + 0.1,
                        y - 0.08,
                        y + 0.1,
                        z + k * 0.045,
                        z + k * 0.045 + 0.036,
                        mat("#eceae2", rough=0.35, coat=0.3),
                        0.008,
                    )
            elif kind == 4:
                ball(
                    (x, y, z + 0.1),
                    (0.11, 0.1, 0.1),
                    mat(rng.choice(("#d8453a", "#e8e6e0", "#4a7fc0")), rough=0.35, coat=0.2, bump=0.5, bump_scale=14),
                    3,
                    0.12,
                    rng.randrange(99),
                )
            elif kind == 5:
                for k in range(3):
                    bottle(
                        x - 0.075 + k * 0.075,
                        y + rng.uniform(-0.02, 0.05),
                        z,
                        rng.choice(("#2a1a10", "#c98a2c", "#a8200f", "#e9dcc0")),
                        0.24,
                        0.033,
                    )
            else:
                tub(x, y, z, 0.1, 0.2, plastic(tone), mat("#efe9da", rough=0.8))
            x += rng.uniform(0.24, 0.32)


def menu_photo(stall: Stall, dish: str, index: int) -> str:
    """A menu card: the dish's own render on the stall's colours with its name and number."""
    label = MENU_NAMES.get(dish, dish.replace("-", " ").title())
    main, second, accent = stall.colours
    light = second if luminance(second) > luminance(main) else main
    dark = main if light == second else second
    if luminance(light) < 0.5:
        light = "#f6efdf"
    parts = [
        ("rect", (0, 0, 1, 0.75), light),
        ("oval", (0.04, 0.04, 0.96, 0.74), mix(light, accent, 0.35)),
        ("image", (0.07, 0.03, 0.93, 0.74), food.photo_of(dish)),
        ("rect", (0, 0.75, 1, 1), dark if luminance(dark) < 0.4 else "#2a211c"),
        ("line-text", (0.5, 0.875), label, "Inter-Bold", "#fffaf0", 35),
        ("oval", (0.03, 0.03, 0.2, 0.2), "#d6281b"),
        ("text", (0.075, 0.06, 0.155, 0.17), str(index + 1), "Inter-ExtraBold", "#ffffff"),
    ]
    return signage.panel(f"menu-{stall.id}-{index}", 300, 260, light, parts)


def luminance(colour: str) -> float:
    """Perceived brightness of a hex colour, 0 to 1."""
    r, g, b = (int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.3 * r + 0.59 * g + 0.11 * b


def mix(a: str, b: str, share: float) -> str:
    """Blend two hex colours."""
    return "#" + "".join(
        f"{round(int(a[i : i + 2], 16) * (1 - share) + int(b[i : i + 2], 16) * share):02x}" for i in (1, 3, 5)
    )


def sign_art(stall: Stall, w: float, is_flat: bool = False) -> str:
    """The lightbox sign: name, what it sells, unit number and food photographs."""
    main, second, accent = stall.colours
    back, ink = (main, second)
    if abs(luminance(back) - luminance(ink)) < 0.3:
        ink = "#fffaf0" if luminance(back) < 0.55 else "#2a211c"
    high, wide = 300, round(300 * w / 0.62)
    a = wide / high
    side = 0.92 / a
    inset = side + 0.35 / a
    plate = 0.62 / a
    parts = [
        # Light falls off towards the ends of the tubes behind the acrylic.
        ("rect", (0, 0, 1, 0.13), mix(back, "#000000", 0.07)),
        ("rect", (0, 0.9, 1, 1), mix(back, "#000000", 0.1)),
        ("oval", (0.02 / a * 2, 0.06, 0.02 / a * 2 + side, 0.94), mix(back, "#ffffff", 0.55)),
        ("image", (0.02 / a * 2, 0.05, 0.02 / a * 2 + side, 0.95), food.photo_of(stall.dishes[0])),
        ("oval", (1 - 0.02 / a * 2 - side, 0.06, 1 - 0.02 / a * 2, 0.94), mix(back, "#ffffff", 0.55)),
        ("image", (1 - 0.02 / a * 2 - side, 0.05, 1 - 0.02 / a * 2, 0.95), food.photo_of(stall.dishes[1])),
        ("text", (inset - 0.2 / a, 0.1, 1 - inset + 0.2 / a, 0.62), stall.name.upper(), "Inter-Black", ink),
        (
            "rect",
            (inset - 0.16 / a, 0.7, 1 - inset - plate + 0.1 / a, 0.93),
            accent if luminance(accent) < 0.62 or luminance(back) < 0.5 else "#2a211c",
            0.03,
        ),
        (
            "text",
            (inset - 0.1 / a, 0.735, 1 - inset - plate + 0.04 / a, 0.895),
            stall.line,
            "Inter-Bold",
            "#2a211c" if luminance(accent) > 0.55 and luminance(back) < 0.5 else "#fffaf0",
        ),
        ("rect", (1 - inset - plate + 0.16 / a, 0.7, 1 - inset + 0.16 / a, 0.93), "#fdfbf4", 0.03),
        (
            "text",
            (1 - inset - plate + 0.18 / a, 0.725, 1 - inset + 0.14 / a, 0.905),
            stall.unit,
            "Inter-ExtraBold",
            "#23211f",
        ),
    ]
    return signage.panel(
        f"sign-{stall.id}-{wide}{'-flat' if is_flat else ''}",
        wide,
        high,
        back,
        parts,
        border=mix(back, "#000000", 0.2),
        edge=6,
    )


def lightbox(stall: Stall, w: float, at: tuple[float, float, float], lean: float, high: float = 0.62) -> None:
    """A sign box, leaning back by ``lean`` radians from upright."""

    def build() -> None:
        """Model the box, its metal rim, the lit face and the strip lamp below."""
        slab(-w / 2 - 0.02, w / 2 + 0.02, 0.004, 0.12, -0.02, high + 0.02, mat("#2c2f31", rough=0.5, metal=0.4), 0.012)
        # The brushed extrusion that holds the acrylic, standing proud of it.
        rim = mat("#bfc4c6", rough=0.38, metal=0.85)
        for z0, z1 in ((-0.024, 0.004), (high - 0.004, high + 0.024)):
            slab(-w / 2 - 0.026, w / 2 + 0.026, -0.018, 0.02, z0, z1, rim, 0.003)
        for x0 in (-w / 2 - 0.026, w / 2 - 0.004):
            slab(x0, x0 + 0.03, -0.018, 0.02, -0.024, high + 0.024, rim, 0.003)
        face = poster((0, 0, high / 2), w, high, image_mat(sign_art(stall, w), emit=0.42, rough=0.25))
        face["glow"] = 1
        # The strip lamp under the sign, which lights the counter.
        lamp = slab(-w / 2 + 0.1, w / 2 - 0.1, -0.035, -0.012, -0.055, -0.03, mat("#fff4dc", emit=3.5), 0.004)
        lamp["glow"] = 1

    group(build, at, tilt=(-lean, 0))


def tile_wall(x0: float, x1: float, y0: float, y1: float, z1: float, tone: str = "#eef0ec") -> None:
    """A thin partition in white square tile with a steel cap."""
    slab(x0, x1, y0, y1, 0, z1, tiles(tone, "#b9beb9", size=0.15, gap=0.05, rough=0.25), 0.004)
    band = tiles("#2f7a56", "#b9beb9", size=0.15, gap=0.05, rough=0.22)
    slab(x0 - 0.002, x1 + 0.002, y0 - 0.002, y1 + 0.002, z1 - 0.16, z1 - 0.01, band, 0.002)
    slab(x0 - 0.006, x1 + 0.006, y0 - 0.006, y1 + 0.006, z1, z1 + 0.022, steel(0.3), 0.004)


def kitchen(stall: Stall) -> None:
    """Everything inside, facing south."""
    w, d = stall.width, stall.depth
    counter(stall, w, d)
    sx = stall.service_x
    y = -d / 2 + 0.03 + COUNTER_DEEP / 2
    # The longer free stretch of counter carries the display case, the shorter one the till.
    room = w / 2 - 0.12
    left, right = (-room, sx - 0.98), (sx + 0.98, room)
    if w == 3:
        left, right = (-room, -0.92), (0.92, room)
        till, case = left, right
    else:
        till, case = (left, right) if right[1] - right[0] > left[1] - left[0] else (right, left)
    stall.case(case[0], case[1], y)
    tx = (till[0] + till[1]) / 2
    till_corner(stall, tx, y)
    stall.bench(d / 2 - 0.42)
    # Things on the floor behind the counter, clear of where the stallholder works.
    if d == 3:
        far = -1 if sx >= 0 else 1
        fx = far * (w / 2 - 0.36)
        rack(fx, 0.02)
        gas_cylinders(-far * (w / 2 - 0.24), 0.12)
        anti_slip_mat(sx, -0.62)
        floor_clutter(stall, far)
        if w == 5:
            mx = far * 0.95
            chest_freezer(mx, 0.06)


def anti_slip_mat(x: float, y: float) -> None:
    """The pierced rubber mat a cook stands on."""
    rubber = mat("#6b2f26", rough=0.92, bump=0.3, bump_scale=60)
    slab(x - 0.5, x + 0.5, y - 0.24, y + 0.24, 0.022, 0.034, rubber, 0.004)
    hole = mat("#3a201b", rough=1.0)
    for i in range(12):
        for j in range(5):
            cylinder((x - 0.44 + i * 0.08, y - 0.17 + j * 0.085, 0.033), 0.024, 0.0022, hole, sides=12)


def till_corner(stall: Stall, x: float, y: float) -> None:
    """Where a guest pays: a payment code on a stand, a tin of change, cutlery and sauces."""
    rng = random.Random(sum(map(ord, stall.id)))
    qr = signage.payment_code(rng.randrange(999))
    group(
        lambda: (
            slab(-0.06, 0.06, -0.03, 0.03, 0, 0.012, plastic("#e9ecec"), 0.003),
            poster((0, -0.004, 0.105), 0.125, 0.19, image_mat(qr, rough=0.2)),
        ),
        (x - 0.16, y - 0.1, COUNTER_Z),
        0.12,
        tilt=(-0.42, 0),
    )
    chopsticks(x - 0.02, y + 0.12, COUNTER_Z, 16, 2)
    if rng.random() < 0.5:
        tub(x + 0.12, y + 0.13, COUNTER_Z, 0.055, 0.1, steel(), mat("#e8e2d2", rough=0.6))
    else:
        for k in range(3):
            bottle(
                x + 0.09 + k * 0.065,
                y + 0.13 - 0.02 * k,
                COUNTER_Z,
                ("#a8200f", "#2a1a10", "#3f7a2c")[k],
                0.17,
                0.027,
                ("#2f8a4a", "#d8301c", "#f2f1ec")[k],
            )
    kind = rng.randrange(3)
    if kind == 0:
        # A biscuit tin kept for change, notes folded in it.
        tub(
            x + 0.08,
            y - 0.1,
            COUNTER_Z,
            0.085,
            0.075,
            mat("#b9a06a", rough=0.3, metal=0.8),
            mat("#8fa9b8", rough=0.8, bump=0.6, bump_scale=40),
        )
    elif kind == 1:
        slab(
            x - 0.02,
            x + 0.17,
            y - 0.17,
            y - 0.03,
            COUNTER_Z,
            COUNTER_Z + 0.02,
            mat("#8f979a", rough=0.4, metal=0.6),
            0.006,
        )
        for k in range(9):
            cylinder(
                (x + rng.uniform(0.01, 0.14), y + rng.uniform(-0.15, -0.05), COUNTER_Z + 0.02 + 0.003 * (k % 3)),
                0.011,
                0.003,
                mat("#c9b27a" if k % 3 else "#c4c8ca", rough=0.3, metal=0.9),
                sides=14,
            )
    else:
        slab(x, x + 0.12, y - 0.17, y + 0.0, COUNTER_Z, COUNTER_Z + 0.016, plastic("#35383a"), 0.006)
        for k in range(12):
            slab(
                x + 0.014 + (k % 4) * 0.026,
                x + 0.033 + (k % 4) * 0.026,
                y - 0.158 + (k // 4) * 0.03,
                y - 0.136 + (k // 4) * 0.03,
                COUNTER_Z + 0.016,
                COUNTER_Z + 0.021,
                plastic("#d9dcdc" if k else "#d8622c"),
                0.002,
            )
        slab(
            x + 0.014,
            x + 0.106,
            y - 0.05,
            y - 0.015,
            COUNTER_Z + 0.016,
            COUNTER_Z + 0.019,
            mat("#8fa08a", rough=0.2),
            0,
        )
    # A roll of plastic bags and a cloth by the wall.
    if rng.random() < 0.6:
        ball(
            (x + 0.2, y + 0.02, COUNTER_Z + 0.012),
            (0.075, 0.05, 0.014),
            mat(rng.choice(("#e8e6e0", "#8fb3cf", "#e3b7a8")), rough=0.95, bump=0.8, bump_scale=16),
            3,
            0.3,
            5,
        )


def floor_clutter(stall: Stall, far: int) -> None:
    """What stands about on a kitchen floor by midday, against the back bench."""
    rng = random.Random(sum(map(ord, stall.id)) * 7)
    kinds = ["veg", "boxes", "tins", "pail", "stool", "bag", "crates"]
    rng.shuffle(kinds)
    free = [-stall.width / 2 + 0.62 + i * 0.52 for i in range(int((stall.width - 1.2) / 0.52) + 1)]
    y = stall.depth / 2 - 0.86
    for x, kind in zip(free, kinds, strict=False):
        if rng.random() < 0.2:
            continue
        if kind == "veg":
            model("plastic_crate_02", (x, y, 0.022), 0.2, turn=rng.uniform(-0.1, 0.1))
            for k in range(7):
                food.greens(
                    x - 0.12 + (k % 4) * 0.08,
                    y - 0.06 + (k // 4) * 0.12,
                    0.2,
                    7,
                    0.1,
                    k,
                    rng.choice(("#4f9a3a", "#6fae4a", "#3f8a34")),
                )
        elif kind == "boxes":
            model("cardboard_box_01", (x, y, 0.022), 0.26, turn=rng.uniform(-0.2, 0.2))
        elif kind == "tins":
            # Eighteen-litre cooking-oil tins.
            for k in range(2):
                tin = mat(("#d9a62b", "#c8cccd")[k], rough=0.3, metal=0.75, vary=0.1)
                slab(x - 0.17 + k * 0.18, x - 0.01 + k * 0.18, y - 0.08, y + 0.08, 0.022, 0.32, tin, 0.008)
                slab(
                    x - 0.165 + k * 0.18,
                    x - 0.015 + k * 0.18,
                    y - 0.0825,
                    y - 0.08,
                    0.09,
                    0.25,
                    mat(("#b3261a", "#2f8a4a")[k], rough=0.4),
                    0,
                )
                tube(
                    [(x - 0.12 + k * 0.18, y, 0.32), (x - 0.09 + k * 0.18, y, 0.35), (x - 0.06 + k * 0.18, y, 0.32)],
                    0.005,
                    chrome(),
                )
        elif kind == "pail":
            tub(
                x,
                y,
                0.022,
                0.13,
                0.24,
                plastic(rng.choice(("#c0341f", "#2f6db0"))),
                mat("#c9d4d2", rough=0.12, coat=0.8),
            )
        elif kind == "stool":
            model("plastic_monobloc_chair_01", (x, y - 0.02, 0.022), 0.72, turn=rng.uniform(-0.4, 0.4))
        elif kind == "bag":
            for k in range(2):
                slab(
                    x - 0.17,
                    x + 0.17,
                    y - 0.12,
                    y + 0.12,
                    0.022 + k * 0.1,
                    0.122 + k * 0.1,
                    mat("#f0ece0", rough=0.6, bump=0.4, bump_scale=30, vary=0.06),
                    0.045,
                )
                slab(
                    x - 0.09,
                    x + 0.09,
                    y - 0.07,
                    y + 0.07,
                    0.122 + k * 0.1,
                    0.124 + k * 0.1,
                    mat(("#c0341f", "#2f7a56")[k], rough=0.6),
                    0,
                )
        else:
            for k in range(2):
                model("plastic_crate_03", (x, y, 0.022 + k * 0.17), 0.19, turn=0.04 * k)
    # A drain channel along the counter and a broom in the corner.
    slab(
        -stall.width / 2 + 0.3,
        stall.width / 2 - 0.3,
        -0.33,
        -0.25,
        0.021,
        0.0235,
        mat("#4d4a47", rough=0.6, metal=0.6),
        0,
    )
    model("plastic_broom", (-far * (stall.width / 2 - 0.36), stall.depth / 2 - 0.98, 0.022), 0.95, turn=math.pi / 2)


def rack(x: float, y: float) -> None:
    """A wire rack of dry goods against a side wall."""
    for px in (-0.2, 0.2):
        for py in (-0.3, 0.3):
            cylinder((x + px, y + py, 0), 0.012, 1.0, chrome(), sides=12)
    rng = random.Random(int(x * 10) + 7)
    for level, z in enumerate((0.12, 0.44, 0.76)):
        slab(x - 0.21, x + 0.21, y - 0.31, y + 0.31, z, z + 0.014, steel(0.35), 0.003)
        for k in range(4):
            tone = rng.choice(("#c0341f", "#e8b23a", "#2f6db0", "#efe6d2", "#3a8a4a", "#b5803f"))
            bx, by = x - 0.095 + (k % 2) * 0.19, y - 0.15 + (k // 2) * 0.29
            if (level + k) % 3 == 0:
                cylinder((bx, by, z + 0.014), 0.075, 0.17, mat(tone, rough=0.3, coat=0.4), bevel=0.008, sides=24)
                cylinder((bx, by, z + 0.184), 0.077, 0.016, plastic("#efe9da"), sides=24)
            elif (level + k) % 3 == 1:
                slab(
                    bx - 0.085, bx + 0.085, by - 0.12, by + 0.12, z + 0.014, z + 0.19, mat("#b98d5a", rough=0.85), 0.006
                )
                slab(bx - 0.02, bx + 0.02, by - 0.121, by + 0.121, z + 0.014, z + 0.192, mat("#d9c49a", rough=0.5), 0)
            else:
                ball(
                    (bx, by, z + 0.09),
                    (0.085, 0.115, 0.085),
                    mat("#efe8d6", rough=0.85, bump=0.4, bump_scale=60),
                    3,
                    0.05,
                    k,
                )


def gas_cylinders(x: float, y: float) -> None:
    """Two squat cooking-gas cylinders."""
    for k in range(2):
        cy = y + k * 0.32 - 0.1
        grey = mat("#5f8f6a" if k else "#8b9094", rough=0.45, coat=0.2)
        cylinder((x, cy, 0.02), 0.13, 0.42, grey, bevel=0.05)
        ring = lathe([(0.075, 0.42), (0.085, 0.42), (0.085, 0.52), (0.075, 0.52), (0.075, 0.42)], grey, sides=28)
        ring.location = (x, cy, 0.02)
        cylinder((x, cy, 0.44), 0.024, 0.06, mat("#b9933a", rough=0.3, metal=0.9), sides=16)


def chest_freezer(x: float, y: float) -> None:
    """A chest freezer with a stack of trays on its lid."""
    slab(x - 0.42, x + 0.42, y - 0.27, y + 0.27, 0.03, 0.8, mat("#eceeee", rough=0.3, coat=0.3), 0.02)
    slab(x - 0.43, x + 0.43, y - 0.285, y + 0.28, 0.8, 0.85, mat("#dfe3e4", rough=0.25, coat=0.4), 0.018)
    box((x, y - 0.29, 0.78), (0.14, 0.02, 0.03), chrome(), 0.006)
    tray_stack(x - 0.15, y, 0.85, 7)
    slab(x + 0.12, x + 0.36, y - 0.15, y + 0.16, 0.85, 1.0, plastic("#2f6db0"), 0.012)
    for k in range(6):
        ball(
            (x + 0.17 + (k % 3) * 0.07, y - 0.08 + (k // 3) * 0.14, 1.0),
            0.038,
            mat(("#d8301c", "#5f9d3a", "#e8b23a")[k % 3], rough=0.3, coat=0.4),
            2,
        )


def shell(stall: Stall, side: str) -> None:
    """Floor, walls and sign for one rotation."""
    w, d = (stall.width, stall.depth) if side in ("south", "north") else (stall.depth, stall.width)
    main, second, _ = stall.colours
    hw, hd = w / 2 - 0.02, d / 2 - 0.02
    slab(
        -hw,
        hw,
        -hd,
        hd,
        0,
        0.022,
        tiles("#8f7f72", "#6a6058", size=0.2, gap=0.035, rough=0.34, second="#84756a"),
        0.004,
    )
    skirt = main if luminance(main) < luminance(second) else second
    inner = "#eef0ec"
    if side == "north":
        # Seen from behind: a low rear wall carries the sign.
        slab(-hw, hw, -hd, -hd + 0.07, 0, 0.8, mat(skirt, rough=0.5, vary=0.05), 0.006)
        slab(-hw - 0.01, hw + 0.01, -hd - 0.01, -hd + 0.08, 0.8, 0.825, steel(0.3), 0.004)
        lightbox(stall, w - 0.5, (0, -hd - 0.03, 0.12), 0.0)
        for s in (-1, 1):
            tile_wall(s * hw - 0.035 if s > 0 else -hw, hw if s > 0 else -hw + 0.035, -hd + 0.07, hd - 0.62, 0.8, inner)
        return
    tile_wall(-hw, hw, hd - 0.05, hd, WALL_Z, inner)
    lightbox(stall, w - 0.12, (0, hd - 0.36, WALL_Z + 0.03), 0.72)
    if side == "south":
        for s in (-1, 1):
            tile_wall(hw - 0.04 if s > 0 else -hw, hw if s > 0 else -hw + 0.04, -hd + 0.62, hd - 0.05, 0.98, inner)
        return
    back = 1 if side == "west" else -1
    tile_wall(hw - 0.05 if back > 0 else -hw, hw if back > 0 else -hw + 0.05, -hd, hd - 0.05, 0.98, inner)
    slab(-hw, hw, -hd, -hd + 0.05, 0, 0.6, mat(skirt, rough=0.5, vary=0.05), 0.006)
    slab(-hw - 0.006, hw + 0.006, -hd - 0.008, -hd + 0.058, 0.6, 0.622, steel(0.3), 0.004)


def shutter(stall: Stall) -> None:
    """The roller shutter of a stall that is not trading, drawn over the counter."""
    w, d = stall.width, stall.depth
    y = -d / 2 + 0.02
    metal = mat("#a9afb1", rough=0.45, metal=0.5, vary=0.08)
    slab(-w / 2 + 0.04, w / 2 - 0.04, y + 0.01, y + 0.05, 0.02, 1.02, metal, 0)
    for i in range(12):
        cylinder_bar = tube(
            [(-w / 2 + 0.05, y + 0.012, 0.06 + i * 0.082), (w / 2 - 0.05, y + 0.012, 0.06 + i * 0.082)],
            0.03,
            metal,
            is_smooth=False,
        )
        cylinder_bar.scale = (1, 0.5, 1)
    slab(-w / 2 + 0.03, w / 2 - 0.03, y - 0.015, y + 0.07, 0.0, 0.05, mat("#3a3d3f", rough=0.5, metal=0.5), 0.006)
    # Everything behind is under a dust sheet of corrugated awning cloth.
    cloth = mat(mix(stall.colours[0], "#8a8a86", 0.55), rough=0.85, vary=0.08, bump=0.15)
    slab(-w / 2 + 0.05, w / 2 - 0.05, y + 0.05, d / 2 - 0.4, 0.98, 1.02, cloth, 0.01)
    for i in range(int(w * 3.2)):
        x = -w / 2 + 0.16 + i * 0.31
        tube([(x, y + 0.06, 1.022), (x, d / 2 - 0.42, 1.022)], 0.012, cloth, is_smooth=False)
    art = signage.panel(
        "closed",
        300,
        150,
        "#fff8e8",
        [("text", (0.08, 0.12, 0.92, 0.88), "CLOSED", "Inter-Black", "#b3261a")],
        border="#b3261a",
        edge=10,
    )
    poster((stall.service_x, y - 0.022, 0.62), 0.46, 0.23, image_mat(art))


def vendor_at(stall: Stall, side: str) -> tuple[float, float]:
    """The stallholder's feet for a rotation, from the centre of the turned footprint."""
    x, y = stall.service_x, -stall.depth / 2 + 0.03 + COUNTER_DEEP + VENDOR_BACK
    return turned(x, y, side)


def slots_at(stall: Stall, side: str) -> list[tuple[float, float]]:
    """Where served dishes stand on the counter."""
    y = -stall.depth / 2 + 0.03 + COUNTER_DEEP * 0.36
    step = SLOT_STEP if stall.width > 3 else 0.33
    return [turned(stall.service_x + (i - (SLOTS - 1) / 2) * step, y, side) for i in range(SLOTS)]


def turned(x: float, y: float, side: str) -> tuple[float, float]:
    """Turn a point clockwise, as rotating a stall in the game does."""
    return {"south": (x, y), "west": (y, -x), "north": (-x, -y), "east": (-y, x)}[side]


def build_stall(stall: Stall, side: str, is_open: bool = True) -> None:
    """Build one stall for one rotation, centred on its turned footprint."""
    shell(stall, side)
    turn = -SIDES.index(side) * math.pi / 2

    def inside() -> None:
        """Model the kitchen, or the closed shutter, facing south."""
        if is_open:
            kitchen(stall)
        else:
            counter(stall, stall.width, stall.depth)
            shutter(stall)

    group(inside, turn=turn)


# --------------------------------------------------------------------------- the eighteen


def bird_case(birds: Sequence[str]) -> CounterBuild:
    """A glass case of hanging roast birds over a chopping block."""

    def build(x0: float, x1: float, y: float) -> None:
        """Model the case, its rail and the hanging meat to fit the counter."""
        glass_case(x0, x1, y + 0.02, COUNTER_Z, 0.62, 0.42)
        gn_tray((x0 + x1) / 2, y + 0.02, COUNTER_Z + 0.03, x1 - x0 - 0.06, 0.34)
        n = max(4, int((x1 - x0) / 0.165))
        rail = COUNTER_Z + 0.56
        tube([(x0 + 0.02, y, rail), (x1 - 0.02, y, rail)], 0.009, chrome(), is_smooth=False)
        for i in range(n):
            x = x0 + (x1 - x0) * (i + 0.5) / n
            kind = birds[i % len(birds)]
            if kind == "pork":
                for dx in (-0.04, 0.03):
                    tube([(x + dx, y, rail + 0.015), (x + dx, y - 0.014, rail - 0.03)], 0.005, chrome())
                    char_siew_strip(x + dx, y, rail - 0.03)
            elif kind == "white":
                roast_bird(x, y, rail - 0.02, "#efd9a6", "#d9b56a", 1.12)
            elif kind == "duck":
                roast_bird(x, y, rail - 0.02, "#8a3a12", "#4a1a08", 1.1, True)
            else:
                roast_bird(x, y, rail - 0.02, "#b8601a", "#742c0a", 1.12)
        # Drips and a few chopped pieces in the tray under them.
        food.lumps(
            food.flat((x0 + x1) / 2, y, COUNTER_Z + 0.05, (x1 - x0) * 0.32, 0.09, 9, 4),
            food.mat("#a8541c", rough=0.25, coat=0.7, vary=0.5, vary_scale=30),
            0.024,
            4,
            0.2,
        )

    return build


def tray_case(dishes: list[tuple[str, str]], rows: int = 2) -> CounterBuild:
    """A glass case of cooked dishes in trays."""

    def build(x0: float, x1: float, y: float) -> None:
        """Model the case and its trays to fit the counter."""
        glass_case(x0, x1, y + 0.02, COUNTER_Z, 0.36, 0.46)
        display_trays(x0 + 0.03, x1 - 0.03, y + 0.02, COUNTER_Z + 0.03, dishes, rows)

    return build


MENU_NAMES = {
    "soya-tofu-rice": "Vegetarian Rice",
    "poached-chicken-rice": "Chicken Rice",
    "roast-chicken-rice": "Roast Chicken",
    "nasi-padang": "Nasi Padang",
    "nyonya-laksa": "Laksa",
    "ayam-buah-keluak": "Ayam Pongteh",
    "teochew-fish-dumpling-soup": "Tang Hoon Soup",
    "sliced-fish-soup": "Fish Bee Hoon",
    "har-gow": "Dumpling Soup",
    "chicken-satay-set": "Chicken Satay",
    "beef-satay-set": "Beef Satay",
    "mutton-satay-set": "Mutton Satay",
    "bbq-chicken-wings": "BBQ Wings",
    "sambal-grilled-squid": "Sotong",
    "masala-thosai": "Thosai",
    "vadai-set": "Vadai",
    "nasi-briyani": "Briyani",
    "roti-prata": "Prata",
    "mee-goreng-mamak": "Mee Goreng",
    "chicken-murtabak": "Murtabak",
    "hokkien-prawn-mee": "Hokkien Mee",
    "fried-carrot-cake": "Carrot Cake",
    "tau-huay": "Tau Huay",
    "soya-bean-milk": "Soya Milk",
    "barley-drink": "Barley",
    "century-egg-porridge": "Century Egg",
    "minced-pork-porridge": "Pork Porridge",
    "watercress-pork-rib-soup": "Watercress Soup",
    "claypot-chicken-rice": "Claypot Rice",
    "aglio-olio": "Aglio Olio",
    "spaghetti-bolognese": "Bolognese",
    "black-pepper-steak": "Pepper Steak",
    "black-sesame-paste": "Sesame Paste",
}


def sunrise_roost_bench(y: float) -> None:
    """Rice cookers, chicken stock, a chopping block and plates."""
    bench_top(3.7, y)
    rice_cooker(-1.5, y, BENCH_Z)
    rice_cooker(-1.1, y, BENCH_Z, True)
    pot(-0.62, y, BENCH_Z, 0.17, 0.2, "#e6d39a")
    ladle(-0.6, y, 1.05)
    chopping_block(-0.05, y - 0.02, BENCH_Z)
    shelf_ware(0.4, y, BENCH_Z)
    sink(1.45, y)


def coconut_lime_bench(y: float) -> None:
    """Three pots of curry and gravy, plates and two rice cookers."""
    bench_top(3.7, y)
    pot(-1.5, y, BENCH_Z, 0.17, 0.2, "#c8641a")
    ladle(-1.48, y, 1.05)
    pot(-1.08, y, BENCH_Z, 0.16, 0.18, "#d9a52e")
    pot(-0.68, y, BENCH_Z, 0.15, 0.16, "#a8601c")
    sink(-0.15, y)
    shelf_ware(0.35, y, BENCH_Z, 2, ("#5fb36a", "#f2f1ec"))
    rice_cooker(1.2, y, BENCH_Z, True)
    rice_cooker(1.6, y, BENCH_Z)


def kopi_canopy_case(x0: float, x1: float, y: float) -> None:
    """Cups upside down on a tray, with jars of kaya and condensed milk before them."""
    kopi_cups(x0, x1, y + 0.1, COUNTER_Z)
    topping_jars(x0, x1, y - 0.1, COUNTER_Z, ("#6b7a2c", "#e8c98a", "#c98a3a"))


def kopi_canopy_bench(y: float) -> None:
    """The coffee corner, glasses, cans of evaporated milk and a drinks fridge."""
    bench_top(2.0, y)
    coffee_station(-0.72, y)
    bowl_stack(0.42, y, BENCH_Z, 6)
    bottle(0.62, y, BENCH_Z, "#e9dcc0", 0.2, 0.045)
    bottle(0.74, y, BENCH_Z, "#e9dcc0", 0.2, 0.045)
    fridge(1.15, y)


def cinder_wok_bench(y: float) -> None:
    """Two woks of noodles over flames, then sauces and plates on a side bench."""
    range_top(-1.05, y, 1.4, 0.58, 2)
    wok(-1.4, y - 0.02, 0.93, fill=lambda: food.noodles(0, 0, 0, 0.1, 0.1, 0.02, "#5a2f14", 40, 0.003))
    wok(-0.7, y - 0.02, 0.93, fill=lambda: food.noodles(0, 0, 0, 0.1, 0.1, 0.02, "#efc96a", 40, 0.002))

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.1, 0)
        sambal_row(-0.95, 0.12, BENCH_Z)
        sambal_row(-0.95, -0.08, BENCH_Z, ("#efe6d0", "#d9a24a", "#4f9a3a", "#c98a2c"))
        shelf_ware(-0.32, 0, BENCH_Z, 3, ("#e79fb0", "#3f9a4c"))
        sink(0.72, 0)

    group(side_bench, (0.78, y, 0))


def mee_pok_junction_bench(y: float) -> None:
    """Two noodle boilers, then sauces, bowls and soup on a side bench."""
    noodle_boiler(-1.5, y)
    noodle_boiler(-0.82, y)

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.2, 0)
        sambal_row(-0.98, 0.1, BENCH_Z, ("#a8200f", "#3a1a0a", "#c98a2c", "#efe6d0"))
        sambal_row(-0.98, -0.1, BENCH_Z, ("#4f9a3a", "#d9b98a", "#8a4a18", "#1c1009"))
        bowl_stack(-0.4, 0.06, BENCH_Z, 9, 0.095, "#e4601c")
        bowl_stack(-0.18, 0.06, BENCH_Z, 7, 0.095, "#e4601c")
        bowl_stack(0.04, 0.06, BENCH_Z, 9, 0.095, "#e4601c")
        pot(0.38, 0, BENCH_Z, 0.17, 0.2, "#d9c08a")
        sink(0.88, 0)

    group(side_bench, (0.78, y, 0))


def tiffin_lantern_bench(y: float) -> None:
    """Prata on the griddle, then balls of dough and curries on a side bench."""
    griddle(-1.35, y, 0.95)
    for i in range(6):
        group(
            partial(food.flatbread, 0, 0, 0, 0.062, seed=i),
            (-1.63 + i % 3 * 0.28, y - 0.13 + i // 3 * 0.25, 0.887),
            i,
            1.7,
        )

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.6, 0)
        slab(-1.2, -0.62, -0.2, 0.2, BENCH_Z, 0.892, mat("#e9e6dc", rough=0.2, coat=0.6), 0.004)
        for i in range(8):
            ball(
                (-1.1 + i % 4 * 0.13, -0.09 + i // 4 * 0.16, 0.92),
                (0.05, 0.05, 0.034),
                mat("#f1e3c0", rough=0.4, coat=0.4),
                3,
            )
        pot(-0.35, 0, BENCH_Z, 0.17, 0.2, "#a8481a")
        pot(0.04, 0, BENCH_Z, 0.17, 0.2, "#c8781f")
        pot(0.44, 0, BENCH_Z, 0.18, 0.18, lid=True)
        sink(0.98, 0)

    group(side_bench, (0.52, y, 0))


def sweet_monsoon_case(x0: float, x1: float, y: float) -> None:
    """The ice shaver, where customers can watch it."""
    ice_shaver((x0 + x1) / 2, y + 0.02, COUNTER_Z)


def sweet_monsoon_bench(y: float) -> None:
    """Jars of toppings, beancurd and black rice."""
    bench_top(2.7, y)
    topping_jars(
        -1.25,
        0.05,
        y + 0.06,
        BENCH_Z,
        ("#3f9a3a", "#7a2a22", "#f4cf3e", "#d8263a", "#1c1512", "#e8b9c4", "#e2c193", "#a7cf8a"),
    )
    pot(0.26, y, BENCH_Z, 0.14, 0.18, "#fbf6e8")
    pot(0.6, y, BENCH_Z, 0.14, 0.18, "#2a0f1c")
    sink(1.08, y)


def satay_meridian_bench(y: float) -> None:
    """Trays of raw satay, peanut sauce, a chopping block and pressed rice."""
    bench_top(4.7, y)
    satay_trays(-1.95, y, BENCH_Z)
    pot(-0.75, y, BENCH_Z, 0.18, 0.2, "#a8642a")
    ladle(-0.73, y, 1.05)
    pot(-0.33, y, BENCH_Z, 0.16, 0.18, "#8a3f16")
    chopping_block(0.12, y, BENCH_Z)
    shelf_ware(0.5, y + 0.02, BENCH_Z, 5)
    rice_cooker(1.22, y, BENCH_Z)
    sink(1.85, y)


def pick_and_mix_bench(y: float) -> None:
    """A noodle boiler, then two soups, rice and bowls on a side bench."""
    noodle_boiler(-1.5, y)

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.9, 0)
        pot(-1.2, 0, BENCH_Z, 0.17, 0.2, "#d9c89a")
        ladle(-1.18, 0, 1.05)
        pot(-0.8, 0, BENCH_Z, 0.16, 0.18, "#c8641a")
        rice_cooker(-0.38, 0, BENCH_Z, True)
        shelf_ware(0.02, 0.02, BENCH_Z, 6, ("#f3c22e", "#f2f1ec"))
        sink(0.98, 0)

    group(side_bench, (0.42, y, 0))


def jade_ladle_bench(y: float) -> None:
    """Pots of congee, toppings and stacks of bowls."""
    bench_top(3.7, y)
    pot(-1.5, y, BENCH_Z, 0.19, 0.22, "#f4efe0")
    ladle(-1.48, y, 1.06)
    pot(-1.05, y, BENCH_Z, 0.19, 0.22, "#f4efe0")
    pot(-0.62, y, BENCH_Z, 0.15, 0.16, lid=True)
    sambal_row(-0.25, y + 0.1, BENCH_Z, ("#4f9a3a", "#b36b25", "#3a1a0a", "#efe6d0"))
    bowl_stack(0.42, y, BENCH_Z, 9, 0.095, "#eef1f2")
    bowl_stack(0.66, y, BENCH_Z, 8, 0.095, "#eef1f2")
    bowl_stack(0.9, y, BENCH_Z, 9, 0.095, "#eef1f2")
    sink(1.42, y)


def tamarind_leaf_bench(y: float) -> None:
    """Two thosai on the griddle, then sambar, chutneys and steel plates on a side bench."""
    griddle(-1.3, y, 1.05)
    group(lambda: food.fillet(0, 0, 0, 0.2, 0.17, 0.004, "#e6bd76", "#b06f28", 0, 3), (-1.52, y - 0.02, 0.888))
    group(lambda: food.fillet(0, 0, 0, 0.2, 0.17, 0.004, "#e6bd76", "#b06f28", 0.5, 5), (-1.06, y - 0.02, 0.888))

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.5, 0)
        pot(-1.0, 0, BENCH_Z, 0.17, 0.2, "#c8781f", body=mat("#b98a3a", rough=0.3, metal=0.9))
        pot(-0.6, 0, BENCH_Z, 0.15, 0.24, lid=True)
        sambal_row(-0.3, 0.05, BENCH_Z, ("#f1ede0", "#b8371c", "#c06a22"))
        plate_stack(0.18, 0, BENCH_Z, 14, 0.12, "#c9ccce")
        plate_stack(0.44, 0, BENCH_Z, 11, 0.12, "#c9ccce")
        sink(0.9, 0)

    group(side_bench, (0.58, y, 0))


def bamboo_basket_case(x0: float, x1: float, y: float) -> None:
    """Short stacks of steamers, each open at the top."""
    for i in range(int((x1 - x0) / 0.36)):
        bao_tray(
            x0 + 0.2 + i * 0.37,
            y,
            steamer_stack(x0 + 0.2 + i * 0.37, y, COUNTER_Z, 2 + i % 2),
            0.15,
            ("#fbf8f0", "#edc24a", "#fbf8f0")[i % 3],
        )


def bamboo_basket_bench(y: float) -> None:
    """Steamers over flames, then a board of fresh dumplings on a side bench."""
    range_top(-1.15, y, 1.3, 0.58, 2)
    steamer_stack(-1.47, y - 0.02, 0.93, 4, 0.19)
    bao_tray(-0.83, y - 0.02, steamer_stack(-0.83, y - 0.02, 0.93, 3, 0.19), 0.17)

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.3, 0)
        steamer_stack(-0.92, 0, BENCH_Z, 3, 0.16)
        slab(-0.65, -0.1, -0.2, 0.2, BENCH_Z, 0.9, wood("#d9b684", "#b98e58"), 0.004)
        for i in range(10):
            food.dumpling(-0.58 + i % 5 * 0.1, -0.1 + i // 5 * 0.13, 0.905, i, "#f3e6c8", 0.03)
        shelf_ware(0.1, 0, BENCH_Z, 7)
        sink(0.85, 0)

    group(side_bench, (0.7, y, 0))


def longan_moon_case(x0: float, x1: float, y: float) -> None:
    """Two stacks of dessert bowls."""
    bowl_stack((x0 + x1) / 2 - 0.1, y + 0.05, COUNTER_Z, 8, 0.08, "#f1efe6")
    bowl_stack((x0 + x1) / 2 + 0.1, y + 0.05, COUNTER_Z, 6, 0.08, "#f1efe6")


def longan_moon_bench(y: float) -> None:
    """Five pots of sweet soup, each with its ladle."""
    bench_top(2.7, y)
    for i, tone in enumerate(("#c98a3c", "#a58ab0", "#d9ab2e", "#5a5a24", "#17130f")):
        pot(-1.12 + i * 0.36, y, BENCH_Z, 0.155, 0.19, tone)
        ladle(-1.1 + i * 0.36, y, 1.04, turn=0.3 * i)
    sink(0.98, y)


def lesung_corner_case(x0: float, x1: float, y: float) -> None:
    """Fried chicken and its sides, with a mortar of sambal at the end."""
    tray_case([("lumps", "#c07a28"), ("cubes", "#c98f3f"), ("greens", "#8fc262"), ("lumps", "#a03e12")], 2)(
        x0 + 0.32, x1, y
    )
    mortar(x0 + 0.15, y, COUNTER_Z)


def lesung_corner_bench(y: float) -> None:
    """A fryer and a wok of fried rice, then a mortar, soup and rice on a side bench."""
    fryer(-1.55, y)
    range_top(-0.88, y, 0.72, 0.58, 1)
    wok(-0.88, y - 0.02, 0.93, fill=lambda: food.rice(0, 0, 0, 0.1, 0.1, 0.025, "#c98a48", count=260))

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.3, 0)
        mortar(-0.95, 0, BENCH_Z)
        pot(-0.62, 0, BENCH_Z, 0.15, 0.18, "#d39a2a")
        rice_cooker(-0.24, 0, BENCH_Z, True)
        shelf_ware(0.12, 0.02, BENCH_Z, 8)
        sink(0.88, 0)

    group(side_bench, (0.7, y, 0))


def straits_hearth_bench(y: float) -> None:
    """Laksa, enamel pots of Peranakan braises, clay pots and a tiffin carrier."""
    bench_top(4.7, y)
    pot(-1.95, y, BENCH_Z, 0.19, 0.22, "#cf641a")
    ladle(-1.93, y, 1.06)
    pot(-1.5, y, BENCH_Z, 0.18, 0.2, "#4a2410", body=mat("#2f6f9a", rough=0.25, coat=0.7))
    pot(-1.08, y, BENCH_Z, 0.17, 0.2, "#a87838", body=mat("#e8a02a", rough=0.25, coat=0.7))
    claypot_burners(-0.68, y, 2)
    for i in range(4):
        cylinder(
            (0.0, y, BENCH_Z + i * 0.075),
            0.1,
            0.07,
            mat(("#2a9d8f", "#fdf3df", "#d86a8a", "#2a9d8f")[i], rough=0.25, coat=0.7),
            bevel=0.01,
        )
    shelf_ware(0.35, y, BENCH_Z, 9, ("#dfe8e4", "#e79fb0", "#7cc0a0"))
    sink(1.25, y)
    rice_cooker(1.85, y, BENCH_Z)


def herbal_cauldron_bench(y: float) -> None:
    """Herbal and peppery soups, clay pots on burners and a chopping block."""
    bench_top(4.7, y)
    pot(-1.95, y, BENCH_Z, 0.2, 0.24, "#7a4a28")
    ladle(-1.93, y, 1.08)
    pot(-1.48, y, BENCH_Z, 0.2, 0.24, "#c9a878")
    claypot_burners(-1.05, y, 4)
    chopping_block(0.18, y, BENCH_Z)
    shelf_ware(0.55, y, BENCH_Z, 10)
    sink(1.4, y)
    rice_cooker(1.95, y, BENCH_Z)


def peppercorn_plate_bench(y: float) -> None:
    """Chops and steaks on the griddle and a fryer, then hot plates and sauces on a side bench."""
    griddle(-1.75, y, 1.15)
    for i in range(8):

        def cooking(i: int = i) -> None:
            """Model one chop or steak with its sear marks."""
            food.fillet(0, 0, 0, 0.09, 0.07, 0.016, "#b8722c" if i % 2 else "#5a2c18", "#3a1c0c", 0.3, i)
            food.grill_marks(0, 0, 0.028, 0.09, 4, 0.8, 0.024)

        group(cooking, (-2.1 + i % 4 * 0.23, y - 0.12 + i // 4 * 0.22, 0.888), i)
    fryer(-0.85, y)

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.9, 0)
        for k in range(4):
            group(food.hot_plate, (-1.15, 0, BENCH_Z + k * 0.035), 0.05 * k, 1.1)
        sambal_row(-0.75, 0.05, BENCH_Z, ("#3a1c0c", "#b8301a", "#f3e2a8"))
        pot(-0.25, 0, BENCH_Z, 0.15, 0.18, "#8a2412")
        shelf_ware(0.12, 0.02, BENCH_Z, 11, ("#fbfaf6", "#fbfaf6"))
        sink(1.05, 0)

    group(side_bench, (0.98, y, 0))


def harbour_ember_case(x0: float, x1: float, y: float) -> None:
    """The morning's seafood on ice."""
    ice_bed(x0, x1, y, COUNTER_Z)


def harbour_ember_bench(y: float) -> None:
    """A charcoal grill and a wok of chilli crab, then stocks and sauces on a side bench."""
    grill_stand(-1.7, y, 1.25)
    charcoal_grill(-1.7, y, 1.25, 9)
    range_top(-0.6, y, 0.8, 0.58, 1)
    wok(
        -0.6,
        y - 0.02,
        0.93,
        0.24,
        fill=lambda: food.lumps(
            food.heap(0, 0, 0.01, 0.08, 0.08, 0.02, 14, 3), food.mat("#d0420f", rough=0.2, coat=0.8), 0.022, 3
        ),
    )

    def side_bench() -> None:
        """Model the side bench around its own middle."""
        bench_top(2.6, 0)
        pot(-1.05, 0, BENCH_Z, 0.18, 0.21, "#d9c89a")
        pot(-0.62, 0, BENCH_Z, 0.17, 0.2, "#a8421a")
        sambal_row(-0.3, 0.05, BENCH_Z, ("#a8200f", "#4f9a3a", "#1c1009"))
        shelf_ware(0.15, 0.02, BENCH_Z, 12)
        sink(0.98, 0)

    group(side_bench, (1.13, y, 0))


STALLS: tuple[Stall, ...] = (
    Stall(
        id="sunrise-roost",
        name="Sunrise Roost",
        line="CHICKEN RICE",
        unit="#01-01",
        width=4,
        depth=3,
        service=1,
        colours=("#f4c95d", "#8a2a14", "#3c6e71"),
        dishes=("poached-chicken-rice", "roast-chicken-rice", "soya-tofu-rice", "chicken-congee", "char-siew-rice"),
        case=bird_case(("roast", "white", "roast", "pork")),
        bench=sunrise_roost_bench,
    ),
    Stall(
        id="coconut-lime",
        name="Coconut & Lime",
        line="NASI LEMAK · PADANG",
        unit="#01-02",
        width=4,
        depth=3,
        service=2,
        colours=("#3a7d44", "#f2e8cf", "#d98e32"),
        dishes=("nasi-lemak", "mee-rebus", "soto-ayam", "lontong-sayur", "nasi-padang"),
        case=tray_case(
            [
                ("curry", "#a8481a"),
                ("greens", "#3f8a34"),
                ("lumps", "#b86a22"),
                ("fish", "#c97a30"),
                ("cubes", "#d9a24a"),
                ("curry", "#c8641a"),
            ]
        ),
        bench=coconut_lime_bench,
    ),
    Stall(
        id="kopi-canopy",
        name="Kopi Canopy",
        line="KOPI · TEH · TOAST",
        unit="#01-03",
        width=3,
        depth=2,
        service=1,
        colours=("#6f4e37", "#f7e1ae", "#a8dadc"),
        dishes=("kopi", "sugarcane-juice", "kaya-toast", "teh-tarik", "barley-drink"),
        case=kopi_canopy_case,
        bench=kopi_canopy_bench,
    ),
    Stall(
        id="cinder-wok",
        name="Cinder Wok",
        line="CHAR KWAY TEOW",
        unit="#01-04",
        width=4,
        depth=3,
        service=2,
        colours=("#c44536", "#f2cc8f", "#22223b"),
        dishes=("char-kway-teow", "hokkien-prawn-mee", "fried-carrot-cake", "oyster-omelette", "beef-hor-fun"),
        case=tray_case(
            [("noodles", "#e9dcc0"), ("noodles", "#efc544"), ("lumps", "#e8d9c0"), ("greens", "#3f8a34")], 2
        ),
        bench=cinder_wok_bench,
    ),
    Stall(
        id="mee-pok-junction",
        name="Mee Pok Junction",
        line="BAK CHOR MEE",
        unit="#01-05",
        width=4,
        depth=3,
        service=1,
        colours=("#d96c2f", "#fff3dc", "#205072"),
        dishes=("bak-chor-mee", "fishball-mee-pok", "lor-mee", "teochew-fish-dumpling-soup", "chwee-kueh"),
        case=tray_case([("noodles", "#efc96a"), ("lumps", "#f3f0e6"), ("noodles", "#f3e2b0"), ("lumps", "#a8694a")], 2),
        bench=mee_pok_junction_bench,
    ),
    Stall(
        id="tiffin-lantern",
        name="Tiffin Lantern",
        line="PRATA · BRIYANI",
        unit="#01-06",
        width=4,
        depth=3,
        service=1,
        colours=("#e07a5f", "#fff6e4", "#3d405b"),
        dishes=("roti-prata", "mee-goreng-mamak", "chicken-murtabak", "nasi-briyani", "roti-john"),
        case=tray_case([("curry", "#a8481a"), ("curry", "#c8781f"), ("lumps", "#a8481a"), ("curry", "#7a3214")], 2),
        bench=tiffin_lantern_bench,
    ),
    Stall(
        id="sweet-monsoon",
        name="Sweet Monsoon",
        line="CHENDOL · ICE KACANG",
        unit="#01-07",
        width=3,
        depth=2,
        service=1,
        colours=("#b5179e", "#fff1d0", "#cde77f"),
        dishes=("chendol", "tau-huay", "pulut-hitam", "ice-kacang", "soya-bean-milk"),
        case=sweet_monsoon_case,
        bench=sweet_monsoon_bench,
    ),
    Stall(
        id="satay-meridian",
        name="Satay Meridian",
        line="SATAY · BBQ WINGS",
        unit="#01-08",
        width=5,
        depth=3,
        service=2,
        colours=("#c65d2e", "#f8dc9a", "#30251c"),
        dishes=("chicken-satay-set", "bbq-chicken-wings", "beef-satay-set", "sambal-grilled-squid", "mutton-satay-set"),
        case=grill_case([("lumps", "#d18a2c"), ("lumps", "#8a4a22"), ("cubes", "#eef0dc"), ("lumps", "#c8562c")], 18),
        bench=satay_meridian_bench,
    ),
    Stall(
        id="pick-and-mix",
        name="Pick & Mix",
        line="YONG TAU FOO",
        unit="#01-09",
        width=4,
        depth=3,
        service=2,
        colours=("#2f7a78", "#f6e8b1", "#d2643f"),
        dishes=("yong-tau-foo", "ban-mian", "thunder-tea-rice", "popiah", "economic-rice"),
        case=tray_case(
            [
                ("cubes", "#f6f0e0"),
                ("lumps", "#c98a3a"),
                ("lumps", "#f3f0e6"),
                ("greens", "#3f8a34"),
                ("cubes", "#cf2a1a"),
                ("greens", "#8fb86a"),
                ("cubes", "#c98f3f"),
                ("lumps", "#e9a08a"),
            ],
            2,
        ),
        bench=pick_and_mix_bench,
    ),
    Stall(
        id="jade-ladle",
        name="Jade Ladle",
        line="PORRIDGE · CHEE CHEONG FUN",
        unit="#01-10",
        width=4,
        depth=3,
        service=1,
        colours=("#2f5c9e", "#f2f6fa", "#4f9f7f"),
        dishes=("century-egg-porridge", "fish-porridge", "minced-pork-porridge", "chee-cheong-fun", "you-tiao"),
        case=tray_case([("fish", "#f0e6da"), ("lumps", "#b98c70"), ("lumps", "#d69a3e"), ("lumps", "#2f3a35")], 2),
        bench=jade_ladle_bench,
    ),
    Stall(
        id="tamarind-leaf",
        name="Tamarind Leaf",
        line="THOSAI · IDLI",
        unit="#01-11",
        width=4,
        depth=3,
        service=2,
        colours=("#606c38", "#fefae0", "#dda15e"),
        dishes=("masala-thosai", "idli-sambar", "vadai-set", "lemon-rice", "appam"),
        case=tray_case([("lumps", "#b36a22"), ("curry", "#c8781f"), ("lumps", "#faf7ee"), ("curry", "#f1ede0")], 2),
        bench=tamarind_leaf_bench,
    ),
    Stall(
        id="bamboo-basket",
        name="Bamboo Basket",
        line="DIM SUM · WANTON MEE",
        unit="#01-12",
        width=4,
        depth=3,
        service=2,
        colours=("#c84630", "#fbe6b4", "#2f6b4f"),
        dishes=("har-gow", "siew-mai", "char-siew-bao", "lotus-leaf-rice", "wanton-mee"),
        case=bamboo_basket_case,
        bench=bamboo_basket_bench,
    ),
    Stall(
        id="longan-moon",
        name="Longan Moon",
        line="TONG SUI",
        unit="#01-13",
        width=3,
        depth=2,
        service=1,
        colours=("#6a48a8", "#f6ebd9", "#d9a441"),
        dishes=("cheng-tng", "orh-nee", "tau-suan", "green-bean-soup", "black-sesame-paste"),
        case=longan_moon_case,
        bench=longan_moon_bench,
    ),
    Stall(
        id="lesung-corner",
        name="Lesung Corner",
        line="AYAM PENYET",
        unit="#01-14",
        width=4,
        depth=3,
        service=2,
        colours=("#2f5d3a", "#f9d5da", "#e3b23c"),
        dishes=("ayam-penyet", "nasi-goreng", "mee-soto", "gado-gado", "ayam-panggang"),
        case=lesung_corner_case,
        bench=lesung_corner_bench,
    ),
    Stall(
        id="straits-hearth",
        name="Straits Hearth",
        line="LAKSA · PERANAKAN",
        unit="#01-15",
        width=5,
        depth=3,
        service=2,
        colours=("#1f8a7e", "#fff0d6", "#f4a261"),
        dishes=("nyonya-laksa", "ayam-buah-keluak", "chap-chye", "babi-pongteh", "mee-siam", "kueh-pie-tee"),
        case=tray_case(
            [
                ("curry", "#7a3a1c"),
                ("greens", "#b7cf86"),
                ("curry", "#a8602c"),
                ("lumps", "#d99b3a"),
                ("noodles", "#e88a42"),
                ("curry", "#c8641a"),
            ]
        ),
        bench=straits_hearth_bench,
    ),
    Stall(
        id="herbal-cauldron",
        name="Herbal Cauldron",
        line="BAK KUT TEH · DUCK RICE",
        unit="#01-16",
        width=5,
        depth=3,
        service=2,
        colours=("#5c3d2e", "#f7e3bf", "#b8893a"),
        dishes=("bak-kut-teh", "duck-rice", "kway-chap", "claypot-chicken-rice", "watercress-pork-rib-soup"),
        case=bird_case(("duck", "duck", "pork")),
        bench=herbal_cauldron_bench,
    ),
    Stall(
        id="peppercorn-plate",
        name="Peppercorn Plate",
        line="HAWKER WESTERN",
        unit="#01-17",
        width=5,
        depth=3,
        service=2,
        colours=("#8e2a43", "#f8ecd6", "#e3a82b"),
        dishes=("chicken-chop", "aglio-olio", "fish-and-chips", "spaghetti-bolognese", "black-pepper-steak"),
        case=tray_case(
            [
                ("lumps", "#d99c3a"),
                ("cubes", "#e8b648"),
                ("greens", "#8fc262"),
                ("fish", "#b8722c"),
                ("noodles", "#ecc86a"),
                ("lumps", "#eef0d8"),
            ]
        ),
        bench=peppercorn_plate_bench,
    ),
    Stall(
        id="harbour-ember",
        name="Harbour Ember",
        line="BBQ SEAFOOD",
        unit="#01-18",
        width=5,
        depth=3,
        service=3,
        colours=("#1d3557", "#f1faee", "#e63946"),
        dishes=("sambal-stingray", "black-pepper-crab", "sliced-fish-soup", "prawn-noodle-soup", "chilli-crab"),
        case=harbour_ember_case,
        bench=harbour_ember_bench,
    ),
)
