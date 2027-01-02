# Art bake

Python models of everything in the hall, rendered with Blender into the sprites in `public/art/`. This is an authoring tool: the build, CI and players only use the packed output. The decision is recorded in [ADR 0011](../../docs/decisions/0011-rendered-sprite-art.md) and the visual rules in the [art bible](../../docs/design/ART_BIBLE.md).

## Set-up

1. Make a Python environment outside the repository and install `bpy` 5.3.1 (Blender as a module, which needs Python 3.13), `numpy` and `pillow`. Another Blender version may light or shade the models differently, so bake everything again after changing it.
2. Choose a cache folder outside the repository and point `BAKE_CACHE` at it. It holds the downloaded sources and every raw render.
3. Fill the cache with the CC0 sources listed in [ASSET_PROVENANCE.md](../../docs/release/ASSET_PROVENANCE.md): Poly Haven models in `ph/<name>/`, Poly Haven textures in `tx/<name>/`, and MakeHuman assets in `mhassets/`. Check the licence of every new MakeHuman asset in its `.mhclo`, `.mhmat` and `.obj` files, because the community packs mix CC0 with other licences; only CC0 may be used, and an asset whose files disagree may not.
4. Install MPFB 2.0.18, the add-on that builds the people, as a Blender extension: download its zip from [extensions.blender.org](https://extensions.blender.org/add-ons/mpfb/) and unpack it into `extensions/user_default/mpfb/` in Blender's user folder (`~/.config/blender/5.3/` on Linux).
5. Install the Inter and JetBrains Mono fonts, which the signs are set in, as one static file per weight (such as `Inter-Black.otf` and `JetBrainsMono-ExtraBold.ttf`) under `/usr/share/fonts` or `/usr/local/share/fonts`; the kit looks nowhere else.

## Baking

```bash
export BAKE_CACHE=/path/to/cache
python tools/bake/ground.py                                   # floor, grass, road and pavers
python tools/bake/bake_food.py --stage 0                      # every dish, full
python tools/bake/bake_food.py --stage 1                      # half eaten
python tools/bake/bake_food.py --stage 2                      # nearly finished
python tools/bake/bake_placeables.py stacking-stool --sheet stool.png
python tools/bake/bake_stalls.py kopi-canopy --samples 28     # needs the dishes, for its menu board
python tools/bake/bake_hall.py
python tools/bake/bake_people.py --shades                     # floor shadows, shared by everyone
python tools/bake/bake_people.py wei crew-0
python tools/bake/props.py                                    # trays, used plates and signs of use
python tools/bake/bake_cover.py                               # the picture on the welcome card
python tools/bake/pack.py                                     # writes public/art
```

The names above are examples. Without names, a script bakes everything it knows. Use a low `--samples` and `--ratio` while modelling, and `--sheet` to see the results side by side. Changing one model needs only that model baked again before packing.

`pack.py` first checks that every render the game needs is in the cache, and leaves `public/art/` alone when one is missing. It names each file after its content, so browsers can keep it for good, and writes the manifest's current name to `src/config/art.generated.json`; commit both together. Afterwards run `npx vitest run tests/game/runtime/render/baked`, which checks the packed art against the content.

## Checking the code

```bash
ruff check tools/bake && ruff format --check tools/bake
cd tools/bake && mypy --python-executable /path/to/environment/bin/python *.py
```

## Modules

| Module | Holds |
|---|---|
| `paths.py` | The cache folder and the scale everything shares |
| `kit.py` | Camera, light, materials and geometry helpers |
| `sheets.py` | Many sprites from one render, cropped with their offsets |
| `signage.py` | Sign and poster artwork |
| `furniture.py`, `plants.py` | The placeables |
| `stalls.py` | The stalls, open and shut, for each side |
| `food.py`, `props.py` | Dishes, trays and what is left on a table |
| `humans.py`, `cast.py` | Bodies, clothes and poses; who is in the cast |
| `hall.py`, `ground.py` | The building, its surroundings and the ground pictures |
| `bake_*.py` | The scripts that render each kind of sprite into the cache |
| `pack.py` | WebP pages, thumbnails and the manifest `atlas.<hash>.json` |
