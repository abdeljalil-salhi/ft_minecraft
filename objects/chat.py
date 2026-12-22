from typing import TYPE_CHECKING

from glm import vec4
from pygame import K_BACKSPACE, K_ESCAPE, K_KP_ENTER, K_RETURN, KEYDOWN, TEXTINPUT, key
from pygame.event import Event

from srcs.protocol import MAX_CHAT

if TYPE_CHECKING:
    from srcs.engine import Engine

X, Y, HEIGHT = 12, 128, 30  # Of the line where we write, from the bottom-left corner


class Chat:
    """The line where a player writes to the others. The messages are shown by the HUD."""

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.is_open = False
        self.text = ""
        self.image = None  # Of the text, only drawn again when it changes

    def open(self) -> None:
        self.is_open = True
        self.set_text("")
        key.set_repeat(400, 40)  # Keeping the backspace key down deletes several letters

    def close(self) -> None:
        self.is_open = False
        key.set_repeat()
        self.game.cursor.center()  # The camera must not turn

    def set_text(self, text: str) -> None:
        self.text = text[:MAX_CHAT]
        self.image = self.game.textures.create_text(self.text) if self.text else None

    def handle_event(self, event: Event) -> None:
        if event.type == TEXTINPUT:
            letters = (letter for letter in event.text if letter.isprintable())
            self.set_text(self.text + "".join(letters))
        elif event.type == KEYDOWN:
            if event.key in (K_RETURN, K_KP_ENTER):
                if self.text.strip():
                    self.game.network.send({"type": "chat", "text": self.text})
                self.close()
            elif event.key == K_ESCAPE:
                self.close()
            elif event.key == K_BACKSPACE:
                self.set_text(self.text[:-1])

    def render(self) -> None:
        hud, quad = self.game.scene.hud, self.game.shader.render_2d_quad
        quad(X - 6, Y - 4, hud.width - 2 * X, HEIGHT, vec4(0, 0, 0, 0.55))
        width = 0
        if self.image:
            hud.render_image(X, Y, self.image)
            width = self.image.width + 2
        if self.game.time % 1 < 0.5:
            quad(X + width, Y, 2, 20, vec4(1, 1, 1, 0.9))
