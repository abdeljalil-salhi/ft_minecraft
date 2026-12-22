"""
What the inventory can contain: the voxels (see `Texture`), and the items below, that
can't be placed in the world. Also what the voxels give when dug, and the crafting.
"""

from enum import Enum
from random import random

from objects.texturing import (
    BED,
    CHEST,
    DOOR,
    FURNACE,
    VOXEL_IDS,
    Texture,
    is_bed,
    is_chest,
    is_door,
    is_furnace,
    is_plant,
)


class Item(Enum):
    # Far from the ids of the voxels, that must fit in 8 bits
    STICK = 300
    COAL = 301
    IRON = 302
    GOLD = 303
    DIAMOND = 304
    SEEDS = 305
    WHEAT = 306
    BREAD = 307
    BUCKET = 308
    WATER_BUCKET = 309
    BOW = 310
    ARROW = 311
    # The tools: see objects/tools.py
    WOODEN_PICKAXE = 312
    WOODEN_AXE = 313
    WOODEN_SHOVEL = 314
    WOODEN_SWORD = 315
    STONE_PICKAXE = 316
    STONE_AXE = 317
    STONE_SHOVEL = 318
    STONE_SWORD = 319
    IRON_PICKAXE = 320
    IRON_AXE = 321
    IRON_SHOVEL = 322
    IRON_SWORD = 323
    DIAMOND_PICKAXE = 324
    DIAMOND_AXE = 325
    DIAMOND_SHOVEL = 326
    DIAMOND_SWORD = 327
    # Left by the monsters
    ROTTEN_FLESH = 328
    GUNPOWDER = 329
    # From the animals
    RAW_BEEF = 330
    STEAK = 331
    RAW_PORK = 332
    COOKED_PORK = 333
    RAW_MUTTON = 334
    COOKED_MUTTON = 335


ITEM_IDS = {item.value for item in Item}

# How much each food fills the player, that has 20 points of food at most
FOODS = {
    Item.BREAD.value: 5,
    Item.STEAK.value: 8,
    Item.COOKED_PORK.value: 8,
    Item.COOKED_MUTTON.value: 6,
    Item.RAW_BEEF.value: 3,
    Item.RAW_PORK.value: 3,
    Item.RAW_MUTTON.value: 2,
    Item.ROTTEN_FLESH.value: 2,  # And it can hurt
}

# What a furnace makes: {item: result}
SMELTING = {
    Texture.IRON_ORE.value: Item.IRON.value,
    Texture.GOLD_ORE.value: Item.GOLD.value,
    Texture.COBBLESTONE.value: Texture.STONE.value,
    Texture.WOOD.value: Item.COAL.value,
    Texture.DARK_WOOD.value: Item.COAL.value,
    Texture.BIRCH_WOOD.value: Item.COAL.value,
    Item.RAW_BEEF.value: Item.STEAK.value,
    Item.RAW_PORK.value: Item.COOKED_PORK.value,
    Item.RAW_MUTTON.value: Item.COOKED_MUTTON.value,
}
# How many items each fuel can smelt
FUELS = {
    Item.COAL.value: 8,
    Texture.WOOD.value: 1.5,
    Texture.DARK_WOOD.value: 1.5,
    Texture.BIRCH_WOOD.value: 1.5,
    Texture.OAK_PLANK.value: 1.5,
    Item.STICK.value: 0.5,
    Texture.SAPLING.value: 0.5,
}

MAX_STACK = 64
# One in each slot
SINGLE_ITEMS = {
    *(Item.BOW.value, Item.WATER_BUCKET.value),
    *range(Item.WOODEN_PICKAXE.value, Item.DIAMOND_SWORD.value + 1),
}

# What a new player has
STARTING_ITEMS = (
    (Texture.OAK_PLANK.value, 64),
    (Texture.STONE.value, 64),
    (Texture.TNT.value, 16),
    (Texture.TORCH.value, 32),
    (Item.WOODEN_PICKAXE.value, 1),
    (Item.BOW.value, 1),
    (Item.ARROW.value, 64),
    (Item.WATER_BUCKET.value, 1),
    (Item.SEEDS.value, 16),
    (Texture.SAPLING.value, 8),
    (Texture.PORTAL.value, 1),
)

# Voxels that don't simply give themselves: {voxel id: [(id, count, chance), ...]}
LEAVES_DROPS = [(Texture.SAPLING.value, 1, 0.12)]
DROPS = {
    Texture.STONE.value: [(Texture.COBBLESTONE.value, 1, 1.0)],
    Texture.COAL_ORE.value: [(Item.COAL.value, 2, 1.0)],
    Texture.DIAMOND_ORE.value: [(Item.DIAMOND.value, 1, 1.0)],
    Texture.FARMLAND.value: [(Texture.DIRT.value, 1, 1.0)],
    Texture.TALL_GRASS.value: [(Item.SEEDS.value, 1, 0.4)],
    Texture.WHEAT_0.value: [(Item.SEEDS.value, 1, 1.0)],
    Texture.WHEAT_1.value: [(Item.SEEDS.value, 1, 1.0)],
    Texture.WHEAT_2.value: [(Item.SEEDS.value, 1, 1.0)],
    Texture.WHEAT_3.value: [(Item.WHEAT.value, 1, 1.0), (Item.SEEDS.value, 2, 1.0)],
    Texture.NORMAL_LEAVES.value: LEAVES_DROPS,
    Texture.OAK_LEAVES.value: LEAVES_DROPS,
    Texture.SAKURA_LEAVES.value: LEAVES_DROPS,
    Texture.DARK_LEAVES.value: LEAVES_DROPS,
    Texture.BIRCH_LEAVES.value: LEAVES_DROPS,
}

# (result, count), then the ingredients: {id: count}
RECIPES = [
    ((Texture.OAK_PLANK.value, 4), {Texture.WOOD.value: 1}),
    ((Texture.OAK_PLANK.value, 4), {Texture.DARK_WOOD.value: 1}),
    ((Texture.OAK_PLANK.value, 4), {Texture.BIRCH_WOOD.value: 1}),
    ((Item.STICK.value, 4), {Texture.OAK_PLANK.value: 2}),
    ((Texture.CHEST.value, 1), {Texture.OAK_PLANK.value: 8}),
    ((DOOR, 3), {Texture.OAK_PLANK.value: 6}),
    ((BED, 1), {Texture.WOOL.value: 3, Texture.OAK_PLANK.value: 3}),
    ((FURNACE, 1), {Texture.COBBLESTONE.value: 8}),
    ((Texture.TORCH.value, 4), {Item.STICK.value: 1, Item.COAL.value: 1}),
    ((Texture.STONE_BRICKS.value, 4), {Texture.COBBLESTONE.value: 4}),
    ((Texture.BRICKS.value, 4), {Texture.TERRACOTTA.value: 4}),
    ((Texture.IRON_BLOCK.value, 1), {Item.IRON.value: 4}),
    ((Texture.GOLD_BLOCK.value, 1), {Item.GOLD.value: 4}),
    ((Texture.DIAMOND_BLOCK.value, 1), {Item.DIAMOND.value: 4}),
    ((Item.BUCKET.value, 1), {Item.IRON.value: 3}),
    ((Item.BOW.value, 1), {Item.STICK.value: 3, Item.IRON.value: 1}),
    ((Item.ARROW.value, 4), {Item.STICK.value: 1, Texture.COBBLESTONE.value: 1}),
    ((Item.BREAD.value, 1), {Item.WHEAT.value: 3}),
    ((Texture.HAY.value, 1), {Item.WHEAT.value: 4}),
    ((Texture.OBSIDIAN.value, 1), {Texture.STONE_BRICKS.value: 2, Item.COAL.value: 1}),
    ((Texture.PORTAL.value, 1), {Texture.OBSIDIAN.value: 4, Item.GOLD.value: 1}),
    ((Texture.TNT.value, 1), {Texture.SAND.value: 2, Item.COAL.value: 2}),
    ((Texture.TNT.value, 2), {Texture.SAND.value: 2, Item.GUNPOWDER.value: 1}),
]

# The same 4 tools with each material: (material, name)
for material, level in (
    (Texture.OAK_PLANK.value, "WOODEN"),
    (Texture.COBBLESTONE.value, "STONE"),
    (Item.IRON.value, "IRON"),
    (Item.DIAMOND.value, "DIAMOND"),
):
    for kind, count, sticks in (
        ("PICKAXE", 3, 2),
        ("AXE", 3, 2),
        ("SHOVEL", 1, 2),
        ("SWORD", 2, 1),
    ):
        ingredients = {material: count, Item.STICK.value: sticks}
        RECIPES.append(((Item[f"{level}_{kind}"].value, 1), ingredients))


def get_max_stack(id: int) -> int:
    return 1 if id in SINGLE_ITEMS else MAX_STACK


def is_item(id: int) -> bool:
    """Checks if an id exists in the inventory."""
    return id in VOXEL_IDS or id in ITEM_IDS


def is_flat(id: int) -> bool:
    """Checks if it's displayed as an image, and not as a cube."""
    return id in ITEM_IDS or is_plant(id) or id in (DOOR, BED)


def get_item_id(voxel_id: int) -> int:
    """Returns the id in the inventory: many voxels are only another direction of it."""
    for is_kind, id in (
        (is_chest, CHEST),
        (is_door, DOOR),
        (is_bed, BED),
        (is_furnace, FURNACE),
    ):
        if is_kind(voxel_id):
            return id
    return voxel_id


def get_key(id: int) -> str:
    return (Item if id in ITEM_IDS else Texture)(id).name


def get_name(id: int) -> str:
    return get_key(id).replace("_", " ").capitalize()


def get_drops(voxel_id: int) -> list[tuple[int, int]]:
    """Returns what a voxel gives when it's dug: [(id, count), ...]"""
    voxel_id = get_item_id(voxel_id)
    drops = DROPS.get(voxel_id, [(voxel_id, 1, 1.0)])
    return [(id, count) for id, count, chance in drops if random() < chance]
