"""Bake the placeables: one sprite per distinct rotation, motion frame and layer.

Usage: ``BAKE_CACHE=... python tools/bake/bake_placeables.py [--ratio 2] [--samples 96] [names...]``
"""

from __future__ import annotations

import argparse
import math

import furniture
import kit
import sheets


def shots_for(item: furniture.Item, is_preview: bool) -> list[sheets.Shot]:
    """List the sprites of one placeable."""
    shots = []
    layers = ("body", "shadow") if item.band == "over" else ("full",)
    for spin in range(1 if is_preview else item.spins):
        for layer in layers:
            for frame in range(1 if is_preview else item.frames):

                def build(frame: int = frame) -> None:
                    """Model the item at this frame of its loop."""
                    furniture.build_frame(item, frame)

                suffix = {"full": "", "body": "", "shadow": ".shadow"}[layer] + (f".{frame}" if item.frames > 1 else "")
                shots.append(
                    sheets.Shot(
                        f"placeable/{item.name}@{spin * 90}{suffix}",
                        build,
                        -spin * math.pi / 2,
                        f"{item.name}:{frame}:{layer}",
                        layer,
                    )
                )
        if item.spinner and spin == 0:

            def fan(spinner: kit.Build = item.spinner) -> None:
                """Model the moving blades on their own."""
                kit.group(spinner, item.spinner_at)

            shots.append(sheets.Shot(f"placeable/{item.name}.blades", fan, layer="body"))
    return shots


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--ratio", type=float, default=2)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--preview", action="store_true", help="only the first rotation and frame")
    parser.add_argument("--sheet", help="write a contact sheet here")
    args = parser.parse_args()
    sheets.refuse_unknown(args.names, furniture.ITEMS)
    items = [furniture.ITEMS[n] for n in args.names] if args.names else list(furniture.ITEMS.values())
    shots = [shot for item in items for shot in shots_for(item, args.preview)]
    sheets.bake(shots, args.ratio, args.samples)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots if ".shadow" not in s.key], args.sheet)


if __name__ == "__main__":
    main()
