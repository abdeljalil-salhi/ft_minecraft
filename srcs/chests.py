"""
The chests. The first half of this file is used by the game and by the server: which voxel
is a chest, and which ones form a large chest. The second half is what they contain, and only
the server knows it.

A chest has 12 voxel ids: 4 directions x 3 parts (alone, or the left or right half of a large
chest). The inventory only knows the first one.
"""

from json import dumps
from math import cos, sin
from random import Random
from typing import TYPE_CHECKING

from objects.inventory import Slot, add_to_slots, click_stack
from objects.items import Item
from objects.texturing import CHEST, Texture, is_chest
from srcs.protocol import MAX_SLOTS, encode, read_slots
from srcs.torches import get_alone_torches

if TYPE_CHECKING:
    from srcs.game_server import GameServer, ServerPlayer

SINGLE, LEFT, RIGHT = range(3)  # Parts, as seen by someone in front of the chest
CHEST_SIZE = 27  # Slots in each voxel: a large chest has 54

# Direction of the front (x, z), in the same order as the faces of a voxel
FRONTS = ((1, 0), (-1, 0), (0, -1), (0, 1))


def get_right(facing: int) -> tuple[int, int]:
    """Returns the direction (x, z) of the right side, for someone in front of the chest."""
    x, z = FRONTS[facing]
    return z, -x


def get_partner(world, position: tuple) -> tuple | None:
    """Returns the position of the other half of a large chest, or None."""
    x, y, z = position
    voxel_id = world.get_voxel(x, y, z)
    if not is_chest(voxel_id):
        return None
    facing, part = divmod(voxel_id - CHEST, 3)
    if part == SINGLE:
        return None
    dx, dz = get_right(facing)
    side = 1 if part == LEFT else -1
    partner = x + dx * side, y, z + dz * side
    other_part = RIGHT if part == LEFT else LEFT
    if world.get_voxel(*partner) != CHEST + facing * 3 + other_part:
        return None
    return partner


def place_chest(world, position: tuple, yaw: float) -> list:
    """
    Returns the voxels to change to place a chest: [[x, y, z, voxel id], ...]. Its front is
    turned to the player. Next to another chest with the same direction, both of them become
    a large chest.
    """
    x, y, z = position
    look_x, look_z = cos(yaw), sin(yaw)
    facing = max(range(4), key=lambda i: -FRONTS[i][0] * look_x - FRONTS[i][1] * look_z)
    single = CHEST + facing * 3
    dx, dz = get_right(facing)
    for part, other_part, side in ((RIGHT, LEFT, -1), (LEFT, RIGHT, 1)):
        other = x + dx * side, y, z + dz * side
        if world.get_voxel(*other) == single:
            return [[x, y, z, single + part], [*other, single + other_part]]
    return [[x, y, z, single]]


# ------------------------------------------------------------------ Server

# In the chests of the villages: (id, minimum, maximum, chance)
LOOT = (
    (Item.BREAD.value, 1, 4, 0.7),
    (Item.WHEAT.value, 2, 8, 0.4),
    (Item.SEEDS.value, 2, 6, 0.4),
    (Texture.SAPLING.value, 1, 3, 0.25),
    (Item.STICK.value, 2, 8, 0.4),
    (Item.COAL.value, 2, 6, 0.6),
    (Texture.TORCH.value, 2, 8, 0.5),
    (Item.ARROW.value, 4, 12, 0.35),
    (Item.IRON.value, 1, 4, 0.45),
    (Item.GOLD.value, 1, 3, 0.25),
    (Item.DIAMOND.value, 1, 2, 0.1),
    (Item.BUCKET.value, 1, 1, 0.12),
    (Item.STONE_PICKAXE.value, 1, 1, 0.2),
    (Item.IRON_PICKAXE.value, 1, 1, 0.06),
    (Item.IRON_SWORD.value, 1, 1, 0.08),
)


def create_loot(seed: int, position: tuple) -> list:
    """Returns what is in a chest that nobody has opened. Always the same for a position."""
    rng = Random(f"{seed} {position}")
    stacks = [
        Slot(id, rng.randint(low, high)) for id, low, high, chance in LOOT if rng.random() < chance
    ]
    if not stacks:
        stacks = [Slot(Item.BREAD.value, 2)]  # Never a disappointment
    slots = [None] * CHEST_SIZE
    for index, stack in zip(rng.sample(range(CHEST_SIZE), len(stacks)), stacks):
        slots[index] = stack
    return slots


def pack(slots: list) -> list:
    """From `Slot` to the format of the messages and of the save."""
    return [[slot.voxel_id, slot.count] if slot else None for slot in slots]


def unpack(slots: list) -> list:
    return [Slot(*slot) if slot else None for slot in slots]


class Chests:
    """
    What the chests contain. Each voxel has its own 27 slots, even in a large chest: when it's
    cut in 2, each half keeps what it had.

    A player never changes a chest directly. The game sends each click with what the cursor
    holds, and the server answers with what it holds after. So if 2 players take the same
    thing together, only the first one gets it.
    """

    def __init__(self, server: "GameServer") -> None:
        self.server = server
        self.world = server.world
        self.contents: dict[tuple, list] = {
            position: unpack(slots)
            for position, slots in self.world.save.load_chests().items()
        }

    def get_slots(self, position: tuple) -> list:
        """Returns the slots of 1 voxel. A chest that was never changed comes from a village."""
        if position not in self.contents:
            is_new = not self.world.is_edited(*position)
            loot = create_loot(self.world.seed, position) if is_new else [None] * CHEST_SIZE
            self.contents[position] = loot
            self.save(position)
        return self.contents[position]

    def save(self, position: tuple) -> None:
        self.world.save.save_chest(position, dumps(pack(self.contents[position])))

    def get_parts(self, position: tuple) -> list[tuple]:
        """Returns the positions that form the chest: the left half, then the right one."""
        partner = get_partner(self.world, position)
        if partner is None:
            return [position]
        is_left = (self.world.get_voxel(*position) - CHEST) % 3 == LEFT
        return [position, partner] if is_left else [partner, position]

    # ---------------------------------------------------------------- Voxels

    def before_edit(self, position: tuple, voxel_id: int) -> list:
        """
        Must be called before changing a voxel.

        Returns:
            list: Other voxels to change after it: the other half of a large chest
        """
        if not is_chest(self.world.get_voxel(*position)):
            if is_chest(voxel_id):
                self.contents[position] = [None] * CHEST_SIZE
                self.save(position)
            return []
        if is_chest(voxel_id):
            self.get_slots(position)  # What it contains must be known before the edit
            return []

        partner = get_partner(self.world, position)
        self.contents.pop(position, None)
        self.world.save.delete_chest(position)
        if partner is None:
            return []
        self.get_slots(partner)
        other_id = self.world.get_voxel(*partner)
        return [[*partner, other_id - (other_id - CHEST) % 3]]

    def dig(self, player: "ServerPlayer", position: tuple) -> None:
        """Gives the chest to the player with all it contains, if there is enough space."""
        if not is_chest(self.world.get_voxel(*position)):
            return
        stacks = [slot for slot in self.get_slots(position) if slot] + [Slot(CHEST, 1)]
        slots = unpack(player.slots or [None] * MAX_SLOTS)
        if any(add_to_slots(slots, stack.voxel_id, stack.count) for stack in stacks):
            text = "Not enough space in the inventory for what the chest contains"
            self.server.send(player, encode({"type": "message", "text": text}))
            return
        self.server.edit_voxels([[*position, 0]])
        torches = get_alone_torches(self.world, *position)
        self.server.edit_voxels([[*torch, 0] for torch in torches])
        stacks += [Slot(Texture.TORCH.value, 1) for _ in torches]
        player.slots = pack(slots)  # Until the game sends it
        self.server.send(player, encode({"type": "items", "stacks": pack(stacks)}))

    # ---------------------------------------------------------------- Players

    def open(self, player: "ServerPlayer", position: tuple) -> None:
        if is_chest(self.world.get_voxel(*position)):
            player.chest = position
            self.send_content(player)
            self.server.send_event("chest_open", player.id, player.position)

    def close(self, player: "ServerPlayer") -> None:
        if player.chest:
            player.chest = None
            self.server.send_event("chest_close", player.id, player.position)

    def click(self, player: "ServerPlayer", message: dict) -> None:
        """`slot` is None to put what is held anywhere in the chest."""
        (held,) = unpack(read_slots([message.get("held")]))
        index, is_partial = message.get("slot"), message.get("is_partial") is True
        if player.chest:
            parts = self.get_parts(player.chest)
            slots = [slot for part in parts for slot in self.get_slots(part)]
            if index is None:
                if held:
                    held.count = add_to_slots(slots, held.voxel_id, held.count)
            elif type(index) is int and 0 <= index < len(slots):
                slots[index], held = click_stack(slots[index], held, is_partial)
            else:
                raise ValueError("unknown slot")
            for i, part in enumerate(parts):
                self.contents[part] = slots[i * CHEST_SIZE : (i + 1) * CHEST_SIZE]
                self.save(part)
            self.update_viewers()
        # Always answer: the game waits for it
        held = held if held and held.count else None
        self.server.send(player, encode({"type": "held", "stack": pack([held])[0]}))

    def update_viewers(self) -> None:
        """Must be called when a chest changes: other players may be looking inside."""
        for player in self.server.players.values():
            if player.chest:
                self.send_content(player)

    def send_content(self, player: "ServerPlayer") -> None:
        """Sends None if the chest doesn't exist anymore."""
        slots = None
        if is_chest(self.world.get_voxel(*player.chest)):
            parts = self.get_parts(player.chest)
            slots = pack([slot for part in parts for slot in self.get_slots(part)])
        else:
            player.chest = None
        self.server.send(player, encode({"type": "chest", "slots": slots}))
