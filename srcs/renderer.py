from typing import TYPE_CHECKING
from math import cos, floor, radians, tan
from random import Random

from glm import dot, dvec3, inverse, lookAt, mat3, mat4, normalize, ortho, vec3
from moderngl import (
    BLEND,
    CULL_FACE,
    DEPTH_TEST,
    DST_COLOR,
    NEAREST,
    LINEAR,
    TRIANGLES,
    ZERO,
    DEFAULT_BLENDING,
)
from numpy import array

from srcs.nether import is_nether
from srcs.soft_image import SoftImage
from settings import (
    CHUNK_SIZE,
    ENTITY_SHADOW_DISTANCE,
    ENTITY_SHADOW_SIZE,
    FOV_DEGREES,
    SHADOW_DISTANCES,
    SHADOW_MAP_SIZE,
    SSAO_RADIUS,
    SSAO_SAMPLES,
)

if TYPE_CHECKING:
    from srcs.engine import Engine
    from srcs.scene import Scene

# Texture units (0 to 3 are used by srcs/textures.py)
SHADOW_UNITS = (4, 5)
COLOR_UNIT, NORMAL_UNIT, DEPTH_UNIT, SSAO_UNIT = 6, 7, 8, 9
ENTITY_UNIT = 10
ENTITY_SHADOW_UNIT = 11

# Minimum number of frames between 2 updates of each map, and minimum movement of the sun
# to do it, in degrees. A day has 360 degrees: 0.3 is 1 second of a day of 20 minutes
SHADOW_PERIODS = (4, 60)
SHADOW_ANGLES = (0.3, 1.5)

# How far behind the player the sun is when drawing the shadows
SUN_DISTANCE = 300.0


def get_lit_faces(direction: vec3) -> tuple:
    """
    For each face_id: is it turned to the sun? The others are always behind one that is, so
    the shadow maps don't need them. The last one is for the plants.
    """
    x, y, z = direction
    return y > 0, y < 0, x > 0, x < 0, z < 0, z > 0, True


class ShadowMap:
    """
    The distance between the sun and the first voxel it touches, seen from the sun. If a
    point is further than that distance, something else is hiding the sun: it's in the
    shadow.

    There are 2 maps: a precise one around the player, and a larger one for the rest.
    Drawing them takes time. They are only drawn again when the player moves, when a chunk
    changes, or when the sun has moved enough to see the difference.
    """

    def __init__(
        self, game: "Engine", distance: float, unit: int, period: int, angle: float
    ) -> None:
        self.game = game
        self.distance = distance
        self.period = period  # Minimum number of frames between 2 updates
        self.age = period
        self.min_cosine = cos(radians(angle))  # Of the movement of the sun
        self.direction: vec3 = None  # To the sun, the last time

        self.texture = game.context.depth_texture((SHADOW_MAP_SIZE, SHADOW_MAP_SIZE))
        # Reading the texture directly gives the result of the comparison (0 = shadow)
        self.texture.compare_func = "<="
        self.texture.filter = (LINEAR, LINEAR)
        self.texture.repeat_x = self.texture.repeat_y = False
        self.texture.use(location=unit)
        self.framebuffer = game.context.framebuffer(depth_attachment=self.texture)

        # The map only moves by big steps, to not be drawn again at each frame
        self.step = distance / 8
        self.center: dvec3 = None
        self.world_version = -1

        # Radius of the square, plus the radius of a chunk
        self.reach = distance + self.step + CHUNK_SIZE * 0.87

    def set_direction(self, direction: vec3) -> None:
        self.direction = vec3(direction)
        size = self.distance + self.step
        view = lookAt(direction * SUN_DISTANCE, vec3(0), vec3(0, 1, 0))
        self.matrix = ortho(-size, size, -size, size, 1, 2 * SUN_DISTANCE) * view
        self.right = vec3(view[0][0], view[1][0], view[2][0])
        self.up = vec3(view[0][1], view[1][1], view[2][1])

    def update(self) -> None:
        self.age += 1
        eye = self.game.player.eye
        center = dvec3(*(floor(axis / self.step + 0.5) * self.step for axis in eye))
        version = self.game.scene.world.version
        direction = self.game.scene.sky.light_direction
        has_sun_moved = (
            self.direction is None or dot(direction, self.direction) < self.min_cosine
        )
        if (
            center == self.center
            and version == self.world_version
            and not has_sun_moved
        ):
            return
        if self.age < self.period and self.center is not None:
            return

        self.age = 0
        self.center = center
        self.world_version = version
        if has_sun_moved:
            self.set_direction(direction)
        faces = get_lit_faces(self.direction)
        self.framebuffer.use()
        self.framebuffer.clear()
        shader = self.game.shader.shadow
        shader["matrix_light"].write(self.matrix)
        for chunk in self.game.scene.world.chunks.values():
            if chunk.mesh.vao is None:
                continue
            offset = vec3(chunk.center - center)
            if (
                abs(dot(offset, self.right)) < self.reach
                and abs(dot(offset, self.up)) < self.reach
            ):
                shader["offset"].write(offset - CHUNK_SIZE / 2)
                chunk.mesh.render_with(shader, faces)


class EntityShadowMap:
    """
    The same for the players and the monsters, that move all the time: this one is drawn
    at each frame. It's separate to not draw the chunks again too.
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.texture = game.context.depth_texture((ENTITY_SHADOW_SIZE,) * 2)
        self.texture.compare_func = "<="
        self.texture.filter = (LINEAR, LINEAR)
        self.texture.repeat_x = self.texture.repeat_y = False
        self.texture.use(location=ENTITY_SHADOW_UNIT)
        self.framebuffer = game.context.framebuffer(depth_attachment=self.texture)

        self.matrix = mat4()

    def update(self) -> None:
        # Always centered on the camera
        size = ENTITY_SHADOW_DISTANCE
        direction = self.game.scene.sky.light_direction
        view = lookAt(direction * 100, vec3(0), vec3(0, 1, 0))
        self.matrix = ortho(-size, size, -size, size, 1, 200) * view
        self.game.shader.entity_shadow["matrix_light"].write(self.matrix)
        self.framebuffer.use()
        self.framebuffer.clear()
        self.game.scene.entities.render_shadows()


class Renderer:
    """
    Draws a frame, in this order:
        1. The shadow maps, seen from the sun
        2. The chunks, in a texture instead of the screen. The normals (directions of the
           faces) and the depth are kept too, for the next step
        3. The SSAO: darkens the corners, by looking at the depth around each pixel
        4. The sky, the clouds, the water, the rain: they are not affected by the SSAO
        5. The soft image: the distance is blurry, and what is bright shines around
        6. Our own hand, over everything else
        7. A copy to the screen, with smoother edges, then the HUD
    """

    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.context = game.context
        self.shader = game.shader
        self.options = game.options

        self.shadow_maps = [
            ShadowMap(game, *parameters)
            for parameters in zip(
                SHADOW_DISTANCES, SHADOW_UNITS, SHADOW_PERIODS, SHADOW_ANGLES
            )
        ]

        self.entity_shadow_map = EntityShadowMap(game)

        size = game.get_window_resolution()
        self.color = self.create_texture(size, 4, COLOR_UNIT)
        self.color.filter = (LINEAR, LINEAR)  # Needed to find the edges
        self.normal = self.create_texture(size, 4, NORMAL_UNIT)
        self.depth = self.context.depth_texture(size)
        self.depth.compare_func = ""  # Read the depth itself, not a comparison
        self.depth.filter = (NEAREST, NEAREST)
        self.depth.use(location=DEPTH_UNIT)
        self.ssao = self.create_texture(size, 1, SSAO_UNIT)

        self.world_framebuffer = self.context.framebuffer(
            [self.color, self.normal], self.depth
        )
        # Same textures, without the normals
        self.scene_framebuffer = self.context.framebuffer([self.color], self.depth)
        # A shader can't read the depth while it's attached: needed to apply the SSAO
        self.color_framebuffer = self.context.framebuffer([self.color])
        self.ssao_framebuffer = self.context.framebuffer([self.ssao])

        # A single triangle covering the whole screen
        corners = self.context.buffer(array([-1, -1, 3, -1, -1, 3], dtype="f4"))
        self.sky_vao = self.create_screen_vao(self.shader.sky, corners)
        self.ssao_vao = self.create_screen_vao(self.shader.ssao, corners)
        self.ssao_blur_vao = self.create_screen_vao(self.shader.ssao_blur, corners)

        self.antialiasing_vao = self.create_screen_vao(self.shader.antialiasing, corners)
        self.shader.antialiasing["unit_color"] = COLOR_UNIT
        self.soft_image = SoftImage(self, size, corners)
        self.soft_image.set_uniforms_on_init(self.shader, DEPTH_UNIT)

        game.textures.entities.use(location=ENTITY_UNIT)
        self.set_uniforms_on_init(size)
        self.hand_projection = self.game.player.get_projection(
            tan(radians(FOV_DEGREES) / 2)
        )

    def create_texture(self, size: tuple, components: int, unit: int):
        texture = self.context.texture(size, components)
        texture.filter = (NEAREST, NEAREST)
        texture.repeat_x = texture.repeat_y = False
        texture.use(location=unit)
        return texture

    def create_screen_vao(self, shader, corners):
        return self.context.vertex_array(shader, [(corners, "2f", "in_position")])

    def set_uniforms_on_init(self, size: tuple) -> None:
        chunk = self.shader.chunk
        for i, unit in enumerate(SHADOW_UNITS):
            chunk[f"shadow_map_{i}"] = unit
        chunk["shadow_distances"] = SHADOW_DISTANCES

        chunk["entity_shadow_map"] = ENTITY_SHADOW_UNIT
        chunk["entity_shadow_distance"] = ENTITY_SHADOW_DISTANCE

        for shader in (self.shader.entity, self.shader.model):
            shader["shadow_map"] = SHADOW_UNITS[0]
            shader["shadow_distance"] = SHADOW_DISTANCES[0]
            shader["unit_texture"] = ENTITY_UNIT

        self.shader.shadow["unit_texture_array"] = 1

        ssao = self.shader.ssao
        ssao["unit_normal"] = NORMAL_UNIT
        ssao["unit_depth"] = DEPTH_UNIT
        ssao["radius"] = SSAO_RADIUS
        ssao["samples"].write(self.create_ssao_samples())

        self.shader.ssao_blur["unit_ssao"] = SSAO_UNIT

    @staticmethod
    def create_ssao_samples() -> bytes:
        """Random points in a half sphere (z > 0), with more of them near the center."""
        rng = Random(1)
        samples = []
        for i in range(SSAO_SAMPLES):
            point = normalize(
                vec3(rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(0.15, 1))
            )
            samples.append(point * (0.15 + 0.85 * ((i + 1) / SSAO_SAMPLES) ** 2))
        return array([tuple(sample) for sample in samples], dtype="f4").tobytes()

    def update_uniforms(self) -> None:
        player = self.game.player
        chunk = self.shader.chunk
        self.game.scene.sky.write_uniforms()
        chunk["shadows_enabled"] = self.options.shadows
        chunk["entity_shadow_matrix"].write(self.entity_shadow_map.matrix)
        for i, shadow_map in enumerate(self.shadow_maps):
            # The positions are relative to the camera, but the map to its own center
            offset = vec3(player.eye - shadow_map.center)
            chunk[f"shadow_offset_{i}"].write(offset)
            chunk[f"shadow_matrix_{i}"].write(shadow_map.matrix)
            if i == 0:
                for shader in (self.shader.entity, self.shader.model):
                    shader["shadow_offset"].write(offset)
                    shader["shadow_matrix"].write(shadow_map.matrix)
        self.shader.entity["shadows_enabled"] = self.options.shadows
        self.shader.model["shadows_enabled"] = self.options.shadows

        rotation = mat3(player.matrix_view)
        self.shader.sky["inverse_view"].write(inverse(rotation))
        self.shader.ssao["view_rotation"].write(rotation)

    def render(self, scene: "Scene") -> None:
        is_underwater = self.game.player.is_underwater

        for shadow_map in self.shadow_maps:
            if self.options.shadows or shadow_map.center is None:
                shadow_map.update()
        if self.options.shadows:
            self.entity_shadow_map.update()
        self.update_uniforms()

        self.world_framebuffer.use()
        self.world_framebuffer.clear(
            *(scene.sky.underwater_color if is_underwater else scene.sky.horizon), 1.0
        )
        self.context.disable(BLEND)
        scene.world.render()
        scene.entities.render()
        scene.chest_lids.render()

        if self.options.ssao:
            self.render_ssao()

        self.scene_framebuffer.use()
        self.context.enable(BLEND)
        if not is_underwater and not is_nether(self.game.player.position.x):
            # Only where nothing was drawn: the sky is as far as possible
            self.context.depth_func = "<="
            self.sky_vao.render(TRIANGLES)
            self.context.depth_func = "<"
            scene.clouds.render()

        # The water has to be visible from above and from below
        self.context.disable(CULL_FACE)
        scene.world.render_water()
        self.context.enable(CULL_FACE)
        if not is_underwater:
            scene.rain.render()
        scene.cracks.render()
        scene.voxel_marker.render()
        if self.options.soft_image:
            self.soft_image.render()
        self.render_hand(scene)

        self.context.disable(DEPTH_TEST)
        if self.options.antialiasing:
            self.context.screen.use()
            self.context.disable(BLEND)
            self.antialiasing_vao.render(TRIANGLES)
            self.context.enable(BLEND)
        else:
            self.context.copy_framebuffer(self.context.screen, self.color_framebuffer)
            self.context.screen.use()
        scene.hud.render()
        if self.game.inventory_screen.is_open:
            self.game.inventory_screen.render()
        self.context.enable(DEPTH_TEST)

    def render_hand(self, scene: "Scene") -> None:
        """Forgets the depth of the world first: else the hand would go in the walls."""
        framebuffer = self.scene_framebuffer
        framebuffer.color_mask = (False,) * 4  # Keep the colors
        framebuffer.clear(depth=1.0)
        framebuffer.color_mask = (True,) * 4
        framebuffer.use()  # Applies the mask
        self.shader.model["light_distance"] = 0.0
        # With a wide field of view, the arm would be stretched: it keeps its own one
        player = self.game.player
        shaders = (self.shader.entity, self.shader.model)
        for shader in shaders:
            shader["matrix_projection"].write(self.hand_projection)
        scene.hand.render()
        for shader in shaders:
            shader["matrix_projection"].write(player.matrix_projection)

    def render_ssao(self) -> None:
        self.context.disable(DEPTH_TEST)
        self.ssao_framebuffer.use()
        self.ssao_vao.render(TRIANGLES)

        # Multiply the colors that are already drawn by the result
        self.color_framebuffer.use()
        self.context.enable(BLEND)
        self.context.blend_func = DST_COLOR, ZERO
        self.ssao_blur_vao.render(TRIANGLES)
        self.context.blend_func = DEFAULT_BLENDING
        self.context.enable(DEPTH_TEST)
