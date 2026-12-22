from typing import TYPE_CHECKING

from objects.items import STARTING_ITEMS
from objects.texturing import Texture
from srcs.protocol import MAX_SLOTS, MAX_STACK

if TYPE_CHECKING:
    from srcs.engine import Engine

HOTBAR_SIZE = 10  # The first slots, always visible


class Slot:
    """A stack of identical voxels or items."""

    def __init__(self, voxel_id: int, count: int) -> None:
        self.voxel_id = voxel_id
        self.count = count


class Inventory:
    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.player = game.player

        self.slots: list[Slot | None] = [None] * MAX_SLOTS
        for i, (id, count) in enumerate(STARTING_ITEMS):
            self.slots[i] = Slot(id, count)
        self.selected_slot = 0
        self.sent = None  # Last content sent to the server
        self.restore(game.network.saved_player)

    def restore(self, saved: dict) -> None:
        """Puts back what the player had the last time."""
        slots = saved.get("slots")
        if slots is None:
            return  # New player
        for i in range(len(self.slots)):
            slot = slots[i] if i < len(slots) else None
            self.slots[i] = Slot(*slot) if slot else None
        self.select_slot(saved.get("selected", 0))

    def send_changes(self) -> None:
        """Gives the content to the server, that saves it. Only when it changed."""
        slots = [[slot.voxel_id, slot.count] if slot else None for slot in self.slots]
        if (slots, self.selected_slot) != self.sent:
            self.sent = slots, self.selected_slot
            self.game.network.send(
                {"type": "inventory", "slots": slots, "selected": self.selected_slot}
            )

    def select_slot(self, index: int) -> None:
        """Selects a slot of the hotbar (after the last one, comes back to the first)."""
        self.selected_slot = index % HOTBAR_SIZE

    def get_selected_item(self) -> int:
        """Returns the id of the currently selected voxel or item (0 if there is none)."""
        slot = self.slots[self.selected_slot]
        return slot.voxel_id if slot else 0

    def get_selected_voxel(self) -> int:
        """Same as `get_selected_item`, but 0 if it can't be placed in the world."""
        id = self.get_selected_item()
        return id if id <= len(Texture) else 0

    def add(self, voxel_id: int, count: int = 1) -> bool:
        """
        Picks up voxels: in the stacks of the same kind, then in the empty slots.

        Returns:
            bool: False if the inventory is full (the rest is lost).
        """
        for i, slot in enumerate(self.slots):
            if slot and slot.voxel_id == voxel_id:
                added = min(count, MAX_STACK - slot.count)
                slot.count += added
                count -= added
        for i, slot in enumerate(self.slots):
            if count == 0:
                break
            if slot is None:
                self.slots[i] = Slot(voxel_id, min(count, MAX_STACK))
                count -= self.slots[i].count
        return count == 0

    def count(self, voxel_id: int) -> int:
        return sum(s.count for s in self.slots if s and s.voxel_id == voxel_id)

    def remove(self, voxel_id: int, count: int) -> bool:
        """Removes voxels, from one or several slots. Does nothing if there are less."""
        if self.count(voxel_id) < count:
            return False
        for i, slot in enumerate(self.slots):
            if slot and slot.voxel_id == voxel_id:
                removed = min(count, slot.count)
                slot.count -= removed
                count -= removed
                if slot.count == 0:
                    self.slots[i] = None
        return True

    def use_selected_item(self) -> None:
        """Removes 1 voxel from the selected stack."""
        slot = self.slots[self.selected_slot]
        slot.count -= 1
        if slot.count == 0:
            self.slots[self.selected_slot] = None

    def replace_selected_item(self, voxel_id: int) -> None:
        """Changes 1 item of the selected stack into another one."""
        self.use_selected_item()
        if self.slots[self.selected_slot] is None:
            self.slots[self.selected_slot] = Slot(voxel_id, 1)
        else:
            self.add(voxel_id)

    # ---------------------------------------------------------------- Crafting

    def can_craft(self, recipe: tuple) -> bool:
        _, ingredients = recipe
        return all(self.count(id) >= count for id, count in ingredients.items())

    def craft(self, recipe: tuple) -> bool:
        """Changes the ingredients into the result. Returns False if it's not possible."""
        if not self.can_craft(recipe):
            return False
        (result, count), ingredients = recipe
        previous = [Slot(s.voxel_id, s.count) if s else None for s in self.slots]
        for id, needed in ingredients.items():
            self.remove(id, needed)
        if not self.add(result, count):
            self.slots = previous  # No space for the result
            return False
        return True
