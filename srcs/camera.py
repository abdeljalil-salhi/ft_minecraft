from math import atan, tan
from typing import TYPE_CHECKING
from glm import (
    vec3,
    dvec3,
    radians,
    perspective,
    mat4,
    cos,
    sin,
    normalize,
    cross,
    lookAt,
    clamp,
)

from settings import (
    GO_THROUGH,
    ASPECT_RATIO,
    FOV_DEGREES,
    NEAR,
    FAR,
    PITCH_LIMIT,
    PLAYER_WIDTH,
    PLAYER_HEIGHT,
    EYE_HEIGHT,
)
from srcs.frustum import Frustum
from srcs.physics import Body

if TYPE_CHECKING:
    from srcs.world import World

class Camera(Body):
    """
    A 3D first-person camera class for a voxel-based engine.

    The Camera handles position, orientation (yaw/pitch), movement with collision detection,
    and view/projection matrix computation for rendering.

    It maintains local axes (`forward`, `right`, `up`) and updates them based on rotation.
    The collisions are in `Body`.
    """

    def __init__(
        self, position: float, yaw: float, pitch: float, aspect_ratio: float
    ) -> None:
        """
        Initialize the camera with a position and rotation angles.

        Args:
            position (float): Initial position of the camera.
            yaw (float): Initial yaw angle in degrees.
            pitch (float): Initial pitch angle in degrees.
            aspect_ratio (float): Width of the window divided by its height.
        """
        super().__init__(position, PLAYER_WIDTH, PLAYER_HEIGHT)
        self.yaw = radians(yaw)
        self.pitch = radians(pitch)

        self.up = vec3(0.0, 1.0, 0.0)
        self.right = vec3(1.0, 0.0, 0.0)
        self.forward = vec3(0.0, 0.0, -1.0)

        self.aspect_ratio = aspect_ratio
        self.frustum = Frustum()
        self.set_fov(FOV_DEGREES)
        self.matrix_view = mat4()

        self.world: "World" = None  # Will be set by the player.on_init method

    def set_fov(self, degrees: float) -> None:
        """
        Changes the vertical field of view, for a window of the size of settings.py. If
        its shape is different, we see more on one side instead of stretching the image.
        """
        # Half of what is visible at a distance of 1
        tangent = tan(radians(degrees) / 2)
        self.tan_y = max(tangent, tangent * ASPECT_RATIO / self.aspect_ratio)
        self.tan_x = self.tan_y * self.aspect_ratio
        self.matrix_projection = self.get_projection(self.tan_y)
        self.frustum.update(self)

    def get_projection(self, tan_y: float) -> mat4:
        return perspective(2 * atan(tan_y), self.aspect_ratio, NEAR, FAR)

    def update(self) -> None:
        """
        Update camera direction vectors and view matrix.
        Should be called every frame before rendering.
        """
        self.update_vectors()
        self.update_view_matrix()

    def update_view_matrix(self) -> None:
        """
        Recalculate the view matrix using the current orientation.
        It only contains the rotation: the camera is always at (0, 0, 0) (see `eye`).
        """
        self.matrix_view = lookAt(vec3(0), self.forward, self.up)

    @property
    def eye(self) -> dvec3:
        """
        Position of the camera. Everything is drawn relatively to it: the GPU uses 32-bit
        numbers, which are not precise enough for positions far from the origin.
        """
        return self.position + dvec3(0, EYE_HEIGHT, 0)

    def update_vectors(self) -> None:
        """
        Update direction vectors (`forward`, `right`, `up`) based on yaw and pitch angles.
        """
        self.forward.x = cos(self.yaw) * cos(self.pitch)
        self.forward.y = sin(self.pitch)
        self.forward.z = sin(self.yaw) * cos(self.pitch)

        self.forward = normalize(self.forward)
        self.right = normalize(cross(self.forward, vec3(0.0, 1.0, 0.0)))
        self.up = normalize(cross(self.right, self.forward))

    def rotate_pitch(self, delta_y: float) -> None:
        """
        Rotate the camera pitch (up/down) and clamp it within allowed limits.

        Args:
            delta_y (float): Amount to change the pitch.
        """
        self.pitch -= delta_y
        self.pitch = clamp(self.pitch, -PITCH_LIMIT, PITCH_LIMIT)

    def rotate_yaw(self, delta_x: float) -> None:
        """
        Rotate the camera yaw (left/right).

        Args:
            delta_x (float): Amount to change the yaw.
        """
        self.yaw += delta_x

    def move(self, movement: dvec3) -> tuple[bool, bool, bool]:
        """Same as `Body.move`, but can go through the voxels (see GO_THROUGH)."""
        if GO_THROUGH:
            self.position += movement
            return False, False, False
        return super().move(movement)
