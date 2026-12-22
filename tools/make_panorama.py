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
from numpy import array, clip, frombuffer, linspace, ndarray, pad, sqrt  # noqa: E402
from pygame import HIDDEN, Surface, image, surfarray, transform  # noqa: E402

from objects.menu import PANORAMA  # noqa: E402
from objects.texturing import Texture, is_plant, is_solid  # noqa: E402
from settings import FAR, NEAR  # noqa: E402
from srcs.biomes import get_column  # noqa: E402
from srcs.engine import Engine  # noqa: E402
from srcs.villages import LOTS  # noqa: E402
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
RENDER_DISTANCE = 20  # In chunks. More than in the game: it only has to be drawn once

# The distance is blurry, like in a photo: sharp until the first number, in voxels, and as
# blurry as possible after the second one
BLUR_DISTANCES = (60, 350)
BLUR_RADIUS = 3  # In pixels of the final image
FOG_DISTANCE = 15  # In chunks. Less than RENDER_DISTANCE: more fog than in the game
TIME = 0.759  # The end of the sunset, when the torches start to be visible (see srcs/daytime.py)
GLOW = 0.16  # Light around what is bright
WARMTH = (1.18, 1.13, 1.08)  # Red, green, blue: also a bit lighter
VILLAGE = (1391, -1902)  # Its center, X and Z
POSITION = (1420, 61.5, -1902)
# Direction of the camera, and what is at the top of the photo
SIDES = (
    (vec3(1, 0, 0), vec3(0, 1, 0)),
    (vec3(-1, 0, 0), vec3(0, 1, 0)),
    (vec3(0, 1, 0), vec3(0, 0, -1)),
    (vec3(0, -1, 0), vec3(0, 0, 1)),
    (vec3(0, 0, 1), vec3(0, 1, 0)),
    (vec3(0, 0, -1), vec3(0, 1, 0)),
)


def blur(pixels: ndarray, radius: int) -> ndarray:
    """
    Each pixel becomes the average of its neighbors, on a line then on a column. Doing it 3
    times is very close to a real (gaussian) blur, and much faster.
    """
    size = 2 * radius + 1
    for _ in range(3):
        for axis in (0, 1):
            borders = [(0, 0)] * pixels.ndim
            borders[axis] = (radius + 1, radius)
            # With the sums from the start, the sum of any part is a simple difference
            sums = pad(pixels, borders, mode="edge").cumsum(axis=axis, dtype="f8")
            end = sums.take(range(size, sums.shape[axis]), axis=axis)
            start = sums.take(range(sums.shape[axis] - size), axis=axis)
            pixels = ((end - start) / size).astype("f4")
    return pixels


def develop(colors: ndarray, distances: ndarray) -> ndarray:
    """Makes a photo softer. The colors are between 0 and 1."""
    near, far = BLUR_DISTANCES
    depth = clip((distances - near) / (far - near), 0, 1)[..., None]

    # Only what is far is mixed: else the close objects would leave a halo around them
    weight = depth + 0.001
    soft = blur(colors * weight, BLUR_RADIUS) / blur(weight, BLUR_RADIUS)
    colors = colors + (soft - colors) * depth

    # What is bright shines on what is around
    glow = blur(clip(colors - 0.55, 0, 1), 40)
    colors = 1 - (1 - colors) * (1 - GLOW * glow * 2)
    return clip(colors * array(WARMTH), 0, 1)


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
        renderer = self.scene.renderer
        size = PHOTO_SIZE // 2
        photo = image.frombytes(renderer.color.read(), (PHOTO_SIZE,) * 2, "RGBA")
        photo = transform.smoothscale(photo.convert(24), (size, size))
        colors = surfarray.array3d(photo).astype("f4") / 255

        # The depth is between 0 and 1: find the real distance. 1 pixel out of 2 is enough
        depth = frombuffer(renderer.depth.read(), "f4").reshape((PHOTO_SIZE,) * 2)
        depth = depth[::2, ::2].T
        z = NEAR * FAR / (FAR - depth * (FAR - NEAR))
        side = linspace(-1, 1, size) * PHOTO_SIZE / CROPPED_SIZE
        distances = z * sqrt(1 + side[:, None] ** 2 + side[None, :] ** 2)

        # Cropped after the blur, that also needs what is outside
        pixels = (develop(colors, distances) * 255).astype("u1")
        photo = surfarray.make_surface(pixels)
        photo = photo.subsurface((MARGIN // 2, MARGIN // 2, SIZE, SIZE))
        return transform.flip(photo, False, True)


def add_torches(game: Engine) -> None:
    """Along the 2 paths of the village, next to its houses, and in the meadows."""
    world, (x, z) = game.scene.world, VILLAGE
    places = [(x + d, z + side) for d in range(-32, 33, 8) for side in (-3, 3)]
    places += [(x + side, z + d) for d in range(-30, 31, 10) for side in (-3, 3)]
    places += [(x + dx + 5, z + dz) for dx, dz in LOTS]
    places += [(x + dx, z + dz) for dx in range(-41, 80, 11) for dz in range(-52, 53, 13)]
    torches = []
    for x, z in places:
        y = get_column(SEED, x, z)[0]
        above = world.get_voxel(x, y, z)
        if is_solid(world.get_voxel(x, y - 1, z)) and (above == 0 or is_plant(above)):
            torches.append([x, y, z, Texture.TORCH.value])
    world.set_voxels(torches)


def load_chunks(game: Engine) -> None:
    jobs = game.scene.world
    while jobs.positions_to_load or jobs.voxel_jobs or jobs.mesh_jobs:
        jobs.stream()
        sleep(0.002)


def main() -> None:
    world = create_world("panorama", SEED)
    game = Camera()
    game.options.render_distance = RENDER_DISTANCE
    game.options.soft_image = False  # Done by `develop`, more precisely
    game.play_alone(world)
    while not game.is_playing:
        game.update()
        sleep(0.002)  # Lets the workers work
    game.scene.voxel_marker.render = game.scene.hand.render = lambda: None
    game.scene.hud.render = lambda: None
    # It would forget the depth of the world
    game.scene.renderer.render_hand = lambda scene: None

    position = [float(axis) for axis in sys.argv[1:4]] or POSITION
    game.player.position = dvec3(*position)
    game.scene.world.stream()
    load_chunks(game)
    add_torches(game)
    game.scene.world.stream()
    load_chunks(game)
    # A side of the cube is 90 degrees: 1 on each side at a distance of 1, plus the margin
    tangent = PHOTO_SIZE / CROPPED_SIZE
    game.player.tan_x = game.player.tan_y = tangent
    game.player.frustum.update(game.player)
    game.shader.set_projection(game.player.get_projection(tangent))
    game.shader.set_render_distance(FOG_DISTANCE)
    game.scene.sky.set_time(TIME)
    game.scene.clouds.update()

    for i, side in enumerate(SIDES):
        image.save(game.take_photo(*side), PANORAMA.format(i))
    game.leave_game()
    delete_world(world)


if __name__ == "__main__":
    main()
