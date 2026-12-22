from enum import Enum
from math import atan2, cos, hypot, sin
from random import random, uniform
from typing import TYPE_CHECKING

from glm import dvec3, length

from settings import GRAVITY, JUMP_SPEED, MAX_FALL_SPEED
from srcs.physics import Body

if TYPE_CHECKING:
    from srcs.game_server import GameServer, ServerPlayer


class Kind(Enum):
    """What an entity looks like. The players are never controlled by the server."""

    PLAYER = 0
    ZOMBIE = 1
    CREEPER = 2
    ARROW = 3
    VILLAGER = 4  # Peaceful


SPEEDS = {Kind.ZOMBIE: 2.8, Kind.CREEPER: 3.0, Kind.VILLAGER: 2.6}
SIGHT = 18.0  # The monsters chase the players closer than that
ATTACK_REACH = 1.6
ZOMBIE_DAMAGE = 3
ZOMBIE_COOLDOWN = 1.0  # In seconds
CREEPER_FUSE = 1.5  # Seconds next to a player before the explosion


class Monster(Body):
    """
    A monster, controlled by the server. It walks randomly, and chases the closest player
    when it sees one.
    """

    def __init__(
        self, server: "GameServer", id: int, kind: Kind, position: dvec3
    ) -> None:
        super().__init__(position, 0.6, 1.8)
        self.server = server
        self.world = server.world
        self.id = id
        self.kind = kind
        self.health = 20
        self.yaw = uniform(-3.14, 3.14)
        self.speed = 0.0
        self.fall_speed = 0.0
        self.push = dvec3(0)  # Given by the hits, disappears quickly
        self.is_on_ground = False
        self.cooldown = 0.0
        self.fuse = 0.0
        self.is_burning = False  # The zombies can't stay in the sun
        self.next_burn = uniform(0, 1)  # Seconds before the next check
        self.next_decision = 0.0  # Seconds before choosing another direction

    @property
    def is_hostile(self) -> bool:
        return self.kind in (Kind.ZOMBIE, Kind.CREEPER)

    def update(self, delta_time: float) -> None:
        self.cooldown -= delta_time
        target = self.find_target()
        if target:
            self.chase(target, delta_time)
        else:
            self.fuse = 0.0
            self.wander(delta_time)
        self.apply_physics(delta_time)
        if self.kind == Kind.ZOMBIE:
            self.update_burning(delta_time)

    def update_burning(self, delta_time: float) -> None:
        self.next_burn -= delta_time
        if self.next_burn > 0:
            return
        self.next_burn = 1.0
        # The water protects them, and so do the trees and the roofs
        self.is_burning = not self.is_in_water(0.9) and self.server.is_in_sun(
            self.position + dvec3(0, 1, 0)
        )
        if self.is_burning:
            self.server.burn(self)

    def find_target(self) -> "ServerPlayer | None":
        if not self.is_hostile:
            return None
        players = self.server.players.values()
        closest = min(
            players, key=lambda p: length(p.position - self.position), default=None
        )
        if closest and length(closest.position - self.position) < SIGHT:
            return closest
        return None

    def wander(self, delta_time: float) -> None:
        self.next_decision -= delta_time
        if self.next_decision <= 0:
            self.next_decision = uniform(2, 6)
            self.yaw = uniform(-3.14, 3.14)
            # Half of the time, just stay there
            self.speed = 0.0 if random() < 0.5 else SPEEDS[self.kind] * 0.4

    def chase(self, target: "ServerPlayer", delta_time: float) -> None:
        direction = target.position - self.position
        self.yaw = atan2(direction.z, direction.x)
        is_close = (
            hypot(direction.x, direction.z) < ATTACK_REACH and abs(direction.y) < 2.0
        )
        self.speed = 0.0 if is_close else SPEEDS[self.kind]

        if self.kind == Kind.CREEPER:
            self.fuse = self.fuse + delta_time if is_close else 0.0
            if self.fuse >= CREEPER_FUSE:
                self.server.explode_creeper(self)
        elif is_close and self.cooldown <= 0:
            self.cooldown = ZOMBIE_COOLDOWN
            self.server.send_event("swing", self.id, self.position)
            self.server.hurt_player(target, ZOMBIE_DAMAGE)

    def apply_physics(self, delta_time: float) -> None:
        # Never stay inside of a voxel (placed by a player): go up to get out
        if not self.is_position_valid(self.position):
            self.position.y += 5 * delta_time
            self.fall_speed = 0.0
            return

        movement = dvec3(cos(self.yaw), 0, sin(self.yaw)) * self.speed + self.push
        movement *= delta_time
        self.push *= max(1 - 6 * delta_time, 0)

        if self.is_in_water(0.9):
            self.fall_speed = -2.0  # Swims to the surface
        else:
            self.fall_speed = min(self.fall_speed + GRAVITY * delta_time, MAX_FALL_SPEED)
        movement.y = -self.fall_speed * delta_time

        is_blocked = self.move(movement)
        self.is_on_ground = is_blocked[1] and movement.y < 0
        if is_blocked[1]:
            self.fall_speed = 0.0
        # Jump over what is in the way
        if self.speed > 0 and (is_blocked[0] or is_blocked[2]) and self.is_on_ground:
            self.fall_speed = -JUMP_SPEED
