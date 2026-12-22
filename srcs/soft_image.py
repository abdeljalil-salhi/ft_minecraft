from math import ceil
from typing import TYPE_CHECKING

from moderngl import BLEND, DEPTH_TEST, LINEAR, TRIANGLES, Framebuffer

from settings import FAR, NEAR

if TYPE_CHECKING:
    from srcs.renderer import Renderer

# Texture units, only used during the effects
PHOTO_UNIT, SOFT_UNIT, GLOW_UNIT = 13, 14, 15

# The distance is blurry: sharp until the first number, in voxels, and as blurry as possible
# after the second one
BLUR_DISTANCES = (60.0, 350.0)
BLUR_SIZE = 0.003  # Compared to the height of the screen
GLOW_SIZE = 0.04
GLOW = 0.16  # Light around what is bright
WARMTH = (1.18, 1.13, 1.08)  # Red, green, blue: also a bit lighter

# The blurry images don't need all the pixels: 1 out of 2 and 1 out of 8 on each axis
SOFT_SCALE, GLOW_SCALE = 2, 8


class SoftImage:
    """
    Makes the image of the world softer, like the background of the menu (see
    tools/make_panorama.py), but on the GPU:
        1. The image is copied, because a shader can't read the texture that it changes
        2. A small copy with only what is far, blurred
        3. A smaller copy with only what is bright, blurred a lot
        4. Everything is mixed

    A blur is done on the lines, then on the columns: 2 x 20 pixels to read instead of 20 x 20.
    """

    def __init__(self, renderer: "Renderer", size: tuple, corners) -> None:
        self.context = renderer.context
        self.target = renderer.color_framebuffer
        self.height = size[1]
        shader = renderer.shader

        self.photo = self.create_framebuffer(size, 1, "f1")
        # 2 of each: the blur goes from one to the other, then comes back
        self.soft = [self.create_framebuffer(size, SOFT_SCALE, "f2") for _ in range(2)]
        self.glow = [self.create_framebuffer(size, GLOW_SCALE, "f2") for _ in range(2)]

        self.far_vao = renderer.create_screen_vao(shader.soft_far, corners)
        self.bright_vao = renderer.create_screen_vao(shader.soft_bright, corners)
        self.blur_vao = renderer.create_screen_vao(shader.soft_blur, corners)
        self.mix_vao = renderer.create_screen_vao(shader.soft_mix, corners)

    def set_uniforms_on_init(self, shader, depth_unit: int) -> None:
        for program in (shader.soft_far, shader.soft_mix):
            program["unit_depth"] = depth_unit
            program["near"], program["far"] = NEAR, FAR
            program["blur_distances"] = BLUR_DISTANCES
        for program in (shader.soft_far, shader.soft_bright, shader.soft_mix):
            program["unit_photo"] = PHOTO_UNIT
        shader.soft_mix["unit_soft"] = SOFT_UNIT
        shader.soft_mix["unit_glow"] = GLOW_UNIT
        shader.soft_mix["glow_strength"] = GLOW
        shader.soft_mix["warmth"] = WARMTH
        self.blur_shader = shader.soft_blur

    def create_framebuffer(self, size: tuple, scale: int, dtype: str) -> Framebuffer:
        size = tuple(max(side // scale, 1) for side in size)
        texture = self.context.texture(size, 4, dtype=dtype)
        texture.filter = (LINEAR, LINEAR)
        texture.repeat_x = texture.repeat_y = False
        return self.context.framebuffer([texture])

    def blur(self, images: list[Framebuffer], unit: int, size: float) -> None:
        """Blurs the first image. `size` is in pixels of this image."""
        self.blur_shader["unit_image"] = unit
        self.blur_shader["size"] = size
        self.blur_shader["reach"] = ceil(2.5 * size)
        for source, target, direction in ((0, 1, (1, 0)), (1, 0, (0, 1))):
            images[source].color_attachments[0].use(location=unit)
            self.blur_shader["direction"] = direction
            images[target].use()
            self.blur_vao.render(TRIANGLES)

    def render(self) -> None:
        self.context.disable(DEPTH_TEST | BLEND)
        self.context.copy_framebuffer(self.photo, self.target)
        self.photo.color_attachments[0].use(location=PHOTO_UNIT)

        self.soft[0].use()
        self.far_vao.render(TRIANGLES)
        self.blur(self.soft, SOFT_UNIT, BLUR_SIZE * self.height / SOFT_SCALE)
        self.glow[0].use()
        self.bright_vao.render(TRIANGLES)
        self.blur(self.glow, GLOW_UNIT, GLOW_SIZE * self.height / GLOW_SCALE)

        self.soft[0].color_attachments[0].use(location=SOFT_UNIT)
        self.glow[0].color_attachments[0].use(location=GLOW_UNIT)
        self.target.use()
        self.mix_vao.render(TRIANGLES)
        self.context.enable(DEPTH_TEST | BLEND)
