"""Scene, camera, light and geometry kit for baking the game's sprites in Blender.

One Blender unit is one map tile (about one metre): x runs east, y runs north and z runs up. The
camera is orthographic and looks north from ``ELEVATION_DEG`` above the horizon; the pixel aspect
undoes the foreshortening of the ground, so a square tile stays square on screen and a height of
``z`` rises ``z * HEIGHT_SCALE`` tiles up the image. That is the game's 3/4 oblique view, with
physically correct light. A sprite is therefore placed by its footprint alone.
"""

from __future__ import annotations

import math
import os
import random
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import NamedTuple

import bpy  # isort: skip  (registers bmesh and mathutils)

import bmesh
import numpy as np
from mathutils import Euler, Vector
from PIL import Image

from paths import CACHE, HEIGHT_SCALE, TILE_PX

ELEVATION_DEG = math.degrees(math.atan(1 / HEIGHT_SCALE))
SUN_FROM = (-0.36, 0.3, 1.0)


class Light(NamedTuple):
    """The daylight a sprite is rendered in.

    Attributes:
        sun: Strength of the sun lamp.
        angle: Apparent size of the sun in degrees; larger means softer shadows.
        tone: Colour of the sun.
        sky: Strength of the sky.
    """

    sun: float
    angle: float
    tone: tuple[float, float, float]
    sky: float


# Under the roof the daylight is broad and soft; outside, a high sun throws crisp shadows.
LIGHTS = {
    "hall": Light(sun=1.9, angle=30, tone=(1.0, 0.94, 0.85), sky=0.85),
    "outdoor": Light(sun=4.3, angle=2.5, tone=(1.0, 0.95, 0.86), sky=0.95),
}

Vec3 = Sequence[float]
# A model builder: it adds its parts to the scene around the origin.
Build = Callable[[], None]


@dataclass
class Sprite:
    """A rendered image and where its top-left corner sits relative to the origin, in tiles."""

    image: Image.Image
    x: float
    y: float
    ratio: float


# --------------------------------------------------------------------------- scene


def reset(samples: int = 64, has_ground: bool = True, light: str = "hall") -> None:
    """Empty the file and set up the renderer, the light and the shadow-catching ground.

    Args:
        samples: Path-tracing samples a pixel.
        has_ground: Whether to add the plane that only catches shadows.
        light: A key of ``LIGHTS``.
    """
    rays = LIGHTS[light]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _MATERIALS.clear()
    _LIBRARY.clear()
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.03
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.adaptive_min_samples = 8
    scene.cycles.transparent_max_bounces = 16
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_persistent_data = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    scene.view_settings.exposure = 0.0
    world = bpy.data.worlds.new("hall")
    scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    background = nodes["Background"]
    # A bright sky overhead that falls off to a warm bounce near the horizon, as light under a
    # high roof does: this is what gives soft contact shadows and sheen on table tops.
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    ramp = nodes.new("ShaderNodeValToRGB")
    links.new(coord.outputs["Generated"], split.inputs[0])
    links.new(split.outputs["Z"], ramp.inputs[0])
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.62, 0.52, 0.44, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.86, 0.93, 1.0, 1)
    links.new(ramp.outputs[0], background.inputs[0])
    background.inputs[1].default_value = rays.sky
    # What shiny things reflect is the hall itself: dim stalls round the sides and a grey roof with
    # bright gaps. Mirroring the plain sky instead turns every steel top white.
    mirrored = nodes.new("ShaderNodeBackground")
    roof = nodes.new("ShaderNodeValToRGB")
    stops = (
        (0.0, (0.09, 0.075, 0.065)),
        (0.3, (0.2, 0.185, 0.17)),
        (0.62, (0.3, 0.3, 0.3)),
        (0.84, (0.4, 0.42, 0.44)),
        (1.0, (0.62, 0.65, 0.68)),
    )
    for index, (position, tone) in enumerate(stops):
        stop = roof.color_ramp.elements[index] if index < 2 else roof.color_ramp.elements.new(position)
        stop.position = position
        stop.color = (*tone, 1)
    links.new(split.outputs["Z"], roof.inputs[0])
    links.new(roof.outputs[0], mirrored.inputs[0])
    path = nodes.new("ShaderNodeLightPath")
    either = nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Glossy Ray"], either.inputs[0])
    links.new(background.outputs[0], either.inputs[1])
    links.new(mirrored.outputs[0], either.inputs[2])
    links.new(either.outputs[0], nodes["World Output"].inputs["Surface"])
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = rays.sun
    sun_data.angle = math.radians(rays.angle)
    sun_data.color = rays.tone
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = Vector(SUN_FROM).to_track_quat("Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    camera_data = bpy.data.cameras.new("camera")
    camera_data.type = "ORTHO"
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.clip_end = 200
    camera = bpy.data.objects.new("camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    if has_ground:
        bpy.ops.mesh.primitive_plane_add(size=60)
        ground = bpy.context.object
        ground.name = "ground"
        ground.is_shadow_catcher = True


def render_view(x0: float, x1: float, y0: float, y1: float, ratio: float, path: str) -> Image.Image:
    """Render a screen rectangle given in tiles, with ``y`` running north (up the image).

    Args:
        x0: West edge.
        x1: East edge.
        y0: South edge, in screen tiles (``y + z * HEIGHT_SCALE``).
        y1: North edge.
        ratio: Image pixels per world pixel.
        path: Where Blender writes the image.
    """
    scene = bpy.context.scene
    width = round((x1 - x0) * TILE_PX * ratio)
    height = round((y1 - y0) * TILE_PX * ratio)
    elevation = math.radians(ELEVATION_DEG)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1 / math.sin(elevation)
    scene.render.pixel_aspect_y = 1.0
    camera = scene.camera
    # With a non-square pixel the horizontal extent is width * aspect_x pixels, so the
    # orthographic scale is the world width.
    camera.data.ortho_scale = width / (TILE_PX * ratio)
    target = Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0))
    back = Vector((0, -math.cos(elevation), math.sin(elevation)))
    camera.location = target + back * 60
    camera.rotation_euler = Euler((math.radians(90 - ELEVATION_DEG), 0, 0))
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return Image.open(path).convert("RGBA").copy()


def trim(image: Image.Image, x0: float, y1: float, ratio: float, floor: int = 12) -> Sprite:
    """Crop an image to what it shows, dropping the faint halo of the shadow catcher."""
    data = np.asarray(image).copy()
    alpha = data[..., 3].astype(np.float32)
    # Ease very thin shadow to nothing instead of cutting it, so no sprite has a visible box.
    alpha = np.clip((alpha - floor) * 255 / (255 - floor), 0, 255)
    data[..., 3] = alpha.astype(np.uint8)
    rows = np.where(data[..., 3].max(axis=1) > 0)[0]
    cols = np.where(data[..., 3].max(axis=0) > 0)[0]
    if len(rows) == 0:
        return Sprite(Image.new("RGBA", (1, 1)), 0, 0, ratio)
    top, bottom, left, right = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    scale = TILE_PX * ratio
    return Sprite(Image.fromarray(data[top:bottom, left:right]), x0 + left / scale, -y1 + top / scale, ratio)


# --------------------------------------------------------------------------- materials

_MATERIALS: dict[str, bpy.types.Material] = {}
Colour = str | Sequence[float]


def linear(colour: Colour) -> tuple[float, float, float, float]:
    """Convert a ``#rrggbb`` string or an sRGB triple to linear RGBA."""
    if isinstance(colour, str):
        value = colour.lstrip("#")
        srgb = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    else:
        srgb = list(colour[:3])
    channels = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return channels[0], channels[1], channels[2], 1.0


def _new(name: str) -> tuple[bpy.types.Material, bpy.types.Node]:
    """Create an empty material and return it with its principled shader node."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    return material, material.node_tree.nodes["Principled BSDF"]


def mat(
    colour: Colour,
    rough: float = 0.5,
    metal: float = 0.0,
    coat: float = 0.0,
    sss: float = 0.0,
    emit: float = 0.0,
    alpha: float = 1.0,
    transmission: float = 0.0,
    vary: float = 0.0,
    vary_scale: float = 6.0,
    bump: float = 0.0,
    bump_scale: float = 40.0,
    second: Colour | None = None,
    streak: Vec3 | None = None,
) -> bpy.types.Material:
    """Make (or reuse) a physically based material.

    Args:
        colour: Base colour.
        rough: Roughness.
        metal: Metalness.
        coat: Clear-coat weight, for lacquer and glazed ceramic.
        sss: Subsurface weight, for skin, rice and fruit.
        emit: Emission strength, in the base colour.
        alpha: Opacity.
        transmission: Glass weight.
        vary: How far soft noise pushes the colour lighter and darker (or towards ``second``).
        vary_scale: Scale of that noise.
        bump: Bump strength.
        bump_scale: Scale of the bump noise.
        second: A second colour the noise blends towards.
        streak: Noise stretch per axis, for wood grain and brushed metal.
    """
    key = repr(
        (colour, rough, metal, coat, sss, emit, alpha, transmission, vary, vary_scale, bump, bump_scale, second, streak)
    )
    if key in _MATERIALS:
        return _MATERIALS[key]
    material, bsdf = _new(f"m{len(_MATERIALS)}")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    base = linear(colour)
    bsdf.inputs["Base Color"].default_value = base
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    bsdf.inputs["Alpha"].default_value = alpha
    bsdf.inputs["Transmission Weight"].default_value = transmission
    if sss:
        bsdf.inputs["Subsurface Weight"].default_value = sss
        bsdf.inputs["Subsurface Radius"].default_value = (0.02, 0.01, 0.006)
        bsdf.inputs["Subsurface Scale"].default_value = 1.0
    if emit:
        bsdf.inputs["Emission Color"].default_value = base
        bsdf.inputs["Emission Strength"].default_value = emit
    if vary or bump:
        coord = nodes.new("ShaderNodeTexCoord")
        source = coord.outputs["Object"]
        if streak:
            mapping = nodes.new("ShaderNodeMapping")
            mapping.inputs["Scale"].default_value = streak
            links.new(source, mapping.inputs[0])
            source = mapping.outputs[0]
        if vary:
            noise = nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = vary_scale
            noise.inputs["Detail"].default_value = 5
            links.new(source, noise.inputs["Vector"])
            ramp = nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = 0.32
            ramp.color_ramp.elements[1].position = 0.68
            dark = linear(second) if second else (*(c * (1 - vary) for c in base[:3]), 1)
            light = base if second else (*(min(1, c * (1 + vary)) for c in base[:3]), 1)
            ramp.color_ramp.elements[0].color = dark
            ramp.color_ramp.elements[1].color = light
            links.new(noise.outputs[0], ramp.inputs[0])
            links.new(ramp.outputs[0], bsdf.inputs["Base Color"])
        if bump:
            grain = nodes.new("ShaderNodeTexNoise")
            grain.inputs["Scale"].default_value = bump_scale
            grain.inputs["Detail"].default_value = 4
            links.new(source, grain.inputs["Vector"])
            node = nodes.new("ShaderNodeBump")
            node.inputs["Strength"].default_value = bump
            node.inputs["Distance"].default_value = 0.01
            links.new(grain.outputs[0], node.inputs["Height"])
            links.new(node.outputs[0], bsdf.inputs["Normal"])
    _MATERIALS[key] = material
    return material


def image_mat(
    path: str, rough: float = 0.4, emit: float = 0.0, coat: float = 0.0, scale: float = 1.0
) -> bpy.types.Material:
    """Make a material showing an image through the object's UV map (signs, menus, posters)."""
    key = f"image:{path}:{rough}:{emit}:{coat}:{scale}"
    if key in _MATERIALS:
        return _MATERIALS[key]
    material, bsdf = _new(f"i{len(_MATERIALS)}")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    if scale != 1:
        coord = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (scale, scale, scale)
        links.new(coord.outputs["UV"], mapping.inputs[0])
        links.new(mapping.outputs[0], texture.inputs[0])
    links.new(texture.outputs[0], bsdf.inputs["Base Color"])
    links.new(texture.outputs[1], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    if emit:
        links.new(texture.outputs[0], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    _MATERIALS[key] = material
    return material


def scanned(
    name: str,
    size: float = 1.0,
    tint: Colour | None = None,
    tint_amount: float = 0.0,
    rough_shift: float = 0.0,
    bump: float = 1.0,
    offset: Vec3 = (0, 0, 0),
    saturation: float = 1.0,
    value: float = 1.0,
    rotate: Vec3 = (0, 0, 0),
) -> bpy.types.Material:
    """Make a box-projected material from a scanned texture set, ``size`` tiles across."""
    key = repr(("scan", name, size, tint, tint_amount, rough_shift, bump, offset, saturation, value, rotate))
    if key in _MATERIALS:
        return _MATERIALS[key]
    folder = os.path.join(CACHE, "tx", name, "textures")
    files = {
        part: os.path.join(folder, f)
        for f in os.listdir(folder)
        for part in ("diff", "rough", "nor_gl", "arm")
        if f"_{part}_" in f
    }
    material, bsdf = _new(f"s{len(_MATERIALS)}")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    coord = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1 / size,) * 3
    mapping.inputs["Location"].default_value = offset
    mapping.inputs["Rotation"].default_value = rotate
    links.new(coord.outputs["Object"], mapping.inputs[0])

    def texture(part: str, is_colour: bool) -> bpy.types.Node | None:
        """Load one map of the scan as an image node, or return None when the scan lacks it."""
        if part not in files:
            return None
        node = nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.abspath(files[part]), check_existing=True)
        if not is_colour:
            node.image.colorspace_settings.name = "Non-Color"
        node.projection = "BOX"
        node.projection_blend = 0.1
        links.new(mapping.outputs[0], node.inputs[0])
        return node

    diffuse = texture("diff", True)
    if not diffuse:
        raise FileNotFoundError(f"the scan {name} has no colour map")
    colour_out = diffuse.outputs[0]
    if saturation != 1 or value != 1:
        hsv = nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = saturation
        hsv.inputs["Value"].default_value = value
        links.new(colour_out, hsv.inputs["Color"])
        colour_out = hsv.outputs[0]
    if tint is not None:
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "COLOR" if tint_amount < 0 else "MULTIPLY"
        mix.inputs[0].default_value = abs(tint_amount)
        links.new(colour_out, mix.inputs[6])
        mix.inputs[7].default_value = linear(tint)
        colour_out = mix.outputs[2]
    links.new(colour_out, bsdf.inputs["Base Color"])
    rough = texture("rough", False) or texture("arm", False)
    if rough:
        shift = nodes.new("ShaderNodeMath")
        shift.inputs[1].default_value = rough_shift
        shift.use_clamp = True
        # An "arm" map packs occlusion, roughness and metalness in red, green and blue.
        channels = nodes.new("ShaderNodeSeparateColor")
        links.new(rough.outputs[0], channels.inputs[0])
        links.new(channels.outputs[1], shift.inputs[0])
        links.new(shift.outputs[0], bsdf.inputs["Roughness"])
    normal = texture("nor_gl", False)
    if normal and bump:
        node = nodes.new("ShaderNodeNormalMap")
        node.inputs["Strength"].default_value = bump
        links.new(normal.outputs[0], node.inputs["Color"])
        links.new(node.outputs[0], bsdf.inputs["Normal"])
    _MATERIALS[key] = material
    return material


def tiles(
    colour: Colour,
    grout: Colour = "#8f8a80",
    size: float = 0.1,
    second: Colour | None = None,
    rough: float = 0.18,
    height: float | None = None,
    gap: float = 0.035,
    is_checker: bool = False,
) -> bpy.types.Material:
    """Make glazed wall or floor tile, box-projected so it runs straight on every face."""
    key = repr(("tile", colour, grout, size, second, rough, height, gap, is_checker))
    if key in _MATERIALS:
        return _MATERIALS[key]
    material, bsdf = _new(f"t{len(_MATERIALS)}")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    coord = nodes.new("ShaderNodeTexCoord")
    geometry = nodes.new("ShaderNodeNewGeometry")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], split.inputs[0])
    normal = nodes.new("ShaderNodeSeparateXYZ")
    # Object space, so the tiling stays straight when a piece is turned.
    local = nodes.new("ShaderNodeVectorTransform")
    local.vector_type = "NORMAL"
    local.convert_from = "WORLD"
    local.convert_to = "OBJECT"
    links.new(geometry.outputs["True Normal"], local.inputs[0])
    links.new(local.outputs[0], normal.inputs[0])

    def pick(axis: str, limit: float = 0.7) -> bpy.types.NodeSocket:
        """Give 1 where the face looks along ``axis`` and 0 elsewhere."""
        absolute = nodes.new("ShaderNodeMath")
        absolute.operation = "ABSOLUTE"
        links.new(normal.outputs[axis], absolute.inputs[0])
        above = nodes.new("ShaderNodeMath")
        above.operation = "GREATER_THAN"
        above.inputs[1].default_value = limit
        links.new(absolute.outputs[0], above.inputs[0])
        return above.outputs[0]

    def choose(mask: bpy.types.NodeSocket, yes: bpy.types.NodeSocket, no: bpy.types.NodeSocket) -> bpy.types.NodeSocket:
        """Route one of two sockets on, by the mask."""
        node = nodes.new("ShaderNodeMix")
        links.new(mask, node.inputs[0])
        links.new(no, node.inputs[2])
        links.new(yes, node.inputs[3])
        return node.outputs[0]

    across = choose(pick("X"), split.outputs["Y"], split.outputs["X"])
    up = choose(pick("Z"), split.outputs["Y"], split.outputs["Z"])
    combine = nodes.new("ShaderNodeCombineXYZ")
    links.new(across, combine.inputs[0])
    links.new(up, combine.inputs[1])
    brick = nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0 if height is None or height == size else 0.5
    brick.inputs["Scale"].default_value = 1
    brick.inputs["Brick Width"].default_value = size
    brick.inputs["Row Height"].default_value = height or size
    brick.inputs["Mortar Size"].default_value = size * gap
    brick.inputs["Mortar Smooth"].default_value = 0.3
    brick.inputs["Color1"].default_value = linear(colour)
    base = linear(colour)
    brick.inputs["Color2"].default_value = linear(second) if second else (*(c * 0.86 for c in base[:3]), 1)
    brick.inputs["Mortar"].default_value = linear(grout)
    links.new(combine.outputs[0], brick.inputs[0])
    out = brick.outputs[0]
    if is_checker:
        checker = nodes.new("ShaderNodeTexChecker")
        checker.inputs["Scale"].default_value = 1 / size
        checker.inputs["Color1"].default_value = linear(colour)
        checker.inputs["Color2"].default_value = linear(second or "#ffffff")
        nudge = nodes.new("ShaderNodeVectorMath")
        nudge.inputs[1].default_value = (1e-4, 1e-4, 1e-4)
        links.new(combine.outputs[0], nudge.inputs[0])
        links.new(nudge.outputs[0], checker.inputs[0])
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        links.new(brick.outputs[1], mix.inputs[0])
        links.new(checker.outputs[0], mix.inputs[6])
        mix.inputs[7].default_value = linear(grout)
        out = mix.outputs[2]
    links.new(out, bsdf.inputs["Base Color"])
    ramp = nodes.new("ShaderNodeMapRange")
    ramp.inputs[3].default_value = rough
    ramp.inputs[4].default_value = 0.8
    links.new(brick.outputs[1], ramp.inputs[0])
    links.new(ramp.outputs[0], bsdf.inputs["Roughness"])
    bump = nodes.new("ShaderNodeBump")
    bump.invert = True
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.004
    links.new(brick.outputs[1], bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    _MATERIALS[key] = material
    return material


def steel(rough: float = 0.28, tone: Colour = "#c9ccce") -> bpy.types.Material:
    """Brushed stainless steel."""
    return mat(tone, rough=rough, metal=1.0, vary=0.08, vary_scale=5, bump=0.08, bump_scale=30, streak=(1, 14, 14))


def chrome() -> bpy.types.Material:
    """Polished tube steel."""
    return mat("#d8dadc", rough=0.12, metal=1.0)


def wood(
    colour: Colour = "#a5703f", second: Colour = "#7a4d28", rough: float = 0.45, axis: str = "x"
) -> bpy.types.Material:
    """Varnished timber with its grain along an axis."""
    streak = {"x": (0.7, 9, 9), "y": (9, 0.7, 9), "z": (9, 9, 0.7)}[axis]
    return mat(
        colour, rough=rough, coat=0.15, vary=0.5, vary_scale=3.2, bump=0.15, bump_scale=9, second=second, streak=streak
    )


def plastic(colour: Colour, rough: float = 0.32) -> bpy.types.Material:
    """Moulded plastic."""
    return mat(colour, rough=rough, coat=0.1, sss=0.03)


def glass(tint: Colour = "#eef6f4") -> bpy.types.Material:
    """Clear glass, thin enough to see through without refraction noise."""
    return mat(tint, rough=0.03, alpha=0.18, coat=1.0)


# --------------------------------------------------------------------------- geometry


def _link(name: str, mesh: bpy.types.Mesh, material: bpy.types.Material | None) -> bpy.types.Object:
    """Add a mesh to the scene with its material."""
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if material:
        mesh.materials.append(material)
    return obj


def from_bmesh(
    bm: bmesh.types.BMesh, material: bpy.types.Material | None, is_smooth: bool = True, name: str = "part"
) -> bpy.types.Object:
    """Turn a bmesh into a scene object."""
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if is_smooth:
        for polygon in mesh.polygons:
            polygon.use_smooth = True
    return _link(name, mesh, material)


def _smooth_by_angle(obj: bpy.types.Object, degrees: float = 35) -> None:
    """Shade an object smooth, keeping edges sharper than the angle crisp."""
    obj.data.set_sharp_from_angle(angle=math.radians(degrees))


def box(
    centre: Vec3, size: Vec3, material: bpy.types.Material, bevel: float = 0.012, turn: float = 0.0, segments: int = 2
) -> bpy.types.Object:
    """Add a box by its centre and size, with rounded edges; ``turn`` rotates it about z."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    limit = min(size) * 0.49
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, limit), segments=segments, affect="EDGES", profile=0.5)
    obj = from_bmesh(bm, material)
    _smooth_by_angle(obj, 40)
    obj.location = centre
    obj.rotation_euler.z = turn
    return obj


def slab(
    x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, material: bpy.types.Material, bevel: float = 0.012
) -> bpy.types.Object:
    """Add a box by its extents."""
    return box(
        ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), material, bevel
    )


def cylinder(
    centre: Vec3,
    radius: float,
    height: float,
    material: bpy.types.Material,
    top: float | None = None,
    bevel: float = 0.006,
    sides: int = 40,
) -> bpy.types.Object:
    """Add an upright cylinder or cone standing on ``centre``."""
    end = radius if top is None else top
    edge = min(bevel, height * 0.45, max(radius, end) * 0.45)
    profile = [
        (0, 0),
        (radius - edge, 0),
        (radius, edge),
        (end, height - edge),
        (max(0, end - edge), height),
        (0, height),
    ]
    obj = lathe(profile, material, sides=sides)
    obj.location = centre
    return obj


def lathe(
    profile: Iterable[Sequence[float]], material: bpy.types.Material, sides: int = 48, angle: float = 40
) -> bpy.types.Object:
    """Revolve a list of (radius, z) points about z."""
    points = list(profile)
    bm = bmesh.new()
    rings: list[list[bmesh.types.BMVert]] = []
    for radius, z in points:
        if radius <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
            continue
        rings.append(
            [
                bm.verts.new(
                    (radius * math.cos(2 * math.pi * i / sides), radius * math.sin(2 * math.pi * i / sides), z)
                )
                for i in range(sides)
            ]
        )
    for lower, upper in pairwise(rings):
        if len(lower) == 1 and len(upper) == 1:
            continue
        for i in range(sides):
            j = (i + 1) % sides
            if len(lower) == 1:
                bm.faces.new((lower[0], upper[j], upper[i]))
            elif len(upper) == 1:
                bm.faces.new((lower[i], lower[j], upper[0]))
            else:
                bm.faces.new((lower[i], lower[j], upper[j], upper[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    obj = from_bmesh(bm, material)
    _smooth_by_angle(obj, angle)
    return obj


def tube(
    points: Sequence[Vec3],
    radius: float,
    material: bpy.types.Material,
    is_smooth: bool = True,
    is_closed: bool = False,
    taper: Sequence[float] | None = None,
) -> bpy.types.Object:
    """Sweep a round tube along points; ``taper`` gives a radius multiplier per point."""
    curve = bpy.data.curves.new("tube", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.use_fill_caps = True
    curve.resolution_u = 8
    spline = curve.splines.new("NURBS" if is_smooth and len(points) > 2 else "POLY")
    spline.points.add(len(points) - 1)
    for index, point in enumerate(points):
        spline.points[index].co = (*point, 1)
        if taper:
            spline.points[index].radius = taper[index]
    if spline.type == "NURBS":
        spline.order_u = min(4, len(points))
        spline.use_endpoint_u = not is_closed
    spline.use_cyclic_u = is_closed
    curve.materials.append(material)
    obj = bpy.data.objects.new("tube", curve)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def ball(
    centre: Vec3, radius: float | Vec3, material: bpy.types.Material, detail: int = 3, lumps: float = 0.0, seed: int = 0
) -> bpy.types.Object:
    """Add an ellipsoid, optionally lumpy (fried food, dumplings, stones)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    size = (radius,) * 3 if isinstance(radius, (int, float)) else tuple(radius)
    if lumps:
        rng = random.Random(seed)
        waves = [
            (
                Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized() * rng.uniform(2, 6),
                rng.uniform(0, 6),
            )
            for _ in range(9)
        ]
        for vert in bm.verts:
            amount = sum(math.sin(vert.co.dot(direction) + phase) for direction, phase in waves) / len(waves)
            vert.co *= 1 + amount * lumps * 2.2
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    obj = from_bmesh(bm, material)
    obj.location = centre
    return obj


def sheet(corners: Sequence[Vec3], material: bpy.types.Material) -> bpy.types.Object:
    """Add one quad with a 0-1 UV map: bottom-left, bottom-right, top-right, top-left."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new(corner) for corner in corners])
    layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1)), strict=True):
        loop[layer].uv = uv
    return from_bmesh(bm, material, is_smooth=False)


def poster(
    centre: Vec3, width: float, height: float, material: bpy.types.Material, face: str = "south", lean: float = 0.0
) -> bpy.types.Object:
    """Add an upright picture facing a compass direction, or lying flat (``up``)."""
    w, h = width / 2, height / 2
    if face == "up":
        obj = sheet([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], material)
    else:
        obj = sheet([(-w, 0, -h), (w, 0, -h), (w, 0, h), (-w, 0, h)], material)
        obj.rotation_euler = Euler(
            (-lean, 0, {"south": 0, "east": math.pi / 2, "north": math.pi, "west": -math.pi / 2}[face])
        )
    obj.location = centre
    return obj


def prism(
    outline: Sequence[Sequence[float]], z0: float, z1: float, material: bpy.types.Material, bevel: float = 0.006
) -> bpy.types.Object:
    """Extrude a flat outline from ``z0`` to ``z1``."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, y, z0)) for x, y in outline])
    extruded = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(
        bm, vec=(0, 0, z1 - z0), verts=[v for v in extruded["geom"] if isinstance(v, bmesh.types.BMVert)]
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if bevel:
        bmesh.ops.bevel(
            bm,
            geom=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6],
            offset=bevel,
            segments=2,
            affect="EDGES",
        )
    obj = from_bmesh(bm, material)
    _smooth_by_angle(obj, 35)
    return obj


def rounded(
    width: float, depth: float, radius: float, steps: int = 8, cx: float = 0, cy: float = 0
) -> list[tuple[float, float]]:
    """Outline of a rounded rectangle, anticlockwise."""
    radius = min(radius, width / 2 - 1e-4, depth / 2 - 1e-4)
    out = []
    for quarter, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(steps + 1):
            a = math.pi / 2 * (quarter + i / steps)
            out.append(
                (
                    cx + sx * (width / 2 - radius) + radius * math.cos(a),
                    cy + sy * (depth / 2 - radius) + radius * math.sin(a),
                )
            )
    return out


def disc(radius_x: float, radius_y: float, steps: int = 64) -> list[tuple[float, float]]:
    """Outline of an ellipse."""
    return [
        (radius_x * math.cos(2 * math.pi * i / steps), radius_y * math.sin(2 * math.pi * i / steps))
        for i in range(steps)
    ]


def text(
    content: str, centre: Vec3, size: float, material: bpy.types.Material, face: str = "south", depth: float = 0.01
) -> bpy.types.Object:
    """Add raised lettering."""
    curve = bpy.data.curves.new("text", "FONT")
    curve.body = content
    curve.size = size
    curve.extrude = depth
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.materials.append(material)
    obj = bpy.data.objects.new("text", curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = centre
    if face != "up":
        obj.rotation_euler = Euler(
            (math.pi / 2, 0, {"south": 0, "east": math.pi / 2, "north": math.pi, "west": -math.pi / 2}[face])
        )
    return obj


# --------------------------------------------------------------------------- groups and library


def created_since(before: set[bpy.types.Object]) -> list[bpy.types.Object]:
    """List the objects added after a snapshot of ``bpy.data.objects``."""
    return [obj for obj in bpy.data.objects if obj not in before]


def group(
    build: Callable[[], object],
    at: Vec3 = (0, 0, 0),
    turn: float = 0.0,
    scale: float | Vec3 = 1.0,
    tilt: tuple[float, float] = (0, 0),
) -> bpy.types.Object:
    """Run a builder and parent what it adds to one empty, then place the empty."""
    before = set(bpy.data.objects)
    build()
    parent = bpy.data.objects.new("group", None)
    bpy.context.scene.collection.objects.link(parent)
    for obj in created_since(before):
        if obj is not parent and obj.parent is None:
            obj.parent = parent
    parent.location = at
    parent.rotation_euler = Euler((tilt[0], tilt[1], turn))
    parent.scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return parent


# Imported scans by folder name and the filter that chose among their objects.
_LIBRARY: dict[tuple[str, Callable[[str], bool] | None], bpy.types.Collection] = {}


def model(
    name: str,
    at: Vec3 = (0, 0, 0),
    height: float | None = None,
    width: float | None = None,
    turn: float = 0.0,
    scale: float = 1.0,
    only: Callable[[str], bool] | None = None,
    tilt: tuple[float, float] = (0, 0),
) -> bpy.types.Object:
    """Place a scanned model standing on ``at``, scaled to a height or width in tiles.

    Args:
        name: The library folder.
        at: Where the middle of its base goes.
        height: Target height.
        width: Target width, used when no height is given.
        turn: Rotation about z.
        scale: Extra scale on top.
        only: Keeps the mesh objects whose name passes (sets often hold several plants).
        tilt: Rotation about x and y.
    """
    key = (name, only)
    if key not in _LIBRARY:
        folder = os.path.join(CACHE, "ph", name)
        source = next(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(".gltf"))
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.abspath(source))
        collection = bpy.data.collections.new(name)
        for obj in created_since(before):
            for owner in list(obj.users_collection):
                owner.objects.unlink(obj)
            if only and obj.type == "MESH" and not only(obj.name):
                continue
            collection.objects.link(obj)
        _LIBRARY[key] = collection
    collection = _LIBRARY[key]
    bpy.context.view_layer.update()
    low, high = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for obj in collection.objects:
        if obj.type != "MESH":
            continue
        # The objects are outside the view layer, so compose their matrices by hand.
        matrix = obj.matrix_basis.copy()
        parent = obj.parent
        while parent:
            matrix = parent.matrix_basis @ matrix
            parent = parent.parent
        for corner in obj.bound_box:
            point = matrix @ Vector(corner)
            low = Vector(map(min, low, point))
            high = Vector(map(max, high, point))
    size = high - low
    factor = scale * (height / size.z if height else width / max(size.x, size.y) if width else 1)
    collection.instance_offset = ((low.x + high.x) / 2, (low.y + high.y) / 2, low.z)
    instance = bpy.data.objects.new(name, None)
    instance.instance_type = "COLLECTION"
    instance.instance_collection = collection
    instance.location = at
    instance.rotation_euler = Euler((tilt[0], tilt[1], turn))
    instance.scale = (factor,) * 3
    bpy.context.scene.collection.objects.link(instance)
    return instance


def scatter(count: int, place: Callable[[random.Random, int], bpy.types.Object | None], seed: int = 1) -> None:
    """Call a placer ``count`` times with one seeded generator."""
    rng = random.Random(seed)
    for index in range(count):
        place(rng, index)
