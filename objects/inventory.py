from typing import TYPE_CHECKING

from objects.texturing import Texture

if TYPE_CHECKING:
    from srcs.engine import Engine

MAX_STACK = 64


class Slot:
    """A stack of identical voxels."""

    def __init__(self, voxel_id: int, count: int) -> None:
        self.voxel_id = voxel_id
        self.count = count


class Inventory:
    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.player = game.player

        self.slots: list[Slot | None] = [None] * 10
        # Some voxels to start with
        for i, texture in enumerate((Texture.OAK_PLANK, Texture.STONE, Texture.TNT)):
            self.slots[i] = Slot(texture.value, MAX_STACK)
        self.selected_slot = 0

    def select_slot(self, index: int) -> None:
        """Selects a slot in the inventory (after the last one, comes back to the first)."""
        self.selected_slot = index % len(self.slots)

    def get_selected_item(self) -> int:
        """Returns the voxel id of the currently selected item (0 if there is none)."""
        slot = self.slots[self.selected_slot]
        return slot.voxel_id if slot else 0

    def add(self, voxel_id: int) -> bool:
        """
        Picks up a voxel: in a stack of the same kind, or in the first empty slot.

        Returns:
            bool: False if the inventory is full (the voxel is lost).
        """
        for slot in self.slots:
            if slot and slot.voxel_id == voxel_id and slot.count < MAX_STACK:
                slot.count += 1
                return True
        for i, slot in enumerate(self.slots):
            if slot is None:
                self.slots[i] = Slot(voxel_id, 1)
                return True
        return False

    def use_selected_item(self) -> None:
        """Removes 1 voxel from the selected stack."""
        slot = self.slots[self.selected_slot]
        slot.count -= 1
        if slot.count == 0:
            self.slots[self.selected_slot] = None
