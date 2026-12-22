"""
How long it takes to dig each voxel, with which tool, and what the tools do to the monsters.

    time = hardness of the voxel / speed of the tool

The speed only counts with the right kind of tool: an axe is not better than a hand on some
stone. Some voxels give nothing without a tool that is good enough.
"""

from objects.items import Item
from objects.texturing import (
    FIRST_NON_SOLID,
    LEAVES,
    Texture,
    is_bed,
    is_chest,
    is_door,
    is_furnace,
    is_plant,
)

PICKAXE, AXE, SHOVEL, SWORD = range(4)
KIND_NAMES = ("pickaxe", "axe", "shovel", "sword")

# Levels: the materials of the tools, from the weakest to the strongest
HAND, WOODEN, STONE, IRON, DIAMOND = range(-1, 4)
LEVEL_NAMES = ("wooden", "stone", "iron", "diamond")
SPEEDS = (3.0, 5.0, 7.5, 11.0)  # A hand is 1
SWORD_DAMAGES = (6, 8, 10, 13)  # The monsters have 20 health points
HAND_DAMAGE = 4

# {item: (kind, level)}
TOOLS = {
    Item[f"{level}_{kind}".upper()].value: (KIND_NAMES.index(kind), i)
    for i, level in enumerate(LEVEL_NAMES)
    for kind in KIND_NAMES
}

# (hardness, best kind of tool, level needed to get something)
GROUND = (0.7, SHOVEL, HAND)
TIMBER = (2.0, AXE, HAND)
ROCK = (4.0, PICKAXE, WOODEN)
FOLIAGE = (0.3, SWORD, HAND)
NOTHING = (0.0, None, HAND)  # Immediately

DIGGABLE = {
    ROCK: (
        *(Texture.STONE, Texture.COBBLESTONE, Texture.STONE_BRICKS, Texture.BRICKS),
        *(Texture.TERRACOTTA, Texture.LIGHT_TERRACOTTA, Texture.BROWN_TERRACOTTA),
        Texture.COAL_ORE,
    ),
    (1.2, PICKAXE, WOODEN): (Texture.NETHERRACK,),
    (5.0, PICKAXE, STONE): (Texture.IRON_ORE, Texture.IRON_BLOCK),
    (5.5, PICKAXE, IRON): (
        *(Texture.GOLD_ORE, Texture.DIAMOND_ORE),
        *(Texture.GOLD_BLOCK, Texture.DIAMOND_BLOCK),
    ),
    (22.0, PICKAXE, DIAMOND): (Texture.OBSIDIAN,),
    (0.8, PICKAXE, HAND): (Texture.GLOWSTONE,),
    TIMBER: (
        *(Texture.WOOD, Texture.DARK_WOOD, Texture.BIRCH_WOOD),
        *(Texture.OAK_PLANK, Texture.BEEHIVE),
    ),
    (0.6, AXE, HAND): (Texture.CACTUS, Texture.HAY),
    (0.2, None, HAND): (Texture.TNT,),
    (0.8, SWORD, HAND): (Texture.WOOL,),
}
RULES = {voxel.value: rule for rule, voxels in DIGGABLE.items() for voxel in voxels}
RULES.update({leaves: FOLIAGE for leaves in LEAVES})


def get_rule(voxel_id: int) -> tuple:
    if voxel_id in RULES:
        return RULES[voxel_id]
    if is_chest(voxel_id) or is_door(voxel_id) or is_bed(voxel_id):
        return TIMBER
    if is_furnace(voxel_id):
        return ROCK
    if is_plant(voxel_id) or voxel_id == 0:
        return NOTHING
    return GROUND if voxel_id < FIRST_NON_SOLID else NOTHING


def get_dig_time(voxel_id: int, item: int) -> float:
    """Returns the seconds needed to dig a voxel with this item in the hand."""
    hardness, best_kind, _ = get_rule(voxel_id)
    kind, level = TOOLS.get(item, (None, HAND))
    if kind is None or kind != best_kind:
        return hardness
    return hardness / SPEEDS[level]


def can_harvest(voxel_id: int, item: int) -> bool:
    """Checks if the voxel gives something when it's dug with this item."""
    _, best_kind, needed_level = get_rule(voxel_id)
    if needed_level == HAND:
        return True
    kind, level = TOOLS.get(item, (None, HAND))
    return kind == best_kind and level >= needed_level


def get_needed_tool(voxel_id: int) -> str:
    """Returns the name of the weakest tool that can harvest a voxel."""
    _, kind, level = get_rule(voxel_id)
    return f"{LEVEL_NAMES[level]} {KIND_NAMES[kind]}"


def get_damage(item: int) -> int:
    """Returns the damage of a hit with this item."""
    kind, level = TOOLS.get(item, (None, HAND))
    if kind == SWORD:
        return SWORD_DAMAGES[level]
    if kind == AXE:
        return SWORD_DAMAGES[level] - 1
    return HAND_DAMAGE
