# Art bake

Python models of everything in the hall, rendered with Blender into the sprites in `public/art/`. This is an authoring tool: the build, CI and players only use the packed output. The decision is recorded in [ADR 0011](../../docs/decisions/0011-rendered-sprite-art.md) and the visual rules in the [art bible](../../docs/design/ART_BIBLE.md).

## Set-up

1. Make a Python environment outside the repository and install `bpy` (Blender as a module), `numpy` and `pillow`.
2. Choose a cache folder outside the repository and point `BAKE_CACHE` at it. It holds the downloaded sources and every raw render.
3. Fill the cache with the CC0 sources listed in [ASSET_PROVENANCE.md](../../docs/release/ASSET_PROVENANCE.md): Poly Haven models in `ph/<name>/`, Poly Haven textures in `tx/<name>/`, MakeHuman assets in `mhassets/`, and the MPFB add-on that builds the people. Check the licence of every new MakeHuman asset, because the community packs mix CC0 with other licences; only CC0 may be used.
4. Install the Inter and JetBrains Mono fonts, which the signs are set in.

## Baking

```bash
export BAKE_CACHE=/path/to/cache
python tools/bake/ground.py                                   # floor, grass, road and pavers
python tools/bake/bake_food.py --stage 0                      # dishes; stages 1 and 2 are part eaten
python tools/bake/bake_placeables.py stacking-stool --sheet stool.png
python tools/bake/bake_stalls.py kopi-canopy --samples 28     # needs the dishes, for its menu board
python tools/bake/bake_hall.py
python tools/bake/bake_people.py --shades                     # floor shadows, shared by everyone
python tools/bake/bake_people.py wei crew-0
python tools/bake/props.py                                    # trays, used plates and signs of use
python tools/bake/bake_cover.py                               # the picture on the welcome card
python tools/bake/pack.py                                     # writes public/art
```

Without names, a script bakes everything it knows. Use a low `--samples` and `--ratio` while modelling, and `--sheet` to see the results side by side. Changing one model needs only that model baked again before packing.

## Modules

| Module | Holds |
|---|---|
| `kit.py` | Camera, light, materials and geometry helpers |
| `sheets.py` | Many sprites from one render, cropped with their offsets |
| `signage.py` | Sign and poster artwork |
| `furniture.py`, `plants.py` | The placeables |
| `stalls.py` | The stalls, open and shut, for each side |
| `food.py`, `props.py` | Dishes, trays and what is left on a table |
| `humans.py`, `cast.py` | Bodies, clothes and poses; who is in the cast |
| `hall.py`, `ground.py` | The building, its surroundings and the ground pictures |
| `pack.py` | WebP pages, thumbnails and `atlas.json` |
