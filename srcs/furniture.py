"""
Where the doors, the beds and the furnaces are placed. Used by the game and by the server.
Their ids are explained in objects/shapes.py.

`world` can be the one of the client or the one of the server: they both have `get_voxel`.
"""

from math import cos, sin

from objects.shapes import FRONTS
from objects.texturing import BED, DOOR, FURNACE, is_bed, is_door, is_solid


def get_facing(yaw: float) -> int:
    """Returns the index in FRONTS of the side that looks at the player."""
    look_x, look_z = cos(yaw), sin(yaw)
    return max(range(4), key=lambda i: -FRONTS[i][0] * look_x - FRONTS[i][1] * look_z)


def get_other_half(position: tuple, voxel_id: int) -> tuple[tuple, int]:
    """Returns the position and the id of the other half of a door or a bed."""
    x, y, z = position
    if is_door(voxel_id):
        is_top = (voxel_id - DOOR) % 2
        return (x, y - 1 if is_top else y + 1, z), voxel_id + (-1 if is_top else 1)
    facing, is_head = divmod(voxel_id - BED, 2)
    dx, dz = FRONTS[facing]
    side = -1 if is_head else 1
    return (x + dx * side, y, z + dz * side), voxel_id + side


def is_broken(world, position: tuple) -> bool:
    """Checks if it's a door or a bed without its other half, or a door without any ground."""
    voxel_id = world.get_voxel(*position)
    if not (is_door(voxel_id) or is_bed(voxel_id)):
        return False
    other, other_id = get_other_half(position, voxel_id)
    if world.get_voxel(*other) != other_id:
        return True
    if is_door(voxel_id):
        x, y, z = min(position, other, key=lambda half: half[1])
        return not is_solid(world.get_voxel(x, y - 1, z))
    return False


def place_furniture(world, position: tuple, voxel_id: int, yaw: float) -> list:
    """
    Returns the voxels to change to place a door, a bed or a furnace: [[x, y, z, id], ...], or
    nothing if there is not enough space.
    """
    facing = get_facing(yaw)
    if voxel_id == FURNACE:
        return [[*position, FURNACE + facing * 2]]
    # The head of a bed is further from us: on the opposite side (see FRONTS)
    first = DOOR + facing * 4 if voxel_id == DOOR else BED + (facing ^ 1) * 2
    other, other_id = get_other_half(position, first)
    halves = (position,) if voxel_id == DOOR else (position, other)
    if is_solid(world.get_voxel(*other)) or not all(
        is_solid(world.get_voxel(x, y - 1, z)) for x, y, z in halves
    ):
        return []
    return [[*position, first], [*other, other_id]]


def toggle_door(world, position: tuple) -> list:
    """Returns the voxels to change to open or close a door."""
    voxel_id = world.get_voxel(*position)
    other, other_id = get_other_half(position, voxel_id)
    return [
        [*half, id + (-2 if is_open(id) else 2)]
        for half, id in ((position, voxel_id), (other, other_id))
        if world.get_voxel(*half) == id
    ]


def is_open(voxel_id: int) -> bool:
    return (voxel_id - DOOR) % 4 >= 2
