"""Where the kit keeps its downloaded sources and raw renders, and the scale everything shares."""

from __future__ import annotations

import os

# The folder outside the repository that holds the sources and every render (see README.md).
CACHE = os.environ.get("BAKE_CACHE", "scratch/bake-cache")
# Raw renders, one folder for each kind of sprite.
OUT = os.path.join(CACHE, "out")
# World pixels per tile in the game.
TILE_PX = 48
# How tall one tile of height is drawn on screen, in tiles.
HEIGHT_SCALE = 0.7
