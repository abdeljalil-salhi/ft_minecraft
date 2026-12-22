from collections.abc import Callable
from typing import TYPE_CHECKING

from glm import vec4
from pygame import KMOD_SHIFT, Rect, key

from objects.hud import SLOT_SIZE, SLOT_SPACING
from objects.icons import FLAME, PROGRESS_ARROW, create_icon
from objects.inventory import HOTBAR_SIZE, Slot, add_to_slots, click_stack
from objects.items import RECIPES, get_name

if TYPE_CHECKING:
    from srcs.engine import Engine

STEP = SLOT_SIZE + SLOT_SPACING
PADDING = 24
RECIPE_COLUMNS = 2
RECIPE_WIDTH = 270
RECIPE_HEIGHT = 54
RECIPE_ROWS = 10  # Visible at once: the wheel shows the others
CHEST_COLUMNS = 9  # As wide as the recipes
FURNACE_SLOTS = ((2, 0), (2, 2), (5, 1))  # Column and row of what is smelted, fuel, result


class InventoryScreen:
    """
    The window with all the slots, and the crafting or the content of a chest. While it's open,
    the mouse moves a cursor instead of the camera, but the game continues.

    The inventory changes immediately, but the chests belong to the server (see
    srcs/chests.py): after a click on a chest, wait for its answer.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.hud = game.scene.hud
        self.inventory = game.inventory
        self.is_open = False
        self.held: Slot | None = None  # What the cursor is moving

        self.chest: list[Slot | None] | None = None  # Content of the open chest
        self.furnace: list | None = None  # The fire and the progress, if it's a furnace
        self.is_asking = False  # A chest was clicked, it will open
        self.is_waiting = False  # For the answer after a click in the chest
        self.is_storing = False  # This answer goes directly in the inventory

        self.rows = len(self.inventory.slots) // HOTBAR_SIZE
        self.first_row = 0  # Of the visible recipes
        self.width = HOTBAR_SIZE * STEP + RECIPE_COLUMNS * RECIPE_WIDTH + 3 * PADDING
        self.height = RECIPE_ROWS * RECIPE_HEIGHT + 2 * PADDING + 40
        self.x = (self.hud.width - self.width) // 2
        middle = (self.hud.height - self.height) // 2
        self.y = max(min(middle + 30, 2 * middle), 0)

        create_image = game.textures.create_image
        grey = {"y": (62, 64, 72), "o": (62, 64, 72), "w": (62, 64, 72)}
        # Each one is the empty image, and the full one
        self.flames = create_image(create_icon(FLAME, 4, grey)), create_icon(FLAME, 4)
        self.arrows = (
            create_image(create_icon(PROGRESS_ARROW, 4, grey)),
            create_icon(PROGRESS_ARROW, 4),
        )
        self.parts = {}  # See `render_progress`

    def toggle(self) -> None:
        if self.is_open:
            self.close()
        else:
            self.is_open = True
            self.game.cursor.center()

    def close(self) -> None:
        self.is_open = False
        self.game.cursor.center()
        if self.is_waiting:
            # The answer will arrive with the window closed: see `receive_held`
            self.held = None
        self.store_held()
        if self.chest is not None:
            if self.held:  # No space: put it back in the chest
                self.send_click(None)
            self.game.network.send({"type": "chest_close"})
        elif self.held:
            self.throw_held(self.held.count)
        self.held = self.chest = self.furnace = None

    def store_held(self) -> None:
        """Puts what the cursor holds in the inventory. It keeps what doesn't fit."""
        if self.held:
            held = self.held
            held.count = add_to_slots(self.inventory.slots, held.voxel_id, held.count)
            self.held = held if held.count else None

    # ---------------------------------------------------------------- Chests

    def wait_chest(self) -> None:
        """Must be called after a click on a chest: the server will send what it contains."""
        self.is_asking = True

    def receive_chest(self, slots: list | None, furnace: list | None) -> None:
        """The content of the chest: when it opens, then each time someone changes it."""
        self.furnace = furnace
        if slots is None:
            if self.is_open and self.chest is not None:
                self.close()  # It was destroyed
        elif self.is_asking or self.chest is not None:
            self.is_asking = False
            self.chest = [Slot(*slot) if slot else None for slot in slots]
            if not self.is_open:
                self.toggle()

    def send_click(self, index: int | None, is_partial: bool = False) -> None:
        held = [self.held.voxel_id, self.held.count] if self.held else None
        self.game.network.send(
            {"type": "chest_click", "slot": index, "held": held, "is_partial": is_partial}
        )
        self.is_waiting = True

    def receive_held(self, stack: list | None) -> None:
        """The answer of the server: what the cursor holds after the click."""
        self.is_waiting = False
        self.held = Slot(*stack) if stack else None
        if self.is_storing or not self.is_open:
            self.is_storing = False
            self.store_held()
        if not self.is_open:
            self.held = None

    # ---------------------------------------------------------------- Positions

    def get_slot_position(self, index: int) -> tuple[int, int]:
        """The hotbar is at the bottom, a bit separated from the rest."""
        row, column = divmod(index, HOTBAR_SIZE)
        y = self.y + PADDING
        if row > 0:
            y += (self.rows - row) * STEP + 16
        return self.x + PADDING + column * STEP, y

    def get_visible_recipes(self) -> range:
        first = self.first_row * RECIPE_COLUMNS
        return range(first, min(first + RECIPE_ROWS * RECIPE_COLUMNS, len(RECIPES)))

    def scroll(self, rows: int) -> None:
        last_row = -(-len(RECIPES) // RECIPE_COLUMNS) - RECIPE_ROWS
        self.first_row = min(max(self.first_row + rows, 0), max(last_row, 0))

    def get_recipe_position(self, index: int) -> tuple[int, int]:
        row, column = divmod(index, RECIPE_COLUMNS)
        row -= self.first_row
        x = self.x + 2 * PADDING + HOTBAR_SIZE * STEP + column * RECIPE_WIDTH
        return x, self.y + self.height - PADDING - 40 - (row + 1) * RECIPE_HEIGHT

    def get_chest_position(self, index: int) -> tuple[int, int]:
        """The first slots are at the top."""
        if self.furnace is not None:
            column, row = FURNACE_SLOTS[index]
            x = self.x + 2 * PADDING + HOTBAR_SIZE * STEP + column * STEP
            return x, self.y + self.height - PADDING - 60 - (row + 1) * STEP
        row, column = divmod(index, CHEST_COLUMNS)
        x = self.x + 2 * PADDING + HOTBAR_SIZE * STEP + column * STEP
        return x, self.y + self.height - PADDING - 40 - (row + 1) * STEP

    def find_chest_slot(self, x: int, y: int) -> int | None:
        for i in range(len(self.chest or ())):
            left, bottom = self.get_chest_position(i)
            if left <= x < left + SLOT_SIZE and bottom <= y < bottom + SLOT_SIZE:
                return i
        return None

    def find_slot(self, x: int, y: int) -> int | None:
        for i in range(len(self.inventory.slots)):
            left, bottom = self.get_slot_position(i)
            if left <= x < left + SLOT_SIZE and bottom <= y < bottom + SLOT_SIZE:
                return i
        return None

    def find_recipe(self, x: int, y: int) -> int | None:
        for i in self.get_visible_recipes():
            left, bottom = self.get_recipe_position(i)
            if (
                left <= x < left + RECIPE_WIDTH - 8
                and bottom <= y < bottom + RECIPE_HEIGHT - 4
            ):
                return i
        return None

    def is_outside(self, x: int, y: int) -> bool:
        is_inside = 0 <= x - self.x < self.width and 0 <= y - self.y < self.height
        return not is_inside

    # ---------------------------------------------------------------- Clicks

    def throw_held(self, count: int) -> None:
        """Puts on the ground what the cursor holds."""
        self.inventory.throw(Slot(self.held.voxel_id, count))
        self.held.count -= count
        if self.held.count == 0:
            self.held = None

    def click(self, button: int) -> None:
        """
        Left click: everything. Right click: half of a stack, or a single voxel. With Shift:
        moves the stack between the inventory and the chest.
        """
        if button in (4, 5):  # Wheel
            self.scroll(1 if button == 5 else -1)
            return
        if self.is_waiting or button not in (1, 3):
            return
        position = self.game.cursor.get_position()
        if self.held and self.is_outside(*position):
            self.throw_held(1 if button == 3 else self.held.count)
            return
        is_quick = bool(key.get_mods() & KMOD_SHIFT) and self.held is None
        slot = self.find_slot(*position)
        if slot is not None:
            slots = self.inventory.slots
            if is_quick and self.chest is not None and slots[slot]:
                self.held, slots[slot] = slots[slot], None
                self.is_storing = True  # What doesn't fit comes back
                self.send_click(None)
            else:
                slots[slot], self.held = click_stack(slots[slot], self.held, button == 3)
            return
        if self.chest is not None:
            slot = self.find_chest_slot(*position)
            if slot is not None:
                self.is_storing = is_quick
                self.send_click(slot, button == 3 and not is_quick)
            return
        recipe = self.find_recipe(*position)
        if recipe is not None and button == 1:
            if self.inventory.craft(RECIPES[recipe]):
                self.game.mixer.play("put", volume=0.5)

    # ---------------------------------------------------------------- Rendering

    def render(self) -> None:
        hud = self.hud
        shade = vec4(0, 0, 0, 0.45)
        self.game.shader.render_2d_quad(0, 0, hud.width, hud.height, shade)
        hud.render_panel(self.x, self.y, self.width, self.height)
        hud.render_panel(self.x, self.y, self.width, self.height)  # Darker

        title_y = self.y + self.height - PADDING - 22
        right_title = "Crafting"
        if self.chest is not None:
            right_title = "Large chest" if len(self.chest) > 27 else "Chest"
            if self.furnace is not None:
                right_title = "Furnace"
                self.render_furnace()
        titles = (("Inventory", 0), (right_title, HOTBAR_SIZE * STEP + PADDING))
        for title, offset in titles:
            img = self.game.textures.get_text(title, 34)
            hud.render_image(self.x + PADDING + offset, title_y, img)

        cursor = self.game.cursor.get_position()
        # Name displayed next to the cursor
        hovered = self.render_slots(
            self.inventory.slots, self.get_slot_position, self.find_slot(*cursor)
        )
        if self.chest is not None:
            in_chest = self.render_slots(
                self.chest, self.get_chest_position, self.find_chest_slot(*cursor)
            )
            hovered = hovered or in_chest
        else:
            selected = self.find_recipe(*cursor)
            for i in self.get_visible_recipes():
                self.render_recipe(i, RECIPES[i], i == selected)
            self.render_scroll_bar()
            if selected is not None:
                hovered = RECIPES[selected][0][0]

        x, y = cursor
        if self.held:
            hud.render_item(x - SLOT_SIZE // 2, y - SLOT_SIZE // 2, self.held)
        elif hovered:
            hud.render_text(x, y + 14, get_name(hovered), 26)
        self.game.cursor.render()

    def render_slots(
        self, slots: list, get_position: Callable, selected: int | None
    ) -> int | None:
        """Renders slots. Returns the id of what is in the selected one."""
        for i, slot in enumerate(slots):
            self.hud.render_slot(*get_position(i), slot)
        if selected is None:
            return None
        light = vec4(1, 1, 1, 0.2)
        x, y = get_position(selected)
        self.game.shader.render_2d_quad(x, y, SLOT_SIZE, SLOT_SIZE, light)
        return slots[selected].voxel_id if slots[selected] else None

    def render_furnace(self) -> None:
        """The fire goes down with the fuel, and the arrow follows the item."""
        fire, progress = self.furnace
        x, y = self.get_chest_position(1)
        self.render_progress(self.flames, x + 10, y + STEP + 10, fire, True)
        x, y = self.get_chest_position(2)
        self.render_progress(self.arrows, x - 100, y + 10, progress, False)

    def render_progress(
        self, images: tuple, x: int, y: int, progress: float, is_vertical: bool
    ) -> None:
        """Renders a dark image, with a part of the bright one over it."""
        dark, bright = images
        self.hud.render_image(x, y, dark)
        part = Rect(0, 0, bright.get_width(), bright.get_height())
        if is_vertical:
            part.height = round(part.height * progress)
            part.bottom = bright.get_height()
        else:
            part.width = round(part.width * progress)
        if part.width and part.height:
            # There are only a few different ones: they are kept, and not drawn each time
            key = is_vertical, part.width, part.height
            if key not in self.parts:
                self.parts[key] = self.game.textures.create_image(bright.subsurface(part))
            self.hud.render_image(x, y, self.parts[key])

    def render_scroll_bar(self) -> None:
        rows = -(-len(RECIPES) // RECIPE_COLUMNS)
        height = RECIPE_ROWS * RECIPE_HEIGHT - 4
        x = self.x + self.width - PADDING
        top = self.y + self.height - PADDING - 40
        quad = self.game.shader.render_2d_quad
        quad(x, top - height, 6, height, vec4(0, 0, 0, 0.4))
        size = height * RECIPE_ROWS / rows
        start = height * self.first_row / rows
        quad(x, top - start - size, 6, size, vec4(0.7, 0.72, 0.78, 0.8))

    def render_recipe(self, index: int, recipe: tuple, is_hovered: bool) -> None:
        """Renders the ingredients, then the result."""
        (result, count), ingredients = recipe
        x, y = self.get_recipe_position(index)
        is_possible = self.inventory.can_craft(recipe)
        color = vec4(0.35, 0.75, 0.35, 0.35) if is_possible else vec4(0.3, 0.3, 0.3, 0.25)
        if is_hovered:
            color.w += 0.2
        self.game.shader.render_2d_quad(
            x, y, RECIPE_WIDTH - 8, RECIPE_HEIGHT - 4, color
        )

        opacity = 1.0 if is_possible else 0.45
        for i, (id, needed) in enumerate(ingredients.items()):
            self.hud.render_item(x + 2 + i * 64, y - 3, Slot(id, needed), opacity)
        arrow = self.game.textures.get_text("=", 34)
        self.hud.render_image(x + 150, y + 12, arrow, opacity)
        self.hud.render_item(x + 186, y - 3, Slot(result, count), opacity)
