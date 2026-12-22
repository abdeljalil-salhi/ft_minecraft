from math import atan2, ceil, cos, floor, hypot, sin
from typing import TYPE_CHECKING

from glm import dvec3, length

from objects.texturing import is_solid
from settings import GRAVITY

if TYPE_CHECKING:
    from srcs.game_server import GameServer

ARROW_SPEED = 44.0  # When the string is completely pulled
ARROW_MIN_SPEED = 12.0
ARROW_DAMAGE = 10  # At the maximum speed
ARROW_LIFE = 12.0  # In seconds
ARROW_GRAVITY = GRAVITY * 0.5


class Arrow:
    """An arrow, controlled by the server: it flies until it touches something."""

    def __init__(
        self,
        server: "GameServer",
        id: int,
        position: dvec3,
        yaw: float,
        pitch: float,
        power: float,
    ) -> None:
        self.server = server
        self.id = id
        self.position = dvec3(position)
        direction = dvec3(cos(yaw) * cos(pitch), sin(pitch), sin(yaw) * cos(pitch))
        speed = ARROW_MIN_SPEED + (ARROW_SPEED - ARROW_MIN_SPEED) * power
        self.velocity = direction * speed
        self.damage = max(round(ARROW_DAMAGE * speed / ARROW_SPEED), 1)
        self.yaw, self.pitch = yaw, pitch
        self.life = ARROW_LIFE
        self.is_stuck = False

    def update(self, delta_time: float) -> None:
        self.life -= delta_time
        if self.is_stuck:
            # Falls again if the voxel is dug
            if self.is_in_voxel():
                return
            self.is_stuck = False
            self.velocity = dvec3(0)

        self.velocity.y -= ARROW_GRAVITY * delta_time
        movement = self.velocity * delta_time
        # By small steps, else it could go through a voxel or a monster
        steps = ceil(length(movement) / 0.3) or 1
        for _ in range(steps):
            self.position += movement / steps
            if self.is_in_voxel():
                self.is_stuck = True
                self.server.send_event("arrow", self.id, self.position)
                x, y, z = (floor(axis) for axis in self.position)
                if self.server.light_tnt(x, y, z):
                    self.life = 0
                break
            if self.hit_monster():
                self.life = 0
                return
        if length(self.velocity) > 0.1:
            self.yaw = atan2(self.velocity.z, self.velocity.x)
            self.pitch = atan2(self.velocity.y, hypot(self.velocity.x, self.velocity.z))

    def is_in_voxel(self) -> bool:
        x, y, z = (floor(axis) for axis in self.position)
        return y < 0 or is_solid(self.server.world.get_voxel(x, y, z))

    def hit_monster(self) -> bool:
        for monster in self.server.monsters.values():
            offset = self.position - monster.position
            if hypot(offset.x, offset.z) < 0.5 and -0.1 < offset.y < 1.9:
                self.server.hurt_monster(monster, self.damage, self.velocity)
                return True
        return False
