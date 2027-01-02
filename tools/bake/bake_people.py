"""Bake the sprite sheets of guests, stallholders and the table-cleaning crew.

Usage: ``BAKE_CACHE=... python tools/bake/bake_people.py [--ratio 2] [--samples 32] [names...]``
"""

from __future__ import annotations

import argparse
import json
import math
import os
from functools import partial

import cast
import humans
import kit
import sheets
from kit import bpy

FACINGS = {"south": 0.0, "north": math.pi, "east": math.pi / 2}
TRAY = "#4a2a1c"


def carry_step(step: int) -> humans.Pose:
    """One drawing of the walking cycle with a tray in the hands."""
    return humans.carrying(humans.walk(step))


def carry_still() -> humans.Pose:
    """Standing with a tray in the hands."""
    return humans.carrying(humans.relaxed())


def poses_for(kind: str) -> dict[str, tuple[humans.PoseMaker, str]]:
    """Map pose names to their joint table and what the hands hold."""
    walks = {f"walk{i}": (partial(humans.walk, i), "") for i in range(humans.WALK_FRAMES)}
    carries = {f"carry-walk{i}": (partial(carry_step, i), "tray") for i in range(humans.WALK_FRAMES)}
    stand = {"stand": (humans.relaxed, "")}
    holding = {"carry": (carry_still, "tray")}
    if kind == "guest":
        eats = {f"eat{i}": (partial(humans.sitting, b), "spoon") for i, b in enumerate((0.0, 0.26, 0.5, 0.7))}
        return {
            **stand,
            "glance": (humans.glancing, ""),
            "phone": (humans.phoning, "phone"),
            **walks,
            "sit": (humans.sitting, ""),
            **eats,
            **holding,
            **carries,
        }
    if kind == "crew":
        wipes = {f"wipe{i}": (partial(humans.wiping, i), "cloth") for i in range(4)}
        return {**stand, **walks, **holding, **carries, **wipes}
    return {
        "idle0": (humans.relaxed, ""),
        "idle1": (humans.glancing, ""),
        "order0": (partial(humans.serving, 0), ""),
        "order1": (partial(humans.serving, 1), ""),
        **{f"prepare{i}": (partial(humans.working, i), "ladle") for i in range(4)},
    }


class Puppet:
    """A person kept out of the render, posed again and again and copied as plain meshes."""

    def __init__(self, look: humans.Look) -> None:
        """Remember whom to build; the person is created when first posed."""
        self.look = look
        self.rig: bpy.types.Object | None = None
        self.parts: list[bpy.types.Object] = []
        self.tray: tuple[float, float] | None = None
        self.stamp = ""

    def ready(self) -> None:
        """Create the person if this Blender file does not hold it yet."""
        if self.stamp and self.stamp in bpy.data.collections:
            return
        humans.enable()
        before = set(bpy.data.objects)
        self.rig = humans.create(self.look)
        made = kit.created_since(before)
        self.stamp = f"puppet-{self.look.name}"
        home = bpy.data.collections.new(self.stamp)
        bpy.context.scene.collection.children.link(home)
        for obj in made:
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            home.objects.link(obj)
            obj.hide_render = True
        self.parts = [o for o in made if o.type in ("MESH", "CURVE")]

    @property
    def body(self) -> bpy.types.Object:
        """The armature that poses the person.

        Raises:
            RuntimeError: If the person has not been created yet.
        """
        if self.rig is None:
            raise RuntimeError(f"{self.look.name} has not been created; call ready() first")
        return self.rig

    def strike(self, pose: humans.PoseMaker, holds: str) -> None:
        """Pose the person and leave a plain copy standing at the origin."""
        self.ready()
        rig = self.body
        rig.location = (0, 0, 0)
        humans.apply_pose(rig, pose())
        humans.ground(rig, [p for p in self.parts if p.type == "MESH"])
        lift = rig.location.z
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        for part in self.parts:
            shape = part.evaluated_get(graph)
            mesh = bpy.data.meshes.new_from_object(shape, depsgraph=graph)
            if not mesh.vertices:
                continue
            copy = bpy.data.objects.new(part.name, mesh)
            copy.matrix_world = shape.matrix_world.copy()
            bpy.context.scene.collection.objects.link(copy)
        hands = {side: rig.matrix_world @ rig.pose.bones[f"finger3-1.{side}"].head for side in "LR"}
        wrists = {side: rig.matrix_world @ rig.pose.bones[f"wrist.{side}"].head for side in "LR"}
        self._hold(holds, hands, wrists)
        # The puppet waits below the floor, out of the way of measuring.
        rig.location = (0, 0, -50 + lift)
        bpy.context.view_layer.update()

    def _hold(self, holds: str, hands: dict[str, kit.Vector], wrists: dict[str, kit.Vector]) -> None:
        """Put a prop in the hands."""
        right, left = hands["R"], hands["L"]
        if holds == "tray":
            y, z = (right.y + left.y) / 2 - 0.05, max(right.z, left.z) + 0.02
            kit.prism(kit.rounded(0.42, 0.3, 0.05, cy=y), z, z + 0.008, kit.mat(TRAY, rough=0.4), 0.003)
            kit.prism(kit.rounded(0.44, 0.32, 0.06, cy=y), z + 0.006, z + 0.022, kit.mat("#5a3424", rough=0.4), 0.004)
            kit.prism(
                kit.rounded(0.405, 0.285, 0.045, cy=y), z + 0.02, z + 0.0235, kit.mat("#3c2116", rough=0.35), 0.001
            )
            self.tray = (y, z + 0.024)
        elif holds == "phone":
            kit.group(
                lambda: kit.box((0, 0, 0), (0.075, 0.15, 0.009), kit.mat("#16181b", rough=0.15, coat=0.8), 0.004),
                (right.x + 0.015, right.y - 0.03, right.z + 0.03),
                0.2,
                tilt=(-0.5, 0),
            )
        elif holds == "spoon":
            # Fork and spoon suit every stall in the hall, which chopsticks would not.
            direction = (right - wrists["R"]).normalized()
            start = right + kit.Vector((0, 0, 0.012)) - direction * 0.03
            tip = right + kit.Vector((0.035, 0, -0.012)) + direction * 0.1
            kit.tube([tuple(start), tuple(tip)], 0.0045, kit.steel(0.2), is_smooth=False)
            kit.ball(tuple(tip), (0.019, 0.026, 0.008), kit.steel(0.2), 2)
        elif holds == "ladle":
            tip = right + kit.Vector((0.05, -0.2, -0.08))
            kit.tube([tuple(right + kit.Vector((0, 0.05, 0.03))), tuple(tip)], 0.007, kit.steel(), is_smooth=False)
            kit.ball(tuple(tip), (0.045, 0.045, 0.02), kit.steel())
        elif holds == "cloth":
            kit.box(
                (right.x, right.y - 0.03, right.z - 0.035),
                (0.17, 0.13, 0.025),
                kit.mat("#5fa6c9", rough=0.9, bump=0.5),
                0.012,
            )


def walk_cycle(puppet: Puppet) -> float:
    """Measure the ground one walking cycle covers: twice the travel of a planted foot."""
    puppet.ready()
    spots = []
    for frame in (0, humans.WALK_FRAMES // 2):
        humans.apply_pose(puppet.body, humans.walk(frame))
        bpy.context.view_layer.update()
        spots.append((puppet.body.matrix_world @ puppet.body.pose.bones["foot.L"].head).y)
    return 2 * abs(spots[1] - spots[0])


def bake_look(
    look: humans.Look, kind: str, ratio: float, samples: int, only: list[str] | None, facings: list[str]
) -> list[str]:
    """Bake every pose and facing of one person."""
    puppet = Puppet(look)
    shots = []
    for pose, (maker, holds) in poses_for(kind).items():
        if only and pose not in only:
            continue
        for facing in facings:
            shots.append(
                sheets.Shot(
                    f"person/{look.name}/{facing}-{pose}",
                    partial(puppet.strike, maker, holds),
                    FACINGS[facing],
                    pose,
                    "figure",
                )
            )
    sheets.bake(shots, ratio, samples, max_tiles=400)
    # A partial bake would measure the tray in whichever pose came last.
    if puppet.tray and not only:
        with open(os.path.join(sheets.out_path(f"person/{look.name}"), "tray.json"), "w", encoding="utf-8") as handle:
            json.dump({"y": puppet.tray[0], "z": puppet.tray[1], "cycle": walk_cycle(puppet)}, handle)
    return [shot.key for shot in shots]


def bake_shades(look: humans.Look) -> None:
    """Save the floor shadow of every pose in all four directions, shared by the whole cast."""
    kit.reset(1)
    puppet = Puppet(look)
    poses = {pose: made for kind in ("guest", "crew", "vendor") for pose, made in poses_for(kind).items()}
    for pose, (maker, holds) in poses.items():
        before = set(bpy.data.objects)
        puppet.strike(maker, holds)
        bpy.context.view_layer.update()
        # The first pose also creates the person, whose own parts wait hidden below the floor.
        figure = [obj for obj in kit.created_since(before) if not obj.hide_render and obj.type == "MESH"]
        for facing, turn in {**FACINGS, "west": -math.pi / 2}.items():
            sheets.save_shade(f"person/shade/{facing}-{pose}", figure, turn, 1)
        for obj in figure:
            bpy.data.objects.remove(obj)


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--ratio", type=float, default=2)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--poses", help="comma-separated pose names")
    parser.add_argument("--facings", default="south,north,east")
    parser.add_argument("--shades", action="store_true", help="bake only the shared shadows")
    parser.add_argument("--sheet")
    args = parser.parse_args()
    if args.shades:
        bake_shades(cast.GUESTS[0])
        return
    everyone = (
        [(look, "guest") for look in cast.GUESTS]
        + [(look, "vendor") for look in cast.VENDORS]
        + [(look, "crew") for look in cast.CREW]
    )
    sheets.refuse_unknown(args.names, {name for look, kind in everyone for name in (look.name, kind)})
    chosen = [
        (look, kind) for look, kind in everyone if not args.names or look.name in args.names or kind in args.names
    ]
    keys = []
    for look, kind in chosen:
        keys += bake_look(
            look, kind, args.ratio, args.samples, args.poses.split(",") if args.poses else None, args.facings.split(",")
        )
    if args.sheet:
        sheets.contact_sheet(keys, args.sheet, columns=23, scale=1)


if __name__ == "__main__":
    main()
