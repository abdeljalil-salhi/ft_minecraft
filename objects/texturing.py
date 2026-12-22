from enum import Enum
from glm import normalize, vec3


# Color constants
SKYBOX_COLOR = vec3(0.58, 0.83, 0.99)

# From the ground to the sun
SUN_DIRECTION = normalize(vec3(0.55, 0.75, 0.35))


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
    # Not solid (see `FIRST_NON_SOLID`)
    WATER = 32
    TALL_GRASS = 33
    RED_FLOWER = 34
    YELLOW_FLOWER = 35
    BLUE_FLOWER = 36
    RED_MUSHROOM = 37
    BROWN_MUSHROOM = 38
    DEAD_BUSH = 39


# The voxels from this one are not solid: they don't hide the faces behind them, and the
# player can go through them
FIRST_NON_SOLID = Texture.WATER.value
FIRST_PLANT = Texture.TALL_GRASS.value


def is_solid(voxel_id: int) -> bool:
    """Checks if a voxel blocks the player: not air, water or a plant."""
    return 0 < voxel_id < FIRST_NON_SOLID


# Tint and view distance (in voxels) under the water
UNDERWATER_COLOR = vec3(0.05, 0.2, 0.45)
UNDERWATER_DISTANCE = 40.0


# Cloud settings
CLOUD_COLOR = vec3(1.0, 1.0, 1.0)
CLOUD_SCALE = 25
CLOUD_HEIGHT = 190
CLOUD_THICKNESS = 9
CLOUD_SPEED = 3.0  # In voxels per second
CLOUD_AREA = 192  # Side of the cloud square around the player, in cloud cells
CLOUD_MARGIN = 16  # Cells the player can cross before the clouds are rebuilt
