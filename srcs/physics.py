from math import ceil, floor
from typing import Protocol

from glm import dvec3, ivec3, length

from objects.shapes import BOXES, is_inside_shape
from objects.texturing import FIRST_NON_SOLID, is_solid, is_water
from settings import COLLISION_MARGIN, MAX_MOVE_STEP


class VoxelSource(Protocol):
    """Anything that knows the voxels: the World of the client, or the one of the server."""

    def get_voxel(self, x: int, y: int, z: int) -> int: ...


def get_ground(world: VoxelSource, position: dvec3, width: float) -> int:
    """
    Returns the voxel under the feet, or 0 in the air. On an edge, the center of the body
    can be over the void: then it's the voxel that holds one of its corners.
    """
    y = floor(position.y - 0.1)
    side = width / 2
    for dx, dz in ((0, 0), (-side, -side), (-side, side), (side, -side), (side, side)):
        voxel_id = world.get_voxel(floor(position.x + dx), y, floor(position.z + dz))
        if is_solid(voxel_id):
            return voxel_id
    return 0


def overlaps(box: tuple, corner: tuple, box_min: dvec3, box_max: dvec3) -> bool:
    """Checks if a body touches a voxel that is not a full cube (see objects/shapes.py)."""
    return all(
        corner[axis] + box[axis] / 16 < box_max[axis]
        and corner[axis] + box[axis + 3] / 16 > box_min[axis]
        for axis in range(3)
    )


def is_solid_at(world: VoxelSource, position: dvec3) -> bool:
    """Checks if a point is inside of something solid."""
    x, y, z = (floor(axis) for axis in position)
    voxel_id = world.get_voxel(x, y, z)
    return is_solid(voxel_id) and is_inside_shape(
        voxel_id, position.x - x, position.y - y, position.z - z
    )


class Body:
    """
    A box that moves in the world and collides with the voxels: a player or a monster.
    Its position is the center of its feet.
    """

    def __init__(self, position: dvec3, width: float, height: float) -> None:
        # 64-bit numbers (dvec3), to stay precise very far from the origin
        self.position = dvec3(position)
        # Corners of the box, relative to its position
        self.box_min = dvec3(-width / 2, 0, -width / 2)
        self.box_max = dvec3(width / 2, height, width / 2)
        self.world: VoxelSource = None

    def is_position_valid(self, position: dvec3) -> bool:
        """
        Check whether the bounding box (AABB) at the given position
        collides with any solid voxel in the world.

        Args:
            position (dvec3): Proposed new position (center of the feet).

        Returns:
            bool: True if position is valid (no collision), False otherwise.
        """
        box_min = position + self.box_min + COLLISION_MARGIN
        box_max = position + self.box_max - COLLISION_MARGIN

        i_min, i_max = floor(box_min.x), floor(box_max.x)
        j_min, j_max = floor(box_min.y), floor(box_max.y)
        k_min, k_max = floor(box_min.z), floor(box_max.z)

        # The bottom of the world is solid, to never fall in the void
        if j_min < 0:
            return False

        for i in range(i_min, i_max + 1):
            for j in range(j_min, j_max + 1):
                for k in range(k_min, k_max + 1):
                    voxel_id = self.world.get_voxel(i, j, k)
                    if not is_solid(voxel_id):
                        continue
                    box = BOXES.get(voxel_id)
                    if box is None or overlaps(box, (i, j, k), box_min, box_max):
                        return False
        return True

    def is_in_water(self, height: float) -> bool:
        """Checks if the body is in the water, at the given height above the feet."""
        x, y, z = self.position + dvec3(0, height, 0)
        voxel_id = self.world.get_voxel(floor(x), floor(y), floor(z))
        # The flowing water doesn't fill its voxel: 1/8 less at each step
        height = 1 - (voxel_id - FIRST_NON_SOLID) / 8
        return is_water(voxel_id) and y - floor(y) < height

    def is_touching_voxel(self, voxel_position: ivec3) -> bool:
        """Checks if a voxel at this position would be inside of the body."""
        box_min = self.position + self.box_min + COLLISION_MARGIN
        box_max = self.position + self.box_max - COLLISION_MARGIN
        return all(
            box_min[axis] < voxel_position[axis] + 1 and box_max[axis] > voxel_position[axis]
            for axis in range(3)
        )

    def move(self, movement: dvec3) -> tuple[bool, bool, bool]:
        """
        Moves the body, stopping against the voxels. Each axis is moved separately,
        to slide along the walls instead of getting stuck.

        Args:
            movement (dvec3): Distance to move on each axis.

        Returns:
            tuple: For each axis (X, Y, Z), whether a voxel blocked the movement.
        """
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
            contact = floor(new_position[axis] + self.box_max[axis]) - self.box_max[axis]
            can_reach = contact >= self.position[axis]
        else:
            contact = floor(new_position[axis] + self.box_min[axis]) + 1 - self.box_min[axis]
            can_reach = contact <= self.position[axis]
        if can_reach:
            new_position[axis] = contact
            if self.is_position_valid(new_position):
                self.position = new_position
                return True
        # Something smaller than a voxel is before: get closer and closer to it
        step = distance
        for _ in range(7):
            step /= 2
            new_position = dvec3(self.position)
            new_position[axis] += step
            if self.is_position_valid(new_position):
                self.position = new_position
        return True
