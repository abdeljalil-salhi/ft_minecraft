from typing import TYPE_CHECKING
from glm import dvec3, mat4, vec3, translate
from numpy import ndarray, zeros
from numba import njit

from meshes.chunk_mesh import ChunkMesh
from settings import CHUNK_SIZE, CHUNK_VOLUME
from srcs.terrain_generation import get_height, set_voxel_id


if TYPE_CHECKING:
    from srcs.world import World


class Chunk:
    def __init__(self, world: "World", position: tuple) -> None:
        self.game = world.game
        self.world = world
        self.position = position
        self.matrix_model = self.get_model_matrix()

        self.voxels: ndarray = None  # None until a worker has generated them
        self.is_empty = True
        self.mesh = ChunkMesh(self.game)
        self.needs_mesh = True  # False once a worker has been asked to build the mesh
        self.version = 0  # Changes at each modification, to detect outdated meshes

        self.center = (dvec3(self.position) + 0.5) * CHUNK_SIZE
        self.is_on_frustum = self.game.player.frustum.is_on_frustum

    def get_model_matrix(self) -> mat4:
        return translate(mat4(), vec3(self.position) * CHUNK_SIZE)

    def set_uniform(self) -> None:
        self.mesh.shader["matrix_model"].write(self.matrix_model)

    def render(self) -> None:
        if self.mesh.vao is None or not self.is_on_frustum(self):
            return
        self.set_uniform()
        self.mesh.render()


def build_voxels(position: tuple) -> ndarray:
    """
    Generates the voxels of the chunk at the given position.
    Called by the workers: it only uses its arguments, and never touches a Chunk.
    """
    voxels = zeros(CHUNK_VOLUME, dtype="uint8")
    cx, cy, cz = position
    generate_terrain(voxels, cx * CHUNK_SIZE, cy * CHUNK_SIZE, cz * CHUNK_SIZE)
    return voxels


# nogil: lets the other threads run during this function (it's called by the workers)
@njit(nogil=True)
def generate_terrain(voxels: ndarray, cx: int, cy: int, cz: int) -> None:
    for x in range(CHUNK_SIZE):
        wx = cx + x
        for z in range(CHUNK_SIZE):
            wz = cz + z
            world_height = get_height(wx, wz)
            local_height = min(world_height - cy, CHUNK_SIZE)

            for y in range(local_height):
                wy = y + cy
                set_voxel_id(voxels, x, y, z, wx, wy, wz, world_height)
