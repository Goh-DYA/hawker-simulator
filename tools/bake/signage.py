"""Flat artwork for signs, menus, posters and screens, drawn with Pillow and used as textures.

Every name, price and picture is fictional or taken from the game's own content.
"""

from __future__ import annotations

import os
import random
from collections.abc import Sequence
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from paths import CACHE

FONT_FOLDERS = ("/usr/share/fonts", "/usr/local/share/fonts")
_FONTS: dict[str, str] = {}
# One thing drawn on a panel; its first item names the kind (see ``panel``).
Part = tuple[Any, ...]


def font(style: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a font by file stem.

    Raises:
        FileNotFoundError: If the font is not installed; another one would change every sign.
    """
    if not _FONTS:
        for root in FONT_FOLDERS:
            for folder, _, files in os.walk(root):
                for name in files:
                    if name.lower().endswith((".ttf", ".otf")):
                        _FONTS[os.path.splitext(name)[0].lower()] = os.path.join(folder, name)
    path = _FONTS.get(style.lower())
    if not path:
        raise FileNotFoundError(f"the font {style} is not installed; see README.md")
    return ImageFont.truetype(path, size)


def save(name: str, image: Image.Image) -> str:
    """Write artwork to the cache and return its path."""
    folder = os.path.join(CACHE, "signs")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}.png")
    image.convert("RGBA").save(path)
    return path


def fit_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    content: str,
    style: str,
    fill: str,
    stroke: str | None = None,
    stroke_width: int = 0,
    align: str = "center",
) -> None:
    """Draw text as large as fits a box."""
    x0, y0, x1, y1 = box
    size = int((y1 - y0) * 1.25)
    while size > 6:
        face = font(style, size)
        left, top, right, bottom = draw.multiline_textbbox(
            (0, 0), content, font=face, stroke_width=stroke_width, align="center", spacing=size * 0.12
        )
        if right - left <= x1 - x0 and bottom - top <= y1 - y0:
            break
        size = int(size * 0.93)
    x = (x0 + x1 - (right - left)) / 2 - left if align == "center" else x0 - left
    y = (y0 + y1 - (bottom - top)) / 2 - top
    draw.multiline_text(
        (x, y),
        content,
        font=face,
        fill=fill,
        stroke_width=stroke_width,
        stroke_fill=stroke,
        align="center" if align == "center" else "left",
        spacing=size * 0.12,
    )


def panel(
    name: str,
    width: int,
    height: int,
    back: str,
    parts: list[Part],
    border: str | None = None,
    radius: int = 0,
    edge: int = 8,
) -> str:
    """Draw a sign from simple parts.

    Args:
        name: File stem.
        width: Pixel width.
        height: Pixel height.
        back: Background colour.
        parts: What to draw, in order, with boxes and points in fractions of the panel:
            ``("text", box, content, font, colour)``, as large as fits the box;
            ``("line-text", centre, content, font, colour, size)``, at one size in pixels;
            ``("rect", box, colour[, corner radius])``, ``("oval", box, colour)``,
            ``("ring", box, colour, width)``, ``("line", points, colour, width)``,
            ``("poly", points, colour)`` and ``("image", box, path)``.
        border: Border colour.
        radius: Corner radius.
        edge: Border width.
    """
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius, fill=back)

    def scale(box: Sequence[float]) -> tuple[float, float, float, float]:
        """Turn a box in fractions of the panel into pixels."""
        x0, y0, x1, y1 = box
        return x0 * width, y0 * height, x1 * width, y1 * height

    for kind, where, *rest in parts:
        if kind == "text":
            fit_text(draw, scale(where), rest[0], rest[1], rest[2])
        elif kind == "line-text":
            # One type size across a set of cards, narrowed only when a long name would not fit.
            face = font(rest[1], rest[3])
            room = width * 0.95
            wide = draw.textlength(rest[0], font=face)
            if wide > room:
                face = font(rest[1], int(rest[3] * room / wide))
            draw.text((where[0] * width, where[1] * height), rest[0], font=face, fill=rest[2], anchor="mm")
        elif kind == "rect":
            draw.rounded_rectangle(scale(where), min(width, height) * (rest[1] if len(rest) > 1 else 0.0), fill=rest[0])
        elif kind == "oval":
            draw.ellipse(scale(where), fill=rest[0])
        elif kind == "ring":
            draw.ellipse(scale(where), outline=rest[0], width=rest[1])
        elif kind == "line":
            draw.line([(x * width, y * height) for x, y in where], fill=rest[0], width=rest[1], joint="curve")
        elif kind == "poly":
            draw.polygon([(x * width, y * height) for x, y in where], fill=rest[0])
        elif kind == "image":
            picture = Image.open(rest[0]).convert("RGBA")
            x0, y0, x1, y1 = scale(where)
            picture.thumbnail((int(x1 - x0), int(y1 - y0)), Image.Resampling.LANCZOS)
            image.alpha_composite(picture, (int((x0 + x1 - picture.width) / 2), int((y0 + y1 - picture.height) / 2)))
            draw = ImageDraw.Draw(image)
    if border:
        draw.rounded_rectangle(
            (edge / 2, edge / 2, width - 1 - edge / 2, height - 1 - edge / 2), radius, outline=border, width=edge
        )
    return save(name, image)


def payment_code(seed: int) -> str:
    """A counter card with a made-up square code; it encodes nothing and scans as nothing."""
    rng = random.Random(seed)
    n, cell, left, top = 21, 9, 34, 92
    image = Image.new("RGB", (257, 390), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 257, 72), fill="#b3261a")
    fit_text(draw, (20, 14, 237, 58), "SCAN TO PAY", "Inter-Bold", "#ffffff")
    for i in range(n):
        for j in range(n):
            if rng.random() < 0.48:
                draw.rectangle(
                    (left + i * cell, top + j * cell, left + i * cell + cell - 1, top + j * cell + cell - 1),
                    fill="#15171a",
                )
    for i, j in ((0, 0), (n - 7, 0), (0, n - 7)):
        x, y = left + i * cell, top + j * cell
        for inset, fill in ((-1, "#ffffff"), (0, "#15171a"), (1, "#ffffff"), (2, "#15171a")):
            draw.rectangle(
                (x + inset * cell, y + inset * cell, x + (7 - inset) * cell - 1, y + (7 - inset) * cell - 1), fill=fill
            )
    draw.rectangle((0, 318, 257, 390), fill="#ece7da")
    fit_text(draw, (40, 334, 217, 374), "THANK YOU", "Inter-Bold", "#3b3a38")
    return save(f"pay-{seed}", image)


def tray_icon(cx: float, cy: float, s: float, colour: str, aspect: float) -> list[Part]:
    """A tray-with-bowl pictogram centred on a point; ``aspect`` is width over height."""
    a = aspect
    return [
        ("rect", (cx - s, cy + s * 0.35 * a, cx + s, cy + s * 0.6 * a), colour, 0.02),
        (
            "poly",
            [
                (cx - s * 0.6, cy - s * 0.25 * a),
                (cx + s * 0.6, cy - s * 0.25 * a),
                (cx + s * 0.35, cy + s * 0.25 * a),
                (cx - s * 0.35, cy + s * 0.25 * a),
            ],
            colour,
        ),
    ]


def mural(name: str) -> str:
    """An original geometric tile mural of interlocking arcs."""
    cell, cols, rows = 96, 16, 5
    palette = ["#1f6e3c", "#d9622b", "#f0b41c", "#f3e7cf", "#1d5b6b", "#8f2f22"]
    image = Image.new("RGB", (cell * cols, cell * rows), "#f3e7cf")
    draw = ImageDraw.Draw(image)
    rng = random.Random(5)
    for row in range(rows):
        for col in range(cols):
            x, y = col * cell, row * cell
            back, front, dot = rng.sample(palette, 3)
            draw.rectangle((x, y, x + cell, y + cell), fill=back)
            corner = (row + col) % 4
            ox, oy = [(0, 0), (1, 0), (1, 1), (0, 1)][corner]
            for r, colour in ((1.0, front), (0.62, dot), (0.3, back)):
                tile = Image.new("RGB", (cell, cell), 0)
                mask = Image.new("L", (cell, cell), 0)
                ImageDraw.Draw(mask).ellipse(
                    ((ox - r) * cell, (oy - r) * cell, (ox + r) * cell, (oy + r) * cell), fill=255
                )
                tile.paste(colour, (0, 0, cell, cell))
                image.paste(tile, (x, y), mask)
            draw.rectangle((x, y, x + cell, y + cell), outline="#d8cdb6", width=3)
    return save(name, image)


def old_photo(name: str, seed: int) -> str:
    """A sepia 'photograph' of a fictional early street stall: umbrella, cart, people."""
    rng = random.Random(seed)
    w, h = 220, 170
    image = Image.new("L", (w, h), 205)
    draw = ImageDraw.Draw(image)
    for i in range(5):
        x = i * 50 - rng.randint(0, 20)
        tone = rng.randint(120, 170)
        draw.rectangle((x, rng.randint(15, 40), x + 48, 115), fill=tone)
        for k in range(2):
            draw.rectangle((x + 8 + k * 20, 55, x + 19 + k * 20, 78), fill=tone - 55)
    draw.rectangle((0, 112, w, h), fill=150)
    cx = rng.randint(80, 140)
    draw.pieslice((cx - 60, 40, cx + 60, 110), 180, 360, fill=70)
    draw.line((cx, 45, cx, 130), fill=40, width=3)
    draw.rectangle((cx - 40, 108, cx + 40, 138), fill=60)
    for dx in (-28, 28):
        draw.ellipse((cx + dx - 11, 130, cx + dx + 11, 152), outline=30, width=4)
    for _ in range(4):
        x = rng.choice([cx - 66, cx - 52, cx + 54, cx + 70, cx + 10]) + rng.randint(-5, 5)
        tone = rng.randint(30, 215)
        draw.ellipse((x - 6, 84, x + 6, 97), fill=55)
        draw.rounded_rectangle((x - 9, 97, x + 9, 126), 5, fill=tone)
        draw.rectangle((x - 7, 124, x + 7, 150), fill=50)
    image = image.filter(ImageFilter.GaussianBlur(1.1))
    noise = Image.effect_noise((w, h), 26)
    image = Image.blend(image, noise, 0.16)
    sepia = Image.merge("RGB", [image.point(lambda v, k=k: min(255, int(v * k))) for k in (1.04, 0.92, 0.74)])
    return save(name, sepia)
