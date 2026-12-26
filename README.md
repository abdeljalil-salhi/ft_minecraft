<h1 align="center">
	📖 ft_minecraft - 42 Project
</h1>

<p align="center">
	<img alt="GitHub code size in bytes" src="https://img.shields.io/github/languages/code-size/abdeljalil-salhi/ft_minecraft?color=lightblue" />
	<img alt="Number of lines of code" src="https://img.shields.io/tokei/lines/github/abdeljalil-salhi/ft_minecraft?color=critical" />
	<img alt="Code language count" src="https://img.shields.io/github/languages/count/abdeljalil-salhi/ft_minecraft?color=yellow" />
	<img alt="GitHub top language" src="https://img.shields.io/github/languages/top/abdeljalil-salhi/ft_minecraft?color=blue" />
	<img alt="GitHub last commit" src="https://img.shields.io/github/last-commit/abdeljalil-salhi/ft_minecraft?color=green" />
</p>

---

---

<p align="center">
    <img width="1920" alt="A village at sunset, with another player, villagers and animals" src="assets/screenshots/village.jpg" />
</p>

| | |
| --- | --- |
| ![Zombies and a creeper at night](assets/screenshots/night.jpg) | ![Snow in the mountains](assets/screenshots/snow.jpg) |
| ![The Nether](assets/screenshots/nether.jpg) | ![The inventory and the crafting](assets/screenshots/crafting.jpg) |

## Play

```bash
./install.sh                # installs the libraries in venv/
source venv/bin/activate

python3 main.py                                  # opens the menu
python3 server.py --world <name> --seed <seed>   # starts a multiplayer server
python3 main.py --join <address> --name <name>   # joins it without the menu
```

The first launch is longer: the terrain generation is compiled, then kept in `.cache/`.

The worlds are in `saves/`, one file for each. In the menu, the seed can be a number, a
word, or nothing for a random one. A server uses the same folder: `--world` opens a world
created in the menu, or creates it.

The setting "Soft image" makes the distance blurry and adds some light around what is bright,
like in the background of the menu. "Smooth edges" is the antialiasing (FXAA).

The settings of the menu are saved in `options.json`. Their default values, and all the
others, are in `settings.py`. The time stops during the pause, except in multiplayer.

The server also shows a live map of the world on http://localhost:8080 (`--map-port` to
change it, 0 to disable it).

## Day and night

A day lasts 20 minutes (`DAY_LENGTH` in `settings.py`, 60 seconds is nice to see everything).
The server decides the time, so it's the same for all the players, and saves it with the
world. The zombies and the creepers come out at night, and the zombies burn in the morning,
except in the water or under a roof. The villagers are only outside during the day. The time
doesn't exist in the Nether.

## Weather

From time to time, it rains during a few minutes. It snows in the mountains, and nothing falls in
the deserts, the canyons and the savannas. The rain protects the zombies from the sun, and a
night of sleep brings the good weather back.

## Light

The caves and the houses are dark. A **torch** (1 coal and 1 stick give 4 of them) can be put
on the ground or on a wall, lights 14 voxels around, and also works in the hand. It falls when
the voxel that holds it is removed. The glowstone and the portals shine too.

The light goes from voxel to voxel and loses 1 level each time (`meshes/light.py`). The one of
the sky and the one of the torches are separate: only the first one changes with the hour. The
monsters also appear in the deep caves during the day, but never close to a torch.

## Tools

Hold the left click to dig. The right tool is much faster: **pickaxe** for the stones, **axe**
for the wood, **shovel** for the ground, and the **sword** hurts the monsters more. They exist
in wood, stone, iron and diamond, and never break.

Without a pickaxe, the stones give nothing. The iron needs a stone pickaxe, the gold and the
diamond an iron one, and the obsidian a diamond one. All the times are in `objects/tools.py`.

## Items on the ground

What is dug falls on the ground, and is picked up by walking on it. It stays there 5 minutes,
even after leaving the game. The zombies leave some flesh, and the creepers some gunpowder.
The arrows that missed can be taken back. An explosion leaves a quarter of the voxels.

`G` throws the selected item (Shift + `G` for the whole stack), and so does a click outside of
the inventory.

## Food

The cows, the pigs and the sheep live on the grass. They give some meat, and the sheep give the
wool for the beds. The food goes down with the time, and faster when moving. With more than 12
points out of 20 the health comes back. With 5 or less it's not possible to run, and
with 0 the health goes down, until 1 heart. The cooked meat is much better than the raw one.

## Items

- **Bow**: hold the left click to pull the string, and release it to shoot. The longer,
  the further and the stronger. Right click to cancel. Needs arrows
- **TNT**: right click on it (or shoot an arrow at it) and run: it explodes 3 seconds
  later. It also lights the TNT around it
- **Buckets**: place a source of water, or take it back
- **Seeds**: on grass or dirt, they grow into wheat. The saplings become trees
- **Food**: bread, or meat from the animals. See below
- **Chest** (8 planks): right click on it to open it. Shift + click moves a stack between the
  inventory and the chest. 2 chests next to each other, with the same direction, become a
  large one: 54 slots instead of 27. What a chest contains falls on the ground when
  it's destroyed. The houses of the villages have some, with a few items inside. Everybody sees its
  lid open when a player looks inside
- **Furnace** (8 cobblestones): melts the ores, cooks the meat, makes some stone from
  cobblestones and some coal from wood. It burns coal, wood, planks, sticks or saplings, and
  continues when nobody is there
- **Door** (6 planks give 3): right click to open and close it. The monsters can't open it
- **Bed** (3 wool and 3 planks): right click to sleep until the morning, if no monster is close.
  In multiplayer, everyone has to sleep. You come back there after dying. The houses of the
  villages have a door and a bed
- **Portal**: stand in it to go to the Nether, and to come back

| Key (AZERTY) | Action |
|---|---|
| Z Q S D, Shift | Move, sprint |
| Space | Jump, swim up |
| F, then E / A | Fly, up / down |
| Left click | Attack, dig (hold it), place, or use the selected item |
| Right click | Switch between digging and placing, light the TNT, or use a chest, a furnace, a door, a bed |
| Wheel, 1 to 0 | Choose a voxel |
| G | Throw the selected item |
| C | Inventory and crafting |
| Enter | Chat: write, then Enter to send |
| Esc | Pause, settings |
| Tab / F3 | Players / statistics |
| P / O / T / H | Shadows / SSAO / textures / shading |
