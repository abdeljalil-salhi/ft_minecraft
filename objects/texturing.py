from enum import Enum
from glm import normalize, vec3


# Color constants
SKYBOX_COLOR = vec3(0.58, 0.83, 0.99)

# From the ground to the sun, where the time doesn't change: the Nether, the inventory
SUN_DIRECTION = normalize(vec3(0.55, 0.75, 0.35))

# Light on the voxels during the day: from the sun, and from the whole sky (in the shadow)
SUN_LIGHT = vec3(1.0, 0.94, 0.82)
SKY_LIGHT = vec3(0.38, 0.43, 0.52)


# Textures IDs
class Texture(Enum):
    """
    Enum representing different texture IDs used in the game.
    """

    SAND = 1
    GRASS = 2
    DIRT = 3
    STONE = 4
    SNOW = 5
    SAKURA_LEAVES = 6
    WOOD = 7
    TNT = 8
    OAK_PLANK = 9
    DIAMOND_ORE = 10
    NORMAL_LEAVES = 11
    BEEHIVE = 12
    OAK_LEAVES = 13
    GOLD_BLOCK = 14
    RED_SAND = 15
    TERRACOTTA = 16
    LIGHT_TERRACOTTA = 17
    BROWN_TERRACOTTA = 18
    MUD = 19
    SWAMP_GRASS = 20
    DRY_GRASS = 21
    SNOWY_GRASS = 22
    CACTUS = 23
    GRAVEL = 24
    COAL_ORE = 25
    IRON_ORE = 26
    GOLD_ORE = 27
    DARK_WOOD = 28
    BIRCH_WOOD = 29
    DARK_LEAVES = 30
    BIRCH_LEAVES = 31
    COBBLESTONE = 32
    STONE_BRICKS = 33
    BRICKS = 34
    FARMLAND = 35
    PATH = 36
    HAY = 37
    IRON_BLOCK = 38
    DIAMOND_BLOCK = 39
    NETHERRACK = 40
    OBSIDIAN = 41
    GLOWSTONE = 42
    SOUL_SAND = 43
    # Not solid (see `FIRST_NON_SOLID`)
    WATER = 44
    # Water that comes from the previous one: less and less high
    FLOWING_WATER_7 = 45
    FLOWING_WATER_6 = 46
    FLOWING_WATER_5 = 47
    FLOWING_WATER_4 = 48
    FLOWING_WATER_3 = 49
    FLOWING_WATER_2 = 50
    FLOWING_WATER_1 = 51
    # Plants
    TALL_GRASS = 52
    RED_FLOWER = 53
    YELLOW_FLOWER = 54
    BLUE_FLOWER = 55
    RED_MUSHROOM = 56
    BROWN_MUSHROOM = 57
    DEAD_BUSH = 58
    SAPLING = 59
    WHEAT_0 = 60
    WHEAT_1 = 61
    WHEAT_2 = 62
    WHEAT_3 = 63
    PORTAL = 64
    TORCH = 65
    CHEST = 66
    # The ids in between are other directions of the previous one (see objects/shapes.py)
    WOOL = 78
    DOOR = 79
    BED = 95
    FURNACE = 103


# The voxels from this one are not solid: they don't hide the faces behind them, and the
# player can go through them
FIRST_NON_SOLID = Texture.WATER.value
FIRST_PLANT = Texture.TALL_GRASS.value

# The chest is solid, but smaller than a voxel: it doesn't hide the faces behind it. It has
# an id for each direction and each part of a large chest (see srcs/chests.py)
CHEST = Texture.CHEST.value
LAST_CHEST = CHEST + 11

WOOL = Texture.WOOL.value  # A normal cube, unlike all the others after FIRST_NON_SOLID
DOOR = Texture.DOOR.value
BED = Texture.BED.value
FURNACE = Texture.FURNACE.value
LAST_VOXEL = FURNACE + 7

VOXEL_IDS = {voxel.value for voxel in Texture}  # Those that can be in the inventory
# Lines of assets/textures.png, when it's not the id of the voxel: 3 images on each one
FURNITURE_ROW = CHEST + 4
WOOL_ROW = FURNITURE_ROW + 4

LEAVES = (
    Texture.NORMAL_LEAVES.value,
    Texture.OAK_LEAVES.value,
    Texture.SAKURA_LEAVES.value,
    Texture.DARK_LEAVES.value,
    Texture.BIRCH_LEAVES.value,
)

# The voxels that shine, and how far (see meshes/light.py)
LIGHTS = {
    Texture.GLOWSTONE.value: 15,
    Texture.TORCH.value: 14,
    Texture.PORTAL.value: 11,
    **{FURNACE + facing * 2 + 1: 13 for facing in range(4)},  # When it's lit
}

# Where the seeds and the saplings can be planted
SOILS = (
    Texture.GRASS.value,
    Texture.DIRT.value,
    Texture.SWAMP_GRASS.value,
    Texture.DRY_GRASS.value,
    Texture.SNOWY_GRASS.value,
    Texture.FARMLAND.value,
)


# What we hear when walking on a voxel. For all the others, it's "ground"
STEP_SOUNDS = {
    "stone": (
        *(Texture.STONE, Texture.COBBLESTONE, Texture.STONE_BRICKS, Texture.BRICKS),
        *(Texture.COAL_ORE, Texture.IRON_ORE, Texture.GOLD_ORE, Texture.DIAMOND_ORE),
        *(Texture.TERRACOTTA, Texture.LIGHT_TERRACOTTA, Texture.BROWN_TERRACOTTA),
        *(Texture.IRON_BLOCK, Texture.GOLD_BLOCK, Texture.DIAMOND_BLOCK),
        *(Texture.NETHERRACK, Texture.OBSIDIAN, Texture.GLOWSTONE),
    ),
    "sand": (Texture.SAND, Texture.RED_SAND, Texture.SOUL_SAND),
    "wood": (
        *(Texture.WOOD, Texture.DARK_WOOD, Texture.BIRCH_WOOD),
        *(Texture.OAK_PLANK, Texture.BEEHIVE, Texture.CHEST),
    ),
    "snow": (Texture.SNOW, Texture.SNOWY_GRASS),
}
VOXEL_STEP_SOUNDS = {
    voxel.value: sound for sound, voxels in STEP_SOUNDS.items() for voxel in voxels
}
VOXEL_STEP_SOUNDS.update({id: "wood" for id in range(CHEST, LAST_CHEST + 1)})
VOXEL_STEP_SOUNDS.update({id: "wood" for id in range(DOOR, FURNACE)})
VOXEL_STEP_SOUNDS.update({id: "stone" for id in range(FURNACE, LAST_VOXEL + 1)})


def is_solid(voxel_id: int) -> bool:
    """Checks if a voxel blocks the player: not air, water or a plant."""
    return 0 < voxel_id < FIRST_NON_SOLID or voxel_id >= CHEST


def is_chest(voxel_id: int) -> bool:
    return CHEST <= voxel_id <= LAST_CHEST


def is_door(voxel_id: int) -> bool:
    return DOOR <= voxel_id < BED


def is_bed(voxel_id: int) -> bool:
    return BED <= voxel_id < FURNACE


def is_furnace(voxel_id: int) -> bool:
    return FURNACE <= voxel_id <= LAST_VOXEL


def is_plant(voxel_id: int) -> bool:
    """Checks if it's a plant, or something as thin: a torch, a portal."""
    return FIRST_PLANT <= voxel_id < CHEST


def is_water(voxel_id: int) -> bool:
    return FIRST_NON_SOLID <= voxel_id < FIRST_PLANT


# Tint and view distance (in voxels) under the water
UNDERWATER_COLOR = vec3(0.05, 0.2, 0.45)
UNDERWATER_DISTANCE = 40.0


# The fog of the Nether, instead of the sky
NETHER_COLOR = vec3(0.22, 0.045, 0.04)


# Cloud settings
CLOUD_COLOR = vec3(1.0, 1.0, 1.0)
CLOUD_SCALE = 25
CLOUD_HEIGHT = 190
CLOUD_THICKNESS = 9
CLOUD_SPEED = 3.0  # In voxels per second
CLOUD_AREA = 192  # Side of the cloud square around the player, in cloud cells
CLOUD_MARGIN = 16  # Cells the player can cross before the clouds are rebuilt
