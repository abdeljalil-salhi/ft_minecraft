import asyncio
from json import dumps
from os import environ
from struct import pack
from typing import TYPE_CHECKING
from warnings import catch_warnings
from zlib import compress, crc32

from numba import njit
from numpy import array, ndarray, uint8, zeros

from objects.texturing import (
    BED,
    CHEST,
    DOOR,
    FURNACE,
    FURNITURE_ROW,
    LAST_VOXEL,
    WOOL,
    WOOL_ROW,
    Texture,
)
from objects.voxels import build_voxels
from settings import CHUNK_AREA, CHUNK_SIZE, WORLD_HEIGHT
from srcs.biomes import NETHER_X
from srcs.nether import is_nether

if TYPE_CHECKING:
    from srcs.game_server import GameServer

MAX_TILES = 4000  # Kept in memory
MAX_CHUNK = 500_000  # Furthest tile that can be asked
TIMEOUT = 10.0  # In seconds


def load_colors() -> ndarray:
    """Returns the color of each voxel on the map: the average of its top texture."""
    environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    with catch_warnings(action="ignore"):
        from pygame import image, transform  # Without any window

    atlas = image.load("assets/textures.png")
    size = atlas.get_width() // 3
    colors = zeros((LAST_VOXEL + 1, 3), dtype="float64")
    for voxel_id in range(1, len(colors)):
        row, column = voxel_id, 2
        if voxel_id >= CHEST:  # All its directions have the same color
            tile = {WOOL: WOOL_ROW * 3 + 2, BED: FURNITURE_ROW * 3 + 4}
            tile |= {DOOR: FURNITURE_ROW * 3 + 3, FURNACE: FURNITURE_ROW * 3 + 11}
            first = max((id for id in tile if id <= voxel_id), default=None)
            row, column = divmod(tile.get(first, CHEST * 3 + 2), 3)
        top = atlas.subsurface((column * size, row * size, size, size))
        colors[voxel_id] = transform.average_color(top, consider_alpha=True)[:3]
    return colors


@njit(nogil=True, cache=True)
def draw_tile(column: ndarray, colors: ndarray, start: int) -> ndarray:
    """
    Draws a column of chunks seen from above, 1 pixel for each voxel.

    Args:
        column (ndarray): Voxels of the 3 chunks, from bottom to top
        colors (ndarray): Color of each voxel
        start (int): Look for the ground from this height. If it's inside of the ground,
                     look for some air first (for the Nether, that has a ceiling)
    """
    pixels = zeros((CHUNK_SIZE, CHUNK_SIZE, 3), dtype="uint8")
    water = Texture.WATER.value
    for z in range(CHUNK_SIZE):
        for x in range(CHUNK_SIZE):
            offset = x + CHUNK_SIZE * z
            y = start
            while y > 0 and start < WORLD_HEIGHT * CHUNK_SIZE - 1:
                if column[offset + CHUNK_AREA * y] == 0:
                    break
                y -= 1
            while y > 0 and column[offset + CHUNK_AREA * y] == 0:
                y -= 1
            voxel_id = column[offset + CHUNK_AREA * y]

            # The higher it is, the lighter it is. For the water: the depth
            light = 0.55 + 0.6 * y / 100
            if voxel_id == water:
                depth = 0
                while y > 0 and column[offset + CHUNK_AREA * y] == water:
                    y -= 1
                    depth += 1
                light = max(1.05 - 0.05 * depth, 0.45)
            for i in range(3):
                pixels[z, x, i] = min(int(colors[voxel_id, i] * light), 255)
    return pixels


def encode_png(pixels: ndarray) -> bytes:
    """Writes an image in the PNG format, that is quite simple without its options."""

    def block(name: bytes, data: bytes) -> bytes:
        return pack(">I", len(data)) + name + data + pack(">I", crc32(name + data))

    height, width, _ = pixels.shape
    # Each line starts with a 0: no filter
    lines = b"".join(b"\0" + line.tobytes() for line in pixels)
    return (
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + block(b"IDAT", compress(lines))
        + block(b"IEND", b"")
    )


class WebMap:
    """
    A small website showing the world and the players in real time.

        /               The page: assets/map.html
        /state          The players and the monsters
        /tile/<x>/<z>   Image of a column of chunks
    """

    def __init__(self, server: "GameServer") -> None:
        self.server = server
        self.colors = load_colors()
        self.tiles: dict[tuple, bytes] = {}
        self.drawing = asyncio.Lock()  # A single tile at once, the game comes first

    def forget(self, position: tuple) -> None:
        """Must be called when a chunk changes."""
        self.tiles.pop((position[0], position[2]), None)

    async def run(self, host: str, port: int) -> None:
        try:
            listener = await asyncio.start_server(self.handle_client, host, port)
        except OSError as error:
            print(f"No online map: {error}", flush=True)
            return
        print(f"Online map: http://localhost:{port}", flush=True)
        async with listener:
            await listener.serve_forever()

    async def handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            request = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), TIMEOUT)
            method, path, *_ = request.split(b"\r\n")[0].decode("ascii").split(" ")
            if method != "GET":
                raise ValueError("only GET is supported")
            status, kind, body = "200 OK", *await self.get_page(path)
        except (ValueError, LookupError):
            status, kind, body = "404 Not Found", "text/plain", b"Not found"
        except (OSError, EOFError, asyncio.LimitOverrunError, asyncio.TimeoutError):
            writer.close()
            return
        head = (
            f"HTTP/1.1 {status}\r\nContent-Type: {kind}\r\n"
            f"Content-Length: {len(body)}\r\nCache-Control: no-store\r\n"
            "X-Content-Type-Options: nosniff\r\nConnection: close\r\n\r\n"
        )
        try:
            writer.write(head.encode() + body)
            await asyncio.wait_for(writer.drain(), TIMEOUT)
        except (OSError, asyncio.TimeoutError):
            pass
        finally:
            writer.close()

    async def get_page(self, path: str) -> tuple[str, bytes]:
        """Returns the type and the content of a page. Raises a ValueError if unknown."""
        path = path.split("?")[0]
        if path == "/":
            with open("assets/map.html", "rb") as file:
                return "text/html; charset=utf-8", file.read()
        if path == "/state":
            state = self.server.get_state()
            state["nether"] = NETHER_X
            return "application/json", dumps(state).encode()
        _, name, x, z = path.split("/")
        if name != "tile" or abs(int(x)) > MAX_CHUNK or abs(int(z)) > MAX_CHUNK:
            raise ValueError("unknown page")
        return "image/png", await self.get_tile(int(x), int(z))

    async def get_tile(self, x: int, z: int) -> bytes:
        if (x, z) in self.tiles:
            return self.tiles[x, z]
        async with self.drawing:
            # Copied here: the edits can change while the other thread is drawing
            edits = [
                dict(self.server.world.edits.get((x, y, z), {}))
                for y in range(WORLD_HEIGHT)
            ]
            tile = await asyncio.to_thread(self.create_tile, x, z, edits)
        if len(self.tiles) >= MAX_TILES:
            self.tiles.pop(next(iter(self.tiles)))  # The oldest one
        # If the chunk changed in the meantime, the next request will draw it again
        if edits == [
            self.server.world.edits.get((x, y, z), {}) for y in range(WORLD_HEIGHT)
        ]:
            self.tiles[x, z] = tile
        return tile

    def create_tile(self, x: int, z: int, edits: list[dict]) -> bytes:
        column = zeros(CHUNK_SIZE * CHUNK_AREA * WORLD_HEIGHT, dtype=uint8)
        size = CHUNK_SIZE * CHUNK_AREA
        for y in range(WORLD_HEIGHT):
            voxels = build_voxels((x, y, z), self.server.world.seed)
            if edits[y]:
                voxels[array(list(edits[y]))] = array(list(edits[y].values()))
            column[y * size : (y + 1) * size] = voxels
        start = 60 if is_nether(x * CHUNK_SIZE) else WORLD_HEIGHT * CHUNK_SIZE - 1
        return encode_png(draw_tile(column, self.colors, start))
