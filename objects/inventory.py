from typing import TYPE_CHECKING

from objects.items import STARTING_ITEMS, get_max_stack
from objects.texturing import Texture
from srcs.protocol import MAX_SLOTS

if TYPE_CHECKING:
    from srcs.engine import Engine

HOTBAR_SIZE = 10  # The first slots, always visible


class Slot:
    """A stack of identical voxels or items."""

    def __init__(self, voxel_id: int, count: int) -> None:
        self.voxel_id = voxel_id
        self.count = count


def add_to_slots(slots: list[Slot | None], voxel_id: int, count: int) -> int:
    """
    Adds voxels to the stacks of the same kind, then in the empty slots.

    Returns:
        int: How many didn't fit
    """
    maximum = get_max_stack(voxel_id)
    for slot in slots:
        if slot and slot.voxel_id == voxel_id and slot.count < maximum:
            added = min(count, maximum - slot.count)
            slot.count += added
            count -= added
    for i, slot in enumerate(slots):
        if count == 0:
            break
        if slot is None:
            slots[i] = Slot(voxel_id, min(count, maximum))
            count -= slots[i].count
    return count


def click_stack(slot: Slot | None, held: Slot | None, is_partial: bool) -> tuple:
    """
    Applies a click on a slot, while the cursor holds something or not. A right click is
    partial: it takes half of the stack, or puts a single voxel.

    Returns:
        tuple: The new content of the slot, and what the cursor holds now
    """
    if held is None:
        if slot and is_partial and slot.count > 1:
            held = Slot(slot.voxel_id, slot.count // 2)
            slot.count -= held.count
            return slot, held
        return None, slot
    if slot is None and is_partial:
        slot = Slot(held.voxel_id, 1)
        held.count -= 1
    elif slot and slot.voxel_id == held.voxel_id:
        space = max(get_max_stack(held.voxel_id) - slot.count, 0)
        moved = min(1 if is_partial else held.count, space)
        slot.count += moved
        held.count -= moved
    else:
        return held, slot  # Exchange
    return slot, held if held.count else None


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
        return add_to_slots(self.slots, voxel_id, count) == 0

    def receive(self, id: int, count: int) -> None:
        """From the ground. If the space was used in the meantime, the rest goes back there."""
        rest = add_to_slots(self.slots, id, count)
        if rest:
            self.throw(Slot(id, rest))

    def throw(self, stack: Slot) -> None:
        """Puts a stack on the ground, in front of us. It must already be out of the slots."""
        self.game.network.send({"type": "drop", "stack": [stack.voxel_id, stack.count]})

    def throw_selected_item(self, is_everything: bool) -> None:
        slot = self.slots[self.selected_slot]
        if slot:
            count = slot.count if is_everything else 1
            slot.count -= count
            if slot.count == 0:
                self.slots[self.selected_slot] = None
            self.throw(Slot(slot.voxel_id, count))
            self.game.player.swing()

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
