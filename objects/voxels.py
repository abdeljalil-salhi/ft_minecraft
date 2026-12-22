from numpy import ndarray, zeros

from settings import CHUNK_SIZE, CHUNK_VOLUME
from srcs.terrain_generation import generate_terrain


def build_voxels(position: tuple, seed: int) -> ndarray:
    """
    Generates the voxels of the chunk at the given position.
    Called by the workers: it only uses its arguments, and never touches a Chunk.
    """
    voxels = zeros(CHUNK_VOLUME, dtype="uint8")
    cx, cy, cz = position
    generate_terrain(
        seed, voxels, cx * CHUNK_SIZE, cy * CHUNK_SIZE, cz * CHUNK_SIZE
    )
    return voxels
