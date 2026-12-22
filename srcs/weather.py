"""
The rain and the snow. The server only decides if the weather is bad: it's the same for the whole
world. What falls from the sky then depends on the biome, and is drawn by objects/rain.py.
"""

from random import uniform
from typing import TYPE_CHECKING

from numba import njit
from numpy import empty, ndarray

from srcs.biomes import Biome, get_column

if TYPE_CHECKING:
    from srcs.save import Save

NOTHING, RAIN, SNOW = range(3)

# Minimum and maximum seconds of each weather
GOOD_TIMES = (360.0, 900.0)
BAD_TIMES = (120.0, 270.0)


@njit(cache=True)
def get_precipitation(seed: int, x: int, z: int) -> int:
    """Returns what falls there when the weather is bad."""
    biome = get_column(seed, x, z)[1]
    if biome == Biome.MOUNTAIN.value:
        return SNOW
    if biome in (
        Biome.DESERT.value,
        Biome.CANYON.value,
        Biome.SAVANNA.value,
        Biome.NETHER.value,
    ):
        return NOTHING
    return RAIN


@njit(cache=True)
def get_precipitations(seed: int, x: int, z: int, size: int) -> ndarray:
    """The same for a square, as a 2D array [z, x]. Its first corner is given."""
    result = empty((size, size), dtype="uint8")
    for dz in range(size):
        for dx in range(size):
            result[dz, dx] = get_precipitation(seed, x + dx, z + dz)
    return result


class Weather:
    """The weather of a world, on the server."""

    def __init__(self, save: "Save") -> None:
        self.is_bad = save.load_number("bad_weather", 0) == 1
        self.remaining = save.load_number("weather_time", uniform(*GOOD_TIMES))

    def update(self, delta_time: float) -> None:
        self.remaining -= delta_time
        if self.remaining <= 0:
            self.set(not self.is_bad)

    def set(self, is_bad: bool) -> None:
        self.is_bad = is_bad
        self.remaining = uniform(*(BAD_TIMES if is_bad else GOOD_TIMES))

    def save(self, save: "Save") -> None:
        save.save_number("bad_weather", int(self.is_bad))
        save.save_number("weather_time", self.remaining)
