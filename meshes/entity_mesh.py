from typing import TYPE_CHECKING

from numpy import array, concatenate, frombuffer

if TYPE_CHECKING:
    from srcs.engine import Engine

MAX_PARTS = 1500


class EntityMesh:
    """
    Draws many boxes at once (instancing): the GPU has the vertices of a single cube, and
    a list with the matrix, the texture and the color of each box.
    """

    def __init__(self, game: "Engine") -> None:
        self.context = game.context
        self.shader = game.shader.entity

        self.cube = self.context.buffer(self.get_cube())
        # 16 numbers for the matrix, 1 for the texture, 1 for the redness, 2 for the light
        self.instances = self.context.buffer(reserve=MAX_PARTS * 20 * 4, dynamic=True)
        self.vao = self.context.vertex_array(
            self.shader,
            [
                (self.cube, "3f 3f 2f", "in_position", "in_normal", "in_uv"),
                (
                    *(self.instances, "16f 1f 1f 2f /i"),
                    *("in_model", "in_texture", "in_red", "in_light"),
                ),
            ],
        )

        self.shadow_vao = self.context.vertex_array(
            game.shader.entity_shadow,
            [
                (self.cube, "3f 5x4", "in_position"),
                (self.instances, "16f 4x4 /i", "in_model"),
            ],
        )

    @staticmethod
    def get_cube():
        """A cube of size 1, centered on (0, 0, 0)."""
        vertices = []
        for axis in range(3):
            for side in (-1, 1):
                normal = [0, 0, 0]
                normal[axis] = side
                # The 2 other axes of the face. Exchanging them turns it to the outside
                u, v = [(2, 1), (0, 2), (0, 1)][axis]
                corners = [(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)]
                is_reversed = (axis == 2) != (side == 1)
                for corner in reversed(corners) if is_reversed else corners:
                    position = [0, 0, 0]
                    position[axis] = side * 0.5
                    position[u] = corner[0] - 0.5
                    position[v] = corner[1] - 0.5
                    vertices += [*position, *normal, corner[0], 1 - corner[1]]
        return array(vertices, dtype="f4")

    def draw(self, parts: list[tuple], is_shadow: bool = False) -> None:
        """Draws the boxes given by `Entity.get_parts`."""
        if not parts:
            return
        parts = parts[:MAX_PARTS]
        data = [
            concatenate((frombuffer(matrix.to_bytes(), dtype="f4"), (texture, red, *light)))
            for matrix, texture, red, light in parts
        ]
        self.instances.orphan()
        self.instances.write(array(data, dtype="f4"))
        vao = self.shadow_vao if is_shadow else self.vao
        vao.render(instances=len(parts))
