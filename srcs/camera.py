from typing import TYPE_CHECKING
from glm import (
    vec3,
    dvec3,
    ivec3,
    length,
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
from math import ceil, floor

from objects.texturing import Texture, is_solid
from settings import (
    GO_THROUGH,
    VERTICAL_FOV,
    ASPECT_RATIO,
    NEAR,
    FAR,
    PITCH_LIMIT,
    PLAYER_WIDTH,
    PLAYER_HEIGHT,
    PLAYER_DEPTH,
    EYE_HEIGHT,
    COLLISION_MARGIN,
    MAX_MOVE_STEP,
)
from srcs.frustum import Frustum

if TYPE_CHECKING:
    from srcs.world import World

# Corners of the player's bounding box, relative to its position
BOX_MIN = dvec3(-PLAYER_WIDTH / 2, 0, -PLAYER_DEPTH / 2)
BOX_MAX = dvec3(PLAYER_WIDTH / 2, PLAYER_HEIGHT, PLAYER_DEPTH / 2)


class Camera:
    """
    A 3D first-person camera class for a voxel-based engine.

    The Camera handles position, orientation (yaw/pitch), movement with collision detection,
    and view/projection matrix computation for rendering.

    It maintains local axes (`forward`, `right`, `up`) and updates them based on rotation.
    The camera also supports Axis-Aligned Bounding Box (AABB) collision.
    """

    def __init__(self, position: float, yaw: float, pitch: float) -> None:
        """
        Initialize the camera with a position and rotation angles.

        Args:
            position (float): Initial position of the camera.
            yaw (float): Initial yaw angle in degrees.
            pitch (float): Initial pitch angle in degrees.
        """
        # 64-bit numbers (dvec3), to stay precise very far from the origin
        self.position = dvec3(position)
        self.yaw = radians(yaw)
        self.pitch = radians(pitch)

        self.up = vec3(0.0, 1.0, 0.0)
        self.right = vec3(1.0, 0.0, 0.0)
        self.forward = vec3(0.0, 0.0, -1.0)

        self.matrix_projection = perspective(VERTICAL_FOV, ASPECT_RATIO, NEAR, FAR)
        self.matrix_view = mat4()

        self.frustum = Frustum(self)
        self.world: "World" = None  # Will be set by the player.on_init method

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

    def is_position_valid(self, position: dvec3) -> bool:
        """
        Check whether a player's bounding box (AABB) at the given position
        collides with any solid voxel in the world.

        Args:
            position (dvec3): Proposed new position (center of the feet).

        Returns:
            bool: True if position is valid (no collision), False otherwise.
        """
        box_min = position + BOX_MIN + COLLISION_MARGIN
        box_max = position + BOX_MAX - COLLISION_MARGIN

        i_min, i_max = floor(box_min.x), floor(box_max.x)
        j_min, j_max = floor(box_min.y), floor(box_max.y)
        k_min, k_max = floor(box_min.z), floor(box_max.z)

        # The bottom of the world is solid, to never fall in the void
        if j_min < 0:
            return False

        for i in range(i_min, i_max + 1):
            for j in range(j_min, j_max + 1):
                for k in range(k_min, k_max + 1):
                    if is_solid(self.world.get_voxel(i, j, k)):
                        return False
        return True

    def is_in_water(self, height: float) -> bool:
        """Checks if the player is in the water, at the given height above its feet."""
        x, y, z = self.position + dvec3(0, height, 0)
        return self.world.get_voxel(floor(x), floor(y), floor(z)) == Texture.WATER.value

    def is_touching_voxel(self, voxel_position: ivec3) -> bool:
        """Checks if a voxel at this position would be inside of the player."""
        box_min = self.position + BOX_MIN + COLLISION_MARGIN
        box_max = self.position + BOX_MAX - COLLISION_MARGIN
        return all(
            box_min[axis] < voxel_position[axis] + 1 and box_max[axis] > voxel_position[axis]
            for axis in range(3)
        )

    def move(self, movement: dvec3) -> tuple[bool, bool, bool]:
        """
        Moves the camera, stopping against the voxels. Each axis is moved separately,
        to slide along the walls instead of getting stuck.

        Args:
            movement (dvec3): Distance to move on each axis.

        Returns:
            tuple: For each axis (X, Y, Z), whether a voxel blocked the movement.
        """
        if GO_THROUGH:
            self.position += movement
            return False, False, False

        # Split the long moves (high speed or low FPS), to not jump over a voxel
        steps = max(ceil(length(movement) / MAX_MOVE_STEP), 1)
        blocked = [False, False, False]
        for _ in range(steps):
            for axis in range(3):
                if movement[axis] != 0 and not blocked[axis]:
                    blocked[axis] = self.move_axis(axis, movement[axis] / steps)
        return tuple(blocked)

    def move_axis(self, axis: int, distance: float) -> bool:
        """
        Moves on a single axis (0 = X, 1 = Y, 2 = Z), as far as possible.

        Returns:
            bool: True if a voxel blocked the movement.
        """
        new_position = dvec3(self.position)
        new_position[axis] += distance
        if self.is_position_valid(new_position):
            self.position = new_position
            return False

        # Blocked: stop exactly against the voxel that is in the way
        if distance > 0:
            contact = floor(new_position[axis] + BOX_MAX[axis]) - BOX_MAX[axis]
            can_reach = contact >= self.position[axis]
        else:
            contact = floor(new_position[axis] + BOX_MIN[axis]) + 1 - BOX_MIN[axis]
            can_reach = contact <= self.position[axis]
        if can_reach:
            new_position[axis] = contact
            if self.is_position_valid(new_position):
                self.position = new_position
        return True
