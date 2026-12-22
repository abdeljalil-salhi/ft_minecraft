"""
Creates assets/panorama.jpg, the landscape behind the main menu: 6 photos taken by the game
itself, one for each side of a cube around the camera.

Usage: python3 tools/make_panorama.py [x y z]
"""

import sys
from os import path
from time import sleep

sys.path.insert(0, path.join(path.dirname(__file__), ".."))
from srcs.compile_cache import set_compile_cache  # noqa: E402

set_compile_cache()

from glm import cross, dvec3, vec3  # noqa: E402
from pygame import HIDDEN, Surface, image, transform  # noqa: E402

from objects.menu import PANORAMA  # noqa: E402
from srcs.engine import Engine  # noqa: E402
from srcs.worlds import create_world, delete_world  # noqa: E402

SIZE = 768
SEED = 16
POSITION = (0, 82, 0)
# Direction of the camera, and what is at the top of the photo
SIDES = (
    (vec3(1, 0, 0), vec3(0, 1, 0)),
    (vec3(-1, 0, 0), vec3(0, 1, 0)),
    (vec3(0, 1, 0), vec3(0, 0, -1)),
    (vec3(0, -1, 0), vec3(0, 0, 1)),
    (vec3(0, 0, 1), vec3(0, 1, 0)),
    (vec3(0, 0, -1), vec3(0, 1, 0)),
)


class Camera(Engine):
    """The game in a hidden and square window, without what is drawn over the world."""

    def create_window(self) -> None:
        super().create_window((SIZE, SIZE), HIDDEN)

    def grab_mouse(self) -> None: ...

    def take_photo(self, forward: vec3, up: vec3) -> Surface:
        player = self.player
        player.forward, player.up, player.right = forward, up, cross(forward, up)
        player.update_view_matrix()
        self.shader.update()
        # The shadow maps are not updated at each frame
        for _ in range(70):
            self.scene.renderer.render(self.scene)
        pixels = self.scene.renderer.color.read()
        photo = image.frombytes(pixels, (SIZE, SIZE), "RGBA")
        return transform.flip(photo, False, True).convert(24)


def main() -> None:
    world = create_world("panorama", SEED)
    game = Camera()
    game.options.render_distance = 14
    game.play_alone(world)
    while not game.is_playing:
        game.update()
        sleep(0.002)  # Lets the workers work
    game.scene.voxel_marker.render = game.scene.hand.render = lambda: None
    game.scene.hud.render = lambda: None

    position = [float(axis) for axis in sys.argv[1:4]] or POSITION
    game.player.position = dvec3(*position)
    jobs = game.scene.world
    while jobs.positions_to_load or jobs.voxel_jobs or jobs.mesh_jobs:
        jobs.stream()
        sleep(0.002)
    # Exactly a side of the cube: 90 degrees, so 1 on each side at a distance of 1
    game.player.tan_x = game.player.tan_y = 1.0
    game.player.frustum.update(game.player)
    game.shader.set_projection(game.player.get_projection(1.0))
    game.scene.clouds.update()

    photos = Surface((6 * SIZE, SIZE))
    for i, side in enumerate(SIDES):
        photos.blit(game.take_photo(*side), (i * SIZE, 0))
    image.save(photos, PANORAMA)
    game.leave_game()
    delete_world(world)


if __name__ == "__main__":
    main()
