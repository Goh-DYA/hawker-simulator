"""Bake the dishes, one stage of the meal at a time.

Usage: ``BAKE_CACHE=... python tools/bake/bake_food.py [--stage 0] [--samples 48] [names...]``. The
game needs all three stages: 0 is a full plate, 1 half eaten and 2 nearly finished. A dish with
recipe variants has one entry per variant, named ``dish~variant``.
"""

from __future__ import annotations

import argparse

import food
import kit
import sheets

# Dishes are drawn a little over life size, so a meal still reads from across the hall.
WORLD_SCALE = 1.42
# Close enough for menus; ``pack.py`` shrinks the copies that stand on tables.
PHOTO_RATIO = 12
# Share of the meal left at each stage.
STAGES = (1.0, 0.62, 0.28)


def shot(name: str, left: float) -> sheets.Shot:
    """One dish with a share of it still uneaten."""

    def build() -> None:
        """Model the dish at this stage of the meal."""
        kit.group(lambda: food.serve(name, left), scale=WORLD_SCALE)

    return sheets.Shot(f"dish/{name}.{STAGES.index(left)}", build)


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--ratio", type=float, default=PHOTO_RATIO)
    parser.add_argument("--stage", type=int, default=0, choices=range(len(STAGES)))
    parser.add_argument("--sheet")
    parser.add_argument("--part", default="0/1", help="which share of the list, such as 0/2")
    args = parser.parse_args()
    sheets.refuse_unknown(args.names, {*food.DISHES, *(n.split("~")[0] for n in food.DISHES)})
    names = [n for n in food.DISHES if not args.names or n.split("~")[0] in args.names or n in args.names]
    index, count = (int(v) for v in args.part.split("/"))
    names = names[index::count]
    shots = [shot(name, STAGES[args.stage]) for name in names]
    sheets.bake(shots, args.ratio, args.samples, max_tiles=5.5)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots], args.sheet, columns=9)


if __name__ == "__main__":
    main()
