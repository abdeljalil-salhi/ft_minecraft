from enum import Enum
from glm import vec3

from settings import CHUNK_SIZE, WORLD_HEIGHT


# Color constants
SKYBOX_COLOR = vec3(0.58, 0.83, 0.99)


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


# Terrain levels
class TerrainLevel(Enum):
    """
    Enum representing different terrain levels in the game.
    """

    SAND = 7
    GRASS = 8
    DIRT = 40
    STONE = 49
    SNOW = 54


# Tree settings
TREE_PROBABILITY = 0.02
TREE_WIDTH, TREE_HEIGHT = 4, 8
TREE_H_WIDTH, TREE_H_HEIGHT = TREE_WIDTH // 2, TREE_HEIGHT // 2

BEEHIVE_PROBABILITY = 0.03


# Water settings
WATER_LINE = 5.8
WATER_AREA = 24000  # Side of the water square, always centered on the player


# Cloud settings
CLOUD_COLOR = vec3(1.0, 1.0, 1.0)
CLOUD_SCALE = 25
CLOUD_HEIGHT = WORLD_HEIGHT * CHUNK_SIZE * 2
CLOUD_SPEED = 3.0  # In voxels per second
CLOUD_AREA = 192  # Side of the cloud square around the player, in cloud cells
CLOUD_MARGIN = 16  # Cells the player can cross before the clouds are rebuilt

# Cluster parameters
CLUSTER_FREQUENCY = 0.05  # Frequency changes every 50 voxels (higher = more frequent)
CLUSTER_THRESHOLD = (
    0.765  # Threshold for placing a cluster, in [-1, 1] noise (higher = rarer)
)
