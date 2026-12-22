"""
Villages: a well, houses and farms along 2 paths that cross each other. Like the trees,
they only depend on the position and the seed, and can go over several chunks.
"""

from numba import njit
from numpy import empty, ndarray

from objects.texturing import BED, CHEST, DOOR, Texture
from settings import CHUNK_AREA, CHUNK_SIZE, SEA_LEVEL
from srcs.biomes import Biome, get_column
from srcs.noise import random3

# The world is divided in squares of this size, with 1 village at most
VILLAGE_CELL = 288
VILLAGE_CHANCE = 0.6
VILLAGE_RADIUS = 34  # Everything is closer than that to the center, on each axis

# Position of the buildings from the center
LOTS = (
    (-25, -9),
    (-13, -9),
    (13, -9),
    (25, -9),
    (-25, 9),
    (-13, 9),
    (13, 9),
    (25, 9),
)


@njit(cache=True)
def place(
    voxels: ndarray, wx: int, wy: int, wz: int, x: int, y: int, z: int, voxel_id: int
) -> None:
    """Replaces a voxel from its world position, if it's in the chunk."""
    x, y, z = x - wx, y - wy, z - wz
    if 0 <= x < CHUNK_SIZE and 0 <= y < CHUNK_SIZE and 0 <= z < CHUNK_SIZE:
        voxels[x + CHUNK_SIZE * z + CHUNK_AREA * y] = voxel_id


@njit(cache=True)
def get_village(seed: int, cell_x: int, cell_z: int) -> tuple:
    """Returns (exists, x, z, biome) for a cell. x and z are the center of the village."""
    space = VILLAGE_CELL - 2 * VILLAGE_RADIUS
    x = (
        cell_x * VILLAGE_CELL
        + VILLAGE_RADIUS
        + int(random3(seed, cell_x, 1, cell_z, 61) * space)
    )
    z = (
        cell_z * VILLAGE_CELL
        + VILLAGE_RADIUS
        + int(random3(seed, cell_x, 2, cell_z, 61) * space)
    )
    if random3(seed, cell_x, 0, cell_z, 61) > VILLAGE_CHANCE:
        return False, x, z, 0

    height, biome = get_column(seed, x, z)
    if biome not in (
        Biome.FOREST.value,
        Biome.SAKURA.value,
        Biome.SAVANNA.value,
        Biome.DESERT.value,
    ):
        return False, x, z, biome

    # The ground must be almost flat, and out of the water
    for dx in (-24, 0, 24):
        for dz in (-10, 10):
            other = get_column(seed, x + dx, z + dz)[0]
            if other <= SEA_LEVEL + 1 or abs(other - height) > 7:
                return False, x, z, biome
    return True, x, z, biome


@njit(cache=True)
def find_villages(seed: int, wx: int, wz: int, margin: int) -> ndarray:
    """Returns the villages that can touch a chunk: an array of [x, z, biome]"""
    reach = VILLAGE_RADIUS + margin
    villages = empty((9, 3), dtype="int64")
    count = 0
    for cell_x in range(
        (wx - reach) // VILLAGE_CELL, (wx + CHUNK_SIZE + reach) // VILLAGE_CELL + 1
    ):
        for cell_z in range(
            (wz - reach) // VILLAGE_CELL, (wz + CHUNK_SIZE + reach) // VILLAGE_CELL + 1
        ):
            exists, x, z, biome = get_village(seed, cell_x, cell_z)
            if exists and count < 9:
                villages[count] = x, z, biome
                count += 1
    return villages[:count]


@njit(cache=True)
def is_in_village(x: int, z: int, villages: ndarray) -> bool:
    for i in range(len(villages)):
        if (
            abs(x - villages[i, 0]) <= VILLAGE_RADIUS
            and abs(z - villages[i, 1]) <= VILLAGE_RADIUS // 2
        ):
            return True
    return False


@njit(cache=True)
def add_village(
    seed: int, voxels: ndarray, wx: int, wy: int, wz: int, x: int, z: int, biome: int
) -> None:
    add_paths(seed, voxels, wx, wy, wz, x, z)
    add_well(seed, voxels, wx, wy, wz, x, z)
    for i in range(len(LOTS)):
        dx, dz = LOTS[i]
        lot_x, lot_z = x + dx, z + dz
        kind = random3(seed, lot_x, 0, lot_z, 62)
        if kind < 0.28:
            add_farm(seed, voxels, wx, wy, wz, lot_x, lot_z)
        else:
            # The door is on the side of the path
            add_house(
                seed, voxels, wx, wy, wz, lot_x, lot_z, biome, -1 if dz > 0 else 1
            )


@njit(cache=True)
def add_paths(
    seed: int, voxels: ndarray, wx: int, wy: int, wz: int, x: int, z: int
) -> None:
    for dx in range(-31, 32):
        for dz in range(-14, 15):
            is_path = abs(dz) <= 1 or (abs(dx) <= 1)
            px, pz = x + dx, z + dz
            if not is_path or not (
                wx <= px < wx + CHUNK_SIZE and wz <= pz < wz + CHUNK_SIZE
            ):
                continue
            height = get_column(seed, px, pz)[0]
            if height > SEA_LEVEL:
                place(voxels, wx, wy, wz, px, height - 1, pz, Texture.PATH.value)

    # Lamps
    for dx in (-19, -7, 7, 19):
        px, pz = x + dx, z + 2
        height = get_column(seed, px, pz)[0]
        for i in range(3):
            place(voxels, wx, wy, wz, px, height + i, pz, Texture.DARK_WOOD.value)
        place(voxels, wx, wy, wz, px, height + 3, pz, Texture.GLOWSTONE.value)


@njit(cache=True)
def add_foundation(
    voxels: ndarray, wx: int, wy: int, wz: int, x: int, y: int, z: int, voxel_id: int
) -> None:
    """Fills the space under a building, and removes the ground that is inside of it."""
    for i in range(1, 9):
        place(voxels, wx, wy, wz, x, y - i, z, voxel_id)
    for i in range(7):
        place(voxels, wx, wy, wz, x, y + i, z, 0)


@njit(cache=True)
def add_well(
    seed: int, voxels: ndarray, wx: int, wy: int, wz: int, x: int, z: int
) -> None:
    y = get_column(seed, x, z)[0]
    stone = Texture.COBBLESTONE.value
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            add_foundation(voxels, wx, wy, wz, x + dx, y, z + dz, stone)
            if abs(dx) == 2 or abs(dz) == 2:
                place(voxels, wx, wy, wz, x + dx, y, z + dz, stone)
            else:
                for i in range(4):
                    water = Texture.WATER.value
                    place(voxels, wx, wy, wz, x + dx, y - i, z + dz, water)
            if abs(dx) == 2 and abs(dz) == 2:
                for i in range(1, 4):
                    wood = Texture.DARK_WOOD.value
                    place(voxels, wx, wy, wz, x + dx, y + i, z + dz, wood)
            plank = Texture.OAK_PLANK.value
            place(voxels, wx, wy, wz, x + dx, y + 4, z + dz, plank)


@njit(cache=True)
def add_farm(
    seed: int, voxels: ndarray, wx: int, wy: int, wz: int, x: int, z: int
) -> None:
    y = get_column(seed, x, z)[0]
    for dx in range(-4, 5):
        for dz in range(-4, 5):
            px, pz = x + dx, z + dz
            add_foundation(voxels, wx, wy, wz, px, y, pz, Texture.DIRT.value)
            if abs(dx) == 4 or abs(dz) == 4:
                place(voxels, wx, wy, wz, px, y - 1, pz, Texture.WOOD.value)
            elif dx == 0:
                place(voxels, wx, wy, wz, px, y - 1, pz, Texture.WATER.value)
            else:
                place(voxels, wx, wy, wz, px, y - 1, pz, Texture.FARMLAND.value)
                stage = min(int(random3(seed, px, 0, pz, 63) * 6), 3)
                place(voxels, wx, wy, wz, px, y, pz, Texture.WHEAT_0.value + stage)


@njit(cache=True)
def add_house(
    seed: int,
    voxels: ndarray,
    wx: int,
    wy: int,
    wz: int,
    x: int,
    z: int,
    biome: int,
    door_side: int,
) -> None:
    # The materials depend on the biome
    wall, corner, roof = (
        Texture.OAK_PLANK.value,
        Texture.WOOD.value,
        Texture.BRICKS.value,
    )
    if biome == Biome.DESERT.value:
        wall, corner = Texture.LIGHT_TERRACOTTA.value, Texture.TERRACOTTA.value
        roof = Texture.BROWN_TERRACOTTA.value
    elif biome == Biome.SAKURA.value:
        wall, corner = Texture.BIRCH_WOOD.value, Texture.DARK_WOOD.value
        roof = Texture.OAK_PLANK.value
    elif random3(seed, x, 1, z, 62) < 0.4:
        wall, roof = Texture.STONE_BRICKS.value, Texture.OAK_PLANK.value

    y = get_column(seed, x, z)[0]  # First voxel above the floor
    size = 3 + int(
        random3(seed, x, 2, z, 62) * 2
    )  # From the center to the walls: 3 or 4
    height = 3 + int(random3(seed, x, 3, z, 62) * 2)

    for dx in range(-size, size + 1):
        for dz in range(-size, size + 1):
            px, pz = x + dx, z + dz
            add_foundation(voxels, wx, wy, wz, px, y, pz, Texture.COBBLESTONE.value)
            place(voxels, wx, wy, wz, px, y - 1, pz, Texture.OAK_PLANK.value)
            is_x_wall, is_z_wall = abs(dx) == size, abs(dz) == size
            if not (is_x_wall or is_z_wall):
                continue
            is_door = dx == 0 and dz == door_side * size
            for i in range(height):
                voxel_id = corner if is_x_wall and is_z_wall else wall
                if is_door and i < 2:
                    voxel_id = 0
                elif i == 1 and (abs(dx) == 2 or abs(dz) == 1) and voxel_id == wall:
                    voxel_id = 0  # Windows
                place(voxels, wx, wy, wz, px, y + i, pz, voxel_id)

    # The way out, if the ground is higher in front of the door
    for i in range(1, 4):
        for j in range(3):
            place(voxels, wx, wy, wz, x, y + j, z + door_side * (size + i), 0)

    # A pyramid, going over the walls by 1 voxel
    for layer in range(size + 2):
        reach = size + 1 - layer
        for dx in range(-reach, reach + 1):
            for dz in range(-reach, reach + 1):
                if max(abs(dx), abs(dz)) == reach or layer == 0:
                    if layer == 0 and max(abs(dx), abs(dz)) < size:
                        continue  # Keep the inside empty
                    top = y + height + layer
                    place(voxels, wx, wy, wz, x + dx, top, z + dz, roof)

    # Furniture
    inside = size - 1
    place(voxels, wx, wy, wz, x + inside, y, z - door_side * inside, Texture.HAY.value)
    lamp = Texture.GLOWSTONE.value
    place(voxels, wx, wy, wz, x - inside, y, z - door_side * inside, lamp)
    # A chest against the wall in front of the door, sometimes a large one. These ids are
    # explained in srcs/chests.py: 9 is a chest looking at +Z, and 6 at -Z
    chest, back = CHEST + (9 if door_side == 1 else 6), z - door_side * inside
    if random3(seed, x, 4, z, 62) < 0.3:
        # The left half, as seen from the door, then the right one
        place(voxels, wx, wy, wz, x, y, back, chest + 1)
        place(voxels, wx, wy, wz, x + door_side, y, back, chest + 2)
    else:
        place(voxels, wx, wy, wz, x, y, back, chest)

    # The door, and a bed along the wall on its left. See objects/shapes.py for their ids
    door = DOOR + (12 if door_side == 1 else 8)
    for i in range(2):
        place(voxels, wx, wy, wz, x, y + i, z + door_side * size, door + i)
    bed = BED + (4 if door_side == 1 else 6)
    for i in range(2):
        place(voxels, wx, wy, wz, x - inside, y, z + door_side * (inside - i), bed + i)


@njit(cache=True)
def is_village_position(seed: int, x: int, z: int) -> bool:
    chunk_x, chunk_z = x // CHUNK_SIZE * CHUNK_SIZE, z // CHUNK_SIZE * CHUNK_SIZE
    return is_in_village(x, z, find_villages(seed, chunk_x, chunk_z, 0))
