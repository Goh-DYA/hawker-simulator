"""Pack the baked sprites into WebP pages, thumbnails and the manifest the game loads.

Usage: ``BAKE_CACHE=... python tools/bake/pack.py [--quality 84] [--only group,...]``. It writes
``public/art/``: the ``pages`` folder (a few sprites sheets per group, loaded on demand), the
``thumb`` folder (one picture per catalogue item for the menus), the ground pictures and
``atlas.json``, which gives every sprite its page, rectangle and world offset, and carries the facts
the renderer needs (sort bands, table tops, seat heights, stallholder spots, tray heights).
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
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cast
import food
import furniture
import stalls
import numpy as np
from PIL import Image, ImageDraw

CACHE = os.environ.get("BAKE_CACHE", "scratch/bake-cache")
OUT = os.path.join(CACHE, "out")
PUBLIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "public", "art")
TILE = 48  # world pixels per tile
PAGE = 2048
GAP = 4  # empty pixels between sprites, so filtering never bleeds
# Opacity of the deepest part of a hanging thing's shadow, out of 255.
HANGING_SHADE = 60
DISH_RATIO = 3  # pixels per world pixel of a dish on a table


def group_of(kind: str, name: str) -> str:
    """The set of pages a sprite is loaded with."""
    if kind == "hall":
        return "trees" if name.startswith(("tree", "palm", "shrub")) else "hall"
    if kind == "prop":
        return "props"
    if kind == "dish":
        return "dishes"
    if kind == "stall":
        return "stall-" + name.split("@")[0]
    if kind == "person":
        return "person-" + name.split("/")[0]
    item = furniture.ITEMS.get(name.split("@")[0].split(".")[0])
    return "over" if item and item.band == "over" else "furniture"


def spin_blur(image: Image.Image, x: float, y: float, ratio: float, lift: float, sweep: float) -> tuple[Image.Image, float, float]:
    """Smear fan blades about their hub by ``sweep`` degrees either way, as an eye sees a turning fan."""
    reach = math.ceil(max(-x, x + image.width / ratio, -lift - y, y + image.height / ratio + lift) * ratio) + 4
    square = Image.new("RGBA", (reach * 2, reach * 2))
    square.paste(image, (round(reach + x * ratio), round(reach + (y + lift) * ratio)))
    bright = square.convert("RGBa")
    total = np.zeros((reach * 2, reach * 2, 4), np.float32)
    turns = np.linspace(-sweep, sweep, 61)
    # The smear is densest where the blade is and thins out smoothly to both sides.
    weights = np.cos(turns / sweep * math.pi / 2) ** 2
    for turn, weight in zip(turns, weights):
        total += np.asarray(bright.rotate(float(turn), Image.BICUBIC)).astype(np.float32) * weight
    total /= weights.sum()
    # Lift the thin smear a little, or the fan would vanish over a pale floor.
    total *= np.minimum(1.6, 255 / np.maximum(total[..., 3:4], 1))
    smeared = Image.fromarray(np.clip(total, 0, 255).astype(np.uint8), "RGBa").convert("RGBA")
    return smeared, -reach / ratio, -lift - reach / ratio


def read_sprites() -> dict[str, dict[str, tuple[Image.Image, float, float, float]]]:
    """Every baked sprite by group, trimmed, as (image, x, y, ratio) in world pixels."""
    groups: dict[str, dict] = defaultdict(dict)
    paths = []
    for kind in ("hall", "prop", "dish", "stall", "placeable"):
        paths += [(kind, p) for p in glob.glob(os.path.join(OUT, kind, "*.png"))]
    paths += [("person", p) for p in glob.glob(os.path.join(OUT, "person", "*", "*.png"))]

    def load(entry):
        kind, path = entry
        stem = path[:-4]
        name = os.path.relpath(stem, os.path.join(OUT, kind))
        with open(f"{stem}.json", encoding="utf-8") as handle:
            meta = json.load(handle)
        image = Image.open(path).convert("RGBA")
        ratio = meta["ratio"]
        if kind == "dish" and ratio > DISH_RATIO:
            scale = DISH_RATIO / ratio
            image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
            ratio = DISH_RATIO
        x, y = meta["x"] * TILE, meta["y"] * TILE
        # Alpha below this is path-tracing dust, which would only cost bytes.
        alpha = image.getchannel("A").point(lambda a: 0 if a < 4 else a)
        image.putalpha(alpha)
        if name.endswith(".shadow"):
            refuse_colour(image, path)
        if kind in ("placeable", "stall", "hall", "prop", "dish"):
            image = hanging_shadow(image) if name.endswith(".shadow") and kind != "hall" else soft_shadows(image)
            alpha = image.getchannel("A")
        if name.endswith(".blades"):
            image, x, y = spin_blur(image, x, y, ratio, furniture.HANG * 0.7 * TILE, 22 if name.startswith("giant") else 52)
            alpha = image.getchannel("A")
        box = alpha.getbbox()
        if not box:
            return None
        return group_of(kind, name), f"{kind}/{name}", (image.crop(box), x + box[0] / ratio, y + box[1] / ratio, ratio)

    with ThreadPoolExecutor(4) as pool:
        for found in pool.map(load, sorted(paths)):
            if found:
                groups[found[0]][found[1]] = found[2]
    for plain, name in plain_dishes().items():
        for stage in range(3):
            if f"dish/{name}.{stage}" in groups["dishes"]:
                groups["dishes"][f"dish/{plain}.{stage}"] = groups["dishes"][f"dish/{name}.{stage}"]
    # A clock hand pointing east from its pivot; the renderer turns it to the time.
    hand = Image.new("RGBA", (176, 24))
    ImageDraw.Draw(hand).rounded_rectangle((2, 6, 173, 17), 5, "#1b1d1f")
    groups["props"]["prop/hand"] = (hand, -4.0, -1.5, 8.0)
    return groups


def plain_dishes() -> dict[str, str]:
    """Dishes modelled only as recipe variants, with the default variant (listed first) of each."""
    first: dict[str, str] = {}
    for name in food.DISHES:
        first.setdefault(name.split("~")[0], name)
    return {plain: name for plain, name in first.items() if plain != name}


def refuse_colour(image: Image.Image, path: str) -> None:
    """Stop the pack when a shadow picture has part of the object itself in it.

    Raises:
        ValueError: If the picture holds more than stray pixels of colour.
    """
    data = np.asarray(image).astype(np.int16)
    chroma = data[..., :3].max(axis=2) - data[..., :3].min(axis=2)
    if ((chroma > 24) & (data[..., 3] > 40)).sum() > 20:
        raise ValueError(f"{path} should be a bare shadow but shows the object; bake it again")


def soft_shadows(image: Image.Image) -> Image.Image:
    """Let the faintest part of a cast shadow run out to nothing, so its cell never shows as a box."""
    data = np.asarray(image).copy()
    alpha = data[..., 3].astype(np.float32) / 255
    is_shade = (data[..., :3].max(axis=2) < 40) & (alpha < 0.6)
    t = np.clip((alpha - 0.012) / 0.13, 0, 1)
    data[..., 3] = np.where(is_shade, alpha * t * t * (3 - 2 * t) * 255, data[..., 3]).astype(np.uint8)
    return Image.fromarray(data)


def hanging_shadow(image: Image.Image) -> Image.Image:
    """Deepen the soft shadow under a thing that hangs, which is what tells the eye it is overhead.

    The hall's even light all but washes these shadows out. A fitting that casts next to nothing,
    such as a lamp, is left alone.
    """
    alpha = np.asarray(image.getchannel("A")).astype(np.float32)
    peak = alpha.max()
    if peak >= 12:
        t = np.clip(alpha / peak, 0, 1)
        alpha = HANGING_SHADE * t * t * (3 - 2 * t)
    data = np.asarray(image).copy()
    data[..., 3] = alpha.astype(np.uint8)
    return Image.fromarray(data)


def rounded_page(page: Image.Image, used: list[int]) -> Image.Image:
    """Trim a page to powers of two, which the GPU needs to build mipmaps."""
    width, height = (1 << (max(1, side) - 1).bit_length() for side in used)
    return page.crop((0, 0, width, height))


def pack_group(sprites: dict[str, tuple[Image.Image, float, float, float]]) -> tuple[list[Image.Image], dict[str, list[float]]]:
    """Shelf-pack one group into as few pages as it needs."""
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
        if x + w > PAGE:
            x, y = GAP, y + shelf
            shelf = h
        if y + h > PAGE:
            if pages:
                pages[-1] = rounded_page(pages[-1], used)
            pages.append(Image.new("RGBA", (max(PAGE, w + GAP), max(PAGE, h + GAP))))
            x, y, shelf, used = GAP, GAP, h, [0, 0]
        pages[-1].paste(image, (x, y))
        used = [max(used[0], x + w), max(used[1], y + h)]
        seen[digest] = [len(pages) - 1, x, y, image.width, image.height]
        places[key] = [*seen[digest], round(ox, 2), round(oy, 2), ratio]
        x += w
    if pages:
        pages[-1] = rounded_page(pages[-1], used)
    return pages, places


def bleed(page: Image.Image) -> Image.Image:
    """Undo nothing visible, but give fully clear pixels a neutral colour so WebP stays small."""
    clear = Image.new("RGBA", page.size, (0, 0, 0, 0))
    clear.paste(page, (0, 0), page.getchannel("A").point(lambda a: 255 if a else 0))
    return clear


def write_webp(image: Image.Image, folder: str, stem: str, quality: int) -> str:
    """Write a picture under a name that changes with its content."""
    path = os.path.join(folder, f"{stem}.tmp")
    image.save(path, "WEBP", quality=quality, alpha_quality=88, method=5)
    with open(path, "rb") as handle:
        digest = hashlib.sha1(handle.read()).hexdigest()[:8]
    name = f"{stem}.{digest}.webp"
    os.replace(path, os.path.join(folder, name))
    return name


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


def thumbnail(key: str, size: int, folder: str, name: str) -> None:
    """One catalogue picture: the sprite with an even margin."""
    path = os.path.join(OUT, f"{key}.png")
    if not os.path.exists(path):
        return
    image = Image.open(path).convert("RGBA")
    solid = image.getchannel("A").point(lambda a: 255 if a > 150 else 0).getbbox() or image.getbbox()
    pad = round(max(solid[2] - solid[0], solid[3] - solid[1]) * 0.05)
    image = feather_shade(image.crop((solid[0] - pad, solid[1] - pad, solid[2] + pad * 3, solid[3] + pad * 3)))
    # Wide things may be wider than the square, because the menus' picture frames are.
    scale = min(size * 1.5 / image.width, size / image.height, 1)
    image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
    image.save(os.path.join(folder, f"{name}.webp"), "WEBP", quality=84, alpha_quality=85, method=5)


def facts() -> dict:
    """What the renderer needs to know about each model, in world pixels."""
    items = {}
    for name, item in furniture.ITEMS.items():
        entry: dict = {"spins": item.spins, "band": item.band}
        if item.frames > 1:
            entry["frames"] = item.frames
        if item.top:
            shape, half_w, half_d, height = item.top
            entry["top"] = [shape, round(half_w * TILE, 1), round(half_d * TILE, 1), round(height * 0.7 * TILE, 1)]
        if item.seat is not None:
            entry["seat"] = round(item.seat * 0.7 * TILE, 1)
        if name == "feature-centre-clock":
            y, z = furniture.CLOCK_AT
            entry["clock"] = [round((y + z * 0.7) * TILE, 1), round(0.45 * TILE, 1)]
        if item.spinner:
            entry["hub"] = round(item.spinner_at[2] * 0.7 * TILE, 1)
        if item.light:
            entry["light"] = round(item.light[2] * TILE, 1)
        items[name] = entry
    kitchens = {}
    for stall in stalls.STALLS:
        kitchens[stall.id] = [
            {
                "vendor": [round(stalls.vendor_at(stall, side)[0] * TILE, 1), round(-stalls.vendor_at(stall, side)[1] * TILE, 1)],
                "slots": [[round(x * TILE, 1), round((-y - stalls.COUNTER_Z * 0.7) * TILE, 1)] for x, y in stalls.slots_at(stall, side)],
            }
            for side in stalls.SIDES
        ]
    trays = {}
    for path in glob.glob(os.path.join(OUT, "person", "*", "tray.json")):
        with open(path, encoding="utf-8") as handle:
            meta = json.load(handle)
        trays[os.path.basename(os.path.dirname(path))] = [round(-meta["y"] * TILE, 1), round(meta["z"] * 0.7 * TILE, 1), round(meta.get("cycle", 0.82), 3)]
    return {"placeables": items, "stalls": kitchens, "trays": trays, "guests": baked(cast.GUESTS), "crew": baked(cast.CREW)}


def baked(looks) -> list[str]:
    """Names of the people whose sprites exist."""
    return [look.name for look in looks if os.path.isdir(os.path.join(OUT, "person", look.name))]


def main() -> None:
    """Pack everything that has been baked."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--quality", type=int, default=84)
    args = parser.parse_args()
    pages_dir, thumb_dir = os.path.join(PUBLIC, "pages"), os.path.join(PUBLIC, "thumb")
    for folder in (pages_dir, thumb_dir):
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
    manifest = {"groups": {}, "ground": {}, **facts()}
    for group, sprites in sorted(read_sprites().items()):
        pages, places = pack_group(sprites)
        with ThreadPoolExecutor(4) as pool:
            names = list(pool.map(lambda e: write_webp(bleed(e[1]), pages_dir, f"{group}-{e[0]}", args.quality), enumerate(pages)))
        manifest["groups"][group] = {"pages": names, "sprites": dict(sorted(places.items()))}
    for path in sorted(glob.glob(os.path.join(OUT, "ground", "*.png"))):
        name = os.path.basename(path)[:-4]
        manifest["ground"][name] = write_webp(Image.open(path).convert("RGB"), pages_dir, f"ground-{name}", 80)
    for name, item in furniture.ITEMS.items():
        thumbnail(f"placeable/{name}@0" + (".0" if item.frames > 1 else ""), 192, thumb_dir, name)
    for stall in stalls.STALLS:
        thumbnail(f"stall/{stall.id}@0", 256, thumb_dir, f"stall.{stall.id}")
    for path in glob.glob(os.path.join(OUT, "dish", "*.0.png")):
        name = os.path.basename(path)[: -len(".0.png")]
        thumbnail(f"dish/{name}.0", 224, thumb_dir, "dish." + name.replace("~", "--"))
    for plain, name in plain_dishes().items():
        thumbnail(f"dish/{name}.0", 224, thumb_dir, f"dish.{plain}")
    cover = os.path.join(OUT, "cover", "welcome.png")
    if os.path.exists(cover):
        picture = Image.open(cover).convert("RGB")
        # Without the strip of blank sky above the roof louvres.
        picture.crop((0, picture.height * 6 // 100, picture.width, picture.height)).save(os.path.join(PUBLIC, "welcome.webp"), "WEBP", quality=82, method=6)
    with open(os.path.join(PUBLIC, "atlas.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, separators=(",", ":"))
    total = sum(os.path.getsize(p) for p in glob.glob(os.path.join(PUBLIC, "**", "*"), recursive=True) if os.path.isfile(p))
    print(f"[pack] {len(manifest['groups'])} groups, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
