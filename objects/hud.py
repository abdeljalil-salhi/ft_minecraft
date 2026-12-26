from math import floor, sin
from typing import TYPE_CHECKING

from glm import length, vec3, vec4
from moderngl import Texture as Image
from pygame import SRCALPHA, Rect, Surface, draw, image, transform

from meshes.hud_item_mesh import HUDItemMesh
from objects.icons import AIM, CUBE, FOOD, FOOD_COLORS, HEART, ITEM_ICONS, PICKAXE, create_icon
from objects.inventory import HOTBAR_SIZE
from objects.items import ITEM_IDS, Item, get_key, get_name
from objects.tools import can_harvest, get_needed_tool
from objects.texturing import BED, DOOR, Texture, is_bed, is_plant
from srcs.biomes import Biome, get_column
from srcs.daytime import get_clock
from srcs.textures import TEXT_SIZE

if TYPE_CHECKING:
    from objects.inventory import Slot
    from srcs.engine import Engine
    from srcs.player import Player

SLOT_SIZE = 56  # In pixels
SLOT_SPACING = 4
ICON_SIZE = 44
MARGIN = 12  # Between the elements and the borders of the screen

PANEL_COLOR = (12, 14, 20, 150)
SLOT_COLOR = (70, 74, 84, 170)
BORDER_COLOR = (150, 155, 168, 200)

NAME_TIME = 2.0  # Seconds during which the name of the selected voxel is visible
MESSAGE_TIME = 6.0
MAX_VISIBLE_MESSAGES = 6
MAX_MESSAGES = 16  # Visible when the chat is open
DEATH_TIME = 3.0
NAME_DISTANCE = 40.0  # The names of the players further than that are hidden


class HUD:
    """
    Everything drawn over the game: hotbar, health, texts...

    The coordinates are in pixels, from the bottom-left corner of the screen.
    """

    def __init__(self, game: "Engine", player: "Player") -> None:
        self.game = game
        self.player = player
        self.width, self.height = game.get_window_resolution()
        self.hud_item_mesh = HUDItemMesh(game)

        self.next_stats_update = 0.0  # In seconds
        self.show_players = False
        self.players_text = None  # The names displayed in `players_image`
        self.players_image: Image = None

        self.selected = None  # Slot and voxel, to know when they change
        self.name_end = 0.0  # Time when the name of the voxel disappears
        self.death_end = 0.0
        self.sleep = 0.0  # Darkness of the screen, up to 1
        self.messages: list[tuple[str, float]] = []  # With the time when they disappear

        self.create_images()

    # ---------------------------------------------------------------- Images

    def create_images(self) -> None:
        """Draws the images once, instead of drawing many rectangles at each frame."""
        create_image = self.game.textures.create_image
        self.panels: dict[tuple, Image] = {}  # See `render_panel`
        self.item_images: dict[int, Image] = {}  # See `get_item_image`

        slot = Surface((SLOT_SIZE, SLOT_SIZE), SRCALPHA)
        slot.fill(SLOT_COLOR)
        # Darker at the top-left and lighter at the bottom-right: looks like a hole
        draw.lines(slot, (25, 27, 33, 220), False, self.get_corner(0), 3)
        draw.lines(slot, BORDER_COLOR, False, self.get_corner(1), 2)
        self.slot_image = create_image(slot)

        size = SLOT_SIZE + 8
        frame = Surface((size, size), SRCALPHA)
        draw.rect(frame, (20, 20, 20), Rect(0, 0, size, size), 6, 4)
        draw.rect(frame, (255, 255, 255), Rect(1, 1, size - 2, size - 2), 4, 4)
        self.selection_image = create_image(frame)

        empty = {"r": (60, 22, 24), "w": (60, 22, 24)}
        full_heart = create_icon(HEART, 3)
        empty_heart = create_icon(HEART, 3, empty)
        half_heart = empty_heart.copy()
        half = Rect(0, 0, full_heart.get_width() // 2, full_heart.get_height())
        half_heart.blit(full_heart, (0, 0), half)
        # The index is the number of points
        self.hearts = [create_image(i) for i in (empty_heart, half_heart, full_heart)]
        # Same thing for the food, that starts from the right
        empty = {name: (52, 38, 30) for name in "hmdw"}
        full_food = create_icon(FOOD, 3, FOOD_COLORS)
        empty_food = create_icon(FOOD, 3, empty)
        half_food = empty_food.copy()
        middle = full_food.get_width() // 2
        half = Rect(middle, 0, middle + 1, full_food.get_height())
        half_food.blit(full_food, (middle, 0), half)
        self.foods = [create_image(i) for i in (empty_food, half_food, full_food)]
        self.mode_images = {
            name: create_image(create_icon(icon, 3))
            for name, icon in (("Dig", PICKAXE), ("Place", CUBE), ("Aim", AIM))
        }

        # Red borders when hurt: transparent in the center
        hurt = Surface((64, 36), SRCALPHA)
        for x in range(64):
            for y in range(36):
                edge = max(abs(x / 31.5 - 1), abs(y / 17.5 - 1))
                hurt.set_at((x, y), (200, 0, 0, int(40 + 190 * edge**3)))
        self.hurt_image = create_image(transform.smoothscale(hurt, (480, 270)))

    @staticmethod
    def get_corner(side: int) -> list:
        last = SLOT_SIZE - 1
        return [(0, last), (last, last), (last, 0)] if side else [(0, last), (0, 0), (last, 0)]

    def get_item_image(self, voxel_id: int) -> Image:
        """Returns the image of a voxel in the inventory. Only drawn the first time."""
        if voxel_id in self.item_images:
            return self.item_images[voxel_id]

        if voxel_id in ITEM_IDS or voxel_id in (DOOR, BED):
            rows, colors = ITEM_ICONS[get_key(voxel_id)]
            icon = create_icon(rows, 1, colors)
            icon = transform.scale(icon, (ICON_SIZE, ICON_SIZE))
            result = self.game.textures.create_image(icon)
        elif is_plant(voxel_id):
            # The plants are flat: use their texture (the middle column is the side)
            atlas = image.load("assets/textures.png")
            size = atlas.get_width() // 3
            plant = atlas.subsurface(Rect(size, voxel_id * size, size, size))
            plant = transform.scale(plant, (ICON_SIZE, ICON_SIZE))
            result = self.game.textures.create_image(plant)
        else:
            result = self.create_cube_image(voxel_id)
        self.item_images[voxel_id] = result
        return result

    def create_cube_image(self, voxel_id: int) -> Image:
        """Renders a cube in a texture instead of the screen."""
        context = self.game.context
        texture = context.texture((ICON_SIZE, ICON_SIZE), 4)
        framebuffer = context.framebuffer([texture])
        previous = context.fbo
        framebuffer.use()
        framebuffer.clear()
        # `render_3d_item` works with the size of the screen: only keep its corner
        framebuffer.viewport = (0, 0, self.width, self.height)
        self.game.shader.render_3d_item(
            0, 0, ICON_SIZE, ICON_SIZE, voxel_id, self.hud_item_mesh
        )
        previous.use()
        return texture

    # ---------------------------------------------------------------- Tools

    def render_image(self, x: float, y: float, img: Image, opacity: float = 1.0) -> None:
        # Between 2 pixels, the image would be deformed
        self.game.shader.render_2d_quad(
            round(x), round(y), img.width, img.height, texture=img, opacity=opacity
        )

    def render_text(
        self, x: float, y: float, text: str, size: int = TEXT_SIZE, opacity: float = 1.0
    ) -> None:
        """Renders a text horizontally centered on x."""
        img = self.game.textures.get_text(text, size)
        self.render_image(x - img.width / 2, y, img, opacity)

    def render_panel(self, x: float, y: float, width: int, height: int) -> None:
        """Renders a dark rectangle with rounded corners, to put something on it."""
        if (width, height) not in self.panels:
            panel = Surface((width, height), SRCALPHA)
            draw.rect(panel, PANEL_COLOR, panel.get_rect(), border_radius=8)
            self.panels[width, height] = self.game.textures.create_image(panel)
        self.render_image(x, y, self.panels[width, height])

    def render_slot(self, x: float, y: float, slot: "Slot | None") -> None:
        """Renders a square of the inventory, with what it contains."""
        self.render_image(x, y, self.slot_image)
        if slot:
            self.render_item(x, y, slot)

    def render_item(self, x: float, y: float, slot: "Slot", opacity: float = 1.0) -> None:
        """Renders the content of a slot."""
        offset = (SLOT_SIZE - ICON_SIZE) / 2
        self.render_image(x + offset, y + offset, self.get_item_image(slot.voxel_id), opacity)
        if slot.count > 1:
            number = self.game.textures.get_text(str(slot.count))
            self.render_image(x + SLOT_SIZE - number.width - 3, y + 1, number, opacity)

    # ---------------------------------------------------------------- Elements

    def render(self) -> None:
        """Renders everything. Called once per frame, after the world."""
        if self.player.hurt_time > 0:
            self.game.shader.render_2d_quad(
                0,
                0,
                self.width,
                self.height,
                texture=self.hurt_image,
                opacity=min(self.player.hurt_time * 2, 0.6),
            )
        self.render_sleep()
        if self.is_in_portal():
            color = vec4(0.45, 0.1, 0.8, 0.35 + 0.1 * sin(self.game.time * 6))
            self.game.shader.render_2d_quad(0, 0, self.width, self.height, color)
        self.render_player_names()
        self.render_crosshair()
        self.render_hint()
        self.render_hotbar()
        self.render_messages()
        if self.show_players:
            self.render_players()
        if self.game.options.show_stats:
            self.render_stats()
        if self.game.time < self.death_end:
            self.render_death()

    def render_sleep(self) -> None:
        """Everything becomes dark while sleeping, and comes back slowly in the morning."""
        delta_time = min(self.game.delta_time * 0.001, 0.1)
        if self.player.is_sleeping:
            self.sleep = min(self.sleep + delta_time / 2, 1.0)
        else:
            self.sleep = max(self.sleep - delta_time / 1.2, 0.0)
        if self.sleep > 0:
            color = vec4(0.01, 0.01, 0.04, 0.96 * self.sleep)
            self.game.shader.render_2d_quad(0, 0, self.width, self.height, color)
        if self.player.is_sleeping:
            self.render_text(self.width / 2, self.height * 0.3, "Move to wake up", 28)

    def is_in_portal(self) -> bool:
        x, y, z = (floor(axis) for axis in self.player.position)
        return self.game.scene.world.get_voxel(x, y, z) == Texture.PORTAL.value

    def render_hotbar(self) -> None:
        """Renders the slots, the health, and the selected voxel and mode."""
        inventory = self.game.inventory
        step = SLOT_SIZE + SLOT_SPACING
        width = HOTBAR_SIZE * step - SLOT_SPACING
        left = (self.width - width) // 2
        y = MARGIN + 6
        self.render_panel(left - 6, y - 6, width + 12, SLOT_SIZE + 12)

        for i, slot in enumerate(inventory.slots[:HOTBAR_SIZE]):
            self.render_slot(left + i * step, y, slot)
        self.render_image(
            left + inventory.selected_slot * step - 4, y - 4, self.selection_image
        )

        y += SLOT_SIZE + 14
        for i in range(10):
            points = min(max(self.player.health - 2 * i, 0), 2)
            heart = self.hearts[points]
            self.render_image(left + i * (heart.width + 2), y, heart)
            points = min(max(self.player.food - 2 * i, 0), 2)
            food = self.foods[points]
            self.render_image(left + width - (i + 1) * (food.width + 2), y, food)

        # What the left click does
        action = self.game.scene.world.voxel_handler.get_action()
        mode_image = self.mode_images.get(action)
        if mode_image is None:  # Eat, Pour: the image of the item itself
            mode_image = self.get_item_image(inventory.get_selected_item())
        # On the right of the slots
        x, middle = left + width + 20, y - SLOT_SIZE / 2 - 14
        self.render_image(x, middle - mode_image.height / 2, mode_image)
        text = action
        if action == "Aim":
            text = f"Arrows: {inventory.count(Item.ARROW.value)}"
        label = self.game.textures.get_text(text)
        self.render_image(x + mode_image.width + 8, middle - label.height / 2, label)

        # The name appears when another voxel is selected
        voxel_id = inventory.get_selected_item()
        if (inventory.selected_slot, voxel_id) != self.selected:
            self.selected = inventory.selected_slot, voxel_id
            self.name_end = self.game.time + NAME_TIME
        remaining = self.name_end - self.game.time
        if voxel_id and remaining > 0:
            self.render_text(
                self.width / 2, y + 40, get_name(voxel_id), 3, min(remaining * 2, 1)
            )

    def render_crosshair(self) -> None:
        """Renders a cross in the center of the screen, visible on any background."""
        if self.game.scene.hand.has_bow():
            self.render_aim()
            return
        x, y = self.width // 2, self.height // 2
        dark, light = vec4(0, 0, 0, 0.45), vec4(0.95, 0.95, 0.95, 0.95)
        for border, color in ((1, dark), (0, light)):
            for w, h in ((2, 20), (20, 2)):
                self.game.shader.render_2d_quad(
                    x - w / 2 - border,
                    y - h / 2 - border,
                    w + 2 * border,
                    h + 2 * border,
                    color,
                )

    def render_hint(self) -> None:
        """Explains how to light the TNT, or which tool is missing."""
        handler = self.game.scene.world.voxel_handler
        voxel_id = int(handler.voxel_id or 0)
        text = None
        if voxel_id == Texture.TNT.value and not self.game.scene.hand.has_bow():
            text = "Right click to light"
        elif is_bed(voxel_id):
            text = "Right click to sleep"
        elif handler.is_digging and not can_harvest(
            voxel_id, self.game.inventory.get_selected_item()
        ):
            text = f"Needs at least a {get_needed_tool(voxel_id)}".replace("a i", "an i")
        if text:
            self.render_text(self.width / 2, self.height / 2 - 52, text, 28)

    def render_aim(self) -> None:
        """
        Renders the crosshair of the bow: a point and 4 lines, that get closer when the
        string is pulled. Yellow at full power, and red without any arrow.
        """
        power = self.game.scene.hand.power
        light = vec4(0.95, 0.95, 0.95, 0.95)
        if not self.game.inventory.count(Item.ARROW.value):
            light = vec4(0.95, 0.25, 0.2, 0.95)
        elif power > 0.95:
            light = vec4(1.0, 0.82, 0.2, 1.0)
        x, y = self.width // 2, self.height // 2
        gap = round(24 - 16 * power)  # From the center to the lines
        shapes = [(-2, -2, 4, 4)]
        for side in (-1, 1):
            start = gap if side == 1 else -gap - 12
            shapes += [(start, -1, 12, 2), (-1, start, 2, 12)]
        for border, color in ((1, vec4(0, 0, 0, 0.45)), (0, light)):
            for left, bottom, w, h in shapes:
                self.game.shader.render_2d_quad(
                    x + left - border,
                    y + bottom - border,
                    w + 2 * border,
                    h + 2 * border,
                    color,
                )

    def render_player_names(self) -> None:
        """Renders the name of the other players above their head."""
        for entity in self.game.scene.entities.entities.values():
            if not entity.name:
                continue
            position = vec3(entity.position - self.player.eye) + vec3(0, 1.92, 0)
            distance = length(position)
            if distance > NAME_DISTANCE:
                continue
            clip = (
                self.player.matrix_projection
                * self.player.matrix_view
                * vec4(position, 1.0)
            )
            if clip.w <= 0:
                continue  # Behind us
            self.render_text(
                (clip.x / clip.w + 1) / 2 * self.width,
                (clip.y / clip.w + 1) / 2 * self.height,
                entity.name,
                opacity=min(2 - 2 * distance / NAME_DISTANCE, 1.0),
            )

    def add_message(self, text: str) -> None:
        """Displays a text during a few seconds, on the left of the screen."""
        self.messages.append((text, self.game.time + MESSAGE_TIME))
        self.messages = self.messages[-MAX_MESSAGES:]

    def render_messages(self) -> None:
        """The last ones, or all of them when the chat is open."""
        is_open = self.game.chat.is_open
        for i, (text, end) in enumerate(reversed(self.messages)):
            remaining = end - self.game.time
            if not is_open and (remaining <= 0 or i >= MAX_VISIBLE_MESSAGES):
                break  # The next ones are older
            img = self.game.textures.get_text(text)
            opacity = 1.0 if is_open else min(remaining, 1.0)
            self.render_image(MARGIN, 162 + i * 24, img, opacity)
        if is_open:
            self.game.chat.render()

    def show_death(self) -> None:
        self.death_end = self.game.time + DEATH_TIME

    def render_death(self) -> None:
        opacity = min(self.death_end - self.game.time, 1.0)
        color = vec4(0.35, 0.0, 0.0, 0.55 * opacity)
        self.game.shader.render_2d_quad(0, 0, self.width, self.height, color)
        y = self.height * 0.6
        self.render_text(self.width / 2, y, "You died!", 10, opacity)

    def render_players(self) -> None:
        """Renders the list of the connected players, at the top of the screen."""
        players = self.game.scene.entities.players
        lines = [f"{name}   {health} / 20" for name, health in players]
        text = "\n".join([f"Players: {len(players)}", "", *lines])
        if text != self.players_text:
            self.players_text = text
            self.players_image = self.game.textures.create_text(text)

        img = self.players_image
        # Same size for close widths, to not create a panel for each of them
        width = max(img.width // 40 * 40 + 80, 240)
        x = (self.width - width) // 2
        y = self.height - img.height - 48
        self.render_panel(x, y - 16, width, img.height + 32)
        self.render_image(x + (width - img.width) / 2, y, img)

    def debug(self) -> str:
        """Returns a string with the statistics and the current settings."""
        world = self.game.scene.world
        x, y, z = (floor(axis) for axis in self.player.position)
        biome = Biome(get_column(self.game.network.seed, x, z)[1]).name.capitalize()

        def on_off(value: bool) -> str:
            return "on" if value else "off"

        return (
            f"FPS: {self.game.clock.get_fps():.0f}\n"
            f"Triangles: {world.count_triangles():,}\n"
            f"Cubes: {world.count_cubes():,}\n"
            f"Chunks: {len(world.visible_chunks)} / {len(world.chunks)}\n"
            f"Position: {x}, {y}, {z}\n"
            f"Biome: {biome}\n"
            f"Time: {get_clock(self.game.scene.sky.time)}\n"
            f"\n"
            f"[F] Flying: {on_off(self.player.is_flying)}\n"
            f"[P] Shadows: {on_off(self.game.options.shadows)}\n"
            f"[O] SSAO: {on_off(self.game.options.ssao)}\n"
            f"[T] Textures: {on_off(self.game.textures_enabled)}\n"
            f"[H] Shading: {self.game.shading_mode}\n"
            f"[Tab] Players: {len(self.game.scene.entities.players)}\n"
            f"[C] Inventory\n"
            f"[Enter] Chat\n"
            f"[F3] Hide"
        )

    def render_stats(self) -> None:
        """Renders the text (FPS, etc.) in the top-right corner."""
        # A few times per second is enough, and the numbers are easier to read
        if self.game.time >= self.next_stats_update:
            self.next_stats_update = self.game.time + 0.25
            self.game.textures.update_text(self.debug())

        text = self.game.textures.text_texture
        # Same size for close widths, to not create a panel for each of them
        width, height = max(text.width // 40 * 40 + 68, 230), text.height + 24
        x, y = self.width - width - MARGIN, self.height - height - MARGIN
        self.render_panel(x, y, width, height)
        self.render_image(x + 14, y + 12, text)
