"""
The messages between the server and the clients. Each one is a JSON object on its own
line, with a "type":

Client -> server
    hello    name, seed, version       First message
    move     position, yaw, pitch      Several times per second
    edits    voxels                    Voxels changed: [[x, y, z, voxel id], ...]
    swing                              The player moved its arm (to dig or attack)
    attack   id                        The player hit a monster

Server -> client
    welcome  id, edits                 The client is accepted: its id, and all the edits
    refused  reason
    edits    voxels                    Voxels changed by someone
    state    players, monsters         Several times per second (see `game_server.py`)
    event    name, id, position        Something that is seen or heard: swing, hurt...
    respawn                            The player died
"""

from json import dumps, loads
from math import isfinite

DEFAULT_PORT = 4242
UPDATES_PER_SECOND = 20
MAX_COORDINATE = 30_000_000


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
