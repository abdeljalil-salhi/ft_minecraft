from json import dumps
from typing import TYPE_CHECKING

from objects.inventory import Slot, add_to_slots, click_stack
from objects.items import FUELS, SMELTING, get_max_stack
from objects.texturing import FURNACE, is_furnace

if TYPE_CHECKING:
    from srcs.game_server import GameServer

INPUT, FUEL, OUTPUT = range(3)  # Slots of a furnace
SMELT_TIME = 8.0  # Seconds for each item
VIEW_PERIOD = 0.25  # Seconds between 2 updates of the open windows


class Furnace:
    def __init__(self, slots: list = None, fire: list = (0.0, 1.0), progress: float = 0.0):
        self.slots: list[Slot | None] = [
            Slot(*slot) if slot else None for slot in slots or [None] * 3
        ]
        self.fire, self.fire_time = fire  # Remaining seconds, and how many it had at first
        self.progress = progress  # In seconds

    def to_json(self) -> str:
        """The opposite of the constructor."""
        slots = [[slot.voxel_id, slot.count] if slot else None for slot in self.slots]
        return dumps([slots, [self.fire, self.fire_time], self.progress])

    def can_smelt(self) -> bool:
        """Checks if there is something to smelt, and enough space for the result."""
        source, result = self.slots[INPUT], self.slots[OUTPUT]
        if source is None or source.voxel_id not in SMELTING:
            return False
        return result is None or (
            result.voxel_id == SMELTING[source.voxel_id]
            and result.count < get_max_stack(result.voxel_id)
        )

    def take(self, index: int) -> int:
        """Removes 1 item from a slot. Returns its id."""
        slot = self.slots[index]
        slot.count -= 1
        if slot.count == 0:
            self.slots[index] = None
        return slot.voxel_id

    def update(self, delta_time: float) -> bool:
        """Returns True if the content of the slots changed."""
        has_changed = False
        self.fire = max(self.fire - delta_time, 0.0)
        if not self.can_smelt():
            self.progress = 0.0
            return False
        fuel = self.slots[FUEL]
        if self.fire <= 0 and fuel and fuel.voxel_id in FUELS:
            self.fire = self.fire_time = FUELS[self.take(FUEL)] * SMELT_TIME
            has_changed = True
        if self.fire <= 0:
            self.progress = max(self.progress - 2 * delta_time, 0.0)  # It cools down
            return has_changed
        self.progress += delta_time
        if self.progress >= SMELT_TIME:
            self.progress = 0.0
            result = SMELTING[self.take(INPUT)]
            if self.slots[OUTPUT]:
                self.slots[OUTPUT].count += 1
            else:
                self.slots[OUTPUT] = Slot(result, 1)
            has_changed = True
        return has_changed


class Furnaces:
    """All the furnaces of the world. They continue when the players are far away."""

    def __init__(self, server: "GameServer") -> None:
        self.server = server
        self.world = server.world
        self.next_view = 0.0
        self.furnaces: dict[tuple, Furnace] = {
            position: Furnace(*data)
            for position, data in self.world.save.load_contents("furnaces").items()
        }

    def get(self, position: tuple) -> Furnace:
        if position not in self.furnaces:
            self.furnaces[position] = Furnace()
        return self.furnaces[position]

    def save(self, position: tuple) -> None:
        data = self.furnaces[position].to_json()
        self.world.save.save_content("furnaces", position, data)

    def before_edit(self, position: tuple, voxel_id: int) -> None:
        """Must be called before changing a voxel. The content falls if it's destroyed."""
        if is_furnace(voxel_id) or not is_furnace(self.world.get_voxel(*position)):
            return
        furnace = self.furnaces.pop(position, None)
        if furnace:
            stacks = [(slot.voxel_id, slot.count) for slot in furnace.slots if slot]
            self.server.drops.add_in_voxel(stacks, position)
            self.world.save.delete_content("furnaces", position)

    def click(
        self, position: tuple, held: Slot | None, index: int | None, is_partial: bool
    ) -> Slot | None:
        """Same as for a chest (see `Chests.click`), but not everything can go everywhere."""
        furnace = self.get(position)
        slots = furnace.slots
        if index is None:
            for slot, accepted in ((INPUT, SMELTING), (FUEL, FUELS)):
                if held and held.count and held.voxel_id in accepted:
                    part = [slots[slot]]
                    held.count = add_to_slots(part, held.voxel_id, held.count)
                    slots[slot] = part[0]
        elif index == OUTPUT:
            result = slots[OUTPUT]
            if result and held is None:
                slots[OUTPUT], held = click_stack(result, None, is_partial)
            elif result and held.voxel_id == result.voxel_id:
                moved = min(result.count, get_max_stack(held.voxel_id) - held.count)
                held.count += moved
                result.count -= moved
                if result.count == 0:
                    slots[OUTPUT] = None
        elif held is None or held.voxel_id in (SMELTING if index == INPUT else FUELS):
            slots[index], held = click_stack(slots[index], held, is_partial)
        self.save(position)
        return held

    def update(self, delta_time: float, now: float) -> None:
        for position, furnace in list(self.furnaces.items()):
            if furnace.fire <= 0 and not furnace.can_smelt():
                furnace.progress = 0.0
                continue
            was_lit = furnace.fire > 0
            has_changed = furnace.update(delta_time)
            is_lit = furnace.fire > 0
            if has_changed or was_lit != is_lit:
                self.save(position)
            if was_lit != is_lit:
                voxel_id = self.world.get_voxel(*position)
                if is_furnace(voxel_id):
                    base = voxel_id - (voxel_id - FURNACE) % 2
                    self.server.edit_voxels([[*position, base + is_lit]])
        if now >= self.next_view:
            self.next_view = now + VIEW_PERIOD
            for player in self.server.players.values():
                if player.chest in self.furnaces:
                    self.server.chests.send_content(player)

    def get_state(self, position: tuple) -> list:
        """The remaining fire and the progress of the item, between 0 and 1."""
        furnace = self.get(position)
        fire = furnace.fire / furnace.fire_time
        return [round(fire, 3), round(furnace.progress / SMELT_TIME, 3)]
