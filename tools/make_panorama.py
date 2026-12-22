"""
Creates the images of assets/panorama, the landscape behind the main menu: 6 photos taken by the game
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

# In pixels, for each side. Smaller than what the screen shows of it, it would be blurry
SIZE = 2048
# The photos are taken larger, then reduced: the edges of the voxels are smoother
CROPPED_SIZE = 2 * SIZE
# And a bit wider, then cropped: the SSAO is wrong at the borders of an image, because it
# doesn't know what is outside. It would be visible where 2 photos touch each other
MARGIN = 256
PHOTO_SIZE = CROPPED_SIZE + 2 * MARGIN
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
        super().create_window((256, 256), HIDDEN)

    def get_window_resolution(self) -> tuple[int, int]:
        """The images are not limited by the size of the window: it's never displayed."""
        return PHOTO_SIZE, PHOTO_SIZE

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
        photo = image.frombytes(pixels, (PHOTO_SIZE, PHOTO_SIZE), "RGBA").convert(24)
        photo = photo.subsurface((MARGIN, MARGIN, CROPPED_SIZE, CROPPED_SIZE))
        photo = transform.smoothscale(photo, (SIZE, SIZE))
        return transform.flip(photo, False, True)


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
    # A side of the cube is 90 degrees: 1 on each side at a distance of 1, plus the margin
    tangent = PHOTO_SIZE / CROPPED_SIZE
    game.player.tan_x = game.player.tan_y = tangent
    game.player.frustum.update(game.player)
    game.shader.set_projection(game.player.get_projection(tangent))
    game.scene.clouds.update()

    for i, side in enumerate(SIDES):
        image.save(game.take_photo(*side), PANORAMA.format(i))
    game.leave_game()
    delete_world(world)


if __name__ == "__main__":
    main()
