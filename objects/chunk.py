from typing import TYPE_CHECKING
from glm import dvec3, mat4, vec3, translate
from numpy import ndarray, zeros

from meshes.chunk_mesh import ChunkMesh
from settings import CHUNK_SIZE, CHUNK_VOLUME
from srcs.terrain_generation import generate_terrain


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
        self.mesh = ChunkMesh(self.game, self.game.shader.chunk)
        self.water_mesh = ChunkMesh(self.game, self.game.shader.water)
        self.needs_mesh = True  # False once a worker has been asked to build the mesh
        self.version = 0  # Changes at each modification, to detect outdated meshes

        self.center = (dvec3(self.position) + 0.5) * CHUNK_SIZE
        self.is_on_frustum = self.game.player.frustum.is_on_frustum

    def get_model_matrix(self) -> mat4:
        return translate(mat4(), vec3(self.position) * CHUNK_SIZE)

    def upload(self, vertices: tuple[ndarray, ndarray]) -> None:
        """Sends the result of `build_chunk_mesh` to the GPU."""
        chunk_vertices, water_vertices = vertices
        self.mesh.upload(chunk_vertices)
        self.water_mesh.upload(water_vertices)

    def release(self) -> None:
        self.mesh.release()
        self.water_mesh.release()

    def render(self, mesh: ChunkMesh) -> None:
        """Renders one of the meshes of the chunk."""
        mesh.shader["matrix_model"].write(self.matrix_model)
        mesh.render()


def build_voxels(position: tuple) -> ndarray:
    """
    Generates the voxels of the chunk at the given position.
    Called by the workers: it only uses its arguments, and never touches a Chunk.
    """
    voxels = zeros(CHUNK_VOLUME, dtype="uint8")
    cx, cy, cz = position
    generate_terrain(voxels, cx * CHUNK_SIZE, cy * CHUNK_SIZE, cz * CHUNK_SIZE)
    return voxels
