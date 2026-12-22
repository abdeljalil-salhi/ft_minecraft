from typing import TYPE_CHECKING

from glm import dvec3, floor, fract, ivec3, sign

from objects.chunk import Chunk
from objects.items import FOODS, Item
from objects.shapes import is_ray_blocked
from objects.texturing import (
    BED,
    DOOR,
    FIRST_PLANT,
    FURNACE,
    SOILS,
    Texture,
    is_bed,
    is_chest,
    is_door,
    is_furnace,
    is_solid,
    is_water,
)
from objects.tools import get_dig_time
from settings import (
    CHUNK_AREA,
    CHUNK_SIZE,
    EYE_HEIGHT,
    MAX_RAY_DISTANCE,
)
from srcs.chests import place_chest
from srcs.furniture import place_furniture
from srcs.torches import can_hold_torch


if TYPE_CHECKING:
    from srcs.world import World

HIT_PERIOD = 0.26  # Seconds between 2 movements of the arm when digging
DIG_PAUSE = 0.12  # Between 2 voxels, to not dig several ones by mistake


class VoxelHandler:
    def __init__(self, world: "World") -> None:
        self.game = world.game
        self.world = world
        self.chunks = world.chunks
        self.inventory = self.game.inventory

        # Ray casting related attributes
        self.chunk: Chunk = None
        self.voxel_id = None
        self.voxel_index = None
        self.voxel_local_position = None
        self.voxel_world_position = None
        self.voxel_normal = None
        self.voxel_distance = 0.0  # From the eyes to the voxel

        # 0: Remove voxel, 1: Add voxel
        self.interaction_mode = 0
        self.new_voxel_id = self.inventory.get_selected_voxel()

        # The left button is pressed: see `update_digging`
        self.is_digging = False
        self.dig_position: tuple = None
        self.dig_progress = 0.0  # From 0 to 1
        self.dig_pause = 0.0  # Seconds before the next voxel
        self.next_hit = 0.0  # Seconds before moving the arm again

    def update(self) -> None:
        self.ray_cast()
        self.new_voxel_id = self.inventory.get_selected_voxel()
        self.update_digging(min(self.game.delta_time * 0.001, 0.1))

    # ---------------------------------------------------------------- Digging

    def start_digging(self) -> None:
        self.is_digging = True
        self.dig_pause = 0.0
        self.next_hit = HIT_PERIOD  # The arm already moves with the click

    def stop_digging(self) -> None:
        self.is_digging = False
        self.dig_progress = 0.0

    def update_digging(self, delta_time: float) -> None:
        """While the left button is pressed, digs the voxel in front of the player."""
        if self.game.has_cursor or self.interaction_mode:
            self.stop_digging()
        if not self.is_digging:
            return
        position = tuple(self.voxel_world_position) if self.voxel_id else None
        if position != self.dig_position:  # Another voxel: start again
            self.dig_position, self.dig_progress = position, 0.0
        self.dig_pause -= delta_time
        if position is None or self.dig_pause > 0:
            return

        time = get_dig_time(int(self.voxel_id), self.inventory.get_selected_item())
        self.dig_progress += delta_time / time if time else 1.0
        if self.dig_progress >= 1:
            self.dig_progress = 0.0
            self.dig_pause = DIG_PAUSE
            self.remove_voxel()
            return
        self.next_hit -= delta_time
        if self.next_hit <= 0:
            self.next_hit = HIT_PERIOD
            self.game.player.swing()
            self.game.mixer.play_step(int(self.voxel_id))

    def ray_cast(self, stops_on_source: bool = False) -> bool:
        """Finds the first voxel in front of the player."""
        eye_position = self.game.player.position + dvec3(0, EYE_HEIGHT, 0)
        x1, y1, z1 = eye_position
        x2, y2, z2 = eye_position + dvec3(self.game.player.forward) * MAX_RAY_DISTANCE

        # floor() and not a plain int conversion, which would round -0.5 up to 0
        current_voxel_position = ivec3(floor(eye_position))
        self.voxel_id = 0
        self.voxel_normal = ivec3(0)
        step_direction = -1
        distance = 0.0  # Where the ray enters the current voxel, from 0 to 1

        dx = sign(x2 - x1)
        delta_x = min(dx / (x2 - x1), 10000000.0) if dx != 0 else 10000000.0
        max_x = delta_x * (1.0 - fract(x1)) if dx > 0 else delta_x * fract(x1)
        dy = sign(y2 - y1)
        delta_y = min(dy / (y2 - y1), 10000000.0) if dy != 0 else 10000000.0
        max_y = delta_y * (1.0 - fract(y1)) if dy > 0 else delta_y * fract(y1)
        dz = sign(z2 - z1)
        delta_z = min(dz / (z2 - z1), 10000000.0) if dz != 0 else 10000000.0
        max_z = delta_z * (1.0 - fract(z1)) if dz > 0 else delta_z * fract(z1)

        while not (max_x > 1.0 and max_y > 1.0 and max_z > 1.0):
            result = self.get_voxel_id(voxel_world_position=current_voxel_position)

            # Look through the water, but plants can be picked
            is_source = result[0] == Texture.WATER.value
            if result[0] and (
                not is_water(result[0]) or (is_source and stops_on_source)
            ) and self.is_visible(int(result[0]), current_voxel_position, eye_position):
                (
                    self.voxel_id,
                    self.voxel_index,
                    self.voxel_local_position,
                    self.chunk,
                ) = result
                self.voxel_world_position = current_voxel_position
                self.voxel_distance = distance * MAX_RAY_DISTANCE

                if step_direction == 0:
                    self.voxel_normal.x = -dx
                elif step_direction == 1:
                    self.voxel_normal.y = -dy
                else:
                    self.voxel_normal.z = -dz

                return True

            distance = min(max_x, max_y, max_z)
            if max_x < max_y:
                if max_x < max_z:
                    current_voxel_position.x += dx
                    max_x += delta_x
                    step_direction = 0
                else:
                    current_voxel_position.z += dz
                    max_z += delta_z
                    step_direction = 2

            else:
                if max_y < max_z:
                    current_voxel_position.y += dy
                    max_y += delta_y
                    step_direction = 1
                else:
                    current_voxel_position.z += dz
                    max_z += delta_z
                    step_direction = 2

        return False

    def is_visible(self, voxel_id: int, position: ivec3, eye: dvec3) -> bool:
        """Checks if the ray touches a voxel that is smaller than a cube, like a door."""
        return is_ray_blocked(voxel_id, eye - dvec3(position), self.game.player.forward)

    def add_voxel(self) -> None:
        if self.voxel_id:
            position = self.voxel_world_position + self.voxel_normal
            voxel_id, _, _, chunk = self.get_voxel_id(position)

            # No chunk means that the position is outside of the world
            if chunk is None or is_solid(voxel_id) or self.new_voxel_id == 0:
                return

            # The plants need some soil
            ground = self.world.get_voxel(position.x, position.y - 1, position.z)
            is_plant = FIRST_PLANT <= self.new_voxel_id < Texture.PORTAL.value
            if is_plant and ground not in SOILS:
                return

            if self.new_voxel_id == Texture.TORCH.value and not can_hold_torch(
                self.world, *position
            ):
                return

            # The player can't be walled in by its own voxel
            if is_solid(self.new_voxel_id) and self.game.player.is_touching_voxel(position):
                return

            if self.new_voxel_id in (DOOR, BED, FURNACE):
                voxels = place_furniture(
                    self.world, tuple(position), self.new_voxel_id, self.game.player.yaw
                )
                if not voxels or any(
                    self.game.player.is_touching_voxel(ivec3(*voxel[:3])) for voxel in voxels
                ):
                    return
                self.world.set_own_voxels(voxels)
            elif is_chest(self.new_voxel_id):
                self.world.set_own_voxels(
                    place_chest(self.world, tuple(position), self.game.player.yaw)
                )
            else:
                self.world.set_voxel(tuple(position), self.new_voxel_id)
            self.game.mixer.play("put", volume=0.5)
            self.inventory.use_selected_item()
            self.new_voxel_id = self.inventory.get_selected_voxel()

    def remove_voxel(self) -> None:
        """The server drops what the voxel gives, and we pick it up by walking there."""
        if self.voxel_id:
            self.game.mixer.play("harvest", volume=0.5)
            self.world.remove_voxel(tuple(self.voxel_world_position))
            self.voxel_id = 0  # Not twice with 2 clicks in the same frame

    def get_voxel_id(self, voxel_world_position: ivec3) -> tuple:
        """
        Finds the voxel at the given world position.

        Returns:
            tuple: (voxel_id, voxel_index, voxel_local_position, chunk),
                   or (0, None, None, None) if the position is outside of the world,
                   or in a chunk that is not loaded yet.
        """
        # // rounds down (-1 // 48 = -1), while / on an ivec3 rounds towards zero
        # (-1 / 48 = 0) and would point to the wrong chunk
        chunk_position = voxel_world_position // CHUNK_SIZE
        chunk = self.chunks.get(tuple(chunk_position))
        if chunk is not None and chunk.voxels is not None:
            lx, ly, lz = voxel_local_position = (
                voxel_world_position - chunk_position * CHUNK_SIZE
            )
            voxel_index = lx + CHUNK_SIZE * lz + CHUNK_AREA * ly
            voxel_id = chunk.voxels[voxel_index]
            return voxel_id, voxel_index, voxel_local_position, chunk
        return 0, None, None, None

    def get_action(self) -> str:
        """Returns what the left click does with the selected item."""
        match self.inventory.get_selected_item():
            case Item.BOW.value:
                return "Aim"
            case food if food in FOODS:
                return "Eat"
            case Item.WATER_BUCKET.value:
                return "Pour"
        return "Place" if self.interaction_mode else "Dig"

    def use_item(self) -> bool:
        """
        Uses the selected item, if it's not a voxel.

        Returns:
            bool: False if there is nothing to use: the left click then digs as usual.
        """
        item = self.inventory.get_selected_item()
        network = self.game.network

        if item in FOODS:
            if self.game.player.food < 20:
                self.inventory.use_selected_item()
                network.send({"type": "eat", "item": item})
            return True

        if item == Item.WATER_BUCKET.value and self.voxel_id:
            position = tuple(self.voxel_world_position + self.voxel_normal)
            if self.world.is_inside(position) and not is_solid(
                self.world.get_voxel(*position)
            ):
                self.world.set_voxel(position, Texture.WATER.value)
                self.inventory.replace_selected_item(Item.BUCKET.value)
                self.game.mixer.play("splash", volume=0.4)
            return True

        if item == Item.BUCKET.value:
            # Only a source can be taken, the flowing water comes from it
            self.ray_cast(stops_on_source=True)
            if self.voxel_id == Texture.WATER.value:
                self.world.set_voxel(tuple(self.voxel_world_position), 0)
                self.inventory.replace_selected_item(Item.WATER_BUCKET.value)
                self.game.mixer.play("splash", volume=0.4)
                self.voxel_id = 0
                return True
            self.ray_cast()
            return False

        if item == Item.SEEDS.value and self.voxel_id in SOILS:
            x, y, z = self.voxel_world_position
            above = self.world.get_voxel(x, y + 1, z)
            if above == 0 or above == Texture.TALL_GRASS.value:
                self.world.set_voxel((x, y, z), Texture.FARMLAND.value)
                self.world.set_voxel((x, y + 1, z), Texture.WHEAT_0.value)
                self.inventory.use_selected_item()
                self.game.mixer.play("put", volume=0.5)
                return True
        return False

    def set_voxel(self) -> None:
        """What the left click does."""
        if self.use_item():
            return
        if self.interaction_mode:
            self.add_voxel()
        else:
            self.start_digging()

    def light_tnt(self) -> bool:
        """Lights the TNT in front of the player. False if there is none."""
        if self.voxel_id != Texture.TNT.value:
            return False
        # The server replaces the voxel, and tells everyone
        position = [int(axis) for axis in self.voxel_world_position]
        self.game.network.send({"type": "light", "position": position})
        return True

    def use_voxel(self) -> bool:
        """Opens the chest or the door in front of the player... False if there is none."""
        voxel_id = self.voxel_id or 0
        has_window = is_chest(voxel_id) or is_furnace(voxel_id)
        if not (has_window or is_door(voxel_id) or is_bed(voxel_id)):
            return False
        position = [int(axis) for axis in self.voxel_world_position]
        self.game.network.send({"type": "use", "position": position})
        if has_window:
            self.game.inventory_screen.wait_chest()
        return True

    def switch_interaction_mode(self) -> None:
        self.interaction_mode = not self.interaction_mode
