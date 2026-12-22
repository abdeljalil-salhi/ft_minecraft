from typing import TYPE_CHECKING

from glm import dvec3, length

from objects.shapes import BED_HEIGHT
from objects.texturing import is_bed
from srcs.daytime import MORNING, is_night
from srcs.nether import is_nether
from srcs.protocol import encode

if TYPE_CHECKING:
    from srcs.game_server import GameServer, ServerPlayer

SLEEP_TIME = 3.0  # Seconds with everyone in bed before the morning
MONSTER_DISTANCE = 8.0  # Nobody can sleep with a monster closer than that


class Beds:
    """Who is sleeping, and where the players come back after dying."""

    def __init__(self, server: "GameServer") -> None:
        self.server = server
        self.sleep_time = 0.0  # Since everyone is sleeping

    def use(self, player: "ServerPlayer", position: tuple) -> None:
        """A player clicked on a bed."""
        if is_nether(position[0]):
            self.tell(player, "There is no night here")
            return
        if player.bed != position:
            player.bed = position
            self.tell(player, "You will come back here after dying")
        if not is_night(self.server.time):
            self.tell(player, "You can only sleep at night")
        elif any(
            monster.is_hostile and length(monster.position - dvec3(*position)) < MONSTER_DISTANCE
            for monster in self.server.monsters.values()
        ):
            self.tell(player, "You can't sleep: there are monsters nearby")
        elif not player.is_sleeping:
            self.set_sleeping(player, True)
            players = self.server.players.values()
            if len(players) > 1:
                count = sum(other.is_sleeping for other in players)
                for other in players:
                    self.tell(other, f"{player.name} is sleeping ({count} / {len(players)})")

    def tell(self, player: "ServerPlayer", text: str) -> None:
        self.server.send(player, encode({"type": "message", "text": text}))

    def set_sleeping(self, player: "ServerPlayer", value: bool) -> None:
        if player.is_sleeping != value:
            player.is_sleeping = value
            self.server.send(player, encode({"type": "sleep", "value": value}))

    def update(self, delta_time: float) -> None:
        """When everyone sleeps, the night ends."""
        players = self.server.players.values()
        if not all(player.is_sleeping for player in players):
            self.sleep_time = 0.0
        else:
            self.sleep_time += delta_time
            if self.sleep_time >= SLEEP_TIME:
                self.sleep_time = 0.0
                self.server.time = MORNING
                self.server.weather.set(False)
        if not is_night(self.server.time):
            for player in players:
                self.set_sleeping(player, False)

    def get_respawn(self, player: "ServerPlayer") -> dvec3 | None:
        """Returns the position on the bed of a player, or None if there isn't any."""
        if player.bed is None:
            return None
        if not is_bed(self.server.world.get_voxel(*player.bed)):
            player.bed = None
            self.tell(player, "Your bed is missing")
            return None
        return dvec3(*player.bed) + dvec3(0.5, BED_HEIGHT / 16 + 0.01, 0.5)
