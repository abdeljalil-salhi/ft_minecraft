from math import hypot, pi
from typing import TYPE_CHECKING

from glm import dvec3, mat4, rotate, scale, translate, vec2, vec3
from numpy import array, zeros

from meshes.model_mesh import BOX_ROWS, CHEST_BOXES, CHEST_LIDS, LID_ROWS
from objects.texturing import CHEST, is_chest
from srcs.chests import LEFT, SINGLE

if TYPE_CHECKING:
    from srcs.engine import Engine

MAX_OPEN = 16  # Voxels, also in shaders/chunk.vert
OPEN_ANGLE = 1.35  # In radians
OPEN_TIME = 0.35  # Seconds
VISIBLE_DISTANCE = 80.0

# Angle that turns +Z to the front of the chest, for +X, -X, -Z and +Z
TURNS = (pi / 2, -pi / 2, pi, 0.0)
PIXEL = 1 / 16
ROW = 14 / 16 * PIXEL  # The images of 16 pixels are on a chest of 14 pixels


class ChestLids:
    """
    The chests that are open. A chest is normally a part of the mesh of its chunk, that can't
    move. While it's open, the shader of the chunks hides it, and it's drawn here: a box,
    and a lid that turns.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.open: set[tuple] = set()  # Given by the server
        self.progress: dict[tuple, float] = {}  # 0 = closed, 1 = open

    def receive(self, positions: list) -> None:
        self.open = {tuple(position) for position in positions}

    def update(self) -> None:
        change = min(self.game.delta_time * 0.001, 0.1) / OPEN_TIME
        eye, world = self.game.player.eye, self.game.scene.world
        progress = {}
        for position in self.open | self.progress.keys():
            value = self.progress.get(position, 0.0)
            value += change if position in self.open else -change
            if (
                value > 0
                and len(progress) < MAX_OPEN
                and hypot(*(dvec3(*position) - eye)) < VISIBLE_DISTANCE
                and is_chest(world.get_voxel(*position))
            ):
                progress[position] = min(value, 1.0)
        self.progress = progress

        # The shader of the chunks must not draw them
        hidden = zeros((MAX_OPEN, 3), dtype="f4")
        for i, position in enumerate(progress):
            hidden[i] = array(tuple(dvec3(*position) - eye))
        shader = self.game.shader.chunk
        shader["open_chests"].write(hidden.tobytes())
        shader["open_chest_count"] = len(progress)

    def render(self) -> None:
        self.game.shader.model["light_distance"] = 1.0
        world, mesh = self.game.scene.world, self.game.scene.hand.mesh
        for position, progress in self.progress.items():
            voxel_id = world.get_voxel(*position)
            if not is_chest(voxel_id):
                continue
            facing, part = divmod(voxel_id - CHEST, 3)
            light = vec2(world.get_light(dvec3(*position) + 0.5))
            # From the middle of the bottom of the voxel
            corner = vec3(dvec3(*position) - self.game.player.eye)
            matrix = translate(corner + vec3(0.5, 0, 0.5))
            matrix = rotate(matrix, TURNS[facing], vec3(0, 1, 0))
            width = 14
            if part != SINGLE:  # Touches the other half
                width = 15
                side = 0.5 if part == LEFT else -0.5
                matrix = translate(matrix, vec3(side * PIXEL, 0, 0))
            size = vec3(width / 16 * PIXEL, ROW, ROW)

            mesh.draw(CHEST_BOXES[part], self.place(matrix, size, 0, BOX_ROWS), light)
            # The lid turns around its back. It slows down at the end
            angle = OPEN_ANGLE * (1 - (1 - progress) ** 2)
            back = vec3(0, BOX_ROWS * ROW, -8 * ROW)
            matrix = rotate(translate(matrix, back), -angle, vec3(1, 0, 0))
            matrix = translate(matrix, -back)
            matrix = self.place(matrix, size, BOX_ROWS, LID_ROWS)
            mesh.draw(CHEST_LIDS[part], matrix, light)

    @staticmethod
    def place(matrix: mat4, size: vec3, bottom: int, rows: int) -> mat4:
        """The models are centered on (0, 0, 0)."""
        matrix = translate(matrix, vec3(0, (bottom + rows / 2) * size.y, 0))
        return scale(matrix, size)
