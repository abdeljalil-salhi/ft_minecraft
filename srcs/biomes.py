"""
The shape of the world, seen from above: for each (x, z), the height of the ground and
the biome. Everything only depends on the position and the seed.
"""

from enum import Enum
from math import exp, floor
from numba import njit

from settings import CHUNK_SIZE, SEA_LEVEL, WORLD_HEIGHT
from srcs.noise import fade, lerp, noise2, random3


class Biome(Enum):
    FOREST = 0
    SAKURA = 1
    SWAMP = 2
    SAVANNA = 3
    DESERT = 4
    CANYON = 5
    MOUNTAIN = 6
    NETHER = 7  # Never mixed with the others, see srcs/nether.py


# The climate where each biome is found, in the order of `Biome`: (temperature, humidity)
CLIMATES = (
    (0.02, 0.22),  # Forest
    (-0.35, 0.32),  # Sakura hills
    (0.42, 0.42),  # Swamp
    (0.42, 0.02),  # Savanna
    (0.38, -0.38),  # Desert
    (-0.02, -0.34),  # Canyon
    (-0.42, -0.12),  # Mountain
)
# Where the Nether is, on the X axis. The normal world ends halfway
NETHER_X = 200_000 * CHUNK_SIZE

CLIMATE_FREQUENCY = 0.0022  # Higher = smaller biomes, lower = larger biomes
BLENDING = 28.0  # Higher = sharper transitions between the biomes

CONTINENT_FREQUENCY = 0.0015  # Higher = smaller continents
RIVER_FREQUENCY = 0.0016  # Higher = more rivers

MAX_HEIGHT = WORLD_HEIGHT * CHUNK_SIZE - 14  # Space left for the trees


@njit(cache=True)
def smooth_step(start: float, end: float, value: float) -> float:
    """0 before `start`, 1 after `end`, and a smooth slope in between."""
    return fade(min(max((value - start) / (end - start), 0.0), 1.0))


@njit(cache=True)
def hills(seed: int, x: float, z: float, frequency: float) -> float:
    """3 layers of noise, each one being 2 times smaller and weaker than the previous."""
    return (
        noise2(seed, x * frequency, z * frequency)
        + noise2(seed, x * frequency * 2 + 31.7, z * frequency * 2) * 0.5
        + noise2(seed, x * frequency * 4 + 73.3, z * frequency * 4) * 0.25
    ) / 1.75


@njit(cache=True)
def terraces(height: float, step: float) -> float:
    """Turns a slope into big stairs: flat parts separated by cliffs."""
    level = floor(height / step)
    return (level + smooth_step(0.6, 1.0, height / step - level)) * step


@njit(cache=True)
def get_biome_height(seed: int, biome: int, x: float, z: float) -> float:
    """Height above the sea, if the whole world was made of a single biome."""
    if biome == Biome.FOREST.value:
        return 10 + 12 * hills(seed, x, z, 0.008)

    if biome == Biome.SAKURA.value:
        return 18 + 24 * hills(seed, x, z, 0.011)

    if biome == Biome.SWAMP.value:
        # Almost flat, around the level of the sea: half of it is under the water
        return 0.6 + 3.5 * hills(seed, x, z, 0.03)

    if biome == Biome.SAVANNA.value:
        # Flat, with some high plateaus
        plateau = smooth_step(0.25, 0.4, noise2(seed, x * 0.006 + 512.5, z * 0.006))
        return 8 + 3 * hills(seed, x, z, 0.012) + 20 * plateau

    if biome == Biome.DESERT.value:
        # Dunes: long waves with a sharp top, all in the same direction
        dunes = 1 - abs(noise2(seed, x * 0.022 + z * 0.012, z * 0.008 - x * 0.004))
        return 5 + 6 * hills(seed, x, z, 0.005) + 9 * dunes * dunes

    if biome == Biome.CANYON.value:
        # A high plateau, cut where the noise is close to 0: it makes long curved lines
        distance = abs(noise2(seed, x * 0.0065 + 211.3, z * 0.0065))
        wall = smooth_step(0.06, 0.32, distance + 0.04 * noise2(seed, x * 0.05, z * 0.05))
        return 5 + terraces(46 * wall, 9.0) + 2 * hills(seed, x, z, 0.02)

    # Mountain: 1 - |noise| makes sharp ridges, and the power makes the valleys larger
    ridges = 1 - abs(hills(seed, x, z, 0.0055)) * 1.7
    return 14 + 66 * max(ridges, 0.0) ** 2 + 9 * hills(seed, x, z, 0.03)


@njit(cache=True)
def get_column(seed: int, x: int, z: int) -> tuple:
    """
    Computes the ground at the given position.

    The height is the average of all the biomes, weighted by how close the climate is
    to theirs: that's what makes the transitions smooth.

    Returns:
        tuple: (height, biome): the number of solid voxels, and the closest biome.
    """
    if x >= NETHER_X // 2:
        return SEA_LEVEL, Biome.NETHER.value  # The real ground is made of caves

    # Climate. The big numbers move each noise somewhere else, else they would be similar
    temperature = noise2(seed, x * CLIMATE_FREQUENCY + 1000.5, z * CLIMATE_FREQUENCY + 0.5)
    humidity = noise2(seed, x * CLIMATE_FREQUENCY + 0.5, z * CLIMATE_FREQUENCY + 2000.5)

    # Mix the voxels of the 2 biomes a bit at the border, instead of a clean line
    mix_temperature = (random3(seed, x, 0, z, 11) - 0.5) * 0.05
    mix_humidity = (random3(seed, x, 0, z, 12) - 0.5) * 0.05

    biome, closest_mixed, closest = 0, 1000.0, 1000.0
    for climate in CLIMATES:
        dt, dh = temperature - climate[0], humidity - climate[1]
        closest = min(closest, dt * dt + dh * dh)

    height, total = 0.0, 0.0
    for i in range(len(CLIMATES)):
        dt, dh = temperature - CLIMATES[i][0], humidity - CLIMATES[i][1]

        # 1 for the closest biome, and close to 0 for the ones that are much further
        weight = exp(-BLENDING * (dt * dt + dh * dh - closest))
        if weight > 0.002:
            height += get_biome_height(seed, i, x, z) * weight
            total += weight

        distance = (dt + mix_temperature) ** 2 + (dh + mix_humidity) ** 2
        if distance < closest_mixed:
            closest_mixed = distance
            biome = i
    height /= total

    # Continents: very wide noise, with a smooth slope between the sea and the land
    land = smooth_step(
        -0.35, -0.05, noise2(seed, x * CONTINENT_FREQUENCY, z * CONTINENT_FREQUENCY)
    )
    seabed = -20 + 10 * hills(seed, x, z, 0.01)
    # Islands: small bumps of the seabed that come out of the water
    island = smooth_step(0.35, 0.75, noise2(seed, x * 0.009 + 333.3, z * 0.009))
    height = lerp(seabed + 34 * island, height, land)

    # Lakes: holes where the noise is high
    lake = smooth_step(0.55, 0.72, noise2(seed, x * 0.0065 + 777.7, z * 0.0065))
    if height > -6:
        height = lerp(height, -6.0, lake)

    # Rivers: like the canyons, they follow the lines where the noise is close to 0.
    # Moving the position with another noise makes them meander
    bend_x = x + 45 * noise2(seed, x * 0.007, z * 0.007 + 55.5)
    bend_z = z + 45 * noise2(seed, x * 0.007 + 99.9, z * 0.007)
    river = abs(noise2(seed, bend_x * RIVER_FREQUENCY + 444.4, bend_z * RIVER_FREQUENCY))
    if height > -5:
        # The valley is wider when the ground is high, to not have vertical walls
        valley = 0.03 + 0.0022 * max(height, 0.0)
        height = lerp(-5.0, height, smooth_step(0.008, valley, river))

    height = min(max(height + SEA_LEVEL, 4.0), float(MAX_HEIGHT))
    return int(height), biome


def find_spawn(seed: int) -> tuple[int, int]:
    """Returns the closest position (x, z) to the center of the world that is not water."""
    for distance in range(0, 4000, 24):
        for x in range(-distance, distance + 1, 24):
            for z in range(-distance, distance + 1, 24):
                # Only the border of the square: the inside is already checked
                if max(abs(x), abs(z)) != distance:
                    continue
                if get_column(seed, x, z)[0] > SEA_LEVEL + 1:
                    return x, z
    return 0, 0
