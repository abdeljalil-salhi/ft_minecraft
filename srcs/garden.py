from random import random, uniform
from typing import TYPE_CHECKING

from objects.texturing import FIRST_PLANT, Texture, is_solid

if TYPE_CHECKING:
    from srcs.game_server import ServerWorld

WHEAT = Texture.WHEAT_0.value
RIPE_WHEAT = Texture.WHEAT_3.value
SAPLING = Texture.SAPLING.value

# Chance to grow, each second
WHEAT_CHANCE = 1 / 15  # 3 times until it's ripe
SAPLING_CHANCE = 1 / 40


class Garden:
    """Makes the plants of the players grow, on the server."""

    def __init__(self, world: "ServerWorld") -> None:
        self.world = world
        self.plants: dict[tuple, int] = {}  # {position: voxel id}

    def set_voxel(self, x: int, y: int, z: int, voxel_id: int) -> None:
        """Must be called when a voxel changes."""
        if voxel_id == SAPLING or WHEAT <= voxel_id < RIPE_WHEAT:
            self.plants[x, y, z] = voxel_id
        else:
            self.plants.pop((x, y, z), None)

    def update(self, is_near_player) -> list:
        """
        Must be called every second.

        Returns:
            list: The voxels to change: [[x, y, z, voxel id], ...]
        """
        changes = []
        for (x, y, z), voxel_id in self.plants.items():
            chance = SAPLING_CHANCE if voxel_id == SAPLING else WHEAT_CHANCE
            if random() > chance or not is_near_player(x, y, z):
                continue
            if voxel_id == SAPLING:
                changes += self.get_tree(x, y, z)
            else:
                changes.append([x, y, z, voxel_id + 1])
        return changes

    def get_tree(self, x: int, y: int, z: int) -> list:
        """Returns the voxels of a new tree, or nothing if there is not enough space."""
        height = int(uniform(4, 8))
        for i in range(1, height + 2):
            if is_solid(self.world.get_voxel(x, y + i, z)):
                return []

        radius = uniform(1.8, 3.0)
        reach = int(radius)
        tree = []
        for dx in range(-reach, reach + 1):
            for dy in range(-1, 3):
                for dz in range(-reach, reach + 1):
                    # A ball a bit flattened, with some missing leaves on the outside
                    distance = (dx * dx + dz * dz + 2 * (dy - 0.5) ** 2) ** 0.5
                    if distance > radius or (distance > radius - 0.7 and random() < 0.25):
                        continue
                    position = (x + dx, y + height - 1 + dy, z + dz)
                    voxel_id = self.world.get_voxel(*position)
                    if voxel_id == 0 or voxel_id >= FIRST_PLANT:
                        tree.append([*position, Texture.NORMAL_LEAVES.value])
        tree += [[x, y + i, z, Texture.WOOD.value] for i in range(height)]
        return tree
