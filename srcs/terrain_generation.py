from numba import njit
from numpy import empty, ndarray

from objects.texturing import Texture
from settings import CHUNK_AREA, CHUNK_SIZE, SEA_LEVEL, WORLD_HEIGHT
from srcs.biomes import NETHER_X, Biome, get_column
from srcs.nether import generate_nether
from srcs.noise import hash3, noise2, noise3, random3
from srcs.vegetation import TREE_MARGIN, add_plant, add_tree
from srcs.villages import add_village, find_villages, is_in_village

# The random decisions of `random3` each use a different salt:
# 11-12: biomes, 21-29: this file, 41-52: vegetation, 61-63: villages,
# 71: Nether

SNOW_HEIGHT = SEA_LEVEL + 56  # Top of the mountains

# Ores: (voxel id, highest y, chance per cell, number of steps of the vein)
ORE_CELL = 12  # The world is divided in cubes of this size, with 1 vein at most per ore
ORES = (
    (Texture.COAL_ORE.value, 110, 0.45, 26),
    (Texture.IRON_ORE.value, 70, 0.35, 18),
    (Texture.GOLD_ORE.value, 34, 0.20, 12),
    (Texture.DIAMOND_ORE.value, 18, 0.14, 9),
)
ORE_MARGIN = 6  # How far a vein can go out of its cell


@njit(cache=True)
def get_index(x: int, y: int, z: int) -> int:
    return x + CHUNK_SIZE * z + CHUNK_AREA * y


# nogil: lets the other threads run during this function (it's called by the workers)
@njit(nogil=True, cache=True)
def generate_terrain(seed: int, voxels: ndarray, wx: int, wy: int, wz: int) -> None:
    """
    Fills the voxels of a chunk.

    Args:
        voxels (ndarray): Voxels of the chunk, full of 0
        wx, wy, wz (int): World position of the first voxel of the chunk
    """
    if wx >= NETHER_X // 2:
        generate_nether(seed, voxels, wx, wy, wz)
        return

    # The trees of the neighboring chunks can have leaves in this one, so the ground is
    # computed a bit further than the chunk
    size = CHUNK_SIZE + 2 * TREE_MARGIN
    heights = empty((size, size), dtype="int32")
    biomes = empty((size, size), dtype="uint8")
    for x in range(size):
        for z in range(size):
            heights[x, z], biomes[x, z] = get_column(
                seed, wx + x - TREE_MARGIN, wz + z - TREE_MARGIN
            )

    for x in range(CHUNK_SIZE):
        for z in range(CHUNK_SIZE):
            height = heights[x + TREE_MARGIN, z + TREE_MARGIN]
            biome = biomes[x + TREE_MARGIN, z + TREE_MARGIN]
            fill_column(seed, voxels, x, z, wx, wy, wz, height, biome)

    add_ores(seed, voxels, wx, wy, wz)

    # Before the plants, that only grow where there is space
    villages = find_villages(seed, wx, wz, TREE_MARGIN)
    for i in range(len(villages)):
        village_x, village_z, village_biome = villages[i]
        add_village(seed, voxels, wx, wy, wz, village_x, village_z, village_biome)

    for x in range(size):
        for z in range(size):
            height = heights[x, z]
            # Nothing grows in the water, or above the entrance of a cave
            tx, tz = wx + x - TREE_MARGIN, wz + z - TREE_MARGIN
            if height < SEA_LEVEL or is_cave(seed, tx, height - 1, tz, height):
                continue
            if is_in_village(tx, tz, villages):
                continue
            add_tree(seed, voxels, wx, wy, wz, tx, height, tz, biomes[x, z])

    for x in range(CHUNK_SIZE):
        for z in range(CHUNK_SIZE):
            height = heights[x + TREE_MARGIN, z + TREE_MARGIN]
            y = height - wy
            if height < SEA_LEVEL or not 0 <= y < CHUNK_SIZE:
                continue
            if is_in_village(wx + x, wz + z, villages):
                continue
            if voxels[get_index(x, y, z)] or is_cave(
                seed, wx + x, height - 1, wz + z, height
            ):
                continue
            voxels[get_index(x, y, z)] = add_plant(
                seed, wx + x, height, wz + z, biomes[x + TREE_MARGIN, z + TREE_MARGIN]
            )


@njit(cache=True)
def fill_column(
    seed: int,
    voxels: ndarray,
    x: int,
    z: int,
    wx: int,
    wy: int,
    wz: int,
    height: int,
    biome: int,
) -> None:
    """Fills the ground and the water of a column of the chunk."""
    top = max(height, SEA_LEVEL)
    for y in range(min(top - wy, CHUNK_SIZE)):
        world_y = wy + y
        if world_y >= height:
            voxels[get_index(x, y, z)] = Texture.WATER.value
        elif not is_cave(seed, wx + x, world_y, wz + z, height):
            voxels[get_index(x, y, z)] = get_ground(
                seed, wx + x, world_y, wz + z, height, biome
            )


@njit(cache=True)
def is_cave(seed: int, x: int, y: int, z: int, height: int) -> bool:
    """
    Checks if there is a cave at the given position.

    Wormholes: a 3D noise is close to 0 along a curved surface. Where 2 different
    surfaces cross each other, it makes a curved line: that's the path of the tunnel.
    """
    if y < 2:
        return False  # Keep a floor

    # The tunnels are thinner near the ground, else it would be full of holes. Where the
    # third noise is high they keep their size, which makes the natural entrances
    depth = height - y
    if height <= SEA_LEVEL + 2:
        # Under the water and the beaches: stay far, the water would be above a hole
        if depth < 8:
            return False
        size = 0.075
    elif depth < 12:
        size = 0.075 if noise2(seed, x * 0.018 + 640.5, z * 0.018) > 0.42 else 0.0
        if size == 0.0 and depth >= 6:
            size = 0.035
        if size == 0.0:
            return False
    else:
        size = 0.075

    if abs(noise3(seed, x * 0.021, y * 0.03, z * 0.021)) < size:
        if abs(noise3(seed, x * 0.021 + 150.5, y * 0.03, z * 0.021 + 70.5)) < size:
            return True

    # Big rooms, only deep in the ground
    return (
        y < 28
        and depth > 14
        and noise3(seed, x * 0.028, y * 0.05 + 300.5, z * 0.028) > 0.52
    )


@njit(cache=True)
def get_ground(seed: int, x: int, y: int, z: int, height: int, biome: int) -> int:
    """Chooses the solid voxel at the given position, from its depth and its biome."""
    depth = height - 1 - y
    soil = 3 + hash3(seed, x, 0, z) % 3  # Thickness of the layer above the stone

    # The canyon has no soil: its colored layers go deep in the ground
    if biome == Biome.CANYON.value and depth < 45 and height > SEA_LEVEL + 2:
        return get_canyon_layer(seed, x, y, z, depth, height)

    if depth >= soil:
        return Texture.STONE.value

    # Bottom of the water, and beaches
    if height <= SEA_LEVEL + 1:
        if biome == Biome.SWAMP.value:
            if height > SEA_LEVEL and depth == 0:
                return Texture.SWAMP_GRASS.value
            return Texture.MUD.value
        if height < SEA_LEVEL - 3 and noise2(seed, x * 0.05, z * 0.05) > 0.2:
            return Texture.GRAVEL.value
        if biome == Biome.CANYON.value:
            return Texture.RED_SAND.value
        return Texture.SAND.value

    if biome == Biome.DESERT.value:
        return Texture.SAND.value

    if biome == Biome.MOUNTAIN.value:
        return get_mountain_ground(seed, x, y, z, depth)

    if depth > 0:
        return Texture.MUD.value if biome == Biome.SWAMP.value else Texture.DIRT.value
    if biome == Biome.SWAMP.value:
        return Texture.SWAMP_GRASS.value
    if biome == Biome.SAVANNA.value:
        return Texture.DRY_GRASS.value
    return Texture.GRASS.value


@njit(cache=True)
def get_canyon_layer(seed: int, x: int, y: int, z: int, depth: int, height: int) -> int:
    # The bottom of the canyon and the top of the plateau are covered by sand
    if depth < 2 and (height < SEA_LEVEL + 10 or height > SEA_LEVEL + 44):
        return Texture.RED_SAND.value

    # The color only depends on the height, with small waves to look natural
    layer = (y + int(3 * noise2(seed, x * 0.012, z * 0.012))) // 2
    color = hash3(seed, layer, 7, 0) % 8
    if color < 4:
        return Texture.TERRACOTTA.value
    if color < 6:
        return Texture.RED_SAND.value
    return (
        Texture.LIGHT_TERRACOTTA.value if color == 6 else Texture.BROWN_TERRACOTTA.value
    )


@njit(cache=True)
def get_mountain_ground(seed: int, x: int, y: int, z: int, depth: int) -> int:
    # Moves the limits up and down, else they would be perfectly flat
    limit = y + 7 * noise2(seed, x * 0.04, z * 0.04) + 5 * random3(seed, x, y, z, 21)
    if limit > SNOW_HEIGHT:
        return Texture.SNOW.value
    if limit > SEA_LEVEL + 40:
        return Texture.STONE.value
    if noise2(seed, x * 0.03 + 60.5, z * 0.03) > 0.35:
        return Texture.GRAVEL.value
    if depth > 0:
        return Texture.DIRT.value
    return Texture.SNOWY_GRASS.value if limit > SEA_LEVEL + 30 else Texture.GRASS.value


@njit(cache=True)
def add_ores(seed: int, voxels: ndarray, wx: int, wy: int, wz: int) -> None:
    """
    Adds veins of ore in the stone.

    A vein is a random walk: it starts somewhere in its cell, then moves by 1 voxel at
    each step, leaving some ore around its path. A vein can cross several chunks: each
    one follows the whole path, but only changes its own voxels.
    """
    first_x, last_x = (wx - ORE_MARGIN) // ORE_CELL, (
        wx + CHUNK_SIZE + ORE_MARGIN
    ) // ORE_CELL
    first_y, last_y = (wy - ORE_MARGIN) // ORE_CELL, (
        wy + CHUNK_SIZE + ORE_MARGIN
    ) // ORE_CELL
    first_z, last_z = (wz - ORE_MARGIN) // ORE_CELL, (
        wz + CHUNK_SIZE + ORE_MARGIN
    ) // ORE_CELL

    for cx in range(first_x, last_x + 1):
        for cy in range(max(first_y, 0), last_y + 1):
            for cz in range(first_z, last_z + 1):
                for ore in range(len(ORES)):
                    voxel_id, max_y, chance, steps = ORES[ore]
                    if cy * ORE_CELL >= max_y:
                        continue
                    if random3(seed, cx, cy, cz, 22 + ore) < chance:
                        add_vein(
                            seed, voxels, wx, wy, wz, cx, cy, cz, ore, voxel_id, steps
                        )


@njit(cache=True)
def add_vein(
    seed: int,
    voxels: ndarray,
    wx: int,
    wy: int,
    wz: int,
    cx: int,
    cy: int,
    cz: int,
    ore: int,
    voxel_id: int,
    steps: int,
) -> None:
    start = hash3(seed, cx * 4 + ore, cy, cz)
    start_x = cx * ORE_CELL + start % ORE_CELL
    start_y = cy * ORE_CELL + (start >> 8) % ORE_CELL
    start_z = cz * ORE_CELL + (start >> 16) % ORE_CELL

    x, y, z = start_x, start_y, start_z
    for step in range(steps):
        lx, ly, lz = x - wx, y - wy, z - wz
        if 0 <= lx < CHUNK_SIZE and 0 <= ly < CHUNK_SIZE and 0 <= lz < CHUNK_SIZE:
            index = get_index(lx, ly, lz)
            if voxels[index] == Texture.STONE.value:
                voxels[index] = voxel_id

        # Take a random direction, coming back when it's too far from the start
        direction = hash3(seed, start & 0xFFFF, step, ore + cy) % 6
        side = 1 if direction & 1 else -1
        if direction < 2:
            x += side if abs(x + side - start_x) < ORE_MARGIN else -side
        elif direction < 4:
            y += side if abs(y + side - start_y) < ORE_MARGIN else -side
        else:
            z += side if abs(z + side - start_z) < ORE_MARGIN else -side
