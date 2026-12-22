from objects.texturing import FIRST_PLANT, LIGHTS, Texture, is_solid
from srcs.furniture import get_other_half, is_broken

TORCH = Texture.TORCH.value

# From a torch to the voxels that can hold it: the one under it, or a wall
HOLDERS = ((0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, -1), (0, 0, 1))
NEIGHBORS = (*HOLDERS, (0, 1, 0))

# `world` can be the one of the client or the one of the server: they both have `get_voxel`


def can_hold_torch(world, x: int, y: int, z: int) -> bool:
    """Checks if a torch can be at this position: not on a ceiling or in the air."""
    return any(is_solid(world.get_voxel(x + dx, y + dy, z + dz)) for dx, dy, dz in HOLDERS)


def get_fallen(world, x: int, y: int, z: int) -> list[tuple]:
    """
    Returns what nothing holds anymore, after removing this voxel: the torches around it,
    the plant or the door above it, and the other half of a door or a bed.
    """
    positions = [(x - dx, y - dy, z - dz) for dx, dy, dz in HOLDERS]
    fallen = [
        position
        for position in positions
        if world.get_voxel(*position) == TORCH and not can_hold_torch(world, *position)
    ]
    if FIRST_PLANT <= world.get_voxel(x, y + 1, z) < Texture.PORTAL.value:
        fallen.append((x, y + 1, z))
    # The other half of a door or a bed, or the door that was standing here
    for dx, dy, dz in NEIGHBORS:
        position = x + dx, y + dy, z + dz
        if is_broken(world, position):
            fallen.append(position)
            other, other_id = get_other_half(position, world.get_voxel(*position))
            if world.get_voxel(*other) == other_id:
                fallen.append(other)
    return fallen


def is_lit(world, x: int, y: int, z: int, level: int) -> bool:
    """
    Checks if the voxels that shine give at least this level of light at a position. It
    follows the same rules as meshes/light.py, but starts from the position: the server
    needs a single one, not a whole chunk.
    """
    reach = max(LIGHTS.values()) - level
    seen = {(x, y, z)}
    border = [(x, y, z)]
    for distance in range(reach + 1):
        next_border = []
        for position in border:
            voxel_id = world.get_voxel(*position)
            if LIGHTS.get(voxel_id, 0) - distance >= level:
                return True
            if is_solid(voxel_id):
                continue
            for dx, dy, dz in NEIGHBORS:
                neighbor = position[0] + dx, position[1] + dy, position[2] + dz
                if neighbor not in seen:
                    seen.add(neighbor)
                    next_border.append(neighbor)
        border = next_border
    return False
