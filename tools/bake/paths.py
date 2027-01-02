"""Where the kit keeps its downloaded sources and raw renders, and the scale everything shares."""

from __future__ import annotations

import os

if not os.environ.get("BAKE_CACHE"):
    raise RuntimeError("set BAKE_CACHE to the folder for sources and renders (see tools/bake/README.md)")
# The folder outside the repository that holds the sources and every render.
CACHE = os.environ["BAKE_CACHE"]
# Raw renders, one folder for each kind of sprite.
OUT = os.path.join(CACHE, "out")
# World pixels per tile in the game.
TILE_PX = 48
# How tall one tile of height is drawn on screen, in tiles.
HEIGHT_SCALE = 0.7
