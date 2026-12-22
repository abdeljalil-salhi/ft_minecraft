"""
The worlds of the player. Each one is a file of the `saves` folder, and its name contains
all that is needed to generate it again: <name>_<seed>_v<version>.db
"""

from dataclasses import dataclass
from glob import glob
from os import makedirs, path, remove
from random import randrange
from re import fullmatch, sub
from time import time
from zlib import crc32

from settings import SAVES_DIRECTORY, SEED, WORLD_VERSION

MAX_SEED = 2**32
MAX_NAME = 24


@dataclass
class WorldFile:
    name: str
    seed: int = SEED
    version: int = WORLD_VERSION

    @property
    def file_name(self) -> str:
        return f"{self.name}_{self.seed}_v{self.version}"

    @property
    def path(self) -> str:
        return f"{SAVES_DIRECTORY}/{self.file_name}.db"

    @property
    def is_playable(self) -> bool:
        """Its voxels would be at the wrong place in a world generated differently."""
        return self.version == WORLD_VERSION

    @property
    def last_played(self) -> float:
        # SQLite writes the last changes in the second file, that is often empty
        files = [p for p in (self.path, f"{self.path}-wal") if path.exists(p)]
        dates = [path.getmtime(p) for p in files if path.getsize(p) > 0]
        return max(dates, default=time())


def parse_world(file_name: str) -> WorldFile | None:
    """Returns the world of a file name, without its extension. None if it's not one."""
    match = fullmatch(r"(.+)_(\d+)_v(\d+)", file_name)
    if not match or int(match[2]) >= MAX_SEED:
        return None
    return WorldFile(match[1], int(match[2]), int(match[3]))


def list_worlds() -> list[WorldFile]:
    """Returns all the worlds, the last played first."""
    names = (path.basename(p)[:-3] for p in glob(f"{SAVES_DIRECTORY}/*.db"))
    worlds = [world for world in map(parse_world, names) if world]
    return sorted(worlds, key=lambda world: world.last_played, reverse=True)


def parse_seed(text: str) -> int:
    """A number is used as it is, a text becomes a number, and nothing is random."""
    text = text.strip()
    if not text:
        return randrange(MAX_SEED)
    try:
        return int(text) % MAX_SEED
    except ValueError:
        return crc32(text.encode())


def create_world(name: str, seed: int) -> WorldFile:
    """Chooses a free name for a new world. Its file is created by the server."""
    makedirs(SAVES_DIRECTORY, exist_ok=True)
    # Only what is allowed in a file name, on any system
    name = " ".join(sub(r"[^\w -]", "", name).split())[:MAX_NAME].strip()
    name = name or "New world"
    names = {world.name.lower() for world in list_worlds()}
    base, number = name, 2
    while name.lower() in names:
        name = f"{base} {number}"
        number += 1
    return WorldFile(name, seed)


def get_world(name: str, seed: str = "") -> WorldFile:
    """
    Finds a world by its name or its file name. If it doesn't exist, it's a new one with
    the given seed, or the one of settings.py.
    """
    for world in list_worlds():
        if name in (world.name, world.file_name) and world.is_playable:
            return world
    return parse_world(name) or create_world(name, parse_seed(seed or str(SEED)))


def delete_world(world: WorldFile) -> None:
    for end in ("", "-wal", "-shm"):
        if path.exists(world.path + end):
            remove(world.path + end)
