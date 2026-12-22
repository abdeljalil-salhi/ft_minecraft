from typing import TYPE_CHECKING

from glm import vec4
from pygame import mouse

from objects.hud import SLOT_SIZE, SLOT_SPACING
from objects.icons import CURSOR, create_icon
from objects.inventory import HOTBAR_SIZE, MAX_STACK, Slot
from objects.items import RECIPES, get_name

if TYPE_CHECKING:
    from srcs.engine import Engine

STEP = SLOT_SIZE + SLOT_SPACING
PADDING = 24
RECIPE_COLUMNS = 2
RECIPE_WIDTH = 270
RECIPE_HEIGHT = 54


class InventoryScreen:
    """
    The window with all the slots, and the crafting. While it's open, the mouse moves a
    cursor instead of the camera, but the game continues.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.hud = game.scene.hud
        self.inventory = game.inventory
        self.is_open = False
        self.held: Slot | None = None  # What the cursor is moving
        self.cursor_x = self.cursor_y = 0.0
        self.cursor_image = game.textures.create_image(create_icon(CURSOR, 2))

        self.rows = len(self.inventory.slots) // HOTBAR_SIZE
        recipe_rows = -(-len(RECIPES) // RECIPE_COLUMNS)
        self.width = HOTBAR_SIZE * STEP + RECIPE_COLUMNS * RECIPE_WIDTH + 3 * PADDING
        self.height = recipe_rows * RECIPE_HEIGHT + 2 * PADDING + 40
        self.x = (self.hud.width - self.width) // 2
        self.y = (self.hud.height - self.height) // 2 + 30

    def toggle(self) -> None:
        self.is_open = not self.is_open
        self.cursor_x, self.cursor_y = self.hud.width / 2, self.hud.height / 2
        mouse.get_rel()  # Forget the previous movement
        if not self.is_open and self.held:
            self.inventory.add(self.held.voxel_id, self.held.count)
            self.held = None

    def update(self) -> None:
        """
        Moves the cursor. Called every frame while the window is open.

        The game has its own cursor instead of the one of the system: in fullscreen, the
        screen can have another size than the image, and they would not be aligned.
        """
        dx, dy = mouse.get_rel()
        self.cursor_x = min(max(self.cursor_x + dx, 0), self.hud.width - 1)
        # The mouse goes from top to bottom, but the HUD from bottom to top
        self.cursor_y = min(max(self.cursor_y - dy, 0), self.hud.height - 1)

    # ---------------------------------------------------------------- Positions

    def get_slot_position(self, index: int) -> tuple[int, int]:
        """The hotbar is at the bottom, a bit separated from the rest."""
        row, column = divmod(index, HOTBAR_SIZE)
        y = self.y + PADDING
        if row > 0:
            y += (self.rows - row) * STEP + 16
        return self.x + PADDING + column * STEP, y

    def get_recipe_position(self, index: int) -> tuple[int, int]:
        row, column = divmod(index, RECIPE_COLUMNS)
        x = self.x + 2 * PADDING + HOTBAR_SIZE * STEP + column * RECIPE_WIDTH
        return x, self.y + self.height - PADDING - 40 - (row + 1) * RECIPE_HEIGHT

    def get_cursor(self) -> tuple[int, int]:
        """Position of the end of the arrow, in the coordinates of the HUD."""
        return int(self.cursor_x), int(self.cursor_y)

    def find_slot(self, x: int, y: int) -> int | None:
        for i in range(len(self.inventory.slots)):
            left, bottom = self.get_slot_position(i)
            if left <= x < left + SLOT_SIZE and bottom <= y < bottom + SLOT_SIZE:
                return i
        return None

    def find_recipe(self, x: int, y: int) -> int | None:
        for i in range(len(RECIPES)):
            left, bottom = self.get_recipe_position(i)
            if (
                left <= x < left + RECIPE_WIDTH - 8
                and bottom <= y < bottom + RECIPE_HEIGHT - 4
            ):
                return i
        return None

    # ---------------------------------------------------------------- Clicks

    def click(self, button: int) -> None:
        """Left click: everything. Right click: half of a stack, or a single voxel."""
        position = self.get_cursor()
        slot = self.find_slot(*position)
        if slot is not None and button in (1, 3):
            self.click_slot(slot, button == 3)
            return
        recipe = self.find_recipe(*position)
        if recipe is not None and button == 1:
            if self.inventory.craft(RECIPES[recipe]):
                self.game.mixer.play("put", volume=0.5)

    def click_slot(self, index: int, is_partial: bool) -> None:
        slots = self.inventory.slots
        slot, held = slots[index], self.held

        if held is None:
            if slot and is_partial and slot.count > 1:
                self.held = Slot(slot.voxel_id, slot.count // 2)
                slot.count -= self.held.count
            else:
                self.held, slots[index] = slot, None
        elif slot is None and is_partial:
            slots[index] = Slot(held.voxel_id, 1)
            held.count -= 1
        elif slot and slot.voxel_id == held.voxel_id:
            moved = min(1 if is_partial else held.count, MAX_STACK - slot.count)
            slot.count += moved
            held.count -= moved
        else:
            self.held, slots[index] = slot, held  # Exchange
        if self.held and self.held.count == 0:
            self.held = None

    # ---------------------------------------------------------------- Rendering

    def render(self) -> None:
        hud = self.hud
        shade = vec4(0, 0, 0, 0.45)
        self.game.shader.render_2d_quad(0, 0, hud.width, hud.height, shade)
        hud.render_panel(self.x, self.y, self.width, self.height)
        hud.render_panel(self.x, self.y, self.width, self.height)  # Darker

        title_y = self.y + self.height - PADDING - 22
        titles = (("Inventory", 0), ("Crafting", HOTBAR_SIZE * STEP + PADDING))
        for title, offset in titles:
            img = self.game.textures.get_text(title, 34)
            hud.render_image(self.x + PADDING + offset, title_y, img)

        cursor = self.get_cursor()
        hovered = None  # Name displayed next to the cursor
        for i, slot in enumerate(self.inventory.slots):
            hud.render_slot(*self.get_slot_position(i), slot)
        index = self.find_slot(*cursor)
        if index is not None:
            x, y = self.get_slot_position(index)
            light = vec4(1, 1, 1, 0.2)
            self.game.shader.render_2d_quad(x, y, SLOT_SIZE, SLOT_SIZE, light)
            slot = self.inventory.slots[index]
            hovered = slot.voxel_id if slot else None

        selected = self.find_recipe(*cursor)
        for i, recipe in enumerate(RECIPES):
            self.render_recipe(i, recipe, i == selected)
        if selected is not None:
            hovered = RECIPES[selected][0][0]

        x, y = cursor
        if self.held:
            hud.render_item(x - SLOT_SIZE // 2, y - SLOT_SIZE // 2, self.held)
        elif hovered:
            hud.render_text(x, y + 14, get_name(hovered), 26)
        # The end of the arrow is its top-left corner
        hud.render_image(x, y - self.cursor_image.height, self.cursor_image)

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
