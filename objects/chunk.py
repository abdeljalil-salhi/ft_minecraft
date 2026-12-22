from typing import TYPE_CHECKING
from glm import dvec3, vec3, translate
from numpy import ndarray

from meshes.chunk_mesh import ChunkMesh
from settings import CHUNK_SIZE


if TYPE_CHECKING:
    from srcs.world import World


class Chunk:
    def __init__(self, world: "World", position: tuple) -> None:
        self.game = world.game
        self.world = world
        self.position = position

        self.voxels: ndarray = None  # None until a worker has generated them
        self.light: ndarray = None  # Of each voxel, known when the mesh is built
        self.is_empty = True
        self.cubes = 0  # Number of voxels that are not air
        self.mesh = ChunkMesh(self.game, self.game.shader.chunk)
        self.water_mesh = ChunkMesh(self.game, self.game.shader.water)
        self.needs_mesh = True  # False once a worker has been asked to build the mesh
        self.version = 0  # Changes at each modification, to detect outdated meshes

        self.origin = dvec3(self.position) * CHUNK_SIZE  # World position of its corner
        self.center = self.origin + CHUNK_SIZE / 2
        self.is_on_frustum = self.game.player.frustum.is_on_frustum

    def upload(self, result: tuple[ndarray, ndarray, ndarray, ndarray]) -> None:
        """Sends the result of `build_chunk_mesh` to the GPU."""
        chunk_vertices, water_vertices, face_starts, self.light = result
        self.mesh.upload(chunk_vertices, face_starts)
        self.water_mesh.upload(water_vertices)

    def release(self) -> None:
        self.mesh.release()
        self.water_mesh.release()

    def render(self) -> int:
        """Renders the solid voxels. Returns the number of triangles."""
        eye = self.set_position(self.mesh)
        # A top face is only visible from above, a right face from the right... If the
        # player is under the whole chunk, none of its top faces can be visible
        visible = (
            *(eye.y > 0, eye.y < CHUNK_SIZE),
            *(eye.x > 0, eye.x < CHUNK_SIZE),
            *(eye.z < CHUNK_SIZE, eye.z > 0),
            True,  # The plants are visible from everywhere
        )
        return self.mesh.render_faces(visible)

    def render_water(self) -> int:
        """Renders the water. Returns the number of triangles."""
        self.set_position(self.water_mesh)
        self.water_mesh.render()
        return self.water_mesh.triangles

    def set_position(self, mesh: ChunkMesh) -> dvec3:
        """Places the mesh in the world. Returns the position of the eyes in the chunk."""
        # Relative to the camera (see `Camera.eye`)
        eye = self.game.player.eye - self.origin
        mesh.shader["matrix_model"].write(translate(vec3(-eye)))
        return eye
