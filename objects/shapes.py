"""
The voxels that are smaller than a full cube: doors, beds and furnaces. Their ids say everything
about them, so nothing else has to be saved or sent:

    door     DOOR + facing * 4 + is_open * 2 + is_top
    bed      BED + facing * 2 + is_head
    furnace  FURNACE + facing * 2 + is_lit

`facing` is an index in FRONTS. For a door it's the side of the voxel where it is when it's
closed, for a bed it's the direction of its head, and for a furnace the one of its front.
"""

from numpy import array, zeros

from objects.texturing import BED, DOOR, FURNACE

# Direction of the front (x, z), in the same order as the faces of a voxel
FRONTS = ((1, 0), (-1, 0), (0, -1), (0, 1))

DOOR_WIDTH = 3  # In pixels: a voxel has 16 of them
BED_HEIGHT = 9


def get_right(facing: int) -> tuple[int, int]:
    """Returns the direction (x, z) of the right side, for someone in front of it."""
    x, z = FRONTS[facing]
    return z, -x


def get_side_box(direction: tuple) -> tuple:
    """Returns the box of a door that is against this side of its voxel."""
    low, high = [0, 0, 0], [16, 16, 16]
    axis = 0 if direction[0] else 2
    if sum(direction) > 0:
        low[axis] = 16 - DOOR_WIDTH
    else:
        high[axis] = DOOR_WIDTH
    return *low, *high


def create_boxes() -> dict[int, tuple]:
    boxes = {}
    for facing, front in enumerate(FRONTS):
        for top in range(2):
            boxes[DOOR + facing * 4 + top] = get_side_box(front)
            # The hinge is on the right
            boxes[DOOR + facing * 4 + 2 + top] = get_side_box(get_right(facing))
            boxes[BED + facing * 2 + top] = (0, 0, 0, 16, BED_HEIGHT, 16)
            boxes[FURNACE + facing * 2 + top] = (0, 0, 0, 16, 16, 16)
    return boxes


# {voxel id: (x, y, z of the first corner, then of the opposite one)}, in pixels
BOXES = create_boxes()
# The same thing for numba, that can't read a dictionary
BOX_ARRAY = zeros((256, 6), dtype="int64")
for box_id, box in BOXES.items():
    BOX_ARRAY[box_id] = box
RIGHTS = array([4, 5, 3, 2])  # The face on the right of each facing. See `get_right`


def is_inside_shape(voxel_id: int, x: float, y: float, z: float) -> bool:
    """Checks if a point is in the solid part of a voxel. It's relative to its corner."""
    box = BOXES.get(voxel_id)
    if box is None:
        return True
    return all(box[i] <= axis * 16 <= box[i + 3] for i, axis in enumerate((x, y, z)))


def is_ray_blocked(voxel_id: int, origin: tuple, direction: tuple) -> bool:
    """Checks if a line touches the box. `origin` is relative to the corner of the voxel."""
    box = BOXES.get(voxel_id)
    if box is None:
        return True
    enter, leave = 0.0, 1e9
    for axis in range(3):
        speed = direction[axis] if abs(direction[axis]) > 1e-9 else 1e-9
        near = (box[axis] / 16 - origin[axis]) / speed
        far = (box[axis + 3] / 16 - origin[axis]) / speed
        enter, leave = max(enter, min(near, far)), min(leave, max(near, far))
    return enter < leave
