from random import Random
from typing import TYPE_CHECKING

from glm import dvec3, translate, vec3
from moderngl import CULL_FACE
from pygame import SRCALPHA, Surface

from meshes.cube_mesh import CubeMesh

if TYPE_CHECKING:
    from srcs.engine import Engine

PIXELS = 16
STAGES = 8


class Cracks:
    """The lines that appear on the voxel that we are digging."""

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.mesh = CubeMesh(game)
        self.images = [game.textures.create_image(image) for image in self.draw_images()]

    @staticmethod
    def draw_images() -> list[Surface]:
        """Draws the stages: each one has the lines of the previous one, and some more."""
        rng = Random(5)
        images, surface = [], Surface((PIXELS, PIXELS), SRCALPHA)
        for _ in range(STAGES):
            for _ in range(2):
                # A line that starts near the center, and turns a bit at each step
                x, y = rng.randint(5, 10), rng.randint(5, 10)
                dx, dy = rng.choice((-1, 1)), rng.choice((-1, 1))
                for _ in range(rng.randint(4, 9)):
                    if 0 <= x < PIXELS and 0 <= y < PIXELS:
                        surface.set_at((x, y), (20, 18, 16, 200))
                        # A light border below, to see the lines on the dark voxels
                        if y + 1 < PIXELS and not surface.get_at((x, y + 1)).a:
                            surface.set_at((x, y + 1), (225, 220, 210, 70))
                    if rng.random() < 0.6:
                        x += dx
                    else:
                        y += dy
            images.append(surface.copy())
        return images

    def render(self) -> None:
        handler = self.game.scene.world.voxel_handler
        if handler.dig_progress <= 0:
            return
        stage = min(int(handler.dig_progress * STAGES), STAGES - 1)
        self.images[stage].use(location=3)
        shader = self.mesh.shader
        position = dvec3(handler.dig_position) - self.game.player.eye
        shader["matrix_model"].write(translate(vec3(position)))
        shader["unit_texture"] = 3
        shader["is_plain"] = True
        self.game.context.disable(CULL_FACE)
        self.mesh.render()
        self.game.context.enable(CULL_FACE)
        shader["unit_texture"] = 0
        shader["is_plain"] = False
