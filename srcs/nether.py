"""
The Nether: huge caves under a ceiling, very far from the normal world but in the same
one. So the chunks, the saves and the network don't know that it's another dimension.
"""

from numba import njit
from numpy import empty, ndarray

from objects.texturing import Texture
from settings import CHUNK_AREA, CHUNK_SIZE
from srcs.biomes import NETHER_X
from srcs.noise import lerp, noise2, noise3, random3

FLOOR = 10  # Always solid under it
CEILING = 112  # And above it
STEP = 4  # See `get_ground`


def is_nether(x: float) -> bool:
    return x >= NETHER_X / 2


def get_other_side(x: float) -> float:
    """Where a portal goes: the same position, but in the other dimension."""
    return x - NETHER_X if is_nether(x) else x + NETHER_X


@njit(cache=True)
def get_density(seed: int, x: int, y: int, z: int) -> float:
    density = noise3(seed, x * 0.022, y * 0.03, z * 0.022)
    return density + 0.35 * noise3(seed, x * 0.06 + 50.5, y * 0.07, z * 0.06)


@njit(cache=True)
def get_ground(seed: int, wx: int, wy: int, wz: int) -> ndarray:
    """
    Returns where the ground is, from 1 voxel under the chunk to 2 above it.

    The noise is only computed for 1 voxel out of 4 on each axis, which is 64 times less.
    The values in between are the average of the 8 closest ones.
    """
    size = CHUNK_SIZE // STEP + 1
    corners = empty((size, size, size + 2))
    for x in range(size):
        for z in range(size):
            for y in range(size + 2):
                corners[x, z, y] = get_density(
                    seed, wx + x * STEP, wy + (y - 1) * STEP, wz + z * STEP
                )

    ground = empty((CHUNK_SIZE, CHUNK_SIZE, CHUNK_SIZE + 3), dtype="bool")
    for x in range(CHUNK_SIZE):
        cx, tx = x // STEP, (x % STEP) / STEP
        for z in range(CHUNK_SIZE):
            cz, tz = z // STEP, (z % STEP) / STEP
            for i in range(CHUNK_SIZE + 3):
                y = wy + i - 1
                if y <= FLOOR or y >= CEILING:
                    ground[x, z, i] = True
                    continue
                cy, ty = (i + STEP - 1) // STEP, ((i + STEP - 1) % STEP) / STEP
                low = lerp(
                    lerp(corners[cx, cz, cy], corners[cx + 1, cz, cy], tx),
                    lerp(corners[cx, cz + 1, cy], corners[cx + 1, cz + 1, cy], tx),
                    tz,
                )
                cy += 1
                high = lerp(
                    lerp(corners[cx, cz, cy], corners[cx + 1, cz, cy], tx),
                    lerp(corners[cx, cz + 1, cy], corners[cx + 1, cz + 1, cy], tx),
                    tz,
                )
                # More and more solid close to the floor and to the ceiling
                edge = max(1 - (y - FLOOR) / 26, 1 - (CEILING - y) / 22, 0.0)
                ground[x, z, i] = lerp(low, high, ty) + 1.3 * edge * edge > 0.16
    return ground


@njit(cache=True)
def generate_nether(seed: int, voxels: ndarray, wx: int, wy: int, wz: int) -> None:
    """Same as `generate_terrain`, for the chunks of the Nether."""
    ground = get_ground(seed, wx, wy, wz)  # Starts 1 voxel under the chunk
    for x in range(CHUNK_SIZE):
        for z in range(CHUNK_SIZE):
            px, pz = wx + x, wz + z
            has_soul_sand = noise2(seed, px * 0.02, pz * 0.02) > 0.3
            for y in range(CHUNK_SIZE):
                py = wy + y
                if py > CEILING + 6 or not ground[x, z, y + 1]:
                    continue
                voxel_id = Texture.NETHERRACK.value
                if not ground[x, z, y]:
                    # Groups of glowing voxels under the ceilings
                    if noise3(seed, px * 0.12, py * 0.12, pz * 0.12) > 0.42:
                        voxel_id = Texture.GLOWSTONE.value
                elif has_soul_sand and py < 50 and not ground[x, z, y + 3]:
                    voxel_id = Texture.SOUL_SAND.value
                elif random3(seed, px, py, pz, 71) < 0.004:
                    voxel_id = Texture.GOLD_ORE.value
                voxels[x + CHUNK_SIZE * z + CHUNK_AREA * y] = voxel_id
