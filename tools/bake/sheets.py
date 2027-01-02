"""Bake many sprites in one render: models stand on a grid, the sheet is rendered once and cut up.

Starting Blender's renderer costs about as much as rendering a small sprite, so sharing a render
is several times faster, and it keeps the light identical across everything in the sheet.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import kit
from kit import bpy
from paths import CACHE, HEIGHT_SCALE, TILE_PX

# Chooses an object for a mask, given the object and its centre in the world.
MaskTest = Callable[[bpy.types.Object, kit.Vector], bool]


@dataclass
class Shot:
    """One sprite to bake; its extents are measured from the model and its shadow.

    Attributes:
        key: File name, such as ``placeable/stacking-stool@90``.
        build: Adds the model around the origin.
        turn: Rotation about z in radians.
        share: Shots with the same share key reuse one model, turned.
        layer: ``full``, ``body`` (no ground shadow), ``shadow`` (only the ground shadow) or
            ``figure`` (a person, also without a shadow; the whole cast shares the floor shadows that
            ``save_shade`` draws from the mesh).
        masks: Parts to save on their own as ``<key>.<name>``, each chosen by a test of an object
            and its world centre; the pixels come from the full picture, so the light matches.
        extents: West, east, south and north reach in screen tiles, measured when empty.
    """

    key: str
    build: Callable[[], object]
    turn: float = 0.0
    share: str = ""
    layer: str = "full"
    masks: dict[str, MaskTest] = field(default_factory=dict)
    extents: tuple[float, float, float, float] | None = None

    @property
    def reach(self) -> tuple[float, float, float, float]:
        """The measured extents.

        Raises:
            RuntimeError: If the model has not been measured yet.
        """
        if self.extents is None:
            raise RuntimeError(f"{self.key} has not been measured")
        return self.extents

    @property
    def size(self) -> tuple[float, float]:
        """Width and height of the kept rectangle in tiles."""
        west, east, south, north = self.reach
        return west + east, south + north


def out_path(key: str) -> str:
    """Path stem of a baked sprite in the cache."""
    return os.path.join(CACHE, "out", key)


def save_sprite(key: str, sprite: kit.Sprite) -> None:
    """Write a sprite and its offset."""
    stem = out_path(key)
    os.makedirs(os.path.dirname(stem), exist_ok=True)
    sprite.image.save(f"{stem}.png")
    with open(f"{stem}.json", "w", encoding="utf-8") as handle:
        json.dump({"x": sprite.x, "y": sprite.y, "ratio": sprite.ratio}, handle)


def _shelves(shots: list[Shot], width: float) -> tuple[list[tuple[Shot, float, float]], float]:
    """Place cells left to right in rows; returns each cell's west and south edge, and the depth."""
    placed: list[tuple[Shot, float, float]] = []
    x = y = tall = 0.0
    for shot in sorted(shots, key=lambda s: -s.size[1]):
        w, h = shot.size
        if x + w > width and x > 0:
            x, y, tall = 0.0, y + tall, 0.0
        placed.append((shot, x, y))
        x += w
        tall = max(tall, h)
    return placed, y + tall


def _corners() -> list[tuple[float, float, float]]:
    """World bounding-box corners of everything visible in the scene, ground aside."""
    bpy.context.view_layer.update()
    corners = []
    for instance in bpy.context.evaluated_depsgraph_get().object_instances:
        obj = instance.object
        if obj.type not in ("MESH", "CURVE", "FONT") or obj.name == "ground":
            continue
        matrix = instance.matrix_world
        if obj.type == "CURVE" and obj.data.splines:
            # Blender's own bounds of a closed tube are far too loose.
            thick = obj.data.bevel_depth
            spots = [p.co.xyz for spline in obj.data.splines for p in (spline.bezier_points or spline.points)]
            low = [min(p[i] for p in spots) - thick for i in range(3)]
            high = [max(p[i] for p in spots) + thick for i in range(3)]
            points = [
                matrix @ kit.Vector((x, y, z))
                for x in (low[0], high[0])
                for y in (low[1], high[1])
                for z in (low[2], high[2])
            ]
        else:
            points = [matrix @ kit.Vector(c) for c in obj.bound_box]
        # Prototype meshes that other objects share are parked far below the floor.
        if points[0].z > -10:
            corners += [tuple(p) for p in points]
    return corners


def _measure(corners: list[tuple[float, float, float]], turn: float, layer: str) -> tuple[float, float, float, float]:
    """Screen reach of a turned model: its body, its shadow or both."""
    c, s = math.cos(turn), math.sin(turn)
    xs, ys = [], []
    dx, dy = -kit.SUN_FROM[0], -kit.SUN_FROM[1]
    for px, py, pz in corners:
        x, y = px * c - py * s, px * s + py * c
        if layer != "shadow":
            xs.append(x)
            ys.append(y + pz * HEIGHT_SCALE)
        if layer in ("full", "shadow"):
            soft = 0.03 + 0.14 * pz
            xs += [x + dx * pz - soft, x + dx * pz + soft]
            ys += [y + dy * pz - soft, y + dy * pz + soft]
        if layer == "figure":
            xs.append(x + dx * pz * 0.75 + 0.1)
            ys.append(y + dy * pz * 0.75 - 0.1)
    pad = min(0.16, 0.03 + 0.1 * (max(xs) - min(xs)))
    return pad - min(xs), max(xs) + pad, pad - min(ys), max(ys) + pad


def refuse_unknown(names: Collection[str], known: Collection[str]) -> None:
    """Stop a script asked for something it does not bake, which would leave an old render in place.

    Args:
        names: The names given on the command line.
        known: Every name the script accepts.
    """
    unknown = sorted(set(names) - set(known))
    if unknown:
        sys.exit(f"[bake] unknown: {', '.join(unknown)}\nknown names: {', '.join(sorted(known))}")


def bake(shots: list[Shot], ratio: float, samples: int, max_tiles: float = 260, light: str = "hall") -> None:
    """Bake shots in as few renders as the tile budget allows, in one of the kit's lights."""
    # A sheet holds one kind of layer, because each layer needs its own render.
    queue = sorted(shots, key=lambda shot: shot.layer)
    while queue:
        queue = _bake_sheet(queue, ratio, samples, max_tiles, light)


def _bake_sheet(queue: list[Shot], ratio: float, samples: int, max_tiles: float, light: str) -> list[Shot]:
    """Bake the first shots of a queue and return the rest."""
    start = time.time()
    kit.reset(samples, light=light)
    scene = bpy.context.scene
    shared: dict[str, bpy.types.Collection] = {}
    corners: dict[str, list[tuple[float, float, float]]] = {}
    shots: list[Shot] = []
    area = 0.0
    while queue and (not shots or queue[0].layer == shots[0].layer) and (area < max_tiles or queue[0].share in shared):
        shot = queue.pop(0)
        name = shot.share or shot.key
        if name not in shared:
            before = set(bpy.data.objects)
            shot.build()
            corners[name] = _corners()
            collection = bpy.data.collections.new(name)
            for obj in kit.created_since(before):
                if scene.collection in obj.users_collection:
                    scene.collection.objects.unlink(obj)
                    collection.objects.link(obj)
            shared[name] = collection
        shot.extents = shot.extents or _measure(corners[name], shot.turn, shot.layer)
        shots.append(shot)
        area += shot.size[0] * shot.size[1]
    width = max(max(s.size[0] for s in shots), area**0.5 * 1.1)
    placed, depth = _shelves(shots, width)
    layers: dict[str, list[bpy.types.Object]] = {"full": [], "body": [], "shadow": [], "figure": []}
    for shot, x, y in placed:
        stand = bpy.data.objects.new(shot.key, None)
        stand.instance_type = "COLLECTION"
        stand.instance_collection = shared[shot.share or shot.key]
        stand.location = (x + shot.reach[0], y + shot.reach[2], 0)
        stand.rotation_euler.z = shot.turn
        scene.collection.objects.link(stand)
        layers[shot.layer].append(stand)
        _tube_reflection(stand.location)
    built = time.time()
    print(f"[bake] rendering {len(shots)} at {width:.0f}x{depth:.0f} tiles", flush=True)
    image = Image.new("RGBA", (round(width * TILE_PX * ratio), round(depth * TILE_PX * ratio)))
    path = os.path.join(CACHE, f"sheet-{os.getpid()}.png")
    ground = bpy.data.objects.get("ground")
    for layer, stands in layers.items():
        if not stands:
            continue
        for other, others in layers.items():
            for stand in others:
                stand.hide_render = other != layer
        ground.hide_render = layer in ("body", "figure")
        if layer == "shadow":
            _hide_from_camera(stands)
        part = kit.render_view(0, width, 0, depth, ratio, path)
        image.alpha_composite(part)
    parts = {
        name: _mask(name, shots, shared, width, depth, ratio, path)
        for name in sorted({name for shot in shots for name in shot.masks})
    }
    os.remove(path)
    scale = TILE_PX * ratio
    for shot, x, y in placed:
        w, h = shot.size
        left, top = round(x * scale), round((depth - y - h) * scale)
        cell = image.crop((left, top, left + round(w * scale), top + round(h * scale)))
        for name in shot.masks:
            piece = np.asarray(cell).copy()
            piece[..., 3] = np.minimum(
                piece[..., 3],
                np.asarray(Image.fromarray(parts[name]).crop((left, top, left + cell.width, top + cell.height))),
            )
            save_sprite(f"{shot.key}.{name}", kit.trim(Image.fromarray(piece), -shot.reach[0], shot.reach[3], ratio))
        if shot.layer == "figure":
            # Shadows of people are sprites of their own; see ``save_shade``.
            save_sprite(shot.key, kit.trim(cell, -shot.reach[0], shot.reach[3], ratio))
            continue
        save_sprite(
            shot.key,
            kit.trim(
                _feather(cell, min(0.14, 0.03 + 0.08 * shot.size[0]) * scale), -shot.reach[0], shot.reach[3], ratio
            ),
        )
    print(
        f"[bake] {len(shots)} sprites, {image.width}x{image.height}, "
        f"build {built - start:.1f}s, render {time.time() - built:.1f}s",
        flush=True,
    )
    return queue


def _mask(
    name: str,
    shots: list[Shot],
    shared: dict[str, bpy.types.Collection],
    width: float,
    depth: float,
    ratio: float,
    path: str,
) -> np.ndarray:
    """Render how much of each pixel belongs to the objects a mask chooses."""
    scene = bpy.context.scene
    white = kit.mat("#ffffff", emit=1.0)
    hole = bpy.data.materials.get("hole")
    if not hole:
        hole, _ = kit._new("hole")
        tree = hole.node_tree
        tree.links.new(tree.nodes.new("ShaderNodeHoldout").outputs[0], tree.nodes["Material Output"].inputs[0])
    kept = []
    for shot in shots:
        for obj in shared[shot.share or shot.key].objects:
            # Library models are shared between instances, so they never belong to a mask.
            for part in obj.instance_collection.all_objects if obj.instance_collection else ():
                for slot in part.material_slots:
                    if slot.material is not hole:
                        kept.append((slot, slot.link, slot.material))
                        slot.link = "OBJECT"
                        slot.material = hole
            if obj.type not in ("MESH", "CURVE", "FONT"):
                continue
            centre = obj.matrix_world @ (sum((kit.Vector(c) for c in obj.bound_box), kit.Vector()) / 8)
            chosen = name in shot.masks and shot.masks[name](obj, centre)
            for slot in obj.material_slots:
                kept.append((slot, slot.link, slot.material))
                slot.link = "OBJECT"
                slot.material = white if chosen else hole
    ground = bpy.data.objects.get("ground")
    ground.hide_render = True
    samples, scene.cycles.samples = scene.cycles.samples, 12
    scene.cycles.use_denoising = False
    picture = kit.render_view(0, width, 0, depth, ratio, path)
    scene.cycles.samples, scene.cycles.use_denoising, ground.hide_render = samples, True, False
    for slot, link, material in reversed(kept):
        slot.material = material
        slot.link = link
    return np.asarray(picture)[..., 3]


def _tube_reflection(at: kit.Vector) -> None:
    """Hang a pair of ceiling tubes that only glossy surfaces see, for a sheen on table tops.

    The camera and the surfaces are fixed directions apart, so an evenly lit sky reflects as one
    flat tone; a nearby lamp is what makes laminate and steel read as glossy.
    """
    for dx, dy in ((-0.45, 1.75), (0.75, 1.2)):
        card = kit.slab(-0.75, 0.75, -0.09, 0.09, 0, 0.01, kit.mat("#fff6e6", emit=4.0), 0)
        card.location = (at.x + dx, at.y + dy, 2.75)
        card.visible_camera = card.visible_diffuse = card.visible_shadow = False
        card.visible_transmission = False


def _feather(cell: Image.Image, reach: float) -> Image.Image:
    """Fade the cell's edge, where only a neighbour's soft shadow can be."""
    data = np.asarray(cell).astype(np.float32)
    rows, cols = data.shape[:2]
    across = np.minimum(np.arange(cols) + 0.5, cols - np.arange(cols) - 0.5) / reach
    down = np.minimum(np.arange(rows) + 0.5, rows - np.arange(rows) - 0.5) / reach
    edge = np.clip(np.minimum(across[None, :], down[:, None]), 0, 1)
    data[..., 3] *= edge * edge * (3 - 2 * edge)
    return Image.fromarray(data.astype(np.uint8))


# Height bands of a figure, with how dark and how blurred (in tiles) the shadow of each is.
SHADOW_BANDS = ((0.0, 0.12, 0.5, 0.025), (0.12, 0.5, 0.26, 0.05), (0.5, 1.0, 0.2, 0.085), (1.0, 2.2, 0.16, 0.13))


def save_shade(key: str, objects: Iterable[bpy.types.Object], turn: float, ratio: float) -> None:
    """Save the floor shadow of posed meshes standing at the origin, softer the higher a part is.

    Args:
        key: Sprite name.
        objects: The meshes.
        turn: Rotation about z, applied before the sun's direction.
        ratio: Picture pixels per world pixel.
    """
    points = []
    for obj in objects:
        if obj.type != "MESH" or not obj.data.vertices:
            continue
        coords = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
        obj.data.vertices.foreach_get("co", coords)
        world = np.asarray(obj.matrix_world)
        points.append(coords.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3])
    cloud = np.concatenate(points)
    c, s = math.cos(turn), math.sin(turn)
    x, y, z = cloud[:, 0] * c - cloud[:, 1] * s, cloud[:, 0] * s + cloud[:, 1] * c, cloud[:, 2]
    reach = 0.75
    x, y = x - kit.SUN_FROM[0] * z * reach, y - kit.SUN_FROM[1] * z * reach
    margin, scale = 0.35, TILE_PX * ratio
    left, top = float(x.min()) - margin, float(y.max()) + margin
    size = (math.ceil((float(x.max()) + margin - left) * scale), math.ceil((top - float(y.min()) + margin) * scale))
    px, py = ((x - left) * scale).astype(int), ((top - y) * scale).astype(int)
    clear = np.ones((size[1], size[0]), np.float32)
    for low, high, dark, blur in SHADOW_BANDS:
        inside = (z >= low) & (z < high)
        mask = np.zeros((size[1], size[0]), np.uint8)
        mask[py[inside], px[inside]] = 255
        picture = (
            Image.fromarray(mask)
            .filter(ImageFilter.MaxFilter(5 if ratio > 0.7 else 3))
            .filter(ImageFilter.GaussianBlur(blur * scale))
        )
        clear *= 1 - np.asarray(picture).astype(np.float32) / 255 * dark
    shade = Image.new("RGBA", size, (20, 15, 12, 0))
    shade.putalpha(Image.fromarray(((1 - clear) * 255).astype(np.uint8)))
    save_sprite(key, kit.trim(shade, left, top, ratio))


def _hide_from_camera(stands: list[bpy.types.Object]) -> None:
    """Leave only the ground shadow of the given stands.

    Scanned models are collection instances inside a stand's own collection, so the walk follows
    instances all the way down; hiding the first level alone leaves their foliage in the picture.
    """
    pending = [stand.instance_collection for stand in stands]
    seen: set[str] = set()
    while pending:
        collection = pending.pop()
        if collection.name in seen:
            continue
        seen.add(collection.name)
        for obj in collection.all_objects:
            obj.visible_camera = False
            if obj.instance_collection:
                pending.append(obj.instance_collection)


def contact_sheet(keys: list[str], path: str, columns: int = 8, back: str = "#a9a49a", scale: float = 1.0) -> None:
    """Lay baked sprites out with their names, for looking at."""
    cells: list[tuple[str, Image.Image]] = [
        (key, Image.open(f"{out_path(key)}.png")) for key in keys if os.path.exists(f"{out_path(key)}.png")
    ]
    if not cells:
        print("[sheet] nothing to show")
        return
    if scale != 1:
        cells = [
            (k, i.resize((max(1, round(i.width * scale)), max(1, round(i.height * scale))), Image.Resampling.LANCZOS))
            for k, i in cells
        ]
    rows: list[list[tuple[str, Image.Image]]] = [cells[i : i + columns] for i in range(0, len(cells), columns)]
    width = max(sum(i.width + 14 for _, i in row) for row in rows)
    height = sum(max(i.height for _, i in row) + 26 for row in rows)
    sheet = Image.new("RGB", (width, height), back)
    draw = ImageDraw.Draw(sheet)
    y = 0
    for row in rows:
        x, tall = 0, max(i.height for _, i in row)
        for key, image in row:
            sheet.paste(image, (x + 7, y + tall - image.height + 6), image)
            draw.text((x + 7, y + tall + 10), key.split("/")[-1][:26], fill="#111111")
            x += image.width + 14
        y += tall + 26
    sheet.save(path)


__all__ = ["HEIGHT_SCALE", "Shot", "bake", "contact_sheet", "out_path", "save_sprite"]
