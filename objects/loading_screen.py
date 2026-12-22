from threading import Thread
from typing import TYPE_CHECKING, Callable

from pygame import Surface

from srcs.network import ConnectionFailed, Network
from srcs.weather import get_precipitations
from srcs.world import GENERATED, GENERATING, MESHING, MISSING, READY

if TYPE_CHECKING:
    from srcs.engine import Engine

RADIUS = 4  # In chunks around the player: the game starts when they are ready

# Color of a column of chunks on the map, for each step
COLORS = {
    MISSING: (0, 0, 0),
    GENERATING: (52, 58, 120),
    GENERATED: (150, 150, 150),
    MESHING: (40, 190, 30),
    READY: (255, 255, 255),
}


class LoadingScreen:
    """
    Shown until the world is ready. It has 2 steps:
        1. Connecting, in another thread because it can take time: starting the server
           if we play alone, then receiving the changes of the world
        2. Loading the chunks around the player. Each square of the map is one of them
    """

    def __init__(self, game: "Engine", connect: Callable[[], Network]) -> None:
        self.game = game
        self.connect = connect
        self.network: Network = None
        self.error: str = None
        self.is_cancelled = False
        self.start_time = game.time
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self) -> None:
        try:
            self.network = self.connect()
            # Compiled now: it would freeze the game when the first rain starts
            get_precipitations(self.network.seed, 0, 0, 1)
        except ConnectionFailed as error:
            self.error = str(error)
        except Exception as error:  # Shown in the menu, instead of waiting forever
            self.error = f"{type(error).__name__}: {error}"

    def update(self) -> None:
        if self.thread.is_alive():
            return
        if self.is_cancelled or self.error:
            self.stop()
            self.game.leave_game(None if self.is_cancelled else self.error)
        elif self.game.network is None:
            self.game.create_game(self.network)
        elif self.get_progress() >= 1:
            self.game.start_game()
        else:
            self.game.scene.world.stream()

    def cancel(self) -> None:
        """The connection can't be interrupted: `update` leaves when it's finished."""
        self.is_cancelled = True

    def stop(self) -> None:
        """Closes the connection if the game doesn't use it yet."""
        self.thread.join(timeout=5)
        if self.network and not self.game.network:
            self.network.close()

    def get_progress(self) -> float:
        """Between 0 and 1."""
        if self.game.scene is None:
            return 0.0
        world = self.game.scene.world
        radius = min(RADIUS, world.render_distance - 1)
        states = [
            world.get_state(world.center[0] + x, world.center[1] + z)
            for x in range(-radius, radius + 1)
            for z in range(-radius, radius + 1)
            if x * x + z * z <= radius * radius
        ]
        return sum(states) / (READY * len(states))

    def render(self) -> None:
        game = self.game
        width, height = game.get_window_resolution()
        unit = game.menu.unit
        game.menu.render_dirt()

        side = 120 * unit  # Of the map
        left, bottom = (width - side) // 2, (height - side) // 2 - 20 * unit
        border = 2 * unit
        self.game.shader.render_2d_quad(
            left - border,
            bottom - border,
            side + 2 * border,
            side + 2 * border,
            game.menu.black,
        )
        if game.scene:
            self.render_map(left, bottom, side)

        top = bottom + side
        game.menu.render_text(
            width / 2, top + 12 * unit, f"{self.get_progress():.0%}", 2
        )
        game.menu.render_text(width / 2, top + 38 * unit, self.get_title(), 1)
        game.menu.render_text(width / 2, bottom - 24 * unit, "Esc to cancel", 1, 0.6)

    def get_title(self) -> str:
        if self.is_cancelled:
            return "Cancelling..."
        if self.game.scene is None:
            return "Opening the world..."
        chunks = self.game.scene.world.chunks.values()
        if not any(chunk.voxels is not None for chunk in chunks):
            if self.game.time - self.start_time > 6:
                return "Preparing the generation (only the first time)..."
        return "Generating the world..."

    def render_map(self, left: int, bottom: int, side: int) -> None:
        world = self.game.scene.world
        radius = RADIUS + 3
        size = 2 * radius + 1
        # 1 pixel for each column, then enlarged by the GPU
        image = Surface((size, size))
        for x in range(size):
            for z in range(size):
                state = world.get_state(
                    world.center[0] + x - radius, world.center[1] + z - radius
                )
                image.set_at((x, z), COLORS[state])
        texture = self.game.textures.create_image(image)
        self.game.shader.render_2d_quad(left, bottom, side, side, texture=texture)
