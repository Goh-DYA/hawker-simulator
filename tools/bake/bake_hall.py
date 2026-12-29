"""Bake the hall's edge modules, trees and street furniture.

Usage: ``BAKE_CACHE=... python tools/bake/bake_hall.py [--ratio 2] [--samples 48] [names...]``.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hall
import sheets


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--ratio", type=float, default=2)
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--sheet")
    args = parser.parse_args()
    names = [n for n in hall.PIECES if not args.names or n in args.names or n.split(".")[0] in args.names]
    shots = []
    for name in names:
        kind = name.split(".")[0]
        # The renderer fades sun shadows out at dusk, so they are pictures of their own.
        shots.append(sheets.Shot(f"hall/{name}", hall.PIECES[name], layer="body" if kind in hall.AFLOAT | hall.STANDING else "full"))
        if kind in hall.STANDING:
            shots.append(sheets.Shot(f"hall/{name}.shadow", hall.PIECES[name], layer="shadow"))
    for light, is_outside in (("hall", False), ("outdoor", True)):
        chosen = [shot for shot in shots if (shot.key.split("/")[1].split(".")[0] in hall.OUTSIDE) == is_outside]
        if chosen:
            sheets.bake(chosen, args.ratio, args.samples, max_tiles=70, light=light)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots], args.sheet, columns=6)


if __name__ == "__main__":
    main()
