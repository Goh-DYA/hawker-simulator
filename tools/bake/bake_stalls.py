"""Bake the stalls: every rotation open and shut, with the part that stands before the vendor.

Usage: ``BAKE_CACHE=... python tools/bake/bake_stalls.py [--ratio 2] [--samples 48] [names...]``.
Writes ``stall/<id>@<deg>``, ``.shut``, ``.front`` (what covers the stallholder) and ``.glow``
(the lit sign, laid over the hall's evening tint).
"""

from __future__ import annotations

import argparse
from functools import partial

import kit
import sheets
import stalls
from kit import bpy


def is_in_front(vendor_y: float, _: bpy.types.Object, centre: kit.Vector) -> bool:
    """Whether a part of the stall stands between the stallholder and the customers' side."""
    return centre.y < vendor_y - 0.12 and centre.z > 0.05


def is_lit(obj: bpy.types.Object, _: kit.Vector) -> bool:
    """Whether a part is the face of the lightbox, which stays bright after dark."""
    return "glow" in obj


def shots_of(stall: stalls.Stall, sides: list[str], states: list[str]) -> list[sheets.Shot]:
    """The sprites of one stall."""
    shots = []
    for side in sides:
        spin = stalls.SIDES.index(side) * 90
        vendor_y = stalls.vendor_at(stall, side)[1]
        for state in states:
            key = f"stall/{stall.id}@{spin}" + ("" if state == "open" else ".shut")
            masks: dict[str, sheets.MaskTest] = {"front": partial(is_in_front, vendor_y), "glow": is_lit}
            shots.append(
                sheets.Shot(
                    key,
                    partial(stalls.build_stall, stall, side, state == "open"),
                    masks=masks if state == "open" else {},
                )
            )
    return shots


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--ratio", type=float, default=2)
    parser.add_argument("--samples", type=int, default=48)
    parser.add_argument("--sides", default=",".join(stalls.SIDES))
    parser.add_argument("--states", default="open,shut")
    parser.add_argument("--sheet")
    args = parser.parse_args()
    sheets.refuse_unknown(args.names, [stall.id for stall in stalls.STALLS])
    shots = [
        shot
        for stall in stalls.STALLS
        if not args.names or stall.id in args.names
        for shot in shots_of(stall, args.sides.split(","), args.states.split(","))
    ]
    sheets.bake(shots, args.ratio, args.samples, max_tiles=60)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots], args.sheet, columns=4)


if __name__ == "__main__":
    main()
