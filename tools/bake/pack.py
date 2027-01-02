"""Pack the baked sprites into WebP pages, thumbnails and the manifest the game loads.

Usage: ``BAKE_CACHE=... python tools/bake/pack.py [--quality 84]``. It replaces ``public/art/`` with:

- ``pages/``: a few pages of sprites for each group, which the game loads on demand, and the
  ground pictures;
- ``thumb/``: one picture of each catalogue item and dish for the menus;
- ``welcome.webp``: the picture on the welcome card;
- ``atlas.<hash>.json``: the manifest, which gives every sprite its page, rectangle and world offset
  and carries the facts the renderer needs, such as sort bands, table tops and tray heights.

Apart from the welcome picture, a file's name changes with its content, so browsers may keep it for
good. ``src/config/art.generated.json`` tells the game the manifest's current name.

Nothing in ``public/art/`` is touched until every render is present and the new folder is complete.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import shutil
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial

import numpy as np
from PIL import Image, ImageDraw

import bake_food
import bake_hall
import bake_people
import bake_placeables
import bake_stalls
import cast
import food
import furniture
import ground
import hall
import props
import stalls
from paths import HEIGHT_SCALE, OUT, TILE_PX

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
PUBLIC = os.path.join(ROOT, "public", "art")
MANIFEST_NAME = os.path.join(ROOT, "src", "config", "art.generated.json")
# Tallest page in pixels, which every GPU the game runs on can hold.
PAGE = 2048
# Page widths to try for each group; powers of two, as the GPU needs to build mipmaps.
PAGE_WIDTHS = (512, 1024, 2048)
# Empty pixels between sprites, so filtering never bleeds.
GAP = 4
# Opacity of the deepest part of a hanging thing's shadow, out of 255.
HANGING_SHADE = 60
# Pixels per world pixel of a dish on a table.
DISH_RATIO = 3
# Alpha below this is path-tracing dust, which would only cost bytes.
DUST = 4
# Degrees a turning fan blade is smeared either way.
FAN_SWEEP = {"giant-ceiling-fan": 22, "ceiling-fan": 52}
# Height of a thumbnail in pixels; a wide one may be up to half as wide again.
PLACEABLE_THUMB, STALL_THUMB, DISH_THUMB = 192, 256, 224
# Pictures written at once; Pillow lets go of Python's lock while it encodes.
WORKERS = 4
# What gives an object away in a picture that should hold only its shadow: more than this many
# pixels with this much colour (the gap between their channels) and this much opacity, out of 255.
STRAY_PIXELS, STRAY_CHROMA, STRAY_ALPHA = 20, 24, 40
# A pixel is cast shadow rather than object when it is this dark, out of 255, and lets this much through.
SHADE_BRIGHTNESS, SHADE_OPACITY = 40, 0.6
# Opacity at which a cast shadow starts to show, and how much further up it reaches full strength.
SHADE_START, SHADE_RAMP = 0.012, 0.13
# A hanging thing whose shadow peaks below this, out of 255, casts next to nothing.
FAINT_SHADE = 12
# Turned copies of a fan blade that make up its smear, and how much the thin smear is strengthened.
SMEAR_COPIES, SMEAR_LIFT = 61, 1.6

# A trimmed picture with the world position of its top-left corner and its pixels per world pixel.
Packed = tuple[Image.Image, float, float, float]


# --------------------------------------------------------------------------- what must be there


def expected_keys() -> list[str]:
    """List the sprites the game needs, asking the scripts that bake them."""
    shots = [shot for item in furniture.ITEMS.values() for shot in bake_placeables.shots_for(item, False)]
    for stall in stalls.STALLS:
        shots += bake_stalls.shots_of(stall, list(stalls.SIDES), ["open", "shut"])
    shots += [bake_food.shot(name, left) for name in food.DISHES for left in bake_food.STAGES]
    shots += [shot for name in hall.PIECES for shot in bake_hall.shots_of(name)]
    shots += props.shots()
    keys = [shot.key for shot in shots]
    keys += [f"{shot.key}.{mask}" for shot in shots for mask in shot.masks]
    for kind, looks in (("guest", cast.GUESTS), ("vendor", cast.VENDORS), ("crew", cast.CREW)):
        for pose in bake_people.poses_for(kind):
            keys += [f"person/{look.name}/{facing}-{pose}" for look in looks for facing in bake_people.FACINGS]
            keys += [f"person/shade/{facing}-{pose}" for facing in (*bake_people.FACINGS, "west")]
    return sorted(set(keys))


def missing_renders() -> list[str]:
    """List the files the pack needs that the cache lacks."""
    needed = [f"{key}{end}" for key in expected_keys() for end in (".png", ".json")]
    needed += [f"person/{look.name}/tray.json" for look in (*cast.GUESTS, *cast.CREW)]
    needed += [f"ground/{name}.png" for name in ground.PICTURES]
    needed.append("cover/welcome.png")
    return [path for path in needed if not os.path.exists(os.path.join(OUT, path))]


# --------------------------------------------------------------------------- reading and cleaning


def group_of(key: str) -> str:
    """Name the set of pages a sprite is loaded with."""
    kind, name = key.split("/", 1)
    if kind == "hall":
        return "trees" if name.startswith(("tree", "palm", "shrub")) else "hall"
    if kind == "prop":
        return "props"
    if kind == "dish":
        return "dishes"
    if kind == "stall":
        # A stall shows one side at a time, so each side loads on its own: "cinder-wok@90.front".
        return "stall-" + name.split(".")[0].replace("@", "-")
    if kind == "person":
        return "person-" + name.split("/")[0]
    return "over" if furniture.ITEMS[name.split("@")[0].split(".")[0]].band == "over" else "furniture"


def shrink(image: Image.Image, scale: float) -> Image.Image:
    """Resize a picture, keeping at least one pixel each way."""
    size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    return image.resize(size, Image.Resampling.LANCZOS)


def spin_blur(
    image: Image.Image, x: float, y: float, ratio: float, lift: float, sweep: float
) -> tuple[Image.Image, float, float]:
    """Smear fan blades about their hub by ``sweep`` degrees either way, as an eye sees a turning fan."""
    reach = math.ceil(max(-x, x + image.width / ratio, -lift - y, y + image.height / ratio + lift) * ratio) + 4
    square = Image.new("RGBA", (reach * 2, reach * 2))
    square.paste(image, (round(reach + x * ratio), round(reach + (y + lift) * ratio)))
    bright = square.convert("RGBa")
    total = np.zeros((reach * 2, reach * 2, 4), np.float32)
    turns = np.linspace(-sweep, sweep, SMEAR_COPIES)
    # The smear is densest where the blade is and thins out smoothly to both sides.
    weights = np.cos(turns / sweep * math.pi / 2) ** 2
    for turn, weight in zip(turns, weights, strict=True):
        total += np.asarray(bright.rotate(float(turn), Image.Resampling.BICUBIC)).astype(np.float32) * weight
    total /= weights.sum()
    # Lift the thin smear a little, or the fan would vanish over a pale floor.
    total *= np.minimum(SMEAR_LIFT, 255 / np.maximum(total[..., 3:4], 1))
    smeared = Image.fromarray(np.clip(total, 0, 255).astype(np.uint8), "RGBa").convert("RGBA")
    return smeared, -reach / ratio, -lift - reach / ratio


def refuse_colour(image: Image.Image, key: str) -> None:
    """Stop the pack when a shadow picture has part of the object itself in it.

    Raises:
        ValueError: If the picture holds more than stray pixels of colour.
    """
    data = np.asarray(image).astype(np.int16)
    chroma = data[..., :3].max(axis=2) - data[..., :3].min(axis=2)
    if ((chroma > STRAY_CHROMA) & (data[..., 3] > STRAY_ALPHA)).sum() > STRAY_PIXELS:
        raise ValueError(f"{key} should be a bare shadow but shows the object; bake it again")


def soft_shadows(image: Image.Image) -> Image.Image:
    """Let the faintest part of a cast shadow run out to nothing, so its cell never shows as a box."""
    data = np.asarray(image).copy()
    alpha = data[..., 3].astype(np.float32) / 255
    is_shade = (data[..., :3].max(axis=2) < SHADE_BRIGHTNESS) & (alpha < SHADE_OPACITY)
    t = np.clip((alpha - SHADE_START) / SHADE_RAMP, 0, 1)
    data[..., 3] = np.where(is_shade, alpha * t * t * (3 - 2 * t) * 255, data[..., 3]).astype(np.uint8)
    return Image.fromarray(data)


def hanging_shadow(image: Image.Image) -> Image.Image:
    """Deepen the soft shadow under a thing that hangs, which is what tells the eye it is overhead.

    The hall's even light all but washes these shadows out. A fitting that casts next to nothing,
    such as a lamp, is left alone.
    """
    alpha = np.asarray(image.getchannel("A")).astype(np.float32)
    peak = alpha.max()
    if peak >= FAINT_SHADE:
        t = np.clip(alpha / peak, 0, 1)
        alpha = HANGING_SHADE * t * t * (3 - 2 * t)
    data = np.asarray(image).copy()
    data[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(data)


def read_sprite(key: str) -> Packed | None:
    """Read, clean and trim one sprite, in world pixels; None when nothing of it is visible."""
    stem = os.path.join(OUT, key)
    with open(f"{stem}.json", encoding="utf-8") as handle:
        meta = json.load(handle)
    image, ratio = Image.open(f"{stem}.png").convert("RGBA"), meta["ratio"]
    kind = key.split("/")[0]
    if kind == "dish" and ratio > DISH_RATIO:
        image, ratio = shrink(image, DISH_RATIO / ratio), DISH_RATIO
    x, y = meta["x"] * TILE_PX, meta["y"] * TILE_PX
    image.putalpha(image.getchannel("A").point(lambda a: 0 if a < DUST else a))
    is_shadow = key.endswith(".shadow")
    if is_shadow:
        refuse_colour(image, key)
    if kind != "person":
        image = hanging_shadow(image) if is_shadow and kind != "hall" else soft_shadows(image)
    if key.endswith(".blades"):
        fan = key.split("/")[1].removesuffix(".blades")
        image, x, y = spin_blur(image, x, y, ratio, furniture.HANG * HEIGHT_SCALE * TILE_PX, FAN_SWEEP[fan])
    box = image.getchannel("A").getbbox()
    if not box:
        return None
    return image.crop(box), x + box[0] / ratio, y + box[1] / ratio, ratio


def plain_dishes() -> dict[str, str]:
    """Map each dish modelled only as recipe variants to its default variant, which is listed first."""
    first: dict[str, str] = {}
    for name in food.DISHES:
        first.setdefault(name.split("~")[0], name)
    return {plain: name for plain, name in first.items() if plain != name}


def clock_hand() -> Packed:
    """Draw a clock hand that points east from its pivot; the renderer turns it to the time."""
    hand = Image.new("RGBA", (176, 24))
    ImageDraw.Draw(hand).rounded_rectangle((2, 6, 173, 17), 5, "#1b1d1f")
    return hand, -4.0, -1.5, 8.0


def read_groups() -> dict[str, dict[str, Packed]]:
    """Read every sprite the game needs, by the group it is loaded with."""
    groups: dict[str, dict[str, Packed]] = defaultdict(dict)
    keys = expected_keys()
    with ThreadPoolExecutor(WORKERS) as pool:
        for key, sprite in zip(keys, pool.map(read_sprite, keys), strict=True):
            if sprite:
                groups[group_of(key)][key] = sprite
    dishes = groups["dishes"]
    for plain, name in plain_dishes().items():
        for stage in range(len(bake_food.STAGES)):
            dishes[f"dish/{plain}.{stage}"] = dishes[f"dish/{name}.{stage}"]
    groups["props"]["prop/hand"] = clock_hand()
    return groups


# --------------------------------------------------------------------------- writing


def rounded_page(page: Image.Image, used: list[int]) -> Image.Image:
    """Trim a page to powers of two, which the GPU needs to build mipmaps."""
    width, height = (1 << (max(1, side) - 1).bit_length() for side in used)
    return page.crop((0, 0, width, height))


def pack_group(sprites: dict[str, Packed]) -> tuple[list[Image.Image], dict[str, list[float]]]:
    """Pack one group into the pages that take the least graphics memory.

    Args:
        sprites: The group's sprites by key.

    Returns:
        What ``pack_shelves`` returns for the best page width.
    """
    widest = max(image.width for image, *_ in sprites.values()) + 2 * GAP
    widths = [width for width in PAGE_WIDTHS if width >= widest] or [widest]
    packed = [pack_shelves(sprites, width) for width in widths]
    return min(packed, key=lambda result: sum(page.width * page.height for page in result[0]))


def pack_shelves(sprites: dict[str, Packed], page_width: int) -> tuple[list[Image.Image], dict[str, list[float]]]:
    """Set a group's sprites out in rows, tallest first, on pages of a given width.

    Args:
        sprites: The group's sprites by key.
        page_width: Width of a page in pixels, which the widest sprite must fit with a gap on both sides.

    Returns:
        The pages, and for each key its page, x, y, width and height there, its world offset and its
        pixels per world pixel. Sprites with the same pixels share a place.
    """
    pages: list[Image.Image] = []
    places: dict[str, list[float]] = {}
    x = y = shelf = PAGE
    used = [0, 0]
    seen: dict[str, list[int]] = {}
    for key, (image, ox, oy, ratio) in sorted(sprites.items(), key=lambda e: (-e[1][0].height, e[0])):
        digest = hashlib.sha1(image.tobytes() + str(image.size).encode()).hexdigest()
        if digest in seen:
            places[key] = [*seen[digest], round(ox, 2), round(oy, 2), ratio]
            continue
        w, h = image.width + GAP, image.height + GAP
        if x + w > page_width:
            x, y = GAP, y + shelf
            shelf = h
        if y + h > PAGE:
            if pages:
                pages[-1] = rounded_page(pages[-1], used)
            pages.append(Image.new("RGBA", (page_width, max(PAGE, h + GAP))))
            x, y, shelf, used = GAP, GAP, h, [0, 0]
        pages[-1].paste(image, (x, y))
        used = [max(used[0], x + w), max(used[1], y + h)]
        seen[digest] = [len(pages) - 1, x, y, image.width, image.height]
        places[key] = [*seen[digest], round(ox, 2), round(oy, 2), ratio]
        x += w
    if pages:
        pages[-1] = rounded_page(pages[-1], used)
    return pages, places


def blank_hidden(page: Image.Image) -> Image.Image:
    """Clear the colour of fully transparent pixels, which would only make the file larger."""
    clear = Image.new("RGBA", page.size, (0, 0, 0, 0))
    clear.paste(page, (0, 0), page.getchannel("A").point(lambda a: 255 if a else 0))
    return clear


def name_by_content(path: str, stem: str, suffix: str) -> str:
    """Rename a file to ``<stem>.<hash of its content><suffix>`` and return the new name."""
    with open(path, "rb") as handle:
        digest = hashlib.sha1(handle.read()).hexdigest()[:8]
    name = f"{stem}.{digest}{suffix}"
    os.replace(path, os.path.join(os.path.dirname(path), name))
    return name


def write_webp(image: Image.Image, folder: str, stem: str, quality: int, alpha_quality: int = 88) -> str:
    """Write a picture under a name that changes with its content."""
    path = os.path.join(folder, f"{stem}.tmp")
    image.save(path, "WEBP", quality=quality, alpha_quality=alpha_quality, method=5)
    return name_by_content(path, stem, ".webp")


def feather_shade(image: Image.Image) -> Image.Image:
    """Fade the cast shadow out towards the picture's edges, leaving the object itself alone."""
    data = np.asarray(image).copy()
    alpha = data[..., 3].astype(np.float32)
    height, width = alpha.shape
    reach = max(width, height) * 0.2
    ys, xs = np.mgrid[0:height, 0:width]
    inside = np.clip(np.minimum(width - 1 - xs, height - 1 - ys) / reach, 0, 1)
    is_shade = (data[..., :3].max(axis=2) < 40) & (alpha < 200)
    data[..., 3] = np.where(is_shade, alpha * inside * inside * (3 - 2 * inside), alpha).astype(np.uint8)
    return Image.fromarray(data)


def write_thumbnail(key: str, size: int, folder: str, name: str) -> str:
    """Write one catalogue picture, the sprite with an even margin, and return its file name.

    Raises:
        ValueError: If nothing of the sprite is visible.
    """
    image = Image.open(os.path.join(OUT, f"{key}.png")).convert("RGBA")
    solid = image.getchannel("A").point(lambda a: 255 if a > 150 else 0).getbbox() or image.getbbox()
    if not solid:
        raise ValueError(f"{key} is empty; bake it again")
    left, top, right, bottom = solid
    pad = round(max(right - left, bottom - top) * 0.05)
    image = feather_shade(image.crop((left - pad, top - pad, right + pad * 3, bottom + pad * 3)))
    # Wide things may be wider than the square, because the menus' picture frames are.
    image = shrink(image, min(size * 1.5 / image.width, size / image.height, 1))
    return write_webp(image, folder, name, quality=84, alpha_quality=85)


def write_thumbnails(folder: str) -> dict[str, str]:
    """Write every catalogue picture and map the names the game asks for to the files."""
    wanted = [
        (f"placeable/{name}@0" + (".0" if item.frames > 1 else ""), PLACEABLE_THUMB, name)
        for name, item in furniture.ITEMS.items()
    ]
    wanted += [(f"stall/{stall.id}@0", STALL_THUMB, f"stall.{stall.id}") for stall in stalls.STALLS]
    wanted += [(f"dish/{name}.0", DISH_THUMB, "dish." + name.replace("~", "--")) for name in food.DISHES]
    with ThreadPoolExecutor(WORKERS) as pool:
        files = pool.map(lambda entry: write_thumbnail(entry[0], entry[1], folder, entry[2]), wanted)
        thumbs = {name: file for (_, _, name), file in zip(wanted, files, strict=True)}
    for plain, name in plain_dishes().items():
        thumbs[f"dish.{plain}"] = thumbs["dish." + name.replace("~", "--")]
    return dict(sorted(thumbs.items()))


def write_welcome(path: str) -> None:
    """Write the welcome card's picture without the strip of blank sky above the roof louvres."""
    picture = Image.open(os.path.join(OUT, "cover", "welcome.png")).convert("RGB")
    picture.crop((0, picture.height * 6 // 100, picture.width, picture.height)).save(path, "WEBP", quality=82, method=6)


# --------------------------------------------------------------------------- facts


def drawn_height(height: float) -> float:
    """Turn a height in tiles into the world pixels it takes up on screen."""
    return round(height * HEIGHT_SCALE * TILE_PX, 1)


def placeable_facts(item: furniture.Item) -> dict[str, object]:
    """Describe one placeable to the renderer, in world pixels."""
    entry: dict[str, object] = {"spins": item.spins, "band": item.band}
    if item.frames > 1:
        entry["frames"] = item.frames
    if item.top:
        shape, half_width, half_depth, height = item.top
        entry["top"] = [shape, round(half_width * TILE_PX, 1), round(half_depth * TILE_PX, 1), drawn_height(height)]
    if item.name == "feature-centre-clock":
        y, z = furniture.CLOCK_AT
        entry["clock"] = [round((y + z * HEIGHT_SCALE) * TILE_PX, 1), round(0.45 * TILE_PX, 1)]
    if item.spinner:
        entry["hub"] = drawn_height(item.spinner_at[2])
    if item.light:
        entry["light"] = round(item.light[2] * TILE_PX, 1)
    return entry


def kitchen_facts(stall: stalls.Stall, side: str) -> dict[str, object]:
    """Say where the stallholder and the counter dishes stand when a stall faces one side."""
    x, y = stalls.vendor_at(stall, side)
    return {
        "vendor": [round(x * TILE_PX, 1), round(-y * TILE_PX, 1)],
        "slots": [
            [round(x * TILE_PX, 1), round((-y - stalls.COUNTER_Z * HEIGHT_SCALE) * TILE_PX, 1)]
            for x, y in stalls.slots_at(stall, side)
        ],
    }


def tray_facts(name: str) -> list[float]:
    """Say how far in front and how high someone holds a tray, and the tiles one walking cycle covers."""
    with open(os.path.join(OUT, "person", name, "tray.json"), encoding="utf-8") as handle:
        meta = json.load(handle)
    return [round(-meta["y"] * TILE_PX, 1), drawn_height(meta["z"]), round(meta["cycle"], 3)]


def facts() -> dict[str, object]:
    """Gather what the renderer needs to know besides the sprites."""
    return {
        "placeables": {name: placeable_facts(item) for name, item in furniture.ITEMS.items()},
        "stalls": {stall.id: [kitchen_facts(stall, side) for side in stalls.SIDES] for stall in stalls.STALLS},
        "trays": {look.name: tray_facts(look.name) for look in (*cast.GUESTS, *cast.CREW)},
        "guests": [look.name for look in cast.GUESTS],
        "crew": [look.name for look in cast.CREW],
    }


# --------------------------------------------------------------------------- the whole folder


def write_art(folder: str, quality: int) -> str:
    """Write everything ``public/art/`` holds into an empty folder and return the manifest's name."""
    pages_dir, thumb_dir = os.path.join(folder, "pages"), os.path.join(folder, "thumb")
    os.makedirs(pages_dir)
    os.makedirs(thumb_dir)
    groups: dict[str, object] = {}
    for group, sprites in sorted(read_groups().items()):
        pages, places = pack_group(sprites)
        write = partial(write_page, pages_dir, group, quality)
        with ThreadPoolExecutor(WORKERS) as pool:
            names = list(pool.map(write, range(len(pages)), pages))
        groups[group] = {"pages": names, "sprites": dict(sorted(places.items()))}
    grounds = {
        name: write_webp(
            Image.open(os.path.join(OUT, "ground", f"{name}.png")).convert("RGB"), pages_dir, f"ground-{name}", 80
        )
        for name in sorted(ground.PICTURES)
    }
    write_welcome(os.path.join(folder, "welcome.webp"))
    manifest = {"groups": groups, "ground": grounds, "thumbs": write_thumbnails(thumb_dir), **facts()}
    path = os.path.join(folder, "atlas.tmp")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, separators=(",", ":"))
    return name_by_content(path, "atlas", ".json")


def write_page(folder: str, group: str, quality: int, index: int, page: Image.Image) -> str:
    """Write one page of a group and return its file name."""
    return write_webp(blank_hidden(page), folder, f"{group}-{index}", quality)


def swap_in(fresh: str, old: str) -> None:
    """Put a finished folder in place of ``public/art/``, putting the old one back if that fails."""
    if os.path.exists(PUBLIC):
        os.replace(PUBLIC, old)
    try:
        os.replace(fresh, PUBLIC)
    except OSError:
        if os.path.exists(old):
            os.replace(old, PUBLIC)
        raise


def main() -> None:
    """Check that everything has been baked, then pack it and swap the new folder in."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", type=int, default=84)
    args = parser.parse_args()
    missing = missing_renders()
    if missing:
        shown = "\n  ".join(missing[:20])
        sys.exit(f"[pack] {len(missing)} files are missing from {OUT}; public/art is unchanged:\n  {shown}")
    # Beside the real folder, so that moving it into place is a rename.
    staging = tempfile.mkdtemp(prefix=".art-", dir=os.path.dirname(PUBLIC))
    try:
        fresh = os.path.join(staging, "art")
        os.makedirs(fresh)
        manifest_name = write_art(fresh, args.quality)
        swap_in(fresh, os.path.join(staging, "old"))
    finally:
        shutil.rmtree(staging)
    with open(MANIFEST_NAME, "w", encoding="utf-8") as handle:
        json.dump({"atlas": manifest_name}, handle, indent=2)
        handle.write("\n")
    files = [path for path in glob.glob(os.path.join(PUBLIC, "**", "*"), recursive=True) if os.path.isfile(path)]
    print(f"[pack] {len(files)} files, {sum(map(os.path.getsize, files)) / 1e6:.1f} MB, {manifest_name}")


if __name__ == "__main__":
    main()
