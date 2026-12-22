from math import floor
from typing import TYPE_CHECKING

from glm import vec2, vec3
from moderngl import CULL_FACE, NEAREST, TRIANGLES
from numpy import argmax, empty, ndarray, zeros

from settings import CHUNK_SIZE, WORLD_HEIGHT
from srcs.nether import is_nether
from srcs.weather import NOTHING, RAIN, get_precipitations

if TYPE_CHECKING:
    from srcs.engine import Engine

AREA = 28  # Side of the square around the player where the drops are, in voxels
HEIGHT = 20
DROPS = 4500
MAP_SIZE = 48  # Side of the square whose ground is known. It has to contain the other one
MAP_STEP = 8  # The map only moves by this distance, to not be computed all the time
MAP_UNIT = 12  # Texture unit
MAP_PERIOD = 0.5  # Seconds between 2 updates when the voxels change
CHANGE_TIME = 8.0  # Seconds to go from a weather to the other
ROOF_VOLUME = 0.35  # Of the sound of the rain, under a roof


class Rain:
    """
    What falls from the sky. The GPU places all the drops: each one falls again and again
    in the same column. It only needs a map with the height of the ground and what falls, to
    hide the drops that would be under a roof.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.is_bad = False  # Decided by the server
        self.strength = 0.0  # From 0 to 1, changes slowly
        self.kind = NOTHING  # What falls on the player
        self.is_under_roof = False

        self.shader = game.shader.rain
        # No vertex: they only depend on their number
        self.vao = game.context.vertex_array(self.shader, [])
        self.map = game.context.texture((MAP_SIZE, MAP_SIZE), 2, dtype="f4")
        self.map.filter = (NEAREST, NEAREST)
        self.origin: tuple = None  # Position of the first corner of the map
        self.version = -1  # Of the world, when the map was made
        self.next_map = 0.0
        self.shader["ground"] = MAP_UNIT
        self.shader["area"] = AREA
        self.shader["height"] = HEIGHT

    def update(self) -> None:
        delta_time = min(self.game.delta_time * 0.001, 0.1)
        change = delta_time / CHANGE_TIME
        target = float(self.is_bad)
        self.strength += min(max(target - self.strength, -change), change)
        if self.strength > 0:
            self.update_map()
        # In a dry biome, there are only some clouds
        sky = self.game.scene.sky
        darkness = self.strength * (0.35 if self.kind == NOTHING else 1.0)
        sky.bad_weather += (darkness - sky.bad_weather) * min(2 * delta_time, 1)

    @property
    def volume(self) -> float:
        """Of the sound: the snow is silent."""
        if self.kind != RAIN:
            return 0.0
        return self.strength * (ROOF_VOLUME if self.is_under_roof else 1.0)

    # ---------------------------------------------------------------- Map

    def update_map(self) -> None:
        x, y, z = (floor(axis) for axis in self.game.player.eye)
        origin = tuple((axis - MAP_SIZE // 2) // MAP_STEP * MAP_STEP for axis in (x, z))
        version = self.game.scene.world.version
        if origin != self.origin:
            seed = self.game.network.seed
            self.kinds = get_precipitations(seed, *origin, MAP_SIZE)
        elif version == self.version or self.game.time < self.next_map:
            self.find_place(x, y, z)
            return
        self.origin, self.version = origin, version
        self.next_map = self.game.time + MAP_PERIOD
        self.heights = self.get_heights()
        data = empty((MAP_SIZE, MAP_SIZE, 2), dtype="f4")
        data[..., 0], data[..., 1] = self.heights, self.kinds
        self.map.write(data)
        self.find_place(x, y, z)

    def find_place(self, x: int, y: int, z: int) -> None:
        """What is above the player?"""
        column = z - self.origin[1], x - self.origin[0]
        self.kind = NOTHING if is_nether(x) else int(self.kinds[column])
        self.is_under_roof = y < self.heights[column]

    def get_heights(self) -> ndarray:
        """Returns the height of the highest voxel of each column, as a 2D array [z, x]."""
        x0, z0 = self.origin
        # Without the voxels, there is no rain: as if the ground was very high
        heights = empty((MAP_SIZE, MAP_SIZE), dtype="f4")
        heights.fill(1000)
        for cx in range(x0 // CHUNK_SIZE, (x0 + MAP_SIZE - 1) // CHUNK_SIZE + 1):
            for cz in range(z0 // CHUNK_SIZE, (z0 + MAP_SIZE - 1) // CHUNK_SIZE + 1):
                # The part of this column of chunks that is in the map
                left, top = max(cx * CHUNK_SIZE, x0), max(cz * CHUNK_SIZE, z0)
                right = min((cx + 1) * CHUNK_SIZE, x0 + MAP_SIZE)
                bottom = min((cz + 1) * CHUNK_SIZE, z0 + MAP_SIZE)
                lx = slice(left - cx * CHUNK_SIZE, right - cx * CHUNK_SIZE)
                lz = slice(top - cz * CHUNK_SIZE, bottom - cz * CHUNK_SIZE)
                highest = self.get_column_heights(cx, cz, lx, lz)
                if highest is not None:
                    heights[top - z0 : bottom - z0, left - x0 : right - x0] = highest
        return heights

    def get_column_heights(self, cx: int, cz: int, lx: slice, lz: slice) -> ndarray | None:
        """Same thing for a column of chunks, or None if it's not generated yet."""
        chunks = [self.game.scene.world.chunks.get((cx, cy, cz)) for cy in range(WORLD_HEIGHT)]
        if any(chunk is None or chunk.voxels is None for chunk in chunks):
            return None
        result = zeros((lz.stop - lz.start, lx.stop - lx.start), dtype="f4")
        for cy, chunk in enumerate(chunks):
            voxels = chunk.voxels.reshape((CHUNK_SIZE,) * 3)[:, lz, lx] != 0
            # From the top, the first voxel that is not empty
            height = (cy + 1) * CHUNK_SIZE - argmax(voxels[::-1], axis=0)
            has_voxel = voxels.any(axis=0)
            result[has_voxel] = height[has_voxel]
        return result

    # ---------------------------------------------------------------- Rendering

    def render(self) -> None:
        if self.strength <= 0 or self.origin is None:
            return
        player, shader = self.game.player, self.shader
        eye = player.eye
        shader["matrix_projection"].write(player.matrix_projection)
        shader["matrix_view"].write(player.matrix_view)
        # Only small numbers for the GPU: it's not precise far from the center of the world
        shader["eye"].write(vec3(eye.x % AREA, eye.y % HEIGHT, eye.z % AREA))
        shader["eye_height"] = eye.y
        x, z = self.origin
        shader["map_offset"].write(vec2(eye.x - x, eye.z - z))
        shader["time"] = self.game.time % 3600
        shader["tint"].write(self.game.scene.sky.sky_tint)
        self.map.use(location=MAP_UNIT)
        self.game.context.disable(CULL_FACE)
        self.vao.render(TRIANGLES, vertices=6, instances=int(DROPS * self.strength))
        self.game.context.enable(CULL_FACE)
