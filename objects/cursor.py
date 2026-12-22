from typing import TYPE_CHECKING

from pygame import mouse

from objects.icons import CURSOR, create_icon

if TYPE_CHECKING:
    from srcs.engine import Engine


class Cursor:
    """
    The arrow of the menus and of the inventory.

    The game has its own cursor instead of the one of the system: in fullscreen, the
    screen can have another size than the image, and they would not be aligned.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.image = game.textures.create_image(create_icon(CURSOR, 2))
        self.center()

    def center(self) -> None:
        width, height = self.game.get_window_resolution()
        self.x, self.y = width / 2, height / 2
        mouse.get_rel()  # Forget the previous movement

    def update(self) -> None:
        """Must be called at each frame where the cursor is visible."""
        dx, dy = mouse.get_rel()
        width, height = self.game.get_window_resolution()
        # The real one stays in the center: it can always move in all the directions
        mouse.set_pos(width // 2, height // 2)
        self.x = min(max(self.x + dx, 0), width - 1)
        # The mouse goes from top to bottom, but what we draw from bottom to top
        self.y = min(max(self.y - dy, 0), height - 1)

    def get_position(self) -> tuple[int, int]:
        """Position of the end of the arrow, from the bottom-left of the screen."""
        return int(self.x), int(self.y)

    def render(self) -> None:
        # The end of the arrow is its top-left corner
        self.game.shader.render_2d_quad(
            int(self.x),
            int(self.y) - self.image.height,
            self.image.width,
            self.image.height,
            texture=self.image,
        )
