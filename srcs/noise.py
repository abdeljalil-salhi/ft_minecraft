from math import floor
from numba import njit

# Everything random in the world comes from `hash3`: the same position and seed
# always give the same number, so a chunk can be regenerated identically at any
# time, in any order, and on any machine.

MASK_32 = 0xFFFFFFFF  # Keeps only the lowest 32 bits of a number

# Perlin noise rarely gets close to -1 or 1, so it's stretched a bit to get more
# variety in the terrain (higher peaks, deeper seas, larger biomes)
NOISE2_SCALE = 1.2


@njit(cache=True)
def hash3(seed: int, x: int, y: int, z: int) -> int:
    """
    Scrambles a 3D integer position into a number between 0 and 2^32 - 1.

    Multiplying by big primes spreads the position over all the bits, then
    shifting and XORing (^) mixes the high bits back into the low ones.
    """
    h = (x * 374761393 + y * 668265263 + z * 1274126177 + seed * 1431655781) & MASK_32
    h = ((h ^ (h >> 13)) * 1274126177) & MASK_32
    h = ((h ^ (h >> 16)) * 668265263) & MASK_32
    return h ^ (h >> 15)


@njit(cache=True)
def random3(seed: int, x: int, y: int, z: int, salt: int = 0) -> float:
    """
    Random number in [0, 1) that depends only on the position.

    Use a different `salt` for each decision taken at the same position (tree or
    not, leaf type...), otherwise they would all get the same number.
    """
    return hash3(seed, x + salt * 7919, y, z) / 4294967296.0


@njit(cache=True)
def fade(t: float) -> float:
    """Smooth curve from 0 to 1 (6t^5 - 15t^4 + 10t^3), hides the noise grid."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


@njit(cache=True)
def lerp(a: float, b: float, t: float) -> float:
    """Linear interpolation: a when t = 0, b when t = 1."""
    return a + t * (b - a)


@njit(cache=True)
def gradient2(seed: int, ix: int, iz: int, dx: float, dz: float) -> float:
    """Dot product between a corner's random direction (1 of 8) and the offset to it."""
    h = hash3(seed, ix, 0, iz) & 7
    if h < 4:
        # Diagonals
        return (dx if h & 1 else -dx) + (dz if h & 2 else -dz)
    # Axes, scaled by sqrt(2) to be as long as the diagonals
    d = dx if h & 1 else dz
    return 1.41421356 * (d if h & 2 else -d)


@njit(cache=True)
def gradient3(seed: int, ix: int, iy: int, iz: int, dx: float, dy: float, dz: float) -> float:
    """Same as `gradient2`, with the 12 directions pointing to the edges of a cube."""
    h = hash3(seed, ix, iy, iz) % 12
    if h < 4:
        a, b = dx, dy
    elif h < 8:
        a, b = dx, dz
    else:
        a, b = dy, dz
    return (a if h & 1 else -a) + (b if h & 2 else -b)


@njit(cache=True)
def noise2(seed: int, x: float, y: float) -> float:
    """
    Generate 2D gradient (Perlin) noise, between -1.2 and 1.2 (mostly -0.9 to 0.9).

    Each corner of the grid cell around the point has a random direction. The
    result is a smooth blend of how much the point lies in each direction.

    Used to create the terrain heightmap.
    """
    ix, iy = int(floor(x)), int(floor(y))
    dx, dy = x - ix, y - iy
    u, v = fade(dx), fade(dy)

    value = lerp(
        lerp(gradient2(seed, ix, iy, dx, dy), gradient2(seed, ix + 1, iy, dx - 1, dy), u),
        lerp(
            gradient2(seed, ix, iy + 1, dx, dy - 1),
            gradient2(seed, ix + 1, iy + 1, dx - 1, dy - 1),
            u,
        ),
        v,
    )
    return value * NOISE2_SCALE


@njit(cache=True)
def noise3(seed: int, x: float, y: float, z: float) -> float:
    """
    Generate 3D gradient (Perlin) noise, between -1 and 1.

    Used to create the cave system.
    """
    ix, iy, iz = int(floor(x)), int(floor(y)), int(floor(z))
    dx, dy, dz = x - ix, y - iy, z - iz
    u, v, w = fade(dx), fade(dy), fade(dz)

    # Blend the 8 corners of the cell: along x, then y, then z
    near = lerp(
        lerp(
            gradient3(seed, ix, iy, iz, dx, dy, dz),
            gradient3(seed, ix + 1, iy, iz, dx - 1, dy, dz),
            u,
        ),
        lerp(
            gradient3(seed, ix, iy + 1, iz, dx, dy - 1, dz),
            gradient3(seed, ix + 1, iy + 1, iz, dx - 1, dy - 1, dz),
            u,
        ),
        v,
    )
    far = lerp(
        lerp(
            gradient3(seed, ix, iy, iz + 1, dx, dy, dz - 1),
            gradient3(seed, ix + 1, iy, iz + 1, dx - 1, dy, dz - 1),
            u,
        ),
        lerp(
            gradient3(seed, ix, iy + 1, iz + 1, dx, dy - 1, dz - 1),
            gradient3(seed, ix + 1, iy + 1, iz + 1, dx - 1, dy - 1, dz - 1),
            u,
        ),
        v,
    )
    return lerp(near, far, w)
