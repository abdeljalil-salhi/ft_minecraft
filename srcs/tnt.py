from typing import TYPE_CHECKING

from glm import dvec3

from settings import GRAVITY, MAX_FALL_SPEED
from srcs.physics import Body

if TYPE_CHECKING:
    from srcs.game_server import GameServer

TNT_FUSE = 3.0  # Seconds between the click and the explosion
TNT_SIZE = 0.98  # A bit less than a voxel, to fall in a hole of 1 voxel


class Tnt(Body):
    """
    Some TNT that was lit, controlled by the server. It's not a voxel anymore: it can
    fall, until it explodes.
    """

    def __init__(self, server: "GameServer", position: dvec3, fuse: float) -> None:
        super().__init__(position, TNT_SIZE, TNT_SIZE)
        self.world = server.world
        self.fuse = fuse
        self.fall_speed = 0.0

    def update(self, delta_time: float) -> None:
        self.fuse -= delta_time
        self.fall_speed = min(self.fall_speed + GRAVITY * delta_time, MAX_FALL_SPEED)
        if self.move(dvec3(0, -self.fall_speed * delta_time, 0))[1]:
            self.fall_speed = 0.0
