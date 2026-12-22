from numba import njit
from numpy import ndarray

from objects.texturing import (
    BEEHIVE_PROBABILITY,
    CLUSTER_FREQUENCY,
    CLUSTER_THRESHOLD,
    TREE_H_HEIGHT,
    TREE_H_WIDTH,
    TREE_HEIGHT,
    TREE_PROBABILITY,
    TerrainLevel,
    Texture,
)
from srcs.noise import fade, noise2, noise3, random3
from settings import CENTER_Y, CHUNK_AREA, CHUNK_SIZE

# Salts for `random3`: one per decision, so they don't share the same random number
SALT_SURFACE = 1
SALT_TREE = 2
SALT_LEAF_TYPE = 3
SALT_LEAF_SHAPE = 4
SALT_BEEHIVE = 5

# Controls the size of the continents: higher = smaller, lower = larger
CONTINENT_FREQUENCY = 0.0015


@njit
def get_height(x: int, z: int) -> int:
    # Continents: very wide noise, turned into 0 in the sea and 1 on the land,
    # with a smooth slope in between (the coast)
    continent = noise2(x * CONTINENT_FREQUENCY, z * CONTINENT_FREQUENCY)
    land = fade(min(max((continent + 0.35) / 0.35, 0.0), 1.0))

    # Terrain parameters
    amplitude1 = CENTER_Y
    amplitude2, amplitude4, amplitude8 = (
        amplitude1 * 0.5,
        amplitude1 * 0.25,
        amplitude1 * 0.125,
    )
    frequency1 = 0.005
    frequency2, frequency4, frequency8 = frequency1 * 2, frequency1 * 4, frequency1 * 8

    # Erosion effect
    if noise2(0.1 * x, 0.1 * z) < 0:
        amplitude1 /= 1.05

    # Terrain generation
    height = noise2(x * frequency1, z * frequency1) * amplitude1 + amplitude1
    height += noise2(x * frequency2, z * frequency2) * amplitude2 - amplitude2
    height += noise2(x * frequency4, z * frequency4) * amplitude4 + amplitude4
    height += noise2(x * frequency8, z * frequency8) * amplitude8 - amplitude8

    # Always at least 1 voxel, to have a seabed
    return int(max(height * land, 1))


@njit
def get_index(x: int, y: int, z: int) -> int:
    return x + CHUNK_SIZE * z + CHUNK_AREA * y


@njit
def set_voxel_id(
    voxels: ndarray,
    x: int,
    y: int,
    z: int,
    wx: int,
    wy: int,
    wz: int,
    world_height: int,
) -> None:
    voxel_id = 0

    if wy < world_height - 1:
        # Generating caves
        if (
            noise3(wx * 0.09, wy * 0.09, wz * 0.09) > 0
            and noise2(wx * 0.1, wz * 0.1) * 3 + 3 < wy < world_height - 10
        ):
            voxel_id = 0
        else:
            if is_in_cluster(wx, wy, wz):
                voxel_id = Texture.DIAMOND_ORE.value
            else:
                voxel_id = Texture.STONE.value
    else:
        rng = int(7 * random3(wx, wy, wz, SALT_SURFACE))
        ry = wy - rng
        if TerrainLevel.SNOW.value <= ry < world_height:
            voxel_id = Texture.SNOW.value
        elif TerrainLevel.STONE.value <= ry < TerrainLevel.SNOW.value:
            voxel_id = Texture.STONE.value
        elif TerrainLevel.DIRT.value <= ry < TerrainLevel.STONE.value:
            voxel_id = Texture.DIRT.value
        elif TerrainLevel.GRASS.value <= ry < TerrainLevel.DIRT.value:
            voxel_id = Texture.GRASS.value
        else:
            voxel_id = Texture.SAND.value

    voxels[get_index(x, y, z)] = voxel_id

    if wy < TerrainLevel.DIRT.value:
        generate_tree(voxels, x, y, z, voxel_id, wx, wy, wz)


@njit
def is_in_cluster(wx: int, wy: int, wz: int) -> bool:
    # The noise is smooth, so the voxels above the threshold are always grouped together
    return (
        noise3(wx * CLUSTER_FREQUENCY, wy * CLUSTER_FREQUENCY, wz * CLUSTER_FREQUENCY)
        > CLUSTER_THRESHOLD
    )


@njit
def generate_tree(
    voxels: ndarray, x: int, y: int, z: int, voxel_id: int, wx: int, wy: int, wz: int
):
    if voxel_id != Texture.GRASS.value:
        return None
    if random3(wx, wy, wz, SALT_TREE) > TREE_PROBABILITY:
        return None
    if y + TREE_HEIGHT >= CHUNK_SIZE:
        return None
    if x - TREE_H_WIDTH < 0 or x + TREE_H_WIDTH >= CHUNK_SIZE:
        return None
    if z - TREE_H_WIDTH < 0 or z + TREE_H_WIDTH >= CHUNK_SIZE:
        return None

    # Determine biome based on world coordinates
    biome_frequency = (
        0.005  # Controls biome size: higher = smaller biomes, lower = larger biomes
    )
    biome_noise = noise2(wx * biome_frequency, wz * biome_frequency)

    # Assign primary leaf type based on biome
    if biome_noise < -0.33:
        primary_leaf_type = Texture.SAKURA_LEAVES.value
    elif biome_noise < 0.33:
        primary_leaf_type = Texture.NORMAL_LEAVES.value
    else:
        primary_leaf_type = Texture.OAK_LEAVES.value

    # Introduce mixing: 10% chance of Normal leaves in Sakura/Oak biomes
    leaf_type = primary_leaf_type
    if random3(wx, wy, wz, SALT_LEAF_TYPE) < 0.1:
        leaf_type = Texture.NORMAL_LEAVES.value

    # Generate dirt under the tree
    voxels[get_index(x, y, z)] = Texture.DIRT.value

    # Generate leaves
    m = 0
    for n, iy in enumerate(range(TREE_H_HEIGHT, TREE_HEIGHT - 1)):
        k = iy % 2
        rng = int(random3(wx, wy + iy, wz, SALT_LEAF_SHAPE) * 2)
        for ix in range(-TREE_H_WIDTH + m, TREE_H_WIDTH - m * rng):
            for iz in range(-TREE_H_WIDTH + m * rng, TREE_H_WIDTH - m):
                if (ix + iz) % 4:
                    voxels[get_index(x + ix + k, y + iy, z + iz + k)] = leaf_type
        m += 1 if n > 0 else 3 if n > 1 else 0

    # Generate tree trunk
    for iy in range(1, TREE_HEIGHT - 2):
        voxels[get_index(x, y + iy, z)] = Texture.WOOD.value

    # Generate tree top
    voxels[get_index(x, y + TREE_HEIGHT - 2, z)] = leaf_type

    # Generate beehive
    if random3(wx, wy, wz, SALT_BEEHIVE) < BEEHIVE_PROBABILITY:
        voxels[get_index(x + 1, y + TREE_HEIGHT - 5, z)] = Texture.BEEHIVE.value
