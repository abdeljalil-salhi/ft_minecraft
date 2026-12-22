"""
The light of the voxels. There are 2 separate ones, both from 0 to 15:
    - the sky: 15 when there is nothing above, less and less when going under something
    - the voxels that shine: torches, glowstone...
They are separate because the first one depends on the hour, and the second one doesn't.

The light goes from a voxel to its 6 neighbors, and loses 1 each time. So a voxel further
than 15 never matters: the light of a chunk is computed again from the voxels around it, each
time its mesh is built, and nothing else has to be remembered.
"""

from numba import njit
from numpy import array, empty, ndarray, ones, zeros

from objects.texturing import FIRST_NON_SOLID, LEAVES, LIGHTS, WOOL
from settings import CHUNK_SIZE

MAX_LIGHT = 15
LIGHT_MARGIN = 15  # Voxels needed around the chunk
LIGHT_SIZE = CHUNK_SIZE + 2 * LIGHT_MARGIN

# What the light does in each voxel. The light of the sky goes straight down through the
# air and the water, but not through the leaves: there, it becomes weaker as in a cave
CROSSES, SLOWS, STOPS = 0, 1, 2
OPACITY = zeros(256, dtype="uint8")
OPACITY[1:FIRST_NON_SOLID] = STOPS
OPACITY[WOOL] = STOPS
for leaves in LEAVES:
    OPACITY[leaves] = SLOWS

EMISSION = zeros(256, dtype="uint8")
for shining, level in LIGHTS.items():
    EMISSION[shining] = level

DIRECTIONS = array([(0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, -1), (0, 0, 1)])


@njit(cache=True)
def spread(
    light: ndarray, voxels: ndarray, queue: ndarray, start: int, end: int, level: int
) -> int:
    """
    Gives light to the neighbors of the voxels of the queue that have this level, and adds
    them at the end of the queue. All the voxels of a level are handled before the next one, so
    the first light that reaches a voxel is always the strongest: it's never changed again.

    Returns:
        int: The new end of the queue.
    """
    height = light.shape[0]
    for i in range(start, end):
        y, z, x = queue[i]
        for direction in range(6):
            dx, dy, dz = DIRECTIONS[direction]
            ny, nz, nx = y + dy, z + dz, x + dx
            if not (
                0 <= ny < height and 0 <= nz < LIGHT_SIZE and 0 <= nx < LIGHT_SIZE
            ):
                continue
            if light[ny, nz, nx] >= level - 1 or OPACITY[voxels[ny, nz, nx]] == STOPS:
                continue
            light[ny, nz, nx] = level - 1
            queue[end] = ny, nz, nx
            end += 1
    return end


@njit(cache=True)
def add_sky_light(light: ndarray, voxels: ndarray, queue: ndarray) -> None:
    height = light.shape[0]

    # Straight down: the light of the sky loses nothing until the first voxel
    is_open = ones((LIGHT_SIZE, LIGHT_SIZE), dtype="bool")
    for y in range(voxels.shape[0] - 1, -1, -1):
        for z in range(LIGHT_SIZE):
            for x in range(LIGHT_SIZE):
                if not is_open[z, x]:
                    continue
                if OPACITY[voxels[y, z, x]] != CROSSES:
                    is_open[z, x] = False
                elif y < height:
                    light[y, z, x] = MAX_LIGHT

    # It then goes under what is above the ground. Only start from the voxels next to a dark
    # one: it's much faster than from the whole sky
    end = 0
    for y in range(height):
        for z in range(LIGHT_SIZE):
            for x in range(LIGHT_SIZE):
                if light[y, z, x] != MAX_LIGHT:
                    continue
                if (
                    (x > 0 and light[y, z, x - 1] == 0)
                    or (x < LIGHT_SIZE - 1 and light[y, z, x + 1] == 0)
                    or (z > 0 and light[y, z - 1, x] == 0)
                    or (z < LIGHT_SIZE - 1 and light[y, z + 1, x] == 0)
                    or (y > 0 and light[y - 1, z, x] == 0)
                ):
                    queue[end] = y, z, x
                    end += 1
    start = 0
    for level in range(MAX_LIGHT, 1, -1):
        new_end = spread(light, voxels, queue, start, end, level)
        start, end = end, new_end


@njit(cache=True)
def add_voxel_light(light: ndarray, voxels: ndarray, queue: ndarray) -> None:
    height = light.shape[0]
    sources = 0
    for y in range(height):
        for z in range(LIGHT_SIZE):
            for x in range(LIGHT_SIZE):
                if EMISSION[voxels[y, z, x]]:
                    sources += 1
    if sources == 0:
        return

    # Where they are, separately from the queue
    positions = empty((sources, 3), dtype="int16")
    i = 0
    for y in range(height):
        for z in range(LIGHT_SIZE):
            for x in range(LIGHT_SIZE):
                if EMISSION[voxels[y, z, x]]:
                    positions[i] = y, z, x
                    i += 1

    start = end = 0
    for level in range(MAX_LIGHT, 0, -1):
        # The sources of this level join the voxels that received it from the others
        for i in range(sources):
            y, z, x = positions[i]
            if EMISSION[voxels[y, z, x]] == level and light[y, z, x] < level:
                light[y, z, x] = level
                queue[end] = y, z, x
                end += 1
        if level > 1:
            new_end = spread(light, voxels, queue, start, end, level)
            start, end = end, new_end


def changes_light(old_id: int, new_id: int) -> bool:
    """Checks if the light around a voxel is different after changing it."""
    return OPACITY[old_id] != OPACITY[new_id] or EMISSION[old_id] != EMISSION[new_id]


@njit(cache=True)
def compute_light(voxels: ndarray) -> tuple:
    """
    Args:
        voxels (ndarray): 3D array [y, z, x] of the chunk, with LIGHT_MARGIN voxels around it,
                          and everything that is above it (see `World.get_surroundings`).

    Returns:
        tuple: The light of the sky and the one of the voxels. Not needed above the margin.
    """
    height = min(LIGHT_SIZE, voxels.shape[0])
    shape = (height, LIGHT_SIZE, LIGHT_SIZE)
    sky, shining = zeros(shape, dtype="uint8"), zeros(shape, dtype="uint8")
    queue = empty((height * LIGHT_SIZE * LIGHT_SIZE, 3), dtype="int16")
    add_sky_light(sky, voxels, queue)
    add_voxel_light(shining, voxels, queue)
    return sky, shining
