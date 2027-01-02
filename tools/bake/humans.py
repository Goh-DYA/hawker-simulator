"""Build, dress and pose people for the bake from the CC0 MakeHuman base mesh and assets.

The MPFB add-on generates the bodies; only the rendered pictures ship. Poses are given as
rotations about the figure's own axes (x to its left, y behind it, z up), each carried by the
joints above it, so one table of joint angles drives every body.
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise

import bpy  # isort: skip  (registers mathutils)

import numpy as np
from mathutils import Matrix
from PIL import Image

from kit import Vector, bmesh, box, created_since, from_bmesh, group, linear, mat, prism, rounded, tube
from paths import CACHE

ASSETS = os.path.join(CACHE, "mhassets")
ADDON = "bl_ext.user_default.mpfb"


@dataclass(frozen=True)
class Look:
    """One person: body, face, hair and clothes.

    Attributes:
        name: Sheet name.
        gender: 0 female to 1 male.
        age: MakeHuman age, 0.5 for a young adult to 1.0 for old.
        race: Weights of the asian, african and caucasian head shapes.
        skin: Skin asset.
        hair: Hair asset, or none when covered.
        hair_colour: Hair tint.
        wear: Clothing assets with an optional tint, inner first.
        weight: Body weight, 0.5 average.
        height: Body height, 0.5 average.
        muscle: Muscle, 0.5 average.
        skin_tone: Tint multiplied over the skin.
        extras: Hand-made additions such as a headscarf, glasses, an apron or a cap.
    """

    name: str
    gender: float
    age: float
    race: tuple[float, float, float]
    skin: str
    hair: str | None
    hair_colour: str
    wear: tuple[tuple[str, str | None], ...]
    weight: float = 0.5
    height: float = 0.5
    muscle: float = 0.5
    skin_tone: tuple[str, float] | None = None
    extras: tuple[tuple[str, str], ...] = field(default=())


def enable() -> None:
    """Switch the MPFB add-on on in the current file."""
    import addon_utils

    addon_utils.enable(ADDON, default_set=True)


def _tint(
    material: bpy.types.Material,
    colour: str,
    mode: str = "MULTIPLY",
    amount: float = 1.0,
    saturation: float = 1.0,
    value: float = 1.0,
) -> None:
    """Recolour a textured material through its base colour input."""
    nodes, links = material.node_tree.nodes, material.node_tree.links
    for bsdf in [n for n in nodes if n.type == "BSDF_PRINCIPLED"]:
        socket = bsdf.inputs["Base Color"]
        source = socket.links[0].from_socket if socket.links else None
        hue = nodes.new("ShaderNodeHueSaturation")
        hue.inputs["Saturation"].default_value = saturation
        hue.inputs["Value"].default_value = value
        if source:
            links.new(source, hue.inputs["Color"])
        else:
            hue.inputs["Color"].default_value = socket.default_value
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = mode
        mix.inputs[0].default_value = amount
        links.new(hue.outputs[0], mix.inputs[6])
        mix.inputs[7].default_value = linear(colour)
        links.new(mix.outputs[2], socket)


def create(look: Look) -> bpy.types.Object:
    """Make a dressed, rigged person standing at the origin and return the rig."""
    from importlib import import_module

    human_service = import_module(f"{ADDON}.services.humanservice").HumanService
    target_service = import_module(f"{ADDON}.services.targetservice").TargetService
    macro = target_service.get_default_macro_info_dict()
    macro.update(gender=look.gender, age=look.age, weight=look.weight, height=look.height, muscle=look.muscle)
    macro["race"] = dict(zip(("asian", "african", "caucasian"), look.race, strict=True))
    before = set(bpy.data.objects)
    body = human_service.create_human(macro_detail_dict=macro)
    rig = human_service.add_builtin_rig(body, "default")
    human_service.set_character_skin(
        os.path.join(ASSETS, "skins", look.skin, f"{look.skin}.mhmat"), body, skin_type="MAKESKIN"
    )
    if look.skin_tone:
        for slot in body.material_slots:
            _tint(slot.material, look.skin_tone[0], value=look.skin_tone[1])

    def add(kind: str, folder: str, name: str) -> bpy.types.Object:
        """Fit one asset to the body and return its mesh."""
        known = set(bpy.data.objects)
        human_service.add_mhclo_asset(
            os.path.join(ASSETS, folder, name, f"{name}.mhclo"),
            body,
            asset_type=kind,
            subdiv_levels=0,
            material_type="MAKESKIN",
        )
        return next(o for o in bpy.data.objects if o not in known and o.type == "MESH")

    add("Eyes", "eyes", "high-poly")
    add("Eyebrows", "eyebrows", "eyebrow001")
    if look.hair:
        hair = add("Hair", "hair", look.hair)
        for slot in hair.material_slots:
            _tint(
                slot.material,
                look.hair_colour,
                saturation=0.1,
                value=_lift(slot.material, 0.75, 16.0) if look.hair_colour > "#777777" else 1.7,
            )
    for name, tone in look.wear:
        cloth = add("Clothes", "clothes", name)
        if tone and name in TEES:
            _swap_diffuse(cloth, recolour_tee(name, tone))
        elif tone:
            for slot in cloth.material_slots:
                _tint(slot.material, tone, saturation=0.12, value=_lift(slot.material))
        if name in LONG_SKIRTS:
            straighten_skirt(cloth, rig)
            # A plain weave: the asset's own dense print turns to noise at sprite size.
            cloth.data.materials.clear()
            cloth.data.materials.append(
                mat(tone or "#4a4a52", rough=0.85, vary=0.12, vary_scale=5, bump=0.25, bump_scale=90)
            )
    for kind, tone in look.extras:
        EXTRAS[kind](body, rig, tone)
    # Skin scattering is invisible at sprite size and slow to render.
    for obj in created_since(before):
        for slot in obj.material_slots:
            for node in slot.material.node_tree.nodes if slot.material and slot.material.use_nodes else ():
                if node.type == "BSDF_PRINCIPLED":
                    for link in list(node.inputs["Subsurface Weight"].links):
                        slot.material.node_tree.links.remove(link)
                    node.inputs["Subsurface Weight"].default_value = 0
    return rig


# Skirts whose flared, pointed hems are turned into the straight fall of a baju kurung or sarong.
LONG_SKIRTS = {"toigo_long_full_skirt"}


def _lift(material: bpy.types.Material, target: float = 0.62, most: float = 24.0) -> float:
    """How much to brighten a texture so that a tint over it comes out near the chosen colour."""
    queue = [n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]
    queue = [link.from_node for n in queue for link in n.inputs["Base Color"].links]
    while queue:
        node = queue.pop()
        if node.type != "TEX_IMAGE" or not node.image:
            queue += [link.from_node for socket in node.inputs for link in socket.links]
            continue
        picture = Image.open(bpy.path.abspath(node.image.filepath)).convert("RGBA").resize((128, 128))
        pixels = np.asarray(picture).astype(np.float32) / 255
        light = pixels[..., :3] @ np.array([0.3, 0.59, 0.11])
        seen = light[(pixels[..., 3] > 0.5) & (light > 0.02)]
        if seen.size:
            # The node works on linear light.
            return float(np.clip(target / max(0.01, float(np.median(seen)) ** 2.2), 0.7, most))
    return 1.7


def straighten_skirt(cloth: bpy.types.Object, rig: bpy.types.Object) -> None:
    """Narrow a full skirt towards the ankles and level its hem."""
    hip = _joint(rig, "upperleg01.L").z
    points = cloth.data.vertices
    # The assets lie with the figure's height on z once their own transform is applied.
    world = cloth.matrix_world
    back = world.inverted()
    spots = [world @ v.co for v in points]
    low = min(p.z for p in spots)
    hem = low + 0.035
    for vert, spot in zip(points, spots, strict=True):
        t = min(1.0, max(0.0, (hip + 0.02 - spot.z) / (hip - low)))
        reach = math.hypot(spot.x, spot.y - 0.02)
        limit = 0.2 - 0.03 * t
        # Folds stay, but shallow: the cloth hangs inside a soft limit instead of standing out.
        narrow = 1.0 if t <= 0 or reach < 1e-6 else (limit * (1 - math.exp(-reach / limit)) * 1.28) / reach
        narrow = 1 + (min(1.0, narrow) - 1) * min(1.0, t * 3)
        spot.x, spot.y = spot.x * narrow, 0.02 + (spot.y - 0.02) * narrow
        spot.z = max(spot.z, hem + 0.004 * math.sin(spot.x * 60))
        vert.co = back @ spot


# Outfits whose texture holds a printed tee above plain jeans: the shirt panels are the top strip
# and, on some, the right-hand strip. The value says which texture axis runs down the shirt.
TEES = {
    "female_casualsuit01": "x",
    "female_casualsuit02": "x",
    "male_casualsuit02": "y",
    "male_casualsuit04": "y",
    "male_casualsuit06": "y",
}


def recolour_tee(name: str, tone: str) -> str:
    """Repaint the shirt of a tee-and-jeans texture, dropping its logo.

    ``tone`` is ``#rrggbb``, optionally followed by a pattern and its colour, for example
    ``#f2efe6:stripe:#2b4a78``. Patterns are ``stripe``, ``check`` and ``print``. A second colour
    after a slash dyes the jeans, for example ``#f2efe6/#8f8265``.

    The result stays in the cache's ``tints`` folder; empty it after changing this function.
    """
    tone_, _, trousers = tone.partition("/")
    colour, pattern, second = [*tone_.split(":"), "", ""][:3]
    folder = os.path.join(CACHE, "tints")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}-{tone.replace('#', '').replace(':', '-').replace('/', '_')}.png")
    if os.path.exists(path):
        return path
    source = (
        Image.open(os.path.join(ASSETS, "clothes", name, f"{name}_diffuse.png"))
        .convert("RGB")
        .resize((1024, 1024), Image.Resampling.LANCZOS)
    )
    pixels = np.asarray(source).astype(np.float32) / 255
    size = pixels.shape[0]
    down, across = np.mgrid[0:size, 0:size] / size
    is_shirt = (down < 0.408) | (across > (0.755 if name != "male_casualsuit06" else 0.76))
    light = pixels @ np.array([0.3, 0.59, 0.11])
    if name == "male_casualsuit06":
        plain = np.abs(light - 0.8) < 0.09
        shade = np.where(plain, light / 0.81, 1.0)
    else:
        plain = (pixels[..., 2] > pixels[..., 0] * 1.7) & (light > 0.22)
        shade = np.where(plain, light / 0.345, 1.0)
    shade = 1 + (shade - 1) * 0.8
    base = np.array([int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)])
    paint = np.broadcast_to(base, pixels.shape).copy()
    if pattern:
        other = np.array([int(second[i : i + 2], 16) / 255 for i in (1, 3, 5)])
        along = across if TEES[name] == "x" else down
        if pattern == "stripe":
            mask = (along * 34) % 1 < 0.42
        elif pattern == "check":
            mask = ((along * 26) % 1 < 0.3) | (((down if TEES[name] == "x" else across) * 26) % 1 < 0.3)
        else:
            rng = np.random.default_rng(len(name) + int(second[1:3], 16))
            mask = np.zeros((size, size), bool)
            for cx, cy, r in zip(rng.random(420), rng.random(420), rng.uniform(0.006, 0.014, 420), strict=True):
                angle = np.arctan2(down - cy, across - cx)
                mask |= np.hypot(down - cy, across - cx) < r * (0.65 + 0.35 * np.cos(5 * angle))
        paint[mask] = other
    pixels[is_shirt] = np.clip(paint * shade[..., None], 0, 1)[is_shirt]
    if trousers:
        dye = np.array([int(trousers[i : i + 2], 16) / 255 for i in (1, 3, 5)])
        legs = ~is_shirt
        # Worn denim is far more uneven than drill or wool, so its shading is kept at half strength.
        shade = 1 + (light / max(0.05, float(np.median(light[legs]))) - 1) * 0.45
        pixels[legs] = np.clip(dye * shade[..., None], 0, 1)[legs]
    Image.fromarray((pixels * 255).astype(np.uint8)).save(path)
    return path


def _swap_diffuse(obj: bpy.types.Object, path: str) -> None:
    """Point a garment's base-colour texture at another image."""
    for slot in obj.material_slots:
        for node in slot.material.node_tree.nodes:
            if node.type == "TEX_IMAGE" and node.image and "diffuse" in node.image.filepath.lower():
                node.image = bpy.data.images.load(path, check_existing=True)


# --------------------------------------------------------------------------- hand-made extras


def _shell(
    body: bpy.types.Object,
    rig: bpy.types.Object,
    keep: Callable[[Vector, Vector], bool],
    offset: Callable[[Vector, Vector], float],
    material: bpy.types.Material,
    smooth: int,
    name: str,
) -> bpy.types.Object:
    """Copy part of the undressed body as a skinned garment, pushed out along its normals.

    Args:
        body: The body mesh.
        rig: Its armature.
        keep: Whether a vertex (position, normal) belongs to the garment.
        offset: How far to push it out.
        material: The cloth.
        smooth: Smoothing passes, which turn ears and noses into draped cloth.
        name: Object name.
    """
    hidden = [m for m in body.modifiers if m.show_viewport]
    for modifier in hidden:
        modifier.show_viewport = False
    bpy.context.view_layer.update()
    mesh = bpy.data.meshes.new_from_object(
        body.evaluated_get(bpy.context.evaluated_depsgraph_get()),
        preserve_all_data_layers=True,
        depsgraph=bpy.context.evaluated_depsgraph_get(),
    )
    for modifier in hidden:
        modifier.show_viewport = True
    skin = body.vertex_groups["body"].index
    real = {v.index for v in mesh.vertices if any(g.group == skin for g in v.groups)}
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in real or not keep(v.co, v.normal)], context="VERTS")
    for _ in range(smooth):
        bmesh.ops.smooth_vert(
            bm,
            verts=[v for v in bm.verts if not v.is_boundary],
            factor=0.5,
            use_axis_x=True,
            use_axis_y=True,
            use_axis_z=True,
        )
    bm.normal_update()
    moves = [(v, v.normal * offset(v.co, v.normal)) for v in bm.verts]
    for vert, move in moves:
        vert.co += move
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.clear()
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        polygon.material_index = 0
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for group_ in body.vertex_groups:
        obj.vertex_groups.new(name=group_.name)
    solid = obj.modifiers.new("solid", "SOLIDIFY")
    solid.thickness = 0.006
    obj.modifiers.new("rig", "ARMATURE").object = rig
    obj.parent = rig
    return obj


def _joint(rig: bpy.types.Object, bone: str) -> Vector:
    """Rest position of a joint."""
    return rig.data.bones[bone].head_local


def headscarf(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """A draped tudung framing the face and falling over the shoulders and chest."""
    neck, eye = _joint(rig, "neck01"), _joint(rig, "eye.L")
    face_z, chest_z = eye.z - 0.015, neck.z - 0.13

    def keep(co: Vector, normal: Vector) -> bool:
        """Choose the skin the cloth covers: head, neck and shoulders, but not the face."""
        if co.z < chest_z or abs(co.x) > 0.2:
            return False
        if co.z < neck.z and abs(co.x) > 0.105 + (co.z - chest_z) * 0.5:
            return False
        is_face = co.y < eye.y + 0.055 and ((co.x / 0.064) ** 2 + ((co.z - face_z + 0.026) / 0.078) ** 2) < 1
        return not is_face

    def offset(co: Vector, normal: Vector) -> float:
        """Return how far the cloth stands off the skin."""
        # Smoothing pulls the crown in, so it is pushed out further than the rest.
        crown = min(1.0, max(0.0, (co.z - eye.z + 0.01) / 0.05))
        return 0.012 + 0.026 * crown + 0.03 * max(0.0, 1 - abs(co.z - neck.z - 0.02) / 0.1)

    cloth = mat(tone, rough=0.75, vary=0.06, bump=0.25, bump_scale=120)
    _shell(body, rig, keep, offset, cloth, 14, "headscarf")


def cap(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """A soft work cap with a short peak."""
    eye = _joint(rig, "eye.L")
    brim_z = eye.z + 0.045
    cloth = mat(tone, rough=0.7, vary=0.04, bump=0.2, bump_scale=120)
    shell = _shell(
        body,
        rig,
        lambda co, n: co.z > brim_z,
        lambda co, n: 0.022 + 0.02 * max(0, co.z - brim_z) / 0.1,
        cloth,
        4,
        "cap",
    )
    points = [(shell.data.vertices[i].co) for i in range(len(shell.data.vertices))]
    front = min(p.y for p in points)
    verts = []
    for k in range(9):
        a = math.pi * (0.12 + 0.76 * k / 8)
        x = 0.078 * math.cos(a)
        verts.append(
            (
                (x, front + 0.035 * (1 - math.sin(a)) + 0.004, brim_z + 0.004),
                (x * 0.95, front - 0.06 * math.sin(a), brim_z - 0.012),
            )
        )
    bm = bmesh.new()
    rows = [(bm.verts.new(a), bm.verts.new(b)) for a, b in verts]
    for one, two in pairwise(rows):
        bm.faces.new((one[0], one[1], two[1], two[0]))
    peak = from_bmesh(bm, cloth, name="peak")
    peak.modifiers.new("solid", "SOLIDIFY").thickness = 0.006
    _rigid(peak, rig, "head")


def _rigid(obj: bpy.types.Object, rig: bpy.types.Object, bone: str) -> None:
    """Move an object with one bone."""
    group_ = obj.vertex_groups.new(name=bone)
    group_.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    obj.modifiers.new("rig", "ARMATURE").object = rig
    obj.parent = rig


def apron(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """A bib apron from the chest to above the knee, with neck and waist straps."""
    chest, hip, knee = _joint(rig, "spine01").z, _joint(rig, "upperleg01.L").z, _joint(rig, "lowerleg01.L").z
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    top, bottom = chest + 0.07, knee + 0.08
    cols, rows = 14, 26
    grid = []
    for r in range(rows + 1):
        z = top + (bottom - top) * r / rows
        t = r / rows
        half = 0.12 + 0.085 * min(1, max(0, (t - 0.12) / 0.2)) - (0.0 if t < 0.95 else 0.004)
        row = []
        for c in range(cols + 1):
            x = half * (c / cols * 2 - 1)
            hit, point, *_ = bpy.context.scene.ray_cast(graph, Vector((x, -1.5, z)), Vector((0, 1, 0)))
            row.append([x, point.y if hit and point.y < 0.05 else None, z])
        grid.append(row)
    # Cloth follows the body's curve across, bridges the gap between the legs, and hangs straight
    # down from the belly instead of tucking back in.
    middle = cols // 2
    for r, row in enumerate(grid):
        known = [c for c in range(cols + 1) if row[c][1] is not None]
        front = min((row[c][1] for c in known), default=-0.12)
        for c, p in enumerate(row):
            if p[1] is None:
                near = min(known, key=lambda k: abs(k - c)) if known else c
                inside = known and min(known) < c < max(known)
                p[1] = front + 0.012 if inside or not known else row[near][1] + 0.02 * abs(near - c)
        curve = [front + 0.125 * (abs(c - middle) / middle) ** 2.4 for c in range(cols + 1)]
        for c, p in enumerate(row):
            p[1] = min(p[1], curve[c])
            if r and p[2] < hip + 0.12:
                p[1] = min(p[1], grid[r - 1][c][1] + 0.005)
    cloth = mat(tone, rough=0.75, vary=0.05, bump=0.3, bump_scale=110)
    bm = bmesh.new()
    made = [[bm.verts.new((x, y - 0.012, z)) for x, y, z in row] for row in grid]
    for a, b in pairwise(made):
        for c in range(cols):
            bm.faces.new((a[c], b[c], b[c + 1], a[c + 1]))
    bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.5, use_axis_x=False, use_axis_y=True, use_axis_z=False)
    sheet_ = from_bmesh(bm, cloth, name="apron")
    sheet_.modifiers.new("solid", "SOLIDIFY").thickness = 0.005
    upper = sheet_.vertex_groups.new(name="spine03")
    lower = sheet_.vertex_groups.new(name="root")
    for vert in sheet_.data.vertices:
        weight = min(1, max(0, (vert.co.z - hip) / max(0.05, chest - hip)))
        upper.add([vert.index], weight, "REPLACE")
        lower.add([vert.index], 1 - weight, "REPLACE")
    sheet_.modifiers.new("rig", "ARMATURE").object = rig
    sheet_.parent = rig
    band = _shell(
        body,
        rig,
        lambda co, n: abs(co.z - (hip + 0.1)) < 0.03 and abs(co.x) < 0.24,
        lambda co, n: 0.026,
        cloth,
        1,
        "strap",
    )
    band.name = "strap"


def glasses(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """Thin round spectacles."""
    left, right = _joint(rig, "eye.L"), _joint(rig, "eye.R")
    frame = mat(tone, rough=0.3, metal=0.3)
    parts = []
    for eye in (left, right):
        points = [
            (eye.x + 0.022 * math.cos(a), eye.y - 0.036, eye.z + 0.018 * math.sin(a))
            for a in [k * math.pi / 8 for k in range(16)]
        ]
        parts.append(tube(points, 0.0028, frame, is_closed=True))
        side = 1 if eye.x > 0 else -1
        parts.append(
            tube(
                [(eye.x + side * 0.022, eye.y - 0.036, eye.z), (eye.x + side * 0.042, eye.y + 0.05, eye.z)],
                0.0024,
                frame,
                is_smooth=False,
            )
        )
    parts.append(
        tube(
            [(right.x + 0.022, right.y - 0.036, right.z), (left.x - 0.022, left.y - 0.036, left.z)],
            0.0024,
            frame,
            is_smooth=False,
        )
    )
    for part in parts:
        _bone_parent(part, rig, "head")


def _bone_parent(obj: bpy.types.Object, rig: bpy.types.Object, bone: str) -> None:
    """Hang an object from a bone, keeping its rest place."""
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    joint = rig.data.bones[bone]
    obj.matrix_parent_inverse = (joint.matrix_local @ Matrix.Translation((0, joint.length, 0))).inverted()


def backpack(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """A school or work backpack."""
    chest = _joint(rig, "spine01")
    cloth = mat(tone, rough=0.8, vary=0.08, bump=0.2, bump_scale=90)
    dark = mat("#23262a", rough=0.7)
    y = 0.17
    parts = [
        box((0, y, chest.z - 0.13), (0.27, 0.14, 0.4), cloth, 0.05),
        box((0, y + 0.08, chest.z - 0.2), (0.2, 0.06, 0.2), cloth, 0.028),
    ]
    for x in (-0.09, 0.09):
        parts.append(
            tube(
                [
                    (x, y - 0.06, chest.z + 0.03),
                    (x * 1.2, 0.02, chest.z + 0.1),
                    (x * 1.35, -0.09, chest.z + 0.02),
                    (x * 1.5, -0.07, chest.z - 0.14),
                    (x * 1.5, y - 0.06, chest.z - 0.26),
                ],
                0.014,
                dark,
            )
        )
    for part in parts:
        _bone_parent(part, rig, "spine01")


def tote(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """A canvas shoulder bag resting on the left hip."""
    hip, shoulder = _joint(rig, "upperleg01.L"), _joint(rig, "upperarm01.L")
    cloth = mat(tone, rough=0.85, vary=0.05, bump=0.3, bump_scale=120)
    x = 0.2
    parts = [box((x, 0.02, hip.z + 0.06), (0.09, 0.3, 0.3), cloth, 0.03)]
    for y in (-0.08, 0.1):
        parts.append(
            tube(
                [
                    (x, y, hip.z + 0.2),
                    (x - 0.01, y * 0.7, shoulder.z - 0.1),
                    (shoulder.x - 0.03, y * 0.3, shoulder.z + 0.055),
                ],
                0.011,
                cloth,
            )
        )
    for part in parts:
        _bone_parent(part, rig, "spine03")


def slippers(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """Rubber slippers: a sole under each bare foot and a strap over the toes."""
    sole, strap = mat("#2b2a2a", rough=0.8), mat(tone, rough=0.5)
    for side in "LR":
        foot, toe = rig.data.bones[f"foot.{side}"], rig.data.bones[f"toe2-1.{side}"]
        heel, tip = foot.head_local, toe.head_local
        s = 1 if side == "L" else -1
        way = math.atan2(tip.x - heel.x, -(tip.y - heel.y))
        middle = ((heel.x + tip.x) / 2 + 0.004 * s, (heel.y + tip.y) / 2 - 0.01)
        part = group(lambda: prism(rounded(0.092, 0.27, 0.045), 0, 0.018, sole, 0.004), (*middle, -0.016), way)
        over = tube(
            [
                (tip.x - 0.04, tip.y + 0.035, 0.012),
                (tip.x - 0.012 * s, tip.y - 0.004, 0.052),
                (tip.x + 0.04, tip.y + 0.035, 0.012),
            ],
            0.008,
            strap,
        )
        for obj in (part, over):
            _bone_parent(obj, rig, f"foot.{side}")


def bermudas(body: bpy.types.Object, rig: bpy.types.Object, tone: str) -> None:
    """Loose knee-length shorts."""
    hip, knee = _joint(rig, "upperleg01.L").z, _joint(rig, "lowerleg01.L").z
    waist, hem = hip + 0.035, knee + 0.045
    cloth = mat(tone, rough=0.85, vary=0.08, bump=0.3, bump_scale=70)

    def keep(co: Vector, normal: Vector) -> bool:
        """Choose the skin from the waist to the hem, leaving out the hands."""
        return hem < co.z < waist and abs(co.x) < 0.26 and not (co.z > hip - 0.12 and abs(co.x) > 0.2)

    def offset(co: Vector, normal: Vector) -> float:
        """Return how far the cloth stands off the skin: looser towards the hem, on the outside."""
        # Wider towards the hem on the outside, close at the waist and between the legs.
        loose = min(1.0, max(0.0, (waist - co.z) / (waist - hem)))
        is_inside = co.x * normal.x < 0 and abs(normal.x) > 0.5
        return 0.005 + (0.008 if is_inside else 0.026) * loose

    _shell(body, rig, keep, offset, cloth, 3, "bermudas")


EXTRAS = {
    "bermudas": bermudas,
    "slippers": slippers,
    "headscarf": headscarf,
    "cap": cap,
    "apron": apron,
    "glasses": glasses,
    "backpack": backpack,
    "tote": tote,
}


# --------------------------------------------------------------------------- posing

Turn = tuple[float, float, float]
Pose = dict[str, Turn]


def _matrix(turn: Turn) -> Matrix:
    """Rotation matrix of x, then y, then z degrees about the figure's axes."""
    x, y, z = (math.radians(a) for a in turn)
    return Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(x, 3, "X") @ Matrix.Rotation(y, 3, "Y")


def apply_pose(rig: bpy.types.Object, pose: Pose) -> None:
    """Pose a rig; angles are degrees about the figure's axes, on top of the parent joint."""
    total: dict[str, Matrix] = {}
    for bone in rig.pose.bones:
        parent = total[bone.parent.name] if bone.parent else Matrix.Identity(3)
        own = _matrix(pose[bone.name]) if bone.name in pose else Matrix.Identity(3)
        rest = bone.bone.matrix_local.to_3x3()
        # Turns are written in the figure's axes, not the parent's, so "elbow 90 forward" means
        # the same whether the arm hangs or is raised.
        combined = own @ parent
        total[bone.name] = combined
        bone.matrix_basis = (rest.inverted() @ parent.inverted() @ combined @ rest).to_4x4()


ARM_DOWN = 41.0
LEGS_IN = 5.0


def relaxed() -> Pose:
    """Arms hanging with soft elbows, weight even."""
    # The camera looks down at 55 degrees, so everyone holds their head a little high to show a face.
    pose: Pose = {"neck01": (-7, 0, 0), "head": (-7, 0, 0)}
    for side, s in (("L", 1), ("R", -1)):
        pose[f"upperleg01.{side}"] = (0, s * LEGS_IN, 0)
        pose[f"upperarm01.{side}"] = (13, s * ARM_DOWN, 0)
        pose[f"lowerarm01.{side}"] = (4, 0, s * -2)
        for finger in range(2, 6):
            for joint in range(1, 4):
                pose[f"finger{finger}-{joint}.{side}"] = (0, s * 19, 0)
    return pose


# Hip flexion (forward positive), knee flexion and ankle over one walking cycle, heel strike first.
HIP = (19, 14, 6, -3, -10, -2, 11, 19)
KNEE = (4, 12, 8, 5, 13, 40, 46, 20)
ANKLE = (-3, 5, 2, -3, -10, 12, 4, -3)
WALK_FRAMES = 12


def _through(table: tuple[float, ...], phase: float) -> float:
    """Read a looping table of angles at a phase (0-1) along a smooth curve through its entries."""
    at = phase % 1 * len(table)
    k, t = int(at), at % 1
    p0, p1, p2, p3 = (table[(k + d) % len(table)] for d in (-1, 0, 1, 2))
    return p1 + 0.5 * t * (p2 - p0 + t * (2 * p0 - 5 * p1 + 4 * p2 - p3 + t * (3 * (p1 - p2) + p3 - p0)))


def walk(frame: int) -> Pose:
    """One of the evenly spaced frames of a walking cycle; frame 0 is the left heel strike."""
    pose = relaxed()
    for side, s, shift in (("L", 1, 0.0), ("R", -1, 0.5)):
        phase = frame / WALK_FRAMES + shift
        hip, knee, ankle = (_through(table, phase) for table in (HIP, KNEE, ANKLE))
        pose[f"upperleg01.{side}"] = (-hip, s * LEGS_IN, 0)
        pose[f"lowerleg01.{side}"] = (knee, 0, 0)
        # The sole stays flat while it bears weight and rolls onto the toes as it leaves.
        toes = max(0.0, min(1.0, 1 - abs(phase % 1 - 0.58) / 0.14))
        flat = (hip - knee) * 0.75
        pose[f"foot.{side}"] = (flat + (hip - knee + ankle - flat) * toes, 0, 0)
        swing = _through(HIP, phase + 0.5) * 0.85 - 4
        pose[f"upperarm01.{side}"] = (17 - swing, s * ARM_DOWN, 0)
        pose[f"lowerarm01.{side}"] = (6 - max(0, swing) * 0.6, 0, s * -4)
    twist = 4 * math.cos(frame / WALK_FRAMES * 2 * math.pi)
    pose["spine03"] = (1.5, 0, -twist)
    pose["root"] = (0, 0, twist * 0.6)
    pose["spine01"] = (0, 0, -twist * 0.8)
    pose["neck01"] = (-8, 0, twist * 0.8)
    return pose


def carrying(base: Pose) -> Pose:
    """Hands holding a tray at waist height."""
    pose = dict(base)
    for side, s in (("L", 1), ("R", -1)):
        pose[f"upperarm01.{side}"] = (-12, s * (ARM_DOWN - 2), 0)
        pose[f"lowerarm01.{side}"] = (-74, 0, s * -9)
        pose[f"wrist.{side}"] = (6, 0, s * -4)
    return pose


def sitting(bite: float | None = None) -> Pose:
    """Seated close to a table, leaning in with the forearms on its edge.

    ``bite`` moves the right hand from the bowl (0) to the mouth (1), while the head dips to meet it.
    """
    pose = relaxed()
    for side, s in (("L", 1), ("R", -1)):
        pose[f"upperleg01.{side}"] = (-84, 0, s * -4)
        pose[f"lowerleg01.{side}"] = (94, 0, 0)
        pose[f"foot.{side}"] = (-8, 0, 0)
        pose[f"upperarm01.{side}"] = (-24, s * (ARM_DOWN + 1), 0)
        pose[f"lowerarm01.{side}"] = (-52, 0, s * -30)
    pose["spine03"] = (9, 0, 0)
    pose["spine01"] = (6, 0, 0)
    pose["neck01"] = (-4, 0, 0)
    if bite is not None:
        pose["spine01"] = (8 + 3 * bite, 0, 0)
        pose["neck01"] = (8 + 3 * bite, 0, 0)
        pose["head"] = (2 + 4 * bite, 0, 0)
        pose["upperarm01.R"] = (-28 - 14 * bite, -(ARM_DOWN + 1 - 9 * bite), 0)
        pose["lowerarm01.R"] = (-46 - 56 * bite, -26 * bite, 26 + 22 * bite)
        pose["wrist.R"] = (6 * bite, 0, 14)
    return pose


def working(frame: int) -> Pose:
    """A cook tossing or chopping at a counter."""
    pose = relaxed()
    lift = (0.0, 0.6, 1.0, 0.45)[frame % 4]
    pose["spine03"] = (8, 0, 0)
    pose["neck01"] = (4, 0, 0)
    pose["upperarm01.L"] = (-6, ARM_DOWN - 2, 0)
    pose["lowerarm01.L"] = (-56, 0, -22)
    pose["upperarm01.R"] = (-4 - 12 * lift, -(ARM_DOWN - 4), 0)
    pose["lowerarm01.R"] = (-52 - 20 * lift, 0, 14)
    return pose


def glancing() -> Pose:
    """Standing at ease with the weight on one leg, looking aside."""
    pose = relaxed()
    pose["neck01"] = (-6, 0, 16)
    pose["head"] = (0, 0, 10)
    pose["upperleg01.L"] = (-5, LEGS_IN, 4)
    pose["lowerleg01.L"] = (9, 0, 0)
    pose["foot.L"] = (-4, 0, 0)
    pose["spine03"] = (1, 0, 3)
    return pose


def serving(frame: int) -> Pose:
    """A vendor leaning to a customer with an open hand."""
    pose = relaxed()
    reach = (0.0, 1.0)[frame % 2]
    pose["spine03"] = (5 + 2 * reach, 0, 0)
    pose["neck01"] = (-6, 0, 6 * reach)
    pose["upperarm01.R"] = (-6 - 22 * reach, -(ARM_DOWN - 2), 0)
    pose["lowerarm01.R"] = (-58 + 16 * reach, 0, 8)
    pose["upperarm01.L"] = (-2, ARM_DOWN, 0)
    pose["lowerarm01.L"] = (-54, 0, -24)
    return pose


def wiping(frame: int) -> Pose:
    """A cleaner leaning over a table, the cloth hand sweeping sideways."""
    pose = relaxed()
    sweep = (-1.0, 0.0, 1.0, 0.0)[frame % 4]
    pose["spine01"] = (16, 0, 0)
    pose["spine03"] = (16, 0, 4 * sweep)
    pose["neck01"] = (-2, 0, 0)
    pose["upperarm01.R"] = (-46, -(ARM_DOWN - 6), 14 * sweep)
    pose["lowerarm01.R"] = (-16, 0, 18 * sweep)
    pose["upperarm01.L"] = (-30, ARM_DOWN - 4, 0)
    pose["lowerarm01.L"] = (-24, 0, -10)
    return pose


def phoning() -> Pose:
    """Standing in line reading a phone held at chest height."""
    pose = relaxed()
    pose["neck01"] = (6, 0, -4)
    pose["head"] = (8, 0, 0)
    pose["upperarm01.R"] = (-22, -(ARM_DOWN - 2), 0)
    pose["lowerarm01.R"] = (-84, 0, 26)
    pose["upperleg01.L"] = (-5, LEGS_IN, 4)
    pose["lowerleg01.L"] = (9, 0, 0)
    pose["foot.L"] = (-4, 0, 0)
    return pose


def ground(rig: bpy.types.Object, parts: list[bpy.types.Object]) -> None:
    """Drop or lift a posed figure so its lowest shoe point touches the floor."""
    rig.location.z = 0
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    low = 1e9
    for part in parts:
        shape = part.evaluated_get(graph)
        mesh = shape.to_mesh()
        coords = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", coords)
        world = np.asarray(shape.matrix_world)
        points = coords.reshape(-1, 3) @ world[:3, :3].T + world[:3, 3]
        low = min(low, float(points[:, 2].min()))
        shape.to_mesh_clear()
    rig.location.z = -low


PoseMaker = Callable[[], Pose]
