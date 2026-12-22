from typing import TYPE_CHECKING
from glm import vec3
from math import floor
from numba import njit
from numpy import empty, ndarray, zeros

from meshes.base_mesh import BaseMesh
from objects.texturing import (
    CLOUD_AREA,
    CLOUD_HEIGHT,
    CLOUD_MARGIN,
    CLOUD_SCALE,
    CLOUD_THICKNESS,
)
from srcs.noise import noise2

if TYPE_CHECKING:
    from srcs.engine import Engine


class CloudMesh(BaseMesh):
    """
    A class responsible for generating and rendering a mesh of clouds in the sky.

    The clouds are endless: only a square of CLOUD_AREA cells around the player exists,
    and it's rebuilt when the player gets too far from its center. The noise depends on
    the position of the cells, so the clouds stay the same when it happens.
    """

    def __init__(self, game: "Engine") -> None:
        super().__init__()
        self.game = game
        self.context = self.game.context
        self.shader = self.game.shader.clouds
        self.vbo_format = "4u2"
        self.attrs = ("in_position",)
        self.origin: tuple = None  # Cell of the first corner of the square

    def follow(self, position: vec3, drift: float) -> None:
        """Rebuilds the clouds around the player if they moved too far away."""
        x = floor((position.x - drift) / CLOUD_SCALE) - CLOUD_AREA // 2
        z = floor(position.z / CLOUD_SCALE) - CLOUD_AREA // 2

        if (
            self.origin is None
            or abs(x - self.origin[0]) > CLOUD_MARGIN
            or abs(z - self.origin[1]) > CLOUD_MARGIN
        ):
            self.origin = (x, z)
            self.shader["origin"] = self.origin
            self.vao = self.get_vao()

    def get_vertex_data(self) -> ndarray:
        """
        Fills a data array with cloud presence (0 or 1), then builds mesh data.

        Returns:
            ndarray: A 1D array of vertex data representing the cloud mesh.
        """
        # Create an array to store whether a cloud exists at each block
        cloud_data = zeros(CLOUD_AREA**2, dtype="uint8")

        # Fill this array using noise to simulate cloud coverage
        self.generate_clouds(self.game.network.seed, cloud_data, *self.origin)

        # Convert cloud data into vertex data (mesh)
        return self.build_mesh(cloud_data)

    @staticmethod
    @njit(cache=True)
    def generate_clouds(
        seed: int, cloud_data: ndarray, origin_x: int, origin_z: int
    ) -> None:
        """
        @staticmethod @njit(cache=True)

        Populate `cloud_data` array with 1s where clouds should be generated,
        using 2D noise to determine cloud coverage.

        Args:
            seed (int): Seed of the world.
            cloud_data (ndarray): An array to fill with cloud presence (1 for cloud, 0 for no cloud).
            origin_x, origin_z (int): Cell of the first corner of the square.
        """
        for x in range(CLOUD_AREA):
            for z in range(CLOUD_AREA):
                # Skip this spot if noise is below a certain threshold (less likely to have clouds)
                if noise2(seed, 0.13 * (origin_x + x), 0.13 * (origin_z + z)) < 0.2:
                    continue
                cloud_data[x + CLOUD_AREA * z] = 1  # Mark this block for cloud

    @staticmethod
    @njit(cache=True)
    def build_mesh(cloud_data: ndarray) -> ndarray:
        """
        @staticmethod @njit

        Converts `cloud_data` into boxes. Only the outside of the clouds is added: a side
        between 2 cells of the same cloud would be visible by transparency.

        Args:
            cloud_data (ndarray): An array indicating where clouds are present (1 for cloud, 0 for no cloud).

        Returns:
            ndarray: Vertices of the clouds: x, y, z, and the kind of face (0 = top, 1 = bottom, 2 = side).
        """
        size = CLOUD_AREA
        low, high = CLOUD_HEIGHT, CLOUD_HEIGHT + CLOUD_THICKNESS

        # Preallocate space for the mesh (max size): 6 faces of 6 vertices per cell
        mesh = empty((size * size * 36, 4), dtype="uint16")
        index = 0  # Current write position in the mesh array

        for z in range(size):
            for x in range(size):
                if not cloud_data[x + size * z]:
                    continue
                x1, z1 = x + 1, z + 1

                # Corners of each face, turned to the outside of the cloud
                top = ((x, high, z), (x, high, z1), (x1, high, z1), (x1, high, z))
                index = add_face(mesh, index, top, 0)
                bottom = ((x, low, z), (x1, low, z), (x1, low, z1), (x, low, z1))
                index = add_face(mesh, index, bottom, 1)

                if x1 == size or not cloud_data[x1 + size * z]:
                    side = ((x1, low, z), (x1, high, z), (x1, high, z1), (x1, low, z1))
                    index = add_face(mesh, index, side, 2)
                if x == 0 or not cloud_data[x - 1 + size * z]:
                    side = ((x, low, z1), (x, high, z1), (x, high, z), (x, low, z))
                    index = add_face(mesh, index, side, 2)
                if z1 == size or not cloud_data[x + size * z1]:
                    side = ((x1, low, z1), (x1, high, z1), (x, high, z1), (x, low, z1))
                    index = add_face(mesh, index, side, 2)
                if z == 0 or not cloud_data[x + size * (z - 1)]:
                    side = ((x, low, z), (x, high, z), (x1, high, z), (x1, low, z))
                    index = add_face(mesh, index, side, 2)

        # Return only the filled part of the mesh array
        return mesh[:index].copy()


@njit(cache=True)
def add_face(mesh: ndarray, index: int, corners: tuple, face: int) -> int:
    """Adds the 2 triangles of a face, and returns the new index."""
    for corner in (0, 1, 2, 0, 2, 3):
        x, y, z = corners[corner]
        mesh[index, 0], mesh[index, 1], mesh[index, 2] = x, y, z
        mesh[index, 3] = face
        index += 1
    return index
