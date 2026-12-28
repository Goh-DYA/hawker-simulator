"""Bake the dishes: a large picture for menus and thumbnails, and small ones for tables.

Usage: ``BAKE_CACHE=... python tools/bake/bake_food.py [--samples 48] [names...]``. A dish with
nutrition variants has one entry per variant, named ``dish~variant``.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import food
import kit
import sheets

# Dishes are drawn a little over life size, so a meal still reads from across the hall.
WORLD_SCALE = 1.32
PHOTO_RATIO = 12


def shot(name: str, left: float) -> sheets.Shot:
    """One dish with a share of it still uneaten."""

    def build() -> None:
        food.LEFT = left
        kit.group(food.DISHES[name], scale=WORLD_SCALE)

    stage = {1.0: 0, 0.62: 1, 0.28: 2}[left]
    return sheets.Shot(f"dish/{name}.{stage}", build)


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--ratio", type=float, default=PHOTO_RATIO)
    parser.add_argument("--stage", type=int, default=0)
    parser.add_argument("--sheet")
    parser.add_argument("--part", default="0/1", help="which share of the list, such as 0/2")
    args = parser.parse_args()
    names = [n for n in food.DISHES if not args.names or n.split("~")[0] in args.names or n in args.names]
    index, count = (int(v) for v in args.part.split("/"))
    names = names[index::count]
    shots = [shot(name, (1.0, 0.62, 0.28)[args.stage]) for name in names]
    sheets.bake(shots, args.ratio, args.samples, max_tiles=5.5)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots], args.sheet, columns=9)


if __name__ == "__main__":
    main()
