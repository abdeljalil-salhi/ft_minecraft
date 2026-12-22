"""
Trees and small plants. There is no model: each tree is built voxel by voxel from its
own random height, width, shape and density of leaves.
"""

from numba import njit
from numpy import ndarray

from objects.texturing import Texture
from settings import CHUNK_AREA, CHUNK_SIZE
from srcs.biomes import Biome
from srcs.noise import noise2, random3

TREE_MARGIN = 6  # Maximum distance between the trunk and the leaves

# Shapes of trees
ROUND = 0  # A ball of leaves
CONE = 1  # Like a fir tree, larger at the bottom
FLAT = 2  # Like an acacia: wide and thin, at the top of the trunk


@njit(cache=True)
def set_voxel(
    voxels: ndarray, wx: int, wy: int, wz: int, x: int, y: int, z: int, voxel_id: int
) -> None:
    """
    Changes a voxel from its world position, if it's in the chunk. A trunk can replace
    leaves, but nothing replaces the ground.
    """
    x, y, z = x - wx, y - wy, z - wz
    if not (0 <= x < CHUNK_SIZE and 0 <= y < CHUNK_SIZE and 0 <= z < CHUNK_SIZE):
        return
    index = x + CHUNK_SIZE * z + CHUNK_AREA * y
    if voxels[index] == 0 or (is_wood(voxel_id) and is_leaves(voxels[index])):
        voxels[index] = voxel_id


@njit(cache=True)
def is_wood(voxel_id: int) -> bool:
    return voxel_id in (
        Texture.WOOD.value,
        Texture.DARK_WOOD.value,
        Texture.BIRCH_WOOD.value,
    )


@njit(cache=True)
def is_leaves(voxel_id: int) -> bool:
    return voxel_id in (
        Texture.NORMAL_LEAVES.value,
        Texture.OAK_LEAVES.value,
        Texture.SAKURA_LEAVES.value,
        Texture.DARK_LEAVES.value,
        Texture.BIRCH_LEAVES.value,
    )


@njit(cache=True)
def add_tree(
    seed: int, voxels: ndarray, wx: int, wy: int, wz: int, x: int, y: int, z: int, biome: int
) -> None:
    """
    Adds the tree growing at the given position, if there is one.

    Args:
        voxels (ndarray): Voxels of the chunk
        wx, wy, wz (int): World position of the first voxel of the chunk
        x, y, z (int): World position of the first voxel above the ground
        biome (int): Biome at this position
    """
    chance = random3(seed, x, 0, z, 41)
    if chance > 0.02:
        return  # Most of the positions: stop as early as possible

    kind = random3(seed, x, 0, z, 42)  # Which species
    size = random3(seed, x, 0, z, 43)  # From 0 (small) to 1 (big)
    width = random3(seed, x, 0, z, 44)
    density = 0.65 + 0.35 * random3(seed, x, 0, z, 45)  # Part of the leaves that are present
    # Some places have more trees than others
    woods = 0.6 + noise2(seed, x * 0.015 + 20.5, z * 0.015)

    if biome == Biome.FOREST.value:
        if chance > 0.016 * woods:
            return
        if kind < 0.3:
            wood, leaves = Texture.BIRCH_WOOD.value, Texture.BIRCH_LEAVES.value
            height, radius, thickness = 6 + 4 * size, 1.6 + 0.9 * width, 2.6 + size
        else:
            wood, leaves = Texture.WOOD.value, Texture.NORMAL_LEAVES.value
            height, radius, thickness = 4 + 5 * size, 2.2 + 2.0 * width, 1.8 + 1.5 * size
        shape = ROUND

    elif biome == Biome.SAKURA.value:
        if chance > 0.011 * woods:
            return
        wood, shape = Texture.DARK_WOOD.value, ROUND
        leaves = Texture.SAKURA_LEAVES.value if kind < 0.85 else Texture.OAK_LEAVES.value
        height, radius, thickness = 4 + 4 * size, 2.6 + 2.2 * width, 1.5 + 1.2 * size

    elif biome == Biome.SWAMP.value:
        if chance > 0.007 * woods:
            return
        wood, leaves, shape = Texture.DARK_WOOD.value, Texture.DARK_LEAVES.value, ROUND
        height, radius, thickness = 5 + 4 * size, 3.0 + 2.4 * width, 1.3 + size

    elif biome == Biome.SAVANNA.value:
        if chance > 0.0022:
            return
        wood, leaves, shape = Texture.WOOD.value, Texture.BIRCH_LEAVES.value, FLAT
        height, radius, thickness = 5 + 5 * size, 3.2 + 2.4 * width, 1.4

    elif biome == Biome.MOUNTAIN.value:
        # No tree near the top
        if chance > 0.010 * woods or y > 88:
            return
        wood, leaves, shape = Texture.DARK_WOOD.value, Texture.DARK_LEAVES.value, CONE
        height, radius, thickness = 7 + 7 * size, 2.2 + 1.6 * width, 0.0

    elif chance < 0.003:
        # Desert and canyon: a cactus, 1 to 4 voxels high
        for i in range(1 + int(4 * size)):
            set_voxel(voxels, wx, wy, wz, x, y + i, z, Texture.CACTUS.value)
        return
    else:
        return

    height = int(height)
    # Nothing to do if the tree is completely above or under the chunk
    if y > wy + CHUNK_SIZE or y + height + 5 < wy:
        return

    for i in range(height):
        set_voxel(voxels, wx, wy, wz, x, y + i, z, wood)
    add_leaves(
        seed, voxels, wx, wy, wz, x, y, z, leaves, shape, height, radius, thickness, density
    )

    # A beehive under the leaves
    if biome == Biome.FOREST.value and random3(seed, x, 0, z, 46) < 0.03:
        hive_y = y + height - int(thickness) - 1
        set_voxel(voxels, wx, wy, wz, x + 1, hive_y, z, Texture.BEEHIVE.value)


@njit(cache=True)
def add_leaves(
    seed: int, voxels: ndarray,
    wx: int,
    wy: int,
    wz: int,
    x: int,
    y: int,
    z: int,
    leaves: int,
    shape: int,
    height: int,
    radius: float,
    thickness: float,
    density: float,
) -> None:
    top = y + height
    if shape == CONE:
        bottom, end = y + 2 + height // 5, top + 1
    else:
        bottom, end = top - 1 - int(thickness), top + int(thickness)

    for leaf_y in range(bottom, end + 1):
        # Radius of this layer of leaves
        if shape == CONE:
            # Smaller and smaller, with 1 layer out of 2 larger to look like branches
            layer = radius * (end - leaf_y) / (end - bottom) + 0.5 * ((end - leaf_y) % 2)
        else:
            # A ball, flattened: Pythagoras gives the width at each height
            distance = (leaf_y - (top - 0.5)) / (thickness + 0.7)
            layer = radius * max(1 - distance * distance, 0.0) ** 0.5
            if shape == FLAT and leaf_y > top:
                layer *= 0.6

        reach = min(int(layer + 0.5), TREE_MARGIN)
        for dx in range(-reach, reach + 1):
            for dz in range(-reach, reach + 1):
                distance = (dx * dx + dz * dz) ** 0.5
                if distance > layer + 0.3:
                    continue
                # Some leaves are missing, but only on the outside
                if distance > layer - 1.0 and (
                    random3(seed, x + dx, leaf_y, z + dz, 47) > density
                ):
                    continue
                set_voxel(voxels, wx, wy, wz, x + dx, leaf_y, z + dz, leaves)


@njit(cache=True)
def add_plant(seed: int, x: int, y: int, z: int, biome: int) -> int:
    """Returns the small plant growing at the given position, or 0."""
    chance = random3(seed, x, 0, z, 51)
    kind = random3(seed, x, 0, z, 52)

    if biome in (Biome.DESERT.value, Biome.CANYON.value):
        return Texture.DEAD_BUSH.value if chance < 0.004 else 0

    if biome == Biome.SAVANNA.value:
        return Texture.TALL_GRASS.value if chance < 0.10 else 0

    if biome == Biome.SWAMP.value:
        if chance < 0.02:
            if kind < 0.6:
                return Texture.BROWN_MUSHROOM.value
            return Texture.RED_MUSHROOM.value
        return Texture.TALL_GRASS.value if chance < 0.08 else 0

    if biome == Biome.MOUNTAIN.value:
        if y > 72:
            return 0
        return Texture.TALL_GRASS.value if chance < 0.02 else 0

    # Forest and sakura: the flowers grow in groups
    if noise2(seed, x * 0.06, z * 0.06 + 40.5) > 0.35 and chance < 0.14:
        if noise2(seed, x * 0.02 + 80.5, z * 0.02) > 0:
            return Texture.RED_FLOWER.value if kind < 0.5 else Texture.YELLOW_FLOWER.value
        return Texture.BLUE_FLOWER.value
    if chance < 0.003:
        return Texture.RED_MUSHROOM.value if kind < 0.5 else Texture.BROWN_MUSHROOM.value
    return Texture.TALL_GRASS.value if chance < 0.07 else 0
