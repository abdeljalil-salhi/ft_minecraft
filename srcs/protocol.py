"""
The messages between the server and the clients. Each one is a JSON object on its own
line, with a "type":

Client -> server
    hello    name, version             First message
    move     position, yaw, pitch      Several times per second
    edits    voxels                    Voxels changed: [[x, y, z, voxel id], ...]
    swing                              The player moved its arm (to dig or attack)
    attack   id                        The player hit a monster
    shoot    yaw, pitch, power         An arrow. The power is between 0 and 1
    light    position                  Lights the TNT at this position
    eat      item                      Some food
    use      position                  Right click on a chest, a door, a bed...
    wake                               The player doesn't want to sleep anymore
    chest_click  slot, held, is_partial   A click on a slot (also for a furnace), with what the cursor holds. If
                                       the slot is null: puts it anywhere in the chest
    chest_close
    dig      position                  Removes a voxel: what it gives falls on the ground
    drop     stack                     Throws [voxel id, count] in front of the player
    chat     text                      A message for all the players
    pause    value                     Stops or continues the time, only when playing alone
    inventory  slots, selected         Its content: [[voxel id, count] or null, ...]

Server -> client
    welcome  id, seed, edits, player   The client is accepted: its id, the seed to generate
                                       the same world, all the edits, and what it had last time (see `ServerPlayer.to_dict`)
    refused  reason
    edits    voxels                    Voxels changed by someone
    state    players, monsters, arrows, tnt, drops, time, bad_weather, chests
                                       Several times per second (see `game_server.py`)
    event    name, id, position        Something that is seen or heard: swing, hurt...
    respawn  position                  The player died. The position is null without any bed
    sleep    value                     The player falls asleep, or wakes up
    chest    slots, furnace            Content of the open chest or furnace, null if it's
                                       destroyed. For a furnace, also the fire and the progress
    held     stack                     Answer to a chest_click: what the cursor holds now
    items    stacks                    Added to the inventory
    message  text                      To display
    teleport   position                The player went through a portal
"""

from json import dumps, loads
from math import isfinite

from objects.items import MAX_STACK, is_item

DEFAULT_PORT = 4242
UPDATES_PER_SECOND = 20
MAX_COORDINATE = 30_000_000
MAX_SLOTS = 40
MAX_CHAT = 100  # Letters in a message


def encode(message: dict) -> bytes:
    return dumps(message, separators=(",", ":")).encode() + b"\n"


def decode(line: bytes) -> dict:
    """Raises a ValueError if the line is not a valid message."""
    try:
        message = loads(line)
    except RecursionError as error:
        raise ValueError("message too deep") from error
    if not isinstance(message, dict) or not isinstance(message.get("type"), str):
        raise ValueError("not a message")
    return message


def read_number(value) -> float:
    """Never trust what comes from the network: NaN or text would break the server."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("not a number")
    if not isfinite(value) or abs(value) > MAX_COORDINATE:
        raise ValueError("number out of range")
    return float(value)


def read_position(value) -> tuple[float, float, float]:
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("not a position")
    return tuple(read_number(axis) for axis in value)


def read_slots(value) -> list:
    """Checks the content of an inventory: [[voxel id, count] or None, ...]"""
    if not isinstance(value, list) or len(value) > MAX_SLOTS:
        raise ValueError("not an inventory")
    for slot in value:
        if slot is None:
            continue
        if not isinstance(slot, list) or len(slot) != 2:
            raise ValueError("not a slot")
        voxel_id, count = slot
        if type(voxel_id) is not int or type(count) is not int:
            raise ValueError("not a slot")
        if not is_item(voxel_id) or not 1 <= count <= MAX_STACK:
            raise ValueError("impossible slot")
    return value
