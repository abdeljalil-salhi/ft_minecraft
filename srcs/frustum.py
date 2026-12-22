from typing import TYPE_CHECKING
from glm import dot, vec3
from math import hypot

from objects.chunk import Chunk
from settings import CHUNK_SPHERE_RADIUS, FAR, NEAR


if TYPE_CHECKING:
    from srcs.camera import Camera


class Frustum:
    def update(self, camera: "Camera") -> None:
        """Must be called when the field of view changes."""
        self.camera = camera

        # Precompute factors used for horizontal and vertical plane checks
        # These are used to scale the bounding sphere check relative to the frustum angle
        # (the factors are 1 / cos(angle), computed from the tangents)
        self.tan_x, self.tan_y = camera.tan_x, camera.tan_y
        self.factor_x = hypot(1, self.tan_x)
        self.factor_y = hypot(1, self.tan_y)

    def is_on_frustum(self, chunk: "Chunk") -> bool:
        # Vector from camera to chunk center
        sphere_vector = vec3(chunk.center - self.camera.eye)

        # Check if the chunk's bounding sphere is between the NEAR and FAR clipping planes
        sz = dot(sphere_vector, self.camera.forward)
        if not (NEAR - CHUNK_SPHERE_RADIUS <= sz <= FAR + CHUNK_SPHERE_RADIUS):
            return False  # Too close or too far

        # Check against TOP and BOTTOM planes
        sy = dot(sphere_vector, self.camera.up)
        distance = self.factor_y * CHUNK_SPHERE_RADIUS + sz * self.tan_y
        if not (-distance <= sy <= distance):
            return False  # Outside vertical field of view

        # Check against LEFT and RIGHT planes
        sx = dot(sphere_vector, self.camera.right)
        distance = self.factor_x * CHUNK_SPHERE_RADIUS + sz * self.tan_x
        if not (-distance <= sx <= distance):
            return False  # Outside horizontal field of view

        return True  # The chunk is inside the frustum
