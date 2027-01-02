"""Render the hall at eye level, for the picture on the welcome card.

Usage: ``BAKE_CACHE=... python tools/bake/bake_cover.py [--samples 64] [--share 1.0]``
Writes ``out/cover/welcome.png``. The scene is built from the same models as the game's sprites.
"""

from __future__ import annotations

import argparse
import math
import os
from functools import partial

import bake_people
import cast
import food
import furniture
import hall
import humans
import kit
import sheets
import stalls
from kit import bpy

# Camera place, the point it looks at, focal length (mm) and picture size.
PLACE = (0.3, -4.35, 1.95)
TARGET = (0.18, 1.6, 1.2)
LENS = 35
SIZE = (1000, 1100)
FLOOR_REACH = 9
DISH_SCALE = 1.2
# Height of the round café table, where the dishes stand.
TABLE_TOP = 0.75
# From a table's middle to its stools.
SEAT_AWAY = 0.97


def person(
    name: str, pose: humans.PoseMaker, at: tuple[float, float], turn: float, holds: str = "", dish: str = ""
) -> None:
    """Stand or seat one of the cast; ``turn`` 0 faces the camera."""
    look = next(look for look in (*cast.GUESTS, *cast.VENDORS, *cast.CREW) if look.name == name)
    puppet = bake_people.Puppet(look)

    def figure() -> None:
        """Pose the person and set down any dish on their tray."""
        puppet.strike(pose, holds)
        if dish and puppet.tray:
            plate(dish, 0, *puppet.tray)

    kit.group(figure, (*at, 0), turn)
    # Only the plain copy stays; the posable original would be drawn as well otherwise.
    for obj in bpy.data.collections[puppet.stamp].objects:
        obj.hide_render = True


def plate(name: str, x: float, y: float, z: float, left: float = 1.0) -> None:
    """Serve a dish on its tray."""
    kit.prism(kit.rounded(0.44, 0.32, 0.05, cx=x, cy=y), z, z + 0.012, kit.mat("#4a2a1c", rough=0.4), 0.004)
    serving = next(dish for dish in food.DISHES if dish.split("~")[0] == name)
    kit.group(partial(food.serve, serving, left), (x, y, z + 0.013), scale=DISH_SCALE)


def floor() -> None:
    """The hall floor, laid from the picture the game tiles."""
    bpy.data.objects["ground"].hide_render = True
    picture = os.path.join(sheets.CACHE, "out", "ground", "hall.png")
    side = bpy.data.images.load(picture).size[0] / 128
    count = math.ceil(2 * FLOOR_REACH / side)
    for i in range(count):
        for j in range(count):
            x, y = -FLOOR_REACH + i * side, -FLOOR_REACH + j * side
            kit.sheet(
                [(x, y, 0), (x + side, y, 0), (x + side, y + side, 0), (x, y + side, 0)],
                kit.image_mat(picture, rough=0.32),
            )


def roof() -> None:
    """The rear wall, the louvres that let the daylight in, the roof steel and what hangs from it."""
    kit.slab(-10, 10, 4.85, 5, 0, 2.75, kit.tiles("#e6dfcc", "#c9bfa8", 0.2, "#ddd4bf"), 0)
    kit.slab(-10, 10, 4.82, 4.86, 1.62, 1.82, kit.tiles("#2f7a52", "#c9bfa8", 0.1, "#2a6d49"), 0)
    kit.sheet([(-10, 5.3, 2.7), (10, 5.3, 2.7), (10, 5.3, 6), (-10, 5.3, 6)], kit.mat("#dfeaf0", rough=0.9, emit=0.7))
    blade = kit.mat("#cfd2cc", rough=0.5)
    for i in range(12):
        kit.group(lambda: kit.box((0, 0, 0), (20, 0.24, 0.02), blade, 0), (0, 4.95, 2.85 + i * 0.2), tilt=(0.75, 0))
    zinc = kit.mat("#a9b0b2", rough=0.38, metal=0.9, vary=0.12, vary_scale=9)
    kit.tube([(-9, 4.35, 2.5), (9, 4.35, 2.5)], 0.2, zinc)
    for i in range(16):
        kit.tube([(-8.4 + i * 1.1, 4.35, 2.5), (-8.36 + i * 1.1, 4.35, 2.5)], 0.212, kit.steel(), is_smooth=False)
    for x in (-4.4, -0.57, 3.55):
        kit.tube([(x, 4.6, 1.2), (x, 4.6, 2.0), (x, 4.4, 2.45)], 0.11, zinc)
    for y in (0.6, 4.4):
        hall.truss_x(-10, 10, y, 3.35)
    for x in (-3.9, 4.3):
        hall.truss_y(x, -4, 5, 3.3)
    for x in (-3.9, 4.3):
        hall.i_column(x, 1.7, 3.4)
    for x, y, turn in ((-1.75, 1.3, 0.4), (2.3, 1.5, 1.1)):
        rise = 2.75 - furniture.HANG
        kit.group(furniture.ITEMS["ceiling-fan"].build, (x, y, rise))
        kit.group(furniture.ceiling_fan_blades, (x, y, rise + furniture.HANG), turn)
    for x, y in ((-2.2, 2.9), (0.3, 2.9), (2.8, 2.9), (-1.0, -0.2), (3.0, -0.2)):
        kit.group(furniture.ITEMS["ceiling-tube-light"].build, (x, y, 2.95 - furniture.HANG))


def scene() -> None:
    """Dress the hall."""
    floor()
    x = -4.6
    for name in ("cinder-wok", "sunrise-roost", "kopi-canopy", "satay-meridian"):
        stall = next(s for s in stalls.STALLS if s.id == name)
        x += stall.width / 2
        at = (x, 1.7 + stall.depth / 2)
        kit.group(partial(stalls.build_stall, stall, "south"), (*at, 0))
        vx, vy = stalls.vendor_at(stall, "south")
        person(
            name,
            partial(humans.working, 1) if name != "kopi-canopy" else partial(humans.serving, 0),
            (at[0] + vx, at[1] + vy),
            0.0,
        )
        x += stall.width / 2 + 0.06
    roof()
    for cx, cy, seats in ((-1.45, -0.7, 5), (1.9, -0.2, 5), (4.6, 0.3, 4), (-4.4, 0.4, 4)):
        kit.group(furniture.ITEMS["round-cafe-table"].build, (cx, cy, 0))
        for k in range(seats):
            way = 2 * math.pi * k / seats + 0.3
            kit.group(
                furniture.ITEMS["stacking-stool"].build,
                (cx + SEAT_AWAY * math.cos(way), cy + SEAT_AWAY * math.sin(way), 0),
            )
    guests = (
        ("wei", -1.45, -0.7, 5, 1, 0.35),
        ("nurul", -1.45, -0.7, 5, 0, None),
        ("ravi", -1.45, -0.7, 5, 2, 0.7),
        ("jun", -1.45, -0.7, 5, 4, 0.0),
        ("grace", 1.9, -0.2, 5, 1, None),
        ("daniel", 1.9, -0.2, 5, 2, 0.35),
        ("siti", 4.6, 0.3, 4, 1, 0.7),
        ("ahseng", -4.4, 0.4, 4, 0, 0.35),
    )
    for name, cx, cy, seats, k, bite in guests:
        way = 2 * math.pi * k / seats + 0.3
        person(
            name,
            partial(humans.sitting, bite),
            (cx + SEAT_AWAY * math.cos(way), cy + SEAT_AWAY * math.sin(way)),
            way - math.pi / 2,
            "spoon" if bite is not None else "",
        )
    for dish, cx, cy, way in (
        ("poached-chicken-rice", -1.45, -0.7, 1.55),
        ("char-kway-teow", -1.45, -0.7, 0.3),
        ("mee-goreng-mamak", -1.45, -0.7, 2.8),
        ("chicken-satay-set", 1.9, -0.2, 1.55),
        ("fishball-mee-pok", 1.9, -0.2, 2.8),
        ("kopi", 1.9, -0.2, 5.2),
    ):
        plate(dish, cx + 0.42 * math.cos(way), cy + 0.42 * math.sin(way), TABLE_TOP)
    person("kai", lambda: humans.carrying(humans.walk(2)), (0.35, 0.95), -0.5, "tray", "masala-thosai")
    person("lim", humans.relaxed, (-0.6, 1.55), math.pi)
    person("aisyah", humans.phoning, (3.1, 1.6), math.pi - 0.3, "phone")


def main() -> None:
    """Parse arguments and render."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", type=int, default=64)
    parser.add_argument("--share", type=float, default=1.0, help="share of the full picture size")
    args = parser.parse_args()
    kit.reset(args.samples)
    scene()
    place, target = kit.Vector(PLACE), kit.Vector(TARGET)
    settings = bpy.context.scene
    camera = settings.camera
    camera.data.type = "PERSP"
    camera.data.lens = LENS
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = (target - place).length - 1.2
    camera.data.dof.aperture_fstop = 1.1
    camera.location = place
    camera.rotation_euler = (target - place).to_track_quat("-Z", "Y").to_euler()
    settings.render.film_transparent = False
    settings.render.resolution_x = round(SIZE[0] * args.share)
    settings.render.resolution_y = round(SIZE[1] * args.share)
    settings.render.filepath = f"{sheets.out_path('cover/welcome')}.png"
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
