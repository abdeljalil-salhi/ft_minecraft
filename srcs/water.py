from typing import TYPE_CHECKING

from objects.texturing import Texture, is_solid, is_water

if TYPE_CHECKING:
    from srcs.game_server import ServerWorld

SOURCE = Texture.WATER.value
MAX_UPDATES = 400  # Voxels updated at once. The rest waits for the next time
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def get_level(voxel_id: int) -> int:
    """Quantity of water: 8 for a source, 7 to 1 when it flows, 0 without water."""
    return 8 - (voxel_id - SOURCE) if is_water(voxel_id) else 0


class WaterFlow:
    """
    Makes the water flow, on the server.

    A voxel of water only depends on its neighbors:
        - under some water, it's full: the water falls
        - next to some water, it has 1 level less. So the water goes 7 voxels far at most
        - else it dries, 1 level at a time

    Most of the world never moves. So only the voxels next to a change are checked, and
    if they change too, their own neighbors are checked the next time.
    """

    def __init__(self, world: "ServerWorld") -> None:
        self.world = world
        self.waiting: set[tuple] = set()

    def wake(self, x: int, y: int, z: int) -> None:
        """Must be called when a voxel changes."""
        self.waiting.update(
            ((x, y, z), (x, y + 1, z), (x, y - 1, z)),
            ((x + dx, y, z + dz) for dx, dz in SIDES),
        )

    def update(self) -> list:
        """Returns the voxels to change: [[x, y, z, voxel id], ...]"""
        changes = []
        for _ in range(min(len(self.waiting), MAX_UPDATES)):
            x, y, z = self.waiting.pop()
            voxel_id = self.world.get_voxel(x, y, z)
            if is_solid(voxel_id) or voxel_id == SOURCE or y < 0:
                continue
            level = self.get_wanted_level(x, y, z)
            if level == 0 and not is_water(voxel_id):
                continue  # Air, or a plant: it stays
            new_id = SOURCE + 8 - level if level else 0
            if new_id != voxel_id:
                changes.append([x, y, z, new_id])
        return changes

    def get_wanted_level(self, x: int, y: int, z: int) -> int:
        get_voxel = self.world.get_voxel
        if is_water(get_voxel(x, y + 1, z)):
            return 7

        level, sources = 0, 0
        for dx, dz in SIDES:
            neighbor = get_voxel(x + dx, y, z + dz)
            if neighbor == SOURCE:
                sources += 1
            elif is_water(neighbor):
                # When it can fall, the water doesn't go to the sides
                below = get_voxel(x + dx, y - 1, z + dz)
                if not is_solid(below) and below != SOURCE:
                    continue
            level = max(level, get_level(neighbor) - 1)

        # Between 2 sources, the water becomes a source too: that's how a hole in
        # the middle of a lake is filled again
        if sources >= 2:
            below = get_voxel(x, y - 1, z)
            if is_solid(below) or below == SOURCE:
                return 8
        return level
