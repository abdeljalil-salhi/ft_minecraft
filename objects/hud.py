from math import floor
from typing import TYPE_CHECKING
from glm import vec4

from meshes.hud_item_mesh import HUDItemMesh
from srcs.biomes import Biome, get_column

if TYPE_CHECKING:
    from srcs.engine import Engine
    from srcs.player import Player


class HUD:
    def __init__(self, game: "Engine", player: "Player") -> None:
        self.game = game
        self.player = player
        self.hud_item_mesh = HUDItemMesh(game)
        self.show_stats = True
        self.next_stats_update = 0.0  # In seconds
        self.show_players = False
        self.players_text = None  # The names displayed in `players_texture`
        self.players_texture = None

    def debug(self) -> str:
        """Returns a string with the statistics and the current settings."""
        world = self.game.scene.world
        renderer = self.game.scene.renderer
        x, y, z = (floor(axis) for axis in self.player.position)
        biome = Biome(get_column(x, z)[1]).name.capitalize()

        def on_off(value: bool) -> str:
            return "on" if value else "off"

        return (
            f"FPS: {self.game.clock.get_fps():.0f}\n"
            f"triangles: {world.count_triangles():,}\n"
            f"cubes: {world.count_cubes():,}\n"
            f"chunks: {len(world.visible_chunks)} / {len(world.chunks)}\n"
            f"position: {x}, {y}, {z}\n"
            f"biome: {biome}\n"
            f"\n"
            f"[F] flying: {on_off(self.player.is_flying)}\n"
            f"[P] shadows: {on_off(renderer.shadows_enabled)}\n"
            f"[O] ssao: {on_off(renderer.ssao_enabled)}\n"
            f"[T] textures: {on_off(self.game.textures_enabled)}\n"
            f"[H] shading: {self.game.shading_mode}\n"
            f"[Tab] players: {len(self.game.scene.entities.players)}\n"
            f"[F3] hide"
        )

    def render(self):
        # Render inventory slots
        inventory = self.game.inventory
        slot_size = 50  # Size of each inventory slot in pixels
        spacing = 7  # Spacing between slots in pixels
        total_width = 10 * slot_size + 9 * spacing
        window_x = self.game.get_window_resolution()[0]
        x_start = (window_x - total_width) / 2
        y = 10  # 10 pixels from bottom

        for i in range(10):
            x = x_start + i * (slot_size + spacing)
            # Render slot background (gray)
            self.game.shader.render_2d_quad(
                x, y, slot_size, slot_size, vec4(0.5, 0.5, 0.5, 1.0)
            )
            # Render item as a 3D cube if present
            item = inventory.slots[i]
            if item is not None:
                self.game.shader.render_3d_item(
                    x + 5,
                    y + 5,
                    slot_size - 10,
                    slot_size - 10,
                    item.voxel_id,
                    self.hud_item_mesh,
                )
                # Number of voxels in the stack
                number = self.game.textures.get_number(item.count)
                self.game.shader.render_2d_quad(
                    x + slot_size - number.width - 2,
                    y,
                    number.width,
                    number.height,
                    texture=number,
                )
            # Render selection indicator if this is the selected slot
            if i == inventory.selected_slot:
                border_width = 2
                # Top border
                self.game.shader.render_2d_quad(
                    x - border_width,
                    y + slot_size,
                    slot_size + 2 * border_width,
                    border_width,
                    vec4(1.0, 1.0, 1.0, 1.0),
                )
                # Bottom border
                self.game.shader.render_2d_quad(
                    x - border_width,
                    y - border_width,
                    slot_size + 2 * border_width,
                    border_width,
                    vec4(1.0, 1.0, 1.0, 1.0),
                )
                # Left border
                self.game.shader.render_2d_quad(
                    x - border_width,
                    y - border_width,
                    border_width,
                    slot_size + 2 * border_width,
                    vec4(1.0, 1.0, 1.0, 1.0),
                )
                # Right border
                self.game.shader.render_2d_quad(
                    x + slot_size,
                    y - border_width,
                    border_width,
                    slot_size + 2 * border_width,
                    vec4(1.0, 1.0, 1.0, 1.0),
                )

        # Render the crosshair in the center of the screen
        window_width, window_height = self.game.get_window_resolution()
        crosshair_size = 10  # Length of each crosshair arm (pixels)
        crosshair_thickness = 2  # Thickness of the crosshair lines (pixels)
        crosshair_color = vec4(0.9, 0.9, 0.9, 0.9)  # Light gray color
        center_x = window_width / 2
        center_y = window_height / 2

        # Vertical line (taller, thin)
        self.game.shader.render_2d_quad(
            center_x - crosshair_thickness / 2,  # Center the line horizontally
            center_y - crosshair_size,  # Start below the center
            crosshair_thickness,  # Width of the line
            crosshair_size * 2,  # Height of the line (above and below center)
            crosshair_color,
        )

        # Horizontal line (wider, short)
        self.game.shader.render_2d_quad(
            center_x - crosshair_size,  # Start left of the center
            center_y - crosshair_thickness / 2,  # Center the line vertically
            crosshair_size * 2,  # Width of the line (left and right of center)
            crosshair_thickness,  # Height of the line
            crosshair_color,
        )

        self.render_health(x_start, y + slot_size + 10)
        if self.show_players:
            self.render_players(window_width, window_height)
        if self.show_stats:
            self.render_stats(window_width, window_height)

    def render_health(self, x: float, y: float) -> None:
        """10 red squares, each one for 2 points of health. Red screen when hurt."""
        size = 14
        for i in range(10):
            points = min(max(self.player.health - 2 * i, 0), 2)
            render = self.game.shader.render_2d_quad
            render(x + i * (size + 4), y, size, size, vec4(0.15, 0.05, 0.05, 0.8))
            if points:
                render(
                    x + i * (size + 4) + 2,
                    y + 2,
                    (size - 4) * points / 2,
                    size - 4,
                    vec4(0.9, 0.12, 0.12, 1.0),
                )
        if self.player.hurt_time > 0:
            width, height = self.game.get_window_resolution()
            color = vec4(0.8, 0.0, 0.0, self.player.hurt_time)
            self.game.shader.render_2d_quad(0, 0, width, height, color)

    def render_players(self, window_width: int, window_height: int) -> None:
        """Renders the list of the connected players, at the top of the screen."""
        players = self.game.scene.entities.players
        lines = [f"{name}   {health} / 20" for name, health in players]
        text = "\n".join([f"Players: {len(players)}", "", *lines])
        if text != self.players_text:
            self.players_text = text
            if self.players_texture:
                self.players_texture.release()
            self.players_texture = self.game.textures.create_text(text)

        texture = self.players_texture
        x = (window_width - texture.width) / 2
        y = window_height - texture.height - 40
        self.game.shader.render_2d_quad(
            x - 15, y - 15, texture.width + 30, texture.height + 30, vec4(0, 0, 0, 0.55)
        )
        self.game.shader.render_2d_quad(
            x, y, texture.width, texture.height, texture=texture
        )

    def render_stats(self, window_width: int, window_height: int) -> None:
        """Renders the text (FPS, etc.) in the top-right corner."""
        # A few times per second is enough, and the numbers are easier to read
        if self.game.time >= self.next_stats_update:
            self.next_stats_update = self.game.time + 0.25
            self.game.textures.update_text(self.debug())

        text = self.game.textures.text_texture
        self.game.shader.render_2d_quad(
            window_width - text.width - 10,
            window_height - text.height - 10,
            text.width,
            text.height,
            texture=text,
        )
