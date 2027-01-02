"""Bake the hall's edge modules, trees and street furniture.

Usage: ``BAKE_CACHE=... python tools/bake/bake_hall.py [--ratio 2] [--samples 48] [names...]``.
"""

from __future__ import annotations

import argparse

import hall
import sheets


def shots_of(name: str) -> list[sheets.Shot]:
    """The sprites of one piece; the renderer fades sun shadows out at dusk, so they are separate."""
    kind, build = name.split(".")[0], hall.PIECES[name]
    if kind in hall.STANDING:
        return [
            sheets.Shot(f"hall/{name}", build, layer="body"),
            sheets.Shot(f"hall/{name}.shadow", build, layer="shadow"),
        ]
    return [sheets.Shot(f"hall/{name}", build, layer="body" if kind in hall.AFLOAT else "full")]


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--ratio", type=float, default=2)
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--sheet")
    args = parser.parse_args()
    sheets.refuse_unknown(args.names, {*hall.PIECES, *(n.split(".")[0] for n in hall.PIECES)})
    names = [n for n in hall.PIECES if not args.names or n in args.names or n.split(".")[0] in args.names]
    shots = [shot for name in names for shot in shots_of(name)]
    for light, is_outside in (("hall", False), ("outdoor", True)):
        chosen = [shot for shot in shots if (shot.key.split("/")[1].split(".")[0] in hall.OUTSIDE) == is_outside]
        if chosen:
            sheets.bake(chosen, args.ratio, args.samples, max_tiles=70, light=light)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots], args.sheet, columns=6)


if __name__ == "__main__":
    main()
