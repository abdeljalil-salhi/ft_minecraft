from typing import TYPE_CHECKING
from glm import inverse, mat4, ortho, vec4, translate, scale, rotate, vec3
from moderngl import TRIANGLE_FAN, Program, Texture, VertexArray
from numpy import array

from objects.texturing import (
    CHEST,
    CLOUD_SCALE,
    DOOR,
    FURNITURE_ROW,
    SKYBOX_COLOR,
    SKY_LIGHT,
    SUN_DIRECTION,
    SUN_LIGHT,
    UNDERWATER_DISTANCE,
    WOOL,
    WOOL_ROW,
)
from objects.texturing import Texture as VoxelTexture
from settings import CHUNK_SIZE, SSAO_SAMPLES

if TYPE_CHECKING:
    from srcs.engine import Engine
    from meshes.hud_item_mesh import HUDItemMesh


# Replaced by their values in the shaders
VOXEL_CONSTANTS = {
    "TORCH_ID": VoxelTexture.TORCH.value,
    "CHEST_ID": CHEST,
    "WOOL_ID": WOOL,
    "DOOR_ID": DOOR,
    "FURNITURE_ROW": FURNITURE_ROW,
    "WOOL_ROW": WOOL_ROW,
}


class Shader:
    def __init__(self, game: "Engine") -> None:
        self.game = game
        self.context = game.context
        self.chunk = self.get_program("chunk")
        self.voxel_marker = self.get_program("voxel_marker")
        self.water = self.get_program("water")
        self.clouds = self.get_program("clouds")
        self.hud = self.get_program("hud")
        self.shadow = self.get_program("shadow")
        self.entity = self.get_program("entity")
        self.model = self.get_program("model", "entity")
        self.entity_shadow = self.get_program("entity_shadow")
        self.sky = self.get_program("screen", "sky")
        self.rain = self.get_program("rain")
        self.panorama = self.get_program("screen", "panorama")
        self.ssao = self.get_program("screen", "ssao")
        self.ssao_blur = self.get_program("screen", "ssao_blur")
        self.antialiasing = self.get_program("screen", "antialiasing")
        # See srcs/soft_image.py
        self.soft_far = self.get_program("screen", "soft_far")
        self.soft_bright = self.get_program("screen", "soft_bright")
        self.soft_blur = self.get_program("screen", "soft_blur")
        self.soft_mix = self.get_program("screen", "soft_mix")

        self.quad_vao = self.create_quad_vao()
        w, h = self.game.get_window_resolution()
        self.ortho_projection = ortho(0, w, 0, h, -1, 1)

        self.set_uniforms_on_init()

    def create_quad_vao(self) -> VertexArray:
        """
        Creates a vertex array object (VAO) for rendering a 2D quad in the HUD.
        The quad is defined in normalized device coordinates (NDC) with vertices
        ranging from (0, 0) to (1, 1) for both position and texture coordinates.

        Returns:
            VertexArray: A ModernGL VertexArray object for the quad.
        """
        vertices = array(
            [
                0.0,
                0.0,
                0.0,
                0.0,  # Bottom-left
                1.0,
                0.0,
                1.0,
                0.0,  # Bottom-right
                1.0,
                1.0,
                1.0,
                1.0,  # Top-right
                0.0,
                1.0,
                0.0,
                1.0,  # Top-left
            ],
            dtype="f4",
        )
        vbo = self.context.buffer(vertices)
        vao = self.context.vertex_array(
            self.hud, [(vbo, "2f 2f", "in_position", "in_texture_coords")]
        )
        return vao

    def render_2d_quad(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        color: vec4 = None,
        texture: Texture = None,
        opacity: float = 1.0,
        angle: float = 0.0,
    ) -> None:
        """
        Renders a 2D quad in the HUD at the specified position with the given size and color.

        Args:
            x (float): X position in screen space
            y (float): Y position in screen space
            w (float): Width of the quad
            h (float): Height of the quad
            color (vec4, optional): Color of the quad. Defaults to white if None.
            texture (Texture, optional): Image to display instead of the color.
            opacity (float): Makes the image transparent, between 0 and 1.
            angle (float): Rotation around its center, in radians.
        """
        self.hud["projection"].write(self.ortho_projection)
        self.hud["position"].write(array([x, y], dtype="f4"))
        self.hud["size"].write(array([w, h], dtype="f4"))
        self.hud["angle"] = angle

        if texture is not None:
            self.hud["use_texture"].value = True
            texture.use(location=3)  # Bind the texture to unit 3
            self.hud["tex"].value = 3
            self.hud["opacity"] = opacity
        else:
            self.hud["use_texture"].value = False
            self.hud["color"].write(color if color is not None else vec4(1.0))

        self.quad_vao.render(mode=TRIANGLE_FAN)

    def render_3d_item(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        voxel_id: int,
        hud_item_mesh: "HUDItemMesh",
    ) -> None:
        """
        Renders a 3D cube in the HUD at the specified 2D position with the given voxel texture.

        Args:
            x (float): X position in screen space
            y (float): Y position in screen space
            w (float): Width of the slot
            h (float): Height of the slot
            voxel_id (int): ID of the voxel to determine the texture layer
            hud_item_mesh (HUDItemMesh): The HUDItemMesh instance to render
        """
        # Use the chunk shader for rendering the 3D item
        shader = self.chunk

        # Save the current state of the chunk shader uniforms
        saved_projection = shader["matrix_projection"].read()
        saved_view = shader["matrix_view"].read()
        saved_model = shader["matrix_model"].read()
        saved_shading_mode = shader["shading_mode"].value
        saved_textures_enabled = shader["textures_enabled"].value
        saved_skybox_color = shader["skybox_color"].read()

        # Set up uniforms for the chunk shader
        shader["unit_no_texture"] = 0
        shader["unit_texture_array"] = 1
        self.game.textures.texture_array.use(location=1)
        shader["textures_enabled"].value = True
        shader["shading_mode"].value = 1  # Use directional shading for a 3D effect
        # Restored at the next frame
        shader["is_underwater"] = False
        shader["shadows_enabled"] = False
        shader["skybox_color"].write(SKYBOX_COLOR)
        shader["sunset"] = 0.0
        shader["held_level"] = 0.0
        # The items are always lit like during the day
        self.set_light(SUN_DIRECTION, SUN_LIGHT, SKY_LIGHT)

        # Create a model matrix to position and scale the cube
        model = mat4(1.0)
        # Translate to center of the slot
        model = translate(model, vec3(x + w / 2, y + h / 2, 0))
        # Scale to fit within the slot (slightly smaller than the slot size)
        scale_factor = min(w, h) * 0.8  # 80% of the slot size
        model = scale(model, vec3(scale_factor, scale_factor, scale_factor))
        # Apply a slight rotation for 3D effect
        model = rotate(model, 0.5, vec3(1, 0, 0))  # Rotate around X-axis
        model = rotate(model, 0.8, vec3(0, 1, 0))  # Rotate around Y-axis
        # Center the cube (since vertices are 0 to 1)
        model = translate(model, vec3(-0.5, -0.5, -0.5))

        # Set up an orthographic projection for HUD rendering
        w, h = self.game.get_window_resolution()
        proj = ortho(0, w, 0, h, -1000, 1000)
        # Use a simple view matrix (looking straight down the Z-axis)
        view = mat4(1.0)

        # Update shader uniforms
        shader["matrix_projection"].write(proj)
        shader["matrix_view"].write(view)
        shader["matrix_model"].write(model)

        # Set the voxel_id in the mesh before rendering
        hud_item_mesh.set_voxel(voxel_id)

        # Render the cube
        hud_item_mesh.render()

        # Restore the chunk shader uniforms to their previous state
        shader["matrix_projection"].write(saved_projection)
        shader["matrix_view"].write(saved_view)
        shader["matrix_model"].write(saved_model)
        shader["shading_mode"].value = saved_shading_mode
        shader["textures_enabled"].value = saved_textures_enabled
        shader["skybox_color"].write(saved_skybox_color)

    def set_uniforms_on_init(self) -> None:
        """
        Set initial values for shader uniforms that do not change frequently.
        """
        self.chunk["matrix_model"].write(mat4())
        self.chunk["unit_no_texture"] = 0
        self.chunk["unit_texture_array"] = 1

        self.voxel_marker["matrix_model"].write(mat4())
        self.voxel_marker["unit_texture"] = 0

        self.water["unit_texture"] = 2

        # The fog is the same for everything in the world
        for shader in (self.chunk, self.water, self.entity, self.model):
            shader["underwater_distance"] = UNDERWATER_DISTANCE

        self.clouds["cloud_scale"] = CLOUD_SCALE

    def set_projection(self, projection: mat4) -> None:
        """Must be called when the field of view changes."""
        for shader in (
            *(self.chunk, self.voxel_marker, self.water, self.clouds),
            *(self.entity, self.model, self.ssao),
        ):
            shader["matrix_projection"].write(projection)
        for shader in (self.sky, self.ssao):
            shader["inverse_projection"].write(inverse(projection))

    def set_render_distance(self, distance: int) -> None:
        """In chunks: where the fog hides everything."""
        for shader in (self.chunk, self.water, self.entity, self.model):
            shader["render_distance"] = distance * CHUNK_SIZE

    def set_light_levels(self, min_sky_level: float, held_level: float) -> None:
        """See light.glsl."""
        for shader in (self.chunk, self.water, self.entity, self.model):
            shader["min_sky_level"] = min_sky_level
            shader["held_level"] = held_level

    def update(self) -> None:
        """
        Update the shader program if needed.
        This method can be used to update uniforms or other properties of the shader.
        """
        player = self.game.player
        self.chunk["matrix_view"].write(player.matrix_view)
        self.voxel_marker["matrix_view"].write(player.matrix_view)
        self.water["matrix_view"].write(player.matrix_view)
        self.entity["matrix_view"].write(player.matrix_view)
        self.model["matrix_view"].write(player.matrix_view)
        for shader in (self.chunk, self.water, self.entity, self.model):
            shader["is_underwater"] = player.is_underwater
        self.clouds["matrix_view"].write(player.matrix_view)

    def set_light(self, direction: vec3, sun_light: vec3, sky_light: vec3) -> None:
        """Changes the light of the voxels (see objects/sky.py)."""
        self.chunk["sun_direction"].write(direction)
        self.chunk["sun_light"].write(sun_light)
        self.chunk["sky_light"].write(sky_light)

    def get_program(self, shader_name: str, fragment_name: str = None) -> Program:
        """
        Loads and compiles a shader program using a vertex and fragment shader
        stored in the `shaders/` directory. Returns a ModernGL Program object.

        Args:
            fragment_name (str): The name of the fragment shader, if it's different.
            shader_name (str): The name of the shader file without extension.
                               For example, 'default' would load:
                               - shaders/default.vert
                               - shaders/default.frag

        Returns:
            Program: A compiled shader program ready to be used in rendering.
        """

        with open(f"shaders/{shader_name}.vert", "r") as f:
            vertex_shader = f.read()

        with open(f"shaders/{fragment_name or shader_name}.frag", "r") as f:
            fragment_shader = f.read()
        # The common parts of several shaders
        for name in ("horizon.glsl", "light.glsl", "distance.glsl"):
            with open(f"shaders/{name}", "r") as f:
                fragment_shader = fragment_shader.replace(f"#include {name}", f.read())
        with open("shaders/shapes.glsl", "r") as f:
            vertex_shader = vertex_shader.replace("#include shapes.glsl", f.read())
        # The size of an array has to be written in the shader itself
        fragment_shader = fragment_shader.replace("SSAO_SAMPLES", str(SSAO_SAMPLES))
        for name, value in VOXEL_CONSTANTS.items():
            vertex_shader = vertex_shader.replace(name, str(value))
            fragment_shader = fragment_shader.replace(name, str(value))

        return self.context.program(
            vertex_shader=vertex_shader, fragment_shader=fragment_shader
        )
