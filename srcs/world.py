from concurrent.futures import Future, ThreadPoolExecutor
from typing import TYPE_CHECKING
from glm import dvec3, vec2
from math import floor
from numpy import count_nonzero, ndarray, ones

from meshes.chunk_mesh_builder import build_chunk_mesh
from meshes.light import LIGHT_MARGIN, LIGHT_SIZE, MAX_LIGHT, changes_light
from objects.chunk import Chunk
from objects.texturing import Texture, is_plant
from objects.voxels import build_voxels
from settings import (
    CHUNK_SIZE,
    MAX_JOBS,
    MAX_UPLOADS,
    UNLOAD_MARGIN,
    WORKER_THREADS,
    WORLD_HEIGHT,
)
from srcs.torches import get_alone_torches
from srcs.voxel_handler import VoxelHandler

if TYPE_CHECKING:
    from srcs.engine import Engine

# For each side of a chunk: which slice of its surroundings (see `World.get_surroundings`)
# has to be filled, and with which slice of the neighbor on that side
SURROUNDING_SLICES = {
    -1: slice(0, LIGHT_MARGIN),
    0: slice(LIGHT_MARGIN, LIGHT_MARGIN + CHUNK_SIZE),
    1: slice(LIGHT_MARGIN + CHUNK_SIZE, LIGHT_SIZE),
}
NEIGHBOR_SLICES = {
    -1: slice(CHUNK_SIZE - LIGHT_MARGIN, CHUNK_SIZE),
    0: slice(0, CHUNK_SIZE),
    1: slice(0, LIGHT_MARGIN),
}
SIDES = (-1, 0, 1)

TORCH = Texture.TORCH.value

# Progress of the chunks (see `World.get_state`)
MISSING, GENERATING, GENERATED, MESHING, READY = range(5)


class World:
    """
    Loads the chunks around the player, and forgets the ones that are too far.

    A chunk goes through these steps:
        1. `load_chunks`   (main)    the chunk is created, without voxels
        2. `build_voxels`  (worker)  its voxels are generated
        3. `build_meshes`  (main)    its neighbors have voxels too, it can be meshed
        4. `build_chunk_mesh` (worker) its vertices are built
        5. `collect_jobs`  (main)    its vertices are sent to the GPU

    The workers never read or modify a Chunk: they get a copy of what they need, and
    return a new array. Only the main thread changes the world, so no lock is needed.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.chunks: dict[tuple, Chunk] = {}

        # Voxels changed by the players: {chunk position: {voxel index: voxel id}}
        # They are applied again each time a chunk is generated
        self.edits: dict[tuple, dict[int, int]] = game.network.edits

        self.workers = ThreadPoolExecutor(WORKER_THREADS)
        self.voxel_jobs: dict[tuple, Future] = {}
        self.mesh_jobs: dict[tuple, tuple[Future, int]] = {}  # With the chunk's version

        self.center: tuple = None  # Chunk column where the player is
        self.positions_to_load: list[tuple] = []  # Closest at the end
        self.positions_to_mesh: list[tuple] = []  # Closest at the start

        self.version = 0  # Changes each time a mesh does, to update the shadows
        self.visible_chunks: list[Chunk] = []  # Updated at each frame
        self.triangles = 0  # Drawn in the last frame

        self.voxel_handler = VoxelHandler(self)
        self.set_render_distance(game.options.render_distance)

    def set_render_distance(self, distance: int) -> None:
        """In chunks: how far they are visible around the player."""
        self.render_distance = distance
        self.center = None  # What to load must be computed again
        self.update_center()

    def get_state(self, x: int, z: int) -> int:
        """
        Returns the progress of a column of chunks, for the loading screen: the one of its
        least advanced chunk. See the steps above.
        """
        state = READY
        for y in range(WORLD_HEIGHT):
            position = (x, y, z)
            chunk = self.chunks.get(position)
            if chunk is None:
                return MISSING
            if chunk.voxels is None:
                state = min(state, GENERATING)
            elif chunk.needs_mesh:
                state = min(state, GENERATED)
            elif position in self.mesh_jobs:
                state = min(state, MESHING)
        return state

    def update(self) -> None:
        self.stream()
        self.voxel_handler.update()

    def stream(self) -> None:
        self.collect_jobs()
        self.update_center()
        self.build_meshes()
        self.load_chunks()

    def distance(self, position: tuple) -> int:
        """Squared horizontal distance to the player, in chunks."""
        return (position[0] - self.center[0]) ** 2 + (position[2] - self.center[1]) ** 2

    def update_center(self) -> None:
        """When the player enters another chunk, updates what to load and unload."""
        player = self.game.player.position
        center = (floor(player.x / CHUNK_SIZE), floor(player.z / CHUNK_SIZE))
        if center == self.center:
            return
        self.center = center

        unload_distance = self.render_distance + UNLOAD_MARGIN
        for position in list(self.chunks):
            if self.distance(position) > unload_distance**2:
                self.unload_chunk(position)

        # A bit more than visible: a chunk needs all its neighbors to be meshed
        radius = self.render_distance + 2
        self.positions_to_load = [
            (center[0] + x, y, center[1] + z)
            for x in range(-radius, radius + 1)
            for z in range(-radius, radius + 1)
            for y in range(WORLD_HEIGHT)
            if x * x + z * z <= radius * radius
            and (center[0] + x, y, center[1] + z) not in self.chunks
        ]
        self.positions_to_load.sort(key=self.distance, reverse=True)
        self.update_positions_to_mesh()

    def update_positions_to_mesh(self) -> None:
        self.positions_to_mesh = [
            position
            for position, chunk in self.chunks.items()
            if chunk.needs_mesh and self.distance(position) <= self.render_distance**2
        ]
        self.positions_to_mesh.sort(key=self.distance)

    def load_chunks(self) -> None:
        """Asks the workers to generate the closest missing chunks."""
        while (
            self.positions_to_load
            and len(self.voxel_jobs) + len(self.mesh_jobs) < MAX_JOBS
        ):
            position = self.positions_to_load.pop()
            self.chunks[position] = Chunk(self, position)
            self.voxel_jobs[position] = self.workers.submit(
                build_voxels, position, self.game.network.seed
            )

    def unload_chunk(self, position: tuple) -> None:
        self.chunks.pop(position).release()
        # The jobs still running for this chunk are useless now
        for jobs in (self.voxel_jobs, self.mesh_jobs):
            jobs.pop(position, None)

    def build_meshes(self) -> None:
        """Asks the workers to mesh the closest chunks whose neighbors are generated."""
        waiting = []
        for position in self.positions_to_mesh:
            if len(self.mesh_jobs) >= MAX_JOBS or not self.has_neighbors(position):
                waiting.append(position)
                continue

            chunk = self.chunks[position]
            chunk.needs_mesh = False
            if not chunk.is_empty:
                job = self.workers.submit(
                    build_chunk_mesh, self.get_surroundings(position)
                )
                self.mesh_jobs[position] = (job, chunk.version)
        self.positions_to_mesh = waiting

    def collect_jobs(self) -> None:
        """Gets the results of the jobs that are done."""
        for position, job in list(self.voxel_jobs.items()):
            if not job.done():
                continue
            del self.voxel_jobs[position]

            chunk = self.chunks[position]
            chunk.voxels = job.result()
            for index, voxel_id in self.edits.get(position, {}).items():
                chunk.voxels[index] = voxel_id
            chunk.cubes = int(count_nonzero(chunk.voxels))
            chunk.is_empty = chunk.cubes == 0

            if self.distance(position) <= self.render_distance**2:
                self.positions_to_mesh.append(position)

        uploads = 0
        for position, (job, version) in list(self.mesh_jobs.items()):
            if uploads >= MAX_UPLOADS:
                break
            if not job.done():
                continue
            del self.mesh_jobs[position]

            # If the version is different, the player modified the chunk in the
            # meantime: it already has a more recent mesh
            chunk = self.chunks[position]
            if chunk.version == version:
                chunk.upload(job.result())
                self.version += 1
                uploads += 1

    def is_loaded(self, position: dvec3) -> bool:
        """Checks if the voxels under and above the given position are generated."""
        cx, cz = floor(position.x / CHUNK_SIZE), floor(position.z / CHUNK_SIZE)
        chunks = [self.chunks.get((cx, cy, cz)) for cy in range(WORLD_HEIGHT)]
        return all(chunk is not None and chunk.voxels is not None for chunk in chunks)

    def has_neighbors(self, position: tuple) -> bool:
        """
        Checks if the voxels of the chunk and of all the ones around are generated, up to
        the sky: any of them can hide it.
        """
        x, y, z = position
        for dx in SIDES:
            for dz in SIDES:
                for cy in range(max(y - 1, 0), WORLD_HEIGHT):
                    chunk = self.chunks.get((x + dx, cy, z + dz))
                    if chunk is None or chunk.voxels is None:
                        return False
        return True

    def get_surroundings(self, position: tuple) -> ndarray:
        """
        Copies the voxels of a chunk in a 3D array [y, z, x], with everything that can
        change its light: LIGHT_MARGIN voxels on each side, and everything above it.
        """
        x, y, z = position
        above = (WORLD_HEIGHT - y) * CHUNK_SIZE  # From the bottom of the chunk
        # Filled with 1 (solid): what is missing, like under the world, hides the faces
        shape = (LIGHT_MARGIN + above + 1, LIGHT_SIZE, LIGHT_SIZE)
        surroundings = ones(shape, dtype="uint8")
        surroundings[-1] = 0  # Only air above the world

        for cy in range(max(y - 1, 0), WORLD_HEIGHT):
            if cy < y:
                vertical, source = SURROUNDING_SLICES[-1], NEIGHBOR_SLICES[-1]
            else:
                start = LIGHT_MARGIN + (cy - y) * CHUNK_SIZE
                vertical, source = slice(start, start + CHUNK_SIZE), NEIGHBOR_SLICES[0]
            for dz in SIDES:
                for dx in SIDES:
                    chunk = self.chunks.get((x + dx, cy, z + dz))
                    if chunk is None or chunk.voxels is None:
                        continue
                    voxels = chunk.voxels.reshape(CHUNK_SIZE, CHUNK_SIZE, CHUNK_SIZE)
                    surroundings[
                        vertical, SURROUNDING_SLICES[dz], SURROUNDING_SLICES[dx]
                    ] = voxels[source, NEIGHBOR_SLICES[dz], NEIGHBOR_SLICES[dx]]
        return surroundings

    def set_voxel(self, voxel_world_position: tuple, voxel_id: int) -> None:
        """Changes a voxel for everyone: immediately here, then on the server."""
        self.set_own_voxels([[*voxel_world_position, voxel_id]])

    def set_own_voxels(self, voxels: list) -> None:
        """Same as `set_voxel`, for several voxels: [[x, y, z, voxel id], ...]"""
        voxels = [[int(value) for value in voxel] for voxel in voxels]
        self.set_voxels(voxels)
        self.game.network.send({"type": "edits", "voxels": voxels})

    def set_voxels(self, voxels: list) -> None:
        """
        Changes voxels ([x, y, z, voxel id]) in this world only, and updates the meshes.
        The chunks that are not loaded will get their changes when they are.
        """
        to_rebuild, to_light = set(), set()
        for wx, wy, wz, voxel_id in voxels:
            position = (wx // CHUNK_SIZE, wy // CHUNK_SIZE, wz // CHUNK_SIZE)
            lx, ly, lz = wx % CHUNK_SIZE, wy % CHUNK_SIZE, wz % CHUNK_SIZE
            index = lx + CHUNK_SIZE * lz + CHUNK_SIZE * CHUNK_SIZE * ly
            self.edits.setdefault(position, {})[index] = voxel_id

            chunk = self.chunks.get(position)
            if chunk is None or chunk.voxels is None or chunk.voxels[index] == voxel_id:
                continue
            chunk.cubes += int(voxel_id != 0) - int(chunk.voxels[index] != 0)
            if changes_light(chunk.voxels[index], voxel_id):
                # Up to LIGHT_MARGIN voxels around, and everything under: it can hide the sky
                to_light.update(
                    ((wx + dx) // CHUNK_SIZE, cy, (wz + dz) // CHUNK_SIZE)
                    for dx in (-LIGHT_MARGIN, LIGHT_MARGIN)
                    for dz in (-LIGHT_MARGIN, LIGHT_MARGIN)
                    for cy in range((wy + LIGHT_MARGIN) // CHUNK_SIZE + 1)
                )
            chunk.voxels[index] = voxel_id
            chunk.is_empty = False

            # A voxel changes the faces and the AO of the 26 voxels around it. They are
            # all in the same chunk, unless the voxel is on a border
            to_rebuild.update(
                (
                    (wx + dx) // CHUNK_SIZE,
                    (wy + dy) // CHUNK_SIZE,
                    (wz + dz) // CHUNK_SIZE,
                )
                for dx in SIDES
                for dy in SIDES
                for dz in SIDES
            )

        for position in to_rebuild:
            chunk = self.chunks.get(position)
            # The chunks not meshed yet will use the new voxels anyway
            if chunk is None or chunk.voxels is None or chunk.needs_mesh:
                continue
            chunk.version += 1
            self.version += 1
            chunk.upload(build_chunk_mesh(self.get_surroundings(position)))

        # Only the light can change in the others. It's less visible if it takes a few more
        # frames, so the workers do it, before the chunks that are further
        for position in to_light - to_rebuild:
            chunk = self.chunks.get(position)
            if chunk is None or chunk.voxels is None or chunk.needs_mesh:
                continue
            chunk.version += 1  # Forget the job that may be running
            chunk.needs_mesh = True
            if self.distance(position) <= self.render_distance**2:
                self.positions_to_mesh.insert(0, position)

    def get_voxel(self, x: int, y: int, z: int) -> int:
        """Returns the voxel at a world position (0 if it's not loaded)."""
        chunk = self.chunks.get((x // CHUNK_SIZE, y // CHUNK_SIZE, z // CHUNK_SIZE))
        if chunk is None or chunk.voxels is None:
            return 0
        lx, ly, lz = x % CHUNK_SIZE, y % CHUNK_SIZE, z % CHUNK_SIZE
        return int(chunk.voxels[lx + CHUNK_SIZE * lz + CHUNK_SIZE * CHUNK_SIZE * ly])

    def get_light(self, position: dvec3) -> vec2:
        """
        Returns the levels of light at a world position: the one of the sky, and the one of
        the voxels that shine. Both are between 0 and 1.
        """
        x, y, z = (floor(axis) for axis in position)
        chunk = self.chunks.get((x // CHUNK_SIZE, y // CHUNK_SIZE, z // CHUNK_SIZE))
        if chunk is None or chunk.light is None:
            return vec2(1, 0)  # Like in the sky
        lx, ly, lz = x % CHUNK_SIZE, y % CHUNK_SIZE, z % CHUNK_SIZE
        light = int(chunk.light[lx + CHUNK_SIZE * lz + CHUNK_SIZE * CHUNK_SIZE * ly])
        return vec2(light >> 4, light & 15) / MAX_LIGHT

    @staticmethod
    def is_inside(position: tuple) -> bool:
        """The world is endless, but not vertically."""
        return 0 <= position[1] < WORLD_HEIGHT * CHUNK_SIZE

    def remove_voxel(self, voxel_world_position: tuple) -> None:
        """Digs a voxel, and updates what is around it."""
        x, y, z = voxel_world_position

        # The server then makes the water flow in the hole
        self.set_voxel(voxel_world_position, 0)

        # A plant can't stay without ground
        above = self.get_voxel(x, y + 1, z)
        if is_plant(above) and above != TORCH:
            self.set_voxel((x, y + 1, z), 0)

        # The torches that were held by this voxel fall in the inventory
        for position in get_alone_torches(self, x, y, z):
            self.set_voxel(position, 0)
            self.game.inventory.add(TORCH, 1)

    def render(self) -> None:
        self.visible_chunks = [
            chunk
            for chunk in self.chunks.values()
            if (chunk.mesh.vao or chunk.water_mesh.vao) and chunk.is_on_frustum(chunk)
        ]
        # Closest first: the GPU skips the pixels hidden by what is already drawn
        self.visible_chunks.sort(key=lambda chunk: self.distance(chunk.position))
        self.triangles = 0
        for chunk in self.visible_chunks:
            if chunk.mesh.vao:
                self.triangles += chunk.render()

    def render_water(self) -> None:
        """
        Must be called after `render`: the water is transparent. For the same reason,
        the furthest chunks are drawn first.
        """
        for chunk in reversed(self.visible_chunks):
            if chunk.water_mesh.vao:
                self.triangles += chunk.render_water()

    def count_triangles(self) -> int:
        """Number of triangles drawn on the screen (without the shadow maps)."""
        return self.triangles

    def count_cubes(self) -> int:
        """Number of voxels in the loaded chunks, without the air."""
        return sum(chunk.cubes for chunk in self.chunks.values())

    def stop(self) -> None:
        """Stops the workers when the game is closed."""
        self.workers.shutdown(cancel_futures=True)
