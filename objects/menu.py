from math import sin
from random import Random, choice
from time import localtime, strftime
from typing import TYPE_CHECKING

from glm import mat3, rotate, vec3, vec4
from moderngl import LINEAR, TRIANGLES
from moderngl import Texture as Image
from numpy import array
from pygame import (
    BLEND_MULT,
    K_BACKSPACE,
    K_ESCAPE,
    K_RETURN,
    K_TAB,
    KEYDOWN,
    MOUSEBUTTONDOWN,
    MOUSEBUTTONUP,
    MOUSEWHEEL,
    SRCALPHA,
    TEXTINPUT,
    Rect,
    Surface,
    image,
    key,
    transform,
)
from pygame.event import Event

from objects.pixel_font import create_text, get_pixels
from objects.texturing import Texture
from objects.widgets import (
    DISABLED,
    HOVERED,
    Button,
    Label,
    Slider,
    TextField,
    Widget,
    WorldRow,
)
from srcs.options import LIMITS
from srcs.protocol import DEFAULT_PORT
from srcs.worlds import MAX_NAME, create_world, delete_world, list_worlds, parse_seed

if TYPE_CHECKING:
    from srcs.engine import Engine

TITLE = "FT_MINECRAFT"
SPLASHES = (
    "Made in Python!",
    "Endless worlds!",
    "48 x 48 x 48!",
    "Mind the creepers!",
    "Try the Nether!",
    "Also multiplayer!",
    "Don't light the TNT!",
    "100% cubes!",
    "by Abdel",
    "Seed 16 is nice!",
)
WORLDS_PER_PAGE = 5
MAX_TEXTS = 200  # Images of texts kept in memory
PANORAMA = "assets/panorama/{}.jpg"
PANORAMA_UNIT = 12  # Texture unit (see srcs/renderer.py)
GL_TEXTURE_CUBE_MAP_SEAMLESS = 0x884F  # Not in moderngl
PANORAMA_START = 1.1  # In radians: just before the sunset
PANORAMA_SPEED = 0.03  # In radians per second


class Menu:
    """
    The main menu, the pause, and all their screens. Each `build_...` function creates the
    widgets of a screen. The previous ones are kept in a stack, to go back.

    All the sizes are multiples of `unit`: the size of the pixels of the menu.
    """

    black = vec4(0, 0, 0, 1)
    gray = vec4(0.6, 0.6, 0.6, 1)
    white = vec4(1, 1, 1, 1)

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.width, self.height = game.get_window_resolution()
        self.unit = max(min(self.width // 600, self.height // 340), 1)

        self.screens: list[tuple[str, tuple]] = []  # Names and arguments
        self.widgets: list[Widget] = []
        self.focused: Widget | None = None  # Receives the keyboard
        self.pressed: Widget | None = None  # The mouse button is still down on it
        self.enter_button: Button | None = None  # Same as pressing Enter

        self.texts: dict[tuple, Image] = {}
        self.button_images: dict[tuple, Image] = {}
        self.create_images()

    @property
    def is_open(self) -> bool:
        return bool(self.screens)

    # ---------------------------------------------------------------- Navigation

    def open(self, name: str, *arguments) -> None:
        self.screens.append((name, arguments))
        self.build()

    def back(self) -> None:
        """Returns to the previous screen. The main menu can't be closed."""
        if len(self.screens) > 1 or self.game.is_playing:
            self.screens.pop()
            self.build()

    def close(self) -> None:
        self.screens.clear()
        self.build()

    def build(self) -> None:
        self.widgets = []
        self.focused = self.pressed = self.enter_button = None
        key.set_repeat()
        if self.screens:
            name, arguments = self.screens[-1]
            getattr(self, f"build_{name}")(*arguments)
        self.game.update_pause()

    # ---------------------------------------------------------------- Screens

    def add(self, widget: Widget) -> Widget:
        self.widgets.append(widget)
        return widget

    def add_button(self, row: float, text: str, action, column: int = None) -> Button:
        """The rows go down from the middle of the screen. 2 columns can share a row."""
        x, y, width, height = self.get_rectangle(row, column)
        return self.add(Button(x, y, width, height, text=text, action=action))

    def get_rectangle(self, row: float, column: int = None) -> tuple:
        width, height = 200 * self.unit, 20 * self.unit
        x = (self.width - width) // 2
        if column is not None:
            # In the same total width
            width = 98 * self.unit
            x += column * 102 * self.unit
        y = self.height // 2 - int(row * 24 * self.unit)
        return x, y, width, height

    def add_title(self, text: str) -> None:
        y = self.height - 34 * self.unit
        self.add(Label(self.width // 2, y, text, 1.5))

    def build_main(self) -> None:
        game = self.game
        self.splash = choice(SPLASHES)
        self.add_button(0, "New game", lambda: self.open("new"))
        load = self.add_button(1, "Load a world", lambda: self.open("load"))
        load.is_enabled = bool(list_worlds())
        self.add_button(2, "Multiplayer", lambda: self.open("multiplayer"))
        self.add_button(3.5, "Settings", lambda: self.open("settings"), 0)
        self.add_button(3.5, "Controls", lambda: self.open("controls"), 1)
        self.add_button(4.5, "Quit game", game.stop)
        text = f"Playing as {game.options.name or 'Player'}"
        self.add(Label(4 * self.unit, 4 * self.unit, text, 1, 0.8, is_centered=False))

    def build_new(self) -> None:
        self.add_title("New game")
        x, y, width, height = self.get_rectangle(-2)
        above = y + height + 4 * self.unit
        self.add(Label(x, above, "Name of the world", 1, 0.8, is_centered=False))
        name = TextField(
            x, y, width, height, text="New world", max_length=MAX_NAME, hint="New world"
        )
        self.focused = self.add(name)

        x, y, width, height = self.get_rectangle(-0.25)
        above = y + height + 4 * self.unit
        self.add(Label(x, above, "Seed", 1, 0.8, is_centered=False))
        seed = self.add(
            TextField(x, y, width, height, text="", max_length=24, hint="Random")
        )
        below = y - 13 * self.unit
        hint = "A number or a word. The same seed gives the same world"
        self.add(Label(self.width // 2, below, hint, 1, 0.5))

        def create() -> None:
            self.game.play_alone(create_world(name.text, parse_seed(seed.text)))

        self.enter_button = self.add_button(2, "Create the world", create)
        self.add_button(3, "Back", self.back)

    def build_load(self, page: int = 0) -> None:
        self.add_title("Load a world")
        worlds = list_worlds()
        pages = max(-(-len(worlds) // WORLDS_PER_PAGE), 1)
        page = min(max(page, 0), pages - 1)
        # To stay on the same page when coming back
        self.screens[-1] = ("load", (page,))
        unit = self.unit
        rows: list[WorldRow] = []

        def select(i: int) -> None:
            if rows[i].is_selected and play.is_enabled:
                play.action()  # Clicking twice
                return
            for j, row in enumerate(rows):
                row.is_selected = i == j
            self.selected_world = shown[i]
            play.is_enabled = shown[i].is_playable
            delete.is_enabled = True

        shown = worlds[page * WORLDS_PER_PAGE : (page + 1) * WORLDS_PER_PAGE]
        width, height = 300 * unit, 32 * unit
        top = self.height - 74 * unit
        for i, world in enumerate(shown):
            date = strftime("%Y-%m-%d %H:%M", localtime(world.last_played))
            details = f"Seed {world.seed} - {date}"
            if not world.is_playable:
                details = "Made with an older version of the game"
            row = WorldRow(
                (self.width - width) // 2,
                top - i * (height + 3 * unit),
                width,
                height,
                title=world.name,
                details=details,
                select=lambda i=i: select(i),
            )
            rows.append(self.add(row))
        if not worlds:
            self.add(Label(self.width // 2, self.height // 2, "No world yet", 1, 0.6))

        # Under the list
        bottom = 40 * unit
        x, _, width, height = self.get_rectangle(0, 0)
        right = self.get_rectangle(0, 1)[0]
        play = Button(
            *(x, bottom, width, height),
            text="Play",
            action=lambda: self.game.play_alone(self.selected_world),
        )
        delete = Button(
            *(right, bottom, width, height),
            text="Delete",
            action=lambda: self.open("delete", self.selected_world),
        )
        play.is_enabled = delete.is_enabled = False
        self.enter_button = self.add(play)
        self.add(delete)
        x, _, width, height = self.get_rectangle(0)
        self.add(
            Button(x, bottom - 24 * unit, width, height, text="Back", action=self.back)
        )
        if pages > 1:
            self.add_page_buttons(page, pages, bottom)

    def add_page_buttons(self, page: int, pages: int, y: int) -> None:
        def turn(step: int) -> None:
            self.screens[-1] = ("load", (page + step,))
            self.build()

        size = 20 * self.unit
        side = 128 * self.unit
        for step, text in ((-1, "<"), (1, ">")):
            x = self.width // 2 + step * side - size // 2
            button = self.add(
                Button(x, y, size, size, text=text, action=lambda s=step: turn(s))
            )
            button.is_enabled = 0 <= page + step < pages

    def build_delete(self, world) -> None:
        self.add_title("Delete a world")
        middle, y = self.width // 2, self.height // 2 + 40 * self.unit
        self.add(Label(middle, y, f"Delete '{world.name}'?"))
        text = "It will be lost forever!"
        self.add(Label(middle, y - 16 * self.unit, text, 1, 0.6))

        def delete() -> None:
            delete_world(world)
            self.back()

        self.add_button(1, "Delete", delete, 0)
        self.add_button(1, "Cancel", self.back, 1)

    def build_multiplayer(self) -> None:
        self.add_title("Multiplayer")
        options = self.game.options
        x, y, width, height = self.get_rectangle(-1)
        above = y + height + 4 * self.unit
        self.add(Label(x, above, "Address of the server", 1, 0.8, is_centered=False))
        address = TextField(
            *(x, y, width, height),
            text=options.address,
            max_length=60,
            hint="192.168.1.20",
        )
        self.focused = self.add(address)
        below = y - 13 * self.unit
        hint = "To create one: python3 server.py"
        self.add(Label(self.width // 2, below, hint, 1, 0.5))

        def join() -> None:
            text = address.text.strip()
            if not text:
                return
            options.address = text
            options.save()
            host, _, port = text.partition(":")
            is_port = port.isdecimal() and 0 < int(port) < 65536
            self.game.join(host, int(port) if is_port else DEFAULT_PORT)

        self.enter_button = self.add_button(1, "Join", join)
        self.add_button(2, "Back", self.back)

    def build_settings(self) -> None:
        self.add_title("Settings")
        options, change = self.game.options, self.game.change_option
        unit = self.unit
        width, height = 150 * unit, 20 * unit
        top = self.height - 74 * unit

        def get_place(row: int, column: int) -> tuple:
            x = self.width // 2 + (column * 154 - 152) * unit
            return x, top - row * 25 * unit, width, height

        sliders = (
            ("render_distance", lambda v: f"Render distance: {v} chunks"),
            ("fov", lambda v: f"Field of view: {v}"),
            ("sensitivity", lambda v: f"Mouse: {v}%"),
            ("music", lambda v: f"Music: {v}%" if v else "Music: off"),
            ("effects", lambda v: f"Sounds: {v}%" if v else "Sounds: off"),
        )
        for row, (name, text) in enumerate(sliders):
            self.add(
                Slider(
                    *get_place(row, 0),
                    text=text,
                    value=getattr(options, name),
                    limits=LIMITS[name],
                    change=lambda value, name=name: change(name, value),
                )
            )

        buttons = (
            ("shadows", "Shadows", ("off", "on")),
            ("ssao", "Dark corners", ("off", "on")),
            ("soft_image", "Soft image", ("off", "on")),
            ("antialiasing", "Smooth edges", ("off", "on")),
            ("show_stats", "Statistics", ("off", "on")),
            ("qwerty", "Keyboard", ("AZERTY", "QWERTY")),
        )
        for row, (name, title, texts) in enumerate(buttons):

            def get_text(name=name, title=title, texts=texts) -> str:
                return f"{title}: {texts[getattr(options, name)]}"

            button = self.add(
                Button(*get_place(row, 1), text=get_text(), action=lambda: None)
            )

            def switch(button=button, name=name, get_text=get_text) -> None:
                change(name, not getattr(options, name))
                button.text = get_text()

            button.action = switch

        # The server knows us by the name we had when joining
        if not self.game.is_playing:
            self.add(
                TextField(
                    *get_place(5, 0),
                    text=options.name,
                    max_length=16,
                    hint="Your name",
                    change=lambda text: change("name", text),
                )
            )
        x, _, width, height = self.get_rectangle(0)
        y = top - 6 * 25 * unit
        self.add(Button(x, y, width, height, text="Done", action=self.back))

    def build_controls(self) -> None:
        self.add_title("Controls")
        is_qwerty = self.game.options.qwerty
        keys = (
            ("W A S D" if is_qwerty else "Z Q S D", "Move"),
            ("Shift", "Run"),
            ("Space", "Jump, swim"),
            ("F", "Fly"),
            ("E / Q" if is_qwerty else "E / A", "Fly up / down"),
            ("Left click", "Dig, place, attack, use"),
            ("Right click", "Dig or place, open, sleep, light"),
            ("Wheel, 1 to 0", "Choose an item"),
            ("C", "Inventory and crafting"),
            ("G", "Throw an item"),
            ("Enter", "Chat"),
            ("Tab", "Players"),
            ("F3", "Statistics"),
            ("Esc", "Pause"),
        )
        unit = self.unit
        top = self.height - 62 * unit
        for i, (name, action) in enumerate(keys):
            y = top - i * 13 * unit
            x = self.width // 2
            self.add(Label(x - 120 * unit, y, name, is_centered=False))
            self.add(Label(x - 10 * unit, y, action, 1, 0.7, is_centered=False))
        x, _, width, height = self.get_rectangle(0)
        y = top - len(keys) * 13 * unit - 14 * unit
        self.add(Button(x, y, width, height, text="Back", action=self.back))

    def build_pause(self) -> None:
        self.add_title("Pause")
        self.add_button(-1.5, "Back to the game", self.back)
        self.add_button(-0.5, "Settings", lambda: self.open("settings"), 0)
        self.add_button(-0.5, "Controls", lambda: self.open("controls"), 1)
        is_alone = self.game.network.process is not None
        text = "Save and quit to the menu" if is_alone else "Leave the server"
        self.add_button(1, text, self.game.leave_game)

    def build_message(self, text: str) -> None:
        """An error. The long texts are on several lines."""
        words, lines = text.split(), [""]
        for word in words:
            if len(lines[-1]) + len(word) > 55:
                lines.append("")
            lines[-1] += f"{word} "
        y = self.height // 2 + 50 * self.unit
        for i, line in enumerate(lines[:6]):
            self.add(Label(self.width // 2, y - i * 13 * self.unit, line.strip()))
        self.enter_button = self.add_button(2, "Back to the menu", self.back)

    # ---------------------------------------------------------------- Events

    def get_hovered(self) -> Widget | None:
        position = self.game.cursor.get_position()
        for widget in self.widgets:
            if widget.is_enabled and widget.contains(*position):
                return widget
        return None

    def handle_event(self, event: Event) -> None:
        if event.type == MOUSEBUTTONDOWN and event.button == 1:
            widget = self.get_hovered()
            self.focused = self.pressed = widget
            if widget:
                if not isinstance(widget, TextField):
                    self.game.mixer.play("click", volume=0.6)
                widget.press(self.game.cursor.get_position()[0])
        elif event.type == MOUSEBUTTONUP and event.button == 1:
            pressed, self.pressed = self.pressed, None
            if pressed:
                pressed.release()
        elif event.type == MOUSEWHEEL and self.screens[-1][0] == "load":
            page = self.screens[-1][1][0]
            self.screens[-1] = ("load", (page - event.y,))
            self.build()
        elif event.type == KEYDOWN and event.key == K_ESCAPE:
            self.back()
        elif event.type == KEYDOWN and event.key == K_RETURN:
            if self.enter_button and self.enter_button.is_enabled:
                self.enter_button.press(0)
        elif event.type == KEYDOWN and event.key == K_TAB:
            self.focus_next()
        elif event.type == TEXTINPUT or (
            event.type == KEYDOWN and event.key == K_BACKSPACE
        ):
            if self.focused:
                self.focused.handle_key(event)

    def focus_next(self) -> None:
        fields = [widget for widget in self.widgets if isinstance(widget, TextField)]
        if fields:
            index = fields.index(self.focused) if self.focused in fields else -1
            self.focused = fields[(index + 1) % len(fields)]

    def update(self) -> None:
        # Keeping the backspace key down deletes several letters
        if isinstance(self.focused, TextField):
            key.set_repeat(400, 40)
        else:
            key.set_repeat()
        if self.pressed:
            self.pressed.drag(self.game.cursor.get_position()[0])

    # ---------------------------------------------------------------- Images

    def create_images(self) -> None:
        create_image = self.game.textures.create_image
        atlas = image.load("assets/textures.png")
        size = atlas.get_width() // 3

        def get_tile(voxel: Texture) -> Surface:
            square = Rect(size, voxel.value * size, size, size)
            return transform.scale(atlas.subsurface(square), (16, 16))

        # Dark dirt, repeated on the whole screen
        dirt = get_tile(Texture.DIRT).convert(24)
        dirt.fill((84, 84, 84), special_flags=BLEND_MULT)
        columns = self.width // (32 * self.unit) + 1
        rows = self.height // (32 * self.unit) + 1
        tiles = Surface((16 * columns, 16 * rows))
        for x in range(columns):
            for y in range(rows):
                tiles.blit(dirt, (16 * x, 16 * y))
        self.dirt_image = create_image(tiles)

        self.title_image = create_image(
            self.create_title(get_tile(Texture.COBBLESTONE))
        )

        self.panorama_vao = None
        # The 6 sides of the landscape: right, left, up, down, back, front
        try:
            sides = [image.load(PANORAMA.format(i)).convert(24) for i in range(6)]
        except FileNotFoundError:
            return  # They are made with the game itself, see tools/make_panorama.py
        # OpenGL wants them as if they were seen from the outside: mirrored
        data = b"".join(
            image.tobytes(transform.flip(side, True, False), "RGB") for side in sides
        )
        size = sides[0].get_height()
        self.panorama = self.game.context.texture_cube((size, size), 3, data)
        self.panorama.filter = (LINEAR, LINEAR)
        # Also mixes the colors between 2 sides, else their borders are visible
        self.game.context.enable_direct(GL_TEXTURE_CUBE_MAP_SEAMLESS)
        self.panorama.use(location=PANORAMA_UNIT)
        self.game.shader.panorama["unit_panorama"] = PANORAMA_UNIT
        self.game.shader.panorama["tangents"] = (0.75 * self.width / self.height, 0.75)
        corners = self.game.context.buffer(array([-1, -1, 3, -1, -1, 3], dtype="f4"))
        self.panorama_vao = self.game.context.vertex_array(
            self.game.shader.panorama, [(corners, "2f", "in_position")]
        )

    @staticmethod
    def create_title(stone: Surface) -> Surface:
        """
        Draws the name of the game with stones. Each pixel of the font is a square of
        `size` pixels, and the lower part of the letters is their dark side.
        """
        size, depth = 5, 5
        pixels, width = get_pixels(TITLE)
        surface = Surface((width * size + 4, 7 * size + depth + 4), SRCALPHA)
        squares = [Rect(x * size + 2, y * size + 2, size, size) for x, y in pixels]
        for square in squares:  # The black border
            surface.fill((12, 12, 14), square.inflate(4, 4).move(0, depth))
            surface.fill((12, 12, 14), square.inflate(4, 4))
        for square in squares:
            for i in range(1, depth + 1):
                shade = 74 - 7 * i
                surface.fill((shade, shade, shade + 3), square.move(0, i))
        visible = set(pixels)
        for (px, py), square in zip(pixels, squares):
            for x in range(size):
                for y in range(size):
                    color = stone.get_at(((square.x + x) % 16, (square.y + y) % 16))
                    light = 1.35
                    if y == 0 and (px, py - 1) not in visible:
                        light = 1.8  # The top receives more light
                    elif y == size - 1 and (px, py + 1) not in visible:
                        light = 1.0
                    color = [min(int(c * light), 255) for c in color[:3]]
                    surface.set_at((square.x + x, square.y + y), color)
        return surface

    def get_button_image(self, width: int, height: int, state: int) -> Image:
        """The images are small: 1 pixel for each unit."""
        size = width // self.unit, height // self.unit
        if (*size, state) in self.button_images:
            return self.button_images[*size, state]
        rng = Random(1)
        base = {DISABLED: (44, 44, 46), HOVERED: (104, 122, 168)}.get(
            state, (110, 110, 112)
        )
        surface = Surface(size)
        for x in range(size[0]):
            for y in range(size[1]):
                change = rng.randint(-6, 6)
                # Light at the top-left, dark at the bottom-right, and a black border
                if x in (0, size[0] - 1) or y in (0, size[1] - 1):
                    color = (0, 0, 0)
                elif state != DISABLED and (x == 1 or y == 1):
                    color = [min(c + 60, 255) for c in base]
                elif state != DISABLED and (x == size[0] - 2 or y >= size[1] - 3):
                    color = [c - 46 for c in base]
                else:
                    color = [c + change for c in base]
                surface.set_at((x, y), color)
        self.button_images[*size, state] = self.game.textures.create_image(surface)
        return self.button_images[*size, state]

    # ---------------------------------------------------------------- Rendering

    def render_image(
        self, x: float, y: float, w: float, h: float, img: Image, opacity: float = 1.0
    ) -> None:
        self.game.shader.render_2d_quad(
            round(x), round(y), w, h, texture=img, opacity=opacity
        )

    def render_text(
        self,
        x: float,
        y: float,
        text: str,
        size: float = 1,
        opacity: float = 1.0,
        is_centered: bool = True,
    ) -> None:
        img = self.get_text(text)
        width, height = img.width * size * self.unit, img.height * size * self.unit
        self.render_image(
            x - width / 2 if is_centered else x, y, width, height, img, opacity
        )

    def get_text(self, text: str, color: tuple = (255, 255, 255)) -> Image:
        if (text, color) not in self.texts:
            if len(self.texts) >= MAX_TEXTS:  # The oldest one
                self.texts.pop(next(iter(self.texts)))
            img = self.game.textures.create_image(create_text(text, color))
            self.texts[text, color] = img
        return self.texts[text, color]

    def render_dirt(self) -> None:
        width = self.dirt_image.width * 2 * self.unit
        height = self.dirt_image.height * 2 * self.unit
        self.render_image(0, 0, width, height, self.dirt_image)

    def render_panorama(self) -> None:
        angle = PANORAMA_START + self.game.time * PANORAMA_SPEED
        rotation = rotate(angle, vec3(0, 1, 0)) * rotate(-0.12, vec3(1, 0, 0))
        self.game.shader.panorama["rotation"].write(mat3(rotation))
        self.panorama_vao.render(TRIANGLES)

    def render_title(self) -> None:
        width, height = self.title_image.width, self.title_image.height
        scale = self.unit
        x = (self.width - width * scale) // 2
        y = self.height * 0.74
        self.render_image(x, y, width * scale, height * scale, self.title_image)

        # The small yellow text, that moves
        size = 1.0 + 0.06 * sin(self.game.time * 6)
        img = self.get_text(self.splash, (255, 230, 60))
        self.game.shader.render_2d_quad(
            x + width * scale - img.width * scale * 0.7,
            y - 6 * self.unit,
            img.width * scale * size,
            img.height * scale * size,
            texture=img,
            angle=0.3,
        )

    def render(self) -> None:
        """Renders the current screen, over the game if there is one."""
        name = self.screens[-1][0]
        if self.game.is_playing:
            shade = vec4(0, 0, 0, 0.6)
            self.game.shader.render_2d_quad(0, 0, self.width, self.height, shade)
        elif name == "main":
            if self.panorama_vao:
                self.render_panorama()
            else:
                self.render_dirt()
            self.render_title()
        else:
            self.render_dirt()
        hovered = self.get_hovered()
        for widget in self.widgets:
            widget.render(self, widget is hovered, widget is self.focused)
        self.game.cursor.render()
