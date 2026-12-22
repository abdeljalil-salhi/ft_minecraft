from typing import TYPE_CHECKING
from moderngl import NEAREST, Texture
from pygame import SRCALPHA, image, transform, font, Surface

if TYPE_CHECKING:
    from srcs.engine import Engine


class Textures:
    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.context = game.context

        # Load static textures
        self.no_texture = self.load("frame")
        self.texture_array = self.load("textures", is_texture_array=True)
        self.water_texture = self.load("water")
        self.entities = self.load_entities()

        # Initialize font and dynamic text texture
        self.fonts: dict[int, font.Font] = {}  # One for each size, see `render_line`
        self.text_texture = None  # Will be updated dynamically
        self.text = None  # What is written in this texture
        self.texts: dict[tuple, Texture] = {}  # See `get_text`

        # Assign texture units for static textures
        self.no_texture.use(location=0)
        self.texture_array.use(location=1)
        self.water_texture.use(location=2)

    def load(self, file_name: str, is_texture_array: bool = False) -> Texture:
        texture = image.load(f"assets/{file_name}.png")
        texture = transform.flip(texture, flip_x=True, flip_y=False)

        if is_texture_array:
            # 3 layers for each texture
            num_layers = 3 * texture.get_height() // texture.get_width()
            texture = self.game.context.texture_array(
                size=(
                    texture.get_width(),
                    texture.get_height() // num_layers,
                    num_layers,
                ),
                components=4,
                data=image.tostring(texture, "RGBA", False),
            )
        else:
            texture = self.context.texture(
                size=texture.get_size(),
                components=4,
                data=image.tostring(texture, "RGBA", False),
            )

        texture.anisotropy = 32.0
        texture.build_mipmaps()
        texture.filter = (NEAREST, NEAREST)

        return texture

    def load_entities(self) -> Texture:
        """Loads the textures of the players and monsters: squares, from top to bottom."""
        surface = image.load("assets/entities.png")
        size = surface.get_width()
        layers = surface.get_height() // size
        data = image.tostring(surface, "RGBA", False)
        texture = self.context.texture_array((size, size, layers), 4, data)
        texture.filter = (NEAREST, NEAREST)
        return texture

    def create_text(self, text: str, size: int = 24) -> Texture:
        """Creates a texture with the given string, handling newlines."""
        lines = text.split("\n")
        # White text with a dark outline, readable on any background
        surfaces = [self.render_line(line, size) for line in lines]
        line_height = self.fonts[size].get_linesize()

        # Blit each line onto a single surface
        width = max(surface.get_width() for surface in surfaces)
        text_surface = Surface((width, line_height * len(lines)), flags=SRCALPHA)
        for i, surface in enumerate(surfaces):
            text_surface.blit(surface, (0, i * line_height))

        return self.create_image(text_surface)

    def create_image(self, surface: Surface) -> Texture:
        """Creates a texture from an image made with pygame."""
        # Flip the surface vertically to match OpenGL's texture coordinate system
        surface = transform.flip(surface, False, True)
        texture = self.context.texture(
            size=surface.get_size(),
            components=4,
            data=image.tostring(surface, "RGBA", False),
        )
        texture.filter = (NEAREST, NEAREST)
        return texture

    def render_line(self, line: str, text_size: int) -> Surface:
        if text_size not in self.fonts:
            self.fonts[text_size] = font.Font(None, text_size)
        text_font = self.fonts[text_size]
        white = text_font.render(line, True, (255, 255, 255))
        black = text_font.render(line, True, (30, 30, 30))
        size = (white.get_width() + 2, white.get_height() + 2)
        surface = Surface(size, flags=SRCALPHA)
        for position in ((0, 1), (2, 1), (1, 0), (1, 2)):
            surface.blit(black, position)
        surface.blit(white, (1, 1))
        return surface

    def update_text(self, text: str) -> None:
        """Update the text texture with the given string, if it's different."""
        if text == self.text:
            return
        self.text = text
        if self.text_texture:
            self.text_texture.release()  # Release old texture to avoid memory leak
        self.text_texture = self.create_text(text)

    def get_text(self, text: str, size: int = 24) -> Texture:
        """
        Returns the texture of a text that is displayed often. Each one is only created
        once: not for a text that changes all the time.
        """
        if (text, size) not in self.texts:
            self.texts[text, size] = self.create_text(text, size)
        return self.texts[text, size]
