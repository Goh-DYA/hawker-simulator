"""Compose the seamless ground pictures: the hall's tiled floor, pavement, asphalt and grass.

They are laid tile by tile from scanned surfaces, so they line up with the game grid and repeat
without a seam. Usage: ``BAKE_CACHE=... python tools/bake/ground.py``.
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from paths import CACHE, OUT

SPAN = 16  # tiles covered by each picture
# The light the sprites are rendered in, as a tint over the scans' neutral albedo.
WARM = np.array([1.03, 1.0, 0.955])


def scan(name: str, size: int) -> np.ndarray:
    """A scanned colour map as floats, scaled to a square."""
    folder = os.path.join(CACHE, "tx", name, "textures")
    path = next(os.path.join(folder, f) for f in sorted(os.listdir(folder)) if "diff" in f.lower())
    return (
        np.asarray(Image.open(path).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)).astype(np.float32)
        / 255
    )


def level(surface: np.ndarray, target: tuple[float, float, float], contrast: float = 1.0) -> np.ndarray:
    """Move a scan's average to a colour, keeping its texture."""
    mean = surface.mean((0, 1))
    return np.clip(np.array(target) * (1 + (surface - mean) / mean * contrast), 0, 1)


def cloud(size: int, scale: int, seed: int) -> np.ndarray:
    """Smooth noise that wraps, from -1 to 1."""
    rng = np.random.default_rng(seed)
    cells = max(2, size // scale)
    grid = rng.uniform(-1, 1, (cells, cells))
    tiled = np.tile(grid, (3, 3)).astype(np.float32)
    picture = Image.fromarray(tiled).resize((size * 3, size * 3), Image.Resampling.BICUBIC)
    return np.asarray(picture)[size : 2 * size, size : 2 * size]


def clean_piece(source: np.ndarray, size: int, rng: np.random.Generator) -> np.ndarray:
    """Cut a square from a scan that has none of the scan's own joints in it."""
    best, best_score = source[: size * 2 : 2, : size * 2 : 2], math.inf
    for _ in range(24):
        oy, ox = rng.integers(0, source.shape[0] - size * 2, 2)
        piece = source[oy : oy + size * 2 : 2, ox : ox + size * 2 : 2]
        grey = piece.mean(2)
        # A joint is a whole row or column darker or lighter than the rest.
        score = max(np.ptp(grey.mean(0)), np.ptp(grey.mean(1)))
        if score < best_score:
            best, best_score = piece, score
    return best


def hall_floor() -> Image.Image:
    """Grey quarry tile with terracotta aisles, three tiles to the metre."""
    side = SPAN * 128
    per_tile = 3
    # Laid a pixel too large, so that each tile has whole pixels, and shrunk to size at the end.
    tile = 43
    laid = SPAN * per_tile * tile
    rng = np.random.default_rng(4)
    clay = level(scan("red_brick_pavers", 1024), (0.60, 0.39, 0.30), 0.8)
    clay_two = level(scan("terrazzo_tiles", 1024), (0.615, 0.405, 0.315), 0.25)
    stone = level(scan("concrete_pavement", 1024), (0.69, 0.665, 0.62), 0.5)
    out = np.empty((laid, laid, 3), np.float32)
    yy, xx = np.mgrid[0:tile, 0:tile] + 0.5
    edge = np.minimum(np.minimum(xx, tile - xx), np.minimum(yy, tile - yy))
    face = np.clip((edge - 0.55) / 0.9, 0, 1)[..., None]
    # The pressed edge catches the light on the north-west and falls into shade on the south-east.
    light = (
        np.clip(1 - np.minimum(xx, yy) / 2.4, 0, 1) * 0.05
        - np.clip(1 - np.minimum(tile - xx, tile - yy) / 2.4, 0, 1) * 0.06
    )
    for row in range(SPAN * per_tile):
        for col in range(SPAN * per_tile):
            tx, ty = col // per_tile, row // per_tile
            is_aisle = ty % 8 in (7, 0) or tx % 8 in (7, 0)
            source = (clay if rng.random() < 0.6 else clay_two) if is_aisle else stone
            piece = clean_piece(source, tile, rng)
            shade = 1 + rng.normal(0, 0.017)
            hue = rng.normal(0, 0.004, 3)
            grout = np.array([0.44, 0.33, 0.275] if is_aisle else [0.565, 0.54, 0.495])
            body = piece * shade * (1 + hue) * (1 + light[..., None])
            out[row * tile : (row + 1) * tile, col * tile : (col + 1) * tile] = body * face + grout * (1 - face)
    picture = (
        np.asarray(
            Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize((side, side), Image.Resampling.LANCZOS)
        ).astype(np.float32)
        / 255
    )
    # Traffic wear: dull patches where people walk, never a repeating blotch.
    wear = 1 + 0.03 * cloud(side, 300, 7) + 0.018 * cloud(side, 90, 8)
    return finish(picture * wear[..., None] + sheen(side))


def sheen(side: int) -> np.ndarray:
    """The soft shine of roof lights on polished tile: long blurred streaks that wrap round."""
    yy, xx = np.mgrid[0:side, 0:side] / side * SPAN
    glow = np.zeros((side, side), np.float32)
    for cx, cy, wide, deep, power in (
        (3.6, 3.2, 2.4, 0.9, 1.0),
        (11.4, 4.4, 2.8, 1.0, 0.8),
        (7.2, 11.2, 2.6, 1.0, 0.9),
        (14.6, 12.4, 2.2, 0.8, 0.7),
    ):
        dx = np.abs(xx - cx)
        dy = np.abs(yy - cy)
        dx, dy = np.minimum(dx, SPAN - dx), np.minimum(dy, SPAN - dy)
        glow += power * np.exp(-((dx / wide) ** 2) - (dy / deep) ** 2)
    ripple = 0.8 + 0.2 * cloud(side, 40, 21)
    return (glow * ripple * 0.085)[..., None] * np.array([1.0, 0.98, 0.93])


def outdoor(px: int, build: Callable[[int], np.ndarray]) -> Image.Image:
    """An outdoor surface at ``px`` pixels a tile."""
    return finish(build(SPAN * px))


def finish(data: np.ndarray) -> Image.Image:
    """Warm the picture to the sprites' light and convert it."""
    return Image.fromarray((np.clip(data * WARM, 0, 1) * 255).astype(np.uint8))


def repeat(surface: np.ndarray, side: int) -> np.ndarray:
    """Repeat a square scan to fill ``side`` pixels."""
    times = side // surface.shape[0]
    return np.tile(surface, (times, times, 1))


def grass(side: int) -> np.ndarray:
    """Cow grass: two scales of scanned turf, greener and patchier than the scan."""
    fine = level(scan("leafy_grass", side // 4), (0.475, 0.545, 0.255), 0.95)
    other = level(np.rot90(scan("leafy_grass", side // 2)).copy(), (0.455, 0.53, 0.24), 0.85)
    blend = np.clip(0.5 + 0.9 * cloud(side, side // 7, 3), 0, 1)[..., None]
    turf = repeat(fine, side) * blend + repeat(other, side) * (1 - blend)
    dry = np.clip(cloud(side, side // 9, 11) - 0.35, 0, 1)[..., None]
    turf = turf * (1 - dry * 0.5) + np.array([0.60, 0.55, 0.32]) * dry * 0.5 * (
        0.8 + 0.4 * turf.mean(2, keepdims=True) / 0.3
    )
    return turf * (1 + 0.045 * cloud(side, side // 5, 5))[..., None]


def asphalt(side: int) -> np.ndarray:
    """Sun-greyed asphalt."""
    base = repeat(level(scan("clean_asphalt", side // 2), (0.455, 0.445, 0.43), 1.5), side)
    grain = np.random.default_rng(2).normal(0, 0.02, (side, side, 1))
    road = (base + grain) * (1 + 0.05 * cloud(side, side // 6, 9) + 0.03 * cloud(side, side // 22, 10))[..., None]
    px = side / SPAN
    # Hairline cracks filled with bitumen.
    rng = np.random.default_rng(6)
    for _ in range(3):
        x, y, way = rng.uniform(0, SPAN), rng.uniform(0, SPAN), rng.uniform(-0.4, 0.4)
        line = Image.new("L", (side, side))
        pen, points = ImageDraw.Draw(line), [(x * px, y * px)]
        for _ in range(28):
            way += rng.normal(0, 0.35)
            way *= 0.9
            x, y = x + 0.12 * math.cos(way), y + 0.12 * math.sin(way)
            points.append((x * px, y * px))
        pen.line(points, fill=150, width=2)
        road *= 1 - 0.35 * (np.asarray(line.filter(ImageFilter.GaussianBlur(0.8))) / 255.0)[..., None]
    return road


def pavers(side: int) -> np.ndarray:
    """Interlocking concrete footpath pavers."""
    return (
        repeat(level(scan("concrete_pavement", side // 4), (0.735, 0.70, 0.635), 1.35), side)
        * (1 + 0.045 * cloud(side, side // 6, 12))[..., None]
    )


# The pictures the game tiles, by name; the hall's floor is the only one under the roof.
OUTDOORS: dict[str, Callable[[int], np.ndarray]] = {"grass": grass, "asphalt": asphalt, "pavers": pavers}
PICTURES = ("hall", *OUTDOORS)


def main() -> None:
    """Write every ground picture."""
    folder = os.path.join(OUT, "ground")
    os.makedirs(folder, exist_ok=True)
    hall_floor().save(os.path.join(folder, "hall.png"))
    for name, build in OUTDOORS.items():
        outdoor(64, build).filter(ImageFilter.UnsharpMask(1.2, 40, 2)).save(os.path.join(folder, f"{name}.png"))


if __name__ == "__main__":
    main()
