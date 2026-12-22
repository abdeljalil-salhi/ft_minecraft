from math import cos, floor, sin
from random import uniform
from typing import TYPE_CHECKING

from glm import dvec3, length

from objects.inventory import Slot, add_to_slots
from objects.items import Item, get_max_stack
from settings import EYE_HEIGHT, GRAVITY, MAX_FALL_SPEED
from srcs.physics import Body
from srcs.protocol import MAX_SLOTS, encode

if TYPE_CHECKING:
    from srcs.game_server import GameServer, ServerPlayer

DROP_SIZE = 0.25
DROP_LIFE = 300.0  # Seconds before it disappears
MAX_DROPS = 300  # The oldest ones disappear first
PICKUP_DISTANCE = 1.5
PICKUP_DELAY = 0.4  # Seconds before it can be picked up, to see it fall
THROW_DELAY = 1.5  # When a player throws it, to not take it back immediately
THROW_SPEED = 6.0
MERGE_DISTANCE = 1.2  # Closer than that, 2 stacks of the same item become one
ACTIVE_DISTANCE = 64.0  # Further from the players, they don't move
REST_PERIOD = 0.5  # Seconds between 2 checks of the ground, when it doesn't move


class Drop(Body):
    """A stack of items on the ground."""

    def __init__(
        self, server: "GameServer", id: int, stack: Slot, position: dvec3, velocity: dvec3
    ) -> None:
        super().__init__(position, DROP_SIZE, DROP_SIZE)
        self.world = server.world
        self.id = id
        self.stack = stack
        self.velocity = velocity
        self.delay = PICKUP_DELAY
        self.life = DROP_LIFE
        self.rest = 0.0

    def update(self, delta_time: float) -> None:
        if self.rest > 0:
            self.rest -= delta_time
            return
        if not self.is_position_valid(self.position):
            self.position.y += 5 * delta_time  # A voxel was placed there: get out
            return

        if self.is_in_water(0.2):
            self.velocity.y = 1.2  # Goes back to the surface
        else:
            fall_speed = self.velocity.y - GRAVITY * delta_time
            self.velocity.y = max(fall_speed, -MAX_FALL_SPEED)
        is_blocked = self.move(self.velocity * delta_time)
        slowdown = 10.0 if is_blocked[1] else 1.0
        self.velocity.x *= max(1 - slowdown * delta_time, 0)
        self.velocity.z *= max(1 - slowdown * delta_time, 0)
        if is_blocked[1]:
            if self.velocity.y < 0 and abs(self.velocity.x) + abs(self.velocity.z) < 0.05:
                self.rest = REST_PERIOD
            self.velocity.y = 0.0


class Drops:
    """All the items on the ground. The server decides who picks them up."""

    def __init__(self, server: "GameServer") -> None:
        self.server = server
        self.drops: dict[int, Drop] = {}
        for id, count, *position, life in server.world.save.load_drops():
            drop = self.add(id, count, dvec3(*position), dvec3(0))
            drop.life = life

    def add(self, id: int, count: int, position: dvec3, velocity: dvec3 = None) -> Drop:
        """Puts a stack in the world. Without any velocity, it jumps in a random direction."""
        if velocity is None:
            velocity = dvec3(uniform(-1.3, 1.3), uniform(2, 3.5), uniform(-1.3, 1.3))
        if len(self.drops) >= MAX_DROPS:
            del self.drops[next(iter(self.drops))]
        drop = Drop(self.server, self.server.next_id, Slot(id, count), position, velocity)
        self.drops[drop.id] = drop
        self.server.next_id += 1
        return drop

    def add_in_voxel(self, stacks: list[tuple[int, int]], position: tuple) -> None:
        """Drops [(id, count), ...] in the middle of a voxel that was just removed."""
        for id, count in stacks:
            offset = dvec3(uniform(0.3, 0.7), 0.3, uniform(0.3, 0.7))
            self.add(id, count, dvec3(*position) + offset)

    def throw(self, player: "ServerPlayer", id: int, count: int) -> None:
        """A player throws a stack in front of it."""
        direction = dvec3(cos(player.yaw), 0.35, sin(player.yaw))
        eye = player.position + dvec3(0, EYE_HEIGHT - 0.3, 0)
        drop = self.add(id, count, eye, direction * THROW_SPEED)
        drop.delay = THROW_DELAY

    def update(self, delta_time: float) -> None:
        players = [player for player in self.server.players.values() if player.has_moved]
        for drop in list(self.drops.values()):
            distances = [length(p.position - drop.position) for p in players]
            if min(distances, default=ACTIVE_DISTANCE) >= ACTIVE_DISTANCE:
                continue
            drop.life -= delta_time
            drop.delay -= delta_time
            if drop.life <= 0 or drop.position.y < 0:
                self.drops.pop(drop.id, None)
                continue
            drop.update(delta_time)
            if drop.delay > 0:
                continue
            for player, distance in zip(players, distances):
                # From the feet or from the middle of the body
                middle = length(player.position + dvec3(0, 0.9, 0) - drop.position)
                if min(distance, middle) < PICKUP_DISTANCE:
                    drop.stack.count = self.give(player, drop.stack)
                    if drop.stack.count == 0:
                        del self.drops[drop.id]
                        break
        self.merge()
        self.pick_arrows(players)

    def give(self, player: "ServerPlayer", stack: Slot) -> int:
        """Puts a stack in the inventory of a player. Returns what doesn't fit."""
        if player.slots is None:
            return stack.count  # We don't know yet if there is some space
        slots = [Slot(*slot) if slot else None for slot in player.slots]
        slots += [None] * (MAX_SLOTS - len(slots))
        rest = add_to_slots(slots, stack.voxel_id, stack.count)
        if rest < stack.count:
            # The game changes its own inventory, and will send it. Until then, use this one
            player.slots = [[s.voxel_id, s.count] if s else None for s in slots]
            given = [[stack.voxel_id, stack.count - rest]]
            self.server.send(player, encode({"type": "items", "stacks": given}))
        return rest

    def merge(self) -> None:
        """Groups the same items that are next to each other: there is less to send."""
        cells: dict[tuple, Drop] = {}
        for drop in list(self.drops.values()):
            if drop.rest <= 0 or get_max_stack(drop.stack.voxel_id) == 1:
                continue
            cell = (drop.stack.voxel_id, *(floor(axis) for axis in drop.position))
            other = cells.setdefault(cell, drop)
            if (
                other is not drop
                and other.stack.count + drop.stack.count <= get_max_stack(cell[0])
                and length(other.position - drop.position) < MERGE_DISTANCE
            ):
                other.stack.count += drop.stack.count
                other.life = max(other.life, drop.life)
                del self.drops[drop.id]

    def pick_arrows(self, players: list) -> None:
        """The arrows that are in the ground can be used again."""
        for arrow in list(self.server.arrows.values()):
            if not arrow.is_stuck:
                continue
            for player in players:
                middle = player.position + dvec3(0, 0.9, 0)
                if length(middle - arrow.position) < PICKUP_DISTANCE:
                    if self.give(player, Slot(Item.ARROW.value, 1)) == 0:
                        del self.server.arrows[arrow.id]
                        break

    def save(self) -> None:
        self.server.world.save.save_drops(
            [
                [drop.stack.voxel_id, drop.stack.count]
                + [round(axis, 2) for axis in drop.position]
                + [round(drop.life)]
                for drop in self.drops.values()
            ]
        )

    def get_state(self) -> list:
        """[id, item, count, x, y, z]"""
        return [
            [drop.id, drop.stack.voxel_id, drop.stack.count]
            + [round(axis, 2) for axis in drop.position]
            for drop in self.drops.values()
        ]
