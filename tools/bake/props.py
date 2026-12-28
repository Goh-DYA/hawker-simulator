"""Bake the loose things people carry and leave behind: a clean tray and a used one.

Usage: ``BAKE_CACHE=... python tools/bake/props.py [--ratio 2] [--samples 96] [--sheet file]``.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import sheets
from kit import *  # noqa: F403

TRAY_WIDTH, TRAY_DEPTH = 0.44, 0.32


def tray():
    """The brown fibreglass tray every hawker centre uses."""
    prism(rounded(TRAY_WIDTH, TRAY_DEPTH, 0.06), 0, 0.02, mat("#5a3424", rough=0.4), 0.004)
    prism(rounded(TRAY_WIDTH - 0.035, TRAY_DEPTH - 0.035, 0.045), 0.012, 0.0215, mat("#3c2116", rough=0.35), 0.001)


def cutlery():
    """Chopsticks and a soup spoon laid beside the plate."""
    for dy in (0, 0.011):
        tube([(-0.12, -0.137 + dy, 0.027), (0.11, -0.134 + dy * 0.6, 0.027)], 0.0035, mat("#b98a55", rough=0.5), is_smooth=False)


def used():
    """A finished meal: stacked bowl and plate, a drained cup, chopsticks and a crumpled tissue."""
    tray()
    white = mat("#ecebe4", rough=0.16, coat=0.5)
    lathe([(0, 0.022), (0.07, 0.022), (0.125, 0.045), (0.128, 0.05), (0.07, 0.03), (0, 0.03)], white).location = (-0.05, 0.0, 0)
    cylinder((-0.05, 0.0, 0.031), 0.062, 0.001, mat("#8a4a1c", rough=0.2, coat=0.4, vary=0.5, vary_scale=12))
    lathe([(0, 0.032), (0.03, 0.032), (0.072, 0.088), (0.075, 0.09), (0.066, 0.086), (0.03, 0.045), (0, 0.045)], mat("#d9682a", rough=0.18, coat=0.5)).location = (-0.03, 0.01, 0)
    cylinder((-0.03, 0.01, 0.052), 0.036, 0.001, mat("#7a3510", rough=0.12, coat=0.5))
    lathe([(0, 0.022), (0.028, 0.022), (0.038, 0.12), (0.035, 0.12), (0.026, 0.03), (0, 0.03)], glass(), sides=32).location = (0.145, 0.07, 0)
    cylinder((0.145, 0.07, 0.036), 0.027, 0.001, mat("#6a3a18", rough=0.1))
    for a in ((-0.14, -0.075, 0.06, -0.06), (-0.13, -0.09, 0.07, -0.035)):
        tube([(a[0], a[1], 0.062), (a[2], a[3] + 0.03, 0.1)], 0.0036, mat("#b98a55", rough=0.5), is_smooth=False)
    ball((0.14, -0.07, 0.04), (0.04, 0.032, 0.02), mat("#f4f2ec", rough=0.95, bump=0.8, bump_scale=30), 3, 0.35, 5)


def route():
    """A worn vinyl floor sticker that marks a walkway: two footprints on a green disc."""
    cylinder((0, 0, 0), 0.24, 0.001, mat("#2f7a5a", rough=0.5, vary=0.15, vary_scale=9), bevel=0, sides=64)
    white = mat("#e9e6da", rough=0.6, vary=0.12, vary_scale=16)
    for x, y in ((-0.065, -0.03), (0.065, 0.03)):
        for r, dy, z in ((0.036, -0.055, 0.002), (0.046, 0.04, 0.002)):
            foot = cylinder((0, 0, 0), r, 0.001, white, bevel=0, sides=32)
            foot.scale = (1, 1.5, 1)
            foot.location = (x, y + dy, z)


def main() -> None:
    """Parse arguments and bake."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--ratio", type=float, default=3)
    parser.add_argument("--samples", type=int, default=96)
    parser.add_argument("--sheet")
    args = parser.parse_args()

    def ready():
        tray()
        cutlery()

    shots = [sheets.Shot("prop/route", route), sheets.Shot("prop/tray", ready), sheets.Shot("prop/used", used)]
    sheets.bake(shots, args.ratio, args.samples)
    if args.sheet:
        sheets.contact_sheet([s.key for s in shots], args.sheet)


if __name__ == "__main__":
    main()
